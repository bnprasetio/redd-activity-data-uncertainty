"""Stratified estimation of area from a reference sample.

A map is used only to build sampling strata. Areas are estimated from a stratified random
sample of points whose reference class was read by visual interpretation of imagery, which
removes the map's own commission and omission errors from the estimate (Cochran 1977,
ch. 5; Olofsson et al. 2014, Remote Sensing of Environment 148: 42-57).

For a reference class k and strata h with area weights W_h = A_h / A:

    p_k        = sum_h  W_h * n_hk / n_h                                  (VMD0055 v1.1 Eq. 23)
    Var(p_k)   = sum_h  W_h^2 * p_hk (1 - p_hk) / (n_h - 1)               (Eq. 26)
    A_k        = A * p_k,   SE(A_k) = A * sqrt(Var(p_k))                  (Eq. 24, 27)
    U%         = 100 * t90 * SE(A_k) / A_k                                (Eq. 28)
"""

from dataclasses import dataclass
from typing import Dict, Mapping, Sequence

import numpy as np
import pandas as pd

from .conservative import inflation_factor, uncertainty_pct
from .constants import T_90_TWO_SIDED


@dataclass
class AreaEstimate:
    reference_class: str
    proportion: float
    proportion_se: float
    area_ha: float
    area_se_ha: float
    ci90_low_ha: float
    ci90_high_ha: float
    uncertainty_pct: float
    inflation_factor: float
    inflated_area_ha: float
    map_area_ha: float = float("nan")  # area the map itself shows for that class, if known

    def as_dict(self) -> Dict[str, float]:
        return dict(self.__dict__)


def _weights(stratum_areas: Mapping[str, float]) -> pd.Series:
    a = pd.Series(stratum_areas, dtype=float)
    if (a < 0).any() or a.sum() <= 0:
        raise ValueError("Stratum areas must be non-negative and sum to more than zero.")
    return a / a.sum()


def count_matrix(sample: pd.DataFrame, stratum_col: str = "stratum",
                 reference_col: str = "ref_class") -> pd.DataFrame:
    """Strata x reference classes table of sample counts (rows are strata)."""
    if sample[reference_col].isna().any():
        raise ValueError("Every sample point needs a reference class before estimation.")
    return pd.crosstab(sample[stratum_col], sample[reference_col])


def estimate_area(stratum_areas: Mapping[str, float], counts: pd.DataFrame,
                  reference_class: str, map_area_ha: float = float("nan"),
                  t: float = T_90_TWO_SIDED) -> AreaEstimate:
    """Area of one reference class from a strata x classes count table.

    ``stratum_areas`` holds the mapped area (ha) of every stratum, including strata that got
    no sample point (they then make the estimate fail, because they cannot be skipped).
    """
    w = _weights(stratum_areas)
    total = float(pd.Series(stratum_areas, dtype=float).sum())
    counts = counts.reindex(index=w.index).fillna(0)
    n_h = counts.sum(axis=1)
    if (n_h < 2).any():
        missing = list(n_h[n_h < 2].index)
        raise ValueError(f"Strata {missing} have fewer than 2 sample points; the variance "
                         "needs at least 2 in every stratum.")
    n_hk = counts[reference_class] if reference_class in counts.columns else 0 * n_h
    p_hk = n_hk / n_h
    p = float((w * p_hk).sum())
    var = float((w**2 * p_hk * (1 - p_hk) / (n_h - 1)).sum())
    se_p = var ** 0.5
    area, se_a = total * p, total * se_p
    u = uncertainty_pct(area, se_a, t)
    inf = inflation_factor(u)
    return AreaEstimate(
        reference_class=reference_class, proportion=p, proportion_se=se_p,
        area_ha=area, area_se_ha=se_a,
        ci90_low_ha=area - t * se_a, ci90_high_ha=area + t * se_a,
        uncertainty_pct=u, inflation_factor=inf, inflated_area_ha=area * (1 + inf),
        map_area_ha=map_area_ha,
    )


def accuracy(stratum_areas: Mapping[str, float], counts: pd.DataFrame,
             class_of_stratum: Mapping[str, str]) -> pd.DataFrame:
    """User's accuracy (with SE) of strata that stand for a map class, and the estimated
    producer's accuracy of that class (point estimate), after Olofsson et al. (2014).

    ``class_of_stratum`` maps a stratum to the reference class it claims, e.g.
    {"loss": "deforestation"}. Strata such as a buffer, which claim no class, are left out.
    """
    w = _weights(stratum_areas)
    counts = counts.reindex(index=w.index).fillna(0)
    n_h = counts.sum(axis=1)
    p_hat = counts.div(n_h, axis=0).mul(w, axis=0)  # estimated area proportions p_hk
    rows = []
    for stratum, cls in class_of_stratum.items():
        n_correct = counts.loc[stratum, cls] if cls in counts.columns else 0.0
        ua = n_correct / n_h[stratum]
        ua_se = (ua * (1 - ua) / (n_h[stratum] - 1)) ** 0.5
        p_class = p_hat[cls].sum() if cls in p_hat.columns else 0.0
        pa = p_hat.loc[stratum, cls] / p_class if p_class > 0 else float("nan")
        rows.append({"stratum": stratum, "reference_class": cls, "users_accuracy": ua,
                     "users_accuracy_se": ua_se, "producers_accuracy": pa,
                     "n": int(n_h[stratum])})
    return pd.DataFrame(rows)


def overall_accuracy(stratum_areas: Mapping[str, float], counts: pd.DataFrame,
                     class_of_stratum: Mapping[str, str]) -> float:
    """Estimated overall accuracy, counting a point as correct when its reference class is
    the class its stratum stands for (buffer strata count as correct when the reference
    class is the one given for them in ``class_of_stratum``)."""
    w = _weights(stratum_areas)
    counts = counts.reindex(index=w.index).fillna(0)
    n_h = counts.sum(axis=1)
    oa = 0.0
    for stratum, cls in class_of_stratum.items():
        n_correct = counts.loc[stratum, cls] if cls in counts.columns else 0.0
        oa += w[stratum] * n_correct / n_h[stratum]
    return float(oa)


def estimate_from_binary(stratum_areas: Mapping[str, float], n_h: Sequence[int],
                         hits_h: Sequence[int], t: float = T_90_TWO_SIDED) -> AreaEstimate:
    """Shortcut used by the simulation: per-stratum sample sizes and counts of points whose
    reference class is the class of interest."""
    strata = list(stratum_areas)
    counts = pd.DataFrame({"yes": np.asarray(hits_h, float),
                           "no": np.asarray(n_h, float) - np.asarray(hits_h, float)},
                          index=strata)
    return estimate_area(stratum_areas, counts, "yes", t=t)
