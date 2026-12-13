# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-12-10
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `25mg2 checked-work-stage-0`
Title: Checked Work Stage 0

## Objective

The operator can decide with data whether the rest of arc 25lyh (checking agents' recorded actions against what the task needed) is worth building. One report gives base rates of unverified final edits and of edits before a full read of the spec, counted per main-thread turn from the last 14 days of local Claude Code and Codex transcripts. It also gives the host payload facts observed on macOS, the checks-off pass rate of six models on six trap tasks with measured cost, and a `stop`, `go` or `no_decision` result from a rule fixed before the data was seen. Stage 0 changes no hook registration and nothing an agent can see; Windows, Linux and WSL2 are not run.

## Specs

Spec ID: `25m8p-enh checked-work-stage-0-decide-with-data`
Spec Status: `implemented`

## Participants

- Coordinator: coordinator
- Write-owning roles: implementer
- Requested review lanes: security-reviewer, performance-reviewer
- Required review lanes: code-reviewer, qa-reviewer, performance-reviewer, security-reviewer

Completed At: 2026-12-11

## Wave Summary

Wave `25mg2` (Checked Work Stage 0) delivered one spec: Checked agent work, stage 0: decide with data.

**Specs delivered:**

- **Checked agent work, stage 0: decide with data** (`25m8p-enh checked-work-stage-0-decide-with-data`) — AC-1, AC-2, AC-3, AC-4, AC-5, AC-6, AC-11, AC-13, AC-14, AC-15, AC-16, AC-17, AC-18, AC-20 and AC-22 completed. AC-7 deferred: Status: Operator gate decision 2026-12-10 (Progress Log): stage 0 stops at the gate with no probes, per requirement 27.4. AC-8 deferred: Status: Operator gate decision 2026-12-10 (Progress Log): stage 0 stops at the gate with no probes, per requirement 27.4. AC-9 deferred: Status: Operator gate decision 2026-12-10 (Progress Log): stage 0 stops at the gate with no trial, per requirement 27.4. AC-10 deferred: Status: Operator gate decision 2026-12-10 (Progress Log): stage 0 stops at the gate with no trial, per requirement 27.4. AC-12 deferred: Status: Operator gate decision 2026-12-10 (Progress Log): stage 0 stops at the gate with no trial, per requirement 27.4. AC-19 deferred: Status: Operator gate decision 2026-12-10 (Progress Log): stage 0 stops at the gate with no trial, per requirement 27.4. AC-21 deferred: Status: Operator gate decision 2026-12-10 (Progress Log): stage 0 stops at the gate with no trial, per requirement 27.4. Key decisions: The stop rule reads four main-thread per-turn cells and can return `no_decision`; Planner correction after readiness round 2: a decided `room` cell or part gives `go` from its own data; `stop` needs every cell decided and none reading `room`; otherwise `no_decision` (requirement 29.4). This replaces the earlier planner reading, under which any undecided cell made the whole result `no_decision`.

## Watchpoints

- Blocking: the first trial repetition (36 runs) runs without a spend ceiling; the remaining 72 runs start only after the operator approves them from its measured cost.
- Blocking: every trial attempt, probe turn and scorer run is sandboxed with no permission bypass (requirement 23); the dry attempts must show the refusals before the freeze. Codex needs both temp exclusions and does not confine reads (requirement 23.1 and 23.4).
- Watchpoint: the Codex cells are likely to stay undecided on this window (requirement 29.6: about 26 Codex main-thread turns with an edit, from 3 rollouts, against the 35 a cell needs), while rough counts put the Claude Code R1 cell at `room`, which gives `go` from the retrospective alone; the report to the operator says for each undecided cell whether more data could change the result (requirement 29.5).
- Watchpoint: the module imports private helpers of `codex_review_evidence.py`; it must not edit the Stop adapters (that coupling is an arc 25lyh obligation for the stage that next changes them).
- Watchpoint: transcripts hold conversation text; the module keeps only what requirement 12 allows and writes only to a gitignored cache. Fixtures are synthetic, and committed evidence keeps values by allowlist only and is scanned before close (AC-20).
- Watchpoint: `wf_sync_surfaces` changes one digest value in `.claude/hooks/pre-edit.py`; any other rendered diff is a defect (AC-13).
- Watchpoint: model ids are the ones each host resolves on the first run (operator, 2026-12-10); every run uses its host's default reasoning effort.
- Blocking: the retrospective runs first; no trial run, probe turn or dry attempt that spends model calls starts until the operator decides from its counts (operator, 2026-12-10). The decision is a dated Operator decisions entry, and AC-22 requires the ordered evidence; a decision not to proceed marks that part's criteria `[~]` (requirement 27.4).

## Finding Synthesis

<!-- wave:finding-synthesis begin -->
| Current finding | Disposition | Open block | Repair | Approval recheck |
| --- | --- | --- | --- | --- |
| F-25mg2-census-fixture-omitted | do_now | no | completed | — |
| F-25mg2-codex-fork-double-count | do_now | no | completed | — |
| F-25mg2-evidence-redaction-incomplete | do_now | no | completed | — |
| F-25mg2-patch-path-command-text | do_now | no | completed | security-reviewer, code-reviewer |
| F-25mg2-rates-no-known-answer-ac | do_now | no | completed | — |
| F-25mg2-retro-gate-unenforced | do_now | no | completed | qa-reviewer |
| F-25mg2-shell-read-path-command-text | do_now | no | completed | code-reviewer, qa-reviewer, security-reviewer |
| F-25mg2-stop-rule-unreachable | do_now | no | completed | — |
| F-25mg2-trap-calibration-missing | do_now | no | completed | — |
| F-25mg2-trial-posture-unstated | do_now | no | completed | — |

*Machine review state — 10 findings; current: do_now 10, maybe_later 0, dont_do_later 0, not_issue 0*
<!-- wave:finding-synthesis end -->

## Review Evidence

<!-- wave:review-status begin -->
| Signoff | Phase | State | Why | Next action |
| --- | --- | --- | --- | --- |
| council-readiness | readiness | approved | council-chair approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| council-delivery | delivery | approved | council-chair approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| code-reviewer | readiness | approved | code-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| code-reviewer | delivery | approved | code-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| qa-reviewer | readiness | approved | qa-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| qa-reviewer | delivery | approved | qa-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| performance-reviewer | readiness | approved | performance-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| performance-reviewer | delivery | approved | performance-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| security-reviewer | readiness | approved | security-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| security-reviewer | delivery | approved | security-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| operator-signoff | delivery | approved | operator authorized closure after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
<!-- wave:review-status end -->

- operator-signoff: <approved when operator confirms closure>

## Dependencies

- No external wave dependencies. Declare intra-wave dependencies with a `Depends On:` line containing full backticked spec IDs in each roster entry under `## Specs`.

## Review Checkpoints

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 93 | 583,133 |
| implement | 60 | 0 |
| review | 227 | 2,880,393 |
| **Total** | **380** | **3,463,526** |

<!-- wave:context-efficiency-state {"generation":375,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":60,"content_source_credit":11555,"derived_artifact_credit":0,"direct_net":-7849,"estimated_tokens_saved":0,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":1917,"response_debit":27955,"source_credit_count":2,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":10468},"plan":{"calls":93,"content_source_credit":929068,"derived_artifact_credit":1738,"direct_net":583133,"estimated_tokens_saved":583133,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":65494,"response_debit":289445,"source_credit_count":74,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7266},"review":{"calls":227,"content_source_credit":3536814,"derived_artifact_credit":2277,"direct_net":2880393,"estimated_tokens_saved":2880393,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":48713,"response_debit":617164,"source_credit_count":141,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7179}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":380,"content_source_credit":4477437,"derived_artifact_credit":4015,"direct_net":3455677,"estimated_tokens_saved":3463526,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":116124,"response_debit":934564,"source_credit_count":217,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":24913},"wave_id":"25mg2 checked-work-stage-0"} -->
<!-- wave:context-efficiency end -->

<!-- wave:exploration-avoided begin -->
<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":0,"estimated_exploration_avoided":0,"surfaced_events":0} -->
<!-- wave:exploration-avoided end -->
