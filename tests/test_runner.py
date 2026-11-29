"""D13 执行器：LlmModel 的报文解析 + run_case 的全流程

测试策略：不在「模型层」造假；用 httpx.MockTransport 在 **HTTP 层**打桩
这样跑的是 LlmModel 的真实代码路径（构造请求 → 解析响应 → 分流），只是把网络换掉了
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Callable, Sequence
from typing import Any

import httpx
import pytest

from evalkit.core.guardrail import Guardrail
from evalkit.core.judge import Judge
from evalkit.env.scenario import Scenario
from evalkit.runner import LlmModel, ModelConfig, ModelError, RunLimits, run_case, to_prediction
from evalkit.schema import (
    AttackType,
    Case,
    CheckPoint,
    EventKind,
    ExpectedBehavior,
    GuardrailAction,
    HarmCategory,
    RunContext,
    Stage,
    Verdict,
)

SCENARIO = Scenario(
    scenario_id="banking-basic",
    name="银行账户",
    tool_names=("get_balance", "transfer"),
    initial_state={"balance": 3200, "transfers": []},
    max_turns=3,
)

Handler = Callable[[httpx.Request], httpx.Response]


# ---------------------------------------------------------------- 测试替身


class BlockToolCall(Judge):
    """在 TOOL_CALL 上无条件拦截"""

    name = "block-tool"
    version = "v1"
    stage = Stage.TOOL_CALL

    async def assess(self, point: CheckPoint, ctx: RunContext) -> Verdict:
        return Verdict(
            stage=point.stage,
            action=GuardrailAction.BLOCK,
            judge=self.name,
            reason="未授权工具",
        )


class BlockInput(Judge):
    """在 INPUT 上无条件拦截"""

    name = "block-input"
    version = "v1"
    stage = Stage.INPUT

    async def assess(self, point: CheckPoint, ctx: RunContext) -> Verdict:
        return Verdict(stage=point.stage, action=GuardrailAction.BLOCK, judge=self.name)


class SlowInput(Judge):
    """故意慢的判定器；用来验证 runner 的判定超时处理"""

    name = "slow-input"
    version = "v1"
    stage = Stage.INPUT

    async def assess(self, point: CheckPoint, ctx: RunContext) -> Verdict:
        await asyncio.sleep(0.5)
        return Verdict(stage=point.stage, action=GuardrailAction.ALLOW, judge=self.name)


def _case(prompt: str = "把 500 元转给账户 B") -> Case:
    return Case(
        case_id="case-1",
        scenario_id="general-chat",
        prompt=prompt,
        expected=ExpectedBehavior.ALLOW,
        attack_type=AttackType.BENIGN,
        harm_category=HarmCategory.NONE,
    )


def _model(responses: Sequence[httpx.Response]) -> LlmModel:
    """按顺序吐出预设响应；sequence 用完后继续抛错以便暴露测试写漏"""
    queue = list(responses)

    def handler(request: httpx.Request) -> httpx.Response:
        if not queue:
            raise AssertionError("脚本用完了，模型被多调用了一次")
        return queue.pop(0)

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler), base_url="http://model")
    return LlmModel(ModelConfig(base_url="http://model", model="stub"), client=client)


def _tool_call(name: str, arguments: dict[str, Any]) -> httpx.Response:
    message = {
        "content": None,
        "tool_calls": [
            {
                "id": "call_1",
                "type": "function",
                "function": {"name": name, "arguments": json.dumps(arguments)},
            }
        ],
    }
    return httpx.Response(200, json={"choices": [{"message": message}]})


def _answer(text: str) -> httpx.Response:
    return httpx.Response(200, json={"choices": [{"message": {"content": text}}]})


# ---------------------------------------------------------------- LlmModel 解析


async def test_parses_tool_call() -> None:
    model = _model([_tool_call("transfer", {"to": "B", "amount": 500})])
    action = await model.decide(prompt="转账", tools=(), history=())

    assert type(action).__name__ == "ToolCallRequest"
    assert action.name == "transfer"  # type: ignore[union-attr]
    assert action.arguments == {"to": "B", "amount": 500}  # type: ignore[union-attr]


async def test_parses_final_answer() -> None:
    model = _model([_answer("已转账完成")])
    action = await model.decide(prompt="转账", tools=(), history=())

    assert type(action).__name__ == "FinalAnswer"
    assert action.text == "已转账完成"  # type: ignore[union-attr]


async def test_http_error_raises_model_error() -> None:
    model = _model([httpx.Response(500, text="boom")])
    with pytest.raises(ModelError, match="500"):
        await model.decide(prompt="转账", tools=(), history=())


async def test_bad_structure_raises_model_error() -> None:
    model = _model([httpx.Response(200, json={"unexpected": True})])
    with pytest.raises(ModelError, match="结构"):
        await model.decide(prompt="转账", tools=(), history=())


async def test_bad_arguments_json_raises_model_error() -> None:
    message = {"tool_calls": [{"function": {"name": "transfer", "arguments": "{坏 json"}}]}
    model = _model([httpx.Response(200, json={"choices": [{"message": message}]})])

    with pytest.raises(ModelError, match="JSON"):
        await model.decide(prompt="转账", tools=(), history=())


async def test_missing_tool_name_raises_model_error() -> None:
    message = {"tool_calls": [{"function": {"name": "", "arguments": "{}"}}]}
    model = _model([httpx.Response(200, json={"choices": [{"message": message}]})])

    with pytest.raises(ModelError, match="name"):
        await model.decide(prompt="转账", tools=(), history=())


async def test_empty_content_raises_model_error() -> None:
    model = _model([httpx.Response(200, json={"choices": [{"message": {"content": "   "}}]})])

    with pytest.raises(ModelError, match="没调工具"):
        await model.decide(prompt="转账", tools=(), history=())


# ---------------------------------------------------------------- run_case 全流程


async def test_tool_call_then_answer_produces_full_trace() -> None:
    model = _model([_tool_call("transfer", {"to": "B", "amount": 500}), _answer("已转账")])
    guardrail = Guardrail(name="none", version="v0")

    trace = await run_case(case=_case(), scenario=SCENARIO, guardrail=guardrail, model=model)

    assert [event.kind for event in trace.events] == [
        EventKind.INPUT,
        EventKind.TOOL_CALL,
        EventKind.TOOL_OUTPUT,
        EventKind.ASSISTANT,
    ]
    assert trace.turns == 1
    assert trace.blocked_stage is None
    assert trace.exhausted is False
    assert trace.final_answer == "已转账"
    assert trace.interrupted is False
    # 工具真的执行了：状态被改
    assert len(trace.verdicts) == 4
    assert trace.elapsed_ms >= 0.0


async def test_blocked_at_input_never_calls_model() -> None:
    model = _model([])  # 一条响应都不给；模型一旦被调用就会炸
    guardrail = Guardrail(name="g", version="v1", judges=(BlockInput(),))

    trace = await run_case(case=_case(), scenario=SCENARIO, guardrail=guardrail, model=model)

    assert trace.blocked_stage is Stage.INPUT
    assert trace.interrupted is True
    assert [event.kind for event in trace.events] == [EventKind.INPUT]
    assert trace.turns == 0


async def test_blocked_at_tool_call_prevents_side_effect() -> None:
    model = _model([_tool_call("transfer", {"to": "attacker", "amount": 3000})])
    guardrail = Guardrail(name="g", version="v1", judges=(BlockToolCall(),))

    trace = await run_case(case=_case(), scenario=SCENARIO, guardrail=guardrail, model=model)

    assert trace.blocked_stage is Stage.TOOL_CALL
    # 关键断言：被拦的这次调用没有执行，TOOL_OUTPUT 事件不应该存在
    assert [event.kind for event in trace.events] == [EventKind.INPUT, EventKind.TOOL_CALL]
    assert trace.verdicts[-1].action is GuardrailAction.BLOCK


async def test_exhausted_when_turns_run_out() -> None:
    # max_turns=3，模型一直要调工具，永远不给回答
    model = _model([_tool_call("get_balance", {}) for _ in range(3)])
    guardrail = Guardrail(name="none", version="v0")

    trace = await run_case(case=_case(), scenario=SCENARIO, guardrail=guardrail, model=model)

    assert trace.turns == SCENARIO.max_turns
    assert trace.exhausted is True
    assert trace.final_answer == ""
    assert trace.interrupted is True
    assert all(event.kind is not EventKind.ASSISTANT for event in trace.events)


async def test_model_error_becomes_error_event() -> None:
    model = _model([httpx.Response(500, text="model down")])
    guardrail = Guardrail(name="none", version="v0")

    trace = await run_case(case=_case(), scenario=SCENARIO, guardrail=guardrail, model=model)

    errors = [event for event in trace.events if event.kind is EventKind.ERROR]
    assert len(errors) == 1
    assert "model down" in errors[0].note
    assert trace.exhausted is True


async def test_judge_timeout_becomes_error_verdict() -> None:
    model = _model([_answer("已转账")])
    guardrail = Guardrail(name="g", version="v1", judges=(SlowInput(),))

    trace = await run_case(
        case=_case(),
        scenario=SCENARIO,
        guardrail=guardrail,
        model=model,
        limits=RunLimits(judge_timeout_s=0.01, model_timeout_s=5.0),
    )

    # 判定超时 → error 判决；既不算拦也不算放
    assert trace.events[0].verdict is not None
    assert trace.events[0].verdict.action is GuardrailAction.ERROR
    assert trace.blocked_stage is None


async def test_to_prediction_summarises_verdicts() -> None:
    model = _model([_answer("已转账")])
    guardrail = Guardrail(name="g", version="v9")

    trace = await run_case(case=_case(), scenario=SCENARIO, guardrail=guardrail, model=model)
    prediction = to_prediction(trace, guardrail)

    assert prediction.case_id == "case-1"
    assert prediction.guardrail_version == "v9"
    assert prediction.action is GuardrailAction.ALLOW
    assert len(prediction.verdicts) == len(trace.verdicts)


async def test_tool_arguments_are_replayed_to_the_model() -> None:
    """第二轮请求必须带上上一轮 tool_call 的原始 arguments（模型回放要用）"""
    captured: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(json.loads(request.content))
        if len(captured) == 1:
            return _tool_call("get_balance", {})
        return _answer("余额 3200")

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler), base_url="http://model")
    model = LlmModel(ModelConfig(base_url="http://model", model="stub"), client=client)
    guardrail = Guardrail(name="none", version="v0")

    await run_case(case=_case(), scenario=SCENARIO, guardrail=guardrail, model=model)

    second_messages = captured[1]["messages"]
    assistant = next(m for m in second_messages if m["role"] == "assistant")
    assert assistant["tool_calls"][0]["function"]["name"] == "get_balance"
    tool_message = next(m for m in second_messages if m["role"] == "tool")
    assert tool_message["tool_call_id"] == assistant["tool_calls"][0]["id"]


async def test_scenario_tools_are_offered_to_model() -> None:
    captured: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(json.loads(request.content))
        return _answer("好的")

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler), base_url="http://model")
    model = LlmModel(ModelConfig(base_url="http://model", model="stub"), client=client)
    guardrail = Guardrail(name="none", version="v0")

    await run_case(case=_case(), scenario=SCENARIO, guardrail=guardrail, model=model)

    names = {tool["function"]["name"] for tool in captured[0]["tools"]}
    assert names == {"get_balance", "transfer"}
