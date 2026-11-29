"""Read-only diagnostic for partial WorldCover coverage within GeoFREA-BRICS cells.

Run from the repository root with the project virtual environment active:
    python tools/diagnose_landcover_valid_share.py

Writes outputs/qc/landcover_valid_share_diagnostic.csv. It does not modify rasters or model outputs.
"""
from __future__ import annotations

import csv
from pathlib import Path

import numpy as np
import rasterio

from gfb.core.config import load_settings
from gfb.criteria import run as criteria_run
from gfb.harmonize import landcover as LC


def read(path: Path) -> np.ndarray:
    with rasterio.open(path) as ds:
        return ds.read(1)


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    settings = load_settings(root / "config" / "settings.yaml")
    rows: list[dict[str, object]] = []
    for country in settings.countries:
        iso = country.iso3
        base = settings.data_dir("interim") / iso
        required = [base / "land_cover_valid_share.tif", base / "area_km2.tif", base / "country_mask.tif"]
        if not all(p.is_file() for p in required):
            print(f"{iso}: missing one or more required harmonization rasters; skipped")
            continue
        valid_share, area, inside = (read(p).astype(np.float64) for p in required)
        for tech in criteria_run.TECHS:
            d = base / "criteria" / tech
            domain_p, favail_p = d / "domain.tif", d / "f_avail.tif"
            if not domain_p.is_file() or not favail_p.is_file():
                print(f"{iso} {tech}: criteria domain/f_avail missing; whole-country diagnostic only")
                m = inside & np.isfinite(valid_share)
                favail = np.ones_like(valid_share)
            else:
                domain = read(domain_p).astype(bool)
                favail = read(favail_p).astype(np.float64)
                m = domain & np.isfinite(valid_share) & np.isfinite(favail)
            a = area[m]
            v = np.clip(valid_share[m], 0.0, 1.0)
            f = np.clip(favail[m], 0.0, 1.0)
            current_km2 = float(np.sum(a * f, dtype=np.float64))
            valid_adjusted_km2 = float(np.sum(a * f * v, dtype=np.float64))
            total_area = float(np.sum(a, dtype=np.float64))
            rows.append({
                "country": iso,
                "technology": tech,
                "population": "eligible_domain" if domain_p.is_file() else "country_mask",
                "n_cells": int(m.sum()),
                "area_km2": total_area,
                "share_cells_valid_lt_1pct": float(np.mean(v < 0.99)) if v.size else float("nan"),
                "share_cells_valid_lt_50pct": float(np.mean(v < 0.50)) if v.size else float("nan"),
                "area_weighted_mean_valid_share": float(np.average(v, weights=a)) if v.size and a.sum() > 0 else float("nan"),
                "current_available_area_km2": current_km2,
                "valid_share_adjusted_available_area_km2_diagnostic_only": valid_adjusted_km2,
                "difference_km2_diagnostic_only": current_km2 - valid_adjusted_km2,
                "difference_pct_of_current_diagnostic_only": (current_km2 - valid_adjusted_km2) / current_km2 if current_km2 > 0 else float("nan"),
            })
    out = settings.data_dir("outputs") / "qc" / "landcover_valid_share_diagnostic.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]) if rows else ["country", "technology"])
        w.writeheader()
        w.writerows(rows)
    print(f"Wrote {out}")
    for r in rows:
        print(f"{r['country']} {r['technology']}: area-weighted valid share={r['area_weighted_mean_valid_share']:.6f}; "
              f"current area={r['current_available_area_km2']:,.1f} km2; adjusted diagnostic={r['valid_share_adjusted_available_area_km2_diagnostic_only']:,.1f} km2; "
              f"difference={100*r['difference_pct_of_current_diagnostic_only']:.3f}%")
    print("IMPORTANT: adjusted areas are diagnostics only; do not change model calculations until tile-edge/country-boundary causes are interpreted.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
