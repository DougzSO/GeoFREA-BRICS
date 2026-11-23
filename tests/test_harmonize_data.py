"""Command 7 acceptance tests on the harmonized rasters in ``interim/<ISO>`` (run with ``pytest -m data``).

They need ``python -m gfb.harmonize.run`` to have been run; a missing country is skipped. The criteria are
those of the command: grid area within 1% of the polygon area, at least 99.9% coverage of every layer
outside the D-08/D-20 masks, no empty column between 179 and 181 degrees in the Russian grid, and no NaN in
the eligible domain.
"""

from __future__ import annotations

import json

import numpy as np
import pytest
import rasterio

from gfb.core.config import ConfigError, load_settings
from gfb.harmonize import masks as M
from conftest import REPO

pytestmark = pytest.mark.data

ISO = ["BRA", "RUS", "IND", "CHN", "ZAF"]
SOLAR = ["pvout_kwh_kwp_day"]
WIND = ["wind_speed_100m", "wind_cf_iec1", "wind_cf_iec2", "wind_cf_iec3"]
TERRAIN = ["elevation_m", "slope_deg"]

# Known data gaps that the 99.9% criterion cannot close, with the largest tolerated missing share of the
# domain (anything beyond fails). They are properties of the source products, reported in
# docs/LIMITATIONS.md (L-02, L-09) and decided by the author in OPEN_QUESTIONS.md (OQ-14, OQ-15):
#   IND wind: the GWA India file has no data in Arunachal Pradesh and parts of Jammu and Kashmir (3.1%);
#   IND terrain: river delta and coastal water inside the GADM polygon, 0.12%;
#   CHN wind: the GWA China file has no data in disputed areas such as Aksai Chin (0.4%);
#   RUS solar: GSA PVOUT has data only up to about 60N in Russia (33% of the domain north of the D-08 limit).
KNOWN_GAPS = {("IND", name): 0.035 for name in WIND}
KNOWN_GAPS.update({("IND", name): 0.002 for name in TERRAIN})
KNOWN_GAPS.update({("CHN", name): 0.005 for name in WIND})
KNOWN_GAPS[("RUS", "pvout_kwh_kwp_day")] = 0.34


@pytest.fixture(scope="module")
def S():
    try:
        return load_settings(REPO / "config" / "settings.yaml")
    except ConfigError as exc:
        pytest.skip(f"environment not configured: {exc}")


def _dir(S, iso):
    d = S.data_dir("interim") / iso
    if not (d / "country_mask.tif").is_file():
        pytest.skip(f"{iso} not harmonized yet")
    return d


def _read(path):
    with rasterio.open(path) as ds:
        return ds.read()


@pytest.mark.parametrize("iso", ISO)
def test_grid_area_within_one_percent_of_the_polygon(S, iso):
    _dir(S, iso)
    r = json.loads((S.data_dir("outputs") / "qc" / f"harmonization_{iso}.json").read_text(encoding="utf-8"))
    assert abs(r["area_diff"]) <= 0.01
    assert r["grid"]["res"] == 0.01


@pytest.mark.parametrize("iso", ISO)
def test_every_layer_covers_99_9_percent_outside_the_masks(S, iso):
    _dir(S, iso)
    r = json.loads((S.data_dir("outputs") / "qc" / f"harmonization_{iso}.json").read_text(encoding="utf-8"))
    names = {x["layer"] for x in r["layers"]}
    assert {"pvout_kwh_kwp_day", "wind_cf_iec1", "wind_cf_iec2", "wind_cf_iec3", "wind_speed_100m",
            "elevation_m", "slope_deg", "land_cover_fractions"} <= names
    bad = [
        (x["layer"], x["coverage_excluding_masks"])
        for x in r["layers"]
        if x["coverage_excluding_masks"] < 1.0 - KNOWN_GAPS.get((iso, x["layer"]), 0.001)
    ]
    assert not bad, bad


@pytest.mark.parametrize("iso", ISO)
def test_no_nan_in_the_eligible_domain_of_each_technology(S, iso):
    """NaN is allowed only inside the areas masked by D-08/D-20 (checked cell by cell, at 99.9% of the area)."""
    d = _dir(S, iso)
    inside = _read(d / "country_mask.tif")[0].astype(bool)
    flags = _read(d / "scope_masks.tif")[0]
    area = _read(d / "area_km2.tif")[0]
    for tech, layers in (("solar_pv", SOLAR + TERRAIN), ("wind_onshore", WIND + TERRAIN)):
        dom = M.eligible_domain(inside, flags, tech)
        total = float(area[dom].sum(dtype=np.float64))
        for name in layers:
            a = _read(d / f"{name}.tif")[0]
            missing = float(area[dom & ~np.isfinite(a)].sum(dtype=np.float64))
            assert missing / total <= KNOWN_GAPS.get((iso, name), 0.001), (iso, tech, name, missing / total)


def test_russian_grid_has_no_seam_between_179_and_181(S):
    d = _dir(S, "RUS")
    r = json.loads((S.data_dir("outputs") / "qc" / "harmonization_RUS.json").read_text(encoding="utf-8"))
    assert r["grid"]["lon_convention"] == "0..360" and r["grid"]["west"] >= 0 and r["grid"]["west"] + r["grid"]["width"] * 0.01 > 181
    seam = r["seam_empty_columns_179_181"]
    # layers that span the antimeridian (wind) have no empty column at all; every layer has none in its domain
    # (PVOUT is excluded from the second check: it ends near 60N, which is a coverage limit, not a seam)
    assert all(seam[k]["all"] == 0 for k in WIND), seam
    assert all(v["domain"] == 0 for k, v in seam.items() if k != "pvout_kwh_kwp_day"), seam
    # independent check on the written rasters: the wind raster spans the antimeridian (179 to 181), the
    # elevation raster only the part west of 180 (D-20 masks the area east of it)
    inside = _read(d / "country_mask.tif")[0].astype(bool)
    for name, hi in (("wind_cf_iec2", 181.0), ("elevation_m", 180.0)):
        with rasterio.open(d / f"{name}.tif") as ds:
            lon = ds.transform.c + ds.transform.a * (np.arange(ds.width) + 0.5)
            z = ds.read(1)
        cols = np.where((lon >= 179.0) & (lon < hi))[0]
        assert len(cols) > 0
        for c in cols:
            if inside[:, c].any():
                assert np.isfinite(z[:, c][inside[:, c]]).any(), f"{name}: empty column at lon {lon[c]:.3f}"


def test_scope_mask_areas_are_reported(S):
    p = S.data_dir("outputs") / "qc" / "harmonization_masks.csv"
    if not p.is_file():
        pytest.skip("masks report not written")
    import pandas as pd

    m = pd.read_csv(p)
    assert {"RUS", "IND"} <= set(m["country"])
    arctic = m[(m["country"] == "RUS") & (m["mask"] == "north of 78N")].iloc[0]
    assert 0.0 < arctic["share_of_national_area"] < 0.01 and arctic["area_km2"] > 0
    east = m[(m["country"] == "RUS") & (m["mask"] == "east of 180E")].iloc[0]
    assert east["area_km2"] > 0


@pytest.mark.parametrize("iso", ISO)
def test_land_cover_shares_sum_to_one(S, iso):
    d = _dir(S, iso)
    inside = _read(d / "country_mask.tif")[0].astype(bool)
    with rasterio.open(d / "land_cover_fractions.tif") as ds:
        n = ds.count
        # sample rows to bound the memory
        rows = np.linspace(0, ds.height - 1, 200).astype(int)
        for r in rows:
            f = ds.read(window=((r, r + 1), (0, ds.width)))[:, 0, :]
            ok = inside[r] & np.isfinite(f).all(axis=0)
            if ok.any():
                assert np.allclose(f[:, ok].sum(axis=0), 1.0, atol=1e-3)
    assert n == 11
