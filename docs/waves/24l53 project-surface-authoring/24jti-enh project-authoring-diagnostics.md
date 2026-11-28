# Guide authors through overview, ADR and TechDocs checks

Spec ID: `24jti-enh project-authoring-diagnostics`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-11-28
Wave: 24l53 project-surface-authoring

## Rationale

Seed 040 asks for an overview and ADR skeleton. The validator reports only the missing obligation name. The missing-only TechDocs baseline can link to pages that have their own links outside the publication boundary. Seed 178 runs the publication audit after authoring.

## Product Intent

An installer can repair an overview, produce a valid reusable ADR skeleton, and distinguish initial documentation authoring work from a publication-ready site. This advances the project vision's first horizon of dependable local workflows.

## Requirements

1. Derive the overview diagnostic from its registered anchors. Give the repair command and teach seed 040 to preserve or restore the managed section after writing an overview. Require a real Last verified date in the ADR skeleton.
2. Expose one consistent next action on a fresh baseline through the CLI and MCP. Explain that links into excluded pages can require authoring before publication and ask the operator to confirm the generated catalog owner. Report the actual shipped default.

## Scope

Keep audit severity, baseline files, owner selection and scaffold date validation with their current owners. Include guidance only when its preconditions apply.

## Acceptance Criteria

- [x] AC-1: Reproduce an overview written after render. The lint error names delivery_mode, review policy, review-policy and wf render-surfaces. Following the repair clears the obligation under the existing validator.
- [x] AC-2: A seed-040 fixture with a real current date passes the existing metadata check. The same skeleton with the literal YYYY-MM-DD still fails.
- [x] AC-3: Generate a fresh TechDocs trio and inspect the CLI and MCP results for authoring, audit and owner guidance. The subsequent audit still reports an out-of-bound link, and the finding clears only after repairing the source or publication configuration. A preserved custom catalog is never reported as having the default owner.

## Tasks

- [x] Exercise the overview and template-date failure and recovery. Update seed 040 and the registered-obligation diagnostic.
- [x] Align the successful fresh-baseline CLI and MCP guidance with seed 178. Exercise preserved, mixed and failed operations and retain existing warning, status and exit-code contracts.

## Agent Execution Graph

1. The implementer owns the renderer or validator changes and regression fixtures. The technical writer owns canonical guidance and checks its wording against the fixtures.
2. QA independently replays the documented boundary cases. The docs-contract reviewer compares public outputs with the source instructions. Both review roles are read-only.

## Serialization Points

- `.wavefoundry/framework/seeds/040-docs-structure-bootstrap.prompt.md`
- `.wavefoundry/framework/scripts/wave_lint_lib/core_validators.py`
- `.wavefoundry/framework/scripts/techdocs_baseline.py`
- `.wavefoundry/framework/scripts/wf_server/techdocs_handlers.py`
- `.wavefoundry/framework/scripts/tests/test_render_agent_surfaces.py`
- `.wavefoundry/framework/scripts/tests/test_docs_lint.py`

## Affected Architecture Docs

Update the TechDocs baseline entry in docs/architecture/contracts/mcp-tool-surface.md if the structured response gains guidance.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Establishes the reported operator outcome. |
| AC-2 | required | Covers a distinct lifecycle or ownership boundary. |
| AC-3 | required | Protects existing consumers on repeat runs. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-11-28 | Readback: on successful TechDocs generation, both interfaces should explain how to author and audit the published pages. Only a newly written catalog gets the default-owner reminder. Failed and no-op runs retain their prior output. | AC-3 covers the CLI, MCP handler, shared renderer result and publication audit. |
| 2026-11-28 | Validated the existing behavior and reviewed the plan against the downstream report. | Seed 040 steps 8 and 12, core_validators obligation lookup, render_techdocs_baseline and seed 178 author-then-audit sequence. |
| 2026-11-28 | Readback before implementation. Writing an overview after rendering can remove the managed section. Show its registered anchors and the renderer command, then verify that repair. Seed an ADR skeleton with its actual verification date and exercise the placeholder rejection. Fresh TechDocs results should guide authoring, audit and catalog owner confirmation. | AC-1 through AC-3. |
| 2026-11-28 | Rewrote an overview after a public render, checked the three registered anchor forms and ran `wf render-surfaces` to repair it. The project paragraph survived. A skeleton with today's date passed docs lint and the placeholder failed at the template path. | Both regression tests passed. Removing either the repair command or the quoted review policy anchor independently failed the overview test. |
| 2026-11-28 | Fresh TechDocs CLI and MCP responses guide authoring and audit. Only a newly created catalog gets the owner reminder. The public audit reported an excluded link, then cleared it after a source repair. | 18 CLI and MCP tests passed. Substituting any write for catalog creation failed the custom catalog owner control. |

## Decision Log

| Date | Decision | Reason |
| --- | --- | --- |
| 2026-11-28 | Keep audit severity, baseline files, owner selection and scaffold date validation with their current owners. Include guidance only when its preconditions apply. | Treating every publication finding as expected would conceal real defects. The guidance names the specific pre-authoring link case. |

## Risks

Treating every publication finding as expected would conceal real defects. The guidance names the specific pre-authoring link case.

## Session Handoff

See `docs/agents/session-handoff.md`.
