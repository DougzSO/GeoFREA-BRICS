# Open questions

Items here are decided only by the author. Claude Code records them, never closes them.
Format: ID, status, question, linked decision, evidence needed, opened by.

| ID | Status | Question | Decision | Evidence needed | Opened |
|---|---|---|---|---|---|
| OQ-01 | OPEN | Rule for the IEC class per pixel in the GWA capacity factor (proposal: class by local mean wind speed). | D-07 | Primary source for class selection; comparison of the three classes against observed CF | C3 |
| OQ-02 | OPEN | Graded scores of Table S8 for IUCN categories other than Ia, Ib, II and for "Not Reported". | D-04, D-18 | Primary source per category | C3 |
| OQ-03 | OPEN | Merge of grid and roads criteria. | D-10 | Weighted Spearman matrix (Command 8) | C3 |
| OQ-04 | OPEN | Perturbation dispersion, accepted realizations N and tau for the pairwise-comparison uncertainty. | D-12 | Source or sensitivity of CR acceptance rate | C3 |
| OQ-05 | OPEN | Suitability-probability levels (proposal P >= 0.9 / 0.5 / 0.1). | D-13 | Author verdict | C3 |
| OQ-06 | OPEN | Effective wind power density (f_land x rho). Source A uses 0.18 MW/km2 effective for wind versus 2.25 MW/km2 for solar. | D-10 (R2.1) | Literature table compiled in Command 11 | C3 |
| OQ-07 | OPEN | ZAF discount rate (11% vs 11.5%) and DOI/version inconsistency (20184266 vs 20344634) found in the Command 1 audit. | D-03 | Author check. Parameters become ranges in Command 12 | C3 |
| OQ-08 | OPEN | Observed generation by plant: scope beyond Brazil (ONS). | D-11 | Command 6 acquisition result | C3 |
| OQ-09 | RESOLVED by D-15 | Whether TOPSIS vector norms and ideal solutions are weighted by area. | D-15, D-16 | None: vector normalization removed | C4 |
| OQ-10 | RESOLVED (author, 2026-11-23) | `roads.min_bbox_coverage = 0.97`, fixed after observing the data (RUS = 0.9802); see D-05. | D-05 | none | C5 |
| OQ-11 | OPEN | India WDPA: reuse the Oct-2026 API extract in `GeoFREA_data` (193,478 features, simplified, mostly "Not Reported") or download the official extract (193,846 sites). | D-04, D-18 | Author verdict; DOWNLOAD_PLAN.md L-IND and DL-06 | C6a |
| OQ-12 | OPEN | India north edge: mask the area without GWA capacity factor (about 2.7%) and report it, or add another wind source. D-20 covers Russia only. | D-07 | Author verdict | C6a |

