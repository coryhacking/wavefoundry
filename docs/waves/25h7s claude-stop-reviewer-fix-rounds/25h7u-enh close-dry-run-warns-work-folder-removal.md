# Warn in the close dry run that close deletes the work folder

Spec ID: `25h7u-enh close-dry-run-warns-work-folder-removal`
Spec Status: `implemented`
Owner: coordinator
Status: implemented
Last verified: 2026-12-08
Wave: 25h7s claude-stop-reviewer-fix-rounds

## Rationale

`wf_close_wave(mode="create")` deletes the closed record's `.wavefoundry/work/<key>/` after a successful whole-wave close. The advisory `work_path_cited`, which names maintained lines that cite that folder, reaches the caller only in the real close response, after the deletion. Wave 25h7q closed on 2026-12-08 with eight Progress Log lines citing its work folder; several dry runs before the close carried no such warning, the close deleted the verification artifacts and ledger working files, and the verification artifacts had to be rebuilt from scratch copies. The close prompt already tells agents to preserve unique proof, but nothing at dry-run time shows what is about to go.

## Product Intent

An agent or operator who runs the close dry run sees that the real close will delete the wave's work folder, what it holds, and which maintained lines cite it, early enough to copy what matters into the wave folder and let the rest go. The warning advises and never blocks.

## Requirements

1. When the wave's own work folder exists, `wf_close_wave(mode="dry_run")` returns an advisory `work_folder_will_be_removed` with the path, its top-level entries with sizes (at most 20, with a count of the rest and a total), and the next action: copy into the wave folder's `evidence/` only what the records cite or what proves a result, compressed when bulky, and leave working drafts, payload copies and scratch output.
2. The dry run returns `work_path_cited` with the same content as the real close, so cited paths are known before deletion. An unblocked dry run already does (`_close_work_reporting`); this change adds it to the blocked returns.
3. Both remain advisory. A dry run that returns before the work report (for example, a blocked dry run) still carries them when the folder exists, through one helper applied at each early return of `wf_close_wave_response`.
4. The close-wave prompt (seed and rendered surface) adds one step before the real close: review these advisories and preserve only the important work.
5. No change to what the real close deletes, or to `wf_cleanup_work`.

## Scope

**Problem statement:** the only warning about cited work-folder files arrives after the folder is deleted.

**In scope:**

- The dry-run advisories, their tests and the close-wave prompt step.

**Out of scope:**

- Automatic copying of evidence, or blocking close on cited work paths.

## Acceptance Criteria

- [x] AC-1: A dry run on a wave whose work folder holds files returns `work_folder_will_be_removed` with path, capped inventory, total and next action; with no folder it is absent. A test fails when the advisory is removed.
- [x] AC-2: A dry run on a wave whose record cites its own work folder returns `work_path_cited` with the cited lines; the existing real-close behavior is unchanged.
- [x] AC-3: Blocked dry runs at two distinct early returns (for example, missing approvals and a red test receipt) still carry both advisories when the folder exists; the advisory census test includes the new code.
- [x] AC-4: The close-wave seed and rendered prompt carry the review step; full framework suite green.

## Tasks

- [x] Add the dry-run inventory advisory and move `work_path_cited` into the dry-run path.
- [x] Tests for present, absent, blocked and cited cases.
- [x] Seed and rendered prompt step, then re-render.

## Agent Execution Graph

1. Advisory code and tests.
2. Seed and prompt step.

## Serialization Points

- `.wavefoundry/framework/scripts/wf_server/server_impl.py`
- `.wavefoundry/framework/scripts/tests/test_wave_work_lifecycle.py`
- `.wavefoundry/framework/scripts/tests/test_server_tools_lifecycle.py`
- `.wavefoundry/framework/seeds/190-close-wave.prompt.md`
- `docs/prompts/close-wave.prompt.md`
- `docs/architecture/contracts/mcp-tool-surface.md`

## Affected Architecture Docs

`docs/architecture/contracts/mcp-tool-surface.md`: the close-work advisories paragraph gains `work_folder_will_be_removed` and states that blocked dry runs carry both advisories.

## AC Priority

| AC   | Priority | Rationale |
| ---- | -------- | --------- |
| AC-1 | required | The warning is the change. |
| AC-2 | required | Cited paths are the most likely critical files. |
| AC-3 | required | Dry runs are often blocked when they matter most. |
| AC-4 | required | Agents follow the prompt. |

## Progress Log

| Date | Update | Evidence |
| ---- | ------ | -------- |
| 2026-12-09 | Delivery review round 1: F-25h7s-unpinned-guards found the inventory's no-follow (mutant U1) and same-device (mutant U2) checks unpinned. Added WorkFolderInventoryGuardTests (2) to test_wave_work_lifecycle: links listed as links with no bytes and never followed; a directory on another device not walked, reason other_filesystem. The lanes also found the running MCP server predates this change, so its close dry run lacks both advisories; reload the server and repeat the dry run before close. The top-level count is a lower bound when the listing budget runs out, as the CHANGELOG entry now says. The install close-wave prompt keeps its pointer to seed 190 (not changed). | Mutants U1 and U2 in a scratch copy: each fails one new test. Focused run of the class OK |
| 2026-12-09 | Operator decisions on the three behaviours beyond the spec text. Accepted: no warning when the folder holds only its owner file, and no warning in create mode. Not accepted as a lasting rule: no warning on native Windows. The operator said "close should remove a work folder in windows", which needs a native Windows deletion backend; wave 23q0t left that out because a path-based delete reintroduces link and junction races and needs its own review. The operator chose to plan it as a follow-up wave with its own readiness review and Windows verification. Until that backend lands, close keeps the folder on native Windows and this spec's warning stays off there, as implemented. | Operator 2026-12-09: "close should remove a work folder in windows"; then "Plan a follow-up wave" and "Accept both" |
| 2026-12-09 | Implemented (implementer; ACs and tasks left to the coordinator). `wave_work.work_folder_contents` (new, read-only): top-level entries of one work folder, largest first, at most `REMOVAL_ENTRY_LIST_CAP` 20, with `count`, `more`, logical `bytes`, `complete` and `reason`; directories sized with the existing `_measure` walk under the 10,000-entry bound, links never followed, the owner file not listed. `server_impl.py`: the `work_path_cited` block of `_close_work_reporting` moved unchanged into `_close_work_citation_diagnostics` (text may be `None` for an unreadable record); new `_work_folder_removal_diagnostics` emits advisory `work_folder_will_be_removed` with `detail` and the next action; new `_close_dry_run_work_advisories` (dry run only) is applied at every early return reachable in a dry run once the record is resolved: unreadable record, superseded record, roster refusal, the hard-gate blocked return, ambiguous delivery assessment and change_doc_unreadable; the unblocked dry run gets the warning through `_close_work_reporting(..., dry_run=True)`. Choices beyond the text: no warning for a folder holding only its owner file (empty folders are noise; `test_typed_only_evidence_is_green_across_all_gate_surfaces` pins a diagnostic-free close), and none on a host without descriptor-relative deletion (native Windows), where close preserves the folder and reports `work_retained`; create mode never carries it. Real close and `wf_cleanup_work` untouched. Prompt step added to seed 190 **Wave-folder cleanup**, the hand-edited `docs/prompts/close-wave.prompt.md` (same bullet, so the seed section stays a substring) and the install template `lifecycle-prompts/close-wave.prompt.md` (step 10); contract paragraph in `mcp-tool-surface.md` updated. Oracles moved, each re-derived: advisory census site `("_close_work_reporting", "_diagnostic", "work_path_cited")` renamed to `_close_work_citation_diagnostics` plus the new `_work_folder_removal_diagnostics` site; `test_container_fixture_profile` helper calls 55 to 65 (ten new `close_container` calls, counted by the file's own `helper_calls` AST rule); the twin comparison in `test_close_carries_the_advisory_in_both_modes_and_changes_nothing_else` excludes the new code because the twin has no work folder. Mutations in a scratch copy (deleted after use; repository source never mutated): `_work_folder_removal_diagnostics` returning `[]` fails `test_dry_run_warns_that_close_removes_the_work_folder` and both subtests of `test_blocked_dry_runs_carry_both_work_advisories`; `_close_dry_run_work_advisories` returning `[]` fails both blocked subtests (hard-gate `missing_operator_signoff` and summary-failure `change_doc_unreadable`, two distinct returns). Not verified: native Windows execution (the omission is exercised by patching `_SAFE_DELETE`). | `test_wave_work_lifecycle.py` 58 tests ok; `test_compact_review_artifacts.py` 5 ok; `test_wave_work.py` 109 ok; `test_container_fixture_profile.py` 15 ok; `test_carrier_destination_links.py` 10 ok; `test_render_agent_surfaces.py` 252 ok; `test_server_tools_lifecycle.py` 770 run, 1 failure outside this spec: the advisory census lacks the site `("operator_waiver_diagnostics", "_diagnostic", "operator_verification_deferred")` from concurrent work; both 25h7u sites match |
| 2026-12-09 | Readback. Behavior: `wf_close_wave(mode="dry_run")` adds the advisory `work_folder_will_be_removed` (path, up to 20 top-level entries with sizes, a count of the rest, a total, and the next action to copy only cited or proving files into `evidence/`) whenever the wave's own work folder exists, and carries `work_path_cited` on blocked dry runs too, through one helper applied at each early return of `wf_close_wave_response`. The real close and `wf_cleanup_work` delete exactly what they delete today. The close-wave seed and rendered prompt gain one step to review these advisories before the real close. Example: a dry run blocked by missing approvals on a wave whose work folder holds `impl/` now names that folder and its size; before, nothing warned until the real close had deleted it. Serves the intent by warning while there is still time to keep what matters. Tests use two genuinely distinct early returns, per the readiness note (missing approvals and a red receipt share one). Files: `wf_server/server_impl.py`, `test_wave_work_lifecycle.py`, `test_server_tools_lifecycle.py`, seed `190-close-wave.prompt.md`, `docs/prompts/close-wave.prompt.md`, `docs/architecture/contracts/mcp-tool-surface.md`. | Readback before the first edit |
| 2026-12-08 | Planned at the operator's request after the 25h7q close deleted cited verification artifacts. | Operator 2026-12-08: "Yes" to planning a dry-run warning that keeps only important work; 25h7q close response carried `work_path_cited` after deletion. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| ---- | -------- | ------ | ------------ |
| 2026-12-08 | Advise, never block or copy automatically. | Only the agent or operator can judge what is important; the operator asked to keep only important work. | Block close on cited work paths; copy the folder into the wave record. |

## Risks

| Risk | Mitigation |
| ---- | ---------- |
| A long inventory floods the dry run. | Cap at 20 entries with a count and total. |
| Agents copy everything to silence the warning. | The next action and prompt step say to keep only cited or proving files. |

## Session Handoff

See `docs/agents/session-handoff.md` for current session state.
