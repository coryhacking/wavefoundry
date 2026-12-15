# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-12-14
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `25ykh single-stop-coordinator`
Title: Single Stop Coordinator

## Objective

Claude and Codex each run one managed Stop command with shared capture, projection and index maintenance. Only the opt-in assessment can request a continuation.

## Specs

Spec ID: `25ykg-enh single-stop-coordinator`
Spec Status: `implemented`

## Participants

- Coordinator: Coordinator
- Write-owning roles: Coordinator
- Requested review lanes: qa-reviewer, architecture-reviewer, security-reviewer
- Required review lanes: code-reviewer, qa-reviewer, architecture-reviewer, docs-contract-reviewer, security-reviewer

Completed At: 2026-12-15

## Wave Summary

Wave `25ykh` (Single Stop Coordinator) delivered one spec: One Wavefoundry Stop command per host.

Intent outcome: Achieved in registered launcher fixtures. QA and the delivery council confirmed all six required criteria and the wave objective after independent repair checks. Each host runs one managed Stop with maintenance independent of assessment. Mixed Codex overrides now stop installation before mutation. Both hosts preserve project wrappers. Abrupt worker exit leaves a retryable claim and a later edit survives recovery. Live host timing, native Windows and live index behavior remain unverified.

**Specs delivered:**

- **One Wavefoundry Stop command per host** (`25ykg-enh single-stop-coordinator`) — AC-1, AC-2, AC-3, AC-4, AC-5 and AC-6 completed. Key decisions: One Claude launcher calling separate tasks in process; Share the implementation and keep host-specific response formats.

## Watchpoints

- Watchpoint — Keep user commands intact and assessment output isolated.

## Finding Synthesis

<!-- wave:finding-synthesis begin -->
| Current finding | Disposition | Open block | Repair | Approval recheck |
| --- | --- | --- | --- | --- |
| 25ykh-guidance | do_now | no | completed | docs-contract-reviewer |
| 25ykh-interrupted-refresh | do_now | no | completed | architecture-reviewer, qa-reviewer |
| 25ykh-owner | do_now | no | completed | security-reviewer, code-reviewer |
| 25ykh-ownership | do_now | no | completed | code-reviewer, qa-reviewer |

*Machine review state — 4 findings; current: do_now 4, maybe_later 0, dont_do_later 0, not_issue 0*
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

### Readiness

2026-12-14 — The full adversarial primer exposed slow Git as a separate risk from exceptions. AC-3 now requires a stall control. QA predicted disabled assessment should still capture and schedule maintenance. All required specialists and the council approved. The coordinator evaluates assessment first and gives Git at most five seconds within the shared budget.

The council and required specialists approved the expanded scope after a second readiness review covering Codex ownership, background refresh and contention.

### Current delivery assessment

2026-12-14: Intent outcome: Achieved in registered launcher fixtures. QA and the delivery council confirmed all six required criteria and the wave objective after independent repair checks. Each host runs one managed Stop with maintenance independent of assessment. Mixed Codex overrides now stop installation before mutation. Both hosts preserve project wrappers. Abrupt worker exit leaves a retryable claim and a later edit survives recovery. Live host timing, native Windows and live index behavior remain unverified.

### Review history

The full red-team primer, architecture, QA, security, documentation and code reviewers agreed to withhold delivery. QA corrected the initial assessment to partial. The rotating best-alternative seat proposed complete launcher recognition and atomic refresh claims. The coordinator adopted both, isolated Claude imports and Git environment, and corrected timeout and projection guidance. Subsequent checks found Claude wrapper loss and a missed mixed-platform conflict alongside an existing managed entry. Reviewers cleared both after further repair. There were no unresolved disagreements.

The fresh council chair passed 22 targeted checks at `515911b4`. Removing stdout isolation failed on both hosts. Delaying capture still allowed one early response. The five specialist approvals and council approval are recorded. On 2026-12-15 the operator reported a promising first install in another project and authorized closure. This early feedback does not establish production behavior.

### Close reconciliation

The docs-contract review identified stale timeout and projection guidance. Independent checks confirmed the corrected 30-second limit and the distinction between immediate Stop projection and the MCP monitor’s quiet period. No new review lanes applied.

The main lesson is to check complete launchers in preview, rendering and verification. The regression tests in `test_fresh_install.py` and `test_honest_account_hook.py` cover mixed ownership and diagnostic wrappers. The architecture guides document recovery after a worker exits, and `test_stop_refresh.py` checks that retry preserves newer edits. These maintained checks and guides capture the lessons without a duplicate memory entry.

The spec progress log records the verification results and local package checksum. The ledger preserves review evidence. The wave folder contains only these records and this summary. Disposable fixtures and logs need no separate retention.

The initial assessment covered registered launcher fixtures. Both hosts ran one managed command with independent maintenance and a single assessment response. The full suite passed. Codex median time rose from 73.4 to 181.3 ms in the unindexed fixture. Native Windows, live host scheduling and indexed checkout latency remain unverified.

### Implementation evidence

The registered launcher tests exercise owner isolation, noisy imports and child processes, delayed Git, opt-out and maintenance failures. The spec records timings and trial counts. The initial 14,174-test result predates the delivery repairs. On 2026-12-15 the final default suite passed 14,181 tests across 273 files with 17 skips. Both compatibility profiles passed all 273 files and their comparisons. Verified receipt `6a48240aa30f657a4113690c13bffa1709d831001016ff1629b4dce911127a27`.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 172 | 0 |
| implement | 332 | 0 |
| review | 170 | 189,093 |
| **Total** | **674** | **189,093** |

<!-- wave:context-efficiency-state {"generation":553,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":332,"content_source_credit":2252611,"derived_artifact_credit":505,"direct_net":-888853,"estimated_tokens_saved":0,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":24426,"response_debit":3121279,"source_credit_count":103,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":3736},"plan":{"calls":172,"content_source_credit":422182,"derived_artifact_credit":2000,"direct_net":-494999,"estimated_tokens_saved":0,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":20129,"response_debit":911774,"source_credit_count":54,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":12722},"review":{"calls":170,"content_source_credit":1087065,"derived_artifact_credit":1714,"direct_net":189093,"estimated_tokens_saved":189093,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":23171,"response_debit":883898,"source_credit_count":65,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7383}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":674,"content_source_credit":3761858,"derived_artifact_credit":4219,"direct_net":-1194759,"estimated_tokens_saved":189093,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":67726,"response_debit":4916951,"source_credit_count":222,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":23841},"wave_id":"25ykh single-stop-coordinator"} -->
<!-- wave:context-efficiency end -->

## Estimated Exploration Avoided

<!-- wave:exploration-avoided begin -->

This is a bounded estimate from exact-match memory advisories. It is not added to measured Context Efficiency.

| Advisory surfaces | Citations | Records credited | Estimated tokens avoided |
| ---: | ---: | ---: | ---: |
| 37 | 0 | 11 | 23,649,659 |

estimated: a surfaced (or cited) advisory does not prove a re-exploration was avoided; this is grounded in the measured cost of the original exploration, scaled by a bounded exact-match attribution, and is NEVER summed into the measured Context Efficiency token total.

<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":11,"estimated_exploration_avoided":23649659,"surfaced_events":37} -->
<!-- wave:exploration-avoided end -->
