"""WDPA acquisition: ``python -m gfb.acquisition.acquire {fetch,register,verify}``.

``fetch`` downloads a country from the Protected Planet API, ``register`` validates a zip downloaded
by hand from the site (no network, no token) and ``verify`` compares the two for one country.

The token is read only from the variable named in ``config/acquisition.yaml``, taken from the process
environment or else from the ``.env`` file of the repository root. It travels only in the
``Authorization: Bearer`` header, and is never printed, written or placed in an error message.
Data and manifests are written outside the repository. Manifest paths are relative to the data root.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import http.client
import io
import json
import math
import os
import re
import statistics
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from collections import Counter
from collections.abc import Callable, Mapping
from datetime import UTC, date, datetime
from pathlib import Path

import yaml

from gfb.acquisition import http as net
from gfb.core.config import load_settings, read_dotenv

REPO = Path(__file__).resolve().parents[3]
ENV_FILE = REPO / ".env"
POLYGONAL = ("Polygon", "MultiPolygon")
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
MANIFEST_FIELDS = [
    "country", "url", "release_month", "release_basis", "accessed_utc", "date_basis",
    "total_announced", "total_obtained", "without_geometry", "bytes", "sha256", "license", "path",
]
API_MANIFEST = "wdpa_api_manifest.csv"
ZIP_MANIFEST = "wdpa_zip_manifest.csv"
RELEASE_INFERRED = "[inferred from the download day; the API does not state it]"
RELEASE_DECLARED = "declared by the owner; confirm on the site page"
RETRYABLE = {429, 500, 502, 503, 504}


class AcquisitionError(Exception):
    pass


class GeometryError(Exception):
    """A geometry that cannot be used; ``info`` holds its type and the error message."""

    def __init__(self, geometry_type: str, message: str):
        super().__init__(f"{geometry_type}: {message}")
        self.info = {"geometry_type": geometry_type, "message": message[:300]}


def load_config(path: Path = REPO / "config" / "acquisition.yaml") -> dict:
    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))["wdpa"]


def _say(msg: str) -> None:
    print(msg, flush=True)


# --------------------------------------------------------------------------------------
# Manifest
# --------------------------------------------------------------------------------------


def read_manifest(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def add_row(path: Path, row: dict) -> None:
    rows = read_manifest(path) + [row]
    out = io.StringIO(newline="")
    w = csv.DictWriter(out, fieldnames=MANIFEST_FIELDS, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    net.atomic_write_bytes(path, out.getvalue().encode("utf-8"))


def check_same_date(rows: list[dict], country: str, release: str, day: str) -> None:
    """All countries of a manifest share the download day (UTC) and the release month."""
    for r in rows:
        if r["country"] != country and (r["accessed_utc"][:10] != day or r["release_month"] != release):
            raise AcquisitionError(
                f"mixed dates: {r['country']} has day {r['accessed_utc'][:10]} and release {r['release_month']}, "
                f"{country} has day {day} and release {release}; the countries must share both"
            )


def verified_file(root: Path, row: dict) -> Path:
    path = root / row["path"]
    if not path.is_file() or net.sha256_file(path) != row["sha256"]:
        raise AcquisitionError(f"{row['country']}: file {row['path']} is missing or differs from its manifest hash")
    return path


def only_row(rows: list[dict], country: str, name: str) -> dict:
    found = [r for r in rows if r["country"] == country]
    if len(found) != 1:
        raise AcquisitionError(f"{name}: expected one row for {country}, found {len(found)}")
    return found[0]


# --------------------------------------------------------------------------------------
# fetch
# --------------------------------------------------------------------------------------


def read_env_file(path: Path, name: str) -> str:
    """The value of one variable of a ``.env`` file; a failure reports only the exception type."""
    failure = None
    try:
        values = read_dotenv(path)
    except (OSError, UnicodeError) as exc:
        failure = type(exc).__name__
    # raised outside the except block: the original exception may hold the content of the file
    if failure:
        raise AcquisitionError(f"{path.name} could not be read ({failure})")
    return values.get(name) or values.get(f"\ufeff{name}") or ""


def read_token(env: Mapping[str, str], name: str, env_file: Path | None = None) -> str:
    """The environment variable has priority over the same name in ``env_file``."""
    token = (env.get(name) or "").strip()
    if not token and env_file is not None:
        token = read_env_file(env_file, name).strip()
    if not token:
        raise AcquisitionError(f"environment variable {name} is not set (environment or .env)")
    if not re.fullmatch(r"[\x21-\x7e]+", token):
        raise AcquisitionError(f"environment variable {name} has spaces or non-ASCII characters")
    return token


def open_no_redirect(request: urllib.request.Request, timeout: float):
    """A redirect is an error: the credential must not follow it."""
    net.validate_url(request.full_url)
    return urllib.request.build_opener(net._NoRedirectHandler()).open(request, timeout=timeout)


def page_url(api: dict, iso3: str, page: int | None = None) -> str:
    query = {"country": iso3, **api["query"], "per_page": api["per_page"]}
    if page is not None:
        query["page"] = page
    return f"{api['base_url']}?{urllib.parse.urlencode(query)}"


def get_page(url: str, token: str, api: dict, open_fn: Callable, sleep: Callable) -> tuple[bytes, dict]:
    """One request with finite retries. Failures report only the status or the exception type."""
    body, headers, failure = None, {}, "no attempt made"
    for attempt in range(1, api["retries"] + 1):
        request = urllib.request.Request(url, headers={"User-Agent": net.UA, "Accept": "application/json"})
        request.add_unredirected_header("Authorization", f"Bearer {token}")
        wait = api["backoff_s"] * 2 ** (attempt - 1)
        try:
            with open_fn(request, api["timeout_s"]) as response:
                body = response.read(api["max_page_bytes"] + 1)
                headers = {h: response.headers.get(h) for h in api["kept_headers"] if response.headers.get(h)}
            break
        except urllib.error.HTTPError as exc:
            failure, retry = f"HTTP {exc.code}", exc.code in RETRYABLE
            after = str((exc.headers or {}).get("Retry-After", ""))
            if after.isdigit():
                wait = int(after)
                retry = retry and wait <= api["max_retry_after_s"]
            exc.close()
        except Exception as exc:  # noqa: BLE001 (the message may repeat request data: keep only the type)
            failure = type(exc).__name__
            retry = isinstance(exc, (OSError, http.client.HTTPException))
        if not retry or attempt == api["retries"]:
            break
        _say(f"  attempt {attempt}/{api['retries']} failed ({failure}); retrying in {wait:g}s")
        sleep(wait)
    # raised outside the except blocks, so that no original exception is chained to this one
    if body is None:
        raise AcquisitionError(f"request failed: {failure}")
    if len(body) > api["max_page_bytes"]:
        raise AcquisitionError("page exceeds the size limit")
    if token.encode() in body or any(token in v for v in headers.values()):
        raise AcquisitionError("the response repeats the credential; nothing was written")
    return body, headers


def parse_page(body: bytes, page: int) -> tuple[list, int]:
    try:
        data = json.loads(body)
    except ValueError:
        data = None
    if not isinstance(data, dict):
        raise AcquisitionError(f"page {page}: the answer is not a JSON object")
    sites, paging = data.get("protected_areas"), data.get("pagination")
    if not isinstance(sites, list):
        raise AcquisitionError(f"page {page}: the answer has no list 'protected_areas'")
    if not isinstance(paging, dict) or not isinstance(paging.get("total_count"), int):
        raise AcquisitionError(f"page {page}: the answer has no 'pagination.total_count'")
    return sites, paging["total_count"]


def keep_site(site: dict, api: dict) -> dict:
    missing = [k for k in [*api["fields"], "geojson"] if k not in site]
    if missing:
        raise AcquisitionError(f"a site lacks the keys {missing}")
    if not isinstance(site["site_id"], int):
        raise AcquisitionError("a site has a non-integer site_id")
    out = {k: site[k] for k in api["fields"]}
    out.update({k: site[k] for k in api["optional_fields"] if k in site})
    out["geometry"] = (site["geojson"] or {}).get("geometry") or None
    return out


def fetch_sites(cfg: dict, iso3: str, token: str, open_fn: Callable, sleep: Callable) -> tuple[list, int, dict]:
    """All sites of a country. Every page must be full and the unique ids must equal the announced total."""
    api = cfg["api"]
    per = api["per_page"]
    sites: list[dict] = []
    headers: dict[str, list] = {}
    total, page, pages, start = None, 1, 1, time.monotonic()
    while page <= pages:
        body, head = get_page(page_url(api, iso3, page), token, api, open_fn, sleep)
        batch, count = parse_page(body, page)
        if total is None:
            total = count
            if total < 1:
                raise AcquisitionError(f"{iso3}: the API announces {total} sites")
            pages = math.ceil(total / per)
        elif count != total:
            raise AcquisitionError(f"{iso3}: total_count changed from {total} to {count} at page {page}")
        expected = per if page < pages else total - per * (pages - 1)
        if len(batch) != expected:
            raise AcquisitionError(f"{iso3}: page {page}/{pages} has {len(batch)} sites, expected {expected}")
        sites += [keep_site(s, api) for s in batch]
        for name, value in head.items():
            if value not in headers.setdefault(name, []):
                headers[name].append(value)
        eta = (time.monotonic() - start) / page * (pages - page)
        _say(f"  {iso3} page {page}/{pages}, {len(sites)}/{total} sites, about {eta:.0f}s left")
        page += 1
        if page <= pages:
            sleep(api["min_interval_s"])
    unique = len({s["site_id"] for s in sites})
    if unique != total:
        raise AcquisitionError(f"{iso3}: {unique} unique site ids against {total} announced")
    return sites, total, headers


def fetch(cfg: dict, countries: list[str], root: Path, manifest_dir: Path, env: Mapping[str, str],
          open_fn: Callable = open_no_redirect, sleep: Callable = time.sleep, now: Callable = net.utc_now, *,
          env_file: Path | None = None) -> None:
    token = read_token(env, cfg["api"]["token_env"], env_file)
    manifest = manifest_dir / API_MANIFEST
    for iso3 in countries:
        rows = read_manifest(manifest)
        started = now()
        day, release = started[:10], started[:7]
        if any(r["country"] == iso3 for r in rows):
            row = only_row(rows, iso3, API_MANIFEST)
            verified_file(root, row)
            check_same_date(rows, iso3, row["release_month"], row["accessed_utc"][:10])
            _say(f"{iso3}: already fetched on {row['accessed_utc'][:10]}, hash verified")
            continue
        check_same_date(rows, iso3, release, day)
        rel = f"{cfg['raw_subdir']}/wdpa_{release}/api/{iso3}.json.gz"
        dest = root / rel
        if dest.exists():
            raise AcquisitionError(f"{rel} exists without a manifest row (unverified cache); remove it first")
        sites, total, headers = fetch_sites(cfg, iso3, token, open_fn, sleep)
        if now()[:10] != day:
            raise AcquisitionError(f"{iso3}: the day (UTC) changed during the download; run it again")
        without = sum(s["geometry"] is None for s in sites)
        url = page_url(cfg["api"], iso3)
        doc = {"country": iso3, "url": url, "accessed_utc": started, "total_count": total,
               "without_geometry": without, "headers": headers, "sites": sites}
        blob = gzip.compress(json.dumps(doc, ensure_ascii=False, sort_keys=True).encode("utf-8"), mtime=0)
        net.atomic_write_bytes(dest, blob)
        add_row(manifest, {
            "country": iso3, "url": url, "release_month": release, "release_basis": RELEASE_INFERRED,
            "accessed_utc": started, "date_basis": "request time", "total_announced": total,
            "total_obtained": len(sites), "without_geometry": without, "bytes": len(blob),
            "sha256": net.sha256_file(dest), "license": cfg["license"], "path": rel,
        })
        _say(f"{iso3}: {len(sites)}/{total} sites, {without} without geometry, {len(blob) / 1e6:.1f} MB")


# --------------------------------------------------------------------------------------
# Zip from the site
# --------------------------------------------------------------------------------------


def release_tag(release: str) -> str:
    """'2026-11' -> 'Nov2026', the form used in the file names of the provider."""
    m = re.fullmatch(r"(\d{4})-(0[1-9]|1[0-2])", release)
    if not m:
        raise AcquisitionError(f"release month must be YYYY-MM, got {release!r}")
    return MONTHS[int(m.group(2)) - 1] + m.group(1)


def read_layer(shp: Path, zc: dict) -> tuple[list[dict], list[str]]:
    import shapely
    from pyogrio.raw import read
    from pyproj import CRS

    meta, _, wkb, data = read(shp)
    if not meta["crs"] or not CRS.from_user_input(meta["crs"]).equals(
            CRS.from_user_input(zc["crs"]), ignore_axis_order=True):
        raise AcquisitionError(f"{shp.name}: CRS is {meta['crs']}, expected {zc['crs']}")
    fields = [str(f) for f in meta["fields"]]
    missing = [c for c in zc["columns"].values() if c not in fields]
    if missing:
        raise AcquisitionError(f"{shp.name}: columns missing: {missing}")
    columns = {k: data[fields.index(c)].tolist() for k, c in zc["columns"].items()}
    records = []
    for i, blob in enumerate(wkb):
        geometry, error = parse_geometry(shapely.from_wkb, blob, "unreadable WKB")
        records.append({**{k: v[i] for k, v in columns.items()}, "geometry": geometry, "geometry_error": error})
    return records, fields


def parse_geometry(parser: Callable, source, geometry_type: str) -> tuple[object, dict | None]:
    """``(geometry, None)``, or ``(None, error)`` when one geometry cannot be built."""
    from shapely.errors import ShapelyError

    try:
        return parser(source), None
    except (ShapelyError, AttributeError, IndexError, KeyError, TypeError, ValueError) as exc:
        return None, GeometryError(geometry_type, f"{type(exc).__name__}: {exc}").info


def read_site_zip(path: Path, cfg: dict, iso3: str, release: str) -> dict:
    """Validate the nested zip and read every layer. A missing or unexpected part is an error."""
    zc = cfg["zip"]
    tag = release_tag(release)
    try:
        outer = zipfile.ZipFile(path)
    except (OSError, zipfile.BadZipFile) as exc:
        raise AcquisitionError(f"{path.name}: not a readable zip ({type(exc).__name__})") from None
    listing, records, fields, parts = [], [], None, []
    with outer, tempfile.TemporaryDirectory(prefix="gfb_wdpa_") as tmp:
        names = outer.namelist()
        if len(names) != len(set(names)):
            raise AcquisitionError("the zip repeats a member name")
        expected = {zc["part_name"].format(release=tag, iso3=iso3, part=p): p for p in zc["parts"]}
        missing = sorted(set(expected) - set(names))
        if missing:
            raise AcquisitionError(f"expected parts missing: {missing}")
        extra = sorted(n for n in names if n.lower().endswith((".zip", ".shp")) and n not in expected)
        if extra:
            raise AcquisitionError(f"unexpected parts or layers (other country, release or part): {extra}")
        listing += [{"name": i.filename, "bytes": i.file_size} for i in outer.infolist()]
        budget = zc["max_uncompressed_bytes"]
        for name, part in sorted(expected.items(), key=lambda kv: kv[1]):
            budget -= outer.getinfo(name).file_size
            if budget < 0:
                raise AcquisitionError("uncompressed size exceeds the limit")
            try:
                inner = zipfile.ZipFile(io.BytesIO(outer.read(name)))
                sizes = {i.filename: i.file_size for i in inner.infolist()}
            except (zipfile.BadZipFile, OSError) as exc:
                raise AcquisitionError(f"{name}: not a readable zip ({type(exc).__name__})") from None
            listing += [{"name": f"{name}!/{m}", "bytes": n} for m, n in sizes.items()]
            layers = {zc["layer_name"].format(release=tag, iso3=iso3, layer=k): k
                      for k in zc["required_layers"] + zc["optional_layers"]}
            unknown = sorted(m for m in sizes if m.lower().endswith((".shp", ".zip")) and m[:-4] not in layers)
            if unknown:
                raise AcquisitionError(f"{name}: unexpected members {unknown}")
            for base, layer in layers.items():
                present = [s for s in zc["sidecars"] if f"{base}.{s}" in sizes]
                if not present and layer in zc["optional_layers"]:
                    continue
                lacking = sorted(set(zc["sidecars"]) - set(present))
                if lacking:
                    raise AcquisitionError(f"{name}: layer {layer} lacks {lacking}")
                folder = Path(tmp) / f"{part}"
                folder.mkdir(exist_ok=True)
                for s in zc["sidecars"] + zc["optional_sidecars"]:
                    member = f"{base}.{s}"
                    if member in sizes:
                        budget -= sizes[member]
                        if budget < 0:
                            raise AcquisitionError("uncompressed size exceeds the limit")
                        try:
                            (folder / member).write_bytes(inner.read(member))
                        except (zipfile.BadZipFile, OSError) as exc:
                            raise AcquisitionError(f"{name}: {member} unreadable ({type(exc).__name__})") from None
                got, cols = read_layer(folder / f"{base}.shp", zc)
                if fields is not None and cols != fields:
                    raise AcquisitionError(f"{name}: layer {layer} has other columns than the previous layer")
                fields = cols
                records += [{**r, "layer": layer} for r in got]
                parts.append({"part": part, "layer": layer, "features": len(got)})
    if not records:
        raise AcquisitionError("the zip has no features")
    return {"listing": listing, "parts": parts, "fields": fields, "records": records}


def zip_summary(content: dict) -> dict:
    import shapely

    records = content["records"]
    geometries = [r["geometry"] for r in records]
    empty = [g is None or g.is_empty for g in geometries]
    unreadable = sum(bool(r.get("geometry_error")) for r in records)
    vertices = [0 if e else int(shapely.get_num_coordinates(g)) for g, e in zip(geometries, empty, strict=True)]
    biggest = max(range(len(records)), key=vertices.__getitem__)
    return {
        "features": len(records),
        "unique_site_id": len({r["site_id"] for r in records}),
        "features_without_geometry": sum(empty) - unreadable,
        "features_with_geometry_error": unreadable,
        "vertices_total": sum(vertices),
        "vertices_median": statistics.median(vertices),
        "largest_geometry": {"site_id": records[biggest]["site_id"], "vertices": vertices[biggest],
                             "layer": records[biggest]["layer"]},
        "geometry_types": dict(Counter("none" if e else g.geom_type for g, e in zip(geometries, empty, strict=True))),
        "site_type": dict(Counter(str(r["site_type"]) for r in records)),
        "legal_status": dict(Counter(str(r["legal_status"]) for r in records)),
        "parent_iso3": dict(Counter(str(r["parent_iso3"]) for r in records)),
    }


def register(cfg: dict, zip_path: Path, iso3: str, release: str, root: Path, manifest_dir: Path,
             downloaded_on: str | None = None) -> dict:
    zip_path, root = zip_path.resolve(), root.resolve()
    if not zip_path.is_file():
        raise AcquisitionError(f"zip not found: {zip_path.name}")
    if not zip_path.is_relative_to(root):
        raise AcquisitionError(f"{zip_path.name} must be inside the data root (the manifest keeps relative paths)")
    if downloaded_on:
        try:
            accessed = date.fromisoformat(downloaded_on).isoformat()
        except ValueError:
            raise AcquisitionError("--downloaded-on must be YYYY-MM-DD") from None
        basis = "download day declared by the owner"
    else:
        accessed = datetime.fromtimestamp(zip_path.stat().st_mtime, UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        basis = "[inferred from the file modification time]"
    manifest = manifest_dir / ZIP_MANIFEST
    rows = read_manifest(manifest)
    sha = net.sha256_file(zip_path)
    old = [r for r in rows if r["country"] == iso3]
    if old and (old[0]["sha256"] != sha or old[0]["release_month"] != release):
        raise AcquisitionError(f"{iso3} is already registered with another file or release")
    check_same_date(rows, iso3, release, accessed[:10])

    content = read_site_zip(zip_path, cfg, iso3, release)
    summary = zip_summary(content)
    rel = zip_path.relative_to(root).as_posix()
    row = {
        "country": iso3, "url": cfg["country_page"].format(iso3=iso3), "release_month": release,
        "release_basis": RELEASE_DECLARED, "accessed_utc": accessed, "date_basis": basis,
        "total_announced": "", "total_obtained": summary["unique_site_id"],
        "without_geometry": summary["features_without_geometry"], "bytes": zip_path.stat().st_size,
        "sha256": sha, "license": cfg["license"], "path": rel,
    }
    report = {"manifest_row": old[0] if old else row, "release_in_file_names": release_tag(release),
              "parts": content["parts"], "fields": content["fields"], "summary": summary,
              "content": content["listing"]}
    net.atomic_write_bytes(manifest_dir / f"wdpa_zip_{iso3}_{release}.json",
                           json.dumps(report, indent=1, ensure_ascii=False).encode("utf-8"))
    if old:
        _say(f"{iso3}: already registered with the same hash; no new manifest row")
    else:
        add_row(manifest, row)
        _say(f"{iso3}: registered {rel}")
    _say(json.dumps({"parts": content["parts"], "bytes": row["bytes"], "sha256": sha, **summary}, indent=1))
    return report


# --------------------------------------------------------------------------------------
# verify
# --------------------------------------------------------------------------------------


def by_site(records: list[dict]) -> dict[int, dict]:
    """Group features (parcels) by site id: geometries, summed gis_area, attribute values and geometry error."""
    out: dict[int, dict] = {}
    for r in records:
        s = out.setdefault(int(r["site_id"]), {"geometries": [], "gis_area": 0.0, "values": {}, "error": None})
        if r["geometry"] is not None and not r["geometry"].is_empty:
            s["geometries"].append(r["geometry"])
        s["error"] = s["error"] or r.get("geometry_error")
        s["gis_area"] += float(r["gis_area"])
        for k in ("name", "designation", "legal_status", "iucn_category", "site_type"):
            s["values"].setdefault(k, set()).add(r[k])
    return out


def api_records(sites: list[dict]) -> list[dict]:
    from shapely.geometry import shape

    def label(v):
        return v.get("name") if isinstance(v, dict) else v

    records = []
    for s in sites:
        geometry, error = None, None
        if s["geometry"]:
            kind = s["geometry"].get("type") if isinstance(s["geometry"], dict) else None
            geometry, error = parse_geometry(shape, s["geometry"], str(kind))
        records.append({**{k: label(s[k]) for k in
                           ("name", "designation", "legal_status", "iucn_category", "site_type")},
                        "site_id": s["site_id"], "gis_area": s["gis_area"], "geometry": geometry,
                        "geometry_error": error})
    return records


def split_parts(geometry) -> tuple[list, int, int]:
    """The polygonal parts of a geometry (collections opened) and its numbers of points and of lines."""
    polygons, points, lines = [], 0, 0
    pending = [geometry]
    while pending:
        g = pending.pop()
        if g.is_empty:
            continue
        if g.geom_type in POLYGONAL:
            polygons.append(g)
        elif g.geom_type == "Point":
            points += 1
        elif g.geom_type in ("LineString", "LinearRing"):
            lines += 1
        else:
            pending.extend(g.geoms)
    return polygons, points, lines


def repair(polygon) -> tuple[list, bool]:
    """Valid polygons of one polygon by ``make_valid``, or else by ``buffer(0)`` (flagged as True)."""
    import shapely
    from shapely.errors import ShapelyError

    try:
        return split_parts(shapely.make_valid(polygon))[0], False
    except (ShapelyError, ValueError) as exc:
        first = f"make_valid: {exc}"
    try:
        fixed = split_parts(shapely.buffer(polygon, 0))[0]
    except (ShapelyError, ValueError) as exc:
        raise GeometryError(polygon.geom_type, f"{first}; buffer(0): {exc}") from None
    if not fixed:
        raise GeometryError(polygon.geom_type, f"{first}; buffer(0): no polygon left")
    return fixed, True


def polygon_area(polygons: list, to_equal_area) -> tuple[float, bool]:
    """Area in km2 of the union of the polygons, and whether any of them needed ``buffer(0)``."""
    import numpy as np
    import shapely
    from shapely.errors import ShapelyError

    valid, fallback = [], False
    for polygon in polygons:
        fixed, used = repair(polygon)
        valid += fixed
        fallback = fallback or used
    if not valid:
        return 0.0, fallback
    kinds = "+".join(sorted({g.geom_type for g in polygons}))
    try:
        merged = shapely.union_all(valid)
        projected = shapely.transform(merged, lambda c: np.column_stack(to_equal_area.transform(c[:, 0], c[:, 1])))
        area = float(projected.area) / 1e6
    except (ShapelyError, ValueError) as exc:
        raise GeometryError(kinds, f"union or projection: {exc}") from None
    if not math.isfinite(area):
        raise GeometryError(kinds, "the area is not finite")
    return area, fallback


def area_km2(geometries: list, to_equal_area) -> float:
    """Area of the polygonal parts only; points and lines carry none."""
    return polygon_area([p for g in geometries for p in split_parts(g)[0]], to_equal_area)[0]


def measure(site: dict, to_equal_area) -> dict:
    """Parts, area and counts of one site on one side. A bad geometry is returned in ``error``, not raised."""
    import shapely
    from shapely.errors import ShapelyError

    geometries = site["geometries"]
    parts = [split_parts(g) for g in geometries]
    polygons = [p for found, _, _ in parts for p in found]
    out = {
        "types": sorted({g.geom_type for g in geometries}), "polygons": polygons,
        "points": sum(n for _, n, _ in parts), "lines": sum(n for _, _, n in parts),
        "vertices": int(sum(shapely.get_num_coordinates(g) for g in geometries)),
        "rings": 0, "area_km2": None, "fallback": False, "error": site["error"],
    }
    if out["error"] is None:
        try:
            out["area_km2"], out["fallback"] = polygon_area(polygons, to_equal_area)
            out["rings"] = sum(len(shapely.get_parts(g.boundary)) for g in polygons)
        except GeometryError as exc:
            out["error"] = exc.info
        except (ShapelyError, ValueError) as exc:
            out["error"] = GeometryError("+".join(out["types"]), str(exc)).info
    return out


def type_label(measured: dict) -> str:
    if measured["error"] and not measured["types"]:
        return f"{measured['error']['geometry_type']} (unreadable)"
    return "+".join(measured["types"]) or "none"


def describe_sites(ids: list[int], sites: dict[int, dict], measured: dict[int, dict]) -> dict:
    """The listed sites with their attributes, geometry type and area, and counts by both types."""

    def text(i, key):
        return "; ".join(sorted(str(v) for v in sites[i]["values"][key]))

    listed = [{"site_id": i, "name": text(i, "name"), "designation": text(i, "designation"),
               "site_type": text(i, "site_type"), "geometry_type": type_label(measured[i]),
               "area_km2": measured[i]["area_km2"], "gis_area_km2": sites[i]["gis_area"],
               "points": measured[i]["points"], "lines": measured[i]["lines"],
               "geometry_error": measured[i]["error"] is not None} for i in ids]
    return {"count": len(listed), "by_site_type": dict(Counter(s["site_type"] for s in listed)),
            "by_geometry_type": dict(Counter(s["geometry_type"] for s in listed)), "sites": listed}


def max_vertex_distance_m(api_geometries: list, zip_geometries: list, geod) -> float | None:
    """Largest distance from an API vertex to the zip boundary; None without polygons on both sides."""
    import numpy as np
    import shapely

    rings = [line for g in zip_geometries for p in split_parts(g)[0] for line in shapely.get_parts(p.boundary)]
    points = [shapely.get_coordinates(p) for g in api_geometries for p in split_parts(g)[0]]
    if not rings or not points:
        return None
    segments = np.concatenate([np.stack([c[:-1], c[1:]], axis=1)
                               for c in (shapely.get_coordinates(r) for r in rings)])
    vertices = np.concatenate(points)
    # longitudes scaled by the cosine of the mean latitude only to choose the nearest segment
    k = max(math.cos(math.radians(float(segments[:, :, 1].mean()))), 1e-6)
    scale = np.array([k, 1.0])
    lines = shapely.linestrings(segments * scale)
    pts = shapely.points(vertices * scale)
    i, j = shapely.STRtree(lines).query_nearest(pts, all_matches=False)
    nearest = shapely.get_coordinates(shapely.shortest_line(pts[i], lines[j])).reshape(-1, 2, 2)[:, 1] / scale
    v = vertices[i]
    distances = geod.inv(v[:, 0], v[:, 1], nearest[:, 0], nearest[:, 1])[2]
    return float(np.max(distances))


def compare(api: dict[int, dict], site: dict[int, dict], total_api: int, vc: dict) -> dict:
    """Checks of the API against the site zip, with the tolerance level named in ``vc['use']``.

    A site with a geometry error on either side is left out of the geometric checks, is listed as not
    verified and keeps the gate from passing; its ``gis_area`` and attributes are still compared.
    """
    from pyproj import Geod, Transformer
    from shapely.errors import ShapelyError

    use = vc["use"]
    to_equal_area = Transformer.from_crs("EPSG:4326", vc["equal_area_crs"], always_xy=True)
    geod = Geod(ellps="WGS84")
    only_api, only_zip = sorted(set(api) - set(site)), sorted(set(site) - set(api))
    matched = set(api) & set(site)
    if not matched:
        raise AcquisitionError("no site id is present on both sides")
    gis_bad, area_bad, distance_bad = [], [], []
    gis_max = distance_max = 0.0
    sum_api = sum_zip = 0.0
    below, no_distance, ring_diff, vertices = [], [], [], [0, 0]
    attribute_diff = Counter()
    errors: list[dict] = []
    sides = {"api": api, "zip": site}
    measured: dict[str, dict[int, dict]] = {"api": {}, "zip": {}}
    bands = sorted(vc["site_area_rel"], key=lambda b: -b["min_km2"])
    everyone = sorted(set(api) | set(site))
    start = time.monotonic()
    for n, i in enumerate(everyone, 1):
        if n % 200 == 0 or n == len(everyone):
            eta = (time.monotonic() - start) / n * (len(everyone) - n)
            _say(f"  site {n}/{len(everyone)}, about {eta:.0f}s left")
        for side, sites in sides.items():
            if i in sites:
                m = measured[side][i] = measure(sites[i], to_equal_area)
                if m["error"]:
                    errors.append({"site_id": i, "side": side, **m["error"]})
        if i not in matched:
            continue
        a, z = api[i], site[i]
        if a["gis_area"] == z["gis_area"]:
            rel = 0.0
        else:
            rel = abs(a["gis_area"] - z["gis_area"]) / z["gis_area"] if z["gis_area"] else math.inf
        gis_max = max(gis_max, rel)
        if rel > vc["gis_area_rel"][use]:
            gis_bad.append(i)
        for key, values in a["values"].items():
            if not values <= z["values"][key]:
                attribute_diff[key] += 1
        ma, mz = measured["api"][i], measured["zip"][i]
        vertices = [vertices[0] + ma["vertices"], vertices[1] + mz["vertices"]]
        if ma["error"] or mz["error"]:
            continue
        area_a, area_z = ma["area_km2"], mz["area_km2"]
        sum_api, sum_zip = sum_api + area_a, sum_zip + area_z
        if area_z or area_a:
            diff = abs(area_a - area_z) / area_z if area_z else math.inf
            band = next((b for b in bands if z["gis_area"] >= b["min_km2"]), None)
            if band is None:
                below.append(diff)
            elif diff > band[use]:
                area_bad.append(i)
        if ma["rings"] != mz["rings"]:
            ring_diff.append(i)
        try:
            distance = max_vertex_distance_m(ma["polygons"], mz["polygons"], geod)
        except (ShapelyError, ValueError) as exc:
            kinds = "+".join(sorted(set(ma["types"]) | set(mz["types"])))
            errors.append({"site_id": i, "side": "distance",
                           **GeometryError(kinds, f"vertex distance: {exc}").info})
            continue
        if distance is None:
            no_distance.append(i)
        else:
            distance_max = max(distance_max, distance)
            if distance > vc["vertex_distance_m"][use]:
                distance_bad.append(i)
    unverified = sorted({e["site_id"] for e in errors})
    if not sum_zip and not unverified:
        raise AcquisitionError("the matched sites have no polygon area in the zip")

    def check(name, value, limit, beyond=None):
        passed = not beyond if beyond is not None else value <= limit
        passed = bool(passed)
        out = {"name": name, "value": value if math.isfinite(value) else "infinite", "limit": limit,
               "passed": passed}
        if beyond is not None:
            out.update(n_beyond=len(beyond), beyond=beyond)
        return out

    total_rel = abs(total_api - len(site)) / len(site)
    area_rel = abs(sum_api - sum_zip) / sum_zip if sum_zip else math.inf
    checks = [
        check("total_sites_rel", total_rel, vc["total_sites_rel"][use]),
        check("ids_one_side_rel", (len(only_api) + len(only_zip)) / len(site), vc["ids_rel"][use]),
        check("gis_area_rel_per_site", gis_max, vc["gis_area_rel"][use], gis_bad),
        check("total_geometric_area_rel", area_rel, vc["total_area_rel"][use]),
        check("site_geometric_area_rel", len(area_bad), [{"min_km2": b["min_km2"], "max_rel": b[use]}
                                                        for b in bands], area_bad),
        check("vertex_distance_m", distance_max, vc["vertex_distance_m"][use], distance_bad),
    ]
    return {
        "passed": all(c["passed"] for c in checks) and not unverified, "tolerance_level": use, "checks": checks,
        "unverified": {
            "sites": len(unverified), "site_ids": unverified,
            "sites_by_side": {side: len({e["site_id"] for e in errors if e["side"] == side})
                              for side in ("api", "zip", "distance")},
            "geometry_errors": errors,
        },
        "report_only": {
            "sites_zip": len(site), "sites_api": total_api, "matched": len(matched),
            "only_api": only_api, "only_zip": only_zip,
            "one_side": {"api": describe_sites(only_api, api, measured["api"]),
                         "zip": describe_sites(only_zip, site, measured["zip"])},
            "counts": {side: {
                "site_type": dict(Counter("; ".join(sorted(str(v) for v in s["values"]["site_type"]))
                                          for s in sites.values())),
                "geometry_type": dict(Counter(type_label(m) for m in measured[side].values())),
            } for side, sites in sides.items()},
            "non_polygon_parts": {side: {
                "points": sum(m["points"] for m in measured[side].values()),
                "lines": sum(m["lines"] for m in measured[side].values()),
                "sites": sorted(i for i, m in measured[side].items() if m["points"] or m["lines"]),
            } for side in sides},
            "repaired_with_buffer0": {side: sorted(i for i, m in measured[side].items() if m["fallback"])
                                      for side in sides},
            "api_without_geometry": sorted(i for i, s in api.items() if not s["geometries"] and not s["error"]),
            "zip_without_geometry": sorted(i for i, s in site.items() if not s["geometries"] and not s["error"]),
            "area_km2_api": sum_api, "area_km2_zip": sum_zip,
            "small_sites": len(below), "small_sites_max_area_rel": max(
                (d for d in below if math.isfinite(d)), default=None),
            "small_sites_without_zip_area": sum(not math.isfinite(d) for d in below),
            "sites_without_vertex_check": no_distance, "sites_with_other_ring_count": ring_diff,
            "vertices_api": vertices[0], "vertices_zip": vertices[1],
            "sites_with_other_attribute": dict(attribute_diff),
        },
    }


def check_window(api_row: dict, zip_row: dict, iso3: str, max_gap_days: int) -> int:
    """Gap in days between the download days recorded in the two manifests (never the day of this run)."""
    if api_row["release_month"] != zip_row["release_month"]:
        raise AcquisitionError(
            f"{iso3}: release_month differs, API {api_row['release_month']} and zip {zip_row['release_month']}")
    days = [row["accessed_utc"][:10] for row in (api_row, zip_row)]
    try:
        gap = abs((date.fromisoformat(days[0]) - date.fromisoformat(days[1])).days)
    except ValueError:
        raise AcquisitionError(f"{iso3}: a manifest has a download day that is not YYYY-MM-DD") from None
    if gap > max_gap_days:
        raise AcquisitionError(
            f"{iso3}: accessed_utc differs, API {days[0]} and zip {days[1]}: {gap} days, limit {max_gap_days}")
    return gap


def verify(cfg: dict, iso3: str, root: Path, manifest_dir: Path) -> dict:
    api_row = only_row(read_manifest(manifest_dir / API_MANIFEST), iso3, API_MANIFEST)
    zip_row = only_row(read_manifest(manifest_dir / ZIP_MANIFEST), iso3, ZIP_MANIFEST)
    vc = cfg["verify"]
    max_gap = vc["max_gap_days"][vc["use"]]
    gap = check_window(api_row, zip_row, iso3, max_gap)
    doc = json.loads(gzip.decompress(verified_file(root, api_row).read_bytes()))
    content = read_site_zip(verified_file(root, zip_row), cfg, iso3, zip_row["release_month"])
    result = compare(by_site(api_records(doc["sites"])), by_site(content["records"]),
                     doc["total_count"], cfg["verify"])
    result = {"country": iso3, "release_month": zip_row["release_month"],
              "download_day_utc": zip_row["accessed_utc"][:10],
              "api_download_day_utc": api_row["accessed_utc"][:10], "gap_days": gap, "max_gap_days": max_gap,
              "api_sha256": api_row["sha256"], "zip_sha256": zip_row["sha256"], **result}
    net.atomic_write_bytes(manifest_dir / f"wdpa_verify_{iso3}_{zip_row['release_month']}.json",
                           json.dumps(result, indent=1).encode("utf-8"))
    for c in result["checks"]:
        _say(f"  {'PASS' if c['passed'] else 'FAIL'} {c['name']}: {c['value']} (limit {c['limit']})"
             + (f", {c['n_beyond']} sites beyond" if "n_beyond" in c else ""))
    unverified = result["unverified"]
    _say(f"  not verified (geometry_error): {unverified['sites']} sites, by side {unverified['sites_by_side']}")
    for side, listed in result["report_only"]["one_side"].items():
        _say(f"  only in {side}: {listed['count']} sites, by site_type {listed['by_site_type']}, "
             f"by geometry {listed['by_geometry_type']}")
    _say(f"{iso3}: {'PASSED' if result['passed'] else 'NOT PASSED'}")
    return result


# --------------------------------------------------------------------------------------
# Command line
# --------------------------------------------------------------------------------------


def main(argv=None, env: Mapping[str, str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="gfb.acquisition.acquire")
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--data-root", help="default: data root of config/settings.yaml")
    common.add_argument("--manifest-dir", help="default: <data root>/manifests")
    sub = ap.add_subparsers(dest="command", required=True)
    p = sub.add_parser("fetch", parents=[common])
    p.add_argument("--countries", required=True, help="comma-separated ISO3 codes")
    p = sub.add_parser("register", parents=[common])
    p.add_argument("--zip", required=True)
    p.add_argument("--country", required=True)
    p.add_argument("--release", required=True, help="release month YYYY-MM, as declared by the owner")
    p.add_argument("--downloaded-on", help="YYYY-MM-DD; default: file modification time (UTC)")
    p = sub.add_parser("verify", parents=[common])
    p.add_argument("--country", required=True)
    a = ap.parse_args(argv)

    try:
        cfg = load_config()
        wanted = a.countries.split(",") if a.command == "fetch" else [a.country]
        unknown = [c for c in wanted if c not in cfg["countries"]]
        if unknown:
            raise AcquisitionError(f"countries outside the configuration: {unknown}")
        root = Path(a.data_root) if a.data_root else load_settings(REPO / "config" / "settings.yaml").paths.data_root
        manifest_dir = Path(a.manifest_dir) if a.manifest_dir else root / cfg["manifest_subdir"]
        if any(p.resolve().is_relative_to(REPO) for p in (root, manifest_dir)):
            raise AcquisitionError("data and manifests must be outside the repository")
        if a.command == "fetch":
            fetch(cfg, wanted, root, manifest_dir, os.environ if env is None else env, env_file=ENV_FILE)
        elif a.command == "register":
            register(cfg, Path(a.zip), a.country, a.release, root, manifest_dir, a.downloaded_on)
        else:
            return 0 if verify(cfg, a.country, root, manifest_dir)["passed"] else 1
    except AcquisitionError as exc:
        print(f"ERROR: {exc}", file=sys.stderr, flush=True)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
