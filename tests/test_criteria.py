"""Synthetic tests of the Command 8 building blocks."""

import numpy as np
import pytest
from scipy.stats import spearmanr
from shapely.geometry import LineString, Point, box

from gfb.criteria import core as C
from gfb.criteria import fine, proximity
from gfb.criteria import terrain as CT
from gfb.harmonize.grid import Grid


def test_iec_class_by_local_wind_speed():
    v = np.array([6.0, 7.5, 7.6, 8.5, 8.6, 10.0, 11.0, np.nan], dtype=np.float32)
    assert list(C.iec_class_index(v)) == [2, 2, 1, 1, 0, 0, 0, -1]
    cf1, cf2, cf3 = (np.full(8, x, dtype=np.float32) for x in (0.1, 0.2, 0.3))
    cf, idx = C.wind_cf_by_class(v, cf1, cf2, cf3)
    assert np.allclose(cf[:7], [0.3, 0.3, 0.2, 0.2, 0.1, 0.1, 0.1]) and np.isnan(cf[7])


def test_solar_cf_is_pvout_over_24():
    assert C.solar_cf(np.array([4.8, 6.0], dtype=np.float32)).tolist() == pytest.approx([0.2, 0.25])


def test_usable_fraction_replaces_the_class_score():
    codes = (10, 40, 60)
    frac = np.array([[[0.5]], [[0.3]], [[0.2]]], dtype=np.float32)
    u = {10: 0.1, 40: 0.7, 60: 1.0}
    assert C.usable_fraction(frac, codes, u)[0, 0] == pytest.approx(0.5 * 0.1 + 0.3 * 0.7 + 0.2 * 1.0)
    frac[0, 0, 0] = np.nan
    assert np.isnan(C.usable_fraction(frac, codes, u)[0, 0])


def test_protected_share_scenarios_and_available_fraction():
    g = {"hard": np.array([0.2], np.float32), "iucn_iv": np.array([0.5], np.float32), "not_reported": np.array([0.1], np.float32)}
    assert C.protected_share(g, "central")[0] == pytest.approx(0.8)          # every designated polygon (D-31)
    assert C.protected_share(g, "permissive")[0] == pytest.approx(0.2)       # only Ia, Ib, II
    with pytest.raises(ValueError):
        C.protected_share(g, "restrictive")                                   # comes from the buffered raster
    fa = C.available_fraction(np.array([0.8]), np.array([0.25]), np.array([0.5]), np.array([0.1]))
    assert fa[0] == pytest.approx(0.8 * 0.75 * 0.5 * 0.9)


def test_normalization_uses_area_weighted_p5_p95():
    raw = np.arange(100, dtype=np.float32).reshape(10, 10)
    w = np.ones((10, 10))
    w[0, :] = 1000.0           # the first row (values 0..9) carries almost all the area
    dom = np.ones((10, 10), dtype=bool)
    out, (lo, hi) = C.normalize_p5_p95(raw, w, dom)
    assert hi < 20 and lo < 10 and out.max() == 1.0 and out.min() == 0.0


def test_weighted_spearman_matches_scipy_with_equal_weights_and_ties():
    rng = np.random.default_rng(3)
    x = rng.integers(0, 6, 400).astype(float)             # many ties
    y = x + rng.normal(0, 2, 400)
    rho = C.weighted_spearman(np.column_stack([x, y]), np.ones(400))
    assert rho[0, 1] == pytest.approx(spearmanr(x, y).statistic, abs=1e-9)
    # integer weights equal repetition
    w = rng.integers(1, 5, 400).astype(float)
    rep = np.repeat(np.arange(400), w.astype(int))
    r_rep = spearmanr(x[rep], y[rep]).statistic
    assert C.weighted_spearman(np.column_stack([x, y]), w)[0, 1] == pytest.approx(r_rep, abs=1e-9)


def test_stratified_sample_estimates_area_weighted_statistics():
    rng = np.random.default_rng(5)
    n = 50000
    lat = rng.uniform(40, 60, n)
    area = np.cos(np.radians(lat)) * 100
    val = lat + rng.normal(0, 1, n)
    idx, w = C.stratified_sample(lat, area, 5000, np.random.default_rng(1), strata=10)
    true = np.average(val, weights=area)
    est = np.average(val[idx], weights=w)
    assert est == pytest.approx(true, abs=0.15)
    assert len(set(idx)) == len(idx)


def test_polygon_fractions_half_cell_and_overlap_priority():
    grid = Grid(0.0, 0.04, 0.01, 4, 4)
    half = box(0.0, 0.0, 0.005, 0.04)                        # left half of the first column
    f = fine.polygon_class_fractions([(half, 1)], (1,), grid, factor=10, strip_rows=2)
    assert f[0, :, 0] == pytest.approx([0.5] * 4, abs=1e-6) and f[0, :, 1:].sum() == 0
    big = box(0.0, 0.0, 0.01, 0.04)
    f2 = fine.polygon_class_fractions([(big, 2), (half, 1)], (1, 2), grid, factor=10, strip_rows=2)   # code 2 wins
    assert f2[1, :, 0] == pytest.approx([1.0] * 4, abs=1e-6) and f2[0].sum() == 0
    f3 = fine.polygon_class_fractions([(big, 1), (half, 2)], (1, 2), grid, factor=10, strip_rows=2)   # code 2 on its half
    assert f3[1, :, 0] == pytest.approx([0.5] * 4, abs=1e-6) and f3[0, :, 0] == pytest.approx([0.5] * 4, abs=1e-6)


def test_line_buffer_fraction_follows_the_buffer_width():
    grid = Grid(10.0, 0.30, 0.01, 30, 30)
    line = LineString([(10.15, 0.0), (10.15, 0.30)])         # vertical line in the middle
    km = 0.01 * 111.195 * 1.5                                 # 1.5 cells on each side
    f = fine.line_buffer_fraction([line], grid, km, factor=10, strip_rows=10)
    col = f[10]                                               # a row far from the ends (near the equator cos = 1)
    assert col.sum() == pytest.approx(3.0, abs=0.15)          # buffer is 3 cells wide in total
    assert col[:12].sum() == 0 and col[18:].sum() == 0


def test_distance_to_nearest_line_cell():
    grid = Grid(30.0, 0.20, 0.01, 20, 20)
    presence = np.zeros(grid.shape, dtype=bool)
    presence[:, 5] = True                                     # a vertical line of cells
    targets = np.ones(grid.shape, dtype=bool)
    d = proximity.distance_to_presence_km(presence, grid, targets, cap_km=50.0)
    assert d[10, 5] == pytest.approx(0.0, abs=1e-3)
    assert d[10, 15] == pytest.approx(10 * 0.01 * 111.195 * np.cos(np.radians(0.1)), rel=0.01)
    d2 = proximity.distance_to_presence_km(presence, grid, targets, cap_km=0.5)
    assert d2.max() == pytest.approx(0.5)                     # capped
    assert np.isnan(proximity.distance_to_presence_km(presence, grid, targets & False, 5.0)).all()


def test_terrain_score_is_one_minus_slope_over_the_exclusion_limit():
    sl = np.array([0.0, 5.0, 10.0, 25.0, np.nan], dtype=np.float32)
    out = CT.terrain_score(sl, 10.0)
    assert out[:4].tolist() == pytest.approx([1.0, 0.5, 0.0, 0.0]) and np.isnan(out[4])      # D-35, clipped


def test_buffered_fraction_dilates_lines_and_polygons_and_unions_layers():
    from shapely.geometry import LineString

    grid = Grid(30.0, 0.30, 0.01, 30, 30)
    line = LineString([(30.15, 0.0), (30.15, 0.3)])
    f0 = fine.buffered_fraction([([line], True)], grid, 0.0, factor=10)
    f1 = fine.buffered_fraction([([line], True)], grid, 2.2239, factor=10)       # 0.02 degree each side
    assert 0 < f0.sum() < f1.sum()
    assert f1[10, 15] == pytest.approx(1.0) and f1[10, 5] == 0.0
    poly = box(30.00, 0.00, 30.05, 0.30)
    both = fine.buffered_fraction([([poly], False), ([line], True)], grid, 0.0, factor=10)
    only_poly = fine.buffered_fraction([([poly], False)], grid, 0.0, factor=10)
    assert both[10, 2] == pytest.approx(only_poly[10, 2]) and both.sum() > only_poly.sum()


@pytest.mark.parametrize(
    "call",
    [
        pytest.param(lambda g, p: fine.polygon_class_fractions([], (1,), g), id="no_polygons"),
        pytest.param(lambda g, p: fine.polygon_class_fractions([(p, 9)], (1,), g), id="no_known_class"),
        pytest.param(lambda g, p: fine.buffered_fraction([([], False)], g, 0.5), id="no_geometry"),
        pytest.param(lambda g, p: fine.buffered_fraction([([p], False), ([], True)], g, 0.0), id="one_empty_layer"),
        pytest.param(lambda g, p: fine.line_buffer_fraction([], g, 0.5), id="no_lines"),
    ],
)
def test_empty_vector_layer_raises_instead_of_returning_zeros(call):
    grid = Grid(30.0, 0.04, 0.01, 4, 4)
    with pytest.raises(ValueError, match="empty"):
        call(grid, box(30.00, 0.00, 30.02, 0.04))


def test_polygonal_repairs_bowties_and_drops_non_polygons():
    from shapely.geometry import Polygon

    from gfb.criteria.vectors import polygonal

    bow = Polygon([(0, 0), (2, 2), (2, 0), (0, 2)])               # self-intersecting
    v = polygonal(bow)
    assert v is not None and v.is_valid and v.geom_type in ("Polygon", "MultiPolygon") and v.area > 0
    assert polygonal(Point(0, 0)) is None
    ok = box(0, 0, 1, 1)
    assert polygonal(ok).equals(ok)


def test_capacity_blocked_in_final_mode_with_open_fractions():
    from gfb.core.schemas import Parameter

    openp = {"c20": Parameter(status="OPEN", unit="dimensionless", central=1.0)}
    assert C.technical_capacity_gw(1000.0, 48.0, "solar_pv", openp, final=False) == pytest.approx(48.0)
    with pytest.raises(ValueError):
        C.technical_capacity_gw(1000.0, 48.0, "solar_pv", openp, final=True)
    okp = {"c20": Parameter(unit="dimensionless", low=0.1, central=0.2, high=0.3, source_abnt="S")}
    assert C.technical_capacity_gw(1000.0, 48.0, "solar_pv", okp, final=True) == pytest.approx(48.0)


def test_resource_threshold_removes_pixels_from_f_avail():
    cf = np.array([0.10, 0.30, 0.45, np.nan], dtype=np.float32)
    fr = C.resource_pass(cf, 0.30)
    assert fr[0] == 0 and fr[1] == 1 and fr[2] == 1 and np.isnan(fr[3])
    one = np.ones(4, dtype=np.float32)
    zero = np.zeros(4, dtype=np.float32)
    fa = C.available_fraction(one, zero, one, zero, fr)
    assert fa[0] == 0 and fa[1] == 1 and np.isnan(fa[3])
    assert np.array_equal(C.available_fraction(one, zero, one, zero), one)       # without the filter nothing changes
