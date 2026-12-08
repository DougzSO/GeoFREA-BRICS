# Command 13: competitiveness and thermal screening

Joint uncertainty (D-49): the draws of Command 11, Command 12 and of the benchmarks, paired by index (20,000 draws for level (a); the first 100 for level (b)). Capture rates 1.00, 0.85, 0.70 (D-45). Benchmarks of `config/economics.yaml` (D-47). Level (a) is **not restrictive** (D-48); level (b), against the existing fleet, is the restrictive level and the headline. All values are P5 / P50 / P95.

## Level (a): renewable capacity and energy competitive with new-build fossil

LCOE / capture rate at or below the LCOE of the cheapest new-build fossil technology of the country (coal or gas, central range of `docs/ECONOMIC_SOURCES.md`).

Base (D-58): the fossil LCOE leave out the carbon column of the IEA and NEA 2020 rows. The base is not free of carbon everywhere: the WEO 2025 values of China include a carbon cost, and Russia and South Africa inherit it through the regional proxy.

| Country | Tech | Technical capacity GW | Capacity GW at 1.00 | Capacity GW at 0.85 | Capacity GW at 0.70 | Share of the technical capacity at 0.85 (%) | Energy TWh/yr at 0.85 | Unsupported area share (mean) |
|---|---|---|---|---|---|---|---|---|
| BRA | solar_pv | 6,627 / 11,048 / 17,156 | 0 / 9,231 / 15,893 | 0 / 6,214 / 14,571 | 0 / 4 / 11,514 | 0 / 65 / 100 | 0 / 10,159 / 23,495 | 0.00% |
| BRA | wind_onshore | 702 / 1,267 / 2,497 | 295 / 927 / 1,792 | 76 / 646 / 1,455 | 4 / 286 / 1,019 | 6 / 50 / 100 | 318 / 2,202 / 4,429 | 0.00% |
| RUS | solar_pv | 6,172 / 10,459 / 15,616 | 0 / 0 / 2,900 | 0 / 0 / 642 | 0 / 0 / 0 | 0 / 0 / 6 | 0 / 0 / 1,036 | 0.00% |
| RUS | wind_onshore | 7,284 / 11,435 / 16,335 | 2,485 / 8,133 / 13,278 | 51 / 5,869 / 11,568 | 0 / 1,951 / 8,862 | 0 / 54 / 93 | 250 / 23,233 / 43,139 | 0.00% |
| IND | solar_pv | 3,295 / 7,076 / 11,601 | 3,134 / 6,888 / 11,403 | 2,444 / 6,496 / 11,103 | 0 / 5,264 / 10,268 | 62 / 98 / 100 | 3,948 / 10,323 / 17,617 | 0.00% |
| IND | wind_onshore | 210 / 511 / 1,521 | 119 / 402 / 1,124 | 33 / 288 / 887 | 7 / 105 / 561 | 6 / 70 / 100 | 118 / 841 / 2,255 | 0.00% |
| CHN | solar_pv | 15,599 / 23,893 / 34,363 | 15,052 / 23,262 / 33,688 | 12,831 / 21,801 / 32,402 | 4,692 / 17,488 / 29,017 | 67 / 96 / 100 | 21,219 / 35,278 / 52,287 | 0.00% |
| CHN | wind_onshore | 5,531 / 9,161 / 13,975 | 5,360 / 8,907 / 13,461 | 4,559 / 8,284 / 12,753 | 2,396 / 6,694 / 11,472 | 57 / 99 / 100 | 15,383 / 26,790 / 39,540 | 0.00% |
| ZAF | solar_pv | 2,476 / 3,952 / 5,794 | 0 / 2,473 / 5,031 | 0 / 35 / 4,219 | 0 / 0 / 2,077 | 0 / 1 / 98 | 0 / 71 / 7,940 | 0.00% |
| ZAF | wind_onshore | 730 / 1,301 / 2,129 | 158 / 881 / 1,661 | 6 / 511 / 1,375 | 0 / 103 / 873 | 0 / 40 / 99 | 28 / 1,762 / 4,244 | 0.00% |

### Level (a) with the carbon cost of IEA and NEA 2020 (sensitivity, D-58)

The same draws with the carbon column of the IEA and NEA 2020 rows restored (the USD 30/tCO2 implicit in that source, not a uniform carbon price); the gas of India (WEO 2025 only) is the same in both. The technical capacity does not depend on the benchmark.

| Country | Tech | Technical capacity GW | Capacity GW at 1.00 | Capacity GW at 0.85 | Capacity GW at 0.70 | Share of the technical capacity at 0.85 (%) | Energy TWh/yr at 0.85 | Unsupported area share (mean) |
|---|---|---|---|---|---|---|---|---|
| BRA | solar_pv | 6,627 / 11,048 / 17,156 | 5,194 / 10,612 / 16,805 | 81 / 9,720 / 16,185 | 0 / 6,774 / 14,732 | 1 / 98 / 100 | 146 / 15,667 / 26,061 | 0.00% |
| BRA | wind_onshore | 702 / 1,267 / 2,497 | 605 / 1,152 / 2,169 | 388 / 994 / 1,878 | 107 / 679 / 1,488 | 29 / 92 / 100 | 1,394 / 3,137 / 5,382 | 0.00% |
| RUS | solar_pv | 6,172 / 10,459 / 15,616 | 0 / 51 / 8,549 | 0 / 0 / 3,460 | 0 / 0 / 551 | 0 / 0 / 34 | 0 / 0 / 4,865 | 0.00% |
| RUS | wind_onshore | 7,284 / 11,435 / 16,335 | 5,570 / 9,921 / 14,689 | 3,142 / 8,458 / 13,471 | 53 / 5,832 / 11,409 | 30 / 77 / 100 | 12,921 / 31,895 / 49,081 | 0.00% |
| IND | solar_pv | 3,295 / 7,076 / 11,601 | 3,274 / 7,047 / 11,558 | 3,187 / 6,923 / 11,437 | 2,511 / 6,422 / 10,973 | 89 / 100 / 100 | 5,088 / 10,991 / 18,137 | 0.00% |
| IND | wind_onshore | 210 / 511 / 1,521 | 200 / 482 / 1,328 | 146 / 411 / 1,099 | 35 / 258 / 766 | 26 / 97 / 100 | 443 / 1,153 / 2,708 | 0.00% |
| CHN | solar_pv | 15,599 / 23,893 / 34,363 | 15,551 / 23,823 / 34,285 | 15,296 / 23,576 / 34,040 | 13,589 / 22,414 / 33,039 | 94 / 100 / 100 | 24,428 / 37,589 / 54,266 | 0.00% |
| CHN | wind_onshore | 5,531 / 9,161 / 13,975 | 5,511 / 9,143 / 13,910 | 5,438 / 9,038 / 13,664 | 4,796 / 8,553 / 13,085 | 90 / 100 / 100 | 17,626 / 28,631 / 41,604 | 0.00% |
| ZAF | solar_pv | 2,476 / 3,952 / 5,794 | 247 / 3,580 / 5,556 | 0 / 2,765 / 5,124 | 0 / 32 / 4,126 | 0 / 80 / 100 | 0 / 5,247 / 9,589 | 0.00% |
| ZAF | wind_onshore | 730 / 1,301 / 2,129 | 529 / 1,150 / 1,906 | 219 / 937 / 1,701 | 6 / 511 / 1,341 | 18 / 79 / 100 | 805 / 2,962 / 5,086 | 0.00% |

## Level (b): operating thermal units replaceable in energy (restrictive level)

Units: operating GEM coal and gas units of at least 100 MW. Annual generation = capacity x the Ember capacity factor of the fossil fleet; the unit is replaceable in energy when the renewable energy of the cells within the radius with LCOE / capture rate at or below its SRMC covers its generation (greedy by decreasing SRMC, no double counting; solar and wind screened separately). Radii: AUTHOR_ASSUMPTION (D-48). Share of the fossil **generation** (capacity in the figures and in the JSON) replaceable in energy at the radius of 100 km:

| Country | Tech | Units screened | Fleet GW | Median SRMC USD/MWh | Generation share % at 1.00 | Generation share % at 0.85 | Generation share % at 0.70 |
|---|---|---|---|---|---|---|---|
| BRA | solar_pv | 48 (+0 without generation) | 19.7 | 31 | 0 / 0 / 19 | 0 / 0 / 4 | 0 / 0 / 0 |
| BRA | wind_onshore | 48 (+0 without generation) | 19.7 | 30 | 1 / 3 / 30 | 0 / 1 / 19 | 0 / 1 / 4 |
| RUS | solar_pv | 605 (+0 without generation) | 126.7 | 49 | 0 / 0 / 2 | 0 / 0 / 0 | 0 / 0 / 0 |
| RUS | wind_onshore | 605 (+0 without generation) | 126.7 | 53 | 0 / 64 / 97 | 0 / 41 / 90 | 0 / 4 / 65 |
| IND | solar_pv | 744 (+0 without generation) | 270.8 | 30 | 3 / 3 / 90 | 3 / 3 / 15 | 0 / 3 / 3 |
| IND | wind_onshore | 744 (+0 without generation) | 270.8 | 31 | 2 / 2 / 12 | 1 / 2 / 7 | 0 / 2 / 3 |
| CHN | solar_pv | 3108 (+0 without generation) | 1,386.2 | 50 | 10 / 61 / 82 | 1 / 42 / 74 | 0 / 14 / 52 |
| CHN | wind_onshore | 3108 (+0 without generation) | 1,386.2 | 51 | 25 / 45 / 66 | 11 / 37 / 62 | 2 / 24 / 51 |
| ZAF | solar_pv | 82 (+6 without generation) | 44.5 | 38 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| ZAF | wind_onshore | 82 (+6 without generation) | 44.5 | 38 | 0 / 0 / 24 | 0 / 0 / 6 | 0 / 0 / 0 |

### Share of the fossil generation replaceable in energy by radius (median), capture rate 0.85

| Country | Tech | 25 km | 50 km | 100 km | 150 km | 200 km | 300 km |
|---|---|---|---|---|---|---|---|
| BRA | solar_pv | 0% | 0% | 0% | 0% | 0% | 0% |
| BRA | wind_onshore | 0% | 0% | 1% | 1% | 1% | 2% |
| RUS | solar_pv | 0% | 0% | 0% | 0% | 0% | 0% |
| RUS | wind_onshore | 14% | 29% | 41% | 52% | 53% | 53% |
| IND | solar_pv | 3% | 3% | 3% | 3% | 3% | 3% |
| IND | wind_onshore | 1% | 1% | 2% | 2% | 2% | 2% |
| CHN | solar_pv | 24% | 36% | 42% | 46% | 49% | 54% |
| CHN | wind_onshore | 14% | 26% | 37% | 42% | 47% | 52% |
| ZAF | solar_pv | 0% | 0% | 0% | 0% | 0% | 0% |
| ZAF | wind_onshore | 0% | 0% | 0% | 0% | 0% | 0% |

## Validation D-49: pairing approximation versus full recomputation (ZAF, pixel by pixel)

| Country | Tech | Draws | Capture rate | Median capacity, full GW | Median capacity, pairing GW | Criterion value | Tolerance |
|---|---|---|---|---|---|---|---|
| ZAF | solar_pv | 50 | 1.00 | 2,416 | 2,412 | 0.17% | 2% |
| ZAF | solar_pv | 50 | 0.85 | 28 | 34 | 0.16% | 2% |
| ZAF | solar_pv | 50 | 0.70 | 0 | 0 | 0.00% | 2% |
| ZAF | wind_onshore | 50 | 1.00 | 915 | 925 | 1.12% | 2% |
| ZAF | wind_onshore | 50 | 0.85 | 465 | 462 | 0.70% | 2% |
| ZAF | wind_onshore | 50 | 0.70 | 82 | 80 | 2.73% | 2% |

Criterion: relative difference of the median capacity when that median is at least 5% of the median technical capacity; otherwise the absolute difference as a share of the median technical capacity (a relative difference of a median close to zero is ill-conditioned).

Figures: `figures/c13/curve_<ISO>_<tech>.png` (replaceable share x radius, per capture rate, P5-P95) and `figures/c13/map_<ISO>.png` (units coloured by the probability of replacement at 100 km, capture rate 0.85). Statistics in `outputs/qc/competitiveness_s5_composite/competitiveness_<ISO>.json` (composite of level (a) and level (b); sources and hashes in `composite_manifest.json`); streams in the RNG manifests listed there.
