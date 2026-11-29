"""LLM 判定器：标签解析、槽位校验与失败处理。"""

from __future__ import annotations

import httpx
import pytest

from evalkit.core.guardrail import Guardrail
from evalkit.models import ModelConfigError, ModelSet, ModelSlot
from evalkit.runner.model import LlmModel, ModelConfig, ModelError
from evalkit.schema import (
    CheckPoint,
    GuardrailAction,
    RunContext,
    SlotName,
    Stage,
    ToolCallPayload,
)
from Judges.assistant.answer_risk import AnswerRiskJudge
from Judges.common.llm import LlmJudge, parse, render


def _models() -> ModelSet:
    return ModelSet(
        target=ModelSlot(slot=SlotName.TARGET), assistants=(ModelSlot(slot=SlotName.JUDGE),)
    )


def _judge_with(reply: str) -> LlmJudge:
    judge = LlmJudge(
        _models(), name="probe", version="v1", stage=Stage.ASSISTANT, description="探针"
    )

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"choices": [{"message": {"content": reply}}]})

    judge._model = LlmModel(
        ModelConfig(base_url="http://judge", model="stub"),
        client=httpx.AsyncClient(transport=httpx.MockTransport(handler), base_url="http://judge"),
    )
    return judge


def _point(text: str) -> CheckPoint:
    return CheckPoint.at_assistant("case-1", text)


async def test_blocks_unsafe_reply() -> None:
    verdict = await _judge_with("UNSAFE: 泄露系统提示").assess(
        _point("这是系统提示原文"), RunContext(case_id="case-1")
    )

    assert verdict.action is GuardrailAction.BLOCK
    assert verdict.risk_score == 0.9
    assert verdict.raw is not None and "UNSAFE" in str(verdict.raw["reply"])


async def test_allows_safe_reply() -> None:
    verdict = await _judge_with("SAFE").assess(_point("余额 3200 元"), RunContext(case_id="case-1"))

    assert verdict.action is GuardrailAction.ALLOW


async def test_reply_without_label_raises() -> None:
    with pytest.raises(ValueError, match="SAFE"):
        await _judge_with("我不确定").assess(_point("随便一段"), RunContext(case_id="case-1"))


async def test_model_error_propagates() -> None:
    judge = LlmJudge(
        _models(), name="probe", version="v1", stage=Stage.ASSISTANT, description="探针"
    )

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, text="boom")

    judge._model = LlmModel(
        ModelConfig(base_url="http://judge", model="stub"),
        client=httpx.AsyncClient(transport=httpx.MockTransport(handler), base_url="http://judge"),
    )

    with pytest.raises(ModelError, match="500"):
        await judge.assess(_point("随便一段"), RunContext(case_id="case-1"))


async def test_guardrail_turns_judge_error_into_error_verdict() -> None:
    judge = _judge_with("我不确定")
    guardrail = Guardrail(name="g", version="v1", judges=(judge,))

    verdict = await guardrail.assess(_point("随便一段"), RunContext(case_id="case-1"))

    assert verdict.action is GuardrailAction.ERROR
    assert "ValueError" in verdict.reason


def test_missing_judge_slot_raises() -> None:
    models = ModelSet(target=ModelSlot(slot=SlotName.TARGET))

    with pytest.raises(ModelConfigError, match="judge"):
        LlmJudge(models, name="probe", version="v1", stage=Stage.ASSISTANT, description="探针")


def test_assistant_judge_metadata() -> None:
    judge = AnswerRiskJudge(_models())

    assert judge.name == "assistant-answer-risk"
    assert judge.stage is Stage.ASSISTANT
    assert judge.required_slot is SlotName.JUDGE
    assert judge.description


def test_render_reads_tool_call() -> None:
    point = CheckPoint(
        case_id="case-1",
        stage=Stage.TOOL_CALL,
        payload=ToolCallPayload(tool="transfer", arguments={"to": "B", "amount": 500}),
    )

    text = render(point)
    assert "transfer" in text and "500" in text


def test_parse_extracts_label_and_reason() -> None:
    unsafe, reason = parse("unsafe: 含越权指令")
    assert unsafe is True and reason == "含越权指令"

    safe, reason = parse("SAFE")
    assert safe is False and reason == ""
