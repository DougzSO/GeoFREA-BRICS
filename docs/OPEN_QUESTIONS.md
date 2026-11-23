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
| OQ-13 | RESOLVED by D-26 (author, 2026-11-23) | Resampling of continuous layers: area-weighted average ignoring nodata. | D-23, D-26 | none | C7 |
| OQ-14 | RESOLVED by D-24 (author, 2026-11-23) | Cells without data leave the eligible domain of the technology; area reported; gate 95%. | D-24 | none | C7 |
| OQ-15 | RESOLVED by D-25 (author, 2026-11-23) | Russian solar masked at the measured PVOUT data limit (60N). | D-25 | none | C7 |
| OQ-16 | RESOLVED by D-27 (author, 2026-11-23) | Slope derived from the DEM by Horn at the native resolution in every country; local slope raster discarded. | D-27 | none | C7 |
| OQ-17 | OPEN | Solar CAPEX and capacity factor must be on the same basis (DC or AC): the PVOUT-based CF is DC. If the cost source is on the other basis, declare the DC/AC ratio. The author's message was cut off after "se a fonte de custo"; the second half of the requirement (what to do when the source basis differs) is recorded as written above and must be confirmed. | D-07 | Command 12: basis of each CAPEX source and the DC/AC ratio with source | C8 |
| OQ-18 | OPEN | Parameters of Command 8 without a primary source, with provisional values from source A (see `config/parameters.yaml`): land-cover class scores by technology (Table S1 of the manuscript), slope limits by technology, TRI threshold, proximity decay distances (roads, grid, water), IUCN scores of the graded categories (see OQ-02) and `f_min` (proposal 0.1). | D-18, D-28 | Primary source or sensitivity range for each | C8 |
| OQ-19 | OPEN | Correlation pairs with |rho| >= 0.6 in the eligible domain (Command 8, draft parameters; none reaches 0.8): resource-landcover for solar in CHN (+0.62) and ZAF (+0.63). No other pair of the seven criteria (resource, terrain, landcover, protected, water, grid, road) reaches 0.6 in the 10 country x technology matrices (`outputs/qc/criteria_correlation_*.csv`). Verdict on merging or dropping criteria (D-10, R2.5) is the author's. The criteria that are also exclusions keep this share of their variance inside the eligible domain: protected 0.25 (BRA), 0.38 (CHN), 0.59-0.61 (RUS), 0.78 (IND), 0.93 (ZAF); terrain 0.66-0.71 (IND), 0.94 or more elsewhere; water about 1. | D-10 | Author verdict after the OPEN parameters of OQ-18 are settled | C8 |
| OQ-20 | OPEN | Eligible share of the domain under the draft parameters varies from 98.7% (ZAF) to 51.7% (RUS solar) because compatibility is any land-cover class with a score above 0 (cropland counts as compatible with 0.2 for solar) and `f_min` = 0.1. Confirm the definition of `f_lc_compatible` (score above 0, or a higher cut) and `f_min`. | D-28 | Author verdict; sensitivity of eligible area to `f_min` and to the compatibility cut | C8 |

