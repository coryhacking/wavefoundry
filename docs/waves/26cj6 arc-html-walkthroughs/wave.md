# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-12-18
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `26cj6 arc-html-walkthroughs`
Title: Arc HTML Walkthroughs

## Objective

Contributors can open a local arc walkthrough, distinguish proposals from delivered work and follow the evidence. Markdown remains authoritative and existing custom pages stay intact.

## Specs

Spec ID: `26cid-enh arc-html-walkthroughs`
Spec Status: `implemented`

## Participants

- Coordinator: Wave Coordinator
- Write-owning roles: Implementer, Technical Writer
- Requested review lanes: none
- Required review lanes: code-reviewer, docs-contract-reviewer

Completed At: 2026-12-18

## Wave Summary

Wave `26cj6 arc-html-walkthroughs` (Arc HTML Walkthroughs) delivered one spec: Generate an offline walkthrough when planning an arc.

Intent outcome: Achieved in local fixtures. The offline walkthrough derives status from explicit delivery records and preserves custom pages. All 31 arc tests passed and the 26916 preview reported its custom page preserved. No bulk publication was attempted. A custom page remains separately maintained.

Code review and docs-contract review approved delivery. Two failures were reproduced and corrected. A failed backlink now restores an existing generated page unless a competing edit intervenes. Setext headings end delivery membership even when their labels contain pipes. The repair events were logged after the initial edits. Fresh independent verification covered both corrections. A final check and rename remain separate operations.

**Specs delivered:**

- **Generate an offline walkthrough when planning an arc** (`26cid-enh arc-html-walkthroughs`) — AC-1, AC-2, AC-3 and AC-4 completed.

## Watchpoints

- Watchpoint — Keep 26916’s custom HTML intact. Preview existing arcs without bulk writes.

## Finding Synthesis

<!-- wave:finding-synthesis begin -->
| Current finding | Disposition | Open block | Repair | Approval recheck |
| --- | --- | --- | --- | --- |
| backlink-rollback | do_now | no | completed | code-reviewer |
| setext-membership | do_now | no | completed | code-reviewer |

*Machine review state — 2 findings; current: do_now 2, maybe_later 0, dont_do_later 0, not_issue 0*
<!-- wave:finding-synthesis end -->

## Review Evidence

<!-- wave:review-status begin -->
| Signoff | Phase | State | Why | Next action |
| --- | --- | --- | --- | --- |
| council-readiness | readiness | approved | council-chair approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| code-reviewer | readiness | approved | code-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| code-reviewer | delivery | approved | code-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| docs-contract-reviewer | readiness | approved | docs-contract-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| docs-contract-reviewer | delivery | approved | docs-contract-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| operator-signoff | delivery | approved | operator authorized closure after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
<!-- wave:review-status end -->

- operator-signoff: <approved when operator confirms closure>

## Dependencies

- No external wave dependencies. Declare intra-wave dependencies with a `Depends On:` line containing full backticked spec IDs in each roster entry under `## Specs`.

## Review Checkpoints

### Current delivery assessment

2026-12-18: Intent outcome: Achieved in local fixtures. The offline walkthrough derives status from explicit delivery records and preserves custom pages. All 31 arc tests passed and the 26916 preview reported its custom page preserved. No bulk publication was attempted. A custom page remains separately maintained.

Code review and docs-contract review approved delivery. Two failures were reproduced and corrected. A failed backlink now restores an existing generated page unless a competing edit intervenes. Setext headings end delivery membership even when their labels contain pipes. The repair events were logged after the initial edits. Fresh independent verification covered both corrections. A final check and rename remain separate operations.

### History

2026-12-17 — The code and documentation reviewers and council chair approved readiness. The 26916 control rejected three historical links as deliveries. The operator requested implementation. The generated page is a snapshot and does not grant lifecycle authority.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 19 | 0 |
| implement | 275 | 0 |
| review | 170 | 0 |
| **Total** | **464** | **0** |

<!-- wave:context-efficiency-state {"generation":425,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":275,"content_source_credit":2121538,"derived_artifact_credit":401,"direct_net":-696396,"estimated_tokens_saved":0,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":9752,"response_debit":2812319,"source_credit_count":97,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":3736},"plan":{"calls":19,"content_source_credit":11092,"derived_artifact_credit":407,"direct_net":-11497,"estimated_tokens_saved":0,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":2846,"response_debit":32872,"source_credit_count":8,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":12722},"review":{"calls":170,"content_source_credit":1132741,"derived_artifact_credit":587,"direct_net":-968903,"estimated_tokens_saved":0,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":16266,"response_debit":2093348,"source_credit_count":84,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7383}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":464,"content_source_credit":3265371,"derived_artifact_credit":1395,"direct_net":-1676796,"estimated_tokens_saved":0,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":28864,"response_debit":4938539,"source_credit_count":189,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":23841},"wave_id":"26cj6 arc-html-walkthroughs"} -->
<!-- wave:context-efficiency end -->

## Estimated Exploration Avoided

<!-- wave:exploration-avoided begin -->

This is a bounded estimate from exact-match memory advisories. It is not added to measured Context Efficiency.

| Advisory surfaces | Citations | Records credited | Estimated tokens avoided |
| ---: | ---: | ---: | ---: |
| 25 | 0 | 15 | 18,961,301 |

estimated: a surfaced (or cited) advisory does not prove a re-exploration was avoided; this is grounded in the measured cost of the original exploration, scaled by a bounded exact-match attribution, and is NEVER summed into the measured Context Efficiency token total.

<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":15,"estimated_exploration_avoided":18961301,"surfaced_events":25} -->
<!-- wave:exploration-avoided end -->
