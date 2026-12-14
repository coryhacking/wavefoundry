# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-12-13
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `25ymx checked-work-checkpoint-pilot`
Title: Checked Work Checkpoint Pilot

## Objective

One project setting controls the quiet Stop trigger and evidence-based assessments at implementation, delivery review and whole-wave close. Keep the default off and preserve existing approval authority.

## Specs

Spec ID: `25ymw-enh checked-work-stage-2b-checkpoints`
Spec Status: `implemented`

## Participants

- Coordinator: Codex
- Write-owning roles: implementer
- Requested review lanes: docs-contract-reviewer
- Required review lanes: code-reviewer, qa-reviewer, docs-contract-reviewer

Completed At: 2026-12-13

## Wave Summary

Wave `25ymx` (Checked Work Checkpoint Pilot) delivered one spec: Pilot honest assessments at three wave checkpoints.

Intent outcome: Achieved for the single opt-in and three handoffs. The workflow regression tests rejected numeric opt-in on all four prompt paths. The spec Progress Log records the rehearsals and the passing macOS suite. The pilot still needs field evidence of agent adherence and usefulness. Windows, Linux and WSL2 remain unverified.

**Specs delivered:**

- **Pilot honest assessments at three wave checkpoints** (`25ymw-enh checked-work-stage-2b-checkpoints`) — AC-1, AC-2, AC-3, AC-4 and AC-5 completed. Key decisions: Implement now, decide defaults later; Prompt-led assessment with one current project setting.

## Watchpoints

- Watchpoint: Keep the first assessment out of independent reviewers’ first pass. The operator requested one project opt-in and enabled the pilot here.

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

- No external wave dependencies. Declare intra-wave dependencies with a `Depends On:` line containing full backticked spec IDs in each roster entry under `## Specs`.

## Review Checkpoints

### Current delivery assessment

2026-12-13: Intent outcome: Achieved for the single opt-in and three handoffs. The workflow regression tests rejected numeric opt-in on all four prompt paths. The spec Progress Log records the rehearsals and the passing macOS suite. The pilot still needs field evidence of agent adherence and usefulness. Windows, Linux and WSL2 remain unverified.

### Initial delivery before switch unification

2026-12-13: Intent outcome: Achieved for the opt-in workflow. The managed prompt render, standalone bootstrap, strict boolean checks and three agent rehearsals cover all handoffs. Existing standalone prompts require reconciliation. Direct tool calls do not execute these instructions. The suite passed on macOS with 14,134 tests and 17 skips. The impact on delivered work, cost and other platforms remains unverified.

### Readiness

2026-12-13: The operator requested the pilot here behind one project setting. QA predicted stale opt-in state if a coordinator cached the value at activation. The full primer identified the risk of relying on the implementer's account to list required work. Code, QA, architecture, security, reality-checker, rotating docs-contract and the chair agreed to proceed. Check both setting transitions, derive IDs from admitted sources and keep observations clear of the close summary. Chair controls found omissions in all 31 incomplete subsets of five IDs.

### Delivery review

2026-12-13: Code, QA and docs-contract reviewers independently approved all five required criteria. QA confirmed the current intent outcome. Docs-contract review covered the rendered instructions, bootstrap, upgrade and authority boundaries. The targeted delivery receipt required no further council signoff. The code reviewer identified one nonblocking test gap. All three reviewers confirmed the added polling assertion on the final tree.

### Honest assessments

- 2026-12-13 · Implementation · Complete for the pilot. The initial qualification exposed a duplicate seed reference and unwanted modification of project-owned standalone prompts. After correction the three managed routes converged, the standalone bootstrap matched the local prompt and migration preserved custom prose. AC-1 through AC-5 have evidence in the spec Progress Log. The first account stayed private until independent first judgments arrived. Real effects on quality and cost remain unknown.
- 2026-12-13 · Delivery review · The instruction correctly excluded polling, but the original tests missed an inverted rule. Added the missing assertion. Independent rechecks detected the inversion and the final macOS run passed 14,134 tests across 271 files with 17 skips. No unresolved specialist findings. Operator signoff remains outstanding at this handoff.
- 2026-12-13 · Revised implementation · Complete. The rehearsal caught two unverified criteria out of five and preserved the original account after correction. Tightened regression coverage after numeric opt-in mutations survived the original assertions. The revised checks reject all four mutations. Real usage remains unmeasured.
- 2026-12-13 · Revised delivery · All three independent reviewers approved the five required criteria. No repairs pending. The macOS suite passed with 17 skips. Other platforms and pilot effectiveness remain unverified. Operator approval is outstanding.

- 2026-12-13 · Whole-wave close · Complete for 25ymx. The close preview and current test receipt surfaced no further gaps. The combined pilot still needs evaluation under 25ufg.

### Close reconciliation

The operator approved the revised delivery and requested closure. The review ledger contains the specialist approvals. The work folder holds only three uncited review-policy receipt copies. No extra wave files need disposition. The retrospective identified a lesson about checking the entire opt-in condition. The workflow regression tests already enforce it, and the memory preview found no new candidate.

### Scope amendment

2026-12-13: The operator requested a single setting for the whole system. The council approved the revised plan and Prepare passed again. Fresh code, QA and docs-contract approvals supersede the earlier delivery review of split settings.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 105 | 1,708,972 |
| implement | 104 | 918,536 |
| review | 152 | 3,259,152 |
| **Total** | **361** | **5,886,660** |

<!-- wave:context-efficiency-state {"generation":311,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":104,"content_source_credit":1253874,"derived_artifact_credit":0,"direct_net":918536,"estimated_tokens_saved":918536,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":2851,"response_debit":337675,"source_credit_count":54,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":5188},"plan":{"calls":105,"content_source_credit":1939632,"derived_artifact_credit":3108,"direct_net":1708972,"estimated_tokens_saved":1708972,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":10281,"response_debit":241665,"source_credit_count":75,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":18178},"review":{"calls":152,"content_source_credit":3915831,"derived_artifact_credit":1244,"direct_net":3259152,"estimated_tokens_saved":3259152,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":28363,"response_debit":636828,"source_credit_count":112,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7268}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":361,"content_source_credit":7109337,"derived_artifact_credit":4352,"direct_net":5886660,"estimated_tokens_saved":5886660,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":41495,"response_debit":1216168,"source_credit_count":241,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":30634},"wave_id":"25ymx checked-work-checkpoint-pilot"} -->
<!-- wave:context-efficiency end -->

## Estimated Exploration Avoided

<!-- wave:exploration-avoided begin -->

This is a bounded estimate from exact-match memory advisories. It is not added to measured Context Efficiency.

| Advisory surfaces | Citations | Records credited | Estimated tokens avoided |
| ---: | ---: | ---: | ---: |
| 28 | 0 | 8 | 15,210,404 |

estimated: a surfaced (or cited) advisory does not prove a re-exploration was avoided; this is grounded in the measured cost of the original exploration, scaled by a bounded exact-match attribution, and is NEVER summed into the measured Context Efficiency token total.

<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":8,"estimated_exploration_avoided":15210404,"surfaced_events":28} -->
<!-- wave:exploration-avoided end -->
