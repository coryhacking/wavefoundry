# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-12-03
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `25465 stable-task-progress-receipts`
Title: Stable Task Progress Receipts

## Objective

Coordinators can record task progress with canonical inline notes without lapsing readiness approvals. Changes to actual task wording still enter review.

## Specs

Spec ID: `25464-bug keep-task-status-notes-out-of-review-receipts`
Spec Status: `implemented`

## Participants

- Coordinator: Engineering
- Write-owning roles: Implementer
- Requested review lanes: code-reviewer, qa-reviewer, security-reviewer
- Required review lanes: code-reviewer, qa-reviewer, architecture-reviewer, docs-contract-reviewer, security-reviewer

Completed At: 2026-12-03

## Wave Summary

Wave `25465` (Stable Task Progress Receipts) delivered one spec: Preserve review receipts when task status notes change.

Intent outcome: established through the registered lifecycle tools. After a wave was approved, adding and then editing a task deferral note preserved the currently published receipt, the required lanes, and the ledger. Review and Close dry run succeeded. Rewording the task made both refuse with the stale-receipt diagnostic. The real 1.58.0 normalizer failed the two note cases and confirms that an existing noted receipt takes one ordinary re-prepare. Unnoted receipts preserve identity.

The delivery chair approved after the red-team primer and the architecture, security, QA and reality checks. Docs-contract was the rotating seat. The reviewers agreed that canonical unquoted task notes are bookkeeping and that task wording, malformed items, quoted lines, comments and fenced examples retain their prior treatment. Independent QA confirmed the reported result through the registered tools and passed the two existing AC deferral controls.

The integrated suite detected an old registry fingerprint for the revised `wf_mark_task` help. Independent review verified the exact source difference was confined to the help text. The repair refreshed one fixture value. All 27 registry checks passed after the repair, and the chair reapproved.

**Specs delivered:**

- **Preserve review receipts when task status notes change** (`25464-bug keep-task-status-notes-out-of-review-receipts`) — AC-1, AC-2, AC-3 and AC-4 completed. Key decisions: Normalize only trailing inline task notes with the existing grammar; Use normal re-prepare when a legacy receipt recorded the note as review input.

## Watchpoints

- Watchpoint: check exact receipt behavior at upgrade for existing plans with and without task notes.

## Finding Synthesis

<!-- wave:finding-synthesis begin -->
| Current finding | Disposition | Open block | Repair | Approval recheck |
| --- | --- | --- | --- | --- |
| task-help-registry-fingerprint | do_now | no | completed | code-reviewer, docs-contract-reviewer, council-delivery |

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
| security-reviewer | readiness | approved | security-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| security-reviewer | delivery | approved | security-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| operator-signoff | delivery | approved | operator authorized closure after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
<!-- wave:review-status end -->

- operator-signoff: <approved when operator confirms closure>

## Dependencies

- No external wave dependencies. Declare intra-wave dependencies with a `Depends On:` line containing full backticked spec IDs in each roster entry under `## Specs`.

## Review Checkpoints

### Current delivery assessment

2026-12-03: Intent outcome: established through the registered lifecycle tools. After a wave was approved, adding and then editing a task deferral note preserved the currently published receipt, the required lanes, and the ledger. Review and Close dry run succeeded. Rewording the task made both refuse with the stale-receipt diagnostic. The real 1.58.0 normalizer failed the two note cases and confirms that an existing noted receipt takes one ordinary re-prepare. Unnoted receipts preserve identity.

The delivery chair approved after the red-team primer and the architecture, security, QA and reality checks. Docs-contract was the rotating seat. The reviewers agreed that canonical unquoted task notes are bookkeeping and that task wording, malformed items, quoted lines, comments and fenced examples retain their prior treatment. Independent QA confirmed the reported result through the registered tools and passed the two existing AC deferral controls.

The integrated suite detected an old registry fingerprint for the revised `wf_mark_task` help. Independent review verified the exact source difference was confined to the help text. The repair refreshed one fixture value. All 27 registry checks passed after the repair, and the chair reapproved.

### Readiness assessment

2026-12-03: The council reviewed the adversarial primer and architecture, security, QA and reality observations, with docs-contract as the rotating seat. QA independently predicted and reproduced which edits change the old receipt. The approved plan preserves task wording, hides only canonical inline progress notes on valid task lines, and leaves the criterion delivery gate in place. The old noted-receipt case takes an ordinary re-prepare.

The coordinator owns normalization, tool help, the behavior contract and digest controls. The delegated implementer owns registered lifecycle tests. Independent reviews use separate contexts.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 24 | 281,934 |
| implement | 58 | 1,826,327 |
| review | 57 | 844,428 |
| **Total** | **139** | **2,952,689** |

<!-- wave:context-efficiency-state {"generation":140,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":58,"content_source_credit":1899515,"derived_artifact_credit":0,"direct_net":1826327,"estimated_tokens_saved":1826327,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":2241,"response_debit":75089,"source_credit_count":30,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":4142},"plan":{"calls":24,"content_source_credit":319789,"derived_artifact_credit":1594,"direct_net":281934,"estimated_tokens_saved":281934,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":4394,"response_debit":42098,"source_credit_count":19,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7043},"review":{"calls":57,"content_source_credit":938637,"derived_artifact_credit":2597,"direct_net":844428,"estimated_tokens_saved":844428,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":11132,"response_debit":92653,"source_credit_count":36,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":6979}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":139,"content_source_credit":3157941,"derived_artifact_credit":4191,"direct_net":2952689,"estimated_tokens_saved":2952689,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":17767,"response_debit":209840,"source_credit_count":85,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":18164},"wave_id":"25465 stable-task-progress-receipts"} -->
<!-- wave:context-efficiency end -->

## Estimated Exploration Avoided

<!-- wave:exploration-avoided begin -->

This is a bounded estimate from exact-match memory advisories. It is not added to measured Context Efficiency.

| Advisory surfaces | Citations | Records credited | Estimated tokens avoided |
| ---: | ---: | ---: | ---: |
| 16 | 0 | 12 | 5,700,252 |

estimated: a surfaced (or cited) advisory does not prove a re-exploration was avoided; this is grounded in the measured cost of the original exploration, scaled by a bounded exact-match attribution, and is NEVER summed into the measured Context Efficiency token total.

<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":12,"estimated_exploration_avoided":5700252,"surfaced_events":16} -->
<!-- wave:exploration-avoided end -->
