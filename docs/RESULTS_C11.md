# Command 11: technical potential with parametric uncertainty

Parametric Monte Carlo (D-42): 20,000 draws per country x technology of the usable fractions (D-39), power density, slope limit, water buffer, minimum capacity factor (D-41) and the protection scenario (equal probabilities); triangular between low and high with the mode at the central (main) and uniform (alternative), OQ-27. Technical capacity = rho x sum(A f_avail); energy = rho x sum(A f_avail CF) x 8760 h.

## Main result

| Country | Tech | Central GW | GW P5 / P50 / P95 | TWh/yr P5 / P50 / P95 | Ember installed GW | P5 / installed | Lopez-style ceiling GW (solar) |
|---|---|---|---|---|---|---|---|
| BRA | solar | 14,579 | 7,672 / 12,516 / 18,364 | 12,380 / 20,158 / 29,549 | 64.7 | 119x | 145,793 |
| BRA | wind | 1,056 | 742 / 1,345 / 2,684 | 2,348 / 4,033 / 6,987 | 34.9 | 21x | n/a |
| RUS | solar | 11,377 | 6,159 / 10,437 / 15,576 | 7,690 / 13,058 / 19,501 | 2.4 | 2534x | 113,767 |
| RUS | wind | 11,558 | 7,272 / 11,415 / 16,320 | 25,817 / 40,204 / 56,573 | 2.9 | 2525x | n/a |
| IND | solar | 8,848 | 3,242 / 7,010 / 11,558 | 5,164 / 11,117 / 18,315 | 135.5 | 24x | 88,479 |
| IND | wind | 312 | 205 / 504 / 1,511 | 600 / 1,368 / 3,461 | 54.5 | 4x | n/a |
| CHN | solar | 25,729 | 15,610 / 23,908 / 34,388 | 24,782 / 37,990 / 54,696 | 1202.2 | 13x | 257,288 |
| CHN | wind | 9,242 | 5,530 / 9,169 / 13,985 | 17,805 / 28,957 / 42,200 | 640.6 | 9x | n/a |
| ZAF | solar | 4,606 | 2,480 / 3,957 / 5,801 | 4,648 / 7,399 / 10,804 | 11.3 | 220x | 46,055 |
| ZAF | wind | 1,173 | 731 / 1,302 / 2,131 | 2,257 / 3,907 / 6,025 | 4.3 | 169x | n/a |

## Alternative distribution (uniform), GW P5 / P50 / P95

| Country | Tech | Triangular | Uniform |
|---|---|---|---|
| BRA | solar | 7,672 / 12,516 / 18,364 | 5,125 / 10,872 / 19,015 |
| BRA | wind | 742 / 1,345 / 2,684 | 605 / 1,480 / 3,292 |
| RUS | solar | 6,159 / 10,437 / 15,576 | 4,226 / 9,647 / 17,201 |
| RUS | wind | 7,272 / 11,415 / 16,320 | 5,615 / 10,485 / 17,653 |
| IND | solar | 3,242 / 7,010 / 11,558 | 2,004 / 6,026 / 12,330 |
| IND | wind | 205 / 504 / 1,511 | 169 / 620 / 1,991 |
| CHN | solar | 15,610 / 23,908 / 34,388 | 11,423 / 21,934 / 36,860 |
| CHN | wind | 5,530 / 9,169 / 13,985 | 3,884 / 8,424 / 15,077 |
| ZAF | solar | 2,480 / 3,957 / 5,801 | 1,719 / 3,490 / 6,035 |
| ZAF | wind | 731 / 1,302 / 2,131 | 534 / 1,254 / 2,387 |

## Potential with the minimum CF fixed at the low, central and high of the literature (GW: median (P5-P95); threshold value first)

| Country | Tech | Low | Central | High |
|---|---|---|---|---|
| BRA | solar | 0.000: 12,516 (7,672-18,364) | 0.000: 12,516 (7,672-18,364) | 0.112: 12,516 (7,672-18,364) |
| BRA | wind | 0.162: 3,177 (2,032-4,465) | 0.300: 891 (576-1,255) | 0.301: 882 (570-1,243) |
| RUS | solar | 0.000: 10,437 (6,159-15,576) | 0.000: 10,437 (6,159-15,576) | 0.112: 10,400 (6,139-15,519) |
| RUS | wind | 0.162: 13,689 (8,944-19,042) | 0.300: 10,041 (6,500-13,983) | 0.301: 10,008 (6,477-13,937) |
| IND | solar | 0.000: 7,010 (3,242-11,558) | 0.000: 7,010 (3,242-11,558) | 0.112: 7,010 (3,242-11,558) |
| IND | wind | 0.162: 1,932 (986-3,041) | 0.300: 242 (137-375) | 0.301: 237 (134-367) |
| CHN | solar | 0.000: 23,914 (15,612-34,391) | 0.000: 23,914 (15,612-34,391) | 0.112: 23,504 (15,361-33,797) |
| CHN | wind | 0.162: 12,896 (8,176-17,898) | 0.300: 7,405 (4,634-10,294) | 0.301: 7,363 (4,606-10,235) |
| ZAF | solar | 0.000: 3,957 (2,480-5,801) | 0.000: 3,957 (2,480-5,801) | 0.112: 3,957 (2,480-5,801) |
| ZAF | wind | 0.162: 1,951 (1,179-2,761) | 0.300: 966 (574-1,370) | 0.301: 957 (569-1,357) |

Curves potential x minimum CF: `figures/c11/curve_<ISO>_<tech>.png` (data in `outputs/qc/potential_<ISO>.json`, key `curve`).

## Comparison with published national potentials (plausibility, not validation)

| Country | Tech | Source (kind) | Published GW | MC P50 GW | P50 over geometric mean |
|---|---|---|---|---|---|
| IND | wind | PIB26 (gross (hub heights 120 m and 150 m, before land exclusions)) | 696-1,164 | 504 | 0.56x |
| IND | solar | NISE25 (technical, ground-mounted DC; wasteland only, state cap 10%) | 3,343 | 7,010 | 2.09x |
| RUS | wind | IRENA17 (technical energy, hub height not stated; TWh/yr) | 50,000 TWh/yr | 40,204 TWh/yr | 0.80x |
| CHN | solar | WAN22 (technical) | 41,880-41,880 | 23,908 | 0.57x |
| CHN | wind | WAN22 (technical) | 8,690-8,690 | 9,169 | 1.06x |
| ZAF | wind | CSIR16 (technical (all land except exclusion areas)) | 6,700-6,700 | 1,302 | 0.19x |

No published value could be read in full text for BRA (both technologies), RUS solar and ZAF solar (OQ-28). Brazil: press reports give 880 GW above 100 m (INCT-Clima, Agencia FAPESP, 2016, technical plus expanded economic areas) and 246 GW at 100 m (EPE NT PR 04/18, seen only in a search snippet); neither is used because the primary report was not read (CEPEL blocks automated access; the MME slides are images).
