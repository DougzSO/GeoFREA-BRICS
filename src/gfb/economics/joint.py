"""Command 12a-closure: joint tables of the available area by capacity factor and distance to the grid, at the central parameters (draft LCOE with connection).

``python -m gfb.economics.joint [--countries ZAF,BRA] [--technologies solar_pv,wind_onshore]``

One pass over the 0.01 degree rasters (the domain of Command 8 and of ``gfb.potential.tables``) gives, at the central parameters (land-cover usable fractions D-39,
protection scenario central, water buffer central, slope limit central interpolated on the f_slope grid, minimum CF central D-41):

    AREA[b, d] = sum of  A x f_class x (1 - f_prot) x (1 - f_water) x f_slope  over the pixels with CF in bin b (CF at or above the minimum) and distance to the
                 grid in bin d (``dist_grid_km.tif``)

Written to ``outputs/potential/joint_<ISO>_<tech>.npz``. A pixel inside the domain without a distance raises an error (no silent fallback).
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import numpy as np
import rasterio
from rasterio.windows import Window

from gfb.core.config import load_parameters, load_settings
from gfb.criteria import core as C
from gfb.criteria import vectors
from gfb.criteria.run import Ctx, TECHS, water_buffer_km
from gfb.harmonize import landcover as LC
from gfb.harmonize import masks as M
from gfb.potential import mc as MC
from gfb.potential.fslope import NODATA, SCALE, limits_grid


def joint_path(settings, iso: str, tech: str) -> Path:
    return settings.data_dir("outputs") / "potential" / f"joint_{iso}_{tech}.npz"


def domain_strips(ctx: Ctx, params, tech: str, settings, log=print):
    """Strips of the domain at the central parameters: yields ``(r0, r1, ok, cf, dist_km, w)`` where ``ok`` is the boolean (rows x cols) mask of the pixels with
    CF at or above the central minimum and the other values are the arrays of those pixels (CF, distance to the grid, available area km2 ``w``)."""
    pot = settings.potential
    grid = ctx.grid
    H_, W_ = grid.shape
    rng_ = MC.param_ranges(params, tech)
    u = np.array([rng_[f"u{c}"][1] for c in MC.CODES])
    theta = rng_["theta"][1]
    slope = rng_["slope"][1]
    water_km = rng_["water"][1]
    p_slope = params[f"terrain.slope_exclusion_limit_deg.{tech}"]
    limits = limits_grid(p_slope.low, p_slope.high, pot.slope_grid_step_deg)
    L1 = int(np.clip(np.searchsorted(limits, slope, side="right"), 1, len(limits) - 1))
    L0 = L1 - 1
    tl = float(np.clip((slope - limits[L0]) / (limits[L1] - limits[L0]), 0.0, 1.0))
    names = {"mask": "country_mask.tif", "flags": "scope_masks.tif", "pvout": "pvout_kwh_kwp_day.tif", "wspd": "wind_speed_100m.tif", "cf1": "wind_cf_iec1.tif",
             "cf2": "wind_cf_iec2.tif", "cf3": "wind_cf_iec3.tif", "lc": "land_cover_fractions.tif", "terr": f"terrain_{tech}.tif", "fsc": f"fslope_{tech}.tif",
             "grp": "wdpa_fractions.tif", "fsg": f"fslope_grid_{tech}.tif", "dist": "dist_grid_km.tif", "w": f"water_exclusion_lakes_{water_km:g}km.tif"}
    srcs = {k: rasterio.open(ctx.path(f)) for k, f in names.items()}
    rows = max(16, pot.strip_pixels // W_)
    t0 = time.time()
    try:
        for r0 in range(0, H_, rows):
            r1 = min(H_, r0 + rows)
            win = Window(0, r0, W_, r1 - r0)
            rd = lambda n, b=None: (srcs[n].read(b, window=win) if b else srcs[n].read(window=win))
            inside, flags = rd("mask", 1).astype(bool), rd("flags", 1)
            res = C.solar_cf(rd("pvout", 1)) if tech == "solar_pv" else C.wind_cf_by_class(rd("wspd", 1), rd("cf1", 1), rd("cf2", 1), rd("cf3", 1))[0]
            lcf = rd("lc")
            ok = inside & ((flags & M.TECH_BITS[tech]) == 0) & np.isfinite(res) & np.isfinite(rd("terr", 1)) & np.isfinite(rd("fsc", 1)) & np.isfinite(lcf[0])
            ok &= res >= theta
            if not ok.any():
                continue
            a = (ctx.row_area[r0:r1, None] * np.ones((1, W_), np.float32))[ok].astype(np.float64)
            cf = res[ok].astype(np.float64)
            lc = np.nan_to_num(lcf[:, ok].T.astype(np.float64), nan=0.0)
            grp = rd("grp")
            gdict = {g: grp[i] for i, g in enumerate(vectors.WDPA_GROUPS)}
            fp = np.nan_to_num(C.protected_share(gdict, "central"), nan=0.0)[ok]
            fw = np.nan_to_num(rd("w", 1), nan=0.0)[ok]
            q = rd("fsg")[:, ok].astype(np.float64)
            fs = (1.0 - tl) * np.where(q[L0] == NODATA, 0.0, q[L0] / SCALE) + tl * np.where(q[L1] == NODATA, 0.0, q[L1] / SCALE)
            w = a * (lc @ u) * (1.0 - fp) * (1.0 - fw) * fs
            dist = rd("dist", 1)[ok].astype(np.float64)
            if not np.isfinite(dist[w > 0]).all():
                raise ValueError(f"{ctx.iso} {tech}: pixels of the domain without distance to the grid in rows {r0}-{r1}")
            yield r0, r1, ok, cf, np.nan_to_num(dist, nan=0.0), w
            if (r0 // rows) % 5 == 0:
                log(f"    {ctx.iso} {tech}: strip {r0 // rows + 1}/{(H_ + rows - 1) // rows} ({time.time() - t0:.0f}s)")
    finally:
        for s_ in srcs.values():
            s_.close()


def build_joint(ctx: Ctx, params, tech: str, settings, log=print) -> Path:
    pot = settings.potential
    theta = MC.param_ranges(params, tech)["theta"][1]
    nb = int(round(pot.cf_bin_max / pot.cf_bin_step)) + 1
    nd = int(np.ceil(pot.joint_dist_max_km / pot.joint_dist_step_km)) + 1
    hist = np.zeros(nb * nd)
    t0 = time.time()
    for _, _, _, cf, dist, w in domain_strips(ctx, params, tech, settings, log):
        b = np.minimum((cf / pot.cf_bin_step).astype(np.int64), nb - 1)
        d = np.minimum((dist / pot.joint_dist_step_km).astype(np.int64), nd - 1)
        hist += np.bincount(b * nd + d, weights=w, minlength=nb * nd)
    out = joint_path(settings, ctx.iso, tech)
    out.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(out, area=hist.reshape(nb, nd), cf_bin_step=pot.cf_bin_step, dist_step_km=pot.joint_dist_step_km, theta=theta)
    log(f"   {ctx.iso} {tech}: joint table written ({time.time() - t0:.0f}s), area {hist.sum():,.0f} km2")
    return out


def main(argv=None) -> int:
    root = Path(__file__).resolve().parents[3]
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(root / "config" / "settings.yaml"))
    ap.add_argument("--parameters", default=str(root / "config" / "parameters.yaml"))
    ap.add_argument("--countries", default="")
    ap.add_argument("--technologies", default="")
    a = ap.parse_args(argv)
    s = load_settings(Path(a.config))
    params, _ = load_parameters(Path(a.parameters))
    techs = [x for x in a.technologies.split(",") if x] or list(TECHS)
    for iso in [x for x in a.countries.split(",") if x] or [c.iso3 for c in s.countries]:
        ctx = Ctx(s, iso)
        for t in techs:
            build_joint(ctx, params, t, s, lambda m: print(m, flush=True))
    print("DONE", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
