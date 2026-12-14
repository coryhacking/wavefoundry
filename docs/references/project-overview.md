# Project Overview — Wavefoundry

Owner: Engineering
Status: active
Last verified: 2026-12-14

**For readers of the TechDocs site.** This page is Wavefoundry's orientation document: what the project is, where the code and the docs live, how development moves through the wave lifecycle, and which files configure it. It is written first for the AI agents that read it at session start (it is an agent startup-order surface and the `wavefoundry://overview` MCP resource; [Data and control flow](../architecture/data-and-control-flow.md), Path 6b step 2), so the sections below keep their agent-orientation content in place, and the short reader summaries at the top of some sections translate them for people. Backticked paths such as `AGENTS.md`, `docs/agents/`, and `docs/contributing/` name repository files that sit outside the published site. Start from the [site home](../index.md) for the landing narrative, or read the fuller conceptual overview in [wavefoundry-overview.md](wavefoundry-overview.md).

Canonical product vision and roadmap: VISION.md — [Wavefoundry: Vision and Roadmap](../../VISION.md).

## What Wavefoundry Is

Wavefoundry is the agent harness for the repositories it is installed in — the persistent operating layer that wraps AI coding agents with feedforward guidance (seed prompts), feedback sensors (computational and inferential reviewer lanes), and structural lifecycle enforcement. It ships as a local MCP server and a set of plain-file documents that survive context loss.

As a project, Wavefoundry is the canonical repository for the Wave Framework and its local MCP server. It owns the seed prompts, framework scripts, packaging logic, migration helpers, the optional local dashboard surface, and the MCP tool surface that makes framework-aware work searchable, auditable, and operable across target repositories.

**Wavefoundry is a harness and tooling repository, not a target product repository.** It does not ship a networked product application. Its deliverables are:

1. **The Wave Framework seed pack** — numbered seed prompts (001–250) and reference docs packaged into version-stamped `.zip` distributions and installed into target repositories.
2. **Framework scripts** — CLI tools for lifecycle ID generation, docs linting, docs gardening, platform surface rendering, packaging, test running, index building, and local dashboard serving.
3. **Local MCP server** — a local-only stdio server exposing structured tools for wave lifecycle management, semantic search, code navigation, secrets scanning, audit, and feedback harness operation.
4. **Local dashboard surface** — a loopback-only operational dashboard served from `.wavefoundry/framework/dashboard/` by `.wavefoundry/framework/scripts/dashboard_server.py`.

For a full conceptual overview see `docs/references/wavefoundry-overview.md`.

## Vocabulary

Wavefoundry is a spec-driven development framework: work is planned in a spec before it is implemented, a wave bundles the changes its specs describe, reviews them and closes them. Four terms carry the method.

| Term | Meaning |
| --- | --- |
| spec | The document that plans one change: rationale, requirements, scope, acceptance criteria and tasks. It lives at `docs/plans/<id>.md` until it is admitted, then in its wave folder. |
| change | The unit of work a spec describes. It has an id and a status, and a wave delivers changes. The stock tools use `spec_id` to identify the spec. New stock records use `Spec ID:` and `Spec Status:`. |
| wave | The reviewed bundle of changes: admitted, readied, implemented, reviewed and closed together. |
| behavior contract | A durable document in the collection indexed by `docs/architecture/contracts/index.md` that describes implemented, tested behavior. It outlives the specs that changed it. |

The lifecycle phrases follow the first term: **Plan spec**, **Add spec to wave**, **Implement spec** and **Close spec**. The earlier phrases (**Plan change** and its siblings) remain valid aliases.

## Supported Platforms

Wavefoundry is local-only and runs wherever a supported Python and AI host run. The single source of truth for platform support:

| Platform | Status | Notes |
| --- | --- | --- |
| **macOS** (Apple silicon) | **Supported** | Primary dev platform. Apple silicon supports Core ML embedding acceleration. |
| **Linux** (x86_64 / arm64) | **Supported** | Continuously exercised (dev/CI). CPU embedding by default; NVIDIA CUDA used when present. |
| **Windows via WSL2** | **Supported** | WSL2 **is** Linux — it runs the identical POSIX code path (`os.name == 'posix'`, `bin/python`, `fcntl`, `os.kill`, shebang launchers) with no separate install and no special flags. CUDA works via WSL2 GPU passthrough; CoreML/DirectML do not apply (CPU otherwise). See the WSL2 gotchas below. |
| **Native Windows** (Terminal / PowerShell / cmd) | **Supported; current release qualification pending** | Requires host-visible `python3` 3.11 or higher. On a fresh install or already-seeded checkout on a new workstation, run `powershell -NoProfile -File ".\.wavefoundry\framework\scripts\diagnose_python.ps1"` before MCP/setup. A discovered `python.exe` diagnoses the command gap but is not a substitute. See [native Windows support](native-windows-support.md) for repair and IT handoff. |

**Semantic index dependency limits (1xjmm):** the pinned sqlite-vec 0.1.9 install path covers macOS ARM/Intel, Linux glibc x64/ARM and Windows x64; it has no musl, Windows ARM64 or Windows 32-bit wheel and no sdist. APSW requires Linux glibc 2.28 or newer. This binary inventory is separate from native execution: this conversion has run on macOS Apple Silicon; Windows and Linux package qualification is pending. Intel Macs are outside Wavefoundry’s supported host list. The index requires local WAL-capable storage; see [packaged compatibility guidance](../../.wavefoundry/framework/README.md#local-index-compatibility).

**WSL2 gotchas** (the few that matter — all are environment setup, not framework config):

1. **Keep the repo on the Linux filesystem** (`~/projects/...`), **not** a Windows drive mount (`/mnt/c/...`). DrvFs cross-OS I/O is dramatically slower and will make index builds and file-watching crawl.
2. **The tool venv lives inside the WSL2 distro** at `~/.wavefoundry/venv` — not under the Windows `%USERPROFILE%`. Run setup from inside WSL2.
3. **GPU:** NVIDIA CUDA works via WSL2 GPU passthrough (`nvidia_gpu_present` detects it); CoreML (macOS) and DirectML (native Windows) do not apply under WSL2.

**Validation status:** the Linux/POSIX path is exercised continuously (the framework is POSIX; dev and CI run on macOS/Linux), and WSL2 runs that same path. A dedicated WSL2 smoke pass is published as a reproducible runbook at `docs/reports/wsl2-smoke-checklist.md` — a real WSL2 user (or a WSL2 box) can run it to confirm the blessed-target claim end to end.

## Orient with the codebase map first

*Reader summary:* the [codebase map](codebase-map.md) is a generated table of the code's major areas, key files, and entry points; agents read it before searching, and people can use it the same way.

Before grep-thrashing or opening files, read `docs/references/codebase-map.md` — a generated, graceful-scaling map of this project's own codebase, built offline from persisted graph + community-cluster artifacts. It is the **index to the index**: it shows the bounded set of top-level areas, each with its responsibility, key files, and entry-point symbols, plus a drill-in handle. To go deeper, pass an area's stable `hub_node_id` to `code_graph_community`, or open its key files with `code_outline`. The map refreshes during create-mode prepare-and-open/close, upgrade, forced `index_build(content="map")`, the direct change-only CLI, or the map resource's missing-file fallback. Ordinary index builds, ready-only/dry-run lifecycle modes, and reads of an existing map do not regenerate it.

**Before working in an area, consult that area's `AGENTS.md` if one is present** — vendor-neutral per-area context (local conventions, gotchas, intent) for major areas only. The map names each existing file as an inline-code repo-relative path; scaffold empty stubs with `wf codebase-map --scaffold-area-contexts` (humans author the content). The only `@import` is the root `CLAUDE.md` → `AGENTS.md` bridge; there are no per-folder `CLAUDE.md` bridge files.

## Repository Structure

```
wavefoundry/
  .wavefoundry/framework/seeds/    Canonical seed prompts (001–250 numbered)
  .wavefoundry/framework/scripts/  Framework tooling (lint, gardener, lifecycle ID, packaging, rendering, dashboard server)
  .wavefoundry/framework/dashboard/ Browser assets for the optional local dashboard
  .wavefoundry/framework/README.md Canonical prompt map, public commands, factor model
  .wavefoundry/framework/VERSION   Current distribution version — semver tracked at `.wavefoundry/framework/VERSION`; the README badge auto-syncs from the latest GitHub Release tag.
  docs/                            Wavefoundry self-hosted Wave Framework operating surface (this tree)
  AGENTS.md                        Root agent entry map with shortcuts, stage gate, git commits policy
  README.md                        Product README for Wavefoundry
```

## Self-Hosting Boundary

*Reader summary:* the repository is two trees with different owners. `.wavefoundry/framework/` is the framework product that gets packaged and installed into every target repository; `docs/` is this repository's own operating surface, which the scripts read but which never imports script internals, and on generic framework behavior the seed source wins ([Domain map](../architecture/domain-map.md), Domains and Dependency Direction Rules items 1 and 3).

Wavefoundry uses the Wave Framework to develop itself:

- `.wavefoundry/framework/` is the **canonical framework directory**. Edits here change the framework for all target repositories. `build_pack.py` packages this directory into version-stamped zip distributions for operators.
- `docs/` is **Wavefoundry's self-hosted project operating surface**. Plans, waves, architecture notes, agent roles, and memory records live here.
- When `docs/` guidance conflicts with `.wavefoundry/framework/seeds/` on generic framework behavior, the seed source wins.
- When project-specific policy under `docs/` conflicts with generic framework defaults, the local policy governs Wavefoundry until a wave changes the framework default.

## Workflow Overview

*Reader summary:* steps 1-3 below prepare work and, in the default `ready` mode, never take the single OPEN slot; step 4 (or `wf_prepare_wave(mode='create')`, prepare-and-open) opens a wave, and only one wave is open at a time (`wf_prepare_wave` docstring, `wf_server/server_impl.py`). Review evidence from step 5 is recorded in `docs/waves/<wave-id>/events.jsonl`, the sole machine authority; the wave's `wave.md` is a generated projection of it ([Data and control flow](../architecture/data-and-control-flow.md), State Ownership).

Wavefoundry uses the Wave Framework lifecycle for its own development. The steps group into five stages (**Plan spec**, **Prepare wave**, **Implement wave**, **Review wave**, **Close wave**), owned by the **Lifecycle At A Glance** table in `.wavefoundry/framework/seeds/001-framework-lifecycle-overview.md`:

1. **Plan spec** — author a consolidated spec at `docs/plans/`.
2. **Create wave / Add spec to wave** — admit the change and make it wave-owned under `docs/waves/<wave-id>/`. Both roots are the module constants `WAVES_ROOT` and `PLANS_ROOT` in `.wavefoundry/framework/scripts/record_paths.py`, alongside `NESTED` (bounded-depth wave discovery, off as shipped) and `MAX_DEPTH` (the wave folder's own depth below the waves root, 1 to 8, shipped 4); no configuration is read at runtime. A downstream fork edits the constants when it merges the framework, and every lifecycle tool, docs-lint, the gardener, and the indexer then see the same roots through `record_paths.py` (wave 1y0gz). A relocated waves root needs its own `README.md`, because docs-lint requires `<waves_root>/README.md`.
3. **Prepare wave** — confirm readiness (docs, AC priority, the `council-readiness` approval) and repair any admitted-doc placement drift. This **readies** the wave (it stays `planned`); `wf_prepare_wave(mode='ready')` readies without opening, so any number of waves can be readied in parallel.
4. **Implement wave / Implement spec** — **open** a readied wave (the single-OPEN activation step) and execute the admitted changes. Only one wave may be OPEN (`active`/`implementing`) at a time; the guard fires here, not at readiness.
5. **Review wave** — code review, QA, architecture review, and Wave Council delivery synthesis as required by policy and change type.
6. **Close spec** optionally closes one member. **Close wave** requires the operator's signoff and, in this framework source repository, a current framework test receipt; it records the delivery and reconciles memory candidates. To continue another delivery first, pause the reviewed wave and open the next prepared wave. A paused delivery with current evidence shows **Awaiting closure**. The operator can close it by ID while the active wave keeps its handoff.

**History paths (wave 1zyb2).** Beside the record roots, one stdlib-only module names record history: a file under a directory named in `HISTORY_PATH_COMPONENTS = ('journals', 'snapshots')` in `.wavefoundry/framework/scripts/history_paths.py` is history, and the docs-lint agent validators, the agent-surface integrity scan, the renderer's review-role slug, the upgrade role backfill, the reconcile scanner and the retrieval demotion all skip or demote it through `is_history_path`. This is a stable contract: the members are exactly those two names, and adding a member is a behavior change that needs a changelog line; the match is on a whole path component of the path relative to the scan root, never a substring and never an ancestor directory of the checkout; Hugging Face model-cache `snapshots` directories are unrelated and not covered. Sites with other exclusions (`memory`, `personas`, the ranking-only `reports`) keep them locally.

See `AGENTS.md` for the shortcut phrase table and stage gate. See `docs/prompts/index.md` for the full public command catalog. In Claude Code, Codex, and Antigravity each of these steps is also a project-local skill (`/wf-plan-spec`, `/wf-prepare-wave`, `/wf-implement-wave`, `/wf-review-wave`, `/wf-close-wave`, `/wf-close-spec`, plus `/wf-review-plan`, `/wf-pause-wave`, `/wf-council`, `/wf-evaluate-decision`, `/wf-memory-review`, `/wf-investigate`, `/wf-upgrade`, and the doc-gated `/wf-package`, `/wf-code-cleanup` `/wf-techdocs` and `/wf-envision`, seventeen in all as of 2026-10-28); typing `/wf` filters the host's command menu to the family, and each skill points at the same prompt doc as its phrase. **Review plan** is optional, accepts **Interrogate this plan** and **Stress-test this plan** as natural-language aliases, and records no signoff; **Review wave** is the distinct required-lane delivery review. Rendering and gating detail: `docs/agents/platform-mapping.md` § Skills.

## Generic Agent Roles

*Reader summary:* these are the roles the framework assigns to AI agents while planning, implementing, and reviewing a wave; the role documents themselves live under `docs/agents/` and are not part of the published site.

Wavefoundry uses the standard Wave Framework generic roles:

| Role | Primary Responsibility |
|------|------------------------|
| `planner` | Authors specs; performs discovery; plans waves |
| `wave-coordinator` | Admits work into waves; manages execution order; declares closure |
| `council-chair` | Synthesizes Wave Council readiness and delivery verdicts |
| `implementer` | Executes code changes per admitted spec |
| `code-reviewer` | Reviews implementation correctness and pattern compliance |
| `architecture-reviewer` | Reviews boundary and layering impact |
| `qa-reviewer` | Reviews verification coverage and defect risk |
| `security-reviewer` | Reviews trust and safety boundaries |
| `docs-contract-reviewer` | Reviews behavior contract consistency |
| `performance-reviewer` | Reviews performance and reliability impact |

Role docs live under `docs/agents/`. Factor-review agents for applicable factors live under `.claude/agents/`.

The framework ships `wave_review.enabled: true` and `delivery_mode: targeted` by default. Enabled review always requires readiness Council before implementation. Delivery Council is mode-specific: every wave in `universal`, risk/receipt-selected waves in `targeted`, and none in the valid `enabled: false` / `disabled` pair. The council-chair owns those verdicts; the wave-coordinator still owns lifecycle routing.

## Project Personas

Wavefoundry has two active persona agents representing people who use or operate the system:

- **framework-operator** (`docs/agents/personas/framework-operator.md`) — developers who install and upgrade the Wave Framework in their own repositories, run lifecycle commands, and review diffs.
- **wave-coordinator** (`docs/agents/personas/wave-coordinator.md`) — operators who run wave lifecycle commands in target repositories: plan, prepare, review, and close waves.

## Key Configuration

*Reader summary:* three checked-in JSON files under `docs/` (the workflow config for lifecycle, review, and dashboard settings; the repo profile for archetypes and factor applicability; the prompt-surface manifest for the command catalog); the fourth is a gitignored local approval flag that the edit gates read (`_VALID_GATES`, `wf_server/server_impl.py`; `render_platform_surfaces.GUARD_OVERRIDES_REL`, line 16).

| File | Purpose |
|------|---------|
| `docs/workflow-config.json` | Lifecycle epoch, wave settings, review policies, persona and factor policies, dashboard host/port preferences |
| `docs/repo-profile.json` | Project archetypes, traits, factor-review applicability, runtime-surface and design-sensitivity evidence |
| `docs/prompts/prompt-surface-manifest.json` | Machine-readable prompt surface catalog; includes `framework_revision` |
| `.wavefoundry/guard-overrides.json` | Temporary approval flags for seed/framework edits (gitignored) |

## How to Start

*Reader summary:* the list below is the agent's reading order, and items 1 and 4 name agent surfaces (`AGENTS.md`, `docs/contributing/`) outside the published site. Readers of this site can start with the [home page](../index.md), then [Architecture](../ARCHITECTURE.md) and the [command catalog](../prompts/index.md).

1. Read `AGENTS.md` → **Start Here** section to understand the shortcut phrase table, stage gate, and git commits policy.
2. Consult `docs/prompts/index.md` for the full public command surface.
3. For architecture context, start with `docs/ARCHITECTURE.md`.
4. For workflow details, see `docs/contributing/change-workflow.md` and `docs/contributing/lifecycle-overview.md`.

<!-- wavefoundry:review-policy:begin -->
## Review-policy baseline

Wave delivery follows the configured review policy and its current
`delivery_mode`.
<!-- wavefoundry:review-policy:end -->

## Python runtime policy

Python 3.14 is recommended. Python 3.11 to 3.13 remain supported and receive security fixes only; python.org publishes no installers for those fixes, so a copy installed from python.org stops receiving them, while package-manager builds may continue. The minimum is still 3.11, and no removal release is scheduled. Dependencies must support the selected interpreter; this recommendation does not qualify every future Python release.

The notice appears once per `wf` invocation or direct MCP serving startup, on stderr. Inspect `setup_readiness.advisories` through index health when host logs are hidden. It does not request repair or change command success. Follow the [runtime transition procedure](../../.wavefoundry/framework/README.md#python-runtime-advisory-and-transition): select PATH `python3` for setup and the restarted host, stop shared-environment consumers or propagate an isolated environment override, and retain pending recovery ownership. Ordinary setup may replace an incompatible tool environment; the advisory never does.
