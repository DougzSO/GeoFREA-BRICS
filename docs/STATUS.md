# GFB Operational Status

Single manual source of the **current operational state**. It does not replace the master plan, the
external queue or the scientific sources; it points to them. Update it only when the operational
state really changes (see [DOC_SYNC_POLICY.md](DOC_SYNC_POLICY.md)). Do not refresh dates or the HEAD
mechanically.

Last checked: 2026-12-03 against Git `a5470dd` on `main` (six local commits ahead of `origin/main`
before the pre-S5 push; the push is recorded in the external queue).

<!-- session-start:begin -->
- Phase: G32 full run (code frozen since the modernizations; D-67 and D-68). Next task: **G32-S5** (not started).
- G32-S0, S1 and S2 done; S3 recorded done in the external queue (see note below); S4 done with one methodological caveat (D-69: D-49 validation of ZAF wind at capture 0.70 accepted by exception, not a pass); S5 pending.
- C13c partial; C15 partial; C16 and C17 pending. G17-G21 are post-release backlog, off the critical path.
- Open owner items: D-56 (PROPOSED), OQ-03, OQ-05, OQ-06, OQ-07, OQ-08, OQ-18, OQ-50 (OQ-48 resolved 2026-12-03).
- doc_sync: implemented; hooks installed locally; SessionStart and Stop proven by real events (including a Stop `block`).
<!-- session-start:end -->

## Execution state

| Item | State | Source |
|---|---|---|
| G32-S0 (preflight, pilot) | Done 2026-12-03 (closure audit): suite, Ruff, clean checkout and manifest, ten C14 hashes and 38 inputs recorded, `by_country` of the memory gate committed (`da547b0`, `2225ee3`; later capped by D-68). The RUS pilot was cancelled by the owner (2026-12-01) and replaced by the S1 to S3 measurements. | External queue; D-67, D-68 |
| G32-S1 (RUS, ZAF, CHN) | Done 2026-12-02 | External queue; [METHODOLOGY.md](METHODOLOGY.md) D-67 |
| G32-S2 (BRA, IND) | Done 2026-12-02 | External queue; D-67 |
| G32-S3 (next stages, five countries) | Recorded **done** 2026-12-02 in the external queue (code `79b8d32`, memory gate D-68). The run report lives in a protected run directory that this task did not open, so the numbers are not re-verified here. | External queue; D-68 |
| G32-S4 (C14/Sobol, level (a) competitiveness) | **`COMPLETED_WITH_AUTHOR_APPROVED_DEVIATION` (2026-12-03); not all gates passed.** The D-49 validation of **ZAF onshore wind at capture rate 0.70 exceeded the 2% tolerance (2.73%, +0.73 percentage points)**; the author accepted that single case for this run as `ACCEPTED_WITH_AUTHOR_APPROVED_DEVIATION` ([METHODOLOGY.md](METHODOLOGY.md) D-69, [LIMITATIONS.md](LIMITATIONS.md) L-59); the rule and tolerance are unchanged, the original validation stays `passed: false`, the exception is not general (OQ-50 stays OPEN). ZAF solar (three capture rates) and ZAF wind at capture rates 1.00 and 0.85 pass. Done: Sobol of the five countries (run `G32S4_FIVE_20261203`, ten protected C14 hashes equal to the ten of the run); `competitiveness --level a` for the five countries in `outputs/qc/competitiveness_level_a/` (exit 0, own RNG manifest with section `d49_validation`; the unvalidated first attempt is archived as `competitiveness_level_a_unvalidated_20261203`); `draft_closure` (`economics_closure.json` and preview, `--apply-doc` not used, docs unchanged). The five level (b) files were not touched. The rebuilt Russian results are recorded in `rus_rebuild_provenance_20261203.json` (promoted 2026-12-03 on owner approval); OQ-49 is RESOLVED (2026-12-03). | External queue; D-69 |
| G32-S5 (numbers, reports, comparison) | Pending | External queue |
| C13c | Partial (anchors OQ-36 to OQ-40) | [archived progress](archive/PROGRESS_C1-C17_LEGACY.json) and queue |
| C15 | Partial | Same |
| C16, C17 | Pending | Same |
| G17-G21 | Post-release backlog; not done, not blocking G32 | External queue |

Queue order in force (owner decision, 2026-12-01): G32-S0..S5, G32b, G22, G23, G27, G28, G29, G30,
G24-G26 (C15), G31, G33 to G38. Between G32 and G33 only docs, figures and extractions from the
outputs; a pipeline code change forces a repeat of G32.

## Blocks and owner decisions

- D-56 (Sobol design) is `PROPOSED`; open questions are listed in [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md).
- WDPA: BRA and IND are `NOT PASSED` but owner-accepted; derived rasters are rebuilt in the G32 run
  ([DATA_MANIFEST.md](DATA_MANIFEST.md), [LIMITATIONS.md](LIMITATIONS.md)).
- Re-submission depends on the editor-in-chief items; the owner's authorization is a declaration
  recorded in the queue, not a document checked here.

- D-69 (2026-12-03): author-approved exception to D-49 for ZAF wind at capture 0.70 in G32-S4 only; the broader
  question of the stability of the D-49 criterion is OQ-50 (OPEN). Never describe the D-49 validation as fully met.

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
