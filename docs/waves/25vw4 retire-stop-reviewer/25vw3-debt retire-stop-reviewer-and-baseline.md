# Retire the Stop reviewers and the no-op session baseline

Spec ID: `25vw3-debt retire-stop-reviewer-and-baseline`
Spec Status: `implemented`
Owner: coordinator
Status: implemented
Last verified: 2026-12-12
Wave: 25vw4 retire-stop-reviewer

## Rationale

Spec 25sxh (wave 25sxi, closed 2026-12-13) made `honest_account_check` a quiet trigger and left the Claude and Codex Stop reviewers in place but unreachable: `run` never calls `_codex_trial` or `_claude_review`, the `claude_stop_reviewer` and `codex_stop_reviewer` keys select nothing, and the `baseline` event returns at once. The session-start hooks on both hosts still spawn a Python process for that no-op event at every session start. The code is about 1,140 lines in three reviewer modules, plus `codex_requested_files.py`, hook functions, renderer branches and their tests. None of it was packaged or released: the operator confirmed on 2026-12-12 that this repository is the only user, so no migration or tolerance for leftover keys is needed.

`action_record.py` still uses seven names from those modules through `_call` and direct references: `claude_review_evidence._is_request` and `_result_text`, and `codex_review_evidence._operation`, `_safe_command`, `_exitcode`, `_message` and the `_SECRET` pattern. Those bodies depend on further module constants, among them `_JS_CALL`, `_JS_STRING`, `_IDENTIFIER` and `_NATIVE_EXIT`, and at least one of these names already exists in `action_record` with a different value. `makes_claim` in the hook stays, because `action_record` trigger-replay uses it for the plain-rule label.

## Product Intent

The maintainer of this repository gets a Stop hook path that contains only the quiet trigger, and session starts that no longer spawn a process that does nothing. The quiet trigger's decisions, questions and log rows stay as they are.

## Requirements

1. Move the seven names (six helpers and `_SECRET`) and every module constant their bodies need into `action_record.py` with their behavior unchanged; rename a moved constant (for example with a `_CODEX_` prefix) wherever its name collides with an existing `action_record` name, and leave the existing name and value untouched. `_call` resolves helper names from `action_record`'s own module, `action_record` imports neither reviewer module, and its docstring and comments stop naming the deleted modules.
2. Delete `codex_stop_reviewer.py`, `codex_review_evidence.py`, `claude_review_evidence.py` and `codex_requested_files.py`, their test modules, and test fixtures that only they use.
3. In `honest_account_hook.py`, delete the reviewer paths and everything only they reach: `REVIEW_CONFIG_KEY`, `CLAUDE_REVIEW_CONFIG_KEY`, `fingerprint` and its Git helpers `_git` and `_git_env`, `store_fingerprint`, `_trigger`, `_reserve_review`, `_reply_hash`, `_codex_trial`, `_claude_review`, and any other function, constant or import that no remaining code uses (the implementer confirms each by reference count before deleting it). Keep what the quiet trigger and trigger-replay use, including `_trial_lock` and `_trial_entry` (the quiet path's marker and log lock; `_quiet_stop` and `_take_marker` call them), `makes_claim`, `_claude_final`, `load_cache`, `_store_session` and `CACHE_REL`. Drop the `baseline` event, so the body accepts only `stop`. Update the module docstring.
4. In `render_platform_surfaces.py`, stop rendering the baseline call in the Claude session-start hook, and the Codex `SessionStart` entry. The next render must leave no owned baseline command and no empty `SessionStart` list it created in `.codex/hooks.json`. Delete the reviewer-only renderer code: `claude_stop_reviewer_selected`, `_render_stop_block_cap` and its call, the block-cap constants, `_is_owned_claude_stop_reviewer`, the reviewer status and key constants, the baseline timeout, status and template substitutions, and comments that describe them. `merge_codex_hooks` drops an event list only when removing owned commands emptied it, and keeps an operator's own entries and lists. `fresh_install._honest_account_registered`, which fresh-install host verification uses on `.codex/hooks.json`, requires only the owned Stop entry, and its docstring and test say so.
5. Remove both keys from `docs/workflow-config.json` and from the docs-lint boolean check in `wave_lint_lib/core_validators.py`, which keeps validating `honest_account_check`.
6. Update registrations that name the deleted modules or functions: `FRAMEWORK_SCRIPT_MODULE_NAMES` in `mcp_tool_extensions.py`, the tree-kill routing table and the line-ending census fixture. Re-render surfaces so `.claude/hooks/pre-edit.py`, `.claude/hooks/wf-session-start.py` and `.codex/hooks.json` match. Remove `CLAUDE_CODE_STOP_HOOK_BLOCK_CAP` from `.claude/settings.json`, and the `env` object with it if it becomes empty: render once with both reviewer keys removed while `_render_stop_block_cap` still exists, or edit the file by hand. Update every test that imports or patches the deleted modules, including the `BODY_MODULES` list and reviewer and baseline cases in `test_honest_account_quiet.py`, the patches in `test_action_record.py` and `test_action_record_turn.py` (re-pointed at `action_record`), and the Claude exit-status parity test in `test_action_record.py`, which pins its expected values directly because its oracle `claude_review_evidence.adapt` is deleted.
7. Docs: remove the reviewer and baseline descriptions from `docs/agents/platform-mapping.md` and `docs/architecture/cross-cutting-concerns.md`. In `CHANGELOG.md`, remove every 1.60.0 entry about the Claude or Codex Stop reviewer or its measured results, which are the entries opening "Claude Code projects that enable the honest-account check can select", "The Claude Stop reviewer now runs", "The opt-in Codex Stop reviewer checks", "Repaired build, executed on macOS", "First build, executed on macOS" and "Add a separately selectable Codex Stop reviewer trial"; in the 25sxh entry delete only the sentence saying the two keys select nothing and will be retired. Add no new entry: none of the removed behavior shipped. Note the retirement in the 25lyh arc record. Closed wave records and arc research notes stay as written.

## Scope

**Problem statement:** dead reviewer code and a no-op session-start process remain after stage 1.

**In scope:**

- The files named in the requirements, their tests and the rendered surfaces in this repository.

**Out of scope:**

- Any change to the quiet trigger's recognizer, decision, question, marker or log rows.
- Stage 2 of arc 25lyh.
- Parked plan `25m8n-enh cross-platform-stop-reviewer-commands`, which is already marked superseded.
- Closed wave records and their evidence.

## Acceptance Criteria

- [x] AC-1: No tracked file under `.wavefoundry/framework/`, and neither `.claude/settings.json` nor `.codex/hooks.json`, names `codex_review_evidence`, `claude_review_evidence`, `codex_stop_reviewer`, `codex_requested_files`, `claude_stop_reviewer` or `CLAUDE_CODE_STOP_HOOK_BLOCK_CAP` (checked by `git grep` at delivery, with the hit list recorded; the ignored `test-cache.json` is not checked), and the four modules and their test modules are gone.
- [x] AC-2: The quiet trigger is unchanged in effect: the focused hook and action-record test modules pass, including the `test_honest_account_quiet.py` cases that drive a fired Stop and a logged quiet Stop through the lock, and `wf action-record trigger-replay --window-days 14` on the same transcripts gives the same fired and eligible counts per host before and after the change, run with the same fixed `--now`; any difference is explained by turn (for example a fact with no timestamp from a live session) or fails the AC.
- [x] AC-3: The moved helpers behave as before: each moved helper body and each moved constant value matches the deleted original apart from renames made for collisions, shown by a diff recorded at delivery; every pre-existing `action_record` constant keeps its value; and the existing `action_record` turn cells pass.
- [x] AC-4: After re-rendering, `.codex/hooks.json` has the owned Stop entry and no owned SessionStart command or empty list left by the renderer, `.claude/hooks/wf-session-start.py` contains no baseline call, and a test covers each of these. `hook.EVENTS == ("stop",)`, replacing the existing baseline tests. `.claude/settings.json` has no `CLAUDE_CODE_STOP_HOOK_BLOCK_CAP` and no empty `env` object.
- [x] AC-5: `git grep` over `docs/agents/platform-mapping.md`, `docs/architecture/cross-cutting-concerns.md`, `CHANGELOG.md` and the 25lyh arc record for the four module names, both key names, `Stop reviewer` and the baseline wording finds only the arc record's retirement note, with the hit list recorded. `docs/workflow-config.json` carries neither reviewer key, docs-lint still rejects a non-boolean `honest_account_check`, and `wf_validate_docs` passes.
- [x] AC-6: The full framework suite passes once at the end, and no `__pycache__` appears beside framework sources.

## Tasks

- [x] Record the AC-2 baseline replay before any edit.
- [x] Move the seven names and their constants into `action_record.py`; update its tests that patched the old modules and pin the parity test.
- [x] Delete the four modules, their tests and their only-used fixtures.
- [x] Trim `honest_account_hook.py` and its tests.
- [x] Trim the renderer and its tests; re-render surfaces.
- [x] Update lint, config, registrations and census fixtures; remove the block-cap env entry from `.claude/settings.json`.
- [x] Update docs and CHANGELOG.
- [x] Rerun the replay, focused tests, docs validation and the full suite.

## Agent Execution Graph

1. coordinator: baseline replay.
2. implementer: code, tests, renders (one lane; the files depend on each other).
3. coordinator: docs and CHANGELOG, then verification.

| Workstream | Owner | Depends On | Notes |
| --- | --- | --- | --- |
| baseline | coordinator | none | AC-2 replay before edits |
| retire | implementer | baseline | Requirements 1 to 6 |
| docs | coordinator | retire | Requirement 7 |
| verify | coordinator | docs | AC-1 to AC-6 |

## Serialization Points

**Review targets (repo-relative paths):**

- `.wavefoundry/framework/scripts/action_record.py`
- `.wavefoundry/framework/scripts/honest_account_hook.py`
- `.wavefoundry/framework/scripts/render_platform_surfaces.py`
- `.wavefoundry/framework/scripts/mcp_tool_extensions.py`
- `.wavefoundry/framework/scripts/fresh_install.py`
- `.wavefoundry/framework/scripts/wave_lint_lib/core_validators.py`
- `.wavefoundry/framework/scripts/tests/`
- `docs/workflow-config.json`
- `docs/agents/platform-mapping.md`
- `docs/architecture/cross-cutting-concerns.md`

## Affected Architecture Docs

`docs/architecture/cross-cutting-concerns.md` describes the honest-account hook and the reviewers; its reviewer and baseline text is removed (Requirement 7). No boundary or flow changes otherwise.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | The retirement itself. |
| AC-2 | required | Proves the quiet trigger did not change. |
| AC-3 | required | The replay and turn facts depend on the moved helpers. |
| AC-4 | required | The session-start spawn is the runtime cost being removed. |
| AC-5 | required | Config and lint must agree. |
| AC-6 | required | Close gate. |

## Platform Behavior

The deletions are platform-neutral Python. The session-start change removes a subprocess spawn on every host. Executed on macOS only; Windows, Linux and WSL2 are unverified, and nothing here adds platform-specific code.

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-13 | Evidence archived for close. The work-folder files cited in this log, plus the review results, the final full suite (`full-suite-3.log`: 14,115 tests OK, 17 skipped) and the `receipts/` and `ac3-original/` folders, are copied with home paths and user names removed into `evidence/review-notes.tar.gz` under `review-notes/`. The reviewer scratch folder `delivery/` is not kept. | `evidence/review-notes.tar.gz` |
| 2026-12-13 | Delivery review round 1 fixes. Seats: code, architecture and red-team approved; QA, docs-contract and the chair requested changes. Fixed: CH-1/QA-D1 (medium), ported the two deleted `_SECRET` tests into `test_action_record.py` against `action_record._SECRET` with the original text lists; CH-2/QA-D2, `test_a_meta_user_record_is_not_a_request`; CH-3/QA-D3, a retired-reviewer-keys-on render case, a block-cap `env` left as written, and the checked-in test narrowed and renamed `test_checked_in_settings_carry_no_block_cap`; CR-D2, `test_codex_exec_wrapper_takes_only_a_double_quoted_command`; CH-6/CR-D1/RT-D3, deleted the unused `_WORDCHAR`; CH-5/ARCH-D-1/RT-D2, removed the retirement notes from `platform-mapping.md` and `cross-cutting-concerns.md` so they state current behavior only; DC-1, retargeted the `docs/reports/stop-reviewer-next-steps.md` link to the 25h7v and 25h7s wave records; DC-2, a grep of live docs outside `docs/waves` for links to the removed sections found none; RT-D1/CH-4, marked that report `superseded` with a note. Known-bad controls, run in a scratch copy and removed: with the HEAD renderer the render tests fail (2 failures, 1 error); with the `_SECRET` boundary dropped and the `isMeta` check removed, `test_action_record` fails 4; with `_CODEX_JS_CALL` built from `_JS_STRING`, `_safe_command` raises `JSONDecodeError`. Focused runs OK: `test_action_record` 42, `test_render_platform_surfaces` 192, `test_honest_account_hook` 63, `test_honest_account_quiet` 50, `test_honest_account_claims` 30. The full suite must be rerun because framework code changed. Executed on macOS only. | `.wavefoundry/work/25vw4/fix-round-focused.txt`, `inbound-anchor-grep.txt` |
| 2026-12-13 | Delivered. Implementer (Fable) did Requirements 1 to 6; coordinator did Requirement 7. AC-1: the `git grep` printed nothing. AC-2: the replay after the change, with `--now 2026-12-13T05:06:39Z`, gives the same `fire_rate.count`, `turns`, `turns_with_claim` and `plain_rule.count` as before on every host, role and both windows (Claude main 13/390, Codex main 10/151), with changed module and hook hashes. AC-3: five of six helpers identical to the originals; `_safe_command` differs only in `_JS_CALL` to `_CODEX_JS_CALL`; the five moved constants match the originals' compiled pattern and flags, and all 25 existing `action_record` patterns are unchanged. AC-5: the only hit is the arc record's retirement note; none in the CHANGELOG 1.60.0 section. The first full suite failed one test this plan's census missed, `test_render_agent_surfaces.CodexPatchWorkflowCarrierTests.test_actual_codex_platform_render_has_no_native_edit_gate_hook`, which still expected the Codex SessionStart entry; the coordinator changed it to expect Stop only, the file passed (252 tests) and the full rerun passed: 14,111 tests across 270 files OK, 17 skipped, no `__pycache__`. Not checked: whether Codex asks for `/hooks` re-trust after the change (RT2-1). Gapfill: the implementer used grep and git grep for bulk reference counts and exact-match replacement scripts for the edits, with MCP code tools for the hook outline. Executed on macOS only; Windows, Linux and WSL2 are unverified. | `.wavefoundry/work/25vw4/ac1-grep.txt`, `replay-compare.txt`, `ac3-diff.txt`, `ac5-grep.txt`, `focused/`, `full-suite.log`, `full-suite-2.log` |
| 2026-12-12 | Final readiness pass (code, QA, architecture, chair, each with its own integrity values): all approve, intent fit establishes. Per QA, the AC-5 grep of the CHANGELOG 1.60.0 section also includes `Repaired build, executed on macOS` and `First build, executed on macOS`, which no other pattern matches. | `.wavefoundry/work/25vw4/readiness-attest.json` |
| 2026-12-12 | Readiness confirmation (code, QA, architecture, red-team, docs-contract, chair): chair approves, intent fit establishes. RT3-1 (with CR3-1, QA3-1 and ARCH-R3-1) found AC-5's "baseline wording" undefined. Settled here as the AC-5 definition: the grep patterns are the four module names, both key names, `Stop reviewer`, `baseline event`, `baseline call`, `claude baseline`, `codex', 'baseline'`, `SessionStart baseline` and `honest-account baseline`, case-insensitive; the CHANGELOG search covers only the 1.60.0 section; the adapter-helper sentence in the arc record's carried obligation from the 25h7s delivery review (it names both adapter modules) is rewritten into the retirement note, because the helpers move into `action_record`, and the paragraph's other obligations stay. | `.wavefoundry/work/25vw4/readiness-round3.json` |
| 2026-12-12 | Readiness recheck (code, QA, architecture, red-team, docs-contract, chair): code, QA and red-team approve; architecture found `fresh_install._honest_account_registered` requires the Codex SessionStart entry, and docs-contract found no AC over Requirement 7 and a loose CHANGELOG instruction. Fixed before readiness in Requirements 1, 4 and 7, AC-5 and Serialization Points. Implementation notes from the low findings: compare moved constants by compiled `.pattern` as well as source text, captured before deletion (CR2-1); AC-2 compares `fire_rate.count`, `turns`, `turns_with_claim` and `plain_rule.count` per host and role (QA2-1); test the keep branch of the Codex merge rule (QA2-2); after the re-render, Codex may ask for `/hooks` re-trust, which delivery checks or records as unchecked (RT2-1). A second baseline replay with the same `--now` gave identical counts. | `.wavefoundry/work/25vw4/readiness-round2.json`, `.wavefoundry/work/25vw4/replay-before-2.json` |
| 2026-12-12 | Readiness round 1 (code, QA, architecture, red-team, security, chair): all five seats found that Requirement 3 deleted `_trial_lock` and `_trial_entry`, which the quiet path uses; they also found the seventh name `_message` with its constants and a name collision, and the block-cap env entry left in `.claude/settings.json`. Fixed in the spec before readiness: Requirements 1, 3, 4 and 6, AC-1 to AC-4 and the Tasks. Baseline replay recorded with `--now 2026-12-13T05:06:39Z`. | `.wavefoundry/work/25vw4/readiness-round1.json`, `.wavefoundry/work/25vw4/replay-before.json` |
| 2026-12-12 | Planned. Operator choices: move the six helpers into `action_record`; remove the baseline wiring; the keys were never packaged, so clean up here with no tolerance code; small-change lane requested, but the change spans more than three files, so ordinary review with one readiness round. | none |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-12 | Copy the helpers into `action_record` | Operator choice; ends the dependency on deleted modules | Keep a slim shared module |
| 2026-12-12 | No migration for the keys or rendered reviewer entries | Never packaged or deployed (operator) | Lint warning; upgrade strip |

## Risks

| Risk | Mitigation |
| --- | --- |
| A helper the quiet path needs is deleted with the reviewer code | Delete, then run the focused tests and the AC-2 replay comparison |
| The Codex merge leaves an empty `SessionStart` list | AC-4 test |

## Session Handoff

See `docs/agents/session-handoff.md` for current session state.
