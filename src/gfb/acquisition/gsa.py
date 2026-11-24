"""Global Solar Atlas long-term GHI (and the PVOUT of the same package) for the five countries (OQ-26, D-41).

``python -m gfb.acquisition.gsa [--countries ZAF,BRA,IND,CHN,RUS] [--members GHI.tif,PVOUT.tif] [--list-only]``

The country package (``api.globalsolaratlas.info/download/{Country}`` catalog, then the file name of the catalog) is a zip of one to
1.4 GB. The signed redirect (S3, 15 minutes) is read with HTTP ``Range`` requests: only the zip directory and the requested members are
transferred, so a package is never downloaded whole. Every extracted file gets a manifest row (url without the signature, bytes, sha256,
accessed_utc, license). Standard library only.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

from gfb.acquisition.http import MANIFEST_FIELDS, UA, sha256_file
from gfb.core.config import load_settings

API = "https://api.globalsolaratlas.info/download"
LICENSE = "Global Solar Atlas 2.0, World Bank Group / Solargis, CC BY 4.0"
# Catalog names of the five countries (the catalog answers to the English name, not to the ISO code).
CATALOG_NAME = {"BRA": "Brazil", "RUS": "Russian Federation", "IND": "India", "CHN": "China", "ZAF": "South Africa"}
PACKAGE_MARK = "LTAym_AvgDailyTotals"      # daily totals, the unit of the PVOUT already in use (kWh/kWp/day, kWh/m2/day)
PACKAGE_KIND = "GEOTIFF"


def _say(msg: str) -> None:
    print(msg, flush=True)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def catalog(name: str) -> List[Dict[str, object]]:
    req = urllib.request.Request(f"{API}/{urllib.parse.quote(name)}", headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode("utf-8"))


def package_file(name: str) -> Dict[str, object]:
    hits = [f for f in catalog(name) if PACKAGE_MARK in f["name"] and f["name"].endswith(f"{PACKAGE_KIND}.zip")]
    if len(hits) != 1:
        raise RuntimeError(f"{name}: expected one {PACKAGE_MARK} {PACKAGE_KIND} package, found {[h['name'] for h in hits]}")
    return hits[0]


def signed_url(name: str, filename: str) -> str:
    """The 302 target of the download endpoint (a signed S3 URL, valid 15 minutes)."""
    opener = urllib.request.build_opener(_NoRedirect)
    req = urllib.request.Request(f"{API}/{urllib.parse.quote(name)}/{urllib.parse.quote(filename)}", headers={"User-Agent": UA})
    try:
        opener.open(req, timeout=60)
    except urllib.error.HTTPError as e:
        if e.code in (301, 302, 303, 307) and e.headers.get("Location"):
            return e.headers["Location"]
        raise
    raise RuntimeError("the download endpoint did not redirect")


class RangeFile:
    """Read-only seekable file over HTTP ``Range`` requests (enough for ``zipfile``)."""

    def __init__(self, url: str, size: int):
        self.url, self.size, self.pos = url, size, 0
        self.bytes_transferred = 0

    def seekable(self) -> bool:
        return True

    def tell(self) -> int:
        return self.pos

    def seek(self, off: int, whence: int = 0) -> int:
        self.pos = off if whence == 0 else self.pos + off if whence == 1 else self.size + off
        return self.pos

    def read(self, n: int = -1) -> bytes:
        if n < 0 or self.pos + n > self.size:
            n = self.size - self.pos
        if n <= 0:
            return b""
        end = self.pos + n - 1
        for attempt in range(5):
            try:
                req = urllib.request.Request(self.url, headers={"User-Agent": UA, "Range": f"bytes={self.pos}-{end}"})
                with urllib.request.urlopen(req, timeout=120) as r:
                    data = r.read()
                break
            except (urllib.error.URLError, TimeoutError, ConnectionError):
                if attempt == 4:
                    raise
                time.sleep(2 * (attempt + 1))
        self.pos += len(data)
        self.bytes_transferred += len(data)
        return data


def open_package(url: str, size: int) -> zipfile.ZipFile:
    return zipfile.ZipFile(RangeFile(url, size))


def append_manifest(path: Path, rows: List[Dict[str, object]]) -> None:
    new = not path.is_file()
    with open(path, "a", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=MANIFEST_FIELDS)
        if new:
            w.writeheader()
        w.writerows(rows)


def main(argv=None) -> int:
    root = Path(__file__).resolve().parents[3]
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(root / "config" / "settings.yaml"))
    ap.add_argument("--countries", default="")
    ap.add_argument("--members", default="GHI.tif,PVOUT.tif", help="zip members to extract (exact file names)")
    ap.add_argument("--list-only", action="store_true", help="list the members of each package without extracting")
    a = ap.parse_args(argv)
    s = load_settings(Path(a.config))
    isos = [x for x in a.countries.split(",") if x] or [c.iso3 for c in s.countries]
    members = [m for m in a.members.split(",") if m]
    out_root = s.data_dir("raw_new") / "gsa_country"
    man = s.data_dir("manifests") / "raw_new_manifest.csv"
    for iso in isos:
        name = CATALOG_NAME[iso]
        f = package_file(name)
        url = signed_url(name, f["name"])
        _say(f"== {iso}: {f['name']} ({int(f['size']) / 1e6:.0f} MB, never downloaded whole)")
        rf = RangeFile(url, int(f["size"]))
        zf = zipfile.ZipFile(rf)
        if a.list_only:
            for zi in zf.infolist():
                if zi.filename.lower().endswith((".tif", ".tiff")):
                    _say(f"   {zi.filename}: {zi.file_size / 1e6:.1f} MB (stored {zi.compress_size / 1e6:.1f} MB, method {zi.compress_type})")
            _say(f"   transferred {rf.bytes_transferred / 1e6:.2f} MB")
            continue
        rows = []
        for m in members:
            hit = [zi for zi in zf.infolist() if Path(zi.filename).name == m]
            if len(hit) != 1:
                raise RuntimeError(f"{iso}: member {m} found {len(hit)} times in {f['name']}")
            zi = hit[0]
            dest = out_root / iso / m
            dest.parent.mkdir(parents=True, exist_ok=True)
            if dest.is_file() and dest.stat().st_size == zi.file_size:
                _say(f"   already complete: {dest.name}")
            else:
                t0 = time.time()
                part = dest.with_name(dest.name + ".part")
                with zf.open(zi) as src, open(part, "wb") as dst:
                    done = 0
                    while True:
                        b = src.read(1 << 22)
                        if not b:
                            break
                        dst.write(b)
                        done += len(b)
                        _say(f"   {m}: {done / 1e6:.0f}/{zi.file_size / 1e6:.0f} MB ({time.time() - t0:.0f}s)")
                if part.stat().st_size != zi.file_size:
                    raise RuntimeError(f"{iso} {m}: size {part.stat().st_size} differs from the zip entry {zi.file_size}")
                part.replace(dest)
            rows.append({"id": "DL-09", "layer": f"gsa_{Path(m).stem.lower()}_daily", "country": iso,
                         "url_requested": f"{API}/{urllib.parse.quote(name)}/{urllib.parse.quote(f['name'])}#member={zi.filename}",
                         "url_final": urllib.parse.urlsplit(url)._replace(query="", fragment="").geturl() + f"#member={zi.filename}",
                         "dest": f"gsa_country/{iso}/{m}", "bytes": dest.stat().st_size, "sha256": sha256_file(dest),
                         "accessed_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "license": LICENSE,
                         "note": f"extracted by HTTP range from the country package {f['name']} ({int(f['size'])} bytes, catalog date {f['lastModified']}); signed URL query not stored"})
        append_manifest(man, rows)
        _say(f"   {iso}: {rf.bytes_transferred / 1e6:.0f} MB transferred in total")
    return 0


if __name__ == "__main__":
    sys.exit(main())
