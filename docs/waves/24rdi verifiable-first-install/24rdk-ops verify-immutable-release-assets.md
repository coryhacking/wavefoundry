# Verify immutable release assets

Spec ID: `24rdk-ops verify-immutable-release-assets`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-11-30
Wave: `24rdi verifiable-first-install`

## Rationale

The GitHub API reported immutable=false for v1.57.0. Its downloaded checksum list and local framework zip agreed. A checksum published alongside a replaceable asset cannot establish that the publisher left those bytes unchanged after release.

## Product Intent

A release engineer can tell whether GitHub published and locked the intended artifacts. A portfolio owner can still verify downloaded bytes using the official release and native hashing tools. AC-1 through AC-3 cover the publisher's claim and its limits.

## Requirements

1. Plan the repository owner’s one-time enablement of GitHub immutable releases for future publications. Keep the setting change explicit and separately authorized. Preserve the existing SHA256SUMS asset and support for already published mutable versions.
2. Integrate immutable-release verification with the official release path. Preflight the publisher’s required tooling and permissions where observable. Stage all intended assets before publication. Verify the published tag/commit and every intended uploaded asset, including SHA256SUMS, against the release attestation and local bytes before reporting verified success.
3. Separate an unpublished or incomplete draft, a published release awaiting verification, and a verified release. Provide recovery against the existing tag and bytes after interruption. A failed post-publication check cannot silently replace or delete a published asset. Keep the consumer CLI optional and preserve local packaging and dry-run behavior.

4. Retain or reconstruct the expected complete candidate manifest from trusted local assets and the intended stamp commit for retries. Compare exact asset names and digests, including unexpected draft assets, and the tag commit. A published release retry is verification-only.

## Scope

Release engineering owns build_pack.py, its focused tests and the packaging runbook. The maintainer owns GitHub settings and official publication. No retroactive change to 1.57.0, signing-key rollout or mandatory consumer tool. Spec 24rw3 owns user-facing verification guidance.

## Acceptance Criteria

- [x] AC-1: A publisher rehearsal verifies the exact candidate tag, source/stamp relationship and complete asset set, including optional distributions when supplied. Substituting an asset or returning a mutable release prevents a verified-success result.
- [x] AC-2: A missing publisher capability, partial upload or post-publication verification failure reports the phase and a recoverable next action. Retrying verification preserves the published release. Dry run neither publishes nor claims live attestation.
- [x] AC-3: The release runbook distinguishes prospective immutable releases from 1.57.0, records the setting owner, and gives an executable first-release verification procedure. Keep any live result explicitly pending until an authorized immutable publication supplies it.

## Tasks

- [x] Check GitHub's documented immutable-release lifecycle and available publisher CLI capabilities against the current release sequence.
- [x] Implement preflight, asset verification and recovery reporting with isolated release-service fixtures covering success, tampering and partial completion.
- [x] Document the owner action and first live publication evidence. Record rehearsal and live observations distinctly.

## Agent Execution Graph

The release engineer establishes the draft/publish boundary before implementing verification. QA exercises the failure paths before the maintainer uses the runbook on an authorized publication.

## Serialization Points

- `.wavefoundry/framework/scripts/build_pack.py`
- `.wavefoundry/framework/scripts/tests/`
- `docs/prompts/package-wavefoundry.prompt.md`

## Affected Architecture Docs

Update docs/architecture/testing-architecture.md and the release procedure for the boundary between fixture qualification and hosted evidence.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Release identity. |
| AC-2 | required | Recoverable publication. |
| AC-3 | required | Hosted evidence boundary. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-11-29 | Planned from the first-install report. | Checked the published release through the GitHub API and compared the local zip digest. Future release verification remains unexercised. |
| 2026-11-30 | Implemented and rehearsed prospective immutable publication and retained-candidate recovery. | Seven focused tests exercised real local Git stamp, annotated tag and pushes into a local bare repository plus a simulated GitHub service. The fixture staged the draft, checked names/digests and required per-file attestations. Missing permission, unknown CLI operation, partial drafts, wrong commit, extra or changed assets, mutable releases, missing published bytes and a refused SHA256SUMS attestation were covered. The runbook preserves 1.57.0 checksum verification and assigns the first hosted result to an authorized future publication. |
| 2026-11-30 | Verified that the guards change the outcome. | In-memory removal of the immutable-state refusal, stamp comparison and per-file attestation loop each failed its targeted test. No hosted release or settings change took place. |
| 2026-11-30 | Repaired delivery finding on an empty or incomplete recovery manifest. | Nine publisher tests passed. Both initial publication and retry validate the expected names from the committed framework and model versions, canonical asset paths and bytes, exact SHA256SUMS content, the local tag and archive provenance before remote writes. Empty, missing, duplicate, malformed and wrong-stamp fixtures made zero GitHub calls. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-11-29 | Planner selected GitHub immutable releases and publisher-side verification. | The hosting service locks the published assets and the release job checks the artifacts before reporting success. | Checksums alone leave same-release replacement possible. A separate signing-key infrastructure introduces key distribution and recovery work outside the requested first-install scope. |

## Risks

Hosted immutability cannot be proven by a simulated release. Keep its first live evidence as a release-owner obligation. See [GitHub release verification](https://docs.github.com/en/code-security/how-tos/secure-your-supply-chain/secure-your-dependencies/verify-release-integrity).

## Session Handoff

See the containing wave for sequencing and the next review.
