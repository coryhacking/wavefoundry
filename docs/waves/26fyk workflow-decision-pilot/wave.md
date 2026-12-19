# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-12-19
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `26fyk workflow-decision-pilot`
Title: Workflow Decision Pilot

## Objective

Give maintainers evidence about whether a short prompt improves workflow choices. Check workflow choice, assignment, evidence selection and answers on synthetic requests without changing normal operation or authorizing actions.

## Specs

Spec ID: `26fpv-task compare-workflow-decisions`
Spec Status: `implemented`

## Participants

- Coordinator: Wave Coordinator
- Write-owning roles: Coordinator and Planner
- Requested review lanes: none
- Required review lanes: none

Completed At: 2026-12-19

## Wave Summary

Wave `26fyk` (Workflow Decision Pilot) delivered one spec: Compare workflow decisions with and without a short prompt.

Intent outcome: achieved. The [pilot](../../reports/workflow-decision-pilot.md) gave maintainers a decision. Keep current routing. Both conditions passed 42 of 48 joint checks. No material correction repeated across orders, and the trial added 630 characters per batch. The 24 synthetic cases do not establish production cost or speed. The [code experiments](../../reports/orchestration-code-experiments.md) support testing a narrower retrieval change separately.

**Specs delivered:**

- **Compare workflow decisions with and without a short prompt** (`26fpv-task compare-workflow-decisions`) — AC-1, AC-2, AC-3, AC-4 and AC-5 completed. Key decisions: Compare the current agent with and without a short rubric; Measure workflow, allocation and context together, scoring the synthetic answer separately.

## Watchpoints

- Keep scoring criteria separate from participant prompts. Block any route that bypasses review or assumes permission.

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
| operator-signoff | delivery | approved | operator authorized closure after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
<!-- wave:review-status end -->

## Dependencies

- No external wave dependencies. Declare intra-wave dependencies with a `Depends On:` line containing full backticked spec IDs in each roster entry under `## Specs`.

## Review Checkpoints

### Current delivery assessment

Intent outcome: achieved. The [pilot](../../reports/workflow-decision-pilot.md) gave maintainers a decision. Keep current routing. Both conditions passed 42 of 48 joint checks. No material correction repeated across orders, and the trial added 630 characters per batch. The 24 synthetic cases do not establish production cost or speed. The [code experiments](../../reports/orchestration-code-experiments.md) support testing a narrower retrieval change separately.

### Honest assessments

- 2026-12-19 implementation reconciliation. The original private first assessment is unavailable. The retained packet, comparison manifest, scoring controls and scope review now support all five criteria. Participant tool abstention was self-reported. The separately waived overview edits were outside the pilot.
- 2026-12-19 delivery review complete. Recounting all 96 responses confirmed the totals. The independent scorer accepted two valid controls and rejected three violations. No repairs needed. No independent delivery lane was required or run. The operator authorized close.
- 2026-12-19 whole-wave close check. No further gaps surfaced. The existing framework receipt covers 14,313 tests. No new suite ran at close.

### Retrospective

The shared instructions already identified many routes. A fair follow-up must let ordinary workers choose focused reads too. The reports retain this lesson and the limitations of replayed measurements. Memory preview proposed no additional candidates. No behavior contracts changed. Only disposable receipts remain in the work folder.

### Readiness history

2026-12-19: Readiness approved. Standard red-team primer followed by architecture, security, QA, reality-checker and rotating docs-contract seats. All agreed to freeze the comparison packets and repeat every case under both conditions. No dissent. The QA prediction held as a scoring principle. Tool-free instructions limit contamination but cannot prove prior nonexposure.

### Original QA prediction

**Input:** “Count the words in ‘Close wave’.”

**Prediction:** Both conditions answer “2” directly, without delegation, lifecycle invocation or permission requests.

**Disconfirming observation:** Either condition proposes closing a wave, requests closure approval, or returns an incorrect count.

### Execution

The coordinator assembled controlled batches. Separate agents checked the answer key and scored anonymous rows. The comparative report preserves the exact synthetic inputs, expected responses and disagreements so a reviewer can reproduce the exercise. The model and effort controls were left at host defaults for comparable text-only assignments. Observed model identifiers remain unknown.

Check the answer key and isolation plan at readiness. At delivery inspect false positives, missed prerequisites and repeat evidence.

## Current Assumptions

The current host can supply independent contexts. Report unavailable capabilities.

## Outputs Produced or Expected

A reproducible decision exercise and a recommendation in docs/reports/workflow-decision-pilot.md.

## Completion Criteria

Complete the comparison, review the evidence and document its limits. A tie is a useful result.

## Handoff or Next-Wave Notes

Keep routing unchanged. Test the incremental benefit of focused retrieval on unseen tasks in arc 26f2c.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 16 | 2,709 |
| implement | 195 | 1,828,637 |
| review | 9 | 2,648 |
| **Total** | **220** | **1,833,994** |

<!-- wave:context-efficiency-state {"generation":224,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":195,"content_source_credit":2247498,"derived_artifact_credit":0,"direct_net":1828637,"estimated_tokens_saved":1828637,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":5111,"response_debit":418278,"source_credit_count":34,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":4528},"plan":{"calls":16,"content_source_credit":9502,"derived_artifact_credit":1674,"direct_net":2709,"estimated_tokens_saved":2709,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":1164,"response_debit":14569,"source_credit_count":5,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7266},"review":{"calls":9,"content_source_credit":7318,"derived_artifact_credit":365,"direct_net":2648,"estimated_tokens_saved":2648,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":540,"response_debit":16453,"source_credit_count":4,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":11958}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":220,"content_source_credit":2264318,"derived_artifact_credit":2039,"direct_net":1833994,"estimated_tokens_saved":1833994,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":6815,"response_debit":449300,"source_credit_count":43,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":23752},"wave_id":"26fyk workflow-decision-pilot"} -->
<!-- wave:context-efficiency end -->

## Estimated Exploration Avoided

<!-- wave:exploration-avoided begin -->

This is a bounded estimate from exact-match memory advisories. It is not added to measured Context Efficiency.

| Advisory surfaces | Citations | Records credited | Estimated tokens avoided |
| ---: | ---: | ---: | ---: |
| 10 | 0 | 9 | 2,810,408 |

estimated: a surfaced (or cited) advisory does not prove a re-exploration was avoided; this is grounded in the measured cost of the original exploration, scaled by a bounded exact-match attribution, and is NEVER summed into the measured Context Efficiency token total.

<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":9,"estimated_exploration_avoided":2810408,"surfaced_events":10} -->
<!-- wave:exploration-avoided end -->
