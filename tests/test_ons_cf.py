"""D-62: capacity factor of each accepted Brazilian unit from the ONS 2023 hourly generation. Synthetic data only."""
import csv
import hashlib
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from gfb.acquisition import ons_csv
from gfb.economics import observed as O
from gfb.economics import ons_cf as OC
from gfb.economics import retirement as R

HOURS = 8760.0
HEADER = ["din_instante", "ceg", "val_geracao"]
CONFIG = {"year": 2023, "file_pattern": "GEN_{year}_{month:02d}.csv", "fuels": ["gas"],
          "chunk_rows": {"low": 2, "central": 2, "high": 2}}


def _write_month(folder: Path, month: int, rows: list[list]) -> dict:
    path = folder / CONFIG["file_pattern"].format(year=2023, month=month)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(HEADER)
        w.writerows(rows)
    return {"dest": path.name, "rows": str(len(rows)), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}


def _ons_folder(tmp_path: Path, rows_by_month: dict[int, list[list]] | None = None) -> Path:
    """Twelve monthly files and their manifest; ``rows_by_month`` overrides the rows of a month."""
    folder = tmp_path / "ons"
    folder.mkdir()
    entries = []
    for m in range(1, 13):
        rows = (rows_by_month or {}).get(m, [[f"2023-{m:02d}-01T00:00:00", "UTE.GN.XX.000009-9.01", "1.0"]])
        entries.append(_write_month(folder, m, rows))
    with (folder / ons_csv.MANIFEST).open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["dest", "rows", "sha256"], lineterminator="\n")
        w.writeheader()
        w.writerows(entries)
    return folder


def test_ceg_format_of_aneel_and_ons_are_the_same_code():
    assert OC.normalize_ceg("UTE.GN.AM.029432-2.01") == OC.normalize_ceg(" UTE.GN.AM.029432-2.1 ") == "UTE.GN.AM.029432-2.1"
    assert OC.normalize_ceg("UTE.GN.RJ.032955-0.2") != OC.normalize_ceg("UTE.GN.RJ.032955-0.1")
    assert OC.split_ceg("UTE.GN.MA.030202-3.1 + UTE.GN.MA.030203-1.01") == ["UTE.GN.MA.030202-3.1", "UTE.GN.MA.030203-1.1"]
    assert OC.split_ceg("") == []


def test_generation_sums_hours_counts_empty_values_and_normalizes_the_code(tmp_path):
    rows = {1: [["2023-01-01T00:00:00", "UTE.GN.AA.000001-1.01", "10.5"], ["2023-01-01T01:00:00", "UTE.GN.AA.000001-1.01", ""],
                ["2023-01-01T00:00:00", "UTE.GN.BB.000002-2.01", "0.00000000"], ["2023-01-01T02:00:00", "UTE.GN.AA.000001-1.01", "4.5"]]}
    g = OC.read_generation(_ons_folder(tmp_path, rows), CONFIG, 2)
    a = g.loc["UTE.GN.AA.000001-1.1"]
    assert a["mwh"] == pytest.approx(15.0) and a["rows"] == 3 and a["hours_empty"] == 1
    assert g.loc["UTE.GN.BB.000002-2.1", "mwh"] == 0.0
    assert g.loc["UTE.GN.XX.000009-9.1", "rows"] == 11                    # one row in each of the 11 other months, plus none in month 1 (overridden)


def test_generation_checks_hash_row_count_and_missing_file(tmp_path):
    folder = _ons_folder(tmp_path)
    (folder / "GEN_2023_05.csv").write_text(",".join(HEADER) + "\n2023-05-01T00:00:00,X,9.0\n", encoding="utf-8")
    with pytest.raises(OC.CapacityFactorError, match="sha256"):
        OC.read_generation(folder, CONFIG, 2)
    other = tmp_path / "second"
    other.mkdir()
    folder = _ons_folder(other)
    (folder / "GEN_2023_07.csv").unlink()
    with pytest.raises(OC.CapacityFactorError, match="GEN_2023_07"):
        OC.read_generation(folder, CONFIG, 2)


def test_generation_row_count_must_match_the_manifest(tmp_path):
    folder = _ons_folder(tmp_path)
    lines = (folder / ons_csv.MANIFEST).read_text(encoding="utf-8").splitlines()
    lines[1] = lines[1].replace(",1,", ",2,", 1)
    (folder / ons_csv.MANIFEST).write_text("\n".join(lines) + "\n", encoding="utf-8")
    with pytest.raises(OC.CapacityFactorError, match="rows"):
        OC.read_generation(folder, CONFIG, 2)


def _table(rows):
    return pd.DataFrame(rows, columns=list(O.CROSSWALK_COLUMNS))


def _units(spec):
    return pd.DataFrame(spec, columns=["gem_unit_id", "capacity_mw", "fuel_group"])


def _gen(values):
    """Generation table: ``{ceg: (mwh, rows, empty hours)}``."""
    return pd.DataFrame({k: {"mwh": v[0], "rows": v[1], "hours_empty": v[2]} for k, v in values.items()}).T


TABLE = _table([
    ["G1", "p", "1", "1", "UTE.GN.AA.000001-1.1", "A", "accept", ""],
    ["G2", "p", "2", "1", "UTE.GN.AA.000001-1.1", "A", "accept", ""],                      # shares the record of G1
    ["G3", "q", "3", "2", "UTE.GN.BB.000002-2.1", "A", "accept", ""],                      # zero generation
    ["G4", "r", "4", "3", "UTE.GN.CC.000003-3.1", "A", "accept", ""],                      # absent from the ONS file
    ["G5", "s", "5", "4", "UTE.GN.DD.000004-4.1", "A", "reject", ""],                      # rejected: has data, never used
    ["G6", "t", "6", "5 + 6", "UTE.GN.EE.000005-5.1 + UTE.GN.FF.000006-6.1", "B", "accept_with_caveat", ""],   # composite
    ["G7", "u", "7", "7", "UTE.CM.GG.000007-7.1", "A", "accept", ""],                      # coal: outside the fuels of the sensitivity
    ["G8", "v", "8", "", "", "N", "none", ""],                                              # no record
])
UNITS = _units([["G1", 100.0, "gas"], ["G2", 300.0, "gas"], ["G3", 200.0, "gas"], ["G4", 150.0, "gas"], ["G5", 100.0, "gas"], ["G6", 500.0, "gas"],
                ["G7", 400.0, "coal"], ["G8", 50.0, "gas"]])
GEN = _gen({"UTE.GN.AA.000001-1.1": (400 * HOURS * 0.25, 8760, 0), "UTE.GN.BB.000002-2.1": (0.0, 8760, 0), "UTE.GN.DD.000004-4.1": (100 * HOURS, 8760, 0),
            "UTE.GN.EE.000005-5.1": (200 * HOURS * 0.5, 8760, 0), "UTE.GN.FF.000006-6.1": (300 * HOURS * 0.5, 8760, 0), "UTE.CM.GG.000007-7.1": (400 * HOURS, 8760, 0)})


def test_unit_factors_follow_the_rules_of_d62():
    cf, st = OC.unit_capacity_factors(TABLE, UNITS, GEN, HOURS, ["gas"])
    assert cf[0] == pytest.approx(0.25) and cf[1] == pytest.approx(0.25)                   # one record, 400 MW of units, shared by capacity
    assert np.isnan(cf[2]) and np.isnan(cf[3])                                              # zero generation and absent record are N, never zero
    assert np.isnan(cf[4])                                                                  # rejected unit never enters
    assert cf[5] == pytest.approx(0.5)                                                      # composite: both records over the 500 MW of the unit
    assert np.isnan(cf[6]) and np.isnan(cf[7])                                              # coal outside the fuels; row without a record
    assert not (cf == 0.0).any()
    assert st["units_with_factor"] == 3 and st["n_zero_generation"] == 1 and st["n_no_data"] == 1 and st["n_rejected_or_unmatched"] == 2
    assert st["by_fuel"]["gas"] == {"accepted": 5, "with_factor": 3, "n_no_data": 1, "n_zero_generation": 1}
    assert st["n_outside_fuels"] == 1 and st["ids_zero_generation"] == ["G3"] and st["ids_no_data"] == ["G4"]


def test_unit_factors_of_a_shared_record_use_the_capacity_of_the_units_of_the_record():
    gen = _gen({"UTE.GN.AA.000001-1.1": (80 * HOURS, 8760, 0)})
    cf, _ = OC.unit_capacity_factors(TABLE.iloc[:2], UNITS.iloc[:2], gen, HOURS, ["gas"])
    assert cf[0] == cf[1] == pytest.approx(0.2) and (cf * np.array([100.0, 300.0])).sum() * HOURS == pytest.approx(80 * HOURS)


def test_a_code_shared_by_two_rows_of_the_table_raises():
    table = _table([["G1", "p", "1", "1", "UTE.GN.AA.000001-1.1", "A", "accept", ""], ["G2", "q", "1", "2", "UTE.GN.AA.000001-1.1 + UTE.GN.BB.000002-2.1", "A", "accept", ""]])
    with pytest.raises(OC.CapacityFactorError, match="more than one"):
        OC.unit_capacity_factors(table, UNITS.iloc[:2], GEN, HOURS, ["gas"])


def test_units_and_table_must_be_the_same_set():
    with pytest.raises(OC.CapacityFactorError, match="differ"):
        OC.unit_capacity_factors(TABLE, UNITS.iloc[:7], GEN, HOURS, ["gas"])


def test_factors_above_one_are_reported_and_kept():
    gen = _gen({"UTE.GN.AA.000001-1.1": (400 * HOURS * 1.2, 8760, 0)})
    cf, st = OC.unit_capacity_factors(TABLE.iloc[:2], UNITS.iloc[:2], gen, HOURS, ["gas"])
    assert cf[0] == pytest.approx(1.2) and st["ids_factor_above_one"] == ["G1", "G2"]


def test_rescaled_weighted_mean_equals_the_fleet_factor_and_units_without_data_keep_it():
    fleet = np.full(5, 0.4)
    obs = np.array([0.1, 0.3, np.nan, 0.5, np.nan])
    cap = np.array([100.0, 300.0, 50.0, 100.0, 70.0])
    out = OC.apply_unit_capacity_factors(fleet, obs, cap, np.zeros(5, dtype=bool), True)
    have = np.isfinite(obs)
    assert (cap[have] * out[have]).sum() / cap[have].sum() == pytest.approx(0.4)
    assert out[2] == 0.4 and out[4] == 0.4                                                  # N: the fleet factor, never zero
    assert out[1] / out[0] == pytest.approx(3.0)                                            # the relative differences survive


def test_observed_variant_keeps_the_observed_values_and_n_takes_the_fleet_factor():
    fleet = np.array([0.4, 0.4, 0.55])
    out = OC.apply_unit_capacity_factors(fleet, np.array([0.1, np.nan, 0.0]), np.array([1.0, 1.0, 1.0]), np.array([False, False, True]), False)
    assert out.tolist() == [0.1, 0.4, 0.55]                                                 # a zero never enters, even if it reaches here


def test_rescaling_is_done_by_fuel():
    fleet = np.array([0.4, 0.4, 0.6, 0.6])
    obs = np.array([0.2, 0.2, 0.9, 0.9])
    out = OC.apply_unit_capacity_factors(fleet, obs, np.ones(4), np.array([False, False, True, True]), True)
    assert out == pytest.approx([0.4, 0.4, 0.6, 0.6])


def test_rescaled_factor_is_limited_to_one_and_the_limited_units_are_flagged():
    fleet = np.full(4, 0.8)
    obs = np.array([0.1, 0.5, 0.9, np.nan])
    capped = np.zeros(4, dtype=bool)
    out = OC.apply_unit_capacity_factors(fleet, obs, np.ones(4), np.zeros(4, dtype=bool), True, capped=capped)   # the scale is 1.6: the third unit would reach 1.44
    assert out == pytest.approx([0.16, 0.8, 1.0, 0.8])
    assert capped.tolist() == [False, False, True, False]


def test_limit_does_not_touch_factors_below_one_units_without_data_or_the_observed_variant():
    fleet = np.array([0.4, 0.4, 1.1])
    obs = np.array([0.2, 0.6, np.nan])
    capped = np.ones(3, dtype=bool)                                                         # reset by the call
    out = OC.apply_unit_capacity_factors(fleet, obs, np.ones(3), np.zeros(3, dtype=bool), True, capped=capped)
    assert out[:2] == pytest.approx([0.4 * 0.2 / 0.4, 0.4 * 0.6 / 0.4]) and out[2] == 1.1       # no unit above one: same as before; a unit without data keeps its fleet factor
    assert not capped.any()
    seen = np.zeros(3, dtype=bool)
    out = OC.apply_unit_capacity_factors(np.full(3, 0.8), np.array([1.2, 0.5, np.nan]), np.ones(3), np.zeros(3, dtype=bool), False, capped=seen)
    assert out[0] == 1.2 and not seen.any()                                                 # as observed, nothing is limited


def test_no_data_at_all_is_the_identity():
    fleet = np.array([0.4, 0.4, 0.6])
    for rescale in (True, False):
        assert np.array_equal(OC.apply_unit_capacity_factors(fleet, np.full(3, np.nan), np.ones(3), np.array([False, False, True]), rescale), fleet)


def test_repository_config_and_table_are_consistent():
    config = OC.read_config()
    assert config["fuels"] == ["gas"] and set(config["variants"]) == {"cf_rescaled", "cf_observed"}
    assert config["variants"]["cf_rescaled"] == {"rescale": True} and config["variants"]["cf_observed"] == {"rescale": False}
    table = O.read_crosswalk(O.read_bra_config()["crosswalk"])
    accepted = table[table["decision"].isin(O.ACCEPTED)]
    groups = {}
    for text in accepted["aneel_ceg"]:
        groups.setdefault(text, set()).update(OC.split_ceg(text))
    codes = [c for g in groups.values() for c in g]
    assert len(codes) == len(set(codes))                                                    # no record is shared by two groups


def test_brazil_reader_finds_the_files_under_the_data_root(tmp_path, monkeypatch):
    """The config path is relative to the data root (it already starts with the interim folder)."""
    config = dict(CONFIG, ons_dir="interim/ons_2023")
    folder = tmp_path / "interim"
    folder.mkdir()
    rows = {m: [[f"2023-{m:02d}-01T00:00:00", "UTE.GN.AA.000001-1.01", "50.0"]] for m in range(1, 13)}
    ons = _ons_folder(folder, rows)
    ons.rename(folder / "ons_2023")
    table_path = tmp_path / "t.csv"
    TABLE.iloc[:1].to_csv(table_path, index=False)
    monkeypatch.setattr(OC, "read_config", lambda: config | {"fuels": ["gas"], "variants": {}, "chunk_rows": {"central": 2}})
    monkeypatch.setattr(O, "read_bra_config", lambda: {"crosswalk": table_path})
    OC._generation_cached.cache_clear()
    settings = SimpleNamespace(paths=SimpleNamespace(data_root=tmp_path), data_dir=lambda name: tmp_path / name,
                               competitiveness=SimpleNamespace(constants=SimpleNamespace(hours_per_year=HOURS)))
    cf, status = OC.brazil_unit_capacity_factors(settings, UNITS.iloc[:1])
    assert cf[0] == pytest.approx(600.0 / (100.0 * HOURS)) and status["units_with_factor"] == 1 and status["ons_dir"] == "interim/ons_2023"
    OC._generation_cached.cache_clear()


def _country_tech_setup(monkeypatch, calls):
    settings = SimpleNamespace(potential=SimpleNamespace(mc=SimpleNamespace(n_draws=2, protected_scenario_probabilities=None)), economics=SimpleNamespace(n_draws=2, distribution="d"))
    for module, name in ((R.T, "load_tables"), (R.T, "table_path"), (R.MC, "param_ranges"), (R.E, "draw_economics"), (R.E, "economic_ranges"), (R.K, "draw_benchmarks"),
                         (R.K, "benchmark_ranges"), (R.K, "fossil_units"), (R.K, "fleet_cf"), (R, "draw_retirement"), (R, "retirement_ranges")):
        monkeypatch.setattr(module, name, lambda *a: {})
    monkeypatch.setattr(R.MC, "draw_parameters", lambda *a: {"rho": None})
    monkeypatch.setattr(R, "observed_srmc", lambda s, c, u, variant=None: (variant or "base", None, {"variant": variant or "base"}))
    monkeypatch.setattr(R, "brazil_unit_capacity_factors", lambda s, u: (np.array([0.1]), {"units_with_factor": 1}))
    monkeypatch.setattr(R, "read_cf_config", lambda: {"variants": {"cf_rescaled": {"rescale": True}, "cf_observed": {"rescale": False}}})

    def screen(*a, **k):
        calls.append(k)
        return {"obs_seen": a[-3], "kwargs": sorted(k)}
    monkeypatch.setattr(R, "screen", screen)
    return settings, SimpleNamespace(stream=lambda *a: None)


def test_base_run_and_every_other_country_are_untouched_by_the_capacity_factor(monkeypatch):
    calls = []
    settings, rng = _country_tech_setup(monkeypatch, calls)
    res_ind = R.country_tech(settings, None, None, "IND", "solar_pv", rng, {"IND": (2025, 1.0)})
    assert calls == [{}] and res_ind["kwargs"] == [] and "capacity_factor" not in res_ind      # equivalence: not BRA, no extra argument, no extra key
    calls.clear()
    res_bra = R.country_tech(settings, None, None, "BRA", "solar_pv", rng, {"BRA": (2025, 1.0)})
    assert res_bra["kwargs"] == [] and res_bra["obs_seen"] == "base"                              # the base of BRA is the same call as before
    assert calls[:5] == [{}] * 5                                                                  # base and the four observed-cost variants
    variants = res_bra["capacity_factor"]["variants"]
    assert set(variants) == {"cf_rescaled", "cf_observed"} and res_bra["capacity_factor"]["status"] == {"units_with_factor": 1}
    assert variants["cf_rescaled"]["obs_seen"] == "base" and variants["cf_rescaled"]["kwargs"] == ["cf_obs", "cf_rescale"]
    assert [k["cf_rescale"] for k in calls[5:]] == [True, False] and all(np.array_equal(k["cf_obs"], [0.1]) for k in calls[5:])
