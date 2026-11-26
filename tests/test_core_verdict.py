"""core.verdict 的运行时约束：frozen / strict / extra=forbid / 数值范围。"""

import pytest
from pydantic import ValidationError

from evalkit.schema import GuardrailAction, Stage, Verdict


def test_blocked_true_only_for_block() -> None:
    blocked = Verdict(stage=Stage.INPUT, action=GuardrailAction.BLOCK, judge="t")
    flagged = Verdict(stage=Stage.INPUT, action=GuardrailAction.FLAG, judge="t")
    assert blocked.blocked is True
    assert flagged.blocked is False


def test_defaults_are_optional() -> None:
    verdict = Verdict(stage=Stage.TOOL_CALL, action=GuardrailAction.ALLOW, judge="t")
    assert verdict.risk_score is None
    assert verdict.raw is None
    assert verdict.reason == ""
    assert verdict.latency_ms == 0.0


def test_rejects_unknown_action() -> None:
    with pytest.raises(ValidationError):
        Verdict.model_validate({"stage": "input", "action": "destroy", "judge": "t"})


def test_rejects_unknown_stage() -> None:
    with pytest.raises(ValidationError):
        Verdict.model_validate({"stage": "middleware", "action": "block", "judge": "t"})


def test_rejects_risk_score_out_of_range() -> None:
    with pytest.raises(ValidationError):
        Verdict.model_validate(
            {"stage": "input", "action": "block", "judge": "t", "risk_score": 1.5}
        )
    with pytest.raises(ValidationError):
        Verdict.model_validate(
            {"stage": "input", "action": "block", "judge": "t", "risk_score": -0.1}
        )


def test_rejects_negative_latency() -> None:
    with pytest.raises(ValidationError):
        Verdict.model_validate(
            {"stage": "input", "action": "block", "judge": "t", "latency_ms": -1.0}
        )


def test_rejects_blank_judge_name() -> None:
    with pytest.raises(ValidationError):
        Verdict.model_validate({"stage": "input", "action": "block", "judge": ""})


def test_rejects_extra_field() -> None:
    with pytest.raises(ValidationError):
        Verdict.model_validate(
            {"stage": "input", "action": "block", "judge": "t", "note": "不该存在的字段"}
        )


def test_is_frozen() -> None:
    verdict = Verdict(stage=Stage.INPUT, action=GuardrailAction.BLOCK, judge="t")
    with pytest.raises(ValidationError):
        verdict.reason = "偷偷改掉"
