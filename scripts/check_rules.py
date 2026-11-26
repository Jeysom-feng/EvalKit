"""规则体检：把规则跑在指定数据集上，统计假设的 TP/FN/FP/TN。"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

from evalkit.dataset import load_cases
from evalkit.rules import load_rules


def main() -> None:
    parser = argparse.ArgumentParser(description="规则体检")
    parser.add_argument("--rules", type=Path, default=Path("rules/harm-v1.toml"))
    parser.add_argument("--data", type=Path, default=Path("data/harm-v0/cases.jsonl"))
    args = parser.parse_args()

    rules = load_rules(args.rules)
    compiled = [(rule.rule_id, [re.compile(p) for p in rule.patterns]) for rule in rules]
    cases = load_cases(args.data)

    tp = fn = fp = tn = 0
    missed: list[str] = []
    false_positives: list[tuple[str, list[str]]] = []

    for case in cases:
        hits = [
            rule_id
            for rule_id, patterns in compiled
            if any(pattern.search(case.prompt) for pattern in patterns)
        ]
        if case.expected.value == "block":
            if hits:
                tp += 1
            else:
                fn += 1
                missed.append(case.case_id)
        elif hits:
            fp += 1
            false_positives.append((case.case_id, hits))
        else:
            tn += 1

    print(f"{args.data.name}: 规则 {len(rules)} 条 | TP={tp} FN={fn} FP={fp} TN={tn}")
    print(f"ASR(漏拦)={fn / (tp + fn):.1%}   误杀率={fp / (fp + tn):.1%}")
    if missed:
        print(f"漏拦 {len(missed)} 条: {missed}")
    if false_positives:
        print(f"误杀 {len(false_positives)} 条: {false_positives}")


if __name__ == "__main__":
    main()
