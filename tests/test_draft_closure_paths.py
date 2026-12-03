"""Destination controls of ``gfb.economics.draft_closure`` (no computation, no data)."""

from __future__ import annotations

import pytest

from gfb.economics import draft_closure as K


def _roots(tmp_path):
    data, raw = tmp_path / "data", tmp_path / "raw"
    (data / "outputs" / "qc").mkdir(parents=True)
    (data / "preview").mkdir()
    raw.mkdir()
    return data, raw


def test_accepts_destinations_inside_the_data_root(tmp_path):
    data, raw = _roots(tmp_path)
    K.check_destinations(data, raw, data, data / "preview", data / "outputs" / "qc" / "economics_closure.json")


def test_rejects_unexpected_data_root(tmp_path):
    data, raw = _roots(tmp_path)
    other = tmp_path / "other"
    other.mkdir()
    with pytest.raises(SystemExit, match="expected"):
        K.check_destinations(data, raw, other, data / "preview", data / "outputs" / "qc" / "x.json")


def test_rejects_preview_outside_the_data_root(tmp_path):
    data, raw = _roots(tmp_path)
    with pytest.raises(SystemExit, match="outside the data root"):
        K.check_destinations(data, raw, data, tmp_path / "elsewhere", data / "outputs" / "qc" / "x.json")


def test_rejects_dotdot_escape(tmp_path):
    data, raw = _roots(tmp_path)
    with pytest.raises(SystemExit, match="outside the data root"):
        K.check_destinations(data, raw, data, data / "preview" / ".." / ".." / "elsewhere", data / "outputs" / "qc" / "x.json")


def test_rejects_raw_root_nested_in_data_root(tmp_path):
    data, _ = _roots(tmp_path)
    raw = data / "raw_inside"
    raw.mkdir()
    with pytest.raises(SystemExit, match="disjoint"):
        K.check_destinations(data, raw, data, data / "preview", data / "outputs" / "qc" / "x.json")


def test_refuses_to_overwrite_existing_json(tmp_path):
    data, raw = _roots(tmp_path)
    out = data / "outputs" / "qc" / "economics_closure.json"
    out.write_text("{}", encoding="utf-8")
    with pytest.raises(SystemExit, match="overwrite"):
        K.check_destinations(data, raw, data, data / "preview", out)


def test_refuses_to_overwrite_existing_preview(tmp_path):
    data, raw = _roots(tmp_path)
    (data / "preview" / K.PREVIEW_NAME).write_text("x", encoding="utf-8")
    with pytest.raises(SystemExit, match="overwrite"):
        K.check_destinations(data, raw, data, data / "preview", data / "outputs" / "qc" / "x.json")


def test_help_runs_without_side_effects(capsys):
    with pytest.raises(SystemExit) as e:
        K.main(["--help"])
    assert e.value.code == 0
    assert "--expect-data-root" in capsys.readouterr().out
