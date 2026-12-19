# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-12-19
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `26dwd arc-overview-standard`
Title: Arc Overview Standard

## Objective

Give product owners and engineers a portable arc overview that explains the problem, proposed approach, evidence and next decision without repository access. Show the change, architecture, decision tradeoffs, dependencies, risks and success measures visually. Establish the baseline for [Visual architecture and delivery guides](../../arcs/26f8x%20visual-architecture-and-delivery-guides/arc.md).

## Specs

Spec ID: `26f0o-enh standardize-arc-overviews`
Spec Status: `implemented`

## Participants

- Coordinator: Wave Coordinator
- Write-owning roles: Technical Writer, Implementer and QA (proposed)
- Requested review lanes: none
- Required review lanes: code-reviewer, qa-reviewer, architecture-reviewer, docs-contract-reviewer

Completed At: 2026-12-19

## Wave Summary

Wave `26dwd` (Arc Overview Standard) delivered one spec: Standardize the shareable arc overview.

Intent outcome: achieved. The standard guide conveys decisions and delivery boundaries. Two agent readers recovered the six requested facts each. Human comprehension remains untested.

2026-12-19: Code, QA, architecture and docs-contract reviewers approved delivery on 07573b76. Commented private sections and nested tables stay hidden. Valid headings restore a public sibling. Malformed private headings end publication. QA verified nine privacy cases and six schema cases through the CLI. Reintroducing the defects failed the new regression tests. See the typed findings and test_commented_private_boundaries in test_arc_walkthrough.py. The retrospective lesson is to preserve meaningful Markdown boundaries during normalization. The tests retain that lesson. Memory preview proposed no new records.

**Specs delivered:**

- **Standardize the shareable arc overview** (`26f0o-enh standardize-arc-overviews`) — AC-1, AC-2, AC-3, AC-4, AC-5, AC-6, AC-7 and AC-8 completed. Key decisions: Use a shared renderer with adaptable authoring guidance; Keep `arc-<slug>.html` and use Arc overview as the label.

## Watchpoints

- Block delivery if a refresh overwrites a custom page. Separate observed outcomes from simulated examples. The operator endorsed expanded presentation and implementation on 2026-12-19. Preserve the custom reference.

## Finding Synthesis

<!-- wave:finding-synthesis begin -->
| Current finding | Disposition | Open block | Repair | Approval recheck |
| --- | --- | --- | --- | --- |
| private-comment | do_now | no | completed | qa-reviewer, architecture-reviewer, docs-contract-reviewer, code-reviewer |
| private-heading-variants | do_now | no | completed | qa-reviewer, architecture-reviewer, docs-contract-reviewer, code-reviewer |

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

2026-12-19: Intent outcome: achieved. The standard guide conveys decisions and delivery boundaries. Two agent readers recovered the six requested facts each. Human comprehension remains untested.

2026-12-19: Code, QA, architecture and docs-contract reviewers approved delivery on 07573b76. Commented private sections and nested tables stay hidden. Valid headings restore a public sibling. Malformed private headings end publication. QA verified nine privacy cases and six schema cases through the CLI. Reintroducing the defects failed the new regression tests. See the typed findings and test_commented_private_boundaries in test_arc_walkthrough.py. The retrospective lesson is to preserve meaningful Markdown boundaries during normalization. The tests retain that lesson. Memory preview proposed no new records.

### History

2026-12-19: Initial intent assessment corrected to partial during review. Commented headings leaked private text and malformed rows shifted meaning. Further probes exposed overlong markers and multiline comments. The final assessment above follows independent reverification.

2026-12-19: Paused to implement 26fpu. Resume for delivery review after the active slot is free. Agent comprehension results do not establish human performance.

Paused for 26fpu after implementation. The stock heading regression passed after repair. The subsequent combined suite passed.

- Readiness reviews the two briefs and the proposed scope. Delivery checks the generated examples, reader results and handling of incomplete evidence.

## Current Assumptions

The existing offline renderer and slug-based naming are available. Readers may receive only the HTML file.

## Outputs Produced or Expected

Reusable authoring guidance, a standalone renderer using the Wavefoundry Crest, typography and theme colors, paired examples and reader evidence.

## Completion Criteria

Meet the admitted acceptance criteria, resolve review findings and obtain operator signoff.

## Handoff or Next-Wave Notes

Use the baseline examples to guide design-system components and diagram choices. No later wave is admitted by this plan.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 90 | 154,470 |
| implement | 65 | 0 |
| review | 31 | 0 |
| **Total** | **186** | **154,470** |

<!-- wave:context-efficiency-state {"generation":142,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":65,"content_source_credit":66313,"derived_artifact_credit":1397,"direct_net":-234708,"estimated_tokens_saved":0,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":1540,"response_debit":304614,"source_credit_count":12,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":3736},"plan":{"calls":90,"content_source_credit":405017,"derived_artifact_credit":4053,"direct_net":154470,"estimated_tokens_saved":154470,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":14145,"response_debit":247721,"source_credit_count":64,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7266},"review":{"calls":31,"content_source_credit":23636,"derived_artifact_credit":0,"direct_net":-69938,"estimated_tokens_saved":0,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":453,"response_debit":100504,"source_credit_count":7,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7383}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":186,"content_source_credit":494966,"derived_artifact_credit":5450,"direct_net":-150176,"estimated_tokens_saved":154470,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":16138,"response_debit":652839,"source_credit_count":83,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":18385},"wave_id":"26dwd arc-overview-standard"} -->
<!-- wave:context-efficiency end -->

## Estimated Exploration Avoided

<!-- wave:exploration-avoided begin -->

This is a bounded estimate from exact-match memory advisories. It is not added to measured Context Efficiency.

| Advisory surfaces | Citations | Records credited | Estimated tokens avoided |
| ---: | ---: | ---: | ---: |
| 5 | 0 | 5 | 6,423,080 |

estimated: a surfaced (or cited) advisory does not prove a re-exploration was avoided; this is grounded in the measured cost of the original exploration, scaled by a bounded exact-match attribution, and is NEVER summed into the measured Context Efficiency token total.

<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":5,"estimated_exploration_avoided":6423080,"surfaced_events":5} -->
<!-- wave:exploration-avoided end -->
