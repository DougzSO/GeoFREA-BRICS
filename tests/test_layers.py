import geopandas as gpd
import pandas as pd
import pytest
import yaml
from conftest import REPO, write_settings
from shapely.geometry import LineString, box

from gfb.core.config import load_settings
from gfb.io import layers
from gfb.io.layers import GEM_COLUMNS, LayerError


def _poly_shp(path, ids, x0=0.0, site_ids=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    gdf = gpd.GeoDataFrame(
        {"SITE_ID": site_ids or list(ids), "SITE_PID": [f"{i}_1" for i in ids], "IUCN_CAT": ["II"] * len(ids)},
        geometry=[box(x0 + i, 0, x0 + i + 0.5, 0.5) for i in range(len(ids))],
        crs="EPSG:4326",
    )
    gdf.to_file(path)


def _wdpa(raw, name="Brazil", parts=((1, 2, 3), (4, 5), (6,))):
    for k, ids in enumerate(parts):
        _poly_shp(raw / "protected_areas" / name / f"shp_{k}" / f"WDPA_{name}_shp-polygons.shp", list(ids), x0=10 * k)


# ---- WDPA (D-04) -----------------------------------------------------------------------

def test_wdpa_union_equals_sum_of_parts_without_duplicates(settings):
    _wdpa(settings.paths.raw_root)
    r = layers.load_wdpa(settings, "BRA")
    assert [n for _, n in r.parts] == [3, 2, 1]
    assert r.n_union == sum(n for _, n in r.parts) == 6 and r.n_duplicates_dropped == 0
    assert r.data["SITE_PID"].is_unique and r.data.crs.to_epsg() == 4326
    assert len(layers.wdpa_part_files(settings, "BRA")) == 3     # source A would have used 1


def test_wdpa_parts_ordered_numerically_not_lexically(settings):
    _wdpa(settings.paths.raw_root, parts=tuple((i * 10 + 1,) for i in range(12)))
    files = layers.wdpa_part_files(settings, "BRA")
    assert [f.parent.name for f in files] == [f"shp_{i}" for i in range(12)]


def test_wdpa_polygon_repeated_across_parts_is_kept_once_and_reported(settings):
    _wdpa(settings.paths.raw_root, parts=((1, 2), (2, 3)))
    r = layers.load_wdpa(settings, "BRA")
    assert r.n_union == 3 and r.n_duplicates_dropped == 1


def test_wdpa_repeated_site_id_with_distinct_site_pid_is_kept(settings):
    """A multi-polygon protected area repeats SITE_ID; deduplicating by SITE_ID would lose polygons."""
    raw = settings.paths.raw_root
    _poly_shp(raw / "protected_areas" / "Brazil" / "shp_0" / "a-polygons.shp", [11, 12], site_ids=[500, 500])
    _poly_shp(raw / "protected_areas" / "Brazil" / "shp_1" / "a-polygons.shp", [13], site_ids=[500])
    r = layers.load_wdpa(settings, "BRA")
    assert r.n_union == 3 and r.n_duplicates_dropped == 0 and not r.data["SITE_ID"].is_unique


def test_wdpa_attributes_only(settings):
    _wdpa(settings.paths.raw_root)
    r = layers.load_wdpa(settings, "BRA", columns=["IUCN_CAT"], read_geometry=False)
    assert not isinstance(r.data, gpd.GeoDataFrame) and list(r.data.columns) == ["SITE_ID", "SITE_PID", "IUCN_CAT"]


def test_wdpa_missing_incomplete_and_ambiguous_raise(settings):
    with pytest.raises(LayerError, match="not found"):
        layers.wdpa_part_files(settings, "BRA")
    _wdpa(settings.paths.raw_root)
    marker = settings.paths.raw_root / "protected_areas" / "Brazil" / "x.incomplete_90_features"
    marker.write_text("", encoding="utf-8")
    with pytest.raises(LayerError, match="incomplete"):
        layers.wdpa_part_files(settings, "BRA")
    marker.unlink()
    _poly_shp(settings.paths.raw_root / "protected_areas" / "Brazil" / "extra-polygons.shp", [99])
    with pytest.raises(LayerError, match="ambiguous"):
        layers.wdpa_part_files(settings, "BRA")


def test_wdpa_source_raw_new_is_explicit(tmp_path):
    (tmp_path / "raw").mkdir()
    p = write_settings(tmp_path, layer_sources={"wdpa": "raw_new", "roads": "raw", "gem": "raw_new"})
    s = load_settings(p, env={})
    _wdpa(tmp_path / "raw")                                       # old data exists in raw ...
    with pytest.raises(LayerError):                               # ... but is not used silently
        layers.wdpa_part_files(s, "BRA")
    d = tmp_path / "data" / "raw_new" / "wdpa" / "BRA"
    _poly_shp(d / "shp_0" / "a-polygons.shp", [1, 2])
    assert len(layers.load_wdpa(s, "BRA").data) == 2


# ---- Roads (D-05) ----------------------------------------------------------------------

def _grip(raw, region, bounds):
    d = raw / "infrastructure" / "roads" / region
    d.mkdir(parents=True)
    x0, y0, x1, y1 = bounds
    gpd.GeoDataFrame(
        {"GP_RTP": [1, 1]},
        geometry=[LineString([(x0, y0), (x1, y1)]), LineString([(x0, y1), (x1, y0)])],
        crs="EPSG:4326",
    ).to_file(d / "GRIP_x.shp")


def _boundary(raw, iso, name, b):
    d = raw / "countries_borders" / name
    d.mkdir(parents=True)
    gpd.GeoDataFrame({"COUNTRY": [name]}, geometry=[box(*b)], crs="EPSG:4326").to_file(d / f"gadm41_{iso}_0.shp")


def _roads_settings(tmp_path, mapping):
    (tmp_path / "raw").mkdir(exist_ok=True)
    p = write_settings(tmp_path)
    (p.parent / "grip_regions.yaml").write_text(yaml.safe_dump({"countries": mapping}), encoding="utf-8")
    return load_settings(p, env={})


def test_roads_ok_when_region_covers_country(tmp_path):
    s = _roads_settings(tmp_path, {"ZAF": ["Region_3_Africa"]})
    _grip(s.paths.raw_root, "Region_3_Africa", (-25, -37, 58, 37))
    _boundary(s.paths.raw_root, "ZAF", "South Africa", (16, -35, 33, -22))
    r = layers.road_sources(s, "ZAF")
    assert r.bbox_coverage == pytest.approx(1.0) and r.paths[0].name == "GRIP_x.shp"


def test_roads_unmapped_country_raises_instead_of_osm_fallback(tmp_path):
    s = _roads_settings(tmp_path, {"ZAF": ["Region_3_Africa"]})
    roads = s.paths.raw_root / "infrastructure" / "roads"
    roads.mkdir(parents=True)
    (roads / "IND_roads_osm.geojson").write_text("{}", encoding="utf-8")   # OSM file present
    with pytest.raises(LayerError, match="no GRIP region mapping for IND"):
        layers.road_sources(s, "IND")


def test_roads_missing_region_folder_and_unextracted_zip_raise(tmp_path):
    s = _roads_settings(tmp_path, {"ZAF": ["Region_3_Africa"]})
    with pytest.raises(LayerError, match="folder not found"):
        layers.road_sources(s, "ZAF")
    (s.paths.raw_root / "infrastructure" / "roads" / "Region_3_Africa").mkdir(parents=True)
    with pytest.raises(LayerError, match="unextracted"):
        layers.road_sources(s, "ZAF")


def test_roads_insufficient_coverage_raises(tmp_path):
    s = _roads_settings(tmp_path, {"RUS": ["Region_4_Europe"]})
    _grip(s.paths.raw_root, "Region_4_Europe", (-25, 5, 105, 71))
    _boundary(s.paths.raw_root, "RUS", "Russia", (20, 41, 180, 70))      # extends 75 degrees east of the region
    with pytest.raises(LayerError, match="cover only"):
        layers.road_sources(s, "RUS")


def test_roads_union_of_regions_restores_coverage(tmp_path):
    s = _roads_settings(tmp_path, {"RUS": ["Region_4_Europe", "Region_5_Asia"]})
    _grip(s.paths.raw_root, "Region_4_Europe", (-25, 5, 105, 71))
    _grip(s.paths.raw_root, "Region_5_Asia", (100, 12, 195, 74))
    _boundary(s.paths.raw_root, "RUS", "Russia", (20, 41, 180, 70))
    r = layers.road_sources(s, "RUS")
    assert r.bbox_coverage >= 0.99 and len(r.paths) == 2


def test_repo_grip_mapping_covers_the_five_countries():
    m = layers.load_grip_regions(REPO / "config" / "grip_regions.yaml")
    assert set(m) == {"BRA", "RUS", "IND", "CHN", "ZAF"} and len(m["RUS"]) == 3


# ---- GEM (D-06) ------------------------------------------------------------------------

def _gem_xlsx(path, rows, drop=None):
    cols = {c: [] for c in GEM_COLUMNS}
    for r in rows:
        for c in GEM_COLUMNS:
            cols[c].append(r.get(c))
    df = pd.DataFrame(cols)
    if drop:
        df = df.drop(columns=[drop])
    with pd.ExcelWriter(path, engine="openpyxl") as xw:
        pd.DataFrame({"x": ["About"]}).to_excel(xw, sheet_name="About", index=False)
        df.to_excel(xw, sheet_name="Power facilities", index=False)


ROWS = [
    {"Type": "Coal", "Country/area": "India", "Capacity (MW)": "500", "Status": " Operating ", "Latitude": 20.1, "Longitude": 77.0, "Start year": 2010},
    {"Type": "wind", "Country/area": "India", "Capacity (MW)": 50, "Status": "operating", "Latitude": None, "Longitude": None},
    {"Type": "oil/gas", "Country/area": "Brazil", "Capacity (MW)": "n/a", "Status": "construction", "Latitude": -10, "Longitude": -50},
    {"Type": "coal", "Country/area": "Chile", "Capacity (MW)": 100, "Status": "operating", "Latitude": -30, "Longitude": -70},
]


def test_gem_reader_filters_normalizes_and_counts(tmp_path):
    f = tmp_path / "gem.xlsx"
    _gem_xlsx(f, ROWS)
    inv = layers.read_gem_tracker(f, {"IND": "India", "BRA": "Brazil"})
    d = inv.data
    assert set(d["iso3"]) == {"IND", "BRA"} and len(d) == 3          # Chile dropped
    assert d["status"].tolist()[0] == "operating" and d["type"].tolist()[0] == "coal"
    assert d["capacity_mw"].isna().sum() == 1 and inv.n_missing_capacity == 1
    assert inv.n_missing_coordinates == 1
    assert inv.summary.set_index(["iso3", "type"])["n_rows"].to_dict() == {("BRA", "oil/gas"): 1, ("IND", "coal"): 1, ("IND", "wind"): 1}


def test_gem_reader_errors(tmp_path):
    f = tmp_path / "gem.xlsx"
    _gem_xlsx(f, ROWS)
    with pytest.raises(LayerError, match="no rows for"):
        layers.read_gem_tracker(f, {"ZAF": "South Africa"})
    g2 = tmp_path / "gem2.xlsx"
    _gem_xlsx(g2, ROWS, drop="Latitude")
    with pytest.raises(LayerError, match="Latitude"):
        layers.read_gem_tracker(g2, {"IND": "India"})
    with pytest.raises(LayerError, match="not found"):
        layers.read_gem_tracker(tmp_path / "none.xlsx", {"IND": "India"})


def _registry(settings, rows):
    d = settings.data_dir("manifests")
    d.mkdir(parents=True, exist_ok=True)
    cols = ["layer", "country", "path", "bytes", "sha256", "status"]
    pd.DataFrame(rows, columns=cols).to_csv(d / "local_reuse.csv", index=False)


def _entry(f, status="reuso local (original canonico)", sha=None):
    import hashlib

    return ["gem_integrated_power_tracker", "GLOBAL", str(f), f.stat().st_size,
            sha or hashlib.sha256(f.read_bytes()).hexdigest(), status]


def test_load_gem_resolves_the_path_from_the_manifest_without_copying(settings, tmp_path):
    assert settings.layer_sources.gem == "manifest"
    with pytest.raises(LayerError, match="manifest not found"):
        layers.load_gem(settings)
    orig = tmp_path / "elsewhere" / "gem.xlsx"
    orig.parent.mkdir()
    _gem_xlsx(orig, ROWS)
    _registry(settings, [_entry(orig)])
    inv = layers.load_gem(settings, iso3=["IND"])
    assert set(inv.data["iso3"]) == {"IND"}
    assert not (settings.data_dir("raw_new") / "gem").exists()       # D-19: nothing copied


def test_manifest_resolution_skips_copies_and_rejects_a_changed_file(settings, tmp_path):
    good = tmp_path / "good.xlsx"
    _gem_xlsx(good, ROWS)
    dup = tmp_path / "dup.xlsx"
    dup.write_bytes(good.read_bytes())
    _registry(settings, [_entry(dup, "copia identica (nao usar)"), _entry(good)])
    assert layers.resolve_from_manifest(settings, "gem_integrated_power_tracker") == good
    _registry(settings, [_entry(good, sha="0" * 64)])
    with pytest.raises(LayerError, match="sha256 differs"):
        layers.resolve_from_manifest(settings, "gem_integrated_power_tracker")
    _registry(settings, [_entry(dup, "copia identica (nao usar)")])
    with pytest.raises(LayerError, match="no 'reuso local' entry"):
        layers.resolve_from_manifest(settings, "gem_integrated_power_tracker")
