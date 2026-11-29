"""Commands 8 and 8c acceptance tests on the criteria rasters (run with ``pytest -m data``).

They read ``interim/<ISO>/criteria/<tech>`` and ``outputs/qc/criteria_*`` written by
``python -m gfb.criteria.run``; a missing country is skipped. The smoke test reruns the criteria stage of South
Africa and Brazil from scratch (caches deleted).
"""

from __future__ import annotations

import json
import shutil

import numpy as np
import pandas as pd
import pytest
import rasterio
from conftest import REPO

from gfb.core.config import (
    ConfigError,
    assert_stage_ready,
    load_parameters,
    load_settings,
)
from gfb.core.rng import RunRng
from gfb.criteria import run as CR
from gfb.harmonize import masks as M

pytestmark = pytest.mark.data

ISO = ["BRA", "RUS", "IND", "CHN", "ZAF"]
TECHS = ["solar_pv", "wind_onshore"]
RAW_LAYERS = ["resource_raw", "terrain", "grid_raw", "road_raw", "f_avail"]


@pytest.fixture(scope="module")
def S():
    try:
        return load_settings(REPO / "config" / "settings.yaml")
    except ConfigError as exc:
        pytest.skip(f"environment not configured: {exc}")


def _cdir(S, iso, tech):
    d = S.data_dir("interim") / iso / "criteria" / tech
    if not (d / "domain.tif").is_file():
        pytest.skip(f"{iso} {tech} criteria not built yet")
    return d


def _read(p):
    with rasterio.open(p) as ds:
        return ds.read(1)


@pytest.mark.parametrize("iso", ISO)
@pytest.mark.parametrize("tech", TECHS)
def test_no_nan_in_the_eligible_domain_and_masks_are_respected(S, iso, tech):
    d = _cdir(S, iso, tech)
    base = S.data_dir("interim") / iso
    elig = _read(d / "domain.tif").astype(bool)
    flags = _read(base / "scope_masks.tif")
    inside = _read(base / "country_mask.tif").astype(bool)
    assert not (elig & ~inside).any()
    assert not (elig & ((flags & M.TECH_BITS[tech]) != 0)).any()           # D-08/D-20/D-25 masks leave the domain
    for name in RAW_LAYERS + ["resource_norm", "grid_norm", "road_norm"]:
        a = _read(d / f"{name}.tif")
        assert np.isfinite(a[elig]).all(), (iso, tech, name)
        assert not np.isfinite(a[~elig]).any(), (iso, tech, name)         # nothing written outside the domain
    fa = _read(d / "f_avail.tif")[elig]
    assert fa.min() > 0.0 and fa.max() <= 1.0 + 1e-6                        # D-36: every pixel with f_avail > 0, no f_min
    for name in ("terrain", "resource_norm", "grid_norm", "road_norm"):
        a = _read(d / f"{name}.tif")[elig]
        assert a.min() >= -1e-6 and a.max() <= 1.0 + 1e-6, (iso, tech, name)


@pytest.mark.parametrize("iso", ISO)
def test_reports_gate_and_correlation_matrices(S, iso):
    qc = S.data_dir("outputs") / "qc"
    f = qc / f"criteria_{iso}.json"
    if not f.is_file():
        pytest.skip(f"{iso} criteria report missing")
    r = json.loads(f.read_text(encoding="utf-8"))
    assert r["draft"] is True
    for t in TECHS:
        x = r["techs"][t]
        assert all(c >= CR.GATE for c in x["coverage"].values()), x["coverage"]
        assert 0 < x["available_km2"] <= x["domain_after_explicit_masks_km2"]
        assert x["available_km2"] <= x["country_km2"]
        m = pd.read_csv(qc / f"criteria_correlation_{iso}_{t}.csv", index_col=0)
        assert list(m.columns) == CR.CORR_COLS
        v = m.values
        assert np.allclose(np.diag(v), 1.0) and np.allclose(v, v.T, equal_nan=True)
        assert np.nanmax(np.abs(v)) <= 1.0 + 1e-9
        assert r["correlation"][t]["sample_size"] > 1000


def test_draft_mode_is_required_only_while_parameters_are_open():
    params, reqs = load_parameters(REPO / "config" / "parameters.yaml")
    any_open = any(params[n].is_open for n in reqs["criteria"])
    if any_open:
        with pytest.raises(Exception):
            assert_stage_ready("criteria", params, reqs)
    else:
        assert_stage_ready("criteria", params, reqs)


@pytest.mark.parametrize("iso", ["ZAF", "BRA"])
def test_smoke_criteria_stage_runs_from_scratch(S, iso):
    """The pipeline up to the eligibility mask runs for ZAF and BRA with every cached intermediate deleted (the
    harmonized rasters of Command 7 are the input)."""
    base = S.data_dir("interim") / iso
    if not (base / "land_cover_fractions.tif").is_file():
        pytest.skip(f"{iso} not harmonized")
    shutil.rmtree(base / "criteria", ignore_errors=True)
    for n in ("terrain_solar_pv", "terrain_wind_onshore", "fslope_solar_pv", "fslope_wind_onshore", "wdpa_fractions",
              "water_exclusion_lakes_0.5km", "dist_road_km", "dist_grid_km"):
        (base / f"{n}.tif").unlink(missing_ok=True)
    params, reqs = load_parameters(REPO / "config" / "parameters.yaml")
    assert_stage_ready("criteria", params, reqs, allow_open=True)
    r = CR.run_country(S, params, iso, force=True, maps=False, rng=RunRng(S.rng.root_seed))
    for t in TECHS:
        assert r["techs"][t]["available_km2"] > 0
        assert (base / "criteria" / t / "domain.tif").is_file()

