# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-12-22
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `26qmy sandboxed-setup-with-cached-models`
Title: Sandboxed Setup With Cached Models

## Objective

After pulling changes, developers can refresh a full-precision index with valid local models when their sandbox blocks CoreML compilation. When no compatible executor works, setup preserves the index and explains how to recover safely.

## Specs

Spec ID: `26qm7-bug reuse-cached-models-for-sandboxed-reembedding`
Spec Status: `implemented`

Spec ID: `26qm8-bug explain-coreml-write-failures-during-setup`
Spec Status: `implemented`
Depends On: `26qm7-bug reuse-cached-models-for-sandboxed-reembedding`

## Participants

- Coordinator: Wave Coordinator
- Write-owning roles: Framework engineer, technical writer and QA
- Requested review lanes: code-reviewer, qa-reviewer, architecture-reviewer, docs-contract-reviewer, security-reviewer, performance-reviewer
- Required review lanes: code-reviewer, qa-reviewer, architecture-reviewer, docs-contract-reviewer, performance-reviewer, security-reviewer

Completed At: 2026-12-23

## Wave Summary

Wave `26qmy sandboxed-setup-with-cached-models` (Sandboxed Setup With Cached Models) delivered two specs: Update a full-precision index from cached models inside a sandbox and Explain CoreML write failures during setup.

Intent outcome: Achieved for 26qm7, 26qm8 and the wave objective in the tested conditions. QA confirmed evidence for all nine required criteria. On Apple Silicon with a simulated CoreML SaveModel error and real CPU inference, five changed vectors matched the reference and 193 were preserved. New processes found the edits. A repeat opened no inference sessions. The original Seatbelt and ONNX Runtime 1.27 combination was unavailable. The native reranker signal 11 also occurred on 1.66.0. The isolated process contained it and retrieval continued on CPU.

- Full delivery Council passed after repair. The chair reconciled the red-team primer with architecture, security, QA, reality and rotating docs-contract reviews. Code and performance also passed. Earlier disagreement about mixed errors was resolved through executable replays and a focused second review of secondary-provider messages. The chair reproduced the loss of ENOSPC under mutation on four secondary fixtures. No deferrals or open findings remain.
- Docs-contract review checked seven project and seed guidance blocks against the exact fingerprint, single retry and idle-writer requirements. The final default suite reported 14,575 tests across 283 files with 44 skips.
- Retrospective. Test both error orders and provider changes after a failed retry. A successful second provider cannot supply CPU proof for an earlier failure. Keep session identity through publication. Tests now enforce those rules. Additional compiled artifacts can cost disk space on first use. Prior entries stay intact.
- Release checks on 2026-12-23 passed on the same framework. Default and declared each reported 14,575 tests with 44 skips. Second reported 14,539 with 79 skips. Both comparisons matched, with 35 default-only skips on second. Each profile covered 283 worker files.

**Specs delivered:**

- **Update a full-precision index from cached models inside a sandbox** (`26qm7-bug reuse-cached-models-for-sandboxed-reembedding`) — AC-1, AC-2, AC-3, AC-4 and AC-5 completed. Key decisions: Prioritize valid caches with changed inputs; Reuse compatible execution first, then verify CPU full for this failure.
- **Explain CoreML write failures during setup** (`26qm8-bug explain-coreml-write-failures-during-setup`) — AC-1, AC-2, AC-3 and AC-4 completed. Key decisions: Explain the local failure at the point of action.

## Watchpoints

- Watchpoint for 1.66.1. Verify a real refresh on Apple Silicon. An already-current index skips the failure.
- Framework engineer owns shared provider files first. QA handles fixtures and disposable launcher runs. The technical writer owns guidance. Keep review independent of authors.

## Finding Synthesis

<!-- wave:finding-synthesis begin -->
| Current finding | Disposition | Open block | Repair | Approval recheck |
| --- | --- | --- | --- | --- |
| 26qmy-probe | do_now | no | completed | code-reviewer, qa-reviewer, architecture-reviewer, docs-contract-reviewer, performance-reviewer |
| 26qmy-refusal | do_now | no | completed | code-reviewer, docs-contract-reviewer |
| 26qmy-scratch | do_now | no | completed | code-reviewer, security-reviewer |
| 26qmy-session | do_now | no | completed | qa-reviewer, architecture-reviewer |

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
| performance-reviewer | readiness | approved | performance-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| performance-reviewer | delivery | approved | performance-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| security-reviewer | readiness | approved | security-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| security-reviewer | delivery | approved | security-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| operator-signoff | delivery | approved | operator authorized closure after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
<!-- wave:review-status end -->

- operator-signoff: <approved when operator confirms closure>

## Dependencies

- No external wave dependency. Diagnostics consume the verified execution outcome from 26qm7.

## Review Checkpoints

### Current delivery assessment

2026-12-23: Intent outcome: Achieved for 26qm7, 26qm8 and the wave objective in the tested conditions. QA confirmed evidence for all nine required criteria. On Apple Silicon with a simulated CoreML SaveModel error and real CPU inference, five changed vectors matched the reference and 193 were preserved. New processes found the edits. A repeat opened no inference sessions. The original Seatbelt and ONNX Runtime 1.27 combination was unavailable. The native reranker signal 11 also occurred on 1.66.0. The isolated process contained it and retrieval continued on CPU.

- Full delivery Council passed after repair. The chair reconciled the red-team primer with architecture, security, QA, reality and rotating docs-contract reviews. Code and performance also passed. Earlier disagreement about mixed errors was resolved through executable replays and a focused second review of secondary-provider messages. The chair reproduced the loss of ENOSPC under mutation on four secondary fixtures. No deferrals or open findings remain.
- Docs-contract review checked seven project and seed guidance blocks against the exact fingerprint, single retry and idle-writer requirements. The final default suite reported 14,575 tests across 283 files with 44 skips.
- Retrospective. Test both error orders and provider changes after a failed retry. A successful second provider cannot supply CPU proof for an earlier failure. Keep session identity through publication. Tests now enforce those rules. Additional compiled artifacts can cost disk space on first use. Prior entries stay intact.
- Release checks on 2026-12-23 passed on the same framework. Default and declared each reported 14,575 tests with 44 skips. Second reported 14,539 with 79 skips. Both comparisons matched, with 35 default-only skips on second. Each profile covered 283 worker files.

### History

- QA corrected the initial assessment to partial. Combined failures dropped the local diagnosis. The probe could write through a redirected temporary path and a replacement CPU session could publish. Independent rechecks covered four recorded findings, including refusal after a different retry failure.

- Initial delivery used a full adversarial primer. Code, QA, architecture, security, performance, reality and the rotating docs-contract seat challenged mixed errors, scratch ownership and worker identity. All supported repair. The coordinator accepted QA’s correction to the initial assessment. The native setup replay injected the save failure on macOS 27.3 and ran actual CPU inference. The original Seatbelt runtime remains untested.

- Prepare wave passed on receipt ca1d2536dafe95cb8c04 with six specialist approvals and council-readiness. The local CPU fallback must preserve the recorded class through actual worker execution and publication.
- Allocation uses independent host workers for probe isolation, compiled cache safety, native reproduction and guidance. The coordinator owns setup integration, indexer and acceptance checks. The existing uv 0.13.10 pin remains by operator direction.

- Product-owner admission review endorsed both changes. Added coverage for SaveModel without a denial code, single-layer edits, distinct models and native execution.
- Plan review chose scoped CPU full only when the local auto path cannot save a CoreML model and compatibility is proven. Preserve the guard and refuse otherwise. No user decision on the execution path remains.
- Readiness uses a full primer for the model, filesystem and publication boundaries.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 521 | 512,326 |
| implement | 298 | 2,535,152 |
| review | 751 | 789,997 |
| **Total** | **1,570** | **3,837,475** |

<!-- wave:context-efficiency-state {"generation":1073,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":298,"content_source_credit":3864274,"derived_artifact_credit":0,"direct_net":2535152,"estimated_tokens_saved":2535152,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":9290,"response_debit":1325861,"source_credit_count":119,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":6029},"plan":{"calls":521,"content_source_credit":3011973,"derived_artifact_credit":4561,"direct_net":512326,"estimated_tokens_saved":512326,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":19119,"response_debit":2492437,"source_credit_count":115,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7348},"review":{"calls":751,"content_source_credit":5067664,"derived_artifact_credit":2099,"direct_net":789997,"estimated_tokens_saved":789997,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":34378,"response_debit":4252787,"source_credit_count":160,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7399}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":1570,"content_source_credit":11943911,"derived_artifact_credit":6660,"direct_net":3837475,"estimated_tokens_saved":3837475,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":62787,"response_debit":8071085,"source_credit_count":394,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":20776},"wave_id":"26qmy sandboxed-setup-with-cached-models"} -->
<!-- wave:context-efficiency end -->

## Estimated Exploration Avoided

<!-- wave:exploration-avoided begin -->

This is a bounded estimate from exact-match memory advisories. It is not added to measured Context Efficiency.

| Advisory surfaces | Citations | Records credited | Estimated tokens avoided |
| ---: | ---: | ---: | ---: |
| 28 | 0 | 17 | 13,231,850 |

estimated: a surfaced (or cited) advisory does not prove a re-exploration was avoided; this is grounded in the measured cost of the original exploration, scaled by a bounded exact-match attribution, and is NEVER summed into the measured Context Efficiency token total.

<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":17,"estimated_exploration_avoided":13231850,"surfaced_events":28} -->
<!-- wave:exploration-avoided end -->
