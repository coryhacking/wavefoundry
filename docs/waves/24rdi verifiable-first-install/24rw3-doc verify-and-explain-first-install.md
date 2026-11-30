# Verify and explain a first install without GitHub CLI

Spec ID: `24rw3-doc verify-and-explain-first-install`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-11-30
Wave: `24rdi verifiable-first-install`

## Rationale

In the submitted transcript the agent inferred system trust-store changes, questioned the build suffix and discovered the upgrade runner after getting install authorization. In the 1.57.0 archive the bootstrap starts after extraction and explains selective extraction under optional combined-pack wording. The release notes already have an install block that can supply the shared guidance.

## Product Intent

A newcomer can start on the release page, repository quick start or unopened archive and answer three questions before acting: which download is authentic to the release, what the installer may change, and how to preview those effects. AC-1 through AC-3 test what the user can establish without a preinstalled tool or agent.

## Requirements

1. Maintain a single source for a short Before you install section on the release page, README quick start and readable archive entry. Give each surface its appropriate filename, tag or link. Keep the digest of the completed zip external to the zip itself.
2. Lead with official release origin, asset choice, exact checksum lookup and an OS-native read-only check. A human or agent compares one matching filename before executing any archive member. Stop on mismatch, missing or ambiguous checksum. Explain the existing historical fallback separately, the future Immutable label and optional gh attestation path.
3. Explain the time-based build suffix, fresh-install members, minimal root launcher, and the purpose of the archive-only `upgrade/` folder. Explain that the launcher and folder stay in the archive on a fresh install. Replace blanket extraction examples that select all of `.wavefoundry/*` in the supported install surfaces. Summarize repo and user-home effects, host instructions/hooks, data indexed locally, network/download conditions and CA behavior, including the possible user-cache PEM and scope of process trust.
4. Route an accepted verified download through spec 24rdj’s preview and apply. Preserve the restart/resume boundary and genuine owner decisions. Coordinate install seeds and rendered prompts so a user following the shortcut receives the same guidance.

5. Before preview and again before apply, use the independently identified official repository, exact tag and verified bytes. Show the owner how to run the approved fingerprint against those same bytes. Exercise substitution at the download path between the two invocations during AC-3.

## Scope

Technical writer owns the release install block, README quick start, packaged bootstrap template and corresponding first-install seed/prompt guidance. Coordinate with the packaging owner at shared rendering points. Protect existing upgrade and downstream customized surfaces. Specs 24rdj and 24rdk own executable changes.

## Acceptance Criteria

- [x] AC-1: Generated release notes, README and packaged guidance carry the same actionable first-contact section and point to a checksum outside the archive. Without executing the zip, a reader can identify what gets extracted from either pack and explain that Wavefoundry uses existing CA settings for process TLS, may cache a merged PEM under the user's home, and leaves operating-system trust stores untouched.
- [x] AC-2: In a no-gh walkthrough a reader can verify the exact archive using the published checksum with macOS, Linux and Windows instructions. An altered copy and missing or duplicate matching rows produce a stop before preview. Guidance accurately distinguishes the checks available for 1.57.0 and future immutable versions.
- [x] AC-3: A reviewer independently follows the public instructions in a clean portfolio repo with an existing host config and the zip outside the repo. Record the checksum, predicted and observed effects, retained settings and every decision requested. After the owner accepts the preview for the named target, the workflow carries that authorization through Phase 1. A repeated workflow request for the same disclosed action fails the walkthrough. Identify material changes, unresolved choices and host-enforced permission prompts separately. Record any native platform or real-user experience still unmeasured.

## Tasks

- [x] Compose and render the shared install block with platform-specific commands and the version-specific public checksum reference.
- [x] Reconcile the canonical bootstrap, first-install prompts and quick start with the verified public commands from the other two specs.
- [x] Run the packaged first-contact walkthrough and known-bad checksum cases. Record gaps and ask for optional qualitative feedback on the first release that ships the flow.

## Agent Execution Graph

The writer can draft the static footprint early. Integration depends on both sibling specs. An independent reader then exercises the packaged instructions and records the resulting files.

## Serialization Points

- `.wavefoundry/framework/install/install-block.md`
- `.wavefoundry/framework/install/install-wavefoundry.template.md`
- `.wavefoundry/framework/seeds/011-install-wavefoundry-phase-1.prompt.md`
- `docs/prompts/install-wavefoundry.prompt.md`

## Affected Architecture Docs

Update docs/architecture/data-and-control-flow.md with the installer author in 24rdj. Keep one account of the published entry points.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Consistent first contact. |
| AC-2 | required | Independent integrity check. |
| AC-3 | required | Observed portfolio outcome. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-11-29 | Planned from the first-install report. | Read the packaged bootstrap and release install block. The reporter’s agent reached extraction. The transcript does not establish successful completion. |
| 2026-11-30 | Built-archive first-contact verification. | Candidate rdi2 contains the canonical section also displayed in README and release notes. OS-native SHA-256 accepted the expected private copy and stopped on modified bytes, missing or duplicate rows. Preview ran from an isolated Python command with no gh on PATH after replacement of the original download. The existing host config was the only target file afterward. Windows instructions were inspected only. |
| 2026-11-30 | Independent docs-contract walkthrough approved. | Candidate rdi5 matched all three first-contact surfaces. One disclosed Phase 1 decision carried through apply on the isolated rdi3 run. The public download was replaced while the private verified bytes stayed in use. The original reporter and native Windows remain field follow-ups after release. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-11-29 | Planner selected a shared short guide plus external release checksums. | It lets a reader assess the archive before execution. | Independent copies can disagree. Requiring gh adds a prerequisite specifically raised by the operator. The guide advises readers, while the negative walkthrough establishes where an agent following it must stop. |

## Risks

A readable guide cannot guarantee how a host interprets authorization. Record actual walkthrough evidence separately from rendered text and follow up with the reporting user after release.

## Session Handoff

See the containing wave for sequencing and the next review.
