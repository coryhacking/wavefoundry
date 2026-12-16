# Guide Windows upgrades past the older pack-staging refusal

Spec ID: `25hin-doc qualify-windows-legacy-runner-upgrade-route`
Spec Status: `planned`
Owner: Release Engineering
Status: planned
Last verified: 2026-12-07
Wave: 25hio windows-upgrade-recovery-and-guidance

## Rationale

The installed runner stages the incoming archive before the incoming fix is available. A controlled handle/path ctime difference reproduced the private-pack refusal in the tagged 1.35.0 runner and allowed staging in the released 1.59.0 runner. The 1.36 changelog explains why a patched installation retains its patch during that upgrade. An operator encountering the refusal for the first time needs an actionable route. [Field triage](../../reports/windows-upgrade-1.35-to-1.59-triage.md)

## Product Intent

A Windows maintainer starting at 1.35.0+py0a can identify the reported refusal, preserve the installation and reach a fixed runner with pack verification intact. The release guide distinguishes the rehearsed procedure from expected Windows behavior pending field confirmation.

## Requirements

1. Give the exact failure, the role of the installed version, relevant phase and prerequisites in guidance discoverable from the upgrade instructions and release notes.
2. Compare an existing supported out-of-band upgrade or bridge, if available, with a narrowly versioned, maintainer-reviewed backport of the upstream cross-kind comparison. Identify how to obtain and verify the chosen inputs, retry at the correct phase, and recover if verification fails. Confirm command availability against the installed release.
3. Preserve archive verification, ownership, recorded proof shape, same-kind identity checks and cleanup. A real identity change requires investigation. Restrict any workaround to the exact versions and failure it was qualified for.

## Scope

Release instructions, existing staging/guard regression tests as controls, and a disposable replay with simulated Windows file identity behavior. Ship the instructions via the maintained framework upgrade guidance and the release note. If neither candidate route works with existing artifacts, record the specific blocker and bring the necessary tooling or distribution change back for separate scope approval.

## Acceptance Criteria

- [ ] AC-1: Starting from the exact field diagnostic, a tester finds a single supported set of version-specific instructions from the normal upgrade entry point. They identify the installed runner as the failing component and can identify the prerequisites and rollback point before making changes.
- [ ] AC-2: From the tagged old runner, reproduce the diagnostic with a controlled handle/path ctime difference. Replay the proposed published route in a disposable checkout using real versioned inputs and archive validation. Verify staging, interruption, supported resume, cleanup and final version. Record commands, results, simulated Windows boundaries and expected native behavior. Independently review the release-specific code and instructions against the replay.
- [ ] AC-3: Exercise a genuine pack identity or digest mismatch as a negative control. The route preserves refusal and evidence for investigation. Confirm that the procedure preserves same-kind checks and the five-field proof for resume and cleanup.
- [ ] AC-4: The authored guidance validates and identifies when to stop for support, including unsupported versions or an unresolved mismatch.

## Tasks

- [ ] Inspect the installed runner and published artifacts for a supported entry point. Test candidate procedures on isolated copies and record why one is selected.
- [ ] Rehearse the chosen route and negative control, recording simulated conditions, observed results, reviewer conclusions and where an operator can safely retry.
- [ ] Update release and distributed upgrade guidance, cross-link the native Windows guide, then check commands, relative links and document validation.

## Agent Execution Graph

Release engineering identifies candidate procedures. QA and security evaluate the successful and refused paths. The technical writer publishes the qualified procedure after those checks.

## Serialization Points

- `.wavefoundry/framework/seeds/160-upgrade-wavefoundry.prompt.md`
- `.wavefoundry/framework/scripts/upgrade_wavefoundry.py`, `.wavefoundry/framework/scripts/upgrade_extensions.py`
- `.wavefoundry/framework/scripts/tests/test_verified_pack_stat_kinds.py`
- `docs/references/native-windows-support.md`, `docs/prompts/upgrade-wavefoundry.prompt.md`

Coordinate the shared Windows guide and release notes with the interpreter-guidance owner. The two procedures can be qualified independently.

## Affected Architecture Docs

Existing pack ownership and integrity contracts remain in force. Update operator-facing upgrade guidance and its rendered surface. A route requiring a protocol change returns to planning.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Operators must find and identify the applicable procedure. |
| AC-2 | required | The old runner is the obstacle on the reported host. |
| AC-3 | required | Recovery must preserve pack integrity and resume behavior. |
| AC-4 | required | The published route must be usable and bounded. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-07 | Planning replay found a ctime-only divergence across tagged and released runners. Pack validation was stubbed in that isolation probe. The end-to-end native procedure remains unverified. | Linked triage; current verified-pack identity suite. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-07 | Qualify a version-specific route before publishing commands. Prefer an existing supported bridge if the controlled replay shows it can run before old-runner staging. | A regular retry still enters the old staging code. A narrow backport needs its own distribution and version match. | A changelog explanation alone leaves a first-time operator stuck. Globally dropping ctime changes proof shape and weakens comparisons within the same stat kind. |

## Risks

The older runner may have no supported standalone bridge. Record availability and provenance before committing to a procedure. Track a native Windows rehearsal after release; until then, label platform-specific behavior as expected.
