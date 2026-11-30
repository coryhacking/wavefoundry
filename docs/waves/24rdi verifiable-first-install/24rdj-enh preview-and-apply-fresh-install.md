# Preview and apply a fresh install

Spec ID: `24rdj-enh preview-and-apply-fresh-install`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-11-30
Wave: `24rdi verifiable-first-install`

## Rationale

A portfolio owner selected a full install twice before the agent could explain its effects. Inspection of the 1.57.0 lean archive confirmed that the same file contains the framework, an executable upgrade entry point and nested payloads. The owner needs a target-specific account before anything lands in the project.

## Product Intent

A first-time owner with a verified release and the documented Python prerequisite can inspect the proposed install on their machine, then authorize its mechanical steps once. AC-1 through AC-4 exercise that decision and its boundaries. This supports the project's Horizon 1 emphasis on observable behavior.

## Requirements

1. Expose an explicit fresh-install preview and apply entry from a verified, still-zipped release outside the target. Document invocation for paths with spaces on POSIX and native Windows. Keep existing zip upgrade dispatch and the Install Wavefoundry shortcut compatible.
2. Preview takes the target and host selection explicitly or reports unresolved choices. It works offline with standard Python before MCP, extraction or execution of project code. It performs no persistent writes to the repo, home or caches, starts no host, and installs nothing.
3. Show create, merge, reuse and conflict actions for project files, registrations, hooks and agent instructions. Identify shared venv/model/cache locations, local indexing and scan scope, TLS bundle use, possible dependency/model downloads, and guided Phase 2 work visible after restart. Distinguish enumerated files from bounded directory writes and conditional downloads.
4. Apply consumes the same plan and checks its material inputs, including archive identity, selected target and existing host configuration, before mutation. Changed inputs that affect the decision require a fresh preview. Preserve unrelated settings and refuse unsafe destinations. Reuse the existing setup, install log, restart and resume path. An interrupted apply must resume or report the specific recovery.
5. Group upgrade logic, helper modules and nested archives under the archive-only prefix `upgrade/`. The sole Python file at the zip root is a minimal `__main__.py` that delegates and preserves arguments and exit status. Exclude that prefix and every descendant from project extraction and the installed feature payload. Keep archive integrity checks for the relocated members.

6. Preview emits a decision fingerprint for the archive digest, canonical target, host selection, actions and material inputs. Apply requires the approved fingerprint. Before either invocation, use trusted external tooling to verify the actual bytes that will execute. For apply, use an owner-private verified copy or equivalent binding that prevents path replacement between verification and execution. Preserve explicit recovery on interruption.

## Scope

Archive dispatch, selective extraction, setup integration and regression fixtures. The installer implementer owns these writes. The guide spec 24rw3 owns first-contact prose. Preserve project-authored settings, existing installed projects and upgrade selection. Phase 2 project-specific authoring remains guided.

## Acceptance Criteria

- [x] AC-1: In a fresh portfolio fixture with an existing host config, no gh, no MCP and an archive outside the repo, preview reports target, merges, shared writes, possible network and later guided work. Snapshots and blocked network/process probes establish that preview has no persistent side effects.
- [x] AC-2: Applying that plan yields the reported file and directory effects, keeps unrelated host settings, and leaves upgrade-only archive members outside the repo. The fixture reaches the documented Phase 1 handoff and can resume.
- [x] AC-3: Changing a material target/configuration input after preview or selecting a path that escapes the target stops apply before unapproved writes. An interrupted install retains a supported recovery path without duplicate host entries.
- [x] AC-4: List the roots of the built lean and combined archives and verify that only `.wavefoundry/`, `install-wavefoundry.md`, `upgrade/` and the delegating `__main__.py` appear, with the upgrade members grouped under `upgrade/`. Exercise the supported upgrade invocation from an installation made from the released 1.57.0 pack against each new form. Verify the resulting version, retained project settings and absence of archive-only members in the upgraded project. Exercise the 1.57.0 selection/extraction path explicitly because older tooling may select the whole `.wavefoundry/` prefix. Fresh installation leaves the root launcher and upgrade directory outside the project. Report the platforms actually exercised and any native Windows validation outstanding.

- [x] AC-5: Replace the source ZIP at its public pathname after preview. A harmless marker in the replacement never executes and the target stays untouched, or apply demonstrably consumes only retained verified bytes. In an unrelated target, clear checkout import overrides and exercise the installed CLI and MCP startup probe.

## Tasks

- [x] Trace archive dispatch, host rendering, setup state and installer ownership. Define and test the common plan against the portfolio fixture.
- [x] Implement preview and apply with shared decisions, bounded extraction and existing recovery. Exercise refusal, interruption, rerun and upgrade compatibility.
- [x] Update archive assembly, imports, member validation and combined-model lookup together. Exercise intact and damaged packs through supported entry points.
- [x] Retain before/after observations for the release-guide author and reviewers.

## Agent Execution Graph

The implementer establishes the plan contract first. QA captures the preview baseline before exercising apply, recovery and upgrade fixtures. Security and architecture reviewers inspect both paths read-only.

## Serialization Points

- `.wavefoundry/framework/scripts/build_pack.py`
- `.wavefoundry/framework/scripts/upgrade_bundle.py`
- `.wavefoundry/framework/scripts/embedded_model_bundle.py`
- `.wavefoundry/framework/scripts/setup_wavefoundry.py`
- `.wavefoundry/framework/scripts/tests/`

## Affected Architecture Docs

Update docs/architecture/data-and-control-flow.md and docs/architecture/threat-model.md for the pre-execution checksum boundary, archive entry, shared writes and restart.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Pre-install decision. |
| AC-2 | required | Preview accuracy. |
| AC-3 | required | Authority and recovery. |
| AC-4 | required | Compatibility. |

| AC-5 | required | Execution identity and installed-artifact coverage. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-11-29 | Planned from the first-install report. | Read the member list and entry point of the published 1.57.0 lean archive. The proposed preview remains unimplemented. |
| 2026-11-30 | Implemented fresh preview and apply with explicit host selection, bounded archive extraction, setup recovery, and external verified-byte handoff. | Eight installer tests and 61 setup tests passed. All 16 line-ending census tests passed. Removing the apply fingerprint comparison made `test_stale_decisions_stop_before_writes` fail with “wrote after drift”. Including an unrelated private host log in the fingerprint made the unchanged-decision test fail. |
| 2026-11-30 | Exercised real Phase 1 on macOS in a separate Git portfolio with an existing MCP entry and no checkout import override. | The first fixture reached setup exit 0 with 1,090 documentation chunks, a graph build and a successful installed CLI and MCP dry-run. The final candidate's preview left all target files byte-identical, reported the shared uv cache and Claude grant scope, and applied the retained verified private copy after replacing the download pathname. |
| 2026-11-30 | Replayed the no-gh consent and substitution case on a full archive. | The first final-layout candidate's external digest matched the protected copy. Replacing the download at its old path left the marker unexecuted. Setup, installed CLI and MCP startup exited 0. The 44 Claude tool grants and all 1,569 changed project files fell within the preview. |
| 2026-11-30 | Delivery review caught a sealed Codex TOML table that the renderer preserved with a warning and an unstamped log-header placeholder. | Preview refused the real preserved-config fixture, a missing-registration setup success left all Phase 1 rows pending, and the staged log now carries an ISO date. Ten focused installer cases passed, including the local full secrets-scan disclosure. |
| 2026-11-30 | Cross-version upgrade and package checks passed. | The released 1.57.0 extractor withheld all upgrade-only members in both shapes. Real macOS upgrades completed after the documented storage continuation, retained custom config, passed docs and both indexes, and removed their checkpoints. Both rdi5 shapes passed root inventory and materialization. The prior runner retained a private cached ZIP under its ownership policy. |
| 2026-11-30 | Repeated the real fresh install with the rdi5 archive after the review fixes. | The protected copy passed its digest check and its apply completed after download substitution. The CLI and MCP smoke tests exited 0. The log contained the current date and completed Phase 1 rows. All 1,569 changed project files fell within the preview. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-11-29 | Planner selected a verified-archive entry with shared plan/apply decisions. | It gives the owner local facts and apply can enforce the described boundaries. | Manual guidance can drift from the writer. A separate installer would duplicate setup and introduce another download to trust. |
| 2026-11-30 | Keep a delegating root entry and move the implementation under the archive-only `upgrade/` directory. | Operator requested the packaging revision. A local ZIP probe failed with only a nested entry and propagated exit code 7 after adding the delegating root. | Removing the root entry requires changing the public invocation. |

## Risks

Cache state and optional downloads vary by machine. Report conditions and bounded destinations. Compare actual effects under both populated and empty caches.

## Session Handoff

See the containing wave for sequencing and the next review.
