# GFB methodology and decision register

Every methodological decision has an ID `D-xx`, a statement, a rationale and a source (ABNT).
A decision without a primary source is marked `OPEN` and mirrored in `OPEN_QUESTIONS.md`;
Claude Code never closes an `OPEN` item.

Status values: `APPROVED` (approved by the author), `PROPOSED` (valid unless vetoed before
Command 3; registered here as adopted by default), `OPEN` (parts still undecided).

Source convention: data-provider references below name the dataset and version. Full ABNT entries
are completed during the reference audit (F5); items marked `[ABNT pending]` have no verified
primary-source entry yet and must not be cited in the manuscript until completed.

---

## D-01 Technologies. APPROVED

- **Statement:** The study covers solar PV and onshore wind. Biomass is removed from the article and
  from the code.
- **Rationale:** Addresses reviewer comment R2.4. Removes a technology whose resource and cost
  structure were not modeled with the same rigor.
- **Source:** Reviewer comment R2.4 (RENE-D-26-07749). No external source required.

## D-02 Code source. APPROVED

- **Statement:** Code comes from candidate A (`geoworld_framework` @ `fc7b43d`) by selective port:
  only what works and will be kept. Candidate B (`Codigo GeoWorld Maio 2026`) is consulted only when
  A diverges from the article text.
- **Rationale:** Audit (Command 1) found A and B tied on fingerprint presence (31/37) and no local
  output reproducing the published values; the author chose A as the baseline.
- **Source:** `GFB_AUDIT_REPORT.md` (Command 1).

## D-03 No baseline reproduction. APPROVED

- **Statement:** There is no reproduction of the published baseline. The new article presents new
  results only.
- **Rationale:** No local output reproduces the published numbers, and the published pipeline had
  data errors (WDPA read in one of three parts; roads silently falling back to OSM).
- **Source:** `GFB_AUDIT_REPORT.md` and `GFB_DATA_COVERAGE.md`.

## D-04 WDPA. APPROVED (author, G13 verdict Q12, 2026-11-30; label applied in G31, 2026-12-06). Download and reading SUPERSEDED by D-63 and D-66 (2026-12-01)

- **Superseded (G32-PREP, 2026-12-01):** the statement below, the rationale and the C5 and C6a notes record the
  first approach and are kept as history. What the pipeline does now is set by D-63 (one release, 2026-12, for the five
  countries, India included) and D-66: it reads the pinned country zips of `raw_new/wdpa_2026-12/` through
  `gfb.io.wdpa` (SHA-256 of each zip against the release marks, one internal release label, point sites with area
  as geodesic circles, the base variant), it does not call the Protected Planet API, and the "merging all `shp_*`
  parts" and "token from environment variable" steps no longer apply. The pipeline calls
  `gfb.io.wdpa.check_single_release` before any country (`gfb.criteria.run.stage_release_check`), and the consumers
  of `wdpa_fractions.tif` and `wdpa_buffer_<km>km.tif` raise when the raster has no inputs record or one that differs
  from the release (`require_wdpa_rasters`). The hard exclusion (IUCN Ia, Ib, II) and the graded scores of Table S8 are
  not changed by this note. Source: D-63, D-66 and `docs/LIMITATIONS.md`.
- **Superseded in part (G31, 2026-12-06):** the sentence "the graded scores of Table S8 are not changed" above is stale.
  The graded protected-area scores were removed by D-31 (protected areas act only as exclusion levels); the code applies
  exclusion levels only. Quote D-31, D-57 and D-66, not the graded scores.
- **Statement:** New complete download of the five countries by code (Protected Planet API, token
  from environment variable), merging all parts (`shp_0..n`). Feature count is checked against the
  per-country Protected Planet statistic. Hard exclusion: IUCN categories Ia, Ib, II. Other
  categories enter as a graded score (Table S8). See D-18 for the exclusion rule.
- **Rationale:** Source A read only `shp_0` (data_manager.py:369-375), covering 57% of the protected
  area in BRA and 24% in CHN. IND and CHN local copies look truncated.
- **Implementation (C5):** the polygon key is `SITE_PID` (for example `209777_1`), not `SITE_ID`,
  which repeats for protected areas made of several polygons (RUS has 4 such rows). Merging all
  `shp_*` parts gives 3,458 / 7,686 / 63 / 105 / 1,731 polygons (BRA / RUS / IND / CHN / ZAF), with
  no `SITE_PID` shared between parts.
- **Correction (C6a, 2026-11-23):** the sentence written in C5, that the IND and CHN totals were
  implausibly small and that both copies are incomplete, was right for India and wrong for China.
  Against the Protected Planet country pages (Nov 2026; polygons plus points, unique `SITE_ID`):
  RUS 8,858 against 8,856 (1.0002), CHN 148 against 149 (0.9933), ZAF 1,731 against 1,769
  (0.9785), BRA 3,782 against 4,346 (0.8702, Jan-2026 copy), IND 90 against 193,846 (0.0005).
  China restricts 2,981 sites that are not publicly downloadable, so its 149 public sites are
  complete and nothing more can be obtained. India is the only confirmed gap; the options are in
  `docs/DOWNLOAD_PLAN.md`.
- **Source:** UNEP-WCMC; IUCN. *Protected Planet: the World Database on Protected Areas (WDPA)*.
  [ABNT pending]. Open parts: the graded scores of Table S8 (`OPEN`).
- **Terms note, release (2026-12-01):** the terms ask to use the most recent version and to check for updates. The
  round in force is 2026-12, checked 2026-12-01; the article states the release and the check date.
- **Terms note, redistribution (2026-12-01):** the terms forbid redistribution, so no WDPA data or manifests go to
  GitHub (config rule); the article reports aggregate figures only. Derived rasters (`stage_protected`) are not
  published (D-66 (e), owner decision of 2026-12-01); that line is closed. Maps made from the protected-area layer
  were open to a query to UNEP-WCMC (OQ-48, L-56); **update 2026-12-03:** OQ-48 is RESOLVED by the author's decision that the use
  is non-commercial and cleared; maps of the layer may be published with the source credit and citation conditions kept, with no
  claim of a UNEP-WCMC reply or authorization.
- **Source of both notes:** terms summary pasted by the owner, not the full legal terms, read 2026-12-01
  (https://www.unep-wcmc.org/en/wdpa-data-license).

## D-05 Roads. APPROVED (author, G13 verdict Q12, 2026-11-30; label applied in G31, 2026-12-06)

- **Statement:** GRIP4 for the five countries (single homogeneous source), with `regions_lookup`
  corrected and the regions needed to cover all of Russia added. No silent fallback: missing
  coverage raises an error.
- **Rationale:** In A the lookup names do not exist on disk, so IND, CHN and ZAF silently fell back
  to OSM; GRIP Region 4 ends at 105.6 degrees E, leaving 44% of the Russian area (in square
  degrees) uncovered.
- **Implementation (C5):** the country to region map is `config/grip_regions.yaml`, using the
  folder names that exist on disk (`Region_2..Region_6`; the lookup of source A used other names).
  RUS needs three regions (4, 5 and 6): probes with a bbox filter found roads of Region 5 in
  110-180E/50-72N (2,988 features) and across the antimeridian, and of Region 6 in 130-155E/43-53N
  (30,184). `road_sources` raises `LayerError` for an unmapped country (no OSM fallback), for a
  missing or unextracted region, and when the union of the region bounding boxes covers less than
  `roads.min_bbox_coverage` of the national area (OQ-10). The bbox test is a necessary condition
  only; density-based coverage is checked in Command 7. Measured bbox coverage: BRA, IND, CHN, ZAF
  1.0000; RUS 0.9802 (the rest is Arctic coast and islands north of about 73.8N).
- **Threshold (OQ-10, closed):** `roads.min_bbox_coverage = 0.97`. It is a threshold fixed after
  observing the data, not derived from a source: the first value (0.99) was an unfounded default
  and Russia reaches 0.9802 with the three regions. Justification: of the 335,049 km2 of Russia
  outside the region boxes (1.98% of the national area), 335,041 km2 lie north of 73.8N (Taymyr,
  Novaya Zemlya, Severnaya Zemlya and other Arctic islands, where GRIP4 has almost no roads; the
  three regions hold only 88 features north of 71N) and the remaining 7.3 km2 (0.00004% of the
  area) are slivers about 0.001 degrees wide along the -180 meridian and the top edge of the boxes.
  A test checks that
  the part south of 73.8N stays below 0.001% of the national area (measured 0.00004%). D-20 masks the area north of
  78N anyway.
- **Source:** Meijer, J. R. et al. Global patterns of current and future road infrastructure.
  *Environmental Research Letters*, 2018. [ABNT pending].
- **Update (G34b, 2026-12-07):** an empty line layer (no road or no transmission line touching the grid) now raises in `criteria.proximity` instead of setting every distance to the cap. The five countries have both layers, so no value changes.

## D-06 Plant inventory. APPROVED (author, G13 verdict Q12, 2026-11-30; label applied in G31, 2026-12-06)

- **Statement:** The Global Energy Monitor Global Integrated Power Tracker (local version
  2026-08-09) replaces the GPPD for thermal replacement and validation. The criterion "proximity to
  existing plants" is removed from TOPSIS.
- **Rationale:** GPPD data end in 2018. Removing the criterion resolves the collinearity concern
  (R2.5) and the circularity of the validation (R4.4).
- **Source:** Global Energy Monitor. *Global Integrated Power Tracker*, 2026-08-09. [ABNT pending].

## D-07 Resource. APPROVED (author, G13 verdict Q12, 2026-11-30; label applied in G31, 2026-12-06). Class rule decided in D-21

- **Statement:** Capacity factor read directly from rasters. Solar: Global Solar Atlas PVOUT
  (CF = PVOUT / 8760). Wind: Global Wind Atlas capacity factor IEC1/2/3, downloaded by code for the
  five countries. National-mean rescaling and the [0.40, 1.80] limits are removed.
- **Class rule:** decided in D-21 (class chosen per pixel by local mean wind speed at 100 m). All
  three classes are downloaded because the rule needs all of them.
- **Rationale:** Local CF removes the scaling step and its limits. GWA CF exists locally only for
  BRA, IND and PRT.
- **Scope note:** GHI is out of scope; solar uses PVOUT only.
- **Correction (author, 2026-11-23, Command 7 review):** the PVOUT raster is in kWh/kWp/day (long-term mean of the
  daily totals, DC basis). The solar capacity factor is `CF = PVOUT / 24` (equal to 365 x PVOUT / 8760), DC base.
  The earlier text "PVOUT / 8760" applies only to an annual total. CAPEX and CF must be on the same DC or AC basis
  (OQ-17, Command 12).
- **Source:** Global Solar Atlas (World Bank Group / Solargis); Global Wind Atlas (DTU / World Bank
  Group). [ABNT pending].

## D-08 Russia. APPROVED (author, G13 verdict Q12, 2026-11-30; label applied in G31, 2026-12-06). Superseded in part by D-20 and D-25

- **Statement:** Russia is processed in longitude 0-360 (continuous, about 19.6 to 190 degrees),
  removing the seam at +/-180 degrees and reducing the grid from about 146 M to about 72 M cells.
  Solar is masked north of the measured data limit of PVOUT (D-25; first stated as 65 degrees N), with the masked area reported. Missing
  WorldCover and Copernicus DEM tiles are downloaded by code.
- **Rationale:** The country polygon crosses the antimeridian in 21 parts; local DEM uses
  longitudes up to 183.6 degrees while other layers use -180 to 180.
- **Source:** `GFB_DATA_COVERAGE.md`. No external source required.
- **Correction (D-25):** the GSA PVOUT raster has data in Russia only up to about 60N, not up to 65N. The solar mask is
  the measured data limit of PVOUT (D-25), not 65N.
- **Superseded in part (G31, 2026-12-06):** the longitude range "about 19.6 to 190 degrees" is stale. The code masks Russia
  east of 180 E for all technologies (D-20 extension; `config/settings.yaml`, `harmonize/masks.py`) and solar north of 60 N
  (D-25). Quote D-20 and D-25.

## D-09 Land cover. APPROVED (author, G13 verdict Q12, 2026-11-30; label applied in G31, 2026-12-06)

- **Statement:** ESA WorldCover 2020 v100 (what exists on disk), missing tiles of the same
  version. The article text is corrected accordingly.
- **Rationale:** The article cites 2021 v200; disk holds 2020 v100. Mixing versions would break
  consistency.
- **Resolution found in C6a:** the tiles in `database/raw/land_cover` have different resolutions:
  Brazil native 10 m (0.0000833 degrees), Russia, China, India and South Africa about 100 m
  (3340 x 3340 pixels at 0.0008982 degrees). Command 7 must aggregate class fractions to 0.01
  degrees the same way for every country; the 100 m source is a limitation (L-05).
- **Source:** Zanaga, D. et al. ESA WorldCover 10 m 2020 v100. Zenodo, 2021. [ABNT pending].

## D-10 Criteria. APPROVED (author, G13 verdict Q12, 2026-11-30; label applied in G31, 2026-12-06). Superseded in part by D-31 to D-35. OPEN part closed by D-29

- **Statement:** Criteria kept: resource (CF), terrain (slope plus TRI), land cover, graded
  protected areas, proximity to water bodies, transmission grid, roads. Removed: biomass, existing
  plants, population, seismic, OWA, GHG/MACC, transport. The grid-plus-roads merge is decided after
  the correlation matrix (Command 8).
- **Superseded in part (G31, 2026-12-06):** the criteria list above is the pre-D-31 design. The code has four TOPSIS
  criteria (resource, terrain, grid, road, D-34 and D-35); land cover enters only through usable fractions (D-32), protected
  areas only as exclusion levels (D-31) and water as an exclusion buffer (D-33).
- **OPEN part:** whether grid and roads merge; pairs with |rho| >= 0.6 and >= 0.8 go to
  `OPEN_QUESTIONS.md`.
- **Source:** Reviewer comment R2.5. No external source required for the removals.

## D-11 Demand, capacity and generation. APPROVED (author, G13 verdict Q12, 2026-11-30; label applied in G31, 2026-12-06)

- **Statement:** Demand, installed capacity and generation by country and source come from Ember
  (open annual data), acquired by code, for the sanity tests and the Discussion (R2.1, R2.2).
- **Source:** Ember. *Yearly electricity data*. [ABNT pending].

## D-12 Sensitivity. APPROVED (author, G13 verdict Q12, 2026-11-30; label applied in G31, 2026-12-06)

- **Statement:** (i) Weight uncertainty by perturbation of pairwise comparisons, rejecting CR > 0.10,
  producing P(pixel in the top 25%) per pixel (D-40); (ii) parametric uncertainty by Monte Carlo with independent
  draws per country x technology (correlations declared in config); (iii) Sobol indices (SALib) on
  country aggregates to rank uncertainty vectors. OAT (SA-1) and the threshold sweep (SA-3) are removed
  because they duplicated the scenarios.
- **OPEN part:** perturbation dispersion, number of accepted realizations N (tau removed by D-40).
- **Source:** Reviewer comments R2.6, R2.7. Sobol/Saltelli method reference [ABNT pending].
- **Update (G34a, 2026-12-07):** the clause of item (ii) "correlations declared in config" was never implemented: no correlation is declared anywhere and all parameter draws are independent, which is how the later decisions describe them (D-46, D-49; streams of D-17). No code change. Recorded as limitation L-70.
- **Update (G34b, 2026-12-07):** owner decision: the limitation L-70 is accepted. The clause "correlations declared in config" is not implemented and is not a pending task; no correlation and no source is invented.

## D-13 Scenarios. SUPERSEDED by D-40 (author, 2026-11-24)

- **Statement:** Scenarios stop being tau +/- 0.10 and become suitability-probability levels
  (proposal: P >= 0.9 / 0.5 / 0.1). The values are `OPEN`.
- **Source:** Reviewer comment R2.7.

## D-14 Manuscript numbers. APPROVED (author, G13 verdict Q12, 2026-11-30; label applied in G31, 2026-12-06)

- **Statement:** Every number cited in the manuscript comes from `outputs/manuscript_numbers.json`,
  generated by the pipeline. No sentence uses a hand-typed number.
- **Rationale:** Prevents the published-versus-code mismatch found in the audit (30 published values
  not reproduced).
- **Source:** `GFB_AUDIT_REPORT.md`. No external source required.
- **Update (G34a, 2026-12-07):** `potential.numbers` now stops when any input report is missing and lists all of them; before, the LCOE, competitiveness, retirement, investment, C14, GEM and GHI reports were skipped silently. With complete inputs no value changes. Not changed: C14 entries name `outputs/qc/sobol_<ISO>.json` as their source also when read from `--c14-dir` (changing it would alter the source fields of the frozen file; D-79 identifies the run), and the composite competitiveness staging stays manual (L-69, G34b).
- **Update (G34b, 2026-12-07):** the composite of D-70 is produced by `python -m gfb.economics.composite` (stops on a missing source, a conflicting shared block, a different seed, a failed D-49 validation or an existing file; no time stamp, so equal sources give equal bytes). `potential.numbers` and `economics.report13` read only this composite and refuse it when a hash no longer matches. The `source` field of new files names the file actually read. Provenance of the frozen G32 `manuscript_numbers.json`, which is not modified: entries naming `outputs/qc/sobol_<ISO>.json` or `outputs/qc/sobol_independence.json` were read from `outputs/qc/c14_runs/G32S4_FIVE_20261203/`, and entries naming `outputs/qc/competitiveness_<ISO>.json` were read from the hand-made files of `outputs/qc/competitiveness_s5_composite/`. The automated composite reproduces those five files (country and technology blocks) and all 11,476 values.

## D-15 TOPSIS normalization. APPROVED (author, 2026-11-23)

- **Statement:** TOPSIS runs without vector normalization. The only normalization is a single
  rescale of each criterion to [0, 1] between its area-weighted P5 and P95 (values outside are
  clipped); cost criteria are inverted (1 - x). Weights are applied to the rescaled values.
- **Rationale:** With double normalization (percentile rescale followed by vector normalization
  `x / ||x||`), the effective weight of criterion j becomes `w_j / ||x_j||`, which differs from
  the AHP weight `w_j` and depends on the number of pixels and on the criterion distribution.
  With a single normalization, the AHP weight is the weight used. Source A applies both
  (`criteria_builder.py` P5-P95 rescale, then `topsis.py:104-113` vector normalization).
- **Consequence to verify in C9:** after the rescale, the positive and negative ideal values
  become `w_j` and `0` for each criterion if at least one eligible pixel reaches the clipped
  extremes. C9 must test that this holds and report any criterion where it does not.
- **Source:** HWANG, C.-L.; YOON, K. *Multiple attribute decision making: methods and
  applications*. Berlin: Springer-Verlag, 1981. (Lecture Notes in Economics and Mathematical
  Systems, v. 186). The author states that the authors admit linear normalization; the page
  reference is `[page pending]` and must be confirmed before citing in the manuscript.
- **Resolves:** the OPEN item on weighting TOPSIS norms by area (PORT_MAP section 7, point 2;
  OQ-09). There are no norms left to weight.
- **Update (G34a, 2026-12-07):** the terrain criterion is a 0 to 1 score and is not rescaled by P5 to P95 (D-35); the other criteria are.

## D-16 Area-weighted statistics. APPROVED (author, 2026-11-23)

- **Statement:** Every statistic over pixels is weighted by the pixel area A(phi): quantiles
  (including the P5 and P95 of D-15), means, sums, LCOE percentiles, zonal statistics and sampling
  (samples are drawn with probability proportional to area, or reweighted). There is a single
  implementation, in `core/geodesy.py`. The five variants of the pixel-area formula found in
  source A (PORT_MAP G-04) are discarded.
- **Rationale:** At 0.01 degrees the area of a cell varies with cos(latitude); unweighted
  statistics over-represent high latitudes (reviewer comment R4.1). A is validated against
  `pyproj.Geod` area of the national polygon (tolerance 1%, Command 5).
- **Pixel area (C5):** exact on the WGS84 ellipsoid between the cell edges given by the raster
  transform: `A = R_q^2 * d_lambda * (sin(beta2) - sin(beta1))`, with `sin(beta) = q(phi) / q(pi/2)`,
  `q(phi) = (1 - e^2) * (sin(phi) / (1 - e^2 sin^2(phi)) - ln((1 - e sin(phi)) / (1 + e sin(phi))) / (2e))`
  and `R_q^2 = a^2 q(pi/2) / 2` (squared authalic radius). Source of the formulas:
  SNYDER, J. P. *Map projections: a working manual*. Washington: U.S. Geological Survey, 1987.
  (Professional Paper 1395), eqs. 3-11 to 3-13. Test: the cell area agrees with `pyproj.Geod` on a
  densified cell within 2e-6 (0.01 degree cells, latitudes -60 to 70) and the ellipsoid total is
  510,065,621.72 km2. Source A used a Helmert series evaluated at the cell center instead.
- **Weighted quantile (C5):** default `inverted_cdf` (Hyndman-Fan type 1): the smallest value whose
  cumulative weight reaches `q * W`. With integer weights it equals the quantile of the values
  repeated `weights` times and `numpy.quantile(weights=..., method="inverted_cdf")`. The alternative
  `hazen` interpolates at `(C_i - w_i / 2) / W` and equals `numpy.percentile(method="hazen")` for
  equal weights. Samples without replacement use the Efraimidis-Spirakis keys (inclusion
  probability proportional to area; single-draw probability exactly `w_i / W`).
- **Grid-area validation (C5, 0.01 degree, cell centers inside the GADM polygon, strips of 1000
  rows):** the grid area differs from the `pyproj.Geod` area of the GADM polygon by -0.0005%
  (BRA), +0.0006% (RUS, longitude 0-360, 29,207,880 cells), +0.0051% (IND), -0.0009% (CHN) and
  +0.0004% (ZAF); the tolerance of the criterion is 1%.
- **Source:** Reviewer comment R4.1. Pixel-area formula: SNYDER (1987), above.

## D-17 Random number generation. APPROVED (author, 2026-11-23)

- **Statement:** All randomness uses `numpy.random.SeedSequence`. The root seed lives in config.
  One independent stream is spawned per country x technology x analysis (for example weight
  perturbation, parametric Monte Carlo, Sobol sampling, validation background points). The root
  seed and the spawn keys are recorded in the run manifest.
- **Rationale:** Source A creates `default_rng(42)` in each call without passing a seed from the
  caller, so all country x technology combinations draw from the same stream (PORT_MAP G-10,
  from code inspection; to be confirmed numerically in C14). Independent spawned streams give
  independent draws by construction (R2.6) and reproducible runs.
- **Implementation (C5):** `gfb.core.rng.RunRng`. The spawn key is
  `(sha256(country)[:4], sha256(tech)[:4], sha256(analysis)[:4])` as 32-bit integers, so a stream
  does not depend on the order of requests. The root seed in `config/settings.yaml`
  (`rng.root_seed: 20260623`) is an arbitrary fixed integer, not a tuned value.
- **Source:** NumPy documentation, `numpy.random.SeedSequence` [ABNT pending].
- **Update (G34b, 2026-12-07):** scope of the one stream outside `RunRng`: the plant bootstrap of the standalone external validation of D-77 (`scripts/validation/c15_v2_bra`) calls `numpy.random.default_rng(seed)` with the seed of its configuration, which builds a PCG64 generator from a `SeedSequence`. It is not a spawned stream and the same seed serves each technology; its intervals are descriptive, are never combined across technologies and feed no pipeline result. D-17 governs the pipeline streams, which conform. No code change.

## D-18 Protected areas. APPROVED (author, 2026-11-23). SUPERSEDED by D-31 (graded scores removed)

- **Statement:** IUCN categories Ia, Ib and II are hard exclusions. All other categories and
  "Not Reported" receive a graded score (Table S8). A protected area is never excluded by a score
  threshold on the criterion.
- **Rationale:** In source A the hard-exclusion threshold of `protected_areas` is 0.99
  (`suitability_builder.py:190`) and no IUCN score exceeds 0.55 (`constants.py:179-193`), so
  every protected category became a hard exclusion (PORT_MAP B-04). This refines D-04.
- **OPEN part:** the score for each category and for "Not Reported" (OQ-02), until a primary
  source is chosen.
- **Source:** IUCN category definitions [ABNT pending].

## D-19 Local-first data acquisition. APPROVED (author, 2026-11-23)

- **Statement:** No download happens before a valid copy has been searched for on drive D: (any
  project, read-only, without entering virtual environments or caches). A valid local copy
  (version, coverage and integrity verified) is registered in the manifest pointing to the
  original path; nothing is copied unless needed. A download is made only for a confirmed gap and
  only after the author approves a plan with estimated size (`docs/DOWNLOAD_PLAN.md`).
- **Rationale:** Avoids duplicated multi-gigabyte data (the shared raw folder holds 71.5 GB) and
  keeps provenance tied to the original file. Commands 6a (inventory and plan, zero bytes
  downloaded) and 6b (approved downloads only) implement it.
- **Source:** none required (project policy).

## D-20 Arctic mask for Russia. APPROVED (author, 2026-11-23)

- **Statement:** For all technologies, Russia is masked north of 78N and the masked area is
  reported (km2 and share of the national area). Solar remains masked north of 65N (D-08) [stale, G31 2026-12-06: the solar mask is 60N, D-25 and `settings.yaml`].
- **Rationale:** The northernmost land cover and elevation tiles are not needed for areas that no
  project will use, and GRIP and GSA coverage is absent there. Dispenses WorldCover tiles north of
  78N and Copernicus DEM tiles above 79.5N. The mask is excluded from the "no NaN in the eligible
  domain" test (Commands 7 and 8).
- **Extension (author, 2026-11-23, Command 6a review):**
  - Russia is also masked east of 180E (eastern Chukotka) for all technologies, and the area is
    reported (km2 and share of the national area). The local Copernicus DEM stops at 183.6E and the
    Chukotka WorldCover and DEM tiles (DL-02 part, DL-03) are not downloaded.
  - India: wind is masked north of 33.28N (the end of the GWA country file), area reported.
    Solar in India is kept up to the limit of the DEM after DL-04.
  - Every mask area is computed with the exact pixel areas of D-16 and listed in
    `docs/LIMITATIONS.md` (L-07). Closes OQ-12.
- **Source:** none required (scope decision).

## D-21 IEC class of the GWA capacity factor. APPROVED (author, 2026-11-23). CONFIRMED (author, 2026-11-23; closes OQ-21)

- **Statement:** For each pixel the capacity factor is read from the IEC class (I, II or III)
  chosen by the local mean wind speed at 100 m, using the IEC 61400-1 reference annual mean speeds
  (class I: 10.0 m/s, class II: 8.5 m/s, class III: 7.5 m/s; the class is the one whose reference
  speed is the lowest that is not below the local speed, and class III is used below 7.5 m/s). The
  wind speed rasters at 100 m are the GWA ones. All three capacity-factor classes are downloaded
  for CHN, RUS and ZAF (DL-01); the 100 m wind speed for ZAF is DL-08.
- **Rationale:** A per-pixel maximum would pick IEC3 (largest CF) even where that class is not
  applicable, and a single class errs systematically at one of the two extremes.
- **Source check (Command 6a review):** the GWA capacity-factor layers use three generic
  turbines with 100 m hub height and rotor diameters of 112, 126 and 136 m, falling into IEC
  classes 1, 2 and 3 (GWA v3 description, DTU Data, https://data.dtu.dk/articles/Global_Wind_Atlas_v3/9420803).
  No GWA page read so far states a mapping from class to wind speed, so the mapping above comes
  from IEC 61400-1 itself and does not contradict GWA. The GWA pages are rendered by JavaScript
  and could not be read as text: rated power per class and any explicit class-to-speed statement
  remain to be confirmed in a browser. **If the GWA documentation gives a different
  class-to-speed correspondence, stop and report before implementing (Command 9).**
- **Source:** IEC 61400-1 (wind turbines, design requirements) [ABNT pending: ABNT NBR IEC
  61400-1 reference and edition]; Global Wind Atlas v3 documentation [ABNT pending].
- **Confirmation (OQ-21 closed):** the class follows the mean wind speed at 100 m with `V_ave = 0.2 x V_ref` of the standard
  (V_ref 50, 42.5 and 37.5 m/s give 10, 8.5 and 7.5 m/s). Standard: INTERNATIONAL ELECTROTECHNICAL COMMISSION. **IEC 61400-1**:
  Wind energy generation systems - Part 1: Design requirements. 4. ed. Geneva: IEC, 2019. Turbines (V112, V126 and V136, 3.45 MW,
  hub height 100 m): DAVIS et al. (2023), see `docs/PARAMETER_SOURCES.md`. The class does not consider extreme wind or turbulence
  (the GASP class layers of LARSEN et al., 2022, are not used): LIMITATIONS L-15.

## D-22 WDPA India. APPROVED (author, 2026-11-23). Gate AMENDED by D-57 (author, 2026-11-30)

- **Statement:** The Indian protected areas come from the pinned release zips of D-63, read by
  the rules of D-66 as for the other countries (this replaces, since 2026-12-01, the Protected
  Planet API extract of Oct-2026 in `GeoFREA_data`, reused by manifest under D-19, of the
  original statement). Invalid polygons are repaired with `make_valid`, overlapping geometries
  are dissolved before any area statistic, and the IUCN values "Not Reported" and "Not
  Applicable" are scored by the graded rule of D-18 (OQ-02).
- **Gate (Command 6b/7):** compare the dissolved area with the terrestrial protected coverage
  published by Protected Planet for India. If they differ by more than 10%, stop and report; the
  return to DL-06 then stays OPEN. Closes OQ-11 unless the gate fails. (D-66 (o), 2026-12-01: the gate is indicative.)
- **Caveat (of the replaced extract):** its geometry is simplified (median 5 vertices) and only
  `IUCN_CAT`, `wdpa_id` and `name` are available; the Brazilian extract of the same kind agrees with
  the full copy within 1% in area.
- **Source:** Protected Planet (UNEP-WCMC and IUCN) [ABNT pending].
- **Update (G34a, 2026-12-07):** the sentence that scores "Not Reported" and "Not Applicable" by the graded rule of D-18 is superseded: D-31 removed the graded scores and protected areas act only as exclusion (D-31, D-57, D-66).

## D-23 Spatial harmonization. APPROVED (author, G13 verdict Q12, 2026-11-30; label applied in G31, 2026-12-06). Originally PROPOSED (Command 7)

- **Statement:**
  - Each country has its own grid of 0.01 degree cells aligned to multiples of the resolution, sized exactly as
    `core.geodesy.geometry_grid_area_km2` sizes it, with the national polygon (GADM level 0) rasterized by cell
    center. Russia uses longitudes 0-360 (D-08); sources in -180..180 are read in two column segments and the
    second one is shifted by -360, so there is no seam at 180.
  - Continuous layers (PVOUT, wind speed 100 m, GWA capacity factor IEC1/2/3, elevation, slope) are resampled
    with the method in `harmonize.continuous_resampling` (D-26: `average`; Command 7 first ran with `bilinear`, OQ-13). Invalid pixels (NaN or the declared nodata) never contribute: the value and a validity
    indicator are resampled with the same kernel and divided. The local DEMs declare nodata -9999 but contain
    NaN, which in GDAL's own bilinear removed 1.5% of South Africa.
  - Land cover is reduced to the share of each of the 11 WorldCover classes in each cell, the same way for every
    country (L-05). Tiles aligned to the grid by an integer factor (10 m) are counted in blocks; the other tiles
    (about 100 m) use `Resampling.average` of the class indicator weighted by the exact share of the cell the
    tile covers (`Resampling.sum` is about 200 times slower). Shares sum to 1 over valid pixels.
  - The area raster A(phi) (exact WGS84 pixel area, km2) is written per country and is the weight of every
    downstream statistic (D-16). The scope masks of D-08 and D-20 are written as bit flags (`scope_masks.tif`) and
    never change the harmonized layers; each mask area is reported in km2 and as a share of the national area.
  - Elevation and slope for India north of the local DEM limit (34.5N) come from the DL-04 DEM tiles; slope there
    is the Horn slope of the tiles, validated against the existing slope raster where both exist.
  - PVOUT is kept as in the file (kWh/kWp/day, long-term average of the daily totals). The annual capacity factor is
    PVOUT / 24 (equal to 365 x PVOUT / 8760). The D-07 text "PVOUT / 8760" refers to an annual total.
  - Scope: Command 7 harmonizes the raster layers. WDPA, roads, grid, lakes and rivers are vector layers; their
    rasterization and distances belong to the criteria of Command 8 (D-10).
- **Rationale:** One grid and one area weight per country make every later statistic comparable; renormalizing
  the weights of valid pixels keeps coastal and hole-edge cells that a NaN would otherwise remove.
- **Source:** Snyder (1987) for the area formula (D-16); ESA WorldCover 2020 v100 legend [ABNT pending].
- **Result (Command 7):** grid area vs polygon area within 0.006% for the five countries; every layer reaches 99.9%
  outside the masks except the gaps of the source products in L-02, L-09 and L-10. Reports in
  `outputs/qc/harmonization_<ISO>.md`.
- **Slope:** the local slope raster has NaN rows at tile seams that the local DEM does not hide; the gaps are filled
  with the Horn slope of the same DEM (OQ-16).
- **Update (G34a, 2026-12-07):** the statement that gaps of the local slope raster are filled with the Horn slope is superseded by D-27: the local slope raster is discarded and the slope is computed from the DEM everywhere.

## D-24 Cells without data. APPROVED (author, 2026-11-23). Replaces the 99.9% coverage criterion of Command 7

- **Statement:** A cell without data in a mandatory layer of a technology leaves the eligible domain of that
  technology. The removed area is reported per country x technology x layer (km2 and share). The only masks that
  are decided in advance are the explicit ones (D-08, D-20, D-25). **Gate:** the coverage of every mandatory layer
  must be at least 95% of the domain left after the explicit masks; below that, stop and report.
- **Effect:** closes OQ-14 and L-10 (the coastal water of the Ganges delta leaves as no data or water). India wind
  (96.9%) and China wind (99.6%) pass the gate and keep their reported gaps (L-09).
- **Rationale:** Missing data in a source product is a property of the product; hiding it behind a mask rule per
  layer would be arbitrary, and filling it would invent data.
- **Source:** none required (scope decision).

## D-25 Russia solar limit. APPROVED (author, 2026-11-23). Closes OQ-15

- **Statement:** Russian solar is masked at the data limit measured in the GSA PVOUT raster (valid share of the
  national area per 1 degree band; the limit is the lowest latitude where it falls below 50%: 99.0% at 59N, 2.4% at
  60N, so the limit is 60N), with the masked area reported in km2 and as a share of the national area. D-08 and L-02
  are corrected (65N becomes the measured limit). The wind and the other masks of D-20 are unchanged.
- **Source:** Global Solar Atlas, data coverage documentation (World Bank Group / Solargis) [ABNT pending].

## D-26 Resampling of continuous layers. APPROVED (author, 2026-11-23). Closes OQ-13

- **Statement:** Continuous layers (PVOUT, wind speed, capacity factor, elevation) are brought to 0.01 degree by the
  mean weighted by the overlapped source area, ignoring nodata (`Resampling.average` with the validity
  normalization of D-23), because every source is finer than the grid or of similar size. Categorical layers use
  class fractions (D-23, D-09). `harmonize.continuous_resampling` becomes `average`.
- **Source:** none required (method choice; evidence in OQ-13).

## D-27 Slope. APPROVED (author, 2026-11-23). Closes OQ-16

- **Statement:** Slope is derived from the DEM in every country by the method of Horn at the native DEM
  resolution (the local DEM, 0.005 degree; India north of it from the DL-04 tiles averaged to the same
  resolution), then aggregated to 0.01 degree. The local slope raster is discarded. The native slope is also what
  D-28 uses for the share of area under the slope limit.
- **Source:** HORN, B. K. P. Hill shading and the reflectance map. *Proceedings of the IEEE*, v. 69, n. 1, p. 14-47,
  1981.

## D-28 Exclusion by area fraction. SUPERSEDED by D-30 to D-36 (author, G13 verdict Q12, 2026-11-30; label applied in G31, 2026-12-06). Was PROPOSED (thresholds OPEN)

- **Statement:** For each pixel and technology the available fraction is
  `f_avail = f_lc_compatible x (1 - f_IUCN_Ia/Ib/II) x f_slope<=limit x (1 - f_water)`, with
  - `f_lc_compatible`: share of the cell in land-cover classes compatible with the technology (class score above 0),
  - `f_IUCN_Ia/Ib/II`: share of the cell inside protected areas of category Ia, Ib or II (D-18),
  - `f_slope<=limit`: share of the native DEM pixels of the cell with slope at or below the technology limit,
  - `f_water`: share of the cell covered by water (HydroLAKES polygons and WorldCover permanent water).
  `f_IUCN` and `f_water` come from rasterization at 0.001 degree or finer, aggregated to 0.01. The available area is
  `A(phi) x f_avail`; the pixel is in the eligible domain if `f_avail >= f_min`. The land-cover criterion is
  `sum(fraction x class score)`. The fractions are assumed independent, which is stated in L-11.
- **OPEN:** `f_min` (proposal 0.1), the slope limits by technology, the class scores and every other parameter in
  `config/parameters.yaml` with status OPEN (OQ-18). Draft runs use the provisional central values.
- **Rationale:** A fraction keeps partial cells (a cell half covered by forest keeps its other half) instead of the
  all-or-nothing exclusion of a point-sampled mask, and the fine rasterization avoids the resolution effect of
  rasterizing protected areas at 0.01.
- **Implementation (Command 8, `gfb.criteria`):**
  - Terrain: Horn slope and the Riley TRI at the native DEM resolution (0.005 degree), the terrain score
    `0.6 x clip(1 - slope/limit) + 0.4 x clip(1 - TRI/limit)`, and the share of native pixels under each technology's
    slope limit, all reduced to 0.01 degree by the area-weighted mean ignoring NaN (D-26). TRI uses the valid
    neighbors only, scaled to 8, so coastal cells are kept.
  - Protected areas: WDPA polygons (India: the API extract, D-22) burned at 0.001 degree in seven groups, ordered from
    the least to the most restrictive (Not Applicable, Not Reported/Not Assigned, VI, V, IV, III, and the hard group
    Ia/Ib/II); where polygons overlap the most restrictive group wins; shares per group per cell. Points are ignored.
    The protected criterion is `1 - sum(f_group x (1 - score_group))`, hard group score 0.
  - Water: HydroLAKES polygons burned at 0.001 degree give `f_water`; HydroRIVERS lines burned at 0.001 degree and
    dilated by the setback give the riparian share, and the water criterion is `1 - riparian share` (source A:
    setback of 0.5 km; the score of source A was binary at the 0.01 cell, here it is the share of the cell).
    WorldCover permanent water is already excluded through the land-cover compatibility, so `f_water` uses lakes
    only.
  - Roads (GRIP4) and transmission lines (OSM) are burned on the 0.01 grid; the distance of each national cell to the
    nearest burned cell is a great-circle distance (KD-tree on the sphere), capped at 100 km, and the proximity
    criteria are `max(0, 1 - d/d_max)`.
  - Resource: solar `PVOUT/24`; wind: the GWA capacity factor of the IEC class chosen per pixel by the local mean wind
    speed (D-21, reference speeds 10, 8.5 and 7.5 m/s).
  - Domain: `dom0` = national cell outside the explicit masks (D-08, D-20, D-25); a cell leaves for no data in the
    resource, terrain, slope-share or land-cover layers (D-24); it then enters if `f_avail >= f_min`. The resource and
    the two proximity criteria are rescaled by the area-weighted P5 and P95 inside the eligible domain (D-15, D-16);
    the other criteria are scores in [0, 1] and are not rescaled.
  - Correlation: stratified sample (10 latitude bands of equal area, 20,000 uniform draws in each, stream
    `country/technology/correlation` of D-17); each drawn pixel carries its area times the number of band pixels it
    stands for, and the weighted Spearman matrix is the weighted Pearson correlation of the weighted mid-ranks.
  - All Command 8 outputs are DRAFT because the parameters are OPEN (OQ-18).
- **Source:** none required (method); parameters in `config/parameters.yaml`.

## D-29 Correlation between criteria. APPROVED (author, 2026-11-23). Closes OQ-19. NUMBERS UPDATED (author decision, G22, 2026-12-03)

- **Statement (current, 2026-12-03):** the weighted Spearman matrices of the eligible domain have **four criteria**
  (resource, terrain, grid, road; land cover enters only through the usable fractions, D-32) for each of the ten
  country x technology pairs: **60 pairs evaluated**. The **largest absolute correlation is 0.6615** and **no pair reaches
  |rho| >= 0.8**, so the criteria are kept separate. Three pairs reach |rho| >= 0.6, all grid-road: **CHN solar (0.6603),
  CHN onshore wind (0.6615) and RUS onshore wind (0.6542; 0.6567 in the restrictive-central variant)**. These are the pairs
  to mention in the text. The matrices are reported in the Supplementary Material as the answer to R2.5. The numbers are
  rank associations over eligible pixels (a statistical description); a causal reading is not tested.
- **Observations and provenance:** weighted Spearman = Pearson correlation of the area x f_avail weighted mid-ranks
  (`criteria/core.py`), on a stratified sample of 200,000 pixels per matrix (ten latitude bands), except IND onshore wind
  (130,773 pixels, the whole domain); central protection and water scenario; matrices and counts in the G32 data root
  `outputs/qc/criteria_correlation_<ISO>_<technology>.csv` and `criteria_<ISO>.json`; extraction and SHA-256 of the ten files in
  the G22 evidence report (`r25_spearman_pairs.csv`, `r25_provenance.csv`). Not recomputed.
- **Historical statement (2026-11-23, Command 8, draft parameters; superseded for the numbers):** "No pair of the seven
  criteria reaches |rho| >= 0.8 ... The solar resource-land cover pair (CHN +0.62, ZAF +0.63) is mentioned in the text."
  The seven-criteria configuration and that pair belong to the earlier draft (the graded land-cover score of D-30, replaced by
  D-32) and are not part of the current configuration.
- **Rationale:** The merge threshold is not reached; reporting the matrix makes the independence assumption of the
  weighted-sum and TOPSIS stages auditable.
- **Caveat:** the `criteria_*.json` files still carry `draft: true`, a banner for the parameters whose status is OPEN or
  AUTHOR_ASSUMPTION (OQ-18); `criteria_correlation_pairs.csv` lists only the CHN pairs and is not a complete list of the pairs.
- **Source:** none required (method); `outputs/qc/criteria_correlation_*.csv` (G32 data root).

## D-30 Land-cover class score versus usable fraction. APPROVED (author, 2026-11-23). Closes OQ-20 (definition)

- **Statement:** Two quantities replace the single land-cover score of D-28:
  1. the **class score** `s_class,tech` in [0, 1] feeds the TOPSIS land-cover criterion, `sum(fraction x s_class,tech)`;
  2. the **usable fraction** `u_class,tech` in [0, 1] is the share of a class area that can host the technology and
     feeds availability, `f_landcover = sum(fraction_class x u_class,tech)`.
  `f_avail = f_landcover x (1 - f_IUCN_Ia/Ib/II) x f_slope<=limit x (1 - f_water)` as in D-28, with this
  `f_landcover` in place of `f_lc_compatible`. The capacity is `Cap = A(phi) x f_avail x rho`: the usable fraction by
  class replaces the global land-use factor `f_land` of the capacity calculation. `f_min` is applied to `f_avail`
  with this definition.
- **OPEN:** the values of `u_class,tech` and `f_min`, until Command 8b.
- **Rationale:** the class score ranks suitability, the usable fraction measures area; mixing both in one number made
  the eligible share depend on an arbitrary score cut (OQ-20).
- **Implementation:** pending (the first run with D-30 is after the parameters are settled; Command 8 outputs use D-28).
- **Source:** none required (method).

## D-31 Protected areas only as exclusion. APPROVED (author, 2026-11-23). Replaces D-18 and the graded scores. EXTENDED by D-57 (author, 2026-11-30)
- **Statement:** a protected area is never a weighted criterion. The share of a cell inside protected areas leaves
  `f_avail`: `f_avail` carries the factor `(1 - f_prot)`. A categorical sensitivity factor has three levels:
  **central** = every WDPA polygon of the country layer, that is, the designated areas (comparable core) and the
  conservative extras of D-57 (the wording "every designated WDPA polygon" did not describe the code, which applies no
  status filter); **permissive** = only IUCN Ia, Ib and II; **restrictive** = every WDPA polygon of the country layer
  plus a 2 km buffer (range 0-2 km of MCKENNA et al., Table 2). The `protected` criterion and the six scores
  (`protected.score.*`) leave the TOPSIS and the configuration. **Amended by D-66 (author, 2026-12-01):** the central
  level follows the base of D-66. **Site filters of the permissive and restrictive levels (step S7, 2026-12-01)
  [choice, reversible]:** both read the same sites as the base (reader variant `base`: status, protected areas only,
  UNESCO-MAB, eco-sensitive and point rules of D-66). They differ only in what is done with those sites: permissive
  keeps the IUCN groups listed in `config/protected_coverage.yaml` (Ia, Ib and II, the group `hard`); restrictive keeps
  every site and adds the 2 km buffer (parameter `protected.sensitivity_buffer_km`). No variant of D-66 (q) enters
  either level.
- **Rationale:** the sources read treat protected areas as exclusion (McKenna Table 2: about 20 studies, buffers 0-2 km; IUCN
  WCPA Technical Note 19). No source supports graded scores (OQ-02 closed by this decision).
- **Source:** MCKENNA et al. (arXiv:2103.09781), Table 2; IUCN WCPA (2024), see `docs/PARAMETER_SOURCES.md`.

## D-32 Land cover only through usable fractions. APPROVED (author, 2026-11-23)
- **Statement:** land cover leaves the TOPSIS and enters only through the usable fractions of D-30. The 22 class scores
  (`landcover.score.*`) are removed. This answers R2.5: no criterion is at once an exclusion and a weighted criterion.
- **Source:** none required (method).

## D-33 Water as an exclusion buffer. APPROVED (author, 2026-11-23). CORRECTED (author, 2026-11-23, Command 8d)
- **Statement:** water **bodies** (HydroLAKES polygons) are excluded within a buffer: `f_water` is the share of the cell within the
  buffer distance of a lake, entering `f_avail` as `(1 - f_water)`. Range low / central / high = 0 / 0.5 / 1 km
  (MCKENNA et al., Table 2: 0-1 km, about 12 studies). The central value is the midpoint of the reported range, a rule
  declared for n < 3 (no distribution is available). The `water` criterion leaves the TOPSIS.
- **Correction:** rivers (HydroRIVERS) are **not** buffered and HydroRIVERS is no longer an exclusion layer. Wide channels are already
  excluded by the WorldCover water class (c80). Reason: buffering every reach of HydroRIVERS (every river above 0.1 m3/s) created an
  artificial exclusion (ZAF solar available area 81% to 48% of the country with a 1 km buffer). See L-14.
- **Implementation note:** at 0 km a lake keeps the width of the fine pixel it crosses (0.001 degree). The buffer file is
  `water_exclusion_lakes_<km>km.tif`.
- **Source:** MCKENNA et al. (arXiv:2103.09781), Table 2.

## D-34 Grid and road distances as cost criteria. APPROVED (author, 2026-11-23)
- **Statement:** the grid and road criteria are the raw great-circle distances (km, cap 100 km), cost criteria, rescaled by the
  P5-P95 of the area-weighted distribution (weights `A x f_avail`, D-15, D-16). The caps of 5 and 20 km are removed.
- **Source:** none required (method).

## D-35 Terrain criterion. APPROVED (author, 2026-11-23)
- **Statement:** terrain = `1 - slope / limit` per native DEM pixel, with the technology's exclusion limit (slope above it is
  excluded through `f_slope<=limit`), clipped to [0, 1] and reduced to 0.01 degree by the area-weighted mean (D-26). TRI and the
  0.6/0.4 weights are removed.
- **Source:** none required (method); limits in `config/parameters.yaml`.

## D-36 No minimum available fraction. APPROVED (author, 2026-11-23)
- **Statement:** `f_min` is removed. Every pixel with `f_avail > 0` contributes `A(phi) x f_avail`; the TOPSIS statistics
  and the weighted quantiles use `A x f_avail` as weights. The reported indicator is the available area (km2 and % of the country),
  not an "eligible %". The no-data gate (D-24) is unchanged.
- **Rationale:** the eligible share was unstable under the pair (forest usable fraction, `f_min`) (OQ-22); the available area is stable.

## D-37 Power density basis. APPROVED (author, 2026-11-23). Closes OQ-22
- **Statement:** `rho` is a density per project area; `f_avail` is the fraction of land that can host projects (definition of
  HOOGWIJK et al., 2004). Capacity = `A(phi) x f_avail x rho`, with no double counting. Onshore wind 3 / 4 / 5 MW/km2 stays PROPOSED.
- **Superseded in part (G31, 2026-12-06):** the onshore wind range 3 / 4 / 5 MW/km2 is stale. `config/parameters.yaml` carries
  2.8 / 3.5 / 5.0 MW/km2 (adopted by the author, Command 8d review); the manuscript quotes the configuration values.
- **Source:** HOOGWIJK et al. (2004); DENHOLM et al. (2009); EUREK et al. (2017).

## D-38 Usable fraction of a class. APPROVED (author, 2026-11-23). Closes OQ-23
- **Statement:** the usable fraction of a land-cover class is the share of the class area that can host projects once competing uses
  are considered (definition of HOOGWIJK et al., 2004), **the same definition for solar and wind**. The exclusion-only basis (LOPEZ et al., 2012:
  compatible class = 1) is reported in the SM only as a **reference ceiling**. The share expected to be built (KORFIATI et al., 2016) is a
  different concept and is not used.
- **Order-of-magnitude reference (checked in the table, Command 8d):** LOPEZ et al. (2012), Table ES-1: U.S. technical potential of rural utility-scale PV = 153,000 GW (280,600 TWh/year), urban utility-scale PV = 1,200 GW, onshore wind = 11,000 GW (32,700 TWh/year). The exclusion-only ceiling for one large country is therefore of the order of 100 TW for solar and 10 TW for wind.
- **Safeguard:** while the solar usable fractions have no source accepted by the author (Command 8d: two sources, tier PARTIAL), the capacity of solar is **blocked
  for reports**: `technical_capacity_gw(..., final=True)` raises an error if any usable fraction of the technology is still OPEN.
- **Source:** HOOGWIJK et al. (2004); LOPEZ et al. (2012); DENG et al. (2015); DUPONT et al. (2020).
- **Update (G34a, 2026-12-07):** the safeguard is enforced where capacity is computed: `potential.mc.param_ranges` refuses a parameter with status OPEN, also when it carries a provisional range. `criteria.core.technical_capacity_gw(final=True)` is not called by the pipeline. No parameter is OPEN, so no value changes.
- **Update (G34b, 2026-12-07):** confirmed by test (`tests/test_g34a_guards.py`: an OPEN parameter with a provisional range is refused).

## Parameter tier STRUCTURAL (Command 8d)
- A parameter that a source states as an exclusion rule (0 or 1, `low == central == high`, with a source) has status `STRUCTURAL`. It is not an estimated quantity, so the
  rule against single-valued parameters does not apply. Used for the usable fraction of excluded classes (OQ-24: wind wetland c90 = 0, LOPEZ et al., 2012).

## Final TOPSIS criteria (Command 8c)
Four criteria: **resource, terrain, grid, road**. Exclusions (land cover through usable fractions, protected areas, water, slope)
act through `f_avail`.

## Parameter tier AUTHOR_ASSUMPTION
A parameter without a source after Command 8c gets a declared wide range, enters the sensitivity analysis mandatorily and is
listed in LIMITATIONS. The tier is forbidden for a parameter that has a source (enforced in `gfb.core.schemas.Parameter`).
Wind usable fractions without a source: wetland (c90) and mangrove (c95) = 0 (conservative); moss and lichen (c100) = 0.8 by
analogy with the tundra of Hoogwijk, range 0.5-0.9.

## D-39 Usable fractions by source of the technology. APPROVED (author, 2026-11-24)

Replaces the median rule of D-1x for this group of parameters. Both technologies keep the same conceptual basis (D-38).
Central: wind = Hoogwijk et al. (2004); solar = Dupont et al. (2020). Low: Deng et al. (2015), medium case (the more restrictive
"realistic" concept). High: min(1.25 x central, 1), the +/-25% sensitivity of Hoogwijk (2004, thesis). STRUCTURAL and
AUTHOR_ASSUMPTION entries are unchanged. Rationale: the median of two sources with different concepts estimates neither and
creates different bases between technologies. With D-39 applied no usable fraction is OPEN, so solar capacity is unblocked for
reporting (D-38 safeguard released). Active file: `config/parameters.yaml`.

## D-40 TOPSIS does not size potential. APPROVED (author, 2026-11-24). Supersedes D-13

Technical potential = sum(A x f_avail x rho). Competitive potential = capacity with LCOE <= benchmark (probabilistic, C12-C13).
TOPSIS defines priority zones as quantiles of C* weighted by available area in each realization (top 10/25/50%). Main output:
P(pixel in the top 25%) and capacity in the zones with P5-P95. Conservative/optimistic scenarios are P5/P95 of the parametric
uncertainty, not thresholds on C*. The tau threshold is removed (it was not present in `config` or in the code).

## D-41 Minimum resource threshold for technical potential and priority zones. APPROVED (author, 2026-11-24)

- **Statement:** a pixel whose annual capacity factor is below a minimum enters neither the technical potential nor the priority zones
  (it leaves `f_avail`, so the domain, the weights A x f_avail and the P5-P95 normalization of D-15 use only pixels at or above it). Same
  construction for solar and wind. Variable: annual CF per pixel (solar: PVOUT/24, DC basis, D-07; wind: CF of the IEC class of the pixel,
  D-21). Range by the standard rule (min / median / max of one value per independent full-text source); a source without a cut enters as 0.
  The parameter is part of the Monte Carlo of Command 11, and Command 11 outputs the curve technical potential (GW and TWh/yr) x minimum CF.
- **Wind values read (CF):** LOPEZ et al. (2012), onshore wind defined as gross CF >= 30% at 80 m (net 25.5%; the gross figure is used because the
  GWA capacity-factor layers carry no losses): 0.30. DENG et al. (2015), cut-off 6 m/s at hub height (pp. 241-242, resource cut-off table), about 0.301 CF.
  RYBERG et al. (2018), Table 2 (p. 5): exclusion below 4.5 m/s in 45% of 53 studies, about 0.162 CF. MCKENNA et al. (2022), Table 2: no resource
  threshold listed (wind speed is treated as technical potential), so no value. SHAO et al. (2020, supporting review): 5.5 m/s in a cited study, about 0.245 CF,
  dependent on a cited study and not counted.
- **Speed to CF conversion:** the CF of the IEC class chosen per pixel (D-21) in the GWA layers, which apply the turbine curves of DAVIS et al. (2023) to the local
  wind distribution, median over pixels with mean speed within 0.1 m/s of the threshold; the medians of the five countries are within 0.14-0.18 (4.5 m/s)
  and 0.29-0.32 (6 m/s) (local audit script `04_speed_cf`, summarized in `docs/PARAMETER_SOURCES.md`).
- **Wind range:** low 0.162 (Ryberg), central 0.30 (Lopez; median of 0.162, 0.30, 0.301), high 0.301 (Deng); n = 3.
- **Solar values read:** DENG et al. (2015), pp. 241-242: no area excluded by PV resource (lowest GHI of the study about 800 kWh/m2/yr): 0. LOPEZ et al. (2012): utility PV with no
  resource cut: 0. DUPONT et al. (2020): no resource cut (EROI limits, not a resource threshold): 0. RYBERG et al. (2018), Table 2 (p. 5): below 3.0 kWh/m2/day GHI
  (17% of the studies; the text says studies suggest about 5 and that 5 is too strict for Europe). AL GARNI and AWASTHI (2017) and SANCHEZ-LOZANO et al. (2013) use
  irradiation as a weighted criterion with no minimum: no value.
- **Solar range (closes OQ-26):** low 0 and central 0 (three of four sources have no cut); high 0.1115 = 3.0 kWh/m2/day (Ryberg) x PVOUT/GHI / 24, with the median of the five
  country medians of the pixel ratio PVOUT/GHI of the Global Solar Atlas country packages (0.892; the countries range from 0.80 in Brazil to 1.08 in Russia, 0.100 to 0.135 in CF). PVOUT and GHI come from the same
  package (kWh/kWp/day and kWh/m2/day, long-term daily averages), acquired by code with HTTP range requests on the signed S3 link so that no package was downloaded whole (manifest DL-09). The PVOUT of the
  packages is not identical to the global PVOUT used in the rest of the pipeline (mean relative difference 0.4% to 1.4% by country, p95 of the absolute difference 0.04 to 0.14 kWh/kWp/day); the ratio uses the package pair only. Tier PARTIAL (n = 4, three without a cut).
- **Source:** values above; no ABNT reference is new except MCKENNA, R. et al. (arXiv:2103.09781) already listed (MCK22).

## Result of Command 10 for R2.7: weight uncertainty (2026-11-24)

Perturbing the pairwise comparisons within the P10-P90 envelope of the studies (CR <= 0.10, 150 realizations, converged) changes little in the **aggregate** and
more in the **location**. Two metrics are reported together and neither is dropped:

- **Aggregate energy in the top-25% zone** (TWh/yr at the central power density): the P5-P95 width is 0.5% to 2.5% of the median over the ten country x technology pairs
  (about 1%; G32 run, read from `uncertainty_<ISO>.json` on 2026-12-03: 0.47% to 2.39%, median 1.01%, 150 realizations converged in all ten pairs), because the zone is a fixed share of the available area and the weights only change which pixels fill it.
- **Location**: the area with P(in the top-25% zone) >= 0.9 ("stable priority") is 80% to 95% of the zone area (median zone), while the pixels that enter the zone in at least one
  realization cover 1.1 to 1.4 times the zone area, so 5% to 20% of the zone depends on the weights. The split-half check of the P maps (first against second half of the
  realizations) differs by at most 0.009 in the area-weighted mean absolute P and 2.6% in the stable area.

Reading for the response to R2.7: the weight uncertainty does not move the headline energy of the zones, it moves the boundary of the zones; the maps of P(top 25%) and the stable area
carry that information. Tables: `docs/RESULTS_C10.md`.

## D-42 Parametric Monte Carlo by aggregate tables (Command 11). Implementation of the author's specification, 2026-11-24

- **Statement:** the technical potential `Cap = rho x sum(A x f_avail)` (D-37, D-40) is evaluated for N = 20,000 independent parameter sets per country x technology (D-17 stream
  `parametric_mc_<distribution>`): usable fractions per land-cover class (D-39), power density, slope limit, water buffer, minimum capacity factor (D-41), and the protection
  scenario (categorical: permissive, central, restrictive). Outputs: capacity (GW) and energy (TWh/yr = `rho x sum(A f CF) x 8760 h`) at P5/P50/P95, and the curve potential x minimum CF
  with the other parameters drawn once (common random numbers).
- **Method:** `f_avail` is a product of independent per-pixel factors, and the usable fractions enter linearly, so one pass over the 0.01 degree rasters gives tables of area and of
  CF-weighted area by protection scenario, water level (0, 0.5, 1 km), land-cover class, slope limit (grid of 0.5 degree from the low to the high limit; `f_slope` precomputed once, so the DEM is not
  reprocessed) and capacity-factor bin (0.005). A draw is a weighted sum of table entries with linear interpolation between water levels and slope limits and inside the CF bin that holds the threshold.
  At the central parameters the tables reproduce the Command 8 available area: the maximum difference was 0.019% (CHN, solar); the corresponding value for ZAF was 0.016%.
- **Distribution (OQ-27):** between low and high with the mode at the central (triangular) as the main result and uniform as the alternative, both reported; the three protection scenarios have probability 1/3.
- **Sanity (author's specification):** P5 of the capacity at or above the installed capacity of Ember; P95 not above the Lopez-style ceiling (solar usable fraction 1 on the classes that are not structural zeros);
  P50 within one order of magnitude of the published national potentials listed in `config/published_potentials.yaml` (OQ-28 for the countries without one). A failure stops the command after the report is written.
- **Source:** none required (method); parameter ranges as in D-28 to D-41.

## D-43 Monte Carlo distribution and protection-scenario probabilities. APPROVED (author, 2026-11-24). Closes OQ-27

- **Statement:** the main Monte Carlo (D-42) draws each parameter from a triangular distribution on (low, central, high) with the mode at the central value. The uniform distribution
  on (low, high) is a sensitivity analysis and is reported for the technical potential next to the main result. The three protection scenarios (permissive, central, restrictive) have
  probability 1/3 each (AUTHOR_ASSUMPTION, L-22).
- **Source:** none (AUTHOR_ASSUMPTION); the effect of the shape is bounded by the reported main/alternative pair (`docs/RESULTS_C11.md`).

## D-41 finding for the Discussion: operating wind capacity below the central minimum CF (C10/C11 diagnostic)

Share of the operating onshore wind capacity (GEM) located in pixels whose annual CF is below the central threshold of D-41 (0.30): IND 58.8% (41.7% with exact coordinates only),
CHN 36.4% (20.2%), ZAF 7.0% (6.2%), RUS 5.8% (0.0%), BRA 3.6% (3.7%); utility-scale solar is at or near 0% for all countries at the high threshold (CHN 1%). Interpretation: a threshold
calibrated on 80-100 m hubs is conservative for the present Indian and Chinese fleets (L-21: the layers are at 100 m, while recent turbines have taller hubs and larger rotors).
No parameter was changed. Source: `outputs/qc/gem_threshold.json`, `docs/RESULTS_C10.md`.

## D-44 Reading of the WACC of FRI26 and IRENACOC23. APPROVED (author, 2026-11-24). Closes OQ-30

- **Statement:** the country WACC of Frilingou et al. (2026) and the regional survey values of IRENA (2023) are read as **nominal** in the central: they are converted to real USD with the Fisher relation and the expected inflation of 2.39% (IRENA, 2024, Annex I). The **high** of each WACC range also admits the value as printed (the "real" reading), so the ambiguity about the basis of the sources is covered by the range. The Damodaran value is the IRENA minimum-WACC floor (nominal, converted in the same way). All WACC are real, after-tax and in USD; the exchange-rate risk of a project paid in local currency is not included (L-23).
- **Rationale:** the IRENA benchmark tool produces nominal values (IRENA, 2024, Annex I), the survey of IRENA (2023) states nominal, and the supplements of FRI26 and CAL24 derive from that benchmark without stating the basis.
- **Source:** INTERNATIONAL RENEWABLE ENERGY AGENCY. *Renewable power generation costs in 2024*. Abu Dhabi: IRENA, 2025 (Annex I); INTERNATIONAL RENEWABLE ENERGY AGENCY. *The cost of financing for renewable power*. Abu Dhabi: IRENA, 2023.

## D-45 Value adjustment by break-even capture rate. APPROVED (author, 2026-11-24). Closes the value-adjustment OPEN of Command 12a (OQ-32)

- **Statement:** no capture rate is estimated per country. For every pixel the **break-even capture rate** is `LCOE / benchmark` (the cheaper of the new-build coal and gas LCOE of the country, central); the competitiveness is reported at capture rates of 1.00, 0.85 and 0.70 of the benchmark price (share of the available area whose LCOE is at or below `capture rate x benchmark`). The range is anchored in Hirth (2013), who reports the value of wind falling from 110% of the average price to 50-80% at 30% penetration (solar: similarly low levels at 15%), and in the value-adjusted LCOE of the IEA World Energy Outlook 2025 for China and India (LCOE/VALCOE of 0.69 (solar) and 0.89 (wind) for China and 0.86 and 0.92 for India in 2024; lower in 2035). The ratio LCOE/VALCOE is a system-cost ratio and is only an anchor of the range.
- **Source:** HIRTH, L. The market value of variable renewables. *Energy Economics*, v. 38, p. 218-236, 2013; INTERNATIONAL ENERGY AGENCY. *World energy outlook 2025*. Paris: IEA, 2025 (Annex B.4).
- **Update (G34a, 2026-12-07):** implementation status: no per-pixel break-even capture rate is written. The pipeline reports capacity and energy below each capture-rate threshold, with the benchmark drawn (D-48), which classifies every cell by the same ratio; `economics.draft_closure` gives the area-weighted median at the central benchmark. The per-pixel ratio is the central LCOE raster divided by the central benchmark. Whether the manuscript needs that product is open (OQ-51).
- **Update (G34b, 2026-12-07):** OQ-51 closed without a per-pixel product. The competitiveness results are the share of capacity and energy whose LCOE / capture rate is at or below the benchmark, that is, the distribution of the per-pixel ratio evaluated at the three capture rates, with the benchmark drawn from its range (D-48). A raster of the ratio would use a single central benchmark, would carry no interval and supports no claim, figure or table of the study. The definition of the statement is unchanged.

## D-46 Spatial LCOE with parametric uncertainty by bins (Command 12). Implementation of the author's specification, 2026-11-24

- **Statement:** the LCOE of a pixel is `((CAPEX + spur cost x distance to the grid + POI cost) x CRF(WACC, life) + fixed O&M) / (CF x 8.76)` in USD/MWh. **Units and conventions** (declared in `config/economics.yaml` and in `docs/ECONOMIC_SOURCES.md`): WACC real, after tax, in USD, as a fraction (D-44); costs in 2024 USD; solar CAPEX per kW of DC and the CF of the pipeline is DC-based (D-07, OQ-17), wind CAPEX per kW AC; CRF with the economic life of the technology. The economic parameters are active in `config/economics.yaml`, generated by `python -m gfb.economics.activate` from the proposal accepted in Commands 12a and 12a-closure (35 parameters, no OPEN).
- **Method:** one pass over the 0.01 degree rasters gives, at the central parameters of Command 11, the available area (D-16 area weights) by capacity-factor bin (0.005) and distance-to-grid bin (2 km) (`gfb.economics.joint`; it reproduces the available area of Command 11 exactly). The Monte Carlo draws the six economic parameters independently (triangular between low and high with the mode at the central value as the main result, uniform as the alternative, extending D-43 to the economic parameters) with the D-17 streams `lcoe_<distribution>` per country x technology, evaluates the LCOE of every cell and sorts the cells: the weighted median and the supply curve follow, and the percentiles are taken across the draws. The capacity is the available area times the central power density; the uncertainty of the potential stays in Command 11. The "levels" of the specification are the parameter levels of Command 11 (central) used to build the table; the 3 x 3 x 3 levels of Command 11 are not crossed with the economic draws.
- **Validation (completion criterion):** for ZAF the weighted median LCOE by bins is compared with the one by pixels for the same 200 draws; the maximum relative difference must be below 1% (the command stops otherwise).
- **Source:** none required (method); parameters as in D-44 and `docs/ECONOMIC_SOURCES.md`.
- **Update (G34a, 2026-12-07):** "35 parameters" refers to the activation of Command 12a-closure; later commands added parameters (`config/economics.yaml` holds 106 ranged parameters).

## D-47 Domestic fuel prices as the central of the SRMC. APPROVED (author, 2026-11-24)

- **Statement:** where a domestic price was read in full text it is the central of the fuel price; the high is the import-priced reference already used (the central of the regional points of IEA and NEA 2020 and WEO 2025); the low is the lowest value of the domestic source. Values (2024 USD per tonne of 6,000 kcal/kg coal or per MBtu, converted at the average exchange rate of the price year of the World Bank):
  **India coal** (Coal India modulated price of 31.05.2023, raw non-coking coal, other companies, grades G9-G13 which cover the usual power-plant range, times the 0.22% WPI revision of 01.04.2024; at the mine, **freight excluded**: the SRMC of the Indian coal units is a lower bound; the freight source, the tariff of Indian Railways, is pending): 20 / 20 / 108 USD/t.
  **China coal** (NDRC notice 303/2022: reasonable range of the medium and long-term contract price at Qinhuangdao, 5,500 kcal, VAT included, 570-770 CNY/t, central the midpoint): 86 / 102 / 117 USD/t.
  **South Africa coal** (Eskom 2025: own generation costs, which include coal with logistics, uranium, water and liquid fuels, per tonne of coal burnt, 106.18 Mt, calorific value 19.89 MJ/kg; **an upper bound of the cost of coal**, used as the central because the integrated report gives only the 2.9% rise of the coal purchase price): 41 (mine-mouth United States, AUTHOR_ASSUMPTION for the low) / 64 / 104 USD/t.
  **Russia gas** (FAS order 1213/25: regulated wholesale price band at the outlet of the trunk system by pricing belt, RUB per 1,000 m3 at 7,900 kcal/m3, without VAT, 2026-10-01 to 2029-03-01; transport excluded; low = minimum level of the cheapest belt, central = median of the maximum levels of the 56 belts; exchange rate of 2025): 1.78 / 3.06 / 9.55 USD/MBtu.
  **Brazil**: the base stays the import-priced reference of the Americas (IEA and NEA 2020) and of the United States (WEO 2025), a regional proxy and not a Brazilian domestic price; declared (L-27); the ANEEL CVU table and the CCEE documents are pending. Efficiency by GEM technology as in Command 12a-closure; the SRMC is computed by unit.
- **Source:** COAL INDIA LIMITED. Revision in modulated price with WPI indexation (31 May 2023 and 1 April 2024). Kolkata: CIL; CHINA. NDRC. Notice on further improving the coal market price formation mechanism (Fagai Jiage [2022] No. 303). Beijing, 2022; ESKOM HOLDINGS SOC LTD. Integrated report 2025 and annual financial statements 2025 (note 34); RUSSIA. FAS. Order N 1213/25 of 29 Dec. 2025; WORLD BANK. Official exchange rate, PA.NUS.FCRF.

## D-48 Two levels of competitiveness. APPROVED (author, 2026-11-24)

- **Statement:** (a) **against new-build fossil**: capacity and energy with LCOE / capture rate at or below the LCOE of the cheapest new-build fossil technology of the country (coal or gas, drawn from its range); reported, **declared not restrictive** (a new plant has not to be built to be replaced). (b) **against the existing fleet** (the restrictive level, the headline of the paper): for every operating GEM thermal unit of at least 100 MW, the SRMC of the unit; the renewable energy that can replace it is the one of the cells within the radius whose LCOE / capture rate is at or below the SRMC. Both at capture rates 1.00, 0.85 and 0.70 (D-45). The radii 25, 50, 100, 150, 200 and 300 km are an AUTHOR_ASSUMPTION (`config/settings.yaml`).
- **Details of level (b):** annual generation of a unit = capacity x the mean capacity factor of the fossil fleet of the country (Ember generation over capacity, the latest three years give the range); a unit is replaceable in energy when the available renewable energy in the radius covers that generation; greedy allocation by decreasing SRMC, the energy used leaves the stock (no double counting); the stock is aggregated in coarse cells of 0.25 degree (cell centre inside the radius) and in bins of LCOE of 2 USD/MWh; solar and wind are screened separately because they would compete for the same land; units with zero reported generation (ZAF gas) are listed and not screened.
- **Source:** none required (method).
- **Update (G34a, 2026-12-07):** units with zero reported generation are now listed (`units_zero_generation`: GEM unit id, plant, unit, fuel, capacity) in the level (b) outputs of Commands 13 and 13b. The frozen G32 outputs predate this and hold only the count; the list appears from the next run.
- **Update (G34b, 2026-12-07):** the listing of zero-generation units is confirmed by test (`tests/test_g34a_guards.py`).
- **Update (G34, 2026-12-08):** the repeat of G32 (`G32R_FIVE_20261207`) holds the `units_zero_generation` lists; no numeric value differs from the earlier G32.

## D-49 Joint uncertainty of potential, economics and benchmarks. APPROVED (author, 2026-11-24)

- **Statement:** the draws of Command 11 (usable fractions, protection scenario, water buffer, slope limit, power density, minimum CF; the same stream `parametric_mc_<distribution>`, so the same draws) are paired by index with the draws of Command 12 (`lcoe_<distribution>`) and with the draws of the benchmarks of this command (`competitiveness_<distribution>`), all independent by country x technology (D-17). The distribution of the distance to the grid inside each CF bin is fixed at the central parameters (declared approximation): `w[b, d] = J[b, d] x A_draw[b] / A_central[b]`, with `J` the joint table of the available area at the lowest minimum CF. Area of a draw in a CF bin without central support is reported (`unsupported_area_share`).
- **Validation (completion criterion):** for ZAF, 50 draws are recomputed pixel by pixel (every parameter of the draw applied to the factors of every pixel: land cover, protection, water, slope, minimum CF, LCOE) and compared with the pairing approximation; the difference of the median of the capacity of level (a) must be below 2% (the command stops otherwise).
- **Source:** none required (method).
- **Note on the criterion (Command 13, 2026-11-24):** the relative difference of the median is ill-conditioned when the median capacity is near zero (a knife-edge at capture rate 0.70 in ZAF solar, 36% of a median of tens of GW). The criterion value is therefore the relative difference when the median is at least 5% of the technical capacity, and otherwise the absolute difference as a share of the technical capacity; both are tested against 2%. Result in ZAF: 0.16% to 0.65% (solar) and below 0.4% (wind). The G32-S4 run on the rebuilt data root exceeded the tolerance in ZAF wind at capture rate 0.70 (2.73%); the rule is unchanged, see the exception of D-69.


## D-50 Going-forward cost as the benchmark of level (b). APPROVED (author, 2026-11-24)

- **Statement:** the benchmark of the existing fleet is the going-forward cost (GFC) of the unit, the cost that is avoided when it retires: GFC = SRMC + avoidable fixed O&M + sustaining (maintenance) capital expenditure, per MWh at the capacity factor of the fleet (Ember, as in D-48). The pure SRMC is the strict limit (the low benchmark) and is reported next to it. Sources (observed existing United States fleet, FERC Form 1 data analysed by Sargent & Lundy for the EIA, 2017 USD brought to 2024 USD, a proxy for the five countries, L-31): fixed O&M by technology and size tier (coal steam 28.5 / 36.8 / 44.2 USD/kW-yr; gas combined cycle 9.3 / 13.1 / 15.6; combustion turbine 4.0 / 5.3 / 6.4; gas steam 14.5 / 24.7 / 29.7; 2017 USD); sustaining CAPEX (coal: regression of EIA19, intercept 16.5-17.6 plus 0.126 per year of age plus the FGD adder of 5.7 weighted by an unknown share of units with FGD; gas combined cycle 13.6 / 15.8 / 17.4; combustion turbine 6.2 / 6.9 / 9.0; gas steam 10.8 / 16.0 / 18.9). The share of the fixed O&M that is avoidable (0.5 / 0.9 / 1.0), the age slope range and the FGD share are AUTHOR_ASSUMPTION (no source separates them). Age = reference year (2024) minus the GEM start year; units without a start year take the median age of the fleet of the country. The technology group of a gas unit follows its GEM class (unknown as combined cycle, internal combustion as combustion turbine; declared). The SRMC uses the observed variable cost of the author-supplied file where a unit is matched (CCEE for BRA, MERIT for IND: pending, `observed.py`); the modelled value is otherwise used and the status is written to the report (no silent fallback).
- **Source:** SARGENT & LUNDY. Generating unit annual capital and life extension costs analysis. Prepared for the U.S. Energy Information Administration. Chicago, 2019 (Tables ES-3 to ES-7); U.S. ENERGY INFORMATION ADMINISTRATION. Addendum on the generation cost (coal steam CAPEX equation). Washington, 2019.
- **Update (G34a, 2026-12-07):** the observed variable costs are no longer pending for Brazil: units are identified by the crosswalk of D-60, which supersedes the name matching of the section "Observed thermal costs". For India the MSEDCL file is used only to check the modelled SRMC as an upper bound (OQ-35 partial); Indian units use the modelled value.

## D-51 Break-even carbon price by thermal unit. APPROVED (author, 2026-11-24)

- **Statement:** for a unit served by the renewable energy within the radius (100 km, capture rate 0.85 for the headline), the carbon price that makes the replacement break even is `max(0, (LCOE / capture rate - GFC) / EF)` in USD/tCO2, with LCOE the mean LCOE of the energy allocated to the unit (cheapest first, greedy by decreasing GFC, stock consumed in place, no double counting; a unit is served only when the stock within the radius covers its generation) and `EF` the emission factor of the unit, `CO2 factor of the fuel x 3.6 GJ/MWh / net efficiency` (IPCC 2006, Table 2.2: coal 89.5 / 96.1 / 101.0 and gas 54.3 / 56.1 / 58.3 kg CO2/GJ of fuel, net calorific value; efficiency by GEM class and draw, as in D-47). A second variant adds the firming adder of D-52b to the renewable cost. Curve: fossil capacity replaceable in energy versus carbon price, 0-200 USD/tCO2 in steps of 5, per country and technology, P5-P95 over the joint draws.
- **Source:** INTERGOVERNMENTAL PANEL ON CLIMATE CHANGE. 2006 IPCC guidelines for national greenhouse gas inventories, v. 2, ch. 2, Table 2.2. Hayama: IGES, 2006.

## D-52 Cost of the replacement (subsidy and compensation). APPROVED (author, 2026-11-24)

- **Statement:** per served unit and aggregated by country, with the draws of D-49 paired by index and the new parameters in the stream `retirement_<distribution>`: (a) cost difference (contract-for-difference style) `max(0, LCOE / capture rate - GFC) x energy replaced`, USD/yr; (b) firming adder, USD/MWh x energy replaced, from the cost of firming of Lazard LCOE+ (2026, version 19.0): `(1 - ELCC) x Net CONE x 12 / (CF x 8.76)` by grid operator and technology (solar 25-60, wind 16-36 USD/MWh); there is no direct source for the five countries, so the range is AUTHOR_ASSUMPTION: low 0 (a system with enough flexible resources), central the median of the six operators, high the maximum; results are given with and without it; (c) compensation of the early retirement = replacement CAPEX of the technology (IEA and NEA 2020, overnight cost; BRA, CHN and IND rows, regional proxy for the rest, AUTHOR_ASSUMPTION) x (1 - age / life), life 40 years for coal and 30 for gas (IEA and NEA 2020) varied between 50% and 150% (their Section 5.3), zero beyond the life; a lump sum paid at the retirement, annualised with the CRF of the WACC and the life of the renewable of the draw when added to the annual flows (the present value adds it as is); (d) order of merit: units sorted by the cost per MWh replaced (a + b, then a + b + c); cumulative cost versus the fraction of the fossil generation replaced; (e) outputs per country and technology: annual subsidy (USD bn/yr) and present value (USD bn, renewable life, WACC of the draw) for 25, 50 and 75% of the fossil generation, renewable investment (CAPEX plus connection of the energy allocated), average cost per tCO2 avoided, and the same as a share of the GDP (World Bank WDI, NY.GDP.MKTP.CD, latest year, manifest DL-10). A share that the stock within the radius cannot reach is reported as not reachable, with the share of draws that reach it. Consistency test: the cost difference per tCO2 of a unit equals its break-even carbon price (D-51), unit test and check in every run.
- **Details:** solar and wind are screened separately (as in D-48); the allocation order (decreasing GFC) is an approximation of the merit order (L-33). Costs are in 2024 USD; the firming source is in 2026 USD (not deflated, declared).
- **Source:** LAZARD. Levelized cost of energy+ (LCOE+), v. 19.0, Cost of firming intermittency. New York, 2026; INTERNATIONAL ENERGY AGENCY; NUCLEAR ENERGY AGENCY. Projected costs of generating electricity, 2020 edition (Tables 3.2a, 3.2b, 3.3; Chapter 2; Section 5.3). Paris: OECD, 2020; WORLD BANK. World development indicators, NY.GDP.MKTP.CD.
- **Update (G34a, 2026-12-07):** the consistency check is now enforced: Command 13b stops when the largest difference exceeds 1e-6 USD/t or is not a number. The tolerance is a floating-point identity tolerance kept in the code, because `config/settings.yaml` is part of the run fingerprint of D-69. The G32 maxima were at most 2.3e-13 USD/t.
- **Update (G34b, 2026-12-07):** owner decision: the tolerance of 1e-6 USD/t implemented in the code is accepted; `config/settings.yaml` is not changed and the D-69 fingerprint stays valid.

## D-53 Figure plan and single style. APPROVED (author, 2026-11-24)

- **Statement:** all figures come from `src/gfb/figures/` (`python -m gfb.figures.make`), which reads only pipeline outputs (no number typed by hand). One style: the five countries as columns (BRA, RUS, IND, CHN, ZAF), equal-area (Albers) projection fitted to each country for display (Russia on a 0-360 longitude axis, central meridian 100 E), one colour scale per variable in every country, a perceptually uniform and colour-vision friendly sequential map (cividis) and the Okabe-Ito colours for categories, Elsevier widths (90, 140, 190 mm), 300 dpi, fonts of at least 7 pt, legend and colour bars outside the maps, a scale bar and a north arrow in a strip below each map, PNG. Each figure is also written as one PNG per country and with a CSV of its data (`figures/c13c/data`). The plan (figures, data sources, status) is in `docs/FIGURE_PLAN.md`; at most two tables in the main text (key parameters as ranges; validation). Parameters of the style are in `config/settings.yaml` (`figures`).
- **Source:** none required (method).
- **Update (G34a, 2026-12-07):** (a) F2 and F4 use the configured cividis map (F4 reversed); the F4 colours for values below 20 and above 120 USD/MWh are kept (D-73). (b) Every font size below 7 pt in the manuscript figure modules was raised to 7 pt, and the F3 logarithmic axis uses plain numbers. (c) The limit of two main-text tables is superseded by D-70 and D-75 (assumptions, technical potential, D-55 allocation and displacement). (d) The layout clauses are superseded by `docs/FIGURE_PLAN.md` (one F2 figure per country, portrait F4, scale bars inside the maps, shared compass, PNG and PDF, data in `figures/manuscript/data`). (e) The set was regenerated on 2026-12-07 into the separate run folder `figures/manuscript/run_g34a_20261207_094212` of the G32 root (36 PNG and 36 PDF; the 41 data CSVs are byte-identical to the published ones); the published set is kept. The boxes of F1 and legend positions or wording in F2, F5 and F8 were re-laid out to fit the larger text. Open: the F5 carbon-price tiers use an ordered palette that is not Okabe-Ito (OQ-52); two readability defects that predate this change (OQ-54).
- **Update (G34b, 2026-12-07):** the six carbon-price tiers of F5 are ordered classes, not categories, and use six positions of the configured sequential map (cividis; a higher price is darker), with a thin dark edge; the Okabe-Ito clause applies to unordered categories (OQ-52). In the per-country F5 maps the legend and north arrow are in a column beside the map; every F7 panel shows the values of its own axis (OQ-54). Presentation only.

## D-54 Transition-investment scenarios. APPROVED (author, 2026-11-24)

- **Statement:** (a) an annual budget B (USD per year) is spent on renewable projects; the investment cost of a project is its CAPEX plus connection (D-46) plus the firming adder of D-52b converted into investment, `firming (USD/MWh) x annual energy / CRF(WACC, life)`, all in range and in the Monte Carlo (draws paired as in D-49). (b) Order of purchase: the pairs (renewable stock, operating GEM thermal unit within 100 km) are ordered by the investment per tCO2/yr displaced (`investment per annual MWh / emission factor of the displaced unit`); a unit is displaced only up to its annual generation (Ember fleet capacity factor); the stock used leaves the stock; solar PV and onshore wind compete in the same order; the stock is aggregated in cells of 0.25 degree and bins of the investment per annual MWh; lazy greedy (the cost of a pair only rises). (c) Horizon: ten years of continuous spending at B (declared assumption); outputs at the end of the horizon: GW of solar and of wind, TWh/yr, share of the fossil generation displaced, MtCO2/yr avoided and cumulative over the horizon (a purchase of a year operates from the next year, declared: cumulative = annual x (horizon - 1) / 2), mean LCOE of the energy bought. (d) B on a continuous grid from 0 to 2% of the GDP in steps of 0.05% (GDP: World Bank WDI, latest year, manifest DL-10) and three anchors with source and manifest (DL-12): (i) current annual investment in clean energy (IEA World Energy Investment 2025; the region when the report gives no country value: BRA, Latin America and the Caribbean; the scope is declared in the table), (ii) the annualised investment of the official plan (IND: National Electricity Plan 2022-32, generation only; RUS: General Scheme until 2042, generation plus main grid, draft figure; BRA: PDE 2036 (EPE, 2027-2036), centralised and distributed generation plus transmission; ZAF: JET IP 2023-2035, generation, grid and coal decommissioning, ZAR 1.86 trillion at 15 ZAR/US$; CHN: no numeric value of the scope in a primary document, absent without proxy), (iii) the electricity investment of the 2 degrees scenario of McCollum et al. (2018), Table 1, renewables plus transmission, distribution and storage (the paper gives absolute values and no regional GDP, so a share of GDP is derived only for CHN and IND; BRA, RUS and ZAF use the region LAM, REF and MAF, declared). The anchors do not cover the same things (generation only, generation plus grid, clean energy of all kinds); the scope is carried with every value. (e) Facts for the text (`outputs/narrative_facts_<ISO>.json`) for each anchor from one pass with the central values of every parameter: GW by technology and by admin1 (GADM 4.1 level 1), LCOE range, TWh/yr, share of the fossil generation displaced, MtCO2/yr, main regions, fuel displaced (coal, gas), thermal regions displaced; the totals with P5-P95 are in `outputs/qc/investment_<ISO>.json`. (f) The subsidy results of Command 13b (D-52) pass to the Supplementary Material as a complementary metric; the break-even carbon price (D-51) stays in the main text.
- **Source:** INTERNATIONAL ENERGY AGENCY. World energy investment 2025. Paris, 2025; MCCOLLUM, D. L. et al. Energy investment needs for fulfilling the Paris Agreement and achieving the Sustainable Development Goals. Nature Energy, v. 3, p. 589-599, 2018; INDIA. Ministry of Power (PIB), 2023; RUSSIA. SO UPS, 2024; BRASIL. EPE, PDE 2036, 2026; SOUTH AFRICA. JET IP, 2022 (full references in `config/anchors.yaml`).

## D-55 Reference scenario of the main text. DECIDED BY THE AUTHOR (2026-11-25)

- **Statement:** the reference scenario of the main text is an annual investment of **1% of the GDP for 10 years** (D-54), shown with the continuous curve 0-2% of the GDP and the anchors (i)-(iii) as context (Figures 6 and 7). The sensitivity analysis (C14) and the headline numbers use this scenario.
- **Justification (from the anchors read, `docs/RESULTS_C13c.md`):** 1% of the GDP lies in the range of the investment already observed or planned for the electricity sector of the countries with a numeric anchor: IND (i) 0.83% and (ii) 0.95% of the GDP; RUS (ii) 1.04%; BRA (ii) 0.50% for generation plus transmission (the PDE 2036); CHN (i) 3.23% for clean energy of all kinds and (iii) 2.19% for the electricity of the 2 degrees scenario; IND (iii) 4.35%. McCollum et al. (2018), Table 1, give the electricity needs of the 2 degrees scenario in absolute values only (renewables plus transmission, distribution and storage, USD 2015 per year, mean 2016-2050); the share of the GDP of that source is derivable only for CHN and IND (no regional GDP in the paper or in its Supplementary Information; OQ-40), so the Paris-compatible level is not equivalent to 1% in every country: 1% is below the Paris-compatible level in CHN and IND and the anchors are shown for that reason.
- **Source:** author decision (message of 2026-11-25); anchors in `config/anchors.yaml`.

## D-56 Global sensitivity analysis (Sobol). APPROVED (author, 2026-12-03) for the design executed in G32-S4 only. Originally PROPOSED (Command 14, 2026-11-25)

- **Approval (2026-12-03, G22):** the author approves the Sobol design **as executed in run `G32S4_FIVE_20261203`** (code commit `79b8d32`, tree dirty; SALib 1.6.0; root seed 20260623; PCG64) as the **variance decomposition of the uncertainty of the outputs**. The approval does not extend to other designs, other outputs or other applications, and does not make the indices a composition of cost. The original statement below is kept unchanged. Comparison of the statement with the executed run (from `sobol_<ISO>.json`, `run_metadata.json` and `config/settings.yaml`):
  - **Matches:** the factors of (a) are sampled over the configuration ranges with triangular shape; fuel prices and the AHP weights are not sampled (b); Saltelli design without second order, evaluations = N x (k + 2) (potential: N = 512, k = 12, 7,168 evaluations in all ten pairs; displacement: k = 15, N = 128 for RUS and ZAF, 256 for BRA and CHN, 512 for IND, i.e. 2,176 / 4,352 / 8,704 evaluations), convergence by the change of ST between N/2 and N, 200 bootstrap resamples, tolerance of 0.10 on the sum of S1 (AUTHOR_ASSUMPTION); one seed per country x technology and design (recorded in the files); the displacement outputs vary solar PV and wind together (group indices) at the reference budget of 1% of the GDP; the independence of the streams was tested (max |Spearman| 0.0472, 40 streams, 5,000 draws, `passed: true`); the variance decomposition of the spatial LCOE (f) used 4,000 cells and 2,000 draws per pair.
  - **Executed factors:** potential outputs (12): power density, slope limit, water buffer, minimum CF (theta), usable fractions (aggregate), protection scenario, CAPEX, fixed O&M, WACC, lifetime, spur line, POI; outputs: available area, GW, TWh/yr, median LCOE (the area and TWh outputs were added to the GW and LCOE outputs named in the statement). Displacement outputs (15 factors): the same list **without fixed O&M**, plus firming adder, thermal efficiency, fossil fleet capacity factor and emission factor; outputs: share of fossil generation displaced, MtCO2/yr and energy purchased.
  - **Differences and cautions (carried into the approval):** (i) fixed O&M is not a factor of the displacement design; (ii) the potential design ran at N = 512 with no doubling (all pairs converged at the start); (iii) BRA displaced share: the code marks it estimable and converged in this run (sum S1 0.82, change of ST 0.047 against the criterion 0.05), whereas it was non-estimable in the earlier run `C14_FIXED_20261126_A`; the sum of S1 is checked only against its upper bound, so 0.82 passes and reflects interaction; (iv) the sums of S1 of IND onshore wind (0.885 to 0.898 for area, GW and TWh) and of RUS displacement (1.03 to 1.06) are inside the tolerance; (v) the property of (c) that the purchase pass reproduces `investment_<ISO>.json` on the pipeline draws was not re-verified in this task; (vi) the generated `RESULTS_C14.md` shows "none above 0.01" in the leading-factor cells of the median LCOE rows and omits the economic factors, while the JSON files give the indices (for example BRA solar: WACC ST 0.55, CAPEX 0.36); quote the JSON for the LCOE indices, not that column. The ten protected C14 files were only read.
  - **Reading of the results:** S1 and ST are shares of the **variance of the output under the parameter ranges**, not shares of the cost. They must not be written as the percentage composition of the LCOE (R4.4, `ADDRESSED_WITH_SCOPE_LIMITATION`; L-62).
- **Update (G34, 2026-12-08):** claim (c) of the design was checked on the outputs of the repeat of G32 (`G32R_FIVE_20261207`): fed with the 100 draws of the investment stage, the Sobol model reproduces the displaced share, the avoided CO2 and the displaced energy of `investment_<ISO>.json` at the grid budget of 1% of GDP in the five countries (largest relative difference of the percentiles 8.3e-16). The check covers those three outputs at that budget only. The five `sobol_<ISO>.json` files hold the same values as in `G32S4_FIVE_20261203`.
- **Errata (dated 2026-12-06, G31; decision Q2 of the G13 dossier; drafted in G30; no code change, no new run; the original statement below stays unchanged):**
  1. **Fossil fleet capacity factor.** The statement says every factor uses the configuration range with the triangular shape.
     The fossil fleet capacity factor is the exception: it is one quantile `u` in [0, 1] shared by all units, mapped linearly
     between the minimum and the maximum of the Ember capacity factor of the fleet over the latest three years
     (`competitiveness.ember_years`), separately for coal and gas: `CF = min + u x (max - min)`. This is a uniform distribution
     between the minimum and the maximum, with no mode; the central value of the pipeline is the midpoint (`u` = 0.5), not
     the latest year. Code: `sensitivity/model.py` (`unit_params`, `thermal_values`), `economics/competitiveness.py` (`fleet_cf`).
  2. **Complete list of outputs.** Potential design (per country x technology): available area (km2), technical capacity (GW),
     annual energy (TWh/yr), median LCOE (USD/MWh). Displacement design (reference budget, 1% of GDP for ten years): share of
     fossil generation displaced, MtCO2/yr avoided, annual renewable energy purchased (TWh), and the budget-saturation flag.
     Code: `CountryModel.potential_and_lcoe` and `CountryModel.displacement`.
  3. **Shared quantiles.** One quantile for the thermal efficiency of all units (each unit keeps its own range) and one for
     the emission factor of coal and gas, as in the statement.
  Verification status: read from code in G30; the run record `sobol_<ISO>.json` was not reopened (protected run directory).

- **Statement:** variance-based global sensitivity (Saltelli sampling, Sobol indices S1 and ST, SALib) of the headline outputs, per country: technical potential (GW) and median LCOE of the available area per technology, and, at the reference scenario of D-55 (1% of the GDP for ten years, D-54), the share of the fossil generation displaced and MtCO2/yr avoided. (a) The factors are the parameters already in range in the configuration, varied over the same ranges and with the same triangular shape (D-43, D-46) as the Monte Carlo: the usable fractions of the land-cover classes as **one aggregate factor per technology** (every class at the same quantile of its own range), power density, slope limit, water buffer, minimum capacity factor (D-41), protection scenario (categorical with the probabilities of D-31), CAPEX, fixed O&M, WACC, lifetime, connection (spur line), POI, and, for the displacement outputs, the firming adder, the thermal efficiency (one quantile for all the classes), the fossil fleet capacity factor and the emission factor (one quantile for coal and gas). (b) Fuel prices and the scale of the perturbation of the AHP weights are **not sampled**: the fuel prices enter only the short-run marginal cost (competitiveness and break-even carbon price of Commands 13 and 13b), and the AHP weights only the suitability ranking P(top 25%) of Command 10; none enters the available area, the LCOE or the purchase order of D-54, so a sampled index would be zero by the definition of the function and would add nothing. (c) The model is the same code path as the pipeline, evaluated for batches of parameter sets from the tables by bin (Command 11), the joint tables (12a) and the coarse cells (13); no raster is reprocessed; the purchase pass reproduces `investment_<ISO>.json` exactly on the pipeline draws. For the displacement outputs the two technologies move together (group sensitivity: the factor of the same name is the same quantile in solar PV and wind), because they share the thermal units and the budget; the potential and LCOE outputs are per technology. (d) N is the base sample of the design (no second order, N x (k + 2) evaluations), doubled until the largest change of ST between N/2 and N is below 0.05; the first N/2 base points of the design are a valid design of N/2; S1 and ST with 95% bootstrap intervals; the sum of S1 is checked against 1 plus a tolerance (AUTHOR_ASSUMPTION, `settings.yaml`). (e) RNG by D-17: the seed of every design comes from the stream `sobol_<output>` of the country x technology; a numerical test of the independence of the streams (rank correlation across countries, technologies and analyses) and of the same-seed pattern of the code of source A (two calls of `default_rng(42).triangular` with different parameters are perfectly rank-correlated) is run before any statement about it. (f) Variance decomposition of the spatial LCOE (R4.3): total variance of the LCOE of the cells of the joint table (area weights at the central parameters) under the economic draws, into economic parameters, location, the resource alone (CF bin), the connection alone (distance bin) and the interaction.
- **Source:** SOBOL, I. M. Global sensitivity indices for nonlinear mathematical models and their Monte Carlo estimates. Mathematics and Computers in Simulation, v. 55, p. 271-280, 2001; SALTELLI, A. et al. Variance based sensitivity analysis of model output. Design and estimator for the total sensitivity index. Computer Physics Communications, v. 181, p. 259-270, 2010; HERMAN, J.; USHER, W. SALib: an open-source Python library for sensitivity analysis. Journal of Open Source Software, v. 2, n. 9, 2017.

## D-57 Protected areas: comparable core and conservative extras. APPROVED (author, 2026-11-30). AMENDED by D-66 (author, 2026-12-01). Implementation pending: part (e) in code (`8fb84f4`, `7303205`), real run pending

- **Statement:** the same rule applies to the five countries. (a) For reporting and for the gate of D-22, the protected
  layer is split in two parts: the **comparable core** (the sites counted by the Protected Planet coverage method, which
  excludes proposed sites, sites without a reported status and UNESCO-MAB biosphere reserves, ignores points without
  area and dissolves overlaps) and the **conservative extras** (eco-sensitive zones and areas, sites only proposed,
  biosphere reserves and similar). The split is **operational and conservative**. It is not a statement about the legal
  status of a category: the October 2026 release of Protected Planet lists the Eco-Sensitive Zones and Areas and the
  Recorded Forest Areas of India as national designations, with the status under review. The composition of the core of
  India is **open** and is decided by the author after the official attribute table of the release is obtained
  (decided on 2026-12-01: D-66 amendment, OQ-41). (b) The base scenario **keeps the extras** in the exclusion (declared
  conservative choice). **Amended by D-66 (author, 2026-12-01):** proposed sites, eco-sensitive zones and areas and
  biosphere reserves that are not OECMs, as points or polygons, leave the base, which also holds no OECM; see D-66 (g)
  to (q) for what stays and for the variants. (c) The area of the extras is
  reported per country and category (km2 and share of the territory), with a sensitivity scenario without them. (d) The
  10% gate of D-22 becomes code with a test and applies to the **comparable core** against the official terrestrial
  coverage that Protected Planet publishes for the **same release** as the layer (author, 2026-11-30). The release,
  year and definition are recorded with the value. While no figure of the same release is available, the gate is
  recorded as **not evaluable**, which is not a pass. The World Bank value (ER.LND.PTLD.ZS) and national figures are
  listed for information and are not used by the gate. If the official figure counts a category that this decision
  places among the extras, the author decides how to compare before the result is used. (D-66 (h), 2026-12-01: the
  gate compares protected areas only, with the figure including OECMs reported beside it.) (D-66 (o), 2026-12-01: the
  gate is indicative; the difference against the official values read on 2026-12-01, labelled "release not declared",
  is computed and reported, and it neither fails nor blocks.) (e) China: the public data lack
  the restricted sites (L-04); the upper bound of the effect and a sensitivity that applies the official coverage as a
  uniform reduction of the available area are reported, without changing the method. A candidate source is first reported
  as a sensitivity; it replaces the public layer only if its origin (authorship, publication and method) is confirmed,
  and its effect is shown.
- **Rationale:** comparability between countries and a declared conservative exclusion.
- **Source:** UNEP-WORLD CONSERVATION MONITORING CENTRE. Calculating protected and conserved area coverage. Protected
  Planet, 2024. Available at: https://www.protectedplanet.net/en/resources/calculating-protected-area-coverage.
  Accessed: 30 nov. 2026; UNEP-WORLD CONSERVATION MONITORING CENTRE. Monthly release news: October 2026. Protected
  Planet, 2026. Available at: https://www.protectedplanet.net/en/monthly-release-news/october-2026. Accessed:
  30 nov. 2026; WORLD BANK. World development indicators, ER.LND.PTLD.ZS. Accessed: 30 nov. 2026.
- **Computation of (e) (author, 2026-11-30):** central protection scenario, available area only. Uniform
  reduction: factor (1 - o) / (1 - p), where o is the official terrestrial coverage as a fraction of the territory and
  p is the share of the national grid area covered by the public WDPA polygons, so that the public coverage is not
  counted twice. Upper bound: the missing protected area (o - p, times the national grid area) is placed on the cells
  where one km2 of protection removes the most available area, each technology separately, with protection inside a
  cell falling on available and unavailable land in equal proportion, as in the pipeline; the result without that
  assumption is reported beside it. Candidate reserve layer (Zenodo record 14875797, origin not confirmed): union with
  the public WDPA polygons. The national park layers (record 18828928) are not used. Values, sources and hashes in
  `config/china_pa.yaml`.
- **Update (G34a, 2026-12-07):** the "real run pending" status of the title is historical: the China sensitivity of part (e) was run in G32 (`outputs/g32_s1/china_pa`).

## D-58 Carbon cost in the new-build fossil benchmark. APPROVED (author, 2026-11-30). Applied in code and configuration; Command 13 level (a) not rerun

- **Statement:** the base case of level (a) uses the new-build fossil LCOE **without** the carbon cost of IEA and NEA
  2020 (USD 30/tCO2); the values with that cost are an explicit sensitivity, and both are shown. The LCOE of China from
  the WEO 2025 already include a carbon cost, which is declared. National carbon pricing mechanisms are treated in the
  Discussion, with sources. Level (b), the break-even carbon price (D-51) and the replacement cost (D-52) are unchanged.
- **Scope of the base (author, 2026-11-30):** "without the carbon cost" means without the carbon column of the IEA
  and NEA 2020 rows (Tables 3.11a, 3.11b and 3.12, p. 57; USD of 2018 per MWh: coal 32.03 in Brazil and 22.70 in
  China and India; combined cycle 10.45 in Brazil and China; open cycle 13.77 in Brazil; one value per row, the
  same at the three discount rates). The base is not free of carbon everywhere: the WEO 2025 values of China still
  include a carbon cost, which cannot be separated, and Russia and South Africa inherit it through the regional
  proxy, whose pool keeps the WEO 2025 values of China (coal 65 and gas 100 USD/MWh; the latter is the high of the
  gas proxy). The sensitivity restores the IEA and NEA 2020 carbon column (the USD 30/tCO2 implicit in that
  source); it is not a uniform carbon price. The gas of India (WEO 2025 only) is the same in both blocks. Both
  blocks use the same random draws. The sensitivity is reported with the results of Command 13 and does not enter
  the numbers registry.
- **Rationale:** level (b) and the SRMC carry no carbon price; the carbon price enters the analysis as the break-even
  result of D-51.
- **Source:** INTERNATIONAL ENERGY AGENCY; NUCLEAR ENERGY AGENCY. Projected costs of generating electricity, 2020
  edition. Paris: OECD, 2020; INTERNATIONAL ENERGY AGENCY. World energy outlook 2025. Paris: IEA, 2025.
- **Update (G34a, 2026-12-07):** the "not rerun" status of the title is historical: level (a) was rerun in G32-S4, with and without carbon, for the five countries (D-70).

## D-59 Lake double counting and siting setbacks: declared, method unchanged. APPROVED (author, 2026-11-30)

- **Statement:** the overlap between the water land-cover class and the lake buffer (L-11) and the absence of setbacks
  around settlements, airports and military areas (L-45) are declared as limitations; the method does not change.
- **Source:** none required (method).

## D-60 Identification of Brazilian thermal units for observed costs. APPROVED (author, 2026-11-30). Implemented (`config/bra_unit_crosswalk.csv`, `config/bra_observed.yaml`); no official run yet

- **Statement:** an observed variable cost is assigned to a GEM unit only through a reviewed table (GEM unit identifier,
  deck plant numbers, ANEEL code, decision and cause). Acceptance depends on the quality of the identification,
  **never on its effect on the results**. (a) Name: for every component of the row, a GEM plant name or alias equals the
  current or a former name of the assigned ANEEL record and of no other **thermal** record (type UTE, every phase and
  fuel) of the ANEEL registry. Names are compared after removing accents, case, punctuation and generic prefixes, by
  equality and not by containment; the plant name followed by a Roman numeral of the GEM unit name counts as an alias
  (declared choice). (b) Fuel: GEM, ANEEL and the deck agree (natural gas includes liquefied natural gas in the deck and
  process heat of natural gas in ANEEL, the latter recorded as a caveat). (c) Composite rows (one GEM unit, several deck
  plants): the GEM capacity sum and the deck capacity sum are **both** within 5% of the ANEEL sum and every component
  passes (a) and (b); the cost is the capacity-weighted mean. (d) A row that passes (a) and (b), and (c)
  when composite, is accepted. Distance above 2 km, capacity differing by more than 5% and commissioning year differing
  by more than one year do not eliminate a row: it is accepted with caveat and the cause is recorded. A row that fails is
  rejected with the cause. (e) A unit without an accepted row keeps the modelled cost. (f) Reported variants: base (all
  accepted rows), grade A only, grades A and B, and **N, no observed cost for any unit**. The automatic name match of
  "Observed thermal costs" (similarity, distance and 50% capacity thresholds) no longer applies to Brazil.
- **Limitation:** GEM aliases belong to the plant, so for plants with several ANEEL records the name test does not tell
  sibling records apart; the record of each unit comes from the review.
- **Rationale:** an observed cost of the wrong plant or of another fuel is worse than the modelled cost.
- **Source:** GLOBAL ENERGY MONITOR. Global integrated power tracker. Version of 9 Aug. 2026. Available at:
  https://globalenergymonitor.org/projects/global-integrated-power-tracker/. Accessed: [pending]; AGÊNCIA NACIONAL DE
  ENERGIA ELÉTRICA (Brazil). SIGA: Sistema de Informações de Geração da ANEEL. Data set of 26 Nov. 2026. Available at:
  https://dadosabertos.aneel.gov.br/dataset/siga-sistema-de-informacoes-de-geracao-da-aneel. Accessed: 26 nov. 2026;
  CÂMARA DE COMERCIALIZAÇÃO DE ENERGIA ELÉTRICA. NEWAVE deck of the November 2026 monthly operation program (CLAST.DAT,
  TERM.DAT). File supplied by the author. [URL and access date pending]. Thresholds: author's assumption.
- **Update (G34a, 2026-12-07):** the "no official run yet" status of the title is historical: the G32 run holds the Brazilian variants.

## D-61 Month of the observed Brazilian cost. APPROVED (author, 2026-11-30). Implemented: report sentence corrected (`d3f05af`), month variants in `config/bra_observed.yaml`; no official run yet

- **Statement:** the base case uses the unit variable cost of the first study year with the modifications covering the
  month of the deck (November 2026), converted as in "Observed thermal costs". The cost of the first study year without
  those modifications is a sensitivity. Observed costs act only in the retirement screen of level (b) (D-50 to D-52); the
  new-build benchmark of level (a) and the sensitivity analysis of D-56 use modelled costs. The sentence of the Command
  13c report that says otherwise is corrected.
- **Source:** the deck cited in D-60.
- **Update (G34a, 2026-12-07):** the "no official run yet" status of the title is historical: the G32 run holds the month variants.

## D-62 Capacity factor of gas units: sensitivity and upper-bound statement. APPROVED (author, 2026-11-30). Implemented (S3, 2026-12-01; `config/bra_capacity_factor.yaml`, `src/gfb/economics/ons_cf.py`), no official run

- **Statement:** the base case keeps one fleet capacity factor for every gas unit, and the share of Brazilian gas-fired
  generation that can be replaced is reported as an **upper bound** (expensive units tend to generate less; expected
  direction, not formally proven). Sensitivity, which does not replace the base: the capacity factor of each gas unit
  from the ONS hourly plant generation of 2023, matched by ANEEL code, in two declared variants: (i) rescaled so that the
  capacity-weighted mean of the units with data equals the fleet capacity factor, and (ii) as observed. A gas unit
  without ONS data, or with zero generation in 2023, is treated in this sensitivity as a unit without observed cost (N,
  D-60): it takes the modelled cost and the fleet capacity factor, **never a capacity factor of zero**; those units are
  counted and listed. The use of the fleet capacity factor for those units and the computation of the rescaled mean over
  the units with data only are **choices of this study** (author's decision, not taken from a source). The effect of the
  cost change and the effect of the capacity factor are reported separately. The year of the operational data (2023)
  differs from the year of the cost (2026), which is declared.
- **Amendment (S3b, 2026-12-01, owner's choice, reversible):** in the rescaled variant, the factor of each unit is limited
  to 1.0 after the rescaling, because a factor above one is physically impossible. The limit applies to that variant only:
  the observed variant is untouched, as are units without data, and nothing changes outside Brazil. A limited unit lowers
  the capacity-weighted mean of its fuel below the fleet factor; this is declared and not compensated. No observed factor
  of 2023 is above one: the excess comes from the scale of the rescaling. Over the range of the fleet gas factor of the
  draws (0.25 to 0.35), four of the 48 screened units are limited in some draws: Jaguatirica II, Euzébio Rocha, Parnaíba
  and Mauá 3 (the table names; in about 78%, 30%, 28% and 21% of the range, in that order). The per-run count of limited
  units and draws is stored in the retirement result (`capacity_factor_unit`).
- **Check of the unit table (S3b):** Porto de Sergipe I is in the ONS 2023 files under the code of the table (same code
  once the leading zero is dropped), with all 8,760 hours filled and zero generation in the year. No other record of the
  files names it. The table row stays as it is: the zero is a recorded generation, not a missing match, and the unit is
  listed as a zero-generation unit (N) in this sensitivity.
- **Source:** OPERADOR NACIONAL DO SISTEMA ELÉTRICO (Brazil). Geração por usina em base horária: 2023. ONS open data.
  Available at: https://dados.ons.org.br/dataset/geracao-usina-2. Accessed: 30 nov. 2026. License CC BY.
- **Update (G34a, 2026-12-07):** the "no official run" status of the title is historical: the G32 run holds the `cf_observed` and `cf_rescaled` variants.

## D-63 One protected-area release for the five countries. APPROVED (author, 2026-11-30). Implementation pending

- **Statement:** the final run uses the same monthly release of Protected Planet for the five countries, India included,
  downloaded by the author after accepting the terms, on the day the author reads the official terrestrial coverage on
  each country page; release, date, definition and file hashes are recorded. The files stay outside the repository. This
  replaces, for protected areas, the files of different releases reused under D-19 and the India extract of D-22. Where no
  official figure of that release is shown, the gate of D-22 as amended by D-57 is recorded as **not evaluable**, which
  is not a pass. If the single release cannot be obtained, the comparison between countries is declared not evaluable and
  the author decides before the final run. **Amended by D-66 (o) (author, 2026-12-01):** the gate is indicative; the
  difference against the official values read on 2026-12-01 is reported with the label "release not declared" and
  neither fails nor blocks.
- **Acquisition (owner, 2026-11-30 and 2026-12-01):** API snapshots and country zips of one release month, downloaded on
  the same UTC day (`max_gap_days` 0) and compared by `python -m gfb.acquisition.acquire verify`. Hard conditions:
  complete download; total geometric area of the matched sites within 0.5% (low 0.1%, high 1%); no geometry left
  unrepaired. Bounded exceptions: ids on one side only at most 3% of the zip sites; outlier sites at most 1% of the
  matched sites. Per-site tolerances as in `config/acquisition.yaml`; point sites as in D-65. The criterion was fixed
  after seeing the result for South Africa. Release in force: December 2026; API snapshots and zips of 2026-12-01 (UTC;
  for the zips, inferred from the file modification time). Result: China, Russia and South Africa
  `PASSED_WITH_EXCEPTIONS`; Brazil and India `NOT PASSED`, accepted by the owner with limits unchanged. The API states no
  release (inferred from the download day, OQ-45). The official coverage values of the country statistics were read on
  2026-12-01 and state no release or date (D-66, amendment). Data and manifests are not published on GitHub. Source:
  owner decisions; no external primary source.
- **Rationale:** releases of different months are not comparable between countries.
- **Source:** UNEP-WORLD CONSERVATION MONITORING CENTRE; INTERNATIONAL UNION FOR CONSERVATION OF NATURE. Protected
  Planet: the world database on protected and conserved areas. Release December 2026. Available at:
  https://www.protectedplanet.net. Accessed: 1 dec. 2026.
- **Update (G34a, 2026-12-07):** the "implementation pending" status of the title is historical: the single release is read by the code used in the G32 run.

## D-64 Owner of an observed station whose name fits two plants (India). APPROVED (author, 2026-11-30)

- **Statement:** the MSEDCL rows named "Korba" (stations KSTPS and KSTPS III) are assigned only to the GEM plant
  "Korba Super Thermal Power Station (NTPC)"; "Korba Power Thermal Power Plant (Adani)" takes no observed value. The
  rule is listed in `config/observed_owners.yaml`; a missing row or plant raises an error. India remains a validation
  bound only (L-36); no modelled value changes.
- **Rationale:** the supplied file has no owner field and the name alone fits both plants; the station code is read as
  Korba Super Thermal Power Station, operated by NTPC (author's decision, supported by the source below).
- **Source:** NTPC LIMITED. Available at: https://ntpc.co.in/korba. Accessed: 2026-11-30. The page was read manually by
  the author (automated access is blocked by a bot check, so it was not verified automatically) and confirms that Korba
  Super Thermal Power Station (KSTPS) belongs to NTPC.

## D-65 Point sites without area in the WDPA verification. APPROVED (author, 2026-12-01)

- **Statement:** a site that holds point geometry only (BRA 302, CHN 43, RUS 1,175, ZAF 0, IND 21 in the 2026-12
  round) has no polygon area to compare; its area is not applicable, never zero. Point sites are (i) kept in the id
  comparison, so a point present on one side only still counts as an id on one side only; (ii) excluded, when matched,
  from the total-area sums and the per-site area tests; sites that are points on both sides are also excluded from the
  denominator of the outlier-sites fraction, while a matched site that is a point on one side only stays in it and counts
  as an outlier; (iii) counted and reported per country in the verify report. A matched non-point site without a reported
  area is not excluded: unless it carries a geometry error, it stops the verification. No point site was present on one
  side only, and no matched site was a point on one side only, in the 2026-12 round. Downstream use is decided in D-66.
- **Rationale:** Point sites have no polygon area, so the area comparisons do not apply to them; the id comparison still
  detects a missing record, and excluding them from the area sums and from the outlier-sites denominator keeps them from
  diluting the fractions.
- **Order of decisions (disclosure):** the acceptance criterion of the comparison (Q1, D2c, 2026-11-30) was fixed after
  seeing the result for South Africa, which is therefore not an independent test of it. The point-site rule was fixed on
  2026-12-01 after seeing the attribute tables of Brazil, China and Russia and the identifier sets of Brazil, China,
  Russia and South Africa, before any comparison of those countries was run; it is not an independent test for them
  either. South Africa has no points layer and its figures do not depend on the rule.
- **Limitation:** Point sites are not checked geometrically. Their downstream treatment is that of D-66, applied by the
  reader since 2026-12-01.
- **Source:** owner decisions of 2026-12-01; no external primary source.

## D-66 Downstream use of the protected-area sites. APPROVED (author, 2026-12-01). AMENDED (author, 2026-12-01). Reader, coverage report and variants implemented (S7); rasters not rebuilt (G32)

- **Statement:** the pipeline reads the release of D-63 from the country zips, pinned by the SHA-256 recorded in the
  release marks (`manifests/wdpa_release_marks_2026-12.csv`, path relative to the data root). Reading from the zips
  changes, **for reading only**, the rule of the acquisition module that takes the Protected Planet API as the source:
  `verify` still compares the API files with the zips (D-63). (a) A point site enters only if it reports an area
  (`REP_AREA` > 0), as a geodesic circle of that area; a point site without area is excluded and counted. (b) Sites with
  status Proposed stay in the base exclusion and belong to the extras of D-57. (c) No site is filtered by its position
  against the administrative boundary; the country mask limits the effect, and sites outside the boundary are reported.
  (d) A missing country or file, or a hash mismatch, is an error. (e) Rasters derived from these data are not published;
  the article reports aggregate figures. (f) The reader uses the promoted release layout of the data root
  (`raw_new/wdpa_2026-12/`); the `ensure` command is not part of the pipeline. `ensure --check-layout` (owner decision, 2026-12-01) only checks that
  layout against the release marks (size and SHA-256 of the five zips, one release, one internal label): no network, no
  token, no download, nothing written; any difference is an error. No stage calls it.
- **Rationale:** the zips state their release, which the API does not (OQ-45), and carry more detailed geometry (India:
  45.34 million vertices against 2.29 million in the API files; OQ-46). Leaving `ensure` out keeps a later download from
  replacing the single release of D-63.
- **Limitation:** the circle of (a) stands for a site whose boundary is not given. On the 6 GB machine of this study,
  reading the India zip peaked at 1,105 MiB of working set and 1,421 MiB of committed memory (76 s), and reading plus
  rasterizing it on the national grid at 2,041 MiB and 3,260 MiB (172 s in all); the other four countries were read
  with at most 408 MiB of working set and 497 MiB of committed memory and were not rasterized in that run (measured on
  2026-12-01).
- **Implementation (2026-12-01):** reader `gfb.io.wdpa`, rules in `config/wdpa.yaml`, applied to the base; it accepts
  the variants of (q) by parameter. A status, site type or biosphere-reserve or eco-sensitive designation that no rule
  names is an error. A feature that more than one rule leaves out is counted under the first one (status, biosphere
  reserve or OECM, India designation, point). **Coverage report and indicative gate (step S7, 2026-12-01):**
  `python -m gfb.criteria.run --protected-coverage <dir>` reads the pinned zips only and reports, for the base and for
  each variant of (q) that applies to the country, the share of the land area inside the national boundary covered
  by the sites (a one-pass boolean burn at 0.01 degree, geodesic cell areas; not the fine rasters of the pipeline),
  with the change against the base in percentage points. Variants are reported only and are never the base. The gate
  of (o) compares the base with the official **land** values of the table above (the marine column is kept in
  `config/protected_coverage.yaml` for reference only, because the gate compares a terrestrial raster), carries the
  label "release not declared", shows the figure with OECMs beside it, and never fails or blocks. The China high
  level (about 18%, OQ-42) is blocked: the configuration rejects a value for it, and it is not run. Official values
  are a single reading per country, so low = central = high (owner decision, 2026-12-01; the China high level stays
  blocked, OQ-42 closed as declared absent, L-54). The permissive level of India stays under the rule of D-31 and is
  0.00% by the data (190,180 of 190,188 features "Not Reported"); it is declared as a limit of the source (owner
  decision, 2026-12-01; OQ-47, L-53). The settings keys `observed_dir` and `observed_capacity_tolerance` are
  unused and are left unchanged (L-55). **For G32:** the protected-area
  rasters on disk still come from the previous loader, and `potential/tables.py` and `economics/joint.py` read them
  without checking the inputs record (`*.inputs.json`); the rasters must be rebuilt and those two readers made to
  check the record before any official figure is taken from them. The circle of (a) has 360 vertices, with the radius solved so that its geodesic area
  equals the reported one, is split at +/-180 degrees, and a circle reaching a pole is an error [choice]. A site is
  reported as outside the boundary when none of its features, as read, intersects the boundary. The criteria stage
  records beside each protected-area raster the release, the zip hash, the rules and the grid, and rebuilds the raster
  when they differ. The rasters on disk have not been rebuilt, and no official run has used this reader.
  **Single-release check (step S9, 2026-12-01):** `gfb.io.wdpa.check_single_release` requires, in the release marks,
  the five countries of `config/wdpa.yaml` and no other, the same release label (`2026-12`) and the same label stated
  inside the zips (`Dec2026`) in every row, and every zip matching its recorded size and SHA-256; any difference is an
  error (D-63). Read-only run on the promoted release: the five rows agree, and each zip equals the hash of the record
  made at promotion (4.3 s, 99 MiB peak working set). A test keeps the official coverage values of the table above
  equal to `config/protected_coverage.yaml`. The check does not change the verify status of any country.
- **Source:** owner decisions of 2026-12-01; no external primary source. UNEP-WORLD CONSERVATION MONITORING CENTRE.
  Calculating protected area and OECM coverage. Protected Planet, 2024. Page dated 25 October 2024. Available at:
  https://www.protectedplanet.net/en/resources/calculating-protected-area-coverage. Accessed: 1 dec. 2026 (read for
  the amendment below, not for the original statement).
- **Amendment (author, 2026-12-01).** The statement above is kept as approved and is read with this amendment, which
  applies to the five countries. [page] marks what the coverage-method page says; [choice] marks a choice of this study.
  - (g) **Status.** Proposed and Not Reported sites leave the base exclusion in every country [page: both are excluded
    from coverage; choice: the same filter on the base]. The base counts Designated, Established and Inscribed sites
    [choice: the page names no counted status]; release 2026-12 holds no status other than these and Proposed. This
    **reverses** (b) and the earlier answer to OQ-44, by which Proposed sites stayed in the base exclusion as extras,
    and amends D-57 (b). A variant includes the Proposed sites [choice].
  - (h) **Protected areas and OECMs.** The base mask holds protected areas only [choice]; protected areas with OECMs is
    a variant [choice]. The gate of D-22, as amended by D-57 (d), compares protected areas only with the official
    terrestrial protected-area cover, and the figure with OECMs is reported beside it [page: the two are calculated
    separately and a combined figure is also given; choice: gate on protected areas only]. The gate is indicative (o).
  - (i) **UNESCO-MAB.** A biosphere-reserve point that is not an OECM is outside the base [page: biosphere reserves not
    reported as OECMs are excluded from coverage]; a variant adds its circle [choice]. A biosphere-reserve polygon
    recorded as an OECM follows the OECM rule of (h): outside the base, inside the variant with OECMs [choice; page:
    biosphere reserves reported as OECMs are included in coverage]. Biosphere-reserve polygons that are protected areas
    are not changed by this amendment: they stay in the base as extras under D-57 (b) [choice; page: excluded]
    (replaced on the same day by (p)).
  - (j) **Points.** A point with `REP_AREA` > 0 enters as a geodesic circle of that area, except as stated in (i)
    [page: points are buffered with the reported area; choice: geodesic circle]. A point without area is excluded and
    counted [page: excluded]. OECM points follow (h). There is no area ceiling [choice; the page states none].
  - (k) **Point areas of Brazil.** Points with a suspect reported area stay protected areas with the published area.
    Nothing is downloaded and the national register of conservation units (CNUC) is not consulted [choice]. The
    indications that hectares were recorded as km2 are neither confirmed nor corrected (L-48). A sensitivity variant
    without the circles of the points of Brazil is reported only and is never the base [choice].
  - (l) **India.** The base holds the protected areas that are not Proposed, without the eco-sensitive zones and areas
    [choice; the page names neither eco-sensitive nor forest-law categories]; leaving out the eco-sensitive zones and
    areas also amends D-57 (b). Forest-law categories stay in the base; a variant removes them [choice]. The
    designations "Protected" and "Protected Area" count as other national protected areas [choice] (L-51). The groups
    of designations are in OQ-41.
  - (m) **Variants.** With Proposed sites (g); with OECMs (h); with the circles of the biosphere-reserve points (i);
    without the circles of the points of Brazil (k); India without the forest-law categories (l). None is the base.
    D-57 (c) otherwise stands; this amendment defines no variant that adds the eco-sensitive zones and areas back.
    (The list of variants is replaced on the same day by (q).)
  - (n) **Order of decisions (disclosure).** The amendment was fixed on 2026-12-01 after the official coverage values
    below and sums of the reported point areas had been read. It is not an independent test against those values (L-52).
- **Official coverage values (read on 2026-12-01 at 14:25).** Country statistics of the Protected Planet API, percent of
  the land and of the marine area covered by protected areas:

  | Country | Land (%) | Marine (%) |
  |---|---|---|
  | BRA | 41.23 | 27.89 |
  | CHN | 15.58 | 4.82 |
  | IND | 19.81 (20.85 with OECMs) | 0.15 (0.59 with OECMs) |
  | RUS | 11.46 | 2.21 |
  | ZAF | 9.79 | 15.43 |

  The API statistics state no release or date; their use in the gate is set by (o). Site counts disagree between the
  sources for South Africa and Russia (L-50). Source: UNEP-WORLD CONSERVATION MONITORING CENTRE. Protected Planet API:
  country statistics. Accessed: 1 dec. 2026.
- **Second amendment (author, 2026-12-01).** It applies to the five countries and, where it differs from the text above,
  it prevails.
  - (o) **Gate.** The gate of D-22, as amended by D-57 (d) and D-63, is indicative [choice]. The difference against the
    official values of the table above, read on 2026-12-01 and labelled "release not declared", is computed and
    reported; it neither fails nor blocks.
  - (p) **UNESCO-MAB, any geometry.** A biosphere reserve that is not an OECM is outside the base, whether it is a point
    or a polygon [page: biosphere reserves not reported as OECMs are excluded from coverage; choice: the same rule on
    the base]. This replaces the last sentence of (i) and amends D-57 (b). The reader (step L5) counts and reports how
    many polygons this affects.
  - (q) **Variants**, reported only and never the base: with the Proposed sites; India with the eco-sensitive zones and
    areas; protected areas with OECMs; without the circles of the points of Brazil; with the circles of the
    biosphere-reserve points that are not OECMs; India without the forest-law categories. This list replaces that of (m).
- **Update (G34a, 2026-12-07):** the "rasters not rebuilt" status of the title is historical: the rasters were rebuilt in the G32 run.

## Observed thermal costs (Command 13c, item 1)

- **BRA:** the NEWAVE deck of the CCEE supplied by the author (November 2026 PMO, `CLAST.DAT`: unit variable cost, R$/MWh, first study year with the modifications covering the month of the deck) replaces the modelled SRMC where a plant is matched to a GEM unit by name (the 12-character names of NEWAVE are compared with the prefix of the GEM name at a word boundary; the capacity of the plant from `TERM.DAT` must be within 50% of the GEM plant; AUTHOR_ASSUMPTION thresholds in `settings.yaml`). R$ are converted with the World Bank official exchange rate of the latest year (2025) and brought to 2024 USD with the US CPI (FRED); the deck of November 2026 is read at the 2025 price level (declared). OQ-34 closed.
- **IND:** the file supplied (`mahagenco_mod_stack.pdf`) is the monthly power purchase of MSEDCL (Mahavitaran) for March 2026, energy and cost by generating station, **not** a merit order despatch stack and **not** a variable cost: the implied average cost (Rs crore x 10 / MU) includes fixed charges and is an **upper bound** of the variable cost. It is used only to validate the modelled SRMC as a bound (units matched, ratio, share below the bound); one state (L-36). Page 1 of the PDF has no text layer and was transcribed (verified against the printed totals of each block). OQ-35 partial: the real merit order despatch stack of the Mahagenco (energy charge by station) is still needed.
- **Update (G34a, 2026-12-07):** the Brazilian name matching described above is superseded by the crosswalk of D-60.

## Lifetime, connection and fossil benchmarks (Command 12a-closure): author decisions of 2026-11-24

- **Fixed O&M (OQ-29):** the wide wind range (minimum and maximum of the IRENA table) is accepted as PARTIAL; the Monte Carlo of Command 12 covers it.
- **Capital cost of Russia and South Africa (proxy):** the regions Eurasia and Africa of IRENA (2025) are accepted as proxies (L-24).
- **Lifetime:** min / median / max of one value per source (IRENA, IEA and NEA, WEO 2025, LBNL): solar 25 / 25 / 35 years, wind 25 / 25 / 29.6 years (PROPOSED, 4 sources).

## Adopted by the author (2026-11-24)

Slope limits (solar 1.72/6.43/16.7 deg; wind 8.5/13.15/19 deg), power density (solar 36.1/48/72.9 MWdc/km2; wind 2.8/3.5/5 MW/km2),
water buffer 0/0.5/1 km on lakes, protection buffer 0/0/2 km, and the median AHP matrices (solar CR 0.0016; wind CR 0.0078;
`config/ahp/*.yaml`, with n per criterion and P10-P90). Wind AHP grid criterion with n = 2 accepted (L-19); update if Watson and
Hudson (2015) is supplied.

---

## Conventions fixed at bootstrap (not decisions D-xx)

- Grid resolution: 0.01 degree. Longitude convention: -180 to 180 for all countries except RUS (0-360).
- Parameters: `{low, central, high, unit, source_abnt, notes}`; single-valued parameters are
  rejected at validation (implemented in Command 5).
- Headline results: median and P5-P95.

## D-67 Organization of the G32 full run: sessions, data root, line endings, memory gate. APPROVED (author, 2026-12-01)

- **Statement:** (a) `src/gfb/figures/tables.py` keeps its line endings; no code change is made for them, and the manifest of the
  scientific freeze (C16) is computed from a clean checkout of the frozen commit. (b) The G32 full run is split into sessions S0 to S5
  as written in the G32 plan (section 8); the order of the queue is G32-S0 to S5, then a reconciliation of the numbers (G32b), then the
  presentation items that read only the outputs, then the C15 items, then the pre-freeze items. Between G32 and the freeze, only
  documents, figures and extractions from the outputs may change; a change of pipeline code obliges a repeat of G32 (classification of
  the plan, section 9). (c) The run uses a new data root, created as a new folder inside the GFB data directory and filled only with
  copies (never moved, never overwritten), each file checked by SHA-256 and listed in a manifest with relative paths. The harmonization
  (C7) is not rerun; the inputs of each country are copied by the session that reads them, and the derived outputs of the previous round
  are never copied, so that every derived raster and table is rebuilt in the new root. (d) For the S0 pilot the owner authorized a
  free-memory gate between 0.8 GB and 1.45 GB, in place of the 1.2 GB of the plan.
- **Rationale:** one frozen commit and one new root keep the historical outputs untouched and make the round comparable with them;
  copying only inputs keeps the new outputs independent of the old ones. The free memory of the machine (5.9 GB in total, with the
  editor open) varies between 0.5 GB and 2.2 GB within minutes, so the gate of the pilot had to be relaxed to measure the peak of a country.
- **Line endings observed in S0:** 29 tracked files have CRLF in the working tree and LF in a clean checkout (the repository attribute
  is `eol=lf`); the difference is of line endings only in all of them. One is hashed by the sensitivity run (`config/economics.yaml`).
  The run metadata of S0 records both hash sets, and the check of the hashes at the end of the sensitivity run compares the hashes of the
  tree the run executes from. `src/gfb/figures/tables.py` is committed with CRLF, so its two hashes coincide.
- **Choice of the assistant, reversible:** the layout of the new root (S0 holds the five WDPA zips, the release marks and the five
  harmonization reports; nothing else) and the decision not to rerun C7 follow the most conservative reading of (c).
- **Source:** owner decisions of 2026-12-01; no external primary source.
- **Addendum (2026-12-01, buffer cost; owner decisions):** (e) the RUS pilot was cancelled by the owner; the peak memory of RUS and IND
  is measured by the wrapper in the first session that rasterizes those countries (S1), `by_country` of the memory gate stays empty until
  then (defaults 1.0 / 1.2 / 1.5 GB), and afterwards the rule is: required free memory = peak working set + 0.30 GB (central), peak working
  set (low), peak commit + 0.30 GB (high), in a config-only commit. (f) The round runs from the working tree; the sensitivity-run hash check
  compares with the working-tree hashes, both sets being in the run metadata. (g) The cost of the 2 km buffer was profiled: the hypothesis
  of a slow vector buffer is refuted; 97% to 99% of the time is in the raster dilation (elliptical element, 2 km at one tenth of the cell),
  18.8 s per 100-row strip in South Africa and 210.8 s in Russia near latitude 55 N. The time limit of the session did not allow a
  validated replacement, so the code is unchanged and the restrictive scenario is declared not computed for Russia (L-57). The proposal for
  later, not implemented: the exact distance transform of the complement in column blocks with a halo of the element width (same
  inequality as the element, so the result should be identical; acceptance: maximum absolute difference per cell 0.01 and difference of the
  total area 0.1%, against the current method on South Africa and a Russian strip). `src/gfb/criteria/fine.py` is not in the C14 hash list.
- **Addendum (2026-12-02, G32-S1; owner decisions of 2026-12-01):** (h) Russia is run without the restrictive scenario (L-57) through a new
  per-country switch, `config/restrictive_skip.yaml` (not one of the ten hashed files); a skipped country gets no buffer raster, its potential
  tables keep the restrictive slice undefined (NaN), the Monte Carlo summary ignores undefined draws and reports `n_valid`, and every output
  says "not computed (L-57)". The economics paths that pair the draws by index (`competitiveness`, `retirement`, `investment`)
  and `economics.joint` with the raw option are adapted (owner decision, 2026-12-01; see (n)). (i) The sessions of the round may run with at least 0.6 GB of free memory
  (script-only override of the gate; the gate log records the required value). (j) Peaks measured by the wrapper in S1, largest over the
  stages: RUS working set 2,619 MiB and commit 4,034 MiB (prepare without the buffer: 4,558 s); IND working set 2,760 MiB and commit
  3,379 MiB (prepare with the buffer: 1,000 s); `by_country` of the memory gate set by rule A in a config-only commit. (k) S1 passed for RUS,
  ZAF and CHN: the sites read equal those of the S7 coverage report (RUS 8,551, ZAF 1,785, CHN 119) and the coverage rows are identical.
  (l) **China table against the earlier report (owner decision, 2026-12-01).** The S8b table of G32 differs from that of G15L by about -0.1%
  (solar 535,533 against 536,120 km2; wind 2,637,530 against 2,640,651 km2). Accepted. The G15L numbers are superseded by those of G32 and stay as a
  limitation of the history; cause, hypothesis not verified: the new reader or the 2026-12 release.
  (m) **Percentiles of Russia (owner decision, 2026-12-01).** Every Russian percentile that depends on the protection scenario is conditional on the
  permissive and central scenarios (the draws that picked the restrictive one are undefined, L-57); the result files carry `n_valid` and `n_draws`
  (Monte Carlo of the potential) or `n_draws_defined` and `n_draws_total` with the note "not computed (L-57)" (economics).
  (n) **Economics without the restrictive scenario.** For a skipped country the draws with the restrictive scenario are dropped, with the same index in
  every paired array (parameters, economics, benchmarks, retirement), before anything is computed; no value is substituted. The Russian level (b),
  retirement and investment results are computed from the remaining draws, and stop with an error if fewer than `competitiveness.n_draws_units`
  remain. `economics.joint` with the raw option fills the restrictive column with NaN and logs "not computed (L-57)"; the D-49 validation (South
  Africa only) refuses a skipped country. `potential/numbers.py` (hashed, unchanged) skips undefined values, which a synthetic test confirms, so
  no NaN reaches `manuscript_numbers.json`. Open for G32-S4: `sensitivity/model.py` (hashed) draws the restrictive scenario too; the Sobol run for
  Russia has no value for it (OQ-49).
  (o) **Counts of sites against G15E (owner decision, 2026-12-01).** `wdpa_read.json` equals the zip verification of G15D3 in every country: sites
  8,854 (RUS), 1,785 (ZAF), 149 (CHN), 193,932 (IND); polygons and points equal those of the verified zip (CHN 106 and 43; RUS 7,683 and 1,175; IND
  193,911 and 21; ZAF 1,785 and 0). The sites kept after the exclusions are those of the S7 report (8,551; 1,785; 119; 190,188). G32-S1 closed.
  (p) **Russia out of the Sobol analysis (owner decision, 2026-12-02; OQ-49 option B).** The C14 Sobol run covers Brazil, India, China and South Africa (`--countries BRA,IND,CHN,ZAF`); Russia is not run because its restrictive protection class has no value (L-57). No hashed file changes: the country list is a command-line parameter, and the C14 report states a partial run with Russia missing. Limitation L-58.
  (p2) **Russia reopened for the restrictive scenario and the Sobol analysis (owner decision, 2026-12-02, G32-S4; supersedes the Sobol part of (h) and (p), which stay as history).** The restrictive buffer of Russia was built (`criteria.run --countries RUS --protected restrictive --no-maps`: 3 h 23 min measured for 41 strips, against the estimate of at least 2.4 h in L-57, no faster method used) and `config/restrictive_skip.yaml` (not a hashed file) now lists no country. The Russian tables were rebuilt (`potential.tables`, 15 min): the restrictive slice is finite and the available area decreases from permissive to central to restrictive in both technologies, with the same array shapes as South Africa. `economics.joint` (central and `--full`, about 12 min each) reproduced the previous Russian `joint`, `joint_full` and `cells` files byte for byte, as expected because they do not depend on the restrictive slice; a verified copy of the previous tables, joint and cells is kept outside the repository. A new Sobol run, `G32S4_FIVE_20261203` (`--countries BRA,IND,CHN,RUS,ZAF`, seed 20260623, SALib 1.6.0, NumPy 2.4.6, Python 3.11.9, 2 h 55 min, new output directory), covers the five countries with the three protection levels at probability 1/3. The ten hashed files equal those recorded by the four-country run `20261202T200709Z_15712`, which is preserved untouched. BRA, IND, CHN and ZAF of the new run equal that run exactly (maximum absolute difference 0 over 1,558 numeric leaves per country); the five countries have the same structure, the same factor list per technology, no non-finite value, and every output converged and is estimable. `report14.py` ran unchanged on the new run directory ("complete country files present"). The working tree is dirty in both runs (`git_dirty` true). **Open:** the other Russian results computed while the restrictive scenario was skipped (Monte Carlo, LCOE, competitiveness, investment, retirement, narrative facts) are not aligned with the new tables until they are rebuilt; the owner decides whether and when (OQ-49).
  (q) **G32-S2 (owner decisions of 2026-12-02).** BRA and IND ran in their own processes with a memory floor of 0.6 GB, applied only by a script outside the repository (the gate log of the run records the required value); the lowest free memory read during a stage is reported by the wrapper. BRA: 1,666 s prepare, 343 s criteria, 88 s coverage; working set at most 1,402 MiB, commit at most 1,651 MiB; `by_country` of BRA set by rule A (low 1.37, central 1.67, high 1.92 GB) in a config-only commit. IND kept its S1 values (its S2 peaks, 1,425 MiB working set and 1,625 MiB commit in criteria, are below them; its prepare was not rebuilt, the rasters of S1 are kept). The native terrain stage of IND (D-35) needs the nine DEM tiles of the registry and the harmonization products `_slope_from_dem*` and `_dem_block_group*`; they were copied into the new data root (sha256 checked against the registry, no download) after two failed attempts. Counts equal the expected ones: BRA 4,044 polygons and 302 points read (295 with area), 4,113 sites kept, 14 outside the boundary; IND 193,932 read, 190,188 kept, 53 outside the boundary, permissive 0.00% (L-53). Coverage: BRA 41.02% base, 9.66% permissive; IND 17.17% base, 0.00% permissive.

## D-68 Ceiling of 1.5 GB on the memory gate of the country stages (G32-S3). APPROVED (author, 2026-12-02)

- **Statement:** For the G32-S3 run the free-memory gate of `config/memory_gate.yaml` (`by_country`) is capped at 1.5 GB: RUS 1.50 / 1.50 / 1.50,
  IND 1.50 / 1.50 / 1.50 and BRA 1.37 / 1.50 / 1.50 (low / central / high). The values of rule A (D-67 (q)) were RUS 2.56 / 2.86 / 4.24,
  IND 2.70 / 3.00 / 3.60 and BRA 1.37 / 1.67 / 1.92. Low is raised for RUS and IND only because the file needs 0 < low <= central <= high.
- **Rationale:** the first S3 run stopped twice at `RUS_tables` (`tables_solar_pv`) with 2.48 and 2.10 GB free against the 2.86 GB gate, on a
  machine with 5.9 GB. The author accepted the risk of a lower floor.
- **Risk (declared):** the measured peaks of RUS (working set 2,619 MiB, commit 4,034 MiB) and IND (2,760 MiB; 3,379 MiB) are above the new floor; a
  stage can run out of memory after it starts. The stages that start with less free memory than rule A asks are those with a `required_gb` of 1.50 in
  `<outputs>/qc/memory_gate.jsonl`. The measured peaks and the rule A formula are not changed.
- **Source:** owner decision of 2026-12-02; D-67 (q) for rule A and the measured peaks. No external source (an engineering choice).- **Amendment (b) (owner decision, 2026-12-02): ceiling of 1.0 GB.** With the 1.5 GB ceiling (a), `RUS_joint` stopped on 2026-12-02 with 0.96 GB and then 1.27 GB free
  against the 1.50 GB gate, although the stage itself peaks at 128 MiB of working set and 286 MiB of commit; the free memory of the 5.9 GB machine
  fell under 1.5 GB while the VS Code session was open. Every gate value above 1.0 GB is lowered to 1.0 GB: RUS, IND and BRA 1.00 / 1.00 / 1.00 in
  `by_country`, and `min_free_gb` (ZAF and CHN) 1.0 / 1.0 / 1.0 (was 1.0 / 1.2 / 1.5). The gate is per country, not per stage, so it also applies to
  `potential.tables`; the risk declared in (a) holds: a stage can run out of memory after it starts. `RUS_tables` ran to its end with a peak of 849 MiB of
  working set and 1,074 MiB of commit under the 1.5 GB gate. Source: owner decision of 2026-12-02; an engineering choice, no external source.
- **Amendment (c) (owner decision, 2026-12-07): 0.4 GB for the G32 repeat.** For the run `G32R_FIVE_20261207`, executed in parallel with another heavy run on the
  same machine, every gate value (`min_free_gb` and `by_country`) is 0.4 / 0.4 / 0.4 GB, and the wait gate of the run driver is 0.4 GB. The change was made after
  the input copy and during the first stage of `RUS_prepare` (one stage had run under the 1.0 GB gate); that step was restarted. The risk declared in (a) is
  larger: a stage can page heavily or run out of memory after it starts. The gate only decides whether a stage starts and enters no calculation. The code
  manifest of the run was recorded again, `config/memory_gate.yaml` being the only difference. Source: owner decision of 2026-12-07; an engineering choice,
  no external source.

## D-69 Author-approved exception to the D-49 validation: ZAF wind, capture rate 0.70, G32-S4 only. APPROVED (author, 2026-12-03)

- **Statement:** the D-49 rule is unchanged: the criterion value of the pairing approximation against the full recomputation must be below 2% (relative difference of the median capacity when that median is at least 5% of the median technical capacity; otherwise the absolute difference as a share of the technical capacity). In the G32-S4 run of `competitiveness --level a` (2026-12-03) the criterion value of **ZAF, onshore wind, capture rate 0.70** was **2.725793627342706%** (median of the full recomputation 82.205 GW, of the pairing 79.965 GW, median technical capacity 1,464.3 GW), **0.73 percentage points over the tolerance**; the run stopped with exit 1 and wrote no RNG manifest. The other five cases (ZAF solar at the three capture rates, ZAF wind at 1.00 and 0.85) were below 2%. The author accepted this one case, for G32-S4, as an exception. The result is recorded as `ACCEPTED_WITH_AUTHOR_APPROVED_DEVIATION`; it is **not** a PASS and **not** full compliance with D-49, and the original validation stays recorded as not met (`passed: false`).
- **Rationale (author):** the deviation is small in absolute terms (about 2.2 GW of 1,464 GW technical capacity, 0.15% of it, by the absolute measure), the case sits close to the threshold where capacity at capture rate 0.70 turns on (a knife-edge, as in the note of D-49), and the raw results are kept unchanged. The relative criterion is not replaced by the absolute one and the tolerance is not changed.
- **Mechanism (code, no change to any calculation):** `competitiveness --d49-exception config/d49_exception_g32s4.yaml`. Without the option every D-49 violation stops the run, as before. With it the exception applies only if (i) the country, technology and capture rate are those of the record, and they are the only case over the tolerance; (ii) the tolerance equals the recorded 0.02; (iii) the criterion value is not above the exact value recorded (0.02725793627342706); (iv) the fingerprint of the run equals the recorded one (root seed, number of draws, validation draws, capture rates, benchmark ranges, SHA-256 of `settings.yaml`, `parameters.yaml`, `economics.yaml` and of the ZAF wind tables, full stock and cells) and the three medians of the case agree within 1e-9 relative. Any other violation, a higher value or a changed fingerprint stops the run. The result JSON keeps the raw validation values, `d49_status` and, for the case, the `d49_exception` block (raw value, tolerance, excess, ceiling, file hash); the RNG manifest keeps the section `d49_validation` with the same data, and is written only when every case is PASS or accepted by the record.
- **Limitations (declared):** this is not a validation. The exception is not generalized: not to other countries, technologies, capture rates or later runs (a later run needs its own decision). The broader question of how stable the D-49 criterion is when the inputs are rebuilt (wind in ZAF was below 0.4% in the 2026-11-24 run) is OQ-50. The unvalidated first level (a) results of 2026-12-03 are archived untouched as `competitiveness_level_a_unvalidated_20261203` (SHA-256 in the record beside it) and are not official.
- **Source:** owner decision of 2026-12-03; an engineering and validation choice, no external source. D-49 for the rule.
- **Update (G34b, 2026-12-07):** owner decision, 2026-12-07 ("autorizado aplicar D-69 anova G32"): the exception also applies to the repeat of G32 (run `G32R_FIVE_20261207`). Its conditions are unchanged and enforced by the code: ZAF onshore wind, capture 0.70, tolerance 0.02, criterion value not above the recorded one, same run fingerprint and medians. The validation is still recorded as not met, and no other run is covered.

## D-70 Manuscript benchmark, table roles and handling of the G32-S5 reconciliation. APPROVED (author, 2026-12-03)

- **Statement:** (1) The manuscript quotes `competitive_a` as level (a) **without carbon** (D-58); `level_a_with_carbon` appears only as a complementary supplementary table (country, technology, benchmark, carbon inclusion, source, run id) and has no keys of its own in `manuscript_numbers.json`. (2) Table 1 is the table of methodological and techno-economic assumptions; Table 2 is the technical potential, printed with the values at the exact capacity-factor thresholds (theta 0.1115 solar high, 0.162 wind low, 0.301 wind high) taken from `manuscript_numbers.json` (`min_cf.<level>.potential_gw`), not at the nearest evaluated curve point (which overstates them by 0.16% to 2.11%). (3) The Brazilian level (b) technical potential in G32 (solar 64 (56-77)%, wind 54 (36-66)%) is lower than in G15E (solar 69 (61-85)%, wind 67 (56-77)%); the reduction of the available area explains the direction qualitatively, and the magnitude is not decomposed by factor. (4) The count of units limited to 1.0 per draw (D11/A8) is `DEFERRED_TO_G32B`, not resolved. (5) The earlier editorial remark that F2 lacked P(top25%) for BRA and ZAF is superseded: the raster exists for all ten country-technology pairs.
- **Rationale (author):** D-58 removed the carbon price from the base benchmark, so the base result must not mix both definitions; the supplementary table preserves the with-carbon variant without changing the generator; the exact-theta values are the ones the text states; isolating the BRA magnitude would need a counterfactual run on the old rasters, which is out of scope.
- **Mechanism:** no code change. `potential/numbers.py` and the ten protected C14 files are unchanged. The five composed competitiveness files (level (a), level (a) with carbon, level (b)) live in `outputs/qc/competitiveness_s5_composite/` of the G32 data root with `composite_manifest.json`; the canonical level (b) files and the level (a) files are unchanged. The D-49 exception of D-69 still applies to ZAF wind at capture 0.70 only.
- **Limitations (declared):** no quantitative decomposition of the BRA difference (L-60); no claim that D11/A8 is resolved.
- **Amendment (G32b, 2026-12-03, D11/A8 resolved technically):** `retirement_BRA.json` (`capacity_factor.variants.cf_rescaled.capacity_factor_unit`, 100 draws) lists the same four units limited to 1.0 of the 26 gas units with an observed factor (48 screened): draws limited, solar / wind: Jaguatirica II 83 / 77, Euzébio Rocha 36 / 29, Parnaíba 34 / 29, Mauá 3 21 / 23. The D-62 figures (78%, 30%, 28%, 21%) are shares of the fleet-factor range (1,001-point grid), a different denominator from draws; the draw counts are within 1.4 binomial standard deviations of them, so the difference is sampling and no divergence remains. The observed variant limits none. D-62 is unchanged.
- **Source:** owner decision of 2026-12-03; an editorial and engineering choice, no external source. D-58, D-49, D-69 for the rules.
- **Update (G34b, 2026-12-07):** the composite is now an automated step (D-14); the manual composition described here applies to the frozen G32 outputs only.

## D-71 Harmonized 2023 comparison with Ember (R2.2, G23). APPROVED (author, 2026-12-03)

- **Statement:** (1) The national comparison of the potential with demand, generation and capacity uses the Ember yearly electricity file as the harmonized base, year 2023, for the five countries (solar, wind, total); the Ember demand is used as published (generation + net imports), not recomputed. (2) The 2023 demand and capacity are fixed denominators; only the percentiles of the potential (P5, P50, P95 at the exact central theta, D-70) are propagated, and the result is called a percentile interval conditional on the fixed denominator, never a joint confidence interval; no uncertainty is attributed to Ember. (3) The solar potential/capacity ratio is DC technical potential / AC installed capacity, indicative only, with no conversion factor (L-63); wind is checked separately (Ember wind includes offshore, the model is onshore only). (4) GEM operating capacity and the model `sanity.installed_gw` (reference year 2025) are shown as complementary figures and divergences are reported, never reconciled or chosen.
- **Rationale (author):** R2.2 asks for a common-year national table with demand, generation and capacity and a source per cell; Ember is the only open source covering all five countries in 2023 without new acquisition; an invented DC/AC factor or an invented Ember interval would add precision the sources do not have.
- **Mechanism:** no code change; temporary builder outside the repository; output `outputs/g23_harmonized_2023/` of the GFB data root (long table, ratios, JSON, README, SHA-256 manifest); inputs unchanged and hash-checked.
- **Limitations (declared):** L-63; no IRENASTAT, NEA or national statistics (no acquisition authorized); ratios are context, not deployability.
- **Source:** Ember, Yearly Electricity Data, CC BY 4.0 (file hash and access date in `DATA_MANIFEST.md` via DL-05); author decision of 2026-12-03 for the treatment of denominators and DC/AC. D-70 for the numerator.
- **Update (G34b, 2026-12-07):** the temporary builder was recovered and is `scripts/validation/g23_harmonized/` with the same logic (paths became arguments) and an unchanged five-country 2023 subset of the Ember file (CC BY 4.0, provenance and SHA-256 beside it). Run on the frozen G32 outputs it reproduces the long table, the ratios and the JSON byte for byte (SHA-256 equal to the G23 manifest).

## D-72 Descriptive bands for the external validation of the 2023 comparison (G23). APPROVED (author, 2026-12-03)

- **Statement:** (1) External values for 2023 are compared with the Ember baseline of D-71 by `delta_pct = 100 * (external_value - ember_value) / ember_value`, kept signed with its absolute magnitude. (2) Descriptive bands: `VERY_CLOSE` (magnitude <= 2%), `SMALL_DIFFERENCE` (> 2% and <= 5%), `MATERIAL_DIFFERENCE` (> 5%), limits inclusive; `NOT_COMPARABLE` when definition, coverage, period or basis are incompatible (reason mandatory) and `NOT_AVAILABLE` when a value is absent or the Ember denominator is missing or zero. (3) The bands are a presentation convention specific to G23. They are not a universal validation threshold, never change model results, do not authorize calling a comparison below 5% an independent validation, and do not replace the assessment of comparability. (4) Every comparison carries a dependency label: `SAME_SOURCE`, `PARTIAL_SHARED_UPSTREAM` or `UNKNOWN`. (5) The 64 cells of the first classification (CONSISTENT / DIFFERENT) were reclassified: 26 `VERY_CLOSE`, 3 `SMALL_DIFFERENCE`, 8 `MATERIAL_DIFFERENCE`, 9 `NOT_COMPARABLE`, 18 `NOT_AVAILABLE`; the signed deltas are unchanged.
- **Rationale (author):** a tolerance of 2% used as a pass or fail line would read as validation; descriptive bands with the delta and the dependency keep the comparison honest.
- **Mechanism:** `scripts/validation/g23_external_validation/` (standard library, offline, deterministic, refuses to overwrite) with `tests/test_g23_external_validation.py`; acquisition scripts, raw files and results stay outside the repository. No change to pipeline or model code; the canonical G23 outputs are unchanged.
- **Evidence of source dependency:** the Ember methodology (page update of 2026-12-01) takes all non-fossil capacity from IRENASTAT, so IRENASTAT capacity is `SAME_SOURCE`; Ember generation comes from the Energy Institute and EIA with national monthly sources. The Ember 2026-12-01 release is identical to the G23 baseline for the 2023 records of the five countries (160 values compared); no number was promoted.
- **Limitations (declared):** L-64; the Ember methodology states that IRENA solar capacity may be AC or DC by country, so the AC premise of D-71 is not uniform (L-63 updated).
- **Source:** owner decision of 2026-12-03; Ember electricity data methodology (dependency and AC/DC statements).

## D-73 Common colour scale of the spatial LCOE maps, F4 (G28). APPROVED (author, 2026-12-06)

- **Statement:** (1) The ten maps of F4 (five countries, solar PV and onshore wind) share one colour scale of **20 to 120 USD/MWh**; no country-specific scale is used in the comparison figure. (2) Values below 20 take the end colour and are labelled `< 20`; values above 120 take the other end colour and are labelled `> 120`. No raster value is clipped, masked or altered. (3) This replaces the 25 to 85 scale of the previous code and the 20 to 100 proposal of plan section 5.2, which was based on a sample.
- **Rationale (author):** measured on the full G32 LCOE rasters (available cells with a finite central LCOE; 22,485,222 solar and 18,290,018 wind pixels): above 120 USD/MWh, 0.20% of the pooled solar pixels (RUS 0.62%; no other country); below 20 USD/MWh, 0.80% of the pooled wind pixels (CHN 3.91%; BRA and IND at most 0.02%). On 20 to 100, 12.08% of the Russian solar pixels would still be saturated; on the previous 25 to 85, 54.89% of them and 40.61% of the Chinese wind pixels (below 25). The sampled figures of the G27 report (RUS solar above 100: 15.1%; CHN wind below 20: 1.5%) differ from the full-raster values and are superseded.
- **Mechanism:** constant `LCOE_SCALE_USD_MWH` in `src/gfb/figures/make.py` (figure code only; no pipeline or model value changes). The probe was read-only (scratch script outside the repository).
- **Related F4 changes (same task):** scale bars on both maps of each country; the grey class "available area without valid LCOE" is real but tiny (available cells with no LCOE: IND solar 6,371 and wind 77; RUS solar 2,199 and wind 147; none in BRA, CHN and ZAF), so each affected panel states its share at full resolution instead of relying on pixels that the decimated map cannot show.
- **Limitation (declared):** the end colours show saturation, not magnitude; the exact values stay in the F4 data CSV and in the rasters.
- **Source:** author decision of 2026-12-06 on the full-raster measurement; plan section 5.2 (F4).

## D-74 F3 lower-row y-axes and the F2 unavailable class (G28). APPLIED under the author's instruction of 2026-12-06

- **Statement:** (1) F3, upper row (technical potential): one shared logarithmic y-axis across the five countries (unchanged). (2) F3, lower row (avoided emissions): each country keeps its own linear axis starting at zero, **every panel shows its own tick labels**, and the five-country figure states that heights are not comparable across panels. The author prefers a shared axis; it was tested on the data and rejected on legibility, as the instruction allowed. (3) F2: the pale-sand class is labelled `Inside country — unavailable/NoData (reason unresolved)`. No cause (criterion exclusion, missing input, scope mask) is attributed per pixel.
- **Rationale (F3):** the largest P95 bar per country is BRA 31.6, ZAF 188.4, RUS 407.8, IND 1,396.6 and CHN 5,079.7 MtCO2/yr. On a shared 0 to 6,197 axis (largest bar x 1.22) the tallest BRA bar would fill 0.5% of the panel, ZAF 3.0%, RUS 6.6%, IND 22.5% and CHN 82%: three of five panels would be unreadable and their error bars invisible. A shared logarithmic axis is not used for bars, whose length must start at zero.
- **Rationale (F2):** `f_avail.tif` is written as `np.where(domain, f_avail, NaN)` (`src/gfb/criteria/run.py`), so NaN merges `f_avail = 0` (criterion), a missing mandatory layer, a scope-mask flag and cells outside the country; the raster alone cannot separate them. The country-level QC (`outputs/qc/criteria_<ISO>.json`) does separate the areas, and shows that the sand class is not purely criterion exclusion: scope-mask area (RUS solar 8.80 million km2, about 52% of the country; RUS wind 0.17 million; IND wind 0.08 million) and missing-layer area (up to 0.10 million km2, IND wind) exist. Per-pixel separation would need the flag and input rasters of the criteria run and is not done here.
- **Mechanism:** `src/gfb/figures/make.py` (`fig3`, constant `F2_UNAVAILABLE_LABEL`); tests in `tests/test_figures_g28.py`. Figure code only; the data CSVs are byte-identical and no model value changes.
- **Limitation (declared):** the sand class of F2 is an upper bound on "excluded by criterion"; the F2 caption must not describe it as exclusion. The country-level split above is the available evidence.
- **Source:** author instruction of 2026-12-06 (F3 axes; F2 honest category); `criteria_<ISO>.json` of the G32 data root.

## D-75 Manuscript table numbering, exact-theta Table 2 and table notes (G29). APPROVED (author, 2026-12-06)

- **Statement:** (1) The generator `src/gfb/figures/tables.py` writes the technical-potential table as `table_2_technical_potential`, with the P5, P50 and P95 values at the exact thresholds stored in `manuscript_numbers.json` (`<ISO>.<tech>.min_cf.<level>.theta` and `.potential_gw.<q>`), not at the nearest curve point; it fails if a key is missing or if a threshold is more than half a curve step (0.005) from the literature value of the curve CSV. (2) The D-55 allocation and displacement table is `table_3_d55_allocation_thermal_displacement`. `table_1` is reserved for the table of assumptions (D-70), which this tool does not generate (the choice of rows of the parameter register is editorial and goes to G30/G35). (3) The notes state: the BRICS-5 share is sum(displaced TWh) / sum(implied baseline fossil TWh) and not an unweighted mean; NA is not zero (empty cell in the CSV); the D-55 row of S1 is the probabilistic investment-grid distribution and Table 3 the central-parameter scenario; S2 percentiles are sample statistics of the F4 cells; S3 counts are generating-unit records, not plants or retirements; identical outcomes across the benchmarks of one country mean a non-binding budget; Regional marks an anchor that is a regional, multi-country figure.
- **Rationale (author):** align the file names with D-70 and print the values the text quotes, with no change to any model value (T3, S1 to S4 values are unchanged by construction).
- **Mechanism:** table code and notes only; new package in a new `run_<stamp>` of `figures/manuscript/tables` of the G32 data root (earlier packages kept); test `tests/test_tables_exact_theta.py`. No pipeline run, C14 untouched.
- **Source:** author instruction of 2026-12-06 (options A, B, C); D-70 for the roles; `config/anchors.yaml` flag `region` for the Regional definition.

## D-76 C15 evaluation regime, withdrawal of the Command 15 thresholds and V1-V4 classification (G24). APPROVED (author, 2026-12-06)

- **Statement:** (1) The three numeric thresholds of Command 15 (AUC >= 0.7, median capacity-factor bias within +-15%, LCOE within the auction/IRENA range or +-20%) are **withdrawn**. They carried no registered source and `C15_VALIDATION_PROTOCOL.md` (sections 5 and 7) fixes none; no replacement threshold is adopted. (2) C15 is evaluated only with gates G0 to G5 of the protocol and descriptive metrics with intervals (n, matched capacity, coverage, bias, MAE, RMSE, Spearman, as in the protocol); there is no binary pass/fail classification. The evidence-quality labels of protocol section 5 (`VALIDATION-ELIGIBLE`, `VALIDATION-LIMITED`, `CONTEXT-ONLY`, `REJECTED`) describe the evidence, not whether the model passed. (3) Classification of the tests: **V1** (BRA, ANEEL SIGA) `CONTEXT-ONLY`, not run as validation, because the available SIGA file is a current snapshot and does not establish the 2023 fleet state; **V2** (BRA, ONS 2023 generation) to be run in G25 as `VALIDATION-LIMITED` with `PARTIAL_OVERLAP` stated, because the same ONS file feeds the D-62 capacity-factor treatment, so no independence is claimed; **V3** (investment cost) not run, no source with a compatible cost boundary has been identified (unavailability recorded); **V4** (capacity and demand) `CONTEXT-ONLY`, reusing the G23 result (D-71, D-72) without repeating it. (4) The other countries enter only as context. (5) OQ-08 is unchanged: `CLOSED WITH SCOPE LIMITATION` by the owner disposition of 2026-12-05 (C15 is limited validation, not full independent national validation); this decision does not reopen it.
- **What had already been seen before this decision (Q13):** (a) the share of operating onshore wind capacity (GEM) in pixels below the central minimum capacity factor, IND 58.8% and CHN 36.4% (see the Command 11 method note above and `RESULTS_C10.md`); (b) the ONS-SIGA crosswalk, 0 of 349 literal CEG matches and 317 of 349 under a restricted suffix normalization (diagnostic only, `DATA_MANIFEST.md`); (c) the Ember 2023 comparison and the external cross-check of G23 (D-71, D-72). None of these was used to choose a threshold, and no V2 metric has been computed.
- **Rationale (author):** thresholds without a source would read as validation criteria chosen without evidence; evidence-quality labels with descriptive intervals keep the claim within what the sources can support.
- **Mechanism:** documentation only. No calculation, pipeline, code, config or data change in G24. G25 executes only V2 for BRA, in a new directory, and reports a poor result as a failure, without parameter adjustment.
- **Source:** author decision of 2026-12-06 (G24); `C15_VALIDATION_PROTOCOL.md` sections 4, 5 and 7; owner disposition of 2026-12-05; D-62, D-71, D-72.

## D-77 C15 V2 for Brazil: design choices fixed before the calculation (G25). APPROVED (author, 2026-12-06)

- **Statement:** (1) **Technologies:** onshore wind and utility-scale solar only. Thermal units are not compared: their "modelled capacity factor" is the fleet-factor parameter of D-62 (0.25 to 0.35), an assumption and not a resource result, and the ONS file already feeds it. (2) **Observed quantity:** `CF_obs = sum of the 2023 hourly ONS generation (MWh) / (capacity in MW x 8,760 h)`, for plants with a complete 2023 (8,760 hours with a value). (3) **Capacity, coordinates and entry date:** ANEEL SIGA, field `MdaPotenciaFiscalizadaKw`, with the coordinates and `DatEntradaOperacao` of the snapshot of 2026-11-26. SIGA is a current snapshot and does not establish the 2023 fleet (D-76); a plant that entered operation on or after 2023-01-02 is listed and excluded, never prorated, and later repowering or retirement cannot be seen. (4) **Matching grain:** the ONS CEG, with the restricted rule of the G24 diagnostic (last segment `0N` to `N`, ONS key only); only a unique key with the same technology type is accepted; ambiguous and unmatched plants are listed. (5) **Modelled quantity:** the capacity factor of the pixel that holds the plant, from the layers of the model (solar `PVOUT/24`, D-07; wind, the GWA capacity factor of the IEC class chosen by the local mean speed, D-21), no fitting. (6) **Coordinates:** a point outside the grid, outside the country mask or on NoData is flagged and excluded; no snapping to a nearby pixel and no sensitivity case. (7) **Classification:** `VALIDATION-LIMITED`, `PARTIAL_OVERLAP`. The boundary is not equivalent (ONS is net generation of one weather year, with curtailment and losses; the model is a long-term gross resource factor), so a bias of the model above the observed value is expected from the boundary alone, and the result is not read as a test of the potential. (8) **Metrics:** n, matched capacity, coverage against the SIGA operating fleet (indicative), mean and median bias (model minus observed), MW-weighted bias, MAE, RMSE, Spearman, with a plant bootstrap interval P5-P95 of the mean bias only when n is at least 5 (otherwise NA with the reason); no acceptance threshold (D-76). A poor result is reported as it is, without parameter adjustment.
- **Data limit found before the calculation:** in the hourly ONS plant file only 14 wind and solar plants carry an individual CEG in the June 2023 file (12 wind: 7 Type I, 4 Type II-B, 1 Type II-C; 2 solar: Type II-B); the rest of the wind and solar generation is reported as sets of plants ("Conjunto de Usinas"), small plants (Type III) and distributed generation (MMGD), with CEG `-`, and cannot be matched to a plant. The comparison therefore rests on very few plants and a small share of the fleet; the aggregated records are only counted. Over the whole year, 30 individually coded plants appear (20 wind, 10 solar), and only those with all 8,760 hours and an entry date up to 2023-01-01 enter the comparison (12 wind, 2 solar); the others are listed with their exclusion reason. Matching the sets to SIGA by subsystem is outside this decision.
- **Rationale (author):** the plan and the four suggested choices were approved on 2026-12-06 so that the result stays within what the sources support.
- **Mechanism:** `scripts/validation/c15_v2_bra/c15_v2_bra.py`, `config/c15_v2_bra.yaml`, tests in `tests/test_c15_v2_bra.py`; output in a new `run_<stamp>` under `outputs/validation/C15/V2/BRA/` of the G32 data root. No change to model code, pipeline config or existing outputs; C14 untouched.
- **Source:** author approval of 2026-12-06; D-62, D-76, D-07, D-21; `C15_VALIDATION_PROTOCOL.md` sections 3, 4 (V2), 5 and 7; OPERADOR NACIONAL DO SISTEMA ELÉTRICO. Geração por usina em base horária: 2023. ONS open data; AGÊNCIA NACIONAL DE ENERGIA ELÉTRICA. SIGA, snapshot of 2026-11-26.

## D-78 C16 freeze scope and form (G33). APPROVED (author, 2026-12-06); freeze accepted with limitations (G33, 2026-12-06)

- **Statement:** (1) **Scope:** the freeze covers the numerical artifacts, methods, figures, tables, configuration, code state and evidence available at G32/G33. There is no final post-G32 manuscript text; `GeoFREA-BRICS v2.docx` and its SM v2 (2026-11-30) enter only as historical references labelled PRE-G32, never as reconciled text, and the absence of the final text is a recorded pending item. (2) **Form:** a new directory `freeze/C16_20261206` of the G32 data root with physical copies of the selected artifacts (SHA-256 of source and copy) and a SHA-256 manifest of every file of the official G32 root without duplicating it. (3) **Lineage:** `outputs/manuscript_numbers.json` is not rewritten; the frozen claim/number table records, per entry, the resolved source file, its SHA-256 and the producer script, and marks the two known source-path divergences (3,250 Sobol entries resolved to the G32 C14 run `G32S4_FIVE_20261203`; 300 level (a) entries resolved to `outputs/qc/competitiveness_level_a/`). (4) **C14:** not run; the official run `C14_FIXED_20261126_A` and the G32 run are both copied; which outputs keep the official run as reference (plan item 7) is not decided here. (5) **Tests:** the suite and the data tests are run only if the queue rule 4 allows; otherwise the limitation is recorded and the existing evidence is cited. C16 is `DONE` only after the author's explicit acceptance of the frozen presentation.
- **Rationale (author):** freeze what exists and is verifiable now, record what is missing as pending, and never present a pre-G32 text or an unrun test as current evidence.
- **Mechanism:** `scripts/freeze/build_c16_freeze.py` (reads only; refuses an existing destination). No pipeline, C14, Sobol, model code, config or promoted JSON change.
- **Source:** author decision of 2026-12-06 (G33); master plan section 7; D-14, D-69, D-70, D-75, L-67.
- **Update (G34b, 2026-12-07):** two file counts quoted in the G33 and data-test records are inventories of different origins and scopes and are not expected to agree: 625 files are the disposable copy used by the data tests, 929 files are the G32 data root.

## D-79 C14 reference run of the manuscript results (G34). APPROVED (owner, 2026-12-07)

- **Statement:** the Sobol run `G32S4_FIVE_20261203` is the main reference of the manuscript results. The earlier official run
  `C14_FIXED_20261126_A` is preserved as the historical reference. No result of either run is modified.
- **Recorded differences** (G34, read-only, over the 3,138 keys common to the pre-G32 and G32 numbers files that name a
  Sobol quantity; G32 has 62 more): maximum absolute difference of the total index ST of 0.127 for BRA and up to 0.013 for the
  other four countries (IND 0.013, RUS 0.0015, ZAF 0.0012, CHN 0.0003); of S1, 0.122 for BRA and up to 0.012 for the others;
  maximum relative difference of the output percentiles P05, P50 and P95 of 15.4% for BRA and up to 2.8% for the others.
  **No cause is attributed:** none was demonstrated. The two runs also differ in inputs, code and `config/economics.yaml` (D-58).
- **Supersedes:** for C14 only, master plan addendum of 2026-11-30, item 7 (the official run stays the reference where G32 agrees
  within tolerance); no tolerance had been declared for it. Resolves pending item P-02 of the C16 freeze; the frozen package is
  not altered.
- **Source:** owner decision of 2026-12-07 (G34); D-56, D-58, D-78.

## 2026-12-05 PARAMETER REGISTER AMENDMENT

The current `PARAMETER_SOURCES` register has 78 rows: 4 AUTHOR_ASSUMPTION, 11 PARTIAL, 12 PROPOSED, 42 REMOVED, 9 STRUCTURAL and 0 NO_SOURCE. These replace stale earlier totals. The four AUTHOR_ASSUMPTION entries remain explicit limitations, not source-verified values. OQ-18 is closed as superseded by the current register, not because every parameter has an external source.

## D-69 explanation ? ZAF wind at capture rate 0.70

For South African onshore wind at capture rate 0.70, the eligible capacity lies close to the competitiveness threshold. Near that threshold, the median capacity in the scenario is relatively small, so an approximately 2.2 GW absolute difference between the pairing approximation and full recomputation becomes a larger relative difference. The same absolute difference is only about 0.15% of the 1,464.3 GW technical capacity, but the D-49 comparison is relative to the smaller scenario capacity. The observed criterion value is 2.725793627%, above the unchanged 2% tolerance. This is an author-approved deviation confined to G32-S4, not a validation pass and not a change to D-49.

## G31 documentation notes (2026-12-06; documentation only, no decision, no code change)

Closes the ten documentary discrepancies recorded in the G30 traceability report (2.1 to 2.6, 6.1 to 6.4). Where a note is
not inline in the decision it concerns, it is here.

1. (2.1, 6.1) The protected-area bullet of plan section 5.5 is stale: the graded score `S_protected = 1 - sum f_g (1 - score_g)`
   was replaced by D-31, and "points do not enter fractional composition" was replaced by D-66 (points with a reported area
   enter the base as geodesic circles; only points without area are left out). The manuscript quotes D-31, D-57 and D-66,
   never that plan bullet.
2. (2.2) D-04 and D-10: inline notes above.
3. (2.3) D-08 and D-20: inline notes above (180 E east mask; solar north limit 60 N, D-25).
4. (2.4) `BIT_RUS_SOLAR_65N` in `harmonize/masks.py` is a legacy label of the 60 N mask. Cosmetic; a rename is a code change and
   would force a G32 repeat, so it is only noted.
5. (2.5) D-37: inline note above (wind 2.8 / 3.5 / 5.0 MW/km2).
6. (2.6) D-56: errata above.
7. (6.2) The comment at `schemas.py:338` ("cumulative avoided CO2 = annual x (horizon - 1) / 2") holds only for
   `operating_lag_years = 1`, the configured value; the code formula is general. The manuscript quotes the formula, not the comment.
8. (6.3 and observation 3.1) `HOURS_PER_YEAR` is defined in three modules (`potential/tables.py`, `suitability/uncertainty.py`,
   `core/constants.py`) next to `competitiveness.constants.hours_per_year`; `8.76`, `8760.0` and `24.0` are literals in
   `lcoe.py`, `model.py` and `criteria/core.py`; `CR_LIMIT = 0.10` is a literal in `suitability/core.py`. All agree with the
   configuration and are unit or method constants. Moving them to config is a code change (forces a G32 repeat), so it is
   recorded here and not changed.
9. (6.4) `retirement.reference_year` (2024, ages) and `retirement.base_year` (2024, USD) are separate keys with the same value;
   `fx_price_year` is 2025. Keep them separate in the text.
10. (observation 3.2) The central fossil fleet capacity factor is the midpoint of the minimum and the maximum of the last three
    Ember years (see the D-56 errata), not the latest year.
11. (D-14, `manuscript_numbers.json`, checked read-only in G31) The G32 file (`data_g32/outputs/manuscript_numbers.json`,
    generated 2026-12-03T15:34:06Z, 11,476 numbers, SHA-256 prefix `1b5ca2f6b257f695`, identical to the S5 staging copy) has a
    non-empty `source`, `unit` and `command` for every entry. The `source` is a path relative to the data root plus a key. For
    3,250 per-country Sobol entries (5 countries x 650; the two entries of `sobol_independence.json` bring the Sobol total of the
    file to 3,252, and the pre-G32 file had 3,190, with 588 for BRA) it reads `outputs/qc/sobol_<ISO>.json`, a path that does not exist under the G32 data root because the
    Sobol run records live in the protected C14 run directory (the generator was run with `--c14-dir`). The other 38 source files
    resolve. The file was not regenerated in G31: regeneration writes into the data root that holds the G32 evidence, and recording
    the run directory in `source` is a code change that would force a G32 repeat. For the freeze (G33), cite the run identifier
    next to the Sobol sources; do not rewrite the file by hand.
    **Provenance of the Sobol records (G31, 2026-12-06; documentation only, the 3,250 entries are unchanged):** the run is
    `G32S4_FIVE_20261203` (G32-S4, five countries, D-56). Its records are in the G32 data root at
    `outputs/qc/c14_runs/G32S4_FIVE_20261203/`: `sobol_<ISO>.json` for BRA, CHN, IND, RUS and ZAF, `sobol_independence.json`,
    `sobol_rng_manifest_<ISO>.json` and `sobol_rng_manifest_independence.json`, `run_metadata.json` and `RESULTS_C14.md`
    (14 files, listed with SHA-256 in the G31/cleanup inventory kept outside the repository). So the entry
    `outputs/qc/sobol_<ISO>.json` resolves to `outputs/qc/c14_runs/G32S4_FIVE_20261203/sobol_<ISO>.json`. A copy of the same run
    is in the S5 staging root (`data_g32_s5_staging_20261203`), kept as immutable evidence. The directory was located by name
    only; it was not opened, because it is a protected run directory. The official reference run
    `C14_FIXED_20261126_A` is a different run and is not the source of these entries.

## G33b data cleanup: path mapping (2026-12-07; record only, no methodological decision, no code change)

Owner decision, 2026-12-07: G33b closes as `DONE_WITH_OWNER_ACCEPTED_LIMITATIONS`. The 18 files of
`data_g32/figures/manuscript/tables/run_20261203_114700_861559` (plan item 9b) stay in place to keep the match with the
C16 freeze inventory. The permanent exceptions and the items not authorized (3a-3c, 5, 9c, 11) are preserved.

Earlier records name the old paths and are not edited; read them with this mapping (all relative to the GFB data root,
not to the G32 data root). Per-file SHA-256 is in `evidence/MOVED_item*.csv`.

| Old path | Current path |
|---|---|
| `data_g32_s5_staging_20261203`, `data_g32_rus_rebuild` (the latter is `isolated_root` in `rus_rebuild_provenance_20261203.json`) | `evidence/` plus the same name |
| `manifests/pre_F2_regeneration_20261125_153658` | `evidence/pre_F2_regeneration_20261125_153658` |
| `outputs/g23_external_validation_2023_attempt1_noexpl`, `outputs/g23_harmonized_2023_attempt1_gapcheck_bug` | `evidence/g23_attempts/` |
| `figures/G28_*` (three backups, regeneration manifest, removal log) | `evidence/G28/` |
| `figures/fig1-schematic*.png` | `evidence/figures_draft/` |
| `figures/manuscript/tables/run_20261127_*` | `evidence/tables_old/` |
| `figures/{c9,c10,c11,c12,c13,c13b}` | `evidence/legacy_20261126/figures/` |

- 110 files of the parent root (14 ONS, 27 `raw_new`, 69 `interim` rasters) are now NTFS hardlinks of the identical files of
  `data_g32` (`evidence/DEDUP_*.csv`). Both paths stay valid; the files are read-only because the two names share content and attributes.
  A run on the parent root that rewrites one of them will fail and must use another root.
- Open maintenance item: `scripts/freeze/build_c16_freeze.py` reads the two G28 CSVs at their old path; the sealed C16
  package was not altered.

<!-- status-projections:begin -->
## Automatically projected states from STATUS.md

| ID | State | Current owner note |
|---|---|---|
| OQ-50 | CLOSED WITH AUTHOR-APPROVED DEVIATION - D-69 | ZAF onshore wind at capture 0.70 in G32-S4 only: 2.725793627% against unchanged 2% tolerance; not a PASS. The near-threshold median capacity makes an approximately 2.2 GW absolute method difference relatively large, although only about 0.15% of 1,464.3 GW technical capacity. |
<!-- status-projections:end -->

## D-80 Reference freeze after the repeat of G32 (C16, version 2). APPROVED (author, 2026-12-07)

- **Statement:** the state after the repeat of G32 (validated code and configuration, results of `G32R_FIVE_20261207`, official figure set)
  is frozen as `C16_v2_20261208`. It is the reference for the later tasks (G35 to G38). The first freeze (`C16_20261206`, D-78) stays
  unchanged as the historical baseline. For later citation the main C14 run is `G32R_FIVE_20261207`; its result values equal those of
  `G32S4_FIVE_20261203` (D-79), which stays historical.
- **Rationale:** the pipeline code changed after the first freeze, and a freeze must match the code that produced the results.
- **Scope:** same limits as the G34 ledger row; it is not a reproduction from raw data.
- **Source:** owner decision of 2026-12-07; no external source (project record).

## D-81 Historical Command 13 percentiles of 2026-11-24 (L-71). APPROVED (author, 2026-12-08)

- **Statement:** the limitation L-71 is accepted with a scope. The percentiles of the Command 13 reports of the pre-G32 data root
  (dated 2026-11-24) were not recomputed and are not recomputed retroactively. They are not treated as recomputed results nor as a
  current quantitative reference.
- **Rationale:** the current results (`G32R_FIVE_20261207`, freeze `C16_v2_20261208`, D-80) recompute these stages, so the limitation
  does not affect G32R, G34 or G33-R.
- **Scope:** historical reports only. If they are used in a publication, comparison or conclusion, the need to recompute the
  percentiles is reassessed first. The acceptance is not a full approval of G34, which stays done with limitations.
- **Source:** owner decision of 2026-12-08; no external source (project record).

## D-82 GADM and WDPA maps in this academic work. APPROVED (author, 2026-12-08)

- **Statement:** the owner treats the maps made with GADM and WDPA layers as cleared for this academic, non-commercial work. The
  credit of both sources is kept: it is given in [ATTRIBUTION.md](figures/manuscript/ATTRIBUTION.md) and in the figure captions of
  the manuscript. The published PNG files and the figure code are not changed.
- **Rationale:** the use is academic and non-commercial.
- **Scope:** map figures only, not the redistribution of GADM or WDPA data or of derived rasters (L-56, D-66 (e)). No authorization
  of GADM or UNEP-WCMC is claimed. The terms were not re-read for this decision; the G37 audit gate stays open.
- **Source:** owner decision of 2026-12-08; no external source (project record).
