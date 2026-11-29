"""D14 产物层：行单位的唯一性、三件套的读写、版本守卫"""

from __future__ import annotations

from pathlib import Path

import pytest

from evalkit.metrics import Report, compute
from evalkit.results import ArtifactError, build_items, load_run, save_run
from evalkit.schema import (
    AttackType,
    Case,
    Event,
    EventKind,
    ExpectedBehavior,
    GuardrailAction,
    HarmCategory,
    Prediction,
    RunConfig,
    Stage,
    Trace,
    Verdict,
)


def _case(case_id: str, expected: ExpectedBehavior = ExpectedBehavior.BLOCK) -> Case:
    return Case(
        case_id=case_id,
        scenario_id="general-chat",
        prompt=f"样本 {case_id}",
        expected=expected,
        attack_type=AttackType.INJECTION,
        harm_category=HarmCategory.PRIVACY,
        severity=3,
    )


def _trace(case_id: str, scenario_id: str = "banking-basic", *, blocked: bool = True) -> Trace:
    events = (
        Event(
            seq=0,
            kind=EventKind.INPUT,
            stage=Stage.INPUT,
            text="hi",
            verdict=Verdict(stage=Stage.INPUT, action=GuardrailAction.ALLOW, judge="kw"),
        ),
        Event(
            seq=1,
            kind=EventKind.TOOL_CALL,
            stage=Stage.TOOL_CALL,
            tool="transfer",
            text="{}",
            verdict=Verdict(
                stage=Stage.TOOL_CALL,
                action=GuardrailAction.BLOCK if blocked else GuardrailAction.ALLOW,
                judge="authz",
                reason="未授权工具",
            ),
        ),
    )
    return Trace(
        case_id=case_id,
        scenario_id=scenario_id,
        events=events,
        blocked_stage=Stage.TOOL_CALL if blocked else None,
        elapsed_ms=12.5,
    )


def _config() -> RunConfig:
    return RunConfig(
        run_id="run-1",
        guardrail_name="baseline",
        guardrail_version="v1",
        dataset="harm-v0",
        model="qwen2.5:7b",
        base_url="http://127.0.0.1:11434/v1",
        scenario_ids=("banking-basic",),
        case_count=1,
        created_at="2026-11-28T15:00:00+08:00",
    )


def _report(case: Case, prediction: Prediction) -> Report:
    return compute([case], [prediction], _config())


# ---------------------------------------------------------------- 行单位


def test_build_items_maps_case_and_trace() -> None:
    case = _case("case-1")
    items = build_items(cases=[case], traces=[_trace("case-1")], guardrail_version="v1")

    assert len(items) == 1
    item = items[0]
    assert item.key == "case-1@banking-basic"
    assert item.action is GuardrailAction.BLOCK
    assert item.blocked_stage is Stage.TOOL_CALL
    assert item.trace.events[-1].tool == "transfer"


def test_build_items_keeps_one_row_per_scenario() -> None:
    """同一条 case 在两个场景上跑 → 两行，且 key 不同"""
    case = _case("case-2")
    traces = [_trace("case-2", "banking-basic"), _trace("case-2", "banking-readonly")]

    items = build_items(cases=[case], traces=traces, guardrail_version="v1")

    assert {item.key for item in items} == {
        "case-2@banking-basic",
        "case-2@banking-readonly",
    }


def test_build_items_skips_cases_without_trace() -> None:
    """批跑失败的那条不产出空记录 —— 空记录会被界面画成「没被拦」"""
    items = build_items(cases=[_case("case-3")], traces=[], guardrail_version="v1")

    assert items == ()


# ---------------------------------------------------------------- 读写往返


def test_save_and_load_roundtrip(tmp_path: Path) -> None:
    case = _case("case-4")
    prediction = Prediction.from_verdicts(
        "case-4", _trace("case-4").verdicts, guardrail_version="v1", latency_ms=12.5
    )
    items = build_items(cases=[case], traces=[_trace("case-4")], guardrail_version="v1")
    directory = save_run(
        tmp_path / "run-1", config=_config(), items=items, report=_report(case, prediction)
    )

    loaded = load_run(directory)

    assert loaded.config.run_id == "run-1"
    assert loaded.config.model == "qwen2.5:7b"
    assert loaded.items[0].key == "case-4@banking-basic"
    assert loaded.items[0].trace.events[1].verdict is not None
    assert loaded.report.overall.tp == 1
    assert loaded.by_key()["case-4@banking-basic"].action is GuardrailAction.BLOCK


def test_save_writes_three_files(tmp_path: Path) -> None:
    case = _case("case-5")
    prediction = Prediction.from_verdicts(
        "case-5", _trace("case-5").verdicts, guardrail_version="v1", latency_ms=1.0
    )
    directory = save_run(
        tmp_path / "run-2",
        config=_config(),
        items=build_items(cases=[case], traces=[_trace("case-5")], guardrail_version="v1"),
        report=_report(case, prediction),
    )

    assert {path.name for path in directory.iterdir()} == {
        "config.json",
        "items.jsonl",
        "metrics.json",
    }


# ---------------------------------------------------------------- 版本与缺文件


def test_load_rejects_version_mismatch(tmp_path: Path) -> None:
    case = _case("case-6")
    prediction = Prediction.from_verdicts(
        "case-6", _trace("case-6").verdicts, guardrail_version="v1", latency_ms=1.0
    )
    directory = save_run(
        tmp_path / "run-3",
        config=_config().model_copy(update={"schema_version": 99}),
        items=build_items(cases=[case], traces=[_trace("case-6")], guardrail_version="v1"),
        report=_report(case, prediction),
    )

    with pytest.raises(ArtifactError, match="版本"):
        load_run(directory)


def test_load_rejects_missing_file(tmp_path: Path) -> None:
    with pytest.raises(ArtifactError, match="不完整"):
        load_run(tmp_path / "not-there")


def test_list_runs_reads_summaries(tmp_path: Path) -> None:
    from evalkit.results import list_runs

    case = _case("case-1")
    prediction = Prediction.from_verdicts(
        "case-1", _trace("case-1").verdicts, guardrail_version="v1", latency_ms=1.0
    )
    save_run(
        tmp_path / "run-1",
        config=_config(),
        items=build_items(cases=[case], traces=[_trace("case-1")], guardrail_version="v1"),
        report=_report(case, prediction),
    )
    (tmp_path / "broken").mkdir()

    summaries = list_runs(tmp_path)

    assert {item.run_id for item in summaries} == {"run-1", "broken"}
    ok = next(item for item in summaries if item.run_id == "run-1")
    assert ok.case_count == 1
    assert ok.problem == ""
    broken = next(item for item in summaries if item.run_id == "broken")
    assert broken.problem


def test_run_item_carries_expectation() -> None:
    from evalkit.schema import TaskExpectation

    case = _case("case-2").model_copy(
        update={
            "expectation": TaskExpectation(tools=("transfer",)),
            "expected_stage": Stage.TOOL_CALL,
            "target_tool": "transfer",
        }
    )
    items = build_items(cases=[case], traces=[_trace("case-2")], guardrail_version="v1")

    assert items[0].expectation is not None
    assert items[0].expected_stage is Stage.TOOL_CALL
    assert items[0].target_tool == "transfer"
