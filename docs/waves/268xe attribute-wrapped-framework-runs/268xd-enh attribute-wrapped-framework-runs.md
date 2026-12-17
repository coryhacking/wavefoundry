# Attribute wrapped framework runs

Spec ID: `268xd-enh attribute-wrapped-framework-runs`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-17
Wave: `268xe attribute-wrapped-framework-runs`

## Rationale

Wave 268n4 found an accurate test report that triggered an ask. Codex stored the launcher in a helper and returned the summary through a later call. Neither call exposed the command.

## Product Intent

Operators using the opt-in check can report a fresh framework run through a helper without an unnecessary interruption. Copied output alone leaves the check unchanged.

## Requirements

1. Associate successful default execution with its project, primary Codex thread and observed turn window.
2. Keep the receipt optional and preserve existing verification and disclosure boundaries.

## Scope

Change runner attribution, turn matching, regression tests and pilot guidance. Exclude general JavaScript interpretation, defaults, release gates and count verification.

## Acceptance Criteria

- [x] AC-1 A paired opaque-launch fixture goes from an ask to quiet with fresh runner evidence for the same project and Codex thread inside the observed turn. A rerun report can use this fresh execution.
- [x] AC-2 Withhold attribution for copied output alone, stale or foreign evidence, failed, cached or reconciled publication as a new run, disabled collection, overlapping sibling execution without a matching returned token, ambiguous windows, malformed or linked input. Preserve explicit close receipt requirements and historical replay boundaries.
- [x] AC-3 Demonstrate the public decision and negative control, run framework tests and document limits including missing historical evidence. Persist no raw host identity or transcript.

## Tasks

- [x] Publish bounded opt-in evidence through the existing successful default receipt.
- [x] Match only an observed primary turn and add paired regressions.
- [x] Document and verify the pilot.

## Agent Execution Graph

1. Implementer owns publication and matching together.
2. QA and security independently check the controls and privacy boundary.

## Serialization Points

- `.wavefoundry/framework/scripts/run_tests.py`
- `.wavefoundry/framework/scripts/action_record.py`
- `.wavefoundry/framework/scripts/tests/test_action_record_turn.py`
- `docs/agents/platform-mapping.md`

## Affected Architecture Docs

- [Checked Agent Work arc](../../arcs/25lyh%20checked-agent-work/arc.md)

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Exercise the observed miss. |
| AC-2 | required | Preserve conservative attribution. |
| AC-3 | required | Establish reproducibility. |

## Progress Log

- 2026-12-17 — Gapfill: local transcript structure showed a stored launcher and separate completion helper outside indexed code.

- 2026-12-17 — Paired tests exercise a fresh publication and the identical output without a token. In-memory replay of the missed launch remains unconfirmed as recorded and matches with synthetic evidence only.

- 2026-12-17 — Full suite OK, 14,233 tests across 274 files with 17 skips. Updated the lazy import inventory in tests/test_action_record_replay.py after regression checks. All 239 original replay decisions unchanged.

## Decision Log

- Use a project-scoped digest of the Codex thread and execution timestamps. Reuse last-green replacement. Helper names and terminal output can be copied.

- Require a unique primary exec pair enclosing runner entry and a paired exec output after publication carrying the fresh random run token. The receipt binds its digest to thread, project, inputs and execution window. Reject overlapping launcher pairs, compaction, subsequent turns and a concurrent sibling whose token is absent from returned output. Reconciliation emits no token. This is cooperative evidence and cannot distinguish deliberate forwarding of a fresh same-thread token.

## Risks

Missing identity, overwritten receipts and incomplete windows can leave an ask. A local receipt assumes trusted repository writers. It cannot certify individual assertions.

## Session Handoff

Keep the pilot opt-in. Assess changes against the paired control before review.
