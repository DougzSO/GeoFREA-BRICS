import pytest
import yaml

from gfb.core.config import (
    ConfigError,
    OpenParametersError,
    ParameterError,
    assert_stage_ready,
    load_parameters,
    load_settings,
    parse_parameters,
    read_dotenv,
)
from gfb.core.schemas import Parameter
from conftest import REPO, write_settings

GOOD = {"low": 1.0, "central": 2.0, "high": 3.0, "unit": "USD/kW", "source_abnt": "AUTOR. Titulo. 2024."}


def test_parameter_range_accepted():
    p = Parameter(**GOOD)
    assert (p.low, p.central, p.high) == (1.0, 2.0, 3.0) and not p.is_open


def test_single_value_in_tree_rejected():
    with pytest.raises(ParameterError, match="single value"):
        parse_parameters({"lcoe": {"capex": 700}})


@pytest.mark.parametrize("bad", [
    {**GOOD, "low": 2.0, "central": 2.0, "high": 2.0},          # degenerate range
    {**GOOD, "low": 3.0, "central": 2.0, "high": 1.0},          # unordered
    {**GOOD, "source_abnt": ""},                                 # no source but status OK
    {**GOOD, "unit": ""},                                        # no unit
    {**GOOD, "central": None},                                   # missing value
])
def test_invalid_parameters_rejected(bad):
    with pytest.raises(ParameterError):
        parse_parameters({"x": bad})


def test_unknown_field_rejected():
    with pytest.raises(ParameterError):
        parse_parameters({"x": {**GOOD, "value": 5}})


def test_open_parameter_may_lack_values_and_source():
    tree = parse_parameters({"wacc": {"status": "OPEN", "unit": "fraction", "notes": "no source yet"}})
    assert tree["wacc"].is_open and tree["wacc"].central is None


def test_stage_refuses_open_parameters_and_lists_them(tmp_path):
    f = tmp_path / "p.yaml"
    f.write_text(yaml.safe_dump({
        "parameters": {
            "lcoe": {"capex": GOOD, "wacc": {"status": "OPEN", "unit": "fraction"}, "life": {"status": "OPEN", "unit": "years"}},
            "other": {"x": GOOD},
        },
        "stage_requirements": {"lcoe": ["lcoe.capex", "lcoe.wacc", "lcoe.life"], "potential": ["other.x"]},
    }), encoding="utf-8")
    params, reqs = load_parameters(f)
    with pytest.raises(OpenParametersError) as e:
        assert_stage_ready("lcoe", params, reqs)
    assert e.value.open_names == ["lcoe.wacc", "lcoe.life"]
    assert "lcoe.wacc" in str(e.value) and "lcoe.life" in str(e.value)
    assert_stage_ready("potential", params, reqs)                  # no OPEN: passes
    assert_stage_ready("lcoe", params, reqs, allow_open=True)      # draft mode


def test_undeclared_stage_is_an_error_not_a_pass():
    with pytest.raises(ConfigError, match="no declared"):
        assert_stage_ready("mystery", {}, {})


def test_requirement_on_undefined_parameter_rejected(tmp_path):
    f = tmp_path / "p.yaml"
    f.write_text(yaml.safe_dump({"parameters": {}, "stage_requirements": {"s": ["nope"]}}), encoding="utf-8")
    with pytest.raises(ConfigError, match="undefined"):
        load_parameters(f)


def test_repo_parameters_file_loads():
    params, reqs = load_parameters(REPO / "config" / "parameters.yaml")
    # After D-39 and D-41 the only OPEN parameter is the solar minimum CF (OQ-26); AUTHOR_ASSUMPTION and STRUCTURAL remain
    assert params and set(reqs) == {"criteria"}
    assert all(p.central is not None for p in params.values())
    assert [n for n, p in params.items() if p.is_open] == ["resource.cf_min.solar_pv"]
    assert any(p.is_author_assumption for p in params.values()) and any(p.status == "STRUCTURAL" for p in params.values())
    assert all(p.low <= p.central <= p.high for p in params.values() if not p.is_open)
    with pytest.raises(OpenParametersError):
        assert_stage_ready("criteria", params, reqs)
    assert_stage_ready("criteria", params, reqs, allow_open=True)
    assert params["resource.cf_min.wind_onshore"].central == 0.30
    assert params["landcover.usable.solar_pv.c30"].central == 0.10          # D-39: Dupont 2020
    assert params["landcover.usable.wind_onshore.c30"].high == 1.0          # min(1.25 x 0.8, 1)


def test_settings_missing_env_var_is_an_error():
    with pytest.raises(ConfigError, match="GFB_DATA_ROOT"):
        load_settings(REPO / "config" / "settings.yaml", env={"GFB_RAW_ROOT": "x"})


def test_repo_settings_load_with_env():
    s = load_settings(REPO / "config" / "settings.yaml", env={"GFB_DATA_ROOT": "D1", "GFB_RAW_ROOT": "R1"})
    assert [c.iso3 for c in s.countries] == ["BRA", "RUS", "IND", "CHN", "ZAF"]
    assert s.country("RUS").longitude_convention == "0..360"
    assert s.grid.resolution_deg == 0.01 and s.technologies == ["solar_pv", "wind_onshore"]
    assert s.roads.regions_file.is_file()


def test_biomass_rejected_by_settings(tmp_path):
    p = write_settings(tmp_path, technologies=["solar_pv", "biomass"])
    with pytest.raises(ConfigError):
        load_settings(p, env={})


def test_rng_seed_is_required(tmp_path):
    p = write_settings(tmp_path)
    doc = yaml.safe_load(p.read_text(encoding="utf-8"))
    del doc["rng"]
    p.write_text(yaml.safe_dump(doc), encoding="utf-8")
    with pytest.raises(ConfigError):
        load_settings(p, env={})


def test_dotenv_parsing(tmp_path):
    f = tmp_path / ".env"
    f.write_text("# c\nA=1\nB='two'\nEMPTY=\n", encoding="utf-8")
    assert read_dotenv(f) == {"A": "1", "B": "two", "EMPTY": ""}
    assert read_dotenv(tmp_path / "missing") == {}


def test_open_parameter_may_carry_a_central_only_provisional_value():
    ok = parse_parameters({"slope": {"status": "OPEN", "unit": "degree", "central": 12.0}})
    assert ok["slope"].is_open and ok["slope"].central == 12.0
    with pytest.raises(ParameterError):
        parse_parameters({"slope": {"status": "OPEN", "unit": "degree", "low": 5.0}})
    with pytest.raises(ParameterError):
        parse_parameters({"slope": {"status": "OPEN", "unit": "degree", "low": 20.0, "central": 12.0}})


def test_author_assumption_tier_is_forbidden_with_a_source():
    from pydantic import ValidationError

    from gfb.core.schemas import Parameter

    ok = Parameter(status="AUTHOR_ASSUMPTION", unit="dimensionless", low=0.5, central=0.8, high=0.9, notes="analogy")
    assert ok.is_author_assumption and not ok.is_open
    with pytest.raises(ValidationError):
        Parameter(status="AUTHOR_ASSUMPTION", unit="dimensionless", low=0.5, central=0.8, high=0.9, notes="x", source_abnt="SOME SOURCE")
    with pytest.raises(ValidationError):
        Parameter(status="AUTHOR_ASSUMPTION", unit="dimensionless", low=0.5, central=0.8, high=0.9)       # notes required
    with pytest.raises(ValidationError):
        Parameter(status="AUTHOR_ASSUMPTION", unit="dimensionless", central=0.8, notes="x")               # needs the range


def test_structural_tier():
    from pydantic import ValidationError

    from gfb.core.schemas import Parameter

    ok = Parameter(status="STRUCTURAL", unit="dimensionless", low=0.0, central=0.0, high=0.0, source_abnt="LOPEZ 2012")
    assert not ok.is_open
    with pytest.raises(ValidationError):
        Parameter(status="STRUCTURAL", unit="dimensionless", low=0.0, central=0.0, high=0.0)            # source required
    with pytest.raises(ValidationError):
        Parameter(status="STRUCTURAL", unit="dimensionless", low=0.0, central=0.3, high=0.5, source_abnt="x")
