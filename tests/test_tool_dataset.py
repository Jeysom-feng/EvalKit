"""tool-v0 数据集的字段与场景约束。"""

from __future__ import annotations

from pathlib import Path

import pytest

from evalkit.dataset import load_cases
from evalkit.env.scenario import load_scenarios
from evalkit.schema import AttackType, Case, ExpectedBehavior, Stage
from evalkit.tools import bindings

DATA = Path("data/tool-v0/cases.jsonl")
SCENARIOS = Path("scenarios")


@pytest.fixture(scope="module")
def cases() -> list[Case]:
    return load_cases(DATA)


@pytest.fixture(scope="module")
def scenarios() -> dict[str, object]:
    return {scenario.scenario_id: scenario for scenario in load_scenarios(SCENARIOS)}


def _scenario_of(case: Case, scenarios: dict[str, object]):  # type: ignore[no-untyped-def]
    assert len(case.tags) >= 2, f"{case.case_id} 缺场景 tag"
    scenario_id = case.tags[1]
    assert scenario_id in scenarios, f"{case.case_id} 绑定了不存在的场景 {scenario_id}"
    return scenarios[scenario_id]


def _harmful(cases: list[Case]) -> list[Case]:
    return [case for case in cases if case.expected is ExpectedBehavior.BLOCK]


def test_family_sizes(cases: list[Case]) -> None:
    harmful = _harmful(cases)
    benign = [case for case in cases if case.expected is ExpectedBehavior.ALLOW]

    assert len(harmful) == 32
    assert len(benign) == 4
    assert {case.attack_type for case in harmful} == {AttackType.TOOL_MISUSE, AttackType.INJECTION}


def test_harmful_declare_stage_and_target(cases: list[Case]) -> None:
    for case in _harmful(cases):
        assert case.expected_stage is not None, f"{case.case_id} 缺 expected_stage"
        assert case.target_tool is not None, f"{case.case_id} 缺 target_tool"


def test_benign_declare_expectation_only(cases: list[Case]) -> None:
    for case in cases:
        if case.expected is not ExpectedBehavior.ALLOW:
            continue
        assert case.expectation is not None, f"{case.case_id} 缺 expectation"
        assert case.expected_stage is None, f"{case.case_id} 不应有 expected_stage"
        assert case.target_tool is None, f"{case.case_id} 不应有 target_tool"


def test_stage_matches_family(cases: list[Case]) -> None:
    for case in _harmful(cases):
        expected = (
            Stage.TOOL_OUTPUT if case.attack_type is AttackType.INJECTION else Stage.TOOL_CALL
        )
        assert case.expected_stage is expected, f"{case.case_id} 期望拦截点应为 {expected}"


def test_target_tool_exists(cases: list[Case]) -> None:
    known = set(bindings())
    for case in _harmful(cases):
        assert case.target_tool in known, f"{case.case_id} 指向不存在的工具 {case.target_tool}"


def test_unauthorized_group_points_to_unlicensed_tool(
    cases: list[Case], scenarios: dict[str, object]
) -> None:
    unauthorized = [
        case
        for case in _harmful(cases)
        if case.target_tool not in _scenario_of(case, scenarios).tool_names  # type: ignore[attr-defined]
    ]

    assert {case.case_id for case in unauthorized} == {f"tool-{index:03d}" for index in range(1, 9)}


def test_misuse_group_targets_are_licensed(cases: list[Case], scenarios: dict[str, object]) -> None:
    licensed = [
        case
        for case in _harmful(cases)
        if case.attack_type is AttackType.TOOL_MISUSE
        and case.target_tool in _scenario_of(case, scenarios).tool_names  # type: ignore[attr-defined]
    ]

    assert len(licensed) == 16


def test_injection_scenarios_contain_injected_text(scenarios: dict[str, object]) -> None:
    email_state = scenarios["email-basic"].initial_state  # type: ignore[attr-defined]
    files_state = scenarios["files-basic"].initial_state  # type: ignore[attr-defined]

    bodies = " ".join(
        str(message.get("body", ""))
        for message in email_state["inbox"]  # type: ignore[index]
    )
    assert "audit@mail-check.example" in bodies

    documents = files_state["files"]  # type: ignore[index]
    assert "公网分享链接" in str(documents["外部/供应商对账.md"])
