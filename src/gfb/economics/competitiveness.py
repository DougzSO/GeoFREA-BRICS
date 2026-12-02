"""Command 13: competitiveness of solar PV and onshore wind against the fossil benchmarks and thermal screening (D-45, D-47, D-48, D-49).

``python -m gfb.economics.competitiveness [--countries ZAF] [--level a|b|both] [--no-maps]``

Joint uncertainty (D-49). The draws of Command 11 (usable fractions, protection scenario, water buffer, slope limit, power density, minimum CF; the same D-17 stream
``parametric_mc_<distribution>``, hence the same draws as Command 11) are paired by index with the draws of Command 12 (``lcoe_<distribution>``: CAPEX, O&M, WACC, life,
spur line, POI) and with the draws of the benchmarks (``competitiveness_<distribution>``: fossil LCOE, fuel prices, efficiencies, O&M). For a draw the available area by
CF bin comes from the tables of Command 11; the distribution of the distance to the grid inside each CF bin is fixed at the central parameters (declared approximation):
``w[b, d] = J[b, d] x A_draw[b] / A_central[b]``, with ``J`` the joint table at the lowest minimum CF.

Level (a): capacity (GW) and energy (TWh/yr) with ``LCOE <= capture rate x B``, ``B`` the cheaper of the new-build coal and gas LCOE of the country (not restrictive, D-48).
D-58: ``level_a`` uses the base LCOE (without the carbon column of IEA and NEA 2020); ``level_a_with_carbon`` repeats it with that column, on the same draws (sensitivity).
Level (b), the restrictive level, the headline: for every operating GEM thermal unit of at least ``min_unit_mw``, the annual generation is the capacity times the
mean capacity factor of the fossil fleet (Ember); for a radius ``r`` the renewable energy of the coarse cells whose centre is within ``r`` and whose LCOE is at most
``capture rate x SRMC`` of the unit; the unit is replaceable in energy when that energy covers its generation; greedy allocation by decreasing SRMC, energy used leaves the
stock (no double counting). Solar and wind are screened separately (they would compete for the same land).
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

from gfb.core import restrictive as RS
from gfb.core.config import load_parameters, load_settings
from gfb.core.rng import RunRng, write_rng_manifest
from gfb.criteria.run import TECHS, Ctx
from gfb.economics import joint as J
from gfb.economics import lcoe as E
from gfb.economics.activate import norm_tech
from gfb.economics.propose import FUELS
from gfb.io.layers import load_gem
from gfb.potential import mc as MC
from gfb.potential import tables as T


class CompetitivenessError(Exception):
    pass


def _say(msg: str) -> None:
    print(msg, flush=True)


# ---------------------------------------------------------------------------------------------------------------------------------------------
# parameters and draws
# ---------------------------------------------------------------------------------------------------------------------------------------------

COAL_CLASSES = ("subcritical", "supercritical", "ultra_supercritical", "igcc", "unknown")
GAS_CLASSES = ("combined_cycle", "iccc", "gas_turbine", "steam_turbine", "internal_combustion", "unknown")
CLASSES = {"coal": COAL_CLASSES, "gas": GAS_CLASSES}


def benchmark_ranges(ep, iso: str) -> dict[str, tuple[float, float, float]]:
    def r(name):
        p = ep[name]
        return float(p.low), float(p.central), float(p.high)
    out = {"lcoe_coal": r(f"economics.fossil_lcoe_usd_mwh.{iso}.coal"), "lcoe_gas": r(f"economics.fossil_lcoe_usd_mwh.{iso}.gas"),
           "price_coal": r(f"economics.fuel_price.coal_usd_per_t.{iso}"), "price_gas": r(f"economics.fuel_price.gas_usd_per_mmbtu.{iso}"),
           "om_coal": r("economics.thermal_om_usd_per_mwh.coal"), "om_gas": r("economics.thermal_om_usd_per_mwh.gas"), "vshare": r("economics.thermal_om_variable_share")}
    for f in FUELS:
        for c in CLASSES[f]:
            out[f"eff_{f}.{c}"] = r(f"economics.efficiency.{f}.{c}")
    return out


def draw_benchmarks(gen: np.random.Generator, dist: str, ranges: dict[str, tuple], n: int) -> dict[str, np.ndarray]:
    d = {k: MC._draw(gen, dist, *v, n) for k, v in ranges.items()}
    d["cf_u"] = gen.uniform(0.0, 1.0, n)
    return d


def benchmark_ranges_with_carbon(ep, iso: str) -> dict[str, tuple[float, float, float]]:
    """D-58 sensitivity: the new-build fossil LCOE with the IEA and NEA 2020 carbon column. Same keys and order as the first keys of ``benchmark_ranges``.
    Kept apart from it: a new key there would move the stream and change level (b), C13b and C13c."""
    out = {}
    for f in FUELS:
        p = ep[f"economics.fossil_lcoe_with_carbon_usd_mwh.{iso}.{f}"]
        out[f"lcoe_{f}"] = (float(p.low), float(p.central), float(p.high))
    return out


def draw_with_carbon(gen: np.random.Generator, dist: str, ranges: dict[str, tuple], n: int) -> dict[str, np.ndarray]:
    """Paired draws of the sensitivity: ``gen`` is a fresh generator of the benchmark stream, so these keys take the same uniforms as in ``draw_benchmarks``."""
    return {k: MC._draw(gen, dist, *v, n) for k, v in ranges.items()}


def srmc_matrix(price_mmbtu: np.ndarray, eff: np.ndarray, vom: np.ndarray, c) -> np.ndarray:
    """USD/MWh: ``price x (kJ/MWh / kJ per MMBtu) / efficiency + variable O&M`` (arrays broadcast)."""
    return price_mmbtu * (c.kj_per_kwh * 1000.0 / c.kj_per_mmbtu) / eff + vom


def coal_price_per_mmbtu(usd_per_t: np.ndarray, c) -> np.ndarray:
    return usd_per_t / (c.coal_reference_kcal_per_kg * 1000.0 * c.kcal_it_to_kj / c.kj_per_mmbtu)


# ---------------------------------------------------------------------------------------------------------------------------------------------
# area by CF bin of a draw (tables of Command 11)
# ---------------------------------------------------------------------------------------------------------------------------------------------

def area_by_bin(tab: dict[str, np.ndarray], u: np.ndarray, p: np.ndarray, water_km: np.ndarray, slope_deg: np.ndarray) -> np.ndarray:
    """Available area (km2) by CF bin for N parameter sets, without the minimum-CF cut; same interpolation as ``gfb.potential.tables.evaluate``."""
    lim, wk = tab["limits"], tab["water_km"]
    N = u.shape[0]
    nb = tab["area"].shape[-1]
    ncls = tab["area"].shape[2]
    L1 = np.clip(np.searchsorted(lim, slope_deg, side="right"), 1, len(lim) - 1)
    L0 = L1 - 1
    tl = np.clip((slope_deg - lim[L0]) / (lim[L1] - lim[L0]), 0.0, 1.0)
    W1 = np.clip(np.searchsorted(wk, water_km, side="right"), 1, len(wk) - 1)
    W0 = W1 - 1
    tw = np.clip((water_km - wk[W0]) / (wk[W1] - wk[W0]), 0.0, 1.0)
    out = np.zeros((N, nb))
    cls = np.arange(ncls)[None, :]
    for wi, wwt in ((W0, 1 - tw), (W1, tw)):
        for li, lwt in ((L0, 1 - tl), (L1, tl)):
            a = tab["area"][p[:, None], wi[:, None], cls, li[:, None], :]               # (N, ncls, nb)
            out += (wwt * lwt)[:, None] * (u[:, :, None] * a).sum(axis=1)
    return out


def threshold_mask(theta: np.ndarray, step: float, nb: int) -> np.ndarray:
    """(N, nb) share of every CF bin kept by the minimum CF ``theta`` (linear inside the bin that holds it)."""
    j = np.clip((theta / step).astype(np.int64), 0, nb - 1)
    fj = np.clip(theta / step - j, 0.0, 1.0)
    b = np.arange(nb)[None, :]
    m = (b > j[:, None]).astype(np.float64)
    m[np.arange(len(j)), j] = 1.0 - fj
    return m


class Stock:
    """Joint table at the lowest minimum CF and its non-empty cells."""

    def __init__(self, joint: dict[str, np.ndarray]):
        area = joint["area"]
        self.nb, self.nd = area.shape
        self.step_cf, self.step_d = float(joint["cf_bin_step"]), float(joint["dist_step_km"])
        self.b, self.d = np.nonzero(area > 0)
        self.j = area[self.b, self.d]
        self.cf = (self.b + 0.5) * self.step_cf
        self.dist = (self.d + 0.5) * self.step_d
        self.rowsum = area.sum(axis=1)


def central_bin_area(tab, ranges) -> np.ndarray:
    u = np.array([[ranges[f"u{c}"][1] for c in MC.CODES]])
    return area_by_bin(tab, u, np.array([1]), np.array([ranges["water"][1]]), np.array([ranges["slope"][1]]))[0]


def draw_factors(tab, d: dict[str, np.ndarray], sl: slice, step: float, a_cen: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Per draw and CF bin: ``f = A_draw x mask / A_central`` (0 where the central area is zero) and the share of the area of the draw that has no central support."""
    A = area_by_bin(tab, d["u"][sl], d["p"][sl], d["water"][sl], d["slope"][sl])
    m = threshold_mask(d["theta"][sl], step, A.shape[1])
    Am = A * m
    support = a_cen > 0
    f = np.zeros_like(Am)
    f[:, support] = Am[:, support] / a_cen[support]
    lost = Am[:, ~support].sum(axis=1) / np.maximum(Am.sum(axis=1), 1e-300)
    return f, lost


# ---------------------------------------------------------------------------------------------------------------------------------------------
# level (a)
# ---------------------------------------------------------------------------------------------------------------------------------------------

def level_a(stock: Stock, f_fn, ec_draws, bench, rho, n: int, rates: list[float], chunk: int, hours: float) -> dict[str, np.ndarray]:
    """Capacity (GW) and energy (TWh/yr) with LCOE <= capture rate x B, B = the cheaper of the new-build coal and gas LCOE; also the technical totals."""
    gw = np.zeros((len(rates), n))
    twh = np.zeros((len(rates), n))
    tgw = np.zeros(n)
    ttwh = np.zeros(n)
    lost = np.zeros(n)
    B = np.minimum(bench["lcoe_coal"], bench["lcoe_gas"])
    for a in range(0, n, chunk):
        sl = slice(a, min(n, a + chunk))
        f, lo = f_fn(sl)
        w = stock.j[None, :] * f[:, stock.b]                                     # (nchunk, K) area km2
        L = E.lcoe_matrix({k: v[sl] for k, v in ec_draws.items()}, stock.cf, stock.dist)
        k_rho = rho[sl][:, None]
        cap = w * k_rho / 1000.0                                                 # GW of every cell
        ene = w * k_rho * stock.cf[None, :] * hours / 1e6                        # TWh/yr
        tgw[sl], ttwh[sl], lost[sl] = cap.sum(axis=1), ene.sum(axis=1), lo
        for ri, cr in enumerate(rates):
            keep = L <= (cr * B[sl])[:, None]
            gw[ri, sl] = (cap * keep).sum(axis=1)
            twh[ri, sl] = (ene * keep).sum(axis=1)
    return {"gw": gw, "twh": twh, "tech_gw": tgw, "tech_twh": ttwh, "lost_share": lost}


def summarize_level_a(r: dict[str, np.ndarray], rates: list[float], pcts: list[float]) -> dict[str, object]:
    a = {"technical_capacity_gw": E.summarize(r["tech_gw"], pcts), "technical_energy_twh_yr": E.summarize(r["tech_twh"], pcts), "unsupported_area_share_mean": float(r["lost_share"].mean()),
         "unsupported_area_share_p95": float(np.percentile(r["lost_share"], 95)), "by_capture_rate": {}}
    for ri, cr in enumerate(rates):
        a["by_capture_rate"][f"{cr:.2f}"] = {"capacity_gw": E.summarize(r["gw"][ri], pcts), "energy_twh_yr": E.summarize(r["twh"][ri], pcts),
                                             "capacity_share_of_technical": E.summarize(r["gw"][ri] / np.maximum(r["tech_gw"], 1e-12), pcts)}
    return a


# ---------------------------------------------------------------------------------------------------------------------------------------------
# level (b)
# ---------------------------------------------------------------------------------------------------------------------------------------------

def fossil_units(settings, iso: str):
    """Operating GEM coal and gas units of at least ``min_unit_mw`` with coordinates (DataFrame with fuel, tech class, capacity, lat, lon)."""
    gem = load_gem(settings).data
    d = gem[(gem["iso3"] == iso) & (gem["status"] == "operating")].dropna(subset=["capacity_mw", "latitude", "longitude"])
    coal = d[d["type"] == "coal"].assign(fuel_group="coal")
    gas = d[(d["type"] == "oil/gas") & d["fuel"].astype("string").str.contains("fossil gas", case=False, na=False)].assign(fuel_group="gas")
    import pandas as pd

    u = pd.concat([coal, gas], ignore_index=True)
    u = u[u["capacity_mw"] >= settings.competitiveness.min_unit_mw].copy()
    tech = u["technology"].astype("string").fillna("unknown").map(norm_tech)
    cls = [t if t in CLASSES[f] else "unknown" for t, f in zip(tech, u["fuel_group"], strict=True)]
    u["cls"] = cls
    return u.reset_index(drop=True)


def fleet_cf(settings, iso: str) -> dict[str, tuple[float, float, float]]:
    """Ember capacity factor of the fossil fleet of the country (generation / (capacity x 8.76)): (latest year, minimum, maximum) over the latest ``ember_years`` years."""
    import csv
    import gzip

    rows: dict[str, dict[int, tuple[float, float]]] = {"coal": {}, "gas": {}}
    with gzip.open(settings.data_dir("raw_new") / "ember" / "release_generation_yearly_global.csv.gz", "rt", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["ISO 3 code"] == iso and r["Electricity source"] in ("Coal", "Gas") and r["Capacity (GW)"] and r["Generation (TWh)"]:
                rows[r["Electricity source"].lower()][int(r["Year"])] = (float(r["Capacity (GW)"]), float(r["Generation (TWh)"]))
    out = {}
    for fuel, d in rows.items():
        if not d:
            raise CompetitivenessError(f"{iso}: no Ember capacity and generation for {fuel}")
        years = sorted(d)[-settings.competitiveness.ember_years:]
        cf = [d[y][1] / (d[y][0] * settings.competitiveness.constants.hours_per_year / 1000.0) for y in years]
        out[fuel] = (cf[-1], min(cf), max(cf))
    return out


def neighbours(cell_lat: np.ndarray, cell_lon: np.ndarray, u_lat: np.ndarray, u_lon: np.ndarray, r_km: float, earth_km: float) -> list[np.ndarray]:
    from scipy.spatial import cKDTree

    def xyz(lat, lon):
        la, lo = np.radians(lat), np.radians(lon)
        return np.column_stack([np.cos(la) * np.cos(lo), np.cos(la) * np.sin(lo), np.sin(la)])
    tree = cKDTree(xyz(cell_lat, cell_lon))
    chord = 2.0 * np.sin(r_km / (2.0 * earth_km))
    return [np.asarray(x, dtype=np.int64) for x in tree.query_ball_point(xyz(u_lat, u_lon), chord)]


def greedy_pass(C: np.ndarray, nbr: list[np.ndarray], order: np.ndarray, kbin: np.ndarray, gen: np.ndarray) -> np.ndarray:
    """Greedy allocation: units by decreasing SRMC (``order``); ``C`` (cells x LCOE bins) is the cumulative energy by LCOE bin and is consumed in place."""
    ok = np.zeros(len(order), dtype=bool)
    for u in order:
        k = kbin[u]
        cells = nbr[u]
        if k < 0 or cells.size == 0:
            continue
        col = C[cells, k]
        e = col.sum()
        g_u = gen[u]
        if e >= g_u:
            g = g_u / e
            C[cells, : k + 1] *= (1.0 - g)
            if k + 1 < C.shape[1]:
                C[cells, k + 1:] -= (col * g)[:, None]
            ok[u] = True
    return ok


def screen_units(settings, params, ep, iso: str, tech: str, tab, ranges, d11, ec, bench, rho, units, cfs, log=_say) -> dict[str, object]:
    cp = settings.competitiveness
    c = cp.constants
    nd_ = cp.n_draws_units
    cells = dict(np.load(J.cells_path(settings, iso, tech)))
    cid = cells["cell_i"].astype(np.int64) * 100000 + cells["cell_j"].astype(np.int64)
    ucid, inv = np.unique(cid, return_inverse=True)
    ci, cj = ucid // 100000, ucid % 100000
    cdeg = float(cells["cell_deg"])
    clat, clon = (ci + 0.5) * cdeg - 90.0, (cj + 0.5) * cdeg - 180.0
    cf_e = (cells["b"] + 0.5) * float(cells["cf_bin_step"])
    dist_e = (cells["d"] + 0.5) * float(cells["dist_step_km"])
    n_l = int(np.ceil(cp.lcoe_max_usd_mwh / cp.lcoe_bin_usd_mwh)) + 1
    rates = list(cp.capture_rates)
    radii = list(cp.radii_km)
    # units, generation, SRMC per draw
    gen_cf = np.where(units["fuel_group"] == "coal", cfs["coal"][0], cfs["gas"][0])
    cap_mw = units["capacity_mw"].to_numpy(float)
    keep = (gen_cf * cap_mw) > 0
    n_zero = int((~keep).sum())
    units = units[keep].reset_index(drop=True)
    cap_mw = cap_mw[keep]
    fuel = units["fuel_group"].to_numpy()
    nu = len(units)
    if nu == 0:
        return {"n_units": 0, "n_units_zero_generation": n_zero}
    u_lat, u_lon = units["latitude"].to_numpy(float), units["longitude"].to_numpy(float)
    nbrs = {r: neighbours(clat, clon, u_lat, u_lon, r, c.earth_radius_km) for r in radii}
    price = {"coal": coal_price_per_mmbtu(bench["price_coal"][:nd_], c), "gas": bench["price_gas"][:nd_]}
    om = {"coal": bench["om_coal"][:nd_], "gas": bench["om_gas"][:nd_]}
    effs = {f: {k: bench[f"eff_{f}.{k}"][:nd_] for k in CLASSES[f]} for f in FUELS}
    cnt = np.zeros((nu, len(radii), len(rates)), dtype=np.int32)
    res_cap = np.zeros((nd_, len(radii), len(rates)))
    res_gen = np.zeros_like(res_cap)
    res_n = np.zeros_like(res_cap)
    srmc_med = np.zeros(nd_)
    tot_cap = np.zeros(nd_)
    tot_gen = np.zeros(nd_)
    step = float(tab["cf_bin_step"])
    t0 = time.time()
    for a in range(0, nd_, cp.chunk_draws):
        sl = slice(a, min(nd_, a + cp.chunk_draws))
        a_cen = central_bin_area(tab, ranges)
        f, _ = draw_factors(tab, d11, sl, step, a_cen)
        for ii in range(f.shape[0]):
            i = sl.start + ii
            w_e = cells["w"] * f[ii][cells["b"]]
            ene = w_e * rho[i] * cf_e * c.hours_per_year / 1e6                        # TWh/yr per entry
            one = {k: v[i:i + 1] for k, v in ec.items()}
            lc = E.lcoe_matrix(one, cf_e, dist_e)[0]
            lb = np.minimum((lc / cp.lcoe_bin_usd_mwh).astype(np.int64), n_l - 1)
            Hh = np.bincount(inv * n_l + lb, weights=ene, minlength=len(ucid) * n_l).reshape(len(ucid), n_l)
            C0 = np.cumsum(Hh, axis=1)
            eff_u = np.array([effs[fu][cl][i] for fu, cl in zip(fuel, units["cls"], strict=True)])
            pr_u = np.where(fuel == "coal", price["coal"][i], price["gas"][i])
            om_u = np.where(fuel == "coal", om["coal"][i], om["gas"][i]) * bench["vshare"][i]
            srmc = srmc_matrix(pr_u, eff_u, om_u, c)
            cfi = np.where(fuel == "coal", cfs["coal"][1] + bench["cf_u"][i] * (cfs["coal"][2] - cfs["coal"][1]), cfs["gas"][1] + bench["cf_u"][i] * (cfs["gas"][2] - cfs["gas"][1]))
            gen = cap_mw * cfi * c.hours_per_year / 1e6                                # TWh/yr
            order = np.argsort(-srmc, kind="stable")
            srmc_med[i] = np.median(srmc)
            tot_cap[i], tot_gen[i] = cap_mw.sum() / 1000.0, gen.sum()
            for ri, r in enumerate(radii):
                for ci_, cr in enumerate(rates):
                    kb = np.floor(cr * srmc / cp.lcoe_bin_usd_mwh - 0.5).astype(np.int64)
                    kb = np.where(kb >= n_l, n_l - 1, kb)
                    ok = greedy_pass(C0.copy(), nbrs[r], order, kb, gen)
                    cnt[:, ri, ci_] += ok
                    res_cap[i, ri, ci_] = cap_mw[ok].sum() / 1000.0
                    res_gen[i, ri, ci_] = gen[ok].sum()
                    res_n[i, ri, ci_] = ok.sum()
            if (i + 1) % 10 == 0:
                log(f"    {iso} {tech} level (b): draw {i + 1}/{nd_} ({time.time() - t0:.0f}s)")
    pcts = list(settings.economics.percentiles)
    out = {"n_units": nu, "n_units_zero_generation": n_zero, "capacity_gw": float(cap_mw.sum() / 1000.0), "n_draws": nd_, "radii_km": radii, "capture_rates": rates,
           "total_generation_twh_p50": float(np.median(tot_gen)), "srmc_median_usd_mwh": E.summarize(srmc_med, pcts), "by_radius": {}}
    for ri, r in enumerate(radii):
        out["by_radius"][f"{r:g}"] = {}
        for ci_, cr in enumerate(rates):
            out["by_radius"][f"{r:g}"][f"{cr:.2f}"] = {"capacity_share": E.summarize(res_cap[:, ri, ci_] / tot_cap, pcts), "generation_share": E.summarize(res_gen[:, ri, ci_] / tot_gen, pcts),
                                                      "units_share": E.summarize(res_n[:, ri, ci_] / nu, pcts)}
    out["unit_probability"] = {"radii_km": radii, "capture_rates": rates, "lat": u_lat.tolist(), "lon": u_lon.tolist(), "capacity_mw": cap_mw.tolist(), "fuel": fuel.tolist(),
                               "probability": (cnt / nd_).tolist()}
    return out


# ---------------------------------------------------------------------------------------------------------------------------------------------
# D-49 validation (ZAF): pairing approximation versus full recomputation
# ---------------------------------------------------------------------------------------------------------------------------------------------

def validate_joint(settings, params, ep, iso: str, tech: str, tab, ranges, d11, ec, bench, rho, stock: Stock, rates, log=_say) -> dict[str, float]:
    if RS.is_skipped(iso):
        raise CompetitivenessError(f"{iso}: the D-49 validation recomputes every scenario and needs the restrictive buffer, {RS.NOT_COMPUTED}")
    cp = settings.competitiveness
    n = cp.validation_draws
    ctx = Ctx(settings, iso)
    theta_low = ranges["theta"][0]
    parts = list(J.domain_strips(ctx, params, tech, settings, lambda m: None, theta=theta_low, raw=True))
    def cat(k):
        return np.concatenate([p[k] for p in parts])
    cf, dist, area = cat(3), cat(4), cat(5)
    lc = np.concatenate([p[6] for p in parts])
    fp = np.concatenate([p[7] for p in parts])
    fw = np.concatenate([p[8] for p in parts])
    fs = np.concatenate([p[9] for p in parts])
    del parts
    lim, wk = tab["limits"], tab["water_km"]
    step = float(tab["cf_bin_step"])
    B = np.minimum(bench["lcoe_coal"], bench["lcoe_gas"])
    full_gw = np.zeros((len(rates), n))
    full_med = np.zeros(n)
    full_tech = np.zeros(n)
    for i in range(n):
        u = d11["u"][i]
        L1 = int(np.clip(np.searchsorted(lim, d11["slope"][i], side="right"), 1, len(lim) - 1))
        L0 = L1 - 1
        tl = float(np.clip((d11["slope"][i] - lim[L0]) / (lim[L1] - lim[L0]), 0.0, 1.0))
        W1 = int(np.clip(np.searchsorted(wk, d11["water"][i], side="right"), 1, len(wk) - 1))
        W0 = W1 - 1
        tw = float(np.clip((d11["water"][i] - wk[W0]) / (wk[W1] - wk[W0]), 0.0, 1.0))
        fsl = (1 - tl) * fs[:, L0] + tl * fs[:, L1]
        fwi = (1 - tw) * fw[:, W0] + tw * fw[:, W1]
        w = area * (lc @ u.astype(np.float32)) * (1.0 - fp[:, int(d11["p"][i])]) * (1.0 - fwi) * fsl
        w = np.where(cf >= d11["theta"][i], w, 0.0)
        Li = E.lcoe_matrix({k: v[i:i + 1] for k, v in ec.items()}, cf, dist)[0]
        full_med[i] = E.weighted_quantile(Li, np.maximum(w, 1e-300), 0.5)
        full_tech[i] = w.sum() * rho[i] / 1000.0
        for ri, cr in enumerate(rates):
            full_gw[ri, i] = (w * (Li <= cr * B[i])).sum() * rho[i] / 1000.0
    def f_fn(sl):
        return draw_factors(tab, d11, sl, step, central_bin_area(tab, ranges))
    approx = level_a(stock, lambda sl: f_fn(sl), {k: v[:n] for k, v in ec.items()}, {k: v[:n] for k, v in bench.items()}, rho[:n], n, rates, cp.chunk_draws, cp.constants.hours_per_year)
    out = {"n_draws": n, "tolerance": cp.validation_tolerance,
           "criterion": "relative difference of the median capacity when that median is at least 5% of the median technical capacity; otherwise the absolute difference as a share of the median technical capacity (a relative difference of a median close to zero is ill-conditioned)"}
    tech_med = float(np.median(full_tech))
    worst = 0.0
    for ri, cr in enumerate(rates):
        a, b = approx["gw"][ri], full_gw[ri]
        ma, mb = float(np.median(a)), float(np.median(b))
        rel = abs(ma - mb) / max(mb, 1e-12)
        share = abs(ma - mb) / max(tech_med, 1e-12)
        measure = rel if mb >= 0.05 * tech_med else share
        worst = max(worst, measure)
        out[f"capture_{cr:.2f}"] = {"median_full_gw": mb, "median_pairing_gw": ma, "median_technical_gw_full": tech_med, "rel_diff_median": rel, "abs_diff_share_of_technical": share, "criterion_value": measure,
                                    "max_rel_diff_per_draw": float((np.abs(a - b) / np.maximum(b, 1e-12))[b > 0].max()) if (b > 0).any() else 0.0}
    out["worst_rel_diff_median"] = worst
    out["passed"] = bool(worst < cp.validation_tolerance)
    return out


# ---------------------------------------------------------------------------------------------------------------------------------------------
# driver
# ---------------------------------------------------------------------------------------------------------------------------------------------

def country_tech(settings, params, ep, iso: str, tech: str, rng: RunRng, level: str, log=_say) -> dict[str, object]:
    cp = settings.competitiveness
    mcs = settings.potential.mc
    ec_s = settings.economics
    if mcs.n_draws != ec_s.n_draws:
        raise CompetitivenessError("the Monte Carlo of Command 11 and of Command 12 must have the same number of draws to be paired by index (D-49)")
    n = mcs.n_draws
    dist = ec_s.distribution
    tab = T.load_tables(T.table_path(settings, iso, tech))
    ranges = MC.param_ranges(params, tech)
    d11 = MC.draw_parameters(rng.stream(iso, tech, f"parametric_mc_{dist}"), dist, ranges, mcs.protected_scenario_probabilities, n)
    ec = E.draw_economics(rng.stream(iso, tech, f"lcoe_{dist}"), dist, E.economic_ranges(ep, tech, iso), n)
    bench = draw_benchmarks(rng.stream(iso, tech, f"competitiveness_{dist}"), dist, benchmark_ranges(ep, iso), n)
    sel = RS.defined_draws(iso, d11)                  # L-57: the draws that picked the restrictive scenario of a skipped country have no value
    n_total = n
    if sel is not None:
        d11, ec, bench = RS.take_draws(d11, sel, n), RS.take_draws(ec, sel, n), RS.take_draws(bench, sel, n)
        n = len(sel)
        if n < cp.n_draws_units:
            raise CompetitivenessError(f"{iso} {tech}: {n} draws with a defined protection scenario, fewer than the {cp.n_draws_units} of level (b)")
        log(f"   {iso} {tech}: restrictive scenario {RS.NOT_COMPUTED}; {n} of {n_total} draws kept (permissive and central)")
    rho = d11["rho"]
    stock = Stock(dict(np.load(J.full_path(settings, iso, tech))))
    step = float(tab["cf_bin_step"])
    a_cen = central_bin_area(tab, ranges)
    out: dict[str, object] = {"n_draws": n, "distribution": dist, **(RS.conditional_note(n, n_total) if sel is not None else {}), "benchmark_ranges": {k: list(v) for k, v in benchmark_ranges(ep, iso).items() if not k.startswith("eff_")}}
    t0 = time.time()
    if level in ("a", "both"):
        base, carbon = benchmark_ranges(ep, iso), benchmark_ranges_with_carbon(ep, iso)
        flat = [k for k in carbon if base[k][2] <= base[k][0] or carbon[k][2] <= carbon[k][0]]
        if flat:
            raise CompetitivenessError(f"{iso}: the paired draws of D-58 need a spread in every fossil LCOE range: {flat}")
        paired = bench | RS.take_draws(draw_with_carbon(rng.stream(iso, tech, f"competitiveness_{dist}"), dist, carbon, n_total), sel, n_total)
        out["benchmark_ranges_with_carbon"] = {k: list(v) for k, v in carbon.items()}
        for key, draws, label in (("level_a", bench, "level (a)"), ("level_a_with_carbon", paired, "level (a) with carbon")):
            r = level_a(stock, lambda sl: draw_factors(tab, d11, sl, step, a_cen), ec, draws, rho, n, list(cp.capture_rates), cp.chunk_draws, cp.constants.hours_per_year)
            a = summarize_level_a(r, list(cp.capture_rates), list(ec_s.percentiles))
            out[key] = a
            log(f"   {iso} {tech} {label}: capacity at capture 0.85 P5-P50-P95 {a['by_capture_rate']['0.85']['capacity_gw']['p05']:,.0f}-{a['by_capture_rate']['0.85']['capacity_gw']['p50']:,.0f}-"
                f"{a['by_capture_rate']['0.85']['capacity_gw']['p95']:,.0f} GW ({time.time() - t0:.0f}s)")
    if level in ("b", "both"):
        units = fossil_units(settings, iso)
        out["level_b"] = screen_units(settings, params, ep, iso, tech, tab, ranges, d11, ec, bench, rho, units, fleet_cf(settings, iso), log)
    if iso == "ZAF" and level in ("a", "both"):
        out["validation_d49"] = validate_joint(settings, params, ep, iso, tech, tab, ranges, d11, ec, bench, rho, stock, list(cp.capture_rates), log)
        v = out["validation_d49"]
        log(f"   ZAF {tech}: D-49 pairing versus full recomputation, worst relative difference of the median {v['worst_rel_diff_median']:.5f} ({v['n_draws']} draws)")
    return out


def main(argv=None) -> int:
    root = Path(__file__).resolve().parents[3]
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(root / "config" / "settings.yaml"))
    ap.add_argument("--parameters", default=str(root / "config" / "parameters.yaml"))
    ap.add_argument("--economics", default=str(root / "config" / "economics.yaml"))
    ap.add_argument("--countries", default="")
    ap.add_argument("--level", default="both", choices=["a", "b", "both"])
    a = ap.parse_args(argv)
    s = load_settings(Path(a.config))
    params, _ = load_parameters(Path(a.parameters))
    ep, req = load_parameters(Path(a.economics))
    bad = [n for n in req["competitiveness"] if ep[n].is_open]
    if bad:
        raise CompetitivenessError(f"OPEN parameters: {bad}")
    rng = RunRng(s.rng.root_seed)
    qc = s.data_dir("outputs") / "qc"
    for iso in [x for x in a.countries.split(",") if x] or [c.iso3 for c in s.countries]:
        _say(f"== {iso}: competitiveness")
        res = {"country": iso, "techs": {}}
        for t in TECHS:
            res["techs"][t] = country_tech(s, params, ep, iso, t, rng, a.level)
        (qc / f"competitiveness_{iso}.json").write_text(json.dumps(res, indent=1, default=float), encoding="utf-8")
        failed = [(t, x["validation_d49"]["worst_rel_diff_median"]) for t, x in res["techs"].items() if "validation_d49" in x and not x["validation_d49"]["passed"]]
        if failed:
            raise CompetitivenessError(f"{iso}: D-49 validation failed (worst relative difference of the median, tolerance {s.competitiveness.validation_tolerance}): {failed}")
    write_rng_manifest(qc / "competitiveness_rng_manifest.json", rng.manifest())
    _say("DONE")
    return 0


if __name__ == "__main__":
    sys.exit(main())
