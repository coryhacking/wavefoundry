# Restore historical upgrade compatibility

Spec ID: `26w3e-bug restore-historical-upgrade-compatibility`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-23
Wave: 26w3f safe-historical-upgrades

## Rationale

Removing the alias blocker on the 1.9.8 sample exposed a repeated generated routing end marker in WARP.md. The same legacy generator wrote Copilot instructions.

## Product Intent

Older installations can cross the known routing migration without manual cleanup. Show what happens through a real package on the affected source families. AC-1 and AC-2 establish this outcome together.

## Requirements

1. Repair the exact historical adjacent duplicate end marker on the affected generated surfaces during normal migration. Preserve surrounding text, reject ambiguous or user-owned boundaries and keep preview read-only.
2. Rehearse representative upstream equivalents of Waveforge 2.8.x, 3.1.x and 3.2.x and a modern control. Record actual boundaries and unrelated blockers separately.

## Scope

**Problem statement:** Removing the alias blocker on the 1.9.8 sample exposed a repeated generated routing end marker in WARP.md. The same legacy generator wrote Copilot instructions.

**In scope:**

- Engineering owns the migration and QA verifies the named callers. Recognize only the historical producer defect and keep strict checks elsewhere.

**Out of scope:**

- Downstream-specific overlays, arbitrary delimiter repair or release publication.

## Acceptance Criteria

- [x] AC-1: The historic Warp and Copilot fixtures render once and stay stable. Unrelated text survives. Additional, separated or orphaned markers still refuse safely.
- [x] AC-2: Exercise a locally built ZIP with representative 1.9.8, 1.36.0, 1.58.0 and current layouts. Show a valid path beyond routing checks and a safe negative control. Identify any separate migration holds in the evidence.

## Tasks

- [x] Repair only the historical marker pattern and exercise positive and negative controls.
- [x] Record package rehearsals, including any remaining operator steps, and align upgrade guidance.

## Agent Execution Graph

1. Confirm the historical failure and preservation controls.
2. Engineering implements the smallest safe repair.
3. QA verifies the changed caller before independent review.

## Serialization Points

The coordinator sequences shared renderer, test and contract edits and runs package rehearsals only on isolated targets.

**Review targets (repo-relative paths):**

- `.wavefoundry/framework/scripts/render_agent_surfaces.py`
- `.wavefoundry/framework/scripts/investigator_migration.py`
- `.wavefoundry/framework/scripts/tests/test_investigator_migration.py`
- `.wavefoundry/framework/scripts/tests/test_render_agent_surfaces.py`
- `.wavefoundry/framework/scripts/tests/test_upgrade_protocol.py`
- `docs/architecture/contracts/mcp-tool-surface.md`
- `docs/prompts/upgrade-wavefoundry.prompt.md`
- `.wavefoundry/framework/seeds/160-upgrade-wavefoundry.prompt.md`

## Affected Architecture Docs

Update the relevant Investigator or upgrade section of docs/architecture/contracts/mcp-tool-surface.md.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | This proves the reported problem is addressed. |
| AC-2 | required | Controls prevent unsafe changes and regressions. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-23 | Upstream 1.67.0 planning rehearsal | Removing the alias blocker on the 1.9.8 sample exposed a repeated generated routing end marker in WARP.md. The same legacy generator wrote Copilot instructions. |
| 2026-12-23 | Limited duplicate-end repair to the original generated pointer on Warp and Copilot. Updated the upgrade instructions. | The migration lane reported 59 passes and seven Windows-only skips. Local ZIP fixtures for 1.9.8, 1.36.0, 1.58.0 and 1.67.0 reached storage restart. An ambiguous 1.9.8 target retained its original framework and documents. |
| 2026-12-23 | Isolated mutation checks | Allowing the historical duplicate repair on every host broke the ambiguous pointer test. The control passed. See [ZIP rehearsal results](evidence/upgrade-rehearsal.json) for each source and boundary. |
| 2026-12-23 | Delivery repair | The first guard handled a quoted duplicate but missed byte-order marks, single ends and preceding indented comments. Both the install audit and renderer now share Markdown visibility. The five additional cases failed before the follow-up and passed afterward. The targeted guard and repair run reported 546 tests with 7 skips. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-23 | Recognize only the historical producer defect and keep strict checks elsewhere. | Planner default for the requested simple upgrade. Revisit if the preserved control changes or the reported case still blocks. | Delete all unmatched end markers or require hand edits. Broad deletion can hide local rules and manual repairs repeat the reported burden. |

## Risks

| Risk | Mitigation |
| --- | --- |
| Unrecognized local changes | Preserve evidence and refuse ambiguous edits. Replay real historical layouts. |
