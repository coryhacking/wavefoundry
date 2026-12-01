# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-11-30
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `24vco engineering-boundary-decisions`
Title: Engineering Boundary Decisions

## Objective

Maintainers can explain who owns shared state, verify authority where a protected operation writes, and understand consequential constraints in new code.

## Specs

Spec ID: `24vcn-enh ownership-authority-and-code-comments`
Spec Status: `implemented`

## Participants

- Coordinator: wave coordinator
- Write-owning roles: implementer and fixture QA
- Requested review lanes: architecture-reviewer, security-reviewer, code-reviewer, qa-reviewer, docs-contract-reviewer
- Required review lanes: code-reviewer, qa-reviewer, architecture-reviewer, docs-contract-reviewer, security-reviewer

Completed At: 2026-12-01

## Wave Summary

Wave `24vco` (Engineering Boundary Decisions) delivered one spec: Review state ownership, authority and comments in new code.

Intent outcome: achieved in the matched tasks. Both installed variants selected a sound ownership design, used the short path on the settled change, and checked caller and persistent state on the disposable sink. The wrong decision in the read-only control establishes no downstream write. The revised implementer also explained the recovery consequence in new code. Both test sets detected reversed ordering. Existing comments and five customized target surfaces survived. See the [matched observations](evidence/result.md) and [upgrade replay](evidence/verify_upgrade.py).


The cold QA reviewer predicted that a valid receipt for A would approve A. A valid receipt for B would leave A pending with zero writes to A. Any intermediate write to A during the denied request falsifies the prediction, including one later restored. The full-depth primer showed that the successful control also needs a visible permission decision before its first protected write. Independent readers scored both chronologies and rejected a final-state-only comparison.

The four fixed seats, rotating docs-contract seat, code specialist and chair reviewed the plan. The rotating seat proposed calibrating the observer with the authorized control first. After the carrier amendment, all five specialists and a fresh chair verified the 12 declared paths, the conditional security helper and customized reconciliation against receipt `d2fd2c8ba721f0848f95`. The chair found the spec and wave intent testable through caller-visible concurrency, an ordered policy decision, a reader's account of a retained constraint and matched installed trials. Those delivery observations remain pending.

Retained for replay and independent inspection: [journal.py](evidence/journal.py), [ownership.py](evidence/ownership.py), [result.md](evidence/result.md), [scope.py](evidence/scope.py), [scope_history.py](evidence/scope_history.py), [store.py](evidence/store.py), [test_journal.py](evidence/test_journal.py), [upgrade-inputs.patch](evidence/upgrade-inputs.patch), [verify_upgrade.py](evidence/verify_upgrade.py).

**Specs delivered:**

- **Review state ownership, authority and comments in new code** (`24vcn-enh ownership-authority-and-code-comments`) — AC-1, AC-2, AC-3 and AC-4 completed. Key decisions: Adapt the existing writing and review roles.

## Watchpoints

- Watchpoint — limit comment guidance to newly written code. Preserve existing comments unless the work makes one inaccurate.

## Finding Synthesis

<!-- wave:finding-synthesis begin -->
| Current finding | Disposition | Open block | Repair | Approval recheck |
| --- | --- | --- | --- | --- |
| decision-write-order | do_now | no | completed | docs-contract-reviewer |
| upgrade-replay-route | do_now | no | completed | docs-contract-reviewer |

*Machine review state — 2 findings; current: do_now 2, maybe_later 0, dont_do_later 0, not_issue 0*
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

Intent outcome: achieved in the matched tasks. Both installed variants selected a sound ownership design, used the short path on the settled change, and checked caller and persistent state on the disposable sink. The wrong decision in the read-only control establishes no downstream write. The revised implementer also explained the recovery consequence in new code. Both test sets detected reversed ordering. Existing comments and five customized target surfaces survived. See the [matched observations](evidence/result.md) and [upgrade replay](evidence/verify_upgrade.py).


The cold QA reviewer predicted that a valid receipt for A would approve A. A valid receipt for B would leave A pending with zero writes to A. Any intermediate write to A during the denied request falsifies the prediction, including one later restored. The full-depth primer showed that the successful control also needs a visible permission decision before its first protected write. Independent readers scored both chronologies and rejected a final-state-only comparison.

The four fixed seats, rotating docs-contract seat, code specialist and chair reviewed the plan. The rotating seat proposed calibrating the observer with the authorized control first. After the carrier amendment, all five specialists and a fresh chair verified the 12 declared paths, the conditional security helper and customized reconciliation against receipt `d2fd2c8ba721f0848f95`. The chair found the spec and wave intent testable through caller-visible concurrency, an ordered policy decision, a reader's account of a retained constraint and matched installed trials. Those delivery observations remain pending.

Retained for replay and independent inspection: [journal.py](evidence/journal.py), [ownership.py](evidence/ownership.py), [result.md](evidence/result.md), [scope.py](evidence/scope.py), [scope_history.py](evidence/scope_history.py), [store.py](evidence/store.py), [test_journal.py](evidence/test_journal.py), [upgrade-inputs.patch](evidence/upgrade-inputs.patch), [verify_upgrade.py](evidence/verify_upgrade.py).

### Independent delivery review

All five required specialists approved the repaired delivery. The initial review withheld approval because final rows alone could conceal a temporary write and the published upgrade check failed after verification dates changed. A fresh observer on the unchanged sink saw permission before the blue insert and zero SQL during the green denial. An authorized rollback calibration made the discarded insert visible. The earlier worker reports establish their original replies and readbacks.

On a customized post-extraction target, the ordinary Upgrade Wavefoundry entry led a fresh worker to the five applicable files among 105 inputs. Independent replay verified one insertion in each, preservation of local content and metadata, and byte-identical results across two renders. Both findings have fresh docs-contract reverification. Operator signoff remains pending.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 219 | 0 |
| implement | 8 | 2,597 |
| review | 115 | 0 |
| **Total** | **342** | **2,597** |

<!-- wave:context-efficiency-state {"generation":152,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":8,"content_source_credit":6600,"derived_artifact_credit":0,"direct_net":2597,"estimated_tokens_saved":2597,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":238,"response_debit":7311,"source_credit_count":3,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":3546},"plan":{"calls":219,"content_source_credit":293017,"derived_artifact_credit":2842,"direct_net":-1040502,"estimated_tokens_saved":0,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":12768,"response_debit":1330636,"source_credit_count":65,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7043},"review":{"calls":115,"content_source_credit":326553,"derived_artifact_credit":1204,"direct_net":-215277,"estimated_tokens_saved":0,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":13927,"response_debit":536086,"source_credit_count":52,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":6979}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":342,"content_source_credit":626170,"derived_artifact_credit":4046,"direct_net":-1253182,"estimated_tokens_saved":2597,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":26933,"response_debit":1874033,"source_credit_count":120,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":17568},"wave_id":"24vco engineering-boundary-decisions"} -->
<!-- wave:context-efficiency end -->

## Estimated Exploration Avoided

<!-- wave:exploration-avoided begin -->

This is a bounded estimate from exact-match memory advisories. It is not added to measured Context Efficiency.

| Advisory surfaces | Citations | Records credited | Estimated tokens avoided |
| ---: | ---: | ---: | ---: |
| 4 | 0 | 2 | 5,272,196 |

estimated: a surfaced (or cited) advisory does not prove a re-exploration was avoided; this is grounded in the measured cost of the original exploration, scaled by a bounded exact-match attribution, and is NEVER summed into the measured Context Efficiency token total.

<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":2,"estimated_exploration_avoided":5272196,"surfaced_events":4} -->
<!-- wave:exploration-avoided end -->
