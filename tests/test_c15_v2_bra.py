"""Focused tests of scripts/validation/c15_v2_bra. Synthetic temporary files only; no data root, no raster."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

REPO = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("c15_v2_bra", REPO / "scripts" / "validation" / "c15_v2_bra" / "c15_v2_bra.py")
v2 = importlib.util.module_from_spec(_spec)
sys.modules["c15_v2_bra"] = v2
_spec.loader.exec_module(v2)

CFG = yaml.safe_load((REPO / "config" / "c15_v2_bra.yaml").read_text(encoding="utf-8"))
HEADER = "din_instante,id_subsistema,nom_subsistema,id_estado,nom_estado,cod_modalidadeoperacao,nom_tipousina,nom_tipocombustivel,nom_usina,id_ons,ceg,val_geracao"


def _ons_file(path: Path, rows: list[tuple[str, str, str, str]]):
    """rows: (type, ceg, name, value); one line each."""
    lines = [HEADER] + [f"2023-01-01T00:00:00,N,NORTE,CE,CEARA,TIPO I,{t},x,{n},ID,{c},{v}" for t, c, n, v in rows]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_normalize_key_changes_only_the_last_segment():
    assert v2.normalize_ons_key("EOL.CV.CE.028631-1.01") == "EOL.CV.CE.028631-1.1"
    assert v2.normalize_ons_key("EOL.CV.CE.028631-1.10") == "EOL.CV.CE.028631-1.10"
    assert v2.normalize_ons_key("-") == "-"


def test_aggregate_ons_sums_individual_plants_and_counts_sets_apart(tmp_path):
    f = tmp_path / "m.csv"
    _ons_file(f, [("EOLIELÉTRICA", "EOL.A.01", "A", "1.5"), ("EOLIELÉTRICA", "EOL.A.01", "A", "2.5"), ("EOLIELÉTRICA", "-", "Set", "10"),
                  ("FOTOVOLTAICA", "UFV.B.01", "B", "0E-8"), ("TÉRMICA", "UTE.C.01", "C", "99")])
    df, un = v2.aggregate_ons([f], CFG, log=lambda *a, **k: None)
    a = df[df["ceg"] == "EOL.A.01"].iloc[0]
    assert (a["hours"], a["hours_with_value"], a["mwh"]) == (2, 2, 4.0)
    assert df[df["ceg"] == "UFV.B.01"].iloc[0]["mwh"] == 0.0
    assert "UTE.C.01" not in set(df["ceg"])  # thermal plants are out of scope
    assert un["wind_onshore"]["records_without_ceg"] == 1 and un["wind_onshore"]["mwh_without_ceg"] == 10.0


def _siga(rows):
    cols = ["CodCEG", "NomEmpreendimento", "SigTipoGeracao", "DscFaseUsina", "DatEntradaOperacao", "MdaPotenciaFiscalizadaKw", "NumCoordNEmpreendimento", "NumCoordEEmpreendimento"]
    return pd.DataFrame(rows, columns=cols, dtype=str)


def _ons(ceg, tech="wind_onshore", hours=8760):
    return pd.DataFrame([{"tech": tech, "ceg": ceg, "ons_name": "P", "ons_modality": "TIPO I", "hours": hours, "hours_with_value": hours, "mwh": 1000.0, "negative_hours": 0, "months": 12}])


def test_match_statuses_and_exclusions():
    siga = _siga([
        ("EOL.A.1", "PA", "EOL", "Operação", "2015-01-01", "30000", "-5,5", "-37,5"),
        ("EOL.B.1", "PB", "EOL", "Operação", "2024-03-01", "30000", "-5.5", "-37.5"),   # entered after the cutoff
        ("EOL.C.1", "PC1", "EOL", "Operação", "2015-01-01", "30000", "-5.5", "-37.5"),
        ("EOL.C.1", "PC2", "EOL", "Operação", "2015-01-01", "30000", "-5.5", "-37.5"),  # ambiguous
        ("EOL.D.1", "PD", "EOL", "Operação", "2015-01-01", "30000", "10.0", "-37.5"),   # invalid latitude
        ("UFV.E.1", "PE", "UFV", "Operação", "2015-01-01", "30000", "-5.5", "-37.5"),   # technology mismatch for a wind plant
    ])
    for ceg, want in [("EOL.A.01", ""), ("EOL.B.01", "ENTRY_AFTER_CUTOFF_PARTIAL_YEAR"), ("EOL.C.01", "AMBIGUOUS_SIGA_KEY"), ("EOL.D.01", "INVALID_COORDINATES"),
                      ("EOL.Z.01", "NO_SIGA_MATCH"), ("UFV.E.01", "")]:
        tech = "solar_pv" if ceg.startswith("UFV") else "wind_onshore"
        row = v2.match_to_siga(_ons(ceg, tech), siga, CFG).iloc[0]
        assert row["exclusion"] == want, ceg
    row = v2.match_to_siga(_ons("EOL.A.01"), siga, CFG).iloc[0]
    assert row["capacity_mw"] == 30.0 and row["lat"] == -5.5  # decimal comma read as decimal point
    bad = v2.match_to_siga(_ons("EOL.E.01"), _siga([("EOL.E.1", "PE", "UFV", "Operação", "2015-01-01", "30000", "-5.5", "-37.5")]), CFG).iloc[0]
    assert bad["exclusion"] == "TECHNOLOGY_MISMATCH"


def test_incomplete_hours_are_excluded_not_scaled():
    siga = _siga([("EOL.A.1", "PA", "EOL", "Operação", "2015-01-01", "30000", "-5.5", "-37.5")])
    assert v2.match_to_siga(_ons("EOL.A.01", hours=8000), siga, CFG).iloc[0]["exclusion"] == "INCOMPLETE_ONS_HOURS"


def test_metrics_values_and_small_n_has_no_interval():
    obs, mod, mw = np.array([0.30, 0.40, 0.50]), np.array([0.40, 0.50, 0.60]), np.array([10.0, 10.0, 20.0])
    m = v2.metrics(obs, mod, mw, CFG)
    assert m["n"] == 3 and m["matched_capacity_mw"] == 40.0
    assert m["bias_mean"] == pytest.approx(0.10) and m["mae"] == pytest.approx(0.10) and m["rmse"] == pytest.approx(0.10)
    assert m["spearman"] == pytest.approx(1.0)
    assert m["bias_mean_p5_p95"] is None and "NA" in m["interval_note"]


def test_metrics_interval_with_enough_plants_and_two_plants_no_spearman():
    rng = np.random.default_rng(1)
    obs = rng.uniform(0.2, 0.5, 12)
    m = v2.metrics(obs, obs + 0.1, np.ones(12), CFG)
    lo, hi = m["bias_mean_p5_p95"]
    assert lo == pytest.approx(0.1) and hi == pytest.approx(0.1)  # constant error: a degenerate but correct interval
    m2 = v2.metrics(np.array([0.3, 0.4]), np.array([0.5, 0.6]), np.ones(2), CFG)
    assert m2["spearman"] is None and "NA" in m2["spearman_note"]
    assert v2.metrics(np.array([]), np.array([]), np.array([]), CFG) == {"n": 0, "matched_capacity_mw": 0.0}


def test_fleet_denominator_uses_cutoff_and_phase():
    siga = _siga([("EOL.A.1", "PA", "EOL", "Operação", "2015-01-01", "30000", "0", "0"), ("EOL.B.1", "PB", "EOL", "Operação", "2024-01-01", "50000", "0", "0"),
                  ("EOL.C.1", "PC", "EOL", "Construção", "2015-01-01", "70000", "0", "0")])
    f = v2.siga_fleet_mw(siga, CFG)
    assert f["wind_onshore"] == {"units": 1, "capacity_mw": 30.0} and f["solar_pv"]["units"] == 0
