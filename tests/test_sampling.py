import numpy as np
import pytest

from reddcalc.sampling import allocate, predicted_se, required_n, target_se
from reddcalc.simulate import DEFAULT_SCENARIO as S


def test_allocations_add_up():
    for kw in (dict(method="proportional"), dict(method="neyman", expected_p=S.true_p),
               dict(method="minimum", minimum={"loss": 100, "buffer": 100})):
        n = allocate(S.stratum_areas, 1500, **kw)
        assert sum(n.values()) == 1500


def test_neyman_shares():
    n = allocate(S.stratum_areas, 100_000, method="neyman", expected_p=S.true_p)
    w = np.array(list(S.stratum_areas.values()))
    p = np.array(list(S.true_p.values()))
    share = w * np.sqrt(p * (1 - p))
    share /= share.sum()
    assert np.allclose(np.array(list(n.values())) / 100_000, share, atol=1e-4)


def test_required_n_meets_target():
    for alloc in ("neyman", "proportional"):
        n = required_n(S.stratum_areas, S.true_p, alloc)
        n_h = allocate(S.stratum_areas, n, method=alloc, expected_p=S.true_p)
        se = predicted_se(S.stratum_areas, S.true_p, n_h)
        assert se == pytest.approx(target_se(S.stratum_areas, S.true_p), rel=0.02)


def test_neyman_needs_fewer_points_than_proportional():
    assert required_n(S.stratum_areas, S.true_p, "neyman") < \
        required_n(S.stratum_areas, S.true_p, "proportional")
