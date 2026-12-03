# Command 13c: observed costs, transition-investment scenarios and figure plan

## Observed thermal costs (item 1)

| Country | Status | Source | Units matched | Capacity matched | Median relative bias of the model | IQR | Median absolute error | Observed inside the model P5-P95 |
|---|---|---|---|---|---|---|---|---|
| BRA | matched | CCEE NEWAVE deck, CLAST.DAT | 37 of 48 (77%) | 89% | -75% | -90% to -48% | 79% | 5% |
| IND | validation only | literature/author/msedcl_mar26_stations.csv (upper bound: average power purchase cost of MSEDCL (fixed plus variable), an upper bound of the variable cost; one state) | 83 of 744 (11%) | 14% | ratio modelled SRMC / bound: median 0.41 | IQR 0.39 to 0.54 | share of units with SRMC below the bound 99% | n/a |

BRA: the observed CVU replaces the modeled SRMC of the matched units only in the retirement screen of Command 13b (summarized in the table above); the investment scenarios of Command 13c do not use it. IND: only a validation bound (L-36).


## Brazilian variants of the retirement screen (D-61, D-62)

Share of the fossil generation replaceable in energy (P5 / P50 / P95, %), radius 100 km, capture rate 0.85. The base stays on top; the other variants are sensitivities beside it, never the base. The effect of the cost change (D-61) and the effect of the capacity factor (D-62) are separate rows.

| Tech | Variant | Units with observed cost | Going-forward cost (%) | Strict SRMC (%) |
|---|---|---|---|---|
| solar_pv | base | 37 | 56 / 64 / 77 | 44 / 56 / 65 |
| solar_pv | first study year (D-61 sensitivity) | 37 | 51 / 69 / 77 | 45 / 62 / 70 |
| solar_pv | grade A | 30 | 52 / 59 / 70 | 41 / 52 / 61 |
| solar_pv | grades A+B | 36 | 54 / 62 / 75 | 42 / 54 / 63 |
| solar_pv | N (no observed cost) | 0 | 0 / 0 / 34 | 0 / 0 / 4 |
| solar_pv | cf_rescaled (base cost, D-62 rescaled) | 37 | 56 / 57 / 68 | 43 / 55 / 59 |
| solar_pv | cf_observed (base cost, D-62 as observed) | 37 | 60 / 62 / 76 | 45 / 60 / 63 |
| wind_onshore | base | 37 | 36 / 54 / 66 | 29 / 50 / 58 |
| wind_onshore | first study year (D-61 sensitivity) | 37 | 36 / 51 / 67 | 27 / 44 / 57 |
| wind_onshore | grade A | 30 | 36 / 52 / 65 | 29 / 48 / 56 |
| wind_onshore | grades A+B | 36 | 36 / 52 / 65 | 29 / 48 / 56 |
| wind_onshore | N (no observed cost) | 0 | 1 / 12 / 36 | 0 / 1 / 19 |
| wind_onshore | cf_rescaled (base cost, D-62 rescaled) | 37 | 29 / 53 / 61 | 26 / 50 / 57 |
| wind_onshore | cf_observed (base cost, D-62 as observed) | 37 | 34 / 56 / 67 | 30 / 53 / 61 |

- solar_pv: 26 gas units take an observed factor of 2023; 1 without data and 4 with zero generation are treated as N (fleet factor, never zero).
- solar_pv, cf_rescaled: units limited to 1.0 (S3b): 4 of 26 (G100000406817 in 36 of 100 draws; G100000406798 in 83 of 100 draws; G100000406787 in 21 of 100 draws; G100000406774 in 34 of 100 draws).
- wind_onshore: 26 gas units take an observed factor of 2023; 1 without data and 4 with zero generation are treated as N (fleet factor, never zero).
- wind_onshore, cf_rescaled: units limited to 1.0 (S3b): 4 of 26 (G100000406817 in 29 of 100 draws; G100000406798 in 77 of 100 draws; G100000406787 in 23 of 100 draws; G100000406774 in 29 of 100 draws).

## Anchors of the budget axis (D-54d), USD billion per year of 2024 and % of the GDP

| Country | GDP (USD bn) | (i) current investment | (ii) official plan | (iii) Paris-compatible (2 degrees) |
|---|---|---|---|---|
| BRA | 2,280 | 70.0 (3.07% of GDP) [REGION]; REGION: clean energy investment of Latin America and the Caribbean, 2025 (no country value in the text); Brazil is one part of it | 11.4 (0.50% of GDP); centralised generation (wind, solar PV, hydro, thermal, storage), distributed generation and transmission; converted at the reference rate printed in the source (R$ 5.45/US$); the price year of the amounts is not stated in the text read, so no deflation is applied (the amounts are treated as USD of the base year of the reference rate); 2027-2036 | 119.1 (share of GDP not derived) [REGION]; electricity: non-biomass renewables plus transmission, distribution and storage, multi-model mean (sum of the component minima and maxima as outer bounds), average 2016-2050 |
| RUS | 2,561 | absent: no clean energy investment value for Russia in the report text (Eurasia total energy investment of about USD 190 billion includes fossil fuels) | 26.5 (1.04% of GDP); generation plus the main grid (330 kV and above), forecast prices of each year with VAT; draft of the scheme, to be checked against the approved order; 2025-2042 | 72.8 (share of GDP not derived) [REGION]; electricity: non-biomass renewables plus transmission, distribution and storage, multi-model mean (sum of the component minima and maxima as outer bounds), average 2016-2050 |
| IND | 3,956 | 33.0 (0.83% of GDP); renewable power investment only (generation), 2024; grew by 17% over 2023 and is expected to grow a further 12% in 2025 | 37.6 (0.95% of GDP); fund requirement for generation capacity addition only (no grid); 2022-2032 | 172.1 (4.35% of GDP); electricity: non-biomass renewables plus transmission, distribution and storage, multi-model mean (sum of the component minima and maxima as outer bounds), average 2016-2050 |
| CHN | 19,498 | 630.0 (3.23% of GDP); clean energy investment, all categories (renewables, nuclear, grids, storage, efficiency and electrification), 2025 estimate | absent: the plan of the 15th five-year period gives a value only for the grid (more than 5 trillion yuan of grid fixed-asset investment, reported from the National Energy Administration by secondary sources, not read in the primary document); no value for generation | 426.2 (2.19% of GDP); electricity: non-biomass renewables plus transmission, distribution and storage, multi-model mean (sum of the component minima and maxima as outer bounds), average 2016-2050 |
| ZAF | 427 | absent: the text gives only the Africa share (2% of the global clean energy investment) and a chart without values; country table not in the report text | 10.2 (2.39% of GDP); electricity sector: new generation, transmission and distribution and decommissioning of coal plants; investment requirement of the plan, public and private (JET IP, p. 57); 2023-2035 | 177.4 (share of GDP not derived) [REGION]; electricity: non-biomass renewables plus transmission, distribution and storage, multi-model mean (sum of the component minima and maxima as outer bounds), average 2016-2050 |

## Results at the end of the horizon of 10 years (P5 / P50 / P95; radius 100 km)

Annual budget on the grid of 0-2% of the GDP (selected points) and at the anchors. Capacity in GW; energy TWh/yr; displaced share of the fossil generation; MtCO2/yr and cumulative over the horizon; mean LCOE of the energy bought (USD/MWh). `Saturated` is the share of draws in which the renewable-stock purchase pass reaches its available-stock limit before the requested budget is fully allocated; it is a diagnostic, not a storage or adequacy metric.

| Country | Budget | USD bn/yr | Solar GW | Wind GW | Energy TWh/yr | Fossil generation displaced (%) | MtCO2/yr | MtCO2 cumulative | Mean LCOE | Saturated |
|---|---|---|---|---|---|---|---|---|---|---|
| BRA | 0.25% of GDP | 5.7 | 6 / 9 / 26 | 4 / 11 / 14 | 46 / 54 / 60 | 92 / 93 / 93 | 23 / 28 / 32 | 105 / 127 / 142 | 42 / 50 / 61 | 98% |
| BRA | 0.50% of GDP | 11.4 | 6 / 9 / 26 | 4 / 11 / 14 | 46 / 54 / 60 | 92 / 93 / 93 | 23 / 28 / 32 | 105 / 127 / 142 | 42 / 50 / 61 | 100% |
| BRA | 1.00% of GDP | 22.8 | 6 / 9 / 26 | 4 / 11 / 14 | 46 / 54 / 60 | 92 / 93 / 93 | 23 / 28 / 32 | 105 / 127 / 142 | 42 / 50 / 61 | 100% |
| BRA | 2.00% of GDP | 45.6 | 6 / 9 / 26 | 4 / 11 / 14 | 46 / 54 / 60 | 92 / 93 / 93 | 23 / 28 / 32 | 105 / 127 / 142 | 42 / 50 / 61 | 100% |
| BRA | anchor (i) [region] | 70.0 | 6 / 9 / 26 | 4 / 11 / 14 | 46 / 54 / 60 | 92 / 93 / 93 | 23 / 28 / 32 | 105 / 127 / 142 | 42 / 50 / 61 | 100% |
| BRA | anchor (ii) | 11.4 | 6 / 9 / 26 | 4 / 11 / 14 | 46 / 54 / 60 | 92 / 93 / 93 | 23 / 28 / 32 | 105 / 127 / 142 | 42 / 50 / 61 | 100% |
| BRA | anchor (iii) [region] | 119.1 | 6 / 9 / 26 | 4 / 11 / 14 | 46 / 54 / 60 | 92 / 93 / 93 | 23 / 28 / 32 | 105 / 127 / 142 | 42 / 50 / 61 | 100% |
| RUS | 0.25% of GDP | 6.4 | 0 / 0 / 0 | 19 / 25 / 36 | 77 / 101 / 140 | 12 / 16 / 22 | 70 / 93 / 128 | 317 / 417 / 574 | 37 / 46 / 58 | 0% |
| RUS | 0.50% of GDP | 12.8 | 0 / 0 / 2 | 39 / 51 / 71 | 153 / 196 / 284 | 24 / 30 / 44 | 135 / 166 / 213 | 607 / 749 / 957 | 37 / 48 / 64 | 0% |
| RUS | 1.00% of GDP | 25.6 | 0 / 0 / 5 | 78 / 102 / 142 | 310 / 404 / 559 | 48 / 63 / 86 | 225 / 278 / 349 | 1,013 / 1,253 / 1,569 | 37 / 47 / 61 | 1% |
| RUS | 2.00% of GDP | 51.2 | 0 / 0 / 7 | 154 / 165 / 169 | 609 / 636 / 651 | 94 / 99 / 100 | 355 / 385 / 408 | 1,598 / 1,732 / 1,835 | 38 / 48 / 63 | 87% |
| RUS | anchor (ii) | 26.5 | 0 / 0 / 5 | 81 / 105 / 147 | 321 / 418 / 580 | 50 / 65 / 89 | 231 / 286 / 356 | 1,040 / 1,287 / 1,600 | 37 / 47 / 61 | 3% |
| RUS | anchor (iii) [region] | 72.8 | 0 / 0 / 7 | 160 / 165 / 170 | 621 / 638 / 653 | 97 / 100 / 100 | 360 / 385 / 408 | 1,621 / 1,734 / 1,835 | 38 / 48 / 63 | 100% |
| IND | 0.25% of GDP | 9.9 | 0 / 0 / 101 | 1 / 44 / 62 | 119 / 147 / 192 | 8 / 10 / 13 | 111 / 136 / 182 | 498 / 611 / 819 | 36 / 45 / 56 | 0% |
| IND | 0.50% of GDP | 19.8 | 0 / 31 / 206 | 1 / 70 / 117 | 220 / 269 / 356 | 15 / 18 / 23 | 205 / 246 / 323 | 922 / 1,107 / 1,452 | 35 / 47 / 61 | 0% |
| IND | 1.00% of GDP | 39.6 | 10 / 150 / 419 | 1 / 73 / 177 | 403 / 477 / 687 | 26 / 31 / 45 | 380 / 445 / 583 | 1,712 / 2,003 / 2,622 | 34 / 45 / 59 | 0% |
| IND | 2.00% of GDP | 79.1 | 240 / 406 / 826 | 1 / 73 / 180 | 734 / 889 / 1,315 | 47 / 58 / 86 | 674 / 817 / 1,107 | 3,035 / 3,675 / 4,982 | 34 / 44 / 57 | 0% |
| IND | anchor (i) | 33.0 | 0 / 110 / 349 | 1 / 70 / 159 | 343 / 410 / 576 | 22 / 27 / 37 | 319 / 378 / 487 | 1,436 / 1,701 / 2,192 | 34 / 46 / 61 | 0% |
| IND | anchor (ii) | 37.6 | 1 / 137 / 398 | 1 / 72 / 174 | 383 / 457 / 653 | 25 / 30 / 43 | 362 / 425 / 554 | 1,628 / 1,911 / 2,492 | 34 / 45 / 59 | 0% |
| IND | anchor (iii) | 172.1 | 609 / 764 / 934 | 1 / 82 / 201 | 1,293 / 1,459 / 1,538 | 86 / 96 / 100 | 1,135 / 1,286 / 1,397 | 5,106 / 5,789 / 6,285 | 34 / 44 / 55 | 95% |
| CHN | 0.25% of GDP | 48.7 | 0 / 0 / 7 | 128 / 205 / 314 | 585 / 801 / 1,219 | 9 / 13 / 19 | 527 / 754 / 1,165 | 2,374 / 3,395 / 5,244 | 21 / 30 / 40 | 0% |
| CHN | 0.50% of GDP | 97.5 | 0 / 0 / 112 | 270 / 421 / 642 | 1,138 / 1,549 / 2,278 | 18 / 25 / 36 | 1,030 / 1,422 / 2,111 | 4,633 / 6,400 / 9,501 | 22 / 33 / 43 | 0% |
| CHN | 1.00% of GDP | 195.0 | 0 / 0 / 617 | 577 / 819 / 1,192 | 2,199 / 2,894 / 3,769 | 34 / 46 / 60 | 1,973 / 2,599 / 3,370 | 8,880 / 11,695 / 15,165 | 25 / 37 / 49 | 0% |
| CHN | 2.00% of GDP | 390.0 | 70 / 899 / 2,028 | 659 / 1,185 / 1,640 | 3,963 / 4,693 / 5,657 | 62 / 74 / 88 | 3,434 / 4,110 / 4,771 | 15,454 / 18,497 / 21,468 | 30 / 41 / 50 | 6% |
| CHN | anchor (i) | 630.0 | 815 / 1,666 / 2,468 | 676 / 1,192 / 1,652 | 5,078 / 5,577 / 5,888 | 83 / 88 / 93 | 4,376 / 4,718 / 5,080 | 19,693 / 21,233 / 22,859 | 33 / 44 / 52 | 93% |
| CHN | anchor (iii) | 426.2 | 241 / 1,118 / 2,342 | 676 / 1,186 / 1,644 | 4,179 / 4,965 / 5,730 | 66 / 78 / 92 | 3,635 / 4,347 / 4,893 | 16,358 / 19,561 / 22,020 | 31 / 42 / 51 | 13% |
| ZAF | 0.25% of GDP | 1.1 | 0 / 0 / 0 | 4 / 5 / 6 | 13 / 16 / 20 | 7 / 8 / 11 | 12 / 15 / 19 | 54 / 68 / 88 | 42 / 50 / 61 | 0% |
| ZAF | 0.50% of GDP | 2.1 | 0 / 0 / 0 | 7 / 9 / 12 | 25 / 31 / 39 | 13 / 16 / 20 | 23 / 29 / 37 | 105 / 132 / 168 | 43 / 53 / 64 | 0% |
| ZAF | 1.00% of GDP | 4.3 | 0 / 0 / 7 | 13 / 19 / 23 | 49 / 60 / 73 | 25 / 31 / 37 | 45 / 55 / 69 | 202 / 249 / 309 | 46 / 56 / 70 | 0% |
| ZAF | 2.00% of GDP | 8.5 | 0 / 0 / 33 | 14 / 36 / 45 | 93 / 107 / 128 | 48 / 56 / 66 | 85 / 100 / 122 | 383 / 452 / 550 | 51 / 62 / 79 | 0% |
| ZAF | anchor (ii) | 10.2 | 0 / 7 / 43 | 15 / 40 / 53 | 109 / 124 / 146 | 56 / 65 / 76 | 100 / 115 / 139 | 450 / 518 / 628 | 52 / 62 / 78 | 0% |
| ZAF | anchor (iii) [region] | 177.4 | 14 / 40 / 80 | 15 / 41 / 67 | 186 / 192 / 197 | 100 / 100 / 100 | 164 / 176 / 188 | 736 / 794 / 848 | 53 / 63 / 80 | 100% |

## Facts for the text (central parameters; `outputs/narrative_facts_<ISO>.json`)

| Country | Anchor | Solar GW / wind GW | Main regions (solar; wind) | Fossil displaced (%) | MtCO2/yr | Fuel displaced (coal / gas, %) | Thermal regions displaced |
|---|---|---|---|---|---|---|---|
| BRA | i | 11 / 11 | Maranhão, Amazonas, Rio de Janeiro; Rio de Janeiro, Ceará, Rio Grande do Sul | 93 | 27 | 24 / 76 | Rio de Janeiro, Maranhão, Ceará |
| BRA | ii | 11 / 11 | Maranhão, Amazonas, Rio de Janeiro; Rio de Janeiro, Ceará, Rio Grande do Sul | 93 | 27 | 24 / 76 | Rio de Janeiro, Maranhão, Ceará |
| BRA | iii | 11 / 11 | Maranhão, Amazonas, Rio de Janeiro; Rio de Janeiro, Ceará, Rio Grande do Sul | 93 | 27 | 24 / 76 | Rio de Janeiro, Maranhão, Ceará |
| BRA | D-55 | 11 / 11 | Maranhão, Amazonas, Rio de Janeiro; Rio de Janeiro, Ceará, Rio Grande do Sul | 93 | 27 | 24 / 76 | Rio de Janeiro, Maranhão, Ceará |
| RUS | ii | 0 / 98 | ; Kemerovo, Khanty-Mansiy, Krasnoyarsk | 61 | 279 | 41 / 59 | Krasnoyarsk, Khanty-Mansiy, Sverdlovsk |
| RUS | iii | 6 / 162 | Irkutsk, Primor'ye, Khabarovsk; Moskva, Khanty-Mansiy, Sverdlovsk | 100 | 394 | 27 / 73 | Khanty-Mansiy, Sverdlovsk, Moscow City |
| RUS | D-55 | 0 / 94 | ; Kemerovo, Khanty-Mansiy, Krasnoyarsk | 59 | 272 | 42 / 58 | Krasnoyarsk, Khanty-Mansiy, Sverdlovsk |
| IND | i | 122 / 59 | Chhattisgarh, Maharashtra, Rajasthan; Gujarat, Maharashtra, Tamil Nadu | 25 | 361 | 100 / 0 | Maharashtra, Gujarat, Chhattisgarh |
| IND | ii | 151 / 59 | Chhattisgarh, Maharashtra, Rajasthan; Gujarat, Maharashtra, Tamil Nadu | 28 | 405 | 100 / 0 | Maharashtra, Gujarat, Chhattisgarh |
| IND | iii | 828 / 67 | Chhattisgarh, Uttar Pradesh, Madhya Pradesh; Gujarat, Maharashtra, Tamil Nadu | 98 | 1,360 | 97 / 3 | Uttar Pradesh, Chhattisgarh, Maharashtra |
| IND | D-55 | 163 / 59 | Chhattisgarh, Maharashtra, Telangana; Gujarat, Maharashtra, Tamil Nadu | 29 | 425 | 100 / 0 | Maharashtra, Gujarat, Chhattisgarh |
| CHN | i | 2,279 / 843 | Anhui, Hubei, Henan; Nei Mongol, Shandong, Xinjiang Uygur | 89 | 4,869 | 97 / 3 | Nei Mongol, Shandong, Jiangsu |
| CHN | iii | 1,395 / 831 | Shandong, Shanxi, Henan; Nei Mongol, Shandong, Xinjiang Uygur | 73 | 4,115 | 100 / 0 | Nei Mongol, Shandong, Xinjiang Uygur |
| CHN | D-55 | 0 / 795 | ; Nei Mongol, Shandong, Xinjiang Uygur | 44 | 2,483 | 100 / 0 | Nei Mongol, Shandong, Xinjiang Uygur |
| ZAF | ii | 19 / 26 | Mpumalanga, Free State, Gauteng; Mpumalanga, Free State, Gauteng | 60 | 110 | 100 / 0 | Mpumalanga, Free State, Limpopo |
| ZAF | iii | 61 / 26 | Mpumalanga, Limpopo, Gauteng; Mpumalanga, Free State, Gauteng | 100 | 180 | 100 / 0 | Mpumalanga, Limpopo, Free State |
| ZAF | D-55 | 0 / 17 | ; Mpumalanga, Free State, KwaZulu-Natal | 29 | 53 | 100 / 0 | Mpumalanga, Free State, Limpopo |

Figures: `docs/FIGURE_PLAN.md`; `figures/c13c`. Statistics: `outputs/qc/investment_<ISO>.json`, `outputs/qc/investment_rng_manifest.json`.
