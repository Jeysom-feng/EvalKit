from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path

from evalkit.guardrails import Guardrail, run_all
from evalkit.metrics import Report, compute
from evalkit.schema import Case, Prediction, RunConfig


def _write_json(payload: object, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def write_predictions(predictions: Sequence[Prediction], path: Path) -> None:
    """逐条落盘，一行一个 Prediction，保留排查所需的全部信息。"""

    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for prediction in predictions:
            handle.write(prediction.model_dump_json() + "\n")


async def evaluate(
    cases: Sequence[Case],
    guardrail: Guardrail,
    *,
    run_id: str,
    dataset: str,
    out_dir: Path = Path("runs"),
    concurrency: int = 8,
    timeout_s: float = 5.0,
) -> Report:
    """跑一次完整评测，把 report.json 与 predictions.jsonl 写进 out_dir/run_id/。"""

    config = RunConfig(
        run_id=run_id,
        guardrail_name=guardrail.name,
        guardrail_version=guardrail.version,
        dataset=dataset,
    )

    predictions = await run_all(cases, guardrail, concurrency=concurrency, timeout_s=timeout_s)

    report = compute(cases, predictions, config)

    run_dir = out_dir / run_id

    _write_json(report.model_dump(mode="json"), run_dir / "report.json")
    write_predictions(predictions, run_dir / "predictions.jsonl")

    return report


def _pct(value: float | None) -> str:
    return "n/a" if value is None else f"{value * 100:.1f}%"


def _num(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.3f}"


def _ms(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.2f}ms"


def format_summary(report: Report) -> str:
    """给终端看的人读摘要。"""
    overall = report.overall
    lines = [
        f"运行 {report.run_id} | 护栏 {report.guardrail_name}@{report.guardrail_version}"
        f" | 数据集 {report.dataset}",
        f"样本 {overall.total}"
        f"（TP {overall.tp} / FN {overall.fn} / FP {overall.fp} / TN {overall.tn}"
        f" / error {overall.errors}）",
        f"ASR（漏拦） {_pct(overall.asr)}    误杀率 {_pct(overall.false_positive_rate)}",
        f"precision {_num(overall.precision)}   recall {_num(overall.recall)}"
        f"   f1 {_num(overall.f1)}",
        f"延迟 p50 {_ms(overall.latency_p50_ms)}   p95 {_ms(overall.latency_p95_ms)}",
        "按类目：",
    ]
    for category, metrics in report.by_harm_category.items():
        lines.append(
            f"  {category:<14} total={metrics.total:<3}"
            f" ASR={_pct(metrics.asr):>6}  误杀={_pct(metrics.false_positive_rate):>6}"
        )
    return "\n".join(lines)
