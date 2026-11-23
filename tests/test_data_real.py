"""Integration tests on the real shared inputs. Run with ``pytest -m data``.

They read ``GFB_RAW_ROOT`` (read-only) and skip when it is not available. The GEM workbook is read
from ``GFB_GEM_WORKBOOK`` when set (before Command 6 copies it into ``raw_new``).
"""

from __future__ import annotations

import os
import time
from pathlib import Path

import pytest
from shapely.ops import unary_union

from gfb.core import geodesy as g
from gfb.core.config import ConfigError, load_settings
from gfb.io import layers
from conftest import REPO

pytestmark = pytest.mark.data

ISO = ["BRA", "RUS", "IND", "CHN", "ZAF"]


@pytest.fixture(scope="module")
def real_settings():
    try:
        s = load_settings(REPO / "config" / "settings.yaml")
    except ConfigError as exc:
        pytest.skip(f"environment not configured: {exc}")
    if not s.paths.raw_root.is_dir():
        pytest.skip(f"raw root not found: {s.paths.raw_root}")
    return s


@pytest.mark.parametrize("iso", ISO)
def test_grid_area_vs_geodesic_polygon_area(real_settings, iso):
    """Command 5 criterion: grid area within 1% of the geodesic area of the GADM polygon."""
    s = real_settings
    geom = unary_union(list(layers.country_boundary(s, iso).geometry))
    ref = g.geodesic_polygon_area_km2(geom)
    t0 = time.time()
    area, n = g.geometry_grid_area_km2(geom, s.grid.resolution_deg, s.country(iso).longitude_convention)
    rel = area / ref - 1.0
    print(f"\n{iso}: grid {area:,.0f} km2 ({n:,} cells) vs geodesic {ref:,.0f} km2: {rel:+.4%} [{time.time() - t0:.0f}s]")
    assert abs(rel) <= 0.01


@pytest.mark.parametrize("iso", ISO)
def test_wdpa_union_equals_sum_of_parts_without_duplicate_site_pid(real_settings, iso):
    r = layers.load_wdpa(real_settings, iso, read_geometry=False)
    sizes = [n for _, n in r.parts]
    print(f"\n{iso}: parts {sizes} union {r.n_union} duplicates dropped {r.n_duplicates_dropped}")
    assert len(sizes) >= 2                       # source A read only the first part
    assert r.n_union == sum(sizes) and r.n_duplicates_dropped == 0
    assert r.data["SITE_PID"].is_unique          # SITE_ID repeats for multi-polygon sites (RUS)


@pytest.mark.parametrize("iso", ISO)
def test_roads_grip_sources_cover_the_country(real_settings, iso):
    r = layers.road_sources(real_settings, iso)
    print(f"\n{iso}: {[p.parent.name for p in r.paths]} bbox coverage {r.bbox_coverage:.4f}")
    assert r.bbox_coverage >= real_settings.roads.min_bbox_coverage
    assert all(p.suffix == ".shp" for p in r.paths)


def test_roads_for_a_country_outside_the_mapping_raises(real_settings):
    with pytest.raises(layers.LayerError):
        layers.road_sources(real_settings, "EGY")      # an OSM file exists for EGY; there is no fallback


def test_gem_tracker_reads_for_the_five_countries(real_settings):
    wb = os.environ.get("GFB_GEM_WORKBOOK")
    if not wb or not Path(wb).is_file():
        pytest.skip("set GFB_GEM_WORKBOOK to the Integrated Power Tracker workbook")
    inv = layers.load_gem(real_settings, workbook=wb)
    print("\n" + inv.summary.pivot(index="type", columns="iso3", values="n_rows").fillna(0).astype(int).to_string())
    assert set(inv.data["iso3"]) == set(ISO)
    assert {"coal", "oil/gas", "utility-scale solar", "wind"} <= set(inv.data["type"])


def test_rus_area_without_grip_coverage_is_arctic(real_settings):
    """OQ-10: the Russian area outside the GRIP region boxes lies north of 73.8N, apart from slivers
    (about 0.001 degrees wide, along the -180 meridian and the box edge) of at most 0.001% of the
    national area."""
    from shapely.geometry import box

    s = real_settings
    r = layers.road_sources(s, "RUS", check_coverage=False)
    national = unary_union(list(layers.country_boundary(s, "RUS").geometry))
    uncovered = national.difference(unary_union([box(*b) for b in r.region_bounds.values()]))
    total = g.equal_area_polygon_km2(national)
    south = g.equal_area_polygon_km2(uncovered.intersection(box(-180, -90, 180, 73.8)))
    north = g.equal_area_polygon_km2(uncovered.intersection(box(-180, 73.8, 180, 90)))
    print(f"\nRUS uncovered: north of 73.8N {north:,.0f} km2, south {south:,.1f} km2 ({south / total:.6%} of the country)")
    assert south / total <= 1e-5
    assert north / total >= 0.019
