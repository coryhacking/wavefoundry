# Make the SQLite snapshot and stats fixtures portable across WAL policies

Spec ID: `25doi-bug make-wal-test-fixtures-portable`
Spec Status: `planned`
Owner: Engineering
Status: planned
Last verified: 2026-12-06
Wave: 25dol runtime-and-install-compatibility

## Rationale

Two upstream test fixtures assume a particular SQLite build’s behavior when the last writer closes. The downstream report used Apple SQLite 3.51.0. Local probes reproduced the same premises with Apple SQLite 3.54.0.

## Product Intent

Maintainers running the suite against different SQLite builds should get the same logical snapshot and the same detector for unintended stats writes. AC-1 and AC-2 cover the two independent fixtures.

## Requirements

1. Open the private database copy in _snapshot_sqlite_dump read-write. Keep copying existing sidecars and keep every SQLite open for the dump off the original path.
2. Set up the stats sentinel with a committed transaction, then run and check a successful TRUNCATE checkpoint before closing the sole writer. In the private fixture only, verify any remaining WAL is empty before removing sidecars. Keep both post-report absence assertions.

## Scope

Only the two test fixtures and verification of their existing preservation guarantees. Production telemetry is tracked separately in spec 25doj.

## Acceptance Criteria

- [ ] AC-1: On a sidecar-free closed WAL database, a private writable copy yields the expected logical rows on both tested SQLite policies. The source database and sidecar inventory and bytes are unchanged by the helper. Also retain coverage of a snapshot with committed WAL content.
- [ ] AC-2: For both sidecar-retaining and sidecar-removing builds, prepare the sentinel with its committed row and no sidecars before calling stats. Both MCP and CLI stats tests pass with their original postconditions. A busy checkpoint or nonempty residual WAL must fail setup before deletion.

## Tasks

- [ ] Adjust the dump helper and run its caller tests with both policies.
- [ ] Adjust the stats fixture, preserve the original mutation checks and record evidence including a nonempty-WAL control.

## Agent Execution Graph

The two fixture edits can be developed separately. QA verifies the snapshots and both stats entry points before acceptance.

## Serialization Points

- `.wavefoundry/framework/scripts/tests/test_indexer.py`
- `.wavefoundry/framework/scripts/tests/test_stats_index_surfaces.py`

## Affected Architecture Docs

No architecture change. The production index and stats readers are outside this test-only change.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | A useful dump must preserve the original and retain committed rows. |
| AC-2 | required | The fixture must still detect unintended report writes. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-06 | Incoming report against v1.59.0 (1150935f) checked on 4f565966. | Homebrew CPython 3.14.8 / SQLite 3.53.4 closed without sidecars. Apple Python 3.9.6 / SQLite 3.54.0 failed the first read on the private read-only copy and returned an eight-line dump on the writable copy. The Apple writer left an empty WAL and 32768-byte SHM. The checkpoint failed inside the transaction and returned (0,0,0) after commit. Removing the private sidecars preserved the sentinel row. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-06 | Normalize only disposable fixtures. | Planner selected the tested private-copy and post-commit checkpoint changes. | Skipping assertions on Apple weakens the test. Opening the original writable would undermine the snapshot check. |

## Risks

The Apple interpreter here served as a carrier for its SQLite build. Re-running the affected files on supported Python linked against that build remains a delivery qualification.

## Session Handoff

Admitted to this wave. See the [session handoff](../../agents/session-handoff.md) for current wave work.
