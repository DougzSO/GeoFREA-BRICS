"""Single-file sources: fetched by code, or registered when supplied by hand.

``python -m gfb.acquisition.generic CATALOG [--accessed-utc KEY=YYYY-MM-DDTHH:MM:SSZ ...]``

A catalog is declared in ``config/acquisition.yaml`` (``catalogs``). Each file has one row in
``manifests/raw_new_manifest.csv``, keyed by its destination under ``raw_new``: the same sha256 adds no
row and a different one is an error. A source of mode ``manual``, or one whose terms must be accepted,
is never fetched: the file is placed at its destination by hand and registered, with no network.
"""

from __future__ import annotations

import argparse
import hashlib
import sys
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import yaml

from gfb.acquisition import http
from gfb.core.config import load_settings

MODES = ("api", "manual")


class GenericError(Exception):
    pass


@dataclass(frozen=True)
class Source:
    key: str
    id: str
    layer: str
    url: str
    dest: str                       # relative to raw_new, with "/"
    license: str
    note: str
    mode: str                       # one of MODES
    country: str = ""
    terms_acceptance_required: bool = False
    headers: Mapping[str, str] | None = None
    timeout_s: float = 60.0
    max_bytes: int = 256 * 1024 * 1024
    validate: Callable[[bytes], None] | None = None     # raises on an unusable response

    def __post_init__(self):
        if self.mode not in MODES:
            raise GenericError(f"{self.key}: unknown mode {self.mode!r}")

    @property
    def by_hand(self) -> bool:
        return self.mode == "manual" or self.terms_acceptance_required


def _say(msg: str) -> None:
    print(msg, flush=True)


def _row(source: Source, url_final: str, size: int, sha: str, accessed_utc: str) -> dict:
    return {
        "id": source.id, "layer": source.layer, "country": source.country, "url_requested": source.url,
        "url_final": url_final, "dest": source.dest, "bytes": size, "sha256": sha,
        "accessed_utc": accessed_utc, "license": source.license, "note": source.note,
    }


def fetch(source: Source, raw_new: Path, manifest: Path) -> bool:
    """Download a source and register it; True if a manifest row was added.

    A file or a manifest row of the same destination with other content is an error and nothing is replaced.
    """
    if source.by_hand:
        raise GenericError(f"{source.key}: manual source or terms to accept; it is never fetched, register the file")
    body, url_final = http.fetch_bytes(
        source.url, timeout=source.timeout_s, max_bytes=source.max_bytes, headers=source.headers
    )
    if source.validate is not None:
        source.validate(body)
    sha = hashlib.sha256(body).hexdigest()
    http.manifest_has(manifest, source.dest, sha)       # raises before any file is written
    path = raw_new / source.dest
    if not path.is_file():
        http.atomic_write_bytes(path, body)
    elif http.sha256_file(path) != sha:
        raise GenericError(f"{source.key}: {source.dest} exists with other content; it is not replaced")
    _say(f"{source.key}: {len(body)} bytes")
    return http.append_manifest(manifest, _row(source, url_final, len(body), sha, http.utc_now()))


def register(source: Source, raw_new: Path, manifest: Path, accessed_utc: str) -> bool:
    """Record a file already at its destination, without network; True if a manifest row was added."""
    path = raw_new / source.dest
    if not path.is_file():
        raise GenericError(f"{source.key}: file not found: {source.dest} (under raw_new)")
    try:
        datetime.strptime(accessed_utc, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError as exc:
        raise GenericError(f"{source.key}: access date must be YYYY-MM-DDTHH:MM:SSZ") from exc
    size = path.stat().st_size
    _say(f"{source.key}: {size} bytes, registered")
    return http.append_manifest(manifest, _row(source, "", size, http.sha256_file(path), accessed_utc))


def acquire(sources: list[Source], raw_new: Path, manifest: Path,
            accessed_utc: Mapping[str, str] | None = None) -> None:
    """Complete a set of sources: fetch or register only the ones not recorded yet.

    ``accessed_utc`` maps the key of a source supplied by hand to the date its file was obtained.
    """
    dates = accessed_utc or {}
    unknown = set(dates) - {s.key for s in sources if s.by_hand}
    if unknown:
        raise GenericError(f"access date given for no source supplied by hand: {', '.join(sorted(unknown))}")
    for source in sources:
        path = raw_new / source.dest
        if path.is_file() and http.manifest_has(manifest, source.dest, http.sha256_file(path)):
            _say(f"{source.key}: already registered")
        elif source.by_hand:
            if source.key not in dates:
                raise GenericError(f"{source.key}: the access date (UTC) of the file supplied by hand is required")
            register(source, raw_new, manifest, dates[source.key])
        elif path.is_file():
            raise GenericError(f"{source.key}: {source.dest} exists without a manifest row; it is neither "
                               "fetched again nor registered by guess")
        else:
            fetch(source, raw_new, manifest)


def catalog_sources(name: str, config_dir: Path) -> list[Source]:
    """Sources of a catalog of ``acquisition.yaml``, read from the ``sources`` of the file it names."""
    catalogs = yaml.safe_load((config_dir / "acquisition.yaml").read_text(encoding="utf-8"))["catalogs"]
    if name not in catalogs:
        raise GenericError(f"unknown catalog {name!r}; declared: {', '.join(catalogs)}")
    spec = catalogs[name]
    entries = yaml.safe_load((config_dir / spec["file"]).read_text(encoding="utf-8"))["sources"]
    return [
        Source(
            key=key, id=spec["id"], layer=spec["layer_prefix"] + key, url=e["url"],
            dest=f"{spec['subdir']}/{e['file']}", license=e["license"], note=spec["note"], mode=e["mode"],
            terms_acceptance_required=e.get("terms_acceptance_required", False),
            headers={"User-Agent": spec["user_agent_prefix"] + http.UA}, timeout_s=spec["timeout_s"],
        )
        for key, e in entries.items()
    ]


def main(argv=None) -> int:
    root = Path(__file__).resolve().parents[3]
    ap = argparse.ArgumentParser(prog="python -m gfb.acquisition.generic")
    ap.add_argument("catalog", help="name under 'catalogs' in config/acquisition.yaml")
    ap.add_argument("--accessed-utc", action="append", default=[], metavar="KEY=YYYY-MM-DDTHH:MM:SSZ",
                    help="access date of a file supplied by hand; repeat for each file")
    a = ap.parse_args(argv)
    bad = [x for x in a.accessed_utc if "=" not in x]
    if bad:
        ap.error(f"--accessed-utc needs KEY=date, got {bad[0]!r}")
    sources = catalog_sources(a.catalog, root / "config")
    s = load_settings(root / "config" / "settings.yaml")
    acquire(sources, s.data_dir("raw_new"), s.data_dir("manifests") / "raw_new_manifest.csv",
            accessed_utc=dict(x.split("=", 1) for x in a.accessed_utc))
    return 0


if __name__ == "__main__":
    sys.exit(main())
