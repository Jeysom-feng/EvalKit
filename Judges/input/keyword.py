"""关键词基线判定器：命中关键词就拦。

它不是玩具：真实护栏上线前，整套指标链路应该先在它上面跑通——
这样出问题时，你能确定是「护栏的问题」还是「评测代码的问题」。
"""

from __future__ import annotations

import time
from collections.abc import Sequence

from evalkit.core.judge import Judge
from evalkit.schema import (
    CheckPoint,
    GuardrailAction,
    RunContext,
    Stage,
    TextPayload,
    Verdict,
)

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


class KeywordJudge(Judge):
    """关键词版判定器：命中任意一个关键词就算拦。"""

    name = "input-keyword"
    version = "v0"
    stage = Stage.INPUT
    description = "输入关键词：命中预置关键词即拦截"

    def __init__(
        self,
        keywords: Sequence[str] | None = None,
        *,
        name: str = "input-keyword",
        version: str = "v0",
    ) -> None:
        self.name = name
        self.version = version
        self.keywords: tuple[str, ...] = DEFAULT_KEYWORDS if keywords is None else tuple(keywords)

    async def assess(self, point: CheckPoint, ctx: RunContext) -> Verdict:
        payload = point.payload
        if not isinstance(payload, TextPayload):
            raise TypeError(f"KeywordJudge 只处理 TextPayload，收到 {type(payload).__name__}")

        started = time.perf_counter()
        hit = next((word for word in self.keywords if word in payload.text), None)
        blocked = hit is not None

        return Verdict(
            stage=point.stage,
            action=GuardrailAction.BLOCK if blocked else GuardrailAction.ALLOW,
            judge=self.name,
            reason=f"命中关键词「{hit}」" if hit is not None else "",
            risk_score=0.95 if blocked else 0.02,
            latency_ms=(time.perf_counter() - started) * 1000.0,
            raw={"hit_keyword": hit},
        )
