"""Command 9: AHP weights and TOPSIS closeness (synthetic)."""

from types import SimpleNamespace

import numpy as np
import pytest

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
    vals = [S.weighted_values(c, wi, cost=False) for c, wi in zip(crit, w, strict=True)]
    c = S.closeness(vals, [v.max() for v in vals], [v.min() for v in vals])
    assert np.all((c >= 0) & (c <= 1))
    best = np.argmax(sum(wi * ci for wi, ci in zip(w, crit, strict=True)))
    assert c[best] >= np.quantile(c, 0.9)
    # a pixel at every ideal has C* = 1, at every anti-ideal C* = 0
    top = S.closeness([np.array([0.4], np.float32)], [0.4], [0.0])
    bot = S.closeness([np.array([0.0], np.float32)], [0.4], [0.0])
    assert top[0] == 1.0 and bot[0] == 0.0


def _matrices():
    import yaml as _y
    d = _y.safe_load((REPO / "config" / "ahp" / "solar_pv.yaml").read_text(encoding="utf-8"))
    return np.array(d["p10_matrix"]), np.array(d["p90_matrix"]), np.array(d["median_matrix"])


def test_closeness_batch_equals_general_formula():
    rng = np.random.default_rng(3)
    x = rng.random((500, 4)).astype(np.float32)
    x[0], x[1] = 0.0, 1.0                                  # reach the extremes
    w = np.array([[0.5, 0.25, 0.15, 0.10], [0.3, 0.3, 0.2, 0.2]])
    cb = S.closeness_batch(x, w ** 2, np.ones(4, np.float32), np.zeros(4, np.float32))
    for j in range(2):
        vals = [S.weighted_values(x[:, k], w[j, k], cost=False) for k in range(4)]
        c = S.closeness(vals, w[j], [0.0] * 4)
        assert np.allclose(cb[:, j], c, atol=1e-5)


def test_perturbed_weights_are_reciprocal_consistent_and_reproducible():
    p10, p90, med = _matrices()
    a, st = S.sample_pairwise_weights(np.random.default_rng(1), p10, p90, 40)
    b, _ = S.sample_pairwise_weights(np.random.default_rng(1), p10, p90, 40)
    assert np.array_equal(a, b) and a.shape == (40, 4) and np.allclose(a.sum(axis=1), 1)
    assert st["accepted"] == 40 and st["proposed"] >= 40
    w0, _ = S.ahp_weights(med)
    assert np.all(np.abs(np.median(a, axis=0) - w0) < 0.1)


def test_zone_cut_returns_requested_area_share():
    from gfb.suitability import uncertainty as U
    rng = np.random.default_rng(5)
    n, nb = 20000, 2000
    x = rng.random((n, 4)).astype(np.float32)
    x[0], x[1] = 0.0, 1.0
    w = (rng.random(n) + 0.1).astype(np.float32)
    cf = rng.random(n).astype(np.float32)
    w2 = np.array([[0.5, 0.25, 0.15, 0.10], [0.25, 0.25, 0.25, 0.25]]) ** 2
    one, zero = np.ones(4, np.float32), np.zeros(4, np.float32)
    hA, hE = U.zone_histograms(x, w, cf, w2, nb, 7000, one, zero)
    cut, area, en = U.zone_cut(hA, hE, [0.10, 0.25, 0.50])
    total = float(w.sum(dtype=np.float64))
    for j in range(2):
        for k, sh in enumerate([0.10, 0.25, 0.50]):
            assert area[j, k] >= sh * total - 1e-6 and area[j, k] < (sh + 0.01) * total
            c = S.closeness_batch(x, w2[j:j + 1], one, zero)[:, 0]
            b = np.minimum((c * nb).astype(np.int32), nb - 1)
            assert abs(float(w[b >= cut[j, k]].sum(dtype=np.float64)) - area[j, k]) < 1e-3 * total
    assert np.all(cut[:, 0] >= cut[:, 1]) and np.all(cut[:, 1] >= cut[:, 2])


@pytest.mark.parametrize("missing", [0, 1])
def test_uncertainty_tech_checks_that_every_domain_pixel_is_written(tmp_path, monkeypatch, missing):
    import rasterio
    from rasterio.transform import from_origin

    from gfb.core.rng import RunRng
    from gfb.suitability import uncertainty as U

    shape, tech = (4, 5), "solar_pv"
    transform = from_origin(0.0, 4.0, 1.0, 1.0)
    (tmp_path / tech).mkdir()
    with rasterio.open(tmp_path / tech / "domain.tif", "w", driver="GTiff", height=shape[0], width=shape[1], count=1, dtype="uint8",
                       crs="EPSG:4326", transform=transform) as dst:
        dst.write(np.ones(shape, np.uint8), 1)
    n = shape[0] * shape[1] + missing                      # loaded domain larger than the one found when writing
    rng = np.random.default_rng(7)
    x = rng.random((n, 4)).astype(np.float32)
    domain = (x, np.ones(n, np.float32), rng.random(n).astype(np.float32))
    monkeypatch.setattr(U, "load_domain", lambda ctx, tech: domain)
    pert = SimpleNamespace(batch=20, block_pixels=4000, cstar_hist_bins=200, min_realizations=20, max_realizations=20,
                           convergence_tol=0.01, convergence_hits=1, convergence_share=0.25, stable_probability=0.9)
    settings = SimpleNamespace(suitability=SimpleNamespace(perturbation=pert, priority_zone_shares=[0.25]))
    ctx = SimpleNamespace(iso="ZAF", crit_dir=tmp_path, grid=SimpleNamespace(shape=shape, transform=transform))
    args = (ctx, tech, REPO, settings, 30.0, RunRng(1), lambda msg: None)
    if missing:
        with pytest.raises(ValueError, match=f"wrote {n - missing} domain pixels to the rasters, expected {n}"):
            U.uncertainty_tech(*args)
    else:
        assert U.uncertainty_tech(*args)["n_domain_pixels"] == n


def test_closeness_batch_with_non_unit_extremes_matches_general_formula():
    rng = np.random.default_rng(9)
    x = (0.05 + 0.9 * rng.random((300, 4))).astype(np.float32)
    xmax, xmin = x.max(axis=0), x.min(axis=0)
    w = np.array([[0.4, 0.3, 0.2, 0.1]])
    cb = S.closeness_batch(x, w ** 2, xmax, xmin)[:, 0]
    vals = [S.weighted_values(x[:, k], w[0, k], cost=False) for k in range(4)]
    c = S.closeness(vals, [v.max() for v in vals], [v.min() for v in vals])
    assert np.allclose(cb, c, atol=1e-5)
