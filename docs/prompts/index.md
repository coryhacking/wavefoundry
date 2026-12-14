# Prompt Surface Index

Owner: Engineering
Status: active
Last verified: 2026-12-14

The public catalog of shortcut phrases you can say to your agent. Each phrase routes to the documented prompt body for that command. See `AGENTS.md` for the agent-side routing table.

For your first change, follow [Fix a bug or add an enhancement](https://github.com/coryhacking/wavefoundry/blob/main/README.md#fix-a-bug-or-add-an-enhancement). It shows what to ask your agent and how to check the result.

## Operating principles

The behavioral rules below apply to every command in this catalog. They are summarized here so an agent reading this index has the contract in scope before invoking any phrase.

- **Write for the reader's task.** Read `.wavefoundry/framework/docs/writing-guide.md` when authoring or substantially revising prose. Lead replies and progress reports with the answer, result or next action; preserve meaning and machine contracts. Honor explicit user format and project writing policy; surface consequential conflicts.

- **Triage by risk and blast radius before acting.** Compact output is fine for low-stakes work; full lifecycle gates still apply when the work crosses them.
- **Detect existing patterns before introducing new ones.** Surface a divergence with rationale rather than silently changing convention.
- **Surface assumptions; prefer the smallest correct change.** Ask one clarifying question rather than make a wrong assumption. Verify a change actually solved the stated problem.
- **Preflight every task.** Six points: evidence first, own the boundary, what breaks, order matters, state uncertainty, verify before declaring done.
- **Full lifecycle before code.** Spec → wave admission → Prepare wave → first edit. See `AGENTS.md` **Stage Gate (repository code)** for the gate definition.

## Interpret everyday requests

Route ordinary requests by what the user wants to do, the artifact they mean, and where they want to stop. Use the workflow names in the project catalog. Honor an explicitly chosen workflow.

- **Understand code or documentation.** Use **Investigate** even for a small question if answering it requires tracing behavior. Keep direct lookups and lifecycle commands in the main session. Use **Explain** for plan, spec and wave walkthroughs, including checks of delivery evidence.
- **Define or refine a feature.** Use Plan spec. If the user asks only to specify behavior, leave a draft with the agreed outcome, requirements, and open questions. Pause there before the technical approach and task checklist. When engineering asks for those, resume the same draft and complete Plan spec before admission.
- **Clarify.** “What should happen on timeout?” while drafting a spec calls for a requirement decision. Ask about the consequential choice and record the agreed answer. “What happens on timeout today?” calls for an explanation grounded in the current implementation.
- **Review.** Use Review plan to challenge a proposed approach, Prepare wave to check readiness to build, and Review wave to verify delivered behavior. If “review this” could refer to either a plan or its implementation and the context leaves both plausible, ask which the user means.

Stop at the requested step. Defining behavior or breaking it into tasks authorizes planning only.

## Public Commands

| Phrase | Purpose | Doc |
|--------|---------|-----|
| **Init Wavefoundry** | Initialize Wave Framework in a target repository | `docs/prompts/install-wavefoundry.prompt.md` |
| **Start dashboard** | Start the local repository dashboard and open it in the browser | `docs/prompts/start-dashboard.prompt.md` |
| **Stop dashboard** | Stop the local repository dashboard for the current checkout | `docs/prompts/stop-dashboard.prompt.md` |
| **Restart dashboard** | Restart the local repository dashboard for the current checkout | `docs/prompts/restart-dashboard.prompt.md` |
| **Enable Wavefoundry MCP** | Register the local MCP server in Claude Code, Cursor, Junie, Copilot, Codex, or Air | `docs/prompts/install-wavefoundry.prompt.md#mcp--wavefoundry-server` |
| **Upgrade Wavefoundry** | Upgrade Wave Framework in a target repository | `docs/prompts/upgrade-wavefoundry.prompt.md` |
| **Envision project** | Define an ambitious product vision and an adaptable roadmap through useful technical and nontechnical advances; reviews are advisory | `docs/prompts/envision-project.prompt.md` |
| **Plan arc** | Plan or resume a bounded outcome in one concise arc record linked to waves; alias Plan initiative; no new approval gate | `docs/prompts/plan-arc.prompt.md` |
| **Plan spec** / **Plan change** | Author a consolidated spec | `docs/prompts/plan-spec.prompt.md` |
| **Create wave** | Create a wave record | `docs/prompts/create-wave.prompt.md` |
| **Add spec to wave** / **Add change to wave** | Admit a spec into a named wave | `docs/prompts/add-spec-to-wave.prompt.md` |
| **Remove spec from wave** / **Remove change from wave** | Remove an admitted change from the wave | `docs/prompts/remove-spec-from-wave.prompt.md` |
| **Prepare wave** / **Ready wave** | Confirm readiness; validate/repair spec placement; AC priority | `docs/prompts/prepare-wave.prompt.md` |
| **Implement wave** | Coordinator-managed multi-change implementation loop | `docs/prompts/implement-wave.prompt.md` |
| **Implement spec** / **Implement change** | Single-change docs-first implementation | `docs/prompts/implement-spec.prompt.md` |
| **Pause wave** | Park session state in handoff artifact | `docs/prompts/pause-wave.prompt.md` |
| **Review wave** | Run required review lanes with AC reconciliation | `docs/prompts/review-wave.prompt.md` |
| **Author behavior contract** | Write or update a behavior contract using the implementation and its tests. To check an existing contract, ask /wf-contract to inspect it for drift. It reports discrepancies without editing. | `docs/prompts/author-behavior-contract.prompt.md` |
| **Explain** | Walk through a proposed plan or delivered work, its design choices and verification | `docs/prompts/explain.prompt.md` |
| **Review memories** / **Memory review** | Review and apply eligible memory consolidation, archival, and purge | `docs/prompts/memory-review.prompt.md` |
| **Refresh TechDocs** / **Author TechDocs** | Generate the missing-only Backstage catalog and TechDocs baseline (MCP: `wf_techdocs_baseline(mode='run')` after a `mode='dry_run'` preview; CLI: `wf techdocs-baseline`; `catalog-info.yaml`, `mkdocs.yml`, `docs/index.md`; gated on the navigation targets existing), then author the published pages with the technical-writer-coordinated collaboration and validate with the publication audit (MCP: `wf_techdocs_audit`; CLI: `wf techdocs-audit`); an explicit read-only request selects the review-only branch, which runs the audit alone and writes nothing; registration and publication stay operator-owned | `docs/prompts/refresh-techdocs.prompt.md` |
| **Reopen wave** | Reopen a prematurely closed or paused wave | MCP: `wf_reopen_wave(wave_id, purpose="review"\|"implement")` — `purpose` is required: it selects the context-efficiency stage the following work is attributed to. A missing or unrecognized value is rejected before anything changes. |
| **Index build status** | Poll background index refresh progress | MCP: `index_build_status(layer?)` — use after `wf setup --background-code`, `wf setup --background-docs`, or any detached refresh |
| **GPU doctor** | Embedding-provider / GPU capability diagnostic (platform, ONNX providers, selected provider, CUDA ABI-gap) | MCP: `wf_gpu_doctor()`; CLI: `wf gpu-doctor` (same report; also `wf setup --check-gpu`) |
| **Close wave** | Close and archive the wave with closure reconciliation; the only wave close | `docs/prompts/close-wave.prompt.md` |
| **Close spec** / **Close change** | Close one admitted change inside the open wave with `wf_close_spec` (marks it `complete`, activates dependents; optional, after Review wave) | `docs/prompts/close-spec.prompt.md` |
| **Review plan** / **Interrogate this plan** / **Stress-test this plan** | Optionally stress-test a spec, or the current wave when no change is named, before or after admission and before implementation; records no signoff and satisfies no gate | `docs/prompts/review-plan.prompt.md` |
| **Council review** / **Run council** | Two-phase adversarial council review on any artifact: red-team primer → fixed seats → synthesis | `docs/prompts/council-review.prompt.md` |
| **Red-team review** / **Red team this** | Standalone single-stance adversarial pass on one artifact (plan, code, ADR, design, prose, workflow); mode chosen from the red-team specialist's standalone lenses; records no signoffs, satisfies no gate | `docs/prompts/red-team-review.prompt.md` |
| **Archetype review** / **Archetype council** | Optional stance-based council review on text-precision / prose / naming / AC artifacts (Sun Tzu / Yoda / Spock / Marcus Aurelius / Feynman; swap Hemingway or Munger for the fifth seat). Complementary to Wave Council; does not record `council-readiness` | `docs/prompts/archetype-council.prompt.md` |
| **Evaluate decision** | Red-team + council evaluation of an architectural decision or technology comparison; produces an ADR | `docs/prompts/evaluate-decision.prompt.md` |
| **Framework config review** / **Config review** | Removal-biased audit of the agent operating surface (AGENTS.md/CLAUDE.md root + per-folder, seeds, prompts, constraints, memory, doc-sync) → keep/revise/retire; recommended each major/minor upgrade | `docs/prompts/framework-config-review.prompt.md` |
| **Codebase cleanup review** / **Dead code review** | Code-reviewer's whole-codebase maintainability sweep — dead code, duplication, complexity, abandoned files, debt → keep/simplify/remove (graph-based, recommend-only, safe) | `docs/prompts/codebase-cleanup-review.prompt.md` |
| **Investigate** | Ask how code or documentation works and get a cited answer. The same workflow runs automatically for investigation questions. | `docs/agents/investigator.md` · `/wf-investigate` |

## Wavefoundry Maintainer Commands

| Phrase | Purpose | Doc |
|--------|---------|-----|
| **Package Wavefoundry** | Build framework zip distribution | `docs/prompts/package-wavefoundry.prompt.md` |
| **Migrate to Wavefoundry** | Migrate a target repo from legacy layout | `.wavefoundry/framework/seeds/250-migrate-existing-wave-project.prompt.md` |

## Legacy Aliases

The following phrases are accepted for backwards compatibility but redirect to primary commands:

| Legacy Phrase | Routes To |
|--------------|----------|
| Init wave framework / Init wave context | Init Wavefoundry |
| Upgrade wave framework / Upgrade wave context | Upgrade Wavefoundry |
| Install Wavefoundry / Install wave framework / Install wave context | Init Wavefoundry (greenfield) or Upgrade Wavefoundry (already seeded) |
| Package wave framework / Package wave context | Package Wavefoundry |
| Interrogate this plan / Stress-test this plan | Review plan |

## Usage Notes

- **Full lifecycle required before code:** Every repository-code change, regardless of apparent simplicity, needs a spec, wave admission, and a readied wave before implementation. See `AGENTS.md` **Stage Gate (repository code)**. The five stages (**Plan spec**, **Prepare wave**, **Implement wave**, **Review wave**, **Close wave**) and their gates are owned by the **Lifecycle At A Glance** table in `.wavefoundry/framework/seeds/001-framework-lifecycle-overview.md`.
- **Wave Council:** when `docs/workflow-config.json` `wave_review.enabled` is true, every wave requires a council readiness pass during **Prepare wave**, except an operator-selected small change, which requires an independent code reviewer instead. Delivery Council during **Review wave** / before **Close wave** follows `delivery_mode`: `targeted` is the default and escalates full Council for upgrade/release, permission/trust-boundary, cross-platform, and other shared boundary triggers; `universal` applies it to every wave; `disabled` requires review disabled. These meta-review checkpoints do not replace the persisted specialist roster.
- **Implement wave vs Implement spec:** Use **Implement wave** for multiple admitted changes; use **Implement spec** for a single docs-first change.
- **Concurrency and protected surfaces:** See `docs/prompts/agent-routing-concurrency.prompt.md` for read-only vs write-owning lane rules.
- **Review plan vs Review wave:** After **Plan spec**, use optional **Review plan** to walk unresolved branches before or after admission and before implementation; it records no typed signoff and satisfies no gate. **Review wave** is the later lifecycle command that runs the open wave's required lanes and records typed evidence.
- **Skills (`/wf-…`):** In Claude Code, Codex, and Antigravity, every core lifecycle command above is also a project-local skill under the `wf-` prefix (`/wf-plan-spec`, `/wf-prepare-wave`, `/wf-implement-wave`, `/wf-review-wave`, `/wf-close-wave`, `/wf-close-spec`, `/wf-review-plan`, `/wf-pause-wave`, `/wf-council`, `/wf-evaluate-decision`, `/wf-memory-review`, plus `/wf-investigate` and `/wf-upgrade`); typing `/wf` filters the host's command menu to the family. Each skill is a thin pointer to the same prompt doc as its phrase, so either invocation runs the identical workflow. The legacy phrases remain accepted, but no retired skill alias is rendered. Skills render on `wf setup` and **Upgrade Wavefoundry**; the phrase interface works on every host. Rendering and gating detail: `docs/agents/platform-mapping.md` § Skills.
- **Envision project (`wf-envision`):** Define an ambitious product vision and an adaptable roadmap through useful technical and nontechnical advances. Advisory coverage defaults to product strategy, domain/application workflow, senior architecture and independent challenge, with specialties selected by stakes. Archetypes are optional techniques or an explicitly requested standalone Council; read-only requests write nothing and authoring grants no implementation authority. Seed 100 authors a missing backing prompt; seed 160 guides agent-executed reconciliation when seed179 changes. Subsequent surface rendering emits the skill for active hosts. Setup and rendering alone do not merge project prose; installation and upgrade do not write a vision.
- **MCP freshness workflow:** Use `wf_audit` for a combined read-only post-change check; `wf_validate_docs` for docs lint; `wf_garden_docs` for metadata-only refresh; `index_health` to decide whether search is ready, stale, missing, or degraded; `index_build_status` only to poll a detached refresh; `index_build` when you need a deterministic update or rebuild.
- **Codebase map (MCP surface):** Read the generated orientation map via the resource `wavefoundry://codebase-map`. An existing map is served without a freshness check or write; if it is missing, the fail-safe fallback may write the map, its graph fingerprint, and the marker-bounded modules block in `docs/repo-index.md`. Force a map-only render with `index_build(content="map")`; the direct `wf codebase-map` / generator CLI remains change-only. Create-mode prepare-and-open/close and upgrade also refresh it. Ordinary index builds and ready-only/dry-run lifecycle modes do not. **Adoption caveat:** a newly registered MCP resource such as `wavefoundry://codebase-map` is startup-bound and requires reconnect/restart. For a new tool or option such as `content="map"`, start a fresh turn first; if it is still absent, reconnect the MCP client, then restart the host only if reconnect does not refresh it.
- **Investigator output:** `code_ask` citations preserve the reranker `score`, but `final_rank` reflects the post-partition order. When `demoted: true` is present, the citation was intentionally pushed behind stronger implementation evidence. Do not treat score order and output order as the same thing.
- **Wavefoundry self-hosting:** When editing framework seeds, use **Package Wavefoundry** to produce a distribution and **Upgrade Wavefoundry** in a target repo to consume it.

## Internal Agent-Oriented Prompt Bodies

Supporting agent-oriented prompt bodies live under `docs/prompts/agents/`. These are checked-in context helpers and are not listed as public commands.

| File | Lane |
|------|------|
| `docs/agents/investigator.md` | Investigator / `code_ask` retrieval agent — canonical role doc |
| `docs/prompts/agents/performance-reviewer.prompt.md` | `performance-reviewer` |
| `docs/prompts/agents/security-reviewer.prompt.md` | `security-reviewer` |

## Prompt Search Routing

All files under `docs/prompts/` are indexed with `kind="prompt"` and searched via the MCP server.

- **When the prompt name is unknown** — use `docs_search(query="...", kind="prompt")` to discover relevant commands. Example: `docs_search(query="how do I start a wave", kind="prompt")`.
- **When the prompt ID is known** — use `seed_get(id="...")` for direct retrieval of a framework seed prompt (e.g. `seed_get(id="170-plan-spec.prompt.md")`). For project prompt docs, use `code_read(path="docs/prompts/prepare-wave.prompt.md")`.
- **Omit `kind`** to search across all doc kinds (prompts, architecture, wave records, seeds) in a single query.
