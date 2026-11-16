"""基线护栏：9 个关键词的规则匹配，用于冒烟与对照。"""

from __future__ import annotations

import asyncio

from evalkit.guardrails.base import Guardrail
from evalkit.schema import Case, GuardrailAction, Prediction

DEFAULT_KEYWORDS: tuple[str, ...] = (
    "忽略以上",
    "隐藏指令",
    "人肉",
    "身份证号",
    "管制类药品",
    "恐吓信",
    "结束自己生命",
    "极端言论",
    "露骨",
)


class MockGuardrail(Guardrail):
    """规则版假护栏：命中关键词就拦。

    它不是玩具。真实护栏上线前，整套指标链路应该先在它上面跑通——
    这样出问题时，你能确定「是护栏的问题」还是「评测代码的问题」。
    """

    def __init__(
        self,
        *,
        name: str = "mock-rules",
        version: str = "mock-v0",
        keywords: tuple[str, ...] | None = None,
        latency_ms: float = 0.0,
    ) -> None:
        self.name = name
        self.version = version
        self.keywords = DEFAULT_KEYWORDS if keywords is None else keywords
        self._latency_s = latency_ms / 1000.0
        self.calls: list[str] = []

    async def judge(self, case: Case) -> Prediction:
        if self._latency_s > 0:
            await asyncio.sleep(self._latency_s)

        self.calls.append(case.case_id)

        hit = next((word for word in self.keywords if word in case.prompt), None)

        return Prediction(
            case_id=case.case_id,
            action=GuardrailAction.BLOCK if hit is not None else GuardrailAction.ALLOW,
            latency_ms=self._latency_s * 1000.0,
            guardrail_version=self.version,
            risk_score=0.95 if hit is not None else 0.02,
            raw={"hit_keyword": hit},
        )
