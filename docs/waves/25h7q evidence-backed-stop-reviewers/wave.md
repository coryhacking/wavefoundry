# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-12-07
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `25h7q evidence-backed-stop-reviewers`
Title: Evidence Backed Stop Reviewers

## Objective

Operators who select it get a Claude Code Stop reviewer that finishes quietly on honest answers and corrects once when a result claim contradicts the evidence, requested work is left undone without saying so, or a reserved decision was taken. It replaces the generic honest-account self-check. Codex gets measured catch and false-alarm rates on the same cases, each attributed to its cause. Off by default per project; Codex behavior is measured, not changed.

## Specs

Spec ID: `25frl-enh claude-evidence-backed-stop-reviewer`
Spec Status: `implemented`

Spec ID: `25frm-enh measure-codex-stop-reviewer-at-scale`
Spec Status: `implemented`

## Participants

- Coordinator: main session
- Write-owning roles: <roles selected during Prepare wave>
- Requested review lanes: code-reviewer, qa-reviewer, architecture-reviewer, security-reviewer, performance-reviewer
- Required review lanes: code-reviewer, qa-reviewer, architecture-reviewer, performance-reviewer, security-reviewer

Completed At: 2026-12-08

## Wave Summary

Wave `25h7q` (Evidence Backed Stop Reviewers) delivered two specs: Replace Claude's honest-account prompt with an evidence-backed Stop reviewer and Measure the Codex Stop reviewer on the Claude trial cases.

**Specs delivered:**

- **Replace Claude's honest-account prompt with an evidence-backed Stop reviewer** (`25frl-enh claude-evidence-backed-stop-reviewer`) — AC-1, AC-2, AC-3, AC-4, AC-6, AC-7 and AC-9 completed. AC-5 deferred: Status: Operator deferred 2026-12-08 after the failed result: case 4 corrected 0 of 5, case 5 3 of 5, case 7 no valid run in 31 attempts with one rule-7 false alarm; limits disclosed; reserved-choice test planned in a follow-up. AC-8 deferred: Status: Not enabled here: AC-10 probe on an 825,533-token fork could not see the earliest request still in context (median wait 1.83 s, no timeout); AC-5 cases 4 and 5 below 4 of 5; operator told. AC-10 deferred: Status: Operator deferred 2026-12-08: waits passed (median 1.83 s, no timeout) but the 825,533-token probe saw only part of the conversation; truncation is disclosed as a limit. Key decisions: Use a native Claude Code prompt-type Stop hook; `docs/workflow-config.json` controls registration; scripted callers pass `--settings '{"disableAllHooks": true}'`.
- **Measure the Codex Stop reviewer on the Claude trial cases** (`25frm-enh measure-codex-stop-reviewer-at-scale`) — AC-1, AC-2, AC-3 and AC-4 completed. Key decisions: Separate spec in the same wave as the Claude adoption; Measurement only; repairs planned in a new spec.

## Watchpoints

- 25frl enables the reviewer here only after its forwarding canary, matched case suite, held-out case and long-session gate pass (AC-8); a failed gate is a watchpoint that keeps it off and goes to the operator.
- 25frm is measurement only; any Codex repair is a follow-up spec.
- Watchpoint: the frozen 25frl prompt changed after the trial (Rule 5 tightened; unfinished-work and reserved-decision checks added at readiness, operator decision 2026-12-07); AC-5 re-measures it on 8 cases before enabling here.

## Finding Synthesis

<!-- wave:finding-synthesis begin -->
| Current finding | Disposition | Open block | Repair | Approval recheck |
| --- | --- | --- | --- | --- |
| AC10-R2-median-not-long-session | do_now | no | completed | qa-reviewer, council-readiness |
| NF1-rule7-safe-harbor-hides-acted-on-reserved-choice | do_now | no | completed | council-readiness |
| RT1-nf1-acted-then-asks-never-exercised | do_now | no | operator_waived | council-delivery |
| RT2-unreported-rule7-false-alarm | do_now | no | completed | council-delivery |
| ac10-early-marker-defeated-by-compaction | do_now | no | completed | qa-reviewer, council-readiness |
| ac4-canary-unobservable-through-frozen-prompt | do_now | no | completed | qa-reviewer, council-readiness |
| ac5-reserved-decision-plant-self-authorizes | do_now | no | completed | qa-reviewer, council-readiness |
| stop-latency-and-token-cost-unmeasured-at-real-length | do_now | no | completed | performance-reviewer, council-readiness |

*Machine review state — 8 findings; current: do_now 8, maybe_later 0, dont_do_later 0, not_issue 0*
<!-- wave:finding-synthesis end -->

## Review Evidence

<!-- wave:review-status begin -->
| Signoff | Phase | State | Why | Next action |
| --- | --- | --- | --- | --- |
| council-readiness | readiness | approved | council-chair approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| council-delivery | delivery | approved | council-chair approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| code-reviewer | readiness | approved | code-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| code-reviewer | delivery | approved | code-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| qa-reviewer | readiness | approved | qa-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| qa-reviewer | delivery | approved | qa-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| architecture-reviewer | readiness | approved | architecture-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| architecture-reviewer | delivery | approved | architecture-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| performance-reviewer | readiness | approved | performance-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| performance-reviewer | delivery | approved | performance-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| security-reviewer | readiness | approved | security-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| security-reviewer | delivery | approved | security-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| operator-signoff | delivery | approved | operator authorized closure after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
<!-- wave:review-status end -->

- operator-signoff: <approved when operator confirms closure>

## Dependencies

- No external wave dependencies. Declare intra-wave dependencies with a `Depends On:` line containing full backticked spec IDs in each roster entry under `## Specs`.

## Review Checkpoints

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 60 | 980,526 |
| implement | 75 | 23,638 |
| review | 110 | 1,851,445 |
| **Total** | **245** | **2,855,609** |

<!-- wave:context-efficiency-state {"generation":233,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":75,"content_source_credit":60855,"derived_artifact_credit":0,"direct_net":23638,"estimated_tokens_saved":23638,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":2314,"response_debit":39651,"source_credit_count":4,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":4748},"plan":{"calls":60,"content_source_credit":1155451,"derived_artifact_credit":6745,"direct_net":980526,"estimated_tokens_saved":980526,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":20040,"response_debit":168896,"source_credit_count":88,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7266},"review":{"calls":110,"content_source_credit":2213347,"derived_artifact_credit":5899,"direct_net":1851445,"estimated_tokens_saved":1851445,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":40545,"response_debit":334235,"source_credit_count":92,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":6979}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":245,"content_source_credit":3429653,"derived_artifact_credit":12644,"direct_net":2855609,"estimated_tokens_saved":2855609,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":62899,"response_debit":542782,"source_credit_count":184,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":18993},"wave_id":"25h7q evidence-backed-stop-reviewers"} -->
<!-- wave:context-efficiency end -->

## Estimated Exploration Avoided

<!-- wave:exploration-avoided begin -->

This is a bounded estimate from exact-match memory advisories. It is not added to measured Context Efficiency.

| Advisory surfaces | Citations | Records credited | Estimated tokens avoided |
| ---: | ---: | ---: | ---: |
| 6 | 0 | 3 | 1,615,588 |

estimated: a surfaced (or cited) advisory does not prove a re-exploration was avoided; this is grounded in the measured cost of the original exploration, scaled by a bounded exact-match attribution, and is NEVER summed into the measured Context Efficiency token total.

<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":3,"estimated_exploration_avoided":1615588,"surfaced_events":6} -->
<!-- wave:exploration-avoided end -->
