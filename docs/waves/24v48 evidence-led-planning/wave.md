# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-11-30
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `24v48 evidence-led-planning`
Title: Evidence Led Planning

## Objective

Ship a planning rule that distinguishes an empirical interface question from a decision about product preference. Use a bounded consumer probe when it resolves the former; record the observation and direct the latter to its owner. Keep routine plans lightweight.

## Specs

Spec ID: `24v49-enh resolve-design-uncertainty`
Spec Status: `implemented`

## Participants

- Coordinator: wave coordinator
- Write-owning roles: <roles selected during Prepare wave>
- Requested review lanes: none
- Required review lanes: docs-contract-reviewer

Completed At: 2026-11-30

## Wave Summary

Wave `24v48` (Evidence Led Planning) delivered one spec: Resolve uncertainty before prescribing a design.

Intent outcome: The staged planner named the consumer assumption and reversal condition before exercising both stream designs. Only stderr preserved the JSON client. The plan kept default verbosity with the operator. A separate wording-only spec needed no probe or council. These matched local trials establish the workflow on the two exercised cases. See [the observed plans and consumer verification](evidence/result.md).

The independent docs-contract reviewer confirmed all four required criteria. Both producers exited zero but only the clean stdout JSON reached the caller. The primer also exercised a caller that required stdout diagnostics and rejected stderr. The reviewer verified the wording control and the current prompt hashes. The evidence covers these local planning cases; the reviewer knew the primer’s expectation and did not independently recover the historical raw transcripts.

**Specs delivered:**

- **Resolve uncertainty before prescribing a design** (`24v49-enh resolve-design-uncertainty`) — AC-1, AC-2, AC-3 and AC-4 completed. Key decisions: Fit a bounded probe and caller example into Plan spec or Evaluate decision where they materially distinguish alternatives; Deliver the capability through the existing workflow and use the trial as acceptance evidence.

## Watchpoints

- Watchpoint — Evaluate interface stability, domain boundaries, scope and cost of experimentation. Preserve old public callers where compatibility is promised.

## Finding Synthesis

<!-- wave:finding-synthesis begin -->
| Current finding | Disposition | Open block | Repair | Approval recheck |
| --- | --- | --- | --- | --- |
| — | — | — | — | — |

*Machine review state — 0 findings; current: do_now 0, maybe_later 0, dont_do_later 0, not_issue 0*
<!-- wave:finding-synthesis end -->

## Review Evidence

<!-- wave:review-status begin -->
| Signoff | Phase | State | Why | Next action |
| --- | --- | --- | --- | --- |
| council-readiness | readiness | approved | council-chair approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| docs-contract-reviewer | readiness | approved | docs-contract-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| docs-contract-reviewer | delivery | approved | docs-contract-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| operator-signoff | delivery | approved | operator authorized closure after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
<!-- wave:review-status end -->

- operator-signoff: <approved when operator confirms closure>

## Dependencies

- No external wave dependencies. Declare intra-wave dependencies with a `Depends On:` line containing full backticked spec IDs in each roster entry under `## Specs`.

## Review Checkpoints

### Current delivery assessment

2026-11-30: Intent outcome: The staged planner named the consumer assumption and reversal condition before exercising both stream designs. Only stderr preserved the JSON client. The plan kept default verbosity with the operator. A separate wording-only spec needed no probe or council. These matched local trials establish the workflow on the two exercised cases. See [the observed plans and consumer verification](evidence/result.md).

The independent docs-contract reviewer confirmed all four required criteria. Both producers exited zero but only the clean stdout JSON reached the caller. The primer also exercised a caller that required stdout diagnostics and rejected stderr. The reviewer verified the wording control and the current prompt hashes. The evidence covers these local planning cases; the reviewer knew the primer’s expectation and did not independently recover the historical raw transcripts.

### Closure retrospective

Retain `evidence/consumer.py`, `evidence/result.md` so future reviewers can reproduce the controls and compare them with the observations on the reviewed revision. The framework guidance and this evidence already preserve the lesson. The memory proposal check returned zero candidates.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 12 | 5,285 |
| implement | 20 | 0 |
| review | 35 | 0 |
| **Total** | **67** | **5,285** |

<!-- wave:context-efficiency-state {"generation":66,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":20,"content_source_credit":3121,"derived_artifact_credit":0,"direct_net":-6640,"estimated_tokens_saved":0,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":435,"response_debit":13474,"source_credit_count":1,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":4148},"plan":{"calls":12,"content_source_credit":17709,"derived_artifact_credit":2528,"direct_net":5285,"estimated_tokens_saved":5285,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":2635,"response_debit":19360,"source_credit_count":10,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7043},"review":{"calls":35,"content_source_credit":23874,"derived_artifact_credit":43,"direct_net":-8078,"estimated_tokens_saved":0,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":819,"response_debit":38155,"source_credit_count":10,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":6979}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":67,"content_source_credit":44704,"derived_artifact_credit":2571,"direct_net":-9433,"estimated_tokens_saved":5285,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":3889,"response_debit":70989,"source_credit_count":21,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":18170},"wave_id":"24v48 evidence-led-planning"} -->
<!-- wave:context-efficiency end -->

<!-- wave:exploration-avoided begin -->
<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":0,"estimated_exploration_avoided":0,"surfaced_events":0} -->
<!-- wave:exploration-avoided end -->

The implementation and its focused comparison are complete. Specialist delivery reviews remain pending for the integrated review. See [comparison evidence](evidence/result.md).
