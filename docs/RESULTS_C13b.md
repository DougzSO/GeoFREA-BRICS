# Command 13b: going-forward cost, observed costs, break-even carbon price and cost of the replacement

D-50 (benchmark of level (b) = going-forward cost, SRMC the strict limit), D-51 (break-even carbon price), D-52 (cost of the replacement). Joint draws as in Command 13 (D-49); the first 100 draws; new parameters from the stream `retirement_<distribution>`. All values P5 / P50 / P95. Cost radius 100 km, capture rate 0.85 unless stated. Costs in 2024 USD; GDP in current USD of the latest year of the WDI.

## Level (b) against the going-forward cost and the strict SRMC

Share of the fossil **generation** replaceable in energy at 100 km (greedy allocation of Command 13, solar and wind screened separately).

| Country | Tech | Units | Median SRMC / going-forward cost USD/MWh | SRMC, capture 1.00 (%) | SRMC, capture 0.85 (%) | SRMC, capture 0.70 (%) | Going-forward, capture 1.00 (%) | Going-forward, capture 0.85 (%) | Going-forward, capture 0.70 (%) |
|---|---|---|---|---|---|---|---|---|---|
| BRA | solar_pv | 48 | 34 / 45 | 20 / 26 / 42 | 19 / 25 / 30 | 19 / 19 / 26 | 26 / 34 / 94 | 20 / 26 / 58 | 19 / 25 / 35 |
| BRA | wind_onshore | 48 | 33 / 45 | 27 / 30 / 51 | 26 / 28 / 43 | 19 / 27 / 30 | 30 / 50 / 71 | 27 / 36 / 60 | 25 / 28 / 47 |
| RUS | solar_pv | 605 | 49 / 58 | 0 / 0 / 2 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 7 | 0 / 0 / 1 | 0 / 0 / 0 |
| RUS | wind_onshore | 605 | 53 / 62 | 0 / 64 / 97 | 0 / 41 / 91 | 0 / 4 / 65 | 13 / 84 / 99 | 0 / 63 / 97 | 0 / 34 / 87 |
| IND | solar_pv | 744 | 30 / 41 | 3 / 3 / 90 | 3 / 3 / 15 | 0 / 3 / 3 | 3 / 46 / 98 | 3 / 3 / 92 | 3 / 3 / 42 |
| IND | wind_onshore | 744 | 31 / 42 | 1 / 2 / 11 | 1 / 2 / 6 | 0 / 1 / 3 | 2 / 3 / 15 | 2 / 2 / 12 | 1 / 2 / 6 |
| CHN | solar_pv | 3108 | 50 / 64 | 10 / 61 / 82 | 1 / 42 / 74 | 0 / 14 / 52 | 45 / 78 / 86 | 19 / 67 / 84 | 1 / 48 / 75 |
| CHN | wind_onshore | 3108 | 51 / 64 | 25 / 45 / 66 | 11 / 37 / 62 | 2 / 24 / 51 | 37 / 54 / 71 | 30 / 48 / 68 | 17 / 40 / 64 |
| ZAF | solar_pv | 82 | 38 / 54 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 100 | 0 / 0 / 0 | 0 / 0 / 0 |
| ZAF | wind_onshore | 82 | 38 / 54 | 0 / 0 / 24 | 0 / 0 / 6 | 0 / 0 / 0 | 0 / 13 / 53 | 0 / 0 / 42 | 0 / 0 / 17 |

### Going-forward cost: share of the fossil generation replaceable by radius (median), capture rate 0.85

| Country | Tech | 25 km | 50 km | 100 km | 150 km | 200 km | 300 km |
|---|---|---|---|---|---|---|---|
| BRA | solar_pv | 18% | 26% | 26% | 26% | 26% | 26% |
| BRA | wind_onshore | 18% | 29% | 36% | 42% | 45% | 55% |
| RUS | solar_pv | 0% | 0% | 0% | 0% | 0% | 0% |
| RUS | wind_onshore | 28% | 46% | 63% | 72% | 75% | 77% |
| IND | solar_pv | 3% | 3% | 3% | 3% | 3% | 3% |
| IND | wind_onshore | 1% | 1% | 2% | 3% | 3% | 3% |
| CHN | solar_pv | 35% | 57% | 67% | 71% | 74% | 78% |
| CHN | wind_onshore | 18% | 35% | 48% | 54% | 58% | 62% |
| ZAF | solar_pv | 0% | 0% | 0% | 0% | 0% | 0% |
| ZAF | wind_onshore | 0% | 0% | 0% | 0% | 1% | 9% |

## Observed variable costs (modelled x observed)

| Country | Status | Detail | Matched units | Median relative bias of the model | IQR | Median absolute error | Observed inside the P5-P95 of the model |
|---|---|---|---|---|---|---|---|
| BRA | matched | CCEE NEWAVE deck, CLAST.DAT; match rate 31% of the units, 40% of the capacity | 15 | -84% | -90% to -15% | 84% | 7% |
| IND | validation only | average power purchase cost of MSEDCL (fixed plus variable), an upper bound of the variable cost; one state; 85 of 744 units | 85 | SRMC / bound: median 0.41 | 0.39 to 0.54 | n/a | share of units below the bound 99% |

## Break-even carbon price (D-51)

Share of the operating fossil capacity replaceable in energy (full coverage of the generation within 100 km) when the carbon price is at least the value shown (capture rate 0.85); the second figure adds the firming adder (D-52b). A unit is counted when `max(0, (LCOE / capture - going-forward cost) / emission factor)` is at most the price.

| Country | Tech | Units served within the radius (% of the generation) | 0 USD/t | 25 USD/t | 50 USD/t | 100 USD/t | 200 USD/t |
|---|---|---|---|---|---|---|---|
| BRA | solar_pv | 100 / 100 / 100 | 22 / 29 / 64; with firming 22 | 28 / 45 / 96; with firming 22 | 43 / 81 / 97; with firming 34 | 66 / 100 / 100; with firming 48 | 100 / 100 / 100; with firming 100 |
| BRA | wind_onshore | 69 / 80 / 83 | 31 / 39 / 58; with firming 29 | 41 / 55 / 77; with firming 39 | 48 / 65 / 80; with firming 47 | 60 / 80 / 80; with firming 61 | 68 / 80 / 80; with firming 80 |
| RUS | solar_pv | 79 / 85 / 87 | 0 / 0 / 1; with firming 0 | 0 / 0 / 9; with firming 0 | 0 / 6 / 29; with firming 0 | 5 / 25 / 69; with firming 8 | 24 / 68 / 83; with firming 37 |
| RUS | wind_onshore | 96 / 99 / 100 | 0 / 63 / 96; with firming 11 | 21 / 87 / 100; with firming 57 | 56 / 93 / 100; with firming 76 | 89 / 98 / 100; with firming 91 | 96 / 99 / 100; with firming 99 |
| IND | solar_pv | 86 / 96 / 100 | 10 / 10 / 93; with firming 10 | 12 / 93 / 100; with firming 10 | 85 / 96 / 100; with firming 85 | 87 / 97 / 100; with firming 96 | 87 / 97 / 100; with firming 97 |
| IND | wind_onshore | 10 / 17 / 33 | 5 / 7 / 16; with firming 5 | 6 / 13 / 25; with firming 7 | 12 / 19 / 33; with firming 14 | 13 / 20 / 35; with firming 20 | 13 / 20 / 36; with firming 20 |
| CHN | solar_pv | 68 / 83 / 87 | 20 / 68 / 84; with firming 2 | 59 / 81 / 86; with firming 47 | 68 / 83 / 87; with firming 74 | 68 / 83 / 87; with firming 82 | 68 / 83 / 87; with firming 83 |
| CHN | wind_onshore | 40 / 57 / 73 | 32 / 49 / 68; with firming 34 | 41 / 56 / 72; with firming 52 | 41 / 58 / 73; with firming 56 | 41 / 58 / 73; with firming 58 | 41 / 58 / 73; with firming 58 |
| ZAF | solar_pv | 100 / 100 / 100 | 0 / 0 / 0; with firming 0 | 0 / 79 / 100; with firming 0 | 79 / 100 / 100; with firming 0 | 100 / 100 / 100; with firming 100 | 100 / 100 / 100; with firming 100 |
| ZAF | wind_onshore | 37 / 60 / 89 | 0 / 0 / 44; with firming 0 | 4 / 34 / 68; with firming 5 | 32 / 54 / 75; with firming 38 | 37 / 60 / 88; with firming 60 | 37 / 60 / 89; with firming 60 |

## Cost of the replacement (D-52)

Units are ordered by the cost per MWh replaced (a + b, then a + b + c); only units whose generation is covered within the radius can be replaced, so a share that the stock cannot reach is reported with the share of the draws that reach it. a = difference between LCOE / capture and the going-forward cost; b = firming adder; c = compensation of the early retirement (undepreciated replacement CAPEX), annualised at the WACC of the draw over the renewable life. Present value = (a + b) annuity over the renewable life at the WACC + c. Investment = renewable CAPEX + connection of the energy allocated.


### order of merit by a + b, capture rate 0.85

| Country | Tech | Share replaced | Annual cost without firming (USD bn/yr) | Annual cost with firming (USD bn/yr) | of which a / b / c (median, USD bn/yr) | Present value with firming (USD bn) | Investment (USD bn) | USD per tCO2 avoided (with firming) | % of GDP (with firming) |
|---|---|---|---|---|---|---|---|---|---|
| BRA | solar_pv | 25% | 0.19 / 0.27 / 0.37 | 0.44 / 0.69 / 0.98 | 0.00 / 0.40 / 0.27 | 5.8 / 9.5 / 14.4 | 7.0 / 9.2 / 11.7 | 57 / 116 / 179 | 0.02 / 0.03 / 0.04 |
| BRA | solar_pv | 50% | 0.41 / 0.67 / 1.12 | 1.02 / 1.52 / 2.22 | 0.13 / 0.80 / 0.54 | 13.4 / 21.5 / 31.0 | 13.9 / 17.9 / 22.7 | 60 / 103 / 148 | 0.04 / 0.07 / 0.10 |
| BRA | solar_pv | 75% | 0.63 / 1.15 / 1.96 | 1.56 / 2.40 / 3.52 | 0.35 / 1.20 / 0.78 | 21.8 / 33.8 / 48.9 | 20.8 / 26.9 / 33.9 | 73 / 115 / 156 | 0.07 / 0.11 / 0.15 |
| BRA | wind_onshore | 25% | 0.17 / 0.27 / 0.39 | 0.33 / 0.56 / 0.73 | 0.00 / 0.30 / 0.27 | 5.0 / 7.6 / 11.0 | 4.5 / 5.6 / 7.1 | 37 / 73 / 124 | 0.01 / 0.02 / 0.03 |
| BRA | wind_onshore | 50% | 0.41 / 0.54 / 0.88 | 0.68 / 1.14 / 1.49 | 0.02 / 0.60 / 0.51 | 10.0 / 16.2 / 21.8 | 9.0 / 11.1 / 13.9 | 46 / 76 / 99 | 0.03 / 0.05 / 0.07 |
| BRA | wind_onshore | 75% | 0.62 / 0.97 / 1.67 (88% of draws reach it) | 1.10 / 1.88 / 2.60 (88% of draws reach it) | 0.22 / 0.89 / 0.72 | 16.7 / 26.2 / 35.6 | 14.1 / 17.4 / 22.1 | 55 / 87 / 112 | 0.05 / 0.08 / 0.11 |
| RUS | solar_pv | 25% | 3.59 / 9.37 / 18.61 | 6.53 / 14.11 / 24.44 | 8.86 / 5.08 / 0.47 | 88.3 / 184.5 / 337.5 | 131.5 / 185.7 / 303.7 | 56 / 115 / 209 | 0.25 / 0.55 / 0.95 |
| RUS | solar_pv | 50% | 9.81 / 22.17 / 42.29 | 16.02 / 31.92 / 53.08 | 21.25 / 10.17 / 0.92 | 210.6 / 422.3 / 733.2 | 283.0 / 400.6 / 653.8 | 74 / 142 / 247 | 0.63 / 1.25 / 2.07 |
| RUS | solar_pv | 75% | 17.67 / 37.46 / 68.92 (99% of draws reach it) | 26.94 / 52.62 / 84.76 (99% of draws reach it) | 35.85 / 15.23 / 1.59 | 365.1 / 687.9 / 1,174.8 | 446.4 / 620.9 / 1,024.8 | 87 / 163 / 281 | 1.05 / 2.05 / 3.31 |
| RUS | wind_onshore | 25% | 0.32 / 0.66 / 2.16 | 1.40 / 3.82 / 6.34 | 0.00 / 2.98 / 0.60 | 17.6 / 46.4 / 76.9 | 55.6 / 64.9 / 80.6 | 11 / 31 / 50 | 0.05 / 0.15 / 0.25 |
| RUS | wind_onshore | 50% | 0.69 / 1.23 / 5.42 | 2.83 / 7.64 / 12.89 | 0.00 / 5.96 / 0.99 | 34.1 / 91.2 / 162.6 | 110.9 / 128.9 / 160.4 | 13 / 37 / 58 | 0.11 / 0.30 / 0.50 |
| RUS | wind_onshore | 75% | 1.25 / 2.01 / 10.81 | 4.40 / 12.41 / 21.56 | 0.19 / 8.94 / 1.62 | 55.3 / 149.3 / 258.2 | 165.2 / 196.1 / 246.1 | 15 / 40 / 68 | 0.17 / 0.48 / 0.84 |
| IND | solar_pv | 25% | 2.82 / 5.41 / 12.80 | 9.03 / 17.93 / 26.74 | 1.47 / 12.11 / 3.50 | 141.4 / 266.3 / 389.6 | 146.9 / 180.8 / 226.7 | 28 / 53 / 84 | 0.23 / 0.45 / 0.68 |
| IND | solar_pv | 50% | 6.35 / 12.42 / 28.46 | 19.34 / 37.15 / 57.84 | 3.99 / 24.23 / 8.00 | 275.5 / 555.8 / 820.6 | 295.7 / 369.3 / 454.8 | 28 / 54 / 85 | 0.49 / 0.94 / 1.46 |
| IND | solar_pv | 75% | 10.14 / 20.67 / 45.35 (99% of draws reach it) | 28.80 / 57.47 / 90.12 (99% of draws reach it) | 7.19 / 36.24 / 12.84 | 432.7 / 846.7 / 1,266.7 | 446.3 / 562.6 / 693.8 | 29 / 56 / 86 | 0.73 / 1.45 / 2.28 |
| IND | wind_onshore | 25% | 5.54 / 13.04 / 19.77 (24% of draws reach it) | 11.47 / 21.64 / 27.39 (24% of draws reach it) | 7.53 / 7.55 / 4.86 | 168.6 / 291.7 / 373.9 | 173.6 / 194.3 / 216.9 | 35 / 66 / 87 | 0.29 / 0.55 / 0.69 |
| IND | wind_onshore | 50% | n/a | n/a | n/a / n/a / n/a | n/a | n/a | n/a | n/a |
| IND | wind_onshore | 75% | n/a | n/a | n/a / n/a / n/a | n/a | n/a | n/a | n/a |
| CHN | solar_pv | 25% | 11.00 / 18.89 / 28.69 | 39.29 / 73.35 / 103.58 | 0.00 / 52.91 / 18.85 | 637.5 / 1,285.0 / 1,958.5 | 741.6 / 892.7 / 1,065.4 | 28 / 52 / 78 | 0.20 / 0.38 / 0.53 |
| CHN | solar_pv | 50% | 21.83 / 39.79 / 59.87 | 78.86 / 147.01 / 209.32 | 0.00 / 105.82 / 37.87 | 1,293.1 / 2,606.8 / 3,919.3 | 1,502.7 / 1,806.0 / 2,165.6 | 29 / 53 / 80 | 0.40 / 0.75 / 1.07 |
| CHN | solar_pv | 75% | 35.71 / 64.34 / 112.26 (87% of draws reach it) | 124.00 / 227.18 / 323.66 (87% of draws reach it) | 0.48 / 165.33 / 58.91 | 2,249.6 / 4,137.5 / 5,933.1 | 2,370.1 / 2,808.4 / 3,520.0 | 31 / 57 / 83 | 0.64 / 1.17 / 1.66 |
| CHN | wind_onshore | 25% | 12.23 / 18.43 / 30.27 | 26.52 / 47.61 / 69.26 | 0.00 / 29.78 / 18.43 | 461.1 / 869.2 / 1,290.0 | 431.1 / 535.3 / 659.2 | 20 / 35 / 49 | 0.14 / 0.24 / 0.36 |
| CHN | wind_onshore | 50% | 23.58 / 39.43 / 60.79 (72% of draws reach it) | 54.93 / 99.07 / 140.57 (72% of draws reach it) | 0.00 / 59.98 / 37.33 | 932.8 / 1,766.4 / 2,596.5 | 927.9 / 1,124.7 / 1,368.7 | 21 / 36 / 51 | 0.28 / 0.51 / 0.72 |
| CHN | wind_onshore | 75% | 74.68 / 113.09 / 132.63 (4% of draws reach it) | 130.72 / 194.36 / 212.07 (4% of draws reach it) | 47.70 / 76.95 / 57.72 | 2,089.1 / 2,979.6 / 3,141.6 | 1,554.4 / 1,807.8 / 2,033.4 | 33 / 47 / 55 | 0.67 / 1.00 / 1.09 |
| ZAF | solar_pv | 25% | 0.20 / 0.94 / 1.95 | 1.31 / 2.49 / 4.06 | 0.89 / 1.60 / 0.04 | 16.5 / 34.1 / 51.1 | 29.9 / 35.1 / 41.5 | 29 / 55 / 89 | 0.31 / 0.58 / 0.95 |
| ZAF | solar_pv | 50% | 0.50 / 1.95 / 3.97 | 2.70 / 5.03 / 8.19 | 1.83 / 3.19 / 0.06 | 35.0 / 68.7 / 102.6 | 59.8 / 70.7 / 83.3 | 30 / 56 / 90 | 0.63 / 1.18 / 1.92 |
| ZAF | solar_pv | 75% | 0.83 / 3.13 / 6.34 | 4.14 / 7.80 / 12.68 | 2.79 / 4.79 / 0.31 | 56.6 / 104.7 / 157.9 | 90.2 / 106.4 / 125.3 | 32 / 58 / 93 | 0.97 / 1.83 / 2.97 |
| ZAF | wind_onshore | 25% | 0.07 / 0.65 / 1.63 | 0.68 / 1.57 / 2.66 | 0.43 / 0.88 / 0.19 | 9.2 / 20.1 / 33.1 | 20.8 / 22.7 / 24.8 | 15 / 35 / 62 | 0.16 / 0.37 / 0.62 |
| ZAF | wind_onshore | 50% | 0.24 / 1.90 / 4.16 (73% of draws reach it) | 1.31 / 3.80 / 6.22 (73% of draws reach it) | 1.62 / 1.72 / 0.25 | 20.5 / 46.6 / 68.4 | 46.6 / 50.3 / 55.7 | 14 / 42 / 72 | 0.31 / 0.89 / 1.46 |
| ZAF | wind_onshore | 75% | 0.36 / 4.94 / 7.14 (19% of draws reach it) | 3.34 / 7.35 / 10.59 (19% of draws reach it) | 4.20 / 2.69 / 0.43 | 41.7 / 86.8 / 114.5 | 77.4 / 81.8 / 86.1 | 24 / 53 / 78 | 0.78 / 1.72 / 2.48 |

### order of merit by a + b + c, capture rate 0.85

| Country | Tech | Share replaced | Annual cost without firming (USD bn/yr) | Annual cost with firming (USD bn/yr) | of which a / b / c (median, USD bn/yr) | Present value with firming (USD bn) | Investment (USD bn) | USD per tCO2 avoided (with firming) | % of GDP (with firming) |
|---|---|---|---|---|---|---|---|---|---|
| BRA | solar_pv | 25% | 0.08 / 0.20 / 0.35 | 0.37 / 0.61 / 0.92 | 0.06 / 0.40 / 0.13 | 4.9 / 8.4 / 13.6 | 7.0 / 8.9 / 11.7 | 51 / 93 / 142 | 0.02 / 0.03 / 0.04 |
| BRA | solar_pv | 50% | 0.28 / 0.58 / 1.00 | 0.91 / 1.42 / 2.12 | 0.18 / 0.80 / 0.37 | 12.1 / 19.7 / 29.7 | 14.0 / 18.1 / 23.0 | 61 / 101 / 148 | 0.04 / 0.06 / 0.09 |
| BRA | solar_pv | 75% | 0.56 / 1.08 / 1.84 | 1.50 / 2.33 / 3.43 | 0.37 / 1.20 / 0.66 | 21.0 / 32.6 / 47.4 | 21.1 / 27.1 / 34.4 | 67 / 108 / 153 | 0.07 / 0.10 / 0.15 |
| BRA | wind_onshore | 25% | 0.06 / 0.16 / 0.27 | 0.20 / 0.44 / 0.63 | 0.02 / 0.30 / 0.12 | 3.0 / 6.2 / 9.1 | 4.5 / 5.5 / 6.9 | 30 / 62 / 90 | 0.01 / 0.02 / 0.03 |
| BRA | wind_onshore | 50% | 0.28 / 0.49 / 0.82 | 0.60 / 1.08 / 1.45 | 0.07 / 0.60 / 0.42 | 8.7 / 15.2 / 21.0 | 9.2 / 11.3 / 14.2 | 40 / 72 / 103 | 0.03 / 0.05 / 0.06 |
| BRA | wind_onshore | 75% | 0.62 / 0.97 / 1.67 (88% of draws reach it) | 1.10 / 1.88 / 2.60 (88% of draws reach it) | 0.23 / 0.89 / 0.72 | 16.7 / 26.2 / 35.6 | 14.1 / 17.6 / 22.4 | 55 / 87 / 113 | 0.05 / 0.08 / 0.11 |
| RUS | solar_pv | 25% | 3.49 / 9.20 / 18.49 | 6.37 / 13.96 / 24.31 | 8.96 / 5.08 / 0.24 | 86.1 / 182.7 / 335.7 | 132.1 / 187.8 / 305.6 | 56 / 116 / 205 | 0.25 / 0.55 / 0.95 |
| RUS | solar_pv | 50% | 9.58 / 22.06 / 42.18 | 15.78 / 31.87 / 52.99 | 21.45 / 10.17 / 0.62 | 208.0 / 420.6 / 728.7 | 286.4 / 402.7 / 654.9 | 74 / 139 / 244 | 0.62 / 1.24 / 2.07 |
| RUS | solar_pv | 75% | 17.65 / 37.34 / 68.88 (99% of draws reach it) | 26.90 / 52.58 / 84.72 (99% of draws reach it) | 35.91 / 15.23 / 1.47 | 364.9 / 687.2 / 1,174.1 | 446.7 / 621.7 / 1,027.4 | 87 / 163 / 281 | 1.05 / 2.05 / 3.31 |
| RUS | wind_onshore | 25% | 0.00 / 0.00 / 1.92 | 0.87 / 3.26 / 5.76 | 0.00 / 2.98 / 0.00 | 10.6 / 39.8 / 72.0 | 55.2 / 64.7 / 80.5 | 7 / 30 / 51 | 0.03 / 0.13 / 0.22 |
| RUS | wind_onshore | 50% | 0.00 / 0.02 / 5.18 | 1.81 / 6.90 / 12.59 | 0.01 / 5.96 / 0.01 | 22.7 / 83.7 / 150.5 | 110.3 / 129.8 / 160.0 | 9 / 33 / 58 | 0.07 / 0.27 / 0.49 |
| RUS | wind_onshore | 75% | 0.48 / 1.31 / 10.50 | 3.74 / 11.67 / 21.27 | 0.43 / 8.94 / 0.87 | 42.1 / 144.1 / 254.3 | 166.4 / 198.4 / 246.3 | 12 / 38 / 66 | 0.15 / 0.46 / 0.83 |
| IND | solar_pv | 25% | 1.05 / 4.07 / 11.34 | 7.48 / 16.66 / 26.06 | 1.96 / 12.11 / 1.67 | 112.6 / 247.5 / 380.4 | 149.5 / 185.9 / 227.3 | 23 / 49 / 76 | 0.19 / 0.42 / 0.66 |
| IND | solar_pv | 50% | 4.66 / 11.37 / 27.12 | 17.33 / 36.00 / 55.34 | 4.31 / 24.23 / 6.47 | 261.1 / 535.0 / 809.4 | 298.2 / 373.5 / 459.7 | 26 / 53 / 81 | 0.44 / 0.91 / 1.40 |
| IND | solar_pv | 75% | 9.24 / 20.10 / 45.17 (99% of draws reach it) | 28.30 / 56.17 / 89.29 (99% of draws reach it) | 7.35 / 36.24 / 11.96 | 427.0 / 833.6 / 1,263.4 | 452.5 / 564.7 / 696.9 | 29 / 56 / 85 | 0.72 / 1.42 / 2.26 |
| IND | wind_onshore | 25% | 5.52 / 12.96 / 19.65 (24% of draws reach it) | 11.46 / 21.35 / 27.37 (24% of draws reach it) | 7.58 / 7.55 / 4.74 | 168.6 / 290.5 / 373.4 | 174.9 / 195.5 / 217.9 | 35 / 65 / 86 | 0.29 / 0.54 / 0.69 |
| IND | wind_onshore | 50% | n/a | n/a | n/a / n/a / n/a | n/a | n/a | n/a | n/a |
| IND | wind_onshore | 75% | n/a | n/a | n/a / n/a / n/a | n/a | n/a | n/a | n/a |
| CHN | solar_pv | 25% | 6.25 / 12.84 / 21.73 | 32.85 / 66.69 / 96.73 | 0.03 / 52.91 / 12.64 | 570.3 / 1,189.2 / 1,840.6 | 779.3 / 931.1 / 1,111.9 | 23 / 46 / 72 | 0.17 / 0.34 / 0.50 |
| CHN | solar_pv | 50% | 17.58 / 33.16 / 54.79 | 75.22 / 141.77 / 201.62 | 0.21 / 105.82 / 32.08 | 1,277.9 / 2,530.9 / 3,807.3 | 1,542.0 / 1,865.8 / 2,223.3 | 27 / 50 / 75 | 0.39 / 0.73 / 1.03 |
| CHN | solar_pv | 75% | 34.53 / 60.75 / 112.21 (87% of draws reach it) | 121.55 / 223.53 / 322.50 (87% of draws reach it) | 1.38 / 165.33 / 55.69 | 2,235.7 / 4,128.1 / 5,888.7 | 2,356.9 / 2,815.8 / 3,521.9 | 30 / 56 / 82 | 0.62 / 1.15 / 1.65 |
| CHN | wind_onshore | 25% | 7.31 / 13.68 / 23.10 | 23.41 / 43.18 / 64.14 | 0.00 / 29.78 / 13.13 | 357.3 / 769.1 / 1,186.2 | 444.2 / 554.6 / 678.2 | 16 / 30 / 45 | 0.12 / 0.22 / 0.33 |
| CHN | wind_onshore | 50% | 20.27 / 35.43 / 57.62 (72% of draws reach it) | 51.69 / 97.40 / 139.03 (72% of draws reach it) | 0.27 / 59.98 / 34.17 | 894.5 / 1,719.6 / 2,563.7 | 931.4 / 1,143.6 / 1,392.5 | 20 / 35 / 50 | 0.27 / 0.50 / 0.71 |
| CHN | wind_onshore | 75% | 74.51 / 112.92 / 132.58 (4% of draws reach it) | 130.55 / 194.18 / 212.02 (4% of draws reach it) | 47.88 / 76.95 / 57.68 | 2,087.2 / 2,976.7 / 3,140.1 | 1,555.0 / 1,809.3 / 2,034.1 | 33 / 47 / 55 | 0.67 / 1.00 / 1.09 |
| ZAF | solar_pv | 25% | 0.13 / 0.92 / 1.87 | 1.25 / 2.46 / 3.98 | 0.91 / 1.60 / 0.00 | 15.8 / 33.5 / 51.1 | 29.9 / 35.2 / 41.6 | 28 / 55 / 87 | 0.29 / 0.58 / 0.93 |
| ZAF | solar_pv | 50% | 0.43 / 1.94 / 3.96 | 2.70 / 5.03 / 8.18 | 1.83 / 3.19 / 0.04 | 34.6 / 68.6 / 102.6 | 59.8 / 70.8 / 83.3 | 30 / 56 / 90 | 0.63 / 1.18 / 1.92 |
| ZAF | solar_pv | 75% | 0.83 / 3.13 / 6.34 | 4.14 / 7.78 / 12.68 | 2.79 / 4.79 / 0.31 | 56.6 / 104.7 / 157.9 | 90.2 / 106.4 / 125.3 | 32 / 58 / 93 | 0.97 / 1.82 / 2.97 |
| ZAF | wind_onshore | 25% | 0.00 / 0.60 / 1.57 | 0.65 / 1.54 / 2.62 | 0.50 / 0.88 / 0.09 | 8.7 / 19.2 / 32.5 | 21.6 / 23.4 / 25.2 | 14 / 34 / 61 | 0.15 / 0.36 / 0.61 |
| ZAF | wind_onshore | 50% | 0.18 / 1.89 / 4.16 (73% of draws reach it) | 1.28 / 3.79 / 6.21 (73% of draws reach it) | 1.62 / 1.72 / 0.24 | 20.3 / 46.6 / 68.4 | 46.7 / 50.5 / 55.7 | 14 / 42 / 72 | 0.30 / 0.89 / 1.45 |
| ZAF | wind_onshore | 75% | 0.36 / 4.94 / 7.14 (19% of draws reach it) | 3.30 / 7.32 / 10.50 (19% of draws reach it) | 4.20 / 2.69 / 0.37 | 41.7 / 85.1 / 114.2 | 77.4 / 81.9 / 86.5 | 24 / 53 / 77 | 0.77 / 1.71 / 2.46 |

### Capture-rate sensitivity of the annual cost with firming at 50% of the fossil generation (order a + b)

| Country | Tech | capture 1.00 | capture 0.85 | capture 0.70 |
|---|---|---|---|---|
| BRA | solar_pv | 0.95 / 1.46 / 2.04 | 1.02 / 1.52 / 2.22 | 1.14 / 1.69 / 2.48 |
| BRA | wind_onshore | 0.69 / 1.11 / 1.46 | 0.68 / 1.14 / 1.49 | 0.70 / 1.24 / 1.67 |
| RUS | solar_pv | 10.75 / 25.77 / 44.76 | 16.02 / 31.92 / 53.08 | 22.03 / 40.46 / 64.90 |
| RUS | wind_onshore | 2.86 / 7.45 / 11.49 | 2.83 / 7.64 / 12.89 | 2.94 / 8.87 / 17.62 |
| IND | solar_pv | 17.09 / 34.53 / 51.16 | 19.34 / 37.15 / 57.84 | 23.72 / 43.20 / 67.03 |
| IND | wind_onshore | n/a | n/a | n/a |
| CHN | solar_pv | 78.12 / 146.65 / 208.27 | 78.86 / 147.01 / 209.32 | 81.14 / 150.01 / 214.85 |
| CHN | wind_onshore | 55.23 / 97.48 / 137.79 (72% of draws reach it) | 54.93 / 99.07 / 140.57 (72% of draws reach it) | 57.11 / 105.03 / 143.72 (72% of draws reach it) |
| ZAF | solar_pv | 1.67 / 4.03 / 6.71 | 2.70 / 5.03 / 8.19 | 4.25 / 6.54 / 9.88 |
| ZAF | wind_onshore | 1.27 / 2.88 / 5.01 (73% of draws reach it) | 1.31 / 3.80 / 6.22 (73% of draws reach it) | 1.96 / 5.24 / 7.88 (73% of draws reach it) |

## Checks

| Country | Tech | Largest difference between the cost per tCO2 of the cost difference (a) and the carbon price of the unit (USD/tCO2) |
|---|---|---|
| BRA | solar_pv | 5.68e-14 |
| BRA | wind_onshore | 5.68e-14 |
| RUS | solar_pv | 2.27e-13 |
| RUS | wind_onshore | 1.14e-13 |
| IND | solar_pv | 2.84e-14 |
| IND | wind_onshore | 5.68e-14 |
| CHN | solar_pv | 5.68e-14 |
| CHN | wind_onshore | 5.68e-14 |
| ZAF | solar_pv | 2.84e-14 |
| ZAF | wind_onshore | 2.84e-14 |

Figures: `figures/c13b/carbon_price_curves.png`, `replacement_cost_curves.png`, `replacement_cost_components.png` (stacked components; IND, BRA, ZAF highlighted), `curve_gfc_<ISO>_<tech>.png`, `map_gfc_<ISO>.png`. Statistics in `outputs/qc/retirement_<ISO>.json`; streams in `outputs/qc/retirement_rng_manifest.json`.
