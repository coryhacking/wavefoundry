# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-12-19
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `26j01 completion-notes-and-approval`
Title: Preserve approval when recording completion

## Objective

Agents can record completion without repeating readiness review. Changes to authority and scope still require review.

## Specs

Spec ID: `26j00-bug preserve-approval-for-completion-notes`
Spec Status: `implemented`

## Participants

- Coordinator: Coordinator
- Write-owning roles: Implementer
- Requested review lanes: docs-contract-reviewer, qa-reviewer
- Required review lanes: code-reviewer, qa-reviewer, architecture-reviewer, docs-contract-reviewer

Completed At: 2026-12-19

## Wave Summary

Wave `26j01` (Preserve approval when recording completion) delivered one spec: Preserve approval when agents record completion.

Intent outcome: Achieved for agents following the updated instructions. The routing tests cover seven sites and preserve the approval digest on a completion entry. Handoff or scope changes still require review. An agent can still choose the wrong heading.

**Specs delivered:**

- **Preserve approval when agents record completion** (`26j00-bug preserve-approval-for-completion-notes`) — AC-1 and AC-2 completed. Key decisions: Fix the writing instructions at the source.

## Watchpoints

- Watchpoint — Preserve the receipt algorithm and all substantive handoff text.

## Finding Synthesis

<!-- wave:finding-synthesis begin -->
| Current finding | Disposition | Open block | Repair | Approval recheck |
| --- | --- | --- | --- | --- |
| handoff-carriers | do_now | no | completed | — |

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
| architecture-reviewer | readiness | approved | architecture-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| architecture-reviewer | delivery | approved | architecture-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| docs-contract-reviewer | readiness | approved | docs-contract-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| docs-contract-reviewer | delivery | approved | docs-contract-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| operator-signoff | delivery | approved | operator authorized closure after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
<!-- wave:review-status end -->

- operator-signoff: <approved when operator confirms closure>

## Dependencies

- No external wave dependencies. Declare intra-wave dependencies with a `Depends On:` line containing full backticked spec IDs in each roster entry under `## Specs`.

## Review Checkpoints

- Prepare wave passed after independent code, QA, architecture, docs and council review of the repaired seven-site scope. Coordinator implements. Reviewers inspect the fixed tree independently.

### Current delivery assessment

2026-12-19: Intent outcome: Achieved for agents following the updated instructions. The routing tests cover seven sites and preserve the approval digest on a completion entry. Handoff or scope changes still require review. An agent can still choose the wrong heading.

### Delivery review

2026-12-19 — QA confirmed both criteria. Code, architecture and docs reviewers approved. The council chair, red team and rotating docs-contract reviewer agreed. The independent controls caught an ambiguous fallback, ignored handoff authority and projection drift. The council considered a warning for decisions disguised as progress notes. Reviewers still need to compare such decisions with approved scope. A warning could flag routine notes too.

### Honest assessments

- 2026-12-19 — Implementation. Both criteria had evidence. I initially placed the verification row under Requirements by matching an inline reference. Moving the row to the actual Progress Log restored the current approval. The earlier timing failure cleared on the full run.
- 2026-12-19 — Review. No delivery repairs needed. All independent approvals are current. The original handoff guidance finding was resolved at readiness. Operator signoff remains open.
- 2026-12-19 — Close. No further gaps surfaced. Both required criteria are covered. The regression check preserves approval for Progress Log updates and still detects changes to the approved handoff. Only disposable receipt snapshots remain in the work folder.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 480 | 7,670,077 |
| implement | 25 | 0 |
| review | 191 | 3,071,545 |
| **Total** | **696** | **10,741,622** |

<!-- wave:context-efficiency-state {"generation":269,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":25,"content_source_credit":0,"derived_artifact_credit":0,"direct_net":-565,"estimated_tokens_saved":0,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":522,"response_debit":4115,"source_credit_count":0,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":4072},"plan":{"calls":480,"content_source_credit":10455958,"derived_artifact_credit":4498,"direct_net":7670077,"estimated_tokens_saved":7670077,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":34003,"response_debit":2763642,"source_credit_count":1661,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7266},"review":{"calls":191,"content_source_credit":4010779,"derived_artifact_credit":0,"direct_net":3071545,"estimated_tokens_saved":3071545,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":5426,"response_debit":941207,"source_credit_count":85,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7399}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":696,"content_source_credit":14466737,"derived_artifact_credit":4498,"direct_net":10741057,"estimated_tokens_saved":10741622,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":39951,"response_debit":3708964,"source_credit_count":1746,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":18737},"wave_id":"26j01 completion-notes-and-approval"} -->
<!-- wave:context-efficiency end -->

## Estimated Exploration Avoided

<!-- wave:exploration-avoided begin -->

This is a bounded estimate from exact-match memory advisories. It is not added to measured Context Efficiency.

| Advisory surfaces | Citations | Records credited | Estimated tokens avoided |
| ---: | ---: | ---: | ---: |
| 10 | 0 | 9 | 7,059,693 |

estimated: a surfaced (or cited) advisory does not prove a re-exploration was avoided; this is grounded in the measured cost of the original exploration, scaled by a bounded exact-match attribution, and is NEVER summed into the measured Context Efficiency token total.

<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":9,"estimated_exploration_avoided":7059693,"surfaced_events":10} -->
<!-- wave:exploration-avoided end -->
