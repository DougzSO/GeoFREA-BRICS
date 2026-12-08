"""D-14: ``outputs/manuscript_numbers.json``, every number cited in the manuscript, generated from the pipeline reports.

``python -m gfb.potential.numbers``

Each entry has a value, a unit, the report it comes from (file and key path) and the command that produced it. ``validate`` checks that every value is a finite number, that
keys are unique and that every entry names its source. Numbers are stored at full precision; rounding to 2-3 significant figures is done by the text, not here.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict

from gfb.core.config import load_settings
from gfb.economics import composite as CP
from gfb.economics.budget_grid import grid_index_for_pct

ISO = ("BRA", "RUS", "IND", "CHN", "ZAF")
TECHS = ("solar_pv", "wind_onshore")


class NumbersError(Exception):
    pass


def validate(doc: Dict[str, object]) -> None:
    nums = doc["numbers"]
    if not nums:
        raise NumbersError("no numbers")
    for k, e in nums.items():
        if set(e) != {"value", "unit", "source", "command"}:
            raise NumbersError(f"{k}: fields {sorted(e)}")
        if not isinstance(e["value"], (int, float)) or isinstance(e["value"], bool) or not math.isfinite(e["value"]):
            raise NumbersError(f"{k}: value {e['value']!r} is not a finite number")
        if not e["source"] or not e["unit"]:
            raise NumbersError(f"{k}: empty source or unit")


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _label(qc: Path, d: Path) -> str:
    """The directory written in the ``source`` field: relative to ``outputs/qc`` when inside it, otherwise its name."""
    try:
        rel = d.resolve().relative_to(qc.resolve()).as_posix()
    except ValueError:
        return d.name
    return "outputs/qc" if rel == "." else f"outputs/qc/{rel}"


def require_inputs(qc: Path, c14_qc: Path) -> None:
    """D-14 (no silent fallback): every report that feeds the manuscript numbers must exist; all missing files are listed at once."""
    names = [qc / f"{kind}_{iso}.json" for kind in ("criteria", "uncertainty", "potential", "lcoe", "retirement", "investment") for iso in ISO]
    names += [qc / CP.COMPOSITE_DIR / f"competitiveness_{iso}.json" for iso in ISO] + [qc / CP.COMPOSITE_DIR / CP.INDEX_NAME]
    names += [qc / n for n in ("gem_threshold.json", "ghi_conversion.json")] + [c14_qc / "sobol_independence.json"]
    names += [c14_qc / f"sobol_{iso}.json" for iso in ISO]
    missing = [str(p) for p in names if not p.is_file()]
    if missing:
        raise NumbersError(f"{len(missing)} input report(s) missing (C14 reports come from --c14-dir): " + "; ".join(missing))


def build(root: Path, settings, c14_dir: Path | None = None, allow_missing: bool = False) -> Dict[str, object]:
    """``allow_missing`` is only for partial fixtures in tests; the command line always requires every input."""
    qc = settings.data_dir("outputs") / "qc"
    c14_qc = Path(c14_dir) if c14_dir is not None else qc
    if not allow_missing:
        require_inputs(qc, c14_qc)
    nums: Dict[str, Dict[str, object]] = {}

    def add(key, value, unit, src, cmd):
        if key in nums:
            raise NumbersError(f"duplicate key {key}")
        if value is None:
            return
        nums[key] = {"value": float(value), "unit": unit, "source": src, "command": cmd}

    for iso in ISO:
        crit = json.loads((qc / f"criteria_{iso}.json").read_text(encoding="utf-8"))
        unc = json.loads((qc / f"uncertainty_{iso}.json").read_text(encoding="utf-8"))
        pot = json.loads((qc / f"potential_{iso}.json").read_text(encoding="utf-8"))
        for t in TECHS:
            k = f"{iso}.{t}"
            c = crit["techs"][t]
            f = f"outputs/qc/criteria_{iso}.json: techs.{t}"
            add(f"{k}.country_area_km2", c["country_km2"], "km2", f + ".country_km2", "C8")
            add(f"{k}.available_area_km2", c["available_km2"], "km2", f + ".available_km2", "C8")
            add(f"{k}.available_share_of_country", c["available_share_of_country"], "fraction", f + ".available_share_of_country", "C8")
            add(f"{k}.available_area_removed_by_min_cf_km2", c["removed_by_cf_min_km2"], "km2", f + ".removed_by_cf_min_km2", "C8/D-41")
            add(f"{k}.available_area_removed_by_min_cf_share", c["removed_by_cf_min_km2"] / c["available_before_cf_min_km2"], "fraction", f + ".removed_by_cf_min_km2 / available_before_cf_min_km2", "C8/D-41")
            p = pot["techs"][t]
            f = f"outputs/qc/potential_{iso}.json: techs.{t}"
            for lab in ("main", "alternative"):
                for q in ("p05", "p50", "p95", "mean"):
                    add(f"{k}.potential_gw.{lab}.{q}", p[lab]["gw"][q], "GW", f"{f}.{lab}.gw.{q}", "C11")
                    add(f"{k}.potential_twh_yr.{lab}.{q}", p[lab]["twh_yr"][q], "TWh/yr", f"{f}.{lab}.twh_yr.{q}", "C11")
                for q in ("p05", "p50", "p95"):
                    add(f"{k}.potential_area_km2.{lab}.{q}", p[lab]["area_km2"][q], "km2", f"{f}.{lab}.area_km2.{q}", "C11")
            for q in ("area_km2", "gw", "twh"):
                add(f"{k}.central.{q}", p["central"][q], {"area_km2": "km2", "gw": "GW", "twh": "TWh/yr"}[q], f"{f}.central.{q}", "C11")
            add(f"{k}.ceiling_lopez_style_gw", p["ceiling_lopez_style"]["gw"], "GW", f"{f}.ceiling_lopez_style.gw", "C11")
            add(f"{k}.installed_gw", p["sanity"]["installed_gw"], "GW", f"{f}.sanity.installed_gw", "C11")
            add(f"{k}.potential_p05_over_installed", p["sanity"]["p05_over_installed"], "ratio", f"{f}.sanity.p05_over_installed", "C11")
            for lv, e in p["at_literature_theta"].items():
                add(f"{k}.min_cf.{lv}.theta", e["theta"], "dimensionless", f"{f}.at_literature_theta.{lv}.theta", "C11/D-41")
                for q in ("p05", "p50", "p95"):
                    add(f"{k}.min_cf.{lv}.potential_gw.{q}", e["gw"][q], "GW", f"{f}.at_literature_theta.{lv}.gw.{q}", "C11/D-41")
                    add(f"{k}.min_cf.{lv}.potential_twh_yr.{q}", e["twh_yr"][q], "TWh/yr", f"{f}.at_literature_theta.{lv}.twh_yr.{q}", "C11/D-41")
            u = unc["techs"][t]
            f = f"outputs/qc/uncertainty_{iso}.json: techs.{t}"
            add(f"{k}.weights.realizations", u["n_realizations"], "count", f + ".n_realizations", "C10")
            add(f"{k}.weights.acceptance_rate", u["acceptance_rate"], "fraction", f + ".acceptance_rate", "C10")
            for zn, z in u["zones"].items():
                add(f"{k}.zone_{zn}.capacity_gw.p50", z["capacity_gw_central_rho"]["median"], "GW", f"{f}.zones.{zn}.capacity_gw_central_rho.median", "C10")
                for q in ("p05", "median", "p95"):
                    add(f"{k}.zone_{zn}.energy_twh_yr.{q}", z["energy_twh_yr_central_rho"][q], "TWh/yr", f"{f}.zones.{zn}.energy_twh_yr_central_rho.{q}", "C10")
                add(f"{k}.zone_{zn}.stable_area_km2", z["stable_area_km2"], "km2", f"{f}.zones.{zn}.stable_area_km2", "C10")
                add(f"{k}.zone_{zn}.stable_share_of_zone", z["stable_share_of_zone"], "fraction", f"{f}.zones.{zn}.stable_share_of_zone", "C10")
    for iso in ISO:
        lp = qc / f"lcoe_{iso}.json"
        if not lp.is_file():
            continue
        lc = json.loads(lp.read_text(encoding="utf-8"))
        for t in TECHS:
            x, k = lc["techs"][t], f"{iso}.{t}"
            f = f"outputs/qc/lcoe_{iso}.json: techs.{t}"
            add(f"{k}.lcoe.central_median_usd_mwh", x["lcoe_central_median_usd_mwh"], "USD/MWh", f + ".lcoe_central_median_usd_mwh", "C12")
            add(f"{k}.lcoe.central_median_without_connection_usd_mwh", x["lcoe_central_median_without_connection_usd_mwh"], "USD/MWh", f + ".lcoe_central_median_without_connection_usd_mwh", "C12")
            for lab in ("main", "alternative"):
                for q in ("p05", "p50", "p95"):
                    add(f"{k}.lcoe.{lab}.median_usd_mwh.{q}", x[lab]["lcoe_median_usd_mwh"][q], "USD/MWh", f"{f}.{lab}.lcoe_median_usd_mwh.{q}", "C12")
            for sh, d in x["lcoe_at_share_usd_mwh"].items():
                for q in ("p05", "p50", "p95"):
                    add(f"{k}.lcoe.at_capacity_share_{sh}.usd_mwh.{q}", d[q], "USD/MWh", f"{f}.lcoe_at_share_usd_mwh.{sh}.{q}", "C12")
            add(f"{k}.lcoe.capacity_gw_central_rho", x["capacity_gw_central_rho"], "GW", f + ".capacity_gw_central_rho", "C12")
            if "validation_bins_vs_pixels" in x:
                add(f"{k}.lcoe.validation_max_rel_diff", x["validation_bins_vs_pixels"]["max_rel_diff"], "fraction", f + ".validation_bins_vs_pixels.max_rel_diff", "C12")
    composites = {} if allow_missing and not (qc / CP.COMPOSITE_DIR / CP.INDEX_NAME).is_file() else CP.load(qc, ISO)
    for iso, cj in composites.items():
        for t in TECHS:
            x, k = cj["techs"][t], f"{iso}.{t}"
            f = f"outputs/qc/{CP.COMPOSITE_DIR}/competitiveness_{iso}.json: techs.{t}"
            a = x["level_a"]
            for q in ("p05", "p50", "p95"):
                add(f"{k}.competitive_a.technical_capacity_gw.{q}", a["technical_capacity_gw"][q], "GW", f"{f}.level_a.technical_capacity_gw.{q}", "C13")
            for cr, d in a["by_capture_rate"].items():
                for q in ("p05", "p50", "p95"):
                    add(f"{k}.competitive_a.capture_{cr}.capacity_gw.{q}", d["capacity_gw"][q], "GW", f"{f}.level_a.by_capture_rate.{cr}.capacity_gw.{q}", "C13")
                    add(f"{k}.competitive_a.capture_{cr}.energy_twh_yr.{q}", d["energy_twh_yr"][q], "TWh/yr", f"{f}.level_a.by_capture_rate.{cr}.energy_twh_yr.{q}", "C13")
                    add(f"{k}.competitive_a.capture_{cr}.share_of_technical.{q}", d["capacity_share_of_technical"][q], "fraction", f"{f}.level_a.by_capture_rate.{cr}.capacity_share_of_technical.{q}", "C13")
            b = x.get("level_b", {})
            if b.get("n_units"):
                add(f"{k}.thermal_b.units_screened", b["n_units"], "count", f + ".level_b.n_units", "C13")
                add(f"{k}.thermal_b.fleet_capacity_gw", b["capacity_gw"], "GW", f + ".level_b.capacity_gw", "C13")
                add(f"{k}.thermal_b.srmc_median_usd_mwh.p50", b["srmc_median_usd_mwh"]["p50"], "USD/MWh", f + ".level_b.srmc_median_usd_mwh.p50", "C13")
                for r, byc in b["by_radius"].items():
                    for cr, d in byc.items():
                        for q in ("p05", "p50", "p95"):
                            add(f"{k}.thermal_b.r{r}km.capture_{cr}.generation_share.{q}", d["generation_share"][q], "fraction", f"{f}.level_b.by_radius.{r}.{cr}.generation_share.{q}", "C13")
                            add(f"{k}.thermal_b.r{r}km.capture_{cr}.capacity_share.{q}", d["capacity_share"][q], "fraction", f"{f}.level_b.by_radius.{r}.{cr}.capacity_share.{q}", "C13")
            if "validation_d49" in x:
                add(f"{k}.competitive_a.validation_worst_rel_diff", x["validation_d49"]["worst_rel_diff_median"], "fraction", f + ".validation_d49.worst_rel_diff_median", "C13")
    for iso in ISO:
        rp = qc / f"retirement_{iso}.json"
        if not rp.is_file():
            continue
        rj = json.loads(rp.read_text(encoding="utf-8"))
        for t in TECHS:
            x, k = rj["techs"][t], f"{iso}.{t}"
            f = f"outputs/qc/retirement_{iso}.json: techs.{t}"
            if not x.get("n_units"):
                continue
            add(f"{k}.retirement.gfc_median_usd_mwh.p50", x["gfc_median_usd_mwh"]["p50"], "USD/MWh", f + ".gfc_median_usd_mwh.p50", "C13b")
            for bname in ("srmc", "gfc"):
                for r, byc in x["level_b"][bname].items():
                    for cr, d in byc.items():
                        for q in ("p05", "p50", "p95"):
                            add(f"{k}.thermal_b_{bname}.r{r}km.capture_{cr}.generation_share.{q}", d["generation_share"][q], "fraction", f"{f}.level_b.{bname}.{r}.{cr}.generation_share.{q}", "C13b")
            cc = x["carbon_curve"]
            for cr, byv in cc["by_capture_rate"].items():
                for v, d in byv.items():
                    for pi, price in enumerate(cc["price_usd_t"]):
                        if price in (25.0, 50.0, 100.0, 200.0):
                            for q in ("p05", "p50", "p95"):
                                add(f"{k}.carbon_price.capture_{cr}.{v}.price_{price:g}.capacity_share.{q}", d["capacity_share"][q][pi], "fraction", f"{f}.carbon_curve.by_capture_rate.{cr}.{v}.capacity_share.{q}[{pi}]", "C13b")
            for o, byc in x["replacement_cost"].items():
                for cr, bys in byc.items():
                    for sh, d in bys.items():
                        for key, unit in (("sub_nofirm", "USD bn/yr"), ("sub_total", "USD bn/yr"), ("pv", "USD bn"), ("invest", "USD bn"), ("usd_per_t", "USD/tCO2"), ("pct_gdp", "% of GDP")):
                            for q in ("p05", "p50", "p95"):
                                if q in d[key] and math.isfinite(d[key][q]):
                                    add(f"{k}.replacement_cost.order_{o}.capture_{cr}.share_{sh}.{key}.{q}", d[key][q], unit, f"{f}.replacement_cost.{o}.{cr}.{sh}.{key}.{q}", "C13b")
    for iso in ISO:
        ip = qc / f"investment_{iso}.json"
        if not ip.is_file():
            continue
        ij = json.loads(ip.read_text(encoding="utf-8"))
        f = f"outputs/qc/investment_{iso}.json"
        units = {"gw_solar_pv": "GW", "gw_wind_onshore": "GW", "gw_total": "GW", "ene": "TWh/yr", "disp_share": "fraction", "co2_mt_yr": "MtCO2/yr", "co2_cum_mt": "MtCO2", "lcoe": "USD/MWh", "invested_bn": "USD bn"}
        gp = ij["budgets"]["grid_pct_gdp"]
        for pct in (0.25, 0.5, 1.0, 1.5, 2.0):
            j = grid_index_for_pct(
                gp, pct, source=f"{f}: budgets.grid_pct_gdp"
            )
            for key, unit in units.items():
                for q in ("p05", "p50", "p95"):
                    add(f"{iso}.investment.grid_{pct:g}pct_gdp.{key}.{q}", ij["by_budget"]["grid"][key][q][j], unit, f"{f}: by_budget.grid.{key}.{q}[{j}]", "C13c")
            add(f"{iso}.investment.grid_{pct:g}pct_gdp.usd_bn_per_year", ij["budgets"]["grid_usd_bn_yr"][j], "USD bn/yr", f"{f}: budgets.grid_usd_bn_yr[{j}]", "C13c")
            add(f"{iso}.investment.grid_{pct:g}pct_gdp.saturated_share", ij["by_budget"]["grid"]["saturated_share"][j], "fraction", f"{f}: by_budget.grid.saturated_share[{j}]", "C13c")
        for a_name, a_val in ij["budgets"]["anchors_usd_bn_yr"].items():
            add(f"{iso}.investment.{a_name}.usd_bn_per_year", a_val, "USD bn/yr", f"{f}: budgets.anchors_usd_bn_yr.{a_name}", "C13c")
            for key, unit in units.items():
                for q in ("p05", "p50", "p95"):
                    add(f"{iso}.investment.{a_name}.{key}.{q}", ij["by_budget"][a_name][key][q][0], unit, f"{f}: by_budget.{a_name}.{key}.{q}[0]", "C13c")
    c14_label = _label(qc, c14_qc)
    sp = c14_qc / "sobol_independence.json"
    if sp.is_file():
        sj = json.loads(sp.read_text(encoding="utf-8"))
        add("sobol.independence.max_abs_rank_correlation", sj["max_abs_rank_correlation"], "dimensionless", f"{c14_label}/sobol_independence.json: max_abs_rank_correlation", "C14")
        add("sobol.independence.same_seed_rank_correlation_of_A_pattern", sj["same_seed_pattern_of_A"]["spearman_between_default_rng42_triangular_calls"], "dimensionless",
            f"{c14_label}/sobol_independence.json: same_seed_pattern_of_A", "C14")
    for iso in ISO:
        sp = c14_qc / f"sobol_{iso}.json"
        if not sp.is_file():
            continue
        sj = json.loads(sp.read_text(encoding="utf-8"))
        f = f"{c14_label}/sobol_{iso}.json"
        for t, d in sj.get("decomposition", {}).items():
            for nm, v in d["shares"].items():
                add(f"{iso}.{t}.lcoe_variance_share.{nm}", v, "fraction", f"{f}: decomposition.{t}.shares.{nm}", "C14")
        groups = [(f"{iso}.{t}", f"potential.{t}", d) for t, d in sj.get("potential", {}).items()]
        if "displacement" in sj:
            groups.append((f"{iso}.displacement_reference", "displacement", sj["displacement"]))
        for key, path, d in groups:
            add(f"{key}.sobol.n_final", d["n_final"], "count", f"{f}: {path}.n_final", "C14")
            unit_by_output = {
                "available_area_km2": "km2", "gw": "GW", "twh_yr": "TWh/yr",
                "lcoe_median": "USD/MWh", "disp_share": "fraction",
                "co2_mt_yr": "MtCO2/yr", "energy_twh": "TWh/yr",
            }
            for o, r in d["outputs"].items():
                base = f"{f}: {path}.outputs.{o}"
                unit = unit_by_output.get(o, "dimensionless")
                variance = r.get("var", r.get("variance"))
                if variance is not None:
                    add(f"{key}.sobol.{o}.variance", variance, f"({unit})^2", base + ".variance", "C14")
                for q, value in r.get("output_percentiles", {}).items():
                    add(f"{key}.sobol.{o}.{q}", value, unit, base + f".output_percentiles.{q}", "C14")
                if not r.get("estimable", True):
                    continue
                if "sum_S1" in r:
                    add(f"{key}.sobol.{o}.sum_S1", r["sum_S1"], "dimensionless", base + ".sum_S1", "C14")
                delta = r.get("max_abs_delta_ST_half_to_full")
                if delta is not None:
                    add(f"{key}.sobol.{o}.max_abs_delta_ST", delta, "dimensionless", base + ".max_abs_delta_ST_half_to_full", "C14")
                for nm in d["factors"]:
                    for ix in ("S1", "ST"):
                        if nm in r.get(ix, {}):
                            add(f"{key}.sobol.{o}.{ix}.{nm}", r[ix][nm], "dimensionless", base + f".{ix}.{nm}", "C14")
                        if nm in r.get(ix + "_conf", {}):
                            add(f"{key}.sobol.{o}.{ix}_conf.{nm}", r[ix + "_conf"][nm], "dimensionless", base + f".{ix}_conf.{nm}", "C14")
            for diagnostic, values in d.get("diagnostics", {}).items():
                for field in ("mean", "variance", "fraction_true", "count_true", "p05", "p50", "p95"):
                    if field in values:
                        add(f"{key}.sobol.diagnostic.{diagnostic}.{field}", values[field], "fraction" if field == "fraction_true" else "count" if field == "count_true" else "dimensionless", f"{f}: {path}.diagnostics.{diagnostic}.{field}", "C14")
    gem_p = qc / "gem_threshold.json"
    if gem_p.is_file():
        gem = json.loads(gem_p.read_text(encoding="utf-8"))
        for iso, d in gem["countries"].items():
            for t, e in d.items():
                f = f"outputs/qc/gem_threshold.json: countries.{iso}.{t}"
                add(f"{iso}.{t}.gem_operating_capacity_mw", e["capacity_mw"], "MW", f + ".capacity_mw", "C11/D-41")
                for lv, b in e["below"].items():
                    add(f"{iso}.{t}.gem_share_below_min_cf.{lv}", b["share_of_capacity_with_cf"], "fraction", f + f".below.{lv}.share_of_capacity_with_cf", "C11/D-41")
    ghi_p = qc / "ghi_conversion.json"
    if ghi_p.is_file():
        g = json.loads(ghi_p.read_text(encoding="utf-8"))
        add("solar_pv.ryberg_ghi_min_kwh_m2_day", g["ghi_min_kwh_m2_day"], "kWh/m2/day", "outputs/qc/ghi_conversion.json: ghi_min_kwh_m2_day", "C11/OQ-26")
        add("solar_pv.pvout_over_ghi_median_of_countries", g["pooled"]["median_of_country_medians"], "ratio", "outputs/qc/ghi_conversion.json: pooled.median_of_country_medians", "C11/OQ-26")
        add("solar_pv.min_cf_from_ryberg", g["pooled"]["cf_min"], "dimensionless", "outputs/qc/ghi_conversion.json: pooled.cf_min", "C11/OQ-26")
    doc = {"meta": {"generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "decision": "D-14",
                    "parameters_sha256": _sha(root / "config" / "parameters.yaml"), "settings_sha256": _sha(root / "config" / "settings.yaml"),
                    "n_numbers": len(nums)}, "numbers": nums}
    validate(doc)
    return doc


def main(argv=None) -> int:
    root = Path(__file__).resolve().parents[3]
    ap = argparse.ArgumentParser()
    ap.add_argument("--c14-dir", default="", help="C14 run directory; defaults to legacy outputs/qc inputs")
    a = ap.parse_args(argv)
    s = load_settings(root / "config" / "settings.yaml")
    doc = build(root, s, Path(a.c14_dir) if a.c14_dir else None)
    out = s.data_dir("outputs") / "manuscript_numbers.json"
    if out.is_file():
        backup = out.with_name(out.stem + ".before_C14_" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + out.suffix)
        shutil.copy2(out, backup)
    tmp = out.with_suffix(out.suffix + ".tmp")
    tmp.write_text(json.dumps(doc, indent=1), encoding="utf-8")
    tmp.replace(out)
    print(f"{doc['meta']['n_numbers']} numbers written | {out}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
