"""Read-only summary of the existing 1%-GDP/year reference-budget results.

Run after Command 13c has generated investment_<ISO>.json for all five countries:
    python tools/summarize_reference_budget_residual.py

The residual is calculated from the existing `invested_bn` quantiles. No new model run or displacement-target simulation is performed.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path


from gfb.core.config import load_settings
from gfb.economics.budget_grid import grid_index_for_pct
from gfb.economics.propose import ISO


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    settings = load_settings(root / "config" / "settings.yaml")
    qc = settings.data_dir("outputs") / "qc"
    horizon = settings.investment.horizon_years
    target_pct = 1.0  # D-55 common reference: 1% of GDP per year
    rows: list[dict[str, object]] = []
    for iso in ISO:
        path = qc / f"investment_{iso}.json"
        if not path.is_file():
            print(f"{iso}: missing {path.name}; skipped")
            continue
        doc = json.loads(path.read_text(encoding="utf-8"))
        grid = doc["budgets"]["grid_pct_gdp"]
        j = grid_index_for_pct(
            grid, target_pct,
            source=f"{path}: budgets.grid_pct_gdp",
        )
        annual_budget_bn = float(doc["budgets"]["grid_usd_bn_yr"][j])
        cumulative_budget_bn = annual_budget_bn * horizon
        b = doc["by_budget"]["grid"]
        invested = b["invested_bn"]
        displaced = b["disp_share"]
        # For residual = constant - invested, percentile order is reversed.
        residual_cum = {
            "p05": cumulative_budget_bn - float(invested["p95"][j]),
            "p50": cumulative_budget_bn - float(invested["p50"][j]),
            "p95": cumulative_budget_bn - float(invested["p05"][j]),
        }
        sat_share = float(b["saturated_share"][j])
        rows.append({
            "country": iso,
            "reference_budget_pct_gdp_per_year": float(grid[j]),
            "annual_budget_usd_bn": annual_budget_bn,
            "horizon_years": horizon,
            "actual_invested_cumulative_usd_bn_p05": float(invested["p05"][j]),
            "actual_invested_cumulative_usd_bn_p50": float(invested["p50"][j]),
            "actual_invested_cumulative_usd_bn_p95": float(invested["p95"][j]),
            "residual_cumulative_usd_bn_p05": residual_cum["p05"],
            "residual_cumulative_usd_bn_p50": residual_cum["p50"],
            "residual_cumulative_usd_bn_p95": residual_cum["p95"],
            "residual_annualized_usd_bn_p05": residual_cum["p05"] / horizon,
            "residual_annualized_usd_bn_p50": residual_cum["p50"] / horizon,
            "residual_annualized_usd_bn_p95": residual_cum["p95"] / horizon,
            "disp_share_p05": float(displaced["p05"][j]),
            "disp_share_p50": float(displaced["p50"][j]),
            "disp_share_p95": float(displaced["p95"][j]),
            "saturated_share": sat_share,
        })
    out = qc / "reference_budget_residual_1pct_gdp.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    fields = list(rows[0]) if rows else ["country"]
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    print(f"Wrote {out}")
    for r in rows:
        print(f"{r['country']}: displacement P50={100*r['disp_share_p50']:.2f}%; residual annualized P50="
              f"USD {r['residual_annualized_usd_bn_p50']:.2f} bn/year; saturated_share={100*r['saturated_share']:.1f}%")
    print("Interpret residual together with disp_share. `saturated_share` is an endpoint flag and does not alone identify why the purchase pass stopped.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
