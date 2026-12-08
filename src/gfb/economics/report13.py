"""Command 13: ``docs/RESULTS_C13.md``, the replaceability curves and the maps of the thermal units (``python -m gfb.economics.report13``)."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

from gfb.core.config import load_settings
from gfb.economics import composite as CP
from gfb.economics.propose import ISO, TECHS

COLORS = {"1.00": "#08519c", "0.85": "#d94801", "0.70": "#238b45"}
NAME = {"solar_pv": "solar PV", "wind_onshore": "onshore wind"}


def _fmt(d, nd=0):
    return f"{d['p05']:,.{nd}f} / {d['p50']:,.{nd}f} / {d['p95']:,.{nd}f}"


def _pct(d):
    return f"{100 * d['p05']:.0f} / {100 * d['p50']:.0f} / {100 * d['p95']:.0f}"


def level_a_table(res: dict, key: str, rates: list, mid: str) -> list:
    """Table of level (a) from ``res[iso]['techs'][tech][key]`` (``level_a``, or the sensitivity ``level_a_with_carbon`` of D-58)."""
    L = ["| Country | Tech | Technical capacity GW | " + " | ".join(f"Capacity GW at {r}" for r in rates) + " | Share of the technical capacity at 0.85 (%) | Energy TWh/yr at 0.85 | Unsupported area share (mean) |",
         "|---|---|---|" + "---|" * len(rates) + "---|---|---|"]
    for iso in ISO:
        for t in TECHS:
            a = res[iso]["techs"][t][key]
            br = a["by_capture_rate"]
            L.append(f"| {iso} | {t} | {_fmt(a['technical_capacity_gw'])} | " + " | ".join(_fmt(br[r]["capacity_gw"]) for r in rates) +
                     f" | {_pct(br[mid]['capacity_share_of_technical'])} | {_fmt(br[mid]['energy_twh_yr'])} | {100 * a['unsupported_area_share_mean']:.2f}% |")
    return L


def curve_figure(settings, iso: str, tech: str, b: dict) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    radii = b["radii_km"]
    fig, axs = plt.subplots(1, 2, figsize=(9.6, 3.8), dpi=110)
    for ax, key, lab in ((axs[0], "generation_share", "fossil generation replaceable in energy (%)"), (axs[1], "capacity_share", "fossil capacity replaceable in energy (%)")):
        for cr in b["capture_rates"]:
            k = f"{cr:.2f}"
            q = np.array([[b["by_radius"][f"{r:g}"][k][key][p] for p in ("p05", "p50", "p95")] for r in radii]) * 100.0
            ax.fill_between(radii, q[:, 0], q[:, 2], color=COLORS[k], alpha=0.25)
            ax.plot(radii, q[:, 1], color=COLORS[k], marker="o", ms=3, label=f"capture rate {k}")
        ax.set_xlabel("radius around the thermal unit (km, geodesic)")
        ax.set_ylabel(lab)
        ax.set_ylim(0, 100)
    axs[0].legend(fontsize=7)
    fig.suptitle(f"{iso} {NAME[tech]}: share of the operating fleet (>= unit threshold) replaceable in energy, median and P5-P95", fontsize=8)
    fig.tight_layout()
    d = settings.data_dir("figures") / "c13"
    d.mkdir(parents=True, exist_ok=True)
    fig.savefig(d / f"curve_{iso}_{tech}.png")
    plt.close(fig)


def map_figure(settings, iso: str, res: dict) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    cp = settings.competitiveness
    fig, axs = plt.subplots(1, 2, figsize=(11, 4.6), dpi=110)
    sc = None
    for ax, t in zip(axs, TECHS, strict=True):
        b = res["techs"][t].get("level_b", {})
        if not b.get("n_units"):
            ax.set_axis_off()
            continue
        up = b["unit_probability"]
        ri, ci = up["radii_km"].index(cp.map_radius_km), up["capture_rates"].index(cp.map_capture_rate)
        pr = np.array(up["probability"])[:, ri, ci]
        cap = np.array(up["capacity_mw"])
        lon = np.array(up["lon"])
        sc = ax.scatter(lon, np.array(up["lat"]), c=pr, s=6 + 50 * cap / cap.max(), cmap="viridis_r", vmin=0, vmax=1, edgecolors="none")
        ax.set_title(f"{NAME[t]}", fontsize=9)
        ax.set_xlabel("longitude")
        ax.set_ylabel("latitude")
        ax.set_aspect("equal", adjustable="datalim")
    if sc is not None:
        fig.colorbar(sc, ax=axs, shrink=0.8, label=f"probability that the unit is replaceable in energy (radius {cp.map_radius_km:g} km, capture rate {cp.map_capture_rate:.2f})")
    fig.suptitle(f"{iso}: operating coal and gas units of at least {cp.min_unit_mw:g} MW (GEM); marker size = capacity", fontsize=9)
    d = settings.data_dir("figures") / "c13"
    d.mkdir(parents=True, exist_ok=True)
    fig.savefig(d / f"map_{iso}.png", bbox_inches="tight")
    plt.close(fig)


def main(argv=None) -> int:
    root = Path(__file__).resolve().parents[3]
    s = load_settings(root / "config" / "settings.yaml")
    qc = s.data_dir("outputs") / "qc"
    cp = s.competitiveness
    rates = [f"{x:.2f}" for x in cp.capture_rates]
    L = ["# Command 13: competitiveness and thermal screening\n",
         "Joint uncertainty (D-49): the draws of Command 11, Command 12 and of the benchmarks, paired by index (20,000 draws for level (a); the first "
         f"{cp.n_draws_units} for level (b)). Capture rates {', '.join(rates)} (D-45). Benchmarks of `config/economics.yaml` (D-47). Level (a) is **not restrictive** (D-48); level (b), against the "
         "existing fleet, is the restrictive level and the headline. All values are P5 / P50 / P95.\n",
         "## Level (a): renewable capacity and energy competitive with new-build fossil\n",
         "LCOE / capture rate at or below the LCOE of the cheapest new-build fossil technology of the country (coal or gas, central range of `docs/ECONOMIC_SOURCES.md`).\n",
         "Base (D-58): the fossil LCOE leave out the carbon column of the IEA and NEA 2020 rows. The base is not free of carbon everywhere: the WEO 2025 values of China include a carbon cost, "
         "and Russia and South Africa inherit it through the regional proxy.\n"]
    val = []
    res = {}
    composites = CP.load(qc, ISO)
    for iso in ISO:
        res[iso] = composites[iso]
        for t in TECHS:
            x = res[iso]["techs"][t]
            if "validation_d49" in x:
                val.append((iso, t, x["validation_d49"]))
    mid = f"{cp.map_capture_rate:.2f}"
    L += level_a_table(res, "level_a", rates, mid)
    L += ["\n### Level (a) with the carbon cost of IEA and NEA 2020 (sensitivity, D-58)\n",
          "The same draws with the carbon column of the IEA and NEA 2020 rows restored (the USD 30/tCO2 implicit in that source, not a uniform carbon price); the gas of India (WEO 2025 only) "
          "is the same in both. The technical capacity does not depend on the benchmark.\n"]
    L += level_a_table(res, "level_a_with_carbon", rates, mid)
    L += ["\n## Level (b): operating thermal units replaceable in energy (restrictive level)\n",
          f"Units: operating GEM coal and gas units of at least {cp.min_unit_mw:g} MW. Annual generation = capacity x the Ember capacity factor of the fossil fleet; the unit is replaceable in energy when the renewable energy of the cells within the radius with LCOE / capture rate at or below its SRMC covers its generation (greedy by decreasing SRMC, no double counting; solar and wind screened separately). Radii: AUTHOR_ASSUMPTION (D-48). "
          "Share of the fossil **generation** (capacity in the figures and in the JSON) replaceable in energy at the radius of 100 km:\n",
          "| Country | Tech | Units screened | Fleet GW | Median SRMC USD/MWh | " + " | ".join(f"Generation share % at {r}" for r in rates) + " |", "|---|---|---|---|---|" + "---|" * len(rates)]
    for iso in ISO:
        for t in TECHS:
            b = res[iso]["techs"][t]["level_b"]
            if not b.get("n_units"):
                continue
            L.append(f"| {iso} | {t} | {b['n_units']} (+{b['n_units_zero_generation']} without generation) | {b['capacity_gw']:,.1f} | {b['srmc_median_usd_mwh']['p50']:.0f} | " +
                     " | ".join(_pct(b["by_radius"]["100"][r]["generation_share"]) for r in rates) + " |")
    L += ["\n### Share of the fossil generation replaceable in energy by radius (median), capture rate 0.85\n",
          "| Country | Tech | " + " | ".join(f"{r:g} km" for r in cp.radii_km) + " |", "|---|---|" + "---|" * len(cp.radii_km)]
    for iso in ISO:
        for t in TECHS:
            b = res[iso]["techs"][t]["level_b"]
            if not b.get("n_units"):
                continue
            L.append(f"| {iso} | {t} | " + " | ".join(f"{100 * b['by_radius'][f'{r:g}'][f'{cp.map_capture_rate:.2f}']['generation_share']['p50']:.0f}%" for r in cp.radii_km) + " |")
    L += ["\n## Validation D-49: pairing approximation versus full recomputation (ZAF, pixel by pixel)\n",
          "| Country | Tech | Draws | Capture rate | Median capacity, full GW | Median capacity, pairing GW | Criterion value | Tolerance |", "|---|---|---|---|---|---|---|---|"]
    for iso, t, v in val:
        for r in rates:
            c = v[f"capture_{r}"]
            L.append(f"| {iso} | {t} | {v['n_draws']} | {r} | {c['median_full_gw']:,.0f} | {c['median_pairing_gw']:,.0f} | {100 * c['criterion_value']:.2f}% | {100 * v['tolerance']:.0f}% |")
    L.append("\nCriterion: " + (val[0][2]["criterion"] if val else "") + ".\n")
    L.append("Figures: `figures/c13/curve_<ISO>_<tech>.png` (replaceable share x radius, per capture rate, P5-P95) and `figures/c13/map_<ISO>.png` (units coloured by the probability of replacement at 100 km, capture rate 0.85). "
             "Statistics in `outputs/qc/competitiveness_s5_composite/competitiveness_<ISO>.json` (composite of level (a) and level (b); sources and hashes in `composite_manifest.json`); streams in the RNG manifests listed there.\n")
    (root / "docs" / "RESULTS_C13.md").write_text("\n".join(L), encoding="utf-8")
    for iso in ISO:
        for t in TECHS:
            b = res[iso]["techs"][t]["level_b"]
            if b.get("n_units"):
                curve_figure(s, iso, t, b)
        map_figure(s, iso, res[iso])
    print("RESULTS_C13.md and the figures written", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
