"""Command 13b: ``docs/RESULTS_C13b.md`` and the figures of ``figures/c13b`` (``python -m gfb.economics.report13b``)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

from gfb.core.config import load_settings
from gfb.economics.propose import ISO, TECHS
from gfb.economics.report_variants import bra_variant_lines

COLORS = {"1.00": "#08519c", "0.85": "#d94801", "0.70": "#238b45"}
NAME = {"solar_pv": "solar PV", "wind_onshore": "onshore wind"}
TCOL = {"solar_pv": "#e6a100", "wind_onshore": "#1f78b4"}
HIGHLIGHT = ("IND", "BRA", "ZAF")


def _q(d, nd=1, scale=1.0):
    if not np.isfinite(d.get("p50", float("nan"))):
        return "n/a"
    return f"{d['p05'] * scale:,.{nd}f} / {d['p50'] * scale:,.{nd}f} / {d['p95'] * scale:,.{nd}f}"


def _qf(d, nd=1, scale=1.0):
    s = _q(d, nd, scale)
    return s if d.get("feasible_share", 1.0) >= 0.999 or s == "n/a" else f"{s} ({100 * d['feasible_share']:.0f}% of draws reach it)"


def _out(s):
    d = s.data_dir("figures") / "c13b"
    d.mkdir(parents=True, exist_ok=True)
    return d


def fig_carbon(s, res, cp):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    key = f"{cp.map_capture_rate:.2f}"
    fig, axs = plt.subplots(1, 5, figsize=(17, 3.4), dpi=110, sharey=True)
    for ax, iso in zip(axs, ISO, strict=True):
        for t in TECHS:
            x = res[iso]["techs"][t]
            if not x.get("n_units"):
                continue
            g = np.array(x["carbon_curve"]["price_usd_t"])
            for v, ls in (("nofirm", "-"), ("firm", "--")):
                c = x["carbon_curve"]["by_capture_rate"][key][v]["capacity_share"]
                ax.plot(g, 100 * np.array(c["p50"]), ls, color=TCOL[t], label=f"{NAME[t]}" + (" + firming" if v == "firm" else ""))
                if v == "nofirm":
                    ax.fill_between(g, 100 * np.array(c["p05"]), 100 * np.array(c["p95"]), color=TCOL[t], alpha=0.2)
        ax.set_title(iso + (" (low competitive replacement)" if iso in HIGHLIGHT else ""), fontsize=8, fontweight="bold" if iso in HIGHLIGHT else "normal")
        ax.set_xlabel("carbon price (USD/tCO2)")
    axs[0].set_ylabel("fossil capacity replaceable (%)")
    axs[0].legend(fontsize=6)
    fig.suptitle(f"Break-even carbon price: share of the operating fossil capacity replaceable in energy within {cp.map_radius_km:g} km, capture rate {key}; median and P5-P95", fontsize=9)
    fig.tight_layout()
    fig.savefig(_out(s) / "carbon_price_curves.png")
    plt.close(fig)


def fig_cost(s, res, cp):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axs = plt.subplots(1, 5, figsize=(17, 3.4), dpi=110)
    for ax, iso in zip(axs, ISO, strict=True):
        for t in TECHS:
            x = res[iso]["techs"][t]
            if not x.get("n_units"):
                continue
            f = np.array(x["merit_curve"]["fraction"])
            for o, ls in (("ab", "-"), ("abc", ":")):
                c = x["merit_curve"][o]
                ax.plot(f * 100, np.array(c["p50"]), ls, color=TCOL[t], label=f"{NAME[t]}, order a+b" + ("+c" if o == "abc" else ""))
                if o == "ab":
                    ax.fill_between(f * 100, c["p05"], c["p95"], color=TCOL[t], alpha=0.2)
        ax.set_title(iso, fontsize=8, fontweight="bold" if iso in HIGHLIGHT else "normal")
        ax.set_xlabel("fossil generation replaced (%)")
    axs[0].set_ylabel("cumulative annual cost (USD bn/yr)")
    axs[0].legend(fontsize=6)
    fig.suptitle(f"Cost of the replacement (a + b + c annualised) by order of merit, capture rate {cp.map_capture_rate:.2f}, radius {cp.map_radius_km:g} km; median and P5-P95", fontsize=9)
    fig.tight_layout()
    fig.savefig(_out(s) / "replacement_cost_curves.png")
    plt.close(fig)


def fig_stack(s, res, cp, share="0.50"):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    key = f"{cp.map_capture_rate:.2f}"
    fig, axs = plt.subplots(1, 2, figsize=(11, 3.8), dpi=110, sharey=False)
    for ax, t in zip(axs, TECHS, strict=True):
        comp = {"a: cost difference": [], "b: firming": [], "c: early retirement (annualised)": []}
        for iso in ISO:
            x = res[iso]["techs"][t]
            r = x["replacement_cost"]["ab"][key][share] if x.get("n_units") else None
            for k, kk in zip(comp, ("sub_a", "sub_b", "sub_c_ann"), strict=True):
                comp[k].append(r[kk]["p50"] if r and np.isfinite(r[kk].get("p50", np.nan)) else 0.0)
        bottom = np.zeros(len(ISO))
        for (lab, v), col in zip(comp.items(), ("#4c72b0", "#dd8452", "#55a868"), strict=True):
            ax.bar(ISO, v, bottom=bottom, label=lab, color=col)
            bottom += np.array(v)
        for tick in ax.get_xticklabels():
            if tick.get_text() in HIGHLIGHT:
                tick.set_fontweight("bold")
        ax.set_title(NAME[t], fontsize=9)
        ax.set_ylabel("annual cost, median (USD bn/yr)")
    axs[0].legend(fontsize=6)
    fig.suptitle(f"Components of the annual cost of replacing {float(share) * 100:.0f}% of the fossil generation (capture rate {key}); IND, BRA, ZAF in bold", fontsize=9)
    fig.tight_layout()
    fig.savefig(_out(s) / "replacement_cost_components.png")
    plt.close(fig)


def fig_level_b(s, res, cp):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    for iso in ISO:
        for t in TECHS:
            x = res[iso]["techs"][t]
            if not x.get("n_units"):
                continue
            fig, axs = plt.subplots(1, 2, figsize=(9.6, 3.8), dpi=110)
            for ax, key, lab in ((axs[0], "generation_share", "fossil generation replaceable (%)"), (axs[1], "capacity_share", "fossil capacity replaceable (%)")):
                for cr in x["capture_rates"]:
                    k = f"{cr:.2f}"
                    for b, ls in (("gfc", "-"), ("srmc", ":")):
                        q = np.array([[x["level_b"][b][f"{r:g}"][k][key][p] for p in ("p05", "p50", "p95")] for r in x["radii_km"]]) * 100.0
                        if b == "gfc":
                            ax.fill_between(x["radii_km"], q[:, 0], q[:, 2], color=COLORS[k], alpha=0.2)
                        ax.plot(x["radii_km"], q[:, 1], ls, color=COLORS[k], marker="o" if b == "gfc" else None, ms=3, label=f"capture {k}, {'going-forward cost' if b == 'gfc' else 'SRMC (strict)'}")
                ax.set_xlabel("radius around the thermal unit (km)")
                ax.set_ylabel(lab)
                ax.set_ylim(0, 100)
            axs[0].legend(fontsize=5)
            fig.suptitle(f"{iso} {NAME[t]}: replaceable in energy against the going-forward cost (solid) and the SRMC (dotted); median and P5-P95", fontsize=8)
            fig.tight_layout()
            fig.savefig(_out(s) / f"curve_gfc_{iso}_{t}.png")
            plt.close(fig)
        fig, axs = plt.subplots(1, 2, figsize=(11, 4.6), dpi=110)
        sc = None
        for ax, t in zip(axs, TECHS, strict=True):
            x = res[iso]["techs"][t]
            if not x.get("n_units"):
                ax.set_axis_off()
                continue
            up = x["unit_probability"]
            ri, ci = up["radii_km"].index(cp.map_radius_km), up["capture_rates"].index(cp.map_capture_rate)
            pr = np.array(up["probability_gfc"])[:, ri, ci]
            cap = np.array(up["capacity_mw"])
            sc = ax.scatter(up["lon"], up["lat"], c=pr, s=6 + 50 * cap / cap.max(), cmap="viridis_r", vmin=0, vmax=1, edgecolors="none")
            ax.set_title(NAME[t], fontsize=9)
            ax.set_xlabel("longitude")
            ax.set_ylabel("latitude")
            ax.set_aspect("equal", adjustable="datalim")
        if sc is not None:
            fig.colorbar(sc, ax=axs, shrink=0.8, label=f"probability that the unit is replaceable in energy against the going-forward cost (radius {cp.map_radius_km:g} km, capture rate {cp.map_capture_rate:.2f})")
        fig.suptitle(f"{iso}: operating coal and gas units of at least {cp.min_unit_mw:g} MW; marker size = capacity", fontsize=9)
        fig.savefig(_out(s) / f"map_gfc_{iso}.png", bbox_inches="tight")
        plt.close(fig)


def main(argv=None) -> int:
    root = Path(__file__).resolve().parents[3]
    s = load_settings(root / "config" / "settings.yaml")
    qc = s.data_dir("outputs") / "qc"
    cp, rs = s.competitiveness, s.retirement
    rates = [f"{x:.2f}" for x in cp.capture_rates]
    mid = f"{cp.map_capture_rate:.2f}"
    res = {iso: json.loads((qc / f"retirement_{iso}.json").read_text(encoding="utf-8")) for iso in ISO}
    R100 = f"{cp.map_radius_km:g}"
    L = ["# Command 13b: going-forward cost, observed costs, break-even carbon price and cost of the replacement\n",
         f"D-50 (benchmark of level (b) = going-forward cost, SRMC the strict limit), D-51 (break-even carbon price), D-52 (cost of the replacement). Joint draws as in Command 13 (D-49); the first {cp.n_draws_units} draws; "
         f"new parameters from the stream `retirement_<distribution>`. All values P5 / P50 / P95. Cost radius {R100} km, capture rate {mid} unless stated. Costs in 2024 USD; GDP in current USD of the latest year of the WDI.\n",
         "## Level (b) against the going-forward cost and the strict SRMC\n",
         f"Share of the fossil **generation** replaceable in energy at {R100} km (greedy allocation of Command 13, solar and wind screened separately).\n",
         "| Country | Tech | Units | Median SRMC / going-forward cost USD/MWh | " + " | ".join(f"SRMC, capture {r} (%)" for r in rates) + " | " + " | ".join(f"Going-forward, capture {r} (%)" for r in rates) + " |",
         "|---|---|---|---|" + "---|" * (2 * len(rates))]
    for iso in ISO:
        for t in TECHS:
            x = res[iso]["techs"][t]
            if not x.get("n_units"):
                continue
            row = f"| {iso} | {t} | {x['n_units']} | {x['srmc_median_usd_mwh']['p50']:.0f} / {x['gfc_median_usd_mwh']['p50']:.0f} | "
            row += " | ".join(_q(x["level_b"]["srmc"][R100][r]["generation_share"], 0, 100) for r in rates) + " | " + " | ".join(_q(x["level_b"]["gfc"][R100][r]["generation_share"], 0, 100) for r in rates) + " |"
            L.append(row)
    L += [f"\n### Going-forward cost: share of the fossil generation replaceable by radius (median), capture rate {mid}\n", "| Country | Tech | " + " | ".join(f"{r:g} km" for r in cp.radii_km) + " |",
          "|---|---|" + "---|" * len(cp.radii_km)]
    for iso in ISO:
        for t in TECHS:
            x = res[iso]["techs"][t]
            if x.get("n_units"):
                L.append(f"| {iso} | {t} | " + " | ".join(f"{100 * x['level_b']['gfc'][f'{r:g}'][mid]['generation_share']['p50']:.0f}%" for r in cp.radii_km) + " |")
    L += ["\n## Observed variable costs (modelled x observed)\n", "| Country | Status | Detail | Matched units | Median relative bias of the model | IQR | Median absolute error | Observed inside the P5-P95 of the model |", "|---|---|---|---|---|---|---|---|"]
    for iso in ("BRA", "IND"):
        x = res[iso]["techs"]["solar_pv"]
        o = x["observed"]
        v = x.get("observed_vs_modeled")
        if o["status"] == "matched" and v:
            L.append(f"| {iso} | {o['status']} | {o['source']}; match rate {100 * o['match_rate_units']:.0f}% of the units, {100 * o['capacity_matched_share']:.0f}% of the capacity | {v['n_matched']} | {100 * v['median_relative_bias']:+.0f}% | {100 * v['p25']:+.0f}% to {100 * v['p75']:+.0f}% | {100 * v['median_abs_relative_error']:.0f}% | {100 * v['share_observed_inside_p5_p95_of_model']:.0f}% |")
        elif o["status"] == "validation only":
            b = x["validation_upper_bound"]
            L.append(f"| {iso} | {o['status']} | {o['kind']}; {o['units_matched']} of {o['units_total']} units | {b['n_matched_units']} | SRMC / bound: median {b['median_ratio_srmc_to_bound']:.2f} | {b['p25']:.2f} to {b['p75']:.2f} | n/a | share of units below the bound {100 * b['share_units_srmc_below_bound']:.0f}% |")
        else:
            L.append(f"| {iso} | {o['status']} | {o.get('detail', '')} | 0 | n/a | n/a | n/a | n/a |")
    L += bra_variant_lines(res, R100, mid)
    L += ["\n## Break-even carbon price (D-51)\n",
          f"Share of the operating fossil capacity replaceable in energy (full coverage of the generation within {R100} km) when the carbon price is at least the value shown (capture rate {mid}); the second figure adds the firming adder (D-52b). "
          f"A unit is counted when `max(0, (LCOE / capture - going-forward cost) / emission factor)` is at most the price.\n",
          "| Country | Tech | Units served within the radius (% of the generation) | " + " | ".join(f"{p:g} USD/t" for p in (0, 25, 50, 100, 200)) + " |", "|---|---|---|" + "---|" * 5]
    idx = [int(round(p / rs.carbon_price_step_usd_t)) for p in (0, 25, 50, 100, 200)]
    for iso in ISO:
        for t in TECHS:
            x = res[iso]["techs"][t]
            if not x.get("n_units"):
                continue
            cc = x["carbon_curve"]["by_capture_rate"][mid]
            cells = []
            for i in idx:
                a, b = cc["nofirm"]["capacity_share"], cc["firm"]["capacity_share"]
                cells.append(f"{100 * a['p05'][i]:.0f} / {100 * a['p50'][i]:.0f} / {100 * a['p95'][i]:.0f}; with firming {100 * b['p50'][i]:.0f}")
            L.append(f"| {iso} | {t} | {_q(x['served'][mid]['generation_share'], 0, 100)} | " + " | ".join(cells) + " |")
    L += ["\n## Cost of the replacement (D-52)\n",
          "Units are ordered by the cost per MWh replaced (a + b, then a + b + c); only units whose generation is covered within the radius can be replaced, so a share that the stock cannot reach is reported with the share of the draws that reach it. "
          "a = difference between LCOE / capture and the going-forward cost; b = firming adder; c = compensation of the early retirement (undepreciated replacement CAPEX), annualised at the WACC of the draw over the renewable life. "
          "Present value = (a + b) annuity over the renewable life at the WACC + c. Investment = renewable CAPEX + connection of the energy allocated.\n"]
    shares = rs.replacement_shares
    for o, lab in (("ab", "order of merit by a + b"), ("abc", "order of merit by a + b + c")):
        L += [f"\n### {lab}, capture rate {mid}\n",
              "| Country | Tech | Share replaced | Annual cost without firming (USD bn/yr) | Annual cost with firming (USD bn/yr) | of which a / b / c (median, USD bn/yr) | Present value with firming (USD bn) | Investment (USD bn) | USD per tCO2 avoided (with firming) | % of GDP (with firming) |",
              "|---|---|---|---|---|---|---|---|---|---|"]
        for iso in ISO:
            for t in TECHS:
                x = res[iso]["techs"][t]
                if not x.get("n_units"):
                    continue
                for sh in shares:
                    r = x["replacement_cost"][o][mid][f"{sh:.2f}"]
                    comp = " / ".join(f"{r[k]['p50']:.2f}" if np.isfinite(r[k].get("p50", np.nan)) else "n/a" for k in ("sub_a", "sub_b", "sub_c_ann"))
                    L.append(f"| {iso} | {t} | {100 * sh:.0f}% | {_qf(r['sub_nofirm'], 2)} | {_qf(r['sub_total'], 2)} | {comp} | {_q(r['pv'], 1)} | {_q(r['invest'], 1)} | {_q(r['usd_per_t'], 0)} | {_q(r['pct_gdp'], 2)} |")
    L += ["\n### Capture-rate sensitivity of the annual cost with firming at 50% of the fossil generation (order a + b)\n", "| Country | Tech | " + " | ".join(f"capture {r}" for r in rates) + " |", "|---|---|" + "---|" * len(rates)]
    for iso in ISO:
        for t in TECHS:
            x = res[iso]["techs"][t]
            if x.get("n_units"):
                L.append(f"| {iso} | {t} | " + " | ".join(_qf(x["replacement_cost"]["ab"][r]["0.50"]["sub_total"], 2) for r in rates) + " |")
    L += ["\n## Checks\n", "| Country | Tech | Largest difference between the cost per tCO2 of the cost difference (a) and the carbon price of the unit (USD/tCO2) |", "|---|---|---|"]
    for iso in ISO:
        for t in TECHS:
            x = res[iso]["techs"][t]
            if x.get("n_units"):
                L.append(f"| {iso} | {t} | {x['consistency_max_abs_diff_usd_t']:.2e} |")
    L += ["\nFigures: `figures/c13b/carbon_price_curves.png`, `replacement_cost_curves.png`, `replacement_cost_components.png` (stacked components; IND, BRA, ZAF highlighted), `curve_gfc_<ISO>_<tech>.png`, `map_gfc_<ISO>.png`. "
          "Statistics in `outputs/qc/retirement_<ISO>.json`; streams in `outputs/qc/retirement_rng_manifest.json`.\n"]
    (root / "docs" / "RESULTS_C13b.md").write_text("\n".join(L), encoding="utf-8")
    fig_carbon(s, res, cp)
    fig_cost(s, res, cp)
    fig_stack(s, res, cp)
    fig_level_b(s, res, cp)
    print("RESULTS_C13b.md and the figures written", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
