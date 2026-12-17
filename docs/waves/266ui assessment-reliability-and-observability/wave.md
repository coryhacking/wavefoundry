# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-12-16
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `266ui assessment-reliability-and-observability`
Title: Assessment Reliability And Observability

## Objective

An operator can distinguish checks, prompt replies, recorded skips and failures from missing observations on both supported hosts without inspecting raw conversation content.

## Specs

Spec ID: `266uh-enh assessment-reliability-and-observability`
Spec Status: `implemented`

## Participants

- Coordinator: Coordinator
- Write-owning roles: Implementer
- Requested review lanes: qa-reviewer, security-reviewer
- Required review lanes: code-reviewer, qa-reviewer, security-reviewer

Completed At: 2026-12-16

## Wave Summary

Wave `266ui assessment-reliability-and-observability` (Assessment Reliability And Observability) delivered one spec: Observe honest assessment reliability.

Intent outcome: achieved. The Stop hook records fixed diagnostic reasons and the report separates observed decisions from missing matches. The assessment report tests verify both hosts, faulty input, unknown replies and exclusion of sibling project turns. Files scanned can include unrelated transcripts. Historical dispatch and native Windows behavior remain unverified.

**Specs delivered:**

- **Observe honest assessment reliability** (`266uh-enh assessment-reliability-and-observability`) — AC-1, AC-2 and AC-3 completed.

## Watchpoints

- Watchpoint — preserve the single opt-in switch and existing privacy boundaries.

## Finding Synthesis

<!-- wave:finding-synthesis begin -->
| Current finding | Disposition | Open block | Repair | Approval recheck |
| --- | --- | --- | --- | --- |
| assessment-denominators | do_now | no | completed | — |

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
| security-reviewer | readiness | approved | security-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| security-reviewer | delivery | approved | security-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| operator-signoff | delivery | approved | operator authorized closure after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
<!-- wave:review-status end -->

- operator-signoff: <approved when operator confirms closure>

## Dependencies

- No external wave dependencies. Declare intra-wave dependencies with a `Depends On:` line containing full backticked spec IDs in each roster entry under `## Specs`.

## Review Checkpoints

### Current delivery assessment

2026-12-16: Intent outcome: achieved. The Stop hook records fixed diagnostic reasons and the report separates observed decisions from missing matches. The assessment report tests verify both hosts, faulty input, unknown replies and exclusion of sibling project turns. Files scanned can include unrelated transcripts. Historical dispatch and native Windows behavior remain unverified.

### Review history

Retrospective — Use project turns for coverage. The operator guide and regression tests already preserve this lesson. No additional memory candidate is needed.

Code, QA and security approved after fresh verification. The first pass exposed sibling Claude project counts and discarded unknown replies. The repair checks the prompt working directory and counts unavailable replies separately. All three reviewers independently ran the four report tests. The coordinator ran 358 focused tests including guards.

### Honest assessments

- 2026-12-16, implementation — The first report demonstrated observed decisions and missing matches. It could not establish historical dispatch. The first review identified counting gaps and clarified that scripted Codex needs explicit opt-out.
- 2026-12-16, delivery review — Both counting defects were repaired and independently rechecked. Real host dispatch and native Windows remain unverified. Await operator closure.

- 2026-12-16, final review — Three fresh approvals confirmed the denominator repair and QA verified intent. The operator guide clarifies that files read include scans without eligible project turns. The pilot itself uncovered no further gaps.

- 2026-12-16, whole-wave close — No further gaps surfaced. The current framework receipt covers 14,227 tests. The run reported 17 skips. Scanner coverage excludes 57 binary files. Historical observations remain uncertain.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 114 | 453,635 |
| implement | 2 | 3,213 |
| review | 34 | 46,095 |
| **Total** | **150** | **502,943** |

<!-- wave:context-efficiency-state {"generation":57,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":2,"content_source_credit":0,"derived_artifact_credit":0,"direct_net":3213,"estimated_tokens_saved":3213,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":28,"response_debit":495,"source_credit_count":0,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":3736},"plan":{"calls":114,"content_source_credit":974112,"derived_artifact_credit":4869,"direct_net":453635,"estimated_tokens_saved":453635,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":8464,"response_debit":524148,"source_credit_count":68,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7266},"review":{"calls":34,"content_source_credit":258424,"derived_artifact_credit":738,"direct_net":46095,"estimated_tokens_saved":46095,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":6819,"response_debit":213631,"source_credit_count":31,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7383}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":150,"content_source_credit":1232536,"derived_artifact_credit":5607,"direct_net":502943,"estimated_tokens_saved":502943,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":15311,"response_debit":738274,"source_credit_count":99,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":18385},"wave_id":"266ui assessment-reliability-and-observability"} -->
<!-- wave:context-efficiency end -->

## Estimated Exploration Avoided

<!-- wave:exploration-avoided begin -->

This is a bounded estimate from exact-match memory advisories. It is not added to measured Context Efficiency.

| Advisory surfaces | Citations | Records credited | Estimated tokens avoided |
| ---: | ---: | ---: | ---: |
| 2 | 0 | 2 | 2,636,098 |

estimated: a surfaced (or cited) advisory does not prove a re-exploration was avoided; this is grounded in the measured cost of the original exploration, scaled by a bounded exact-match attribution, and is NEVER summed into the measured Context Efficiency token total.

<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":2,"estimated_exploration_avoided":2636098,"surfaced_events":2} -->
<!-- wave:exploration-avoided end -->
