# Port map: source A (`geoworld_framework` @ `fc7b43d`) to GFB

Read-only analysis (Command 4). No source file was copied. Every statement refers to the tree of
commit `fc7b43d`, read with `git show`. Line numbers are `file:line` in that commit.

Classes: **KEEP** (copy with minimal edits), **ADAPT** (copy and change), **REWRITE** (only the idea
is reused), **DROP** (not carried over).
Basis: D-01 (no biomass), D-06 (GEM replaces GPPD), D-07 (CF from rasters), D-10 (criteria),
D-12 (sensitivity), plus the rules in `CLAUDE.md`.

Scope of the comparison with the article: the article text (`.docx`) was **not** re-read in this
command. Divergences below are against (a) the statements of the plan (`GFB_COMANDOS_v2.md`
section 1, rows R2.x/R4.x and Command 4 item 3) and (b) the intended behavior described in A's
own docstrings. Divergences against the exact manuscript wording are to be confirmed by the author
and are marked "confirm vs article".

Nothing in A was executed. A's tests were not run.

---

## 1. Summary

| Class | Files | Lines (A) |
|---|---|---|
| KEEP | 7 | 416 |
| ADAPT | 25 | 11,246 |
| REWRITE | 14 | 10,851 |
| DROP | 12 | 7,778 |
| Total | 58 | 30,291 |

(Totals computed by script from the table in section 2. `ADAPT (partial)` counts as ADAPT; `ghg_abatement_calculator` counts as DROP. Includes tests and scripts.)

---

## 2. Classification by file

Destination uses the proposed package tree of section 6.

### 2.1 Entry point and scripts

| File (lines) | Class | Destination | Notes |
|---|---|---|---|
| `main.py` (1001) | REWRITE | `src/gfb/cli.py` | Stage wiring only. Imports biomass, OWA, GHG, transport and dashboard stages. New CLI runs the 9 stages for BRA/RUS/IND/CHN/ZAF with config-driven stage list |
| `scripts/session_lock.py` (122) | DROP | none | Lock for concurrent dev sessions on A |
| `scripts/validate_run_checksum.py` (263) | ADAPT | `src/gfb/qc/run_checksum.py` | Hash and diff of run outputs; reused for Command 17 (ZAF reproduction). Remove A-specific manifest keys |
| `scratchpad/oat_sa2_concentration_sensitivity.py` (166) | DROP | none | OAT study of the Dirichlet concentration (SA-2 replaced, D-12) |

### 2.2 `src/core`

| File (lines) | Class | Destination | Notes |
|---|---|---|---|
| `src/core/__init__.py` (0) | KEEP | `gfb/core/__init__.py` | Empty |
| `src/core/config_loader.py` (640) | REWRITE | `gfb/core/config.py` | New parameter schema `{low, central, high, unit, source_abnt, notes}`; single value rejected. Drops hierarchical fallback (`parameters.json` `fallback_logic`: country, region, income, grid mix, global) because D-05 and CLAUDE.md forbid silent fallback. Keeps the idea of country lookup and path resolution |
| `src/core/constants.py` (387) | REWRITE | `gfb/core/constants.py` (physical and format constants only) plus config | Keep: `AHP_RANDOM_INDEX`, `AHP_SCALE_TABLE`, `ESA_CLASS_NAMES`, `NODATA_*`. Move to config with range and source: `IUCN_SCORES`, LC scores, `TRI_THRESHOLD`, `PROXIMITY_*`. Drop: `TECH_META` biomass entry, `WIND_SIGMOID`, `SOLAR_LOSSES`, `WIND_AHP_MATRIX` (unused or replaced), `DEFAULT_TECH_PARAMS` (Tier 2 global default hides missing data), `TECH_CF_CEILINGS`, `CF_ABS_CEILING`, `LCOE_BENCHMARK_USD_MWH` (to `config/benchmarks.yaml`, Command 13) |
| `src/core/pipeline_orchestrator.py` (319) | ADAPT | `gfb/core/orchestrator.py` | Phase run, skip and cache by hash. Remove phase names of dropped stages |
| `src/core/schemas.py` (875) | REWRITE | `gfb/core/schemas.py` | `CountryParams` contains biomass, OWA, abatement, net-zero blocks and a 40-key flat map. New pydantic models per D-10 and the range schema |
| `src/core/validators.py` (257) | ADAPT | `gfb/core/validators.py` | Raster existence, CRS, shape, value checks. Keep; make errors non-silent |

### 2.3 `src/io`

| File (lines) | Class | Destination | Notes |
|---|---|---|---|
| `src/io/__init__.py` (0) | KEEP | `gfb/io/__init__.py` | Empty |
| `src/io/artifact_manager.py` (251) | ADAPT | `gfb/io/artifacts.py` | Phase state, manifest, result persistence. Replace pickle persistence if used; keep hash of artifacts |
| `src/io/data_fetcher.py` (1474) | REWRITE | `gfb/acquisition/*.py` | Reference only (rule 7). New fetchers write to `raw_new\` plus manifest (`url`, `sha256`, `bytes`, `accessed_utc`, `license`). Uses credentials from environment |
| `src/io/data_manager.py` (552) | REWRITE | `gfb/io/layers.py` | Keeps path-resolution idea. Fixes: WDPA union (D-04), roads without fallback (D-05), GEM inventory (D-06). See divergences G-01, G-02 |
| `src/io/data_orchestrator.py` (518) | REWRITE | `gfb/acquisition/orchestrator.py` | Per-country filtering of downloaded files. Idea reused with manifest |

### 2.4 `src/processors`

| File (lines) | Class | Destination | Notes |
|---|---|---|---|
| `src/processors/__init__.py` (0) | KEEP | `gfb/stages/__init__.py` | Empty |
| `src/processors/data_auditor.py` (1389) | ADAPT (partial) | `gfb/qc/auditor.py` | Keep `inspect_raster`, `_stats_chunked`, `_mask_raster_by_polygon`, `diagnose_consistency`. Drop `inspect_power_plants` (GPPD), `detect_island_nation`/`get_mainland_gdf` only if mainland rule is dropped (decision for C7). Remove `_row_area_km2` (duplicate of `geo_stats`) |
| `src/processors/grid_aligner.py` (1212) | ADAPT | `gfb/harmonize/grid.py` | Keep `GridContext`, `build_reference_grid`, `_reproject_to_grid`, `_mosaic_land_cover`, `_align_linear_features`, `_align_lakes`, `_align_rivers`. Drop `_combine_wind_layers`, `_compute_ahp_weights` (second AHP implementation), `_align_plants`. Replace in-file area formulas (G-04). Add RUS 0-360 (D-08) |
| `src/processors/raster_processor.py` (94) | ADAPT | `gfb/harmonize/terrain.py` | `calculate_slope` with `KM_PER_DEG_LAT = 111.32` (spherical constant). Replace with the geodesic constants of `core/geodesy` |
| `src/processors/criteria_builder.py` (1086) | ADAPT | `gfb/criteria/*.py` | Keep terrain score (0.6 slope + 0.4 TRI), linear proximity score, LC scoring, lakes exclusion, IUCN score (graded). Replace resource criteria by CF (D-07). Remove: biomass, population, seismic, plants (D-10). Replace `normalize_percentile` by area-weighted quantiles (G-03) |
| `src/processors/suitability_builder.py` (1009) | ADAPT | `gfb/mcda/suitability.py` | Keep hard-exclusion flow and TOPSIS call. Remove OWA outputs and per-scenario OWA tifs. Replace ordinal AHP by explicit matrices (R4.2, Command 9). Remove `proximity_plants` and biomass |
| `src/processors/potential_calculator.py` (1019) | ADAPT | `gfb/potential/potential.py` | Keep area x land factor x density formula with `build_pixel_area_array`. Replace scenario thresholds by technical vs probabilistic levels (D-13, Command 11). Use local CF instead of the country scalar (G-05) |
| `src/processors/lcoe_calculator.py` (1494) | REWRITE | `gfb/lcoe/lcoe.py` | Keep CRF and LCOE formula shape. Replace CF modulation and bounds, add connection cost and WACC convention (Command 12), area-weighted statistics (G-03) |
| `src/processors/sensitivity_analyzer.py` (1094) | REWRITE | `gfb/sensitivity/runner.py` | Keeps orchestration idea. SA-1, SA-3, SA-5, SA-6 dropped; SA-2 and SA-4 replaced (D-12) |
| `src/processors/results_writer.py` (1071) | REWRITE | `gfb/outputs/writer.py` | New output is `manuscript_numbers.json` (D-14); drops dashboard and `data_recovery` dependencies |
| `src/processors/ghg_abatement_calculator.py` (1456) | DROP (thermal fleet read: REWRITE) | `gfb/thermal/fleet.py` (Command 13) | GHG and MACC out. Only the idea of reading the thermal fleet remains, now from GEM |
| `src/processors/transport_decarbonization_calculator.py` (1758) | DROP | none | Out of scope (D-10) |

### 2.5 `src/utils` and `src/visualization`

| File (lines) | Class | Destination | Notes |
|---|---|---|---|
| `src/utils/__init__.py` (6) | KEEP | `gfb/utils/__init__.py` | |
| `src/utils/ahp.py` (166) | ADAPT | `gfb/mcda/ahp.py` | Keep weights and CR computation. Input becomes an explicit pairwise matrix. CR above 0.10 raises an error (G-06). Keep `build_saaty_matrix` only as a test helper |
| `src/utils/topsis.py` (139) | ADAPT | `gfb/mcda/topsis.py` | Math kept (G-07). Remove local `TOPSIS_EXCLUSION_SCORE` duplicate. Add optional area weights decision (OPEN) |
| `src/utils/exclusion.py` (157) | ADAPT | `gfb/mcda/exclusion.py` | Keep `TechnologyConfig` and `apply_hard_exclusions`; generalize protected-area rule (G-08) |
| `src/utils/normalization.py` (114) | ADAPT | `gfb/mcda/normalization.py` | Replace `np.percentile` by area-weighted quantile (G-03) |
| `src/utils/geo_stats.py` (170) | ADAPT | `gfb/core/geodesy.py` | `build_pixel_area_array` and `pixel_area_km2` kept as the canonical A(phi). Validate against `pyproj.Geod` (Command 5). `zonal_stats_raster` rewritten with area weights |
| `src/utils/economics.py` (358) | ADAPT | `gfb/lcoe/economics.py` | Keep `capital_recovery_factor`, `compute_lcoe`. Drop `modulate_capacity_factor`, `compute_cf_bounds`. Rewrite `compute_supply_curve` |
| `src/utils/raster_io.py` (183) | ADAPT | `gfb/io/raster.py` | `find_suitability_tif`, `load_all_criteria` etc. |
| `src/utils/utils.py` (359) | ADAPT | `gfb/utils/geo.py` | Keep `safe_raster_open`, `safe_raster_write`, `reproject_to_target`, CRS helpers. Drop deprecated `compute_pixel_area_geodesic` wrapper |
| `src/utils/logging_utils.py` (326) | KEEP | `gfb/utils/logging.py` | Structured log, GDAL warning filter |
| `src/utils/timing.py` (66) | KEEP | `gfb/utils/timing.py` | |
| `src/utils/reporting.py` (412) | ADAPT | `gfb/outputs/reporting.py` | Phase text reports. Remove dependencies on dropped stages |
| `src/utils/map_styling.py` (1510) | ADAPT | `gfb/figures/style.py` | Single project style for maps (Command 8 item 4). Trim to what figures use |
| `src/utils/sensitivity_math.py` (765) | REWRITE | `gfb/sensitivity/*.py` | Keep `_load_criteria_arrays` idea. SA-2, SA-4 replaced (G-09, G-10); SA-1, SA-3, SA-5 (GHG Sobol), SA-6 dropped. Sobol (SALib) rebuilt on country aggregates |
| `src/utils/sensitivity_plots.py` (545) | REWRITE | `gfb/figures/sensitivity.py` | Plots for the new indices |
| `src/utils/owa.py` (131) | DROP | none | OWA out (D-10) |
| `src/utils/params_helpers.py` (67) | DROP | none | Flat-dict helpers for the old `CountryParams` |
| `src/utils/data_recovery.py` (551) | DROP | none | Recovers results from disk; replaced by the JSON manifest |
| `src/utils/abatement_plots.py` (1932) | DROP | none | GHG/MACC out |
| `src/utils/transport_plots.py` (531) | DROP | none | Transport out |
| `src/visualization/dashboard_panels.py` (781) | DROP | none | Dashboard out |

### 2.6 Tests (A)

| File (lines) | Class | Destination | Notes |
|---|---|---|---|
| `tests/unit/conftest.py` (18) | KEEP | `tests/conftest.py` | |
| `tests/unit/test_ahp.py` (141) | ADAPT | `tests/test_ahp.py` | Add CR enforcement test |
| `tests/unit/test_topsis.py` (123) | ADAPT | `tests/test_topsis.py` | Add PIS/NIS national test |
| `tests/unit/test_economics.py` (233) | ADAPT | `tests/test_economics.py` | Drop CF modulation tests |
| `tests/unit/test_map_styling.py` (100) | ADAPT | `tests/test_style.py` | |
| `tests/unit/test_data_auditor.py` (182) | ADAPT | `tests/test_auditor.py` | |
| `tests/unit/test_results_writer.py` (310) | REWRITE | `tests/test_outputs.py` | New JSON writer |
| `tests/unit/test_sensitivity_plots.py` (125) | REWRITE | `tests/test_sens_figs.py` | |
| `tests/unit/test_owa.py` (170) | DROP | none | |
| `tests/unit/test_transport_plots.py` (113) | DROP | none | |

---

## 3. Functions of the KEEP and ADAPT files, dependencies and known bugs

Complete function lists with line numbers are in the audit file
`C:\dev\_audits\gfb_f0\c4_funcs.csv` (593 functions and classes). Internal import graph:
`C:\dev\_audits\gfb_f0\c4_imports.csv`. Key chain (A): `suitability_builder` imports `ahp`,
`exclusion`, `owa`, `topsis`, `raster_io`, `constants`, `schemas`; `lcoe_calculator` and
`potential_calculator` import `geo_stats`, `economics`, `constants`; `grid_aligner` imports
`constants`, `utils`. `constants` imports `schemas` (so schemas cannot import constants).

Known bugs and defects carried by the files to be adapted:

| ID | Where | Defect | Treatment |
|---|---|---|---|
| B-01 | `data_manager.py:369-375` | WDPA: `for sub in (shp_0, shp_1, shp_2)` returns the first non-empty part; parts are disjoint. Also `:376-382` fallback returns `candidates[0]` of an `rglob`, silently | Union of all parts (D-04) |
| B-02 | `data_manager.py:425-453` | Roads: any exception in the lookup is logged at `debug` and falls through to OSM (`:445-446`, `:448-450`); only `shp_files[0]` of a region folder is used (`:444`); returns `None` without error (`:452-453`) | GRIP4 with corrected lookup; raise on missing coverage (D-05) |
| B-03 | `economics.py:192`, `:228`, `:235`; `lcoe_calculator.py:1047-1057`; `constants.py:383-386` | CF scaling: country scalar CF times ratio of local resource to its mean over apt pixels, clamped to `[cf_floor, cf_ceiling]` or `[0.40, 1.80] x base`; wind ceiling 0.55, solar 0.35 applied to the country scalar | Removed (D-07) |
| B-04 | `suitability_builder.py:181-192`, `:190` | `protected_areas` hard-exclusion threshold is 0.99. Any pixel with an IUCN score below 0.99 is excluded (all scores in `constants.py:179-193` are at most 0.55). So every protected category is a hard exclusion | Hard only for Ia, Ib, II (D-04) |
| B-05 | `grid_aligner.py:268-287` | Second AHP implementation (column-normalized mean) with RI fallback 1.12 (`:285`) versus `ahp.py` geometric mean with RI fallback 1.59 (`ahp.py:124`) | Single AHP implementation |
| B-06 | `constants.py:159-160` vs `:227-228`; `:166` vs `:231`; `:163` vs `:234` and `topsis.py:28` | Duplicate definitions of `WEIGHT_SUM_TOLERANCE`, `OWA_WEIGHT_SUM_TOLERANCE`, `HIGH_SUITABILITY_THRESHOLD`, `TOPSIS_EXCLUSION_SCORE` | One definition |
| B-07 | `constants.py:81-85` (`WIND_SIGMOID`), `:98-102` (`SOLAR_LOSSES`) | Defined and not imported anywhere in `src/` (grep over all `.py` files) | Dropped |
| B-08 | `sensitivity_math.py:33-57` vs `topsis.py:31-140` | Two TOPSIS implementations (same math, different code) | One implementation |
| B-09 | `sensitivity_math.py:85` | `_load_criteria_arrays` valid mask `mat >= 0`; same pixels as the main valid mask only if no negative scores | Share the mask with stage 4 |

---

## 4. Hardcoded constants

Mechanical extraction (AST) of numeric literals outside logging and plotting lines in the
KEEP/ADAPT code files is in appendix A (431 entries, `file:line`, value, context). The ones that
affect results:

| Constant | Value | Where | Affects |
|---|---|---|---|
| Normalization percentiles | 5 / 95 (config key default); 2 / 98 for one criterion | `criteria_builder.py:137-138`, `:161`, `:258`, `:349`; `:589` | All criteria scores |
| Saaty scales | subtle, moderate, strong tables | `constants.py:116-120` | Weights (ordinal AHP) |
| AHP CR threshold | 0.10 (only flagged) | `constants.py:114` | Weights validity |
| RI table | n up to 15; fallback 1.59 / 1.12 | `constants.py:108-112`, `ahp.py:124`, `grid_aligner.py:285` | CR |
| Terrain mix | 0.6 slope + 0.4 TRI | `criteria_builder.py:216` | Terrain score |
| TRI threshold | 50 | `constants.py:202` | Terrain score |
| Slope threshold default | 7.0 (score) and 10.0 (exclusion base) + offsets 5 / 10 / 20 | `criteria_builder.py:176`, `suitability_builder.py:162`, `:98-102` | Hard exclusion |
| LC excluded classes | {50, 70, 80, 90, 95}, plus 10 if forest policy | `suitability_builder.py:148-150`, `constants.py:140` | Hard exclusion |
| Hard thresholds | lakes 0.5; protected 0.99; plants 0.01 | `suitability_builder.py:189-191` | Hard exclusion (B-04) |
| IUCN scores | Ia 0, Ib 0, II 0.10, III 0.25, IV 0.30, V 0.45, VI 0.55, others 0.25-0.45; free = 1.0 | `constants.py:179-196` | Protected criterion |
| Proximity decay | 10 km, smoothing 2 px | `constants.py:172-173` | Plants criterion (dropped) |
| Road / grid max distance | 5.0 km default key | `criteria_builder.py:268` | Road criterion |
| Scenario offsets | -0.10 / 0 / +0.10; fallback threshold 0.60; default thresholds 0.50-0.70 / 0.40-0.60 | `constants.py:241`, `:250-267`, `:376-377` | Scenarios (replaced by D-13) |
| CF bounds | x0.40 to x1.80; absolute ceiling 0.92 / 0.95; tech ceilings 0.35 / 0.55 | `economics.py:192`, `:191`; `constants.py:68`, `:71-75` | CF, LCOE (replaced by D-07) |
| Default tech parameters | solar f 0.05, density 40; wind f 0.03, density 6.5 (country values e.g. BRA wind 0.03 x 6.0) | `constants.py:247-293`; `parameters.json` | Potential (OQ-06) |
| Pixel area series | Helmert coefficients | `geo_stats.py:36-50` | A(phi) |
| LCOE benchmarks | solar 33 / 48 / 71; wind 38 / 55 / 87 USD/MWh | `constants.py:216-220` | Benchmarks (replaced, Command 13) |
| SA-2 | concentration 20.0, n 1000, subsample 300,000 px, seed 42 | `sensitivity_math.py:275-278` | Weight uncertainty |
| SA-4 | triangular +-15% CAPEX, +-15% OPEX, +-10% CF; CF clip [0.01, 0.99]; seed 42; n 10,000 | `sensitivity_math.py:515-518`, `:546` | LCOE uncertainty |
| Economics per country | CAPEX, OPEX, life, discount rate in `parameters.json` (e.g. BRA solar 700 USD/kW, 10%) | `parameters.json` | LCOE |

---

## 5. Divergences code x plan/article (recorded, not corrected)

| ID | Item | What the code does | Divergence |
|---|---|---|---|
| G-01 | WDPA | One of three parts read (B-01) | Exclusions underestimated; not in the plan's article statements; confirm vs article |
| G-02 | Roads | OSM fallback is silent (B-02) | The article cites GRIP; confirm vs article |
| G-03 | Area weighting (R4.1, Command 4 item 3) | **Applied**: `potential_calculator.py:426` (`build_pixel_area_array`) and `lcoe_calculator.py:840`; area sums in `results_writer.py`. **Not applied**: P5-P95 normalization (`normalization.py:46-48`, unweighted `np.percentile`) over all valid pixels of the layer, including pixels later hard-excluded; TOPSIS column norms and PIS/NIS (`topsis.py:104-113`); LCOE statistics (`lcoe_calculator.py:1076-1081`, unweighted percentiles and mean); zonal statistics (`geo_stats.py:158-161`, unweighted mean and p90); SA-2 pixel subsampling (`sensitivity_math.py:339`). At 0.01 degrees the area of a cell varies with cos(latitude), so the unweighted statistics over-represent high latitudes |
| G-04 | Pixel area formula | Same Helmert series in 5 places: `geo_stats.py:36-50`, `criteria_builder.py:300-302` (lon only), `data_auditor.py:253-260`, `grid_aligner.py:562-587` and `:951-955` (latitude series without the 0.0023 term), plus spherical 111.32 km/deg in `raster_processor.py:44-75` and R = 6371 km in `map_styling.py:1051` (cartography) | One canonical function, tested against `pyproj.Geod` (Command 5) |
| G-05 | Capacity factor | Potential uses the country scalar CF (`potential_calculator.py:467`, `:521`); LCOE modulates the same scalar by the local resource ratio inside bounds (B-03). Resource criteria are percentile-normalized resource values (`criteria_builder.py:125-164`), not CF | D-07 replaces all three with raster CF |
| G-06 | AHP (R4.2) | Weights come from an **ordinal priority list** and a Saaty intensity (`ahp.py:31-83`), not from explicit pairwise judgments; geometric mean (`ahp.py:117`); CR is only flagged (`suitability_builder.py:627`, `ahp.py:160`), never an error | Explicit matrices, CR error above 0.10 (Command 9). Confirm vs article which method is described |
| G-07 | TOPSIS | Vector normalization over valid pixels, weights applied, PIS/NIS = max/min of the weighted normalized values over the national valid set **after** hard exclusions (`topsis.py:99-113`). Valid mask requires all criteria finite (`suitability_builder.py:641-644`) | Matches the plan's "PIS/NIS nacional". Whether the normalization should be area-weighted is OPEN. Float32 arithmetic (`topsis.py:100-102`) |
| G-08 | Hard exclusions | Protected areas, lakes and plants are exclusions through score thresholds on criteria (`exclusion.py:119-129`); slope limit is `slope_threshold_deg` + offset per technology; forest class 10 excluded by country flag | D-04 hard only Ia, Ib, II |
| G-09 | SA-2 | Dirichlet(`concentration x w0`), concentration 20.0, 1000 samples, **no CR check** on perturbed weights (`sensitivity_math.py:348`); TOPSIS recomputed per sample with PIS/NIS recomputed on a 300,000-pixel subsample (`:337-352`); metrics are threshold crossing fractions | R2.7: perturb pairwise comparisons with CR <= 0.10 |
| G-10 | SA-4 | `sa4_lcoe_uncertainty` creates `default_rng(seed=42)` on every call (`sensitivity_math.py:539`) and the caller does not pass a seed (`sensitivity_analyzer.py:771-778`). So each country x technology receives the **same underlying random stream**; draws differ in scale only, and are perfectly rank-correlated across countries and technologies. Within one call capex, opex and cf are drawn sequentially from the stream, so they are independent | R2.6. Should be confirmed empirically before writing it in the article (C14) |
| G-11 | Scenarios | Thresholds base +- 0.10 from config (`constants.py:376-381`); country thresholds in `parameters.json` are 0.75 for solar and wind in BRA | D-13 replaces by probability levels |
| G-12 | Parameters | Single values (CAPEX, OPEX, life, discount rate, CF, f_land, density) in `parameters.json`; wind f_land x density = 0.03 x 6.0 = 0.18 MW/km2 vs solar 0.05 x 45 = 2.25 MW/km2 for BRA | R2.1 and OQ-06 |
| G-13 | Fallback hierarchy | `fallback_logic` in `parameters.json` and `DEFAULT_TECH_PARAMS` (`constants.py:247`) fill missing parameters silently | CLAUDE.md: no silent fallback |
| G-14 | Wind resource | Three heights (200, 100, 50 m) combined with AHP weights (`grid_aligner.py:290-455`); fallback to uniform if CR > 0.10 and unidentified files default to 100 m | D-07 uses GWA CF rasters |

---

## 6. Proposed package tree (`src/gfb`)

```
gfb/
  cli.py                      # from main.py (REWRITE)
  core/        config.py  schemas.py  constants.py  geodesy.py  orchestrator.py  validators.py
  io/          layers.py  raster.py  artifacts.py
  acquisition/ wdpa.py gwa.py worldcover.py copernicus_dem.py ember.py ons.py gem.py manifest.py orchestrator.py
  harmonize/   grid.py  terrain.py  russia360.py
  criteria/    resource.py  terrain.py  landcover.py  protected.py  proximity.py  exclusion.py
  mcda/        ahp.py  topsis.py  normalization.py  exclusion.py  suitability.py
  potential/   potential.py
  lcoe/        economics.py  lcoe.py  supply_curve.py
  thermal/     fleet.py  replacement.py
  sensitivity/ pairwise.py  montecarlo.py  sobol.py  runner.py
  validation/  auc.py  cf_check.py
  outputs/     writer.py  reporting.py  numbers.py
  figures/     style.py  maps.py  sensitivity.py
  qc/          auditor.py  run_checksum.py
  utils/       logging.py  timing.py  geo.py
```

Stage mapping (9 stages): QC `qc/`; harmonization `harmonize/`; criteria `criteria/`; exclusion, AHP,
TOPSIS `mcda/`; potential `potential/`; LCOE `lcoe/`; thermal replacement `thermal/`;
sensitivity `sensitivity/`; outputs and maps `outputs/` and `figures/`.
Command in which each stage is built: C5 (core, io), C6 (acquisition), C7 (harmonize),
C8 (criteria), C9 (mcda), C10 (sensitivity pairwise), C11 (potential), C12 (lcoe),
C13 (thermal), C14 (sensitivity Sobol), C15 (validation), C16 (outputs, figures).

---

## 7. Points for the author

1. **B-04 changes results independently of D-04.** Under A's configuration every protected category
   is a hard exclusion, not only Ia, Ib, II. D-04 changes this; the manuscript text should state
   which rule the new results use.
2. **G-03 (area weighting).** Area weighting for normalization quantiles and TOPSIS norms is not in
   the plan beyond "toda estatística". Proposal: weight quantiles, LCOE statistics and zonal
   statistics by A(phi); keep TOPSIS vector norms unweighted unless you decide otherwise (OPEN).
3. **G-10 (SA-4 common random stream).** It should be tested numerically before being cited as a
   defect in the article; the code inspection supports it but no run was made.
4. **Article comparison.** To confirm G-01, G-02, G-06 against the manuscript wording, the
   reviewer-visible text (`.docx`) must be read in a later command.
5. **Drop list.** Files classified DROP total 12; if the author wants to keep any (for example
   `validate_run_checksum` is ADAPT, `data_recovery` is DROP), say so before Command 5.

---

## Appendix A. Hardcoded numeric literals (KEEP/ADAPT code files)

Extracted by AST; trivial values (0, 1, 2, -1, 0.5, 3, 4, 5, 10, 100, 1000) and lines that only
log, format or plot are excluded. Colors and plotting constants of `map_styling.py` are omitted.
Files marked DROP in section 2 are not listed.

### `src/core/constants.py` (137)

| Line | Value | Context |
|---|---|---|
| 36 | `0.145` | `"rgb":    (0.976, 0.627, 0.145),` |
| 36 | `0.627` | `"rgb":    (0.976, 0.627, 0.145),` |
| 36 | `0.976` | `"rgb":    (0.976, 0.627, 0.145),` |
| 45 | `0.086` | `"rgb":    (0.086, 0.392, 0.753),` |
| 45 | `0.392` | `"rgb":    (0.086, 0.392, 0.753),` |
| 45 | `0.753` | `"rgb":    (0.086, 0.392, 0.753),` |
| 54 | `0.18` | `"rgb":    (0.180, 0.490, 0.196),` |
| 54 | `0.196` | `"rgb":    (0.180, 0.490, 0.196),` |
| 54 | `0.49` | `"rgb":    (0.180, 0.490, 0.196),` |
| 68 | `0.92` | `CF_ABS_CEILING: float = 0.92` |
| 72 | `0.35` | `"solar":   0.35,   # Desert tracking PV with DC/AC oversizing` |
| 73 | `0.55` | `"wind":    0.55,   # Best onshore sites` |
| 74 | `0.92` | `"biomass": 0.92,   # Near-baseload dispatchable; maintenance-limited` |
| 82 | `280.0` | `"midpoint":  280.0,` |
| 83 | `0.01` | `"steepness":   0.010,` |
| 84 | `0.45` | `"max_cf":      0.45,` |
| 99 | `0.005` | `"tropical":    {"coeff": 0.005,  "ref_temp": 35.0},` |
| 99 | `35.0` | `"tropical":    {"coeff": 0.005,  "ref_temp": 35.0},` |
| 100 | `0.0035` | `"temperate":   {"coeff": 0.0035, "ref_temp": 25.0},` |
| 100 | `25.0` | `"temperate":   {"coeff": 0.0035, "ref_temp": 25.0},` |
| 101 | `0.003` | `"continental": {"coeff": 0.003,  "ref_temp": 20.0},` |
| 101 | `20.0` | `"continental": {"coeff": 0.003,  "ref_temp": 20.0},` |
| 109 | `0.58` | `1:  0.00, 2:  0.00, 3:  0.58, 4:  0.90, 5:  1.12,` |
| 109 | `0.9` | `1:  0.00, 2:  0.00, 3:  0.58, 4:  0.90, 5:  1.12,` |
| 109 | `1.12` | `1:  0.00, 2:  0.00, 3:  0.58, 4:  0.90, 5:  1.12,` |
| 110 | `1.24` | `6:  1.24, 7:  1.32, 8:  1.41, 9:  1.45, 10: 1.49,` |
| 110 | `1.32` | `6:  1.24, 7:  1.32, 8:  1.41, 9:  1.45, 10: 1.49,` |
| 110 | `1.41` | `6:  1.24, 7:  1.32, 8:  1.41, 9:  1.45, 10: 1.49,` |
| 110 | `1.45` | `6:  1.24, 7:  1.32, 8:  1.41, 9:  1.45, 10: 1.49,` |
| 110 | `1.49` | `6:  1.24, 7:  1.32, 8:  1.41, 9:  1.45, 10: 1.49,` |
| 110 | `6` | `6:  1.24, 7:  1.32, 8:  1.41, 9:  1.45, 10: 1.49,` |
| 110 | `7` | `6:  1.24, 7:  1.32, 8:  1.41, 9:  1.45, 10: 1.49,` |
| 110 | `8` | `6:  1.24, 7:  1.32, 8:  1.41, 9:  1.45, 10: 1.49,` |
| 110 | `9` | `6:  1.24, 7:  1.32, 8:  1.41, 9:  1.45, 10: 1.49,` |
| 111 | `1.51` | `11: 1.51, 12: 1.53, 13: 1.56, 14: 1.57, 15: 1.59,` |
| 111 | `1.53` | `11: 1.51, 12: 1.53, 13: 1.56, 14: 1.57, 15: 1.59,` |
| 111 | `1.56` | `11: 1.51, 12: 1.53, 13: 1.56, 14: 1.57, 15: 1.59,` |
| 111 | `1.57` | `11: 1.51, 12: 1.53, 13: 1.56, 14: 1.57, 15: 1.59,` |
| 111 | `1.59` | `11: 1.51, 12: 1.53, 13: 1.56, 14: 1.57, 15: 1.59,` |
| 111 | `11` | `11: 1.51, 12: 1.53, 13: 1.56, 14: 1.57, 15: 1.59,` |
| 111 | `12` | `11: 1.51, 12: 1.53, 13: 1.56, 14: 1.57, 15: 1.59,` |
| 111 | `13` | `11: 1.51, 12: 1.53, 13: 1.56, 14: 1.57, 15: 1.59,` |
| 111 | `14` | `11: 1.51, 12: 1.53, 13: 1.56, 14: 1.57, 15: 1.59,` |
| 111 | `15` | `11: 1.51, 12: 1.53, 13: 1.56, 14: 1.57, 15: 1.59,` |
| 114 | `0.1` | `AHP_CR_THRESHOLD: float = 0.10` |
| 117 | `6` | `"subtle":   {0: 1, 1: 2, 2: 3, 3: 4, 4: 4, 5: 5, 6: 5, 7: 6, 8: 6},` |
| 117 | `7` | `"subtle":   {0: 1, 1: 2, 2: 3, 3: 4, 4: 4, 5: 5, 6: 5, 7: 6, 8: 6},` |
| 117 | `8` | `"subtle":   {0: 1, 1: 2, 2: 3, 3: 4, 4: 4, 5: 5, 6: 5, 7: 6, 8: 6},` |
| 118 | `6` | `"moderate": {0: 1, 1: 3, 2: 4, 3: 5, 4: 6, 5: 7, 6: 7, 7: 8, 8: 9},` |
| 118 | `7` | `"moderate": {0: 1, 1: 3, 2: 4, 3: 5, 4: 6, 5: 7, 6: 7, 7: 8, 8: 9},` |
| 118 | `8` | `"moderate": {0: 1, 1: 3, 2: 4, 3: 5, 4: 6, 5: 7, 6: 7, 7: 8, 8: 9},` |
| 118 | `9` | `"moderate": {0: 1, 1: 3, 2: 4, 3: 5, 4: 6, 5: 7, 6: 7, 7: 8, 8: 9},` |
| 119 | `6` | `"strong":   {0: 1, 1: 4, 2: 6, 3: 7, 4: 8, 5: 9, 6: 9, 7: 9, 8: 9},` |
| 119 | `7` | `"strong":   {0: 1, 1: 4, 2: 6, 3: 7, 4: 8, 5: 9, 6: 9, 7: 9, 8: 9},` |
| 119 | `8` | `"strong":   {0: 1, 1: 4, 2: 6, 3: 7, 4: 8, 5: 9, 6: 9, 7: 9, 8: 9},` |
| 119 | `9` | `"strong":   {0: 1, 1: 4, 2: 6, 3: 7, 4: 8, 5: 9, 6: 9, 7: 9, 8: 9},` |
| 128 | `20` | `20:  "Shrubland",` |
| 129 | `30` | `30:  "Grassland",` |
| 130 | `40` | `40:  "Cropland",` |
| 131 | `50` | `50:  "Built-up",` |
| 132 | `60` | `60:  "Bare / Sparse vegetation",` |
| 133 | `70` | `70:  "Snow and ice",` |
| 134 | `80` | `80:  "Permanent water bodies",` |
| 135 | `90` | `90:  "Herbaceous wetland",` |
| 136 | `95` | `95:  "Mangroves",` |
| 140 | `50` | `ESA_EXCLUDED_CLASSES: set[int] = {50, 70, 80, 90, 95}` |
| 140 | `70` | `ESA_EXCLUDED_CLASSES: set[int] = {50, 70, 80, 90, 95}` |
| 140 | `80` | `ESA_EXCLUDED_CLASSES: set[int] = {50, 70, 80, 90, 95}` |
| 140 | `90` | `ESA_EXCLUDED_CLASSES: set[int] = {50, 70, 80, 90, 95}` |
| 140 | `95` | `ESA_EXCLUDED_CLASSES: set[int] = {50, 70, 80, 90, 95}` |
| 141 | `8.333e-05` | `ESA_NATIVE_RESOLUTION_DEG: float = 8.333e-05` |
| 147 | `111.32` | `KM_PER_DEG_LAT: float = 111.32` |
| 153 | `9999.0` | `NODATA_FLOAT: float = -9999.0` |
| 155 | `255` | `NODATA_UINT8: int   = 255` |
| 156 | `9999.0` | `MASK_FILL:    float = -9999.0` |
| 159 | `1e-06` | `WEIGHT_SUM_TOLERANCE: float = 1e-6` |
| 160 | `1e-06` | `OWA_WEIGHT_SUM_TOLERANCE: float = 1e-6` |
| 166 | `0.75` | `HIGH_SUITABILITY_THRESHOLD: float = 0.75` |
| 182 | `0.1` | `"ii":             0.10,` |
| 183 | `0.25` | `"iii":            0.25,` |
| 184 | `0.3` | `"iv":             0.30,` |
| 185 | `0.45` | `"v":              0.45,` |
| 186 | `0.55` | `"vi":             0.55,` |
| 187 | `0.25` | `"not reported":   0.25,` |
| 188 | `0.45` | `"not applicable": 0.45,` |
| 189 | `0.25` | `"not assigned":   0.25,` |
| 190 | `0.25` | `"not_reported":   0.25,` |
| 191 | `0.45` | `"not_applicable": 0.45,` |
| 192 | `0.25` | `"not_assigned":   0.25,` |
| 195 | `0.25` | `IUCN_SCORE_DEFAULT: float = 0.25` |
| 202 | `50.0` | `TRI_THRESHOLD: float = 50.0` |
| 214 | `2024` | `LCOE_REFERENCE_YEAR: int = 2024` |
| 217 | `33.0` | `"solar":   {"p25": 33.0, "median":  48.0, "p75":  71.0},` |
| 217 | `48.0` | `"solar":   {"p25": 33.0, "median":  48.0, "p75":  71.0},` |
| 217 | `71.0` | `"solar":   {"p25": 33.0, "median":  48.0, "p75":  71.0},` |
| 218 | `38.0` | `"wind":    {"p25": 38.0, "median":  55.0, "p75":  87.0},` |
| 218 | `55.0` | `"wind":    {"p25": 38.0, "median":  55.0, "p75":  87.0},` |
| 218 | `87.0` | `"wind":    {"p25": 38.0, "median":  55.0, "p75":  87.0},` |
| 219 | `142.0` | `"biomass": {"p25": 71.0, "median":  98.0, "p75": 142.0},` |
| 219 | `71.0` | `"biomass": {"p25": 71.0, "median":  98.0, "p75": 142.0},` |
| 219 | `98.0` | `"biomass": {"p25": 71.0, "median":  98.0, "p75": 142.0},` |
| 227 | `1e-06` | `WEIGHT_SUM_TOLERANCE: float = 1e-6` |
| 228 | `1e-06` | `OWA_WEIGHT_SUM_TOLERANCE: float = 1e-6` |
| 231 | `0.75` | `HIGH_SUITABILITY_THRESHOLD: float = 0.75` |
| 241 | `0.6` | `FALLBACK_SUITABILITY_THRESHOLD: float = 0.60` |
| 251 | `0.6` | `"balanced":     0.60,` |
| 252 | `0.7` | `"conservative": 0.70,` |
| 254 | `0.05` | `"land_use_factor":      0.05,` |
| 255 | `40.0` | `"power_density_mw_km2": 40.0,` |
| 256 | `0.195` | `"capacity_factor":      0.195,` |
| 257 | `8760` | `"hours_year":           8760,` |
| 265 | `0.4` | `"optimistic":   0.40,` |
| 267 | `0.6` | `"conservative": 0.60,` |
| 269 | `0.03` | `"land_use_factor":      0.030,` |
| 270 | `6.5` | `"power_density_mw_km2": 6.5,` |
| 271 | `0.274` | `"capacity_factor":      0.274,` |
| 272 | `8760` | `"hours_year":           8760,` |
| 280 | `0.4` | `"optimistic":   0.40,` |
| 282 | `0.6` | `"conservative": 0.60,` |
| 284 | `0.3` | `"land_use_factor":      0.30,` |
| 286 | `0.75` | `"capacity_factor":      0.750,` |
| 287 | `8760` | `"hours_year":           8760,` |
| 376 | `0.1` | `opt_offset  = float(scen_cfg.get("optimistic", {}).get("suitability_threshold", -0.10))` |
| 377 | `0.1` | `cons_offset = float(scen_cfg.get("conservative", {}).get("suitability_threshold", +0.10))` |
| 381 | `0.99` | `params[tech]["thresholds"]["conservative"] = min(0.99, base + cons_offset)` |

### `src/utils/ahp.py` (3)

| Line | Value | Context |
|---|---|---|
| 80 | `9` | `val  = float(scale.get(dist, 9))` |
| 117 | `1e-12` | `geo_mean = np.exp(np.log(matrix + 1e-12).mean(axis=1))` |
| 124 | `1.59` | `ri = AHP_RANDOM_INDEX.get(n, 1.59)` |

### `src/utils/topsis.py` (2)

| Line | Value | Context |
|---|---|---|
| 24 | `1e-06` | `WEIGHT_SUM_TOLERANCE: float = 1e-6` |
| 35 | `500000` | `chunk_size: int = 500_000,` |

### `src/utils/normalization.py` (1)

| Line | Value | Context |
|---|---|---|
| 26 | `95.0` | `p_high: float = 95.0,` |

### `src/utils/geo_stats.py` (8)

| Line | Value | Context |
|---|---|---|
| 37 | `111132.92` | `111_132.92` |
| 38 | `559.82` | `- 559.82 * np.cos(2 * phi_rad)` |
| 39 | `1.175` | `+ 1.175  * np.cos(4 * phi_rad)` |
| 40 | `0.0023` | `- 0.0023 * np.cos(6 * phi_rad)` |
| 40 | `6` | `- 0.0023 * np.cos(6 * phi_rad)` |
| 47 | `111412.84` | `111_412.84 * np.cos(phi_rad)` |
| 48 | `93.5` | `- 93.50    * np.cos(3 * phi_rad)` |
| 49 | `0.118` | `+ 0.118    * np.cos(5 * phi_rad)` |

### `src/utils/economics.py` (13)

| Line | Value | Context |
|---|---|---|
| 75 | `8760` | `hours_year: int = 8760,` |
| 191 | `0.95` | `cf_absolute_ceiling: float = 0.95,` |
| 192 | `0.4` | `relative_range: Tuple[float, float] = (0.40, 1.80),` |
| 192 | `1.8` | `relative_range: Tuple[float, float] = (0.40, 1.80),` |
| 226 | `0.7` | `floor = max(base_cf * 0.70, 0.0)  # Biomass narrower range` |
| 233 | `0.95` | `ceiling = min(base_cf * 0.95, cf_absolute_ceiling)` |
| 344 | `120` | `lcoe_thresholds = [40, 50, 60, 70, 80, 100, 120, 150]` |
| 344 | `150` | `lcoe_thresholds = [40, 50, 60, 70, 80, 100, 120, 150]` |
| 344 | `40` | `lcoe_thresholds = [40, 50, 60, 70, 80, 100, 120, 150]` |
| 344 | `50` | `lcoe_thresholds = [40, 50, 60, 70, 80, 100, 120, 150]` |
| 344 | `60` | `lcoe_thresholds = [40, 50, 60, 70, 80, 100, 120, 150]` |
| 344 | `70` | `lcoe_thresholds = [40, 50, 60, 70, 80, 100, 120, 150]` |
| 344 | `80` | `lcoe_thresholds = [40, 50, 60, 70, 80, 100, 120, 150]` |

### `src/utils/sensitivity_math.py` (73)

| Line | Value | Context |
|---|---|---|
| 36 | `500000` | `chunk_size: int = 500_000,` |
| 103 | `0.6` | `return 0.60` |
| 111 | `0.6` | `return 0.60` |
| 119 | `0.6` | `return 0.60` |
| 124 | `0.6` | `return float(thr) if thr is not None else 0.60` |
| 139 | `450.0` | `ef_thermal   = float(abat_result.get("ci_before", 450.0))` |
| 140 | `50.0` | `ef_renewable = 50.0` |
| 141 | `0.75` | `penetration  = 0.75` |
| 142 | `0.25` | `cf_base      = 0.25` |
| 143 | `1000000.0` | `subst_gwh    = co2_avoided * 1e6 / max(ef_thermal, 1.0)` |
| 156 | `1e-06` | `/ max(penetration, 1e-6)` |
| 164 | `1e-06` | `available_gwh_sub = subst_gwh * max(cf_renewable, 1e-6) / cf_base` |
| 168 | `1000000.0` | `(gwh_sub * ef_thermal_gco2_kwh / 1e6)` |
| 169 | `1000000.0` | `- (gwh_sub * ef_lifecycle_gco2_kwh / 1e6),` |
| 173 | `0.15` | `"ef_thermal_gco2_kwh":   {"value": ef_thermal,   "range": 0.15},` |
| 174 | `0.2` | `"cf_renewable":          {"value": cf_base,       "range": 0.20},` |
| 176 | `0.2` | `"penetration_factor":    {"value": penetration,   "range": 0.20},` |
| 194 | `0.1` | `-0.30, -0.20, -0.10, 0.10, 0.20, 0.30` |
| 194 | `0.2` | `-0.30, -0.20, -0.10, 0.10, 0.20, 0.30` |
| 194 | `0.3` | `-0.30, -0.20, -0.10, 0.10, 0.20, 0.30` |
| 196 | `500000` | `max_pixels: int = 500_000,` |
| 220 | `42` | `rng = np.random.default_rng(42)` |
| 238 | `1e-06` | `new_wi = float(np.clip(w0[i] * (1 + delta), 1e-6, 1.0))` |
| 241 | `1e-10` | `if other > 1e-10:` |
| 262 | `0.95` | `"robust":           bool(rho >= 0.95),` |
| 276 | `20.0` | `concentration: float = 20.0,` |
| 277 | `300000` | `max_pixels: int = 300_000,` |
| 278 | `42` | `seed: int = 42,` |
| 354 | `50` | `p05, p50, p95 = np.percentile(all_s, [5, 50, 95], axis=0)` |
| 354 | `95` | `p05, p50, p95 = np.percentile(all_s, [5, 50, 95], axis=0)` |
| 356 | `0.01` | `cv  = np.where(p50 > 0.01, std / p50, 0.0)` |
| 368 | `0.05` | `decisive_fraction = float(((cf_apt > 0.95) / (cf_apt < 0.05)).mean())` |
| 368 | `0.95` | `decisive_fraction = float(((cf_apt > 0.95) / (cf_apt < 0.05)).mean())` |
| 369 | `0.25` | `boundary_fraction = float(((cf_apt >= 0.25) & (cf_apt <= 0.75)).mean())` |
| 369 | `0.75` | `boundary_fraction = float(((cf_apt >= 0.25) & (cf_apt <= 0.75)).mean())` |
| 422 | `25` | `p05, p25, p50, p75, p95 = np.percentile(vals, [5, 25, 50, 75, 95])` |
| 422 | `50` | `p05, p25, p50, p75, p95 = np.percentile(vals, [5, 25, 50, 75, 95])` |
| 422 | `75` | `p05, p25, p50, p75, p95 = np.percentile(vals, [5, 25, 50, 75, 95])` |
| 422 | `95` | `p05, p25, p50, p75, p95 = np.percentile(vals, [5, 25, 50, 75, 95])` |
| 444 | `30.0` | `power_density_mw_km2: float = 30.0,` |
| 445 | `0.2` | `land_use_factor: float = 0.20,` |
| 446 | `0.22` | `capacity_factor: float = 0.22,` |
| 481 | `8.76` | `twh  = gw * capacity_factor * 8.760` |
| 502 | `1e-10` | `elast[i] = (da / dt) if abs(dt) > 1e-10 else np.nan` |
| 514 | `10000` | `n_samples: int = 10_000,` |
| 515 | `0.15` | `capex_variation: float = 0.15,` |
| 516 | `0.15` | `opex_variation: float = 0.15,` |
| 517 | `0.1` | `cf_variation: float = 0.10,` |
| 518 | `42` | `seed: int = 42,` |
| 546 | `0.01` | `cf    = np.clip(_tri(capacity_factor, cf_variation), 0.01, 0.99)` |
| 546 | `0.99` | `cf    = np.clip(_tri(capacity_factor, cf_variation), 0.01, 0.99)` |
| 548 | `1e-09` | `if abs(discount_rate) < 1e-9:` |
| 556 | `8760` | `lcoe = (capex * crf + opex) / (cf * 8760) * 1000` |
| 568 | `95` | `float(np.percentile(lcoe, 95) - np.percentile(lcoe, 5)), 2` |
| 583 | `1024` | `n_samples: int = 1024,` |
| 584 | `42` | `seed: int = 42,` |
| 617 | `0.15` | `base_params[p]["value"] * (1 - base_params[p].get("range", 0.15)),` |
| 618 | `0.15` | `base_params[p]["value"] * (1 + base_params[p].get("range", 0.15)),` |
| 661 | `0.1` | `"dominant":  np.array(Si["S1"]) > 0.10,` |
| 677 | `0.6` | `base_threshold: float = 0.60,` |
| 679 | `0.1` | `-0.30, -0.20, -0.10, 0.10, 0.20, 0.30` |
| 679 | `0.2` | `-0.30, -0.20, -0.10, 0.10, 0.20, 0.30` |
| 679 | `0.3` | `-0.30, -0.20, -0.10, 0.10, 0.20, 0.30` |
| 711 | `8.76` | `base_twh = base_gw * base_cf * 8.760` |
| 726 | `8.76` | `twh = gw * base_cf * 8.760` |
| 729 | `8.76` | `twh = gw * base_cf * 8.760` |
| 732 | `8.76` | `twh = base_gw * pval * 8.760` |

### `src/processors/criteria_builder.py` (26)

| Line | Value | Context |
|---|---|---|
| 138 | `95` | `float(_param(params, "normalization_max_percentile", 95)),` |
| 161 | `95` | `float(_param(params, "normalization_max_percentile", 95)),` |
| 176 | `7.0` | `threshold = float(_param(params, "slope_threshold_deg", 7.0))` |
| 216 | `0.4` | `combined[both]   = (0.6 * score_s[both] + 0.4 * score_tri[both]).astype(np.float32)` |
| 216 | `0.6` | `combined[both]   = (0.6 * score_s[both] + 0.4 * score_tri[both]).astype(np.float32)` |
| 258 | `95.0` | `score = normalize_percentile(raw, valid, p_low=5.0, p_high=95.0)` |
| 277 | `20.0` | `grid_path, params, "grid_max_dist_km", 20.0` |
| 296 | `255` | `continent_mask = plants_raster != 255` |
| 300 | `111412.84` | `111412.84 * math.cos(lat_rad)` |
| 301 | `93.5` | `- 93.50   * math.cos(3 * lat_rad)` |
| 302 | `0.118` | `+ 0.118   * math.cos(5 * lat_rad)` |
| 346 | `0.3` | `raw[continent_mask] = 0.3` |
| 349 | `95.0` | `score = normalize_percentile(raw, land_valid, p_low=5.0, p_high=95.0)` |
| 382 | `255` | `valid = (lc_data != nodata) & (lc_data > 0) & (lc_data != 255)` |
| 429 | `95` | `float(_param(params, "normalization_max_percentile", 95)),` |
| 525 | `300.0` | `threshold = float(_param(params, "pop_density_threshold", 300.0))` |
| 543 | `255` | `country = lake_mask != 255` |
| 589 | `98.0` | `normalized = normalize_percentile(data, valid, p_low=2.0, p_high=98.0)` |
| 735 | `25` | `"p25": np.percentile(valid_data, 25),` |
| 736 | `75` | `"p75": np.percentile(valid_data, 75),` |
| 788 | `0.9` | `) * 0.9,` |
| 789 | `14.0` | `4.0, 14.0,` |
| 811 | `60` | `self.styler.add_decorations(ax, minx, maxx, miny, maxy, fixed_scalebar_km=60)` |
| 875 | `0.001` | `st = validate_raster_values(path, finite_required=0.001)` |
| 949 | `45.0` | `vmax_val = float(np.percentile(valid_s, 98)) if len(valid_s) else 45.0` |
| 949 | `98` | `vmax_val = float(np.percentile(valid_s, 98)) if len(valid_s) else 45.0` |

### `src/processors/suitability_builder.py` (22)

| Line | Value | Context |
|---|---|---|
| 101 | `20.0` | `"biomass": 20.0,` |
| 148 | `50` | `base_lc_exclusions: Set[int] = {50, 70, 80, 90, 95}` |
| 148 | `70` | `base_lc_exclusions: Set[int] = {50, 70, 80, 90, 95}` |
| 148 | `80` | `base_lc_exclusions: Set[int] = {50, 70, 80, 90, 95}` |
| 148 | `90` | `base_lc_exclusions: Set[int] = {50, 70, 80, 90, 95}` |
| 148 | `95` | `base_lc_exclusions: Set[int] = {50, 70, 80, 90, 95}` |
| 190 | `0.99` | `"protected_areas": float(cp.get("protected_areas_threshold", 0.99)),` |
| 191 | `0.01` | `"proximity_plants": float(cp.get("proximity_plants_threshold", 0.01)),` |
| 451 | `50` | `"─" * 50,` |
| 453 | `50` | `"─" * 50,` |
| 731 | `50` | `float(np.nanpercentile(valid_scores, 50))` |
| 736 | `90` | `float(np.nanpercentile(valid_scores, 90))` |
| 815 | `0.001` | `vmin=0.001,` |
| 818 | `170` | `exclude_color=(170, 170, 170, 191),` |
| 818 | `191` | `exclude_color=(170, 170, 170, 191),` |
| 832 | `1.8` | `right_in_override=1.80,` |
| 891 | `0.008` | `gap_px=max(8, int(600 * 0.008)),` |
| 891 | `600` | `gap_px=max(8, int(600 * 0.008)),` |
| 891 | `8` | `gap_px=max(8, int(600 * 0.008)),` |
| 1009 | `68` | `width=68,` |

### `src/processors/grid_aligner.py` (23)

| Line | Value | Context |
|---|---|---|
| 141 | `0.05` | `buffer_deg: float = 0.05,` |
| 285 | `1.12` | `ri = AHP_RANDOM_INDEX.get(n, 1.12)` |
| 353 | `0.1` | `if rc > 0.10:` |
| 513 | `1024` | `warp_mem_limit=1024,` |
| 580 | `111132.92` | `111132.92` |
| 581 | `559.82` | `- 559.82 * math.cos(2 * lat_rad)` |
| 582 | `1.175` | `+ 1.175 * math.cos(4 * lat_rad)` |
| 585 | `111412.84` | `111412.84 * math.cos(lat_rad)` |
| 586 | `93.5` | `- 93.50 * math.cos(3 * lat_rad)` |
| 587 | `0.118` | `+ 0.118 * math.cos(5 * lat_rad)` |
| 784 | `50` | `dist_km = np.clip(dist_km, 0, 50)` |
| 913 | `50000` | `"target_pixels": 50000,` |
| 914 | `0.001` | `"min_deg": 0.001,` |
| 915 | `0.05` | `"max_deg": 0.05,` |
| 918 | `0.01` | `self.resolution = 0.01` |
| 951 | `111132.92` | `111132.92 - 559.82 * math.cos(2 * lat_mid_rad)` |
| 951 | `559.82` | `111132.92 - 559.82 * math.cos(2 * lat_mid_rad)` |
| 954 | `111412.84` | `111412.84 * math.cos(lat_mid_rad)` |
| 955 | `93.5` | `- 93.50 * math.cos(3 * lat_mid_rad)` |
| 960 | `50000` | `target_px = self.adaptive_cfg.get("target_pixels", 50000)` |
| 968 | `0.001` | `self.adaptive_cfg.get("min_deg", 0.001),` |
| 969 | `0.05` | `self.adaptive_cfg.get("max_deg", 0.05),` |
| 1167 | `6` | `"transform": list(grid.transform)[:6],` |

### `src/processors/potential_calculator.py` (36)

| Line | Value | Context |
|---|---|---|
| 99 | `0.85` | `"optimistic":   0.85,` |
| 101 | `0.85` | `"conservative": 0.85,` |
| 110 | `8` | `_PANEL_GAP_PX: int   = 8` |
| 111 | `0.06` | `_TITLE_FRAC: float   = 0.06` |
| 112 | `0.025` | `_FOOTER_FRAC: float  = 0.025` |
| 113 | `80` | `_TITLE_MIN_PX: int   = 80` |
| 114 | `30` | `_FOOTER_MIN_PX: int  = 30` |
| 272 | `50` | `"─" * 50,` |
| 274 | `50` | `"─" * 50,` |
| 493 | `255` | `suitable_uint8 = np.where(apt_mask, np.uint8(255), np.uint8(0))` |
| 561 | `90` | `p90   = float(np.percentile(valid, 90)) if valid.size else 0.0` |
| 625 | `0.1` | `vmin_frac=0.10, vmax_frac=1.0,` |
| 627 | `98` | `vmax = float(np.nanpercentile(cap_map, 98))` |
| 707 | `1.02` | `w * 1.02, bar.get_y() + bar.get_height() / 2,` |
| 716 | `1.25` | `0, top5["capacity_mw_sum"].max() * 1.25` |
| 732 | `1.02` | `h * 1.02,` |
| 744 | `1.25` | `y_max = max(gw_vals) * 1.25 if max(gw_vals) > 0 else 1` |
| 752 | `0.08` | `top=0.88, bottom=0.12, left=0.08, right=0.97, wspace=0.35,` |
| 752 | `0.12` | `top=0.88, bottom=0.12, left=0.08, right=0.97, wspace=0.35,` |
| 752 | `0.35` | `top=0.88, bottom=0.12, left=0.08, right=0.97, wspace=0.35,` |
| 752 | `0.88` | `top=0.88, bottom=0.12, left=0.08, right=0.97, wspace=0.35,` |
| 752 | `0.97` | `top=0.88, bottom=0.12, left=0.08, right=0.97, wspace=0.35,` |
| 864 | `0.22` | `offset = (sc_idx - 1) * 0.22` |
| 868 | `0.22` | `x_base + offset, vals, 0.22,` |
| 877 | `1.02` | `bar.get_height() * 1.02,` |
| 896 | `0.07` | `top=0.88, bottom=0.12, left=0.07, right=0.97, wspace=0.30,` |
| 896 | `0.12` | `top=0.88, bottom=0.12, left=0.07, right=0.97, wspace=0.30,` |
| 896 | `0.3` | `top=0.88, bottom=0.12, left=0.07, right=0.97, wspace=0.30,` |
| 896 | `0.88` | `top=0.88, bottom=0.12, left=0.07, right=0.97, wspace=0.30,` |
| 896 | `0.97` | `top=0.88, bottom=0.12, left=0.07, right=0.97, wspace=0.30,` |
| 919 | `72` | `sep  = "=" * 72` |
| 920 | `72` | `dash = "-" * 72` |
| 946 | `60` | `"  " + "-" * 60,` |
| 969 | `54` | `"    " + "-" * 54,` |
| 985 | `60` | `"  " + "-" * 60,` |
| 1007 | `60` | `"  " + "-" * 60,` |

### `src/processors/lcoe_calculator.py` (38)

| Line | Value | Context |
|---|---|---|
| 83 | `760.0` | `"capex_usd_kw": 760.0,` |
| 84 | `13.0` | `"opex_usd_kw_yr": 13.0,` |
| 85 | `25` | `"lifetime_years": 25,` |
| 86 | `0.06` | `"discount_rate": 0.060,` |
| 92 | `1360.0` | `"capex_usd_kw": 1360.0,` |
| 93 | `44.0` | `"opex_usd_kw_yr": 44.0,` |
| 94 | `25` | `"lifetime_years": 25,` |
| 95 | `0.06` | `"discount_rate": 0.060,` |
| 101 | `2720.0` | `"capex_usd_kw": 2720.0,` |
| 102 | `109.0` | `"opex_usd_kw_yr": 109.0,` |
| 103 | `20` | `"lifetime_years": 20,` |
| 104 | `0.07` | `"discount_rate": 0.070,` |
| 113 | `0.05` | `_MIN_RESOURCE_COVERAGE: float = 0.05` |
| 343 | `255` | `mask = (arr == 255)` |
| 517 | `0.25` | `fallback = DEFAULT_TECH_PARAMS.get(tech, {}).get("capacity_factor", 0.25)` |
| 679 | `50` | `"─" * 50,` |
| 681 | `50` | `"─" * 50,` |
| 903 | `1e-06` | `discount_rate = max(float(lp.get("discount_rate", 0.0)), 1e-6)` |
| 1009 | `1e-06` | `src_mean = max(float(np.mean(src_apt)), 1e-6)` |
| 1036 | `1e-06` | `src_mean = max(float(np.mean(src_apt)), 1e-6)` |
| 1066 | `8760.0` | `(annual_cost / (cf_local[valid_lcoe_mask] * 8760.0)) * 1000.0` |
| 1078 | `25` | `"p25": float(np.percentile(lcoe_valid, 25)),` |
| 1079 | `50` | `"median": float(np.percentile(lcoe_valid, 50)),` |
| 1080 | `75` | `"p75": float(np.percentile(lcoe_valid, 75)),` |
| 1081 | `90` | `"p90": float(np.percentile(lcoe_valid, 90)),` |
| 1220 | `20` | `p10 = stats.get("p10", 20)` |
| 1221 | `200` | `p90 = stats.get("p90", 200)` |
| 1223 | `300` | `vmax = min(p90 or 300, 300)` |
| 1253 | `1.55` | `right_in_override=1.55,` |
| 1275 | `5000` | `n_pts = min(5000, len(supply_curve))` |
| 1372 | `20` | `p10 = stats.get("p10", 20)` |
| 1373 | `200` | `p90 = stats.get("p90", 200)` |
| 1375 | `300` | `vmax = min(p90 or 300, 300)` |
| 1404 | `1.55` | `"right_in_override": 1.55,` |
| 1416 | `20` | `gap_px=20,` |
| 1494 | `72` | `width=72,` |

### `src/processors/raster_processor.py` (3)

| Line | Value | Context |
|---|---|---|
| 52 | `256` | `blockxsize = 256,` |
| 53 | `256` | `blockysize = 256,` |
| 57 | `512` | `block_height = 512` |

### `src/io/data_manager.py` (1)

| Line | Value | Context |
|---|---|---|
| 379 | `1024` | `if p.stat().st_size > 1024` |

### `src/io/data_fetcher.py` (39)

| Line | Value | Context |
|---|---|---|
| 42 | `2018` | `_WORLDPOP_FALLBACK_YEARS: list[int] = [2020, 2019, 2018]` |
| 42 | `2019` | `_WORLDPOP_FALLBACK_YEARS: list[int] = [2020, 2019, 2018]` |
| 42 | `2020` | `_WORLDPOP_FALLBACK_YEARS: list[int] = [2020, 2019, 2018]` |
| 43 | `1024` | `_ESA_MIN_TILE_BYTES: int = 1_024 * 1_024` |
| 44 | `25.0` | `_OVERPASS_MAX_BBOX_DEG2: float = 25.0` |
| 51 | `400.0` | `_TERRASCOPE_MAX_BBOX_DEG2: float = 400.0` |
| 52 | `15.0` | `_TERRASCOPE_TILE_DEG: float = 15.0` |
| 74 | `200` | `if 200 <= resp.status_code < 400:` |
| 74 | `400` | `if 200 <= resp.status_code < 400:` |
| 82 | `200` | `return 200 <= resp.status_code < 400` |
| 82 | `400` | `return 200 <= resp.status_code < 400` |
| 184 | `0.005` | `.get("dem_slope", 0.005)` |
| 188 | `0.005` | `return 0.005` |
| 194 | `120` | `timeout: int = 120,` |
| 225 | `429` | `if resp.status_code in (429, 503):` |
| 225 | `503` | `if resp.status_code in (429, 503):` |
| 265 | `120` | `timeout: int = 120,` |
| 335 | `120` | `r = self._get_with_retry(url, timeout=120)` |
| 479 | `180.0` | `(minx, miny, 180.0, maxy),` |
| 480 | `180.0` | `(-180.0, miny, maxx, maxy),` |
| 525 | `0.05` | `buf = 0.05` |
| 601 | `111320.0` | `target_res_deg = target_res_m / 111_320.0` |
| 610 | `1.1` | `native_check = ESA_NATIVE_RESOLUTION_DEG * 1.1` |
| 777 | `300` | `target_blocks = int(dl_cfg.get("dem_target_blocks", 300))` |
| 795 | `0.008` | `min_res = float(dl_cfg.get("dem_min_resolution_large", 0.008))` |
| 811 | `25` | `est_min = total_blocks * 25 / 60` |
| 811 | `60` | `est_min = total_blocks * 25 / 60` |
| 819 | `15` | `MAX_CONSECUTIVE_NET_ERRORS = 15` |
| 909 | `30` | `30,` |
| 961 | `3600` | `if eta > 3600` |
| 986 | `60` | `total_s / 60,` |
| 996 | `20` | `if coverage_ratio < 0.50 and len(temp_files) < 20:` |
| 1032 | `56.0` | `SRTM_COVERAGE = (-56.0, 60.0)` |
| 1032 | `60.0` | `SRTM_COVERAGE = (-56.0, 60.0)` |
| 1070 | `60` | `resp = self._get_with_retry(url, timeout=60)` |
| 1072 | `1024` | `if "json" in ct or len(resp.content) < 1024:` |
| 1151 | `2020` | `year: int = 2020,` |
| 1278 | `900` | `timeout=900,` |

### `src/utils/utils.py` (5)

| Line | Value | Context |
|---|---|---|
| 243 | `180` | `utm_zone = int((lon + 180) // 6) + 1` |
| 243 | `6` | `utm_zone = int((lon + 180) // 6) + 1` |
| 244 | `326` | `hemisphere = 326 if lat >= 0 else 327` |
| 244 | `327` | `hemisphere = 326 if lat >= 0 else 327` |
| 251 | `0.05` | `buffer_percent: float = 0.05,` |

### `src/core/validators.py` (2)

| Line | Value | Context |
|---|---|---|
| 117 | `0.01` | `finite_required: float = 0.01,` |
| 146 | `1e+30` | `arr = np.where(arr < -1e30, np.nan, arr)` |

### `src/processors/data_auditor.py` (22)

| Line | Value | Context |
|---|---|---|
| 72 | `4000` | `_CHUNK_ROWS = 4_000` |
| 114 | `0.6` | `threshold_pct: float = 0.60,` |
| 252 | `111132.92` | `111132.92` |
| 253 | `559.82` | `- 559.82 * np.cos(2 * lat_rad)` |
| 254 | `1.175` | `+ 1.175 * np.cos(4 * lat_rad)` |
| 255 | `0.0023` | `- 0.0023 * np.cos(6 * lat_rad)` |
| 255 | `6` | `- 0.0023 * np.cos(6 * lat_rad)` |
| 258 | `111412.84` | `111412.84 * np.cos(lat_rad)` |
| 259 | `93.5` | `- 93.50 * np.cos(3 * lat_rad)` |
| 260 | `0.118` | `+ 0.118 * np.cos(5 * lat_rad)` |
| 637 | `8192` | `step = 8192` |
| 870 | `0.0001` | `"land_cover": 0.0001,` |
| 871 | `0.0083` | `"solar": 0.0083,` |
| 872 | `0.0083` | `"wind": 0.0083,` |
| 873 | `0.005` | `"elevation": 0.005,` |
| 874 | `0.005` | `"slope": 0.005,` |
| 1063 | `15.0` | `slope_threshold = 15.0` |
| 1067 | `15.0` | `country_params_for_audit.get("slope_threshold_deg", 15.0)` |
| 1170 | `64` | `W = 64` |
| 1274 | `58` | `lines.append("    " + "-" * 58)` |
| 1300 | `38` | `lines.append("    " + "-" * 38)` |
| 1301 | `12` | `for fuel, cap in list(pp["by_fuel"].items())[:12]:` |