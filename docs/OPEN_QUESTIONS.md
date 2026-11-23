# Open questions

Items here are decided only by the author. Claude Code records them, never closes them.
Format: ID, status, question, linked decision, evidence needed, opened by.

| ID | Status | Question | Decision | Evidence needed | Opened |
|---|---|---|---|---|---|
| OQ-01 | RESOLVED by D-21 (author, 2026-11-23) | IEC class per pixel by local mean wind speed at 100 m (IEC 61400-1 reference speeds). GWA class-to-speed statement still to be confirmed; stop and report if it differs. | D-07, D-21 | GWA documentation read in a browser | C3 |
| OQ-02 | OPEN | Graded scores of Table S8 for IUCN categories other than Ia, Ib, II and for "Not Reported". | D-04, D-18 | Primary source per category | C3 |
| OQ-03 | OPEN | Merge of grid and roads criteria. | D-10 | Weighted Spearman matrix (Command 8) | C3 |
| OQ-04 | OPEN | Perturbation dispersion, accepted realizations N and tau for the pairwise-comparison uncertainty. | D-12 | Source or sensitivity of CR acceptance rate | C3 |
| OQ-05 | OPEN | Suitability-probability levels (proposal P >= 0.9 / 0.5 / 0.1). | D-13 | Author verdict | C3 |
| OQ-06 | OPEN | Effective wind power density (f_land x rho). Source A uses 0.18 MW/km2 effective for wind versus 2.25 MW/km2 for solar. | D-10 (R2.1) | Literature table compiled in Command 11 | C3 |
| OQ-07 | OPEN | ZAF discount rate (11% vs 11.5%) and DOI/version inconsistency (20184266 vs 20344634) found in the Command 1 audit. | D-03 | Author check. Parameters become ranges in Command 12 | C3 |
| OQ-08 | OPEN | Observed generation by plant: scope beyond Brazil (ONS). | D-11 | Command 6 acquisition result | C3 |
| OQ-09 | RESOLVED by D-15 | Whether TOPSIS vector norms and ideal solutions are weighted by area. | D-15, D-16 | None: vector normalization removed | C4 |
| OQ-10 | RESOLVED (author, 2026-11-23) | `roads.min_bbox_coverage = 0.97`, fixed after observing the data (RUS = 0.9802); see D-05. | D-05 | none | C5 |
| OQ-11 | RESOLVED by D-22 (author, 2026-11-23); reopens if the 10% gate fails | India WDPA: reuse the Oct-2026 API extract with make_valid and dissolve. Gate: dissolved area within 10% of Protected Planet terrestrial coverage. | D-04, D-18, D-22 | Gate result | C6a |
| OQ-12 | RESOLVED by D-20 extension (author, 2026-11-23) | India wind masked north of 33.28N with the area reported; solar kept up to the DEM limit after DL-04. | D-07, D-20 | none | C6a |
| OQ-13 | OPEN | Resampling of continuous layers: bilinear (command text, used) versus `average`. The sources are 1.2 to 36 times finer (PVOUT 0.0083, GWA 0.0025, DEM 0.00028 degrees) than the 0.01 degree grid, so bilinear samples the neighborhood of the cell center instead of averaging the cell. Evidence for South Africa (area-weighted): the means of CF, PVOUT and elevation agree to 4 digits; slope P95 is 8.05 (bilinear) versus 8.21 degrees (average), P5 0.160 versus 0.151; mean absolute elevation difference 3.2 m. | D-23 | Author verdict (switch `harmonize.continuous_resampling`, rerun Command 7) | C7 |
| OQ-14 | OPEN | Wind layers without data inside the national polygon, after the D-20 masks: India 94,561 km2 on land (3.1% of the domain: Arunachal Pradesh, 27-29N 92-97E, and parts of Jammu and Kashmir) and China 35,890 km2 (0.4%: Aksai Chin and other disputed areas). The GWA country files leave out these areas. Mask and report them like D-20 (proposal: a general rule that a cell without data in a mandatory layer leaves the eligible domain and its area is reported), or add another wind source. | D-20, D-23 | Author verdict | C7 |
| OQ-15 | OPEN | Russia solar limit: GSA PVOUT has data only up to about 60N (valid share of the national area per 1 degree band: 99.0% at 59N, 2.4% at 60N, 0.6-2.2% at 61-64N, 0% at 65N), not up to 65N as D-08 and L-02 assumed. With the 65N mask the solar domain keeps 3.96 M km2 (33% of it) without PVOUT. Options: mask Russia north of 60N for solar (about 8.7 M km2 masked, 51% of the country) or use another solar source north of 60N. | D-08, D-23 | Author verdict | C7 |
| OQ-16 | OPEN | Slope: the local slope raster (0.005 degree) has NaN rows at tile seams and its method is not documented. Command 7 fills the gaps with the Horn slope of the same DEM (one-pixel DEM gaps closed first); where both exist the derived slope is 0.13 to 0.30 degrees lower on average (P95 of the absolute difference 0.5 to 1.5 degrees). Keep the local raster with gap filling (used) or derive the slope from the DEM everywhere. | D-23 | Author verdict | C7 |
