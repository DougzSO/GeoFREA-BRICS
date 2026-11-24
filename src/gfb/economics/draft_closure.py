"""Command 12a-closure, item 5: DRAFT diagnostics with the closed parameters (nothing here is active).

``python -m gfb.economics.draft_closure``

1. Median LCOE per country x technology with the connection included: for every cell of the joint table (CF x distance to the grid, central parameters),
   ``LCOE = ((CAPEX + spur x distance + POI) x CRF + fixed O&M) / (CF x 8.76)`` in USD/MWh, area-weighted median.
2. Break-even capture rate: the LCOE of the cell over the benchmark (the cheaper of the new-build coal and gas LCOE of the country, central), area-weighted median, and the
   share of the area whose LCOE is at or below ``capture rate x benchmark`` for the scenarios of D-45. The LCOE includes the connection, the benchmark is plant-level
   (the sources exclude grid costs): the comparison is declared as such.
3. Median short-run marginal cost (SRMC) of the operating coal and gas fleets (GEM), capacity-weighted: ``fuel price x heat rate / efficiency + variable O&M``.

Corners combine low (or high) values of every parameter of the item and are not a probability statement. Output: ``outputs/qc/economics_closure.json`` and the section
``CLOSURE`` of ``docs/ECONOMIC_SOURCES.md``.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Dict, List, Sequence

import numpy as np
import yaml

from gfb.core.config import load_settings
from gfb.economics.draft_lcoe import crf
from gfb.economics.joint import joint_path
from gfb.economics.propose import FUELS, ISO, TECHS
from gfb.io.layers import load_gem

MARK_BEGIN, MARK_END = "<!-- CLOSURE BEGIN -->", "<!-- CLOSURE END -->"
GAS_FUEL = "fossil gas"


def weighted_quantile(values: np.ndarray, weights: np.ndarray, q: float) -> float:
    order = np.argsort(values, kind="stable")
    v, w = values[order], weights[order]
    c = np.cumsum(w)
    return float(v[min(int(np.searchsorted(c, q * c[-1])), len(v) - 1)])


def weighted_share_at_or_below(values: np.ndarray, weights: np.ndarray, limit: float) -> float:
    return float(weights[values <= limit].sum() / weights.sum())


def lcoe_cells(joint: Dict[str, np.ndarray], capex: float, spur_per_kw_km: float, poi: float, fom: float, rate: float, years: float) -> Dict[str, np.ndarray]:
    """LCOE (USD/MWh) of every cell of the joint table with area > 0, with the area weights."""
    step_cf, step_d = float(joint["cf_bin_step"]), float(joint["dist_step_km"])
    area = joint["area"]
    nb, nd = area.shape
    cf = (np.arange(nb) + 0.5) * step_cf
    dist = (np.arange(nd) + 0.5) * step_d
    CF, D = np.meshgrid(cf, dist, indexing="ij")
    m = area > 0
    c = crf(rate, years)
    return {"lcoe": ((capex + spur_per_kw_km * D[m] + poi) * c + fom) / (CF[m] * 8.76), "lcoe_no_connection": (capex * c + fom) / (CF[m] * 8.76), "w": area[m]}


def srmc_usd_mwh(price_per_mmbtu: float, efficiency: float, vom: float, kj_per_mmbtu: float, kj_per_kwh: float) -> float:
    heat_rate_mmbtu_mwh = kj_per_kwh * 1000.0 / kj_per_mmbtu / efficiency
    return price_per_mmbtu * heat_rate_mmbtu_mwh + vom


def fleet_srmc(gem, iso: str, fuel: str, prop: Dict[str, object], which: str, conv: Dict[str, float]) -> Dict[str, float]:
    """Capacity-weighted median SRMC of the operating fleet; ``which`` is low, central or high (every input at that end of its range)."""
    d = gem[(gem["iso3"] == iso) & (gem["status"] == "operating")]
    if fuel == "coal":
        d = d[d["type"] == "coal"]
    else:
        d = d[(d["type"] == "oil/gas") & d["fuel"].astype("string").str.contains(GAS_FUEL, case=False, na=False)]
    d = d.dropna(subset=["capacity_mw"])
    if d.empty:
        return {"capacity_mw": 0.0, "median": float("nan")}
    fp = prop["economics.fuel_price"][f"{iso}.{fuel}"][which]
    mmbtu_per_t = conv["coal_reference_kcal_per_kg"] * 1000.0 * conv["kcal_it_to_kj"] / conv["kj_per_mmbtu"]
    price = fp / mmbtu_per_t if fuel == "coal" else fp
    om = prop["economics.thermal_om_usd_per_mwh"][f"{fuel}_total"][which]
    share = prop["economics.thermal_om_usd_per_mwh"]["variable_share"][which]
    effs = prop["economics.efficiency"][fuel]
    # the cheapest corner has the highest efficiency: invert the end of the efficiency range
    eff_end = {"low": "high", "central": "central", "high": "low"}[which]
    tech = d["technology"].astype("string").fillna("unknown").to_numpy()
    eff = np.array([effs.get(t, effs["unknown"])[eff_end] for t in tech])
    srmc = np.array([srmc_usd_mwh(price, e, share * om, conv["kj_per_mmbtu"], conv["kj_per_kwh"]) for e in eff])
    mw = d["capacity_mw"].to_numpy(float)
    return {"capacity_mw": float(mw.sum()), "median": weighted_quantile(srmc, mw, 0.5), "p25": weighted_quantile(srmc, mw, 0.25), "p75": weighted_quantile(srmc, mw, 0.75)}


def main(argv=None) -> int:
    root = Path(__file__).resolve().parents[3]
    s = load_settings(root / "config" / "settings.yaml")
    prop = yaml.safe_load((root / "config" / "economics_proposed.yaml").read_text(encoding="utf-8"))["proposed"]
    conv = prop["economics.conversions"]
    scen = prop["economics.value_adjustment"]["capture_rate_scenarios"]
    sp, poi_all = prop["economics.connection"]["spur_usd_per_mw_km"], prop["economics.connection"]["poi_usd_per_kw"]
    res: Dict[str, object] = {"capture_rate_scenarios": scen, "countries": {}}
    rows_l: List[str] = []
    rows_s: List[str] = []
    for iso in ISO:
        res["countries"][iso] = {}
        bench = {k: prop["economics.fossil_lcoe_usd_mwh"][f"{iso}.{f}"] for k, f in (("coal", "coal"), ("gas", "gas"))}
        pick = min(FUELS, key=lambda f: bench[f]["central"])
        b = bench[pick]
        for t in TECHS:
            k = f"{iso}.{t}"
            j = dict(np.load(joint_path(s, iso, t)))
            cx, om, w = prop["economics.capex_usd_per_kw"][k], prop["economics.fixed_om_usd_per_kw_year"][k], prop["economics.wacc_real"][k]
            life, poi = prop["economics.economic_life_years"][t], poi_all[t]
            ends = {"central": (cx["central"], sp["central"], poi["central"], om["central"], w["central"], life["central"]),
                    "low_cost": (cx["low"], sp["low"], poi["low"], om["low"], w["low"], life["high"]),
                    "high_cost": (cx["high"], sp["high"], poi["high"], om["high"], w["high"], life["low"])}
            cells = {name: lcoe_cells(j, e[0], e[1] / 1000.0, e[2], e[3], e[4], e[5]) for name, e in ends.items()}
            c = cells["central"]
            med = weighted_quantile(c["lcoe"], c["w"], 0.5)
            med0 = weighted_quantile(c["lcoe_no_connection"], c["w"], 0.5)
            lo, hi = weighted_quantile(cells["low_cost"]["lcoe"], cells["low_cost"]["w"], 0.5), weighted_quantile(cells["high_cost"]["lcoe"], cells["high_cost"]["w"], 0.5)
            dist = (np.arange(j["area"].shape[1]) + 0.5) * float(j["dist_step_km"])
            md = float((j["area"].sum(axis=0) * dist).sum() / j["area"].sum())
            share = {f"{x:.2f}": weighted_share_at_or_below(c["lcoe"], c["w"], x * b["central"]) for x in scen}
            res["countries"][iso][t] = {"benchmark_fuel": pick, "benchmark_usd_mwh": {"low": b["low"], "central": b["central"], "high": b["high"]}, "available_area_km2": float(j["area"].sum()),
                                        "mean_distance_to_grid_km": md, "lcoe_median_usd_mwh": {"central": med, "central_without_connection": med0, "low_cost_corner": lo, "high_cost_corner": hi},
                                        "break_even_capture_rate_median": {"central": med / b["central"], "low_cost_over_high_benchmark": lo / b["high"], "high_cost_over_low_benchmark": hi / b["low"]},
                                        "area_share_competitive": share}
            rows_l.append(f"| {iso} | {t} | {j['area'].sum():,.0f} | {md:.0f} | {med0:.0f} | {med:.0f} ({lo:.0f}-{hi:.0f}) | {pick} {b['central']:.0f} ({b['low']:.0f}-{b['high']:.0f}) | "
                          f"{med / b['central']:.2f} ({lo / b['high']:.2f}-{hi / b['low']:.2f}) | " + " / ".join(f"{100 * share[f'{x:.2f}']:.0f}%" for x in scen) + " |")
            print(rows_l[-1], flush=True)
    gem = load_gem(s).data
    for iso in ISO:
        res["countries"][iso]["srmc"] = {}
        for f in FUELS:
            r = {w: fleet_srmc(gem, iso, f, prop, w, conv) for w in ("low", "central", "high")}
            res["countries"][iso]["srmc"][f] = r
            if r["central"]["capacity_mw"] > 0:
                rows_s.append(f"| {iso} | {f} | {r['central']['capacity_mw'] / 1000:,.1f} | {r['central']['median']:.0f} ({r['central']['p25']:.0f}-{r['central']['p75']:.0f}) | {r['low']['median']:.0f}-{r['high']['median']:.0f} |")
                print(rows_s[-1], flush=True)
    (s.data_dir("outputs") / "qc" / "economics_closure.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    block = ("\n## CLOSURE DRAFT (order of magnitude only; nothing is active)\n\n"
             "### LCOE with the grid connection, break-even capture rate and competitive area\n\n"
             "Central parameters of Command 11 (area above the central minimum CF); central economics of `config/economics_proposed.yaml`; the distance to the grid is the one of "
             "`dist_grid_km` (2 km bins, bin centre); spur line at the central USD/MW/km and POI at the central USD/kW. Benchmark: the cheaper of the new-build coal and gas LCOE "
             "of the country (central; range in parentheses; RUS and ZAF are regional proxies, AUTHOR_ASSUMPTION), which is plant-level (grid costs excluded in the sources). "
             "Break-even capture rate = median LCOE / benchmark. Competitive area: share of the available area whose LCOE is at or below capture rate x benchmark, for capture "
             f"rates {' / '.join(f'{x:.2f}' for x in scen)} (D-45). Corners combine the low-cost (or high-cost) end of every parameter and are not a probability statement.\n\n"
             "| Country | Tech | Area km2 | Mean distance km | Median LCOE no connection | Median LCOE with connection (corners) USD/MWh | Benchmark USD/MWh | Break-even capture rate (corners) | Competitive area at 1.00 / 0.85 / 0.70 |\n"
             "|---|---|---|---|---|---|---|---|---|\n" + "\n".join(rows_l) + "\n\n"
             "### SRMC of the operating thermal fleet (GEM), USD/MWh\n\n"
             "Capacity-weighted median (interquartile range) at the central inputs and the median at the all-low and all-high corners: `fuel price x heat rate / efficiency + variable O&M` "
             "(fuel price, efficiency by GEM technology, variable share of the O&M of `economics_proposed.yaml`; no carbon price). Gas = units whose fuel includes fossil gas.\n\n"
             "| Country | Fuel | Fleet GW | Median SRMC central (P25-P75) | Median low-high corners |\n|---|---|---|---|---|\n" + "\n".join(rows_s) + "\n")
    md = root / "docs" / "ECONOMIC_SOURCES.md"
    text = md.read_text(encoding="utf-8")
    a, b_ = text.index(MARK_BEGIN), text.index(MARK_END)
    md.write_text(text[: a + len(MARK_BEGIN)] + block + text[b_:], encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
