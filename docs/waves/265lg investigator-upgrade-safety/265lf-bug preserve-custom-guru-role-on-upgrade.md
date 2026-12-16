# Preserve project guidance during the Investigator upgrade

Spec ID: `265lf-bug preserve-custom-guru-role-on-upgrade`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-15
Wave: 265lg investigator-upgrade-safety

## Rationale

Build qags reports a clean preview but fails during render when a project has edited its Guru role. Removing the file first risks losing local instructions.

## Product Intent

Projects can upgrade a recognizable legacy role without moving files by hand. Operators see unsupported conflicts before changes begin.

## Requirements

1. Carry the project owner, contract links, local notes and line endings into Investigator. Rewrite only recognized role references.
2. Share migration checks between ordinary installed upgrade preview, incoming preview, apply preflight and full render. No standalone command, shutdown or manual result relay for preview. Explain conflicts and retain original files on refusal.
3. Preserve strict native skill ownership, path safety, collision and retry behavior.

## Scope

Framework migration, upgrade runner, tests and upgrade guidance. Exclude wholesale rewriting of user prose, historical records, alias support and downstream project edits.

## Acceptance Criteria

- [x] AC-1: A representative edited role previews successfully and migrates once with owner, paths and notes intact. A repeat render is stable.
- [x] AC-2: Unsupported roles, modified native skills and conflicting destinations fail preview and apply preflight before destructive writes. Report the path and a recovery action.
- [x] AC-3: The installed 1.59 runner automatically checks the selected package in ordinary preview. Accept local edits, report conflicts through the existing would_be_refused verdict, and recheck on apply before extraction. No special upgrade procedure.

## Tasks

- [x] Separate inspection from publication and preserve local guidance.
- [x] Connect upgrade checks and update instructions.
- [x] Exercise regressions and rehearse the local ZIP through the installed runner.

## Agent Execution Graph

1. Coordinator checks migration ownership and implements shared inspection.
2. QA verifies preview and publication against fixtures before packaging.

## Serialization Points

- `.wavefoundry/framework/scripts/upgrade_extensions.py`, `.wavefoundry/framework/scripts/render_agent_surfaces.py`
- `.wavefoundry/framework/scripts/investigator_migration.py`, `.wavefoundry/framework/scripts/upgrade_wavefoundry.py`
- `.wavefoundry/framework/scripts/tests/test_investigator_migration.py`, `.wavefoundry/framework/scripts/tests/test_upgrade_wavefoundry.py`
- `.wavefoundry/framework/seeds/`, `docs/prompts/upgrade-wavefoundry.prompt.md`

## Affected Architecture Docs

Upgrade guidance and changelog. No new public command or configuration.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Demonstrates preservation of local guidance. |
| AC-2 | required | Protects original files when ownership is unclear. |
| AC-3 | required | Establishes that the incoming archive catches conflicts missed by an older runner. |

## Progress Log

- Gapfill: MCP retrieval located the ownership check before admission. Direct Git reads supplied the deleted historical role and shell runs exercised both ZIPs, outside the live code index.

- 2026-12-15 — Traced the rejection to whole-file ownership checks at render time.

- 2026-12-15 — All 12 migration tests passed, including custom CRLF content, gated native ownership, refusal through both upgrade phases and stable rerender.

- 2026-12-15 — A disposable 1.59.0 project with the historical role, owner and contract edits and a native agent passed qah0 archive preview. A conflicting destination returned 3 where qags returned 0. With the new framework extracted, two full renders preserved guidance and produced a stable role. No downstream project was upgraded.

- 2026-12-15 — Reopened AC-3. The operator reported that qah0 required a shutdown, separate command and manual result relay. Verify the installed entry point.

- 2026-12-15 — All 14 focused tests passed. Installed 1.59.0+q7yp wf_cli upgrade --dry-run accepted the customized role with qahc. Adding a conflicting destination before apply triggered exit 3 before extraction. The next normal preview reported would_be_refused and named the conflict. Framework files, source and destination remained intact. Two renders with the extracted package preserved local edits.

## Decision Log

- Preserve strict ownership for executable host surfaces. Project role prose is editable.

## Risks

A broad string replacement could change a project identifier. Limit rewrites to recognized role text and test preservation.

## Session Handoff

See `docs/agents/session-handoff.md`.
