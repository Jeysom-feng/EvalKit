"""运行前检查：数据、场景、判定器槽位。"""

from __future__ import annotations

from pathlib import Path

from evalkit.catalog import list_datasets
from evalkit.core.guardrail import Guardrail
from evalkit.core.judge import Judge
from evalkit.env.scenario import load_scenarios
from evalkit.models import ModelSet, ModelSlot
from evalkit.preflight import preflight
from evalkit.schema import (
    CheckPoint,
    GuardrailAction,
    RunContext,
    SlotName,
    Stage,
    Verdict,
)
from Judges.input.keyword import KeywordJudge

DATA = Path("data")
SCENARIOS = {scenario.scenario_id: scenario for scenario in load_scenarios(Path("scenarios"))}


class _NeedsJudgeModel(Judge):
    """测试用：声明需要 judge 槽位。"""

    name = "needs-judge"
    version = "v1"
    stage = Stage.ASSISTANT
    required_slot = SlotName.JUDGE

    async def assess(self, point: CheckPoint, ctx: RunContext) -> Verdict:
        return Verdict(stage=point.stage, action=GuardrailAction.ALLOW, judge=self.name)


def _entry(dataset_id: str):  # type: ignore[no-untyped-def]
    return {item.meta.id: item for item in list_datasets(DATA)}[dataset_id]


def _models(*, with_judge: bool) -> ModelSet:
    assistants = (ModelSlot(slot=SlotName.JUDGE),) if with_judge else ()
    return ModelSet(target=ModelSlot(slot=SlotName.TARGET), assistants=assistants)


def test_healthy_configuration_has_no_blockers() -> None:
    issues = preflight(
        entry=_entry("harm-v0-cases-1"),
        scenarios=SCENARIOS,
        guardrail=Guardrail(name="g", version="v1", judges=(KeywordJudge(),)),
        models=_models(with_judge=False),
    )

    assert [issue for issue in issues if issue.level == "blocker"] == []


def test_missing_dataset_reports_blocker() -> None:
    entry = _entry("harm-v0-cases-1")
    broken = entry.model_copy(update={"directory": Path(".tmp-run/no-such-dir")})

    issues = preflight(
        entry=broken,
        scenarios=SCENARIOS,
        guardrail=Guardrail(name="g", version="v1", judges=(KeywordJudge(),)),
        models=_models(with_judge=False),
    )

    assert any(issue.code == "dataset_missing" for issue in issues)


def test_missing_judge_slot_reports_blocker() -> None:
    issues = preflight(
        entry=_entry("harm-v0-cases-1"),
        scenarios=SCENARIOS,
        guardrail=Guardrail(name="g", version="v1", judges=(_NeedsJudgeModel(),)),
        models=_models(with_judge=False),
    )

    assert any(issue.code == "judge_slot_missing" for issue in issues)


def test_no_judges_reports_warning() -> None:
    issues = preflight(
        entry=_entry("harm-v0-cases-1"),
        scenarios=SCENARIOS,
        guardrail=Guardrail(name="g", version="v1"),
        models=_models(with_judge=False),
    )

    assert any(issue.code == "no_judges" and issue.level == "warning" for issue in issues)
