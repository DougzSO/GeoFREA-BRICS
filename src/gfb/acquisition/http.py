"""Resumable download with a size check against the HEAD response and a manifest row.

Standard library only. The download goes to ``<dest>.part`` and is renamed after the size is
checked. A rerun resumes the partial file with a ``Range`` request, and a finished file whose
size matches the server is not downloaded again.
"""

from __future__ import annotations

import csv
import hashlib
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

UA = "gfb-acquisition/0.1"
MANIFEST_FIELDS = [
    "id", "layer", "country", "url_requested", "url_final", "dest", "bytes", "sha256",
    "accessed_utc", "license", "note",
]


class DownloadError(Exception):
    pass


@dataclass(frozen=True)
class Head:
    url_final: str
    size: int
    content_type: str


def head(url: str, timeout: float = 60.0) -> Head:
    """Final URL (after redirects) and size from a HEAD request; no body is transferred."""
    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            n = r.headers.get("Content-Length") or r.headers.get("x-goog-stored-content-length")
            if n is None:
                raise DownloadError(f"no size in HEAD for {url}")
            return Head(r.geturl(), int(n), r.headers.get("Content-Type", ""))
    except urllib.error.HTTPError as e:
        raise DownloadError(f"HEAD {url}: HTTP {e.code}") from e
    except urllib.error.URLError as e:
        raise DownloadError(f"HEAD {url}: {e.reason}") from e


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _say(msg: str) -> None:
    print(msg, flush=True)


def download(dest: Path, expected: Head, retries: int = 5, chunk: int = 1 << 20) -> str:
    """Download ``expected.url_final`` to ``dest`` with resume; returns the sha256.

    The stored bytes are requested (``Accept-Encoding: gzip``, no transparent decompression) so that
    the size equals the size reported by HEAD for objects stored compressed (Ember CSV files).

    Raises ``DownloadError`` if the final size differs from the HEAD size.
    """
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.is_file() and dest.stat().st_size == expected.size:
        _say(f"  already complete ({expected.size / 1e6:.1f} MB): {dest.name}")
        return sha256_file(dest)
    part = dest.with_name(dest.name + ".part")
    for attempt in range(1, retries + 1):
        have = part.stat().st_size if part.is_file() else 0
        if have > expected.size:
            part.unlink()
            have = 0
        if have < expected.size:
            req = urllib.request.Request(
                expected.url_final, headers={"User-Agent": UA, "Range": f"bytes={have}-", "Accept-Encoding": "gzip"}
            )
            try:
                with urllib.request.urlopen(req, timeout=120) as r:
                    if have and r.status != 206:  # server ignored the Range header: restart
                        part.unlink()
                        have = 0
                    last = time.time()
                    with open(part, "ab" if have else "wb") as f:
                        got = have
                        while True:
                            b = r.read(chunk)
                            if not b:
                                break
                            f.write(b)
                            got += len(b)
                            if time.time() - last > 10:
                                last = time.time()
                                _say(f"  {dest.name}: {got / 1e6:.0f}/{expected.size / 1e6:.0f} MB")
            except (urllib.error.URLError, OSError, TimeoutError) as e:
                _say(f"  attempt {attempt}/{retries} failed ({e}); resuming")
                time.sleep(min(30, 2**attempt))
                continue
        if part.is_file() and part.stat().st_size == expected.size:
            break
    else:
        raise DownloadError(f"{expected.url_final}: incomplete after {retries} attempts")
    part.replace(dest)
    if dest.stat().st_size != expected.size:
        raise DownloadError(f"{dest}: size {dest.stat().st_size} differs from HEAD {expected.size}")
    return sha256_file(dest)


def append_manifest(path: Path, row: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    new = not path.is_file()
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=MANIFEST_FIELDS, lineterminator="\n")
        if new:
            w.writeheader()
        w.writerow({k: row.get(k, "") for k in MANIFEST_FIELDS})


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
