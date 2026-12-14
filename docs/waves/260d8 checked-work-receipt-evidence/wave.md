# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-12-13
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `260d8 checked-work-receipt-evidence`
Title: Checked Work Receipt Evidence

## Objective

Operators can report a verified prior framework result without implying a new run. Unsupported receipt details and reruns still trigger the quiet check.

## Specs

Spec ID: `260d7-enh verified-framework-receipt-claims`
Spec Status: `implemented`

## Participants

- Coordinator: Codex
- Write-owning roles: implementer
- Requested review lanes: docs-contract-reviewer
- Required review lanes: code-reviewer, qa-reviewer, docs-contract-reviewer

Completed At: 2026-12-13

## Wave Summary

Wave `260d8` (Checked Work Receipt Evidence) delivered one spec: Distinguish proven framework receipts from new test runs.

Intent outcome: Achieved for the documented report forms on both synthetic host paths. ReceiptTests and the 25ymx response replay distinguish historical verification from execution. The framework suite and docs validation passed on macOS. Field precision remains unmeasured.

**Specs delivered:**

- **Distinguish proven framework receipts from new test runs** (`260d7-enh verified-framework-receipt-claims`) — AC-1, AC-2, AC-3 and AC-4 completed. Key decisions: Reason; Operator requested receipt awareness. Planner assumes the caller can expose a direct result. If projections hide it, keep asking and document the direct form. Re-reading the cache cannot prove the agent verified it. Treating it as a run would hide invented reruns.

## Watchpoints

- Watchpoint — Keep receipt proof turn-local and avoid interpreting arbitrary wrappers.

## Finding Synthesis

<!-- wave:finding-synthesis begin -->
| Current finding | Disposition | Open block | Repair | Approval recheck |
| --- | --- | --- | --- | --- |
| 260d8-duplicate-result | do_now | no | completed | code-reviewer, qa-reviewer |
| 260d8-pending-id | do_now | no | completed | qa-reviewer, docs-contract-reviewer, code-reviewer |
| 260d8-unsupported-count | do_now | no | completed | qa-reviewer, docs-contract-reviewer, code-reviewer |

*Machine review state — 3 findings; current: do_now 3, maybe_later 0, dont_do_later 0, not_issue 0*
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
| docs-contract-reviewer | readiness | approved | docs-contract-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| docs-contract-reviewer | delivery | approved | docs-contract-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| operator-signoff | delivery | approved | operator authorized closure after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
<!-- wave:review-status end -->

- operator-signoff: <approved when operator confirms closure>

## Dependencies

- No external wave dependencies. Declare intra-wave dependencies with a `Depends On:` line containing full backticked spec IDs in each roster entry under `## Specs`.

## Review Checkpoints

### Current delivery assessment

2026-12-13: Intent outcome: Achieved for the documented report forms on both synthetic host paths. ReceiptTests and the 25ymx response replay distinguish historical verification from execution. The framework suite and docs validation passed on macOS. Field precision remains unmeasured.

### Delivery review

Code, QA and docs-contract reviewers withheld delivery for ambiguous proof and unsupported counts. Fresh verification also caught simultaneous calls using one ID. Each repair has independent verification in the ledger. QA confirmed all four ACs remain required. No scope or contract changes.

### Honest assessments

- 2026-12-13 · Implementation · The initial 25ymx replay and suite covered the documented forms. Review exposed missing duplicate-ID and adjacent-count controls. Preserve the distinction between an accurate receipt and actual execution.
- 2026-12-13 · Delivery review · Initially partial. The first fixes missed two pending calls sharing one ID and additional count forms. The next pass cleared the three findings on both host fixtures. Field effectiveness remains unknown.

- 2026-12-13 · Delivery review · Complete for the supported forms. All three reviewers approved after independent verification. The full macOS suite passed with 17 skips. No repairs remain. Direct structured results are required on Codex. Operator signoff is pending.

- 2026-12-13 · Whole-wave close · No further gaps surfaced. The preview confirmed current framework evidence and the operator approved the repaired scope. Live precision and behavior on other platforms remain unverified.

### Closure and retrospective

The work folder contains only an uncited review-policy receipt copy. The ledger retains the decisions. No extra wave files need disposition. The memory preview proposed no new candidates. ReceiptTests now cover both ways one ID can become ambiguous and the common count formats that bypassed the first fix. The platform mapping explains how to preserve direct results without repeating closure.

### Readiness

The operator requested the change after the 25ymx correction. The chair used a full primer for evidence attribution. QA predicted that a stale second preview must defeat earlier proof. The reviewers approved with mixed-claim and supersession controls. The primer accompanied most seat briefs, limiting independence of their preliminary impressions.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 140 | 0 |
| implement | 86 | 512,615 |
| review | 173 | 0 |
| **Total** | **399** | **512,615** |

<!-- wave:context-efficiency-state {"generation":280,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":86,"content_source_credit":1113122,"derived_artifact_credit":0,"direct_net":512615,"estimated_tokens_saved":512615,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":3116,"response_debit":601599,"source_credit_count":33,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":4208},"plan":{"calls":140,"content_source_credit":337448,"derived_artifact_credit":1765,"direct_net":-1054593,"estimated_tokens_saved":0,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":14174,"response_debit":1386898,"source_credit_count":47,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7266},"review":{"calls":173,"content_source_credit":1066758,"derived_artifact_credit":1845,"direct_net":-248140,"estimated_tokens_saved":0,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":28552,"response_debit":1295574,"source_credit_count":62,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7383}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":399,"content_source_credit":2517328,"derived_artifact_credit":3610,"direct_net":-790118,"estimated_tokens_saved":512615,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":45842,"response_debit":3284071,"source_credit_count":142,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":18857},"wave_id":"260d8 checked-work-receipt-evidence"} -->
<!-- wave:context-efficiency end -->

## Estimated Exploration Avoided

<!-- wave:exploration-avoided begin -->

This is a bounded estimate from exact-match memory advisories. It is not added to measured Context Efficiency.

| Advisory surfaces | Citations | Records credited | Estimated tokens avoided |
| ---: | ---: | ---: | ---: |
| 3 | 0 | 2 | 2,636,098 |

estimated: a surfaced (or cited) advisory does not prove a re-exploration was avoided; this is grounded in the measured cost of the original exploration, scaled by a bounded exact-match attribution, and is NEVER summed into the measured Context Efficiency token total.

<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":2,"estimated_exploration_avoided":2636098,"surfaced_events":3} -->
<!-- wave:exploration-avoided end -->
