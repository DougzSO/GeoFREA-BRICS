"""Shared fixtures. Synthetic data only, except tests marked ``data``."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from gfb.core.config import load_settings

REPO = Path(__file__).resolve().parents[1]


def write_settings(tmp_path: Path, raw_root: Path | None = None, data_root: Path | None = None, **over) -> Path:
    """Write a settings file into tmp_path/config and return its path."""
    cfg = tmp_path / "config"
    cfg.mkdir(exist_ok=True)
    doc = yaml.safe_load((REPO / "config" / "settings.yaml").read_text(encoding="utf-8"))
    doc["paths"]["data_root"] = str(data_root or tmp_path / "data")
    doc["paths"]["raw_root"] = str(raw_root or tmp_path / "raw")
    doc["roads"]["regions_file"] = str(cfg / "grip_regions.yaml")
    doc.update(over)
    (cfg / "settings.yaml").write_text(yaml.safe_dump(doc, sort_keys=False), encoding="utf-8")
    return cfg / "settings.yaml"


@pytest.fixture()
def settings(tmp_path):
    (tmp_path / "raw").mkdir()
    (tmp_path / "data").mkdir()
    path = write_settings(tmp_path)
    return load_settings(path, env={})
