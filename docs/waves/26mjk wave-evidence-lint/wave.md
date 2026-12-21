# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-12-21
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `26mjk wave-evidence-lint`
Title: Wave Evidence Lint

## Objective

Teams can save raw Markdown in a wave’s evidence folder without altering the output. Lint still checks incoming references and file safety.

## Specs

Spec ID: `26mjj-enh wave-evidence-markdown`
Spec Status: `implemented`

## Participants

- Coordinator: wave-coordinator
- Write-owning roles: implementer
- Requested review lanes: code-reviewer, qa-reviewer, docs-contract-reviewer
- Required review lanes: code-reviewer, qa-reviewer, docs-contract-reviewer

Completed At: 2026-12-21

## Wave Summary

Wave `26mjk wave-evidence-lint` (Wave Evidence Lint) delivered one spec: Preserve raw Markdown evidence in wave folders.

Intent outcome: Achieved. The six wave evidence regressions show that teams can keep raw Markdown in a discovered wave’s evidence folder with ordinary incoming links, file checks and stable capture bytes. QA independently confirmed the objective and AC-1 through AC-4, including a synthetic secret marker. Focused incremental tests supplied the changed paths directly. The exception does not rename existing captures.

**Specs delivered:**

- **Preserve raw Markdown evidence in wave folders** (`26mjj-enh wave-evidence-markdown`) — AC-1, AC-2, AC-3 and AC-4 completed. Key decisions: Use the owning wave and direct evidence directory.

## Watchpoints

- Watchpoint: retain bounded reads, control character checks, review evidence and ordinary document validation.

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
| code-reviewer | readiness | approved | code-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| code-reviewer | delivery | approved | code-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| qa-reviewer | readiness | approved | qa-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| qa-reviewer | delivery | approved | qa-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| docs-contract-reviewer | readiness | approved | docs-contract-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| docs-contract-reviewer | delivery | approved | docs-contract-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| operator-signoff | delivery | approved | operator authorized closure after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
<!-- wave:review-status end -->

- operator-signoff: Approved on 2026-12-21.

## Dependencies

- No external wave dependencies. Declare intra-wave dependencies with a `Depends On:` line containing full backticked spec IDs in each roster entry under `## Specs`.

## Review Checkpoints

### Current delivery assessment

2026-12-21: Intent outcome: Achieved. The six wave evidence regressions show that teams can keep raw Markdown in a discovered wave’s evidence folder with ordinary incoming links, file checks and stable capture bytes. QA independently confirmed the objective and AC-1 through AC-4, including a synthetic secret marker. Focused incremental tests supplied the changed paths directly. The exception does not rename existing captures.

### Closure evidence

The final framework run passed with 14,410 tests across 279 files and 44 skips. The spec Progress Log records the command and run ID. The ledger records the three independent delivery approvals and operator signoff. The wave folder contains only the record, spec and ledger. The work area contains the managed receipt and ownership marker. The guides and regression tests already cover the lesson, so no separate memory was needed.

### Honest assessments

- 2026-12-21 — Implementation of 26mjj complete. The focused tests and three in-memory guard removals cover original Markdown, folder ownership, safety and all gardener modes. No deferred criteria. The coordinator reconciled the checklist after dispatching reviewers and recorded the assessment after their independent judgments.
- 2026-12-21 — Delivery review complete. Code, QA and docs-contract reviewers approved without findings or repairs. Restoring the original spec handoff cleared a stale readiness diagnostic.
- 2026-12-21 — Whole-wave close. The operator authorized closure. All four criteria and three tasks are complete. The close preview verified the prior suite receipt and found no remaining delivery gaps. Local setup reported a version change.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 273 | 0 |
| implement | 18 | 507 |
| review | 105 | 0 |
| **Total** | **396** | **507** |

<!-- wave:context-efficiency-state {"generation":159,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":18,"content_source_credit":0,"derived_artifact_credit":0,"direct_net":507,"estimated_tokens_saved":507,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":611,"response_debit":3467,"source_credit_count":0,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":4585},"plan":{"calls":273,"content_source_credit":622144,"derived_artifact_credit":2012,"direct_net":-466563,"estimated_tokens_saved":0,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":10440,"response_debit":1087627,"source_credit_count":69,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7348},"review":{"calls":105,"content_source_credit":484199,"derived_artifact_credit":642,"direct_net":-9725,"estimated_tokens_saved":0,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":5402,"response_debit":496563,"source_credit_count":45,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7399}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":396,"content_source_credit":1106343,"derived_artifact_credit":2654,"direct_net":-475781,"estimated_tokens_saved":507,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":16453,"response_debit":1587657,"source_credit_count":114,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":19332},"wave_id":"26mjk wave-evidence-lint"} -->
<!-- wave:context-efficiency end -->

## Estimated Exploration Avoided

<!-- wave:exploration-avoided begin -->

This is a bounded estimate from exact-match memory advisories. It is not added to measured Context Efficiency.

| Advisory surfaces | Citations | Records credited | Estimated tokens avoided |
| ---: | ---: | ---: | ---: |
| 19 | 0 | 12 | 8,035,321 |

estimated: a surfaced (or cited) advisory does not prove a re-exploration was avoided; this is grounded in the measured cost of the original exploration, scaled by a bounded exact-match attribution, and is NEVER summed into the measured Context Efficiency token total.

<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":12,"estimated_exploration_avoided":8035321,"surfaced_events":19} -->
<!-- wave:exploration-avoided end -->
