# Preserve inherited Windows permissions during Investigator migration

Spec ID: `26mjh-bug windows-inherited-role-acl`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-21
Wave: 26mji windows-role-permissions

## Rationale

On Windows Server 2022 and 2025, preview and apply in 1.64.0 rejected an edited Guru role on NTFS. GetFileSecurityW reported zero inheritance flags where PowerShell and GetNamedSecurityInfoW found three inherited entries. The [native comparison](https://github.com/coryhacking/wavefoundry/actions/runs/50750356810) also found that a changed owner could trigger an earlier file-change check. Verify the cause separately.

## Product Intent

Teams upgrading Windows checkouts can carry their local instructions forward with the same access protections. A retry after interruption must retain the last good copy. This supports reliable handoff in Horizon 3 of VISION.md.

## Requirements

1. Read the owner, group and DACL with inheritance flags intact. Release Windows allocations on success and failure. Fail closed on unavailable or malformed metadata.
2. Preserve file identity and change checks, containment, role recognition, exact replacement, permissions and retry safeguards. Distinguish owner mismatch from a real file race where the platform allows.
3. Exercise the released regression and the fix with independent native permissions evidence.

## Scope

**Problem statement:** Ordinary inherited roles can block an upgrade.

**In scope:** The Windows protection reader and consistency checks for the role move, regression tests, temporary read-only Windows Actions verification and release notes.

**Out of scope:** Rewriting permissions, allowing explicit rules, changing POSIX behavior, changing unrelated upgrades or adding a permanent CI service.

## Acceptance Criteria

- [x] AC-1: On native NTFS preview makes no change, apply preserves edited CRLF content, owner, group and inherited access, and a subsequent render is stable.
- [x] AC-2: Retry reuses an identical, equally protected destination. Preview and apply preserve both files on a different owner, protected destination or broader access. Evidence identifies which guard intervenes.
- [x] AC-3: Explicit or protected sources, failed security reads, malformed data and file changes block migration. Native allocations have bounded lifetime on every read.
- [x] AC-4: Native regression checks on Windows Server 2022 and 2025 distinguish the failing release from the candidate. The local framework suite passes.

## Tasks

- [x] Add regression coverage and reproduce the Windows failure.
- [x] Correct the native read and verify identity checks without loosening protections.
- [x] Run focused checks and both NTFS jobs, then qualify the framework.

## Agent Execution Graph

1. QA establishes independent native fixtures and refusal checks.
2. The implementer corrects the reader and investigates metadata consistency.
3. The coordinator compares the native runs and submits the resulting diff for independent review.

## Serialization Points

**Review targets (repo-relative paths):**

- `.wavefoundry/framework/scripts/investigator_migration.py`
- `.wavefoundry/framework/scripts/tests/test_investigator_migration.py`
- `.github/workflows/native-acl.yml`

The workflow exists only on the verification branch. Release notes belong in CHANGELOG.md.

## Affected Architecture Docs

N/A. The module retains the existing role preservation contract and ownership boundaries.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Establishes the intended upgrade outcome. |
| AC-2 | required | Prevents data loss after interruption. |
| AC-3 | required | Protects restricted files and native resources. |
| AC-4 | required | Synthetic descriptors missed the reported regression. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-21 | Confirmed 1.64.0 failure on both runners. | GitHub Actions run 50750356810 |
| 2026-12-21 | Readback: AC-1 through AC-4 require unchanged preview, safe role migration and retry, malformed metadata refusal and native verification. Compare the old and new readers on NTFS and distinguish owner rejection from actual file replacement. | 26mjh |
| 2026-12-21 | Native run [50836761762](https://github.com/coryhacking/wavefoundry/actions/runs/50836761762) reproduced the 1.64.0 failure and passed all ten candidate checks on both NTFS runners. The owner mismatch reached the destination comparison. Focused guards ran 176 tests with seven Windows skips locally. The first hosted run could not load Get-Acl, so the fixture lets PowerShell load its own modules. | 26mjh |
| 2026-12-21 | Guard mutation replay: removing DACL alignment, SID overlap, owner or group checks, ACE size or inheritance failed test_windows_inheritance_requires_intact_inherited_entries. Skipping native validation or LocalFree failed test_windows_reader_releases_owned_buffers_and_propagates_failures. All eight mutations were detected after adding targeted controls. The earlier default suite was interrupted for these test changes. | 26mjh |
| 2026-12-21 | Final native [run 50841344193](https://github.com/coryhacking/wavefoundry/actions/runs/50841344193) reproduced 1.64.0 and passed ten tests per runner without skips. Default qualification reported 14,404 tests in 279 files with 44 skips and no failures. Receipt b9a2efcf4065400b8316b440eb9e5cca. | 26mjh |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-21 | Use GetNamedSecurityInfoW and retain the strict validator. | Native comparison preserved inheritance flags. | Ignoring missing flags would admit explicit rules. |

## Risks

| Risk | Mitigation |
| --- | --- |
| An unrelated refusal masks a failed owner check. | Inspect the native cause and assert the refusal path. |

## Session Handoff

See `docs/agents/session-handoff.md` for current session state.
