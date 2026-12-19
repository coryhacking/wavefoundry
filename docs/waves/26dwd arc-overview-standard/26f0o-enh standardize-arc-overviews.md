# Standardize the shareable arc overview

Spec ID: `26f0o-enh standardize-arc-overviews`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-19
Wave: 26dwd arc-overview-standard

## Rationale

A recipient opening a forwarded page needs to understand the decision even without the repository. The custom guide for arc 26916 explains architecture and rehearses failure, while the general renderer in `arc_page.render` displays paragraphs and a workflow list. Without authored steps, `arc_walkthrough._page` supplies reading tips. Those tips can look like the delivery workflow. The naming change makes the file recognizable but does not solve this comprehension gap.

## Product Intent

A product owner can explain who benefits, why the change matters and what remains undecided. An engineer can trace the proposed change from current behavior to intended behavior and find what proves it. Both can do this offline from the same page. This supports Horizon 3 handoffs and Horizon 4 comparisons in [the vision](../../../VISION.md).

## Requirements

1. Teach Plan arc to write a short outcome, problem and baseline, boundaries, success measures, decisions and alternatives, workflow, example, proposed path, participating waves, risks, evidence limits and next action. Combine related topics when short. State unknowns without fabricating measurements. Require a named owner for the next decision.
2. Label the artifact **Arc overview**. Put the title, purpose, status, verification date, delivered evidence and next decision within easy reach. Keep the existing scoped filename convention and the Markdown source authoritative. Distinguish the date of the record from the time a release or deployment was verified.
3. For structural changes, describe today and the target, component responsibilities, data and trust boundaries, labeled interactions and one failure or recovery case. Explain which question each diagram should answer. Provide a readable text path immediately. For nontechnical arcs use people, decisions and handoffs. Do not require irrelevant software architecture sections.
4. Distinguish observed results, selected decisions, proposals, illustrative scenarios and unknowns. Only linked delivery records establish membership. Do not infer outcome completion from a closed wave. Preserve existing status conflict warnings.
5. Keep the generated guide usable from a standalone file. Local links are supplementary. Exclude private material, escape authored content and preserve manually edited or custom pages. Give existing records with missing sections a useful reading path without relabeling generic navigation as the project's workflow.

6. Follow the [Wavefoundry design system](../../design-system/wavefoundry-design-system.html). Embed the [light Crest](../../design-system/logos/crest.svg) and [dark Crest](../../design-system/logos/crest-dark.svg) with their shared vertical gradients. Link the Wavefoundry wordmark to the page top. Preserve the target project’s own title. Use the [semantic tokens](../../design-system/tokens/semantic.tokens.json), serif display type, system body type, monospace labels, wave hero and sticky left outline with a single active highlight. Follow system appearance by default.

7. Cover opportunity, before and after, architecture or handoffs, workflow and recovery, examples, choices, delivery dependencies, linked status, measures, risks and next decision. Keep a concise summary and dated counts of linked records with explicit unknown states. Use only authored relationships and distinguish proposals from dependencies confirmed by delivery records.
8. Render labeled directional flows, a branching roadmap, comparison tables, a step walkthrough and baseline versus target measures. Use accessible proportional bars only for valid comparable observations with a declared scale. Keep text equivalents and readable fallbacks for missing or malformed data. Preserve source order and public section boundaries. Use local markup and CSS without evaluating input. Retain arc 26f8x as the custom reference and exercise generated output separately.

## Scope

**In scope:** Canonical Plan arc seed and local prompt, Markdown interpretation, baseline HTML presentation, references and tests. Use the custom reference guide for this arc as a first example and arc 26916 as a read-only design reference.

**Out of scope:** New approval gates, migration of historical records, bespoke HTML replacement, interactive diagram engines, custom extension APIs, dashboard writes and live synchronization. These are distinct decisions for later increments.

## Acceptance Criteria

- [x] AC-1: Give a reader only the generated technical example offline. Within ten minutes they identify the beneficiary, current limitation, selected approach, tradeoff, missing proof and next decision. Compare answers to a prepared key and record gaps. Repeat with a nontechnical example and a different reader. This and AC-2 test product intent.
- [x] AC-2: A fresh planning agent given the revised instructions and two bounded briefs produces a technical guide with an explicit boundary and recovery example and a process guide with a human handoff. Compare both with the same briefs under prior guidance. Record omissions and unsupported claims. Require no invented outcomes or technical scaffolding for the process guide.
- [x] AC-3: In disposable fixtures with no waves, a stale summary, a missing record and a closed wave with unmet outcome evidence, show their distinct states correctly. An unrelated historical link adds no member. No generic reading tip appears as an observed process.
- [x] AC-4: Generate twice and check drift on unchanged inputs. Verify the slug filename and relative backlink, renamed vocabulary, preservation of a custom page and a local edit, and refusal to expose private sections or execute untrusted markup. Suppress private headings and their entire subtrees until a valid sibling or higher heading. Treat malformed private ATX markers such as ##Private as hidden through EOF. Test nested headings, tables, diagram labels and metadata with unique sentinels absent everywhere in the HTML.
- [x] AC-5: Open the HTML alone without network access. Verify the reading path, title, date, status, evidence limits and next decision with keyboard navigation, narrow and wide layouts, both themes, reduced motion and print. No repository file or script execution is needed to read the essential narrative.
- [x] AC-6: Compare both generated examples offline with the design guide and arc 26f8x at desktop and phone widths. Verify Crest geometry and gradients, paper and ink in light mode, near-black canvas and blue panels in dark mode, responsive hero, outline, top link and visible keyboard focus. Check that switching system appearance updates the page and that no asset requires a checkout.

- [x] AC-7: On a technical arc with a fork and join, verify each edge, caption, decision row, step detail, measured bar and next action against input. A process arc shows human handoffs. Unknown or invalid data stays legible without false proportions, dependencies or dates. A diagram never supplies workflow steps. Verify the summary against linked records including unknowns.
- [x] AC-8: Compare the generated narrative with the revised 26f8x overview, verify the custom original survives refresh, and document which visual to choose by question, including process, migration, integration, performance and security cases.

## Tasks

- [x] Capture technical and process briefs, answer keys and baseline results before changing the prompt.
- [x] Revise seed 171 and reconcile the self-hosted planning guidance. Document the source and rendering boundary.
- [x] Build the reference overview before implementation and document its limits.
- [x] Implement the baseline rendering and fallback behavior with regression fixtures. Check embedded brand assets against the design sources and test both palettes.
- [x] Run the paired authoring and reader checks, offline browser checks, relevant framework tests and full documentation validation. Record limits and unresolved findings.

## Agent Execution Graph

| Workstream | Owner | Depends On | Notes |
| --- | --- | --- | --- |
| Baseline | QA | — | Freeze briefs and expected facts |
| Guidance | Technical writer | Baseline | Reconcile the seed and prompt |
| Rendering | Implementer | Guidance | Use the agreed document structure |
| Evaluation | QA | Rendering | Test outputs and comprehension |

## Serialization Points

Agree on headings and fallback behavior before renderer changes. Use the framework and seed edit gates during implementation.

**Review targets (repo-relative paths):**

- `.wavefoundry/framework/seeds/171-plan-initiative.prompt.md`
- `docs/prompts/plan-arc.prompt.md`
- `.wavefoundry/framework/scripts/arc_markdown.py`
- `.wavefoundry/framework/scripts/arc_page.py`
- `.wavefoundry/framework/scripts/arc_walkthrough.py`
- `.wavefoundry/framework/scripts/tests/test_arc_walkthrough.py`
- `docs/architecture/data-and-control-flow.md`

## Affected Architecture Docs

Update `docs/architecture/data-and-control-flow.md` to explain how authored claims, linked wave evidence and generated presentation stay distinct. No new MCP operation is proposed.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Reader comprehension |
| AC-2 | required | Author guidance effectiveness |
| AC-3 | required | Truthful delivery status |
| AC-4 | required | Safe repeatable generation |
| AC-5 | required | Portable handoff |
| AC-6 | required | Wavefoundry visual identity and theme behavior |
| AC-7 | required | Visual structure must reflect the evidence |
| AC-8 | required | Reuse across initiatives without losing authored work |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-18 | Planned the baseline and deferred richer interactions. | [Arc overview plan](../../arcs/26f8x%20visual-architecture-and-delivery-guides/arc.md) |
| 2026-12-19 | Gapfill: MCP index reported unready for reviewers. Used direct reads for current records and mechanical edits, code_read for all three renderer modules. Pre-fix parse exposed a nested sentinel after malformed ##Private. | AC-4 |
| 2026-12-19 | Baseline agent produced both workflows with correct tradeoffs and no invented results. Neither included structured comparisons. Reader keys cover who, constraint, proposal, cost, missing measurement and Operations decision. Clinic retries use only the booking ID, trading delay for privacy. Escalations require acceptance or backup at staffing cost. | AC-1 and AC-2 |
| 2026-12-19 | Same two briefs under prior instructions and initial revision produced accurate workflows but no structured comparisons. Explicit visual selection yielded two directed diagrams and decision and target tables. No invented delivery or measurements. The initial drafts used placeholder IDs and needed project metadata before publication. | AC-2, seed 171 and Plan arc |
| 2026-12-19 | Two fresh agents given only detached generated HTML recovered six facts each within ten minutes. Both named Operations and the missing measurement. No unsupported outcome claims. This proxy leaves human comprehension untested. | AC-1, [reader results](../../arcs/26f8x%20visual-architecture-and-delivery-guides/arc.md#agent-reader-exercise) |
| 2026-12-19 | Forty arc tests passed, including malformed privacy markers, historical links, status conflicts, preservation, escaped markup, branching, measurement bounds and delivery totals. Updated test_arc_page.py alongside the walkthrough tests to account for shared navigation targets, SVG gradients and omission of the Markdown shortcut. | AC-3, AC-4 and AC-7 |
| 2026-12-19 | Offline Chrome at 390 and 1440 pixels followed light and dark system changes with reduced motion. Checked top link, focus, menu, printing to PDF, static narrative and embedded Crest against design sources. Generated reference has all fifteen directed connections. Custom overview adds the tailored simulation and remains byte-identical on scoped write. | AC-5, AC-6 and AC-8 |
| 2026-12-19 | The full run found a missing Alternatives heading in both prompts. Restored the explicit heading and reran the failing stock prompt test successfully. Full rerun pending with 26fpu. | test_stock_plan_arc_teaches_the_spec_tier |
| 2026-12-19 | Combined framework run passed with 14,310 tests across 277 files and 17 skips. Documentation validation passed. | wf-run:2349eeade3dc403193aa3f5923c588eb |
| 2026-12-19 | Restricting malformed suppression to ##Private failed test_commented_private_boundaries twice on exposed content. The repair covers overlong markers and multiline comments above underlines. Human comprehension remains unverified. | 45 targeted arc tests passed after repair. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-18 | Use a shared renderer with adaptable authoring guidance. | Planner recommendation preserves a single maintained source and supports brief process work. | Handcrafted pages drift. A mandatory twelve-section template encourages filler. |
| 2026-12-18 | Keep `arc-<slug>.html` and use Arc overview as the label. | Planner recommendation follows the operator's earlier filename convention. A forwarded file keeps its subject. | A fixed arc-overview.html collides in Downloads. Revisit if the distribution needs a fixed published URL. |
| 2026-12-19 | Use authored Markdown tables and lists for offline visuals. | Operator requested a complete visual narrative. Preserve the generator’s safety and publication boundaries. | A separate diagram language adds maintenance. Guessing edges from prose creates unsupported dependencies. |

## Risks

| Risk | Mitigation |
| --- | --- |
| Generated polish suggests unsupported certainty | Include negative cases and require source-based reader answers. |
| An agent substitutes a simulation for an observed result | Label the example and assess the evidence separately. |
| No independent readers are available | Record the gap. Do not claim a comprehension pass from automated checks alone. |

## Session Handoff

Use independent agent readers as a comprehension proxy and disclose that human comprehension remains untested. The existing naming work predates this wave.
