# Open questions

Items here are decided only by the author. Claude Code records them, never closes them.
Format: ID, status, question, linked decision, evidence needed, opened by.

| ID | Status | Question | Decision | Evidence needed | Opened |
|---|---|---|---|---|---|
| OQ-01 | RESOLVED by D-21 (author, 2026-11-23) | IEC class per pixel by local mean wind speed at 100 m (IEC 61400-1 reference speeds). GWA class-to-speed statement still to be confirmed; stop and report if it differs. | D-07, D-21 | GWA documentation read in a browser | C3 |
| OQ-02 | RESOLVED -> D-31 | Graded IUCN scores removed: protected areas are exclusion only. | D-31 | none | C8c |
| OQ-03 | OPEN | Merge of grid and roads criteria. | D-10 | Weighted Spearman matrix (Command 8) | C3 |
| OQ-04 | RESOLVED (C10: dispersion = P10-P90 envelope of the studies; N by convergence, 150 realizations reached it) | Perturbation dispersion, accepted realizations N for the pairwise-comparison uncertainty. | D-12 | Source or sensitivity of CR acceptance rate | C3 |
| OQ-05 | OPEN | Suitability-probability levels (proposal P >= 0.9 / 0.5 / 0.1). | D-13 | Author verdict | C3 |
| OQ-06 | OPEN | Effective wind power density (f_land x rho). Source A uses 0.18 MW/km2 effective for wind versus 2.25 MW/km2 for solar. | D-10 (R2.1) | Literature table compiled in Command 11 | C3 |
| OQ-07 | OPEN | ZAF discount rate (11% vs 11.5%) and DOI/version inconsistency (20184266 vs 20344634) found in the Command 1 audit. | D-03 | Author check. Parameters become ranges in Command 12 | C3 |
| OQ-08 | OPEN | Observed generation by plant: scope beyond Brazil (ONS). | D-11 | Command 6 acquisition result | C3 |
| OQ-09 | RESOLVED by D-15 | Whether TOPSIS vector norms and ideal solutions are weighted by area. | D-15, D-16 | None: vector normalization removed | C4 |
| OQ-10 | RESOLVED (author, 2026-11-23) | `roads.min_bbox_coverage = 0.97`, fixed after observing the data (RUS = 0.9802); see D-05. | D-05 | none | C5 |
| OQ-11 | RESOLVED by D-22 (author, 2026-11-23); reopens if the 10% gate fails | India WDPA: reuse the Oct-2026 API extract with make_valid and dissolve. Gate: dissolved area within 10% of Protected Planet terrestrial coverage. | D-04, D-18, D-22 | Gate result | C6a |
| OQ-12 | RESOLVED by D-20 extension (author, 2026-11-23) | India wind masked north of 33.28N with the area reported; solar kept up to the DEM limit after DL-04. | D-07, D-20 | none | C6a |
| OQ-13 | RESOLVED by D-26 (author, 2026-11-23) | Resampling of continuous layers: area-weighted average ignoring nodata. | D-23, D-26 | none | C7 |
| OQ-14 | RESOLVED by D-24 (author, 2026-11-23) | Cells without data leave the eligible domain of the technology; area reported; gate 95%. | D-24 | none | C7 |
| OQ-15 | RESOLVED by D-25 (author, 2026-11-23) | Russian solar masked at the measured PVOUT data limit (60N). | D-25 | none | C7 |
| OQ-16 | RESOLVED by D-27 (author, 2026-11-23) | Slope derived from the DEM by Horn at the native resolution in every country; local slope raster discarded. | D-27 | none | C7 |
| OQ-17 | RESOLVED (requirement) | Solar CAPEX and capacity factor must be on the same basis (DC or AC), with conversion by the declared DC/AC ratio if the cost source is AC. The PVOUT-based CF is DC (D-07). Author's full text received after C8 (2026-11-23). | D-07 | Command 12: basis of each CAPEX source and the DC/AC ratio with source (the ratio itself stays OPEN until sourced, Command 8b) | C8 |
| OQ-18 | OPEN | Parameters of Command 8 without a primary source, with provisional values from source A (see `config/parameters.yaml`): land-cover class scores by technology (Table S1 of the manuscript), slope limits by technology, TRI threshold, proximity decay distances (roads, grid, water), IUCN scores of the graded categories (see OQ-02) and `f_min` (proposal 0.1). | D-18, D-28 | Primary source or sensitivity range for each | C8; C8b compiled sources in `docs/PARAMETER_SOURCES.md`: of 76 parameter rows, 2 PROPOSED (wind power density, wind slope limit), 20 PARTIAL, 3 STRUCTURAL, 51 NO_SOURCE. The author decides each. |
| OQ-19 | RESOLVED -> D-29 | No pair with |rho| >= 0.8; criteria kept separate. See D-29. | D-10 | none | C8 |
| OQ-20 | RESOLVED -> D-30 (definition); values OPEN | Land-cover class score (TOPSIS criterion) is separated from the usable fraction of the class (availability). The usable fractions by class and technology and `f_min` stay OPEN until Command 8b. | D-28, D-30 | Sources and ranges in `docs/PARAMETER_SOURCES.md` | C8 |
| OQ-21 | RESOLVED -> D-21 confirmed | Class by mean speed at 100 m with V_ave = 0.2 V_ref (IEC 61400-1:2019). GASP layers not used (L-15). | D-21 | none | C8c |
| OQ-22 | RESOLVED -> D-37 | rho is density per project area, f_avail the share of land that can host projects; no double counting. | D-37 | none | C8c |
| OQ-23 | RESOLVED | Definition of the usable fraction of solar: see D-38 (share that can host projects considering competing uses, Hoogwijk; same for solar and wind; Lopez only as a ceiling; Korfiati not used). Values: two sources (Deng 2015, Dupont 2020), tier PARTIAL, for the author to settle (Command 8d). | D-30, D-37, D-38 | - | C8d |
| OQ-24 | RESOLVED | Wind wetland c90 = STRUCTURAL 0 (Lopez 2012, Table A-5); active `parameters.yaml` corrected. | D-30, tier rule | - | C8d |
| OQ-25 | PARTIAL (n = 2 accepted, L-19; update if Watson and Hudson 2015 is supplied) | Command 8d read the supplied PDFs. Still missing: Uyan 2013 (not in the folder) and Watson and Hudson 2015 (the file `Karen_2022.pdf` is urban green infrastructure in Malaysia, with no siting weights, so it cannot replace it). Wind AHP: grid is covered by 2 full-text studies (target 3). Author: supply Uyan 2013 and a wind or solar AHP study with a grid criterion, or accept n = 2 for wind grid. | D-10 | Author supplies PDFs or accepts | C8d |
| OQ-26 | OPEN | Solar minimum-CF threshold, high value: Ryberg (2018) gives 3.0 kWh/m2/day GHI; converting it to PVOUT needs the GHI layer of the Global Solar Atlas (same product as PVOUT) to take the PVOUT/GHI ratio per pixel (D-41). The GHI layer is not in the data root and the download URL was not reachable by code. Solar capacity stays blocked in final mode until it is closed. | D-41 | Author supplies the GSA GHI GeoTIFF (World, long-term average) | C10 |

