"""一次完整评测的编排：取数、分组、跑批、汇总、查档案、落盘。"""

from __future__ import annotations

import asyncio
from collections import defaultdict
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from evalkit.calibration import lookup
from evalkit.catalog import DatasetEntry
from evalkit.core.guardrail import Guardrail
from evalkit.env.scenario import Scenario
from evalkit.errors import ConfigError
from evalkit.metrics import attach_trace_metrics, compute
from evalkit.models import ModelSet
from evalkit.results import RunArtifact, build_items, load_run, save_run
from evalkit.runner.run_many import Batch, BatchLimits, run_many
from evalkit.schema import Case, Certification, RunConfig, SlotName, Trace


@dataclass(frozen=True, slots=True)
class Progress:
    """编排进度，界面据此刷新。"""

    phase: str  # loading / running / scoring / saving
    done: int
    total: int
    detail: str = ""


ProgressSink = Callable[[Progress], None]


def group_by_scenario(
    cases: Sequence[Case],
    scenarios: Mapping[str, Scenario],
) -> dict[str, list[Case]]:
    """按 tags 的第二个元素分组，缺场景直接报错。"""
    groups: dict[str, list[Case]] = defaultdict(list)
    for case in cases:
        if len(case.tags) < 2:
            raise ConfigError(f"{case.case_id} 没有绑定场景")
        scenario_id = case.tags[1]
        if scenario_id not in scenarios:
            raise ConfigError(f"{case.case_id} 绑定了不存在的场景 {scenario_id}")
        groups[scenario_id].append(case)
    return dict(groups)


def certifications_of(
    guardrail: Guardrail,
    directory: Path,
) -> dict[str, Certification]:
    """按判定器的 name@version 查档案，缺的给占位。"""
    judges = guardrail.judges
    pairs = [(judge.name, judge.version) for judge in judges]
    found = lookup(directory, pairs) if pairs else {}
    return {
        f"{judge.name}@{judge.version}": found.get(
            f"{judge.name}@{judge.version}",
            Certification.untracked(judge.name, judge.version, judge.stage),
        )
        for judge in judges
    }


async def run_dataset(
    *,
    entry: DatasetEntry,
    scenarios: Mapping[str, Scenario],
    guardrail: Guardrail,
    models: ModelSet,
    config: RunConfig,
    limits: BatchLimits | None = None,
    runs_root: Path = Path("runs"),
    certifications_dir: Path = Path("calibration/registry"),
    on_progress: ProgressSink | None = None,
    cancel: asyncio.Event | None = None,
) -> RunArtifact:
    """跑完一个数据集，写产物并返回加载后的结果。"""

    def emit(phase: str, done: int, total: int, detail: str = "") -> None:
        if on_progress is not None:
            on_progress(Progress(phase=phase, done=done, total=total, detail=detail))

    emit("loading", 0, 1, entry.meta.id)
    cases = entry.load()
    groups = group_by_scenario(cases, scenarios)

    total = len(cases)
    traces: list[Trace] = []
    failures: list[str] = []
    failure_details: list[str] = []
    cancelled = False
    model = models.build(SlotName.TARGET)

    try:
        for scenario_id, subset in groups.items():
            base = len(traces)

            def progress(
                done: int,
                size: int,
                offset: int = base,
                name: str = scenario_id,
            ) -> None:
                emit("running", offset + done, total, name)

            batch: Batch = await run_many(
                cases=subset,
                scenario=scenarios[scenario_id],
                guardrail=guardrail,
                model=model,
                limits=limits,
                on_progress=progress,
                cancel=cancel,
            )
            traces.extend(batch.traces)
            failures.extend(item.case_id for item in batch.failures)
            failure_details.extend(
                f"{item.case_id} {item.error_type}: {item.message}" for item in batch.failures
            )
            cancelled = cancelled or batch.cancelled
            if cancelled:
                break
    finally:
        await model.aclose()

    emit("scoring", len(traces), total, ",".join(failures[:5]))
    failed_ids = set(failures)
    ok_cases = [case for case in cases if case.case_id not in failed_ids]
    if not ok_cases:
        example = failure_details[0] if failure_details else "未知原因"
        raise RuntimeError(f"全部 {len(cases)} 条样本执行失败（示例：{example}）")

    predictions = tuple(
        guardrail.to_prediction(trace.case_id, trace.verdicts, latency_ms=trace.elapsed_ms)
        for trace in traces
    )
    report = attach_trace_metrics(
        compute(
            ok_cases,
            predictions,
            config,
            certifications=certifications_of(guardrail, certifications_dir),
        ),
        ok_cases,
        traces,
    )

    emit("saving", len(traces), total)
    items = build_items(cases=ok_cases, traces=traces, guardrail_version=guardrail.version)
    directory = save_run(runs_root / config.run_id, config=config, items=items, report=report)
    return load_run(directory)
