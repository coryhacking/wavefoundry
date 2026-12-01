# Restore scanner pre-flight on native Windows

Spec ID: `24vcr-bug windows-scanner-preview-home`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-01
Wave: 24vcs windows-upgrade-scanner-preview

## Rationale

A Windows 11 operator using Python 3.14 reported that Waveforge’s v1.57.0 upgrade refused valid local scan rules. The incoming validator ran with only locale values and SystemRoot. Without its Windows profile environment, Python could not resolve the home directory. A compatible ruleset worked with an ordinary environment. The upstream scanner staging script matches the v1.57.0 tag. The field reproduction was on the distribution; establish the upstream path separately.

## Product Intent

A Windows operator can preview an upgrade with valid local scan rules, including from the affected installed version through a verified upgrade path. The operator can distinguish a failed validation process from an incompatible ruleset and recover without disabling the check. AC-1 through AC-3 establish this outcome within their reported platform coverage.

## Requirements

1. Ensure the isolated incoming validator can validate independently of an incidental home or shared-venv lookup. Test with Windows profile and drive/path parent environments as well as no available home. Prefer deferring unrelated initialization when preview never uses it. Preserve existing locale and SystemRoot handling. Keep the child environment restricted and retain interpreter isolation.
2. Preserve the gate for incompatible rules and unavailable validation. For unavailable validation give a distinct bounded operator-facing diagnosis and relevant recovery guidance. Keep child output, local paths, environment values and rule contents out of failure text. Preserve actual rules errors and not-applicable behavior.
3. Trace which runner owns the gate before upgrade adoption. Exercise or document a supported route for an affected installed version, including any necessary release bridge. Evaluate the shared tool environment setting against the actual subprocess and import chain. Forward it only if needed and compatible with the isolation contract.
4. Distinguish portable or simulated Windows evidence, native execution and the downstream field report. Record a short native end-user verification using the official package.

## Scope

Limit changes to scanner preview, its public upgrade diagnostics, necessary upgrade routing, regression checks and release guidance. Preserve POSIX behavior unless a failing case demonstrates a need. Keep ZIP trust verification, staging, rules and the secrets scan intact.

## Acceptance Criteria

- [x] AC-1: Valid local rules pass the isolated preview with Windows profile variables and drive/path fallback. A cleared-environment control demonstrates the prior home-resolution failure. Unrelated variables, Python path injection and credentials stay absent. A no-rules project retains its documented result.
- [x] AC-2: Through public preview, incompatible project rules and an unavailable validator both block adoption with distinguishable safe diagnoses. Each gives relevant guidance, and a marker in child error output is absent from the public response.
- [x] AC-3: Starting from the affected release, demonstrate which executable performs preview and provide a tested recovery or upgrade path that preserves all validation. Record OS, interpreter, artifact identity and limits. Document the tool-environment decision from source and a bounded observation.

## Tasks

- [x] Reproduce home lookup with a scrubbed environment and trace the failing dependency and real upgrade entry.
- [x] Implement and test the narrow environment and operator diagnostics, including both Windows home forms, failure controls and unaffected POSIX.
- [x] Verify the old-to-new path, record unsupported or untested cases, and prepare release guidance.

## Agent Execution Graph

The implementer owns scanner and upgrade changes. Independent QA verifies the field case and the older-release route. Code and security reviewers check the isolated launch and output boundaries. Release review checks the documented recovery.

## Serialization Points

- `.wavefoundry/framework/scripts/scanner_upgrade.py`, `.wavefoundry/framework/scripts/upgrade_wavefoundry.py`, `.wavefoundry/framework/scripts/tests/test_scanner_upgrade.py`
- `.wavefoundry/framework/scripts/upgrade_bridge_bootstrap.py`, `.wavefoundry/framework/scripts/build_pack.py`

- `.wavefoundry/framework/scripts/wave_lint_lib/secrets_validators.py`, `.wavefoundry/framework/scripts/lifecycle_id.py`

- `.wavefoundry/framework/scripts/tests/test_secrets_validators.py`, `.wavefoundry/framework/scripts/tests/test_distribution_seams.py`

## Affected Architecture Docs

Review the upgrade and scanner contracts for changes to public failure diagnostics. Document the release-specific route and native acceptance steps in release guidance.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Restore the blocked Windows preview without weakening isolation. |
| AC-2 | required | Direct recovery to the failing component. |
| AC-3 | required | An operator starting at the affected version must be able to reach the fix. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-01 | Planned from the Waveforge Windows 11 field report. | Upstream v1.57.0 scanner source and operator report |

**Readback.** Restore rules validation by deferring the unused finding-ID import. Keep the environment restricted and the gate intact. Verify both the 1.57 launcher consuming incoming dependencies and the new launcher diagnostic.

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-01 | Preserve the child allowlist and isolate preview from unnecessary initialization. Validate the old-code window. | Planner decision given that a valid file was refused before adoption. | Inheriting the full parent environment exposes unrelated values. Editing valid rules or skipping the gate would leave the reported failure unresolved. |

## Risks

Simulating Windows string expansion does not exercise native process startup. An installed runner may execute before the fixed code is adopted. Report both limitations explicitly until direct checks settle them.

## Session Handoff

See the wave for current reviews and release status.
