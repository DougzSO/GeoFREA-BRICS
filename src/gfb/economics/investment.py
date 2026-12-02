"""Command 13c: transition-investment scenarios (D-54).

``python -m gfb.economics.investment [--countries ZAF]``

A budget ``B`` (USD per year) is spent for ``horizon_years`` years on renewable projects. The investment cost of a project is its CAPEX plus connection (D-46) plus the firming adder
of D-52b converted into investment, ``firming (USD/MWh) x annual energy / CRF(WACC, life)``, per annual MWh. Solar PV and onshore wind compete in the same order (D-54b):

* the purchasable stock is the energy of the coarse cells (0.25 degree) in bins of the investment per annual MWh (``investment.bin_usd_per_mwh_yr``), for the two technologies;
* the pairs (renewable stock, operating GEM coal or gas unit within ``map_radius_km``) are ordered by the investment per tCO2 per year displaced,
  ``investment per annual MWh / emission factor of the unit`` (USD per tCO2/yr), a unit being displaced only up to its annual generation (Ember fleet capacity factor) and the
  stock used leaving the stock (lazy greedy: the cost of a pair only rises as the stock is consumed);
* one pass up to the largest budget gives, for every budget, the cumulative investment, capacity by technology, energy, fossil generation displaced, tCO2 per year avoided and the
  mean LCOE of the energy bought; the budgets of the grid (0-2% of the GDP) and of the anchors (``anchors.py``) read the same pass.

The draws are those of D-49 (the first ``competitiveness.n_draws_units``), paired by index: the potential and the LCOE of each technology, the unit parameters (efficiency, emission factor,
fleet capacity factor) from the solar streams of the country, the firming adder of each technology from its own ``retirement`` stream. A central-parameters pass records the cell-level
purchases of each anchor for the facts of the text (``outputs/narrative_facts_<ISO>.json``): GW by technology and by admin1 (GADM 4.1 level 1) with the LCOE range, TWh, the share of the fossil
generation displaced, MtCO2/yr, the main regions and the fuel displaced.
"""

from __future__ import annotations

import argparse
import heapq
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
from gfb.economics import retirement as R
from gfb.economics.anchors import anchor_budgets
from gfb.economics.draft_closure import weighted_quantile
from gfb.economics.wdi import gdp_latest
from gfb.potential import mc as MC
from gfb.potential import tables as T


class InvestmentError(Exception):
    pass


def _say(msg: str) -> None:
    print(msg, flush=True)


# ---------------------------------------------------------------------------------------------------------------------------------------------
# pure functions (tested)
# ---------------------------------------------------------------------------------------------------------------------------------------------

def investment_per_annual_mwh(inv_kw: np.ndarray, cf: np.ndarray, firming_usd_mwh: float, crf: float, hours: float) -> np.ndarray:
    """USD per annual MWh: (CAPEX + connection) per kW over the annual MWh per kW, plus the firming adder converted into investment (USD/MWh / CRF)."""
    return inv_kw / (cf * hours / 1000.0) + firming_usd_mwh / crf


def cumulative_years_operating(horizon: int, lag: float) -> float:
    """Sum over the years of a uniform build of the years each purchase operates inside the horizon, divided by the horizon: cumulative = annual x this."""
    t = np.arange(1, horizon + 1)
    return float(np.maximum(0.0, horizon - t - lag + 1.0).sum() / horizon)


def lazy_greedy(He: dict[str, np.ndarray], Hi: dict[str, np.ndarray], Hl: dict[str, np.ndarray], Hg: dict[str, np.ndarray], nbr: list[np.ndarray], gen: np.ndarray, ef: np.ndarray,
                bin_usd: float, k_max_usd: float, eps: float, record_cells: bool = False) -> dict[str, object]:
    """Purchase pass over the pairs (stock bin, unit) in increasing investment per tCO2/yr. ``He``, ``Hi``, ``Hl``, ``Hg``: by technology (cells x bins), energy (TWh), investment (USD),
    energy x LCOE and capacity (GW); consumed in place. Returns the events (cumulative investment and quantities) and, when ``record_cells``, the cell-level purchases."""
    techs = list(He)
    rem = gen.astype(float).copy()
    S = sum(He[x] for x in techs)                       # energy of the stock of both technologies by cell and bin (kept in step with ``He`` below)
    kstart = np.zeros(len(gen), dtype=np.int64)         # the first non-empty bin of the cells of a unit only rises (the stock only falls)
    heap = [(0.0, int(u)) for u in range(len(gen)) if gen[u] > 0 and ef[u] > 0]
    heapq.heapify(heap)
    ev = {"inv": [], "e": {t: [] for t in techs}, "gw": {t: [] for t in techs}, "lc": [], "disp": [], "co2": [], "unit": []}
    cells_rec: list[tuple[int, np.ndarray, dict[str, np.ndarray], dict[str, np.ndarray], dict[str, np.ndarray]]] = []
    cum = 0.0
    while heap and cum < k_max_usd:
        cst, u = heapq.heappop(heap)
        if rem[u] <= eps:
            continue
        cells = nbr[u]
        if cells.size == 0:
            continue
        k0 = int(kstart[u])
        t = S[cells, k0:].sum(axis=0)
        nz = np.flatnonzero(t > eps)
        if nz.size == 0:
            continue
        k = k0 + int(nz[0])
        t = np.concatenate([np.zeros(k0), t])
        kstart[u] = k
        cost = (k + 0.5) * bin_usd / ef[u]
        if cost > cst * (1.0 + 1e-12) + 1e-12:
            heapq.heappush(heap, (cost, u))
            continue
        amt = min(rem[u], float(t[k]))
        g = amt / float(t[k])
        e_c = {x: g * He[x][cells, k] for x in techs}
        i_c = {x: g * Hi[x][cells, k] for x in techs}
        l_c = {x: g * Hl[x][cells, k] for x in techs}
        g_c = {x: g * Hg[x][cells, k] for x in techs}
        for x in techs:
            for H in (He[x], Hi[x], Hl[x], Hg[x]):
                H[cells, k] *= (1.0 - g)
        S[cells, k] *= (1.0 - g)
        inv = float(sum(v.sum() for v in i_c.values()))
        cum += inv
        ev["inv"].append(cum)
        for x in techs:
            ev["e"][x].append(float(e_c[x].sum()))
            ev["gw"][x].append(float(g_c[x].sum()))
        ev["lc"].append(float(sum(v.sum() for v in l_c.values())))
        ev["disp"].append(amt)
        ev["co2"].append(amt * ef[u])
        ev["unit"].append(u)
        if record_cells:
            cells_rec.append((u, cells, e_c, l_c, g_c))
        rem[u] -= amt
        if rem[u] > eps:
            heapq.heappush(heap, (cost, u))
    out = {"inv": np.array([0.0] + ev["inv"]), "disp": np.concatenate([[0.0], np.cumsum(ev["disp"])]), "co2": np.concatenate([[0.0], np.cumsum(ev["co2"])]),
           "lc": np.concatenate([[0.0], np.cumsum(ev["lc"])]), "unit": np.array(ev["unit"], dtype=int), "rem": rem}
    for x in techs:
        out[f"e_{x}"] = np.concatenate([[0.0], np.cumsum(ev["e"][x])])
        out[f"gw_{x}"] = np.concatenate([[0.0], np.cumsum(ev["gw"][x])])
    out["cells"] = cells_rec
    return out


def at_budget(p: dict[str, object], key: str, k_usd: float) -> float:
    """Cumulative quantity of the pass at a cumulative investment (linear inside an event)."""
    return float(np.interp(k_usd, p["inv"], p[key]))


# ---------------------------------------------------------------------------------------------------------------------------------------------
# stock
# ---------------------------------------------------------------------------------------------------------------------------------------------

def load_cells(settings, iso: str) -> dict[str, dict[str, np.ndarray]]:
    out = {}
    for t in TECHS:
        c = dict(np.load(J.cells_path(settings, iso, t)))
        c["cid"] = c["cell_i"].astype(np.int64) * 100000 + c["cell_j"].astype(np.int64)
        out[t] = c
    return out


def admin1_of(settings, iso: str, name: str, lat: np.ndarray, lon: np.ndarray) -> tuple[np.ndarray, list[str]]:
    """Index of the GADM level-1 region of each point (nearest when a coastal point falls outside) and the region names."""
    import geopandas as gpd

    shp = settings.paths.raw_root / settings.investment.admin1_dir / name / f"gadm41_{iso}_1.shp"
    g = gpd.read_file(shp)[["NAME_1", "geometry"]].reset_index(drop=True)
    pts = gpd.GeoDataFrame({"i": np.arange(len(lat))}, geometry=gpd.points_from_xy(lon, lat), crs=g.crs)
    j = gpd.sjoin(pts, g, how="left", predicate="within")
    j = j[~j.index.duplicated(keep="first")]
    idx = j["index_right"].to_numpy(dtype=float).copy()
    miss = np.isnan(idx)
    if miss.any():
        near = gpd.sjoin_nearest(pts[miss].to_crs(6933), g.to_crs(6933), how="left")                 # nearest region in a metric (equal-area) CRS
        near = near[~near.index.duplicated(keep="first")]
        idx[miss] = near["index_right"].to_numpy(dtype=float)
    return idx.astype(int), g["NAME_1"].astype(str).tolist()


def _summ(x: np.ndarray, pcts: list[float]) -> dict[str, float]:
    x = np.asarray(x, dtype=float)
    q = np.percentile(x, pcts, axis=0)
    return {f"p{int(p):02d}": v.tolist() if np.ndim(v) else float(v) for p, v in zip(pcts, q, strict=True)}


# ---------------------------------------------------------------------------------------------------------------------------------------------
# run
# ---------------------------------------------------------------------------------------------------------------------------------------------

def run_country(settings, params, ep, iso: str, name: str, rng: RunRng, anchors: dict[str, object], gdp_usd: float, log=_say) -> dict[str, object]:
    cp, inv_s = settings.competitiveness, settings.investment
    c = cp.constants
    n = settings.potential.mc.n_draws
    nd_ = cp.n_draws_units
    dist = settings.economics.distribution
    pcts = list(settings.economics.percentiles)
    hours = c.hours_per_year
    cells = load_cells(settings, iso)
    allc = np.unique(np.concatenate([cells[t]["cid"] for t in TECHS]))
    ci, cj = allc // 100000, allc % 100000
    cdeg = float(cells[TECHS[0]]["cell_deg"])
    clat, clon = (ci + 0.5) * cdeg - 90.0, (cj + 0.5) * cdeg - 180.0
    cidx = {t: np.searchsorted(allc, cells[t]["cid"]) for t in TECHS}
    nb = int(round(inv_s.bin_max_usd_per_mwh_yr / inv_s.bin_usd_per_mwh_yr)) + 1
    # per-technology draws
    st = {}
    skipped_note: dict[str, object] = {}
    for t in TECHS:
        tab = T.load_tables(T.table_path(settings, iso, t))
        ranges = MC.param_ranges(params, t)
        d11 = MC.draw_parameters(rng.stream(iso, t, f"parametric_mc_{dist}"), dist, ranges, settings.potential.mc.protected_scenario_probabilities, n)
        ec = E.draw_economics(rng.stream(iso, t, f"lcoe_{dist}"), dist, E.economic_ranges(ep, t, iso), n)
        ret = R.draw_retirement(rng.stream(iso, t, f"retirement_{dist}"), dist, R.retirement_ranges(ep, iso, t), n)
        bench = K.draw_benchmarks(rng.stream(iso, t, f"competitiveness_{dist}"), dist, K.benchmark_ranges(ep, iso), n)
        sel = RS.defined_draws(iso, d11)              # L-57: draws that picked the restrictive scenario of a skipped country have no value
        if sel is not None:
            if len(sel) < nd_:
                raise InvestmentError(f"{iso} {t}: {len(sel)} draws with a defined protection scenario, fewer than {nd_}")
            d11, ec, ret, bench = (RS.take_draws(x, sel, n) for x in (d11, ec, ret, bench))
            log(f"   {iso} {t}: restrictive scenario {RS.NOT_COMPUTED}; {len(sel)} of {n} draws kept (permissive and central)")
            skipped_note = RS.conditional_note(len(sel), n)
        st[t] = {"tab": tab, "ranges": ranges, "d11": d11, "ec": ec, "ret": ret, "bench": bench, "a_cen": K.central_bin_area(tab, ranges)}
    # units and their parameters come from the solar streams
    units = K.fossil_units(settings, iso)
    cfs = K.fleet_cf(settings, iso)
    gen_cf = np.where(units["fuel_group"] == "coal", cfs["coal"][0], cfs["gas"][0])
    units = units[(gen_cf * units["capacity_mw"].to_numpy(float)) > 0].reset_index(drop=True)
    nu = len(units)
    if nu == 0:
        return {"n_units": 0}
    cap_mw = units["capacity_mw"].to_numpy(float)
    fuel = units["fuel_group"].to_numpy()
    is_coal = fuel == "coal"
    nbr = K.neighbours(clat, clon, units["latitude"].to_numpy(float), units["longitude"].to_numpy(float), cp.map_radius_km, c.earth_radius_km)
    s0 = st[TECHS[0]]
    def unit_draw(i):
        eff_u = np.array([s0["bench"][f"eff_{fu}.{cl}"][i] for fu, cl in zip(fuel, units["cls"], strict=True)])
        cfi = np.where(is_coal, cfs["coal"][1] + s0["bench"]["cf_u"][i] * (cfs["coal"][2] - cfs["coal"][1]), cfs["gas"][1] + s0["bench"]["cf_u"][i] * (cfs["gas"][2] - cfs["gas"][1]))
        gen = cap_mw * cfi * hours / 1e6
        ef = R.emission_factor(np.where(is_coal, s0["ret"]["ef.coal"][i], s0["ret"]["ef.gas"][i]), eff_u, c.kj_per_kwh)
        return gen, ef

    def build_stock(i, f_rows: dict[str, np.ndarray]):
        He, Hi, Hl, Hg = {}, {}, {}, {}
        for t in TECHS:
            s, cl = st[t], cells[t]
            cf_e = (cl["b"] + 0.5) * float(cl["cf_bin_step"])
            dist_e = (cl["d"] + 0.5) * float(cl["dist_step_km"])
            one = {k: v[i:i + 1] for k, v in s["ec"].items()}
            lc = E.lcoe_matrix(one, cf_e, dist_e)[0]
            inv_kw = one["capex"][0] + one["spur"][0] / 1000.0 * dist_e + one["poi"][0]
            crf = float(E.crf(one["wacc"], one["life"])[0])
            c_e = investment_per_annual_mwh(inv_kw, cf_e, float(s["ret"]["firm"][i]), crf, hours)
            ene = cl["w"] * f_rows[t][cl["b"]] * s["d11"]["rho"][i] * cf_e * hours / 1e6
            b = np.minimum((c_e / inv_s.bin_usd_per_mwh_yr).astype(np.int64), nb - 1)
            flat = cidx[t] * nb + b
            size = len(allc) * nb
            He[t] = np.bincount(flat, weights=ene, minlength=size).reshape(len(allc), nb)
            Hi[t] = np.bincount(flat, weights=ene * 1e6 * c_e, minlength=size).reshape(len(allc), nb)
            Hl[t] = np.bincount(flat, weights=ene * lc, minlength=size).reshape(len(allc), nb)
            Hg[t] = np.bincount(flat, weights=ene / (cf_e * hours / 1000.0), minlength=size).reshape(len(allc), nb)     # GW = TWh / (8.76 x CF)
        return He, Hi, Hl, Hg

    # budgets: grid (share of the GDP) plus the anchors
    grid_pct = np.arange(0.0, inv_s.budget_max_pct_gdp + 0.5 * inv_s.budget_step_pct_gdp, inv_s.budget_step_pct_gdp)
    budgets = {"grid": grid_pct / 100.0 * gdp_usd}
    anc = {k: v for k, v in anchors[iso]["anchors"].items() if v.get("value") is not None}
    for k, v in anc.items():
        budgets[f"anchor_{k}"] = np.array([v["value"] * 1e9])
    all_b = np.concatenate(list(budgets.values()))
    k_max = float(all_b.max()) * inv_s.horizon_years
    h = inv_s.horizon_years
    cumf = cumulative_years_operating(h, inv_s.operating_lag_years)
    nbud = len(all_b)
    keys = ("gw_solar_pv", "gw_wind_onshore", "gw_total", "ene", "disp_share", "co2_mt_yr", "co2_cum_mt", "lcoe", "invested_bn", "saturated")
    res = {k: np.zeros((nd_, nbud)) for k in keys}
    tot_gen_arr = np.zeros(nd_)
    t0 = time.time()
    for a in range(0, nd_, cp.chunk_draws):
        sl = slice(a, min(nd_, a + cp.chunk_draws))
        fch = {t: K.draw_factors(st[t]["tab"], st[t]["d11"], sl, float(st[t]["tab"]["cf_bin_step"]), st[t]["a_cen"])[0] for t in TECHS}
        for ii in range(fch[TECHS[0]].shape[0]):
            i = sl.start + ii
            gen, ef = unit_draw(i)
            tot_gen_arr[i] = gen.sum()
            He, Hi, Hl, Hg = build_stock(i, {t: fch[t][ii] for t in TECHS})
            p = lazy_greedy(He, Hi, Hl, Hg, nbr, gen, ef, inv_s.bin_usd_per_mwh_yr, k_max, inv_s.min_energy_twh)
            for j, bud in enumerate(all_b):
                kk = bud * h
                res["invested_bn"][i, j] = min(kk, p["inv"][-1]) / 1e9
                res["saturated"][i, j] = float(kk > p["inv"][-1] + 1.0)
                res["gw_solar_pv"][i, j] = at_budget(p, "gw_solar_pv", kk)
                res["gw_wind_onshore"][i, j] = at_budget(p, "gw_wind_onshore", kk)
                e = at_budget(p, "e_solar_pv", kk) + at_budget(p, "e_wind_onshore", kk)
                res["gw_total"][i, j] = res["gw_solar_pv"][i, j] + res["gw_wind_onshore"][i, j]
                res["ene"][i, j] = e
                disp = at_budget(p, "disp", kk)
                res["disp_share"][i, j] = disp / tot_gen_arr[i]
                co2 = at_budget(p, "co2", kk)
                res["co2_mt_yr"][i, j] = co2
                res["co2_cum_mt"][i, j] = co2 * cumf
                res["lcoe"][i, j] = at_budget(p, "lc", kk) / e if e > 0 else np.nan
            if (i + 1) % 10 == 0:
                log(f"    {iso} investment: draw {i + 1}/{nd_} ({time.time() - t0:.0f}s)")
    out: dict[str, object] = {"n_units": nu, "n_draws": nd_, "horizon_years": h, "gdp_usd_bn": gdp_usd / 1e9, "budgets": {"grid_pct_gdp": grid_pct.tolist(), "grid_usd_bn_yr": (budgets["grid"] / 1e9).tolist(),
                              "anchors_usd_bn_yr": {k: float(v[0] / 1e9) for k, v in budgets.items() if k != "grid"}}, "fleet_generation_twh": _summ(tot_gen_arr, pcts)}
    out.update(skipped_note)
    off = 0
    out["by_budget"] = {}
    for bname, arr in budgets.items():
        sl_ = slice(off, off + len(arr))
        off += len(arr)
        out["by_budget"][bname] = {k: _summ(res[k][:, sl_], pcts) for k in keys}
        out["by_budget"][bname]["saturated_share"] = res["saturated"][:, sl_].mean(axis=0).tolist()
    out["anchors"] = {k: {kk: vv for kk, vv in v.items()} for k, v in anchors[iso]["anchors"].items()}
    out["facts"] = central_facts(settings, params, ep, iso, name, rng, st, cells, allc, clat, clon, cidx, nb, units, nbr, unit_draw, build_stock, anc, h, k_max, cumf, gdp_usd)
    return out


def central_facts(settings, params, ep, iso, name, rng, st, cells, allc, clat, clon, cidx, nb, units, nbr, unit_draw, build_stock, anc, h, k_max, cumf, gdp_usd) -> dict[str, object]:
    """Cell-level purchases of the central parameters (the median of the triangular draws is not the mode: the draw closest to the central one is used) at each anchor."""
    inv_s = settings.investment
    # central draw: the pass with the central parameters, built as a one-draw problem
    cen = {}
    for t in TECHS:
        s = st[t]
        rg = s["ranges"]
        d11 = {k: np.array([v[1]]) for k, v in rg.items() if k != "theta"}
        d11["theta"] = np.array([rg["theta"][1]])
        d11["p"] = np.array([1])
        d11["u"] = np.array([[rg[f"u{c}"][1] for c in MC.CODES]])
        ec = E.central_economics(E.economic_ranges(ep, t, iso))
        cen[t] = {"d11": d11, "ec": ec}
    # reuse the machinery: temporary one-draw state
    saved = {t: {k: st[t][k] for k in ("d11", "ec", "ret", "bench")} for t in TECHS}
    for t in TECHS:
        rr = R.retirement_ranges(ep, iso, t)
        bb = K.benchmark_ranges(ep, iso)
        st[t]["d11"], st[t]["ec"] = cen[t]["d11"], cen[t]["ec"]
        st[t]["ret"] = {k: np.array([v[1]]) for k, v in rr.items()}
        st[t]["bench"] = {k: np.array([v[1]]) for k, v in bb.items()} | {"cf_u": np.array([0.5])}
    f_rows = {t: K.draw_factors(st[t]["tab"], st[t]["d11"], slice(0, 1), float(st[t]["tab"]["cf_bin_step"]), st[t]["a_cen"])[0][0] for t in TECHS}
    gen, ef = unit_draw(0)
    He, Hi, Hl, Hg = build_stock(0, f_rows)
    p = lazy_greedy(He, Hi, Hl, Hg, nbr, gen, ef, inv_s.bin_usd_per_mwh_yr, k_max, inv_s.min_energy_twh, record_cells=True)
    for t in TECHS:
        st[t].update(saved[t])
    reg_idx, reg_names = admin1_of(settings, iso, name, clat, clon)
    ureg_idx, _ = admin1_of(settings, iso, name, units["latitude"].to_numpy(float), units["longitude"].to_numpy(float))
    cum_inv = p["inv"]
    facts: dict[str, object] = {"parameters": "central values of every parameter (one pass); the Monte Carlo statistics of the totals are in outputs/qc/investment_<ISO>.json",
                                "cumulative_years_operating_factor": cumf, "anchors": {}, "reference_scenario": None}
    # D-55 is already present in the annual budget grid; this adds its central
    # spatial realization without creating another displacement scenario.
    fact_cases = list(anc.items()) + [("d55", {"value": 0.01 * gdp_usd / 1e9,
                                                  "scope": "Common reference: 1% of GDP per year for ten years",
                                                  "reference_budget_pct_gdp": 1.0})]
    fuel = units["fuel_group"].to_numpy()
    for k, v in fact_cases:
        kk = v["value"] * 1e9 * h
        m = int(np.searchsorted(cum_inv, kk, side="right")) - 1                     # full events 0..m-1 (cum_inv[0] = 0)
        m = max(0, min(m, len(p["cells"])))
        frac = 0.0
        if m < len(p["cells"]):
            span = cum_inv[m + 1] - cum_inv[m]
            frac = float((kk - cum_inv[m]) / span) if span > 0 else 0.0
        wts = np.concatenate([np.ones(m), [frac]]) if m < len(p["cells"]) else np.ones(m)
        ev = p["cells"][: len(wts)]
        per_tech: dict[str, dict[str, object]] = {}
        disp_by_unit = np.zeros(len(units))
        co2_total = 0.0
        for (u, _, e_c, _, _), w in zip(ev, wts, strict=True):
            if w <= 0:
                continue
            amt = sum(float(e_c[t].sum()) for t in TECHS) * w
            disp_by_unit[u] += amt
            co2_total += amt * ef[u]
        for t in TECHS:
            ce = np.zeros(len(allc))
            cg = np.zeros(len(allc))
            cl = np.zeros(len(allc))
            lc_vals, lc_w = [], []
            for (_, cells_u, e_c, l_c, g_c), w in zip(ev, wts, strict=True):
                if w <= 0:
                    continue
                np.add.at(ce, cells_u, e_c[t] * w)
                np.add.at(cg, cells_u, g_c[t] * w)
                np.add.at(cl, cells_u, l_c[t] * w)
                nzm = e_c[t] > 0
                if nzm.any():
                    lc_vals.append(l_c[t][nzm] / e_c[t][nzm])
                    lc_w.append(e_c[t][nzm] * w)
            lcv = np.concatenate(lc_vals) if lc_vals else np.array([])
            lcw = np.concatenate(lc_w) if lc_w else np.array([])
            regs = {}
            for r in np.unique(reg_idx[ce > 0]):
                msk = (reg_idx == r) & (ce > 0)
                regs[reg_names[r]] = {"gw": float(cg[msk].sum()), "twh_yr": float(ce[msk].sum()), "lcoe_usd_mwh": float(cl[msk].sum() / ce[msk].sum())}
            top = sorted(regs.items(), key=lambda kv: -kv[1]["gw"])
            per_tech[t] = {"gw": float(cg.sum()), "twh_yr": float(ce.sum()), "lcoe_mean_usd_mwh": float(cl.sum() / ce.sum()) if ce.sum() > 0 else None,
                           "lcoe_p05_p50_p95_usd_mwh": [weighted_quantile(lcv, lcw, q) for q in (0.05, 0.5, 0.95)] if lcv.size else None,
                           "by_admin1": {k2: v2 for k2, v2 in top}, "main_regions": [k2 for k2, _ in top[: inv_s.facts_top_regions]]}
        tot_gen = float(gen.sum())
        coal = float(disp_by_unit[fuel == "coal"].sum())
        gas = float(disp_by_unit[fuel == "gas"].sum())
        thermal_reg: dict[str, float] = {}
        for ui in np.flatnonzero(disp_by_unit > 0):
            thermal_reg[reg_names[ureg_idx[ui]]] = thermal_reg.get(reg_names[ureg_idx[ui]], 0.0) + float(disp_by_unit[ui])
        cg_all = {x: np.zeros(len(allc)) for x in TECHS}
        for (_, cells_u, _, _, g_c), w in zip(ev, wts, strict=True):
            if w > 0:
                for x in TECHS:
                    np.add.at(cg_all[x], cells_u, g_c[x] * w)
        used = np.flatnonzero(sum(cg_all.values()) > 0)
        sites = {"lat": clat[used].tolist(), "lon": clon[used].tolist(), **{f"gw_{x}": cg_all[x][used].tolist() for x in TECHS}}
        tu = np.flatnonzero(disp_by_unit > 0)
        displaced_units = {"lat": units["latitude"].to_numpy(float)[tu].tolist(), "lon": units["longitude"].to_numpy(float)[tu].tolist(), "capacity_mw": units["capacity_mw"].to_numpy(float)[tu].tolist(),
                           "displaced_share": (disp_by_unit[tu] / gen[tu]).tolist(), "fuel": fuel[tu].tolist()}
        record = {"sites": sites, "displaced_units": displaced_units, "budget_usd_bn_yr": v["value"], "pct_gdp": v.get("reference_budget_pct_gdp", v["value"] * 1e9 / gdp_usd * 100.0), "scope": v.get("scope"), "tech": per_tech,
                  "displaced_fossil_generation_twh_yr": coal + gas, "share_of_fossil_generation_displaced": (coal + gas) / tot_gen, "fuel_displaced_twh_yr": {"coal": coal, "gas": gas},
                  "fuel_displaced_share": {"coal": coal / (coal + gas) if coal + gas > 0 else None, "gas": gas / (coal + gas) if coal + gas > 0 else None},
                  "co2_avoided_mt_yr": co2_total, "co2_avoided_cumulative_mt": co2_total * cumf,
                  "thermal_regions_displaced_twh_yr": dict(sorted(thermal_reg.items(), key=lambda kv: -kv[1])[: inv_s.facts_top_regions]),
                  "saturated": bool(kk > cum_inv[-1])}
        if k == "d55":
            record["scenario"] = "D-55 common reference budget"
            record["reference_budget_pct_gdp"] = 1.0
            facts["reference_scenario"] = record
        else:
            facts["anchors"][k] = record
    return facts


def main(argv=None) -> int:
    root = Path(__file__).resolve().parents[3]
    ap = argparse.ArgumentParser()
    ap.add_argument("--countries", default="")
    a = ap.parse_args(argv)
    s = load_settings(root / "config" / "settings.yaml")
    params, _ = load_parameters(root / "config" / "parameters.yaml")
    ep, _ = load_parameters(root / "config" / "economics.yaml")
    anchors = anchor_budgets(s, root)
    gdp = gdp_latest(s)
    rng = RunRng(s.rng.root_seed)
    qc = s.data_dir("outputs") / "qc"
    narr = s.data_dir("outputs")
    names = {c.iso3: c.name for c in s.countries}
    for iso in [x for x in a.countries.split(",") if x] or [c.iso3 for c in s.countries]:
        _say(f"== {iso}: investment scenarios")
        res = run_country(s, params, ep, iso, names[iso], rng, anchors, gdp[iso][1])
        facts = res.pop("facts", None)
        (qc / f"investment_{iso}.json").write_text(json.dumps({"country": iso, **res}, indent=1, default=float), encoding="utf-8")
        if facts is not None:
            (narr / f"narrative_facts_{iso}.json").write_text(json.dumps({"country": iso, **facts}, indent=1, default=float), encoding="utf-8")
    write_rng_manifest(qc / "investment_rng_manifest.json", rng.manifest())
    _say("DONE")
    return 0


if __name__ == "__main__":
    sys.exit(main())
