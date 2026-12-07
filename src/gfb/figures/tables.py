"""Generate manuscript and supplementary tables from GeoFREA-BRICS figure data."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from datetime import datetime
from pathlib import Path

import numpy as np

ISOS = ("BRA", "RUS", "IND", "CHN", "ZAF")
TECHS = ("solar_pv", "wind_onshore")
TECH_LABEL = {
    "solar_pv": "Solar PV",
    "wind_onshore": "Onshore wind",
}

def read_csv(path: Path, required: tuple[str, ...]) -> list[dict]:
    """Read a CSV file and validate the columns required by the table."""
    if not path.is_file():
        raise FileNotFoundError(f"Required source CSV not found: {path}")
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        headers = reader.fieldnames or []
        missing = sorted(set(required) - set(headers))
        if missing:
            raise ValueError(f"{path.name}: missing columns {missing}")
        return list(reader)

def number(value, *, required=True):
    """Parse a numeric value, optionally requiring a finite result."""
    if value is None or str(value).strip() == "":
        if required:
            raise ValueError("Required numeric value is empty")
        return None
    x = float(value)
    if not math.isfinite(x):
        if required:
            raise ValueError(f"Non-finite numeric value: {value}")
        return None
    return x

def qsummary(values):
    """Return percentile and central-value summaries for finite observations."""
    x = np.asarray([number(v, required=False) for v in values], dtype=float)
    x = x[np.isfinite(x)]
    if not x.size:
        raise ValueError("Cannot calculate summary: no finite values")
    q = np.quantile(x, [0.05, 0.50, 0.95])
    return {
        "n": int(x.size),
        "min": float(np.min(x)),
        "p05": float(q[0]),
        "p50": float(q[1]),
        "p95": float(q[2]),
        "max": float(np.max(x)),
    }

def sha256(path: Path) -> str:
    """Compute the SHA-256 digest of a file."""
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()

def write_csv(path: Path, fields: list[str], records: list[dict]):
    """Write table records to a CSV file with an explicit field order."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(records)

def tex_escape(value) -> str:
    """Escape characters with special meaning in LaTeX text."""
    s = str(value)
    replacements = {
        "\\": r"\textbackslash{}",
        "&": r"\&",
        "%": r"\%",
        "$": r"\$",
        "#": r"\#",
        "_": r"\_",
        "{": r"\{",
        "}": r"\}",
    }
    return "".join(replacements.get(ch, ch) for ch in s)

def emit_table(
    folder: Path,
    name: str,
    title: str,
    label: str,
    fields: list[str],
    headers: list[str],
    records: list[dict],
    display_rows: list[list[str]],
    note: str,
    wide=False,
):
    """Generate the manuscript table and its supporting data artifact."""
    if len(records) != len(display_rows):
        raise ValueError(f"{name}: data/display row count mismatch")

    write_csv(folder / f"{name}.csv", fields, records)

    # Markdown version for inspection and editing.
    md = [
        f"## {title}",
        "",
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(["---"] * len(headers)) + " |",
    ]
    for row in display_rows:
        md.append("| " + " | ".join(str(x).replace("|", r"\|") for x in row) + " |")
    md.extend(["", f"*Note.* {note}", ""])
    (folder / f"{name}.md").write_text("\n".join(md), encoding="utf-8")

    # LaTeX fragment. Requires booktabs; wide tables also require graphicx.
    align = "l" + "r" * (len(headers) - 1)
    env = "table*" if wide else "table"
    tex = [
        rf"\begin{{{env}}}[t]",
        r"\centering",
        r"\small",
        rf"\caption{{{tex_escape(title)}}}",
        rf"\label{{{label}}}",
    ]
    if wide:
        tex.append(r"\resizebox{\textwidth}{!}{%")
    tex.extend([
        rf"\begin{{tabular}}{{{align}}}",
        r"\toprule",
        " & ".join(tex_escape(x) for x in headers) + r" \\",
        r"\midrule",
    ])
    for row in display_rows:
        tex.append(" & ".join(tex_escape(x) for x in row) + r" \\")
    tex.extend([r"\bottomrule", r"\end{tabular}"])
    if wide:
        tex.append("}")
    tex.extend([
        r"\par\smallskip",
        r"\begin{minipage}{0.98\textwidth}",
        r"\footnotesize",
        r"\emph{Note.} " + tex_escape(note),
        r"\end{minipage}",
        rf"\end{{{env}}}",
        "",
    ])
    (folder / f"{name}.tex").write_text("\n".join(tex), encoding="utf-8")

def main():
    """Generate the manuscript tables from the current pipeline outputs."""
    parser = argparse.ArgumentParser(
        description="Generate versioned GeoFREA-BRICS manuscript tables."
    )
    parser.add_argument("--data-root", required=True, type=Path)
    args = parser.parse_args()

    data_root = args.data_root.resolve()
    manuscript = data_root / "figures" / "manuscript"
    data_dir = manuscript / "data"
    outputs = data_root / "outputs"

    if not data_dir.is_dir():
        raise FileNotFoundError(f"Figure CSV directory not found: {data_dir}")

    # Use consolidated global CSVs only. Country-specific CSVs are duplicates.
    source_names = [
        "fig3_potential_data.csv",
        "fig3_abatement_data.csv",
        "fig4_lcoe_map_data.csv",
        "fig5_data.csv",
        "fig7_data.csv",
        "fig8_d55_data.csv",
    ]
    sources = {name: data_dir / name for name in source_names}
    for _, path in sources.items():
        if not path.is_file():
            raise FileNotFoundError(f"Missing consolidated CSV: {path}")

    potential = read_csv(
        sources["fig3_potential_data.csv"],
        ("country", "tech", "minimum_cf", "gw_p05", "gw_p50",
         "gw_p95", "literature_low", "literature_high"),
    )
    abatement = read_csv(
        sources["fig3_abatement_data.csv"],
        ("country", "benchmark", "co2_p50_mt_yr", "displaced_share_pct"),
    )
    lcoe = read_csv(
        sources["fig4_lcoe_map_data.csv"],
        ("country", "tech", "lcoe_usd_mwh"),
    )
    carbon = read_csv(
        sources["fig5_data.csv"],
        ("country", "fuel", "capacity_mw", "carbon_price_usd_t"),
    )
    benchmarks = read_csv(
        sources["fig7_data.csv"],
        ("country", "benchmark", "budget_usd_bn_yr",
         "solar_gw_p50", "wind_gw_p50", "total_gw_p05",
         "total_gw_p50", "total_gw_p95", "mean_lcoe_p50",
         "displaced_share_pct", "regional_scope"),
    )
    spatial = read_csv(
        sources["fig8_d55_data.csv"],
        ("country", "feature", "value1", "value2"),
    )

    # Global source coverage checks.
    for name, rows in (
        ("potential", potential),
        ("abatement", abatement),
        ("LCOE", lcoe),
        ("carbon price", carbon),
        ("benchmarks", benchmarks),
        ("D-55 spatial allocation", spatial),
    ):
        countries = {r["country"] for r in rows}
        if name == "D-55 spatial allocation":
            # G28 added BRICS-5 summary-card rows to fig8_d55_data.csv; they are not a country
            # (the tables filter this CSV by country), so they do not count for coverage.
            countries.discard("BRICS-5")
        if countries != set(ISOS):
            raise ValueError(
                f"{name}: expected countries {ISOS}, found {sorted(countries)}"
            )

    # Versioned output; never overwrite an earlier table run.
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    run_dir = manuscript / "tables" / f"run_{stamp}"
    run_dir.mkdir(parents=True, exist_ok=False)

    main_dir = run_dir / "main"
    supp_dir = run_dir / "supplementary"
    source_dir = run_dir / "source_data"
    for folder in (main_dir, supp_dir, source_dir):
        folder.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------
    # MAIN TABLE 2 (D-70): technical potential at the exact literature
    # capacity-factor thresholds, read from manuscript_numbers.json.
    # ------------------------------------------------------------------
    numbers_path = outputs / "manuscript_numbers.json"
    if not numbers_path.is_file():
        raise FileNotFoundError(f"Missing manuscript numbers: {numbers_path}")
    exact_numbers = json.loads(numbers_path.read_text(encoding="utf-8"))["numbers"]

    def exact_value(key):
        """Return one stored manuscript number; a missing key is an error."""
        if key not in exact_numbers:
            raise KeyError(f"manuscript_numbers.json: missing key {key}")
        return number(exact_numbers[key]["value"])

    def cf_fmt(theta):
        """Format a capacity-factor threshold in percent, up to two decimals."""
        return f"{100.0 * theta:.2f}".rstrip("0").rstrip(".")

    t1_records = []
    t1_display = []

    for iso in ISOS:
        for tech in TECHS:
            subset = [
                r for r in potential
                if r["country"] == iso and r["tech"] == tech
            ]
            if not subset:
                raise ValueError(f"Missing potential curve: {iso}/{tech}")

            low_values = {round(number(r["literature_low"]), 8) for r in subset}
            high_values = {round(number(r["literature_high"]), 8) for r in subset}
            if len(low_values) != 1 or len(high_values) != 1:
                raise ValueError(f"Inconsistent literature CF range: {iso}/{tech}")

            rec = {"country": iso, "technology": TECH_LABEL[tech]}
            shown = []
            for level, lit in (("low", next(iter(low_values))),
                               ("high", next(iter(high_values)))):
                prefix = f"{iso}.{tech}.min_cf.{level}"
                theta = exact_value(f"{prefix}.theta")
                lit_fraction = lit if abs(lit) <= 1.5 else lit / 100.0
                # The curve grid step is 0.01, so the exact threshold must lie
                # within half a step of the literature value of the figure CSV.
                if abs(theta - lit_fraction) > 0.005 + 1e-9:
                    raise ValueError(
                        f"{iso}/{tech}/{level}: exact threshold {theta} is not "
                        f"the literature value {lit_fraction} of the curve CSV"
                    )
                q = {k: exact_value(f"{prefix}.potential_gw.{k}")
                     for k in ("p05", "p50", "p95")}
                rec[f"cf_threshold_{level}_pct"] = 100.0 * theta
                for k in ("p05", "p50", "p95"):
                    rec[f"gw_{level}_{k}"] = q[k]
                shown.append(cf_fmt(theta))
                shown.append(f'{q["p50"]:.1f} [{q["p05"]:.1f}--{q["p95"]:.1f}]')

            # Keep the historical column order of the CSV.
            order = ["country", "technology",
                     "cf_threshold_low_pct", "gw_low_p05", "gw_low_p50", "gw_low_p95",
                     "cf_threshold_high_pct", "gw_high_p05", "gw_high_p50", "gw_high_p95"]
            t1_records.append({k: rec[k] for k in order})
            t1_display.append([iso, TECH_LABEL[tech],
                               shown[0], shown[1], shown[2], shown[3]])

    emit_table(
        main_dir,
        "table_2_technical_potential",
        "Technical potential at the literature-based minimum capacity-factor thresholds",
        "tab:technical-potential",
        list(t1_records[0].keys()),
        ["Country", "Technology", "Lower CF (%)",
         "Potential at lower CF, GW", "Upper CF (%)",
         "Potential at upper CF, GW"],
        t1_records,
        t1_display,
        "Potential is reported as P50 [P5--P95] of the Monte Carlo technical potential "
        "evaluated at the exact lower and upper literature-based minimum capacity-factor "
        "thresholds (values stored in manuscript_numbers.json); no nearest-point "
        "approximation is used. A lower threshold of 0 means that no minimum "
        "capacity factor is applied. Technical potential is not the same as the "
        "capacity selected under the D-55 investment scenario.",
        wide=True,
    )

    # ------------------------------------------------------------------
    # MAIN TABLE 2: D-55 allocation and thermal generation displacement
    # ------------------------------------------------------------------
    t2_records = []
    baseline_fossil_total = 0.0
    displaced_total = 0.0

    for iso in ISOS:
        fact_path = outputs / f"narrative_facts_{iso}.json"
        if not fact_path.is_file():
            raise FileNotFoundError(f"Missing D-55 facts: {fact_path}")
        doc = json.loads(fact_path.read_text(encoding="utf-8"))
        fact = doc.get("reference_scenario")
        if not isinstance(fact, dict):
            raise ValueError(f"{iso}: reference_scenario absent in narrative facts")

        country_spatial = [r for r in spatial if r["country"] == iso]
        renewables = [r for r in country_spatial if r["feature"] == "renewable_site"]
        thermal = [
            r for r in country_spatial
            if r["feature"] == "displaced_thermal_unit"
        ]
        if not renewables:
            raise ValueError(f"{iso}: no D-55 renewable-site rows in fig8 CSV")

        solar_gw = sum(number(r["value1"]) for r in renewables)
        wind_gw = sum(number(r["value2"]) for r in renewables)

        # Cross-check figure CSV sums against the D-55 facts producer.
        expected_solar = number(fact["tech"]["solar_pv"]["gw"])
        expected_wind = number(fact["tech"]["wind_onshore"]["gw"])
        tol_s = max(0.01, abs(expected_solar) * 1e-5)
        tol_w = max(0.01, abs(expected_wind) * 1e-5)
        if abs(solar_gw - expected_solar) > tol_s:
            raise ValueError(f"{iso}: solar GW mismatch between F8 CSV and D-55 facts")
        if abs(wind_gw - expected_wind) > tol_w:
            raise ValueError(f"{iso}: wind GW mismatch between F8 CSV and D-55 facts")
        if len(thermal) != len(fact["displaced_units"]["capacity_mw"]):
            raise ValueError(f"{iso}: thermal-unit count mismatch in D-55 data")

        fossil = number(fact["displaced_fossil_generation_twh_yr"])
        share = number(fact["share_of_fossil_generation_displaced"])
        fuel = fact["fuel_displaced_twh_yr"]
        coal = number(fuel["coal"])
        gas = number(fuel["gas"])
        co2 = number(fact["co2_avoided_mt_yr"])

        if not math.isclose(coal + gas, fossil, rel_tol=1e-7, abs_tol=1e-6):
            raise ValueError(f"{iso}: coal + gas does not equal fossil displacement")

        # Validate F3 Monte Carlo estimates against the investment QC
        # distribution at exactly 1% GDP. Do not compare these probabilistic
        # estimates with the separate central-parameter narrative facts.
        d55 = [
            r for r in abatement
            if r["country"] == iso
            and ("1%" in r["benchmark"] or "d55" in r["benchmark"].lower())
        ]
        if len(d55) != 1:
            raise ValueError(f"{iso}: expected exactly one D-55 row in F3 abatement CSV")

        inv_path = outputs / "qc" / f"investment_{iso}.json"
        inv_doc = json.loads(inv_path.read_text(encoding="utf-8"))
        grid_pct = [float(x) for x in inv_doc["budgets"]["grid_pct_gdp"]]
        matches = [
            i for i, x in enumerate(grid_pct)
            if abs(x - 1.0) <= 1e-8
        ]
        if len(matches) != 1:
            raise ValueError(f"{iso}: expected exactly one 1% GDP grid point")
        idx = int(matches[0])
        grid_metrics = inv_doc["by_budget"]["grid"]

        for quantile in ("p05", "p50", "p95"):
            csv_value = number(d55[0][f"co2_{quantile}_mt_yr"])
            qc_value = number(grid_metrics["co2_mt_yr"][quantile][idx])
            if abs(csv_value - qc_value) > max(0.05, abs(qc_value) * 1e-5):
                raise ValueError(
                    f"{iso}: F3 {quantile} CO2 does not match investment QC at 1% GDP"
                )

        csv_share = number(d55[0]["displaced_share_pct"])
        qc_share = 100.0 * number(grid_metrics["disp_share"]["p50"][idx])
        if abs(csv_share - qc_share) > 0.15:
            raise ValueError(
                f"{iso}: F3 median displaced share does not match investment QC at 1% GDP"
            )

        thermal_n = len(thermal)
        baseline = fossil / share if share > 0 else 0.0
        baseline_fossil_total += baseline
        displaced_total += fossil

        rec = {
            "country": iso,
            "solar_allocated_gw": solar_gw,
            "wind_allocated_gw": wind_gw,
            "fossil_generation_displaced_twh_yr": fossil,
            "fossil_generation_displaced_pct": 100 * share,
            "coal_displaced_twh_yr": coal,
            "gas_displaced_twh_yr": gas,
            "co2_avoided_mt_yr": co2,
            "thermal_units_with_displaced_generation": thermal_n,
        }
        t2_records.append(rec)

    total = {
        "country": "BRICS-5",
        "solar_allocated_gw": sum(r["solar_allocated_gw"] for r in t2_records),
        "wind_allocated_gw": sum(r["wind_allocated_gw"] for r in t2_records),
        "fossil_generation_displaced_twh_yr": displaced_total,
        "fossil_generation_displaced_pct": (
            100 * displaced_total / baseline_fossil_total
            if baseline_fossil_total > 0 else None
        ),
        "coal_displaced_twh_yr": sum(r["coal_displaced_twh_yr"] for r in t2_records),
        "gas_displaced_twh_yr": sum(r["gas_displaced_twh_yr"] for r in t2_records),
        "co2_avoided_mt_yr": sum(r["co2_avoided_mt_yr"] for r in t2_records),
        "thermal_units_with_displaced_generation": sum(
            r["thermal_units_with_displaced_generation"] for r in t2_records
        ),
    }
    t2_records.append(total)

    t2_display = []
    for r in t2_records:
        t2_display.append([
            r["country"],
            f'{r["solar_allocated_gw"]:.1f}',
            f'{r["wind_allocated_gw"]:.1f}',
            f'{r["fossil_generation_displaced_twh_yr"]:.1f}',
            f'{r["fossil_generation_displaced_pct"]:.1f}',
            f'{r["coal_displaced_twh_yr"]:.1f}',
            f'{r["gas_displaced_twh_yr"]:.1f}',
            f'{r["co2_avoided_mt_yr"]:.1f}',
            f'{r["thermal_units_with_displaced_generation"]:,}',
        ])

    emit_table(
        main_dir,
        "table_3_d55_allocation_thermal_displacement",
        "Renewable allocation and thermal-generation displacement under the D-55 reference scenario",
        "tab:d55-allocation-displacement",
        list(t2_records[0].keys()),
        ["Country", "Solar (GW)", "Wind (GW)", "Fossil displaced (TWh/yr)",
         "Fossil displaced (%)", "Coal (TWh/yr)", "Gas (TWh/yr)",
         "CO$_2$ avoided (Mt/yr)", "Thermal units affected"],
        t2_records,
        t2_display,
        "D-55 denotes the common 1% GDP/year reference scenario. Thermal units affected "
        "are units with positive modelled displaced generation; this does not mean that "
        "their installed capacity is retired. A zero solar allocation indicates no solar "
        "capacity selected in this scenario, not zero technical solar potential. "
        "The BRICS-5 displacement percentage is sum(displaced TWh) / sum(implied "
        "baseline fossil TWh), with the implied baseline of each country equal to its "
        "displaced generation divided by its displaced share; it is not an unweighted "
        "mean of the country percentages. The BRICS-5 row is the sum of the five "
        "countries for all additive columns. Coal and gas displacement add up to the "
        "total fossil displacement. Values are the central-parameter reference "
        "scenario, a different estimator from the probabilistic D-55 row of Table S1.",
        wide=True,
    )

    # ------------------------------------------------------------------
    # ------------------------------------------------------------------
    # SUPPLEMENTARY TABLE S1: consolidated investment and abatement
    # Current, Official, D-55 1% GDP and Paris-compatible benchmarks.
    # ------------------------------------------------------------------
    f3_lookup = {}
    for r in abatement:
        key = (r["country"], r["benchmark"])
        if key in f3_lookup:
            raise ValueError(f"Duplicate F3 abatement row: {key}")
        f3_lookup[key] = r

    f7_lookup = {}
    for r in benchmarks:
        key = (r["country"], r["benchmark"])
        if key in f7_lookup:
            raise ValueError(f"Duplicate F7 investment row: {key}")
        f7_lookup[key] = r

    def s1_optional(row, key):
        """Return a formatted sensitivity value when the input is available."""
        if row is None:
            return None
        return number(row.get(key), required=False)

    def s1_bool(value):
        """Parse a Boolean value from the sensitivity source table."""
        if value is None or str(value).strip() == "":
            return None
        return str(value).strip().lower() in ("true", "1", "yes")

    def s1_fmt(value):
        """Format a first-order sensitivity index for presentation."""
        return "NA" if value is None else f"{value:.1f}"

    def s1_interval(p05, p50, p95):
        """Format a percentile interval for a sensitivity estimate."""
        if any(v is None for v in (p05, p50, p95)):
            return "NA"
        return f"{p50:.1f} [{p05:.1f}--{p95:.1f}]"

    s1 = []
    s1_display = []
    scenario_order = ("Current", "Official", "1% GDP", "Paris")

    for iso in ISOS:
        for scenario in scenario_order:
            if scenario == "1% GDP":
                # D-55 is a point on the investment grid, not one of the
                # three F7 anchor scenarios. Its uncertainty comes from QC.
                inv_path = outputs / "qc" / f"investment_{iso}.json"
                inv_doc = json.loads(inv_path.read_text(encoding="utf-8"))
                grid_pct = [float(x) for x in inv_doc["budgets"]["grid_pct_gdp"]]
                matches = [
                    i for i, x in enumerate(grid_pct)
                    if abs(x - 1.0) <= 1e-8
                ]
                if len(matches) != 1:
                    raise ValueError(f"{iso}: D-55 1% GDP grid point is not unique")
                idx = int(matches[0])
                grid = inv_doc["by_budget"]["grid"]
                budget = number(inv_doc["budgets"]["grid_usd_bn_yr"][idx])

                rec = {
                    "country": iso,
                    "benchmark": "D-55 (1% GDP)",
                    "budget_usd_bn_yr": budget,
                    "solar_gw_p50": number(grid["gw_solar_pv"]["p50"][idx]),
                    "wind_gw_p50": number(grid["gw_wind_onshore"]["p50"][idx]),
                    "total_gw_p05": number(grid["gw_total"]["p05"][idx]),
                    "total_gw_p50": number(grid["gw_total"]["p50"][idx]),
                    "total_gw_p95": number(grid["gw_total"]["p95"][idx]),
                    "mean_lcoe_p50_usd_mwh": number(grid["lcoe"]["p50"][idx], required=False),
                    "co2_avoided_p05_mt_yr": number(grid["co2_mt_yr"]["p05"][idx]),
                    "co2_avoided_p50_mt_yr": number(grid["co2_mt_yr"]["p50"][idx]),
                    "co2_avoided_p95_mt_yr": number(grid["co2_mt_yr"]["p95"][idx]),
                    "fossil_displaced_share_p50_pct": (
                        100.0 * number(grid["disp_share"]["p50"][idx])
                    ),
                    "regional_scope": False,
                }
            else:
                f3_row = f3_lookup.get((iso, scenario))
                f7_row = f7_lookup.get((iso, scenario))
                if f3_row is None or f7_row is None:
                    raise ValueError(
                        f"{iso}/{scenario}: expected corresponding F3 and F7 rows"
                    )

                rec = {
                    "country": iso,
                    "benchmark": scenario,
                    "budget_usd_bn_yr": s1_optional(f7_row, "budget_usd_bn_yr"),
                    "solar_gw_p50": s1_optional(f7_row, "solar_gw_p50"),
                    "wind_gw_p50": s1_optional(f7_row, "wind_gw_p50"),
                    "total_gw_p05": s1_optional(f7_row, "total_gw_p05"),
                    "total_gw_p50": s1_optional(f7_row, "total_gw_p50"),
                    "total_gw_p95": s1_optional(f7_row, "total_gw_p95"),
                    "mean_lcoe_p50_usd_mwh": s1_optional(f7_row, "mean_lcoe_p50"),
                    "co2_avoided_p05_mt_yr": s1_optional(f3_row, "co2_p05_mt_yr"),
                    "co2_avoided_p50_mt_yr": s1_optional(f3_row, "co2_p50_mt_yr"),
                    "co2_avoided_p95_mt_yr": s1_optional(f3_row, "co2_p95_mt_yr"),
                    "fossil_displaced_share_p50_pct": s1_optional(
                        f3_row, "displaced_share_pct"
                    ),
                    "regional_scope": s1_bool(f7_row.get("regional_scope")),
                }

                # An unavailable anchor is NA, not a zero-capacity outcome.
                available_metrics = [
                    rec["budget_usd_bn_yr"], rec["solar_gw_p50"],
                    rec["wind_gw_p50"], rec["total_gw_p50"],
                    rec["co2_avoided_p50_mt_yr"],
                ]
                if all(v is None for v in available_metrics):
                    rec["regional_scope"] = None

            s1.append(rec)
            scope = (
                "NA" if rec["regional_scope"] is None
                else "Regional" if rec["regional_scope"]
                else "National"
            )
            s1_display.append([
                rec["country"],
                rec["benchmark"],
                s1_fmt(rec["budget_usd_bn_yr"]),
                s1_fmt(rec["solar_gw_p50"]),
                s1_fmt(rec["wind_gw_p50"]),
                s1_interval(
                    rec["total_gw_p05"], rec["total_gw_p50"], rec["total_gw_p95"]
                ),
                s1_fmt(rec["mean_lcoe_p50_usd_mwh"]),
                s1_interval(
                    rec["co2_avoided_p05_mt_yr"],
                    rec["co2_avoided_p50_mt_yr"],
                    rec["co2_avoided_p95_mt_yr"],
                ),
                s1_fmt(rec["fossil_displaced_share_p50_pct"]),
                scope,
            ])

    if len(s1) != 20:
        raise ValueError(f"Expected 20 country-benchmark rows, found {len(s1)}")

    emit_table(
        supp_dir,
        "table_s1_investment_abatement_benchmarks",
        "Investment, renewable allocation and abatement outcomes by country and benchmark",
        "tab:s1-investment-abatement-benchmarks",
        list(s1[0].keys()),
        [
            "Country", "Benchmark", "Budget (USD bn/yr)",
            "Solar PV (GW, P50)", "Wind (GW, P50)",
            "Total capacity, GW, P50 [P5--P95]",
            "Mean LCOE (USD/MWh, P50)",
            "CO2 avoided, Mt/yr, P50 [P5--P95]",
            "Fossil generation displaced (%, P50)", "Scope",
        ],
        s1,
        s1_display,
        "Current, Official and Paris-compatible anchor estimates combine F7 capacity and "
        "LCOE metrics with F3 Monte Carlo abatement estimates. D-55 is the 1% GDP/year "
        "investment-grid point and is taken directly from investment QC outputs. "
        "Intervals are P5--P95 and medians are P50. NA denotes an unavailable benchmark "
        "(not zero, and not a zero-capacity outcome); zero denotes a valid modelled zero. "
        "In the CSV file an unavailable value is an empty cell. Scope: Regional marks a "
        "benchmark whose reference investment value is a regional, multi-country figure "
        "rather than a national one; National otherwise. Identical outcomes across "
        "benchmarks of one country indicate that the budget is not binding. "
        "D-55 is a probabilistic investment-grid distribution (P50 of the Monte Carlo "
        "draws), whereas the main-text D-55 table reports the distinct "
        "central-parameter reference scenario; the two are not interchangeable.",
        wide=True,
    )

    # SUPPLEMENTARY TABLE S2: spatial LCOE raster sample
    # ------------------------------------------------------------------
    s2 = []
    s2_display = []
    for iso in ISOS:
        for tech in TECHS:
            vals = [
                number(r["lcoe_usd_mwh"], required=False)
                for r in lcoe
                if r["country"] == iso and r["tech"] == tech
            ]
            stats = qsummary(vals)
            rec = {"country": iso, "technology": TECH_LABEL[tech], **{
                f"lcoe_{k}_usd_mwh": stats[k]
                for k in ("min", "p05", "p50", "p95", "max")
            }, "n_sampled_raster_cells": stats["n"]}
            s2.append(rec)
            s2_display.append([
                iso, TECH_LABEL[tech], f'{stats["n"]:,}',
                f'{stats["p05"]:.1f}', f'{stats["p50"]:.1f}',
                f'{stats["p95"]:.1f}', f'{stats["min"]:.1f}--{stats["max"]:.1f}',
            ])

    emit_table(
        supp_dir,
        "table_s2_spatial_lcoe_distribution",
        "Spatial LCOE distribution by country and technology",
        "tab:s2-spatial-lcoe",
        list(s2[0].keys()),
        ["Country", "Technology", "Sampled cells", "P5", "P50", "P95",
         "Minimum--maximum (USD/MWh)"],
        s2,
        s2_display,
        "Percentiles describe the sampled raster cells exported for F4. They are "
        "descriptive summaries of the mapped sample and are not presented as "
        "area-weighted national estimates. The sample is the set of raster cells "
        "exported for F4 (cell counts in the third column), a decimated subset of the "
        "grid, so no national claim should be derived from these percentiles.",
        wide=True,
    )

    # ------------------------------------------------------------------
    # SUPPLEMENTARY TABLE S3: thermal-unit break-even carbon price bands
    # ------------------------------------------------------------------
    bands = [
        ("<15", 0.0, 15.0),
        ("15--30", 15.0, 30.0),
        ("30--50", 30.0, 50.0),
        ("50--75", 50.0, 75.0),
        ("75--100", 75.0, 100.0),
        (">=100", 100.0, float("inf")),
    ]

    s3 = []
    s3_display = []
    for iso in ISOS:
        country_rows = [r for r in carbon if r["country"] == iso]
        total_n = len(country_rows)
        finite_prices = [
            number(r["carbon_price_usd_t"], required=False)
            for r in country_rows
        ]
        finite_prices = [x for x in finite_prices if x is not None]
        if total_n == 0:
            raise ValueError(f"{iso}: no F5 unit records")

        bin_counts = []
        for label, lo, hi in bands:
            count = sum(lo <= x < hi for x in finite_prices)
            bin_counts.append((label, count))

        no_estimate = total_n - len(finite_prices)
        entries = bin_counts + [("No eligible estimate", no_estimate)]

        for label, count in entries:
            pct = 100 * count / total_n
            finite_pct = (
                100 * count / len(finite_prices)
                if label != "No eligible estimate" and finite_prices else None
            )
            rec = {
                "country": iso,
                "break_even_carbon_price_band_usd_tco2": label,
                "thermal_generating_units": count,
                "pct_of_all_country_units": pct,
                "pct_of_units_with_estimate": finite_pct,
                "total_country_units": total_n,
                "units_with_finite_estimate": len(finite_prices),
            }
            s3.append(rec)
            s3_display.append([
                iso, label, f"{count:,}", f"{pct:.1f}",
                "NA" if finite_pct is None else f"{finite_pct:.1f}",
            ])

    emit_table(
        supp_dir,
        "table_s3_carbon_price_distribution",
        "Thermal generating units by break-even carbon-price band",
        "tab:s3-carbon-price",
        list(s3[0].keys()),
        ["Country", "Break-even price (USD/tCO$_2$)", "Units",
         "All units (%)", "Units with estimate (%)"],
        s3,
        s3_display,
        "Counts are based on thermal generating-unit records in F5. Percentages in "
        "the fourth column use all country records; the fifth column uses only units "
        "with a finite break-even carbon-price estimate. This is a unit count, not "
        "a count of distinct power plants or of plant retirements. NA in the fifth "
        "column marks the row without an eligible estimate, for which a percentage of "
        "units with an estimate is undefined; it is not zero.",
        wide=True,
    )

    # ------------------------------------------------------------------
    # Supplementary machine-readable source: complete potential curves
    # ------------------------------------------------------------------
    curve_fields = [
        "country", "tech", "minimum_cf", "gw_p05", "gw_p50", "gw_p95",
        "literature_low", "literature_high",
    ]
    curve_rows = sorted(
        potential,
        key=lambda r: (r["country"], r["tech"], number(r["minimum_cf"]))
    )
    if len(curve_rows) != 810:
        raise ValueError(f"Expected 810 full potential-curve rows, found {len(curve_rows)}")
    write_csv(source_dir / "s4_full_technical_potential_curves.csv",
              curve_fields, curve_rows)

    # Documentation and provenance.
    readme = f"""# GeoFREA-BRICS manuscript tables

Generated: {datetime.now().isoformat(timespec="seconds")}

## Main-text tables

- `main/table_2_technical_potential`: technical potential at the exact lower and
  upper literature-based minimum capacity-factor thresholds (from
  `manuscript_numbers.json`), with P50 [P5--P95].
- `main/table_3_d55_allocation_thermal_displacement`: renewable capacity selected
  and thermal generation displaced under the common D-55 reference scenario.
- Table 1 (methodological and techno-economic assumptions, D-70) is not generated
  by this tool.

## Supplementary tables

- `supplementary/table_s1_investment_abatement_benchmarks`: four scenarios by
  country (Current, Official, D-55 1% GDP/year and Paris-compatible), combining
  capacity, LCOE and Monte Carlo abatement outcomes.
- `supplementary/table_s2_spatial_lcoe_distribution`: descriptive percentiles of the
  sampled raster cells used in F4. Not area-weighted national estimates.
- `supplementary/table_s3_carbon_price_distribution`: thermal generating-unit counts
  by break-even carbon-price band.

## Supplementary machine-readable data

- `source_data/s4_full_technical_potential_curves.csv`: all {len(curve_rows)} records
  from the five-country technical-potential curves.

Each table is provided as CSV, Markdown and a LaTeX fragment. The LaTeX fragments
use `booktabs`; wide tables also use `graphicx` (`resizebox`).

## Interpretation

Technical potential (Table 2) and capacity selected under the D-55 economic allocation
(Table 3) are different model outputs. A zero solar allocation in D-55 must not be
interpreted as zero technical solar potential.

The thermal-unit count in Table 3 refers to generating units with positive modelled
displaced generation; it does not imply decommissioning of their installed capacity.

The LCOE percentiles in Table S2 describe the sampled raster cells exported for F4.
They are not represented as area-weighted national estimates.

The carbon-price unit counts in Table S3 are counts of generating-unit records, not
counts of distinct power plants.
"""
    (run_dir / "README.md").write_text(readme, encoding="utf-8")

    manifest_sources = {}
    for name, path in sources.items():
        manifest_sources[name] = {
            "sha256": sha256(path),
            "bytes": path.stat().st_size,
        }
    manifest_sources["manuscript_numbers.json"] = {
        "sha256": sha256(numbers_path),
        "bytes": numbers_path.stat().st_size,
    }
    for iso in ISOS:
        path = outputs / f"narrative_facts_{iso}.json"
        manifest_sources[f"narrative_facts_{iso}.json"] = {
            "sha256": sha256(path),
            "bytes": path.stat().st_size,
        }
        qc_path = outputs / "qc" / f"investment_{iso}.json"
        manifest_sources[f"qc/investment_{iso}.json"] = {
            "sha256": sha256(qc_path),
            "bytes": qc_path.stat().st_size,
        }

    manifest = {
        "status": "TABLES_GENERATED",
        "run_directory": str(run_dir),
        "countries": list(ISOS),
        "technology_potential_rows": len(t1_records),
        "d55_country_rows": len(t2_records) - 1,
        "d55_rows_including_brics5": len(t2_records),
        "investment_benchmark_rows": len(s1),
        "lcoe_summary_rows": len(s2),
        "carbon_price_band_rows": len(s3),
        "full_potential_curve_rows": len(curve_rows),
        "source_files": manifest_sources,
    }
    (run_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print(json.dumps(manifest, indent=2, ensure_ascii=False))

if __name__ == "__main__":
    main()
