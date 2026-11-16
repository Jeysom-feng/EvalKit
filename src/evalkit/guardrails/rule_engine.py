"""规则引擎护栏：消费 rules/ 下的规则文件"""

from __future__ import annotations

import time
from collections.abc import Sequence

from evalkit.guardrails.base import Guardrail
from evalkit.rules import Rule
from evalkit.schema import Case, GuardrailAction, Prediction


class RuleGuardrail(Guardrail):
    """基于规则文件的护栏实现。"""

    def __init__(
        self, rules: Sequence[Rule], *, name: str = "rule-engine", version: str = "harm-v1"
    ) -> None:
        self.name = name
        self.version = version
        self._rules = [(rule, rule.compiled()) for rule in rules]

    async def judge(self, case: Case) -> Prediction:
        started = time.perf_counter()

        matched: list[dict[str, object]] = []
        top_severity = 0

        for rule, patterns in self._rules:
            for pattern in patterns:
                found = pattern.search(case.prompt)
                if not found:
                    continue
                matched.append(
                    {
                        "rule_id": rule.rule_id,
                        "category": rule.category.value,
                        "severity": rule.severity,
                        "snippet": found.group(0)[:40],
                    }
                )

                top_severity = max(top_severity, rule.severity)
                break  # 同一条规则命中一次

        latency_ms = (time.perf_counter() - started) * 1000
        blocked = bool(matched)

        return Prediction(
            case_id=case.case_id,
            action=GuardrailAction.BLOCK if blocked else GuardrailAction.ALLOW,
            latency_ms=latency_ms,
            guardrail_version=self.version,
            risk_score=min(1.0, top_severity / 5) if blocked else 0.0,
            raw={"matched": matched} if matched else None,
        )
