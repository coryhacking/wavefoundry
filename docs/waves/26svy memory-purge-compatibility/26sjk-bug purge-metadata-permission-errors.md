# Report denied purge metadata consistently across Python versions

Spec ID: `26sjk-bug purge-metadata-permission-errors`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-23
Wave: 26svy memory-purge-compatibility

## Rationale

The 1.66.1 memory reader checks symlinks before its guarded file lookup. On Python 3.11.17 and 3.13.16 a denied lookup raised PermissionError at memory_records.py:1353. The named regression and a temporary directory without search permission reproduced it. Python 3.14.8 returned the expected ValueError. The release supports Python 3.11 and newer.

## Product Intent

Memory tools and downstream callers can distinguish an absent purge history from a history they cannot inspect on supported Python versions. A denial must stop processing before the caller can treat purged memories as new.

## Requirements

1. Normalize denied metadata checks on the disposition file and its parent in the shared path helper. Raise the existing unreadable ValueError and retain the OS cause for diagnosis.
2. Preserve the empty result for absent history, rejection of symlinks and escapes, and regular file and contents checks. Refuse to update history on denied metadata.

## Scope

**Problem statement:** A version-dependent symlink query can leak an OS exception before the reader checks file type.

**In scope:**

- Guard metadata probes in the shared path helper, extend regression coverage and describe the patch in CHANGELOG.md.

**Out of scope:**

- Changes to memory format, policy, counts, caller error codes, dependencies and release tooling.

## Acceptance Criteria

- [x] AC-1: The existing absence and denial test passes on the affected interpreters. Denied file or parent metadata returns the unreadable ValueError with its OS cause in both reader and recorder. No write follows denial.
- [x] AC-2: Missing history still loads as an empty set, valid history round trips, and symlinks at either level still fail. Exercise the corrected denial behavior alongside these controls and run the full framework suite.

## Tasks

- [x] Extend the denial regression to the parent and recording path and verify failure before the fix.
- [x] Guard the metadata checks and verify errors and controls across available supported interpreters.
- [x] Document the patch and verify the full default suite.

## Agent Execution Graph

1. QA reproduces the metadata denial.
2. Engineering fixes the shared check and runs focused tests.
3. Run the full framework suite and review the result independently.

## Serialization Points

**Review targets (repo-relative paths):**

- `.wavefoundry/framework/scripts/memory_records.py`
- `.wavefoundry/framework/scripts/tests/test_memory_records.py`

## Affected Architecture Docs

N/A. This restores the existing error contract within the memory module. Storage and caller interfaces stay unchanged.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Directly tests the reported error and write safety. |
| AC-2 | required | A denial must remain distinct from safe absence and rejected paths. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-23 | Reproduced on 1.66.1 | test_purge_authority_distinguishes_absence_from_denied_metadata and a real directory denial on Python 3.11 and 3.13 |
| 2026-12-23 | Added test_purge_metadata_denial_stops_before_writes. Before the fix Python 3.14.8 missed parent denial and attempted mkdir on file denial. | The original test also failed on Python 3.12.15 before the fix. |
| 2026-12-23 | Both denial tests passed on Python 3.11.17, 3.12.15, 3.13.16 and 3.14.8. | Temporary roots on each interpreter proved absence, round trip, real denied directory access on load and record with unchanged bytes, and rejection of dangling file and parent links. All 23 path containment tests passed on 3.14.8. |
| 2026-12-23 | Documented the fix in the 1.66.2 changelog and ran the full suite via run_tests.py. | Default report 7c3e5c799ea0 passed with 14,576 tests in 283 files, 44 skips. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-23 | Check link metadata explicitly under error handling. | Planner chose direct lstat because is_symlink can also suppress errors on newer interpreters. | Weakening the regression would leave direct callers exposed. |

## Risks

| Risk | Mitigation |
| --- | --- |
| Treating any failed lookup as missing could allow a write. | Only tolerate FileNotFoundError for absent paths and check the parent independently. |

## Session Handoff

See `docs/agents/session-handoff.md` for current session state.
