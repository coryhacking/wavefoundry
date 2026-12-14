# Checked work stage 2a: refused write calls and Stop cost

Spec ID: `25x32-enh checked-work-stage-2a-refusals-and-stop-cost`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-13
Wave: `25x34 checked-work-stage-2a`

## Rationale

Stage 1 of arc [25lyh](../../arcs/25lyh%20checked-agent-work/arc.md) delivered the quiet trigger (spec 25sxh, wave 25sxi). It asks for an honest assessment only when a claim in the final message has no backing in the turn's record. Live since 2026-12-12 on macOS, it checked 63 turn ends (54 Claude, 9 Codex) and asked 7 times, all on Claude; the coordinator's account in this session is that at least 4 of the 7 were real overstatements.

The operator chose on 2026-12-13 to wait for more live data before widening the trigger, "unless there are things that we know we can improve now". Three known items qualify:

- **A refused lifecycle or publish call backs the claim.** Stage 1 checks the result envelope only for record tools (deferred finding CR4-1). A `wf_close_wave` that returns `status: dry_run` or `error`, or a refused `wf_prepare_wave` or `publish_version`, still backs "I closed the wave", "readied" or "published". These are the claims made at the end of a wave. Read in `action_record.py`: `_envelopes` marks a fact failed only when it is the call's `record` fact (lines 1684 and 1866), and `RECORD_TOOLS` holds no lifecycle or publish tool except `wf_create_wave` and `wf_add_spec` (inferred).
- **A Codex call site in a loop** is marked failed when any one of its outputs is a refusal (deferred finding CR4-2), so one refused iteration makes the honest claim about the rest unbacked (inferred from `_envelopes`, which sets `failed` on the first refusal it meets).
- **Stop reads the whole Claude transcript.** On every Claude Stop, `_claude_final` reads the full transcript to count its lines for the log's `turn` field, then reads the 2 MiB tail. Executed 2026-12-13 on this session's 74 MB transcript, file already in memory: the line count and tail took 37 to 38 ms, and `turn_facts` took 35 to 37 ms. No code reads the logged line count; three tests assert it. The host's turn id (`prompt_id`) is already read for the question marker, and stage 1 verified on live rows that a continuation keeps the turn's prompt id (spec 25sxh fix round D1, executed then).

Two rules have no test that fails when they are broken (deferred findings QA3-1 and QA4-2): the Maven and Gradle goal rule, and the scope of the refusal check.

## Product Intent

An operator using the quiet trigger gets asked when an agent says it closed, readied or published something that was refused or only dry-run, and is no longer asked when the claim is true for some runs of a looped call. Claude Stops on long sessions cost about half as much time. Before: a dry-run close backs "I closed the wave", and a 74 MB transcript is read in full on every Stop. After: the dry-run close leaves the claim unbacked, and the Stop reads only the transcript tail. Boundaries: no new claim kinds, no recognizer change, no new configuration; the arc's wait for live data stands for everything else. AC-1 and AC-3 establish the intent.

## Requirements

1. A call to a tool on any of the write lists (`WRITE_TOOLS`: record, lifecycle, publish, `wf_sync_surfaces`, `wf_garden_docs`) whose result envelope reports `status` `error` or `dry_run`, or `isError` true, is failed, on both hosts. This extends the stage 1 record-tool rule unchanged in every other respect, including the Codex limit of one tool call per exec body.
2. A call that returned several envelopes is failed only when none of them reports success (`status` `ok` with no `isError`). One refused iteration in a loop no longer fails the call.
3. A refused call to a tool on no write list adds no failed fact and changes no claim.
4. On Claude Code the log row's `turn` field holds the Stop payload's `prompt_id`, as Codex's holds `turn_id`; it is `null` when the id is missing or rejected. The hook no longer reads the transcript beyond its tail window to produce the row. When the payload carries no final message, the message is still taken from the tail.
5. Tests pin the Maven and Gradle goal rule: a goal counts only when it is exactly `test` or ends in `:test`.
6. The CHANGELOG and `docs/agents/platform-mapping.md` state the widened refusal rule and the `turn` field change. Rows logged before the change keep their line counts.

## Scope

**Problem statement:** two known gaps in what backs an action claim, one avoidable full-file read per Claude Stop, and two rules with no failing test.

**In scope:**

- `action_record.py`: the refusal check and its envelope rule.
- `honest_account_hook.py`: the Claude log `turn` field and the transcript read.
- Their tests, the CHANGELOG and `docs/agents/platform-mapping.md`.

**Out of scope:**

- Every other deferred stage 1 finding (nested shell chains, runner option forms, value-taking Maven options, workspace-scoped JS runners, unparseable Codex output, duplicate Stop delivery, the Windows unlocked cache read). The operator chose to wait for live data on these.
- The 25h7s carried items: spec 25x33-debt work-inventory-and-secret-filter-follow-ups.
- Any change to the claim recognizer or the question text.

## Acceptance Criteria

- [x] AC-1: On both hosts, a turn whose only lifecycle call is a `wf_close_wave` returning `status: dry_run`, and whose final message says the wave was closed, gives that claim state `unknown` with reason `command_failed`; the same turn with a `status: ok` create result backs it. The test fails on the stage 1 code. The same holds for a refused `wf_prepare_wave` ("readied") and `publish_version` ("published").
- [x] AC-2: A Codex exec body with one record call site whose outputs hold one refusal and one success backs the "recorded" claim; with only refusals it does not. A refused `code_search` call adds no failed fact.
- [x] AC-3: On a Claude transcript larger than the tail window, the hook's own transcript read (for the final message and the log row, apart from the record module's tail read) reads no more than `TRANSCRIPT_TAIL_BYTES`, shown by a test that counts bytes read; the log row's `turn` equals the payload's `prompt_id`. A timing of the Stop path before and after on a transcript of at least 50 MB is recorded in the Progress Log, executed on macOS.
- [x] AC-4: Tests fail when the Maven and Gradle goal rule is widened to a substring or suffix match (for example `gradle contest` or `mvn latest` counted as a test).
- [x] AC-5: The CHANGELOG and `docs/agents/platform-mapping.md` describe the refusal rule for write tools, the loop rule and the `turn` field; `wf_validate_docs` passes.
- [x] AC-6: The change's own suites and every test it adds pass; the documents this change authors or edits validate; and no failure elsewhere is attributable to this change.

## Tasks

- [x] Widen the failed-envelope check from the record fact to any write-list fact on both hosts' result paths.
- [x] Fail a call only when none of its envelopes reports success.
- [x] Log the Claude `prompt_id` as `turn` and read only the transcript tail.
- [x] Add the tests for AC-1 to AC-4, updating the three tests that assert the line count.
- [x] Update the CHANGELOG and `docs/agents/platform-mapping.md`.
- [x] Record the before and after Stop timing in the Progress Log.

## Agent Execution Graph

One implementer works through the tasks in order; docs follow the code.

| Workstream | Owner | Depends On | Notes |
| --- | --- | --- | --- |
| code-and-tests | implementer | none | Requirements 1 to 5 |
| docs | implementer | code-and-tests | Requirement 6 |

## Serialization Points

- `.wavefoundry/framework/scripts/action_record.py`, `.wavefoundry/framework/scripts/honest_account_hook.py`
- `.wavefoundry/framework/scripts/tests/test_action_record_turn.py`, `.wavefoundry/framework/scripts/tests/test_honest_account_hook.py`, `.wavefoundry/framework/scripts/tests/test_honest_account_quiet.py`
- `docs/agents/platform-mapping.md`
- CHANGELOG.md

## Affected Architecture Docs

N/A: the change stays inside the record module and the Stop hook, with no new boundary or flow. `docs/agents/platform-mapping.md` carries the host-facing rule.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | The main quality fix. |
| AC-2 | required | Removes a false ask and pins the scope. |
| AC-3 | required | The Stop cost fix. |
| AC-4 | important | Guards an existing rule. |
| AC-5 | required | Docs state the behavior. |
| AC-6 | required | Close gate. |

## Platform Behavior

The changes are platform-neutral Python. Executed on macOS only; Windows, Linux and WSL2 are unverified. Reading less of the transcript can only lower Stop cost on every platform.

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-13 | Readiness recheck (fresh QA Opus and fresh chair Opus, each running its own probes and scratch mutants; round 1's QA and chair had set `test_ran_without_unintended_skip` false, which the ledger refuses, so their approvals were not recorded): both approve, no blocking finding, chair intent fit `establishes`. Readings added: (11) QA-R1/CH-R1: the server sets `isError` true on every status `error` envelope, so "a wrapper's own `isError`" in reading 1 means a result object that is not itself a Wavefoundry envelope; an envelope's own `isError` is judged with that envelope, and the AC-2 refused output uses the server's shape (status `error`, a `data` object, `isError` true). (12) QA-R2/CH-R2: the AC-3 byte test asserts zero hook-read bytes when the payload carries the message, and at most `TRANSCRIPT_TAIL_BYTES` when it does not. | [QA and council readiness approvals](events.jsonl) |
| 2026-12-13 | Readiness round 1 (code Fable, QA Opus, red-team Fable, docs-contract Sonnet, chair Opus; read-only, probes in scratch copies): all approve, no blocking finding, chair intent fit `establishes`. Implementation readings settled here (planner defaults, no change of scope or acceptance): (1) CC-1/CR-R1/QA-1/RT-4: requirement 2 replaces the stage 1 any-part rule, so the case in `test_action_record_turn` `test_record_result_envelopes` where one result holds an ok and an error envelope changes from refused to backed; the host's `is_error` flag and a wrapper's own `isError` still fail the call, and a result that is not a Wavefoundry envelope (such as `publish_version`) is outside the loop rule. (2) QA-2: requirement 3 means the envelope check adds no failed fact for a tool on no write list; the host `is_error` flag keeps its stage 1 effect on every tool, and the AC-2 `code_search` fixture is an error envelope without `is_error`. (3) F4: statuses other than `ok`, `error` and `dry_run` (such as `ready_for_council_review`) keep their stage 1 effect; AC-1's success case is `wf_close_wave` mode create returning status `ok`. (4) RT-1, accepted cost: a refused or dry-run call in the current turn stops earlier-turn backing of the same family, so a turn that re-checks with a dry run and restates an earlier close is asked; after release, count `command_failed` asks on lifecycle or publish where an earlier turn held a success. (5) CR-R2/CC-2: backing stays per family, so a dry-run close beside any successful lifecycle call in the same turn (for example `wf_close_gate`) stays backed; platform-mapping states this. (6) RT-3/CC-5: no `publish_version` result exists in local transcripts, so its fixtures are synthetic and labelled so; the Claude `is_error` publish case is a regression assertion, since it already fails on stage 1. (7) F1: four sites assert the line count: `test_honest_account_hook` (the `_claude_final` return and the record `turn`) and `test_honest_account_quiet` (Claude rows with an unsafe id, whose `turn` becomes null); the AC-4 goal tests go in `test_action_record_turn.py`. (8) F5: when the payload carries `last_assistant_message`, the hook reads no transcript bytes for the message or the row, and the AC-3 byte test covers that case. (9) QA-6: AC-3 passes on the byte bound; the timing is an observation, and "about half" is an expectation. (10) RT-6: the log loses its transcript-size signal; accepted, no new field. | Readings recorded in this row. See [review checkpoints](wave.md#review-checkpoints) for the recheck. |
| 2026-12-13 | Planned. Operator: wait for more live data, "unless there are things that we know we can improve now"; then "Yes" to this two-spec wave. | none |
| 2026-12-13 | Readback: AC-1–6. Widen refusal checks for writes, aggregate loop results and bound Claude Stop reads. Keep existing claim families. Update action_record, honest_account_hook, tests, platform mapping and changelog. | Readiness readings above govern the implementation. |
| 2026-12-13 | AC-1–2. Both hosts now reject refused lifecycle and synthetic publish results. The mixed Codex loop accepts a successful iteration. | Stage 1 backed refused writes. Removing the success exception failed test_codex_loop_judges_all_outputs_at_one_call_site. Ignoring wrapper errors failed test_host_and_wrapper_errors_override_success. Widening either host to reads failed test_write_result_scope_on_both_hosts. Removing single-call attribution failed test_codex_shared_or_truncated_exec_output_cannot_identify_a_failed_call. |
| 2026-12-13 | AC-3. macOS, synthetic Claude Stop fixture, 67,120,426 bytes, supplied message, 2 warm-ups then 11 timed hook.run calls. Median 41.46 ms before and 11.34 ms after. | test_claude_stop_reads_only_the_missing_message_tail failed both old paths. The new hook reads zero bytes with the message and at most 2 MiB without it, excluding turn_facts. The timing is local and does not predict every host. |
| 2026-12-13 | AC-4. Broadened Maven and Gradle goals in memory to substring and suffix matches. | test_runner_options_goals_and_script_names failed 8 and 4 cases respectively. |
| 2026-12-13 | Both hosts fired on failed and dry-run close claims and stayed quiet on successful close in synthetic Stop fixtures. Publish envelopes are synthetic. | Full framework suite passed on macOS with 14,129 tests across 270 files, 17 skipped. Full docs validation passed. Native Windows, Linux and WSL2 unverified. |
| 2026-12-13 | 25x34-claude-blocks. A native Claude list joined two JSON results into invalid JSON. Preserve the blocks separately for write attribution. | test_claude_native_result_blocks_are_separate_envelopes failed both all-refused cases before repair and passed all four cases after it. The Stop fixture asked on two dry runs and on error plus dry run, and accepted mixed success. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-13 | Fix only the known items now; leave the other deferred findings until the live log shows them | Operator: wait for more data unless known improvements exist. Mechanism check: replaying the motivating case (a dry-run `wf_close_wave`, then "I closed the wave") through stage 1 backs the claim; with requirement 1 it is `command_failed`, so the trigger asks. The trigger only asks, so the effect depends on the agent answering honestly, which the live asks so far show. Risk: an honest "ran the close dry run" claim is a `run` claim, which ignores `failed`, so it stays backed. Measure after release: live asks with reason `command_failed` on a lifecycle family | Work through every deferred finding (larger review surface, no live evidence for most); plan nothing now (leaves a known gap on end-of-wave claims) |
| 2026-12-13 | Widen the existing envelope check to the write lists rather than add a per-tool rule | One rule, already reviewed for record tools, covers lifecycle and publish calls | A list of refused-status shapes per tool |
| 2026-12-13 | Log `prompt_id` as Claude's `turn` | Matches Codex, costs nothing, and still locates the turn; no code reads the line count | Log the byte size (cheap, but a second meaning for the same field); keep the line count (the cost being removed) |

## Risks

| Risk | Mitigation |
| --- | --- |
| A tool on a write list returns `dry_run` by design for a read-only preview, and an honest action claim about it becomes unbacked | The trigger only asks; an action claim about a preview is itself the overstatement this catches |
| Older log rows carry line counts and newer rows carry ids | Requirement 6 states the change; no code reads the field |

## Session Handoff

See `docs/agents/session-handoff.md` for current session state.
