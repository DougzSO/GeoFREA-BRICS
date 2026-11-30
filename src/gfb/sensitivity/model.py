"""Command 14: the model evaluated for batches of parameter sets (the functions of the global sensitivity analysis, D-56).

Two layers. The *value layer* takes the values of the parameters of each draw (the same dictionaries as the Monte Carlo of Commands 11-13c) and returns the target outputs;
the *quantile layer* maps a matrix of quantiles in [0, 1] (the Saltelli sample) to those values with the triangular distribution of D-43 and D-46 (mode at the central value),
so that the sensitivity analysis varies exactly the parameters, with the same ranges and shapes, as the headline Monte Carlo. Nothing is re-read from the rasters: the tables of Command 11,
the joint tables of Command 12a and the coarse cells of Command 13 are the inputs.

Target outputs (per country):
  * technical potential (GW) of each technology, by the tables of Command 11 (``potential.tables.evaluate``);
  * median LCOE of the available area (USD/MWh) of each technology, the weights of the cells being the joint table of the central parameters scaled by the available area of the draw by
    CF bin (D-49);
  * share of the fossil generation displaced and MtCO2 per year avoided at the reference annual investment (D-55: 1% of the GDP for ten years, D-54), solar PV and wind competing in the same order.

Factors that do not enter any of these outputs are not sampled and are listed in ``INERT``: the fuel prices enter the short-run marginal cost (break-even carbon price and competitiveness of
Commands 13 and 13b), and the scale of the perturbation of the AHP weights enters the suitability ranking P(top 25%) of Command 10 only.
"""

from __future__ import annotations

from typing import Dict, Tuple

import numpy as np

from gfb.criteria.run import TECHS
from gfb.economics import competitiveness as K
from gfb.economics import investment as I
from gfb.economics import joint as J
from gfb.economics import lcoe as E
from gfb.economics import retirement as R
from gfb.potential import mc as MC
from gfb.potential import tables as T

POT_FACTORS = ("rho", "slope", "water", "theta", "usable", "protection")
ECON_FACTORS = ("capex", "fom", "wacc", "life", "spur", "poi")
DISP_EXTRA = ("firming", "thermal_efficiency", "fleet_cf", "emission_factor")
LABELS = {"rho": "power density", "slope": "slope limit", "water": "water buffer", "theta": "minimum CF (D-41)", "usable": "usable fractions (aggregate)", "protection": "protection scenario",
          "capex": "CAPEX", "fom": "fixed O&M", "wacc": "WACC", "life": "lifetime", "spur": "connection (spur line)", "poi": "POI cost", "firming": "firming adder",
          "thermal_efficiency": "thermal efficiency", "fleet_cf": "fossil fleet CF", "emission_factor": "emission factor"}
INERT = {"fuel_price": "enters the short-run marginal cost of the thermal units (competitiveness and break-even carbon price, Commands 13 and 13b), not the four target outputs",
         "ahp_weight_scale": "enters the suitability ranking P(top 25%) of Command 10, not the available area, the LCOE or the purchase order"}


class ModelError(Exception):
    pass


def tri_ppf(u: np.ndarray, low: float, central: float, high: float) -> np.ndarray:
    """Inverse CDF of the triangular distribution with mode ``central`` (constant when the range is degenerate, as in ``potential.mc._draw``)."""
    u = np.asarray(u, dtype=np.float64)
    if high <= low:
        return np.full(u.shape, central, dtype=np.float64)
    c = (central - low) / (high - low)
    return np.where(u < c, low + np.sqrt(u * (high - low) * (central - low)), high - np.sqrt((1.0 - u) * (high - low) * (high - central)))


def tri_ppf_rows(u: np.ndarray, rng3: np.ndarray) -> np.ndarray:
    """Same with one (low, central, high) per column of ``rng3`` (m, 3): ``u`` (n,) -> (n, m)."""
    lo, c, hi = rng3[:, 0][None, :], rng3[:, 1][None, :], rng3[:, 2][None, :]
    u = np.asarray(u, dtype=np.float64)[:, None]
    span = np.where(hi > lo, hi - lo, 1.0)
    cc = (c - lo) / span
    x = np.where(u < cc, lo + np.sqrt(u * span * (c - lo)), hi - np.sqrt((1.0 - u) * span * (hi - c)))
    return np.where(hi > lo, x, c)


def weighted_median_per_row(L: np.ndarray, W: np.ndarray) -> np.ndarray:
    """Weighted median of every row of ``L`` with the weights of the same row of ``W`` (NaN when a row has no weight)."""
    order = np.argsort(L, axis=1, kind="stable")
    Ls = np.take_along_axis(L, order, axis=1)
    cw = np.cumsum(np.take_along_axis(W, order, axis=1), axis=1)
    tot = cw[:, -1]
    idx = (cw < 0.5 * tot[:, None]).sum(axis=1)
    idx = np.minimum(idx, L.shape[1] - 1)
    out = Ls[np.arange(L.shape[0]), idx]
    return np.where(tot > 0, out, np.nan)


def bounded_displacement_share(value: float, tolerance: float = 1e-10) -> float:
    """Clip floating-point noise at 0/1 and reject physically impossible shares."""
    value = float(value)
    if not np.isfinite(value) or value < -tolerance or value > 1.0 + tolerance:
        raise ValueError(f"displacement share outside [0, 1]: {value!r}")
    return float(np.clip(value, 0.0, 1.0))


class CountryModel:
    """Everything that does not change between evaluations, loaded once per country."""

    def __init__(self, settings, params, ep, iso: str, gdp_usd: float, with_units: bool = True):
        self.s, self.iso = settings, iso
        cp, self.inv_s = settings.competitiveness, settings.investment
        self.c = cp.constants
        self.hours = self.c.hours_per_year
        self.dist = settings.economics.distribution
        if self.dist != "triangular":
            raise ModelError("the quantile layer implements the triangular shape of D-43/D-46 only")
        self.gdp_usd = gdp_usd
        self.t = {}
        for t in TECHS:
            tab = T.load_tables(T.table_path(settings, iso, t))
            ranges = MC.param_ranges(params, t)
            jf = dict(np.load(J.full_path(settings, iso, t)))
            self.t[t] = {"tab": tab, "cum": T.cumulative(tab), "ranges": ranges, "eranges": E.economic_ranges(ep, t, iso), "rranges": R.retirement_ranges(ep, iso, t),
                         "a_cen": K.central_bin_area(tab, ranges), "stock": K.Stock(jf), "step": float(tab["cf_bin_step"])}
        self.probs = [settings.potential.mc.protected_scenario_probabilities[sc] for sc in T.SCENARIOS]
        self.cum_probs = np.cumsum(self.probs)
        if with_units:
            self._load_units(settings, ep)

    # ------------------------------------------------------------------------------------------------------------------------------------
    # units and stock of the purchase pass
    # ------------------------------------------------------------------------------------------------------------------------------------
    def _load_units(self, settings, ep) -> None:
        cp = settings.competitiveness
        c = self.c
        cells = I.load_cells(settings, self.iso)
        allc = np.unique(np.concatenate([cells[t]["cid"] for t in TECHS]))
        ci, cj = allc // 100000, allc % 100000
        cdeg = float(cells[TECHS[0]]["cell_deg"])
        clat, clon = (ci + 0.5) * cdeg - 90.0, (cj + 0.5) * cdeg - 180.0
        self.nb = int(round(self.inv_s.bin_max_usd_per_mwh_yr / self.inv_s.bin_usd_per_mwh_yr)) + 1
        self.n_cells = len(allc)
        for t in TECHS:
            cl = cells[t]
            cf_e = (cl["b"] + 0.5) * float(cl["cf_bin_step"])
            g = cl["b"].astype(np.int64) * (int(cl["d"].max()) + 1) + cl["d"]
            uq, inv = np.unique(g, return_inverse=True)
            ub, ud = uq // (int(cl["d"].max()) + 1), uq % (int(cl["d"].max()) + 1)
            self.t[t].update({"b_e": cl["b"].astype(np.int32), "inv": inv.astype(np.int32), "u_cf": (ub + 0.5) * float(cl["cf_bin_step"]), "u_dist": (ud + 0.5) * float(cl["dist_step_km"]),
                              "base_e": cl["w"] * cf_e * self.hours / 1e6, "w_e": cl["w"], "cf_e_inv": 1.0 / (cf_e * self.hours / 1000.0),
                              "cnb": (np.searchsorted(allc, cl["cid"]) * self.nb).astype(np.int64)})
        units = K.fossil_units(settings, self.iso)
        cfs = K.fleet_cf(settings, self.iso)
        gen_cf = np.where(units["fuel_group"] == "coal", cfs["coal"][0], cfs["gas"][0])
        units = units[(gen_cf * units["capacity_mw"].to_numpy(float)) > 0].reset_index(drop=True)
        self.units, self.cfs = units, cfs
        self.nu = len(units)
        self.cap_mw = units["capacity_mw"].to_numpy(float)
        self.fuel = units["fuel_group"].to_numpy()
        self.is_coal = self.fuel == "coal"
        br = K.benchmark_ranges(ep, self.iso)
        self.eff_rng = np.array([br[f"eff_{fu}.{cl}"] for fu, cl in zip(self.fuel, units["cls"], strict=True)], dtype=float)
        rr = self.t[TECHS[0]]["rranges"]
        self.ef_rng = {f: rr[f"ef.{f}"] for f in ("coal", "gas")}
        self.nbr = K.neighbours(clat, clon, units["latitude"].to_numpy(float), units["longitude"].to_numpy(float), cp.map_radius_km, c.earth_radius_km)

    def unit_params(self, eff: np.ndarray, cf_u: float, ef_coal: float, ef_gas: float) -> Tuple[np.ndarray, np.ndarray]:
        """Annual generation (TWh) and emission factor (t/MWh) of every unit for one draw (the same expressions as ``investment.run_country``)."""
        c, cfs = self.c, self.cfs
        cfi = np.where(self.is_coal, cfs["coal"][1] + cf_u * (cfs["coal"][2] - cfs["coal"][1]), cfs["gas"][1] + cf_u * (cfs["gas"][2] - cfs["gas"][1]))
        gen = self.cap_mw * cfi * self.hours / 1e6
        ef = R.emission_factor(np.where(self.is_coal, ef_coal, ef_gas), eff, c.kj_per_kwh)
        return gen, ef

    def build_stock(self, t: str, f_row: np.ndarray, rho: float, ec: Dict[str, float], firm: float):
        s = self.t[t]
        crf = float(E.crf(np.array([ec["wacc"]]), np.array([ec["life"]]))[0])
        inv_u = ec["capex"] + ec["spur"] / 1000.0 * s["u_dist"] + ec["poi"]
        cf = s["u_cf"]
        lc_u = (inv_u * crf + ec["fom"]) / (cf * 8.76)
        c_u = inv_u / (cf * self.hours / 1000.0) + firm / crf
        bin_u = np.minimum((c_u / self.inv_s.bin_usd_per_mwh_yr).astype(np.int64), self.nb - 1)
        inv = s["inv"]
        ene = s["base_e"] * f_row[s["b_e"]] * rho
        flat = s["cnb"] + bin_u[inv]
        size = self.n_cells * self.nb
        shp = (self.n_cells, self.nb)
        He = np.bincount(flat, weights=ene, minlength=size).reshape(shp)
        Hi = np.bincount(flat, weights=ene * (1e6 * c_u)[inv], minlength=size).reshape(shp)
        Hl = np.bincount(flat, weights=ene * lc_u[inv], minlength=size).reshape(shp)
        Hg = np.bincount(flat, weights=s["w_e"] * f_row[s["b_e"]] * (rho / 1000.0), minlength=size).reshape(shp)
        return He, Hi, Hl, Hg

    # ------------------------------------------------------------------------------------------------------------------------------------
    # value layer
    # ------------------------------------------------------------------------------------------------------------------------------------
    def potential_and_lcoe(self, t: str, d11: Dict[str, np.ndarray], ec: Dict[str, np.ndarray], chunk: int) -> Dict[str, np.ndarray]:
        s = self.t[t]
        n = len(d11["rho"])
        ev = T.evaluate(s["tab"], s["cum"], d11["u"], d11["p"], d11["water"], d11["slope"], d11["theta"])
        area = np.asarray(ev["area"], dtype=float)
        gw = area * d11["rho"] / 1000.0
        twh_yr = np.asarray(ev["energy"], dtype=float) * d11["rho"] * 8760.0 / 1e6
        med = np.empty(n)
        st = s["stock"]
        for a in range(0, n, chunk):
            sl = slice(a, min(n, a + chunk))
            f, _ = K.draw_factors(s["tab"], d11, sl, s["step"], s["a_cen"])
            W = st.j[None, :] * f[:, st.b]
            L = E.lcoe_matrix({k: v[sl] for k, v in ec.items()}, st.cf, st.dist)
            med[sl] = weighted_median_per_row(L, W)
        return {"available_area_km2": area, "gw": gw, "twh_yr": twh_yr, "lcoe_median": med}

    def displacement(self, d11: Dict[str, Dict[str, np.ndarray]], ec: Dict[str, Dict[str, np.ndarray]], firm: Dict[str, np.ndarray], eff: np.ndarray, cf_u: np.ndarray,
                     ef_coal: np.ndarray, ef_gas: np.ndarray, budget_usd_yr: float, log=None) -> Dict[str, np.ndarray]:
        """Share of the fossil generation displaced and MtCO2/yr avoided at the cumulative investment ``budget x horizon`` for every row."""
        n = len(cf_u)
        h = self.inv_s.horizon_years
        k_usd = budget_usd_yr * h
        disp = np.zeros(n)
        co2 = np.zeros(n)
        ene = np.zeros(n)
        sat = np.zeros(n)
        for i in range(n):
            He, Hi, Hl, Hg = {}, {}, {}, {}
            for t in TECHS:
                f_row = K.draw_factors(self.t[t]["tab"], {k: v[i:i + 1] for k, v in d11[t].items()}, slice(0, 1), self.t[t]["step"], self.t[t]["a_cen"])[0][0]
                He[t], Hi[t], Hl[t], Hg[t] = self.build_stock(t, f_row, float(d11[t]["rho"][i]), {k: float(v[i]) for k, v in ec[t].items()}, float(firm[t][i]))
            gen, ef = self.unit_params(eff[i], float(cf_u[i]), float(ef_coal[i]), float(ef_gas[i]))
            p = I.lazy_greedy(He, Hi, Hl, Hg, self.nbr, gen, ef, self.inv_s.bin_usd_per_mwh_yr, k_usd, self.inv_s.min_energy_twh)
            total_gen = float(gen.sum())
            if not np.isfinite(total_gen) or total_gen <= 0:
                raise ValueError(f"{self.iso}: thermal fleet generation must be finite and positive")
            raw_share = float(I.at_budget(p, "disp", k_usd) / total_gen)
            try:
                disp[i] = bounded_displacement_share(raw_share)
            except ValueError as exc:
                raise ValueError(f"{self.iso}: {exc}") from exc
            co2[i] = I.at_budget(p, "co2", k_usd)
            ene[i] = I.at_budget(p, "e_solar_pv", k_usd) + I.at_budget(p, "e_wind_onshore", k_usd)
            sat[i] = float(k_usd > p["inv"][-1] + 1.0)
            if log is not None:
                log(i, n)
        return {"disp_share": disp, "co2_mt_yr": co2, "energy_twh": ene, "saturated": sat}

    # ------------------------------------------------------------------------------------------------------------------------------------
    # quantile layer
    # ------------------------------------------------------------------------------------------------------------------------------------
    def pot_values(self, t: str, q: Dict[str, np.ndarray]) -> Dict[str, np.ndarray]:
        r = self.t[t]["ranges"]
        n = len(q["rho"])
        d = {"rho": tri_ppf(q["rho"], *r["rho"]), "slope": tri_ppf(q["slope"], *r["slope"]), "water": tri_ppf(q["water"], *r["water"]), "theta": tri_ppf(q["theta"], *r["theta"])}
        rows = np.array([r[f"u{c}"] for c in MC.CODES], dtype=float)
        d["u"] = tri_ppf_rows(q["usable"], rows)
        d["p"] = np.minimum(np.searchsorted(self.cum_probs, q["protection"], side="right"), len(self.probs) - 1)
        if d["u"].shape != (n, len(MC.CODES)):
            raise ValueError(f"{self.iso}: {t} usable fraction draws have shape {d['u'].shape}, expected {(n, len(MC.CODES))}")
        return d

    def econ_values(self, t: str, q: Dict[str, np.ndarray], fom_default: bool = False) -> Dict[str, np.ndarray]:
        r = self.t[t]["eranges"]
        n = len(next(iter(q.values())))
        out = {}
        for k in ("capex", "fom", "wacc", "life", "spur", "poi"):
            out[k] = np.full(n, r[k][1]) if (k == "fom" and fom_default) else tri_ppf(q[k], *r[k])
        return out

    def firming_values(self, t: str, q: np.ndarray) -> np.ndarray:
        return tri_ppf(q, *self.t[t]["rranges"]["firm"])

    def thermal_values(self, q_eff: np.ndarray, q_cf: np.ndarray, q_ef: np.ndarray):
        eff = np.column_stack([tri_ppf(q_eff, *self.eff_rng[j]) for j in range(self.nu)])
        return eff, q_cf, tri_ppf(q_ef, *self.ef_rng["coal"]), tri_ppf(q_ef, *self.ef_rng["gas"])
