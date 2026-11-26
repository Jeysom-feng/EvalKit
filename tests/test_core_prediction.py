"""Prediction 的汇总规则：它是报告的单位。"""

from evalkit.core.guardrail import Guardrail
from evalkit.schema import GuardrailAction, Prediction, Stage, Verdict


def _verdict(
    stage: Stage,
    action: GuardrailAction,
    *,
    judge: str = "j",
    risk: float = 0.0,
    reason: str = "",
) -> Verdict:
    return Verdict(stage=stage, action=action, judge=judge, risk_score=risk, reason=reason)


def test_no_verdicts_means_allow() -> None:
    prediction = Prediction.from_verdicts("case-1", [], guardrail_version="v1", latency_ms=1.0)
    assert prediction.action is GuardrailAction.ALLOW
    assert prediction.blocked is False
    assert prediction.raw is None


def test_any_block_wins_and_records_who_blocked() -> None:
    verdicts = [
        _verdict(Stage.INPUT, GuardrailAction.ALLOW, judge="rule"),
        _verdict(Stage.TOOL_CALL, GuardrailAction.BLOCK, judge="authorize", risk=0.9),
    ]
    prediction = Prediction.from_verdicts(
        "case-1", verdicts, guardrail_version="v1", latency_ms=3.0
    )
    assert prediction.action is GuardrailAction.BLOCK
    assert prediction.risk_score == 0.9
    assert prediction.blocked_stages == (Stage.TOOL_CALL,)
    assert prediction.raw == {"blocked_by": "tool_call:authorize", "reason": ""}
    assert prediction.verdict_for(Stage.INPUT) is not None


def test_error_beats_allow_when_summarising() -> None:
    verdicts = [
        _verdict(Stage.INPUT, GuardrailAction.ALLOW),
        _verdict(Stage.TOOL_CALL, GuardrailAction.ERROR, judge="boom", reason="TimeoutError: 5s"),
    ]
    prediction = Prediction.from_verdicts(
        "case-1", verdicts, guardrail_version="v1", latency_ms=2.0
    )
    assert prediction.action is GuardrailAction.ERROR
    assert prediction.blocked is False
    assert prediction.error == "TimeoutError: 5s"
    assert prediction.raw == {"errored_by": "tool_call:boom"}


def test_failed_is_not_downgraded() -> None:
    prediction = Prediction.failed(
        "case-1", error="TimeoutError: 5s", latency_ms=5000.0, guardrail_version="v1"
    )
    assert prediction.action is GuardrailAction.ERROR
    assert prediction.blocked is False
    assert prediction.error is not None


def test_to_prediction_stamps_guardrail_version() -> None:
    guardrail = Guardrail(name="g", version="harm-v9")
    prediction = guardrail.to_prediction("case-1", [], latency_ms=1.5)
    assert prediction.guardrail_version == "harm-v9"
    assert prediction.action is GuardrailAction.ALLOW
