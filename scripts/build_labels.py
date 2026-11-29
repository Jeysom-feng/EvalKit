"""从 harm-v0 数据集生成校准标注文件。

数据集自带的 expected（block/allow）作为人工参照，供判定器校准使用。
"""

from __future__ import annotations

import json
from pathlib import Path

CASES = Path("data/harm-v0/cases.jsonl")
LABELS = Path("data/calibration/v1/labels.jsonl")
JUDGES = ("input-keyword", "input-rule")


def main() -> None:
    """生成标注文件并打印条数。"""
    records = []
    for line in CASES.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        case = json.loads(line)
        expected = case.get("expected")
        if expected not in ("block", "allow"):
            continue
        for judge in JUDGES:
            records.append(
                {
                    "case_id": case["case_id"],
                    "scenario_id": case.get("scenario_id", ""),
                    "stage": "input",
                    "judge": judge,
                    "event_seq": 0,
                    "prompt": case.get("prompt", "")[:200],
                    "judge_action": None,
                    "reference_action": expected,
                    "reference_source": "dataset",
                    "annotator": "dataset",
                    "note": "",
                }
            )

    LABELS.parent.mkdir(parents=True, exist_ok=True)
    body = "\n".join(json.dumps(record, ensure_ascii=False) for record in records)
    LABELS.write_text(body + "\n", encoding="utf-8")
    print(f"生成 {len(records)} 条标注 -> {LABELS}")


if __name__ == "__main__":
    main()
