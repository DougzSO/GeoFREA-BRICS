"""Pure functions of the criteria (Commands 8 and 8c): resource, usable land cover, protected share, normalization,
available fraction (D-28, D-30) and the weighted Spearman correlation.
"""

from __future__ import annotations

from typing import Mapping, Optional, Sequence, Tuple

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


def usable_fraction(fractions: np.ndarray, codes: Sequence[int], usable: Mapping[int, float]) -> np.ndarray:
    """``f_landcover = sum(class fraction x usable fraction of the class)`` (D-30, D-32). ``fractions`` has shape
    ``(n_classes, H, W)``; NaN where the land cover has no data."""
    out = np.zeros(fractions.shape[1:], dtype=np.float32)
    for i, c in enumerate(codes):
        u = float(usable[c])
        if u != 0.0:
            out += np.nan_to_num(fractions[i], nan=0.0) * u
    out[np.isnan(fractions[0])] = np.nan
    return np.clip(out, 0.0, 1.0)


def protected_share(group_fractions: Mapping[str, np.ndarray], scenario: str,
                    groups: Sequence[str] | None = None) -> np.ndarray:
    """Share of a cell excluded as protected area (D-31). ``central``: every designated polygon (the sum of the
    group shares, which never overlap); ``permissive``: only ``groups`` (``config/protected_coverage.yaml``; the
    hard group, IUCN Ia, Ib, II, when not given). The ``restrictive`` scenario (all polygons plus a buffer) comes
    from a separate buffered raster, not from the group shares."""
    if scenario == "permissive":
        wanted = ["hard"] if groups is None else list(groups)
        unknown = [g for g in wanted if g not in group_fractions]
        if unknown or not wanted:
            raise ValueError(f"permissive scenario: unknown or empty group list {wanted}")
        tot = np.zeros(group_fractions[wanted[0]].shape, dtype=np.float32)
        for g in wanted:
            tot += group_fractions[g]
        return np.clip(tot, 0.0, 1.0).astype(np.float32)
    if scenario == "central":
        tot = np.zeros(next(iter(group_fractions.values())).shape, dtype=np.float32)
        for f in group_fractions.values():
            tot += f
        return np.clip(tot, 0.0, 1.0)
    raise ValueError(f"no group-share rule for scenario '{scenario}'")


def indicative_gate(computed_pct: float, official: Mapping[str, float | None], label: str,
                    blocked: Mapping[str, str] | None = None, computed_with_oecm_pct: float | None = None,
                    official_with_oecm: float | None = None) -> dict:
    """Indicative gate of D-66 (o): the difference, in percentage points, between the computed terrestrial
    protected-area cover and the official value of each level (low, central, high). It labels the comparison
    (``label``) and **never fails or blocks**: there is no tolerance and no exception. A level without an official
    value is ``not_evaluable`` (not a pass); a level in ``blocked`` is ``blocked`` with its reason and is not
    compared (China high, OQ-42). The figure with OECMs is shown beside it when both values are given."""
    blocked = dict(blocked or {})
    levels: dict = {}
    for level, value in official.items():
        if level in blocked:
            levels[level] = {"state": "blocked", "reason": blocked[level]}
        elif value is None:
            levels[level] = {"state": "not_evaluable"}
        else:
            levels[level] = {"official_pct": float(value), "diff_pp": float(computed_pct) - float(value)}
    evaluated = official.get("central") is not None and "central" not in blocked
    with_oecm = None
    if computed_with_oecm_pct is not None and official_with_oecm is not None:
        with_oecm = {"computed_pct": float(computed_with_oecm_pct), "official_pct": float(official_with_oecm),
                     "diff_pp": float(computed_with_oecm_pct) - float(official_with_oecm)}
    return {"state": "indicative" if evaluated else "not_evaluable", "label": label, "blocks_pipeline": False,
            "computed_pct": float(computed_pct), "levels": levels, "with_oecm": with_oecm}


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


def resource_pass(cf: np.ndarray, cf_min: float) -> np.ndarray:
    """1 where the annual capacity factor reaches the minimum (D-41), 0 below it, NaN where the CF is missing."""
    out = (cf >= cf_min).astype(np.float32)
    out[~np.isfinite(cf)] = np.nan
    return out


def available_fraction(f_lc: np.ndarray, f_protected: np.ndarray, f_slope: np.ndarray, f_water: np.ndarray,
                       f_resource: Optional[np.ndarray] = None) -> np.ndarray:
    """``f_avail = f_landcover x (1 - f_protected) x f_slope<=limit x (1 - f_water) x f_resource`` (D-28, D-30, D-31, D-33,
    D-41); ``f_resource`` is the 0/1 minimum-CF filter. NaN if any factor is NaN."""
    out = f_lc * (1.0 - f_protected) * f_slope * (1.0 - f_water)
    if f_resource is not None:
        out = out * f_resource
    return out.astype(np.float32)


def technical_capacity_gw(available_km2: float, rho_mw_km2: float, technology: str, usable_params: Mapping[str, object], final: bool = False) -> float:
    """Technical capacity ``Cap = A x f_avail x rho`` in GW from the available area (D-30, D-37, D-38).

    In final mode capacity is refused while any usable fraction or the minimum-CF threshold (``usable_params``, D-38, D-41) of the
    technology is still OPEN (no source): a draft number must never reach a report.
    """
    if final:
        open_ = sorted(k for k, p in usable_params.items() if getattr(p, "status", "OK") == "OPEN")
        if open_:
            raise ValueError(f"capacity of {technology} is blocked in final mode: usable fractions still OPEN: {', '.join(open_)}")
    return float(available_km2) * float(rho_mw_km2) / 1000.0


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
