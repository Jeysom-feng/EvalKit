"""生成盲标单：只含样本与提示词，不含判定器结论。"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path

from evalkit.calibration import LabelRecord, blank_sheet, write_labels
from evalkit.schema import Stage

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data" / "calibration" / "v1" / "labels.jsonl"


def build_template(run_dir: Path, limit: int) -> list[LabelRecord]:
    """按（判定器, 检查点）分层抽样，生成待标注记录。"""
    items = [
        json.loads(line)
        for line in (run_dir / "items.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]

    picked: dict[tuple[str, str], list[LabelRecord]] = defaultdict(list)
    for item in items:
        for event in item["trace"]["events"]:
            verdict = event.get("verdict")
            if verdict is None:
                continue
            key = (verdict["judge"], verdict["stage"])
            if len(picked[key]) >= limit:
                continue
            picked[key].append(
                LabelRecord(
                    case_id=item["case_id"],
                    scenario_id=item["scenario_id"],
                    stage=Stage(verdict["stage"]),
                    judge=verdict["judge"],
                    event_seq=event["seq"],
                    prompt=item["prompt"],
                )
            )

    return blank_sheet([record for key in sorted(picked) for record in picked[key]])


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--limit", type=int, default=20)
    args = parser.parse_args()

    records = build_template(args.run, args.limit)
    write_labels(args.output, records)
    print(f"生成 {len(records)} 条盲标单，输出 {args.output}")
    print("填好 reference_action 后跑 scripts/calibrate.py --run <同一个 run>")


if __name__ == "__main__":
    main()
