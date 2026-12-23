# Init Wavefoundry

Owner: Engineering
Status: active
Last verified: 2026-12-23

Shortcut: **`Init Wavefoundry`** | Legacy: **`Install Wavefoundry`** / **`Init wave framework`** / **`Install wave framework`** / **`Init wave context`** / **`Install wave context`**

## Purpose

Initialize a target repository with the Wave Framework operating surface. For an existing checkout on a new machine, go directly to local readiness checks below. Leave the project's install log and configuration in place.

For a fresh release archive, follow the official release’s **Before you install** steps with the verified private copy, named target, selected hosts and approved fingerprint. Keep that authorization through Phase 1 and retain the host restart before Phase 2.

## What Init Does

1. Reads the run contract (seed-020) and builds an evidence base (seed-030): `docs/repo-index.md`, `docs/repo-profile.json`.
2. Detects existing Wave Framework state. For a requested framework update in an installed project, routes to **Upgrade Wavefoundry**.
3. For greenfield repos (no prior context): skips baseline wave; proceeds directly to bootstrap.
   A fresh project keeps standing behavior contracts in `docs/architecture/contracts/`. Link the collection's index from the architecture hub. A spec for a proposed change starts in the configured plans root and moves into its wave on admission.
4. For repos with legacy corpus (pre-wave plans/specs): captures and closes a `00000 wave-zero-plans-and-specs` baseline wave before bootstrapping.
5. Bootstraps the full Wave Framework operating surface: docs structure, agent entry files, architecture docs, quality posture, prompt surface, wave artifacts, personas, and typed memory records.
5a. Generates the Backstage catalog and TechDocs baseline at the end of Phase 2 through **Refresh TechDocs** (install-log row 2.13.5, `(seed-178)`): `wf_techdocs_baseline` over MCP, or the `wf techdocs-baseline` CLI, writes the root `catalog-info.yaml`, the root `mkdocs.yml`, and `docs/index.md` missing-only, each with a one-line generated-by stamp, and only once `docs/references/project-overview.md`, `docs/ARCHITECTURE.md`, and `docs/prompts/index.md` exist (otherwise it writes nothing, names the missing targets, and exits non-zero). Existing files are preserved byte-for-byte; when the trio is mixed (some generated, some project-owned) the command prints one `techdocs-baseline: WARNING` naming the project-owned files and never claims the mixed result is a validated site. Conservative defaults (`kind: Component`, `spec.type: documentation`, `spec.lifecycle: experimental`, `spec.owner: engineering`, `backstage.io/techdocs-ref: dir:.`, a `-docs` entity name, deny-by-default `exclude_docs`) are project-owned after generation. Wavefoundry validates the modeled publication contract through its Python tools but does not render or preview the downstream site; rendering and publication are owned by the operator's chosen Backstage/CI environment. Mark row 2.13.5 `[~]` when the precondition is unmet or the operator declines TechDocs. The operator follow-up checklist (verify the owner and the catalog-unique name, rendering/publication ownership, production CI generation plus external storage, optional `repo_url`/`edit_uri` edit links, and the organization-specific files intentionally not generated) lives in `docs/prompts/refresh-techdocs.prompt.md`.
6. Removes the single-use bootstrap file `install-wavefoundry.md` from the project root once the final `wf_audit_install()` gate is the only remaining step (install-log row 2.14) — it ships at the zip root only so the agent can discover the install instructions before `.wavefoundry/` exists; afterwards it is consumed (the canonical instructions live in this doc). Delete it (`rm -f install-wavefoundry.md`), do not move it.
7. Delivers the operator summary after `wf_audit_install()` returns `complete` (row 2.15) covering what was seeded, the workflow, commands, roles, and docs gate.

## Required Outputs

See `.wavefoundry/framework/seeds/010-install-wavefoundry.prompt.md` for the complete required output list.

Phase 2 may pause after verified row 2.8 when session context is low. Leave row 2.9 unchecked and save a handoff. On return, inventory actual prompt files and `docs/prompts/prompt-surface-manifest.json` against seed-100's current public catalog and conditional rules, preserving project-authored content while reconciling missing or stale required outputs. Do not rely on a fixed prompt count. Once required prompt and role sources exist, call `wf_sync_surfaces(mode='run')` over MCP; use `wf render-surfaces` from CLI when MCP is unavailable. Check that owned upgrade-policy marker regions contain rendered content; empty marker pairs do not satisfy row 2.9, and hand-copying `UPGRADE_POLICY_BLOCK` is not the repair. Only mark 2.9 complete after the real `wf_audit_install` accepts the files, manifest and rendered regions. Keep validation errors visible.

## Disposable work

Verify the managed `.gitignore` block contains `.wavefoundry/work/` through seed 050’s supported renderer, preserving unrelated rules and reporting tracked runtime files without automatically untracking them. Lifecycle mutations establish owned prefix-keyed work lazily; installation does not migrate historical evidence. Use and post-close cleanup follow seed 180’s **Disposable work**.

## Git Commits

**Operator-owned.** Agent hands off diff + suggested message. Operator commits.

## MCP / Wavefoundry Server

After installing Wave Framework, enable the local MCP server in your agent host so tools like `wf_help`, `docs_search`, `code_ask`, `wf_audit`, and `index_health` are available.

**Supported operator environments:** macOS, Linux, Windows via WSL2 and native Windows. Native-Windows standard-user diagnosis/repair and fresh-host launch remain pending real-host qualification for this change; see `docs/references/native-windows-support.md`.

**Wavefoundry tooling Python runtime:** this policy applies to Wavefoundry’s CLI, MCP server and indexing tools. It does not change the host project’s application language or runtime requirements (for example, Java and its JDK). Python 3.14 is recommended. Python 3.11 to 3.13 remain supported and receive security fixes only; python.org publishes no installers for those fixes, so a copy installed from python.org stops receiving them, while package-manager builds may continue. The minimum is still 3.11, and no removal release is scheduled. Dependencies must support the selected interpreter; this recommendation does not qualify every future Python release. Follow `.wavefoundry/framework/README.md` **Python runtime advisory and transition** when deliberately changing interpreters: select PATH `python3` for setup and the restarted host, stop shared-environment consumers or propagate an isolated `WAVEFOUNDRY_TOOL_VENV`, and retain existing recovery ownership. The advisory never performs that transition automatically.

On Windows, use [Choose Python on Windows](../../.wavefoundry/framework/README.md#choose-python-on-windows) to compare installed interpreters, keep a supported version or verify a permitted switch across all four callers. Native confirmation is pending.

**Python requirement:** Python 3.11 or later must be resolvable as `python3` on PATH for a directly spawned agent host. Wavefoundry does not modify Python or PATH. On native Windows, run `powershell -NoProfile -File ".\.wavefoundry\framework\scripts\diagnose_python.ps1"` from the repository root before setup, including an already-seeded checkout newly opened on this machine. The script needs neither Python nor MCP and reports the failed stage, observed command/path/version/error or timeout, and next action. If policy blocks it, use the manual probes and IT handoff in `docs/references/native-windows-support.md`; do not bypass policy. A working `python.exe` is diagnostic evidence, not an MCP alternative. Prefer an approved existing `python3` entry or permitted user PATH repair; do not assume elevation, Store access, Developer Mode or that an installer creates `python3`. A shell alias or cmd shim does not establish raw-spawn host readiness. A successful `python3 --version` at the supported version permits initial setup. `wf setup` creates the shared tool environment at `~/.wavefoundry/venv` (or `$WAVEFOUNDRY_TOOL_VENV`), installs dependencies, then verifies `server.py --dry-run` before index setup. After setup, restart the agent host and verify MCP initialization. For an existing checkout with a provisioned environment, verify `python3 .wavefoundry/framework/scripts/server.py --dry-run` after the interpreter repair; if the environment is missing, follow setup-readiness guidance. Do not reseed or rebuild solely to diagnose a local interpreter gap.

**Versioning:** Wavefoundry uses `MAJOR.MINOR.PATCH` semver internally. Distribution zips use `wavefoundry-MAJOR.MINOR.PATCH.<build>.zip` and land in `~/.wavefoundry/dist/` after packaging.

**Check first when unsure:** `wf setup --check` (optionally `--root PATH --json`)
reports `ready` (exit 0), `action_required` (exit 1), or `indeterminate` (exit 2).
Follow the reported action: plain setup for local preparation, a host restart for
stale loaded code, or the retained owning command for pending recovery. Do not
substitute setup for a pending upgrade continuation. The check installs nothing,
downloads no models and does not repair or rebuild indexes. It is read-only for
application data; SQLite may create or update normal WAL/SHM coordination files.
It is a bounded readiness check, not a complete integrity, freshness or search-quality audit.

**Step 1 — Make the installed checkout ready:**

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

Setup provisions dependencies and surfaces, updates compatible indexes, and
reconciles supported obsolete storage without selecting a ZIP. Pending
archive-owned recovery stays with its original upgrade continuation. For a
setup storage handoff, save the exact command, stop the repository's old hosts,
and continue in an external terminal with explicit host confirmation. Never
purge local stores or recovery files to bypass a refusal.

Setup and upgrade synchronize one advisory inventory pass and report distinct closed waves without memory plus candidates awaiting validation. Reporting reads those rows without a second inventory walk; it has no fixed time or byte bound. Inventory or memory-state errors report unavailable by exception type and never pause installation or index publication. Run **Review memories** (`memory_backfill(mode="create")`, then `memory_validate`) when you choose to curate history; ordinary incremental indexing refreshes candidates and judgments.

After setup, MCP host configs should launch the PATH `python3` command on Wavefoundry's `server.py`. Do not point MCP config at `.wavefoundry/venv/Scripts/python.exe`, `.wavefoundry/venv/bin/python`, or another project-local venv interpreter as a workaround for a missing or too-old `python3`; fix `python3 --version` first. The server activates the shared tool environment itself.

`wf setup` smoke-tests the same launch shape the host will use: `python3 .wavefoundry/framework/scripts/server.py --dry-run`. If that fails, fix the reported Python/PATH/dependency issue before restarting the host.

**Step 2 — Register the server in your host:**

| Host | Registration surface | What to do |
|------|----------------------|------------|
| **Claude Code** | `.mcp.json` (auto-generated) | Run `render_platform_surfaces --platform claude`. Open the project - Claude Code discovers `.mcp.json` automatically. |
| **Cursor** | `.cursor/mcp.json` (auto-generated) | Run `render_platform_surfaces --platform cursor`. Enable under **Cursor -> Settings -> MCP** if not auto-loaded. |
| **Junie** | `.junie/mcp/mcp.json` (auto-generated) | Run `render_platform_surfaces --platform junie`. Junie discovers this on project open. |
| **GitHub Copilot** | VS Code MCP settings | Open **VS Code -> Settings -> MCP servers** (or workspace `.vscode/mcp.json` if your VS Code version supports it) and add the stdio entry below. No auto-generated file in this release; VS Code MCP workspace support is still stabilising. |
| **Codex** | `.codex/config.toml` (committed) | Project-local `.codex/config.toml` is committed to the repo. Codex loads the `wavefoundry` MCP server automatically for trusted projects. Trust the project when Codex prompts on first clone. |
| **Antigravity** | `.agents/mcp_config.json` (auto-generated) | Run `render_platform_surfaces --platform antigravity`. The `ag` CLI loads `.agents/mcp_config.json` automatically. (The app/IDE uses the global `~/.gemini/…` config — add the stdio entry below there.) Antigravity reads the project-root `AGENTS.md` natively (Tier-1), so no thin-pointer entry file is rendered. |
| **Windsurf / Air / Warp / other** | Host UI / settings | Add the stdio entry below via your host's MCP settings. Windsurf also gets auto-rendered hooks via `render_platform_surfaces --platform windsurf`; its MCP attachment is still manual. See your host's MCP documentation. |

After connecting, call `wf_server_info()` once to confirm the attached `repo_root` before you rely on any other MCP tools.

**Copy-ready stdio entry** for hosts that accept a direct MCP command block:

```json
{
  "command": "python3",
  "args": [
    "<repo>/.wavefoundry/framework/scripts/server.py",
    "--root",
    "<repo>"
  ]
}
```

The **Step 2** table above is the full per-host registration matrix; see each host's own MCP documentation for current UI paths and vendor links.

**Codex config** (`~/.codex/config.toml`):

```toml
[mcp_servers.wavefoundry]
command = "python3"
args = [
  "<repo>/.wavefoundry/framework/scripts/server.py",
  "--root",
  "<repo>"
]
cwd = "<repo>"
```

Register each additional Wavefoundry repo with its own project-local MCP config so the command points at that repo root. Do not rely on hashed Codex server labels as the routing contract. After changing MCP config or fixing Python on PATH, fully quit and reopen the host or start a fresh conversation; do not resume an old session that started before setup completed, because existing sessions may keep the toolset from the failed startup.

**Docs validation (agents):** After MCP is enabled, use **`wf_validate_docs`** and **`wf_garden_docs`** for the docs gate instead of shelling out to the dispatcher. Use the no-PATH fallback only when MCP is not attached: POSIX `./.wavefoundry/bin/wf docs-lint` / `./.wavefoundry/bin/wf docs-gardener`; native Windows `.\\.wavefoundry\\bin\\wf.cmd docs-lint` / `.\\.wavefoundry\\bin\\wf.cmd docs-gardener`.

**Optional local dashboard:** After install, the repository can expose the local dashboard surface with **`Start dashboard`**, **`Stop dashboard`**, and **`Restart dashboard`**. The start command runs:

```bash
wf dashboard --root . --open
```

**Step 3 — Restart MCP and verify the setup-owned index:**

After registration, restart the MCP server in your host so it loads the installed
framework. Use `index_health()` and `index_build_status()` to verify core search
and graph readiness. Historical curation remains an on-demand Review memories action.

The framework's seeds fold into this project docs index — there is no separate framework index to build.

See `docs/contributing/build-and-verification.md` **Update vs rebuild — decision table** for when to use `mode="update"` vs `mode="rebuild"`.

If you launched a detached background setup build, poll `index_build_status(layer?)` until it finishes before assuming that layer's search is current.

## Aliases

- **Install Wavefoundry** / **Install wave framework** / **Install wave context** — accepted; routes to init (greenfield) or the installed checkout’s readiness check (already seeded)
- **Init wave framework** / **Init wave context** — legacy alias; identical behavior

## Local index storage

Fresh setup uses `.wavefoundry/index/index.sqlite` for docs/code chunks,
vectors, FTS, indexing state, the code graph and its communities. Text is stored
once and every layer publishes in one transaction. Standard setup provisions
the pinned SQLite runtime and extension without a LanceDB runtime dependency.
An existing legacy index follows **Upgrade Wavefoundry**, including any required
host restart and retained recovery checkpoint; do not delete it to force a
fresh install.
