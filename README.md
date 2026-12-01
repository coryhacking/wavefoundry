# Wavefoundry

[![Version](https://img.shields.io/badge/version-1.58.0-purple)](https://github.com/coryhacking/wavefoundry/releases)
[![MCP](https://img.shields.io/badge/MCP-local_server-0a7ea4)](https://modelcontextprotocol.io)
[![Hosts](https://img.shields.io/badge/hosts-Claude_Code_%C2%B7_Codex_%C2%B7_Antigravity_%C2%B7_Cursor-blue)](https://github.com/coryhacking/wavefoundry)
[![Python](https://img.shields.io/badge/python-%E2%89%A53.11-blue)](https://www.python.org/downloads/)
[![License](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)

**Wavefoundry enables a single engineer or small team to take on the work of an exceptional engineering department.**

Wavefoundry is a spec-driven development framework for AI coding agents. Teams define what needs to change and how to verify it. Agents use local tools to find the relevant code, trace dependencies and carry the work across sessions.

New to Wavefoundry? [Check the prerequisites and install it](#prerequisites). If your project already uses it, [fix a bug or add an enhancement](#fix-a-bug-or-add-an-enhancement). The walkthrough starts with a request you can give your coding agent.

## Prerequisites

Three hard prerequisites. Do not run any install command until all three resolve.

1. **Python 3.11 or higher.** Check with:

   ```bash
   python3 --version
   # expected: Python 3.11.x (or higher)
   ```

   *Do not proceed past this block until `python3 --version` reports 3.11 or higher.* Install via your package manager (`brew install python@3.11`, `apt install python3.11`) or [`pyenv`](https://github.com/pyenv/pyenv).

2. **A supported host OS** — **macOS** (Apple silicon), **Linux** (x86_64/arm64), **Windows via WSL2**, or **native Windows** (Terminal / PowerShell / cmd). WSL2 is Linux and runs the identical POSIX code path with no separate install. On native Windows, from the repository root run `powershell -NoProfile -File ".\.wavefoundry\framework\scripts\diagnose_python.ps1"` before setup or MCP, including on an already-seeded checkout newly opened on this machine. It diagnoses a missing or unusable `python3` without Python or MCP. A working `python.exe` is useful evidence but does not satisfy the required `python3` 3.11+ launch. Use an approved existing `python3` entry or permitted user PATH repair; see [Native Windows support](docs/references/native-windows-support.md) for manual probes, policy-blocked IT handoff, fresh-host verification and the pending native qualification boundary.

3. **An MCP-aware agent host.** **Claude Code** or **Codex CLI** is recommended for first install — both auto-load MCP from on-disk config (`.mcp.json` / `.codex/config.toml`), so the install flow runs with no manual UI step. **Cursor**, **Junie**, and **Antigravity** also auto-load MCP from a rendered config; **GitHub Copilot**, **Windsurf**, **Air**, and **Warp** attach by pasting the stdio entry into the host's own MCP settings — see [Host support](#host-support).

### Model downloads (offline / controlled environments only)

Normal installs need nothing here: `wf setup` downloads the embedding and reranker models from
Hugging Face on the first index build and verifies them against the release-pinned manifest. If
your environment cannot reach Hugging Face, download the offline model asset from the permanent
[**Model Assets** release](https://github.com/coryhacking/wavefoundry/releases/tag/models),
leave it zipped next to the feature package (repo root, `~/`, `~/.wavefoundry/`,
`~/.wavefoundry/dist/`, or `~/Downloads/`), and run `wf setup`. Assets are versioned by model
set, not by release. Wavefoundry `1.16.0` through `1.17.0` select `wavefoundry-models-2.zip`
and later releases select `wavefoundry-models-3.zip` (the same Arctic S plus L6 weights; set 3
corrects one reference file so offline caches resolve on first lookup, and keeps the same
embedding identity so no index re-embeds); the asset serves every compatible framework release
until the pinned model set changes again.

---

## Quick start

### Before you install

1. **Choose the release yourself.** Open the official [Wavefoundry releases](https://github.com/coryhacking/wavefoundry/releases), select the intended tag and use its instructions. Download the lean framework zip, or choose the combined zip if you need bundled models. The four-character suffix after the version is a time-based build ID, recorded in five-minute intervals. The standalone models zip is a companion. Older releases, including 1.57.0, use the install commands on their own release page.
2. **Verify outside the zip.** Copy the unopened download to a new directory accessible only to your account, outside the project and shared download folders. Use this private copy for both commands below. From the official release's `SHA256SUMS`, select the single row whose filename exactly matches. Compare all 64 hex digits with the hash of the private copy. Stop on mismatch, missing or duplicate rows. On historical releases predating `SHA256SUMS`, use GitHub's digest beside the asset and stop if absent.
3. **Preview the effects.** The archive root contains the install guide, the `.wavefoundry/` framework, a small Python launcher (`__main__.py`) and its `upgrade/` folder. Fresh installs leave the launcher and that folder in the archive. Setup writes project instructions, selected host settings and hooks, runs a full local secrets scan of eligible repository files, indexes eligible docs and source locally, and can download dependencies and models into shared user storage. Corporate proxy support reads existing CA settings and can cache a merged PEM under `~/.wavefoundry/cache/ca/`. Wavefoundry processes use these roots for TLS verification. OS trust stores stay untouched.
4. **Apply the preview you accepted.** Keep the same private copy and recheck its hash against the original official digest immediately before apply. Use the fingerprint printed by preview. If the archive, target or material settings change, start a new preview. Your agent can do these steps when you say **Install Wavefoundry**. Carry your approval for the disclosed actions through Phase 1. Restart the host when prompted, then resume Phase 2 for project-specific decisions.

| Platform | Hash the private copy |
| --- | --- |
| macOS | `shasum -a 256 "path/to/private/archive.zip"` |
| Linux or WSL2 | `sha256sum "path/to/private/archive.zip"` |
| Windows PowerShell | `(Get-FileHash -LiteralPath "path/to/private/archive.zip" -Algorithm SHA256).Hash` |

Run with Python 3.11 or newer. Substitute your private archive path, project folder, host and printed fingerprint. The example uses Claude Code.

```text
python3 -I "path/to/private/archive.zip" install-preview --root "path/to/project" --host claude
python3 -I "path/to/private/archive.zip" install-apply --root "path/to/project" --host claude --fingerprint FINGERPRINT
```

A matching checksum ties the bytes to the selected GitHub release. On releases labeled **Immutable**, GitHub locks the published tag and assets. GitHub CLI users may additionally verify the release attestation. Version 1.57.0 has a checksum and is mutable.

Supported hosts include Claude Code, Codex and Cursor. See the [host walkthrough](https://github.com/coryhacking/wavefoundry#host-support).

### Install walkthrough

Open your project in your agent host and type **Install Wavefoundry**.

This is a **chat message** to your AI agent, not a shell command. The agent must already be open in your repository (the repo set as the working directory) and connected to a supported AI host:

- **Recommended for first install:** **Claude Code** or **Codex CLI** — both auto-load MCP from on-disk config, so the install runs with no manual UI step.
- **Also supported:** **Cursor**, **Junie**, **GitHub Copilot**, **Windsurf**, **Air**, **Warp**, **Antigravity** — see [Host support](#host-support) for the per-host attachment.

---

#### Phase 1 — Bootstrap the harness (no MCP yet)

The Wavefoundry MCP server is what Phase 1 installs, so this phase runs from your agent's general capabilities alone — no `wf_*` MCP tools are called yet. The agent:

- **Applies the approved fresh-install preview.** Signal: `.wavefoundry/`, `docs/`, and `.mcp.json` appear at your repo root.
- **Sets the lifecycle epoch** in `docs/workflow-config.json` (defaults to your project's first git commit date).
- **Runs `wf setup`** — the orchestrator that creates the shared tool venv at `~/.wavefoundry/venv/`, installs dependencies, builds the project index (docs, code, lexical, and graph layers — the framework's own seeds and docs fold into it), writes `.wavefoundry/bin/` launchers and your host's MCP config, and dry-runs the MCP server to catch startup failures before you restart. Signal: setup exits 0; final summary line reports index-ready.
- **Stops and tells you to restart your MCP host.** This is the explicit Phase 1 → Phase 2 hand-off; don't try to continue in the current agent session.

> **Note on dependency install.** `wf setup` uses [`uv`](https://github.com/astral-sh/uv) when available with a **21-day package-age guard** (`--exclude-newer`) — a supply-chain safeguard that rejects packages published in the last 21 days. If `uv` is not present, a pinned, hash-verified `uv` is bootstrapped automatically; if that fails, setup installs nothing and stops with recovery guidance (install `uv`, or fix access to the package index and rerun).

---

#### → Restart your MCP host, then resume

Quit and relaunch your agent, or use your host's MCP reload command. After restart, the `wavefoundry` MCP server appears in your host's MCP server list and the agent can call `wf_*` tools.

**To resume, type `Install Wavefoundry` again.** The install shortcut is state-aware: when `.wavefoundry/install-log.md` already exists, the agent continues from the first unchecked row (which is Phase 2 row 2.1, `wf_audit_install(phase=1)`). No separate "start Phase 2" phrase is needed.

---

#### Phase 2 — Project discovery (MCP-driven)

With the MCP server reachable, the agent walks through `.wavefoundry/install-log.md` row-by-row, calling `wf_audit_install` between rows to enforce lint-as-you-go. Blocking lint errors and missing artifacts on checked rows stop advancement; absences expected from still-pending Phase 2 seed rows appear separately in `pending_lint` and become blocking at the final gate. Phase 2 bootstraps project-specific artifacts tailored to your repo — this is where Wavefoundry stops looking like a generic install and starts looking like *your* repo's framework. The agent:

- **Audits Phase 1 artifacts** (`wf_audit_install(phase=1)`) — expects `phase_complete` and recovers if any checked artifact is missing.
- **Profiles your repo** — `docs/repo-profile.json` (archetype, traits, applicable factors), `docs/repo-index.md`.
- **Bootstraps the canonical `docs/` structure** — `architecture/`, `contributing/`, `plans/`, `references/`, `prompts/`, `waves/`, `agents/`.
- **Generates per-role agent docs** — `docs/agents/<role>.md` per enabled role, including the three council specialists (`council-chair`, `red-team`, `archetype-council`) loaded from their authoritative seeds.
- **Maps your architecture** — `docs/ARCHITECTURE.md` plus `current-state.md`, `domain-map.md`, `layering-rules.md`, `cross-cutting-concerns.md`, `data-and-control-flow.md`, `testing-architecture.md`.
- **Establishes posture** — `QUALITY_SCORE.md`, `RELIABILITY.md`, `SECURITY.md`, `PERFORMANCE.md` (when applicable).
- **Wires the docs gate**, **generates the prompt surface**, **bootstraps wave artifacts**, **synthesizes personas**, and **registers drift expectations**.
- **Finishes truthfully.** The agent removes the consumed bootstrap file, prepares and marks the structured operator-summary row, calls final `wf_audit_install()` until it returns `{status: "complete"}`, and only then delivers the prepared summary covering what was seeded, the workflow, commands, roles, and the docs gate.

---

<a id="your-first-wave"></a>

## Fix a bug or add an enhancement

Suppose you maintain an API. The on-call engineer needs to know whether the process can still answer requests during a database outage. Once Wavefoundry is installed, start with whichever request fits your project. Type it in your coding agent’s chat.

| If you want to… | Try this request |
| --- | --- |
| Add a missing health check | “Plan an endpoint at `/healthz` so the on-call engineer can tell whether the API process is answering. It should return HTTP 200 even when the database is down.” |
| Fix an existing health check | “Our `/healthz` endpoint returns HTTP 503 when the database is down, even though the API process can answer requests. Plan a fix so it returns HTTP 200 in that case.” |

### Agree on what should happen

Your agent writes a *spec*, a short plan for one change. Read its acceptance criteria to see what the team will test. In this example, both requests lead to the same check. Stop the database, leave the API running, and request `/healthz`. Expect HTTP 200. A separate readiness check can tell callers whether the API can serve requests that need the database.

### Plan the work

> Resume the health-check spec. Plan the approach and break it into tasks.

For the enhancement, the plan calls for a route and a test. For the bug fix, first reproduce the HTTP 503 with a regression test, then correct the existing route. If product and engineering split the work, the engineer resumes the same file under `docs/plans/`. You can also do both steps yourself.

### Check the plan before coding

Wavefoundry calls the changes you implement and review together a *wave*. A wave can contain a single fix or enhancement.

> Create a wave for this spec and prepare it.

The agent adds the spec to the wave and checks that the plan has clear acceptance criteria and the required readiness approvals.

### Implement and verify the change

> Implement wave.

When the agent finishes the code and tests, ask it to check the result.

> Review wave.

Look for the result the on-call engineer needs. Did a request to the running API return HTTP 200 while the database was unavailable? For the bug fix, the review should show that the same test caught the original failure and passed after the fix.

### Close the work

When you have reviewed the evidence and are ready to close, tell your agent:

> Close wave.

Wavefoundry checks the required approvals and completion records, then keeps the spec and review evidence in the repository.

To start another change while the first awaits your decision, ask: “Pause wave A and implement prepared wave B,” using their IDs. A reviewed, finished wave appears as **Awaiting closure**. Later, “Close wave A” closes that delivery while work on B continues.

### The lifecycle in five stages

Every change follows the same five stages. The dashboard shows them as five tiles, and each tile's dialog explains its stage.

| Stage | What you do | Who reviews | What can stop you |
| --- | --- | --- | --- |
| 1. **Plan spec** | Ask for a spec. The agent writes one file holding the outcome, acceptance criteria and tasks. Optional: **Review plan** walks the open decisions with you. | Nobody yet. **Review plan** records no approval. | No code is edited until the spec's wave is readied. |
| 2. **Prepare wave** | **Create wave**, **Add spec to wave**, then **Prepare wave**. You can ready several waves at once. | Readiness reviewers, then the readiness Wave Council (a red-team primer, fixed seats and one rotating seat, synthesized by the council chair). A small change you select at admission gets one independent code reviewer instead. | Implementation refuses until the readiness approval is recorded. Editing a reviewed spec section means preparing again. |
| 3. **Implement wave** | **Implement wave** opens the wave and builds every admitted spec. | Nobody yet; reviewers run in the next stage. | By default only one wave is open at a time. Edits to framework or seed files also need their edit gate opened. |
| 4. **Review wave** | **Review wave** checks the result against the acceptance criteria. | The required delivery reviewers. The delivery Wave Council joins only when the change crosses a boundary such as a release, a trust or permission boundary, or cross-platform behavior. | A blocking finding sends the wave back for a repair, which the reviewer checks again. |
| 5. **Close wave** | Read the evidence, sign off, and tell the agent to close. Optional **Close spec** closes one reviewed change first. **Pause wave** parks work; a reviewed paused wave shows **Awaiting closure**. | You. Only the operator approves a close. | Close refuses without your signoff, a required approval, or with an unchecked acceptance criterion. In the Wavefoundry framework repository itself, close also needs a current, passing framework test run; in your project that check does nothing. |

The full facts for each stage, including what runs automatically, are in [Lifecycle At A Glance](.wavefoundry/framework/seeds/001-framework-lifecycle-overview.md#lifecycle-at-a-glance).

---

## Who this is for

Teams use Wavefoundry to build new products, take over unfamiliar systems and replace critical software while keeping services running. People choose the goals and decide what ships. The [Vision and Roadmap](VISION.md) describes the autonomous engineering laboratory and the next step in its development.

Wavefoundry runs locally. There is no required hosted service, account or telemetry.

Projects can optionally share embedding and reranking models through a compatible local inference service. See the [framework setup guide](.wavefoundry/framework/README.md) for configuration and opt-out instructions.

- Solo engineers and small teams building a new product or operating software that will live for years.
- Teams inheriting unfamiliar systems, reducing technical debt, modernizing components or replacing an existing product.
- Engineers coordinating work across sessions, contributors and AI hosts while preserving decisions and review evidence.

Start with code intelligence or a bounded change. Add longer-horizon planning when the work needs it; a small fix does not need a new hierarchy.

### Coming from Spec Kit or OpenSpec

If you already work spec-first, the documents map across like this. The Spec Kit and OpenSpec cells were checked against each project's official documentation on 2026-11-16; both tools change, so treat them as a starting point.

| What it is | Wavefoundry | Spec Kit | OpenSpec |
| --- | --- | --- | --- |
| The document that plans one piece of work | A **spec**: one file, `docs/plans/<id>.md`, moved into its wave folder on admission | A feature, with its own `spec.md`, `plan.md` and `tasks.md` | A change proposal folder `openspec/changes/<name>/` holding `proposal.md`, delta specs, `design.md` and `tasks.md` |
| The durable description of current behavior | A **behavior contract** listed in `docs/architecture/contracts/index.md` | None mandated; the team chooses what happens to the feature documents after delivery, and the constitution persists | Main specs under `openspec/specs/` |
| The unit that is reviewed and delivered together | A **wave**: one or more specs, readied, reviewed and closed as a bundle | No core equivalent found | No equivalent found |
| What happens when the work is done | The spec stays in its closed wave folder as the record | Left to the team's retention policy | The change folder is archived and its deltas merge into the main specs |

A Spec Kit feature corresponds to one Wavefoundry spec, not to a wave. The commands map like this. They were checked on 2026-11-22 against the [Spec Kit README](https://github.com/github/spec-kit), its [command reference](https://github.github.io/spec-kit/reference/agentic-sdd.html) and its [quickstart](https://github.github.io/spec-kit/quickstart.html). Spec Kit is invoked as `/speckit.<name>`, or `/speckit-<name>` in Copilot skills mode.

| Spec Kit command | Wavefoundry step | The difference |
| --- | --- | --- |
| `constitution` | **Init Wavefoundry** writes `AGENTS.md`, the architecture docs and behavior contracts | Wavefoundry derives the operating rules from your repository; there is no single principles file |
| `specify`, `plan`, `tasks` | **Plan spec** | One command and one document hold the requirements, the approach and the tasks |
| `clarify` | **Review plan** (optional) | It records no approval and gates nothing |
| `checklist` | **Prepare wave** readiness reviewers and council | There is no checklist file; reviewers record approvals, and implementation refuses without the required ones |
| `analyze` | **Prepare wave** | Readiness is required, not optional |
| `implement` | **Implement wave** | It builds every spec in the wave; by default one wave is open at a time |
| `converge` | **Review wave** | Delivery reviewers record findings in a review ledger; review does not append tasks |
| none | **Create wave**, **Add spec to wave**, **Close wave** | A wave bundles specs for review and delivery, and only the operator approves its close |

If you use Spec Kit to specify, clarify, plan, and break work into tasks, you can make those requests in Wavefoundry too. **Plan spec** keeps the decisions in one document. Product can stop after defining behavior, and engineering can resume with the approach and tasks. Follow [the health-check example](#fix-a-bug-or-add-an-enhancement) to see that handoff, and [the five stages](#the-lifecycle-in-five-stages) for what happens next.

---

## What you get

**Arc → Wave → Spec.** An Arc is optional. A Wave admits Specs, and each Spec defines a scoped change. `Envision project` establishes the product destination and an adaptable roadmap. Optional `Plan arc` records a bounded outcome that can span multiple waves. `Plan spec` defines the individual changes, and waves carry those changes through implementation and review. Horizons describe progress toward the vision; arcs connect useful outcomes to the waves that advance them. These records support planning today; autonomous coordination of a program remains part of the roadmap.

**A structured delivery lifecycle**: Plan spec, Prepare wave, Implement wave, Review wave, Close wave. Implementation refuses until readiness is approved, by default only one wave is open at a time, and `Close wave` refuses without operator signoff. See [the five stages](#the-lifecycle-in-five-stages).

**A local MCP server with working knowledge of your codebase.** The same server that runs the lifecycle indexes your code and docs locally and exposes them as agent tools:

- **Semantic search over code and docs** — the agent searches by intent rather than grep pattern, with reranked results across your code and your `docs/` tree.
- **Exact lexical search** — a BM25 full-text layer over the same corpus for the queries intent search is weakest at: compound identifiers, error strings, rare tokens.
- **Code-graph queries** — call hierarchies, impact analysis, references, dependency walks, community clustering.

All exposed as MCP tools — `docs_search`, `code_search`, `code_ask`, `code_lexical`, `code_callhierarchy`, `code_impact`, `code_references`, `code_graph_community`, `wf_graph_report`, and others. They work before any wave runs. The agent can answer "where do we handle X?" using retrieved source and citations, with coverage limits made explicit. Why three index layers instead of one is covered in [How the code intelligence fits together](#how-the-code-intelligence-fits-together).

**An append-only review ledger.** Every review event on a wave — lane approvals, council verdicts, findings, repairs, operator signoff — is a typed record in that wave's `events.jsonl`. The ledger is the sole review authority: the wave record renders a projection of it, and approvals are bound to a digest of the plan text they approved, so editing the contract after approval lapses the approval instead of silently keeping it.

**Typed agent memory.** The agent records decisions, pitfalls, and field feedback as typed, reviewable memory records and recalls them in later sessions (`memory_search`, `memory_brief`), with proposals distilled from wave decision logs rather than free-form notes.

**A codebase map.** A generated, graceful-scaling orientation map of your code (`docs/references/codebase-map.md`) routes the agent to the right area — and its per-area `AGENTS.md` conventions — before it starts exploring.

**Built-in secrets detection.** Wavefoundry's local Python scanner checks project files with configurable offline rules and records findings in `docs/scan-findings.json`. Unclassified findings block closure; classified real secrets remain visible and need remediation before distribution. Failed scans of eligible files are reported separately from intentional exclusions. Call `wf_scan_secrets` for an on-demand scan; rule changes force a full rescan while retaining matching dispositions. Detection is a guardrail, not proof that a repository contains no secrets. [Rule and asset provenance](.wavefoundry/framework/scan/NOTICE.md).

---

## Design principles

- **Local-first.** Operational state lives on disk in your repo and your home directory. No service, no account, no telemetry.
- **Structural enforcement over policy.** Gates fire in the framework, not in seed-prompt language. An agent cannot talk its way past `wf_close_wave`.
- **Framework package choices.** Wavefoundry ships a lean extractable `wavefoundry-*.zip` for fresh installs and protocol-2 upgrades; that same zip is directly executable when a protocol-1 installation must cross to protocol 2. An optional, independently versioned `wavefoundry-models-<set>.zip` supplies verified offline embedding and reranker sources for controlled environments. The framework evolves in Wavefoundry's own wave process, gets packaged, and propagates to downstream projects.
- **Honest about scope.** What's required is required; what's optional is clearly labeled.

---

## What is installed

After `Install Wavefoundry` finishes, your repository has the following shape. It's durable — across upgrades, the same paths appear in the same places.

### In your repository

```
.wavefoundry/
  framework/         Framework code, seeds, dashboard assets
  bin/               Repo-local CLI shims
  index/             Local semantic, lexical + graph indexes
  logs/              Build, upgrade, dashboard logs                *
docs/
  prompts/           Public command catalog
  waves/             Wave records — your delivery history
  plans/             Specs being authored
  architecture/      Architecture docs
  agents/            Agent role docs, memory records, session handoff
  references/        Long-form project references
AGENTS.md            Agent-facing entry surface
CLAUDE.md            Claude Code-specific entry surface
.mcp.json            MCP server stdio entry
```

\* `.wavefoundry/index/` and `.wavefoundry/logs/` are gitignored — per-machine and regenerable. A few host-local runtime artifacts are also gitignored: `.wavefoundry/guard-overrides.json`, `.wavefoundry/dashboard-server.json`, `.wavefoundry/*.lock`, `.wavefoundry/framework/test-cache.json`.

Wavefoundry writes only to the paths above. The framework itself is committed so everyone on the team has the same version locked in the repo. If you run a host-specific renderer (Claude Code, Cursor, Codex, Junie, GitHub hooks), those write to `.claude/`, `.cursor/hooks.json`, `.codex/config.toml`, `.junie/`, and/or `.github/hooks/` — all committed. Skill-supporting hosts additionally get the `/wf-…` lifecycle skills as `SKILL.md` files under `.claude/skills/`, `.codex/skills/`, and `.agents/skills/` (see [Skills](#skills-the-lifecycle-as-slash-commands)) — committed too, so the whole team gets the same command menu.

What each `docs/` subdirectory carries — the agent reads these to ground its work:

- **`docs/prompts/`** — the catalog the agent looks up to route shortcut phrases (`Plan spec`, `Create wave`, and the rest).
- **`docs/waves/`** — your delivery history. Each closed wave is a committed record of who decided what, who reviewed, and what shipped.
- **`docs/plans/`** — staging area for specs being authored before admission into a wave.
- **`docs/architecture/`** — domain map, layering rules, current-state snapshots, data/control flow, ADRs. The agent reads this before drafting plans so it doesn't violate boundaries.
- **`docs/agents/`** — role docs (wave-coordinator, planner, reviewer specialists), persona definitions, typed memory records, and the session handoff file. The agent reads its own role description and any active watchpoints before each step.
- **`docs/references/`** — durable project context: memory, known pitfalls, project overview.

### On your user home directory

| Path | What it is |
|---|---|
| `~/.wavefoundry/venv/` | Shared tool venv (dependencies — APSW, sqlite-vec, ONNX, etc.) |
| `~/.wavefoundry/cache/fastembed/` | Embedding + reranker model weights (FastEmbed-quantized ONNX), fetched from Hugging Face on first index build, cached thereafter |
| `~/.wavefoundry/dist/` | Feature packages and, when published for a changed model set, `wavefoundry-models-<set>.zip` offline model assets |

### Network footprint

**Zero at runtime to Wavefoundry-controlled endpoints.** Embedding model weights are normally fetched from Hugging Face on the first index build and cached locally thereafter. The standard feature package verifies a complete matching download against its release-pinned manifest and records the same model-set identity as the offline companion; incomplete, altered, mixed, or incompatible caches remain unmanaged. In controlled or air-gapped deployments, download the feature package and its exact declared `wavefoundry-models-<set>.zip` asset into a standard distribution directory; upgrade verifies and materializes that set without a model download. Dependencies are installed only via `uv` during `wf setup` and during framework upgrades. No service, no account, no telemetry.

If a required model cannot download, first retry `wf setup` when network access is available. If that is not possible, manually download the exact `wavefoundry-models-<set>.zip` asset from the permanent [Model Assets release](https://github.com/coryhacking/wavefoundry/releases/tag/models) (or your approved internal distribution), leave it zipped, and put it in the target repository root, `~/`, `~/.wavefoundry/`, `~/.wavefoundry/dist/`, or `~/Downloads/`. Run `wf setup` again. Wavefoundry validates the model set, component hashes, and licenses before replacing the cache; an invalid archive leaves a verified cache unchanged.

---

## Core concepts

A *spec* explains why the team needs a change, what it covers and how the team will test it. A *wave* groups changes that the team reviews and closes together. The team keeps durable descriptions of implemented, tested behavior in *behavior contracts* in the collection indexed by `docs/architecture/contracts/index.md`.

### Lifecycle

A spec enters the pipeline by being admitted into a wave. The wave moves through five stages: **Plan spec**, **Prepare wave**, **Implement wave**, **Review wave** and **Close wave**. Three of them refuse to proceed when prerequisites are missing:

- **Readiness:** implementation refuses until **Prepare wave** has recorded the required readiness approval, normally from the readiness Wave Council.
- **Activation:** by default only one wave is open at a time; readying more waves does not open them.
- **Closure:** `Close wave` refuses without the required approvals, the operator's signoff and checked acceptance criteria.

The agent cannot route around these gates. The facts for each stage are in [Lifecycle At A Glance](.wavefoundry/framework/seeds/001-framework-lifecycle-overview.md#lifecycle-at-a-glance).

### Waves

A *wave* is the delivery unit. Work is admitted into a wave as one or more *specs*, gated through `Prepare wave`, implemented through `Implement wave`, reconciled through `Review wave`, and sealed by `Close wave`.

**Closest analogue:** a feature branch combined with a release notes draft. **Key difference:** the wave's lifecycle has *enforced gates* — the framework refuses to close when prerequisites aren't met, rather than relying on soft conventions.

### Specs

A *spec* is the structured planning artifact for one unit of work: Rationale, Requirements, Acceptance Criteria, Tasks, Risks, Decision Log.

**Closest analogue:** a GitHub Issue plus a design doc plus an internal RFC. **Key difference:** the spec lives next to the code in your repo (`docs/plans/` during planning, `docs/waves/<wave-id>/` after admission) and is what the agent reads, edits, and the framework lints.

### Seeds

*Seeds* are numbered prompt bodies — currently `001` through `250+` — that define how agents should behave at each lifecycle step. They live in `.wavefoundry/framework/seeds/` and cover everything from installing the framework to running adversarial council reviews.

**Closest analogue:** a style guide combined with operational runbooks. **Key difference:** the seeds are indexed and retrievable by the MCP server (`seed_get`, `docs_search`), so the agent reaches for them inline rather than re-reading them on every interaction.

### Feedback sensors

Two kinds: **computational sensors** (linters, validators, gate scripts that block when checks fail) and **inferential sensor lanes** (LLM-based code-review, architecture-review, security-review, qa-review, etc., recorded as structured evidence on the wave). Secrets detection is a built-in computational sensor — it scans for hardcoded credentials on every wave and blocks close until every finding is classified.

**Closest analogue:** CI pipelines combined with PR review assignments. **Key difference:** sensors record their findings as typed events in the wave's append-only review ledger, and `wf_close_wave` blocks until required-lane signoffs are present and current.

### Review ledger

Every wave carries an append-only `events.jsonl` — the sole authority for review state. Lane approvals, council verdicts, findings, repairs, and operator signoff are typed records carrying actor, phase, evidence, and integrity checks; the wave record renders a projection of it. A readiness approval binds to a *receipt* — a digest of the exact plan text that was reviewed — so editing the contract after approval lapses the approval instead of silently keeping it.

**Closest analogue:** a signed audit log. **Key difference:** the gates read the ledger, not the prose. `wf_close_wave` verifies signoffs structurally, and a stale or missing record blocks close.

### MCP server

A local MCP server (`wavefoundry`) exposes tools that operate on your repository's own files. It runs alongside your agent's host. No service, no account, no telemetry.

**Closest analogue:** a CLI you'd invoke yourself with structured I/O. **Key difference:** the agent calls the tools directly during conversation, so the lifecycle gates fire mid-conversation rather than only when you remember to run a check.

---

## How the code intelligence fits together

One question, three index layers — each covers the blind spots of the other two:

- **Semantic (vector) index** — code and docs chunks embedded locally and searched by meaning. This answers *intent* questions — "where do we validate uploads?" — when you don't know what anything is called.
- **Lexical (FTS5/BM25) index** — the same chunk corpus in SQLite full-text form, with a tokenizer that keeps `snake_case` identifiers whole. This answers *exact-token* questions — a compound identifier, an error string, a rare constant — which is precisely where embedding search is weakest.
- **Code graph** — extracted definitions, calls, imports, reads/writes, and inheritance edges, with community clustering. This answers *structural* questions — who calls this, what breaks if it changes, what path connects these two symbols — deterministic facts that no relevance ranking can produce.

`code_ask` composes them: vector candidates from the code and docs indexes fuse with BM25 candidates, a local cross-encoder reranks everything on one scale, a second hop expands symbols found in the top results, and the answer comes back as ranked citations — with per-citation freshness signals and a separate section of structural graph neighbors. The tool does mechanical retrieval routing, not LLM synthesis; your agent synthesizes from the citations, so every claim traces to a file and line.

The layers also degrade independently instead of failing together. The exact-navigation tools (`code_read`, `code_keyword`, `code_pattern`, `code_outline`, `code_constants`, `code_list_files`) read live files and need no index at all. `code_definition` and `code_references` are structural and merely get faster when the graph is present. Semantic search degrades to BM25 lexical ranking when the embedding model is unavailable, and every degraded mode is named in the response rather than silently guessed around. Agents are taught to reach for the narrowest tool that fits — a grep-shaped question never pays for a vector search, and an intent question never devolves into grep-thrashing.

## Measured token savings

Retrieval quality has a measurable payoff — context the agent did not have to load — and Wavefoundry measures it rather than asserting it.

Every retrieval tool response carries a `context_avoided` field, and each wave accumulates a **closed ledger**: for every distinct file whose content a response conveys, the ledger credits the whole-file size the agent would otherwise have read, then subtracts what the call actually cost (request plus response). Sizes convert to tokens by one deterministic rule (`ceil(UTF-8 bytes / 4)`). Each file credits **once** per wave phase no matter how many calls return it; listing tools credit only what a response conveys or enumerates as live — closed history never credits; and a net-negative phase floors at zero rather than borrowing against another. The result surfaces as `estimated_tokens_saved` per wave (`wf_list_waves`, `wf_current_wave`) and as a rendered block on the wave record.

The number is designed to be a defensible under-count, not a marketing figure. Counterfactual claims are quarantined: "a surfaced memory prevented a re-exploration" is a separate, labeled estimate that never sums into the measured figure, and the only sanctioned counterfactual channel into it is a matched-pair baseline evaluation (`wf_context_efficiency_eval`, minimum five qualifying pairs) that attaches the *most conservative* residual across the pairs. Full contract: [`docs/references/context-efficiency.md`](docs/references/context-efficiency.md).

---

## Host support

Any MCP-aware host can attach to the local Wavefoundry server. For some hosts, `wf render-surfaces` writes the config for you; for the others, you paste the stdio entry into the host's MCP settings yourself.

Hosts marked **skills** also receive the `/wf-…` lifecycle skills as project-local `SKILL.md` files (see [Skills](#skills-the-lifecycle-as-slash-commands)); the others use the shortcut phrases, which work on every host.

| Host | What to do |
|---|---|
| **Claude Code** (skills) | `wf render-surfaces --platform claude` |
| **Codex CLI** (skills) | The committed `.codex/config.toml` loads on project trust |
| **Cursor** | `wf render-surfaces --platform cursor` |
| **Junie** | `wf render-surfaces --platform junie` |
| **GitHub Copilot · Windsurf · Air · Warp** | Paste the stdio entry from [`docs/prompts/install-wavefoundry.prompt.md`](docs/prompts/install-wavefoundry.prompt.md) into your host's MCP settings |
| **Antigravity** (skills) | `wf render-surfaces --platform antigravity` |

---

## Day-to-day phrases

You'll use about seven phrases day-to-day; the rest of the surface is there when you need it.

- `Plan spec`: author a spec
- `Create wave`: create a planned delivery record
- `Add spec to wave`: admit a spec to a named wave
- `Prepare wave`: readiness gate before implementation
- `Implement wave`: open the wave and run the coordinator-managed implementation loop
- `Review wave`: run the required delivery reviewers
- `Close wave`: structured closure with operator signoff

The [full tool surface](docs/prompts/index.md) covers wave admin, code search, graph queries, dashboard control, gate management, and adversarial review. The catalog is searchable from inside the agent (`docs_search`, `code_ask`).

### Skills: the lifecycle as slash commands

You don't have to memorize the phrases. In hosts that support skills — **Claude Code, Codex, and Antigravity** — Wavefoundry renders every core command as a project-local skill under a `wf-` prefix, so typing **`/wf`** filters the host's command menu to the whole family:

| Skill | Same as saying |
|---|---|
| `/wf-plan-spec` | `Plan spec` (any kind: feature, bug fix, refactor, docs, …) |
| `/wf-review-plan` | `Review plan` — optionally stress-test a spec, or the current wave when none is named, before or after admission and before implementation; `Interrogate this plan` and `Stress-test this plan` remain phrase aliases |
| `/wf-prepare-wave` | `Prepare wave` |
| `/wf-implement-wave` | `Implement wave` |
| `/wf-review-wave` | `Review wave` |
| `/wf-close-wave` | `Close wave` |
| `/wf-close-spec` | `Close spec`: close one reviewed change inside the open wave with `wf_close_spec`; never closes the wave |
| `/wf-pause-wave` | `Pause wave` — park session state in the handoff |
| `/wf-council` | Convene an on-demand review: Wave Council, Archetype Council, or a standalone Red-team review |
| `/wf-evaluate-decision` | `Evaluate decision` — ADR-shaped comparison of two options |
| `/wf-memory-review` | `Memory review` — apply eligible memory consolidation and archival |
| `/wf-stats` | Call `wf_stats` and format project statistics; CLI fallback `wf stats` |
| `/wf-guru` | Cited code and documentation Q&A (also auto-routes; you rarely need to invoke it) |
| `/wf-upgrade` | `Upgrade Wavefoundry` — the framework-maintenance checklist |
| `/wf-techdocs` | `Refresh TechDocs` — generate the missing-only Backstage catalog + TechDocs baseline (`wf_techdocs_baseline` over MCP, `wf techdocs-baseline` as the CLI fallback), then author the published pages; an explicit read-only request selects the review-only branch, which runs the `wf_techdocs_audit` publication audit and proposes edits without writing |

`/wf-review-plan` is the only skill for the optional no-signoff plan stress test. `/wf-review-wave` remains the separate lifecycle command that runs the open wave's required review lanes and records typed evidence.

Workflow skills are thin pointers to the same `docs/prompts/*.prompt.md` workflow the phrase uses, so the two never drift, and the skills carry the load-bearing reminders inline (closure is operator-owned; the stage gate applies before any code edit). Tool-only skills such as `/wf-stats` instead name their MCP tool and explain how to structure its results; they compute no figures and need no backing prompt. Skills render on `wf setup` and on every **Upgrade Wavefoundry**; hosts without a skill mechanism (Cursor, Junie, Copilot, Windsurf, Warp, Air) keep the phrase interface, which works everywhere.

> Skills whose backing workflow exists only in some repositories render only there — for example `/wf-package` (building the framework distribution) appears in the Wavefoundry source repo and nowhere else, and `/wf-code-cleanup` (the recommend-only maintainability sweep) appears wherever the cleanup prompt is present; `/wf-techdocs` renders once `docs/prompts/refresh-techdocs.prompt.md` exists, which is every target after the prompt-surface reconciliation.

---

## For enterprise forks

If you fork Wavefoundry for internal distribution, the upstream GitHub URLs above (`github.com/coryhacking/wavefoundry/releases`, the version badge's **link target**, and the link inside the bundled `install/install-block.md`) need to point at your fork. The version badge **image** is now a static shields badge whose value `build_pack.py --release` stamps automatically, so it's fork-stable — only its link target needs redirecting. The shortcut phrase, the install flow, and the in-zip surfaces are fork-stable; only the download/release-page links need redirecting.

Specific places to update when you fork:

- This `README.md` — the version badge's **link target** (line ~3; the badge image is static and its version is auto-stamped by `build_pack --release`) and the Releases download link in **Quick start → (a)**.
- `.wavefoundry/framework/install/install-block.md` — the README link near the bottom. This block is auto-prepended to every release's notes by `build_pack.py --release`, so the link follows your fork's release pages.
- Any internal docs or onboarding decks that quote the install steps verbatim.

The framework intentionally does not auto-detect "what fork is this" — the GitHub remote URL is the source of truth, but the install surfaces are static so that an air-gapped operator can still read them. Forks own the redirection step.

## For teams

Three questions a team evaluating Wavefoundry typically asks.

### Adoption cost

Install, drive a small wave end-to-end, and decide whether the discipline fits your codebase. The framework provisions per-repo and lives entirely in your repo plus `~/.wavefoundry/`. No infrastructure to operate, no shared service to run.

### Lock-in 

All planning artifacts (specs, wave records) are Markdown in your `docs/` tree. They're readable, grep-able, and survive Wavefoundry being deleted. The semantic index in `.wavefoundry/index/` is regenerable from source. Removing Wavefoundry is `rm -rf .wavefoundry/` plus `rm .mcp.json AGENTS.md CLAUDE.md` if you don't want the host shims — your `docs/` directory still tells the story of what was shipped.

### Security 

Local-only operation. No network calls at runtime to Wavefoundry-controlled endpoints. No service, no account, no telemetry. Embedding model weights fetched from Hugging Face on first index build, cached locally. Dependencies installed via `uv` with a supply-chain age guard during install and upgrade. Audited file-write surface — Wavefoundry never edits files outside the paths shown in [What is installed](#what-is-installed).

Credential scanning is built in: the framework checks every project file against a community Gitleaks ruleset and blocks wave closure until findings are classified. Your `docs/scan-rules.toml` extends or overrides the framework defaults for project-specific needs.

---

## Upgrading

```
Upgrade Wavefoundry
```

For an ordinary protocol-2 upgrade, the agent detects framework drift, reconciles prompts and hook
surfaces, runs the docs gate, reloads the MCP server in-process (release cutovers that require it
instruct a full host restart instead), and updates the semantic index. The upgrader searches the
project root, `~/`, `~/.wavefoundry/`, `~/.wavefoundry/dist/`, and `~/Downloads/` for the highest
semver feature zip. If that feature declares an offline model set, it looks in the same locations
for the exact `wavefoundry-models-<set>.zip` asset; it does not select a model asset by "latest".

Setup and upgrade report closed waves awaiting memory curation and candidates awaiting validation;
this advisory work does not pause installation or index publication. Run **Review memories** when
you want to curate that history, using `memory_backfill(mode="create")` followed by `memory_validate`.

An optional `wavefoundry-<semver>.<build>.with-models.zip` embeds that companion and is directly upgradeable. Matching canonical caches avoid extraction; models stay outside installed framework source. New discovery prefers lean for an equal version/build. On an installed 1.31.0 runner, use the incoming ZIP executable after stopping target services: `python3 <combined.zip> --root <repo> --confirm-hosts-stopped`. Follow its retained continuation on a pause. For fresh installs, use the verified preview and apply commands in the quick start.

A protocol-1 installation at 1.8.0 or later moves to the current release the same way: same
package, same shortcut phrase, no intermediate version to stage through. The agent stops the
dashboard and every attached MCP/agent host, then executes the exact returned argv once through its
ordinary non-MCP shell; the operator does not copy or type the command. Restart every attached host
after it returns, then follow its structured reconciliation/cleanup result. There is no special
upgrade package, separate bridge asset, or second feature command. A source below 1.8.0 stops before
any change is made and must first be upgraded to that floor.

---

## Contributing

Wavefoundry uses the Wave Framework to develop itself. The maintainers use the same MCP tools — semantic search, code-graph queries, lifecycle gates — that ship to downstream projects. The wave directory in this repository is the worked evidence.

See [CONTRIBUTING.md](CONTRIBUTING.md) for how to contribute.

## Security

See [SECURITY.md](SECURITY.md) — local-first means no service to attack, but the supply-chain surface (`uv`, dependency install) is still real. Wavefoundry also scans your project files for hardcoded credentials using a built-in Gitleaks-based ruleset; findings are tracked in `docs/scan-findings.json` and must be resolved before a wave can close.

## License

Apache 2.0 — see [LICENSE](LICENSE).
