"""Acquisition plan and downloader (no network: a local HTTP server stands in for the source)."""

import http.server
import threading
from pathlib import Path

import pytest

from gfb.acquisition import http as dl
from gfb.acquisition import items as plan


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

    def log_message(self, *a):
        pass

    def do_HEAD(self):
        self.send_response(200)
        self.send_header("Content-Length", str(len(self.payload)))
        self.end_headers()

    def do_GET(self):
        rng = self.headers.get("Range")
        start = int(rng.split("=")[1].split("-")[0]) if rng else 0
        self.send_response(206 if start else 200)
        self.send_header("Content-Length", str(len(self.payload) - start))
        self.end_headers()
        self.wfile.write(self.payload[start:])


@pytest.fixture()
def server():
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
    dl.append_manifest(m, {"id": "DL-X", "url_requested": server, "sha256": sha, "bytes": h.size})
    dl.append_manifest(m, {"id": "DL-Y"})
    lines = m.read_text().splitlines()
    assert lines[0].split(",")[:2] == ["id", "layer"] and len(lines) == 3


def test_download_rejects_a_size_mismatch(server, tmp_path):
    h = dl.head(server)
    bad = dl.Head(h.url_final, h.size + 5, h.content_type)
    with pytest.raises(dl.DownloadError):
        dl.download(tmp_path / "x.bin", bad, retries=2)
