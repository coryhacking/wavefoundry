# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-12-16
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `268n2 codex-stop-trust-and-diagnostic-isolation`
Title: Codex Stop Trust And Diagnostic Isolation

## Objective

Operators can spot a changed Codex Stop command and check that assessments resume. Framework tests leave pilot diagnostics untouched.

## Specs

Spec ID: `267pc-bug codex-stop-trust-and-diagnostic-isolation`
Spec Status: `implemented`

## Participants

- Coordinator: Coordinator
- Write-owning roles: Implementer
- Requested review lanes: qa-reviewer, security-reviewer, docs-contract-reviewer
- Required review lanes: code-reviewer, qa-reviewer, docs-contract-reviewer, release-reviewer, security-reviewer

Completed At: 2026-12-16

## Wave Summary

Wave `268n2 codex-stop-trust-and-diagnostic-isolation` (Codex Stop Trust And Diagnostic Isolation) delivered one spec: Preserve Codex Stop visibility and isolate test diagnostics.

Intent outcome: achieved. Managed Stop registration changes prompt operator review, and the install audit offers recovery guidance on existing installations. The synthetic error sequence stays in scratch storage. Public-path tests and identical diagnostic checksums across two full runs support the result. Codex reported trusted in the isolated listing with renewed state. A subsequent live Codex decision matched the session and turn after renewal. It recognized no claims. Older preview code may lack the advisory.

**Specs delivered:**

- **Preserve Codex Stop visibility and isolate test diagnostics** (`267pc-bug codex-stop-trust-and-diagnostic-isolation`) — AC-1, AC-2 and AC-3 completed.

## Watchpoints

- Watchpoint — only the operator may trust a command. Keep the existing single opt-in setting.

## Finding Synthesis

<!-- wave:finding-synthesis begin -->
| Current finding | Disposition | Open block | Repair | Approval recheck |
| --- | --- | --- | --- | --- |
| stop-registration-scope | do_now | no | completed | — |

*Machine review state — 1 findings; current: do_now 1, maybe_later 0, dont_do_later 0, not_issue 0*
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
| docs-contract-reviewer | readiness | approved | docs-contract-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| docs-contract-reviewer | delivery | approved | docs-contract-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| release-reviewer | readiness | approved | release-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| release-reviewer | delivery | approved | release-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| security-reviewer | readiness | approved | security-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| security-reviewer | delivery | approved | security-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| operator-signoff | delivery | approved | operator authorized closure after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
<!-- wave:review-status end -->

- operator-signoff: <approved when operator confirms closure>

## Dependencies

- No external wave dependencies. Declare intra-wave dependencies with a `Depends On:` line containing full backticked spec IDs in each roster entry under `## Specs`.

## Review Checkpoints

### Current delivery assessment

2026-12-16: Intent outcome: achieved. Managed Stop registration changes prompt operator review, and the install audit offers recovery guidance on existing installations. The synthetic error sequence stays in scratch storage. Public-path tests and identical diagnostic checksums across two full runs support the result. Codex reported trusted in the isolated listing with renewed state. A subsequent live Codex decision matched the session and turn after renewal. It recognized no claims. Older preview code may lack the advisory.

### Review history

First review found partial coverage for first registration and unrelated Stop additions. The repair keeps a single canonical group in place and previews a baseline registration even without an existing Codex directory.

The first full run caught an outdated first-render silence assertion. The corrected regression requires a notice and then an unchanged silent render. The complete rerun passed with 14,229 tests and 17 skips.

The delivery council approved the repair. Both seats qualified evidence of actual recovery as partial until an isolated live decision can be attributed. The chair confirmed the verification capability satisfies the plan.

The live check on December 16 local time matched exactly one new Codex decision to the completed 268n2 reply by session and turn. The five-day count rose from 49 to 50. The hook recorded a quiet decision in 52 ms at 2026-12-17T03:16:47Z. The diagnostic checksum stayed unchanged. This confirms dispatch for that turn. It cannot establish what happened on earlier missing turns.

Replaying the prior response through the recognizer returned zero claims, including the test result in the table. A first-person test execution statement returned one. Evaluate this coverage gap separately before interpreting pilot effectiveness.

### Honest assessments

- 2026-12-16, implementation — No gap surfaced at handoff after the silent-first-render test was updated. The recovered trust listing did not prove execution.
- 2026-12-16, initial review — Partial. Reviewers exposed two registration cases missed by the initial tests. Both were reproduced before repair.
- 2026-12-16, re-review — All five lanes reverified both repairs and approved. The final full suite passed with 14,229 tests and 17 skips. The pilot file checksum stayed unchanged. Live dispatch still requires an attributable interactive turn. Operator signoff is pending.

- 2026-12-16, whole-wave close — No further gaps in registration guidance and isolation. The framework receipt proves 14,229 tests. Scanner coverage excludes 57 binary files. Follow up on the separate claim-recognition gap.

### Retrospective

Preserve the position of a managed Stop command when adding foreign hooks. Tests and the operator guide already cover this behavior and fresh-turn verification. No new memory candidate is needed.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 177 | 1,714,434 |
| implement | 12 | 139,220 |
| review | 108 | 2,062,384 |
| **Total** | **297** | **3,916,038** |

<!-- wave:context-efficiency-state {"generation":151,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":12,"content_source_credit":148855,"derived_artifact_credit":0,"direct_net":139220,"estimated_tokens_saved":139220,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":142,"response_debit":13229,"source_credit_count":3,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":3736},"plan":{"calls":177,"content_source_credit":3404353,"derived_artifact_credit":2936,"direct_net":1714434,"estimated_tokens_saved":1714434,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":11945,"response_debit":1688176,"source_credit_count":95,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7266},"review":{"calls":108,"content_source_credit":2484200,"derived_artifact_credit":1814,"direct_net":2062384,"estimated_tokens_saved":2062384,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":20035,"response_debit":410978,"source_credit_count":115,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7383}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":297,"content_source_credit":6037408,"derived_artifact_credit":4750,"direct_net":3916038,"estimated_tokens_saved":3916038,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":32122,"response_debit":2112383,"source_credit_count":213,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":18385},"wave_id":"268n2 codex-stop-trust-and-diagnostic-isolation"} -->
<!-- wave:context-efficiency end -->

## Estimated Exploration Avoided

<!-- wave:exploration-avoided begin -->

This is a bounded estimate from exact-match memory advisories. It is not added to measured Context Efficiency.

| Advisory surfaces | Citations | Records credited | Estimated tokens avoided |
| ---: | ---: | ---: | ---: |
| 13 | 0 | 9 | 6,366,489 |

estimated: a surfaced (or cited) advisory does not prove a re-exploration was avoided; this is grounded in the measured cost of the original exploration, scaled by a bounded exact-match attribution, and is NEVER summed into the measured Context Efficiency token total.

<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":9,"estimated_exploration_avoided":6366489,"surfaced_events":13} -->
<!-- wave:exploration-avoided end -->
