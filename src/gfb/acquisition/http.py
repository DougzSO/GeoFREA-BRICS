"""Resumable download with a size check against the HEAD response and a manifest row.

Standard library only. The download goes to ``<dest>.part`` and is renamed after the size is
checked. A rerun resumes the partial file with a ``Range`` request, and a finished file whose
size matches the server is not downloaded again.
"""

from __future__ import annotations

import csv
import hashlib
import io
import ipaddress
import os
import re
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

UA = "gfb-acquisition/0.1"
MANIFEST_FIELDS = [
    "id", "layer", "country", "url_requested", "url_final", "dest", "bytes", "sha256",
    "accessed_utc", "license", "note",
]


class DownloadError(Exception):
    pass


class ManifestError(DownloadError):
    pass


_RETRYABLE_HTTP_STATUS = {429, 500, 502, 503, 504}


def _is_loopback(host: str | None) -> bool:
    if not host:
        return False
    if host.lower() == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def validate_url(url: str) -> str:
    """Allow HTTPS URLs; allow cleartext HTTP only for loopback test servers."""
    if not isinstance(url, str) or not url.strip():
        raise DownloadError("URL must be a non-empty string")
    try:
        parsed = urllib.parse.urlsplit(url)
        host = parsed.hostname
        _ = parsed.port  # also validates malformed ports
    except ValueError as exc:
        raise DownloadError(f"Invalid URL: {url!r}") from exc
    if not host or parsed.username is not None or parsed.password is not None:
        raise DownloadError("URL must have a host and must not contain credentials")
    scheme = parsed.scheme.lower()
    if scheme == "https":
        return url
    if scheme == "http" and _is_loopback(host):
        return url
    raise DownloadError("Only HTTPS URLs are allowed (HTTP is reserved for loopback tests)")


def validate_redirect(source_url: str, target_url: str) -> str:
    """Validate a redirect and reject HTTPS downgrade or loopback escape."""
    validate_url(source_url)
    try:
        source = urllib.parse.urlsplit(source_url)
        target = urllib.parse.urlsplit(target_url)
        source_host = source.hostname
        target_host = target.hostname
    except ValueError as exc:
        raise DownloadError("Invalid redirect URL") from exc

    if source.scheme.lower() == "https" and target.scheme.lower() != "https":
        raise DownloadError(
            f"Blocked HTTPS downgrade redirect: {source_url} -> {target_url}"
        )
    if (
        source.scheme.lower() == "http"
        and _is_loopback(source_host)
        and not _is_loopback(target_host)
    ):
        raise DownloadError("Loopback test server cannot redirect to a non-loopback host")
    return validate_url(target_url)


class _SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        validate_redirect(req.full_url, newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def open_url(request: urllib.request.Request, timeout: float = 60.0):
    """Open a request with URL validation and downgrade-safe redirects."""
    validate_url(request.full_url)
    opener = urllib.request.build_opener(_SafeRedirectHandler())
    return opener.open(request, timeout=timeout)


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def redirect_location(url: str, timeout: float = 60.0) -> str:
    """Capture and validate a redirect target without following it."""
    validate_url(url)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    opener = urllib.request.build_opener(_NoRedirectHandler())

    try:
        response = opener.open(req, timeout=timeout)
    except urllib.error.HTTPError as exc:
        try:
            if exc.code not in (301, 302, 303, 307, 308):
                raise DownloadError(f"Expected redirect from {url}; got HTTP {exc.code}") from exc
            location = exc.headers.get("Location")
            if not location:
                raise DownloadError(f"Redirect from {url} has no Location header") from exc
            target = urllib.parse.urljoin(url, location)
            return validate_redirect(url, target)
        finally:
            exc.close()

    response.close()
    raise DownloadError(f"Expected redirect from {url}, but the server returned a response")


@dataclass(frozen=True)
class Head:
    url_final: str
    size: int
    content_type: str


def head(url: str, timeout: float = 60.0) -> Head:
    """Final URL (after redirects) and size from a HEAD request; no body is transferred."""
    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": UA})
    try:
        with open_url(req, timeout=timeout) as r:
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




def fetch_bytes(
    url: str,
    timeout: float = 60.0,
    retries: int = 5,
    chunk: int = 1 << 20,
    max_bytes: int = 256 * 1024 * 1024,
    backoff: float = 1.0,
    headers: Mapping[str, str] | None = None,
) -> tuple[bytes, str]:
    """Fetch a bounded response with HTTPS validation and finite transient retries."""
    validate_url(url)
    if retries < 1 or chunk < 1 or max_bytes < 1 or backoff < 0:
        raise ValueError("retries, chunk and max_bytes must be positive; backoff must be non-negative")

    request_headers = {"User-Agent": UA}
    if headers:
        request_headers.update(headers)

    last_error = None
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(url, headers=request_headers)
            with open_url(req, timeout=timeout) as response:
                final_url = validate_redirect(url, response.geturl())
                raw_length = response.headers.get("Content-Length")
                if raw_length is not None:
                    try:
                        declared_length = int(raw_length)
                    except ValueError as exc:
                        raise DownloadError(f"Invalid Content-Length from {final_url}") from exc
                    if declared_length < 0 or declared_length > max_bytes:
                        raise DownloadError(
                            f"Response exceeds size limit ({declared_length} > {max_bytes} bytes)"
                        )

                chunks = []
                total = 0
                while True:
                    block = response.read(chunk)
                    if not block:
                        break
                    total += len(block)
                    if total > max_bytes:
                        raise DownloadError(
                            f"Response exceeds size limit while reading ({total} > {max_bytes} bytes)"
                        )
                    chunks.append(block)

                if raw_length is not None and total != declared_length:
                    raise DownloadError(
                        f"Incomplete response from {final_url}: got {total}, expected {declared_length} bytes"
                    )
                return b"".join(chunks), final_url

        except urllib.error.HTTPError as exc:
            if exc.code not in _RETRYABLE_HTTP_STATUS:
                raise DownloadError(f"GET {url}: HTTP {exc.code}") from exc
            last_error = exc
        except (urllib.error.URLError, OSError, TimeoutError) as exc:
            last_error = exc

        if attempt < retries:
            delay = min(30.0, backoff * (2 ** (attempt - 1)))
            _say(f"  GET attempt {attempt}/{retries} failed ({last_error}); retrying in {delay:g}s")
            time.sleep(delay)

    raise DownloadError(f"GET {url}: failed after {retries} attempts ({last_error})") from last_error


def _parse_content_range(value: str) -> tuple[int, int, int]:
    """Parse a concrete byte Content-Range header."""
    match = re.fullmatch(r"bytes\s+(\d+)-(\d+)/(\d+)", value.strip(), re.IGNORECASE)
    if not match:
        raise DownloadError(f"Invalid or incomplete Content-Range: {value!r}")
    return tuple(int(part) for part in match.groups())


def fetch_range(
    url: str,
    start: int,
    end: int,
    total_size: int,
    timeout: float = 120.0,
    retries: int = 5,
    chunk: int = 1 << 20,
    backoff: float = 1.0,
) -> bytes:
    """Fetch exactly one byte range; reject 200/full-body fallbacks and mismatched ranges."""
    validate_url(url)
    if (
        retries < 1
        or chunk < 1
        or backoff < 0
        or start < 0
        or end < start
        or total_size <= end
    ):
        raise ValueError("Invalid range, total size, retry count, chunk size or backoff")

    expected_length = end - start + 1
    expected_range = (start, end, total_size)
    last_error = None

    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(
                url,
                headers={
                    "User-Agent": UA,
                    "Range": f"bytes={start}-{end}",
                    "Accept-Encoding": "identity",
                },
            )
            with open_url(req, timeout=timeout) as response:
                if response.status != 206:
                    raise DownloadError(
                        f"Range request {start}-{end} returned HTTP {response.status}, expected 206"
                    )

                raw_range = response.headers.get("Content-Range")
                if raw_range is None or _parse_content_range(raw_range) != expected_range:
                    raise DownloadError(
                        f"Range mismatch for {url}: received {raw_range!r}, expected {expected_range}"
                    )

                raw_length = response.headers.get("Content-Length")
                if raw_length is not None:
                    try:
                        declared_length = int(raw_length)
                    except ValueError as exc:
                        raise DownloadError(f"Invalid Content-Length from {url}") from exc
                    if declared_length != expected_length:
                        raise DownloadError(
                            f"Range Content-Length mismatch: {declared_length} != {expected_length}"
                        )

                chunks = []
                received = 0
                while True:
                    block = response.read(min(chunk, expected_length - received + 1))
                    if not block:
                        break
                    received += len(block)
                    if received > expected_length:
                        raise DownloadError(
                            f"Range response exceeded requested size ({received} > {expected_length})"
                        )
                    chunks.append(block)

                if received != expected_length:
                    raise urllib.error.URLError(
                        f"Incomplete range response: got {received}, expected {expected_length}"
                    )
                return b"".join(chunks)

        except urllib.error.HTTPError as exc:
            if exc.code not in _RETRYABLE_HTTP_STATUS:
                raise DownloadError(f"Range GET {url}: HTTP {exc.code}") from exc
            last_error = exc
        except (urllib.error.URLError, OSError, TimeoutError) as exc:
            last_error = exc

        if attempt < retries:
            delay = min(30.0, backoff * (2 ** (attempt - 1)))
            _say(f"  Range attempt {attempt}/{retries} failed ({last_error}); retrying in {delay:g}s")
            time.sleep(delay)

    raise DownloadError(
        f"Range GET {url} bytes={start}-{end}: failed after {retries} attempts ({last_error})"
    ) from last_error


@contextmanager
def atomic_output(dest: Path):
    """Yield a unique same-directory temporary stream and replace only on success."""
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(
        prefix=f".{dest.name}.",
        suffix=".tmp",
        dir=dest.parent,
    )
    temp = Path(temp_name)

    try:
        with os.fdopen(fd, "wb") as stream:
            yield stream
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, dest)
    except BaseException:
        try:
            os.close(fd)
        except OSError:
            pass
        raise
    finally:
        temp.unlink(missing_ok=True)


def atomic_write_bytes(dest: Path, body: bytes) -> None:
    """Write bytes through a unique same-directory temporary file and atomic replace."""
    if not isinstance(body, bytes):
        raise TypeError("body must be bytes")
    with atomic_output(dest) as stream:
        stream.write(body)


def _say(msg: str) -> None:
    print(msg, flush=True)


def download(dest: Path, expected: Head, retries: int = 5, chunk: int = 1 << 20) -> str:
    """Resume a download only when the server confirms the exact requested byte range."""
    if retries < 1 or chunk < 1 or expected.size < 0:
        raise ValueError("retries and chunk must be positive and expected.size non-negative")
    validate_url(expected.url_final)

    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)

    if expected.size == 0:
        atomic_write_bytes(dest, b"")
        return sha256_file(dest)

    if dest.is_file() and dest.stat().st_size == expected.size:
        _say(f"  already complete ({expected.size / 1e6:.1f} MB): {dest.name}")
        return sha256_file(dest)

    part = dest.with_name(dest.name + ".part")
    last_error = None

    for attempt in range(1, retries + 1):
        have = part.stat().st_size if part.is_file() else 0

        if have > expected.size:
            part.unlink()
            have = 0

        if have == expected.size:
            break

        headers = {"User-Agent": UA, "Accept-Encoding": "gzip"}
        if have:
            headers["Range"] = f"bytes={have}-"

        try:
            req = urllib.request.Request(expected.url_final, headers=headers)
            with open_url(req, timeout=120) as response:
                if response.status == 206:
                    if have == 0:
                        raise DownloadError("Unexpected HTTP 206 for a request without Range")
                    raw_range = response.headers.get("Content-Range")
                    wanted = (have, expected.size - 1, expected.size)
                    if raw_range is None or _parse_content_range(raw_range) != wanted:
                        raise DownloadError(
                            f"Resume Content-Range mismatch: received {raw_range!r}, expected {wanted}"
                        )
                    base = have
                    mode = "ab"
                    expected_response = expected.size - have
                elif response.status == 200:
                    # The origin ignored Range. Restart from byte zero, never append.
                    base = 0
                    mode = "wb"
                    expected_response = expected.size
                else:
                    raise DownloadError(
                        f"GET {expected.url_final}: unexpected HTTP {response.status}"
                    )

                raw_length = response.headers.get("Content-Length")
                if raw_length is not None:
                    try:
                        declared_length = int(raw_length)
                    except ValueError as exc:
                        raise DownloadError("Invalid download Content-Length") from exc
                    if declared_length != expected_response:
                        raise DownloadError(
                            f"Download Content-Length mismatch: {declared_length} != {expected_response}"
                        )

                received = base
                with open(part, mode) as stream:
                    while True:
                        block = response.read(chunk)
                        if not block:
                            break
                        received += len(block)
                        if received > expected.size:
                            raise DownloadError(
                                f"{dest.name}: response exceeds expected size {expected.size}"
                            )
                        stream.write(block)
                    stream.flush()
                    os.fsync(stream.fileno())

                if received == expected.size:
                    break
                last_error = DownloadError(
                    f"Incomplete response: got {received}, expected {expected.size} bytes"
                )

        except urllib.error.HTTPError as exc:
            if exc.code not in _RETRYABLE_HTTP_STATUS:
                raise DownloadError(f"GET {expected.url_final}: HTTP {exc.code}") from exc
            last_error = exc
        except (urllib.error.URLError, OSError, TimeoutError) as exc:
            last_error = exc

        if attempt < retries:
            delay = min(30.0, 2 ** (attempt - 1))
            _say(f"  attempt {attempt}/{retries} failed ({last_error}); resuming in {delay:g}s")
            time.sleep(delay)

    if not part.is_file() or part.stat().st_size != expected.size:
        actual = part.stat().st_size if part.is_file() else 0
        raise DownloadError(
            f"{expected.url_final}: incomplete after {retries} attempts "
            f"(got {actual}, expected {expected.size}; last error={last_error})"
        )

    part.replace(dest)
    if dest.stat().st_size != expected.size:
        raise DownloadError(f"{dest}: size {dest.stat().st_size} differs from HEAD {expected.size}")
    return sha256_file(dest)


def manifest_has(path: Path, dest: str, sha256: str) -> bool:
    """True if ``dest`` is recorded with this hash; a row of ``dest`` with another hash raises."""
    if not path.is_file() or path.stat().st_size == 0:
        return False
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != MANIFEST_FIELDS:
            raise ManifestError(f"{path.name}: unexpected header")
        hashes = {r["sha256"] for r in reader if r["dest"] == dest}
    if hashes - {sha256}:
        raise ManifestError(f"{path.name}: {dest} is recorded with another sha256")
    return bool(hashes)


def append_manifest(path: Path, row: dict) -> bool:
    """Add the row of a new ``dest`` and return True; the same hash again adds nothing.

    The manifest is replaced in one atomic step and the existing bytes are kept as they are.
    """
    dest, sha = row.get("dest"), row.get("sha256")
    if not dest or not sha:
        raise ManifestError("a manifest row needs dest and sha256")
    if manifest_has(path, dest, sha):
        return False
    old = path.read_bytes() if path.is_file() else b""
    out = io.StringIO(newline="")
    w = csv.DictWriter(out, fieldnames=MANIFEST_FIELDS, lineterminator="\n")
    if not old:
        w.writeheader()
    w.writerow({k: row.get(k, "") for k in MANIFEST_FIELDS})
    if old and not old.endswith(b"\n"):
        old += b"\n"
    atomic_write_bytes(path, old + out.getvalue().encode("utf-8"))
    return True


def utc_now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
