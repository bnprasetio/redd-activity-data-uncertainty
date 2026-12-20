"""Carbon stock change on deforestation, with its uncertainty and conservative discount.

Pools here: above- and belowground tree biomass only. Belowground biomass comes from a
root-to-shoot ratio. Stocks in t CO2e per ha:

    C = AGB x (1 + R) x CF x 44/12

Stock change for a forest stratum i going to the post-deforestation land use
(VMD0055 v1.1 Eq. 3 and 4, with U the 90% CI half-width):

    dC   = C_forest - C_post
    U(dC) = sqrt(U(C_forest)^2 + U(C_post)^2)

A stock change whose U% is above 10% is discounted by DF (see ``conservative``).
Uncertainty of R and CF is left out of the analytical route, as in the module's equations;
``monte_carlo_stock_change`` adds it, as a check on how much it matters.
"""

from dataclasses import dataclass
from typing import Optional

import numpy as np
import pandas as pd

from .conservative import discount_factor, half_width, uncertainty_pct
from .constants import (BELOWGROUND_DECAY_YEARS, CARBON_FRACTION, CO2_PER_C,
                        ROOT_TO_SHOOT_TROPICAL_RAINFOREST, T_90_TWO_SIDED)


def to_co2e(agb_t_per_ha: float, root_to_shoot: float = ROOT_TO_SHOOT_TROPICAL_RAINFOREST,
            carbon_fraction: float = CARBON_FRACTION) -> float:
    """Total tree biomass stock (AGB + BGB) in t CO2e per ha."""
    return agb_t_per_ha * (1 + root_to_shoot) * carbon_fraction * CO2_PER_C


@dataclass
class StockChange:
    c_forest: float          # t CO2e/ha
    c_post: float            # t CO2e/ha
    delta: float             # t CO2e/ha
    delta_se: float
    uncertainty_pct: float
    discount_factor: float
    delta_discounted: float  # dC x (1 - DF)

    def as_dict(self):
        return dict(self.__dict__)


def stock_change(agb_forest: float, agb_forest_se: float, agb_post: float, agb_post_se: float,
                 root_to_shoot: float = ROOT_TO_SHOOT_TROPICAL_RAINFOREST,
                 carbon_fraction: float = CARBON_FRACTION) -> StockChange:
    k = (1 + root_to_shoot) * carbon_fraction * CO2_PER_C
    c_f, c_p = agb_forest * k, agb_post * k
    u_f, u_p = half_width(agb_forest_se * k), half_width(agb_post_se * k)
    delta = c_f - c_p
    u_delta = (u_f**2 + u_p**2) ** 0.5
    se_delta = u_delta / T_90_TWO_SIDED
    u_pct = uncertainty_pct(delta, se_delta)
    df = discount_factor(u_pct)
    return StockChange(c_f, c_p, delta, se_delta, u_pct, df, delta * (1 - df))


def class_mean_agb(cells: pd.DataFrame, mu_col: str = "MU", se_col: str = "SE") -> dict:
    """Mean aboveground biomass of a land class from 1 km GEDI L4B cells, with its SE.

    Two error sources are combined:
    * spread between cells, treating the cells as a sample of the class: sd / sqrt(n);
    * the cells' own model error. Neighbouring cells share the same GEDI models, so their
      errors are not independent and averaging does not shrink them. The mean of the cell
      SEs is used, which treats them as fully correlated (the conservative end).
    """
    n = len(cells)
    if n < 2:
        raise ValueError("Need at least 2 cells to estimate a class mean.")
    mu = float(cells[mu_col].mean())
    sampling_se = float(cells[mu_col].std(ddof=1) / np.sqrt(n))
    model_se = float(cells[se_col].mean())
    return {"mean": mu, "se": float(np.hypot(sampling_se, model_se)),
            "sampling_se": sampling_se, "model_se": model_se, "n_cells": n}


def monte_carlo_stock_change(agb_forest: float, agb_forest_se: float, agb_post: float,
                             agb_post_se: float, r_mean: float = ROOT_TO_SHOOT_TROPICAL_RAINFOREST,
                             r_sd: float = 0.0, cf_mean: float = CARBON_FRACTION,
                             cf_sd: float = 0.0, n: int = 100_000,
                             seed: Optional[int] = 1) -> dict:
    """Propagate the same inputs by simulation, optionally with uncertain R and CF.
    Biomass draws are truncated at zero."""
    rng = np.random.default_rng(seed)
    f = np.clip(rng.normal(agb_forest, agb_forest_se, n), 0, None)
    p = np.clip(rng.normal(agb_post, agb_post_se, n), 0, None)
    r = np.clip(rng.normal(r_mean, r_sd, n), 0, None)
    cf = np.clip(rng.normal(cf_mean, cf_sd, n), 0, None)
    d = (f - p) * (1 + r) * cf * CO2_PER_C
    lo, hi = np.percentile(d, [5, 95])
    return {"mean": float(d.mean()), "se": float(d.std(ddof=1)),
            "p05": float(lo), "p95": float(hi),
            "uncertainty_pct": 100 * (hi - lo) / 2 / float(d.mean())}


def annual_emissions(area_ha_per_year: float, agb_forest: float, agb_post: float,
                     years: int = 10, root_to_shoot: float = ROOT_TO_SHOOT_TROPICAL_RAINFOREST,
                     carbon_fraction: float = CARBON_FRACTION,
                     bgb_years: int = BELOWGROUND_DECAY_YEARS) -> pd.DataFrame:
    """Emissions per year from a constant annual deforested area.

    Aboveground stock change is emitted in the year of deforestation; belowground biomass
    of the cleared forest is emitted in equal parts over ``bgb_years`` (VMD0055 v1.1, Step 6).
    Post-deforestation belowground biomass is netted off the first year, a simplification.
    """
    k = carbon_fraction * CO2_PER_C
    above = area_ha_per_year * (agb_forest - agb_post) * k
    below_total = area_ha_per_year * (agb_forest - agb_post) * root_to_shoot * k
    rows = []
    for y in range(1, years + 1):
        cohorts = min(y, bgb_years)  # cohorts still decaying in year y
        rows.append({"year": y, "aboveground_tco2e": above,
                     "belowground_tco2e": cohorts * below_total / bgb_years})
    out = pd.DataFrame(rows)
    out["total_tco2e"] = out.aboveground_tco2e + out.belowground_tco2e
    return out
