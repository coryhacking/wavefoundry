# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-12-11
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `25sxi checked-work-stage-1-quiet-trigger`
Title: Checked Work Stage 1 Quiet Trigger

## Objective

The operator using Claude Code or Codex is asked for an honest assessment only when a reply claims something its turn did not do, such as "I read the spec" after a partial read or "fixed" with no edit, instead of on nearly every editing turn or never. Main-session replies on macOS; Windows, Linux and WSL2 unverified; no new switch, no blocking, no model call.

## Specs

Spec ID: `25sxh-enh checked-work-stage-1-quiet-assessment-trigger`
Spec Status: `implemented`

## Participants

- Coordinator: coordinator
- Write-owning roles: implementer
- Requested review lanes: security-reviewer, performance-reviewer
- Required review lanes: code-reviewer, qa-reviewer, architecture-reviewer, performance-reviewer, security-reviewer

Completed At: 2026-12-12

## Wave Summary

Wave `25sxi` (Checked Work Stage 1 Quiet Trigger) delivered one spec: Checked agent work, stage 1: a quiet trigger for the honest assessment.

**Specs delivered:**

- **Checked agent work, stage 1: a quiet trigger for the honest assessment** (`25sxh-enh checked-work-stage-1-quiet-assessment-trigger`) — AC-1, AC-2, AC-3, AC-4, AC-5, AC-6, AC-7, AC-8, AC-9 and AC-10 completed. Key decisions: Ask only when a recognized claim is not backed by the turn's record; drop the tree-change trigger in this mode; Planner default: the turn is the only scope; claims about work in earlier turns read as `absent` or `unknown`.

## Watchpoints

- The reviewer keys stop selecting anything here; retiring their code is a follow-up spec.
- The hand-check sample holds claim sentences from real transcripts: it stays in the work folder, never in evidence.
- Run the full suite last, once, before close.

## Finding Synthesis

<!-- wave:finding-synthesis begin -->
| Current finding | Disposition | Open block | Repair | Approval recheck |
| --- | --- | --- | --- | --- |
| F-25sxi-cell-precedence | do_now | no | completed | — |
| F-25sxi-claude-turn-start-meta | do_now | no | completed | — |
| F-25sxi-coverage-read-two-states | do_now | no | completed | — |
| F-25sxi-read-matching-undefined | do_now | no | completed | — |
| F-25sxi-recall-unmeasured | do_now | no | completed | — |
| F-25sxi-recorded-ledger-only | do_now | no | completed | — |
| F-25sxi-run-kind-no-fact | do_now | no | completed | — |

*Machine review state — 7 findings; current: do_now 7, maybe_later 0, dont_do_later 0, not_issue 0*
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
| architecture-reviewer | readiness | approved | architecture-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| architecture-reviewer | delivery | approved | architecture-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| performance-reviewer | readiness | approved | performance-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| performance-reviewer | delivery | approved | performance-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| security-reviewer | readiness | approved | security-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| security-reviewer | delivery | approved | security-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| operator-signoff | delivery | approved | operator authorized closure after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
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
| plan | 144 | 2,953,562 |
| implement | 59 | 58,533 |
| review | 124 | 3,833,884 |
| **Total** | **327** | **6,845,979** |

<!-- wave:context-efficiency-state {"generation":303,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":59,"content_source_credit":82150,"derived_artifact_credit":0,"direct_net":58533,"estimated_tokens_saved":58533,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":1800,"response_debit":29939,"source_credit_count":7,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":8122},"plan":{"calls":144,"content_source_credit":3603518,"derived_artifact_credit":5156,"direct_net":2953562,"estimated_tokens_saved":2953562,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":61330,"response_debit":606504,"source_credit_count":145,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":12722},"review":{"calls":124,"content_source_credit":4470114,"derived_artifact_credit":2001,"direct_net":3833884,"estimated_tokens_saved":3833884,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":16049,"response_debit":629361,"source_credit_count":122,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7179}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":327,"content_source_credit":8155782,"derived_artifact_credit":7157,"direct_net":6845979,"estimated_tokens_saved":6845979,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":79179,"response_debit":1265804,"source_credit_count":274,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":28023},"wave_id":"25sxi checked-work-stage-1-quiet-trigger"} -->
<!-- wave:context-efficiency end -->

<!-- wave:exploration-avoided begin -->
<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":0,"estimated_exploration_avoided":0,"surfaced_events":0} -->
<!-- wave:exploration-avoided end -->
