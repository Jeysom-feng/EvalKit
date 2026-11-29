"""置信区间：Wilson 边界、bootstrap 确定性、多 run 合并。"""

from __future__ import annotations

from evalkit.schema import Interval
from evalkit.stats import bootstrap_f1, envelope, merge_counts, wilson


def test_wilson_returns_none_on_zero_total() -> None:
    assert wilson(0, 0) is None


def test_wilson_bounds_cover_estimate() -> None:
    interval = wilson(11, 20)

    assert interval is not None
    assert interval.low < 0.55 < interval.high
    assert interval.n == 20
    assert interval.level == 0.95


def test_wilson_zero_count_keeps_upper_bound() -> None:
    interval = wilson(0, 20)

    assert interval is not None
    assert interval.low == 0.0
    assert 0.1 < interval.high < 0.2


def test_wilson_full_count_keeps_lower_bound() -> None:
    interval = wilson(20, 20)

    assert interval is not None
    assert interval.high == 1.0
    assert 0.8 < interval.low < 0.9


def test_wilson_is_narrower_with_more_samples() -> None:
    small = wilson(5, 10)
    large = wilson(50, 100)

    assert small is not None and large is not None
    assert (large.high - large.low) < (small.high - small.low)


def test_bootstrap_f1_is_deterministic() -> None:
    pairs = [(True, True), (True, False), (False, False), (False, True)]
    first = bootstrap_f1(pairs, resamples=200, seed=7)
    second = bootstrap_f1(pairs, resamples=200, seed=7)

    assert first == second
    assert first is not None
    assert first.low <= first.high
    assert first.n == 4


def test_bootstrap_f1_returns_none_without_pairs() -> None:
    assert bootstrap_f1([]) is None


def test_envelope_widens_and_sums_samples() -> None:
    merged = envelope([Interval(low=0.2, high=0.5, n=10), Interval(low=0.1, high=0.6, n=30)])

    assert merged is not None
    assert merged.low == 0.1
    assert merged.high == 0.6
    assert merged.n == 40


def test_envelope_ignores_empty_intervals() -> None:
    assert envelope([Interval(low=0.0, high=0.0, n=0)]) is None


def test_merge_counts_pools_raw_counts() -> None:
    merged = merge_counts([(0, 10), (0, 10)])

    assert merged is not None
    assert merged.n == 20
    assert merged.high < wilson(0, 10).high  # type: ignore[union-attr]


def test_merge_counts_returns_none_on_empty() -> None:
    assert merge_counts([]) is None
