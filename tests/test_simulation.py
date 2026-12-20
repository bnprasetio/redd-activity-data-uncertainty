import pytest

from reddcalc.sampling import allocate
from reddcalc.simulate import DEFAULT_SCENARIO as S, simulate, summarise


def test_map_count_is_biased_here():
    assert S.true_area == pytest.approx(26_630)
    assert (S.map_area - S.true_area) / S.true_area == pytest.approx(0.1265, abs=1e-3)


def test_estimator_unbiased_and_covers():
    n_h = allocate(S.stratum_areas, 3000, method="proportional")
    res = summarise(simulate(S, n_h, reps=4000, seed=7), S.true_area)
    assert abs(res["relative_bias_pct"]) < 1.0
    assert 0.87 < res["ci90_coverage"] < 0.93


def test_merging_strata_keeps_truth():
    m = S.merged("forest", "buffer", "no buffer")
    assert m.true_area == pytest.approx(S.true_area)
    assert m.total_area == pytest.approx(S.total_area)
