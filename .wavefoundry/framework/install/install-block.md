## Install

### Before you install

1. **Download the framework ZIP** from [Releases](https://github.com/coryhacking/wavefoundry/releases). Leave `wavefoundry-<version>.<build>.zip` zipped in Downloads. For offline models, also download the matching `wavefoundry-models-<set>.zip` from the same release.
2. **Open your project** in Claude Code, Codex CLI, Cursor or another supported agent and send this message.

   > Install Wavefoundry

3. **Review the preview.** Give the agent the ZIP path if needed. Have it verify each download against the release’s `SHA256SUMS` before running anything. Check the project and selected hosts in the preview (`install-preview`) before approving installation (`install-apply`).
4. **Finish setup.** If prompted, restart the agent in the same project and say **Install Wavefoundry** again. Wait for the final checks to pass. See [Host support](https://github.com/coryhacking/wavefoundry#host-support) for manual MCP registration.

## Upgrade

Download the framework ZIP for the release you want and leave it zipped in Downloads. Open the existing project and send this message to your agent.

> Upgrade Wavefoundry

Have the agent verify the ZIP against the release’s `SHA256SUMS`. Confirm the target version and review the proposed changes before approving. Follow any restart instructions and let the agent finish its checks.

<details>
<summary>If the upgrade pauses for a command</summary>

Follow the shutdown instructions first. If the agent’s ordinary non-MCP shell survives shutdown and the handoff permits it, the agent runs the exact command after the operator confirms shutdown. In that case the operator does not copy or type the command. Otherwise the operator runs it in an external terminal. Restart every attached host when instructed and resume in the same project.

</details>

<details>
<summary>If the installed runner rejects a managed shortcut row</summary>

Start with **Upgrade Wavefoundry**. Use this one-time exception only if the installed runner refuses a recognizable, framework-managed Guru or Investigate row **before it checks the incoming pack**. For example, the installed preview may reject a four-column shortcut table in `docs/prompts/index.md`. Check `wf upgrade --status` first. Stop for ambiguous ownership, unrelated failures, unknown state or a pending upgrade. Preserve the table and any checkpoint. No table edits or intermediate release are needed.

1. Obtain the target framework ZIP and the matching release’s `SHA256SUMS` separately. Use `shasum -a 256` on macOS, `sha256sum` on Linux or WSL, or `Get-FileHash -Algorithm SHA256 -LiteralPath` in PowerShell, followed by the quoted ZIP path. Before execution, compare the ZIP’s SHA-256 with the single published entry for that filename. Stop on a missing, duplicate or mismatched entry. The ZIP’s internal checks cannot establish its own identity.
2. Even for preview, stop the dashboard and every attached agent and MCP host for this project, including the invoking host. The operator must confirm shutdown. The flag does not stop hosts. The agent may run commands in its ordinary non-MCP shell only if that shell survives shutdown. Otherwise the operator runs them in an external terminal.
3. From the target repository root, use the platform’s supported `python3` and substitute the full quoted ZIP path. Preview with `python3 -I "<verified-pack.zip>" --root . --confirm-hosts-stopped --dry-run`. A preview installs nothing and requires no cleanup or post-upgrade restart. Read the verdict even if the command succeeds. Stop on any refusal.
4. After a successful preview and operator approval, confirm the same project inputs and stopped hosts. Recheck the ZIP’s SHA-256 against the approved release checksum immediately before applying. Stop if anything changed. Run `python3 -I "<verified-pack.zip>" --root . --confirm-hosts-stopped`.
5. If apply pauses or fails, preserve the original archive and follow only the exact continuation supported by the project checkpoint and retained pack identity. Never replay the ZIP over an open checkpoint or run a temporary runner. If evidence is missing or inconsistent, stop and report the blocker.
6. Finish reconciliation, index checks and cleanup as directed. Verify the target version, final audit and absence of pending work. Restart every attached host when instructed. Use **Upgrade Wavefoundry** normally next time.

</details>

---
