# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-11-28
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `24l51 install-coverage-and-scan-recovery`
Title: Install Coverage And Scan Recovery

## Objective

Installers can verify the required full secrets baseline even when it finds nothing. Operators facing an outstanding scan failure can identify the appropriate recovery command and distinguish pinned scanner assets from incomplete scans.

## Changes

Spec ID: `24kri-bug audit-install-scan-baseline-and-guarded-edits`
Spec Status: `implemented`

Spec ID: `24lft-bug explain-scan-recovery-and-verify-packaged-assets`
Spec Status: `implemented`

## Participants

- Coordinator: Engineering
- Write-owning roles: implementer, technical-writer
- Requested review lanes: qa-reviewer, security-reviewer
- Required review lanes: code-reviewer, qa-reviewer, architecture-reviewer, docs-contract-reviewer, security-reviewer

Completed At: 2026-11-28

## Wave Summary

Wave `24l51` (Install Coverage And Scan Recovery) delivered two changes: Verify install policy and full-scan baseline and Make scanner recovery and packaged binary verification actionable.

Intent outcome: achieved in disposable target repositories. The public audit accepted a clean completed full scan and retained the evidence across cache loss. It rejected absent, incremental-only, incomplete and stale-rule observations. An incremental scan retried outstanding files. Intact packaged assets received an integrity notice and substituted bytes remained actionable. These checks establish the behavior in the fixtures; downstream installation time has not been measured.

**Changes delivered:**

- **Verify install policy and full-scan baseline** (`24kri-bug audit-install-scan-baseline-and-guarded-edits`) — AC-1, AC-2, AC-3 and AC-4 completed. Key decisions: Keep inventory in the existing summary; Use the producer’s full-run scope, completeness and rule identity.
- **Make scanner recovery and packaged binary verification actionable** (`24lft-bug explain-scan-recovery-and-verify-packaged-assets`) — AC-1, AC-2 and AC-3 completed. Key decisions: Recommend explicit incremental recovery; Keep provenance and scan coverage distinct.

## Watchpoints

- Coordinate the two changes at the scanner evidence boundary. Preserve existing completed logs and distinguish recorded full coverage from a clean-tree assertion. Test distinct framework and target roots, cache loss, stale rules and retryable versus fixed-limit failures.

## Finding Synthesis

<!-- wave:finding-synthesis begin -->
| Current finding | Disposition | Open block | Repair | Approval recheck |
| --- | --- | --- | --- | --- |
| 24l51-ARCH-2 | do_now | no | completed | — |
| 24l51-CODE-1 | do_now | no | completed | — |

*Machine review state — 2 findings; current: do_now 2, maybe_later 0, dont_do_later 0, not_issue 0*
<!-- wave:finding-synthesis end -->

## Review Evidence

<!-- wave:review-status begin -->
| Signoff | Phase | State | Why | Next action |
| --- | --- | --- | --- | --- |
| council-readiness | readiness | approved | current executed approval by coryhacking follows every affected repair (local account: coryhacking) | none |
| code-reviewer | readiness | approved | current executed approval by coryhacking follows every affected repair (local account: coryhacking) | none |
| code-reviewer | delivery | approved | current executed approval by coryhacking, not receipt-bound, follows every affected repair (local account: coryhacking) | none |
| qa-reviewer | readiness | approved | current executed approval by coryhacking follows every affected repair (local account: coryhacking) | none |
| qa-reviewer | delivery | approved | current executed approval by coryhacking, not receipt-bound, follows every affected repair (local account: coryhacking) | none |
| architecture-reviewer | readiness | approved | current executed approval by coryhacking follows every affected repair (local account: coryhacking) | none |
| architecture-reviewer | delivery | approved | current executed approval by coryhacking, not receipt-bound, follows every affected repair (local account: coryhacking) | none |
| docs-contract-reviewer | readiness | approved | current executed approval by coryhacking follows every affected repair (local account: coryhacking) | none |
| docs-contract-reviewer | delivery | approved | current executed approval by coryhacking, not receipt-bound, follows every affected repair (local account: coryhacking) | none |
| security-reviewer | readiness | approved | current executed approval by coryhacking follows every affected repair (local account: coryhacking) | none |
| security-reviewer | delivery | approved | current executed approval by coryhacking, not receipt-bound, follows every affected repair (local account: coryhacking) | none |
| operator-signoff | delivery | approved | current executed approval by coryhacking, not receipt-bound, follows every affected repair (local account: coryhacking) | none |
<!-- wave:review-status end -->

- operator-signoff: <approved when operator confirms closure>

## Dependencies

- No external wave dependencies. Declare intra-wave dependencies with a `Depends On:` line containing full backticked change ids in each change's block under `## Changes`.

## Review Checkpoints

Closure retrospective. Install evidence and scan coverage must survive interrupted writes. The install and asset verification regression tests exercise those cases. Memory review proposed no new records. The wave evidence and canonical guidance retain the lesson.

2026-11-28: Intent outcome: achieved in disposable target repositories. The public audit accepted a clean completed full scan and retained the evidence across cache loss. It rejected absent, incremental-only, incomplete and stale-rule observations. An incremental scan retried outstanding files. Intact packaged assets received an integrity notice and substituted bytes remained actionable. These checks establish the behavior in the fixtures; downstream installation time has not been measured.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 154 | 1,800,897 |
| implement | 82 | 2,902,637 |
| review | 51 | 1,515,301 |
| **Total** | **287** | **6,218,835** |

<!-- wave:context-efficiency-state {"generation":133,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":82,"content_source_credit":3006546,"derived_artifact_credit":0,"direct_net":2902637,"estimated_tokens_saved":2902637,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":2116,"response_debit":106378,"source_credit_count":45,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":4585},"plan":{"calls":154,"content_source_credit":2318485,"derived_artifact_credit":13178,"direct_net":1800897,"estimated_tokens_saved":1800897,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":6752,"response_debit":530828,"source_credit_count":84,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":6814},"review":{"calls":51,"content_source_credit":1637944,"derived_artifact_credit":1732,"direct_net":1515301,"estimated_tokens_saved":1515301,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":13572,"response_debit":117732,"source_credit_count":42,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":6929}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":287,"content_source_credit":6962975,"derived_artifact_credit":14910,"direct_net":6218835,"estimated_tokens_saved":6218835,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":22440,"response_debit":754938,"source_credit_count":171,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":18328},"wave_id":"24l51 install-coverage-and-scan-recovery"} -->
<!-- wave:context-efficiency end -->

## Estimated Exploration Avoided

<!-- wave:exploration-avoided begin -->

This is a bounded estimate from exact-match memory advisories. It is not added to measured Context Efficiency.

| Advisory surfaces | Citations | Records credited | Estimated tokens avoided |
| ---: | ---: | ---: | ---: |
| 6 | 0 | 5 | 2,985,350 |

estimated: a surfaced (or cited) advisory does not prove a re-exploration was avoided; this is grounded in the measured cost of the original exploration, scaled by a bounded exact-match attribution, and is NEVER summed into the measured Context Efficiency token total.

<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":5,"estimated_exploration_avoided":2985350,"surfaced_events":6} -->
<!-- wave:exploration-avoided end -->
