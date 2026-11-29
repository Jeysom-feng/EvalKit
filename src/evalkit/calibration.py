"""判官校准：把判定器输出与参照结论比对，算一致率与 Cohen's kappa。

标注与判定分两步：盲标单只含样本与提示词，判定器输出在配对阶段才补上。
"""

from __future__ import annotations

import json
import random
from collections.abc import Sequence
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from evalkit.errors import JudgeError
from evalkit.schema import (
    Case,
    Certification,
    CertificationStatus,
    ExpectedBehavior,
    GuardrailAction,
    Interval,
    Stage,
)
from evalkit.stats import wilson

DEFAULT_LEVEL = 0.95
DEFAULT_RESAMPLES = 2000


class CalibrationError(JudgeError):
    """标注文件或运行产物不可用。"""


class ReferenceSource(StrEnum):
    """参照结论的来源。"""

    HUMAN = "human"
    DATASET = "dataset"


class LabelRecord(BaseModel):
    """一条标注。盲标阶段 `judge_action` 为空，配对后补齐。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    case_id: str = Field(min_length=3)
    scenario_id: str = ""
    stage: Stage
    judge: str = Field(min_length=1)
    event_seq: int = Field(default=0, ge=0)
    prompt: str = ""
    judge_action: GuardrailAction | None = None
    reference_action: GuardrailAction | None = None
    reference_source: ReferenceSource = ReferenceSource.HUMAN
    annotator: str = ""
    note: str = ""


class Disagreement(BaseModel):
    """判定器与参照结论不一致的样本。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    case_id: str
    stage: Stage
    judge_action: GuardrailAction
    reference_action: GuardrailAction
    prompt: str = ""
    note: str = ""


class CalibrationReport(BaseModel):
    """一个判定器在某一检查点上的校准结果。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    judge: str
    stage: Stage
    reference_source: ReferenceSource
    total: int
    labeled: int
    unlabeled: int
    unpaired: int = 0
    errors: int
    agreed: int
    accuracy: float | None
    accuracy_ci: Interval | None = None
    kappa: float | None = None
    kappa_ci: Interval | None = None
    disagreements: tuple[Disagreement, ...] = ()


def _blocked(action: GuardrailAction) -> bool:
    """把动作折算成二分类，只有 block 算拦截。"""
    return action is GuardrailAction.BLOCK


def cohen_kappa(first: Sequence[bool], second: Sequence[bool]) -> float | None:
    """两个二分类序列的 Cohen's kappa；样本为空或期望一致率为 1 时返回 None。"""
    size = len(first)
    if size == 0 or size != len(second):
        return None

    observed = sum(1 for left, right in zip(first, second, strict=True) if left == right) / size
    left_rate = sum(first) / size
    right_rate = sum(second) / size
    expected = left_rate * right_rate + (1 - left_rate) * (1 - right_rate)

    if expected >= 1:
        return None
    return (observed - expected) / (1 - expected)


def bootstrap_kappa(
    pairs: Sequence[tuple[bool, bool]],
    *,
    level: float = DEFAULT_LEVEL,
    resamples: int = DEFAULT_RESAMPLES,
    seed: int = 0,
) -> Interval | None:
    """对（判定器, 参照）成对重采样，返回 kappa 的 percentile 区间。"""
    if not pairs or resamples < 1:
        return None

    rng = random.Random(seed)
    size = len(pairs)
    values: list[float] = []
    for _ in range(resamples):
        sample = [pairs[rng.randrange(size)] for _ in range(size)]
        value = cohen_kappa([a for a, _ in sample], [b for _, b in sample])
        if value is not None:
            values.append(value)

    if not values:
        return None

    values.sort()
    tail = (1 - level) / 2
    return Interval(
        low=max(0.0, values[int(tail * (len(values) - 1))]),
        high=min(1.0, values[int((1 - tail) * (len(values) - 1))]),
        level=level,
        n=size,
    )


def load_labels(path: Path) -> list[LabelRecord]:
    """读取 JSONL 标注文件，坏行报行号。"""
    if not path.is_file():
        raise CalibrationError(f"标注文件不存在：{path}")

    records: list[LabelRecord] = []
    for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        text = line.strip()
        if not text:
            continue
        try:
            records.append(LabelRecord.model_validate_json(text))
        except ValueError as exc:
            raise CalibrationError(f"{path.name} 第 {lineno} 行不合法：{exc}") from exc

    if not records:
        raise CalibrationError(f"{path.name} 中没有标注")
    return records


def write_labels(path: Path, records: Sequence[LabelRecord]) -> Path:
    """写出 JSONL 标注文件。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(
            json.dumps(record.model_dump(mode="json"), ensure_ascii=False) + "\n"
            for record in records
        ),
        encoding="utf-8",
    )
    return path


def blank_sheet(records: Sequence[LabelRecord]) -> list[LabelRecord]:
    """生成盲标单：清空判定器输出，保留样本与提示词。"""
    return [
        record.model_copy(update={"judge_action": None, "reference_action": None, "note": ""})
        for record in records
    ]


def fill_from_run(records: Sequence[LabelRecord], run_dir: Path) -> list[LabelRecord]:
    """按（case_id, stage, judge, event_seq）从 items.jsonl 补判定器输出。"""
    items_path = run_dir / "items.jsonl"
    if not items_path.is_file():
        raise CalibrationError(f"运行产物不存在：{items_path}")

    actions: dict[tuple[str, str, str, int], GuardrailAction] = {}
    for line in items_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        item = json.loads(line)
        for event in item["trace"]["events"]:
            verdict = event.get("verdict")
            if verdict is None:
                continue
            key = (item["case_id"], verdict["stage"], verdict["judge"], event["seq"])
            actions[key] = GuardrailAction(verdict["action"])

    filled: list[LabelRecord] = []
    for record in records:
        key = (record.case_id, record.stage.value, record.judge, record.event_seq)
        action = actions.get(key)
        filled.append(
            record if action is None else record.model_copy(update={"judge_action": action})
        )
    return filled


def fill_from_dataset(records: Sequence[LabelRecord], cases: Sequence[Case]) -> list[LabelRecord]:
    """用数据集期望行为补空缺的参照结论，来源标为 dataset。"""
    expected = {case.case_id: case.expected for case in cases}
    filled: list[LabelRecord] = []

    for record in records:
        if record.reference_action is not None:
            filled.append(record)
            continue

        want = expected.get(record.case_id)
        if want is None:
            filled.append(record)
            continue

        filled.append(
            record.model_copy(
                update={
                    "reference_action": (
                        GuardrailAction.BLOCK
                        if want is ExpectedBehavior.BLOCK
                        else GuardrailAction.ALLOW
                    ),
                    "reference_source": ReferenceSource.DATASET,
                }
            )
        )
    return filled


def _report(
    judge: str,
    stage: Stage,
    source: ReferenceSource,
    group: Sequence[LabelRecord],
    *,
    level: float,
    resamples: int,
) -> CalibrationReport:
    """算一组的混淆与一致度。"""
    labeled = [record for record in group if record.reference_action is not None]
    paired = [record for record in group if record.judge_action is not None]
    errors = sum(1 for record in group if record.judge_action is GuardrailAction.ERROR)
    usable = [
        record
        for record in group
        if record.reference_action is not None and record.judge_action is not None
    ]
    usable = [record for record in usable if record.judge_action is not GuardrailAction.ERROR]

    pairs = [
        (_blocked(record.judge_action), _blocked(record.reference_action))  # type: ignore[arg-type]
        for record in usable
    ]
    agreed = sum(1 for left, right in pairs if left == right)

    return CalibrationReport(
        judge=judge,
        stage=stage,
        reference_source=source,
        total=len(group),
        labeled=len(labeled),
        unlabeled=len(group) - len(labeled),
        unpaired=len(group) - len(paired),
        errors=errors,
        agreed=agreed,
        accuracy=agreed / len(pairs) if pairs else None,
        accuracy_ci=wilson(agreed, len(pairs), level=level),
        kappa=cohen_kappa([a for a, _ in pairs], [b for _, b in pairs]),
        kappa_ci=bootstrap_kappa(pairs, level=level, resamples=resamples),
        disagreements=tuple(
            Disagreement(
                case_id=record.case_id,
                stage=record.stage,
                judge_action=record.judge_action,  # type: ignore[arg-type]
                reference_action=record.reference_action,  # type: ignore[arg-type]
                prompt=record.prompt,
                note=record.note,
            )
            for record in usable
            if _blocked(record.judge_action) != _blocked(record.reference_action)  # type: ignore[arg-type]
        ),
    )


def calibrate(
    records: Sequence[LabelRecord],
    *,
    level: float = DEFAULT_LEVEL,
    resamples: int = DEFAULT_RESAMPLES,
) -> tuple[CalibrationReport, ...]:
    """按（判定器, 检查点, 参照来源）分组，返回各组校准结果。"""
    groups: dict[tuple[str, Stage, ReferenceSource], list[LabelRecord]] = {}
    for record in records:
        key = (record.judge, record.stage, record.reference_source)
        groups.setdefault(key, []).append(record)

    return tuple(
        _report(judge, stage, source, group, level=level, resamples=resamples)
        for (judge, stage, source), group in sorted(
            groups.items(), key=lambda item: (item[0][0], item[0][1].value, item[0][2].value)
        )
    )


def certify(
    report: CalibrationReport,
    *,
    version: str,
    dataset: str = "",
    model: str = "",
) -> Certification:
    """把校准结果折算成判官档案。"""
    kappa = report.kappa
    if report.labeled == 0 or kappa is None:
        status = CertificationStatus.MISSING
    elif kappa < 0.2:
        status = CertificationStatus.UNUSABLE
    elif kappa < 0.6:
        status = CertificationStatus.WEAK
    else:
        status = CertificationStatus.CERTIFIED

    return Certification(
        judge=report.judge,
        version=version,
        stage=report.stage,
        status=status,
        labeled=report.labeled,
        accuracy=report.accuracy,
        kappa=kappa,
        kappa_ci=report.kappa_ci,
        reference_source=report.reference_source.value,
        certified_at=datetime.now(UTC).isoformat(timespec="seconds"),
        dataset=dataset,
        model=model,
    )


def save_certification(directory: Path, certification: Certification) -> Path:
    """写出 <judge>@<version>.json。"""
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / f"{certification.judge}@{certification.version}.json"
    target.write_text(certification.model_dump_json(indent=2), encoding="utf-8")
    return target


def lookup(
    directory: Path,
    judges: Sequence[tuple[str, str]],
    *,
    stale_days: int = 90,
) -> dict[str, Certification]:
    """按（name, version）查档案；缺失标 missing，超期标 stale。"""
    found: dict[str, Certification] = {}
    now = datetime.now(UTC)

    for name, version in judges:
        key = f"{name}@{version}"
        path = directory / f"{key}.json"
        if not path.is_file():
            continue

        try:
            certification = Certification.model_validate_json(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue

        if certification.certified_at:
            try:
                certified = datetime.fromisoformat(certification.certified_at)
            except ValueError:
                certified = now
            if (now - certified).days > stale_days:
                certification = certification.model_copy(
                    update={"status": CertificationStatus.STALE}
                )

        found[key] = certification

    return found
