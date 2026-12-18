# Preserve telemetry reads across SQLite builds with different WAL policies

Spec ID: `25doj-bug read-telemetry-across-sqlite-builds`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-18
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

- [x] AC-1: A writer that removes its WAL on close persists a realistic store. A reader linked to the affected SQLite returns the expected count, latest phase and applicability through the three product paths. Same-build controls produce the same values.
- [x] AC-2: Exercise a live writer with a committed WAL-only row, and the transition from sidecar-free to active WAL. The reader sees a valid committed snapshot, including a commit completed before its read transaction begins. Missing stores remain absent, and genuinely denied access follows the documented unavailable path. Check any filesystem changes against the agreed read contract.

## Tasks

- [x] Trace the participating read paths and their callers. Compare safe alternatives and resolve read permissions before integrating a fix.
- [x] Add mixed-build and deterministic reader/writer controls; run context-efficiency suites and update the storage contract with verified platform limits.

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
| 2026-12-18 | Readback: AC-1 and AC-2 restore count 1, phase p and applicability in place of three unavailable results while retaining live commits and denied access behavior. Change context_efficiency.py, separate reader tests and the storage reference. Leave fixture portability to 25doi. | Gapfill: loaded_code_stale and stale project index. Direct reads found separate retrieval and applicability opens plus shared sealed, latest phase, health, snapshot, general totals, pending and gap readers. Consumers include server_impl, context_efficiency_handlers and memory_supply. |
| 2026-12-18 | Compared identical disposable Homebrew 3.53.4 stores with Apple 3.54.0. Apple failed clean, both read live commits. Immutable missed the second commit even after detection. Read-write requested extra authority. | Isolated APSW 3.53.4.0 read 1/p then 2/q on live and transition, including applicability changes. Clean reads left 0-byte WAL and 32768-byte SHM, live reads changed SHM. Apple retry succeeded. Median helper time 51.5 ms over 12 runs. Protected directory without sidecars failed, existing readable sidecars worked. |
| 2026-12-18 | The coordinator selected the read-only design within the admitted scope. AC-1 and AC-2 passed in the first six reader tests. | Diagnostic Apple Python 3.9.6 only. Separate sidecar-free copies forced Apple 3.54.0 through each reader. A writer committed after detection and before the probe. The retry counted both events. Same-build, denied, missing, invalid and snapshot controls passed. |
| 2026-12-18 | The coordinator chose a fixed read-only schema probe followed by one native retry. The child verifies APSW against setup_requirements.APSW_REQUIREMENT, SQLite against that release, database read-only mode and query_only. | Default managed Python runs with -IBS, empty environment, discarded streams and run_with_tree_kill at three seconds. No target-selected interpreter, shell or caller SQL. Deferred setup annotations allow the diagnostic Python 3.9 import. The subprocess census includes this call. |
| 2026-12-18 | Supported pair passed on macOS. CPython 3.14.8 wrote with SQLite 3.53.4 and read with Apple 3.54.0. The native control first reproduced CANTOPEN. Independent clean copies returned 1, p and {"x":"p"}. The post-detection commit yielded 2. | The command below printed 3.14.8 mixed-build PASS. The disposable 25doi adapter reexports system SQLite and disables the two unavailable extension-loading calls. This qualifies the actual reader paths on that combination, without claiming stock Homebrew links Apple SQLite or qualifying extension loading. Apple Python 3.9.6 remains diagnostic only. |
| 2026-12-18 | Focused tests passed. Updated docs/references/context-efficiency.md. Coordinator owns data-and-control-flow.md. | From scripts, `PYTHONPATH=tests python3 -B -m unittest test_context_efficiency test_context_efficiency_readers test_server_context_efficiency test_tree_kill_routing.ClassificationTests test_tree_kill_routing.GrandchildTests test_tree_kill_routing.SlicedWaitTests` passed 284 tests. One unclosed SQLite ResourceWarning surfaced during the combined run. The isolated eight reader tests passed on 3.11.17 and 3.14.8 with ResourceWarning promoted to error. Different HOME and absent managed environment each passed six with two host skips. |
| 2026-12-18 | Nine disposable mutants failed as expected. | Removing query_only, the schema read or the probe failed check_mixed_build. Removing pin verification failed test_wrong_pin_and_protected_directory. Removing BEGIN failed test_same_build_and_live_snapshot. Removing the interpreter restriction failed test_reject_project_interpreter. Allowing a second probe failed test_only_one_retry_for_cantopen. Dropping -S failed test_bounded_isolated_probe. Removing the access check failed test_missing_denied_and_invalid. |

**Supported-pair reproduction.** Run from the repository root with the disposable
25doi CPython 3.14 adapter files `_sqlite3.so` and `libsqlite3.0.dylib` copied
into the indicated temporary directory. The adapter is excluded from delivery.
The writer uses its ordinary SQLite binding. Only the reader loads the adapter.

```sh
PYTHONPATH=.wavefoundry/framework/scripts/tests python3.14 -B - <<'PY'
import sys, sqlite3
from pathlib import Path
from test_context_efficiency_readers import TelemetryReaders
assert sys.version_info[:3] == (3,14,8) and sqlite3.sqlite_version == "3.53.4"
adapter = Path(".wavefoundry/work/25dol/25doj").resolve()
prefix = f"import sys; sys.path.insert(0,{str(adapter)!r}); import sqlite3; assert sqlite3.sqlite_version == '3.54.0';"
case = TelemetryReaders()
try:
    case.setUp()
    case.check_mixed_build(sys.executable, prefix)
    print("3.14.8 mixed-build PASS")
finally:
    case.doCleanups()
PY
```

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-06 | Track a product bug and qualify the read strategy before selecting a fallback. | Planner rejected inferring an immutable source from one observation that the WAL is absent. The live-WAL control lost a committed row. | Unconditional read-write fallback changes access requirements. A setup advisory alone leaves existing records unavailable to the caller. |
| 2026-12-18 | The coordinator selected isolated pinned APSW with read-only access. Use a fixed schema read then retry the native transaction once. | Normal SQLite sidecar behavior is permitted. Keeping query results in the native reader avoids an arbitrary SQL or data channel and preserves all nine operations. | No write escalation or inference of immutability. Fail closed if the runtime or sidecars are unavailable. |

## Risks

A capability difference observed on this macOS setup does not establish a SQLite version cutoff. The supported-pair run used a disposable adapter. If the trusted runtime is absent or sidecars disappear before the bounded retry, telemetry may remain unavailable.

## Session Handoff

Admitted to this wave. See the [session handoff](../../agents/session-handoff.md) for current wave work.
