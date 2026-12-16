# Preserve telemetry reads across SQLite builds with different WAL policies

Spec ID: `25doj-bug read-telemetry-across-sqlite-builds`
Spec Status: `planned`
Owner: Engineering
Status: planned
Last verified: 2026-12-06
Wave: 25dol runtime-and-install-compatibility

## Rationale

The report identified a possible loss of telemetry when the writer removes WAL sidecars and the next reader uses Apple SQLite. On this checkout the mixed-build sequence returned unavailable data from three production reader paths, including a reader using _open_read_store.

## Product Intent

A maintainer switching supported launchers should see the same persisted phase, retrieval count and applicability data. Concurrent writers must retain committed observations. AC-1 and AC-2 jointly establish correctness and safe access.

## Requirements

1. Address implement_stage_retrieval_calls, readers routed through _open_read_store such as latest_phase_id, and registered_applicability. Inventory the remaining callers before choosing a common read path.
2. Preserve normal locking and snapshot consistency on live stores. Preserve the existing treatment of absent, genuinely unreadable and invalid stores. A read request must never create a missing telemetry database or silently discard committed WAL content.
3. Before implementation, compare candidate read paths on the same clean, active-WAL and read-only-filesystem cases. Record file and sidecar changes, access required, values returned and behavior when a writer commits between detection and open. Keep live reads safe for concurrent writers. A solution that needs additional write authority or cannot return a current committed snapshot requires an operator decision before integration. A missing WAL file alone never establishes immutability.

## Scope

Context-efficiency store read compatibility, associated tests and its contract. Keep the test-only snapshot changes in 25doi independent. Setup-wide SQLite warnings and changes to APSW-managed index stores are outside this change.

## Acceptance Criteria

- [ ] AC-1: A writer that removes its WAL on close persists a realistic store. A reader linked to the affected SQLite returns the expected count, latest phase and applicability through the three product paths. Same-build controls produce the same values.
- [ ] AC-2: Exercise a live writer with a committed WAL-only row, and the transition from sidecar-free to active WAL. The reader sees a valid committed snapshot, including a commit completed before its read transaction begins. Missing stores remain absent, and genuinely denied access follows the documented unavailable path. Check any filesystem changes against the agreed read contract.

## Tasks

- [ ] Trace the participating read paths and their callers. Compare safe alternatives and resolve read permissions before integrating a fix.
- [ ] Add mixed-build and deterministic reader/writer controls; run context-efficiency suites and update the storage contract with verified platform limits.

## Agent Execution Graph

Architecture owns the read contract and candidate comparison. Implementation follows the selected design. QA independently exercises the mixed-build and live-writer controls.

## Serialization Points

- `.wavefoundry/framework/scripts/context_efficiency.py`
- `.wavefoundry/framework/scripts/tests/test_context_efficiency.py`
- `.wavefoundry/framework/scripts/tests/test_server_context_efficiency.py`

## Affected Architecture Docs

Update the context-efficiency storage and telemetry documentation for the chosen behavior, including actual filesystem effects and availability limits.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Reproduces the reported user-visible degradation. |
| AC-2 | required | Protects current data and access behavior. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-06 | Incoming report against v1.59.0 (1150935f) checked on 4f565966. | A Homebrew Python 3.14.8 / SQLite 3.53.4 writer followed by an Apple Python 3.9.6 / SQLite 3.54.0 reader yielded None for all three product calls. Same-build controls returned 1, phase p and the expected applicability map. In a live-WAL fixture the immutable reader missed the second committed row while a normal reader returned both. Ordinary read-only SQLite on the other build could create sidecars. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-06 | Track a product bug and qualify the read strategy before selecting a fallback. | Planner rejected inferring an immutable source from one observation that the WAL is absent. The live-WAL control lost a committed row. | Unconditional read-write fallback changes access requirements. A setup advisory alone leaves existing records unavailable to the caller. |

## Risks

Protocol choice remains open. A capability difference observed on this macOS setup does not establish a SQLite version cutoff. The Apple reproduction used an interpreter outside the supported Python range; confirm a supported mixed-build pair during qualification.

## Session Handoff

Admitted to this wave. See the [session handoff](../../agents/session-handoff.md) for current wave work.
