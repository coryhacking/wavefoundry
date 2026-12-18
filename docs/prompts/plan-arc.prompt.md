# Plan Arc

Owner: Engineering
Status: active
Last verified: 2026-12-18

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

Use these H2 headings in reading order for the offline walkthrough. Keep each section brief and preserve existing material on revision.

1. `## Outcome` and `## Boundaries` identify who benefits, what success looks like and what falls outside the work.
2. `## Decision` and `## Alternatives` explain the choice, tradeoffs and open questions. Label proposals explicitly.
3. `## Workflow` supplies the diagram and its text equivalent. Write an ordered Markdown list with one step per item. For nontechnical work, describe the process in everyday language.
4. `## Example` follows one case through the steps. Label simulations and distinguish expected results from observed evidence.
5. `## Path` separates planned increments from delivered work.
6. `## Delivery waves` lists only participating waves. Use the configured plural in the heading and singular in the first column. Start with an empty table when no wave exists.

   ```markdown
   | Wave | Status | Evidence |
   | --- | --- | --- |
   ```

   Only a first-column local Markdown link to the wave record establishes membership. Use relative paths. Keep historical references outside the table. Check status against the linked record, flag discrepancies and treat missing records as unknown.
7. `## Evidence limits` states what remains unproven. `## Next step` names the action that would advance the outcome.

Preserve project-specific sections. Preserve operator edits and unrelated content when revising. Summarize progress from authoritative records rather than copy their task lists or acceptance checks. Supporting files are optional when they help; create no empty folder hierarchy or second tracker. If evidence is missing, name the gap and useful next test.

When no in-scope work remains, compare the result with the arc’s original success criteria. Record what the evidence establishes, what remains unproven, and where to find any deferred work. Link to the wave records that support the conclusion. Mark the arc record complete, update its verification date, and keep it at its existing path.

## 4. Refresh one offline walkthrough

After creation or an authorized revision, run `wf arc-html --arc SHORT_ID --write` with the record’s short ID. Add `--root PATH` for another repository. The generator inserts the relative backlink and writes a sibling `<source-stem>.html`, including for legacy filenames. Report both paths and any conflict. Never request a bulk write.

For read-only work leave both files untouched. `wf arc-html --arc SHORT_ID` previews by default and `--check` checks drift without writing. Choose one mode. `--write` creates a missing page or refreshes an unedited generated page. Preserve manual edits and report drift. Only on explicit replacement instructions use `wf arc-html --arc SHORT_ID --rebuild` for an edited page bearing the generator marker. Never replace a custom page.

Apply `.wavefoundry/framework/docs/writing-guide.md`; read the record against its sources and the reader's task. No routine council, independent reader or scoring exercise is part of Plan arc. Return the record path, what changed and the next useful step.

The record grants no readiness, implementation or other lifecycle authority. A separately requested Plan spec or wave action follows its existing workflow and rechecks mutable facts. Do not create, admit, open, close, implement or commit a wave or spec merely because the arc recommends it. Leave visions and their review records unchanged. Installing or rendering this workflow never runs it or creates arc records.
