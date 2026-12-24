# Preserve historical routing aliases

Spec ID: `26w3c-bug migrate-legacy-routing-aliases`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-23
Wave: 26w3f safe-historical-upgrades

## Rationale

The 1.67.0 catalog parser refused the legacy alias table in 85 historical upstream indexes. Changing the headers alone still failed because the destination names a command.

## Product Intent

Upgrade a recognized legacy alias table without manual edits. Keep project wording and one live Investigate command. AC-1 and AC-2 establish this outcome together.

## Requirements

1. Treat Legacy Phrase and Routes To as a distinct alias schema. Change only unambiguous retired Guru destinations on recognized rows. Preserve original phrases, unrelated rows, formatting and project fields. Never count an alias as a live command.
2. Keep ambiguity checks, ignore examples and comments and give a location and safe remedy on refusal. Make repeated migration stable.

## Scope

**Problem statement:** The 1.67.0 catalog parser refused the legacy alias table in 85 historical upstream indexes. Changing the headers alone still failed because the destination names a command.

**In scope:**

- Engineering owns the migration and QA verifies the named callers. Constrain edits to recognized destination cells.

**Out of scope:**

- General table rewriting or reviving Guru as a live role.

## Acceptance Criteria

- [x] AC-1: The renderer, preview and audit agree on the historical table alongside a live command and on an alias-only catalog. The next render has one live Investigate row and identical output. Local aliases and notes survive.
- [x] AC-2: Unknown targets, malformed managed rows and conflicting live entries cannot cause an unsafe rewrite. Include fenced, commented and unrelated controls and the four-column regression.

## Tasks

- [x] Resolve alias destinations separately in the shared catalog parser.
- [x] Verify real consumer behavior and document live spelling normalization versus historical alias preservation.

## Agent Execution Graph

1. Confirm the historical failure and preservation controls.
2. Engineering implements the smallest safe repair.
3. QA verifies the changed caller before independent review.

## Serialization Points

The coordinator sequences shared renderer, test and contract edits and runs package rehearsals only on isolated targets.

**Review targets (repo-relative paths):**

- `.wavefoundry/framework/scripts/install_log_lib.py`
- `.wavefoundry/framework/scripts/render_agent_surfaces.py`
- `.wavefoundry/framework/scripts/tests/test_render_agent_surfaces.py`
- `.wavefoundry/framework/scripts/tests/test_install_log_lib.py`
- `.wavefoundry/framework/scripts/tests/test_investigator_migration.py`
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
| 2026-12-23 | Upstream 1.67.0 planning rehearsal | The 1.67.0 catalog parser refused the legacy alias table in 85 historical upstream indexes. Changing the headers alone still failed because the destination names a command. |
| 2026-12-23 | Separated historical destinations from the live command. The upgrade guidance explains the difference. | 29 focused tests passed in the catalog lane. Reconciled and rechecked 85 tagged prompt indexes. A second reconciliation was byte-stable. |
| 2026-12-23 | Isolated mutation checks | Counting historical aliases as live broke the audit test. Accepting unknown destinations broke the renderer refusal test. Both controls passed first. |
| 2026-12-23 | Delivery repair | Count only visible commands. Reproduced the indented example problem on spaces, tabs and mixed indentation, then verified inert examples and one active command. The targeted guard and repair run reported 546 tests with 7 skips. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-23 | Constrain edits to recognized destination cells. | Planner default for the requested simple upgrade. Revisit if the preserved control changes or the reported case still blocks. | Add command header synonyms or skip alias tables. The former misreads commands as paths and the latter leaves stale routes. |

## Risks

| Risk | Mitigation |
| --- | --- |
| Unrecognized local changes | Preserve evidence and refuse ambiguous edits. Replay real historical layouts. |
