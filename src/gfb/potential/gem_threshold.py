"""D-41 diagnostic (does not change parameters): share of the operating wind and solar capacity (GEM) located in pixels below the minimum CF.

``python -m gfb.potential.gem_threshold``

For each country and technology the capacity factor of the pixel that holds each operating facility (onshore wind; utility-scale solar) is read from the
same layers as Command 8 (solar: PVOUT/24; wind: CF of the IEC class of the pixel, D-21) and the capacity share below the low, central and high minimum CF is
reported. Facilities with approximate coordinates are kept and counted separately. Output: ``outputs/qc/gem_threshold.json``; the table goes to ``docs/RESULTS_C10.md``
(input of Command 15 and of the Discussion).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import rasterio

from gfb.core.config import load_parameters, load_settings
from gfb.criteria import core as C
from gfb.criteria.run import TECHS, Ctx
from gfb.io.layers import load_gem

GEM_TYPE = {"solar_pv": "utility-scale solar", "wind_onshore": "wind"}
LEVELS = ("low", "central", "high")


def pixel_values(ctx: Ctx, lat: np.ndarray, lon: np.ndarray, names) -> np.ndarray:
    """Values of the rasters ``names`` at the given points (NaN outside the grid); lon in the convention of the country grid."""
    g = ctx.grid
    lon = np.where(g.lon_convention == "0..360", np.mod(lon, 360.0), lon)
    col = np.floor((lon - g.west) / g.res).astype(int)
    row = np.floor((g.north - lat) / g.res).astype(int)
    ok = (row >= 0) & (row < g.height) & (col >= 0) & (col < g.width)
    out = np.full((len(names), lat.size), np.nan)
    for i, n in enumerate(names):
        with rasterio.open(ctx.path(n)) as ds:
            arr = ds.read(1)
        out[i, ok] = arr[row[ok], col[ok]]
    return out


def main(argv=None) -> int:
    root = Path(__file__).resolve().parents[3]
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(root / "config" / "settings.yaml"))
    ap.add_argument("--parameters", default=str(root / "config" / "parameters.yaml"))
    a = ap.parse_args(argv)
    s = load_settings(Path(a.config))
    params, _ = load_parameters(Path(a.parameters))
    gem = load_gem(s).data
    gem = gem[(gem["status"] == "operating")]
    res = {"thresholds": {t: {lv: float(getattr(params[f"resource.cf_min.{t}"], lv)) for lv in LEVELS} for t in TECHS}, "countries": {}}
    for iso in [c.iso3 for c in s.countries]:
        ctx = Ctx(s, iso)
        res["countries"][iso] = {}
        for t in TECHS:
            d = gem[(gem["iso3"] == iso) & (gem["type"] == GEM_TYPE[t])]
            if t == "wind_onshore":
                d = d[d["technology"].astype("string").str.lower().isin(["onshore", "unknown"])]
            d = d.dropna(subset=["capacity_mw", "latitude", "longitude"])
            lat, lon = d["latitude"].to_numpy(float), d["longitude"].to_numpy(float)
            if t == "solar_pv":
                v = pixel_values(ctx, lat, lon, ["pvout_kwh_kwp_day.tif"])
                cf = C.solar_cf(v[0])
            else:
                v = pixel_values(ctx, lat, lon, ["wind_speed_100m.tif", "wind_cf_iec1.tif", "wind_cf_iec2.tif", "wind_cf_iec3.tif"])
                cf = C.wind_cf_by_class(v[0], v[1], v[2], v[3])[0]
            mw = d["capacity_mw"].to_numpy(float)
            has = np.isfinite(cf)
            approx = (d["location_accuracy"].astype("string") != "exact").to_numpy()
            entry = {"facilities": int(len(d)), "capacity_mw": float(mw.sum()), "capacity_mw_with_cf": float(mw[has].sum()),
                     "capacity_share_without_cf": float(mw[~has].sum() / mw.sum()) if mw.sum() else float("nan"),
                     "capacity_share_approximate_location": float(mw[approx].sum() / mw.sum()) if mw.sum() else float("nan"), "below": {}}
            for lv in LEVELS:
                th = res["thresholds"][t][lv]
                below = has & (cf < th)
                entry["below"][lv] = {"threshold": th, "capacity_mw": float(mw[below].sum()), "share_of_capacity_with_cf": float(mw[below].sum() / mw[has].sum()) if mw[has].sum() else float("nan"),
                                      "share_exact_location_only": float(mw[below & ~approx].sum() / mw[has & ~approx].sum()) if mw[has & ~approx].sum() else float("nan")}
            entry["cf_percentiles_capacity_weighted"] = [float(x) for x in np.interp([5, 50, 95], np.cumsum(mw[has][np.argsort(cf[has])]) / mw[has].sum() * 100, np.sort(cf[has]))] if has.any() else None
            res["countries"][iso][t] = entry
            print(iso, t, {k: round(v["share_of_capacity_with_cf"], 3) for k, v in entry["below"].items()}, f"{entry['capacity_mw'] / 1000:.1f} GW", flush=True)
    (s.data_dir("outputs") / "qc" / "gem_threshold.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
