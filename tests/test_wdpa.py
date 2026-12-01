"""Reader of the protected-area zips (D-66): synthetic nested zips only."""

import csv
import hashlib
import io
import json
import zipfile

import geopandas as gpd
import numpy as np
import pytest
import rasterio
import shapely
from conftest import REPO
from pyproj import Geod
from shapely.geometry import MultiPoint, Polygon, box

from gfb.core.config import load_parameters
from gfb.criteria import run as RUN
from gfb.criteria import vectors
from gfb.io import wdpa as W
from gfb.io.layers import LayerError

RELEASE, TAG = "2026-12", "Dec2026"
GEOD = Geod(ellps="WGS84")
MAB = "UNESCO-MAB Biosphere Reserve"


@pytest.fixture
def cfg():
    return W.load_config()


@pytest.fixture
def root(tmp_path):
    d = tmp_path / "data"
    d.mkdir(exist_ok=True)
    return d


def square(i, side=0.1):
    return box(20 + i, -30, 20 + i + side, -30 + side)


def polygon(i, status="Designated", site_type="PA", desig="National Park", geometry=None, iucn="II"):
    return {"SITE_ID": i, "STATUS": status, "SITE_TYPE": site_type, "DESIG_ENG": desig, "REP_AREA": 1.0,
            "IUCN_CAT": iucn, "geometry": square(i) if geometry is None else geometry}


def point(i, area, status="Designated", site_type="PA", desig="National Park", geometry=None):
    return {"SITE_ID": i, "STATUS": status, "SITE_TYPE": site_type, "DESIG_ENG": desig, "REP_AREA": area,
            "IUCN_CAT": "VI", "geometry": MultiPoint([(20 + i, -29.5)]) if geometry is None else geometry}


def write_layer(folder, base, features, iso, points, without):
    n = len(features)
    columns = {k: [f[k] for f in features] for k in ("SITE_ID", "STATUS", "SITE_TYPE", "DESIG_ENG", "REP_AREA", "IUCN_CAT")}
    columns.update({"NAME": [f"Site {f['SITE_ID']}" for f in features], "DESIG": ["x"] * n, "GOV_TYPE": ["x"] * n,
                    "GIS_M_AREA": [0.0] * n, "GIS_AREA": [1.0] * n, "PRNT_ISO3": [iso] * n, "REALM": ["Terrestrial"] * n})
    if points:
        del columns["GIS_M_AREA"], columns["GIS_AREA"]
    if without:
        columns.pop(without, None)
    gpd.GeoDataFrame(columns, geometry=[f["geometry"] for f in features], crs="EPSG:4326").to_file(folder / f"{base}.shp")


def write_zip(root, iso, polygons, points=(), without=None):
    """A nested zip of release 2026-12 in the promoted layout: three inner zips, points in the first one."""
    assert len(polygons) >= 3
    folder = root / "raw_new" / f"wdpa_{RELEASE}" / "zip"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"wdpa_{iso}_{RELEASE}.zip"
    with zipfile.ZipFile(path, "w") as outer:
        for part in range(3):
            layers = {"polygons": polygons[part::3], "points": list(points) if part == 0 else []}
            buffer = io.BytesIO()
            with zipfile.ZipFile(buffer, "w") as inner:
                for layer, features in layers.items():
                    if not features:
                        continue
                    work = root.parent / f"work_{iso}_{part}_{layer}_{len(list(root.parent.glob('work_*')))}"
                    work.mkdir()
                    base = f"WDPA_WDOECM_{TAG}_Public_{iso}_shp-{layer}"
                    write_layer(work, base, features, iso, layer == "points", without)
                    for f in work.iterdir():
                        inner.write(f, f.name)
            outer.writestr(f"WDPA_WDOECM_{TAG}_Public_{iso}_shp_{part}.zip", buffer.getvalue())
    return path


def write_marks(root, entries, **override):
    """``entries`` = {iso: zip path}; ``override`` replaces columns of every row."""
    mf = root / "manifests" / f"wdpa_release_marks_{RELEASE}.csv"
    mf.parent.mkdir(parents=True, exist_ok=True)
    rows = [{"iso": iso, "release": RELEASE, "zip_path": p.relative_to(root).as_posix(),
             "zip_sha256": hashlib.sha256(p.read_bytes()).hexdigest(), "zip_bytes": p.stat().st_size, **override}
            for iso, p in entries.items()]
    with open(mf, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, ["iso", "release", "zip_path", "zip_sha256", "zip_bytes"])
        writer.writeheader()
        writer.writerows(rows)
    return mf


def country(root, iso, polygons, points=()):
    path = write_zip(root, iso, polygons, points)
    write_marks(root, {iso: path})
    return path


def read(cfg, root, iso="BRA", **kw):
    got = []
    report = W.read_sites(cfg, W.release_source(cfg, root, iso), lambda i, g, cat: got.append((i, g, cat)), **kw)
    return got, report


def ids(got):
    return sorted(i for i, _, _ in got)


def geodesic_km2(g):
    return sum(abs(GEOD.geometry_area_perimeter(p)[0]) for p in shapely.get_parts(g)) / 1e6


BRA_POLYGONS = [polygon(1), polygon(2, status="Established"),
                polygon(3, status="Inscribed", desig="World Heritage Site (natural or mixed)"),
                polygon(4, status="Proposed"), polygon(5, status="Not Reported"), polygon(6, site_type="OECM"),
                polygon(7, desig=MAB)]
BRA_POINTS = [point(11, 50.0), point(12, 0.0), point(13, 200.0, desig=MAB), point(14, 30.0, site_type="OECM"),
              point(15, 20.0, status="Proposed")]


@pytest.fixture
def bra(root):
    return country(root, "BRA", BRA_POLYGONS, BRA_POINTS)


# ---- base rules and report ---------------------------------------------------------------


def test_base_reads_every_part_and_applies_the_rules(cfg, root, bra):
    got, report = read(cfg, root)
    assert ids(got) == [1, 2, 3, 11]
    assert report["variant"] == "base" and report["release"] == RELEASE
    assert report["zip"]["sha256"] == hashlib.sha256(bra.read_bytes()).hexdigest()
    assert report["zip"]["path"] == f"raw_new/wdpa_{RELEASE}/zip/wdpa_BRA_{RELEASE}.zip"
    assert report["features_read"] == {"polygons": 7, "points": 5} and report["sites_read"] == 12
    assert report["points"] == {"read": 5, "with_area": 4, "without_area": 1}
    assert report["excluded"] == {
        "proposed": {"polygons": 1, "points": 1, "sites": 2},
        "not_reported": {"polygons": 1, "points": 0, "sites": 1},
        "oecm": {"polygons": 1, "points": 1, "sites": 2},
        "mab": {"polygons": 1, "points": 1, "sites": 2},
        "point_without_area": {"polygons": 0, "points": 1, "sites": 1},
    }
    assert report["mab_non_oecm"] == {"polygons": 1, "points": 1, "polygon_sites": 1}
    assert report["included"] == {"polygons": 3, "points": 1, "sites": 4}


def test_point_with_area_becomes_a_geodesic_circle_of_that_area(cfg, root, bra):
    got, _ = read(cfg, root)
    [circle] = [g for i, g, _ in got if i == 11]
    assert circle.geom_type == "Polygon" and geodesic_km2(circle) == pytest.approx(50.0, rel=1e-6)
    assert circle.centroid.x == pytest.approx(31.0, abs=1e-3) and circle.centroid.y == pytest.approx(-29.5, abs=1e-3)
    assert {c for _, _, c in got} == {"II", "VI"}


def test_no_area_ceiling(cfg, root):
    country(root, "BRA", [polygon(1), polygon(2), polygon(3)], [point(11, 385049.0)])
    got, _ = read(cfg, root)
    [circle] = [g for i, g, _ in got if i == 11]
    assert geodesic_km2(circle) == pytest.approx(385049.0, rel=1e-6)


@pytest.mark.parametrize("variant, expected", [
    ("with_proposed", [1, 2, 3, 4, 11, 15]),
    ("with_oecm", [1, 2, 3, 6, 11, 14]),
    ("bra_without_point_circles", [1, 2, 3]),
    ("with_mab_point_circles", [1, 2, 3, 11, 13]),
])
def test_variants(cfg, root, bra, variant, expected):
    got, report = read(cfg, root, variant=variant)
    assert ids(got) == expected and report["variant"] == variant


IND_POLYGONS = [polygon(1, desig="Reserve Forest"), polygon(2, desig="Eco-Sensitive Zones"),
                polygon(3, status="Proposed", desig="Eco Sensitive Area"), polygon(4, desig="Protected"),
                polygon(5, site_type="OECM", desig=MAB)]
IND_POINTS = [point(16, 10.0, site_type="OECM", desig="Wetland of International Importance (Ramsar Site)")]


@pytest.mark.parametrize("variant, expected", [
    ("base", [1, 4]),
    ("ind_with_eco_sensitive", [1, 2, 4]),
    ("ind_without_forest_law", [4]),
    ("with_oecm", [1, 4, 5, 16]),
])
def test_india(cfg, root, variant, expected):
    country(root, "IND", IND_POLYGONS, IND_POINTS)
    got, report = read(cfg, root, "IND", variant=variant)
    assert ids(got) == expected
    if variant == "base":
        assert report["excluded"]["eco_sensitive"] == {"polygons": 1, "points": 0, "sites": 1}
        assert report["mab_non_oecm"] == {"polygons": 0, "points": 0, "polygon_sites": 0}


def test_eco_sensitive_rule_applies_to_india_only(cfg, root):
    country(root, "BRA", [polygon(1, desig="Eco-Sensitive Zones"), polygon(2), polygon(3)])
    got, _ = read(cfg, root)
    assert ids(got) == [1, 2, 3]


@pytest.mark.parametrize("iso, variant, message", [
    ("BRA", "ind_with_eco_sensitive", "IND only"),
    ("BRA", "ind_without_forest_law", "IND only"),
    ("IND", "bra_without_point_circles", "BRA only"),
    ("BRA", "polygons_only", "unknown variant"),
])
def test_variant_that_does_not_apply_is_an_error(cfg, root, iso, variant, message):
    country(root, iso, [polygon(1), polygon(2), polygon(3)])
    with pytest.raises(W.WdpaError, match=message):
        read(cfg, root, iso, variant=variant)


def test_configured_variants_are_those_of_d66(cfg):
    assert set(W.VARIANTS) == {"base", "with_proposed", "ind_with_eco_sensitive", "with_oecm",
                               "bra_without_point_circles", "with_mab_point_circles", "ind_without_forest_law"}
    assert len(cfg["india"]["forest_law"]) == len(set(cfg["india"]["forest_law"])) == 17


# ---- antimeridian and pole ---------------------------------------------------------------


@pytest.mark.parametrize("lon", [179.99, -179.99])
def test_circle_across_the_antimeridian_is_split(lon):
    g = W.geodesic_circle(lon, 65.0, 1000.0, 360)
    xy = shapely.get_coordinates(g)
    assert g.geom_type == "MultiPolygon" and g.is_valid and len(g.geoms) == 2
    assert xy[:, 0].min() >= -180.0 and xy[:, 0].max() <= 180.0
    assert geodesic_km2(g) == pytest.approx(1000.0, rel=1e-3)
    [shifted] = vectors.to_grid_longitudes([g], "0..360")
    x0, _, x1, _ = shifted.bounds
    assert 178.0 < x0 < 180.0 < x1 < 182.0


def test_point_next_to_the_antimeridian_is_read(cfg, root):
    squares = [polygon(i) for i in (1, 2, 3)]
    country(root, "RUS", squares, [point(11, 500.0, geometry=MultiPoint([(180.0, 66.0)]))])
    got, _ = read(cfg, root, "RUS")
    [g] = [g for i, g, _ in got if i == 11]
    assert g.geom_type == "MultiPolygon" and geodesic_km2(g) == pytest.approx(500.0, rel=1e-3)


def test_circle_over_a_pole_is_an_error():
    with pytest.raises(W.WdpaError, match="pole"):
        W.geodesic_circle(10.0, 89.99, 1000.0, 360)


# ---- pinned source -----------------------------------------------------------------------


def test_missing_manifest_country_and_file_are_errors(cfg, root):
    with pytest.raises(W.WdpaError, match="release marks not found"):
        W.release_source(cfg, root, "BRA")
    path = country(root, "BRA", [polygon(1), polygon(2), polygon(3)])
    with pytest.raises(W.WdpaError, match="no row for CHN"):
        W.release_source(cfg, root, "CHN")
    path.unlink()
    with pytest.raises(W.WdpaError, match="zip not found"):
        W.release_source(cfg, root, "BRA")
    assert issubclass(W.WdpaError, LayerError)


def test_wrong_hash_is_an_error(cfg, root):
    path = country(root, "BRA", [polygon(1), polygon(2), polygon(3)])
    blob = bytearray(path.read_bytes())
    blob[-1] ^= 1
    path.write_bytes(bytes(blob))
    with pytest.raises(W.WdpaError, match="sha256 differs"):
        W.release_source(cfg, root, "BRA")
    write_marks(root, {"BRA": path}, zip_bytes=1)
    with pytest.raises(W.WdpaError, match="size differs"):
        W.release_source(cfg, root, "BRA")


@pytest.mark.parametrize("override, message", [
    ({"release": "2026-11"}, "release"),
    ({"zip_path": "raw_new/wdpa_2026-11/zip/wdpa_BRA_2026-11.zip"}, "layout"),
    ({"zip_path": f"raw_new/wdpa_{RELEASE}/../../x.zip"}, "layout"),
])
def test_other_release_or_layout_is_an_error(cfg, root, override, message):
    path = write_zip(root, "BRA", [polygon(1), polygon(2), polygon(3)])
    write_marks(root, {"BRA": path}, **override)
    with pytest.raises(W.WdpaError, match=message):
        W.release_source(cfg, root, "BRA")


def test_repeated_country_row_is_an_error(cfg, root):
    path = country(root, "BRA", [polygon(1), polygon(2), polygon(3)])
    mf = write_marks(root, {"BRA": path})
    lines = mf.read_text(encoding="utf-8").splitlines()
    mf.write_text("\n".join([*lines, lines[-1]]) + "\n", encoding="utf-8")
    with pytest.raises(W.WdpaError, match="2 rows for BRA"):
        W.release_source(cfg, root, "BRA")


# ---- one release for the five countries (D-63, step S9) ----------------------------------

FIVE = ("BRA", "CHN", "IND", "RUS", "ZAF")


def five_marks(root, labels=None, drop=(), extra=()):
    """Release marks for the five countries. One small zip serves every row: the check reads the marks and the
    file hash, not the content. ``labels`` replaces the internal release label of some countries."""
    path = write_zip(root, "BRA", [polygon(1), polygon(2), polygon(3)])
    isos = [i for i in (*FIVE, *extra) if i not in drop]
    mf = write_marks(root, {iso: path for iso in isos})
    with open(mf, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    for row in rows:
        row["zip_internal_release"] = (labels or {}).get(row["iso"], TAG)
    with open(mf, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, [*rows[0]])
        writer.writeheader()
        writer.writerows(rows)
    return mf


def test_configuration_names_the_five_countries_and_the_internal_label(cfg):
    assert tuple(cfg["countries"]) == FIVE
    assert cfg["internal_release"] == TAG and cfg["release"] == RELEASE


def test_single_release_passes_when_the_five_agree(cfg, root):
    five_marks(root)
    sources = W.check_single_release(cfg, root)
    assert [s.iso3 for s in sources] == list(FIVE)
    assert {s.release for s in sources} == {RELEASE}


def test_single_release_needs_every_country(cfg, root):
    five_marks(root, drop=("IND",))
    with pytest.raises(W.WdpaError, match="no row for IND"):
        W.check_single_release(cfg, root)


def test_single_release_rejects_a_country_outside_the_five(cfg, root):
    five_marks(root, extra=("USA",))
    with pytest.raises(W.WdpaError, match="USA"):
        W.check_single_release(cfg, root)


def test_single_release_rejects_a_different_internal_label(cfg, root):
    five_marks(root, labels={"RUS": "Nov2026"})
    with pytest.raises(W.WdpaError, match=r"RUS.*Nov2026"):
        W.check_single_release(cfg, root)


def test_single_release_rejects_marks_without_the_internal_label(cfg, root):
    mf = five_marks(root)
    text = mf.read_text(encoding="utf-8").splitlines()
    keep = [i for i, c in enumerate(text[0].split(",")) if c != "zip_internal_release"]
    mf.write_text("\n".join(",".join(line.split(",")[i] for i in keep) for line in text) + "\n", encoding="utf-8")
    with pytest.raises(W.WdpaError, match="zip_internal_release"):
        W.check_single_release(cfg, root)


def test_single_release_still_checks_the_file_hash(cfg, root):
    five_marks(root)
    zip_path = root / "raw_new" / f"wdpa_{RELEASE}" / "zip" / f"wdpa_BRA_{RELEASE}.zip"
    blob = bytearray(zip_path.read_bytes())
    blob[-1] ^= 1
    zip_path.write_bytes(bytes(blob))
    with pytest.raises(W.WdpaError, match="sha256 differs"):
        W.check_single_release(cfg, root)


# ---- ensure --check-layout: the promoted layout against the release marks (D-66 (f)) ------


def _tree(root):
    return sorted((p.relative_to(root).as_posix(), p.stat().st_size) for p in root.rglob("*") if p.is_file())


def _no_network(monkeypatch):
    from gfb.acquisition import acquire as aq

    def refuse(*args, **kwargs):
        raise AssertionError("the layout check must not read a token or use the network")

    monkeypatch.setattr(aq, "read_token", refuse)
    monkeypatch.setattr(aq, "open_no_redirect", refuse)
    monkeypatch.setattr(aq, "download_version", refuse)
    return aq


def test_check_layout_passes_and_changes_nothing(root, capsys, monkeypatch):
    aq = _no_network(monkeypatch)
    five_marks(root)
    before = _tree(root)
    assert aq.main(["ensure", "--check-layout", "--data-root", str(root)]) == 0
    assert _tree(root) == before
    out = capsys.readouterr().out
    assert all(iso in out for iso in FIVE)


def test_check_layout_fails_on_a_changed_zip(root, capsys, monkeypatch):
    aq = _no_network(monkeypatch)
    five_marks(root)
    zip_path = root / "raw_new" / f"wdpa_{RELEASE}" / "zip" / f"wdpa_BRA_{RELEASE}.zip"
    blob = bytearray(zip_path.read_bytes())
    blob[-1] ^= 1
    zip_path.write_bytes(bytes(blob))
    assert aq.main(["ensure", "--check-layout", "--data-root", str(root)]) == 2
    assert "sha256 differs" in capsys.readouterr().err


def test_check_layout_fails_on_a_missing_country(root, capsys, monkeypatch):
    aq = _no_network(monkeypatch)
    five_marks(root, drop=("IND",))
    assert aq.main(["ensure", "--check-layout", "--data-root", str(root)]) == 2
    assert "no row for IND" in capsys.readouterr().err


@pytest.mark.parametrize("other", ["--freeze", "--offline"])
def test_check_layout_does_not_combine_with_the_update_flags(root, capsys, monkeypatch, other):
    aq = _no_network(monkeypatch)
    five_marks(root)
    assert aq.main(["ensure", "--check-layout", other, "--data-root", str(root)]) == 2
    assert "--check-layout" in capsys.readouterr().err


# ---- no silent fallback ------------------------------------------------------------------


@pytest.mark.parametrize("bad, message", [
    (polygon(9, status="Adopted"), "status"),
    (polygon(9, site_type="Other"), "site type"),
    (polygon(9, desig="MAB Reserve"), "unlisted designation"),
])
def test_unknown_values_are_errors(cfg, root, bad, message):
    country(root, "BRA", [polygon(1), polygon(2), bad])
    with pytest.raises(W.WdpaError, match=message):
        read(cfg, root)


def test_unlisted_eco_sensitive_spelling_is_an_error(cfg, root):
    country(root, "IND", [polygon(1), polygon(2), polygon(3, desig="ECO SENSITIVE ZONE (draft)")])
    with pytest.raises(W.WdpaError, match="unlisted designation"):
        read(cfg, root, "IND")


def test_point_feature_with_two_points_is_an_error(cfg, root):
    squares = [polygon(i) for i in (1, 2, 3)]
    country(root, "BRA", squares, [point(11, 5.0, geometry=MultiPoint([(31, -29.5), (32, -29.5)]))])
    with pytest.raises(W.WdpaError, match="one point"):
        read(cfg, root)


@pytest.mark.parametrize("column", ["DESIG_ENG", "REP_AREA"])
def test_absent_rule_column_is_an_error(cfg, root, column):
    path = write_zip(root, "BRA", [polygon(1), polygon(2), polygon(3)], without=column)
    write_marks(root, {"BRA": path})
    with pytest.raises(W.WdpaError, match=column):
        read(cfg, root)


def test_invalid_polygon_is_repaired(settings):
    bow = Polygon([(21, -30), (22, -29), (22, -30), (21, -29)])
    country(settings.paths.data_root, "BRA", [polygon(1, geometry=bow), polygon(2), polygon(3)])
    items, counts = vectors.load_wdpa_items(settings, "BRA", "-180..180")
    assert all(g.is_valid and g.area > 0 for g, _ in items) and counts == {"hard": 3}


# ---- boundary: reported, never filtered --------------------------------------------------


def test_sites_outside_the_boundary_are_reported_and_kept(cfg, root, bra):
    got, report = read(cfg, root, boundary=[box(20.5, -31, 23.5, -29)])
    assert ids(got) == [1, 2, 3, 11]
    assert report["outside_boundary"]["site_ids"] == [4, 5, 6, 7, 11, 12, 13, 14, 15]
    assert report["outside_boundary"]["included_site_ids"] == [11]
    assert read(cfg, root)[1]["outside_boundary"] is None


def test_temporary_files_are_removed(cfg, root, bra, tmp_path):
    work = tmp_path / "work"
    read(cfg, root, work_dir=work, batch_features=2)
    assert work.is_dir() and not list(work.iterdir())


# ---- vectors and the cache of the criteria stage -----------------------------------------


def make_settings(settings, iso="BRA", name="Brazil"):
    root = settings.paths.data_root
    qc = settings.data_dir("outputs") / "qc"
    qc.mkdir(parents=True)
    grid = {"west": 20.0, "north": -29.0, "res": 0.1, "height": 15, "width": 80, "lon_convention": "-180..180"}
    (qc / f"harmonization_{iso}.json").write_text(json.dumps({"grid": grid}), encoding="utf-8")
    (settings.data_dir("interim") / iso).mkdir(parents=True)
    d = settings.paths.raw_root / "countries_borders" / name
    d.mkdir(parents=True)
    gpd.GeoDataFrame({"COUNTRY": [name]}, geometry=[box(19, -32, 40, -28)], crs="EPSG:4326").to_file(d / f"gadm41_{iso}_0.shp")
    return root


def test_india_uses_the_same_reader(settings):
    root = settings.paths.data_root
    country(root, "IND", IND_POLYGONS, IND_POINTS)
    items, counts = vectors.load_wdpa_items(settings, "IND", "-180..180")
    assert len(items) == 2 and counts == {"hard": 2}


@pytest.fixture
def stage(settings):
    root = make_settings(settings)
    path = country(root, "BRA", [polygon(1), polygon(2), polygon(3)], [point(11, 50.0)])
    params, _ = load_parameters(REPO / "config" / "parameters.yaml")
    return settings, params, root, path


def prot_sum(ctx):
    with rasterio.open(ctx.path("wdpa_fractions.tif")) as ds:
        return float(np.nansum(ds.read()))


def forbid_reading(monkeypatch):
    def fail(*a, **k):
        raise AssertionError("the layer was read again")

    monkeypatch.setattr(vectors, "load_wdpa_items", fail)


def test_cache_records_the_inputs_and_is_reused(stage, monkeypatch):
    settings, params, _, path = stage
    ctx = RUN.Ctx(settings, "BRA")
    counts = RUN.stage_protected(ctx, params, False)
    assert counts == {"hard": 3, "iucn_vi": 1}
    record = json.loads(ctx.path("wdpa_fractions.inputs.json").read_text(encoding="utf-8"))
    assert record["zip_sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
    assert record["release"] == RELEASE and record["variant"] == "base"
    read_report = json.loads(ctx.path("wdpa_read.json").read_text(encoding="utf-8"))
    assert read_report["outside_boundary"]["site_ids"] == []
    forbid_reading(monkeypatch)
    assert RUN.stage_protected(ctx, params, False) == counts


def test_cache_is_recomputed_when_the_zip_changes(stage):
    settings, params, root, _ = stage
    ctx = RUN.Ctx(settings, "BRA")
    RUN.stage_protected(ctx, params, False)
    before = prot_sum(ctx)
    country(root, "BRA", [polygon(1), polygon(2), polygon(3), polygon(4)], [point(11, 50.0)])
    assert RUN.stage_protected(ctx, params, False)["hard"] == 4
    assert prot_sum(ctx) > before


def test_cache_is_recomputed_when_the_rules_change_or_the_record_is_absent(stage, monkeypatch):
    settings, params, _, _ = stage
    ctx = RUN.Ctx(settings, "BRA")
    RUN.stage_protected(ctx, params, False)
    changed = W.load_config()
    changed["circle"]["vertices"]["central"] = 12
    monkeypatch.setattr(W, "load_config", lambda *a: changed)
    RUN.stage_protected(ctx, params, False)
    assert json.loads(ctx.path("wdpa_fractions.inputs.json").read_text(encoding="utf-8"))["rules"] == changed
    ctx.path("wdpa_fractions.inputs.json").unlink()         # a raster of the old loader has no record
    ctx.path("wdpa_fractions.tif").write_bytes(b"stale")
    RUN.stage_protected(ctx, params, False)
    assert prot_sum(ctx) > 0


def test_wrong_hash_is_an_error_even_with_a_valid_cache(stage):
    settings, params, _, path = stage
    ctx = RUN.Ctx(settings, "BRA")
    RUN.stage_protected(ctx, params, False)
    path.write_bytes(path.read_bytes() + b"x")
    with pytest.raises(W.WdpaError, match="differs"):
        RUN.stage_protected(ctx, params, False)


def test_restrictive_buffer_has_its_own_record(stage, monkeypatch):
    settings, params, root, _ = stage
    ctx = RUN.Ctx(settings, "BRA", "restrictive")
    RUN.stage_protected(ctx, params, False)
    [buf] = sorted(ctx.dir.glob("wdpa_buffer_*km.tif"))
    record = buf.with_suffix(".inputs.json")
    first = json.loads(record.read_text(encoding="utf-8"))
    country(root, "BRA", [polygon(1), polygon(2), polygon(3), polygon(4)], [point(11, 50.0)])
    RUN.stage_protected(RUN.Ctx(settings, "BRA"), params, False)        # central: rebuilds the fractions only
    assert json.loads(record.read_text(encoding="utf-8")) == first
    RUN.stage_protected(ctx, params, False)
    assert json.loads(record.read_text(encoding="utf-8"))["zip_sha256"] != first["zip_sha256"]
    forbid_reading(monkeypatch)
    RUN.stage_protected(ctx, params, False)


# ---- G32-PREP: consumers check the inputs record; the pipeline checks the single release -------------


def test_require_rasters_passes_on_fresh_rasters_and_names_the_stale_one(stage):
    settings, params, _root, _ = stage
    ctx = RUN.Ctx(settings, "BRA", "restrictive")
    RUN.stage_protected(ctx, params, False)
    RUN.require_wdpa_rasters(ctx, params, buffer=True)
    record = ctx.path("wdpa_fractions.inputs.json")
    saved = record.read_text(encoding="utf-8")
    record.unlink()                                                    # a raster of the old loader
    with pytest.raises(W.WdpaError, match=r"wdpa_fractions\.tif.*no inputs record or one that differs"):
        RUN.require_wdpa_rasters(ctx, params, buffer=False)
    record.write_text(saved, encoding="utf-8")
    [buf] = sorted(ctx.dir.glob("wdpa_buffer_*km.tif"))
    RUN.require_wdpa_rasters(ctx, params, buffer=False)
    buf.with_suffix(".inputs.json").unlink()
    RUN.require_wdpa_rasters(ctx, params, buffer=False)               # the buffer is checked only when asked
    with pytest.raises(W.WdpaError, match=r"wdpa_buffer_.*km\.tif"):
        RUN.require_wdpa_rasters(ctx, params, buffer=True)


def test_require_rasters_rejects_a_raster_built_from_another_zip(stage):
    settings, params, root, _ = stage
    ctx = RUN.Ctx(settings, "BRA")
    RUN.stage_protected(ctx, params, False)
    country(root, "BRA", [polygon(1), polygon(2), polygon(3), polygon(4)], [point(11, 50.0)])   # new zip and new marks
    with pytest.raises(W.WdpaError, match="no inputs record or one that differs"):
        RUN.require_wdpa_rasters(ctx, params, buffer=False)


def test_potential_tables_and_joint_check_the_record_before_reading(stage):
    from gfb.economics import joint as J
    from gfb.potential import tables as T

    settings, params, _, _ = stage
    ctx = RUN.Ctx(settings, "BRA")
    RUN.stage_protected(ctx, params, False)
    ctx.path("wdpa_fractions.inputs.json").unlink()
    with pytest.raises(W.WdpaError, match="no inputs record"):
        T.build_tables(ctx, params, "solar_pv", settings)
    with pytest.raises(W.WdpaError, match="no inputs record"):
        next(J.domain_strips(ctx, params, "solar_pv", settings))
    with pytest.raises(W.WdpaError, match="no inputs record"):
        next(J.domain_strips(ctx, params, "solar_pv", settings, raw=True))


def test_release_stage_passes_for_five_and_raises_on_a_mismatch(settings):
    root = settings.paths.data_root
    five_marks(root)
    assert [s.iso3 for s in RUN.stage_release_check(settings)] == list(FIVE)
    five_marks(root, labels={"RUS": "Nov2026"})
    with pytest.raises(W.WdpaError, match="RUS"):
        RUN.stage_release_check(settings)


def test_criteria_main_checks_the_release_before_any_country(settings, monkeypatch):
    five_marks(settings.paths.data_root, labels={"CHN": "Nov2026"})
    monkeypatch.setattr(RUN, "load_settings", lambda *a, **k: settings)

    def fail(*a, **k):
        raise AssertionError("a country ran before the release check")

    monkeypatch.setattr(RUN, "run_country", fail)
    with pytest.raises(W.WdpaError, match="CHN"):
        RUN.main(["--countries", "BRA"])
