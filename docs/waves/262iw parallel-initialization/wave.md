# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-12-15
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `262iw parallel-initialization`
Title: Parallel Initialization

## Objective

Operators who deliberately choose background code indexing can do useful early work while retaining a reliable stop before code-dependent work and a truthful final status.

## Specs

Spec ID: `262e3-enh coordinate-opt-in-background-indexing`
Spec Status: `implemented`

## Participants

- Coordinator: Engineering
- Write-owning roles: Framework maintainer, test maintainer and technical writer
- Requested review lanes: qa-reviewer, docs-contract-reviewer, performance-reviewer
- Required review lanes: code-reviewer, qa-reviewer, docs-contract-reviewer, performance-reviewer

Completed At: 2026-12-15

## Wave Summary

Wave `262iw` (Parallel Initialization) delivered one spec: Coordinate opt-in code indexing across the install restart.

Intent outcome: achieved for the opt-in guidance. The larger fixture delivered docs 17.007 seconds earlier and verified all results 3.145 seconds later. The restart replay withheld dependent work on stale results. The underlying publication defect remains open.

All four delivery reviewers approved after two test repairs. QA confirmed the intent and all four required ACs. No deferrals. Guidance stops dependent work when an audit is clean but search is stale. The underlying publication defect remains open. Operator signoff is outstanding.

**Specs delivered:**

- **Coordinate opt-in code indexing across the install restart** (`262e3-enh coordinate-opt-in-background-indexing`) — AC-1, AC-2, AC-3 and AC-4 completed. Key decisions: Coordinate opt-in code indexing across the install restart.

## Watchpoints

- Watchpoint — Recheck readiness, freshness and actual search before claiming completion.

## Finding Synthesis

<!-- wave:finding-synthesis begin -->
| Current finding | Disposition | Open block | Repair | Approval recheck |
| --- | --- | --- | --- | --- |
| 262iw-contract | do_now | no | completed | code-reviewer, qa-reviewer, docs-contract-reviewer, performance-reviewer |
| 262iw-migration | do_now | no | completed | code-reviewer, qa-reviewer, docs-contract-reviewer, performance-reviewer |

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
| docs-contract-reviewer | readiness | approved | docs-contract-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| docs-contract-reviewer | delivery | approved | docs-contract-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| performance-reviewer | readiness | approved | performance-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| performance-reviewer | delivery | approved | performance-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| operator-signoff | delivery | approved | operator authorized closure after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
<!-- wave:review-status end -->

- operator-signoff: <approved when operator confirms closure>

## Dependencies

Use 261bt measurements. Implement after 262e2 writes to the same Phase 2 seed and tests. Preserve evidence freshness and all audit checks.

## Review Checkpoints

### Readiness

QA prediction — **262iw** — Prediction: A completed audit after restart masks stale code indexing, allowing premature discovery. Disproof: Edit source after indexing, complete the audit, then request an early code query. Discovery must stop until freshness is verified, without launching a duplicate build.

- **Benefit** — Earlier documentation access during background code indexing.
- **Uncertainty** — Slower overall completion and premature readiness claims.
- **Simpler alternative** — Retain foreground-only setup.
- **Reviewer question** — After restart, can every code-dependent operation reliably stop until the index is fresh and queryable?

The code, QA, documentation and performance reviewers and the rotating alternative seat approved all four required criteria. Code and QA held on missing replay timings until the full report and notebook were available. Both rechecked and approved. The edit control restricts overlap to independent reads.

Council — **262iw — APPROVE.** Prior hold resolved. Revised medians show documentation access 17.007 seconds earlier, code 3.155 seconds later and completion 3.145 seconds later. **QA:** Verify post-restart refusal under stale content, completed audits and held locks. **Control:** Require source-verified queries because `stale_paths=[]` masked stale results. Preserve foreground defaults, read-only overlap and duplicate-build prevention.

### Implementation checkpoint

The restart contract failed before the changes. All 64 install-log tests passed afterward. Independent read-only replay checked failure at 1.1, the note at 1.3, partial resume, early queries, a held lock, disagreement with source and missing code after a completed audit. No duplicate launch or false ready in those decisions. The [12 observations](../../reports/project-initialization-performance.md#raw-elapsed-seconds) reproduce earlier docs access by 17.007 s and later verification by 3.145 s for 500 tables. Keep foreground as default. This guidance does not repair stale publication. Combined framework suite passed 14,198 tests across 273 files with 17 skips. The receipt tolerated edits to the handoff and two reports.

### Current delivery assessment

2026-12-15: Intent outcome: achieved for the opt-in guidance. The larger fixture delivered docs 17.007 seconds earlier and verified all results 3.145 seconds later. The restart replay withheld dependent work on stale results. The underlying publication defect remains open.

All four delivery reviewers approved after two test repairs. QA confirmed the intent and all four required ACs. No deferrals. Guidance stops dependent work when an audit is clean but search is stale. The underlying publication defect remains open. Operator signoff is outstanding.

### Delivery review history

2026-12-15: Cycle 1 strengthened the restart and freshness assertions. Cycle 2 fixed a substring assertion that accepted asynchronous instead of synchronous migration. A run on the intermediate tests was interrupted before this second repair. Four fresh reviewers independently rejected both migration reversals, premature MCP calls and stale trust on 4718c05c. The coordinator ran all 64 install-log tests and checked 11 in-memory mutations across both waves. All were caught. No seed or runtime edits in review.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 29 | 14,348 |
| implement | 34 | 0 |
| review | 297 | 1,193,531 |
| **Total** | **360** | **1,207,879** |

<!-- wave:context-efficiency-state {"generation":375,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":34,"content_source_credit":95421,"derived_artifact_credit":0,"direct_net":-5950,"estimated_tokens_saved":0,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":963,"response_debit":104684,"source_credit_count":11,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":4276},"plan":{"calls":29,"content_source_credit":45775,"derived_artifact_credit":1683,"direct_net":14348,"estimated_tokens_saved":14348,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":4592,"response_debit":35784,"source_credit_count":14,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7266},"review":{"calls":297,"content_source_credit":4242402,"derived_artifact_credit":2429,"direct_net":1193531,"estimated_tokens_saved":1193531,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":25440,"response_debit":3033243,"source_credit_count":158,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7383}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":360,"content_source_credit":4383598,"derived_artifact_credit":4112,"direct_net":1201929,"estimated_tokens_saved":1207879,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":30995,"response_debit":3173711,"source_credit_count":183,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":18925},"wave_id":"262iw parallel-initialization"} -->
<!-- wave:context-efficiency end -->

## Estimated Exploration Avoided

<!-- wave:exploration-avoided begin -->

This is a bounded estimate from exact-match memory advisories. It is not added to measured Context Efficiency.

| Advisory surfaces | Citations | Records credited | Estimated tokens avoided |
| ---: | ---: | ---: | ---: |
| 20 | 0 | 8 | 17,522,704 |

estimated: a surfaced (or cited) advisory does not prove a re-exploration was avoided; this is grounded in the measured cost of the original exploration, scaled by a bounded exact-match attribution, and is NEVER summed into the measured Context Efficiency token total.

<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":8,"estimated_exploration_avoided":17522704,"surfaced_events":20} -->
<!-- wave:exploration-avoided end -->
