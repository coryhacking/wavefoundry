# Wave Framework

This folder is Wavefoundry's canonical Wave Framework source for initializing, upgrading, and running an adaptive wave-based context framework for other projects.

- Canonical source folder in Wavefoundry: `framework/`
- Friendly shorthand: `Wave Framework`
- Scope: shared prompt pack, shared script implementations, and framework-local migration helpers
- Boundary rule: project-specific outputs belong in the target repository's `docs/`, root agent entry files, and platform-native agent folders, not in this shared pack
- Core upgrade model: this source tree should be renderable or packageable into another project's repository, then used to initialize or upgrade that project's local context system

## Setup after a clone or pull

`wf upgrade` installs a framework release; `wf setup` makes the framework
currently checked out usable on this machine. A pull or merge does not by itself
require setup. Check readiness after checkout changes: ordinary product edits
need index refresh when stale; an installed framework version, configuration or
local environment change may require the reported setup action. Source-only
framework changes at unchanged VERSION do not automatically request setup.
Setup selects no archive and preserves project customizations. Missing indexes
build, compatible indexes update, and supported obsolete storage uses the
existing staged migration and verified cleanup.

A pending archive-owned upgrade cannot be adopted by setup: keep its original
archive and exact continuation. A setup-owned handoff retains the installed
framework fingerprint and supplies a setup command with explicit host-stop
confirmation. Stop the repository's hosts and run it from an external terminal.
If the installed source changes during recovery, restore the recorded framework
before retrying; never edit receipts or delete the only index copy. Unknown or
newer storage and ambiguous ownership remain preserved with a refusal.

Setup and upgrade synchronize one advisory inventory pass and report distinct closed waves without memory plus candidates awaiting validation. Reporting reads those rows without a second inventory walk; it has no fixed time or byte bound. Inventory or memory-state errors report unavailable by exception type and never pause installation or index publication. Run **Review memories** (`memory_backfill(mode="create")`, then `memory_validate`) when you choose to curate history; ordinary incremental indexing refreshes candidates and judgments.

**Check first when unsure:** `wf setup --check` (optionally `--root PATH --json`)
reports `ready` (exit 0), `action_required` (exit 1), or `indeterminate` (exit 2).
Follow the reported action: plain setup for local preparation, a host restart for
stale loaded code, or the retained owning command for pending recovery. After a
failed setup the check reports the recorded phase and the validated next step.
An unreadable legacy source requires recovery of a compatible duplicate first. Do not
substitute setup for a pending upgrade continuation. The check installs nothing,
downloads no models and does not repair or rebuild indexes. It is read-only for
application data; SQLite may create or update normal WAL/SHM coordination files.
It is a bounded readiness check, not a complete integrity, freshness or search-quality audit.

### Discover CA bundles in a downstream client

With the installed framework’s `scripts/` directory on Python’s import path, distributions can use the supported import `from trust_bundles import trust_bundle_candidates`. Each call returns a fresh list of existing file paths and keeps the first occurrence of each path. Setup uses the same order:

1. `CODEX_CA_CERTIFICATE`, `CLAUDE_CODE_CERT_STORE`, then `NODE_EXTRA_CA_CERTS`.
2. `SSL_CERT_FILE`, then `REQUESTS_CA_BUNDLE`.
3. Platform bundle files, then the certifi default when available.

Discovery can return an empty list. Importing and calling the accessor leaves the process environment intact. A client can load a selected PEM file into its own verifying context with `ssl.create_default_context(cafile=path)`.

## Optional Tensorwell inference

Setup skips local embedding probes for service-covered models. Mixed workloads
still prepare uncovered local models, and an automatic local CPU fallback does
not disable covered service work. Explicit local/provider policy remains in force.

To see what an index build actually used, inspect a running/finished
`index_build_status` response's `embedding_execution`. Afterward, `previous_stats`
retains successful `embedding_execution` and the `latest_embedding_attempt`,
including later failed/incomplete work.
Per-layer provider rows count accepted embedding inputs and, for Tensorwell,
logical requests offered/succeeded; retries do not add logical requests. Local and
opaque adapters have null request counts. No-op work is zero, legacy evidence is
unknown, and failed attempts remain distinct from successful publication. These
child-build observations are separate from MCP-process inference counters.

An already-installed compatible Tensorwell service can share the pinned Arctic S
embedding and MiniLM-L6 reranking models across local Wavefoundry processes. Initial
support is the qualified macOS CoreML pair; unknown profile/runtime identities and
partial configurations retain local inference. Existing model pins, index precision,
CPU/provider overrides and reranker-disable settings remain in force. Memory retrieval
also uses the qualified service, without loading a separate local reranker. When service
selection is unavailable, its existing CPU INT8 fallback remains. A failed selected
service call uses explicit lexical recovery, without retrying through a local model.

At actual MCP serving startup, Wavefoundry schedules one background attempt to discover
and, for a qualified installed controller, start the configured service with no menu.
The 30-second budget includes cancellation/reaping of only its own CLI child. It never
stops a shared service, changes Tensorwell configuration, installs Tensorwell or downloads
its models. Setup/indexing processes may reuse a ready service but do not auto-start one.
Imports, dry runs, status and reload do not start it either.

Set `WAVEFOUNDRY_DISABLE_TENSORWELL=1` in the Wavefoundry process environment to disable
both service selection and automatic start. `wf_server_info().data.tensorwell` reports
compact backend/startup/fallback state without credentials or input text. Incompatible
or unavailable service discovery keeps the local route. Failure after service selection
discards unpublished output; retry after the service recovers or use the local route.
No backend switch alone requires rebuilding a compatible index. Normal `wf setup`
validation, explicit provisioning and local fallback dependencies are retained.

The service must expose authenticated `/v1/capabilities` with `schema_version` 1 or 2,
nested `limits`/`timeouts` and `workloads.supported` containing interactive and batch.
The client validates the advertised timing format and normalizes these wire fields
into its existing internal capability summary. A pre-capabilities service uses the local route
with `capabilities_unsupported`. Selection remains macOS arm64 only. Indexing uses
32-item batch requests with a negotiated service deadline up to 300 seconds each;
queries and reranking use interactive requests with a service deadline up to 30 seconds.
Each request has a 10-second delivery margin. A batch operation's total ceiling is
its request count times that allowance; interactive operations have a 40-second
ceiling. Neither workload changes the pinned model or index precision.

When advertised by the supported schema-2 `client_session` declaration, a random session hint identifies this Wavefoundry
process across its requests and reloads. Forked children get a new hint. The hint
is never published in diagnostics. One batch request and up to four interactive
requests may run concurrently; interactive work does not queue behind the batch lock.
Overload waits respect bounded integer `Retry-After` values and use at most three
retries. Batch deadline failures can retry once; interactive deadline failures do
not. Readiness, credentials and uncertain delivery have narrowly bounded recovery,
with no more than four attempts per request and no attempt beyond the operation
deadline. A failed selected call never constructs a local fallback model.

`wf_server_info().data.tensorwell` includes negotiated `capabilities`, per-role
`timing`, process-local `counters`, `last_readiness_at`, and cached `stats` with
`stats_reason`. Statistics are best-effort and do not decide model compatibility;
`load_count` counts constructions, not resident models. Status reads perform no
HTTP and expose neither text, credentials, session hints nor service error messages.
Statistics schemas 2 and 3 use `schema_version` and a `models` array on the wire;
the client locates rows by `model.id` and reports the pinned profiles by ID.
Wire `model.load_count` becomes the existing per-profile count; null optional labels
are omitted and global policy fields are dropped. Inference timing comes from
`metadata.workload` and `metadata.timing`, preserving the normalized cached shape.
Acceptance separates real synthetic inference against the selected local service
from isolated failure/recovery controls; both results and limits are recorded before closure.

## Python runtime advisory and transition

On native Windows, diagnose the required `python3` command before first setup and when an already-seeded checkout is opened on a new workstation: `powershell -NoProfile -File ".\.wavefoundry\framework\scripts\diagnose_python.ps1"` from the repository root. The read-only script requires neither Python nor MCP. A discovered `python.exe` is evidence for diagnosis, never an alternate MCP command. Use the approved executable or a permitted user PATH repair; when policy blocks both, keep setup unready and use the IT handoff in `.wavefoundry/framework/seeds/011-install-wavefoundry-phase-1.prompt.md` **Python prerequisite**. Do not bypass execution policy, reseed, or rebuild index data for this local command gap. After repair, verify fresh-host `python3 --version` and `python3 .wavefoundry/framework/scripts/server.py --dry-run`, then restart/reconnect the host. Native-Windows qualification for this change is pending real host execution. On first installation, a successful supported `python3` check permits setup to provision the tool environment before the server dry-run; do not require MCP bootstrap before its dependencies exist. Existing provisioned checkouts need no forced setup or rebuild merely for command repair.

**Wavefoundry tooling Python runtime:** this policy applies to Wavefoundry’s CLI, MCP server and indexing tools. It does not change the host project’s application language or runtime requirements (for example, Java and its JDK). Python 3.14 is recommended. Python 3.11 to 3.13 remain supported and receive security fixes only; python.org publishes no installers for those fixes, so a copy installed from python.org stops receiving them, while package-manager builds may continue. The minimum is still 3.11, and no removal release is scheduled. Dependencies must support the selected interpreter; this recommendation does not qualify every future Python release.

`wf` prints one advisory to stderr per invocation on Python 3.11 to 3.13, including help and setup checks. Direct MCP serving prints it once at process startup; help, `server.py --dry-run`, imports, tool calls and background assessments do not repeat it. The advisory itself changes neither exit codes nor readiness and does not install Python or replace environments. Existing compatibility refusals still apply.

If a host hides MCP stderr, inspect `index_health().data.setup_readiness.advisories`, or the `advisories` list in `wf setup --check --json`. `python_runtime_deprecated` reports the executing interpreter and recommended minimum; the code keeps its original name so existing consumers keep working, although these versions are supported. It is separate from repair actions: the advisory alone does not require setup or an index rebuild.

To deliberately move to newer Python:

1. Install Python outside Wavefoundry. Select the newer interpreter as `python3` on PATH for both the setup terminal and the agent host; verify `python3 --version`. Invoking a version-specific executable alone is insufficient because setup's MCP verification launches PATH `python3`.
2. Every project on this machine shares one tool environment unless `WAVEFOUNDRY_TOOL_VENV` is set, so the move is workstation-wide: setup under the new Python rebuilds that environment for every project, with this project's Wavefoundry release. A project on an older release may then fail until it is upgraded too. Upgrade the other projects first, or give this project an isolated environment as described below. Stop all consumers of the shared tool environment, including MCP servers and dashboards for other repositories. Ordinary setup already replaces an environment built for a different Python minor version. Alternatively, select an isolated `WAVEFOUNDRY_TOOL_VENV` before setup and pass that same override to the agent host's launch environment.
3. Run `./.wavefoundry/bin/wf setup` (PowerShell: `.\.wavefoundry\bin\wf.cmd setup`) from the repository. Setup provisions dependencies under the selected Python; it does not install or select Python for you. If a recovery receipt is pending, follow its owning continuation instead of substituting setup.
4. Fully restart the agent host with the selected PATH and any environment override, then check `index_health()`. An in-process implementation reload cannot change its interpreter.

The environment replacement path was exercised with disposable Python 3.11 and 3.13 environments on macOS Apple Silicon. That check does not qualify full dependency/model installation or native Windows/Linux execution.


## Choose Python on Windows

You can keep a working Python 3.12. Wavefoundry requires a host-visible `python3` version 3.11 or later and recommends 3.14. The switch below awaits native Windows confirmation. Use an approved x64 runtime for the index. Before changing a shared installation, read the [transition precautions](#python-runtime-advisory-and-transition) above.

### Identify the current Python

Open a new PowerShell terminal at the project root outside any virtual environment. If you use the Python install manager, first confirm an approved runtime is already installed with `pymanager list`. With no runtimes, even a launch probe can trigger manager installation. Stop and ask IT if provisioning is restricted.

```powershell
Get-Command python3,python,py,pymanager -All -ErrorAction SilentlyContinue
where.exe python3.exe
where.exe python.exe
powershell -NoProfile -File ".\.wavefoundry\framework\scripts\diagnose_python.ps1"
```

If policy blocks the script, use the manual checks here and report the restriction. Never bypass policy. With the legacy launcher, `py -0p` lists paths. Without `py`, use the commands above and inspect the approved install location, often under `$env:LocalAppData\Programs\Python`. For each trusted candidate, including each available `python3.exe`, substitute its full path and run both probes.

```powershell
$candidate = 'C:\replace with approved path\python.exe'
& $candidate -I -S -B -c "import sys; print(sys.executable, sys.version)"
$LASTEXITCODE
python3.exe -I -S -B -c "import sys; print(sys.executable, sys.version)"
```

Compare the printed **runtime** path and version with the diagnostic's resolved **command** path and identity. An alias can redirect to another file.

- **ok** means the selected interpreter meets the floor. A working WindowsApps 3.12 may stay even if another candidate reports 3.14.
- **missing** means no application was found. A working `python.exe` alone cannot start every caller. For **too_old**, choose a supported runtime.
- A Store redirect without Python output is a failed placeholder. A WindowsApps path alone proves no failure. For **failed_exit**, launch errors, invalid output or timeouts, keep the error and treat the cause as unknown unless established. Check Manage app execution aliases for the provider.

### Change selection only if permitted

Follow the [Python Windows installation guide](https://docs.python.org/3.14/using/windows.html) for your installer. These changes can affect other tools.

- **Legacy python.org installer.** Adding its directory to PATH exposes the files it supplies. Check for a working `python3.exe` there first. If present, open Edit environment variables for your account and move its approved directory before the competing user PATH entry. If it supplies only `python.exe`, PATH ordering cannot create the missing name. Keep a supported selection, use an already approved manager route below or ask IT.
- **Python install manager.** Check `pymanager list` for the desired installed tag. In Manage app execution aliases select the manager's Python (default) provider for `python3.exe` if available. Keep its WindowsApps directory on user PATH ahead of competing user entries. To select an installed 3.14, set the user environment variable `PYTHON_MANAGER_DEFAULT` to `3.14` in the account environment editor. Check the default again in a new terminal. A versioned alias alone cannot satisfy `python3`. If the manager cannot select that installation or policy fixes precedence, stop and ask IT.

Avoid copied executables, shell aliases and shims. No step requires elevation, Store access or Developer Mode. If no permitted route works, defer setup for the missing or incompatible command. Send IT the failed stage, command, resolved path, output or error and exit code, intended path/version and policy constraints. Request approved Python 3.11+ as `python3` for both terminal and restarted host.

### Verify each caller

Open another fresh terminal and repeat the identity checks. Fully quit the agent host and reopen it with the updated environment. Use approved process creation logs or host launch tracing to compare the first Python image, command line and parent for each row against the verified runtime. Follow alias redirection to the runtime. If tracing is unavailable, ask IT to confirm identity. Success alone cannot distinguish two supported versions.

| Caller | Action and expected evidence |
| --- | --- |
| CLI | Run `.\.wavefoundry\bin\wf.cmd --help`. Check the Python starting `wf_cli.py`. On 3.12 the advisory also prints its identity. |
| Setup | Run `.\.wavefoundry\bin\wf.cmd setup --check --json`. Check the same entry with `setup`, which dispatches to `setup_wavefoundry`. Inspect readiness before any setup writes. |
| MCP | Once provisioned, run `python3 .wavefoundry/framework/scripts/server.py --dry-run`. Separately reconnect the restarted host and check its configured `python3` launch of `server.py` and initialization. |
| Generated hook | For Codex, inspect Stop's `commandWindows` in `.codex/hooks.json`. End a turn with hooks enabled and trace `python3 -I -c` running `stop_coordinator.py`. A silent hook is inconclusive. |

Expect the same intended version and runtime path for all four. The CLI and server can load managed packages in process. Setup may later run tools under the managed environment, and the hook can activate it for specific work. A later environment path cannot establish the original selection. If results disagree, check host PATH, active environments and alias ownership before changing anything else.

## Local index compatibility

Ordinary updates reuse compatible embeddings. If provider selection changes the recorded semantic precision between `full` and `int8`, the update refuses before embedding or changing the published epoch rather than silently rebuilding the corpus. This can happen after a GPU probe fails or an index moves to a CPU-only machine. Restore the compatible provider environment and retry the ordinary update, or deliberately run `wf setup --full` to re-embed at the new precision. The refusal names the affected layers and both precisions. Fresh CPU-only indexes and same-precision incremental updates remain supported; genuine model revisions still follow their existing migration rules.

A project keeps ONE local index database, `.wavefoundry/index/index.sqlite`, holding the docs and code semantic layers together with the code graph and its communities; only the agent-memory store stays separate. It requires Python 3.11 or newer, `apsw==3.53.4.0` (bundled SQLite 3.53.4) and `sqlite-vec==0.1.9`. All dependencies must support the selected Python/OS/architecture; a wheel listing alone does not certify an end-to-end install.

| Target | Pinned sqlite-vec binary availability |
| --- | --- |
| macOS Apple silicon | Available |
| Intel Mac (outside Wavefoundry’s supported hosts) | Available |
| Linux glibc x86_64 / aarch64, including corresponding WSL2 environments | Available; APSW requires glibc 2.28 or newer |
| Native Windows x64 | Available |
| Linux musl, native Windows ARM64 or Windows 32-bit | Unavailable; this sqlite-vec release has neither matching wheels nor a source distribution |

Use a local WAL-capable filesystem for `.wavefoundry/index/`; in WSL2 prefer the Linux filesystem. Network and VM shared filesystems are not qualified by their path or OS name. Setup/conversion probes native WAL write/read on that filesystem before semantic format mutation. A runtime or filesystem failure requires fixing the reported condition and retrying the ordinary command; deleting/rebuilding on the same unsupported filesystem is not a remedy.

Prepared updates stay in memory within a 64 MiB retained-operation budget. Larger batches spill to an owned temporary directory below the index directory, using the same filesystem and free-space budget. Keep headroom for the index, WAL, prepared work and any retained migration backup. Runtime, permissions and disk failures retain the authoritative index; cleanup removes only verified owned artifacts. A Windows sharing/access failure during cutover retains migration recovery state: release database handles or correct permissions, then retry the owning setup or upgrade continuation. Do not force deletion or disable security software. Storage conversions record a versioned receipt beside the index and are recovered FORWARD by re-running the owning setup or standard upgrade from the retained source; there is no backward rollback to the previous framework, and a framework older than the receipt refuses to open the repository rather than creating a second database beside the new one.

Protected runtimes preserve index state when an older producer encounters newer graph, semantic, chunker/walker or lexical contracts, or when compatibility cannot be proved. Restart the affected host and retry the ordinary command; deleting the index or forcing a rebuild through the stale host is not recovery. Equal revisions remain incremental, and a current runtime can rebuild older supported state or apply a supported model change. The first upgrade from an unprotected runtime pauses before publication even at the same storage schema: stop repository-associated hosts and run the returned fresh CLI command with `--confirm-hosts-stopped` and the retained `--pack`. Keep the checkpoint and original package; host discovery is best effort and package identity is checked on resume. This handoff needs no intermediate release or artificial storage conversion.

Binary inventory: [sqlite-vec 0.1.9](https://pypi.org/project/sqlite-vec/0.1.9/) and [APSW 3.53.4.0](https://pypi.org/project/apsw/3.53.4.0/). Conversion execution qualified locally on macOS Apple Silicon; native Windows and Linux package execution remain pending release qualification.

## Public Commands

Use these public phrases in a target project's repository:

- `Init Wavefoundry` (legacy: `Init wave framework` / `Init wave context`)
- `Upgrade Wavefoundry` (legacy: `Upgrade wave framework` / `Upgrade wave context`)
- `Plan initiative` (optional outcome and continuation brief across waves, using existing records; no new tracker or lifecycle authority)
- `Envision project` (ambitious product vision and an adaptable roadmap through useful technical and nontechnical advances; advisory architecture, red-team and Archetype Council reviews, no implementation authority)
- `Plan spec` (alias: `Plan change`)
- `Create wave`
- `Add spec to wave` (alias: `Add change to wave`)
- `Remove spec from wave` (alias: `Remove change from wave`)
- `Prepare wave`
- `Implement wave`
- `Implement spec` (alias: `Implement change`)
- `Pause wave`
- `Review wave`
- `Review memories` (alias: `Memory review`)
- `Close wave`
- `Close spec` (alias: `Close change`; one change inside the open wave; Close wave remains the only wave close)
- `Review plan` (natural-language aliases: `Interrogate this plan` / `Stress-test this plan`; optional and no-signoff, before implementation)

In hosts that support skills (Claude Code, Codex, Antigravity), the core lifecycle commands are also rendered as project-local `SKILL.md` files under a `wf-` prefix (`/wf-plan-spec`, `/wf-prepare-wave`, `/wf-implement-wave`, `/wf-review-wave`, `/wf-close-wave`, `/wf-close-spec`, `/wf-review-plan`, `/wf-pause-wave`, `/wf-council`, `/wf-evaluate-decision`, `/wf-memory-review`, `/wf-investigate`, `/wf-upgrade`), so typing `/wf` filters the host's command menu to the family. Each skill is a thin pointer to the same `docs/prompts/*.prompt.md` workflow as its phrase; the two never drift. `wf-review-plan` is the only plan-review skill; the old wording remains phrase-level compatibility only. It is distinct from `wf-review-wave`, which runs required delivery-review lanes and records typed evidence. The registry lives in `scripts/render_agent_surfaces.py` (`SKILL_REGISTRY`, `render_skills`) and renders on `wf setup` and every upgrade; a skill with a `requires_doc` gate renders only where its backing prompt exists.

`wf-envision` is available after seed 100 authors the local Envision core and four internal phase companions, then surfaces are rendered again. Seed 179 owns the strategic core; `seeds/envision/{research,revision,review,delivery}.prompt.md` owns phase detail installed at matching `docs/prompts/agents/envision/` paths. The core requires each applicable local companion at its point of use. Seed 160 reconciles this complete set, including companion-only changes, while preserving compatible customization and surfacing conflicts. Helpers are not public commands or skills. The thin skill and phrase author one coherent vision by default, with detailed review accounting in the response; explicit evidence-location policy is honored. Installation creates no vision, and authoring grants no implementation authority.

Packaging (maintainer / cross-repo distribution) uses **`Package Wavefoundry`** — the wavefoundry-repo-only operator entry lives at `docs/prompts/package-wavefoundry.prompt.md` in the wavefoundry source tree and is intentionally not shipped to consumer projects (consumers run **`Upgrade Wavefoundry`** instead). From the Wavefoundry repository root, run `python3 .wavefoundry/framework/scripts/build_pack.py --version MAJOR.MINOR.PATCH`. The script writes exactly one `wavefoundry-MAJOR.MINOR.PATCH.<build>.zip` to `~/.wavefoundry/dist/` by default, where `<build>` is the 4-character pure-time build suffix. It stamps `.wavefoundry/framework/VERSION` to `MAJOR.MINOR.PATCH+<build>` before writing the package. Extracting at a repository root restores the canonical framework source layout; executing that same zip supplies the verified one-command protocol-1→2 bridge. Internal bridge components are payloads inside the package, not release assets. Legacy phrases such as **`Package wave framework`** and **`Package wave context`** remain accepted only as migration aliases.

**`Install Wavefoundry`** (legacy: **`Install wave framework`** / **`Install wave context`**) may be accepted as a convenience alias, but it is not a new primary public command:

- route it to **`Init Wavefoundry`** when the repository has not yet been seeded into any wave-context state
- route it to **`Upgrade Wavefoundry`** when the repository already contains legacy project-context artifacts or an installed Wave Framework layer
- prefer **`Init Wavefoundry`** / **`Upgrade Wavefoundry`** in durable prompt surfaces, docs, and handoffs (legacy **`Init wave framework`** / **`Upgrade wave framework`** and **context** phrases remain valid)

## Framework Identity

Wavefoundry is a spec-driven development framework: a spec plans one change, and a wave bundles changes, reviews them and closes them. Spec-driven development is the method; waves, typed review evidence and lifecycle gates are what Wavefoundry adds to it. The vocabulary (spec, change, wave, behavior contract) is defined once in `seeds/001-framework-lifecycle-overview.md` **Core Concepts**.

The Wave Framework replaces the older project-context framework model with a wave-native operating model:

- **WAVE** stands for **Workflow, Agents, Verification, Engineering**.
- **WAVE** is the project's docs-first engineering system for organizing workflow, coordinating agent roles, enforcing verification, and guiding delivery through canonical project context.
- Tagline: **Docs-first engineering for agent-driven software delivery.**
- `wave-0` is the project's first installed Wave Framework layer in the repository, whether it comes from fresh init or from legacy project-context migration

- **waves are the primary delivery unit** — each wave is a bounded, reviewable container for one or more changes that are planned, implemented, reviewed, and committed together
- changes with stable `Spec ID` anchors are admitted into a wave; the wave is the umbrella, not the change
- individual changes do not ship independently — everything is delivered through a wave
- `wave-0` designates the first active wave layer; the reserved `00000` prefix is used only for the legacy baseline wave created during init
- journals capture role- and persona-specific learning over time
- user/operator personas are synthesized from evidence in the repository
- output contracts replace rigid human-oriented templates

## Design Principles

- **Seeded, not mirrored:** generate a repo-local prompt system derived from this pack and current evidence from the repository
- **Waves over flat concurrency:** do not fan work out until shared assumptions and interfaces are stable enough for a wave
- **Contracts over templates:** require semantic completeness and stable anchors, not shallow uniform formatting
- **Agent-first artifacts:** optimize artifacts for downstream agent continuation, review, challenge, and retrieval
- **No artificial output limits:** agents should not compress useful reasoning, caveats, dependencies, or handoff detail just to fit a fixed format
- **No artificial list limits:** tasks, requirements, guardrails, and review points should include every useful and important item for the current context rather than being trimmed to a neat fixed count
- **Preserve growth:** upgrades should preserve repo-grown personas, journals, and prompt behavior when they remain supported by evidence from the repository
- **Prefer additive migration:** migration and upgrade flows should backfill and reconcile before deleting or retiring legacy artifacts

## Numbering Policy

The Wave Framework reserves the `000` slot for a future top-of-folder insertion and then uses zero-padded insertion-friendly numbering so the highest-level shared overviews stay visible before the prompt pack itself.

Overview docs use the first reserved block:

- `001-009`: shared framework overview docs and subsystem explainer docs

Prompt files then continue with zero-padded insertion-friendly numbering:

- `010-090`: bootstrap, discovery, and generation
- `100-149`: prompt surface generation, memory bootstrap, and reindex
- `150-169`: update and upgrade flows
- `170-199`: feature lifecycle
- `200-249`: wave, journal, and migration helpers

This leaves room to insert prompts later without renumbering the whole pack.

## Prompt Map

- `010-install-wavefoundry.prompt.md` — end-to-end first-time initialization
- `020-run-contract.prompt.md` — execution contract and precedence rules for all later prompts
- `030-inventory-and-map.prompt.md` — evidence from the repository and archetype discovery
- `031-tech-stack-detection-catalog.md` — reference appendix: detection catalog consumed by `030` task 6 (stack, toolchain, CI/CD, framework, and testing-tool detection) and task 7 (design-surface detection); not a standalone prompt — loaded only when `030` needs the exhaustive catalog for disambiguation
- `040-docs-structure-bootstrap.prompt.md` — docs, generated artifacts, and lifecycle folder structure
- `050-agent-entry-surface-bootstrap.prompt.md` — `AGENTS.md`, thin pointers, and native role surfaces
- `060-domain-boundaries.prompt.md` — architecture, boundaries, shared hotspots, and safe wave partitions
- `070-quality-and-debt.prompt.md` — quality, reliability, security, performance, and debt posture
- `080-mechanical-enforcement.prompt.md` — docs gate, wrappers, CI hooks, and tracking rules
- `090-doc-gardening-harness.prompt.md` — canonical gardener/lint harness behavior
- `100-project-prompt-surface-bootstrap.prompt.md` — generate the repo-local prompt surface
- `110-wave-memory-bootstrap.prompt.md` — wave artifacts, wave status rules, and handoff contracts
- `120-project-persona-synthesis.prompt.md` — evidence-driven project-specific SME persona generation
- `140-reindex-ongoing.prompt.md` — ongoing drift detection across docs, prompts, personas, and memory
- `150-refresh-wavefoundry.prompt.md` — internal targeted/full refresh helper
- `160-upgrade-wavefoundry.prompt.md` — public upgrade and legacy-to-Wavefoundry migration entrypoint
- `170-plan-spec.prompt.md` — wave-aware change planning
- `175-review-plan.prompt.md` — optional plan review and unresolved-branch stress-test helper
- `171-plan-initiative.prompt.md` — Plan arc: optional outcome records and continuation across linked waves (stable seed filename)
- `179-envision-project.prompt.md` — grounded product vision, technical and nontechnical roadmap, and proportionate independent advisory reviews
- `180-implement-spec.prompt.md` — wave execution and coordination
- `190-close-wave.prompt.md` — wave closure, promotion, and archival, plus Close spec
- `200-wave-reconciliation.prompt.md` — internal helper for starting, updating, and completing waves
- `210-migrate-journals.prompt.md` — one-time retirement of remaining journal files into typed memory records (upgrade-only)
- `220-legacy-framework-migration.prompt.md` — internal helper for migrating from legacy non-wave context footprints
- `230-author-spec.prompt.md` — behavior contract authoring and refresh helper
- `250-migrate-existing-wave-project.prompt.md` — explicit migration from legacy vendored framework layout to Wavefoundry layout

## Cross-Prompt Citations (`seed-NNN` short-name convention)

When one seed prompt cites another, prefer the short-name alias `seed-NNN` (e.g. `seed-050`, `seed-160`) over the full filename. The mapping is 1-to-1 with the `Prompt Map` above: `seed-030` means `030-inventory-and-map.prompt.md`, `seed-100` means `100-project-prompt-surface-bootstrap.prompt.md`, and so on. The convention also resolves reference appendices in the pack that share the `NNN-<slug>` naming (e.g. `seed-031` → `031-tech-stack-detection-catalog.md`); the `Prompt Map` entry is the authoritative filename resolver regardless of whether the target is a prompt or an appendix.

Rules:

- Filenames themselves do **not** change — `seed-NNN` is citation shorthand only. The `Prompt Map` remains the authoritative filename resolver and must continue to carry every prompt's full `NNN-<slug>.prompt.md` name.
- Use `seed-NNN` only for citations to files within this shared framework source (`framework/seeds/`). Repo-local artifacts (`docs/prompts/<name>.md`, `docs/agents/<role>.md`, `docs/waves/<wave-id>/wave.md`, etc.) keep their full paths -- `seed-NNN` is not a generic alias system.
- Top-of-file headings (`# 030 - Inventory And Map`) and `## Prompt Map` entries keep their long forms; only inline citations in prose use the short form.
- Downstream repos inherit the convention on their next **`Upgrade Wavefoundry`** (legacy: **`Upgrade wave framework`** / **`Upgrade wave context`**) run; nothing in an already-seeded repo breaks because long-form filenames continue to resolve.

## Numbered Overview Docs

- `001-framework-lifecycle-overview.md` — primary conceptual overview of the Wave Framework lifecycle and operating model
- `002-wave-framework-seeding-overview.md` — init, upgrade, migration, and seeded-output mechanics
- `003-prompt-numbering-philosophy.md` — numbering ranges, insertion strategy, and how to place new shared docs vs prompts
- `004-wave-memory-overview.md` — shared model for wave state, handoffs, carry-forward, and durable workflow memory
- `005-persona-system-overview.md` — how project-specific personas are synthesized and used alongside generic roles
- `007-review-system-overview.md` — shared review lanes, gates, and how repo-local policies specialize them
- `008-framework-map.md` — maintainer-facing map of package layers, prompt tiers, repo-local outputs, and shared-to-local boundaries
- `009-framework-maintenance-contract.md` — completeness criteria, repo-generation contract, golden-path examples, and prompt-to-doc maintenance rules

## Seeding Overview

For the canonical package-local explanation of how the framework operates from feature planning through wave closure, see `framework/seeds/001-framework-lifecycle-overview.md`.

For the canonical package-local explanation of how seeding works, how init differs from upgrade, what `wave-0` means, and what gets generated into a project's repository, see `framework/seeds/002-wave-framework-seeding-overview.md`.

For the maintainer-facing package structure and hardening contracts, see `framework/seeds/008-framework-map.md` and `framework/seeds/009-framework-maintenance-contract.md`.

Memory maintenance uses `framework/seeds/240-memory-review.prompt.md`. Fresh setup and
every upgrade deploy its missing-only project prompt from
`framework/install/lifecycle-prompts/memory-review.prompt.md`; upgrades may recommend the
shortcut after a memory brief, but never run curation or purge automatically.

Those overview docs also define the requirement for seeded repo-local orientation docs such as `docs/references/project-overview.md` and a repo-specific lifecycle companion at `docs/contributing/lifecycle-overview.md`, which should explain the local workflow, reviewer roles, synthesized personas, and artifact paths.

## Minimal Required Repo-Local Outputs

After planting this pack into another project's repository and running init or upgrade, the target should have:

- a canonical `docs/` knowledge layer
- a repo-local orientation overview at `docs/references/project-overview.md`
- a repo-local prompt surface under `docs/prompts/`
- supporting agent-oriented prompt bodies under `docs/prompts/agents/` when the seeded project keeps checked-in planning/context prompt bodies
- `docs/workflow-config.json` with wave, memory, persona, and prompt-generation settings
- refreshable artifacts in topical homes such as `docs/prompts/prompt-surface-manifest.json`, `docs/waves/`, typed memory records under `docs/agents/memory/`, and `docs/agents/session-handoff.md`
- `docs/agents/personas/`
- root agent entry files and thin platform-native pointers when enabled
- the cross-OS `wf` dispatcher shim pair (`.wavefoundry/bin/wf` + `wf.cmd`) backing `wf docs-lint` and `wf docs-gardener` (no repo-root shims in this repository)

Seeded docs should live in the topical folder that matches their role under `docs/`, including refreshable artifacts. Make regeneration expectations explicit in the topical artifact docs and surrounding canonical docs instead of routing checked-in outputs through `docs/generated/`.

The more explicit create/refresh/preserve rules, final review checklist, and golden-path examples live in `framework/seeds/009-framework-maintenance-contract.md`.

## Suggested Workflow Config Anchors

When this pack initializes or upgrades another project, the generated `docs/workflow-config.json` should explicitly include sections for:

- `wave_implement`
- `wave_review`
- `agent_memory`
- `project_persona_generation`
- `prompt_generation`
- `factor_review_policy`
- `persona_review_policy`

Suggested `wave_implement` anchors:

- whether waves are required for non-trivial work
- wave root path
- wave activation and closure requirements
- whether readiness review is required before implementation and rerun before closure
- contract freeze policy before parallelism

Suggested `wave_review` anchors:

- whether Wave Council review is enabled
- delivery review mode (`universal`, `targeted`, or `disabled` as valid for the enabled state)
- project-specific fixed-seat or rotating-seat overrides
- transition policy between readiness and delivery evidence

Suggested `agent_memory` anchors:

- typed memory-record root (`docs/agents/memory/`)
- candidate validation and promotion behavior
- consolidation behavior
- entry schema version
- retention and cleanup policy
- sensitivity and access expectations

Suggested `project_persona_generation` anchors:

- enablement
- persona root path
- evidence sources
- maximum persona count
- retirement policy

Suggested `factor_review_policy` anchors:

- which factors are `applicable`, `partial`, or `not-applicable` for this project (sourced from `docs/repo-profile.json` under `factor_review`)
- whether factor-review findings are advisory or gating for this project
- whether factor-specific review uses native subagents (`.claude/agents/factor-<nn>-<name>.md`) or falls back to review lanes
- when factor-review agents should activate for a wave

Suggested `persona_review_policy` anchors:

- whether persona review is required when selected by readiness evaluation or is advisory only
- which change types should invoke persona agents (behavior contract changes, UX-affecting changes, acceptance criteria)
- persona root path
- whether persona findings are gating or advisory

Suggested `prompt_generation` anchors:

- public prompt root
- prompt-surface manifest path
- upgrade merge behavior
- whether repo-grown adaptations should be preserved
- output-contract schema or generation version

## Suggested Prompt Manifest Anchors

`docs/prompts/prompt-surface-manifest.json` should make prompt regeneration and upgrades auditable. It should normally include:

- schema version
- seed framework source
- seed framework revision or generation marker
- generated-at timestamp
- public prompt files
- enabled internal features
- generated personas
- memory root
- wave root
- upgrade merge notes

## Output Contract Philosophy

The framework should enforce required semantics and stable anchors, but it should not force shallow or overly rigid templates.

Artifacts should be:

- richly detailed when needed
- compact when the work is simple
- easy for other agents to continue
- explicit about uncertainty, dependencies, and handoffs

Every major artifact should have stable anchors such as:

- identity (`Spec ID`, `wave-id`, persona name, etc.)
- status
- scope
- dependencies
- evidence refs
- next actions or handoffs

Everything beyond that should be allowed to expand naturally based on the work.
Lists of tasks, guardrails, required semantics, and review checks should be treated as minimum anchors and illustrative categories, not as a ceiling on how much detail or how many items an agent may include when the work warrants more.

Output contracts should also be version-aware enough that later prompts and tooling can detect missing anchors or stale semantics and report clear diagnostics.

## Wave Model

Waves are execution and knowledge-transfer phases, not merely concurrency buckets.

### Canonical Wave Goals

A wave artifact exists to preserve the minimum durable truth needed for multi-agent execution and continuation:

- **Operational truth:** what work is in scope for this wave, what state it is in, and what outputs are expected or already produced.
- **Coordination truth:** who is coordinating, which participants and lanes are active, how work is allocated, and which dependencies or checkpoints gate progress.
- **Assumption truth:** which assumptions and interfaces are frozen, tentative, confirmed, or invalidated, and which changes or tasks they affect.
- **Disposition truth:** which changes or tasks completed, blocked, deferred, moved, retried, or were superseded, and why.
- **Carry-forward truth:** what remains part of the same `Spec ID`, what must move into the next wave, and what conditions make the next wave ready or not ready.
- **Handoff truth:** enough state, rationale, findings, and review status that another agent can continue or challenge the wave without reconstructing missing context from scratch.

These goals define the contract for wave artifacts and reconciliation helpers. Section layouts may vary, but these truths must remain recoverable.

- a wave can contain one small fix or many compatible feature slices
- a wave can contain multiple workstreams when their assumptions are compatible
- only one wave should normally be active per `change-id` at a time
- the wave coordinator owns execution order, agent allocation, review checkpoints, and wave completion
- small waves and large waves should use the same scalable artifact model: the `## Changes` section can stay compact for a one-line fix or the specs can expand into nested workstreams for a large feature bundle
- waves should make partial failure, retries, deferred changes, and moved changes explicit so downstream agents can tell what actually completed

### Wave Orchestration Contract

Wave collaboration should be explicit enough that multiple agents can run the same wave consistently rather than improvising different coordination models.

Each active wave should make the following orchestration concerns explicit:

- **Coordinator:** the role or owner that admits work into the wave, allocates work, enforces dependencies, and declares the wave complete
- **Roster:** which generic roles and project personas are participating, and whether they are implementing, reviewing, challenging, or approving
- **Allocation:** which changes, tasks, or workstreams belong to which participant and what dependencies must clear before they start
- **Synchronization:** when participants report findings, blockers, invalidated assumptions, and outputs back to the coordinator
- **Escalation:** what conditions force replanning, reassignment, added review, or wave supersession
- **Closure:** what must be true for the wave to close and what happens to incomplete, deferred, moved, or retried work

The intended lifecycle for an active wave is:

- **Admission** — choose the work that belongs in the wave and verify assumptions, dependencies, and entry criteria
- **Allocation** — assign changes, tasks, and review lanes to agents and personas
- **Execution** — run the admitted work while preserving explicit status, blockers, and assumptions
- **Reconciliation** — consolidate outputs, record invalidated assumptions, and decide whether the wave should continue, split, or close
- **Closure** — mark the disposition of all wave changes, produce the next-wave handoff, and update journals and promotion candidates

### Implement Loop Execution Model

The coordinator's execution loop during the implement phase follows a ReAct-derived model — explicit Reasoning, Action, and Observation at every lane boundary. Key properties:

- **Thought before action:** the coordinator records a `Thought:` entry in the Progress Log before each lane invocation, stating why this action now.
- **Wave plan:** before the first edit, the coordinator produces an ordered lane sequence with scoped inputs per serialization unit; deviations are named events, not silent reorderings.
- **Parallel lane merge:** implementation and computational-verification lanes with no shared dependencies run concurrently; routine inferential reviewer lanes run later in the distinct `Review wave` phase.
- **Finding classification (CRITIC):** after an exceptional named checkpoint or the delivery review, findings are evaluated against the spec's acceptance criteria before a loop level is chosen — "reviewer clean" alone is not the exit condition.
- **Root cause capture (Reflexion):** after a blocking finding, the coordinator records a `Reflect:` entry identifying the pattern and updating remaining tasks proactively.
- **Three loop levels:** Level 1 (micro — internal to implementer, no log entry), Level 2 (exceptional focused independent checkpoint — re-check the affected boundary, no re-Prepare), Level 3 (wave lifecycle — scope or plan invalidation, stop and re-Prepare or re-plan). Finding type — not severity — determines the level.

See `001-framework-lifecycle-overview.md` section 3a for the full loop model, finding classification table, and escalation reference.

### Wave Artifact Contract

Wave artifacts should be machine-usable without becoming rigid fill-in-the-blank templates. The goal is to preserve stable anchors and relationship semantics so other agents can read, continue, challenge, and reconcile the wave reliably.

Each wave artifact must expose stable identifiers and state anchors sufficient to recover operational, coordination, assumption, disposition, and handoff truth, such as:

- `Spec ID`
- `wave-id`
- `Status`
- `Coordinator`
- `Objective`
- `Participants`
- `Changes`
- `Dependencies`
- `Assumptions`
- `Review Checkpoints`
- `Journal Refs`
- `Next-Wave Handoff`

For machine usability, each wave should make these relationships explicit when they exist:

- which participants own or review which changes or tasks
- which changes depend on which other changes
- which assumptions are frozen, tentative, invalidated, or newly discovered
- which review checkpoints gate progress or closure
- which incomplete changes or tasks were deferred, moved, retried, blocked, or superseded

Changes should support variable depth while preserving stable anchors. A change may be atomic or composite, and optional tasks/subtasks may be tracked inside the spec when finer execution state is useful. A normal wave record should expose:

- `Spec ID`
- `Spec Status`
- optional `Previous Spec Status`
- title or scope
- owner
- dependencies
- expected outputs
- review requirements
- blockers or risks
- child tasks, subtasks, or workstreams when the change is composite

Wave artifacts should also preserve time-sequenced operational state when useful, for example:

- coordinator decisions
- new findings
- invalidated assumptions
- review outcomes
- state transitions for changes or tasks

This does not require a rigid event log template, but it does require enough explicit state that another agent can reconstruct what happened and why the wave is in its current condition.

### Change Carry-Forward Policy

Waves are operational containers. Changes are the durable units of scope and intent tracked inside waves.

- a wave may contain one or more changes
- a change may appear in more than one wave
- a wave should close even when some change work remains incomplete, as long as the disposition of that remaining work is explicit

Default policy:

- when a change is not finished at wave closure, keep the same `Spec ID` and carry its unfinished work into a later wave
- move, defer, retry, or rescope the unfinished change work explicitly rather than inventing a new change identifier by default

Split a change into a new change only when:

- the remaining work has become materially different in purpose or scope
- the unfinished work now needs separate planning, review, or decision treatment
- the original change is effectively complete and the remainder is follow-on work rather than continuation
- keeping the same `Spec ID` would hide a real shift in intent, risk, or accountability

## Persona Model

Persona agents represent the **users, operators, administrators, and deployers** of the software system being built — not the agents who build it. They are invoked to give the user perspective during behavior contract authoring, design review, and acceptance.

- personas are distinct from agent roles: roles build the software; personas speak as the people who use or operate it
- persona creation should be evidence-driven; do not invent personas for style or symmetry
- ground each persona in usage patterns, behavior contracts, and user-facing failure modes found in the project (from evidence in the repository)
- when evidence is sparse, ask the user who operates or uses the system before generating persona docs
- persona count should stay justified by evidence; start small and expand only when a meaningfully distinct usage pattern requires it
- personas participate in behavior contract authoring, design review, edge-case analysis, and acceptance — not in implementation or coordination

Factor-review agents are a separate concern from user personas. See the `## Factor Review Model` section below.

## Factor Review Model

Factor review agents are specialized AI reviewer subagents that evaluate a wave's changes against one specific operational concern. They complement — not replace — the generic `architecture-reviewer`, `security-reviewer`, and `performance-reviewer` roles.

The canonical reference is the 15-factor model: the original Twelve-Factor App methodology plus three IBM extensions. Factor review is not limited to cloud-native services — individual factors apply whenever the project evidence supports them.

**Threshold for creating a factor-review agent:** a factor warrants a dedicated subagent when it introduces at least 2–3 concrete review questions that the generic reviewer roles would not naturally ask. If a factor overlaps entirely with an existing reviewer's scope, skip it.

**Implementation:** generate a `.claude/agents/factor-<nn>-<name>.md` file for each applicable factor (zero-padded number keeps directory listings sorted). Each agent file should describe: what this factor means, what evidence in this project makes it relevant, what questions it asks when reviewing a wave, and whether its findings are gating or advisory for this project.

### The 15 Factors and Applicability Signals

| # | Factor | Create a review agent when |
|---|---|---|
| 01 | **Codebase** | Project has multiple deploy targets, environment-per-branch patterns, or a monorepo with shared app code |
| 02 | **Dependencies** | Project uses a package manager with declared dependencies and isolation requirements |
| 03 | **Config** | Project reads configuration values that differ by environment, user, or deployment context |
| 04 | **Backing services** | Project connects to external services — databases, caches, IoT bridges, APIs, message brokers — as attached resources |
| 05 | **Build / release / run** | Project has a formal build pipeline, distributable artifact, or CI/CD with strictly separated build and run stages |
| 06 | **Processes** | Project is designed to run as stateless processes with explicit scaling or worker-pool requirements |
| 07 | **Port binding** | Project binds to a network port or exposes an HTTP, gRPC, or WebSocket interface |
| 08 | **Concurrency** | Project is designed to scale by adding concurrent instances or workers |
| 09 | **Disposability** | Project runs as a daemon, service, or long-running process with graceful startup and shutdown requirements |
| 10 | **Dev / prod parity** | Project has meaningfully distinct development, staging, and production environments |
| 11 | **Logs** | Project has structured logging, event-stream observability, or operational output contracts |
| 12 | **Admin processes** | Project has CLI tools, one-off operational commands, or management scripts run alongside the main process |
| 13 | **API first** *(IBM)* | Project exposes an API as a first-class integration contract consumed by other systems or services |
| 14 | **Telemetry** *(IBM)* | Project has monitoring, alerting, distributed tracing, or operational dashboard requirements |
| 15 | **Auth and security** *(IBM)* | Project has authentication, authorization, multi-user access control, or externally-facing trust boundaries |

**When to skip a factor:** if the project provides no concrete evidence for the applicability signal, record the factor as `not-applicable` with a one-line rationale in `docs/repo-profile.json` under `factor_review`. Do not generate an agent file for skipped factors. Re-evaluate skipped factors during **`Upgrade Wavefoundry`** (legacy: **`Upgrade wave framework`** / **`Upgrade wave context`**) when project scope changes.

**Relation to generic reviewers:** factor agents are narrow specialists. They ask factor-specific questions that the general reviewer pool would otherwise miss. When a factor overlaps closely with an existing reviewer (e.g., factor 15 auth/security overlaps with `security-reviewer`), keep both but define non-overlapping scope in each agent's instructions.

## Journal Model

Journals are structured episodic memory for roles and personas.

- journals are advisory, not source of truth
- repeated, validated lessons can be promoted
- journals should stay bounded over time through distillation, archival, and retention policy rather than unbounded accumulation
- promotion targets include repo-local workflow memory, prompt docs, persona docs, or canonical docs

## Migration Model

Older non-wave context footprints should be treated as legacy source material during migration.

- `160-upgrade-wavefoundry.prompt.md` should be able to initialize missing wave-context artifacts in repos that already use the legacy framework
- `220-legacy-framework-migration.prompt.md` defines the migration helper behavior
- delete the legacy framework only after the migration path is validated

## Secret scanner compatibility

Wavefoundry implements its offline secret scanner in Python. It ships no upstream
scanner executable and does not wait for an upstream final release. The pinned
rule/asset origins and applicable notices live in [scan/NOTICE.md](scan/NOTICE.md).
Keep that provenance with redistributed rules and assets.

An upgrade checks project rules against the incoming scanner before publishing
on supported updated-runner paths. Existing runners do not acquire that check
retroactively: use the updated runner or review compatibility before adoption.
Do not silently discard unsupported fields or translate CEL expressions as Expr.
`secretGroup` and `withinLines` from older rule schemas are not accepted by the
current profile; reconsider capture extraction and component proximity against
its supported schema, then test positive and negative examples. CEL `filter`
expressions need an explicit semantic rewrite and tests. Project-wide `filter`
or `prefilter` overrides are unsupported; use supported per-rule filters or
project allowlists only where they preserve the intended policy. A project file
without a profile inherits the incoming framework profile. Omitted project rules
and supported allowlist-only files remain valid.

Rule, profile or asset changes can force a full rescan and produce new findings.
Matching prior dispositions remain; classify new findings individually. Do not
exempt review evidence or disable generic detectors merely to reduce the count.
Processing failures are incomplete coverage, distinct from intentional exclusions;
they cannot establish a clean scan or satisfy the close coverage gate. Retry after
addressing the reported limit or cause. A documented exclusion changes coverage,
not the safety of the excluded content.

### Synthetic fixtures and other scanners

Source-only scanner fixtures contain synthetic credential-shaped data to test
positive detection. They are excluded from distribution packages. Rule files
represent example-value allowlists as equivalent regex patterns rather than
contiguous credential-shaped literals; the rules themselves remain packaged.
This removes literal patterns from current source; fewer alerts in other tools
remain unverified. Earlier commits still contain the original examples, so a
history scan may still report them. Classify those findings through the scanner
owner; this change does not rewrite Git history.

For a scanner that actually invokes Gitleaks, use its report's exact `Fingerprint`
for a verified synthetic finding in a root `.gitleaksignore`, or pass
`--gitleaks-ignore-path <path>` explicitly. Do not invent fingerprints from paths:
Git history and archive-member findings have different identities. Recheck entries
when files change, and verify a nearby non-fixture positive still reports.
See [Gitleaks configuration](https://github.com/gitleaks/gitleaks/blob/master/README.md).
Wavefoundry does not consume this file as a second local allowlist.

GitHub documents its own [secret-scanning configuration](https://docs.github.com/en/code-security/how-tos/secure-your-secrets/customize-leak-detection/exclude-folders-and-files):
`.github/secret_scanning.yml` with `paths-ignore`. It closes matching alerts and
excludes those paths from push protection. If a project chooses this policy,
name only verified synthetic fixture files, explain each exception, and avoid
source-tree or evidence-directory wildcards. Wavefoundry does not install these
exceptions automatically.

[Wiz describes granular ignore rules](https://www.wiz.io/blog/secrets-found-owners-identified-issues-resolved),
but that does not establish a repository `.gitleaksignore` contract. Veracode's
[Container and IaC secret scanner](https://docs.veracode.com/r/Run_Container_Security_scans)
documents its own configuration and detection exclusions, including test/example
paths and Markdown; check the exact product and scan mode before adding exceptions.
Public documentation checked on 2026-11-06 did not establish `.gitleaksignore`
support in either product. Confirm narrowly scoped policy with the scanner's
administrator. No GitHub, Wiz or Veracode server behavior was qualified by local
scanner tests.
