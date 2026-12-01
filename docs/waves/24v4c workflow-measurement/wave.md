# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-11-30
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `24v4c workflow-measurement`
Title: Workflow Measurement

## Objective

Deliver a reusable maintainer evaluation procedure through the existing performance-review guidance. Specify inputs, paired execution, scoring, tolerances, effort and output format so another maintainer can rerun it on a different case. Separate observed cost and quality from estimated savings.

## Specs

Spec ID: `24v4d-enh compare-workflow-evidence`
Spec Status: `implemented`

## Participants

- Coordinator: wave coordinator
- Write-owning roles: <roles selected during Prepare wave>
- Requested review lanes: performance-reviewer, qa-reviewer
- Required review lanes: qa-reviewer, docs-contract-reviewer, performance-reviewer

Completed At: 2026-11-30

## Wave Summary

Wave `24v4c` (Workflow Measurement) delivered one spec: Measure workflow quality and cost together.

Intent outcome: achieved on the local comparisons. The reviewer rejected a faster arm that completed 48 of 60 required checks. The two complete held-out arms differed by a median of 0.252%, with only seven of 12 pairs favoring one arm. The predeclared rule withheld a winner. The local workload exposed both missed defects and false blocks. Human effort and monetary cost remain unmeasured. [Comparison and held-out controls](evidence/result.md)

Independent QA confirmed all four required criteria. After the scope repair, fresh docs-contract and performance reviewers confirmed the installed body (`49a3d1412555`), role and seed matched their designated hashes. They ran the paired controls and rescored all 48 held-out records. The fresh role contained the procedure inline, while the separate agent prompt body was checked on the local installation. Both reviewers approved the bounded intent.

**Specs delivered:**

- **Measure workflow quality and cost together** (`24v4d-enh compare-workflow-evidence`) — AC-1, AC-2, AC-3 and AC-4 completed. Key decisions: Compare baseline and candidate on matched workloads using an existing fixture and blind scoring where judgment matters; Deliver the capability through the existing workflow and use the trial as acceptance evidence.

## Watchpoints

- Watchpoint — Define the comparison rule and tolerances before observing results. Track representative latency and a tail statistic where the sample supports it. Keep machine setup and hosted spending optional.

## Finding Synthesis

<!-- wave:finding-synthesis begin -->
| Current finding | Disposition | Open block | Repair | Approval recheck |
| --- | --- | --- | --- | --- |
| paired-benchmark-exclusion | do_now | no | completed | docs-contract-reviewer, performance-reviewer |

*Machine review state — 1 findings; current: do_now 1, maybe_later 0, dont_do_later 0, not_issue 0*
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
| performance-reviewer | readiness | approved | performance-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| performance-reviewer | delivery | approved | performance-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| operator-signoff | delivery | approved | operator authorized closure after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
<!-- wave:review-status end -->

- operator-signoff: <approved when operator confirms closure>

## Dependencies

- No external wave dependencies. Declare intra-wave dependencies with a `Depends On:` line containing full backticked spec IDs in each roster entry under `## Specs`.

## Review Checkpoints

### Current delivery assessment

2026-11-30: Intent outcome: achieved on the local comparisons. The reviewer rejected a faster arm that completed 48 of 60 required checks. The two complete held-out arms differed by a median of 0.252%, with only seven of 12 pairs favoring one arm. The predeclared rule withheld a winner. The local workload exposed both missed defects and false blocks. Human effort and monetary cost remain unmeasured. [Comparison and held-out controls](evidence/result.md)

Independent QA confirmed all four required criteria. After the scope repair, fresh docs-contract and performance reviewers confirmed the installed body (`49a3d1412555`), role and seed matched their designated hashes. They ran the paired controls and rescored all 48 held-out records. The fresh role contained the procedure inline, while the separate agent prompt body was checked on the local installation. Both reviewers approved the bounded intent.

### Review history

Docs-contract withheld delivery on the first installed reviewer body. It linked the paired procedure but separately excluded all latency benchmarks. The review finding records this contradiction as an inspection result. The bounded benchmark itself passed. The repair distinguishes an authorized workflow comparison from ordinary structural review and broader profiling. [Earlier and repaired carrier evidence](evidence/result.md)


### Closure retrospective

Retain `evidence/heldout.json`, `evidence/paired.py`, `evidence/result.md` so future reviewers can reproduce the controls and compare them with the observations on the reviewed revision. The framework guidance and this evidence already preserve the lesson. The memory proposal check returned zero candidates.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 24 | 32,458 |
| implement | 34 | 37,432 |
| review | 20 | 0 |
| **Total** | **78** | **69,890** |

<!-- wave:context-efficiency-state {"generation":75,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":34,"content_source_credit":2214,"derived_artifact_credit":0,"direct_net":37432,"estimated_tokens_saved":37432,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":965,"response_debit":57572,"source_credit_count":2,"source_credit_drop_count":0,"structural_source_credit":89563,"workflow_prompt_credit":4192},"plan":{"calls":24,"content_source_credit":75544,"derived_artifact_credit":3750,"direct_net":32458,"estimated_tokens_saved":32458,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":8107,"response_debit":45772,"source_credit_count":22,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7043},"review":{"calls":20,"content_source_credit":28195,"derived_artifact_credit":43,"direct_net":-77845,"estimated_tokens_saved":0,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":3283,"response_debit":109779,"source_credit_count":9,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":6979}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":78,"content_source_credit":105953,"derived_artifact_credit":3793,"direct_net":-7955,"estimated_tokens_saved":69890,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":12355,"response_debit":213123,"source_credit_count":33,"source_credit_drop_count":0,"structural_source_credit":89563,"workflow_prompt_credit":18214},"wave_id":"24v4c workflow-measurement"} -->
<!-- wave:context-efficiency end -->

## Estimated Exploration Avoided

<!-- wave:exploration-avoided begin -->

This is a bounded estimate from exact-match memory advisories. It is not added to measured Context Efficiency.

| Advisory surfaces | Citations | Records credited | Estimated tokens avoided |
| ---: | ---: | ---: | ---: |
| 2 | 0 | 2 | 1,635,131 |

estimated: a surfaced (or cited) advisory does not prove a re-exploration was avoided; this is grounded in the measured cost of the original exploration, scaled by a bounded exact-match attribution, and is NEVER summed into the measured Context Efficiency token total.

<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":2,"estimated_exploration_avoided":1635131,"surfaced_events":2} -->
<!-- wave:exploration-avoided end -->

The implementation and its focused comparison are complete. Specialist delivery reviews remain pending for the integrated review. See [comparison evidence](evidence/result.md).
