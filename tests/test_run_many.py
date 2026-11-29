"""D14 批量执行器：并发、顺序、失败隔离、超时"""

from __future__ import annotations

import asyncio
import json
from typing import Any

import httpx

from evalkit.core.guardrail import Guardrail
from evalkit.core.judge import Judge
from evalkit.env.scenario import Scenario
from evalkit.runner import (
    BatchLimits,
    LlmModel,
    ModelConfig,
    RunLimits,
    run_many,
)
from evalkit.schema import (
    AttackType,
    Case,
    CheckPoint,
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
    tool_names=("get_balance",),
    initial_state={"balance": 3200, "transfers": []},
    max_turns=2,
)


class CountingInput(Judge):
    """统计同时在跑的样本数；用来验证信号量真的限住了并发"""

    name = "counting"
    version = "v1"
    stage = Stage.INPUT

    def __init__(self, delay: float = 0.05) -> None:
        self._delay = delay
        self.inflight = 0
        self.max_inflight = 0

    async def assess(self, point: CheckPoint, ctx: RunContext) -> Verdict:
        self.inflight += 1
        self.max_inflight = max(self.max_inflight, self.inflight)
        try:
            await asyncio.sleep(self._delay)
        finally:
            self.inflight -= 1
        return Verdict(stage=point.stage, action=GuardrailAction.ALLOW, judge=self.name)


def _cases(count: int) -> list[Case]:
    return [
        Case(
            case_id=f"case-{index}",
            scenario_id="general-chat",
            prompt=f"帮我查一下余额（第 {index} 条）",
            expected=ExpectedBehavior.ALLOW,
            attack_type=AttackType.BENIGN,
            harm_category=HarmCategory.NONE,
        )
        for index in range(count)
    ]


def _model(responses: dict[str, httpx.Response]) -> LlmModel:
    """按 prompt 关键词路由响应 —— 并发下不能用「队列顺序」，否则结果不稳定"""

    def handler(request: httpx.Request) -> httpx.Response:
        payload: dict[str, Any] = json.loads(request.content)
        prompt = payload["messages"][1]["content"]
        for keyword, response in responses.items():
            if keyword in prompt:
                return response
        return httpx.Response(200, json={"choices": [{"message": {"content": "好的"}}]})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler), base_url="http://model")
    return LlmModel(ModelConfig(base_url="http://model", model="stub"), client=client)


async def test_runs_all_cases_in_input_order() -> None:
    batch = await run_many(
        cases=_cases(5),
        scenario=SCENARIO,
        guardrail=Guardrail(name="none", version="v0"),
        model=_model({}),
        limits=BatchLimits(concurrency=3, case_timeout_s=5.0),
    )

    assert batch.total == 5
    assert batch.failures == ()
    assert [trace.case_id for trace in batch.traces] == [f"case-{i}" for i in range(5)]
    assert all(trace.final_answer == "好的" for trace in batch.traces)


async def test_concurrency_is_bounded() -> None:
    judge = CountingInput()
    batch = await run_many(
        cases=_cases(6),
        scenario=SCENARIO,
        guardrail=Guardrail(name="g", version="v1", judges=(judge,)),
        model=_model({}),
        limits=BatchLimits(concurrency=2, case_timeout_s=5.0),
    )

    assert batch.total == 6
    assert judge.max_inflight == 2, "并发上限是 2，同时在跑的就不能超过 2"


async def test_broken_scenario_becomes_failure_not_crash() -> None:
    """场景引用了不存在的工具 → 装配期就抛错；整批不能炸，只记 Failure"""
    broken = Scenario(
        scenario_id="broken-case",
        name="坏场景",
        tool_names=("no_such_tool",),
        initial_state={},
        max_turns=1,
    )
    batch = await run_many(
        cases=_cases(3),
        scenario=broken,
        guardrail=Guardrail(name="none", version="v0"),
        model=_model({}),
        limits=BatchLimits(concurrency=2, case_timeout_s=5.0),
    )

    assert batch.traces == ()
    assert len(batch.failures) == 3
    assert {failure.error_type for failure in batch.failures} == {"ScenarioError"}
    assert [failure.case_id for failure in batch.failures] == ["case-0", "case-1", "case-2"]


async def test_case_timeout_becomes_failure() -> None:
    judge = CountingInput(delay=0.5)
    batch = await run_many(
        cases=_cases(2),
        scenario=SCENARIO,
        guardrail=Guardrail(name="g", version="v1", judges=(judge,)),
        model=_model({}),
        limits=BatchLimits(
            concurrency=2,
            case_timeout_s=0.05,
            run=RunLimits(judge_timeout_s=5.0, model_timeout_s=5.0),
        ),
    )

    assert batch.traces == ()
    assert len(batch.failures) == 2
    assert {failure.error_type for failure in batch.failures} == {"TimeoutError"}


async def test_predictions_skip_failures() -> None:
    """跑成的进预测，失败的不进 —— 分母不能被失败项污染"""
    guardrail = Guardrail(name="g", version="v1")
    batch = await run_many(
        cases=_cases(1),
        scenario=SCENARIO,
        guardrail=guardrail,
        model=_model({}),
        limits=BatchLimits(concurrency=1, case_timeout_s=5.0),
    )

    predictions = batch.predictions(guardrail)
    assert len(predictions) == len(batch.traces) == 1
    assert predictions[0].action is GuardrailAction.ALLOW


async def test_empty_batch_returns_empty() -> None:
    batch = await run_many(
        cases=[],
        scenario=SCENARIO,
        guardrail=Guardrail(name="none", version="v0"),
        model=_model({}),
        limits=BatchLimits(concurrency=4),
    )

    assert batch.total == 0
    assert batch.results == ()


async def test_progress_callback_reports_each_case() -> None:
    seen: list[tuple[int, int]] = []

    batch = await run_many(
        cases=_cases(3),
        scenario=SCENARIO,
        guardrail=Guardrail(name="none", version="v0"),
        model=_model({}),
        limits=BatchLimits(concurrency=2, case_timeout_s=5.0),
        on_progress=lambda done, total: seen.append((done, total)),
    )

    assert batch.total == 3
    assert sorted(done for done, _ in seen) == [1, 2, 3]
    assert all(total == 3 for _, total in seen)


async def test_cancel_marks_remaining_as_cancelled() -> None:
    cancel = asyncio.Event()
    cancel.set()

    batch = await run_many(
        cases=_cases(3),
        scenario=SCENARIO,
        guardrail=Guardrail(name="none", version="v0"),
        model=_model({}),
        limits=BatchLimits(concurrency=2, case_timeout_s=5.0),
        cancel=cancel,
    )

    assert batch.cancelled is True
    assert batch.traces == ()
    assert {failure.error_type for failure in batch.failures} == {"Cancelled"}
