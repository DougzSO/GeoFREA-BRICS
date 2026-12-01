"""G15-S7: protected-area coverage, variants of D-66 (q), scenario filters of D-31 and the indicative gate.

Synthetic layers with a known split (the helpers are those of test_wdpa). No real data is read.
"""

from __future__ import annotations

import copy
import re

import numpy as np
import pytest
import yaml
from shapely.geometry import box
from test_wdpa import (
    BRA_POINTS,
    BRA_POLYGONS,
    IND_POINTS,
    IND_POLYGONS,
    country,
    geodesic_km2,
    square,
)

from gfb.criteria import core as C
from gfb.criteria import run as RUN
from gfb.criteria import vectors as V
from gfb.io import wdpa as W

BOUNDARY = [box(19.0, -31.0, 40.0, -29.0)]      # holds every synthetic site, polygons and points
SQUARE_KM2 = geodesic_km2(square(1))


@pytest.fixture
def root(tmp_path):
    d = tmp_path / "data"
    d.mkdir(exist_ok=True)
    return d


@pytest.fixture
def cov():
    return V.load_coverage_config()


@pytest.fixture
def wcfg():
    return W.load_config()


def coverage(root, wcfg, cov, iso, variant):
    source = W.release_source(wcfg, root, iso)
    return V.variant_coverage(iso, source, variant, BOUNDARY, "-180..180", cov["coverage_resolution_deg"]["central"],
                              wdpa_cfg=wcfg)


@pytest.fixture
def bra(root):
    return country(root, "BRA", BRA_POLYGONS, BRA_POINTS)


# ---- coverage of the base and of each variant ---------------------------------------------


def test_base_coverage_matches_the_known_split(root, bra, wcfg, cov):
    r = coverage(root, wcfg, cov, "BRA", W.BASE)
    # base = polygons 1, 2, 3 (three squares) and the circle of point 11 (50 km2)
    assert r["covered_km2"] == pytest.approx(3 * SQUARE_KM2 + 50.0, rel=0.03)
    assert r["hard_km2"] == pytest.approx(3 * SQUARE_KM2, rel=0.03)         # polygons are IUCN II; the point is VI
    assert r["pct"] == pytest.approx(100 * r["covered_km2"] / r["country_km2"])
    assert r["hard_pct"] < r["pct"]
    assert r["sites_included"] == 4


@pytest.mark.parametrize("variant, added_km2, sites", [
    ("with_proposed", SQUARE_KM2 + 20.0, 6),                  # polygon 4 and point 15
    ("with_oecm", SQUARE_KM2 + 30.0, 6),                      # polygon 6 and point 14
    ("with_mab_point_circles", 200.0, 5),                     # circle of point 13
    ("bra_without_point_circles", -50.0, 3),                  # point 11 leaves
])
def test_each_variant_moves_the_coverage_by_the_known_area(root, bra, wcfg, cov, variant, added_km2, sites):
    base = coverage(root, wcfg, cov, "BRA", W.BASE)
    v = coverage(root, wcfg, cov, "BRA", variant)
    assert v["covered_km2"] - base["covered_km2"] == pytest.approx(added_km2, rel=0.12)
    assert v["sites_included"] == sites
    assert v["variant"] == variant


@pytest.mark.parametrize("variant, sites", [("base", 2), ("ind_with_eco_sensitive", 3), ("ind_without_forest_law", 1),
                                            ("with_oecm", 4)])
def test_india_variants(root, wcfg, cov, variant, sites):
    country(root, "IND", IND_POLYGONS, IND_POINTS)
    assert coverage(root, wcfg, cov, "IND", variant)["sites_included"] == sites


def test_coverage_counts_only_the_part_inside_the_boundary(root, bra, wcfg, cov):
    source = W.release_source(wcfg, root, "BRA")
    half = [box(19.0, -31.0, 22.05, -29.0)]           # holds polygon 1, cuts polygon 2 in half, leaves 3 outside
    r = V.variant_coverage("BRA", source, W.BASE, half, "-180..180", cov["coverage_resolution_deg"]["central"],
                           wdpa_cfg=wcfg)
    assert r["covered_km2"] == pytest.approx(SQUARE_KM2 * 1.5, rel=0.03)


def test_variants_listed_per_country():
    assert V.variants_for("BRA") == ["with_proposed", "with_oecm", "bra_without_point_circles", "with_mab_point_circles"]
    assert V.variants_for("IND") == ["with_proposed", "ind_with_eco_sensitive", "with_oecm", "with_mab_point_circles",
                                     "ind_without_forest_law"]
    assert V.variants_for("CHN") == ["with_proposed", "with_oecm", "with_mab_point_circles"]
    assert "base" not in V.variants_for("ZAF")
    assert set(W.VARIANTS) == {"base", *V.variants_for("BRA"), *V.variants_for("IND")}


def test_coverage_by_variant_reports_every_variant_and_never_a_variant_as_base(root, bra, wcfg, cov):
    source = W.release_source(wcfg, root, "BRA")
    out = V.coverage_by_variant("BRA", source, BOUNDARY, "-180..180", cov, wdpa_cfg=wcfg)
    assert out["base"]["variant"] == W.BASE
    assert list(out["variants"]) == V.variants_for("BRA")
    for r in out["variants"].values():
        assert r["delta_pp"] == pytest.approx(r["pct"] - out["base"]["pct"])
    assert out["gate"]["label"] == "release not declared"


# ---- scenario filters of D-31 ---------------------------------------------------------------


def test_permissive_and_restrictive_use_the_base_site_filters(cov):
    assert set(RUN.PROTECTED_SCENARIOS) == set(cov["scenarios"])
    for name in RUN.PROTECTED_SCENARIOS:
        rule = V.scenario_rule(cov, name)
        assert rule["reader_variant"] == W.BASE         # [choice, reversible] same sites as the base
    assert V.scenario_rule(cov, "permissive")["iucn_groups"] == ["hard"]
    assert V.scenario_rule(cov, "central")["iucn_groups"] is None
    assert V.scenario_rule(cov, "restrictive")["buffer_parameter"] == "protected.sensitivity_buffer_km"


def test_unknown_scenario_or_group_is_an_error(cov):
    with pytest.raises(V.CoverageError):
        V.scenario_rule(cov, "extreme")
    bad = copy.deepcopy(cov)
    bad["scenarios"]["permissive"]["iucn_groups"] = ["hard", "nonsense"]
    with pytest.raises(V.CoverageError):
        V.scenario_rule(bad, "permissive")


def test_protected_share_follows_the_configured_groups():
    groups = {g: np.zeros((2, 2), dtype=np.float32) for g in V.WDPA_GROUPS}
    groups["hard"][0, 0] = 0.3
    groups["iucn_iv"][0, 0] = 0.2
    groups["iucn_vi"][1, 1] = 0.5
    assert C.protected_share(groups, "permissive")[0, 0] == pytest.approx(0.3)          # default: hard only
    assert C.protected_share(groups, "permissive", ["hard", "iucn_iv"])[0, 0] == pytest.approx(0.5)
    assert C.protected_share(groups, "central")[1, 1] == pytest.approx(0.5)
    with pytest.raises(ValueError):
        C.protected_share(groups, "permissive", ["nonsense"])


# ---- indicative gate (D-66 (o)) --------------------------------------------------------------


OFFICIAL = {"low": 41.23, "central": 41.23, "high": 41.23}


def test_gate_is_indicative_reports_the_difference_and_never_fails():
    g = C.indicative_gate(5.0, OFFICIAL, "release not declared")        # far from the official value
    assert g["state"] == "indicative" and g["label"] == "release not declared"
    assert g["blocks_pipeline"] is False
    assert g["levels"]["central"] == {"official_pct": 41.23, "diff_pp": pytest.approx(5.0 - 41.23)}
    close = C.indicative_gate(41.23, OFFICIAL, "release not declared")
    assert close["levels"]["central"]["diff_pp"] == pytest.approx(0.0)
    assert close["state"] == "indicative"                              # same state near or far: it never passes or fails


def test_gate_without_an_official_value_is_not_evaluable_not_a_pass():
    g = C.indicative_gate(5.0, {"low": None, "central": None, "high": None}, "release not declared")
    assert g["state"] == "not_evaluable" and g["blocks_pipeline"] is False
    assert all(v["state"] == "not_evaluable" for v in g["levels"].values())


def test_gate_shows_the_figure_with_oecms_beside_it():
    g = C.indicative_gate(18.0, OFFICIAL, "release not declared", computed_with_oecm_pct=20.0, official_with_oecm=20.85)
    assert g["with_oecm"] == {"computed_pct": 20.0, "official_pct": 20.85, "diff_pp": pytest.approx(-0.85)}
    assert C.indicative_gate(18.0, OFFICIAL, "x")["with_oecm"] is None


def test_gate_with_a_blocked_level_reports_it_as_blocked():
    g = C.indicative_gate(10.0, {"low": 15.58, "central": 15.58, "high": None}, "release not declared",
                          blocked={"high": "OQ-42"})
    assert g["levels"]["high"] == {"state": "blocked", "reason": "OQ-42"}
    assert g["levels"]["central"]["diff_pp"] == pytest.approx(10.0 - 15.58)


def test_a_wildly_different_coverage_does_not_fail_the_report(root, bra, wcfg, cov):
    source = W.release_source(wcfg, root, "BRA")
    out = V.coverage_by_variant("BRA", source, BOUNDARY, "-180..180", cov, wdpa_cfg=wcfg)
    assert abs(out["gate"]["levels"]["central"]["diff_pp"]) > 30             # synthetic layer vs 41.23%
    assert out["gate"]["state"] == "indicative"


# ---- shipped configuration -------------------------------------------------------------------


def test_official_values_are_the_land_column_read_on_2026_12_01(cov):
    land = {iso: v["central"] for iso, v in cov["official_coverage"]["land_pct"].items()}
    assert land == {"BRA": 41.23, "CHN": 15.58, "IND": 19.81, "RUS": 11.46, "ZAF": 9.79}
    assert cov["official_coverage"]["land_pct_with_oecm"] == {"IND": 20.85}
    # the marine column is kept for reference only: the gate compares a terrestrial raster
    marine = cov["official_coverage"]["marine_pct_reference_only"]
    assert marine == {"BRA": 27.89, "CHN": 4.82, "IND": 0.15, "RUS": 2.21, "ZAF": 15.43}
    assert cov["official_coverage"]["label"] == "release not declared"
    assert cov["official_coverage"]["read_on"] == "2026-12-01"


def d66_table():
    """The official coverage table of D-66 in docs/METHODOLOGY.md: {iso: (land, marine, land with OECMs or None)}."""
    text = (W.REPO / "docs" / "METHODOLOGY.md").read_text(encoding="utf-8")
    section = text.split("## D-66", 1)[1].split("\n## ", 1)[0]
    number = r"(\d+\.\d+)"
    pattern = re.compile(rf"^[ \t]*\|\s*([A-Z]{{3}})\s*\|\s*{number}(?: \({number} with OECMs\))?\s*\|\s*{number}"
                         rf"(?: \({number} with OECMs\))?\s*\|\s*$", re.MULTILINE)
    return {m[1]: (float(m[2]), float(m[4]), float(m[3]) if m[3] else None) for m in pattern.finditer(section)}


def test_configured_values_equal_the_table_of_d66(cov):
    table = d66_table()
    assert sorted(table) == ["BRA", "CHN", "IND", "RUS", "ZAF"]
    official = cov["official_coverage"]
    for iso, (land, marine, with_oecm) in table.items():
        assert official["land_pct"][iso]["central"] == land, iso
        assert official["marine_pct_reference_only"][iso] == marine, iso
    assert official["land_pct_with_oecm"] == {iso: v[2] for iso, v in table.items() if v[2] is not None}


def test_the_five_countries_of_the_release_are_those_of_the_coverage_values(cov, wcfg):
    assert set(wcfg["countries"]) == set(cov["official_coverage"]["land_pct"])


def test_every_country_has_low_central_high_in_order(cov):
    for iso, v in cov["official_coverage"]["land_pct"].items():
        assert set(v) == {"low", "central", "high"}, iso
        known = [x for x in (v["low"], v["central"], v["high"]) if x is not None]
        assert known == sorted(known), iso


def test_china_high_level_stays_blocked(cov):
    assert cov["official_coverage"]["land_pct"]["CHN"]["high"] is None
    assert cov["blocked_levels"]["CHN"]["high"]["question"] == "OQ-42"
    china = yaml.safe_load((W.REPO / "config" / "china_pa.yaml").read_text(encoding="utf-8"))
    assert china["official_share"]["high"] is None


def test_enabling_the_blocked_china_level_is_an_error(cov, tmp_path):
    bad = copy.deepcopy(cov)
    bad["official_coverage"]["land_pct"]["CHN"]["high"] = 18.0
    path = tmp_path / "protected_coverage.yaml"
    path.write_text(yaml.safe_dump(bad), encoding="utf-8")
    with pytest.raises(V.CoverageError, match="OQ-42"):
        V.load_coverage_config(path)


def test_a_country_without_all_levels_is_an_error(cov, tmp_path):
    bad = copy.deepcopy(cov)
    del bad["official_coverage"]["land_pct"]["BRA"]["high"]
    path = tmp_path / "protected_coverage.yaml"
    path.write_text(yaml.safe_dump(bad), encoding="utf-8")
    with pytest.raises(V.CoverageError):
        V.load_coverage_config(path)


def test_gate_for_a_country_uses_the_config(cov):
    g = V.country_gate(cov, "CHN", 10.0)
    assert g["levels"]["high"]["state"] == "blocked" and g["levels"]["high"]["reason"] == "OQ-42"
    ind = V.country_gate(cov, "IND", 10.0, computed_with_oecm_pct=12.0)
    assert ind["with_oecm"]["official_pct"] == 20.85
    assert V.country_gate(cov, "BRA", 10.0)["with_oecm"] is None


# ---- report files ----------------------------------------------------------------------------


def test_report_is_written_in_json_and_markdown_with_the_label(root, bra, wcfg, cov, tmp_path):
    source = W.release_source(wcfg, root, "BRA")
    out = V.coverage_by_variant("BRA", source, BOUNDARY, "-180..180", cov, wdpa_cfg=wcfg)
    folder = tmp_path / "report"
    RUN.write_coverage_report({"BRA": out}, folder)
    assert (folder / "protected_coverage.json").is_file()
    text = (folder / "protected_coverage.md").read_text(encoding="utf-8")
    assert "release not declared" in text and "with_proposed" in text and "never the base" in text
    assert "OQ-42" in text
