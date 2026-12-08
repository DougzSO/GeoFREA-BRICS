"""Command 13b: going-forward cost, observed variable costs, break-even carbon price and cost of the replacement (D-50, D-51, D-52).

``python -m gfb.economics.retirement [--countries ZAF]``

For every operating GEM coal and gas unit of at least ``min_unit_mw`` (as in Command 13):

* D-50: going-forward cost (GFC) = SRMC + avoidable fixed O&M + sustaining capital expenditure, per MWh at the capacity factor of the fleet (Sargent & Lundy for the EIA,
  EIA19). The pure SRMC is the strict limit (low). An observed variable cost (author-supplied files, ``observed.py``) replaces the modelled SRMC where a unit is matched.
* Level (b) of Command 13 against both benchmarks (SRMC and GFC), per radius and capture rate (pass A: the greedy allocation of Command 13).
* D-51 / D-52 (pass B, radius ``map_radius_km``): the units are served by decreasing GFC, each taking the cheapest renewable energy of the coarse cells within the radius
  (cumulative stock in LCOE bins, consumed in place); a unit is served only when the energy within the radius covers its generation (no partial service). With the mean LCOE
  of the energy allocated, ``e = LCOE / capture rate``:
  - carbon price of a unit: ``max(0, (e - GFC) / EF)`` (USD/tCO2; ``EF`` from the fuel emission factor and the net efficiency); with the firming adder: ``(e + firming - GFC) / EF``;
  - cost of the replacement: (a) difference ``max(0, e - GFC) x energy``, (b) firming ``firming x energy``, (c) early retirement compensation = replacement CAPEX x
    (1 - age / life) (zero beyond the life), a lump sum annualised at the WACC of the draw over the renewable life; order of merit by USD/MWh replaced.
* The draws of the new parameters come from the D-17 stream ``retirement_<distribution>`` and are paired by index with the joint draws of D-49.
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
from gfb.criteria.run import TECHS
from gfb.economics import competitiveness as K
from gfb.economics import joint as J
from gfb.economics import lcoe as E
from gfb.economics.observed import observed_srmc, read_bra_config
from gfb.economics.ons_cf import (
    apply_unit_capacity_factors,
    brazil_unit_capacity_factors,
)
from gfb.economics.ons_cf import read_config as read_cf_config
from gfb.economics.propose import FUELS
from gfb.economics.wdi import gdp_latest
from gfb.potential import mc as MC
from gfb.potential import tables as T

GROUPS = ("coal", "gas_combined_cycle", "gas_combustion_turbine", "gas_steam_turbine")
GAS_GROUPS = GROUPS[1:]
GROUP_OF_CLASS = {"combined_cycle": "gas_combined_cycle", "iccc": "gas_combined_cycle", "unknown": "gas_combined_cycle", "gas_turbine": "gas_combustion_turbine",
                  "internal_combustion": "gas_combustion_turbine", "steam_turbine": "gas_steam_turbine"}


class RetirementError(Exception):
    pass


# D-52: the cost difference per tCO2 of a unit and its break-even carbon price are the same quantity computed two ways, so only floating-point error may separate them.
# A numerical identity tolerance, not a model parameter; kept here because config/settings.yaml is part of the D-69 run fingerprint.
CONSISTENCY_TOL_USD_T = 1e-6


def check_consistency(max_abs_diff_usd_t: float, label: str) -> None:
    """D-52 consistency test, enforced in every run (a NaN fails too)."""
    if not max_abs_diff_usd_t <= CONSISTENCY_TOL_USD_T:
        raise RetirementError(f"{label}: D-52 consistency check failed: cost difference per tCO2 and break-even carbon price differ by {max_abs_diff_usd_t!r} USD/t (tolerance {CONSISTENCY_TOL_USD_T})")


def _say(msg: str) -> None:
    print(msg, flush=True)


def gfc_group(fuel: str, cls: str) -> str:
    """Technology group of the going-forward cost: every coal unit is coal steam; gas by class (unknown as combined cycle, internal combustion as combustion turbine; declared)."""
    return "coal" if fuel == "coal" else GROUP_OF_CLASS[cls]


# ---------------------------------------------------------------------------------------------------------------------------------------------
# parameters
# ---------------------------------------------------------------------------------------------------------------------------------------------

def retirement_ranges(ep, iso: str, tech: str) -> dict[str, tuple[float, float, float]]:
    def r(name):
        p = ep[f"economics.retirement.{name}"]
        return float(p.low), float(p.central), float(p.high)
    out: dict[str, tuple[float, float, float]] = {}
    for g in GROUPS:
        out[f"fom.{g}"] = r(f"fixed_om_usd_per_kw_yr.{g}")
    for g in GAS_GROUPS:
        out[f"mcx.{g}"] = r(f"maintenance_capex_usd_per_kw_yr.{g}")
    out["coal_int"] = r("coal_maintenance_capex.intercept")
    out["coal_slope"] = r("coal_maintenance_capex.age_slope")
    out["coal_fgd"] = r("coal_maintenance_capex.fgd_adder_effective")
    out["avoid"] = r("avoidable_fixed_om_share")
    for f in FUELS:
        out[f"life.{f}"] = r(f"thermal_life_years.{f}")
        out[f"ef.{f}"] = r(f"emission_factor_kg_per_gj.{f}")
        out[f"cap.{f}"] = r(f"replacement_capex_usd_per_kw.{iso}.{f}")
    out["firm"] = r(f"firming_usd_per_mwh.{tech}")
    return out


def draw_retirement(gen: np.random.Generator, dist: str, ranges: dict[str, tuple], n: int) -> dict[str, np.ndarray]:
    return {k: MC._draw(gen, dist, *v, n) for k, v in ranges.items()}


# ---------------------------------------------------------------------------------------------------------------------------------------------
# pure functions (tested)
# ---------------------------------------------------------------------------------------------------------------------------------------------

def going_forward(srmc: np.ndarray, fixed_kw: np.ndarray, cf: np.ndarray, hours: float) -> np.ndarray:
    """GFC (USD/MWh) = SRMC + (avoidable fixed O&M + sustaining CAPEX, USD/kW-yr) / (capacity factor x hours / 1000)."""
    return srmc + fixed_kw / (cf * hours / 1000.0)


def emission_factor(ef_kg_gj: np.ndarray, eff: np.ndarray, kj_per_kwh: float) -> np.ndarray:
    """tCO2 per MWh of electricity: kg/GJ of fuel x (3.6 GJ/MWh) / efficiency / 1000."""
    return ef_kg_gj * (kj_per_kwh / 1000.0) / eff / 1000.0


def carbon_price(eff_lcoe: np.ndarray, gfc: np.ndarray, ef_t_mwh: np.ndarray, firming: float = 0.0) -> np.ndarray:
    return np.maximum(0.0, (eff_lcoe + firming - gfc) / ef_t_mwh)


def unamortized_value(capex_usd_kw: float, cap_mw: np.ndarray, age: np.ndarray, life: float) -> np.ndarray:
    """Compensation of an early retirement, USD: replacement CAPEX x capacity x (1 - age / life), zero beyond the life."""
    return capex_usd_kw * cap_mw * 1000.0 * np.clip(1.0 - age / life, 0.0, 1.0)


def cost_pass(He: np.ndarray, Hl: np.ndarray, Hi: np.ndarray, nbr: list[np.ndarray], order: np.ndarray, gen: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Cheapest-first allocation. ``He``, ``Hl``, ``Hi`` (cells x LCOE bins): energy, energy x LCOE and investment of the renewable stock (consumed in place). Units in
    ``order`` take the cheapest bins of the cells within their radius until their generation is covered; a unit whose stock is below its generation is not served.
    Returns (served, mean LCOE of the energy allocated, investment allocated)."""
    nu = len(order)
    served = np.zeros(nu, dtype=bool)
    lc = np.full(nu, np.nan)
    inv = np.zeros(nu)
    for u in order:
        cells = nbr[u]
        g = gen[u]
        if cells.size == 0 or g <= 0:
            continue
        t = He[cells].sum(axis=0)
        cum = np.cumsum(t)
        if cum[-1] < g:
            continue
        k = int(np.searchsorted(cum, g, side="left"))
        prev = cum[k - 1] if k > 0 else 0.0
        phi = (g - prev) / t[k] if t[k] > 0 else 0.0
        sl, si = Hl[cells], Hi[cells]
        lsum = sl[:, :k].sum() + phi * sl[:, k].sum()
        isum = si[:, :k].sum() + phi * si[:, k].sum()
        for H in (He, Hl, Hi):
            H[cells, :k] = 0.0
            H[cells, k] *= (1.0 - phi)
        served[u] = True
        lc[u] = lsum / g
        inv[u] = isum
    return served, lc, inv


def select_share(key: np.ndarray, served: np.ndarray, gen: np.ndarray, target: float) -> np.ndarray:
    """Weights in [0, 1] of the served units taken in ascending ``key`` until their generation reaches ``target``; None when the served generation is below the target."""
    idx = np.flatnonzero(served)
    idx = idx[np.argsort(key[idx], kind="stable")]
    cum = np.cumsum(gen[idx])
    if cum.size == 0 or cum[-1] < target - 1e-12:
        return None
    k = int(np.searchsorted(cum, target, side="left"))
    w = np.zeros(len(gen))
    w[idx[:k]] = 1.0
    prev = cum[k - 1] if k > 0 else 0.0
    w[idx[k]] = (target - prev) / gen[idx[k]]
    return w


def capacity_by_price(p: np.ndarray, served: np.ndarray, weight: np.ndarray, grid: np.ndarray) -> np.ndarray:
    """Sum of ``weight`` of the served units with carbon price at or below each value of ``grid``."""
    idx = np.flatnonzero(served)
    o = idx[np.argsort(p[idx], kind="stable")]
    cum = np.concatenate([[0.0], np.cumsum(weight[o])])
    return cum[np.searchsorted(p[o], grid, side="right")]


def _summ(x: np.ndarray, pcts: list[float]) -> dict[str, float]:
    x = np.asarray(x, dtype=float)
    ok = np.isfinite(x)
    out: dict[str, float] = {"feasible_share": float(ok.mean())}
    if ok.any():
        q = np.percentile(x[ok], pcts)
        out |= {f"p{int(p):02d}": float(v) for p, v in zip(pcts, q, strict=True)} | {"mean": float(x[ok].mean())}
    else:
        out |= {f"p{int(p):02d}": float("nan") for p in pcts} | {"mean": float("nan")}
    return out


# ---------------------------------------------------------------------------------------------------------------------------------------------
# engine
# ---------------------------------------------------------------------------------------------------------------------------------------------

def screen(settings, params, ep, iso: str, tech: str, tab, ranges, d11, ec, bench, ret, rho, units, cfs, gdp: tuple[int, float], obs: np.ndarray | None, check: np.ndarray | None = None, log=_say, *, cf_obs: np.ndarray | None = None,
           cf_rescale: bool = False) -> dict[str, object]:
    cp = settings.competitiveness
    rs = settings.retirement
    c = cp.constants
    nd_ = cp.n_draws_units
    pcts = list(settings.economics.percentiles)
    cells = dict(np.load(J.cells_path(settings, iso, tech)))
    cid = cells["cell_i"].astype(np.int64) * 100000 + cells["cell_j"].astype(np.int64)
    ucid, inv_c = np.unique(cid, return_inverse=True)
    ci, cj = ucid // 100000, ucid % 100000
    cdeg = float(cells["cell_deg"])
    clat, clon = (ci + 0.5) * cdeg - 90.0, (cj + 0.5) * cdeg - 180.0
    cf_e = (cells["b"] + 0.5) * float(cells["cf_bin_step"])
    dist_e = (cells["d"] + 0.5) * float(cells["dist_step_km"])
    n_l = int(np.ceil(cp.lcoe_max_usd_mwh / cp.lcoe_bin_usd_mwh)) + 1
    rates, radii = list(cp.capture_rates), list(cp.radii_km)
    r_cost = cp.map_radius_km
    if r_cost not in radii:
        raise RetirementError(f"map_radius_km {r_cost} must be one of the radii {radii}")
    # units (the same selection as Command 13)
    gen_cf = np.where(units["fuel_group"] == "coal", cfs["coal"][0], cfs["gas"][0])
    keep = (gen_cf * units["capacity_mw"].to_numpy(float)) > 0
    n_zero = int((~keep).sum())
    zero_units = K.unit_records(units[~keep])
    if obs is not None:
        obs = obs[keep]
    if check is not None:
        check = check[keep]
    if cf_obs is not None:                                                                    # D-62: observed factor per unit (NaN = N), a sensitivity beside the base
        cf_obs = cf_obs[keep]
    units = units[keep].reset_index(drop=True)
    nu = len(units)
    if nu == 0:
        return {"n_units": 0, "n_units_zero_generation": n_zero, "units_zero_generation": zero_units}
    cap_mw = units["capacity_mw"].to_numpy(float)
    fuel = units["fuel_group"].to_numpy()
    is_coal = fuel == "coal"
    gidx = np.array([GROUPS.index(gfc_group(f, k)) for f, k in zip(fuel, units["cls"], strict=True)])
    start = units["start_year"].to_numpy(float)
    age = rs.reference_year - start
    n_unknown_age = int(np.isnan(age).sum())
    age = np.where(np.isnan(age), np.nanmedian(age) if n_unknown_age < nu else 0.0, np.clip(age, 0, None))
    obs_vec = np.full(nu, np.nan) if obs is None else obs
    u_lat, u_lon = units["latitude"].to_numpy(float), units["longitude"].to_numpy(float)
    nbr_all = {r: K.neighbours(clat, clon, u_lat, u_lon, r, c.earth_radius_km) for r in radii}
    price = {"coal": K.coal_price_per_mmbtu(bench["price_coal"][:nd_], c), "gas": bench["price_gas"][:nd_]}
    om = {"coal": bench["om_coal"][:nd_], "gas": bench["om_gas"][:nd_]}
    effs = {f: {k: bench[f"eff_{f}.{k}"][:nd_] for k in K.CLASSES[f]} for f in FUELS}
    pgrid = np.arange(0.0, rs.carbon_price_max_usd_t + 0.5 * rs.carbon_price_step_usd_t, rs.carbon_price_step_usd_t)
    shares = list(rs.replacement_shares)
    fgrid = np.linspace(0.0, 1.0, 21)
    nR, nC = len(radii), len(rates)
    bms = ("srmc", "gfc")
    A = {b: {"cap": np.zeros((nd_, nR, nC)), "gen": np.zeros((nd_, nR, nC)), "n": np.zeros((nd_, nR, nC)), "cnt": np.zeros((nu, nR, nC), dtype=np.int32)} for b in bms}
    tot_cap = np.zeros(nd_)
    tot_gen = np.zeros(nd_)
    cf_capped = np.zeros(nu, dtype=bool)                                                      # D-62: units limited to a factor of 1.0 in the current draw (rescaled variant)
    cf_capped_draws = np.zeros(nu, dtype=np.int64)
    med ={k: np.zeros(nd_) for k in ("srmc", "gfc", "ef", "comp_bn")}
    served_cnt = np.zeros((nu, nC))
    served_n = np.zeros((nd_, nC))
    served_gen = np.zeros((nd_, nC))
    price_hist = np.full((nd_, nu), np.nan)                                                   # break-even carbon price of each unit at the map capture rate (NaN when not served)
    curve = {v: np.full((nd_, nC, len(pgrid)), np.nan) for v in ("nofirm", "firm")}
    curve_gen = {v: np.full((nd_, nC, len(pgrid)), np.nan) for v in ("nofirm", "firm")}
    cost_keys = ("sub_a", "sub_b", "sub_c_ann", "sub_total", "sub_nofirm", "pv", "pv_nofirm", "invest", "co2_mt", "usd_per_t", "usd_per_t_nofirm", "usd_per_t_a", "pct_gdp", "pct_gdp_nofirm", "gen_twh", "cap_gw")
    shares_out = {o: {k: np.full((nd_, nC, len(shares)), np.nan) for k in cost_keys} for o in ("ab", "abc")}
    merit_curve = {o: np.full((nd_, nC, len(fgrid)), np.nan) for o in ("ab", "abc")}
    cons_max = 0.0
    obs_used = int(np.isfinite(obs_vec).sum())
    matched = np.flatnonzero(np.isfinite(obs_vec))
    mod_hist = np.zeros((nd_, len(matched)))
    chk_vec = np.full(nu, np.nan) if check is None else check
    chk_idx = np.flatnonzero(np.isfinite(chk_vec))
    chk_hist = np.zeros((nd_, len(chk_idx)))
    gdp_usd = gdp[1]
    hours = c.hours_per_year
    t0 = time.time()
    for a in range(0, nd_, cp.chunk_draws):
        sl = slice(a, min(nd_, a + cp.chunk_draws))
        a_cen = K.central_bin_area(tab, ranges)
        f, _ = K.draw_factors(tab, d11, sl, float(tab["cf_bin_step"]), a_cen)
        for ii in range(f.shape[0]):
            i = sl.start + ii
            w_e = cells["w"] * f[ii][cells["b"]]
            ene = w_e * rho[i] * cf_e * hours / 1e6                                           # TWh/yr per entry
            one = {k: v[i:i + 1] for k, v in ec.items()}
            lc = E.lcoe_matrix(one, cf_e, dist_e)[0]
            inv_kw = one["capex"][0] + one["spur"][0] / 1000.0 * dist_e + one["poi"][0]
            lb = np.minimum((lc / cp.lcoe_bin_usd_mwh).astype(np.int64), n_l - 1)
            flat = inv_c * n_l + lb
            nb_ = len(ucid) * n_l
            He = np.bincount(flat, weights=ene, minlength=nb_).reshape(len(ucid), n_l)
            Hl = np.bincount(flat, weights=ene * lc, minlength=nb_).reshape(len(ucid), n_l)
            Hi = np.bincount(flat, weights=ene * 1.0e6 * inv_kw / (cf_e * hours / 1000.0), minlength=nb_).reshape(len(ucid), n_l)
            C0 = np.cumsum(He, axis=1)
            # unit quantities of the draw
            eff_u = np.array([effs[fu][cl][i] for fu, cl in zip(fuel, units["cls"], strict=True)])
            pr_u = np.where(is_coal, price["coal"][i], price["gas"][i])
            om_u = np.where(is_coal, om["coal"][i], om["gas"][i]) * bench["vshare"][i]
            srmc_mod = K.srmc_matrix(pr_u, eff_u, om_u, c)
            srmc = np.where(np.isfinite(obs_vec), obs_vec, srmc_mod)
            mod_hist[i] = srmc_mod[matched]
            chk_hist[i] = srmc_mod[chk_idx]
            cfi = np.where(is_coal, cfs["coal"][1] + bench["cf_u"][i] * (cfs["coal"][2] - cfs["coal"][1]), cfs["gas"][1] + bench["cf_u"][i] * (cfs["gas"][2] - cfs["gas"][1]))
            if cf_obs is not None:                                                              # D-62: units without a usable factor keep the fleet factor, never zero
                cfi = apply_unit_capacity_factors(cfi, cf_obs, cap_mw, is_coal, cf_rescale, capped=cf_capped)
                cf_capped_draws += cf_capped
            gen =cap_mw * cfi * hours / 1e6                                                    # TWh/yr
            fom = np.array([ret[f"fom.{g}"][i] for g in GROUPS])[gidx] * ret["avoid"][i]
            mcx_gas = np.array([0.0] + [ret[f"mcx.{g}"][i] for g in GAS_GROUPS])[gidx]
            mcx_coal = ret["coal_int"][i] + ret["coal_slope"][i] * age + ret["coal_fgd"][i]
            fixed_kw = fom + np.where(is_coal, mcx_coal, mcx_gas)
            gfc = going_forward(srmc, fixed_kw, cfi, hours)
            ef_u = emission_factor(np.where(is_coal, ret["ef.coal"][i], ret["ef.gas"][i]), eff_u, c.kj_per_kwh)
            life_u = np.where(is_coal, ret["life.coal"][i], ret["life.gas"][i])
            cap_u = np.where(is_coal, ret["cap.coal"][i], ret["cap.gas"][i])
            comp_bn = cap_u * cap_mw * 1000.0 * np.clip(1.0 - age / life_u, 0.0, 1.0) / 1e9
            tot_cap[i], tot_gen[i] = cap_mw.sum() / 1000.0, gen.sum()
            med["srmc"][i], med["gfc"][i], med["ef"][i], med["comp_bn"][i] = np.median(srmc), np.median(gfc), np.median(ef_u), comp_bn.sum()
            # pass A: competitiveness against the strict (SRMC) and the going-forward benchmark
            for bname, bm in (("srmc", srmc), ("gfc", gfc)):
                order = np.argsort(-bm, kind="stable")
                for ri, r in enumerate(radii):
                    for ci_, cr in enumerate(rates):
                        kb = np.floor(cr * bm / cp.lcoe_bin_usd_mwh - 0.5).astype(np.int64)
                        kb = np.where(kb >= n_l, n_l - 1, kb)
                        ok = K.greedy_pass(C0.copy(), nbr_all[r], order, kb, gen)
                        A[bname]["cnt"][:, ri, ci_] += ok
                        A[bname]["cap"][i, ri, ci_] = cap_mw[ok].sum() / 1000.0
                        A[bname]["gen"][i, ri, ci_] = gen[ok].sum()
                        A[bname]["n"][i, ri, ci_] = ok.sum()
            # pass B: cheapest-first allocation at the cost radius, units by decreasing going-forward cost
            served, lmean, inv_u = cost_pass(He, Hl, Hi, nbr_all[r_cost], np.argsort(-gfc, kind="stable"), gen)
            frac = float(tot_gen[i])
            crf_i = E.crf(ec["wacc"][i:i + 1], ec["life"][i:i + 1])[0]
            firm = ret["firm"][i]
            for ci_, cr in enumerate(rates):
                e_eff = np.where(served, lmean / cr, np.nan)
                diff = np.where(served, np.maximum(0.0, e_eff - gfc), 0.0)
                a_bn = diff * gen / 1e3                                                          # USD/MWh x TWh = million USD -> bn USD
                b_bn = np.where(served, firm * gen / 1e3, 0.0)
                c_ann = comp_bn * crf_i
                served_cnt[:, ci_] += served
                served_n[i, ci_] = served.sum()
                served_gen[i, ci_] = gen[served].sum()
                p0 = carbon_price(np.where(served, e_eff, 0.0), gfc, ef_u)
                p1 = carbon_price(np.where(served, e_eff, 0.0), gfc, ef_u, firm)
                if ci_ == rates.index(cp.map_capture_rate):
                    price_hist[i] = np.where(served, p0, np.nan)
                for v, p in (("nofirm", p0), ("firm", p1)):
                    curve[v][i, ci_] = capacity_by_price(p, served, cap_mw / 1000.0, pgrid)
                    curve_gen[v][i, ci_] = capacity_by_price(p, served, gen, pgrid)
                with np.errstate(divide="ignore", invalid="ignore"):
                    ab = np.where(served, (a_bn + b_bn) * 1e3 / gen, np.inf)                      # USD/MWh
                    abc = np.where(served, (a_bn + b_bn + c_ann) * 1e3 / gen, np.inf)
                    chk = np.where(served & (diff > 0), np.abs(a_bn * 1e9 / (gen * 1e6 * ef_u) - p0), 0.0)
                cons_max = float(np.maximum(cons_max, chk.max()))                                # NaN propagates and fails the check
                co2 = gen * ef_u                                                                 # Mt/yr (TWh x t/MWh)
                for o, key in (("ab", ab), ("abc", abc)):
                    for si, s in enumerate(shares):
                        w = select_share(key, served, gen, s * frac)
                        if w is None:
                            continue
                        so = shares_out[o]
                        sa, sb, sc = float((w * a_bn).sum()), float((w * b_bn).sum()), float((w * c_ann).sum())
                        so["sub_a"][i, ci_, si], so["sub_b"][i, ci_, si], so["sub_c_ann"][i, ci_, si] = sa, sb, sc
                        wc = float((w * comp_bn).sum())
                        so["sub_total"][i, ci_, si], so["sub_nofirm"][i, ci_, si] = sa + sb + sc, sa + sc
                        so["pv"][i, ci_, si] = (sa + sb) / crf_i + wc
                        so["pv_nofirm"][i, ci_, si] = sa / crf_i + wc
                        so["invest"][i, ci_, si] = float((w * inv_u).sum()) / 1e9
                        cm = float((w * co2).sum())
                        so["co2_mt"][i, ci_, si] = cm
                        so["usd_per_t"][i, ci_, si] = (sa + sb + sc) * 1e3 / cm if cm > 0 else np.nan             # bn USD / Mt = 1000 USD/t
                        so["usd_per_t_a"][i, ci_, si] = sa * 1e3 / cm if cm > 0 else np.nan
                        so["usd_per_t_nofirm"][i, ci_, si] = (sa + sc) * 1e3 / cm if cm > 0 else np.nan
                        so["pct_gdp_nofirm"][i, ci_, si] = 100.0 * (sa + sc) * 1e9 / gdp_usd
                        so["pct_gdp"][i, ci_, si] = 100.0 * (sa + sb + sc) * 1e9 / gdp_usd
                        so["gen_twh"][i, ci_, si] = float((w * gen).sum())
                        so["cap_gw"][i, ci_, si] = float((w * cap_mw).sum()) / 1000.0
                if ci_ == rates.index(cp.map_capture_rate):
                    for o, key, _ in (("ab", ab, 0.0), ("abc", abc, 0.0)):
                        idx = np.flatnonzero(served)
                        idx = idx[np.argsort(key[idx], kind="stable")]
                        cg = np.concatenate([[0.0], np.cumsum(gen[idx])]) / frac
                        cc = np.concatenate([[0.0], np.cumsum(gen[idx] * key[idx])]) / 1e3
                        merit_curve[o][i, ci_] = np.where(fgrid <= cg[-1] + 1e-12, np.interp(fgrid, cg, cc), np.nan)
            if (i + 1) % 10 == 0:
                log(f"    {iso} {tech} retirement: draw {i + 1}/{nd_} ({time.time() - t0:.0f}s)")
    check_consistency(cons_max, f"{iso} {tech}")
    out: dict[str, object] = {"n_units": nu, "n_units_zero_generation": n_zero, "units_zero_generation": zero_units, "n_units_unknown_age": n_unknown_age, "n_units_observed_cost": obs_used, "capacity_gw": float(cap_mw.sum() / 1000.0),
                              "n_draws": nd_, "radii_km": radii, "capture_rates": rates, "cost_radius_km": r_cost, "map_capture_rate": cp.map_capture_rate,
                              "gdp": {"year": gdp[0], "usd_current_bn": gdp_usd / 1e9},
                              "total_generation_twh": _summ(tot_gen, pcts), "srmc_median_usd_mwh": _summ(med["srmc"], pcts), "gfc_median_usd_mwh": _summ(med["gfc"], pcts),
                              "emission_factor_median_t_mwh": _summ(med["ef"], pcts), "compensation_total_bn": _summ(med["comp_bn"], pcts),
                              "consistency_max_abs_diff_usd_t": cons_max, "level_b": {}}
    if cf_obs is not None:
        out["capacity_factor_unit"] = {"rescaled": cf_rescale, "n_units_with_factor": int((np.isfinite(cf_obs) & (cf_obs > 0)).sum()),
                                      "n_units_limited_to_one": int((cf_capped_draws > 0).sum()),                   # D-62: units limited in at least one draw
                                      "units_limited_to_one": {str(u): int(n) for u, n in zip(units["gem_unit_id"], cf_capped_draws, strict=True) if n > 0},   # draws (of n_draws) in which each was limited
                                      "n_draws": nd_}
    for bname in bms:
        out["level_b"][bname] = {f"{r:g}": {f"{cr:.2f}": {"capacity_share": _summ(A[bname]["cap"][:, ri, ci_] / tot_cap, pcts), "generation_share": _summ(A[bname]["gen"][:, ri, ci_] / tot_gen, pcts),
                                                         "units_share": _summ(A[bname]["n"][:, ri, ci_] / nu, pcts)} for ci_, cr in enumerate(rates)} for ri, r in enumerate(radii)}
    if obs_used:
        mm = np.median(mod_hist, axis=0)
        rel = (mm - obs_vec[matched]) / obs_vec[matched]
        out["observed_vs_modeled"] = {"n_matched": obs_used, "median_relative_bias": float(np.median(rel)), "p25": float(np.percentile(rel, 25)), "p75": float(np.percentile(rel, 75)),
                                      "median_abs_relative_error": float(np.median(np.abs(rel))), "share_observed_inside_p5_p95_of_model": float(np.mean((obs_vec[matched] >= np.percentile(mod_hist, 5, axis=0)) &
                                                                                                                                                      (obs_vec[matched] <= np.percentile(mod_hist, 95, axis=0))))}
    if len(chk_idx):
        ratio = np.median(chk_hist, axis=0) / chk_vec[chk_idx]
        out["validation_upper_bound"] = {"n_matched_units": int(len(chk_idx)), "median_ratio_srmc_to_bound": float(np.median(ratio)), "p25": float(np.percentile(ratio, 25)), "p75": float(np.percentile(ratio, 75)),
                                         "share_units_srmc_below_bound": float(np.mean(ratio <= 1.0)), "share_draws_units_below_bound": float(np.mean(chk_hist <= chk_vec[chk_idx][None, :]))}
    with np.errstate(all="ignore"):
        pm = np.nanmedian(price_hist, axis=0)
        pq = np.nanpercentile(price_hist, [pcts[0], pcts[-1]], axis=0)
    out["unit_carbon_price"] = {"capture_rate": cp.map_capture_rate, "radius_km": r_cost, "p50_usd_t": pm.tolist(), "p05_usd_t": pq[0].tolist(), "p95_usd_t": pq[1].tolist(),
                                "served_share": np.mean(np.isfinite(price_hist), axis=0).tolist()}
    out["unit_probability"] = {"radii_km": radii, "capture_rates": rates, "lat": u_lat.tolist(), "lon": u_lon.tolist(), "capacity_mw": cap_mw.tolist(), "fuel": fuel.tolist(),
                               "probability_gfc": (A["gfc"]["cnt"] / nd_).tolist(), "probability_srmc": (A["srmc"]["cnt"] / nd_).tolist(), "served_probability": (served_cnt / nd_).tolist()}
    out["served"] = {f"{cr:.2f}": {"units_share": _summ(served_n[:, ci_] / nu, pcts), "generation_share": _summ(served_gen[:, ci_] / tot_gen, pcts)} for ci_, cr in enumerate(rates)}
    out["carbon_curve"] = {"price_usd_t": pgrid.tolist(), "by_capture_rate": {}}
    for ci_, cr in enumerate(rates):
        d = {}
        for v in ("nofirm", "firm"):
            d[v] = {"capacity_share": {f"p{int(p):02d}": np.percentile(curve[v][:, ci_] / tot_cap[:, None], p, axis=0).tolist() for p in pcts},
                    "generation_share": {f"p{int(p):02d}": np.percentile(curve_gen[v][:, ci_] / tot_gen[:, None], p, axis=0).tolist() for p in pcts}}
        out["carbon_curve"]["by_capture_rate"][f"{cr:.2f}"] = d
    out["replacement_cost"] = {}
    for o in ("ab", "abc"):
        out["replacement_cost"][o] = {f"{cr:.2f}": {f"{s:.2f}": {k: _summ(shares_out[o][k][:, ci_, si], pcts) for k in cost_keys} for si, s in enumerate(shares)} for ci_, cr in enumerate(rates)}
    mc_ = rates.index(cp.map_capture_rate)
    out["merit_curve"] = {"fraction": fgrid.tolist(), "capture_rate": cp.map_capture_rate}
    for o in ("ab", "abc"):
        x = merit_curve[o][:, mc_]
        out["merit_curve"][o] = {f"p{int(p):02d}": [float(np.nanpercentile(x[:, j], p)) if np.isfinite(x[:, j]).any() else float("nan") for j in range(len(fgrid))] for p in pcts} | {
            "feasible_share": np.isfinite(x).mean(axis=0).tolist()}
    return out


def country_tech(settings, params, ep, iso: str, tech: str, rng: RunRng, gdp, log=_say) -> dict[str, object]:
    mcs = settings.potential.mc
    ec_s = settings.economics
    if mcs.n_draws != ec_s.n_draws:
        raise RetirementError("the Monte Carlo of Command 11 and of Command 12 must have the same number of draws to be paired by index (D-49)")
    n, dist = mcs.n_draws, ec_s.distribution
    tab = T.load_tables(T.table_path(settings, iso, tech))
    ranges = MC.param_ranges(params, tech)
    d11 = MC.draw_parameters(rng.stream(iso, tech, f"parametric_mc_{dist}"), dist, ranges, mcs.protected_scenario_probabilities, n)
    ec = E.draw_economics(rng.stream(iso, tech, f"lcoe_{dist}"), dist, E.economic_ranges(ep, tech, iso), n)
    bench = K.draw_benchmarks(rng.stream(iso, tech, f"competitiveness_{dist}"), dist, K.benchmark_ranges(ep, iso), n)
    ret = draw_retirement(rng.stream(iso, tech, f"retirement_{dist}"), dist, retirement_ranges(ep, iso, tech), n)
    sel = RS.defined_draws(iso, d11)                  # L-57: draws that picked the restrictive scenario of a skipped country have no value
    if sel is not None:
        d11, ec, bench, ret = (RS.take_draws(x, sel, n) for x in (d11, ec, bench, ret))
        if len(sel) < settings.competitiveness.n_draws_units:
            raise RetirementError(f"{iso} {tech}: {len(sel)} draws with a defined protection scenario, fewer than {settings.competitiveness.n_draws_units}")
        log(f"   {iso} {tech}: restrictive scenario {RS.NOT_COMPUTED}; {len(sel)} of {n} draws kept (permissive and central)")
    units = K.fossil_units(settings, iso)
    cfs = K.fleet_cf(settings, iso)

    def run(variant: str | None, **cf) -> dict[str, object]:                               # every variant reuses the draws above (paired by index)
        obs, check, status = observed_srmc(settings, iso, units, variant)
        out = screen(settings, params, ep, iso, tech, tab, ranges, d11, ec, bench, ret, d11["rho"], units, cfs, gdp[iso], obs, check, log, **cf)
        out["observed"] = status
        if sel is not None:
            out.update(RS.conditional_note(len(sel), n))
        return out

    res = run(None)
    if iso == "BRA":                                                                        # D-60, D-61: the base stays on top, the other variants beside it
        res["observed_variants"] = {}
        for name in read_bra_config()["variants"]:
            if name != res["observed"]["variant"]:
                log(f"  {iso} {tech} retirement: variant {name}")
                res["observed_variants"][name] = run(name)
        cf_obs, cf_status = brazil_unit_capacity_factors(settings, units)                  # D-62: capacity factor per unit (ONS 2023), base cost, base stays on top
        res["capacity_factor"] = {"status": cf_status, "cost_variant": res["observed"]["variant"], "variants": {}}
        for name, v in read_cf_config()["variants"].items():
            log(f"  {iso} {tech} retirement: capacity-factor variant {name}")
            res["capacity_factor"]["variants"][name] = run(None, cf_obs=cf_obs, cf_rescale=v["rescale"])
    res["benchmark_ranges_retirement"] = {k: list(v) for k, v in retirement_ranges(ep, iso, tech).items()}
    return res


def main(argv=None) -> int:
    root = Path(__file__).resolve().parents[3]
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(root / "config" / "settings.yaml"))
    ap.add_argument("--parameters", default=str(root / "config" / "parameters.yaml"))
    ap.add_argument("--economics", default=str(root / "config" / "economics.yaml"))
    ap.add_argument("--countries", default="")
    a = ap.parse_args(argv)
    s = load_settings(Path(a.config))
    params, _ = load_parameters(Path(a.parameters))
    ep, req = load_parameters(Path(a.economics))
    bad = [n for n in req["retirement"] if ep[n].is_open]
    if bad:
        raise RetirementError(f"OPEN parameters: {bad}")
    gdp = gdp_latest(s)
    rng = RunRng(s.rng.root_seed)
    qc = s.data_dir("outputs") / "qc"
    for iso in [x for x in a.countries.split(",") if x] or [c.iso3 for c in s.countries]:
        _say(f"== {iso}: retirement")
        res = {"country": iso, "techs": {}}
        for t in TECHS:
            res["techs"][t] = country_tech(s, params, ep, iso, t, rng, gdp)
        (qc / f"retirement_{iso}.json").write_text(json.dumps(res, indent=1, default=float), encoding="utf-8")
    write_rng_manifest(qc / "retirement_rng_manifest.json", rng.manifest())
    _say("DONE")
    return 0


if __name__ == "__main__":
    sys.exit(main())
