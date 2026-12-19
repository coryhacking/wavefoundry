# Explore interface concepts and early evidence

Spec ID: `26fpt-enh arc-concepts-and-evidence`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-19
Wave: 26fpu arc-concept-walkthroughs

## Rationale

Wave 26dwd established the branded overview. Its concept screens require hand editing. Ordinary comparison tables in arc_page._table cannot distinguish an imagined interface from a measurement. The installation arc needs a realistic walkthrough while its Rust service remains proposed.

## Product Intent

A product owner can explore a proposed journey offline and explain what is hypothetical, what early work actually established and what decision is next. An engineer can trace the boundary between machine installation, project setup and upgrades without mistaking a preview for permission to act.

## Requirements

1. Add a reusable concept storyboard from ordinary public Markdown. Use exact columns Screen, User sees, Action, Open question and a separate table with Evidence, Source, Limitation, Next check. Use unique nonempty headers and complete equal-width rows. Recognize only the two exact schemas. Preserve ordinary tables, malformed fallback, private suppression, escaped content and delivery authority.
2. Give each concept a clear illustrative label, a readable initial view and accessible controls to inspect the others. Keep all views available without scripts, in print and on narrow screens. Preserve a plain table alternative. Evidence has distinct provenance and limits. Treat every value as inert text. No remote assets, writes or executing supplied markup.
3. Teach authors to include a beneficiary, decision, assumption and recovery case, link observed results, and leave detailed interactions, accessibility and implementation acceptance to delivery waves. Reconcile seed 171 and local guidance together.
4. Update the installation arc and its existing custom overview in place. Use the two formats to connect machine install, agent-guided project initialization, upgrades and recovery with cross-repository contract checks and a product owner through deployment scenario. Retain custom interactions, visual identity and proposal labels. Preserve existing evidence and scope. Show comparison, risks, delivery dependencies, measures and the next pilot. No automatic overwrite or admission into the Rust arc.

## Scope

In scope are the offline renderer, focused tests, planning guidance, architecture contract and installation example. Exclude real services, software factory operations, deployment, arbitrary HTML or image loading, automatic conversion of custom pages, new gates and unrelated changes.

## Acceptance Criteria

- [x] AC-1: Render two independent concept sequences. Keyboard users can inspect every state and return to the first. Verify text, labels, open questions and source order in both palettes, on mobile, in print and without scripts.
- [x] AC-2: Evidence retains source, limits and next check in a distinct presentation without changing delivery counts. Incomplete, duplicate and unrelated schemas remain legible without special treatment. Escape hostile cells, exclude private examples and preserve byte stability.
- [x] AC-3: Given the revised guidance, reproduce both table formats using a process or product decision. Verify a concrete example and recovery path, and distinguish planned work from evidence. Reconcile both prompts and the architecture reference.
- [x] AC-4: Open the installation guide offline. Trace setup, separate upgrades, failed recovery, a frontend API check and the product decision through release. Confirm a reader can identify the next pilot, a risk and an unmeasured outcome. Verify previous simulations still work and scoped refresh preserves the custom page.

## Tasks

- [x] Verify current renderer, planning contract and installation guide assumptions.
- [x] Implement reusable disclosure views, evidence and regression tests.
- [x] Update guidance and example while preserving existing controls.
- [x] Verify generated and custom snapshots offline, run framework suite and docs validation.

## Agent Execution Graph

| Workstream | Owner | Depends On | Notes |
| --- | --- | --- | --- |
| Contract | Coordinator | — | Agree on schemas |
| Rendering | Implementer | Contract | Add safe specializations |
| Guidance | Technical writer | Contract | Teach selection |
| Example | Coordinator | Rendering, Guidance | Check offline |
| Verification | QA | Example | Test both paths |

## Serialization Points

Keep the public parser and the delivery membership rules intact. Generate the installation examples from public tables only. Keep manual integration limited to this authorized custom file.

**Review targets (repo-relative paths):**

- `.wavefoundry/framework/scripts/arc_page.py`
- `.wavefoundry/framework/scripts/tests/test_arc_walkthrough.py`
- `.wavefoundry/framework/seeds/171-plan-initiative.prompt.md`
- `docs/prompts/plan-arc.prompt.md`
- `docs/architecture/data-and-control-flow.md`
- `docs/arcs/26916 install-once-initialize-anywhere/arc.md`
- `docs/arcs/26916 install-once-initialize-anywhere/arc-install-once-initialize-anywhere.html`

## Affected Architecture Docs

Update docs/architecture/data-and-control-flow.md with the two optional schemas. Preserve existing publication authority.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Accessible concept exploration |
| AC-2 | required | Truthful safe evidence |
| AC-3 | required | Reusable guidance |
| AC-4 | required | Demonstrate in the requested migration |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-19 | Operator requested both the reusable capability and the migration example. | Prior reference in arc 26f8x |
| 2026-12-19 | MCP code_read covered the renderer and installation record. Gapfill: mechanical extraction and assembly of the custom HTML used local files. Both schemas in the seed and prompt rendered from a disposable process brief. | AC-3 |
| 2026-12-19 | Forty-three arc tests passed. Adjacent tables now split at fresh header separators. Explicit negative controls include empty limitations, duplicate headings, hostile inputs and private examples. | AC-2 |
| 2026-12-19 | Offline Chrome at 390 and 1440 pixels rendered both themes. Space expanded the second screen in each sequence. Both files printed to PDF and exposed concepts and source limits with scripts disabled. An initial synthetic Enter probe did not toggle a screen. | AC-1 |
| 2026-12-19 | Custom refresh preserved identical bytes. Checked service, rollback, API, journey and operating model controls. A separate agent reader identified the isolation pilot, unauthorized access risk, unmeasured audit speed, project rollback limits, pinned API and release owner receipt. | AC-4 |
| 2026-12-19 | Combined framework run passed with 14,310 tests across 277 files and 17 skips. Documentation validation passed. Enter and Space both worked after supplying the missing carriage return to the simulated Enter event. The reader check used an agent. | wf-run:2349eeade3dc403193aa3f5923c588eb |
| 2026-12-19 | Restoring outer pipe stripping failed test_empty_outer_cells_do_not_shift_schema in all four cases. The shared privacy regression covers concept and evidence sentinels. | 45 targeted arc tests passed after repair. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-19 | Extend the existing table handler with native disclosure controls. | Ordinary records remain readable without a renderer. | Remote screenshots add dependencies. Executable prototypes introduce authority and injection risks. A hand-built example alone cannot transfer to other projects. |

## Risks

Readers might treat simulated approval as authority. Label each concept and keep action descriptions inert. A stale snapshot could misstate progress. Link source observations to explicit limits and preserve unknowns.

## Session Handoff

Review the exact schemas and existing installation controls before implementation.
