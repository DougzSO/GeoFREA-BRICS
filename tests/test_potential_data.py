"""Command 11 acceptance tests on real data (run with ``pytest -m data``): the tables reproduce the Command 8 available area at the central
parameters, the slope grid is monotone, and the outputs are consistent."""

from __future__ import annotations

import json

import numpy as np
import pytest
import rasterio

from gfb.core.config import ConfigError, load_parameters, load_settings
from gfb.potential import mc
from gfb.potential import tables as T
from conftest import REPO

pytestmark = pytest.mark.data

ISO = ["BRA", "RUS", "IND", "CHN", "ZAF"]
TECHS = ["solar_pv", "wind_onshore"]


@pytest.fixture(scope="module")
def S():
    try:
        return load_settings(REPO / "config" / "settings.yaml")
    except ConfigError as exc:
        pytest.skip(f"environment not configured: {exc}")


@pytest.fixture(scope="module")
def P():
    return load_parameters(REPO / "config" / "parameters.yaml")[0]


@pytest.mark.parametrize("iso", ISO)
@pytest.mark.parametrize("tech", TECHS)
def test_tables_reproduce_criteria_area_at_central_parameters(S, P, iso, tech):
    tp = T.table_path(S, iso, tech)
    rep = S.data_dir("outputs") / "qc" / f"criteria_{iso}.json"
    if not (tp.is_file() and rep.is_file()):
        pytest.skip(f"tables or criteria report of {iso} missing")
    tab = T.load_tables(tp)
    cum = T.cumulative(tab)
    ev = mc.central_eval(tab, cum, mc.param_ranges(P, tech))
    ref = json.loads(rep.read_text(encoding="utf-8"))["techs"][tech]["available_km2"]
    assert abs(ev["area_km2"] / ref - 1) < 1e-3


@pytest.mark.parametrize("iso", ["ZAF"])
@pytest.mark.parametrize("tech", TECHS)
def test_slope_grid_is_monotone_in_the_limit(S, iso, tech):
    f = S.data_dir("interim") / iso / f"fslope_grid_{tech}.tif"
    if not f.is_file():
        pytest.skip("slope grid missing")
    with rasterio.open(f) as ds:
        lim = [float(x) for x in ds.descriptions]
        a = ds.read(out_shape=(ds.count, ds.height // 4, ds.width // 4)).astype(np.float32)
    assert lim == sorted(lim)
    a[a == 255] = np.nan
    assert np.all(np.nanmean(np.diff(a, axis=0), axis=(1, 2)) >= -1e-6)


@pytest.mark.parametrize("iso", ISO)
def test_potential_outputs_pass_the_sanity_tests(S, iso):
    f = S.data_dir("outputs") / "qc" / f"potential_{iso}.json"
    if not f.is_file():
        pytest.skip("potential report missing")
    r = json.loads(f.read_text(encoding="utf-8"))
    for t, x in r["techs"].items():
        assert not x["sanity"]["failures"], (iso, t, x["sanity"]["failures"])
        g = x["main"]["gw"]
        assert g["p05"] <= g["p50"] <= g["p95"] and g["p05"] > 0
        assert x["main"]["twh_yr"]["p05"] <= x["main"]["twh_yr"]["p95"]
