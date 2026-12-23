# Agent Guide — Wavefoundry

## Start Here

Read in this order at the start of every session:

1. `docs/references/project-overview.md` — project orientation, workflow, roles
2. `docs/references/codebase-map.md` — generated, graceful-scaling map of this project's own code (areas → key files/entry points → `code_*` drill-in); orient here before grep-thrashing
3. `docs/prompts/index.md` — shortcut phrase catalog (public command surface)
4. `docs/ARCHITECTURE.md` — architecture hub and child doc index
5. `docs/agents/session-handoff.md` — current session state (if work is in progress)

Before editing any repository code or framework seeds, read the **Stage Gate (repository code)** and **Framework Script Hygiene** sections below.

**Before working in an area of the codebase, consult that area's `AGENTS.md` if one is present** (vendor-neutral per-area context — local conventions, gotchas, intent). Orient first from `docs/references/codebase-map.md`, which routes you to the right area and names its repo-relative `AGENTS.md` path when one exists. There are no per-folder `CLAUDE.md` bridge files; the only `@import` is the root `CLAUDE.md` → `AGENTS.md` bridge.

## Codebase and documentation questions (auto-Investigate)

Operators do **not** need to say **Investigate** for questions about how this repository's **code** or **documentation** works.

You may call the `code_*` retrieval tools directly at any time. The question is whether a user's question also needs the Investigator workflow.

**Pre-flight question — ask this before responding to any user message:** *does answering this need an investigation of how code or documentation works: a how-or-why question about a mechanism, usually across files?* If yes, use the Investigator workflow below. If a direct lookup answers it (where something is defined, the value of one setting), call the `code_*` tools directly. Surface forms vary infinitely ("how does X work", "tell me about X", "walk me through X", "I want to understand X", "describe the Y flow"); intent does not. Apply the intent check on every message, not just messages that obviously match a phrase pattern.

When the answer is yes (the message is primarily about **understanding or explaining** how source code or project docs work — including architecture, behavior contracts, framework scripts, seeds, and `docs/` content) and is **not** a wave lifecycle shortcut from `docs/prompts/index.md` (**Plan spec**, **Implement wave**, **Close wave**, etc.), adopt the **Investigate** workflow:

Use the native Investigator subagent when the host supports delegation and permits it. Otherwise follow the role in session and record why. Keep direct lookups in the main session.

1. Read and follow `docs/agents/investigator.md` (question classification, retrieval loop, mechanism completeness, citations).
2. When MCP is available, use `code_ask(question)` for cross-cutting code questions and `docs_search` for documentation-heavy questions per Investigator's classification table.
3. Complete Pass 3 validation (`code_outline`, targeted `code_read`, `code_keyword` as needed) before synthesizing — do not answer from memory or from the `code_ask` `answer` field alone.
4. When MCP is unavailable, follow Investigator's **When MCP is Not Available** fallbacks in `docs/agents/investigator.md`.

**Examples — anchoring the boundary (these are examples, NOT a keyword list to match against; the rule is the pre-flight question above):**

| Example user question | Route to Investigator? | Reason |
| --- | --- | --- |
| "How does authentication work?" | Yes | Explicit how-question; answer comes from reading auth code. |
| "Tell me about the way authentication works" | Yes | Semantic intent = "how does it work"; surface form doesn't match keyword patterns but the answer still comes from reading auth code. |
| "Walk me through the request flow" | Yes | Code investigation; answer comes from reading routing/middleware code. |
| "I want to understand session management" | Yes | Code investigation; answer comes from reading session code. |
| "What's the structure of the API layer?" | Yes | Architecture question; answer comes from reading code + docs. |
| "Where is the rate limiter defined?" | No | Direct lookup; `code_definition` or `code_search` answers it. Use Investigator if the question becomes how the rate limiter works. |
| "Explain how config loading works" | Yes | Explanation question; answer comes from reading config code. |
| "Describe the data flow from request to response" | Yes | Flow question; answer comes from reading code. |
| "Rename `getUserId` to `resolveUserId`" | No | Operational; the agent does the rename, no code-understanding required to answer. |
| "Delete the old session config" | No | Operational. |
| "Run the test suite" | No | Operational. |
| "What's the value of `MAX_RETRIES` in this file?" | No | Trivial lookup; targeted read suffices, no investigation needed. |

**Retrieval-intent reminder:** calling `code_search`, `code_keyword`, `code_lexical`, `code_read`, `code_definition`, `code_outline`, `code_callhierarchy`, `code_references`, or `code_pattern` directly is always allowed. Apply the pre-flight question above to decide when to follow the Investigator workflow. **This applies to delegated work too:** when you spawn a subagent for code investigation or implementation, route it through a role-typed agent the host provides (`investigator` for investigation or `implementer` where available) or carry the MCP-first directive in its prompt — check the receiving worker's actual tools and allowlist rather than assuming inherited MCP access; follow seed 180's host-neutral orchestration fallback when unavailable and MCP-first when available, so a bare general-purpose subagent grepping by habit is the same defect; a worker on a host that defers MCP tools loads them and confirms they are callable before its first retrieval, and falls back only with a `Gapfill:` note naming why (seed 020 Retrieval Rules, seed 180); a deferred tool that has not been loaded is not unavailable (the exploration order lives in `seed-180`/`seed-211` — do not restate it).

Explicit shortcut **Investigate** remains available in `docs/prompts/index.md` when the operator wants to name the mode.

### Agent platform routing (all hosts)

**Every agent host** uses the same canonical workflow above (`docs/agents/investigator.md`). Operators never need to say **Investigate** for code or documentation Q&A.

| Tier | Who | What to read / use |
|------|-----|-------------------|
| **1 — Canonical** | All hosts (Cursor, Claude Code, Codex, Copilot, Windsurf, Junie, Air, Warp, Antigravity, …) | This section + `docs/agents/investigator.md`; Wavefoundry MCP when attached (`code_ask`, `docs_search`, …) |
| **2 — Thin pointer** | Each host's entry file (`CLAUDE.md`, `.cursor/rules/project-context.mdc`, `.junie/guidelines.md`, `.github/copilot-instructions.md`, `WARP.md`, …) | One guardrail bullet pointing at tier 1 — no duplicated workflow text |
| **3 — Host native** | Only when the host supports that affordance | Extra routing (rules, subagents, skills) — **enhances** tier 1; does not replace it |

**Native surfaces** (install Investigator in Phase 2 and render supported wrappers for enabled hosts; see `docs/agents/platform-mapping.md`):

| Host | Native surface | MCP registration |
|------|------------------|------------------|
| Cursor | `.cursor/rules/auto-investigate.mdc` | `.cursor/mcp.json` |
| Claude Code | `.claude/agents/investigator.md` | `.mcp.json` (repo root) |
| Codex | `.codex/skills/wf-investigate/SKILL.md` | `.codex/config.toml` (project-local, committed) |
| Copilot / Windsurf / Junie / Air / Warp | Tier 1 + tier 2 only | Per `docs/prompts/install-wavefoundry.prompt.md` Step 2 (stdio entry or provider UI) |

**Skills (`wf-` namespace):** every Wavefoundry skill renders from one registry (`render_agent_surfaces.render_skills`) as standard `SKILL.md` into each active skill host (`.codex/skills/<name>/`, `.claude/skills/<name>/`, `.agents/skills/<name>/`). Names are `wf-` kebab-case, so typing `/wf` filters a host's command list to the family. Workflow bodies are thin pointers to the backing `docs/prompts/*.prompt.md`; the workflow content never lives in the skill. The review, implementation and multi-lane skills (`wf-council`, `wf-prepare-wave`, `wf-implement-wave`, `wf-review-wave`, `wf-code-cleanup`, `wf-techdocs`, `wf-evaluate-decision`, `wf-envision`, `wf-plan-spec`) also carry one line calling for scripted orchestration of two or more independent lanes or tasks unless the operator or the project says not to; it points to the **Scripted orchestration** bullet in seed 180, and only the Claude host's copy names that host's Workflow tool. Tool-only `wf-stats` calls `wf_stats` and supplies result-formatting guidance without a backing prompt or independent counting. On the Claude host the operator-owned `wf-close-wave`, `wf-close-spec`, `wf-package` and `wf-upgrade` are manual-only (`disable-model-invocation: true`). Ungated skills include the lifecycle set `wf-plan-spec`, `wf-prepare-wave`, `wf-implement-wave`, `wf-review-wave`, `wf-close-wave`, `wf-close-spec`, `wf-review-plan`, `wf-evaluate-decision`, `wf-memory-review` and `wf-pause-wave`, plus `wf-council` (Wave Council, Archetype Council and Red-team review), `wf-upgrade`, `wf-stats` and `wf-explain` (plan and delivery walkthroughs). `wf-review-plan` is the only plan-review skill; **Interrogate this plan** and **Stress-test this plan** remain natural-language aliases, while **Review wave** / `wf-review-wave` stays the distinct delivery-review lifecycle path. Doc-gated skills render when the corresponding document exists. `wf-investigate` requires `docs/agents/investigator.md`. `wf-contract` requires `docs/prompts/author-behavior-contract.prompt.md`, which a full render installs if missing. The other prompt-dependent skills are `wf-package` (packaging, normally in the framework source repo), `wf-code-cleanup` (recommend-only maintainability review), `wf-plan-arc` (outcome and continuation planning), `wf-techdocs` (Refresh TechDocs) and `wf-envision` (Envision project). For `wf-techdocs` and `wf-envision`, seed 100 authors missing prompts at `docs/prompts/refresh-techdocs.prompt.md` and `docs/prompts/envision-project.prompt.md` before the next render. For an existing Envision prompt, seed 160 governs changed-seed179 reconciliation. Setup and rendering alone do not merge its prose.

## Purpose

Wavefoundry is the agent harness repository. It owns the Wave Framework and the local MCP server that delivers the harness to AI coding agents: feedforward seed prompts that guide correct behavior at every lifecycle step, and feedback sensors — computational sensors and inferential reviewer lanes — that verify what was actually done.

It owns the canonical framework source and provides local tooling for framework-aware work across target repositories. The MCP tool surface covers semantic search, cited codebase Q&A, wave inspection, change creation, and framework operations (lint, garden, audit, index health/build, sync surfaces).

Each target repository still owns its rendered local operating surface: `AGENTS.md`, `docs/prompts/`, `docs/agents/`, `docs/waves/`, `docs/plans/`, project behavior contracts, architecture docs, and workflow config.

The goal is not to hide the framework inside MCP. The goal is to make the canonical framework installable, upgradable, searchable, auditable, and operable while preserving explicit project-local instructions that agents can read without secret context.

## Product Boundary

This project is a framework and tooling repository, not a target product repository.

Wavefoundry should work against any explicitly configured target repository with Wave Framework state. Target examples in docs and tests must stay generic unless a fixture intentionally names a sample repository.

## Self-Hosting Boundary

Wavefoundry uses the Wave Framework to develop the Wave Framework.

This is intentional bootstrapping, not a source-of-truth collapse:

- `.wavefoundry/framework/` is the canonical framework product source: seed prompts, reference material, scripts, renderers, validators, packaging logic, and upgrade logic.
- `docs/` is Wavefoundry's self-hosted project operating surface: plans, waves, local prompt surfaces, agent roles, handoff, memory records, MCP design docs, and project-specific decision records.
- Changes to framework behavior should be planned, reviewed, and closed through Wavefoundry's local `docs/` wave process.
- When `.wavefoundry/framework/seeds/` conflicts with rendered local prompt surfaces under `docs/prompts/`, treat `.wavefoundry/framework/seeds/` as source of truth for framework behavior.
- When project-specific process policy under `docs/` conflicts with generic framework defaults, treat the project-specific `docs/` policy as the local operating rule for Wavefoundry, then decide whether the framework default should be changed through an explicit wave.
- Install and upgrade tools should support a self-hosting mode where Wavefoundry is both the framework source repository and a target repository consuming rendered framework surfaces.
- Do not edit generated self-hosted surfaces as a substitute for fixing canonical framework seeds. If a rendered file is wrong because a seed is wrong, update the seed and regenerate or document the drift.

## Shortcut Phrases

Public Wave Framework commands for Wavefoundry's self-hosted surface. Full details in `docs/prompts/index.md`.


| Phrase | Purpose | Doc |
| --------------------------------- | ----------------------------------------------- | -------------------------------------------------------------------------- |
| **Init Wavefoundry** | Initialize Wave Framework in a target repo | `docs/prompts/install-wavefoundry.prompt.md` |
| **Start dashboard** | Start the local repository dashboard | `docs/prompts/start-dashboard.prompt.md` |
| **Stop dashboard** | Stop the local repository dashboard | `docs/prompts/stop-dashboard.prompt.md` |
| **Restart dashboard** | Restart the local repository dashboard | `docs/prompts/restart-dashboard.prompt.md` |
| **Upgrade Wavefoundry** | Upgrade Wave Framework in a target repo | `docs/prompts/upgrade-wavefoundry.prompt.md` |
| **Envision project** | Define an ambitious product vision and an adaptable roadmap through useful technical and nontechnical advances; reviews are advisory | `docs/prompts/envision-project.prompt.md` |
| **Plan arc** | Plan or resume a bounded outcome in one concise arc record linked to waves; alias Plan initiative; no new approval gate | `docs/prompts/plan-arc.prompt.md` |
| **Plan spec** / **Plan change** | Author a consolidated spec | `docs/prompts/plan-spec.prompt.md` |
| **Create wave** | Create a wave record | `docs/prompts/create-wave.prompt.md` |
| **Add spec to wave** / **Add change to wave** | Admit a spec into a named wave | `docs/prompts/add-spec-to-wave.prompt.md` |
| **Remove spec from wave** / **Remove change from wave** | Remove an admitted change | `docs/prompts/remove-spec-from-wave.prompt.md` |
| **Prepare wave** / **Ready wave** | Confirm readiness before implementation | `docs/prompts/prepare-wave.prompt.md` |
| **Implement wave** | Coordinator-managed multi-change implementation | `docs/prompts/implement-wave.prompt.md` |
| **Implement spec** / **Implement change** | Single-change docs-first implementation | `docs/prompts/implement-spec.prompt.md` |
| **Pause wave** | Park session state in handoff artifact | `docs/prompts/pause-wave.prompt.md` |
| **Review wave** | Run required review lanes | `docs/prompts/review-wave.prompt.md` |
| **Author behavior contract** | Write or update a behavior contract using the implementation and its tests | `docs/prompts/author-behavior-contract.prompt.md` |
| **Explain** | Walk through a plan or delivery with `wf-explain` | `docs/prompts/explain.prompt.md` |
| **Review memories** / **Memory review** | Review and apply eligible memory consolidation, archival, and purge | `docs/prompts/memory-review.prompt.md` |
| **Refresh TechDocs** / **Author TechDocs** | Generate the missing-only Backstage catalog and TechDocs baseline (MCP: `wf_techdocs_baseline(mode='run')`; CLI: `wf techdocs-baseline`), then author the published pages with the technical-writer-coordinated collaboration; an explicit read-only request selects the review-only branch, which runs `wf_techdocs_audit` (CLI: `wf techdocs-audit`) and returns findings and proposed edits without writing | `docs/prompts/refresh-techdocs.prompt.md` |
| **Close wave** | Close and archive the wave | `docs/prompts/close-wave.prompt.md` |
| **Close spec** / **Close change** | Close one admitted change inside the open wave (`wf_close_spec`); optional, after Review wave | `docs/prompts/close-spec.prompt.md` |
| **Review plan** / **Interrogate this plan** / **Stress-test this plan** | Optionally stress-test a spec, or current-wave fallback, before or after admission and before implementation; no signoff or gate | `docs/prompts/review-plan.prompt.md` |
| **Evaluate decision** | Structured decision evaluation for ADR-shaped choices | `docs/prompts/evaluate-decision.prompt.md` |
| **Migrate journals** | One-time retirement of remaining journal files into the memory system | `.wavefoundry/framework/seeds/210-migrate-journals.prompt.md` |
| **Archetype review** / **Archetype council** | Optional stance-based review applied to plans, design docs, code, prose, decision narratives, naming, AC formulation | `docs/prompts/archetype-council.prompt.md` |
| **Red-team review** / **Red team this** | Standalone single-stance adversarial pass on one artifact; records no signoffs, satisfies no gate | `docs/prompts/red-team-review.prompt.md` |
| **Package Wavefoundry** | Build framework zip distribution | `docs/prompts/package-wavefoundry.prompt.md` |
| **Migrate to Wavefoundry** | Migrate a target repo from legacy layout | `.wavefoundry/framework/seeds/250-migrate-existing-wave-project.prompt.md` |


Legacy aliases: `Init wave framework`, `Init wave context`, `Upgrade wave framework`, `Upgrade wave context`, `Package wave framework`, `Package wave context` — identical behavior; accept from operators and older docs.

## Implementation Principles

**Writing:** For newly authored or substantially revised prose, read `.wavefoundry/framework/docs/writing-guide.md` at the point of work. Lead replies and progress reports with the answer, result or next action. Preserve meaning and machine contracts; explicit user format and project writing policy take precedence. Surface consequential conflicts.

Behavioral rules for all agents working in this repository. Apply these before writing any code or docs.

1. **Ask when intent is unclear.** When the request, code and docs leave intent, architecture or requirements unclear, ask before building on a guess. State any assumption you proceed on.
2. **Simplest solution first.** Always implement the simplest thing that could work. Do not add abstractions or flexibility that weren't explicitly requested.
3. **Don't touch unrelated code.** If a file or function is not directly part of the current task, do not modify it, even if you think it could be improved.
4. **Flag uncertainty explicitly.** If you are not confident about an approach or technical detail, say so before proceeding. Confidence without certainty causes more damage than admitting a gap.

When a consequential engineering choice is still open, consult the project’s [engineering principles by situation](docs/principles/README.md). Follow the relevant source and record the choice and observed result when it changes the work. Routine work can proceed directly.

## Stage Gate (repository code)

Applies to all repository code: framework scripts, seed prompts, test files, build manifests, and any checked-in code or config that affects shipped or verified behavior.

**Before the first code edit in a given effort, all three of the following must be true:**

1. A consolidated spec exists at `docs/plans/<change-id>.md` or `docs/waves/<wave-id>/<change-id>.md`.
2. The change is admitted into a wave via **Create wave** / **Add spec to wave**.
3. The wave is **readied** — a successful **Prepare wave** / **Ready wave** pass with the approval required by its current policy. Ordinary review requires `council-readiness`. The operator-selected small-change lane requires an independent code reviewer at readiness and delivery while the change remains eligible. On declared waves, missing typed readiness returns an error until the approval is recorded; the `ready_for_council_review` intermediate status is legacy-wave compatibility only. After recording the review, call `wf_prepare_wave` again (`mode='ready'` to ready-without-opening, or `mode='create'` to prepare-and-open).

If any step is missing, stop and route back to **Plan spec**, **Create wave**, **Add spec to wave**, or **Prepare wave**.

**READY vs OPEN:** readiness (plan → admit → ready) does **not** take the single-OPEN slot — any number of waves may be readied in parallel. Only **one** wave may be OPEN (`active`/`implementing`) at a time; that guard fires at the **activation** step (`Implement wave` / `wf_reopen_wave` / `wf_prepare_wave(mode='create')`). Readying other waves never displaces the currently OPEN wave.

**Out of scope for this gate:**

- Documentation-only edits under `docs/` with no behavioral impact
- Prompt/framework docs edits that don't change repository code
- Operator-approved explicit waivers for a named scope (record in spec or `docs/agents/session-handoff.md`)

## Implementation Guard (product code)

No product implementation source exists in this repository yet. When `src/wavefoundry/` or other implementation directories appear, add a full Implementation guard section at that time requiring a consolidated spec and clean **Prepare wave** before the first edit to those paths.

## Framework Script Hygiene

**Framework edit gate.** Before broad framework-maintenance edits under `.wavefoundry/framework/`, call `wf_open_gate(gate="framework_edit_allowed")`, and call `wf_close_gate(gate="framework_edit_allowed")` when they are done. CLI fallback: `wf gate open framework_edit_allowed` and `wf gate close framework_edit_allowed`. Seed edits use `seed_edit_allowed` the same way (see **Seed prompts** under Cleanup and Destructive Operations).

Run the framework tests:

```bash
python3 .wavefoundry/framework/scripts/run_tests.py
```

**Bytecode cache.** Ordinary framework processes keep Python bytecode in the project cache `.wavefoundry/cache/pycache/`, never in `__pycache__` beside the framework sources. For externally configured direct invocations, unset `PYTHONPYCACHEPREFIX` at launch: configuration and the disabling switch cannot undo imports already executed during interpreter startup. A stray `__pycache__` under `.wavefoundry/framework/` is a defect to report, not routine cleanup. Cache detail: `docs/contributing/build-and-verification.md` **Framework Script Hygiene**.

During routine `docs/` edits, the post-edit hook automatically runs incremental changed-set lint via `docs_lint.py --changed`; MCP documentation-writing tools report the same advisory result. Use that fast feedback while editing rather than manually running full lint after every change. At an explicit validation or handoff boundary, agents with MCP must run full **`wf_validate_docs`** (and fix failures); use **`wf_garden_docs`** when metadata timestamps need refresh. Manual CLI fallback: POSIX `**./.wavefoundry/bin/wf docs-lint**`; native Windows `**.\\.wavefoundry\\bin\\wf.cmd docs-lint**`.

Or: `python3 -B -m unittest discover -s .wavefoundry/framework/scripts/tests`

## Spec Tracking (Real-Time)

Mark task and AC checkboxes `[x]` as each item completes; update the spec status in the spec and `wave.md` immediately — not at wave end.

Three checkbox states are canonical: `[ ]` (unmet, in scope), `[x]` (done, evidence exists), and `[~]` (**intentionally not met** — requirement reconsidered, removed by operator direction, or genuinely narrowed by scope-discovery during implementation). Every `[~]` AC at required priority must carry an inline status note explaining the rationale; silent `[~]` is a docs-lint error. At `wf_close_wave` every AC and task must be `[x]` or `[~]` (the hard close-time gate); silent `[ ]` blocks close. See `.wavefoundry/framework/seeds/170-plan-spec.prompt.md` *"AC and task checkbox states — the `[~]` marker"* for the canonical convention.

## Git commits (operator-owned)

Agents must **not** run `git commit` unless the operator explicitly instructs them to finalize that commit in the **current** request after reviewing the diff. Present or confirm the exact scope first. Approval to implement does not authorize a commit. By default, hand off a suggested commit message and diff for the operator to commit locally.

This applies to all changes: framework source edits, self-hosted docs changes, platform surface renders, and packaging builds. See `docs/contributing/build-and-verification.md` **Git commits** for the full policy.

**Commit message style:** Do not mention Claude Code, Claude, or any AI tool in commit message subject lines or bodies. The `Co-Authored-By` trailer is also prohibited — omit it entirely.

## Wave Close (Operator-Owned)

Agents must **not** call `wf_close_wave(mode="create")` (or `mode="apply"`) unless the operator explicitly instructs them to close the wave in the **current** request. Passing a dry-run is always safe and encouraged; writing the closed status is not.

Do **not** infer close approval from adjacent actions such as "remove the dead code", "fix the tests", "run the review", or "implement wave". Those phrases authorize the named task only. The operator must say something like "close the wave", "go ahead and close it", or "yes" after you have explicitly asked for closure confirmation.

`wf_close_wave` dry-run (`mode="dry_run"`) does not require operator approval and may be used freely to validate readiness.

**Framework test receipt at close:** close verifies the existing `.wavefoundry/framework/test-cache.json` receipt written by `run_tests.py` — it requires `result == "ok"` with an `inputs_hash` matching the current framework tree, and reports a missing, red, stale, or unreadable receipt as `framework_test_receipt_not_proven` rather than assuming green. It runs no suite and spawns no subprocess; record a fresh receipt with `python3 .wavefoundry/framework/scripts/run_tests.py`. Run the suite LAST before close: any edit under `.wavefoundry/framework/` invalidates the receipt. Receipt scope and the packaged-framework no-op: `docs/contributing/build-and-verification.md` **Close gate: the framework test receipt**.

## Core Principles

- Local-only by default: no network dependency, no remote indexing, no hosted service requirement.
- Project-visible contracts: generated project-local files remain the operating contract for agents.
- Canonical source in one place: seed prompts, renderers, lifecycle rules, validators, and upgrade logic live here.
- MCP as capability, not identity: the MCP server is one Wavefoundry interface.
- Typed tools over arbitrary shell: MCP tools should expose structured operations rather than raw command execution.
- Read-first mutation model: tools should inspect, validate, and propose patches before writing where practical.
- Reusable target model: every tool should accept a target repository root or use configured allowed roots.
- Drift detection is a first-class feature: Wavefoundry should compare canonical framework state with project-local rendered surfaces.

## MCP Server

**Setup on a new machine or after a pull**

- A new laptop may lack dependencies or models for an already initialized project. Check readiness first with the repository launcher and `setup --check --json`. If ready, reuse the installation and refresh only stale indexes. For missing dependencies or models, run normal setup when authorized. Do not repeat project initialization.
- For a pending upgrade, use only its recorded continuation and retain the original archive. For a setup-owned handoff, stop the specified hosts and run the exact continuation in an external terminal with explicit host confirmation. Never retry while a worker is active or its status is unknown.
- For ordinary setup, use the printed repository command. From the root use `./.wavefoundry/bin/wf setup` (POSIX) or `.\.wavefoundry\bin\wf.cmd setup` (native Windows PowerShell). Preserve all arguments, including `--root`, `--full`, `--background-code` or `--background-docs`, `--install-host` and bundle paths.
- For a blocked write, report the operation and sanitized path if available. Request network access only for connectivity failures. Resolve TLS errors, invalid archives, damaged models, missing temporary directories, full disks and busy locks separately.
    - **CoreML save failure.** Setup can reuse verified read-only models even when CoreML cannot save a compiled copy. Sandbox restrictions or permissions may explain a failed save. Report a denial only when the error confirms it. Keep the cached files.
    - **Automatic recovery.** This applies only to incremental setup in default `auto` mode with an exact match to the published `<model>@full@<fingerprint>`. The probe allows one retry. It can repair a missing temporary directory or retry a failed save in a private directory. Even with writable private storage or `$TMPDIR`, CoreML may still need access to a separate macOS working directory. If a save and working-directory creation both fail in either order, or both saves fail, setup can use verified full-precision CPU execution. CPU indexing may be slower. Disk exhaustion, an invalid model or an unrelated retry failure still blocks this fallback. If neither path works, setup refuses the update and leaves the previous index stale.
    - **After refusal**, check for active writers with `index_build_status()` when available. Let any background refresh finish and verify freshness with `index_health()`. If still stale and all writers are idle, seek approval to retry with narrowly scoped write access or outside the sandbox. Keep the same command, root and options.
- If the host supports escalation, ask for operator permission for the specific write or network access needed. Retry the same command once only after approval. If escalation is unavailable or declined, give the operator the exact command for an external terminal outside the sandbox. Never change sandbox policy or grant access automatically.
- For offline models, keep the verified matching model ZIP or combined release ZIP intact and use `--model-bundle PATH` with authorized setup. Installing missing models still needs a writable destination. The ZIP supplies no Python dependencies.
- After setup succeeds, run `setup --check --json` through the same launcher, retaining only `--root` and its value if supplied. Report any remaining action. Once MCP is configured, restart the host and verify readiness and freshness with `index_health()`. Verify background work separately.

Pass `--root <path>` to target a different repository. Use `--background-code` only when you intentionally want docs/graph ready first while code embeddings continue in a detached background pass; use `--background-docs` for the inverse code-first tradeoff. Code indexing defaults to source files only and skips tests/generated platform hooks; add `--include-tests` or `--include-generated` when those are useful.

Setup details: `docs/contributing/build-and-verification.md` **Onboarding**.

The project-local index at `.wavefoundry/index/` (gitignored) is the **only** semantic index. Use `index_health()` to check whether a layer is ready and inspect `data.background_monitors`, `index_build_status(layer?)` to poll background refreshes, and `index_build(content=..., mode=...)` when you need a deterministic update or rebuild. **To check whether a build is currently running, read the `lock` object on `index_build_status` (the `held` boolean) — do NOT read `.wavefoundry/index/index-build.lock` directly.** That lock file persists **by design** as a crash-safe last-owner record and is reclaimed lazily on the next build, so its *presence does not mean a build is running*. Index details: `docs/architecture/chunking-and-indexing-pipeline.md` **The Project Index**.

### Check readiness after Git changes

After a Git operation that changes local checkout files, call `index_health()`
before relying on indexed retrieval. This includes pull, merge, rebase,
switch/checkout, cherry-pick, revert, reset, restore, and stash apply/pop; check
also when an operation stops with conflicts, since files may already have changed.
Check once after a related sequence of operations, rather than after every command.
Read-only commands (status, diff, log), fetch alone, and push do not require this check.

Inspect both index freshness and `data.setup_readiness`, including its reasons
and recommended actions. If MCP is unavailable, run `./.wavefoundry/bin/wf setup --check --json`
from the affected repository (native Windows: `.\.wavefoundry\bin\wf.cmd setup --check --json`).
That fallback checks setup readiness only; it does not establish source freshness.
Return the status and recommended action to the local agent's workflow; the check
must not automatically install dependencies, run setup, rebuild, or resume recovery.
Use the reported remedy under the existing task authorization, and never treat
`indeterminate` or a failed check as ready. For stale loaded framework code, follow
the restart guidance before trusting further index operations.

This instruction applies to every agent host through the canonical `AGENTS.md`.
The MCP startup check and background monitor cover changes made outside the agent;
they do not replace the explicit post-operation check or guarantee that the agent
sees stderr notices. Where the host supports it, a session-start hook runs the same
read-only check and reports a non-ready result into the session; at session start
no task authorization exists yet, so report it and ask the operator before running
setup, and the existing task-authorization rule applies after that. The hook never
runs setup. The MCP server's own startup is the one exception to report-only: when
missing or version-incompatible declared dependencies are the only thing blocking it,
it installs them into the tool environment through uv (in the background when it can
run without them) and reports the install in `wf_server_info`; if it still cannot
start, run `wf setup`. No Git hooks are installed by this guidance.

### MCP / Wavefoundry server registration

Host registration: `docs/prompts/install-wavefoundry.prompt.md` **Step 2 — Register the server in your host**.

Use the `python3` on PATH after `wf setup`; do not point MCP config at `.wavefoundry/venv/Scripts/python.exe` or a project-local venv path as a workaround for a missing or too-old `python3`. Before setup proceeds, `python3 --version` must work from the command line and report Python 3.11 or newer. `wf setup` verifies that this interpreter can import `mcp` and smoke-test `server.py --dry-run`. After changing MCP config or fixing Python on PATH, fully quit and reopen the agent host or start a fresh conversation; existing sessions may keep the toolset from the failed startup.

On native Windows, a fresh install and an already-seeded checkout on a new workstation need the same pre-MCP diagnosis. From the repository root run `powershell -NoProfile -File ".\.wavefoundry\framework\scripts\diagnose_python.ps1"` before trusting `wf.cmd`, MCP or completed install-log rows. If Python or PowerShell policy prevents this, use the manual probes and IT handoff in `docs/references/native-windows-support.md`. Do not bypass execution policy, treat `python.exe` as the MCP command, or reseed/rebuild merely to diagnose a local prerequisite.

**Tools:** the complete, test-enforced tool reference is `docs/architecture/contracts/mcp-tool-surface.md` § **Tool Index** (every registered tool with its tier, summary and detail section); call `wf_help` for discovery from a session.


**Graph index:** `index_build(content='graph', mode='rebuild')` rebuilds only the structural graph (no semantic embedding). Graph query tools operate on the single `project` layer (target-repo code from the whole-repo walk; `indexing.project_include_prefixes` only opts `.wavefoundry/`-nested subpaths back in) — there is no framework or union graph layer. Community detection optionally uses `igraph`+`leidenalg` (installed by `wf setup`) and falls back to a built-in label-propagation pass when they are unavailable.

**Codebase Q&A shortcut:** `code_ask(question)` — ask a cross-cutting natural-language question about the codebase. Synthesize from `citations` directly — the `answer` field is a navigation pointer, not a synthesized answer. Use `code_search`/`docs_search` instead when you want raw results to browse. See `docs/agents/investigator.md` for retrieval loop, citation format, and uncertainty protocol.

`reranked: true` means cross-encoder ranking ran (trust the order unless a citation is explicitly `demoted: true`); `reranked: false` means degraded ordering — vector/coverage on the healthy path (reranker disabled/unbuildable) or BM25 in `lexical_fallback`.

Existing `feat` ids stay valid; plan a large feature as several changes, possibly across waves.

Tool reference: `docs/architecture/contracts/mcp-tool-surface.md` **Current Tool Surface**.

### Code Navigation

Choose the code tool by what you know: `docs/architecture/contracts/mcp-tool-surface.md` **Tool Selection Guide**.

### MCP Resources and Resource Templates

Resource catalog: `docs/architecture/contracts/mcp-tool-surface.md` **MCP Resources**.

**When to use resources vs tools:**

- Use **resources/templates** when you need to attach stable reference material as context (project overview, architecture docs, a specific spec). Resources return raw markdown.
- Use **tools** (`wf_get_spec`, `wf_current_wave`, `seed_get`, etc.) when you need structured envelope responses with `diagnostics`, `next_tools`, and `usage` hints — especially for error-handling, recovery, or actions that return metadata beyond raw text.
- Missing resources return a clear `# Not Found` markdown message rather than raising an error.

### Docs validation and gardening (agents)

**Prefer MCP over shell launchers.** Use `**wf_validate_docs`** for docs lint results, `**wf_garden_docs**` for metadata gardening (follow the tool’s `mode` contract), and `**wf_audit**` when you need wave state + validation + index health in one structured response. Treat the no-PATH dispatcher forms as **CLI fallbacks** for hooks, CI, terminals, or any host where MCP is not attached — POSIX `**./.wavefoundry/bin/wf docs-lint**` / `**./.wavefoundry/bin/wf docs-gardener**`, native Windows `**.\\.wavefoundry\\bin\\wf.cmd docs-lint**` / `**.\\.wavefoundry\\bin\\wf.cmd docs-gardener**` — not the default path for agent instructions. More broadly: **before reaching for `ls`, `grep`, or filesystem tools to answer any question about wave state, plans, or specs, check the MCP tool list first** — `wf_list_plans`, `wf_list_waves`, `wf_current_wave`, `wf_get_spec`, and related tools return structured answers directly without shell round-trips.

Incremental changed-set lint is the routine edit-feedback path; workflow-config, manifest, or repo-profile changes automatically escalate it to a full scan. By default `wf_garden_docs` stamps a Git-changed markdown document only when its content differs from `HEAD` outside the `Last verified` line and it changed since its stamp, so use explicit paths for untracked docs that need stamping. Do not treat the automatic incremental result as an integrity-boundary result: use the full tools above for validation, handoff, Prepare, Review, Close, installation, and upgrade.

## Repository Shape and Ownership

See `docs/references/project-overview.md` for repository layout, target repository model, and framework vs. target ownership boundaries.

## Safety Rules

- Never operate outside configured allowed roots.
- Never run destructive operations by default.
- Never overwrite project-local customizations without showing a diff or conflict report.
- Never require a network call for install, upgrade, validation, indexing, or packaging.
- Keep generated project-local surfaces readable and reviewable.
- Treat target repository docs as source of truth for project-specific facts.
- Treat canonical framework seeds as source of truth for framework behavior.

## Cleanup and Destructive Operations

**Historical reference preservation:** During legacy cleanup, only remove live working docs and deprecated prompt/wrapper files that have valid replacements. Do not delete mentions of removed artifacts from wave records, closed-wave archives, or historical documentation.

**Framework distribution zip archives:** Zip files at the repository root (`wavefoundry-*.zip`) are transport artifacts only. Never commit them. If a zip was accidentally committed, remove it with `git rm --cached <file>.zip`.

**Seed prompts:** Never delete or overwrite seed prompts under `.wavefoundry/framework/seeds/` without an explicit wave and `seed_edit_allowed` guard approval. Open the gate with `wf_open_gate(gate="seed_edit_allowed")` before editing and close it immediately after with `wf_close_gate(gate="seed_edit_allowed")`. Seed edits affect all target repositories.
