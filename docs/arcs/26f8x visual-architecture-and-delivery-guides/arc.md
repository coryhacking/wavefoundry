# Visual architecture and delivery guides

Owner: Engineering
Status: paused
Last verified: 2026-12-19

Record ID: `26f8x-arc visual-architecture-and-delivery-guides`

[Open the offline walkthrough](arc-visual-architecture-and-delivery-guides.html)

## Outcome

A product owner, engineer or reviewer can open one HTML file and explain why an initiative matters, how the proposed change works, what is proven and which decision comes next. The file remains useful when forwarded without the repository and when revisited after delivery.

Success means an unfamiliar reader can reconstruct those facts in five to ten minutes, including a material tradeoff and a limit of the evidence. Compare answers with the source record. Count unsupported conclusions, missed dependencies and questions requiring an author to explain the page.

## Problem

The existing generator produces a portable reading guide from Markdown and linked wave records. The custom install-once walkthrough goes further with a service diagram, a rollback rehearsal and a dependency map. Its interactive content needs manual maintenance. A generic workflow list does not explain which components own data or which change has to ship first.

## What changes

| Today | Target | What stays authoritative |
| --- | --- | --- |
| Readers piece together links and prose | A dated overview connects intent to delivery | The arc author owns the explanation |
| One-off diagrams require manual upkeep | Named relationships drive repeatable diagrams | Authors supply each connection |
| A wave can close before its outcome is known | Readers see delivery and outcome evidence separately | Each linked wave owns its status |

## Architecture

Proposed. The planner writes the public explanation. The renderer reads only local inputs. A reviewer can open the result without access to the project.

| From | Interaction | To |
| --- | --- | --- |
| Planning agent | Records intent, tradeoffs and examples | Arc Markdown |
| Arc Markdown | Supplies public sections and member links | Local renderer |
| Linked wave records | Supply status and conflicts | Local renderer |
| Design system | Supplies embedded visual tokens and Crest | Local renderer |
| Local renderer | Escapes text and embeds diagrams | Offline HTML |
| Offline HTML | Gives a dated view to | Reader |

## Boundaries

The arc owns the explanation and presentation of planning and delivery evidence. Markdown remains authoritative for the outcome and proposed path. Linked wave records and review evidence establish delivery state. The overview cannot approve work, change a project, authorize access or stand in for an independent review.

A recipient should need no server, network, plugin or repository to understand the page. Optional source links may require the checkout. Never include credentials, private transcripts or raw internal records just because they are locally accessible.

## Decision

Use **Arc overview** as the reader-facing label. Keep the canonical record at `arc.md`. In the default vocabulary, share `arc-<arc-slug>.html`. This guide is `arc-visual-architecture-and-delivery-guides.html`. A title edit leaves the shared name stable.

Use the [Wavefoundry design system](../../design-system/wavefoundry-design-system.html) from the first overview. Embed the Crest and wordmark, theme colors and typography so the file keeps its identity offline. Keep the project name and arc title distinct from the publisher.

The author explains the need, alternatives and consequences. The renderer supplies consistent navigation, diagrams and accessible presentation. Dates describe the snapshot. Someone receiving an old copy must be able to identify it as such.

## Alternatives

A fixed arc-overview.html is predictable inside a folder but loses the subject in a shared inbox. A bespoke page per initiative offers flexibility but needs separate maintenance. A rigid template encourages empty sections. Prefer an adaptable narrative with reusable components and a small set of reader questions.

## Decision matrix

Qualitative assessment. Revisit the choice if authored extensions cannot survive a routine refresh.

| Approach | Reader experience | Maintenance | Decision |
| --- | --- | --- | --- |
| Markdown alone | Requires familiarity with project records | Simple edits | Keep as source |
| Bespoke HTML | Tailored simulations | Manual updates | Protect existing examples |
| Generated overview | Consistent navigation and diagrams | One renderer to maintain | Selected baseline |
| Structured extensions | Rich project scenarios | Requires versioned interfaces | Evaluate later |

## Workflow

1. Identify the beneficiary, current constraint, intended outcome and next decision.
2. Explain the important structure or process, including what changes and what stays in place.
3. Trace one normal case and one consequential failure, handoff or recovery.
4. Resolve participating waves and distinguish recorded outcomes from proposed increments.
5. Render a portable overview and check it against the record before sharing.
6. Revisit the explanation when scope, evidence or decisions change. At closure show what actually shipped, deferred obligations and lessons.

## Architecture guidance

Choose the diagram that answers a reader’s question. Use only the views that change understanding. Every view needs a plain-language equivalent and a caption indicating whether it shows observed, proposed or simulated behavior.

- **What changes?** Compare current and target structures with consistent component names. Identify owners, interfaces, data stores, external systems and trust boundaries.
- **What happens next?** A sequence view follows one request across actors. Show concurrent work, decisions and recovery when an interaction fails.
- **What could break?** A dependency view labels directed connections with contracts and versions. Trace known callers and state the limits of coverage.
- **How do we get there?** A migration view highlights introduced, retained and retiring components at each stage. Connect each change to its proposed increment or recorded wave.
- **Who decides?** A process view for nontechnical work shows participants, handoffs, evidence and decision authority.

Prefer local, deterministic rendering. Evaluate embedded SVG from a constrained diagram format against structured relationships rendered with the existing graph layout tools. Compare readability, accessibility, maintenance, offline size and safety before selecting an engine.

## Visual storytelling

Follow one decision through several views. In [Checked agent work](../../reports/checked-agent-work.html#demo), the reader can ask whether a report of a test run deserves a follow-up. The map, example, timeline and measurements each answer a different part of that question.

| Reader question | View | What the reader can check |
| --- | --- | --- |
| Where does the decision happen? | Lifecycle or architecture diagram | Show actors, their responsibilities and the evidence that crosses a boundary. |
| What changes the result? | Paired walkthrough | Keep the claim fixed. Change one input and show both the normal path and the exception. |
| What happened when? | Timeline or parallel tracks | Identify what changed and what stayed available. Mark simulations and proposed steps. Use real dates only when recorded. |
| Does it help? | Measured chart and accessible values | State the source, unit, period and denominator. Explain what the comparison cannot prove. |
| What do we decide now? | Decision table or short conclusion | Connect the observation to the next action and say what would reverse it. |

The 17 December 2026 field guide counted 13 prompts in 136 decisions and replies to all 13. At that point nobody had independently judged whether the prompts helped. The operational question was how often the hook interrupted work. The product decision still required evidence of corrections.

In the [installation walkthrough](../26916%20install-once-initialize-anywhere/arc-install-once-initialize-anywhere.html#cutover), trace two projects on one timeline. The failed upgrade touches only one checkout. Then follow the parallel pilot dependencies and compare the measured package contents. The simulation tests a reader’s understanding. Only a real isolation trial can establish whether the implementation protects the other project.

Show the main explanation on first read. Give each roadmap item, workflow step and concept screen a visible heading and description. Keep the order and dependencies readable without opening individual sections. Use interaction to compare outcomes or replay a decision. Keep exact values, alternatives and limits available without animation, color or a network connection. Omit a chart when no comparable values exist. State the missing observation and how to collect it.

## Example

Illustration. A team moves several projects to one shared service. A product owner sees the goal and expected reduction in repeated setup. An engineer follows a request to the correct project and sees what prevents unauthorized access. A reviewer rehearses a failed upgrade and checks whether the unaffected project stays available. A successful simulation supplies no evidence that the migration has shipped.

For a process change, a support lead follows an escalation from intake to resolution. A handoff diagram identifies who can accept the case, which evidence travels with it and what happens if nobody responds. No software component diagram is necessary.

## Concept mockup

A concept belongs in the arc when it helps a reader make a decision. For this overview, can a product owner distinguish delivery from demonstrated impact? The following design assumes a compact status summary. The team still needs to test whether readers notice the missing evidence.

| Concept screen | What the reader sees | Question |
| --- | --- | --- |
| Overview | One linked wave, one closed | What shipped? |
| Evidence | Outcome unmeasured | Did it help? |
| Next decision | Request a reader test | Who verifies the result? |

Illustration only. These counts describe a fictional project. Delivery specs own detailed screen states, keyboard behavior and acceptance checks.

## Path

1. **Authoring standard.** Establish the required reader questions, sample briefs and branded baseline renderer. Test whether a recipient can explain the initiative without its author.
2. **Presentation.** Extend the baseline with reusable diagram legends, status labels and print layouts for complex figures.
3. **Architecture diagrams.** Compare local rendering approaches on the same diagrams. Start with structure, dependency and sequence views with text equivalents.
4. **Interactive scenarios.** Add reusable examples for success, failure, recovery and architecture evolution. Keep the core narrative usable without interaction.
5. **Traceability.** Connect components, decisions and outcomes to relevant evidence. Distinguish missing evidence from a negative result.
6. **Lifecycle refresh.** Regenerate from authoritative changes while protecting authored extensions and reporting drift. Preserve a dated final snapshot at closure.
7. **Portability and validation.** Check disconnected use, accessibility, safe content, freshness and generation cost against representative records.
8. **Reference guides.** Compare a complex technical migration and a short process change. Publish reusable examples only after unfamiliar readers verify the intended meaning.

These are proposed increments. Steps two and three can proceed independently once the baseline defines the document structure. Evaluate portability throughout. Expand interactivity only when it helps a reader answer a concrete question.

## Roadmap

Proposed dependencies. Presentation and diagrams can proceed in parallel. Their first shared test is a scenario with an accessible explanation. These connections describe design work, not recorded wave dependencies.

| From | Interaction | To |
| --- | --- | --- |
| Authoring standard | Defines content for | Presentation |
| Authoring standard | Names relationships for | Architecture diagrams |
| Authoring standard | Establishes evidence rules for | Traceability |
| Presentation | Supplies controls for | Interactive scenarios |
| Architecture diagrams | Supplies views for | Interactive scenarios |
| Traceability | Identifies changed inputs for | Lifecycle refresh |
| Interactive scenarios | Requires offline checks in | Portability and validation |
| Lifecycle refresh | Requires preservation checks in | Portability and validation |
| Portability and validation | Qualifies | Reference guides |

## Delivery waves

| Wave | Status | Evidence |
| --- | --- | --- |
| [26dwd — Arc overview standard](../../waves/26dwd%20arc-overview-standard/wave.md) | closed | The standard guide and authoring guidance passed delivery review, including private heading regressions. |
| [26fpu — Arc concept walkthroughs](../../waves/26fpu%20arc-concept-walkthroughs/wave.md) | closed | The installation example demonstrates both views. Review verified that malformed rows remain ordinary tables. |

## Progress and evidence

The existing offline generator came from [wave 26cj6](../../waves/26cj6%20arc-html-walkthroughs/wave.md). The [installation arc](../26916%20install-once-initialize-anywhere/arc.md) is a design reference. Neither counts as delivery of this arc.

## Success measures

| Measure | Baseline | Target | How to check |
| --- | --- | --- | --- |
| Comprehension | Unmeasured | Six correct answers in ten minutes | Independent reader exercise |
| Unfounded conclusions | Unmeasured | Zero | Compare claims with the answer key |
| Offline access | Existing static guide | Preserve on desktop and phone | Open a detached copy without network |
| Authored work | Custom pages maintained manually | Zero silent overwrites | Edit a page before refresh |

## Agent reader exercise

Observed on 2026-12-19. One independent agent per example identified the beneficiary, current problem, approach, tradeoff, missing proof and next decision from the detached HTML. This small exercise cannot predict how quickly a person will understand the page.

| Measure | Observed | Scale |
| --- | --- | --- |
| Clinic bookings, facts recovered | 6 | 6 |
| Support escalation, facts recovered | 6 | 6 |

## Risks

If a wave record disappears, show unknown status and retain the warning until the link is repaired. If a custom page changes, preserve it and ask its owner to reconcile the update. If a scenario succeeds, label it illustrative until a separate test establishes the outcome.

## Evidence limits

This is a hand-maintained reference. The generator now renders public tables, directed connections, visible workflow steps and measured bars. It cannot update custom simulations. Two independent agent readers answered six questions each using the HTML alone. Human comprehension and operating costs remain unmeasured.

## Next step

Both waves closed on 19 December 2026. The operator paused this arc pending feedback from real use. No follow-up wave is scheduled. When the installation overview is shared, ask a product owner and an engineer to trace a failed handoff using only that file. Resume if they need help identifying a dependency, a recovery step or the next decision.
