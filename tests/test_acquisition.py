"""Acquisition plan and downloader (no network: a local HTTP server stands in for the source)."""

import http.server
import threading
from pathlib import Path

import pytest

from gfb.acquisition import http as dl
from gfb.acquisition import items as plan
from gfb.acquisition.gsa import RangeFile


def test_items_match_the_approved_plan():
    its = plan.all_items()
    assert {i.id for i in its} <= set(plan.APPROVED_IDS)
    assert not ({i.id for i in its} & set(plan.STRUCK_IDS))
    # DL-01: three classes for each of CHN, RUS, ZAF
    cf = [i for i in its if i.id == "DL-01"]
    assert len(cf) == 9 and {i.country for i in cf} == {"CHN", "RUS", "ZAF"}
    # DL-02: only the two Kaliningrad tiles, none from Chukotka
    wc = [i.url for i in its if i.id == "DL-02"]
    assert len(wc) == 2 and all(("N54E018" in u or "N54E021" in u) for u in wc)
    assert len([i for i in its if i.id == "DL-04"]) == 9
    assert [i.country for i in its if i.id == "DL-08"] == ["ZAF"]
    # every item has a license and a destination inside raw_new
    assert all(i.license and not Path(i.dest).is_absolute() for i in its)


class _Handler(http.server.BaseHTTPRequestHandler):
    payload = bytes(range(256)) * 4096  # 1 MiB
    retry_count = 0

    def log_message(self, *a):
        pass

    def do_HEAD(self):
        self.send_response(200)
        self.send_header("Content-Length", str(len(self.payload)))
        self.end_headers()

    def do_GET(self):
        if self.path == "/retry" and type(self).retry_count == 0:
            type(self).retry_count += 1
            self.send_response(503)
            self.end_headers()
            return

        if self.path in ("/redirect", "/redirect-escape"):
            self.send_response(302)
            if self.path == "/redirect":
                location = (
                    f"http://127.0.0.1:{self.server.server_port}/f.bin"
                )
            else:
                location = "http://example.com/outside"
            self.send_header("Location", location)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return

        rng = self.headers.get("Range")
        start = int(rng.split("=")[1].split("-")[0]) if rng else 0

        if self.path == "/ignore-range":
            start = 0
            body = self.payload
            self.send_response(200)
        elif rng:
            end_text = rng.split("=")[1].split("-")[1]
            end = int(end_text) if end_text else len(self.payload) - 1
            end = min(end, len(self.payload) - 1)
            body = self.payload[start:end + 1]
            reported_start = start + 1 if self.path == "/bad-range" else start
            self.send_response(206)
            self.send_header(
                "Content-Range",
                f"bytes {reported_start}-{end}/{len(self.payload)}",
            )
        else:
            body = self.payload
            self.send_response(200)

        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


@pytest.fixture()
def server():
    _Handler.retry_count = 0
    srv = http.server.HTTPServer(("127.0.0.1", 0), _Handler)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{srv.server_port}/f.bin"
    srv.shutdown()


def test_download_checks_size_resumes_and_writes_manifest(server, tmp_path):
    h = dl.head(server)
    assert h.size == len(_Handler.payload)
    dest = tmp_path / "a" / "f.bin"
    part = dest.with_name("f.bin.part")
    part.parent.mkdir()
    part.write_bytes(_Handler.payload[:1000])  # interrupted earlier
    sha = dl.download(dest, h)
    assert dest.read_bytes() == _Handler.payload and not part.exists()
    assert sha == dl.sha256_file(dest)
    assert dl.download(dest, h) == sha  # a complete file is not fetched again
    m = tmp_path / "m.csv"
    dl.append_manifest(m, {"id": "DL-X", "url_requested": server, "dest": "a/f.bin", "sha256": sha, "bytes": h.size})
    dl.append_manifest(m, {"id": "DL-Y", "dest": "a/g.bin", "sha256": sha})
    lines = m.read_text().splitlines()
    assert lines[0].split(",")[:2] == ["id", "layer"] and len(lines) == 3


def test_download_rejects_a_size_mismatch(server, tmp_path):
    h = dl.head(server)
    bad = dl.Head(h.url_final, h.size + 5, h.content_type)
    with pytest.raises(dl.DownloadError):
        dl.download(tmp_path / "x.bin", bad, retries=2)


def test_url_policy_allows_https_and_loopback_only(server):
    assert dl.validate_url("https://example.com/file") == "https://example.com/file"
    assert dl.validate_url(server) == server
    with pytest.raises(dl.DownloadError):
        dl.validate_url("http://example.com/file")


def test_redirect_policy_blocks_downgrade_and_loopback_escape(server):
    with pytest.raises(dl.DownloadError, match="downgrade"):
        dl.validate_redirect("https://example.com/a", "http://example.com/a")
    with pytest.raises(dl.DownloadError):
        dl.validate_redirect(server, "http://example.com/a")


def test_fetch_bytes_retries_transient_http_error(server):
    retry_url = server.rsplit("/", 1)[0] + "/retry"
    body, final_url = dl.fetch_bytes(retry_url, retries=2, backoff=0)
    assert body == _Handler.payload
    assert final_url == retry_url
    assert _Handler.retry_count == 1


def test_fetch_bytes_enforces_response_size_limit(server):
    with pytest.raises(dl.DownloadError, match="size limit"):
        dl.fetch_bytes(server, max_bytes=1024)


def test_atomic_write_bytes_replaces_file_without_leaving_part(tmp_path):
    dest = tmp_path / "nested" / "result.bin"
    dest.parent.mkdir()
    dest.write_bytes(b"old")
    dl.atomic_write_bytes(dest, b"complete new content")
    assert dest.read_bytes() == b"complete new content"
    assert not dest.with_name(dest.name + ".part").exists()

def test_fetch_range_requires_exact_partial_response(server):
    body = dl.fetch_range(server, 123, 456, len(_Handler.payload))
    assert body == _Handler.payload[123:457]


def test_fetch_range_rejects_server_ignoring_range(server):
    url = server.rsplit("/", 1)[0] + "/ignore-range"
    with pytest.raises(dl.DownloadError, match="expected 206"):
        dl.fetch_range(url, 0, 99, len(_Handler.payload))


def test_download_rejects_inconsistent_content_range(server, tmp_path):
    url = server.rsplit("/", 1)[0] + "/bad-range"
    h = dl.head(url)
    dest = tmp_path / "bad.bin"
    part = dest.with_name("bad.bin.part")
    part.write_bytes(_Handler.payload[:1000])

    with pytest.raises(dl.DownloadError, match="Content-Range mismatch"):
        dl.download(dest, h, retries=2)


def test_download_restarts_when_server_ignores_range(server, tmp_path):
    url = server.rsplit("/", 1)[0] + "/ignore-range"
    h = dl.head(url)
    dest = tmp_path / "restart.bin"
    part = dest.with_name("restart.bin.part")
    part.write_bytes(_Handler.payload[:1000])

    sha = dl.download(dest, h, retries=2)
    assert dest.read_bytes() == _Handler.payload
    assert sha == dl.sha256_file(dest)
    assert not part.exists()


def test_redirect_location_captures_and_validates_target(server):
    base = server.rsplit("/", 1)[0]
    assert dl.redirect_location(base + "/redirect") == server
    with pytest.raises(dl.DownloadError):
        dl.redirect_location(base + "/redirect-escape")


def test_gsa_rangefile_reads_only_requested_ranges(server):
    stream = RangeFile(server, len(_Handler.payload))
    assert stream.read(10) == _Handler.payload[:10]
    assert stream.tell() == 10

    assert stream.seek(20) == 20
    assert stream.read(5) == _Handler.payload[20:25]

    assert stream.seek(-5, 2) == len(_Handler.payload) - 5
    assert stream.read(10) == _Handler.payload[-5:]
    assert stream.bytes_transferred == 20


def test_atomic_output_preserves_existing_destination_on_failure(tmp_path):
    dest = tmp_path / "stable.bin"
    dest.write_bytes(b"original")
    before = set(dest.parent.glob(f".{dest.name}.*.tmp"))

    with pytest.raises(RuntimeError, match="simulated writer failure"), dl.atomic_output(dest) as stream:
        stream.write(b"partial replacement")
        raise RuntimeError("simulated writer failure")

    assert dest.read_bytes() == b"original"
    assert set(dest.parent.glob(f".{dest.name}.*.tmp")) == before
