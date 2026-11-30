"""Command 10: weight uncertainty and probabilistic priority zones (R2.7, D-12, D-40).

``python -m gfb.suitability.uncertainty [--countries ZAF,BRA] [--technologies solar_pv,wind_onshore] [--no-maps]``

Weights: for every pair i < j of ``config/ahp/<tech>.yaml`` the log-ratio is drawn uniform between the P10 and P90 limits of the studies,
reciprocity is imposed and matrices with CR > 0.10 are rejected (acceptance rate recorded). The stream comes from D-17
(country x technology x ``ahp_perturbation``). The criteria rescaled by Command 8 are read once; every realization only changes the
weights and the distances. With a single normalization the ideal weighted value of a criterion is its weight times the national maximum of the oriented criterion and the anti-ideal its weight times the minimum (D-15); the extremes are recorded.

Zones: in every realization the top shares of the available area (``settings.yaml`` ``suitability.priority_zone_shares``, D-40) are the pixels whose
C* reaches the area-weighted quantile (area weight ``A x f_avail``), resolved on a histogram of ``cstar_hist_bins`` bins. N grows by batches until the mean
energy in the headline zone changes less than the tolerance between N/2 and N. Outputs per country and technology: ``p_top<share>.tif``,
``cstar_p05|median|p95.tif`` beside the criteria, and ``outputs/qc/uncertainty_<ISO>.json``.

Capacity in a zone uses the central power density; the zone area is a fixed share of the available area, so the realizations differ in energy
(TWh/yr = sum A f_avail rho CF x 8760 h) and in which pixels are chosen. The parametric uncertainty (rho, fractions, slope, buffers) belongs to Command 11.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import rasterio
import yaml
from rasterio.windows import Window

from gfb.core.config import load_parameters, load_settings
from gfb.core.rng import RunRng, write_rng_manifest
from gfb.criteria.run import TECHS, Ctx
from gfb.suitability import core as S
from gfb.suitability.run import COST, CRITERIA, FILES, _strips

HOURS_PER_YEAR = 8760.0


def _say(msg: str) -> None:
    print(msg, flush=True)


def load_domain(ctx: Ctx, tech: str) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Domain pixels in row-major order: oriented criteria ``x`` (n, 4) float32, area weight ``W = A x f_avail`` (n,) and annual CF (n,)."""
    d = ctx.crit_dir / tech
    H_, W_ = ctx.grid.shape
    srcs = {k: rasterio.open(d / f) for k, f in FILES.items()}
    cfd, favail, dom = rasterio.open(d / "resource_raw.tif"), rasterio.open(d / "f_avail.tif"), rasterio.open(d / "domain.tif")
    xs, ws, cfs = [], [], []
    try:
        for r0, r1 in _strips(H_, W_):
            win = Window(0, r0, W_, r1 - r0)
            m = dom.read(1, window=win).astype(bool)
            if not m.any():
                continue
            cols = []
            for k in CRITERIA:
                v = srcs[k].read(1, window=win)[m]
                cols.append((1.0 - v) if COST[k] else v)
            xs.append(np.column_stack(cols).astype(np.float32))
            area = ctx.row_area[r0:r1, None] * np.ones((1, W_), np.float32)
            ws.append((area * favail.read(1, window=win))[m].astype(np.float32))
            cfs.append(cfd.read(1, window=win)[m].astype(np.float32))
    finally:
        for ds in list(srcs.values()) + [cfd, favail, dom]:
            ds.close()
    x, w, cf = np.concatenate(xs), np.concatenate(ws), np.concatenate(cfs)
    if not (np.all(np.isfinite(x)) and np.all(np.isfinite(cf)) and np.all(w > 0)):
        raise ValueError(f"{ctx.iso} {tech}: non-finite criteria or non-positive weight inside the domain")
    if x.min() < 0 or x.max() > 1:
        raise ValueError(f"{ctx.iso} {tech}: oriented criteria outside [0, 1]")
    return x, w, cf


def _blocks(n: int, size: int):
    for a in range(0, n, size):
        yield slice(a, min(n, a + size))


def zone_histograms(x: np.ndarray, w: np.ndarray, cf: np.ndarray, w2: np.ndarray, nb: int, block: int,
                    xmax: np.ndarray, xmin: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """Area and CF-weighted area histograms of C* (rows = realizations) over the domain."""
    B = w2.shape[0]
    hA, hE = np.zeros((B, nb)), np.zeros((B, nb))
    for sl in _blocks(x.shape[0], block):
        c = S.closeness_batch(x[sl], w2, xmax, xmin)
        b = np.minimum((c * nb).astype(np.int32), nb - 1)
        wa = w[sl].astype(np.float64)
        we = wa * cf[sl]
        for j in range(B):
            hA[j] += np.bincount(b[:, j], weights=wa, minlength=nb)
            hE[j] += np.bincount(b[:, j], weights=we, minlength=nb)
    return hA, hE


def zone_cut(hA: np.ndarray, hE: np.ndarray, shares: List[float]) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Per realization and share: the lowest bin inside the zone (top area share), the zone area and the CF-weighted zone area."""
    nb = hA.shape[1]
    cumA = np.cumsum(hA[:, ::-1], axis=1)
    cumE = np.cumsum(hE[:, ::-1], axis=1)
    total = cumA[:, -1]
    cut = np.zeros((hA.shape[0], len(shares)), dtype=np.int32)
    area = np.zeros_like(cut, dtype=np.float64)
    en = np.zeros_like(area)
    for k, sh in enumerate(shares):
        pos = np.array([int(np.searchsorted(cumA[j], sh * total[j], side="left")) for j in range(hA.shape[0])])
        pos = np.minimum(pos, nb - 1)
        cut[:, k] = nb - 1 - pos
        area[:, k] = cumA[np.arange(hA.shape[0]), pos]
        en[:, k] = cumE[np.arange(hA.shape[0]), pos]
    return cut, area, en


def _q(v: np.ndarray) -> Dict[str, float]:
    return {"p05": float(np.percentile(v, 5)), "median": float(np.percentile(v, 50)), "p95": float(np.percentile(v, 95))}


def uncertainty_tech(ctx: Ctx, tech: str, root: Path, settings, rho_mw_km2: float, rng: RunRng, log=_say) -> Dict[str, object]:
    t0 = time.time()
    cfg = yaml.safe_load((root / "config" / "ahp" / f"{tech}.yaml").read_text(encoding="utf-8"))
    p10, p90 = np.array(cfg["p10_matrix"], dtype=np.float64), np.array(cfg["p90_matrix"], dtype=np.float64)
    pert = settings.suitability.perturbation
    shares = list(settings.suitability.priority_zone_shares)
    head = int(np.argmin([abs(s - pert.convergence_share) for s in shares]))
    nb = pert.cstar_hist_bins
    x, w, cf = load_domain(ctx, tech)
    n = x.shape[0]
    xmax, xmin = x.max(axis=0).astype(np.float32), x.min(axis=0).astype(np.float32)      # national ideal and anti-ideal (D-15)
    total_w = float(w.sum(dtype=np.float64))
    log(f"   {ctx.iso} {tech}: {n:,} domain pixels, available {total_w:,.0f} km2 (loaded {time.time() - t0:.0f}s)")
    gen = rng.stream(ctx.iso, tech, "ahp_perturbation")
    wts: List[np.ndarray] = []
    stats = {"proposed": 0, "accepted": 0}
    cuts, areas, ens, history, hits = [], [], [], [], 0
    t1 = time.time()
    while True:
        wb, st = S.sample_pairwise_weights(gen, p10, p90, pert.batch)
        stats["proposed"] += st["proposed"]
        stats["accepted"] += st["accepted"]
        hA, hE = zone_histograms(x, w, cf, wb ** 2, nb, pert.block_pixels, xmax, xmin)
        c_, a_, e_ = zone_cut(hA, hE, shares)
        wts.append(wb), cuts.append(c_), areas.append(a_), ens.append(e_)
        N = sum(len(a) for a in wts)
        E = np.concatenate(ens)[:, head] * rho_mw_km2 * HOURS_PER_YEAR / 1e6      # TWh/yr in the headline zone
        half = float(E[: N // 2].mean()) if N >= 2 else float("nan")
        full = float(E.mean())
        rel = abs(full - half) / full
        history.append({"N": N, "mean_TWh_half": half, "mean_TWh_full": full, "rel_change": rel, "elapsed_s": time.time() - t1})
        log(f"      N={N}: headline-zone energy {full:,.1f} TWh/yr, change N/2 -> N {rel:.4%} ({time.time() - t1:.0f}s, {(time.time() - t1) / N:.2f} s/realization)")
        hits = hits + 1 if (N >= pert.min_realizations and rel < pert.convergence_tol) else 0
        if hits >= pert.convergence_hits:
            converged = True
            break
        if N >= pert.max_realizations:
            converged = False
            break
    W2 = np.concatenate(wts) ** 2
    cut = np.concatenate(cuts)
    area = np.concatenate(areas)
    en = np.concatenate(ens)
    # pass B: per-pixel probabilities and C* quantiles
    counts = np.zeros((n, len(shares)), dtype=np.uint16)
    half_counts = np.zeros(n, dtype=np.uint16)         # headline zone, first half of the realizations (split-half check)
    n_half = W2.shape[0] // 2
    qs = np.zeros((3, n), dtype=np.float32)
    for sl in _blocks(n, max(1000, pert.block_pixels // 4)):
        c = S.closeness_batch(x[sl], W2, xmax, xmin)
        b = np.minimum((c * nb).astype(np.int32), nb - 1)
        for k in range(len(shares)):
            inz = b >= cut[:, k][None, :]
            counts[sl, k] = inz.sum(axis=1)
            if k == head:
                half_counts[sl] = inz[:, :n_half].sum(axis=1)
        qs[:, sl] = np.percentile(c, [5, 50, 95], axis=1)
    N = W2.shape[0]
    prob = counts.astype(np.float32) / N
    p_a = half_counts.astype(np.float32) / n_half
    p_b = (counts[:, head] - half_counts).astype(np.float32) / (N - n_half)
    stable_a, stable_b = p_a >= pert.stable_probability, p_b >= pert.stable_probability
    split_half = {
        "headline_zone": f"top{int(round(shares[head] * 100))}", "n_first": n_half, "n_second": N - n_half,
        "mean_abs_diff_P_area_weighted": float((np.abs(p_a - p_b) * w).sum(dtype=np.float64) / total_w),
        "max_abs_diff_P": float(np.abs(p_a - p_b).max()),
        "stable_area_first_km2": float(w[stable_a].sum(dtype=np.float64)), "stable_area_second_km2": float(w[stable_b].sum(dtype=np.float64)),
    }
    rep: Dict[str, object] = {
        "n_domain_pixels": n, "available_km2": total_w, "n_realizations": N, "converged": converged, "convergence_history": history,
        "ahp_matrices_proposed": stats["proposed"], "ahp_matrices_accepted": stats["accepted"], "acceptance_rate": stats["accepted"] / stats["proposed"],
        "weights": {k: _q(np.sqrt(W2[:, j])) for j, k in enumerate(CRITERIA)},
        "split_half_check": split_half, "oriented_criteria_extremes": {k: {"min": float(xmin[j]), "max": float(xmax[j])} for j, k in enumerate(CRITERIA)}, "rho_mw_km2_central": rho_mw_km2, "zones": {}, "seconds_per_realization": (time.time() - t1) / N,
    }
    for k, sh in enumerate(shares):
        name = f"top{int(round(sh * 100))}"
        E = en[:, k] * rho_mw_km2 * HOURS_PER_YEAR / 1e6
        stable = prob[:, k] >= pert.stable_probability
        rep["zones"][name] = {
            "share": sh, "area_km2": _q(area[:, k]), "capacity_gw_central_rho": _q(area[:, k] * rho_mw_km2 / 1000.0), "energy_twh_yr_central_rho": _q(E),
            "stable_area_km2": float(w[stable].sum(dtype=np.float64)), "stable_share_of_zone": float(w[stable].sum(dtype=np.float64) / np.median(area[:, k])),
            "stable_capacity_gw_central_rho": float(w[stable].sum(dtype=np.float64) * rho_mw_km2 / 1000.0),
            "stable_energy_twh_yr_central_rho": float((w[stable].astype(np.float64) * cf[stable]).sum() * rho_mw_km2 * HOURS_PER_YEAR / 1e6),
            "pixels_ever_in_zone_km2": float(w[counts[:, k] > 0].sum(dtype=np.float64)),
        }
    # write rasters
    d = ctx.crit_dir / tech
    H_, W_ = ctx.grid.shape
    prof = dict(driver="GTiff", height=H_, width=W_, count=1, dtype="float32", crs="EPSG:4326", transform=ctx.grid.transform, nodata=np.nan,
                compress="deflate", predictor=3, tiled=True, blockxsize=256, blockysize=256, BIGTIFF="IF_SAFER")
    outs = {f"p_top{int(round(sh * 100))}": prob[:, k] for k, sh in enumerate(shares)}
    outs.update({"cstar_p05": qs[0], "cstar_median": qs[1], "cstar_p95": qs[2]})
    dsts = {name: rasterio.open(d / f"{name}.tif", "w", **prof) for name in outs}
    try:
        with rasterio.open(d / "domain.tif") as dom:
            off = 0
            for r0, r1 in _strips(H_, W_):
                win = Window(0, r0, W_, r1 - r0)
                m = dom.read(1, window=win).astype(bool)
                k_ = int(m.sum())
                for name, vec in outs.items():
                    a = np.full(m.shape, np.nan, dtype=np.float32)
                    a[m] = vec[off:off + k_]
                    dsts[name].write(a, 1, window=win)
                off += k_
        if off != n:
            raise ValueError(f"{ctx.iso} {tech}: wrote {off} domain pixels to the rasters, expected {n}")
    finally:
        for ds in dsts.values():
            ds.close()
    rep["elapsed_s"] = time.time() - t0
    z = rep["zones"][f"top{int(round(shares[head] * 100))}"]
    log(f"   {ctx.iso} {tech}: N={N} ({'converged' if converged else 'NOT converged'}), acceptance {rep['acceptance_rate']:.1%}, top{int(round(shares[head] * 100))} "
        f"{z['capacity_gw_central_rho']['median']:,.0f} GW, {z['energy_twh_yr_central_rho']['median']:,.0f} TWh/yr "
        f"(P5-P95 {z['energy_twh_yr_central_rho']['p05']:,.0f}-{z['energy_twh_yr_central_rho']['p95']:,.0f}); stable area {z['stable_area_km2']:,.0f} km2 ({time.time() - t0:.0f}s)")
    return rep


def render_maps(ctx: Ctx, tech: str, fig_dir: Path, head: str) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig_dir.mkdir(parents=True, exist_ok=True)
    g = ctx.grid
    for name, label in ((head, f"P(pixel in the {head.replace('p_top', 'top ')}% zone)"), ("cstar_median", "median C* over weight realizations")):
        f = ctx.crit_dir / tech / f"{name}.tif"
        with rasterio.open(f) as ds:
            k = max(1, int(np.ceil(ds.width / 1400)))
            arr = ds.read(1, out_shape=(ds.height // k, ds.width // k), resampling=rasterio.enums.Resampling.nearest)
        fig, ax = plt.subplots(figsize=(8, 6), dpi=110)
        ax.set_facecolor("#d9d9d9")
        im = ax.imshow(arr, cmap="viridis", vmin=0, vmax=1, extent=(g.west, g.east, g.south, g.north), aspect="auto")
        fig.colorbar(im, ax=ax, label=label)
        ax.set_title(f"{ctx.iso} {tech}: {label}", fontsize=9)
        ax.set_xlabel("longitude (deg E)" if g.lon_convention == "0..360" else "longitude (deg)")
        ax.set_ylabel("latitude (deg)")
        fig.tight_layout()
        fig.savefig(fig_dir / f"{ctx.iso}_{tech}_{name}.png")
        plt.close(fig)


def main(argv=None) -> int:
    root = Path(__file__).resolve().parents[3]
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(root / "config" / "settings.yaml"))
    ap.add_argument("--parameters", default=str(root / "config" / "parameters.yaml"))
    ap.add_argument("--countries", default="")
    ap.add_argument("--technologies", default="")
    ap.add_argument("--no-maps", action="store_true")
    a = ap.parse_args(argv)
    s = load_settings(Path(a.config))
    params, _ = load_parameters(Path(a.parameters))
    isos = [x for x in a.countries.split(",") if x] or [c.iso3 for c in s.countries]
    techs = [x for x in a.technologies.split(",") if x] or list(TECHS)
    qc = s.data_dir("outputs") / "qc"
    rng = RunRng(s.rng.root_seed)
    shares = s.suitability.priority_zone_shares
    head = f"p_top{int(round(min(shares, key=lambda v: abs(v - s.suitability.perturbation.convergence_share)) * 100))}"
    for iso in isos:
        _say(f"== {iso}: weight uncertainty")
        ctx = Ctx(s, iso)
        out = {"country": iso, "techs": {}}
        for t in techs:
            out["techs"][t] = uncertainty_tech(ctx, t, root, s, float(params[f"power_density.{t}"].central), rng, _say)
            if not a.no_maps:
                render_maps(ctx, t, s.data_dir("figures") / "c10", head)
        (qc / f"uncertainty_{iso}.json").write_text(json.dumps(out, indent=1, default=float), encoding="utf-8")
    write_rng_manifest(qc / "uncertainty_rng_manifest.json", rng.manifest())
    _say("DONE")
    return 0


if __name__ == "__main__":
    sys.exit(main())
