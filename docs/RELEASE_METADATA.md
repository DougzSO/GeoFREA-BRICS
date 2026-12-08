# Release metadata and Zenodo

State on 2026-12-08: **nothing published**. No Git tag, GitHub release, Zenodo deposit or DOI was
created in G36, and the Zenodo-GitHub integration was not enabled or checked.

## Files

| File | Role |
|---|---|
| [CITATION.cff](../CITATION.cff) | Citation shown by GitHub. |
| [.zenodo.json](../.zenodo.json) | Metadata Zenodo reads from a GitHub release; when present, Zenodo uses it instead of `CITATION.cff`. |

Keep title, creators, license and keywords equal in both files.

## Pending author confirmation (G37/G38)

| Item | Current value |
|---|---|
| Name split | Family names `Silva de Oliveira`, given name `Douglas` (assumed from the full name in `LICENSE`). |
| ORCID | Absent; none is recorded in the project. |
| Affiliation, coauthors, author order | Only the author named in `LICENSE`; no affiliation. |
| Release version and date | `0.0.1` from `pyproject.toml` in `CITATION.cff`; no date. `.zenodo.json` has no version, so Zenodo takes the release tag. |
| DOI | Absent. The inconsistency of OQ-07b is still open. |

## Before any release

1. Close the licence and conformity gate of the cartographic products (G37, [STATUS.md](STATUS.md)).
   A GitHub release archived by Zenodo contains the whole repository, including the map figures,
   which are not covered by the MIT license
   ([ATTRIBUTION.md](figures/manuscript/ATTRIBUTION.md)).
2. Complete the secret scan of the full Git history (G37).
3. Confirm the pending items above and plan the separate data DOI.
4. With explicit author authorization only (G38): enable the repository in the Zenodo GitHub settings,
   then create the tag and the GitHub release. Once the repository is enabled, publishing a release
   deposits it on Zenodo and mints a DOI.
