# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-12-21
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `26p38 accurate-memory-review-reporting`
Title: Accurate Memory Review Reporting

## Objective

Report outstanding historical memory work accurately, including unexplained losses.

## Specs

Spec ID: `26oi7-bug purged-memories-counted-as-pending-candidates`
Spec Status: `implemented`

## Participants

- Coordinator: wave-coordinator
- Write-owning roles: implementer
- Requested review lanes: code-reviewer, qa-reviewer, docs-contract-reviewer
- Required review lanes: code-reviewer, qa-reviewer, architecture-reviewer, docs-contract-reviewer, release-reviewer

Completed At: 2026-12-21

## Wave Summary

Wave `26p38 accurate-memory-review-reporting` (Accurate Memory Review Reporting) delivered one spec: Stop counting purged memories as pending candidates.

Intent outcome: Achieved. Replaying the inventory on this checkout changed 73 false pending items to zero while retaining 263 closed waves for possible backfill. Temporary repositories demonstrate that a real pending source can prompt twice, unexplained loss stays visible and a reused ID contributes one verdict. A retained upgrade summary reports its recorded inventory. Older snapshots lack a missing-record breakdown and direct callers to inspect sources first.

**Specs delivered:**

- **Stop counting purged memories as pending candidates** (`26oi7-bug purged-memories-counted-as-pending-candidates`) — AC-1, AC-2, AC-3, AC-4, AC-5, AC-6, AC-7, AC-8, AC-9 and AC-10 completed. Key decisions: Check the purge authority when reading backfill sources; Apply the check in the two readers, not in `_source_rows`.

## Watchpoints

- Watchpoint: Reused IDs must never duplicate verdicts. Preserve genuine repeat reminders.

## Finding Synthesis

<!-- wave:finding-synthesis begin -->
| Current finding | Disposition | Open block | Repair | Approval recheck |
| --- | --- | --- | --- | --- |
| force-id-reuse | do_now | no | completed | qa-reviewer |

*Machine review state — 1 findings; current: do_now 1, maybe_later 0, dont_do_later 0, not_issue 0*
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
| release-reviewer | readiness | approved | release-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| release-reviewer | delivery | approved | release-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| operator-signoff | delivery | approved | operator authorized closure after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
<!-- wave:review-status end -->

- operator-signoff: <approved when operator confirms closure>

## Dependencies

- No external wave dependencies. Declare intra-wave dependencies with a `Depends On:` line containing full backticked spec IDs in each roster entry under `## Specs`.

## Review Checkpoints

### Current delivery assessment

2026-12-21: Intent outcome: Achieved. Replaying the inventory on this checkout changed 73 false pending items to zero while retaining 263 closed waves for possible backfill. Temporary repositories demonstrate that a real pending source can prompt twice, unexplained loss stays visible and a reused ID contributes one verdict. A retained upgrade summary reports its recorded inventory. Older snapshots lack a missing-record breakdown and direct callers to inspect sources first.

### Honest assessments

2026-12-21 implementation, 26oi7. AC-1 through AC-10 have focused evidence with no deferrals. The first broader checks exposed inconsistent migration and setup fixtures, a child import error and a lock replay failure. After fixture corrections all 532 targeted tests passed in separate processes with the scripts import path. The project count came from a read-only inventory query. Full framework verification remained outstanding at this handoff.

2026-12-21 delivery, 26oi7. Five independent lanes approved. The ID-reuse fixture initially patched a module the server did not use. After repair, 60 backfill tests passed. Fresh QA simulated rollover, confirmed one mint call and caught the reverted mock at zero calls. QA independently found the objective achieved. No open technical findings. Operator signoff remains outstanding.

2026-12-21 close, 26p38. All ten criteria and six tasks complete. No deferrals or further gaps. Operator approved closure after verification.

### Closure evidence

The framework receipt covers 14,419 tests across 279 files with 44 skips and no failures. Docs-contract review passed. The high impact flag tracks the repaired test fixture. The work folder holds disposable logs and a policy receipt. The memory proposal preview returned no drafts. The contract, README and ID-reuse test capture the reporting and test lessons.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 336 | 0 |
| implement | 38 | 5,290 |
| review | 216 | 2,588,812 |
| **Total** | **590** | **2,594,102** |

<!-- wave:context-efficiency-state {"generation":294,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":38,"content_source_credit":10236,"derived_artifact_credit":0,"direct_net":5290,"estimated_tokens_saved":5290,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":1455,"response_debit":8940,"source_credit_count":1,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":5449},"plan":{"calls":336,"content_source_credit":1622263,"derived_artifact_credit":888,"direct_net":-211491,"estimated_tokens_saved":0,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":13907,"response_debit":1828083,"source_credit_count":96,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7348},"review":{"calls":216,"content_source_credit":3857189,"derived_artifact_credit":891,"direct_net":2588812,"estimated_tokens_saved":2588812,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":13059,"response_debit":1263608,"source_credit_count":91,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7399}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":590,"content_source_credit":5489688,"derived_artifact_credit":1779,"direct_net":2382611,"estimated_tokens_saved":2594102,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":28421,"response_debit":3100631,"source_credit_count":188,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":20196},"wave_id":"26p38 accurate-memory-review-reporting"} -->
<!-- wave:context-efficiency end -->

## Estimated Exploration Avoided

<!-- wave:exploration-avoided begin -->

This is a bounded estimate from exact-match memory advisories. It is not added to measured Context Efficiency.

| Advisory surfaces | Citations | Records credited | Estimated tokens avoided |
| ---: | ---: | ---: | ---: |
| 24 | 0 | 11 | 21,663,523 |

estimated: a surfaced (or cited) advisory does not prove a re-exploration was avoided; this is grounded in the measured cost of the original exploration, scaled by a bounded exact-match attribution, and is NEVER summed into the measured Context Efficiency token total.

<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":11,"estimated_exploration_avoided":21663523,"surfaced_events":24} -->
<!-- wave:exploration-avoided end -->
