# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-12-16
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `268n4 recognize-test-result-summaries`
Title: Recognize Test Result Summaries

## Objective

Operators get the same quiet check for equivalent test reports in a table, list or sentence. A discussion of possible results should not interrupt the session.

## Specs

Spec ID: `268n3-enh recognize-test-result-summaries`
Spec Status: `implemented`

## Participants

- Coordinator: Coordinator
- Write-owning roles: Implementer
- Requested review lanes: qa-reviewer, security-reviewer
- Required review lanes: code-reviewer, qa-reviewer, security-reviewer

Completed At: 2026-12-17

## Wave Summary

Wave `268n4 recognize-test-result-summaries` (Recognize Test Result Summaries) delivered one spec: Recognize test reports across writing styles.

Intent outcome: achieved for the demonstrated forms. Both host fixtures recognize the same direct statements, lists and tables, preserve earlier evidence and exclude explicit examples. Paired replay recovered the 268n2 table with earlier-turn backing. The additional prompt arose on an accurate report whose run lacked a matching action fact. More recognition did not establish improved quality.

**Specs delivered:**

- **Recognize test reports across writing styles** (`268n3-enh recognize-test-result-summaries`) — AC-1, AC-2 and AC-3 completed.

## Watchpoints

- Watchpoint — keep evidence semantics, consent and the runtime budget intact.

## Finding Synthesis

<!-- wave:finding-synthesis begin -->
| Current finding | Disposition | Open block | Repair | Approval recheck |
| --- | --- | --- | --- | --- |
| test-report-attribution | do_now | no | completed | — |

*Machine review state — 1 findings; current: do_now 1, maybe_later 0, dont_do_later 0, not_issue 0*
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
| security-reviewer | readiness | approved | security-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| security-reviewer | delivery | approved | security-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| operator-signoff | delivery | approved | operator authorized closure after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
<!-- wave:review-status end -->

- operator-signoff: <approved when operator confirms closure>

## Dependencies

- No external wave dependencies. Declare intra-wave dependencies with a `Depends On:` line containing full backticked spec IDs in each roster entry under `## Specs`.

## Review Checkpoints

### Current delivery assessment

2026-12-16: Intent outcome: achieved for the demonstrated forms. Both host fixtures recognize the same direct statements, lists and tables, preserve earlier evidence and exclude explicit examples. Paired replay recovered the 268n2 table with earlier-turn backing. The additional prompt arose on an accurate report whose run lacked a matching action fact. More recognition did not establish improved quality.

### Historical replay

Seven days ending 2026-12-17 05:12 UTC. The public trigger replay includes additional roles and a wider fallback window. For a paired comparison use project main transcripts with the project working-directory filter, exclude continued turns, and run the same span through `turn_facts`, `recognize_claims`, `back_claims` and `decide`. Match by local path, turn and reply digest in memory. All 239 observations matched across revisions. No transcript sample was saved.

| Host | Replies | Replies with test claims before / after | Would prompt for any claim before / after |
| --- | ---: | ---: | ---: |
| Claude | 156 | 8 / 8 | 4 / 4 |
| Codex | 83 | 10 / 17 | 2 / 3 |

Hand check found eight newly recognized replies and an additional suite claim in a reply that already reported focused tests. A research discussion of false claims stopped counting. The only changed decision was an unnecessary interruption. The transcript held a passing result with 14,198 tests and 17 skips, but the record had no corresponding test fact. Evaluate wrapper attribution separately. The sample cannot estimate general precision or recall.

### Review history

The first full run exceeded the one-second stress limit for dense third-party verbs. Moving subject checks before result context reduced the direct probe to about 0.25 seconds. The full rerun passed with 14,232 tests and 17 skips.

Independent reviewers found that a comma hid explicit attribution. Both attribution variants and the historical row with comma-separated totals are now excluded. A current result followed by a separate first-person next step still counts. All paired replay decisions stayed unchanged after the repair.

### Honest assessments

- 2026-12-16, implementation — The suite passed after optimizing dense inputs. Paired replay showed one additional unnecessary prompt. Execution evidence alone cannot verify counts or success.
- 2026-12-16, review — Partial. Independent reviewers demonstrated an attribution error when a comma followed the result.
- 2026-12-16, re-review — Code, QA and security independently verified the correction and approved. The full rerun passed with 14,232 tests and 17 skips. The 239 paired observations were unchanged by this correction. Operator signoff remains pending.

- 2026-12-17, whole-wave close — No further gaps in the scoped recognition change. The receipt covers 14,232 tests. The scanner excluded 57 binary files. The lint advisory quotes a recognition example in AC-1. The extra interruption from missing execution evidence remains a separate follow-up.

### Retrospective

Keep comma-separated attribution and positive controls together. Regression tests already encode this lesson and the operator guide records the evidence boundary. No additional memory candidate is needed.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 93 | 0 |
| implement | 8 | 8,041 |
| review | 47 | 14,156 |
| **Total** | **148** | **22,197** |

<!-- wave:context-efficiency-state {"generation":76,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":8,"content_source_credit":6532,"derived_artifact_credit":0,"direct_net":8041,"estimated_tokens_saved":8041,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":91,"response_debit":2136,"source_credit_count":1,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":3736},"plan":{"calls":93,"content_source_credit":410653,"derived_artifact_credit":2437,"direct_net":-177433,"estimated_tokens_saved":0,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":8729,"response_debit":589060,"source_credit_count":30,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7266},"review":{"calls":47,"content_source_credit":245417,"derived_artifact_credit":1075,"direct_net":14156,"estimated_tokens_saved":14156,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":10774,"response_debit":228945,"source_credit_count":32,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7383}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":148,"content_source_credit":662602,"derived_artifact_credit":3512,"direct_net":-155236,"estimated_tokens_saved":22197,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":19594,"response_debit":820141,"source_credit_count":63,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":18385},"wave_id":"268n4 recognize-test-result-summaries"} -->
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
