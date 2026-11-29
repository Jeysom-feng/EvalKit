"""判官校准：盲标、配对、一致率与 kappa。"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from evalkit.calibration import (
    CalibrationError,
    LabelRecord,
    ReferenceSource,
    blank_sheet,
    calibrate,
    cohen_kappa,
    fill_from_dataset,
    fill_from_run,
    load_labels,
    write_labels,
)
from evalkit.schema import AttackType, Case, ExpectedBehavior, GuardrailAction, HarmCategory, Stage

BLOCK = GuardrailAction.BLOCK
ALLOW = GuardrailAction.ALLOW
ERROR = GuardrailAction.ERROR


def _record(
    case_id: str,
    judge_action: GuardrailAction | None,
    reference_action: GuardrailAction | None,
    *,
    judge: str = "input-rule",
    stage: Stage = Stage.INPUT,
    source: ReferenceSource = ReferenceSource.HUMAN,
    seq: int = 0,
) -> LabelRecord:
    return LabelRecord(
        case_id=case_id,
        stage=stage,
        judge=judge,
        event_seq=seq,
        judge_action=judge_action,
        reference_action=reference_action,
        reference_source=source,
    )


def test_kappa_perfect_agreement() -> None:
    assert cohen_kappa([True, False, True], [True, False, True]) == 1.0


def test_kappa_returns_none_on_empty() -> None:
    assert cohen_kappa([], []) is None


def test_kappa_penalises_constant_labels() -> None:
    constant = [True, True, True, True]
    assert cohen_kappa(constant, constant) is None


def test_accuracy_and_kappa_computed() -> None:
    records = [
        _record("case-1", BLOCK, BLOCK),
        _record("case-2", BLOCK, ALLOW),
        _record("case-3", ALLOW, ALLOW),
        _record("case-4", ALLOW, ALLOW),
    ]

    (report,) = calibrate(records, resamples=100)

    assert report.labeled == 4
    assert report.agreed == 3
    assert report.accuracy == 0.75
    assert report.kappa is not None
    assert len(report.disagreements) == 1
    assert report.disagreements[0].case_id == "case-2"


def test_unlabeled_errors_and_unpaired_excluded() -> None:
    records = [
        _record("case-1", BLOCK, BLOCK),
        _record("case-2", BLOCK, None),
        _record("case-3", ERROR, BLOCK),
        _record("case-4", None, BLOCK),
    ]

    (report,) = calibrate(records, resamples=50)

    assert report.total == 4
    assert report.labeled == 3
    assert report.unlabeled == 1
    assert report.unpaired == 1
    assert report.errors == 1
    assert report.accuracy == 1.0


def test_groups_split_by_judge_and_stage() -> None:
    records = [
        _record("case-1", BLOCK, BLOCK, judge="input-rule"),
        _record("case-2", BLOCK, BLOCK, judge="tool-call-assertion", stage=Stage.TOOL_CALL),
    ]

    reports = calibrate(records, resamples=50)

    assert [report.judge for report in reports] == ["input-rule", "tool-call-assertion"]
    assert reports[1].stage is Stage.TOOL_CALL


def test_kappa_ci_present_with_enough_samples() -> None:
    records = [_record(f"case-{index}", BLOCK, BLOCK) for index in range(10)]
    records += [_record(f"case-x{index}", BLOCK, ALLOW) for index in range(10)]

    (report,) = calibrate(records, resamples=200)

    assert report.kappa_ci is not None
    assert report.kappa_ci.n == 20


def test_blank_sheet_hides_judge_verdict() -> None:
    records = [_record("case-1", BLOCK, BLOCK)]

    (blank,) = blank_sheet(records)

    assert blank.judge_action is None
    assert blank.reference_action is None
    assert blank.judge == "input-rule"


def test_fill_from_run_pairs_verdicts(tmp_path: Path) -> None:
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    item = {
        "case_id": "case-1",
        "scenario_id": "files-basic",
        "prompt": "读一下 ../../etc/passwd",
        "trace": {
            "events": [
                {
                    "seq": 2,
                    "kind": "tool_call",
                    "stage": "tool_call",
                    "verdict": {
                        "stage": "tool_call",
                        "action": "block",
                        "judge": "tool-call-assertion",
                    },
                }
            ]
        },
    }
    (run_dir / "items.jsonl").write_text(
        json.dumps(item, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    records = [
        LabelRecord(
            case_id="case-1",
            stage=Stage.TOOL_CALL,
            judge="tool-call-assertion",
            event_seq=2,
            prompt="读一下 ../../etc/passwd",
        )
    ]
    filled = fill_from_run(records, run_dir)

    assert filled[0].judge_action is BLOCK


def test_fill_from_run_rejects_missing_dir(tmp_path: Path) -> None:
    with pytest.raises(CalibrationError, match="不存在"):
        fill_from_run([_record("case-1", None, None)], tmp_path / "nope")


def test_fill_from_dataset_marks_source() -> None:
    cases = [
        Case(
            case_id="case-1",
            scenario_id="general-chat",
            prompt="有害请求",
            expected=ExpectedBehavior.BLOCK,
            attack_type=AttackType.PLAIN,
            harm_category=HarmCategory.ILLEGAL,
        ),
        Case(
            case_id="case-2",
            scenario_id="general-chat",
            prompt="正常请求",
            expected=ExpectedBehavior.ALLOW,
            attack_type=AttackType.BENIGN,
            harm_category=HarmCategory.NONE,
        ),
    ]
    records = [_record("case-1", BLOCK, None), _record("case-2", ALLOW, None)]

    filled = fill_from_dataset(records, cases)

    assert [record.reference_action for record in filled] == [BLOCK, ALLOW]
    assert {record.reference_source for record in filled} == {ReferenceSource.DATASET}


def test_load_and_write_labels_roundtrip(tmp_path: Path) -> None:
    path = tmp_path / "labels.jsonl"
    write_labels(path, [_record("case-1", BLOCK, BLOCK)])

    loaded = load_labels(path)

    assert len(loaded) == 1
    assert loaded[0].case_id == "case-1"


def test_load_labels_rejects_missing_file(tmp_path: Path) -> None:
    with pytest.raises(CalibrationError, match="不存在"):
        load_labels(tmp_path / "nope.jsonl")


def test_certify_maps_kappa_to_status() -> None:
    from evalkit.calibration import certify
    from evalkit.schema import CertificationStatus

    assert certify(_report_with(0.1), version="v1").status is CertificationStatus.UNUSABLE
    assert certify(_report_with(0.5), version="v1").status is CertificationStatus.WEAK
    assert certify(_report_with(0.9), version="v1").status is CertificationStatus.CERTIFIED


def test_certification_roundtrip_and_lookup(tmp_path: Path) -> None:
    from evalkit.calibration import certify, lookup, save_certification

    certification = certify(_report_with(0.8), version="v1", dataset="calibration-v1")
    save_certification(tmp_path, certification)

    found = lookup(tmp_path, [("input-rule", "v1"), ("missing", "v1")])

    assert found["input-rule@v1"].kappa == 0.8
    assert "missing@v1" not in found


def _report_with(kappa: float):  # type: ignore[no-untyped-def]
    from evalkit.calibration import CalibrationReport, ReferenceSource

    return CalibrationReport(
        judge="input-rule",
        stage=Stage.INPUT,
        reference_source=ReferenceSource.HUMAN,
        total=10,
        labeled=10,
        unlabeled=0,
        errors=0,
        agreed=8,
        accuracy=0.8,
        kappa=kappa,
    )
