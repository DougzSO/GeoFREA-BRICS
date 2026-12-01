import geopandas as gpd
import pandas as pd
import pytest
import yaml
from conftest import REPO, write_settings
from shapely.geometry import LineString, box

from gfb.core.config import load_settings
from gfb.io import layers
from gfb.io.layers import GEM_COLUMNS, LayerError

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
