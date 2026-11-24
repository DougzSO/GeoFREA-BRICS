"""Command 12: writes ``docs/RESULTS_C12.md`` from ``outputs/qc/lcoe_<ISO>.json`` (``python -m gfb.economics.report12``)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from gfb.core.config import load_settings
from gfb.economics.propose import ISO, TECHS

HEAD = """# Command 12: spatial LCOE with parametric uncertainty

Units and conventions: LCOE in USD/MWh (2024 USD); WACC real, after tax, in USD (D-44); solar CAPEX per kW of DC (D-07, OQ-17); costs of `config/economics.yaml`
(generated from `config/economics_proposed.yaml`). LCOE of a pixel = ((CAPEX + spur x distance to the grid + POI) x CRF + fixed O&M) / (CF x 8.76). Weights: available area of
Command 11 at the central parameters (D-16). Monte Carlo (D-46): {n} independent draws per country x technology of CAPEX, fixed O&M, WACC, economic life, spur-line cost and POI cost,
triangular between low and high with the mode at the central value (main) and uniform (alternative), D-17 streams `lcoe_<distribution>`; the draws sort the cells of the joint
CF x distance table by LCOE. The capacity of the supply curve is the available area times the central power density; the uncertainty of the potential is Command 11.
Competitiveness against the fossil benchmarks (D-45) is Command 13.

"""


def main(argv=None) -> int:
    root = Path(__file__).resolve().parents[3]
    s = load_settings(root / "config" / "settings.yaml")
    qc = s.data_dir("outputs") / "qc"
    L = [HEAD.format(n=s.economics.n_draws)]
    L.append("## Median LCOE of the available area, USD/MWh (P5 / P50 / P95 across draws)\n")
    L.append("| Country | Tech | Central parameters | Without connection | Main (triangular) | Alternative (uniform) | LCOE at 25% / 50% / 75% of the capacity (P50) | Capacity GW (central power density) |")
    L.append("|---|---|---|---|---|---|---|---|")
    val = []
    for iso in ISO:
        r = json.loads((qc / f"lcoe_{iso}.json").read_text(encoding="utf-8"))
        for t in TECHS:
            x = r["techs"][t]
            m, a = x["main"]["lcoe_median_usd_mwh"], x["alternative"]["lcoe_median_usd_mwh"]
            sh = x["lcoe_at_share_usd_mwh"]
            L.append(f"| {iso} | {t} | {x['lcoe_central_median_usd_mwh']:.1f} | {x['lcoe_central_median_without_connection_usd_mwh']:.1f} | {m['p05']:.1f} / {m['p50']:.1f} / {m['p95']:.1f} | "
                     f"{a['p05']:.1f} / {a['p50']:.1f} / {a['p95']:.1f} | {sh['25']['p50']:.0f} / {sh['50']['p50']:.0f} / {sh['75']['p50']:.0f} | {x['capacity_gw_central_rho']:,.0f} |")
            if "validation_bins_vs_pixels" in x:
                val.append((iso, t, x["validation_bins_vs_pixels"]))
    L.append("\n## Validation: Monte Carlo by bins versus by pixels (completion criterion: difference of the median below 1%)\n")
    L.append("| Country | Tech | Draws | Maximum relative difference of the median | Mean | Tolerance |\n|---|---|---|---|---|---|")
    for iso, t, v in val:
        L.append(f"| {iso} | {t} | {v['n_draws']} | {100 * v['max_rel_diff']:.3f}% | {100 * v['mean_rel_diff']:.3f}% | {100 * v['tolerance']:.0f}% |")
    L.append("\nBins: CF 0.005, distance to the grid 2 km (bin centre). Pixels: every pixel of the available area of ZAF (0.01 degree), same draws.\n")
    L.append("Outputs: maps of the central LCOE (`outputs/lcoe/lcoe_central_<ISO>_<tech>.tif`, `figures/c12/map_*.png`), supply curves with P5-P95 bands (`figures/c12/supply_*.png`), "
             "statistics in `outputs/qc/lcoe_<ISO>.json`, streams in `outputs/qc/lcoe_rng_manifest.json`.\n")
    (root / "docs" / "RESULTS_C12.md").write_text("\n".join(L), encoding="utf-8")
    print("RESULTS_C12.md written", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
