# Agent Team Workflow

Owner: Engineering
Status: active
Last verified: 2026-12-14

## Host-neutral orchestration

Follow `.wavefoundry/framework/seeds/180-implement-spec.prompt.md` **Host-neutral orchestration** for task-fit model allocation, bounded delegation and independent handoff throughout Prepare-to-Close. Host choice is per task or wave; native wrappers remain pointers to shared project guidance. Choose model and effort per assignment using exposed host controls; inheritance is a fallback, not a decision. Keep the rationale in existing work notes and distinguish requested settings from observed runtime identity (unknown when unavailable). Check actual worker capabilities rather than assuming inherited tools.

## Code Modernization assignments

For `code-modernization:` plugin workers, follow seed 180's **Brief Code Modernization workers** guidance: send change/AC references, owned and forbidden paths, read-only or write scope, expected cited evidence and capability limitations. Claude's project `SubagentStart` hook supplies a fixed Wavefoundry briefing; the coordinator still owns the task-specific packet and lifecycle tracking. Other hosts use that coordinator packet without an invented hook. Investigation may precede readiness; implementation requires the repository stage gate. A plugin plan approval or proof verdict grants no Wavefoundry approval or operator authority. Confirm actual worker tools and report the canonical `Gapfill:` fallback when MCP is unavailable.

## Role Routing

Wavefoundry uses the standard Wave Framework generic roles. The wave-coordinator allocates roles to each admitted change based on change type.

### When to Invoke Each Role

| Role | Invoke when |
|------|------------|
| `planner` | Drafting a consolidated spec; discovery; planning a wave shape |
| `wave-coordinator` | Admitting changes; managing execution order; closing waves |
| `council-chair` | Synthesizing each receipt-required Wave Council phase |
| `implementer` | Executing code changes per admitted spec |
| `code-reviewer` | Any implementation change (mandatory for non-trivial code changes) |
| `architecture-reviewer` | Changes touching module boundaries, integration contracts, or data flow |
| `qa-reviewer` | Ordinary review of bug fixes and other changes when project policy requires QA |
| `security-reviewer` | Changes touching trust boundaries, allowed-roots logic, or guard mechanisms |
| `docs-contract-reviewer` | Changes touching `docs/architecture/contracts/` or legacy `docs/specs/*.md` behavioral contracts |
| `performance-reviewer` | Changes touching indexing, search, or MCP server response paths |
| `release-reviewer` | Changes touching `build_pack.py`, VERSION stamping, or distribution format |

### Bug Fix Policy

`docs/workflow-config.json` `review_policies.require_qa_reviewer_for_bug_fixes: true` — in ordinary review, bug fixes must include `qa-reviewer` in readiness and **Review checkpoints** before closure.

## Wave Council Routing

For an eligible small change, the independent `code-reviewer` checks the required AC rows at delivery. In ordinary review, follow the current Prepare receipt.

- `council-readiness` is required at **Prepare wave** when ordinary review enables Council
- `council-delivery` is required before **Close wave** when the receipt selects delivery Council
- `council-chair` owns the synthesis output for both phases
- `wave-coordinator` gathers evidence, routes lanes, and enforces the gate, but does not author the council verdict

Council runs a red-team adversarial primer (Phase 1) before fixed seats (Phase 2), then synthesizes. Full protocol is in `docs/agents/specialists/council-chair.md`.

Default fixed Phase 2 seats: `architecture-reviewer`, `security-reviewer`, `qa-reviewer`, `reality-checker`. The fifth seat rotates from wave evidence (`docs-contract-reviewer`, `performance-reviewer`, `release-reviewer`, or an applicable persona).

Machine-readable council signoffs belong in `## Review Evidence`. Narrative synthesis belongs in `## Review checkpoints`.

## Persona Agent Routing

| Persona | Invoke when |
|---------|------------|
| `framework-operator` | Behavior-contract authoring for install/upgrade behavior; MCP tool design review; acceptance of operator-facing changes |
| `wave-coordinator` (persona) | Behavior-contract authoring for wave lifecycle behavior; acceptance of wave execution changes |

## Specialist Agent Routing

Wavefoundry now distinguishes three specialist tiers in addition to generic roles, personas, and factor-review agents:

- `universal specialist` — reusable across many repositories
- `archetype specialist` — enabled from repo shape
- `repo-local specialist` — project-specific extension

### Universal Specialists

Invoke these when the change needs deeper expertise than a generic role normally carries:

| Specialist | Invoke when |
|------------|-------------|
| `software-architect` | Major topology, subsystem decomposition, or cross-boundary design work |
| `security-engineer` | Threat-model, authz, sensitive-data, or trust-boundary changes need more than a review lane |
| `technical-writer` | Operator docs, onboarding docs, or durable reference docs need active authorship. **Refresh TechDocs** engages it as coordinator with `investigator`, `software-architect` or `architecture-reviewer`, `security-reviewer`, `qa-reviewer` / `reality-checker`, and `docs-contract-reviewer` (`docs/prompts/refresh-techdocs.prompt.md`) |
| `codebase-onboarding-engineer` | Repo discovery, architecture walkthroughs, or onboarding maps are the primary output |
| `workflow-architect` | Multi-step flows, handoffs, failure modes, or recovery paths need explicit design |
| `reality-checker` | Claims need adversarial evidence review before closure or release; fixed seat in the default Wave Council template |

Deferred or adapt-only catalog candidates such as `mcp-builder`, `lsp-index-engineer`, `ux-architect`, `incident-response-commander`, or `spring-boot-engineer` are tracked in `docs/agents/specialists/README.md` but are not part of the supported framework routing surface yet.

### Archetype Specialists

Enable these from repo evidence rather than by default:

| Archetype | Typical Specialists |
|-----------|---------------------|
| Web / full-stack | `frontend-developer`, `backend-architect`, `devops-automator`, `sre`, `accessibility-auditor`, `api-tester`, `database-optimizer` |
| Mobile / desktop | `mobile-app-builder`, `apple-platform-engineer` |
| AI / agent | `ai-engineer`, `agentic-identity-and-trust-architect` |
| JVM / service | `java-backend-engineer` |
| CLI / developer tools | `terminal-integration-specialist` |

## Factor-Review Agent Routing

| Factor Agent | Invoke when |
|-------------|------------|
| `factor-03-config` | Changes to configuration reading, defaults, or `docs/workflow-config.json` schema |
| `factor-05-build-release-run` | Changes to `build_pack.py`, VERSION, or distribution format |
| `factor-12-admin-processes` | Changes to CLI tool contracts or admin script behavior |
| `factor-13-api-first` | Changes to MCP tool surface contracts or tool response formats |

## Retrieval Posture (All Lanes)

Carries the **Retrieval Rules** from the framework run contract (seed-020) for every lane — reviewer, builder, and coordinator subagents alike:

- **When the Wavefoundry MCP is attached, its retrieval tools are the default for understanding and locating code.** **Load, then verify, before the first code or doc retrieval.** On a host that exposes the tools as deferred or on-demand (e.g. a Claude Code subagent calls `ToolSearch("select:mcp__wavefoundry__code_ask,...")` with the tool names), load the schemas once as the first action, then confirm the tools are callable (the load returns the schemas, or one cheap retrieval call returns `status: ok`). A deferred tool whose schema has not been loaded is not unavailable. Fall back to the shell path only when the tools are not exposed at all, the load fails, or a call errors, and name which of the three happened in the `Gapfill:` note.
- Choose by question shape: `code_ask` is the **spearhead** when you don't know where to look (it opens the investigation and hands precise targets to the follow-through tools); `code_references`/`code_callhierarchy` enumerate callers, implementations, and blast radius; `code_keyword`/`code_search` run identifier and cross-surface sweeps; `code_read` fetches targeted line ranges instead of whole-file reads. The mix follows task shape — verification lanes with named targets lean on `code_read` and the counting tools; broad no-map reviews lead with `code_ask`.
- **Claim-backing rule:** any "how many callers / how many implementations / what's the blast radius" claim must be backed by `code_references`/`code_callhierarchy`, not a sampled grep. Only enumeration is evidence for a completeness claim.
- Static orientation surfaces complement the tools: `docs/repo-index.md`, the codebase map, and per-area `AGENTS.md` are one targeted read with no setup — the fallback spearhead when MCP is absent, cold-start orientation only when it's attached.
- Reserve `grep` / raw file reads for literal-byte checks, git inspection, and retrieval fallback only when the tools are not exposed at all, the load fails, or a call errors. Record a `Gapfill:` note naming which of those three happened. Stale indexed data or insufficient results alone do not authorize shell retrieval: use current-file MCP reads or report the unresolved retrieval limit, without treating stale results as reliable.
- The canonical exploration order lives in seed `180-implement-spec.prompt.md` (MCP-first code exploration) and `docs/agents/investigator.md` (retrieval loop) — point to them; do not restate. (`docs/prompts/implement-spec.prompt.md` is a thin shortcut file and carries no exploration order.)

## Concurrency

See `docs/prompts/agent-routing-concurrency.prompt.md` for read-only vs write-owning lane rules and serialization points.

Protected surfaces that require single-lane ownership:
- `.wavefoundry/framework/seeds/` — seed edits require `seed_edit_allowed` guard approval; single write owner at a time
- `docs/prompts/` and `AGENTS.md` — framework-maintenance edits require `framework_edit_allowed` approval; single write owner
- `docs/workflow-config.json` and `docs/prompts/prompt-surface-manifest.json` — manifest/config writes require coordinator confirmation before parallel work proceeds

## Durable review boundary

Required independent reviewer authority is unchanged. Use the existing risk-selected primer depth: readiness reviews plan feasibility and current source, while delivery verifies completed behavior. Routine per-seat details and probes stay temporary; wave.md retains final synthesis, disagreements, commands/results, limits and justified unique proof references. Immutable typed authority stays in events.jsonl. Continue from successful typed-write actions instead of repeating full review/list calls. Compact evidence does not waive a selected lane, executable proof, a full lifecycle docs gate or operator-owned closure.
