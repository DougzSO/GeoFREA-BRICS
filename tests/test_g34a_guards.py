"""G34a: guards for decisions that were stated but not enforced (D-14, D-38, D-48, D-52, D-53). Synthetic inputs only."""

from __future__ import annotations

import ast
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
import yaml

from gfb.criteria import proximity
from gfb.economics import competitiveness as K
from gfb.economics import retirement as R
from gfb.potential import mc as MC
from gfb.potential import numbers as N

ROOT = Path(__file__).resolve().parents[1]
FIGURES = ROOT / "src" / "gfb" / "figures"


def test_numbers_refuse_missing_inputs_and_list_them(tmp_path):
    qc = tmp_path / "qc"
    qc.mkdir()
    settings = SimpleNamespace(data_dir=lambda _: tmp_path)
    with pytest.raises(N.NumbersError) as err:
        N.build(ROOT, settings)
    for name in ("lcoe_BRA.json", "investment_ZAF.json", "sobol_CHN.json", "ghi_conversion.json"):
        assert name in str(err.value)


def test_numbers_input_list_is_satisfied_with_a_separate_c14_directory(tmp_path):
    qc, c14 = tmp_path / "qc", tmp_path / "c14"
    composite = qc / "competitiveness_s5_composite"
    composite.mkdir(parents=True)
    c14.mkdir()
    for iso in N.ISO:
        for kind in ("criteria", "uncertainty", "potential", "lcoe", "retirement", "investment"):
            (qc / f"{kind}_{iso}.json").write_text("{}", encoding="utf-8")
        (composite / f"competitiveness_{iso}.json").write_text("{}", encoding="utf-8")
        (c14 / f"sobol_{iso}.json").write_text("{}", encoding="utf-8")
    (composite / "composite_manifest.json").write_text("{}", encoding="utf-8")
    for name in ("gem_threshold.json", "ghi_conversion.json"):
        (qc / name).write_text("{}", encoding="utf-8")
    (c14 / "sobol_independence.json").write_text("{}", encoding="utf-8")
    N.require_inputs(qc, c14)
    with pytest.raises(N.NumbersError):
        N.require_inputs(qc, qc)                      # the C14 reports are not in outputs/qc
    assert N._label(qc, qc) == "outputs/qc" and N._label(qc, qc / "c14_runs" / "R1") == "outputs/qc/c14_runs/R1" and N._label(qc, c14) == "c14"


def test_open_parameter_with_a_provisional_range_is_refused():
    params = {"power_density.solar_pv": SimpleNamespace(status="OPEN", low=1.0, central=2.0, high=3.0)}
    with pytest.raises(ValueError, match="D-38"):
        MC.param_ranges(params, "solar_pv")


def test_zero_generation_units_are_listed():
    units = pd.DataFrame({"gem_unit_id": ["G1"], "plant_name": ["Plant"], "unit_name": [float("nan")], "fuel_group": ["gas"], "capacity_mw": [150.0]})
    assert K.unit_records(units) == [{"gem_unit_id": "G1", "plant_name": "Plant", "unit_name": None, "fuel": "gas", "capacity_mw": 150.0}]
    assert K.unit_records(units.iloc[0:0]) == []
    assert K.unit_records(units.assign(unit_name=pd.array([pd.NA], dtype="string")))[0]["unit_name"] is None


def test_consistency_check_is_enforced():
    R.check_consistency(2.3e-13, "ZAF wind_onshore")
    for bad in (1e-3, float("nan")):
        with pytest.raises(R.RetirementError, match="D-52"):
            R.check_consistency(bad, "ZAF wind_onshore")


def _font_literals(path: Path):
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.keyword) and node.arg in ("fontsize", "labelsize") and isinstance(node.value, ast.Constant):
            yield node.value.lineno, float(node.value.value)


def test_manuscript_figure_fonts_are_not_below_the_minimum():
    minimum = yaml.safe_load((ROOT / "config" / "settings.yaml").read_text(encoding="utf-8"))["figures"]["min_font_pt"]
    small = [(p.name, line, size) for p in (FIGURES / "make.py", FIGURES / "geo.py") for line, size in _font_literals(p) if size < minimum]
    assert not small, small


def test_manuscript_figures_use_the_configured_sequential_map():
    text = (FIGURES / "make.py").read_text(encoding="utf-8")
    assert "viridis" not in text
    assert text.count("figures.sequential_cmap") >= 3            # F2 raster and colour bar, F4


def test_empty_line_layer_is_missing_coverage():
    grid = SimpleNamespace(lat_centers=lambda: np.array([0.0, 0.01]), lon_centers=lambda: np.array([0.0, 0.01]))
    empty = np.zeros((2, 2), dtype=bool)
    with pytest.raises(ValueError, match="D-05"):
        proximity.distance_to_presence_km(empty, grid, ~empty, 100.0)
    assert np.isnan(proximity.distance_to_presence_km(empty, grid, empty, 100.0)).all()
