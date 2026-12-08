# Release metadata and Zenodo

State on 2026-12-08: **nothing published**. No Git tag, GitHub release, Zenodo deposit or DOI was
created in G36, and the Zenodo-GitHub integration was not enabled or checked.

## Files

| File | Role |
|---|---|
| [CITATION.cff](../CITATION.cff) | Citation shown by GitHub. |
| [.zenodo.json](../.zenodo.json) | Metadata Zenodo reads from a GitHub release; when present, Zenodo uses it instead of `CITATION.cff`. |

Keep title, creators, license and keywords equal in both files.

## Author fields and pending confirmations (G38)

| Item | Current value |
|---|---|
| Name split | Family names `Silva de Oliveira`, given name `Douglas` (assumed from the full name in `LICENSE`). |
| ORCID | `0009-0003-6857-0122`, given by the author on 2026-12-08; in both files. |
| Affiliation, coauthors, author order | Software authorship: only the author named in `LICENSE`; no affiliation. The authorship of the article is separate; confirm at deposit whether it should change these fields. |
| Release version and date | `0.0.1` from `pyproject.toml` in `CITATION.cff`; no date. `.zenodo.json` has no version, so Zenodo takes the release tag. |
| DOI | Absent: the author creates it later. The files cite no GeoWorld DOI (OQ-07b, [AUDIT_G37_LICENCES_SECURITY.md](AUDIT_G37_LICENCES_SECURITY.md), section 5). |

## Before any release

1. Close the external publication gate of the cartographic products: the G37 audit is done; the written
   answer of UNEP-WCMC on the map images is not available (OQ-55,
   [AUDIT_G37_LICENCES_SECURITY.md](AUDIT_G37_LICENCES_SECURITY.md), section 7).
   A GitHub release archived by Zenodo contains the whole repository, including the map figures,
   which are not covered by the MIT license
   ([ATTRIBUTION.md](figures/manuscript/ATTRIBUTION.md)).
2. Repeat the secret scan on the commit that is released.
3. Confirm the pending items above and the scope of the separate data DOI (proposal in the audit, section 4).
4. Decide the content of the archive. A GitHub release archive contains every tracked file; an
   `export-ignore` rule in `.gitattributes` can keep the map images out of it (not applied).
5. With explicit author authorization only (G38): enable the repository in the Zenodo GitHub settings,
   then create the tag and the GitHub release. Once the repository is enabled, publishing a release
   deposits it on Zenodo and mints a DOI.
