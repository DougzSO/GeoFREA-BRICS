"""G32-PREP item 11: free-memory gate before each country stage, with a log of the minimum free memory per stage."""

import json
from pathlib import Path

import pytest

from gfb.core import memgate as MG

ROOT = Path(__file__).resolve().parents[1]


def cfg(**over):
    base = {"min_free_gb": {"low": 1.0, "central": 1.2, "high": 1.5}, "by_country": {}, "sample_seconds": 0.01,
            "source": "test"}
    return {**base, **over}


def test_repository_config_is_valid_and_has_low_central_high_and_a_source():
    c = MG.load_config()
    lo, ce, hi = (c["min_free_gb"][k] for k in ("low", "central", "high"))
    assert 0 < lo <= ce <= hi and c["source"] and c["sample_seconds"] > 0


@pytest.mark.parametrize("bad", [{"min_free_gb": {"low": 2.0, "central": 1.0, "high": 3.0}}, {"min_free_gb": {"low": 1.0, "central": 1.2}},
                                 {"sample_seconds": 0}, {"source": ""}, {"by_country": {"BRA": {"low": 0, "central": 1, "high": 2}}}])
def test_invalid_config_is_an_error(bad):
    with pytest.raises(MG.MemoryGateError):
        MG.validate_config(cfg(**bad))


def test_threshold_uses_the_country_value_before_the_default():
    c = cfg(by_country={"IND": {"low": 1.5, "central": 2.0, "high": 2.5}})
    assert MG.threshold(c, "BRA", "central") == 1.2 and MG.threshold(c, "IND", "central") == 2.0 and MG.threshold(c, "IND", "high") == 2.5


def test_stage_stops_before_running_when_free_memory_is_below_the_gate(tmp_path):
    log = tmp_path / "gate.jsonl"
    ran = []
    gate = MG.Gate(cfg(), log, free_reader=lambda: 0.9)
    with pytest.raises(MG.MemoryGateError, match=r"RUS.*rasterize.*0\.90.*1\.20"), gate.stage("RUS", "rasterize"):
        ran.append(1)
    assert not ran
    row = json.loads(log.read_text(encoding="utf-8").splitlines()[-1])
    assert row["ok"] is False and row["iso"] == "RUS" and row["free_before_gb"] == 0.9


def test_stage_logs_the_minimum_free_memory_it_saw(tmp_path):
    log = tmp_path / "gate.jsonl"
    seen = iter([2.0, 1.6, 1.3, 1.9, 1.9, 1.9, 1.9, 1.9, 1.9, 1.9, 1.9, 1.9, 1.9, 1.9, 1.9, 1.9, 1.9, 1.9, 1.9, 1.9, 1.9, 1.9])
    gate = MG.Gate(cfg(), log, free_reader=lambda: next(seen, 1.9))
    with gate.stage("BRA", "protected"):
        import time

        time.sleep(0.2)
    row = json.loads(log.read_text(encoding="utf-8").splitlines()[-1])
    assert row["ok"] is True and row["free_before_gb"] == 2.0 and row["free_min_gb"] <= 1.3 and row["seconds"] >= 0.2
    assert row["required_gb"] == 1.2 and row["level"] == "central"


def test_a_failing_stage_is_logged_and_the_error_propagates(tmp_path):
    log = tmp_path / "gate.jsonl"
    gate = MG.Gate(cfg(), log, free_reader=lambda: 3.0)
    with pytest.raises(ValueError, match="boom"), gate.stage("ZAF", "water"):
        raise ValueError("boom")
    row = json.loads(log.read_text(encoding="utf-8").splitlines()[-1])
    assert row["ok"] is False and "ValueError" in row["error"]


def test_the_default_reader_returns_a_positive_number_of_gigabytes():
    assert MG.read_free_gb() > 0


def test_the_pipeline_mains_use_the_gate():
    for rel in ("criteria/run.py", "potential/tables.py", "economics/joint.py", "potential/prepare.py"):
        assert "memgate" in (ROOT / "src" / "gfb" / rel).read_text(encoding="utf-8"), rel
