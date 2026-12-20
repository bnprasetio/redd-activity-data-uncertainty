"""Uncertainty and conservative adjustments, after VMD0055 v1.1.

Notation follows the module: U is the half-width of the two-sided 90% confidence interval
(t90 x standard error), and U% is U as a percentage of the estimate.

* Area of deforestation (Eq. 28 to 31 in v1.1): when U% > 10, the area is inflated by
  IF = U% / (100 x t90) x t66.67, which works out to t66.67 x SE / estimate. Used for project
  monitoring, where a larger observed loss means fewer credits.
* Carbon stock change (Eq. 9 to 11): when U% > 10, the stock change is discounted by
  DF = U% x t66.67 / (100 x t90).

Both are the same quantity: the distance from the estimate to its one-sided 66.67% bound,
as a fraction of the estimate. Section numbers and equation numbers are from the v1.1 text;
check them against VMD0055 v1.2 (December 2026) before relying on them.
"""

from .constants import T_66_67_ONE_SIDED, T_90_TWO_SIDED, UNCERTAINTY_THRESHOLD_PCT


def half_width(se: float, t: float = T_90_TWO_SIDED) -> float:
    """Half-width U of the two-sided 90% confidence interval."""
    return t * se


def uncertainty_pct(estimate: float, se: float, t: float = T_90_TWO_SIDED) -> float:
    """U% = 100 x t90 x SE / estimate. Infinite when the estimate is zero."""
    if estimate == 0:
        return float("inf")
    return 100.0 * t * se / abs(estimate)


def _one_sided_fraction(u_pct: float, threshold_pct: float) -> float:
    if u_pct <= threshold_pct:
        return 0.0
    return u_pct / (100.0 * T_90_TWO_SIDED) * T_66_67_ONE_SIDED


def inflation_factor(u_pct: float, threshold_pct: float = UNCERTAINTY_THRESHOLD_PCT) -> float:
    """IF for a monitored deforestation area (0 when U% <= threshold)."""
    return _one_sided_fraction(u_pct, threshold_pct)


def discount_factor(u_pct: float, threshold_pct: float = UNCERTAINTY_THRESHOLD_PCT) -> float:
    """DF for a carbon stock change (0 when U% <= threshold)."""
    return _one_sided_fraction(u_pct, threshold_pct)
