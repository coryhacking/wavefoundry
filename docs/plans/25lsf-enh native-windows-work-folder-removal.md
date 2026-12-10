# Remove a closed wave's work folder on native Windows

Spec ID: `25lsf-enh native-windows-work-folder-removal`
Spec Status: `planned`
Owner: Engineering
Status: planned
Last verified: 2026-12-09
Wave: TBD

## Rationale

On native Windows, `wf_close_wave` keeps the wave's work folder under `.wavefoundry/work/<key>/`, and `wf_cleanup_work(mode='apply')` refuses with `safe_work_io_unsupported`. Both refuse because `wave_work._SAFE_DELETE` is false there: the safe deletion path needs descriptor-relative calls (`dir_fd`, `O_NOFOLLOW`, `os.listdir` on a descriptor), and Windows Python provides none of them (executed on macOS by reading `wave_work.py`; the Windows absence of `dir_fd` is the documented CPython behaviour, `inferred` here because no Windows host was used). Wave 23q0t chose this refusal on purpose and left a Windows backend out of scope. A path-based delete would reintroduce link and junction races, so the backend needs its own review.

The result is that Windows checkouts collect closed waves' work folders until someone deletes them by hand. Spec 25h7u's close dry-run warning is off on native Windows for the same reason. The operator asked for this on 2026-12-09: "close should remove a work folder in windows". The operator chose to plan it as a follow-up wave with its own readiness review and Windows verification.

This changes the promise in `docs/architecture/contracts/mcp-tool-surface.md` for `wf_close_wave` work cleanup and for `wf_cleanup_work`, both of which state the native Windows refusal.

## Product Intent

An operator on native Windows who closes a wave gets the same result as on macOS and Linux: close removes the wave's owned work folder, and the close dry run warns before removal (spec 25h7u). `wf_cleanup_work` can apply on Windows too. Removal still never follows a link, junction or other reparse point out of the work folder, and still refuses, leaving the work in place, whenever it cannot prove the folder is the one it owns. macOS, Linux and WSL2 keep their current deletion path unchanged. AC-1 and AC-4 test the intent, because they need executed evidence from a native Windows host.

## Requirements

1. **Windows backend.** On native Windows, `wave_work` removes a work folder through handles, not paths. It opens the work root and the work folder with reparse points not followed (`FILE_FLAG_OPEN_REPARSE_POINT`, `FILE_FLAG_BACKUP_SEMANTICS`) and with a share mode that excludes delete, so neither can be renamed or replaced while removal runs. It enumerates and opens each entry relative to its parent directory handle. It deletes each entry through its own handle (delete disposition). A reparse point is removed as itself and never entered. The choice of Win32 or NT calls (for example `NtCreateFile` with a root directory handle, `GetFileInformationByHandleEx`, `SetFileInformationByHandle`) is the implementer's, through `ctypes` with no new dependency. That these calls give the guarantees above is `inferred` and is the first premise readiness must probe.
2. **Same ownership rules.** The Windows backend applies the same checks as the descriptor path before it removes anything: the owner file and generation for close cleanup, the preview token and owner fingerprint for `wf_cleanup_work`, the identity of each pinned directory (volume serial and file ID on Windows), and refusal on a nested volume. Any check it cannot perform leads to refusal with the work preserved, never to a path-based fallback.
3. **Selection.** `_SAFE_DELETE` (or its replacement) is true on native Windows only when the backend loads and a startup self-check passes. Otherwise the current `safe_work_io_unsupported` refusal stays. macOS, Linux and WSL2 keep the descriptor path byte for byte.
4. **Failures.** A partial failure reports the removed count and the failing entry, operation and Windows error code, as the descriptor path reports errno. A file held open by another process (a common Windows case) is a reported failure, not a retry loop.
5. **Callers.** Close cleanup and `wf_cleanup_work` apply use the backend. Spec 25h7u's dry-run warning turns on for native Windows whenever close would remove the folder.
6. **Docs and changelog.** The tool contract, close and upgrade guidance, `docs/references/native-windows-support.md` and the CHANGELOG state the new Windows behaviour and what was verified on which Windows version.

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
- Removing folders whose ownership cannot be proved (an unowned or ambiguous folder stays, as today).
- Bulk or age-based cleanup.
- ACL or permission changes, and taking ownership of files.
- Retrying deletion of files that another process holds open.

## Acceptance Criteria

- [ ] AC-1: On a native Windows host, closing a wave whose work folder holds nested files and folders removes the folder, and the close dry run before it warns as 25h7u specifies. Evidence is executed on Windows, with the Windows and Python versions recorded.
- [ ] AC-2: On a native Windows host, a junction and a directory symlink inside the work folder, each pointing at a folder outside it, are removed as links, and the targets' contents are unchanged afterwards. A variant without the backend's no-follow open fails this check.
- [ ] AC-3: On a native Windows host, replacing the work folder or a parent with a junction between the ownership check and removal (through the existing `_checkpoint` test seam) leads to refusal with nothing outside the work folder removed.
- [ ] AC-4: On a native Windows host, `wf_cleanup_work` previews and then applies with its token, removing the folder. A wrong or stale token still refuses.
- [ ] AC-5: When the backend cannot load or its self-check fails, close and `wf_cleanup_work` refuse with `safe_work_io_unsupported` and preserve the work, as today. This is tested on every platform by forcing the failure.
- [ ] AC-6: The existing `wave_work` tests pass unchanged on macOS and Linux, showing the descriptor path is untouched.
- [ ] AC-7: A file held open by another process makes removal report the removed count, the failing entry and the Windows error code, and leaves the remaining work in place (executed on Windows).
- [ ] AC-8: The documents named in Requirement 6 state the Windows behaviour and the verified Windows version, and they validate.

## Tasks

- [ ] Probe on a native Windows host that the chosen calls pin parents, open relative to a handle, refuse to follow reparse points and delete by handle; record the result before writing the backend.
- [ ] Implement the backend and its self-check.
- [ ] Wire close cleanup, `wf_cleanup_work` and the 25h7u warning to it.
- [ ] Platform-independent tests for selection, refusal and reporting.
- [ ] Windows-only tests for AC-1 to AC-4 and AC-7, run on a native Windows host.
- [ ] Docs and CHANGELOG.

## Agent Execution Graph

The Windows probe comes first; the backend, wiring and tests follow it in order, and docs come last.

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

## Decision Log

| Date | Decision | Reason | Alternatives |
| ---- | -------- | ------ | ------------ |
| 2026-12-09 | Plan a native Windows backend as its own wave after 25h7s. | Operator answer: "Plan a follow-up wave". | Admit to 25h7s (rejected by the operator). |
| 2026-12-09 | Handle-based deletion with reparse points not followed and parents pinned by share mode. | Planner default. It is the Windows counterpart of the descriptor path and keeps 23q0t's safety argument. Efficacy: replaying the motivating case (close on Windows), the backend removes the folder where today it is kept; it controls the outcome, not advice. What it could get wrong: an API that follows a reparse point or allows a parent rename, which AC-2 and AC-3 test on Windows. | Path-based `shutil.rmtree` with `lstat` checks: reintroduces the link and junction races 23q0t rejected. Rename into a quarantine folder, then delete: still path-based at the rename. Print a manual delete command for the operator: does not do what the operator asked. |

## Risks

| Risk | Mitigation |
| ---- | ---------- |
| No native Windows host is available to this checkout's agents, and Windows evidence is required for AC-1 to AC-4 and AC-7. | Readiness names the Windows host and who runs it before implementation starts; without one the wave cannot close. Open question for the operator. |
| The Win32 or NT calls do not give the assumed guarantees (`inferred`). | The first task probes them on Windows before any backend code; if they fail, re-plan. |
| `ctypes` signatures differ between 32-bit and 64-bit Python or across Windows versions. | Self-check at load; refusal on failure (AC-5); record the versions tested. |
| Antivirus or indexers hold files open briefly, causing partial removal. | Report, do not retry (Requirement 4); the operator reruns `wf_cleanup_work`. |

## Session Handoff

See `docs/agents/session-handoff.md` for current session state.
