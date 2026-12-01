"""Generic acquisition and the manifest keyed by ``dest`` (no network: a loopback server stands in)."""

import csv
import hashlib
import http.server
import threading
from pathlib import Path
from types import SimpleNamespace
from typing import ClassVar

import pytest

from gfb.acquisition import http as dl
from gfb.economics import anchors as A
from gfb.economics import wdi as W

ROOT = Path(__file__).resolve().parents[1]
WDI_BODY = b'[{"page": 1}, [{"date": "2024", "value": 2.0}]]'


class _Handler(http.server.BaseHTTPRequestHandler):
    requests: ClassVar[list] = []
    body = WDI_BODY

    def log_message(self, *a):
        pass

    def do_GET(self):
        type(self).requests.append(self.path)
        self.send_response(200)
        self.send_header("Content-Length", str(len(self.body)))
        self.end_headers()
        self.wfile.write(self.body)


@pytest.fixture()
def base():
    _Handler.requests = []
    _Handler.body = WDI_BODY
    srv = http.server.HTTPServer(("127.0.0.1", 0), _Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_port}"
    srv.shutdown()


def _row(**kw):
    return {"id": "DL-X", "dest": "a/f.bin", "sha256": "1" * 64, "bytes": 3,
            "accessed_utc": "2026-01-01T00:00:00Z", "license": "x", **kw}


def _rows(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


# T2
def test_same_file_twice_keeps_one_row_with_the_original_date(tmp_path):
    man = tmp_path / "m.csv"
    dl.append_manifest(man, _row())
    before = man.read_bytes()
    dl.append_manifest(man, _row(accessed_utc="2026-02-02T00:00:00Z"))
    assert man.read_bytes() == before
    assert [r["accessed_utc"] for r in _rows(man)] == ["2026-01-01T00:00:00Z"]


# T3
def test_changed_file_under_the_same_dest_is_an_error(tmp_path):
    man = tmp_path / "m.csv"
    dl.append_manifest(man, _row())
    before = man.read_bytes()
    with pytest.raises(dl.DownloadError, match="another sha256"):
        dl.append_manifest(man, _row(sha256="2" * 64))
    assert man.read_bytes() == before


def test_a_row_without_dest_or_hash_is_an_error(tmp_path):
    man = tmp_path / "m.csv"
    for bad in (_row(dest=""), _row(sha256="")):
        with pytest.raises(dl.DownloadError, match="dest and sha256"):
            dl.append_manifest(man, bad)
    assert not man.exists()


def test_a_new_row_leaves_the_existing_bytes_unchanged(tmp_path):
    man = tmp_path / "m.csv"
    old = (",".join(dl.MANIFEST_FIELDS) + "\r\n" + "DL-09,l,BRA,u,u,g/a.tif,1," + "3" * 64 + ",d,x,\r\n").encode()
    man.write_bytes(old)
    dl.append_manifest(man, _row())
    assert man.read_bytes().startswith(old)
    assert [r["dest"] for r in _rows(man)] == ["g/a.tif", "a/f.bin"]


def test_a_manifest_with_another_header_is_an_error(tmp_path):
    man = tmp_path / "m.csv"
    man.write_bytes(b"id,dest\nDL-X,a/f.bin\n")
    with pytest.raises(dl.DownloadError, match="header"):
        dl.append_manifest(man, _row())
    assert man.read_bytes() == b"id,dest\nDL-X,a/f.bin\n"


# T12
def test_failure_while_writing_leaves_the_previous_manifest(tmp_path, monkeypatch):
    man = tmp_path / "m.csv"
    dl.append_manifest(man, _row())
    before = man.read_bytes()

    def fail(*a, **k):
        raise OSError("simulated failure")

    monkeypatch.setattr(dl.os, "replace", fail)
    with pytest.raises(OSError, match="simulated failure"):
        dl.append_manifest(man, _row(dest="a/g.bin"))
    assert man.read_bytes() == before
    assert sorted(p.name for p in tmp_path.iterdir()) == ["m.csv"]


# T4
@pytest.mark.parametrize("kw", [{"mode": "manual"}, {"mode": "api", "terms_acceptance_required": True}])
def test_fetch_of_a_manual_or_terms_source_sends_no_request(base, tmp_path, kw):
    from gfb.acquisition import generic as G

    source = G.Source(key="K", id="DL-X", layer="l", url=base + "/f", dest="a/f.bin", license="x", note="", **kw)
    with pytest.raises(G.GenericError, match="never fetched"):
        G.fetch(source, tmp_path / "raw_new", tmp_path / "m.csv")
    assert _Handler.requests == []
    assert not (tmp_path / "m.csv").exists() and not (tmp_path / "raw_new").exists()


def test_fetch_does_not_replace_a_file_whose_source_changed(base, tmp_path):
    from gfb.acquisition import generic as G

    raw, man = tmp_path / "raw_new", tmp_path / "m.csv"
    source = G.Source(key="K", id="DL-X", layer="l", url=base + "/f", dest="a/f.bin", license="x", note="", mode="api")
    assert G.fetch(source, raw, man) is True
    assert G.fetch(source, raw, man) is False
    before = man.read_bytes()
    _Handler.body = b"changed"
    with pytest.raises(dl.DownloadError, match="another sha256"):
        G.fetch(source, raw, man)
    assert (raw / "a" / "f.bin").read_bytes() == WDI_BODY and man.read_bytes() == before


def test_acquire_refuses_a_file_without_a_manifest_row(base, tmp_path):
    from gfb.acquisition import generic as G

    raw = tmp_path / "raw_new"
    (raw / "a").mkdir(parents=True)
    (raw / "a" / "f.bin").write_bytes(b"unknown")
    source = G.Source(key="K", id="DL-X", layer="l", url=base + "/f", dest="a/f.bin", license="x", note="", mode="api")
    with pytest.raises(G.GenericError, match="without a manifest row"):
        G.acquire([source], raw, tmp_path / "m.csv")
    assert _Handler.requests == [] and (raw / "a" / "f.bin").read_bytes() == b"unknown"


# T13
def test_the_anchor_catalog_marks_the_author_supplied_files_as_manual():
    from gfb.acquisition import generic as G

    sources = {s.key: s for s in G.catalog_sources("anchors", ROOT / "config")}
    assert {k for k, s in sources.items() if s.mode == "manual"} == {"EPEPDE36", "ZAFJETIP"}
    assert all(s.url.startswith("https://") for s in sources.values() if s.mode == "api")
    assert all(s.id == "DL-12" and s.layer == f"anchor_{k}" and s.dest.startswith("anchors/") for k, s in sources.items())


def test_an_author_supplied_anchor_is_registered_and_never_fetched(base, tmp_path):
    from gfb.acquisition import generic as G

    conf = tmp_path / "config"
    conf.mkdir()
    (conf / "acquisition.yaml").write_text(
        "catalogs:\n  anchors: {file: anchors.yaml, id: DL-12, layer_prefix: anchor_, subdir: anchors, note: n,\n"
        "            user_agent_prefix: '', timeout_s: 10}\n", encoding="utf-8")
    (conf / "anchors.yaml").write_text(
        "sources:\n"
        f"  WEB: {{url: '{base}/web.pdf', file: web.pdf, license: x, mode: api}}\n"
        "  OWN: {url: author-supplied file, file: own.pdf, license: y, mode: manual}\n", encoding="utf-8")
    raw, man = tmp_path / "raw_new", tmp_path / "m.csv"
    (raw / "anchors").mkdir(parents=True)
    (raw / "anchors" / "own.pdf").write_bytes(b"own")
    sources = G.catalog_sources("anchors", conf)

    with pytest.raises(G.GenericError, match="access date"):
        G.acquire(sources, raw, man)
    dates = {"OWN": "2026-11-25T00:00:00Z"}
    G.acquire(sources, raw, man, accessed_utc=dates)
    before = man.read_bytes()
    G.acquire(sources, raw, man)      # a rerun needs no date and adds nothing

    assert _Handler.requests == ["/web.pdf"] and man.read_bytes() == before
    rows = {r["layer"]: r for r in _rows(man)}
    assert rows["anchor_OWN"]["sha256"] == hashlib.sha256(b"own").hexdigest()
    assert rows["anchor_OWN"]["accessed_utc"] == dates["OWN"] and rows["anchor_OWN"]["url_final"] == ""
    assert rows["anchor_OWN"]["dest"] == "anchors/own.pdf" and len(rows) == 2


def test_anchors_has_no_downloader_and_rejects_fetch(monkeypatch):
    def no_settings(*a, **k):
        raise AssertionError("settings read")

    monkeypatch.setattr(A, "load_settings", no_settings)
    assert not hasattr(A, "fetch") and not hasattr(A, "fetch_bytes")
    with pytest.raises(SystemExit):
        A.main(["--fetch"])


# Download defect 6: a partial country set is completed
def test_wdi_completes_a_partial_country_set(base, tmp_path, monkeypatch):
    settings = SimpleNamespace(
        countries=[SimpleNamespace(iso3=i) for i in ("BRA", "CHN", "IND")],
        retirement=SimpleNamespace(gdp_indicator="GDP", gdp_dl_id="DL-10", fx_indicator="FX", fx_dl_id="DL-11"),
        data_dir=lambda name: tmp_path / name,
    )
    monkeypatch.setattr(W, "load_settings", lambda *a, **k: settings)
    monkeypatch.setattr(W, "URL", base + "/{iso}/{ind}")
    have = tmp_path / "raw_new" / "worldbank" / "GDP_BRA.json"
    have.parent.mkdir(parents=True)
    have.write_bytes(WDI_BODY)
    man = tmp_path / "manifests" / "raw_new_manifest.csv"
    dl.append_manifest(man, _row(dest="worldbank/GDP_BRA.json", sha256=hashlib.sha256(WDI_BODY).hexdigest()))

    assert W.main([]) == 0
    assert sorted(_Handler.requests) == ["/BRA/FX", "/CHN/FX", "/CHN/GDP", "/IND/FX", "/IND/GDP"]
    assert len(_rows(man)) == 6
    assert set(W.gdp_latest(settings)) == {"BRA", "CHN", "IND"}


def test_wdi_rejects_an_unexpected_response_before_writing(base, tmp_path, monkeypatch):
    settings = SimpleNamespace(
        countries=[SimpleNamespace(iso3="BRA")],
        retirement=SimpleNamespace(gdp_indicator="GDP", gdp_dl_id="DL-10", fx_indicator="FX", fx_dl_id="DL-11"),
        data_dir=lambda name: tmp_path / name,
    )
    monkeypatch.setattr(W, "load_settings", lambda *a, **k: settings)
    monkeypatch.setattr(W, "URL", base + "/{iso}/{ind}")
    _Handler.body = b'{"message": "bad"}'
    with pytest.raises(W.WdiError, match="unexpected WDI response"):
        W.main([])
    assert not (tmp_path / "raw_new" / "worldbank" / "GDP_BRA.json").exists()
    assert not (tmp_path / "manifests" / "raw_new_manifest.csv").exists()
