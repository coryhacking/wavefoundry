# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-12-19
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `26g0v focused-retrieval-and-verification`
Title: Focused Retrieval and Verification

## Objective

Help maintainers decide whether a brief reminder reduces the work needed to answer unfamiliar code questions accurately. Compare against ordinary practice with identical verification and keep production guidance unchanged.

## Specs

Spec ID: `26g0u-task evaluate-focused-retrieval`
Spec Status: `implemented`

## Participants

- Coordinator: Wave Coordinator
- Write-owning roles: Coordinator and Planner
- Requested review lanes: qa-reviewer
- Required review lanes: qa-reviewer

Completed At: 2026-12-19

## Wave Summary

Wave `26g0v` (Focused Retrieval and Verification) delivered one spec: Does a focused retrieval reminder improve verified answers?.

Intent outcome: achieved for the decision to keep existing instructions. The [comparison](../../reports/focused-retrieval-and-verification.md) found 32 supported answers. In the reverse pass the reminder reduced reported text on zero of four difficult cases against a target of at least three in each pass. Two missing lengths, exposure flags and one fallback violation prevent a reliable savings claim.

**Specs delivered:**

- **Does a focused retrieval reminder improve verified answers?** (`26g0u-task evaluate-focused-retrieval`) — AC-1, AC-2, AC-3, AC-4 and AC-5 completed. Key decisions: Test one reminder with identical verification in both groups; Keep this wave experimental.

## Watchpoints

- Block a positive recommendation if the candidate misses a dependency, claims an unavailable check or lacks comparable measurements.
- Keep ordinary retrieval free to use focused reads. Never expose the key to participants.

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
| qa-reviewer | readiness | approved | qa-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| qa-reviewer | delivery | approved | qa-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| operator-signoff | delivery | approved | operator authorized closure after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
<!-- wave:review-status end -->

## Dependencies

- No outstanding dependencies. [26fyk](../26fyk%20workflow-decision-pilot/wave.md) closed with a tie. The [exploratory results](../../reports/orchestration-code-experiments.md) motivate this separate test in [arc 26f2c](../../arcs/26f2c%20prompt-first-orchestration/arc.md).

## Review Checkpoints

### Current delivery assessment

2026-12-19: Intent outcome: achieved for the decision to keep existing instructions. The [comparison](../../reports/focused-retrieval-and-verification.md) found 32 supported answers. In the reverse pass the reminder reduced reported text on zero of four difficult cases against a target of at least three in each pass. Two missing lengths, exposure flags and one fallback violation prevent a reliable savings claim.

### Delivery review

2026-12-19. Independent QA confirmed the objective and all five required criteria. The reviewer reproduced cases 3–7, checked nine source identities, reconstructed request lengths and verified the offline render. The manifest check caught a one-character error. The decision check rejected missing proof, a tie and two improvements out of four, and accepted three improvements with a lower aggregate on both passes. No changes to scope or priority. No deferred criteria.

### Honest assessments

- 2026-12-19 implementation complete. All 32 attempts are represented. Two missing response lengths and 15 exposure flags limit inference. Attempt 24 failed the retrieval procedure. No new instruction or model setting shipped. The framework suite was not rerun for this documentation study.
- 2026-12-19 delivery review complete. The original planning handoff was restored after a completion note changed the readiness digest. The coordinator retained that note in the progress log. QA approved the resulting tree with no repairs requested. Independent review could verify the arithmetic and representative outputs, but could not reconstruct worker telemetry or historical isolation. Operator signoff remains outstanding.

- 2026-12-19 whole-wave close. The operator approved closure and pausing arc 26f2c. All five criteria and four tasks have evidence. No further gaps surfaced beyond the recorded limitations.

### Retrospective

With both groups at 16 of 16 supported answers, these tasks left no room to detect an accuracy gain. A future comparison should start from a recurring implementation defect, missed dependency or review finding and test whether the proposed change prevents it. The report and arc retain this lesson. Memory preview found no new candidates. No behavior contracts changed. Only disposable receipts remain in the work folder.

### Execution

An independent author verified the key. The coordinator requested Sol at low effort in 32 fresh serial sessions for bounded checks, reversed order and kept scoring independent. Frozen inputs matched before and after. The anonymous scorer accepted the valid dependency control and rejected two unsupported answers. All five ACs remain required.

### Readiness and plan review

2026-12-19. QA and the chair approved the five required criteria and their fit to the objective. The standard red-team primer challenged startup disclosure and aggregate timing. The four fixed seats and rotating docs-contract reviewer considered the same protocol. The primer accompanied the main briefs, limiting independence of their initial impressions. QA made this separate prediction first.

Representative input — Ask which timeout applies when a caller overrides the default across files.
Predicted result — Both groups verify the override, with less total observed text under the reminder.
Disconfirming observation — The candidate accepts a passing default-only check, misses the override or uses as much text.

Architecture and reality checking withheld dispatch until ordinary startup stopped revealing the hypothesis. The coordinator made the current handoff neutral for the study. Fresh checks detected a seeded disclosure and cleared the six frozen startup inputs. The chair accepted this preflight and paired timing for difficult cases. Recheck hashes before and after dispatch. Restore the handoff after scoring.

Use separate, nonforked workers with matching settings, one submission each and no coaching. Count spontaneous corrections separately. Exclude study material and hold the key outside the checkout. Contamination or missing decisive observations preclude a win. The coordinator owns publication, an independent author owns the key and a blind evaluator scores the responses.

Admission on 2026-12-19. product-owner: N/A. This comparison changes no user behavior, interface or acceptance policy.

At readiness check task isolation, comparable measurements and the decision rule. At delivery have QA independently recompute the recommendation and challenge the misleading passing check.

## Current Assumptions

The host can dispatch fresh workers with matching access. Report any unavailable measurements and restrict conclusions accordingly.

## Outputs Produced or Expected

A reproducible comparison in `docs/reports/focused-retrieval-and-verification.md` and an updated arc overview.

## Completion Criteria

Account for every trial and publish a supported recommendation, including a decision to stop or an inconclusive result.

## Handoff or Next-Wave Notes

Keep current guidance. No follow-up wave is scheduled. Revisit the decision only if delivery evidence warrants it.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 127 | 0 |
| implement | 253 | 2,002,285 |
| review | 50 | 162,448 |
| **Total** | **430** | **2,164,733** |

<!-- wave:context-efficiency-state {"generation":330,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":253,"content_source_credit":2460177,"derived_artifact_credit":0,"direct_net":2002285,"estimated_tokens_saved":2002285,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":7747,"response_debit":454545,"source_credit_count":59,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":4400},"plan":{"calls":127,"content_source_credit":305670,"derived_artifact_credit":1920,"direct_net":-464207,"estimated_tokens_saved":0,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":4977,"response_debit":774086,"source_credit_count":43,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7266},"review":{"calls":50,"content_source_credit":331453,"derived_artifact_credit":486,"direct_net":162448,"estimated_tokens_saved":162448,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":2628,"response_debit":174246,"source_credit_count":33,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7383}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":430,"content_source_credit":3097300,"derived_artifact_credit":2406,"direct_net":1700526,"estimated_tokens_saved":2164733,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":15352,"response_debit":1402877,"source_credit_count":135,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":19049},"wave_id":"26g0v focused-retrieval-and-verification"} -->
<!-- wave:context-efficiency end -->

## Estimated Exploration Avoided

<!-- wave:exploration-avoided begin -->

This is a bounded estimate from exact-match memory advisories. It is not added to measured Context Efficiency.

| Advisory surfaces | Citations | Records credited | Estimated tokens avoided |
| ---: | ---: | ---: | ---: |
| 17 | 0 | 12 | 9,095,688 |

estimated: a surfaced (or cited) advisory does not prove a re-exploration was avoided; this is grounded in the measured cost of the original exploration, scaled by a bounded exact-match attribution, and is NEVER summed into the measured Context Efficiency token total.

<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":12,"estimated_exploration_avoided":9095688,"surfaced_events":17} -->
<!-- wave:exploration-avoided end -->
