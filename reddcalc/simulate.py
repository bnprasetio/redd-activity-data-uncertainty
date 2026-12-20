"""Monte Carlo test of the area estimator and of the 10% rule.

A scenario fixes, for each sampling stratum, its area and the true share of that area that
is deforestation (what a perfect visual interpreter would find). Each replicate draws a
stratified random sample, counts the deforestation points per stratum (binomial draws,
equivalent to simple random sampling within a large stratum), and estimates the area. Over
many replicates we can check what cannot be checked on one real sample:

* bias of the estimator against the known true area, and of plain map pixel counting;
* whether the nominal 90% confidence interval covers the truth 90% of the time;
* how often U% stays within 10%, and the expected inflation factor, by sample size and
  allocation.

The default scenario is illustrative only (round numbers in the range seen for a lowland
Kalimantan district); it is not derived from any real map or concession.
"""

from dataclasses import dataclass
from typing import Dict, Mapping

import numpy as np
import pandas as pd

from .conservative import inflation_factor
from .constants import T_90_TWO_SIDED, UNCERTAINTY_THRESHOLD_PCT
from .sampling import allocate


@dataclass
class Scenario:
    name: str
    stratum_areas: Dict[str, float]        # ha
    true_p: Dict[str, float]               # true share of deforestation in each stratum
    map_class_stratum: str = "loss"        # stratum the map calls deforestation
    notes: str = ""

    @property
    def total_area(self) -> float:
        return float(sum(self.stratum_areas.values()))

    @property
    def true_area(self) -> float:
        return float(sum(self.stratum_areas[h] * self.true_p[h] for h in self.stratum_areas))

    @property
    def map_area(self) -> float:
        return float(self.stratum_areas[self.map_class_stratum])

    def merged(self, into: str, drop: str, name: str) -> "Scenario":
        """Same landscape with stratum ``drop`` folded into ``into`` (e.g. no buffer)."""
        a, p = dict(self.stratum_areas), dict(self.true_p)
        a_new = a[into] + a[drop]
        p[into] = (a[into] * p[into] + a[drop] * p[drop]) / a_new
        a[into] = a_new
        del a[drop], p[drop]
        return Scenario(name, a, p, self.map_class_stratum, self.notes)


DEFAULT_SCENARIO = Scenario(
    name="Illustrative district, 6-year reference period",
    stratum_areas={"loss": 30_000.0, "buffer": 40_000.0, "forest": 500_000.0,
                   "nonforest": 430_000.0},
    true_p={"loss": 0.70, "buffer": 0.08, "forest": 0.004, "nonforest": 0.001},
    notes=("Map loss stratum is 70% real deforestation (the rest is plantation harvest, "
           "degradation or map error); deforestation the map missed sits mostly next to "
           "mapped loss (buffer) and thinly across stable forest."),
)


def simulate(scn: Scenario, n_h: Mapping[str, int], reps: int = 5000,
             seed: int = 42) -> pd.DataFrame:
    """One row per replicate: estimate, SE, U%, inflation factor, CI coverage."""
    rng = np.random.default_rng(seed)
    strata = list(scn.stratum_areas)
    a = np.array([scn.stratum_areas[h] for h in strata])
    w = a / a.sum()
    n = np.array([n_h[h] for h in strata], dtype=float)
    p = np.array([scn.true_p[h] for h in strata])
    hits = rng.binomial(n.astype(int)[None, :], p[None, :], size=(reps, len(strata)))
    ph = hits / n
    est = a.sum() * (w * ph).sum(axis=1)
    se = a.sum() * np.sqrt((w**2 * ph * (1 - ph) / (n - 1)).sum(axis=1))
    with np.errstate(divide="ignore", invalid="ignore"):
        u = np.where(est > 0, 100 * T_90_TWO_SIDED * se / est, np.inf)
    infl = np.array([inflation_factor(x) for x in u])
    truth = scn.true_area
    covered = (est - T_90_TWO_SIDED * se <= truth) & (truth <= est + T_90_TWO_SIDED * se)
    return pd.DataFrame({"estimate": est, "se": se, "u_pct": u, "inflation_factor": infl,
                         "covered": covered})


def summarise(df: pd.DataFrame, truth: float) -> Dict[str, float]:
    return {
        "mean_estimate": float(df.estimate.mean()),
        "relative_bias_pct": float(100 * (df.estimate.mean() - truth) / truth),
        "ci90_coverage": float(df.covered.mean()),
        "median_u_pct": float(df.u_pct.median()),
        "share_within_10pct": float((df.u_pct <= UNCERTAINTY_THRESHOLD_PCT).mean()),
        "mean_inflation_pct": float(100 * df.inflation_factor.mean()),
    }


def sweep(scn: Scenario, n_values, designs: Mapping[str, dict], reps: int = 5000,
          seed: int = 42) -> pd.DataFrame:
    """Summary per total sample size and allocation design.

    ``designs`` maps a label to keyword arguments for ``sampling.allocate`` (without
    n_total); expected_p for Neyman allocation is taken from the design, so a design can
    plan with wrong guesses, as happens in practice.
    """
    rows = []
    for label, kw in designs.items():
        for n_total in n_values:
            n_h = allocate(scn.stratum_areas, int(n_total), **kw)
            res = summarise(simulate(scn, n_h, reps, seed), scn.true_area)
            rows.append({"design": label, "n_total": int(n_total), **res,
                         **{f"n_{h}": v for h, v in n_h.items()}})
    return pd.DataFrame(rows)
