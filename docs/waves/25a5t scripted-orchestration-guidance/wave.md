# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-12-06
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `25a5t scripted-orchestration-guidance`
Title: Scripted Orchestration Guidance

## Objective

Agents may use a host's scripted multi-agent orchestration by default, sized to the task, unless the operator or project says not to; when they do, operators get the same records as one-at-a-time delegation: the coordinator records every review event after checking the run's results, each worker uses the project's MCP tools and a task-fit model, and reviewers inspect a fixed tree. Rules in seed 180 for every host; the council, prepare, implement and review skills call for scripted orchestration where it helps, which on a host with an opt-in rule is the recognised opt-in. No gate, approval rule or ledger format changes.

## Changes

Spec ID: `25a5s-enh scripted-multi-agent-orchestration-guidance`
Spec Status: `complete`

## Participants

- Coordinator: <wave coordinator>
- Write-owning roles: <roles selected during Prepare wave>
- Requested review lanes: none
- Required review lanes: code-reviewer, qa-reviewer, docs-contract-reviewer

Completed At: 2026-12-06

## Wave Summary

Wave `25a5t` (Scripted Orchestration Guidance) delivered one spec: Guidance for scripted multi-agent orchestration.

**Specs delivered:**

- **Guidance for scripted multi-agent orchestration** (`25a5s-enh scripted-multi-agent-orchestration-guidance`) — AC-1, AC-2, AC-3, AC-4 and AC-5 completed. Key decisions: One host-neutral bullet in seed 180; Keep the bullet in seed 180, pointing to seed 209 for recording, rather than adding clauses to seed 209.

## Watchpoints

- <Add watchpoint, follow-up, or blocking notes here — coordination constraints, sequencing, or guard requirements.>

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
| operator-signoff | delivery | approved | operator authorized closure after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
<!-- wave:review-status end -->

- operator-signoff: <approved when operator confirms closure>

## Dependencies

- No external wave dependencies. Declare intra-wave dependencies with a `Depends On:` line containing full backticked change ids in each change's block under `## Changes`.

## Review Checkpoints

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 48 | 1,063,748 |
| implement | 31 | 1,879 |
| review | 17 | 367,545 |
| **Total** | **96** | **1,433,172** |

<!-- wave:context-efficiency-state {"generation":76,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":31,"content_source_credit":0,"derived_artifact_credit":3662,"direct_net":1879,"estimated_tokens_saved":1879,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":831,"response_debit":5884,"source_credit_count":0,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":4932},"plan":{"calls":48,"content_source_credit":1172586,"derived_artifact_credit":3047,"direct_net":1063748,"estimated_tokens_saved":1063748,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":3702,"response_debit":120905,"source_credit_count":97,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":12722},"review":{"calls":17,"content_source_credit":388637,"derived_artifact_credit":1134,"direct_net":367545,"estimated_tokens_saved":367545,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":1846,"response_debit":27359,"source_credit_count":23,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":6979}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":96,"content_source_credit":1561223,"derived_artifact_credit":7843,"direct_net":1433172,"estimated_tokens_saved":1433172,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":6379,"response_debit":154148,"source_credit_count":120,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":24633},"wave_id":"25a5t scripted-orchestration-guidance"} -->
<!-- wave:context-efficiency end -->

<!-- wave:exploration-avoided begin -->
<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":0,"estimated_exploration_avoided":0,"surfaced_events":0} -->
<!-- wave:exploration-avoided end -->
