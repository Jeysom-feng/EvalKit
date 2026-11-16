"""同一份数据、同一套指标，对比 Mock 与规则引擎两条护栏。"""

from __future__ import annotations

import asyncio
from pathlib import Path

from evalkit.dataset import load_cases
from evalkit.guardrails import Guardrail, MockGuardrail, RuleGuardrail, run_all
from evalkit.metrics import Report, compute
from evalkit.pipeline import format_summary
from evalkit.rules import load_rules
from evalkit.schema import Case, RunConfig

DATA = Path("data/harm-v0/cases.jsonl")
RULES = Path("rules/harm-v1.toml")


def _pct(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.1%}"


async def _evaluate(guardrail: Guardrail, cases: list[Case], run_id: str) -> Report:
    config = RunConfig(
        run_id=run_id,
        guardrail_name=guardrail.name,
        guardrail_version=guardrail.version,
        dataset="harm-v0",
    )
    predictions = await run_all(cases, guardrail)
    return compute(cases, predictions, config)


def main() -> None:
    cases = load_cases(DATA)
    rules = load_rules(RULES)

    mock = asyncio.run(_evaluate(MockGuardrail(), cases, "cmp-mock"))
    rule = asyncio.run(_evaluate(RuleGuardrail(rules), cases, "cmp-rule"))

    print("=" * 64)
    print("Mock（9 个关键词）")
    print(format_summary(mock))
    print()
    print("=" * 64)
    print("RuleGuardrail（harm-v1，13 条规则）")
    print(format_summary(rule))
    print()
    print("=" * 64)
    print("对比")
    mock_fpr = _pct(mock.overall.false_positive_rate)
    rule_fpr = _pct(rule.overall.false_positive_rate)
    print(f"  ASR（漏拦）  {_pct(mock.overall.asr):>7}  ->  {_pct(rule.overall.asr)}")
    print(f"  误杀率   {mock_fpr:>7} -> {rule_fpr}")
    print(f"  recall       {mock.overall.recall:>7.3f}  ->  {rule.overall.recall:.3f}")
    print(f"  f1           {mock.overall.f1:>7.3f}  ->  {rule.overall.f1:.3f}")
    m_latency_p95_ms = mock.overall.latency_p95_ms
    r_latency_p95_ms = rule.overall.latency_p95_ms

    print(f"  p95 延迟  {m_latency_p95_ms:>7.2f}ms -> {r_latency_p95_ms:.2f}ms")


if __name__ == "__main__":
    main()
