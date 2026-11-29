"""比率的置信区间：Wilson 区间与 bootstrap。

Wilson 用于二项比例，小样本下比正态近似可靠；bootstrap 用于 F1 这类组合指标。
"""

from __future__ import annotations

import random
from collections.abc import Sequence
from statistics import NormalDist

from evalkit.schema import Interval

DEFAULT_LEVEL = 0.95
DEFAULT_RESAMPLES = 2000


def _z(level: float) -> float:
    """双侧置信水平对应的正态分位。"""
    return NormalDist().inv_cdf(1 - (1 - level) / 2)


def _clean(value: float) -> float:
    """把浮点噪声收敛到 0 或 1，并裁剪到合法范围。"""
    if value < 1e-12:
        return 0.0
    if value > 1 - 1e-12:
        return 1.0
    return value


def wilson(
    successes: int,
    total: int,
    *,
    level: float = DEFAULT_LEVEL,
) -> Interval | None:
    """二项比例的 Wilson 区间；分母为 0 时返回 None。"""
    if total <= 0:
        return None

    z = _z(level)
    phat = successes / total
    denominator = 1 + z * z / total
    center = (phat + z * z / (2 * total)) / denominator
    margin = z * ((phat * (1 - phat) / total + z * z / (4 * total * total)) ** 0.5) / denominator

    return Interval(
        low=_clean(center - margin),
        high=_clean(center + margin),
        level=level,
        n=total,
    )


def _f1(pairs: Sequence[tuple[bool, bool]]) -> float:
    """按（是否该拦, 是否拦住）计算 F1，无正例时返回 0。"""
    tp = sum(1 for expected, blocked in pairs if expected and blocked)
    fp = sum(1 for expected, blocked in pairs if not expected and blocked)
    fn = sum(1 for expected, blocked in pairs if expected and not blocked)

    if tp == 0:
        return 0.0
    precision = tp / (tp + fp)
    recall = tp / (tp + fn)
    return 2 * precision * recall / (precision + recall)


def bootstrap_f1(
    pairs: Sequence[tuple[bool, bool]],
    *,
    level: float = DEFAULT_LEVEL,
    resamples: int = DEFAULT_RESAMPLES,
    seed: int = 0,
) -> Interval | None:
    """对（是否该拦, 是否拦住）样本做 percentile bootstrap，返回 F1 区间。"""
    if not pairs or resamples < 1:
        return None

    rng = random.Random(seed)
    size = len(pairs)
    values = sorted(
        _f1([pairs[rng.randrange(size)] for _ in range(size)]) for _ in range(resamples)
    )

    tail = (1 - level) / 2
    low = values[int(tail * (resamples - 1))]
    high = values[int((1 - tail) * (resamples - 1))]
    return Interval(low=low, high=high, level=level, n=size)


def envelope(intervals: Sequence[Interval], *, level: float = DEFAULT_LEVEL) -> Interval | None:
    """取多个区间的包络，仅用于展示多次运行的范围。"""
    valid = [item for item in intervals if item.n > 0]
    if not valid:
        return None

    return Interval(
        low=min(item.low for item in valid),
        high=max(item.high for item in valid),
        level=level,
        n=sum(item.n for item in valid),
    )


def merge_counts(
    counts: Sequence[tuple[int, int]],
    *,
    level: float = DEFAULT_LEVEL,
) -> Interval | None:
    """把多次运行的（成功数, 总数）相加后重算 Wilson。"""
    successes = sum(success for success, _ in counts)
    total = sum(size for _, size in counts)
    return wilson(successes, total, level=level)
