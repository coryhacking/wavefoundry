# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-12-23
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `26sw0 sandbox-coreml-retry-recovery`
Title: Sandbox Coreml Retry Recovery

## Objective

Developers can refresh matching full-precision indexes from cached models after a CoreML save failure and a failed attempt to create a working directory. Other failures still protect published data.

## Specs

Spec ID: `26svz-bug coreml-mixed-write-retry-fallback`
Spec Status: `implemented`

## Participants

- Coordinator: Wave Coordinator
- Write-owning roles: Engineering, QA and technical writer
- Requested review lanes: code-reviewer, qa-reviewer, security-reviewer, architecture-reviewer, docs-contract-reviewer
- Required review lanes: code-reviewer, qa-reviewer, architecture-reviewer, docs-contract-reviewer, security-reviewer

Completed At: 2026-12-23

## Wave Summary

Wave `26sw0 sandbox-coreml-retry-recovery` (Sandbox Coreml Retry Recovery) delivered one spec: Recover full-precision setup after mixed CoreML write failures.

Intent outcome: Achieved for 26svz and the wave objective in the tested conditions. QA confirmed both write failure orders and the valid implicit CPU retry. Incremental setup published changed text without changing model identity. Wrong-width, nonfinite and missing rows blocked publication and left SQLite snapshots unchanged. We injected CoreML failures in tests. An Apple Silicon probe separately ran the cached model on CPU. The original Seatbelt environment remains unverified.

- All three required criteria have evidence. The corrected default suite passed with 14,584 tests and 44 skips. Full docs lint passed. The seven recovery passages match.
- The coordinator checked setup, provider policy, indexer and accelerator sources for the same ordering problem. One candidate branch required repair. Independent QA verified the correction. The existing executor checks remain intact.
- Memory preview proposed zero records. The model architecture page and regression tests retain the decision and the failure sequence.

| Targeted mutation | Detecting test | Result |
| --- | --- | --- |
| Restore session inspection before vector validation | test_implicit_retry_rejects_wrong_width and test_implicit_retry_rejects_nan | Both published instead of returning 2. The valid control still passed. |
| Remove eligibility guard | test_verified_cpu_cannot_override_ineligible_retry | Returned 0 instead of 2. |
| Disable mixed recovery | test_private_working_directory_failure_refreshes_changed_full_index | Returned 2 instead of 0. |

**Specs delivered:**

- **Recover full-precision setup after mixed CoreML write failures** (`26svz-bug coreml-mixed-write-retry-fallback`) — AC-1, AC-2 and AC-3 completed. Key decisions: Keep the private retry and recognize only the specific mixed write sequence; Carry explicit eligibility alongside CPU verification.

## Watchpoints

- Watchpoint — separate CPU evidence from fallback permission. Keep other retry failures disqualifying.

## Finding Synthesis

<!-- wave:finding-synthesis begin -->
| Current finding | Disposition | Open block | Repair | Approval recheck |
| --- | --- | --- | --- | --- |
| 26sw0-vectors | do_now | no | completed | code-reviewer, qa-reviewer, architecture-reviewer, docs-contract-reviewer, security-reviewer |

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
| architecture-reviewer | readiness | approved | architecture-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| architecture-reviewer | delivery | approved | architecture-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| docs-contract-reviewer | readiness | approved | docs-contract-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| docs-contract-reviewer | delivery | approved | docs-contract-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| security-reviewer | readiness | approved | security-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| security-reviewer | delivery | approved | security-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| operator-signoff | delivery | approved | operator authorized closure after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
<!-- wave:review-status end -->

- operator-signoff: <approved when operator confirms closure>

## Dependencies

- No external wave dependencies. Declare intra-wave dependencies with a `Depends On:` line containing full backticked spec IDs in each roster entry under `## Specs`.

## Review Checkpoints

### Current delivery assessment

2026-12-23: Intent outcome: Achieved for 26svz and the wave objective in the tested conditions. QA confirmed both write failure orders and the valid implicit CPU retry. Incremental setup published changed text without changing model identity. Wrong-width, nonfinite and missing rows blocked publication and left SQLite snapshots unchanged. We injected CoreML failures in tests. An Apple Silicon probe separately ran the cached model on CPU. The original Seatbelt environment remains unverified.

- All three required criteria have evidence. The corrected default suite passed with 14,584 tests and 44 skips. Full docs lint passed. The seven recovery passages match.
- The coordinator checked setup, provider policy, indexer and accelerator sources for the same ordering problem. One candidate branch required repair. Independent QA verified the correction. The existing executor checks remain intact.
- Memory preview proposed zero records. The model architecture page and regression tests retain the decision and the failure sequence.

| Targeted mutation | Detecting test | Result |
| --- | --- | --- |
| Restore session inspection before vector validation | test_implicit_retry_rejects_wrong_width and test_implicit_retry_rejects_nan | Both published instead of returning 2. The valid control still passed. |
| Remove eligibility guard | test_verified_cpu_cannot_override_ineligible_retry | Returned 0 instead of 2. |
| Disable mixed recovery | test_private_working_directory_failure_refreshes_changed_full_index | Returned 2 instead of 0. |

### Honest assessments

2026-12-23: Implementation. The first pass missed invalid output on implicit fallback. The repaired implementation passed 54 focused tests, full docs lint and the default framework suite. CoreML errors were injected. Native sandbox reproduction remains outside the evidence.

2026-12-23: Review. Five fresh reviewers cleared the repair. The severity advisory refers to the original impact of 26sw0-vectors. Its current synthesis shows completed repair and no open block. The first corrected test run lost its receipt to concurrent review records. A stable rerun produced a matching receipt.

2026-12-23: Close. Confirmed all required criteria, independent post-repair approvals and operator authorization. Default and declared each ran 14,584 tests with 44 skips. Second ran 14,548 with 79 skips after a parallel attempt timed out. Both comparisons passed without exceptions. The preview verified the current receipt. Native sandbox behavior remains unverified.

### History

2026-12-23: Initial review withheld for invalid implicit retry vectors. The first implementation accepted the runtime message before checking output. QA reproduced the defect and the coordinator added failing tests for both cases before repair. No targeted mutant survived.

2026-12-23: Prepare wave — readiness approved by the standard council and five specialist lanes. Independent QA supplied a fresh two-step prediction after the first briefing exposed the primer. QA reproduced the initial refusal with an unchanged SQLite snapshot, successful publication in reverse order and refusal on disk exhaustion.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 414 | 0 |
| implement | 8 | 83,964 |
| review | 340 | 1,541,585 |
| **Total** | **762** | **1,625,549** |

<!-- wave:context-efficiency-state {"generation":385,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":8,"content_source_credit":83436,"derived_artifact_credit":0,"direct_net":83964,"estimated_tokens_saved":83964,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":224,"response_debit":3359,"source_credit_count":1,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":4111},"plan":{"calls":414,"content_source_credit":1594748,"derived_artifact_credit":2909,"direct_net":-490121,"estimated_tokens_saved":0,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":19898,"response_debit":2075228,"source_credit_count":95,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7348},"review":{"calls":340,"content_source_credit":4149062,"derived_artifact_credit":1497,"direct_net":1541585,"estimated_tokens_saved":1541585,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":20326,"response_debit":2610563,"source_credit_count":159,"source_credit_drop_count":0,"structural_source_credit":14516,"workflow_prompt_credit":7399}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":762,"content_source_credit":5827246,"derived_artifact_credit":4406,"direct_net":1135428,"estimated_tokens_saved":1625549,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":40448,"response_debit":4689150,"source_credit_count":255,"source_credit_drop_count":0,"structural_source_credit":14516,"workflow_prompt_credit":18858},"wave_id":"26sw0 sandbox-coreml-retry-recovery"} -->
<!-- wave:context-efficiency end -->

## Estimated Exploration Avoided

<!-- wave:exploration-avoided begin -->

This is a bounded estimate from exact-match memory advisories. It is not added to measured Context Efficiency.

| Advisory surfaces | Citations | Records credited | Estimated tokens avoided |
| ---: | ---: | ---: | ---: |
| 21 | 0 | 9 | 9,374,416 |

estimated: a surfaced (or cited) advisory does not prove a re-exploration was avoided; this is grounded in the measured cost of the original exploration, scaled by a bounded exact-match attribution, and is NEVER summed into the measured Context Efficiency token total.

<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":9,"estimated_exploration_avoided":9374416,"surfaced_events":21} -->
<!-- wave:exploration-avoided end -->
