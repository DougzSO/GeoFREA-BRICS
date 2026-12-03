"""--out-subdir of Command 13: validated destinations, no overwrite, own RNG manifest, level (a) never in the level (b) files (G32-S4)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from gfb.economics import competitiveness as K

ISO = ["ZAF", "BRA"]


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


@pytest.fixture
def qc(tmp_path):
    d = tmp_path / "outputs" / "qc"
    d.mkdir(parents=True)
    (d / "competitiveness_ZAF.json").write_text('{"level_b": "historical"}', encoding="utf-8")
    (d / K.MANIFEST_NAME).write_text('{"historical": true}', encoding="utf-8")
    return d


@pytest.mark.parametrize("sub", ["competitiveness_level_a", "a/b", "x_y-1"])
def test_valid_subdirs_resolve_inside_qc(qc, sub):
    assert K.plan_outputs(qc, sub, "a", ISO) == qc / sub


@pytest.mark.parametrize("sub", ["", " ", ".", "..", "../x", "a/../b", "a/./b", "C" + ":\\x", "C:x", "/abs", "\\abs", "//srv/share/x", "a:b"])
def test_invalid_subdirs_are_refused(qc, sub):
    with pytest.raises(K.CompetitivenessError):
        K.plan_outputs(qc, sub, "a", ISO)


def test_absolute_path_inside_qc_is_still_refused(qc):
    with pytest.raises(K.CompetitivenessError):
        K.plan_outputs(qc, str(qc / "inside"), "a", ISO)


def test_link_leaving_qc_is_refused(qc, tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    try:
        (qc / "esc").symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("symlinks not available")
    with pytest.raises(K.CompetitivenessError):
        K.plan_outputs(qc, "esc", "a", ISO)
    with pytest.raises(K.CompetitivenessError):
        K.plan_outputs(qc, "esc/inner", "a", ISO)


def test_existing_json_or_manifest_in_destination_is_refused(qc):
    d = qc / "competitiveness_level_a"
    d.mkdir()
    (d / "competitiveness_BRA.json").write_text("{}", encoding="utf-8")
    with pytest.raises(K.CompetitivenessError, match="competitiveness_BRA.json"):
        K.plan_outputs(qc, "competitiveness_level_a", "a", ISO)
    d2 = qc / "other"
    d2.mkdir()
    (d2 / K.MANIFEST_NAME).write_text("{}", encoding="utf-8")
    with pytest.raises(K.CompetitivenessError, match="rng_manifest"):
        K.plan_outputs(qc, "other", "a", ISO)


def test_file_in_place_of_directory_is_refused(qc):
    (qc / "plain").write_text("x", encoding="utf-8")
    with pytest.raises(K.CompetitivenessError):
        K.plan_outputs(qc, "plain", "a", ISO)


def test_level_a_without_subdir_is_refused_before_anything_is_loaded():
    with pytest.raises(K.CompetitivenessError, match="--out-subdir"):
        K.main(["--level", "a", "--config", "does-not-exist.yaml"])


def test_legacy_destination_is_unchanged_for_b_and_both(qc):
    assert K.plan_outputs(qc, None, "b", ISO) == qc
    assert K.plan_outputs(qc, None, "both", ISO) == qc


@pytest.fixture
def stub_main(monkeypatch, qc):
    s = SimpleNamespace(countries=[SimpleNamespace(iso3=i) for i in ISO], rng=SimpleNamespace(root_seed=7), data_dir=lambda _n: qc.parent)
    monkeypatch.setattr(K, "load_settings", lambda _p: s)
    monkeypatch.setattr(K, "load_parameters", lambda _p: ({}, {"competitiveness": []}))
    monkeypatch.setattr(K, "country_tech", lambda *a, **k: {"level": a[-1]})
    return s


def test_main_level_a_writes_only_in_the_subdir_with_its_own_manifest(stub_main, qc):
    before = {p.name: _sha(p) for p in qc.iterdir() if p.is_file()}
    assert K.main(["--level", "a", "--out-subdir", "competitiveness_level_a"]) == 0
    out = qc / "competitiveness_level_a"
    assert sorted(p.name for p in out.glob("*.json")) == sorted([f"competitiveness_{i}.json" for i in ISO] + [K.MANIFEST_NAME])
    assert {p.name: _sha(p) for p in qc.iterdir() if p.is_file()} == before            # originals byte-identical
    assert json.loads((out / "competitiveness_BRA.json").read_text(encoding="utf-8"))["techs"]["solar_pv"] == {"level": "a"}


def test_main_second_run_into_the_same_subdir_is_refused_and_changes_nothing(stub_main, qc):
    K.main(["--level", "a", "--out-subdir", "competitiveness_level_a"])
    out = qc / "competitiveness_level_a"
    before = {p.name: _sha(p) for p in out.iterdir() if p.is_file() and p.suffix == ".json"}
    with pytest.raises(K.CompetitivenessError, match="refusing to overwrite"):
        K.main(["--level", "a", "--out-subdir", "competitiveness_level_a"])
    assert {p.name: _sha(p) for p in out.iterdir() if p.is_file() and p.suffix == ".json"} == before


def test_main_legacy_level_b_still_writes_in_qc(stub_main, qc):
    (qc / K.MANIFEST_NAME).unlink()                      # the placeholder is not a valid manifest to merge with
    assert K.main(["--level", "b", "--countries", "BRA"]) == 0
    assert json.loads((qc / "competitiveness_BRA.json").read_text(encoding="utf-8"))["country"] == "BRA"
    assert not (qc / "competitiveness_level_a").exists()
