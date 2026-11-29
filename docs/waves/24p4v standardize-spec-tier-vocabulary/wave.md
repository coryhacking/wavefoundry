# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-11-28
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `24p4v standardize-spec-tier-vocabulary`
Title: Standardize Spec Tier Vocabulary

## Objective

Maintainers can plan and deliver work using Arc → Wave → Spec across the stock framework. Upgrading teams can finish existing waves, read historical records and keep their customized prompts and clients.

## Changes

Spec ID: `24onk-enh use-spec-tier-in-records-and-displays`
Spec Status: `implemented`

Spec ID: `24onl-enh teach-arc-wave-spec-hierarchy`
Spec Status: `implemented`
Depends On: `24onk-enh use-spec-tier-in-records-and-displays`

## Participants

- Coordinator: Engineering
- Write-owning roles: Vocabulary implementer owns readers, writers and dashboard labels. Documentation implementer owns seeds, templates and self-hosted guidance.
- Requested review lanes: code-reviewer, qa-reviewer, architecture-reviewer, docs-contract-reviewer
- Required review lanes: code-reviewer, qa-reviewer, architecture-reviewer, docs-contract-reviewer

Completed At: 2026-11-29

## Wave Summary

Wave `24p4v` (Standardize Spec Tier Vocabulary) delivered two specs: Use Spec for the stock work-item tier and Teach Arc → Wave → Spec across the shipped workflow.

Intent outcome: Achieved in the exercised stock and customized workflows. Stock waves admit Specs under Arc → Wave → Spec. An in-place upgrade from 1.56.1 preserved six current approvals, the 16,782-byte ledger and all four historical archive files, then closed the legacy wave. Separate fixtures verified the final decorated-heading repairs and full prompt reconciliation twice. These tests cover upstream behavior and the supported profiles. Waveforge owns its downstream Feature mapping.

**Specs delivered:**

- **Use Spec for the stock work-item tier** (`24onk-enh use-spec-tier-in-records-and-displays`) — AC-1, AC-2 and AC-3 completed.
- **Teach Arc → Wave → Spec across the shipped workflow** (`24onl-enh teach-arc-wave-spec-hierarchy`) — AC-1, AC-2 and AC-3 completed.

## Watchpoints

- Block the writer switch until compatibility checks pass. Exercise legacy active and archived waves, stock prompt names and a customized distribution before changing default writers. Preserve machine identifiers and approval currency.

## Finding Synthesis

<!-- wave:finding-synthesis begin -->
| Current finding | Disposition | Open block | Repair | Approval recheck |
| --- | --- | --- | --- | --- |
| atx-roster | do_now | no | completed | code-reviewer |
| legacy-admission-prompt | do_now | no | completed | docs-contract-reviewer |
| plan-spec-wave-first | do_now | no | completed | docs-contract-reviewer |
| profile-summary-atx | do_now | no | completed | architecture-reviewer |

*Machine review state — 4 findings; current: do_now 4, maybe_later 0, dont_do_later 0, not_issue 0*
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
| operator-signoff | delivery | approved | operator authorized closure after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
<!-- wave:review-status end -->

- operator-signoff: <approved when operator confirms closure>

## Dependencies

- Finish the compatible reader and writer contract before finalizing the shipped terminology and running the combined upgrade rehearsal.

## Review Checkpoints

### Current delivery assessment

2026-11-29: Intent outcome: Achieved in the exercised stock and customized workflows. Stock waves admit Specs under Arc → Wave → Spec. An in-place upgrade from 1.56.1 preserved six current approvals, the 16,782-byte ledger and all four historical archive files, then closed the legacy wave. Separate fixtures verified the final decorated-heading repairs and full prompt reconciliation twice. These tests cover upstream behavior and the supported profiles. Waveforge owns its downstream Feature mapping.

### Readiness and delivery history

QA prediction before primer: “Pre-primer QA prediction: changing stock tier detection risks silently selecting customized prompt filenames, and the single-heading compatibility rehearsal risks passing if the in-flight fixture has no current approvals. My discriminating check is a genuine 1.56.1 active ## Changes record with a populated independent approval and nonempty ledger: compare admitted IDs, exact bytes and approval identity before/after upgrade, then mutate and finish through registered tools. The pristine/customized prompt and fenced/competing-heading controls are credible.”

Standard readiness council reviewed competing roster authority, role/receipt preservation, profile naming, and explicit customized-prompt reconciliation. All required lanes approved.

2026-11-29: Code, QA, architecture and docs-contract reviewers approved. Repairs covered competing decorated headings, custom summary collisions, spec-first guidance, legacy admission and customized template wording. The shared parser, install checks and prompt tests retain these lessons. Retain both specs, the wave record and the evidence ledger.

2026-11-29: Final default qualification passed 13,749 tests across 262 files with 17 skips. All four delivery approvals are current. The operator authorized closure after verification.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 28 | 0 |
| implement | 1 | 0 |
| review | 11 | 165,348 |
| **Total** | **40** | **165,348** |

<!-- wave:context-efficiency-state {"generation":41,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":1,"content_source_credit":1213,"derived_artifact_credit":0,"direct_net":-295,"estimated_tokens_saved":0,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":43,"response_debit":1465,"source_credit_count":1,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":0},"plan":{"calls":28,"content_source_credit":25647,"derived_artifact_credit":1393,"direct_net":-1489,"estimated_tokens_saved":0,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":1734,"response_debit":28596,"source_credit_count":12,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":1801},"review":{"calls":11,"content_source_credit":179729,"derived_artifact_credit":0,"direct_net":165348,"estimated_tokens_saved":165348,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":344,"response_debit":14037,"source_credit_count":11,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":0}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":40,"content_source_credit":206589,"derived_artifact_credit":1393,"direct_net":163564,"estimated_tokens_saved":165348,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":2121,"response_debit":44098,"source_credit_count":24,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":1801},"wave_id":"24p4v standardize-spec-tier-vocabulary"} -->
<!-- wave:context-efficiency end -->

## Estimated Exploration Avoided

<!-- wave:exploration-avoided begin -->

This is a bounded estimate from exact-match memory advisories. It is not added to measured Context Efficiency.

| Advisory surfaces | Citations | Records credited | Estimated tokens avoided |
| ---: | ---: | ---: | ---: |
| 2 | 0 | 2 | 1,330,650 |

estimated: a surfaced (or cited) advisory does not prove a re-exploration was avoided; this is grounded in the measured cost of the original exploration, scaled by a bounded exact-match attribution, and is NEVER summed into the measured Context Efficiency token total.

<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":2,"estimated_exploration_avoided":1330650,"surfaced_events":2} -->
<!-- wave:exploration-avoided end -->
