"""Command 12a: turns ``config/economics_sources.yaml`` into ``config/economics_proposed.yaml`` (NOT ACTIVE) and the tables of docs/ECONOMIC_SOURCES.md.

``python -m gfb.economics.propose``

Rule (same as Command 8b): low / central / high = minimum / median / maximum of the representative value of each independent source. WACC is converted to
real USD with the Fisher relation and the declared inflation; the Damodaran value is the minimum-WACC floor of IRENA (Box A.2), a lower bound.
"""

from __future__ import annotations

import statistics
import sys
from pathlib import Path
from typing import Dict, List

import yaml

ISO = ("BRA", "RUS", "IND", "CHN", "ZAF")
TECHS = ("solar_pv", "wind_onshore")
MARK_BEGIN, MARK_END = "<!-- TABLES BEGIN -->", "<!-- TABLES END -->"
OPEN_KEYS = ("economics.connection_cost_usd_per_mw_km", "economics.interconnection_fixed_usd_per_kw", "economics.value_adjustment_capture_rate",
             "economics.fossil_lcoe_and_srmc_inputs")
OPEN_WHY = {
    "economics.connection_cost_usd_per_mw_km": "NREL ATB, ReEDS and reV spur-line documentation: the host is not reachable from the execution environment (DNS); PDF to be supplied by the author",
    "economics.interconnection_fixed_usd_per_kw": "same as above",
    "economics.value_adjustment_capture_rate": "IEA WEO 2025 (VALCOE) and country studies: IEA pages return HTTP 403 to automated access; no capture-rate study for the five countries was read in full text",
    "economics.fossil_lcoe_and_srmc_inputs": "IEA/NEA 2020 (PDF blocked), IEA WEO 2025 free dataset (blocked), fuel price series (World Bank Pink Sheet not located): not read",
}


def real_from_nominal(nominal: float, inflation: float) -> float:
    return (1.0 + nominal) / (1.0 + inflation) - 1.0


def damodaran_floor(rf: float, debt_share: float, margin: float, spread: float, tax: float, erp: float) -> float:
    """IRENA Box A.2: nominal USD WACC floor, without technology premia."""
    cod = (rf + spread + margin) * (1.0 - tax)
    coe = rf + erp
    return debt_share * cod + (1.0 - debt_share) * coe


def build(src: Dict[str, object]) -> Dict[str, object]:
    infl = float(src["fisher"]["expected_inflation"])
    dm = src["damodaran_floor"]
    out: Dict[str, object] = {}
    wacc: Dict[str, object] = {}
    for iso in ISO:
        for t in TECHS:
            vals: List[Dict[str, object]] = []
            for sk in ("FRI26", "IRENACOC23"):
                v = src["wacc_nominal"][sk]["values"].get(iso, {}).get(t)
                if v is not None:
                    vals.append({"source": sk, "nominal": v, "real": real_from_nominal(v, infl)})
            c = dm["countries"][iso]
            f = damodaran_floor(dm["risk_free_usd_adjusted"], dm["debt_share"], dm["lender_margin"], c["default_spread"], c["tax"], c["total_erp"])
            vals.append({"source": "DAM26 floor", "nominal": f, "real": real_from_nominal(f, infl)})
            reals = [x["real"] for x in vals]
            wacc[f"{iso}.{t}"] = {"low": round(min(reals), 4), "central": round(statistics.median(reals), 4), "high": round(max(reals), 4),
                                  "unit": "real after-tax USD, fraction", "n_sources": len(vals), "tier": "PARTIAL",
                                  "values": [{k: (round(v, 4) if isinstance(v, float) else v) for k, v in x.items()} for x in vals]}
    out["economics.wacc_real"] = wacc
    for key, label in (("capex", "economics.capex_usd_per_kw"), ("fixed_om", "economics.fixed_om_usd_per_kw_year")):
        d: Dict[str, object] = {}
        for t in TECHS:
            for iso in ISO:
                e = src[key][t].get(iso) or src[key][t]["all"]
                d[f"{iso}.{t}"] = {"low": e["low"], "central": e["central"], "high": e["high"], "n_sources": 1, "tier": "PARTIAL", "source": "IRENA24C", "locator": e["locator"]}
                if key == "capex":
                    d[f"{iso}.{t}"] |= {"basis": e["unit_basis"], "scope": e["scope"]}
        out[label] = d
    out["economics.economic_life_years"] = {"low": None, "central": src["economic_life_years"]["value"], "high": None, "n_sources": 1, "tier": "OPEN",
                                            "source": "IRENA24C", "note": src["economic_life_years"]["note"]}
    for k in OPEN_KEYS:
        out[k] = {"low": None, "central": None, "high": None, "n_sources": 0, "tier": "OPEN", "note": OPEN_WHY[k]}
    return out


def tables(prop: Dict[str, object]) -> str:
    L: List[str] = []
    L.append("### Capital cost, USD/kW (low / central / high = 5th percentile / weighted average / 95th percentile of the 2024 projects; IRENA24C)\n")
    L.append("| Country | Solar PV (USD/kW DC) | Scope | Wind onshore (USD/kW AC) | Scope | Tier |\n|---|---|---|---|---|---|")
    for iso in ISO:
        s, w = prop["economics.capex_usd_per_kw"][f"{iso}.solar_pv"], prop["economics.capex_usd_per_kw"][f"{iso}.wind_onshore"]
        L.append(f"| {iso} | {s['low']} / {s['central']} / {s['high']} | {s['scope']} | {w['low']} / {w['central']} / {w['high']} | {w['scope']} | PARTIAL (n=1) |")
    L.append("\n### Fixed O&M, USD/kW/year (IRENA24C Tables A3 and A4)\n")
    L.append("| Country | Solar PV | Wind onshore | Tier |\n|---|---|---|---|")
    for iso in ISO:
        s, w = prop["economics.fixed_om_usd_per_kw_year"][f"{iso}.solar_pv"], prop["economics.fixed_om_usd_per_kw_year"][f"{iso}.wind_onshore"]
        L.append(f"| {iso} | {s['low']} / {s['central']} / {s['high']} | {w['low']} / {w['central']} / {w['high']} | PARTIAL (n=1) |")
    L.append("\n### WACC, real after-tax USD (low / central / high; min / median / max of the sources converted with Fisher)\n")
    L.append("| Country | Tech | Low | Central | High | n | Tier | Sources (nominal as printed -> real) |\n|---|---|---|---|---|---|---|---|")
    for iso in ISO:
        for t in TECHS:
            e = prop["economics.wacc_real"][f"{iso}.{t}"]
            det = "; ".join(f"{v['source']} {v['nominal'] * 100:.1f}% -> {v['real'] * 100:.1f}%" for v in e["values"])
            L.append(f"| {iso} | {t} | {e['low'] * 100:.1f}% | {e['central'] * 100:.1f}% | {e['high'] * 100:.1f}% | {e['n_sources']} | {e['tier']} | {det} |")
    L.append("\n### Economic life\n\nCentral 25 years (IRENA24C Table A1), single source, no range: OPEN.\n")
    L.append("### Parameters without a readable source (OPEN)\n\n| Parameter | Reason |\n|---|---|")
    for k in OPEN_KEYS:
        L.append(f"| `{k}` | {prop[k]['note']} |")
    return "\n".join(L) + "\n"


def main(argv=None) -> int:
    root = Path(__file__).resolve().parents[3]
    src = yaml.safe_load((root / "config" / "economics_sources.yaml").read_text(encoding="utf-8"))
    prop = build(src)
    head = ("# Proposed economic parameters (Command 12a). NOT ACTIVE: no stage reads this file. Generated by `python -m gfb.economics.propose` from config/economics_sources.yaml.\n"
            "# Rule: low/central/high = min/median/max of independent sources read in full text; null = not derivable (OPEN).\n")
    (root / "config" / "economics_proposed.yaml").write_text(head + yaml.safe_dump({"proposed": prop}, sort_keys=False, allow_unicode=True), encoding="utf-8")
    md = root / "docs" / "ECONOMIC_SOURCES.md"
    text = md.read_text(encoding="utf-8")
    a, b = text.index(MARK_BEGIN), text.index(MARK_END)
    md.write_text(text[: a + len(MARK_BEGIN)] + "\n" + tables(prop) + text[b:], encoding="utf-8")
    print("economics_proposed.yaml and the tables of ECONOMIC_SOURCES.md written", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
