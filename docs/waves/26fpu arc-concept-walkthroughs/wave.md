# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-12-19
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `26fpu arc-concept-walkthroughs`
Title: Arc Concept Walkthroughs

## Objective

Help product owners and engineers explore interface concepts alongside early research in offline overviews. Demonstrate the distinction between a proposed journey and verified results in the installation arc without performing any operations.

## Specs

Spec ID: `26fpt-enh arc-concepts-and-evidence`
Spec Status: `implemented`

## Participants

- Coordinator: Wave Coordinator
- Write-owning roles: Implementer and Technical Writer
- Requested review lanes: none
- Required review lanes: code-reviewer, qa-reviewer, architecture-reviewer, docs-contract-reviewer

Completed At: 2026-12-19

## Wave Summary

Wave `26fpu` (Arc Concept Walkthroughs) delivered one spec: Explore interface concepts and early evidence.

Intent outcome: achieved. The offline installation example presents ten illustrative screens and three evidence cards. Browser checks cover navigation. Product behavior remains untested by these simulations.

2026-12-19: Code, QA, architecture and docs-contract reviewers approved delivery on 07573b76. Evidence and concept tables now stay plain when an outer cell is empty. Private examples stay out of the shared page. QA verified nine privacy cases and six schema cases through the CLI. Reintroducing the defects failed the new regression tests. See the typed findings and test_empty_outer_cells_do_not_shift_schema in test_arc_walkthrough.py. The retrospective lesson is to preserve meaningful Markdown boundaries during normalization. The tests retain that lesson. Memory preview proposed no new records.

**Specs delivered:**

- **Explore interface concepts and early evidence** (`26fpt-enh arc-concepts-and-evidence`) — AC-1, AC-2, AC-3 and AC-4 completed. Key decisions: Extend the existing table handler with native disclosure controls.

## Watchpoints

- Watchpoint: Keep simulated controls inert and preserve existing custom scenarios.

## Finding Synthesis

<!-- wave:finding-synthesis begin -->
| Current finding | Disposition | Open block | Repair | Approval recheck |
| --- | --- | --- | --- | --- |
| private-heading-variants | do_now | no | completed | qa-reviewer, architecture-reviewer, docs-contract-reviewer, code-reviewer |
| schema-boundaries | do_now | no | completed | qa-reviewer, architecture-reviewer, docs-contract-reviewer, code-reviewer |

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
| operator-signoff | delivery | approved | operator authorized closure after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
<!-- wave:review-status end -->

## Dependencies

- No external wave dependencies. Declare intra-wave dependencies with a `Depends On:` line containing full backticked spec IDs in each roster entry under `## Specs`.

## Review Checkpoints

### Current delivery assessment

2026-12-19: Intent outcome: achieved. The offline installation example presents ten illustrative screens and three evidence cards. Browser checks cover navigation. Product behavior remains untested by these simulations.

2026-12-19: Code, QA, architecture and docs-contract reviewers approved delivery on 07573b76. Evidence and concept tables now stay plain when an outer cell is empty. Private examples stay out of the shared page. QA verified nine privacy cases and six schema cases through the CLI. Reintroducing the defects failed the new regression tests. See the typed findings and test_empty_outer_cells_do_not_shift_schema in test_arc_walkthrough.py. The retrospective lesson is to preserve meaningful Markdown boundaries during normalization. The tests retain that lesson. Memory preview proposed no new records.

### History

2026-12-19: Initial intent assessment corrected to partial during review. Commented headings leaked private text and malformed rows shifted meaning. Further probes exposed overlong markers and multiline comments. The final assessment above follows independent reverification.

2026-12-19: Implementation complete. Delivery review remains pending. Keep the installation walkthrough custom and preserve its existing simulations.

The operator requested both outcomes on 2026-12-19. Check source selection, offline behavior and evidence limits.

## Current Assumptions

Build on the implemented 26dwd renderer. This wave does not depend on deployment of that work.

## Outputs Produced or Expected

A reusable concept and evidence presentation with an installation example.

## Completion Criteria

All admitted acceptance checks and required delivery approvals.

## Handoff or Next-Wave Notes

Real product behavior remains with the installation arc.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 21 | 204,170 |
| implement | 62 | 1,751,088 |
| review | 105 | 106,987 |
| **Total** | **188** | **2,062,245** |

<!-- wave:context-efficiency-state {"generation":191,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":62,"content_source_credit":1969883,"derived_artifact_credit":0,"direct_net":1751088,"estimated_tokens_saved":1751088,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":1436,"response_debit":221095,"source_credit_count":39,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":3736},"plan":{"calls":21,"content_source_credit":259237,"derived_artifact_credit":1369,"direct_net":204170,"estimated_tokens_saved":204170,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":2438,"response_debit":61264,"source_credit_count":17,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7266},"review":{"calls":105,"content_source_credit":342749,"derived_artifact_credit":1293,"direct_net":106987,"estimated_tokens_saved":106987,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":10697,"response_debit":233741,"source_credit_count":63,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7383}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":188,"content_source_credit":2571869,"derived_artifact_credit":2662,"direct_net":2062245,"estimated_tokens_saved":2062245,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":14571,"response_debit":516100,"source_credit_count":119,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":18385},"wave_id":"26fpu arc-concept-walkthroughs"} -->
<!-- wave:context-efficiency end -->

## Estimated Exploration Avoided

<!-- wave:exploration-avoided begin -->

This is a bounded estimate from exact-match memory advisories. It is not added to measured Context Efficiency.

| Advisory surfaces | Citations | Records credited | Estimated tokens avoided |
| ---: | ---: | ---: | ---: |
| 5 | 0 | 5 | 6,085,166 |

estimated: a surfaced (or cited) advisory does not prove a re-exploration was avoided; this is grounded in the measured cost of the original exploration, scaled by a bounded exact-match attribution, and is NEVER summed into the measured Context Efficiency token total.

<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":5,"estimated_exploration_avoided":6085166,"surfaced_events":5} -->
<!-- wave:exploration-avoided end -->
