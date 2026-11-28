# Ship missing-only admission and removal prompt baselines

Spec ID: `24kjg-enh admission-prompt-baselines`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-11-28
Wave: 24l53 project-surface-authoring

## Rationale

Seed 100 asks agents to author admission and removal prompts. The public renderer has ten baseline destinations and neither operation is included. Staged plans 1vvs3 and 1vwyd address other prompt sources and upgrade policies.

## Product Intent

A project receives usable add and remove prompts on its first setup. A project with local versions retains its decisions. These two operations make a bounded trial of the requested public prompt coverage. This advances the project vision's first horizon of dependable local workflows.

## Requirements

1. Add source templates for logical prompt keys add-change-to-wave and remove-change-from-wave through the existing packaged lifecycle baseline registry. Resolve names, paths and terminology from the active vocabulary. Align seed 100 instructions for these two destinations only.
2. Carry current admission safeguards from seed 100 and removal dispositions from the public workflow. Provide the tool-backed admission route and the supported removal procedure. Keep local files byte-identical under normal repeated setup and render, including mixed presence.

## Scope

Pilot only admission and removal. Broader prompt expansion, upgrade-time rewriting and project-wide adoption remain separate. Existing local prompts and prompt indices keep their ownership policies.

## Acceptance Criteria

- [x] AC-1: Run the public render/setup path on a bare target for the stock and a nondefault vocabulary. Both usable documents exist at the configured paths with actual metadata dates and correct shortcuts, and newly authored text needs zero manual reconstruction. Exercise admission preview and a documented removal disposition in a disposable fixture.
- [x] AC-2: A mixed target with one customized prompt creates only the missing sibling. Two existing custom copies, including one with CRLF, survive two runs byte-for-byte. Explicit ownership/conflict handling and containment stay effective.
- [x] AC-3: Package/extract the assets into a disposable consumer and repeat the fresh-target case. Confirm seed 100, generated inventory and the public prompt index agree for this pair and that existing templates still materialize.

## Tasks

- [x] Inventory the two current public procedures, canonical seed obligations and configured profile keys. Reuse the lifecycle registry and template materializer.
- [x] Ship and test both templates, reconcile the seed 100 authoring list and existing public mapping for this pair, and verify fresh, mixed, rerender and packaged paths.

## Agent Execution Graph

1. The implementer owns the renderer or validator changes and regression fixtures. The technical writer owns canonical guidance and checks its wording against the fixtures.
2. QA independently replays the documented boundary cases. The docs-contract reviewer compares public outputs with the source instructions. Both review roles are read-only.

## Serialization Points

- `.wavefoundry/framework/install/lifecycle-prompts/`
- `.wavefoundry/framework/seeds/100-project-prompt-surface-bootstrap.prompt.md`
- `.wavefoundry/framework/scripts/render_agent_surfaces.py`
- `.wavefoundry/framework/scripts/tests/test_render_agent_surfaces.py`
- `.wavefoundry/framework/scripts/tests/test_vocabulary_prompt_names.py`

## Affected Architecture Docs

Check docs/architecture/contracts/mcp-tool-surface.md for install and surface-render inventory. Reconcile any explicit prompt-count contract for the two new members.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Establishes the reported operator outcome. |
| AC-2 | required | Covers a distinct lifecycle or ownership boundary. |
| AC-3 | required | Protects existing consumers on repeat runs. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-11-28 | Validated the existing behavior and reviewed the plan against the downstream report. | The baseline registry yields ten entries and zero for admission/removal. The staged 1vvs3 plan explicitly excludes both due to absent shippable sources. The separate 1vwyd plan promotes existing templates. |
| 2026-11-28 | Implementation readback. Use the existing missing-only renderer, localized shortcuts and packaged sources. Preserve project copies, earlier names, ownership conflicts and containment. Exercise both workflows in disposable targets. | Reviewed the public prompt pair, seed 100, registry, template materializer and pre-implementation memory brief. |
| 2026-11-28 | Shipped two missing-only lifecycle baselines and aligned seed 100. Project-authored copies retain their bytes. | Built and extracted a disposable package, rendered stock and task/batch profiles through the installed CLI, verified both shortcuts and manifest entries, and exercised admission preview, apply, deferral and readmission. Both escaping symlinks were refused. Both mixed-presence directions and repeated renders preserved local bytes. An omitted template and a deliberate overwrite each failed the regression. |
| 2026-11-28 | An upgrade inventory check showed that registration alone would enroll both prompts in upgrade replacement. Kept this pair missing-only during upgrades. | Both extracted setup render steps retained custom CRLF bytes. A stale overwrite record for each prompt left its bytes intact. Upgrade inventory and vocabulary census passed. |

## Decision Log

| Date | Decision | Reason |
| --- | --- | --- |
| 2026-11-28 | Pilot only admission and removal. Broader prompt expansion, upgrade-time rewriting and project-wide adoption remain separate. Existing local prompts and prompt indices keep their ownership policies. | Copying the self-host names would break downstream vocabulary profiles. Replacing pre-existing prompts would discard operator changes. |

## Risks

Copying the self-host names would break downstream vocabulary profiles. Replacing pre-existing prompts would discard operator changes.

## Session Handoff

See `docs/agents/session-handoff.md`.
