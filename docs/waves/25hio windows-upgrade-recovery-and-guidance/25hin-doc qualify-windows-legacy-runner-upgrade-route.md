# Guide Windows upgrades past the older pack-staging refusal

Spec ID: `25hin-doc qualify-windows-legacy-runner-upgrade-route`
Spec Status: `implemented`
Owner: Release Engineering
Status: implemented
Last verified: 2026-12-18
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

- [x] AC-1: Starting from the exact field diagnostic, a tester finds a single supported set of version-specific instructions from the normal upgrade entry point. They identify the installed runner as the failing component and can identify the prerequisites and rollback point before making changes.
- [x] AC-2: From the tagged old runner, reproduce the diagnostic with a controlled handle/path ctime difference. Replay the proposed published route in a disposable checkout using real versioned inputs and archive validation. Verify staging, interruption, supported resume, cleanup and final version. Record commands, results, simulated Windows boundaries and expected native behavior. Independently review the release-specific code and instructions against the replay.
- [x] AC-3: Exercise a genuine pack identity or digest mismatch as a negative control. The route preserves refusal and evidence for investigation. Confirm that the procedure preserves same-kind checks and the five-field proof for resume and cleanup.
- [x] AC-4: The authored guidance validates and identifies when to stop for support, including unsupported versions or an unresolved mismatch.

## Tasks

- [x] Inspect the installed runner and published artifacts for a supported entry point. Test candidate procedures on isolated copies and record why one is selected.
- [x] Rehearse the chosen route and negative control, recording simulated conditions, observed results, reviewer conclusions and where an operator can safely retry.
- [x] Update release and distributed upgrade guidance, cross-link the native Windows guide, then check commands, relative links and document validation.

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
| 2026-12-18 | Readback: AC-1–4. Replace a failing installed-runner retry with a rehearsed verified release entry point. Check interruption, cleanup and refusal on actual changes. | Upgrade seed and prompt, changelog and focused controls only. No protocol or native guide edits. Gapfill: stale MCP code and project index, direct reads and local memory brief (zero advisories). |
| 2026-12-18 | Selected the verified executable zip for protocol 2. Its incoming runner staged q7yp under shifted handle ctime. The installed tag refused the same bytes. | A changed continuation archive returned storage_pack_changed (exit 3), leaving the checkpoint byte-identical. |
| 2026-12-18 | Published the recovery steps in seed 160 and the local prompt with a changelog pointer. | Verified the diagnostic, digest, both help outputs, nested storage arguments, local link targets and seed/prompt parity. `.wavefoundry/bin/wf docs-lint --read-only` passed. |

**Replay evidence, 2026-12-18.** On macOS with Python 3.14, extract `git archive v1.35.0` (1c5ba851) into disposable roots. Use the tag’s `upgrade_protocol.build_protocol_metadata(release_version="1.35.0+py0a", build_id="py0a", artifact_type="feature")` and `build_pack.write_manifest(fw, build_pack.collect_files(fw))` to supply the protocol file and MANIFEST that source checkouts lack. An initial source-only probe without the manifest left obsolete seeds behind. Keep the manifest in installed fixtures. The compact target used the same framework, launchers, AGENTS and prompts with minimal project docs. No existing semantic index. Local model bundle 3 was available.

- Verify `wavefoundry-1.59.0.q7yp.zip` with `shasum -a 256`. Result `875f9fb2304b9e55237f31719025d2a76a4345b47b00701088256b5a5ea247da`, provenance f147732a. The runner and extension matched v1.59.0 byte for byte. A disposable PYTHONPATH sitecustomize wrapped os.fstat only inside `_stage_pack_for_consumption`, adding 1,000 ns to st_ctime_ns. Trace output confirmed the tagged, incoming and resumed runners saw the shift. No validation stub in the replay.
- With Z set to the absolute executable ZIP path, `python3 .wavefoundry/framework/scripts/upgrade_wavefoundry.py --root . --pack "$Z" --yes` produced `upgrade_protocol_invalid: cannot freeze selected feature pack: verified private pack changed before validation` before extraction. The first probe confirmed the executable preview needs host confirmation. `python3 "$Z" --root . --confirm-hosts-stopped --dry-run` passed. Without dry-run, the executable returned incoming_runner_ready and child exit 3 with storage_restart_required. The outer recovery command targets the ZIP, whose protocol-2 entry rejects an existing checkpoint. Use the nested storage command.
- Run `python3 .wavefoundry/framework/scripts/upgrade_wavefoundry.py --root "$PWD" --pack "$retained" --yes --confirm-hosts-stopped` with the recorded archive. First substitute a second copy with an appended byte. Exit 3 with storage_pack_changed, unchanged receipt by cmp, original evidence preserved. Correct bytes resumed to docs_gate. Reconcile the three flagged managed regions with the released renderer’s reconcile_review_policy_surfaces and reconcile_review_protocol_surfaces. The compact fixture also needed its missing required project docs, factor roles and workflow config. Run `python3 .wavefoundry/framework/scripts/upgrade_wavefoundry.py --root . --resume-after-gate`. Both docs gates passed.
- Following [safe retry guidance](../../principles/engineering-safe-retry.md), interrupt the full checkout’s index child with SIGINT. Premature `--cleanup` refused with exit 1 and post_docs_gate. The checkpoint remained identical by cmp and the retained ZIP still matched the release hash. The separate embedded source identity has four fields. Private staging and durable guard proofs retain five.
- `python3 -B .wavefoundry/framework/scripts/tests/test_verified_pack_stat_kinds.py` passed 12 tests on both the working scripts and v1.59.0 scripts. With scripts and tests on PYTHONPATH, `python3 -B -m unittest test_index_upgrade_guard.DurableIndexGuardContinuationTests` passed 19. Disposable mutations disabling digest enforcement, requiring cross-kind ctime, removing the same-kind comparison and accepting every cross-kind identity each broke the corresponding digest, staging, same-kind or changed-handle test. Three additional mutations on the release copy broke the five-field proof test when ctime was dropped, the durable handoff test when cross-kind ctime was required, and the changed-identity diagnostic assertion when cross-kind mtime was ignored. In the last case a later check still refused the change.

**Successful continuation and cleanup.** The compact replay’s `--resume-after-gate` exited 0. The CPU fallback published all 147 files (2,415 document and 26 code chunks). Phase 5 ran automatically and reported `Upgrade lock removed` and `Upgrade complete`. Readback found `1.59.0+q7yp`, no upgrade-in-progress.json or upgrade-manifest-old.json, empty upgrade-assets, no temporary wf-verified-pack files and unchanged original ZIP SHA-256. The release’s upgrade_wavefoundry.py removes the owned embedded copy with embedded_model_bundle.cleanup at lines 4062–4065. The separate private-pack cleanup at line 4129 logged `Verified private pack retained` for the now absent embedded-s7rse4p1.zip. No manual cleanup. Check the recorded path before interpreting that warning. Disposable evidence under `.wavefoundry/work/25hio/25hin/` includes small-tag, small-run, small-resume, finish, refused, interrupted and early. The coordinator reported independent release review confirmed command paths and flags. Release review also confirmed the final cleanup artifacts. The published Windows commands use the 1.59.0 wf.cmd upgrade dispatcher for the installed runner. The rehearsal exercised the underlying Python handler on macOS.

**Replay conclusion.** Use the verified ZIP’s protocol-2 runner. It validates payloads before private staging. The installed runner failed before it could load the fix. The protocol-1 bootstrap rejected protocol 2. The replay established a working route without publishing a separate backport. A native Windows rehearsal still needs to check Python 3.12 timestamps, quoting, locking and host shutdown.

Independent release review confirmed the continuation log, installed version, empty upgrade assets and absence of temporary packs, checkpoint and old manifest. The warning about retained files matches the tagged code even when automatic cleanup succeeds.

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-07 | Qualify a version-specific route before publishing commands. Prefer an existing supported bridge if the controlled replay shows it can run before old-runner staging. | A regular retry still enters the old staging code. A narrow backport needs its own distribution and version match. | A changelog explanation alone leaves a first-time operator stuck. Globally dropping ctime changes proof shape and weakens comparisons within the same stat kind. |

## Risks

The older runner may have no supported standalone bridge. Record availability and provenance before committing to a procedure. Track a native Windows rehearsal after release; until then, label platform-specific behavior as expected.
