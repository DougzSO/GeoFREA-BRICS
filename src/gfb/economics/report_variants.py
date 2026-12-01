"""Brazilian variants of the retirement screen for the Command 13b and 13c reports (D-61 month of the observed cost, D-62 capacity factor of the gas units).

``bra_variant_lines(res, radius_key, capture_key)`` returns Markdown lines. It reads only what ``retirement.country_tech`` stored: ``observed_variants`` and ``capacity_factor``.
A result file written before those keys existed gets a statement that the variants are absent, never an invented value. All values are P5 / P50 / P95.
"""

from __future__ import annotations

TECHS = ("solar_pv", "wind_onshore")
LABELS = {"base": "base", "first_year": "first study year (D-61 sensitivity)", "grade_a": "grade A", "grades_ab": "grades A+B", "no_observed": "N (no observed cost)",
          "cf_rescaled": "cf_rescaled (base cost, D-62 rescaled)", "cf_observed": "cf_observed (base cost, D-62 as observed)"}


def _share(d: dict) -> str:
    return f"{100 * d['p05']:.0f} / {100 * d['p50']:.0f} / {100 * d['p95']:.0f}"


def _row(tech: str, name: str, x: dict, radius: str, capture: str) -> str:
    lb = x["level_b"]
    return (f"| {tech} | {LABELS.get(name, name)} | {x.get('n_units_observed_cost', 'n/a')} | {_share(lb['gfc'][radius][capture]['generation_share'])} | "
            f"{_share(lb['srmc'][radius][capture]['generation_share'])} |")


def bra_variant_lines(res: dict, radius_key: str, capture_key: str) -> list[str]:
    """Table of the Brazilian variants (share of the fossil generation replaceable in energy at ``radius_key`` km and ``capture_key``)."""
    tech_res = {t: res.get("BRA", {}).get("techs", {}).get(t, {}) for t in TECHS}
    shown = {t: x for t, x in tech_res.items() if x.get("n_units")}
    has_obs = any("observed_variants" in x for x in shown.values())
    has_cf = any("capacity_factor" in x for x in shown.values())
    head = ["\n## Brazilian variants of the retirement screen (D-61, D-62)\n"]
    if not (has_obs or has_cf):
        absent = ("The variants of D-61 (first study year, grades A and A+B, N) and of D-62 (capacity factor of the gas units) are absent from this result file: it was written before they "
                  "were run (no official run yet). Run Command 13b with the current code to fill this section; no value is shown here.\n")
        return [*head, absent]
    intro = (f"Share of the fossil generation replaceable in energy (P5 / P50 / P95, %), radius {radius_key} km, capture rate {capture_key}. The base stays on top; the other variants are "
             "sensitivities beside it, never the base. The effect of the cost change (D-61) and the effect of the capacity factor (D-62) are separate rows.\n")
    lines = [*head, intro, "| Tech | Variant | Units with observed cost | Going-forward cost (%) | Strict SRMC (%) |", "|---|---|---|---|---|"]
    for t, x in shown.items():
        lines.append(_row(t, "base", x, radius_key, capture_key))
        for name, v in x.get("observed_variants", {}).items():
            lines.append(_row(t, name, v, radius_key, capture_key))
        for name, v in x.get("capacity_factor", {}).get("variants", {}).items():
            lines.append(_row(t, name, v, radius_key, capture_key))
    notes = []
    for t, x in shown.items():
        cf = x.get("capacity_factor")
        if not cf:
            continue
        st = cf["status"]
        notes.append(f"- {t}: {st['units_with_factor']} gas units take an observed factor of {st.get('year', 'n/a')}; {st['n_no_data']} without data and {st['n_zero_generation']} with zero generation "
                     "are treated as N (fleet factor, never zero).")
        for name, v in cf["variants"].items():
            u = v.get("capacity_factor_unit")
            if u and u["rescaled"]:
                who = "; ".join(f"{k} in {n} of {u['n_draws']} draws" for k, n in u["units_limited_to_one"].items()) or "none"
                notes.append(f"- {t}, {name}: units limited to 1.0 (S3b): {u['n_units_limited_to_one']} of {u['n_units_with_factor']} ({who}).")
    return lines + ([""] + notes if notes else []) + [""]
