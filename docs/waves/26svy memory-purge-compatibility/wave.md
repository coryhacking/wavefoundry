# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-12-23
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `26svy memory-purge-compatibility`
Title: Memory Purge Compatibility

## Objective

Downstream memory tools get a consistent unreadable-history error on supported Python versions when metadata access fails. Missing history remains safe to initialize.

## Specs

Spec ID: `26sjk-bug purge-metadata-permission-errors`
Spec Status: `implemented`

## Participants

- Coordinator: Wave Coordinator
- Write-owning roles: Engineering and QA
- Requested review lanes: code-reviewer, qa-reviewer, security-reviewer
- Required review lanes: code-reviewer, qa-reviewer, security-reviewer

Completed At: 2026-12-23

## Wave Summary

Wave `26svy memory-purge-compatibility` (Memory Purge Compatibility) delivered one spec: Report denied purge metadata consistently across Python versions.

Intent outcome: Achieved for 26sjk and the wave objective on macOS with Python 3.11 through 3.14. Denied metadata preserved the OS cause, prevented writes and left history intact. Missing history, round trips and dangling links behaved as required. The default suite passed with 44 skips. Windows and Linux were not run natively.

- QA independently confirmed both required criteria and the objective. Code, QA and security reviewers approved the same patch against 49c136b8. Restoring the old helper in memory broke the two focused tests on 3.11–3.13 and the new test on 3.14. No mutant survived.
- Docs-contract review: not applicable. This patch restores an existing internal error contract without changing documentation policy or public commands.
- Retrospective. On Python 3.14 the original test passed even though an injected parent denial could return empty history and allow writes. The new test checks both write operations. The memory proposal preview returned no candidates. The test and helper already capture the lesson.

**Specs delivered:**

- **Report denied purge metadata consistently across Python versions** (`26sjk-bug purge-metadata-permission-errors`) — AC-1 and AC-2 completed. Key decisions: Check link metadata explicitly under error handling.

## Watchpoints

- Watchpoint — preserve link rejection and root containment. Never interpret permission denial as missing history.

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
| security-reviewer | readiness | approved | security-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| security-reviewer | delivery | approved | security-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| operator-signoff | delivery | approved | operator authorized closure after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
<!-- wave:review-status end -->

- operator-signoff: <approved when operator confirms closure>

## Dependencies

- No external wave dependencies. Declare intra-wave dependencies with a `Depends On:` line containing full backticked spec IDs in each roster entry under `## Specs`.

## Review Checkpoints

### Current delivery assessment

2026-12-23: Intent outcome: Achieved for 26sjk and the wave objective on macOS with Python 3.11 through 3.14. Denied metadata preserved the OS cause, prevented writes and left history intact. Missing history, round trips and dangling links behaved as required. The default suite passed with 44 skips. Windows and Linux were not run natively.

- QA independently confirmed both required criteria and the objective. Code, QA and security reviewers approved the same patch against 49c136b8. Restoring the old helper in memory broke the two focused tests on 3.11–3.13 and the new test on 3.14. No mutant survived.
- Docs-contract review: not applicable. This patch restores an existing internal error contract without changing documentation policy or public commands.
- Retrospective. On Python 3.14 the original test passed even though an injected parent denial could return empty history and allow writes. The new test checks both write operations. The memory proposal preview returned no candidates. The test and helper already capture the lesson.

### Honest assessments

- 2026-12-23 implementation — AC-1 and AC-2 complete. Both focused tests passed on four Python versions, real denial preserved bytes and the full default suite passed. No deferrals.
- 2026-12-23 review — Three independent delivery approvals, no findings or repairs. Native checks covered macOS. Concurrent replacement was outside scope.
- 2026-12-23 close — The dry run verified the green receipt and current approvals. No gaps, pending candidates or deferrals remained. Release checks continue separately.

### History

2026-12-23: Prepare wave — readiness verdict approved. The standard council and independent code, QA and security reviewers found both required criteria sufficient. Check the parent before the file and test that neither directory creation nor replacement starts after denied metadata.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 250 | 670,122 |
| implement | 5 | 2,924 |
| review | 125 | 72,093 |
| **Total** | **380** | **745,139** |

<!-- wave:context-efficiency-state {"generation":151,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":5,"content_source_credit":0,"derived_artifact_credit":0,"direct_net":2924,"estimated_tokens_saved":2924,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":178,"response_debit":1009,"source_credit_count":0,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":4111},"plan":{"calls":250,"content_source_credit":2086243,"derived_artifact_credit":2419,"direct_net":670122,"estimated_tokens_saved":670122,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":12121,"response_debit":1413767,"source_credit_count":90,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7348},"review":{"calls":125,"content_source_credit":764003,"derived_artifact_credit":1031,"direct_net":72093,"estimated_tokens_saved":72093,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":7555,"response_debit":703143,"source_credit_count":54,"source_credit_drop_count":0,"structural_source_credit":10358,"workflow_prompt_credit":7399}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":380,"content_source_credit":2850246,"derived_artifact_credit":3450,"direct_net":745139,"estimated_tokens_saved":745139,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":19854,"response_debit":2117919,"source_credit_count":144,"source_credit_drop_count":0,"structural_source_credit":10358,"workflow_prompt_credit":18858},"wave_id":"26svy memory-purge-compatibility"} -->
<!-- wave:context-efficiency end -->

## Estimated Exploration Avoided

<!-- wave:exploration-avoided begin -->

This is a bounded estimate from exact-match memory advisories. It is not added to measured Context Efficiency.

| Advisory surfaces | Citations | Records credited | Estimated tokens avoided |
| ---: | ---: | ---: | ---: |
| 4 | 0 | 4 | 4,635,772 |

estimated: a surfaced (or cited) advisory does not prove a re-exploration was avoided; this is grounded in the measured cost of the original exploration, scaled by a bounded exact-match attribution, and is NEVER summed into the measured Context Efficiency token total.

<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":4,"estimated_exploration_avoided":4635772,"surfaced_events":4} -->
<!-- wave:exploration-avoided end -->
