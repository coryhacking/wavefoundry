# Make scanner recovery and packaged binary verification actionable

Spec ID: `24lft-bug explain-scan-recovery-and-verify-packaged-assets`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-11-28
Wave: 24l51 install-coverage-and-scan-recovery

## Rationale

The upgrade docs gate can surface an outstanding guard skip for unchanged input outside its changed-file scan. The generic retry message omits the canonical recovery command. Each of the two shipped tokenizer binaries currently gets an unscanned warning even when its bytes match the pinned distribution assets.

## Product Intent

An operator can recover an outstanding eligible scan through one documented command and distinguish verified shipped data from unscanned files or damaged package assets.

## Requirements

1. Name the public incremental secrets scan for retryable guard rows, with full mode available for a full baseline. Preserve the specific remedies for fixed input and work limits. Clarify that reevaluation determines whether the row clears.
2. Use the existing pinned tokenizer verification for the actual package asset under the target being scanned. Keep trusted identity, compressed and bounded decompressed checks, existing manifest checks and the file-access boundaries. Qualify the notice as integrity verification and keep the intentional skip in coverage reporting.
3. Make unverifiable candidate assets actionable and retain the evidence of incomplete or unscanned coverage. Files sharing a suffix or basename outside those two packaged locations follow ordinary scanner policy.

## Scope

Includes the shared scan completion guidance and skip reporter as observed through CLI, docs validation and MCP. Preserve the existing retry selection, scan-ledger writes, ceilings, findings semantics and upgrade docs gate scope.

## Acceptance Criteria

- [x] AC-1: Given a retained retryable row for an unchanged tracked file, surface an actionable incremental scan command in the docs-gate failure. Run the command with a warm cache and prove successful reevaluation clears the row and the next gate can pass. Repeat for confirmed deletion, continuing failure and an unrelated scan. A fixed-limit case retains its named remedy.
- [x] AC-2: Both intact shipped assets yield bounded neutral manifest-verification output without receiving content-scan credit. A same-name file elsewhere receives the normal warning. A distinct target root with altered bytes never inherits verification of the running framework’s clean copy.
- [x] AC-3: After successful verification, replace the bytes, remove or corrupt the manifest, or replace the file with an oversize input or a symlink. None receives a verified message. Corrupt canonical data is actionable through the public result and cannot silently pass as verified or clean. Exercise the reporting behavior on both serial and worker paths.

## Tasks

- [x] Route retryable ledger guidance to the existing public scan modes, preserving fixed-limit remedies.
- [x] Connect the two designated asset locations to bounded pinned verification and report the result in scanner skip diagnostics.
- [x] Test warm-cache repair, persistent failures, asset integrity and target isolation through public entry points.

## Agent Execution Graph

1. The implementer reproduces the current producer and consumer behavior in a temporary target repository.
2. The implementer updates the owners and aligns public guidance.
3. QA verifies the normal entry points, compatibility cases and failure cases.

## Serialization Points

- `.wavefoundry/framework/scripts/scanner_skips.py`
- `.wavefoundry/framework/scripts/wave_lint_lib/secrets_validators.py`
- `.wavefoundry/framework/scripts/wave_lint_lib/secret_tokenizer.py`
- `.wavefoundry/framework/scan/manifest.json`
- `.wavefoundry/framework/scripts/tests/test_scan_completion.py`
- `.wavefoundry/framework/scripts/tests/test_secret_tokenizer.py`
- `docs/architecture/contracts/mcp-tool-surface.md`

## Affected Architecture Docs

Update scanner completion and recovery guidance in `docs/architecture/contracts/mcp-tool-surface.md` if public diagnostics change.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Proves recovery works with the normal public command. |
| AC-2 | required | Preserves correct coverage and prevents cross-target trust. |
| AC-3 | required | Prevents optimistic integrity claims after replacement. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-11-28 | Reviewed the plan against operator feedback and existing tests. | Direct guidance probe returned only “inspect completion details and retry.” Existing cache-retry, scanner-ledger and tokenizer integrity tests passed. |
| 2026-11-28 | Readback: Give retryable incomplete scans an executable incremental recovery command. Verify the actual target’s two shipped data files using the pinned tokenizer manifest, bounded reads and both hashes before describing their identity. | AC-1 through AC-3 cover scanner guidance, tokenizer verification, skip reporting, their public contract and focused tests. A matching package file keeps its binary exclusion; a damaged copy yields an incomplete scan. |
| 2026-11-28 | Implemented incremental recovery guidance and target-local, bounded manifest checks for the two packaged binaries. Successful verification leaves the binary omission in coverage. Failed checks retain actionable evidence. | The scanner completion tests cover tracked incremental CLI recovery, intact assets and a lookalike, malformed or absent manifest, corrupt and oversized content, internal and external links, and actual spawn workers. Existing tests cover warm cache, unrelated changes, continued failure, removal and both cache producers. |
| 2026-11-28 | Guard deletion and loosening controls rejected six isolated mutants. | Removing the command failed `test_retryable_ledger_diagnostic_names_working_incremental_cli`. Basename-only eligibility failed `test_verified_target_assets_keep_binary_coverage_and_lookalike_warning`. Omitting the raw manifest pin, raising the read cap, or allowing an internal link each failed `test_unverifiable_target_asset_after_verification_blocks_coverage`. Following an identical-byte link in the rules fingerprint failed `test_incremental_cli_rechecks_warm_target_replaced_with_identical_symlink`. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-11-28 | Recommend explicit incremental recovery. | run_secrets_scan.py unions outstanding rows back after cache filtering. | An unconditional full scan during every upgrade. |
| 2026-11-28 | Keep provenance and scan coverage distinct. | secret_tokenizer.verify_assets checks pins and bounds. Binary-file policy intentionally skips a content scan. | A name-based allowlist or reporting verified assets as scanned. |

## Risks

| Risk | Mitigation |
| --- | --- |
| A verifier bound to its importing framework can certify the wrong target. | Use two distinct temporary roots and a modified asset after a warm verification. |

## Session Handoff

See `docs/agents/session-handoff.md` for current session state.
