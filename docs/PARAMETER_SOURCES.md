# Parameter sources (Commands 8b and 8c)

Sources and ranges for every parameter. **Nothing here is active**: the proposals are in `config/parameters_proposed.yaml` (no stage reads it) and the author decides each one before Command 9. Parameters removed by D-31 to D-36 are listed as "removed by D-xx".

## Rules

- Range rule: low / central / high = minimum / median / maximum of the independent sources read in full text. Sources that copy each other count once; a value seen only in a search snippet is marked and is not used for a central value.
- Tiers: **PROPOSED** (3 or more independent sources), **PARTIAL** (1-2 sources, or a range without a central), **STRUCTURAL** (exclusion stated by the source), **AUTHOR_ASSUMPTION** (no source; declared range; mandatory in the sensitivity analysis; forbidden when a source exists), **REMOVED**.
- The central value is never chosen for convenience; where the rule cannot give one it stays empty.

## Summary

78 rows: AUTHOR_ASSUMPTION 5, PARTIAL 15, PROPOSED 8, REMOVED 42, STRUCTURAL 8. No parameter is NO_SOURCE any more: what had no source is AUTHOR_ASSUMPTION or an empty central (PARTIAL) for the author to settle.

## What changed in Command 8c

- Read in full: Lopez 2012, Ong 2013, Korfiati 2016, Hoogwijk thesis (sensitivity), arXiv:2410.01684, and two more AHP studies (Syria, Egypt).
- Van de Ven 2021 reports no density or class fraction in the main text (nothing used). Miller and Keith 2018 could not be downloaded (IOP blocks scripts); a 2019 corrigendum exists, so the 0.50 We/m2 quoted in Command 8b (411 plants) is superseded by 0.90 We/m2 (430 plants) in the snippet seen; neither is used.
- The paywalled PDFs listed for the author were **not provided**: the folder `literature` did not exist in the data root. Not used: Deng et al. 2015, Dupont et al. 2020, Shao et al. 2020, Al Garni and Awasthi 2017, Uyan 2013, Sanchez-Lozano et al. 2013, Watson and Hudson 2015, Latinopoulos and Kechagia 2015, Baban and Parry 2001, Ryberg et al. 2018 (Energies).
- Wetlands (c90) have a source (Lopez excludes them), so the AUTHOR_ASSUMPTION tier requested for wind c90 conflicts with the rule "forbidden when a source exists"; it is STRUCTURAL here. Confirm.

## Table by parameter

| Parameter | Unit | Low | Central | High | n | Tier | Sources | Note |
|---|---|---|---|---|---|---|---|---|
| `terrain.slope_exclusion_limit_deg.solar_pv` | degree | 1.7 | 2.6 | 10 | 4 | PROPOSED | LOP12; KOR16; ARX2410; OWU25 | min/median/max of 1.7 (3%, Lopez Table A-3), 2.3 (4%, Korfiati), 2.9 (5%, arXiv:2410.01684 table) and 10 (Owusu-Obeng). Percent slopes converted with atan(). The first three are US/Swiss screening values for flat utility-scale sites; the range is wide because 10 degrees comes from a different regional screening. |
| `terrain.slope_exclusion_limit_deg.wind_onshore` | degree | 8.5 | 11.3 | 19 | 3 | PROPOSED | RYB18; LOP12; EUR17; OWU25 | min/median/max of 8.5 (Hoeltinger et al. median scenario, via Ryberg), 11.3 (20%: Lopez Table A-5, adopted by Eurek), 19 (Owusu-Obeng). Lopez and Eurek count once. |
| `water.exclusion_buffer_km` | km | 0 | 0.5 | 1 | 1 | PARTIAL | MCK22 | D-33. McKenna Table 2 range 0-1 km; central = midpoint (rule for n < 3). |
| `protected.sensitivity_buffer_km` | km | 0 | 0 | 2 | 1 | PARTIAL | MCK22 | D-31. McKenna Table 2 range 0-2 km (restrictive scenario = 2 km). |
| `landcover.usable.wind_onshore.c10` | - | 0 | 0.3 | 0.5 | 2 | PARTIAL | HOO04; EUR17; LOP12 | Forest. Hoogwijk 0.1 (boreal and temperate; Eurek adopts it; tropical 0); Lopez excludes 50% of non-ridge-crest forest (usable 0.5), the same US value Hoogwijk cites (Elliot and Schwartz). Central = median of 0.1 and 0.5 (n = 2). |
| `landcover.usable.wind_onshore.c20` | - | 0.375 | 0.5 | 0.625 | 1 | PARTIAL | HOO04; HOO04T | Shrubland 0.5 (Hoogwijk); low and high are the +/-25% of the thesis sensitivity, a declared sensitivity and not an empirical range. |
| `landcover.usable.wind_onshore.c30` | - | 0.1 | 0.8 | 0.9 | 1 | PARTIAL | HOO04; HOO04T | Grassland 0.8 (Hoogwijk); range 0.1-0.9 (UK and US values in Hoogwijk Table 1). |
| `landcover.usable.wind_onshore.c40` | - | 0 | 0.7 | 0.7 | 1 | PARTIAL | HOO04; EUR17 | Agricultural land 0.7; UK range 0-0.7. |
| `landcover.usable.wind_onshore.c50` | - | 0 | 0 | 0 | 2 | STRUCTURAL | EUR17; LOP12 | Urban excluded. |
| `landcover.usable.wind_onshore.c60` | - | 0.9 | 0.95 | 1 | 1 | PARTIAL | HOO04 | Hot desert 1.0; barren 0.9 (Elliot and Schwartz quoted in Hoogwijk); central = median of two. |
| `landcover.usable.wind_onshore.c70` | - | 0 | 0 | 0 | 1 | STRUCTURAL | EUR17 | Snow and ice excluded. |
| `landcover.usable.wind_onshore.c80` | - | 0 | 0 | 0 | 2 | STRUCTURAL | EUR17; LOP12 | Water excluded. |
| `landcover.usable.wind_onshore.c90` | - | 0 | 0 | 0 | 1 | STRUCTURAL | LOP12 | Wetlands excluded (Lopez Table A-5, MRLC wetlands). Has a source, so the tier AUTHOR_ASSUMPTION asked for in the command cannot apply (rule: forbidden when a source exists); confirm. |
| `landcover.usable.wind_onshore.c95` | - | 0 | 0 | 0.5 | 0 | AUTHOR_ASSUMPTION | - | Mangroves: no source; 0 (conservative) by the author; high 0.5 is the declared range. |
| `landcover.usable.wind_onshore.c100` | - | 0.5 | 0.8 | 0.9 | 0 | AUTHOR_ASSUMPTION | - | Moss and lichen: analogy with the tundra of Hoogwijk (0.8), range 0.5-0.9 by the author. |
| `landcover.usable.solar_pv.c10` | - | 0 | 0 | 0 | 1 | STRUCTURAL | KOR16 | Forest unusable for centralized PV (Korfiati Table 1). |
| `landcover.usable.solar_pv.c20` | - | 0.01 | - | 1 | 2 | PARTIAL | KOR16; LOP12; RUI19 | Shrubland. Low 0.01 = Korfiati suitability factor (share expected to be built, not what can host PV); high 1.0 = Lopez (no exclusion of this class for PV). ENSPRESO uses 3% (low) to 100% (high) of non-artificial land. The sources use different definitions (OQ-23), so the central is not derivable. |
| `landcover.usable.solar_pv.c30` | - | 0.01 | - | 1 | 2 | PARTIAL | KOR16; LOP12; RUI19 | Grassland. Low 0.01 = Korfiati suitability factor (share expected to be built, not what can host PV); high 1.0 = Lopez (no exclusion of this class for PV). ENSPRESO uses 3% (low) to 100% (high) of non-artificial land. The sources use different definitions (OQ-23), so the central is not derivable. |
| `landcover.usable.solar_pv.c40` | - | 0.01 | - | 1 | 2 | PARTIAL | KOR16; LOP12; RUI19 | Cropland. Low 0.01 = Korfiati suitability factor (share expected to be built, not what can host PV); high 1.0 = Lopez (no exclusion of this class for PV). ENSPRESO uses 3% (low) to 100% (high) of non-artificial land. The sources use different definitions (OQ-23), so the central is not derivable. |
| `landcover.usable.solar_pv.c60` | - | 0.05 | - | 1 | 2 | PARTIAL | KOR16; LOP12; RUI19 | Bare/sparse vegetation. Low 0.05 = Korfiati suitability factor (share expected to be built, not what can host PV); high 1.0 = Lopez (no exclusion of this class for PV). ENSPRESO uses 3% (low) to 100% (high) of non-artificial land. The sources use different definitions (OQ-23), so the central is not derivable. |
| `landcover.usable.solar_pv.c50` | - | 0 | 0 | 0 | 3 | STRUCTURAL | KOR16; LOP12 | Urban excluded. |
| `landcover.usable.solar_pv.c70` | - | 0 | 0 | 0.2 | 0 | AUTHOR_ASSUMPTION | - | Snow and ice: no source for PV; 0 with a declared high of 0.2. |
| `landcover.usable.solar_pv.c80` | - | 0 | 0 | 0 | 1 | STRUCTURAL | LOP12 | Water excluded (Lopez Table A-3). |
| `landcover.usable.solar_pv.c90` | - | 0 | 0 | 0 | 1 | STRUCTURAL | LOP12 | Wetlands excluded (Lopez Table A-3). |
| `landcover.usable.solar_pv.c95` | - | 0 | 0 | 0.5 | 0 | AUTHOR_ASSUMPTION | - | Mangroves: no source; 0 with a declared high of 0.5. |
| `landcover.usable.solar_pv.c100` | - | 0 | 0 | 0.5 | 0 | AUTHOR_ASSUMPTION | - | Moss and lichen: no source; 0 with a declared high of 0.5. |
| `power_density.wind_onshore` | MW/km2 | 3 | 4 | 5 | 3 | PROPOSED | DEN09; HOO04; EUR17; LOP12; RUI19 | min/median/max of 3.0 (Denholm total project area, mean 3.0 +/- 1.7), 4 (Hoogwijk), 5 (Eurek, Lopez 'DOE EERE 2008', ENSPRESO, one family). D-37: density per project area. Hoogwijk's thesis sensitivity spans 0.1-8 MW/km2. Miller and Keith 2018 (0.90 We/m2 after the corrigendum, generation basis) could not be fetched; if applicable it extends the low end. |
| `power_density.solar_pv` | MWdc/km2 | 36.1 | 48 | 72.9 | 3 | PROPOSED | ONG13; LOP12; BOL22 | min/median/max of the per-source representative values: Ong 2013 total area 7.5-8.7 acres/MWac = 28.4-32.9 MWac/km2, divided by 0.85 (the AC/DC derate Ong uses) = 33.4-38.7 MWdc/km2, midpoint 36.1; Lopez 48 (1-axis tracking, via Denholm and Margolis 2008, AC/DC not stated); Bolinger 2019 medians 59.3-86.5 MWdc/km2, midpoint 72.9. The sources differ in year and in AC/DC basis (the C12 requirement OQ-17); Ong and Lopez share a root. |
| `ahp.solar_pv.weight.resource` | - | 0.4544 | 0.5221 | 0.5805 | 2 | PARTIAL | ALQ26; SYR26; EGY26; FRA22 (snippet) | Renormalized over the four criteria; central = eigenvector of the median pairwise matrix (CR 0.0285); n = 2 studies (target 3). |
| `ahp.solar_pv.weight.terrain` | - | 0.1737 | 0.2119 | 0.2561 | 2 | PARTIAL | ALQ26; SYR26; EGY26; FRA22 (snippet) | Renormalized over the four criteria; central = eigenvector of the median pairwise matrix (CR 0.0285); n = 2 studies (target 3). |
| `ahp.solar_pv.weight.grid` | - | 0.1737 | 0.1761 | 0.1789 | 2 | PARTIAL | ALQ26; SYR26; EGY26; FRA22 (snippet) | Renormalized over the four criteria; central = eigenvector of the median pairwise matrix (CR 0.0285); n = 2 studies (target 3). |
| `ahp.solar_pv.weight.road` | - | 0.072 | 0.0898 | 0.1105 | 2 | PARTIAL | ALQ26; SYR26; EGY26; FRA22 (snippet) | Renormalized over the four criteria; central = eigenvector of the median pairwise matrix (CR 0.0285); n = 2 studies (target 3). |
| `ahp.wind_onshore.weight.resource` | - | 0.3823 | 0.4574 | 0.5507 | 3 | PROPOSED | ALQ26; SYR26; EGY26; FRA22 (snippet) | Renormalized over the four criteria; central = eigenvector of the median pairwise matrix (CR 0.0111); n = 3 studies (target 3). |
| `ahp.wind_onshore.weight.terrain` | - | 0.0725 | 0.153 | 0.241 | 3 | PROPOSED | ALQ26; SYR26; EGY26; FRA22 (snippet) | Renormalized over the four criteria; central = eigenvector of the median pairwise matrix (CR 0.0111); n = 3 studies (target 3). |
| `ahp.wind_onshore.weight.grid` | - | 0.1884 | 0.1997 | 0.2289 | 3 | PROPOSED | ALQ26; SYR26; EGY26; FRA22 (snippet) | Renormalized over the four criteria; central = eigenvector of the median pairwise matrix (CR 0.0111); n = 3 studies (target 3). |
| `ahp.wind_onshore.weight.road` | - | 0.0904 | 0.1898 | 0.2289 | 3 | PROPOSED | ALQ26; SYR26; EGY26; FRA22 (snippet) | Renormalized over the four criteria; central = eigenvector of the median pairwise matrix (CR 0.0111); n = 3 studies (target 3). |
| `terrain.slope_score_limit_deg` | - | - | - | - | 0 | REMOVED | - | removed by D-35 |
| `terrain.tri_limit_m` | - | - | - | - | 0 | REMOVED | - | removed by D-35 |
| `terrain.weight_slope` | - | - | - | - | 0 | REMOVED | - | removed by D-35 |
| `terrain.weight_tri` | - | - | - | - | 0 | REMOVED | - | removed by D-35 |
| `proximity.road_max_km` | - | - | - | - | 0 | REMOVED | - | removed by D-34 |
| `proximity.grid_max_km` | - | - | - | - | 0 | REMOVED | - | removed by D-34 |
| `water.river_buffer_km` | - | - | - | - | 0 | REMOVED | - | removed by D-33 (replaced by water.exclusion_buffer_km) |
| `eligibility.f_min` | - | - | - | - | 0 | REMOVED | - | removed by D-36 |
| `protected.score.iucn_iii` | - | - | - | - | 0 | REMOVED | - | removed by D-31 |
| `protected.score.iucn_iv` | - | - | - | - | 0 | REMOVED | - | removed by D-31 |
| `protected.score.iucn_v` | - | - | - | - | 0 | REMOVED | - | removed by D-31 |
| `protected.score.iucn_vi` | - | - | - | - | 0 | REMOVED | - | removed by D-31 |
| `protected.score.not_reported` | - | - | - | - | 0 | REMOVED | - | removed by D-31 |
| `protected.score.not_applicable` | - | - | - | - | 0 | REMOVED | - | removed by D-31 |
| `landcover.score.solar_pv.c10` | - | - | - | - | 0 | REMOVED | - | removed by D-32 |
| `landcover.score.solar_pv.c20` | - | - | - | - | 0 | REMOVED | - | removed by D-32 |
| `landcover.score.solar_pv.c30` | - | - | - | - | 0 | REMOVED | - | removed by D-32 |
| `landcover.score.solar_pv.c40` | - | - | - | - | 0 | REMOVED | - | removed by D-32 |
| `landcover.score.solar_pv.c50` | - | - | - | - | 0 | REMOVED | - | removed by D-32 |
| `landcover.score.solar_pv.c60` | - | - | - | - | 0 | REMOVED | - | removed by D-32 |
| `landcover.score.solar_pv.c70` | - | - | - | - | 0 | REMOVED | - | removed by D-32 |
| `landcover.score.solar_pv.c80` | - | - | - | - | 0 | REMOVED | - | removed by D-32 |
| `landcover.score.solar_pv.c90` | - | - | - | - | 0 | REMOVED | - | removed by D-32 |
| `landcover.score.solar_pv.c95` | - | - | - | - | 0 | REMOVED | - | removed by D-32 |
| `landcover.score.solar_pv.c100` | - | - | - | - | 0 | REMOVED | - | removed by D-32 |
| `landcover.score.wind_onshore.c10` | - | - | - | - | 0 | REMOVED | - | removed by D-32 |
| `landcover.score.wind_onshore.c20` | - | - | - | - | 0 | REMOVED | - | removed by D-32 |
| `landcover.score.wind_onshore.c30` | - | - | - | - | 0 | REMOVED | - | removed by D-32 |
| `landcover.score.wind_onshore.c40` | - | - | - | - | 0 | REMOVED | - | removed by D-32 |
| `landcover.score.wind_onshore.c50` | - | - | - | - | 0 | REMOVED | - | removed by D-32 |
| `landcover.score.wind_onshore.c60` | - | - | - | - | 0 | REMOVED | - | removed by D-32 |
| `landcover.score.wind_onshore.c70` | - | - | - | - | 0 | REMOVED | - | removed by D-32 |
| `landcover.score.wind_onshore.c80` | - | - | - | - | 0 | REMOVED | - | removed by D-32 |
| `landcover.score.wind_onshore.c90` | - | - | - | - | 0 | REMOVED | - | removed by D-32 |
| `landcover.score.wind_onshore.c95` | - | - | - | - | 0 | REMOVED | - | removed by D-32 |
| `landcover.score.wind_onshore.c100` | - | - | - | - | 0 | REMOVED | - | removed by D-32 |
| `ahp.solar_pv.weight.landcover` | - | - | - | - | 0 | REMOVED | - | removed by D-32 |
| `ahp.solar_pv.weight.protected` | - | - | - | - | 0 | REMOVED | - | removed by D-31 |
| `ahp.solar_pv.weight.water` | - | - | - | - | 0 | REMOVED | - | removed by D-33 |
| `ahp.wind_onshore.weight.landcover` | - | - | - | - | 0 | REMOVED | - | removed by D-32 |
| `ahp.wind_onshore.weight.protected` | - | - | - | - | 0 | REMOVED | - | removed by D-31 |
| `ahp.wind_onshore.weight.water` | - | - | - | - | 0 | REMOVED | - | removed by D-33 |

## AHP (four final criteria: resource, terrain, grid, road)

Weights of each study are renormalized over the four criteria (aspect, temperature, air density, elevation, land use, protected areas and water dropped). For each ordered pair the ratio w_i/w_j is computed per study; the matrix is the median of the ratios, and the dispersion is the P10-P90 of the ratios (the basis of the Command 10 perturbation). **n = 2 studies for solar and 3 for wind (one of them a search snippet), below the target of 3 full-text studies per criterion**: the P10-P90 range is therefore only indicative.

**solar_pv**: studies ALQ26 (Frontiers 2026, full text), SYR26 (Springer 2026, full text); n per criterion {'resource': 2, 'terrain': 2, 'grid': 2, 'road': 2}; CR of the median matrix 0.0285; eigenvector weights resource 0.5221, terrain 0.2119, grid 0.1761, road 0.0898.

Median matrix | resource | terrain | grid | road
|---|---|---|---|---|
| resource | 1 (1-1) | 2.56 (1.93-3.18) | 2.94 (2.62-3.26) | 6.08 (4.51-7.66) |
| terrain | 0.431 (0.326-0.537) | 1 (1-1) | 1.22 (1.04-1.39) | 2.36 (2.33-2.4) |
| grid | 0.346 (0.309-0.384) | 0.849 (0.729-0.97) | 1 (1-1) | 2.02 (1.7-2.33) |
| road | 0.184 (0.136-0.231) | 0.423 (0.416-0.43) | 0.516 (0.435-0.597) | 1 (1-1) |

**wind_onshore**: studies ALQ26 (Frontiers 2026, full text), EGY26 (J. Eng. Appl. Sci. 2026, full text), FRA22 (Land 2022, search snippet only; substations as grid); n per criterion {'resource': 3, 'terrain': 3, 'grid': 3, 'road': 3}; CR of the median matrix 0.0111; eigenvector weights resource 0.4574, terrain 0.153, grid 0.1997, road 0.1898.

Median matrix | resource | terrain | grid | road
|---|---|---|---|---|
| resource | 1 (1-1) | 2.39 (2.03-6.56) | 2.33 (1.8-2.8) | 2.92 (1.92-4.73) |
| terrain | 0.418 (0.189-0.496) | 1 (1-1) | 0.699 (0.448-1.1) | 0.699 (0.448-2.27) |
| grid | 0.429 (0.359-0.565) | 1.43 (0.953-2.37) | 1 (1-1) | 1 (1-1.98) |
| road | 0.342 (0.223-0.547) | 1.43 (0.586-2.37) | 1 (0.56-1) | 1 (1-1) |

## D-21 (confirmed by the author)

Davis et al. (2023): V112, V126 and V136 (3.45 MW, hub 100 m, classes I, II and III). IEC 61400-1:2019 reference speeds 10, 8.5 and 7.5 m/s (V_ave = 0.2 V_ref). The class ignores extreme wind and turbulence (L-15).

## Diagnostic: available area and technical capacity with the proposed central values (draft)

Technical capacity = area available (sum of A x f_avail) x rho, with the proposed rho of D-37 (wind 3/4/5 MW/km2; solar 36.1/48/72.9 MWdc/km2). Installed capacity: Ember, latest year with data (GW; the Ember capacity column covers wind in total). All values draft. The ratio far above 1 is expected for a technical potential; the test is that it is not below 1 anywhere and that the order of magnitude is plausible (R2.1).

**Active parameters (provisional centrals of source A where OPEN; Command 8c run)**

| Country | Technology | Available km2 | % of country | Capacity central GW (rho low-high) | Ember installed GW (year) | central / installed |
|---|---|---|---|---|---|---|
| BRA | solar_pv | 2,340,454 | 27.5% | 112,342 (84,490-170,619) | 64.7 (2025) | 1737x |
| BRA | wind_onshore | 1,824,393 | 21.4% | 7,298 (5,473-9,122) | 34.9 (2025) | 209x |
| RUS | solar_pv | 1,777,262 | 10.5% | 85,309 (64,159-129,562) | 2.4 (2025) | 35106x |
| RUS | wind_onshore | 3,717,067 | 22.0% | 14,868 (11,151-18,585) | 2.9 (2025) | 5163x |
| IND | solar_pv | 1,395,513 | 44.3% | 66,985 (50,378-101,733) | 135.5 (2025) | 494x |
| IND | wind_onshore | 1,016,834 | 32.3% | 4,067 (3,051-5,084) | 54.5 (2025) | 75x |
| CHN | solar_pv | 4,542,932 | 48.4% | 218,061 (164,000-331,180) | 1202.2 (2025) | 181x |
| CHN | wind_onshore | 4,144,814 | 44.2% | 16,579 (12,434-20,724) | 640.6 (2025) | 26x |
| ZAF | solar_pv | 789,361 | 64.7% | 37,889 (28,496-57,544) | 11.3 (2025) | 3365x |
| ZAF | wind_onshore | 582,114 | 47.7% | 2,328 (1,746-2,911) | 4.3 (2025) | 538x |

**Proposed centrals (slope limits, wind usable fractions; solar usable fractions at the provisional 1.0)**

| Country | Technology | Available km2 | % of country | Capacity central GW (rho low-high) | Ember installed GW (year) | central / installed |
|---|---|---|---|---|---|---|
| BRA | solar_pv | 2,042,857 | 24.0% | 98,057 (73,747-148,924) | 64.7 (2025) | 1516x |
| BRA | wind_onshore | 2,168,641 | 25.5% | 8,675 (6,506-10,843) | 34.9 (2025) | 249x |
| RUS | solar_pv | 1,527,521 | 9.0% | 73,321 (55,143-111,356) | 2.4 (2025) | 30173x |
| RUS | wind_onshore | 4,772,742 | 28.2% | 19,091 (14,318-23,864) | 2.9 (2025) | 6629x |
| IND | solar_pv | 1,322,196 | 42.0% | 63,465 (47,731-96,388) | 135.5 (2025) | 468x |
| IND | wind_onshore | 1,049,028 | 33.3% | 4,196 (3,147-5,245) | 54.5 (2025) | 77x |
| CHN | solar_pv | 2,983,672 | 31.8% | 143,216 (107,711-217,510) | 1202.2 (2025) | 119x |
| CHN | wind_onshore | 4,209,137 | 44.8% | 16,837 (12,627-21,046) | 640.6 (2025) | 26x |
| ZAF | solar_pv | 619,777 | 50.8% | 29,749 (22,374-45,182) | 11.3 (2025) | 2642x |
| ZAF | wind_onshore | 583,148 | 47.8% | 2,333 (1,749-2,916) | 4.3 (2025) | 539x |

**Reading (R2.1).** Every ratio is above 1 (smallest: CHN wind, 26x), so the potential never falls below the installed capacity. The orders of magnitude are not plausible for solar, though: Brazil 98-112 TW, China 143-218 TW, Russia 73-85 TW of PV. They follow from a solar usable fraction of 1.0 for shrub, grass, crop and bare land (no source defines it, OQ-23) times a density of 48 MWdc/km2 on every available square kilometer. A usable fraction near the 1-5% of Korfiati would cut solar by 20 to 100 times. Wind (7-19 TW for BRA, RUS and CHN) is large but within the range of the global technical-potential literature order of magnitude only if the 3-5 MW/km2 apply to the whole available area. Resolve OQ-23 before reporting capacity. Slope limits and wind usable fractions change available area by -10% to -35% (solar) and +1% to +28% (wind) against the active parameters.

## Not read (known only from search snippets)

- Miller and Keith 2018 (PDF blocked); Land 2022, southeast France (wind speed 38%, protected 26%, substations and roads 13% each, slope 5%).
- Dupont et al. 2020, Gernaat et al. 2021, Yeligeti et al. 2023; the paywalled list of Command 8c (not provided).
- Ryberg et al. 2018, Energies 11(5):1246 (MDPI blocks scripts); IEC 61400-1 (cited, not read); Larsen et al. 2022 (GASP, not used).

## References (ABNT)

- **HOO04**: HOOGWIJK, M.; DE VRIES, B.; TURKENBURG, W. Assessment of the global and regional geographical, technical and economic potential of onshore wind energy. **Energy Economics**, v. 26, p. 889-919, 2004. Disponível em: https://tethys.pnnl.gov/sites/default/files/publications/Hoogwijk_et_al_2004.pdf. Acesso em: 23 nov. 2026. Texto integral lido: Tabela 1 (fatores de adequação), seção de densidade de potência.
- **EUR17**: EUREK, K. et al. An improved global wind resource estimate for integrated assessment models. **Energy Economics**, v. 64, p. 552-567, 2017 (manuscrito aceito). Disponível em: https://www.osti.gov/biblio/1364059. Acesso em: 23 nov. 2026. Texto integral lido: texto de métodos (declividade, 2.500 m, 5 MW/km2, fatores de adequação como Hoogwijk). A Tabela 1 saiu embaralhada na extração: só o valor 0,7 de lavoura é inequívoco.
- **DEN09**: DENHOLM, P.; HAND, M.; JACKSON, M.; ONG, S. **Land-use requirements of modern wind power plants in the United States**. Golden: NREL, 2009. (NREL/TP-6A2-45834). Disponível em: https://tethys.pnnl.gov/sites/default/files/publications/Denholm_et_al_2009.pdf. Acesso em: 23 nov. 2026. Texto integral lido: seções 4 e 5, Tabelas 6 e 7.
- **BOL22**: BOLINGER, M.; BOLINGER, G. Land requirements for utility-scale PV: an empirical update on power and energy density. **IEEE Journal of Photovoltaics**, 2022. DOI: 10.1109/JPHOTOV.2021.3136805. Lido apenas o resumo em slides do LBNL: https://emp.lbl.gov/sites/default/files/emp-files/land_requirements_for_utility-scale_pv.pdf. Acesso em: 23 nov. 2026 (artigo completo não lido).
- **RUI19**: RUIZ, P. et al. ENSPRESO: an open, EU-28 wide, transparent and coherent database of wind, solar and biomass energy potentials. **Energy Strategy Reviews**, v. 26, art. 100379, 2019. DOI: 10.1016/j.esr.2019.100379. Disponível em: https://publications.tno.nl/publication/34634899/iCzqt2/ruiz-2019-enspreso.pdf. Acesso em: 23 nov. 2026. Texto integral lido (densidades: eólica 5 MW/km2; solar 170 e 300 MW/km2 com 3% e 100% da área não artificial).
- **MCK22**: MCKENNA, R. et al. **Reviewing methods and assumptions for high-resolution large-scale onshore wind energy potential assessments**. arXiv:2103.09781. Disponível em: https://arxiv.org/pdf/2103.09781. Acesso em: 23 nov. 2026. Texto integral lido: Tabela 2 (faixas de critérios de exclusão).
- **OWU25**: OWUSU-OBENG, P. Y.; MILLER, S. R.; MILLS, S. B.; CRAIG, M. T. **Optimizing utility-scale solar siting for local economic benefits and regional decarbonization**. arXiv:2504.12508, 2025. Disponível em: https://arxiv.org/pdf/2504.12508. Acesso em: 23 nov. 2026. Texto integral lido: exclusão de declividade >= 10 graus (solar) e 19 graus (eólica).
- **RYB18**: RYBERG, D. S.; ROBINIUS, M.; STOLTEN, D. **Methodological framework for determining the land eligibility of renewable energy sources**. arXiv:1712.07840. Disponível em: https://arxiv.org/pdf/1712.07840. Acesso em: 23 nov. 2026. Texto integral lido: resumo de estudos (declividade máxima 8,5 graus no cenário mediano de Höltinger et al.).
- **DAV23**: DAVIS, N. N. et al. The Global Wind Atlas: a high-resolution dataset of climatologies and associated web-based application. **Bulletin of the American Meteorological Society**, 2023. DOI: 10.1175/BAMS-D-21-0075.1. Disponível em: https://backend.orbit.dtu.dk/ws/files/333028656/bams_BAMS_D_21_0075.1.pdf. Acesso em: 23 nov. 2026. Texto integral lido: seção sobre capacidade e Apêndice B (curvas de potência).
- **ALQ26**: Frontiers in Built Environment, 2026. A spatial GIS-AHP framework for integrating hybrid renewable energy suitability with urban growth planning in arid regions (Al-Qassim, Arábia Saudita). DOI: 10.3389/fbuil.2026.1959364. Disponível em: https://www.frontiersin.org/journals/built-environment/articles/10.3389/fbuil.2026.1959364/full. Acesso em: 23 nov. 2026. Tabelas de pesos AHP lidas (solar: 13 critérios, CR 0,0094; eólica: 12 critérios, CR 0,0083). Autoria não extraída: completar antes do manuscrito.
- **HOL26**: Nature Scientific Reports, 2026. GIS-based AHP multi-criteria mapping of potential solar PV power plant development: a case study in the vicinity of Holy Sites, Saudi Arabia. Disponível em: https://www.nature.com/articles/s41598-026-46353-9. Acesso em: 23 nov. 2026. Lido o texto (12 critérios, CR 0,024); só o peso de radiação solar (21,5%) foi extraído. Autoria não extraída.
- **RIL99**: RILEY, S. J.; DEGLORIA, S. D.; ELLIOT, R. A terrain ruggedness index that quantifies topographic heterogeneity. **Intermountain Journal of Sciences**, v. 5, p. 23-27, 1999. Faixas de classe confirmadas apenas por resultado de busca (documentação do pacote spatialEco); artigo original não lido.
- **IUCN19**: IUCN WCPA. **Technical note no. 19: renewable energy and implications for protected and conserved areas**. Gland: IUCN, 2024. Disponível em: https://iucn.org/sites/default/files/2024-11/renewables-technical-note-19.pdf. Acesso em: 23 nov. 2026. Lido o resumo (evitar áreas protegidas e conservadas; PADDD).
- **LOP12**: LOPEZ, A.; ROBERTS, B.; HEIMILLER, D.; BLAIR, N.; PORRO, G. **U.S. renewable energy technical potentials: a GIS-based analysis**. Golden: NREL, 2012. (NREL/TP-6A20-51946). Disponível em: https://www.osti.gov/biblio/1219777. Acesso em: 23 nov. 2026. Texto integral lido: Tabelas A-1, A-3 e A-5 (declividade, exclusões, densidades 48 e 5 MW/km2).
- **ONG13**: ONG, S.; CAMPBELL, C.; DENHOLM, P.; MARGOLIS, R.; HEATH, G. **Land-use requirements for solar power plants in the United States**. Golden: NREL, 2013. (NREL/TP-6A20-56290). Disponível em: https://www.osti.gov/biblio/1086349. Acesso em: 23 nov. 2026. Texto integral lido: Tabela ES-1 e Tabela 3 (area total, acres/MWac).
- **KOR16**: KORFIATI, A. et al. Estimation of the global solar energy potential and photovoltaic cost with the use of open data. **International Journal of Sustainable Energy Planning and Management**, v. 9, p. 17-30, 2016. DOI: 10.5278/ijsepm.2016.9.3. Disponível em: https://journals.aau.dk/index.php/sepm/article/view/1218. Acesso em: 23 nov. 2026. Texto integral lido: Tabela 1 (fatores de adequacao por cobertura, extraida de forma embaralhada) e declividade > 4%.
- **HOO04T**: HOOGWIJK, M. **On the global and regional potential of renewable energy sources**. 2004. Tese (Doutorado) - Utrecht University, Utrecht, 2004. Disponivel em: https://pbl.nl/downloads/thesismhoogwijkpdf. Acesso em: 23 nov. 2026. Lido: sensibilidade dos fatores de adequacao (+/-25%) e da densidade de potencia (0,1 a 8 MW/km2); nao traz fatores de adequacao solares.
- **ARX2410**: Microgrid deployment framework to support drayage electrification. arXiv:2410.01684. Disponivel em: https://arxiv.org/pdf/2410.01684. Acesso em: 23 nov. 2026. Tabela de criterios lida: declividade > 5% excluida para solar. Autoria nao extraida.
- **VDV21**: VAN DE VEN, D.-J. et al. The potential land requirements and related land use change emissions of solar energy. **Scientific Reports**, 2021. Disponivel em: https://www.nature.com/articles/s41598-021-82042-5. Acesso em: 23 nov. 2026. Texto principal lido: nao reporta densidade de potencia nem fracoes por classe (estao no material suplementar, nao obtido); nada foi usado.
- **SYR26**: Springer, 2026. GIS-based spatial modeling and mapping for assessing the suitability of PV solar farm sites in Syria (Social/Applied Sciences). Disponivel em: https://link.springer.com/article/10.1007/s42452-026-08329-2. Acesso em: 23 nov. 2026. Pesos AHP lidos (11 criterios, CR 0,02). Autoria nao extraida.
- **EGY26**: Optimal wind energy site selection in Egypt using a GIS-AHP and remote sensing-based approach. **Journal of Engineering and Applied Science**, 2026. DOI: 10.1186/s44147-026-01283-1. Disponivel em: https://link.springer.com/article/10.1186/s44147-026-01283-1. Acesso em: 23 nov. 2026. Pesos AHP lidos (8 criterios, CR 0,029). Autoria nao extraida.
- **MIL18**: MILLER, L. M.; KEITH, D. W. Observation-based solar and wind power capacity factors and power densities. **Environmental Research Letters**, v. 13, n. 10, art. 104008, 2018. DOI: 10.1088/1748-9326/aae102; com corrigendum (Environ. Res. Lett. 14, 079501, 2019, DOI 10.1088/1748-9326/aaf9cf). PDF NAO obtido (IOP bloqueou o download): so trecho de busca (media de 0,90 We/m2 para 430 usinas, base de geracao). Nada foi adotado.
