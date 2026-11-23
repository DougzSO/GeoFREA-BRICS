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
| OQ-17 | RESOLVED (requirement) | Solar CAPEX and capacity factor must be on the same basis (DC or AC), with conversion by the declared DC/AC ratio if the cost source is AC. The PVOUT-based CF is DC (D-07). Author's full text received after C8 (2026-11-23). | D-07 | Command 12: basis of each CAPEX source and the DC/AC ratio with source (the ratio itself stays OPEN until sourced, Command 8b) | C8 |
| OQ-18 | OPEN | Parameters of Command 8 without a primary source, with provisional values from source A (see `config/parameters.yaml`): land-cover class scores by technology (Table S1 of the manuscript), slope limits by technology, TRI threshold, proximity decay distances (roads, grid, water), IUCN scores of the graded categories (see OQ-02) and `f_min` (proposal 0.1). | D-18, D-28 | Primary source or sensitivity range for each | C8; C8b compiled sources in `docs/PARAMETER_SOURCES.md`: of 76 parameter rows, 2 PROPOSED (wind power density, wind slope limit), 20 PARTIAL, 3 STRUCTURAL, 51 NO_SOURCE. The author decides each. |
| OQ-19 | RESOLVED -> D-29 | No pair with |rho| >= 0.8; criteria kept separate. See D-29. | D-10 | none | C8 |
| OQ-20 | RESOLVED -> D-30 (definition); values OPEN | Land-cover class score (TOPSIS criterion) is separated from the usable fraction of the class (availability). The usable fractions by class and technology and `f_min` stay OPEN until Command 8b. | D-28, D-30 | Sources and ranges in `docs/PARAMETER_SOURCES.md` | C8 |
| OQ-21 | OPEN | D-21 assigns the IEC class of each pixel by its mean wind speed at 100 m (reference speeds 10, 8.5, 7.5 m/s of IEC 61400-1). Davis et al. (2023) confirm the three GWA3 turbines (Vestas V112, V126, V136, 3.45 MW, hub 100 m; classes I, II, III) but say nothing about a mean-speed rule, and DTU's v3.3 release has separate IEC class layers from the Global Atlas of Siting Parameters (extreme wind, turbulence). Decide whether to keep the mean-speed rule or use the GASP class layers. | D-21 | IEC 61400-1 (ABNT reference) and Larsen et al. (2022) read; author verdict | C8b |
| OQ-22 | OPEN | Power density basis versus usable fractions (D-30): wind densities of 3 to 5 MW/km2 come from total project area (Denholm) or from suitable area (Hoogwijk, Eurek). Applying them to `A x f_avail` may double count the area reduction (or under count it). Confirm the basis before Command 12. Also `f_min` and the forest usable fraction interact: with forest 0.1 and `f_min` 0.1 the RUS wind eligible share moves from 50.8% to 86.5% while available area changes by 4%. | D-30 | Author verdict on basis and on `f_min` | C8b |
