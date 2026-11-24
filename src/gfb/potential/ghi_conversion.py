"""OQ-26: convert the GHI threshold of RYBERG et al. (2018) into a capacity factor with the PVOUT/GHI ratio of the Global Solar Atlas.

``python -m gfb.potential.ghi_conversion [--countries ZAF,BRA]``

Reads ``raw_new/gsa_country/<ISO>/{GHI,PVOUT}.tif`` (``gfb.acquisition.gsa``), reduces them to the 0.01 degree grid (area-weighted mean, D-26),
checks that the PVOUT of the package equals the PVOUT already used (``interim/<ISO>/pvout_kwh_kwp_day.tif``), writes ``interim/<ISO>/ghi_kwh_m2_day.tif`` and
the area-weighted ratio statistics over the solar domain. CF_min = GHI_min x ratio / 24 for the median of the country medians (low-high over the countries).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import rasterio
import yaml

from gfb.core import geodesy
from gfb.core.config import load_settings
from gfb.criteria.run import Ctx
from gfb.harmonize import grid as G
from gfb.harmonize import masks as M


def main(argv=None) -> int:
    root = Path(__file__).resolve().parents[3]
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(root / "config" / "settings.yaml"))
    ap.add_argument("--countries", default="")
    a = ap.parse_args(argv)
    s = load_settings(Path(a.config))
    src = yaml.safe_load((root / "config" / "solar_threshold_source.yaml").read_text(encoding="utf-8"))["ryberg_2018"]
    ghi_min = float(src["ghi_min_kwh_m2_day"])
    res = {"ghi_min_kwh_m2_day": ghi_min, "countries": {}}
    for iso in [x for x in a.countries.split(",") if x] or [c.iso3 for c in s.countries]:
        ctx = Ctx(s, iso)
        d = s.data_dir("raw_new") / "gsa_country" / iso
        pv_pkg = G.read_to_grid([d / "PVOUT.tif"], ctx.grid, "average")
        ghi = G.read_to_grid([d / "GHI.tif"], ctx.grid, "average")
        with rasterio.open(ctx.path("pvout_kwh_kwp_day.tif")) as r:
            pv_used = r.read(1)
        with rasterio.open(ctx.path("country_mask.tif")) as r:
            inside = r.read(1).astype(bool)
        with rasterio.open(ctx.path("scope_masks.tif")) as r:
            flags = r.read(1)
        G.write_raster(ctx.path("ghi_kwh_m2_day.tif"), ghi.astype(np.float32), ctx.grid)
        dom = inside & ((flags & M.TECH_BITS["solar_pv"]) == 0) & np.isfinite(pv_used) & np.isfinite(ghi) & np.isfinite(pv_pkg) & (ghi > 0)
        area = (ctx.row_area[:, None] * np.ones((1, ctx.grid.width), np.float32))[dom].astype(np.float64)
        ratio = (pv_pkg[dom] / ghi[dom]).astype(np.float64)
        both = np.isfinite(pv_used) & np.isfinite(pv_pkg) & inside
        diff = np.abs(pv_used[both] - pv_pkg[both])
        q = geodesy.weighted_percentile(ratio, area, [5, 50, 95])
        res["countries"][iso] = {
            "domain_pixels": int(dom.sum()), "ratio_pvout_over_ghi": {"p05": float(q[0]), "median": float(q[1]), "p95": float(q[2])},
            "ghi_valid_share_of_pvout_domain": float((np.isfinite(ghi) & np.isfinite(pv_used) & inside).sum() / max(1, (np.isfinite(pv_used) & inside).sum())),
            "pvout_package_vs_used": {"pixels": int(both.sum()), "max_abs_diff": float(diff.max()), "mean_abs_diff": float(diff.mean()), "share_within_0p01": float((diff <= 0.01).mean()),
                                    "mean_rel_diff": float((diff / pv_used[both]).mean()), "p95_abs_diff": float(np.percentile(diff, 95)),
                                    "mean_used": float(pv_used[both].mean()), "mean_package": float(pv_pkg[both].mean())},
            "cf_min_at_country_median": ghi_min * float(q[1]) / 24.0, "cf_min_at_p05": ghi_min * float(q[0]) / 24.0, "cf_min_at_p95": ghi_min * float(q[2]) / 24.0,
        }
        print(iso, json.dumps(res["countries"][iso]), flush=True)
    med = [v["ratio_pvout_over_ghi"]["median"] for v in res["countries"].values()]
    res["pooled"] = {"median_of_country_medians": float(np.median(med)), "min": float(np.min(med)), "max": float(np.max(med)),
                     "cf_min": ghi_min * float(np.median(med)) / 24.0, "cf_min_range_over_countries": [ghi_min * float(np.min(med)) / 24.0, ghi_min * float(np.max(med)) / 24.0]}
    (s.data_dir("outputs") / "qc" / "ghi_conversion.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print("pooled", res["pooled"], flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
