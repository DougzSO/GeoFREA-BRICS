import numpy as np
import pytest
from affine import Affine
from pyproj import Geod
from shapely.geometry import MultiPolygon, Polygon, box

from gfb.core import geodesy as g
from gfb.core.rng import RunRng

GEOD = Geod(ellps="WGS84")


def _dense_cell_area_km2(lat0, lat1, lon0, lon1, n=200):
    """Independent reference: geodesic area of a cell whose parallels are densified."""
    xs = list(np.linspace(lon0, lon1, n)) + [lon1] * 2 + list(np.linspace(lon1, lon0, n)) + [lon0] * 2
    ys = [lat0] * n + [lat0, lat1] + [lat1] * n + [lat1, lat0]
    return abs(GEOD.polygon_area_perimeter(xs, ys)[0]) / 1e6


def test_ellipsoid_total_area():
    # WGS84 ellipsoid surface area, 510,065,621.7 km2 (value implied by the ellipsoid definition)
    assert g.ELLIPSOID_AREA_KM2 == pytest.approx(510_065_621.72, rel=1e-8)
    assert g.cell_area_km2(-90, 90, 360) == pytest.approx(g.ELLIPSOID_AREA_KM2, rel=1e-12)


@pytest.mark.parametrize("lat0", [-60.0, -22.5, 0.0, 10.0, 47.3, 70.0])
def test_cell_area_matches_pyproj_geod(lat0):
    d = 0.01
    ref = _dense_cell_area_km2(lat0, lat0 + d, 10.0, 10.0 + d)
    assert g.cell_area_km2(lat0, lat0 + d, d) == pytest.approx(ref, rel=2e-6)


def test_cell_area_larger_cells_and_symmetry():
    ref = _dense_cell_area_km2(30, 40, 0, 10, n=400)
    assert g.cell_area_km2(30, 40, 10) == pytest.approx(ref, rel=1e-4)
    assert g.cell_area_km2(-40, -30, 10) == pytest.approx(g.cell_area_km2(30, 40, 10), rel=1e-12)


def test_row_areas_sum_to_band_area_exactly():
    tf = Affine(0.01, 0, 20.0, 0, -0.01, 10.0)
    rows = g.row_area_km2(tf, 1000)  # 10N down to 0
    assert rows.sum() * (5.0 / 0.01) == pytest.approx(g.cell_area_km2(0, 10, 5.0), rel=1e-10)
    assert np.all(np.diff(rows) > 0)  # rows go south: pixel area grows toward the equator


def test_pixel_area_array_is_broadcast_view_with_right_shape():
    tf = Affine(0.01, 0, 0.0, 0, -0.01, 5.0)
    a = g.pixel_area_array(tf, 50, 30)
    assert a.shape == (50, 30) and not a.flags.writeable
    assert np.all(a[:, 0] == a[:, -1])


def test_latitude_out_of_range_rejected():
    with pytest.raises(ValueError):
        g.row_area_km2(Affine(0.01, 0, 0, 0, -0.01, 95.0), 10)


def test_rotated_transform_rejected():
    with pytest.raises(ValueError):
        g.row_area_km2(Affine(0.01, 0.001, 0, 0, -0.01, 5.0), 10)


def test_geodesic_polygon_area_with_hole():
    hole_ring = [(1, 1), (2, 1), (2, 2), (1, 2)]
    outer = Polygon([(0, 0), (4, 0), (4, 4), (0, 4)], holes=[hole_ring])
    full = g.geodesic_polygon_area_km2(Polygon(outer.exterior))
    hole = g.geodesic_polygon_area_km2(Polygon(hole_ring))
    assert g.geodesic_polygon_area_km2(outer) == pytest.approx(full - hole)


def test_equal_area_polygon_of_a_box_is_the_band_area_even_for_wide_boxes():
    assert g.equal_area_polygon_km2(box(20, 41, 180, 70)) == pytest.approx(g.cell_area_km2(41, 70, 160.0), rel=1e-12)
    # pyproj.Geod joins vertices by geodesics, so it is unusable for such a wide box
    assert abs(g.geodesic_polygon_area_km2(box(20, 41, 180, 70)) / g.cell_area_km2(41, 70, 160.0) - 1) > 0.1


def test_equal_area_agrees_with_geod_for_densely_vertexed_polygons():
    n = 200
    ring = [(10 + 4 * i / n, 0) for i in range(n)] + [(14, 5 * i / n) for i in range(n)] + [(14 - 4 * i / n, 5) for i in range(n)] + [(10, 5 - 5 * i / n) for i in range(n)]
    poly = Polygon(ring)
    assert g.equal_area_polygon_km2(poly) == pytest.approx(g.geodesic_polygon_area_km2(poly), rel=1e-5)
    hole = Polygon([(0, 0), (4, 0), (4, 4), (0, 4)], holes=[[(1, 1), (2, 1), (2, 2), (1, 2)]])
    assert g.equal_area_polygon_km2(hole) == pytest.approx(g.cell_area_km2(0, 4, 4) - g.cell_area_km2(1, 2, 1), rel=1e-12)


def test_grid_area_of_a_box_equals_band_area():
    geom = box(10.0, -5.0, 12.0, 5.0)
    area, n = g.geometry_grid_area_km2(geom, 0.01, chunk_rows=300)
    assert n == 200 * 1000
    assert area == pytest.approx(g.cell_area_km2(-5, 5, 2.0), rel=1e-9)


def test_grid_area_matches_geodesic_area_for_a_synthetic_polygon():
    poly = Polygon([(10, 0), (13, 1), (14, 4), (11, 5), (9, 3)])
    area, _ = g.geometry_grid_area_km2(poly, 0.01)
    assert area == pytest.approx(g.geodesic_polygon_area_km2(poly), rel=0.005)


def test_lon_0_360_makes_antimeridian_polygon_contiguous():
    east = box(170, 60, 180, 70)
    west = box(-180, 60, -170, 70)
    shifted = g.to_lon_0_360(MultiPolygon([east, west]))
    assert shifted.bounds == (170.0, 60.0, 190.0, 70.0)
    assert shifted.buffer(0).geom_type == "Polygon"  # merged into one piece
    a360, _ = g.geometry_grid_area_km2(MultiPolygon([east, west]), 0.01, "0..360")
    assert a360 == pytest.approx(g.cell_area_km2(60, 70, 20.0), rel=1e-9)
    # no empty column across the seam
    assert g.geometry_grid_area_km2(box(179, 60, 181, 70), 0.01)[1] == 200 * 1000


def test_lon_shift_rejects_part_straddling_zero():
    with pytest.raises(ValueError):
        g.to_lon_0_360(box(-1, 0, 1, 1))


# ---- weighted statistics (D-16) ----------------------------------------------------------

def test_weighted_quantile_inverted_cdf_equals_numpy_reference():
    rng = np.random.default_rng(3)
    v = rng.normal(size=500)
    w = rng.integers(1, 6, size=500).astype(float)
    qs = np.array([0.0, 0.05, 0.25, 0.5, 0.95, 1.0])
    ours = g.weighted_quantile(v, w, qs)
    ref = np.quantile(v, qs, weights=w, method="inverted_cdf")
    assert np.array_equal(ours, ref)
    rep = np.quantile(np.repeat(v, w.astype(int)), qs, method="inverted_cdf")  # replication equivalence
    assert np.array_equal(ours, rep)


def test_weighted_quantile_known_solution():
    # values 1,2,3 with weights 1,1,8: total 10; the median needs cumulative weight 5 -> 3
    assert g.weighted_quantile([1, 2, 3], [1, 1, 8], 0.5)[0] == 3
    assert g.weighted_quantile([1, 2, 3], [1, 1, 8], 0.2)[0] == 2
    assert g.weighted_quantile([1, 2, 3], [1, 1, 8], 0.1)[0] == 1


def test_equal_weights_agree_with_numpy_percentile():
    rng = np.random.default_rng(4)
    v = rng.normal(size=100_001)
    w = np.full_like(v, 2.5)
    for p in (5, 50, 95):
        assert g.weighted_percentile(v, w, p)[0] == pytest.approx(np.percentile(v, p), abs=1e-3)


def test_weighted_quantile_hazen_equal_weights_equals_numpy_hazen():
    rng = np.random.default_rng(5)
    v = rng.normal(size=777)
    qs = np.array([0.05, 0.3, 0.5, 0.95])
    ours = g.weighted_quantile(v, np.ones_like(v), qs, method="hazen")
    assert ours == pytest.approx(np.quantile(v, qs, method="hazen"))


def test_weighting_changes_the_answer_when_area_varies():
    # many small-area pixels with value 1, few large-area pixels with value 10
    v = np.concatenate([np.full(900, 1.0), np.full(100, 10.0)])
    w = np.concatenate([np.full(900, 0.5), np.full(100, 5.0)])
    assert np.median(v) == 1.0                       # unweighted
    assert g.weighted_quantile(v, w, 0.5)[0] == 10.0  # area 500 of 950 is value 10
    assert g.weighted_mean(v, w) == pytest.approx((900 * 0.5 * 1 + 100 * 5.0 * 10) / (900 * 0.5 + 100 * 5.0))


def test_nonfinite_and_zero_weight_dropped_and_errors():
    assert g.weighted_quantile([1, np.nan, 3, 100], [1, 1, 1, 0], 1.0)[0] == 3
    with pytest.raises(ValueError):
        g.weighted_quantile([np.nan], [1], 0.5)
    with pytest.raises(ValueError):
        g.weighted_quantile([1, 2], [1, -1], 0.5)
    with pytest.raises(ValueError):
        g.weighted_quantile([1, 2], [1, 1], 1.5)
    with pytest.raises(ValueError):
        g.weighted_quantile([1, 2], [1], 0.5)


def test_weighted_sum_mean_histogram():
    v, w = np.array([1.0, 2.0, 3.0]), np.array([1.0, 2.0, 1.0])
    assert g.weighted_sum(v, w) == 8.0
    assert g.weighted_mean(v, w) == 2.0
    counts, edges = g.weighted_histogram(v, w, bins=[0, 1.5, 2.5, 3.5])
    assert counts.tolist() == [1.0, 2.0, 1.0] and edges.tolist() == [0, 1.5, 2.5, 3.5]


def test_weighted_sample_single_draw_probability_is_proportional_to_weight():
    w = np.array([1.0, 3.0, 0.0, np.nan, 6.0])
    rng = RunRng(1).stream("T", "t", "sample")
    n = 30_000
    hits = np.zeros(5)
    for _ in range(n):
        hits[g.weighted_sample_indices(w, 1, rng)[0]] += 1
    p = hits / n
    assert p[2] == 0 and p[3] == 0
    assert p[[0, 1, 4]] == pytest.approx([0.1, 0.3, 0.6], abs=0.012)


def test_weighted_sample_returns_distinct_indices_and_all_if_n_large():
    w = np.arange(1.0, 101.0)
    idx = g.weighted_sample_indices(w, 40, np.random.default_rng(2))
    assert len(set(idx.tolist())) == 40
    assert len(g.weighted_sample_indices(w, 500, np.random.default_rng(2))) == 100
    # heavier items are drawn more often in aggregate
    mean_w = np.mean([w[g.weighted_sample_indices(w, 10, np.random.default_rng(s))].mean() for s in range(200)])
    assert mean_w > w.mean()
