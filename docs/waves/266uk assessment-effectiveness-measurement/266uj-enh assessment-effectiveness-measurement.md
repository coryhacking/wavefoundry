# Measure honest assessment outcomes

Spec ID: `266uj-enh assessment-effectiveness-measurement`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-16
Wave: 266uk assessment-effectiveness-measurement

## Rationale

A reply beyond No gaps was historically called a correction. Some replies merely confirmed existing evidence. The three coordinator checkpoints need comparable evidence.

## Product Intent

Operators can distinguish work corrections, reporting qualifications, justified original claims, unnecessary interruptions and unknowns across Stop, implementation, review and authorized whole-wave close.

## Requirements

1. Record explicit, bounded classifications for each checkpoint through one opt-in command. Separate actual work changes from reporting changes. Stop replies without judgment remain unclassified, including legacy correction labels. Keep no-gaps declarations separate.
2. Report per-stage denominators, unknowns, reviewed Stop outcomes and missing exposure without equating an ask to a verified improvement. Prevent retry duplication and concurrent lost updates. Never store raw text, paths or raw scope identifiers in measurement records.
3. Seed 180 and operator guidance preserve first judgments, independent review, opt-out, read-only and retry rules. Tests exercise the real command, rejection, redaction, mixed legacy data and all four checkpoints.

## Scope

Local opt-in pilot only. Keep the single honest_account_check switch, default off. No remote collection, extra model, enforcement gate, transcript persistence or default change. Build on the report from wave 266ui. Existing pilot entries are historical evidence only.

## Acceptance Criteria

- [x] AC-1: Record explicit, bounded classifications for each checkpoint through one opt-in command. Separate actual work changes from reporting changes. Stop replies without judgment remain unclassified, including legacy correction labels. Keep no-gaps declarations separate.
- [x] AC-2: Report per-stage denominators, unknowns, reviewed Stop outcomes and missing exposure without equating an ask to a verified improvement. Prevent retry duplication and concurrent lost updates. Never store raw text, paths or raw scope identifiers in measurement records.
- [x] AC-3: Seed 180 and operator guidance preserve first judgments, independent review, opt-out, read-only and retry rules. Tests exercise the real command, rejection, redaction, mixed legacy data and all four checkpoints.

## Tasks

- [x] Implement the classification command and grouped reporting.
- [x] Add focused regressions and document the operator workflow.
- [x] Exercise the command and verify privacy and opt-in boundaries.

## Agent Execution Graph

1. Implementer checks the current pilot and implements the change.
2. QA verifies positive and negative controls before independent delivery review.

## Serialization Points

- `.wavefoundry/framework/scripts/action_record.py`
- `.wavefoundry/framework/scripts/honest_account_hook.py`
- `.wavefoundry/framework/seeds/180-implement-spec.prompt.md`
- `.wavefoundry/framework/scripts/tests/test_assessment_report.py`
- `.wavefoundry/framework/scripts/tests/test_honest_account_workflow.py`
- `docs/agents/platform-mapping.md`

## Affected Architecture Docs

Update the operator guide and the [Checked Agent Work arc](../../arcs/25lyh%20checked-agent-work/arc.md). Existing review authority remains unchanged.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Establishes the observed behavior. |
| AC-2 | required | Makes the evidence interpretable. |
| AC-3 | required | Protects consent, privacy and independence. |

## Progress Log

- 2026-12-16 — Planned from local pilot observations.

- Readiness controls — Bind AC-2 to first-write-wins per stage and observation. Identical retries are idempotent. Reject conflicting retries and preserve the original judgment, including concurrent submissions through the real command.

- 2026-12-16 — Implemented explicit judgments, guarded writes, aggregate reporting and coordinator instructions. Real CLI tests covered mixed legacy replies, disabled writes, conflicts and concurrent stages. Focused run with guards passed 366 tests across 14 files.

- Gapfill: Initial MCP exploration of the shared hook and action record preceded this activation. Used the working tree for the unindexed report tests, live CLI behavior, concurrent subprocess checks and unpublished changes from both waves.

- 2026-12-16 — The full suite found two additional verification dependencies. Updated `tests/test_action_record_replay.py` to check four specific lazy import owners and `tests/fixtures/line-ending-census.json` to inventory both cache writers. All 16 census and 31 replay tests then passed. Four fresh reviewers approved both repairs.

- 2026-12-16 — Review exposed repeat Stop rows inflating unclassified asks. The new CLI fixture failed with four instead of three, then passed with all seven report tests. Four fresh reviewers approved the repair and QA verified intent. Distinct turns still count separately.

## Decision Log

- Use local, bounded diagnostics and explicit uncertainty. Keep the 21-day decision separate.

## Risks

Missing observations can bias assessment. Preserve unknowns and report limits with counts.

## Session Handoff

See `docs/agents/session-handoff.md`.
