## Install

### Before you install

1. **Download Wavefoundry.** Choose a version from the [official releases](https://github.com/coryhacking/wavefoundry/releases) and download `wavefoundry-<version>.<build>.zip` under **Assets**. Leave it zipped in Downloads. For versions before 1.58.0, follow that release’s instructions.
2. **Ask your agent to install it.** Open your project in Claude Code, Codex CLI, Cursor, or another supported coding agent. Send this message.

   > Install Wavefoundry

   If the agent asks where the ZIP is, give it the file path. The agent reads `install-wavefoundry.md` inside the ZIP and verifies the download against the official release before running it. Review the project and host in the preview (`install-preview`) and approve it when you’re ready for the agent to apply it (`install-apply`).
3. **Restart and finish.** When the agent asks you to restart, relaunch it in the same project and say **Install Wavefoundry** again. The agent resumes setup and reports when the install passes its final checks. See [Host support](https://github.com/coryhacking/wavefoundry#host-support) if your host needs manual MCP registration.

## Upgrade

Already running Wavefoundry on protocol 2? Put the official release ZIP at your repo root **without extracting it** and ask your agent to verify it against the release’s `SHA256SUMS` and run the upgrade:

```
Upgrade Wavefoundry
```

The agent unpacks the zip, advances the framework, runs any required migrations and index rebuilds, and reloads the MCP server. **Review the version notes below** for anything that re-indexes or changes behavior on this upgrade.

For the optional combined ZIP on an existing 1.31.0 installation, automatic discovery cannot recognize the new filename. Stop the target dashboard and attached MCP servers, then have the agent run `python3 <combined.zip> --root <repo> --confirm-hosts-stopped` through its ordinary shell. Follow its retained continuation or restart instructions. New discovery prefers lean when both variants have the same version/build; select combined explicitly when it is needed.

**Upgrading a protocol-1 installation at 1.8.0 or later:** same package, same shortcut phrase, and
no intermediate version to stage through. The agent stops the dashboard and every attached MCP/agent
host, then runs the exact returned command through its ordinary non-MCP shell; the operator does not
copy or type that command. Restart every attached host once the package returns, then follow its
structured reconciliation, cleanup, and audit guidance. There is no special upgrade package, second
operator command, or separate bridge asset to coordinate. A source below 1.8.0 stops before any
change is made and must first be upgraded to that floor.

---
