"""Commands 12a and 12a-closure: turns ``config/economics_sources.yaml`` into ``config/economics_proposed.yaml`` (NOT ACTIVE) and the tables of docs/ECONOMIC_SOURCES.md.

``python -m gfb.economics.propose``

Rule (same as Command 8b): low / central / high = minimum / median / maximum of the representative values of the independent sources. WACC (D-44): the
sources FRI26 and IRENACOC23 are read as nominal in the central (Fisher conversion with the declared inflation); the high also admits the value as printed
(the "real" reading); the Damodaran value is the minimum-WACC floor of IRENA (Box A.2), a lower bound. USD of other years are brought to the base year with the
declared deflator. Value adjustment (D-45) is a set of capture-rate scenarios, not an estimated parameter.
"""

from __future__ import annotations

import statistics
import sys
from pathlib import Path
from typing import Dict, List

import yaml

ISO = ("BRA", "RUS", "IND", "CHN", "ZAF")
TECHS = ("solar_pv", "wind_onshore")
FUELS = ("coal", "gas")
MARK_BEGIN, MARK_END = "<!-- TABLES BEGIN -->", "<!-- TABLES END -->"


def real_from_nominal(nominal: float, inflation: float) -> float:
    return (1.0 + nominal) / (1.0 + inflation) - 1.0


def damodaran_floor(rf: float, debt_share: float, margin: float, spread: float, tax: float, erp: float) -> float:
    """IRENA Box A.2: nominal USD WACC floor, without technology premia."""
    cod = (rf + spread + margin) * (1.0 - tax)
    coe = rf + erp
    return debt_share * cod + (1.0 - debt_share) * coe


def deflate(value: float, year: int, src: Dict[str, object]) -> float:
    cpi = src["deflator"]["cpi_annual_mean"]
    return float(value) * cpi[src["deflator"]["base_year"]] / cpi[int(year)]


def lmh(values: List[float]) -> Dict[str, float]:
    return {"low": min(values), "central": statistics.median(values), "high": max(values)}


def wacc_block(src: Dict[str, object]) -> Dict[str, object]:
    infl = float(src["fisher"]["expected_inflation"])
    dm = src["damodaran_floor"]
    wacc: Dict[str, object] = {}
    for iso in ISO:
        for t in TECHS:
            vals: List[Dict[str, object]] = []
            for sk in ("FRI26", "IRENACOC23"):
                v = src["wacc_nominal"][sk]["values"].get(iso, {}).get(t)
                if v is not None:
                    vals.append({"source": sk, "nominal": v, "real": real_from_nominal(v, infl)})
            c = dm["countries"][iso]
            f = damodaran_floor(dm["risk_free_usd_adjusted"], dm["debt_share"], dm["lender_margin"], c["default_spread"], c["tax"], c["total_erp"])
            vals.append({"source": "DAM26 floor", "nominal": f, "real": real_from_nominal(f, infl)})
            reals = [x["real"] for x in vals]
            as_printed = [x["nominal"] for x in vals if x["source"] != "DAM26 floor"]
            wacc[f"{iso}.{t}"] = {"low": round(min(reals), 4), "central": round(statistics.median(reals), 4), "high": round(max(reals + as_printed), 4),
                                  "unit": "real after-tax USD, fraction", "n_sources": len(vals), "tier": "PARTIAL", "decision": "D-44",
                                  "values": [{k: (round(v, 4) if isinstance(v, float) else v) for k, v in x.items()} for x in vals]}
    return wacc


def life_block(src: Dict[str, object]) -> Dict[str, object]:
    out: Dict[str, object] = {}
    for t in TECHS:
        rows = src["economic_life_years_by_source"][t]
        out[t] = lmh([float(r["value"]) for r in rows]) | {"n_sources": len(rows), "tier": "PROPOSED" if len(rows) >= 3 else "PARTIAL", "sources": [r["source"] for r in rows]}
    for f in FUELS:
        rows = src["economic_life_years_by_source"][f]
        v = float(rows[0]["value"])
        out[f] = {"low": None, "central": v, "high": None, "n_sources": 1, "tier": "PARTIAL", "sources": [rows[0]["source"]],
                  "note": "single harmonised value; no range in the sources read (informs C13 only)"}
    return out


def connection_block(src: Dict[str, object]) -> Dict[str, object]:
    c = src["connection"]
    km = float(src["conversions"]["mile_to_km"])
    defl = deflate(1.0, c["spur"]["usd_year"], src)
    per_mw_km = [x["usd_per_kw_mile"] * 1000.0 / km * defl for x in c["spur"]["classes"]]
    out: Dict[str, object] = {"spur_usd_per_mw_km": lmh(per_mw_km) | {"n_sources": 1, "tier": "PARTIAL", "source": "FCE17",
                                                                     "note": f"single-circuit cost per kW and mile of three ERCOT voltage classes (345, 138, 69 kV; plant capacity 1,500, 230, 110 MW), USD {c['spur']['usd_year']} x {defl:.4f} to {src['deflator']['base_year']} USD; low is the large plant, high the small plant"},
                                "terrain_multipliers": c["spur"]["terrain_multipliers_wecc"]}
    dp = deflate(1.0, c["poi"]["usd_year"], src)
    poi: Dict[str, object] = {}
    for t in TECHS:
        v = c["poi"]["usd_per_kw"][t] * dp
        poi[t] = {"low": c["poi"]["low_factor"] * v, "central": v, "high": c["poi"]["usd_per_kw"]["class_high_coal_hydro_nuclear"] * dp, "n_sources": 1, "tier": "PARTIAL",
                  "source": "FCE17", "note": c["poi"]["bounds_note"] + f" USD {c['poi']['usd_year']} x {dp:.4f}."}
    out["poi_usd_per_kw"] = poi
    return out


def separable_carbon(row: Dict[str, object]) -> float:
    """D-58: the carbon cost that the base removes from a fossil LCOE row (USD/MWh of the year of the row): the carbon column of an IEANEA20 row; zero for a WEO25 row,
    whose carbon cost (``includes_carbon``) cannot be separated. A row that does not declare its carbon is an error."""
    field = {"IEANEA20": "carbon", "WEO25": "includes_carbon"}.get(row["source"])
    if field is None:
        raise ValueError(f"fossil_lcoe: no carbon rule (D-58) for the source {row['source']}: {row['locator']}")
    if field not in row:
        raise ValueError(f"fossil_lcoe: {row['source']} row without the field '{field}' (D-58): {row['locator']}")
    return float(row["carbon"]) if field == "carbon" else 0.0


def fossil_block(src: Dict[str, object], with_carbon: bool = False) -> Dict[str, object]:
    """New-build fossil LCOE ranges. D-58: the base leaves out the separable carbon cost of the rows; ``with_carbon`` keeps the values as printed (sensitivity)."""
    out: Dict[str, object] = {}
    pool: Dict[str, List[float]] = {f: [] for f in FUELS}
    for f in FUELS:
        for iso, rows in src["fossil_lcoe"][f].items():
            removed = [0.0 if with_carbon else c for c in map(separable_carbon, rows)]
            vals = [deflate(r[k] - c, r["usd_year"], src) for r, c in zip(rows, removed, strict=True) for k in ("low", "value", "high") if k in r]
            pool[f] += vals
            out[f"{iso}.{f}"] = lmh(vals) | {"n_sources": len({r["source"] for r in rows}), "tier": "PARTIAL", "sources": sorted({r["source"] for r in rows}), "unit": "USD/MWh (2024 USD)"}
    for iso in ("RUS", "ZAF"):
        for f in FUELS:
            out[f"{iso}.{f}"] = lmh(pool[f]) | {"n_sources": 0, "tier": "AUTHOR_ASSUMPTION", "sources": ["proxy: set of BRA, CHN, IND values"], "unit": "USD/MWh (2024 USD)"}
    return out


def domestic_fuel_prices(src: Dict[str, object], base: Dict[str, object]) -> Dict[str, object]:
    """D-47: domestic prices as the central; the high is the import reference (the central of ``base``) when the source gives no upper value."""
    d = src["domestic_fuel_prices"]
    fx = d["fx_lcu_per_usd"]
    conv = src["conversions"]
    gj_per_t_ref = conv["coal_reference_kcal_per_kg"] * conv["kcal_it_to_kj"] / 1000.0          # GJ per tonne of 6,000 kcal/kg coal
    out: Dict[str, object] = {}
    ic = d["IND_coal"]                       # Coal India modulated price by grade, per tonne of 6,000 kcal/kg equivalent
    vals = []
    for g in ic["grades"]:
        mid = sum(g["gcv_kcal_kg"]) / 2.0
        vals.append(g["rs_per_t"] * ic["wpi_factor_2024"] / mid * conv["coal_reference_kcal_per_kg"] / fx["IND"][ic["price_year"]])
    out["IND.coal"] = {"low": min(vals), "central": statistics.median(vals), "high": base["IND.coal"]["central"], "n_sources": 1, "tier": "PARTIAL", "sources": ["CIL23", "CIL24", "WB"],
                       "basis": "domestic (mine price, freight excluded: lower bound); high = import reference", "grades_usd_per_t": dict(zip([g["grade"] for g in ic["grades"]], vals, strict=True))}
    cc = d["CHN_coal"]                       # NDRC range of the long-term contract price at Qinhuangdao (5,500 kcal)
    f = conv["coal_reference_kcal_per_kg"] / cc["kcal_kg"] / fx["CHN"][cc["price_year"]]
    out["CHN.coal"] = {"low": cc["cny_per_t"]["low"] * f, "central": cc["cny_per_t"]["central"] * f, "high": cc["cny_per_t"]["high"] * f, "n_sources": 1, "tier": "PARTIAL",
                       "sources": ["NDRC22", "WB"], "basis": "domestic (long-term contract range at Qinhuangdao, VAT included)"}
    zc = d["ZAF_coal"]                       # Eskom own generation cost per tonne burnt (upper bound of the coal cost)
    r_per_t = zc["own_generation_cost_rm"] / zc["coal_burnt_mt"]
    central = r_per_t * gj_per_t_ref / zc["gcv_mj_kg"] / fx["ZAF"][zc["price_year"]]
    out["ZAF.coal"] = {"low": float(src["fuel_prices"]["weo25"]["coal_usd_per_tonne"]["united_states"]["steps_2035"]), "central": central,
                       "high": deflate(src["fuel_prices"]["ieanea20"]["coal_usd_per_tonne"]["asia"], src["fuel_prices"]["ieanea20"]["usd_year"], src), "n_sources": 1, "tier": "PARTIAL",
                       "sources": ["ESKOM25", "WB", "IEANEA20", "WEO25"],
                       "basis": "domestic (Eskom own generation cost per tonne burnt: upper bound of the coal cost); low = mine-mouth United States (AUTHOR_ASSUMPTION); high = import reference",
                       "eskom_r_per_t": r_per_t}
    rg = d["RUS_gas"]                        # regulated wholesale gas price band by pricing belt
    f = 1.0 / (rg["kj_m3"] * 1000.0 / conv["kj_per_mmbtu"]) / fx["RUS"][rg["price_year"]]
    out["RUS.gas"] = {"low": min(rg["belts_min_rub_per_1000m3"]) * f, "central": statistics.median(rg["belts_max_rub_per_1000m3"]) * f, "high": base["RUS.gas"]["central"],
                      "n_sources": 1, "tier": "PARTIAL", "sources": ["FAS25", "WB"],
                      "basis": "domestic (regulated wholesale price, transport excluded; low = minimum level of the cheapest belt, central = median of the maximum levels of the 56 belts); high = import reference"}
    return out


def fuel_price_block(src: Dict[str, object]) -> Dict[str, object]:
    fp = src["fuel_prices"]
    out: Dict[str, object] = {}
    allpts: Dict[str, List[float]] = {"coal": [], "gas": []}
    for iso in ("BRA", "CHN", "IND", "RUS"):
        reg, weo = fp["mapping"][iso]
        for fuel, key in (("coal", "coal_usd_per_tonne"), ("gas", "gas_usd_per_mmbtu")):
            pts = [deflate(fp["ieanea20"][key][reg], fp["ieanea20"]["usd_year"], src)] + [float(v) for v in fp["weo25"][key][weo].values()]
            allpts[fuel] += pts
            out[f"{iso}.{fuel}"] = lmh(pts) | {"n_sources": 2, "tier": "PARTIAL", "sources": ["IEANEA20", "WEO25"], "n_points": len(pts)}
    for fuel in ("coal", "gas"):
        out[f"ZAF.{fuel}"] = lmh(allpts[fuel]) | {"n_sources": 0, "tier": "AUTHOR_ASSUMPTION", "sources": ["proxy: all points of BRA, CHN, IND, RUS"], "n_points": len(allpts[fuel])}
    out.update(domestic_fuel_prices(src, out))
    for iso in ISO:
        for fuel in FUELS:
            out[f"{iso}.{fuel}"].setdefault("basis", "import-priced regional reference (proxy)")
    out["BRA.coal"]["note"] = out["BRA.gas"]["note"] = src["domestic_fuel_prices"]["BRA"]["declaration"]
    out["units"] = {"coal": "USD/tonne of 6,000 kcal/kg coal (2024 USD)", "gas": "USD/MBtu (2024 USD)"}
    return out


def thermal_om_block(src: Dict[str, object]) -> Dict[str, object]:
    om = src["thermal_om_usd_per_mwh"]
    y = om["usd_year"]
    coal = [deflate(v, y, src) for vs in om["coal"].values() for v in vs]
    gas = [deflate(v, y, src) for k in ("gas_ccgt", "gas_ocgt") for vs in om[k].values() for v in vs]
    return {"coal_total": lmh(coal) | {"tier": "PARTIAL", "n_sources": 1, "source": "IEANEA20"}, "gas_total": lmh(gas) | {"tier": "PARTIAL", "n_sources": 1, "source": "IEANEA20"},
            "variable_share": dict(om["variable_share"])}


def firming_usd_per_mwh(src: Dict[str, object]) -> Dict[str, Dict[str, float]]:
    """LAZ26 formula by grid operator and technology: (1 - ELCC) x Net CONE (USD/kW-month) x 12 / (CF x 8.76), USD/MWh."""
    fm = src["retirement"]["firming"]
    out: Dict[str, Dict[str, float]] = {}
    for tech, key in (("solar_pv", "solar"), ("wind_onshore", "wind")):
        out[tech] = {iso: (1.0 - v[key]["elcc"]) * v["net_cone"] * 12.0 / (v[key]["cf"] * float(src["conversions"]["hours_per_year"]) / 1000.0) for iso, v in fm["isos"].items()}
    return out


def retirement_block(src: Dict[str, object]) -> Dict[str, object]:
    """D-50, D-51, D-52 (Command 13b): going-forward cost, replacement capital cost, thermal life, emission factors and firming adder."""
    r = src["retirement"]
    y = r["sl18_usd_year"]
    out: Dict[str, object] = {}
    out["fixed_om_usd_per_kw_yr"] = {k: {"low": deflate(v["low"], y, src), "central": deflate(v["central"], y, src), "high": deflate(v["high"], y, src), "tier": "PARTIAL", "n_sources": 1,
                                         "sources": ["SL18", "FRED"], "locator": v["locator"]} for k, v in r["fixed_om_usd_per_kw_yr"].items()}
    out["maintenance_capex_usd_per_kw_yr"] = {k: {"low": deflate(v["low"], y, src), "central": deflate(v["central"], y, src), "high": deflate(v["high"], y, src), "tier": "PARTIAL", "n_sources": 1,
                                                  "sources": ["SL18", "FRED"], "locator": v["locator"]} for k, v in r["maintenance_capex_usd_per_kw_yr"].items()}
    cm = r["coal_maintenance_capex"]
    out["coal_maintenance_capex"] = {
        "intercept": {k: deflate(cm["intercept"][k], y, src) for k in ("low", "central", "high")} | {"tier": "PARTIAL", "sources": ["EIA19", "SL18", "FRED"], "note": cm["intercept"]["locator"]},
        "age_slope": {k: deflate(cm["age_slope"][k], y, src) for k in ("low", "central", "high")} | {"tier": "AUTHOR_ASSUMPTION", "note": cm["age_slope"]["note"]},
        "fgd_adder_effective": {k: deflate(cm["fgd_adder_effective"][k], y, src) for k in ("low", "central", "high")} | {"tier": "AUTHOR_ASSUMPTION", "note": cm["fgd_adder_effective"]["note"]}}
    out["avoidable_fixed_om_share"] = dict(r["avoidable_fixed_om_share"])
    rc = r["replacement_capex_usd_per_kw"]
    y2 = rc["usd_year"]
    cap: Dict[str, object] = {}
    for f in FUELS:
        rows = {iso: [deflate(x["value"], y2, src) for x in rs] for iso, rs in rc[f].items()}
        pooled = [v for vs in rows.values() for v in vs]
        pl = lmh(pooled)
        for iso in ISO:
            if iso in rows:
                cap[f"{iso}.{f}"] = {"low": pl["low"], "central": statistics.median(rows[iso]), "high": pl["high"], "tier": "PARTIAL", "n_sources": 1, "sources": ["IEANEA20", "FRED"],
                                     "basis": "central: median of the rows of the country; low and high: pooled regional range"}
            else:
                cap[f"{iso}.{f}"] = dict(pl) | {"tier": "AUTHOR_ASSUMPTION", "n_sources": 0, "sources": ["proxy: pooled rows of BRA, CHN, IND"], "basis": "regional proxy (declared)"}
    out["replacement_capex_usd_per_kw"] = cap
    out["thermal_life_years"] = {f: {"low": v["central"] * v["low_factor"], "central": float(v["central"]), "high": v["central"] * v["high_factor"], "tier": "PARTIAL", "n_sources": 1, "sources": ["IEANEA20"],
                                     "basis": "harmonised value of IEANEA20 (Chapter 2); range = 50% to 150% of it, the interval varied in IEANEA20 Section 5.3"} for f, v in r["thermal_life_years"].items()}
    out["emission_factor_kg_per_gj"] = {f: {"low": v["low"], "central": v["central"], "high": v["high"], "tier": "PARTIAL", "n_sources": 1, "sources": ["IPCC06"], "locator": v["locator"]}
                                        for f, v in r["emission_factor_kg_per_gj"].items()}
    fm = firming_usd_per_mwh(src)
    out["firming_usd_per_mwh"] = {t: {"low": 0.0, "central": statistics.median(v.values()), "high": max(v.values()), "tier": "AUTHOR_ASSUMPTION", "n_sources": 1, "sources": ["LAZ26"],
                                      "by_operator": {k: round(x, 2) for k, x in v.items()}, "basis": r["firming"]["rule"], "usd_year": r["firming"]["usd_year"]} for t, v in fm.items()}
    return out


def build(src: Dict[str, object]) -> Dict[str, object]:
    out: Dict[str, object] = {"economics.wacc_real": wacc_block(src)}
    for key, label in (("capex", "economics.capex_usd_per_kw"), ("fixed_om", "economics.fixed_om_usd_per_kw_year")):
        d: Dict[str, object] = {}
        for t in TECHS:
            for iso in ISO:
                e = src[key][t].get(iso) or src[key][t]["all"]
                d[f"{iso}.{t}"] = {"low": e["low"], "central": e["central"], "high": e["high"], "n_sources": 1, "tier": "PARTIAL", "source": "IRENA24C", "locator": e["locator"]}
                if key == "capex":
                    d[f"{iso}.{t}"] |= {"basis": e["unit_basis"], "scope": e["scope"]}
        out[label] = d
    out["economics.economic_life_years"] = life_block(src)
    out["economics.connection"] = connection_block(src)
    out["economics.value_adjustment"] = {"capture_rate_scenarios": src["value_adjustment"]["scenarios_capture_rate"], "decision": "D-45", "tier": "SCENARIO",
                                         "anchors": [a["source"] for a in src["value_adjustment"]["anchors"]], "note": src["value_adjustment"]["note"]}
    out["economics.fossil_lcoe_usd_mwh"] = fossil_block(src)
    out["economics.fossil_lcoe_with_carbon_usd_mwh"] = fossil_block(src, with_carbon=True)
    out["economics.fuel_price"] = fuel_price_block(src)
    out["economics.efficiency"] = src["efficiency"]
    out["economics.thermal_om_usd_per_mwh"] = thermal_om_block(src)
    out["economics.conversions"] = src["conversions"]
    out["economics.retirement"] = retirement_block(src)
    return out


def _f(x: float, nd: int = 1) -> str:
    return f"{x:.{nd}f}"


def tables(prop: Dict[str, object]) -> str:
    L: List[str] = []
    L.append("### Capital cost, USD/kW (low / central / high = 5th percentile / weighted average / 95th percentile of the 2024 projects; IRENA24C)\n")
    L.append("| Country | Solar PV (USD/kW DC) | Scope | Wind onshore (USD/kW AC) | Scope | Tier |\n|---|---|---|---|---|---|")
    for iso in ISO:
        s, w = prop["economics.capex_usd_per_kw"][f"{iso}.solar_pv"], prop["economics.capex_usd_per_kw"][f"{iso}.wind_onshore"]
        L.append(f"| {iso} | {s['low']} / {s['central']} / {s['high']} | {s['scope']} | {w['low']} / {w['central']} / {w['high']} | {w['scope']} | PARTIAL (n=1) |")
    L.append("\n### Fixed O&M, USD/kW/year (IRENA24C Tables A3 and A4; wide range accepted, OQ-29)\n")
    L.append("| Country | Solar PV | Wind onshore | Tier |\n|---|---|---|---|")
    for iso in ISO:
        s, w = prop["economics.fixed_om_usd_per_kw_year"][f"{iso}.solar_pv"], prop["economics.fixed_om_usd_per_kw_year"][f"{iso}.wind_onshore"]
        L.append(f"| {iso} | {s['low']} / {s['central']} / {s['high']} | {w['low']} / {w['central']} / {w['high']} | PARTIAL (n=1) |")
    L.append("\n### WACC, real after-tax USD (D-44: sources read as nominal in the central; the high also admits the printed value; min / median / max)\n")
    L.append("| Country | Tech | Low | Central | High | n | Tier | Sources (nominal as printed -> real) |\n|---|---|---|---|---|---|---|---|")
    for iso in ISO:
        for t in TECHS:
            e = prop["economics.wacc_real"][f"{iso}.{t}"]
            det = "; ".join(f"{v['source']} {v['nominal'] * 100:.1f}% -> {v['real'] * 100:.1f}%" for v in e["values"])
            L.append(f"| {iso} | {t} | {e['low'] * 100:.1f}% | {e['central'] * 100:.1f}% | {e['high'] * 100:.1f}% | {e['n_sources']} | {e['tier']} | {det} |")
    L.append("\n### Economic life, years (min / median / max of one value per source)\n")
    L.append("| Technology | Low | Central | High | Sources | Tier |\n|---|---|---|---|---|---|")
    life = prop["economics.economic_life_years"]
    for t in TECHS:
        e = life[t]
        L.append(f"| {t} | {_f(e['low'])} | {_f(e['central'])} | {_f(e['high'])} | {', '.join(e['sources'])} | {e['tier']} |")
    for f in FUELS:
        e = life[f]
        L.append(f"| {f} (thermal, Command 13) | - | {_f(e['central'])} | - | {', '.join(e['sources'])} | {e['tier']} (no range) |")
    c = prop["economics.connection"]
    s = c["spur_usd_per_mw_km"]
    L.append("\n### Grid connection (FCE17; 2024 USD)\n")
    L.append("| Parameter | Low | Central | High | Tier | Note |\n|---|---|---|---|---|---|")
    L.append(f"| Spur line, USD/MW/km | {_f(s['low'], 0)} | {_f(s['central'], 0)} | {_f(s['high'], 0)} | {s['tier']} | {s['note']} |")
    for t in TECHS:
        p = c["poi_usd_per_kw"][t]
        L.append(f"| Interconnection fixed (POI), USD/kW, {t} | {_f(p['low'], 0)} | {_f(p['central'], 0)} | {_f(p['high'], 0)} | {p['tier']} | {p['note']} |")
    L.append("\nTerrain multipliers of the spur line (WECC, FCE17 Table 4): " + ", ".join(f"{k} {v}" for k, v in c["terrain_multipliers"].items()) + ".\n")
    va = prop["economics.value_adjustment"]
    L.append("### Value adjustment (D-45)\n")
    L.append(f"Capture-rate scenarios {', '.join(f'{x:.2f}' for x in va['capture_rate_scenarios'])} of the benchmark price, anchored in {', '.join(va['anchors'])}; {va['note']}\n")
    for key, title in (("economics.fossil_lcoe_usd_mwh", "### Fossil new-build LCOE, USD/MWh (2024 USD): base of D-58, without the carbon column of the IEANEA20 rows "
                                                         "(the WEO25 values of China include a carbon cost; RUS and ZAF inherit it)\n"),
                       ("economics.fossil_lcoe_with_carbon_usd_mwh", "\n### Fossil new-build LCOE, USD/MWh (2024 USD): sensitivity of D-58, with the carbon column of the IEANEA20 rows\n")):
        L.append(title)
        L.append("| Country | Fuel | Low | Central | High | Tier | Sources |\n|---|---|---|---|---|---|---|")
        for iso in ISO:
            for f in FUELS:
                e = prop[key][f"{iso}.{f}"]
                L.append(f"| {iso} | {f} | {_f(e['low'])} | {_f(e['central'])} | {_f(e['high'])} | {e['tier']} | {', '.join(e['sources'])} |")
    L.append("\n### Fuel prices (D-47: domestic price as the central where the source was read in full text; import-priced reference otherwise; 2024 USD or the price year of the source)\n")
    L.append("| Country | Coal USD/t (6,000 kcal/kg) | Coal basis | Gas USD/MBtu | Gas basis | Tier (coal / gas) |\n|---|---|---|---|---|---|")
    fpz = prop["economics.fuel_price"]
    for iso in ISO:
        a, b = fpz[f"{iso}.coal"], fpz[f"{iso}.gas"]
        L.append(f"| {iso} | {_f(a['low'])} / {_f(a['central'])} / {_f(a['high'])} | {a['basis']} | {_f(b['low'], 2)} / {_f(b['central'], 2)} / {_f(b['high'], 2)} | {b['basis']} | {a['tier']} / {b['tier']} |")
    L.append("\n### Efficiency by plant technology (IEANEA20; low / central / high)\n")
    L.append("| Fuel | GEM technology | Low | Central | High | Tier | Basis |\n|---|---|---|---|---|---|---|")
    for f in FUELS:
        for tech, e in prop["economics.efficiency"][f].items():
            L.append(f"| {f} | {tech} | {e['low']:.2f} | {e['central']:.2f} | {e['high']:.2f} | {e['tier']} | {e['basis']} |")
    om = prop["economics.thermal_om_usd_per_mwh"]
    L.append("\n### Thermal O&M, USD/MWh (2024 USD, total of fixed and variable) and the variable share\n")
    L.append("| Fuel | Low | Central | High | Tier |\n|---|---|---|---|---|")
    for f in ("coal_total", "gas_total"):
        L.append(f"| {f} | {_f(om[f]['low'])} | {_f(om[f]['central'])} | {_f(om[f]['high'])} | {om[f]['tier']} |")
    vs = om["variable_share"]
    L.append(f"| variable share of the total | {vs['low']} | {vs['central']} | {vs['high']} | {vs['tier']} |")
    rt = prop["economics.retirement"]
    L.append("\n### Going-forward cost of an existing thermal unit (Command 13b, D-50; Sargent & Lundy for the EIA, observed United States fleet, brought to 2024 USD)\n")
    L.append("| Parameter | Low | Central | High | Tier | Source |\n|---|---|---|---|---|---|")
    for k, e in rt["fixed_om_usd_per_kw_yr"].items():
        L.append(f"| Fixed O&M, USD/kW-yr, {k} | {_f(e['low'])} | {_f(e['central'])} | {_f(e['high'])} | {e['tier']} | {e['locator']} |")
    for k, e in rt["maintenance_capex_usd_per_kw_yr"].items():
        L.append(f"| Maintenance CAPEX, USD/kW-yr, {k} | {_f(e['low'])} | {_f(e['central'])} | {_f(e['high'])} | {e['tier']} | {e['locator']} |")
    cm = rt["coal_maintenance_capex"]
    for k in ("intercept", "age_slope", "fgd_adder_effective"):
        e = cm[k]
        L.append(f"| Maintenance CAPEX of coal, {k} | {e['low']:.3f} | {e['central']:.3f} | {e['high']:.3f} | {e['tier']} | EIA19 regression CAPEX = intercept + slope x age + adder x FGD |")
    e = rt["avoidable_fixed_om_share"]
    L.append(f"| Avoidable share of the fixed O&M | {e['low']} | {e['central']} | {e['high']} | {e['tier']} | {e['note']} |")
    L.append("\n### Replacement capital cost of thermal plants (overnight, USD/kW, 2024 USD; IEANEA20 Tables 3.2a, 3.2b and 3.3) and thermal life\n")
    L.append("| Country | Fuel | Low | Central | High | Tier |\n|---|---|---|---|---|---|")
    for iso in ISO:
        for f in FUELS:
            e = rt["replacement_capex_usd_per_kw"][f"{iso}.{f}"]
            L.append(f"| {iso} | {f} | {_f(e['low'], 0)} | {_f(e['central'], 0)} | {_f(e['high'], 0)} | {e['tier']} |")
    for f, e in rt["thermal_life_years"].items():
        L.append(f"| all | {f} life, years | {_f(e['low'], 0)} | {_f(e['central'], 0)} | {_f(e['high'], 0)} | {e['tier']} |")
    L.append("\n### Emission factors (IPCC06, kg CO2/GJ of fuel, net calorific value) and firming adder (LAZ26 formula, USD/MWh)\n")
    L.append("| Parameter | Low | Central | High | Tier | Note |\n|---|---|---|---|---|---|")
    for f, e in rt["emission_factor_kg_per_gj"].items():
        L.append(f"| CO2 emission factor, {f} | {e['low']} | {e['central']} | {e['high']} | {e['tier']} | {e['locator']} |")
    for tkey, e in rt["firming_usd_per_mwh"].items():
        L.append(f"| Firming adder, {tkey} | {_f(e['low'])} | {_f(e['central'])} | {_f(e['high'])} | {e['tier']} | by operator {e['by_operator']} (USD {e['usd_year']}); {e['basis']} |")
    return "\n".join(L) + "\n"


def main(argv=None) -> int:
    root = Path(__file__).resolve().parents[3]
    src = yaml.safe_load((root / "config" / "economics_sources.yaml").read_text(encoding="utf-8"))
    prop = build(src)
    head = ("# Proposed economic parameters (Commands 12a and 12a-closure). NOT ACTIVE: no stage reads this file. Generated by `python -m gfb.economics.propose` from config/economics_sources.yaml.\n"
            "# Rule: low/central/high = min/median/max of independent sources read in full text; AUTHOR_ASSUMPTION = declared proxy or range (wide).\n")
    (root / "config" / "economics_proposed.yaml").write_text(head + yaml.safe_dump({"proposed": prop}, sort_keys=False, allow_unicode=True), encoding="utf-8")
    md = root / "docs" / "ECONOMIC_SOURCES.md"
    text = md.read_text(encoding="utf-8")
    a, b = text.index(MARK_BEGIN), text.index(MARK_END)
    md.write_text(text[: a + len(MARK_BEGIN)] + "\n" + tables(prop) + text[b:], encoding="utf-8")
    print("economics_proposed.yaml and the tables of ECONOMIC_SOURCES.md written", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
