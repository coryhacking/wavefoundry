# Preserve customized Investigate shortcut tables

Spec ID: `26sw1-bug preserve-investigate-shortcut-tables`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-23
Wave: 26sw6 upgrade-and-installation-reliability

## Rationale

A downstream four-column command table blocked an upgrade. On 1.66.3, _investigator_guidance in render_agent_surfaces.py accepts a narrower set of rows than investigator_catalog_valid in install_log_lib.py. A separate alias-only case left the obsolete entry beside a new table. The exact downstream header and the reason its preview succeeded remain unverified.

## Product Intent

A project owner can upgrade a recognizable command table and keep local commands, alias text and metadata. AC-1 and AC-2 cover the corrected renderer. The first upgrade from an installed runner that rejects the row uses the verified incoming package under 26sw2 AC-5.

## Requirements

1. Share a table-aware resolution rule between the catalog check and the renderer. Identify visible command tables by their headers and Markdown separators. Support Shortcut or Phrase and Source or Doc in the stock layout and with extra columns before or after the destination. Resolve actual cell boundaries, including escaped pipes, and ignore fenced examples and comments. Preserve supported unambiguous legacy rows without headings. Never infer the destination from a matching path in another field.
2. Within a recognized row, convert only framework-owned Guru, Ask codebase, Ask CIA and wf-guru tokens and known role targets. Handle alias-only rows, preserve unrelated aliases, project columns, spelling, formatting and text outside the edit. Recognize the result as canonical on the next pass. Keep the safe append behavior when no entry exists.
3. Refuse conflicting rows, ambiguous ownership, malformed custom shapes and unknown destinations before any migration writes. Name the file, row, ambiguous field and safe correction without echoing private content. A role-linked custom command outside the known set stays project-owned.

## Scope

**Problem statement:** A downstream four-column command table blocked an upgrade.

**In scope:**

- Engineering owns the shared recognition, targeted migration and audit. QA owns table fixtures. Docs owns the catalog rules in the MCP contract. Only the separate guidance spec touches seed 100.

**Out of scope:**

- Generic Markdown table transformations, role-body migration and changes to host activation. Upgrade orchestration belongs to `26sw2-bug align-upgrade-preview-and-render-recovery`.

## Acceptance Criteria

- [x] AC-1: Preview, render and install audit agree on a three-column control and customized four-column cases with moved destinations, known aliases alone or alongside local aliases, escaped separators and unrelated content. Compare whole files to expected bytes, check one live entry and require a byte-identical second render.
- [x] AC-2: A path in Purpose cannot validate a custom Doc target. Ambiguous headers, duplicate live entries and unsafe edits fail with actionable locations. Compare preflight and render snapshots for no writes, including an existing legacy role. Examples and unrelated commands remain unchanged.

## Tasks

- [x] Pin both the refusal and the duplicate-entry defect using actual preview, render and audit callers.
- [x] Share destination resolution and targeted replacement. Verify refusal before publication and idempotence.
- [x] Align the catalog contract and hand the custom fixture to the upgrade recovery tests.

## Agent Execution Graph

1. QA reproduces the motivating case and a valid control on the baseline.
2. Engineering implements the bounded change after the fixture establishes the failure. Docs aligns the named instructions with the settled behavior.
3. QA verifies the changed consumer and its controls before independent delivery review.

## Serialization Points

The coordinator serializes edits to shared files. Independent reviewers have read-only access. Preserve unrelated local prose, historical records, hooks and generated regions. Record any newly discovered write target and reassess coverage before editing it.

**Review targets (repo-relative paths):**

- `.wavefoundry/framework/scripts/render_agent_surfaces.py`
- `.wavefoundry/framework/scripts/install_log_lib.py`
- `.wavefoundry/framework/scripts/tests/test_render_agent_surfaces.py`
- `.wavefoundry/framework/scripts/tests/test_install_log_lib.py`
- `.wavefoundry/framework/scripts/tests/test_investigator_migration.py`
- `docs/architecture/contracts/mcp-tool-surface.md`

## Affected Architecture Docs

Update the Investigator installation and audit rules in docs/architecture/contracts/mcp-tool-surface.md.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | A successful upgrade must preserve project intent. |
| AC-2 | required | Guessing can destroy operator edits. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-23 | Planning probe against upstream 1.66.3 in disposable fixtures. | Assume a destination header carries more meaning than ordinal position. Prefer header resolution unless a swapped Doc column still validates an unrelated target. |
| 2026-12-23 | Readback: AC-1/2. Share catalog resolution in renderer and install audit. Upgrade four-column Guru to one Investigate entry and preserve local aliases. Refuse ambiguous ownership. | Wave 26sw6 |
| 2026-12-23 | Shared catalog resolution across preview, rendering and audit. Investigator install, audit and migration run reported 65 tests with 7 Windows-only skips. Whole-file comparison, repeat render and refusal snapshots exercised the four-column Guru row with a local alias, escaped pipe and team metadata. Temporary 26sw1-delete-duplicate-guard and 26sw1-loosen-doc-to-third-cell mutations failed as intended. Updated the MCP contract and supplied the customized case for 26sw2. | Wave 26sw6 |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-23 | Use header meaning and preserve unknown fields. | Planner default. On the same four cells the current verifier accepted a path in Purpose with a custom Doc. Passing the Doc cell instead rejected it and accepted the inverse. Compare the resulting file and audit on the first downstream rehearsal. | Relaxing the length check still overwrites the wrong field. Replacing the whole table drops local aliases. |

## Risks

| Risk | Mitigation |
| --- | --- |
| Unrecognized local conventions | Stop at an ambiguous managed row. Test mixed prose and examples as preservation controls. |

## Session Handoff

See `docs/agents/session-handoff.md` for current session state.
