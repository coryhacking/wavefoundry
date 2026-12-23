# Domain Map

Owner: Engineering
Status: active
Last verified: 2026-12-22

## Domains

| Domain | Path | Owned Responsibilities | Inbound Deps | Outbound Deps |
|--------|------|----------------------|-------------|---------------|
| **Framework Seeds** | `.wavefoundry/framework/seeds/` | Canonical prompt source; numbered seed prompts; overview docs; reference appendices | None — canonical source | Consumed by target repositories via install/upgrade; indexed by `indexer.py` |
| **Framework Scripts** | `.wavefoundry/framework/scripts/` | Lifecycle ID generation; docs linting; docs gardening; platform and framework-owned review-carrier rendering; executable-review validation/adoption; packaging; test running; MCP server | `docs/workflow-config.json` (config read); `docs/` tree (lint/gardener and explicitly marked lifecycle/carrier regions) | `.wavefoundry/framework/VERSION` (write); zip archives (write); `.claude/`, `.cursor/`, `.github/hooks/` (render writes); marker-bounded review carriers under `docs/` and explicitly enabled native roles under `.claude/agents/` / `.codex/skills/`; controlled role-document moves/exact local Markdown destination repairs in current docs; review-adoption state; MCP tool responses (stdio) |
| **MCP Server** | `.wavefoundry/framework/scripts/server.py` | Tool and resource surface for MCP clients: wave lifecycle, search, code navigation, typed memory plus physical archival, session handoff, index management, and context-efficiency response telemetry | `.wavefoundry/index/` (search reads); `docs/` (wave/change/prompt/memory reads and bounded lifecycle writes); the missing-only Backstage/TechDocs trio (`catalog-info.yaml`, `mkdocs.yml`, `docs/index.md`) through `wf_techdocs_baseline(mode='run')`, an in-process call of `render_agent_surfaces.render_techdocs_baseline`; the same trio plus `docs/**` read root-level through `wf_techdocs_audit`, which calls `techdocs_audit_lib.run_techdocs_audit` and isolates the raw audit behind a ten-second worker deadline with repository-I/O-free expiry while writing nothing; process-local telemetry focus; `chunker.py` tree-sitter parser stack (lazy-loaded at query time for two-hop symbol extraction in `search_combined`); `sqlite_runtime` / `sqlite_vector_store` (shared local SQLite semantic backend); `fastembed`, `numpy` (embedding and scoring) | MCP client responses (stdio); background index refresh requests; memory body rename plus compact-register publication; write-through operational telemetry; marker-owned wave checkpoints at lifecycle/reload/upgrade barriers |
| **Dashboard Surface** | `.wavefoundry/framework/dashboard/` + `.wavefoundry/framework/scripts/dashboard_{lib,server}.py` | Local operational dashboard assets, loopback HTTP serving, shared repository-state snapshot readers | `docs/` tree (read); `.wavefoundry/framework/VERSION` (read); `docs/workflow-config.json` dashboard settings | Browser responses over localhost HTTP; `.wavefoundry/locks/dashboard-server.lock` (host-local lifetime lock + metadata write) |
| **Disposable Work** | `.wavefoundry/work/<wave-id>/` | Repository-local owned temporary work, keyed by resolved lifecycle prefix; optional review aids, receipts and scratch | Successful mutating Create/Prepare/Implement/Reopen and cooperating agents under existing host permissions | Read-only path discovery; contained best-effort cleanup after successful authorized whole-wave close |
| **Semantic Index** | `.wavefoundry/index/` | Embedding vectors and chunk metadata for docs and code semantic search; incremental rebuild via file hashes | Repository files (read); `indexer.py` (write) | `server.py` search tools (read) |
| **Operational Telemetry** | `.wavefoundry/logs/context-efficiency.sqlite` | Ignored host-local write-through event/source/evaluation ledger, phase state, replay protection, store identity, and pending checkpoint state; numeric authority for live telemetry | Eligible retrieval/lifecycle calls and typed paired-evaluation attachment | Marker-owned `## Context Efficiency` snapshots in wave records; `wf_current_wave` / `wf_audit` durable-state reads |
| **Self-Hosted Docs** | `docs/` | Wavefoundry project operating surface: plans, waves, architecture, contributing, prompts, agent roles, journals | None | Consumed by framework scripts (lint/gardener); read by MCP server tools |
| **Wave Framework Distribution** | Root zip archives | Packaged distribution for target repositories | `.wavefoundry/framework/` tree | Target repository `.wavefoundry/framework/` after unpack |

## Dependency Direction Rules

1. `.wavefoundry/framework/seeds/` is source of truth for generic framework behavior — no domain modifies it except Wavefoundry maintainers through an explicit wave (requires `seed_edit_allowed` guard).
2. `.wavefoundry/framework/scripts/` does not own whole project docs. It owns explicit lifecycle records and marker-bounded carrier regions. Ordinary rendering creates absent lifecycle prompts and the plan template. During upgrade, the Phase 1 renderer can replace a registered lifecycle prompt or plan template after it verifies that the contained destination still matches the previous shipped baseline. It preserves the verification date, regenerates owned regions and records the replacement in the upgrade checkpoint. It preserves edited, unverified and linked destinations. TechDocs creates only absent members of its baseline trio (`catalog-info.yaml`, `mkdocs.yml`, `docs/index.md`). Managed-region renderer updates preserve surrounding project-authored bytes. The separately controlled council-role migration may move its named files and rewrite only exact local Markdown destinations to those roles in current docs, preserving unrelated bytes and excluding historical record roots (wave 204mp).
3. `docs/` is tool-independent — it does not import or reference script internals. The MCP server reads `docs/` but `docs/` has no knowledge of the server.
4. Executable-review lifecycle validation may write outside `docs/` only to its bounded ignored host-local coordination state (the `project_state_publication_lock` carrier `.wavefoundry/locks/review-evidence-adoptions.lock`; the adoption-shaped basename is a stable compatibility ABI). The narrow additional lifecycle write scope is the repository-bound owned `.wavefoundry/work/<wave-id>/`: creation on successful lifecycle mutation, optional disposable review aids, and contained post-close cleanup. It grants no document ownership, tool permission or approval authority; unique long-term proof belongs in maintained records before final evidence. Other MCP mutations—such as index state, edit-gate overrides, and platform rendering—remain limited to their explicitly documented tool scopes; this rule does not redefine those separate boundaries.
5. The local dashboard server is loopback-only and read-mostly: it may write host-local endpoint metadata under `.wavefoundry/`, but it must not mutate project docs, wave state, or git-tracked product state.
6. Semantic index content under `.wavefoundry/index/` is derived and can be rebuilt from source. The directory also holds scanner observation history at `scan/guard-skips.json`, written by the scanner and read by close advisories: deleting it loses recorded omissions, which subsequent scans must observe again. Missing history does not prove complete coverage. Index and scanner tools read their respective state directly.
7. Context-efficiency telemetry writes eligible calls through to SQLite. It can affect the public result only when neither the event nor the durable accounting-gap poison can be persisted; ordinary measurement/projection failures undercount or suppress the headline.
8. `.wavefoundry/logs/context-efficiency.sqlite` is ignored, host-local, and not an index or review authority. It stores opaque identifiers and accounting values, never paths, queries, returned content, prompts, secrets, or conversations. Public reads distinguish absent, healthy, accounting-gap, and failed state. The marker-owned checkpoint is a portable projection, not a numeric recovery source for lost store identity.
9. `review_policy.REVIEW_POLICY_CARRIER_REGISTRY` is the review-policy carrier authority. Its owner labels are permissions: `renderer` may replace only registered marker-owned regions; `lifecycle_reconciler` may replace only an exact registered marker or byte-known baseline section after an all-carrier preflight; `direct_docs` is validation-only and never writes a target repository. A destination may therefore have a `direct_docs` validation row and a separate `renderer` companion row whose only authority is the portable marker-bounded baseline; the validation row does not acquire write authority. No owner may broaden another owner's write boundary, and carrier reconciliation preserves project-authored surrounding prose. The explicit role-link migration exception above owns only controlled destination spans; it grants no additional carrier-region authority.

## Handler ownership

The composition root, the tool registry and the ten handler modules live in the `wf_server` package under `.wavefoundry/framework/scripts/` (wave `1yzd0`, ADR `1yx4m`). `server_impl` and `dashboard_handlers` keep a flat file whose whole body is a `sys.modules` alias to the package module, so `import server_impl` and `import wf_server.server_impl` name one module object; installed 1.25 and 1.26 upgrade runners need those two flat names. The other ten are reached only as `wf_server.<name>` (wave `1yxyw`). Everything else stays flat, including `server.py` and the distribution-edited declarations `mcp_tool_extensions.py`, `mcp_tool_roster.py` and `record_paths.py`.

`wf_server/codenav_handlers.py`, `wf_server/graph_handlers.py`, `wf_server/techdocs_handlers.py` and `wf_server/memory_handlers.py` own response computation for code navigation, graph, TechDocs and memory tools. Memory services and their caps/caches move together. `wf_server/context_efficiency_handlers.py` owns projection and crediting extractors; `wf_server/docs_handlers.py`, `wf_server/dashboard_handlers.py`, `wf_server/edit_gate_handlers.py` and `wf_server/upgrade_handlers.py` own their named response families. `wf_server/index_handlers.py` owns index responses, refresh execution and child-PID registries; monitor policy stays with `ImplHandler`, while `indexer`, `index_state_store` and `index_source_guard` retain build and persistence ownership. Lifecycle close-gate compositions, `wf_audit`, the secrets close gate and lint substrate stay in the composition root because they compose lifecycle policy or retain shared fixture seams. `memory_cli.py` imports the memory handlers directly, with composition-root loading deferred to the first call; `memory_eval.py` retains its shared server handle. `wf_server/server_impl.py` owns their decorated registration, shared helpers, loader seams and invocation-time aliases. Sibling handlers use a function-local public import for shared helper lookup; module-top imports back to the composition root are prohibited. Every handler sibling participates in purge-and-reimport reload. The registry continues to describe the unchanged decorated tool surface.

## Local setup assessment

`setup_commands.py` owns pure repository-launcher argv, display formatting and shell-dialect metadata. It imports only the standard library and is safe for pre-3.11 hook diagnostics; `setup_readiness.py` retains compatible wrappers. Reporting never executes these commands or guesses a selected root.

`setup_readiness.py` owns the bootstrap-safe assessment contract shared by setup,
MCP startup, monitoring and health. `setup_requirements.py` owns canonical runtime
dependency declarations and setup CLI grammar; the assessor validates recorded
setup continuations with that same bootstrap-safe parser. For failed setup, it resolves
the recorded phase, safe cause and next action for the readiness check and upgrade
refusals. The storage migration module reads this guidance only at refusal time. The assessor reads a fixed, bounded census and at most
one isolated SQLite metadata snapshot; it owns no index or recovery mutations.
Its advisory stamp has three writers, each a separate call outside the assessor:
successful ordinary setup (after reconciliation completes), successful upgrade
cleanup after a live `ready` assessment, and MCP startup after a `ready` startup
assessment when no readable stamp exists (never replacing a readable one). The stamp
compares framework source hashes, the configuration identity (which includes the
framework `VERSION` and the setup-owned launch entries) and only setup-relevant
environment fields (tool environment, Python `major.minor`, provider and reranker
selection).

When only the source hashes change (wave `212yk`) or only the framework `VERSION`
changes (wave `26ii2`), the assessor records a note in `limitations` and lets live
checks decide readiness. The version exception requires a saved version hash, a
present `VERSION` file and matching setup sources. A change to both sources and
version, removal of `VERSION` or drift in any other compared input still calls for
setup. The check leaves the stamp untouched. Setup or upgrade owns and revalidates
any recovery continuation.

MCP startup is the one caller that acts on an assessment (wave `1zfd9`): when
missing or version-incompatible dependencies are the only blocking reason,
`server.py` hands the reported specs to `setup_index.install_requirement_specs`,
which installs them through uv into the existing tool environment. Every dependency
install (`wf setup`, the upgrade's dependency step, startup) takes one OS lock stored
beside the tool-environment directory (`setup_index.dependency_install_lock_path`).
The assessor itself still performs no installs.

## Interaction Edges

| Edge | Type | Stability | Owner |
|------|------|-----------|-------|
| `build_pack.py` → `.wavefoundry/framework/VERSION` | file write | stable | Engineering (packaging) |
| `lifecycle_id.py` → `docs/workflow-config.json` | file read | stable | Engineering |
| `wf_new_adr` / `wf_new_contract` → `artifact_publication.py` → decision or contract collection | Exclusive page creation and one index entry under the caller's lifecycle and publication locks. The author owns revisions and navigation. | stable | Engineering |
| `docs_lint.py` / `docs_gardener.py` → `docs/` | file read/write | stable | Engineering |
| `techdocs_audit_lib.py` → `mkdocs.yml`, `docs/**`, git baseline via `index_state_store` | file read | stable | Engineering |
| `render_platform_surfaces.py` → `.claude/`, `.cursor/`, `.github/hooks/`, `.mcp.json`, and the framework-owned `.codex/config.toml` region | file write | stable | Engineering |
| `render_agent_surfaces.py` → framework-marked regions in registered `docs/agents/`, `docs/prompts/`, `docs/contributing/`, and explicitly enabled native `.claude/agents/` / `.codex/skills/` carriers | bounded file write | stable | Engineering (framework renderer) |
| `techdocs_baseline.py` / `render_agent_surfaces.render_techdocs_baseline` → `catalog-info.yaml`, `mkdocs.yml`, `docs/index.md` | missing-only whole-file write via the explicit `wf techdocs-baseline` command or the `wf_techdocs_baseline` MCP tool (`mode='run'`), both through the one module function (never the render pass, setup, or upgrade); templates read from `.wavefoundry/framework/install/*.template.*` | stable | Engineering (Refresh TechDocs workflow) |
| `wf_review_event` → `docs/waves/<wave>/events.jsonl` + `wave.md` | locked canonical event append plus generated Markdown current-head projection | stable | MCP lifecycle authoring tool |
| `review_evidence.py` → `.wavefoundry/locks/review-evidence-adoptions.lock` | host-local `project_state_publication_lock` coordination write | stable | MCP lifecycle validator |
| `review_policy_reconcile.py` → registered lifecycle carrier sections | all-or-nothing exact-section atomic replacement under lifecycle→publication ownership | stable | Upgrade lifecycle reconciler |
| `wave_work.py` / lifecycle tools → `.wavefoundry/work/<wave-id>/` | owned disposable directory creation/discovery and identity-checked post-close cleanup; unavailable/unsupported safe I/O preserves files with advisory notice | stable | MCP lifecycle tools |
| `indexer.py` → `.wavefoundry/index/` | file write | stable | Engineering (setup/incremental) |
| `setup_wavefoundry.py`, `upgrade_wavefoundry.phase_cleanup`, `server.main` → `.wavefoundry/index/setup-state.json` | advisory atomic write: setup on success after reconciliation; upgrade cleanup and startup adoption after a live ready assessment (adoption is create-only when absent, replaces only an unreadable or other-schema file, never a readable current-schema stamp) | stable | Engineering (setup readiness) |
| `server.py` → `.wavefoundry/index/` | file read | stable | MCP server (search tools) |
| `server.py` → `.wavefoundry/logs/context-efficiency.sqlite` | bounded write-through event/source/evaluation transaction on eligible calls | stable | MCP server (context-efficiency telemetry) |
| `server.py` → `.wavefoundry/logs/context-efficiency.gap` | durable fail-closed poison when an accounting transaction cannot commit | stable | MCP server (context-efficiency telemetry) |
| `server.py` → `docs/waves/<wave>/wave.md` `## Context Efficiency` marker | project-global locked, marker-only atomic projection | stable | MCP server (context-efficiency telemetry) |
| `server.py` → `docs/waves/`, `docs/plans/`, `docs/prompts/` | file read/write | stable | MCP server (lifecycle + inspection tools) |
| `server.py` → `docs/agents/session-handoff.md` | file read/write | stable | MCP server (handoff tools) |
| `server.py` → `docs/agents/memory/archive/` + `docs/agents/memory-archive.md` | fenced rename plus atomic compact-register publication; archive bodies are explicit-history-only | stable | MCP server (memory lifecycle tools) |
| `dashboard_server.py` → `docs/waves/`, `docs/plans/`, `docs/prompts/prompt-surface-manifest.json`, `docs/agents/session-handoff.md` | file read | stable | Dashboard server |
| `dashboard_server.py` → `.wavefoundry/locks/dashboard-server.lock` | persistent OS-lock carrier + in-place metadata write | stable | Dashboard server |
| MCP client → `server.py` | stdio (FastMCP protocol) | stable | MCP client (Claude Code, Cursor, etc.) |
| Browser → `dashboard_server.py` | loopback HTTP | stable | Operator browser |
| Zip distribution → target repo `.wavefoundry/framework/` | file unpack | stable | Operator |

## Project statistics

`dashboard_lib.collect_progress` owns the four Progress figures; both the dashboard snapshot and `project_stats` consume them. The statistics module adds code, document, memory, estimate and secret-count sections and serves MCP and CLI without another counting implementation.
