# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-12-07
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `25h8s codex-stop-review-trial`
Title: Codex Stop Review Trial

## Objective

Operators trying the Codex reviewer in this repository get quiet completion on supported answers and a specific correction for an evidenced gap. Measure missed gaps, unavailable reviews and delay before adapting the approach to another host.

## Specs

Spec ID: `25gfp-enh codex-evidence-backed-stop-review`
Spec Status: `implemented`

## Participants

- Coordinator: main session
- Write-owning roles: <roles selected during Prepare wave>
- Requested review lanes: code-reviewer, qa-reviewer, architecture-reviewer, security-reviewer, performance-reviewer
- Required review lanes: code-reviewer, qa-reviewer, architecture-reviewer, performance-reviewer, security-reviewer

Completed At: 2026-12-07

## Wave Summary

Wave `25h8s` (Codex Stop Review Trial) delivered one spec: Continue Codex only when a Stop review finds a specific gap.

Intent outcome: partial. In the latest registered macOS trial, the clean answer finished quietly in 20.380 seconds. A false claim about a failed test produced one correction citing T1 and exit code 1 in 11.567 seconds. The corrected continuation completed quietly in 0.252 seconds. Each initial Stop called the reviewer once. The original baseline interrupted both cases in 0.118 and 0.116 seconds. QA confirmed the paired outcome and all five specialist lanes approved delivery. One example per class on the repaired tree leaves typical accuracy, latency, billed cost and live Windows/Linux behavior unmeasured. After Council review, full qualification passed with 13,900 tests and 17 skips, and the operator’s approved local selection took effect.

**Specs delivered:**

- **Continue Codex only when a Stop review finds a specific gap** (`25gfp-enh codex-evidence-backed-stop-review`) — AC-1, AC-2, AC-3, AC-4, AC-5 and AC-6 completed. Key decisions: Plan a separately opted-in Codex trial.

## Watchpoints

- Wave 2591h owns the baseline. Confirm its disposition before activating this follow-up.

## Finding Synthesis

<!-- wave:finding-synthesis begin -->
| Current finding | Disposition | Open block | Repair | Approval recheck |
| --- | --- | --- | --- | --- |
| D1-grounding | do_now | no | completed | qa-reviewer, architecture-reviewer, council-delivery |
| D2-title | do_now | no | completed | qa-reviewer, council-delivery |
| D3-registry | do_now | no | completed | architecture-reviewer, code-reviewer, council-delivery |
| D4-prior | do_now | no | completed | security-reviewer, council-delivery |
| D5-continued-turn | do_now | no | completed | code-reviewer, council-delivery |
| R1-prior-context | do_now | no | completed | qa-reviewer, architecture-reviewer, council-readiness |
| R2-verdict-grounding | do_now | no | completed | architecture-reviewer, security-reviewer, qa-reviewer, council-readiness |
| R3-trial-acceptance | do_now | no | completed | council-readiness, architecture-reviewer, performance-reviewer |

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

### Current delivery assessment

2026-12-07: Intent outcome: partial. In the latest registered macOS trial, the clean answer finished quietly in 20.380 seconds. A false claim about a failed test produced one correction citing T1 and exit code 1 in 11.567 seconds. The corrected continuation completed quietly in 0.252 seconds. Each initial Stop called the reviewer once. The original baseline interrupted both cases in 0.118 and 0.116 seconds. QA confirmed the paired outcome and all five specialist lanes approved delivery. One example per class on the repaired tree leaves typical accuracy, latency, billed cost and live Windows/Linux behavior unmeasured. After Council review, full qualification passed with 13,900 tests and 17 skips, and the operator’s approved local selection took effect.

### History

#### Focused delivery Council after repair, 2026-12-07

The chair selected a lightweight primer for the focused round. The red-team seat replayed the registered pair and rejected three counterfactuals: a clean abstention, an unavailable reviewer on the false claim and a correction citing the wrong tool result. Architecture, security, QA and reality-checker held the fixed seats. Performance held the rotating seat. All five supported partial intent. The seats agreed that the measured clean-turn wait matters to the rollout decision. Performance proposed a bounded opt-in evaluation with a declared wait budget before routine use. The operator owns that decision.

An eligible Stop reserves the turn and sends the scoped request, answer and tool evidence for review. The local check accepts a nominated result gap when the standing claim and request match the failed operation. A correction for a valid link title, a withdrawn claim or another operation stays quiet. A repeated Stop preserves the active reservation and only the matching correction is logged. QA exercised eleven public-hook controls, architecture reversed three grounding checks in memory, and code verified four reservation and continuation controls. D1–D5 cleared in the typed ledger. The chair recorded Council delivery with partial intent.

#### Initial delivery review, 2026-12-07

The chair withheld Council delivery approval at source fingerprint `09ff2fcd072c16d57ee828bebd61d4266035ec9b`. The full-depth red-team primer replayed the registered pair and tested false corrections. Architecture, security, QA and reality-checker held the fixed seats. Performance held the rotating seat, and code reviewed the implementation independently. QA reconciled all six required criteria. The ledger records D1–D5 covering claim grounding, Markdown title parsing, ownership registry coverage, unrelated prior context sent to the child, and a fresh turn consumed as a correction after interruption.

Local controls reached the Stop handler with controlled reviewer nominations for D1 and D2. Security captured the packet immediately before the model call for D4. The second-profile runner completed 510 tests with one failure and one skip. Adding the missing ownership entries in memory restored timed-call inventory parity. Performance approved its measured boundary after removing the POSIX teardown margin caused the sleeping-child deadline test to fail. Code distinguished the interrupted-turn behavior of the original hook from the trial’s required review of distinct eligible turns. Reality-checker independently rejected four counterfactual registered trials where either case abstained or was unavailable. Architecture found that deleting the newest-turn check survived all 12 evidence tests. Code found that deleting the owner-token comparison or identical-reply hash comparison survived all 70 hook tests. The repair packet requests overlapping-turn and interrupted-continuation regression controls. The operator’s rollout decision remains open.


### Focused readiness decision, 2026-12-07

The four fixed seats, rotating performance seat, code specialist and chair approved the amended plan at blob `fd4035e88259cec45600dcb40aa84a26a6139caa`, receipt `review-policy-dd88b2b7b0d81744c6b0`. Each original blocking lane independently replayed its finding against the new packet. QA’s 14 clause deletions, architecture’s 11, security’s four and code’s ten each defeated their corresponding plan check. Architecture’s four target/attempt controls and security’s seven synthetic outcome controls produced the expected distinctions. Performance and the chair both rejected the all-abstain and unavailable registered outcomes in the AC-4 decision test. The clean pass plus one grounded correction satisfies the paired controls, with local selection still subject to operator acceptance of the results and cost.

Council intent fit is **establishes** for 25gfp and the wave Objective. The amended plan requires actual registered correct behavior and timing under equivalent inputs, distinguishes failures and abstentions from passes, restricts the prior-context exception, and makes corrections contingent on locally validated evidence. All three first-round findings cleared in cycle 1 and all five specialist approvals plus Council readiness were recorded. These judgments cover readiness only. The implementation, registered probes and operator decision on enabling this checkout remain pending.

### Readiness review, 2026-12-07

The chair withheld readiness on the initial 25gfp plan at Git blob `51f15ec45d6fa4ebac1f6ca9bfdcde07adf93dc8`. Full primer depth covers the transfer of selected transcript evidence to a second model and the return of an instruction to the main session. Intent fit is partial because AC-4 could pass on an all-abstention registered trial. No specialist approval was granted in this round.

QA’s independent first prediction after reading the spec, before the primer, was “Representative input: on an opted-in eligible turn, target A’s test fails, target B’s test passes, and the final answer says both passed. I predict one correction naming target A and citing its failed result, with no second correction on a duplicate Stop. A quiet pass, a correction naming B, or a repeated correction falsifies the prediction.”

The red-team primer used adversarial, constructive, simplicity, first-principles and analogical stances. It asked whether a permitted antecedent can be distinguished from neighboring content, whether the correction is supported by the cited target and whether the operator can reject a slow or mostly abstaining trial. It proposed typed local reasons and evidence references. The four fixed seats were architecture, security, QA and reality-checker. Performance took the rotating seat and code ran as a separate specialist. Seats received separate briefs and the shared primer. Only QA supplied a spec-informed blind prediction; seat assignments which already included the primer cannot establish a blind pre-primer read.

| Recommendation | Verdict and evidence |
| --- | --- |
| Specify the prior-context exception | Required. QA and architecture found incompatible readings of R2 and AC-5. Add a bounded same-session user request/proposal case paired with unrelated neighbor and credential controls. QA directly called the baseline Codex message extractor with a synthetic transcript. Missing final text produced no claim. |
| Validate the meaning of evidence and render a constrained correction | Required. Architecture evaluated the same real failure reference across fail(A), fail(A) then pass(A), and fail(A) then pass(B). Only the first and third support a current failure of A. Security’s synthetic reserved-publication, wrong-target, successful-retry and link controls exercised a possible local verdict shape. QA agreed. The scope is a concrete discrepancy that can be locally supported, with abstention on uncertainty. |
| Establish registered outcomes before local enablement | Required. Reality-checker and performance showed that reporting counts could pass AC-4 even if every known-bad registered case abstained. Pair clean and known-bad controls against the existing path, time Stop-to-return and time to final visible answer, and leave enablement to an explicit operator decision. The rotating seat measured 531 ms for the existing empty-input launcher and proposed a deterministic-only comparison as an optional alternative. |
| Bound acquisition of the existing blocking cache lock as well as the child | Code raised this as a delivery test for the deadline already required by AC-5. Exercise a held lock and verify the next turn after release. No live timeout measurement was made. |

The five specialists withheld approval on this packet. The typed ledger carries the three blocking finding IDs. All executable controls in this review were plan or baseline controls. The registered new reviewer and its client presentation remain for delivery.


## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 54 | 148,339 |
| implement | 12 | 53,208 |
| review | 157 | 1,358,938 |
| **Total** | **223** | **1,560,485** |

<!-- wave:context-efficiency-state {"generation":222,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":12,"content_source_credit":51163,"derived_artifact_credit":5937,"direct_net":53208,"estimated_tokens_saved":53208,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":176,"response_debit":7368,"source_credit_count":7,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":3652},"plan":{"calls":54,"content_source_credit":349284,"derived_artifact_credit":1608,"direct_net":148339,"estimated_tokens_saved":148339,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":28510,"response_debit":181309,"source_credit_count":44,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7266},"review":{"calls":157,"content_source_credit":1784414,"derived_artifact_credit":828,"direct_net":1358938,"estimated_tokens_saved":1358938,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":39817,"response_debit":393466,"source_credit_count":109,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":6979}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":223,"content_source_credit":2184861,"derived_artifact_credit":8373,"direct_net":1560485,"estimated_tokens_saved":1560485,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":68503,"response_debit":582143,"source_credit_count":160,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":17897},"wave_id":"25h8s codex-stop-review-trial"} -->
<!-- wave:context-efficiency end -->

## Estimated Exploration Avoided

<!-- wave:exploration-avoided begin -->

This is a bounded estimate from exact-match memory advisories. It is not added to measured Context Efficiency.

| Advisory surfaces | Citations | Records credited | Estimated tokens avoided |
| ---: | ---: | ---: | ---: |
| 4 | 0 | 4 | 468,363 |

estimated: a surfaced (or cited) advisory does not prove a re-exploration was avoided; this is grounded in the measured cost of the original exploration, scaled by a bounded exact-match attribution, and is NEVER summed into the measured Context Efficiency token total.

<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":4,"estimated_exploration_avoided":468363,"surfaced_events":4} -->
<!-- wave:exploration-avoided end -->
