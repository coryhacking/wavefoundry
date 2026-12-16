# Refresh the uv bootstrap pin for 1.60.0

Spec ID: `265lh-maint refresh-uv-bootstrap-pin`
Spec Status: `planned`
Owner: Engineering
Status: planned
Last verified: 2026-12-15
Wave: 266ug uv-bootstrap-0-13-10

## Rationale

Packaging step 3 calls for the newest uv release at least 21 days old with wheels for Windows, Linux and macOS. PyPI published 18 wheels for 0.13.10 on 2026-11-24 before 21:02 UTC. They qualify for the 1.60.0 build.

## Product Intent

Machines without uv can install the current eligible bootstrap version with verified wheel hashes. Ordinary setup keeps any existing uv.

## Requirements

1. Pin uv 0.13.10 and its complete PyPI wheel inventory together.
2. Preserve version discovery, opt-in upgrades and hash enforcement.

## Scope

Only the two constants in setup_index.py and a changelog entry. No runtime logic, model or dependency resolution changes.

## Acceptance Criteria

- [ ] AC-1: The requirement and all 18 filename and SHA-256 pairs exactly match the eligible release at https://pypi.org/pypi/uv/0.13.10/json. The set covers all three platforms.
- [ ] AC-2: Existing tests verify hash enforcement and retention of installed uv during normal setup. Release notes state who receives the new version.

## Tasks

- [ ] Replace the pin and wheel hashes together and update the changelog.
- [ ] Compare the published metadata independently and run the setup tests.

## Agent Execution Graph

1. Implementer updates the two constants from PyPI.
2. Reviewers compare the result with metadata and setup tests.

## Serialization Points

- `.wavefoundry/framework/scripts/setup_index.py`

## Affected Architecture Docs

The bootstrap contract is unchanged. Record the release in CHANGELOG.md.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Incomplete hashes block installation on affected platforms. |
| AC-2 | required | Protects existing installations and download verification. |

## Progress Log

- 2026-12-15 — Confirmed the eligible release date and wheel count with PyPI.

- 2026-12-15 — The trial matched 18 published hashes and passed 220 managed tests. Reverted both constants and the changelog at operator direction. No bootstrap change is included in 1.60.0.

## Decision Log

- The operator deferred the pin change to retain the version exercised in local projects. Recheck eligibility before resuming.

- Keep the fallback version and every accepted wheel hash in one change.

## Risks

An incorrect digest could reject a valid wheel. Compare the complete mapping with PyPI again after editing.

## Session Handoff

See `docs/agents/session-handoff.md`.
