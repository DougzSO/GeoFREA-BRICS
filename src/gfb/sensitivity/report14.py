"""Command 14 report for one isolated C14 run directory."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from gfb.core.config import load_settings
from gfb.economics.propose import ISO
from gfb.sensitivity.model import INERT, LABELS

TECH_NAME = {"solar_pv": "solar PV", "wind_onshore": "onshore wind"}
OUT_NAME = {
    "available_area_km2": "available technical area (km2)",
    "gw": "technical potential (GW)",
    "twh_yr": "technical energy (TWh/yr)",
    "lcoe_median": "median LCOE of available area (USD/MWh)",
    "disp_share": "fossil generation displaced at reference budget (%)",
    "co2_mt_yr": "avoided emissions at reference budget (MtCO2/yr)",
    "energy_twh": "renewable energy purchased at reference budget (TWh/yr)",
}


def _top(r, factors, k=4):
    if not r.get("estimable", True) or "ST" not in r:
        return "not estimable; no Sobol ranking"
    ranked = sorted(((r["ST"].get(f, float("nan")), f) for f in factors), reverse=True)
    items = []
    for value, factor in ranked:
        if not value == value or value < 0.01:
            continue
        st_ci = r.get("ST_conf", {}).get(factor, float("nan"))
        s1 = r.get("S1", {}).get(factor, float("nan"))
        s1_ci = r.get("S1_conf", {}).get(factor, float("nan"))
        items.append(f"{LABELS.get(factor, factor)}: ST {value:.2f}±{st_ci:.2f}, S1 {s1:.2f}±{s1_ci:.2f}")
        if len(items) >= k:
            break
    return "; ".join(items) or "none above 0.01"


def _fmt_percentiles(r, scale=1.0, suffix=""):
    p = r.get("output_percentiles", {})
    if not p:
        return "n/a"
    return " / ".join(f"{p[q] * scale:,.3g}" for q in ("p05", "p50", "p95")) + suffix


def _row_status(r):
    status = r.get("estimability_status", "legacy-estimated")
    conv = r.get("convergence_status", "converged" if r.get("converged") else "not reported")
    if r.get("estimable", True):
        return f"estimable; {conv}"
    return status.replace("_", " ")


def main(argv=None) -> int:
    root = Path(__file__).resolve().parents[3]
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dir", required=True, help="outputs/qc/c14_runs/<run-id>")
    ap.add_argument("--output", default="", help="optional report path; defaults to RESULTS_C14.md inside the run directory")
    a = ap.parse_args(argv)
    run_dir = Path(a.run_dir).resolve()
    if not run_dir.is_dir():
        raise FileNotFoundError(f"C14 run directory not found: {run_dir}")
    s = load_settings(root / "config" / "settings.yaml")
    st = s.sensitivity
    sj = {}
    for iso in ISO:
        p = run_dir / f"sobol_{iso}.json"
        if p.is_file():
            sj[iso] = json.loads(p.read_text(encoding="utf-8"))
    metadata_path = run_dir / "run_metadata.json"
    metadata = json.loads(metadata_path.read_text(encoding="utf-8")) if metadata_path.is_file() else {}
    expected_countries = metadata.get("expected_countries", list(ISO))
    missing_country_files = [iso for iso in expected_countries if iso not in sj]
    coverage = "complete country files present" if not missing_country_files else "partial run; missing country files: " + ", ".join(missing_country_files)
    lines = [
        "# Command 14: global sensitivity (Sobol)",
        f"Run: `{metadata.get('run_id', run_dir.name)}`. Run directory: `{run_dir}`.",
        f"Coverage: {coverage}.",
        f"Environment: Python {metadata.get('python_version', 'not recorded')}, NumPy {metadata.get('numpy_version', 'not recorded')}, SALib {metadata.get('SALib_version', 'not recorded')}; Git HEAD `{metadata.get('git_head', 'not recorded')}`; dirty working tree `{metadata.get('git_dirty', 'not recorded')}`.",
        f"Saltelli design without second order; N doubled from {st.n_start} (displacement {st.n_start_displacement}) up to configured maxima {st.n_max}/{st.n_max_displacement}. Convergence requires the largest absolute change in ST between N/2 and N below {st.convergence_tolerance:g}. SALib S1/ST confidence values are bootstrap half-widths ({st.bootstrap_resamples} resamples; {int(100 * st.confidence_level)}% confidence).",
        "Not sampled because they do not enter these target outputs: " + "; ".join(f"{k.replace('_', ' ')} ({v})" for k, v in INERT.items()) + ".",
        "Non-estimable outputs retain distribution and variance diagnostics but are deliberately excluded from Sobol ranking. Boundary pile-up is flagged when at least 95% of draws fall within 1e-8 of a declared physical bound; near-constant outputs are flagged when relative P05-P95 spread is at most 1e-8.",
        "## Technical potential and median LCOE (country × technology)",
        "| Country | Technology | Output | P05 / P50 / P95 | N | Status | ΔST (N/2→N) | Sum S1 | Leading factors (ST ± CI; S1 ± CI) |",
        "|---|---|---|---:|---:|---|---:|---:|---|",
    ]
    for iso in ISO:
        for tech, d in sj.get(iso, {}).get("potential", {}).items():
            structural = d.get("structural_zero", {})
            for output in ("available_area_km2", "gw", "twh_yr", "lcoe_median"):
                r = d.get("outputs", {}).get(output)
                if not r:
                    continue
                zero = structural.get(output, structural.get("gw", [])) if isinstance(structural, dict) else []
                factors = [f for f in d.get("factors", []) if f not in zero]
                delta = r.get("max_abs_delta_ST_half_to_full")
                delta_s = f"{delta:.3f}" if isinstance(delta, (int, float)) else "n/a"
                sum_s1 = f"{r['sum_S1']:.2f}" if "sum_S1" in r else "n/a"
                lines.append(f"| {iso} | {TECH_NAME.get(tech, tech)} | {OUT_NAME[output]} | {_fmt_percentiles(r)} | {d.get('n_final', r.get('n', 'n/a'))} | {_row_status(r)} | {delta_s} | {sum_s1} | {_top(r, factors)} |")
    lines += [
        "", "## Displacement at the reference budget (D-55)",
        "Group sensitivity: solar PV and onshore wind factors of the same name share the same quantile. Displacement energy is the annual renewable energy purchased through the purchase pass; it is distinct from technical potential energy.",
        "| Country | Output | P05 / P50 / P95 | N | Status | ΔST (N/2→N) | Sum S1 | Leading factors (ST ± CI; S1 ± CI) |",
        "|---|---|---:|---:|---|---:|---:|---|",
    ]
    for iso in ISO:
        d = sj.get(iso, {}).get("displacement")
        if not d:
            continue
        for output in ("disp_share", "co2_mt_yr", "energy_twh"):
            r = d.get("outputs", {}).get(output)
            if not r:
                continue
            scale, suffix = (100.0, "%") if output == "disp_share" else (1.0, "")
            delta = r.get("max_abs_delta_ST_half_to_full")
            delta_s = f"{delta:.3f}" if isinstance(delta, (int, float)) else "n/a"
            sum_s1 = f"{r['sum_S1']:.2f}" if "sum_S1" in r else "n/a"
            lines.append(f"| {iso} | {OUT_NAME[output]} | {_fmt_percentiles(r, scale, suffix)} | {d.get('n_final', r.get('n', 'n/a'))} | {_row_status(r)} | {delta_s} | {sum_s1} | {_top(r, d.get('factors', []))} |")
        sat = d.get("diagnostics", {}).get("saturated")
        if sat:
            lines.append(f"\n{iso} saturated diagnostic: {sat.get('count_true', 'n/a')} of {sat.get('n', 'n/a')} draws ({100 * sat.get('fraction_true', float('nan')):.1f}%) exhausted purchasable stock before the cumulative budget was fully spent; this is not a displacement-share index.")
    lines += ["", "## Variance decomposition of spatial LCOE", "| Country | Technology | Economic parameters | Location | Resource (CF) | Connection (distance) | Interaction |", "|---|---|---:|---:|---:|---:|---:|"]
    for iso in ISO:
        for tech, d in sj.get(iso, {}).get("decomposition", {}).items():
            sh, ci = d["shares"], d["conf"]
            def cell(key):
                return f"{sh[key]:.2f} ({ci[key][0]:.2f}–{ci[key][1]:.2f})"
            lines.append(f"| {iso} | {TECH_NAME.get(tech, tech)} | {cell('econ')} | {cell('location')} | {cell('cf')} | {cell('distance')} | {cell('interaction')} |")
    ind_path = run_dir / "sobol_independence.json"
    if ind_path.is_file():
        ind = json.loads(ind_path.read_text(encoding="utf-8"))
        lines += ["", "## Independence of D-17 streams", f"{ind['streams']} streams × {ind['draws']} draws: maximum absolute rank correlation {ind['max_abs_rank_correlation']:.4f}; mean {ind['mean_abs_rank_correlation']:.4f}; threshold {ind['threshold']}; passed={ind['passed']}."]
    manifest_files = sorted(p.name for p in run_dir.glob("sobol_rng_manifest*.json"))
    lines += ["", "## Reproducibility files", f"Run metadata: `run_metadata.json`. Per-country RNG manifests: {', '.join(f'`{x}`' for x in manifest_files) if manifest_files else 'not yet written'}.", "Historical `outputs/qc/sobol_*.json` and `docs/RESULTS_C14.md` were not used or modified by this report."]
    output = Path(a.output).resolve() if a.output else run_dir / "RESULTS_C14.md"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"REPORT={output}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
