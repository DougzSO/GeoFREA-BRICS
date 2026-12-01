"""WDPA acquisition (G15-D2, G15-D2c): synthetic sites and zips only, no network and no real credential."""
import gzip
import io
import json
import sys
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
from gfb.acquisition import lowmem as lm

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
    assert row["license"] == ("terms summary read 2026-12-01; owner declares academic non-commercial use; "
                              "see manifests/wdpa_2026-12/license in the data root")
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
    with pytest.raises(aq.AcquisitionError, match="page 2/2 repeats site id\\(s\\) \\[3\\]"):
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


def make_zip(folder, shapes, iso3="ZAF", parts=(0, 1, 2), drop=None, name="site.zip", gis_area=100.0,
             realms=None, points=None, without=None):
    """A nested zip as delivered by the site: one inner zip per part, with a polygons layer.

    ``points`` adds a points layer, which like the real one has no GIS_AREA and no GIS_M_AREA.
    ``without`` maps a layer to one more column to leave out of it.
    """
    folder.mkdir(parents=True, exist_ok=True)
    outer = folder / name
    layers = {"polygons": shapes, **({"points": points} if points else {})}
    with zipfile.ZipFile(outer, "w") as out:
        out.writestr("Resources_in_English/manual.pdf", b"synthetic")
        for part in parts:
            work = folder / f"work_{name}_{part}"
            work.mkdir()
            for layer, geometries in layers.items():
                ids = [i for k, i in enumerate(sorted(geometries)) if k % 3 == part % 3]
                if layer == "points" and not ids:
                    continue
                base = f"WDPA_WDOECM_Nov2026_Public_{iso3}_shp-{layer}"
                n = len(ids)
                columns = {
                    "SITE_ID": ids, "NAME": [f"Site {i}" for i in ids], "DESIG": ["Reserve"] * n,
                    "STATUS": ["Designated"] * n, "IUCN_CAT": ["Not Reported"] * n, "SITE_TYPE": ["PA"] * n,
                    "GOV_TYPE": ["x"] * n, "GIS_M_AREA": [0.0] * n, "GIS_AREA": [gis_area] * n,
                    "PRNT_ISO3": [iso3] * n, "REALM": [(realms or {}).get(i, "Terrestrial") for i in ids],
                }
                if layer == "points":
                    del columns["GIS_M_AREA"], columns["GIS_AREA"]
                columns.pop((without or {}).get(layer), None)
                gpd.GeoDataFrame(columns, geometry=[geometries[i] for i in ids], crs="EPSG:4326").to_file(
                    work / f"{base}.shp")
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


def test_a_declared_release_goes_to_a_derived_manifest_and_the_source_stays(cfg, tmp_path):
    fetch(cfg, tmp_path, open_fn=server([site(i) for i in SHAPES]), now="2026-12-01T01:00:00Z")
    source, derived = tmp_path / "manifests" / aq.API_MANIFEST, tmp_path / "derived"
    before = source.read_bytes()
    basis = "declared by owner: synthetic"
    aq.declare_release(source, derived, "2026-11", basis)
    [old], [new] = rows(tmp_path), aq.read_manifest(derived / aq.API_MANIFEST)
    assert source.read_bytes() == before
    assert {k for k in old if old[k] != new[k]} == {"release_month", "release_basis", "previous_manifest_sha256"}
    assert (new["release_month"], new["release_basis"]) == ("2026-11", basis)
    assert new["previous_manifest_sha256"] == aq.net.sha256_file(source)
    path = make_zip(tmp_path / "in", SHAPES)
    aq.register(cfg, path, "ZAF", "2026-11", tmp_path, derived, "2026-12-01")
    assert aq.verify(cfg, "ZAF", tmp_path, derived)["release_month"] == "2026-11"
    for target, release, text, message in ((derived, "2026-11", basis, "already exists"),
                                           (source.parent, "2026-11", basis, "already exists"),
                                           (tmp_path / "x", "Nov2026", basis, "YYYY-MM"),
                                           (tmp_path / "x", "2026-11", " ", "one line of text")):
        with pytest.raises(aq.AcquisitionError, match=message):
            aq.declare_release(source, target, release, text)
    assert source.read_bytes() == before and not (tmp_path / "x").exists()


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
    distance = check(result, "vertex_distance_m")
    assert 40 < distance["value"] < 60
    assert (tmp_path / "manifests" / "wdpa_verify_ZAF_2026-11.json").is_file()


def test_verify_fails_outside_tolerance(cfg, tmp_path):
    larger = box(21, -30, 21.11, -29.9)    # about 960 m and 10% larger
    api = [site(1, geometry=larger), site(2, gis_area="150.0"), site(3), site(9)]
    result = both(cfg, tmp_path, api)
    assert result["result"] == aq.NOT_PASSED
    assert failed(result) == {"ids_one_side_fraction", "total_geometric_area_rel", "outlier_sites_fraction"}
    assert {c["name"] for c in result["site_checks"] if not c["passed"]} == {
        "gis_area_rel_per_site", "site_geometric_area_rel", "vertex_distance_m"}
    assert result["report_only"]["only_api"] == [9] and result["report_only"]["only_zip"] == [4]


def test_verify_counts_a_site_without_geometry_as_missing_area(cfg, tmp_path):
    result = both(cfg, tmp_path, [site(1, geometry=None)] + [site(i) for i in (2, 3, 4)])
    assert result["report_only"]["api_without_geometry"] == [1]
    assert {"total_geometric_area_rel", "outlier_sites_fraction"} <= failed(result)


def test_verify_total_and_small_site_report_only(cfg, tmp_path):
    larger = box(21, -30, 21.1008, -29.9)  # 0.8% on a site recorded as below 10 km2
    result = both(cfg, tmp_path, [site(i, geometry=larger if i == 1 else "square") for i in (1, 2, 3)], area=5.0)
    assert failed(result) == {"ids_one_side_fraction"}
    assert result["report_only"]["total_sites_rel"] == pytest.approx(0.25)   # no longer a check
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
    assert not result["passed"] and failed(result) == {"untreated_geometry_errors"}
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
    assert "not verified: 1 sites (1 with untreated geometry_error" in out and "NOT PASSED" in out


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
    assert failed(result) == {"outlier_sites_fraction"}
    assert result["unverified"]["sites_by_side"] == {"api": 0, "zip": 0, "distance": 4}
    assert result["unverified"]["untreated_geometry_error_sites"] == 0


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
    point = site(1, geometry=Point(21.05, -29.95), gis_area=None)
    result = both(cfg, tmp_path, [point] + [site(i) for i in (2, 3, 4)])
    assert failed(result) == {"outlier_sites_fraction"}            # 1 of 4; the area sum leaves the site out
    [outlier] = result["exceptions"]["outlier_sites"]
    assert (outlier["site_id"], outlier["reasons"], outlier["area_km2_api"]) == (1, ["point_one_side"], None)
    na = result["area_not_applicable"]
    assert na["api"]["matched_point_on_this_side_only"] == [1] and na["matched_points_on_both_sides"] == []
    assert na["zip"]["area_km2_left_out"] == pytest.approx(aq_area(square(1)))
    assert na["api"]["area_km2_left_out"] == 0 and na["api"]["point_area_km2"] is None
    assert result["report_only"]["area_km2_zip"] == pytest.approx(sum(aq_area(square(i)) for i in (2, 3, 4)))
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
    assert (first["site_type"], first["geometry_type"], first["area_km2"]) == ("OECM", "Point", None)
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


# ---- revised criterion (G15-D2c) ---------------------------------------------------------


MANY = {i: square(i) for i in range(1, 121)}   # one site is 0.83% of the zip


def many(cfg, root, edit=None, realms=None):
    """120 equal sites on both sides; ``edit`` changes the API list before the fetch."""
    area = aq_area(square(1))
    register(cfg, root, make_zip(root / "in", MANY, gis_area=area, realms=realms))
    api = [site(i, gis_area=str(area)) for i in MANY]
    if edit:
        edit(api)
    fetch(cfg, root, open_fn=server(api))
    return aq.verify(cfg, "ZAF", root, root / "manifests")


def check(result, name):
    return next(c for c in result["checks"] + result["site_checks"] if c["name"] == name)


def extra_sites(n):
    return [site(500 + k, geometry=square(1)) for k in range(n)]


def other_gis_area(*ids):
    def edit(api):
        for s in api:
            if s["site_id"] in ids:
                s["gis_area"] = "9999.0"
    return edit


def test_identical_sides_pass_without_exceptions(cfg, tmp_path):
    result = many(cfg, tmp_path)
    assert result["result"] == aq.PASSED and result["passed"]
    assert result["exceptions"]["count_outlier_sites"] == 0 and result["exceptions"]["count_only_api"] == 0
    assert "after seeing the ZAF result" in result["criterion"]
    assert {c["kind"] for c in result["checks"]} == {"hard", "fraction"}


def test_exceptions_within_the_fractions_pass_and_are_listed(cfg, tmp_path, capsys):
    def edit(api):
        other_gis_area(5)(api)
        api.pop()                       # site 120 only in the zip
        api.append(site(500, geometry=square(1)))   # only in the API

    result = many(cfg, tmp_path, edit)
    assert result["result"] == aq.WITH_EXCEPTIONS and result["passed"] and not failed(result)
    exceptions = result["exceptions"]
    assert (exceptions["only_api"], exceptions["only_zip"]) == ([500], [120])
    [outlier] = exceptions["outlier_sites"]
    assert (outlier["site_id"], outlier["reasons"], outlier["name"]) == (5, ["gis_area"], "Site 5")
    assert exceptions["count_by_reason"] == {"gis_area": 1, "area": 0, "vertex": 0, "vertex_not_verified": 0}
    assert check(result, "ids_one_side_fraction")["value"] == pytest.approx(2 / 120)
    assert check(result, "outlier_sites_fraction")["value"] == pytest.approx(1 / 119)
    out = capsys.readouterr().out
    assert "5 Site 5: gis_area" in out and "ZAF: PASSED_WITH_EXCEPTIONS" in out


@pytest.mark.parametrize("edit, name", [
    (other_gis_area(5, 6), "outlier_sites_fraction"),                                   # 2 of 120 = 1.7%
    (lambda api: api.extend(extra_sites(4)), "ids_one_side_fraction"),  # 4 of 120 = 3.3%
    (lambda api: api.__setitem__(4, site(5, geometry=square(5, 0.15), gis_area=api[4]["gis_area"])),
     "total_geometric_area_rel"),                                                       # hard lock, 1.0% larger
    (lambda api: api.__setitem__(4, site(5, geometry=None, geojson={"geometry": {"type": "Polygon",
                                 "coordinates": [[[25, -30], [25.1, -30]]]}}, gis_area=api[4]["gis_area"])),
     "untreated_geometry_errors"),                                                      # hard lock, one site
])
def test_each_limit_alone_fails_the_gate(cfg, tmp_path, edit, name):
    result = many(cfg, tmp_path, edit)
    assert result["result"] == aq.NOT_PASSED and failed(result) == {name}


def test_three_one_side_ids_stay_within_the_fraction(cfg, tmp_path):
    result = many(cfg, tmp_path, lambda api: api.extend(extra_sites(3)))
    assert result["result"] == aq.WITH_EXCEPTIONS


def test_the_limits_come_from_the_configuration(cfg, tmp_path):
    configured = aq.load_config()["verify"]
    assert configured["ids_one_side_max_fraction"]["central"] == 0.03
    assert configured["outlier_sites_max_fraction"]["central"] == 0.01
    cfg["verify"]["outlier_sites_max_fraction"]["central"] = 0.0
    result = many(cfg, tmp_path, other_gis_area(5))
    assert failed(result) == {"outlier_sites_fraction"}


def test_an_incomplete_download_is_a_hard_lock(cfg, tmp_path):
    many(cfg, tmp_path)
    manifest = tmp_path / "manifests" / aq.API_MANIFEST
    [row] = aq.read_manifest(manifest)
    aq.write_manifest(manifest, [{**row, "total_announced": "121"}])
    result = aq.verify(cfg, "ZAF", tmp_path, tmp_path / "manifests")
    assert result["result"] == aq.NOT_PASSED and failed(result) == {"download_complete"}
    assert "total_announced" in check(result, "download_complete")["value"][0]


def test_a_vertex_distance_failure_is_counted_and_reported_but_is_not_a_hard_lock(cfg, tmp_path, monkeypatch):
    real, calls = aq.max_vertex_distance_m, []

    def once(*args):
        calls.append(1)
        if len(calls) == 1:
            raise GEOSException("synthetic")
        return real(*args)

    monkeypatch.setattr(aq, "max_vertex_distance_m", once)
    result = many(cfg, tmp_path)
    assert result["result"] == aq.WITH_EXCEPTIONS
    unverified = result["unverified"]
    assert (unverified["sites"], unverified["untreated_geometry_error_sites"],
            unverified["vertex_distance_only_sites"]) == (1, 0, 1)
    assert result["exceptions"]["outlier_sites"][0]["reasons"] == ["vertex_not_verified"]


def test_land_figures_are_reported_without_a_limit(cfg, tmp_path, capsys):
    realms = {i: "Marine" if i > 60 else "Terrestrial" for i in MANY}
    result = many(cfg, tmp_path, lambda api: api.__setitem__(4, site(5, geometry=square(5, 0.12),
                  gis_area=api[4]["gis_area"])), realms=realms)
    figures = result["area_figures"]
    assert figures["land_realms"] == ["Terrestrial"]
    assert figures["matched_by_realm"] == {"Terrestrial": 60, "Marine": 60}
    everyone, land = figures["all_realms"], figures["land"]
    assert (everyone["sites"], land["sites"]) == (120, 60) and land["limit"] is None
    assert land["sum"]["rel"] == pytest.approx(0.44 / 60, rel=0.05)
    assert everyone["sum"]["rel"] == pytest.approx(0.44 / 120, rel=0.05)
    assert land["union"]["rel"] == pytest.approx(land["sum"]["rel"], rel=0.01)   # no overlap here
    weight = land["outside_tolerance"]["any"]
    assert weight["sites"] == 1 and weight["weight_zip"] == pytest.approx(1 / 60, rel=0.05)
    assert weight["weight_api"] > weight["weight_zip"]
    assert everyone["outside_tolerance"]["vertex"]["weight_zip"] == pytest.approx(1 / 120, rel=0.05)
    assert result["result"] == aq.WITH_EXCEPTIONS                                # land +0.7% fails nothing
    assert "land (no limit): 60 sites" in capsys.readouterr().out


# ---- verify: point sites have no area ----------------------------------------------------

ZIP_POINTS = {i: Point(40 + i / 1000, -30) for i in range(201, 301)}


def api_point(i):
    return site(i, geometry=Point(40 + i / 1000, -30), gis_area=None)


def with_points(cfg, root, api_extra, zip_points=ZIP_POINTS, edit=None):
    """The 120 equal polygon sites on both sides, plus point sites."""
    area = aq_area(square(1))
    register(cfg, root, make_zip(root / "in", MANY, gis_area=area, points=zip_points))
    api = [site(i, gis_area=str(area)) for i in MANY] + api_extra
    if edit:
        edit(api)
    fetch(cfg, root, open_fn=server(api))
    return aq.verify(cfg, "ZAF", root, root / "manifests")


def test_the_points_layer_has_no_area_columns_and_its_sites_are_registered(cfg, tmp_path):
    assert cfg["zip"]["absent_in_points"] == ["GIS_AREA", "GIS_M_AREA"]
    path = make_zip(tmp_path / "in", SHAPES, points={7: Point(25, -25), 8: Point(26, -25)})
    report = register(cfg, tmp_path, path)
    assert report["summary"]["features"] == report["summary"]["unique_site_id"] == 6
    assert sum(p["features"] for p in report["parts"] if p["layer"] == "points") == 2
    assert "GIS_AREA" in report["fields"]
    content = aq.read_site_zip(path, cfg, "ZAF", "2026-11")
    sites = aq.by_site(content["records"])
    assert (sites[7]["gis_area"], sites[1]["gis_area"]) == (None, 100.0)


@pytest.mark.parametrize("without", [{"points": "REALM"}, {"points": "GOV_TYPE"}, {"polygons": "GIS_AREA"}])
def test_only_the_area_columns_may_be_absent_and_only_from_the_points(cfg, tmp_path, without):
    path = make_zip(tmp_path / "in", SHAPES, points={7: Point(25, -25)}, without=without)
    with pytest.raises(aq.AcquisitionError, match="columns missing"):
        register(cfg, tmp_path, path)
    assert not rows(tmp_path, aq.ZIP_MANIFEST)


def test_points_on_both_sides_have_no_area_and_leave_the_outlier_denominator(cfg, tmp_path, capsys):
    result = with_points(cfg, tmp_path, [api_point(i) for i in ZIP_POINTS], edit=other_gis_area(5))
    assert result["result"] == aq.WITH_EXCEPTIONS and not failed(result)
    na = result["area_not_applicable"]
    assert na["matched_points_on_both_sides"] == sorted(ZIP_POINTS)
    assert (na["matched_excluded_from_area"], na["outlier_fraction_denominator"]) == (100, 120)
    for side in ("api", "zip"):
        assert na[side] == {"point_sites": 100, "point_area_km2": None, "matched_point_on_this_side_only": [],
                            "area_km2_left_out": 0}
    assert check(result, "outlier_sites_fraction")["value"] == pytest.approx(1 / 120)
    assert result["report_only"]["matched"] == 220 and result["area_figures"]["all_realms"]["sites"] == 120
    assert result["report_only"]["area_km2_zip"] == pytest.approx(120 * aq_area(square(1)), rel=0.01)
    assert "area not applicable (points): 100 matched sites" in capsys.readouterr().out


def test_point_sites_do_not_dilute_the_outlier_fraction(cfg, tmp_path):
    result = with_points(cfg, tmp_path, [api_point(i) for i in ZIP_POINTS], edit=other_gis_area(5, 6))
    assert failed(result) == {"outlier_sites_fraction"}            # 2 of 120; 2 of 220 would pass
    assert check(result, "outlier_sites_fraction")["value"] == pytest.approx(2 / 120)


def test_point_sites_count_for_the_ids(cfg, tmp_path):
    result = with_points(cfg, tmp_path, [api_point(i) for i in sorted(ZIP_POINTS)[4:]])
    assert result["exceptions"]["only_zip"] == [201, 202, 203, 204]
    assert check(result, "ids_one_side_fraction")["value"] == pytest.approx(4 / 220)


def test_a_point_on_the_zip_side_only_is_an_outlier_without_area(cfg, tmp_path):
    polygon = site(201, geometry=square(1), gis_area=str(aq_area(square(1))))
    result = with_points(cfg, tmp_path, [polygon], zip_points={201: Point(21.05, -29.95)})
    assert result["result"] == aq.WITH_EXCEPTIONS and not failed(result)     # the area sum leaves it out
    [outlier] = result["exceptions"]["outlier_sites"]
    assert (outlier["reasons"], outlier["area_km2_zip"]) == (["point_one_side"], None)
    assert result["exceptions"]["count_by_reason"]["point_one_side"] == 1
    assert result["exceptions"]["count_by_reason"]["gis_area"] == 0
    na = result["area_not_applicable"]
    assert na["zip"]["matched_point_on_this_side_only"] == [201] and na["outlier_fraction_denominator"] == 121
    assert na["api"]["area_km2_left_out"] == pytest.approx(aq_area(square(1)))


def test_a_polygon_site_without_gis_area_is_an_error(cfg, tmp_path):
    with pytest.raises(aq.AcquisitionError, match="site 5 is not a point and has no gis_area"):
        many(cfg, tmp_path, lambda api: api[4].update(gis_area=None))


def test_without_a_points_layer_nothing_is_not_applicable(cfg, tmp_path, capsys):
    result = many(cfg, tmp_path, other_gis_area(5))
    side = {"point_sites": 0, "point_area_km2": None, "matched_point_on_this_side_only": [], "area_km2_left_out": 0}
    assert result["area_not_applicable"] == {"matched_excluded_from_area": 0, "matched_points_on_both_sides": [],
                                             "outlier_fraction_denominator": 120, "api": side, "zip": side}
    assert result["exceptions"]["count_by_reason"] == {"gis_area": 1, "area": 0, "vertex": 0,
                                                       "vertex_not_verified": 0}
    assert check(result, "outlier_sites_fraction")["value"] == pytest.approx(1 / 120)
    assert "area not applicable" not in capsys.readouterr().out


def test_the_verify_report_can_go_to_another_directory(cfg, tmp_path, capsys):
    many(cfg, tmp_path)
    old = tmp_path / "manifests" / "wdpa_verify_ZAF_2026-11.json"
    old.write_text("old report", encoding="utf-8")
    capsys.readouterr()
    args = ["verify", "--country", "ZAF", "--data-root", str(tmp_path)]
    assert aq.main([*args, "--report-dir", str(tmp_path / "reports")], env={}) == 0
    assert old.read_text(encoding="utf-8") == "old report"
    saved = json.loads((tmp_path / "reports" / old.name).read_text(encoding="utf-8"))
    assert saved["result"] == aq.PASSED
    assert aq.main([*args, "--report-dir", str(aq.REPO / "out")], env={}) == 2
    assert not (aq.REPO / "out").exists()


# ---- ensure (G15-D2c) --------------------------------------------------------------------


FIVE = ["BRA", "CHN", "IND", "RUS", "ZAF"]
LATER = "2027-01-05T00:10:00Z"      # 36 days after NOW
LIMIT = "2027-01-04T00:10:00Z"      # 35 days after NOW


def land_and_sea():
    return [site(1, realm={"name": "Terrestrial"}), site(2, realm={"name": "Marine"})]


def country_of(request):
    return urllib.parse.parse_qs(urllib.parse.urlsplit(request.full_url).query)["country"][0]


def ensure(cfg, root, sites=None, now=NOW, open_fn=None, env=None, seen=None, **flags):
    open_fn = open_fn or server(land_and_sea() if sites is None else sites, seen=seen)
    return aq.ensure(cfg, root, root / "manifests", {VAR: TOKEN} if env is None else env, open_fn=open_fn,
                     sleep=lambda s: None, now=now if callable(now) else lambda: now, **flags)


def files(root):
    """Content of every file outside the staging directories."""
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*")
            if p.is_file() and ".staging_" not in p.as_posix()}


def never(request, timeout):
    raise AssertionError("the network must not be used")


def edit_row(root, country, **values):
    manifest = root / "manifests" / aq.API_MANIFEST
    aq.write_manifest(manifest, [{**r, **values} if r["country"] == country else r
                                 for r in aq.read_manifest(manifest)])


def test_ensure_first_run_downloads_the_five_countries_into_one_version(cfg, tmp_path):
    seen = []
    result = ensure(cfg, tmp_path, seen=seen)
    assert result["action"] == "updated" and [country_of(r) for r in seen] == FIVE
    table = rows(tmp_path)
    assert [r["country"] for r in table] == FIVE
    assert {r["version"] for r in table} == {"20261130T120000Z"}
    assert all(r["path"] == f"raw_new/wdpa_api/20261130T120000Z/{r['country']}.json.gz" for r in table)
    assert all(s["status"] == "fresh" for s in result["countries"].values())
    assert result["manifest_sha256"] == aq.net.sha256_file(tmp_path / "manifests" / aq.API_MANIFEST)
    assert not list(tmp_path.rglob(".staging_*"))
    assert (tmp_path / "raw_new/wdpa_api/20261130T120000Z" / aq.ENSURE_REPORT).is_file()
    assert "not_available" in result["figures"]["countries"]["ZAF"]["variation"]


def test_ensure_leaves_fresh_data_alone(cfg, tmp_path):
    ensure(cfg, tmp_path)
    before = files(tmp_path)
    result = ensure(cfg, tmp_path, now=LIMIT, open_fn=never, env={})     # 35 days: no request, no token
    assert result["action"] == "fresh" and result["countries"]["ZAF"]["age_days"] == 35
    assert files(tmp_path) == before and result["figures"]["countries"]["ZAF"]["current"]["sites"] == 2


def test_ensure_updates_the_five_countries_when_the_data_are_old(cfg, tmp_path):
    ensure(cfg, tmp_path)
    manifest = tmp_path / "manifests" / aq.API_MANIFEST
    old_bytes, old_sha, before = manifest.read_bytes(), aq.net.sha256_file(manifest), files(tmp_path)
    seen = []
    result = ensure(cfg, tmp_path, now=LATER, seen=seen)
    assert result["action"] == "updated" and [country_of(r) for r in seen] == FIVE
    table = rows(tmp_path)
    assert [r["country"] for r in table] == FIVE                          # no duplicated row
    assert {r["version"] for r in table} == {"20270105T001000Z"}
    assert {r["previous_manifest_sha256"] for r in table} == {old_sha}
    assert "older than 35 days" in table[0]["update_reason"]
    assert (tmp_path / "manifests/wdpa_api_history" / f"manifest_{old_sha}.csv").read_bytes() == old_bytes
    after = files(tmp_path)
    kept = {k: v for k, v in before.items() if k.startswith("raw_new/")}
    assert kept and all(after[k] == v for k, v in kept.items())           # previous version untouched


@pytest.mark.parametrize("damage", ["old", "missing", "corrupt", "counts"])
def test_one_bad_country_updates_all_five(cfg, tmp_path, damage):
    ensure(cfg, tmp_path)
    manifest = tmp_path / "manifests" / aq.API_MANIFEST
    if damage == "old":
        edit_row(tmp_path, "BRA", accessed_utc="2026-09-01T00:00:00Z")
    elif damage == "missing":
        aq.write_manifest(manifest, [r for r in aq.read_manifest(manifest) if r["country"] != "BRA"])
    elif damage == "corrupt":
        (tmp_path / rows(tmp_path)[0]["path"]).write_bytes(b"corrupt")
    else:
        edit_row(tmp_path, "BRA", total_obtained="1")
    seen = []
    result = ensure(cfg, tmp_path, now="2026-12-01T08:00:00Z", seen=seen)
    assert result["action"] == "updated" and [country_of(r) for r in seen] == FIVE
    assert [r["country"] for r in rows(tmp_path)] == FIVE


def test_the_maximum_age_comes_from_the_configuration(cfg, tmp_path):
    assert aq.load_config()["ensure"]["max_age_days"] == {"low": 35, "central": 35, "high": 35}
    ensure(cfg, tmp_path)
    cfg["ensure"]["max_age_days"]["central"] = 0
    assert ensure(cfg, tmp_path, now="2026-12-01T08:00:00Z")["action"] == "updated"


def failing_at(country, error):
    ok = server(land_and_sea())

    def open_fn(request, timeout):
        if country_of(request) == country:
            raise error
        return ok(request, timeout)
    return open_fn


def test_ensure_failure_midway_keeps_the_old_data(cfg, tmp_path):
    ensure(cfg, tmp_path)
    before = files(tmp_path)
    with pytest.raises(aq.AcquisitionError, match="OSError"):
        ensure(cfg, tmp_path, now=LATER, open_fn=failing_at("IND", OSError("network down")))
    assert files(tmp_path) == before                                      # nothing promoted
    [staging] = tmp_path.rglob(".staging_*")
    assert sorted(p.name for p in staging.iterdir()) == ["BRA.json.gz", "CHN.json.gz"]
    assert ensure(cfg, tmp_path, now="2027-01-06T00:10:00Z")["action"] == "updated"


def test_ensure_aborts_when_the_utc_day_changes(cfg, tmp_path):
    ensure(cfg, tmp_path)
    before = files(tmp_path)
    clock = iter(["2027-01-05T23:59:00Z"] * 4)
    with pytest.raises(aq.AcquisitionError, match="UTC day changed"):
        ensure(cfg, tmp_path, now=lambda: next(clock, "2027-01-06T00:00:01Z"))
    assert files(tmp_path) == before


def test_ensure_does_not_promote_an_untreated_geometry_error(cfg, tmp_path):
    ensure(cfg, tmp_path)
    before = files(tmp_path)
    broken = site(3, geojson={"geometry": {"type": "Polygon", "coordinates": [[[23, -30], [23.1, -30]]]}})
    with pytest.raises(aq.AcquisitionError, match="untreated geometry_error, first ids \\[3\\]"):
        ensure(cfg, tmp_path, now=LATER, sites=[site(1), broken])
    assert files(tmp_path) == before
    [staging] = tmp_path.rglob(".staging_*")
    saved = json.loads((staging / aq.ENSURE_REPORT).read_text(encoding="utf-8"))
    assert saved["countries"]["ZAF"]["untreated_geometry_errors"][0]["site_id"] == 3


@pytest.mark.parametrize("target", ["rename", "manifest"])
def test_ensure_failed_promotion_keeps_the_current_manifest(cfg, tmp_path, monkeypatch, target):
    ensure(cfg, tmp_path)
    manifest = tmp_path / "manifests" / aq.API_MANIFEST
    old = manifest.read_bytes()

    def refuse(*args):
        raise PermissionError("locked")

    if target == "rename":
        monkeypatch.setattr(aq.os, "rename", refuse)
    else:
        monkeypatch.setattr(aq, "write_manifest", refuse)
    with pytest.raises(aq.AcquisitionError, match="nothing was promoted"):
        ensure(cfg, tmp_path, now=LATER)
    assert manifest.read_bytes() == old
    for row in rows(tmp_path):
        aq.verified_file(tmp_path, row)


def test_freeze_never_updates_and_reports_the_age(cfg, tmp_path, capsys):
    with pytest.raises(aq.AcquisitionError, match="--freeze"):
        ensure(cfg, tmp_path, open_fn=never, env={}, freeze=True)
    assert not list(tmp_path.rglob("*"))
    ensure(cfg, tmp_path)
    before = files(tmp_path)
    capsys.readouterr()
    for flags in ({"freeze": True}, {"freeze": True, "offline": True}):
        result = ensure(cfg, tmp_path, now=LATER, open_fn=never, env={}, **flags)
        assert result["action"] == "frozen" and result["countries"]["IND"]["age_days"] == 36
    assert files(tmp_path) == before and "IND: stale, age 36 days" in capsys.readouterr().out
    (tmp_path / rows(tmp_path)[0]["path"]).write_bytes(b"corrupt")
    with pytest.raises(aq.AcquisitionError, match="missing or incomplete"):
        ensure(cfg, tmp_path, now=LATER, open_fn=never, env={}, freeze=True)


def test_offline_accepts_fresh_data_and_fails_when_an_update_is_needed(cfg, tmp_path, capsys):
    assert aq.main(["ensure", "--offline", "--data-root", str(tmp_path)], env={}) == 2
    assert "--offline" in capsys.readouterr().err and not list(tmp_path.rglob("*"))
    ensure(cfg, tmp_path)
    before = files(tmp_path)
    assert ensure(cfg, tmp_path, open_fn=never, env={}, offline=True)["action"] == "fresh"
    with pytest.raises(aq.AcquisitionError, match="--offline"):
        ensure(cfg, tmp_path, now=LATER, open_fn=never, env={}, offline=True)
    assert files(tmp_path) == before


def test_ensure_reports_the_change_for_all_realms_and_land(cfg, tmp_path, capsys):
    ensure(cfg, tmp_path)
    capsys.readouterr()
    newer = [site(1, realm={"name": "Terrestrial"}), site(3, realm={"name": "Terrestrial"})]
    result = ensure(cfg, tmp_path, now=LATER, sites=newer)
    change = result["figures"]["countries"]["ZAF"]["variation"]
    everyone, land = change["all_realms"], change["land"]
    assert change["limit"] is None and change["previous_accessed_utc"] == NOW
    assert (everyone["added_ids"], everyone["removed_ids"]) == ([3], [2])
    assert everyone["added_weight"] == pytest.approx(0.5, rel=0.01)
    assert (land["sites_previous"], land["sites_new"]) == (1, 2)
    assert land["area_rel"] == pytest.approx(1.0, rel=0.01)
    assert result["figures"]["countries"]["ZAF"]["current"]["land"]["sites"] == 2
    assert "land against the previous version: total area +100" in capsys.readouterr().out
    ensure(cfg, tmp_path, now=LATER, open_fn=never, env={})              # a later run repeats the figures
    assert "land against the previous version" in capsys.readouterr().out


def test_ensure_says_when_the_realm_is_not_available(cfg, tmp_path, capsys):
    ensure(cfg, tmp_path, sites=[site(1)])
    result = ensure(cfg, tmp_path, now=LATER, sites=[site(1)])
    zaf = result["figures"]["countries"]["ZAF"]
    assert "not_available" in zaf["current"]["land"] and "not_available" in zaf["variation"]["land"]
    assert zaf["current"]["sites_without_realm"] == 1
    assert "land not available" in capsys.readouterr().out


def test_verify_reads_the_manifest_written_by_ensure(cfg, tmp_path):
    area = aq_area(square(1))
    register(cfg, tmp_path, make_zip(tmp_path / "in", SHAPES, gis_area=area))
    ensure(cfg, tmp_path, sites=[site(i, gis_area=str(area)) for i in SHAPES])
    assert aq.verify(cfg, "ZAF", tmp_path, tmp_path / "manifests")["result"] == aq.PASSED


def test_ensure_never_writes_or_shows_the_token(cfg, tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(aq, "ENV_FILE", env_file(tmp_path / "repo", f"{VAR}={TOKEN}\n"))
    monkeypatch.setattr(aq, "load_config", lambda: cfg)
    data, clock, seen = tmp_path / "data", [NOW], []
    defaults = dict(aq.ensure.__kwdefaults__)
    monkeypatch.setattr(aq.ensure, "__kwdefaults__", {
        **defaults, "open_fn": server(land_and_sea(), seen=seen), "sleep": lambda s: None, "now": lambda: clock[0]})
    assert aq.main(["ensure", "--data-root", str(data)], env={}) == 0
    assert seen[0].get_header("Authorization") == f"Bearer {TOKEN}"
    failures = (OSError(TOKEN), ValueError(f"Bearer {TOKEN}"),
                urllib.error.HTTPError(f"https://host/?x={TOKEN}", 401, TOKEN, {}, io.BytesIO()))
    for k, error in enumerate(failures):
        clock[0] = f"2027-01-05T00:1{k}:00Z"
        aq.ensure.__kwdefaults__["open_fn"] = failing_at("CHN", error)
        assert aq.main(["ensure", "--data-root", str(data)], env={}) == 2
    runs = capsys.readouterr()
    assert runs.err.count("request failed") == len(failures)
    with pytest.raises(aq.AcquisitionError, match="request failed") as err:
        ensure(cfg, data, now="2027-01-05T00:20:00Z", open_fn=failing_at("BRA", OSError(TOKEN)))
    shown = "".join(traceback.format_exception(err.value)) + repr(err.value)
    out = capsys.readouterr()
    assert TOKEN not in shown + runs.out + runs.err + out.out + out.err
    assert TOKEN.encode() not in written(data)


# ---- fetch: checkpoint and resume (G15-D3) ----------------------------------------------


START = "2026-11-29T12:00:00Z"
NEXT_DAY = "2026-11-30T08:00:00Z"
NINE = [site(1, name="Área de proteção")] + [site(i) for i in range(2, 9)] + [site(9, geometry=None)]
FINAL = "raw_new/wdpa_2026-11/api/ZAF.json.gz"


@pytest.fixture
def blocks(cfg):
    """Two pages per block: nine sites are 5 pages in the blocks 1-2, 3-4 and 5."""
    cfg["api"]["checkpoint_pages"] = 2
    return cfg


def run(cfg, root, open_fn=None, now=START, **flags):
    aq.fetch(cfg, ["ZAF"], root, root / "manifests", {VAR: TOKEN}, open_fn=open_fn or server(NINE),
             sleep=lambda s: None, now=now if callable(now) else lambda: now, **flags)


def pages_of(seen):
    return [int(r.full_url.rsplit("page=", 1)[1]) for r in seen]


def stop_at(page, sites=NINE, error=KeyboardInterrupt):
    """A fake opener that dies when ``page`` is requested."""
    ok = server(sites)

    def open_fn(request, timeout):
        if pages_of([request]) == [page]:
            raise error
        return ok(request, timeout)
    return open_fn


def interrupted(cfg, root, page=5, **flags):
    with pytest.raises(KeyboardInterrupt):
        run(cfg, root, stop_at(page), **flags)


def partial(root, release="2026-11"):
    return root / f"raw_new/wdpa_{release}/api/_partial/ZAF"


def tree(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}


def saved_state(root):
    return json.loads((partial(root) / aq.STATE_FILE).read_text(encoding="utf-8"))


def test_the_streamed_file_has_the_bytes_of_save_download(blocks, tmp_path):
    run(blocks, tmp_path / "new")
    sites, total, headers = aq.fetch_sites(blocks, "ZAF", TOKEN, server(NINE), lambda s: None)
    old = aq.save_download(blocks, tmp_path / "old.json.gz", FINAL, "ZAF", START, sites, total, headers)
    assert (tmp_path / "new" / FINAL).read_bytes() == (tmp_path / "old.json.gz").read_bytes()
    [row] = rows(tmp_path / "new")
    assert row == {**{k: "" for k in aq.MANIFEST_FIELDS}, **{k: str(v) for k, v in old.items()}}
    assert (row["date_basis"], row["release_basis"]) == ("request time", aq.RELEASE_INFERRED)
    assert not partial(tmp_path / "new").parent.exists()


def test_a_checkpoint_has_state_blocks_and_hashes_and_no_token(blocks, tmp_path, capsys):
    interrupted(blocks, tmp_path)
    state = saved_state(tmp_path)
    assert (state["country"], state["started_utc"], state["per_page"]) == ("ZAF", START, 2)
    assert (state["total_announced"], state["last_page"], state["release_month"]) == (9, 4, "2026-11")
    assert [b["file"] for b in state["blocks"]] == ["block_00001-00002.json.gz", "block_00003-00004.json.gz"]
    for block in state["blocks"]:
        assert block["sha256"] == aq.net.sha256_file(partial(tmp_path) / block["file"])
    assert sorted(p.name for p in partial(tmp_path).iterdir()) == [
        "block_00001-00002.json.gz", "block_00003-00004.json.gz", "state.json"]
    assert TOKEN.encode() not in written(tmp_path) and not rows(tmp_path)
    assert "partial files kept in raw_new/wdpa_2026-11/api/_partial/ZAF" in capsys.readouterr().out


@pytest.mark.parametrize("stop, asked", [(5, [1, 4, 5]), (4, [1, 2, 3, 4, 5])])
def test_resume_after_an_interruption_gives_the_same_file_and_row(blocks, tmp_path, stop, asked):
    run(blocks, tmp_path / "whole")
    root = tmp_path / "cut"
    interrupted(blocks, root, page=stop)
    seen = []
    run(blocks, root, server(NINE, seen=seen), now="2026-11-29T18:00:00Z", resume=True)
    assert pages_of(seen) == asked                       # first and last saved page again, then the rest
    assert (root / FINAL).read_bytes() == (tmp_path / "whole" / FINAL).read_bytes()
    assert rows(root) == rows(tmp_path / "whole")        # accessed_utc is still the start of the first run
    assert not partial(root).parent.exists()


def test_a_failed_request_keeps_the_partial_files(blocks, tmp_path):
    with pytest.raises(aq.AcquisitionError, match="OSError"):
        run(blocks, tmp_path, stop_at(5, error=OSError("network down")))
    assert saved_state(tmp_path)["last_page"] == 4


def test_partial_files_need_resume_and_resume_needs_partial_files(blocks, tmp_path):
    seen = []
    with pytest.raises(aq.AcquisitionError, match="no partial download"):
        run(blocks, tmp_path, server(NINE, seen=seen), resume=True)
    interrupted(blocks, tmp_path)
    before = tree(tmp_path)
    for flags in ({}, {"release_month": "2026-10", "release_source": "page"}):
        with pytest.raises(aq.AcquisitionError, match="use --resume"):
            run(blocks, tmp_path, server(NINE, seen=seen), **flags)
    with pytest.raises(aq.AcquisitionError, match="exactly one country"):
        aq.fetch(blocks, ["ZAF", "BRA"], tmp_path, tmp_path / "manifests", {VAR: TOKEN}, resume=True,
                 open_fn=server(NINE, seen=seen))
    assert not seen and tree(tmp_path) == before


def test_resume_on_another_utc_day_is_refused_without_the_flag(blocks, tmp_path):
    interrupted(blocks, tmp_path)
    before, seen = tree(tmp_path), []
    with pytest.raises(aq.AcquisitionError, match="--allow-day-change"):
        run(blocks, tmp_path, server(NINE, seen=seen), now=NEXT_DAY, resume=True)
    assert not seen and tree(tmp_path) == before


def test_allow_day_change_is_recorded_in_date_basis(blocks, tmp_path):
    interrupted(blocks, tmp_path)
    run(blocks, tmp_path, now=NEXT_DAY, resume=True, allow_day_change=True)
    [row] = rows(tmp_path)
    assert (row["accessed_utc"], row["release_month"]) == (START, "2026-11")
    assert row["date_basis"] == ("request time of the first page; --allow-day-change: pages requested on "
                                 "2026-11-29, 2026-11-30; resumed on 2026-11-30")


def test_the_resumed_day_is_remembered_across_a_second_interruption(blocks, tmp_path):
    interrupted(blocks, tmp_path, page=3)
    with pytest.raises(KeyboardInterrupt):
        run(blocks, tmp_path, stop_at(5), now=NEXT_DAY, resume=True, allow_day_change=True)
    assert saved_state(tmp_path)["resumed_days_utc"] == ["2026-11-30"]
    run(blocks, tmp_path, now=NEXT_DAY, resume=True, allow_day_change=True)
    assert rows(tmp_path)[0]["date_basis"].endswith("2026-11-29, 2026-11-30; resumed on 2026-11-30")


def clock_changing_at(page, later):
    """An opener and a clock: from ``page`` on, the time is ``later``."""
    clock, seen, ok = [START], [], server(NINE)

    def open_fn(request, timeout):
        seen.append(request)
        if pages_of([request])[0] >= page:
            clock[0] = later
        return ok(request, timeout)
    return open_fn, lambda: clock[0], seen


def test_a_day_change_during_the_run_stops_at_once_and_keeps_the_blocks(blocks, tmp_path):
    open_fn, now, seen = clock_changing_at(4, NEXT_DAY)
    with pytest.raises(aq.AcquisitionError, match="changed during the download"):
        run(blocks, tmp_path, open_fn, now=now)
    assert pages_of(seen) == [1, 2, 3, 4] and saved_state(tmp_path)["last_page"] == 2 and not rows(tmp_path)


def test_a_day_change_during_the_run_with_the_flag_is_recorded(blocks, tmp_path):
    open_fn, now, _ = clock_changing_at(4, NEXT_DAY)
    run(blocks, tmp_path, open_fn, now=now, allow_day_change=True)
    assert rows(tmp_path)[0]["date_basis"].endswith("pages requested on 2026-11-29, 2026-11-30")


def test_another_month_is_refused_even_with_the_flag(blocks, tmp_path):
    open_fn, now, _ = clock_changing_at(4, "2026-12-01T00:00:01Z")
    with pytest.raises(aq.AcquisitionError, match="month \\(UTC\\) changed"):
        run(blocks, tmp_path, open_fn, now=now, allow_day_change=True)
    before, seen = tree(tmp_path), []
    with pytest.raises(aq.AcquisitionError, match="refused even with --allow-day-change"):
        run(blocks, tmp_path, server(NINE, seen=seen), now="2026-12-01T00:00:01Z", resume=True,
            allow_day_change=True)
    assert not seen and tree(tmp_path) == before and not rows(tmp_path)


def swapped(i, j):
    out = list(NINE)
    out[i], out[j] = out[j], out[i]
    return out


@pytest.mark.parametrize("sites, message", [
    ([*NINE, site(10)], "total_count changed from 9 to 10"),
    (swapped(0, 1), "page 1 differs"),                       # order on the first page
    (swapped(6, 7), "page 4 differs"),                       # order on the last saved page
    ([site(20), *NINE[:-1]], "page 1 differs"),              # same total, shifted
])
def test_resume_refuses_a_changed_pagination(blocks, tmp_path, sites, message):
    interrupted(blocks, tmp_path)
    before = tree(tmp_path)
    with pytest.raises(aq.AcquisitionError, match=message):
        run(blocks, tmp_path, server(sites), resume=True)
    assert tree(tmp_path) == before


def test_an_id_repeated_across_blocks_stops_at_that_page(blocks, tmp_path):
    sites, seen = [*NINE[:6], NINE[2], *NINE[7:]], []
    with pytest.raises(aq.AcquisitionError, match="page 4/5 repeats site id\\(s\\) \\[3\\]"):
        run(blocks, tmp_path, server(sites, seen=seen))
    assert pages_of(seen) == [1, 2, 3, 4] and saved_state(tmp_path)["last_page"] == 2 and not rows(tmp_path)


@pytest.mark.parametrize("damage, message", [
    ("block", "differs from its saved hash"),
    ("missing", "differs from its saved hash"),
    ("per_page", "differs from the configuration in \\['url', 'per_page'\\]"),
    ("state", "unreadable"),
])
def test_resume_refuses_damaged_partial_files_before_any_request(blocks, tmp_path, damage, message):
    interrupted(blocks, tmp_path)
    block = partial(tmp_path) / "block_00003-00004.json.gz"
    if damage == "block":
        block.write_bytes(block.read_bytes()[:-3])
    elif damage == "missing":
        block.unlink()
    elif damage == "per_page":
        blocks["api"]["per_page"] = 3
    else:
        (partial(tmp_path) / aq.STATE_FILE).write_bytes(b"{")
    before, seen = tree(tmp_path), []
    with pytest.raises(aq.AcquisitionError, match=message):
        run(blocks, tmp_path, server(NINE, seen=seen), resume=True)
    assert not seen and tree(tmp_path) == before


def test_a_failed_manifest_keeps_the_partial_files_and_resume_does_not_download_again(blocks, tmp_path, monkeypatch):
    def refuse(*args):
        raise PermissionError("locked")

    with monkeypatch.context() as m:
        m.setattr(aq, "write_manifest", refuse)
        with pytest.raises(PermissionError):
            run(blocks, tmp_path)
    assert saved_state(tmp_path)["last_page"] == 5 and (tmp_path / FINAL).is_file() and not rows(tmp_path)
    with pytest.raises(aq.AcquisitionError, match="unverified cache"):
        run(blocks, tmp_path, resume=True)
    (tmp_path / FINAL).unlink()
    seen = []
    run(blocks, tmp_path, server(NINE, seen=seen), resume=True)
    assert pages_of(seen) == [1, 5] and len(rows(tmp_path)) == 1 and not partial(tmp_path).exists()


def test_partial_files_stay_when_the_saved_result_does_not_check(blocks, tmp_path, monkeypatch):
    real = aq.assemble

    def wrong_content(*args):
        row, _ = real(*args)
        return row, "0" * 64

    monkeypatch.setattr(aq, "assemble", wrong_content)
    with pytest.raises(aq.AcquisitionError, match="differs from what was assembled"):
        run(blocks, tmp_path)
    assert saved_state(tmp_path)["last_page"] == 5
    seen = []
    run(blocks, tmp_path, server(NINE, seen=seen))            # already fetched: reported, not removed
    assert not seen and partial(tmp_path).is_dir()


def test_declared_release_month_goes_to_the_paths_and_the_manifest(blocks, tmp_path):
    declared = {"release_month": "2026-11", "release_source": "site page, read by the owner"}
    now = "2026-12-01T09:00:00Z"
    interrupted(blocks, tmp_path, now=now, **declared)
    assert partial(tmp_path).is_dir() and not partial(tmp_path, "2026-12").exists()
    before, seen = tree(tmp_path), []
    for flags in ({}, {**declared, "release_month": "2026-12"}, {**declared, "release_source": "another"}):
        with pytest.raises(aq.AcquisitionError, match="release differs from the saved one"):
            run(blocks, tmp_path, server(NINE, seen=seen), now=now, resume=True, **flags)
    assert not seen and tree(tmp_path) == before
    run(blocks, tmp_path, now=now, resume=True, **declared)
    [row] = rows(tmp_path)
    assert (row["release_month"], row["path"], row["accessed_utc"]) == ("2026-11", FINAL, now)
    assert row["release_basis"] == "declared by owner (source: site page, read by the owner)"
    assert row["date_basis"] == "request time"
    with pytest.raises(aq.AcquisitionError, match="--release-month says 2026-12"):
        run(blocks, tmp_path, now=now, **{**declared, "release_month": "2026-12"})


def test_a_resume_cannot_declare_a_release_that_the_first_run_inferred(blocks, tmp_path):
    interrupted(blocks, tmp_path)
    with pytest.raises(aq.AcquisitionError, match="release differs from the saved one"):
        run(blocks, tmp_path, resume=True, release_month="2026-11", release_source="page")


@pytest.mark.parametrize("flags, message", [
    ({"release_month": "2026-11"}, "must be given together"),
    ({"release_source": "page"}, "must be given together"),
    ({"release_month": "Nov2026", "release_source": "page"}, "must be YYYY-MM"),
    ({"release_month": "2026-11", "release_source": "  "}, "one line of text"),
    ({"release_month": "2026-11", "release_source": "a\nb"}, "one line of text"),
    ({"release_month": "2026-11", "release_source": f"page {TOKEN}"}, "without the credential"),
])
def test_bad_release_arguments_send_nothing_and_write_nothing(blocks, tmp_path, flags, message):
    seen = []
    with pytest.raises(aq.AcquisitionError, match=message) as err:
        run(blocks, tmp_path, server(NINE, seen=seen), **flags)
    assert TOKEN not in str(err.value) and not seen and not list(tmp_path.rglob("*"))


def test_command_line_passes_the_checkpoint_flags(blocks, tmp_path, monkeypatch):
    monkeypatch.setattr(aq, "load_config", lambda: blocks)
    clock, opener = [START], [stop_at(5)]
    monkeypatch.setattr(aq.fetch, "__defaults__",
                        (lambda r, t: opener[0](r, t), lambda s: None, lambda: clock[0]))
    args = ["fetch", "--countries", "ZAF", "--data-root", str(tmp_path),
            "--release-month", "2026-11", "--release-source", "site page"]
    with pytest.raises(KeyboardInterrupt):
        aq.main(args, env={VAR: TOKEN})
    clock[0], opener[0] = NEXT_DAY, server(NINE)
    assert aq.main([*args, "--resume"], env={VAR: TOKEN}) == 2
    assert aq.main([*args, "--resume", "--allow-day-change"], env={VAR: TOKEN}) == 0
    assert rows(tmp_path)[0]["release_basis"] == "declared by owner (source: site page)"


# ---- low-memory mode (G15-D3) ------------------------------------------------------------


def probe(free=4.0, commit=0.2):
    """Fake memory counters, in GB, so that no test depends on the machine."""
    return lambda: {"free": int(free * lm.GIB), "peak_working_set": int(commit * lm.GIB),
                    "peak_commit": int(commit * lm.GIB)}


def low(cfg, root, command, batch=3, **kwargs):
    kwargs.setdefault("probe", probe())
    return lm.LowMemory(cfg, root, command, "ZAF", batch_features=batch, **kwargs)


def mixed_case(cfg, root):
    """Polygons, parcels over two layers, points, every kind of exception and a bad geometry."""
    area = aq_area(square(1))
    points = {**{i: ZIP_POINTS[i] for i in range(201, 211)}, 7: Point(27.05, -29.95), 221: Point(61, -30)}
    shapes = {**MANY, 220: square(1), 121: square(121)}
    realms = {i: "Marine" if i > 90 else "Terrestrial" for i in [*shapes, *points]}
    zip_path = make_zip(root / "in", shapes, gis_area=area, points=points, realms=realms)
    api = [site(i, gis_area=str(area), realm={"name": realms[i]}) for i in MANY]
    other_gis_area(5)(api)
    api[2] = site(3, geometry=None, gis_area=str(area))
    api[5] = site(6, geojson={"geometry": {"type": "Polygon", "coordinates": [[[25, -30], [25.1, -30]]]}},
                  gis_area=str(area))
    api[8] = site(9, geometry=square(9, 0.12), gis_area=str(area), name="Área nº 9", designation=None)
    api[9] = site(10, geometry=GeometryCollection([square(10), LineString([(31, -30), (32, -29)])]),
                  gis_area=str(area))
    api += [api_point(i) for i in range(201, 211)]
    api += [site(220, geometry=Point(40.22, -30), gis_area=None), api_point(221), site(500, geometry=square(1))]
    fetch(cfg, root, open_fn=server(api))
    return zip_path


def without_allowed_differences(result):
    """The report without the union figures and the block of the mode."""
    out = json.loads(json.dumps(result))
    out.pop("execution", None)
    for scope in ("all_realms", "land"):
        out["area_figures"][scope].pop("union", None)
    return out


@pytest.mark.parametrize("batch", [1, 3, 500])
def test_low_memory_register_and_verify_equal_the_normal_mode(cfg, tmp_path, capsys, batch):
    cfg["low_memory"]["stream_chunk_bytes"] = 64
    path = mixed_case(cfg, tmp_path)
    manifests, other = tmp_path / "manifests", tmp_path / "other"
    normal = aq.register(cfg, path, "ZAF", "2026-11", tmp_path, manifests, "2026-11-30")
    held = aq.register(cfg, path, "ZAF", "2026-11", tmp_path, other, "2026-11-30",
                       low(cfg, tmp_path, "register", batch))
    execution = held.pop("execution")
    assert held == normal and (manifests / aq.ZIP_MANIFEST).read_bytes() == (other / aq.ZIP_MANIFEST).read_bytes()
    assert execution["mode"] == "low_memory" and execution["batch_features"] == batch
    assert execution["informative"]["not_available"] == "column absent"

    expected = aq.verify(cfg, "ZAF", tmp_path, manifests, tmp_path / "a")
    capsys.readouterr()
    got = aq.verify(cfg, "ZAF", tmp_path, manifests, tmp_path / "b", low(cfg, tmp_path, "verify", batch))
    out = capsys.readouterr().out
    assert without_allowed_differences(got) == without_allowed_differences(expected)
    for scope in ("all_realms", "land"):
        assert got["area_figures"][scope]["union"] == {"not_computed": "report-only figure not computed"}
        assert "rel" in expected["area_figures"][scope]["union"]
    assert "report-only figure not computed (union)" in out and "low-memory peaks" in out
    saved = json.loads((tmp_path / "b" / "wdpa_verify_ZAF_2026-11.json").read_text(encoding="utf-8"))
    assert saved == json.loads(json.dumps(got)) and saved["execution"]["peak_commit_mb"] > 0
    # the case holds what it claims to hold
    assert expected["exceptions"]["only_api"] == [500] and 121 in expected["exceptions"]["only_zip"]
    reasons = expected["exceptions"]["count_by_reason"]
    assert all(reasons[k] for k in ("gis_area", "area", "vertex", "point_one_side"))
    assert expected["unverified"]["site_ids"] == [6]
    assert expected["area_not_applicable"]["matched_points_on_both_sides"]
    assert expected["report_only"]["api_without_geometry"] == [3]
    assert expected["report_only"]["non_polygon_parts"]["api"]["lines"] == 1
    assert not (tmp_path / "interim" / "wdpa_lowmem").exists()     # temporary files removed after success


def test_the_sites_on_disk_equal_the_grouping_in_memory(cfg, tmp_path):
    """Parcels of one site, in several batches: same sums, values, realms, errors and geometry order."""
    base = {"name": "a", "designation": "d", "legal_status": "s", "iucn_category": "c", "site_type": "PA"}
    records = [
        {**base, "site_id": 1, "gis_area": 0.1, "geometry": square(1), "geometry_error": None, "realm": "Marine"},
        {**base, "site_id": 2, "gis_area": None, "geometry": Point(1, 2), "geometry_error": None, "realm": None},
        {**base, "site_id": 1, "gis_area": 0.2, "geometry": None, "geometry_error": {"message": "x"},
         "realm": "Terrestrial"},
        {**base, "site_id": 1, "name": "b", "gis_area": 0.3, "geometry": Point(3, 4, 5), "geometry_error": None,
         "realm": "Marine"},
    ]
    with low(cfg, tmp_path, "verify") as run:
        store = run.store("zip")
        for r in records:
            store.add([r])
        expected = aq.by_site(records)
        assert list(store) == list(expected) and len(store) == 2 and 1 in store and 3 not in store
        for i, want in expected.items():
            got = store[i]
            assert {**got, "geometries": list(got["geometries"])} == want
            assert bool(got["geometries"]) == bool(want["geometries"])
        with pytest.raises(KeyError):
            store[3]


def test_low_memory_counts_the_informative_column_without_a_check(cfg, tmp_path):
    cfg["low_memory"]["informative_column"] = "DESIG"     # present in the synthetic layers
    area = aq_area(square(1))
    path = make_zip(tmp_path / "in", SHAPES, gis_area=area, points={7: Point(25, -25)})
    report = aq.register(cfg, path, "ZAF", "2026-11", tmp_path, tmp_path / "manifests", "2026-11-30",
                         low(cfg, tmp_path, "register"))
    assert report["execution"]["informative"]["features_with_value"] == 5
    assert report["execution"]["informative"]["features_differing_from_designation"] == 0
    api = [site(1, designation={"name": "Other"}, gis_area=str(area))]
    api += [site(i, gis_area=str(area)) for i in (2, 3, 4)]
    api.append(site(7, geometry=Point(25, -25), gis_area=None))
    fetch(cfg, tmp_path, open_fn=server(api))
    result = aq.verify(cfg, "ZAF", tmp_path, tmp_path / "manifests", mode=low(cfg, tmp_path, "verify"))
    informative = result["execution"]["informative"]
    assert (informative["matched_sites"], informative["api_designation_not_among_zip_values"]) == (5, 1)
    assert [c["name"] for c in result["checks"]] == [
        "download_complete", "total_geometric_area_rel", "untreated_geometry_errors", "ids_one_side_fraction",
        "outlier_sites_fraction"]


def test_low_memory_aborts_before_opening_data_without_free_memory(cfg, tmp_path, monkeypatch):
    path = make_zip(tmp_path / "in", SHAPES)

    def opened(*args, **kwargs):
        raise AssertionError("data was opened")

    monkeypatch.setattr(aq.net, "sha256_file", opened)
    monkeypatch.setattr(aq, "read_site_zip", opened)
    with pytest.raises(aq.AcquisitionError, match=r"free memory is 0.70 GB, below the 0.8 GB"):
        aq.register(cfg, path, "ZAF", "2026-11", tmp_path, tmp_path / "manifests", "2026-11-30",
                    low(cfg, tmp_path, "register", probe=probe(free=0.7)))
    assert not (tmp_path / "manifests").exists() and not (tmp_path / "interim").exists()


def rising(after, high=1.5):
    """Counters whose peak commit passes the limit after ``after`` readings."""
    calls = []

    def read():
        calls.append(1)
        return probe(commit=high if len(calls) > after else 0.2)()
    return read


@pytest.mark.parametrize("command", ["register", "verify"])
@pytest.mark.parametrize("moment", ["early", "before the report"])
def test_low_memory_stops_at_the_commit_limit_without_a_report_and_keeps_the_files(cfg, tmp_path, command, moment):
    area = aq_area(square(1))
    path = make_zip(tmp_path / "in", SHAPES, gis_area=area)
    fetch(cfg, tmp_path, open_fn=server([site(i, gis_area=str(area)) for i in SHAPES]))
    if command == "verify":
        register(cfg, tmp_path, path)

    def run(manifests, mode):
        if command == "verify":
            return aq.verify(cfg, "ZAF", tmp_path, tmp_path / "manifests", tmp_path / manifests, mode)
        return aq.register(cfg, path, "ZAF", "2026-11", tmp_path, tmp_path / manifests, "2026-11-30", mode)

    readings = []
    run("counted", low(cfg, tmp_path, command, 1, probe=lambda: readings.append(1) or probe()()))
    # the last reading is that of the exit, and the one before it that of the check before the write
    after = 2 if moment == "early" else len(readings) - 2
    mode = low(cfg, tmp_path, command, 1, probe=rising(after))
    with pytest.raises(aq.AcquisitionError, match="above the limit of 1.0 GB; no report was written"):
        run("stopped", mode)
    assert not (tmp_path / "stopped").exists()
    assert mode.folder.is_dir() and any(mode.folder.iterdir())


def test_low_memory_keeps_the_temporary_files_when_the_zip_is_refused(cfg, tmp_path):
    path = make_zip(tmp_path / "in", SHAPES, drop=".dbf")
    mode = low(cfg, tmp_path, "register")
    with pytest.raises(aq.AcquisitionError, match="lacks \\['dbf'\\]"):
        aq.register(cfg, path, "ZAF", "2026-11", tmp_path, tmp_path / "manifests", "2026-11-30", mode)
    assert any(mode.folder.iterdir()) and not (tmp_path / "manifests").exists()


@pytest.mark.parametrize("chunk", [1, 7, 4096])
def test_the_incremental_reader_equals_the_whole_document(tmp_path, chunk):
    doc = {"accessed_utc": NOW, "headers": {"Warning": ['299 "x"']}, "sites": [
        {"site_id": i, "name": 'Ñ, "sites": [ ] }', "gis_area": 1.5e-7, "n": None, "t": True,
         "geometry": {"type": "Point", "coordinates": [i + 0.125, -30]}} for i in range(5)],
        "total_count": 12345678, "url": "https://host/", "without_geometry": 0}
    for k, value in enumerate((doc, {**doc, "sites": []})):
        path = tmp_path / f"{k}.json.gz"
        path.write_bytes(gzip.compress(json.dumps(value, ensure_ascii=False, indent=k or None).encode()))
        header = {}
        sites = list(lm.stream_download(path, header, chunk))
        assert sites == value["sites"]
        assert {**header, "sites": sites} == aq.load_download(path)


@pytest.mark.parametrize("text", ['{"sites": [{"site_id": 1}', '{"sites": []} x', '{"total_count": 1}', "[]"])
def test_the_incremental_reader_refuses_a_broken_document(tmp_path, text):
    path = tmp_path / "bad.json.gz"
    path.write_bytes(gzip.compress(text.encode()))
    with pytest.raises(aq.AcquisitionError, match="download"):
        list(lm.stream_download(path, {}, 4))


def test_low_memory_from_the_command_line(cfg, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(lm, "memory_probe", probe())
    monkeypatch.setattr(aq, "load_config", lambda: cfg)
    area = aq_area(square(1))
    path = make_zip(tmp_path / "in", SHAPES, gis_area=area)
    fetch(cfg, tmp_path, open_fn=server([site(i, gis_area=str(area)) for i in SHAPES]))
    data = ["--data-root", str(tmp_path)]
    register_args = ["register", "--zip", str(path), "--country", "ZAF", "--release", "2026-11",
                     "--downloaded-on", "2026-11-30", *data]
    assert aq.main([*register_args, "--low-memory", "--batch-features", "2"], env={}) == 0
    verify_args = ["verify", "--country", "ZAF", *data]
    assert aq.main([*verify_args, "--low-memory", "--max-commit-gb", "0.5"], env={}) == 0
    saved = json.loads((tmp_path / "manifests" / "wdpa_verify_ZAF_2026-11.json").read_text(encoding="utf-8"))
    assert saved["result"] == aq.PASSED and saved["execution"]["max_commit_gb"] == 0.5
    capsys.readouterr()
    assert aq.main([*register_args, "--batch-features", "2"], env={}) == 2
    assert aq.main([*verify_args, "--low-memory", "--max-commit-gb", "0.1"], env={}) == 2
    err = capsys.readouterr().err
    assert "go with --low-memory" in err and "above the limit of 0.1 GB" in err


def test_the_memory_limits_come_from_the_configuration():
    configured = aq.load_config()["low_memory"]
    assert configured["min_free_gb"]["central"] == 0.8 and configured["max_commit_gb"]["central"] == 1.0


@pytest.mark.skipif(sys.platform != "win32", reason="the counters of Windows")
def test_the_memory_counters_are_read():
    seen = lm.memory_probe()
    assert seen["peak_working_set"] > 0 and seen["peak_commit"] > 0 and seen["free"] > 0
    for _ in range(3000):     # one reading per site: it must not keep memory (it kept 15 KB, 44 MB here)
        last = lm.memory_probe()
    assert last["peak_commit"] - seen["peak_commit"] < 10 * lm.MIB
