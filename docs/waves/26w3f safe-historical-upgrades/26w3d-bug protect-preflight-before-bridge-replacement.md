# Prevent stranded protocol bridge upgrades

Spec ID: `26w3d-bug protect-preflight-before-bridge-replacement`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-23
Wave: 26w3f safe-historical-upgrades

## Rationale

Applying the 1.67.0 ZIP to an upstream 1.9.8 fixture replaced the framework before a catalog refusal. Status reported no pending upgrade and VERSION still named the old release.

## Product Intent

A maintainer gets the original usable framework after a preflight refusal, or a verified continuation once mutation has begun. Keep the same ZIP command and host checks. AC-1 and AC-2 establish this outcome together.

## Requirements

1. Use verified incoming checks before committing the protocol-1 replacement. Reuse existing preflight or rollback and avoid a new checkpoint format. Cover a blocked catalog and a blocking live document even when the old linter lacks read-only support.
2. Preserve archive identity, source floor, quiescence, containment and existing supported continuations. Distinguish a safe refusal from unknown mutation. Never replay or restore over uncertain writes. Leave protocol-2 behavior intact.

## Scope

**Problem statement:** Applying the 1.67.0 ZIP to an upstream 1.9.8 fixture replaced the framework before a catalog refusal. Status reported no pending upgrade and VERSION still named the old release.

**In scope:**

- Engineering owns the migration and QA verifies the named callers. Prefer prevention with incoming code. Allow bounded rollback only while the bridge owns all affected writes.

**Out of scope:**

- Changing storage, reducing host-stop checks, repairing arbitrary past partial upgrades or building a second upgrade engine.

## Acceptance Criteria

- [x] AC-1: An executable ZIP rehearsal on a protocol-1 target with a deterministic preflight refusal leaves the original framework and project documents intact, with actionable output and no false restart or stranded upgrade. Preview remains read-only.
- [x] AC-2: Successful bridge still reaches verified feature handoff. Tests cover ordinary protocol-2 behavior and distinguish an unsafe failure from a preflight refusal. Unknown state keeps evidence and blocks blind recovery.

## Tasks

- [x] Protect the existing bridge boundary and report the actual recovery state.
- [x] Test blocked, successful and uncertain outcomes through the release entry point.

## Agent Execution Graph

1. Confirm the historical failure and preservation controls.
2. Engineering implements the smallest safe repair.
3. QA verifies the changed caller before independent review.

## Serialization Points

The coordinator sequences shared renderer, test and contract edits and runs package rehearsals only on isolated targets.

**Review targets (repo-relative paths):**

- `.wavefoundry/framework/scripts/upgrade_bundle.py`
- `.wavefoundry/framework/scripts/upgrade_bridge_bootstrap.py`
- `.wavefoundry/framework/scripts/upgrade_wavefoundry.py`
- `.wavefoundry/framework/scripts/upgrade_extensions.py`
- `.wavefoundry/framework/scripts/tests/test_upgrade_protocol.py`
- `.wavefoundry/framework/scripts/tests/test_upgrade_docs_preflight.py`
- `docs/architecture/contracts/mcp-tool-surface.md`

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
| 2026-12-23 | Upstream 1.67.0 planning rehearsal | Applying the 1.67.0 ZIP to an upstream 1.9.8 fixture replaced the framework before a catalog refusal. Status reported no pending upgrade and VERSION still named the old release. |
| 2026-12-23 | Checked the staged incoming scripts under the existing locks before replacing the framework. No new recovery format. | 75 protocol and docs preflight tests passed. A separate ZIP interruption test preserved the rollback and local write with no automatic retry. The expanded preview and apply test also caught retired README policy, a broken catalog and missing live metadata. |
| 2026-12-23 | Isolated mutation checks | Skipping the before-swap callback broke the ZIP preservation test. Substituting the old linter lost the preview refusal. The controls passed. Preview and apply now both refuse retired README policy on the 1.9.8 example. |
| 2026-12-23 | Fixed the bridge subprocess to prefer the windowless Windows interpreter after the first full run flagged it. Wave evidence changed during that run as well. | The failing isolation guard and three ZIP tests passed on rerun. All 136 guard tests passed. The final ZIP rehearsals include the launcher fix. |
| 2026-12-23 | Delivery repair | Verified the updated ZIP checks on the historical fixtures again after the Markdown fixes. The original framework and documents survived both deliberate refusal tests. The targeted guard and repair run reported 546 tests with 7 skips. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-23 | Prefer prevention with incoming code. Allow bounded rollback only while the bridge owns all affected writes. | Planner default for the requested simple upgrade. Revisit if the preserved control changes or the reported case still blocks. | Rely on the old linter or restore on any missing checkpoint. The old linter may lack read-only support and missing state cannot prove safety. |

## Risks

| Risk | Mitigation |
| --- | --- |
| Unrecognized local changes | Preserve evidence and refuse ambiguous edits. Replay real historical layouts. |
