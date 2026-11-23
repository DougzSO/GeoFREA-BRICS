# Limitations

Running list of known limitations, updated as commands complete. Each entry: ID, description,
origin (command or decision), effect on results, treatment in the manuscript.

| ID | Description | Origin | Effect | Treatment |
|---|---|---|---|---|
| L-01 | Screening-level analysis: no hourly dispatch, no grid-integration or curtailment modeling. | Scope | Potentials are upper bounds before system constraints | State in Discussion |
| L-02 | Solar resource (GSA PVOUT) ends at about 60 degrees N in Russia (valid on 0.6-2.4% of the area between 60 and 65N, none beyond); D-08 assumed 65N. | D-08, C7 | 3.96 M km2 of the Russian solar domain (33%) has no PVOUT | Report the area; decision in OQ-15 |
| L-03 | Pre-existing data defects of source A (WDPA, roads) make the published results not reproducible. | D-03 | Article presents new results only | Disclose in cover letter (F5) |
| L-04 | China restricts 2,981 protected areas that are not in any public WDPA download (149 public sites, 105 polygons). | C6a, D-04 | Exclusions in China are underestimated by an unknown area | State in Methods and Discussion; no data source closes it |
| L-05 | Land-cover tiles are 10 m for Brazil and about 100 m for Russia, China, India and South Africa. | C6a, D-09 | Small features are better resolved in Brazil | Aggregate class fractions to 0.01 degrees identically in all countries (Command 7); state the source resolution |
| L-06 | GWA country files and the local DEM end at 33.3N and 34.5N in India (Ladakh side, about 2.7% of the GADM area for wind). | C6a, D-07 | The area has no wind capacity factor | Mask and report the area (D-20 extension, L-07) |
| L-07 | Masks of D-20: Russia north of 78N and east of 180E (all technologies), India wind north of 33.28N; Russia solar north of 65N (D-08). | D-08, D-20 | Masked area has no potential and is excluded from the no-NaN test | Report each mask area in km2 and as share of the national area (Command 7) |
| L-08 | India WDPA is a simplified API extract with mostly "Not Reported" categories. | D-22 | Area statistic within about 1% of full resolution for Brazil; category scores depend on OQ-02 | State in Methods; gate against Protected Planet coverage (10%) |
| L-09 | The GWA wind layers have no data in Arunachal Pradesh and parts of Jammu and Kashmir (India, 94,561 km2 on land beyond the D-20 mask) and in disputed areas of China (35,890 km2). | C7, D-23 | No wind potential there; the 99.9% coverage criterion is not met for India (96.9%) and China (99.6%) | Report the areas; decision in OQ-14 |
| L-10 | The local DEM and slope leave about 0.12% of India (river delta and coastal water inside the GADM polygon, 3,547 km2 of elevation) and 0.04% of China (south coast of Hainan, 3,425 km2) without terrain data. | C7 | Cells without terrain stay NaN; they are mostly water, removed by the water exclusion in Command 8 | Report the area |
