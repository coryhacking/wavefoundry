# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-12-15
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `262u0 installation-reliability`
Title: Installation reliability

## Objective

Installers can identify the last reported audit stage, receive a bounded result for server-controlled work and safely retry after restart or contention. Preserve the evidence required for each installation step.

## Specs

Spec ID: `260zx-enh bound-and-diagnose-install-audits`
Spec Status: `implemented`

## Participants

- Coordinator: Engineering
- Write-owning roles: Framework maintainer, test maintainer and technical writer
- Requested review lanes: code-reviewer, qa-reviewer, architecture-reviewer, docs-contract-reviewer, security-reviewer
- Required review lanes: code-reviewer, qa-reviewer, architecture-reviewer, docs-contract-reviewer, security-reviewer

Completed At: 2026-12-15

## Wave Summary

Wave `262u0` (Installation reliability) delivered one spec: Bound installation audits and show where they stall.

Intent outcome: achieved. Registered calls reported stages, terminated stalled workers and rejected stale logs. The two-process test confirmed bounded contention and retry. Native Windows and the reported host stall remain unverified.

**Specs delivered:**

- **Bound installation audits and show where they stall** (`260zx-enh bound-and-diagnose-install-audits`) — AC-1, AC-2, AC-3 and AC-4 completed. Key decisions: Pair stage evidence with a fixed deadline and bounded cleanup; Test contention before adding locking.

## Watchpoints

- Watchpoint — The 30-minute incident has no confirmed cause. Check cancellation and late results through registered MCP calls. Do not turn the provisional timeout into a host guarantee.

## Finding Synthesis

<!-- wave:finding-synthesis begin -->
| Current finding | Disposition | Open block | Repair | Approval recheck |
| --- | --- | --- | --- | --- |
| 262u0-startup | do_now | no | completed | qa-reviewer, code-reviewer, architecture-reviewer, docs-contract-reviewer, security-reviewer |
| 262u0-terminal | do_now | no | completed | qa-reviewer, code-reviewer, architecture-reviewer, docs-contract-reviewer, security-reviewer |

*Machine review state — 2 findings; current: do_now 2, maybe_later 0, dont_do_later 0, not_issue 0*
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

No prerequisite wave. Keep setup recovery and Windows command selection in 25hio. Share timings with performance study 262ty without waiting for that work.

## Review Checkpoints

### Current delivery assessment

2026-12-15: Intent outcome: achieved. Registered calls reported stages, terminated stalled workers and rejected stale logs. The two-process test confirmed bounded contention and retry. Native Windows and the reported host stall remain unverified.

### Honest assessments

2026-12-15 — Implementation had missed cancellation windows. Delivery review initially corrected intent to partial. The first repair separated cleanup from the work deadline. The second made an accepted verdict stable through late cancellation. The third closed the window before the launcher returns its handle. Independent reviewers verified both findings and all four required criteria. The original incident and native Windows behavior remain unverified.

### Close reconciliation

The full adversarial primer challenged the timing and cancellation boundaries. Code, QA, architecture, security and docs-contract reviewers initially withheld approval. The rotating best-alternative seat recommended a revocable startup handshake. The first repair covered the launcher but missed the OS spawn interval. The chair held delivery until an independent test proved cancellation closed a private pipe before worker execution. Removing that check left a live child. After repairs at 994c5491 all five specialists and the council chair approved. The contract now states exactly when notification and trace waits can be interrupted. No deferrals. The new cancellation tests preserve the lesson that ownership must precede permission to work. The operator requested closure on 2026-12-15.

### History

2026-12-15 — QA prediction before the full primer

**262u0 (260zx)** — Stall a tokenless phase-one audit before lint. Predict durable stage evidence and timeout within the overall cleanup-inclusive deadline. Missing evidence, deadline overrun or subsequent install-state advancement disproves this.

Full readiness council after independent specialist checks and alternatives review

**262u0 (260zx) — APPROVE.** Intent fit establishes. Unanimous final reviewer agreement. The 2,900-document audit took 13.252s, alongside healthy field timings of 24–31s, resolving the primer’s HOLD. Retain the provisional 370s bound. Reject caller-only timeouts and heartbeat-only recovery. Require descendant termination, same-root serialization and safe retry. Windows and phase-two timing remain unverified. Pre-dispatch transport stalls remain outside scope.

2026-12-15 — Advisory product-owner review confirmed the admission scope. The objective now limits timing guarantees to server-controlled work. Check the proposed margin against large repositories before readiness.

Planned only. Prepare must confirm review lanes, scope and readiness. Delivery requires the admitted criteria, independent checks and an updated operator guide. The operator retains closure authority.

## Progress Log

2026-12-15 — Registered audits now supervise a per-project worker from dispatch, record bounded local stage evidence and stop the process tree on cancellation or timeout. Two unmodified servers originally completed in about 15 seconds each. With supervision, a contender returned audit_busy in 0.51 seconds while the owner completed in 13.63 seconds. All 103 focused audit, install-log, baseline and registry checks passed, including cancellation with stalled diagnostics. Native Windows, the field host transport and the cause of the original stall remain unverified.

2026-12-15 — The supervisor lives in `scripts/install_audit.py`. Reload now refreshes it. The standard exception renderer wraps the asynchronous adapter. Refreshing the generated Claude pre-edit hook updated only the extension source digest. The shared framework run passed with 14,190 tests across 273 files and 17 skips. The receipt hash begins with `6f06d684c0a0`. Delivery review remains pending.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 39 | 87,098 |
| implement | 124 | 299,859 |
| review | 309 | 0 |
| **Total** | **472** | **386,957** |

<!-- wave:context-efficiency-state {"generation":502,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":124,"content_source_credit":2234907,"derived_artifact_credit":0,"direct_net":299859,"estimated_tokens_saved":299859,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":3467,"response_debit":1936029,"source_credit_count":35,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":4448},"plan":{"calls":39,"content_source_credit":151112,"derived_artifact_credit":1610,"direct_net":87098,"estimated_tokens_saved":87098,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":5696,"response_debit":67194,"source_credit_count":28,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7266},"review":{"calls":309,"content_source_credit":5074894,"derived_artifact_credit":3116,"direct_net":-618935,"estimated_tokens_saved":0,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":59239,"response_debit":5645089,"source_credit_count":148,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7383}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":472,"content_source_credit":7460913,"derived_artifact_credit":4726,"direct_net":-231978,"estimated_tokens_saved":386957,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":68402,"response_debit":7648312,"source_credit_count":211,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":19097},"wave_id":"262u0 installation-reliability"} -->
<!-- wave:context-efficiency end -->

## Estimated Exploration Avoided

<!-- wave:exploration-avoided begin -->

This is a bounded estimate from exact-match memory advisories. It is not added to measured Context Efficiency.

| Advisory surfaces | Citations | Records credited | Estimated tokens avoided |
| ---: | ---: | ---: | ---: |
| 53 | 0 | 17 | 28,419,987 |

estimated: a surfaced (or cited) advisory does not prove a re-exploration was avoided; this is grounded in the measured cost of the original exploration, scaled by a bounded exact-match attribution, and is NEVER summed into the measured Context Efficiency token total.

<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":17,"estimated_exploration_avoided":28419987,"surfaced_events":53} -->
<!-- wave:exploration-avoided end -->
