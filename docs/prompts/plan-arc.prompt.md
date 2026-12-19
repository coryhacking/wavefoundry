# Plan Arc

Owner: Engineering
Status: active
Last verified: 2026-12-19

**Shortcut:** `Plan arc` · **Alias:** `Plan initiative` · **Skill:** `wf-plan-arc`

Plan a bounded outcome across useful waves, or resume that work from its records. Keep one concise arc document so another contributor can recover the outcome, evidence and next useful step. This optional workflow adds no approval gate; ordinary changes need no arc. Honor a read-only or response-only request without writing.

## 1. Recover the outcome and current position

Reuse the request, prior choices and relevant project records. Establish who benefits, the outcome, its owner, boundaries and what would count as success. Reuse the existing arc when resuming. If equivalent project-owned planning already exists, preserve its ownership and use it rather than duplicate it.

**Arc → Wave → Spec** is the stock delivery hierarchy. An optional Arc links Waves pursuing a bounded outcome. A Wave admits Specs. Each Spec defines one scoped change and its acceptance criteria. Ordinary work can start with a Spec. Vision describes the destination and a Horizon marks a stage of progress. Features can describe capabilities across waves. Use the active distribution’s tier names when authoring project guidance.

For vision context, use the project's Plan spec **Vision-to-plan bridge**: explicit designation or operator direction counts as adoption, not Git tracking or file presence. An undesignated root `VISION.md` is discovery-only; do not read it to decide relevance. No adopted vision means ordinary planning. Start small and follow consequential references.

Read the identified relevant waves, changes, decisions and handoff, following references needed for dependencies or conflicts. Prefer target-scoped MCP retrieval and typed lifecycle records when available; verify consequential claims against current sources. Distinguish delivered capabilities, accepted evidence, intended benefit and remaining obligations. Closure alone proves neither benefit nor authority for the next action. Check stale summaries against their sources; expose contradictions and missing evidence without inventing a dependency or reading all history. Cite available sources and revisions for consequential claims.

## 2. Recommend the next useful advance

Explain the remaining path at the detail needed now, then recommend a bounded proposal for a wave or spec or a decision that must come first. Preserve intermediate value, significant prerequisites and unaffected work. Distinguish facts, interpretations, proposals and uncertainty; no detailed backlog or fixed questionnaire is required.

If a missing choice would materially change outcome, scope, priority or responsibility, explain the credible options, consequences and your recommendation, then ask one focused question. Reuse earlier answers; after an answer, briefly say how it changes priorities. Honor deferral, draft-first and no-interview requests with explicit provisional choices. Silence is not selection. Pause only the dependent recommendation and continue useful independent investigation. When an assumption changes, revise the affected path rather than reopen settled direction.

## 3. Keep one concise record and hand back the next step

Use the distribution's declared naming: `vocabulary_profile.ARC_NAME`, `ARC_KIND`, the `plan-arc` prompt-name entry and `record_paths.ARCS_ROOT`. Defaults are Arc, arc, Plan arc and `docs/arcs`. Resolve these from the installed framework; do not hardcode Arc when the distribution uses Epic or another name.

For a new arc, run `wf lifecycle-id --kind <ARC_KIND> --slug <arc-slug>` with the installed kind and slug. Pass the full generated ID to `record_paths.arc_record_path`. Use the returned path. The folder carries the prefix and slug, and the filename follows the configured kind.

```text
<ARCS_ROOT>/<prefix> <slug>/<ARC_KIND>.md
```

For example, `12345-arc shared-outcome` goes in `docs/arcs/12345 shared-outcome/arc.md`. An Epic distribution can use `docs/epics/12345 shared-outcome/epic.md`. Choose a portable kind. Windows device names such as `con` and `nul` are reserved on every platform.

To resume, use the full `Record ID` from the header. A lone legacy file named after that ID stays in place. If records conflict or the profile changes, stop and resolve the identity before writing. For an explicit migration, check that the destination is free, preserve the ID and contents, move the record once and repair inbound links. Migrate before resuming under a different root. Never overwrite an existing file or create a second record. Keep waves at their configured root and link to them.

Include owner, status, last verified and a header line such as `Record ID: 12345-arc shared-outcome` before the first section. Keep the full generated ID on revision. Metadata describes the document; it is not a lifecycle state machine. A short record should let its reader recover:

- **Outcome:** beneficiary, intended result, success evidence, boundaries and relevant horizon, if any.
- **Path:** useful increments, important dependencies and unresolved decisions.
- **Progress:** linked waves and the evidence for delivered outcomes and remaining obligations.
- **Next step:** the next wave, proposed spec or decision, with its rationale.

Write for someone opening the offline walkthrough without repository access. Keep the outcome short and combine related topics when brief. Preserve the special Workflow and Delivery waves headings.

1. `## Outcome` names the beneficiary, current problem, baseline, intended change and success measure. Mark missing measurements unknown.
2. `## Boundaries` states what stays outside the work. Under `## Decision`, explain the choice, cost and unresolved questions. Use `## Alternatives` to compare a credible alternative and say what would change the decision.
3. `## Workflow` shows the proposed sequence in everyday language. Include failure and recovery.
4. `## Example` follows one case through success and a failure. For technical work, show what crosses a boundary, what stays behind and how to retry or roll back safely. For process work, name the people handing off and accepting the case and who takes over if acceptance fails. Omit irrelevant technical detail. Label simulations and expected results.
5. `## Path` separates proposed increments and dependencies from those confirmed by delivery records.
6. `## Delivery waves` lists only participating waves. Use the configured plural in the heading and singular in the first column. Start with an empty table when no wave exists.

   ```markdown
   | Wave | Status | Evidence |
   | --- | --- | --- |
   ```

   Only a first-column local Markdown link to the wave record establishes membership. Use relative paths. Keep historical references outside the table. Check status against the linked record, flag discrepancies and treat missing records as unknown.
7. `## Evidence limits` names risks, missing proof and the next test. Under `## Next step`, name the decision, its owner and the action needed.

### Choose visuals by question

Before sharing, check the overview as a reader. Show the opportunity, current and future states, responsibilities, workflow, recovery, decisions, costs, dependencies, participating work, success measures, risks and next decision. Combine related topics. Say what remains unknown. When the brief identifies actors and exchanges, include a directed table showing the technical boundary or human handoff. When it identifies tradeoffs or baseline and target values, include a comparison table. Never invent a relationship or measurement to complete a visual.

Include a concept sketch, journey, research finding or feasibility result when it changes a decision. For a UI proposal, show the smallest useful sequence of screens, label it as a concept, and name its audience, question, assumptions and unresolved choices. Describe the concept in text so the offline overview stands alone. Keep detailed states, responsive behavior, accessibility criteria, build work and verification in the relevant delivery specs. Link existing evidence and distinguish an experiment from a shipped feature. Planning alone authorizes no product edits.

Treat public headings, prose, tables and labels as shareable offline. A `## Private` heading hides itself and its entire subtree until a valid sibling or higher heading. The same rule applies to nested private headings. A malformed marker such as `##Private` fails closed and hides everything through the end of the file.

Under `## Workflow`, number one step per item. Use `1. Label — description` for a heading with its description always visible or a plain numbered item for a simple step. Without authored steps there is no automatic workflow fallback. Diagrams and reading tips never supply steps.

Use ordinary Markdown pipe tables with outer pipes, a separator row, unique nonempty headers and the same number of cells in every row. Under `## Architecture`, `## Roadmap`, `## Handoffs` or any other public H2, choose the headers by the reader’s question.

- **Who sends what to whom?** Use `| From | Interaction | To |` for directed edges. Give each branch and join its own rows. For a process, show who accepts responsibility. For an integration, name the exchange. For security, show what crosses a trust boundary and where access is checked. Label proposed dependencies explicitly.
- **How much did we measure?** Use `| Measure | Observed | Scale |` for measured bars. For performance, put the unit in Measure, such as `Latency (ms)`. Use bare decimal numbers with `0 <= Observed <= Scale` and a positive Scale. Keep unknowns in text and distinguish targets from observations.
- **What changes or what do we give up?** Compare migration stages, rollback conditions or decision tradeoffs side by side. Other tables render as ordinary text cells. Delivery waves retains its special membership rules.

### Show a concept and its evidence

When a reader needs to choose a direction, name the audience, assumption and decision. Under its own public H2 use one concept table for a short sequence, including a failure or recovery. Describe what a person would see and do. A proposed action is explanatory text. Delivery specs own detailed states, keyboard behavior, accessibility and acceptance tests.

| Screen | User sees | Action | Open question |
| --- | --- | --- | --- |
| Intake | A case awaiting acceptance | Ask the duty lead to accept | Who can see the case? |
| Recovery | No reply by the deadline | Call the backup | Who covers after hours? |

Under a separate public H2, report existing work only when you can identify the source and limits. For example, if a rehearsal exposed a delay, record the observation like this illustrative row. Replace the example with actual evidence or state the unknown in prose.

| Evidence | Source | Limitation | Next check |
| --- | --- | --- | --- |
| Backup replied after the deadline | Example rehearsal notes | One shift only | Repeat overnight |

Use the exact headers and capitalization shown, with a value in every cell. Separate sequences with distinct H2 headings. The page exposes a plain table alongside each specialized view. A source cell is a text label. Keep optional links in the surrounding Markdown. Neither table authorizes action or changes membership. Never promote a simulation into an observed result.

Preserve project-specific sections. Preserve operator edits and unrelated content when revising. Summarize progress from authoritative records rather than copy their task lists or acceptance checks. Supporting files are optional when they help; create no empty folder hierarchy or second tracker. If evidence is missing, name the gap and useful next test.

When no in-scope work remains, compare the result with the arc’s original success criteria. Record what the evidence establishes, what remains unproven, and where to find any deferred work. Link to the wave records that support the conclusion. Mark the arc record complete, update its verification date, and keep it at its existing path.

## 4. Refresh one offline walkthrough

After creation or an authorized revision, run `wf arc-html --arc SHORT_ID --write` with the record’s short ID. Add `--root PATH` for another repository. The generator links the overview to a sibling `arc-<arc-slug>.html`. For example, `abc12 customer-onboarding/arc.md` links to `arc-customer-onboarding.html`. Use the folder slug even for a legacy Markdown filename. A distribution that renames the arc kind uses its configured prefix. Leave the project name and record ID out of the filename. Share the HTML file itself. On explicit refresh, the generator updates the standard link from an older generated page and leaves that file in place for existing references. Custom and edited pages require manual review. Report both paths and any conflict. Never request a bulk write.

For read-only work leave both files untouched. `wf arc-html --arc SHORT_ID` previews by default and `--check` checks drift without writing. Choose one mode. `--write` creates a missing page or refreshes an unedited generated page. Preserve manual edits and report drift. Only on explicit replacement instructions use `wf arc-html --arc SHORT_ID --rebuild` for an edited page bearing the generator marker. Never replace a custom page.

Apply `.wavefoundry/framework/docs/writing-guide.md`; read the record against its sources and the reader's task. No routine council, independent reader or scoring exercise is part of Plan arc. Return the record path, what changed and the next useful step.

The record grants no readiness, implementation or other lifecycle authority. A separately requested Plan spec or wave action follows its existing workflow and rechecks mutable facts. Do not create, admit, open, close, implement or commit a wave or spec merely because the arc recommends it. Leave visions and their review records unchanged. Installing or rendering this workflow never runs it or creates arc records.
