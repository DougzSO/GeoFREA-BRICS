# CLAUDE.md: GeoFREA-BRICS (GFB)

Manuscript RENE-D-26-07749, *Renewable Energy* (rejected; re-submission conditional on the EiC items).
Single source of commands: `D:\Douglas\GFB_COMANDOS_v2.md`. Commands run in order.
Docs and code are in US English. Conversation with the author is in Portuguese (Brazil).

## Execution rules (apply to every command)

1. **[DONE]**: when a command meets its completion criterion, edit the commands file, append
   ` [DONE YYYY-MM-DD]` to the command title and add a `Resultado:` line (1-3 sentences plus the
   report path). A partial command gets ` [PARCIAL]` and the list of what is missing.
2. **Commit**: no commit or push without authorization. At the end of each command that writes
   code, show the diff summary and stop. Commit only when the author sends `COMMIT Cn` (one commit
   per command, English message, format `Cn: <summary>`).
3. **Decisions**: every methodological decision goes into `docs/METHODOLOGY.md` (ID `D-xx`,
   statement, rationale, ABNT source). Without a primary source, the decision enters
   `docs/OPEN_QUESTIONS.md` as `OPEN` and is never decided by Claude Code.
4. **Numbers**: no parameter is a single value. Every parameter has `low / central / high` plus a
   source. Every headline result is reported as median and P5-P95 interval.
5. **External data**: acquired by code (Python) with a manifest (`url`, `sha256`, `bytes`,
   `accessed_utc`, `license`). If a URL fails, an equivalent alternative source may be sought and
   the swap is recorded in the manifest and in METHODOLOGY.
6. **Read-only locations**: `D:\Douglas\DOUTORADO\database\raw`,
   `D:\Douglas\DOUTORADO\geoworld_framework` (source A),
   `D:\Douglas\THESIS\Codigo GeoWorld Maio 2026` (source B),
   `D:\Douglas\DOUTORADO\GeoFREA` and `GeoFREA_data` (GeoFREA thesis). Never write, move or run
   code there.
7. **Separation**: GFB and the GeoFREA thesis share no terminology, decision IDs, docs or issue
   lists. Fetch code from the thesis may be read as a technical reference and rewritten in GFB,
   never imported. No import of source A or of the thesis code in this repo.
8. Scripts longer than 30 s show progress and estimated time, with unbuffered output.
9. Documentation and code in US English.

## Locations

| Item | Path |
|---|---|
| Local repo | `C:\Users\User\Desktop\DOUGLAS\DOUTORADO\PHD RELATED WORKS\GeoFREA-BRICS` |
| Remote | `https://github.com/DougzSO/GeoFREA-BRICS.git` (public, by the author's decision) |
| GFB data (new downloads, clips, cache, outputs, figures) | `D:\Douglas\DOUTORADO\GeoFREA-BRICS_data\` with `raw_new\`, `interim\`, `outputs\`, `figures\`, `manifests\` |
| Shared input | `D:\Douglas\DOUTORADO\database\raw` (read-only, referenced by manifest with hash) |
| Temporary files and audits | `C:\dev\_audits\` (only this lives in `C:\dev`) |
| Main code source | A: `geoworld_framework` @ `fc7b43d` |

Paths are read from environment variables (`GFB_DATA_ROOT`, `GFB_RAW_ROOT`) and `config/settings.yaml`,
never hardcoded in source.

## Scope decisions

See `docs/METHODOLOGY.md` (D-01 to D-14). Do not reintroduce biomass, OWA, GHG/MACC, population,
seismic, transport decarbonization, OAT sensitivity or any threshold sweep.

## Working agreements

- Hard-coded constants are not allowed in pipeline code; they live in config with range and source.
- No silent fallbacks: missing coverage raises an error.
- Secrets (`.env`, tokens) are never printed, logged or committed.
