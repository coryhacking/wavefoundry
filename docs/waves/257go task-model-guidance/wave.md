# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-12-05
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `257go task-model-guidance`
Title: Task Model Guidance

## Objective

Coordinators can select a supported model for each assignment using current Codex and Claude Code examples, while preserving independent verification.

## Specs

Spec ID: `257gn-enh task-model-guidance`
Previous Spec Status: `review`
Spec Status: `complete`

## Participants

- Coordinator: Wave coordinator
- Write-owning roles: Implementer
- Requested review lanes: none
- Required review lanes: docs-contract-reviewer

Completed At: 2026-12-05

## Wave Summary

Wave `257go` (Task Model Guidance) delivered one spec: Model selection by assignment.

Intent outcome: achieved for the guidance and packaging scope. The independent docs-contract reviewer traced both entry points and the packed member, compared old and new install and upgrade instructions, and applied all five assignment examples. Extraction and a simulated authored merge preserved a project override. Actual downstream adoption, provider performance and savings remain unmeasured.

**Specs delivered:**

- **Model selection by assignment** (`257gn-enh task-model-guidance`) — AC-1, AC-2 and AC-3 completed.

## Watchpoints

- Follow-up: measure actual quality and total effort before changing a project’s lighter-model defaults.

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
| docs-contract-reviewer | readiness | approved | docs-contract-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| docs-contract-reviewer | delivery | approved | docs-contract-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| operator-signoff | delivery | approved | operator authorized closure after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
<!-- wave:review-status end -->

- operator-signoff: <approved when operator confirms closure>

## Dependencies

- No external wave dependencies. Declare intra-wave dependencies with a `Depends On:` line containing full backticked spec IDs in each roster entry under `## Specs`.

## Review Checkpoints

### Current delivery assessment

2026-12-05: Intent outcome: achieved for the guidance and packaging scope. The independent docs-contract reviewer traced both entry points and the packed member, compared old and new install and upgrade instructions, and applied all five assignment examples. Extraction and a simulated authored merge preserved a project override. Actual downstream adoption, provider performance and savings remain unmeasured.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 24 | 99,972 |
| implement | 3 | 0 |
| review | 10 | 1,494 |
| **Total** | **37** | **101,466** |

<!-- wave:context-efficiency-state {"generation":34,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":3,"content_source_credit":1282,"derived_artifact_credit":0,"direct_net":-1090,"estimated_tokens_saved":0,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":202,"response_debit":2170,"source_credit_count":2,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":0},"plan":{"calls":24,"content_source_credit":111758,"derived_artifact_credit":2005,"direct_net":99972,"estimated_tokens_saved":99972,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":2117,"response_debit":18940,"source_credit_count":14,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7266},"review":{"calls":10,"content_source_credit":12689,"derived_artifact_credit":617,"direct_net":1494,"estimated_tokens_saved":1494,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":1346,"response_debit":17445,"source_credit_count":6,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":6979}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":37,"content_source_credit":125729,"derived_artifact_credit":2622,"direct_net":100376,"estimated_tokens_saved":101466,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":3665,"response_debit":38555,"source_credit_count":22,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":14245},"wave_id":"257go task-model-guidance"} -->
<!-- wave:context-efficiency end -->

<!-- wave:exploration-avoided begin -->
<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":0,"estimated_exploration_avoided":0,"surfaced_events":0} -->
<!-- wave:exploration-avoided end -->
