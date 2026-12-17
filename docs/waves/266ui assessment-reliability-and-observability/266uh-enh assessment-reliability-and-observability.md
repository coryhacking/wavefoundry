# Observe honest assessment reliability

Spec ID: `266uh-enh assessment-reliability-and-observability`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-16
Wave: 266ui assessment-reliability-and-observability

## Rationale

The local log stops after 125 quiet decisions. A later Codex transcript has 28 completed turns without a decision. Registration and project trust alone do not establish dispatch.

## Product Intent

An operator can distinguish checks, prompt replies, recorded skips and failures from missing observations on both supported hosts without inspecting raw conversation content.

## Requirements

1. Enabled Claude and Codex Stop paths record fixed reasons for skipped or failed assessments when possible, including malformed input, excluded turns and timeout. Keep normal decisions and answers distinct. Disabled, opted-out and headless runs remain silent.
2. A read-only wf action-record assessment-report aggregates per-host observation counts and recency, tolerates legacy and damaged rows, and can compare recent project main transcripts with recorded turns. Unmatched observations cannot establish hook failure. Explain trust and diagnostic steps.
3. Regression tests cover both hosts, disabled behavior, malformed data, unavailable evidence and privacy. Failures cannot interrupt work, change continuation semantics or emit project text, identifiers or paths in the report.

## Scope

Local opt-in pilot only. Keep the single honest_account_check switch, default off. No remote collection, extra model, enforcement gate, transcript persistence or default change. Do not change host trust or infer the cause of an absent invocation.

## Acceptance Criteria

- [x] AC-1: Enabled Claude and Codex Stop paths record fixed reasons for skipped or failed assessments when possible, including malformed input, excluded turns and timeout. Keep normal decisions and answers distinct. Disabled, opted-out and headless runs remain silent.
- [x] AC-2: A read-only wf action-record assessment-report aggregates per-host observation counts and recency, tolerates legacy and damaged rows, and can compare recent project main transcripts with recorded turns. Unmatched observations cannot establish hook failure. Explain trust and diagnostic steps.
- [x] AC-3: Regression tests cover both hosts, disabled behavior, malformed data, unavailable evidence and privacy. Failures cannot interrupt work, change continuation semantics or emit project text, identifiers or paths in the report.

## Tasks

- [x] Instrument skipped and failed Stop paths and add the coverage report.
- [x] Add focused regressions and document the operator workflow.
- [x] Exercise the command and verify privacy and opt-in boundaries.

## Agent Execution Graph

1. Implementer checks the current pilot and implements the change.
2. QA verifies positive and negative controls before independent delivery review.

## Serialization Points

- `.wavefoundry/framework/scripts/honest_account_hook.py`
- `.wavefoundry/framework/scripts/action_record.py`
- `.wavefoundry/framework/scripts/tests/test_honest_account_quiet.py`
- `.wavefoundry/framework/scripts/tests/test_assessment_report.py`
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

- Readiness controls — Exercise the host entry with oversized input. Disclose retention limits and keep absent evidence unknown.

- 2026-12-16 — The managed focused run passed 132 tests. The local five-day command counted 125 decisions. Comparing transcripts showed that historical Claude positions lack comparable prompt IDs. Gapfill: local transcript counts are outside the source index.

- AC-1 scope follows the existing host contract. Headless detection covers Claude SDKs. Scripted Codex requires explicit environment opt-out because no reliable signal is available.

- 2026-12-16 — Three fresh approvals confirmed the denominator repair and QA verified intent. The operator guide clarifies that files read include scans without eligible project turns.

## Decision Log

- Use local, bounded diagnostics and explicit uncertainty. Keep the 21-day decision separate.

## Risks

Missing observations can bias assessment. Preserve unknowns and report limits with counts.

## Session Handoff

See `docs/agents/session-handoff.md`.
