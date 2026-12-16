# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-12-15
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `265la background-first-initialization`
Title: Background First Initialization

## Objective

An operator initializing a fresh project can use independent inputs sooner, request foreground setup and distinguish launch from readiness after restart.

## Specs

Spec ID: `2641x-enh background-first-initialization`
Spec Status: `implemented`

## Participants

- Coordinator: Engineering
- Write-owning roles: Engineering and QA
- Requested review lanes: code-reviewer, qa-reviewer, architecture-reviewer, docs-contract-reviewer, release-reviewer
- Required review lanes: code-reviewer, qa-reviewer, architecture-reviewer, docs-contract-reviewer, release-reviewer

Completed At: 2026-12-15

## Wave Summary

Wave `265la` (Background First Initialization) delivered one spec: Start code indexing in the background for fresh projects.

Intent outcome: achieved for the fresh entry point. The approved preview controls mode, recovery and handoff. Interruption and mode mismatch checks passed. Setup execution was intercepted in archive unit tests. Real index processes ran separately.

**Specs delivered:**

- **Start code indexing in the background for fresh projects** (`2641x-enh background-first-initialization`) — AC-1, AC-2 and AC-3 completed. Key decisions: Start code indexing in the background for fresh projects.

## Watchpoints

- Watchpoint — Preserve the current audit and verify actual readiness after restart.

## Finding Synthesis

<!-- wave:finding-synthesis begin -->
| Current finding | Disposition | Open block | Repair | Approval recheck |
| --- | --- | --- | --- | --- |
| restart-before-checkpoint | do_now | no | completed | — |

*Machine review state — 1 findings; current: do_now 1, maybe_later 0, dont_do_later 0, not_issue 0*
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
| release-reviewer | readiness | approved | release-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| release-reviewer | delivery | approved | release-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| operator-signoff | delivery | approved | operator authorized closure after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
<!-- wave:review-status end -->

- operator-signoff: <approved when operator confirms closure>

## Dependencies

- No external wave dependencies. Declare intra-wave dependencies with a `Depends On:` line containing full backticked spec IDs in each roster entry under `## Specs`.

## Review Checkpoints

### Current delivery assessment

2026-12-15: Intent outcome: achieved for the fresh entry point. The approved preview controls mode, recovery and handoff. Interruption and mode mismatch checks passed. Setup execution was intercepted in archive unit tests. Real index processes ran separately.

### Delivery review

Independent reviewers approved after repair cycle 1. QA confirmed all three required criteria and the stated intent within scope. Fresh preview discloses both modes. Setup interruption around the checked-log write preserved restart guidance and the approved mode. Setup was mocked at this boundary. Removing the human preview mode or delaying the restart instruction past the checkpoint failed the focused tests. The final combined framework run passed with 14,215 tests run across 273 files and 17 skips. Operator signoff is pending.

### Readiness

2026-12-15 — The chair approved the plan after the full red-team primer, architecture, security, QA and reality checks. The rotating seat was release-reviewer. QA supplied its prediction independently. Other seats received the primer with the brief. No material disagreements remained. The operator requested this outcome in arc 2633g.

- 265la — Preview a fresh ZIP with default settings, then apply with `--foreground`. Expect refusal before staging. Any staged file or setup invocation falsifies the prediction.

Background-first bootstrap supports earlier access while preserving operator choice. Retaining foreground defaults avoids the observed 3.145-second verification penalty but forfeits earlier availability. Prefer fingerprinted consent, durable prelaunch state and retry only after confirmed abandonment. Preserve foreground recovery. Completion gains remain unproven.

### Implementation

The old archive failed five new checks and the seed failed its default check. All 205 fresh install, log, reconciliation and setup tests passed after repair. The approved flag reaches staging, setup and the restart note. A mocked interruption left pending work and unchecked rows. Full verification follows the batch.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 78 | 54,239 |
| implement | 19 | 628 |
| review | 12 | 0 |
| **Total** | **109** | **54,867** |

<!-- wave:context-efficiency-state {"generation":73,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":19,"content_source_credit":0,"derived_artifact_credit":0,"direct_net":628,"estimated_tokens_saved":628,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":494,"response_debit":2944,"source_credit_count":0,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":4066},"plan":{"calls":78,"content_source_credit":285247,"derived_artifact_credit":5949,"direct_net":54239,"estimated_tokens_saved":54239,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":12632,"response_debit":237047,"source_credit_count":51,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":12722},"review":{"calls":12,"content_source_credit":15972,"derived_artifact_credit":0,"direct_net":-25237,"estimated_tokens_saved":0,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":1407,"response_debit":47185,"source_credit_count":3,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7383}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":109,"content_source_credit":301219,"derived_artifact_credit":5949,"direct_net":29630,"estimated_tokens_saved":54867,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":14533,"response_debit":287176,"source_credit_count":54,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":24171},"wave_id":"265la background-first-initialization"} -->
<!-- wave:context-efficiency end -->

<!-- wave:exploration-avoided begin -->
<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":0,"estimated_exploration_avoided":0,"surfaced_events":0} -->
<!-- wave:exploration-avoided end -->
