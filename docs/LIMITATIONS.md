# Limitations

Running list of known limitations, updated as commands complete. Each entry: ID, description,
origin (command or decision), effect on results, treatment in the manuscript.

| ID | Description | Origin | Effect | Treatment |
|---|---|---|---|---|
| L-01 | Screening-level analysis: no hourly dispatch, no grid-integration or curtailment modeling. | Scope | Potentials are upper bounds before system constraints | State in Discussion |
| L-02 | Solar resource (GSA PVOUT) ends at about 60 degrees N in Russia (measured: valid on 99.0% of the national area at 59N, 2.4% at 60N); D-08 first assumed 65N. | D-08, D-25 | Russian area north of the measured limit is masked for solar | Report the masked area in km2 and as a share (D-25) |
| L-03 | Pre-existing data defects of source A (WDPA, roads) make the published results not reproducible. | D-03 | Article presents new results only | Disclose in cover letter (F5) |
| L-04 | China restricts 2,981 protected areas that are not in any public WDPA download (149 public sites, 105 polygons). | C6a, D-04 | Exclusions in China are underestimated by an unknown area | State in Methods and Discussion; no data source closes it |
| L-05 | Land-cover tiles are 10 m for Brazil and about 100 m for Russia, China, India and South Africa. | C6a, D-09 | Small features are better resolved in Brazil | Aggregate class fractions to 0.01 degrees identically in all countries (Command 7); state the source resolution |
| L-06 | GWA country files and the local DEM end at 33.3N and 34.5N in India (Ladakh side, about 2.7% of the GADM area for wind). | C6a, D-07 | The area has no wind capacity factor | Mask and report the area (D-20 extension, L-07) |
| L-07 | Masks of D-20: Russia north of 78N and east of 180E (all technologies), India wind north of 33.28N; Russia solar north of 65N (D-08). | D-08, D-20 | Masked area has no potential and is excluded from the no-NaN test | Report each mask area in km2 and as share of the national area (Command 7) |
| L-08 | India WDPA is a simplified API extract with mostly "Not Reported" categories. | D-22 | Area statistic within about 1% of full resolution for Brazil; category scores depend on OQ-02 | State in Methods; gate against Protected Planet coverage (10%) |
| L-09 | The GWA wind layers have no data in Arunachal Pradesh and parts of Jammu and Kashmir (India, 94,561 km2 on land beyond the D-20 mask) and in disputed areas of China (35,890 km2). | C7, D-24 | Those cells leave the wind domain (D-24); coverage is above the 95% gate (India 96.9%, China 99.6%) | Report the areas per country and layer |
| L-10 | CLOSED by D-24: the local DEM leaves about 0.12% of India (river delta and coastal water, 3,547 km2) and 0.04% of China (south coast of Hainan, 3,425 km2) without terrain data; those cells leave the eligible domain. | C7, D-24 | Mostly water, removed anyway | Reported with the D-24 areas |
| L-11 | The fractions of D-28 (land cover, protected areas, slope, water) are multiplied as if independent inside a cell. Protected areas and water are rasterized at fine resolution but are not overlaid with the 10 m or 100 m land-cover classes, so a cell can count the same area twice (for example a lake inside a protected area is removed by both factors) or be correlated with slope. | D-28 | f_avail is a lower bound where fractions overlap; the effect is not quantified | State in Methods; test on one country by overlaying at fine resolution (future work) |
| L-12 | Distances to roads and transmission lines are measured from the centers of the 0.01 degree cells touched by a line, capped at 100 km. | C8 | Accuracy about 1 km, small against the 5 and 20 km decay distances | State in Methods |
| L-13 | WDPA point records have no area and are ignored; marine and coastal polygons only count where they overlap national land cells. | C8, D-28 | Small protected sites recorded as points are not excluded | State in Methods |
| L-14 | HydroRIVERS includes every river above 0.1 m3/s, so the riparian setback (0.5 km, OPEN) is applied to small streams as well. OSM transmission lines are as complete as the OSM mapping of each country. | C8 | Water and grid criteria depend on the completeness of the sources | State in Methods |

