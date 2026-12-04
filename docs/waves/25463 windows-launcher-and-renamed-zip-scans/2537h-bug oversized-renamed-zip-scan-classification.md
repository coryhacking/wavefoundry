# Recognize oversized ZIP archives under unfamiliar names

Spec ID: `2537h-bug oversized-renamed-zip-scan-classification`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-03
Wave: 25463 windows-launcher-and-renamed-zip-scans

## Rationale

The published 1.58.0 scanner returned one incomplete file for a 16 MB ZIP named with an unfamiliar suffix. The same bytes with `.zip` and a 1 MiB prefix with the unfamiliar suffix were intentional skips. The incomplete row can stop the upgrade docs gate.

## Product Intent

An old ZIP backup with an unfamiliar suffix does not prevent the docs gate from completing. Oversized files that could contain scannable text still surface as incomplete.

## Requirements

1. Keep extension fast paths and the current size limit. For an oversized regular non-record file that reached the limit guard, recognize the ZIP format using bounded reads. Check the leading ZIP local record and the archive directory structure without opening entries or loading the full directory. Keep ambiguous, unreadable and nonregular files incomplete.
2. Report a recognized ZIP as an intentional binary content skip and retain the scanner's existing metadata-only evaluation where available. Keep the record-document guard and fixed-limit behavior for large text, including UTF-16.
3. Use the existing skip ledger and docs-gate outcomes. A successful classification must make the report clear that archive contents were omitted.

## Scope

Scanner classification, focused tests and scanner coverage documentation are in scope. Inspecting archive entries, changing the 5 MiB cap, or broadening the existing NUL-byte heuristic is outside this spec.

## Acceptance Criteria

- [x] AC-1: A valid ZIP larger than the size cap is intentionally skipped with either a recognized or unfamiliar extension. The unfamiliar extension reaches the incomplete counter on the released implementation.
- [x] AC-2: Oversized UTF-8 and UTF-16 text, a ZIP with missing or invalid directory metadata and oversized record documents stay incomplete. Tests show the archive check avoids reading member contents and honors a fixed metadata read budget.
- [x] AC-3: The public scanner omits the archive from incomplete-file failures and still reports eligible oversized text. Recognized binaries follow the existing metadata-only route.

## Tasks

- [x] Implement the bounded ZIP recognition at the existing size guard.
- [x] Verify scanner outcomes, metadata behavior and unchanged controls.
- [x] Document scanner coverage and the downstream verification pair.

## Agent Execution Graph

One scanner implementation and verification sequence. The sibling launcher spec shares no code paths.

## Serialization Points

- `.wavefoundry/framework/scripts/wave_lint_lib/secrets_validators.py`
- `.wavefoundry/framework/scripts/tests/test_secrets_validators.py`
- `docs/contributing/build-and-verification.md`

## Affected Architecture Docs

Describe the coverage decision in the existing scanner verification guide. The scanner owns classification and the docs gate continues to consume its incomplete result.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Clears the reported false incomplete scan. |
| AC-2 | required | Preserves coverage and resource limits. |
| AC-3 | required | Verifies the effective docs-gate input. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-03 | Reproduced the one-file incomplete failure and binary skip controls. | Published 1.58.0 ZIP, checksum verified, macOS scratch scan with publication disabled. |

| 2026-12-03 | The scanner suite passed 175 tests. The old binary classification fails the public renamed-ZIP test. An unconditional classification fails the invalid-directory control. The official 1.58.0 ZIP also qualifies under an unfamiliar suffix. | Ordinary ZIP reads 98 bytes of headers. The bounded tail for ZIP comments can include adjacent raw bytes, up to 65,655 bytes total. It never opens or decompresses entries. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-03 | Recognize oversized ZIPs by bounded archive structure. | The operator approved the narrow ZIP behavior. The same bytes under two names reproduced unequal treatment on 1.58.0. | A filename allowlist misses renamed archives. A generic NUL check changes treatment of UTF-16. |

## Risks

The check intentionally omits archive contents. ZIP variants outside the bounded structure check retain the fixed-limit diagnosis. Downstream QA should compare the same ZIP under both names and retain a text control.
