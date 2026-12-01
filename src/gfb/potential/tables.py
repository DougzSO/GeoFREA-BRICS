"""Command 11: aggregate potential tables, so that the Monte Carlo needs no raster pass.

``python -m gfb.potential.tables [--countries ZAF,BRA] [--technologies solar_pv,wind_onshore]``

Available area is linear in the usable fractions and, for a pixel, a product of the protection, water and slope factors, so one pass over the
0.01 degree rasters gives, for every protection scenario ``p`` (permissive, central, restrictive), water-buffer level ``w`` (low, central, high),
land-cover class ``c``, slope limit ``L`` (grid of ``gfb.potential.fslope``) and capacity-factor bin ``b``:

    AREA[p, w, c, L, b]   = sum over pixels with CF in bin b of  A x f_class_c x (1 - f_prot_p) x (1 - f_water_w) x f_slope(L)
    ENERGY[p, w, c, L, b] = the same sum with each term multiplied by the pixel CF

(D-28 to D-33, D-41). The domain is the one of Command 8 (inside the country, technology scope masks, finite resource, terrain, slope and land
cover). Written to ``outputs/potential/tables_<ISO>_<tech>.npz``. ``evaluate`` turns a parameter set into a technical capacity.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import numpy as np
import rasterio
from rasterio.windows import Window

from gfb.core import restrictive as restrictive_skip
from gfb.core.config import load_parameters, load_settings
from gfb.core.memgate import Gate
from gfb.criteria import core as C
from gfb.criteria import vectors
from gfb.criteria.run import TECHS, Ctx, require_wdpa_rasters, water_buffer_km
from gfb.harmonize import landcover as LC
from gfb.harmonize import masks as M
from gfb.potential.fslope import NODATA, SCALE, limits_grid

SCENARIOS = ("permissive", "central", "restrictive")
LEVELS = ("low", "central", "high")
HOURS_PER_YEAR = 8760.0


def _say(msg: str) -> None:
    print(msg, flush=True)


def table_path(settings, iso: str, tech: str) -> Path:
    return settings.data_dir("outputs") / "potential" / f"tables_{iso}_{tech}.npz"


def build_tables(ctx: Ctx, params, tech: str, settings, log=_say) -> Path:
    pot = settings.potential
    grid = ctx.grid
    H_, W_ = grid.shape
    p_slope = params[f"terrain.slope_exclusion_limit_deg.{tech}"]
    limits = limits_grid(p_slope.low, p_slope.high, pot.slope_grid_step_deg)
    K, nb = len(limits), int(round(pot.cf_bin_max / pot.cf_bin_step)) + 1          # last bin collects everything above cf_bin_max
    ncls = len(LC.CLASS_CODES)
    wkm = [water_buffer_km(params, lv) for lv in LEVELS]
    buf_km = float(params["protected.sensitivity_buffer_km"].high)
    skip_buf = restrictive_skip.is_skipped(ctx.iso)         # L-57: no buffer raster; the restrictive slice stays undefined (NaN)
    require_wdpa_rasters(ctx, params, buffer=not skip_buf)  # a stale or unregistered raster must not pass (G32-PREP)
    if skip_buf:
        log(f"   {ctx.iso} restrictive scenario: {restrictive_skip.NOT_COMPUTED}")
    names = {"mask": "country_mask.tif", "flags": "scope_masks.tif", "pvout": "pvout_kwh_kwp_day.tif", "wspd": "wind_speed_100m.tif",
             "cf1": "wind_cf_iec1.tif", "cf2": "wind_cf_iec2.tif", "cf3": "wind_cf_iec3.tif", "lc": "land_cover_fractions.tif",
             "terr": f"terrain_{tech}.tif", "fsc": f"fslope_{tech}.tif", "grp": "wdpa_fractions.tif", "buf": f"wdpa_buffer_{buf_km:g}km.tif",
             "fsg": f"fslope_grid_{tech}.tif"}
    if skip_buf:
        del names["buf"]
    for i, km in enumerate(wkm):
        names[f"w{i}"] = f"water_exclusion_lakes_{km:g}km.tif"
    srcs = {k: rasterio.open(ctx.path(f)) for k, f in names.items()}
    area = np.zeros((3, 3, ncls, K, nb))
    energy = np.zeros_like(area)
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
            n = int(ok.sum())
            if n == 0:
                continue
            a = (ctx.row_area[r0:r1, None] * np.ones((1, W_), np.float32))[ok].astype(np.float64)
            cf = res[ok].astype(np.float64)
            lc = np.nan_to_num(lcf[:, ok].T.astype(np.float64), nan=0.0)
            grp = rd("grp")
            gdict = {g: grp[i] for i, g in enumerate(vectors.WDPA_GROUPS)}
            fp = [np.nan_to_num(C.protected_share(gdict, "permissive"), nan=0.0)[ok], np.nan_to_num(C.protected_share(gdict, "central"), nan=0.0)[ok],
                  np.full(n, np.nan) if skip_buf else np.nan_to_num(rd("buf", 1), nan=0.0)[ok]]
            fw = [np.nan_to_num(rd(f"w{i}", 1), nan=0.0)[ok] for i in range(3)]
            q = rd("fsg")[:, ok]                                            # (K, n) uint8
            fs = np.where(q == NODATA, 0.0, q / SCALE).T.astype(np.float64)   # (n, K)
            b = np.minimum((cf / pot.cf_bin_step).astype(np.int64), nb - 1)
            order = np.argsort(b, kind="stable")
            b, a, cf, lc, fs = b[order], a[order], cf[order], lc[order], fs[order]
            fp = [x[order] for x in fp]
            fw = [x[order] for x in fw]
            bins = np.unique(b)
            lo = np.searchsorted(b, bins, side="left")
            hi = np.searchsorted(b, bins, side="right")
            for pi in range(3):
                for wi in range(3):
                    y = (a * (1.0 - fp[pi]) * (1.0 - fw[wi]))[:, None] * lc            # (n, ncls)
                    ye = y * cf[:, None]
                    for bi, l_, h_ in zip(bins, lo, hi, strict=True):
                        fsb = fs[l_:h_]
                        area[pi, wi, :, :, bi] += y[l_:h_].T @ fsb
                        energy[pi, wi, :, :, bi] += ye[l_:h_].T @ fsb
            if (r0 // rows) % 5 == 0:
                log(f"    {ctx.iso} {tech} tables: strip {r0 // rows + 1}/{(H_ + rows - 1) // rows} ({time.time() - t0:.0f}s)")
    finally:
        for d in srcs.values():
            d.close()
    out = table_path(settings, ctx.iso, tech)
    out.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(out, area=area, energy=energy, limits=limits, water_km=np.array(wkm), cf_bin_step=pot.cf_bin_step,
                        class_codes=np.array(LC.CLASS_CODES), scenarios=np.array(SCENARIOS))
    log(f"   {ctx.iso} {tech}: tables written ({time.time() - t0:.0f}s)")
    return out


def load_tables(path: Path) -> dict[str, np.ndarray]:
    z = np.load(path)
    return {k: z[k] for k in z.files}


def cumulative(tab: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
    """Sums over the bins at or above each bin edge (last axis)."""
    return {k: np.cumsum(tab[k][..., ::-1], axis=-1)[..., ::-1] for k in ("area", "energy")}


def evaluate(tab: dict[str, np.ndarray], cum: dict[str, np.ndarray], u: np.ndarray, p: np.ndarray, water_km: np.ndarray, slope_deg: np.ndarray,
             theta: np.ndarray) -> dict[str, np.ndarray]:
    """Available area (km2) and CF-weighted area (km2) for ``N`` parameter sets: usable fractions ``u`` (N, ncls), protection scenario index ``p`` (N,),
    water buffer ``water_km`` (N,), slope limit ``slope_deg`` (N,) and minimum CF ``theta`` (N,). Linear interpolation between the water levels, between
    the slope limits and inside the capacity-factor bin that holds ``theta``."""
    lim, wk, step = tab["limits"], tab["water_km"], float(tab["cf_bin_step"])
    N = u.shape[0]
    nb = tab["area"].shape[-1]
    L1 = np.clip(np.searchsorted(lim, slope_deg, side="right"), 1, len(lim) - 1)
    L0 = L1 - 1
    tl = np.clip((slope_deg - lim[L0]) / (lim[L1] - lim[L0]), 0.0, 1.0)
    W1 = np.clip(np.searchsorted(wk, water_km, side="right"), 1, len(wk) - 1)
    W0 = W1 - 1
    tw = np.clip((water_km - wk[W0]) / (wk[W1] - wk[W0]), 0.0, 1.0)
    j = np.clip((theta / step).astype(np.int64), 0, nb - 1)
    fj = np.clip(theta / step - j, 0.0, 1.0)
    out = {}
    for key in ("area", "energy"):
        tot = np.zeros(N)
        for wi, wwt in ((W0, 1 - tw), (W1, tw)):
            for li, lwt in ((L0, 1 - tl), (L1, tl)):
                at = cum[key][p, wi, :, li, j] - fj[:, None] * tab[key][p, wi, :, li, j]          # (N, ncls)
                tot += wwt * lwt * (u * at).sum(axis=1)
        out[key] = tot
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
    gate = Gate.for_settings(s)
    for iso in [x for x in a.countries.split(",") if x] or [c.iso3 for c in s.countries]:
        ctx = Ctx(s, iso)
        for t in techs:
            with gate.stage(iso, f"tables_{t}"):
                build_tables(ctx, params, t, s)
    _say("DONE")
    return 0


if __name__ == "__main__":
    sys.exit(main())
