# Explain shared tool environment startup and repair

Spec ID: `24jhx-enh explain-shared-environment-startup-and-repair`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-11-28
Wave: `24l52 setup-and-upgrade-diagnostics`

## Rationale

`venv_bootstrap.activate_tool_venv` reports a minor-version mismatch on stderr before the host can connect. The partial-setup guard in `setup_reconciliation.py` can also refuse for checkpoint or publication reasons beyond a pending conversion.

## Product Intent

An operator can identify the interpreter and environment involved in a failed launch, inspect the failure after the host closes, and understand what a full setup would change.

## Requirements

1. Identify the launcher, environment and platform-specific repair command in a fatal mismatch.
2. Keep one best-effort bounded diagnostic for hidden startup stderr.
3. Show a read-only summary before a mutating setup starts.
4. Explain each known reason a partial setup cannot reconcile storage.

## Scope

Cover the fatal bootstrap branch, full setup preflight and existing partial-setup refusals. Format the same diagnostic facts consistently across terminal and host surfaces.

Outside this change are process termination, enforcing an external-terminal requirement, general-purpose logging and changing the generated python3 registration.

## Acceptance Criteria

- [x] AC-1: Launch with differing Python minors. Stderr names both minors, sys.executable, the selected environment path and the established setup command. Stdout stays clean and the original exit and repair behavior hold.
- [x] AC-2: In an identified project with safe writable cache state, two simultaneous failing launches leave at most one complete private bounded diagnostic snapshot under the project cache. Unsafe or unidentifiable roots, symlinked components, hard-linked files and write failures preserve the original diagnostic and exit. No external target changes. Read-only checks and successful launches produce no trace.
- [x] AC-3: Run setup with a real or simulated host, missing uv or environment metadata, and known or unobservable consumers. Before mutation, show available tool-environment minor and uv version, observed host/process identities with safe identifiers, the scope of discovery or unknown values, and advice to stop consumers and run setup externally when relevant. No process is stopped and check/JSON protocol remains parseable.
- [x] AC-4: For a conversion-pending, checkpoint-only and other supported partial-setup refusal, the same refusal code and full setup remedy persist without mutation. For a known conversion identify store, known source and target versions and expected publication. Unavailable version or cause is described accurately.

## Tasks

- [x] Reuse the current command and storage assessment projections for bootstrap, preflight and refusal text.
- [x] Use an established contained-write primitive for the private last-failure record, with bounded work and safe fallback before startup.
- [x] Exercise public bootstrap and setup entry points for each acceptance case, including concurrent writers and missing process visibility.

## Agent Execution Graph

1. Framework implementer traces the existing producers and consumers and updates the contracts and implementation.
2. QA exercises the acceptance matrix through the public entry points. The technical writer reconciles public guidance with the verified outputs.

## Serialization Points

- `.wavefoundry/framework/scripts/venv_bootstrap.py`
- `.wavefoundry/framework/scripts/setup_reconciliation.py`
- `.wavefoundry/framework/scripts/setup_wavefoundry.py`
- `.wavefoundry/framework/scripts/sqlite_storage_migration.py`
- `.wavefoundry/framework/scripts/tests/test_venv_bootstrap.py`
- `.wavefoundry/framework/scripts/tests/test_setup_reconciliation.py`

## Affected Architecture Docs

Update `docs/contributing/build-and-verification.md` with the trace location, preflight interpretation and recovery commands.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Identify the launcher, environment and platform-specific repair command in a fatal mismatch. |
| AC-2 | required | Keep one best-effort bounded diagnostic for hidden startup stderr. |
| AC-3 | required | Show a read-only summary before a mutating setup starts. |
| AC-4 | required | Explain each known reason a partial setup cannot reconcile storage. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-11-28 | Readback: On a fatal MCP bootstrap mismatch, preserve exit 2 and stderr and save one private failure line for the identified target. Show read-only setup environment observations before reconciliation. Explain a partial refusal from the storage state already inspected. | AC-1 through AC-4; bootstrap, setup, reconciliation and their public entry tests. |
| 2026-11-28 | Validated the report and reviewed the proposed boundaries. | `venv_bootstrap.activate_tool_venv` reports a minor-version mismatch on stderr before the host can connect. The partial-setup guard in `setup_reconciliation.py` can also refuse for checkpoint or publication reasons beyond a pending conversion. |
| 2026-11-28 | Implemented and exercised the fatal activation path and earlier MCP readiness refusal. Simultaneous launches produced one private complete line; dry-run, absent markers and linked destinations preserved the original exit and external bytes. Tested setup preflight before mutation, unavailable observations and partial storage refusals. | 187 setup and bootstrap tests passed. The 95 adjacent startup and uv tests passed with the pip-cache test rerun under normal filesystem permissions. |
| 2026-11-28 | Seven isolated mutations distinguished skipped hard-link validation, ordinary link-following writes, persistent dry-run output, missing project identification, omitted early diagnostics, omitted preflight and generic storage refusal. | The public MCP test caught the five bootstrap mutations; setup preflight and schema-seven partial refusal tests caught the other two. Work area: `.wavefoundry/work/24l52/24jhx-mutants.log`. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-11-28 | Keep one complete last-failure snapshot in an identified project. | A startup failure explains a single repair, and a contained replacement limits disk use. | Append-only history would require rotation, locking and retention policy. |

## Risks

| Risk | Mitigation |
| --- | --- |
| Inferring all shared environment consumers from repository host records could give false reassurance. | Describe discovery scope, unknowns and safe process identifiers. Never imply that a missing record proves the environment idle. |

## Session Handoff

See `docs/agents/session-handoff.md` for current session state.
