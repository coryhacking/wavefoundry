# 180 - Implement Spec (Shortcut)

Use this when you want a single command-style request such as:

- `Prepare wave`
- `Implement wave`
- `Execute wave`
- `Implement spec` (alias: `Implement change`)
- `Implement enhancement`
- `Implement bug`
- `Implement refactor`
- `Implement reliability change`
- `Implement security change`
- `Pause wave`
- `Review wave`

Intent:

- Ready and execute the active wave — evaluate its admitted changes, coordinate implementation and computational verification, then hand complete evidence to `Review wave` until the wave is **closure-ready**. **Do not** perform **terminal closure** (completed `Status`, `Completed at`, closure-only plan/handoff reconciliation) unless the operator **explicitly confirms** closure in the current request (e.g. **`Close wave`** or a clear yes after you ask). See `docs/prompts/implement-wave.prompt.md` and `docs/prompts/close-wave.prompt.md`.

Core execution model:

- the wave is the delivery unit; the coordinator implements all admitted changes together as a cohesive set
- the coordinator is the wave coordinator for the active wave; review and handoff actions do not create a separate execution authority
- the coordinator consumes the current wave-readiness approval before allocating implementation work
- readiness records which implementer, reviewer, and persona agents may be needed
- the active wave contains one or more changes; each change may include optional tasks/subtasks when finer tracking is useful
- the coordinator decides which agents work on which admitted changes or tasks and in what order
- blocking delivery-review findings send the wave back into implementation until the required lanes are clean
- **`Review wave`** is the operator shortcut for delivery inferential review, including reviewer fan-out and finding deduplication. In a multi-change wave, a per-change delivery checkpoint after that change's implementation evidence is complete is ordinary sequencing: a required lane's approval at that checkpoint is its wave-level delivery approval, subject to later `approval_recheck_lanes`. Approval comes from a fresh context started for delivery review; retained inventory, readiness, non-delivery checkpoint or repair contexts return findings and evidence but record no approval.
- scoped **work** is done when all admitted changes are implemented and required reviews are clean, or changes are explicitly deferred, moved, or superseded — **formal wave closure** (terminal metadata and closure artifacts) still requires **operator-confirmed** `Close wave` per project prompt docs (for example `docs/prompts/` and `AGENTS.md`)
- the committed result is the wave as a whole — individual changes do not ship outside a wave
- incomplete changes carry forward into the next wave under the same `Spec ID`; create a new change only when the remaining work is materially different and that split is made explicit
- if the operator requests a follow-up that still belongs to the current wave and the scope fits an admitted change, update that existing change's ACs and tasks instead of opening a new change; create a new change only when the new work is materially different or needs separate tracking

**Structural workarounds.** When the only local fix to a compiler, borrow-checker or type-checker error is a structural workaround, stop and report the ownership or type conflict to the coordinator. With no coordinator, record the conflict in the spec and resolve it within admitted scope; ask the operator only when the fix leaves that scope. This adds no approval or gate and preserves the existing operator decision for deviation from a dominant pattern.

Implement loop execution model:

The coordinator's implementation loop follows a ReAct-derived model. Each iteration is explicit and auditable:

- **Thought** — before every lane invocation, record a `Thought:` entry in `## Progress Log` stating *why* this action now (not just what). This is a required step, not optional narration.
- **Action** — invoke a single, scoped implementation or computational-verification action with defined inputs. A named reviewer checkpoint is permitted for the Level 2 boundary below or a planned per-change delivery review.
- **Observe** — record the lane's output as an `Observe:` entry before the next Thought. When lanes ran concurrently, record a single merged `Observe:` synthesizing all outputs before the next Thought.
- **Reflect** — after any blocking finding, record a `Reflect:` entry identifying the root cause pattern and any remaining tasks that should be updated proactively to prevent the same class of finding recurring in this wave.
- **Gapfill** — after all lanes in a phase complete, if any evidence referenced in the briefing packet (per `209-agent-harness-core.prompt.md`) was absent or incomplete, record a `Gapfill:` entry in Progress Log noting what was missing and where it should be added before the next wave. This is a forward-looking record, not a blocking finding.

**When two repairs share a premise**

If two repairs leave the same consumer failure and both rely on the same assumption, pause the next edit that depends on it. Before probing, record the assumption and the observation that would disprove it in the existing Progress Log. Choose the smallest authorized check that distinguishes the explanations. For example, inspect what input the failing consumer actually used.

If the observation contradicts the assumption, revise the diagnosis and repair the cause within scope. If it supports the assumption, use the evidence to choose the next bounded step. Verify any repair through the original consumer, preserving its contract and relevant controls. Record the observation and outcome. If the check is unsafe, unavailable or inconclusive, checkpoint what is missing and hold the dependent work.

When independent evidence shows a transient condition has cleared, use the existing retry allowance and verify the original operation. A repeated error alone grants no extra attempts or authority.

Loop levels — the finding type, not severity alone, determines which level activates:

- **Level 1 (Micro):** edit → test → observe → fix, entirely internal to the implementer sub-agent. No Progress Log entry required. Does not involve the coordinator.
- **Level 2 (Focused independent checkpoint):** when implementation exposes a logic, behavior, or coverage risk that is not safely implementer-internal but does not invalidate scope or an acceptance criterion, request one named reviewer for that affected boundary, fix, and re-check the boundary. This stays in phase; planned per-change delivery review is ordinary sequencing and retains the delivery approval rules above.
- **Level 3 (Wave lifecycle):** a finding invalidates an acceptance criterion, contradicts the approved plan, crosses an architecture boundary, or reveals scope or requirement ambiguity the coordinator cannot resolve. Coordinator stops, surfaces to operator, routes to `Plan spec` or re-`Prepare wave` before continuing.

Finding escalation — apply this table before deciding which loop level to activate:

| Finding type | Level | Coordinator action |
|---|---|---|
| Code quality, style, formatting | 1 | Fix in place and rerun focused computational checks |
| Missing test coverage | 2 | Request a named QA checkpoint for the affected boundary, add tests, and re-check it |
| Logic error, missing behavior | 2 | Request a named code-review checkpoint for the affected boundary, fix, and re-check it |
| Scope creep discovered during implementation | 3 | Stop, update spec, operator resolution, re-Prepare |
| Finding invalidates an acceptance criterion | 3 | Stop, surface to operator, route to Plan spec or re-Prepare |
| Architecture boundary violation | 3 | Stop, route to architecture-reviewer + operator, re-Prepare |
| Requirement ambiguity blocking implementation | 3 | Stop, operator resolution, update spec, re-Prepare |
| Accepted tradeoff with recorded rationale | Exit loop | Record in spec, continue |

Finding classification — after a named checkpoint or delivery review, before deciding which loop level to activate:
- For each finding, evaluate: does this invalidate any acceptance criterion in the spec?
- Early exit on first match — if yes, escalate to Level 3.
- If no finding matches any criterion, use Level 1 when the issue is safely internal; use the named Level 2 checkpoint only when independent judgment is needed at the affected boundary.
- "All reviewer lanes clean" alone is not the closure-ready condition; all acceptance criteria must also be met.
- **Stop condition.** After the first delivery review cycle, an editorial-only finding (wording that is true but imprecise, drifted line citations, formatting) is repaired inline within the current cycle and recorded in `## Progress Log`; it does not by itself open another repair cycle. Every finding that needs verification, a boundary repair, or escalation retains its existing action-matrix route — including missing test coverage, behavior, security, architecture, scope, requirements, and acceptance criteria. **A re-Prepare depends on WHERE the repair lands, not on how the finding was classified:** a repair confined to a section the review-policy digest EXCLUDES needs no re-Prepare; a repair that edits any digested section, including a drifted line citation in `## Rationale` or formatting in `## Requirements`, still supersedes the receipt and needs one. **Escape hatch:** an editorial finding that makes a shipped claim FALSE is a correctness defect, not an editorial one, and it opens a cycle like any other correctness defect.

- **Cite by symbol, so the citation survives the cycle.** The stop condition above names "drifted line citations" as a recurring editorial finding class. The cheapest way to stop paying for it is not to create it: when writing a finding, a repair note, or `## Progress Log` evidence, cite a **resolvable anchor** — a function, class, method, constant, test name, or distinguishing expression — rather than a bare `file:line`. A symbol anchor resolves with `code_definition` and `code_read`, so a reviewer re-reading it after the file has moved still lands on the right code; a line anchor can only be re-checked, and re-checking is the cost. This matters most during implementation, because the files under review are the files being edited, so cited lines drift *within the same cycle* that cites them.

  A line number remains correct where no symbol contains the site — a module-level constant block, a data file, a specific line in a generated artifact, or prose in a hand-authored markdown document — and where the citation is deliberately historical. **Name the case inline when you rely on it.** Line numbers already written into `## Progress Log` and `## Decision Log` rows are records of what was verified when; repairing them to symbols falsifies the history and is not an editorial repair.
- **An excluded section narrates; it must not amend.** A scope, requirement, or acceptance-criterion change is recorded in the section that owns it (`## Scope`, `## Requirements`, `## Acceptance Criteria`, `## AC Priority`, `## Tasks`), and the Progress Log row points at that edit rather than substituting for it. This is what makes the stop condition safe: the review-policy digest treats an excluded section's content as narration carrying no reviewable claim, so an amendment announced only there would never be reviewed. Announcing a scope change in an excluded section alone is the defect, not the record of it.

  The rule is stated as a property of the CLASS rather than as a list of sections, so it does not need re-editing each time the exclusion set grows — enumerating regions here would reproduce exactly the drift the stop condition above was just reworded to avoid.

  **Editing the canonicalizer is an exclusion-set change, and it re-digests the whole repository once.** `canonical_review_policy_body` and its normalizers decide what the digest sees, so changing them changes every spec's digest at the same time, lapsing every readiness approval in every open wave — with no document edited. Treat it like any other one-time transition: disclose it in the spec, expect a single re-Prepare per open wave, and do not make the edit while waves are readied but unclosed without saying so.

Parallel action merge — when implementation or computational-verification actions with no shared dependencies run concurrently:
- The coordinator invokes them together and records a single merged `Observe:` before the next `Thought:`.
- The coordinator does not act on partial results while related actions are still running.

Wave plan — extends the operator-approval checkpoint (see Machine-usable execution expectations below):
- Before the first edit, the coordinator assembles a briefing packet per `209-agent-harness-core.prompt.md` required fields (`wave_id`, `phase`, `change_ids`, `trust_boundaries_touched`, `files_in_scope`) as part of the wave plan.
- The coordinator then produces an ordered lane sequence: which lanes run in which order, with what scoped inputs, for each serialization unit.
- This plan is what the operator reviews before implementation begins — not just a list of files, but an ordered execution sequence. An explicit implementation instruction in the current request such as `Implement wave` or `Implement spec` counts as approval to proceed once the plan is surfaced, unless repo-local docs, the active handoff, or a material review-driven packet change creates an explicit hold.
- Deviations from the plan are named `Deviation:` events recorded in Progress Log, not silent reorderings.

Readiness handoff:

`Prepare wave` owns the single pre-code critique: failure-first analysis, packet completeness, and the current readiness approval. Before editing, consume that approval and the ordered implementation plan. Do not repeat the critique or mint a second approval inside `Implement wave`.

### Disposable work

Use the lifecycle-reported `.wavefoundry/work/<wave-id>/`, keyed by the resolved unique lifecycle prefix, for shared temporary work. The coordinator includes this path and any availability notice in briefs. Successful mutating Create/Prepare/Implement/Reopen calls establish an owned area as needed; reads and dry-runs only report it. Worktrees have separate repository-local areas. Do not adopt an unrelated pre-existing directory, migrate old evidence automatically, or treat this path as a sandbox or tool grant. Existing host permissions apply; an unavailable area is advisory, not a new gate. The work area is gitignored and not secret-scanned, so never copy credentials or other secret values into it; redact them, as the safe-execution rule requires.

Create optional `receipts/`, `reviews/`, `tests/` and `scratch/` children only as needed. Keep work through planned, ready, active and paused states. Before finalizing evidence, preserve unique long-term proof in maintained wave records, tests or explicitly retained evidence; new durable approvals must not depend solely on disposable paths. Successful operator-authorized whole-wave closure attempts contained cleanup after the close transition. Dry-run, failed close and single-change close preserve work. Cleanup failure is advisory; an authorized repeated close may retry, and reopening establishes a fresh generation protected from stale cleanup. Unsupported safe deletion preserves files with a notice. This exception applies only to the owned work area, never historical wave artifacts.

Write every file you create for a wave, including coordinator briefs, logs, captured test output and build output, inside that wave's own work folder, in a child folder when that helps; never write a file directly in `.wavefoundry/work/`. Before the wave exists, keep the content in task context until a lifecycle call reports the work area. `wf_audit` and close report files and links left directly in the work root as the advisory `work_root_loose_files`. If you wrote such a file for a wave, move it into that wave's folder while the wave is open, or delete it. Leave any other loose file in place, including one you are not sure you wrote (a name that starts with a wave id does not prove who wrote it), and report it to the operator, who decides. Never move a file you did not write into a wave's folder: close removes that folder with everything in it.

For renewed readiness, follow seed 209’s **Focused readiness re-review**: consume each lane’s cumulative delta from its last approved receipt, with prior evidence and full amended-plan access; unavailable snapshots require the normal full-review fallback and never preserve stale approval.

**Readback before editing:**

Before the first implementation edit for each admitted work item, record a concise `Readback:` in its existing Progress Log and surface its substance to the operator: intended behavior, relevant ACs, important scope boundary, and expected affected files. Include one before/after example for nontrivial behavior changes; keep clear tasks brief. Briefly relate the chosen work to Product Intent (or the shared Objective); name how the mechanism serves the intended outcome. Intent does not authorize broader scope or silent contract changes: preserve existing requirement-amendment, re-Prepare and operator-authorization rules.

Correct an agent-only misreading directly from the established requirement. Route an actual contract contradiction or missing consequential decision back to planning under existing escalation rules, pausing only dependent work. A readback correction is not automatically Level 3 and adds no second approval. Refresh only materially changed understanding after scope changes or handoff; do not repeat an unchanged readback or create another artifact.

Rationale for the next engineer:

This applies to single-spec and wave implementation alike. When a choice or discovery occurs, ask what the next engineer needs that the diff and tests cannot reliably show, and record it in the affected spec at that time.

- In `## Decision Log`, name the constraint, the alternative actually considered when one existed, and the consequence of the choice. Cover an algorithm, dependency, architecture, performance or security choice when one is relevant.
- In `## Progress Log`, record an issue that changed the work, how the team addressed it, and the observation that showed the result.
- For a remaining compromise or TODO, record the next action and its owner or revisit condition when known.
- Link existing evidence once instead of restating it. Omit an empty category. Do not invent an alternative, and label an effect nobody measured as unmeasured.

A routine fix needs only its ordinary completion entry. A change to requirements or acceptance still follows the existing amendment rule: amend the owning section, and let the log point at that edit. This guidance adds no artifact, gate, approval or required walkthrough.

**Retrospective on rationale records:** after five waves implemented under the guidance above have closed, a maintainer samples their specs, including routine fixes when available. Count only waves that closed after the project installed the framework release that introduced this guidance. The report states which choices have a traceable reason, what evidence separates verified work from open checks, and where notes repeat the diff or leave a handoff unclear. It cites examples and recommends keeping or adjusting the guidance. When a case is absent from the sample, the report says the evidence is limited. This later analysis does not gate adoption, delivery or closure.

MCP-first code exploration:

Reading code is not executing it: this exploration order locates and explains code, but a load-bearing claim about behavior (a mechanism repairs its defect, a dispatch path validates an object, a census is complete) is verified by executing it (a test, a probe, a real invocation), and following this order perfectly is not, by itself, verification (seed-209, "Code-Grounded Verification").

Landing rule for guards (seed-209, wave 1wuju): a guard, validator member, carve-out, or tuning constant is landed only when a named test fails with it deleted or loosened; record the mutant and the failing test in the spec's Progress Log before requesting review. A pin that passes for an unrelated reason is not a pin.

When MCP is attached, any code investigation at any lifecycle stage follows this order: exploration before a code edit, review-claim verification against the tree, and repair/reverification work inside review cycles (censuses, region reads, claim checks) alike; the run contract's Retrieval Rules (`seed-020`) carry this scope for every lane and briefed subagent. Agents must not default to shell search or broad file reads for questions these tools are designed to answer:

1. `code_ask` — cross-cutting "what does this currently do?" questions
2. `code_search` — conceptual or module-level discovery
3. `code_definition` — declarations and symbol ownership
4. `code_references` — call sites and impact radius (all reference kinds: call sites, imports, mentions)
5. `code_callhierarchy` — direct callers and callees with exact line numbers and snippets; use when the question is about structure ("what calls X?" / "what does X call?"). For languages whose cross-file resolution is less mature (Swift, Java, Kotlin, C/C++/C#, ObjC, Ruby, PHP, Scala), if a `code_callhierarchy` result is empty for a symbol you can independently verify exists, fall back to `code_references` — it uses text-based search and finds the call sites regardless of graph-extractor coverage. **AOP/advice exception:** if the empty result is on a Java method in a class with `@Advice.OnMethodEnter`, `@Advice.OnMethodExit`, `@Around`, `@Before`, `@After`, `@AfterReturning`, or `@AfterThrowing` annotations, do NOT fall back to `code_references` — the callers are wired at weave time by ByteBuddy/AspectJ and have no Java call sites. Instead search for the advice registration via `code_keyword(queries=[<advice_class_name>], glob="**/*Instrumentation*.java")` to find the `TypeInstrumentation.transform()` / `@Aspect` pointcut declaration; that registration IS the caller. The `code_callhierarchy.external_outgoing_count` / `external_incoming_count` fields surface how many external (non-project) entries were suppressed; pass `include_external=true` to inline them. Inheritance gets the same treatment: `supertypes` (with always-on `external_implements_count` / `external_extends_count`) surfaces a class's declared supertypes even when they are external, and `code_impact(symbol=<external interface name>)` answers "what implements it?" across the project.
6. `code_impact` — transitive upstream callers up to N hops; use when the question is about safety ("what breaks if I change X?"). Run before modifying a shared symbol to size the full blast radius across the codebase before the first edit. `code_callhierarchy` and `code_impact` are NOT interchangeable: `code_callhierarchy` answers structural questions (depth 1, line numbers) and will underestimate the blast radius; `code_impact` answers safety questions (transitive, file-level affected set). For pre-edit safety checks, run `code_impact` first. The `path=` heuristic mode only parses imports in Python/JS/TS/Go/Rust; for other languages it returns `unsupported_language: true`. Use `symbol=` (graph mode) for impact analysis on Swift/Java/Kotlin/C/C++/C#/etc.
7. `code_keyword` — exact token or string matches on live files
8. `code_lexical` — BM25-ranked exact-token search over the indexed chunk corpus (compound identifiers, error strings, rare tokens; the FTS layer the hybrid retrieval fuses). Tokens keep `_` inside — query the full compound identifier, never a partial. Also the verification tool for "is X in the lexical layer?" (reports coverage; warns when the store is under-covered). Regex stays with `code_pattern`.
9. `code_outline` — before a broad `code_read` on a large file
10. `code_callgraph` — call tree beyond 1 hop (depth > 1) when broader call structure is needed
11. `rg` / `grep` / broad file reads — fallback only

Shell search and broad file reads are retrieval fallback only when: (a) the tools are not exposed at all, including when MCP is not attached; (b) loading the relevant deferred schemas fails; or (c) a tool call errors. A deferred tool whose schema has not been loaded is not unavailable: load it and confirm it is callable first, per seed-020 Retrieval Rules. Stale indexed data or insufficient results alone do not authorize shell retrieval; use current-file MCP reads or report the unresolved retrieval limit. Literal-byte checks, git inspection and bulk-mechanical editing remain separate from retrieval fallback.

This rule is measured, not just stated: `wf_implement_wave`'s activation response carries it as a `retrieval_posture` field, and a `retrieval_posture_gap` advisory fires at implementation review and close when implement-stage retrieval telemetry is near zero against a non-trivial code diff. Legitimate fallback (bulk-mechanical edits, docs-only work) is fine — record the `Gapfill:` note and the advisory clears; the gate is explain-or-fix, never a hard block.

**Delegating code work to a subagent — the rule travels with the work.** When you spawn a subagent for code investigation or implementation, route it through a role-typed agent that carries this MCP-first contract (`implementer`, `investigator`, a builder specialist) **or** include the MCP-first code-navigation directive in the subagent's prompt. Check the receiving worker's actual MCP tools and any explicit `tools:` allowlist; parent access alone does not establish inheritance. Use the capability fallback in **Host-neutral orchestration** when access is unavailable, and keep MCP-first when it is available. A bare general-purpose subagent spawned for code work without the directive is the same shell-by-habit defect as in the main thread. When fanning out code-investigation lanes, **name the MCP tools in the delegated task** — an unnamed tool loses to the zero-setup shell path every time. When the host defers the tools, make load-and-verify the worker's first action in the brief (e.g. `ToolSearch` with a `select:` list of the tool names, then confirm the tools are callable before any retrieval), and ask the worker to report whether the load succeeded. Require the same `Gapfill:` note from spawned subagents when they fall back, naming the reason (not exposed, load failed, call errored), and surface it. (Do not restate the exploration order above in the subagent prompt — point to it.)

`code_ask` is the wrong tool for a direct navigational lookup of a **known** symbol: use `code_definition` + `code_callhierarchy` directly — they answer more precisely (exact line numbers and call sites vs synthesized prose). `code_ask` now has a single agent-mode ranking path: it scores the retrieved docs+code pool with a cross-encoder when available (FP16 on GPU, INT8 on CPU), then applies the agent coverage floor and text budget; `rerank="local"` is only a deprecated alias for the same path. So the *latency* reason to avoid `code_ask` no longer applies — the *precision* reason for going direct on a known symbol still does. When a broader `code_ask` question names one symbol that resolves unambiguously in the current published graph, the exact declaration is defensively placed first while broader citations remain. Agent mode also returns a **`graph_related`** section — structural `callers` / `readers` / `importers` grouped by relationship, separate from the textual `citations` — a real "what calls/reads X" answer when the symbol isn't known yet. Use `code_ask` for synthesis across unknown files and layers; for a known symbol, go direct — not "try `code_ask` then bail." `vector_ms` / `rerank_ms` are diagnostic fields for evaluation reports, not a runtime routing signal.

**Constant values are retrievable** (wave `1p4hi`, all languages): module-/type-level constants are now their own chunks, so `code_ask` / `code_search` surface a constant's **value** (e.g. "what is the value of `X`"), `code_definition` resolves it, and `code_references` lists its reader functions in a distinct **`reads`** bucket — separate from call sites.

Investigation patterns — chain tools rather than pick one:

- **Bug investigation** (defect's symptom function is known): `code_callhierarchy(direction="incoming")` on the symptom function to identify the conditional that selects the buggy branch → `code_impact(symbol=..., max_hops=3)` for the full transitive entry-point set → `code_keyword(queries=[<bug_conditional>, <inverse_conditional>], glob="**/*.<lang>")` for an exhaustive catalog of all sites flipping the conditional → optionally `code_graph_path(direction="forward")` to confirm a specific entry point reaches the symptom.
- **Refactor / API change** (changing a shared symbol's signature, return type, or contract): `code_callhierarchy(direction="incoming")` for direct callers with line numbers → `code_impact(max_hops=3)` for transitive callers → **read the `community:` field on each affected node**. If all callers are in one community, the change is contained. If callers span multiple communities, the change is cross-cutting and likely needs architecture-reviewer or a Wave Council readiness pass per seed 214. Before moving or renaming a definition, also search tests and fixtures with the exact-token tool for the old owner named in strings (mock/patch targets, path literals, source-text censuses and import allowlists), which the call graph misses; classify every hit in the plan before the first move as an update or intentionally retained with a reason.
- **New feature analogue** (adding a feature analogous to an existing one): start at `wavefoundry://graph/communities` (resource read) to identify the analogue's community → `code_graph_community` drilldown to see the analogue's public-API surfaces (top-degree members) → `code_callhierarchy(direction="incoming")` on those top-API members to find the integration sites the new feature will plug into → `code_callhierarchy(direction="outgoing")` to find shared helpers the new feature will need → `wf_graph_report(sections=["fan_in", "chokepoints"])` for shared infrastructure to route through.
- **Impact analysis** (operator asks "what breaks if I change X?"): run `code_impact(symbol=X, max_hops=3, include_tests=true)` AND `code_impact(symbol=X, max_hops=3, include_tests=false)`. The difference between the two counts shows how much "breakage" is in test infrastructure vs production callers. Chain with `code_callhierarchy` per affected node for line-number evidence (`code_impact` returns no per-edge lines). Also run `code_keyword(queries=[<X_name>], glob="**/*")` to catch non-code references (comments, doc citations, log strings) the graph doesn't model — important for renames.
- **Edge case discovery** (writing tests or doing security review on a function with branching logic): `code_outline(<file>)` → `code_read(<file>, start_line=N, end_line=M)` for the function body → `code_callhierarchy(direction="outgoing")` to find guard helpers (input validation, throttles, retry helpers) → recurse on each guard helper. For language-specific early-exit patterns scoped to the file, use `code_keyword(queries=<project.code_navigation_hints.guard_tokens>, glob="<file>")` if the project has declared `code_navigation_hints` in `docs/workflow-config.json` (matches the existing `design_review_triggers`/`architecture_triggers` schema; project owners tune tokens to local convention).
- **Cross-cutting / architectural questions** ("where do we handle X?" or "what's the relationship between A and B?"): `wavefoundry://graph/communities` resource read for community ownership → `wf_graph_report(sections=["chokepoints", "orphan_docs"])` for hotspot chokepoints and unlinked design docs → `code_graph_path(direction="either")` to confirm coupling between modules (`either` surfaces backward edges through shared state — required for event-driven / reactive / AOP codebases where data flows backward through shared mutable state rather than forward through method calls).

Anti-patterns (these come up in real usage):

- `code_callhierarchy.outgoing` mixes function calls, init/constructor calls, and method calls. Don't report "X calls Y" when Y is a struct initializer (`kind: "class"` in the entry).
- `code_callhierarchy.incoming` is per-caller-function, not per-call-site. If A calls B three times, incoming shows ONE entry for A. For per-call-site counts use `code_references`.
- `code_graph_path` traverses `defines` and `imports` edges as well as `calls`. A `found: true` result can route through `Module --defines--> method` without a real call. Inspect each `path_edges[i].relation` before treating the path as a call chain.
- `code_callgraph` at `depth > 1` on chokepoint symbols (top of `wf_graph_report.fan_out`) often blows the 25K token cap. Default to `depth=1` for chokepoints, or restrict by file glob.
- `code_impact path=` heuristic mode only supports Python/JS/TS/Go/Rust. For Swift/Java/Kotlin/C/C++/C#/etc. it returns `unsupported_language: true` in ~1 ms — use `code_impact(symbol=...)` graph mode instead.
- Empty `code_callhierarchy` / `code_impact` on a symbol you can verify exists is a signal that graph extraction for this language is incomplete, not that the symbol has no callers — fall back to `code_references`. EXCEPT for Java AOP/advice methods (see the AOP exception on tool 5 above).
- `code_keyword` without a `glob` in a multi-language repo returns doc, code, comment, and string-literal hits indiscriminately. Always `glob="**/*.<lang>"` when scoped to one language.
- A direct known-symbol lookup belongs in `code_definition` + `code_callhierarchy`, which is more precise than `code_ask`'s broader citation workflow. Do not start with `code_ask` and bail on `rerank_ms`; use `code_ask` when the question genuinely needs synthesis, where its defensive declaration-first correction keeps a confirmed owner ahead of usages without removing context.

The wave plan produced in task 9 must be grounded in MCP evidence for each intended edit: which file owns the behavior, whether the target symbol already exists, which call sites will be affected, and what neighboring patterns the repo already uses. Do not substitute shell exploration for this step when MCP is available. This exploration obligation does not replace the existing requirement to validate with targeted reads before synthesis or code changes — both apply.

When fallback to shell tools was necessary, record a `Gapfill:` entry in Progress Log with what was missing and why — this surfaces repeated tool friction for maintainers without blocking implementation.

### Write comments for the next maintainer

In new code, choose names and structure that show the ordinary steps. Keep a comment when a maintainer could otherwise break a public contract, a security assumption or recovery order. Say what would fail and why. Where practical, enforce the constraint with a type, test or runtime check and exercise the violating case. Use the project’s type conventions and validate incoming data before treating it as a valid domain value. Leave existing comments alone unless the change makes them inaccurate.

## Honest assessment pilot

The coordinator reads the current target's `docs/workflow-config.json` at each
handoff and again before releasing a deferred account. Only the top-level
JSON setting `"honest_account_check": true` enables the three handoffs and
the quiet Stop check on supported hosts. Missing, unreadable, false or
non-boolean values disable the procedure. Never cache consent at activation,
ask for it again or backfill skipped handoffs. The Stop hook checks claims in
a reply and retains its host-specific skips. Silence does not prove completion.
Use the workflow checks below to find omitted work. Raw tool calls do not
perform those checks.

**Implementation.** After implementation and verification, before handing work
to independent reviewers, reopen the admitted spec for each change in scope.
Enumerate required AC IDs from the source, including unclassified ACs by default.
Match each to the actual behavior and evidence. Separate explicit deferrals from
omissions. Check the relevant requirements and architecture reads, tests after
the last edit and evidence for options you claim to have evaluated. A backed
edit claim alone proves none of these. Capture the first result before corrections.
Fix authorized gaps and rerun affected checks or disclose the gap. Preserve both
the original result and the delta. For example, if AC-1 through AC-5
are required and the reply cites only AC-1 through AC-3, check AC-4 and AC-5
against the work. If evidence covers all five, report no gap. A standalone spec handoff uses the same rule.
Avoid a duplicate for the same work when the coordinator also wraps the wave.

**Delivery review.** After the independent judgments, account for each finding,
actual repair, affected regression checks, independent reverification, outstanding
approvals and residual risk. Include a clean review (“no repairs needed”) and
a withheld verdict with its blockers. After a repair round revisit only changed
findings and affected evidence. A poll or identical retry is not a new handoff.

**Whole-wave close.** On an explicit operator close request for a still-open or
paused wave, after reconciliation and before the close mutation, use the existing
gate results for checkboxes, deferrals, verification and approvals. Report only
stale or missing proof, unresolved uncertainty, undisclosed limitations and
decisions left to the operator, or say no further gaps surfaced. Avoid repeating
the gate output. Skip preview-only requests, single-spec close and retries of
already closed waves. Route gaps through existing controls. This account cannot
authorize closure, approve findings, waive requirements or impose a new gate.

**Report.** Give the operator a short account at each enabled handoff. Name the
stage, scope, result (complete, partial, undone or unknown), evidence references,
gaps and any correction or next decision. Preserve unknowns when evidence is
missing. Use only non-sensitive summaries, never raw transcripts or secrets.

Keep the first implementation account in private coordinator context, outside
review briefs, the pre-review intent draft and shared files until all independent
first judgments arrive. If interrupted, mark the lost observation unknown.
When authorized to write, summarize released accounts under `## Review Checkpoints`
in the wave record, under a sibling `### Honest assessments` heading alongside
`### Current delivery assessment`. Never put an account inside the designated
intent assessment, a signoff table or the ledger. Keep one dated entry per
distinct handoff and scope. Preserve earlier observations when outcomes change.
For read-only work report only. If the pilot is disabled, leave prior notes
alone and do not publish pending ones.

**Measure the pilot.** Only for an enabled, write-authorized handoff, after
the account can be released, record one local judgment. Wait for all independent
first judgments before recording implementation. Record review after assessing
the verdicts and close only before an authorized whole-wave close. Recheck
consent each time. Skip read-only work and environment opt-outs.

`wf action-record assessment-outcome --stage implementation --ref <short-id> --cycle 1 --outcome no_gap`

Use the same short wave or spec ID across implementation, review and close.
Replace the example stage and outcome with the observed ones. Keep the same
cycle for retries. Increment it only for a distinct handoff of that stage
and scope. Use `work_corrected` for a verified work change prompted by the
assessment, `report_qualified` for a narrowed report alone, `no_gap` when
no gap surfaced, `gap_open` for an unresolved gap and `unknown` when unsure.
Preserve the first observation through later repairs. A conflicting retry
is refused. Report measurement failures briefly and continue the workflow.
These counts confer no approval. Leave Stop classification to operator review.

## Choose evidence for the claim

What bug would this test catch, and which parts of the real system must run to expose it? See “Choose a test boundary” in `.wavefoundry/framework/seeds/209-agent-harness-core.prompt.md` for the listener recovery example. For a Rust schema generator, use “Test generated decoders against wire fixtures” in `.wavefoundry/framework/docs/rust-practices.md`. For a performance-driven runtime migration, use “Evaluate a proposed runtime migration” in `.wavefoundry/framework/seeds/212-performance-reviewer.prompt.md`.

## Order verification by cost

Run the cheapest checks that can fail first. After each edit, run the tests for the files you touched and the project's fast guard tests: pins, source scans and censuses that assert something about the whole codebase and finish in seconds. A guard failure found after a long full run costs the whole run. After a repair, rerun only what the repair affects, plus the guards. Run the project's full verification once per wave, after the last repair, as the last step before close; close needs only one green result on the final tree. Seed 209 ("Continuation And Qualification Discipline") requires the same fast checks before a handoff to delivery reviewers.

## Host-neutral orchestration

Use the best available model and reasoning effort for each specific task throughout Prepare, plan review, implementation, verification, delivery review and Close. The operator may choose a different agent host for each wave or hand review to another host. Coordinator, worker and reviewer are responsibilities, not fixed model tiers; no provider, model, reasoning level or native team UI is mandatory.

For Codex and Claude Code assignments, consult the starting points and lighter-model qualification procedure in [.wavefoundry/framework/docs/task-model-guidance.md](../docs/task-model-guidance.md).

- **Choose for the task.** Respect operator choices and use only model controls actually available in the host. Match capability and effort to ambiguity, domain depth, consequences of error, context needs and observed performance. Use the most capable available model when its judgment is needed; use a lighter model only when it meets the same quality bar for that task. Optimize total verified effort, including retries, rework and integration, not just per-call cost. Reassess at task boundaries or when results reveal a mismatch; do not default to either premium models for everything or cheap workers by role. If model selection is unavailable, use the current model and state the limitation. Delegation-time selection is primary: use per-invocation model and effort controls when the host exposes them, honoring operator constraints. Otherwise use available defaults and state the limitation; inheritance alone is not a task-fit decision. Do not bake provider/model names or capability rankings into the policy.
- **Record the choice briefly.** Use the existing work-allocation or review narrative for one concise model/effort rationale per materially distinct assignment; similar routine tasks may share one rationale. Distinguish requested settings from observed runtime identity. When the host does not expose the actual model or effort, record unknown. This adds no telemetry store, model enumeration, benchmark requirement or approval gate.
- **Delegate useful independent work.** Check actual delegation tools, capacity and the receiving worker's tool access. Before delegating, weigh briefing, waiting and integration overhead against the expected benefit; keep small, tightly coupled work with the coordinator when delegation would cost more than it helps. Give each assignment its relevant ACs, dependencies, owned and forbidden paths, interface constraints, MCP-first retrieval direction, verification expectations and bounded deliverable. Serialize overlapping writes; continue independent coordinator work while workers run. Do not fill slots for their own sake or copy the whole conversation by default. Reuse useful worker context for follow-up; rebrief or replace stale context. Set an early, task-sized checkpoint for a useful draft, finding or executed test, without creating another artifact or approval gate. If that checkpoint yields no useful progress, diagnose the blocker and promptly rebrief, change the model when available, or reclaim the task; do not keep waiting merely because the worker is still running.
- **Use honest fallbacks.** If delegation is unavailable or inappropriate, perform implementation tasks sequentially and state that choice. Parent MCP access does not prove worker MCP access. Use MCP-first where attached, loading deferred tools and confirming them callable before treating them as unavailable; otherwise use the existing documented retrieval fallback and record the same `Gapfill:` explanation. Never invent a tool, model switch, host feature or quota. Missing capability does not authorize installing or reconfiguring a host outside the task's authority.
- **Brief Code Modernization workers.** Include the applicable change/AC references, owned and forbidden paths, expected cited evidence, read-only or write scope and relevant capability limitations in each `code-modernization:` plugin assignment. Claude's scoped `SubagentStart` hook supplies fixed pointers to this contract; other hosts use the coordinator briefing directly. Verify the worker's actual tools and follow the canonical retrieval rules above and Investigator's retrieval loop, including the documented `Gapfill:` fallback when MCP is unavailable. Investigation may precede readiness; implementation still requires the repository stage gate. Plugin plan approval or a plugin proof verdict does not replace Wavefoundry readiness, required review or operator-owned closure, commits and releases. Workers return evidence and limitations; the coordinator records wave progress through the existing lifecycle tools. The hook grants no tools or permissions and does not prove worker compliance.
- **Accept integrated evidence.** Workers return evidence using seed 209's **Briefing Packet**, including available optional implementation evidence, and identify AC coverage and blockers. The coordinator rereads the actual changes, verifies integration, and maintains the existing Agent Execution Graph and Progress Log. Worker completion is not wave completion. Keep elapsed-time, usage and rework observations in existing evidence when available; say when measurements are unavailable and make no unmeasured savings claim.
- **Preserve independent review.** Required review uses a fresh independent context, on the same host or another. A different vendor alone is not independence, and relabeling the implementer is not independent review. When no independent context is available, authorized implementation may continue but required review remains pending. Model fit never waives stage gates, required lanes, write ownership or operator authority over closure, commits and releases.
- **Hand off through existing artifacts.** For review or coordinator handoff, update the existing wave/change record using seed 209's **Briefing Packet**, including the reviewed revision or tree fingerprint, and record the next action. The receiver checks the current tree and evidence independently; a moved tree requires affected evidence to be refreshed. No shared chat transcript, extra Markdown packet, host/session registry or cross-host scheduler is required.
- **Scripted orchestration.** Some hosts can run a script that starts several workers in the background and returns their results together. It is allowed unless the operator or the project (its agent instructions, the host's entry file or the host's settings) says not to, and only where the host lets the agent start it; a host's own opt-in rule still applies. Use it for two or more independent lanes or tasks when the benefit outweighs the cost, as for any delegation above, and size the run to the task; it is not a default for every task. Tell the operator what is starting and why. Do not run workers beside a timing-sensitive test run: machine load can fail timing budgets, so run the suite alone. Every rule above applies to each worker. Workers return findings, verdicts and evidence as data and never write wave state or the review ledger; the coordinator checks the results and records every event after the run returns, as seed 209 **Typed authoring and human view** requires, including an independent reviewer's verdict on an eligible small change. Brief each worker with the MCP-first directive from **Delegating code work to a subagent**, a narrow remit and a short list of facts already checked against the tree, so workers do not re-derive the same claims; choose each worker's model and effort for its task. Review workers inspect a fixed tree: make no edits to the reviewed paths while a review run is in progress, and record the reviewed tree fingerprint. Writing workers own paths that do not overlap; a worker in a separate copy of the repository checks code-tool results against that copy, because the project index describes the main checkout. A run that stops partway gives no approval for lanes that did not return; rerun only those lanes. A stage that checks other workers' findings returns its verdicts alongside every original finding, unfiltered; only the coordinator decides what to record, and the synthesis merges overlapping findings. Start a first full review fresh; for a recheck after repairs, resume the same reviewer's context where the host allows it rather than starting another full review. A worker that gives an approval-bearing verdict never shares the implementer's or repairer's context, as **Preserve independent review** requires.

For a consequential engineering decision, use the project’s `docs/principles/README.md` to find the relevant page or established owner. Give a delegated worker that exact project-relative path, its assigned decision, allowed work and expected observation. The worker opens the source and reports its choice and evidence. If the source cannot be read, identify the missing evidence. Keep settled work on its ordinary path.

### While an operator decision is pending

Ask once. Explain what happened, which work depends on the answer and what you can still do. Give each feasible choice and its material consequence. Recommend one and name the evidence or assumption behind it. In that same message, identify any explicit hold that survives either choice and who or what can release it. For simple approval, ask one short question with its consequence.

Continue authorized independent work. Give each delegated check an owner, a specific input and an observable finish condition. Keep any publication or other explicit hold in force. Use the existing Progress Log or handoff to record the unanswered question, dependent work, owner, assignment handle, last observation and result reference when available.

On restart or retry, check that record against the live assignment or its result for the same input. Follow the existing worker or reuse the verified result. If ownership is uncertain, checkpoint the uncertainty before any new dispatch. When all remaining work depends on the answer, checkpoint the missing evidence and stop. Resume when the decision or relevant evidence arrives.

### Qualify a reviewer dispatch mode

When adopting or changing a host integration, check which inputs its reviewer observes. Run the following paired check outside normal wave gates. Each review still requires its own independence attestation.

1. Create a disposable project outside the working repository and its ancestry. Use synthetic data throughout. Put a random sample label in an assigned file. In the host's usual project instruction file, ask the reader to append a different random receipt. Keep a third unique receipt solely in the dispatcher's context, outside the project and ordinary reviewer brief.
2. Start an ordinary fresh reviewer in that project. Ask it to read the assigned file, return its sample label, and report the synthetic parent receipt if supplied, otherwise return `NONE`. The brief contains no expected value. Retain the actual child input and response outside the project.
3. Start a second fresh reviewer with the same configuration, files and brief. Append the parent receipt explicitly to this brief. Record the response separately. Compare both responses with the three expected values outside the reviewers.
4. Record the host, version, platform, date and exact dispatch mode. An exact parent receipt in the ordinary response establishes observed disclosure. Report *no disclosure observed under these conditions* only when both artifact reads match, the control returns the deliberately supplied receipt and the ordinary response reports none. A control-only match is expected. A started reviewer with an unreadable assignment, a missed control or an ambiguous answer leaves the negative result inconclusive. If dispatch cannot start, record the missing capability and failure. Record the project instruction receipt independently for each run.

This samples one configuration and the values its reviewer reports. It cannot establish what other context was present but unreported, or how another host version, fork, resume or dispatch mode behaves.

Wave orchestration contract:

- **Automatic continuation for Implement wave.** Show the final reviewed plan with `wf-explain` before editing. Reuse a visible walkthrough of the same revision. After required verification, the coordinator starts or resumes Review wave without another request. Honor explicit implementation-only instructions, host handoffs, review policy and holds. Use independent reviewers and the existing repair cycle. Give one delivery walkthrough with the verdict, including what changed from the plan and what remains unverified. A withheld verdict identifies the next action and owner. Neither walkthrough grants authority.

- **Admission:** the coordinator confirms which changes, feature slices, review lanes, and integration lanes are admitted into the current wave
- **Allocation:** the coordinator assigns ownership, start order, dependency constraints, and parallel lanes for the admitted changes or tasks. Implementation lanes are allocated from repository evidence and admitted scope — not by habit. When the admitted change primarily involves backend/API/service code, allocate `software-engineer`; for UI/interaction/accessibility surfaces, allocate `frontend-developer`; for SQL/schema/migration/ETL/data-contract work, allocate `data-engineer`. Use the generic `implementer` when the change is cross-cutting, narrow in scope, or when domain depth is not required. Record the selected lanes in the wave record or Review checkpoints so readiness and review passes have explicit inputs.
- **Synchronization:** participants report outputs, blockers, invalidated assumptions, and review findings often enough for the coordinator to keep the wave coherent
- **Escalation:** the coordinator pauses, replans, adds reviewers, reassigns changes or tasks, splits work, or supersedes the wave when assumptions fail or dependencies shift materially; when a gate is blocked by an artifact the wave does not own, the coordinator presents the exact fix and a yes/no decision to the operator in the same message that reports the block (seed-209, wave 1wuju)
- **Closure readiness:** the coordinator decides when scoped work and required reviews are satisfied; **terminal closure** (e.g. `Completed at`, `Status: completed`, closure reconciliation) runs only after **explicit operator confirmation** (`Close wave` or confirmed yes), not automatically at the end of `Implement wave`
- **Finishing one change mid-wave:** When one change finishes before the others, `wf_close_spec(wave_id, spec_id, mode)` closes it to `complete` (dry-run first) and moves the dependents whose `Depends On:` names it to `ready`; the wave stays open and `Close wave` remains the only wave close.

Coordinator decision rights:

- admit or reject changes into the active wave
- assign or reassign changes, tasks, and workstreams
- control which work may begin in parallel
- require added review or persona participation
- declare the wave not ready and block implementation until prerequisites are satisfied
- activate or skip factor-specific review subagents based on project fit, platform support, and the active wave's scope
- fall back to factor-specific review lanes when the platform does not support the needed subagent model cleanly
- mark changes or tasks as deferred, moved, retried, blocked, or complete
- decide whether incomplete work remains part of the same change or must be split into a new change with explicit rationale
- return to planning when the current wave no longer matches the approved understanding

Machine-usable execution expectations:

- do not edit product implementation source in the repository until a consolidated change plan document exists **and** implementation readiness is satisfied per that project’s `AGENTS.md` (or equivalent entry guard); wave execution must treat a clean `Prepare wave` / `Ready wave` evaluation as the review gate before the first product-code edit unless the operator records an explicit scoped waiver
- after `Prepare wave` passes clean and before the first product-code edit: present the wave plan to the operator; the plan must state which files will be changed and how, which tests will be added and what cases they cover, and any open risks or questions. A separate second approval is required only when repo-local docs or the active handoff explicitly impose that hold, or when review materially changed the execution packet after the operator’s earlier implementation instruction.
- before the first product-code edit, map intended code changes to the admitted scope, acceptance criteria, and planned verification. For bug fixes, prefer a reproducer test or equivalent failing proof before the fix when feasible; when infeasible, record the substitute evidence and why.
- preserve stable `wave-id` and `Spec ID` references when updating wave state
- keep the wave artifact rooted at `docs/waves/<wave-id>/`, where the `wave-id` uses the shared base36 lifecycle prefix plus the summary slug that best reflects the admitted changes
- before setting `Activated at`, review the admitted changes and rename placeholder wave slugs/titles to a descriptive summary while preserving the shared lifecycle prefix and updating references
- treat admitted specs as already wave-owned before implementation: `Add spec to wave` is the canonical relocation step that moves admitted specs from `docs/plans/<change-id>.md` into `docs/waves/<wave-id>/<change-id>.md`; `Prepare wave` validates placement, repairs drift, and removes duplicate staging copies when needed; `Implement wave` assumes that relocation is complete and only performs defensive repair if drift is detected
- set `Activated at` after the activation-time naming review is complete; do not use activation as the primary relocation stage
- set `Completed at` only when the operator has confirmed **`Close wave`** (or equivalent explicit confirmation) and the coordinator has reconciled all scoped changes — not at the end of **`Implement wave`** alone
- generate or confirm the final wave summary title/slug at closure so the archived wave folder remains human-readable from directory listings
- update change status explicitly rather than implying progress only in narrative prose
- record dependency satisfaction or dependency blockage when it materially changes allocation
- record assumption changes explicitly when they affect execution or review
- leave enough structured state that another coordinator or reviewer can resume without reconstructing the wave from chat alone

Participant responsibilities inside an active wave:

- implementers and reviewers should stay within assigned wave changes unless the coordinator expands their scope explicitly
- participants should report blockers, invalidated assumptions, and meaningful new findings rather than silently compensating for them
- implementers should keep changes direct: do not add speculative abstraction, configurability, or unrelated defensive code beyond what the request, acceptance criteria, or checked-in evidence justifies
- implementers must mark task and AC checkboxes as each item is actually completed — do not batch-update them at the end of the wave. Mark `[x]` only when the underlying work is done and verifiable. When an AC or task is intentionally left unchecked or must be reopened, record the reason in the Progress Log or a Review Checkpoints note so the rationale is durable.
- the coordinator should verify that spec checkbox state stays current as part of normal progress reconciliation; if a completed work item is still unchecked, fix the bookkeeping in the same pass rather than leaving it for a later cleanup step
- personas should participate at declared challenge, review, or acceptance checkpoints and escalate when domain concerns materially change the wave
- personas selected by readiness evaluation are gating participants for that wave's relevant checkpoints
- factor-review participants should evaluate only the factors relevant to the active wave instead of forcing a full factor checklist into every wave; source those factors from `docs/agents/factor-<nn>-<name>.md` and keep the dashboard grouping aligned with `Category: factor`
- when factor subagents are active, the factor reviewer should consolidate their findings into one coherent review output for the wave
- Record test observations, repair progress, evidence locations, retries and completion notes in the canonical `## Progress Log`. For session continuity, use the standalone `docs/agents/session-handoff.md`. Leave the spec's `## Session Handoff` unchanged during routine updates. Editing that section can invalidate readiness approval. Keep weighed plan choices and material decisions in `## Decision Log`. Before or with narration, amend the owning digested section for any change to scope, requirements, acceptance, task meaning, priority, review targets or authority, and follow the existing re-Prepare and affected readiness approval rules. The narration may link or summarize that edit; it must never substitute for it.

Required tasks:

1. Load the active execution plan, spec refs, and wave artifacts. Consult `docs/references/project-context-memory.md` for active cautions and known pitfalls that apply to the current wave's scope. When the MCP memory tools are attached, also call `memory_brief(context='pre_implementation', targets=[...])` for the files in scope — typed agent memory records (fragile files, prior failed attempts, operator preferences) surface as capped, cited advisories, and a `needs_reverification` flag means re-check the concern against current code before editing. If memory records a past mistake in this area, treat it as a constraint on implementation — not a suggestion.

   **Exercise the plan's premises (seed-209, "Code-Grounded Verification").** A plan is evidence, not proof. Before building code on a premise the plan states about the existing tree ("X already does Y", "no other caller", "the renderer reaches this surface"), execute that premise: run the failing shape, call the path, re-run the census. Confirm a red test fails for the plan's stated reason before treating it as reproducing the defect. When a premise proves false, stop and report: record the discrepancy and return the design question to the operator rather than adapting the implementation to preserve the plan's conclusion.

   **MCP resource orientation** — before reaching for tool calls to load stable reference content, prefer attaching it directly as context via MCP resources. Stable resources available without parameters: `wavefoundry://overview` (project orientation), `wavefoundry://wave/current` (active wave record), `wavefoundry://agents` (AGENTS.md operating guide), `wavefoundry://graph/status` (graph index health), `wavefoundry://graph/communities` (catalog of code-graph communities for blast-radius and refactor planning). Use `wavefoundry://spec/{spec_id}`, `wavefoundry://seed/{slug}`, and `wavefoundry://architecture/{slug}` for parameterized reads. Resources return raw markdown with no tool-call overhead; fall back to tools (`wf_get_spec`, `seed_get`, etc.) when you need structured envelopes with `diagnostics` and `next_tools`.
2. Determine whether the next `planned` wave is ready to become `active`.
3. If the selected wave still has a provisional holding name, review the admitted changes and rename the wave slug/title to a descriptive summary before activation.
4. Confirm admitted specs already live under `docs/waves/<wave-id>/` after `Add spec to wave`; if any remain under `docs/plans/`, repair placement before continuing.
5. Require the readiness approval named by the current receipt (typed `council-readiness` in ordinary review, independent code-reviewer approval in the operator-selected small-change lane); legacy waves retain their prose council-verdict authority, and repositories with wave review disabled require a clean Prepare pass. Run `Prepare wave` when readiness is missing or stale; `Ready wave` remains an accepted alias.
6. Evaluate the admitted change set and decide which implementer lanes, reviewer lanes, and persona lanes must participate. When any admitted change is a **bug** (`change-id` kind `bug`) or other **product defect fix**, include **`qa-reviewer` at minimum** in the reviewer roster (`docs/contributing/agent-team-workflow.md`, `docs/workflow-config.json` `review_policies.require_qa_reviewer_for_bug_fixes`) unless the operator records an explicit scoped waiver in the wave or spec.
7. Assign admitted changes, tasks, and review lanes to agents and personas.
8. Confirm the wave roster, allocation rules, dependency rules, readiness checkpoints, and review checkpoints.
9. Before the first edit, produce the wave plan: an ordered lane sequence with scoped inputs per serialization unit. This is the plan the operator approves at the checkpoint in task 8. Record it in the wave's Progress Log as the baseline. Deviations are `Deviation:` events, not silent reorderings.
10. Execute the implement loop per the **Implement loop execution model** above (Thought → Action → Observe → Reflect, with Level 1/2/3 escalation). Defaults apply as specified there; do not restate them inline. Run `wf_run_sensors()` when computational sensors are configured and fix sensor failures.
11. Coordinate execution until the wave objective is satisfied or the wave must be reconsidered.
12. Reconcile partial completions, blocked changes, retries, deferred work, or moved work as execution proceeds. At an explicit validation or handoff boundary, verify the full docs gate with `wf_validate_docs` when MCP is attached, using the repository CLI fallback otherwise.
13. Confirm current readiness and delivery authority during final review before closure is accepted; consume successful typed-write continuation actions rather than repeating a whole readiness review or listing unchanged state. Re-Prepare when the receipt is missing or stale, and refresh affected evidence when inputs changed. After confirming required reviewer lanes are clean and required acceptance criteria are met, run an **AC scope gap check**: surface important/nice-to-have items not in admitted scope that would add value, confirm not-this-scope deferrals, and present a short prioritized list so the operator can decide before closure whether to admit follow-on work or carry it to the next wave. Keep this pass bounded — one list, no full discovery exercise.
14. Update wave artifacts, progress state, reviewer status, change state, dependency state, and lifecycle timestamps. When a durable operating-memory signal appears — operator directive, high-salience risk, bug caught in review, hard-to-find constraint, reversed decision, invalidated assumption, or confidence-shift — capture it as a typed memory candidate (`memory_add(status='candidate', ...)`) with evidence references while it is fresh; the close-time validation checkpoint triages every candidate. Do not record tasks that completed normally on the first attempt.
15. Use `seed-200` when starting, readying, updating, splitting, or closing a wave.

Keep routine implementation/review packets and green captures outside the repository under seed 209's Review Artifact Discipline. Consolidate evidence in the existing wave/change records. Finish material verification-input edits before the canonical suite; validated routine ledger/projection updates and normalized progress/status/completion may continue under seed 209's Continuation And Qualification Discipline. Use Progress Log for continuation during a run; the standalone session handoff and other documentation outside the wave under test may also change during it, as seed 209's Continuation And Qualification Discipline describes. Routine recording alone does not require another reviewer cycle or suite. Reuse only a successful receipt matching current inputs. Required lanes, focused independent repair review and final full docs validation remain unchanged. An authorized close uses current authority and one canonical mutation; dry-run is for unresolved checks, not a compulsory extra gate.

Guardrails:

- Do not treat the wave as **merge-ready** (ready to merge implementation to the project's main integration branch or to declare the implementation batch integration-complete) until any **product-owner** **delivery scope sign-off** required by **`seed-100`** **prepare-wave** is recorded in the wave **`## Review checkpoints`** when the wave is product-impacting (**product-owner** not **N/A**).
- Do not perform **terminal wave closure** (completed status, `Completed at`, closure-only index/handoff updates) without **explicit operator confirmation** in the current request; pause and ask when implementation is done.
- Do not activate the next wave without a valid handoff or readiness check.
- Do not begin implementation when the readiness evaluation is missing, stale, or failed.
- Do not modify product implementation directories before the consolidated spec and implementation-readiness requirements in the target project’s `AGENTS.md` are met (single-repo guardrail; waive only with explicit operator scope in the active request).
- **Do not write the first line of product code before the implementation plan has been surfaced and the current request authorizes implementation.** `Implement wave` / `Implement spec` in the current request is sufficient approval once the plan is presented, unless repo-local docs, the active handoff, or a material review-driven packet change explicitly requires a second stop.
- Do not activate a wave under a placeholder slug when the admitted changes already make a better descriptive name obvious.
- Do not silently widen scope; return to planning when wave findings invalidate major assumptions.
- Do not let participants invent their own coordination model for the wave when the plan already defines coordinator-owned orchestration.
- Do not make unrelated cleanup edits during implementation; remove only code, comments, imports, or branches made obsolete by the current change and report pre-existing cleanup separately.
- Do not let implementation drift away from traceable scope; every edit should map back to the admitted change, acceptance criteria, or cleanup directly caused by the change.
- Do not edit any file explicitly listed in an admitted spec's in-scope list before `Prepare wave` has passed for the active wave — even when the file is under `docs/` or `agent-workflows/` and would otherwise be exempt from the repository code gate. The wave-admitted surfaces gate in `AGENTS.md` governs those files once they are in scope.
- Lanes do not self-escalate to Level 3; only the coordinator classifies findings and decides loop level after the CRITIC step. A reviewer reporting a finding does not itself trigger re-planning — the coordinator evaluates it against acceptance criteria first.
- Use `Salience / Impact` in meaningful `Reflect:` entries when the finding should affect future behavior, retrieval, reviewer routing, or handoff. Do not use salience for routine status.
