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

