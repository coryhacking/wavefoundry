# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-12-15
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `261bt initialization-performance-baseline`
Title: Initialization Performance Baseline

## Objective

Maintainers can rank Phase 2 work and indexing delays using matched small and SQL-heavy installation trials. Preserve all checks and distinguish measured tool time from simulated agent work.

## Specs

Spec ID: `262ty-task measure-project-initialization-performance`
Spec Status: `implemented`

## Participants

- Coordinator: Engineering
- Write-owning roles: Framework maintainer, test maintainer and technical writer
- Requested review lanes: qa-reviewer, docs-contract-reviewer, performance-reviewer
- Required review lanes: code-reviewer, qa-reviewer, docs-contract-reviewer, performance-reviewer

Completed At: 2026-12-15

## Wave Summary

Wave `261bt` (Initialization Performance Baseline) delivered one spec: Find the shortest safe path through Phase 2 installation.

Intent outcome: achieved for the measurement task. The study isolates repeated discovery, audits and readiness using 24 draft replays and 12 real index trials. The combined timeline is modeled. Field cost remains unknown.

Code, QA, docs contract and performance approved. QA confirmed the objective and all four required ACs. No deferred criteria or repairs. Operator signoff remains outstanding.

**Specs delivered:**

- **Find the shortest safe path through Phase 2 installation** (`262ty-task measure-project-initialization-performance`) — AC-1, AC-2, AC-3 and AC-4 completed. Key decisions: Investigate repeated agent work first and overlap indexing where safe; Use the current audit as the reference.

## Watchpoints

- Watchpoint — Keep live checks intact, isolate every run, and distinguish replay from interactive installation.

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
| performance-reviewer | readiness | approved | performance-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| performance-reviewer | delivery | approved | performance-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| operator-signoff | delivery | approved | operator authorized closure after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
<!-- wave:review-status end -->

- operator-signoff: <approved when operator confirms closure>

## Dependencies

The reliability work in 262tz and 262u0 is closed. Use the current audit as the reference. The two proposed workflow changes depend on the findings.

## Review Checkpoints

### Readiness

QA prediction — I predict background indexing may produce apparent installation speedups while concealing delayed search readiness. Disprove this through matched foreground and background trials on both fixtures, injecting failures and restarts, verifying equivalent search results, audit outcomes, resume positions and readiness timestamps.

**Efficacy replay:** 262ty isolates repeated discovery, drafting, indexing and audit costs. Matched trials expose avoidable waits, but simulated agent timings cannot establish real installation savings.

**Strongest challenge:** Three paired runs may mistake cache effects, contention or model variability for improvement.

**Strongest alternative:** Capture real end-to-end traces first, then replay identical evidence against isolated variants. This improves attribution but increases collection cost.

**Primer questions**

1. What establishes equivalent cache and model conditions?
2. How will reviewers detect plausible but stale project guidance?
3. What evidence distinguishes earlier useful search from deferred indexing costs?

**Intent fit:** Strong. Preserve independent quality checks and recommend no winner when evidence remains inconclusive.

All four specialist lanes and the alternative seat approved. Treat all four ACs as required. The alternative seat favors real traces for stronger attribution. Restrict replay claims to the observed workload and compare cache state, order, evidence quality and both completion conditions.

**APPROVE — Intent verdict: strong fit.** Study 262ty preserves 261bt’s measurement-only scope. AC-1–4 support credible attribution and quality preservation.

**Known-bad control passed.** Synthetic replay accepted full readiness and rejected process launch as a substitute.

**QA priorities:** Match cache snapshots, model settings, checkout and host load. Alternate trial order. Independently verify guidance against current source. Measure first useful query, final audit and full readiness separately.

Three pairs remain exploratory. Recommend no winner when variability obscures improvement. Never extrapolate synthetic timings to field savings.

### Implementation checkpoint

The [study](../../reports/project-initialization-performance.md) and [replay notebook](../../reports/initialization-replay.md) cover all four ACs. Independent QA reran 24 draft trials and verified outputs, citations, controls and overlap arithmetic. The timeline combines separate probes. Actual install savings remain unknown. Reject lint reuse and broader overlap. A clean stale-path list concealed an edited document served from the old index.

### Current delivery assessment

2026-12-15: Intent outcome: achieved for the measurement task. The study isolates repeated discovery, audits and readiness using 24 draft replays and 12 real index trials. The combined timeline is modeled. Field cost remains unknown.

Code, QA, docs contract and performance approved. QA confirmed the objective and all four required ACs. No deferred criteria or repairs. Operator signoff remains outstanding.

### Delivery review history

2026-12-15: Four independent reviewers checked f4c3569d. The 12 indexing observations and 24 draft observations support the reported medians. Controls rejected false readiness, altered timings and invented evidence. The coordinator reran draft and audit replays, including false completion from reused lint. The predicted delay was observed. Keep foreground setup as the default. No new field installation or native Windows run.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 147 | 0 |
| implement | 280 | 1,340,496 |
| review | 9 | 0 |
| **Total** | **436** | **1,340,496** |

<!-- wave:context-efficiency-state {"generation":328,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":280,"content_source_credit":2794510,"derived_artifact_credit":1398,"direct_net":1340496,"estimated_tokens_saved":1340496,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":8144,"response_debit":1451744,"source_credit_count":77,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":4476},"plan":{"calls":147,"content_source_credit":191765,"derived_artifact_credit":2718,"direct_net":-487442,"estimated_tokens_saved":0,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":10965,"response_debit":678226,"source_credit_count":48,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7266},"review":{"calls":9,"content_source_credit":7138,"derived_artifact_credit":0,"direct_net":-18388,"estimated_tokens_saved":0,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":143,"response_debit":32766,"source_credit_count":2,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7383}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":436,"content_source_credit":2993413,"derived_artifact_credit":4116,"direct_net":834666,"estimated_tokens_saved":1340496,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":19252,"response_debit":2162736,"source_credit_count":127,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":19125},"wave_id":"261bt initialization-performance-baseline"} -->
<!-- wave:context-efficiency end -->

## Estimated Exploration Avoided

<!-- wave:exploration-avoided begin -->

This is a bounded estimate from exact-match memory advisories. It is not added to measured Context Efficiency.

| Advisory surfaces | Citations | Records credited | Estimated tokens avoided |
| ---: | ---: | ---: | ---: |
| 9 | 0 | 7 | 7,725,485 |

estimated: a surfaced (or cited) advisory does not prove a re-exploration was avoided; this is grounded in the measured cost of the original exploration, scaled by a bounded exact-match attribution, and is NEVER summed into the measured Context Efficiency token total.

<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":7,"estimated_exploration_avoided":7725485,"surfaced_events":9} -->
<!-- wave:exploration-avoided end -->
