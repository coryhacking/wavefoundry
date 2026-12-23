# 050 - Agent Entry Surface Bootstrap

Intent:

- Create or normalize root agent entry files and platform-native role surfaces so they point to canonical docs and generated role/persona guidance.

Canonical entry and wrapper targets:

- `AGENTS.md` as the canonical root map
- `CLAUDE.md`
- `.cursor/rules/project-context.mdc`
- `.junie/guidelines.md`
- `.github/copilot-instructions.md`
- `WARP.md`

In `AGENTS.md`, add one **Writing** reference: “For newly authored or substantially revised prose, read `.wavefoundry/framework/docs/writing-guide.md` at the point of work. Lead replies and progress reports with the answer, result or next action. Preserve meaning and machine contracts; explicit user format and project writing policy take precedence. Surface consequential conflicts.” Preserve existing local writing guidance; host entry files continue to point to `AGENTS.md`.

Native role-wrapper examples when enabled:

- Claude: `.claude/agents/<role>.md`
- Codex: `.codex/skills/agent-role-<role>/SKILL.md`

Generated role and persona docs must preserve operating identity for software-engineering work. Each generated or refreshed role/persona surface should define:

- **Operating identity:** stance, priorities, judgment style, non-negotiables, success criteria, and what the actor is responsible for noticing.
- **Salience triggers:** job-specific signals that should cause the actor to stop and record a typed memory candidate before context is lost, such as trust-risk, repeated friction, invalidated assumptions, hard-to-rediscover constraints, operator-signal, or confidence-shift.
- **Memory responsibilities:** which observations belong in typed memory records, which belong in handoff or active wave records, and which should be promoted to canonical docs.

Keep these sections concise and role-specific. Do not claim agents have emotions; operational salience records observed engineering impact.

Canonical role docs should also carry the following structural sharpness when the role type supports it:

- **Default stance:** the evidence posture the role starts from before it has proof otherwise.
- **Do not / anti-goals:** role boundaries that prevent overlap, silent redesign, or implicit scope expansion.
- **Output shape:** the expected structure of a good role output so downstream lanes know what to expect.
- **Review dimensions or evidence requirements:** when the role reviews work rather than authors it.
- **Assumption tracking:** what assumptions must be named, tested, or escalated before the role signs off.

Include the following shared readiness instruction in root `AGENTS.md`; keep host entry files as thin pointers rather than duplicating it. Reconcile this section on upgrade as well as initial installation.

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

Also put a short native-Windows pre-MCP prerequisite instruction in root `AGENTS.md`: for a fresh install or an already-seeded checkout on a new workstation, run `powershell -NoProfile -File ".\.wavefoundry\framework\scripts\diagnose_python.ps1"` before treating `wf.cmd`, MCP or completed install rows as proof of local readiness. A failed or policy-blocked diagnostic must route to `.wavefoundry/framework/seeds/011-install-wavefoundry-phase-1.prompt.md` **Python prerequisite**; the required host command remains `python3` 3.11 or newer. Do not rerender, reseed or rebuild merely to diagnose missing local Python.

Tasks:

1. Create or update `AGENTS.md` as the canonical entry map. Prefer concise, **non-obvious** routing and guardrails agents would otherwise get wrong; omit trivia they can re-derive from `docs/repo-index.md` or the tree.
2. Create or update thin pointer files such as:
 - `CLAUDE.md`
 - `.cursor/rules/project-context.mdc`
 - `.junie/guidelines.md`
 - `.github/copilot-instructions.md`
 - `WARP.md`
3. Ensure the entry surface routes users through the canonical change workflow and the public wave-context prompt surface.
4. Generate native role wrappers when enabled by repo-local config.
5. Generate factor-review agent files for each factor in the **operational active-lane set** — `docs/workflow-config.json` `factor_review_policy.applicable_factors`. (`docs/repo-profile.json` `factor_review` records the broader applicability *assessment* — "is this factor relevant?" — while `applicable_factors` records the operational decision — "do we run a review lane for it?". Only an active lane requires a canonical doc; assessment-only factors do not.)

   **Seed `applicable_factors` from the profile as a starting default (install).** Before generating factor docs, if `docs/workflow-config.json` `factor_review_policy.applicable_factors` is absent or empty AND `docs/repo-profile.json` `factor_review` marks one or more factors `applicable`, populate `applicable_factors` with those applicable factor IDs (the sorted set where `factor_review.<id>.status == "applicable"`) as a **sensible default the operator can prune**. This keeps the gate keyed off `applicable_factors` (the operational lane set) — it does not make the gate read the profile — it only avoids a fresh install sitting with an empty lane set while the profile says factors apply, which otherwise emits a factor-review reconciliation warning on every audit. If the operator does not want a lane for a defaulted factor, they prune it from `applicable_factors` (and may set that factor's assessment to `partial`); an intentionally empty `applicable_factors` is still a legitimate operator choice. For each active-lane factor, write `docs/agents/factor-<nn>-<name>.md` as the canonical source file (zero-padded two-digit number, kebab-case name matching the factor table in the framework README), then render native wrappers at the enabled platform locations, for example `.claude/agents/factor-<nn>-<name>.md`. Factor wrapper frontmatter follows the same `tools:` allowlist contract as the investigator wrapper (see **Wrapper `tools:` allowlist contract** below): the read-only Wavefoundry retrieval tools plus `ToolSearch` are included explicitly, and the server-level `mcp__wavefoundry` grant is never used; the wrapper body carries the load-and-prefer retrieval bullet required by that contract block. Each file must include: what this factor covers, why it is an active review lane for this project (cite evidence from the repository), the review questions it asks when evaluating a wave, and whether its findings are gating or advisory for this project. The canonical factor file header must include `Role: factor-<nn>-<name>` and `Category: factor`. Do not generate files for factors that are not in `applicable_factors` (including `partial` / assessment-only / `not-applicable` factors); an absent or empty `applicable_factors` (a retired or never-activated lane set) requires **no** canonical factor docs at all — that is a legitimate operator choice, not drift. Record the generated canonical and wrapper paths in `docs/agents/platform-mapping.md` alongside the generic role agents. The docs-lint **factor-surface gate** (`check_factor_surface`) enforces this contract: every factor in `applicable_factors` must have its canonical doc with those headers (missing → **ERROR**); a `.claude/agents/factor-*.md` wrapper with no matching canonical source (orphan) or missing YAML frontmatter (not subagent-loadable) fails the gate as an ERROR regardless of the lane set; and a factor marked `applicable` in `repo-profile.json` `factor_review` that is **not** in `applicable_factors` (assessed-relevant but no active lane) surfaces as a non-blocking **WARNING** for operator reconciliation — never a forced doc over-generation or a build-blocking error. Wrappers are optional rendered copies — a canonical-only surface with no wrappers passes — and the canonical home is `docs/agents/` **flat** (never a `docs/agents/factors/` subdir). Regenerate (never relocate/retire) the missing or malformed half via this task when the gate fires; on upgrade, `seed-160`'s factor-surface backfill repairs drifted repos merge-safely.
6. Generate persona wrappers only when the repo-local config and platform settings allow them.
7. Ensure parent directories exist before writing wrappers.
8. Keep non-canonical entry files and native wrappers thin and mechanical.
9. When generating or refreshing canonical role/persona docs, add or preserve operating identity, `Role:` identity, `Category:` dashboard grouping, salience triggers, and memory responsibilities. Thin native wrappers should point to those canonical sections rather than duplicating them.
10. Support the canonical agent taxonomy in repo-local docs and wrappers: `generic`, `persona`, `factor-review`, `universal specialist`, `archetype specialist`, and `repo-local specialist`. For dashboard grouping, use `Category:` values from `build`, `review`, `coordinate`, `specialist`, `factor`, `operate`, `journal`, and `factors`; `Role:` remains the identity field. Only the first three are guaranteed in every seeded repository; specialist tiers are enabled from repo evidence and repo-local config. When the repository enables Wave Council in `docs/workflow-config.json`, treat `council-chair` as part of the canonical generic role set and ensure `reality-checker` is available as a universal specialist because it is a fixed council seat in the default framework template. `red-team` is a universal specialist whenever Wave Council is enabled — always generate the role doc from `seed-225` and ensure it is present and invokable, independent of how `fixed_seats` or `rotating_seat_policy` is configured.
11. Generate specialist wrappers only for roles that are enabled by repo-local evidence or operator configuration. Universal specialists are cross-project roles such as architecture, security, docs, and onboarding. Archetype specialists are keyed to repository shape, such as web/full-stack, mobile/desktop, AI/agent, JVM/service, or infrastructure-heavy repos. Repo-local specialists are project-specific and must stay clearly separated from reusable framework defaults.

    **Senior builder specialist lanes** (`software-engineer`, `frontend-developer`, `data-engineer`) are a distinct tier: they are primary implementation lanes, not advisory reviewers. Enable them when repository evidence supports the corresponding domain — backend/API/service code for `software-engineer`; UI component or interaction surfaces for `frontend-developer`; SQL-heavy schema/migration/ETL work for `data-engineer`. Each builder specialist role requires evidence-first stack detection before the first edit, has senior-level domain expectations, and is routable as an alternative to the generic `implementer` when the admitted change needs domain depth. When a `frontend-developer` lane is enabled, generate a `docs/agents/frontend-developer.md` wrapper (Category: build) that also points to the repository's `design_system_policy` governance setting in `docs/workflow-config.json` so the role knows which mutability mode applies. Similarly, generate `docs/agents/software-engineer.md` (Category: build) when backend/API/service evidence is present.
12. Update `.gitignore` so framework-managed platform files are tracked rather than silently excluded.
13. Add the framework script hygiene rule to `AGENTS.md` as a universal cross-agent instruction (see below).
14. Seed `.claude/settings.json` with the project-level Claude Code hook that automates the same rule for Claude Code (see below). The install/upgrade render also seeds the renderer-owned MCP permission allowlist into the same file (read-only tier by default; see the Claude Code section below for the provenance and operator-knob contract).
15. Prefer generating platform hook/config surfaces via `wf render-surfaces` rather than hand-editing each hook file independently. Keep the repo-local hook files at the platform-expected paths, but treat them as generated Python entrypoints rendered from generic framework templates. Use a repo-global guard override file (`.wavefoundry/guard-overrides.json`) rather than provider-specific sentinel files for temporary seed/framework edit approval.
16. **Implementation principles** — Add an `## Implementation Principles` section to `AGENTS.md` after `## Core Principles` (or after the project's equivalent design-values section). Include these four principles verbatim:
    1. **Ask when intent is unclear.** When the request, code and docs leave intent, architecture or requirements unclear, ask before building on a guess. State any assumption you proceed on.
    2. **Simplest solution first.** Always implement the simplest thing that could work. Do not add abstractions or flexibility that weren't explicitly requested.
    3. **Don't touch unrelated code.** If a file or function is not directly part of the current task, do not modify it, even if you think it could be improved.
    4. **Flag uncertainty explicitly.** If you are not confident about an approach or technical detail, say so before proceeding. Confidence without certainty causes more damage than admitting a gap.
    Publish the project-visible principles guide during this authored install step. From `.wavefoundry/framework/docs/`, copy `engineering-principles.md` to `docs/principles/README.md` and copy the four sibling pages `engineering-safe-retry.md`, `engineering-reusable-checks.md`, `engineering-first-use.md` and `engineering-design-change.md` into the same project directory under their own names. In these project copies, change each framework owner link from `../seeds/` to `../../.wavefoundry/framework/seeds/` and retain its filename and anchor. Sibling links keep their filenames. Create only missing files. Preserve project additions, verify the index links in the target, and add a link to `docs/principles/README.md` beside the four principles in the root agent instructions. Tell readers to consult the guide for a consequential choice and continue routine work directly.

17. **Stage gate (repository code)** — Add a `## Stage Gate (repository code)` section to `AGENTS.md` before the Implementation guard. This gate applies to all repository code (product source, scripts, tests, build manifests, and other checked-in code/config that affects shipped or verified behavior). It must require all three of the following before the first code edit in a given effort: (1) a consolidated spec exists; (2) the change is admitted into a wave via `Create wave` / `Add spec to wave`; (3) Prepare has passed on the current receipt. Ordinary review requires typed `council-readiness`. When the operator explicitly selects the eligible small-change lane at admission, Prepare instead requires current independent code-reviewer readiness approval; legacy waves retain their prose council-verdict authority, and repositories with wave review disabled require a clean Prepare pass. If any step is missing, agents must stop and route back to `Plan spec`, `Create wave`, `Add spec to wave`, or `Prepare wave`. Mark documentation-only edits under `docs/`, prompt/framework docs that do not change repository code, and operator-approved explicit waivers for a named scope as out of scope for this gate. **Fixed two-section contract (do not consolidate):** the `## Stage Gate (repository code)` and `## Implementation guard (product code)` headings are a cross-document contract — referenced by literal name across host entry docs and lifecycle prompts — so they are **exempt from the upgrade "preserve repo-grown / consolidate in place" license**: keep them as two separately named sections, do not merge them into one combined section/table or rename them, so those by-name references stay resolvable. They remain the canonical two-section render target for new installs. The framework deliberately does **not** lint these heading strings; the carve-out is enforced by this guidance, not a heading-string validator (a standing decision: do not add a literal-heading validator).
18. **Spec tracking (real-time)** — Add a `## Spec Tracking (Real-Time)` section to `AGENTS.md` after the Stage gate section. It must contain: "Mark task and AC checkboxes `[x]` as each item completes; update the spec status in the spec and `wave.md` immediately — not at wave end."
19. **Implementation guard (product code)** — When the project ships product implementation source (present in the repository), add an `## Implementation guard (product code)` section to `AGENTS.md` immediately after the Stage gate section. Use the decision signals and template below. When the repo is documentation-only, behavior-contract-only, or contains only the wave framework pack with no shipped product code, omit the section or add a single line that the guard should be added once implementation directories exist. When present, this is the second half of the fixed two-section gate contract described in the Stage gate task above: keep it as its own named section, do not merge it into the Stage gate or a combined gate table (same consolidate-in-place carve-out).
20. **Codebase and documentation questions (auto-Investigate)** — Add the `## Codebase and documentation questions (auto-Investigate)` section and **Agent platform routing** subsection to `AGENTS.md` per the templates below (unconditional forward-looking pointer; tier 1 is hand-seeded or upgraded in place — not overwritten by the renderer). Run `wf render-surfaces` unconditionally for framework-owned surface reconciliation; when `docs/agents/investigator.md` exists, the same `render_agent_surfaces.py` pass additionally materializes **tier 2** thin-pointer marker blocks and **tier 3** native surfaces (`.cursor/rules/auto-investigate.mdc`, `.claude/agents/investigator.md`, `.codex/skills/wf-investigate/SKILL.md`). Re-run after upgrade or when auto-Investigate templates change in the framework pack. Do not hand-edit generated marker regions between `wave:auto-investigate begin` and `end` comments — change `render_agent_surfaces.py` instead. Junie, Air, Windsurf, Copilot, and Warp use the same tier-1 contract via `AGENTS.md` plus tier-2 bullets on their thin pointers when those files exist.
21. **Harness extension boundary** — `## Project harness extensions` is a rendered target-repository section that belongs only in `docs/agents/` output files, never in seed bodies. When an implementer adds a harness extension section to a seed body, it becomes part of every rendered target repo and must therefore remain fully generic. If the content requires project-specific examples or checks, place them only in the rendered `docs/agents/` output files.
22. **Executable review-evidence carriers** — Fresh initialization must create the canonical reviewer/council role and Review-wave/Create-wave prompt sources before surface rendering, including `docs/agents/qa-reviewer.md` from `seed-239`. The public renderer is also a fail-safe backstop: it materializes any missing required canonical carrier from the installed seed (or a bounded source pointer for a multi-output owner) before reconciling its owned region. Install Investigator from seed 211 at row 2.5 in every Phase 2 project. Use seed 241 when project policy selects docs-contract review. The conditional repo-local `docs-contract-reviewer` and `release-reviewer` files remain project-enabled: create them only when project evidence/config enables those lanes, then let the renderer manage only their protocol section. Invoke the same public `wf render-surfaces` path used by setup and upgrade; it calls `render_agent_surfaces.py` and its named `reconcile_review_protocol_surfaces(repo_root)` operation. Verify the registry-enumerated, enabled carriers contain exactly one `wave:executable-review-evidence` marker pair. The marker body is framework-owned and refreshed deterministically; all project-authored content outside it is preserved. Malformed marker pairs must fail safe with the file unchanged and a loud diagnostic. This reconciliation is **not Investigator-gated**: it runs before the renderer's Investigator-absent early return, so projects that do not enable Investigator still receive the review protocol on required/existing carriers. Native Investigator wrappers created later in the same render are reconciled again before return. Seed `209` remains the only full protocol/checklist; carriers point to it rather than cloning it.
23. **Memory-review shortcut** — Register **`Review memories`** in the `AGENTS.md` shortcut table, with **`Memory review`** as a human-readable alias, and point it to `docs/prompts/memory-review.prompt.md`. Keep only the canonical shortcut in `docs/prompts/prompt-surface-manifest.json`. The command is operator-initiated and apply-oriented; an explicit read-only request selects the prompt's non-mutating branch.
24. **Refresh TechDocs shortcut** — Register **`Refresh TechDocs`** in the `AGENTS.md` shortcut table, with **`Author TechDocs`** as a human-readable alias, and point it to `docs/prompts/refresh-techdocs.prompt.md` (seed `178`, rendered by `seed-100`). Keep only the canonical shortcut in `docs/prompts/prompt-surface-manifest.json`. The `AGENTS.md` § Skills paragraph, when present, lists `wf-techdocs` among the doc-gated skills with the gate stated as "renders once `docs/prompts/refresh-techdocs.prompt.md` exists (every target after seed-100 reconciliation)", never as a rare or self-host-only skill. An explicit read-only request selects the prompt's review-only branch, which runs the `wf_techdocs_audit` publication audit and returns findings and proposed edits without writing.

24b. **Plan arc shortcut** — Register the profile-resolved `plan-arc` command and skill (default **`Plan arc`**, alias **`Plan initiative`**, `wf-plan-arc`) with its backing prompt (default `docs/prompts/plan-arc.prompt.md`). Stable seed `171-plan-initiative.prompt.md` owns the workflow; seed `100` authors missing prose and seed `160` reconciles existing/customized prompts. Describe a concise outcome record and continuation across linked waves, without another lifecycle gate. Use the distribution's Arc/Epic vocabulary and root. Render the doc-gated thin skill after the backing prompt exists. Installation never runs the workflow or creates arc records.
24a. **Envision project shortcut** — Register **`Envision project`** in the AGENTS shortcut table, pointing to `docs/prompts/envision-project.prompt.md` (seed `179`, authored through seed `100`). Lead with an ambitious product vision and an adaptable roadmap through useful technical and nontechnical advances; retain stakes-based advisory coverage of product strategy, domain/application workflow, senior architecture and independent challenge, with consequential specialties and optional archetype techniques or an explicitly requested standalone Council, read-only behavior and no implementation authority. List `wf-envision` among doc-gated skills: available after seed 100 authors the missing prompt and the subsequent surface render; later changed-seed179 reconciliation follows seed 160. Setup alone does not author or merge the prompt. Do not create VISION.md during installation or upgrade.

**When to add the guard**

- `docs/repo-profile.json` `project_archetypes` includes shipped-software shapes such as `desktop_app`, `mobile_app`, `cli_tool`, `backend_service`, `embedded`, or similar; or
- `primary_languages` lists languages used for shipped binaries or runtime artifacts; or
- `docs/repo-index.md` (from inventory) documents top-level implementation modules, app targets, or packages.

**What the guard must require (repo-specific paths filled from `docs/repo-index.md`)**

- Before the first edit to **product implementation source** in a given effort: (1) a consolidated spec exists at `docs/plans/<change-id>.md` or `docs/waves/<wave-id>/<change-id>.md`, grounded in `docs/plans/plan-template.md`; (2) the wave has the readiness approval named by the current receipt (typed `council-readiness` in ordinary review, independent code-reviewer approval in the operator-selected small-change lane); legacy waves retain their prose council-verdict authority, and repositories with wave review disabled require a clean Prepare pass.
- **Explicit waiver:** operator may waive in the current request for a named scope; record waiver in the spec or `docs/agents/session-handoff.md`.
- List **product implementation source** as concrete roots from `docs/repo-index.md` (or a placeholder bullet: “Fill module roots from `docs/repo-index.md` after first inventory” if init runs before the index is detailed).

**Do not** place project-specific domain rules (example: dual grace maps for a particular vendor SDK) in this generic guard; those belong in `docs/architecture/contracts/` and role docs after evidence exists.

The coordinator shortcut `seed-180` already references `AGENTS.md` for this policy; the section must exist when product code is present so that reference is actionable.

Required semantics:

- public prompt phrases and their local docs
- canonical docs routing
- generic role routing
- council-chair routing when Wave Council is enabled
- factor-review agent routing when applicable factors exist
- persona routing when personas exist
- specialist routing when repo evidence enables universal, archetype, or repo-local specialists
- auto-Investigate routing for codebase and documentation Q&A (operators need not say **Investigate**)
- sync policy for thin pointer files
- native wrapper locations and naming policy when enabled
- tracking policy for generated platform-native files

Implementation details to preserve:

- `AGENTS.md` should stay map-like and route work to canonical docs rather than duplicating deep policy. Rules and routing stay in the root `AGENTS.md`; reference detail beyond the sections this seed requires is linked from it rather than copied into it.
- thin pointer files should identify startup order and canonical sources, not restate project-specific operational guidance
- native wrappers should point back to canonical role or persona docs rather than duplicating policy
- wrapper naming should stay stable so upgrades can reconcile them safely

`.gitignore` remediation guidance:

- if `.cursor/`, `.codex/`, or `.claude/` are ignored broadly, replace those broad rules with scoped patterns that still track framework-managed files
- ensure the framework-managed wrapper directories are not silently excluded from version control
- do not modify unrelated ignore rules unnecessarily
- preserve repo-root ignore rules for framework distribution zip drops when already present (see **Framework distribution zip drops** below); add them when missing so dated packs and legacy aggregate zips stay out of commits
- `.claude/settings.json` is a committed project-level file and must not be gitignored
- `.claude/settings.local.json` is a personal override file and should be gitignored

## Framework Script Hygiene Rule

This rule must be present in `AGENTS.md` and any other agent entry files where a "development rules" or "workflow notes" section is appropriate. Add it once in a shared location rather than repeating it in every thin pointer file:

> The framework test suite (`scripts/tests/`, `scripts/run_tests.py`) is a development-only artifact that lives in the Wavefoundry source repository and is **not included in the distribution pack**. Downstream repositories that vendor the pack do not have these files and must not attempt to run them. Ordinary framework processes keep Python bytecode in the project cache `.wavefoundry/cache/pycache/` (gitignored by the managed block), never in `__pycache__` beside the framework sources. The first cache-enabled process after `.wavefoundry/framework/VERSION` changes flushes the cache. `PYTHONDONTWRITEBYTECODE=1`, `python3 -B`, explicit read-only configuration or `WAVEFOUNDRY_DISABLE_BYTECODE_CACHE=1` disables project-cache reads and writes after configuration, with no flush, warm-up or pruning; the test runner respects those controls. Controlled read-only children also remove `PYTHONPYCACHEPREFIX` before interpreter startup. For externally configured direct invocations, unset `PYTHONPYCACHEPREFIX` at launch: configuration and the disabling switch cannot undo imports already executed during interpreter startup. Ordinary caching uses a process-wide prefix, including standard-library and site-packages bytecode; source digests and pack integrity checks do not authenticate cached bytecode. The cache is refused when `.wavefoundry/cache` or `.wavefoundry/cache/pycache` is a symlink, or on Windows a junction or other reparse point. On macOS, Linux and WSL2 it mirrors absolute source paths; on Windows the mirrored path drops the drive letter, and a long path or a locked file only skips caching (inferred, not yet run on Windows). A stray `__pycache__` under `.wavefoundry/framework/` is a defect to report, not routine cleanup.

Use the local docs-contract reviewer when project policy requires this lane. Explicit lane configuration enables creation from seed 241. When a request or risk first selects the lane later, brief the independent reviewer from the full installed seed 241 if the role is absent. Keep the reviewed tree read-only.

## Codebase and Documentation Questions (auto-Investigate) in AGENTS.md

Add this section to `AGENTS.md` after **Start Here** (or immediately before **Purpose** / product boundary). Seed it unconditionally — it applies once `docs/agents/investigator.md` exists (`seed-211`) and MCP search tools are expected; operators must not need to say **Investigate** for code or documentation Q&A.

```markdown
## Codebase and documentation questions (auto-Investigate)

Operators do **not** need to say **Investigate** for questions about how this repository's **code** or **documentation** works.

You may call the `code_*` retrieval tools directly at any time. The question is whether a user's question also needs the Investigator workflow.

**Pre-flight question — ask this before responding to any user message:** *does answering this need an investigation of how code or documentation works: a how-or-why question about a mechanism, usually across files?* If yes, use the Investigator workflow below. If a direct lookup answers it (where something is defined, the value of one setting), call the `code_*` tools directly. Surface forms vary infinitely ("how does X work", "tell me about X", "walk me through X", "I want to understand X", "describe the Y flow"); intent does not. Apply the intent check on every message, not just messages that obviously match a phrase pattern.

When the answer is yes (the message is primarily about **understanding or explaining** how source code or project docs work — including architecture, behavior contracts, and content under `docs/`) and is **not** a wave lifecycle shortcut from `docs/prompts/index.md` (**Plan spec**, **Implement wave**, **Close wave**, etc.), adopt the **Investigate** workflow:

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

**Retrieval-intent reminder:** calling `code_search`, `code_keyword`, `code_read`, `code_definition`, `code_outline`, `code_callhierarchy`, `code_references`, or `code_pattern` directly is always allowed. Apply the pre-flight question above to decide when to follow the Investigator workflow. **This applies to delegated work too:** when you spawn a subagent for code investigation or implementation, route it through a role-typed agent the host provides (`investigator` for investigation or `implementer` where available) or carry the MCP-first directive in its prompt — check the receiving worker's actual tools and allowlist rather than assuming inherited MCP access; follow seed 180's host-neutral orchestration fallback when unavailable and MCP-first when available, so a bare general-purpose subagent grepping by habit is the same defect; a worker on a host that defers MCP tools loads them and confirms they are callable before its first retrieval, and falls back only with a `Gapfill:` note naming why (seed 020 Retrieval Rules, seed 180); a deferred tool that has not been loaded is not unavailable (the exploration order lives in `seed-180`/`seed-211` — do not restate it).

Explicit shortcut **Investigate** remains available in `docs/prompts/index.md` when the operator wants to name the mode.
```

**Cursor thin pointer** (`.cursor/rules/project-context.mdc`) — one line under startup or guardrails: `Follow \`.cursor/rules/auto-investigate.mdc\` for code and documentation Q&A.` (full workflow lives in that always-on rule file.)

**All thin pointers** — seed the same one-line guardrail on every host entry file the project uses (`CLAUDE.md`, `.cursor/rules/project-context.mdc`, `.junie/guidelines.md`, `.github/copilot-instructions.md`, `WARP.md`, and any other pointer from task 2). Do not duplicate the full workflow:

`- Code and documentation Q&A: follow **Codebase and documentation questions (auto-Investigate)** in \`AGENTS.md\` and \`docs/agents/investigator.md\`; use Wavefoundry MCP (\`code_ask\`, \`docs_search\`) when attached; do not answer from memory alone.`

**Instruction-only hosts** (Codex without skills, Junie, Air, Warp, and any host without rules/subagents/skills) rely on tier 1 + tier 2 only — no extra files required.

### Auto-Investigate routing by agent capability

After installing `docs/agents/investigator.md` (`seed-211`), record routing in `docs/agents/platform-mapping.md` and run **`render_agent_surfaces.py`** (via `render_platform_surfaces.py`) to populate tier 2–3 files. Source of truth for generated bodies: `.wavefoundry/framework/scripts/render_agent_surfaces.py`. Operators must not need to say **Investigate** for code or documentation Q&A on **any** host.

**Tier 1 (all hosts):** `AGENTS.md` § **Codebase and documentation questions (auto-Investigate)** + `docs/agents/investigator.md`.

**Tier 2 (all seeded thin pointers):** one guardrail bullet (see above) in each host entry file.

**Tier 3 (optional native — only when the host supports it):** the surfaces below **reinforce** tier 1; they do not replace it. Skip tier 3 for hosts that have no equivalent (Junie, Air, Warp, Windsurf, Copilot use tier 1–2 plus MCP when configured).

**Cursor** (when enabled) — `.cursor/rules/auto-investigate.mdc` (`alwaysApply: true`):

```markdown
---
description: Use the Investigator workflow for questions about how code and documentation work (code_ask, docs_search, validated reads); direct code_* lookups are always allowed
globs: ["**/*"]
alwaysApply: true
---

# Auto-Investigate (Cursor — optional native surface)

Canonical rules: \`AGENTS.md\` auto-Investigate section + \`docs/agents/investigator.md\`. Applies unless the user invokes a wave lifecycle command from \`docs/prompts/index.md\`.

You may call the \`code_*\` tools directly at any time; a direct lookup, such as finding where something is defined, needs no Investigator workflow. When answering needs an investigation of how source code or project docs work:

1. Read \`AGENTS.md\` § **Codebase and documentation questions (auto-Investigate)** and \`docs/agents/investigator.md\`.
2. Call Wavefoundry MCP \`code_ask\` / \`docs_search\` (see \`.cursor/mcp.json\`).
3. Complete Investigator Pass 3 before answering.
4. Prefer MCP over raw grep for orientation; use a read-only subagent for large investigations.
```

**Claude Code** (when enabled) — `.claude/agents/investigator.md` (subagent; `description` must include **PROACTIVELY** so Claude delegates questions about how code or docs work):

```markdown
---
name: investigator
description: PROACTIVELY use when the user asks how this repository's source code or project documentation works and answering needs an investigation — behavior, architecture, behavior contracts, framework scripts, indexing, chunking, or retrieval. A direct lookup, such as finding a definition or reading one value, needs no subagent. Do not use for wave lifecycle commands (Plan spec, Implement wave, Close wave, Prepare wave, etc.). Use wf-explain for plan, spec or wave walkthroughs, even when checking evidence.
tools: Read, Grep, Glob, Bash, ToolSearch, mcp__wavefoundry__code_ask, mcp__wavefoundry__code_search, mcp__wavefoundry__code_keyword, mcp__wavefoundry__code_read, mcp__wavefoundry__code_outline, mcp__wavefoundry__code_definition, mcp__wavefoundry__code_references, mcp__wavefoundry__code_callhierarchy, mcp__wavefoundry__code_dependencies, mcp__wavefoundry__code_impact, mcp__wavefoundry__code_list_files, mcp__wavefoundry__code_constants, mcp__wavefoundry__code_pattern, mcp__wavefoundry__code_callgraph, mcp__wavefoundry__code_graph_path, mcp__wavefoundry__code_graph_community, mcp__wavefoundry__docs_search, mcp__wavefoundry__seed_get
---

# Investigator (Claude Code subagent)

Canonical role for all hosts: \`docs/agents/investigator.md\` + \`AGENTS.md\` auto-Investigate section. Use wavefoundry MCP when attached — load and prefer the \`code_*\` tools (via \`ToolSearch\` when the host defers schemas) over grep/raw reads, per the run contract's Retrieval Rules. Read-only here — architecture writes stay in the main session.
```

**Wrapper model/effort defaults (Investigator and factor-review alike).** Fresh wrappers omit `model:` and `effort:` frontmatter; do not replace a fixed pin with `model: inherit`. Follow seed 180's task-fit selection at delegation time using the host's available controls. Preserve existing operator choices, including `inherit` and unknown future values; a value alone does not establish framework ownership. Use seed 160's editing pass to retire a pin only with provenance or explicit scoped operator direction.

**Wrapper `tools:` allowlist contract (every Claude Code wrapper this seed generates — investigator and factor-review alike).** An explicit `tools:` allowlist is not additive: a wrapper that omits the MCP tools cannot call them, no matter what its body or the canonical role doc instructs — the wrapper would contradict itself. Every generated wrapper allowlist must therefore include the read-only Wavefoundry retrieval tools exactly as in the investigator template above: the `code_*` navigation/query tools plus `docs_search`, `seed_get`, and `ToolSearch` (so hosts that defer MCP tool schemas can load them on demand). Never grant the server-level pattern (`mcp__wavefoundry` or `mcp__wavefoundry__*`) — it would include write-capable and lifecycle-mutating `wave_*` tools, and reviewer/investigator wrappers are read-only by contract. Exact tool names are the fail-safe form: on a host or repo where an entry is not honored (for example, the MCP server is not attached), the wrapper degrades to its non-MCP tools rather than ever gaining mutators. The wrapper **body** carries a matching retrieval bullet: load and prefer the Wavefoundry `code_*` MCP tools (via the host's schema loader, e.g. `ToolSearch`) over grep/raw reads for locating and understanding code. Factor-review wrapper bullets additionally carry the claim-backing clause inline (back any how-many/blast-radius claim with `code_references`/`code_callhierarchy`) and point to the full posture in `docs/contributing/agent-team-workflow.md` § **Retrieval Posture (All Lanes)**; the investigator wrapper's bullet may defer both to its canonical role doc, which owns the full retrieval loop. The bullet keeps the posture visible even when the subagent never reads the canonical role doc.

`CLAUDE.md` must tell the main session to use `.mcp.json` for MCP and include this routing guidance. The main session delegates every code or documentation question that needs investigation to the `investigator` subagent. If `investigator` is unavailable, the main session follows `docs/agents/investigator.md` directly. Keep direct lookups and wave lifecycle commands in the main session. Give plan, spec or wave walkthroughs priority in the main session with `wf-explain`, including proposed work, delivered work and teach-back. “Explain this wave” stays a walkthrough even when checking evidence. “Explain how authentication works in this wave” goes to the `investigator` subagent.

**Codex** (when enabled) — `.codex/skills/wf-investigate/SKILL.md` (registry-rendered; all framework skills carry the `wf-` kebab-case namespace so `/wf` filters a host's skill list to the family):

```markdown
---
name: wf-investigate
description: PROACTIVELY use when the user asks how repository source code or project documentation works and answering needs an investigation. A direct lookup needs no skill; call the code_* tools directly. Not for wave lifecycle commands.
---

Read \`AGENTS.md\` auto-Investigate section and \`docs/agents/investigator.md\`. Use \`code_ask\` / \`docs_search\`; complete Pass 3 before answering.
```

A leftover pre-namespace `.codex/skills/auto-guru/SKILL.md` from an older install is stale-cleaned by the render pass. Ensure `.gitignore` does not exclude `.codex/skills/` (track project skills like other framework-managed platform files).

**Windsurf, Copilot, Junie, Air, Warp** — no tier-3 file required. Seed tier 1 in `AGENTS.md` and tier 2 in the host thin pointer; attach MCP per `AGENTS.md` when the operator uses that host. Windsurf/Copilot may also use existing hook surfaces from this seed — hooks enforce edit gates, not Investigator routing.

Add to `AGENTS.md` auto-Investigate section an **Agent platform routing** subsection: three tiers above, optional native table (Cursor / Claude / Codex), and a row that tier 1–2 suffice for all other hosts.

## Per-Area `AGENTS.md` Context + Root `@AGENTS.md` Bridge (vendor-neutral)

Vendor-neutral per-area context, reached on demand — no per-folder bridge files, and `@import` used in exactly one place (the root).

**Root `@import` bridge (the only `@import`).** The renderer updates an existing root `CLAUDE.md` even when the project has no Investigator role. It writes a real `@AGENTS.md` import (a marker block produced by `render_agent_surfaces.py`), replacing the prose "read `AGENTS.md` first" pointer. This makes the root `AGENTS.md` the single source of truth that Claude loads deterministically and that `AGENTS.md`-native agents (Codex, etc.) read directly. Inside the markers, after the import, the block carries one compaction line telling Claude what to preserve through compaction (open wave and change ids, scoped operator authorizations and pending decisions, files modified, exact verification commands and their last results; never an approval the operator did not give) and to recheck mutable state such as open gates and wave status with the tools after resuming. Do **not** introduce `@import` anywhere except the root `CLAUDE.md`, and do **not** create `CLAUDE.md` bridge files in subdirectories. Re-run `render_platform_surfaces.py` (which calls `render_agent_surfaces.py`) after upgrade; do not hand-edit the `wave:root-bridge` marker region.

**Root convention line.** The root `AGENTS.md` must carry a standing instruction: *before working in an area of the codebase, consult that area's `AGENTS.md` if present, orienting first from the generated codebase map (`docs/references/codebase-map.md`)*. This same operating instruction is woven into the run-contract seed (`020`) so it renders into **every** host agent surface, not just the root `AGENTS.md` body.

**Per-area `AGENTS.md` (major areas only, agent-drafted + human-refined).** Major subsystems (the bounded top-tier areas the codebase map identifies — `gen_codebase_map.py:compute_areas` — and the deployable units from the `seed-030` architecture handoff) carry a vendor-neutral `AGENTS.md` with local conventions/gotchas/intent. This is the codebase map's highest-value content: the part the `code_*` tools cannot synthesize, indexed so it surfaces in `docs_search`/`code_ask` when working in that area. **During inventory (`seed-030`) the agent authors a grounded initial draft for each major area** — purpose, key conventions, non-obvious gotchas/intent, entry points — and **humans refine** it. This is a one-time inventory-authored artifact (the same trust model as `docs/repo-index.md`/domain-map), NOT regenerated on every build, with hard guardrails: major areas only, every line evidence-grounded, no boilerplate (leave an area unwritten when it has no real local context), never overwrite an existing file. The `gen_codebase_map.py --scaffold-area-contexts` tool stays **slot-only** — opt-in, idempotent, creates an empty stub, never overwrites, never authors content — for operators who want slots without drafts. The codebase map names each existing area's repo-relative `AGENTS.md` path as prose.

**Keeping the map pointed at the product.** The codebase map excludes generated and vendored/third-party trees from the orientation tier so a cold-start agent lands on product code, not bundled dependencies. Generated code is detected automatically; vendored/third-party trees are an explicit signal the agent records during inventory — `vendored_paths` globs in `docs/repo-profile.json` (or `.gitattributes linguist-vendored`), per `seed-030`. Excluded trees collapse into a footer count and stay `code_*`-searchable.

## Hook Contract

Use `wf render-surfaces` to materialize tracked hook entrypoints and merged settings files for every enabled platform. For each entrypoint the renderer writes a **single** self-contained Python body, `<name>.py` (`chmod +x`), which self-bootstraps into the tool venv; the `.sh`/`.cmd`/extensionless trampolines were retired and a re-render removes any left by an older install. Serialize each host's verified schema and root contract: use a host-provided owner-root or config-relative anchor where one exists, otherwise retain and document that host's repository-root launch requirement. Never recover identity by searching upward from the caller cwd; a nested Wavefoundry install must not be allowed to replace the configuration owner's project. Prefer `wf render-surfaces` over hand-editing each hook file independently (see task 13).

### Shared hook policy (all platforms)

- **Canonical guard override file** — use exactly this repo-global schema at `.wavefoundry/guard-overrides.json` for temporary approvals; do not introduce provider-specific sentinel files:
```json
{
 "framework_edit_allowed": { "enabled": false },
 "seed_edit_allowed": { "enabled": false }
}
```
- **Canonical ignore rule** — keep this exact rule in `.gitignore` so Wavefoundry's local approval state is never committed:
```gitignore
.wavefoundry/guard-overrides.json
```
Preserve the personal-override carve-out (the framework tree can be tracked, but the override file itself stays uncommitted):
```gitignore
.wavefoundry/guard-overrides.json
```
- **Framework distribution zip drops (do not commit)** — the version-controlled pack is the unpacked tree under `.wavefoundry/framework/` (including sources consumed by `scripts/build_pack.py`). Zip archives at the repository root such as `wavefoundry-*.zip` are for local unpack or transport only; **never commit them**. If a repository still tracks an older zip, remove it from the index (`git rm --cached <file>.zip`) and rely on ignore rules. When the following anchored block is missing from `.gitignore`, add it (leading `/` limits matches to repository root):
```gitignore
# Wavefoundry framework pack archives (tracked source lives under .wavefoundry/framework/; do not commit zip drops)
/wavefoundry-*.zip
```
- **Wavefoundry runtime files (never commit)** — the framework writes per-machine runtime files on every dashboard start and during upgrade. They are regenerated on each run (same class as the semantic indexes) and must be gitignored so they do not appear dirty or get committed accidentally. **This block (which ends with the same `/wavefoundry-*.zip` pack-drop rule shown above) is written programmatically and idempotently by `render_gitignore_block` (in `render_platform_surfaces.py`), which `render_platform_surfaces.main()` runs on every `wf setup` / `wf render-surfaces` / upgrade — so it is enforced and self-heals existing repos (it is the authoritative writer; do not rely on hand-editing, which silently failed when a repo was not a git repo at install time).** The agent's job is to verify the marker-delimited `# >>> wavefoundry runtime …` block is present (run `wf render-surfaces` if not) and to add any project-specific rules only OUTSIDE that managed region. The canonical entries, reproduced verbatim from `render_platform_surfaces._GITIGNORE_BLOCK` and bound to it by a framework parity test so the two cannot drift:
```gitignore
# Wavefoundry runtime state files (host-local — never commit)
.wavefoundry/dashboard-server.json
.wavefoundry/upgrade-in-progress.json
.wavefoundry/guard-overrides.json

# Wavefoundry runtime lock files (host-local process/test locks — never commit)
.wavefoundry/**/*.lock
.wavefoundry/locks/

# Wavefoundry runtime logs (upgrade, index build, dashboard)
.wavefoundry/logs/

# Wavefoundry semantic index (binary + per-machine — never commit)
.wavefoundry/index/
.wavefoundry/framework/index/

# Wavefoundry runtime caches, including the Python bytecode cache (per-machine; never commit)
.wavefoundry/cache/

# Wavefoundry disposable work (local review aids and scratch — never commit)
.wavefoundry/work/

# Wavefoundry upgrade recovery assets (generated locally — never commit)
.wavefoundry/upgrade-assets/
.wavefoundry/framework.rollback-*/
.wavefoundry/framework/BRIDGE-ROLLBACK.json

# Wavefoundry framework pack archives (tracked source lives under .wavefoundry/framework/; do not commit zip drops)
/wavefoundry-*.zip
```
For `.wavefoundry/work/`, report any tracked scratch and never automatically untrack it. For older runtime entries already tracked (e.g. `dashboard-server.json` committed before this rule existed), untrack them without deleting them: `git rm --cached .wavefoundry/dashboard-server.json` (repeat for each tracked file). A gitignored file that remains tracked continues to appear dirty in `git status` and will churn live pid/port/url into history on every dashboard restart until it is removed from the index.
- **Operator-owned `git commit` (policy, not hooks)** — document in `AGENTS.md` and `docs/contributing/build-and-verification.md` that **agents must not** run `git commit` unless the operator explicitly instructs them to finalize that commit in the **current** request after review; default is to hand off a suggested message and diff for the operator to commit locally. The policy must also say that agents do **not** infer commit approval from broad phrases like "go ahead", "ship it", or "commit the changes": before any commit, the agent must present or confirm the exact commit scope and receive a clear finalization instruction for that reviewed scope. Do not rely on shell hooks or env-var bypasses for this — keep it as explicit workflow policy.
- **Project-specific post-edit checks** — when a repository needs additional formatter or validator hooks beyond the generic docs gate, define and render those as repo-local adaptations rather than hard-coding project paths into the shared framework.

### Wavefoundry MCP — docs gate for agents

Seeded **`AGENTS.md`**, **`CLAUDE.md`**, thin pointers, and **`docs/prompts/*`** must instruct **agents** to prefer MCP **`wf_validate_docs`** (docs lint results), **`wf_garden_docs`** (metadata gardening; follow the tool `mode` contract), and **`wf_audit`** (combined wave + validation + index readout) over shelling out to **`wf docs-lint`** / **`wf docs-gardener`**. Treat the **`wf`** dispatcher subcommands as **CLI / hook / CI** fallbacks when MCP is not attached. Hooks below **cannot** call MCP and therefore still invoke **`wf docs-lint`** — that does not change MCP-first agent guidance.

**Docs-feedback cadence is two-tiered.** The post-edit hook and successful documentation-writing MCP operations run the incremental changed-set lint (`docs_lint.py --changed`) for routine, fast feedback; it is advisory and does not replace a full corpus result. Agent surfaces must say that agents normally rely on this automatic feedback while editing, rather than manually running full lint after every doc edit. Require the full docs gate at explicit integrity boundaries: an agent's final validation or handoff, `wf_validate_docs` / `wf_audit`, Prepare, Review, Close, installation, and upgrade. A changed workflow config, prompt-surface manifest, or repo profile must automatically escalate the incremental path to a full scan. By default `wf_garden_docs` stamps a Git-changed markdown document only when its content differs from `HEAD` outside the `Last verified` line and it changed since its stamp, so an uncommitted document is not re-dated on every later day; agents must use an explicit path mode for new untracked docs when their timestamp needs refresh.

This MCP-first principle extends beyond docs validation to **all wave and plan state queries**: before reaching for `ls`, `grep`, or filesystem tools to answer any question about wave state, plans, or specs, agents must check the MCP tool list first. `wf_list_plans` (pending changes not yet admitted to a wave), `wf_list_waves`, `wf_current_wave`, and `wf_get_spec` return structured answers directly. Seeded `AGENTS.md` must include this guidance in its MCP or docs-gate section.

The same principle applies to **literal-identifier and cross-surface text sweeps across docs, config, and prompts** — not only source-code navigation. `code_keyword` and `code_pattern` index every repository file (markdown, JSON, TOML, config, prompts), and `docs_search` covers documentation; reach for them before `grep`/`rg` when reconciling renamed identifiers across docs + config (role renames, config-key renames during upgrade — the highest-drift-risk sweeps). Shell text search remains correct for operations the index cannot answer: git inspection (`git status`/`diff`/`log`), exact byte-level file-state checks, and key-presence verification in config files. Record a `Gapfill:` note when shell was used for a sweep MCP could have answered, per the implementer rule below.

### Shared hook purposes (apply on every host per its pre/post capability)

- **Seed protection** — block (or warn+halt where pre-write is unavailable) edits to `*.prompt.md` files under `.wavefoundry/framework/` unless `.wavefoundry/guard-overrides.json` sets `seed_edit_allowed.enabled` to `true`. Ask the operator before opening the gate with `wf_open_gate(gate="seed_edit_allowed")` and close it with `wf_close_gate` when the edits finish.
- **Framework plan gate** — block (or warn+halt) broad framework-maintenance edits to `.wavefoundry/framework/`, `docs/prompts/`, `AGENTS.md`, and tracked hook configs unless `.wavefoundry/guard-overrides.json` records the operator’s approval. After the operator approves the file-level plan, open the gate with `wf_open_gate(gate="framework_edit_allowed")`. Close it when the edits finish.
- **`docs-lint` hook** — run incremental **`wf docs-lint --changed`** after any Edit/Write to files under `docs/`, failing the hook when changed-file validation fails (subprocess hook path; not MCP). Full corpus validation remains the explicit integrity-boundary gate.

### Per-platform capability matrix

| Tool or Host | Pre-write block | Post-write validation | Config file |
|--------------|------------------------------------------------------|---------------------------------------------------------|--------------------------------------------------------------------|
| Claude Code | ✅ `PreToolUse` seed protection + framework plan gate | ✅ `PostToolUse` `docs-lint` | `.claude/settings.json` |
| Cursor | ⚠️ `afterFileEdit` warn+halt (write already landed) | ✅ `afterFileEdit` `docs-lint` | `.cursor/hooks.json` |
| Windsurf | ✅ `pre_write_code` true blocking (exit code 2) | ✅ `post_write_code` `docs-lint` | `.windsurf/hooks.json` |
| Copilot | ✅ `preToolUse` seed + framework approval | ✅ `postToolUse` `docs-lint` | `.github/hooks/hooks.json` |
| Codex | ❌ instruction-only | ❌ | `AGENTS.md`, `docs/prompts/`, `.codex/skills/wf-investigate/SKILL.md` |
| Air | ❌ hosted-provider only | ❌ hosted-provider only | existing provider wrappers only |
| Junie | ❌ instruction-only (`AGENTS.md`, `.junie/guidelines.md`) | ❌ | `.junie/guidelines.md` |
| Warp | ❌ instruction-only | ❌ | `WARP.md` |

Known limits of the edit gates (state these to targets; do not describe the gates as complete isolation):

- **The shell tool is not gated on any host.** An agent that writes a file through a shell command (Claude `Bash`, Copilot `bash`/`powershell`, a terminal) bypasses every pre-write gate.
- **File-writing MCP tools are gated on Claude only by a recognised path field.** The Claude pre-edit hook has no matcher, so it receives every tool call. It exempts the Wavefoundry read-tier MCP tools, and blocks another tool, such as a write through the Wavefoundry server or a third-party server, only when its input names a gated path in a path field the hook recognises (for example `file_path`, `notebook_path`, `path` or `tool_info.file_path`); any other call goes through with a compatibility warning.
- **Check-then-use.** A hook resolves and classifies the path, and then the host performs the write; a path swapped in between (for example by retargeting a symlink) is written unchecked. Exploiting that window needs an actor who can already write the repository.
- **Codex `apply_patch` is not gated.** The `Stop` command runs after the turn. Enforce edit rules through `AGENTS.md`.
- **A missing `python3` fails open on Claude and Windsurf.** The launcher needs `python3` on `PATH`; when it is missing the shell returns 127, not 2, and those hosts treat any exit other than 2 as allow. (Copilot denies on any non-zero `preToolUse` exit.)

For Codex, Air, Junie, and Warp, reinforce edit rules in `AGENTS.md` and the respective thin-pointer or native-wrapper files only.

### Shared Stop command for Claude Code and Codex

Render one managed `Stop` command per enabled host with `timeout` 30 seconds and `statusMessage` set to `Finishing Wavefoundry tasks...`. Both launch `.wavefoundry/framework/scripts/stop_coordinator.py <host>`. The coordinator reads one bounded payload and evaluates the optional honest-account check before capture. Only that check can return a continuation. Session capture, detached Context Efficiency projection and pending index refresh run independently of assessment opt-in.

For Codex, render `.codex/hooks.json` with the isolated `python3 -I -c` launcher and its `commandWindows` form. Resolve the coordinator only from the session working directory. Never search parents or require `.claude/`. Codex has no managed `PostToolUse` hook. Without a pending marker, Codex checks an existing index in a detached worker and schedules an incremental refresh only for confirmed stale inputs.

### Claude Code

Seed or update `.claude/settings.json` with the hooks below. **Merge with any existing hooks — do not replace the entire file.** The render also sets `"attribution": {"commit": ""}` when no `attribution.commit` value exists, so Claude Code adds no co-author trailer to commits, matching the run contract's commit-message rule; an existing value, its sibling keys, and an `attribution` that is not an object are left alone. `.claude/settings.json` is not read by Cursor, Codex, Windsurf, or other tools, so the behavioral rules must also be present in `AGENTS.md`, `CLAUDE.md`, and other platform thin-pointer files.

```json
{
 "hooks": {
 "PreToolUse": [ { "hooks": [ { "type": "command", "command": "python3 \".claude/hooks/pre-edit.py\"", "statusMessage": "Checking framework edit gates..." } ] } ],
 "PostToolUse": [
 { "matcher": "Edit|Write|MultiEdit|NotebookEdit", "hooks": [ { "type": "command", "command": "python3 \".claude/hooks/post-edit.py\"", "statusMessage": "Running docs gates..." } ] }
 ],
 "Stop": [
 { "hooks": [ { "type": "command", "command": "python3 \".claude/hooks/wf-stop.py\"", "statusMessage": "Finishing Wavefoundry tasks...", "timeout": 30 } ] }
 ],
 "SessionStart": [
 { "matcher": "startup|resume|clear", "hooks": [ { "type": "command", "command": "python3 \".claude/hooks/wf-session-start.py\"", "statusMessage": "Checking Wavefoundry setup readiness...", "timeout": 15 } ] }
 ]
 }
}
```

The rendered commands resolve each body from `CLAUDE_PROJECT_DIR`; the JSON above shows the shape, not the exact launcher text. PreToolUse omits the matcher so the pre-edit classifier receives unfamiliar tools too. PostToolUse keeps the exact `Edit|Write|MultiEdit|NotebookEdit` alternatives; `NotebookEdit` sends its path as `tool_input.notebook_path`. The pre-edit hook blocks (exit 2) empty, invalid or non-object JSON and edits or unnamed payloads without a recognisable path. Known read/shell identities retain their exemption; on Claude, every Wavefoundry MCP tool whose effective tier is read shares it, including a distribution's declared read-tier aliases, overrides, replacements and extension tools. Unfamiliar names receive a compatibility diagnostic and every supported explicit path is checked; absent supported paths remain advisory. This does not inspect shell commands, arbitrary patch text or unknown argument schemas. Unfamiliar tools do not trigger post-edit lint/index work.

Generated entrypoints (single `<name>.py` body each):
- `.claude/hooks/pre-edit.py` — seed protection + framework plan gate
- `.claude/hooks/post-edit.py` — `docs-lint`
- `.claude/hooks/wf-stop.py` — thin launcher for `stop_coordinator.py claude` in the project identified by `CLAUDE_PROJECT_DIR`
- `.claude/hooks/wf-session-start.py` — setup-readiness report at session start and resume; runs the read-only check before any tool-environment activation, is silent when ready, reports and asks otherwise, never runs setup, and always exits 0
- `.claude/hooks/simulate-hooks.py` — local test harness for the above

**MCP permission allowlist (renderer-owned, rendered on the upgrade/install path).** The install and upgrade renders also merge a framework-owned MCP allowlist into the same `.claude/settings.json` `permissions.allow` array, derived from the canonical tool roster (`.wavefoundry/framework/scripts/mcp_tool_roster.py`) so tool renames self-heal on the next upgrade. Contract:

- Claude Code renders read tools by default. Set `"wavefoundryAllowLowRiskWriteTools": true` in `.claude/settings.json` to also allow the bounded writes listed below. Closes, review evidence, edit gates, running sensors and upgrades still prompt unless the operator has supplied another permission rule.
- Low-risk tools: `wf_mark_ac`, `wf_mark_task`, `wf_garden_docs`, `index_build`, `index_optimize`, `wf_new_bug`, `wf_new_spec`, `wf_new_documentation`, `wf_new_enhancement`, `wf_new_feature`, `wf_new_maintenance`, `wf_new_operations`, `wf_new_refactor`, `wf_new_task`, `wf_new_tech_debt`, `wf_memory_eval`.
- The full-write key `"wavefoundryAllowWriteTools": true` includes every write tool. With this opt-in, closing waves and opening edit gates no longer prompt at the host. Use it only if the team accepts relying on the lifecycle gates and operator instructions. Both keys are operator-authored outside the managed block, and the renderer only reads them.
- For an individual opt-in, add a tool rule to `permissions.allow`. The renderer preserves hand-authored rules across renders. If a tool is renamed, the operator updates the hand-authored rule.
- The renderer records exactly which entries it emitted under the top-level `"wavefoundryManagedAllow"` provenance key and on later renders adds/removes **only** entries it recorded emitting. Ownership is never inferred from the `mcp__wavefoundry__` name prefix: operator-authored rules, including rules that happen to name a wavefoundry tool, survive every render, as do all deny/ask entries and unknown keys (preserved value-identically under the canonical `indent=2` re-serialization).
- Permissions rendering is **operator-approved, not structurally unreachable by an agent**, and the guidance must say so plainly. The renderer emits permissions only when its explicit include-permissions switch is passed, and the agent-invocable `wf_sync_surfaces` render never passes it (it never touches `permissions` content, pinned by test), so no agent can widen its own allow rules through the surface-sync path. Two paths that do render permissions are agent-reachable and are accepted with a stated boundary: (1) `wf_upgrade` is an ordinary agent-callable MCP tool whose first phase runs the upgrade orchestration and therefore renders. With both opt-ins off, the render selects read tools. The low-risk key adds the reviewed subset. Only the full-write key allows the upgrade tool itself. (2) The renderer's include-permissions switch can be passed through the `wf` dispatcher, which forwards argv verbatim; that is an accepted residual outside the threat model, because an agent holding unrestricted shell access can write `.claude/settings.json` directly and the switch grants it nothing new.
- The knob's protection is a **host guarantee, not a framework one**. `.claude/settings.json` is operator territory because the host prompts before an agent edits it; the framework's own pre-edit guard on that file is the `framework_edit_allowed` gate, which an agent can open through its own gate tool. Writing the knob therefore needs exactly the same capability as writing the rendered rules by hand, so the knob is not a weaker link than the file it lives in, but it is not out of an agent's structural reach either. Document it as operator-owned by host enforcement plus prompt policy, never as framework-enforced isolation.
- The upgrade output names the rendered permissions delta as an explicit operator consent line; read it rather than treating the render as a silent mechanical step.
- **How a rendered rule actually goes away.** The merge is declarative: every roster-desired rule the renderer does not find in `permissions.allow` is appended and claimed on the next render, so deleting a rule from the allow array (whether or not you also delete it from `wavefoundryManagedAllow`) is undone by the next upgrade or install render. Provenance governs only the PRUNING of rules that are no longer desired. The three real levers are: (1) add a host `deny` entry for the rule, which suppresses it permanently because deny wins over allow in Claude Code; (2) clear the full-write key for full-write rules and also clear `wavefoundryAllowLowRiskWriteTools` for rules in the low-risk subset. The next render prunes claimed rules whose selection has ended; (3) remove the rule from `wavefoundryManagedAllow` while LEAVING it in `permissions.allow`, which suppresses nothing but converts the rule to operator-owned so it survives a future roster retirement instead of being pruned. Never describe (3) as a way to drop a rule.
- **When the block first appears.** A fresh install (`wf setup`) and a protocol-bridge upgrade render the permissions block immediately. An ordinary upgrade of an existing target also renders it during that same upgrade, but only because of deliberate backstops in the upgrade's later phases: the in-process upgrade orchestrator is pre-extraction code, so on the transition upgrade the surface-rendering phase runs the OLD renderer, which has no permissions switch. The backstops run only from phases the upgrade executes in a SEPARATE process on the freshly extracted code, which is what closes that old-code window. The cleanup phase carries the site every upgrade path reaches; the index-refresh phase carries a second one for the flows that run it. Without them the block would first appear one full upgrade cycle later. If a target shows no permissions block after upgrading, let the next upgrade or a `wf setup` render it rather than hand-writing the rules.
- **Repos that already hand-maintain these rules.** The merge never claims a desired rule that is already present but unclaimed; that is exactly what lets an operator's wavefoundry-named rule survive a later roster retirement. The consequence for a repo whose committed `.claude/settings.json` already carries the read-tier rules: the render claims nothing, `wavefoundryManagedAllow` stays empty, those rules get NO rename self-heal, and the consent output reports them as already present and left unmanaged so the state is visible rather than silent. To hand them over to the renderer, delete the wavefoundry allow rules from `permissions.allow` and let the next upgrade or `wf setup` re-render them; the renderer then emits and claims them, and self-heal applies from that point on. Until that hand-over they stay operator-owned rules the operator must update by hand on every tool rename.

`.gitignore` tracks `.claude/skills/` and `.claude/hooks/` (for reusable operator skills and generated hook entrypoints). `.claude/settings.json` is a committed project-level file and must not be gitignored; `.claude/settings.local.json` is a personal override and should be gitignored (it stays fully operator-owned; the permissions renderer never touches it).

### Cursor

Cursor has **no pre-write event** — the earliest file-edit hook is `afterFileEdit`, which fires after the write has already landed. Seed protection is therefore warning-and-halt rather than true blocking; outputting `{"continue": false, ...}` to stdout stops the agent loop after the edit.

```json
{
 "version": 1,
 "hooks": {
 "afterFileEdit": [ { "command": "python3 \".cursor/hooks/after-file-edit.py\"" } ]
 }
}
```

Generated entrypoints (single `<name>.py` body each, launched via `python3 "<name>.py"`):
- `.cursor/hooks/after-file-edit.py` — runs Cursor gates in order and stops after the first blocking result
- `.cursor/hooks/seed-warn.py` — seed-protection warn+halt
- `.cursor/hooks/framework-plan-warn.py` — framework-plan-gate warn+halt
- `.cursor/hooks/docs-lint.py` — runs `wf docs-lint` after docs edits and halts with actionable output when the docs gate fails

`.gitignore` must track `.cursor/hooks.json` and `.cursor/hooks/` (`!.cursor/hooks.json` and `!.cursor/hooks/` carve-outs when `.cursor/` is broadly ignored). The repo-global `.wavefoundry/guard-overrides.json` override file remains gitignored.

### Windsurf (Codeium Cascade)

Windsurf has `pre_write_code` which fires **before** the write — true blocking via exit code 2.

```json
{
 "hooks": {
 "pre_write_code": [ { "command": "python3 \".windsurf/hooks/seed-protect.py\"", "working_directory": ".", "show_output": true } ],
 "post_write_code": [ { "command": "python3 \".windsurf/hooks/docs-lint.py\"", "working_directory": ".", "show_output": true } ]
 }
}
```

The `pre_write_code` command is shown in shape only: the renderer emits it fail-closed, as a one-line `python3 -c` launcher that runs the body with `runpy` and exits 2 if the body cannot run, so a broken hook blocks the write instead of allowing it. Hook bodies resolve the host's path against the repository before classifying it, so absolute, relative, symlinked and case-variant spellings of a guarded file are all recognized.

Generated entrypoints (single `<name>.py` body each; `post_write_code` is launched via `python3 "<name>.py"`):
- `.windsurf/hooks/seed-protect.py` — true-blocking seed protection
- `.windsurf/hooks/docs-lint.py` — runs `wf docs-lint` after docs edits and triggers the debounced incremental reindex for every edit, before reporting a lint failure

`.gitignore` tracks `.windsurf/hooks.json` and `.windsurf/hooks/`.

### GitHub Copilot (coding agent)

Use repository-tracked generated Python entrypoints for both blocking and post-edit validation so the gate logic stays reviewable and cross-platform.

Scope boundary:
- The framework may manage `.github/hooks/` for Copilot agent enforcement.
- The framework must **not** create or modify `.github/workflows/` GitHub Actions files as part of hook rendering.
- The framework must **not** create or modify local git hook scripts under `.git/hooks/`.

```json
{
 "version": 1,
 "hooks": {
 "preToolUse": [ { "type": "command", "bash": "python3 \".github/hooks/pre-tool-use.py\"", "powershell": "python3 \".github/hooks/pre-tool-use.py\"", "cwd": "." } ],
 "postToolUse": [ { "type": "command", "bash": "python3 \".github/hooks/post-tool-use.py\"", "powershell": "python3 \".github/hooks/post-tool-use.py\"", "cwd": "." } ]
 }
}
```

The `preToolUse` commands are shown in shape only: the renderer emits the same fail-closed one-line `python3 -c` launcher for `bash` and `powershell` (no `$` and no inner double quotes, so both shells pass it through unchanged), which exits 2 if the body cannot run.

Generated entrypoints (single `<name>.py` body each; `postToolUse` is launched via `python3 "<name>.py"`):
- `.github/hooks/pre-tool-use.py` — blocks seed-prompt edits and broad framework-maintenance edits per the guard-override file
- `.github/hooks/post-tool-use.py` — runs `wf docs-lint` after docs edits

Both bodies read Copilot's own payload shapes: the Copilot CLI and cloud agent form (`toolName`, with `toolArgs` as a JSON-encoded string whose `path` names the file) and the VS Code form (`tool_name`, `tool_input.filePath`, `tool_input.files` for a multi-file edit, or `tool_input.replacements[].filePath` for a multi-replace). They gate only Copilot's file-editing tools (`create`, `edit`, `write`, `str_replace_editor`, `str_replace_based_edit_tool`, `create_file`, `createFile`, `writeFile`, `insert_edit_into_file`, `replace_string_in_file`, `multi_replace_string_in_file`, `editFiles`, `edit_notebook_file`, `apply_patch`), so shell and read tools are never blocked. The text-editor tools (`str_replace_editor`, `str_replace_based_edit_tool`) are classified by their `command`: `view` is treated as a read, while any other command, or none, is treated as an edit. An edit tool whose path cannot be found, or unparseable stdin, is blocked. `apply_patch` is gated by the paths on its patch header lines (`*** Add File: `, `*** Update File: `, `*** Delete File: `, `*** Move to: `, so both sides of a move), read from the arguments' `input`, then `patch`, or a raw arguments string; an `apply_patch` whose paths cannot be read is blocked.

Keep `.github/copilot-instructions.md` as a thin pointer and route mechanical enforcement through `.github/hooks/hooks.json`.

## Junie

Junie does not ship the same hook surfaces as Cursor or Copilot. Rely on `AGENTS.md` and `.junie/guidelines.md` for seed and framework edit discipline (`seed_edit_allowed`, stage gate).

Do **not** add `.wavefoundry/framework/seeds/*.prompt.md` to `.aiignore` for Junie: in hosts that enforce `.aiignore`, that pattern blocks **reads** as well as writes, which hides canonical seeds from agents. The install renderer seeds `.aiignore` with **index directories only** (see `render_aiignore`).

## Per-Role Authoritative Seeds

When generating per-role docs at `docs/agents/<role>.md` and `docs/agents/specialists/<role>.md`, **read the authoritative per-role seed in full and incorporate its operating identity, responsibilities, modes, output shape, and salience triggers**. Generating a thin generic template from seed-050's structural fields alone produces shallower content than the role's authoritative seed carries.

Authoritative per-role seed pointers:

- `seed-211` — investigator (codebase/documentation investigation)
- `seed-212` — performance-reviewer
- `seed-213` — security-reviewer
- `seed-214` — architecture-reviewer
- `seed-215` — council-chair (framework-default council coordinator)
- `seed-216` — reality-checker (fixed Wave Council seat)
- `seed-217` — senior-engineering-challenger
- `seed-221` — code-reviewer
- `seed-222` — software-engineer
- `seed-223` — frontend-developer (when UI surface present)
- `seed-224` — data-engineer (when database/ETL present)
- `seed-225` — red-team (universal challenger + Wave Council Phase 1 primer)
- `seed-236` — archetype-council (operator-invoked Archetype Council)
- `seed-237` — council-review public prompt
- `seed-239` — qa-reviewer

**The three councils are always surfaced as specialist agents.** Canonical fresh-install location is `docs/agents/specialists/` (shown below); established repos with a flat `docs/agents/` layout may keep their existing location — `docs-lint` accepts either. The presence of all three role docs is load-bearing for council invocation; the directory they live in is a convention, not an enforced contract:

- `red-team.md` — read `seed-225` in full
- `council-chair.md` — read `seed-215` in full
- `archetype-council.md` — read `seed-236` in full

Generating thin generic templates for these three misses the framework's intent. Pull from the authoritative seeds; preserve protocol details, seat composition, swap-in lists, and the broader-scope framing (Archetype Council applies to plans, design docs, code, prose, decision narratives, naming, AC formulation — NOT text-only).

## `docs/agents/platform-mapping.md` — Availability Matrix

`docs/agents/platform-mapping.md` is the availability matrix the framework consults for "who can be invoked on this project." It is not a stub of intent; it is a record of fact. Its content must reflect on-disk state at the moment it is written.

**Write timing.** Write `platform-mapping.md` **after** the canonical role docs and native wrappers have been written to disk in this seed's run (the generic role docs, factor-review docs when applicable, and any universal/archetype specialist docs the install configuration enables). Persona rows are appended later by `seed-120` (which owns persona synthesis). Writing the mapping table before the underlying docs exist produces a file that claims roles are available when they are not.

**Pending-bootstrap stub.** If for any reason this seed must write `platform-mapping.md` before any per-role docs exist on disk (rare — e.g., a partial install that creates the file ahead of role-doc generation, or an upgrade harness that pre-touches the file), write the following stub instead of the normal mapping table:

```markdown
# Agent Platform Mapping

Owner: Engineering
Status: pending
Last verified: <YYYY-MM-DD>

> **Pending agent surface bootstrap.** No per-role docs exist on disk yet. Run **Init agent surfaces** (seed-050) to generate them; this file becomes the availability matrix once roles exist.
```

An unconditional "all roles available" stub is factually wrong before role docs exist, hides the missing-seed-050 failure mode behind a misleading availability claim, and was a documented retrospective failure. The conditional shape lets `wf_audit_install` and the dashboard report honest state.

**Skills subsection.** Whenever a skill host root exists (`.claude/`, `.codex/`, or `.agents/`, the same activation predicate seed-100 and `render_agent_surfaces.render_skills` use), `platform-mapping.md` also carries a **Skills** subsection (any heading level, heading text beginning with `Skills`, anywhere in the file after the header block; this framework repository keeps it under the auto-Investigate routing tier-3 notes), because seed-100 tells `docs/prompts/index.md` to point at `docs/agents/platform-mapping.md` § Skills for rendering and gating detail. Like the matrix it is a record of on-disk fact: write it after the `render_agent_surfaces` pass (task 20) has produced the skill directories, and refresh it whenever that pass runs again. It states:

- the active host skill directories (`.claude/skills/`, `.codex/skills/`, `.agents/skills/`, whichever roots exist);
- the skills actually rendered in this repository, listed from disk (never copied from a seed or from another repository), so a doc-gated skill is claimed only where its backing doc exists;
- the gating rules: skills render on `wf setup` and **Upgrade Wavefoundry**; a `requires_doc`-gated skill renders only where its backing doc exists (`wf-investigate` on `docs/agents/investigator.md`; `wf-package`, `wf-code-cleanup`, `wf-techdocs`, `wf-envision`, and `wf-plan-arc` on their prompt docs, `wf-techdocs` therefore in every target once `docs/prompts/refresh-techdocs.prompt.md` has been rendered); skill rendering is independent of `enabled_agent_roles`, which gates agent-role wrappers, not skills; every workflow skill body is a thin pointer to the backing `docs/prompts/*.prompt.md`, so the phrase and the skill run the identical workflow; tool-only skills such as `wf-stats` instead call their MCP tool and explain result presentation without a backing prompt or independent computation; on the Claude host only, the operator-owned skills (`wf-close-wave`, `wf-close-spec`, `wf-package` and `wf-upgrade`) carry `disable-model-invocation: true`, so Claude does not invoke them on its own and the operator runs them by name.

Upgrades re-verify the listed set against the rendered directories (seed-160 checklist), so registry growth cannot leave the section stale.

## Canonical Agent Doc Structure

Agent docs in `docs/agents/` are rendered directly in the dashboard — write them for human readability, not just machine parsing. The dashboard renders the full document body with markdown formatting (headings, bold, bullet lists). Authors should treat `## Operating Identity` and `## Responsibilities` as the primary human-facing sections.

### Required Metadata Fields

Every agent role doc in `docs/agents/` must include the following metadata fields in the header block (after the H1 title, before the first H2 section):

```
Owner: <team or owner name>
Status: active
Role: <role-slug matching the filename without .md>
Category: <build|review|coordinate|specialist|factor|operate|journal|factors>
Last verified: <YYYY-MM-DD>
```

> **Every generated role doc MUST include `Role: <role-slug>` in the header.**
> The dashboard classifies agents by this field; a doc missing `Role:` is **invisible** — it does not appear in the Agents panel, does not count toward role coverage, and is silently skipped without warning. `docs-lint` enforces this on every `docs/agents/*.md` file; the `wf_audit_install` MCP tool surfaces lint failures so the gap fails fast at install time rather than at first dashboard load.

`Role:` is the inclusion gate that tells the dashboard this file is an agent role doc. Files without `Role:` (e.g. `session-handoff.md`, `platform-mapping.md`, `README.md`) are not role docs and will be excluded from the Agents panel. The `Role:` value must match the filename slug (e.g. `Role: code-reviewer` for `code-reviewer.md`). `Category:` is the separate dashboard grouping field; use it to control which bucket the dashboard renders without reusing `Role:` for presentation.

### Canonical H2 Headings and Section Order

Use the following heading strings exactly. Only include sections relevant to the role — omit sections that do not apply rather than leaving them empty.

**Preferred section order:**

1. `## Operating Identity` — 2–5 sentences describing the role's stance, priorities, and what success looks like. Do not duplicate content already in `AGENTS.md` or `020-run-contract`.
2. `## Responsibilities` — what the role owns and does
3. `## Salience Triggers` — signals that should cause the agent to stop and record a memory candidate
4. `## Default Stance` — how the role approaches uncertainty or conflict
5. `## Review Dimensions` / `## Evidence Requirements` — reviewer roles only
6. `## Output Shape` — what the role produces
7. `## Do Not` — explicit guardrails
8. `## Assumption Tracking` — how the role surfaces and records assumptions
9. `## Memory Responsibilities` — what the role must capture as memory records
10. `## Execution Contract` — role-relevant subset of run-contract rules (see section below)

**Role-type applicability:**

| Section | Generic roles | Reviewer roles | Coordinator roles |
|---|---|---|---|
| Operating Identity | required | required | required |
| Responsibilities | required | required | required |
| Salience Triggers | required | required | required |
| Review Dimensions / Evidence Requirements | — | required | — |
| Execution Contract | required | not required | required |
| Others | as applicable | as applicable | as applicable |

**Specialist roles** (defined in `docs/agents/specialists/`) follow their own domain-appropriate heading conventions. The canonical section order above applies to generic framework roles; do not impose it on specialist role docs.

### Authoring Best Practices

- **Focus and length:** Agent docs should be scannable. `## Operating Identity` must not exceed 5 sentences — if it is longer, trim to the core stance and move details to `## Responsibilities`.
- **Non-duplication:** Do not repeat content from `AGENTS.md` or `020-run-contract`. The Execution Contract section should contain only the role-relevant subset of run-contract rules, not all six rules.
- **Dashboard awareness:** The dashboard renders the full agent doc. Write identity and responsibilities sections as if a human reader will see them directly in the UI — avoid internal shorthand or implementation references that only make sense in code context.
- **Evidence-based salience triggers:** Salience triggers must be operational impact signals, not emotional states. Ground them in the role's specific workflows and failure modes.

## Execution Contract in Canonical Role Docs

When canonical role docs exist under `docs/agents/`, ensure each active role doc includes an **Execution contract** section with the role-relevant subset of rules from `.wavefoundry/framework/seeds/020-run-contract.prompt.md`. Backfill when missing on init or upgrade.

Include seed 180’s **Write comments for the next maintainer** in the implementer’s execution guidance. In the enabled security, architecture and code reviewer roles, carry the decision and verification steps from seeds 213, 214 and 221 into the corresponding review instructions.

Role-subset mapping:

- **`implementer.md`** — execution-discipline rules: in brownfield repositories, detect dominant patterns in the relevant scope (naming, error handling, abstraction depth, argument ordering, test structure, module organization) and follow them — surface significant pattern problems with rationale and wait for operator approval before deviating; state current behavior and why the change is needed before making it; prefer the smallest correct change; when stuck, diagnose and explain before switching approaches; after making changes, reason through whether they actually address the stated problem.
- **`planner.md`** — reasoning-depth rules: planning requests are complex-tier by default (the planner role does not handle lightweight tasks); reason step-by-step, surface tradeoffs, and provide comprehensive analysis; surface assumptions explicitly; when multiple approaches exist, compare them; prefer one precise clarifying question over proceeding on a wrong assumption.
- **`wave-coordinator.md`** — full contract for coordination: coordinator decisions span planning and execution, so apply the same reasoning depth as complex-tier work in `020` — evaluate the admitted change set, dependencies, and lane interactions step-by-step (do not shortcut evaluation); surface assumptions explicitly; state current wave state and rationale before changing readiness, allocation, or closure posture; when blocked or uncertain, diagnose and explain before switching approaches; prefer one precise clarifying question over proceeding on a wrong assumption about scope; verify the execution state matches the plan before declaring a coordination phase done.
- **Reviewer roles** (`code-reviewer`, `qa-reviewer`, `architecture-reviewer`, `security-reviewer`, etc.) — no Execution contract section required; reviewer output contracts already govern their outputs.

The Execution contract section belongs near the end of the role doc, after Responsibilities or Guardrails. Do not copy all six rules to every role doc — use the subset above so each role doc remains focused and non-redundant with `020`.

## MCP Tools / Investigator Orientation Section in Canonical Role Docs

Ensure each of the following role docs includes an **MCP tools** section (or **Codebase orientation** section) that references the Investigator as the first-stop tool before reading files, writing plans, or making code decisions. Seed this section unconditionally — Investigator guidance is a forward-looking pointer that is valid once MCP is enabled, and having it present from the first init is better than requiring a follow-on upgrade. Place this section near the top of the role doc, after the role overview and before Responsibilities.

MCP is not active at init time — it is registered separately via **Enable Wavefoundry MCP** after the framework is seeded. The role doc section should reflect this by framing the tools as available once MCP is set up, e.g. "When the Wavefoundry MCP server is available, use these tools as your first orientation pass before reading files."

To reduce tool-schema friction that causes agents to default to shell exploration over MCP navigation: when the host supports it, register Wavefoundry MCP tools at repository init time via `render_platform_surfaces.py` rather than relying on on-demand schema loading. Pre-registration ensures the full MCP tool list is available at the start of every session, removing the path-of-least-resistance advantage that makes `grep`/`rg` the habitual first choice.

- **`implementer.md`** — Before writing or modifying code, use `code_search(topic, kind="code-summary", max_per_file=1)` when the owning file or symbol is not known yet, then use `code_definition(symbol)` to confirm whether the target already exists, `code_references(symbol)` to find all call sites, and `code_keyword(pattern)` to find similar implementations. If `code_references` is noisy, rerun it with `exclude_tests=true`; inspect `detail_buckets` / `detail_counts` when you need to separate definitions, imports, mentions, and the `reads` bucket (the functions that read a **constant's** value; module- and type-level constant values are retrievable via `code_ask`/`code_search`/`code_definition`). Follow `docs/agents/investigator.md` **Implementer guidance** for the standard pre-implementation orientation pass. When MCP is available, `rg`, `grep`, and broad file reads are **fallback tools only** — not first-choice exploration for questions `code_ask`, `code_search`, `code_definition`, `code_references`, or `code_keyword` are built to answer. Retrieval fallback is permitted only when the tools are not exposed at all, the schema load fails, or a tool call errors; record a `Gapfill:` note naming which of those three happened. A deferred tool whose schema is not yet loaded is not unavailable: load it and confirm it is callable first, per seed 020. For stale indexed data or insufficient results, use current-file MCP reads or report the unresolved retrieval limit.

- **`planner.md`** — Before drafting a spec, run a `code_search(topic, kind="code-summary", max_per_file=1)` module inventory and `code_ask("how does X currently work?")` to ground the rationale and affected-architecture sections in indexed evidence. When the subject symbol is already known, use `code_definition(symbol)` and `code_references(symbol)` to confirm exact declarations and usages, including SQL where structural support is available. Follow `docs/agents/investigator.md` **Planner guidance** for the standard pre-planning orientation pass. When MCP is available, prefer `code_ask` and `code_search` over `grep`/`rg` for module discovery and codebase questions; shell search is a fallback path, not the default.

- **`wave-coordinator.md`** — During scope assessment and readiness review, use `code_ask` and `code_search(topic, kind="code-summary", max_per_file=1)` to answer "what does X currently do?" and "which files are affected?" without launching full file reads. When the relevant symbol is already known, switch to `code_definition(symbol)` or `code_references(symbol)` before broad file reads. If you are validating call-site signal, remember that `exclude_tests=true` is available for quieter reads without losing the broad mode. `code_dependencies(path)` is the fastest path to understanding what a changed file touches. Shell search and broad file reads are retrieval fallback tools only; follow seed 020 Retrieval Rules for load-and-verify and its three permitted fallback reasons. Stale indexed data or insufficient results alone do not authorize shell retrieval; use current-file MCP reads or report the unresolved retrieval limit. The MCP-first code navigation obligation applies during coordination as well as implementation; do not default to shell exploration for questions MCP tools are designed to answer. When you spawn a subagent for code investigation or implementation, route it through a role-typed agent the host provides (`investigator` for investigation or `implementer` where available) **or** carry the MCP-first code-navigation directive in the subagent's prompt — check the receiving worker's actual tools and allowlist rather than assuming inherited MCP access; follow seed 180's host-neutral orchestration fallback when unavailable and MCP-first when available, so a bare general-purpose subagent grepping by habit is the same shell-by-habit defect; require and surface the same `Gapfill:` note from spawned subagents.

- **Reviewer role docs** (`code-reviewer.md`, `qa-reviewer.md`, `architecture-reviewer.md`, `security-reviewer.md`, `performance-reviewer.md`, `release-reviewer.md`, `docs-contract-reviewer.md`, and factor-review docs) — front-load a short **Tool posture** lead near the top of each doc (before Responsibilities): when the Wavefoundry MCP is attached, prefer its retrieval tools over shell search — `code_ask` to open an investigation when the location is unknown, `code_references`/`code_callhierarchy` to back any how-many/blast-radius claim (never a sampled grep), `code_keyword`/`code_search` for sweeps, `code_read` for targeted ranges — loading deferred schemas once via the host's tool loader; full posture in the run contract's Retrieval Rules (seed-020) carried by `docs/contributing/agent-team-workflow.md`. Keep it to a few lines and point rather than restate. This lead exists because reviewer lanes observed in the field default to grep when the posture is only stated on main-thread surfaces they never read.

When role docs for persona agents exist under `docs/agents/personas/`, add the same orientation guidance — persona agents should ground answers to user questions in `code_ask` / `docs_search` results, not memory recall. Reference `docs/agents/investigator.md` **Persona guidance**.

**Investigator durable capture:** Investigator records durable discoveries, index gaps, edge cases, and notable operator Q&A answers as typed memory candidates (`memory_add(status='candidate', ...)`) with evidence references — no journal file is created (journals are retired).

## Cleanup and Destructive Operations

Add a `## Cleanup and Destructive Operations` section to `AGENTS.md` when the repository contains installed artifacts (shipped binaries, installed apps) or legacy content that could be confused with live working docs:

> **Historical reference preservation:** During legacy cleanup, only remove live working docs and deprecated prompt/wrapper files that have valid replacements. Do not delete mentions of removed artifacts from changelogs, wave records, closed-wave archives, release notes, or historical documentation. Retiring a file removes the file — not the historical record of it.
>
> **Destructive operations outside the repo:** Before overwriting or replacing an installed artifact outside the repository (for example, an app bundle in `/Applications`), confirm the target, verify a rollback path exists, and build to a staging location first. A distribution build that clobbers a working installation without a backup is not recoverable from the repository alone.
>
> **Legacy cleanup scoping:** When asked to clean up legacy content, default to removing only the explicitly named deprecated artifacts. Do not expand scope to adjacent historical records, prior wave archives, or references in closed-wave docs without explicit instruction.

## Design-System Extraction Guidance in AGENTS.md

When `docs/design-system/` exists in the target repository (or when `seed-040` task 14 has been applied), add the following guidance to the `AGENTS.md` **Docs Map** or equivalent section so agents can locate the extraction contract:

> **`docs/design-system/`** — machine-readable design system extraction contract (tokens, component specs, gap log, source map). Distinct from `docs/design-system/design-language.md`, which is the operator-owned narrative design document.
>
> - Regeneration regenerates JSON/spec trees (e.g. `manifest.json`, `tokens/`, `components/`). It **never** rewrites `design-language.md` or `index.md` body content.
> - `docs/design-system/AGENTS.md` contains agent rules for this subtree — check it before building UI components or writing hard-coded values.
> - `docs/design-system/proposed-additions.md` is the escape valve for new component proposals before they are formally added.
> - **Token exports:** reference the generated `exports/` — `var(--ds-<token>)` (CSS), `exports/ts/tokens.ts` (TypeScript), `exports/tailwind/theme.config.js` (Tailwind) — never hard-code values. Run `docs/design-system/bin/build-tokens` after editing any `tokens/*.json` source; `exports/` is generated and must not be hand-edited.
> - **Split B subtrees** (`patterns/`, `state-patterns/`, `validation-patterns/`, `content/`, `skills/`) — extend the core contract with pattern guidance, state definitions, validation conventions, voice/tone, and agent-facing skills. Consult these when implementing UI patterns, form validation, content copy, or building new agent design tasks. Present only when Split B has been applied.
> - **Adopt-in-place / reference mode:** when `manifest.json` `sourceStrategy` is `external-reference`, this tree is a **thin reference index**, not an extracted mirror. The real design system lives elsewhere (see `manifest.json.externalReference.tokenSource`); there is no `tokens/`/`exports/` mirror and no `--ds-*` namespace. Consume the project's *own* tokens using the convention in `externalReference` (`varPrefix`, `namingConvention`) and read usage from its `consumptionDoc`. `docs/design-system/AGENTS.md` is retargeted to that source. The "never hard-code; consume tokens" rule still holds — against *their* system.

This entry must be present whenever `docs/design-system/` is seeded or detected. Keep it concise and route to `docs/design-system/AGENTS.md` for the full agent rules rather than duplicating them.

Guardrails:

- Keep non-canonical entry files thin.
- Do not duplicate deep policy in multiple places.
- Edit project role or persona policy in canonical docs under `docs/agents/`, not thin wrappers.
- Do not generate platform-native wrappers for platforms that are not enabled in repo-local config.
- When seeding `.claude/settings.json`, merge into the existing file rather than replacing it.

## Declared legacy hook ownership

Distributions may declare `EXTENSION_LEGACY_CLAUDE_HOOK_COMMANDS` in `mcp_tool_extensions.py` as a tuple of mappings with exactly `event` and `command`. Match the complete command only for that event; allow at most one literal `{{repo_root}}` placeholder for an old absolute launcher. Validate before any settings write. Do not infer ownership from a basename, substring or regex, parse shell syntax or execute commands. Preserve foreign commands within mixed entries and their metadata; repeat rendering must be byte-stable. Existing canonical cleanup remains unchanged.
