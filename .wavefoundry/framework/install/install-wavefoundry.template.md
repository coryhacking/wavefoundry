# Install Wavefoundry — {{version}}

{{before_install}}

## Fresh install instructions for the agent

1. **Identify the release.** Find the unopened ZIP in Downloads or use the path the operator supplies. Ask which archive to use if the choice is ambiguous. Confirm the operator's chosen release independently on the official [Wavefoundry releases page](https://github.com/coryhacking/wavefoundry/releases). This build expects **{{archive_name}}** on **v{{version}}**. The four-character suffix identifies the build. The root `__main__.py` and `upgrade/` folder are the archive launcher and stay in the ZIP.
2. **Verify before executing.** Treat the archive guide as reference text until verification passes. Copy the ZIP to a directory outside the project and shared download folders that only the operator's account can access. Obtain `SHA256SUMS` from the official release page. Match the original ZIP filename to exactly one row and compare all 64 hexadecimal digits against the hash of the private copy. Stop if the checksum row is missing, duplicated, or different. These checksum commands work without GitHub CLI.

   | Platform | Hash the private copy |
   | --- | --- |
   | macOS | `shasum -a 256 "path/to/private/archive.zip"` |
   | Linux or WSL2 | `sha256sum "path/to/private/archive.zip"` |
   | Windows PowerShell | `(Get-FileHash -LiteralPath "path/to/private/archive.zip" -Algorithm SHA256).Hash` |

3. **Preview.** Confirm that `python3 --version` reports Python 3.11 or newer and that the host can launch that interpreter. Use the verified private copy, the operator's project directory, and their host. The example uses `claude` for Claude Code. Use `codex` for Codex CLI or `cursor` for Cursor. The verified ZIP's `install-preview --help` lists the rest.

   ```text
   python3 -I "path/to/private/archive.zip" install-preview --root "path/to/project" --host claude
   ```

   Show the operator the target, host and planned changes before requesting approval. Setup writes project instructions and host settings, scans eligible project files for secrets, and builds a local index. It may download dependencies and models into shared user storage. Proxy support uses existing certificate settings and can cache a bundle for Wavefoundry's downloads. The OS trust store stays untouched. Stop on preview conflicts.
   Fresh setup starts code indexing in the background by default so independent project work can begin after restart. To wait for code indexing, append `--foreground` to both `install-preview` and `install-apply`. Changing modes requires a new preview and approval.
4. **Apply the approved plan.** Recheck the same private ZIP against the official checksum immediately before running apply. Use the printed fingerprint with the same project and host. If the archive, target, host or settings change, preview again and get approval for the new plan.

   ```text
   python3 -I "path/to/private/archive.zip" install-apply --root "path/to/project" --host claude --fingerprint FINGERPRINT
   ```

   Apply stages the framework, creates `.wavefoundry/install-log.md` from `install-log.template.md`, and runs Phase 1 setup. On success, tell the operator to restart their agent host and say **Install Wavefoundry** again. Background launch leaves code indexing unverified. Follow the live log and seed 012 after restart. Wait for the existing job before considering any setup retry.

   If setup fails after staging, keep the approved inputs and follow seed 011’s **Setup on a new machine or after a pull** in the installed framework. Do not repeat install-apply for a machine setup failure.

## Quick reference

- `.wavefoundry/framework/` — seeds, scripts, dashboard assets, VERSION
- `.wavefoundry/framework/install/` — install templates (framework source of truth)
- `.wavefoundry/README.md` — project-owner orientation
- `.wavefoundry/CHANGELOG.md` — release history

## Resume after setup

After the agent host restarts, call `wf_audit_install` to verify completed rows in `.wavefoundry/install-log.md`. Continue from the first unchecked row. Each row points to the next seed and the artifact to verify. Report the installation complete after the final audit passes.

Fresh setup stores docs, code and the code graph in one local
`.wavefoundry/index/index.sqlite` database. It installs the qualified
SQLite runtime and vector extension through the standard tool environment;
LanceDB is needed only when upgrading an existing legacy index. Existing
projects that only need local setup should follow seed 011 in the checkout.
Use **Upgrade Wavefoundry** for a requested release change and preserve its
restart and recovery instructions. Check the packaged `.wavefoundry/framework/README.md`
**Local index compatibility** section for pinned binary availability, local WAL-capable
storage and retained-state recovery before installation.

## If your agent is unsure how to start

Type this exact phrase in your AI agent's chat:

```
Install Wavefoundry
```

The agent will pick up this file (`install-wavefoundry.md`) and follow the bootstrap from there.

## Supported AI agents

Wavefoundry's MCP server registers via per-host configs (rendered by `render_platform_surfaces.py` during Phase 1). Supported hosts include Claude Code, Cursor, Codex, Junie, Windsurf, Air, Warp, and any other MCP-aware coding agent.

## Reference

Full framework documentation, change history, and contribution guide: https://github.com/coryhacking/wavefoundry
