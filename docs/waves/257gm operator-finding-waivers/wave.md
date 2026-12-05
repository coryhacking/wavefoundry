# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-12-05
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `257gm operator-finding-waivers`
Title: Operator Finding Waivers

## Objective

Operators can record a bounded risk decision for a named blocking finding. Review and Close show the decision and any required delivery verification while preserving their other gates.

## Specs

Spec ID: `257gl-enh operator-waivers-for-blocking-findings`
Previous Spec Status: `review`
Spec Status: `complete`

## Participants

- Coordinator: wave-coordinator
- Write-owning roles: software-engineer
- Requested review lanes: architecture-reviewer, code-reviewer, docs-contract-reviewer, qa-reviewer, security-reviewer
- Required review lanes: code-reviewer, qa-reviewer, architecture-reviewer, docs-contract-reviewer, security-reviewer

Completed At: 2026-12-05

## Wave Summary

Wave `257gm` (Operator Finding Waivers) delivered one spec: Operator waivers for blocking findings.

Intent outcome: demonstrated in a local lifecycle fixture. A named waiver advances a wave with still-valid readiness approvals. The ledger retains the risk decision, Review and Close show it, and a promised delivery check remains open until independent evidence settles it. The released 1.59.0 reader accepted a legacy-form security waiver and rejected both ordinary waiver forms. Downstream deployment and operator time savings remain unmeasured.

**Specs delivered:**

- **Operator waivers for blocking findings** (`257gl-enh operator-waivers-for-blocking-findings`) — AC-1, AC-2, AC-3 and AC-4 completed. Key decisions: Extend the typed operator-waiver path and reuse the existing repair and reverification process for an explicitly owed delivery check; Bind a new ordinary waiver to the reviewed synthesis head.

## Watchpoints

- Compatibility watchpoint. Validate downgrade behavior with the released reader and preserve explicit operator authority.

## Finding Synthesis

<!-- wave:finding-synthesis begin -->
| Current finding | Disposition | Open block | Repair | Approval recheck |
| --- | --- | --- | --- | --- |
| waiver-convergence-checkpoint-omitted | do_now | no | completed | architecture-reviewer |
| waiver-followup-before-activation | do_now | no | completed | security-reviewer |
| waiver-original-lane-missing-from-hold | do_now | no | completed | security-reviewer |
| waiver-partial-reverification-ineligible | do_now | no | completed | qa-reviewer |
| waiver-rejection-does-not-prove-repair | do_now | no | completed | security-reviewer |
| waiver-replay-loses-delivery-phase | do_now | no | completed | architecture-reviewer |
| waiver-retry-docs-phase | do_now | no | completed | docs-contract-reviewer |

*Machine review state — 7 findings; current: do_now 7, maybe_later 0, dont_do_later 0, not_issue 0*
<!-- wave:finding-synthesis end -->

## Review Evidence

<!-- wave:review-status begin -->
| Signoff | Phase | State | Why | Next action |
| --- | --- | --- | --- | --- |
| council-readiness | readiness | approved | council-chair approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| council-delivery | delivery | approved | council-chair approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| code-reviewer | readiness | approved | code-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking); known-bad control not applicable: Inspected plan scope and fixed-state source dependencies; no lane-specific mutation run during readiness. | none |
| code-reviewer | delivery | approved | code-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| qa-reviewer | readiness | approved | qa-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| qa-reviewer | delivery | approved | qa-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| architecture-reviewer | readiness | approved | architecture-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking); known-bad control not applicable: Inspected plan scope and fixed-state source dependencies; no lane-specific mutation run during readiness. | none |
| architecture-reviewer | delivery | approved | architecture-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| docs-contract-reviewer | readiness | approved | docs-contract-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking); known-bad control not applicable: Inspected plan scope and fixed-state source dependencies; no lane-specific mutation run during readiness. | none |
| docs-contract-reviewer | delivery | approved | docs-contract-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| security-reviewer | readiness | approved | security-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| security-reviewer | delivery | approved | security-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| operator-signoff | delivery | approved | operator authorized closure after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
<!-- wave:review-status end -->

- operator-signoff: <approved when operator confirms closure>

## Dependencies

- No external wave dependencies. Declare intra-wave dependencies with a `Depends On:` line containing full backticked spec IDs in each roster entry under `## Specs`.

## Review Checkpoints

- 2026-12-05: Product-owner direction is the requested named waiver and acceptance of the prior assessment for implementation.
- 2026-12-05: Plan walkthrough. A reviewer records a blocker, the operator names the bounded exception, and the ledger keeps both facts. The decisive check is a waiver that unblocks Prepare while an explicitly owed verification still blocks delivery.
- 2026-12-05: Plan review. The QA reviewer predicted before the primer that a second head might hide the obligation. The red-team primer independently identified that a waiver can end an existing repair cycle for its finding. The spec requires a delivery launch, the post-waiver repair anchor, its original unresolved lanes and a linked independent result. The prior repair cycle and late approvals cannot settle that check.
- 2026-12-05: Security readiness reproduced a waiver preview whose pending head was replaced before create in the same cycle. The plan now binds ordinary requests to the head that the operator inspected and treats an identical committed retry as replay. Existing security callers may omit the binding.
- 2026-12-05: Review scope. The ledger projection owns the phase-correct delivery action, including the lanes remaining at waiver time. The guide edits cover seed 209, seed 215, the shipped Prepare prompt and its self-hosted counterpart, plus the contributing review guide. These guides direct the agent to the existing Review continuation and share the same consent and compatibility rules.
- 2026-12-05: Readiness approved by QA, code, architecture, security, docs-contract and council. The exact-head decision is bound to the published receipt. Prepare and implementation activation passed before source edits.

### Current delivery assessment

2026-12-05: Intent outcome: demonstrated in a local lifecycle fixture. A named waiver advances a wave with still-valid readiness approvals. The ledger retains the risk decision, Review and Close show it, and a promised delivery check remains open until independent evidence settles it. The released 1.59.0 reader accepted a legacy-form security waiver and rejected both ordinary waiver forms. Downstream deployment and operator time savings remain unmeasured.

### Delivery review history

- 2026-12-05: Independent reviewers reproduced a planned-wave launch, an omitted lane hold, disproportionate repair recorded as proof, a missing cycle-two checkpoint, the wrong continuation on replay, and refusal of a partially reverified finding that still blocked a lane. The typed ledger records the six findings and their repair starts. The repair uses the stored event phase for exact retries, the original lane scope for owed checks, and the same convergence writer as ordinary reverification.
- 2026-12-05: Review offers waiver choices separately from routine repair and approval actions. The coordinator presents the current head and terms for the operator's explicit decision. A moved head needs renewed direction. An optional follow-up opens in delivery, where the original outstanding lanes verify the result before affected approvals and Close can count it.
- 2026-12-05: The docs-contract lane corrected three descriptions of replay, optional verification and readiness timing. Its focused rendering and lifecycle checks passed. QA removed each replay-phase mapping in memory and both known-bad directions failed the public test. All seven typed delivery findings are independently reverified. The five specialist signoffs and council-delivery verdict are current for the reviewed source and guide fingerprint `2d5308980331f8a24336ed998177a6d2e7da32bfee5fcbd5fe674145d0135e0d`.
- 2026-12-05: The full framework suite passed across 264 test files with 13,788 tests and 17 skips. The green receipt matches framework input hash `1149aa5be25cdbeb3ed6a67b614861eef8169b82cd9431d995fdf026e8e78b3f`. The completed run allowed loopback connections for local integration fixtures.
- 2026-12-05: Close retrospective. A change to the current head can alter the operator's decision even within one repair cycle. Exact retries recover the original phase from stored evidence. The MCP contract and public regression tests retain both rules. The memory preview's fragile-file candidate attributed the lifecycle repairs to the test file, which was the evidence location. No new memory was selected.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 265 | 1,735,757 |
| implement | 59 | 928,304 |
| review | 79 | 1,690,901 |
| **Total** | **403** | **4,354,962** |

<!-- wave:context-efficiency-state {"generation":170,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":59,"content_source_credit":572323,"derived_artifact_credit":0,"direct_net":928304,"estimated_tokens_saved":928304,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":2016,"response_debit":103895,"source_credit_count":25,"source_credit_drop_count":0,"structural_source_credit":457568,"workflow_prompt_credit":4324},"plan":{"calls":265,"content_source_credit":1960500,"derived_artifact_credit":3434,"direct_net":1735757,"estimated_tokens_saved":1735757,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":15359,"response_debit":630159,"source_credit_count":108,"source_credit_drop_count":0,"structural_source_credit":410164,"workflow_prompt_credit":7177},"review":{"calls":79,"content_source_credit":1807016,"derived_artifact_credit":1831,"direct_net":1690901,"estimated_tokens_saved":1690901,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":25988,"response_debit":237765,"source_credit_count":80,"source_credit_drop_count":0,"structural_source_credit":138828,"workflow_prompt_credit":6979}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":403,"content_source_credit":4339839,"derived_artifact_credit":5265,"direct_net":4354962,"estimated_tokens_saved":4354962,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":43363,"response_debit":971819,"source_credit_count":213,"source_credit_drop_count":0,"structural_source_credit":1006560,"workflow_prompt_credit":18480},"wave_id":"257gm operator-finding-waivers"} -->
<!-- wave:context-efficiency end -->

## Estimated Exploration Avoided

<!-- wave:exploration-avoided begin -->

This is a bounded estimate from exact-match memory advisories. It is not added to measured Context Efficiency.

| Advisory surfaces | Citations | Records credited | Estimated tokens avoided |
| ---: | ---: | ---: | ---: |
| 8 | 0 | 8 | 7,239,835 |

estimated: a surfaced (or cited) advisory does not prove a re-exploration was avoided; this is grounded in the measured cost of the original exploration, scaled by a bounded exact-match attribution, and is NEVER summed into the measured Context Efficiency token total.

<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":8,"estimated_exploration_avoided":7239835,"surfaced_events":8} -->
<!-- wave:exploration-avoided end -->
