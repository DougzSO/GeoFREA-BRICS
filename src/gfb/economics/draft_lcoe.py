"""Command 12a, item 4: DRAFT order-of-magnitude LCOE per country x technology (nothing here is active).

``python -m gfb.economics.draft_lcoe``

For the pixels above the central minimum CF of D-41 (the available area at the central parameters of D-39, D-28, D-33 and protection scenario central), the
distribution of the annual CF is taken from the aggregate tables of Command 11 (area-weighted). The LCOE of a pixel is
``(CAPEX x CRF + fixed O&M) / (CF x 8.76)`` in USD/MWh, with CRF = r (1+r)^n / ((1+r)^n - 1) at the real WACC and the economic life of
``config/economics_proposed.yaml``. Reported: LCOE at the 25th, 50th and 75th percentile of the area (CF percentiles 75, 50, 25) with central economics, and the
low-cost (low CAPEX, low WACC, low O&M) and high-cost corners at the median CF; next to the IRENA 2024 range. The corners are not a probability statement.
Output: ``outputs/qc/economics_draft.json`` and the section ``DRAFT LCOE`` of ``docs/ECONOMIC_SOURCES.md``.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Dict, List

import numpy as np
import yaml

from gfb.core.config import load_parameters, load_settings
from gfb.economics.propose import ISO, TECHS
from gfb.potential import mc as MC
from gfb.potential import tables as T

MARK_BEGIN, MARK_END = "<!-- DRAFT BEGIN -->", "<!-- DRAFT END -->"


def crf(rate: float, years: float) -> float:
    return rate * (1.0 + rate) ** years / ((1.0 + rate) ** years - 1.0)


def lcoe_usd_mwh(capex_kw: float, fom_kw_yr: float, rate: float, years: float, cf: float) -> float:
    return (capex_kw * crf(rate, years) + fom_kw_yr) / (cf * 8.76)


def cf_quantiles(tab, cum, ranges, qs: List[float]) -> Dict[str, float]:
    """CF below which the share ``q`` of the available area (central parameters, CF at or above the central minimum CF) lies."""
    step = float(tab["cf_bin_step"])
    nb = tab["area"].shape[-1]
    th0 = ranges["theta"][1]
    grid = np.arange(0, nb) * step
    n = len(grid)
    def one(v):
        return np.full(n, v)
    u = np.tile(np.array([[ranges[f"u{c}"][1] for c in MC.CODES]]), (n, 1))
    ev = T.evaluate(tab, cum, u, np.ones(n, dtype=int), one(ranges["water"][1]), one(ranges["slope"][1]), grid)
    area_above = ev["area"]
    a0 = float(np.interp(th0, grid, area_above))
    out = {}
    for q in qs:
        target = a0 * (1.0 - q)            # area at or above the CF that leaves a share q below it
        # area_above is non-increasing in the CF: find the CF where it equals the target (reverse arrays for interp)
        out[f"{q:g}"] = float(np.interp(target, area_above[::-1], grid[::-1]))
    out["area_km2"] = a0
    return out


def main(argv=None) -> int:
    root = Path(__file__).resolve().parents[3]
    s = load_settings(root / "config" / "settings.yaml")
    params, _ = load_parameters(root / "config" / "parameters.yaml")
    prop = yaml.safe_load((root / "config" / "economics_proposed.yaml").read_text(encoding="utf-8"))["proposed"]
    src = yaml.safe_load((root / "config" / "economics_sources.yaml").read_text(encoding="utf-8"))
    res: Dict[str, object] = {"economic_life_years": {t: prop["economics.economic_life_years"][t]["central"] for t in TECHS}, "countries": {}}
    rows: List[str] = []
    for iso in ISO:
        res["countries"][iso] = {}
        for t in TECHS:
            tab = T.load_tables(T.table_path(s, iso, t))
            cum = T.cumulative(tab)
            ranges = MC.param_ranges(params, t)
            q = cf_quantiles(tab, cum, ranges, [0.25, 0.5, 0.75])
            k = f"{iso}.{t}"
            years = float(prop["economics.economic_life_years"][t]["central"])
            cx, om, w = prop["economics.capex_usd_per_kw"][k], prop["economics.fixed_om_usd_per_kw_year"][k], prop["economics.wacc_real"][k]
            central = {p: lcoe_usd_mwh(cx["central"], om["central"], w["central"], years, q[p]) for p in ("0.25", "0.5", "0.75")}
            # LCOE falls with the CF: the 25th percentile of the CF gives the highest LCOE
            low_c = lcoe_usd_mwh(cx["low"], om["low"], w["low"], years, q["0.5"])
            high_c = lcoe_usd_mwh(cx["high"], om["high"], w["high"], years, q["0.5"])
            ir = [v * 1000.0 for v in src["irena_lcoe_2024_usd_kwh"][t][iso]]
            res["countries"][iso][t] = {"available_area_km2": q["area_km2"], "cf_p25": q["0.25"], "cf_p50": q["0.5"], "cf_p75": q["0.75"],
                                        "lcoe_usd_mwh_central_economics": {"at_cf_p75": central["0.75"], "at_cf_p50": central["0.5"], "at_cf_p25": central["0.25"]},
                                        "lcoe_usd_mwh_corners_at_cf_p50": {"low_cost": low_c, "high_cost": high_c}, "irena_2024_usd_mwh_p05_avg_p95": ir}
            rows.append(f"| {iso} | {t} | {q['area_km2']:,.0f} | {q['0.25']:.3f} / {q['0.5']:.3f} / {q['0.75']:.3f} | {central['0.5']:.0f} ({central['0.75']:.0f}-{central['0.25']:.0f}) | "
                        f"{low_c:.0f}-{high_c:.0f} | {ir[0]:.0f} / {ir[1]:.0f} / {ir[2]:.0f} |")
            print(rows[-1], flush=True)
    (s.data_dir("outputs") / "qc" / "economics_draft.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    block = ("\n## DRAFT LCOE (order of magnitude only; nothing is active)\n\n"
             "Pixels above the central minimum CF of D-41, central parameters of Command 11 (available area as in the table). LCOE = (CAPEX x CRF + fixed O&M) / (CF x 8.76), real WACC, "
             "the central economic life of each technology. Central economics of `config/economics_proposed.yaml`; the range in parentheses is the LCOE at the CF of the 75th and 25th percentile of the area; "
             "the corners combine low (or high) CAPEX, WACC and O&M at the median CF and are not a probability statement. IRENA 2024: 5th percentile / weighted average / 95th percentile "
             "of the projects commissioned in 2024 (country row, or region Eurasia for RUS and Africa for ZAF).\n\n"
             "| Country | Tech | Available area (km2) | CF P25 / P50 / P75 | LCOE USD/MWh at median CF (range) | Corners USD/MWh | IRENA 2024 USD/MWh |\n|---|---|---|---|---|---|---|\n"
             + "\n".join(rows) + "\n")
    md = root / "docs" / "ECONOMIC_SOURCES.md"
    text = md.read_text(encoding="utf-8")
    a, b = text.index(MARK_BEGIN), text.index(MARK_END)
    md.write_text(text[: a + len(MARK_BEGIN)] + block + text[b:], encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
