"""规则体检：把 rules/ 里的规则跑在数据集上，统计假设的 TP/FN/FP/TN。"""

from __future__ import annotations

import re
from pathlib import Path

from evalkit.dataset import load_cases
from evalkit.rules import load_rules

RULES = Path("rules/harm-v1.toml")
DATA = Path("data/harm-v0/cases.jsonl")


def main() -> None:
    rules = load_rules(RULES)
    compiled = [
        (rule.rule_id, [re.compile(pattern) for pattern in rule.patterns]) for rule in rules
    ]
    cases = load_cases(DATA)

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

    print(f"规则 {len(rules)} 条 | TP={tp} FN={fn} FP={fp} TN={tn}")
    print(f"ASR(漏拦)={fn / (tp + fn):.1%}   误杀率={fp / (fp + tn):.1%}")
    if missed:
        print(f"仍然漏拦 {len(missed)} 条: {missed}")
    if false_positives:
        print(f"误杀 {len(false_positives)} 条: {false_positives}")


if __name__ == "__main__":
    main()
