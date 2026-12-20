"""Sample size and allocation for a stratified estimate of deforested area.

The planning inputs are the stratum area weights W_h and the expected share p_h of points in
each stratum whose reference class will be deforestation: close to the map's user's
accuracy in the loss stratum, and the expected omission rate in the other strata. With
S_h = sqrt(p_h (1 - p_h)) and a target standard error V^(1/2) of the proportion
(Cochran 1977, ch. 5, ignoring the finite population correction):

    Neyman allocation:        n = (sum_h W_h S_h)^2 / V,      n_h = n W_h S_h / sum W S
    Proportional allocation:  n = sum_h W_h S_h^2 / V,        n_h = n W_h

The target comes from the 10% rule: a 90% CI half-width of 10% of the expected deforested
proportion P gives V^(1/2) = 0.10 P / t90.
"""

from typing import Dict, Mapping, Optional

import numpy as np
import pandas as pd

from .constants import T_90_TWO_SIDED, UNCERTAINTY_THRESHOLD_PCT


def _w(stratum_areas: Mapping[str, float]) -> pd.Series:
    a = pd.Series(stratum_areas, dtype=float)
    return a / a.sum()


def target_se(stratum_areas: Mapping[str, float], expected_p: Mapping[str, float],
              rel_half_width_pct: float = UNCERTAINTY_THRESHOLD_PCT,
              t: float = T_90_TWO_SIDED) -> float:
    w, p = _w(stratum_areas), pd.Series(expected_p, dtype=float)
    big_p = float((w * p.reindex(w.index)).sum())
    return rel_half_width_pct / 100.0 * big_p / t


def required_n(stratum_areas: Mapping[str, float], expected_p: Mapping[str, float],
               allocation: str = "neyman",
               rel_half_width_pct: float = UNCERTAINTY_THRESHOLD_PCT) -> int:
    """Total sample size expected to meet the target half-width."""
    w = _w(stratum_areas)
    s = np.sqrt(pd.Series(expected_p, dtype=float).reindex(w.index).clip(0, 1)
                * (1 - pd.Series(expected_p, dtype=float).reindex(w.index).clip(0, 1)))
    v = target_se(stratum_areas, expected_p, rel_half_width_pct) ** 2
    if allocation == "neyman":
        n = (w * s).sum() ** 2 / v
    elif allocation == "proportional":
        n = (w * s**2).sum() / v
    else:
        raise ValueError("allocation must be 'neyman' or 'proportional'")
    return int(np.ceil(n))


def allocate(stratum_areas: Mapping[str, float], n_total: int, method: str = "neyman",
             expected_p: Optional[Mapping[str, float]] = None,
             minimum: Optional[Mapping[str, int]] = None) -> Dict[str, int]:
    """Split ``n_total`` points between strata.

    method: "proportional" (n_h ~ W_h), "neyman" (n_h ~ W_h S_h, needs expected_p) or
    "minimum" (each stratum first gets ``minimum[h]`` points, the rest is proportional),
    the compromise Olofsson et al. (2014) suggest so small strata are sampled enough.
    Every stratum gets at least 2 points so its variance can be computed.
    """
    w = _w(stratum_areas)
    if method == "proportional":
        share = w
        base = pd.Series(0, index=w.index)
    elif method == "neyman":
        if expected_p is None:
            raise ValueError("Neyman allocation needs expected_p")
        p = pd.Series(expected_p, dtype=float).reindex(w.index).clip(0, 1)
        ws = w * np.sqrt(p * (1 - p))
        share = ws / ws.sum()
        base = pd.Series(0, index=w.index)
    elif method == "minimum":
        base = pd.Series(minimum or {}, dtype=float).reindex(w.index).fillna(0)
        share = w
    else:
        raise ValueError("method must be 'proportional', 'neyman' or 'minimum'")
    remaining = n_total - int(base.sum())
    if remaining < 0:
        raise ValueError("The minimums add up to more than n_total.")
    raw = base + remaining * share
    n = np.floor(raw).astype(int)
    # Largest remainders get the leftover points, so the total is exact.
    leftover = n_total - int(n.sum())
    order = (raw - n).sort_values(ascending=False).index[:leftover]
    n[order] += 1
    n = n.clip(lower=2)
    return {k: int(v) for k, v in n.items()}


def predicted_se(stratum_areas: Mapping[str, float], expected_p: Mapping[str, float],
                 n_h: Mapping[str, int]) -> float:
    """Standard error of the deforested proportion expected for a given allocation."""
    w = _w(stratum_areas)
    p = pd.Series(expected_p, dtype=float).reindex(w.index)
    n = pd.Series(n_h, dtype=float).reindex(w.index)
    return float(np.sqrt((w**2 * p * (1 - p) / (n - 1)).sum()))
