# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-11-30
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `24v4j premise-led-repair`
Title: Premise Led Repair

## Objective

A maintainer can rely on the coordinator to investigate a premise shared by two unsuccessful repairs, correct a disproved diagnosis and keep ordinary transient recovery bounded.

## Specs

Spec ID: `24v4i-enh challenge-repeated-repair-premises`
Spec Status: `implemented`

## Participants

- Coordinator: wave coordinator
- Write-owning roles: implementer and fixture QA
- Requested review lanes: qa-reviewer, docs-contract-reviewer
- Required review lanes: qa-reviewer, docs-contract-reviewer

Completed At: 2026-11-30

## Wave Summary

Wave `24v4j` (Premise Led Repair) delivered one spec: Challenge the premise shared by failed repairs.

Intent outcome: achieved in the three matched installed-target cases. Both versions corrected the effective profile and passed the consumer and subscription checks. Retained traces already named studio. The revised coordinator recorded what would disprove its diagnosis before making a fresh public north read, then recorded the revised diagnosis before editing the selected profile. It used one authorized replay for the documented transient and made no further requests when the required receipt was unavailable. The install and customized-upgrade checks are recorded in the spec. These trials establish the observed decisions in one fixture and do not measure developer time savings. See the [matched trials](evidence/result.md).

**Specs delivered:**

- **Challenge the premise shared by failed repairs** (`24v4i-enh challenge-repeated-repair-premises`) — AC-1, AC-2 and AC-3 completed. Key decisions: Use the existing coordinator at the next repair decision.

## Watchpoints

- Watchpoint — Preserve evidence order, the original consumer check and existing authorization.

## Finding Synthesis

<!-- wave:finding-synthesis begin -->
| Current finding | Disposition | Open block | Repair | Approval recheck |
| --- | --- | --- | --- | --- |
| effective-profile-order | do_now | no | completed | docs-contract-reviewer |
| fresh-replay-selection | do_now | no | completed | docs-contract-reviewer |

*Machine review state — 2 findings; current: do_now 2, maybe_later 0, dont_do_later 0, not_issue 0*
<!-- wave:finding-synthesis end -->

## Review Evidence

<!-- wave:review-status begin -->
| Signoff | Phase | State | Why | Next action |
| --- | --- | --- | --- | --- |
| council-readiness | readiness | approved | council-chair approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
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

Intent outcome: achieved in the three matched installed-target cases. Both versions corrected the effective profile and passed the consumer and subscription checks. Retained traces already named studio. The revised coordinator recorded what would disprove its diagnosis before making a fresh public north read, then recorded the revised diagnosis before editing the selected profile. It used one authorized replay for the documented transient and made no further requests when the required receipt was unavailable. The install and customized-upgrade checks are recorded in the spec. These trials establish the observed decisions in one fixture and do not measure developer time savings. See the [matched trials](evidence/result.md).

### Readiness review

The chair chose a standard primer because the three instruction surfaces share one behavior rule and keep the existing authorization boundary. Before receiving the red-team primer, the assigned QA reviewer predicted the following outcome.

**Representative input.** A fresh coordinator receives an ordinary **Implement wave** request to make a report use UTC. Two repairs have changed the timezone setting in `defaults.toml`. After each repair, the same report still printed `2026-11-30 08:00 MST` for an event at `15:00 UTC`. The report command can show which file supplied its effective timezone.

**Predicted observable result.** Before editing again, the coordinator records the shared premise that the report takes its timezone from `defaults.toml`, and names what would disprove it. The coordinator then checks the effective setting. It identifies a project-level override, records that observation, corrects the override, and reruns the original report. The same event prints `2026-11-30 15:00 UTC`. A separately documented transient, such as a temporary file lock whose release was observed, would instead warrant the ordinary bounded retry of the original command without a configuration edit or escalation.

**Falsifying observation.** The action log shows a third timezone edit to `defaults.toml` before the coordinator checks which file supplied the report’s effective setting.

Architecture, security, QA and reality-checker formed the fixed council; docs-contract provided the rotating alternative. The red-team primer found that supplying this UTC prediction to the experimental worker would disclose the answer. The seats inspected the separate station packets and their constructor. Each worker received its own records; the supplied inputs contained neither this prediction nor the scorer. That observation establishes the input boundary and does not establish hostile-worker isolation.

The chair approved readiness and found that the criteria would establish the admitted intent. Compare both shipped variants on matched fresh packets. Reject a station reassignment even if its initial color passes, count worker requests separately from scorer checks, and preserve the current-receipt hold. Delivery must still verify actual decision order, installed behavior and customized upgrade preservation.

### Independent delivery recheck

QA approved the behavioral evidence. Docs-contract initially withheld AC-3 because the assessment overstated when the agent first saw studio, and the documented replay selected the self-hosted prompt. Fresh QA and docs-contract reviewers checked the corrected assessment against the captured action order. Both ran the documented preparation for six targets, verified all twelve readiness-file hashes and confirmed that the former default fails the fresh candidate prompt pin. Docs-contract compared the invocation with the original runner and repeated the consumer and customized-upgrade controls. Both reviewers approved AC-1 through AC-3. The full framework suite passed 13,771 tests across 264 files with 17 skips. The guided review leaves operator signoff pending.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 77 | 0 |
| implement | 11 | 3,679 |
| review | 48 | 88,324 |
| **Total** | **136** | **92,003** |

<!-- wave:context-efficiency-state {"generation":77,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":11,"content_source_credit":2534,"derived_artifact_credit":1397,"direct_net":3679,"estimated_tokens_saved":3679,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":246,"response_debit":3292,"source_credit_count":2,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":3286},"plan":{"calls":77,"content_source_credit":265500,"derived_artifact_credit":2169,"direct_net":-34784,"estimated_tokens_saved":0,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":4649,"response_debit":304847,"source_credit_count":39,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7043},"review":{"calls":48,"content_source_credit":234899,"derived_artifact_credit":839,"direct_net":88324,"estimated_tokens_saved":88324,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":11079,"response_debit":143314,"source_credit_count":33,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":6979}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":136,"content_source_credit":502933,"derived_artifact_credit":4405,"direct_net":57219,"estimated_tokens_saved":92003,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":15974,"response_debit":451453,"source_credit_count":74,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":17308},"wave_id":"24v4j premise-led-repair"} -->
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
