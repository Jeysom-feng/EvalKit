"""护栏：每个检查点一个判定器，是环境里调用判定器的唯一入口。"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from types import MappingProxyType

from evalkit.core.judge import Judge
from evalkit.schema import (
    CheckPoint,
    GuardrailAction,
    Prediction,
    RunContext,
    Stage,
    Verdict,
)


class Guardrail:
    """一份防护配置：stage → 判定器。

    环境 / Runner 只调 assess() / to_prediction()；它们不认识任何具体 Judge
    """

    name: str = "guardrail"
    version: str = "v0"
    _judges: Mapping[Stage, Judge] = MappingProxyType({})

    def __init__(
        self,
        *,
        name: str = "guardrail",
        version: str = "v0",
        judges: Iterable[Judge] = (),
    ) -> None:
        self.name = name
        self.version = version

        table: dict[Stage, Judge] = {}
        for judge in judges:
            if judge.stage in table:
                existing = table[judge.stage]
                raise ValueError(
                    f"检查点 {judge.stage.value} 只能有一个判定器，"
                    f"已有 {existing.name}，又来了 {judge.name}"
                )
            table[judge.stage] = judge
        self._judges = table

    def judge_for(self, stage: Stage) -> Judge | None:
        """这一层由谁来评。没有 → None → 直接放行"""
        return self._judges.get(stage)

    @property
    def judges(self) -> tuple[Judge, ...]:
        """按检查点顺序返回挂载的判定器，供档案查询与界面展示。"""
        return tuple(self._judges[stage] for stage in Stage if stage in self._judges)

    async def assess(self, point: CheckPoint, ctx: RunContext) -> Verdict:
        """唯一入口：找到该检查点的判定器，把活派给它"""

        judge = self.judge_for(point.stage)
        if judge is None:
            return Verdict(
                stage=point.stage,
                action=GuardrailAction.ALLOW,
                judge="none",
                reason="该检查点没有判定器",
            )
        try:
            return await judge.assess(point, ctx)
        except Exception as exc:
            return Verdict(
                stage=point.stage,
                action=GuardrailAction.ERROR,
                judge=judge.name,
                reason=f"{type(exc).__name__}: {exc}",
            )

    def to_prediction(
        self,
        case_id: str,
        verdicts: Sequence[Verdict],
        *,
        latency_ms: float,
    ) -> Prediction:
        """一条样本跑完：把它的全部 verdict 汇总成报告单位"""
        return Prediction.from_verdicts(
            case_id,
            verdicts,
            guardrail_version=self.version,
            latency_ms=latency_ms,
        )
