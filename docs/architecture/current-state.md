# Architecture — Current State

Owner: Engineering
Status: active
Last verified: 2026-12-22

## Runtime Topology

**Development-time topology:**

```
Developer/agent
  │
  ├── python3 .wavefoundry/framework/scripts/lifecycle_id.py  →  docs/workflow-config.json (read)
  ├── record_paths.py (imported by the server, docs-lint, gardener, indexer, memory backfill, dashboard, upgrade)  →  reads no config; its module constants `WAVES_ROOT`, `PLANS_ROOT`, `NESTED`, `MAX_DEPTH` are the single owner of the wave and plan record roots, edited by a fork at merge time (wave 1y0gz)
  ├── vocabulary_profile.py (imported by record_paths, docs-lint, the server, gardener, review evidence, memory, dashboard and the Stop hook)  →  reads no config; its module constants are the single owner of the record vocabulary (the record filename `wave.md`, the `wave-id` key, the record title, the `## Wave Summary` and `## Specs` headings, and the `Spec ID`, `Spec Status` and `Wave` labels), edited by a fork at merge time; every reader and writer of those markers takes them from here, and the shipped change template is rewritten to the profile's labels when rendered (wave 1z8mm); an optional `ARCHIVE_PROFILE` names the vocabulary of records under `record_paths.ARCHIVE_ROOT`, the read-only archive that lookup by id and id-collision scanning consult after the live roots and that no lifecycle writer, gardener or lint rule modifies (wave 1z8ts)
  ├── marker_namespaces.py (imported by the chunker, the code-navigation handlers and the surface renderer)  →  reads no config; its module constant `MARKER_NAMESPACES` is the single owner of the author-facing marker namespaces (`wave`, `waveframework`, `wavefoundry`, `waveforge`), edited by a fork at merge time (wave 1ym4h)
  ├── python3 .wavefoundry/framework/scripts/docs_lint.py      →  docs/ tree (read)
  ├── python3 .wavefoundry/framework/scripts/docs_gardener.py  →  docs/ tree (read/write metadata)
  ├── python3 .wavefoundry/framework/scripts/build_pack.py     →  .wavefoundry/framework/VERSION (write), source-only feature ZIP and optional independently versioned model-set asset (write)
  ├── python3 .wavefoundry/framework/scripts/render_platform_surfaces.py  →  .claude/, .cursor/, .github/hooks/, .junie/mcp/, .mcp.json, .wavefoundry/bin/register-codex-mcp (write)
  ├── python3 .wavefoundry/framework/scripts/setup_wavefoundry.py / setup_index.py  →  local model cache (write/verify), .wavefoundry/index/ (write)
  ├── wf techdocs-baseline (techdocs_baseline.py → render_agent_surfaces.render_techdocs_baseline) / wf_techdocs_baseline MCP tool (same function, in-process)  →  catalog-info.yaml, mkdocs.yml, docs/index.md (missing-only, project-owned after creation; explicit command or tool, never run by the render pass, setup, or upgrade; gated on docs/references/project-overview.md, docs/ARCHITECTURE.md, docs/prompts/index.md existing)
  ├── wf techdocs-audit / wf_techdocs_audit MCP tool (techdocs_audit_lib.run_techdocs_audit → isolated audit_techdocs worker, 10 s worker deadline plus I/O-free expiry, read tier)  →  mkdocs.yml, catalog-info.yaml, docs/** , git baseline (read only; writes nothing)
  └── python3 .wavefoundry/framework/scripts/dashboard_server.py [--open]  →  docs/ tree + .wavefoundry/framework/VERSION (read), .wavefoundry/locks/dashboard-server.lock (write; the lifetime lock doubles as the endpoint-metadata carrier), browser loopback session (serve)
```

**MCP topology (active):**

```
MCP client (Claude Code, Cursor, Copilot, etc.)
  │
  └── stdio transport
        └── .wavefoundry/framework/scripts/server.py  (FastMCP)
              ├── wf_help
              ├── wf_server_info
              ├── docs_search / code_search / seed_get
              │       └── .wavefoundry/index/ (read: *.npy, *.json)
              ├── wf_current_wave / wf_list_waves / wf_list_plans / wf_get_spec / wf_get_prompt
              │       └── docs/waves/ (read), docs/plans/ (read), docs/prompts/ (read)
              │       [wf_current_wave: returns data.waves[] of all non-closed waves (active→planned→paused), advisory drift detection on active; wf_get_spec: supports bulk wave_id mode; wf_prepare_wave: modes dry_run/ready/create — readiness (ready) stays planned and is unguarded; wf_implement_wave consumes current typed readiness authority on declared waves and the legacy prose verdict only on legacy waves; the single-OPEN guard (another_wave_active) fires at activation (implement/reopen/prepare-create); wf_pause_wave: transitions active/implementing→paused]
              ├── wf_get_handoff / wf_set_handoff
              │       └── docs/agents/session-handoff.md (read/write; wf_set_handoff triggers background refresh)
              │       [wf_close_wave/wf_pause_wave: targeted handoff update (Active wave line + Last verified only); close summary includes Owner/Status/Last verified metadata]
              ├── memory_add / memory_search / memory_brief / memory_reconcile / memory_consolidate / memory_purge
              │       └── docs/agents/memory/ (active records);
              │           docs/agents/memory-archive.md (indexed compact history register);
              │           docs/agents/memory/archive/ (index-excluded history bodies);
              │           .wavefoundry/index/memory-state.sqlite (rebuildable cache-coherence fence);
              │           .wavefoundry/memory-purge-dispositions.json (repo-visible, hash-only purge finality)
              │       [setup/upgrade migrate legacy docs/agents/memory/pointers/ into the compact register before indexing; walkers exclude any residue]
              ├── wf_open_gate / wf_close_gate / wf_gate_status
              │       └── .wavefoundry/guard-overrides.json (read/write); error on double-open, advisory on double-close; wf_gate_status is read-only
              │       [valid gates: seed_edit_allowed, framework_edit_allowed, design_system_edit_allowed; wf_pause_wave/wf_close_wave create: auto-close all open gates + gates_forced_closed advisory; wf_close_wave dry-run: advisory only, no write]
              ├── code_list_files / code_read / code_keyword
              │       └── repo files (read-only; respects gitignore/aiignore/hardcoded excludes)
              ├── code_definition / code_references
              │       └── Python AST definitions + tree-sitter-backed Java/C#/JS/TS navigation + structural/text fallback for other supported non-Python languages
              ├── wf_new_adr / wf_new_contract
              │       └── artifact_publication.py (create writes a new page and its index entry, retry can repair the entry)
              ├── wf_new_spec and kind-specific spec tools
              │       └── docs/plans/ (write), lifecycle_id.py (import), background index refresh request
              ├── wf_add_spec / wf_remove_spec / wf_prepare_wave
              │       └── docs/waves/ (read/write), docs/plans/ (read/write), background index refresh request
              ├── wf_close_spec (wave 1zlu1; lifecycle lock, publication lock on create)
              │       └── one wave folder (read/write): the closed change's doc and wave-record block -> `complete`, unblocked dependents -> `ready`; scoped docs-lint before/after, rollback on an introduced failure
              ├── index_health / index_build
              │       └── .wavefoundry/index/ (read/write), indexer.py (subprocess)
              ├── wf_validate_docs / wf_garden_docs / wf_sync_surfaces
              │       └── docs_lint.py / docs_gardener.py / render_platform_surfaces.py (subprocess)
              ├── wf_techdocs_audit (read tier; publication boundary, nav, links, metadata, trio, audience)
              │       └── techdocs_audit_lib.run_techdocs_audit → isolated audit_techdocs worker (10 s worker deadline; I/O-free expiry report)  →  report only, no writes
              ├── wf_techdocs_baseline (mode='dry_run' | 'run')
              │       └── render_agent_surfaces.render_techdocs_baseline (in-process import)  →  catalog-info.yaml, mkdocs.yml, docs/index.md (write, missing-only, mode='run' only)
              ├── [resources] wavefoundry://overview, wavefoundry://prompts, wavefoundry://architecture/current-state
              │       wavefoundry://wave/current, wavefoundry://session-handoff
              │       wavefoundry://agents, wavefoundry://index/status, wavefoundry://graph/status,
              │       wavefoundry://graph/communities, wavefoundry://waves
              │       └── docs/ + AGENTS.md (read-only, raw markdown; no-write guarantee)
              └── [resource templates] wavefoundry://spec/{spec_id}, wavefoundry://wave/{id}
                      wavefoundry://prompt/{slug}, wavefoundry://seed/{slug}, wavefoundry://architecture/{slug}
                      └── docs/ + .wavefoundry/framework/seeds/ (read-only, raw markdown)
```

**Lifecycle gate modules:** `wf_server/server_impl.py` retains prepare/review/close orchestration, writes and early returns. `lifecycle_gates.py` owns named checks in static phase tuples and a six-field data-only `GateContext`; `lifecycle_gate_support.py` owns their shared helpers and config readers. Close keeps shared and hard checks in separate stages, and prepare keeps four stages around its existing writes. Both modules, plus `sensor_runner.py` for bounded sensor subprocess execution, are purged and freshly imported with the implementation on MCP reload. Review evidence is consumed through the existing facade; the extraction preserves the default checks; optional typed `phase_gates` add required sensors and, since wave 1zlu1, review lanes required at readiness or delivery only (`required_lanes`, read through `review_policy.project_lanes_for_phase`, with a `Required delivery lanes` wave-record line when the delivery roster differs) without changing tool parameter schemas.

**Tool registry and wrapper chain (wave 1y0h1):** `register_mcp_surface` still registers every tool with FastMCP decorators. It then applies `MIDDLEWARE`, the ordered registration-time wrapper chain declared beside its wrappers (cost innermost, lifecycle lock, upgrade-publication guard, and since wave `1z2mc` the setup-readiness notice outermost, which only adds a `setup_not_ready` diagnostic to a response), through `mcp_tool_registry.apply_middleware`, which records on each wrapped callable's `__wf_middleware__` the wrappers that applied. Last, `mcp_tool_registry.build_registry` builds the runtime registry from FastMCP's tool table and `mcp_tool_roster`, one `ToolSpec` per implementation-owned tool, and roster drift is reported from it as a warning only. `wf_server/mcp_tool_registry.py` is stateless, never imports `server_impl`, and is purged and freshly imported on MCP reload (`1ye5y-adr`). Since wave `1yv9l`, before the prefix contract and `MIDDLEWARE` run, `_install_extension_tools` stages any modules a distribution declares in `mcp_tool_extensions` against a recording FastMCP surface, validates new tools, tiers and explicit overrides, and only then installs them. Since wave `1z8oz` the order after installation is: prefix contract, `MIDDLEWARE` (with a `rewrite` wrapper appended only when a declaration aliases or replaces a name), then the core behaviour of each replaced name wrapped on its own surface and served under its `alias_for_core`, then aliases as copies of the wrapped tools, then hidden names removed. Any failure up to that point leaves only runner tools served. Since wave `1zimf` the main `MIDDLEWARE` lock and cost passes also take the new extension tools a distribution declares in `EXTENSION_LIFECYCLE_TOOLS` (an extra lock name set) and `EXTENSION_ARTIFACT_PATH_FIELDS` (extra artifact extractors, used only for names without a core extractor), passed as keywords like the replacement sets; `_LIFECYCLE_MUTATION_LOCK_TOOLS`, `_ARTIFACT_EXTRACTORS` and the core-behaviour chain are unchanged. Since wave `1zls8` the main cost pass also takes the installed overrides of cost-exempt core names (`override_deltas`), recording only the response size each override adds after delegating through `core_handler`, or the whole call when it never delegates. Since wave `1zv8c` the declaration module also holds `EXTENSION_SKILLS`, the distribution's own skills, which `render_agent_surfaces` renders as thin-pointer `SKILL.md` files (headed `(skill)`) after the framework's `SKILL_REGISTRY` on every active skill host, each only where its `prompt_doc` exists. It is read only by the renderer and is never fatal to the server: it is not part of `declared()` or the tool declaration validation, an invalid entry refuses the whole render in the render preflight before any write, and `wf_server_info` lists the declared names under `extensions.skills`, with `skill_problems` when `skill_declaration_problems()` reports any. Since wave `1zyb3` each declared `SKILL.md` carries the first body line `<!-- wavefoundry:declared-skill -->`, which is how the renderer tells its own files from hand-written ones: it refuses to overwrite an unmarked `SKILL.md` (skipping that skill on that host and printing a `NOTICE`), adopts an unmarked file that is byte-for-byte the pre-marker rendering, and removes the marked, otherwise empty folder of a skill the distribution no longer declares with `unlink` and `rmdir`, never following a linked child. An optional `prompt_doc_template`, relative to the framework `install/` directory, creates a missing `prompt_doc` before the skill gate and never overwrites one. Complete effective core and retired skill names are checked by the renderer before mutation; sharing the `wf-` prefix is allowed. Declared cleanup uses the ownership marker regardless of prefix, preserving handwritten and linked files. Distributions own any renames; skills gain no override/alias system.

**Lifecycle-lock link check (wave 1zv8c):** after taking the lifecycle lock, the holder refuses and releases it with `lifecycle_lock_link_refused` if the lock file has another hard link, a symlink or Windows junction under the record roots and archive, `docs/`, all of `.wavefoundry/` except a project-local `venv`, or the repository root's own entries resolves to a runtime lock (checkout spellings judged by file identity), a record-root directory link leads outside the repository, or more than the scan bound of entries are reachable through directory links (`link_scan_limit`). The lock protocol between holders (its file, offset and style) is unchanged.

**Server package (wave 1yzd0, ADR 1yx4m):** `server_impl`, `mcp_tool_registry` and the ten `*_handlers` modules live in `scripts/wf_server/`, with an empty `__init__.py`. `server_impl` and `dashboard_handlers` keep a flat three-line alias file that replaces itself in `sys.modules` with the package module; the other ten have no flat file (wave `1yxyw`). `_FLAT_ALIASES` in `wf_server/server_impl.py` names the two and drives the eager aliases, registered after the last module-top import; `_RETIRED_FLAT_NAMES` names the ten. The dual-key reload purge evicts the flat and package keys of both sets except `server_impl`. A retired flat file left by an unproven upgrade prune is reported as a `retired_flat_module_leftover` diagnostic in `wf_server_info` and on stderr, never refused. `SCRIPTS_DIR` is the scripts root, and every retained-script lookup goes through it; the package directory is never on `sys.path`. Upgrade-mandatory modules import only the flat `server_impl` and `dashboard_handlers`, which is what installed 1.25 and 1.26 runners accept; every other consumer outside the package names the ten retired modules as `wf_server.<name>`.

**Handler modules (waves 1y0h2, 1ymzk, 1ymzq):** `wf_server/codenav_handlers.py` owns twelve navigation response functions and private helpers; `wf_server/graph_handlers.py` owns seven graph responses and private helpers; `wf_server/techdocs_handlers.py` owns the TechDocs audit and baseline responses and their caps; `wf_server/memory_handlers.py` owns memory services, their shared caps and caches. `wf_server/context_efficiency_handlers.py` owns projection, crediting extractors and the evaluation response; the monitor and invocation middleware stay in `wf_server/server_impl.py`. `wf_server/docs_handlers.py`, `wf_server/dashboard_handlers.py` and `wf_server/edit_gate_handlers.py` own documentation hygiene, dashboard controls, and edit gates/handoff. `wf_server/upgrade_handlers.py` owns upgrade responses. `wf_server/index_handlers.py` owns build, health, status, optimization, refresh-execution helpers and child-PID registries; index-monitor policy remains with `ImplHandler`, and index persistence/build interlocks retain their substrate owners. Lifecycle close-gate compositions, audit and lint substrate stay in the composition root. The upgrade runner and extensions reach dashboard responses through `dashboard_handlers`, with a module-absence fallback for older installs. `memory_cli.py` imports the memory handler module directly; its first response call still loads the composition root through invocation-time lookup. Decorated registration closures remain in `wf_server/server_impl.py`, which rebinds response names and purges every handler sibling before module-top imports on reload. Retained shared helpers are resolved through function-local `import server_impl` on each call; no handler module imports the composition root at module initialization. Public tools, tiers and envelopes remain unchanged.

**Index build flow:**

```
setup_wavefoundry.py --root .
  ├── dependency check → fastembed/fastembed-gpu, apsw, sqlite-vec, numpy, mcp[cli], tree-sitter + grammar packages in current Python
  ├── embedding provider policy → CUDA, verified CoreML, named secondary ONNX providers, or CPU
  ├── prewarm docs/code embedding models in local cache
  ├── verify cached models in offline-only mode
  ├── indexer.py --root . --content all  (default; single subprocess, docs + code + graph)
  ├── or with --background-code / --background-docs: foreground one semantic layer, detach the other
  ├── walk_repo()      →  respects .gitignore, .aiignore, hardcoded excludes; WALKER_VERSION triggers full rebuild on filter changes
  ├── chunker.py       →  chunk_python (AST) / chunk_markdown / tree-sitter chunkers for JS/TS/Go/Rust/Java/C/C++/C#/Bash/Kotlin / chunk_line_window fallback
  ├── embedder         →  Snowflake Arctic Embed S (FP16 GPU / INT8 CPU, batch 32)
  └── .wavefoundry/index/
        ├── index.sqlite  (schema 8: canonical docs/code chunks, FP32 vectors,
        │              external-content FTS5, registry, per-path bookkeeping,
        │              publication epoch, freshness and secret-scan cache, PLUS the
        │              code graph, edge evidence, per-file extraction/merge state,
        │              communities, analysis and the codebase-map receipt;
        │              one qualified APSW/SQLite binding, WAL, and one transaction
        │              publishing every participant)
        ├── memory-state.sqlite  (agent memory — the one store that stays separate)
        └── sqlite-migration.json  (when upgrading: durable restart/recovery and
                       verified cleanup receipt; the retained source remains until safe)

build_pack.py
  ├── stamps .wavefoundry/framework/VERSION
  ├── writes one wavefoundry-MAJOR.MINOR.PATCH.<build>.zip under ~/.wavefoundry/dist/
  ├── `--with-models` optionally writes wavefoundry-models-MODEL.SET.zip from declared warmed source caches
  │   (the asset validates every declared file/license, is selected by the target feature's declared model set, and is never a feature-pack candidate)
  └── enriches the feature ZIP with the executable protocol-1→2 entry point and verified payloads
      (the feature package embeds the verified bridge plus exact feature payload; internal components are removed after assembly)

dashboard_server.py
  ├── reads docs/workflow-config.json dashboard settings
  ├── reads docs/waves/, docs/plans/, docs/prompts/prompt-surface-manifest.json, docs/agents/session-handoff.md
  ├── serves .wavefoundry/framework/dashboard/{dashboard.html,dashboard.css,dashboard.js}
  └── writes .wavefoundry/locks/dashboard-server.lock (lock file plus host-local endpoint metadata) for host-local endpoint discovery
```

**Supported operator environments:** native Windows, WSL2, macOS, and Linux are first-class. MCP and the cross-platform `wf` / `wf.cmd` dispatcher own the executable flow; human display commands are rendered for the detected host while structured argv remains authoritative.

On native Windows, the pre-Python entry is the read-only `diagnose_python.ps1` invoked with `powershell -NoProfile -File` from the repository root. It is available before MCP and `wf.cmd` and applies to fresh installs and seeded checkouts on a new machine. Diagnosis distinguishes `python3` resolution and execution/version failure from later MCP bootstrap failure; `python.exe` is a bounded evidence probe only. Setup's strict prerequisite must pass before its reconciliation/mutation path. Recovery remains guidance-only: approved existing `python3` or permitted user PATH repair, otherwise an IT handoff and unready state. Native-Windows standard-user and fresh-host qualification is pending real-host execution.

**Model set contract:** the active embedding bundle is model set 3 (Arctic Embed S plus the MiniLM L6 reranker; the same weights and embedding fingerprint as set 2, one reference file corrected), and upgrade cleanup removes retired v1 model-cache components only after reading the semantic authority in `index.sqlite`, a one-way inspection boundary per `layering-rules.md`.

**Release versioning contract:** Wavefoundry uses semver-only packaging and upgrade code paths. `check_version.py` compares `MAJOR.MINOR.PATCH` tuples and rejects non-semver strings, release zips default to `~/.wavefoundry/dist/`, and packaging requires `--version 1.0.0` or later. `VERSION` and manifest `framework_revision` are stamped as `MAJOR.MINOR.PATCH+<build>` during packaging.

**Python environment contract:** Wavefoundry targets Python ≥ 3.11 and uses a shared user-level tool venv at `~/.wavefoundry/venv` by default (overridable via `WAVEFOUNDRY_TOOL_VENV`). `setup_wavefoundry.py` is the preferred operator bootstrap entrypoint and delegates to `setup_index.py`, which bootstraps and installs framework dependencies into that venv. Generated launchers and MCP configs prefer it, and operator/runtime subprocesses for indexing, dashboard spawn, validation/gardening, surface sync, and upgrade execution resolve it explicitly when present. The intentional exception is the fresh-machine bootstrap path: venv creation itself still begins from the invoking interpreter so the shared venv can be created before any managed-runtime handoff occurs.

**Review-policy authority:** `review_policy.py` owns policy normalization, risk-selected lane order, delivery-Council selection, the typed carrier registry, and parent-bound policy receipts. Prepare persists the roster/receipt and readiness approvals bind it. Review and Close use one shared evaluator; Close adds the registered terminal-only delta. Approval evidence is phase-scoped and executed evidence carries caller-authored integrity checks.

**Upgrade protocol:** protocol 2 validates builder-stamped metadata before extraction and accepts an explicit `--pack` path. For protocol-1 runners, the builder emits one self-contained `.pyz` operator bundle: after explicit host quiescence it validates both embedded archives, installs the hash-verified framework-only bridge with rollback, and immediately runs the exact feature hop in the same invocation. Upgrade uses the shared strict lifecycle→publication lock order, advisory historical-memory inventory, fail-fast publisher registry, exact lifecycle-section reconciler, and closed-wave-immutable in-flight reprojection.

## Current Risk Areas

| Risk | Details | Mitigation |
|------|---------|-----------|
| Framework dir accidentally deleted | `.wavefoundry/framework/` is tracked in git; restore with `git checkout HEAD -- .wavefoundry/framework` | Covered by normal git recovery |
| No CI/CD | No automated test runs on push | Framework tests run manually: `python3 .wavefoundry/framework/scripts/run_tests.py` |
| Index not built on first install | `fastembed`, `numpy`, and `mcp[cli]` must be available in the Python runtime; index built manually before server is useful | `setup_index.py` checks dependencies, selects/logs the embedding provider, prewarms/verifies the embedding model cache, and prints remediation when GPU-capable hardware falls back to CPU |
| Search index drift or missing cache | Hook-driven indexing is not guaranteed in every agent environment, and query embedding must remain offline-safe | `docs_search` falls back to lexical search with structured diagnostics when the index is not ready or the semantic model is unavailable offline; per-query repo hash walks were removed to avoid O(repo) latency on every search; mutating MCP doc tools now request background incremental refresh for affected docs in non-hook environments; additional project index roots are explicit in `docs/workflow-config.json` `indexing.project_include_prefixes` rather than hidden repo-specific toggles |
| Loopback dashboard port collisions | Multiple local Wave Framework repositories can run dashboards concurrently on one workstation | Dashboard host/port preferences live in `docs/workflow-config.json`; the server reuses host-local metadata when valid and scans a bounded fallback range when the preferred port is busy |
| Lifecycle mutation drift between docs and files | Admitted specs can drift between `docs/plans/` and wave folders when operators or tools bypass the normal lifecycle path | `wf_add_spec`, `wf_remove_spec`, and `wf_prepare_wave` now relocate or repair placement and emit explicit diagnostics for duplicates or mismatched wave ownership |
| MCP contract migration complete for initial surface | Discovery, `wf_map`, envelopes, consolidated creation, prefix checks, `docs_search` kind validation, per-process caches (wave/plan lists, prompt resolution, `wf_help` catalogue snapshot, index reload on mutation), `resolve_path_under_root`, server-side rejection of unexpected tool kwargs, MCP resources/templates, `wf_server_info`, and code navigation tools (`code_keyword`, `code_list_files`, `code_read`, `code_definition`, `code_references`) are all in place. Symbol navigation now uses a mixed strategy: Python AST definitions, tree-sitter-backed Java/C#/JS/TS navigation, structural regex definitions for several other non-Python languages, and cross-language text fallbacks; future LSP integration can deepen precision without changing the public tool API. | `docs/architecture/contracts/mcp-tool-surface.md` is the governing contract for follow-on MCP work |

## Verification Sources

This doc was verified from direct inspection of: `.wavefoundry/framework/scripts/`, `.wavefoundry/framework/seeds/`, repository root file listing, `docs/repo-index.md`.
