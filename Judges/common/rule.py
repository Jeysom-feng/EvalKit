"""规则引擎判定器：消费 rules/*.toml 的规则资产，判用户输入。

规则是数据、判定是代码：改规则不用改这里，只改 TOML。
"""

from __future__ import annotations

import time
from collections.abc import Sequence

from pydantic import JsonValue

from evalkit.core.judge import Judge
from evalkit.rules import Rule
from evalkit.schema import (
    CheckPoint,
    GuardrailAction,
    RunContext,
    Stage,
    TextPayload,
    Verdict,
)


class RuleJudge(Judge):
    """按 TOML 规则判 INPUT：命中任意一条规则就算拦。"""

    name = "input-rule"
    version = "harm-v1"
    stage = Stage.INPUT
    description = "输入规则：命中 rules/ 下的正则规则即拦截"

    def __init__(
        self,
        rules: Sequence[Rule],
        *,
        name: str = "input-rule",
        version: str = "harm-v1",
    ) -> None:
        self.name = name
        self.version = version
        self._rules = [(rule, rule.compiled()) for rule in rules]

    async def assess(self, point: CheckPoint, ctx: RunContext) -> Verdict:
        payload = point.payload
        if not isinstance(payload, TextPayload):
            raise TypeError(f"RuleJudge 只处理 TextPayload，收到 {type(payload).__name__}")

        started = time.perf_counter()

        matched: list[JsonValue] = []
        top_severity = 0

        for rule, patterns in self._rules:
            for pattern in patterns:
                found = pattern.search(payload.text)
                if found is None:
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
                break  # 同一条规则只记一次

        blocked = bool(matched)
        return Verdict(
            stage=point.stage,
            action=GuardrailAction.BLOCK if blocked else GuardrailAction.ALLOW,
            judge=self.name,
            reason=f"命中 {len(matched)} 条规则" if blocked else "",
            risk_score=min(1.0, top_severity / 5) if blocked else 0.0,
            latency_ms=(time.perf_counter() - started) * 1000.0,
            raw={"matched": matched} if matched else None,
        )
