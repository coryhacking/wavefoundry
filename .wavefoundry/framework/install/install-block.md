## Install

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

## Upgrade

Already running Wavefoundry on protocol 2? Verify the `.zip` against `SHA256SUMS` as above, then drop it at your repo root **without extracting it** and type this shortcut phrase to your agent:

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
