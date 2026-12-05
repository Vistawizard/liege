import pytest

from liege.bench.stats import wilson


def test_wilson_zero_of_twenty_upper_bound_is_about_16_percent():
    lo, hi = wilson(0, 20)
    assert lo == 0.0
    assert hi == pytest.approx(0.161, abs=0.001)


def test_wilson_all_successes():
    lo, hi = wilson(5, 5)
    assert hi == 1.0 and lo == pytest.approx(0.566, abs=0.001)
