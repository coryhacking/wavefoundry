# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-11-28
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `24l53 project-surface-authoring`
Title: Project Surface Authoring

## Objective

Project authors can finish common install tasks using actionable guidance and two ready-to-use lifecycle prompts. Rerendering preserves operator-owned prompt content and comments attached to managed ignore rules.

## Changes

Spec ID: `24jti-enh project-authoring-diagnostics`
Spec Status: `implemented`

Spec ID: `24kjf-bug preserve-commented-ignore-rules`
Spec Status: `implemented`

Spec ID: `24kjg-enh admission-prompt-baselines`
Spec Status: `implemented`

## Participants

- Coordinator: wave coordinator
- Write-owning roles: implementer, technical writer
- Requested review lanes: none
- Required review lanes: code-reviewer, qa-reviewer, docs-contract-reviewer

Completed At: 2026-11-28

## Wave Summary

Wave `24l53` (Project Surface Authoring) delivered 3 changes: Guide authors through overview, ADR and TechDocs checks, Preserve operator comments beside managed ignore patterns, and Ship missing-only admission and removal prompt baselines.

Intent outcome: achieved in disposable targets. An operator can recover missing overview anchors, see the authoring and audit steps after generating TechDocs, preserve annotated ignore rules with stable Git decisions, and render admission and removal guidance under the target vocabulary. A replaced or authored project prompt remains project-owned.

**Changes delivered:**

- **Guide authors through overview, ADR and TechDocs checks** (`24jti-enh project-authoring-diagnostics`) — AC-1, AC-2 and AC-3 completed. Key decisions: Keep audit severity, baseline files, owner selection and scaffold date validation with their current owners. Include guidance only when its preconditions apply.
- **Preserve operator comments beside managed ignore patterns** (`24kjf-bug preserve-commented-ignore-rules`) — AC-1, AC-2 and AC-3 completed. Key decisions: Keep the annotated rule in operator space as well as the canonical block. Apply only to current managed patterns immediately following custom commentary.
- **Ship missing-only admission and removal prompt baselines** (`24kjg-enh admission-prompt-baselines`) — AC-1, AC-2 and AC-3 completed. Key decisions: Pilot only admission and removal. Broader prompt expansion, upgrade-time rewriting and project-wide adoption remain separate. Existing local prompts and prompt indices keep their ownership policies.

## Watchpoints

- Coordination watchpoint: the prompt pilot edits only the admission/removal portion of seed 100. Coordinate other seed 100 edits with the install wave. Serialize changes to shared renderer test modules.
- Preserve the TechDocs audit findings and existing skip/ownership behavior. The owner default applies to a newly generated catalog.
- The install renderer and Windows work share render_platform_surfaces.py. This wave owns only ignore behavior.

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
| council-readiness | readiness | approved | current executed approval by coryhacking follows every affected repair (local account: coryhacking) | none |
| code-reviewer | readiness | approved | current executed approval by coryhacking follows every affected repair (local account: coryhacking) | none |
| code-reviewer | delivery | approved | current executed approval by coryhacking, not receipt-bound, follows every affected repair (local account: coryhacking) | none |
| qa-reviewer | readiness | approved | current executed approval by coryhacking follows every affected repair (local account: coryhacking) | none |
| qa-reviewer | delivery | approved | current executed approval by coryhacking, not receipt-bound, follows every affected repair (local account: coryhacking) | none |
| docs-contract-reviewer | readiness | approved | current executed approval by coryhacking follows every affected repair (local account: coryhacking) | none |
| docs-contract-reviewer | delivery | approved | current executed approval by coryhacking, not receipt-bound, follows every affected repair (local account: coryhacking) | none |
| operator-signoff | delivery | approved | current executed approval by coryhacking, not receipt-bound, follows every affected repair (local account: coryhacking) | none |
<!-- wave:review-status end -->

- operator-signoff: <approved when operator confirms closure>

## Dependencies

- The three specs are independently deliverable. Coordinate shared file edits at activation.

## Review Checkpoints

Closure retrospective. A missing-only prompt can enter the upgrade replacement inventory through registration. The upgrade test checks that customized CRLF prompts survive. Memory review proposed no new records. The wave evidence and canonical guidance retain the lesson.

2026-11-28: Code, QA and docs-contract approved the final 17 files at 49e5e665. The upgrade inventory initially selected both new prompts for replacement. The corrected upgrade test preserves both customized CRLF copies even with an old overwrite record, and removing the exclusion fails that test. All 87 vocabulary and upgrade tests and 43 registry and line-ending tests passed. Full docs validation passed. The wave is paused for operator signoff.

2026-11-28: Intent outcome: achieved in disposable targets. An operator can recover missing overview anchors, see the authoring and audit steps after generating TechDocs, preserve annotated ignore rules with stable Git decisions, and render admission and removal guidance under the target vocabulary. A replaced or authored project prompt remains project-owned.

2026-11-28 plan review resolved three questions against the source. Render repair already supplies the overview anchor. The TechDocs baseline needs next-step guidance while the audit retains authority over publication findings. An annotated ignore rule must keep its local copy to preserve its comment across repeated renders. The two pilot prompt keys are explicitly outside plan 1vvs3 and absent from the current ten-entry registry. No operator decisions remain for this scope.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 10 | 16,519 |
| implement | 43 | 1,168,122 |
| review | 17 | 157,205 |
| **Total** | **70** | **1,341,846** |

<!-- wave:context-efficiency-state {"generation":74,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":43,"content_source_credit":1205605,"derived_artifact_credit":0,"direct_net":1168122,"estimated_tokens_saved":1168122,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":1314,"response_debit":40724,"source_credit_count":28,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":4555},"plan":{"calls":10,"content_source_credit":33209,"derived_artifact_credit":1434,"direct_net":16519,"estimated_tokens_saved":16519,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":2369,"response_debit":22569,"source_credit_count":12,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":6814},"review":{"calls":17,"content_source_credit":181163,"derived_artifact_credit":877,"direct_net":157205,"estimated_tokens_saved":157205,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":2282,"response_debit":29482,"source_credit_count":13,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":6929}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":70,"content_source_credit":1419977,"derived_artifact_credit":2311,"direct_net":1341846,"estimated_tokens_saved":1341846,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":5965,"response_debit":92775,"source_credit_count":53,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":18298},"wave_id":"24l53 project-surface-authoring"} -->
<!-- wave:context-efficiency end -->

## Estimated Exploration Avoided

<!-- wave:exploration-avoided begin -->

This is a bounded estimate from exact-match memory advisories. It is not added to measured Context Efficiency.

| Advisory surfaces | Citations | Records credited | Estimated tokens avoided |
| ---: | ---: | ---: | ---: |
| 13 | 0 | 11 | 9,683,947 |

estimated: a surfaced (or cited) advisory does not prove a re-exploration was avoided; this is grounded in the measured cost of the original exploration, scaled by a bounded exact-match attribution, and is NEVER summed into the measured Context Efficiency token total.

<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":11,"estimated_exploration_avoided":9683947,"surfaced_events":13} -->
<!-- wave:exploration-avoided end -->
