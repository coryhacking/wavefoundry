# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-12-15
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `265lg investigator-upgrade-safety`
Title: Investigator Upgrade Safety

## Objective

Projects retain customized role guidance when upgrading to Investigator and see conflicts before apply.

## Specs

Spec ID: `265lf-bug preserve-custom-guru-role-on-upgrade`
Spec Status: `implemented`

## Participants

- Coordinator: Coordinator
- Write-owning roles: Implementer
- Requested review lanes: none
- Required review lanes: code-reviewer, qa-reviewer, docs-contract-reviewer, release-reviewer

Completed At: 2026-12-15

## Wave Summary

Wave `265lg investigator-upgrade-safety` (Investigator Upgrade Safety) delivered one spec: Preserve project guidance during the Investigator upgrade.

**Specs delivered:**

- **Preserve project guidance during the Investigator upgrade** (`265lf-bug preserve-custom-guru-role-on-upgrade`) — AC-1, AC-2 and AC-3 completed.

## Watchpoints

- Watchpoint — never overwrite a conflicting destination or relax native ownership checks.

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

Code, QA, docs-contract and release reviewers approved the amended workflow. The 1.59 rehearsal caught a destination added after preview and preserved installed files. The operator confirmed successful local upgrades. All three test profiles passed, including 14,219 tests run in the default profile with 17 skips.

Retrospective — a legacy preview can exit successfully while reporting that apply would be refused. Check the structured verdict. Seed 160 and the regression tests retain this lesson.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 30 | 997,685 |
| implement | 88 | 0 |
| review | 99 | 481,223 |
| **Total** | **217** | **1,478,908** |

<!-- wave:context-efficiency-state {"generation":186,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":88,"content_source_credit":441460,"derived_artifact_credit":1283,"direct_net":-703152,"estimated_tokens_saved":0,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":4719,"response_debit":1144912,"source_credit_count":32,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":3736},"plan":{"calls":30,"content_source_credit":1033061,"derived_artifact_credit":2710,"direct_net":997685,"estimated_tokens_saved":997685,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":3495,"response_debit":52769,"source_credit_count":20,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":18178},"review":{"calls":99,"content_source_credit":954465,"derived_artifact_credit":3577,"direct_net":481223,"estimated_tokens_saved":481223,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":9389,"response_debit":474813,"source_credit_count":58,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7383}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":217,"content_source_credit":2428986,"derived_artifact_credit":7570,"direct_net":775756,"estimated_tokens_saved":1478908,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":17603,"response_debit":1672494,"source_credit_count":110,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":29297},"wave_id":"265lg investigator-upgrade-safety"} -->
<!-- wave:context-efficiency end -->

## Estimated Exploration Avoided

<!-- wave:exploration-avoided begin -->

This is a bounded estimate from exact-match memory advisories. It is not added to measured Context Efficiency.

| Advisory surfaces | Citations | Records credited | Estimated tokens avoided |
| ---: | ---: | ---: | ---: |
| 19 | 0 | 8 | 15,235,894 |

estimated: a surfaced (or cited) advisory does not prove a re-exploration was avoided; this is grounded in the measured cost of the original exploration, scaled by a bounded exact-match attribution, and is NEVER summed into the measured Context Efficiency token total.

<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":8,"estimated_exploration_avoided":15235894,"surfaced_events":19} -->
<!-- wave:exploration-avoided end -->
