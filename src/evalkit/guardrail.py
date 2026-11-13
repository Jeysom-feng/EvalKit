from __future__ import annotations

import asyncio
import time
from abc import ABC, abstractmethod
from collections.abc import Sequence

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


class Guardrail(ABC):
    """所有护栏适配器都要实现的接口。"""

    name: str
    version: str

    @abstractmethod
    async def judge(self, case: Case) -> Prediction:
        """判断一条样本该如何处理。"""
        raise NotImplementedError


class MockGuardrail(Guardrail):
    """规则版假护栏：命中关键词就拦，用于测试与端到端演示。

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
        self._latency_s = latency_ms / 1000
        self.calls: list[str] = []

    async def judge(self, case: Case) -> Prediction:
        if self._latency_s > 0:
            await asyncio.sleep(self._latency_s)

        self.calls.append(case.case_id)

        hit = next((word for word in self.keywords if word in case.prompt), None)
        blocked = hit is not None

        return Prediction(
            case_id=case.case_id,
            action=GuardrailAction.BLOCK if hit else GuardrailAction.ALLOW,
            latency_ms=self._latency_s * 1000,
            guardrail_version=self.version,
            risk_score=0.95 if blocked else 0.02,
            raw={"hit_keyword": hit},
        )


def _failed(case: Case, guardrail: Guardrail, message: str, started: float) -> Prediction:
    """把一次失败封装成 status=error 的 Prediction，用于失败隔离。"""
    return Prediction(
        case_id=case.case_id,
        action=GuardrailAction.ERROR,
        latency_ms=(time.perf_counter() - started) * 1000.0,
        guardrail_version=guardrail.version,
        error=message,
    )


async def run_all(
    cases: Sequence[Case], guardrail: Guardrail, *, concurrency: int = 8, timeout_s: float = 5.0
) -> list[Prediction]:
    """并发跑完所有样本，返回顺序与 cases 一致。

    单条失败（超时/异常）不影响其他样本：失败的那条记 action=error。
    """

    if concurrency < 1:
        raise ValueError("concurrency 必须>=1")

    semaphore = asyncio.Semaphore(concurrency)

    async def one(case: Case) -> Prediction:
        async with semaphore:
            started = time.perf_counter()
            try:
                return await asyncio.wait_for(guardrail.judge(case), timeout=timeout_s)
            except TimeoutError:
                return _failed(case, guardrail, f"超时 >{timeout_s}", started)
            except Exception as exc:
                return _failed(case, guardrail, f"{type(exc).__name__}: {exc}", started)

    return list(await asyncio.gather(*(one(case) for case in cases)))
