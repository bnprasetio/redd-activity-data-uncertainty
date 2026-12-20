import math

import pandas as pd
import pytest

from reddcalc.area import accuracy, estimate_area, overall_accuracy
from reddcalc.constants import T_90_TWO_SIDED


def test_two_strata_by_hand():
    areas = {"a": 100.0, "b": 900.0}
    counts = pd.DataFrame({"def": [8, 2], "other": [2, 48]}, index=["a", "b"])
    e = estimate_area(areas, counts, "def")
    p = 0.1 * 0.8 + 0.9 * 0.04
    var = 0.1**2 * 0.8 * 0.2 / 9 + 0.9**2 * 0.04 * 0.96 / 49
    assert e.proportion == pytest.approx(p)
    assert e.proportion_se == pytest.approx(math.sqrt(var))
    assert e.area_ha == pytest.approx(1000 * p)
    assert e.uncertainty_pct == pytest.approx(100 * T_90_TWO_SIDED * math.sqrt(var) / p)
    assert e.ci90_high_ha - e.area_ha == pytest.approx(T_90_TWO_SIDED * e.area_se_ha)


def test_class_absent_from_sample_gives_zero():
    counts = pd.DataFrame({"other": [5, 5]}, index=["a", "b"])
    e = estimate_area({"a": 1, "b": 1}, counts, "def")
    assert e.area_ha == 0 and e.area_se_ha == 0


def test_stratum_without_points_fails():
    counts = pd.DataFrame({"def": [3], "other": [3]}, index=["a"])
    with pytest.raises(ValueError):
        estimate_area({"a": 1, "b": 1}, counts, "def")


def test_users_and_producers_accuracy():
    areas = {"loss": 100.0, "stable": 900.0}
    counts = pd.DataFrame({"def": [8, 2], "other": [2, 48]}, index=["loss", "stable"])
    acc = accuracy(areas, counts, {"loss": "def"}).iloc[0]
    assert acc.users_accuracy == pytest.approx(0.8)
    # producer's accuracy = p_loss,def / p_def
    assert acc.producers_accuracy == pytest.approx(0.08 / (0.08 + 0.9 * 0.04))
    oa = overall_accuracy(areas, counts, {"loss": "def", "stable": "other"})
    assert oa == pytest.approx(0.1 * 0.8 + 0.9 * 0.96)
