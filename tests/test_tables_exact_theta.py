"""G29: the technical-potential table prints the exact-theta values (D-70)."""

from __future__ import annotations

import csv
import json
import sys

import pytest

from gfb.figures import tables

ISOS = tables.ISOS
TECHS = tables.TECHS


def _write_csv(path, fields, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def _build_root(root, theta_high_json=0.1115):
    data = root / "figures" / "manuscript" / "data"
    out = root / "outputs"
    (out / "qc").mkdir(parents=True)
    pot = []
    for iso in ISOS:
        for tech in TECHS:
            lo, hi = (0.0, 0.11) if tech == "solar_pv" else (0.16, 0.30)
            for i in range(81):
                pot.append({"country": iso, "tech": tech, "minimum_cf": i / 100,
                            "gw_p05": 1, "gw_p50": 2, "gw_p95": 3,
                            "literature_low": lo, "literature_high": hi})
    _write_csv(data / "fig3_potential_data.csv", list(pot[0]), pot)
    aba, ben, lcoe, carbon, spatial = [], [], [], [], []
    for iso in ISOS:
        for b in ("Current", "Official", "Paris", "D-55 (1% GDP)"):
            aba.append({"country": iso, "benchmark": b, "co2_p50_mt_yr": 10,
                        "co2_p05_mt_yr": 9, "co2_p95_mt_yr": 11,
                        "displaced_share_pct": 50, "regional_scope": "False"})
            if b != "D-55 (1% GDP)":
                ben.append({"country": iso, "benchmark": b, "budget_usd_bn_yr": 1,
                            "solar_gw_p50": 1, "wind_gw_p50": 1, "total_gw_p05": 1,
                            "total_gw_p50": 2, "total_gw_p95": 3, "mean_lcoe_p50": 40,
                            "displaced_share_pct": 50, "regional_scope": "False"})
        for tech in TECHS:
            lcoe += [{"country": iso, "tech": tech, "lcoe_usd_mwh": v} for v in (30, 40, 50)]
        carbon += [{"country": iso, "fuel": "coal", "capacity_mw": 100,
                    "carbon_price_usd_t": v} for v in ("10", "20", "")]
        spatial += [{"country": iso, "feature": "renewable_site", "value1": 1.0, "value2": 2.0},
                    {"country": iso, "feature": "displaced_thermal_unit", "value1": 5, "value2": 0.5}]
        facts = {"reference_scenario": {
            "tech": {"solar_pv": {"gw": 1.0}, "wind_onshore": {"gw": 2.0}},
            "displaced_units": {"capacity_mw": [5]},
            "displaced_fossil_generation_twh_yr": 10.0,
            "share_of_fossil_generation_displaced": 0.5,
            "fuel_displaced_twh_yr": {"coal": 6.0, "gas": 4.0},
            "co2_avoided_mt_yr": 10.0}}
        (out / f"narrative_facts_{iso}.json").write_text(json.dumps(facts), encoding="utf-8")
        inv = {"budgets": {"grid_pct_gdp": [0.5, 1.0], "grid_usd_bn_yr": [1, 2]},
               "by_budget": {"grid": {
                   "gw_solar_pv": {"p50": [1, 1]}, "gw_wind_onshore": {"p50": [1, 1]},
                   "gw_total": {"p05": [1, 1], "p50": [2, 2], "p95": [3, 3]},
                   "lcoe": {"p50": [40, 40]},
                   "co2_mt_yr": {"p05": [9, 9], "p50": [10, 10], "p95": [11, 11]},
                   "disp_share": {"p50": [0.5, 0.5]}}}}
        (out / "qc" / f"investment_{iso}.json").write_text(json.dumps(inv), encoding="utf-8")
    _write_csv(data / "fig3_abatement_data.csv", list(aba[0]), aba)
    _write_csv(data / "fig4_lcoe_map_data.csv", list(lcoe[0]), lcoe)
    _write_csv(data / "fig5_data.csv", list(carbon[0]), carbon)
    _write_csv(data / "fig7_data.csv", list(ben[0]), ben)
    _write_csv(data / "fig8_d55_data.csv", list(spatial[0]), spatial)

    nums = {}
    for iso in ISOS:
        for tech in TECHS:
            for level, theta in (("low", 0.0 if tech == "solar_pv" else 0.162),
                                 ("high", theta_high_json if tech == "solar_pv" else 0.301)):
                k = f"{iso}.{tech}.min_cf.{level}"
                nums[f"{k}.theta"] = {"value": theta}
                for q, v in (("p05", 7.5), ("p50", 8.25), ("p95", 9.0)):
                    nums[f"{k}.potential_gw.{q}"] = {"value": v}
    (out / "manuscript_numbers.json").write_text(json.dumps({"numbers": nums}), encoding="utf-8")


def _run(root, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["tables", "--data-root", str(root)])
    tables.main()
    runs = sorted((root / "figures" / "manuscript" / "tables").glob("run_*"))
    assert len(runs) == 1
    return runs[0]


def test_table_2_uses_exact_theta_and_renumbered_files(tmp_path, monkeypatch):
    _build_root(tmp_path)
    run = _run(tmp_path, monkeypatch)
    assert (run / "main" / "table_2_technical_potential.csv").is_file()
    assert (run / "main" / "table_3_d55_allocation_thermal_displacement.csv").is_file()
    assert not list((run / "main").glob("table_1_*"))
    md = (run / "main" / "table_2_technical_potential.md").read_text(encoding="utf-8")
    assert "| BRA | Solar PV | 0 | 8.2 [7.5--9.0] | 11.15 |" in md
    assert "| BRA | Onshore wind | 16.2 |" in md and "| 30.1 |" in md
    manifest = json.loads((run / "manifest.json").read_text(encoding="utf-8"))
    assert "manuscript_numbers.json" in manifest["source_files"]


def test_table_3_note_states_weighting(tmp_path, monkeypatch):
    _build_root(tmp_path)
    run = _run(tmp_path, monkeypatch)
    md = (run / "main" / "table_3_d55_allocation_thermal_displacement.md").read_text(encoding="utf-8")
    assert "sum(displaced TWh) / sum(implied baseline fossil TWh)" in md


def _append_brics5_rows(path):
    with path.open("r", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
        fields = list(rows[0])
    rows += [{"country": "BRICS-5", "feature": f"summary_{k}", "value1": "", "value2": 1.0}
             for k in range(6)]
    _write_csv(path, fields, rows)


def test_brics5_rows_in_d55_csv_do_not_break_coverage(tmp_path, monkeypatch):
    """G28 added BRICS-5 summary rows to fig8_d55_data.csv; the G32 root must not stop the generator."""
    _build_root(tmp_path)
    reference = _run(tmp_path, monkeypatch)
    ref_csv = (reference / "main" / "table_3_d55_allocation_thermal_displacement.csv").read_bytes()
    _append_brics5_rows(tmp_path / "figures" / "manuscript" / "data" / "fig8_d55_data.csv")
    import shutil
    shutil.rmtree(tmp_path / "figures" / "manuscript" / "tables")
    run = _run(tmp_path, monkeypatch)
    assert (run / "main" / "table_3_d55_allocation_thermal_displacement.csv").read_bytes() == ref_csv


def test_brics5_rows_in_another_source_still_raise(tmp_path, monkeypatch):
    _build_root(tmp_path)
    p = tmp_path / "figures" / "manuscript" / "data" / "fig7_data.csv"
    with p.open("r", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    rows.append(dict(rows[0], country="BRICS-5"))
    _write_csv(p, list(rows[0]), rows)
    with pytest.raises(ValueError, match="expected countries"):
        _run(tmp_path, monkeypatch)


def test_exact_theta_inconsistent_with_curve_csv_raises(tmp_path, monkeypatch):
    _build_root(tmp_path, theta_high_json=0.2)
    with pytest.raises(ValueError, match="exact threshold"):
        _run(tmp_path, monkeypatch)


def test_missing_exact_number_raises(tmp_path, monkeypatch):
    _build_root(tmp_path)
    p = tmp_path / "outputs" / "manuscript_numbers.json"
    doc = json.loads(p.read_text(encoding="utf-8"))
    del doc["numbers"]["BRA.solar_pv.min_cf.high.potential_gw.p50"]
    p.write_text(json.dumps(doc), encoding="utf-8")
    with pytest.raises(KeyError):
        _run(tmp_path, monkeypatch)
