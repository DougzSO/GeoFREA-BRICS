"""Command 11: technical potential with parametric uncertainty, potential x minimum-CF curve and sanity checks.

``python -m gfb.potential.mc [--countries ZAF,BRA] [--no-figures]``

Reads the tables of ``gfb.potential.tables``. Every parameter varies between its low and high with its mode at the central
(``potential.mc.distribution``; the alternative distribution is run too, OQ-27): usable fractions per land-cover class (D-39), power density (D-37), slope
limit (D-28), water buffer (D-33), minimum capacity factor (D-41); the protection scenario is categorical (D-31). Independent draws per country x
technology from the D-17 streams. Output: technical capacity (GW) and energy (TWh/yr = rho x sum(A f CF) x 8760 h) P5/P50/P95, the curve potential x minimum CF with
the other parameters drawn, and the sanity tests (P5 above the installed capacity of Ember; ceiling of the Lopez-style definition; published national potentials of
``config/published_potentials.yaml``). A failed sanity test stops the command after the report is written.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import json
import sys
from pathlib import Path

import numpy as np
import yaml

from gfb.core import restrictive as restrictive_skip
from gfb.core.config import load_parameters, load_settings
from gfb.core.rng import RunRng, write_rng_manifest
from gfb.criteria.run import TECHS
from gfb.harmonize import landcover as LC
from gfb.potential import tables as T

CODES = list(LC.CLASS_CODES)
CEILING_CLASSES = (20, 30, 40, 60)       # Lopez-style ceiling (Command 8d): usable fraction 1 on the classes that are not structural zeros for solar


class SanityError(Exception):
    pass


def _say(msg: str) -> None:
    print(msg, flush=True)


def _draw(rng: np.random.Generator, dist: str, low: float, central: float, high: float, n: int) -> np.ndarray:
    if high <= low:
        return np.full(n, central, dtype=np.float64)
    if dist == "triangular":
        return rng.triangular(low, central, high, n)
    return rng.uniform(low, high, n)


def param_ranges(params, tech: str) -> dict[str, tuple[float, float, float]]:
    def r(name):
        p = params[name]
        if p.status == "OPEN":                                          # D-38 safeguard: no capacity from a parameter without a source, even with a provisional range
            raise ValueError(f"{name} is OPEN (D-38); close it before Command 11")
        if p.low is None or p.high is None:
            raise ValueError(f"{name} has no low/high (status {p.status}); close it before Command 11")
        return float(p.low), float(p.central), float(p.high)
    out = {"rho": r(f"power_density.{tech}"), "slope": r(f"terrain.slope_exclusion_limit_deg.{tech}"), "water": r("water.exclusion_buffer_km"),
           "theta": r(f"resource.cf_min.{tech}")}
    for c in CODES:
        out[f"u{c}"] = r(f"landcover.usable.{tech}.c{c}")
    return out


def draw_parameters(rng: np.random.Generator, dist: str, ranges, probs: dict[str, float], n: int) -> dict[str, np.ndarray]:
    d = {k: _draw(rng, dist, *v, n) for k, v in ranges.items() if k != "theta"}
    d["theta"] = _draw(rng, dist, *ranges["theta"], n)
    p_order = list(T.SCENARIOS)
    d["p"] = rng.choice(len(p_order), size=n, p=[probs[s] for s in p_order])
    d["u"] = np.column_stack([d[f"u{c}"] for c in CODES])
    return d


def run_draws(tab, cum, d: dict[str, np.ndarray], theta: np.ndarray = None) -> dict[str, np.ndarray]:
    ev = T.evaluate(tab, cum, d["u"], d["p"], d["water"], d["slope"], d["theta"] if theta is None else theta)
    return {"gw": ev["area"] * d["rho"] / 1000.0, "twh": ev["energy"] * d["rho"] * T.HOURS_PER_YEAR / 1e6, "area_km2": ev["area"]}


def central_eval(tab, cum, ranges) -> dict[str, float]:
    def one(v):
        return np.array([v])
    u = np.array([[ranges[f"u{c}"][1] for c in CODES]])
    ev = T.evaluate(tab, cum, u, np.array([1]), one(ranges["water"][1]), one(ranges["slope"][1]), one(ranges["theta"][1]))
    rho = ranges["rho"][1]
    return {"area_km2": float(ev["area"][0]), "gw": float(ev["area"][0] * rho / 1000.0), "twh": float(ev["energy"][0] * rho * T.HOURS_PER_YEAR / 1e6)}


def ceiling_eval(tab, cum, ranges) -> dict[str, float]:
    def one(v):
        return np.array([v])
    u = np.array([[1.0 if c in CEILING_CLASSES else ranges[f"u{c}"][1] for c in CODES]])
    ev = T.evaluate(tab, cum, u, np.array([1]), one(ranges["water"][1]), one(ranges["slope"][1]), one(0.0))
    rho = ranges["rho"][1]
    return {"gw": float(ev["area"][0] * rho / 1000.0), "twh": float(ev["energy"][0] * rho * T.HOURS_PER_YEAR / 1e6)}


def summarize(x: np.ndarray, pcts: list[float]) -> dict[str, float]:
    """Percentiles and mean of the defined draws. A draw is undefined (NaN) only for the restrictive scenario of a skipped
    country (L-57); the count of defined draws is reported, and with none the values are None, never a number."""
    ok = x[np.isfinite(x)]
    meta = {"n_valid": int(ok.size), "n_draws": int(x.size)}
    if ok.size == 0:
        return {f"p{int(p):02d}": None for p in pcts} | {"mean": None} | meta
    q = np.percentile(ok, pcts)
    return {f"p{int(p):02d}": float(v) for p, v in zip(pcts, q, strict=True)} | {"mean": float(ok.mean())} | meta


def percentiles_defined(x: np.ndarray, pcts: list[float]) -> np.ndarray:
    """Percentiles of the defined draws (undefined only for the restrictive scenario of a skipped country, L-57); NaN row when none is defined."""
    ok = x[np.isfinite(x)]
    return np.percentile(ok, pcts) if ok.size else np.full(len(pcts), np.nan)


def read_ember(settings) -> dict[tuple[str, str], tuple[int, float]]:
    iso = [c.iso3 for c in settings.countries]
    acc: dict[tuple[str, str], dict[int, float]] = {}
    with gzip.open(settings.data_dir("raw_new") / "ember" / "release_generation_yearly_global.csv.gz", "rt", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["ISO 3 code"] in iso and r["Electricity source"] in ("Solar", "Wind") and r["Capacity (GW)"]:
                acc.setdefault((r["ISO 3 code"], "solar_pv" if r["Electricity source"] == "Solar" else "wind_onshore"), {})[int(r["Year"])] = float(r["Capacity (GW)"])
    return {k: (max(v), v[max(v)]) for k, v in acc.items()}


def country_tech(settings, params, root: Path, iso: str, tech: str, rng: RunRng, ember, published, figures: bool, log=_say) -> dict[str, object]:
    mc = settings.potential.mc
    tab = T.load_tables(T.table_path(settings, iso, tech))
    cum = T.cumulative(tab)
    ranges = param_ranges(params, tech)
    out: dict[str, object] = {"ranges": {k: list(v) for k, v in ranges.items()}, "central": central_eval(tab, cum, ranges), "ceiling_lopez_style": ceiling_eval(tab, cum, ranges)}
    pcts = list(mc.percentiles)
    if restrictive_skip.is_skipped(iso):
        out["restrictive"] = restrictive_skip.NOT_COMPUTED          # the percentiles below are conditional on the permissive and central scenarios (n_valid)
    for label, dist in (("main", mc.distribution), ("alternative", mc.alternative_distribution)):
        gen = rng.stream(iso, tech, f"parametric_mc_{dist}")
        d = draw_parameters(gen, dist, ranges, mc.protected_scenario_probabilities, mc.n_draws)
        r = run_draws(tab, cum, d)
        out[label] = {"distribution": dist, "n_draws": mc.n_draws, "gw": summarize(r["gw"], pcts), "twh_yr": summarize(r["twh"], pcts), "area_km2": summarize(r["area_km2"], pcts)}
        if label == "main":
            d_main = d
    # curve: potential x minimum CF, the other parameters drawn once (common random numbers)
    step = settings.potential.curve_step
    thetas = np.arange(0.0, settings.potential.cf_bin_max + 1e-9, step)
    gw_q, twh_q = [], []
    n_c = len(d_main["rho"])
    for th in thetas:
        r = run_draws(tab, cum, d_main, np.full(n_c, th))
        gw_q.append(percentiles_defined(r["gw"], pcts))
        twh_q.append(percentiles_defined(r["twh"], pcts))
    out["curve"] = {"theta": thetas.tolist(), "percentiles": pcts, "gw": np.array(gw_q).tolist(), "twh_yr": np.array(twh_q).tolist(),
                    "literature_range": [ranges["theta"][0], ranges["theta"][2]], "central_theta": ranges["theta"][1]}
    # the literature range of the minimum CF: potential with the threshold fixed at its low, central and high (D-41)
    at = {}
    for name, th in zip(("low", "central", "high"), ranges["theta"], strict=True):
        r = run_draws(tab, cum, d_main, np.full(n_c, th))
        at[name] = {"theta": th, "gw": summarize(r["gw"], pcts), "twh_yr": summarize(r["twh"], pcts)}
    out["at_literature_theta"] = at
    # sanity
    y, inst = ember[(iso, tech)]
    checks = {"installed_gw": inst, "installed_year": y, "p05_over_installed": out["main"]["gw"]["p05"] / inst}
    failures = []
    if checks["p05_over_installed"] < 1.0:
        failures.append(f"P5 technical {out['main']['gw']['p05']:.1f} GW below installed {inst:.1f} GW")
    if out["main"]["gw"]["p95"] > out["ceiling_lopez_style"]["gw"] * (1 + 1e-9) and tech == "solar_pv":
        failures.append("P95 above the Lopez-style ceiling")
    pub = [e for e in published["potentials"] if e["country"] == iso and e["technology"] == tech]
    comp = []
    for e in pub:
        # an entry gives its range either in GW of capacity (gw_low/gw_high) or in TWh/yr of energy (twh_low/twh_high)
        unit, key = ("GW", "gw") if "gw_low" in e else ("TWh/yr", "twh_yr")
        lo, hi = (e["gw_low"], e["gw_high"]) if unit == "GW" else (e["twh_low"], e["twh_high"])
        c = out["main"][key]["p50"]
        dev = float(np.log10(c / np.sqrt(lo * hi)))
        comp.append({"source": e["source_key"], "kind": e["kind"], "unit": unit, "low": lo, "high": hi, "p50": c, "p50_over_low": c / lo, "p50_over_high": c / hi,
                     "log10_p50_over_geometric_mean": dev})
        if abs(dev) > published["tolerance_log10"]:
            failures.append(f"P50 {c:,.0f} {unit} is more than {published['tolerance_log10']:g} order of magnitude from {e['source_key']} ({lo:g}-{hi:g} {unit})")
    checks["published"] = comp
    out["sanity"] = checks | {"failures": failures}
    log(f"   {iso} {tech}: central {out['central']['gw']:,.0f} GW / {out['central']['twh']:,.0f} TWh; MC P5-P50-P95 "
        f"{out['main']['gw']['p05']:,.0f}-{out['main']['gw']['p50']:,.0f}-{out['main']['gw']['p95']:,.0f} GW; "
        f"{out['main']['twh_yr']['p05']:,.0f}-{out['main']['twh_yr']['p50']:,.0f}-{out['main']['twh_yr']['p95']:,.0f} TWh/yr; P5/installed {checks['p05_over_installed']:.1f}")
    if figures:
        curve_figure(settings, iso, tech, out)
    return out


def curve_figure(settings, iso: str, tech: str, res: dict[str, object]) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    c = res["curve"]
    th = np.array(c["theta"])
    fig, axs = plt.subplots(1, 2, figsize=(10, 4), dpi=110)
    for ax, key, unit in ((axs[0], "gw", "GW"), (axs[1], "twh_yr", "TWh/yr")):
        q = np.array(c[key])
        ax.fill_between(th, q[:, 0], q[:, 2], color="#9ecae1", label="P5-P95 (other parameters)")
        ax.plot(th, q[:, 1], color="#08519c", label="median")
        ax.axvspan(c["literature_range"][0], c["literature_range"][1], color="#fdae6b", alpha=0.4, label="literature range of the minimum CF")
        ax.axvline(c["central_theta"], color="#d94801", lw=1.0)
        ax.set_xlabel("minimum annual capacity factor")
        ax.set_ylabel(f"technical potential ({unit})")
        live = np.flatnonzero(q[:, 2] > 0.005 * q[:, 2].max())
        ax.set_xlim(0, th[min(len(th) - 1, live[-1] + 2)] if live.size else th[-1])
        ax.set_ylim(bottom=0)
    axs[0].legend(fontsize=7)
    fig.suptitle(f"{iso} {'solar PV' if tech == 'solar_pv' else 'onshore wind'}: technical potential x minimum capacity factor", fontsize=9)
    fig.tight_layout()
    d = settings.data_dir("figures") / "c11"
    d.mkdir(parents=True, exist_ok=True)
    fig.savefig(d / f"curve_{iso}_{tech}.png")
    plt.close(fig)


def main(argv=None) -> int:
    root = Path(__file__).resolve().parents[3]
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(root / "config" / "settings.yaml"))
    ap.add_argument("--parameters", default=str(root / "config" / "parameters.yaml"))
    ap.add_argument("--published", default=str(root / "config" / "published_potentials.yaml"))
    ap.add_argument("--countries", default="")
    ap.add_argument("--no-figures", action="store_true")
    a = ap.parse_args(argv)
    s = load_settings(Path(a.config))
    params, _ = load_parameters(Path(a.parameters))
    published = yaml.safe_load(Path(a.published).read_text(encoding="utf-8"))
    ember = read_ember(s)
    rng = RunRng(s.rng.root_seed)
    qc = s.data_dir("outputs") / "qc"
    fails = []
    for iso in [x for x in a.countries.split(",") if x] or [c.iso3 for c in s.countries]:
        _say(f"== {iso}: parametric potential")
        res = {"country": iso, "techs": {}}
        for t in TECHS:
            res["techs"][t] = country_tech(s, params, root, iso, t, rng, ember, published, not a.no_figures)
            fails += [(iso, t, f) for f in res["techs"][t]["sanity"]["failures"]]
        (qc / f"potential_{iso}.json").write_text(json.dumps(res, indent=1, default=float), encoding="utf-8")
    write_rng_manifest(qc / "potential_rng_manifest.json", rng.manifest())
    if fails:
        raise SanityError(f"sanity failed: {fails}")
    _say("DONE")
    return 0


if __name__ == "__main__":
    sys.exit(main())
