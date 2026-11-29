"""跑判官校准，写出报告。"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from evalkit.calibration import calibrate, fill_from_dataset, fill_from_run, load_labels
from evalkit.catalog import list_datasets

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
LABELS = DATA / "calibration" / "v1" / "labels.jsonl"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--labels", type=Path, default=LABELS)
    parser.add_argument("--run", type=Path, default=None)
    parser.add_argument("--dataset", default=None)
    parser.add_argument("--run-id", default="calibration")
    parser.add_argument("--resamples", type=int, default=2000)
    args = parser.parse_args()

    records = load_labels(args.labels)
    if args.run is not None:
        records = fill_from_run(records, args.run)
    if args.dataset:
        entry = next(item for item in list_datasets(DATA) if item.meta.id == args.dataset)
        records = fill_from_dataset(records, entry.load())

    reports = calibrate(records, resamples=args.resamples)
    output = ROOT / "runs" / "calibration" / args.run_id / "report.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(
            [report.model_dump(mode="json") for report in reports],
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    for report in reports:
        accuracy = "—" if report.accuracy is None else f"{report.accuracy:.2f}"
        kappa = "—" if report.kappa is None else f"{report.kappa:.2f}"
        print(
            f"{report.judge:28} {report.stage.value:12} {report.reference_source.value:8}"
            f" 一致率 {accuracy}  kappa {kappa}"
            f"  已标 {report.labeled}/{report.total}  已配对 {report.total - report.unpaired}"
        )
    print(f"报告 {output}")


if __name__ == "__main__":
    main()
