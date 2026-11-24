# Parameter sources (Commands 8b, 8c and 8d)

Sources and ranges for every parameter. **Nothing here is active**: the proposals are in `config/parameters_proposed.yaml` (no stage reads it) and the author decides each one before Command 9. Parameters removed by D-31 to D-36 are listed as "removed by D-xx".

## Rules

- Range rule: low / central / high = minimum / median / maximum of the independent sources read in full text (one representative value per source). Sources that copy each other count once; a value seen only in a search snippet is marked and is not used for a central value.
- Tiers: **PROPOSED** (3 or more independent sources), **PARTIAL** (1-2 sources), **STRUCTURAL** (exclusion stated by a source; 0 or 1), **AUTHOR_ASSUMPTION** (no source; declared range; mandatory in the sensitivity analysis; forbidden when a source exists), **REMOVED**.
- Usable fraction (D-38): the share of the class area that can host projects once competing uses are considered (Hoogwijk et al. 2004), the same definition for solar and wind. The exclusion-only basis (Lopez 2012: compatible class = 1) is a reference ceiling, never a central; the share expected to be built (Korfiati 2016) is another concept and is not used.

## Summary

78 rows: AUTHOR_ASSUMPTION 4, PARTIAL 11, PROPOSED 12, REMOVED 42, STRUCTURAL 9. No parameter is NO_SOURCE: what has no source is AUTHOR_ASSUMPTION.

## What changed in Command 8d

- PDFs read from the author's `literature\paywall` folder (sha256 in `manifests/literature_manifest.csv`): Deng 2015, Dupont 2020, Al Garni and Awasthi 2017, Sanchez-Lozano 2013, Latinopoulos and Kechagia 2015, Shao 2020, Ryberg 2018, Miller and Keith 2018 with its corrigendum, and the file named `Baban_2001.pdf`, which is Panagiotidou, Xydis and Koroneos 2016 (Resources 5:24), not Baban and Parry 2001.
- **Not usable**: `Karen_2022.pdf` is Lourdes et al. 2022 (Landscape and Urban Planning 226:104500), urban green infrastructure in Malaysia, with no solar or wind siting weights; it was supplied to replace Watson and Hudson 2015, but it cannot. **Not supplied**: Uyan 2013 (not in the folder). Ryberg 2018 and Shao 2020 carry no AHP weights (context only).
- Solar usable fractions now have two independent sources (Deng 2015, Dupont 2020): tier PARTIAL, central = median of the two. Values are 1-10%, two orders below the Lopez ceiling of 1.0.
- Wind usable fractions gain Deng 2015 as a second or third source. Wind power density gains Miller and Keith (corrigendum) as the low end (2.8 MW/km2). Slope limits gain Deng and Dupont.
- AHP: solar n = 4 (Frontiers 2026, Syria 2026, Al Garni 2017, Sanchez-Lozano 2013); wind n = 4 studies, but only 3 cover resource, 2 cover grid (below the target for grid).

## Table by parameter

| Parameter | Unit | Low | Central | High | n | Tier | Sources | Note |
|---|---|---|---|---|---|---|---|---|
| `terrain.slope_exclusion_limit_deg.solar_pv` | degree | 1.72 | 6.43 | 16.7 | 6 | PROPOSED | LOP12; KOR16; ARX2410; OWU25; DEN15; DUP20 | min/median/max of 1.7 (3%, Lopez Table A-3), 2.3 (4%, Korfiati), 2.9 (5%, arXiv:2410.01684), 10 (Owusu-Obeng), 15 (Deng 2015, PV and wind, p. 241) and 16.7 (30%, Dupont 2020). Percent slopes converted with atan(). The three low values are screening limits for flat utility-scale sites; Deng and Dupont are global assessments with permissive limits, so the range is wide. |
| `terrain.slope_exclusion_limit_deg.wind_onshore` | degree | 8.5 | 13.15 | 19 | 4 | PROPOSED | RYB18; LOP12; EUR17; OWU25; DEN15 | min/median/max of 8.5 (Hoeltinger et al. median scenario, via Ryberg), 11.3 (20%: Lopez Table A-5, adopted by Eurek; count once), 19 (Owusu-Obeng) and 15 (Deng 2015, p. 241). |
| `water.exclusion_buffer_km` | km | 0 | 0.5 | 1 | 1 | PARTIAL | MCK22 | D-33 corrected in Command 8d: buffer on water bodies only (HydroLAKES); rivers are not buffered. McKenna Table 2 range 0-1 km; central = midpoint (rule for n < 3). |
| `protected.sensitivity_buffer_km` | km | 0 | 0 | 2 | 1 | PARTIAL | MCK22 | D-31. McKenna Table 2 range 0-2 km (restrictive scenario = 2 km). |
| `landcover.usable.wind_onshore.c10` | - | 0.01 | 0.1 | 0.5 | 3 | PROPOSED | HOO04; LOP12; DEN15 | Forest. Hoogwijk 0.1 (boreal/temperate; tropical 0), Lopez 0.5 (non-ridge-crest forest), Deng 0.01 (Table 2, medium case; its low-high cases 0.005-0.02). Eurek adopts Hoogwijk (not independent). |
| `landcover.usable.wind_onshore.c20` | - | 0.06 | 0.28 | 0.5 | 2 | PARTIAL | HOO04; DEN15 | Shrubland. Hoogwijk 0.5; Deng has no shrub class: mapped to its grassland/agriculture/desert/barren group (0.06, medium case; low-high 0.03-0.20), a mapping by analogy. |
| `landcover.usable.wind_onshore.c30` | - | 0.06 | 0.43 | 0.8 | 2 | PARTIAL | HOO04; DEN15 | Grassland. Hoogwijk 0.8; Deng 0.06 (Table 2, class group above). Hoogwijk's own range is 0.1-0.9; Deng low-high 0.03-0.20. |
| `landcover.usable.wind_onshore.c40` | - | 0.06 | 0.38 | 0.7 | 2 | PARTIAL | HOO04; DEN15 | Cropland. Hoogwijk 0.7 (UK range 0-0.7); Deng 0.06 (same class group). |
| `landcover.usable.wind_onshore.c50` | - | 0 | 0 | 0 | 3 | STRUCTURAL | EUR17; LOP12; DEN15 | Urban excluded. |
| `landcover.usable.wind_onshore.c60` | - | 0.06 | 0.505 | 0.95 | 2 | PARTIAL | HOO04; DEN15 | Bare / sparse vegetation. Hoogwijk 0.95 (median of desert 1.0 and barren 0.9); Deng 0.06 (barren and desert in the same class group). |
| `landcover.usable.wind_onshore.c70` | - | 0 | 0 | 0 | 2 | STRUCTURAL | EUR17; DEN15 | Snow and ice excluded (Deng p. 241: ice excluded for all technologies). |
| `landcover.usable.wind_onshore.c80` | - | 0 | 0 | 0 | 3 | STRUCTURAL | EUR17; LOP12; DEN15 | Water excluded. |
| `landcover.usable.wind_onshore.c90` | - | 0 | 0 | 0 | 1 | STRUCTURAL | LOP12 | Wetlands excluded (Lopez Table A-5). Closes OQ-24 (author, 2026-11-23). |
| `landcover.usable.wind_onshore.c95` | - | 0 | 0 | 0.5 | 0 | AUTHOR_ASSUMPTION | - | Mangroves: no source; 0 (conservative) by the author; high 0.5 is the declared range. |
| `landcover.usable.wind_onshore.c100` | - | 0.5 | 0.8 | 0.9 | 0 | AUTHOR_ASSUMPTION | - | Moss and lichen: analogy with the tundra of Hoogwijk (0.8), range 0.5-0.9 by the author. |
| `landcover.usable.solar_pv.c10` | - | 0 | 0 | 0 | 2 | STRUCTURAL | DEN15; DUP20 | Forest excluded for solar (Deng p. 241; Dupont Table 2: forests 0). |
| `landcover.usable.solar_pv.c20` | - | 0.01 | 0.055 | 0.1 | 2 | PARTIAL | DEN15; DUP20 | Shrubland. Deng has no shrub class: grassland/barren group by analogy (0.01, medium case; low-high 0.005-0.05). Dupont: shrubland 0.10. |
| `landcover.usable.solar_pv.c30` | - | 0.01 | 0.055 | 0.1 | 2 | PARTIAL | DEN15; DUP20 | Grassland. Deng grassland/barren group 0.01 (low-high 0.005-0.05, Table 2); Dupont: sparse vegetation, grassland, barren 0.10. |
| `landcover.usable.solar_pv.c40` | - | 0.005 | 0.0525 | 0.1 | 2 | PARTIAL | DEN15; DUP20 | Cropland. Deng agriculture 0.005 (low-high 0.001-0.05); Dupont: croplands 0.10 (mosaic vegetation-croplands 0.05). |
| `landcover.usable.solar_pv.c50` | - | 0 | 0 | 0 | 3 | STRUCTURAL | DEN15; DUP20; LOP12 | Urban excluded. |
| `landcover.usable.solar_pv.c60` | - | 0.03 | 0.065 | 0.1 | 2 | PARTIAL | DEN15; DUP20 | Bare / sparse vegetation. Deng: midpoint of barren land 0.01 and desert 0.05 (WorldCover bare/sparse covers both; low-high 0.005-0.15); Dupont: barren 0.10. |
| `landcover.usable.solar_pv.c70` | - | 0 | 0 | 0 | 1 | STRUCTURAL | DEN15 | Snow and ice excluded for all technologies (Deng p. 241). |
| `landcover.usable.solar_pv.c80` | - | 0 | 0 | 0 | 3 | STRUCTURAL | DEN15; DUP20; LOP12 | Water excluded. |
| `landcover.usable.solar_pv.c90` | - | 0 | 0 | 0 | 1 | STRUCTURAL | LOP12 | Wetlands excluded (Lopez Table A-3). |
| `landcover.usable.solar_pv.c95` | - | 0 | 0 | 0.5 | 0 | AUTHOR_ASSUMPTION | - | Mangroves: no source; 0 with a declared high of 0.5. |
| `landcover.usable.solar_pv.c100` | - | 0 | 0 | 0.5 | 0 | AUTHOR_ASSUMPTION | - | Moss and lichen: no source; 0 with a declared high of 0.5. |
| `power_density.wind_onshore` | MW/km2 | 2.8 | 3.5 | 5 | 4 | PROPOSED | MIL18; DEN09; HOO04; EUR17; LOP12; RUI19 | min/median/max of 2.8 (Miller and Keith 2018 corrigendum: mean installed capacity density of 430 US plants in 2016, Voronoi area per project; direct, no conversion needed. The 0.90 We/m2 on a generation basis divided by the 34.9% capacity factor gives 2.6 MW/km2, consistent), 3.0 (Denholm total project area), 4 (Hoogwijk), 5 (Eurek, Lopez 'DOE EERE 2008', ENSPRESO, one family). D-37: density per project area. The US sample is the only observation-based one; Hoogwijk's thesis sensitivity spans 0.1-8 MW/km2. |
| `power_density.solar_pv` | MWdc/km2 | 36.1 | 48 | 72.9 | 3 | PROPOSED | ONG13; LOP12; BOL22 | min/median/max of the per-source representative values: Ong 2013 total area 7.5-8.7 acres/MWac = 28.4-32.9 MWac/km2, divided by 0.85 (the AC/DC derate Ong uses) = 33.4-38.7 MWdc/km2, midpoint 36.1; Lopez 48 (1-axis tracking, via Denholm and Margolis 2008, AC/DC not stated); Bolinger 2019 medians 59.3-86.5 MWdc/km2, midpoint 72.9. The sources differ in year and in AC/DC basis (the C12 requirement OQ-17); Ong and Lopez share a root. Miller and Keith 2018 is not used for solar: its solar density comes from a fixed capacity-density estimate, not an observation, and is on a different basis. |
| `ahp.solar_pv.weight.resource` | - | 0.3313 | 0.5073 | 0.5805 | 4 | PROPOSED | ALQ26; SYR26; ALG17; SLZ13 | Eigenvector of the median pairwise matrix (CR 0.0016); low/high = min/max of the 4 studies that cover all four criteria, renormalized; n = 4 studies cover this criterion (target 3). |
| `ahp.solar_pv.weight.terrain` | - | 0.156 | 0.226 | 0.2646 | 4 | PROPOSED | ALQ26; SYR26; ALG17; SLZ13 | Eigenvector of the median pairwise matrix (CR 0.0016); low/high = min/max of the 4 studies that cover all four criteria, renormalized; n = 4 studies cover this criterion (target 3). |
| `ahp.solar_pv.weight.grid` | - | 0.138 | 0.181 | 0.453 | 4 | PROPOSED | ALQ26; SYR26; ALG17; SLZ13 | Eigenvector of the median pairwise matrix (CR 0.0016); low/high = min/max of the 4 studies that cover all four criteria, renormalized; n = 4 studies cover this criterion (target 3). |
| `ahp.solar_pv.weight.road` | - | 0.0597 | 0.0856 | 0.1105 | 4 | PROPOSED | ALQ26; SYR26; ALG17; SLZ13 | Eigenvector of the median pairwise matrix (CR 0.0016); low/high = min/max of the 4 studies that cover all four criteria, renormalized; n = 4 studies cover this criterion (target 3). |
| `ahp.wind_onshore.weight.resource` | - | 0.3823 | 0.4135 | 0.4679 | 3 | PROPOSED | ALQ26; EGY26; LAT15; PAN16 | Eigenvector of the median pairwise matrix (CR 0.0078); low/high = min/max of the 2 studies that cover all four criteria, renormalized; n = 3 studies cover this criterion (target 3). |
| `ahp.wind_onshore.weight.terrain` | - | 0.1599 | 0.1811 | 0.241 | 4 | PROPOSED | ALQ26; EGY26; LAT15; PAN16 | Eigenvector of the median pairwise matrix (CR 0.0078); low/high = min/max of the 2 studies that cover all four criteria, renormalized; n = 4 studies cover this criterion (target 3). |
| `ahp.wind_onshore.weight.grid` | - | 0.2008 | 0.2242 | 0.2289 | 2 | PARTIAL | ALQ26; EGY26; LAT15; PAN16 | Eigenvector of the median pairwise matrix (CR 0.0078); low/high = min/max of the 2 studies that cover all four criteria, renormalized; n = 2 studies cover this criterion (target 3). BELOW the target of 3. |
| `ahp.wind_onshore.weight.road` | - | 0.0904 | 0.1811 | 0.2289 | 4 | PROPOSED | ALQ26; EGY26; LAT15; PAN16 | Eigenvector of the median pairwise matrix (CR 0.0078); low/high = min/max of the 2 studies that cover all four criteria, renormalized; n = 4 studies cover this criterion (target 3). |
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

## Correspondence of source classes to WorldCover (usable fractions)

| WorldCover class | Deng 2015 (GLCC; Table 2, p. 242) | Dupont 2020 (GlobCover; Table 2, p. 3) | Lopez 2012 (NLCD/MRLC) | Mapping note |
|---|---|---|---|---|
| c10 Tree cover | Forest | Forests | Forest | Direct |
| c20 Shrubland | no class (grassland/barren group, by analogy) | Shrubland | Shrub | Deng by analogy |
| c30 Grassland | Grassland | Sparse vegetation, grassland, barren | Grassland | Direct |
| c40 Cropland | Agriculture | Croplands (mosaic croplands 5%) | Cultivated crops | Mosaic classes are not separated in WorldCover |
| c50 Built-up | Urban (excluded) | Urban areas | Developed | Direct |
| c60 Bare / sparse | Barren land and desert | Sparse vegetation, grassland, barren | Barren | Deng: midpoint of barren and desert |
| c70 Snow / ice | Ice (excluded) | not listed | not listed | Deng |
| c80 Water | Water (excluded) | Water bodies | Open water | Direct |
| c90 Wetland | not listed | not listed | Wetlands (excluded) | Lopez |
| c95 Mangroves | not listed | not listed | not listed | AUTHOR_ASSUMPTION |
| c100 Moss / lichen | not listed | not listed | not listed | AUTHOR_ASSUMPTION |

## AHP (four final criteria: resource, terrain, grid, road)

Weights of each study are renormalized over the criteria the study has. The studies map to the four criteria as: resource = irradiation or wind speed; terrain = slope only; grid = power lines (substations dropped for Sanchez-Lozano; transmission lines for the others); road = roads. For each ordered pair the ratio w_i/w_j is computed per study; a study with several scenarios counts once (geometric mean of the scenarios: Latinopoulos 2015, scenarios 2 and 3). The matrix is the **median of the log ratios** (so it stays reciprocal for even n), the dispersion is the P10-P90 of the log ratios (basis of the Command 10 perturbation), and a pair is computed only from the studies that contain both criteria. Latinopoulos has no grid criterion; Panagiotidou has only terrain and road. Search-snippet-only study (Land 2022, wind) is not used.

**solar_pv**: studies ALQ26 (Frontiers 2026), SYR26 (Springer 2026), AlGarni17 (Appl. Energy 206, Fig. 7: C1, C3, C7, C6), SanchezLozano13 (RSER 24, Table 3: irradiation, slope, power lines, main roads); n per criterion {'resource': 4, 'terrain': 4, 'grid': 4, 'road': 4}; CR of the median matrix 0.0016; eigenvector weights resource 0.5073, terrain 0.226, grid 0.181, road 0.0856.

Median matrix (P10-P90; n studies) | resource | terrain | grid | road
|---|---|---|---|---|
| resource | 1 (1-1; 4) | 2.05 (1.83-2.92; 4) | 2.91 (1.06-3.65; 4) | 6.23 (4.5-7.73; 4) |
| terrain | 0.488 (0.343-0.546; 4) | 1 (1-1; 4) | 1.2 (0.474-1.76; 4) | 2.51 (2.35-3.23; 4) |
| grid | 0.343 (0.274-0.941; 4) | 0.836 (0.569-2.11; 4) | 1 (1-1; 4) | 2.11 (1.68-5.38; 4) |
| road | 0.161 (0.129-0.222; 4) | 0.399 (0.309-0.426; 4) | 0.474 (0.186-0.594; 4) | 1 (1-1; 4) |

**wind_onshore**: studies ALQ26 (Frontiers 2026), EGY26 (J. Eng. Appl. Sci. 2026), Latinopoulos15 (geometric mean of 2 policy scenarios), Panagiotidou16 (Resources 5, Table 9: slope, road); n per criterion {'resource': 3, 'terrain': 4, 'grid': 2, 'road': 4}; CR of the median matrix 0.0078; eigenvector weights resource 0.4135, terrain 0.1811, grid 0.2242, road 0.1811.

Median matrix (P10-P90; n studies) | resource | terrain | grid | road
|---|---|---|---|---|
| resource | 1 (1-1; 3) | 2.2 (1.99-2.35; 3) | 1.97 (1.73-2.25; 2) | 2.26 (1.77-4.39; 3) |
| terrain | 0.455 (0.425-0.502; 3) | 1 (1-1; 4) | 0.916 (0.738-1.14; 2) | 0.848 (0.279-2; 4) |
| grid | 0.507 (0.444-0.579; 2) | 1.09 (0.88-1.36; 2) | 1 (1-1; 2) | 1.49 (1.08-2.05; 2) |
| road | 0.443 (0.228-0.564; 3) | 1.18 (0.499-3.59; 4) | 0.671 (0.487-0.923; 2) | 1 (1-1; 4) |

## D-21 (confirmed by the author)

Davis et al. (2023): V112, V126 and V136 (3.45 MW, hub 100 m, classes I, II and III). IEC 61400-1:2019 reference speeds 10, 8.5 and 7.5 m/s (V_ave = 0.2 V_ref). The class ignores extreme wind and turbulence (L-15).

## Diagnostic: available area and technical capacity (draft)

Available area = sum of A x f_avail. Technical capacity = available area x rho (solar 36.1/48/72.9 MWdc/km2; wind 2.8/3.5/5 MW/km2, D-37), with the proposed centrals of Command 8d (slope limits, usable fractions of solar from Deng 2015 and Dupont 2020, wind fractions, lake buffer 0.5 km). Installed: Ember, latest year with data (GW). The Lopez-style ceiling sets the solar usable fraction to 1 for shrubland, grassland, cropland and bare land (exclusion only, D-38) and is a reference, not a result. Reference: Lopez et al. 2012, Table ES-1, whole United States: rural utility-scale PV 153,000 GW, onshore wind 11,000 GW. All values draft; solar capacity stays blocked for reports (D-38).

| Country | Technology | Available km2 | % of country | Capacity central GW (rho low-high) | Ember installed GW (year) | central / installed | Lopez-style ceiling GW (central rho) | ceiling / central |
|---|---|---|---|---|---|---|---|---|
| BRA | solar_pv | 165,958 | 2.0% | 7,966 (5,991-12,098) | 64.7 (2025) | 123x | 145,809 | 18x |
| BRA | wind_onshore | 1,440,200 | 16.9% | 5,041 (4,033-7,201) | 34.9 (2025) | 145x | n/a (wind fractions already follow Hoogwijk/Lopez) | - |
| RUS | solar_pv | 128,330 | 0.8% | 6,160 (4,633-9,355) | 2.4 (2025) | 2535x | 113,775 | 18x |
| RUS | wind_onshore | 3,276,425 | 19.4% | 11,467 (9,174-16,382) | 2.9 (2025) | 3982x | n/a (wind fractions already follow Hoogwijk/Lopez) | - |
| IND | solar_pv | 99,539 | 3.2% | 4,778 (3,593-7,256) | 135.5 (2025) | 35x | 88,482 | 19x |
| IND | wind_onshore | 757,313 | 24.0% | 2,651 (2,120-3,787) | 54.5 (2025) | 49x | n/a (wind fractions already follow Hoogwijk/Lopez) | - |
| CHN | solar_pv | 315,819 | 3.4% | 15,159 (11,401-23,023) | 1202.2 (2025) | 13x | 257,338 | 17x |
| CHN | wind_onshore | 3,039,088 | 32.4% | 10,637 (8,509-15,195) | 640.6 (2025) | 17x | n/a (wind fractions already follow Hoogwijk/Lopez) | - |
| ZAF | solar_pv | 53,767 | 4.4% | 2,581 (1,941-3,920) | 11.3 (2025) | 229x | 46,063 | 18x |
| ZAF | wind_onshore | 405,807 | 33.3% | 1,420 (1,136-2,029) | 4.3 (2025) | 328x | n/a (wind fractions already follow Hoogwijk/Lopez) | - |

## Not read

- Uyan 2013 (not supplied); Watson and Hudson 2015 (replaced by a file that is not about siting); Land 2022, southeast France (snippet only; not used).
- Gernaat et al. 2021, Yeligeti et al. 2023; IEC 61400-1 (cited, not read); Larsen et al. 2022 (GASP, not used); Van de Ven 2021 supplementary material.

## References (ABNT)

- **HOO04**: HOOGWIJK, M.; DE VRIES, B.; TURKENBURG, W. Assessment of the global and regional geographical, technical and economic potential of onshore wind energy. **Energy Economics**, v. 26, p. 889-919, 2004. Disponível em: https://tethys.pnnl.gov/sites/default/files/publications/Hoogwijk_et_al_2004.pdf. Acesso em: 23 nov. 2026. Texto integral lido: Tabela 1 (fatores de adequação), seção de densidade de potência.
- **EUR17**: EUREK, K. et al. An improved global wind resource estimate for integrated assessment models. **Energy Economics**, v. 64, p. 552-567, 2017 (manuscrito aceito). Disponível em: https://www.osti.gov/biblio/1364059. Acesso em: 23 nov. 2026. Texto integral lido: texto de métodos (declividade, 2.500 m, 5 MW/km2, fatores de adequação como Hoogwijk). A Tabela 1 saiu embaralhada na extração: só o valor 0,7 de lavoura é inequívoco.
- **DEN09**: DENHOLM, P.; HAND, M.; JACKSON, M.; ONG, S. **Land-use requirements of modern wind power plants in the United States**. Golden: NREL, 2009. (NREL/TP-6A2-45834). Disponível em: https://tethys.pnnl.gov/sites/default/files/publications/Denholm_et_al_2009.pdf. Acesso em: 23 nov. 2026. Texto integral lido: seções 4 e 5, Tabelas 6 e 7.
- **BOL22**: BOLINGER, M.; BOLINGER, G. Land requirements for utility-scale PV: an empirical update on power and energy density. **IEEE Journal of Photovoltaics**, 2022. DOI: 10.1109/JPHOTOV.2021.3136805. Lido apenas o resumo em slides do LBNL: https://emp.lbl.gov/sites/default/files/emp-files/land_requirements_for_utility-scale_pv.pdf. Acesso em: 23 nov. 2026 (artigo completo não lido).
- **RUI19**: RUIZ, P. et al. ENSPRESO: an open, EU-28 wide, transparent and coherent database of wind, solar and biomass energy potentials. **Energy Strategy Reviews**, v. 26, art. 100379, 2019. DOI: 10.1016/j.esr.2019.100379. Disponível em: https://publications.tno.nl/publication/34634899/iCzqt2/ruiz-2019-enspreso.pdf. Acesso em: 23 nov. 2026. Texto integral lido (densidades: eólica 5 MW/km2; solar 170 e 300 MW/km2 com 3% e 100% da área não artificial).
- **MCK22**: MCKENNA, R. et al. **Reviewing methods and assumptions for high-resolution large-scale onshore wind energy potential assessments**. arXiv:2103.09781. Disponível em: https://arxiv.org/pdf/2103.09781. Acesso em: 23 nov. 2026. Texto integral lido: Tabela 2 (faixas de critérios de exclusão).
- **OWU25**: OWUSU-OBENG, P. Y.; MILLER, S. R.; MILLS, S. B.; CRAIG, M. T. **Optimizing utility-scale solar siting for local economic benefits and regional decarbonization**. arXiv:2504.12508, 2025. Disponível em: https://arxiv.org/pdf/2504.12508. Acesso em: 23 nov. 2026. Texto integral lido: exclusão de declividade >= 10 graus (solar) e 19 graus (eólica).
- **RYB18**: RYBERG, D. S.; ROBINIUS, M.; STOLTEN, D. Evaluating land eligibility constraints of renewable energy sources in Europe. **Energies**, v. 11, n. 5, art. 1246, 2018. DOI: 10.3390/en11051246. PDF fornecido pelo autor (lido). Tabela 2: restricoes de elegibilidade em 53 estudos (a tabela extraida esta embaralhada; so contexto). Sem pesos AHP.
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
- **MIL18**: MILLER, L. M.; KEITH, D. W. Observation-based solar and wind power capacity factors and power densities. **Environmental Research Letters**, v. 13, n. 10, art. 104008, 2018. DOI: 10.1088/1748-9326/aae102. Corrigendum: Environ. Res. Lett., v. 14, art. 079501, 2019. DOI: 10.1088/1748-9326/aaf9cf. PDFs fornecidos pelo autor (lidos). Usada so a versao corrigida: densidade de capacidade instalada eolica media 2,8 MWi/km2 e densidade de potencia 0,90 We/m2 (430 usinas dos EUA em 2016, fator de capacidade 34,9%); valor original (0,50 We/m2, 1,5 MWi/km2, 411 usinas) descartado pelo erro de area.
- **DEN15**: DENG, Y. Y. et al. Quantifying a realistic, worldwide wind and solar electricity supply. **Global Environmental Change**, v. 31, p. 239-252, 2015. DOI: 10.1016/j.gloenvcha.2015.01.005. PDF fornecido pelo autor (lido). Tabela 2 (p. 242): fator de disponibilidade por classe de cobertura; p. 241: exclusoes (floresta para solar, gelo, agua, declividade 15 graus para PV e eolica).
- **DUP20**: DUPONT, E.; KOPPELAAR, R.; JEANMART, H. Global available solar energy under physical and energy return on investment constraints. **Applied Energy**, v. 257, art. 113968, 2020. DOI: 10.1016/j.apenergy.2019.113968. PDF fornecido pelo autor (lido). Tabela 2 (p. 3): fator de uso do solo por classe GlobCover (10% e 5%); texto: PV ate 30% de declividade (16,7 graus).
- **ALG17**: AL GARNI, H. Z.; AWASTHI, A. Solar PV power plant site selection using a GIS-AHP based approach with application in Saudi Arabia. **Applied Energy**, v. 206, p. 1225-1240, 2017. DOI: 10.1016/j.apenergy.2017.10.024. PDF fornecido pelo autor (lido). Tabela 9 e Fig. 7 (7 criterios, CR 0,02).
- **SLZ13**: SANCHEZ-LOZANO, J. M.; TERUEL-SOLANO, J.; SOTO-ELVIRA, P. L.; GARCIA-CASCALES, M. S. Geographical Information Systems (GIS) and Multi-Criteria Decision Making (MCDM) methods for the evaluation of solar farms locations: case study in south-eastern Spain. **Renewable and Sustainable Energy Reviews**, v. 24, p. 544-556, 2013. DOI: 10.1016/j.rser.2013.03.019. PDF fornecido pelo autor (lido). Tabela 3 (p. 551): pesos dos fatores.
- **LAT15**: LATINOPOULOS, D.; KECHAGIA, K. A GIS-based multi-criteria evaluation for wind farm site selection. A regional scale application in Greece. **Renewable Energy**, v. 78, p. 550-560, 2015. DOI: 10.1016/j.renene.2015.01.041. PDF fornecido pelo autor (lido). Tabelas 4 e 5 (p. 557): matrizes de Saaty dos cenarios 2 e 3.
- **PAN16**: PANAGIOTIDOU, M.; XYDIS, G.; KORONEOS, C. Environmental siting framework for wind farms: a case study in the Dodecanese Islands. **Resources**, v. 5, n. 3, art. 24, 2016. DOI: 10.3390/resources5030024. PDF fornecido pelo autor com o nome Baban_2001.pdf (nao e Baban e Parry 2001; e artigo diferente, de criterios ambientais sem recurso eolico). Tabela 9 (p. 16-17): pesos e CR 0,008.
- **SHA20**: SHAO, M.; HAN, Z.; SUN, J.; XIAO, C.; ZHANG, S.; ZHAO, Y. A review of multi-criteria decision making applications for renewable energy site selection. **Renewable Energy**, v. 157, p. 377-403, 2020. DOI: 10.1016/j.renene.2020.04.137. PDF fornecido pelo autor (lido). Secao 2.1.1: criterios mais usados (recurso, declividade, distancia a vias e a linhas de transmissao); nao traz pesos.
