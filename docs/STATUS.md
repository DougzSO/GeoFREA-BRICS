# GFB Operational Status

Single manual source of the **current operational state**. It does not replace the master plan, the
external queue or the scientific sources; it points to them. Update it only when the operational
state really changes (see [DOC_SYNC_POLICY.md](DOC_SYNC_POLICY.md)). Do not refresh dates or the HEAD
mechanically.

Last checked: 2026-12-03 against Git `a5470dd` on `main` (six local commits ahead of `origin/main`
before the pre-S5 push; the push is recorded in the external queue).

<!-- session-start:begin -->
- Phase: G32 full run (code frozen since the modernizations; D-67 and D-68). Last closed task: **G31** (DONE 2026-12-06, pre-freeze documentation; G26 closed C15 as limited validation, `RESULTS_C15.md`; G25 C15 V2 for Brazil only, D-77 and L-65; G24, G30, G29, G28, G27, G23, G22, G32b and G21 closed). Next in queue order: **G33** (C16 scientific freeze; needs the owner's final review), not started; the external queue pointer follows the ledger (`status_sync.py`, no fixed task) and is on G33.
- G32-S0, S1 and S2 done; S3 recorded done in the external queue (see note below); S4 done with one methodological caveat (D-69: D-49 validation of ZAF wind at capture 0.70 accepted by exception, not a pass); S5 `COMPLETED_WITH_DEFERRED_G32B_ITEMS` (2026-12-03; the deferred item D11/A8 was resolved in G32b, see the table).
- C13c DONE WITH SCOPE LIMITATION; C15 CLOSED WITH SCOPE LIMITATION; C16 and C17 pending. G17-G21 are post-release backlog, off the critical path.
- Open owner items: OQ-07b DOI/version release metadata (G37/G38). OQ-03, OQ-05, OQ-06, OQ-08, OQ-18, OQ-25 and OQ-50 have recorded dispositions; OQ-48 was resolved 2026-12-03.
- doc_sync: implemented; hooks installed locally; SessionStart and Stop proven by real events (including a Stop `block`).
<!-- session-start:end -->

## Execution state

| Item | State | Source |
|---|---|---|
| G32-S0 (preflight, pilot) | Done 2026-12-03 (closure audit): suite, Ruff, clean checkout and manifest, ten C14 hashes and 38 inputs recorded, `by_country` of the memory gate committed (`da547b0`, `2225ee3`; later capped by D-68). The RUS pilot was cancelled by the owner (2026-12-01) and replaced by the S1 to S3 measurements. | External queue; D-67, D-68 |
| G32-S1 (RUS, ZAF, CHN) | Done 2026-12-02 | External queue; [METHODOLOGY.md](METHODOLOGY.md) D-67 |
| G32-S2 (BRA, IND) | Done 2026-12-02 | External queue; D-67 |
| G32-S3 (next stages, five countries) | Recorded **done** 2026-12-02 in the external queue (code `79b8d32`, memory gate D-68). The run report lives in a protected run directory that this task did not open, so the numbers are not re-verified here. | External queue; D-68 |
| G32-S4 (C14/Sobol, level (a) competitiveness) | **`COMPLETED_WITH_AUTHOR_APPROVED_DEVIATION` (2026-12-03); not all gates passed.** The D-49 validation of **ZAF onshore wind at capture rate 0.70 exceeded the 2% tolerance (2.73%, +0.73 percentage points)**; the author accepted that single case for this run as `ACCEPTED_WITH_AUTHOR_APPROVED_DEVIATION` ([METHODOLOGY.md](METHODOLOGY.md) D-69, [LIMITATIONS.md](LIMITATIONS.md) L-59); the rule and tolerance are unchanged, the original validation stays `passed: false`, the exception is not general; OQ-50 is closed with an author-approved deviation confined to G32-S4, not a PASS. ZAF solar (three capture rates) and ZAF wind at capture rates 1.00 and 0.85 pass. Done: Sobol of the five countries (run `G32S4_FIVE_20261203`, ten protected C14 hashes equal to the ten of the run); `competitiveness --level a` for the five countries in `outputs/qc/competitiveness_level_a/` (exit 0, own RNG manifest with section `d49_validation`; the unvalidated first attempt is archived as `competitiveness_level_a_unvalidated_20261203`); `draft_closure` (`economics_closure.json` and preview, `--apply-doc` not used, docs unchanged). The five level (b) files were not touched. The rebuilt Russian results are recorded in `rus_rebuild_provenance_20261203.json` (promoted 2026-12-03 on owner approval); OQ-49 is RESOLVED (2026-12-03). | External queue; D-69 |
| G32-S5 (numbers, reports, comparison) | **`COMPLETED_WITH_DEFERRED_G32B_ITEMS` (2026-12-03).** Eight modules exit 0; `potential.numbers` 11,476 numbers (43 formerly unsourced keys now sourced, none changed). Authorized promotion done to the G32 data root (176 new files, SHA-256 verified; manifest `manifests/promotion_S5_20261203.csv`): `manuscript_numbers.json`, `gem_threshold.json`, `ghi_conversion.json`, `sobol_independence.json`, figures `c13`, `c13b`, `manuscript`; the five composed competitiveness files are in `outputs/qc/competitiveness_s5_composite/` with `composite_manifest.json`, and the canonical level (b) and level (a) files are unchanged. The staging root is kept as immutable evidence. Decisions in [METHODOLOGY.md](METHODOLOGY.md) D-70 (level (a) without carbon is the manuscript benchmark; T1 = assumptions, T2 = technical potential at exact theta) and [LIMITATIONS.md](LIMITATIONS.md) L-60 (BRA level (b) magnitude not decomposed). D5 wording corrected (maximum 0.019%, CHN solar); D3 verified (0.09% to 0.60%, L-11 holds). **D11/A8 was `DEFERRED_TO_G32B` at the end of S5 and was resolved technically in G32b (see the G32b row).** G27 editorial audit was PREPARED, NOT DONE, and remains next in the queue. C15 and G23 are closed within their documented scopes; EI-07 remains prepared only. `RESULTS_C12`, `C13`, `C13b`, `C13c` regenerated in the repository, not committed. | External queue; external audit folder `GFB_G32_S5_20261203` (outside the repository) |
| G32b (reconciliation) | **`DONE` (2026-12-03).** D11/A8 resolved technically (the same four BRA gas units limited to 1.0; draw counts solar / wind 83/77, 36/29, 34/29, 21/23 of 100 against the D-62 range shares 78/30/28/21%, within 1.4 binomial standard deviations; D-62 unchanged, amendment in D-70); 11,476 keys reconciled; D12 updated (suitability top-25% P5-P95 width 0.47% to 2.39%); D13 `SANITY_C9.md` refreshed from the G32 keys; D1 counts defined (149 sites read = 106 polygons + 43 points; 119 kept = 95 + 24); D15 and D16 carry supersession notes; L-04, L-08, L-30 (D-69 caveat), L-43. **D14:** `RESULTS_C10.md` and `RESULTS_C11.md` were rebuilt from the G32 JSONs (no C10/C11 rerun) by a temporary deterministic script kept in the audit folder, not in the repository; the script was first validated by regenerating the previous reports from the pre-G32 root (identical for C10; only two hand-worded rows of C11 differ), the previous files are backed up with SHA-256, and the new C11 cells equal the `manuscript_numbers.json` keys (0 mismatches). **D18:** `TECHNICAL_MATRIX_RECONCILED; RESPONSE_DRAFT_DEFERRED_TO_G22_G28` (classification in the matrix, no item closed without evidence). A2 and A3 stay open (no change to `config/economics.yaml`). D3 and D5 rest on the S5 evidence. | External queue; external audit folder `GFB_G32B_20261203` (outside the repository) |
| G21 (docs reorganization) | **Concluded for the G22 dependency (author decision, 2026-12-03); physical moves deferred to G31.** Deliverable: read-only reference audit of the 44 files of `docs/`, classification by dependency and a preservation policy ([README.md](README.md)). No file moved: files named in code, config or tests cannot move without a change that forces a repeat of G32 (and `config/parameters.yaml` is hashed in `manuscript_numbers.json`), and the rest appear in dated evidence records whose paths are not rewritten. The moves are evaluated jointly in G31 and are not a prerequisite of G22. | External queue; external audit folder `GFB_G32B_20261203` (outside the repository; `G21_reference_scan.txt`) |
| G22 (evidence extraction) | **`DONE_WITH_RESERVATIONS` (2026-12-03).** Extracted or verified from existing outputs, no pipeline run. R2.6 `DONE` (max abs Spearman 0.0472 < 0.05, 40 streams, 5,000 draws; tests stream independence only). R2.5 `DONE` (D-29 updated: four criteria, 60 pairs, max 0.6615, none >= 0.8; grid-road >= 0.6 in CHN solar, CHN wind, RUS wind). R2.3/A5 `DONE_WITH_DOCUMENTED_PROVENANCE` (`wind_onshore.RUS` kept at 0.0591, the median of FRI26 7.7% and the DAM26 floor 4.1%; IRENA 2023 6.3% nominal is an external benchmark only). R4.2/A6 `DONE` (RUS area 16,925,923 km2, geodesic difference 5.8e-06). **R2.7 `ADDRESSED_WITH_SCOPE_LIMITATION`** (150 accepted matrices per pair, acceptance 0.90 to 1.00; weights reported as P05, median, P95; P10/P90 were not stored, L-61). **R4.4 `ADDRESSED_WITH_SCOPE_LIMITATION`** (D-56 APPROVED for the executed design only; variance decomposition of the LCOE, not a cost composition in USD/MWh, L-62; wording goes to G28 / A7). A1 verified (ceiling exactly 10.0x), A2 explained, L-39 and G-01 stay closed. | External audit folder `GFB_G22_B1_20261203` (outside the repository; `G22_B1_REPORT.md`) |
| G23 (harmonized 2023 comparison) | **`DONE_WITH_SCOPE_LIMITATION` (2026-12-03).** Ember 2023 table for the five countries (120 cells, source and hash per cell) and 20 potential/demand and potential/capacity ratios with P5-P50-P95 at the exact central theta (D-70); the intervals are conditional on fixed 2023 denominators and attribute no uncertainty to Ember ([METHODOLOGY.md](METHODOLOGY.md) D-71). The solar capacity ratio is DC technical potential / AC installed capacity, indicative only ([LIMITATIONS.md](LIMITATIONS.md) L-63). Model installed capacity (reference year 2025) is 1.28 to 1.97 times Ember 2023 for solar and 1.14 to 1.45 for wind; reported, not reconciled. A complementary external validation (D-72, tool `scripts/validation/g23_external_validation/`) compared 64 cells with IRENASTAT, EPE, NEA, MNRE and SO UPS: 26 `VERY_CLOSE`, 3 `SMALL_DIFFERENCE`, 8 `MATERIAL_DIFFERENCE`, 9 `NOT_COMPARABLE`, 18 `NOT_AVAILABLE`; coverage is unequal, demand is corroborated only for BRA, ZAF has IRENASTAT only and the generation differences and the Russian solar difference stay open ([LIMITATIONS.md](LIMITATIONS.md) L-64); the Ember release of 2026-12-01 is identical to the baseline for 2023. It is not a full external validation of the five countries. No pipeline run, no model code change; output `outputs/g23_harmonized_2023/` of the GFB data root; 15 validation checks passed. | External audit folder `GFB_G23_20261203` (outside the repository) |
| C7 | CLOSED AS SUPERSEDED BY D-24/D-25 (G31, 2026-12-06; decision Q3) | Coverage values read in `outputs/qc/harmonization_<ISO>.md` and [METHODOLOGY.md](METHODOLOGY.md) D-24, D-25: IND wind 0.9687, CHN wind 0.9961, IND elevation 0.9988, RUS PVOUT 99.0% at 59N and 2.4% at 60N (solar mask from 60N). Gaps in L-02, L-09, L-10. |
| C8b, C8c | CLOSED AS ENDED BY C8d (G31, 2026-12-06; decision Q4) | Residue: OQ-25/L-19 (CLOSED) and OQ-18 (CLOSED as superseded; remaining AUTHOR_ASSUMPTION parameters in L-17 and L-66). See [LIMITATIONS.md](LIMITATIONS.md), [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md). |
| C13b | DONE WITH LIMITATION L-36 (G31, 2026-12-06; decision Q5) | Also L-32 and L-37; evidence [RESULTS_C13b.md](RESULTS_C13b.md). |
| C13c | DONE WITH SCOPE LIMITATION (G31, 2026-12-06; decision Q6) | G14 verified the BRA/ZAF P(top 25%) rasters (L-39 CLOSED). Anchors (i) to (iii) missing or regional (OQ-35 to OQ-40), BRA provisional (PDE 2034), IND upper bound only (L-36); evidence [RESULTS_C13c.md](RESULTS_C13c.md). |
| C15 | CLOSED WITH SCOPE LIMITATION (G26, 2026-12-06) | Limited validation only (V2 Brazil, D-77, L-65); [RESULTS_C15.md](RESULTS_C15.md). The literal ONS-SIGA crosswalk is 0 of 349; 317 of 349 suffix-normalized key matches are diagnostic, not a validation ([DATA_MANIFEST.md](DATA_MANIFEST.md)). |
| C16, C17 | Pending | Same |
| G17-G21 | Post-release backlog; not done, not blocking G32 | External queue |

Queue order in force (owner decision, 2026-12-01): G32-S0..S5, G32b, G22, G23, G27, G28, G29, G30,
G24-G26 (C15), G31, G33 to G38. Between G32 and G33 only docs, figures and extractions from the
outputs; a pipeline code change forces a repeat of G32.

## Blocks and owner decisions

- D-56 (Sobol design) is `APPROVED` for the design executed in G32-S4 only; open questions are listed in [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md).
- WDPA: BRA and IND are `NOT PASSED` but owner-accepted; derived rasters are rebuilt in the G32 run
  ([DATA_MANIFEST.md](DATA_MANIFEST.md), [LIMITATIONS.md](LIMITATIONS.md)).
- Re-submission depends on the editor-in-chief items; the owner's authorization is a declaration
  recorded in the queue, not a document checked here.

- D-69 (2026-12-03): author-approved exception to D-49 for ZAF wind at capture 0.70 in G32-S4 only; the broader
  question of the stability of the D-49 criterion was OQ-50, CLOSED WITH AUTHOR-APPROVED DEVIATION (D-69, 2026-12-03; not a PASS). Never describe the D-49 validation as fully met.

## Operational limitations

- Full suite reference: 695 passed, 0 failed, 66 deselected (2026-12-03, after `a5470dd`, which fixed the
  earlier hygiene false positive). `PROGRESS.json` stays archived and is not to be recreated.

- The active G32-S3 run directory and all data roots are outside the scope of documentation sync.
- `docs/RESULTS_C*.md` are generated; never edit them by hand.
- A local `.ok` marker alone is not proof of scientific conformity.
- G32-S3: the external queue and the claude-kit registry agree it is done (owner decision, 2026-12-02: the
  earlier "prepared, not executed" was outdated). The two older queue lines were marked superseded the same day.
  The scientific evidence of the run was not re-examined during the documentation migration.
- Migration backup: the pre-edit original of the local-only `TERMINAL_PLAYBOOK.md` was never hashed or
  tracked in Git, so it is not recoverable exactly; only a labelled reconstruction exists. The backup is not
  fully intact for that one file.

## Continuity (external, not monitored by doc_sync)

- External queue `GFB_PROXIMA_SESSAO.md`: authority for the next task. Read only its fixed rules and the
  `[PRÓXIMA]` block. Its path is configured in local, unversioned state (see the policy).
- Master plan G13-G38 (local-only): authority for dependencies. Consult only the sections of the task.
- `GFB_COMANDOS_v2.md`: history and specification of C1-C17. Look up by command id.
- claude-kit registry `GeoFREA-BRICS.txt`: external event record, updated manually at the end of a task.
- Claude Code memory: a compact index of paths and rules only; it is not an operational source.

## doc_sync

- Implementation: [DOC_SYNC_POLICY.md](DOC_SYNC_POLICY.md), [DOC_SYNC_MAP.json](DOC_SYNC_MAP.json),
  `scripts/maintenance/doc_sync.py`, `scripts/maintenance/doc_sync_hook.ps1`. Baseline taken before the
  migration (`84a3314c81a639eb`, 206 files, HEAD `79b8d32`); `PROGRESS.json` archived unchanged.
- Tests: `tests/test_doc_sync.py`, 16 focused unit tests, passed on 2026-12-02 (synthetic repositories only;
  no suite, pipeline or data run).
- Hook evidence, kept separate:
  - SessionStart: **proven** by one real line in `.claude/doc-sync-events.jsonl` (`SessionStart`,
    `2026-12-02T19:24:15Z`, `allow`, exit 0), written when the owner opened a new session after the hooks were
    installed.
  - Stop: **proven** by real lines in the log (`Stop`, `allow`, exit 0; first `2026-12-02T19:15:58Z`, second
    `2026-12-02T19:19:50Z`), written at natural ends of turn; the hooks were picked up mid-session, with the
    Git Bash form of `$CLAUDE_PROJECT_DIR`. A real `block` (`2026-12-02T19:24:38Z`, exit 2) was also produced by
    one deliberately unclassified STATUS change; the hook message reached the agent and was resolved by the cycle.
  - A manual wrapper run or a synthetic event is not proof of automatic dispatch.
- CI: no workflow exists in the repository yet (planned in G36), and no SHA-bound CI result is recorded.
  Never state that the current HEAD passed CI from a result for another SHA.

## 2026-12-05 OWNER CLOSEOUT

- **C13c ? DONE WITH SCOPE LIMITATION:** owner decision Q6 and G14 evidence verify the P(top 25%) BRA/ZAF rasters; L-39 was closed after verification. Do not imply every ancillary issue was independently resolved.
- **C15 ? CLOSED WITH SCOPE LIMITATION:** limited validation only, not full independent national validation. ONS-SIGA has 0/349 literal exact matches; 317/349 suffix-normalized candidates are diagnostic only. Supplementary data are uneven and partly non-comparable.
- **G27 ? NEXT, PREPARED BUT NOT DONE.** Do not execute during this closeout.
- **G24-G26:** retain queue order after G27/G28-G30, but restrict remaining work to documenting C15 limitations and aligning manuscript/reviewer claims. Do not claim full external validation.
- **OQ-25 is CLOSED (n=2 accepted for wind grid); OQ-50 is CLOSED with the D-69 author-approved deviation. OQ-07 DOI/version release metadata remains assigned to G37/G38.**

<!-- status-ledger:begin -->
| ID | State | Note |
|---|---|---|
| OQ-03 | CLOSED - D-29 | 60 weighted-Spearman pairs; maximum absolute rho 0.6615; none reaches 0.8. |
| OQ-05 | CLOSED - SUPERSEDED BY D-40 | TOPSIS suitability is distinct from technical potential. |
| OQ-06 | CLOSED - D-10 | Effective wind density is usable-land fraction multiplied by gross resource density. |
| OQ-07a | CLOSED - D-44 | ZAF discount rate: treated as a WACC range; the reading of the sources is D-44 (split from OQ-07, G31, 2026-12-06). |
| OQ-07b | OPEN - G37/G38 | DOI/version inconsistency (20184266 vs 20344634) is decided with the release metadata. |
| OQ-08 | CLOSED WITH SCOPE LIMITATION | C15 is limited validation, not full independent national validation. |
| OQ-18 | CLOSED - SUPERSEDED | Current parameter register has 78 rows; four AUTHOR_ASSUMPTION entries remain explicit limitations. |
| OQ-25 | CLOSED - N=2 ACCEPTED FOR WIND GRID | Owner accepted two eligible full-text studies on 2026-12-01 (D-10/L-19); reopen only if an eligible missing source is supplied. |
| OQ-50 | CLOSED WITH AUTHOR-APPROVED DEVIATION - D-69 | ZAF onshore wind at capture 0.70 in G32-S4 only: 2.725793627% against unchanged 2% tolerance; not a PASS. The near-threshold median capacity makes an approximately 2.2 GW absolute method difference relatively large, although only about 0.15% of 1,464.3 GW technical capacity. |
| A8 | CLOSED | OQ-03 and OQ-25 are closed with recorded owner decisions. |
| R4.5 | ADDRESSED WITH SCOPE LIMITATION | C15 is limited validation; no full independent national validation is claimed. |
| G27 | DONE (2026-12-06) | Read-only editorial audit of F2/F3/F4/F5/F8 and T1/T2/S1-S4 on the promoted artifacts (176/176 SHA-256 verified); T1/T2 roles stay as in D-70; adjustments listed for G28 (figures) and G29 (tables). Nothing regenerated. |
| G28 | DONE (2026-12-06) | F2/F3/F4/F5/F8 refined in `src/gfb/figures/make.py` (figure code only; F1, F7, `_groups()` and every model value untouched) and regenerated in the G32 data root; the data CSVs are byte-identical to the backed-up ones except the F8 CSV, which only gained the BRICS-5 summary rows. F4 common scale 20-120 USD/MWh ([METHODOLOGY.md](METHODOLOGY.md) D-73). F3 lower-row y-axes stay independent, each panel labelled, because a shared axis leaves BRA, ZAF and RUS bars under 7% of the panel (D-74). F2 has no aggregate panel and its unavailable class is `Inside country — unavailable/NoData (reason unresolved)` (D-74); the three obsolete aggregate files (`fig2_available_ptop25.png/.pdf`, `fig2_data.csv`) were removed after their backup hashes were verified. The external queue pointer now follows this ledger (`scripts/maintenance/status_sync.py`, no fixed task). Backups, regeneration manifest and removal log are outside the repository (`figures/G28_PREGEN_BACKUP_20261206`, `G28_F3_AXIS_BACKUP_20261206`, `G28_F2_LEGEND_BACKUP_20261206`, `G28_REGEN_MANIFEST_20261206.csv`, `G28_REMOVAL_LOG_20261206.csv` of the GFB data root). |
| G29 | DONE (2026-12-06) | Table generator `src/gfb/figures/tables.py` (table code and notes only; no model value changed): the technical-potential table is now `table_2_technical_potential` with the P5/P50/P95 at the exact thresholds of `manuscript_numbers.json` (D-70; theta 0 and 0.1115 solar, 0.162 and 0.301 wind) and fails on a missing key or a threshold more than 0.005 from the curve CSV; the D-55 table is `table_3_d55_allocation_thermal_displacement`; `table_1` (assumptions) is reserved and not generated (rows go to G30/G35). Notes now state the BRICS-5 weighting, NA is not zero, the S1 versus Table 3 estimators, the S2 sample, the S3 unit records and the Regional scope ([METHODOLOGY.md](METHODOLOGY.md) D-75). New package in a new `run_20261206_173135_296959` of `figures/manuscript/tables`; earlier packages kept. **CORRECTION (G29CHK, 2026-12-06): that package is in the parent data root, not in the G32 root, and was built from pre-G32 inputs** (`manuscript_numbers.json` SHA-256 prefix `96d1077b` instead of `1b5ca2f6`, plus the six consolidated figure CSVs); it must not feed the manuscript. Against G32 inputs 60 of 80 Table 2 cells and 39 of 48 Table 3 cells differ, almost all for Brazil (Table 2 solar P50 -11.7%, Table 3 solar allocation +38.9%). The generator also rejected the G32 `fig8_d55_data.csv` (the G28 `BRICS-5` rows broke its five-country coverage check). **Resolved the same day (owner-approved):** the coverage check now ignores `BRICS-5` for the D-55 CSV only (two new tests, suite 752 passed, 66 deselected), and the official package is `run_20261206_210039_507267` in `figures/manuscript/tables` of the G32 data root (its 16 table and data files are byte-identical to the read-only diagnostic on G32 inputs; only README timestamp and `manifest.json` differ). The pre-G32 package was moved, not deleted, to `evidence/g29_pre_g32_tables_20261206/` of the parent data root (18 files, SHA-256 verified before and after). Tests in `tests/test_tables_exact_theta.py`. No pipeline run, C14 untouched. |
| G30 | DONE WITH SCOPE LIMITATION (2026-12-06) | Read-only methods traceability: 22 anchors of plan 5.5 and 17 economics, retirement, investment, WDPA, resampling and potential items checked against code and config, all consistent; ten documentation discrepancies recorded (plan 5.5 protected-area bullet, D-04, D-08, D-10, D-20, D-37 and comments), none edited. `economics.yaml` was traced by structure, units and use, not value by value against each source (OQ-18, G22). D-56 errata drafted and Q12 titles checked; applying them is G31. No code, config, data or pipeline change. |
| G24 | DONE (2026-12-06) | Documentation only ([METHODOLOGY.md](METHODOLOGY.md) D-76): the three unsourced Command 15 thresholds (AUC 0.7, CF bias 15%, LCOE 20%) are withdrawn; C15 uses gates G0-G5 and descriptive metrics with intervals, no pass/fail. V1 `CONTEXT-ONLY` (current SIGA snapshot does not show the 2023 fleet), V2 BRA/ONS 2023 to run in G25 as `VALIDATION-LIMITED` with `PARTIAL_OVERLAP` (shared ONS file with D-62), V3 not run (no source with a compatible cost boundary), V4 `CONTEXT-ONLY` reusing G23. OQ-08 unchanged (closed with scope limitation). No calculation, code, config or data. |
| G25 | DONE WITH SCOPE LIMITATION (2026-12-06) | C15 V2 for Brazil only ([METHODOLOGY.md](METHODOLOGY.md) D-77, [LIMITATIONS.md](LIMITATIONS.md) L-65): ONS 2023 plant capacity factor against the modelled pixel factor, `VALIDATION-LIMITED` with `PARTIAL_OVERLAP`, no threshold, no pass/fail, no parameter adjusted. Only 12 wind plants (734 MW, 3.0% of the SIGA operating fleet) and 2 solar plants (36 MW) qualify; the model was above the observed factor in all 12 wind plants (mean +0.166, P5-P95 of the mean 0.13 to 0.20); solar has no interval. Boundary not equivalent (net 2023 versus long-term gross). New run directory under `outputs/validation/C15/V2/BRA/` of the G32 data root; no pipeline run, no model code or config change. V1, V3 and V4 were not run. |
| G26 | DONE WITH SCOPE LIMITATION (2026-12-06) | C15 closed as limited validation, accepted by the author: [RESULTS_C15.md](RESULTS_C15.md) holds the V1-V4 classification, the V2 BRA numbers (wind n = 12, solar n = 2), the crosswalk evidence and the list of claims to soften or remove (commit 1adde9f). No full independent national validation is claimed. Documentation only, apart from the explicit `manual_override` for this one hand-written file in `doc_sync` (`docs/RESULTS_C*.md` stay generated). |
| G31 | DONE (2026-12-06) | Pre-freeze, documentation only (no code, config, pipeline or data change; G32 and G33 untouched): D-56 errata, Q12 labels, L-66, OQ-07 split (OQ-07a closed, OQ-07b open for G37/G38), C7, C8b, C8c, C13b and C13c closures with evidence (rows above), D-29 text checked and already current, Sobol provenance recorded in [METHODOLOGY.md](METHODOLOGY.md) G31 note 11 (run `G32S4_FIVE_20261203`; the 3,250 entries are not rewritten), [CLAIM_NUMBER_TABLE.md](CLAIM_NUMBER_TABLE.md) kept as a draft (frozen only at G33), `docs/` paths unchanged by owner decision. Evidence: commit `b2e59ac` (intermediate part) and the uncommitted diff of this session. |
| G33 | NEXT_NOT_STARTED | Próxima tarefa da fila vigente; ainda não executada. |
| C13c | DONE WITH SCOPE LIMITATION | Owner decision Q6 and G14 evidence verify P(top 25%) rasters for BRA/ZAF; L-39 closed after verification. |
| C15 | CLOSED WITH SCOPE LIMITATION | 0/349 literal ONS-SIGA exact matches; 317/349 normalized candidates are diagnostic only. |
<!-- status-ledger:end -->
