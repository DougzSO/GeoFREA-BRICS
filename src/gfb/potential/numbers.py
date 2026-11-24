"""D-14: ``outputs/manuscript_numbers.json``, every number cited in the manuscript, generated from the pipeline reports.

``python -m gfb.potential.numbers``

Each entry has a value, a unit, the report it comes from (file and key path) and the command that produced it. ``validate`` checks that every value is a finite number, that
keys are unique and that every entry names its source. Numbers are stored at full precision; rounding to 2-3 significant figures is done by the text, not here.
"""

from __future__ import annotations

import hashlib
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict

from gfb.core.config import load_settings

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


def build(root: Path, settings) -> Dict[str, object]:
    qc = settings.data_dir("outputs") / "qc"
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
    s = load_settings(root / "config" / "settings.yaml")
    doc = build(root, s)
    out = s.data_dir("outputs") / "manuscript_numbers.json"
    out.write_text(json.dumps(doc, indent=1), encoding="utf-8")
    print(f"{doc['meta']['n_numbers']} numbers written", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
