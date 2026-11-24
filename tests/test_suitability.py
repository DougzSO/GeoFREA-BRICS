"""Command 9: AHP weights and TOPSIS closeness (synthetic)."""

import numpy as np
import pytest
import yaml

from gfb.suitability import core as S
from gfb.suitability.run import CRITERIA, load_weights
from tests.conftest import REPO


def test_ahp_weights_of_a_consistent_matrix():
    w0 = np.array([0.5, 0.25, 0.15, 0.10])
    m = w0[:, None] / w0[None, :]
    w, cr = S.ahp_weights(m)
    assert np.allclose(w, w0) and cr < 1e-9


def test_ahp_rejects_inconsistent_and_non_reciprocal():
    bad = [[1, 9, 1 / 9, 1], [1 / 9, 1, 9, 1], [9, 1 / 9, 1, 1], [1, 1, 1, 1]]
    with pytest.raises(ValueError, match="consistency"):
        S.ahp_weights(bad)
    with pytest.raises(ValueError, match="reciprocal"):
        S.ahp_weights([[1, 2, 3], [2, 1, 2], [3, 2, 1]])


@pytest.mark.parametrize("tech", ["solar_pv", "wind_onshore"])
def test_repo_ahp_files(tech):
    w, cr, cfg = load_weights(REPO, tech)
    assert abs(w.sum() - 1) < 1e-9 and cr <= 0.10
    assert np.allclose(w, [cfg["eigen_weights"][c] for c in CRITERIA], atol=2e-3)
    assert min(cfg["n_per_criterion"].values()) >= 2


def test_topsis_single_normalization_ideals_are_weights():
    x = np.array([0.0, 0.5, 1.0], dtype=np.float32)
    w = 0.4
    v = S.weighted_values(x, w, cost=False)
    vc = S.weighted_values(x, w, cost=True)
    assert np.allclose(v, [0, 0.2, 0.4]) and np.allclose(vc, [0.4, 0.2, 0])
    assert v.max() == pytest.approx(w) and v.min() == 0


def test_closeness_in_unit_interval_and_ordering():
    rng = np.random.default_rng(1)
    crit = [rng.random(1000).astype(np.float32) for _ in range(4)]
    w = [0.4, 0.3, 0.2, 0.1]
    vals = [S.weighted_values(c, wi, cost=False) for c, wi in zip(crit, w)]
    c = S.closeness(vals, [v.max() for v in vals], [v.min() for v in vals])
    assert np.all((c >= 0) & (c <= 1))
    best = np.argmax(sum(wi * ci for wi, ci in zip(w, crit)))
    assert c[best] >= np.quantile(c, 0.9)
    # a pixel at every ideal has C* = 1, at every anti-ideal C* = 0
    top = S.closeness([np.array([0.4], np.float32)], [0.4], [0.0])
    bot = S.closeness([np.array([0.0], np.float32)], [0.4], [0.0])
    assert top[0] == 1.0 and bot[0] == 0.0
