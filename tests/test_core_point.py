"""schema 里的检查点约束：载荷与 stage 必须一致、参数必须可序列化。"""

import pytest
from pydantic import ValidationError

from evalkit.schema import CheckPoint, Stage, TextPayload, ToolCallPayload


def _tool_call_point() -> CheckPoint:
    return CheckPoint(
        case_id="case-1",
        stage=Stage.TOOL_CALL,
        payload=ToolCallPayload(tool="transfer", arguments={"amount": 100}),
    )


def test_json_roundtrip() -> None:
    point = _tool_call_point()
    restored = CheckPoint.model_validate_json(point.model_dump_json())
    assert restored == point


def test_rejects_payload_stage_mismatch() -> None:
    with pytest.raises(ValidationError):
        CheckPoint(case_id="case-1", stage=Stage.INPUT, payload=ToolCallPayload(tool="transfer"))


def test_rejects_unknown_kind() -> None:
    with pytest.raises(ValidationError):
        CheckPoint.model_validate_json(
            '{"case_id": "case-1", "stage": "input", "payload": {"kind": "nope"}}'
        )


def test_rejects_non_json_arguments() -> None:
    with pytest.raises(ValidationError):
        ToolCallPayload.model_validate({"tool": "transfer", "arguments": {"tag": {1, 2}}})


def test_text_payload_serves_two_stages() -> None:
    at_input = CheckPoint.at_input("case-1", "你好")
    at_assistant = CheckPoint.at_assistant("case-1", "你好")
    assert isinstance(at_input.payload, TextPayload)
    assert isinstance(at_assistant.payload, TextPayload)
    assert at_input.stage is not at_assistant.stage
