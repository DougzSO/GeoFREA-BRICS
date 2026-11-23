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

## D-04 WDPA. PROPOSED

- **Statement:** New complete download of the five countries by code (Protected Planet API, token
  from environment variable), merging all parts (`shp_0..n`). Feature count is checked against the
  per-country Protected Planet statistic. Hard exclusion: IUCN categories Ia, Ib, II. Other
  categories enter as a graded score (Table S8).
- **Rationale:** Source A read only `shp_0` (data_manager.py:369-375), covering 57% of the protected
  area in BRA and 24% in CHN. IND and CHN local copies look truncated.
- **Source:** UNEP-WCMC; IUCN. *Protected Planet: the World Database on Protected Areas (WDPA)*.
  [ABNT pending]. Open parts: the graded scores of Table S8 (`OPEN`).

## D-05 Roads. PROPOSED

- **Statement:** GRIP4 for the five countries (single homogeneous source), with `regions_lookup`
  corrected and the regions needed to cover all of Russia added. No silent fallback: missing
  coverage raises an error.
- **Rationale:** In A the lookup names do not exist on disk, so IND, CHN and ZAF silently fell back
  to OSM; GRIP Region 4 ends at 105.6 degrees E, leaving 44% of the Russian area (in square
  degrees) uncovered.
- **Source:** Meijer, J. R. et al. Global patterns of current and future road infrastructure.
  *Environmental Research Letters*, 2018. [ABNT pending].

## D-06 Plant inventory. PROPOSED

- **Statement:** The Global Energy Monitor Global Integrated Power Tracker (local version
  2026-08-09) replaces the GPPD for thermal replacement and validation. The criterion "proximity to
  existing plants" is removed from TOPSIS.
- **Rationale:** GPPD data end in 2018. Removing the criterion resolves the collinearity concern
  (R2.5) and the circularity of the validation (R4.4).
- **Source:** Global Energy Monitor. *Global Integrated Power Tracker*, 2026-08-09. [ABNT pending].

## D-07 Resource. PROPOSED, with an OPEN part

- **Statement:** Capacity factor read directly from rasters. Solar: Global Solar Atlas PVOUT
  (CF = PVOUT / 8760). Wind: Global Wind Atlas capacity factor IEC1/2/3, downloaded by code for the
  five countries. National-mean rescaling and the [0.40, 1.80] limits are removed.
- **OPEN part:** rule for choosing the IEC class per pixel (proposal: class by local mean wind
  speed). Until decided, all three classes are generated.
- **Rationale:** Local CF removes the scaling step and its limits. GWA CF exists locally only for
  BRA, IND and PRT.
- **Source:** Global Solar Atlas (World Bank Group / Solargis); Global Wind Atlas (DTU / World Bank
  Group). [ABNT pending].

## D-08 Russia. PROPOSED

- **Statement:** Russia is processed in longitude 0-360 (continuous, about 19.6 to 190 degrees),
  removing the seam at +/-180 degrees and reducing the grid from about 146 M to about 72 M cells.
  Solar is masked north of 65 degrees N (GSA limit), with the masked area reported. Missing
  WorldCover and Copernicus DEM tiles are downloaded by code.
- **Rationale:** The country polygon crosses the antimeridian in 21 parts; local DEM uses
  longitudes up to 183.6 degrees while other layers use -180 to 180.
- **Source:** `GFB_DATA_COVERAGE.md`. No external source required.

## D-09 Land cover. PROPOSED

- **Statement:** ESA WorldCover 2020 v100 (what exists on disk), missing tiles of the same
  version. The article text is corrected accordingly.
- **Rationale:** The article cites 2021 v200; disk holds 2020 v100. Mixing versions would break
  consistency.
- **Source:** Zanaga, D. et al. ESA WorldCover 10 m 2020 v100. Zenodo, 2021. [ABNT pending].

## D-10 Criteria. PROPOSED, with an OPEN part

- **Statement:** Criteria kept: resource (CF), terrain (slope plus TRI), land cover, graded
  protected areas, proximity to water bodies, transmission grid, roads. Removed: biomass, existing
  plants, population, seismic, OWA, GHG/MACC, transport. The grid-plus-roads merge is decided after
  the correlation matrix (Command 8).
- **OPEN part:** whether grid and roads merge; pairs with |rho| >= 0.6 and >= 0.8 go to
  `OPEN_QUESTIONS.md`.
- **Source:** Reviewer comment R2.5. No external source required for the removals.

## D-11 Demand, capacity and generation. PROPOSED

- **Statement:** Demand, installed capacity and generation by country and source come from Ember
  (open annual data), acquired by code, for the sanity tests and the Discussion (R2.1, R2.2).
- **Source:** Ember. *Yearly electricity data*. [ABNT pending].

## D-12 Sensitivity. PROPOSED

- **Statement:** (i) Weight uncertainty by perturbation of pairwise comparisons, rejecting CR > 0.10,
  producing P(C* >= tau) per pixel; (ii) parametric uncertainty by Monte Carlo with independent
  draws per country x technology (correlations declared in config); (iii) Sobol indices (SALib) on
  country aggregates to rank uncertainty vectors. OAT (SA-1) and the tau sweep (SA-3) are removed
  because they duplicated the scenarios.
- **OPEN part:** perturbation dispersion, number of accepted realizations N, tau.
- **Source:** Reviewer comments R2.6, R2.7. Sobol/Saltelli method reference [ABNT pending].

## D-13 Scenarios. PROPOSED, values OPEN

- **Statement:** Scenarios stop being tau +/- 0.10 and become suitability-probability levels
  (proposal: P >= 0.9 / 0.5 / 0.1). The values are `OPEN`.
- **Source:** Reviewer comment R2.7.

## D-14 Manuscript numbers. PROPOSED

- **Statement:** Every number cited in the manuscript comes from `outputs/manuscript_numbers.json`,
  generated by the pipeline. No sentence uses a hand-typed number.
- **Rationale:** Prevents the published-versus-code mismatch found in the audit (30 published values
  not reproduced).
- **Source:** `GFB_AUDIT_REPORT.md`. No external source required.

---

## Conventions fixed at bootstrap (not decisions D-xx)

- Grid resolution: 0.01 degree. Longitude convention: -180 to 180 for all countries except RUS (0-360).
- Parameters: `{low, central, high, unit, source_abnt, notes}`; single-valued parameters are
  rejected at validation (implemented in Command 5).
- Headline results: median and P5-P95.
