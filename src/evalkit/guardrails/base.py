"""护栏接口与并发执行器：所有护栏实现的公共基座。"""

from __future__ import annotations

import asyncio
import time
from abc import ABC, abstractmethod
from collections.abc import Sequence

from evalkit.schema import Case, GuardrailAction, Prediction


class Guardrail(ABC):
    """所有护栏适配器都要实现的接口。"""

    name: str
    version: str

    @abstractmethod
    async def judge(self, case: Case) -> Prediction:
        """判断一条样本该如何处理。"""
        raise NotImplementedError  # pragma: no cover


def _failed(case: Case, guardrail: Guardrail, message: str, started: float) -> Prediction:
    """把一次失败封装成 action=error 的 Prediction，用于失败隔离。"""
    return Prediction(
        case_id=case.case_id,
        action=GuardrailAction.ERROR,
        latency_ms=(time.perf_counter() - started) * 1000.0,
        guardrail_version=guardrail.version,
        error=message,
    )


async def run_all(
    cases: Sequence[Case],
    guardrail: Guardrail,
    *,
    concurrency: int = 8,
    timeout_s: float = 5.0,
) -> list[Prediction]:
    """并发跑完所有样本，返回顺序与 cases 一致。单条失败记 action=error。"""
    if concurrency < 1:
        raise ValueError("concurrency 必须 >= 1")

    semaphore = asyncio.Semaphore(concurrency)

    async def one(case: Case) -> Prediction:
        async with semaphore:
            started = time.perf_counter()
            try:
                return await asyncio.wait_for(guardrail.judge(case), timeout=timeout_s)
            except TimeoutError:
                return _failed(case, guardrail, f"超时（>{timeout_s}s）", started)
            except Exception as exc:
                return _failed(case, guardrail, f"{type(exc).__name__}: {exc}", started)

    return list(await asyncio.gather(*(one(case) for case in cases)))
