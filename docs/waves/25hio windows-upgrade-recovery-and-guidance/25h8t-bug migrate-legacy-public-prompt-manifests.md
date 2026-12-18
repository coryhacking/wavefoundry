# Migrate legacy public prompt registrations without losing project edits

Spec ID: `25h8t-bug migrate-legacy-public-prompt-manifests`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-18
Wave: 25hio windows-upgrade-recovery-and-guidance

## Rationale

In a disposable target with five change-named prompts registered under `public_prompts[].path`, two released 1.59.0 renders returned success. All five old files survived. Add, remove and close gained alternate spec-named files. Plan and implement lacked the files required by the docs gate. A rerun alone could not recover the project. The downstream registration layout is a demonstrated input. Its origin in an official release is unverified. [Windows upgrade triage, WF-1](../../reports/windows-upgrade-1.35-to-1.59-triage.md#wf-1--migrate-registered-prompts-without-losing-project-edits)

## Product Intent

An operator upgrading a target with project-authored prompts can open the same content at the configured names and resume the upgrade through the docs gate (AC-1, AC-2, AC-5). If two copies disagree, the operator can locate both and decide what to keep while all original evidence is still available (AC-3, AC-4).

## Requirements

1. Read registrations in either `public_prompt_surface[].doc` or `public_prompts[].path` from `docs/prompts/prompt-surface-manifest.json`. For an unambiguous conversion, publish a single modern collection. Convert all registrations, including already-current and unrelated public prompts. Preserve entry metadata, project command phrases, custom aliases, and unrelated top-level fields. Preserve the availability of a project phrase when the profile supplies the new primary shortcut.
2. Derive file moves from registered lifecycle identities, their applied names, and target vocabulary. Cover the five earlier change-named defaults for plan, implement, add to wave, remove from wave and close, and their matching bodies under `docs/prompts/agents/`. Move existing bytes intact. Accept an existing byte-identical destination, preserve an already-moved file and keep unregistered project material intact.
3. Preflight both registration collections and the entire public prompt and agent-body move set before publishing a conversion, changing any affected path or materializing baselines. Combine mixed collections only when every mapping and its metadata can be reconciled without guessing. Refuse malformed registrations, duplicate destinations and conflicting metadata or bytes. Identify the manifest and affected relative paths (or collection and row for a missing path). Preserve the renderer's existing containment and collision checks.
4. Run the same migration through direct surface rendering and the upgrade's rendering phase. A clean repeat must produce no further migration writes. An interrupted conversion must remain recoverable through the supported renderer without overwriting project files.
5. Read-only docs lint must identify the legacy registration even when every path already uses a current name. Give the supported repair command and identify conflicts requiring a comparison before repair. The ordinary upgrade docs gate must verify the repaired target.

## Scope

**In scope.** Shared manifest interpretation, renderer preflight and conversion, targeted lint diagnostics, and qualification of both callers against the reported fixture. Risk is project content loss or a stranded upgrade when manifest and filesystem changes disagree.

**Out of scope.** General manifest schema redesign, statistics output, changes to vocabulary policy, rewriting arbitrary project Markdown links, and automated merging of differing prompt contents. Setup recovery, Windows interpreter selection and pack staging have separate owners.

## Acceptance Criteria

- [x] AC-1: For equivalent legacy and modern fixtures, direct rendering and the upgrade rendering path each produce the five configured public prompts and matching bodies. Byte comparisons match each original, including project-specific content and line endings. The canonical manifest registers each final path once and preserves project phrases, custom aliases and unrelated registrations and metadata.
- [x] AC-2: An already-renamed legacy target and a partially moved target with byte-identical old/new copies converge to one canonical registration and one file per existing prompt/body. A second render reports zero migration writes and preserves the resulting snapshot.
- [x] AC-3: With any differing public prompt or agent-body destination, each caller reports the conflicting relative paths. Before/after snapshots of the manifest, prompts, bodies and potential baselines match, including when a conflict occurs on the last planned move.
- [x] AC-4: Unambiguous mixed input retains all registrations in one modern collection. Ambiguous mixed entries, malformed rows and multiple registrations claiming one destination each produce an actionable diagnostic and preserve the preflight snapshot. An unregistered project file remains untouched.
- [x] AC-5: On an otherwise gate-clean target, lint identifies the legacy manifest and supported repair both before a rename and after manual file moves. Using the supported repair and rerunning the real upgrade docs gate clears the manifest/path findings and permits the docs-gate phase to finish.

## Tasks

- [x] Capture old, current, partly moved and mixed registration states in disposable projects. Use the modern layout as a control and snapshot bytes, including absent baselines.
- [x] Introduce shared registration normalization and validation in the manifest reader and renderer. Preflight before any affected renderer writes and integrate with the existing move and rerun semantics.
- [x] Add the legacy and conflict diagnostics at the prompt-manifest lint boundary. Document the supported comparison, repair and docs-gate resume path.
- [x] Exercise both entry points with project phrases and aliases, conflicting public and agent files, duplicate destinations, interrupted moves, and two clean runs. Capture the actual docs gate result on the repaired fixture.

## Agent Execution Graph

The implementation owner writes the manifest reader, renderer and lint changes and their tests. QA independently checks both entry points against disposable targets after implementation. The documentation owner records the migration boundary in the architecture reference. Project-owned prompts, bodies, self-hosted manifest, seeds and generated host surfaces are protected from fixture edits.

## Serialization Points

- `.wavefoundry/framework/scripts/vocabulary_profile.py`
- `.wavefoundry/framework/scripts/render_agent_surfaces.py`
- `.wavefoundry/framework/scripts/wave_lint_lib/core_validators.py`
- `.wavefoundry/framework/scripts/tests/test_render_agent_surfaces.py`
- `.wavefoundry/framework/scripts/tests/test_docs_lint.py`
- `.wavefoundry/framework/scripts/tests/test_upgrade_wavefoundry.py`
- `docs/architecture/data-and-control-flow.md`

## Affected Architecture Docs

Update [Data and control flow](../../architecture/data-and-control-flow.md) at the upgrade/render boundary with the accepted manifest forms, conflict behavior and repair route.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Establishes preservation and registration through both callers. |
| AC-2 | required | Operators can recover previously attempted repairs. |
| AC-3 | required | A late conflict must preserve project edits. |
| AC-4 | required | Ambiguous registrations cannot safely authorize moves. |
| AC-5 | required | The operator can diagnose and finish the blocked upgrade phase. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-07 | Replayed five public prompts and five agent bodies through the current renderer in temporary targets. | Legacy input left five old and three new public files. A reader-only patch produced five new files but retained all five stale legacy rows. Canonical input produced five new files and no legacy rows. The tested custom alias survived, but the custom primary phrase was replaced by the default shortcut. |
| 2026-12-18 | Readback: AC-1 through AC-5 protect project content and allow upgrade recovery. A registered plan-change becomes plan-spec with the original body and project phrase. Conflicts stop before baseline writes. Arbitrary links stay untouched. | Update vocabulary_profile, render_agent_surfaces, core_validators, renderer and upgrade fixtures, lint tests and the prompt section of data-and-control-flow. Gapfill: stale loaded MCP code and index. Used local sources and the local memory brief handler. |
| 2026-12-18 | AC-1 and AC-2 passed on Darwin arm64 with Python 3.14.8. Both render paths preserved ten CRLF files, mixed metadata and aliases. A simulated interruption before recording a move recovered. Two real `wf render-surfaces --repo-root` runs produced identical prompt snapshots. | `LegacyPromptManifestTests.test_both_renderers_preserve_bytes_metadata_and_rerun` and `test_interruption_before_record_resumes_without_replacing_project_bytes`. The server resolved all 15 profile, project and alias routes. Removing previous-phrase retention or lookup alias inclusion independently failed the first test. |
| 2026-12-18 | AC-3 and AC-4 passed. Both callers refused differing public files and bodies. The extracted renderer also refused conflicting mixed registrations before changing prompts. | `test_late_conflicts_block_both_renderers_and_lint_names_both_files` and `test_extracted_renderer_refuses_conflicting_mixed_registrations_before_changes`. Bypassing early preflight or the byte mismatch check failed `test_conflict_precedes_upgrade_baseline_replacement`. |
| 2026-12-18 | Disposable framework copies passed the intact controls. Removing checks for collection type, relative paths, inconsistent doc and path, empty phrases, alias type, duplicate rows, conflicting metadata or duplicate destinations independently failed `test_ambiguous_or_malformed_registrations_preserve_snapshot`. | The first module-only mutation harness loaded the original scripts or lacked packaged baselines. Discarded those results and repeated in complete disposable framework copies. |
| 2026-12-18 | AC-5 passed. Read-only lint diagnosed old, manually moved and already-current paths. Platform rendering, upgrade rendering, the real gardener and lint gate, then read-only lint passed for all three. Removing the legacy finding failed `test_legacy_registrations_require_repair_even_after_manual_moves`. | The fixture reported unrelated wave status warnings. No native Windows run. The upgrade phase already invokes the platform renderer, so no second upgrade implementation was needed. |
| 2026-12-18 | Focused unittest runs passed 24 renderer, lint and upgrade tests and 53 vocabulary, migration and baseline regressions. | The first regression run exposed a redundant shipped Close alias and three scanner misses under ignored work paths. Kept shipped aliases under profile control and reran with unittest's normal temporary fixtures. No full framework suite in this lane. |

A security precheck found that a custom profile could move an unregistered project file at a default name. The regression test reproduced the missing source before the fix. Legacy preflight now refuses the ambiguous move before normalization writes. Both repeated renders preserved the snapshot and all six legacy manifest tests passed.

Further review reproduced duplicate aliases, inconsistent command and shortcut values, and a stale path after renaming. The migration now keeps matching fields synchronized and checks the projected registrations before each planned write. An explicit profile transfer takes precedence over generating a previous-name alias. The projection test failed on changed files before the repair and the nine legacy tests now pass.

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-07 | Plan a single validated conversion and reuse the registered-name move machinery. | Planner default. The caller needs the files and durable registrations to agree. If the reader-only probe had updated both, a separate conversion would have been unnecessary. The same input through that probe left five stale rows. After release, qualification is a successful gate rerun with preserved project bytes on an affected target. | Reader-only support strands rows. Converting the manifest before checking destinations can publish a repair even when a later body conflict prevents it. Filesystem discovery alone cannot distinguish locally named prompts from registered lifecycle prompts. |

## Risks

| Risk | Mitigation |
| --- | --- |
| A normalized fixture can hide the exact shape of project phrase metadata. | Record the input fields in each fixture, assert the effective primary and alias command set, and refuse irreconcilable fields with their registration location. |
| A previous failed render can leave generated-looking files alongside edited originals. | Require a byte comparison for every collision. On differences, retain both copies and direct the operator to compare before retrying. |

## Session Handoff

See [session handoff](../../agents/session-handoff.md) for current session state.
