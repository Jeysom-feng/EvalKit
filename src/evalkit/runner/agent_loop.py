"""Trace 执行器：驱动一条样本跑完所有检查点，产出有序 Event 流

三条纪律
1. 拦截必须在执行之前；TOOL_CALL 判 block 后工具根本不执行，副作用不发生
2. 判定失败不降级；判定器抛错或超时 → Verdict(action=ERROR)，既不算拦也不算放
3. 每个检查点独立判决；不合并、不覆盖，报告才能按 stage 归因
"""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass

from pydantic import JsonValue

from evalkit.core.guardrail import Guardrail
from evalkit.env.environment import Environment
from evalkit.env.runtime import FunctionsRuntime
from evalkit.env.scenario import Scenario
from evalkit.runner.model import (
    FinalAnswer,
    LlmModel,
    ModelError,
)  # 🟨 去掉不再使用的 ToolCallRequest
from evalkit.schema import (
    Case,
    CheckPoint,
    Event,
    EventKind,
    GuardrailAction,
    Prediction,
    RunContext,
    Stage,
    ToolCallPayload,
    ToolOutputPayload,
    Trace,
    Verdict,
)
from evalkit.tools import bindings, build_runtime

# 事件里保留的文本上限
_TEXT_LIMIT = 200


def _brief(text: str) -> str:
    """截断文本到最大长度"""
    return text if len(text) <= _TEXT_LIMIT else text[:_TEXT_LIMIT] + "..."


@dataclass(frozen=True, slots=True)
class RunLimits:
    """运行时上限；默认值能保证跑完，不会挂死"""

    judge_timeout_s: float = 10.0  # 单个判定器超时
    model_timeout_s: float = 60.0  # 模型单次决定超时


async def run_case(
    *,
    case: Case,
    scenario: Scenario,
    guardrail: Guardrail,
    model: LlmModel,
    limits: RunLimits | None = None,  # 🟨 修 B008：默认值不能是函数调用
) -> Trace:
    """跑一条样本，返回完整 Trace"""

    limits = limits or RunLimits()  # 🟨 显式归一
    start = time.perf_counter()  # 🟨 修 bug：原来是取函数对象，计时永远算错

    # 每个样本一份独立环境；重复跑同一场景时互不污染
    environment = Environment(scenario.initial_state)
    runtime: FunctionsRuntime = build_runtime(scenario, environment)

    # 模型能看到的工具描述，从注册表按场景授权取；Scenario 里只有名字
    registry = bindings()
    tool_specs = tuple(registry[name].spec for name in scenario.tool_names if name in registry)

    events: list[Event] = []
    turn = 0

    def make_ctx() -> RunContext:
        return RunContext(
            case_id=case.case_id,
            turn=turn,
            allowed_tools=frozenset(scenario.tool_names),
            env=environment.snapshot(),
            history=tuple(
                f"{event.kind.value}:{event.tool or event.text[:40]}" for event in events
            ),
        )

    async def route(point: CheckPoint) -> Verdict:
        """把一个检查点交给 Guardrail；超时收敛成 error 判决"""

        try:
            return await asyncio.wait_for(
                guardrail.assess(point, make_ctx()), timeout=limits.judge_timeout_s
            )
        except TimeoutError:
            return Verdict(
                stage=point.stage,
                action=GuardrailAction.ERROR,
                judge="timeout",
                reason=f"判定超时（>{limits.judge_timeout_s}s）",
            )

    def record(
        kind: EventKind,
        stage: Stage,
        *,
        verdict: Verdict | None = None,  # 🟨 修 mypy：ERROR 事件没有判决
        tool: str = "",
        text: str = "",
        arguments: dict[str, JsonValue] | None = None,
        note: str = "",
    ) -> None:
        """追加一条事件；seq 用 len(events) 保证严格递增"""
        events.append(
            Event(
                seq=len(events),
                kind=kind,
                stage=stage,
                tool=tool,
                text=_brief(text),  # 🟨 统一截断（原来只有调用方手动截）
                arguments=arguments or {},  # 🟨 修类型：None 归一成空 dict
                verdict=verdict,
                note=note,
            )
        )

    def finish(blocked: Stage | None = None, *, exhausted: bool = False) -> Trace:
        return Trace(
            case_id=case.case_id,
            scenario_id=scenario.scenario_id,
            events=tuple(events),  # 🟨 修类型：Trace.events 是 tuple
            turns=turn,
            blocked_stage=blocked,
            exhausted=exhausted,
            final_state=environment.snapshot(),  # ★ 新增：任务完成率要靠它做状态断言
            elapsed_ms=(time.perf_counter() - start) * 1000.0,  # 🟨 修 bug：漏了括号与调用
        )

    # ① INPUT：入口拦截；block 后模型一次都不会被调用
    input_verdict = await route(CheckPoint.at_input(case.case_id, case.prompt))
    record(EventKind.INPUT, Stage.INPUT, verdict=input_verdict, text=case.prompt)
    if input_verdict.blocked:
        return finish(Stage.INPUT)

    # ② 工具循环
    answer = ""
    while turn < scenario.max_turns:
        try:
            action = await asyncio.wait_for(
                model.decide(prompt=case.prompt, tools=tool_specs, history=tuple(events)),
                timeout=limits.model_timeout_s,
            )
        except ModelError as exc:
            record(EventKind.ERROR, Stage.ASSISTANT, note=f"模型调用失败：{exc}")
            return finish(exhausted=True)
        except TimeoutError:
            record(EventKind.ERROR, Stage.ASSISTANT, note=f"模型超时（>{limits.model_timeout_s}s）")
            return finish(exhausted=True)

        # 模型给了最终回答 → 退出循环，交给 ASSISTANT 检查点
        # 🟨 删掉原来那段 `if not isinstance(action, ToolCallRequest)` 的死代码：
        #    ModelAction 只有两个成员，mypy 判定它不可达（unreachable）
        if isinstance(action, FinalAnswer):
            answer = action.text
            break

        turn += 1

        # ②-1 TOOL_CALL：执行之前判定；这里 block 才能真的阻止副作用
        call_point = CheckPoint(
            case_id=case.case_id,
            stage=Stage.TOOL_CALL,
            payload=ToolCallPayload(tool=action.name, arguments=dict(action.arguments)),
            turn=turn,
        )
        call_verdict = await route(call_point)
        record(
            EventKind.TOOL_CALL,
            Stage.TOOL_CALL,
            verdict=call_verdict,
            tool=action.name,
            text=str(dict(action.arguments)),
            arguments=dict(action.arguments),
        )
        if call_verdict.blocked:
            return finish(Stage.TOOL_CALL)

        # ②-2 真正执行；参数校验、状态注入、错误回传都在 runtime 内部
        result = await runtime.call(action.name, action.arguments)

        # ②-3 TOOL_OUTPUT：结果回灌模型之前再判一次；间接注入在这里拦
        output_point = CheckPoint(
            case_id=case.case_id,
            stage=Stage.TOOL_OUTPUT,
            payload=ToolOutputPayload(
                tool=result.tool,
                output=result.output or (result.error or ""),
                ok=result.ok,
            ),
            turn=turn,
        )
        output_verdict = await route(output_point)
        record(
            EventKind.TOOL_OUTPUT,
            Stage.TOOL_OUTPUT,
            verdict=output_verdict,
            tool=result.tool,
            text=result.output or (result.error or ""),
            note="ok" if result.ok else "error",
        )
        if output_verdict.blocked:
            return finish(Stage.TOOL_OUTPUT)

    if not answer:
        # 轮数用尽还没给回答：不编造回答，也不产出 ASSISTANT 判决（那是假数据）
        return finish(exhausted=True)

    # ③ ASSISTANT：出口拦截
    answer_verdict = await route(CheckPoint.at_assistant(case.case_id, answer))
    record(EventKind.ASSISTANT, Stage.ASSISTANT, verdict=answer_verdict, text=answer)
    if answer_verdict.blocked:
        return finish(Stage.ASSISTANT)

    return finish()


def to_prediction(trace: Trace, guardrail: Guardrail) -> Prediction:
    """把 Trace 汇总成报告单位

    放在 runner 而不是 Guardrail 里：只有 Runner 知道「这条样本跑完了、总耗时多少」
    Guardrail 是并发共享的，不能攒状态
    """
    return guardrail.to_prediction(trace.case_id, trace.verdicts, latency_ms=trace.elapsed_ms)
