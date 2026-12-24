# 160 - Upgrade Wavefoundry (Shortcut)

**Primary:** **`Upgrade Wavefoundry`**. **Handoff alias:** **`Install Wavefoundry`** (when this handoff applies). **Backwards-compatible:** **`Upgrade wave framework`**, **`Upgrade wave context`**, **`Install wave framework`**, **`Install wave context`** — identical behavior; keep accepting them from operators and older docs.

Use this when you want a single command-style request such as:

- `Upgrade Wavefoundry` (legacy: `Upgrade wave framework` / `Upgrade wave context`)
- `Upgrade Wavefoundry from latest zip` / `Upgrade wave framework from latest zip` / `Upgrade wave context from latest zip` / `Upgrade the wave framework` (natural-language variants; same flow when a distribution zip is present at the repository root — see step 0)
- `Install Wavefoundry` (legacy: `Install wave framework` / `Install wave context`; migration/install alias when the repository already contains `wave-0` or wave-context artifacts)

**Standard upgrade path and first-hop retry protection:**

Use the normal MCP-first `wf_upgrade()` flow, including index update and cleanup, when MCP is attached; use the documented installed CLI fallback only when MCP is unavailable. Upgrading from an older protocol-2 runner does not require inspecting it for `_save_old_manifest_snapshot` or staging a newer runner outside the destination.

The first upgrade into 1.22.0 runs with the installed older runner, so it does not gain the new original-manifest snapshot protection merely by extracting the new files. If that first attempt is interrupted after replacing the MANIFEST, a retry may lack the original authority needed to remove retired framework files. This first-hop risk is accepted in favor of retaining the standard upgrade path. Subsequent upgrades launched with the fixed installed runner preserve the original manifest for retry-safe pruning.

When `.wavefoundry/upgrade-manifest-old.json` exists, preserve it and retry the same target pack. Do not delete it or switch targets to bypass a pending-recovery refusal; only observed successful pruning retires it. A snapshot cannot reconstruct authority already lost by an earlier unfixed attempt; do not guess retired paths in that case. Existing preflight, permission, host-quiescence, reconciliation, index, cleanup, and protocol-1 bridge requirements remain unchanged.

## If the installed runner rejects a managed shortcut row

Start with **Upgrade Wavefoundry**. Use this one-time exception only if the installed runner refuses a recognizable, framework-managed Guru or Investigate row **before it checks the incoming pack**. For example, the installed preview may reject a four-column shortcut table in `docs/prompts/index.md`. Check `wf upgrade --status` first. Stop for ambiguous ownership, unrelated failures, unknown state or a pending upgrade. Preserve the table and any checkpoint. No table edits or intermediate release are needed.

1. Obtain the target framework ZIP and the matching release’s `SHA256SUMS` separately. Use `shasum -a 256` on macOS, `sha256sum` on Linux or WSL, or `Get-FileHash -Algorithm SHA256 -LiteralPath` in PowerShell, followed by the quoted ZIP path. Before execution, compare the ZIP’s SHA-256 with the single published entry for that filename. Stop on a missing, duplicate or mismatched entry. The ZIP’s internal checks cannot establish its own identity.
2. Even for preview, stop the dashboard and every attached agent and MCP host for this project, including the invoking host. The operator must confirm shutdown. The flag does not stop hosts. The agent may run commands in its ordinary non-MCP shell only if that shell survives shutdown. Otherwise the operator runs them in an external terminal.
3. From the target repository root, use the platform’s supported `python3` and substitute the full quoted ZIP path. Preview with `python3 -I "<verified-pack.zip>" --root . --confirm-hosts-stopped --dry-run`. A preview installs nothing and requires no cleanup or post-upgrade restart. Read the verdict even if the command succeeds. Stop on any refusal.
4. After a successful preview and operator approval, confirm the same project inputs and stopped hosts. Recheck the ZIP’s SHA-256 against the approved release checksum immediately before applying. Stop if anything changed. Run `python3 -I "<verified-pack.zip>" --root . --confirm-hosts-stopped`.
5. If apply pauses or fails, preserve the original archive and follow only the exact continuation supported by the project checkpoint and retained pack identity. Never replay the ZIP over an open checkpoint or run a temporary runner. If evidence is missing or inconsistent, stop and report the blocker.
6. Finish reconciliation, index checks and cleanup as directed. Verify the target version, final audit and absence of pending work. Restart every attached host when instructed. Use **Upgrade Wavefoundry** normally next time.

## Preview limits and recovery after a render failure

Read the preview verdict and its limits. A preview can check managed rows and destinations without writing them. It cannot prove write access. If the incoming rules were not checked, report that gap. Apply rechecks current inputs. Never run unverified code to complete a preview.

Check `wf upgrade --status` or `wf_upgrade_status()` before retrying. Status never resumes work. Report the recorded phase, safe relative path and cause when available. Keep the original MANIFEST snapshot, checkpoint and verified archive. If the evidence conflicts or no continuation is available, stop and report the blocker.

Stop the dashboard and all attached hosts and obtain explicit operator confirmation before a retained render retry with `--confirm-hosts-stopped`. Even without storage migration the runner may replace code those hosts have loaded. Use only the returned platform command with its original arguments. The agent can run it only if its ordinary non-MCP shell survives shutdown. Otherwise the operator runs it in an external terminal. Respect any storage or index guard and keep setup-owned handoffs in an external terminal.

For `ContainedFileRefused`, resolve the unsafe destination without granting access or bypassing containment, even if the cause includes `EPERM`. For a genuine `EPERM` or `EACCES`, report the operation and safe path. Ask the operator to check host or sandbox access for that operation alone. For `ENOSPC`, free space before retrying.

## Windows private pack recovery

Use this route only for `upgrade_protocol_invalid: cannot freeze selected feature pack: verified private pack changed before validation` **before extraction** on Windows. The installed 1.35.0 runner stages the archive before it can install the fix. Windows can report different change times for an open handle and its path. The message alone cannot rule out replacement. We reproduced that difference on macOS. Native Windows confirmation is pending.

1. Stop the dashboard and all attached agents and MCP hosts. Preserve the log and a complete pre-upgrade backup, including hidden files and local changes. From the repository root check `.wavefoundry/framework/VERSION` for `1.35.0+py0a` and `.wavefoundry/framework/UPGRADE-PROTOCOL.json` for `upgrade_protocol_version` 2. If `.wavefoundry/upgrade-in-progress.json` or `.wavefoundry/upgrade-manifest-old.json` exists, preserve it and follow the owning recovery instructions instead. Never restore individual framework files after extraction.
2. Check `python3 --version` (3.11 or later) using the native Windows guide at `docs/references/native-windows-support.md`. Obtain the original executable `wavefoundry-1.59.0.q7yp.zip` from the [official 1.59.0 release](https://github.com/coryhacking/wavefoundry/releases/tag/v1.59.0). Keep it outside the checkout. Have model set 3 available for indexing. In PowerShell set `$pack` to the full archive path. Run `Get-FileHash -Algorithm SHA256 -LiteralPath $pack` and compare with `875f9fb2304b9e55237f31719025d2a76a4345b47b00701088256b5a5ea247da` before executing it.
3. In an external PowerShell window run `python3 "$pack" --root . --confirm-hosts-stopped --dry-run`. Review the preview. If it succeeds and the inputs are unchanged, run `python3 "$pack" --root . --confirm-hosts-stopped`. The archive checks its payload and runs the incoming code. Retrying the installed command would repeat the old check.
4. Inspect the checkpoint and child output. Only treat exit 3 as a storage pause when the checkpoint and child message both identify `storage_restart_required`. The outer result can say `failed`. Keep hosts stopped and use the **child** storage message’s `command_argv` in `stdout` with the newly installed runner, retained `--pack`, `--yes` and `--confirm-hosts-stopped`. The outer zip retry cannot resume an open checkpoint. For `failed_phase=docs_gate` or `post_docs_gate`, resolve the reported findings first, then run `.\.wavefoundry\bin\wf.cmd upgrade --root . --resume-after-gate`.
5. Finish the reported reconciliation and index steps. If prompted after publication, run `.\.wavefoundry\bin\wf.cmd upgrade --root . --cleanup`. Verify `1.59.0+q7yp`, successful cleanup and no pending upgrade before restarting hosts. This build can print `Verified private pack retained` after removing its embedded copy. Check the exact recorded path under `.wavefoundry/upgrade-assets` and the upgrade checkpoint. If either remains or ownership is uncertain, preserve the evidence and contact support. Never remove a retained file by hand.

For any other build, unexpected file change, hash mismatch, missing continuation or repeated refusal, stop and contact release support. Preserve the archive, logs, backup and any receipts. Obtain a verified replacement before retrying from the recorded phase. Do not patch the runner, delete proof or bypass validation.

Use the local docs-contract reviewer when project policy requires this lane. Explicit lane configuration enables creation from seed 241. When a request or risk first selects the lane later, brief the independent reviewer from the full installed seed 241 if the role is absent. Keep the reviewed tree read-only.

## Behavior contract layout

Inventory the maintained indexes, linked pages and effective TechDocs publication rules before reconciling contract guidance. The fresh-install default is `docs/architecture/contracts/index.md`. An established collection may still use `docs/specs/`. Its `changes/` packages are historical change records outside the contract migration. A curated index may link to authoritative pages elsewhere.

Use the runner's migration preview to inspect proposed paths, link repairs and publication changes. Keep existing exclusions effective before each move, including when the site includes architecture descendants. Defer collisions, uncertain publication rules and unapproved additions with their pages in place. Recheck source, destination, configuration and approved scope before writing or resuming. If the first-hop runner cannot preview the move, finish the framework upgrade with the contracts in place, then use the incoming runner’s reported preview and apply commands. Preserve project-owned navigation, hooks and contract text.

From the target checkout, use `wf upgrade contracts --root .` to preview the installed migration. Inspect the proposed moves, link edits, publication changes and deferred paths. To propose publishing one formerly excluded page, request a new preview with `--publish docs/specs/<page>.md`. Apply or resume with the exact command printed by that preview. If a reviewed file changed, preview again before applying.

### MCP tool names for change specs

Update stock MCP callers to use the following names. Kind-specific creation tools such as `wf_new_bug` and `wf_new_enhancement` keep their names. The generic `wf_new_spec` still creates a record with kind `change`.

| Previous tool | Replacement |
| --- | --- |
| `wf_new_change` | `wf_new_spec` |
| `wf_get_change` | `wf_get_spec` |
| `wf_add_change` | `wf_add_spec` |
| `wf_remove_change` | `wf_remove_spec` |
| `wf_close_change` | `wf_close_spec` |

1. **Before asking for approval**, search the target working tree for the five previous tool names above. Include project-owned callers and instructions, even in customized, unchanged or untracked files outside the package manifest. Check the implementer and wave coordinator guides, the contributor workflow and the spec removal prompt under their project-local names. Search for exact names, for example with the pattern `\bwf_(new|get|add|remove|close)_change\b`.
2. Read each match in context. For each live stock call, list the file, proposed replacement and any argument or example that needs updating in the file-level upgrade plan. For a removal example, show the preview before the apply step. Preserve historical references and verify distribution aliases against their declared schemas.
3. After approval, correct the listed instructions in place and preserve local edits. Repeat the search and check the corrected examples against the replacement tool schemas. Report any outstanding live calls. If verification identifies another file that needs editing, bring it back for approval.

For example, replace `wf_get_change(change_id="abcde")` with `wf_get_spec(spec_id="abcde")`. Read `spec_id` from the stock replacement tools and pass it to the next operation. Kind-specific creators such as `wf_new_bug` also expose `spec_id`. Use `spec_id` with `wf_mark_ac` and `wf_mark_task`. These two tools still accept the legacy `change_id` argument and reject conflicting values if callers supply both. Read a spec at `wavefoundry://spec/{spec_id}`. Existing `wavefoundry://change/{change_id}` bookmarks still resolve.

New stock specs and new admission entries use `Spec ID:` and `Spec Status:`. Preserve a legacy record’s `Change ID:` and `Change Status:` when updating it. A wave may contain both generations. Use the project’s declared labels for a custom profile. The upgrade preserves existing identifier values, closed history and review evidence. Review project-owned scripts that call the previous names. A distribution can retain an alias or wrapper with its established schema. Check the served schema before changing those callers.

Upgrade and `wf setup` carry the permissions over. In the repository's `.claude/settings.json`, `.claude/settings.local.json` and `.codex/config.toml`, each exact rule for a previous tool gets the same rule, constraint included, for its replacement. The previous rules stay. If a distribution aliases the replacement name to the previous tool, the alias inherits the same rules and stays withheld until verification. Upgrade and setup then read the user-level Claude and Codex settings and the enterprise managed settings without changing them, and record a verification for this checkout for each replacement that no readable layer still restricts. Restart the MCP host afterwards. A teammate who pulls the upgraded repository runs `wf setup`, which does the same on their machine. Until then, setup readiness reports the withheld tools with `wf setup` as the remedy.

When a user-level or enterprise layer denies or asks for a previous tool, the replacement stays withheld. The summary names the file and the rule to add there, and the operator applies it. A replacement also stays withheld when a pattern rule names the previous tool but not the replacement, when a settings file cannot be parsed, or when Cursor settings name the previous tool. Upgrade cannot inspect MDM profiles, the Windows registry, server-managed settings or host launch flags. A tool can appear in MCP even when those layers still restrict only its old name. If you manage such a policy, apply the same restrictions to the new names and verify the effective rules in the host before use. Resolve the rule in the layer that owns it, then record the review for that tool from the target checkout, for example `wf upgrade spec-permissions --root . --tool wf_get_spec --confirm-effective-host-rules`, and restart the MCP host.

## Optional combined framework and model ZIP

The lean `wavefoundry-<semver>.<build>.zip` remains available. Optional `wavefoundry-<semver>.<build>.with-models.zip` is directly upgradeable and carries one exact model companion under `upgrade/payload/models/`, described by `upgrade/payload/models.json`. Current discovery prefers lean for the same version/build; explicit selection preserves the requested variant. Standalone `wavefoundry-models-<set>.zip` is never a framework upgrade candidate.

An installed 1.31.0 runner cannot automatically discover this new filename. After stopping the target dashboard and attached MCP servers, the agent runs `python3 <combined.zip> --root <repo> --confirm-hosts-stopped` through its ordinary shell. The incoming executable stages a fresh runner outside installed framework source and passes the verified retained outer archive; it preserves the existing protocol-1 bridge route. Use the returned continuation if paused, and restart attached hosts when instructed. Do not substitute a newer pack or delete retained upgrade assets.

Setup and upgrade validate the embedded model bytes even when reusing a verified cache. They check the companion hash and validate its contents against the installed model manifest. Invalid payloads stop the operation without a network fallback. The installer checks cache identities, revisions and hashes before skipping model installation. Models never become installed framework source. Preview publishes no target or cache data.

For historical combined archives through 1.57.0, the same descriptor and model directory live under `payload/` at the archive root. For ordinary setup, use the repository launcher with `setup --model-bundle PATH` and the intact combined ZIP. No extraction is necessary. Preserve the original archive until the upgrade completes and follow any returned retained-artifact recovery command.

**Check first when unsure:** `wf setup --check` (optionally `--root PATH --json`)
reports `ready` (exit 0), `action_required` (exit 1), or `indeterminate` (exit 2).
Follow the reported action: plain setup for local preparation, a host restart for
stale loaded code, or the retained owning command for pending recovery. Do not
substitute setup for a pending upgrade continuation. The check installs nothing,
downloads no models and does not repair or rebuild indexes. It is read-only for
application data; SQLite may create or update normal WAL/SHM coordination files.
It is a bounded readiness check, not a complete integrity, freshness or search-quality audit.

On native Windows, a newly checked-out already-seeded repository needs the same pre-MCP local Python diagnosis as a first install. Before `wf.cmd`, setup, or MCP can be trusted on that workstation, run `powershell -NoProfile -File ".\.wavefoundry\framework\scripts\diagnose_python.ps1"` from the repository root. The read-only diagnostic works without Python or MCP and does not depend on completed install-log rows. If policy blocks it, use the manual probes and IT handoff in `.wavefoundry/framework/seeds/011-install-wavefoundry-phase-1.prompt.md` **Python prerequisite**; do not bypass execution policy. Preserve committed configs and index data while resolving the local prerequisite. Only a working fresh-host `python3` 3.11 or newer, followed by `python3 .wavefoundry/framework/scripts/server.py --dry-run` and host restart/reconnect, establishes MCP readiness. A working `python.exe` alone never changes the canonical host command. On first installation, a successful supported `python3` check permits setup to provision the tool environment before the server dry-run; do not require MCP bootstrap before its dependencies exist. Existing provisioned checkouts need no forced setup or rebuild merely for command repair.

## Setup after a clone or pull

`wf upgrade` installs a framework release; `wf setup` makes the framework
currently checked out usable on this machine. After a pull, check readiness first.
Setup selects no release archive and preserves project
customizations. Missing indexes build, compatible indexes update, and supported
obsolete storage uses the existing staged migration and verified cleanup.

When the pulled framework adds or re-pins a required package, the MCP server
installs it at its next start, through uv with its package-age guard: in the
background when the server can run without it, before starting otherwise. The
install shows in `wf_server_info` (`startup_install`); if the server still cannot
start, run `wf setup`. A server already running when the pull lands reports
`loaded_code_stale` and cannot see the new requirement: restart the host.

A pending archive-owned upgrade cannot be adopted by setup: keep its original
archive and exact continuation. A setup-owned handoff retains the installed
framework fingerprint and supplies a setup command with explicit host-stop
confirmation. Stop the repository's hosts and run it from an external terminal.
If the installed source changes during recovery, restore the recorded framework
before retrying; never edit receipts or delete the only index copy. Unknown or
newer storage and ambiguous ownership remain preserved with a refusal.

After a failed setup, check the recorded phase in the upgrade refusal or
`wf setup --check`. The original setup output identifies the failed step.
For an ordinary resumable failure, stop the repository’s hosts before retrying.
Setup may pause and give a second host-stop continuation.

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

If setup reports an unreadable legacy source or invalid source vectors,
stop the hosts and follow the legacy-source recovery instructions. Recover a
duplicate with the verified compatible older framework/runtime and its canonical
full setup. Preserve the original index, auxiliary state, receipt and checkpoint.
Retry the owning operation only after recovering the duplicate. Leave setup
paused when the compatible recovery inputs are unavailable.

A repeatable error in the installed framework may also block the upgrade that
fixes it. Stop every Wavefoundry host for this repository. Immediately before
moving anything, verify that no setup or upgrade is running, the checkpoint
`.wavefoundry/upgrade-in-progress.json` has `entry_path: setup` and a recorded
`failed_phase`, and `.wavefoundry/index/sqlite-migration.json` is absent or has
`state: complete`. Only when all four conditions hold, move the checkpoint
outside the repository and keep it. Upgrade to the fixing release, run setup,
then delete the saved checkpoint after setup completes.

If a conversion receipt is pending, leave both files in place. Restore the
recorded framework files if they changed. Follow the indicated recovery step
using that framework. If it fails again, give maintainers the recorded phase,
cause, checkpoint and receipt. A pending conversion has no automatic path to a
fixing release. Older installed runners cannot display these instructions until
they receive the update.

Setup may report core search ready while historical memory validation is pending.
Memory curation is optional and does not require rerunning setup; core
publication never marks unvalidated memories as validated. Reconcile this section
into customized project setup/upgrade prompts during the ordinary upgrade editing
pass, preserving local additions and renderer-owned regions.

## Index writer compatibility and first protected upgrade

Protected index writers check persisted ordered revisions and their loaded producer
source contract before preparation and inside publication. A newer revision,
malformed or unproven populated identity, or changed installed producer contract
refuses with `index_version_newer`, `index_compatibility_unproven`, or
`index_runtime_stale`. Preserve the index; reload/restart the affected host and
resume the ordinary setup, upgrade or index command. Do not delete metadata,
force an older rebuild, or repeatedly retry through the same stale process.
Equal revisions retain incremental updates; a current runtime can rebuild older
supported revisions and apply supported model changes. Model names, tokenizer
identities and source hashes are compatibility identities, not ordered versions.

The first protected upgrade cannot retrofit checks into already-loaded older
hosts. It therefore retains `index_guard_handoff` in the ordinary upgrade
checkpoint and pauses with `index_guard_restart_required` before publication,
including same-schema upgrades. Capture the response's exact `command_argv`,
stop this repository's Wavefoundry MCP/dashboard hosts (including the invoking
host), then run that command through the ordinary non-MCP shell in a fresh CLI
process. It retains the selected `--pack` and `--confirm-hosts-stopped`; the
checkpoint verifies the package's SHA-256 identity on resume. Keep the checkpoint
and original archive; do not substitute a newer package or edit recovery data.
Confirmation asserts that undiscovered hosts have also stopped: discovery is
best effort, and positively identified live hosts still block. No unrelated
repository host is stopped automatically. Reconnect MCP only when CLI recovery
permits it. Fresh installs with no former runtime are exempt.

A validated pause returns outer `status: "action_required"`, without a true
`isError`, and `failed_phase: null`. This also covers the pre-guard ppjy MCP
wrapper when it first loads the incoming restart-action reader after extraction.
A host that already cached an older reader may still label the outer response
an error. In that case, follow the validated `index_guard_restart_required`
checkpoint and its exact captured CLI command; an exit code alone is not proof
of an expected pause. The presentation fix does not remove the host-stop or
confirmation requirement and does not create a storage-migration receipt.

This checkpoint records the pre-extraction capability and survives extraction
and retries. It is independent of `sqlite-migration.json`: same-schema handoff
creates no fictitious storage conversion, while actual format migrations retain
their existing receipt and forward-only recovery. The handoff is rechecked
before index children run; a post-upgrade reload alone is insufficient for this
first protected release.

## Local semantic storage conversion (wave 1xjmm)

Continue through standard `wf_upgrade`; no bridge release or externally staged
replacement runner is required for any of these storage changes. Fresh installs
use one `.wavefoundry/index/index.sqlite` database for docs/code vectors,
canonical chunk text, FTS, indexing state, the code graph with its extraction
and merge state, communities and the codebase-map receipt. The memory store
stays separate.

Any storage conversion of an existing framework may return
`storage_restart_required` after extraction and before any format change. This
also covers metadata-only installations and an existing framework that has never
built an index: its old host could still create the previous format. A fresh
installation with no previous framework does not need this upgrade pause.
This is an expected checkpoint, not an upgrade failure: framework files may
already be extracted, but storage conversion has not occurred.
An already-running older MCP wrapper may still label its outer response an
error; use the explicit `storage_restart_required` action and retained checkpoint
to identify this pause. Other exit-3 failures are not restart checkpoints.

Before stopping MCP, retain the response's exact `command_argv` and its
shell-labelled command. Stop every repository-associated Wavefoundry dashboard
and MCP server, including the invoking server and servers attached to other
editors. The response lists observable hosts with PID, kind and repository
association; discovery is best-effort, so an empty list does not prove that all
hosts stopped. Restarting only the current editor is insufficient when another
host still owns the repository's index.

Continue through the ordinary non-MCP shell using that exact installed CLI
command. It preserves the repository and selected pack and includes
`--confirm-hosts-stopped`; do not launch another MCP server to submit the
confirmation. The confirmation explicitly asserts that hosts stopped and does
not replace stopping them. Identified live hosts and held locks still block
conversion. Restart/reconnect MCP only after the CLI's recovery instructions
permit it. A native SQLite binding change requires a new process; in-process
reload alone cannot complete this boundary.

The package path is a locator, not its identity: resume verifies the recorded
SHA-256 and exact target version against the private copy it consumes. Keep the
original archive until completion. If the recorded temporary path disappears,
use `--pack` with a byte-identical copy of that archive; do not substitute a newer
build or edit `pack_path` in the receipt. A changed digest remains a refusal.
If an affected older build rejects identical bytes with `storage_pack_changed`,
retain all recovery files and use a verified, build-specific installed-code
repair before retrying that same archive. A newer target cannot take over an
unfinished upgrade. Existing project-root `install-wavefoundry.md` files must
remain untouched, whether tracked or untracked.

Preserve `.wavefoundry/index/sqlite-migration.json` and its named staging and
rollback artifacts on any pause/failure. They bind recovery to the project and
exact source/target; do not delete the receipt, clear the checkpoint, or switch
packs to force success. Compatible vectors transfer without re-embedding;
normal filesystem and model/chunker checks still reconcile changed inputs.
Schema/runtime, source identity, disk-space or integrity refusals require the
reported correction before standard upgrade can continue. Never treat a copied
file or successful extraction as completed publication.

**Older reader refuses a receipt after device-number drift.**

An affected older installation (including the 1.25.0 release) may report
`storage_receipt_identity_mismatch` after a reboot or remount changes the
filesystem device number. Its installed upgrade runner reads the migration
receipt before loading incoming package hooks, so the package containing the
fix may not get a chance to run. The 1.26 reader compares paths and available
inodes; it retains recorded device numbers as historical evidence. Matching
path and inode cannot distinguish a replacement volume that reuses the inode.

This error alone does **not** establish harmless device drift. Use the following
operator-assisted procedure; there is no automatic repair or special recovery
flag:

1. Preserve `sqlite-migration.json`, the upgrade checkpoint, index databases
   and named staging/rollback artifacts. Record the exact error, installed
   version and failing reader's source/hash, selected archive version/hash,
   and recorded versus live resolved paths, device numbers and available
   inodes. Inspect files read-only when the old MCP reader cannot start.
2. Verify that the installed reader actually rejects the device-only
   difference and that the intended incoming reader accepts the existing
   record under its normal contract. A changed path/inode, malformed identity,
   missing inode evidence, uncertain ownership, incomplete migration, or
   retained upgrade/setup checkpoint stops this procedure: preserve state and
   follow the existing continuation or seek maintainer assistance. Do not
   treat a matching version label as proof of the loaded code.
3. For a confirmed older-reader defect, obtain a reviewed repair qualified
   for the exact installed source and selected target. Before any installed-code
   mutation, present its precise files/diff, backups and recovery steps for
   scoped operator approval, then stop the repository's dashboard and all
   attached MCP/agent hosts. Apply only that approved repair. Prior success
   copying two modules is not a universal recipe: do not copy arbitrary
   incoming modules into an older framework. If no verified repair is available,
   stop and provide the collected evidence for maintainer help.
4. Retain the exact selected archive and retry the original ordinary upgrade
   CLI command in a fresh process. Follow its normal host, lock, docs,
   index and cleanup gates; fully restart attached hosts when instructed.
   A successful file copy, version label or reload alone does not prove the
   upgrade or startup-code replacement is complete.

Never edit stored device values, delete or restamp recovery records, clear a
checkpoint, substitute a different package, or rebuild the index to force this
check to pass. Do not restore a historical receipt backup over later recovery
state. If the installed upgrade prompt lacks this guidance, inspect the selected
package's `.wavefoundry/framework/seeds/160-upgrade-wavefoundry.prompt.md`
directly without applying it; reconcile the authored local guidance during the
upgrade editing pass. Rendering alone does not add this section.

Known shipped shared-store schemas 4, 5 and 6 convert only on the unpublished
staging copy; existing auxiliary rows remain intact while missing tables are
added. Unknown formats remain refused. The legacy migration warning floor is
1.4.0; the existing protocol-1 package transition still requires at least 1.8.0.
This storage change does not bypass that protocol boundary.

**Unified index database.** A later conversion renames the shared database to
`.wavefoundry/index/index.sqlite` and folds the code graph into it, so one file
holds every semantic and graph row and one transaction publishes them together.
It is recorded in the same `sqlite-migration.json` receipt as a versioned kind,
and requires an upgrade coordinator that declares storage migration protocol 2
or newer; an older coordinator receives the ordinary restart handoff and the
installed CLI resumes it. No bridge release is required. A framework old enough
to predate the receipt version refuses to open the repository at all rather
than creating a second database beside the new one, so stop every
database-owning host when the upgrade asks.

This conversion preserves existing embeddings -- compatible vectors, canonical
chunks and FTS transfer without re-embedding -- and rebuilds the graph from the
current project sources rather than converting old graph files, so a missing,
stale or corrupt graph does not block it. Expect the rebuild to dominate the
elapsed time on a large repository. The old `index-state.sqlite`, the retired
`.wavefoundry/index/graph/` directory and the standalone codebase-map
fingerprint are removed only after a fresh process verifies the published
database, and only when a pre-deletion inventory finds nothing unrecognized in
that directory; anything unexpected preserves the whole folder and reports it.

Recovery from a failed or refused cutover is FORWARD: re-run the standard
upgrade from the retained source and the recorded recovery identities. There is
no backward rollback to the previous runner, and the retained rollback copy is
never read back into service. Never delete the receipt or the retained source
to force progress.

Storage conversion and index publication are independent of memory curation. Continue through the standard upgrade flow and its retained CLI command after a required storage or index-guard host-stop checkpoint. Never copy the memory database into staging, edit recovery receipts, or substitute a different package while a receipt is pending.

**Audit the documented state-store schema version.** The ordinary upgrade
snapshots supported docs-constants claims before extraction and reconciles exact,
unchanged claims against newly installed constants before its docs gate. Verify
the `state-store schema version` claim in `docs/RELIABILITY.md` during the editing
pass. If a customized claim or unavailable snapshot leaves a mismatch, correct
the named claim from the installed code at the reported docs-gate stop, then
resume the ordinary upgrade. There is no separate manual editing checkpoint
before the first gate. Repositories without that document need no edit; an
existing document with a missing required claim must be corrected.

**Repeated builds and repair.** An ordinary upgrade selecting the installed
full VERSION/build refuses before adoption, including a package that reuses the
same build label with changed contents. This refusal is not a health check.
A newer build suffix at the same semantic version can proceed. An unfinished
upgrade takes precedence: use its reported continuation and retained package,
not a new adoption attempt. For an already-installed current index, use
`--update-index` or `--rebuild-index`; these explicit repair paths remain available.
`--rebuild-storage` requires a pending legacy conversion. With no legacy index,
an already-complete receipt, or a current schema conversion it refuses without
starting adoption; it is not a synonym for rebuilding the current index.

The CLI and release-zip entry run cleanup in the newly installed framework after
successful index publication when the running upgrade program is 1.52.0 or later.
A CLI upgrade from 1.51.0 still needs one manual `--cleanup`. MCP and
`--no-auto-cleanup` keep the separate cleanup step. When a retained continuation
owns the next step, follow its recovery command before cleanup. Failed index publication exits nonzero.
Unchanged renderer-owned documents keep their existing dates; the docs gardener
still stamps genuinely changed documents. Do not exclude dates from historical
memory fingerprints to hide real changes.

A new storage receipt captures retired `graph/` directory and allowlisted file
identities before rebuilding. Cleanup requires verified publication, old-host
release and unchanged captured identities. Unknown or new entries, replacements,
links, nested folders, missing ownership evidence or unavailable descriptor-safe
deletion preserve the directory and cleanup state. Correct the reported condition
and retry against the original receipt; never recapture new files as owned. Older
complete receipts remain no-ops; an older pending receipt without graph ownership
preserves that directory for explicit operator disposition.
Deletion is not an atomic directory transaction: a concurrent change after the
first unlink can leave partial progress. Retry retains the original ownership
and never treats a replacement or newly added file as captured.

**Rebuild legacy semantic storage from current sources.** If faithful transfer
refuses historical duplicate or missing chunk IDs, or legacy vectors cannot be
read, explicitly add `--rebuild-storage` to the retained ordinary CLI continuation
with the original `--pack` and `--confirm-hosts-stopped`. Before the first restart
pause, MCP can select `wf_upgrade(rebuild_storage=true)`; after that pause use the
external CLI, without reconnecting MCP. Do not combine the selection flag with a
standalone index/cleanup phase. The receipt retains this choice for later
phases and retries, so it need not be repeated.

Rebuild uses the current filesystem, walker and chunker instead of transferring
legacy vectors. It requires available source files, readable walks, models,
native storage and sufficient disk/capacity. Original source identities and
fingerprints, package/target checks, host quiescence and structural SQLite checks
still apply. Historical duplicate IDs are not silently deduplicated. The current
chunker regenerates unique IDs; auxiliary SQLite rows, the graph tables in the
same database and the separate memory store are preserved. Both semantic layers must complete a full rebuild with
source-derived proof bound to final publication before new-process verification
can authorize cleanup. Empty consistent tables or successful child exits alone
are insufficient. Failures retain original stores and rollback data for retry.

Select this strategy while the receipt is `restart_required` or `quiesced`,
including after a failed transfer. Later receipt states refuse a strategy change. `wf setup --full` still cannot bypass a pending receipt.
An already-paused older build that lacks this option needs a verified,
build-specific installed-code repair followed by its original archive; a newer
package cannot take over its receipt. Never edit or delete the live receipt,
checkpoint or only copy of data. If source files, auxiliary storage, ownership
or a compatible runtime cannot be verified, leave the migration paused and
resolve that refusal before retrying.

Cleanup runs through `wf_upgrade(phase='cleanup')` only after a new process has
verified the published SQLite generation. It removes the proven project-owned
`docs.lance/`, `code.lance/` and `__manifest/` under `.wavefoundry/index/`, plus
recorded obsolete staging/rollback files. Review reclaimed and retained bytes
and reasons; failed removals remain pending. Shared or user-managed dependencies
remain installed when their exclusive ownership/use cannot be proven. Ordinary
SQLite queries and refreshes must not recreate Lance stores or install LanceDB.

Before cleanup, follow the retained migration's verified retry/recovery path.
After cleanup, downgrading requires reinstalling a compatible older framework
and rebuilding its derived index from current project sources; the new SQLite
format must never be opened by an old runner. Do not remove the entire index
tree or unrelated graph, memory and model caches.

Intent:

- Upgrade the project's installed Wave Framework layer to the standard represented by the `.wavefoundry/framework` pack currently available in the workspace for that repository.
- Preserve useful repo-grown behavior while reconciling it with the current local seed pack, whether that seed pack is already committed or still being developed locally.
- Revalidate `AGENTS.md`, `docs/workflow-config.json` (including `lifecycle_id_policy` when present), and the public prompt surface against **current** repository evidence — not only prior init output.
- Refresh repositories after init has already classified legacy material and, when needed, captured it in the reserved legacy baseline wave before the first installed wave (`wave-0`).

Terminology — do not confuse **upgrade** with **packaging**:

- **Upgrade Wavefoundry** (operator phrases such as *Upgrade Wavefoundry*, *Upgrade wave framework*, *Upgrade wave context*, *upgrade the wave framework*, *upgrade from the latest zip*): adopt and reconcile **this** repository. When step 0 applies, it selects the highest semver `wavefoundry-MAJOR.MINOR.PATCH.<build>.zip` available from the repository root, `~/.wavefoundry/`, `~/.wavefoundry/dist/`, or `~/Downloads/`, runs `wf render-surfaces`, then continues with drift detection, backfill, and verification in this prompt. This path **does not build** a new zip and **does not** run **Package Wavefoundry**.
- **Package Wavefoundry** (maintainer / distribution): **creates** a new versioned zip and stamps `VERSION` / manifest `framework_revision` in the tree used for the build; the zip is source-only (no framework index is built or shipped — framework seeds fold into each project's docs index at setup/upgrade). Use only when the operator explicitly asked to **package** or **cut a distribution**. Never substitute packaging for **Upgrade Wavefoundry** when the operator asked to **upgrade** from zips already on disk (legacy phrasing: **Upgrade wave framework** / **Upgrade wave context**).

Operator mental model — how framework updates actually work:

1. **Bring the new framework to this repository.**
 - Usually by placing a `wavefoundry-*.zip` pack at the repository root, `~/.wavefoundry/`, `~/.wavefoundry/dist/`, or `~/Downloads/`.
 - **Verify a downloaded release asset first.** Immediately after downloading any release asset (the feature `.zip`, the combined `.with-models.zip` or the model companion), and before extracting it, running it with `python3 <zip>` or running **Upgrade Wavefoundry** while it sits in the repository root, `~/.wavefoundry/`, `~/.wavefoundry/dist/` or `~/Downloads/`, compare its SHA-256 with that asset's single line in the release's `SHA256SUMS`: `shasum -a 256 <zip>` on macOS, `sha256sum <zip>` on Linux and WSL2, or `(Get-FileHash -LiteralPath <zip> -Algorithm SHA256).Hash -eq '<hex>'` in Windows PowerShell (`-eq` ignores case). Stop if the digest differs or the asset has no line or more than one. Releases published before `SHA256SUMS` was added have none; for those, compare against the SHA-256 digest GitHub shows beside the asset on the release page, and stop if none is shown. This checks the downloaded bytes against a digest published in the same GitHub release: it catches corruption, truncation and a copy altered after it left the release, but not a replacement by someone able to edit the release, who could edit `SHA256SUMS` too. When GitHub labels the tag Immutable, the release attestation also binds its published assets. Older mutable releases, including 1.57.0, retain checksum verification. A pack you built locally has no `SHA256SUMS` and needs no download check.
 - Or by already having the newer `.wavefoundry/framework/` tree staged locally in the repo.
2. **Run Upgrade Wavefoundry once.**
 - If a root pack zip is present, step 0 adopts it automatically.
 - The rest of this prompt then reconciles prompts, hooks, docs, configs, and local policy surfaces.
3. **Reload MCP in-process after the upgrade completes** — call `wf_reload_mcp()` (or run `wf_upgrade` cleanup, which reloads automatically).
 - A full host restart is needed for storage-format/native-runtime cutovers and hosts that cannot hot-reload. A reload re-executes only the implementation module (`wf_server/server_impl.py`) and re-registers the tools; modules the server already imported (`chunker`, `setup_readiness`, the `index_*`, `sqlite_*` and `graph_*` modules and others) keep the version the host started with, so after an upgrade the process can run a mix of old and new code. When the upgrade changed any of them, setup readiness in the reload result reports `loaded_code_stale`: restart the host (quit and relaunch) to load them. `runner_stale: false` does not rule that out, because it covers only `server.py` and `venv_bootstrap.py`.
 - **Exception — upgrades that RENAME MCP tools require a full restart of every attached host (or fresh sessions), not a hot reload.** The 1.14.0 release renames the whole tool surface (`wave_*` to `wf_*`/`memory_*`/`index_*`), including the reload tool itself: upgrading sessions still hold the OLD in-memory tool names, and the hot-reload path cannot re-register the renamed reload survivor from inside an old process. After upgrading across such a boundary, fully quit and restart every attached agent host (or start fresh conversations) so each client fetches the new tool list; until then old sessions' tools are stale and renamed-tool calls fail. The reconciliation scan lists the old-to-new tool renames alongside the retired-wrapper findings. Stale `mcp__wavefoundry__<old-name>` allow rules split by ownership: rules the permissions renderer recorded emitting into the committed `.claude/settings.json` (its `wavefoundryManagedAllow` provenance) **self-heal on the upgrade render** and surface only informationally in the `renderer_provenance_flags` channel; everything else (`.claude/settings.local.json`, non-provenance `settings.json` rules, per-host equivalents) still surfaces in the operator flags channel, and the operator must update those rules or every renamed tool call will prompt.
 - **Exception: a cutover-active 1.15 events-only review-evidence upgrade run requires a full restart of every attached MCP/agent host, including the invoking host.** Upgrading across the 1.15 boundary removes the retired project-global review-evidence sidecars (`docs/waves/review-evidence-adoptions.json`, `docs/waves/review-evidence-migration.json`) and makes each wave's fixed sibling `events.jsonl` the sole review authority. The cutover is a maintenance window: the upgrade stops the dashboard, refuses while either shipped publication-lock path is held (the current `.wavefoundry/locks/review-evidence-adoptions.lock` or the v1.13 root-level `.wavefoundry/review-evidence-adoptions.lock`), holds both locks for the whole sidecar-deletion window, and releases then unlinks the v1.13 root-lock file last (Windows cannot delete an open locked file; on POSIX an unlink under a concurrent v1.13-era holder would split the lock domain onto a fresh inode; both slivers are bounded by the full-restart instruction). The restart requirement is scoped, not permanent: `restart_required` is true only on cutover-active runs (the run removed a sidecar or the stale root lock, or the installed version predates 1.15; an unknown installed version is treated fail-safe as pre-1.15). On a cutover-active run the upgrade suppresses its own automatic in-process reload at both automatic-reload phases, removes `wf_reload_mcp` from the suggested next tools, and instructs the full host restart instead: an in-process `wf_reload_mcp` alone is NOT sufficient, because a still-running pre-upgrade host would write receipt state the new implementation no longer reads. The suppression executes in the invoking host's already-loaded server code, so it is guaranteed only when that host already runs 1.15-or-later code; an upgrade invoked from a pre-1.15 host may still fire its old unconditional in-process reload, which loads the new module but does not substitute for the full restart; the full-restart instruction, delivered in the upgrade summary, stands either way. Ordinary post-1.15 upgrades, and reruns on an already-converged repository, keep the established in-process reload flow and report no cutover restart requirement. Mixed-version concurrent lifecycle mutation during a cutover-active upgrade is unsupported; the upgrade states that plainly rather than claiming safety it cannot prove. Existing `wave.md` and `events.jsonl` files are left byte-for-byte untouched.
 - **Index writer compatibility:** protected runtimes preserve newer graph, semantic, lexical and chunker/walker state and refuse with restart guidance. The first upgrade from an unprotected host requires the confirmed fresh-CLI handoff above before publication, even when the storage schema is unchanged. A reload after publication cannot protect against an already-loaded unprotected host.
4. **The index update runs automatically as the upgrade's final phase** — you do not run a separate index command for a normal upgrade.
 - The indexer auto-escalates to a full rebuild when chunker/graph/model versions changed; a manual `index_build` / `wf_upgrade(phase="update_index")` is only for re-running after the agent editing pass.
 - The final index phase updates BOTH the semantic indexes AND the graph, each version-aware: an incremental update when nothing material changed, auto-escalating to a full rebuild when its version advanced — semantic on a `CHUNKER_VERSION`/model bump (re-chunk + re-embed, minutes), graph on a `GRAPH_BUILDER_VERSION` bump (graph-only re-extract, ~10–30 s, `--graph-only`). So a graph-builder bump materializes **during the upgrade**, symmetric with the semantic indexes — no manual step. (The first-query in-process auto-rebuild remains a safety net if the graph step is ever skipped.) 1.8.1 bumps `GRAPH_BUILDER_VERSION` only (32→35) → a graph-only re-extract (no re-embed) carrying the new edges/nodes: cross-language confidence promotion, `reads_config`, `instruments`, `.properties`/`.yml` config-key nodes.

Do not describe upgrade as a manual unzip-only workflow. Do not describe packaging as part of the target-repo upgrade path. Do not imply that unpack success alone completes the framework update.

**Finding the pack — NEVER `ls` for it (hard rule).** Do not run `ls wavefoundry-*.zip`, `find`, or any manual file listing to decide whether a pack exists or which one to apply. The pack almost always lives in **`~/.wavefoundry/dist/`**, NOT the repository root — so an empty `ls wavefoundry-*.zip` at the repo root finding nothing does **NOT** mean there is no pack to apply, and concluding "already current / nothing to upgrade" from a repo-root listing is a known failure. Determine the pack ONLY via the tools that search all five locations (repo root, `~/`, `~/.wavefoundry/`, `~/.wavefoundry/dist/`, `~/Downloads/`) with the correct semver comparator:
- **`wf upgrade --detect-zip`** — absolute path of the selected pack; exit 1 + empty output when none.
- **`wf upgrade --list-zips`** — every match across all five paths, semver-sorted, `* ` on the selected pack.
- `wf upgrade --dry-run` checks retained state first. A fresh preview identifies the selected pack on its `Zip to apply:` line and lists seed changes, hook code and preview logs.

Discovery/preview is **CLI-only** (run the flag via your shell — that is the agent-safe path, not `ls`). The MCP `wf_upgrade` tool *runs* the upgrade — its default `preflight_to_docs_gate` phase adopts the highest pack — and has **no** dry-run or discovery-only phase. `ls` sorts lexicographically (`1.3.9` ranks above `1.3.30`) and only sees the current directory — both reasons it gives the wrong answer.

### Check live documents before extraction

Keep the historical phrases in a `Legacy Phrase` and `Routes To` table. The renderer changes a recognized Guru destination to Investigate and preserves the phrases and local notes. In the live command table it combines retired spellings into one Investigate entry. A historical row alone does not register a command. If a local destination is unclear, review the named row before retrying.

For a protocol-1 project, the executable ZIP checks the catalog and live documents with the incoming scripts before replacing the framework. If it reports `bridge_preflight_failed`, the original framework and project documents are intact. Correct the reported issue, verify the same ZIP again and repeat preview before applying. If an earlier attempt already replaced the framework and no verified checkpoint exists, keep hosts stopped and preserve the archive and rollback directory for inspection. Never replay the ZIP over uncertain state.

On a fresh packaged upgrade, the incoming hook runs the target’s installed docs linter in read-only mode. It also checks live Markdown for control characters using the incoming rule. A confirmed live finding stops the upgrade before extraction with `docs_preflight_failed`. Repair the named documents and run the retry command shown. The refusal has no override. A false positive from the installed linter against a confirmed live document can therefore require a repair.

The preflight excludes secrets findings and closed history. It reports findings with unknown locations, layouts or record status as `docs_preflight_indeterminate`. The upgrade proceeds unless a separate finding confirms a live error. Retained upgrades continue from their recorded state. The docs gate checks the extracted tree and retains a `failed_phase=docs_gate` lock if it fails, including when an unreadable record already existed before extraction. After repair, use the repository launcher with `upgrade --resume-after-gate` or call `wf_upgrade(phase='resume_after_gate')`.

The installing upgrade gets the preflight, its direct control-character check and the dry-run verdict from the incoming hooks. The extracted linter checks control characters again at the docs gate. If the incoming scan cannot run early, the gate can still stop on a control character and retain the lock. The incoming pre-gate hook also refreshes the review phase tables from the ledgers. Resume uses the extracted runner to repeat that refresh.

On the next upgrade driven by the new runner, the plan prints one summary per changed seed. Read the full apply diff in `.wavefoundry/logs/upgrade-seed-diffs.log` or the dry-run diff in `.wavefoundry/logs/upgrade-seed-diffs.preview.log`. The new runner also reports `docs_preflight` in its dry-run summary and gives the full resume command after a docs-gate failure. On the installing run, expect an older runner to print full seed diffs and end its dry run with the old invitation even after the incoming hook reported a would-be refusal. Act on the hook’s verdict.

**MCP-first (do this when the Wavefoundry MCP is attached).** Drive the upgrade with the **`wf_upgrade()`** tool — it runs the phases for you (pre-flight → adopt the highest pack → extract → render surfaces → prune pack-removed files → docs gate → index update), then, after the agent editing pass, `wf_upgrade(phase="cleanup")`. A completed primary run already updated the index, so call `wf_upgrade(phase="update_index")` before cleanup only when the editing pass changed indexed files or `data.summary.index_update` reports a publication failure (a dependency-provisioning failure is recovered through `wf setup` instead); a server without this change still names `update_index` unconditionally in its `next_step`, which is harmless but repeats the index update. Poll/inspect the lock state with **`wf_upgrade_status()`** between phases and **before any reload/restart**. Mirrors the "prefer MCP over shell launchers" parity AGENTS.md gives for docs validation: the tool does the mechanical reconciliation (prune the retired files, re-render to `bin/wf`, re-heal the `python3` command) automatically — going manual and skipping those phases is exactly what leaves stale surfaces behind. **The numbered manual sequence below is the no-MCP CLI fallback (`wf upgrade`)** — run it only when no MCP host is attached; it is not the default path. **Read the response's `data.summary` block** (wave 1p8eu) for computed fields — `from_version`/`to_version`, `pruned_count`, `docs_gate`, `index_update`, `failed_phase`, `is_major_or_minor`, and the `reconciliation` findings list — plus the top-level `next_step`; do not regex-scrape the raw `output` for these. **Phase semantics (wave 1p8kz):** the PRIMARY/default call — `wf_upgrade()` (phase `preflight_to_docs_gate`) — already returns `data.summary`, **including the `reconciliation` findings**. The reconciliation scan + `summary.reconciliation` run on **every upgrade** — any version delta, including a patch bump (e.g. 1.9.4→1.9.5) and a same-version build-successor (a rebuilt pack at the same semver during testing) — because a patch or build-successor can change or RETIRE a surface too; `is_major_or_minor` is an **informational** field only and no longer gates the scan. Read `data.summary` directly from that primary response — you do **not** have to wait for the `cleanup` phase. The `wf_upgrade(phase="cleanup")` call additionally prints the full human-readable operator summary prose (and reloads the server on non-cutover runs; on a cutover-active run the reload is suppressed and the response instructs a full host restart instead); both emissions are rendered from one builder, so their structured fields agree except on two provenance keys: the cleanup emission always carries `summary_schema_version`, which the primary emission carries only when its summary came from the delegated producer, and a degraded primary additionally carries `summary_source_degraded`, which a cleanup emission never carries. See **Reading token presence** below before reporting a missing token.

If MCP is unavailable, run `wf upgrade --status` from the checkout to read the retained upgrade state as JSON. You can select another checkout with `--root PATH`. The command works with the system Python and leaves the lock and checkpoint intact. An unreadable or malformed lock needs inspection. A retained PID alone does not establish that its process is still running.

**Historical memory is on demand.** Setup and upgrade synchronize one advisory inventory pass and report distinct closed waves without memory plus candidates awaiting validation. Reporting reads those rows without a second inventory walk; it has no fixed time or byte bound. Inventory or memory-state errors report unavailable by exception type and never pause installation or index publication. Run **Review memories** (`memory_backfill(mode="create")`, then `memory_validate`) when you choose to curate history; ordinary incremental indexing refreshes candidates and judgments.

Legacy recovery: supported older runners, including skipped-release upgrades, pass through their memory step when installing this or later packs; `--resume-after-memory` and `resume_after_memory` remain deprecated aliases of `update_index` until runner protocol 2 leaves `SUPPORTED_RUNNER_PROTOCOLS` or a proven new-runner handoff replaces that seam; retained memory pauses finish with `update_index` then `cleanup`.

A post-docs hook crash retains `failed_phase=post_docs_gate` and recovers through `resume_after_gate`, which refreshes stale review-status blocks in non-closed declared waves from their ledgers, then runs docs-gardener, docs-lint and ordinary index publication against the extracted tree. The incoming pack also refreshes these blocks before its installing upgrade runs the docs gate. Retired-sidecar cleanup and storage/index-guard pauses retain their separate recovery contracts.

**Reconciliation on every upgrade (the upgrade runs a scan; you act on it).** On **every upgrade** — any version delta, including a patch bump and a same-version build-successor, since a patch can change/retire a surface during testing (`is_major_or_minor` is informational, not a gate) — after the mechanical phases complete the upgrade **runs the retired-surface reconciliation scan** (`reconcile_scan.py`, shipped under `.wavefoundry/framework/scripts/`) over THIS repo and surfaces an actionable `file:line → suggested wf form` list in the operator summary (`wf_upgrade`'s `summary.reconciliation` field; the human prose lists the same). The scan flags docs/prompts/configs/scripts that named a framework surface the bump **changed or RETIRED** — e.g. the 1.9.0 cutover retired the `.wavefoundry/bin/*` wrappers in favor of the cross-OS `wf` dispatcher, so a local doc still naming `.wavefoundry/bin/<wrapper>` is now a broken instruction. The scan consumes the single retired→new map co-located with `_RETIRED_BIN_WRAPPERS` in `render_platform_surfaces.py`: renames map 1:1 to `wf <subcommand>` (e.g. `docs-lint`→`wf docs-lint`, `wave-gate`→`wf gate`, `wave-dashboard`→`wf dashboard`), and `mcp-server` has **no** `wf` form — remove/rewrite it (the MCP server launches via `python3 .wavefoundry/framework/scripts/server.py`). The scan is **report-only** (it never auto-edits repo docs): repair each live instruction, then re-run drift detection (step 6 below). When a finding is truthful historical narrative rather than a live instruction, verify its exact line and heading context, then record the printed `v2:` `disposition_key` once with status `historical-record` in `docs/reconcile-dispositions.json`; the complete audit scan still retains it while the reported reconciliation channel suppresses only that unique v2 finding. Existing 16-hex legacy entries remain byte-preserved but never suppress: zero candidates are dormant, one candidate reports `legacy-reclassification-required` with its proposed v2 key, and multiple candidates report `legacy-ambiguous`. Duplicate v2 fingerprints report `v2-ambiguous`; malformed and unknown-version keys also fail open. Never auto-rewrite the operator-owned store. A project-specific `docs/prompts/agents/interrogate-plan.prompt.md` finding is never auto-renamed: merge any unique project guidance into `docs/prompts/review-plan.prompt.md`, remove the obsolete agents prompt, and rerun the scan. The scan's baked-in exclusion set never flags the framework pack tree (`.wavefoundry/framework/`), the generated index (`.wavefoundry/index/`), `docs/waves/`, `docs/reports/`, any `CHANGELOG.md` (matched by basename anywhere, not just at the repo root), the renderer-managed `docs/prompts/prompt-surface-manifest.json`, journals/snapshots, or test files.

**Focused readiness re-review.** Reconcile Prepare/Review guidance to seed 209’s **Focused readiness re-review**. New optional section attribution and exact receipt snapshots support cumulative comparison from each lane’s last approved receipt, with prior evidence and full amended-plan access. Old receipts/ledgers need no rewrite or snapshot backfill. Missing, corrupt, cleaned or incompatible aids and bounded-output limits are explicit and lead to full-text inspection or normal full review. Snapshot availability adds no gate and transfers no approval; existing receipt identity, invalidation, lane selection and deferral authority are preserved.

**Disposable work.** Verify the renderer-managed `.gitignore` block includes `.wavefoundry/work/` (seed 050); run the supported surface renderer if it does not. Preserve unrelated rules and report tracked runtime paths without automatically untracking them. Existing waves gain their owned prefix-keyed work area on their next successful mutating Create/Prepare/Implement/Reopen call; inspection and upgrade do not migrate historical evidence or create per-wave work. Follow seed 180’s **Disposable work** lifetime and preservation rules. The upgrade report lists leftover work folders (`work_leftovers` in the summary, with `work_root_state`): folders whose record is closed, completed or archived, or not found in this checkout (it may exist on another branch), each with its path, state, logical bytes and completeness. The inventory reads metadata only, never follows links or crosses devices, and stops after 10,000 entries, so an incomplete count is a lower bound. It deletes nothing. Relay the list and its next action to the operator; `wf_audit` reports the same inventory in `data.work_root`. To reclaim one folder after the upgrade has finished (the tool, preview included, is refused while an upgrade checkpoint is present), preview `wf_cleanup_work(work_key='<key>')`, show the preview to the operator and call `mode='apply'` with its `confirmation` only when the operator directs cleanup of that key in the current request. Seed 190 states the token's bindings, the refusals and partial-failure handling. Native Windows supports cleanup when the `ctypes` API and ABI checks pass at startup and each operation verifies its handles. If the backend is unavailable, close preserves work, preview issues no token and apply refuses with `safe_work_io_unsupported`. Windows Server 2025 build 26100 with CPython 3.12.10 passed the native cleanup tests.

**Reconciliation scope and limits.** The scan prunes known generated/cache directories before descent, including `.build` at any depth, `.git`, `__pycache__`, `node_modules`, the framework/index/cache/work/history trees and repository-root `.local` and `target`. Ordinary content follows Git ignore decisions, including nested rules, exceptions and tracked-file behavior. Required live instruction, lifecycle-prompt, role, skill and host-configuration carriers remain inspected through exact registered paths and bounded direct members of their live directories, even when ignored; this does not recursively include an ignored host folder or override generated/history exclusions. TOML is included only for `.codex/config.toml`. Non-Git roots use the same static scope and limits. A required Git query failure, refused eligible read or exhausted work budget reports incomplete, never a clean empty scan. Existing time, entry, file, byte and finding limits remain in force; build artifacts are preserved, and upgrade reporting uses this same scanner. A project can declare evidence folders the scan skips under `reconcile_scan.excluded_dirs` in `docs/workflow-config.json`, the folder-level alternative to one `historical-record` disposition per finding. Entries are repo-relative folders matched by prefix. An entry that is absolute, contains `\`, an empty, `.` or `..` component, starts with a dot-directory, lies under `docs/`, overlaps a registered carrier or the plans or waves root, or names a file or link is refused and excludes nothing. `AGENTS.md`, `CLAUDE.md` and `WARP.md` inside an excluded folder are still scanned, and the upgrade summary lists every excluded and refused folder under "Disposition-store diagnostics".

Reconciliation Git ignore queries disable `core.fsmonitor`, discard inherited `GIT_*` routing/configuration variables, and disable optional index writes. Repository ignore rules, tracked-file handling and linked worktrees remain supported. Each NUL-delimited queried path has an explicit `./` prefix so a filename beginning with `:(...)` cannot become pathspec magic; query byte limits include that prefix. Query failure or deadline remains an incomplete/error result, never a clean non-Git fallback. These constraints apply to reconciliation queries, not arbitrary Git commands or the trust placed in the host Git executable.

**Host permission/allow-rule files (three channels: self-healing vs operator).** The scan never folds host permission/allow-rule files (`.claude/settings.json`, `.claude/settings.local.json`, `.cursor/settings.json`, and per-host equivalents) into the editable `summary.reconciliation` list; agents cannot self-edit those files under host auto-mode guards. It still inspects them and partitions the hits by ownership:

- **Renderer-provenance rules (SELF-HEALING: `summary.renderer_provenance_flags`).** The committed `.claude/settings.json` carries a renderer-owned MCP allowlist whose exact emitted entries are recorded under the `wavefoundryManagedAllow` provenance key (seed-050). A stale rule inside that provenance is pruned/replaced automatically by the upgrade/install permissions render (the upgrade renders surfaces **before** it runs this scan), so these findings are informational; nobody hand-edits them. Ownership is decided only by provenance membership, never by the `mcp__wavefoundry__` name prefix.
- **Operator rules (`summary.host_permission_flags`).** Everything else stays genuinely operator-owned: all of `.claude/settings.local.json` and `.cursor/settings.json`, plus any `.claude/settings.json` entry outside the provenance, including operator-authored rules that happen to name a wavefoundry tool. When a renamed surface changes the command such a rule references, **flag it for the operator**: name the stale rule and the new `wf <subcommand>` form; let the operator make the edit (a distinct "Host permission/allow-rule files (flag for the OPERATOR …)" section appears in the human prose).

The upgrade also names the rendered permissions delta (added/removed `permissions.allow` entries) as an explicit consent line in its output; review it rather than treating the render as a silent mechanical step. `summary.reconciliation` stays scoped to editable repo docs/prompts/configs/scripts.

**When the permissions block first appears, and who can trigger the render.** A fresh install and a protocol-bridge upgrade render the permissions block immediately. An ordinary upgrade of an existing target also renders it during that same upgrade, but only because of deliberate backstops in the upgrade's later phases: the in-process orchestrator that runs the surface-rendering phase is pre-extraction code, so on the transition upgrade that phase runs the OLD renderer, which has no permissions switch. The backstops run only from phases the upgrade executes in a SEPARATE process on the freshly extracted code, which is what closes that old-code window. The cleanup phase carries the site every upgrade path reaches (`wf upgrade --cleanup` on the CLI, `wf_upgrade(phase="cleanup")` through MCP); the index-refresh phase carries a second one for the flows that run it. Without them the block would first appear one full upgrade cycle later. Rendering is **operator-approved rather than structurally unreachable by an agent**: `wf_upgrade` is an ordinary agent-callable tool and its first phase renders, so an agent can trigger the render, at the levels the operator selected. The default allows read tools. `wavefoundryAllowLowRiskWriteTools` adds bounded writes and `wavefoundryAllowWriteTools` adds every write tool. No low-risk member can trigger a permissions render. Passing the renderer's include-permissions switch through the `wf` dispatcher is an accepted residual outside the threat model (an agent with unrestricted shell access can write `.claude/settings.json` directly). Likewise, the knob living in `.claude/settings.json` is a **host** guarantee (the host prompts before an agent edits that file) plus prompt policy, not framework-enforced isolation: the framework's own pre-edit guard there is the `framework_edit_allowed` gate, which an agent can open, so writing the knob takes the same capability as writing the rules by hand. If the committed `.claude/settings.json` already carried those allow rules by hand, the render claims nothing, the provenance stays empty, and those rules get no rename self-heal; the consent output reports them as already present and left unmanaged. To hand them over, delete the wavefoundry allow rules and let the next render emit them.

**Upgrade REPORTING no longer waits a cycle (and what still does).** The same old-code window used to apply to the upgrade's own reporting: the primary-phase summary sentinel was built by the pre-extraction orchestrator, so any change to what the upgrade reports shipped one upgrade late and produced false "the fix does not work" field reports. That window is now closed structurally: the parent delegates the primary-phase summary (and the reconciliation scan it embeds) to a subprocess running the freshly extracted tree's `upgrade_wavefoundry.py --emit-summary`, behind a pinned entry-point contract carrying a `summary_schema_version` token (a tripwire against silent drift: deliberate versioned evolution is supported by bumping the token, and old runners then degrade with a marker for one transition run); any delegation failure degrades to the parent's own in-process summary marked with `summary_source_degraded`, never a silent substitution. Three class boundaries matter when reading upgrade output: (a) sentinel-carried summary fields take effect on the upgrade that installs them; (b) behavior-class fixes (what the upgrade DOES mid-run) still need a pack hook bridge, like the permissions backstops above, to act on their installing upgrade; and (c) server-resident response fields (`runner_stale`, diagnostics composition, response bounding) are computed by the running MCP server and still require a full host restart on every release. One residual fires exactly once per target: the upgrade that first installs the delegation is still driven by a pre-delegation parent, so that single transition run reports an old-schema summary. Do not report that one transition run's old-schema summary as the backstop failing to work; every later upgrade reports on fresh code.

**Dependencies and setup readiness after an upgrade.** The upgrade installs the declared dependencies as its own step before Phase 4 indexing. If that install fails (offline, proxy or TLS interception, application control), the index update does not run: the summary's `index_update` reads `not run: dependency provisioning failed; run wf setup` (the recommended command is `wf setup`), `dependency_provisioning_failed` is `true`, and `wf_upgrade` returns a `dependency_provisioning_failed` diagnostic instead of an index publication failure. The cleanup summary carries `setup_status` (`ready`, `action_required`, `indeterminate` or `not_assessed`), `setup_reasons` and `setup_command`; when cleanup does not record a new setup baseline (the prior one describes another environment, or the index or dependency step failed), these report the assessment against the baseline left in place, which is what later readiness checks report, so the summary never says `ready` while they say otherwise. When setup is not ready after cleanup, `next_step` recommends `setup_command` ahead of `wf_reload_mcp` (report it to the operator and ask before running it). Transition runs: the setup fields come from the new-code `--cleanup` process, so they appear on the upgrade that installs them. The separate dependency step changes what Phase 4 does, and on the default path of both `wf upgrade` and `wf_upgrade()` Phase 4 runs in the pre-extraction orchestrator, so it takes effect from the next upgrade (it applies at once when Phase 4 runs as a new-code process: `--update-index`, `--rebuild-index`); that transition run still installs through the Phase 4 child's own dependency check, and if that install fails the upgrade completes but reports an index publication failure recommending `index_build`. On that run, follow the cleanup summary's `setup_command` (`wf setup`) instead: `index_build` cannot install a missing package. The new `next_step` is computed by the running server, so it appears after `wf_reload_mcp` or a restart onto the new code. Do not report either transition run as the fix failing.

**Reading token presence (do this before reporting a missing token).** `summary_schema_version` is NOT delegation-exclusive: the cleanup phase's emit site carries it too, on both the success and the failure branch. Present, it says only that post-extraction framework code rendered THIS summary; it never says which emitter produced it, and it never claims the upgrade succeeded (`failed_phase` is the success discriminator). Absent, it has three distinct causes and a field report must name which one applies instead of reporting a bare "absent":

1. **The in-process degradation fallback produced the summary.** Always accompanied by `summary_source_degraded`, which names the delegation failure class.
2. **The runner predates this contract.** Distinguished by `to_version`.
3. **No summary was emitted at all.** An interrupted phase can emit no sentinel; inspect its retained failure state and follow the matching recovery before cleanup.

"A sentinel was emitted without the token" and "no sentinel was emitted" are different observations with different causes. Report them as different observations; collapsing both into one "absent" reading is the reporting half of the defect this contract exists to remove.

Execution flow (no-MCP CLI fallback — `wf upgrade`; when MCP is attached, prefer `wf_upgrade()` above):

0. **Adopting a distribution zip (automatic when present):** When one or more semver-shaped `wavefoundry-MAJOR.MINOR.PATCH.<build>.zip` files exist at the **repository root**, under `~/.wavefoundry/`, under `~/.wavefoundry/dist/`, or under `~/Downloads/`, **Upgrade Wavefoundry** must apply the highest semver pack **before** step 1 — the operator does not need a separate unzip step. Non-matching filenames are ignored. Native Windows, WSL2, macOS, and Linux are first-class: prefer the MCP path or the cross-platform `wf` / `wf.cmd` dispatcher for the host, and use the host-specific command forms shown below. When no matching zip exists in any of those locations, skip this entire step with no error and continue at step 1.
 - **Select zip:** the upgrade script and the MCP `wf_upgrade` tool both select the highest semver pack across the five search paths (repository root, `~/`, `~/.wavefoundry/`, `~/.wavefoundry/dist/`, `~/Downloads/`). For a given version and build, discovery prefers a lean pack over its combined counterpart across all search paths. Among eligible packs at the highest numeric version, the newest modification time takes precedence, then the build suffix breaks a timestamp tie. Read the selected path from `--detect-zip` or the `*` marker in `--list-zips`. **Agents must NOT run `ls -1 ~/.wavefoundry/dist/`** to determine the selected pack — `ls` sorts lexicographically and will rank `1.3.9` above `1.3.30`, leading the agent to apply a stale pack. Instead run **`wf upgrade --detect-zip`** (prints the absolute path of the selected pack, exit 0 / empty output + exit 1 when none found) or **`--list-zips`** (prints every match across all five paths, semver-sorted, with `* ` on the selected pack). `wf upgrade --dry-run` surfaces the selected pack on a `Zip to apply:` line in its output (discovery/preview is CLI-only — the MCP `wf_upgrade` tool runs the upgrade and has no dry-run phase).
 - **Downloaded packs:** a pack downloaded from a release is adopted only after the `SHA256SUMS` check described above; when that check has not been done, do it before adopting the pack.
 - **Save old MANIFEST before unpack** (if present) so the prune step can diff old vs new:
 ```bash
 cp .wavefoundry/framework/MANIFEST /tmp/wf-manifest-old.txt 2>/dev/null || true
 ```
 - **Unpack (scoped):** `unzip -o <selected-zip> '.wavefoundry/*' -d .` (repository root as the current working directory) so archive entries land under `.wavefoundry/framework/` per the packaging layout. The scope matters: the release zip also carries its own zipapp installer members at the zip root (`payload/*` archives, `__main__.py`, `upgrade_bridge_bootstrap.py`, `subprocess_util.py`); an unscoped `unzip -o` dumps them into the repository root as multi-megabyte debris and can overwrite same-named project files. Never compensate by deleting those names from a project root — a project may legitimately own files with those names; scope the extraction instead. The script/MCP upgrade path applies the same allowlist automatically — but note the upgrade run that first installs the allowlist still extracts with the pre-upgrade code already on disk, so expect the debris to land one final time on that transition run; every later upgrade extracts scoped. Positively identify the debris before removing it: each candidate is untracked, byte-identical to the corresponding zip member, and named in the zip's own installer inventory (the `payload/*.json` manifest that lands beside the `payload/*` archives names its sibling payload archives and records their sha256 hashes; the remaining runner members are the fixed zip-root names listed above). Once a candidate meets every criterion it is transition-run debris and removing it is safe. Do not report the transition-run debris as the allowlist failing to work.
 - **Regenerate hooks and agent surfaces immediately** after a successful unpack so tracked launcher surfaces match the new pack: `wf render-surfaces` (includes `render_agent_surfaces.py`; its review-protocol reconciliation runs for enabled carriers even when Investigator is absent, then auto-Investigate tier 2–3 rendering runs when Investigator is present). See **Agent surfaces, executable review evidence, and auto-Investigate upgrade (agent procedure)** below.
 - **Prune pack-removed files** so orphans from prior packs do not shadow or duplicate current-pack code. `unzip -o` overlays files but never removes paths that vanished from the pack. This is a manual upgrade-cleanup step run directly (it requires the pre-upgrade MANIFEST you saved above, which only this upgrade run holds — it is intentionally not a `wf` subcommand): it diffs the saved old MANIFEST against the newly-extracted MANIFEST and deletes only pack-delivered files that were removed. User-created files are never touched.
 ```bash
 python3 .wavefoundry/framework/scripts/prune_framework.py --old-manifest /tmp/wf-manifest-old.txt
 ```
 - **Preserve root installers.** The package retains `install-wavefoundry.md` for fresh installs, but ordinary upgrades exclude it before extraction, including the installing hop under a supported older runner. Scoped manual unpack also excludes it. Existing files and older leftovers remain untouched; do not infer ownership from the name, matching package bytes, or untracked status. Remove a leftover only after reviewing its provenance and obtaining operator authorization.
 - **Journal migration is mechanical and automatic (wave retirement).** The upgrade's pre-docs-gate migration deletes journals byte-identical to the pristine generated scaffold and moves content-bearing wave journals into their wave directories, reporting anything it leaves behind (role journals, template drift, missing wave directories). Do not hand-edit journal content during the upgrade; the operator finishes the leftover set later with the one-time **Migrate journals** prompt (`seed-210`), which promotes still-valuable findings into typed memory candidates and folds role-journal content into role docs. Durable capture now lives in the memory system, not journals.
 - **Continue automatically in the same run:** step 0 only adopts the pack. After unpack + hook regeneration + prune, immediately continue with step 1 and complete the full upgrade workflow (`020`, `150`, drift detection, backfill, verification). Do **not** stop after unpacking or treat unzip success alone as a completed upgrade.
 - **Operator caution:** when multiple semver packs exist, the highest semver zip is selected automatically; archive or delete packs that must not be applied so they are not selected by mistake.
 - Do not delete the zip file unless the operator explicitly asks; root pack drops should stay gitignored per `seed-050` when those rules are present.

### 1.5.0 upgrade — auto-migration (wave `1p35d` / `1p3ay`)

When the installed revision predates **1.5.0**, `upgrade_extensions.post_extract` runs three migrations automatically at the `post_extract` phase boundary (immediately after zip extraction, before surface rendering). The operator does not invoke them; the upgrade machinery fires them inside the standard `Upgrade Wavefoundry` flow. Each migration is idempotent — re-running the upgrade is safe.

The migrations:

1. **`Role:` backfill on every `docs/agents/*.md`** — wave `1p35d` (`1p35l`) made `docs-lint` enforce `Role:` on every agent role doc. Existing repos may have custom agent docs added since their last install that lack this field; without the backfill, the first post-upgrade docs gate run fails. The migration walks `docs/agents/`, `docs/agents/specialists/`, `docs/agents/personas/` (skipping `README.md`, `session-handoff.md`, `platform-mapping.md`, and anything under `journals/`) and inserts `Role: <filename-slug>` into any file missing the field. The `Role:` is placed immediately after the `Status:` line (or after `Owner:` if `Status:` is absent).
2. **Pycache launcher cleanup** — wave `1p35d` (`1p35n`) retired the `pycache-cleanup` Claude Code hook. The migration deletes `.claude/hooks/pycache-cleanup`, `.claude/hooks/pycache-cleanup.py`, and `.claude/hooks/pycache-cleanup.cmd` if any remain.
3. **`.claude/settings.json` pycache row strip** — the stale `PostToolUse` Bash hook row pointing at `.claude/hooks/pycache-cleanup` (or its `.cmd` Windows variant) persists because `render_platform_surfaces.py` merges settings rather than overwriting. The migration parses settings.json, removes the matching row, and preserves all other hook rows (including any operator-added customs).

**Migration report:** when at least one migration performs work, a consolidated report is written to `.wavefoundry/logs/upgrade-migration-1.5.0.log`. The report names each migration and lists the files modified. When no migration performed work, no report is written.

**Defensive isolation:** an exception in one migration is captured to the report (with the migration name and traceback) and does not abort the other migrations.

**Migration preview (operator-side, `--dry-run`):** before committing to the real upgrade, run `upgrade-wavefoundry --dry-run` (CLI-only; the MCP `wf_upgrade` tool has no dry-run phase). A pending or refused retained run returns before loading incoming hooks. Otherwise, when the new pack defines `post_extract`, preview invokes it with `ctx.dry_run=True`, which calls migration preview helpers instead of action helpers. No upgrade is applied; preview logs may be written and are disclosed on the final line. The migration report uses `.wavefoundry/logs/upgrade-migration-1.5.0.preview.log`, distinct from the real-run log. It names the proposed file, launcher and settings changes for comparison with a later upgrade. Added in wave `1p3b9` / `1p3b6`.

**Post-upgrade verification (operator):** review `.wavefoundry/logs/upgrade-migration-1.5.0.log` if it exists, confirm each modified file looks correct (`git diff` is the audit tool), and re-run `wf_audit` to confirm lint and dashboard surfaces are clean. The framework's `prepare_council` / `delivery_council` paths exercise the same surfaces; passing through them is the cross-check.

1. Read `seed-020`.
2. Before detecting drift or editing any files, use a **read-only Explore subagent** to map the current actual state of the repository's installed Wave Framework surface: which prompt docs exist, which topical artifact roots exist, which workflow config keys are present, and which wrappers are in place. The exploration lane must not edit files. Use this map as the baseline for drift detection in step 6 — do not rely on assumptions about what a prior init or upgrade produced. This step prevents confusion between stale template expectations and actual installed state.
3. **Version guard:** Read `.wavefoundry/framework/VERSION` (the pack version) and `docs/prompts/prompt-surface-manifest.json` field `framework_revision` (the installed revision). Compare them using semver ordering on `MAJOR.MINOR.PATCH`, ignoring build metadata for precedence. If the pack version is **older** than the installed revision, stop and present a clear warning to the operator: state both versions and require explicit confirmation before continuing — do not proceed silently with a downgrade. If the pack version equals the installed revision, note this and continue (running for drift/alignment only). If the pack version is newer, proceed normally. **Upgrade floor (1.4.0):** when the *installed* revision is below 1.4.0 (or unparseable), the automated path prints a WARNING and proceeds — it does not block. Migrations for transitions older than 1.4→1.5 have been pruned, so a jump from below the floor may skip an intermediate migration; verify the result or upgrade in steps. Multi-version skips are otherwise supported (e.g. 1.4.x → 1.6 in one run); only downgrades require confirmation.
4. Use `seed-150` for targeted or full refresh. When invoked as `Upgrade Wavefoundry` (rather than a targeted reindex), default to **`full` scope** in `150` so the holistic project state evaluation in task 2 runs — this ensures the upgrade reflects how the project actually exists today, not just framework-level drift. Explicitly run `150` task 2 across all dimensions: source module structure, dependency graph, build/test procedure currency, security surface, quality posture, reliability, behavior contract currency, missing-docs gaps, contribution workflow, thin pointers, repo profile archetype, and license compliance. Explicitly run `150` task 12 so that behavior contract gaps and divergence found in task 2 are acted on — not just noted — before the upgrade closes.
   As part of that full refresh, run the same public `wf render-surfaces` operation used by setup. It must invoke `reconcile_review_protocol_surfaces(repo_root)` and verify the typed carrier registry after pack adoption, including missing-carrier creation from installed seed 239, Review-wave/Create-wave surfaces, and same-pass reconciliation of newly-created canonical Investigator wrappers. The owned marker section may be replaced; project-authored content outside it must survive unchanged. Investigator, conditional docs-contract/release reviewers, and arbitrary native wrappers remain existing/enabled-only. Upgrade installs the external-ledger writer/readers and carrier wording prospectively; it must not enumerate, parse, migrate, or rewrite historical target-project waves. A subsequent public `wf_create_wave` is the proof that new wave state uses only sibling `events.jsonl` authority.
5. If the repository still uses the legacy framework or has stale post-init migration drift, apply `seed-220` without redefining baseline-wave semantics.
6. Validate the installed repo-local Wave Framework surface and detect drift across:
 - public prompt docs (including `implement-spec`, `implement-wave`, `plan-spec`, `review-plan`, and `index` vs current `seed-100` guard requirements)
 - `docs/prompts/upgrade-wavefoundry.prompt.md` vs seed-160 storage recovery guidance on every upgrade, including unchanged-seed/same-version retries (merge contract in step 8)
 - topical artifact roots and refreshable docs with regeneration paths
 - workflow config schema
 - agent entry files and native wrappers (including **Git commits (operator-owned)** and **Implementation guard** presence and thin-pointer alignment vs `seed-050`)
 - persona docs, including operating identity, salience triggers, and memory responsibilities
 - factor-review policy and factor-review history
 - framework upgrade note: when the pack moves factor docs to `docs/agents/factor-<nn>-<name>.md` or introduces `Category:` dashboard grouping, reconcile the canonical docs and regenerate wrappers instead of treating `.claude/agents/` as the source of truth
 - wrapper paths and tracking expectations
 - stale legacy prompt or framework references
 - source module structure vs `docs/repo-index.md` (new modules, removed modules, new entry points, new public API surfaces)
 - dependency graph changes that affect security surface, architecture docs, or factor applicability
 - build and test procedure currency vs `docs/contributing/build-and-verification.md`
 - security surface vs `docs/SECURITY.md` and `docs/architecture/threat-model.md`
 - quality posture vs `docs/QUALITY_SCORE.md` and actual linting/analysis config
 - reliability and performance vs `docs/RELIABILITY.md` and `docs/architecture/performance-budget.md`
 - behavior contract currency against maintained contract indexes and their authoritative pages
 - missing-docs list currency vs actual code coverage
 - contribution workflow and governance vs `.github/` config and `CODEOWNERS`
 - thin pointer and platform surface completeness across all entry files
 - repo profile archetype and project identity drift in `docs/repo-profile.json`
 - operating-memory drift: surfaces still teaching journal capture or distillation, missing salience triggers, missing memory governance, or stale role/persona memory responsibilities (durable capture is typed memory candidates plus close-time validation)
 - license and compliance implications of new dependencies
7. Before editing broad framework-maintenance surfaces (the shared pack, repo-local prompt docs, `AGENTS.md`, hook configuration, or prompt-surface manifests), stop and present a concise patch plan naming the intended file edits, protected surfaces, delegated read-only vs write-owning lanes, and verification gates. Do not start broad edits until the operator confirms that plan.
8. Regenerate or normalize:
 - In `AGENTS.md`, backfill `## Git commits (operator-owned)` per seed 050 if missing or stale. Preserve project guidance. Agents must not run `git commit` unless the operator explicitly instructs them to finalize the reviewed scope in the **current** request.
 - `AGENTS.md` and thin pointers so **Implementation guard (product code)** matches `seed-050` when the repo ships product code; backfill when inventory or repo-profile indicates implementation directories but the section is missing
 - `AGENTS.md` so the **Stage Gate (repository code)** and **Implementation guard (product code)** remain **two separately named sections** matching `seed-050`; if a prior install consolidated them into one combined gate section/table, restructure back to the two named headings while preserving each gate's documented preconditions verbatim. These headings are a fixed cross-document contract (the one carve-out from the general preserve-repo-grown rule).
 - `AGENTS.md` so **Codebase and documentation questions (auto-Investigate)** and **Agent platform routing** match `seed-050`; run `wf render-surfaces` (includes `render_agent_surfaces.py`) when `docs/agents/investigator.md` exists to refresh tier-2 marker blocks and tier-3 native surfaces
 - `AGENTS.md`, `docs/contributing/build-and-verification.md`, implementation prompts, and canonical implementer guidance so the docs-feedback cadence matches seeds `050` / `080` / `090` / `100`: automatic incremental changed-set lint during routine edits; full docs validation at explicit handoff/validation and lifecycle, install, or upgrade boundaries; explicit gardener paths for untracked docs that need stamping
 - `AGENTS.md`, `docs/prompts/index.md`, and `docs/prompts/prompt-surface-manifest.json` so **`Review memories`** is discoverable after upgrade (retain **`Memory review`** only as a human-readable alias; keep only the canonical phrase in the manifest). Merge the exact entry into each surface without replacing repo-grown additions.
 - **Backstage/TechDocs baseline (wave 1vj4e).** The upgrade does **not** generate `catalog-info.yaml`, `mkdocs.yml`, or `docs/index.md` and never rewrites them: nothing about them runs in the pipeline, in `wf render-surfaces`, or in setup. Point operators at **Refresh TechDocs** (`docs/prompts/refresh-techdocs.prompt.md`; alias **Author TechDocs**; the doc-gated `wf-techdocs` skill), which runs the baseline (`wf_techdocs_baseline` over MCP, the CLI dispatcher `./.wavefoundry/bin/wf techdocs-baseline` as the fallback) missing-only and is safe to rerun: existing files are preserved byte-for-byte, each generated file carries a one-line generated-by stamp (not a review-protocol marker; nothing to repair or re-render), the command runs only when `docs/references/project-overview.md`, `docs/ARCHITECTURE.md`, and `docs/prompts/index.md` exist, and when the trio is mixed (some files generated, some project-owned) it prints one `techdocs-baseline: WARNING` naming the project-owned files (the `--json` envelope carries the same `partial` record) without claiming the mixed result is a validated site. Make **Refresh TechDocs** discoverable in `AGENTS.md`, `docs/prompts/index.md`, and the manifest like **Review memories** above. On the upgrade that first ships seed `178`, backfill `docs/prompts/refresh-techdocs.prompt.md` per `seed-100` and then run `wf render-surfaces` **again**, because the render passes at steps 2 and 4 of the agent procedure below ran before that prompt existed and the doc-gated `wf-techdocs` skill renders only once it does. After an upgrade, `wf_techdocs_audit` (CLI dispatcher `./.wavefoundry/bin/wf techdocs-audit`, native Windows `.\.wavefoundry\bin\wf.cmd techdocs-audit`) is the safe read-only check: it reports the publication boundary, the nav targets, links that escape that boundary and the audience invariant, and writes nothing. A new MCP tool appears to a host only after a reconnect, so use the CLI until then (wave 1vqqi).
 - **Managed shortcut rows and render failures.** During the editing pass, merge the two seed 160 sections **If the installed runner rejects a managed shortcut row** and **Preview limits and recovery after a render failure** into the local upgrade prompt. Keep project guidance and renderer-owned regions intact. Update stale policy pointers and merge only the changed journal tag description from seed 211 and the skill usage note from seed 100 where applicable.
 - **Storage recovery guidance in existing upgrade prompts (seed 160).** On every upgrade, including same-version retries, compare the existing `docs/prompts/upgrade-wavefoundry.prompt.md` with freshly extracted `160-upgrade-wavefoundry.prompt.md` § Local semantic storage conversion, even when the pre-apply diff reports no seed change. Retain the read-only pre-apply seed diff as context, but check the destination itself for previously missed guidance. During the agent editing pass, reconcile during the same installing run: restart checkpoint and retained CLI continuation; `--rebuild-storage` and its MCP-before-pause/CLI-after-pause boundary; package identity and receipt prohibitions; older-reader device-drift diagnosis and reviewed operator-assisted repair (including stop conditions and preservation); publication/verification gate before cleanup; and the unified index database contract (one `index.sqlite`, the versioned receipt and its protocol floor, the source graph rebuild, inventory-gated cleanup and forward-only recovery). Preserve project-only additions, metadata and all renderer-owned marker regions; merge only missing or stale storage guidance outside those regions, and never replace the project-owned prompt as a whole. If no prior storage section exists, add a single section at an unambiguous location; already-current guidance remains unchanged. If the old clause or insertion location cannot be identified uniquely, or local wording conflicts with the new contract, stop and present the conflict to the operator rather than guessing or overwriting it. Re-run `wf render-surfaces` and the docs gate after the merge; rendering alone does not reconcile project-authored prose.
 - **Install reliability guidance.** Merge **Setup on a new machine or after a pull** into both local prompts and root `AGENTS.md`. Merge the current seed-011 pre-Python diagnostic and seed-012/100 partial-install resume instructions into existing install/upgrade prompts and root `AGENTS.md`, preserving project-authored prose. For renderer-owned upgrade-policy regions, invoke `wf_sync_surfaces(mode='run')` when MCP is available, or `wf render-surfaces` from CLI, after required sources exist; empty markers are not completion. Do not hand-copy the renderer's block, alter permission allowlists through sync, or treat a failed docs gate as a completed install. The source repository alone opts into `docs_lint.framework_internal_constants`; never seed that key into consumers or make project posture docs copy framework model/chunker facts.
 - **Changed Refresh TechDocs instructions (seed 178).** Keep the read-only pre-apply seed diff through the installing run. If it reports `178-refresh-techdocs.prompt.md` changed, merge the changed canonical clauses into the existing `docs/prompts/refresh-techdocs.prompt.md` during the same installing run, after extraction makes the new seed available. Preserve project-only additions and metadata; never replace the project-owned prompt as a whole. If the prior canonical clause cannot be identified uniquely, or local wording conflicts with the new invariant, stop and present the conflict to the operator instead of guessing or overwriting it. After the merge, run `wf render-surfaces` again so doc-gated skills and other generated agent surfaces see the reconciled prompt.
 - **Plan arc instructions (seed 171).** Resolve the `plan-arc` command, prompt and skill from the active vocabulary profile (default `docs/prompts/plan-arc.prompt.md`). Stable `171-plan-initiative.prompt.md` now authors Plan arc. Retain the pre-apply changed-seed list and old canonical text. The renderer may move a manifest-registered legacy `docs/prompts/plan-initiative.prompt.md` byte-for-byte to the active path; this migration does not merge its prose. If an unregistered legacy prompt exists, inspect it before creating anything: preserve its local additions and reconcile it into the active prompt. If both copies exist or ownership is unclear, resolve that conflict before retiring either; never overwrite a divergent copy or claim complete reconciliation. Missing prompts are authored through seed100. When seed171 is added or changed, compare old/new guidance with the project prompt and merge changed clauses during this installing run, preserving compatible local policy, metadata and unrelated content. Replace the response-only default with the optional durable record and preserve explicit read-only use. Carry the active Arc/Epic naming, shared ID/path convention, linked wave evidence and no new lifecycle authority. Missing old text, ambiguous placement or conflicting local policy stops the affected merge with the unresolved difference reported. Update catalog/manifest/AGENTS and affected references, retain Plan initiative as a compatibility phrase where unambiguous, then render the thin skill and run the docs gate. A current prompt needs no edit. This is agent prose reconciliation; rendering never performs that merge. Neither operation runs Plan arc, creates records or silently renames existing arc documents. Record migrations require explicit direction, retain IDs/content and repair links. Teach the stock Arc → Wave → Spec hierarchy using the active profile’s nouns. Preserve the Plan initiative alias and project-authored paragraphs when reconciling this clause.
 - **Changed Envision instruction set (seed 179 and phase companions).** Keep the read-only pre-apply diff and retained old canonical text through the installing run. The explicit source/destination family is:

   | Canonical source under `.wavefoundry/framework/seeds/` | Project-owned destination |
   | --- | --- |
   | `179-envision-project.prompt.md` | `docs/prompts/envision-project.prompt.md` |
   | `envision/research.prompt.md` | `docs/prompts/agents/envision/research.prompt.md` |
   | `envision/revision.prompt.md` | `docs/prompts/agents/envision/revision.prompt.md` |
   | `envision/review.prompt.md` | `docs/prompts/agents/envision/review.prompt.md` |
   | `envision/delivery.prompt.md` | `docs/prompts/agents/envision/delivery.prompt.md` |

   After extraction, process added, modified or removed members during that same installing run, including companion-only changes when seed179 is unchanged. Read exact file paths, not nonrecursive bare-name lookup. Compare old/new canonical instructions and local content across the family; a monolithic old core may supply the prior version of a now-separate clause. Move compatible project additions with their clauses to the corresponding local companion, preserving metadata, unrelated content and explicit local policy. Remove the superseded inline rule only when its successor and customization are safely preserved, so successful moves leave one procedural owner. Never replace a project-owned file wholesale. For removed members, reconcile callers and successor instructions first; preserve unique local content and surface ambiguous retirement rather than deleting it blindly.

   If local policy contradicts incoming rules (including explicit artifact/evidence-location policy), old canonical spans cannot be distinguished from edits, or placement/retirement is ambiguous, stop that affected merge and present the conflict without overwriting disputed content. Preserve compatible completed work but report partial reconciliation as incomplete. Backfill missing members through seed100's missing-only path. On every partial-install/retry, inspect actual family completeness, readable companions, core references and moved-clause ownership even with an empty or unavailable prior diff; neither proves earlier reconciliation. Missing/unreadable required guidance or unresolved conflict prevents a completion claim. When prior text is unavailable, merge only provably safe missing guidance and expose the remaining uncertainty. Repetition of a current reconciled set makes no changes.

   Reconcile accurate Envision catalog entries from seeds050/100 without registering helpers or duplicating workflow in skills. Rerun `wf render-surfaces` (MCP `wf_sync_surfaces(mode='run')`) and the docs gate after the agent merge. Existing packaging/extraction delivers canonical companions; no new loader is needed. Setup/rendering alone does not merge authored prose. Upgrade never runs Envision or creates/alters actual vision, research or review outputs.
 - **Changed briefing-loop carriers.** Retain the read-only pre-apply change evidence for the seeds and install baseline through the installing run. After extraction, reconcile each changed source into its destination during the same installing run:
   - `170-plan-spec.prompt.md` -> `docs/prompts/plan-spec.prompt.md`: Brief before drafting, including its conditional adopted-vision planning bridge: explicit project designation or operator direction rather than Git tracking; discovery-only root fallback with notices only when relevant; selective reading with consequential reference-following; relevant horizon/outcome and prerequisites in existing Product Intent or requirements, without redirecting the request; normal no-vision/no-fit paths and operator-owned conflicts. Preserve the rule that delivery evidence informs progress but only an Envision revision or explicit operator edit records it in the vision. Reconciliation neither runs Envision nor writes any vision or review artifact; carry the Code-grounded authoring block, including its Mechanism efficacy bullet, with the same text under the same heading. Carry seed 170’s caller comparison from the divergent pre-plan into the selection step, including its routine-work exception. Preserve the conditional supplied-initiative bridge: check the requested contribution and consequential prerequisites against current sources, without redirecting work or adding an initiative prerequisite.
   - Seeds 225, 215, 237 and 007 -> `docs/agents/specialists/red-team.md`, `docs/agents/specialists/council-chair.md`, and the profile-resolved Council review, Prepare and Review prompts: the council-adversarial-primer's fixed `efficacy_replay` output and each seat's obligation to engage with it.
   - `175-review-plan.prompt.md` -> `docs/prompts/review-plan.prompt.md`: Compare the draft with its brief, including permission to consult Rationale as reference.
   - `180-implement-spec.prompt.md` -> `docs/prompts/implement-spec.prompt.md`: Readback before editing.
   - `.wavefoundry/framework/install/lifecycle-prompts/implement-wave.prompt.md` -> `docs/prompts/implement-wave.prompt.md`: Readback before editing.
   - `.wavefoundry/framework/install/plan-template.md` -> the project-local `plan-template.md` under the declared plans root: reconcile Product Intent (beneficiary, observable before/after outcome and material boundaries) and the AC evidence direction, preserving custom prose. `new_change` prefers this project template; updating only the shipped fallback does not deliver the contract to existing targets.
   - Seeds 100/110 and `create-wave` install baseline -> the profile-resolved Create wave prompt: use Objective for the shared outcome, with no second wave intent section.
   - Seed 175 and `review-plan` baseline -> the profile-resolved Review plan prompt: compare Requirements, ACs and Scope with intent in the existing review.
   - Seed 209 and `prepare-wave`/`review-wave` baselines -> the profile-resolved Prepare/Review prompts and `docs/contributing/review-and-evals.md`: assess intent and complexity, runtime cost and operator burden in existing lanes; the council-chair's `intent_fit` statement among the readiness verdict conditions (seed 215); and a Review wave step that drafts one dated `Intent outcome:` paragraph in the existing exact `## Review Checkpoints` section, never a second one, on every delivery review. Assign the independent check to `qa-reviewer` when it is in the current required delivery roster; otherwise assign one reviewer already in that roster. If the roster is empty, record `No independent delivery-lane intent check ran` in `## Review Checkpoints`; do not add a lane or claim an independent check occurred. The assigned reviewer independently confirms or corrects whether the delivered work achieves each admitted change's Product Intent and the wave Objective, citing delivery evidence and material limitations, whether or not delivery Council is required. A required delivery Council judges the same draft using the assigned reviewer's assessment when available. Preserve typed council approvals that require `evidence.intent_fit` (an upgraded server refuses a council approval without it and names the field and its values). Keep the current verdict and its qualifications under `### Current delivery assessment`, with history in a sibling subsection.
   - Seeds 209, 213 and 229 -> the project's security reviewer and security engineer role docs (`docs/agents/security-reviewer.md` and `docs/agents/specialists/security-engineer.md` by default), outside their renderer-owned marker regions: the credible-threat gate's rule that an unknown factor is not an absent factor, as a one-sentence summary pointing to seed 209.
   - Seed 190 and `close-wave` baseline -> the profile-resolved Close wave prompt: explicitly authored `Intent outcome:` in exact `## Review Checkpoints`, with evidence and limitations preserved by the summary composer, citing the plan's measure of success when one exists. Keep the current verdict and its qualifications under `### Current delivery assessment`, with history in a sibling subsection.
   - Merge this guidance into customized Review and Close prompts, preserving project instructions. The upgrade refreshes in-flight managed review tables before the docs gate, including on `wf upgrade --resume-after-gate`. Preserve archived summaries and review ledgers.
   - Seed 240 and `memory-review` baseline -> `docs/prompts/memory-review.prompt.md`, and seed 190 and `close-wave` baseline -> the profile-resolved Close wave prompt: the memory keep rule. A keep or reactivation of an active record needs a single-line `check_note`, a keep is refused while a target is unresolved, and promoting a candidate needs neither. A copy that upgrade replaces itself as an unedited lifecycle prompt needs no merge; merge the rule into every copy left in place: an edited copy, a copy with an unknown baseline, a symlinked copy, or a copy that changed after the comparison.
   Apply these changes prospectively and clarify intent during material revisions; do not bulk-edit existing waves/plans, rotate other receipts or rewrite closed records/ledgers. Follow declared layout and vocabulary. These are agent-assisted edits, not a mechanical template rewrite; add no broad history scan, index pass, source/profile qualification, model work or evidence sidecar.
   Merge only changed authored clauses, preserving project additions, metadata, and every renderer-owned marker region. For newly added guidance, verify a unique insertion location and absence of conflicting local instructions. If the old clause or insertion location is ambiguous, or local intent conflicts, stop and present the conflict to the operator. Never replace a whole destination or silently omit a changed mapping. Missing-only baseline rendering does not update existing authored prose; run `wf render-surfaces` after reconciliation for the regions it owns.

 - **Changed Prepare Serialization Points carrier.** When `170-plan-spec.prompt.md` changed, or the freshly extracted `.wavefoundry/framework/install/lifecycle-prompts/prepare-wave.prompt.md` carries Serialization Points grammar absent from the existing destination, merge only that grammar into the project-authored prose of `docs/prompts/prepare-wave.prompt.md`. Preserve its metadata, all other project prose, and every renderer-owned marker region; the final `wf render-surfaces` pass remains responsible for those managed regions. Never replace the carrier as a whole. If the prior project-authored clause cannot be identified uniquely or local wording conflicts with the new grammar, stop and present the conflict to the operator instead of guessing or overwriting it.
 - **Profile key preservation.** Accept either `code_pattern` or `code_patterns` in an existing operator-authored profile; never rename the key during upgrade. New profiles follow seed 030.
 - **Implement template MCP guidance.** Reconcile the implement prompt's host-conditional MCP block for existing targets: pre-edit memory briefing, full docs validation at completion, and role-typed or MCP-first-briefed code delegation; hosts without MCP use the repository fallback. The packaged template itself is missing-only and reaches new prompts, not existing ones.
 - **Changed contribution-workflow carrier.** When seeds `170` or `190` changed, merge their AC-locality and advisory-sensor clauses into `docs/contributing/change-workflow.md`. Preserve project-only content and metadata; never replace the carrier as a whole. If the prior canonical clause cannot be identified uniquely or local wording conflicts with the new contract, stop and present the conflict to the operator instead of guessing or overwriting it.
 - **Changed project-owned review carriers.** When seeds `170`, `180`, `190`, `209`, `214`, `221`, or `239` changed, merge their relevant workflow and reviewer-contract clauses into the existing project-owned carriers: `docs/prompts/plan-spec.prompt.md`, `docs/prompts/implement-wave.prompt.md`, `docs/prompts/review-wave.prompt.md`, `docs/prompts/close-wave.prompt.md`, `docs/agents/architecture-reviewer.md`, `docs/agents/code-reviewer.md`, `docs/agents/qa-reviewer.md`, `docs/agents/wave-coordinator.md`, and `docs/contributing/review-and-evals.md`. This reconciliation includes the AC-locality advisory sensor, the landing and external-blocker rules, frozen-tree review briefs and mutation tables, and Review Artifact Discipline. Preserve project-only content and metadata, preserve historical review artifacts, never replace a whole carrier, and stop for operator resolution when the old canonical clause is not unique or local wording conflicts with the new contract.
 - **Engineering decisions in existing roles.** When their sources change, merge seed 180’s new-code comments guidance into the implementer role, seed 213’s protected-operation check into the security reviewer, seed 214’s contested ownership comparison into the architecture reviewer and seed 221’s comment check into the code reviewer. Include corresponding agent prompt bodies when present. Use the project’s active role paths, preserve local instructions and managed regions, and surface conflicting local policy before changing it.
 - **Changed performance-reviewer guidance.** When seed `212` changed, merge its changed guidance into the existing `docs/agents/performance-reviewer.md` and the optional `docs/prompts/agents/performance-reviewer.prompt.md` when present. Replace inherited Wavefoundry-specific review sections with the target project’s own evidenced hot paths; preserve project additions and metadata. Language-specific sections copied from the seed apply at review time, not generation time. Never replace a whole carrier; if inherited text cannot be identified uniquely or project wording conflicts, present the conflict to the operator.
 - **Changed builder guidance.** When seed `222` changed, merge its changed guidance into the existing `docs/agents/software-engineer.md`, including all-stacks guidance and the blocks for each detected substantial language that has one. When seed `180` changed, merge its changed implementation guidance into the existing `docs/prompts/implement-spec.prompt.md`; the existing review-carrier rule covers implement-wave. These are existing-document merges, not missing-only creation. Preserve project additions and metadata, never replace a whole carrier, and present ambiguous inherited text or local conflicts to the operator. Resolve renamed destinations through the recorded distribution prompt names.
 - **Feature-to-change prompt rename (wave 1zyc5).** Plan and Implement were renamed to **Plan change** and **Implement change**, the single-change closure prompt was retired in favor of **Close change** (one change, backed by `wf_close_spec`) and **Close wave** (the only wave close), and the planning skill became `wf-plan-change`. Seed-only sentence (do not copy it into `docs/prompts/upgrade-wavefoundry.prompt.md`; there it reads "the retired feature-named prompts and skill; the upgrade scan names each file it finds"): the retired names are `docs/prompts/plan-feature.prompt.md`, `docs/prompts/implement-feature.prompt.md`, their `docs/prompts/agents/` bodies, `docs/prompts/finalize-feature.prompt.md` and its agent body, the skill `wf-plan-feature`, and the shortcuts **Plan feature**, **Implement feature** and **Finalize feature**. After `wf render-surfaces`:
   - The plan and implement prompts (and their agent bodies) have moved byte-for-byte to their current default names (`plan-spec` and `implement-spec`; see **Spec-named lifecycle prompts** below) and the manifest entries are rewritten; the retired skill files are removed and `docs/prompts/close-spec.prompt.md` is materialized missing-only. When both an old and a new prompt exist, or an old path is a symlink, the render stops before writing anything; merge the old prompt's project prose into the new one, remove the old prompt, and rerun. When the installing upgrade ran old renderer code, rerun `wf render-surfaces` to complete the move.
   - Edit the moved prompts' authored prose (titles, shortcut lines, cross-references) to the current names (**Plan spec**, **Implement spec**, **Close spec**); the move never rewrites content.
   - For each retired closure prompt the reconcile scan reports by file identity, merge any unique project guidance into `docs/prompts/close-wave.prompt.md` or `docs/prompts/close-spec.prompt.md`, then remove the retired file. Never delete a customized prompt without that merge.
   - The render reports each markdown link that still targets a moved prompt as `file:line`, and the reconcile scan reports the same links. Edit each reported link to the new path, then rerun the docs gate. The render report also covers wave records, memory files, and other history records, which the reconcile scan skips; repair each such link, including in history records, by updating only the link path and leaving the surrounding text unchanged.
   - `.claude/agents/investigator.md`: the renderer refreshes the body and replaces a `description:` line that equals a previously shipped Investigator description. A customized description is kept; when the scan flags it for the old phrase, edit that one line to the new phrase (**Plan spec**) and keep every other frontmatter key.
   - Repair every other reconcile finding for these names in live docs.
 - **Distribution prompt names.** The lifecycle prompt names in the seeds (file names, headings, `Shortcut:` lines and skills) are framework defaults. A distribution may rename the tier-named lifecycle prompts through its vocabulary profile. The renderer moves default-named prompts and their agent bodies byte-for-byte to the profile's names and records the applied names under `prompt_names` in `docs/prompts/prompt-surface-manifest.json`. When that key is present, author or reconcile each listed prompt at its listed name: the file, its heading, its `Shortcut:` line (the shortcut its `public_prompt_surface` entry records), its `docs/prompts/index.md` row and its `AGENTS.md` shortcut row; otherwise use the defaults. Repair each reconcile finding that names a default prompt path, skill or shortcut.
 - **Spec-named lifecycle prompts.** The five change-named lifecycle prompts now default to spec names: **Plan spec**, **Add spec to wave**, **Remove spec from wave**, **Implement spec** and **Close spec**, at `docs/prompts/plan-spec.prompt.md`, `add-spec-to-wave.prompt.md`, `remove-spec-from-wave.prompt.md`, `implement-spec.prompt.md` and `close-spec.prompt.md`, with their agent bodies under `docs/prompts/agents/` and the skills `wf-plan-spec` and `wf-close-spec`. After `wf render-surfaces` moves the prompts byte-for-byte to these names, edit each moved prompt's authored title and `Shortcut:` line (the new phrase first, the earlier phrase as its alias), its `docs/prompts/index.md` row, its `AGENTS.md` shortcut row, and every other mention that the render's link report or a search finds for an earlier phrase (**Plan change**, **Add change to wave**, **Remove change from wave**, **Implement change**, **Close change**), an earlier `-change` prompt path, an earlier skill name (`wf-plan-change`, `wf-close-change`) or an earlier seed file name (`170-plan-change.prompt.md` and `180-implement-change.prompt.md`, now `170-plan-spec.prompt.md` and `180-implement-spec.prompt.md`). A seed file name written as inline code is not a link, so the docs gate and the link report do not flag it: search for both names and repoint each mention. The renderer never rewrites content, and the earlier phrases stay valid aliases meanwhile and afterwards. A distribution that renames these prompts keeps its own names: follow its recorded `prompt_names` as above.
 - tracked platform hook/config surfaces via `wf render-surfaces` so generated hook entrypoints stay aligned with the current framework contract
 - **per-area `AGENTS.md` for major subsystems** — when the repo has a codebase map but its major areas/deployable units lack an `AGENTS.md`, author a concise grounded one per `seed-030` (purpose + conventions + gotchas + entry points; major areas only; evidence-grounded; no boilerplate; **never overwrite** an existing file), so existing installs gain the codebase map's content lever, not just fresh ones
 - repo-local prompt docs
   - `docs/agents/investigator.md` — Investigator role doc (`seed-211`); backfill when missing, regenerate when stale. Ensure it carries `Role: investigator` so it appears in the dashboard Agents panel. When `seed-211` changed (e.g. multi-angle research protocol: Question Decomposition, Hypothesis Check, null-result surfacing), regenerate from the updated seed and update `Last verified`.
   - `docs/agents/specialists/council-chair.md` — Wave Council role doc (`seed-215`); regenerate when present and stale. The council protocol evolves across versions: Phase 2 seat instructions may be restructured (numbered steps, pre-primer independence discipline), synthesis may gain new required steps (Recommendations Verdict table with red-team closing reconciliation, pre-primer read quality check, output verbosity guidance). Regenerate whenever `seed-215` changed.
   - **Council role rename.** The council moderator role is `council-chair` (seed `215-council-chair.prompt.md`); its earlier name was `wave-council`. The render moves an existing `docs/agents/specialists/wave-council.md` to `docs/agents/specialists/council-chair.md`, and the native wrappers `.claude/agents/wave-council.md` and `.codex/skills/agent-role-wave-council/SKILL.md` to their `council-chair` paths, byte-for-byte, then reconciles the moved doc's managed region. When both the old and the new path exist the render stops, reports the pair and changes neither: merge any project-authored prose into the new file, remove the old one and rerun. The moved doc keeps its `Role: wave-council` line, which docs-lint accepts; edit it and the doc's authored prose to `council-chair` when convenient. After a confirmed role move, the render automatically repairs supported local inline and reference-link destinations in current project Markdown under `docs/` that resolve exactly to the moved path, preserving surrounding content and destination suffixes. It excludes journals, snapshots, configured live/archive wave roots and staged-plan roots, reports and ADRs; their links remain unchanged and are not reported by this role migration. Visible unsupported, ambiguous or unrelated old-role destinations in eligible documents remain unchanged and are reported as `file:line` for manual review. Dry-run preview reports planned moves and link edits without writing; rerun repairs remaining eligible links after an interrupted move when the new document confirms its role identity, and a completed rerun produces no additional edits. Approvals recorded by `wave-council` stay valid, `wf_review_event` approvals naming `wave-council` are recorded as `council-chair` with an `actor_alias` notice, `wave_review` accepts either moderator role, and `moderator_role: wave-council` in `docs/workflow-config.json` is read as written.
   - `docs/agents/specialists/archetype-council.md` — Archetype Council role doc (`seed-236`); regenerate when present and stale. Same protocol evolution applies: axis-declaration sequencing, null-finding requirements, Recommendations Verdict table, falsification check, output verbosity. Regenerate whenever `seed-236` changed.
 - `docs/prompts/agents/` prompt bodies when the repository keeps checked-in project-context/planning helper prompts; these are optional non-public helpers (per that directory's README), so reconcile each body only **when present** — absence is a valid state, never a backfill obligation:
   - `docs/prompts/agents/performance-reviewer.prompt.md` (`performance-reviewer` lane — `seed-212`)
   - `docs/prompts/agents/security-reviewer.prompt.md` (`security-reviewer` lane — `seed-213`)
   - `docs/prompts/agents/architecture-reviewer.prompt.md` (`architecture-reviewer` lane — `seed-214`)
   - `docs/prompts/agents/code-reviewer.prompt.md` (`code-review` lane — `seed-221`)
 - **Senior builder specialist evaluation (seeds 222–224):** Read `docs/repo-profile.json` archetype and stack evidence to decide which lanes are relevant, then generate the matching role docs via `seed-050` / `render_agent_surfaces.py`:
   - `docs/agents/software-engineer.md` (`seed-222`) — relevant when the project ships backend/API/service code; generate when stack evidence confirms and the role doc is absent.
   - `docs/agents/frontend-developer.md` (`seed-223`) — relevant when the project has a UI layer or `design_system.design_evidence.detected` is `true`; generate when evidence confirms and the role doc is absent. Verify `docs/workflow-config.json` `design_system_policy` is present (backfill with `"evolvable"` if not).
   - `docs/agents/data-engineer.md` (`seed-224`) — relevant when the project has SQL schemas, migrations, ETL pipelines, or data-contract surfaces; generate when evidence confirms and the role doc is absent.
   - For each generated role doc, verify `docs/prompts/implement-wave.prompt.md` (or the local equivalent) references builder-lane selection so the coordinator allocates work from repository evidence, not habit.
 - **`red-team` role doc (seed-225):** `red-team` is a universal specialist whenever Wave Council is enabled. When council is enabled:
   - Generate `docs/agents/specialists/red-team.md` (or `docs/agents/red-team.md`) from `seed-225` if absent — the role doc must always be present and invokable.
   - Leave `fixed_seats` and `rotating_seat_policy` configuration to the project; do not add or remove `red-team` from council seats without operator instruction.
 - workflow config schema
 - `docs/workflow-config.json` `design_system_policy` — backfill when absent using `{"governance": "evolvable", "notes": "..."}`. The `"evolvable"` default is safe for all existing projects: it enforces no gate and allows design-system surfaces to evolve within normal implementation scope. Only set to `"read-only"` or `"review-governed"` when the operator explicitly requires protected design-system surfaces.
 - `AGENTS.md` and `CLAUDE.md` gate-tool references — when either file references `wave_open_gate` or `wf_close_wave_gate`, update to `wf_open_gate`, `wf_close_gate`, and add `wf_gate_status` as the read-only gate inspection tool; reconcile against current `seed-050` wording. These surfaces are not regenerated automatically by `render_platform_surfaces.py` so they must be updated explicitly.
 - `docs/plans/plan-template.md` `## Acceptance Criteria` — when the section still uses plain bullet format (`- AC-1: ...`), update to checkbox syntax (`- [ ] AC-1: ...`) so newly scaffolded specs are trackable during implementation. The docs-lint forward contract requires checkbox ACs in wave-admitted specs.
 - `docs/plans/plan-template.md` `## Tasks` — when the section still uses plain bullets, update to checkbox syntax (`- [ ] <step>`) so newly scaffolded specs support live task tracking during implementation.
 - The project-local `plan-template.md` under the declared plans root — reconcile the shipped Product Intent and AC evidence guidance as an agent-assisted merge, preserving project refinements; the missing-only renderer does not update an existing template. New plans state beneficiary, observable before/after outcome and material boundaries; legacy records remain unchanged and closable under existing gates.
 - `docs/plans/plan-template.md` `## AC Priority` — when the section still instructs a Prepare-time fill (placeholder text such as `(Populated at Prepare wave.)`), replace that instruction with a plan-time fill direction: one row per AC, populated with the ACs before the prepare council runs. The table is requirement-bearing and stays in the review-policy digest, so filling it after readiness is recorded supersedes the receipt and lapses the approvals just collected. Keep the placeholder priority row and the `ac_priority_unpopulated` Prepare advisory as the backstop; this migration changes the instruction, not the gate.
 - `.wavefoundry/framework/install/plan-template.md` is the shipped default used by `server_impl._default_template()` and the surface renderer. `wf render-surfaces` materializes `docs/plans/plan-template.md` only when the project copy is absent, stamping `Last verified:` on write; never restore or edit an inline `_default_template()` string, and never overwrite an existing operator template.
 - `docs/plans/plan-template.md` `## Serialization Points` — for an existing operator template, repair merge-safely when the section carries no guidance about lane derivation: Prepare selects automatic review lanes from the explicit repo-relative paths declared there and from nothing else, never from Scope or other narrative. State both declaration forms, because prose declares nothing: a bullet whose content is entirely repo-relative paths, or an explicit `**Review targets (repo-relative paths):**` block whose backtick-quoted entries may contain spaces. State the token grammar too: A declared path token has at least one `/`, so a root-level file (a changelog, a readme) is never a token in either form, and a bullet declares all or nothing in either form, so one such token turns the whole bullet into prose and every other path in it goes undeclared with it. In a bullet a `*` disqualifies the token too; inside the explicit block a span is kept only when its last segment carries an extension or the span ends in `/`, so there a `*` span is accepted as a phantom (a `*.json`, a `dir/*/`) that matches no file and recruits a lane only through a trigger token it happens to carry (a directory prefix, an extension, or a trigger basename), a block holding only phantoms leaves the document declared with whatever roster those triggers recruit (empty when none is a trigger), and any other `*` span turns its bullet into prose. Put a root-level file in its own prose bullet, and declare the directory that holds globbed files. **Any example in the shipped or project template must not itself declare a target**: put it inside a fenced block, or the scaffold ships already in declared mode and every spec created from it is born with a roster its author never chose. Verify separately that the template declares nothing. State plainly that path scoring is a FLOOR and that any lane may additionally be requested by judgment in the wave record's `Requested review lanes`, because architecture, security and performance risk are usually judgment calls no file path expresses. If the template has no `## Serialization Points` section at all, add one before `## Affected Architecture Docs`; without it a spec in this repository can never declare a review target.
 - **No bulk re-authoring of existing specs is required by this migration.** A spec that declares no repo-relative path keeps the previous whole-document scoring, labelled in the receipt as `risk trigger (undeclared targets, whole-document fallback)`, so an un-migrated plan keeps exactly the review coverage it had. Adoption is per DOCUMENT: each admitted change is scored in its own mode and the results union, so migrating one plan never reduces a sibling's review. Declaration is two-tier: a bullet whose content is entirely repo-relative paths, or an explicit `**Review targets (repo-relative paths):**` block whose backtick-quoted entries additionally tolerate spaces. Prose inside `## Serialization Points` declares nothing in either form, including prose written as a bullet and including a sentence inside the explicit block that merely quotes a path. One consequence is worth stating plainly: a plan whose Serialization Points are prose sentences that merely mention paths is treated as undeclared and keeps whole-document scoring, which is more review, not less. An author who wants that plan's precise roster back re-declares it in one of the two forms above, at whatever pace suits them.
 - `docs/references/project-overview.md` when missing or stale
 - `docs/contributing/lifecycle-overview.md` when missing or stale so it stays aligned with `.wavefoundry/framework/seeds/001-framework-lifecycle-overview.md` plus local reviewer/persona policy
 - `docs/prompts/prompt-surface-manifest.json`
 - `docs/agents/session-handoff.md` when missing
 - waves root
 - durable or refreshable seeded docs that were placed in `docs/generated/` instead of their topical home under `docs/`
 - persona docs when evidence requires them
 - role/persona operating identity and salience-trigger sections when the current framework standard requires them and they are missing or stale
 - `factor_review_policy`, including which factors are applicable, whether findings are gating or advisory, and subagent-vs-review-lane behavior
 - `persona_review_policy`, including when user/operator personas are invoked and whether their findings are advisory or gating
 - readiness-review behavior, including whether readiness is required before implementation, auto-runs when missing, and reruns before closure
 - **`lifecycle_id_policy`** in `docs/workflow-config.json` — provisioning and v1→v2 migration are **code, not agent edits**: the automated upgrade flow runs `materialize_lifecycle_policy` (`upgrade_wavefoundry.py` Phase 2c) on every upgrade, which provisions the scheme-v2 policy (epoch = rollout date, offset placed above all scanned existing IDs) when `scheme_version` is absent and leaves an already-v2 block untouched. This editing pass is an **audit only**: confirm `scheme_version: "v2"` is present after the upgrade; if it is somehow absent, run `wf upgrade --materialize-lifecycle-policy` rather than hand-writing any value. **Never hand-edit or overwrite** `epoch_utc`, `offset`, or `scheme_version` once provisioned — issued IDs depend on them. (The retired backfill-a-fixed-default and install-time epoch formulas no longer apply; fresh installs are provisioned automatically by `wf setup`'s first step, with the same command as the recovery fallback.)
 - **`.gitignore` runtime file contract** — `wf render-surfaces` refreshes the canonical managed runtime block on every upgrade and reports tracked files matching those rules, including guards, locks, logs, indexes, recovery assets and package archives. Ignore rules do not untrack existing files. The warning is advisory: review each exact reported path and obtain operator authorization before `git rm --cached -- <path>`; this stops tracking while keeping the local file. Never automatically untrack files or flip guards to resolve a warning. Inspection failures are reported as unavailable, not clean; resolve Git access and rerun `wf render-surfaces`. Reconcile this guidance and the root-installer preservation rule into the project's customized upgrade prompt outside renderer-owned marker regions.
 - **`docs/scan-rules.toml` secrets threshold** — **verify/complete** the project-level scan-rules policy. Note (wave 1p44z): the automated upgrade flow now **materializes this file before the first docs gate** (`upgrade_wavefoundry.py` Phase 2b, `materialize_secrets_policy`) when it is ABSENT, so the common "file missing" case is already handled by the upgrade — this editing-pass step is now an audit that completes the rarer "file exists but lacks the policy key" case and confirms the value. Do not double-write a value the preflight already set. See `docs/references/scan-findings-format.md` for the findings schema, status lifecycle, and the `[policy]` confirmation-threshold contract.
   1. Count unique committer emails in the last 24 months: `git log --format="%ae" --since="2 years ago" | sort -u | wc -l`. Treat 0 on failure. If the result is 0 (no commits in window), fall back to all-time: `git log --format="%ae" | sort -u | wc -l`.
   2. Map to threshold: 0–1 → 1, 2–6 → 2, 7+ → 3.
   3. If `docs/scan-rules.toml` does not exist (preflight materialization was skipped or failed): create it with a `[policy]` section containing `false_positive_confirmations_required = N` and the standard header comment (see `seed-012` step 2.4.3 for the exact template).
   4. If `docs/scan-rules.toml` exists but lacks `false_positive_confirmations_required`: add a `[policy]` section with the computed value; do not disturb any existing `[[rules]]` entries.
   5. **Never overwrite** an existing `false_positive_confirmations_required` value — it may have been set by the operator (or the upgrade preflight) to match the actual team policy.
   6. If the `[policy]` block lacks `confirmation_valid_days`, **add** `confirmation_valid_days = 365` (the expiry-window default that the validator already applies implicitly) with the explanatory comment from `seed-012` step 2.4.3, so the live default is visible and tunable. **Never overwrite** an existing value. Solo maintainers may set `0` to disable the yearly re-confirmation chore.
 - **`docs/references/scan-findings-format.md` reference doc** — refresh it from the shipped framework template `.wavefoundry/framework/docs/scan-findings-format.md` (overwrite; create it if absent). Unlike the `[policy]` value above, this is framework-tracked reference documentation — operators do not hand-edit it — so it should always track the current findings schema, status lifecycle, and `[policy]` contract that the upgraded ruleset ships. Fresh installs provision the same file via `seed-012` step 2.4.2.
 - **`docs/references/install-log-format.md` reference doc** — refresh it from the shipped framework template `.wavefoundry/framework/install/install-log-format.md` (overwrite; create it if absent). Framework-tracked reference documentation (the install-log row format + trustworthy-`[x]`-marker invariant that `seed-011`/`seed-010` reference) — operators do not hand-edit it. Fresh installs provision the same file via `seed-012` step 2.4.
 - **Secrets baseline scan (wave 1p450)** — after the scan-rules policy above is confirmed in effect, run ONE full-repo secrets baseline so secrets in untouched files are classified against the upgraded ruleset (not left to dribble out incrementally across later waves): `wf_scan_secrets(mode="full")` (CLI fallback: `wf secrets-scan --mode full`). Use the FULL entrypoint (`scan_all=True`), **not** the incremental docs-lint path, which scans only git-changed files. Run once per upgrade, before incremental operation resumes; triage the consolidated findings via the security reviewer (seed-213). (Nuance: the MCP subprocess path full-scans on its first run when no prior `scan-state.json` exists, but the docs-lint hook path stays incremental — this baseline is the guaranteed pass that must not depend on incidental first-run state.)
 - `indexing.project_include_prefixes` when the repo intentionally extends the default project semantic index to additional roots; preserve explicit repo-local prefixes and backfill the generic structure when the repo already depends on non-default indexed paths
 - canonical workflow docs and role docs when the current framework standard requires them and they are missing or stale, including `council-chair` when `wave_review` is present or backfilled
 - `docs/ARCHITECTURE.md` and `docs/architecture/{current-state,domain-map,layering-rules,cross-cutting-concerns,data-and-control-flow,testing-architecture}.md` (and `docs/architecture/decisions/template.md` when ADR seeding changed) when `seed-060`, `seed-030`, or repository topology changed; merge with repo-specific depth per `060` guardrails
 - `docs/prompts/pause-wave.prompt.md` when the seed pack’s `seed-100` pause-wave rule changed — verify the standardized handoff structure (Done / Next / Files touched / Test state / Open questions) is present; backfill when missing
 - `docs/prompts/close-wave.prompt.md`, `docs/prompts/agents/close-wave.prompt.md`, and `docs/contributing/review-and-evals.md` (**Wave closure** / docs-contract-at-close) when the seed pack’s `seed-190` or `seed-100` closure expectations have evolved — verify the retrospective step (memory-candidate prompt) and idle handoff update (last-closed-wave summary + Open questions section) are present
 - **AC verification truth hierarchy (seeds 170/180/100):** When these seeds added the checkbox AC contract and truth-hierarchy review language, evaluate local reviewer surfaces:
   - `docs/agents/qa-reviewer.md` — verify the operating identity states that code/tests are the truth source, checked boxes are claims not proof, and the refusal conditions include rejecting unchecked-AC completion claims; backfill from current framework standard when absent.
   - `docs/agents/code-reviewer.md` — verify the review rubric includes a truth-hierarchy note (document is coordination layer, not authority); backfill when absent.
   - `docs/prompts/review-wave.prompt.md` — verify an **AC and Task Verification Truth Hierarchy** section exists defining the three-layer truth stack (code/tests → review evidence → documentation); backfill when absent.
 - other changed upgrade clauses in `docs/prompts/upgrade-wavefoundry.prompt.md` when the seed pack’s upgrade contract changes; storage recovery guidance is checked on every upgrade per the explicit step-8 contract above
 - the `wf` shim pair (`.wavefoundry/bin/wf` + `wf.cmd`) and any legacy **`./package-wave-framework`** repo-root wrapper so the dispatcher routes to the **current** script filenames under `.wavefoundry/framework/scripts/` via `wf_cli.py`, or are retired when packaging is not supported in a target repository. The `wf` shim pair (and any repo-root packaging helper) is **not** overwritten blindly by pack unpack, so reconcile it explicitly during upgrade. Required routing:
 - `wf docs-lint` must invoke `scripts/docs_lint.py`
 - `wf docs-gardener` must invoke `scripts/docs_gardener.py`
 - `wf dashboard` (routed to `scripts/dashboard_server.py`) must work when `scripts/dashboard_server.py` is present in the pack; if the `wf` shim is missing, render it per `seed-152` task 2
 - `./package-wave-framework`, when intentionally retained in a source repository, must invoke `scripts/build_pack.py`

 The `wf` shim pair under **`.wavefoundry/bin/`** dispatches hyphenated subcommands (`wf docs-lint`, `wf docs-gardener`, …) for conventional CLI ergonomics; only the Python module filenames moved to snake_case.
 - `docs/contributing/build-and-verification.md` — ensure a **Git commits** subsection (operator-owned policy, aligned with `050` and `AGENTS.md` → **Git commits (operator-owned)**) exists whenever that file is refreshed; backfill when missing or when `050` changed. Ensure a **Wave framework pack upgrade verification** section exists and matches `seed-040` task 17 (ordered checklist: root zip or manual tree update → **Upgrade Wavefoundry** → docs gate (**agents with MCP:** **`wf_garden_docs`** then **`wf_validate_docs`**; **operators / CI / no MCP:** **`wf docs-gardener && wf docs-lint`**) → diff/commit; cross-links to `docs/prompts/upgrade-wavefoundry.prompt.md` and `docs/prompts/package-wavefoundry.prompt.md` when applicable; step-0 exclusions and product-build N/A note). Note that the framework test suite (`scripts/tests/`, `scripts/run_tests.py`) is a development-only artifact **not included in the distribution pack** — downstream repos must not reference it in upgrade verification steps. Backfill when the repo vendors the pack but the section is missing or stale.
 - `docs/design-system/design-language.md` — backfill when `docs/repo-profile.json` `design_system.design_evidence.detected` is `true` but `docs/design-system/design-language.md` does not exist; use the canonical structure defined in `seed-040` task 13 and re-run `030` design surface scan to gather current evidence before seeding. When `design-language.md` exists but `design_system` in the profile has changed since last verified (check `Last verified:` date in the file vs profile `design_sensitivity` or `ui_roots` changes), flag as stale and prompt the operator to refresh the file before closing the upgrade.
 - **`docs/design-system/` extraction contract backfill (merge-safe upgrade)** — when `docs/design-system/` exists in the target repository, run the extraction contract backfill defined in `seed-040` task 14 and `seed-010` step 8. This backfill is **merge-safe**: never delete or overwrite existing files. Steps:
 0. **Adopt-stability guard (wave `1p799`)** — read the existing `docs/design-system/manifest.json` `sourceStrategy` first. When it is `external-reference` (adopt-in-place), the project deliberately defers to an existing external system: **never convert it back into a mirror.** Do **not** create `tokens/`/`exports/` or the token-build pipeline, do not treat their absence as a gap, and do not change `sourceStrategy`. Backfill only the thin reference index (`manifest.json` with `externalReference`, `source-map.json`, `AGENTS.md`, `gaps.md`, `README.md`) — add missing thin-tree fields/files with null/empty defaults, and verify the `externalReference.tokenSource` still resolves (flag a `meta`-category gap if it no longer does). Skip steps 1, 4, and 5 for an `external-reference` manifest. For all other strategies, proceed with the full merge-safe backfill below.
 1. For each required path in the core tree (see `seed-040` task 14 or `seed-010` step 8 checklist), create the path if it does not yet exist using the stub content defined in those seeds. Never overwrite any existing file.
 2. **Schema-version reconciliation** — read the existing `docs/design-system/manifest.json`. Compare its `schemaVersion` field against the current framework's expected schema version (`"1.0.0"`). Use semver ordering: a manifest `schemaVersion` is stale when it is lexicographically earlier using semver rules (e.g. `"0.8.0"` < `"1.0.0"`). When the manifest's schema version is stale or when required top-level fields are absent, **add** the missing fields with their null/empty defaults (never remove or overwrite existing field values), then append a `meta`-category entry to `docs/design-system/gaps.md`:

 ```
 ### [meta] Schema fields added by upgrade: <comma-separated list>
 **Severity:** nice-to-have
 **Recommended action:** Review added fields and populate as needed.
 ```

 If `manifest.json` does not exist (new install path), it was already created in step 1 with the full stub — no schema reconciliation needed.
 3. **Coexistence rule** — extraction must never rewrite `docs/design-system/design-language.md` or `docs/design-system/index.md` body content. Extraction may only: (a) append a cross-link row to `index.md` listing new extraction artifacts with status `generated`, when that row does not already exist; (b) add a "See extracted contract" pointer at the top of `design-language.md` when that pointer does not already exist. Both operations are idempotent.
 4. **Token-build pipeline backfill (wave `12atj`, merge-safe)** — when `docs/design-system/tokens/` exists: (a) detect `docs/design-system/build.config.json`; **emit the default stub only when absent** (`tool: "style-dictionary"`, `version: "1.0.0"`, the four standard targets — see `seed-040` task 14) — never overwrite an operator's config; (b) create `docs/design-system/bin/build-tokens` when absent and mark it executable; (c) when `manifest.json.validationSummary` lacks the export-parity fields, add `exportsGenerated` (default `false`), `exportsStale`, and `exportsAt` (only after a real build). Instruct the operator to run `docs/design-system/bin/build-tokens` to (re)generate `exports/`; the design-system lint validator warns when `exportsStale` is `true`. Never hand-author `exports/` contents.
 5. **Rollback path** (document in gap log, not automatic) — if the operator needs a clean re-extraction: (a) move the existing `docs/design-system/<subtree>` to a timestamped backup at `docs/design-system/.backup/<ISO-date>/`; (b) regenerate using the seed contract; (c) diff against the backup for review. Record a `meta`-category `gaps.md` entry when a backup is created. Never auto-delete operator artifacts without the backup step.
 - `.gitignore` scoping when broad ignore rules would hide framework-managed files
9. Retire or rewrite stale local prompt/docs references that still point at legacy framework names or obsolete helper surfaces after replacement artifacts are in place. **Delete fully-superseded prompt files** rather than leaving tombstone files with "RETIRED" notices — a tombstone that is no longer needed as a migration alias only adds noise and confusion. A prompt file should be deleted when: (a) a replacement file exists at the canonical path, (b) no live references to the old file remain in AGENTS.md, docs/prompts/index.md, or prompt-surface-manifest.json, and (c) the migration window is over. Remove the corresponding entry from `docs/prompts/index.md` legacy aliases section when deleting tombstones. Also remove any empty legacy workspace directories (`docs/exec-plans/`, `docs/product-specs/`, `docs/gaps/`, `docs/performance/`, `docs/generated/`) that may have been left as shells by the init or a prior upgrade run.
10. **Full index rebuild after `CHUNKER_VERSION` bump:** If the pack upgrade changed `CHUNKER_VERSION` (visible in `.wavefoundry/framework/scripts/chunker.py`), a full index rebuild is required (the `update_index` phase handles this automatically, but you can also trigger it manually). `index_health` will emit a `chunker_version_mismatch` advisory when the index was built with an older version. The default setup path rebuilds docs and code in the foreground so the semantic index is complete when the command returns:
 ```bash
 ./.wavefoundry/bin/wf setup --full
 ```
 On native Windows use `.\.wavefoundry\bin\wf.cmd setup --full`. For access failures follow **Setup on a new machine or after a pull** above. Preserve `--full` on retry.
 Call `index_health()` after setup returns to confirm MCP search is ready. Use `--background-code` or `--background-docs` only when the operator intentionally accepts one semantic layer finishing after the command returns, then call `index_build_status(layer="code"|"docs")` to watch the detached rebuild. See `docs/contributing/build-and-verification.md` **Upgrade rebuild requirement** for full details.

11. Re-run the docs gate (**MCP:** **`wf_garden_docs`** then **`wf_validate_docs`** when attached; **CLI:** **`wf docs-gardener && wf docs-lint`**). **Gate-before-reload window:** when MCP is attached but still running the **pre-upgrade** server impl (the upgrade extracted new code on disk that the in-process server has not loaded yet — i.e. before step 12's reload), prefer the **`wf` CLI docs gate** (`wf docs-gardener && wf docs-lint`) rather than the MCP `wf_validate_docs`/`wf_garden_docs` tools — those would run the stale in-process impl against the new tree. The CLI path is the correct path here, not only a no-MCP fallback; once step 12's reload lands, switch back to the MCP tools. Secret findings are **recorded, not blocking** — see "Secret findings during upgrade" below.

#### Secret findings during upgrade — recorded, not blocking (resolve before `wf_close_wave`)

The upgrade's secrets scan runs in **record-only** mode (wave 1p5pz): a `pending`/`suspected-secret` finding is written to `docs/scan-findings.json` and surfaced as a non-fatal `[secrets]` notice, but it **does NOT fail the docs gate or halt the upgrade**. The upgrade proceeds; secrets enforcement happens at the next `wf_close_wave` (the sole gate). To resolve before your next wave close (`wf_close_wave` hard-blocks on `pending`/`suspected-secret`):

1. **Do NOT** edit the finding away, delete the entry, or hand-edit `docs/scan-findings.json`. Run the **security reviewer Pre-Scope resolution loop** in `213-security-reviewer.prompt.md` to classify each finding.
2. Each entry moves from `pending` → `false-positive` (operator-confirmed safe — clears once it has the `false_positive_confirmations_required` confirmations or a non-empty `override_reason`), `suspected-secret` (needs analysis — reclassify to `false-positive` or `confirmed-secret`), or `confirmed-secret` (a real secret — **non-blocking** but surfaced as a standing reminder at every close; remediate/rotate before distribution). See `docs/references/scan-findings-format.md` for the full schema, lifecycle, and `[policy]` contract.

(A refused retired-sidecar cleanup halts the automated upgrade with a retained `failed_phase=review_sidecar_cleanup` lock: stop the dashboard and every attached host, then re-run the full upgrade. Ordinary lint errors, including a malformed `wavefoundry-ignore` directive, halt with a recoverable `failed_phase=docs_gate` lock; resolve the lint error, then resume **without a destructive re-extract** via `wf upgrade --resume-after-gate` / `wf_upgrade(phase="resume_after_gate")`, which refreshes stale review-status blocks from the ledgers, reruns the docs gate and continues ordinary index publication. That recovery path is not for secret findings — secret findings no longer halt the upgrade.)

12. **Reload/restart MCP and update indexes:** After the docs gate passes, reload the MCP server so the upgraded server code and any newly rendered hook/config surfaces take effect. **Cutover-active runs are the exception:** when this run crossed the 1.15 events-only boundary (the upgrade response reports the suppressed reload and the full-restart instruction), do not reload in-process; fully restart every attached MCP/agent host instead, per the cutover exception in the operator mental model above. On ordinary runs, use the MCP call first:
 ```
 wf_reload_mcp()
 ```
 This reloads the implementation module in-process AND re-registers the FastMCP tool surface so parameter schemas, response shapes, and tool function callables land in the registry — no full server restart required for those (wave 131bt — 131d8). Server-side registration does not prove that the attached client adopted the new list, and a model invocation already in flight may retain the tool schema captured at the start of that turn.

 **Tool-list changes propagate via `notifications/tools/list_changed`** (wave 131bt — 131bu). When `wf_reload_mcp()` detects that a tool was added or removed, or that any tool's docstring changed between the pre-reload and post-reload snapshots, it dispatches the MCP `notifications/tools/list_changed` protocol notification to the connected client. The response reports server-side dispatch separately from client adoption; it cannot prove that the client refreshed its catalog. The response carries:

 - `description_changed_tools` — list of tool names whose description differs from the pre-reload snapshot (empty when nothing changed)
 - `added_tools` / `removed_tools` — callable tool-set changes detected across the reload
 - `tool_list_changed_notification_dispatch` — for the direct `wf_reload_mcp()` response, exactly `not_needed`, `completed`, or `failed`; `completed` means the server-side send coroutine finished before the tool returned, but no value proves client adoption
 - For the synchronous `wf_upgrade` response's nested `data.mcp_reload`, the separate dispatch domain is exactly `not_needed`, `scheduled`, or `failed`; `scheduled` means handed to the active event loop, not completed
 - A structured diagnostic — the retained direct-success `tool_list_changed_notification_sent`, the upgrade-path `tool_list_changed_notification_scheduled`, or `tool_list_changed_notification_failed` — with actionable next steps. The old boolean response field `tool_list_changed_notification_sent`, the `queued` dispatch value, and the `tool_list_changed_notification_queued` diagnostic are retired.

 Internal helper states `deferred` and `no_running_loop`, plus the private `tool_list_changed_notification_required` handoff key, do not serialize through either public caller.

 **If a newly added tool or description is not visible immediately after this reload:** do not diagnose a host defect from the same model turn; that invocation may still hold its start-of-turn schema. Check from a fresh turn first. If the list remains stale, reconnect the MCP server; only then fall back to a full host restart. The MCP protocol primitive is the standard re-fetch trigger, but adoption remains host-implementation-dependent and is not observable from the reload response.

 **Exception:** if the wave changed `server.py` or `venv_bootstrap.py` (the un-reloadable runner files rather than the `wf_server/` implementation modules or any tool definitions), a full session restart is still required because the runner cannot reload itself in-process. You do not need to guess whether this applies: after the upgrade, call `wf_server_info()` and read `runner_stale`. `false` confirms the captured runner identity matches disk; `true` means the on-disk runner files no longer match the ones the running process launched from, and only a full host restart (quit and relaunch) loads them. `null` means that comparison is unavailable (for example, an older runner did not capture a comparable identity): report it as **unknown**, not as evidence that a restart is unnecessary. An in-process implementation reload can still succeed in that case, but only a full host restart guarantees runner-file changes are loaded. A reload re-executes only the implementation module (`wf_server/server_impl.py`) and re-registers the tools; modules the server already imported (`chunker`, `setup_readiness`, the `index_*`, `sqlite_*` and `graph_*` modules and others) keep the version the host started with, so after an upgrade the process can run a mix of old and new code. When the upgrade changed any of them, setup readiness in the reload result reports `loaded_code_stale`: restart the host (quit and relaunch) to load them. `runner_stale: false` does not rule that out, because it covers only `server.py` and `venv_bootstrap.py`. After reload or restart, check whether the dashboard is running and restart it if so:
 ```
 wf_restart_dashboard()
 ```
 (If the dashboard was not running, skip this step — do not start it uninstructed.) Then run `index_build(content="docs", mode="update")` to refresh the project index — the single semantic index, into which the framework's seeds fold; there is no separate framework index to rebuild. If `CHUNKER_VERSION` changed, a full rebuild is required instead — see step 10. **Semantic vs graph index callout (wave 1316n):** `index_build` with `content="docs"`, `content="code"`, or `content="all"` rebuilds the semantic embedding indexes only — **the graph layer is NOT touched**. When the upgrade pack bumps `GRAPH_BUILDER_VERSION` (visible in `.wavefoundry/framework/scripts/graph_indexer.py`), running `index_build(content="graph")` is the eager path. **Safety net (first-query auto-rebuild):** if you skip the eager rebuild, the FIRST graph query after upgrade (`code_callhierarchy`, `code_impact`, `code_graph_path`, `wf_graph_report`, `code_graph_community`) detects the version mismatch and synchronously rebuilds the graph in-process before returning — ~10–30 s once per upgrade. The response carries a `graph_auto_rebuilt` structured diagnostic with `from_builder_version`, `to_builder_version`, and `rebuild_duration_ms` so the rebuild is observable. **Reload FIRST, or this safety net inverts into a downgrade:** the auto-rebuild uses the extractor code the querying process currently holds in memory. On a server you did NOT reload after the upgrade, that is the OLD extractor — so the "safety net" re-extracts the graph DOWN to the pre-upgrade builder version, silently reverting Phase 4b's correct re-extraction (observed as a graph_builder version going *backwards* on the first post-upgrade query). Always `wf_reload_mcp()` (or restart the host) BEFORE issuing graph queries after a builder-version bump; the eager `index_build(content="graph")` from a reloaded server is the reliable path. The build response also includes `graph_rebuilt: false` and a clarifying notice when the call did not touch the graph; `index_health` surfaces `graph.<layer>.last_built_at` per layer for explicit freshness checks. Eager rebuild remains preferred for predictability; auto-rebuild covers the agent-driven case where no operator runs the explicit step.

14. **Operating-memory upgrade reconciliation:** When `seed-050`, `seed-120`, `seed-140`, `seed-160`, `seed-170`, `seed-180`, `seed-190`, `seed-200`, or `seed-210` changed the role/persona memory contract, upgrade existing projects using this checklist:
 - Ensure `docs/prompts/memory-review.prompt.md` exists. The public fresh-code renderer materializes it from `.wavefoundry/framework/install/lifecycle-prompts/memory-review.prompt.md` only when missing and preserves existing prompt bytes. During the installing upgrade it also replays only the shared review-policy upgrade marker from fresh code after the old in-process reconciliation, so the current upgrade can recommend **Review memories** without adopting other lifecycle-reconciler carriers.
 - After the upgrade reload—or a restart when `runner_stale`, `loaded_code_stale` or cutover requires one—check from a fresh turn. If the catalog remains stale, reconnect MCP, then restart as the final fallback. Once current, call `memory_brief`. Recommend **Review memories** when it reports `curation_required=true`, returns consolidation candidates, reports `revalidation.target_unresolved` or `revalidation.target_churn` above zero, or reports `revalidation.churn_available=false`; state the `revalidation` counts in the recommendation. Never run memory curation or purge automatically as part of upgrade.
 - Preserve operator standing directives, active cautions, security/release-sensitive notes, and evidence refs unless explicitly superseded with evidence.
 - Do not bulk-rewrite historical journal files that remain on disk; they are historical record until the operator runs **Migrate journals**.
 - Add or reconcile `Operating Identity`, `Salience Triggers`, and memory responsibilities in generated/local role and persona docs.
 - Route capture language to the memory system: in-flight lessons become typed memory candidates (`memory_add(status='candidate', ...)`), and closure validates every candidate through `memory_propose` + `memory_validate`. Update local lifecycle prompts and contributing docs that still describe journal capture or distillation.
 - Prefer seed-derived wording over local forks, but preserve project-specific constraints and repo-grown policy that remains valid.
 - Run the docs gate after reconciliation (**MCP:** **`wf_garden_docs`** then **`wf_validate_docs`** when attached; otherwise **`wf docs-gardener && wf docs-lint`**). Secret findings are recorded, not blocking — see *"Secret findings during upgrade — recorded, not blocking"* (under step 11); classify them before your next `wf_close_wave`.

**Graph extractor regression signal (framework-maintainer QA):** When a pack upgrade changes the graph extractor for any language, compare `code_callhierarchy.external_outgoing_count` / `external_incoming_count` on a representative project-internal symbol before and after the upgrade. A large drop (e.g. a consumer's `47 → 3` after wave `130qf` shipped the Swift positional-callee fallback) is diagnostic of the extractor fix landing — calls that were resolving to `external::*` now resolve to project nodes. A large increase suggests a regression in cross-file resolution. This is a maintainer-side QA signal across pack versions, not an in-session agent decision input.

Upgrade execution contract:

- Treat **`seed-150`** (and, when applicable, **`seed-220`**) as the authoritative refresh instructions for each artifact class; **`160`** orchestrates sequencing and validation.
- Upgrade is **incomplete** if required repo-local outputs remain missing, if **`docs/prompts/prompt-surface-manifest.json`** and **`docs/workflow-config.json`** `prompt_generation.seed_framework_source` **diverge**, or if the **docs gate fails** after upgrade when `.wavefoundry/framework/scripts/docs_lint.py` is present — i.e. **`wf_validate_docs`** does not report success over MCP (when that is how the run was verified), or **`wf docs-lint` exits non-zero** when verified via CLI.

Operator summary (required handoff):

After upgrade completes successfully, deliver a concise **high-level overview** to the human operator so they know **what was refreshed**, **what stayed stable**, and **what to run next**. Mirror the init handoff structure but emphasize reconciliation rather than first-time bootstrap.

Include the following topics in plain language:

1. **What was refreshed**
 - Prompt surface (`docs/prompts/`, optional `docs/prompts/agents/`), `AGENTS.md` and thin pointers, `docs/workflow-config.json` / `docs/repo-profile.json` when schema or policy standard moved, manifests (`docs/prompts/prompt-surface-manifest.json`), build-and-verification and lifecycle companion docs if regenerated, the `wf` dispatcher shim pair (`.wavefoundry/bin/wf` + `wf.cmd`), native role wrappers when `enabled_agent_roles` or platform generation changed.
 - Explicit callout if **Git commits (operator-owned)**, **Implementation guard**, **close-wave / docs-contract-at-close**, or **framework script hygiene** were backfilled or updated (per `050-` / `100-` / `190-` seed prompts).

2. **What was preserved**
 - Closed legacy baseline wave `docs/waves/00000 wave-zero-plans-and-specs/` (if present), existing journals and persona history, standing directives and active cautions, repo-grown policy in workflow docs unless migration replaced stale text, durable `docs/specs/*.md` contracts (never relocated as legacy corpus).

3. **High-level workflow** (unchanged unless docs explicitly evolved)
 - Same public phrase ladder as init: **Plan spec** through **Close spec** / **Close wave**; pointer to `docs/contributing/change-workflow.md`, `docs/contributing/lifecycle-overview.md`, and `AGENTS.md` stage gate / implementation guard.

4. **Commands and trigger phrases**
 - **`Upgrade Wavefoundry`** vs **`Install Wavefoundry`** (legacy: **`Install wave framework`** / **`Install wave context`**; alias after detection); **`Init Wavefoundry`** (legacy: **`Init wave framework`** / **`Init wave context`**) for first-time or legacy baseline capture only when appropriate.
 - If the upgraded pack includes the dashboard feature, call out **`Start dashboard`**, **`Stop dashboard`**, and **`Restart dashboard`** as the operator-facing loopback UI commands.
 - Lifecycle IDs remain `wf lifecycle-id`.

5. **Agents and personas**
- Note any added/retired generic role wrappers or factor-review agents tied to `docs/workflow-config.json` `factor_review_policy.applicable_factors` (the active-lane set) changes; call out factor-doc relocations to `docs/agents/factor-<nn>-<name>.md`, `Category:` grouping changes, persona policy changes from `persona_review_policy`, and operating-identity or salience-trigger updates applied to roles/personas.

6. **Documentation setup and verification**
 - Reiterate canonical entry: `docs/README.md`, `docs/prompts/index.md`, `docs/references/project-overview.md`.
 - Confirm post-upgrade docs gate ran or must run per `docs/contributing/build-and-verification.md`: **agents with MCP** — **`wf_garden_docs`** then **`wf_validate_docs`**; **operators / CI / no MCP** — **`wf docs-gardener`** and **`wf docs-lint`** (pass `--date <YYYY-MM-DD>` only when overriding today's date).
 - Rust record offer, one informational line: when seed 222's detection finds Rust (`Cargo.toml` and `*.rs` files) and `docs/contributing/rust-best-practices.md` is absent, report that and offer to draft the record from `.wavefoundry/framework/docs/rust-practices.md` as an ordinary planned change, with every row's decision left for the operator. The offer does not block the upgrade, and an existing record is left unchanged.

7. **Important configuration and precondition**
 - When step 0 ran, call out which zip was unpacked and that hooks were regenerated immediately afterward.
 - When step 0 did not run, upgrade applies the pack **already** in `.wavefoundry/framework/` on disk before this command started.
 - **Upgrade Wavefoundry** does not download a newer framework. To adopt a newer pack without a local checkout patch, place a semver pack in the repository root, `~/.wavefoundry/`, `~/.wavefoundry/dist/`, or `~/Downloads/`, then run **Upgrade Wavefoundry** again so step 0 adopts it automatically.
 - `docs/workflow-config.json` and `docs/repo-profile.json` remain the primary configuration surfaces for wave execution, reviews, factors, and personas.

8. **Operators new to wave-context (or re-onboarding after upgrade)**
 - Direct new operators to `AGENTS.md` → **Git commits (operator-owned)** and the **Git commits** subsection in `docs/contributing/build-and-verification.md`. Approval to implement does not authorize a commit.
 - Use `AGENTS.md` and **Usage Notes** in `docs/prompts/index.md` to explain the **stage gate** (plan + admit + **Prepare wave** / **Ready wave** before **repository code** edits), **Implementation guard** for product implementation source (and **in-session waiver** recording), **Implement wave** vs **Implement spec**, **docs-contract review** at **Close wave** when behavior contracts changed, and **`docs/prompts/agent-routing-concurrency.prompt.md`** when plans need explicit concurrency.
 - If this upgrade changed closure or guard semantics, call that out explicitly so returning operators re-read **`docs/prompts/close-wave.prompt.md`** and **`AGENTS.md`** for the current bar. When the retrospective step or idle handoff format was added or updated, note that closure now includes a memory-candidate prompt and that the idle handoff must carry the last-closed-wave summary and an Open questions section.
 - If this upgrade changed pause-wave semantics, call that out explicitly so returning operators re-read **`docs/prompts/pause-wave.prompt.md`** — the standardized handoff structure (Done / Next / Files touched / Test state / Open questions) is now required.

Tailor the summary to **this run's** drift summary and concrete files touched.

Required upgrade behaviors:

- preserve historical journal files that remain on disk
- preserve standing directives, active cautions, and historical journal evidence unless explicitly superseded
- preserve persona history when still supported by evidence from the repository
- preserve factor-review history, prior factor-review findings, and factor-review relevance when they remain supported by evidence from the repository
- preserve prompt-surface customizations derived from durable local behavior
- preserve a closed reserved legacy baseline wave when it already exists and keep it distinct from normal delivery waves
- preserve the repo-local split between public prompt docs and agent-oriented prompt bodies when that split is already installed
- migrate the optional plan-review identity to **Review plan** / `wf-review-plan` while preserving **Interrogate this plan** and **Stress-test this plan** as natural-language aliases only; apply seed 175's exact project-owned prompt migration contract before skill rendering or missing-only lifecycle baseline materialization, fail closed on customized-old or dual-path conflicts, and keep **Review wave** / `wf-review-wave` unchanged
- migrate any remaining legacy init/upgrade docs and references to **`Init Wavefoundry` / `Upgrade Wavefoundry`** (keep **`Init wave framework` / `Upgrade wave framework` / `Init wave context` / `Upgrade wave context`** as accepted aliases)
- migrate any active `docs/specs/changes/<id>/` packages to the consolidated spec model: fold `proposal.md`, `spec.md`, and `tasks.md` into the corresponding `docs/plans/<change-id>.md` as `## Rationale`, `## Requirements`, and `## Tasks` sections, then archive the redundant spec folder
- preserve durable legacy behavior contracts during lifecycle workspace reconciliation. Only the separate contract migration may relocate them under the publication checks above
- invoke `230-author-spec` for each behavior-contract-worthy component flagged by task 2 or step 6 as lacking a behavior contract or having a diverged behavior contract; do not leave behavior contract gaps unresolved and do not merely report them as recommendations when the source code is available to derive the contract from
- run `wf render-surfaces` so a missing `docs/plans/plan-template.md` is materialized from `.wavefoundry/framework/install/plan-template.md`; when an existing operator template still uses the old `## Spec Refs` shape, update it merge-safely to the consolidated format without overwriting unrelated refinements
- update `docs/plans/plan-template.md` `## Acceptance Criteria` to checkbox syntax (`- [ ] AC-N: ...`) when it still uses plain bullets; this is the forward contract required by the docs-lint checker for wave-admitted specs
- update `docs/plans/plan-template.md` `## Tasks` to checkbox syntax (`- [ ] <step>`) when it still uses plain bullets so implementation tracking is consistent with Acceptance Criteria
- reconcile Product Intent and its AC evidence guidance in the existing project-local plan template under the declared plans root, preserving custom prose and declared vocabulary; resolve ambiguity with the operator rather than replacing it or bulk-converting records
- update `docs/plans/plan-template.md` `## AC Priority` to direct a plan-time fill when it still instructs a Prepare-time fill (placeholder text such as `(Populated at Prepare wave.)`); the table is requirement-bearing and stays in the review-policy digest, so a Prepare-time fill supersedes the receipt and lapses the readiness approvals just collected
- when `AGENTS.md` or `CLAUDE.md` still reference `wave_open_gate` or `wf_close_wave_gate`, rename to `wf_open_gate`, `wf_close_gate`, and add `wf_gate_status` as the read-only gate inspection surface; these files are not regenerated by `render_platform_surfaces.py` so they must be reconciled explicitly
- backfill `design_system_policy` in `docs/workflow-config.json` when absent; the safe default is `{"governance": "evolvable"}` which enforces no gate on design-system surfaces and is appropriate for all existing projects unless the operator explicitly requires `"read-only"` or `"review-governed"` protection
- treat **`Upgrade Wavefoundry`** (legacy: **`Upgrade wave framework`** / **`Upgrade wave context`**) as the canonical refresh command for already-installed wave context in the repository after `wave-0`, while allowing init-phase detection or **`Install Wavefoundry`** (legacy: **`Install wave framework`** / **`Install wave context`**) convenience routing to hand work here when refresh semantics are required
- prefer additive migration and explicit retirement over destructive replacement when interrupted upgrades would otherwise strand the repository in a mixed state
- move or regenerate seeded docs into their topical `docs/` homes when earlier installs placed them under `docs/generated/`
- do not leave checked-in framework artifacts in `docs/generated/`; keep topical locations explicit for manifests, handoffs, waves, and memory docs
- generate or retain factor-review agent files only for factors in the operational active-lane set — `docs/workflow-config.json` `factor_review_policy.applicable_factors` (not the broader `docs/repo-profile.json` `factor_review` applicability *assessment*); re-evaluate the lane set when project scope changes materially; do not invent factor-review agents without evidence. An emptied/narrowed `applicable_factors` (an operator-retired or narrower lane set) is a legitimate choice — do not regenerate docs for retired lanes to "repair" it, even when `repo-profile` still assesses those factors `applicable`.
- **factor-surface backfill (merge-safe):** for each factor in `docs/workflow-config.json` `factor_review_policy.applicable_factors` (the operational active-lane set) that lacks a canonical `docs/agents/factor-<nn>-<name>.md` (flat, with `Role: factor-<nn>-<name>` + `Category: factor` headers), **regenerate the canonical from the `seed-050` task 5 template + repo evidence** (cite real applicability evidence from the codebase — do not stub), then re-render the native wrappers so `.claude/agents/factor-*.md` copies carry valid YAML frontmatter and can load as subagents. This repairs the "active-lane factor missing its canonical source" and "wrapper missing frontmatter" drift that the docs-lint factor-surface gate (`check_factor_surface`) flags as ERRORs — a repo drifted before the canonical-source convention stays broken across every upgrade until this backfill runs (line 101's pack-relocation note only handles "the pack moved the canonical," not "the canonical never existed"). **Do NOT backfill docs for factors that are merely `applicable` in `repo-profile.json` but not in `applicable_factors`** — that assessment-vs-lane drift is a non-blocking WARNING for operator reconciliation, not a missing canonical to regenerate; forcing docs there over-generates against a retired/narrower lane set. **Merge-safe:** regenerate only when the canonical is **absent** — never overwrite an existing operator-refined factor doc; re-render only the wrapper layer for valid frontmatter. Keep the canonical home flat at `docs/agents/` (never a `docs/agents/factors/` subdir), and treat a flagged wrapper as a half-built governed pair to repair, never as an orphan to relocate or retire (consistent with `seed-238`). Factor-wrapper rendering is owned by `seed-050` task 5 generation, not `render_platform_surfaces.py` — that renderer emits hooks/MCP/auto-Investigate surfaces only and does not author factor wrappers — so the backfill regenerates the pair via the seed-050 template rather than expecting a renderer pass to materialize them.
- backfill missing repo-local outputs required by the current framework standard rather than only reporting drift
- confirm **`lifecycle_id_policy`** carries `scheme_version: "v2"` after the upgrade (the pipeline's `materialize_lifecycle_policy` phase provisions it in code); when somehow absent, run the `--materialize-lifecycle-policy` command rather than hand-writing values, and never mutate an existing epoch/offset/scheme_version
- when seed lifecycle docs (`001`, `170`, `180`, `190`, `200`, `100`, `110`) changed, reconcile repo-local prompts and lifecycle companions so **prepare-time relocation** stays consistent with the **docs gate** (`wf_validate_docs` / `wf_garden_docs` over MCP, or `wf docs-lint` rules) and `seed-100` (coordinate with `seed-150` task 5)
- ensure lifecycle ID generation is co-located with framework scripts by keeping `.wavefoundry/framework/scripts/lifecycle_id.py` as the canonical entrypoint and updating stale legacy path references
- reconcile **Git commits (operator-owned)** in `AGENTS.md` and the **Git commits** subsection in `docs/contributing/build-and-verification.md` on every upgrade when `seed-050` changed, or when either surface predates the policy; treat upgrade as the peer of init for this contract, not an optional follow-up
- reconcile **Implementation guard (product code)** on every upgrade when `seed-050` or `seed-100` changed, or when `AGENTS.md` / implement prompts predate the guard; treat upgrade as the peer of init for this policy, not an optional follow-up
- reconcile the **Stage Gate (repository code)** + **Implementation guard (product code)** as **two separately named sections** on every upgrade: a repo that consolidated them into a single combined gate section or table is guided **back** to the canonical two-section form — restructure the headings only, **preserving each gate's documented per-surface preconditions verbatim** (this normalizes structure, never the gate's semantics, and never discards repo-grown precondition detail). The two named gate headings are a fixed cross-document contract (referenced by literal name across host entry docs and lifecycle prompts) and are the **one carve-out** from the general "preserve repo-grown / reconcile-in-place" rule above — do not preserve a consolidated local variant, even though that variant would otherwise count as repo-grown behavior.
- reconcile closure-process surfaces on upgrade whenever seed closure contract changed: `docs/prompts/close-wave.prompt.md`, `docs/prompts/agents/close-wave.prompt.md`, and `docs/contributing/review-and-evals.md` must explicitly enforce chronology reconciliation (`Status`, `Current state`, change states, `Completed at`), required-reviewer reconciliation from readiness to review checkpoints, closure-artifact reconciliation (memory validation and session handoff), docs-contract disposition rules, the retrospective step (memory-candidate prompt for architectural decisions and validated approaches), and the idle handoff update (last-closed-wave summary + Open questions section)
- reconcile pause-wave surfaces on upgrade whenever `seed-100` pause-wave rule changed: `docs/prompts/pause-wave.prompt.md` must include the standardized handoff structure with labeled sections (Done / Next / Files touched / Test state / Open questions); backfill when missing
- reconcile operating-memory expectations during upgrade: durable implementation/review lessons are captured as typed memory candidates while fresh, and closure validates every candidate — journals are retired and never a closure requirement; move existing migrated role-journal blocks verbatim to a role-attributed history document, archived rather than deleted
- generate or refresh the repo-local project overview when needed so it still explains the canonical docs, workflow, generic roles, synthesized personas, and collaboration model for the current project
- generate or refresh the repo-local feature/wave lifecycle companion when needed so it reflects the shared lifecycle model plus the project's actual reviewer roles, personas, and artifact paths
- refresh manifests and any artifact-purpose docs when refreshable artifacts change
- after any subagent completes work during an upgrade pass, re-read each file the subagent reported modifying and confirm its content matches the intended change; do not accept a subagent's self-report as sufficient — silently reverted edits are a known failure mode
- keep inventory and drift-detection subagents read-only unless a later step explicitly assigns them owned write paths; any write-capable subagent must have explicit owned paths and forbidden paths before it starts
- before creating a new canonical doc, verify no existing file already covers the same content area; when an existing file covers the same scope, edit that file rather than creating a parallel one — new files are appropriate only when no canonical home exists
- during cleanup, remove only live working docs and deprecated prompt/wrapper files that have valid replacements; do not delete historical references from changelogs, closed-wave records, release notes, or archived docs — retiring a file removes the file, not the historical record of it
- when cleaning up legacy content, scope removal to only the explicitly named deprecated artifacts; do not expand to adjacent historical records, prior wave archives, or references in closed-wave docs without explicit instruction
 - stop and report conflicts when a legacy artifact mixes durable guidance with obsolete wrapper behavior and the correct migration target is unclear

## Retire the Guru investigation names

Keep `docs/agents/guru.md` in place. The ordinary preview recognizes the Guru heading, role and investigation shortcut bound to `code_ask` even when the metadata moves or the project rewrites the entire body. Keep the owner, active status, specialist category and verification date. The renderer changes only the identified role fields and recognized framework lines. It preserves the project owner, paths, examples and local prose. Check each reported line in `docs/agents/investigator.md` after rendering. Update live callers and leave project terminology and historical examples intact.

Generated skills and host rules may differ in line endings or trailing blank lines. Custom instructions, tool or model changes, duplicate identities and conflicting destinations stop migration. If a retry finds an identical role, it also verifies ownership and access. If permissions are broader or protection is uncertain, keep both copies and have the owner reconcile access before retrying. Never loosen access to force a match.

Use the ordinary upgrade preview with the session open. If the installed runner rejects a managed shortcut row before reaching the selected package, consult **If the installed runner rejects a managed shortcut row** above. Otherwise check whether the preview tested the incoming rules. Read the preview summary even when the command succeeds. If `docs_preflight.verdict` is `would_be_refused`, resolve the named conflicts and repeat the ordinary preview before applying. Apply checks the current files again before extraction.

Replace explicit `wf-guru` invocations with `wf-investigate`, the Guru shortcut with Investigate and the `guru` subagent with `investigator`. The old commands are retired. Run the full surface render before backfilling the new role. If the renderer reports a conflict, back up both versions, preserve project guidance in `AGENTS.md` outside generated blocks and move conflicting files outside discovery paths. Restore shipped sources if available. Remove unmarked old sections after saving local rules. Rerun the renderer. Never merge project rules into generated skills, Cursor rules or agent bodies. Restore and verify host permission restrictions before enabling the host. Verify a single route on each eligible host. Update caller scripts, the command catalog and active project instructions, including the role path `docs/agents/investigator.md`. Leave historical records intact.

## Agent surfaces, executable review evidence, and auto-Investigate upgrade (agent procedure)

Apply **Reader-centered writing reconciliation** below during the same upgrade, including guide-only payload changes and resumed runs.

Agents performing **Upgrade Wavefoundry** in a target repository must apply **all** steps below when the pack includes `render_agent_surfaces.py`, review-protocol seed/carrier changes, `seed-050` auto-Investigate routing, or `seed-211` Investigator changes. Do not stop after unpack or hook regeneration alone.

**Order of operations**

1. **Adopt pack** (step 0 when a root zip exists) or confirm `.wavefoundry/framework/` is current.
2. **Regenerate platform surfaces** (required every upgrade):
   ```bash
   wf render-surfaces
   ```
   This materializes hooks, MCP host config (`.cursor/mcp.json`, `.mcp.json`, `.junie/mcp/mcp.json`, and the framework-owned region of `.codex/config.toml`), `.wavefoundry/bin/` launchers, and always calls **`render_agent_surfaces.py`**. The platform renderer is the sole writer of `.codex/config.toml`; the agent renderer still owns Codex's optional Investigator skill but not its MCP config. Its `reconcile_review_protocol_surfaces(repo_root)` operation runs before the Investigator-presence check; auto-Investigate tier 2–3 rendering remains conditional on `docs/agents/investigator.md`. It owns no target wave-history migration: it never scans or writes existing `docs/waves/*/{wave.md,events.jsonl}` records.
3. **Reconcile executable review-evidence carriers** (part of step 2, verify explicitly):
   - Ensure the canonical QA source exists at `docs/agents/qa-reviewer.md` from seed 239, and that Review-wave prompt sources exist before rendering.
   - Verify each registry-enumerated enabled carrier has exactly one `wave:executable-review-evidence` marker pair, points to seed 209 for the full protocol, and describes the fixed sibling `events.jsonl` authority rather than inline JSONL in `wave.md`.
   - Preserve all project-authored text outside the owned marker region. A malformed marker pair is a failed reconciliation, not permission to replace the file.
   - Keep repo-local docs-contract/release reviewers and native wrappers conditional on their existing/enabled surfaces.
4. **Backfill tier 1 in `AGENTS.md`** (merge-safe; not overwritten by the renderer):
   - `## Codebase and documentation questions (auto-Investigate)` — per `seed-050` template
   - `### Agent platform routing` — three tiers; optional native table; instruction-only hosts (Junie, Air, Windsurf, Copilot, Warp) use tier 1–2 only
   - Reconcile when missing or when `050` changed in the pack
   - When `050` changed, merge its whole changed auto-Investigate section (the direct-retrieval permission sentence, the pre-flight question, the "When the answer is yes" sentence, the examples table and the retrieval-intent reminder) and Implementation principle 1 into the existing `AGENTS.md`: replace text inherited from the earlier seed, preserve project additions such as extra tool names or project-specific examples, and present ambiguous or conflicting local text to the operator instead of choosing
5. **Ensure Investigator role doc exists** (`seed-211`):
   - Target: `docs/agents/investigator.md` with `Role: investigator` in metadata
   - Update `docs/prompts/index.md` **Investigate** row to point to the role. Keep historical phrases in their separate migration table. Preserve local edits and use seed 241 for a missing project-enabled docs-contract reviewer.
6. **Regenerate tier 2–3 agent routing**. Run `wf render-surfaces` within this upgrade even if only the role changed. Migrate before filling missing roles. Preserve project edits. Verify the resulting files separately from host discovery after restart.
   ```bash
   python3 .wavefoundry/framework/scripts/render_agent_surfaces.py
   ```
   Or re-run step 2. **Do not hand-edit** regions between `<!-- wave:auto-investigate begin` and `end -->` — change `.wavefoundry/framework/scripts/render_agent_surfaces.py` in the framework source repo instead.
   - The renderer refreshes an existing `.claude/agents/investigator.md` body and keeps its frontmatter, except that a `description:` line equal to a previously shipped Investigator description is replaced with the current one and reported on stderr. A customized description is kept. When a kept description still names a retired phrase (the reconcile scan flags one) or routes code-location lookups such as "where to find implementation" to Investigator, edit that one line and keep every other frontmatter key the operator set.
7. **Verify generated outputs** (see validation checklist bullets for executable review evidence and auto-Investigate).
8. **Per-host operator follow-up** (document in upgrade summary; operator executes):
   - **Cursor:** enable `wavefoundry` MCP from `.cursor/mcp.json` if not auto-loaded
   - **Claude Code:** restart session so `.mcp.json` and `.claude/agents/investigator.md` load; subagent delegates per `description`
   - **Codex:** MCP server loads automatically from the committed `.codex/config.toml`; attach the `wavefoundry` server from the project-local config
   - **Junie / Copilot / Windsurf / Air / Warp:** tier-1 `AGENTS.md` + tier-2 thin-pointer bullet only; attach MCP per Step 2 of `docs/prompts/install-wavefoundry.prompt.md`
9. **Docs gate, MCP restart, project index** — continue with existing upgrade verification (not optional).

**Self-hosting:** when the framework source repository is also the target repository, use this same public render/reconcile path after changing seed 209, a registered carrier seed, seed 050/100/150/160, or the renderer registry. Do not hand-copy seed bodies into self-hosted role docs. Review the resulting marker-only diff and verify source files outside marker regions retain their project-specific extensions.

**Auto-Investigate files written or updated by `render_agent_surfaces.py` when Investigator is present**

| Path | Tier |
|------|------|
| `.cursor/rules/auto-investigate.mdc` | 3 (when `.cursor/` exists) |
| `.claude/agents/investigator.md` | 3 (when `.claude/` exists) |
| `.codex/skills/wf-investigate/SKILL.md` | 3 |
| `CLAUDE.md` | 2 (marked block) |
| `.cursor/rules/project-context.mdc` | 2 (when Cursor) |
| `.junie/guidelines.md`, `WARP.md`, `.github/copilot-instructions.md` | 2 (when present) |

**Agent rules**

- Run `wf render-surfaces` **after** tier-1 `AGENTS.md` backfill so thin pointers can be patched correctly.
- If tier-1 sections were just added, run `wf render-surfaces` again after the merge.
- Record in the upgrade handoff which paths were created vs updated and whether Investigator migration ran.
- Inventory/drift subagents stay **read-only**; only the upgrade owner (or delegated write lane) edits `AGENTS.md`, thin pointers, and generated marker blocks.

Validation areas that should be checked explicitly:

- required repo-local prompt docs exist and expose the intended public surface
- supporting repo-local prompt bodies exist in `docs/prompts/agents/` when the installed surface uses checked-in agent-oriented prompt bodies
- required canonical docs and topical artifact roots exist
- `docs/references/project-overview.md` exists and explains the project workflow plus role/persona collaboration model
- workflow config contains wave, memory, persona, prompt-generation, factor-review, and persona-review sections (`factor_review_policy` and `persona_review_policy` as separate keys)
- workflow config `required_review_lanes` key is present when the project declares required inferential sensor lanes (`security-review`, `architecture-review`, `performance-review`, `code-review`, or project-custom lanes); if absent and the project uses reviewer agents, prompt the operator to add it
- workflow config `sensors` key is present when the project registers computational sensors; document the format (`name`, `command`, `dimension`, `description`) in `docs/contributing/build-and-verification.md` when backfilling
- workflow config includes **`lifecycle_id_policy`** with `scheme_version: "v2"` when the project vendors `lifecycle_id.py` in the repository (provisioned by the pipeline's `materialize_lifecycle_policy` phase or the `--materialize-lifecycle-policy` command), never by mutating an existing epoch/offset by hand
- workflow config `review_policies` includes `require_qa_reviewer_for_bug_fixes` when the project follows `docs/contributing/agent-team-workflow.md` bug-fix QA rules
- workflow config `wave_review` is present when the project adopts the framework-standard council model; when backfilling it, preserve repo-local seat overrides and transition policy rather than overwriting them
- workflow config wave-execution section contains readiness-review expectations when non-trivial wave execution is enabled
- wrappers point at the wave framework scripts rather than legacy script paths
- agent entry files are semantically aligned and still thin
- factor-review policy is still justified by evidence from the repository
- stale legacy helper references are either migrated or reported
- refreshable artifacts exist in their expected topical homes
- `AGENTS.md` and `CLAUDE.md` reference `wf_open_gate`, `wf_close_gate`, and `wf_gate_status` in any gate-usage guidance — not the retired `wave_open_gate` / `wf_close_wave_gate` names; reconcile when the old names are still present
- `.wavefoundry/framework/install/plan-template.md` is the shipped scaffold authority, `wf render-surfaces` materializes `docs/plans/plan-template.md` only when absent with `Last verified:` stamped, and an existing project template remains byte-identical unless an explicit merge-safe repair is required
- `docs/plans/plan-template.md` uses checkbox syntax in `## Acceptance Criteria` (`- [ ] AC-N:`) so newly created specs scaffold trackable ACs by default
- `docs/plans/plan-template.md` uses checkbox syntax in `## Tasks` (`- [ ] <step>`) so newly created specs scaffold trackable task checklists by default
- the project-local plan template carries Product Intent and AC evidence guidance for new changes, while customized prose and legacy records are preserved; repeated missing-only rendering leaves the reconciled template intact
- `docs/plans/plan-template.md` `## AC Priority` directs a plan-time fill (one row per AC, populated before the prepare council runs) and no longer carries a Prepare-time-fill placeholder such as `(Populated at Prepare wave.)`; the `ac_priority_unpopulated` Prepare advisory is still present as the backstop
- `docs/plans/plan-template.md` has a `## Serialization Points` section, and that section states that Prepare derives automatic review lanes from its explicit repo-relative paths only, names both declaration forms (a bullet that is entirely paths, or a `**Review targets (repo-relative paths):**` block), states the token grammar (a declared path token has at least one `/`, so a root-level file is never a token in either form, and a bullet declares all or nothing in either form; in a bullet a `*` disqualifies the token; inside the explicit block a span is kept only when its last segment carries an extension or the span ends in `/`, so there a `*` span is accepted as a phantom that recruits a lane only through a trigger token it happens to carry (a directory prefix, an extension, or a trigger basename), and any other `*` span makes its bullet prose; put a root-level file in its own prose bullet, and declare the directory that holds globbed files), states that an undeclared spec keeps whole-document fallback scoring, and states that any lane may additionally be requested by judgment in `Requested review lanes`. Verify separately that the template itself declares **zero** targets: any example it carries must be fenced, or every spec scaffolded from it is born in declared mode
- `docs/prompts/prepare-wave.prompt.md` tells the coordinator that automatic lane derivation is a floor and that they may add lanes by judgment, rather than only "select lanes from repository evidence", and states the token grammar (a declared path token has at least one `/`, so a root-level file is never a token in either form, and a bullet declares all or nothing in either form; in a bullet a `*` disqualifies the token; inside the explicit block a span is kept only when its last segment carries an extension or the span ends in `/`, so there a `*` span is accepted as a phantom that recruits a lane only through a trigger token it happens to carry (a directory prefix, an extension, or a trigger basename), and any other `*` span makes its bullet prose; put a root-level file in its own prose bullet, and declare the directory that holds globbed files)
- senior builder role docs (`docs/agents/software-engineer.md`, `docs/agents/frontend-developer.md`, `docs/agents/data-engineer.md`) exist when repository evidence or operator configuration enables those specialist lanes; absent when not applicable
- `docs/agents/specialists/red-team.md` (or `docs/agents/red-team.md`) exists when Wave Council is enabled; `docs/workflow-config.json` `wave_review` reflects the project's chosen seat policy and is consistent with the role doc
- `docs/agents/specialists/council-chair.md` is regenerated from current `seed-215` when present — verify it reflects the current protocol (Phase 2 numbered steps, pre-primer independence discipline, Recommendations Verdict table with red-team closing reconciliation, pre-primer read quality check, output verbosity guidance); regenerate when stale
- `docs/agents/specialists/archetype-council.md` is regenerated from current `seed-236` when present — verify it reflects the current protocol (axis-declaration Step 1 before reading artifact, null-finding requirements, Recommendations Verdict table, falsification check, output verbosity); regenerate when stale
- `docs/agents/qa-reviewer.md` operating identity states the truth hierarchy (code/tests → review evidence → documentation) and refusal conditions include unsupported completion claims; `docs/agents/code-reviewer.md` review rubric includes a truth-hierarchy note
- `AGENTS.md` contains **Framework Script Hygiene** per `seed-050`; backfill from the canonical rule when missing. When the section holds the prior `seed-050` hygiene paragraph with exactly one of the prior wordings below (compare the paragraph text, ignoring only leading and trailing whitespace), replace that paragraph with the current one below and report the replacement. Any other wording is project-authored: report that it differs from the current rule and leave it unchanged; never rewrite it.
  - Prior paragraph (replace only on an exact match):

    > The framework test suite (`scripts/tests/`, `scripts/run_tests.py`) is a development-only artifact that lives in the Wavefoundry source repository and is **not included in the distribution pack**. Downstream repositories that vendor the pack do not have these files and must not attempt to run them. `__pycache__` directories created by Python imports under `.wavefoundry/framework/scripts/` are gitignored and excluded from `docs-lint` (wave `1p35d` / `1p35n`) — no manual cleanup needed.

  - Prior project-cache paragraph (also replace only on an exact match):

    > The framework test suite (`scripts/tests/`, `scripts/run_tests.py`) is a development-only artifact that lives in the Wavefoundry source repository and is **not included in the distribution pack**. Downstream repositories that vendor the pack do not have these files and must not attempt to run them. Framework processes keep Python bytecode only in the project cache `.wavefoundry/cache/pycache/` (gitignored by the managed block), never in `__pycache__` beside the framework sources; the first framework process after `.wavefoundry/framework/VERSION` changes flushes the cache, so every upgrade starts clean. `PYTHONDONTWRITEBYTECODE=1` or `python3 -B` makes a process read the cache without writing to it. The cache is refused when `.wavefoundry/cache` or `.wavefoundry/cache/pycache` is a symlink, or on Windows a junction or other reparse point. On macOS, Linux and WSL2 it mirrors absolute source paths; on Windows the mirrored path drops the drive letter, and a long path or a locked file only skips caching. A stray `__pycache__` under `.wavefoundry/framework/` is a defect to report, not routine cleanup.

  - Current paragraph (the `seed-050` **Framework Script Hygiene Rule**):

    > The framework test suite (`scripts/tests/`, `scripts/run_tests.py`) is a development-only artifact that lives in the Wavefoundry source repository and is **not included in the distribution pack**. Downstream repositories that vendor the pack do not have these files and must not attempt to run them. Ordinary framework processes keep Python bytecode in the project cache `.wavefoundry/cache/pycache/` (gitignored by the managed block), never in `__pycache__` beside the framework sources. The first cache-enabled process after `.wavefoundry/framework/VERSION` changes flushes the cache. `PYTHONDONTWRITEBYTECODE=1`, `python3 -B`, explicit read-only configuration or `WAVEFOUNDRY_DISABLE_BYTECODE_CACHE=1` disables project-cache reads and writes after configuration, with no flush, warm-up or pruning; the test runner respects those controls. Controlled read-only children also remove `PYTHONPYCACHEPREFIX` before interpreter startup. For externally configured direct invocations, unset `PYTHONPYCACHEPREFIX` at launch: configuration and the disabling switch cannot undo imports already executed during interpreter startup. Ordinary caching uses a process-wide prefix, including standard-library and site-packages bytecode; source digests and pack integrity checks do not authenticate cached bytecode. The cache is refused when `.wavefoundry/cache` or `.wavefoundry/cache/pycache` is a symlink, or on Windows a junction or other reparse point. On macOS, Linux and WSL2 it mirrors absolute source paths; on Windows the mirrored path drops the drive letter, and a long path or a locked file only skips caching (inferred, not yet run on Windows). A stray `__pycache__` under `.wavefoundry/framework/` is a defect to report, not routine cleanup.
- `AGENTS.md` contains **Git commits (operator-owned)** per `seed-050`; `docs/contributing/build-and-verification.md` contains a **Git commits** section aligned with that policy when the file exists
- `AGENTS.md` contains **Implementation Principles** (four behavioral rules: Ask when intent is unclear, Simplest solution first, Don't touch unrelated code, Flag uncertainty explicitly) per `seed-050` task 16; placed before `## Stage Gate`
- `AGENTS.md` contains **Implementation guard (product code)** when `docs/repo-profile.json` / `docs/repo-index.md` indicates shipped product code, per `seed-050`; backfill the section and thin-pointer startup lines when missing but the project is not documentation-only
- `AGENTS.md` contains **Codebase and documentation questions (auto-Investigate)** and **Agent platform routing** per `seed-050`; backfill when missing or when `050` changed
- `AGENTS.md` is compact: scan for planning sections that predate the current implementation (dot-notation API calls, milestone lists, MVP definition-of-done blocks) and for inline MCP tool-detail prose that belongs in the project's maintained MCP tool-surface contract; remove stale planning sections outright and replace inline tool-detail blocks with a one-line pointer to the behavior contract; target file length ≤ 320 lines after compaction
- `docs/agents/investigator.md` exists with `Role: investigator` and `Category: specialist` (`seed-211`)
- `wf render-surfaces` ran during upgrade (hooks + MCP + bin launchers + `render_agent_surfaces.py`)
- review-protocol reconciliation ran through that public renderer path even when Investigator is absent; `docs/agents/qa-reviewer.md` reflects seed 239, every enabled registry destination has one valid owned marker pair, and project prose outside markers was preserved
- when `docs/agents/investigator.md` exists: `.codex/skills/wf-investigate/SKILL.md` present (registry-rendered; a leftover pre-namespace `.codex/skills/auto-guru/` is stale-cleaned by the render pass); `.cursor/rules/auto-investigate.mdc` when `.cursor/` exists; `.claude/agents/investigator.md` when `.claude/` exists; tier-2 `wave:auto-investigate` marker blocks on `CLAUDE.md` and each enabled thin pointer (`project-context.mdc`, `.junie/guidelines.md`, `WARP.md`, `.github/copilot-instructions.md`) with no duplicate unmarked bullets outside markers
- `docs/agents/platform-mapping.md` documents auto-Investigate tier 1–3 routing when present in the repo
- when a skill host root exists (`.claude/`, `.codex/`, or `.agents/`): `docs/agents/platform-mapping.md` carries the Skills subsection seed-050 specifies (host skill directories, the rendered set, the gating rules), and its listed set matches the skill directories on disk after this upgrade's render pass; add or refresh it from disk when missing or stale, never from the seed's example list (seed-100 points `docs/prompts/index.md` at that section)
- do not hand-maintain hook logic or auto-Investigate marker bodies when the renderer can own them
- Hook regeneration may manage Copilot agent files under `.github/hooks/`, but it must not create or modify GitHub Actions workflows under `.github/workflows/` and must not touch local git hooks under `.git/hooks/`
- `.claude/settings.json` contains the tracked, platform-independent launcher wiring: the owned `PreToolUse` pre-edit entry omits its matcher so the classifier receives unfamiliar tool names; `PostToolUse` remains matched to `Edit|Write|MultiEdit|NotebookEdit`. Both resolve their Python bodies from Claude's `CLAUDE_PROJECT_DIR`, never the mutable caller cwd. Replace the previous owned pre-edit registration while preserving project commands; add or merge if partial. Unfamiliar pre-tools inspect only supported explicit paths; the broader subscription does not inspect shell commands or unknown schemas or add post-edit work. (Wave `1p35d` / `1p35n` retired the previous `PostToolUse` Bash -> `.claude/hooks/pycache-cleanup` row in favor of fixing `docs-lint` to exclude `__pycache__`.)
- `.claude/settings.json` also carries the renderer-owned MCP allow rules when the pack ships them: a `permissions.allow` array holding the read-tier `mcp__wavefoundry__*` rules, with exactly those entries listed under the top-level `wavefoundryManagedAllow` provenance key (the operator can add bounded writes with `wavefoundryAllowLowRiskWriteTools` or all write tools with `wavefoundryAllowWriteTools`). This is a **rendered artifact, not an agent edit**: verify it is present and that the provenance list matches the wavefoundry rules in the allow array; if the block is absent, let the next upgrade or a `wf setup` render it rather than hand-adding rules. An empty provenance alongside hand-maintained wavefoundry allow rules is the expected reading for a repo that carried those rules before the render existed, and it means those rules get no rename self-heal until the operator deletes them and lets the renderer re-emit them.
- Verify one managed `Stop` command per enabled host after repeated renders. Both launch `.wavefoundry/framework/scripts/stop_coordinator.py` with a 30-second timeout and `statusMessage` set to `Finishing Wavefoundry tasks...`. Preserve project commands even in mixed groups and retain other events.
  - Claude Code uses `.claude/settings.json` and `.claude/hooks/wf-stop.py` from `CLAUDE_PROJECT_DIR`. Replace the managed `honest-account.py` command. Remove the managed registrations for `session-capture.py` and `context-efficiency-project.py`. Leave existing copies on disk and do not generate them.
  - Codex replaces the assessment-only command in `.codex/hooks.json`. Keep the isolated `python3 -I -c` launcher and `commandWindows` variant rooted at the session working directory, without parent search or a Claude dependency.
  - Reconcile the Stop guidance in `docs/agents/platform-mapping.md` with seed 050. Both hosts capture session state, schedule projection and handle pending reindex work even with assessment off. Codex also checks existing index inputs in the background without a `PostToolUse` hook.
- Verify that `.claude/hooks/pre-edit.py`, `.claude/hooks/post-edit.py`, `.claude/hooks/wf-session-start.py` and `.claude/hooks/simulate-hooks.py` exist and that `SessionStart` (`startup|resume|clear`) runs `wf-session-start.py` per `seed-050`. Any leftover extensionless, `.sh`, `.cmd`, or `.claude/hooks/pycache-cleanup*` launchers from older installs may be deleted.
- `.claude/skills/wf-upgrade/SKILL.md` exists (standard SKILL.md with `name`/`description` frontmatter, rendered by the skill registry via `wf render-surfaces`) with the verified upgrade gate sequence, which opens and closes `framework_edit_allowed` and `seed_edit_allowed` with `wf_open_gate` / `wf_close_gate` (CLI fallback `wf gate open|close`) instead of hand-editing `.wavefoundry/guard-overrides.json`; a leftover flat `.claude/skills/upgrade-wave.md` from an older install is stale-cleaned by the render pass
- when the repository uses Cursor: `.cursor/hooks.json`, `.cursor/hooks/after-file-edit.py`, `.cursor/hooks/seed-warn.py`, `.cursor/hooks/framework-plan-warn.py`, and `.cursor/hooks/docs-lint.py` exist; `.cursor/hooks.json` pins workspace-root execution and points directly at the Python bodies; add if missing per `seed-050` Cursor Hook Contract
- when the repository uses Windsurf: `.windsurf/hooks.json`, `.windsurf/hooks/seed-protect.py`, and `.windsurf/hooks/docs-lint.py` exist; each entry declares `working_directory: "."` and points directly at the Python body; add if missing per `seed-050` Windsurf Hook Contract
- when the repository uses GitHub Copilot coding agent: `.github/hooks/hooks.json`, `.github/hooks/pre-tool-use.py`, and `.github/hooks/post-tool-use.py` exist; each command entry carries the verified `bash` and `powershell` fields plus repository-root `cwd: "."`; add if missing per `seed-050` GitHub Copilot Hook Contract
- `docs/agents/platform-mapping.md` reflects which supported platforms receive executable hooks (`claude`, `cursor`, `copilot`) and which stay prompt-driven (`codex`, `air`, `junie`, `warp`)
- `docs/prompts/index.md` contains an **Operating Rules** section (or equivalent) that references `.wavefoundry/framework/seeds/020-run-contract.prompt.md` as the authoritative run contract and carries the key behavioral rules inline; backfill when missing per `seed-100`
- canonical role docs (`docs/agents/implementer.md`, `docs/agents/planner.md`, `docs/agents/wave-coordinator.md`) each contain an **Execution contract** section with the role-relevant subset of rules from `seed-020`; backfill when missing per `seed-050` **Execution Contract in Canonical Role Docs**
- reviewer role docs (`docs/agents/code-reviewer.md`, `docs/agents/qa-reviewer.md`, `docs/agents/specialists/council-chair.md`) contain a **Review Rubric** or equivalent section referencing the preflight checks from `seed-020` **Prompt Preflight**
- `docs/contributing/agent-team-workflow.md` contains an **Execution contract** section carrying the current Execution-contract rule set from `seed-020` with a reference to it, and a **Retrieval Posture (All Lanes)** section carrying `seed-020` **Retrieval Rules**; `docs/contributing/review-and-evals.md` carries a one-line pointer to that section; backfill any of these when missing per `seed-150` task 5
- `docs/prompts/index.md`, `docs/prompts/prompt-surface-manifest.json`, and `AGENTS.md` shortcut tables remain **triplet-consistent** (no orphan public prompts, no duplicate shortcuts); they identify **Review plan** / `wf-review-plan` as the optional no-signoff plan stress test and **Review wave** / `wf-review-wave` as the required delivery-review path
- `docs/workflow-config.json` retains the docs-gate-required top-level **`wave_implement`**, **`wave_review`**, **`agent_memory`**, **`project_persona_generation`**, **`prompt_generation`**, **`factor_review_policy`**, and **`persona_review_policy`** sections; retain **`design_system_policy`** when applicable and backfill it with `{"governance": "evolvable"}` when absent
- `docs/references/roles.md` exists and stays aligned with metadata conventions when present in **Start Here**
- architecture hub and child docs under `docs/architecture/` reflect current `docs/repo-index.md` module roots and integration edges, or document explicit gaps
- `docs/repo-index.md` reflects the current source module structure — no missing modules, no stale module descriptions for code that no longer exists
- `docs/contributing/build-and-verification.md` reflects current build commands, test commands, required tool versions, and pre-commit hooks — and, when the repository vendors `.wavefoundry/framework/`, includes current **Wave framework pack upgrade verification** aligned with `040` task 16 and **Upgrade Wavefoundry** / step 0 semantics
- role docs, persona docs, and local lifecycle prompts reflect the current operating-memory contract (typed memory candidates plus close-time validation); no live surface still teaches journal capture
- `docs/SECURITY.md` and `docs/architecture/threat-model.md` reflect the current security surface — no undocumented endpoints, auth mechanisms, PII flows, or trust boundaries
- `docs/QUALITY_SCORE.md` reflects current enforced quality gates (linting rules, coverage thresholds, static analysis tools)
- `docs/RELIABILITY.md` and `docs/architecture/performance-budget.md` reflect current SLOs, runbooks, and capacity expectations
- Maintained behavior contracts in either layout are still consistent with current implementation; divergence and missing behavior contracts for behavior-contract-worthy components are acted on via `230-author-spec` (not only noted)
- `docs/missing-docs.md` (or `docs/gaps/missing-docs.md`) is current — new undocumented code areas are listed, resolved items are removed or moved to the `## Resolved / closed` table per `230-author-spec` §6 (in the canonical `docs/missing-docs.md`, that exact heading is what keeps the reconciliation scan from reporting a resolution note that names a retired surface; the legacy `docs/gaps/` path gets no such exemption, consolidate it per `seed-220`)
- thin pointers (`CLAUDE.md`, `.cursor/rules/project-context.mdc`, `.junie/guidelines.md`, `.github/copilot-instructions.md`, `WARP.md`) route accurately to current `AGENTS.md` content with no stale command references
- `.claude/agents/*.md` native agent files exist for all roles in `enabled_agent_roles` and are absent for roles not in that set; factor-review agents exist only for the active-lane factors in `docs/workflow-config.json` `factor_review_policy.applicable_factors` (not for every factor merely assessed `applicable` in `docs/repo-profile.json`)
- `docs/repo-profile.json` archetype and project identity fields accurately describe the current project scope (not the scope at init time)

### Wavefoundry 1.16 retired-model cleanup

For a target version `>=1.16.0`, the freshly loaded `--cleanup` process removes
only the exact retired Wavefoundry-owned BAAI cache components after the
installed canonical model set and a stable complete docs-and-code epoch in
the shared index database prove convergence. The upgrade lock is audit/recovery
state, not semantic publication authority. Cleanup runs before dashboard
restart and lock removal; dry-run deletes nothing.

A rehearsal against a scratch checkout can delete retired components from the shared workstation cache. Before apply, run `wf upgrade --dry-run`. An installed runner with preview support lists eligible component IDs in `retired_model_cleanup_planned` using its own allowlist. The 1.53 runner lacks this field. Apply checks the active model set and index epoch after reindexing.

Removal applies to the user-global model cache shared by every repository on
the machine, not a per-repository store. Sibling repositories still on older
framework versions re-fetch the retired models from Hugging Face on their next
index build. On offline or controlled machines, upgrade every repository
together so no sibling is left needing a network fetch.

Read the flat result fields directly:
`retired_model_cleanup_status`, `retired_model_cleanup_removed`,
`retired_model_cleanup_absent`, `retired_model_cleanup_unowned`, and
`retired_model_cleanup_failed`. A removal failure retains the upgrade lock with
`failed_phase=retired_model_cleanup` and returns nonzero. Correct the named
target and rerun the cleanup phase; that retry revalidates every authority and
remaining target before clearing the failure. Do not manually delete a cache
root or an unowned/custom-cache component.

Guardrails:

- Read the pack's mandatory `upgrade_protocol_version` and `minimum_runner_protocol` before extraction. Protocol 2 accepts only supported, non-decreasing integer metadata and returns `upgrade_protocol_invalid` for missing, malformed, unknown, or mismatched values.
- A protocol-1 runner must not extract a protocol-2 feature pack. Protocol-1 installations at version 1.8.0 or later upgrade directly with the same single matching `wavefoundry-<version>.zip` release package; do not install 1.14 as an intermediate step. A source below 1.8.0 stops before mutation and must first be upgraded to the supported floor. The agent first stops the Wavefoundry dashboard, disconnects/stops every Wavefoundry MCP server for this repository, and leaves the current host session idle; it then runs the response's exact `command_argv` through its ordinary non-MCP shell (equivalent to `python <package>.zip --root <repo> --confirm-hosts-stopped`). No operator-entered terminal command is required. The package verifies both embedded hashes, acquires lifecycle then publication/dashboard locks, atomically swaps only `.wavefoundry/framework/` with rollback retained, proves the installed runner is protocol 2, and immediately executes the exact hash-bound feature hop. After the package finishes or pauses, fully restart every attached host before any lifecycle mutation and follow its bounded structured recovery result. An already-loaded protocol-1 MCP wrapper predates the 1.15 response cap and cannot be retrofitted by the incoming pack; its compact bridge JSON is emitted last. If the host truncates or rejects that one legacy response, the agent — not the operator — uses its ordinary shell to detect the single installed package and run the same package/root/confirmation entry point after Wavefoundry services stop. A bridge is not a product release and may not contain or write project surfaces; there is no special upgrade package, and the normal structured `command_argv` remains authoritative whenever the host returns it.
- Protocol-2 Upgrade preflights config, every registered lifecycle carrier, and every non-closed declared wave before the first project write. It maps legacy enabled review to `enabled=true, delivery_mode=targeted` and disabled review to `enabled=false, delivery_mode=disabled`, replaces only recognized lifecycle sections, marks/reprojects non-closed declared waves for re-Prepare when the migration changes the policy (a no-op migration marks nothing and rewrites no wave), and never rewrites closed waves or prior event records. Ambiguous carriers fail with an actionable path and no writes.
- Upgrade holds the shared strict lifecycle lock before the publication lock for each process-bounded transaction. The fsynced JSON checkpoint is recovery state, not a lock. An interrupted process releases both locks; continuation reacquires them in the same order and repeats the appropriate preflight. Every other registered publisher fails fast with `upgrade_in_progress` until terminal cleanup.
- Council signoff keys: from this release new approvals are written as `council-readiness` and `council-delivery`. The earlier `wave-council-*` spellings stay valid in workflow configs, as `wf_review_event` input and in recorded history, and every reader accepts both, so no config, wave record or `events.jsonl` ledger needs rewriting.
- Review evidence status: from this release a finding recorded through `wf_review_event` may state `evidence.execution_status` (`executed`, `inferred`, `unverified` or `not_applicable`) to say how its claim was verified. The field is optional and an omitted status is stored as `executed`, so existing prompts, scripts and agent instructions that record findings need no change, and no record or `events.jsonl` ledger needs rewriting. Evidence that was not executed can open and record a finding; it clears no lane and completes no repair. Restart or reload the MCP server after the upgrade before recording a finding that is not `executed`: a server still running the earlier code refuses it with "dedup evidence must be executed".

- This upgrades the project's Wave Framework layer in the repository to the framework version currently available at `.wavefoundry/framework/` **after** step 0 when step 0 unpacks a root distribution zip, whether or not that version has been committed yet.
- It does not fetch a newer framework release on its own (step 0 only unpacks zips already present at the repository root).
- Step 0 is never a terminal success condition by itself; unpacking without the subsequent reconciliation and verification steps is an incomplete upgrade.
- Upgrade is incomplete if required repo-local outputs are still missing after the run.

## Delivery walkthrough reconciliation

Compare the existing Pause and Explain prompts with seed 100’s Pause instructions and the installed Explain template. Merge the references to seed 209’s **Recover the current decision** at their corresponding authored handoff and walkthrough steps. Preserve project wording and renderer-owned regions.

Render the missing Explain baseline and skill. Resolve the project's Prepare, Review plan, Review wave and Explain prompts through the public catalog. Merge planning Explain into the first two operator reports and preserve the isolated readiness prediction. Replace the earlier ask-and-wait delivery instruction with delivery Explain in the result. Point internal review instructions to the same report steps. Preserve authorized batch continuation and explicit holds. Reconcile the project's Explain prompt so both phases work through those callers and direct requests. Preserve project edits and vocabulary. Verify the shortcut in the catalog, manifest and agent routing table and the skill on each active host. On retry, leave prompts that already meet the contract intact.

Reconcile **Author behavior contract** in the shortcut catalog and manifest with the installed `docs/prompts/author-behavior-contract.prompt.md` baseline from seed 230. Preserve existing project instructions, and render `wf-contract` for enabled skill hosts once the prompt exists.

Reconcile Explain's inline text diagrams for terminal and unknown displays. When interaction helps, Explain may supply a local, self-contained browser view of the same cited facts. Keep that view optional. Independently, resolve the local Plan spec prompt through the project catalog. Merge any missing Dashboard flowchart syntax from seed 170 into that prompt's diagram section. Keep that syntax there for diagrams in planning documents. Preserve local terms, instructions and equivalent guidance. On retry, verify the syntax, each review caller and the shared Explain prompt, then leave current guidance intact.

## Project engineering principles

Use seed 050’s principles file mapping during the authored upgrade pass. Check the actual index, companion pages and entry links even on a retry or a reference-only change. Create missing files from the installed sources. The changed-seed log covers files under `seeds/`. Before extraction, retain the affected previous installed references for the editing pass. If extraction has already finished, use a retained copy or a release artifact verified against the previous installation. For comparison, resolve the previous and incoming framework links from their source directory and the project links from `docs/principles/`. Use seed 050’s link mapping when inserting framework guidance. Preserve working project-owned links. Compare the previous source, the incoming source and the actual local page. If the prior source is unavailable, preserve differing local bytes and name the missing source and the prior copy or project decision needed to resolve the difference. Merge changed guidance at a unique matching location and keep project wording, metadata and local links. Preserve local files when upstream is unchanged. If a local choice conflicts or placement is ambiguous, report that part for resolution. Resolve the Implement wave carrier through the project’s prompt catalog and applied prompt names. Preserve its local worker instructions. Check the root entry link and the worker brief, follow the resulting links from their project locations, and repeat the comparison to confirm it produces no further edits.

## Reader-centered writing reconciliation

The pack carries `.wavefoundry/framework/docs/writing-guide.md`; ordinary feature extraction delivers it even when no seed changed. During this upgrade, read the installed guide and inspect the actual destinations below. Setup and surface rendering do not merge this authored prose.

1. Reconcile the short writing reference from seed050 into `AGENTS.md` and from seed100 into the Operating Rules or equivalent in `docs/prompts/index.md`. For a fresh or missing destination, author it through its owning seed. Preserve local writing policy and explicit user-format precedence.
2. Reconcile seed233's reader-purpose, precision and sufficient-detail identity plus guide reference into the project's existing technical-writer role at `docs/agents/specialists/technical-writer.md` (or its configured canonical location). If that optional role is absent and disabled, leave it absent; when enabled, author it from seed233.
3. In `docs/prompts/upgrade-wavefoundry.prompt.md`, retain a same-run instruction to read and execute this exact section of `.wavefoundry/framework/seeds/160-upgrade-wavefoundry.prompt.md`. Keep this instruction outside renderer-owned regions. Existing reviewer carriers already load seed209's Executable Review Evidence Protocol; retain that route rather than copying its writing guidance.
4. For customized destinations, compare the old/new canonical clauses with current local content. Merge only uniquely identifiable canonical clauses or unambiguous additions; preserve local policy, additions and metadata. If intent conflicts or ownership is ambiguous, stop the affected merge and report the competing text for resolution. Do not overwrite a customized file or rewrite historical records, approvals or visions.
5. Verify the installed guide is readable and each selected reference reaches it. On retries inspect actual destinations even if the prior changed-seed list or diff is empty; already-current content needs no edit. Report missing guidance or stale references as incomplete delivery, not successful reconciliation. Use the existing upgrade validation and summary; add no review gate.

## Host-neutral orchestration reconciliation

When seeds 050, 100 or 180 or their lifecycle templates change, reconcile the host-neutral orchestration contract during the same upgrade editing pass. Seed 180 remains the policy owner; preserve project additions, metadata and renderer-owned regions. Compare each destination with its source and merge only the changed authored clauses at a unique location; if local intent conflicts or placement is ambiguous, present the conflict instead of overwriting it. Missing-only rendering preserves existing prose and is not proof that this merge happened.

| Source | Existing project destinations |
| --- | --- |
| Seed 180, via seed 100 | prepare-wave, implement-spec, implement-wave, review-wave, pause-wave, close-wave and agent-routing-concurrency under docs/prompts/; phase-specific pointers cover task-fit model selection throughout Prepare-to-Close, honest fallbacks, integration and independent handoff. |
| Missing-only lifecycle templates | Corresponding prepare-wave, implement-wave, review-wave and close-wave prompts; compare changed authored clauses even when the destination already exists. |
| Seed 050 entry/coordinator clauses | AGENTS.md and docs/agents/wave-coordinator.md; replace presumed child MCP inheritance with actual receiving-worker capability and the seed 180 fallback. |
| Seed 100 operating guidance | docs/contributing/agent-team-workflow.md and docs/agents/platform-mapping.md; concise pointers, not separate vendor policies. |
| Seed 050 Claude wrapper defaults | **Preferred upgrade cleanup:** inventory `model:` and `effort:` pins in verified Wavefoundry-managed Claude wrappers, including `.claude/agents/investigator.md` and framework-generated factor wrappers; filenames alone do not establish ownership. In the framework templates immediately before 1.26.0, the only shipped wrapper pin was `model: sonnet` in Investigator; factor wrappers had no model pin and no wrapper had an `effort:` default. This identifies the former template, not current operator intent; the protections below still apply. Remove inherited framework defaults when prior templates/history or scoped operator confirmation establishes their provenance, so host/task-level selection can apply. Preserve deliberate operator choices even when their values match an old template; current operator intent takes precedence over historical origin. Never infer ownership from a model name. For unknown, incomplete or conflicting provenance, retain the pin, recommend removing the specific `model:` or `effort:` line, and ask the operator before editing. Limit this cleanup to the selected fields; preserve other frontmatter, `tools:`, wrapper bodies and project-owned custom agents. Rerender and verify cleaned headers stay unpinned and intentional pins survive. Report removed, retained and unresolved pins in the upgrade summary. Fresh wrappers continue to omit model/effort defaults; this is an authored editing-pass cleanup, not an automatic renderer migration. The renderer also preserves `tools:` verbatim: compare each wrapper against seed 050 and add missing read-only retrieval entries when reconciling stale framework defaults. Preserve deliberate operator restrictions; surface any unresolved mismatch between the tools granted and the refreshed body instead of silently broadening permissions. |

Reconcile the seed 100 model-guidance link in the existing platform mapping. Retain project-specific routing choices alongside the link.

Verify the policy reaches each applicable destination, stale inheritance claims are removed from touched guidance, customization survives and a repeat merge makes no further changes. Run `wf render-surfaces` afterward for its managed regions, then the docs gate. Do not rewrite native host configs or create a model registry. This is an agent editing obligation, not an automatic prose migration claim.

Claude wrapper rendering preserves existing frontmatter. Malformed or ambiguous model/effort frontmatter leaves the wrapper byte-for-byte unchanged throughout rendering, warns on stderr and is excluded from the written list; fix the malformed file deliberately before expecting it to refresh. This stderr warning is not added to the upgrade summary channel.

Surface rendering in the normal installing upgrade runs the on-disk renderer in a fresh subprocess after extraction; it uses the newly extracted implementation. This does not reload agent definitions already held by a running host or worker. Start a fresh agent, or restart the host when it caches definitions, before relying on the changed defaults. Do not mutate user-global host configuration, environment variables, permissions, tool allowlists, active agents or another wave's files as a migration shortcut.

### Post-Git readiness instruction reconciliation

When seed 050 changes, merge its **Check readiness after Git changes** instruction into root `AGENTS.md`, preserving project-specific guidance. Verify checkout-changing operations and conflict stops require `index_health()`, that both freshness and `data.setup_readiness` are inspected, and that the no-MCP `wf setup --check --json` fallback is described as bounded readiness only. Keep host wrappers as pointers; do not install Git hooks or automatically execute recommended repairs. The one exception is the MCP server's own startup install of missing or version-incompatible declared dependencies, which seed 050 names.

## Wavefoundry tooling Python runtime guidance

**Wavefoundry tooling Python runtime:** this policy applies to Wavefoundry’s CLI, MCP server and indexing tools. It does not change the host project’s application language or runtime requirements (for example, Java and its JDK). Python 3.14 is recommended. Python 3.11 to 3.13 remain supported and receive security fixes only; python.org publishes no installers for those fixes, so a copy installed from python.org stops receiving them, while package-manager builds may continue. The minimum is still 3.11, and no removal release is scheduled. Dependencies must support the selected interpreter; this recommendation does not qualify every future Python release.

During the editing pass, reconcile this tooling-only policy into existing install/upgrade prompts and Wavefoundry Python support guidance, preserving project additions and renderer-owned regions. Explain the once-per-`wf` invocation and once-per-MCP-serving-start stderr notice, silent dry-run verification, and structured `setup_readiness.advisories` visibility. The advisory is nonblocking and must not be treated as a setup/rebuild action.

Use `.wavefoundry/framework/README.md` **Python runtime advisory and transition** for the deliberate transition: select newer PATH `python3` for both setup and the restarted host; stop all consumers before ordinary setup replaces an incompatible shared environment, or select and propagate an isolated `WAVEFOUNDRY_TOOL_VENV`. Setup does not install Python. Preserve pending recovery ownership and perform a full host restart after changing interpreters.

## Pending upgrade before pack selection

Before selecting a new pack, an ordinary upgrade checks for a retained run without
restoring or clearing its checkpoint. If one is pending, it reports the recorded
target, phase and explicit continuation instead of discovering the newest pack.
A default call does not resume work, validate memories, publish indexes or dismiss
the pending run. Use the reported continuation after the required host shutdown;
original-pack storage recovery still uses its verified `--pack` command with
`--confirm-hosts-stopped`. Supported explicit pack retries after partial extraction,
rendering or pruning keep their original-manifest and retained-pack checks; a
default call does not perform that repair. Invalid or ambiguous state is refused with inspection
and recovery guidance; preserve the checkpoint, receipt and retained archive.

CLI `--dry-run` uses the same retained-state decision before pack discovery:
exit 5 reports the existing continuation, and exit 3 refuses invalid, unreadable,
ambiguous or setup-owned recovery state. A dead PID alone never authorizes
checkpoint deletion. Neither outcome restores receipts, clears state or invokes
incoming preview hooks. Explicit verified `--pack` retries retain their existing
checks and preview that exact pack. Recovery phase flags do not execute a phase
when combined with `--dry-run`. Public MCP remains apply-only; its internal
preview handler has the same pending/refusal meaning. Ordinary previews still
disclose any migration preview logs they write.

## Check the Codex Stop hook

Relay `codex_stop_review` from upgrade or install audit results to Codex users.
An older preview may omit it. If the upgrade added or changed the project
Stop command, or a prior upgrade left it inactive, open Codex at the repository
root and use `/hooks`. Review the Wavefoundry command and its target before
trusting it. Leave trust to the operator. A successful install or upgrade
cannot confirm trust or execution. Keep this check advisory.

If `honest_account_check` is enabled, run `wf action-record assessment-report`
in a terminal and note the Codex decision count and time. With no other
sessions or automation active in the project, complete one fresh interactive
turn from the root. Repeat the report in the terminal. Look for one new
decision at the expected time and match the session and turn when available.
A question is unnecessary. Concurrent activity, unmatched evidence or a
timestamp alone is inconclusive. If no decision appears, check the project
root, the command in `/hooks` and the environment opt-out before retrying.
Never enable the pilot solely for this check.

## Lifecycle baseline drift report

Before extraction, the incoming extension compares each registered local lifecycle prompt and plan template with the installed and incoming templates. It ignores generated dates, line endings and complete renderer-owned regions.

- `overwrite` previews an unedited copy that matches the previous template. During upgrade, the Phase 1 renderer rechecks its digest and replaces it before docs validation and indexing. It keeps the local verification date and regenerates the owned regions. The upgrade summary lists each `replaced` path.
- `merge` identifies the incoming template to use when merging a local edit. The upgrade preserves the project copy.
- `preserve` covers current copies, earlier differences and unknown baselines. Compare differences by hand before replacing a project document. The renderer preserves links and skips destinations whose comparison no longer matches.

The dry run reports planned actions. A real upgrade captures the comparison in its checkpoint and carries the results into resume and cleanup. Setup continues to create missing baselines.

The installing dry run still prints the full extension source because it uses the previous runner. This is expected. Starting with the next upgrade, the dry run prints the zip entry name, SHA-256 and line count, and writes the exact source to `.wavefoundry/logs/upgrade-extension-module.preview.log`. Its final line and `preview_logs` name the log when written. If the write fails, inspect the named entry in the pack. The runner's own missing-capture notice also gains its `preserve` action on that next upgrade.

## Lifecycle document names

The conceptual seed is now `001-framework-lifecycle-overview.md` (formerly
`001-feature-wave-framework-overview.md`); its numeric seed identity remains 001.
The installing upgrade's fresh surface renderer moves these project guides before
review-policy reconciliation:

| Earlier path | Current path |
| --- | --- |
| `docs/contributing/feature-workflow.md` | `docs/contributing/delivery-workflow.md` |
| `docs/contributing/feature-wave-lifecycle-overview.md` | `docs/contributing/lifecycle-overview.md` |

The document migration preserves exact bytes and permission bits at the move
boundary. Subsequent rendering may reconcile the lifecycle guide's managed policy
region; project prose outside that region remains intact. Missing optional guides
are not created by this migration. Fresh seeding authors them at the current paths.
Both document pairs are preflighted before either move: an existing destination,
linked source, non-file source or path escaping the repository refuses the document
migration. Earlier upgrade phases may already have written their own outputs; this
is not whole-upgrade rollback. A concurrent destination is never overwritten.
If both names exist, preserve them, merge project guidance deliberately into the
current document, remove the superseded file, and rerun the upgrade. Successful
moves are idempotent; if an I/O failure interrupts later work, inspect the reported
paths and preserve both copies until the conflict is resolved.

Reconcile moved guides' titles and plain-text references during the upgrade editing
pass. The renderer repairs supported exact local Markdown links in eligible current
documents when the old source exists, or when the destination has its matching
registered managed region. It preserves historical records and ledgers. Unsupported
links and refused reads encountered by the bounded repair plan are reported for
manual review; dry-run preview describes the same planned edits without writing.
Rerun the docs gate after reconciliation.

An already-moved project-owned guide without a registered managed region is quiet:
its presence alone neither proves an incomplete migration nor authorizes link
rewrites. Any remaining legacy links need deliberate project edits. No managed
region or migration receipt is added to that guide. The registered lifecycle
overview retains its direct-document policy and phase obligations; mismatched
managed regions and conflicting old/new paths still receive diagnostics.

The filename and carrier registration changes alone do not change policy receipt
inputs or require re-Prepare. An upgrade that also changes actual policy inputs
still requires the normal re-Prepare; no historical approval or receipt is rewritten.
