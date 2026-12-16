# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-12-15
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `262tz sql-indexing-resilience`
Title: SQL indexing resilience

## Objective

Maintainers can index deeply nested SQL predicates without losing table relationships. If traversal cannot complete, setup identifies the affected file and preserves the last valid graph.

## Specs

Spec ID: `260zw-bug index-deep-sql-expressions`
Spec Status: `implemented`

## Participants

- Coordinator: Engineering
- Write-owning roles: Framework maintainer, test maintainer and technical writer
- Requested review lanes: code-reviewer, qa-reviewer, architecture-reviewer, docs-contract-reviewer
- Required review lanes: code-reviewer, qa-reviewer, architecture-reviewer, docs-contract-reviewer

Completed At: 2026-12-15

## Wave Summary

Wave `262tz` (SQL indexing resilience) delivered one spec: Index deeply nested SQL without losing references.

Intent outcome: achieved. The setup fault test preserved the last graph and retried unchanged inputs. Exact relationships survived 1,200 predicates and nested subqueries. The downstream corpus remains untested.

**Specs delivered:**

- **Index deeply nested SQL without losing references** (`260zw-bug index-deep-sql-expressions`) — AC-1, AC-2, AC-3 and AC-4 completed. Key decisions: Use an explicit traversal stack carrying SQL context; Fail publication when extraction cannot recover.

## Watchpoints

- Watchpoint — Check grammar availability before diagnosing traversal. Do not hide failed inputs behind successful empty graph artifacts.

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

No prerequisite wave. Coordinate shared graph tests with planned 25dol. The current grammar reproduces the crash independently.

## Review Checkpoints

### Current delivery assessment

2026-12-15: Intent outcome: achieved. The setup fault test preserved the last graph and retried unchanged inputs. Exact relationships survived 1,200 predicates and nested subqueries. The downstream corpus remains untested.

### Honest assessments

2026-12-15 — Implementation initially missed a child-access error that could publish empty results. Fault injection now reaches that access and verifies preservation and retry. Independent delivery review found no further blockers. Field SQL and dialect coverage remain open.

### Close reconciliation

The code, QA, architecture and docs-contract reviewers approved delivery on 746ec3ed. QA confirmed all four required criteria. The SQL guide matches the explicit stack, sanitized error and retry behavior. The review mutation that removed the innermost read lost the leaf. A depth cap lost 478 references. No criteria were deferred. The regression tests preserve the main lesson that a graph-only retry must evaluate changed graph inputs independently of embedding state. The operator requested closure on 2026-12-15.

### History

2026-12-15 — QA prediction before the full primer

**262tz (260zw)** — Index a file containing 1,200 chained AND predicates reading `orders`. Predict the same read edge as the short control without changing Python’s recursion limit. A missing edge or `RecursionError` disproves this.

Full readiness council after independent specialist checks and alternatives review

**262tz (260zw) — APPROVE.** Intent fit establishes. Unanimous reviewer agreement. The 1,200-predicate and nested-subquery reproductions justify iterative traversal across both expression and statement dispatch. Reject recursion-limit increases, dropped edges and partial publication. Verify ordered relationships, CTE suppression and unchanged-input retry against a clean build.

2026-12-15 — Advisory product-owner review confirmed the scope covers the crash, accurate relationships and safe recovery. Grammar provisioning remains separate.

Planned only. Prepare must confirm review lanes, scope and readiness. Delivery requires the admitted criteria, independent checks and an updated operator guide. The operator retains closure authority.

## Progress Log

2026-12-15 — Replaced recursive descent and fixed the graph-only incremental path after the fault probe exposed an incorrect up-to-date result. Existing successful artifacts keep the same semantics and version. All 77 SQL, graph-only and publication tests passed. The mixed-file setup test failed safely, retained the prior graph and released the lock. Retrying unchanged inputs matched a clean graph. Field data remains untested.

2026-12-15 — A child-access fault exposed silent data loss. The repaired setup test now fails safely at that boundary and verifies unchanged-input recovery. The shared framework run passed with 14,190 tests across 273 files and 17 skips. The receipt hash begins with `6f06d684c0a0`. Delivery review remains pending.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 256 | 0 |
| implement | 91 | 0 |
| review | 15 | 225,272 |
| **Total** | **362** | **225,272** |

<!-- wave:context-efficiency-state {"generation":142,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":91,"content_source_credit":1186343,"derived_artifact_credit":0,"direct_net":-94864,"estimated_tokens_saved":0,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":2347,"response_debit":1283264,"source_credit_count":24,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":4404},"plan":{"calls":256,"content_source_credit":3339680,"derived_artifact_credit":6903,"direct_net":-453879,"estimated_tokens_saved":0,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":13390,"response_debit":3794338,"source_credit_count":137,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7266},"review":{"calls":15,"content_source_credit":262433,"derived_artifact_credit":0,"direct_net":225272,"estimated_tokens_saved":225272,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":359,"response_debit":44185,"source_credit_count":8,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7383}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":362,"content_source_credit":4788456,"derived_artifact_credit":6903,"direct_net":-323471,"estimated_tokens_saved":225272,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":16096,"response_debit":5121787,"source_credit_count":169,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":19053},"wave_id":"262tz sql-indexing-resilience"} -->
<!-- wave:context-efficiency end -->

## Estimated Exploration Avoided

<!-- wave:exploration-avoided begin -->

This is a bounded estimate from exact-match memory advisories. It is not added to measured Context Efficiency.

| Advisory surfaces | Citations | Records credited | Estimated tokens avoided |
| ---: | ---: | ---: | ---: |
| 8 | 0 | 5 | 3,568,693 |

estimated: a surfaced (or cited) advisory does not prove a re-exploration was avoided; this is grounded in the measured cost of the original exploration, scaled by a bounded exact-match attribution, and is NEVER summed into the measured Context Efficiency token total.

<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":5,"estimated_exploration_avoided":3568693,"surfaced_events":8} -->
<!-- wave:exploration-avoided end -->
