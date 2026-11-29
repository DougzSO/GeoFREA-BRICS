"""Pydantic schemas for settings and parameters.

Rule 4 of the project: no parameter is a single value. A parameter is
``{low, central, high, unit, source_abnt, notes}``. A parameter without a source has status
``OPEN`` and any stage that depends on it refuses to run (see ``gfb.core.config``).
"""

from __future__ import annotations

from itertools import pairwise
from pathlib import Path
from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

# --------------------------------------------------------------------------------------
# Parameters
# --------------------------------------------------------------------------------------


class Parameter(BaseModel):
    """A model parameter in range form.

    ``status == "OK"`` requires ``low <= central <= high``, ``low < high``, a unit and a source.
    ``status == "AUTHOR_ASSUMPTION"`` is a parameter without a source but with a declared range (never with a source).
    ``status == "OPEN"`` marks a parameter without a primary source; values may be absent or
    provisional (``central`` at least; provisional values are only usable in draft mode, Command 9).
    ``status == "STRUCTURAL"`` is an exclusion rule stated by a source (0 or 1, low == central == high).
    """

    model_config = ConfigDict(extra="forbid")

    status: Literal["OK", "OPEN", "AUTHOR_ASSUMPTION", "STRUCTURAL"] = "OK"
    low: Optional[float] = None
    central: Optional[float] = None
    high: Optional[float] = None
    unit: str = ""
    source_abnt: Optional[str] = None
    notes: Optional[str] = None

    @property
    def is_open(self) -> bool:
        return self.status == "OPEN"

    @property
    def is_author_assumption(self) -> bool:
        return self.status == "AUTHOR_ASSUMPTION"

    @model_validator(mode="after")
    def _check(self) -> "Parameter":
        if not self.unit.strip():
            raise ValueError("unit is required (use 'dimensionless' when there is none)")
        vals = (self.low, self.central, self.high)
        if self.status == "OK":
            if any(v is None for v in vals):
                raise ValueError("status OK requires low, central and high")
            if not (self.low <= self.central <= self.high):  # type: ignore[operator]
                raise ValueError("require low <= central <= high")
            if self.low == self.high:
                raise ValueError(
                    "single-valued parameter rejected: low == high. Parameters must be "
                    "ranges; fixed physical constants belong in gfb.core.constants"
                )
            if not (self.source_abnt and self.source_abnt.strip()):
                raise ValueError("status OK requires source_abnt (otherwise mark it OPEN)")
        elif self.status == "STRUCTURAL":
            # A structural zero (or one) that a source states as an exclusion rule, not an estimated quantity (OQ-24).
            if any(v is None for v in vals) or not (self.low == self.central == self.high):
                raise ValueError("STRUCTURAL requires low == central == high")
            if self.central not in (0.0, 1.0):
                raise ValueError("STRUCTURAL is only for exclusion rules (0 or 1)")
            if not (self.source_abnt and self.source_abnt.strip()):
                raise ValueError("STRUCTURAL requires source_abnt")
        elif self.status == "AUTHOR_ASSUMPTION":
            # Tier of Command 8c: no primary source, a declared wide range, mandatory in the sensitivity analysis.
            # Forbidden for a parameter that has a source.
            if self.source_abnt and self.source_abnt.strip():
                raise ValueError("AUTHOR_ASSUMPTION is forbidden for a parameter that has a source")
            if any(v is None for v in vals):
                raise ValueError("AUTHOR_ASSUMPTION requires low, central and high")
            if not (self.low <= self.central <= self.high) or self.low == self.high:  # type: ignore[operator]
                raise ValueError("AUTHOR_ASSUMPTION requires low <= central <= high and low < high")
            if not (self.notes and self.notes.strip()):
                raise ValueError("AUTHOR_ASSUMPTION requires notes stating the assumption")
        else:
            # An OPEN parameter may carry a provisional value (draft runs only): at least ``central``,
            # optionally ``low`` and ``high`` (for example a value taken from source A without a range).
            present = [v for v in vals if v is not None]
            if present and self.central is None:
                raise ValueError("a provisional OPEN value needs at least central")
            if len(present) == 3 and not (self.low <= self.central <= self.high):  # type: ignore[operator]
                raise ValueError("require low <= central <= high")
            if self.low is not None and self.central is not None and self.low > self.central:
                raise ValueError("require low <= central")
            if self.high is not None and self.central is not None and self.central > self.high:
                raise ValueError("require central <= high")
        return self


# --------------------------------------------------------------------------------------
# Settings
# --------------------------------------------------------------------------------------

LonConvention = Literal["-180..180", "0..360"]
LayerSource = Literal["raw", "raw_new", "manifest"]  # manifest: path resolved from manifests/local_reuse.csv (D-19)


class Subdirs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    raw_new: str = "raw_new"
    interim: str = "interim"
    outputs: str = "outputs"
    figures: str = "figures"
    manifests: str = "manifests"


class PathsSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    data_root: Path
    raw_root: Path
    subdirs: Subdirs = Field(default_factory=Subdirs)


class CountrySettings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    iso3: str = Field(pattern=r"^[A-Z]{3}$")
    name: str  # GADM / GEM folder and country name
    longitude_convention: LonConvention = "-180..180"


class GridSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    resolution_deg: float = Field(gt=0)
    crs: str = "EPSG:4326"


class ReportingSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    headline_statistic: Literal["median"] = "median"
    interval: List[float] = Field(default_factory=lambda: [5.0, 95.0], min_length=2, max_length=2)


class RngSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    root_seed: int = Field(ge=0)  # D-17: required, no default


class LayerSources(BaseModel):
    """Explicit choice of where each layer is read from. There is no implicit precedence."""

    model_config = ConfigDict(extra="forbid")
    wdpa: LayerSource = "raw"
    roads: LayerSource = "raw"
    gem: LayerSource = "raw"


class RoadsSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    regions_file: Path
    # Minimum share of the national geodesic area inside the union of the assigned GRIP region
    # bounding boxes. A necessary condition only (see docs/METHODOLOGY.md D-05).
    min_bbox_coverage: float = Field(gt=0, le=1)


class GemSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    # Path of the Integrated Power Tracker workbook, relative to the layer source root (raw, raw_new).
    # Not used when the layer source is "manifest".
    workbook: str = ""
    # Layer name in manifests/local_reuse.csv (source "manifest").
    manifest_layer: str = "gem_integrated_power_tracker"
    sheet: str = "Power facilities"


class MaskSettings(BaseModel):
    """Latitude and longitude limits of the scope masks (D-08, D-20). The masked area is reported."""

    model_config = ConfigDict(extra="forbid")
    rus_arctic_north_deg: float = 78.0   # D-20: all technologies
    rus_east_deg: float = 180.0          # D-20 extension: eastern Chukotka, all technologies
    rus_solar_north_deg: float = 60.0    # D-25: measured data limit of the GSA PVOUT raster in Russia
    ind_wind_north_deg: float = 33.28    # D-20 extension: end of the GWA country file


class HarmonizeSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    # Resampling of continuous layers to the 0.01 degree grid (D-26: area-weighted mean ignoring nodata).
    continuous_resampling: Literal["bilinear", "average"] = "average"
    strip_rows: int = Field(default=1000, gt=0)  # row strips bound the memory of one read


class PerturbationSettings(BaseModel):
    """Weight perturbation of Command 10 (D-12, D-40). Convergence: the mean energy in the top-25% zone changes less than
    ``convergence_tol`` between N/2 and N realizations, on ``convergence_hits`` consecutive batches."""

    model_config = ConfigDict(extra="forbid")
    batch: int = Field(gt=0)
    min_realizations: int = Field(gt=0)
    max_realizations: int = Field(gt=0)
    convergence_tol: float = Field(gt=0, lt=1)
    convergence_hits: int = Field(gt=0)
    convergence_share: float = Field(gt=0, lt=1)        # the zone share whose energy is monitored
    cstar_hist_bins: int = Field(gt=10)                 # resolution of the area-weighted C* quantile (1 / bins)
    stable_probability: float = Field(gt=0, le=1)       # "stable priority": P at or above this value
    block_pixels: int = Field(gt=0)                     # pixels per block in the per-pixel passes (memory bound)


class SuitabilitySettings(BaseModel):
    """Priority zones (D-40): shares of the available area taken from the top of the C* distribution."""

    model_config = ConfigDict(extra="forbid")
    priority_zone_shares: List[float] = Field(min_length=1)    # D-40: 0.10 / 0.25 / 0.50; the 0.25 share is the headline zone
    perturbation: PerturbationSettings

    @field_validator("priority_zone_shares")
    @classmethod
    def _shares(cls, v: List[float]) -> List[float]:
        if any(not (0.0 < x < 1.0) for x in v) or any(b <= a for a, b in pairwise(v)):
            raise ValueError("priority_zone_shares must be strictly increasing values in (0, 1)")
        return v


class McSettings(BaseModel):
    """Parametric Monte Carlo of Command 11 (D-17 streams per country x technology)."""

    model_config = ConfigDict(extra="forbid")
    n_draws: int = Field(gt=0)
    distribution: Literal["triangular", "uniform"]            # OQ-27: shape between low and high; both are reported
    alternative_distribution: Literal["triangular", "uniform"]
    protected_scenario_probabilities: Dict[str, float]         # permissive / central / restrictive, categorical (D-31); OQ-27
    percentiles: List[float] = Field(min_length=3)             # reported percentiles (P5, P50, P95)

    @model_validator(mode="after")
    def _check(self) -> "McSettings":
        if set(self.protected_scenario_probabilities) != {"permissive", "central", "restrictive"}:
            raise ValueError("protected_scenario_probabilities needs permissive, central and restrictive")
        if abs(sum(self.protected_scenario_probabilities.values()) - 1.0) > 1e-9:
            raise ValueError("protected_scenario_probabilities must sum to 1")
        if self.distribution == self.alternative_distribution:
            raise ValueError("alternative_distribution must differ from distribution")
        return self


class PotentialSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    slope_grid_step_deg: float = Field(gt=0)                   # grid of f_slope limits (Command 11)
    cf_bin_step: float = Field(gt=0, lt=0.1)                   # resolution of the capacity-factor tables (threshold interpolation)
    cf_bin_max: float = Field(gt=0, le=1.0)
    curve_step: float = Field(gt=0)                            # step of the potential x minimum-CF curve
    strip_pixels: int = Field(gt=0)                            # pixels per strip in the table pass (memory bound)
    joint_dist_step_km: float = Field(gt=0)                    # distance-to-grid bin of the joint CF x distance tables (Command 12a-closure)
    joint_dist_max_km: float = Field(gt=0)                     # last bin collects every larger distance
    mc: McSettings


class EconomicsSettings(BaseModel):
    """Parametric Monte Carlo of the LCOE (Command 12): independent draws per country x technology (D-17), D-46."""

    model_config = ConfigDict(extra="forbid")
    n_draws: int = Field(gt=0)
    distribution: Literal["triangular", "uniform"]
    alternative_distribution: Literal["triangular", "uniform"]
    percentiles: List[float] = Field(min_length=3)
    chunk_draws: int = Field(gt=0)                             # draws per block (memory bound)
    supply_curve_points: int = Field(gt=10)                    # points of the supply curve (capacity share 0..1)
    validation_draws: int = Field(gt=0)                        # bins versus pixels comparison (ZAF)
    validation_tolerance: float = Field(gt=0)                  # relative difference of the median allowed (Command 12 criterion: 1%)
    map_decimation: int = Field(gt=0)                          # decimation of the PNG maps


class CompetitivenessConstants(BaseModel):
    """Physical constants of Command 13 (units of the fuel prices and of the heat rate)."""

    model_config = ConfigDict(extra="forbid")
    kj_per_mmbtu: float = Field(gt=0)
    kj_per_kwh: float = Field(gt=0)
    kcal_it_to_kj: float = Field(gt=0)
    coal_reference_kcal_per_kg: float = Field(gt=0)
    hours_per_year: float = Field(gt=0)
    earth_radius_km: float = Field(gt=0)


class CompetitivenessSettings(BaseModel):
    """Competitiveness and thermal screening (Command 13; D-45, D-47, D-48, D-49)."""

    model_config = ConfigDict(extra="forbid")
    capture_rates: List[float] = Field(min_length=1)           # D-45
    radii_km: List[float] = Field(min_length=1)                # AUTHOR_ASSUMPTION (D-48)
    min_unit_mw: float = Field(gt=0)                           # thermal units screened (GEM, operating)
    n_draws_units: int = Field(gt=0)                           # draws of the unit-level screening (first draws of the joint Monte Carlo)
    cell_deg: float = Field(gt=0)                              # coarse cell of the renewable energy stock of the unit-level screening
    lcoe_bin_usd_mwh: float = Field(gt=0)
    lcoe_max_usd_mwh: float = Field(gt=0)
    chunk_draws: int = Field(gt=0)
    validation_draws: int = Field(gt=0)                        # D-49: joint approximation versus full recomputation (ZAF)
    validation_tolerance: float = Field(gt=0)
    map_capture_rate: float = Field(gt=0)
    map_radius_km: float = Field(gt=0)
    ember_years: int = Field(gt=0)                             # years of the Ember fleet capacity factor (the latest ones)
    constants: CompetitivenessConstants


class RetirementSettings(BaseModel):
    """Going-forward cost, carbon price and cost of the replacement (Command 13b; D-50, D-51, D-52)."""

    model_config = ConfigDict(extra="forbid")
    reference_year: int = Field(gt=1900)                       # year from which the age of a unit is computed (base year of the USD of the economics)
    carbon_price_max_usd_t: float = Field(gt=0)                # D-51: curve of replaceable capacity versus carbon price
    carbon_price_step_usd_t: float = Field(gt=0)
    replacement_shares: List[float] = Field(min_length=1)      # D-52e: shares of the fossil generation replaced
    gdp_indicator: str                                         # World Bank WDI, GDP (current US$)
    gdp_dl_id: str                                             # manifest id of the acquisition
    observed_dir: str                                          # author-supplied files with observed variable costs (relative to the data root)
    observed_match_min_ratio: float = Field(gt=0, le=1)        # minimum name similarity of a match between an observed plant and a GEM unit
    observed_match_max_km: float = Field(gt=0)                 # maximum distance of a match when both have coordinates
    observed_capacity_tolerance: float = Field(gt=0)           # relative difference between the capacity of an observed plant and the GEM plant allowed in a match
    fx_indicator: str                                          # World Bank WDI official exchange rate (LCU per US$, period average)
    fx_dl_id: str
    fx_price_year: int                                         # year of the exchange rate and of the price level of the observed costs (latest annual value)
    usd_cpi_annual_mean: Dict[int, float]                      # US CPI-U annual means (FRED CPIAUCSL) to bring USD of the price year to the base year
    base_year: int
    ccee_zip: str                                              # author-supplied NEWAVE deck (CLAST.DAT: unit variable cost, R$/MWh)
    ccee_deck_year: int                                        # study year of the deck (first column of CLAST.DAT)
    ccee_deck_month: int = Field(ge=1, le=12)                  # month of the deck (modifications of CLAST.DAT covering it are applied)
    msedcl_file: str                                           # author-supplied monthly power purchase of MSEDCL (transcribed to CSV)


class InvestmentSettings(BaseModel):
    """Transition-investment scenarios (Command 13c; D-54)."""

    model_config = ConfigDict(extra="forbid")
    horizon_years: int = Field(gt=0)                           # years of continuous spending (declared assumption, D-54c)
    budget_step_pct_gdp: float = Field(gt=0)                   # D-54d: continuous grid of the annual budget, share of the GDP
    budget_max_pct_gdp: float = Field(gt=0)
    bin_usd_per_mwh_yr: float = Field(gt=0)                    # bins of the investment per annual MWh (CAPEX + connection + firming converted to investment)
    bin_max_usd_per_mwh_yr: float = Field(gt=0)
    min_energy_twh: float = Field(gt=0)                        # stock below this energy in a bin is ignored (numerical)
    operating_lag_years: float = Field(ge=0)                   # purchases of a year operate from the next year: cumulative avoided CO2 = annual x (horizon - 1) / 2
    facts_top_regions: int = Field(gt=0)                       # regions listed in the facts for the text
    admin1_dir: str                                            # GADM level-1 boundaries under the raw root (<country name>/gadm41_<ISO>_1.shp)


class SensitivitySettings(BaseModel):
    """Global sensitivity (Command 14; D-56): Saltelli/Sobol over the tables by bin, convergence by doubling N."""

    model_config = ConfigDict(extra="forbid")
    reference_budget_pct_gdp: float = Field(gt=0)              # D-55: annual investment of the reference scenario, share of the GDP
    n_start: int = Field(gt=1)                                 # first base sample size N (power of two); the design has N x (k + 2) evaluations (no second order)
    n_max: int = Field(gt=1)                                   # largest N tried when the convergence criterion is not met
    n_max_displacement: int = Field(gt=1)                      # idem for the outputs that run the purchase pass (expensive)
    n_start_displacement: int = Field(gt=1)
    convergence_tolerance: float = Field(gt=0)                 # largest change of ST between N/2 and N
    sum_s1_tolerance: float = Field(ge=0)                      # sum of S1 must not exceed 1 + this tolerance
    bootstrap_resamples: int = Field(gt=1)
    confidence_level: float = Field(gt=0, lt=1)
    chunk_draws: int = Field(gt=0)
    decomposition_cells: int = Field(gt=1)                     # cells drawn from the area weights in the variance decomposition of the spatial LCOE
    decomposition_draws: int = Field(gt=1)                     # economic draws of the decomposition
    decomposition_bins: int = Field(gt=1)                      # bins of the conditional means by CF and by distance
    independence_streams: int = Field(gt=1)                    # streams in the numerical independence test of the D-17 streams
    independence_draws: int = Field(gt=1)
    independence_max_abs_rank_corr: float = Field(gt=0, le=1)

    @model_validator(mode="after")
    def _validate_sobol_sizes(self) -> "SensitivitySettings":
        for name in ("n_start", "n_max", "n_start_displacement", "n_max_displacement"):
            value = getattr(self, name)
            if value & (value - 1):
                raise ValueError(f"{name} must be a power of two")
        if self.n_max < self.n_start:
            raise ValueError("n_max must be >= n_start")
        if self.n_max_displacement < self.n_start_displacement:
            raise ValueError("n_max_displacement must be >= n_start_displacement")
        return self


class FiguresSettings(BaseModel):
    """Figure style of the manuscript (Command 13c; D-53): one style for all figures."""

    model_config = ConfigDict(extra="forbid")
    width_mm: Dict[str, float]                                 # Elsevier widths: single, one_and_half, double column
    dpi: int = Field(gt=0)
    min_font_pt: float = Field(gt=0)
    display_pixels: int = Field(gt=0)                          # longest side of a displayed raster (block-averaged)
    sequential_cmap: str                                       # perceptually uniform and colour-vision friendly
    diverging_cmap: str
    colors: Dict[str, str]                                     # categorical colours (Okabe-Ito)
    carbon_price_cmap_max_usd_t: float = Field(gt=0)           # shared colour scale of the carbon price in the thermal-unit maps
    scale_bar_km: Dict[str, float]                             # scale bar length by country (round number in the panel)
    out_dir: str                                               # under the figures directory


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    paths: PathsSettings
    countries: List[CountrySettings] = Field(min_length=1)
    technologies: List[str] = Field(min_length=1)
    grid: GridSettings
    reporting: ReportingSettings = Field(default_factory=ReportingSettings)
    rng: RngSettings
    layer_sources: LayerSources = Field(default_factory=LayerSources)
    roads: RoadsSettings
    suitability: SuitabilitySettings
    potential: PotentialSettings
    economics: EconomicsSettings
    competitiveness: CompetitivenessSettings
    retirement: RetirementSettings
    investment: InvestmentSettings
    sensitivity: SensitivitySettings
    figures: FiguresSettings
    gem: GemSettings
    masks: MaskSettings = Field(default_factory=MaskSettings)
    harmonize: HarmonizeSettings = Field(default_factory=HarmonizeSettings)

    @field_validator("technologies")
    @classmethod
    def _techs(cls, v: List[str]) -> List[str]:
        allowed = {"solar_pv", "wind_onshore"}
        bad = [t for t in v if t not in allowed]
        if bad:
            raise ValueError(f"unsupported technologies {bad}; allowed: {sorted(allowed)} (D-01)")
        return v

    @model_validator(mode="after")
    def _unique_countries(self) -> "Settings":
        codes = [c.iso3 for c in self.countries]
        if len(codes) != len(set(codes)):
            raise ValueError("duplicate country iso3 in settings")
        return self

    # ---- convenience -------------------------------------------------------------
    def country(self, iso3: str) -> CountrySettings:
        for c in self.countries:
            if c.iso3 == iso3:
                return c
        raise KeyError(f"country {iso3} is not in settings (have {[c.iso3 for c in self.countries]})")

    def data_dir(self, name: str) -> Path:
        sub = getattr(self.paths.subdirs, name)
        return self.paths.data_root / sub


ParameterMap = Dict[str, Parameter]
