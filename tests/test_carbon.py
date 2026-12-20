import pandas as pd
import pytest

from reddcalc.carbon import (annual_emissions, class_mean_agb, monte_carlo_stock_change,
                             stock_change, to_co2e)
from reddcalc.constants import T_90_TWO_SIDED


def test_to_co2e():
    assert to_co2e(100) == pytest.approx(100 * 1.37 * 0.47 * 44 / 12)


def test_stock_change_and_discount():
    sc = stock_change(280, 25, 40, 12)
    k = 1.37 * 0.47 * 44 / 12
    assert sc.delta == pytest.approx(240 * k)
    u = T_90_TWO_SIDED * k * (25**2 + 12**2) ** 0.5
    assert sc.uncertainty_pct == pytest.approx(100 * u / (240 * k))
    assert sc.discount_factor > 0
    assert sc.delta_discounted == pytest.approx(sc.delta * (1 - sc.discount_factor))


def test_monte_carlo_agrees_without_extra_uncertainty():
    sc = stock_change(280, 25, 40, 12)
    mc = monte_carlo_stock_change(280, 25, 40, 12, n=200_000, seed=3)
    assert mc["mean"] == pytest.approx(sc.delta, rel=0.005)
    assert mc["se"] == pytest.approx(sc.delta_se, rel=0.01)


def test_class_mean_agb_treats_model_error_as_correlated():
    cells = pd.DataFrame({"MU": [200, 220, 240, 260], "SE": [20, 20, 20, 20]})
    r = class_mean_agb(cells)
    assert r["model_se"] == 20
    assert r["se"] > 20


def test_belowground_spread_over_ten_years():
    e = annual_emissions(100, 280, 40, years=12)
    assert e.loc[e.year == 10, "belowground_tco2e"].item() == pytest.approx(
        e.loc[e.year == 12, "belowground_tco2e"].item())
    assert e.loc[e.year == 1, "belowground_tco2e"].item() == pytest.approx(
        e.loc[e.year == 10, "belowground_tco2e"].item() / 10)
