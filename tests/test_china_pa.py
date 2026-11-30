"""D-57 (e), China sensitivities: synthetic inputs only."""

import hashlib
from pathlib import Path

import numpy as np
import pytest
import rasterio
import yaml

from gfb.criteria import report_china_pa as R
from gfb.criteria import vectors
from gfb.criteria.run import TECHS
from gfb.harmonize.grid import Grid

ROOT = Path(__file__).resolve().parents[1]


def test_uniform_factor_does_not_count_the_public_share_twice():
    assert R.uniform_factor(0.5, 0.2) == pytest.approx(0.625)
    for official, public in ((0.2, 0.2), (0.1, 0.2), (1.0, 0.2)):
        with pytest.raises(R.ChinaPaError):
            R.uniform_factor(official, public)


def test_upper_bound_takes_the_densest_cells_first():
    avail, free = np.array([1.0, 9.0, 4.0]), np.array([10.0, 10.0, 10.0])
    assert R.upper_bound_removed(avail, free, 15.0) == pytest.approx(9.0 + 0.5 * 4.0)
    assert R.upper_bound_removed(avail, free, 100.0) == pytest.approx(14.0)
    uniform = avail.sum() * 15.0 / free.sum()
    assert R.upper_bound_removed(avail, free, 15.0) >= uniform


@pytest.mark.parametrize("avail, free, budget", [([1.0], [0.0], 1.0), ([2.0], [1.0], 1.0), ([1.0], [2.0], 0.0)])
def test_upper_bound_rejects_impossible_input(avail, free, budget):
    with pytest.raises(R.ChinaPaError):
        R.upper_bound_removed(np.array(avail), np.array(free), budget)


def test_added_layer_rescales_only_the_new_protection():
    got = R.added_layer_area(np.array([8.0, 8.0]), np.array([0.2, 0.2]), np.array([0.2, 0.6]))
    assert got == pytest.approx([8.0, 4.0])
    with pytest.raises(R.ChinaPaError):
        R.added_layer_area(np.array([1.0]), np.array([1.0]), np.array([1.0]))


def test_reserve_layer_needs_the_declared_files(tmp_path):
    with pytest.raises(R.ChinaPaError):
        R.reserve_layer(tmp_path, {".shp": "0" * 64})
    shp = tmp_path / "layer.shp"
    shp.write_bytes(b"abc")
    assert R.reserve_layer(tmp_path, {".shp": hashlib.sha256(b"abc").hexdigest()}) == shp
    with pytest.raises(R.ChinaPaError):
        R.reserve_layer(tmp_path, {".shp": "0" * 64})
    with pytest.raises(R.ChinaPaError):
        R.reserve_layer(tmp_path, {".shp": hashlib.sha256(b"abc").hexdigest(), ".dbf": "0" * 64})


def _rasters(interim: Path, grid: Grid, f_prot: np.ndarray, f_avail: np.ndarray) -> None:
    prof = {"driver": "GTiff", "height": grid.height, "width": grid.width, "crs": "EPSG:4326", "transform": grid.transform}
    groups = np.zeros((len(vectors.WDPA_GROUPS), *grid.shape), dtype=np.float32)
    groups[-1] = f_prot
    layers = {"country_mask.tif": np.ones((1, *grid.shape), dtype=np.uint8), "wdpa_fractions.tif": groups}
    layers.update({f"criteria/{t}/f_avail.tif": f_avail[None].astype(np.float32) for t in TECHS})
    for name, data in layers.items():
        path = interim / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with rasterio.open(path, "w", count=data.shape[0], dtype=data.dtype, **prof) as dst:
            dst.write(data)


def test_evaluate_and_summarize_on_a_synthetic_country(tmp_path):
    grid = Grid(100.0, 30.0, 0.5, 2, 2, "-180..180")
    f_prot = np.array([[0.2, 0.0], [0.0, 0.0]], dtype=np.float32)
    f_avail = np.array([[0.4, 0.5], [0.0, 1.0]], dtype=np.float32)
    _rasters(tmp_path, grid, f_prot, f_avail)

    same = R.evaluate(tmp_path, grid, f_prot, 1e-6, f_prot)
    base = R.summarize(same, {"low": 0.5, "central": 0.5, "high": None})
    for v in base["techs"].values():
        assert v["with_layer_km2"] == pytest.approx(v["available_km2"], rel=1e-6)
    assert base["official"]["high"] is None
    case = base["official"]["central"]
    assert case["uniform_factor"] == pytest.approx((1 - 0.5) / (1 - base["public_share"]))
    for t, v in case["techs"].items():
        assert v["upper_bound_unrestricted_km2"] <= v["upper_bound_proportional_km2"] <= v["uniform_km2"] <= base["techs"][t]["available_km2"]

    cfg = yaml.safe_load((ROOT / "config" / "china_pa.yaml").read_text(encoding="utf-8"))
    text = R.markdown(base, cfg)
    assert "(1 - o) / (1 - p)" in text and "o is the official" in text and "p is the share" in text
    bounds = [line for line in text.splitlines() if line.startswith("|") and "upper bound" in line]
    assert len(bounds) == 2 * 2 * len(TECHS)  # two levels run, with and without the assumption, per technology
    assert all(("assuming proportional protection" in line) != ("without the proportional assumption" in line) for line in bounds)

    full = R.evaluate(tmp_path, grid, np.ones(grid.shape, dtype=np.float32), 1e-6, f_prot)
    assert all(v == pytest.approx(0.0) for v in full["available_with_layer_km2"].values())

    with pytest.raises(R.ChinaPaError, match="differs from the pipeline raster"):
        R.evaluate(tmp_path, grid, f_prot, 1e-6, f_prot + 0.01)
    (tmp_path / "wdpa_fractions.tif").unlink()
    with pytest.raises(R.ChinaPaError, match="not found"):
        R.evaluate(tmp_path, grid, f_prot, 1e-6, f_prot)


def test_existing_output_directory_is_refused(tmp_path):
    with pytest.raises(R.ChinaPaError, match="already exists"):
        R.main(["--reserves", str(tmp_path), "--out", str(tmp_path)])


def test_repository_configuration_declares_source_levels_and_hashes():
    cfg = yaml.safe_load((ROOT / "config" / "china_pa.yaml").read_text(encoding="utf-8"))
    share = cfg["official_share"]
    assert share["source"] and share["central"] == pytest.approx(0.156) and set(R.LEVELS) <= set(share)
    nr = cfg["nature_reserves"]
    assert nr["origin"] == "not confirmed"
    assert all(len(v) == 64 for v in [nr["archive_sha256"], *nr["members_sha256"].values()])
