"""WDPA acquisition (G15-D2): synthetic sites and zips only, no network and no real credential."""
import gzip
import io
import json
import traceback
import urllib.error
import urllib.parse
import zipfile
from typing import ClassVar

import geopandas as gpd
import pytest
import shapely
from shapely.errors import GEOSException
from shapely.geometry import GeometryCollection, LineString, Point, box, mapping

from gfb.acquisition import acquire as aq

TOKEN = "SYNTHETIC-credential-0123456789"
VAR = "PROTECTED_PLANET_API_KEY"
NOW = "2026-11-30T12:00:00Z"


@pytest.fixture(autouse=True)
def no_real_env_file(tmp_path_factory, monkeypatch):
    """No test reads the .env of the repository."""
    monkeypatch.setattr(aq, "ENV_FILE", tmp_path_factory.mktemp("noenv") / ".env")


@pytest.fixture
def cfg():
    c = aq.load_config()
    c["api"].update(per_page=2, retries=2, backoff_s=0, min_interval_s=0)
    return c


def square(i, side=0.1):
    return box(20 + i, -30, 20 + i + side, -30 + side)


def site(i, geometry="square", **extra):
    geom = square(i) if geometry == "square" else geometry
    out = {
        "site_id": i, "name": f"Site {i}", "designation": {"name": "Reserve"},
        "legal_status": {"name": "Designated"}, "iucn_category": {"name": "Not Reported"}, "site_type": "PA",
        "governance": {"governance_type": "x"}, "gis_area": "100.0", "parent_iso3": "ZAF",
        "geojson": None if geom is None else {"geometry": mapping(geom)}, "ignored": 1,
    }
    out.update(extra)
    return out


class Reply(io.BytesIO):
    headers: ClassVar[dict] = {"Warning": "299 synthetic"}


def server(sites, per=2, total=None, edit=None, seen=None):
    """A fake opener serving ``sites`` in pages; ``edit(page, body)`` alters an answer."""
    def open_fn(request, timeout):
        if seen is not None:
            seen.append(request)
        page = int(request.full_url.rsplit("page=", 1)[1])
        n = len(sites) if total is None else total
        body = {"protected_areas": sites[(page - 1) * per:page * per],
                "pagination": {"page": page, "total_count": n}}
        if edit:
            edit(page, body)
        return Reply(json.dumps(body).encode())
    return open_fn


def fetch(cfg, root, countries=("ZAF",), open_fn=None, now=NOW, token=TOKEN):
    aq.fetch(cfg, list(countries), root, root / "manifests", {VAR: token}, open_fn=open_fn,
             sleep=lambda s: None, now=lambda: now)


def written(root):
    """Every byte under the root, with the gzip files also decompressed."""
    blobs = [p.read_bytes() for p in root.rglob("*") if p.is_file()]
    return b"".join(blobs + [gzip.decompress(b) for b in blobs if b[:2] == b"\x1f\x8b"])


def rows(root, name=aq.API_MANIFEST):
    return aq.read_manifest(root / "manifests" / name)


# ---- fetch -------------------------------------------------------------------------------


def test_fetch_uses_the_bearer_header_and_writes_a_manifest_without_the_token(cfg, tmp_path, capsys):
    seen = []
    fetch(cfg, tmp_path, open_fn=server([site(1), site(2), site(3, geometry=None)], seen=seen))
    assert len(seen) == 2
    for request in seen:
        assert request.get_header("Authorization") == f"Bearer {TOKEN}"
        assert TOKEN not in request.full_url and "token" not in request.full_url
    row = rows(tmp_path)[0]
    assert (row["total_announced"], row["total_obtained"], row["without_geometry"]) == ("3", "3", "1")
    assert row["release_month"] == "2026-11" and row["release_basis"] == aq.RELEASE_INFERRED
    query = urllib.parse.parse_qs(urllib.parse.urlsplit(row["url"]).query)
    assert row["license"] == "[pending, owner to confirm]"
    assert set(query) == {"country", "with_geometry", "per_page"}   # no page number, no credential
    assert row["path"] == "raw_new/wdpa_2026-11/api/ZAF.json.gz"
    doc = json.loads(gzip.decompress((tmp_path / row["path"]).read_bytes()))
    assert "ignored" not in doc["sites"][0] and "status" not in doc["sites"][0]
    assert doc["headers"] == {"Warning": ["299 synthetic"]}
    out = capsys.readouterr()
    assert TOKEN not in out.out + out.err and TOKEN.encode() not in written(tmp_path)


def test_optional_status_is_kept_when_present(cfg):
    assert aq.keep_site(site(1, status="Designated"), cfg["api"])["status"] == "Designated"


@pytest.mark.parametrize("edit, message", [
    (lambda p, b: b["pagination"].update(total_count=5) if p == 2 else None, "total_count changed"),
    (lambda p, b: b["protected_areas"].pop() if p == 1 else None, "has 1 sites, expected 2"),
    (lambda p, b: b.pop("protected_areas"), "no list 'protected_areas'"),
    (lambda p, b: b.pop("pagination"), "total_count"),
    (lambda p, b: b["protected_areas"][0].pop("gis_area"), "lacks the keys"),
])
def test_fetch_refuses_a_bad_answer_and_writes_nothing(cfg, tmp_path, edit, message):
    with pytest.raises(aq.AcquisitionError, match=message):
        fetch(cfg, tmp_path, open_fn=server([site(i) for i in range(4)], edit=edit))
    assert not list(tmp_path.rglob("*"))


def test_fetch_refuses_a_total_that_differs_from_the_sites_obtained(cfg, tmp_path):
    with pytest.raises(aq.AcquisitionError, match="3 unique site ids against 4"):
        fetch(cfg, tmp_path, open_fn=server([site(1), site(2), site(3), site(3)]))
    with pytest.raises(aq.AcquisitionError, match="announces 0"):
        fetch(cfg, tmp_path, open_fn=server([]))


def test_missing_token_names_the_variable_and_sends_nothing(cfg, tmp_path):
    seen = []
    with pytest.raises(aq.AcquisitionError, match=VAR):
        fetch(cfg, tmp_path, open_fn=server([site(1)], seen=seen), token="")
    with pytest.raises(aq.AcquisitionError) as err:
        fetch(cfg, tmp_path, open_fn=server([site(1)], seen=seen), token=TOKEN + "\nx")
    assert TOKEN not in str(err.value) and not seen


@pytest.mark.parametrize("failure", [
    ValueError(f"Invalid header value Bearer {TOKEN}"),
    OSError(f"cannot reach host with {TOKEN}"),
    urllib.error.HTTPError(f"https://host/?x={TOKEN}", 401, TOKEN, {}, io.BytesIO()),
    urllib.error.HTTPError("https://host/", 302, "redirect", {}, io.BytesIO()),
])
def test_token_never_reaches_the_exception_or_the_output(cfg, tmp_path, capsys, failure):
    def open_fn(request, timeout):
        raise failure

    with pytest.raises(aq.AcquisitionError) as err:
        fetch(cfg, tmp_path, open_fn=open_fn)
    text = "".join(traceback.format_exception(err.value)) + repr(err.value)
    out = capsys.readouterr()
    assert TOKEN not in text + out.out + out.err
    assert err.value.__context__ is None and not list(tmp_path.rglob("*"))


def test_command_line_reports_failure_without_the_token(tmp_path, capsys, monkeypatch):
    def refuse(request, timeout):
        raise OSError(TOKEN)

    monkeypatch.setattr(aq.fetch, "__defaults__", (refuse, lambda s: None, lambda: NOW))
    code = aq.main(["fetch", "--countries", "ZAF", "--data-root", str(tmp_path)], env={VAR: TOKEN})
    out = capsys.readouterr()
    assert code == 2 and "OSError" in out.err and TOKEN not in out.out + out.err


def test_response_that_repeats_the_token_is_not_written(cfg, tmp_path):
    with pytest.raises(aq.AcquisitionError, match="repeats the credential"):
        fetch(cfg, tmp_path, open_fn=server([site(1, name=TOKEN)]))
    assert not list(tmp_path.rglob("*"))


def test_redirects_are_not_followed():
    assert aq.net._NoRedirectHandler().redirect_request(None, None, 302, "", {}, "https://other/") is None


def test_rate_limit_waits_for_retry_after(cfg, tmp_path):
    calls, waits = [], []
    ok = server([site(1)])

    def open_fn(request, timeout):
        calls.append(1)
        if len(calls) == 1:
            raise urllib.error.HTTPError("https://host/", 429, "slow down", {"Retry-After": "7"}, io.BytesIO())
        return ok(request, timeout)

    aq.fetch(cfg, ["ZAF"], tmp_path, tmp_path / "manifests", {VAR: TOKEN}, open_fn=open_fn,
             sleep=waits.append, now=lambda: NOW)
    assert waits == [7] and len(calls) == 2


def test_unverified_or_partial_cache_is_rejected(cfg, tmp_path):
    cached = tmp_path / "raw_new/wdpa_2026-11/api/ZAF.json.gz"
    cached.parent.mkdir(parents=True)
    cached.write_bytes(b"partial")
    seen = []
    with pytest.raises(aq.AcquisitionError, match="unverified cache"):
        fetch(cfg, tmp_path, open_fn=server([site(1)], seen=seen))
    cached.unlink()
    fetch(cfg, tmp_path, open_fn=server([site(1)]))
    fetch(cfg, tmp_path, open_fn=server([site(1)], seen=seen))   # verified: no request, no second row
    assert len(rows(tmp_path)) == 1 and not seen
    cached.write_bytes(cached.read_bytes()[:-5])
    with pytest.raises(aq.AcquisitionError, match="differs from its manifest hash"):
        fetch(cfg, tmp_path, open_fn=server([site(1)], seen=seen))
    assert not seen


def test_fetch_refuses_countries_of_different_days(cfg, tmp_path):
    fetch(cfg, tmp_path, open_fn=server([site(1)]))
    seen = []
    with pytest.raises(aq.AcquisitionError, match="mixed dates"):
        fetch(cfg, tmp_path, ("BRA",), open_fn=server([site(1)], seen=seen), now="2026-12-01T00:10:00Z")
    assert not seen and len(rows(tmp_path)) == 1


def test_fetch_refuses_a_day_change_during_the_download(cfg, tmp_path):
    times = iter(["2026-11-30T23:59:59Z", "2026-12-01T00:00:01Z"])
    with pytest.raises(aq.AcquisitionError, match="changed during the download"):
        aq.fetch(cfg, ["ZAF"], tmp_path, tmp_path / "manifests", {VAR: TOKEN}, open_fn=server([site(1)]),
                 sleep=lambda s: None, now=lambda: next(times))
    assert not rows(tmp_path)


# ---- register ----------------------------------------------------------------------------


def make_zip(folder, shapes, iso3="ZAF", parts=(0, 1, 2), drop=None, name="site.zip", gis_area=100.0):
    """A nested zip as delivered by the site: one inner zip per part, polygons only."""
    folder.mkdir(parents=True, exist_ok=True)
    outer = folder / name
    with zipfile.ZipFile(outer, "w") as out:
        out.writestr("Resources_in_English/manual.pdf", b"synthetic")
        for part in parts:
            ids = [i for k, i in enumerate(sorted(shapes)) if k % 3 == part % 3]
            base = f"WDPA_WDOECM_Nov2026_Public_{iso3}_shp-polygons"
            work = folder / f"work_{name}_{part}"
            work.mkdir()
            n = len(ids)
            gpd.GeoDataFrame({
                "SITE_ID": ids, "NAME": [f"Site {i}" for i in ids], "DESIG": ["Reserve"] * n,
                "STATUS": ["Designated"] * n, "IUCN_CAT": ["Not Reported"] * n, "SITE_TYPE": ["PA"] * n,
                "GOV_TYPE": ["x"] * n, "GIS_AREA": [gis_area] * n, "PRNT_ISO3": [iso3] * n,
            }, geometry=[shapes[i] for i in ids], crs="EPSG:4326").to_file(work / f"{base}.shp")
            buffer = io.BytesIO()
            with zipfile.ZipFile(buffer, "w") as inner:
                for f in work.iterdir():
                    if f.suffix != drop:
                        inner.write(f, f.name)
            out.writestr(f"WDPA_WDOECM_Nov2026_Public_{iso3}_shp_{part}.zip", buffer.getvalue())
    return outer


SHAPES = {i: square(i) for i in (1, 2, 3, 4)}


def register(cfg, root, zip_path, iso3="ZAF", day="2026-11-30", release="2026-11"):
    return aq.register(cfg, zip_path, iso3, release, root, root / "manifests", day)


def test_register_reads_the_nested_parts_and_writes_one_row(cfg, tmp_path):
    shapes = {**SHAPES, 3: square(3).segmentize(0.01)}
    path = make_zip(tmp_path / "in", shapes)
    report = register(cfg, tmp_path, path)
    register(cfg, tmp_path, path)
    summary = report["summary"]
    assert [p["part"] for p in report["parts"]] == [0, 1, 2]
    assert summary["features"] == summary["unique_site_id"] == 4
    assert summary["largest_geometry"]["site_id"] == 3 and summary["largest_geometry"]["vertices"] > 5
    assert any("!/" in m["name"] for m in report["content"])
    assert "SITE_ID" in report["fields"]
    [row] = rows(tmp_path, aq.ZIP_MANIFEST)
    assert row["path"] == "in/site.zip" and row["release_basis"] == aq.RELEASE_DECLARED
    assert row["bytes"] == str(path.stat().st_size) and row["sha256"] == aq.net.sha256_file(path)
    saved = (tmp_path / "manifests" / "wdpa_zip_ZAF_2026-11.json").read_text(encoding="utf-8")
    assert tmp_path.name not in saved   # no absolute path in the outputs


def test_register_without_a_declared_day_marks_it_inferred(cfg, tmp_path):
    report = register(cfg, tmp_path, make_zip(tmp_path / "in", SHAPES), day=None)
    assert report["manifest_row"]["date_basis"].startswith("[inferred")


@pytest.mark.parametrize("kwargs, message", [
    ({"parts": (0, 1)}, "expected parts missing"),
    ({"parts": (0, 1, 2, 3)}, "unexpected parts"),
    ({"drop": ".dbf"}, "lacks \\['dbf'\\]"),
    ({"iso3": "BRA"}, "expected parts missing"),
])
def test_register_refuses_a_wrong_zip(cfg, tmp_path, kwargs, message):
    with pytest.raises(aq.AcquisitionError, match=message):
        register(cfg, tmp_path, make_zip(tmp_path / "in", SHAPES, **kwargs))
    assert not rows(tmp_path, aq.ZIP_MANIFEST)


def test_register_refuses_another_release_mixed_days_and_outside_files(cfg, tmp_path):
    path = make_zip(tmp_path / "in", SHAPES)
    with pytest.raises(aq.AcquisitionError, match="expected parts missing"):
        register(cfg, tmp_path, path, release="2026-10")
    with pytest.raises(aq.AcquisitionError, match="inside the data root"):
        register(cfg, tmp_path / "other", path)
    register(cfg, tmp_path, path)
    brazil = make_zip(tmp_path / "in", SHAPES, iso3="BRA", name="bra.zip")
    with pytest.raises(aq.AcquisitionError, match="mixed dates"):
        register(cfg, tmp_path, brazil, iso3="BRA", day="2026-11-29")
    assert len(rows(tmp_path, aq.ZIP_MANIFEST)) == 1


def test_data_inside_the_repository_is_refused(capsys):
    code = aq.main(["register", "--zip", "x.zip", "--country", "ZAF", "--release", "2026-11",
                    "--data-root", str(aq.REPO / "data")])
    assert code == 2 and "outside the repository" in capsys.readouterr().err


# ---- verify ------------------------------------------------------------------------------


def both(cfg, root, api_sites, shapes=SHAPES, day="2026-11-30", area=None):
    area = area or aq_area(square(1))
    register(cfg, root, make_zip(root / "in", shapes, gis_area=area), day=day)
    for s in api_sites:
        if s["gis_area"] == "100.0":
            s["gis_area"] = str(area)
    fetch(cfg, root, open_fn=server(api_sites))
    return aq.verify(cfg, "ZAF", root, root / "manifests")


def aq_area(geometry):
    from pyproj import Transformer

    return aq.area_km2([geometry], Transformer.from_crs("EPSG:4326", "EPSG:6933", always_xy=True))


def failed(result):
    return {c["name"] for c in result["checks"] if not c["passed"]}


def test_verify_passes_within_tolerance(cfg, tmp_path):
    moved = box(21, -30, 21.1005, -29.9)   # one edge about 48 m away, area 0.5% larger
    result = both(cfg, tmp_path, [site(1, geometry=moved)] + [site(i) for i in (2, 3, 4)])
    assert result["passed"] and not failed(result)
    distance = next(c for c in result["checks"] if c["name"] == "vertex_distance_m")
    assert 40 < distance["value"] < 60
    assert (tmp_path / "manifests" / "wdpa_verify_ZAF_2026-11.json").is_file()


def test_verify_fails_outside_tolerance(cfg, tmp_path):
    larger = box(21, -30, 21.11, -29.9)    # about 960 m and 10% larger
    api = [site(1, geometry=larger), site(2, gis_area="150.0"), site(3), site(9)]
    result = both(cfg, tmp_path, api)
    assert not result["passed"]
    assert failed(result) == {"ids_one_side_rel", "gis_area_rel_per_site", "total_geometric_area_rel",
                              "site_geometric_area_rel", "vertex_distance_m"}
    assert result["report_only"]["only_api"] == [9] and result["report_only"]["only_zip"] == [4]


def test_verify_counts_a_site_without_geometry_as_missing_area(cfg, tmp_path):
    result = both(cfg, tmp_path, [site(1, geometry=None)] + [site(i) for i in (2, 3, 4)])
    assert result["report_only"]["api_without_geometry"] == [1]
    assert {"total_geometric_area_rel", "site_geometric_area_rel"} <= failed(result)


def test_verify_total_and_small_site_report_only(cfg, tmp_path):
    larger = box(21, -30, 21.1008, -29.9)  # 0.8% on a site recorded as below 10 km2
    result = both(cfg, tmp_path, [site(i, geometry=larger if i == 1 else "square") for i in (1, 2, 3)], area=5.0)
    assert failed(result) == {"total_sites_rel", "ids_one_side_rel"}
    assert result["report_only"]["small_sites"] == 3
    assert result["report_only"]["small_sites_max_area_rel"] == pytest.approx(0.008, rel=0.05)


def test_verify_refuses_different_days(cfg, tmp_path):
    with pytest.raises(aq.AcquisitionError, match="accessed_utc differs"):
        both(cfg, tmp_path, [site(i) for i in SHAPES], day="2026-11-29")


# ---- verify: invalid or mixed geometries (G15-D2b) ---------------------------------------


def aq_transformer():
    from pyproj import Transformer

    return Transformer.from_crs("EPSG:4326", "EPSG:6933", always_xy=True)


def break_geos(monkeypatch, name, wanted):
    """``shapely.<name>`` raises the error seen on the real data for the geometries that ``wanted`` selects."""
    real = getattr(shapely, name)

    def fake(geometry, *args, **kwargs):
        if wanted(geometry):
            raise GEOSException("IllegalArgumentException: Overlay input is mixed-dimension")
        return real(geometry, *args, **kwargs)

    monkeypatch.setattr(shapely, name, fake)


DENSE = square(1).segmentize(0.01)


def dense(geometry):
    """Selects the API copy of a segmentized site: the zip squares have 5 vertices."""
    return shapely.get_num_coordinates(geometry) > 5


def with_dense_site():
    return [site(1, geometry=DENSE)] + [site(i) for i in (2, 3, 4)]


def test_make_valid_failure_falls_back_to_buffer0(cfg, tmp_path, monkeypatch):
    break_geos(monkeypatch, "make_valid", dense)
    result = both(cfg, tmp_path, with_dense_site())
    assert result["passed"] and result["unverified"]["sites"] == 0
    assert result["report_only"]["repaired_with_buffer0"] == {"api": [1], "zip": []}


def test_geometry_error_is_listed_not_verified_and_verify_finishes(cfg, tmp_path, monkeypatch, capsys):
    break_geos(monkeypatch, "make_valid", dense)
    break_geos(monkeypatch, "buffer", dense)
    result = both(cfg, tmp_path, with_dense_site())
    assert not result["passed"] and not failed(result)   # not approved, although the six checks pass
    unverified = result["unverified"]
    assert unverified["sites"] == 1 and unverified["site_ids"] == [1]
    assert unverified["sites_by_side"] == {"api": 1, "zip": 0, "distance": 0}
    [error] = unverified["geometry_errors"]
    assert (error["site_id"], error["side"], error["geometry_type"]) == (1, "api", "Polygon")
    assert "mixed-dimension" in error["message"] and "buffer(0)" in error["message"]
    report = result["report_only"]
    assert report["area_km2_api"] == pytest.approx(report["area_km2_zip"])   # left out on both sides
    saved = json.loads((tmp_path / "manifests" / "wdpa_verify_ZAF_2026-11.json").read_text(encoding="utf-8"))
    assert saved["unverified"]["sites"] == 1
    out = capsys.readouterr().out
    assert "not verified (geometry_error): 1 sites" in out and "NOT PASSED" in out


def test_verify_finishes_when_no_site_can_be_measured(cfg, tmp_path, monkeypatch):
    register(cfg, tmp_path, make_zip(tmp_path / "in", SHAPES))
    fetch(cfg, tmp_path, open_fn=server([site(i) for i in SHAPES]))
    break_geos(monkeypatch, "make_valid", lambda g: True)
    break_geos(monkeypatch, "buffer", lambda g: True)
    result = aq.verify(cfg, "ZAF", tmp_path, tmp_path / "manifests")
    assert not result["passed"] and result["unverified"]["sites"] == 4
    assert result["unverified"]["sites_by_side"] == {"api": 4, "zip": 4, "distance": 0}
    assert "total_geometric_area_rel" in failed(result)


def test_distance_failure_does_not_abort(cfg, tmp_path, monkeypatch):
    def refuse(*args):
        raise GEOSException("synthetic")

    monkeypatch.setattr(aq, "max_vertex_distance_m", refuse)
    result = both(cfg, tmp_path, [site(i) for i in SHAPES])
    assert not result["passed"]
    assert result["unverified"]["sites_by_side"] == {"api": 0, "zip": 0, "distance": 4}


def test_unreadable_api_geometry_is_a_geometry_error(cfg, tmp_path):
    broken = {"geometry": {"type": "Polygon", "coordinates": [[[21, -30], [21.1, -30]]]}}
    result = both(cfg, tmp_path, [site(1, geojson=broken)] + [site(i) for i in (2, 3, 4)])
    [error] = result["unverified"]["geometry_errors"]
    assert (error["site_id"], error["side"], error["geometry_type"]) == (1, "api", "Polygon")
    assert result["report_only"]["api_without_geometry"] == []
    assert result["report_only"]["counts"]["api"]["geometry_type"]["Polygon (unreadable)"] == 1


def test_unreadable_zip_geometry_is_a_geometry_error(cfg, tmp_path, monkeypatch):
    path = make_zip(tmp_path / "in", SHAPES, gis_area=aq_area(square(1)))
    fetch(cfg, tmp_path, open_fn=server([site(i) for i in SHAPES]))
    real, calls = shapely.from_wkb, []

    def fake(blob, *args, **kwargs):
        calls.append(1)
        if len(calls) == 1:
            raise GEOSException("synthetic bad ring")
        return real(blob, *args, **kwargs)

    monkeypatch.setattr(shapely, "from_wkb", fake)
    report = register(cfg, tmp_path, path)
    assert report["summary"]["features_with_geometry_error"] == 1
    assert report["summary"]["features_without_geometry"] == 0
    calls.clear()
    result = aq.verify(cfg, "ZAF", tmp_path, tmp_path / "manifests")
    assert result["unverified"]["sites_by_side"] == {"api": 0, "zip": 1, "distance": 0}


def test_collection_counts_only_polygon_area(cfg, tmp_path):
    mixed = GeometryCollection([square(1), LineString([(21, -30), (22, -29)]), Point(25, -25)])
    assert aq.area_km2([mixed], aq_transformer()) == pytest.approx(aq_area(square(1)))
    result = both(cfg, tmp_path, [site(1, geometry=mixed)] + [site(i) for i in (2, 3, 4)])
    assert result["passed"] and result["unverified"]["sites"] == 0
    parts = result["report_only"]["non_polygon_parts"]
    assert parts["api"] == {"points": 1, "lines": 1, "sites": [1]}
    assert parts["zip"] == {"points": 0, "lines": 0, "sites": []}


def test_point_on_the_api_side_has_no_area_and_is_counted(cfg, tmp_path):
    result = both(cfg, tmp_path, [site(1, geometry=Point(21.05, -29.95))] + [site(i) for i in (2, 3, 4)])
    assert {"total_geometric_area_rel", "site_geometric_area_rel"} <= failed(result)
    assert result["unverified"]["sites"] == 0
    assert result["report_only"]["non_polygon_parts"]["api"]["points"] == 1
    assert result["report_only"]["counts"]["api"]["geometry_type"] == {"Point": 1, "Polygon": 3}
    assert result["report_only"]["sites_without_vertex_check"] == [1]


def test_sites_on_one_side_are_described(cfg, tmp_path):
    api = [site(1), site(2), site(3), site(8, geometry=Point(25, -25), site_type="OECM"), site(9)]
    result = both(cfg, tmp_path, api)
    one_side = result["report_only"]["one_side"]
    assert one_side["api"]["count"] == 2 and one_side["zip"]["count"] == 1
    assert one_side["api"]["by_site_type"] == {"OECM": 1, "PA": 1}
    assert one_side["api"]["by_geometry_type"] == {"Point": 1, "Polygon": 1}
    first, second = one_side["api"]["sites"]
    assert (first["site_id"], first["name"], first["designation"]) == (8, "Site 8", "Reserve")
    assert (first["site_type"], first["geometry_type"], first["area_km2"]) == ("OECM", "Point", 0.0)
    assert second["area_km2"] == pytest.approx(aq_area(square(9)))
    assert one_side["zip"]["sites"][0]["site_id"] == 4
    assert one_side["zip"]["sites"][0]["area_km2"] == pytest.approx(aq_area(square(4)))


def test_a_one_side_site_with_a_bad_geometry_is_listed_without_area(cfg, tmp_path, monkeypatch):
    break_geos(monkeypatch, "make_valid", dense)
    break_geos(monkeypatch, "buffer", dense)
    result = both(cfg, tmp_path, [site(i) for i in SHAPES] + [site(9, geometry=square(9).segmentize(0.01))])
    [listed] = result["report_only"]["one_side"]["api"]["sites"]
    assert listed["geometry_error"] and listed["area_km2"] is None
    assert result["unverified"]["site_ids"] == [9]


# ---- verify: download days ---------------------------------------------------------------


def test_verify_uses_the_manifest_days_and_not_the_day_of_the_run(cfg, tmp_path, monkeypatch):
    register(cfg, tmp_path, make_zip(tmp_path / "in", SHAPES), day="2026-11-02")
    fetch(cfg, tmp_path, open_fn=server([site(i) for i in SHAPES]), now="2026-11-02T08:00:00Z")
    monkeypatch.setattr(aq.net, "utc_now", lambda: "2031-05-05T00:00:00Z")
    result = aq.verify(cfg, "ZAF", tmp_path, tmp_path / "manifests")
    assert result["download_day_utc"] == result["api_download_day_utc"] == "2026-11-02"
    assert result["gap_days"] == 0 and result["max_gap_days"] == 0


def test_the_window_comes_from_the_configuration(cfg, tmp_path):
    assert aq.load_config()["verify"]["max_gap_days"] == {"low": 0, "central": 0, "high": 0}
    register(cfg, tmp_path, make_zip(tmp_path / "in", SHAPES), day="2026-11-29")
    fetch(cfg, tmp_path, open_fn=server([site(i) for i in SHAPES]))
    with pytest.raises(aq.AcquisitionError, match="1 days, limit 0"):
        aq.verify(cfg, "ZAF", tmp_path, tmp_path / "manifests")
    cfg["verify"]["max_gap_days"]["central"] = 1
    assert aq.verify(cfg, "ZAF", tmp_path, tmp_path / "manifests")["gap_days"] == 1


def test_a_wider_window_keeps_the_release_month_rule():
    api_row = {"release_month": "2026-12", "accessed_utc": "2026-12-01T00:00:00Z"}
    zip_row = {"release_month": "2026-11", "accessed_utc": "2026-11-30"}
    with pytest.raises(aq.AcquisitionError, match="release_month differs"):
        aq.check_window(api_row, zip_row, "ZAF", 5)


# ---- token from .env ---------------------------------------------------------------------


def env_file(folder, text, encoding="utf-8"):
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / ".env"
    path.write_bytes(text.encode(encoding))
    return path


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig"])
def test_token_from_the_env_file_never_reaches_the_output_or_the_data(cfg, tmp_path, capsys, monkeypatch, encoding):
    text = f'{VAR}="{TOKEN}"\nOTHER=SYNTHETIC-other\n'
    monkeypatch.setattr(aq, "ENV_FILE", env_file(tmp_path / "repo", text, encoding))
    monkeypatch.setattr(aq, "load_config", lambda: cfg)
    seen = []
    monkeypatch.setattr(aq.fetch, "__defaults__", (server([site(1)], seen=seen), lambda s: None, lambda: NOW))
    data = tmp_path / "data"
    assert aq.main(["fetch", "--countries", "ZAF", "--data-root", str(data)], env={}) == 0
    assert seen[0].get_header("Authorization") == f"Bearer {TOKEN}"
    out = capsys.readouterr()
    assert TOKEN not in out.out + out.err and TOKEN.encode() not in written(data)
    assert b"SYNTHETIC-other" not in written(data)


def test_environment_has_priority_over_the_env_file(tmp_path):
    path = env_file(tmp_path, f"{VAR}=SYNTHETIC-from-file\n")
    assert aq.read_token({VAR: TOKEN}, VAR, path) == TOKEN
    assert aq.read_token({}, VAR, path) == "SYNTHETIC-from-file"
    assert aq.read_token({VAR: " "}, VAR, path) == "SYNTHETIC-from-file"
    with pytest.raises(aq.AcquisitionError, match="is not set"):
        aq.read_token({}, VAR, tmp_path / "absent.env")


@pytest.mark.parametrize("text, encoding", [
    (f"{VAR}={TOKEN} # comment\n", "utf-8"),          # refused: spaces
    (f"{VAR}={TOKEN}\n# café\n", "latin-1"),     # refused: the file is not UTF-8
])
def test_a_bad_env_file_fails_without_the_value(tmp_path, capsys, text, encoding):
    path = env_file(tmp_path, text, encoding)
    with pytest.raises(aq.AcquisitionError) as err:
        aq.read_token({}, VAR, path)
    shown = "".join(traceback.format_exception(err.value)) + repr(err.value)
    out = capsys.readouterr()
    assert TOKEN not in shown + out.out + out.err and err.value.__context__ is None
