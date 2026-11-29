# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-11-28
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `24o8w superseded-wave-status`
Title: Superseded Wave Status

## Objective

Developers can edit unrelated plans during full test runs in repositories with superseded waves. Invalid wave headers must surface during documentation validation.

## Changes

Spec ID: `24ml2-bug recognize-superseded-wave-status`
Spec Status: `implemented`

## Participants

- Coordinator: Engineering
- Write-owning roles: Implementers for guard and lint, lifecycle, and dashboard and upgrade consumers
- Requested review lanes: none
- Required review lanes: code-reviewer, qa-reviewer

Completed At: 2026-11-28

## Wave Summary

Wave `24o8w` (Superseded Wave Status) delivered one change: Recognize superseded wave records.

**Changes delivered:**

- **Recognize superseded wave records** (`24ml2-bug recognize-superseded-wave-status`) — AC-1, AC-2 and AC-3 completed. Key decisions: Share container recognition across guard and lint.

## Watchpoints

- Malformed headers and edits to open work must still block receipts. Keep superseded waves out of completed-delivery counts.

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
| council-readiness | readiness | approved | current executed approval by coryhacking follows every affected repair (local account: coryhacking) | none |
| code-reviewer | readiness | approved | current executed approval by coryhacking follows every affected repair (local account: coryhacking) | none |
| code-reviewer | delivery | approved | current executed approval by coryhacking, not receipt-bound, follows every affected repair (local account: coryhacking) | none |
| qa-reviewer | readiness | approved | current executed approval by coryhacking follows every affected repair (local account: coryhacking) | none |
| qa-reviewer | delivery | approved | current executed approval by coryhacking, not receipt-bound, follows every affected repair (local account: coryhacking) | none |
| operator-signoff | delivery | approved | current executed approval by coryhacking, not receipt-bound, follows every affected repair (local account: coryhacking) | none |
<!-- wave:review-status end -->

- operator-signoff: <approved when operator confirms closure>

## Dependencies

- No external wave dependencies. Declare intra-wave dependencies with a `Depends On:` line containing full backticked change ids in each change's block under `## Changes`.

## Review Checkpoints

Delivery retrospective. A passing worker is insufficient evidence for this bug. The paired regression checks the receipt itself, its exact tolerated path and the absence of a fresh receipt after an open-wave edit. The lifecycle tests separately check successful-delivery credit. These tests and the build guide retain the lesson. Memory review proposed no new records.

QA prediction before the primer: a concurrent planned-spec edit alongside an active wave and a superseded wave produces a new green receipt listing that edit. A refused receipt or a missing path falsifies the prediction.

Code and QA independently drove worker fixtures. The coordinator integrates the guard and lint changes and checks lifecycle handling against independent delivery review.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 53 | 2,622,672 |
| implement | 45 | 463,776 |
| review | 18 | 385,801 |
| **Total** | **116** | **3,472,249** |

<!-- wave:context-efficiency-state {"generation":78,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":45,"content_source_credit":520647,"derived_artifact_credit":0,"direct_net":463776,"estimated_tokens_saved":463776,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":1221,"response_debit":59019,"source_credit_count":11,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":3369},"plan":{"calls":53,"content_source_credit":2696021,"derived_artifact_credit":2211,"direct_net":2622672,"estimated_tokens_saved":2622672,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":3443,"response_debit":79151,"source_credit_count":52,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7034},"review":{"calls":18,"content_source_credit":404162,"derived_artifact_credit":853,"direct_net":385801,"estimated_tokens_saved":385801,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":1827,"response_debit":28515,"source_credit_count":10,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":11128}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":116,"content_source_credit":3620830,"derived_artifact_credit":3064,"direct_net":3472249,"estimated_tokens_saved":3472249,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":6491,"response_debit":166685,"source_credit_count":73,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":21531},"wave_id":"24o8w superseded-wave-status"} -->
<!-- wave:context-efficiency end -->

## Estimated Exploration Avoided

<!-- wave:exploration-avoided begin -->

This is a bounded estimate from exact-match memory advisories. It is not added to measured Context Efficiency.

| Advisory surfaces | Citations | Records credited | Estimated tokens avoided |
| ---: | ---: | ---: | ---: |
| 5 | 0 | 4 | 1,096,218 |

estimated: a surfaced (or cited) advisory does not prove a re-exploration was avoided; this is grounded in the measured cost of the original exploration, scaled by a bounded exact-match attribution, and is NEVER summed into the measured Context Efficiency token total.

<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":4,"estimated_exploration_avoided":1096218,"surfaced_events":5} -->
<!-- wave:exploration-avoided end -->
