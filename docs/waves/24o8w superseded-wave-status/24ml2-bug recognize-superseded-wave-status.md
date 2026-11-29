# Recognize superseded wave records

Spec ID: `24ml2-bug recognize-superseded-wave-status`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-11-28
Wave: 24o8w superseded-wave-status

## Rationale

Waveforge lost a full test receipt when a concurrent edit touched a planned spec. An unrelated historical wave carried the header `Status: superseded`. The upstream worker fixture reproduced the refusal, while full docs lint accepted the same header.

## Product Intent

Developers can plan work during a test run that includes historical superseded waves. AC-1 proves the receipt outcome and retains protection for the work under test. AC-2 gives authors feedback on invalid headers before a long test run.

## Requirements

1. Recognize superseded as a terminal container for discovery, documentation tolerance and lifecycle handling. Preserve completed-delivery evidence semantics.
2. Keep active and implementing folders protected. Preserve existing guard behavior for unknown, ambiguous and unreadable records and policy files.
3. Full documentation validation must report a missing, duplicate or unrecognized wave status with the record path, offending value when present and the accepted container statuses. Member vocabularies remain independent.

## Scope

Cover existing historical records, configured wave layouts, guard, validation, lifecycle readers and patch release notes. No new supersede command, automatic record migration or expansion to deferred and moved wave statuses.

## Acceptance Criteria

- [x] AC-1: A full-run fixture writes a green receipt for a planned edit alongside superseded and open waves. Editing the open wave refuses a fresh receipt.
- [x] AC-2: Lint accepts superseded and rejects missing, duplicate and unknown container headers. The guard still refuses documentation tolerance on malformed input.
- [x] AC-3: Discovery preserves the recorded status. Open-wave checks and lifecycle handling treat a superseded record as historical without crediting successful delivery.

## Tasks

- [x] Align the shared container vocabulary, parser and documentation validation.
- [x] Inspect lifecycle operations and cover historical record handling.
- [x] Exercise positive and negative controls, document the contract and prepare release notes.

## Agent Execution Graph

Implement the shared contract, then integrate runner, lint and lifecycle regression coverage.

## Serialization Points

- `.wavefoundry/framework/scripts/run_tests.py`
- `.wavefoundry/framework/scripts/wave_lint_lib/`
- `.wavefoundry/framework/scripts/wf_server/`
- `.wavefoundry/framework/scripts/tests/`
- `docs/contributing/build-and-verification.md`

## Affected Architecture Docs

Update the repository guard contract in the build and verification guide.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Reproduce the downstream receipt loss and protect open work. |
| AC-2 | required | Detect malformed inputs early. |
| AC-3 | required | Avoid contradictory status interpretation. |

## Progress Log

Readback: the guard and lint will share container recognition, with a paired receipt/refusal control for planned and open edits. Lifecycle and upgrade readers must preserve superseded records without awarding closure. The change covers the shared vocabulary, validators, runner, consumers, tests and public documentation.

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-11-28 | Reproduced on v1.56.0. | A closed control produced a receipt. Superseded, moved, deferred and typo controls refused one. |

2026-11-28: The paired real-worker test wrote the planned path into a green receipt and refused the open-wave edit. Removing superseded from the recognized set failed the first assertion. Removing the lint check lost the nested-layout diagnostic. Removing the lifecycle mutation refusal admitted a staged member into historical work. Excluding superseded from the historical telemetry set allowed automatic publication. Dashboard and packaged-upgrade negative controls classified superseded as pending and indeterminate respectively. The corresponding named tests live in test_run_tests_repo_guard, test_docs_lint, test_server_tools_lifecycle, test_server_context_efficiency, test_dashboard_server, test_dashboard_terminology and test_upgrade_docs_preflight.

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-11-28 | Share container recognition across guard and lint. | Seven downstream records use superseded. | A runner-only exception leaves lint and lifecycle inconsistent. Importing every terminal member status grants unreviewed wave semantics. |

## Risks

| Risk | Mitigation |
| --- | --- |
| Historical supersession could count as successful completion. | Inspect terminal consumers and test discovery and delivery handling separately. |

## Session Handoff

See `docs/agents/session-handoff.md` for session context.
