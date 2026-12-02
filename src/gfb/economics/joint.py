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

from gfb.core import restrictive as RS
from gfb.core.config import load_parameters, load_settings
from gfb.core.memgate import Gate
from gfb.criteria import core as C
from gfb.criteria import vectors
from gfb.criteria.run import TECHS, Ctx, require_wdpa_rasters, water_buffer_km
from gfb.harmonize import masks as M
from gfb.potential import mc as MC
from gfb.potential.fslope import NODATA, SCALE, limits_grid


def joint_path(settings, iso: str, tech: str) -> Path:
    return settings.data_dir("outputs") / "potential" / f"joint_{iso}_{tech}.npz"


def domain_strips(ctx: Ctx, params, tech: str, settings, log=print, theta=None, raw: bool = False):
    """Strips of the domain at the central parameters: yields ``(r0, r1, ok, cf, dist_km, w)`` where ``ok`` is the boolean (rows x cols) mask of the pixels with
    CF at or above the central minimum and the other values are the arrays of those pixels (CF, distance to the grid, available area km2 ``w``). With ``raw`` the strip is
    ``(r0, r1, ok, cf, dist_km, area_km2, lc, fp, fw, fs)``: cell area, land-cover fractions (n, classes), protected shares of the three scenarios (n, 3), water factors of the three
    levels (n, 3) and the f_slope bands (n, K), so that a full recomputation can vary every parameter (validation of D-49)."""
    pot = settings.potential
    grid = ctx.grid
    H_, W_ = grid.shape
    rng_ = MC.param_ranges(params, tech)
    u = np.array([rng_[f"u{c}"][1] for c in MC.CODES])
    theta = rng_["theta"][1] if theta is None else theta
    slope = rng_["slope"][1]
    water_km = rng_["water"][1]
    p_slope = params[f"terrain.slope_exclusion_limit_deg.{tech}"]
    limits = limits_grid(p_slope.low, p_slope.high, pot.slope_grid_step_deg)
    L1 = int(np.clip(np.searchsorted(limits, slope, side="right"), 1, len(limits) - 1))
    L0 = L1 - 1
    tl = float(np.clip((slope - limits[L0]) / (limits[L1] - limits[L0]), 0.0, 1.0))
    skip_buf = RS.is_skipped(ctx.iso)                      # L-57: no buffer raster; the restrictive column stays undefined (NaN)
    require_wdpa_rasters(ctx, params, buffer=raw and not skip_buf)          # a stale or unregistered raster must not pass (G32-PREP)
    names = {"mask": "country_mask.tif", "flags": "scope_masks.tif", "pvout": "pvout_kwh_kwp_day.tif", "wspd": "wind_speed_100m.tif", "cf1": "wind_cf_iec1.tif",
             "cf2": "wind_cf_iec2.tif", "cf3": "wind_cf_iec3.tif", "lc": "land_cover_fractions.tif", "terr": f"terrain_{tech}.tif", "fsc": f"fslope_{tech}.tif",
             "grp": "wdpa_fractions.tif", "fsg": f"fslope_grid_{tech}.tif", "dist": "dist_grid_km.tif", "w": f"water_exclusion_lakes_{water_km:g}km.tif"}
    if raw:
        buf_km = float(params["protected.sensitivity_buffer_km"].high)
        if skip_buf:
            log(f"    {ctx.iso} {tech}: restrictive scenario {RS.NOT_COMPUTED}")
        else:
            names["buf"] = f"wdpa_buffer_{buf_km:g}km.tif"
        for i, lv in enumerate(("low", "central", "high")):
            names[f"w{i}"] = f"water_exclusion_lakes_{water_buffer_km(params, lv):g}km.tif"
    srcs = {k: rasterio.open(ctx.path(f)) for k, f in names.items()}
    rows = max(16, pot.strip_pixels // W_)
    t0 = time.time()
    try:
        for r0 in range(0, H_, rows):
            r1 = min(H_, r0 + rows)
            win = Window(0, r0, W_, r1 - r0)
            def rd(n, b=None):
                return srcs[n].read(b, window=win) if b else srcs[n].read(window=win)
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
            if raw:
                fp3 = np.column_stack([np.nan_to_num(C.protected_share(gdict, "permissive"), nan=0.0)[ok], np.nan_to_num(C.protected_share(gdict, "central"), nan=0.0)[ok],
                                       np.full(int(ok.sum()), np.nan) if skip_buf else np.nan_to_num(rd("buf", 1), nan=0.0)[ok]])
                fw3 = np.column_stack([np.nan_to_num(rd(f"w{i}", 1), nan=0.0)[ok] for i in range(3)])
                fsK = np.where(q == NODATA, 0.0, q / SCALE).T.astype(np.float32)
                yield r0, r1, ok, cf, np.nan_to_num(dist, nan=0.0), a, lc.astype(np.float32), fp3.astype(np.float32), fw3.astype(np.float32), fsK
            else:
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


def full_path(settings, iso: str, tech: str) -> Path:
    return settings.data_dir("outputs") / "potential" / f"joint_full_{iso}_{tech}.npz"


def cells_path(settings, iso: str, tech: str) -> Path:
    return settings.data_dir("outputs") / "potential" / f"cells_{iso}_{tech}.npz"


def build_full(ctx: Ctx, params, tech: str, settings, log=print):
    """Command 13: the joint CF x distance table at the lowest minimum CF (``joint_full``: every CF bin that any draw may keep) and the stock of the unit-level screening,
    the available area at the central parameters by coarse cell (``competitiveness.cell_deg``), CF bin and distance bin (``cells``)."""
    import pandas as pd

    pot = settings.potential
    cp = settings.competitiveness
    grid = ctx.grid
    theta_low = MC.param_ranges(params, tech)["theta"][0]
    nb = int(round(pot.cf_bin_max / pot.cf_bin_step)) + 1
    nd = int(np.ceil(pot.joint_dist_max_km / pot.joint_dist_step_km)) + 1
    nj = int(np.ceil(360.0 / cp.cell_deg))
    hist = np.zeros(nb * nd)
    parts = []
    t0 = time.time()
    for r0, _, ok, cf, dist, w in domain_strips(ctx, params, tech, settings, log, theta=theta_low):
        b = np.minimum((cf / pot.cf_bin_step).astype(np.int64), nb - 1)
        d = np.minimum((dist / pot.joint_dist_step_km).astype(np.int64), nd - 1)
        hist += np.bincount(b * nd + d, weights=w, minlength=nb * nd)
        rows, cols = np.nonzero(ok)
        lat = grid.north - (r0 + rows + 0.5) * grid.res
        lon = grid.west + (cols + 0.5) * grid.res
        lon = np.where(lon >= 180.0, lon - 360.0, lon)
        ci = np.floor((lat + 90.0) / cp.cell_deg).astype(np.int64)
        cj = np.floor((lon + 180.0) / cp.cell_deg).astype(np.int64)
        keep = w > 0
        df = pd.DataFrame({"cell": (ci * nj + cj)[keep], "b": b[keep], "d": d[keep], "w": w[keep]})
        parts.append(df.groupby(["cell", "b", "d"], sort=False, as_index=False)["w"].sum())
    allp = pd.concat(parts, ignore_index=True).groupby(["cell", "b", "d"], sort=True, as_index=False)["w"].sum()
    out = full_path(settings, ctx.iso, tech)
    out.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(out, area=hist.reshape(nb, nd), cf_bin_step=pot.cf_bin_step, dist_step_km=pot.joint_dist_step_km, theta=theta_low)
    cell = allp["cell"].to_numpy()
    np.savez_compressed(cells_path(settings, ctx.iso, tech), cell_i=(cell // nj).astype(np.int32), cell_j=(cell % nj).astype(np.int32), b=allp["b"].to_numpy(np.int32), d=allp["d"].to_numpy(np.int32),
                        w=allp["w"].to_numpy(np.float64), cell_deg=cp.cell_deg, cf_bin_step=pot.cf_bin_step, dist_step_km=pot.joint_dist_step_km)
    log(f"   {ctx.iso} {tech}: joint_full and cells written ({time.time() - t0:.0f}s), area {hist.sum():,.0f} km2, {len(allp):,} entries")
    return out


def main(argv=None) -> int:
    root = Path(__file__).resolve().parents[3]
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(root / "config" / "settings.yaml"))
    ap.add_argument("--parameters", default=str(root / "config" / "parameters.yaml"))
    ap.add_argument("--countries", default="")
    ap.add_argument("--technologies", default="")
    ap.add_argument("--full", action="store_true", help="build joint_full and the coarse cells of Command 13 instead of the central joint table")
    a = ap.parse_args(argv)
    s = load_settings(Path(a.config))
    params, _ = load_parameters(Path(a.parameters))
    techs = [x for x in a.technologies.split(",") if x] or list(TECHS)
    gate = Gate.for_settings(s)
    for iso in [x for x in a.countries.split(",") if x] or [c.iso3 for c in s.countries]:
        ctx = Ctx(s, iso)
        for t in techs:
            with gate.stage(iso, f"joint_{'full' if a.full else 'central'}_{t}"):
                (build_full if a.full else build_joint)(ctx, params, t, s, lambda m: print(m, flush=True))
    print("DONE", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
