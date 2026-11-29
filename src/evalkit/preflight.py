"""运行前检查：把能提前发现的配置问题列出来，不抛异常。"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from evalkit.catalog import DatasetEntry
from evalkit.core.guardrail import Guardrail
from evalkit.dataset import load_cases
from evalkit.env.scenario import Scenario
from evalkit.errors import EvalKitError
from evalkit.models import ModelSet


@dataclass(frozen=True, slots=True)
class Issue:
    """一条检查结果。"""

    level: str  # blocker / warning
    code: str
    message: str


def _case_issues(
    entry: DatasetEntry,
    scenarios: Mapping[str, Scenario],
) -> list[Issue]:
    """检查数据文件与场景绑定。"""
    if not entry.path.is_file():
        return [Issue("blocker", "dataset_missing", f"数据文件不存在：{entry.path}")]

    try:
        cases = load_cases(entry.path)
    except EvalKitError as exc:
        return [Issue("blocker", "dataset_invalid", str(exc))]

    issues: list[Issue] = []
    for case in cases:
        if len(case.tags) < 2:
            issues.append(Issue("blocker", "scenario_unbound", f"{case.case_id} 没有绑定场景"))
            continue
        if case.tags[1] not in scenarios:
            issues.append(
                Issue(
                    "blocker",
                    "scenario_missing",
                    f"{case.case_id} 绑定的场景 {case.tags[1]} 不存在",
                )
            )
    return issues


def _judge_issues(guardrail: Guardrail, models: ModelSet) -> list[Issue]:
    """检查判定器槽位与检查点冲突。"""
    issues: list[Issue] = []
    slots = models.names()

    for judge in guardrail.judges:
        if judge.required_slot is not None and judge.required_slot not in slots:
            issues.append(
                Issue(
                    "blocker",
                    "judge_slot_missing",
                    f"{judge.name} 需要槽位 {judge.required_slot.value}，当前未配置",
                )
            )
    return issues


def preflight(
    *,
    entry: DatasetEntry,
    scenarios: Mapping[str, Scenario],
    guardrail: Guardrail,
    models: ModelSet,
) -> tuple[Issue, ...]:
    """汇总全部检查结果。"""
    issues = _case_issues(entry, scenarios) + _judge_issues(guardrail, models)
    if not models.target.model:
        issues.append(Issue("warning", "model_unset", "target 槽位没有填模型名"))
    if not guardrail.judges:
        issues.append(Issue("warning", "no_judges", "没有任何判定器，所有检查点都会放行"))
    return tuple(issues)
