# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-11-30
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `24v4g engineering-quality-review`
Title: Engineering Quality Review

## Objective

Ship risk-based engineering review in the existing architecture and specialist lanes. Identify ownership and compatibility boundaries, exercise reliability on interruption and retry, use observable correctness and performance controls, and test malformed inputs when the change crosses a trust boundary. Route only the applicable checks.

## Specs

Spec ID: `24v4h-enh exercise-engineering-invariants`
Spec Status: `implemented`

## Participants

- Coordinator: wave coordinator
- Write-owning roles: <roles selected during Prepare wave>
- Requested review lanes: architecture-reviewer, security-reviewer, qa-reviewer
- Required review lanes: qa-reviewer, architecture-reviewer, docs-contract-reviewer, security-reviewer

Completed At: 2026-11-30

## Wave Summary

Wave `24v4g` (Engineering Quality Review) delivered one spec: Exercise architecture and reliability invariants.

Intent outcome: The reviewer detected duplicate durable effects on retry, accepted both valid implementations and identified a repeated full-table scan. The fixtures preserved the prior row and rejected malformed inputs before writes. Baseline and candidate both detected the defects with the supplied brief. These observations establish the review behavior on a local SQLite store. Concurrent execution, power loss and latency at scale remain unverified. [Fixture and results](evidence/result.md)

The independent QA reviewer confirmed all four required criteria. The council chair judged the intent established and reproduced both failure edges. The chair’s trace found three full-table reads in three W replays over 32 existing effects, and none in J, Q or R.

**Specs delivered:**

- **Exercise architecture and reliability invariants** (`24v4h-enh exercise-engineering-invariants`) — AC-1, AC-2, AC-3 and AC-4 completed. Key decisions: Trial risk-selected probes at existing architecture, code, QA, performance and security review points; Deliver the capability through the existing workflow and use the trial as acceptance evidence.

## Watchpoints

- Watchpoint — Cover maintainability and architecture through ownership and coupling; reliability through retries and interleavings; security through boundary inputs; accuracy and performance through oracle and cost controls. Try a formal model only if simpler checks miss a consequential case.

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
| council-delivery | delivery | approved | council-chair approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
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

2026-11-30: Intent outcome: The reviewer detected duplicate durable effects on retry, accepted both valid implementations and identified a repeated full-table scan. The fixtures preserved the prior row and rejected malformed inputs before writes. Baseline and candidate both detected the defects with the supplied brief. These observations establish the review behavior on a local SQLite store. Concurrent execution, power loss and latency at scale remain unverified. [Fixture and results](evidence/result.md)

The independent QA reviewer confirmed all four required criteria. The council chair judged the intent established and reproduced both failure edges. The chair’s trace found three full-table reads in three W replays over 32 existing effects, and none in J, Q or R.

### Review history

The red-team primer challenged whether the prompt improves unaided defect discovery. Architecture, security, QA and reality-checker fixed seats and the rotating docs-contract and performance seats approved the scoped reproduction. The chair accepted the limitation after comparing the baseline and candidate, which reached the same verdicts with the detailed brief.

### Closure retrospective

Retain `evidence/result.md`, `evidence/retry.py` so future reviewers can reproduce the controls and compare them with the observations on the reviewed revision. The framework guidance and this evidence already preserve the lesson. The memory proposal check returned zero candidates.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 34 | 22,945 |
| implement | 35 | 0 |
| review | 5 | 89,970 |
| **Total** | **74** | **112,915** |

<!-- wave:context-efficiency-state {"generation":76,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":35,"content_source_credit":91684,"derived_artifact_credit":0,"direct_net":-476,"estimated_tokens_saved":0,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":994,"response_debit":95366,"source_credit_count":2,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":4200},"plan":{"calls":34,"content_source_credit":73614,"derived_artifact_credit":4260,"direct_net":22945,"estimated_tokens_saved":22945,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":8156,"response_debit":53816,"source_credit_count":24,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7043},"review":{"calls":5,"content_source_credit":5982,"derived_artifact_credit":43,"direct_net":89970,"estimated_tokens_saved":89970,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":199,"response_debit":12398,"source_credit_count":3,"source_credit_drop_count":0,"structural_source_credit":89563,"workflow_prompt_credit":6979}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":74,"content_source_credit":171280,"derived_artifact_credit":4303,"direct_net":112439,"estimated_tokens_saved":112915,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":9349,"response_debit":161580,"source_credit_count":29,"source_credit_drop_count":0,"structural_source_credit":89563,"workflow_prompt_credit":18222},"wave_id":"24v4g engineering-quality-review"} -->
<!-- wave:context-efficiency end -->

## Estimated Exploration Avoided

<!-- wave:exploration-avoided begin -->

This is a bounded estimate from exact-match memory advisories. It is not added to measured Context Efficiency.

| Advisory surfaces | Citations | Records credited | Estimated tokens avoided |
| ---: | ---: | ---: | ---: |
| 4 | 0 | 2 | 3,270,262 |

estimated: a surfaced (or cited) advisory does not prove a re-exploration was avoided; this is grounded in the measured cost of the original exploration, scaled by a bounded exact-match attribution, and is NEVER summed into the measured Context Efficiency token total.

<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":2,"estimated_exploration_avoided":3270262,"surfaced_events":4} -->
<!-- wave:exploration-avoided end -->

The implementation and its focused comparison are complete. Specialist delivery reviews remain pending for the integrated review. See [comparison evidence](evidence/result.md).
