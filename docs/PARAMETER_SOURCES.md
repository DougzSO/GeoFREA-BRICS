# Parameter sources (Command 8b)

Compilation of primary sources and ranges for every OPEN parameter. **Nothing here is decided or active**: the proposals are in `config/parameters_proposed.yaml` (not loaded by any stage) and the author decides each one before Command 9.

## Rules used

- Range rule: low / central / high = minimum / median / maximum of the independent sources that were read in full text. A value seen only in a search snippet is marked and not used for the central value. Sources that copy each other count once.
- Tiers: **PROPOSED** (3 or more independent sources), **PARTIAL** (1 or 2 sources, or range without a central), **STRUCTURAL** (exclusion stated by the source), **NO_SOURCE** (nothing found; stays OPEN).
- The central value is never chosen for convenience; where the rule cannot produce one it stays empty.
- Limits of this compilation: about 20 searches and 12 documents; full texts were read where a PDF could be fetched. MDPI, Elsevier and Springer pages were not reachable by script, so several candidate sources are known only from search snippets and are listed under 'Not read'.

## Summary

76 parameter rows: 2 PROPOSED, 20 PARTIAL, 3 STRUCTURAL, 51 NO_SOURCE.

## Table by parameter

| Parameter | Unit | Low | Central | High | n | Tier | Sources | Note |
|---|---|---|---|---|---|---|---|---|
| `landcover.usable.wind_onshore.c10` | - | 0 | 0.1 | 0.5 | 1 | PARTIAL | HOO04; EUR17 | Hoogwijk: boreal/temperate forest 0.1, tropical 0; range up to 0.5 (US 50% forest; UK 0-0.5 as cited in Table 1). One independent source (Eurek adopts it). WorldCover tree cover does not separate tropical forest (0). |
| `landcover.usable.wind_onshore.c20` | - | - | 0.5 | - | 1 | PARTIAL | HOO04 | Hoogwijk shrubland 0.5. No range in the source: low/high OPEN. |
| `landcover.usable.wind_onshore.c30` | - | 0.1 | 0.8 | 0.9 | 1 | PARTIAL | HOO04; EUR17 | Hoogwijk extensive grassland and grassland/steppe 0.8; range 0.1-0.9 (UK, as cited in Table 1; US 90% range). |
| `landcover.usable.wind_onshore.c40` | - | 0 | 0.7 | 0.7 | 1 | PARTIAL | HOO04; EUR17 | Agricultural land 0.7 (Hoogwijk, Eurek; Elliot and Schwartz 1993 as cited); UK range 0-0.7. Not independent: all trace to one US source. |
| `landcover.usable.wind_onshore.c50` | - | 0 | 0 | 0 | 1 | STRUCTURAL | EUR17 | Urban areas excluded (Eurek 2017 methods text). |
| `landcover.usable.wind_onshore.c60` | - | 0.9 | 0.95 | 1 | 2 | PARTIAL | HOO04 | Hot desert 1.0 (Hoogwijk Table 1); barren/range 0.9 (Elliot and Schwartz, quoted in Hoogwijk text). Central = median of two values. |
| `landcover.usable.wind_onshore.c70` | - | 0 | 0 | 0 | 1 | STRUCTURAL | EUR17 | Permanent snow and ice excluded (Eurek 2017). |
| `landcover.usable.wind_onshore.c80` | - | 0 | 0 | 0 | 1 | STRUCTURAL | EUR17 | Water excluded (Eurek 2017). |
| `landcover.usable.wind_onshore.c90` | - | - | - | - | 0 | NO_SOURCE | - | No readable source value for herbaceous wetland (Eurek Table 1 garbled in extraction). |
| `landcover.usable.wind_onshore.c95` | - | - | - | - | 0 | NO_SOURCE | - | No source value for mangroves. |
| `landcover.usable.wind_onshore.c100` | - | - | - | - | 0 | NO_SOURCE | - | Moss and lichen: Hoogwijk tundra 0.8 could be a mapping by analogy; not adopted without the author's decision. |
| `landcover.usable.solar_pv.c10` | - | - | - | - | 0 | NO_SOURCE | - | tree cover: no class-level usable fraction found. Only an aggregate exists: ENSPRESO uses 3% (low) to 100% (high) of the available non-artificial area, a different basis (RUI19). Siting-pattern evidence (cropland, arid land and grassland favored; forest and shrubland avoided) is qualitative and was seen in search snippets only. |
| `landcover.usable.solar_pv.c20` | - | - | - | - | 0 | NO_SOURCE | RUI19 | shrubland: no class-level usable fraction found. Only an aggregate exists: ENSPRESO uses 3% (low) to 100% (high) of the available non-artificial area, a different basis (RUI19). Siting-pattern evidence (cropland, arid land and grassland favored; forest and shrubland avoided) is qualitative and was seen in search snippets only. |
| `landcover.usable.solar_pv.c30` | - | - | - | - | 0 | NO_SOURCE | RUI19 | grassland: no class-level usable fraction found. Only an aggregate exists: ENSPRESO uses 3% (low) to 100% (high) of the available non-artificial area, a different basis (RUI19). Siting-pattern evidence (cropland, arid land and grassland favored; forest and shrubland avoided) is qualitative and was seen in search snippets only. |
| `landcover.usable.solar_pv.c40` | - | - | - | - | 0 | NO_SOURCE | RUI19 | cropland: no class-level usable fraction found. Only an aggregate exists: ENSPRESO uses 3% (low) to 100% (high) of the available non-artificial area, a different basis (RUI19). Siting-pattern evidence (cropland, arid land and grassland favored; forest and shrubland avoided) is qualitative and was seen in search snippets only. |
| `landcover.usable.solar_pv.c50` | - | - | - | - | 0 | NO_SOURCE | - | built-up: no class-level usable fraction found. Only an aggregate exists: ENSPRESO uses 3% (low) to 100% (high) of the available non-artificial area, a different basis (RUI19). Siting-pattern evidence (cropland, arid land and grassland favored; forest and shrubland avoided) is qualitative and was seen in search snippets only. |
| `landcover.usable.solar_pv.c60` | - | - | - | - | 0 | NO_SOURCE | RUI19 | bare/sparse: no class-level usable fraction found. Only an aggregate exists: ENSPRESO uses 3% (low) to 100% (high) of the available non-artificial area, a different basis (RUI19). Siting-pattern evidence (cropland, arid land and grassland favored; forest and shrubland avoided) is qualitative and was seen in search snippets only. |
| `landcover.usable.solar_pv.c70` | - | - | - | - | 0 | NO_SOURCE | - | snow and ice: no class-level usable fraction found. Only an aggregate exists: ENSPRESO uses 3% (low) to 100% (high) of the available non-artificial area, a different basis (RUI19). Siting-pattern evidence (cropland, arid land and grassland favored; forest and shrubland avoided) is qualitative and was seen in search snippets only. |
| `landcover.usable.solar_pv.c80` | - | - | - | - | 0 | NO_SOURCE | - | water: no class-level usable fraction found. Only an aggregate exists: ENSPRESO uses 3% (low) to 100% (high) of the available non-artificial area, a different basis (RUI19). Siting-pattern evidence (cropland, arid land and grassland favored; forest and shrubland avoided) is qualitative and was seen in search snippets only. |
| `landcover.usable.solar_pv.c90` | - | - | - | - | 0 | NO_SOURCE | - | wetland: no class-level usable fraction found. Only an aggregate exists: ENSPRESO uses 3% (low) to 100% (high) of the available non-artificial area, a different basis (RUI19). Siting-pattern evidence (cropland, arid land and grassland favored; forest and shrubland avoided) is qualitative and was seen in search snippets only. |
| `landcover.usable.solar_pv.c95` | - | - | - | - | 0 | NO_SOURCE | - | mangroves: no class-level usable fraction found. Only an aggregate exists: ENSPRESO uses 3% (low) to 100% (high) of the available non-artificial area, a different basis (RUI19). Siting-pattern evidence (cropland, arid land and grassland favored; forest and shrubland avoided) is qualitative and was seen in search snippets only. |
| `landcover.usable.solar_pv.c100` | - | - | - | - | 0 | NO_SOURCE | - | moss and lichen: no class-level usable fraction found. Only an aggregate exists: ENSPRESO uses 3% (low) to 100% (high) of the available non-artificial area, a different basis (RUI19). Siting-pattern evidence (cropland, arid land and grassland favored; forest and shrubland avoided) is qualitative and was seen in search snippets only. |
| `power_density.wind_onshore` | MW/km2 | 3 | 4 | 5 | 3 | PROPOSED | DEN09; HOO04; EUR17; RUI19 | min/median/max of 3.0 (Denholm total project area, mean 3.0 +/- 1.7, range 1.0-11.2), 4 (Hoogwijk, upper level in suitable area), 5 (Eurek and ENSPRESO, same representative value). Basis differs (total project area versus suitable area): with D-30 usable fractions the area is already reduced, so the author must confirm which basis applies. |
| `power_density.solar_pv` | MWdc/km2 | 59.3 | 72.9 | 86.5 | 1 | PARTIAL | BOL22 | Bolinger 2019 medians: 0.24 MWdc/acre (tracking) = 59.3, 0.35 MWdc/acre (fixed tilt) = 86.5 MWdc/km2 (x 247.105 acre/km2). One source, two configurations; central = their midpoint. Not comparable: ENSPRESO 170-300 MW/km2 is a panel-area basis (RUI19). DC basis, consistent with D-07. |
| `terrain.slope_exclusion_limit_deg.solar_pv` | degree | 2.9 | 6.5 | 10 | 2 | PARTIAL | OWU25 | 10 degrees (Owusu-Obeng 2025, full text). 5% (2.9 degrees) from a US screening table seen in a search snippet only (arXiv:2410.01684, not read). n = 2: central is the midpoint; low is unverified. |
| `terrain.slope_exclusion_limit_deg.wind_onshore` | degree | 8.5 | 11.3 | 19 | 3 | PROPOSED | RYB18; EUR17; OWU25 | min/median/max of 8.5 (Hoeltinger et al. median scenario, via Ryberg), 11.3 (Eurek: 20% slope; the appendix table says 20 degrees, an inconsistency in the source), 19 (Owusu-Obeng). McKenna Table 2: exclusion above 1-30 degrees across about 10 studies. Snippet-level values 20 and 31 degrees not used. |
| `terrain.slope_score_limit_deg` | degree | - | - | - | 0 | NO_SOURCE | - | Design choice of source A (score = 1 - slope/limit). No source for the slope at which suitability reaches 0. |
| `terrain.tri_limit_m` | m | - | - | - | 0 | NO_SOURCE | RIL99 | No source for a TRI limit for renewable siting. Riley class boundaries (search result only): level 0-80, nearly level 81-116, slightly rugged 117-161, intermediately 162-239, moderately 240-497, highly 498-958. They are anchors, not a suitability limit; the TRI formula of GFB (neighbor mean scaled to 8) differs from the original, so the breaks may not transfer. |
| `terrain.weight_slope` | - | - | - | - | 0 | NO_SOURCE | - | No source for the 0.6/0.4 split of the terrain criterion. |
| `terrain.weight_tri` | - | - | - | - | 0 | NO_SOURCE | - | Complement of weight_slope. |
| `proximity.road_max_km` | km | - | - | - | 0 | NO_SOURCE | MCK22 | McKenna Table 2 gives exclusion buffers around roads (60-500 m), not a decay distance. No source for 5 km. |
| `proximity.grid_max_km` | km | - | - | - | 0 | NO_SOURCE | MCK22 | McKenna Table 2: transmission-line buffers 60-250 m (exclusion). No source for a 20 km decay; NREL supply curves bin sites by gen-tie distance (not read). |
| `water.river_buffer_km` | km | 0 | - | 1 | 1 | PARTIAL | MCK22 | McKenna Table 2: exclusion of water bodies below 0-1 km (about 12 studies). Range only; central not derivable without a distribution. |
| `protected.score.iucn_iii` | - | - | - | - | 0 | NO_SOURCE | MCK22; IUCN19 | IUCN III: no source for a graded score. Literature treats protected areas as exclusion (McKenna Table 2: buffers 0-2 km, about 20 studies) and IUCN TN19 asks to avoid protected and conserved areas. Graded scores are not supported by the sources read (OQ-02). |
| `protected.score.iucn_iv` | - | - | - | - | 0 | NO_SOURCE | MCK22; IUCN19 | IUCN IV: no source for a graded score. Literature treats protected areas as exclusion (McKenna Table 2: buffers 0-2 km, about 20 studies) and IUCN TN19 asks to avoid protected and conserved areas. Graded scores are not supported by the sources read (OQ-02). |
| `protected.score.iucn_v` | - | - | - | - | 0 | NO_SOURCE | MCK22; IUCN19 | IUCN V: no source for a graded score. Literature treats protected areas as exclusion (McKenna Table 2: buffers 0-2 km, about 20 studies) and IUCN TN19 asks to avoid protected and conserved areas. Graded scores are not supported by the sources read (OQ-02). |
| `protected.score.iucn_vi` | - | - | - | - | 0 | NO_SOURCE | MCK22; IUCN19 | IUCN VI: no source for a graded score. Literature treats protected areas as exclusion (McKenna Table 2: buffers 0-2 km, about 20 studies) and IUCN TN19 asks to avoid protected and conserved areas. Graded scores are not supported by the sources read (OQ-02). |
| `protected.score.not_reported` | - | - | - | - | 0 | NO_SOURCE | MCK22; IUCN19 | Not Reported: no source for a graded score. Literature treats protected areas as exclusion (McKenna Table 2: buffers 0-2 km, about 20 studies) and IUCN TN19 asks to avoid protected and conserved areas. Graded scores are not supported by the sources read (OQ-02). |
| `protected.score.not_applicable` | - | - | - | - | 0 | NO_SOURCE | MCK22; IUCN19 | Not Applicable: no source for a graded score. Literature treats protected areas as exclusion (McKenna Table 2: buffers 0-2 km, about 20 studies) and IUCN TN19 asks to avoid protected and conserved areas. Graded scores are not supported by the sources read (OQ-02). |
| `eligibility.f_min` | - | - | - | - | 0 | NO_SOURCE | MCK22 | No source for a minimum available fraction per cell. McKenna: suitability factors are the eligible fraction of a cell/category, with no minimum cell fraction reported. |
| `landcover.score.solar_pv.c10` | - | - | - | - | 0 | NO_SOURCE | - | TOPSIS class score (tree cover); Table S1 of the manuscript only. The D-30 usable fraction has sources for wind; the ranking score has none. |
| `landcover.score.solar_pv.c20` | - | - | - | - | 0 | NO_SOURCE | - | TOPSIS class score (shrubland); Table S1 of the manuscript only. The D-30 usable fraction has sources for wind; the ranking score has none. |
| `landcover.score.solar_pv.c30` | - | - | - | - | 0 | NO_SOURCE | - | TOPSIS class score (grassland); Table S1 of the manuscript only. The D-30 usable fraction has sources for wind; the ranking score has none. |
| `landcover.score.solar_pv.c40` | - | - | - | - | 0 | NO_SOURCE | - | TOPSIS class score (cropland); Table S1 of the manuscript only. The D-30 usable fraction has sources for wind; the ranking score has none. |
| `landcover.score.solar_pv.c50` | - | - | - | - | 0 | NO_SOURCE | - | TOPSIS class score (built-up); Table S1 of the manuscript only. The D-30 usable fraction has sources for wind; the ranking score has none. |
| `landcover.score.solar_pv.c60` | - | - | - | - | 0 | NO_SOURCE | - | TOPSIS class score (bare/sparse); Table S1 of the manuscript only. The D-30 usable fraction has sources for wind; the ranking score has none. |
| `landcover.score.solar_pv.c70` | - | - | - | - | 0 | NO_SOURCE | - | TOPSIS class score (snow and ice); Table S1 of the manuscript only. The D-30 usable fraction has sources for wind; the ranking score has none. |
| `landcover.score.solar_pv.c80` | - | - | - | - | 0 | NO_SOURCE | - | TOPSIS class score (water); Table S1 of the manuscript only. The D-30 usable fraction has sources for wind; the ranking score has none. |
| `landcover.score.solar_pv.c90` | - | - | - | - | 0 | NO_SOURCE | - | TOPSIS class score (wetland); Table S1 of the manuscript only. The D-30 usable fraction has sources for wind; the ranking score has none. |
| `landcover.score.solar_pv.c95` | - | - | - | - | 0 | NO_SOURCE | - | TOPSIS class score (mangroves); Table S1 of the manuscript only. The D-30 usable fraction has sources for wind; the ranking score has none. |
| `landcover.score.solar_pv.c100` | - | - | - | - | 0 | NO_SOURCE | - | TOPSIS class score (moss and lichen); Table S1 of the manuscript only. The D-30 usable fraction has sources for wind; the ranking score has none. |
| `landcover.score.wind_onshore.c10` | - | - | - | - | 0 | NO_SOURCE | - | TOPSIS class score (tree cover); Table S1 of the manuscript only. The D-30 usable fraction has sources for wind; the ranking score has none. |
| `landcover.score.wind_onshore.c20` | - | - | - | - | 0 | NO_SOURCE | - | TOPSIS class score (shrubland); Table S1 of the manuscript only. The D-30 usable fraction has sources for wind; the ranking score has none. |
| `landcover.score.wind_onshore.c30` | - | - | - | - | 0 | NO_SOURCE | - | TOPSIS class score (grassland); Table S1 of the manuscript only. The D-30 usable fraction has sources for wind; the ranking score has none. |
| `landcover.score.wind_onshore.c40` | - | - | - | - | 0 | NO_SOURCE | - | TOPSIS class score (cropland); Table S1 of the manuscript only. The D-30 usable fraction has sources for wind; the ranking score has none. |
| `landcover.score.wind_onshore.c50` | - | - | - | - | 0 | NO_SOURCE | - | TOPSIS class score (built-up); Table S1 of the manuscript only. The D-30 usable fraction has sources for wind; the ranking score has none. |
| `landcover.score.wind_onshore.c60` | - | - | - | - | 0 | NO_SOURCE | - | TOPSIS class score (bare/sparse); Table S1 of the manuscript only. The D-30 usable fraction has sources for wind; the ranking score has none. |
| `landcover.score.wind_onshore.c70` | - | - | - | - | 0 | NO_SOURCE | - | TOPSIS class score (snow and ice); Table S1 of the manuscript only. The D-30 usable fraction has sources for wind; the ranking score has none. |
| `landcover.score.wind_onshore.c80` | - | - | - | - | 0 | NO_SOURCE | - | TOPSIS class score (water); Table S1 of the manuscript only. The D-30 usable fraction has sources for wind; the ranking score has none. |
| `landcover.score.wind_onshore.c90` | - | - | - | - | 0 | NO_SOURCE | - | TOPSIS class score (wetland); Table S1 of the manuscript only. The D-30 usable fraction has sources for wind; the ranking score has none. |
| `landcover.score.wind_onshore.c95` | - | - | - | - | 0 | NO_SOURCE | - | TOPSIS class score (mangroves); Table S1 of the manuscript only. The D-30 usable fraction has sources for wind; the ranking score has none. |
| `landcover.score.wind_onshore.c100` | - | - | - | - | 0 | NO_SOURCE | - | TOPSIS class score (moss and lichen); Table S1 of the manuscript only. The D-30 usable fraction has sources for wind; the ranking score has none. |
| `ahp.solar_pv.weight.resource` | - | - | 0.446 | - | 1 | PARTIAL | ALQ26 | Single study (13 solar / 12 wind criteria), weights renormalized over the six mapped criteria (aspect, temperature, air density, cities, railway, airports dropped; water = streams + water bodies). Range needs more studies. |
| `ahp.solar_pv.weight.terrain` | - | - | 0.133 | - | 1 | PARTIAL | ALQ26 | Single study (13 solar / 12 wind criteria), weights renormalized over the six mapped criteria (aspect, temperature, air density, cities, railway, airports dropped; water = streams + water bodies). Range needs more studies. |
| `ahp.solar_pv.weight.landcover` | - | - | - | - | 0 | NO_SOURCE | ALQ26 | No land-cover criterion in the one study with a full table. |
| `ahp.solar_pv.weight.protected` | - | - | 0.104 | - | 1 | PARTIAL | ALQ26 | Single study (13 solar / 12 wind criteria), weights renormalized over the six mapped criteria (aspect, temperature, air density, cities, railway, airports dropped; water = streams + water bodies). Range needs more studies. |
| `ahp.solar_pv.weight.water` | - | - | 0.128 | - | 1 | PARTIAL | ALQ26 | Single study (13 solar / 12 wind criteria), weights renormalized over the six mapped criteria (aspect, temperature, air density, cities, railway, airports dropped; water = streams + water bodies). Range needs more studies. |
| `ahp.solar_pv.weight.grid` | - | - | 0.133 | - | 1 | PARTIAL | ALQ26 | Single study (13 solar / 12 wind criteria), weights renormalized over the six mapped criteria (aspect, temperature, air density, cities, railway, airports dropped; water = streams + water bodies). Range needs more studies. |
| `ahp.solar_pv.weight.road` | - | - | 0.055 | - | 1 | PARTIAL | ALQ26 | Single study (13 solar / 12 wind criteria), weights renormalized over the six mapped criteria (aspect, temperature, air density, cities, railway, airports dropped; water = streams + water bodies). Range needs more studies. |
| `ahp.wind_onshore.weight.resource` | - | - | 0.338 | - | 1 | PARTIAL | ALQ26 | Single study (13 solar / 12 wind criteria), weights renormalized over the six mapped criteria (aspect, temperature, air density, cities, railway, airports dropped; water = streams + water bodies). Range needs more studies. |
| `ahp.wind_onshore.weight.terrain` | - | - | 0.174 | - | 1 | PARTIAL | ALQ26 | Single study (13 solar / 12 wind criteria), weights renormalized over the six mapped criteria (aspect, temperature, air density, cities, railway, airports dropped; water = streams + water bodies). Range needs more studies. |
| `ahp.wind_onshore.weight.landcover` | - | - | - | - | 0 | NO_SOURCE | ALQ26 | No land-cover criterion in the one study with a full table. |
| `ahp.wind_onshore.weight.protected` | - | - | 0.135 | - | 1 | PARTIAL | ALQ26 | Single study (13 solar / 12 wind criteria), weights renormalized over the six mapped criteria (aspect, temperature, air density, cities, railway, airports dropped; water = streams + water bodies). Range needs more studies. |
| `ahp.wind_onshore.weight.water` | - | - | 0.143 | - | 1 | PARTIAL | ALQ26 | Single study (13 solar / 12 wind criteria), weights renormalized over the six mapped criteria (aspect, temperature, air density, cities, railway, airports dropped; water = streams + water bodies). Range needs more studies. |
| `ahp.wind_onshore.weight.grid` | - | - | 0.145 | - | 1 | PARTIAL | ALQ26 | Single study (13 solar / 12 wind criteria), weights renormalized over the six mapped criteria (aspect, temperature, air density, cities, railway, airports dropped; water = streams + water bodies). Range needs more studies. |
| `ahp.wind_onshore.weight.road` | - | - | 0.065 | - | 1 | PARTIAL | ALQ26 | Single study (13 solar / 12 wind criteria), weights renormalized over the six mapped criteria (aspect, temperature, air density, cities, railway, airports dropped; water = streams + water bodies). Range needs more studies. |

## AHP (item 4)

Only one study could be read with a full per-criterion table (ALQ26). Its weights, mapped to the seven GFB criteria, give the following **illustrative** pairwise matrices (each ratio rounded to the nearest Saaty value). With n = 1 there is no median and no dispersion, so the C10 perturbation range is **not** available yet.

**solar_pv** (CR = 0.0022); criteria order resource, terrain, protected, water, grid, road; land cover absent from the study.

| | resource | terrain | protected | water | grid | road |
|---|---|---|---|---|---|---|
| resource | 1 | 3 | 4 | 4 | 3 | 8 |
| terrain | 0.333 | 1 | 1 | 1 | 1 | 2 |
| protected | 0.25 | 1 | 1 | 1 | 1 | 2 |
| water | 0.25 | 1 | 1 | 1 | 1 | 2 |
| grid | 0.333 | 1 | 1 | 1 | 1 | 2 |
| road | 0.125 | 0.5 | 0.5 | 0.5 | 0.5 | 1 |

Eigenvector weights: resource 0.442, terrain 0.127, protected 0.121, water 0.121, grid 0.127, road 0.061.

**wind_onshore** (CR = 0.0052); criteria order resource, terrain, protected, water, grid, road; land cover absent from the study.

| | resource | terrain | protected | water | grid | road |
|---|---|---|---|---|---|---|
| resource | 1 | 2 | 3 | 2 | 2 | 5 |
| terrain | 0.5 | 1 | 1 | 1 | 1 | 3 |
| protected | 0.333 | 1 | 1 | 1 | 1 | 2 |
| water | 0.5 | 1 | 1 | 1 | 1 | 2 |
| grid | 0.5 | 1 | 1 | 1 | 1 | 2 |
| road | 0.2 | 0.333 | 0.5 | 0.5 | 0.5 | 1 |

Eigenvector weights: resource 0.333, terrain 0.161, protected 0.14, water 0.149, grid 0.149, road 0.067.

Resource weight reported by other GIS-AHP studies (search snippets, not verified in full text except where marked): solar 21.5% (HOL26, full text), 25.9% (Syria, Springer, 2026), 27.4% (ALQ26, full text), 30.9% (fuzzy AHP, Morocco-type study); wind 23.3% (ALQ26, full text), 38% (Land 2022, MDPI, protected areas 26%, slope 5%, elevation 3%). Systematic review of 58 wind GIS papers (2026): wind speed most important, distance to roads most used (snippet). Criteria sets differ across studies (8 to 13 criteria), so these weights are not directly comparable. **Number of studies per GFB criterion with a verified weight: resource 3 (solar) or 1 (wind); all other criteria 1; land cover 0.**

## D-21: GWA turbines and classes (item 5)

Read in full (DAV23, Appendix B): the GWA3 capacity factors use three generic Vestas V112, V126 and V136, all 3.45 MW rated, hub height 100 m, representing IEC classes I, II and III; rated speed reached at 13, 12 and 11 m/s. Specific power (rated power over rotor swept area, computed here): V112 350 W/m2, V126 277 W/m2, V136 237 W/m2. **Not found in the paper**: any statement that a pixel's class follows its mean wind speed. The class reference speeds used in D-21 (10, 8.5, 7.5 m/s) come from IEC 61400-1, which was not read (ABNT reference pending). In addition, DTU's v3.3 release has separate IEC class layers from the Global Atlas of Siting Parameters (Larsen et al., Wind Energy, 2022: extreme wind, turbulence and loads), which are **not** a mean-speed rule: the author should decide whether D-21 should use those layers instead (new OQ-21).

## Diagnostic: eligibility of ZAF and RUS with the proposed central values (item 6)

Draft mode, read-only (audit script kept outside the repository). Only the wind usable fractions change (D-30, central values above); classes without a source keep the C8 rule (usable 1 if the draft score is above 0), so **solar is unchanged**. Slope-share rasters keep the C8 limits (17 and 22 degrees) and `f_min` stays 0.1 (no source), so the proposed slope limits are not reflected. 'c8' reproduces the C8 numbers.

| Country | Technology | Version | Domain km2 | Eligible km2 | Eligible % | Available km2 |
|---|---|---|---|---|---|---|
| ZAF | solar_pv | c8 | 1,219,714 | 1,203,869 | 98.7 | 1,120,264 |
| ZAF | solar_pv | proposed | 1,219,714 | 1,203,869 | 98.7 | 1,120,264 |
| ZAF | wind_onshore | c8 | 1,219,714 | 1,204,912 | 98.8 | 1,123,699 |
| ZAF | wind_onshore | proposed | 1,219,714 | 1,213,637 | 99.5 | 824,224 |
| RUS | solar_pv | c8 | 8,126,363 | 4,200,842 | 51.7 | 2,641,742 |
| RUS | solar_pv | proposed | 8,126,363 | 4,200,842 | 51.7 | 2,641,742 |
| RUS | wind_onshore | c8 | 16,757,864 | 8,520,579 | 50.8 | 4,675,925 |
| RUS | wind_onshore | proposed | 16,757,864 | 14,496,525 | 86.5 | 4,500,723 |

Reading: the eligible share of wind rises sharply in RUS (50.8% to 86.5%) and slightly in ZAF (98.8% to 99.5%) while the available area falls (RUS 4.68 to 4.50 million km2; ZAF 1.12 to 0.82 million km2). The rise is a threshold effect: forest now counts 0.1 usable, which equals `f_min` = 0.1, so a cell that is fully forest passes only when no other factor reduces it, and any cell with a little non-forest usable land passes. The eligible share is therefore very sensitive to the pair (usable fraction of forest, `f_min`); the available area is the stable quantity. This is an argument for the author to fix `f_min` together with the usable fractions (D-30).

## Not read (known from search snippets only)

- Miller and Keith 2018, Environmental Research Letters: 411 US wind plants, 0.50 We/m2 mean generation density (a generation basis, not installed capacity).
- US screening table (arXiv:2410.01684): solar slope exclusion above 5%.
- PMC6597728 / Scientific Data 2019 global suitability: wind slope cutoffs about 11, 20 and 31 degrees in three cited studies.
- Dupont et al. 2020, Applied Energy; Gernaat et al. 2021; Yeligeti et al. 2023 (solar land-cover availability): full text not fetched.
- Ryberg et al. 2018, Energies 11(5):1246 (36 constraints): MDPI blocked the script.
- Bolinger and Bolinger 2022 full article (only the LBNL slides were read); Ong et al. 2013 NREL solar land use (6-8 acres/MWac in a snippet).
- IEC 61400-1 and Larsen et al. 2022 (GASP).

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
