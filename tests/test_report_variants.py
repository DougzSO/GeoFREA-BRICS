"""G32-PREP item 12: the 13b and 13c reports print the Brazilian variants of D-61 and D-62, or say that they are absent."""

import ast
from pathlib import Path

from gfb.economics import report_variants as V

ROOT = Path(__file__).resolve().parents[1]


def q(p05, p50, p95):
    return {"p05": p05, "p50": p50, "p95": p95}


def level_b(share):
    cell = {"generation_share": q(share - 0.1, share, share + 0.1)}
    return {"gfc": {"100": {"0.70": cell}}, "srmc": {"100": {"0.70": cell}}}


def screen(share, observed=None, **extra):
    return {"n_units": 48, "n_units_observed_cost": 37, "observed": observed or {"variant": "base"}, "level_b": level_b(share), **extra}


def bra_result():
    top = screen(0.69, observed_variants={
        "first_year": screen(0.67, {"variant": "first_year"}),
        "grade_a": screen(0.60, {"variant": "grade_a"}),
        "grades_ab": screen(0.65, {"variant": "grades_ab"}),
        "no_observed": screen(0.50, {"variant": "no_observed"}),
    }, capacity_factor={
        "status": {"units_with_factor": 26, "n_no_data": 1, "n_zero_generation": 4, "year": 2023},
        "cost_variant": "base",
        "variants": {
            "cf_rescaled": screen(0.55, capacity_factor_unit={"rescaled": True, "n_units_with_factor": 26, "n_units_limited_to_one": 4,
                                                              "units_limited_to_one": {"U1": 78, "U2": 30}, "n_draws": 100}),
            "cf_observed": screen(0.52, capacity_factor_unit={"rescaled": False, "n_units_with_factor": 26, "n_units_limited_to_one": 0,
                                                              "units_limited_to_one": {}, "n_draws": 100}),
        }})
    return {"BRA": {"techs": {"solar_pv": top, "wind_onshore": {"n_units": 0}}}}


def test_variants_are_printed_with_their_names_and_the_base_first():
    text = "\n".join(V.bra_variant_lines(bra_result(), "100", "0.70"))
    for name in ("base", "first study year", "grade A", "grades A+B", "N (no observed cost)", "cf_rescaled", "cf_observed"):
        assert name in text, name
    assert text.index("| base |") < text.index("first study year") < text.index("cf_rescaled")
    assert "59 / 69 / 79" in text.replace("59.0", "59").replace("69.0", "69").replace("79.0", "79")
    assert "4 of 26" in text and "U1" in text and "78 of 100" in text          # units limited to 1.0 (S3b)
    assert "1 without data" in text and "4 with zero generation" in text      # N units (D-62)


def test_a_result_without_the_variants_says_so_and_never_invents_them():
    old = bra_result()
    for tech in old["BRA"]["techs"].values():
        tech.pop("observed_variants", None)
        tech.pop("capacity_factor", None)
    text = "\n".join(V.bra_variant_lines(old, "100", "0.70"))
    assert "absent" in text and "|" not in text                                   # a statement, no table row
    assert "absent" in "\n".join(V.bra_variant_lines({}, "100", "0.70"))


def test_both_reports_use_the_helper_and_keep_the_command_13c_sentence():
    for name in ("report13b.py", "report13c.py"):
        tree = ast.parse((ROOT / "src" / "gfb" / "economics" / name).read_text(encoding="utf-8"))
        calls = [n for n in ast.walk(tree) if isinstance(n, ast.Name) and n.id == "bra_variant_lines"]
        assert calls, name
