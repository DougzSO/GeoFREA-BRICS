"""Command 12a: conversions and the proposal builder (nothing economic is active)."""

from pathlib import Path

import pytest
import yaml

from gfb.economics import draft_lcoe as D
from gfb.economics import propose as P

ROOT = Path(__file__).resolve().parents[1]


def test_fisher_roundtrip():
    assert P.real_from_nominal(0.0239, 0.0239) == pytest.approx(0.0)
    assert P.real_from_nominal(0.10, 0.0) == pytest.approx(0.10)
    assert P.real_from_nominal(0.0639, 0.0239) == pytest.approx(1.0639 / 1.0239 - 1)


def test_damodaran_floor_formula():
    # no margin, no tax, spread 0: cost of debt = rf, cost of equity = rf + erp
    assert P.damodaran_floor(0.04, 0.8, 0.0, 0.0, 0.0, 0.05) == pytest.approx(0.8 * 0.04 + 0.2 * 0.09)
    assert P.damodaran_floor(0.04, 0.8, 0.0, 0.02, 0.25, 0.05) == pytest.approx(0.8 * 0.06 * 0.75 + 0.2 * 0.09)


def test_crf_and_lcoe():
    assert D.crf(0.05, 25) == pytest.approx(0.0709525, rel=1e-5)
    assert D.lcoe_usd_mwh(1000.0, 10.0, 0.05, 25, 0.25) == pytest.approx((1000 * D.crf(0.05, 25) + 10) / (0.25 * 8.76))


def test_proposal_covers_every_country_technology_with_ordered_ranges():
    src = yaml.safe_load((ROOT / "config" / "economics_sources.yaml").read_text(encoding="utf-8"))
    prop = P.build(src)
    for label in ("economics.wacc_real", "economics.capex_usd_per_kw", "economics.fixed_om_usd_per_kw_year"):
        assert len(prop[label]) == len(P.ISO) * len(P.TECHS)
        for k, e in prop[label].items():
            assert e["low"] <= e["central"] <= e["high"], k
            assert e["tier"] in ("PARTIAL", "PROPOSED"), k
    for k in P.OPEN_KEYS:
        assert prop[k]["tier"] == "OPEN" and prop[k]["central"] is None
    assert prop["economics.economic_life_years"]["tier"] == "OPEN"


def test_proposed_file_is_marked_not_active():
    text = (ROOT / "config" / "economics_proposed.yaml").read_text(encoding="utf-8")
    assert "NOT ACTIVE" in text.splitlines()[0]
    assert not (ROOT / "config" / "economics.yaml").exists()
