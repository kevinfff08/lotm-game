"""随机源的测试：同种子必须可复现，否则批量模拟与存档回放会得到假结果。"""

import pytest

from foundation.random_source import RandomSource


def test_same_seed_same_sequence() -> None:
    first, second = RandomSource(7), RandomSource(7)
    assert [first.integer(0, 100) for _ in range(20)] == [
        second.integer(0, 100) for _ in range(20)
    ]


def test_derived_sources_are_stable_and_independent() -> None:
    assert RandomSource(7).derive("事件").integer(0, 10**9) == RandomSource(7).derive(
        "事件"
    ).integer(0, 10**9)
    assert RandomSource(7).derive("事件").integer(0, 10**9) != RandomSource(7).derive(
        "晋升"
    ).integer(0, 10**9)


def test_weighted_pick_respects_zero_weight() -> None:
    source = RandomSource(1)
    assert all(source.weighted_pick(["a", "b"], [0.0, 1.0]) == "b" for _ in range(50))


def test_weighted_pick_rejects_bad_weights() -> None:
    with pytest.raises(ValueError, match="权重"):
        RandomSource(1).weighted_pick(["a"], [0.0])
