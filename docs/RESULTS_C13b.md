# Command 13b: going-forward cost, observed costs, break-even carbon price and cost of the replacement

D-50 (benchmark of level (b) = going-forward cost, SRMC the strict limit), D-51 (break-even carbon price), D-52 (cost of the replacement). Joint draws as in Command 13 (D-49); the first 100 draws; new parameters from the stream `retirement_<distribution>`. All values P5 / P50 / P95. Cost radius 100 km, capture rate 0.85 unless stated. Costs in 2024 USD; GDP in current USD of the latest year of the WDI.

## Level (b) against the going-forward cost and the strict SRMC

Share of the fossil **generation** replaceable in energy at 100 km (greedy allocation of Command 13, solar and wind screened separately).

| Country | Tech | Units | Median SRMC / going-forward cost USD/MWh | SRMC, capture 1.00 (%) | SRMC, capture 0.85 (%) | SRMC, capture 0.70 (%) | Going-forward, capture 1.00 (%) | Going-forward, capture 0.85 (%) | Going-forward, capture 0.70 (%) |
|---|---|---|---|---|---|---|---|---|---|
| BRA | solar_pv | 48 | 72 / 85 | 56 / 63 / 67 | 44 / 56 / 65 | 33 / 50 / 63 | 58 / 65 / 83 | 56 / 64 / 77 | 41 / 56 / 64 |
| BRA | wind_onshore | 48 | 72 / 85 | 36 / 52 / 63 | 29 / 50 / 58 | 23 / 40 / 51 | 38 / 59 / 72 | 36 / 54 / 66 | 27 / 50 / 60 |
| RUS | solar_pv | 605 | 49 / 58 | 0 / 0 / 2 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 7 | 0 / 0 / 1 | 0 / 0 / 0 |
| RUS | wind_onshore | 605 | 53 / 62 | 0 / 64 / 97 | 0 / 41 / 90 | 0 / 4 / 65 | 13 / 84 / 99 | 0 / 63 / 97 | 0 / 34 / 87 |
| IND | solar_pv | 744 | 30 / 41 | 3 / 3 / 90 | 3 / 3 / 15 | 0 / 3 / 3 | 3 / 46 / 98 | 3 / 3 / 92 | 3 / 3 / 42 |
| IND | wind_onshore | 744 | 31 / 42 | 2 / 2 / 12 | 1 / 2 / 7 | 0 / 2 / 3 | 2 / 3 / 15 | 2 / 2 / 13 | 1 / 2 / 7 |
| CHN | solar_pv | 3108 | 50 / 64 | 10 / 61 / 82 | 1 / 42 / 74 | 0 / 14 / 52 | 45 / 78 / 86 | 19 / 67 / 84 | 1 / 48 / 75 |
| CHN | wind_onshore | 3108 | 51 / 64 | 25 / 45 / 66 | 11 / 37 / 62 | 2 / 24 / 51 | 38 / 54 / 71 | 30 / 48 / 68 | 17 / 40 / 64 |
| ZAF | solar_pv | 82 | 38 / 54 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 100 | 0 / 0 / 0 | 0 / 0 / 0 |
| ZAF | wind_onshore | 82 | 38 / 54 | 0 / 0 / 24 | 0 / 0 / 6 | 0 / 0 / 0 | 0 / 13 / 53 | 0 / 0 / 42 | 0 / 0 / 17 |

### Going-forward cost: share of the fossil generation replaceable by radius (median), capture rate 0.85

| Country | Tech | 25 km | 50 km | 100 km | 150 km | 200 km | 300 km |
|---|---|---|---|---|---|---|---|
| BRA | solar_pv | 30% | 44% | 64% | 69% | 69% | 69% |
| BRA | wind_onshore | 10% | 19% | 54% | 65% | 68% | 74% |
| RUS | solar_pv | 0% | 0% | 0% | 0% | 0% | 0% |
| RUS | wind_onshore | 28% | 46% | 63% | 72% | 75% | 77% |
| IND | solar_pv | 3% | 3% | 3% | 3% | 3% | 3% |
| IND | wind_onshore | 1% | 1% | 2% | 3% | 3% | 3% |
| CHN | solar_pv | 35% | 57% | 67% | 71% | 74% | 78% |
| CHN | wind_onshore | 19% | 35% | 48% | 54% | 58% | 62% |
| ZAF | solar_pv | 0% | 0% | 0% | 0% | 0% | 0% |
| ZAF | wind_onshore | 0% | 0% | 0% | 0% | 1% | 9% |

## Observed variable costs (modelled x observed)

| Country | Status | Detail | Matched units | Median relative bias of the model | IQR | Median absolute error | Observed inside the P5-P95 of the model |
|---|---|---|---|---|---|---|---|
| BRA | matched | CCEE NEWAVE deck, CLAST.DAT; match rate 77% of the units, 89% of the capacity | 37 | -75% | -90% to -48% | 79% | 5% |
| IND | validation only | average power purchase cost of MSEDCL (fixed plus variable), an upper bound of the variable cost; one state; 83 of 744 units | 83 | SRMC / bound: median 0.41 | 0.39 to 0.54 | n/a | share of units below the bound 99% |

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


## Break-even carbon price (D-51)

Share of the operating fossil capacity replaceable in energy (full coverage of the generation within 100 km) when the carbon price is at least the value shown (capture rate 0.85); the second figure adds the firming adder (D-52b). A unit is counted when `max(0, (LCOE / capture - going-forward cost) / emission factor)` is at most the price.

| Country | Tech | Units served within the radius (% of the generation) | 0 USD/t | 25 USD/t | 50 USD/t | 100 USD/t | 200 USD/t |
|---|---|---|---|---|---|---|---|
| BRA | solar_pv | 86 / 92 / 92 | 55 / 63 / 73; with firming 48 | 57 / 68 / 85; with firming 55 | 67 / 78 / 87; with firming 61 | 77 / 88 / 91; with firming 71 | 84 / 91 / 91; with firming 91 |
| BRA | wind_onshore | 49 / 66 / 75 | 36 / 53 / 65; with firming 49 | 42 / 60 / 68; with firming 51 | 43 / 64 / 71; with firming 57 | 44 / 64 / 71; with firming 63 | 45 / 64 / 73; with firming 64 |
| RUS | solar_pv | 79 / 85 / 87 | 0 / 0 / 1; with firming 0 | 0 / 0 / 9; with firming 0 | 0 / 6 / 29; with firming 0 | 5 / 25 / 69; with firming 8 | 24 / 68 / 83; with firming 37 |
| RUS | wind_onshore | 96 / 99 / 100 | 0 / 63 / 96; with firming 11 | 21 / 87 / 100; with firming 57 | 56 / 93 / 100; with firming 76 | 89 / 98 / 100; with firming 91 | 96 / 99 / 100; with firming 99 |
| IND | solar_pv | 86 / 96 / 100 | 10 / 10 / 93; with firming 10 | 12 / 93 / 100; with firming 10 | 85 / 97 / 100; with firming 85 | 87 / 97 / 100; with firming 97 | 87 / 97 / 100; with firming 97 |
| IND | wind_onshore | 11 / 17 / 33 | 5 / 7 / 17; with firming 6 | 7 / 13 / 25; with firming 7 | 13 / 19 / 33; with firming 14 | 14 / 21 / 36; with firming 21 | 14 / 21 / 36; with firming 21 |
| CHN | solar_pv | 68 / 83 / 87 | 20 / 68 / 84; with firming 2 | 59 / 81 / 86; with firming 47 | 68 / 83 / 87; with firming 74 | 68 / 83 / 87; with firming 82 | 68 / 83 / 87; with firming 83 |
| CHN | wind_onshore | 40 / 57 / 73 | 32 / 49 / 68; with firming 34 | 41 / 56 / 72; with firming 52 | 41 / 58 / 73; with firming 56 | 41 / 58 / 73; with firming 58 | 41 / 58 / 73; with firming 58 |
| ZAF | solar_pv | 100 / 100 / 100 | 0 / 0 / 0; with firming 0 | 0 / 79 / 100; with firming 0 | 79 / 100 / 100; with firming 0 | 100 / 100 / 100; with firming 100 | 100 / 100 / 100; with firming 100 |
| ZAF | wind_onshore | 37 / 60 / 89 | 0 / 0 / 44; with firming 0 | 4 / 34 / 68; with firming 5 | 32 / 54 / 75; with firming 38 | 37 / 60 / 88; with firming 60 | 37 / 60 / 89; with firming 60 |

## Cost of the replacement (D-52)

Units are ordered by the cost per MWh replaced (a + b, then a + b + c); only units whose generation is covered within the radius can be replaced, so a share that the stock cannot reach is reported with the share of the draws that reach it. a = difference between LCOE / capture and the going-forward cost; b = firming adder; c = compensation of the early retirement (undepreciated replacement CAPEX), annualised at the WACC of the draw over the renewable life. Present value = (a + b) annuity over the renewable life at the WACC + c. Investment = renewable CAPEX + connection of the energy allocated.


### order of merit by a + b, capture rate 0.85

| Country | Tech | Share replaced | Annual cost without firming (USD bn/yr) | Annual cost with firming (USD bn/yr) | of which a / b / c (median, USD bn/yr) | Present value with firming (USD bn) | Investment (USD bn) | USD per tCO2 avoided (with firming) | % of GDP (with firming) |
|---|---|---|---|---|---|---|---|---|---|
| BRA | solar_pv | 25% | 0.15 / 0.26 / 0.36 | 0.41 / 0.68 / 0.97 | 0.00 / 0.40 / 0.26 | 5.4 / 9.4 / 14.1 | 6.9 / 8.9 / 11.3 | 40 / 71 / 103 | 0.02 / 0.03 / 0.04 |
| BRA | solar_pv | 50% | 0.38 / 0.55 / 0.71 | 0.85 / 1.36 / 1.95 | 0.00 / 0.80 / 0.55 | 11.1 / 18.9 / 28.9 | 14.2 / 18.2 / 23.1 | 54 / 88 / 124 | 0.04 / 0.06 / 0.09 |
| BRA | solar_pv | 75% | 0.60 / 0.85 / 1.30 | 1.33 / 2.08 / 2.99 | 0.09 / 1.20 / 0.78 | 18.0 / 29.9 / 44.2 | 21.1 / 27.2 / 34.5 | 61 / 97 / 130 | 0.06 / 0.09 / 0.13 |
| BRA | wind_onshore | 25% | 0.17 / 0.27 / 0.41 | 0.33 / 0.56 / 0.74 | 0.00 / 0.30 / 0.27 | 4.9 / 7.6 / 11.0 | 5.1 / 6.6 / 8.2 | 32 / 57 / 88 | 0.01 / 0.02 / 0.03 |
| BRA | wind_onshore | 50% | 0.38 / 0.53 / 0.75 (92% of draws reach it) | 0.68 / 1.12 / 1.43 (92% of draws reach it) | 0.00 / 0.60 / 0.53 | 10.0 / 15.5 / 21.2 | 10.2 / 13.2 / 16.5 | 44 / 75 / 103 | 0.03 / 0.05 / 0.06 |
| BRA | wind_onshore | 75% | n/a | n/a | n/a / n/a / n/a | n/a | n/a | n/a | n/a |
| RUS | solar_pv | 25% | 3.59 / 9.37 / 18.61 | 6.53 / 14.11 / 24.44 | 8.86 / 5.08 / 0.47 | 88.3 / 184.5 / 337.5 | 131.5 / 185.7 / 303.7 | 56 / 115 / 209 | 0.25 / 0.55 / 0.95 |
| RUS | solar_pv | 50% | 9.81 / 22.19 / 42.28 | 16.01 / 31.92 / 53.08 | 21.25 / 10.17 / 0.92 | 210.6 / 422.3 / 733.2 | 283.0 / 400.6 / 653.8 | 74 / 142 / 247 | 0.63 / 1.25 / 2.07 |
| RUS | solar_pv | 75% | 17.67 / 37.46 / 68.92 (99% of draws reach it) | 26.94 / 52.62 / 84.75 (99% of draws reach it) | 35.85 / 15.23 / 1.59 | 364.9 / 687.9 / 1,174.8 | 446.4 / 620.9 / 1,024.8 | 87 / 163 / 281 | 1.05 / 2.05 / 3.31 |
| RUS | wind_onshore | 25% | 0.32 / 0.66 / 2.16 | 1.40 / 3.82 / 6.34 | 0.00 / 2.98 / 0.60 | 17.6 / 46.4 / 76.9 | 55.6 / 64.9 / 80.6 | 11 / 31 / 50 | 0.05 / 0.15 / 0.25 |
| RUS | wind_onshore | 50% | 0.69 / 1.23 / 5.42 | 2.83 / 7.63 / 12.89 | 0.00 / 5.96 / 0.99 | 34.1 / 91.2 / 162.6 | 110.9 / 128.9 / 160.4 | 13 / 37 / 58 | 0.11 / 0.30 / 0.50 |
| RUS | wind_onshore | 75% | 1.24 / 2.01 / 10.81 | 4.40 / 12.41 / 21.56 | 0.19 / 8.94 / 1.62 | 55.4 / 149.2 / 258.2 | 165.2 / 196.1 / 246.1 | 15 / 40 / 68 | 0.17 / 0.48 / 0.84 |
| IND | solar_pv | 25% | 2.82 / 5.41 / 12.71 | 8.99 / 17.93 / 26.73 | 1.46 / 12.11 / 3.50 | 141.3 / 266.5 / 389.3 | 147.1 / 180.8 / 226.6 | 28 / 53 / 84 | 0.23 / 0.45 / 0.68 |
| IND | solar_pv | 50% | 6.34 / 12.40 / 28.45 | 19.34 / 37.14 / 57.84 | 3.97 / 24.23 / 8.02 | 275.5 / 555.5 / 820.3 | 295.6 / 369.1 / 454.7 | 28 / 54 / 85 | 0.49 / 0.94 / 1.46 |
| IND | solar_pv | 75% | 10.14 / 20.66 / 45.34 (99% of draws reach it) | 28.79 / 57.47 / 90.10 (99% of draws reach it) | 7.19 / 36.24 / 12.84 | 432.5 / 846.7 / 1,266.5 | 446.2 / 562.5 / 693.6 | 29 / 56 / 86 | 0.73 / 1.45 / 2.28 |
| IND | wind_onshore | 25% | 5.63 / 12.89 / 19.56 (26% of draws reach it) | 11.33 / 22.20 / 26.98 (26% of draws reach it) | 7.40 / 7.81 / 4.92 | 168.7 / 306.7 / 368.5 | 172.8 / 195.0 / 215.2 | 34 / 67 / 86 | 0.29 / 0.56 / 0.68 |
| IND | wind_onshore | 50% | n/a | n/a | n/a / n/a / n/a | n/a | n/a | n/a | n/a |
| IND | wind_onshore | 75% | n/a | n/a | n/a / n/a / n/a | n/a | n/a | n/a | n/a |
| CHN | solar_pv | 25% | 11.00 / 18.89 / 28.70 | 39.29 / 73.35 / 103.58 | 0.00 / 52.91 / 18.85 | 637.5 / 1,285.0 / 1,958.4 | 741.6 / 892.3 / 1,065.1 | 28 / 52 / 78 | 0.20 / 0.38 / 0.53 |
| CHN | solar_pv | 50% | 21.83 / 39.79 / 59.87 | 78.86 / 147.01 / 209.28 | 0.00 / 105.82 / 37.87 | 1,293.0 / 2,606.8 / 3,919.1 | 1,502.5 / 1,806.1 / 2,165.8 | 29 / 53 / 80 | 0.40 / 0.75 / 1.07 |
| CHN | solar_pv | 75% | 35.74 / 64.34 / 112.27 (87% of draws reach it) | 124.00 / 227.20 / 323.66 (87% of draws reach it) | 0.48 / 165.33 / 58.91 | 2,249.9 / 4,137.8 / 5,933.1 | 2,370.3 / 2,808.5 / 3,520.0 | 31 / 57 / 83 | 0.64 / 1.17 / 1.66 |
| CHN | wind_onshore | 25% | 12.23 / 18.43 / 30.27 | 26.53 / 47.62 / 69.25 | 0.00 / 29.78 / 18.43 | 461.0 / 869.2 / 1,290.0 | 430.7 / 535.3 / 659.4 | 20 / 35 / 49 | 0.14 / 0.24 / 0.36 |
| CHN | wind_onshore | 50% | 23.57 / 39.45 / 60.78 (72% of draws reach it) | 54.93 / 99.07 / 140.55 (72% of draws reach it) | 0.00 / 59.98 / 37.33 | 932.8 / 1,766.6 / 2,596.4 | 927.9 / 1,124.6 / 1,368.7 | 21 / 36 / 51 | 0.28 / 0.51 / 0.72 |
| CHN | wind_onshore | 75% | 74.66 / 113.09 / 132.77 (4% of draws reach it) | 130.70 / 194.36 / 212.21 (4% of draws reach it) | 47.76 / 76.95 / 57.73 | 2,088.9 / 2,979.6 / 3,143.5 | 1,554.4 / 1,807.8 / 2,033.9 | 33 / 47 / 55 | 0.67 / 1.00 / 1.09 |
| ZAF | solar_pv | 25% | 0.20 / 0.94 / 1.95 | 1.31 / 2.49 / 4.06 | 0.89 / 1.60 / 0.04 | 16.5 / 34.1 / 51.1 | 29.9 / 35.1 / 41.5 | 29 / 55 / 89 | 0.31 / 0.58 / 0.95 |
| ZAF | solar_pv | 50% | 0.50 / 1.95 / 3.97 | 2.70 / 5.03 / 8.19 | 1.83 / 3.19 / 0.06 | 35.0 / 68.7 / 102.6 | 59.8 / 70.7 / 83.3 | 30 / 56 / 90 | 0.63 / 1.18 / 1.92 |
| ZAF | solar_pv | 75% | 0.83 / 3.13 / 6.34 | 4.14 / 7.80 / 12.68 | 2.79 / 4.79 / 0.31 | 56.6 / 104.7 / 157.9 | 90.2 / 106.4 / 125.3 | 32 / 58 / 93 | 0.97 / 1.83 / 2.97 |
| ZAF | wind_onshore | 25% | 0.07 / 0.65 / 1.63 | 0.68 / 1.57 / 2.66 | 0.43 / 0.88 / 0.19 | 9.2 / 20.1 / 33.1 | 20.8 / 22.7 / 24.8 | 15 / 35 / 62 | 0.16 / 0.37 / 0.62 |
| ZAF | wind_onshore | 50% | 0.24 / 1.90 / 4.17 (73% of draws reach it) | 1.31 / 3.80 / 6.22 (73% of draws reach it) | 1.62 / 1.72 / 0.25 | 20.5 / 46.6 / 68.4 | 46.6 / 50.3 / 55.8 | 14 / 42 / 72 | 0.31 / 0.89 / 1.46 |
| ZAF | wind_onshore | 75% | 0.36 / 4.94 / 7.15 (19% of draws reach it) | 3.34 / 7.34 / 10.59 (19% of draws reach it) | 4.20 / 2.69 / 0.43 | 41.7 / 86.8 / 114.5 | 77.4 / 81.8 / 86.1 | 24 / 53 / 78 | 0.78 / 1.72 / 2.48 |

### order of merit by a + b + c, capture rate 0.85

| Country | Tech | Share replaced | Annual cost without firming (USD bn/yr) | Annual cost with firming (USD bn/yr) | of which a / b / c (median, USD bn/yr) | Present value with firming (USD bn) | Investment (USD bn) | USD per tCO2 avoided (with firming) | % of GDP (with firming) |
|---|---|---|---|---|---|---|---|---|---|
| BRA | solar_pv | 25% | 0.05 / 0.12 / 0.20 | 0.29 / 0.53 / 0.81 | 0.01 / 0.40 / 0.11 | 3.9 / 7.4 / 12.5 | 7.1 / 9.0 / 11.4 | 46 / 86 / 134 | 0.01 / 0.02 / 0.04 |
| BRA | solar_pv | 50% | 0.27 / 0.43 / 0.64 | 0.74 / 1.25 / 1.82 | 0.04 / 0.80 / 0.38 | 10.2 / 17.4 / 27.3 | 14.1 / 17.9 / 22.7 | 50 / 87 / 123 | 0.03 / 0.05 / 0.08 |
| BRA | solar_pv | 75% | 0.56 / 0.82 / 1.26 | 1.29 / 2.07 / 2.94 | 0.11 / 1.20 / 0.72 | 17.8 / 29.2 / 44.0 | 21.2 / 27.3 / 34.6 | 57 / 93 / 125 | 0.06 / 0.09 / 0.13 |
| BRA | wind_onshore | 25% | 0.05 / 0.13 / 0.22 | 0.19 / 0.42 / 0.60 | 0.01 / 0.30 / 0.12 | 2.9 / 6.1 / 8.9 | 5.0 / 6.3 / 7.8 | 28 / 62 / 89 | 0.01 / 0.02 / 0.03 |
| BRA | wind_onshore | 50% | 0.30 / 0.44 / 0.67 (92% of draws reach it) | 0.60 / 1.04 / 1.38 (92% of draws reach it) | 0.02 / 0.60 / 0.43 | 8.9 / 14.3 / 20.2 | 10.0 / 12.9 / 16.3 | 37 / 69 / 99 | 0.03 / 0.05 / 0.06 |
| BRA | wind_onshore | 75% | n/a | n/a | n/a / n/a / n/a | n/a | n/a | n/a | n/a |
| RUS | solar_pv | 25% | 3.50 / 9.20 / 18.49 | 6.37 / 13.96 / 24.31 | 8.96 / 5.08 / 0.24 | 86.0 / 182.7 / 335.7 | 132.1 / 187.8 / 305.6 | 56 / 116 / 205 | 0.25 / 0.55 / 0.95 |
| RUS | solar_pv | 50% | 9.58 / 22.06 / 42.18 | 15.77 / 31.87 / 52.99 | 21.45 / 10.17 / 0.62 | 208.0 / 420.6 / 728.7 | 286.4 / 402.7 / 654.9 | 74 / 139 / 244 | 0.62 / 1.24 / 2.07 |
| RUS | solar_pv | 75% | 17.65 / 37.34 / 68.88 (99% of draws reach it) | 26.90 / 52.58 / 84.72 (99% of draws reach it) | 35.91 / 15.23 / 1.47 | 364.8 / 687.1 / 1,174.1 | 446.7 / 621.8 / 1,027.4 | 87 / 163 / 281 | 1.05 / 2.05 / 3.31 |
| RUS | wind_onshore | 25% | 0.00 / 0.00 / 1.92 | 0.87 / 3.26 / 5.76 | 0.00 / 2.98 / 0.00 | 10.6 / 39.8 / 72.0 | 55.2 / 64.7 / 80.5 | 7 / 30 / 51 | 0.03 / 0.13 / 0.22 |
| RUS | wind_onshore | 50% | 0.00 / 0.02 / 5.18 | 1.81 / 6.90 / 12.59 | 0.01 / 5.96 / 0.01 | 22.7 / 83.7 / 150.5 | 110.3 / 129.8 / 160.0 | 9 / 33 / 58 | 0.07 / 0.27 / 0.49 |
| RUS | wind_onshore | 75% | 0.48 / 1.31 / 10.50 | 3.74 / 11.68 / 21.27 | 0.43 / 8.94 / 0.87 | 42.1 / 144.1 / 254.3 | 166.4 / 198.4 / 246.4 | 12 / 38 / 66 | 0.15 / 0.46 / 0.83 |
| IND | solar_pv | 25% | 1.05 / 4.06 / 11.34 | 7.46 / 16.65 / 26.06 | 1.96 / 12.11 / 1.67 | 112.4 / 247.5 / 380.3 | 149.4 / 185.8 / 227.2 | 23 / 49 / 76 | 0.19 / 0.42 / 0.66 |
| IND | solar_pv | 50% | 4.66 / 11.35 / 27.11 | 17.31 / 36.00 / 55.32 | 4.30 / 24.23 / 6.47 | 260.9 / 534.9 / 809.2 | 298.1 / 373.4 / 459.6 | 26 / 53 / 81 | 0.44 / 0.91 / 1.40 |
| IND | solar_pv | 75% | 9.24 / 20.04 / 45.16 (99% of draws reach it) | 28.29 / 56.15 / 89.26 (99% of draws reach it) | 7.34 / 36.24 / 11.97 | 426.9 / 833.5 / 1,263.1 | 452.4 / 564.5 / 696.7 | 29 / 56 / 85 | 0.72 / 1.42 / 2.26 |
| IND | wind_onshore | 25% | 5.61 / 12.82 / 19.43 (26% of draws reach it) | 11.31 / 22.02 / 26.92 (26% of draws reach it) | 7.43 / 7.81 / 4.79 | 168.1 / 306.3 / 367.8 | 173.6 / 195.7 / 215.9 | 34 / 67 / 85 | 0.29 / 0.56 / 0.68 |
| IND | wind_onshore | 50% | n/a | n/a | n/a / n/a / n/a | n/a | n/a | n/a | n/a |
| IND | wind_onshore | 75% | n/a | n/a | n/a / n/a / n/a | n/a | n/a | n/a | n/a |
| CHN | solar_pv | 25% | 6.25 / 12.84 / 21.73 | 32.86 / 66.69 / 96.73 | 0.03 / 52.91 / 12.65 | 570.3 / 1,189.3 / 1,840.6 | 779.2 / 931.1 / 1,112.0 | 23 / 46 / 72 | 0.17 / 0.34 / 0.50 |
| CHN | solar_pv | 50% | 17.58 / 33.16 / 54.80 | 75.22 / 141.77 / 201.61 | 0.21 / 105.82 / 32.08 | 1,278.0 / 2,530.9 / 3,807.4 | 1,541.8 / 1,866.1 / 2,223.3 | 27 / 50 / 75 | 0.39 / 0.73 / 1.03 |
| CHN | solar_pv | 75% | 34.56 / 60.77 / 112.22 (87% of draws reach it) | 121.56 / 223.53 / 322.50 (87% of draws reach it) | 1.36 / 165.33 / 55.69 | 2,235.9 / 4,128.1 / 5,889.0 | 2,357.0 / 2,816.0 / 3,522.0 | 30 / 56 / 82 | 0.62 / 1.15 / 1.65 |
| CHN | wind_onshore | 25% | 7.31 / 13.69 / 23.10 | 23.41 / 43.18 / 64.15 | 0.00 / 29.78 / 13.14 | 357.3 / 769.1 / 1,186.2 | 444.1 / 554.5 / 678.3 | 16 / 30 / 45 | 0.12 / 0.22 / 0.33 |
| CHN | wind_onshore | 50% | 20.27 / 35.43 / 57.63 (72% of draws reach it) | 51.70 / 97.40 / 139.04 (72% of draws reach it) | 0.27 / 59.98 / 34.17 | 894.7 / 1,719.6 / 2,563.9 | 931.6 / 1,143.5 / 1,392.3 | 20 / 35 / 50 | 0.27 / 0.50 / 0.71 |
| CHN | wind_onshore | 75% | 74.49 / 112.92 / 132.71 (4% of draws reach it) | 130.53 / 194.18 / 212.15 (4% of draws reach it) | 47.93 / 76.95 / 57.68 | 2,087.0 / 2,976.7 / 3,141.9 | 1,555.1 / 1,809.4 / 2,034.6 | 33 / 47 / 55 | 0.67 / 1.00 / 1.09 |
| ZAF | solar_pv | 25% | 0.13 / 0.92 / 1.87 | 1.25 / 2.46 / 3.98 | 0.91 / 1.60 / 0.00 | 15.8 / 33.5 / 51.1 | 29.9 / 35.2 / 41.6 | 28 / 55 / 87 | 0.29 / 0.58 / 0.93 |
| ZAF | solar_pv | 50% | 0.43 / 1.94 / 3.96 | 2.70 / 5.03 / 8.18 | 1.83 / 3.19 / 0.04 | 34.6 / 68.6 / 102.6 | 59.8 / 70.8 / 83.3 | 30 / 56 / 90 | 0.63 / 1.18 / 1.92 |
| ZAF | solar_pv | 75% | 0.83 / 3.13 / 6.34 | 4.14 / 7.78 / 12.68 | 2.79 / 4.79 / 0.31 | 56.6 / 104.7 / 157.9 | 90.2 / 106.4 / 125.3 | 32 / 58 / 93 | 0.97 / 1.82 / 2.97 |
| ZAF | wind_onshore | 25% | 0.00 / 0.60 / 1.57 | 0.65 / 1.54 / 2.62 | 0.50 / 0.88 / 0.09 | 8.7 / 19.2 / 32.5 | 21.6 / 23.4 / 25.2 | 14 / 34 / 61 | 0.15 / 0.36 / 0.61 |
| ZAF | wind_onshore | 50% | 0.18 / 1.89 / 4.16 (73% of draws reach it) | 1.28 / 3.79 / 6.21 (73% of draws reach it) | 1.62 / 1.72 / 0.24 | 20.3 / 46.6 / 68.4 | 46.7 / 50.5 / 55.8 | 14 / 42 / 72 | 0.30 / 0.89 / 1.45 |
| ZAF | wind_onshore | 75% | 0.36 / 4.94 / 7.14 (19% of draws reach it) | 3.30 / 7.32 / 10.50 (19% of draws reach it) | 4.21 / 2.69 / 0.37 | 41.7 / 85.1 / 114.1 | 77.4 / 81.9 / 86.5 | 24 / 53 / 78 | 0.77 / 1.71 / 2.46 |

### Capture-rate sensitivity of the annual cost with firming at 50% of the fossil generation (order a + b)

| Country | Tech | capture 1.00 | capture 0.85 | capture 0.70 |
|---|---|---|---|---|
| BRA | solar_pv | 0.85 / 1.36 / 1.95 | 0.85 / 1.36 / 1.95 | 0.84 / 1.36 / 1.92 |
| BRA | wind_onshore | 0.67 / 1.11 / 1.43 (92% of draws reach it) | 0.68 / 1.12 / 1.43 (92% of draws reach it) | 0.70 / 1.13 / 1.47 (92% of draws reach it) |
| RUS | solar_pv | 10.75 / 25.77 / 44.76 | 16.01 / 31.92 / 53.08 | 22.03 / 40.46 / 64.90 |
| RUS | wind_onshore | 2.86 / 7.45 / 11.49 | 2.83 / 7.63 / 12.89 | 2.94 / 8.87 / 17.62 |
| IND | solar_pv | 17.09 / 34.53 / 51.15 | 19.34 / 37.14 / 57.84 | 23.75 / 43.20 / 67.02 |
| IND | wind_onshore | n/a | n/a | n/a |
| CHN | solar_pv | 78.12 / 146.65 / 208.28 | 78.86 / 147.01 / 209.28 | 81.14 / 150.01 / 214.84 |
| CHN | wind_onshore | 55.23 / 97.48 / 137.79 (72% of draws reach it) | 54.93 / 99.07 / 140.55 (72% of draws reach it) | 57.12 / 105.03 / 143.71 (72% of draws reach it) |
| ZAF | solar_pv | 1.67 / 4.03 / 6.71 | 2.70 / 5.03 / 8.19 | 4.25 / 6.54 / 9.88 |
| ZAF | wind_onshore | 1.27 / 2.88 / 5.01 (73% of draws reach it) | 1.31 / 3.80 / 6.22 (73% of draws reach it) | 1.96 / 5.24 / 7.88 (73% of draws reach it) |

## Checks

| Country | Tech | Largest difference between the cost per tCO2 of the cost difference (a) and the carbon price of the unit (USD/tCO2) |
|---|---|---|
| BRA | solar_pv | 5.68e-14 |
| BRA | wind_onshore | 2.84e-14 |
| RUS | solar_pv | 2.27e-13 |
| RUS | wind_onshore | 5.68e-14 |
| IND | solar_pv | 2.84e-14 |
| IND | wind_onshore | 2.84e-14 |
| CHN | solar_pv | 5.68e-14 |
| CHN | wind_onshore | 5.68e-14 |
| ZAF | solar_pv | 2.84e-14 |
| ZAF | wind_onshore | 2.84e-14 |

Figures: `figures/c13b/carbon_price_curves.png`, `replacement_cost_curves.png`, `replacement_cost_components.png` (stacked components; IND, BRA, ZAF highlighted), `curve_gfc_<ISO>_<tech>.png`, `map_gfc_<ISO>.png`. Statistics in `outputs/qc/retirement_<ISO>.json`; streams in `outputs/qc/retirement_rng_manifest.json`.
