# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-12-13
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `25w0b arc-record-filename`
Title: Arc Record Filename

## Objective

Operators can find each outcome record by its configured kind while keeping existing IDs and links usable across distributions.

## Specs

Spec ID: `25ugt-enh arc-record-filename`
Spec Status: `implemented`

## Participants

- Coordinator: Coordinator
- Write-owning roles: Implementer
- Requested review lanes: none
- Required review lanes: code-reviewer, qa-reviewer, docs-contract-reviewer

Completed At: 2026-12-13

## Wave Summary

Wave `25w0b` (Arc Record Filename) delivered one spec: Name the arc file after its configured kind.

Intent outcome: Achieved for 25ugt and the wave objective. The arc suite exercised configured names, legacy resume and conflicting identities. All three migrated records matched their pre-move hashes and 19 live references resolve. Native Windows and migration in an external distribution remain unverified.

QA confirmed all three required criteria and the wave objective. No deferrals. Code, QA and docs-contract approved delivery. The council chair confirmed the outcome after a standard red-team primer and review by architecture, security, QA, reality-checker and the rotating docs-contract seat. No material disagreement or blocking findings.

Advisory: verify the full Record ID header before renaming any legacy file. A headerless record can resume under its original name but loses that identity after a rename. All three local records have verified headers. Reviewers recommend an explicit migration precheck and regression test.

**Specs delivered:**

- **Name the arc file after its configured kind** (`25ugt-enh arc-record-filename`) — AC-1, AC-2 and AC-3 completed. Key decisions: Use the installed kind as the basename; Preserve lone legacy records on resume.

## Watchpoints

- Watchpoint: Preserve working tree edits and leave unrelated waves untouched.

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
| council-delivery | delivery | approved | council-chair approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| code-reviewer | readiness | approved | code-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| code-reviewer | delivery | approved | code-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| qa-reviewer | readiness | approved | qa-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| qa-reviewer | delivery | approved | qa-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| docs-contract-reviewer | readiness | approved | docs-contract-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| docs-contract-reviewer | delivery | approved | docs-contract-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| operator-signoff | delivery | approved | operator authorized closure after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
<!-- wave:review-status end -->

- operator-signoff: approved on 2026-12-13 by explicit closure request.

## Dependencies

- No external wave dependencies. Declare intra-wave dependencies with a `Depends On:` line containing full backticked spec IDs in each roster entry under `## Specs`.

## Review Checkpoints

### Current delivery assessment

2026-12-13: Intent outcome: Achieved for 25ugt and the wave objective. The arc suite exercised configured names, legacy resume and conflicting identities. All three migrated records matched their pre-move hashes and 19 live references resolve. Native Windows and migration in an external distribution remain unverified.

QA confirmed all three required criteria and the wave objective. No deferrals. Code, QA and docs-contract approved delivery. The council chair confirmed the outcome after a standard red-team primer and review by architecture, security, QA, reality-checker and the rotating docs-contract seat. No material disagreement or blocking findings.

Advisory: verify the full Record ID header before renaming any legacy file. A headerless record can resume under its original name but loses that identity after a rename. All three local records have verified headers. Reviewers recommend an explicit migration precheck and regression test.

### Review history

2026-12-13: Moved a completion note into Progress Log and restored the approved activation instruction. The review tool confirmed the receipt was current. Repeated the primer with generated wave metrics excluded. All final reviewers verified the same 27-file fingerprint `07890c45a2b6a24795edc93bf2c7ea583bf29de0`. QA detected all six targeted mutations. The coordinator independently rechecked the three working-copy hashes.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 15 | 3,788 |
| implement | 215 | 0 |
| review | 48 | 488,540 |
| **Total** | **278** | **492,328** |

<!-- wave:context-efficiency-state {"generation":290,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":215,"content_source_credit":950357,"derived_artifact_credit":0,"direct_net":-221728,"estimated_tokens_saved":0,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":8793,"response_debit":1167524,"source_credit_count":96,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":4232},"plan":{"calls":15,"content_source_credit":26571,"derived_artifact_credit":532,"direct_net":3788,"estimated_tokens_saved":3788,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":3841,"response_debit":32196,"source_credit_count":11,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":12722},"review":{"calls":48,"content_source_credit":674348,"derived_artifact_credit":719,"direct_net":488540,"estimated_tokens_saved":488540,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":4833,"response_debit":188873,"source_credit_count":33,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7179}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":278,"content_source_credit":1651276,"derived_artifact_credit":1251,"direct_net":270600,"estimated_tokens_saved":492328,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":17467,"response_debit":1388593,"source_credit_count":140,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":24133},"wave_id":"25w0b arc-record-filename"} -->
<!-- wave:context-efficiency end -->

## Estimated Exploration Avoided

<!-- wave:exploration-avoided begin -->

This is a bounded estimate from exact-match memory advisories. It is not added to measured Context Efficiency.

| Advisory surfaces | Citations | Records credited | Estimated tokens avoided |
| ---: | ---: | ---: | ---: |
| 29 | 0 | 12 | 8,847,097 |

estimated: a surfaced (or cited) advisory does not prove a re-exploration was avoided; this is grounded in the measured cost of the original exploration, scaled by a bounded exact-match attribution, and is NEVER summed into the measured Context Efficiency token total.

<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":12,"estimated_exploration_avoided":8847097,"surfaced_events":29} -->
<!-- wave:exploration-avoided end -->
