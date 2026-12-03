# Command 11: technical potential with parametric uncertainty

Parametric Monte Carlo (D-42): 20,000 draws per country x technology of the usable fractions (D-39), power density, slope limit, water buffer, minimum capacity factor (D-41) and the protection scenario (equal probabilities); triangular between low and high with the mode at the central (main) and uniform (alternative), OQ-27. Technical capacity = rho x sum(A f_avail); energy = rho x sum(A f_avail CF) x 8760 h.

## Main result

| Country | Tech | Central GW | GW P5 / P50 / P95 | TWh/yr P5 / P50 / P95 | Ember installed GW | P5 / installed | Lopez-style ceiling GW (solar) |
|---|---|---|---|---|---|---|---|
| BRA | solar | 12,349 | 6,627 / 11,048 / 17,157 | 10,687 / 17,765 / 27,579 | 64.7 | 102x | 123,492 |
| BRA | wind | 999 | 702 / 1,267 / 2,497 | 2,226 / 3,814 / 6,586 | 34.9 | 20x | n/a |
| RUS | solar | 11,402 | 6,172 / 10,459 / 15,616 | 7,709 / 13,096 / 19,553 | 2.4 | 2540x | 114,023 |
| RUS | wind | 11,589 | 7,284 / 11,435 / 16,335 | 25,857 / 40,280 / 56,616 | 2.9 | 2529x | n/a |
| IND | solar | 8,946 | 3,295 / 7,076 / 11,601 | 5,254 / 11,221 / 18,373 | 135.5 | 24x | 89,459 |
| IND | wind | 321 | 210 / 511 / 1,521 | 616 / 1,386 / 3,485 | 54.5 | 4x | n/a |
| CHN | solar | 25,701 | 15,599 / 23,893 / 34,363 | 24,765 / 37,957 / 54,650 | 1202.2 | 13x | 257,006 |
| CHN | wind | 9,231 | 5,531 / 9,161 / 13,975 | 17,797 / 28,947 / 42,169 | 640.6 | 9x | n/a |
| ZAF | solar | 4,600 | 2,476 / 3,952 / 5,794 | 4,641 / 7,390 / 10,798 | 11.3 | 220x | 45,995 |
| ZAF | wind | 1,172 | 730 / 1,301 / 2,129 | 2,253 / 3,903 / 6,018 | 4.3 | 169x | n/a |

## Alternative distribution (uniform), GW P5 / P50 / P95

| Country | Tech | Triangular | Uniform |
|---|---|---|---|
| BRA | solar | 6,627 / 11,048 / 17,157 | 4,489 / 9,602 / 17,457 |
| BRA | wind | 702 / 1,267 / 2,497 | 571 / 1,376 / 3,048 |
| RUS | solar | 6,172 / 10,459 / 15,616 | 4,242 / 9,678 / 17,226 |
| RUS | wind | 7,284 / 11,435 / 16,335 | 5,625 / 10,502 / 17,665 |
| IND | solar | 3,295 / 7,076 / 11,601 | 2,049 / 6,088 / 12,387 |
| IND | wind | 210 / 511 / 1,521 | 173 / 628 / 2,006 |
| CHN | solar | 15,599 / 23,893 / 34,363 | 11,415 / 21,912 / 36,826 |
| CHN | wind | 5,531 / 9,161 / 13,975 | 3,882 / 8,420 / 15,069 |
| ZAF | solar | 2,476 / 3,952 / 5,794 | 1,716 / 3,486 / 6,027 |
| ZAF | wind | 730 / 1,301 / 2,129 | 534 / 1,253 / 2,384 |

## Potential with the minimum CF fixed at the low, central and high of the literature (GW: median (P5-P95); threshold value first)

| Country | Tech | Low | Central | High |
|---|---|---|---|---|
| BRA | solar | 0.000: 11,048 (6,627-17,157) | 0.000: 11,048 (6,627-17,157) | 0.112: 11,048 (6,627-17,157) |
| BRA | wind | 0.162: 2,835 (1,785-4,237) | 0.300: 854 (550-1,223) | 0.301: 846 (545-1,211) |
| RUS | solar | 0.000: 10,459 (6,172-15,616) | 0.000: 10,459 (6,172-15,616) | 0.112: 10,418 (6,148-15,544) |
| RUS | wind | 0.162: 13,711 (8,963-19,066) | 0.300: 10,061 (6,511-13,994) | 0.301: 10,027 (6,490-13,950) |
| IND | solar | 0.000: 7,076 (3,295-11,601) | 0.000: 7,076 (3,295-11,601) | 0.112: 7,076 (3,295-11,600) |
| IND | wind | 0.162: 1,957 (1,006-3,052) | 0.300: 247 (141-377) | 0.301: 242 (138-370) |
| CHN | solar | 0.000: 23,899 (15,601-34,368) | 0.000: 23,899 (15,601-34,368) | 0.112: 23,487 (15,343-33,765) |
| CHN | wind | 0.162: 12,885 (8,172-17,881) | 0.300: 7,400 (4,631-10,287) | 0.301: 7,358 (4,604-10,228) |
| ZAF | solar | 0.000: 3,952 (2,476-5,794) | 0.000: 3,952 (2,476-5,794) | 0.112: 3,952 (2,476-5,794) |
| ZAF | wind | 0.162: 1,949 (1,177-2,760) | 0.300: 965 (573-1,370) | 0.301: 956 (568-1,357) |

Curves potential x minimum CF: `figures/c11/curve_<ISO>_<tech>.png` (data in `outputs/qc/potential_<ISO>.json`, key `curve`).

## Comparison with published national potentials (plausibility, not validation)

| Country | Tech | Source (kind) | Published GW | MC P50 GW | P50 over geometric mean |
|---|---|---|---|---|---|
| IND | wind | PIB26 (gross (hub heights 120 m and 150 m, before land exclusions)) | 696-1,164 | 511 | 0.57x |
| IND | solar | NISE25 (technical (ground-mounted, DC; wasteland only, at most 10% of the wasteland of each state)) | 3,343 | 7,076 | 2.12x |
| RUS | wind | IRENA17 (technical (annual energy; hub height and exclusions not stated in the paper, which cites APREN 2016)) | 50,000 TWh/yr | 40,280 TWh/yr | 0.81x |
| CHN | solar | WAN22 (technical) | 41,880 | 23,893 | 0.57x |
| CHN | wind | WAN22 (technical) | 8,690 | 9,161 | 1.05x |
| ZAF | wind | CSIR16 (technical (all land except exclusion areas)) | 6,700 | 1,301 | 0.19x |

No published value could be read in full text for BRA (both technologies), RUS solar and ZAF solar (OQ-28). Brazil: press reports give 880 GW above 100 m (INCT-Clima, Agencia FAPESP, 2016, technical plus expanded economic areas) and 246 GW at 100 m (EPE NT PR 04/18, seen only in a search snippet); neither is used because the primary report was not read (CEPEL blocks automated access; the MME slides are images).
