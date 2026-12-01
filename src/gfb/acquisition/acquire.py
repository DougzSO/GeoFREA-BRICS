"""WDPA acquisition: ``python -m gfb.acquisition.acquire {fetch,register,verify,ensure}``.

``fetch`` downloads a country from the Protected Planet API, ``register`` validates a zip downloaded
by hand from the site (no network, no token), ``verify`` compares the two for one country and
``ensure`` keeps the API data of all countries complete and recent. ``ensure`` is meant to run before
the pipeline, never during it: it replaces the current manifest in one step, after the new data of
every country were downloaded on one UTC day and validated.

``fetch`` saves blocks of pages and a state file under ``api/_partial/<ISO3>/`` of the release. After
an interruption, ``fetch --resume`` checks the saved blocks, asks again for the first and the last
saved page and continues. The partial files are removed only after the final file and its manifest row
were written and checked. A resume on another UTC day needs ``--allow-day-change``, which is recorded
in ``date_basis``; another UTC month is always refused. ``--release-month`` with ``--release-source``
replaces the release month inferred from the download day.

The token is read only from the variable named in ``config/acquisition.yaml``, taken from the process
environment or else from the ``.env`` file of the repository root. It travels only in the
``Authorization: Bearer`` header, and is never printed, written or placed in an error message.
Data and manifests are written outside the repository. Manifest paths are relative to the data root.

``register`` and ``verify`` accept ``--low-memory`` (module ``lowmem``): the same checks, with the zip
streamed to temporary files, the layers read in batches and the sites kept on disk. The union of the
report-only area figures is then not computed, and the report states the mode and the memory peaks.
"""

from __future__ import annotations

import argparse
import contextlib
import csv
import gzip
import hashlib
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
import zlib
from array import array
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
    "version", "update_reason", "previous_manifest_sha256",   # filled by ensure only
]
API_MANIFEST = "wdpa_api_manifest.csv"
ZIP_MANIFEST = "wdpa_zip_manifest.csv"
ENSURE_REPORT = "ensure_report.json"
PASSED, WITH_EXCEPTIONS, NOT_PASSED = "PASSED", "PASSED_WITH_EXCEPTIONS", "NOT PASSED"
RELEASE_INFERRED = "[inferred from the download day; the API does not state it]"
RELEASE_DECLARED = "declared by the owner; confirm on the site page"
RELEASE_BY_OWNER = "declared by owner (source: {})"      # fetch --release-month
PARTIAL_DIR, STATE_FILE, STATE_VERSION = "_partial", "state.json", 1
RETRYABLE = {429, 500, 502, 503, 504}
UNION_NOT_COMPUTED = "report-only figure not computed"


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


def write_manifest(path: Path, rows: list[dict]) -> None:
    """Replace the whole manifest in one atomic step."""
    out = io.StringIO(newline="")
    w = csv.DictWriter(out, fieldnames=MANIFEST_FIELDS, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    net.atomic_write_bytes(path, out.getvalue().encode("utf-8"))


def add_row(path: Path, row: dict) -> None:
    write_manifest(path, read_manifest(path) + [row])


def declare_release(source: Path, dest_dir: Path, release: str, basis: str) -> list[dict]:
    """Derive an API manifest, in another directory, with the release month declared by the owner.

    Only ``release_month``, ``release_basis`` and ``previous_manifest_sha256`` (the SHA-256 of ``source``)
    change. ``source`` is only read, and an existing destination is refused.
    """
    release_tag(release)     # refuses anything that is not YYYY-MM
    if not basis.strip() or not basis.isprintable():
        raise AcquisitionError("the release basis must be one line of text")
    rows = read_manifest(source)
    if not rows:
        raise AcquisitionError(f"no manifest rows in {source.name}")
    dest = dest_dir / API_MANIFEST
    if dest.exists():
        raise AcquisitionError(f"{dest_dir.name}/{dest.name} already exists; it is not replaced")
    previous = net.sha256_file(source)
    derived = [{**r, "release_month": release, "release_basis": basis, "previous_manifest_sha256": previous}
               for r in rows]
    write_manifest(dest, derived)
    return derived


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


def read_page(cfg: dict, iso3: str, page: int, total: int | None, token: str, open_fn: Callable,
              sleep: Callable) -> tuple[list, int, dict]:
    """The kept sites of one full page, the announced total and the kept headers. ``total`` must not change."""
    api = cfg["api"]
    per = api["per_page"]
    body, head = get_page(page_url(api, iso3, page), token, api, open_fn, sleep)
    batch, count = parse_page(body, page)
    if total is None:
        total = count
        if total < 1:
            raise AcquisitionError(f"{iso3}: the API announces {total} sites")
    elif count != total:
        raise AcquisitionError(f"{iso3}: total_count changed from {total} to {count} at page {page}")
    pages = math.ceil(total / per)
    expected = per if page < pages else total - per * (pages - 1)
    if len(batch) != expected:
        raise AcquisitionError(f"{iso3}: page {page}/{pages} has {len(batch)} sites, expected {expected}")
    return [keep_site(s, api) for s in batch], total, head


def merge_headers(headers: dict[str, list], new: Mapping[str, list]) -> None:
    """Add the header values not seen yet, in the order of appearance."""
    for name, values in new.items():
        kept = headers.setdefault(name, [])
        kept += [v for v in values if v not in kept]


def fetch_sites(cfg: dict, iso3: str, token: str, open_fn: Callable, sleep: Callable) -> tuple[list, int, dict]:
    """All sites of a country, in memory. Every page must be full and the unique ids must equal the total."""
    api = cfg["api"]
    sites: list[dict] = []
    headers: dict[str, list] = {}
    total, page, pages, start = None, 1, 1, time.monotonic()
    while page <= pages:
        batch, total, head = read_page(cfg, iso3, page, total, token, open_fn, sleep)
        pages = math.ceil(total / api["per_page"])
        sites += batch
        merge_headers(headers, {k: [v] for k, v in head.items()})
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
          env_file: Path | None = None, resume: bool = False, allow_day_change: bool = False,
          release_month: str | None = None, release_source: str | None = None) -> None:
    """Download each country with partial blocks on disk, then write the final file and its manifest row."""
    if resume and len(countries) != 1:
        raise AcquisitionError("--resume takes exactly one country")
    if (release_month is None) != (release_source is None):
        raise AcquisitionError("--release-month and --release-source must be given together")
    token = read_token(env, cfg["api"]["token_env"], env_file)
    declared_basis = None
    if release_month is not None:
        release_tag(release_month)     # refuses anything that is not YYYY-MM
        source = release_source.strip()
        if not source or not source.isprintable() or token in source:
            raise AcquisitionError("--release-source must be one line of text, without the credential")
        declared_basis = RELEASE_BY_OWNER.format(source)
    manifest = manifest_dir / API_MANIFEST
    for iso3 in countries:
        rows = read_manifest(manifest)
        started = now()
        partials = find_partials(cfg, root, iso3)
        if any(r["country"] == iso3 for r in rows):
            row = only_row(rows, iso3, API_MANIFEST)
            verified_file(root, row)
            check_same_date(rows, iso3, row["release_month"], row["accessed_utc"][:10])
            if release_month not in (None, row["release_month"]):
                raise AcquisitionError(f"{iso3}: the manifest has release {row['release_month']}, "
                                       f"--release-month says {release_month}")
            _say(f"{iso3}: already fetched on {row['accessed_utc'][:10]}, hash verified")
            for folder in partials:
                _say(f"{iso3}: leftover partial files kept in {folder.relative_to(root).as_posix()}")
            continue
        if len(partials) > (1 if resume else 0):
            found = ", ".join(p.relative_to(root).as_posix() for p in partials)
            hint = "keep only one and use --resume" if resume else "use --resume, or move it away to start over"
            raise AcquisitionError(f"{iso3}: partial download found in {found}; {hint}")
        if resume:
            if not partials:
                raise AcquisitionError(f"{iso3}: --resume, but there is no partial download to resume")
            folder = partials[0]
            state = read_state(cfg, iso3, folder, release_month, declared_basis)
            check_clock(iso3, state["started_utc"], started, allow_day_change)
        else:
            state = new_state(cfg, iso3, started, release_month or started[:7], declared_basis or RELEASE_INFERRED)
        release = state["release_month"]
        check_same_date(rows, iso3, release, state["started_utc"][:10])
        base = f"{cfg['raw_subdir']}/wdpa_{release}/api"
        rel = f"{base}/{iso3}.json.gz"
        dest = root / rel
        if dest.exists():
            raise AcquisitionError(f"{rel} exists without a manifest row (unverified cache); remove it first")
        if not resume:
            folder = root / base / PARTIAL_DIR / iso3
        try:
            ids = load_blocks(cfg, iso3, folder, state)
            if resume:
                check_saved_pages(cfg, iso3, folder, state, token, open_fn, sleep)
                if started[:10] != state["started_utc"][:10]:
                    state["resumed_days_utc"] = sorted({*state["resumed_days_utc"], started[:10]})
                    write_state(folder, state)
            download_blocks(cfg, iso3, folder, state, ids, token, open_fn, sleep, now, allow_day_change)
            row, content_sha = assemble(cfg, iso3, folder, state, dest, rel)
            add_row(manifest, row)
            check_saved(root, manifest, iso3, row, content_sha)
        except BaseException:
            if (folder / STATE_FILE).is_file():
                _say(f"{iso3}: partial files kept in {folder.relative_to(root).as_posix()}; nothing was deleted")
            raise
        remove_partial(folder, state)


def api_row(cfg: dict, iso3: str, rel: str, started: str, total: int, obtained: int, without: int, size: int,
            sha: str, release: str, release_basis: str, date_basis: str = "request time") -> dict:
    """One row of the API manifest."""
    return {
        "country": iso3, "url": page_url(cfg["api"], iso3), "release_month": release,
        "release_basis": release_basis, "accessed_utc": started, "date_basis": date_basis,
        "total_announced": total, "total_obtained": obtained, "without_geometry": without, "bytes": size,
        "sha256": sha, "license": cfg["license"], "path": rel,
    }


def save_download(cfg: dict, dest: Path, rel: str, iso3: str, started: str, sites: list, total: int,
                  headers: dict) -> dict:
    """Write the sites of one country to ``dest`` and return its manifest row, with ``rel`` as the path."""
    without = sum(s["geometry"] is None for s in sites)
    url = page_url(cfg["api"], iso3)
    doc = {"country": iso3, "url": url, "accessed_utc": started, "total_count": total,
           "without_geometry": without, "headers": headers, "sites": sites}
    blob = gzip.compress(json.dumps(doc, ensure_ascii=False, sort_keys=True).encode("utf-8"), mtime=0)
    net.atomic_write_bytes(dest, blob)
    _say(f"{iso3}: {len(sites)}/{total} sites, {without} without geometry, {len(blob) / 1e6:.1f} MB")
    return api_row(cfg, iso3, rel, started, total, len(sites), without, len(blob), net.sha256_file(dest),
                   started[:7], RELEASE_INFERRED)


def load_download(path: Path) -> dict:
    return json.loads(gzip.decompress(path.read_bytes()))


def download_problems(row: dict, doc: dict, api: dict) -> list[str]:
    """Why a downloaded country is not complete (empty when it is). A site without a key is an error."""
    sites = doc["sites"]
    lacking = sum(lacks_key(s, api) for s in sites)
    unique = 0 if lacking else len({s["site_id"] for s in sites})
    return count_problems(row, doc["total_count"], len(sites), unique, lacking)


def lacks_key(site: dict, api: dict) -> bool:
    return any(k not in site for k in [*api["fields"], "geometry"])


def count_problems(row: dict, total: int, in_file: int, unique: int, lacking: int) -> list[str]:
    """``download_problems`` from the counts of one downloaded file."""
    if lacking:
        raise AcquisitionError(f"{row['country']}: download incomplete, {lacking} sites lack a required key")
    counts = {
        "sites in the file": in_file, "unique site ids": unique,
        "total_announced in the manifest": row["total_announced"],
        "total_obtained in the manifest": row["total_obtained"],
    }
    problems = [f"{label} is {n}, the announced total is {total}" for label, n in counts.items()
                if str(n) != str(total)]
    return problems if total >= 1 else [*problems, f"the announced total is {total}"]


# --------------------------------------------------------------------------------------
# Partial files of fetch (checkpoint and resume)
# --------------------------------------------------------------------------------------


def find_partials(cfg: dict, root: Path, iso3: str) -> list[Path]:
    """Directories with a saved state for this country, under any release month."""
    pattern = f"{cfg['raw_subdir']}/wdpa_*/api/{PARTIAL_DIR}/{iso3}/{STATE_FILE}"
    return sorted(p.parent for p in root.glob(pattern))


def query_identity(cfg: dict, iso3: str) -> dict:
    """What must not change between the first run and a resume."""
    api = cfg["api"]
    return {"version": STATE_VERSION, "country": iso3, "url": page_url(api, iso3), "per_page": api["per_page"],
            "fields": api["fields"], "optional_fields": api["optional_fields"]}


def new_state(cfg: dict, iso3: str, started: str, release: str, release_basis: str) -> dict:
    return {**query_identity(cfg, iso3), "started_utc": started, "release_month": release,
            "release_basis": release_basis, "total_announced": None, "last_page": 0, "resumed_days_utc": [],
            "blocks": []}


def write_state(folder: Path, state: dict) -> None:
    net.atomic_write_bytes(folder / STATE_FILE, json.dumps(state, indent=1, ensure_ascii=False).encode("utf-8"))


def read_state(cfg: dict, iso3: str, folder: Path, release_month: str | None, declared_basis: str | None) -> dict:
    """The saved state, only if the query and the release declaration are those of the first run."""
    try:
        state = json.loads((folder / STATE_FILE).read_text(encoding="utf-8"))
        wanted = query_identity(cfg, iso3)
        differs = [k for k, v in wanted.items() if state.get(k) != v]
        missing = sorted(set(new_state(cfg, iso3, "", "", "")) - set(state))
    except (OSError, ValueError, AttributeError) as exc:
        raise AcquisitionError(f"{iso3}: the saved state is unreadable ({type(exc).__name__})") from None
    if differs or missing:
        raise AcquisitionError(f"{iso3}: the saved state differs from the configuration in {differs + missing}")
    saved = (state["release_month"], state["release_basis"])
    given = (release_month or state["started_utc"][:7], declared_basis or RELEASE_INFERRED)
    if saved != given:
        raise AcquisitionError(
            f"{iso3}: the release differs from the saved one (month {saved[0]}, basis '{saved[1]}'); "
            "repeat the --release-month and --release-source of the first run, or none of them")
    return state


def check_clock(iso3: str, started: str, moment: str, allow_day_change: bool) -> None:
    """Another UTC month is always refused; another UTC day needs ``--allow-day-change``."""
    if moment[:7] != started[:7]:
        raise AcquisitionError(f"{iso3}: the month (UTC) changed during the download (started {started[:10]}, "
                               f"now {moment[:10]}); this is refused even with --allow-day-change")
    if moment[:10] != started[:10] and not allow_day_change:
        raise AcquisitionError(f"{iso3}: the day (UTC) changed during the download (started {started[:10]}, "
                               f"now {moment[:10]}); only --resume --allow-day-change continues it")


def read_block(iso3: str, folder: Path, block: dict) -> list[dict]:
    """The sites of one saved block, after checking its hash."""
    path = folder / block["file"]
    if not path.is_file() or net.sha256_file(path) != block["sha256"]:
        raise AcquisitionError(f"{iso3}: partial block {block['file']} is missing or differs from its saved hash")
    return load_download(path)["sites"]


def load_blocks(cfg: dict, iso3: str, folder: Path, state: dict) -> set[int]:
    """Check every saved block (contiguous pages, hash, size, unique ids) and return the ids."""
    per, total, last = cfg["api"]["per_page"], state["total_announced"], 0
    ids: set[int] = set()
    count = 0
    for block in state["blocks"]:
        if block["first_page"] != last + 1 or block["last_page"] < block["first_page"]:
            raise AcquisitionError(f"{iso3}: the saved blocks are not contiguous at {block['file']}")
        last = block["last_page"]
        sites = read_block(iso3, folder, block)
        if len(sites) != min(last * per, total) - (block["first_page"] - 1) * per:
            raise AcquisitionError(f"{iso3}: partial block {block['file']} has {len(sites)} sites")
        count += len(sites)
        ids.update(s["site_id"] for s in sites)
    if last != state["last_page"] or len(ids) != count:
        raise AcquisitionError(f"{iso3}: the saved blocks do not match the state (last page or repeated site ids)")
    return ids


def check_saved_pages(cfg: dict, iso3: str, folder: Path, state: dict, token: str, open_fn: Callable,
                      sleep: Callable) -> None:
    """Ask again for the first and the last saved page: same total, same site ids in the same order."""
    per = cfg["api"]["per_page"]
    for page in sorted({1, state["last_page"]}):
        block = next(b for b in state["blocks"] if b["first_page"] <= page <= b["last_page"])
        start = (page - block["first_page"]) * per
        saved = [s["site_id"] for s in read_block(iso3, folder, block)[start:start + per]]
        batch, _, _ = read_page(cfg, iso3, page, state["total_announced"], token, open_fn, sleep)
        if [s["site_id"] for s in batch] != saved:
            raise AcquisitionError(f"{iso3}: page {page} differs from the saved one (site ids or their order "
                                   "changed); the download cannot be resumed")
        _say(f"  {iso3} page {page} matches the saved one")
        sleep(cfg["api"]["min_interval_s"])


def save_block(folder: Path, state: dict, first: int, last: int, sites: list, headers: dict, days: set) -> None:
    """Write the block and only then the state that lists it."""
    name = f"block_{first:05d}-{last:05d}.json.gz"
    text = json.dumps({"sites": sites}, ensure_ascii=False, sort_keys=True)
    net.atomic_write_bytes(folder / name, gzip.compress(text.encode("utf-8"), mtime=0))
    state["blocks"].append({
        "file": name, "first_page": first, "last_page": last, "sites": len(sites),
        "without_geometry": sum(s["geometry"] is None for s in sites), "bytes": (folder / name).stat().st_size,
        "sha256": net.sha256_file(folder / name), "days_utc": sorted(days), "headers": headers,
    })
    state["last_page"] = last
    write_state(folder, state)


def download_blocks(cfg: dict, iso3: str, folder: Path, state: dict, ids: set[int], token: str, open_fn: Callable,
                    sleep: Callable, now: Callable, allow_day_change: bool) -> None:
    """Request the pages not saved yet; a repeated site id stops the run at the page that shows it."""
    api = cfg["api"]
    per, size = api["per_page"], api["checkpoint_pages"]
    total = state["total_announced"]
    first = page = state["last_page"] + 1
    done, start = 0, time.monotonic()
    sites: list[dict] = []
    headers: dict[str, list] = {}
    days: set[str] = set()
    while total is None or page <= math.ceil(total / per):
        batch, total, head = read_page(cfg, iso3, page, total, token, open_fn, sleep)
        moment = now()
        check_clock(iso3, state["started_utc"], moment, allow_day_change)
        pages = math.ceil(total / per)
        found = Counter(s["site_id"] for s in batch)
        repeated = sorted(i for i, n in found.items() if n > 1 or i in ids)
        if repeated:
            raise AcquisitionError(f"{iso3}: page {page}/{pages} repeats site id(s) {repeated[:10]}; "
                                   "the pagination is not stable")
        ids.update(found)
        state["total_announced"] = total
        sites += batch
        merge_headers(headers, {k: [v] for k, v in head.items()})
        days.add(moment[:10])
        if page - first + 1 == size or page == pages:
            save_block(folder, state, first, page, sites, headers, days)
            first, sites, headers, days = page + 1, [], {}, set()
        done += 1
        eta = (time.monotonic() - start) / done * (pages - page)
        _say(f"  {iso3} page {page}/{pages}, {len(ids)}/{total} sites, saved up to page {state['last_page']}, "
             f"about {eta:.0f}s left")
        page += 1
        if page <= pages:
            sleep(api["min_interval_s"])
    if len(ids) != total:
        raise AcquisitionError(f"{iso3}: {len(ids)} unique site ids against {total} announced")


def date_basis(state: dict) -> str:
    """``request time``, or the days of the requests when ``--allow-day-change`` let them differ."""
    pages = sorted({day for block in state["blocks"] for day in block["days_utc"]})
    resumed = state["resumed_days_utc"]
    if pages == [state["started_utc"][:10]] and not resumed:
        return "request time"
    text = f"request time of the first page; --allow-day-change: pages requested on {', '.join(pages)}"
    return text + (f"; resumed on {', '.join(resumed)}" if resumed else "")


def assemble(cfg: dict, iso3: str, folder: Path, state: dict, dest: Path, rel: str) -> tuple[dict, str]:
    """Stream the blocks into the final file, one block in memory at a time.

    The bytes are those of ``save_download`` for the same sites. Returns the manifest row and the
    SHA-256 of the uncompressed content.
    """
    started, total = state["started_utc"], state["total_announced"]
    headers: dict[str, list] = {}
    for block in state["blocks"]:
        merge_headers(headers, block["headers"])
    without = sum(b["without_geometry"] for b in state["blocks"])

    def dumps(value) -> str:
        return json.dumps(value, ensure_ascii=False, sort_keys=True)

    # the keys in the order of sort_keys: accessed_utc, country, headers | sites | total_count, url, without_geometry
    opening = dumps({"accessed_utc": started, "country": iso3, "headers": headers})[:-1] + ', "sites": ['
    closing = "], " + dumps({"total_count": total, "url": state["url"], "without_geometry": without})[1:]
    ids: set[int] = set()
    obtained = 0
    content, packed = hashlib.sha256(), zlib.compressobj(9, zlib.DEFLATED, 31)   # gzip, mtime 0
    with net.atomic_output(dest) as stream:
        def put(text: str) -> None:
            data = text.encode("utf-8")
            content.update(data)
            stream.write(packed.compress(data))

        put(opening)
        for n, block in enumerate(state["blocks"], 1):
            for site in read_block(iso3, folder, block):
                put((", " if obtained else "") + dumps(site))
                ids.add(site["site_id"])
                obtained += 1
            _say(f"  {iso3} assembling block {n}/{len(state['blocks'])}")
        if not obtained == len(ids) == total:
            raise AcquisitionError(f"{iso3}: {len(ids)} unique site ids in {obtained} sites against {total} announced")
        put(closing)
        stream.write(packed.flush())
    size = dest.stat().st_size
    _say(f"{iso3}: {obtained}/{total} sites, {without} without geometry, {size / 1e6:.1f} MB")
    row = api_row(cfg, iso3, rel, started, total, obtained, without, size, net.sha256_file(dest),
                  state["release_month"], state["release_basis"], date_basis(state))
    return row, content.hexdigest()


def check_saved(root: Path, manifest: Path, iso3: str, row: dict, content_sha: str) -> None:
    """Read back the manifest row and the final file before any partial file is removed."""
    saved = only_row(read_manifest(manifest), iso3, API_MANIFEST)
    differs = [k for k, v in row.items() if saved.get(k) != str(v)]
    if differs:
        raise AcquisitionError(f"{iso3}: the manifest row read back differs in {differs}")
    digest = hashlib.sha256()
    with gzip.open(verified_file(root, saved), "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    if digest.hexdigest() != content_sha:
        raise AcquisitionError(f"{iso3}: the content of {row['path']} differs from what was assembled")


def remove_partial(folder: Path, state: dict) -> None:
    """Remove the state, its blocks and leftover temporary files of one checked download."""
    try:
        (folder / STATE_FILE).unlink()
        for block in state["blocks"]:
            (folder / block["file"]).unlink()
        for leftover in folder.glob(".*.tmp"):
            leftover.unlink()
        for empty in (folder, folder.parent):
            if not any(empty.iterdir()):
                empty.rmdir()
    except OSError as exc:
        _say(f"  the download is saved, but partial files could not be removed ({type(exc).__name__})")


# --------------------------------------------------------------------------------------
# Zip from the site
# --------------------------------------------------------------------------------------


def release_tag(release: str) -> str:
    """'2026-11' -> 'Nov2026', the form used in the file names of the provider."""
    m = re.fullmatch(r"(\d{4})-(0[1-9]|1[0-2])", release)
    if not m:
        raise AcquisitionError(f"release month must be YYYY-MM, got {release!r}")
    return MONTHS[int(m.group(2)) - 1] + m.group(1)


def read_layer(shp: Path, zc: dict, may_lack: tuple = (), **window) -> tuple[list[dict], list[str]]:
    """The records and column names of one shapefile. A column of ``may_lack`` that is absent reads as None.

    ``window`` (``skip_features``, ``max_features``) reads one batch of the features.
    """
    import shapely
    from pyogrio.raw import read
    from pyproj import CRS

    meta, _, wkb, data = read(shp, **window)
    if not meta["crs"] or not CRS.from_user_input(meta["crs"]).equals(
            CRS.from_user_input(zc["crs"]), ignore_axis_order=True):
        raise AcquisitionError(f"{shp.name}: CRS is {meta['crs']}, expected {zc['crs']}")
    fields = [str(f) for f in meta["fields"]]
    missing = [c for c in zc["columns"].values() if c not in fields and c not in may_lack]
    if missing:
        raise AcquisitionError(f"{shp.name}: columns missing: {missing}")
    columns = {k: data[fields.index(c)].tolist() if c in fields else [None] * len(wkb)
               for k, c in zc["columns"].items()}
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


class InMemory:
    """Where ``read_site_zip`` puts the extracted files and the features: all features in ``records``."""

    def __init__(self):
        self.records: list[dict] = []

    def workdir(self):
        return tempfile.TemporaryDirectory(prefix="gfb_wdpa_")

    def open_inner(self, outer: zipfile.ZipFile, name: str, tmp: str) -> zipfile.ZipFile:
        return zipfile.ZipFile(io.BytesIO(outer.read(name)))

    def extract(self, inner: zipfile.ZipFile, member: str, folder: Path) -> None:
        (folder / member).write_bytes(inner.read(member))

    def layer(self, shp: Path, zc: dict, may_lack: tuple, layer: str) -> tuple[int, list[str]]:
        """The number of features and the column names of one shapefile."""
        got, cols = read_layer(shp, zc, may_lack)
        self.records += [{**r, "layer": layer} for r in got]
        return len(got), cols


def read_site_zip(path: Path, cfg: dict, iso3: str, release: str, store=None) -> dict:
    """Validate the nested zip and read every layer. A missing or unexpected part is an error.

    ``store`` extracts the files and keeps the features; by default in memory (``InMemory``).
    """
    store = InMemory() if store is None else store
    zc = cfg["zip"]
    tag = release_tag(release)
    try:
        outer = zipfile.ZipFile(path)
    except (OSError, zipfile.BadZipFile) as exc:
        raise AcquisitionError(f"{path.name}: not a readable zip ({type(exc).__name__})") from None
    listing, fields, parts = [], None, []
    with outer, store.workdir() as tmp:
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
                inner = store.open_inner(outer, name, tmp)
                sizes = {i.filename: i.file_size for i in inner.infolist()}
            except (zipfile.BadZipFile, OSError) as exc:
                raise AcquisitionError(f"{name}: not a readable zip ({type(exc).__name__})") from None
            with contextlib.closing(inner):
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
                                store.extract(inner, member, folder)
                            except (zipfile.BadZipFile, OSError) as exc:
                                raise AcquisitionError(
                                    f"{name}: {member} unreadable ({type(exc).__name__})") from None
                    may_lack = tuple(zc["absent_in_points"]) if layer == "points" else ()
                    features, cols = store.layer(folder / f"{base}.shp", zc, may_lack, layer)
                    # the polygon layer of the first part is read first and gives the reference columns
                    if fields is not None and cols != [c for c in fields if c in cols or c not in may_lack]:
                        raise AcquisitionError(f"{name}: layer {layer} has other columns than the previous layer")
                    fields = fields or cols
                    parts.append({"part": part, "layer": layer, "features": features})
    if not any(p["features"] for p in parts):
        raise AcquisitionError("the zip has no features")
    return {"listing": listing, "parts": parts, "fields": fields, "records": store.records}


class ZipSummary:
    """Counts of the features of a zip, fed in the order of reading, in one batch or in many."""

    def __init__(self):
        self.vertices = array("q")
        self.ids: set = set()
        self.empty = self.unreadable = 0
        self.largest: dict = {}
        self.counts = {k: Counter() for k in ("geometry_types", "site_type", "legal_status", "parent_iso3")}

    def add(self, records: list[dict]) -> None:
        import shapely

        for r in records:
            g = r["geometry"]
            empty = g is None or g.is_empty
            n = 0 if empty else int(shapely.get_num_coordinates(g))
            self.vertices.append(n)
            self.ids.add(r["site_id"])
            self.empty += empty
            self.unreadable += bool(r.get("geometry_error"))
            if not self.largest or n > self.largest["vertices"]:     # the first of the largest ones
                self.largest = {"site_id": r["site_id"], "vertices": n, "layer": r["layer"]}
            self.counts["geometry_types"]["none" if empty else g.geom_type] += 1
            for key in ("site_type", "legal_status", "parent_iso3"):
                self.counts[key][str(r[key])] += 1

    def result(self) -> dict:
        return {
            "features": len(self.vertices),
            "unique_site_id": len(self.ids),
            "features_without_geometry": self.empty - self.unreadable,
            "features_with_geometry_error": self.unreadable,
            "vertices_total": sum(self.vertices),
            "vertices_median": statistics.median(self.vertices),
            "largest_geometry": self.largest,
            **{k: dict(v) for k, v in self.counts.items()},
        }


def zip_summary(content: dict) -> dict:
    summary = ZipSummary()
    summary.add(content["records"])
    return summary.result()


class Normal:
    """How ``register`` and ``verify`` hold the data. This one keeps everything in memory.

    ``lowmem.LowMemory`` replaces the methods; the checks stay in ``register``, ``verify`` and ``compare``.
    """

    keep_geometry = True      # False: no geometry is kept after its site and no union is computed

    def __enter__(self):
        return self

    def __exit__(self, *failure) -> None:
        pass

    def checkpoint(self) -> None:
        pass

    def zip_content(self, path: Path, cfg: dict, iso3: str, release: str) -> tuple[dict, dict]:
        """The content of the zip and its summary."""
        content = read_site_zip(path, cfg, iso3, release)
        return content, zip_summary(content)

    def api_side(self, path: Path, row: dict, cfg: dict) -> tuple[dict, int, list[str]]:
        """The sites of the API file, the announced total and the problems of the download."""
        doc = load_download(path)
        problems = download_problems(row, doc, cfg["api"])
        return by_site(api_records(doc["sites"])), doc["total_count"], problems

    def zip_side(self, path: Path, cfg: dict, iso3: str, release: str) -> dict:
        return by_site(read_site_zip(path, cfg, iso3, release)["records"])

    def report_fields(self, *sides) -> dict:
        """Fields added to a report; ``verify`` gives the two sides of the comparison."""
        return {}


def register(cfg: dict, zip_path: Path, iso3: str, release: str, root: Path, manifest_dir: Path,
             downloaded_on: str | None = None, mode: Normal | None = None) -> dict:
    with mode or Normal() as held:
        return _register(cfg, zip_path, iso3, release, root, manifest_dir, downloaded_on, held)


def _register(cfg: dict, zip_path: Path, iso3: str, release: str, root: Path, manifest_dir: Path,
              downloaded_on: str | None, mode: Normal) -> dict:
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

    content, summary = mode.zip_content(zip_path, cfg, iso3, release)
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
              "content": content["listing"], **mode.report_fields()}
    blob = json.dumps(report, indent=1, ensure_ascii=False).encode("utf-8")
    mode.checkpoint()     # the last point where a run can stop without writing anything
    net.atomic_write_bytes(manifest_dir / f"wdpa_zip_{iso3}_{release}.json", blob)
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
    """Group features (parcels) by site id: geometries, summed gis_area, attribute values, realms and error.

    ``gis_area`` is the sum of the stated values, and None when no feature of the site states one.
    """
    out: dict[int, dict] = {}
    for r in records:
        s = out.setdefault(int(r["site_id"]),
                           {"geometries": [], "gis_area": None, "values": {}, "realm": set(), "error": None})
        if r.get("realm"):
            s["realm"].add(str(r["realm"]))
        if r["geometry"] is not None and not r["geometry"].is_empty:
            s["geometries"].append(r["geometry"])
        s["error"] = s["error"] or r.get("geometry_error")
        if r["gis_area"] is not None:
            s["gis_area"] = (s["gis_area"] or 0.0) + float(r["gis_area"])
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
                        "geometry_error": error, "realm": label(s.get("realm"))})
    return records


def is_land(site: dict, land_realms: list[str]) -> bool | None:
    """Whether every realm of the site is a land realm; None when the source states no realm."""
    return site["realm"] <= set(land_realms) if site["realm"] else None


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


def is_point_site(measured: dict) -> bool:
    """Whether a measured site holds points and nothing else, so that it has no area."""
    return bool(measured["points"]) and not measured["polygons"] and not measured["lines"]


def measure(site: dict, to_equal_area) -> dict:
    """Parts, area and counts of one site on one side. A bad geometry is returned in ``error``, not raised.

    The area of a point site is None (not applicable), never zero.
    """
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
    if is_point_site(out):
        out["area_km2"] = None
    return out


def type_label(measured: dict) -> str:
    if measured["error"] and not measured["types"]:
        return f"{measured['error']['geometry_type']} (unreadable)"
    return "+".join(measured["types"]) or "none"


def site_text(site: dict, key: str) -> str:
    return "; ".join(sorted(str(v) for v in site["values"][key]))


def describe_sites(ids: list[int], sites: dict[int, dict], measured: dict[int, dict]) -> dict:
    """The listed sites with their attributes, geometry type and area, and counts by both types."""

    listed = [{"site_id": i, "name": site_text(sites[i], "name"),
               "designation": site_text(sites[i], "designation"),
               "site_type": site_text(sites[i], "site_type"), "geometry_type": type_label(measured[i]),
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


def area_pair(api: float, site: float) -> dict:
    """Two areas and the signed difference of the API against the other side, as a fraction."""
    return {"area_km2_api": api, "area_km2_zip": site, "rel": api / site - 1 if site else None}


def scope_figures(ids: list[int], measured: dict, groups: dict[str, set], to_equal_area,
                  union_figure: bool = True) -> dict:
    """Total area difference and weight of the sites outside tolerance over ``ids``. Report only, no limit.

    ``sum`` adds the sites, so an overlap between sites counts more than once (the basis of the area
    lock); ``union`` dissolves them first. Weights are shares of the summed area. Without
    ``union_figure`` the union is declared as not computed.
    """
    total = {side: sum(measured[side][i]["area_km2"] for i in ids) for side in ("api", "zip")}
    out = {"sites": len(ids), "limit": None, "sum": area_pair(total["api"], total["zip"])}
    if not union_figure:
        out["union"] = {"not_computed": UNION_NOT_COMPUTED}
    else:
        try:
            union = {side: polygon_area([p for i in ids for p in measured[side][i]["polygons"]], to_equal_area)[0]
                     for side in ("api", "zip")}
            out["union"] = area_pair(union["api"], union["zip"])
        except GeometryError as exc:
            out["union"] = {"error": exc.info["message"]}
    out["outside_tolerance"] = {}
    for name, group in groups.items():
        inside = [i for i in ids if i in group]
        out["outside_tolerance"][name] = {"sites": len(inside), **{
            f"weight_{side}": sum(measured[side][i]["area_km2"] for i in inside) / total[side] if total[side] else None
            for side in ("api", "zip")}}
    return out


def compare(api: Mapping[int, dict], site: Mapping[int, dict], total_api: int, vc: dict,
            problems: list[str] | None = None, *, keep_geometry: bool = True,
            checkpoint: Callable = lambda: None) -> dict:
    """The API against the site zip, with the tolerance level named in ``vc['use']``.

    Hard locks: complete download, total geometric area and no untreated geometry error (a geometry
    that neither ``make_valid`` nor ``buffer(0)`` repairs). Bounded exceptions: the fraction of site
    ids on one side only and the fraction of matched sites outside a per-site tolerance. A site with a
    geometry error is left out of the geometric checks; its ``gis_area`` and attributes are still
    compared. A matched site whose vertex distance cannot be computed counts as outside tolerance.

    A point has no area: a matched site that is a point on either side is left out of every area sum
    and per-site area test, and still counts for the ids and attributes. A point on one side only is
    outside tolerance (``point_one_side``). Points on both sides are never tested, so they are left
    out of the denominator of the outlier fraction. Any other matched site without ``gis_area`` is an
    error.

    Without ``keep_geometry`` only the figures of a site are kept after it (``polygons`` becomes
    whether it had any) and the union of the report-only area figures is not computed. ``checkpoint``
    is called once per site.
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
    below, no_distance, ring_diff, vertices, compared = [], [], [], [0, 0], []
    both_points: list[int] = []
    one_point: dict[str, list[int]] = {"api": [], "zip": []}     # by the side that is the point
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
        checkpoint()
        current = {}      # the measures of this site, with their geometry
        for side, sites in sides.items():
            if i in sites:
                m = current[side] = measure(sites[i], to_equal_area)
                measured[side][i] = m if keep_geometry else {
                    **m, "polygons": bool(m["polygons"]), "types": tuple(sys.intern(t) for t in m["types"])}
                if m["error"]:
                    errors.append({"site_id": i, "side": side, **m["error"]})
        if i not in matched:
            continue
        a, z = api[i], site[i]
        ma, mz = current["api"], current["zip"]
        point_sides = [side for side, m in (("api", ma), ("zip", mz)) if is_point_site(m)]
        if len(point_sides) == 2:
            both_points.append(i)
        elif point_sides:
            one_point[point_sides[0]].append(i)
        elif a["gis_area"] is None or z["gis_area"] is None:
            if not (ma["error"] or mz["error"]):
                raise AcquisitionError(f"site {i} is not a point and has no gis_area on one side")
        else:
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
        vertices = [vertices[0] + ma["vertices"], vertices[1] + mz["vertices"]]
        if ma["error"] or mz["error"]:
            continue
        if not point_sides:
            compared.append(i)
            area_a, area_z = ma["area_km2"], mz["area_km2"]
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
    untreated = sorted({e["site_id"] for e in errors if e["side"] != "distance"})
    distance_only = sorted({e["site_id"] for e in errors if e["side"] == "distance"} - set(untreated))
    unverified = sorted(set(untreated) | set(distance_only))
    sum_api = sum(measured["api"][i]["area_km2"] for i in compared)
    sum_zip = sum(measured["zip"][i]["area_km2"] for i in compared)
    tested = len(matched) - len(both_points)
    if not tested or (not sum_zip and not unverified):
        raise AcquisitionError("the matched sites have no polygon area in the zip")
    reasons = {"gis_area": set(gis_bad), "area": set(area_bad), "vertex": set(distance_bad),
               "vertex_not_verified": set(distance_only)}
    mixed = set(one_point["api"]) | set(one_point["zip"])
    if mixed:
        reasons["point_one_side"] = mixed
    outliers = sorted(set().union(*reasons.values()))
    one_side = sorted(only_api + only_zip)

    def check(name, kind, value, limit, passed=None, beyond=None):
        passed = bool(value <= limit if passed is None else passed)
        out = {"name": name, "kind": kind, "value": value if not isinstance(value, float) or math.isfinite(value)
               else "infinite", "limit": limit, "passed": passed}
        if beyond is not None:
            out.update(n_beyond=len(beyond), beyond=beyond)
        return out

    area_rel = abs(sum_api - sum_zip) / sum_zip if sum_zip else math.inf
    problems = problems or []
    checks = [
        check("download_complete", "hard", problems, [], passed=not problems),
        check("total_geometric_area_rel", "hard", area_rel, vc["total_area_rel"][use]),
        check("untreated_geometry_errors", "hard", len(untreated), 0, beyond=untreated),
        check("ids_one_side_fraction", "fraction", len(one_side) / len(site),
              vc["ids_one_side_max_fraction"][use], beyond=one_side),
        check("outlier_sites_fraction", "fraction", len(outliers) / tested,
              vc["outlier_sites_max_fraction"][use], beyond=outliers),
    ]
    site_checks = [
        check("gis_area_rel_per_site", "per_site", gis_max, vc["gis_area_rel"][use], beyond=gis_bad),
        check("site_geometric_area_rel", "per_site", len(area_bad),
              [{"min_km2": b["min_km2"], "max_rel": b[use]} for b in bands], passed=not area_bad, beyond=area_bad),
        check("vertex_distance_m", "per_site", distance_max, vc["vertex_distance_m"][use], beyond=distance_bad),
    ]
    exceptions = {
        "count_only_api": len(only_api), "count_only_zip": len(only_zip), "only_api": only_api, "only_zip": only_zip,
        "count_outlier_sites": len(outliers),
        "count_by_reason": {k: len(v) for k, v in reasons.items()},
        "outlier_sites": [{
            "site_id": i, "name": site_text(site[i], "name"),
            "reasons": [k for k, v in reasons.items() if i in v],
            "area_km2_api": measured["api"][i]["area_km2"], "area_km2_zip": measured["zip"][i]["area_km2"],
        } for i in outliers],
        "count_without_vertex_check": len(no_distance), "sites_without_vertex_check": no_distance,
    }
    if not all(c["passed"] for c in checks):
        result = NOT_PASSED
    else:
        result = WITH_EXCEPTIONS if one_side or outliers or no_distance else PASSED

    def point_figures(side: str, other: str) -> dict:
        """Point sites of one side, and the area of this side left out because the other side is a point."""
        return {
            "point_sites": sum(is_point_site(m) for m in measured[side].values()),
            "point_area_km2": None,     # not applicable
            "matched_point_on_this_side_only": one_point[side],
            "area_km2_left_out": sum(measured[side][i]["area_km2"] or 0.0 for i in one_point[other]),
        }

    not_applicable = {
        "matched_excluded_from_area": len(both_points) + len(mixed),
        "matched_points_on_both_sides": both_points,
        "outlier_fraction_denominator": tested,
        "api": point_figures("api", "zip"), "zip": point_figures("zip", "api"),
    }

    land_realms = vc["land_realms"]
    land = [i for i in compared if is_land(site[i], land_realms)]
    groups = {"any": set(outliers), **reasons}
    figures = {
        "note": "report only, no limit; matched sites without geometry error; land by the realm of the zip",
        "land_realms": land_realms,
        "matched_by_realm": dict(Counter("; ".join(sorted(site[i]["realm"])) or "not stated" for i in compared)),
        "all_realms": scope_figures(compared, measured, groups, to_equal_area, keep_geometry),
        "land": scope_figures(land, measured, groups, to_equal_area, keep_geometry)
        if any(site[i]["realm"] for i in compared) else {"not_available": "the zip states no realm"},
    }
    return {
        "result": result, "passed": result != NOT_PASSED, "tolerance_level": use,
        "criterion": vc["criterion_note"], "checks": checks, "site_checks": site_checks,
        "exceptions": exceptions,
        "unverified": {
            "sites": len(unverified), "site_ids": unverified,
            "untreated_geometry_error_sites": len(untreated), "vertex_distance_only_sites": len(distance_only),
            "sites_by_side": {side: len({e["site_id"] for e in errors if e["side"] == side})
                              for side in ("api", "zip", "distance")},
            "geometry_errors": errors,
        },
        "area_figures": figures,
        "area_not_applicable": not_applicable,
        "report_only": {
            "sites_zip": len(site), "sites_api": total_api, "matched": len(matched),
            "total_sites_rel": abs(total_api - len(site)) / len(site),
            "only_api": only_api, "only_zip": only_zip,
            "one_side": {"api": describe_sites(only_api, api, measured["api"]),
                         "zip": describe_sites(only_zip, site, measured["zip"])},
            "counts": {side: {
                "site_type": dict(Counter(site_text(s, "site_type") for s in sites.values())),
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


def percent(value: float | None, sign: str = "+") -> str:
    """A difference with its sign; a weight (``sign=""``) without it."""
    return "not available" if value is None else f"{value:{sign}.2%}"


def verify(cfg: dict, iso3: str, root: Path, manifest_dir: Path, report_dir: Path | None = None,
           mode: Normal | None = None) -> dict:
    """Compare the recorded API download of one country with its recorded zip. No network, no token."""
    with mode or Normal() as held:
        return _verify(cfg, iso3, root, manifest_dir, report_dir, held)


def _verify(cfg: dict, iso3: str, root: Path, manifest_dir: Path, report_dir: Path | None, mode: Normal) -> dict:
    api_row = only_row(read_manifest(manifest_dir / API_MANIFEST), iso3, API_MANIFEST)
    zip_row = only_row(read_manifest(manifest_dir / ZIP_MANIFEST), iso3, ZIP_MANIFEST)
    vc = cfg["verify"]
    max_gap = vc["max_gap_days"][vc["use"]]
    gap = check_window(api_row, zip_row, iso3, max_gap)
    api, total, problems = mode.api_side(verified_file(root, api_row), api_row, cfg)
    site = mode.zip_side(verified_file(root, zip_row), cfg, iso3, zip_row["release_month"])
    result = compare(api, site, total, vc, problems, keep_geometry=mode.keep_geometry, checkpoint=mode.checkpoint)
    result = {"country": iso3, "release_month": zip_row["release_month"],
              "download_day_utc": zip_row["accessed_utc"][:10],
              "api_download_day_utc": api_row["accessed_utc"][:10], "gap_days": gap, "max_gap_days": max_gap,
              "api_sha256": api_row["sha256"], "zip_sha256": zip_row["sha256"], **result,
              **mode.report_fields(api, site)}
    report = (report_dir or manifest_dir) / f"wdpa_verify_{iso3}_{zip_row['release_month']}.json"
    blob = json.dumps(result, indent=1).encode("utf-8")
    mode.checkpoint()     # the last point where a run can stop without writing anything
    net.atomic_write_bytes(report, blob)
    print_verify(result)
    _say(f"  report: {report}")
    _say(f"{iso3}: {result['result']}")
    return result


def print_verify(result: dict) -> None:
    for c in result["checks"] + result["site_checks"]:
        label = ("list" if c["kind"] == "per_site" else "PASS" if c["passed"] else "FAIL")
        _say(f"  {label} {c['name']} ({c['kind']}): {c['value']} (limit {c['limit']})"
             + (f", {c['n_beyond']} sites beyond" if "n_beyond" in c else ""))
    exceptions, unverified = result["exceptions"], result["unverified"]
    _say(f"  exceptions: {exceptions['count_outlier_sites']} sites outside tolerance "
         f"{exceptions['count_by_reason']}, {exceptions['count_without_vertex_check']} without vertex check")
    for s in exceptions["outlier_sites"]:
        _say(f"    {s['site_id']} {s['name']}: {', '.join(s['reasons'])}")
    _say(f"  not verified: {unverified['sites']} sites ({unverified['untreated_geometry_error_sites']} with "
         f"untreated geometry_error, {unverified['vertex_distance_only_sites']} without vertex distance), "
         f"by side {unverified['sites_by_side']}")
    na = result["area_not_applicable"]
    if na["api"]["point_sites"] or na["zip"]["point_sites"]:
        _say(f"  area not applicable (points): {na['matched_excluded_from_area']} matched sites left out of area, "
             f"{len(na['matched_points_on_both_sides'])} points on both sides; outlier fraction over "
             f"{na['outlier_fraction_denominator']} sites")
        for side in ("api", "zip"):
            s = na[side]
            _say(f"    {side}: {s['point_sites']} point sites, area N/A; {len(s['matched_point_on_this_side_only'])} "
                 f"point on this side only; area of this side left out {s['area_km2_left_out']:.1f} km2")
    for side, listed in result["report_only"]["one_side"].items():
        _say(f"  only in {side}: {listed['count']} sites, by site_type {listed['by_site_type']}, "
             f"by geometry {listed['by_geometry_type']}")
    for scope in ("all_realms", "land"):
        f = result["area_figures"][scope]
        if "not_available" in f:
            _say(f"  {scope} (no limit): not available, {f['not_available']}")
            continue
        outside = f["outside_tolerance"]
        union = f["union"].get("not_computed") or percent(f["union"].get("rel"))
        _say(f"  {scope} (no limit): {f['sites']} sites, total area API against zip {percent(f['sum']['rel'])} (sum), "
             f"{union} (union)")
        for name in ("any", "vertex"):
            w = outside[name]
            _say(f"    outside tolerance ({name}): {w['sites']} sites, weight {percent(w['weight_zip'], '')} zip, "
                 f"{percent(w['weight_api'], '')} API")


# --------------------------------------------------------------------------------------
# ensure
# --------------------------------------------------------------------------------------


def inspect_current(cfg: dict, root: Path, manifest_dir: Path, today: str) -> dict[str, dict]:
    """State of the current API data of every country: ``fresh``, ``stale`` or ``broken``, and why."""
    max_age = cfg["ensure"]["max_age_days"][cfg["ensure"]["use"]]
    rows = read_manifest(manifest_dir / API_MANIFEST)
    out, dates = {}, set()
    for iso3 in cfg["countries"]:
        found = [r for r in rows if r.get("country") == iso3]
        state = out[iso3] = {"status": "broken", "accessed_utc": None, "age_days": None, "detail": ""}
        if len(found) != 1:
            state["detail"] = f"{len(found)} manifest rows" if found else "missing: no manifest row"
            continue
        row = found[0]
        state["accessed_utc"] = row.get("accessed_utc")
        try:
            state["age_days"] = (date.fromisoformat(today) - date.fromisoformat(row["accessed_utc"][:10])).days
            dates.add((row["accessed_utc"][:10], row["release_month"]))
            if not row["total_announced"] or row["total_announced"] != row["total_obtained"]:
                state["detail"] = "incomplete: announced and obtained totals differ"
                continue
            verified_file(root, row)
        except (AcquisitionError, KeyError, TypeError, ValueError) as exc:
            state["detail"] = f"incomplete: {exc}"
            continue
        if state["age_days"] < 0:
            state["detail"] = "download day after today"
        elif state["age_days"] > max_age:
            state.update(status="stale", detail=f"older than {max_age} days")
        else:
            state["status"] = "fresh"
    if len(dates) > 1:
        for state in out.values():
            if state["status"] == "fresh":
                state.update(status="broken", detail="the countries have different download days or releases")
    return out


def site_areas(doc: dict, vc: dict, label: str) -> tuple[dict, list]:
    """Geometric area and land flag of every site of one download, and the untreated geometry errors."""
    from pyproj import Transformer

    to_equal_area = Transformer.from_crs("EPSG:4326", vc["equal_area_crs"], always_xy=True)
    sites = by_site(api_records(doc["sites"]))
    out, errors, start = {}, [], time.monotonic()
    for n, (i, s) in enumerate(sites.items(), 1):
        if n % 1000 == 0 or n == len(sites):
            eta = (time.monotonic() - start) / n * (len(sites) - n)
            _say(f"  {label}: area of site {n}/{len(sites)}, about {eta:.0f}s left")
        m = measure(s, to_equal_area)
        if m["error"]:
            errors.append({"site_id": i, **m["error"]})
        out[i] = {"area_km2": None if m["error"] else m["area_km2"], "land": is_land(s, vc["land_realms"])}
    return out, errors


def totals(sites: dict) -> dict:
    """Summed area of one version, over all sites and over land sites. Report only."""
    land = [s for s in sites.values() if s["land"]]
    unstated = sum(s["land"] is None for s in sites.values())
    out = {"sites": len(sites), "area_km2_sum": sum(s["area_km2"] or 0 for s in sites.values()),
           "sites_without_area": sum(s["area_km2"] is None for s in sites.values()),
           "sites_without_realm": unstated}
    if sites and unstated == len(sites):
        out["land"] = {"not_available": "the API data states no realm"}
    else:
        out["land"] = {"sites": len(land), "area_km2_sum": sum(s["area_km2"] or 0 for s in land)}
    return out


def variation(previous: dict, new: dict) -> dict:
    """Change of one country against its previous version, all sites and land sites. Report only, no limit."""

    def scope(old: dict, now: dict) -> dict:
        added, removed = sorted(set(now) - set(old)), sorted(set(old) - set(now))

        def area(sites, ids):
            return sum(sites[i]["area_km2"] or 0 for i in ids)

        total_old, total_now = area(old, old), area(now, now)
        return {
            "sites_previous": len(old), "sites_new": len(now), "added": len(added), "removed": len(removed),
            "added_ids": added, "removed_ids": removed,
            "area_km2_previous": total_old, "area_km2_new": total_now,
            "area_rel": total_now / total_old - 1 if total_old else None,
            "added_weight": area(now, added) / total_now if total_now else None,
            "removed_weight": area(old, removed) / total_old if total_old else None,
            "previous_sites_without_area": sum(s["area_km2"] is None for s in old.values()),
        }

    out = {"limit": None, "basis": "sum of the sites", "all_realms": scope(previous, new)}
    if any(s and all(v["land"] is None for v in s.values()) for s in (previous, new)):
        out["land"] = {"not_available": "one of the two versions states no realm"}
    else:
        out["land"] = scope(*({i: v for i, v in s.items() if v["land"]} for s in (previous, new)))
        out["land"]["sites_without_realm"] = [sum(v["land"] is None for v in s.values()) for s in (previous, new)]
    return out


def validate_staged(cfg: dict, root: Path, staging: Path, rows: list[dict], old_rows: list[dict]) -> dict:
    """Apply the hard locks to the staged files and describe the change against the current version."""
    vc, report = cfg["verify"], {"countries": {}, "failures": []}
    for row in rows:
        iso3 = row["country"]
        try:
            doc = load_download(staging / f"{iso3}.json.gz")
            problems = download_problems(row, doc, cfg["api"])
            sites, errors = site_areas(doc, vc, f"{iso3} new")
        except (AcquisitionError, OSError, KeyError, TypeError, ValueError) as exc:
            report["failures"].append(f"{iso3}: unusable download ({type(exc).__name__}: {exc})")
            continue
        report["failures"] += [f"{iso3}: {p}" for p in problems]
        if errors:
            report["failures"].append(f"{iso3}: {len(errors)} sites with untreated geometry_error, first ids "
                                      f"{[e['site_id'] for e in errors[:10]]}")
        country = report["countries"][iso3] = {"current": totals(sites), "untreated_geometry_errors": errors}
        try:
            old = only_row(old_rows, iso3, API_MANIFEST)
            previous, _ = site_areas(load_download(verified_file(root, old)), vc, f"{iso3} previous")
            country["variation"] = {"previous_accessed_utc": old["accessed_utc"], **variation(previous, sites)}
        except (AcquisitionError, OSError, EOFError, KeyError, TypeError, ValueError) as exc:
            country["variation"] = {"not_available": f"no usable previous version ({exc})"}
    return report


def print_figures(report: dict | None) -> None:
    """Area totals and change against the previous version, all realms and land only. No limit."""
    if report is None:
        _say("  area figures (all realms and land): not recorded, the current manifest was not written by ensure")
        return
    for iso3, c in report["countries"].items():
        now, land = c["current"], c["current"]["land"]
        shown = f"not available, {land['not_available']}" if "not_available" in land else (
            f"{land['area_km2_sum']:.0f} km2 in {land['sites']} sites")
        _say(f"  {iso3} (no limit): all realms {now['area_km2_sum']:.0f} km2 in {now['sites']} sites; land {shown}; "
             f"{now['sites_without_realm']} sites without realm")
        change = c["variation"]
        if "not_available" in change:
            _say(f"    against the previous version: not available, {change['not_available']}")
            continue
        for scope in ("all_realms", "land"):
            v = change[scope]
            if "not_available" in v:
                _say(f"    {scope} against the previous version: not available, {v['not_available']}")
                continue
            _say(f"    {scope} against the previous version: total area {percent(v['area_rel'])}, {v['added']} sites "
                 f"added (weight {percent(v['added_weight'], '')}), {v['removed']} removed "
                 f"(weight {percent(v['removed_weight'], '')})")


def stored_report(root: Path, manifest_dir: Path) -> dict | None:
    """The report written when the current version was promoted, if ensure wrote it."""
    rows = read_manifest(manifest_dir / API_MANIFEST)
    if not rows or not rows[0].get("version"):
        return None
    path = (root / rows[0]["path"]).parent / ENSURE_REPORT
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def download_version(cfg: dict, root: Path, manifest_dir: Path, token: str, reason: str, open_fn: Callable,
                     sleep: Callable, now: Callable) -> dict:
    """Download every country to a staging directory, validate it and only then make it current.

    The replacement of the current manifest is the single step that promotes the version. Nothing of
    a previous version is changed or removed; a staging directory left by a failure is never read.
    """
    started = now()
    day = started[:10]
    version = started.replace("-", "").replace(":", "")
    base = root / cfg["raw_subdir"] / cfg["ensure"]["versions_subdir"]
    staging, final = base / f".staging_{version}", base / version
    if staging.exists() or final.exists():
        raise AcquisitionError(f"version {version} already exists on disk; nothing was promoted")
    manifest = manifest_dir / API_MANIFEST
    old_rows = read_manifest(manifest)
    previous_sha = net.sha256_file(manifest) if manifest.is_file() else ""

    def same_day(iso3: str, moment: str) -> None:
        if moment[:10] != day:
            raise AcquisitionError(f"{iso3}: the UTC day changed during the update (started {day}); "
                                   "nothing was promoted; start again early in a UTC day")

    rows = []
    for iso3 in cfg["countries"]:
        began = now()
        same_day(iso3, began)
        sites, total, headers = fetch_sites(cfg, iso3, token, open_fn, sleep)
        same_day(iso3, now())
        rel = (final / f"{iso3}.json.gz").relative_to(root).as_posix()
        row = save_download(cfg, staging / f"{iso3}.json.gz", rel, iso3, began, sites, total, headers)
        rows.append({**row, "version": version, "update_reason": reason, "previous_manifest_sha256": previous_sha})
        del sites
    report = {"version": version, "reason": reason, "previous_manifest_sha256": previous_sha,
              **validate_staged(cfg, root, staging, rows, old_rows)}
    net.atomic_write_bytes(staging / ENSURE_REPORT, json.dumps(report, indent=1).encode("utf-8"))
    if report["failures"]:
        raise AcquisitionError(f"hard lock failed, nothing was promoted: {'; '.join(report['failures'])}")
    os.rename(staging, final)
    if previous_sha:
        archive = manifest_dir / cfg["ensure"]["history_subdir"] / f"manifest_{previous_sha}.csv"
        net.atomic_write_bytes(archive, manifest.read_bytes())
    write_manifest(manifest, rows)
    return report


def ensure(cfg: dict, root: Path, manifest_dir: Path, env: Mapping[str, str], *, freeze: bool = False,
           offline: bool = False, open_fn: Callable = open_no_redirect, sleep: Callable = time.sleep,
           now: Callable = net.utc_now, env_file: Path | None = None) -> dict:
    """Make the API data of every country complete and at most ``max_age_days`` old.

    All countries are updated together or none is. ``freeze`` never updates: it reports the ages and
    fails only on missing or incomplete data. ``offline`` never uses the network: it fails when an
    update is needed. Returns the action taken, the SHA-256 of the current manifest, the state of
    each country and the area figures of the current version (None when ensure did not write it).
    """
    manifest = manifest_dir / API_MANIFEST
    state = inspect_current(cfg, root, manifest_dir, now()[:10])
    for iso3, s in state.items():
        age = "unknown" if s["age_days"] is None else f"{s['age_days']} days"
        _say(f"{iso3}: {s['status']}, age {age}" + (f" ({s['detail']})" if s["detail"] else ""))
    due = {iso3: s for iso3, s in state.items() if s["status"] != "fresh"}
    broken = [iso3 for iso3, s in due.items() if s["status"] == "broken"]
    if freeze:
        if broken:
            raise AcquisitionError(f"--freeze: data of {broken} are missing or incomplete; nothing was changed")
        action = "frozen"
    elif not due:
        action = "fresh"
    elif offline:
        raise AcquisitionError(f"--offline: an update is needed for {sorted(due)}; nothing was changed")
    else:
        reason = "; ".join(f"{iso3}: {s['detail']}" for iso3, s in due.items())
        token = read_token(env, cfg["api"]["token_env"], env_file)
        _say(f"updating all of {cfg['countries']}")
        failure = None
        try:
            download_version(cfg, root, manifest_dir, token, reason, open_fn, sleep, now)
        except OSError as exc:
            failure = f"{type(exc).__name__}: {exc}"
        if failure:
            raise AcquisitionError(f"update failed, nothing was promoted ({failure})")
        action = "updated"
        state = inspect_current(cfg, root, manifest_dir, now()[:10])
    figures = stored_report(root, manifest_dir)
    print_figures(figures)
    sha = net.sha256_file(manifest)
    _say(f"ensure: {action}; current manifest {manifest.name}, SHA-256 {sha}")
    return {"action": action, "manifest_sha256": sha, "countries": state, "figures": figures}


def check_layout(root: Path) -> dict:
    """Check the promoted release layout of the data root against the release marks (D-63, D-66 (f)).

    Read only: no network, no token, no download, nothing written and nothing integrated into the pipeline.
    Every difference (missing country or file, other release, size or SHA-256) is an error.
    """
    from gfb.io import wdpa  # imported here: the reader imports this module

    try:
        sources = wdpa.check_single_release(wdpa.load_config(), root)
    except wdpa.WdpaError as exc:
        raise AcquisitionError(str(exc)) from exc
    for s in sources:
        _say(f"{s.iso3}: {s.relative}, {s.bytes} bytes, SHA-256 {s.sha256}")
    _say(f"layout of release {sources[0].release} matches the release marks for {len(sources)} countries")
    return {"action": "layout_checked", "release": sources[0].release,
            "sources": [{"iso3": s.iso3, "path": s.relative, "bytes": s.bytes, "sha256": s.sha256} for s in sources]}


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
    p.add_argument("--resume", action="store_true", help="continue the partial download of one country")
    p.add_argument("--allow-day-change", action="store_true",
                   help="accept requests on another UTC day of the same month; recorded in date_basis")
    p.add_argument("--release-month", help="YYYY-MM declared by the owner; default: month of the download day")
    p.add_argument("--release-source", help="where the declared month comes from; goes with --release-month")
    memory = argparse.ArgumentParser(add_help=False)
    memory.add_argument("--low-memory", action="store_true",
                        help="stream to temporary files under the data root; the union figure is not computed")
    memory.add_argument("--batch-features", type=int, help="with --low-memory: features read at a time")
    memory.add_argument("--max-commit-gb", type=float, help="with --low-memory: commit limit of the process")
    p = sub.add_parser("register", parents=[common, memory])
    p.add_argument("--zip", required=True)
    p.add_argument("--country", required=True)
    p.add_argument("--release", required=True, help="release month YYYY-MM, as declared by the owner")
    p.add_argument("--downloaded-on", help="YYYY-MM-DD; default: file modification time (UTC)")
    p = sub.add_parser("verify", parents=[common, memory])
    p.add_argument("--country", required=True)
    p.add_argument("--report-dir", help="default: the manifest directory")
    p = sub.add_parser("ensure", parents=[common], help="keep the API data of all countries complete and recent")
    p.add_argument("--freeze", action="store_true", help="never update; report the ages")
    p.add_argument("--offline", action="store_true", help="no network; fail when an update is needed")
    p.add_argument("--check-layout", action="store_true",
                   help="read only the promoted release layout of the data root against the release marks; "
                        "no network, no token, no download, nothing written (D-66 (f))")
    a = ap.parse_args(argv)

    try:
        cfg = load_config()
        if a.command == "ensure":
            wanted = cfg["countries"]
        else:
            wanted = a.countries.split(",") if a.command == "fetch" else [a.country]
        unknown = [c for c in wanted if c not in cfg["countries"]]
        if unknown:
            raise AcquisitionError(f"countries outside the configuration: {unknown}")
        root = Path(a.data_root) if a.data_root else load_settings(REPO / "config" / "settings.yaml").paths.data_root
        manifest_dir = Path(a.manifest_dir) if a.manifest_dir else root / cfg["manifest_subdir"]
        report_dir = Path(a.report_dir) if getattr(a, "report_dir", None) else None
        if any(p.resolve().is_relative_to(REPO) for p in (root, manifest_dir, report_dir) if p):
            raise AcquisitionError("data, manifests and reports must be outside the repository")
        mode = None
        if getattr(a, "low_memory", False):
            from gfb.acquisition.lowmem import LowMemory

            mode = LowMemory(cfg, root, a.command, a.country, batch_features=a.batch_features,
                             max_commit_gb=a.max_commit_gb)
        elif getattr(a, "batch_features", None) is not None or getattr(a, "max_commit_gb", None) is not None:
            raise AcquisitionError("--batch-features and --max-commit-gb go with --low-memory")
        if a.command == "fetch":
            fetch(cfg, wanted, root, manifest_dir, os.environ if env is None else env, env_file=ENV_FILE,
                  resume=a.resume, allow_day_change=a.allow_day_change, release_month=a.release_month,
                  release_source=a.release_source)
        elif a.command == "register":
            register(cfg, Path(a.zip), a.country, a.release, root, manifest_dir, a.downloaded_on, mode)
        elif a.command == "ensure" and a.check_layout:
            if a.freeze or a.offline:
                raise AcquisitionError("--check-layout does not combine with --freeze or --offline")
            check_layout(root)
        elif a.command == "ensure":
            ensure(cfg, root, manifest_dir, os.environ if env is None else env, freeze=a.freeze, offline=a.offline,
                   env_file=ENV_FILE)
        else:
            return 0 if verify(cfg, a.country, root, manifest_dir, report_dir, mode)["passed"] else 1
    except AcquisitionError as exc:
        print(f"ERROR: {exc}", file=sys.stderr, flush=True)
        return 2
    except MemoryError:
        print("ERROR: out of memory; no report was written", file=sys.stderr, flush=True)
        return 2
    return 0


if __name__ == "__main__":
    # run the imported module, not this __main__ copy: ``lowmem`` raises the exceptions of the former
    from gfb.acquisition.acquire import main as run

    sys.exit(run())
