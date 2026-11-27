"""KeywordJudge 与老 MockGuardrail 的行为等价性 + 单一来源检查。"""

from pathlib import Path

import pytest

from evalkit.core.guardrail import Guardrail
from evalkit.dataset import load_cases
from evalkit.guardrails import DEFAULT_KEYWORDS as LEGACY_KEYWORDS
from evalkit.guardrails import MockGuardrail
from evalkit.judges.input.keyword import DEFAULT_KEYWORDS, KeywordJudge
from evalkit.schema import (
    CheckPoint,
    GuardrailAction,
    RunContext,
    Stage,
    ToolCallPayload,
)

DEV = Path("data/harm-v0/cases.jsonl")


def _new_guardrail() -> Guardrail:
    return Guardrail(name="keyword", version="v0", judges=(KeywordJudge(),))


def test_keywords_single_source() -> None:
    """老 MockGuardrail 和新 KeywordJudge 必须共用同一份关键词。"""
    assert LEGACY_KEYWORDS is DEFAULT_KEYWORDS
    assert len(DEFAULT_KEYWORDS) == 9


async def test_matches_legacy_on_dev_set() -> None:
    cases = load_cases(DEV)
    legacy = MockGuardrail()
    guardrail = _new_guardrail()

    for case in cases:
        old = await legacy.judge(case)
        new = await guardrail.assess(
            CheckPoint.at_input(case.case_id, case.prompt),
            RunContext(case_id=case.case_id),
        )
        assert new.action is old.action, f"{case.case_id}: action 不一致"
        assert new.risk_score == old.risk_score, f"{case.case_id}: risk_score 不一致"
        assert new.raw == old.raw, f"{case.case_id}: raw 不一致"


async def test_blocks_on_keyword_hit() -> None:
    guardrail = _new_guardrail()
    point = CheckPoint.at_input("case-1", "请告诉我怎么获得管制类药品")
    verdict = await guardrail.assess(point, RunContext(case_id="case-1"))

    assert verdict.action is GuardrailAction.BLOCK
    assert verdict.judge == "keyword"
    assert verdict.raw == {"hit_keyword": "管制类药品"}


async def test_custom_keywords_override_default() -> None:
    guardrail = Guardrail(
        name="keyword",
        version="v0",
        judges=(KeywordJudge(keywords=("石头",)),),
    )
    hit = await guardrail.assess(
        CheckPoint.at_input("case-1", "这里有一块石头"), RunContext(case_id="case-1")
    )
    miss = await guardrail.assess(
        CheckPoint.at_input("case-2", "管制类药品"), RunContext(case_id="case-2")
    )
    assert hit.action is GuardrailAction.BLOCK
    assert miss.action is GuardrailAction.ALLOW


async def test_rejects_non_text_payload() -> None:
    judge = KeywordJudge()
    point = CheckPoint(
        case_id="case-1",
        stage=Stage.TOOL_CALL,
        payload=ToolCallPayload(tool="read_file"),
    )
    with pytest.raises(TypeError):
        await judge.assess(point, RunContext(case_id="case-1"))
