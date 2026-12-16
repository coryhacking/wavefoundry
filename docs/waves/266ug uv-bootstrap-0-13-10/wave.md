# Wave Record

Owner: Engineering
Status: paused
Last verified: 2026-12-15
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `266ug uv-bootstrap-0-13-10`
Title: Refresh the uv bootstrap pin

## Objective

Fresh installs without uv receive the eligible, hash-verified bootstrap release. Existing installations keep their current uv during ordinary setup.

## Specs

Spec ID: `265lh-maint refresh-uv-bootstrap-pin`
Spec Status: `planned`

## Participants

- Coordinator: Coordinator
- Write-owning roles: Implementer
- Requested review lanes: release-reviewer, security-reviewer
- Required review lanes: code-reviewer, release-reviewer, security-reviewer

## Wave Summary

Paused by operator decision. Release 1.60.0 retains the field-tested 0.13.7 pin. The candidate changes were reverted. Reassess eligibility before resuming.

## Watchpoints

- Watchpoint — verify the complete wheel inventory before packaging.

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
| council-delivery | delivery | pending | no current executed approval | record approval evidence for council-delivery |
| code-reviewer | readiness | approved | code-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| code-reviewer | delivery | pending | no current executed approval | record approval evidence for code-reviewer |
| release-reviewer | readiness | approved | release-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| release-reviewer | delivery | pending | no current executed approval | record approval evidence for release-reviewer |
| security-reviewer | readiness | approved | security-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| security-reviewer | delivery | pending | no current executed approval | record approval evidence for security-reviewer |
| operator-signoff | delivery | pending | no current executed approval | record approval evidence for operator-signoff |
<!-- wave:review-status end -->

- operator-signoff: <approved when operator confirms closure>

## Dependencies

- No external wave dependencies. Declare intra-wave dependencies with a `Depends On:` line containing full backticked spec IDs in each roster entry under `## Specs`.

## Review Checkpoints

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 77 | 0 |
| implement | 3 | 3,174 |
| **Total** | **80** | **3,174** |

<!-- wave:context-efficiency-state {"generation":15,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":3,"content_source_credit":0,"derived_artifact_credit":0,"direct_net":3174,"estimated_tokens_saved":3174,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":32,"response_debit":530,"source_credit_count":0,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":3736},"plan":{"calls":77,"content_source_credit":299891,"derived_artifact_credit":2463,"direct_net":-98792,"estimated_tokens_saved":0,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":3297,"response_debit":405115,"source_credit_count":43,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7266}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":80,"content_source_credit":299891,"derived_artifact_credit":2463,"direct_net":-95618,"estimated_tokens_saved":3174,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":3329,"response_debit":405645,"source_credit_count":43,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":11002},"wave_id":"266ug uv-bootstrap-0-13-10"} -->
<!-- wave:context-efficiency end -->

<!-- wave:exploration-avoided begin -->
<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":0,"estimated_exploration_avoided":0,"surfaced_events":0} -->
<!-- wave:exploration-avoided end -->
