# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-12-04
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `25466 visual-explanations-in-reviews`
Title: Visual Explanations In Reviews

## Objective

Maintainers can understand a proposed change during plan review and trace the delivered behavior during implementation review. Both walkthroughs work inline in a terminal.

## Specs

Spec ID: `25467-enh explain-plans-and-implementation-during-review`
Spec Status: `implemented`

## Participants

- Coordinator: Engineering
- Write-owning roles: Implementer
- Requested review lanes: qa-reviewer, docs-contract-reviewer
- Required review lanes: code-reviewer, qa-reviewer, architecture-reviewer, docs-contract-reviewer

Completed At: 2026-12-04

## Wave Summary

Wave `25466` (Visual Explanations In Reviews) delivered one spec: Explain the Plan and Implementation During Review.

Intent outcome: the shipped routes now give a phase-appropriate terminal walkthrough at readiness and delivery. The rendered prompt tests and [rehearsal](evidence/rehearsal.md) distinguish a plan's proposed outcome and disconfirming check from the delivered path and observed evidence. The standalone browser comparison uses those same facts. Live model behavior in a newly installed agent host remains unverified.

Keep [evidence/rehearsal.md](evidence/rehearsal.md) because it records the customized-prompt merge, terminal walkthrough, and browser fixture checks. Memory review proposed no candidates. The repaired prompts and their regression tests carry the lessons about conditional batch continuation and the separate upgrade backfill.

**Specs delivered:**

- **Explain the Plan and Implementation During Review** (`25467-enh explain-plans-and-implementation-during-review`) — AC-1, AC-2, AC-3 and AC-4 completed. Key decisions: Reuse Explain with a planning and a delivery mode.

## Watchpoints

- Watchpoint: keep the operator walkthrough out of the independent readiness prediction.
- Watchpoint: keep terminal text sufficient when a browser is unavailable.

## Finding Synthesis

<!-- wave:finding-synthesis begin -->
| Current finding | Disposition | Open block | Repair | Approval recheck |
| --- | --- | --- | --- | --- |
| batch-pause-needs-explicit-scope | do_now | no | completed | code-reviewer, qa-reviewer, docs-contract-reviewer |
| preserve-existing-diagram-backfill | do_now | no | completed | code-reviewer, qa-reviewer, docs-contract-reviewer |

*Machine review state — 2 findings; current: do_now 2, maybe_later 0, dont_do_later 0, not_issue 0*
<!-- wave:finding-synthesis end -->

## Review Evidence

<!-- wave:review-status begin -->
| Signoff | Phase | State | Why | Next action |
| --- | --- | --- | --- | --- |
| council-readiness | readiness | approved | council-chair approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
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

2026-12-04 readiness prediction. The assigned QA reviewer expected a labeled terminal path in Prepare, scoped to the proposal, with a planned expected result and failure check. Delivery should name an executed result and its limit. An authorized two-wave batch should proceed without an answer to an optional offer. The reviewer gave this prediction from the spec before receiving the primer.

Readiness used a standard primer because the change affects cross-host review guidance and introduces optional standalone browser presentation. The source reviews and temporary render controls found obsolete wait instructions in public and internal routes and proved that the missing-only renderer can preserve stale customized prompts. The final rehearsal covers four customized prompts and a byte-stable retry. One worker performed separate security and reality-checker passes because the host reached its thread limit.

### Current delivery assessment

2026-12-04: Intent outcome: the shipped routes now give a phase-appropriate terminal walkthrough at readiness and delivery. The rendered prompt tests and [rehearsal](evidence/rehearsal.md) distinguish a plan's proposed outcome and disconfirming check from the delivered path and observed evidence. The standalone browser comparison uses those same facts. Live model behavior in a newly installed agent host remains unverified.

Keep [evidence/rehearsal.md](evidence/rehearsal.md) because it records the customized-prompt merge, terminal walkthrough, and browser fixture checks. Memory review proposed no candidates. The repaired prompts and their regression tests carry the lessons about conditional batch continuation and the separate upgrade backfill.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 155 | 1,481,485 |
| implement | 102 | 526,659 |
| review | 213 | 1,646,228 |
| **Total** | **470** | **3,654,372** |

<!-- wave:context-efficiency-state {"generation":258,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":102,"content_source_credit":758491,"derived_artifact_credit":1047,"direct_net":526659,"estimated_tokens_saved":526659,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":3260,"response_debit":233947,"source_credit_count":55,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":4328},"plan":{"calls":155,"content_source_credit":2231735,"derived_artifact_credit":2862,"direct_net":1481485,"estimated_tokens_saved":1481485,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":8690,"response_debit":751465,"source_credit_count":118,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7043},"review":{"calls":213,"content_source_credit":2453542,"derived_artifact_credit":1466,"direct_net":1646228,"estimated_tokens_saved":1646228,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":19488,"response_debit":796271,"source_credit_count":127,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":6979}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":470,"content_source_credit":5443768,"derived_artifact_credit":5375,"direct_net":3654372,"estimated_tokens_saved":3654372,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":31438,"response_debit":1781683,"source_credit_count":300,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":18350},"wave_id":"25466 visual-explanations-in-reviews"} -->
<!-- wave:context-efficiency end -->

## Estimated Exploration Avoided

<!-- wave:exploration-avoided begin -->

This is a bounded estimate from exact-match memory advisories. It is not added to measured Context Efficiency.

| Advisory surfaces | Citations | Records credited | Estimated tokens avoided |
| ---: | ---: | ---: | ---: |
| 15 | 0 | 6 | 18,599,263 |

estimated: a surfaced (or cited) advisory does not prove a re-exploration was avoided; this is grounded in the measured cost of the original exploration, scaled by a bounded exact-match attribution, and is NEVER summed into the measured Context Efficiency token total.

<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":6,"estimated_exploration_avoided":18599263,"surfaced_events":15} -->
<!-- wave:exploration-avoided end -->
