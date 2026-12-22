# Stop counting purged memories as pending candidates

Spec ID: `26oi7-bug purged-memories-counted-as-pending-candidates`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-21
Wave: 26p38 accurate-memory-review-reporting

## Rationale

Purging a memory that was drafted from wave evidence leaves its row in `memory_backfill_sources`. The purge also saves a hash of the source event in `.wavefoundry/memory-purge-dispositions.json`, so the same memory is not drafted again. `memory_propose` reads that file. The two backfill readers, `_memory_outcomes` and `_validation_worklist` in `memory_backfill.py`, do not. They find no record file and report the source as pending.

On 2026-12-21, `wf setup` in this repository reported 73 candidates awaiting validation. Of the newest rows for each source event, 73 had no record file, and all 73 had a purge marker. No candidate was waiting for review.

A temporary repository run through the real handlers showed three effects after one candidate was rejected with `memory_validate` and purged:

- `candidates_pending` and the setup report each stayed at 1.
- `validation_worklist` returned the purged memory ID with state `missing`, so the tool asked the caller to validate a record that no longer exists.
- When nothing read the run summary between rejection and purge, the manual run stayed at `awaiting_validation`. A later wave that was drafted and promoted did not release it. If the summary was read first, the run had already reached `indexed` and stayed there, but the count and worklist were still wrong.

## Product Intent

People who run setup, upgrade or **Review memories** see only work they can act on. Before this change, each purged backfill memory adds a permanent false item to the count and worklist. Afterward, a purged memory is finished work, and a record that disappeared without a purge is still reported. The change does not alter which memories are drafted, kept or purged. AC-1, AC-2 and AC-3 together test this outcome.

## Requirements

1. A source event counts as purged for backfill reporting when its digest is in the purge authority and no loaded record matches the row's memory ID and source event. Where a legacy record has no source event, keep its ID match. Loaded records include archived ones.
2. `_memory_outcomes` and `_validation_worklist` both leave purged source events out, using one shared check. Neither the pending count nor any verdict count includes them.
3. A source whose record is missing and has no purge marker stays pending, with worklist state `missing`.
4. A source whose matching record is present is classified from that record, even when a purge marker exists for the source event.
5. With no other pending work or failures, a manual run whose remaining sources are all purged or validated reports `indexed`.
6. An absent authority means no markers. An unreadable, non-regular or malformed purge authority is never treated as empty. Manual backfill returns its existing `memory_backfill_state_unavailable` error. Setup and upgrade report the historical memory summary as unavailable and continue.
7. The purge authority is read once per summary or worklist call, not once per row.
8. The fix takes effect on existing projects without a migration. Reporting leaves draft history and markers intact. Existing inventory repair still applies.
9. Repeat genuine reminders as often as needed. Explain what remains from current counts. Distinguish possible backfill, present candidates, unexplained loss, completion and unavailable state. Never direct validation of a missing record. Keep unrelated curation guidance independent.

## Scope

**Problem statement:** Backfill reporting treats a deliberately purged memory as a candidate that still needs validation.

**In scope:**

- The two readers and their shared check in `.wavefoundry/framework/scripts/memory_backfill.py`.
- Authority reads, manual guidance, setup and upgrade projections, including retained reports.
- Regression tests in `.wavefoundry/framework/scripts/tests/test_memory_backfill.py`.
- The worklist description in the MCP tool surface contract, the historical backfill section of the memory README, and a changelog entry.

**Out of scope:**

- `candidates_drafted`, which counts sources drafted, including those later purged.
- Deleting or rewriting backfill rows during purge.
- Candidates rejected with `memory_reconcile` instead of `memory_validate`. The reproduction showed that this route leaves `validation` at `pending`, so the source stays in the count while the record exists. It is a separate behavior and needs its own decision.
- Drafting memories for the closed waves that have none.

## Acceptance Criteria

- [x] AC-1: After a drafted candidate is rejected through `memory_validate` and purged through `memory_purge`, `candidates_pending` is 0, the validation worklist is empty, and a new setup inventory reports 0 candidates awaiting validation. The test fails on the code before this change, which reports 1 in each place.
- [x] AC-2: A source with no record and no purge marker still counts as pending and appears in the worklist as `missing`, in the same run as a purged source that does not.
- [x] AC-3: When the purge happens before any run summary is read, the next manual backfill call reports `indexed`. A later wave's candidate returns the run to `awaiting_validation`, and promoting it returns the run to `indexed`.
- [x] AC-4: A live record that is pending validation stays in the count and worklist when its source event also has a purge marker.
- [x] AC-5: With a malformed purge authority, manual backfill returns `memory_backfill_state_unavailable` and the setup report is `unavailable` with a reason that contains no path. Neither reports a count.
- [x] AC-6: One summary call and one worklist call each load the purge authority once when several sources are missing.
- [x] AC-7: The tool surface contract and the memory README state that purged sources are excluded and that records missing without a marker stay listed. Both documents pass docs validation.
- [x] AC-8: A new source reusing a purged ID contributes once when pending and once after promotion. Preserve matching archived records and legacy IDs. A mismatched event without a marker stays missing.
- [x] AC-9: Setup and retained upgrade summaries distinguish positive counts, both zero and unavailable state. Valid reminders can repeat. Manual guidance distinguishes missing and present records, gives no validation action for missing-only results and avoids a false review request on completion.
- [x] AC-10: Filtering happens before pagination. Draft totals include purged events and repeat reads leave source rows and markers intact.

## Tasks

- [x] Add the regression tests for AC-1 through AC-6 and AC-8 through AC-10 and record which fail before the fix.
- [x] Add the shared purged-source check and use it in `_memory_outcomes` and `_validation_worklist`.
- [x] Distinguish unreadable authority from absence and correct the manual and advisory guidance.
- [x] Run `test_memory_backfill.py` and `test_memory_records.py`, then the setup, upgrade and server tool tests that read the report.
- [x] Update the tool surface contract, the memory README and the changelog.
- [x] Read this repository's setup report after the fix and record the count. At planning time the expected value is 0.

## Agent Execution Graph

The work is sequential: tests, fix, documentation, then the check on this repository.

| Workstream | Owner | Depends On | Notes |
| --- | --- | --- | --- |
| tests-and-fix | implementer | none | Historical memory readers and report consumers |
| docs | implementer | tests-and-fix | Contract, README, changelog |
| verification | qa-reviewer | docs | Rerun the known-bad case against the previous code |

## Serialization Points

- `.wavefoundry/framework/scripts/memory_backfill.py`
- `.wavefoundry/framework/scripts/tests/test_memory_backfill.py`
- `docs/architecture/contracts/mcp-tool-surface.md`
- `docs/agents/memory/README.md`

- `.wavefoundry/framework/scripts/memory_records.py`
- `.wavefoundry/framework/scripts/wf_server/memory_handlers.py`
- `.wavefoundry/framework/scripts/upgrade_wavefoundry.py`
- `.wavefoundry/framework/scripts/tests/test_memory_records.py`
- `.wavefoundry/framework/scripts/tests/test_server_tools.py`
- `.wavefoundry/framework/scripts/tests/test_upgrade_wavefoundry.py`
- `CHANGELOG.md`

## Affected Architecture Docs

`docs/architecture/contracts/mcp-tool-surface.md` needs one clarification to the `validation_worklist` description. Other architecture documents are N/A: the change adds no store or data flow, and reads an authority that `docs/architecture/data-and-control-flow.md` already describes.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | The reported defect |
| AC-2 | required | Prevents the fix from hiding lost records |
| AC-3 | required | The run must be able to finish |
| AC-4 | required | Prevents the fix from hiding a live candidate |
| AC-5 | required | A corrupt authority must not produce a false zero |
| AC-6 | required | Avoids repeated file reads on large histories |
| AC-7 | important | Callers rely on the documented worklist contract |
| AC-8 | required | One verdict per event |
| AC-9 | required | Keep reminders factual |
| AC-10 | required | Preserve history and paging |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-21 | Matched the reported count to purge markers | Read-only query of this repository's memory state: 73 newest source rows without a record file, 73 with a purge marker |
| 2026-12-21 | Reproduced the defect and tried the selected fix in a scratch copy | Before: count, worklist and setup report stayed at 1 after purge and the run stayed at `awaiting_validation`. With the prototype: 0, empty, 0 and `indexed`. A missing source without a marker stayed listed. A malformed authority gave the manual error and the unavailable setup report |
| 2026-12-21 | Ran existing tests on unmodified and prototype copies | `test_memory_backfill` 52 passed and `test_memory_records` 336 passed on both copies. AC-4 and AC-6 were not executed. The prototype did not meet AC-6 because it read the authority once per row in the worklist |
| 2026-12-21 | Readback: AC-1 through AC-10 cover a purged draft going from one false pending item to zero, with loss and interrupted purges still visible. Match source and ID in memory_backfill, guard authority reads in memory_records, correct manual and upgrade guidance, test and document. Preserve drafting and stored history. | 26oi7 |
| 2026-12-21 | Before the fix, test_review_reporting ran seven methods. Live, archive and legacy precedence passed. The other six failed with seven assertion failures including malformed and directory subcases. Reused ID reported two pending and the purged-only case reported one. | 26oi7 |
| 2026-12-21 | Read-only repository check against existing SQLite inventory before and after: 206 newest sources, 73 marked losses, zero event mismatches. Historical report and worklist both fell from 73 to 0 pending. The 263 closed waves are a separate inventory for possible backfill. No setup or purge was run against the project. The initial broader run exposed a migration fixture linking different events. Test the matched case and keep the original mismatched case as a separate loss regression. | 26oi7 |
| 2026-12-21 | AC-1 through AC-10 verified by test_review_reporting_* and supporting tests. Combined process had child import, lock replay and incomplete mocked summary failures. Corrected the setup fixture to supply genuine counts in test_setup_wavefoundry.py. With scripts on PYTHONPATH in separate processes, 60 backfill, 337 records, 62 setup, 2 delegated upgrade and 71 upgrade tool tests passed. Full docs lint passed. Retained reports preserve known missing_records and advise inspection when old counts lack the breakdown. | 26oi7 |
| 2026-12-21 | Focused mutations after the pre-fix checks: removing marker filtering failed purge_completes_before_any_intervening_summary. Dropping legacy fallback failed marker_never_hides_matching_body. ID-only matching failed reused_id_contributes_one_verdict. Ignoring invalid subtotals or unavailable status broke reminders_follow_inventory_and_can_repeat. Accepting a directory as absent failed unavailable_is_never_empty. Tests share the test_review_reporting_ prefix. Corrected the ID mock to patch the server-loaded module and assert one call after a dual-module probe found the original unused. All eight focused tests passed after repair. | 26oi7 |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-21 | Check the purge authority when reading backfill sources | Planner default. The scratch replay cleared the false item, and projects with existing false counts are corrected without a migration. The check controls the count directly. Success after release is a setup count that matches the candidates on disk | A: delete the source row during purge. It leaves existing false counts in place and adds a second store write to an irreversible operation. B: treat every missing record as finished. It hides lost records and contradicts `test_sync_inventory_leaves_unresolved_legacy_memory_id_actionable` |
| 2026-12-21 | Apply the check in the two readers, not in `_source_rows` | Planner default. `_source_rows` also supplies `candidates_drafted`, which should keep counting purged drafts | Filter in `_source_rows`. It would change the drafted total |
| 2026-12-21 | A present record takes precedence over a purge marker | Planner default. Purge writes the marker before it deletes the body, so an interrupted purge can leave both | Let the marker win. It could hide a live candidate |
| 2026-12-21 | Fail visibly on a malformed purge authority | Planner default. This matches `memory_propose`, which refuses to continue, and the contract that corrupt manual state is never an empty result | Ignore the file. It would bring the false count back without explanation |
| 2026-12-21 | Keep genuine reminders repeatable | Operator wants each request grounded in current evidence | Suppression would hide outstanding work |

## Risks

| Risk | Mitigation |
| --- | --- |
| Manual backfill now fails when the purge authority is malformed. Before, a call with nothing left to draft succeeded | The failure is intended and tested in AC-5. Setup and upgrade continue with an unavailable report |
| A new memory can reuse a purged memory's ID. In one scratch run, two sources with the same decision text drafted in the same ID period resolved to one record, so the purged source appeared pending until that record was validated | Promotion also contributed two verdicts in a scratch replay. Match on source event where recorded and leave allocation unchanged |

## Session Handoff

See `docs/agents/session-handoff.md` for current session state.
