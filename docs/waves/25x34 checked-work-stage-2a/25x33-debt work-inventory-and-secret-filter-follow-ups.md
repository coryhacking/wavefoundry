# Work inventory and secret filter follow-ups

Spec ID: `25x33-debt work-inventory-and-secret-filter-follow-ups`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-13
Wave: `25x34 checked-work-stage-2a`

## Rationale

The arc record [25lyh](../../arcs/25lyh%20checked-agent-work/arc.md) carries obligations from the wave 25h7s delivery review (round 3 and its focused recheck). Wave 25vw4 discharged the ones about the retired reviewer modules. Of the rest, those that still apply are listed below. The operator chose on 2026-12-13 to plan them as a separate spec in this wave.

- **The close dry-run warning can hide top-level entries.** `wave_work.work_folder_contents` shares one entry budget between the top-level listing and each directory's walk, in listing order, so a large early directory uses the budget before later top-level entries are listed. Executed 2026-12-13 on macOS: a folder with one 60-file directory and three files, with an entry limit of 50, reported `count` 3 and omitted one file. The warning exists so the operator can copy what matters before close removes the folder; an omitted entry can be lost. No test fails when the top-level budget check is removed (25h7s QA finding, executed then).
- **Inventory guards with no failing test** (25h7s round 3 and recheck, executed then): either half of the `not_a_directory` condition in `wave_work._inventory` can be removed with the tests green; the whole-inventory roll-up for such a folder is not asserted; the test's fake `os.lstat` applies only when the caller's function is named `_inventory`; and `_measure` following a nested link is not caught.
- **The record's secret filter misses two token forms.** `action_record._SECRET` keeps secret-like paths, operands and sample sentences out of the record. Executed 2026-12-13: it does not match a token prefix after a percent-encoded byte (`key%3Dsk-…`) or after a terminal colour sequence (`ESC[0msk-…`).

## Product Intent

An operator running the close dry run sees every top-level entry of the work folder before close removes it, even when one directory is large, and the record's privacy filter keeps two more secret-token forms out. Maintainers get tests that fail when the inventory guards regress. Boundaries: no new warning, no change to what close removes, and no change to the filter's over-matching (it errs toward leaving a value out, which costs at most one unbacked claim). AC-1 establishes the intent for the operator; AC-3 for the filter.

## Requirements

1. `work_folder_contents` lists the top-level entries before measuring any directory. Each top-level entry counts against the entry limit; directory walks use what remains. When the limit stops the listing or a walk, the result keeps `complete: false` with reason `entry_limit`, and the sizes stay lower bounds.
2. Tests pin the inventory guards: each half of the `not_a_directory` condition (a regular file, and a directory whose metadata carries a name-surrogate reparse tag), the roll-up through `inventory_work_root` for such a folder, a nested link that `_measure` never follows, and the top-level budget check. The faked metadata no longer depends on the calling function's name.
3. `_SECRET` matches a token prefix (`sk-`, `github_pat_`, `gh[pousr]_`, `AKIA`) after a percent-encoded byte (`%` and two hex digits) and after a terminal escape sequence, in addition to the forms it matches today. Every text the existing tests accept or refuse keeps its result.

## Scope

**Problem statement:** one close-warning defect and two filter misses found in review, and inventory guards that no test protects.

**In scope:**

- `wave_work.py` (`work_folder_contents`) and its tests in `test_wave_work_lifecycle.py`.
- `action_record._SECRET` and its tests in `test_action_record.py`.

**Out of scope:**

- The filter's over-matching (`sk-learn-…`, lowercase `akia…`, "the bearer of news"): a false match only leaves a value out of the record.
- 25h7s items about the deleted reviewer modules (request cap order, overlap scan, repeated call ids): removed with those modules in wave 25vw4.
- The trigger itself: spec 25x32-enh checked-work-stage-2a-refusals-and-stop-cost.

## Acceptance Criteria

- [x] AC-1: With an entry limit smaller than the first directory's contents, `work_folder_contents` lists every top-level entry and reports `complete: false` with reason `entry_limit`; the test fails on the current code, which omits later entries.
- [x] AC-2: Removing either half of the `not_a_directory` condition, the roll-up's handling of it, the nested-link skip in `_measure`, or the top-level budget check makes a test fail; renaming `_inventory` alone does not.
- [x] AC-3: `_SECRET` matches `key%3Dsk-abcdefgh12345` and a token after `ESC[0m`; the texts the existing secret tests use keep their results.
- [x] AC-4: The change's own suites and every test it adds pass; the documents this change authors or edits validate; and no failure elsewhere is attributable to this change.

## Tasks

- [x] List top-level entries first in `work_folder_contents`, then measure directories with the remaining budget.
- [x] Add the inventory guard tests and replace the caller-name fake.
- [x] Extend `_SECRET` and add the two positive cases.
- [x] Update the CHANGELOG entry for the close warning if its wording changes.

## Agent Execution Graph

The two code areas are independent and can run in parallel; both finish before the wave's tests run.

| Workstream | Owner | Depends On | Notes |
| --- | --- | --- | --- |
| inventory | implementer | none | Requirements 1 and 2 |
| filter | implementer | none | Requirement 3 |

## Serialization Points

- `.wavefoundry/framework/scripts/wave_work.py`, `.wavefoundry/framework/scripts/tests/test_wave_work_lifecycle.py`
- `.wavefoundry/framework/scripts/action_record.py`, `.wavefoundry/framework/scripts/tests/test_action_record.py`

## Affected Architecture Docs

N/A: both fixes are internal to one function or one pattern, with no boundary or flow change.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | The operator-facing defect. |
| AC-2 | important | Guards existing behavior. |
| AC-3 | important | Narrows a privacy gap. |
| AC-4 | required | Close gate. |

## Platform Behavior

Listing order differs by file system, so the omitted entry in the probe depends on order; the fix removes the dependence. The reparse-tag test fakes Windows metadata on any platform. Executed on macOS only; Windows, Linux and WSL2 are unverified.

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-13 | Readiness recheck (fresh QA and chair, as in spec 25x32): both approve, no blocking finding. Reading added: (7) QA-R3/CH-R3: the ordering rule of reading 3 is kept and pinned: one test with a cap smaller than the top-level count (cap 1) asserts that a stopped directory is shown, and the `work_folder_contents` docstring states the order. | [QA and council readiness approvals](events.jsonl) |
| 2026-12-13 | Readiness round 1 (same seats as spec 25x32): all approve, no blocking finding, chair intent fit `establishes`. Corrections and readings (planner defaults, no change of scope or acceptance): (1) CR-R4/QA-4 refute the Rationale's claim about the top-level budget check: `test_the_entry_budget_stops_a_flat_listing` already fails when it is removed, so that clause of requirement 2 and AC-2 is met by keeping this test valid under list-first. (2) CR-R3/QA-3/CC-4: a real nested link cannot make a test fail when the first skip in `_measure` is removed (a second guard catches it), so the AC-2 test fakes link metadata on a nested regular file and asserts its bytes are not counted. (3) CR-R5/QA-5/RT-5/CC-3: the current code omits entries only when the large directory lists first, so the AC-1 fixture is order-independent (a patched listing order, or two directories each larger than the limit); in the shown list, a directory whose walk was skipped or stopped is placed ahead of measured entries, so the cap of 20 never hides it behind small files. (4) CR-R5: `test_sqlite_storage_migration.py` holds a source census entry for the device comparison in `work_folder_contents`; keep that expression and its names, or update the entry and add the file to the touched set. (5) CR-R6: Python refuses a variable-width look-behind, so the two forms are consuming alternatives before the prefix; the written-out spellings `\x1b[` and `\u001b[` are in scope, as the written-out `\n`, `\r` and `\t` already are, and the tests add a case with parameters (`ESC[1;31m`). (6) F3: `action_record.py` is shared with spec 25x32, so one implementer sequences those edits; the `wave_work.py` work may run beside them. | Readings recorded in this row. See [review checkpoints](wave.md#review-checkpoints) for the recheck. |
| 2026-12-13 | Planned. Operator: the 25h7s items go in a separate spec in the same wave. | none |
| 2026-12-13 | Readback: AC-1–4. Count top-level entries within budget before descent, preserving the 20-name display cap. Pin inventory guards and extend the secret filter. Only wave_work, action_record, their tests and changelog. | Readiness readings above govern the implementation. |
| 2026-12-13 | AC-1. List before measuring, within the entry budget. The preview retains the 20-name cap with overflow count. | Original code reported one of three entries. test_top_level_listing_precedes_any_walk and test_stopped_directory_precedes_larger_file_under_cap failed before the fix. |
| 2026-12-13 | AC-2. Ten targeted mutations failed in WorkFolderInventoryGuardTests. | test_replaced_folder_is_not_measured_and_marks_inventory_incomplete caught both guard halves in both functions and roll-up. Nested metadata, flat listing, display priority, other-device and shared budget tests caught the rest. Renaming _inventory passed all ten guard tests. |
| 2026-12-13 | AC-3. test_secret_prefix_after_encoded_bytes_and_terminal_controls failed on the previous filter and passed after the change. | Tested all four prefix families across two percent encodings and four literal or written-out terminal sequences. |
| 2026-12-13 | The close diagnostic with a 50-entry budget counted 23 top-level entries, showed 20 names with both stopped directories first, reported three more and marked bytes as a lower bound. | Full framework suite passed on macOS with 14,129 tests across 270 files, 17 skipped. Full docs validation passed. Native Windows, Linux and WSL2 unverified. |
| 2026-12-13 | 25x34-preview-order. The close preview prioritized stopped directories as planned, but the MCP contract still promised global size order. | Corrected docs/architecture/contracts/mcp-tool-surface.md to describe both groups, ordering, cap and lower bounds. No runtime change. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-13 | Separate spec in the stage 2a wave | Operator: "Separate spec, same wave" | Separate later wave; fold into stage 2a |
| 2026-12-13 | List first, then measure | The warning's purpose is to show what close removes; sizes are secondary and already lower bounds | A separate budget for the top level (two limits to reason about) |
| 2026-12-13 | Fix the filter's misses, not its over-matching | A miss can keep a secret-like value in the record; an over-match only drops a value, and only one tracked path here matches (executed census of `git ls-files`) | Make token prefixes case-sensitive (changes accepted results for no measured gain) |

## Risks

| Risk | Mitigation |
| --- | --- |
| Listing first changes which sizes are known under a small limit | Sizes are documented as lower bounds; AC-1 asserts the flag |

## Session Handoff

See `docs/agents/session-handoff.md` for current session state.
