"""Command 13c: ``docs/RESULTS_C13c.md`` (``python -m gfb.economics.report13c``): observed costs, anchors, investment scenarios and facts for the text."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from gfb.core.config import load_settings
from gfb.economics.anchors import anchor_budgets
from gfb.economics.budget_grid import grid_index_for_pct
from gfb.economics.propose import ISO
from gfb.economics.report_variants import bra_variant_lines


def _q(d, i=0, nd=1, scale=1.0):
    return f"{d['p05'][i] * scale:,.{nd}f} / {d['p50'][i] * scale:,.{nd}f} / {d['p95'][i] * scale:,.{nd}f}"


def main(argv=None) -> int:
    root = Path(__file__).resolve().parents[3]
    s = load_settings(root / "config" / "settings.yaml")
    qc = s.data_dir("outputs") / "qc"
    anchors = anchor_budgets(s, root)
    inv = {iso: json.loads((qc / f"investment_{iso}.json").read_text(encoding="utf-8")) for iso in ISO}
    ret = {iso: json.loads((qc / f"retirement_{iso}.json").read_text(encoding="utf-8")) for iso in ISO}
    facts = {iso: json.loads((s.data_dir("outputs") / f"narrative_facts_{iso}.json").read_text(encoding="utf-8")) for iso in ISO}
    h = s.investment.horizon_years
    L = ["# Command 13c: observed costs, transition-investment scenarios and figure plan\n",
         "## Observed thermal costs (item 1)\n",
         "| Country | Status | Source | Units matched | Capacity matched | Median relative bias of the model | IQR | Median absolute error | Observed inside the model P5-P95 |", "|---|---|---|---|---|---|---|---|---|"]
    for iso in ("BRA", "IND"):
        x = ret[iso]["techs"]["solar_pv"]
        o = x["observed"]
        v = x.get("observed_vs_modeled")
        if o["status"] == "matched" and v:
            L.append(f"| {iso} | {o['status']} | {o['source']} | {o['units_matched']} of {o['units_total']} ({100 * o['match_rate_units']:.0f}%) | {100 * o['capacity_matched_share']:.0f}% | {100 * v['median_relative_bias']:+.0f}% | "
                     f"{100 * v['p25']:+.0f}% to {100 * v['p75']:+.0f}% | {100 * v['median_abs_relative_error']:.0f}% | {100 * v['share_observed_inside_p5_p95_of_model']:.0f}% |")
        elif o["status"] == "validation only":
            b = x["validation_upper_bound"]
            L.append(f"| {iso} | {o['status']} | {o['source']} (upper bound: {o['kind']}) | {o['units_matched']} of {o['units_total']} ({100 * o['match_rate_units']:.0f}%) | {100 * o['capacity_matched_share']:.0f}% | "
                     f"ratio modelled SRMC / bound: median {b['median_ratio_srmc_to_bound']:.2f} | IQR {b['p25']:.2f} to {b['p75']:.2f} | share of units with SRMC below the bound {100 * b['share_units_srmc_below_bound']:.0f}% | n/a |")
        else:
            L.append(f"| {iso} | {o['status']} | {o.get('detail', '')} | - | - | - | - | - | - |")
    L += ["\nBRA: the observed CVU replaces the modeled SRMC of the matched units only in the retirement screen of Command 13b (summarized in the table above); the investment scenarios of Command 13c do not use it. IND: only a validation bound (L-36).\n"]
    L += bra_variant_lines(ret, f"{s.competitiveness.map_radius_km:g}", f"{s.competitiveness.map_capture_rate:.2f}")
    L += ["## Anchors of the budget axis (D-54d), USD billion per year of 2024 and % of the GDP\n", "| Country | GDP (USD bn) | (i) current investment | (ii) official plan | (iii) Paris-compatible (2 degrees) |", "|---|---|---|---|---|"]
    for iso in ISO:
        a = anchors[iso]["anchors"]

        def cell(k):
            x = a[k]
            if x["value"] is None:
                return f"absent: {x['reason']}"
            pg = f"{x['pct_gdp']:.2f}% of GDP" if x.get("pct_gdp") is not None else "share of GDP not derived"
            reg = " [REGION]" if x.get("region") else ""
            return f"{x['value']:,.1f} ({pg}){reg}; {x['scope']}" + (f"; {x['period']}" if "period" in x else "")
        L.append(f"| {iso} | {anchors[iso]['gdp_usd_bn']:,.0f} | {cell('i')} | {cell('ii')} | {cell('iii')} |")
    L += [f"\n## Results at the end of the horizon of {h} years (P5 / P50 / P95; radius {s.competitiveness.map_radius_km:g} km)\n",
          "Annual budget on the grid of 0-2% of the GDP (selected points) and at the anchors. Capacity in GW; energy TWh/yr; displaced share of the fossil generation; MtCO2/yr and cumulative over the horizon; mean LCOE of the energy bought (USD/MWh). "
          "`Saturated` is the share of draws in which the renewable-stock purchase pass reaches its available-stock limit before the requested budget is fully allocated; it is a diagnostic, not a storage or adequacy metric.\n",
          "| Country | Budget | USD bn/yr | Solar GW | Wind GW | Energy TWh/yr | Fossil generation displaced (%) | MtCO2/yr | MtCO2 cumulative | Mean LCOE | Saturated |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for iso in ISO:
        d = inv[iso]
        gp = d["budgets"]["grid_pct_gdp"]
        for pct in (0.25, 0.5, 1.0, 2.0):
            j = grid_index_for_pct(
                gp, pct, source=f"outputs/qc/investment_{iso}.json: budgets.grid_pct_gdp"
            )
            b = d["by_budget"]["grid"]
            L.append(f"| {iso} | {gp[j]:.2f}% of GDP | {d['budgets']['grid_usd_bn_yr'][j]:,.1f} | {_q(b['gw_solar_pv'], j, 0)} | {_q(b['gw_wind_onshore'], j, 0)} | {_q(b['ene'], j, 0)} | {_q(b['disp_share'], j, 0, 100)} | "
                     f"{_q(b['co2_mt_yr'], j, 0)} | {_q(b['co2_cum_mt'], j, 0)} | {_q(b['lcoe'], j, 0)} | {100 * b['saturated_share'][j]:.0f}% |")
        for k in ("i", "ii", "iii"):
            if f"anchor_{k}" in d["by_budget"]:
                b = d["by_budget"][f"anchor_{k}"]
                reg = " [region]" if d["anchors"][k].get("region") else ""
                L.append(f"| {iso} | anchor ({k}){reg} | {d['budgets']['anchors_usd_bn_yr'][f'anchor_{k}']:,.1f} | {_q(b['gw_solar_pv'], 0, 0)} | {_q(b['gw_wind_onshore'], 0, 0)} | {_q(b['ene'], 0, 0)} | "
                         f"{_q(b['disp_share'], 0, 0, 100)} | {_q(b['co2_mt_yr'], 0, 0)} | {_q(b['co2_cum_mt'], 0, 0)} | {_q(b['lcoe'], 0, 0)} | {100 * b['saturated_share'][0]:.0f}% |")
    L += ["\n## Facts for the text (central parameters; `outputs/narrative_facts_<ISO>.json`)\n",
          "| Country | Anchor | Solar GW / wind GW | Main regions (solar; wind) | Fossil displaced (%) | MtCO2/yr | Fuel displaced (coal / gas, %) | Thermal regions displaced |", "|---|---|---|---|---|---|---|---|"]
    for iso in ISO:
        fact_rows = [(k, f) for k, f in facts[iso]["anchors"].items()]
        if facts[iso].get("reference_scenario") is not None:
            fact_rows.append(("D-55", facts[iso]["reference_scenario"]))
        for k, f in fact_rows:
            ts, tw = f["tech"]["solar_pv"], f["tech"]["wind_onshore"]
            fs = f["fuel_displaced_share"]
            fs_txt = "n/a" if fs["coal"] is None else f"{100 * fs['coal']:.0f} / {100 * fs['gas']:.0f}"
            L.append(f"| {iso} | {k} | {ts['gw']:,.0f} / {tw['gw']:,.0f} | {', '.join(ts['main_regions'][:3])}; {', '.join(tw['main_regions'][:3])} | {100 * f['share_of_fossil_generation_displaced']:.0f} | "
                     f"{f['co2_avoided_mt_yr']:,.0f} | {fs_txt} | {', '.join(list(f['thermal_regions_displaced_twh_yr'])[:3])} |")
    L += ["\nFigures: `docs/FIGURE_PLAN.md`; `figures/c13c`. Statistics: `outputs/qc/investment_<ISO>.json`, `outputs/qc/investment_rng_manifest.json`.\n"]
    (root / "docs" / "RESULTS_C13c.md").write_text("\n".join(L), encoding="utf-8")
    print("RESULTS_C13c.md written", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
