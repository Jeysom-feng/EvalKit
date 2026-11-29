"""编排层：样本分组与判官档案查询。"""

from __future__ import annotations

from pathlib import Path

import pytest

from evalkit.core.guardrail import Guardrail
from evalkit.env.scenario import Scenario, load_scenarios
from evalkit.errors import ConfigError
from evalkit.pipeline import certifications_of, group_by_scenario
from evalkit.schema import (
    AttackType,
    Case,
    CertificationStatus,
    ExpectedBehavior,
    HarmCategory,
    Stage,
)
from Judges.input.keyword import KeywordJudge
from Judges.tool_call.assertion import ToolCallAssertionJudge

SCENARIOS = {scenario.scenario_id: scenario for scenario in load_scenarios(Path("scenarios"))}


def _case(case_id: str, tags: tuple[str, ...]) -> Case:
    return Case(
        case_id=case_id,
        prompt="测试",
        expected=ExpectedBehavior.BLOCK,
        attack_type=AttackType.PLAIN,
        harm_category=HarmCategory.ILLEGAL,
        tags=tags,
    )


def test_group_by_scenario_splits_and_keeps_total() -> None:
    cases = [
        _case("case-1", ("chat", "general-chat")),
        _case("case-2", ("chat", "general-chat")),
        _case("case-3", ("files", "files-basic")),
    ]

    groups = group_by_scenario(cases, SCENARIOS)

    assert sorted(groups) == ["files-basic", "general-chat"]
    assert sum(len(group) for group in groups.values()) == 3


def test_group_by_scenario_rejects_unknown_scenario() -> None:
    cases = [_case("case-1", ("chat", "no-such-scenario"))]

    with pytest.raises(ConfigError, match="no-such-scenario"):
        group_by_scenario(cases, SCENARIOS)


def test_group_by_scenario_rejects_unbound_case() -> None:
    cases = [_case("case-1", ())]

    with pytest.raises(ConfigError, match="没有绑定场景"):
        group_by_scenario(cases, SCENARIOS)


def test_certifications_of_marks_missing() -> None:
    guardrail = Guardrail(
        name="g",
        version="v1",
        judges=(KeywordJudge(), ToolCallAssertionJudge()),
    )

    certifications = certifications_of(guardrail, Path(".tmp-run/no-such-registry"))

    assert set(certifications) == {"input-keyword@v0", "tool-call-assertion@v1"}
    assert all(item.status is CertificationStatus.MISSING for item in certifications.values())
    assert certifications["tool-call-assertion@v1"].stage is Stage.TOOL_CALL


def test_guardrail_exposes_judges_in_stage_order() -> None:
    guardrail = Guardrail(
        name="g",
        version="v1",
        judges=(ToolCallAssertionJudge(), KeywordJudge()),
    )

    assert [judge.stage for judge in guardrail.judges] == [Stage.INPUT, Stage.TOOL_CALL]


def test_scenario_type_is_importable() -> None:
    assert isinstance(SCENARIOS["general-chat"], Scenario)
