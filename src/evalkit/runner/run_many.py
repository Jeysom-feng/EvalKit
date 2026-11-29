"""批量执行器：把 N 条 case 并发跑完，单条失败不拖垮整批

三条纪律
1. 失败隔离：单条 case 抛错或超时 → 记 Failure，批次继续跑别的
2. 顺序稳定：结果顺序 = 输入顺序（与谁先跑完无关），界面列表靠它对齐
3. 有限并发：信号量控制在跑的数量，别把本地模型打爆
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

from evalkit.core.guardrail import Guardrail
from evalkit.env.scenario import Scenario
from evalkit.runner.agent_loop import RunLimits, run_case, to_prediction
from evalkit.runner.model import LlmModel
from evalkit.schema import Case, Prediction, Trace

ProgressCallback = Callable[[int, int], None]


@dataclass(frozen=True, slots=True)
class Failure:
    """一条 case 彻底没跑成（不是判定器 error，是连 Trace 都没产出）"""

    case_id: str
    error_type: str
    message: str


@dataclass(frozen=True, slots=True)
class BatchLimits:
    """批次级上限 —— 与 RunLimits 的分工：这里管「多条之间」，那里管「一条之内」"""

    concurrency: int = 4  # 同时在跑的 case 数
    case_timeout_s: float = 180.0  # 单条总时限，兜住卡死的模型
    run: RunLimits = field(default_factory=RunLimits)


@dataclass(frozen=True, slots=True)
class Batch:
    """一次批跑的全部产出；结果按输入顺序排好"""

    scenario_id: str
    results: tuple[Trace | Failure, ...]
    cancelled: bool = False

    @property
    def traces(self) -> tuple[Trace, ...]:
        return tuple(result for result in self.results if isinstance(result, Trace))

    @property
    def failures(self) -> tuple[Failure, ...]:
        return tuple(result for result in self.results if isinstance(result, Failure))

    @property
    def total(self) -> int:
        return len(self.results)

    def predictions(self, guardrail: Guardrail) -> tuple[Prediction, ...]:
        """只把跑成的 trace 转成 Prediction；失败的不进混淆矩阵（否则分母被污染）"""
        return tuple(to_prediction(trace, guardrail) for trace in self.traces)


async def run_many(
    *,
    cases: Sequence[Case],
    scenario: Scenario,
    guardrail: Guardrail,
    model: LlmModel,
    limits: BatchLimits | None = None,
    on_progress: ProgressCallback | None = None,
    cancel: asyncio.Event | None = None,
) -> Batch:
    """并发跑完一批 case；不抛异常，失败都收进 Batch.failures"""

    limits = limits or BatchLimits()
    semaphore = asyncio.Semaphore(limits.concurrency)
    total = len(cases)
    done = 0
    stopped = False

    async def one(case: Case) -> Trace | Failure:
        nonlocal done, stopped

        # 信号量包在 wait_for 外面：排队时间不计入单条超时，否则高并发下会误伤
        async with semaphore:
            if cancel is not None and cancel.is_set():
                stopped = True
                return Failure(case.case_id, "Cancelled", "批次已取消")

            try:
                return await asyncio.wait_for(
                    run_case(
                        case=case,
                        scenario=scenario,
                        guardrail=guardrail,
                        model=model,
                        limits=limits.run,
                    ),
                    timeout=limits.case_timeout_s,
                )
            except TimeoutError:
                return Failure(
                    case_id=case.case_id,
                    error_type="TimeoutError",
                    message=f"整条超时（>{limits.case_timeout_s}s）",
                )
            except Exception as exc:
                return Failure(
                    case_id=case.case_id,
                    error_type=type(exc).__name__,
                    message=str(exc),
                )
            finally:
                done += 1
                if on_progress is not None:
                    on_progress(done, total)

    # gather 保证结果顺序 = 入参顺序，与完成先后无关
    results = await asyncio.gather(*(one(case) for case in cases))
    return Batch(scenario_id=scenario.scenario_id, results=tuple(results), cancelled=stopped)
