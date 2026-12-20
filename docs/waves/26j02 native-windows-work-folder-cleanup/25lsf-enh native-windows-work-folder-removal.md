# Remove a closed wave's work folder on native Windows

Spec ID: `25lsf-enh native-windows-work-folder-removal`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-19
Wave: 26j02 native-windows-work-folder-cleanup

## Rationale

On native Windows, `wf_close_wave` keeps the wave's work folder under `.wavefoundry/work/<key>/`, and `wf_cleanup_work(mode='apply')` refuses with `safe_work_io_unsupported`. Both refuse because `wave_work._SAFE_DELETE` is false there: the safe deletion path needs descriptor-relative calls (`dir_fd`, `O_NOFOLLOW`, `os.listdir` on a descriptor), and Windows Python provides none of them (executed on macOS by reading `wave_work.py`; the Windows absence of `dir_fd` is the documented CPython behaviour, `inferred` here because no Windows host was used). Wave 23q0t chose this refusal on purpose and left a Windows backend out of scope. A path-based delete would reintroduce link and junction races, so the backend needs its own review.

The result is that Windows checkouts collect closed waves' work folders until someone deletes them by hand. Spec 25h7u's close dry-run warning is off on native Windows for the same reason. The operator asked for this on 2026-12-09: "close should remove a work folder in windows". The operator chose to plan it as a follow-up wave with its own readiness review and Windows verification.

This changes the promise in `docs/architecture/contracts/mcp-tool-surface.md` for `wf_close_wave` work cleanup and for `wf_cleanup_work`, both of which state the native Windows refusal.

## Product Intent

An operator on native Windows who closes a wave gets the same result as on macOS and Linux: close removes the wave's owned work folder, and the close dry run warns before removal (spec 25h7u). `wf_cleanup_work` can apply on Windows too. Removal still never follows a link, junction or other reparse point out of the work folder, and still refuses, leaving the work in place, whenever it cannot prove the folder is the one it owns. macOS, Linux and WSL2 keep their current deletion path unchanged. AC-1 and AC-4 test the intent, because they need executed evidence from a native Windows host.

## Requirements

1. **Windows backend.** On native Windows, `wave_work` removes a work folder through handles, not paths. It opens the work root and the work folder with reparse points not followed (`FILE_FLAG_OPEN_REPARSE_POINT`, `FILE_FLAG_BACKUP_SEMANTICS`) and with a share mode that excludes delete, so neither can be renamed or replaced while removal runs. It enumerates and opens each entry relative to its parent directory handle. It deletes each entry through its own handle (delete disposition). A reparse point is removed as itself and never entered. The choice of Win32 or NT calls (for example `NtCreateFile` with a root directory handle, `GetFileInformationByHandleEx`, `SetFileInformationByHandle`) is the implementer's, through `ctypes` with no new dependency. A disposable native probe verified these primitives on Windows Server 2025. Verify the integrated backend separately.
2. **Same ownership rules.** Hold the verified owner against replacement and writes throughout removal. Recheck continued authority before each deletion, remove the owner last and restore it on failed close directory removal or report restoration failure. The Windows backend applies the same checks as the descriptor path before it removes anything: the owner file and generation for close cleanup, the preview token and owner fingerprint for `wf_cleanup_work`, the identity of each pinned directory (volume serial and file ID on Windows), and refusal on a nested volume. Any check it cannot perform leads to refusal with the work preserved, never to a path-based fallback.
3. **Selection.** `_SAFE_DELETE` (or its replacement) is true on native Windows only when the backend loads and a startup self-check passes. Otherwise the current `safe_work_io_unsupported` refusal stays. macOS, Linux and WSL2 keep the descriptor path byte for byte.
4. **Failures.** A partial failure reports the removed count and the failing entry, operation and Windows error code, as the descriptor path reports errno. A file held open by another process (a common Windows case) is a reported failure, not a retry loop.
5. **Callers.** Close cleanup and `wf_cleanup_work` apply use the backend. Spec 25h7u's dry-run warning turns on for native Windows whenever close would remove the folder.
6. **Docs and changelog.** The tool contract, close and upgrade guidance, `docs/references/native-windows-support.md` and the CHANGELOG state the new Windows behaviour and what was verified on which Windows version.

7. **Ownership lifecycle.** Enable native creation, verified description and reopen generation rotation so close receives a generation. Pin each component under the resolved root and refuse an unsafe parent, owner or identity. Close requires valid ownership. Explicit cleanup follows the existing tool contract, including safe missing owner tokens for leftovers. Keep the independent receipt snapshot path on its existing unsupported fallback when descriptor operations are absent. Never enable POSIX-only calls on Windows.
8. **Native verification.** Run focused tests via the operator-authorized temporary GitHub Actions branch on Windows Server 2025. Exercise the warning and cleanup through the actual lifecycle callers or isolated server fixtures. Validate the descriptor path on macOS and Linux.

## Scope

**Problem statement:** native Windows keeps closed waves' work folders because the safe deletion path has no Windows implementation.

**In scope:**

- A native Windows deletion backend in `wave_work.py` (or a new module it imports).
- Using it from close cleanup and `wf_cleanup_work` apply.
- Turning on 25h7u's warning on Windows.
- Tests: platform-independent tests of the selection and refusal logic, and Windows-only tests that run on a native Windows host.
- Docs and CHANGELOG.

**Out of scope:**

- Any change to the macOS, Linux or WSL2 deletion path.
- Automatic removal without proven ownership. Explicit operator cleanup retains its existing state and token checks.
- Bulk or age-based cleanup.
- ACL or permission changes, and taking ownership of files.
- Retrying deletion of files that another process holds open.

## Acceptance Criteria

- [x] AC-1: On a native Windows host, closing a wave whose work folder holds nested files and folders removes the folder, and the close dry run before it warns as 25h7u specifies. Evidence is executed on Windows, with the Windows and Python versions recorded.
- [x] AC-2: On a native Windows host, a junction and a directory symlink inside the work folder, each pointing at a folder outside it, are removed as links, and the targets' contents are unchanged afterwards. A variant without the backend's no-follow open fails this check.
- [x] AC-3: Native checkpoint tests attempt to replace a pinned parent or work folder with a junction and to replace or rewrite the owner. The OS must prevent substitution or cleanup must refuse before touching replacement data. Preserve the external sentinel, reject a stale generation, and retain retry authority after a partial failure or report failed restoration.
- [x] AC-4: On a native Windows host, `wf_cleanup_work` previews and then applies with its token, removing the folder. A wrong or stale token still refuses.
- [x] AC-5: When the backend cannot load or its self-check fails, close and `wf_cleanup_work` refuse with `safe_work_io_unsupported` and preserve the work, as today. This is tested on every platform by forcing the failure.
- [x] AC-6: The existing `wave_work` tests pass unchanged on macOS and Linux, showing the descriptor path is untouched.
- [x] AC-7: A file held open by another process makes removal report the removed count, the failing entry and the Windows error code, and leaves the remaining work in place (executed on Windows).
- [x] AC-8: The documents named in Requirement 6 state the Windows behaviour and the verified Windows version, and they validate.

## Tasks

- [x] Probe on a native Windows host that the chosen calls pin parents, open relative to a handle, refuse to follow reparse points and delete by handle; record the result before writing the backend.
- [x] Implement the backend and its self-check.
- [x] Wire close cleanup, `wf_cleanup_work` and the 25h7u warning to it.
- [x] Platform-independent tests for selection, refusal and reporting.
- [x] Windows-only tests for AC-1 to AC-4 and AC-7, run on a native Windows host.
- [x] Docs and CHANGELOG.

## Agent Execution Graph

The coordinator owns integration and verification. The implementer owns the Windows module, wave_work integration and tests. The technical writer owns the contract, decision record, native support and related work-folder guidance including seeds 160 and 190 and their local projections, plus the changelog. Reviewers are read-only. Protect unrelated prompts, POSIX safety checks, receipt storage and operator approval. The Windows probe comes first. The backend, wiring and tests follow it in order, and docs come last.

| Workstream | Owner | Depends On | Notes |
| ---------- | ----- | ---------- | ----- |
| windows-probe | implementer | none | Needs a native Windows host |
| backend | implementer | windows-probe | |
| wiring-and-tests | implementer | backend | Windows tests run on the Windows host |
| docs | implementer | wiring-and-tests | |

## Serialization Points

- `.wavefoundry/framework/scripts/wave_work.py`
- `.wavefoundry/framework/scripts/wf_server/server_impl.py`
- `.wavefoundry/framework/scripts/tests/`
- `docs/architecture/contracts/mcp-tool-surface.md`
- `docs/references/native-windows-support.md`

## Affected Architecture Docs

`docs/architecture/cross-cutting-concerns.md` if it states the Windows work-folder refusal (check at implementation), and `docs/architecture/contracts/mcp-tool-surface.md`. A new platform backend for a destructive operation is a lasting design choice, so record it in `docs/architecture/decisions/`.

## AC Priority

| AC | Priority | Rationale |
| ---- | -------- | --------- |
| AC-1 | required | The operator's request |
| AC-2 | required | Link safety is why the backend was deferred |
| AC-3 | required | Race safety is why the backend was deferred |
| AC-4 | required | Same refusal reason, same backend |
| AC-5 | required | Failure must keep today's safe refusal |
| AC-6 | required | Other platforms must not change |
| AC-7 | important | Common Windows failure must be reported clearly |
| AC-8 | required | Contract change |

## Progress Log

| Date | Update | Evidence |
| ---- | ------ | -------- |
| 2026-12-09 | Planned only, from the operator's 25h7u answer during wave 25h7s. Not admitted, prepared or implemented. | Operator 2026-12-09: "close should remove a work folder in windows"; then "Plan a follow-up wave" |
| 2026-12-19 | Native probe passed on Windows Server 2025 build 26100, CPython 3.12.10 AMD64. Rename and locked file returned error 32. The probe enumerated by handle, read volume and file identity, removed a junction without affecting its target, then deleted a file and directory by handle. This tests primitives only. | [Windows run 50558212203](https://github.com/coryhacking/wavefoundry/actions/runs/50558212203) at 1869004f74b0 |
| 2026-12-19 | Readback: AC-1 through AC-8 require native generation creation, verified cleanup, warnings, explicit tokens, link and race safety, partial-failure reporting, regression tests and guidance. Windows closes should remove owned scratch instead of retaining it. Keep descriptor-only receipt snapshots separate. | wave_work, Windows handle module, server, tests, docs and prompts |
| 2026-12-19 | Verified nested removal, warnings, stale authority, junctions, symlinks, partial failures and lock reporting on Windows Server 2025 build 26100 with Python 3.12.10 AMD64. A read-only control caught disabling no-follow. Fixed an enumeration bound collision and checked 610 files across multiple pages. | [Native and Linux checks](https://github.com/coryhacking/wavefoundry/actions/runs/50560745984) at 9b303a87d766, 24 Windows tests without skips, 133 Linux tests including 20 skips |
| 2026-12-19 | macOS passed all 109 unchanged work tests and 68 lifecycle tests. Full docs lint passed. The registry check caught the revised tool help. Verified the cleanup handler differs only in its docstring before refreshing its single digest. | test_wave_work, test_wave_work_lifecycle, test_mcp_tool_registry |
| 2026-12-19 | Updated three unsupported-host fixtures to disable both backends. Kept all existing assertions. The Windows control disabling no-follow failed test_junction_open_returns_link_identity as intended. The macOS registry and tool surface reruns passed 27 and 25 tests. | [Windows and Linux run](https://github.com/coryhacking/wavefoundry/actions/runs/50561626010) at aee15fc7aec3, 27 Windows tests with no skips and 135 Linux tests with 20 platform skips |
| 2026-12-19 | Registered the backend for extensions and reload. Kept strict volume checks alongside shared persisted identity validation. Updated the same-run identity census, regenerated the pre-edit hook and verified parity. The full run passed 14,336 tests including 35 skips. | [27 native tests and Linux controls](https://github.com/coryhacking/wavefoundry/actions/runs/50563258739), 5e8606d341ae, default run cf78d158fe06436a9f859e2ce70ac745 |
| 2026-12-19 | Delivery repair. Explicit cleanup now reclassifies the key before every deletion, including the final directory. The old path missed a record that appeared after deletion one and a reopen before final removal. Both native regressions failed on the old code and passed after repair. | [Two failures](https://github.com/coryhacking/wavefoundry/actions/runs/50566230953) and [29 passing Windows tests](https://github.com/coryhacking/wavefoundry/actions/runs/50566714122) at c357e7e7ec72, Linux 137 tests including 22 skips |

## Decision Log

| Date | Decision | Reason | Alternatives |
| ---- | -------- | ------ | ------------ |
| 2026-12-09 | Plan a native Windows backend as its own wave after 25h7s. | Operator answer: "Plan a follow-up wave". | Admit to 25h7s (rejected by the operator). |
| 2026-12-09 | Handle-based deletion with reparse points not followed and parents pinned by share mode. | Planner default. It is the Windows counterpart of the descriptor path and keeps 23q0t's safety argument. Efficacy: replaying the motivating case (close on Windows), the backend removes the folder where today it is kept; it controls the outcome, not advice. What it could get wrong: an API that follows a reparse point or allows a parent rename, which AC-2 and AC-3 test on Windows. | Path-based `shutil.rmtree` with `lstat` checks: reintroduces the link and junction races 23q0t rejected. Rename into a quarantine folder, then delete: still path-based at the rename. Print a manual delete command for the operator: does not do what the operator asked. |
| 2026-12-19 | Accept OS prevention of a rename as the safe outcome and require owner mutation controls. | Planner default after Windows returned 32 for the attempted rename. | Requiring refusal even when no substitution occurred would demand that the cleanup process detect another process’s failed operation. |

## Risks

| Risk | Mitigation |
| ---- | ---------- |
| Windows integration may differ from the probe. | Coordinator runs native tests on GitHub Actions windows-2025 and records versions and results before closure. |
| The Win32 or NT calls do not give the assumed guarantees (`inferred`). | The first task probes them on Windows before any backend code; if they fail, re-plan. |
| `ctypes` signatures differ between 32-bit and 64-bit Python or across Windows versions. | Self-check at load; refusal on failure (AC-5); record the versions tested. |
| Antivirus or indexers hold files open briefly, causing partial removal. | Report, do not retry (Requirement 4); the operator reruns `wf_cleanup_work`. |

## Session Handoff

See `docs/agents/session-handoff.md` for current session state.
