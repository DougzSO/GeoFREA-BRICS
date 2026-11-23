"""Pure functions of the criteria (Command 8): resource, land cover, protected areas, proximity, normalization,
available fraction (D-28) and the weighted Spearman correlation.
"""

from __future__ import annotations

from typing import Dict, Mapping, Sequence, Tuple

import numpy as np

from gfb.core import geodesy

# IEC 61400-1 reference annual mean wind speeds (m/s) of the classes I, II and III (D-21).
IEC_REFERENCE_SPEED_MS: Tuple[float, float, float] = (10.0, 8.5, 7.5)


def solar_cf(pvout_kwh_kwp_day: np.ndarray) -> np.ndarray:
    """Solar capacity factor, DC basis (D-07 correction): PVOUT [kWh/kWp/day] / 24."""
    return (pvout_kwh_kwp_day / 24.0).astype(np.float32)


def iec_class_index(speed_ms: np.ndarray) -> np.ndarray:
    """IEC class (0 = I, 1 = II, 2 = III) by the local mean wind speed at 100 m (D-21): the class whose reference
    speed is the lowest that is not below the local speed; class III below 7.5 m/s and class I above 10 m/s.
    NaN speed gives -1."""
    v = np.asarray(speed_ms, dtype=np.float32)
    idx = np.full(v.shape, -1, dtype=np.int8)
    ok = np.isfinite(v)
    cls = np.where(v <= IEC_REFERENCE_SPEED_MS[2], 2, np.where(v <= IEC_REFERENCE_SPEED_MS[1], 1, 0)).astype(np.int8)
    idx[ok] = cls[ok]
    return idx


def wind_cf_by_class(speed_ms: np.ndarray, cf1: np.ndarray, cf2: np.ndarray, cf3: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """Capacity factor of the IEC class chosen per pixel (D-21) and the class index. NaN where the speed or the
    chosen class's capacity factor is missing."""
    idx = iec_class_index(speed_ms)
    out = np.full(idx.shape, np.nan, dtype=np.float32)
    for k, cf in enumerate((cf1, cf2, cf3)):
        m = idx == k
        out[m] = cf[m]
    return out, idx


def landcover_score(fractions: np.ndarray, codes: Sequence[int], scores: Mapping[int, float]) -> np.ndarray:
    """``sum(fraction x class score)`` (D-28). ``fractions`` has shape ``(n_classes, H, W)``."""
    out = np.zeros(fractions.shape[1:], dtype=np.float32)
    for i, c in enumerate(codes):
        s = float(scores[c])
        if s != 0.0:
            out += np.nan_to_num(fractions[i], nan=0.0) * s
    out[np.isnan(fractions[0])] = np.nan
    return out


def landcover_compatible_fraction(fractions: np.ndarray, codes: Sequence[int], scores: Mapping[int, float]) -> np.ndarray:
    """Share of the cell in classes whose score is above 0 (``f_lc_compatible``)."""
    out = np.zeros(fractions.shape[1:], dtype=np.float32)
    for i, c in enumerate(codes):
        if float(scores[c]) > 0.0:
            out += np.nan_to_num(fractions[i], nan=0.0)
    out[np.isnan(fractions[0])] = np.nan
    return np.clip(out, 0.0, 1.0)


def protected_score(group_fractions: Mapping[str, np.ndarray], group_scores: Mapping[str, float]) -> np.ndarray:
    """Protected-areas criterion: ``1 - sum(f_group x (1 - score_group))``. Hard groups have score 0, the free
    area has score 1. ``group_fractions`` maps a group name to its share of the cell."""
    out = np.ones(next(iter(group_fractions.values())).shape, dtype=np.float32)
    for g, f in group_fractions.items():
        out -= f * (1.0 - float(group_scores[g]))
    return np.clip(out, 0.0, 1.0)


def proximity_score(dist_km: np.ndarray, max_km: float) -> np.ndarray:
    """Linear decay ``max(0, 1 - d / d_max)`` (source A)."""
    return np.clip(1.0 - dist_km / max_km, 0.0, 1.0).astype(np.float32)


def normalize_p5_p95(raw: np.ndarray, weights: np.ndarray, domain: np.ndarray) -> Tuple[np.ndarray, Tuple[float, float]]:
    """Rescale to [0, 1] with the area-weighted P5 and P95 of ``raw`` inside ``domain`` (D-15, D-16); values
    outside are clipped. Returns the rescaled raster (NaN where ``raw`` is NaN) and ``(p5, p95)``. A degenerate
    range (p95 == p5) gives 0.5 inside the domain and is reported by the caller through the returned limits."""
    v = raw[domain & np.isfinite(raw)]
    w = weights[domain & np.isfinite(raw)]
    lo, hi = (float(x) for x in geodesy.weighted_percentile(v, w, [5.0, 95.0]))
    if hi > lo:
        out = np.clip((raw - lo) / (hi - lo), 0.0, 1.0).astype(np.float32)
    else:
        out = np.where(np.isfinite(raw), 0.5, np.nan).astype(np.float32)
    return out, (lo, hi)


def available_fraction(f_lc: np.ndarray, f_hard_iucn: np.ndarray, f_slope: np.ndarray, f_water: np.ndarray) -> np.ndarray:
    """``f_avail = f_lc_compatible x (1 - f_IUCN_Ia/Ib/II) x f_slope<=limit x (1 - f_water)`` (D-28). NaN if any
    factor is NaN."""
    return (f_lc * (1.0 - f_hard_iucn) * f_slope * (1.0 - f_water)).astype(np.float32)


# ---------------------------------------------------------------------------------------------------------
# Weighted Spearman correlation on an area-weighted stratified sample
# ---------------------------------------------------------------------------------------------------------


def weighted_ranks(x: np.ndarray, w: np.ndarray) -> np.ndarray:
    """Mid-ranks in cumulative-weight units, scaled to [0, 1]: ties get the middle of their weight span."""
    order = np.argsort(x, kind="stable")
    xs, ws = x[order], w[order]
    cw = np.cumsum(ws)
    total = cw[-1]
    # tie groups
    new = np.empty(xs.size, dtype=bool)
    new[0] = True
    new[1:] = xs[1:] != xs[:-1]
    gid = np.cumsum(new) - 1
    g_end = np.zeros(gid[-1] + 1)
    g_start = np.zeros(gid[-1] + 1)
    np.maximum.at(g_end, gid, cw)
    first = np.flatnonzero(new)
    g_start = np.where(first > 0, cw[np.maximum(first - 1, 0)], 0.0)
    mid = (g_start + g_end) / 2.0
    r = np.empty(x.size)
    r[order] = mid[gid] / total
    return r


def weighted_spearman(data: np.ndarray, w: np.ndarray) -> np.ndarray:
    """Weighted Spearman matrix of the columns of ``data`` (rows = pixels, weights ``w`` = areas): the weighted
    Pearson correlation of the weighted mid-ranks. Constant columns give NaN."""
    ranks = np.column_stack([weighted_ranks(data[:, j], w) for j in range(data.shape[1])])
    wn = w / w.sum()
    mu = wn @ ranks
    xc = ranks - mu
    cov = (xc * wn[:, None]).T @ xc
    sd = np.sqrt(np.diag(cov))
    with np.errstate(invalid="ignore", divide="ignore"):
        return cov / np.outer(sd, sd)


def stratified_sample(lat: np.ndarray, area: np.ndarray, n: int, rng: np.random.Generator, strata: int = 10) -> Tuple[np.ndarray, np.ndarray]:
    """Stratified uniform sample of about ``n`` pixels: ``strata`` latitude bands of equal total area, ``n / strata``
    pixels drawn uniformly without replacement in each. Returns ``(indices, weights)`` where the weight of a drawn
    pixel is its area times the number of pixels of its band it stands for, so that the weighted statistics of the
    sample estimate the area-weighted statistics of the whole domain (no double weighting)."""
    if lat.size <= n:
        return np.arange(lat.size), area.astype(np.float64)
    order = np.argsort(lat, kind="stable")
    cw = np.cumsum(area[order])
    band = np.minimum((cw / cw[-1] * strata).astype(int), strata - 1)
    idx, wts = [], []
    per = max(1, n // strata)
    for b in range(strata):
        members = order[band == b]
        if members.size == 0:
            continue
        k = min(per, members.size)
        sel = members[rng.choice(members.size, size=k, replace=False)]
        idx.append(sel)
        wts.append(area[sel].astype(np.float64) * (members.size / k))
    return np.concatenate(idx), np.concatenate(wts)
