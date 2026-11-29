"""Command 9: deterministic suitability (median AHP weights + TOPSIS with four criteria) and priority zones.

``python -m gfb.suitability.run [--countries ZAF,BRA] [--no-maps]``

Input: ``interim/<ISO>/criteria/<tech>/`` of Command 8 (``resource_norm``, ``terrain``, ``grid_norm``, ``road_norm``, ``f_avail``,
``domain``) with the active parameters. Output: ``cstar.tif`` and ``priority_zone.tif`` (0 outside the zones, 1 top 50%,
2 top 25%, 3 top 10% of the available area, shares in ``settings.yaml`` ``suitability``, D-40) beside the inputs; ``outputs/qc/suitability_<ISO>.json``; maps in ``figures/c9``.
Weights: principal eigenvector of ``config/ahp/<tech>.yaml`` (error if CR > 0.10). PIS/NIS are the national maxima and minima of the
weighted values (D-15). Zone thresholds are area-weighted quantiles of C* with weights ``A x f_avail`` (D-16, D-36).
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Dict, Sequence, Tuple

import numpy as np
import rasterio
import yaml
from rasterio.windows import Window

from gfb.core import geodesy
from gfb.core.config import load_settings
from gfb.criteria.run import TECHS, Ctx
from gfb.suitability import core as S

CRITERIA = ("resource", "terrain", "grid", "road")
COST = {"resource": False, "terrain": False, "grid": True, "road": True}
FILES = {"resource": "resource_norm.tif", "terrain": "terrain.tif", "grid": "grid_norm.tif", "road": "road_norm.tif"}


def _say(msg: str) -> None:
    print(msg, flush=True)


def load_weights(root: Path, tech: str) -> Tuple[np.ndarray, float, dict]:
    d = yaml.safe_load((root / "config" / "ahp" / f"{tech}.yaml").read_text(encoding="utf-8"))
    if list(d["criteria"]) != list(CRITERIA):
        raise ValueError(f"{tech}: AHP criteria order {d['criteria']} differs from {list(CRITERIA)}")
    w, cr = S.ahp_weights(d["median_matrix"])
    return w, cr, d


def _strips(h: int, w: int):
    rows = max(32, int(2_000_000 / w))
    for r0 in range(0, h, rows):
        yield r0, min(h, r0 + rows)


def suitability_country(ctx: Ctx, root: Path, shares: Sequence[float], log=_say) -> Dict[str, object]:
    out: Dict[str, object] = {"country": ctx.iso, "techs": {}}
    H_, W_ = ctx.grid.shape
    for t in TECHS:
        t0 = time.time()
        d = ctx.crit_dir / t
        w, cr, cfg = load_weights(root, t)
        wd = dict(zip(CRITERIA, (float(x) for x in w), strict=True))
        srcs = {k: rasterio.open(d / f) for k, f in FILES.items()}
        favail, dom = rasterio.open(d / "f_avail.tif"), rasterio.open(d / "domain.tif")
        try:
            # pass 1: national PIS / NIS of the weighted values
            vmax = {k: -np.inf for k in CRITERIA}
            vmin = {k: np.inf for k in CRITERIA}
            n_dom = 0
            for r0, r1 in _strips(H_, W_):
                win = Window(0, r0, W_, r1 - r0)
                m = dom.read(1, window=win).astype(bool)
                if not m.any():
                    continue
                n_dom += int(m.sum())
                for k in CRITERIA:
                    x = srcs[k].read(1, window=win)[m]
                    if not np.all(np.isfinite(x)):
                        raise ValueError(f"{ctx.iso} {t}: criterion {k} has non-finite values inside the domain")
                    v = S.weighted_values(x, wd[k], COST[k])
                    vmax[k], vmin[k] = max(vmax[k], float(v.max())), min(vmin[k], float(v.min()))
            if n_dom == 0:
                out["techs"][t] = {"error": "empty domain"}
                continue
            pis = [vmax[k] for k in CRITERIA]
            nis = [vmin[k] for k in CRITERIA]
            # pass 2: C*, written raster and weighted sample for quantiles
            prof = dict(driver="GTiff", height=H_, width=W_, count=1, crs="EPSG:4326", transform=ctx.grid.transform, compress="deflate",
                        tiled=True, blockxsize=256, blockysize=256, BIGTIFF="IF_SAFER")
            cvals, cw = [], []
            with rasterio.open(d / "cstar.tif", "w", dtype="float32", nodata=np.nan, predictor=3, **prof) as dst:
                for r0, r1 in _strips(H_, W_):
                    win = Window(0, r0, W_, r1 - r0)
                    m = dom.read(1, window=win).astype(bool)
                    cs = np.full(m.shape, np.nan, dtype=np.float32)
                    if m.any():
                        vals = [S.weighted_values(srcs[k].read(1, window=win)[m], wd[k], COST[k]) for k in CRITERIA]
                        c = S.closeness(vals, pis, nis)
                        cs[m] = c
                        area = ctx.row_area[r0:r1, None] * np.ones((1, W_), np.float32)
                        wgt = (area * favail.read(1, window=win))[m]
                        cvals.append(c)
                        cw.append(wgt)
                    dst.write(cs, 1, window=win)
            c_all = np.concatenate(cvals)
            w_all = np.concatenate(cw)
            del cvals, cw
            fin = np.isfinite(c_all)
            bad = int((~fin).sum())
            c_all, w_all = c_all[fin], w_all[fin]
            q = geodesy.weighted_percentile(c_all, w_all, [100 * (1 - s) for s in shares])
            thr = {f"top{int(round(s * 100))}": float(x) for s, x in zip(shares, q, strict=True)}
            avail_total = float(w_all.sum(dtype=np.float64))
            zone_area = {k: float(w_all[c_all >= v].sum(dtype=np.float64)) for k, v in thr.items()}
            stats = {
                "c_min": float(c_all.min()), "c_max": float(c_all.max()),
                "c_mean_area_weighted": geodesy.weighted_mean(c_all, w_all),
                "c_median_area_weighted": float(geodesy.weighted_percentile(c_all, w_all, 50)[0]),
            }
            del c_all, w_all
            # pass 3: priority zones
            zprof = dict(prof)
            zprof.update(dtype="uint8", nodata=0, predictor=2)
            with rasterio.open(d / "cstar.tif") as cs_src, rasterio.open(d / "priority_zone.tif", "w", **zprof) as zdst:
                for r0, r1 in _strips(H_, W_):
                    win = Window(0, r0, W_, r1 - r0)
                    c = cs_src.read(1, window=win)
                    z = np.zeros(c.shape, dtype=np.uint8)
                    with np.errstate(invalid="ignore"):
                        for level, key in enumerate(sorted(thr, key=lambda k: -int(k[3:])), start=1):    # widest zone first
                            z[c >= thr[key]] = level
                    zdst.write(z, 1, window=win)
        finally:
            for ds in list(srcs.values()) + [favail, dom]:
                ds.close()
        # D-15: with a single normalization the ideal weighted value of each criterion is its AHP weight and the anti-ideal is 0
        ideal_check = {k: {"weight": wd[k], "pis": pis[i], "nis": nis[i],
                           "pis_is_weight": bool(abs(pis[i] - wd[k]) < 1e-4), "nis_is_zero": bool(abs(nis[i]) < 1e-4)}
                       for i, k in enumerate(CRITERIA)}
        out["techs"][t] = {
            "weights": wd, "consistency_ratio": cr, "n_per_criterion": cfg["n_per_criterion"], "domain_pixels": n_dom,
            "ideal_check": ideal_check, "threshold_cstar": thr, "zone_available_km2": zone_area, "available_weight_km2": avail_total,
            "nonfinite_cstar": bad, **stats, "elapsed_s": time.time() - t0,
        }
        log(f"   {ctx.iso} {t}: CR {cr:.4f}, C* [{stats['c_min']:.3f}, {stats['c_max']:.3f}], top25 threshold {thr['top25']:.3f}, "
            f"PIS {[round(x, 3) for x in pis]} NIS {[round(x, 3) for x in nis]} ({time.time() - t0:.0f}s)")
    return out


def render_maps(ctx: Ctx, fig_dir: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig_dir.mkdir(parents=True, exist_ok=True)
    g = ctx.grid
    for t in TECHS:
        for name, label, cmap, vmax in (("cstar", "TOPSIS closeness C*", "viridis", 1.0),
                                        ("priority_zone", "priority zone (1 widest share ... 3 narrowest, D-40)", "YlOrRd", 3.0)):
            f = ctx.crit_dir / t / f"{name}.tif"
            if not f.is_file():
                continue
            with rasterio.open(f) as ds:
                k = max(1, int(np.ceil(ds.width / 1400)))
                arr = ds.read(1, out_shape=(ds.height // k, ds.width // k), resampling=rasterio.enums.Resampling.nearest).astype(np.float32)
            if name == "priority_zone":
                arr[arr == 0] = np.nan
            fig, ax = plt.subplots(figsize=(8, 6), dpi=110)
            ax.set_facecolor("#d9d9d9")
            im = ax.imshow(arr, cmap=cmap, vmin=0, vmax=vmax, extent=(g.west, g.east, g.south, g.north), aspect="auto")
            fig.colorbar(im, ax=ax, label=label)
            ax.set_title(f"{ctx.iso} {t}: {label} (deterministic, central parameters)", fontsize=9)
            ax.set_xlabel("longitude (deg E)" if g.lon_convention == "0..360" else "longitude (deg)")
            ax.set_ylabel("latitude (deg)")
            fig.tight_layout()
            fig.savefig(fig_dir / f"{ctx.iso}_{t}_{name}.png")
            plt.close(fig)


def main(argv=None) -> int:
    root = Path(__file__).resolve().parents[3]
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(root / "config" / "settings.yaml"))
    ap.add_argument("--countries", default="")
    ap.add_argument("--no-maps", action="store_true")
    a = ap.parse_args(argv)
    s = load_settings(Path(a.config))
    isos = [x for x in a.countries.split(",") if x] or [c.iso3 for c in s.countries]
    qc = s.data_dir("outputs") / "qc"
    for iso in isos:
        _say(f"== {iso}: suitability")
        ctx = Ctx(s, iso)
        r = suitability_country(ctx, root, s.suitability.priority_zone_shares)
        (qc / f"suitability_{iso}.json").write_text(json.dumps(r, indent=1, default=float), encoding="utf-8")
        if not a.no_maps:
            render_maps(ctx, s.data_dir("figures") / "c9")
    _say("DONE")
    return 0


if __name__ == "__main__":
    sys.exit(main())
