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

Follow the shutdown instructions first. The agent runs the exact command it received in its ordinary non-MCP shell. The operator does not copy or type the command. Once it finishes, restart every attached host and resume the upgrade in the same project.

</details>

---
