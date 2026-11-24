# Sanity table, Command 9 redone with D-41 (deterministic, central parameters, D-39 and D-41 applied)

Technical capacity = available area (sum of A x f_avail) x rho (low/central/high of `power_density`). Installed: Ember, latest year. Minimum CF (D-41): wind 0.30; solar 0 (central; high 0.1115 from the GHI conversion, OQ-26 closed), so solar capacity is unblocked. TWh/yr = rho x sum(A f_avail CF) x 8760 h / 1e6 with the central rho. Criterion: technical(low) / installed >= 1 in the ten pairs. The Lopez-style ceiling uses solar usable fractions of 1.0 on the classes that are not structural zeros (Command 8d run, same slope, water and protection settings); no wind ceiling was run.

| Country | Tech | Available km2 | % of country | Technical capacity GW, central (rho low-high) | Ember installed GW (year) | Technical low / central over installed | % of available area removed by min CF (D-41) | Central TWh/yr | Lopez-style ceiling GW (before D-41) |
|---|---|---|---|---|---|---|---|---|---|
| BRA | solar | 303,768 | 3.6% | 14,581 (10,966-22,145) | 64.7 (2025) | 170x / 225x | 0.0% | 23,488 | 145,809 (10.0x central) |
| BRA | wind | 301,782 | 3.5% | 1,056 (845-1,509) | 34.9 (2025) | 24x / 30x | 87.6% | 3,455 | n/a |
| RUS | solar | 237,031 | 1.4% | 11,377 (8,557-17,280) | 2.4 (2025) | 3521x / 4682x | 0.0% | 14,215 | 113,775 (10.0x central) |
| RUS | wind | 3,302,490 | 19.5% | 11,559 (9,247-16,512) | 2.9 (2025) | 3211x / 4013x | 31.1% | 42,461 | n/a |
| IND | solar | 184,337 | 5.8% | 8,848 (6,655-13,438) | 135.5 (2025) | 49x / 65x | 0.0% | 14,027 | 88,482 (10.0x central) |
| IND | wind | 89,155 | 2.8% | 312 (250-446) | 54.5 (2025) | 5x / 6x | 93.5% | 937 | n/a |
| CHN | solar | 536,120 | 5.7% | 25,734 (19,354-39,083) | 1202.2 (2025) | 16x / 21x | 0.0% | 40,656 | 257,338 (10.0x central) |
| CHN | wind | 2,640,651 | 28.1% | 9,242 (7,394-13,203) | 640.6 (2025) | 12x / 14x | 51.0% | 30,856 | n/a |
| ZAF | solar | 95,964 | 7.9% | 4,606 (3,464-6,996) | 11.3 (2025) | 308x / 409x | 0.0% | 8,606 | 46,063 (10.0x central) |
| ZAF | wind | 335,202 | 27.5% | 1,173 (939-1,676) | 4.3 (2025) | 217x / 271x | 55.0% | 3,760 | n/a |

All ten pairs have technical(low)/installed >= 1.
