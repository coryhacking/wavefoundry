# 170 - Plan Spec (Shortcut)

Use this when you want a single command-style request such as:

- `Plan spec` (alias: `Plan change`)
- `Plan enhancement`
- `Plan bug`
- `Plan refactor`
- `Plan reliability change`
- `Plan security change`
- `Create wave`
- `Add spec to wave` (alias: `Add change to wave`)
- `Add bug to wave`
- `Add enhancement to wave`
- `Add task to wave`
- `Add refactor to wave`
- `Add reliability change to wave`
- `Add security change to wave`
- `Remove spec from wave` (alias: `Remove change from wave`)
- `Remove bug from wave`
- `Remove enhancement from wave`
- `Remove task from wave`
- `Remove refactor from wave`
- `Remove reliability change from wave`
- `Remove security change from wave`
- `Implement wave`

Intent:

- Define a wave and its admitted changes, turning scope into implementation-ready planning artifacts. The wave is the delivery unit — changes are what it contains.
- After authoring, **Review plan** may optionally stress-test the spec, or the current wave record when no change is specified, before or after admission and before implementation. Its natural-language aliases are **Interrogate this plan** and **Stress-test this plan**. It records no typed signoff and satisfies no gate; **Review wave** remains the later required-lane delivery review.

Before planning, consult:

- `docs/references/project-context-memory.md` — for known pitfalls, recurring anti-patterns, and durable constraints relevant to the planned scope. If memory records a past mistake in this area, the plan must address it explicitly rather than repeating it.
- Relevant typed memory records (`memory_brief` / `memory_search` when attached; `docs/agents/memory/` directly otherwise) — for active cautions, fragile areas, prior failed attempts, and hard-to-rediscover observations that touch the planned scope. A caution or high-salience memory is a signal that risks, reviewer/persona routing, and acceptance criteria should address that area.

**Brief before drafting:**

Reuse the request, prior answers, and relevant project context before the Divergent Pre-Plan. Establish the relevant goal, consumer/audience, angle or approach, constraints, deliverable/format, exclusions, and observable success. Put why now in Rationale and the beneficiary, observable before/after outcome and material boundaries in Product Intent; summarize the brief to the operator before dependent drafting. For clear tasks, one concise sentence can suffice; do not require a field-filling interview or confirmation.

Ask only questions whose answers materially change the result: at most three for small tasks and five for complex tasks per briefing pass, ceilings rather than quotas. Do not repeat known questions or restart a pass to evade the budget. State assumptions only for reversible implementation choices within established scope. Keep unresolved goal, scope, acceptance, or authorization decisions open until answered; pause dependent work and continue independent work while waiting. Silence is neither an answer nor approval. Reuse established durable preferences without creating another brief file.

**Vision-to-plan bridge (when adopted):** Look first for a vision explicitly designated by the project (for example in `AGENTS.md` or the project overview) or directed by the operator. Git tracking is neither necessary nor sufficient: a designated uncommitted vision counts; a committed draft does not. Exclude unadopted, personal and draft visions. With no designation, root `VISION.md` is discovery-only: report it as available only when the request and already available project context make it plausibly relevant. Do not read it to decide relevance; consult it only if the operator directs. No vision means normal planning, without a new prerequisite or routine approval exchange.

For an adopted vision, start with its opening, roadmap overview and relevant horizon; follow only references needed for consequential dependencies, constraints or conflicts, rather than reading the whole document by default. Identify which horizon and outcome the requested change advances, with relevant prerequisites and assumptions, in existing Product Intent or requirements. Do not select work or redirect the request to manufacture alignment. State legitimate nonalignment briefly; expose conflicts for operator decision before dependent drafting. **Delivery evidence informs horizon progress; recording it in the vision is an Envision revision or an explicit operator edit.** Met/missed exit evidence informs that revision; it does not authorize a changed destination or subsequent work. Plan spec leaves vision/review artifacts unchanged and adds no tracker, mandatory section or automatic write.

**Arc context (when supplied):** Use the relevant arc record (or its distribution name, such as Epic) to identify how the requested change contributes and which consequential prerequisites apply, in existing Product Intent or requirements. Link to that record and recheck mutable facts against their current owners. It is not readiness authority. Do not redirect the request, rewrite arc progress or require Plan arc for ordinary changes.

Divergent Pre-Plan (required before drafting):

Before writing the plan, execute a structured diverge → critique → select pass:

- **Diverge:** enumerate 2–3 distinct approaches to the stated problem, each differing in a meaningful assumption, strategy, or scope boundary — not just surface wording.
- **Critique:** for each approach, state its primary weakness or risk in one sentence. For an approach that adds or changes a mechanism, sensor or gate, apply the Mechanism efficacy questions under Code-grounded authoring before you select.
- **Select:** choose one approach and state in one sentence why it is preferred over the alternatives.

Record the selected approach and the rejected alternatives (with their weaknesses) in the spec's `## Decision Log`. This pass executes within the single planning agent — no additional agents or sub-processes are required.

When a caller could behave differently under two designs, record the caller’s assumption, your provisional choice and the observation that would reverse it before running the probe. Exercise both designs through that caller with the same input. Record what happened and why it selects or rules out an option. Name any product preference the evidence leaves for its owner. For routine wording or other unambiguous work, use the ordinary planning path without a prototype or an extra reviewer.

Code-grounded authoring (required; definition in seed-209, "Code-Grounded Verification"):

- **Ports and rewrites:** when a change ports code between languages or rewrites a module, state the ownership and data model, the hot paths and what "equivalent" means in the existing spec sections. Tests and replay hashes can establish behavior parity; they do not prove design quality. Do not add a required heading for this guidance.
- Before a claim about existing code enters `## Requirements`, `## Scope`, an Acceptance Criterion, or a `## Decision Log` rationale, verify it against the actual tree, and execute it where executable: render into the failing shape, call the dispatch path, run the census. Reading code and reasoning about it produces plausible, internally consistent, and false plans; every mechanism defect in the motivating incidents was killed by execution and none by argument.
- Three claim shapes need the strongest evidence: "X already does Y" mechanism claims, "no other caller/site" censuses (run them with `limit=0`, state them exhaustively or narrow the claim to what the census supports), and a rationale that justifies a decision by a benefit (observe the benefit; a plan once kept a mechanism for behavior that never fired).
- A load-bearing claim that cannot be executed is marked `inferred` or `unverified` in the plan, using seed-209's `execution_status` vocabulary, instead of asserted flatly. The reviewer then knows which premises the prepare council must probe first.
- Write each Acceptance Criterion so that an implementation with the fix absent cannot satisfy it, and state the failing condition where it is not obvious. This is the authoring counterpart of the reviewer's known-bad rule in seed-209; an AC satisfiable by a no-op, or by documenting a defect the change itself introduces, is a defect in the plan.
- **Mechanism efficacy:** before selecting an approach, test whether its mechanism will achieve the goal, in proportion to the change (one sentence for a small fix; each point for a new mechanism, sensor or gate): replay the motivating case through the mechanism and say whether it would catch or fix it; say whether the mechanism controls the outcome or only advises, and what makes someone act on the advice; name what it would flag wrongly, miss, or what would make it ignored; check whether existing data or an existing mechanism gives most of the value; and state how success will be measured after release. Record the answers with the selected approach in `## Decision Log`.

Required planning outputs for non-trivial work:

- wave record (`docs/waves/<wave-id>/wave.md`) — the primary planning artifact; defines the wave objective, admitted changes, review gates, and completion criteria
- spec for each admitted change (single consolidated file in `docs/plans/` while planning; admitted into the wave folder during `Add spec to wave`, then validated there during `Prepare wave` — see format below)
- `Agent Execution Graph`
- `Knowledge Transfer Plan`
- `Persona Review Plan`
- `Wave Readiness Plan`
- `Watchpoints` (legacy heading `Journal Watchpoints` on old waves)
- `Salience / Impact` notes only where they change priority, reviewer/persona routing, escalation, handoff, or memory preservation
- factor-review plan when factor-oriented review is relevant for the project and the current wave; source applicable factor docs from `docs/agents/factor-<nn>-<name>.md` and record the dashboard grouping expectations via `Category: factor`
- for framework/prompt-surface maintenance, an explicit file-touch plan naming intended edits, protected surfaces, and read-only vs write-owning lanes before execution starts

Spec format:

- one file per `spec-id` at `docs/plans/<spec-id>.md` during planning — use the full `<id-prefix>-<kind> <slug>` (preserving the space) so the staging filename matches the wave-folder filename after `Prepare wave` and the `docs-lint` validator (`docs/plans/<spec-id>.md` staging check) is satisfied without rename during readiness; the wave record itself does **not** use a staged `docs/plans/<wave-id>.md` path and must be created directly at `docs/waves/<wave-id>/wave.md`
- when the Wavefoundry MCP server is available, create staged specs with the MCP `wf_new_*` tool for the kind (`wf_new_bug`, `wf_new_enhancement`, `wf_new_refactor`, `wf_new_spec`, `wf_new_documentation`, `wf_new_tech_debt`, `wf_new_task`, `wf_new_maintenance`, `wf_new_operations`) rather than invoking `lifecycle_id.py` directly; these tools generate the ID and scaffold `docs/plans/<spec-id>.md` in one call. The `feat` kind is retired for new changes: `wf_new_feature` and `wf lifecycle-id --kind feat` refuse it and name `wf_new_enhancement`, while existing `feat` ids stay valid. A spec plans one scoped change that a single wave can close, so plan a large feature as several changes (usually `enh`), possibly across waves
- when MCP is unavailable, use the CLI fallback `wf lifecycle-id --kind <kind> --slug <slug>` and create the staged spec from `docs/plans/plan-template.md`
- required sections: `## Rationale`, `## Product Intent`, `## Requirements`, `## Scope`, `## Acceptance Criteria`, `## Tasks`, `## Agent Execution Graph`, `## Serialization Points`, `## Affected architecture docs`, `## Progress Log`, `## Decision Log`, `## Session Handoff`, `## Risks`
- when the change touches any UI surface identified in `docs/repo-profile.json` `design_system.ui_roots` or when the `design_review` trigger fires (see `docs/workflow-config.json` `design_review_triggers`), add a `## Design Intent` section to the spec; the section must include: (1) which design tokens, components, or layout patterns the change uses or introduces; (2) which platform HIG standard applies (per `docs/design-system/design-language.md` **Platform/Framework Conventions**) and whether the change follows or intentionally departs from it; (3) if departing from the HIG or from `docs/design-system/design-language.md`, the explicit rationale for the departure; (4) any new component patterns or color usage that should be promoted to `docs/design-system/design-language.md` after closure; (5) when the project has `docs/design-system/platforms/<surface>/` deltas (seeded by Split C), note which platform surface this change targets and whether any per-surface token overrides or narrative in `docs/design-system/platforms/<surface>/` apply — record "No per-surface delta applies" when `platforms/` is absent or the surface is not affected; omit the section with a note "Design Intent: N/A — no UI surface changes" when the change touches no source paths in `ui_roots`
- `## Scope`: When another spec admitted to this wave delivers an Out of scope item, name its change id in the bullet; a bullet with no change id means the item is excluded.
- `## Decision Log`: A row that settles a material question says in Reason who decided. Quote a short operator answer or identify the planner default. An unanswered operator question stays open in `## Risks` and is not recorded as a decision. The Decision Log contributes to the review-policy digest. An operator answer that arrives after readiness is recorded in `## Progress Log`. If the answer changes scope, requirements, acceptance or authority, amend the section that owns it and run Prepare again. Before treating a row as a planner default, the reader checks `## Progress Log` for a later operator answer.
- `## Rationale` captures the motivation and proposal context — must state a specific motivation, not just describe what will be done; a reviewer reading only the Rationale should understand *why* this change is needed; vague or placeholder Rationale is a blocking gap at `Prepare wave`
- `## Product Intent` states who benefits, the observable before/after outcome, and material boundaries for every change kind, including framework, maintenance and documentation work. One sentence can suffice; describe an outcome rather than prescribe a mechanism. Rationale explains why now, Requirements specify behavior, Scope bounds the work, Tasks describe implementation, and ACs provide proof; do not duplicate them in intent or require a field-filling interview. Link relevant behavior contracts and retain existing operator confirmation for non-trivial product work (`docs/agents/product-owner.md`). At least one AC, or a clearly identified combination, tests whether the intent was established. For guidance changes, separate delivery of instructions from evidence of improved agent behavior; renderer assertions alone prove only delivery. When a change serves several user outcomes, identify the first outcome worth delivering on its own. Say who benefits, why it comes first, and how they could demonstrate it. Connect each outcome to the acceptance criteria that establish it. If the outcomes must ship together, explain the dependency. When success can only be observed after delivery, record what to observe and when.
- `## Requirements` captures numbered behavioral requirements — each requirement must be specific enough that an implementer can act on it unambiguously and a reviewer can verify it without asking for clarification; vague requirements are a blocking gap at `Prepare wave`
- `## Requirements` should capture operational salience only when it changes engineering behavior. Use "Salience / Impact" for trust-risk, repeated rework, operator-signal, urgency, confusion, or confidence-shift that affects planning, not for routine priority labels.
- `## Acceptance Criteria` and `## Tasks` must name concrete verification evidence, not only desired outcomes. Translate "fix the bug" into a reproducer plus passing result when feasible, "add validation" into explicit invalid-input checks, and "refactor" into before/after verification expectations. When a reproducer test is not feasible, record the substitute verification path and why. Each AC must use checkbox syntax with a stable identifier: `- [ ] AC-1: <outcome>`, `- [x] AC-2: <outcome>` (checked when actually complete) — this gives each criterion a stable ID for the AC Priority table, review comments, and test evidence, and enables live progress tracking identical to Tasks. Agents must mark AC and task checkboxes incrementally as work is done, not batch-update at closure. AC completion and every task marker are tracking only; an AC `[~]` remains a reviewable contract change and needs its required inline rationale. An acceptance criterion also has to be *about this change* — see **Acceptance criteria assert what the change controls** below.

- `## Serialization Points` is the machine-readable review target declaration, and it accepts exactly two forms: a bullet whose content is entirely repo-relative paths, each backtick-quoted, for example `` - `src/app/handler.py`, `docs/architecture/contracts/` ``; or an explicit `**Review targets (repo-relative paths):**` block whose backtick-quoted entries may contain spaces, which is the only way to declare a path like `docs/waves/<id> <slug>/wave.md`. Prose declares NOTHING in either form: a bullet with one stray English word in it is prose, a wrapped bullet is prose in its entirety, and a fenced example declares nothing. That includes bullets inside the explicit block, so a sentence there that merely quotes a path declares no target. A declared path token has at least one `/`, so a root-level file (a changelog, a readme) is never a token in either form, and a bullet declares all or nothing in either form, so one such token turns the whole bullet into prose and every other path in it goes undeclared with it. In a bullet a `*` disqualifies the token too; inside the explicit block a span is kept only when its last segment carries an extension or the span ends in `/`, so there a `*` span is accepted as a phantom (a `*.json`, a `dir/*/`) that matches no file and recruits a lane only through a trigger token it happens to carry (a directory prefix, an extension, or a trigger basename), a block holding only phantoms leaves the document declared with whatever roster those triggers recruit (empty when none is a trigger), and any other `*` span turns its bullet into prose. Put a root-level file in its own prose bullet, and declare the directory that holds globbed files. Prepare selects automatic lanes only from declared paths, never from Scope or other narrative. Adoption is decided per DOCUMENT, so declaring targets here never suppresses an un-migrated sibling's prose scoring, and leaving them undeclared keeps that document's whole-document coverage rather than emptying it. Path scoring is a FLOOR, not a ceiling: it catches what a change demonstrably touches, and it cannot see risk that has no file to point at. **Any lane may also be requested by judgment through the wave-level `Requested review lanes` field, and the coordinator is expected to use it.** Architecture review in particular is usually a judgment call — an ownership shift, a protocol or state-machine change, or a new cross-component dependency can land entirely inside files whose paths recruit only the code lane. The same holds for security, performance, release and docs-contract risk. Requesting a lane is cheap and always honored: a requested lane is added ahead of path scoring and recorded in the receipt as `requested by operator/project wave input`, and `wave.md` is not part of the review-policy digest, so naming one costs no receipt churn. Never expect narrative to recruit a lane, and never treat an empty automatic roster as evidence that no review is warranted.

- **Prepare-owned plan content is populated before the prepare council runs, not after it.** The `## AC Priority` table carries one row per AC with its priority and rationale, and `## Tasks` is fully enumerated, at plan time. Both are requirement-bearing and therefore stay part of the review-policy digest, so filling them after readiness has been recorded supersedes the receipt and lapses the readiness approvals it just collected. Template placeholder text that reads "populated at Prepare wave" is stale instruction; treat the `ac_priority_unpopulated` advisory at Prepare as a backstop for an author who skipped the plan-time fill, not as the schedule. This covers ENUMERATION and CONTENT only: checkbox STATE (`[ ]` to `[x]` to `[~]`) necessarily changes during implementation.

### Editing the review-policy canonicalizer is a repository-wide transition

If a change edits `canonical_review_policy_body` or any of its normalizers, say so in the spec and expect a one-time cost that no other edit has. Those functions decide what the review-policy digest SEES, so changing them re-digests every spec in the repository at once, lapsing every readiness approval in every open wave with no document edited. Plan for one re-Prepare per open wave, disclose it, and avoid making the edit while waves are readied but unclosed without saying so.

### Show dependencies that branch or rejoin

Use a list for a sequence. When several tasks can run in parallel or a step needs several checks, an optional diagram can show those relationships. Put dependencies within one spec in its Agent Execution Graph. Put dependencies between specs in the wave record and keep its machine-readable `Depends On:` entries. State in a sentence which checks must finish before the next step.

#### Dashboard flowchart syntax

The local dashboard renders fenced `mermaid` flowcharts offline. Start with `flowchart LR` for left to right or `flowchart TD` (also `flowchart TB`) for top to bottom. Write one arrow per line. Start each node ID with an ASCII letter and use up to 64 ASCII letters, digits and underscores in total. Mermaid reserves the lowercase ID `end`. Choose an ID such as `finish`. For a node label, put short, nonempty plain text in double quotes inside square brackets. Keep it on one line and leave out double quotes, angle brackets and control characters. Reuse the ID on later lines.

- **Dependencies.** Leave every arrow unlabeled. Each arrow points from a prerequisite to the step it enables.
- **Implementation relationships.** Label every arrow. Read `A -->|reads from| B` as “A reads from B.” Two arrows between the same components can carry different verbs. Use 1 to 64 UTF-16 code units per edge label after trimming surrounding spaces, including nonbreaking spaces. Omit pipes, double quotes, angle brackets, control and format characters, and Unicode line and paragraph separators.

The dashboard displays the complete source if a block mixes labeled and unlabeled arrows or cannot be drawn.

For example, both the code review and the QA check must finish before integration starts.

```mermaid
flowchart LR
  code["Review code"] --> integrate["Start integration"]
  qa["Run QA checks"] --> integrate
```

### Plan shape and readiness repairs

- A requirement naming a set the implementer must act on states the rule deriving that set; the derived set governs. Examples or a historical enumeration do not replace that rule.
- An acceptance criterion names the observable outcome and kind of oracle. Exact mutation, known-bad and fixture mechanics are designed during implementation and judged at delivery; readiness verifies that the criterion can pass and can fail without prescribing those mechanics.
- A readiness repair narrows or deletes a claim it cannot verify rather than elaborating it. Explicitly identify any new mechanism introduced by the repair as new review surface.
- A spec that names Windows, macOS or Linux without changing platform-specific behaviour may declare `cross_platform_changed: false` on a line of its own in its body; review policy ignores a mention inside a sentence and does not read the Progress Log. The declaration rules out those names as a delivery-Council trigger for that spec only; readiness reviewers check it like any other plan claim. A change that alters platform-specific behaviour says so, and may declare `cross_platform_changed: true`.

### Acceptance criteria assert what the change controls

An acceptance criterion states an outcome **this change owns** and that a
reviewer can verify from **this change's own evidence**. Repository-wide or
environment state — the whole test suite being green, machine load, another
wave's artifacts, the state of files this change never touches — is a **gate**
concern, not an acceptance criterion, and must not be written as one.

The reason is locality. An AC asserting whole-repository state cannot be
satisfied or falsified by the change it belongs to: it measures the tree at a
moment in time, so whether it can be marked depends on timing and on work owned
by other people. In one observed wave, three sibling specs carried
the same clause shape, in three different wordings, and got opposite outcomes — one was marked complete because
the suite happened to be green when that lane finished, and two could not be
marked at all because a *concurrent* wave's uncommitted document tripped a
repository-wide test, while the wave's own suites were entirely green. That also
creates a standing temptation at close time to reword the criterion until it
passes, which is the gate-shaping the house rules forbid.

**Do not write:**

```markdown
- [ ] AC-6: All acceptance criteria are met and the full framework test suite passes.
```

**Write instead:**

```markdown
- [ ] AC-6: The change's own suites and every test it adds pass; the documents this change authors or edits validate; and no failure elsewhere is attributable to this change.
```

(Written on one line deliberately. The lint rule below reads a whole bullet,
continuations included, but a one-line criterion is easier to scan and to diff.)

The replacement keeps the intent — nothing is quietly broken — while staying
inside what the change can be held to. Note that it says *the documents this
change authors or edits* validate, not "documentation validation passes": a full
validation pass scans every document in the repository and can be red because
somebody else's in-flight document is malformed, which is the same non-local
failure in a new costume.

Repository-state requirements have not disappeared; they belong to a **gate**.
Which gate depends on the repository: a framework SOURCE repository verifies a
framework test receipt at close, while a repository that consumes the packaged
framework has no framework suite and therefore no such gate — there, the
enforcement is the project's own CI or review lanes. So do not simply assume a
close gate will catch it. If a change genuinely needs a repository-wide
condition enforced, say so in `## Requirements` and **name the gate that will
enforce it in this repository**, rather than encoding it as a criterion of the
change.

This rule is also mechanically enforced: `docs-lint` runs a sensor on specs
in a readied, active, or implementing wave, or in any wave whose
record carries an explicit `Activated at:` line (a paused wave that was once
activated stays in scope). The sensor is registered `advisory` in the docs-lint
sensor polarity registry: an acceptance criterion asserting whole-suite or
whole-tree health produces a `WARNING:` line that names the offending phrase and
supplies the replacement sentence, and validation still passes. It stays
advisory by recorded decision (wave `1yzj9`): after it shipped, the pattern
became rare in specs. The sensor is deliberately asymmetric: it
recognises a finite list of repository-scope words between the quantifier and
the noun, so an unlisted repository-wide adjective passes silently and is left
to review, while a compliant change-local criterion is never blocked; for a
heuristic sensor the silent miss is the cheaper failure.

**New docs-lint sensors ship advisory.** A new sensor is registered `advisory`
in the polarity registry with the wave that introduced it, so its findings are
`WARNING:` lines that never fail validation. It flips to `blocking` only in a
later recorded change that cites the field data justifying the flip, and the
release checklist lists every advisory entry without a recorded decision so the
flip is decided, not forgotten. A recorded decision may instead keep a sensor
advisory permanently; the registry names that wave in `decided_wave`.

### Citations in specs anchor by symbol

When a spec cites code, cite a **resolvable anchor** — a function, class, method, constant, test name, or a distinguishing expression — rather than a bare `file:line`.

The reason is not tidiness, it is resolvability. A symbol anchor can be *resolved*: `code_definition(symbol)` and `code_read` return today's text, so a reviewer reading the plan a week later gets the current version. A line anchor can only be *checked*, and checking is what costs review cycles. Line anchors drift hardest exactly when the target file is under concurrent edit by a sibling wave, which is precisely when reviewers are most likely to be reading it.

**A line number is still correct in these cases**, and using one here is not a defect:

| Case | Why a line is the right anchor |
|---|---|
| A module-level constant block | No containing symbol |
| A data file | No symbol structure at all |
| A specific line in a generated artifact | The generator owns the symbol names, not the author |
| Prose in a hand-authored markdown document | A paragraph has no containing symbol |
| A deliberately historical citation | It records what was verified at a point in time |

**A line citation taken under one of these cases names the case inline**, so a reviewer can tell a deliberate line anchor from a lapsed one. "`docs/architecture/foo.md:477` (prose, no containing symbol)" is a good citation; a bare `foo.md:477` is not.

**Historical rows are exempt and stay exempt.** Line numbers already written into `## Progress Log` and `## Decision Log` rows record what was verified when. Do not rewrite them to symbols — that falsifies the history. The rule applies to live claims, not to the log of how they were reached.

There is no mechanical gate for this. Separating a live claim from a historical row from a legitimately line-anchored site is a judgment call, and a lint rule that fired on correct citations would train authors to ignore it.

### AC and task checkbox states — the `[~]` marker

Three checkbox states are canonical for ACs and tasks:

| State | Meaning | When to use |
|---|---|---|
| `[ ]` | Unmet — in scope, not yet done | Default at admission; flipped to `[x]` when the work completes |
| `[x]` | Done — verification evidence exists | Mark immediately when the AC's verification step lands; never batch-update at close |
| `[~]` | **Intentionally not met** — the original requirement was reconsidered, removed by operator direction during implementation, or genuinely narrowed by scope-discovery within the wave's contract. **Not** the same as "deferred to follow-on" (follow-on work stays `[ ]` with a follow-on-plan reference). | When a requirement falls away mid-wave for a recorded reason |

**Every `[~]` AC at required priority must carry an inline status note** explaining the rationale on the same line — naming when the deferral was decided, who directed or surfaced it, and why the original AC is no longer applicable. Write it in the canonical form `*Status: <reason>*`, on one line and without `*` inside the reason: either at the end of the criterion's first line, or as its own line directly after the criterion (indented, at the criterion's blockquote depth) when the criterion has continuation lines. `wf_mark_ac(state="~", reason=...)` writes exactly this form and refuses a reason containing `*` or a line break. The form also satisfies the docs-lint inline-note check:

```markdown
- [~] AC-13: Mermaid diagram removed entirely per operator direction.
  *Status: removed on 2026-06-03 by operator direction in favor of a prose description; see the Decision Log.*
```

**A deferral lapses no readiness approval.** The `[~]` mark and a note in the canonical form are tracking, like `[x]`: they leave the review-policy digest unchanged, so deferring, reopening or re-ticking a criterion publishes no receipt. The criterion's text, and a note in any other form, stay in the digest, so rewording a criterion still lapses readiness approvals after re-Prepare. The approvals that judge the delivered scope do see it: a `council-delivery` or `operator-signoff` approval records which criteria were deferred or noted when it was given, Review and Close block until an approval recorded before a later deferral, new note or changed note is recorded again, and Review and Close list every deferred or noted criterion as an advisory.

For `important` and `nice-to-have` priority ACs the inline note is *recommended but not lint-required*. For tasks the inline note is *recommended but not lint-required* regardless of priority, since tasks are implementation hints rather than contract surface.

**Silent `[~]` is a docs-lint error for required-priority ACs.** The mechanical enforcement is the discipline that prevents `[~]` from becoming a silent-deferral pattern. A `[~]` AC that lacks both a markdown italic segment AND sufficient prose (at least 40 characters after the AC label) raises a lint failure at `wf_validate_docs` time.

**Close-wave hard gate.** At `wf_close_wave`, every AC and every task across the wave's admitted changes must be `[x]` (completed) or `[~]` (intentionally deferred). A silent `[ ]` is a blocking close-time finding that surfaces with the change ID, item type, identifier, and inline text. ACs at `not-this-scope` priority are exempt from the close-time gate (the priority already encodes the exclusion). This gate is the discipline that makes the convention *real* rather than optional — at close time, everything is accounted for.

#### Worked example — wave `1p31b` `1p318` AC-13 and AC-19

The `[~]` convention grew from a real artifact: during the public-launch README rewrite (`1p318`), the operator directed full removal of the Mermaid concept-spine diagram mid-implementation. AC-13 (the diagram exists between walkthrough and Core Concepts) and AC-19 (diagram source committed alongside README; render verified) were no longer applicable but neither was satisfied. They were marked `[~]` with inline status notes recording the operator-directed deferral, and the corresponding Decision Log entry on `1p318` named the reasoning. Open `docs/waves/1p31b public-launch-prep/1p318-enh public-launch-surface-doc-rewrite.md` to read the worked example end-to-end.
- `## Tasks` captures the inline implementation checklist
- *Consider **Archetype review** when the change's load-bearing surface is AC formulation, rationale prose, or naming. Default seats: Sun Tzu, Yoda, Spock, Marcus Aurelius, Feynman. Swap Hemingway in for Feynman on prose-heavy rationale. Optional and operator-invoked; does not record `council-readiness`. Seed: `236-archetype-council.prompt.md`.*
- `## Affected architecture docs` lists which canonical architecture children (`docs/ARCHITECTURE.md` hub row updates, `docs/architecture/current-state.md`, `domain-map.md`, `layering-rules.md`, `cross-cutting-concerns.md`, `data-and-control-flow.md`, `testing-architecture.md`, `docs/architecture/decisions/*`) the change is expected to touch during planning, implementation, or closure — use **`N/A`** with rationale when the work stays within one module and does not move boundaries, flows, invariants, or test topology; align listed names with **domain-map** identifiers
- do NOT create a separate `docs/specs/changes/<change-id>/` folder or cross-link to one; all change-tracking content lives in the single document
- Use the `data.spec_id` returned by a stock creation tool to retrieve or admit the new spec.
- `Spec ID:` uses `<id-prefix>-<kind> <slug>` from the MCP `wf_new_*` change-creation tool for the selected kind, or from the CLI fallback `wf lifecycle-id --kind <kind> --slug <slug>` when MCP is unavailable (kinds: bug, enh, change, doc, debt, ref, task, maint, ops; `feat` is retired for new changes and stays valid for existing ids). A distribution may declare more change kinds in `vocabulary_profile.EXTRA_CHANGE_KINDS`.

Wave planning rules:

For example, intent to let operators get reliable answers without extra waiting may be served by a bounded lookup instead of a planned cache, within existing scope and amendment, re-Prepare and authorization rules. Conversely, every renderer check can pass for new guidance while improved agent adherence remains unestablished: instruction delivery and behavioral benefit need different evidence.

Apply this prospectively: clarify intent when materially revising an existing plan, but do not bulk-convert planned, readied, active or historical records, rotate other waves' receipts, or rewrite closed waves and ledgers. Existing Product Intent records remain valid; legacy records without the section remain readable and closable under existing gates.

- use the existing wave **`## Objective`** for the shared outcome of admitted specs, aligned with each change's **`## Product Intent`**; do not add a second wave-level intent section
- apply the `wave.md` dedup guardrail from `seed-110` **Guardrails** when authoring or refreshing the wave record via `Create wave` / `Add spec to wave` — the wave record indexes and coordinates admitted changes; do not mirror an admitted change's requirements, acceptance criteria, task list, or risks on `wave.md`, and do not duplicate the same guardrail across scaffolding sections
- Ordinary work can start with a Spec. Stage it in `docs/plans/` until a wave admits it. An Arc is optional.
- A Wave admits one or more Specs. A Spec may include tasks or subtasks when finer tracking is useful
- Admit the Spec and ready its wave before implementation begins
- Admission moves staged specs from `docs/plans/` into `docs/waves/<wave-id>/` so the wave folder is the canonical working home before implementation; activation records chronology but is not the primary relocation stage
- concurrency happens inside a wave only after shared assumptions and interfaces are stable enough
- planning should define which changes are admitted into this wave and why, not just what work exists
- planning should identify the wave coordinator and decision rights
- planning should define the readiness gate that must pass before implementation begins and again during final review
- **`Prepare wave`** records **AC priority** on admitted specs for product-impacting work — required / important / nice-to-have / not this scope, recommended heading **`## AC priority`** — and **`seed-100`** requires **product-owner** delivery scope sign-off before merge plus required-row reconciliation at **`Review wave`** by the assigned `code-reviewer` on an eligible small change or by `qa-reviewer` when ordinary policy requires QA; see **`100-project-prompt-surface-bootstrap.prompt.md`** (**prepare-wave** / **review-wave**) and repo **`docs/prompts/prepare-wave.prompt.md`**
- planning should identify high-salience risks, operator signals, repeated rework, trust-risk, and compaction-sensitive knowledge that should affect admission, reviewer/persona routing, or wave watchpoints
- planning should state explicitly when the operator is creating a new wave versus changing the admitted set of an existing wave
- when a request clearly extends work already admitted into the current wave, prefer adjusting that existing change instead of creating a new change; extend the change's ACs and tasks to capture the added scope, and create a new change only when the remaining work is materially different or should be tracked separately
- when **Add spec to wave** admits a **feature** or otherwise shifts product semantics, plan **`product-owner`** on the admission delta and a fresh **`product-owner`** pass at the next **`Prepare wave`** for the full admit set (`docs/prompts/add-spec-to-wave.prompt.md`, `docs/prompts/prepare-wave.prompt.md`, `docs/contributing/agent-team-workflow.md`)
- planning should define how the wave will actually be orchestrated, not only what work belongs inside it
- planning should define whether any operating-memory signal should be captured as a memory candidate immediately rather than deferred to closure
- when a wave touches shared framework, prompt-surface, entrypoint, or hook files, planning should define the protected surfaces and require a short operator review pause on the file plan before execution starts
- incomplete changes carry forward into the next wave under the same `Spec ID`; create a new change-id only when the remaining work is materially different from the original change
- planning should not introduce speculative abstractions, generalization work, or configurability that is not justified by the request, acceptance criteria, or repository evidence

Required planning semantics:

- `change-id` values for tracked changes in scope
- machine-usable `change-id` values in the form `<id-prefix>-<kind> <slug>`, where `<id-prefix>` is the shared lifecycle token emitted by MCP `wf_new_*` tools or, when MCP is unavailable, by `wf lifecycle-id --kind <kind> --slug <slug>`: a 5-character lowercase base36 time-ordered prefix (6 characters after the distant overflow horizon) derived from the provisioned lifecycle policy in `docs/workflow-config.json` (`lifecycle_id_policy`) (kinds: bug, enh, change, doc, debt, ref, task, maint, ops, with `feat` retired for new changes and valid for existing ids; example: `1a2x8-bug runtime-retry`)
- machine-usable `wave-id` values that sort in time order and can serve as `docs/waves/<wave-id>/` folder names, using `<prefix> <slug>` from the MCP `wf_create_wave` tool (or, when MCP is unavailable, the CLI fallback `wf lifecycle-id --kind wave --slug <slug>`) — there is no `-wave` token in the emitted ID (example: `1a2yy routine-behavior-contract`)
- wave-0 baseline IDs in the form `00000 wave-zero-plans-and-specs` when init or migration captures pre-wave corpora
- generated `Title` values or summary slugs that describe the admitted change set for each wave
- lifecycle timestamp fields for each wave record: `Activated at` and `Completed at`
- wave objectives
- entry and exit criteria
- wave coordinator and decision rights
- participant roster and roles inside the wave
- admission rules for work entering the wave
- work allocation and dependency rules
- synchronization or reporting expectations during the wave
- escalation triggers and replanning triggers
- participating generic roles
- participating personas
- changes inside each wave, with optional tasks/subtasks inside specs when needed
- which changes are present inside each wave
- machine-usable `Spec ID` identifiers for admitted changes
- explicit status vocabulary for waves and admitted changes
- review checkpoints and their gating effect
- readiness-evaluation checkpoints and their gating effect
- assumption tracking and assumption status where shared assumptions matter
- serialization points
- review checkpoints
- handoff rules
- factor-review applicability for the wave and the factor-specific subagents or sub-review lanes that should participate, if any; factor docs should come from `docs/agents/factor-<nn>-<name>.md` and the dashboard should group them under `Category: factor`

Required orchestration outputs for each non-trivial wave:

- who is coordinating the wave
- whether the current planning pass created the wave, admitted a change into it, or removed a change from it
- which changes are admitted into the wave
- who owns each change or workstream
- which changes can run in parallel and which must wait
- what information participants must report during execution
- what conditions block, defer, move, retry, or supersede work
- how the coordinator decides that the wave is complete
- what incomplete changes carry forward into the next wave and what, if anything, should become a new change with explicit justification
- which anchors later agents should be able to read without guessing, including identifiers, owners, statuses, dependencies, and handoff state
- which lifecycle timestamps the wave artifact must preserve so later readers can distinguish activation, completion, and merge chronology
- what final summary title or slug should be produced for the wave folder once the admitted changes are known well enough to name the wave clearly
- whether the initial wave slug is only a provisional holding name and what readiness-time or activation-time review should rename it to before the wave is marked active
- which persona lanes and reviewer lanes the readiness gate is expected to evaluate before implementation starts — in ordinary review, when any admitted change has kind **`bug`** (or is a product defect fix), **`qa-reviewer` must be in that roster at minimum** unless a waiver is explicitly recorded (`docs/contributing/agent-team-workflow.md`, `docs/workflow-config.json` `review_policies.require_qa_reviewer_for_bug_fixes`)
- which **implementation builder lanes** the admitted change needs — explicitly record in the wave record whether the work is best served by the generic `implementer` or by a senior builder specialist (`software-engineer`, `frontend-developer`, `data-engineer`), and list the domain skills the implementation will require; this gives `Prepare wave` concrete inputs for lane selection instead of requiring reconstruction at readiness time. Select builder lanes from: code areas touched, detected project stack/archetype, acceptance criteria, and whether the change is primarily backend/API, UI/interaction, or data-contract/pipeline work
- which role/persona salience triggers affected the roster, if any
- whether factor review is active for this wave, whether it uses subagents or review lanes, and which factor-specific participants are relevant
- which protected surfaces require one write owner and which lanes must remain read-only

Guardrails:

- Do not force flat or shallow plans when the work is complex.
- Do not hide wave or persona reasoning only in chat output.
- Do not trim planning tasks, dependencies, risks, or review points to an arbitrary small count; include every item needed to make execution and review reliable.
- Do not leave a placeholder wave slug such as `pending-change-batch` in place once the admitted changes are clear enough to name the wave descriptively.
- Do not leave verification implicit for behavior-changing work; bug fixes should plan a reproducer or record why equivalent evidence is the best available substitute.
- Do not turn salience into generic urgency language. Use it only when it changes a decision, retrieval priority, handoff, or future behavior.
- **Planning-vs-implementation ambiguity:** when an active wave exists whose admitted change has not yet passed `Prepare wave`, and the operator makes a request that could be interpreted as either a planning action (update the spec scope or wave record) or an implementation action (edit an in-scope file now), the coordinator must surface the ambiguity explicitly before acting. State which interpretation is being applied and confirm with the operator before editing any file listed in the spec's in-scope list. The **Stage Gate (wave-admitted surfaces)** in `AGENTS.md` blocks in-scope file edits until `Prepare wave` passes; use this rule to catch the ambiguity before reaching that gate.
