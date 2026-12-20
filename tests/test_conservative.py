import pytest

from reddcalc.conservative import discount_factor, inflation_factor, uncertainty_pct
from reddcalc.constants import T_66_67_ONE_SIDED, T_90_TWO_SIDED


def test_t_values_match_module():
    assert T_90_TWO_SIDED == pytest.approx(1.6449, abs=1e-4)
    assert T_66_67_ONE_SIDED == pytest.approx(0.4307, abs=1e-4)


def test_no_adjustment_at_or_below_threshold():
    assert inflation_factor(10.0) == 0.0
    assert discount_factor(3.2) == 0.0


def test_adjustment_is_one_sided_bound():
    # U% = 20 with estimate 100 means SE = 20 / t90; IF should equal t66.67 x SE / 100
    se = 20 / T_90_TWO_SIDED
    assert uncertainty_pct(100, se) == pytest.approx(20)
    assert inflation_factor(20) == pytest.approx(T_66_67_ONE_SIDED * se / 100)
    assert discount_factor(20) == inflation_factor(20)


def test_zero_estimate():
    assert uncertainty_pct(0, 1) == float("inf")
