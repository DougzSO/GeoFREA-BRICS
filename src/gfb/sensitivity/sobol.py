"""Command 14: global sensitivity (Saltelli / Sobol) of the headline outputs (D-56).

``python -m gfb.sensitivity.sobol [--countries ZAF,BRA] [--parts potential,displacement,decomposition,independence]``

* ``potential``: per country x technology, 12 factors (usable fractions as one aggregate factor, power density, slope limit, water buffer, minimum CF, protection scenario, CAPEX, fixed O&M,
  WACC, lifetime, connection, POI); outputs technical potential (GW) and median LCOE of the available area (USD/MWh).
* ``displacement``: per country, the two technologies move together (a *group* sensitivity: the factor of the same name is the same quantile in both technologies; the technologies
  compete for the same thermal units in D-54b), 15 factors (the potential and economic factors without fixed O&M, which does not enter the purchase order, plus firming adder,
  thermal efficiency, fossil fleet capacity factor and emission factor); outputs share of the fossil generation displaced and MtCO2/yr at the reference budget (D-55).
* ``decomposition``: variance of the spatial LCOE (cells of the joint table, central area weights) into resource (CF), connection (distance to the grid), their joint effect and the
  economic parameters (R4.3).
* ``independence``: numerical test of the D-17 streams (rank correlation between streams of different countries and technologies) and of the pattern of the triangular draws.

Saltelli design without second order, ``N x (k + 2)`` evaluations, scrambled Sobol sequence with the seed taken from the D-17 stream ``sobol_<output>`` of the country x technology. N doubles
until the largest change of ST between N/2 and N is below ``convergence_tolerance`` (the first N/2 base points of the design are a valid design of size N/2). S1 and ST with bootstrap intervals.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import os
import platform
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Dict, Sequence

import numpy as np
from SALib.analyze import sobol as SA
from SALib.sample import sobol as SS

from gfb.core.config import load_parameters, load_settings
from gfb.core.rng import RunRng, write_rng_manifest
from gfb.criteria.run import TECHS
from gfb.economics.wdi import gdp_latest
from gfb.sensitivity import model as M


def _say(msg: str) -> None:
    print(msg, flush=True)


class SobolError(Exception):
    pass


def analyze(names: Sequence[str], Y: np.ndarray, n: int, st, seed: int) -> Dict[str, object]:
    """S1 and ST with SALib bootstrap half-widths for the first ``n`` base points."""
    k = len(names)
    pr = {"num_vars": k, "names": list(names), "bounds": [[0.0, 1.0]] * k}
    y = np.asarray(Y, dtype=float)[: n * (k + 2)]
    if y.size != n * (k + 2) or not np.isfinite(y).all() or float(np.var(y)) <= 0.0:
        raise SobolError("Sobol analysis requires a finite, non-constant Saltelli output")
    r = SA.analyze(pr, y, calc_second_order=False, num_resamples=st.bootstrap_resamples, conf_level=st.confidence_level, seed=seed)
    return {"n": n, "S1": dict(zip(names, map(float, r["S1"]), strict=True)), "S1_conf": dict(zip(names, map(float, r["S1_conf"]), strict=True)), "ST": dict(zip(names, map(float, r["ST"]), strict=True)),
            "ST_conf": dict(zip(names, map(float, r["ST_conf"]), strict=True)), "sum_S1": float(np.sum(r["S1"])), "var": float(np.var(y))}


def _output_diagnostics(y: np.ndarray, bounds=None) -> Dict[str, object]:
    """Scale-aware output diagnostics; constants and boundary piles have no useful Sobol ranking."""
    y = np.asarray(y, dtype=float)
    if y.ndim != 1 or y.size == 0 or not np.isfinite(y).all():
        raise SobolError("output diagnostics require a non-empty finite 1-D array")
    p05, p50, p95 = (float(np.percentile(y, q)) for q in (5, 50, 95))
    ymin, ymax = float(np.min(y)), float(np.max(y))
    scale = max(abs(p05), abs(p50), abs(p95), abs(ymin), abs(ymax), np.finfo(float).tiny)
    spread = p95 - p05
    relative_spread = spread / scale
    diag = {
        "n": int(y.size), "mean": float(np.mean(y)), "variance": float(np.var(y)), "std": float(np.std(y)),
        "min": ymin, "max": ymax, "p05": p05, "p50": p50, "p95": p95,
        "p95_p05_spread": float(spread), "relative_spread": float(relative_spread),
        "output_percentiles": {"p05": p05, "p50": p50, "p95": p95},
        "estimability_status": "estimable_candidate",
    }
    if bounds is not None:
        lower, upper = map(float, bounds)
        tol = 1e-8 * max(1.0, abs(lower), abs(upper))
        lower_mass = float(np.mean(y <= lower + tol))
        upper_mass = float(np.mean(y >= upper - tol))
        diag["boundary"] = {"lower": lower, "upper": upper, "tolerance": tol,
                            "lower_mass": lower_mass, "upper_mass": upper_mass}
        if max(lower_mass, upper_mass) >= 0.95:
            diag["estimability_status"] = "non_estimable_boundary_pileup"
            return diag
    # Relative P05-P95 spread avoids classifying a small-magnitude but proportionally
    # variable output as constant. 1e-8 is a numerical-identifiability threshold.
    if relative_spread <= 1e-8:
        diag["estimability_status"] = "non_estimable_low_variance"
    return diag


def run_design(names: Sequence[str], f: Callable[[Dict[str, np.ndarray]], Dict[str, np.ndarray]], outputs: Sequence[str], st, n_start: int, n_max: int, seed: int, label: str,
               log=_say, diagnostic_outputs: Sequence[str] = (), output_bounds: Dict[str, tuple] | None = None) -> Dict[str, object]:
    """Evaluate Saltelli blocks until estimable outputs converge; preserve diagnostics for boundary-piled outputs."""
    if n_start < 2 or n_max < n_start or (n_start & (n_start - 1)) or (n_max & (n_max - 1)):
        raise SobolError("n_start and n_max must be powers of two with 2 <= n_start <= n_max")
    if not outputs or len(set(outputs)) != len(outputs) or set(outputs) & set(diagnostic_outputs):
        raise SobolError("outputs must be unique and disjoint from diagnostic_outputs")
    tracked = list(outputs) + list(diagnostic_outputs)
    k = len(names)
    pr = {"num_vars": k, "names": list(names), "bounds": [[0.0, 1.0]] * k}
    X = SS.sample(pr, n_max, calc_second_order=False, scramble=True, seed=seed)
    per = k + 2
    Y = {o: np.full(len(X), np.nan) for o in tracked}
    done, N = 0, n_start
    t0 = time.time()
    res: Dict[str, object] = {}
    pending: Dict[str, str | None] = {o: None for o in outputs}
    while True:
        a, b = done * per, N * per
        out = f({names[j]: X[a:b, j] for j in range(k)})
        if not isinstance(out, dict):
            raise SobolError(f"{label}: model must return a dictionary of output arrays")
        for o in tracked:
            if o not in out:
                raise SobolError(f"{label}: model did not return required output {o!r}")
            values = np.asarray(out[o], dtype=float)
            if values.shape != (b - a,):
                raise SobolError(f"{label} {o}: expected output shape {(b - a,)}, got {values.shape}")
            if not np.isfinite(values).all():
                raise SobolError(f"{label} {o}: non-finite values in the design block")
            Y[o][a:b] = values
        done = N
        conv: Dict[str, object] = {}
        for o in outputs:
            y = Y[o][: N * per]
            diag = _output_diagnostics(y, (output_bounds or {}).get(o))
            candidate = str(diag["estimability_status"])
            if candidate.startswith("non_estimable_"):
                confirmed = pending[o] == candidate
                pending[o] = candidate
                status = candidate if confirmed else f"pending_{candidate}"
                conv[o] = {**diag, "estimable": False, "estimability_status": status,
                           "converged": None if confirmed else False,
                           "convergence_status": "not_applicable" if confirmed else "pending_estimability_check"}
                continue
            pending[o] = None
            full = analyze(names, y, N, st, seed)
            half_y = y[: (N // 2) * per]
            half_diag = _output_diagnostics(half_y, (output_bounds or {}).get(o))
            if str(half_diag["estimability_status"]).startswith("non_estimable_"):
                delta = None
                half = {"n": N // 2, "estimability_status": half_diag["estimability_status"]}
                convergence_status = "half_sample_not_estimable"
                converged = False
            else:
                half = analyze(names, y, N // 2, st, seed)
                delta = max(abs(full["ST"][nm] - half["ST"][nm]) for nm in names)
                converged = bool(np.isfinite(delta) and delta < st.convergence_tolerance)
                convergence_status = "converged" if converged else "not_converged"
            conv[o] = {**diag, **full, "estimable": True, "estimability_status": "estimable",
                       "max_abs_delta_ST_half_to_full": float(delta), "converged": converged,
                       "convergence_status": convergence_status, "half": half}
        res = conv
        deltas = ", ".join(
            f"{o} {conv[o]['max_abs_delta_ST_half_to_full']:.3f}"
            if isinstance(conv[o].get("max_abs_delta_ST_half_to_full"), (int, float)) and np.isfinite(conv[o]["max_abs_delta_ST_half_to_full"])
            else f"{o} {conv[o].get('estimability_status', conv[o].get('convergence_status', 'not available'))}"
            for o in outputs
        )
        log(f"   {label}: N={N} ({N * per} evaluations, {time.time() - t0:.0f}s) {deltas}")
        ready = all(
            (str(c.get("estimability_status", "")).startswith("non_estimable_") and c.get("converged") is None)
            or c.get("converged") is True
            for c in conv.values()
        )
        if ready or N >= n_max:
            break
        N *= 2
    for o in outputs:
        r = res[o]
        if r.get("estimability_status", "").startswith("pending_non_estimable_"):
            r["estimability_status"] = "undetermined_" + r["estimability_status"][len("pending_"):]
            r["convergence_status"] = "not_applicable"
            r["converged"] = None
        elif r.get("estimable"):
            if not r.get("converged") and r.get("convergence_status") != "half_sample_not_estimable":
                r["convergence_status"] = "not_converged_at_n_max"
            r["variance_sum_S1_ok"] = bool(r["sum_S1"] <= 1.0 + st.sum_s1_tolerance)
    diagnostics = {}
    for o in diagnostic_outputs:
        y = Y[o][: N * per]
        d = _output_diagnostics(y)
        d["n_final"] = N
        if np.all(np.isin(y, [0.0, 1.0])):
            d["count_true"] = int(np.count_nonzero(y == 1.0))
            d["count_false"] = int(np.count_nonzero(y == 0.0))
            d["fraction_true"] = float(np.mean(y == 1.0))
        diagnostics[o] = d
    return {"factors": list(names), "n_final": N, "evaluations": N * per, "seed": seed,
            "outputs": res, "diagnostics": diagnostics}


def seed_of(rng: RunRng, iso: str, tech: str, name: str) -> int:
    return int(rng.stream(iso, tech, name).integers(0, 2**31 - 1))


# ---------------------------------------------------------------------------------------------------------------------------------------------
# potential and LCOE (per country x technology)
# ---------------------------------------------------------------------------------------------------------------------------------------------

def potential_part(model: M.CountryModel, st, rng: RunRng, iso: str, tech: str, log=_say) -> Dict[str, object]:
    names = list(M.POT_FACTORS) + list(M.ECON_FACTORS)

    def f(q):
        d11 = model.pot_values(tech, q)
        ec = model.econ_values(tech, q)
        r = model.potential_and_lcoe(tech, d11, ec, st.chunk_draws)
        return {"available_area_km2": r["available_area_km2"], "gw": r["gw"],
                "twh_yr": r["twh_yr"], "lcoe_median": r["lcoe_median"]}
    res = run_design(names, f, ("available_area_km2", "gw", "twh_yr", "lcoe_median"), st,
                     st.n_start, st.n_max, seed_of(rng, iso, tech, "sobol_potential"),
                     f"{iso} {tech} potential/LCOE", log)
    structural = list(M.ECON_FACTORS)
    res["structural_zero"] = {o: structural for o in ("available_area_km2", "gw", "twh_yr")}
    res["structural_zero"]["note"] = "technical area, capacity and energy do not use economic factors; zero effects are structural, not estimated"
    return res


# ---------------------------------------------------------------------------------------------------------------------------------------------
# displacement at the reference budget (per country, both technologies)
# ---------------------------------------------------------------------------------------------------------------------------------------------

def displacement_part(model: M.CountryModel, st, rng: RunRng, iso: str, log=_say) -> Dict[str, object]:
    econ = [x for x in M.ECON_FACTORS if x != "fom"]
    names = list(M.POT_FACTORS) + econ + list(M.DISP_EXTRA)
    budget = st.reference_budget_pct_gdp / 100.0 * model.gdp_usd

    def f(q):
        n = len(q["rho"])
        d11 = {t: model.pot_values(t, q) for t in TECHS}
        ec = {t: model.econ_values(t, {**q, "fom": q["rho"]}, fom_default=True) for t in TECHS}
        firm = {t: model.firming_values(t, q["firming"]) for t in TECHS}
        eff, cf_u, efc, efg = model.thermal_values(q["thermal_efficiency"], q["fleet_cf"], q["emission_factor"])
        t0 = time.time()
        step = max(1, n // 20)
        return model.displacement(d11, ec, firm, eff, cf_u, efc, efg, budget,
                                  log=lambda i, nn: log(f"      {iso} displacement: {i + 1}/{nn} ({time.time() - t0:.0f}s)") if (i + 1) % step == 0 else None)
    res = run_design(names, f, ("disp_share", "co2_mt_yr", "energy_twh"), st,
                     st.n_start_displacement, st.n_max_displacement,
                     seed_of(rng, iso, "both", "sobol_displacement"), f"{iso} displacement", log,
                     diagnostic_outputs=("saturated",), output_bounds={"disp_share": (0.0, 1.0)})
    res["reference_budget_usd_bn_yr"] = budget / 1e9
    res["reference_budget_pct_gdp"] = st.reference_budget_pct_gdp
    res["design_note"] = "group sensitivity: solar PV and onshore wind factors of the same name share one quantile; displacement energy is annual renewable energy purchased; saturated is diagnostic-only (unused budget after all purchasable stock is exhausted)"
    return res


# ---------------------------------------------------------------------------------------------------------------------------------------------
# variance decomposition of the spatial LCOE (R4.3)
# ---------------------------------------------------------------------------------------------------------------------------------------------

def decomposition_part(model: M.CountryModel, st, rng: RunRng, iso: str, tech: str) -> Dict[str, object]:
    """Y = LCOE(cell, economic draw): cells drawn from the area weights of the joint table at the central parameters, economic parameters from the triangular ranges.
    S_econ = Var_e(E_m Y) / Var(Y); S_loc = Var_m(E_e Y) / Var(Y); S_CF and S_distance by the conditional means given the CF bin and the distance bin (the two are dependent in the
    joint table, so they need not add to S_loc); the remainder is the interaction between location and economic parameters. Intervals by bootstrap over cells and draws."""
    from gfb.economics import lcoe as E

    gen = rng.stream(iso, tech, "sobol_decomposition")
    s = model.t[tech]["stock"]
    w = s.j / s.j.sum()
    cells = gen.choice(len(w), size=st.decomposition_cells, p=w)
    cf, dist = s.cf[cells], s.dist[cells]
    q = {k: gen.uniform(size=st.decomposition_draws) for k in M.ECON_FACTORS}
    ec = model.econ_values(tech, q)
    Y = E.lcoe_matrix(ec, cf, dist)                                  # (draws, cells)

    def shares(Yb, cfb, db):
        V = Yb.var()
        s_econ = Yb.mean(axis=1).var() / V
        s_loc = Yb.mean(axis=0).var() / V
        out = {"econ": s_econ, "location": s_loc, "interaction": 1.0 - s_econ - s_loc}
        for nm, v in (("cf", cfb), ("distance", db)):
            edges = np.quantile(v, np.linspace(0, 1, st.decomposition_bins + 1))
            idx = np.clip(np.searchsorted(edges, v, side="right") - 1, 0, st.decomposition_bins - 1)
            cm = Yb.mean(axis=0)
            gm = np.array([cm[idx == b].mean() if (idx == b).any() else np.nan for b in range(st.decomposition_bins)])
            cnt = np.array([(idx == b).sum() for b in range(st.decomposition_bins)], dtype=float)
            ok = np.isfinite(gm)
            mu = (gm[ok] * cnt[ok]).sum() / cnt[ok].sum()
            out[nm] = float((cnt[ok] * (gm[ok] - mu) ** 2).sum() / cnt[ok].sum() / V)
        return {k: float(v) for k, v in out.items()}
    base = shares(Y, cf, dist)
    boots = {k: [] for k in base}
    for _ in range(st.bootstrap_resamples):
        ri = gen.integers(0, Y.shape[0], Y.shape[0])
        ci = gen.integers(0, Y.shape[1], Y.shape[1])
        r = shares(Y[ri][:, ci], cf[ci], dist[ci])
        for k in r:
            boots[k].append(r[k])
    a = (1.0 - st.confidence_level) / 2.0
    ci_ = {k: [float(np.quantile(v, a)), float(np.quantile(v, 1 - a))] for k, v in boots.items()}
    return {"cells": st.decomposition_cells, "draws": st.decomposition_draws, "shares": base, "conf": ci_, "lcoe_variance": float(Y.var()), "lcoe_mean": float(Y.mean()),
            "note": "S_CF and S_distance are conditional-mean shares (dependent inputs); S_location is the effect of the cell as a whole"}


# ---------------------------------------------------------------------------------------------------------------------------------------------
# independence of the D-17 streams
# ---------------------------------------------------------------------------------------------------------------------------------------------

def independence_part(s, rng: RunRng) -> Dict[str, object]:
    from scipy.stats import spearmanr


    st = s.sensitivity
    isos = [c.iso3 for c in s.countries]
    analyses = ["parametric_mc_triangular", "lcoe_triangular", "competitiveness_triangular", "retirement_triangular"]
    keys = [(i, t, a) for i in isos for t in TECHS for a in analyses]
    keys = keys[: st.independence_streams]
    draws = np.column_stack([rng.stream(i, t, a).random(st.independence_draws) for (i, t, a) in keys])
    rho = spearmanr(draws).statistic
    off = rho[~np.eye(len(keys), dtype=bool)]
    # pattern of the A code (PORT_MAP G-10): two calls of default_rng(42).triangular with different parameters are rank-correlated (the same uniform stream is transformed)
    a42 = np.random.default_rng(42).triangular(0.0, 1.0, 3.0, st.independence_draws)
    b42 = np.random.default_rng(42).triangular(10.0, 20.0, 50.0, st.independence_draws)
    rank_ab = float(spearmanr(a42, b42).statistic)
    mx = float(np.max(np.abs(off)))
    return {"streams": len(keys), "draws": st.independence_draws, "max_abs_rank_correlation": mx, "mean_abs_rank_correlation": float(np.mean(np.abs(off))),
            "threshold": st.independence_max_abs_rank_corr, "passed": bool(mx < st.independence_max_abs_rank_corr),
            "same_seed_pattern_of_A": {"spearman_between_default_rng42_triangular_calls": rank_ab,
                                       "interpretation": "two calls of default_rng(42).triangular with distinct parameters return monotone transforms of the same uniform stream (rank correlation 1): independent variables must not share a seed; the D-17 streams of GFB do not"}}


# ---------------------------------------------------------------------------------------------------------------------------------------------

def _atomic_json(path: Path, doc: Dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(doc, indent=1), encoding="utf-8")
    tmp.replace(path)


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def _run_metadata(root: Path, run_id: str, settings) -> Dict[str, object]:
    tracked = ["src/gfb/sensitivity/sobol.py", "src/gfb/sensitivity/model.py", "src/gfb/sensitivity/report14.py",
               "src/gfb/core/schemas.py", "src/gfb/core/rng.py", "src/gfb/potential/numbers.py",
               "src/gfb/suitability/core.py", "config/settings.yaml", "config/parameters.yaml", "config/economics.yaml"]
    missing = [name for name in tracked if not (root / name).is_file()]
    if missing:
        raise SobolError(f"provenance files not found: {', '.join(missing)}")
    hashes = {name: _sha256(root / name) for name in tracked}
    head_reason = None
    try:
        head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, capture_output=True, text=True, check=True).stdout.strip()
        dirty = bool(subprocess.run(["git", "status", "--porcelain"], cwd=root, capture_output=True, text=True, check=True).stdout.strip())
    except (OSError, subprocess.CalledProcessError) as exc:
        head, dirty = None, None
        detail = (getattr(exc, "stderr", None) or "").strip()
        head_reason = f"{type(exc).__name__}: {detail or exc}"
        _say(f"WARNING: git head and dirty state unavailable ({head_reason})")
    try:
        salib_version = importlib.metadata.version("SALib")
    except importlib.metadata.PackageNotFoundError:
        salib_version = "unknown"
    return {"run_id": run_id, "created_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "root_seed": int(settings.rng.root_seed), "expected_countries": [c.iso3 for c in settings.countries],
            "python_version": platform.python_version(),
            "numpy_version": np.__version__, "SALib_version": salib_version, "bit_generator": "PCG64",
            "git_head": head, "git_head_unavailable_reason": head_reason, "git_dirty": dirty, "sha256": hashes}


def main(argv=None) -> int:
    root = Path(__file__).resolve().parents[3]
    ap = argparse.ArgumentParser()
    ap.add_argument("--countries", default="")
    ap.add_argument("--parts", default="independence,decomposition,potential,displacement")
    ap.add_argument("--run-id", default="", help="reuse one run id across partial country/analysis batches")
    a = ap.parse_args(argv)
    s = load_settings(root / "config" / "settings.yaml")
    params, _ = load_parameters(root / "config" / "parameters.yaml")
    ep, _ = load_parameters(root / "config" / "economics.yaml")
    rng = RunRng(s.rng.root_seed)
    qc = s.data_dir("outputs") / "qc"
    run_id = a.run_id or (datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + f"_{os.getpid()}")
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", run_id) or run_id in {".", ".."}:
        raise SobolError("run-id may contain only letters, digits, dot, underscore and hyphen")
    run_dir = qc / "c14_runs" / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    metadata = _run_metadata(root, run_id, s)
    metadata_path = run_dir / "run_metadata.json"
    if metadata_path.is_file():
        previous = json.loads(metadata_path.read_text(encoding="utf-8"))
        if previous.get("sha256") != metadata["sha256"] or previous.get("root_seed") != metadata["root_seed"]:
            raise SobolError(f"run id {run_id!r} already exists with different code/config hashes; choose a new run id")
        metadata = previous
    else:
        _atomic_json(metadata_path, metadata)
    parts = [x.strip() for x in a.parts.split(",") if x.strip()]
    allowed = {"independence", "decomposition", "potential", "displacement"}
    if not parts or not set(parts) <= allowed:
        raise SobolError(f"parts must be a non-empty subset of {sorted(allowed)}")
    gdp = gdp_latest(s)
    if "independence" in parts:
        r = independence_part(s, rng)
        _atomic_json(run_dir / "sobol_independence.json", r)
        write_rng_manifest(run_dir / "sobol_rng_manifest_independence.json", rng.manifest())
        _say(f"independence: max |rank corr| {r['max_abs_rank_correlation']:.4f} (threshold {r['threshold']}); passed {r['passed']}")
    selected = [x for x in a.countries.split(",") if x] or [c.iso3 for c in s.countries]
    configured = {c.iso3 for c in s.countries}
    if not set(selected) <= configured:
        raise SobolError(f"unknown country codes: {sorted(set(selected) - configured)}")
    for iso in selected:
        path = run_dir / f"sobol_{iso}.json"
        out = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {"country": iso, "run_id": run_id}
        _say(f"== {iso}")
        model = M.CountryModel(s, params, ep, iso, gdp[iso][1], with_units="displacement" in parts)
        if "decomposition" in parts:
            out["decomposition"] = {t: decomposition_part(model, s.sensitivity, rng, iso, t) for t in TECHS}
            for tech in TECHS:
                d = out["decomposition"][tech]["shares"]
                _say(f"   {iso} {tech} LCOE variance: econ {d['econ']:.2f}, location {d['location']:.2f} (CF {d['cf']:.2f}, distance {d['distance']:.2f}), interaction {d['interaction']:.2f}")
            _atomic_json(path, out)
        if "potential" in parts:
            out.setdefault("potential", {})
            for tech in TECHS:
                out["potential"][tech] = potential_part(model, s.sensitivity, rng, iso, tech)
                _atomic_json(path, out)
        if "displacement" in parts:
            out["displacement"] = displacement_part(model, s.sensitivity, rng, iso)
            _atomic_json(path, out)
        current = rng.manifest()
        current["streams"] = [x for x in current.get("streams", []) if x["country"] == iso]
        mp = run_dir / f"sobol_rng_manifest_{iso}.json"
        write_rng_manifest(mp, current)
    _say(f"DONE | RUN_DIR={run_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
