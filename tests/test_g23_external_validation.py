"""Focused tests of scripts/validation/g23_external_validation. Synthetic temporary files only."""

from __future__ import annotations

import csv
import gzip
import importlib.util
import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "g23_external_validation", REPO / "scripts" / "validation" / "g23_external_validation" / "g23_external_validation.py"
)
gv = importlib.util.module_from_spec(_spec)
sys.modules["g23_external_validation"] = gv
_spec.loader.exec_module(gv)

EMBER_HEADER = ["Area", "ISO 3 code", "Year", "Area type", "Electricity source", "Is aggregated source", "Generation (TWh)", "Capacity (GW)"]


def _ember_rows(extra=()):
    rows = [
        ["Brazil", "BRA", "2023", "Country or economy", "Solar", "False", "50.0", "100.0"],
        ["Brazil", "BRA", "2023", "Country or economy", "Wind", "False", "90.0", ""],
        ["Brazil", "BRA", "2023", "Country or economy", "Total generation", "True", "700.0", "200.0"],
        ["Brazil", "BRA", "2023", "Country or economy", "Demand", "True", "710.0", ""],
        ["Brazil", "BRA", "2023", "Country or economy", "Net imports", "False", "10.0", ""],
        ["Brazil", "BRA", "2022", "Country or economy", "Solar", "False", "1.0", "1.0"],
        ["ASEAN", "", "2023", "Region", "Solar", "False", "9.0", "9.0"],
    ]
    return rows + list(extra)


def _write_ember(path: Path, rows, gz=False):
    opener = gzip.open if gz else open
    with opener(path, "wt", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(EMBER_HEADER)
        w.writerows(rows)


# ---- arithmetic -------------------------------------------------------------------------
def test_delta_pct_is_signed_and_uses_ember_as_denominator():
    assert gv.delta_pct(102.0, 100.0) == pytest.approx(2.0)
    assert gv.delta_pct(90.0, 100.0) == pytest.approx(-10.0)


@pytest.mark.parametrize("ember", [0.0, None, float("nan")])
def test_undefined_denominator_is_not_available(ember):
    assert gv.delta_pct(10.0, ember) is None
    assert gv.classify(10.0, ember)[0] == "NOT_AVAILABLE"


def test_exact_band_limits():
    assert gv.classify(102.0, 100.0)[0] == "VERY_CLOSE"  # exactly 2%
    assert gv.classify(98.0, 100.0)[0] == "VERY_CLOSE"  # exactly -2%
    assert gv.classify(102.1, 100.0)[0] == "SMALL_DIFFERENCE"
    assert gv.classify(105.0, 100.0)[0] == "SMALL_DIFFERENCE"  # exactly 5%
    assert gv.classify(95.0, 100.0)[0] == "SMALL_DIFFERENCE"  # exactly -5%
    assert gv.classify(105.1, 100.0)[0] == "MATERIAL_DIFFERENCE"
    assert gv.classify(50.0, 100.0)[0] == "MATERIAL_DIFFERENCE"


def test_not_comparable_and_not_available_take_precedence():
    cls, d, _ = gv.classify(100.0, 100.0, comparable=False)
    assert cls == "NOT_COMPARABLE" and d == 0.0  # the delta is still reported
    assert gv.classify(None, 100.0)[0] == "NOT_AVAILABLE"
    assert gv.classify(None, 100.0, comparable=False)[0] == "NOT_AVAILABLE"


# ---- readers ------------------------------------------------------------------------------
@pytest.mark.parametrize("gz", [False, True])
def test_read_ember_filters_year_area_type_and_blank_capacity(tmp_path, gz):
    p = tmp_path / ("e.csv.gz" if gz else "e.csv")
    _write_ember(p, _ember_rows(), gz=gz)
    t = gv.read_ember(p, 2023, ("BRA",))
    assert set(t) == {("BRA", s) for s in ("Solar", "Wind", "Total generation", "Demand", "Net imports")}
    assert t[("BRA", "Wind")]["capacity"] is None
    assert gv.ember_value(t, "BRA", "demand", "total") == 710.0
    assert gv.ember_value(t, "BRA", "net_imports", "total") == 10.0
    assert gv.ember_value(t, "BRA", "capacity", "wind") is None
    assert gv.ember_value(t, "BRA", "demand", "solar") is None


def test_read_ember_rejects_duplicates_and_missing_columns(tmp_path):
    p = tmp_path / "dup.csv"
    _write_ember(p, _ember_rows([["Brazil", "BRA", "2023", "Country or economy", "Solar", "False", "1", "1"]]))
    with pytest.raises(ValueError, match="duplicate"):
        gv.read_ember(p, 2023, ("BRA",))
    q = tmp_path / "bad.csv"
    q.write_text("a,b\n1,2\n", encoding="utf-8")
    with pytest.raises(ValueError, match="lacks columns"):
        gv.read_ember(q)


def _irena_json(path: Path, solar_cap=1000.0, onshore=2000.0, offshore=None):
    dims = {
        "Country/area": {"category": {"index": ["BRA"], "label": {"BRA": "Brazil"}}},
        "Technology": {"category": {"index": ["4", "5", "21", "0", "1"], "label": {
            "4": "Solar photovoltaic", "5": "Onshore wind energy", "21": "Offshore wind energy",
            "0": "Total Non-Renewable", "1": "Total Renewable"}}},
        "Data Type": {"category": {"index": ["0", "1"], "label": {"0": "Electricity Generation (GWh)", "1": "Electrical Installed Capacity (MW)"}}},
        "Grid connection": {"category": {"index": ["0", "1"], "label": {"0": "All", "1": "On-grid"}}},
        "Year": {"category": {"index": ["23"], "label": {"23": "2023"}}},
    }
    ids = list(dims)
    # order: country, technology(5), data type(2), grid(2), year(1)
    values = []
    cap = {"4": solar_cap, "5": onshore, "21": offshore, "0": 5000.0, "1": 3000.0}
    gen = {"4": 1752.0, "5": 8760.0, "21": None, "0": 40000.0, "1": 30000.0}
    for t in ["4", "5", "21", "0", "1"]:
        for dt in ["0", "1"]:
            for grid in ["0", "1"]:
                values.append((gen if dt == "0" else cap)[t] if grid == "0" else 999999.0)
    path.write_text(json.dumps({"id": ids, "size": [1, 5, 2, 2, 1], "dimension": dims, "value": values}), encoding="utf-8")


def test_irenastat_reader_uses_all_grid_and_builds_observations(tmp_path):
    p = tmp_path / "i.json"
    _irena_json(p)
    tab = gv.read_irenastat(p)
    assert tab[("BRA", "Solar photovoltaic", "Electrical Installed Capacity (MW)", "2023")] == 1000.0
    assert tab[("BRA", "Offshore wind energy", "Electricity Generation (GWh)", "2023")] is None
    obs = {(o["technology"], o["metric"]): o for o in gv.irenastat_observations(tab, "IR", 2023, ("BRA",))}
    assert obs[("solar", "capacity")]["value"] == 1.0  # MW to GW
    assert obs[("wind", "capacity")]["value"] == 2.0  # offshore absent is not added
    assert obs[("total", "capacity")]["value"] == 8.0 and obs[("total", "capacity")]["comparable"] is False
    assert obs[("total", "generation")]["value"] == 70.0  # GWh to TWh
    assert obs[("solar", "capacity")]["dependency"] == "SAME_SOURCE"
    assert obs[("solar", "generation")]["dependency"] == "PARTIAL_SHARED_UPSTREAM"
    assert "Implied capacity factor" in obs[("wind", "generation")]["explanation"]


def _obs_csv(path: Path, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, list(gv.OBS_COLUMNS), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def _obs(**kw):
    base = dict(source_id="S1", institution="Inst", country="BRA", technology="solar", metric="capacity", value="100.0", unit="GW",
                source_reference="p. 1", comparable="true", not_comparable_reason="", dependency="UNKNOWN", definition_check="d", explanation="")
    base.update(kw)
    return base


def test_read_observations_validation(tmp_path):
    ok = tmp_path / "ok.csv"
    _obs_csv(ok, [_obs(), _obs(value="")])
    got = gv.read_observations(ok)
    assert got[0]["value"] == 100.0 and got[1]["value"] is None
    for bad, msg in (
        (_obs(unit="MW"), "unit"),
        (_obs(technology="hydro"), "technology"),
        (_obs(dependency="INDEPENDENT"), "dependency"),
        (_obs(comparable="false"), "reason"),
        (_obs(metric="price", unit="GW"), "metric"),
    ):
        p = tmp_path / "bad.csv"
        _obs_csv(p, [bad])
        with pytest.raises(ValueError, match=msg):
            gv.read_observations(p)


# ---- end to end ---------------------------------------------------------------------------
def _manifest(path: Path):
    cols = ["id", "institution", "title", "version_release", "url_final", "dest", "bytes", "sha256", "accessed_utc", "license"]
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, cols, lineterminator="\n")
        w.writeheader()
        w.writerow({"id": "S1", "institution": "Inst", "title": "T", "version_release": "v", "url_final": "u", "dest": "f", "bytes": "1", "sha256": "ab" * 32, "accessed_utc": "x", "license": "l"})


def _run(tmp_path, out_name="out", extra=(), obs_rows=None):
    e = tmp_path / "e.csv"
    _write_ember(e, _ember_rows())
    o = tmp_path / "o.csv"
    _obs_csv(o, obs_rows or [_obs(value="101.0"), _obs(technology="wind", metric="generation", value="92.0", unit="TWh/yr"),
                             _obs(metric="demand", technology="total", value="800.0", unit="TWh/yr"),
                             _obs(metric="generation", technology="total", value="650.0", unit="TWh/yr", comparable="false", not_comparable_reason="coverage"),
                             _obs(metric="capacity", technology="wind", value="5.0")])
    m = tmp_path / "m.csv"
    _manifest(m)
    out = tmp_path / out_name
    argv = ["--ember-baseline", str(e), "--observations", str(o), "--sources-manifest", str(m), "--out-dir", str(out), "--countries", "BRA", *extra]
    return gv.main(argv), out


def test_end_to_end_outputs_are_consistent_and_deterministic(tmp_path):
    rc, out = _run(tmp_path)
    assert rc == 0
    assert gv.verify_outputs(out) == []
    rows = list(csv.DictReader(open(out / "g23_external_comparison_2023.csv", encoding="utf-8")))
    by = {(r["technology"], r["metric"]): r for r in rows}
    assert by[("solar", "capacity")]["classification"] == "VERY_CLOSE"
    assert by[("wind", "generation")]["classification"] == "SMALL_DIFFERENCE"  # 92/90 = +2.22%
    assert by[("total", "demand")]["classification"] == "MATERIAL_DIFFERENCE"
    assert by[("total", "generation")]["classification"] == "NOT_COMPARABLE"
    assert by[("wind", "capacity")]["classification"] == "NOT_AVAILABLE"  # Ember capacity blank
    assert by[("solar", "capacity")]["source_sha256"] == "ab" * 32
    meta = json.loads((out / "g23_external_comparison_2023.json").read_text(encoding="utf-8"))["meta"]
    assert sum(meta["counts"].values()) == len(rows)
    assert "\\" not in json.dumps(meta) and ":/" not in json.dumps(meta)  # no absolute paths
    rc2, out2 = _run(tmp_path, "out2")
    assert rc2 == 0
    assert (out / "manifest_sha256.txt").read_text() == (out2 / "manifest_sha256.txt").read_text()  # deterministic


def test_refuses_to_overwrite_non_empty_output(tmp_path):
    rc, out = _run(tmp_path)
    assert rc == 0
    with pytest.raises(FileExistsError):
        _run(tmp_path)  # same out dir again
    rc3, _ = _run(tmp_path, extra=("--allow-overwrite",))
    assert rc3 == 0


def test_verify_detects_tampering(tmp_path):
    _, out = _run(tmp_path)
    (out / "g23_external_comparison_2023.csv").write_text("tampered\n", encoding="utf-8")
    errs = gv.verify_outputs(out)
    assert any("manifest hash mismatch" in e for e in errs)


def test_inputs_are_not_modified(tmp_path):
    e = tmp_path / "e.csv"
    _write_ember(e, _ember_rows())
    before = gv.sha256_file(e)
    _run(tmp_path)
    assert gv.sha256_file(e) == before


def test_ember_version_check_flags_changes_and_presence(tmp_path):
    a, b = tmp_path / "a.csv", tmp_path / "b.csv"
    _write_ember(a, _ember_rows())
    changed = _ember_rows()
    changed[0][6] = "50.5"
    changed.append(["Brazil", "BRA", "2023", "Country or economy", "Coal", "False", "5.0", "1.0"])
    _write_ember(b, changed)
    rows = gv.compare_ember_versions(a, b, 2023, ("BRA",))
    solar_gen = [r for r in rows if r["electricity_source"] == "Solar" and r["metric"] == "generation"][0]
    assert solar_gen["identical"] == "false" and solar_gen["old"] == "50.0" and solar_gen["new"] == "50.5"
    assert [r for r in rows if r["electricity_source"] == "Coal"][0]["present"] == "new_only"
    same = gv.compare_ember_versions(a, a, 2023, ("BRA",))
    assert all(r["identical"] == "true" for r in same)


def test_outputs_use_lf_line_endings(tmp_path):
    _, out = _run(tmp_path)
    for name in ("manifest_sha256.txt", "g23_external_comparison_2023.json", "g23_external_comparison_2023.csv"):
        assert b"\r" not in (out / name).read_bytes(), name
