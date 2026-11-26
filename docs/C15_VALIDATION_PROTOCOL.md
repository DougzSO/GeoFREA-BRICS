# C15 â€” Independent validation protocol

**Status:** working protocol / preregistration draft  
**Project:** GeoFREA-BRICS  
**Countries:** Brazil (BRA), Russia (RUS), India (IND), China (CHN), South Africa (ZAF)  
**Technologies:** onshore wind and utility-scale solar PV  
**Reference-year target:** 2023, subject to source availability and explicit exceptions

## 1. Purpose and validation boundary

C15 evaluates whether the spatial, technical-potential, performance and economic outputs of GeoFREA are consistent with independent empirical evidence. It is not a recalibration exercise and must not silently feed observed outcomes back into model parameters. Any later recalibration requires a separate, documented decision and a new versioned run.

The validation distinguishes four evidence domains:

1. **Spatial deployment evidence:** observed operating-plant locations and capacities compared with the model's suitability and eligible-land surfaces.
2. **Operational performance:** observed annual generation and capacity factors compared with the corresponding modelled resource/performance proxy, where the definitions and periods are compatible.
3. **Economic evidence:** observed project or plant investment costs compared with modelled CAPEX/OPEX or LCOE components only when their cost boundaries can be harmonized.
4. **System-level context:** installed capacity and electricity consumption used to assess orders of magnitude and interpretation, not treated as plant-level or spatial validation.

A country-level potential-to-installed-capacity ratio is a **contextual plausibility indicator**, not proof that the spatial potential map is accurate. Likewise, the presence of existing plants in high-suitability cells is supportive spatial evidence, not an unbiased test of the full technical resource: historical deployment also reflects transmission access, policy, land rights, financing and project-selection constraints.

## 2. Independence and source eligibility

Every candidate dataset must be classified before analysis:

- **INDEPENDENT:** not used to construct, calibrate, tune or select the GeoFREA input, parameter, weight or output being evaluated.
- **PARTIAL_OVERLAP:** independent for some fields or tests, but shares a source, parameter or derived quantity with part of the model.
- **CALIBRATION_OVERLAP:** used directly in model construction/calibration; it may document inputs but cannot count as independent validation for that same quantity.
- **UNKNOWN:** independence cannot yet be established; do not present it as independent evidence.

A source is eligible for a validation claim only if its owner, version/vintage, retrieval date, definitions, geographical coverage, temporal coverage, units, spatial grain and relevant transformations are recorded. Prefer primary national operators/regulators and transparent plant-level datasets. Secondary compilations may be used when primary records are unavailable, but their limitations and lineage must be explicit.

The existing `DATA_SOURCE_REGISTER.md`, `ECONOMIC_SOURCES.md` and `PARAMETER_SOURCES.md` must be checked before adding a source. Do not assume a dataset is independent merely because it is stored in a separate file or repository. Record source overlap field by field.

## 3. Required data model and harmonization

### 3.1 Plant / unit identity

Preserve the source's native grain. Distinguish project, plant, station, generator, turbine and generating unit. Do not force a one-to-one match where the source records a plant and the model records multiple units, or vice versa. A plant-level observation may legitimately map to several model units only when their combined capacity and identity are consistent.

Required fields, when available:

- stable source ID and source-native name;
- country and administrative area;
- technology and sub-technology;
- latitude, longitude and stated coordinate reference system;
- capacity (MW) and its definition (gross/net, nameplate/derated);
- commissioning date, retirement date and operating status;
- annual generation (MWh) and reporting period;
- project/plant investment cost, currency, price year and cost boundary;
- source version, retrieval date and record-level provenance.

Create a reproducible crosswalk with `source_id`, `model_id`, match method, match score (if fuzzy), capacity discrepancy, reviewer decision and exclusion reason. Fuzzy name matching alone is never sufficient for a definitive match. Preserve ambiguous and unmatched records in the audit output.

### 3.2 Temporal alignment

Use calendar year 2023 as the initial common reference year for installed capacity and system context, matching the reviewer concern about mixed comparison years. For plant-level generation, use 2023 where available and distinguish a full-year operating record from a partial-year record. Where 2023 is unavailable, report the actual year and keep it in a separate stratum; do not silently pool different years.

Capacity must refer to the same operational boundary and date (preferably operational capacity at year-end). Exclude retired, cancelled, announced or under-construction projects from the operating fleet unless a test explicitly targets that category. Record how commissioning and retirement during the year are handled. Do not annualize partial-year generation without an explicit, reproducible operating-hours rule.

### 3.3 Spatial alignment

Retain source coordinates and CRS; transform explicitly to the raster CRS before extraction. Record coordinate precision and known location uncertainty. A point outside the country mask, on a boundary, or in a NoData cell must be flagged. Do not silently snap it to a nearby valid pixel. Any nearest-cell fallback must be a separately reported sensitivity case with distance in metres and a predeclared maximum distance.

GeoFREA's 0.01Â° grid is an angular resolution, not a fixed 1 kmÂ² cell. Use the model's geodesic/authalic cell-area calculation for area-weighted summaries and report area in kmÂ². Do not use pixel counts as area weights where latitude-dependent cell area matters, especially for Russia.

### 3.4 Units and monetary normalization

Keep original values and add normalized fields; never replace source values. Capacity: MW and GW. Generation: MWh and TWh. Capacity factor: dimensionless fraction. Cost: identify currency, nominal/real basis, price year, exchange-rate method, inflation index and whether values represent overnight CAPEX, total installed cost, fixed/variable O&M, financing-inclusive cost or LCOE.

Convert costs to a common real USD price year only after the cost boundary is matched. Do not compare an overnight CAPEX observation directly with a financing-inclusive project cost or full LCOE. Record exclusions and conversion factors in machine-readable form.

## 4. Validation tests and metrics

Report each test separately by country and technology. Every metric must include sample size, matched capacity, coverage of the corresponding operating fleet (when a defensible denominator exists), data year/period and uncertainty or known data limitations.

### V1 â€” Spatial deployment versus suitability

For each operating plant, extract the suitability percentile/rank and eligible-land status at its location. Report both plant-count-weighted and capacity-weighted distributions. At minimum report median and interquartile suitability percentile, the share of plants and MW located in the top 10% and top 25% suitability zones, and the number/capacity excluded for invalid coordinates or NoData.

Where a concentration/enrichment statistic is reported, define the denominator using the **actual area** of the relevant suitability zone within the eligible domain, not an assumed pixel count. A possible descriptive statistic is:

`enrichment_q = (observed MW share in top-q suitability zone) / (eligible-land area share occupied by that zone)`.

Interpret this as historical deployment concentration, not a causal test or an unbiased estimate of technical potential. Any permutation/null comparison must specify its sampling frame and constraints before it is run; a uniform random placement over the whole country is not an acceptable default.

### V2 â€” Operational generation and capacity factor

For a plant with compatible annual generation and capacity data:

`CF_obs = generation_MWh / (capacity_MW * operating_hours)`.

Use documented operating hours; 8,760 hours is appropriate only for a full calendar year and a plant operating throughout that year. Compare observed CF with a modelled quantity only when both represent the same technology, location, time period and gross/net boundary. Report n, capacity coverage, mean bias, median bias, MAE, RMSE, Spearman rank correlation and observed/modelled distributions. State whether comparisons are plant-weighted or MW-weighted.

Do not compare a national fleet CF with a single-cell resource CF as if they were equivalent. Where plant-level model output is unavailable, classify the comparison as contextual and do not claim direct performance validation.

### V3 â€” Investment-cost / economic assumptions

Match observed project costs to model quantities by technology, country, commissioning/construction period and cost boundary. Report the number of matched projects and capacity coverage. Use median absolute percentage error only where observed values are safely nonzero; otherwise report absolute error and/or absolute log-ratio. Also report median signed percentage error and the P5â€“P95 model interval coverage when a compatible model distribution exists.

Separate CAPEX, fixed O&M, variable O&M, financing and LCOE. A project total that includes grid connection, owner costs, taxes or financing must not be compared with a narrower overnight-CAPEX parameter without itemized adjustment. Do not infer WACC from observed project cost unless the source provides enough information to identify it.

### V4 â€” Installed capacity and electricity demand context

Use common-year, same-boundary figures for installed capacity and electricity consumption. Report source, year, technology definition, operational status and whether capacity is gross/net. Compare technical potential with installed capacity only as a headroom/order-of-magnitude statistic. Compare annual technical generation with consumption only after checking generation assumptions, capacity factor, losses and demand boundary. Never describe these ratios as out-of-sample predictive validation.

## 5. Acceptance gates

C15 uses evidence-quality gates rather than arbitrary universal error thresholds. A numeric accuracy threshold may be added only when justified by an external benchmark, measurement uncertainty or a documented scientific decision made before inspecting the relevant result.

- **G0 â€” Independence:** source classification is complete; overlap with calibration inputs is disclosed.
- **G1 â€” Data integrity:** native grain, IDs, duplicates, units, dates, coordinates, status and missingness have documented handling; no silent imputation or matching.
- **G2 â€” Harmonization:** temporal, spatial, technical and monetary boundaries are compatible or the test is downgraded to contextual evidence.
- **G3 â€” Reproducibility:** raw source is retained read-only; retrieval metadata, SHA-256, processing script, parameters and output lineage are archived.
- **G4 â€” Coverage:** sample size and capacity coverage are reported; limitations are explicit. Low coverage does not automatically invalidate a dataset, but it limits the scope of the claim.
- **G5 â€” Interpretation:** conclusions distinguish direct validation, partial corroboration and contextual consistency; no aggregate comparison is presented as a plant-level validation.

A test is **VALIDATION-ELIGIBLE** only when G0â€“G3 pass. It is **VALIDATION-LIMITED** when the test is reproducible but has partial independence, incomplete coverage or a non-equivalent boundary. It is **CONTEXT-ONLY** when it provides system-level plausibility but not direct validation. It is **REJECTED** when provenance, independence or harmonization cannot be established. These labels describe evidence quality, not whether the model passed or failed.

## 6. Required outputs and archive structure

For each validation domain, produce:

1. immutable raw-source copy or a documented source pointer where redistribution is prohibited;
2. source metadata and SHA-256 hash;
3. normalized dataset with original and normalized fields retained;
4. matching/crosswalk table including ambiguous and unmatched records;
5. QC report (duplicates, missingness, coordinate validity, unit checks, temporal coverage and capacity coverage);
6. country Ã— technology metric table and figures, with uncertainty/limitations;
7. reproducible script and exact command/environment;
8. concise interpretation and proposed manuscript location;
9. reviewer-response text only after the evidence and manuscript revision are complete.

Recommended structure (adapt to existing repository conventions after checking them):

`outputs/validation/C15/<DOMAIN>/<COUNTRY>/<TECHNOLOGY>/`

Do not move, rename or overwrite existing C11â€“C14 outputs. Do not place intermediate validation files in active C14 result directories.

## 7. Decision log and unresolved choices

The following must be resolved and logged before execution of each validation test:

- the selected source and its independence classification;
- common year/period and permitted exceptions;
- definition of operating capacity and generation;
- plant/unit matching grain and rules;
- coordinate fallback policy (default: no silent fallback);
- monetary base year and cost boundary;
- any numeric acceptance threshold and its external justification;
- whether the test is direct validation, partial corroboration or context only.

No numerical acceptance threshold is imposed by this draft. Thresholds must not be selected after viewing results merely to obtain a favourable outcome.

## 8. Closure mapping

This protocol supports **A7-05 / R4-05**. It does not itself close either item. Closure additionally requires executed independent tests, archived outputs and provenance, manuscript integration, and a reviewer response pointing to exact locations.

It also supports **R2-02** and **R2-10** where harmonized system comparisons and source-level provenance are involved, but does not replace their dedicated checks.

## 9. Immediate implementation order

1. Inventory existing source registers and C11/C12/C13 outputs without modifying them.
2. Populate `C15_VALIDATION_REGISTER_TEMPLATE.csv` for candidate sources and classify independence.
3. Select only datasets that pass G0â€“G2 for the corresponding test.
4. Build crosswalks and QC reports before calculating validation metrics.
5. Execute V1â€“V4 independently; do not combine unlike evidence domains into a single score.
6. Draft manuscript and reviewer responses only after all results are reproducible.
