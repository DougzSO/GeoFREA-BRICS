# Limitations

Running list of known limitations, updated as commands complete. Each entry: ID, description,
origin (command or decision), effect on results, treatment in the manuscript.

| ID | Description | Origin | Effect | Treatment |
|---|---|---|---|---|
| L-01 | Screening-level analysis: no hourly dispatch, no grid-integration or curtailment modeling. | Scope | Potentials are upper bounds before system constraints | State in Discussion |
| L-02 | Solar resource (GSA PVOUT) ends at 65 degrees N; Russian area north of it is masked. | D-08 | Masked area excluded from solar potential | Report masked area in km2 |
| L-03 | Pre-existing data defects of source A (WDPA, roads) make the published results not reproducible. | D-03 | Article presents new results only | Disclose in cover letter (F5) |
| L-04 | China restricts 2,981 protected areas that are not in any public WDPA download (149 public sites, 105 polygons). | C6a, D-04 | Exclusions in China are underestimated by an unknown area | State in Methods and Discussion; no data source closes it |
| L-05 | Land-cover tiles are 10 m for Brazil and about 100 m for Russia, China, India and South Africa. | C6a, D-09 | Small features are better resolved in Brazil | Aggregate class fractions to 0.01 degrees identically in all countries (Command 7); state the source resolution |
| L-06 | GWA country files and the local DEM end at 33.3N and 34.5N in India (Ladakh side, about 2.7% of the GADM area for wind). | C6a, D-07 | The area has no wind capacity factor | Mask and report the area, or add another source (OQ-12) |

