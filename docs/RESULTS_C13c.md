# Command 13c: observed costs, transition-investment scenarios and figure plan

## Observed thermal costs (item 1)

| Country | Status | Source | Units matched | Capacity matched | Median relative bias of the model | IQR | Median absolute error | Observed inside the model P5-P95 |
|---|---|---|---|---|---|---|---|---|
| BRA | matched | CCEE NEWAVE deck, CLAST.DAT | 15 of 48 (31%) | 40% | -84% | -90% to -15% | 84% | 7% |
| IND | validation only | literature/author/msedcl_mar26_stations.csv (upper bound: average power purchase cost of MSEDCL (fixed plus variable), an upper bound of the variable cost; one state) | 85 of 744 (11%) | 14% | ratio modelled SRMC / bound: median 0.41 | IQR 0.39 to 0.54 | share of units with SRMC below the bound 99% | n/a |

BRA: the observed CVU replaces the modeled SRMC of the matched units only in the retirement screen of Command 13b (summarized in the table above); the investment scenarios of Command 13c do not use it. IND: only a validation bound (L-36).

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
| BRA | 0.25% of GDP | 5.7 | 6 / 7 / 21 | 7 / 12 / 15 | 50 / 58 / 65 | 98 / 100 / 100 | 25 / 30 / 33 | 111 / 133 / 150 | 39 / 46 / 57 | 93% |
| BRA | 0.50% of GDP | 11.4 | 6 / 7 / 21 | 7 / 12 / 15 | 50 / 58 / 65 | 100 / 100 / 100 | 25 / 30 / 33 | 111 / 133 / 150 | 39 / 46 / 57 | 100% |
| BRA | 1.00% of GDP | 22.8 | 6 / 7 / 21 | 7 / 12 / 15 | 50 / 58 / 65 | 100 / 100 / 100 | 25 / 30 / 33 | 111 / 133 / 150 | 39 / 46 / 57 | 100% |
| BRA | 2.00% of GDP | 45.6 | 6 / 7 / 21 | 7 / 12 / 15 | 50 / 58 / 65 | 100 / 100 / 100 | 25 / 30 / 33 | 111 / 133 / 150 | 39 / 46 / 57 | 100% |
| BRA | anchor (i) [region] | 70.0 | 6 / 7 / 21 | 7 / 12 / 15 | 50 / 58 / 65 | 100 / 100 / 100 | 25 / 30 / 33 | 111 / 133 / 150 | 39 / 46 / 57 | 100% |
| BRA | anchor (ii) | 11.4 | 6 / 7 / 21 | 7 / 12 / 15 | 50 / 58 / 65 | 100 / 100 / 100 | 25 / 30 / 33 | 111 / 133 / 150 | 39 / 46 / 57 | 100% |
| BRA | anchor (iii) [region] | 119.1 | 6 / 7 / 21 | 7 / 12 / 15 | 50 / 58 / 65 | 100 / 100 / 100 | 25 / 30 / 33 | 111 / 133 / 150 | 39 / 46 / 57 | 100% |
| RUS | 0.25% of GDP | 6.4 | 0 / 0 / 0 | 19 / 25 / 36 | 77 / 101 / 140 | 12 / 16 / 22 | 70 / 93 / 128 | 317 / 417 / 574 | 37 / 46 / 58 | 0% |
| RUS | 0.50% of GDP | 12.8 | 0 / 0 / 2 | 39 / 51 / 71 | 153 / 196 / 284 | 24 / 30 / 44 | 135 / 166 / 213 | 607 / 749 / 957 | 37 / 48 / 64 | 0% |
| RUS | 1.00% of GDP | 25.6 | 0 / 0 / 5 | 78 / 102 / 142 | 310 / 404 / 559 | 48 / 63 / 86 | 225 / 278 / 349 | 1,013 / 1,253 / 1,569 | 37 / 47 / 61 | 1% |
| RUS | 2.00% of GDP | 51.2 | 0 / 0 / 7 | 154 / 165 / 169 | 609 / 636 / 651 | 94 / 99 / 100 | 355 / 385 / 408 | 1,598 / 1,732 / 1,835 | 38 / 48 / 63 | 87% |
| RUS | anchor (ii) | 26.5 | 0 / 0 / 5 | 81 / 105 / 147 | 321 / 418 / 580 | 50 / 65 / 89 | 231 / 286 / 356 | 1,040 / 1,287 / 1,600 | 37 / 47 / 61 | 3% |
| RUS | anchor (iii) [region] | 72.8 | 0 / 0 / 7 | 160 / 165 / 170 | 621 / 638 / 653 | 97 / 100 / 100 | 360 / 385 / 408 | 1,621 / 1,734 / 1,835 | 38 / 48 / 63 | 100% |
| IND | 0.25% of GDP | 9.9 | 0 / 0 / 103 | 0 / 44 / 62 | 118 / 146 / 192 | 8 / 10 / 13 | 110 / 135 / 181 | 496 / 607 / 815 | 36 / 45 / 57 | 0% |
| IND | 0.50% of GDP | 19.8 | 0 / 33 / 208 | 0 / 70 / 117 | 218 / 268 / 356 | 14 / 18 / 23 | 204 / 245 / 321 | 920 / 1,101 / 1,443 | 35 / 47 / 61 | 0% |
| IND | 1.00% of GDP | 39.6 | 11 / 151 / 421 | 1 / 71 / 176 | 402 / 475 / 686 | 26 / 31 / 45 | 377 / 444 / 582 | 1,697 / 1,998 / 2,621 | 34 / 45 / 59 | 0% |
| IND | 2.00% of GDP | 79.1 | 241 / 407 / 827 | 1 / 72 / 178 | 731 / 888 / 1,314 | 47 / 58 / 86 | 671 / 815 / 1,107 | 3,019 / 3,669 / 4,982 | 34 / 44 / 57 | 0% |
| IND | anchor (i) | 33.0 | 0 / 111 / 351 | 1 / 70 / 158 | 340 / 409 / 575 | 22 / 27 / 37 | 318 / 377 / 487 | 1,432 / 1,699 / 2,191 | 34 / 46 / 61 | 0% |
| IND | anchor (ii) | 37.6 | 1 / 138 / 399 | 1 / 71 / 174 | 383 / 456 / 653 | 25 / 30 / 42 | 361 / 423 / 553 | 1,624 / 1,906 / 2,491 | 34 / 45 / 59 | 0% |
| IND | anchor (iii) | 172.1 | 609 / 766 / 936 | 1 / 82 / 200 | 1,290 / 1,457 / 1,539 | 86 / 96 / 100 | 1,131 / 1,285 / 1,396 | 5,090 / 5,782 / 6,284 | 34 / 44 / 55 | 95% |
| CHN | 0.25% of GDP | 48.7 | 0 / 0 / 7 | 128 / 205 / 314 | 585 / 801 / 1,219 | 9 / 13 / 19 | 527 / 754 / 1,165 | 2,374 / 3,395 / 5,244 | 21 / 30 / 40 | 0% |
| CHN | 0.50% of GDP | 97.5 | 0 / 0 / 112 | 270 / 421 / 642 | 1,138 / 1,549 / 2,278 | 18 / 25 / 36 | 1,030 / 1,422 / 2,112 | 4,634 / 6,400 / 9,502 | 22 / 33 / 43 | 0% |
| CHN | 1.00% of GDP | 195.0 | 0 / 0 / 617 | 577 / 819 / 1,193 | 2,199 / 2,894 / 3,770 | 34 / 46 / 60 | 1,973 / 2,599 / 3,371 | 8,880 / 11,695 / 15,168 | 25 / 37 / 49 | 0% |
| CHN | 2.00% of GDP | 390.0 | 70 / 899 / 2,028 | 659 / 1,185 / 1,642 | 3,963 / 4,693 / 5,658 | 62 / 74 / 88 | 3,434 / 4,110 / 4,772 | 15,454 / 18,497 / 21,474 | 30 / 41 / 50 | 6% |
| CHN | anchor (i) | 630.0 | 815 / 1,666 / 2,469 | 676 / 1,193 / 1,652 | 5,080 / 5,576 / 5,889 | 83 / 88 / 93 | 4,378 / 4,719 / 5,080 | 19,701 / 21,234 / 22,860 | 33 / 44 / 52 | 93% |
| CHN | anchor (iii) | 426.2 | 240 / 1,118 / 2,342 | 676 / 1,187 / 1,645 | 4,178 / 4,965 / 5,730 | 66 / 78 / 92 | 3,635 / 4,347 / 4,894 | 16,360 / 19,562 / 22,025 | 31 / 42 / 51 | 13% |
| ZAF | 0.25% of GDP | 1.1 | 0 / 0 / 0 | 4 / 5 / 6 | 13 / 16 / 20 | 7 / 8 / 11 | 12 / 15 / 19 | 54 / 68 / 88 | 42 / 50 / 61 | 0% |
| ZAF | 0.50% of GDP | 2.1 | 0 / 0 / 0 | 7 / 9 / 12 | 25 / 31 / 39 | 13 / 16 / 20 | 23 / 29 / 37 | 105 / 132 / 168 | 43 / 53 / 64 | 0% |
| ZAF | 1.00% of GDP | 4.3 | 0 / 0 / 7 | 13 / 19 / 23 | 49 / 60 / 73 | 25 / 31 / 37 | 45 / 55 / 69 | 202 / 249 / 309 | 46 / 56 / 70 | 0% |
| ZAF | 2.00% of GDP | 8.5 | 0 / 0 / 33 | 14 / 36 / 45 | 93 / 107 / 128 | 48 / 56 / 66 | 85 / 100 / 122 | 383 / 452 / 550 | 51 / 62 / 79 | 0% |
| ZAF | anchor (ii) | 10.2 | 0 / 7 / 43 | 15 / 40 / 53 | 109 / 124 / 146 | 56 / 65 / 76 | 100 / 115 / 139 | 450 / 518 / 628 | 52 / 62 / 78 | 0% |
| ZAF | anchor (iii) [region] | 177.4 | 14 / 40 / 80 | 15 / 41 / 67 | 186 / 192 / 197 | 100 / 100 / 100 | 164 / 176 / 188 | 736 / 794 / 848 | 53 / 63 / 80 | 100% |

## Facts for the text (central parameters; `outputs/narrative_facts_<ISO>.json`)

| Country | Anchor | Solar GW / wind GW | Main regions (solar; wind) | Fossil displaced (%) | MtCO2/yr | Fuel displaced (coal / gas, %) | Thermal regions displaced |
|---|---|---|---|---|---|---|---|
| BRA | i | 8 / 12 | Maranhão, Amazonas, Mato Grosso; Rio de Janeiro, Ceará, Rio Grande do Sul | 100 | 29 | 23 / 77 | Rio de Janeiro, Maranhão, Ceará |
| BRA | ii | 8 / 12 | Maranhão, Amazonas, Mato Grosso; Rio de Janeiro, Ceará, Rio Grande do Sul | 100 | 29 | 23 / 77 | Rio de Janeiro, Maranhão, Ceará |
| BRA | iii | 8 / 12 | Maranhão, Amazonas, Mato Grosso; Rio de Janeiro, Ceará, Rio Grande do Sul | 100 | 29 | 23 / 77 | Rio de Janeiro, Maranhão, Ceará |
| BRA | D-55 | 8 / 12 | Maranhão, Amazonas, Mato Grosso; Rio de Janeiro, Ceará, Rio Grande do Sul | 100 | 29 | 23 / 77 | Rio de Janeiro, Maranhão, Ceará |
| RUS | ii | 0 / 98 | ; Kemerovo, Khanty-Mansiy, Krasnoyarsk | 61 | 279 | 41 / 59 | Krasnoyarsk, Khanty-Mansiy, Sverdlovsk |
| RUS | iii | 6 / 162 | Irkutsk, Primor'ye, Khabarovsk; Moskva, Khanty-Mansiy, Sverdlovsk | 100 | 394 | 27 / 73 | Khanty-Mansiy, Sverdlovsk, Moscow City |
| RUS | D-55 | 0 / 94 | ; Kemerovo, Khanty-Mansiy, Krasnoyarsk | 59 | 272 | 42 / 58 | Krasnoyarsk, Khanty-Mansiy, Sverdlovsk |
| IND | i | 123 / 59 | Chhattisgarh, Maharashtra, Rajasthan; Gujarat, Tamil Nadu, Maharashtra | 25 | 360 | 100 / 0 | Maharashtra, Gujarat, Chhattisgarh |
| IND | ii | 152 / 59 | Chhattisgarh, Maharashtra, Rajasthan; Gujarat, Tamil Nadu, Maharashtra | 28 | 404 | 100 / 0 | Maharashtra, Gujarat, Chhattisgarh |
| IND | iii | 830 / 66 | Chhattisgarh, Uttar Pradesh, Madhya Pradesh; Gujarat, Maharashtra, Tamil Nadu | 98 | 1,360 | 97 / 3 | Uttar Pradesh, Chhattisgarh, Maharashtra |
| IND | D-55 | 164 / 59 | Chhattisgarh, Maharashtra, Telangana; Gujarat, Tamil Nadu, Maharashtra | 29 | 423 | 100 / 0 | Maharashtra, Gujarat, Chhattisgarh |
| CHN | i | 2,279 / 843 | Anhui, Hubei, Henan; Nei Mongol, Shandong, Xinjiang Uygur | 89 | 4,869 | 97 / 3 | Nei Mongol, Shandong, Jiangsu |
| CHN | iii | 1,395 / 831 | Shandong, Shanxi, Henan; Nei Mongol, Shandong, Xinjiang Uygur | 73 | 4,115 | 100 / 0 | Nei Mongol, Shandong, Xinjiang Uygur |
| CHN | D-55 | 0 / 795 | ; Nei Mongol, Shandong, Xinjiang Uygur | 44 | 2,483 | 100 / 0 | Nei Mongol, Shandong, Xinjiang Uygur |
| ZAF | ii | 19 / 26 | Mpumalanga, Free State, Gauteng; Mpumalanga, Free State, Gauteng | 60 | 110 | 100 / 0 | Mpumalanga, Free State, Limpopo |
| ZAF | iii | 61 / 26 | Mpumalanga, Limpopo, Gauteng; Mpumalanga, Free State, Gauteng | 100 | 180 | 100 / 0 | Mpumalanga, Limpopo, Free State |
| ZAF | D-55 | 0 / 17 | ; Mpumalanga, Free State, KwaZulu-Natal | 29 | 53 | 100 / 0 | Mpumalanga, Free State, Limpopo |

Figures: `docs/FIGURE_PLAN.md`; `figures/c13c`. Statistics: `outputs/qc/investment_<ISO>.json`, `outputs/qc/investment_rng_manifest.json`.
