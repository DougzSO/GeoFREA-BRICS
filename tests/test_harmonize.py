"""Synthetic tests of the harmonization building blocks (grid, 0-360 reading, class fractions, slope, masks)."""

import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin
from shapely.geometry import box

from gfb.core import geodesy
from gfb.harmonize import grid as G
from gfb.harmonize import landcover as LC
from gfb.harmonize import masks as M
from gfb.harmonize import terrain


def _tif(path, arr, west, north, res, nodata=None, dtype=None):
    arr = np.asarray(arr)
    with rasterio.open(path, "w", driver="GTiff", height=arr.shape[0], width=arr.shape[1], count=1,
                       dtype=dtype or arr.dtype, crs="EPSG:4326", transform=from_origin(west, north, res, res),
                       nodata=nodata) as d:
        d.write(arr, 1)
    return path


def test_grid_matches_the_area_check_of_geodesy():
    geom = box(10.0, -5.0, 12.5, -2.0)
    grid, g = G.build_grid(geom, 0.01)
    inside = G.country_mask(grid, g)
    area = G.area_raster_km2(grid)
    a_ref, n_ref = geodesy.geometry_grid_area_km2(geom, 0.01)
    assert int(inside.sum()) == n_ref
    assert float(area[inside].sum(dtype=np.float64)) == pytest.approx(a_ref, rel=1e-6)
    assert grid.res == 0.01 and abs(grid.west / 0.01 - round(grid.west / 0.01)) < 1e-6


def test_reading_across_the_antimeridian_has_no_seam(tmp_path):
    """A source in -180..180 is read onto a 0-360 grid: columns on both sides of 180 are filled."""
    arr = np.arange(400 * 800, dtype=np.float32).reshape(400, 800) / 1000.0 + 1.0
    src = _tif(tmp_path / "w.tif", arr, 176.0, 66.0, 0.01)         # 176..184 as written in 0-360
    src2 = _tif(tmp_path / "e.tif", arr[:, :400], -180.0, 66.0, 0.01)  # -180..-176 (= 180..184)
    grid = G.Grid(west=176.0, north=66.0, res=0.01, height=400, width=800, lon_convention="0..360")
    assert grid.column_split() == 400
    out = G.read_to_grid([src2, src], grid, "bilinear")
    # columns 0..399 (176..180) come from the first file's positive side, columns 400..799 (180..184) from -180..-176
    assert np.isfinite(out).all()                       # nothing missing, in particular around 180
    assert np.allclose(out[:, :400], arr[:, :400], atol=1e-3)   # 176..180 from the file in 0-360
    assert np.allclose(out[:, 400:], arr[:, :400], atol=1e-3)   # 180..184 from the file at -180..-176


def test_first_source_wins_and_later_fills_gaps(tmp_path):
    a = np.full((100, 100), np.nan, dtype=np.float32)
    a[:, :50] = 1.0
    b = np.full((100, 100), 2.0, dtype=np.float32)
    s1 = _tif(tmp_path / "a.tif", a, 0.0, 1.0, 0.01, nodata=np.nan)
    s2 = _tif(tmp_path / "b.tif", b, 0.0, 1.0, 0.01, nodata=np.nan)
    grid = G.Grid(0.0, 1.0, 0.01, 100, 100)
    out = G.read_to_grid([s1, s2], grid, "average")
    assert np.all(out[:, :50] == 1.0) and np.all(out[:, 50:] == 2.0)


def test_class_fractions_aligned_and_misaligned_agree_with_brute_force(tmp_path):
    rng = np.random.default_rng(1)
    codes = np.array(LC.CLASS_CODES + (0,), dtype=np.uint8)
    # aligned tile: 10 m-like, 120 px per 0.01 degree cell, 3 x 4 cells
    k = 120
    a = rng.choice(codes, size=(3 * k, 4 * k)).astype(np.uint8)
    t1 = _tif(tmp_path / "a.tif", a, 20.0, 0.03, 0.01 / k, dtype="uint8")
    grid = G.Grid(20.0, 0.03, 0.01, 3, 4)
    frac, vs = LC.class_fractions([(t1, 0.0)], grid)
    block = a.reshape(3, k, 4, k)
    for ci, code in enumerate(LC.CLASS_CODES):
        brute = (block == code).sum(axis=(1, 3)) / (block != 0).sum(axis=(1, 3))
        assert np.allclose(frac[ci], brute, atol=1e-5)
    assert np.allclose(np.nansum(frac, axis=0), 1.0, atol=1e-5)
    assert np.allclose(vs, (block != 0).mean(axis=(1, 3)), atol=1e-5)

    # misaligned tile: ~100 m pixels (0.0009 degrees, does not divide 0.01); shares must stay within [0,1]
    # and sum to 1, and a uniform tile must give a uniform share
    u = np.full((340, 340), 40, dtype=np.uint8)
    t2 = _tif(tmp_path / "u.tif", u, 30.0, 0.306, 0.0009, dtype="uint8")
    grid2 = G.Grid(30.0, 0.31, 0.01, 31, 31)
    f2, v2 = LC.class_fractions([(t2, 0.0)], grid2)
    cropland = LC.CLASS_CODES.index(40)
    inner = (slice(1, 29), slice(1, 29))
    assert np.allclose(f2[cropland][inner], 1.0, atol=1e-4)
    assert np.allclose(v2[inner], 1.0, atol=1e-3)


def test_class_fractions_add_up_across_two_tiles(tmp_path):
    k = 120
    left = np.full((k, k), 10, dtype=np.uint8)
    right = np.full((k, k), 40, dtype=np.uint8)
    # one cell split in half between two tiles of different resolution would be ambiguous: use aligned split
    t1 = _tif(tmp_path / "l.tif", left, 5.0, 0.01, 0.01 / k, dtype="uint8")
    t2 = _tif(tmp_path / "r.tif", right, 5.01, 0.01, 0.01 / k, dtype="uint8")
    grid = G.Grid(5.0, 0.01, 0.01, 1, 2)
    frac, vs = LC.class_fractions([(t1, 0.0), (t2, 0.0)], grid)
    assert frac[LC.CLASS_CODES.index(10), 0, 0] == pytest.approx(1.0)
    assert frac[LC.CLASS_CODES.index(40), 0, 1] == pytest.approx(1.0)
    assert vs.min() == pytest.approx(1.0)


def test_slope_of_an_inclined_plane_in_geographic_coordinates():
    res = 1.0 / 3600.0
    lat0 = 34.0
    h, w = 50, 50
    tf = from_origin(73.0, lat0 + h * res, res, res)
    R = 6371008.8
    dy = R * np.radians(res)
    rows = np.arange(h)[:, None]
    dem = (rows * dy * np.tan(np.radians(10.0))).astype(np.float64) * np.ones((1, w))   # rises 10 deg to the south
    s = terrain.slope_degrees(dem.astype(np.float32), tf)
    assert np.isnan(s[0]).all() and np.isnan(s[:, 0]).all()
    assert np.nanmean(s) == pytest.approx(10.0, abs=0.01)


def test_scope_masks_and_reported_areas(settings):
    g, geom = G.build_grid(box(170.0, 60.0, 190.0, 80.0), 0.5, "-180..180")
    # a grid with 0-360 coordinates directly
    grid = G.Grid(170.0, 80.0, 0.5, 40, 40, "0..360")
    inside = np.ones(grid.shape, dtype=bool)
    area = G.area_raster_km2(grid)
    flags = M.build_mask_flags(settings, "RUS", grid)
    lat = grid.lat_centers()[:, None]
    lon = grid.lon_centers()[None, :]
    assert (((flags & M.BIT_RUS_SOLAR_65N) != 0) == (lat > settings.masks.rus_solar_north_deg) & np.ones_like(lon, bool)).all()
    assert (((flags & M.BIT_RUS_ARCTIC_78N) != 0) == (lat > 78.0) & np.ones_like(lon, bool)).all()
    assert (((flags & M.BIT_RUS_EAST_180E) != 0) == (lon > 180.0) & np.ones_like(lat, bool)).all()
    rows = {(r["decision"], r["technology"]): r for r in M.mask_report("RUS", flags, inside, area)}
    assert rows[("D-20", "all")]["area_km2"] > 0
    union = rows[("union", "wind_onshore")]
    assert union["area_km2"] >= rows[("D-20", "all")]["area_km2"] - 1e-6
    assert union["share_of_national_area"] <= 1.0
    # wind is not removed by the D-08 solar mask, solar is
    dom_w = M.eligible_domain(inside, flags, "wind_onshore")
    dom_s = M.eligible_domain(inside, flags, "solar_pv")
    assert dom_w.sum() > dom_s.sum()
    # India flag only for IND
    gi = G.Grid(76.0, 36.0, 0.5, 20, 10)
    fi = M.build_mask_flags(settings, "IND", gi)
    assert ((fi & M.BIT_IND_WIND_NORTH) != 0).any() and not (M.build_mask_flags(settings, "BRA", gi) != 0).any()


def test_misaligned_tiles_split_inside_a_cell_add_up(tmp_path):
    """A 0.01 degree cell cut in two by a tile boundary at lon 5.004: the left tile (class 10) covers 40% of
    the cell, the right tile (class 40) 60%. Pixels (0.0009 degrees) do not divide the cell."""
    n = 60
    left = np.full((n, n), 10, dtype=np.uint8)
    right = np.full((n, n), 40, dtype=np.uint8)
    t1 = _tif(tmp_path / "l.tif", left, 4.950, 0.05, 0.0009, dtype="uint8")        # 4.950 .. 5.004
    t2 = _tif(tmp_path / "r.tif", right, 5.004, 0.05, 0.0009, dtype="uint8")       # 5.004 .. 5.058
    grid = G.Grid(4.95, 0.05, 0.01, 5, 11)
    frac, vs = LC.class_fractions([(t1, 0.0), (t2, 0.0)], grid)
    col = int(round((5.0 - 4.95) / 0.01))  # cell 5.00-5.01
    row = 2
    assert frac[LC.CLASS_CODES.index(10), row, col] == pytest.approx(0.4, abs=0.02)
    assert frac[LC.CLASS_CODES.index(40), row, col] == pytest.approx(0.6, abs=0.02)
    assert vs[row, col] == pytest.approx(1.0, abs=0.02)


@pytest.mark.parametrize("method", ["bilinear", "average"])
def test_isolated_nan_pixels_do_not_poison_neighbor_cells(tmp_path, method):
    """The local DEMs declare nodata -9999 but hold NaN holes; a NaN must not remove the cells around it."""
    a = np.full((400, 400), 100.0, dtype=np.float32)
    a[::7, ::5] = np.nan                       # scattered holes
    a[10:20, 10:20] = -9999.0                  # declared nodata block
    src = _tif(tmp_path / "d.tif", a, 0.0, 4.0, 0.01 / 4, nodata=-9999.0)
    grid = G.Grid(0.0, 4.0, 0.01, 100, 100)
    out = G.read_to_grid([src], grid, method)
    assert np.isfinite(out).sum() >= 100 * 100 - 4        # at most the 2 x 2 cells fully inside the nodata block
    assert np.allclose(out[np.isfinite(out)], 100.0, atol=1e-3)


def test_slope_from_dem_file_matches_a_known_plane(tmp_path):
    """The fallback slope written from a DEM file equals the analytic slope of an inclined plane."""
    from gfb.harmonize import run as H

    res = 0.005
    R = 6371008.8
    dy = R * np.radians(res)
    rows = np.arange(120)[:, None]
    dem = (rows * dy * np.tan(np.radians(7.0)) * np.ones((1, 120))).astype(np.float32)
    dem[5:8, 5:8] = -9999.0
    src = _tif(tmp_path / "dem.tif", dem, 70.0, 20.0, res, nodata=-9999.0)
    out = H.slope_from_dem_file(src, tmp_path / "s.tif", lambda m: None, step=40)
    with rasterio.open(out) as ds:
        s = ds.read(1)
    clean = s[15:-2, 5:-2]
    assert np.nanmean(clean) == pytest.approx(7.0, abs=0.05)
    assert np.isnan(s[0]).all() and np.isnan(s[6, 6])        # border and the nodata hole stay NaN


def test_one_pixel_gaps_are_filled_but_wide_gaps_are_not():
    z = np.tile(np.arange(10, dtype=np.float32)[:, None], (1, 10))
    z[4, :] = np.nan                       # a seam row: one pixel wide
    z[7:9, 2:5] = np.nan                   # a wider hole
    f = terrain.fill_one_pixel_gaps(z)
    assert np.allclose(f[4, 1:-1], 4.0)    # mean of rows 3 and 5
    assert np.isnan(f[7:9, 2:5]).all()
