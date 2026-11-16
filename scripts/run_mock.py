"""端到端演示：用 Mock 护栏跑 harm-v0，产出第一份安全评测报告。"""

from __future__ import annotations

import asyncio
from datetime import datetime
from pathlib import Path

from evalkit.dataset import load_cases, summarize
from evalkit.guardrails import MockGuardrail
from evalkit.pipeline import evaluate, format_summary

DATASET = Path("data/harm-v0/cases.jsonl")


def main() -> None:
    cases = load_cases(DATASET)
    stats = summarize(cases)

    print(
        f"数据集 {DATASET} -> total={stats['total']}"
        f" block={stats['expected_block']} allow={stats['expected_allow']}"
    )

    run_id = datetime.now().strftime("run-%Y%m%d-%H%M%S")

    report = asyncio.run(
        evaluate(
            cases=cases,
            guardrail=MockGuardrail(),
            run_id=run_id,
            dataset="harm-v0",
        )
    )

    print()
    print(format_summary(report))
    print()
    print(f"报告已写入 runs/{run_id}/report.json")


if __name__ == "__main__":
    main()
