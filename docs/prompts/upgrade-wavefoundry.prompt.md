# Upgrade Wavefoundry

Owner: Engineering
Status: active
Last verified: 2026-12-23

Shortcut: **`Upgrade Wavefoundry`** | Legacy: **`Upgrade wave framework`** / **`Upgrade wave context`**

**Check first when unsure:** `wf setup --check` (optionally `--root PATH --json`)
reports `ready` (exit 0), `action_required` (exit 1), or `indeterminate` (exit 2).
Follow the reported action: plain setup for local preparation, a host restart for
stale loaded code, or the retained owning command for pending recovery. Do not
substitute setup for a pending upgrade continuation. The check installs nothing,
downloads no models and does not repair or rebuild indexes. It is read-only for
application data; SQLite may create or update normal WAL/SHM coordination files.
It is a bounded readiness check, not a complete integrity, freshness or search-quality audit.

On native Windows, first diagnose local `python3` with `powershell -NoProfile -File ".\.wavefoundry\framework\scripts\diagnose_python.ps1"` from the repository root, including when this is an already-seeded checkout on a new machine. It needs no working Python, MCP or unfinished install row. If it fails or policy blocks the script, follow `docs/references/native-windows-support.md` for observed-stage probes, permitted user repair or IT handoff. Keep the canonical `python3` host command and existing config/index data; a working `python.exe` does not establish readiness. Verify `python3 --version`, `python3 .wavefoundry/framework/scripts/server.py --dry-run` and fresh-host MCP startup after repair. On first installation, a successful supported `python3` check permits setup to provision the tool environment before the server dry-run; do not require MCP bootstrap before its dependencies exist. Existing provisioned checkouts need no forced setup or rebuild merely for command repair.

Compare the project review handoff, Explain shortcut and host skills with seed 160’s **Delivery walkthrough reconciliation** during upgrade. Use its Pause and Explain merge instructions to carry seed 209’s **Recover the current decision** into both existing prompts.

Before extraction, retain the previous installed engineering references for comparison. During the authored editing pass, follow seed 160’s **Project engineering principles** section even when the seed diff is empty. Reconcile the situation index and companions under `docs/principles/` and the catalog-resolved entry links. Verify owner links from their published directory. Preserve differing local guidance if the previous reference is unavailable and report the input needed to complete that merge.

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
2. Check `python3 --version` (3.11 or later) using the [native Windows guide](../references/native-windows-support.md). Obtain the original executable `wavefoundry-1.59.0.q7yp.zip` from the [official 1.59.0 release](https://github.com/coryhacking/wavefoundry/releases/tag/v1.59.0). Keep it outside the checkout. Have model set 3 available for indexing. In PowerShell set `$pack` to the full archive path. Run `Get-FileHash -Algorithm SHA256 -LiteralPath $pack` and compare with `875f9fb2304b9e55237f31719025d2a76a4345b47b00701088256b5a5ea247da` before executing it.
3. In an external PowerShell window run `python3 "$pack" --root . --confirm-hosts-stopped --dry-run`. Review the preview. If it succeeds and the inputs are unchanged, run `python3 "$pack" --root . --confirm-hosts-stopped`. The archive checks its payload and runs the incoming code. Retrying the installed command would repeat the old check.
4. Inspect the checkpoint and child output. Only treat exit 3 as a storage pause when the checkpoint and child message both identify `storage_restart_required`. The outer result can say `failed`. Keep hosts stopped and use the **child** storage message’s `command_argv` in `stdout` with the newly installed runner, retained `--pack`, `--yes` and `--confirm-hosts-stopped`. The outer zip retry cannot resume an open checkpoint. For `failed_phase=docs_gate` or `post_docs_gate`, resolve the reported findings first, then run `.\.wavefoundry\bin\wf.cmd upgrade --root . --resume-after-gate`.
5. Finish the reported reconciliation and index steps. If prompted after publication, run `.\.wavefoundry\bin\wf.cmd upgrade --root . --cleanup`. Verify `1.59.0+q7yp`, successful cleanup and no pending upgrade before restarting hosts. This build can print `Verified private pack retained` after removing its embedded copy. Check the exact recorded path under `.wavefoundry/upgrade-assets` and the upgrade checkpoint. If either remains or ownership is uncertain, preserve the evidence and contact support. Never remove a retained file by hand.

For any other build, unexpected file change, hash mismatch, missing continuation or repeated refusal, stop and contact release support. Preserve the archive, logs, backup and any receipts. Obtain a verified replacement before retrying from the recorded phase. Do not patch the runner, delete proof or bypass validation.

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

Storage conversion and index publication do not depend on memory curation. Preserve their retained receipts and ordinary owning continuation; never copy the memory database into staging or edit receipts to force progress.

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

## Purpose

Upgrade the Wave Framework operating surface in a target repository. Reconciles the rendered local docs, prompt surface, platform hook/config surfaces, the repo-local Codex bootstrap launcher, and `AGENTS.md` with the current canonical framework source.

**Standard upgrade path and first-hop retry protection:**

Use the normal MCP-first `wf_upgrade()` flow, including index update and cleanup, when MCP is attached; use the documented installed CLI fallback only when MCP is unavailable. Upgrading from an older protocol-2 runner does not require inspecting it for `_save_old_manifest_snapshot` or staging a newer runner outside the destination.

The first upgrade into 1.22.0 runs with the installed older runner, so it does not gain the new original-manifest snapshot protection merely by extracting the new files. If that first attempt is interrupted after replacing the MANIFEST, a retry may lack the original authority needed to remove retired framework files. This first-hop risk is accepted in favor of retaining the standard upgrade path. Subsequent upgrades launched with the fixed installed runner preserve the original manifest for retry-safe pruning.

When `.wavefoundry/upgrade-manifest-old.json` exists, preserve it and retry the same target pack. Do not delete it or switch targets to bypass a pending-recovery refusal; only observed successful pruning retires it. A snapshot cannot reconstruct authority already lost by an earlier unfixed attempt; do not guess retired paths in that case. Existing preflight, permission, host-quiescence, reconciliation, index, cleanup, and protocol-1 bridge requirements remain unchanged.

## How Framework Updates Work

Use this prompt when the repository is already seeded and you want it to adopt a newer Wavefoundry framework pack or reconcile against a newer local `.wavefoundry/framework/` tree.

The expected operator flow is:

1. Put the new framework in reach of this repository.
   - Usually this means building or placing `wavefoundry-MAJOR.MINOR.PATCH.<build>.zip` in the repository root, `~/.wavefoundry/`, `~/.wavefoundry/dist/`, or `~/Downloads/`. For offline model setup, place the feature ZIP and the model-set asset it declares (`wavefoundry-models-2.zip` for Wavefoundry 1.16.0 through 1.17.0; `wavefoundry-models-3.zip` after, same weights and embedding identity, one reference file corrected) in any of those standard distribution directories. Discovery ignores model assets as framework packs, selects the exact declared model-set version, and setup verifies its component hashes and licenses before indexing.
   - **Verify a downloaded release asset first.** Immediately after downloading any release asset (the feature `.zip`, the combined `.with-models.zip` or the model companion), and before extracting it, running it with `python3 <zip>` or running **Upgrade Wavefoundry** while it sits in the repository root, `~/.wavefoundry/`, `~/.wavefoundry/dist/` or `~/Downloads/`, compare its SHA-256 with that asset's single line in the release's `SHA256SUMS`: `shasum -a 256 <zip>` on macOS, `sha256sum <zip>` on Linux and WSL2, or `(Get-FileHash -LiteralPath <zip> -Algorithm SHA256).Hash -eq '<hex>'` in Windows PowerShell (`-eq` ignores case). Stop if the digest differs or the asset has no line or more than one. Releases published before `SHA256SUMS` was added have none; for those, compare against the SHA-256 digest GitHub shows beside the asset on the release page, and stop if none is shown. This checks the downloaded bytes against a digest published in the same GitHub release: it catches corruption, truncation and a copy altered after it left the release, but not a replacement by someone able to edit the release, who could edit `SHA256SUMS` too. When GitHub labels the tag Immutable, the release attestation also binds its published assets. Older mutable releases, including 1.57.0, retain checksum verification. A pack you built locally has no `SHA256SUMS` and needs no download check.
   - If the repository already has the desired newer `.wavefoundry/framework/` tree staged locally, the upgrade runs against that tree directly.
   - **Never `ls` for the pack to decide whether one exists.** It almost always lives in `~/.wavefoundry/dist/`, not the repo root, so an empty `ls wavefoundry-*.zip` at the repo root does **not** mean there's no pack. Determine it only via `wf upgrade --detect-zip` / `--list-zips` / `--dry-run` (see *Agent-safe zip discovery* below).
   - A standard-only upgrade checks the managed model-set identity but does not replace a verified cache with an unpinned upstream revision. If its release-pinned policy is newer, it retains the working cache and names the matching companion as the deterministic update path; missing models still use the normal setup download path.
2. Run **Upgrade Wavefoundry**.
   - If a root `wavefoundry-*.zip` is present, upgrade automatically unpacks the newest matching zip first.
   - It then regenerates tracked platform surfaces, reconciles docs/prompts/config, and validates drift.
3. Reload the MCP server **in-process** when the upgrade finishes.
   - The upgrade reloads the server code in-process — call `wf_reload_mcp()` (or run `wf_upgrade` cleanup, which reloads automatically). Tool additions/removals and description changes dispatch `notifications/tools/list_changed`, but the reload response proves only server-side registration/dispatch, not client adoption. A model invocation already in flight may retain its start-of-turn tool schema: check from a fresh turn first, reconnect MCP if still stale, and use a full host restart only as the final fallback.
   - A reload re-executes only the implementation module (`wf_server/server_impl.py`) and re-registers the tools; modules the server already imported (`chunker`, `setup_readiness`, the `index_*`, `sqlite_*` and `graph_*` modules and others) keep the version the host started with, so after an upgrade the process can run a mix of old and new code. When the upgrade changed any of them, setup readiness in the reload result reports `loaded_code_stale`: restart the host (quit and relaunch) to load them. `runner_stale: false` does not rule that out, because it covers only `server.py` and `venv_bootstrap.py`.
   - **Exception — upgrades that RENAME MCP tools require a full restart of every attached host (or fresh sessions), not a hot reload.** The 1.14.0 release renames the whole tool surface (`wave_*` to `wf_*`/`memory_*`/`index_*`), including the reload tool itself: upgrading sessions still hold the OLD in-memory tool names, and the hot-reload path cannot re-register the renamed reload survivor from inside an old process. After upgrading across such a boundary, fully quit and restart every attached agent host (or start fresh conversations); until then old sessions' tools are stale and renamed-tool calls fail. The reconciliation scan lists the old-to-new tool renames alongside the retired-wrapper findings. Stale `mcp__wavefoundry__<old-name>` allow rules split by ownership: rules the permissions renderer recorded emitting into the committed `.claude/settings.json` (its `wavefoundryManagedAllow` provenance) **self-heal on the upgrade render** and surface only informationally in the `renderer_provenance_flags` channel; everything else (`.claude/settings.local.json`, non-provenance `settings.json` rules, per-host equivalents) still surfaces in the operator flags channel, and the operator must update those rules or every renamed tool call will prompt.
   - **Exception: a cutover-active 1.15 events-only review-evidence upgrade run requires a full restart of every attached MCP/agent host, including the invoking one, not a hot reload.** The restart requirement is scoped: `restart_required` is true only on cutover-active runs (the run removed a retired review-evidence sidecar or the stale v1.13 root lock, or the installed version predates 1.15; an unknown installed version is treated fail-safe as pre-1.15). On a cutover-active run the upgrade suppresses its own automatic in-process reload at both automatic-reload phases, removes `wf_reload_mcp` from the suggested next tools, and instructs the full host restart in the response; do not reload in-process on such a run. The suppression executes in the invoking host's already-loaded server code, so it is guaranteed only when that host already runs 1.15-or-later code; an upgrade invoked from a pre-1.15 host may still fire its old unconditional in-process reload, which loads the new module but does not substitute for the full restart; the full-restart instruction, delivered in the upgrade summary, stands either way. Ordinary post-1.15 upgrades, and reruns on an already-converged repository, keep the normal in-process reload flow above and report no cutover restart requirement.
   - If you use Codex, the MCP server reloads from the committed `.codex/config.toml` automatically — no re-registration needed after upgrade.
4. The index update runs **automatically** at the end of the upgrade.
   - The upgrade's final phase updates **both** the semantic indexes and the graph, each version-aware: an incremental update normally, auto-escalating to a full rebuild when its version advanced — semantic on a `CHUNKER_VERSION`/model bump (re-embed, minutes), graph on a `GRAPH_BUILDER_VERSION` bump (graph-only re-extract, ~10–30 s). You do **not** run a separate index command for a normal upgrade.
   - A manual `index_build(...)` / `--update-index` call is only for re-running after the agent editing pass or recovering a backgrounded code build (see the Verification Checklist).
   - So a graph-builder bump materializes **during the upgrade**, symmetric with the semantic indexes — no manual step. (The first-query in-process auto-rebuild remains a safety net.) **1.8.1** bumps `GRAPH_BUILDER_VERSION` only (32→35) → a graph-only re-extract (no re-embed) carrying the new edges/nodes: cross-language confidence promotion, `reads_config`, `instruments`, `.properties`/`.yml` config-key nodes.
   - **Index writer compatibility:** protected runtimes refuse stale writes with restart guidance and preserve newer graph, semantic, lexical and chunker/walker state. The first upgrade from an unprotected host requires the confirmed fresh-CLI handoff above before publication, even when the schema is unchanged; reloading afterward cannot retroactively protect it.

What this prompt is not:

- It is **not** packaging. Packaging creates a new zip in the framework source repo.
- It is **not** init. Use init only for first-time seeding or legacy routing cases.
- It is **not** a manual unzip checklist. Root zip adoption is built into the upgrade flow.

**Supported operator environments:** native Windows, WSL2, macOS, and Linux are first-class. Prefer the MCP path or the cross-platform `wf` / `wf.cmd` dispatcher for the host; structured argv is authoritative and display commands are rendered for the detected platform.

**Wavefoundry tooling Python runtime:** this policy applies to Wavefoundry’s CLI, MCP server and indexing tools. It does not change the host project’s application language or runtime requirements (for example, Java and its JDK). Python 3.14 is recommended. Python 3.11 to 3.13 remain supported and receive security fixes only; python.org publishes no installers for those fixes, so a copy installed from python.org stops receiving them, while package-manager builds may continue. The minimum is still 3.11, and no removal release is scheduled. Dependencies must support the selected interpreter; this recommendation does not qualify every future Python release. Follow `.wavefoundry/framework/README.md` **Python runtime advisory and transition** when deliberately changing interpreters: select PATH `python3` for setup and the restarted host, stop shared-environment consumers or propagate an isolated `WAVEFOUNDRY_TOOL_VENV`, and retain existing recovery ownership. The advisory never performs that transition automatically.

**Python requirement:** Python 3.11 or later is required. Framework dependencies are installed into a shared tool environment at `~/.wavefoundry/venv` (or `$WAVEFOUNDRY_TOOL_VENV` to override); `wf setup` is the operator command to create/populate it and run the index setup flow when the dispatcher is on PATH. If `wf` is not on PATH, use the setup step documented in the install prompt.

## Upgrade Steps

**MCP-first (do this when the Wavefoundry MCP is attached).** Drive the upgrade with the **`wf_upgrade()`** tool — it runs the phases for you (pre-flight → adopt the highest pack → extract → render surfaces → prune pack-removed files → docs gate → index update), then, after the agent editing pass, `wf_upgrade(phase="cleanup")`. A completed primary run already updated the index, so call `wf_upgrade(phase="update_index")` before cleanup only when the editing pass changed indexed files or `data.summary.index_update` reports a publication failure (a dependency-provisioning failure is recovered through `wf setup` instead); a server without this change still names `update_index` unconditionally in its `next_step`, which is harmless but repeats the index update. Poll/inspect the lock state with **`wf_upgrade_status()`** between phases and **before any reload/restart**. This mirrors the "prefer MCP over shell launchers" parity used for docs validation: the tool does the mechanical reconciliation (prune the retired files, re-render to `bin/wf`, re-heal the `python3` command) automatically — going manual and skipping those phases is exactly what leaves stale surfaces behind. **The steps below are the no-MCP CLI fallback (`./.wavefoundry/bin/wf upgrade` on POSIX, `.\.wavefoundry\bin\wf.cmd upgrade` on native Windows)** — follow them only when no MCP host is attached; they are not the default path. **Read the response's `data.summary` block** for computed fields — `from_version`/`to_version`, `pruned_count`, `docs_gate`, `index_update`, `failed_phase`, `is_major_or_minor`, and the `reconciliation` findings list — plus the top-level `next_step`; do not regex-scrape the raw `output` for these. **Phase semantics (wave 1p8kz):** the PRIMARY/default call — `wf_upgrade()` (phase `preflight_to_docs_gate`) — already returns `data.summary`, **including the `reconciliation` findings**. The reconciliation scan + `summary.reconciliation` run on **every upgrade** — any version delta, including a patch bump (e.g. 1.9.4→1.9.5) and a same-version build-successor (a rebuilt pack at the same semver during testing) — because a patch or build-successor can change or RETIRE a surface too; `is_major_or_minor` is an **informational** field only and no longer gates the scan. Read `data.summary` directly from that primary response — you do **not** have to wait for the `cleanup` phase. The `wf_upgrade(phase="cleanup")` call additionally prints the full human-readable operator summary prose (and reloads the server on non-cutover runs; on a cutover-active run the reload is suppressed and the response instructs a full host restart instead); both emissions are rendered from one builder, so their structured fields agree except on two provenance keys: the cleanup emission always carries `summary_schema_version`, which the primary emission carries only when its summary came from the delegated producer, and a degraded primary additionally carries `summary_source_degraded`, which a cleanup emission never carries. See **Reading token presence** below before reporting a missing token.

If MCP is unavailable, run `wf upgrade --status` from the checkout to read the retained upgrade state as JSON. You can select another checkout with `--root PATH`. The command works with the system Python and leaves the lock and checkpoint intact. An unreadable or malformed lock needs inspection. A retained PID alone does not establish that its process is still running.

**Reconciliation on every upgrade (the upgrade runs a scan; you act on it).** On **every upgrade** — any version delta, including a patch bump and a same-version build-successor, since a patch can change/retire a surface during testing (`is_major_or_minor` is informational, not a gate) — after the mechanical phases complete the upgrade **runs the retired-surface reconciliation scan** (`reconcile_scan.py`, shipped under `.wavefoundry/framework/scripts/`) over THIS repo and surfaces an actionable `file:line → suggested wf form` list in the operator summary (`wf_upgrade`'s `summary.reconciliation` field; the human prose lists the same). The scan flags docs/prompts/configs/scripts that named a framework surface the bump **changed or RETIRED** — e.g. the 1.9.0 cutover retired the `.wavefoundry/bin/*` wrappers in favor of the cross-OS `wf` dispatcher, so a local doc still naming `.wavefoundry/bin/<wrapper>` is now a broken instruction. The scan consumes the single retired→new map co-located with `_RETIRED_BIN_WRAPPERS` in `render_platform_surfaces.py`: renames map 1:1 to `wf <subcommand>` (e.g. `docs-lint`→`wf docs-lint`, `wave-gate`→`wf gate`, `wave-dashboard`→`wf dashboard`), and `mcp-server` has **no** `wf` form — remove/rewrite it (the MCP server launches via `python3 .wavefoundry/framework/scripts/server.py`). The scan is **report-only** (it never auto-edits repo docs): repair each live instruction, then re-run the drift detection in the Verification Checklist. When a finding is truthful historical narrative rather than a live instruction, verify its exact line and heading context, then record the printed `v2:` `disposition_key` once with status `historical-record` in `docs/reconcile-dispositions.json`; the complete audit scan still retains it while the reported reconciliation channel suppresses only that unique v2 finding. Existing 16-hex legacy entries remain byte-preserved but never suppress: zero candidates are dormant, one candidate reports `legacy-reclassification-required` with its proposed v2 key, and multiple candidates report `legacy-ambiguous`. Duplicate v2 fingerprints report `v2-ambiguous`; malformed and unknown-version keys also fail open. Never auto-rewrite the operator-owned store. A project-specific agents-layer prompt finding is never auto-renamed: follow its suggestion to merge unique project guidance into `docs/prompts/review-plan.prompt.md`, remove the obsolete agents prompt, and rerun the scan. The scan's baked-in exclusion set never flags the framework pack tree, the generated index, `docs/waves/`, `docs/reports/`, `CHANGELOG.md`, journals/snapshots, or test files.

**Focused readiness re-review.** Reconcile Prepare/Review guidance to seed 209’s **Focused readiness re-review**. New optional section attribution and exact receipt snapshots support cumulative comparison from each lane’s last approved receipt, with prior evidence and full amended-plan access. Old receipts/ledgers need no rewrite or snapshot backfill. Missing, corrupt, cleaned or incompatible aids and bounded-output limits are explicit and lead to full-text inspection or normal full review. Snapshot availability adds no gate and transfers no approval; existing receipt identity, invalidation, lane selection and deferral authority are preserved.

**Disposable work.** Verify the renderer-managed `.gitignore` block includes `.wavefoundry/work/` (seed 050); run the supported surface renderer if it does not. Preserve unrelated rules and report tracked runtime paths without automatically untracking them. Existing waves gain their owned prefix-keyed work area on their next successful mutating Create/Prepare/Implement/Reopen call; inspection and upgrade do not migrate historical evidence or create per-wave work. Follow seed 180’s **Disposable work** lifetime and preservation rules. The upgrade report lists leftover work folders (`work_leftovers` in the summary, with `work_root_state`): folders whose record is closed, completed or archived, or not found in this checkout (it may exist on another branch), each with its path, state, logical bytes and completeness. The inventory reads metadata only, never follows links or crosses devices, and stops after 10,000 entries, so an incomplete count is a lower bound. It deletes nothing. Relay the list and its next action to the operator; `wf_audit` reports the same inventory in `data.work_root`. To reclaim one folder after the upgrade has finished (the tool, preview included, is refused while an upgrade checkpoint is present), preview `wf_cleanup_work(work_key='<key>')`, show the preview to the operator and call `mode='apply'` with its `confirmation` only when the operator directs cleanup of that key in the current request. Seed 190 states the token's bindings, the refusals and partial-failure handling. Native Windows supports cleanup when the `ctypes` API and ABI checks pass at startup and each operation verifies its handles. If the backend is unavailable, close preserves work, preview issues no token and apply refuses with `safe_work_io_unsupported`. Windows Server 2025 build 26100 with CPython 3.12.10 passed the native cleanup tests.

**Reconciliation scope and limits.** The scan prunes known generated/cache directories before descent, including `.build` at any depth, `.git`, `__pycache__`, `node_modules`, the framework/index/cache/work/history trees and repository-root `.local` and `target`. Ordinary content follows Git ignore decisions, including nested rules, exceptions and tracked-file behavior. Required live instruction, lifecycle-prompt, role, skill and host-configuration carriers remain inspected through exact registered paths and bounded direct members of their live directories, even when ignored; this does not recursively include an ignored host folder or override generated/history exclusions. TOML is included only for `.codex/config.toml`. Non-Git roots use the same static scope and limits. A required Git query failure, refused eligible read or exhausted work budget reports incomplete, never a clean empty scan. Existing time, entry, file, byte and finding limits remain in force; build artifacts are preserved, and upgrade reporting uses this same scanner. A project can declare evidence folders the scan skips under `reconcile_scan.excluded_dirs` in `docs/workflow-config.json`, the folder-level alternative to one `historical-record` disposition per finding. Entries are repo-relative folders matched by prefix. An entry that is absolute, contains `\`, an empty, `.` or `..` component, starts with a dot-directory, lies under `docs/`, overlaps a registered carrier or the plans or waves root, or names a file or link is refused and excludes nothing. `AGENTS.md`, `CLAUDE.md` and `WARP.md` inside an excluded folder are still scanned, and the upgrade summary lists every excluded and refused folder under "Disposition-store diagnostics".

**Host permission/allow-rule files (three channels: self-healing vs operator).** The scan never folds host permission/allow-rule files (`.claude/settings.json`, `.claude/settings.local.json`, `.cursor/settings.json`, and per-host equivalents) into the editable `summary.reconciliation` list; agents cannot self-edit those files under host auto-mode guards. It still inspects them and partitions the hits by ownership: stale rules **inside** the permissions renderer's `wavefoundryManagedAllow` provenance in the committed `.claude/settings.json` are **SELF-HEALING** (`summary.renderer_provenance_flags`: the upgrade/install permissions render prunes/replaces them automatically; the upgrade renders surfaces before it scans, so these are informational), while everything else (all of `.claude/settings.local.json` and `.cursor/settings.json`, plus any non-provenance `settings.json` entry, including operator-authored rules that happen to name a wavefoundry tool) stays in the operator channel (`summary.host_permission_flags`): **flag it for the operator**, name the stale rule and the new `wf <subcommand>` form, and let the operator make the edit. The upgrade also names the rendered permissions delta (added/removed `permissions.allow` entries) as an explicit consent line in its output.

**When the permissions block first appears, and who can trigger the render.** A fresh install and a protocol-bridge upgrade render the permissions block immediately. An ordinary upgrade of an existing target also renders it during that same upgrade, but only because of deliberate backstops in the upgrade's later phases: the in-process orchestrator that runs the surface-rendering phase is pre-extraction code, so on the transition upgrade that phase runs the OLD renderer, which has no permissions switch. The backstops run only from phases the upgrade executes in a SEPARATE process on the freshly extracted code, which is what closes that old-code window. The cleanup phase carries the site every upgrade path reaches (`wf upgrade --cleanup` on the CLI, `wf_upgrade(phase="cleanup")` through MCP); the index-refresh phase carries a second one for the flows that run it. Without them the block would first appear one full upgrade cycle later. Rendering is **operator-approved rather than structurally unreachable by an agent**: `wf_upgrade` is an ordinary agent-callable tool whose first phase renders, so an agent can trigger the render, at the levels the operator selected. The default allows read tools, `wavefoundryAllowLowRiskWriteTools` adds bounded writes, and `wavefoundryAllowWriteTools` adds every write tool. No low-risk member can trigger a permissions render. Passing the renderer's include-permissions switch through the `wf` dispatcher is an accepted residual outside the threat model, since an agent with unrestricted shell access can write `.claude/settings.json` directly. The knob's home is protected by the **host** (which prompts before an agent edits `.claude/settings.json`) plus prompt policy, not by framework-enforced isolation: the framework's own pre-edit guard on that file is the `framework_edit_allowed` gate, which an agent can open, so writing the knob takes the same capability as writing the rules by hand. If the committed `.claude/settings.json` already carried the wavefoundry allow rules by hand, the render claims nothing, `wavefoundryManagedAllow` stays empty, and those rules get no rename self-heal; the consent output reports them as already present and left unmanaged. To hand them over to the renderer, delete those allow rules and let the next upgrade or `wf setup` re-emit them.

**Upgrade REPORTING no longer waits a cycle (and what still does).** The same old-code window used to apply to the upgrade's own reporting: the primary-phase summary sentinel was built by the pre-extraction orchestrator, so any change to what the upgrade reports shipped one upgrade late and produced false "the fix does not work" field reports. That window is now closed structurally: the parent delegates the primary-phase summary (and the reconciliation scan it embeds) to a subprocess running the freshly extracted tree's `upgrade_wavefoundry.py --emit-summary`, behind a pinned entry-point contract carrying a `summary_schema_version` token (a tripwire against silent drift: deliberate versioned evolution is supported by bumping the token, and old runners then degrade with a marker for one transition run); any delegation failure degrades to the parent's own in-process summary marked with `summary_source_degraded`, never a silent substitution. Three class boundaries matter when reading upgrade output: (a) sentinel-carried summary fields take effect on the upgrade that installs them; (b) behavior-class fixes (what the upgrade DOES mid-run) still need a pack hook bridge, like the permissions backstops above, to act on their installing upgrade; and (c) server-resident response fields (`runner_stale`, diagnostics composition, response bounding) are computed by the running MCP server and still require a full host restart on every release. One residual fires exactly once per target: the upgrade that first installs the delegation is still driven by a pre-delegation parent, so that single transition run reports an old-schema summary. Do not report that one transition run's old-schema summary as the backstop failing to work; every later upgrade reports on fresh code.

**Dependencies and setup readiness after an upgrade.** The upgrade installs the declared dependencies as its own step before Phase 4 indexing. If that install fails (offline, proxy or TLS interception, application control), the index update does not run: the summary's `index_update` reads `not run: dependency provisioning failed; run wf setup` (the recommended command is `wf setup`), `dependency_provisioning_failed` is `true`, and `wf_upgrade` returns a `dependency_provisioning_failed` diagnostic instead of an index publication failure. The cleanup summary carries `setup_status` (`ready`, `action_required`, `indeterminate` or `not_assessed`), `setup_reasons` and `setup_command`; when cleanup does not record a new setup baseline (the prior one describes another environment, or the index or dependency step failed), these report the assessment against the baseline left in place, which is what later readiness checks report, so the summary never says `ready` while they say otherwise. When setup is not ready after cleanup, `next_step` recommends `setup_command` ahead of `wf_reload_mcp` (report it to the operator and ask before running it). Transition runs: the setup fields come from the new-code `--cleanup` process, so they appear on the upgrade that installs them. The separate dependency step changes what Phase 4 does, and on the default path of both `wf upgrade` and `wf_upgrade()` Phase 4 runs in the pre-extraction orchestrator, so it takes effect from the next upgrade (it applies at once when Phase 4 runs as a new-code process: `--update-index`, `--rebuild-index`); that transition run still installs through the Phase 4 child's own dependency check, and if that install fails the upgrade completes but reports an index publication failure recommending `index_build`. On that run, follow the cleanup summary's `setup_command` (`wf setup`) instead: `index_build` cannot install a missing package. The new `next_step` is computed by the running server, so it appears after `wf_reload_mcp` or a restart onto the new code. Do not report either transition run as the fix failing.

**Reading token presence (do this before reporting a missing token).** `summary_schema_version` is NOT delegation-exclusive: the cleanup phase's emit site carries it too, on both the success and the failure branch. Present, it says only that post-extraction framework code rendered THIS summary; it never says which emitter produced it, and it never claims the upgrade succeeded (`failed_phase` is the success discriminator). Absent, it has three distinct causes and a field report must name which one applies instead of reporting a bare "absent":

1. **The in-process degradation fallback produced the summary.** Always accompanied by `summary_source_degraded`, which names the delegation failure class.
2. **The runner predates this contract.** Distinguished by `to_version`.
3. **No summary was emitted at all.** An interrupted phase can emit no sentinel; inspect the retained failure and follow its matching recovery before cleanup.

"A sentinel was emitted without the token" and "no sentinel was emitted" are different observations with different causes. Report them as different observations; collapsing both into one "absent" reading is the reporting half of the defect this contract exists to remove.

**Versioning contract:** Releases use `MAJOR.MINOR.PATCH` semver. The version appears as `MAJOR.MINOR.PATCH+<build>` in `VERSION` and `framework_revision`, and as `wavefoundry-MAJOR.MINOR.PATCH.<build>.zip` in filenames. See `docs/architecture/decisions/12tm5-adr semver-versioning-contract.md` for the version bump policy.

**Distribution directories:** `upgrade_wavefoundry.py` searches the repository root, `~/`, `~/.wavefoundry/`, `~/.wavefoundry/dist/`, and `~/Downloads/`, then picks the highest semver zip. For a given version and build, discovery prefers a lean pack over its combined counterpart across all search paths. Among eligible packs at the highest numeric version, the newest modification time takes precedence, then the build suffix breaks a timestamp tie. Read the selected path from `--detect-zip` or the `*` marker in `--list-zips`. Non-matching filenames are skipped silently.

**Agent-safe zip discovery (use these, not `ls`):** Never use `ls`/`find` to locate or choose the pack. Two reasons it gives the wrong answer: (1) it only sees the directory you point it at — the pack usually lives in `~/.wavefoundry/dist/`, so `ls wavefoundry-*.zip` at the repo root finds nothing and an agent wrongly concludes "already current / nothing to upgrade"; (2) `ls -1 ~/.wavefoundry/dist/` sorts lexicographically and ranks `wavefoundry-1.3.9.*.zip` *above* `wavefoundry-1.3.30.*.zip`, selecting a stale pack. Use the script flags instead — all run the same semver comparator over all five search paths the upgrade itself uses:

- `wf upgrade --detect-zip` — prints the absolute path of the selected pack and exits `0`. Exits `1` with empty output when no matching zip is found.
- `wf upgrade --list-zips` — prints every match across all five search paths, semver-sorted (highest first), with `* ` on the selected pack.
- `wf upgrade --dry-run` checks retained state first. A fresh preview identifies the selected pack on its `Zip to apply:` line and lists seed changes, hook code and preview logs.

Discovery/preview is **CLI-only**: run the flag via your shell (that is the agent-safe path — not `ls`). The MCP `wf_upgrade` tool *runs* the upgrade — its default `preflight_to_docs_gate` phase adopts the highest pack — and has **no** dry-run or discovery-only phase.

### Check live documents before extraction

Keep the historical phrases in a `Legacy Phrase` and `Routes To` table. The renderer changes a recognized Guru destination to Investigate and preserves the phrases and local notes. In the live command table it combines retired spellings into one Investigate entry. A historical row alone does not register a command. If a local destination is unclear, review the named row before retrying.

For a protocol-1 project, the executable ZIP checks the catalog and live documents with the incoming scripts before replacing the framework. If it reports `bridge_preflight_failed`, the original framework and project documents are intact. Correct the reported issue, verify the same ZIP again and repeat preview before applying. If an earlier attempt already replaced the framework and no verified checkpoint exists, keep hosts stopped and preserve the archive and rollback directory for inspection. Never replay the ZIP over uncertain state.

On a fresh packaged upgrade, the incoming hook runs the target’s installed docs linter in read-only mode. It also checks live Markdown for control characters using the incoming rule. A confirmed live finding stops the upgrade before extraction with `docs_preflight_failed`. Repair the named documents and run the retry command shown. The refusal has no override. A false positive from the installed linter against a confirmed live document can therefore require a repair.

The preflight excludes secrets findings and closed history. It reports findings with unknown locations, layouts or record status as `docs_preflight_indeterminate`. The upgrade proceeds unless a separate finding confirms a live error. Retained upgrades continue from their recorded state. The docs gate checks the extracted tree and retains a `failed_phase=docs_gate` lock if it fails, including when an unreadable record already existed before extraction. After repair, use the repository launcher with `upgrade --resume-after-gate` or call `wf_upgrade(phase='resume_after_gate')`.

The installing upgrade gets the preflight, its direct control-character check and the dry-run verdict from the incoming hooks. The extracted linter checks control characters again at the docs gate. If the incoming scan cannot run early, the gate can still stop on a control character and retain the lock. The incoming pre-gate hook also refreshes the review phase tables from the ledgers. Resume uses the extracted runner to repeat that refresh.

On the next upgrade driven by the new runner, the plan prints one summary per changed seed. Read the full apply diff in `.wavefoundry/logs/upgrade-seed-diffs.log` or the dry-run diff in `.wavefoundry/logs/upgrade-seed-diffs.preview.log`. The new runner also reports `docs_preflight` in its dry-run summary and gives the full resume command after a docs-gate failure. On the installing run, expect an older runner to print full seed diffs and end its dry run with the old invitation even after the incoming hook reported a would-be refusal. Act on the hook’s verdict.

**Step 0 (optional zip adoption):** The ordinary upgrade selects a matching package from the supported discovery paths, extracts framework members and continues full reconciliation. A pack downloaded from a release is adopted only after the `SHA256SUMS` check in the operator flow above. Native Windows, WSL2, macOS and Linux use the same MCP/dispatcher flow. The package retains `install-wavefoundry.md` for fresh installs; upgrades exclude it before extraction, including the installing hop under a supported older runner. Zipapp runner members also stay out of the project root. For fully manual unpack, scope extraction: `unzip -o <zip> '.wavefoundry/*' -d .`. Existing root installers and older leftovers remain untouched. Do not infer ownership from the filename, matching bytes or untracked status; removal requires provenance review and operator authorization.

**Tracked runtime files:** Surface rendering refreshes the managed `.gitignore` block and warns about tracked guards, locks, logs, indexes, recovery assets and package archives matching its rules. Ignore rules do not untrack files. Review each reported path; with operator authorization, `git rm --cached -- <path>` stops tracking while retaining the local file. Do not automatically untrack files or alter guards. An unavailable inspection is not a clean result: resolve Git access and rerun `wf render-surfaces`. During upgrades, reconcile this guidance and the installer preservation rule into customized prompts outside renderer-owned marker regions.

**Full reconciliation:**
1. Inventory current state (seed-030 in targeted mode)
2. Drift-detect against canonical framework (read-only subagents for inventory)
3. Produce a file-level upgrade plan before broad edits
4. Reconcile prompt surface, platform surfaces, `AGENTS.md`, manifests
5. **Agent surfaces and auto-Investigate** (when the pack includes `seed-050` / `render_agent_surfaces.py` / Investigator) — see below
6. Verify docs gate: **with MCP**, run **`wf_garden_docs`** (when metadata needs refresh) then **`wf_validate_docs`**; **without MCP**, run `./.wavefoundry/bin/wf docs-gardener && ./.wavefoundry/bin/wf docs-lint` on POSIX or `.\\.wavefoundry\\bin\\wf.cmd docs-gardener && .\\.wavefoundry\\bin\\wf.cmd docs-lint` on native Windows

## Retire the Guru investigation names

Keep `docs/agents/guru.md` in place. The ordinary preview recognizes the Guru heading, role and investigation shortcut bound to `code_ask` even when the metadata moves or the project rewrites the entire body. Keep the owner, active status, specialist category and verification date. The renderer changes only the identified role fields and recognized framework lines. It preserves the project owner, paths, examples and local prose. Check each reported line in `docs/agents/investigator.md` after rendering. Update live callers and leave project terminology and historical examples intact.

Generated skills and host rules may differ in line endings or trailing blank lines. Custom instructions, tool or model changes, duplicate identities and conflicting destinations stop migration. If a retry finds an identical role, it also verifies ownership and access. If permissions are broader or protection is uncertain, keep both copies and have the owner reconcile access before retrying. Never loosen access to force a match.

Use the ordinary upgrade preview with the session open. If the installed runner rejects a managed shortcut row before reaching the selected package, consult **If the installed runner rejects a managed shortcut row** above. Otherwise check whether the preview tested the incoming rules. Read the preview summary even when the command succeeds. If `docs_preflight.verdict` is `would_be_refused`, resolve the named conflicts and repeat the ordinary preview before applying. Apply checks the current files again before extraction.

This upgrade breaks explicit calls to the old names. There are no aliases. Update caller scripts, active instructions and the command catalog. Leave historical records intact.

| Previous | Replacement |
| --- | --- |
| Guru | Investigate |
| `wf-guru` | `wf-investigate` |
| Claude Code subagent `guru` in `.claude/agents/guru.md` | `investigator` in `.claude/agents/investigator.md` |
| `docs/agents/guru.md` | `docs/agents/investigator.md` |
| `211-guru.prompt.md` | `211-investigator.prompt.md` |
| `.cursor/rules/auto-guru.mdc` | `.cursor/rules/auto-investigate.mdc` |

Run `wf render-surfaces` before backfilling the new role. Do not publish a second route. If ownership is unclear, a generated host file has local changes or the destination conflicts, migration stops for the affected files. They stay in place without an automatic rename. Follow these steps before retrying.

1. Save copies of the reported source and destination outside host discovery paths. Compare them with the shipped templates and confirm ownership with the operator.
2. Keep local guidance in project-owned `AGENTS.md` outside generated blocks. Never merge it into generated skills, the Cursor rule or the generated agent body. Move conflicting destinations and unrecognized originals outside host discovery paths. Restore shipped sources when available. Remove an unmarked retired section only after saving its project rules. Keep the host disabled until its tool restrictions have been restored in host configuration and verified.
3. Run `wf render-surfaces` again. Check each eligible host for a single investigation route, confirm local guidance and permissions survived and repeat the render to check for further changes.

## Agent surfaces and auto-Investigate (agents must apply)

During this same upgrade, read and execute `.wavefoundry/framework/seeds/160-upgrade-wavefoundry.prompt.md` § **Reader-centered writing reconciliation**. This includes fresh and customized writing references, the technical-writer identity, guide-only updates and retries. Inspect actual destinations, preserve local policy and metadata, and stop affected merges on conflicts; setup/rendering alone does not merge this prose.

Canonical procedure: `.wavefoundry/framework/seeds/160-upgrade-wavefoundry.prompt.md` § **Agent surfaces, executable review evidence, and auto-Investigate upgrade (agent procedure)**. Apply **all** steps in every target repository — not only Wavefoundry self-host.

**Required commands**

```bash
# Hooks, MCP JSON, bin launchers, and auto-Investigate surfaces (when docs/agents/investigator.md exists)
wf render-surfaces

# Optional: agent routing only
python3 .wavefoundry/framework/scripts/render_agent_surfaces.py
```

**Agent checklist (merge + generate)**

1. **Tier 1 — `AGENTS.md`** (manual merge when sections missing; renderer does not replace these):
   - `## Codebase and documentation questions (auto-Investigate)`
   - `### Agent platform routing` (all hosts; tier 1–2 for Junie, Air, Windsurf, Copilot, Warp)
   - When `seed-050` changed, merge its whole changed auto-Investigate section (the direct-retrieval permission sentence, the pre-flight question, the "When the answer is yes" sentence, the examples table and the retrieval-intent reminder) and Implementation principle 1 into the existing `AGENTS.md`: replace text inherited from the earlier seed, preserve project additions such as extra tool names or project-specific examples, and present ambiguous or conflicting local text to the operator instead of choosing
2. **Investigator role** — ensure `docs/agents/investigator.md` exists (`Role: investigator`); update the **Investigate** row in `docs/prompts/index.md` and keep historical phrases in their separate migration table.
3. **Re-run renderer** with `wf render-surfaces` after any role, catalog or tier-1 repair in this upgrade. Preserve local edits. Verify the files now and confirm host discovery after restart.
4. **Tier 2–3 — generated files** (do not hand-edit `wave:auto-investigate` marker regions):
   - `.cursor/rules/auto-investigate.mdc`, `.codex/skills/wf-investigate/SKILL.md`; `.claude/agents/investigator.md` has a generated body with existing operator frontmatter preserved, except that a `description:` line equal to a previously shipped Investigator description is replaced with the current one and reported on stderr; a customized description is kept, and when it still names a retired phrase (the reconcile scan flags one) or routes code-location lookups such as "where to find implementation" to Investigator, edit that one line and keep every other frontmatter key
   - Marked blocks in `CLAUDE.md`, `.cursor/rules/project-context.mdc`, `.junie/guidelines.md`, `WARP.md`, `.github/copilot-instructions.md` when those files exist
5. **Verify** paths listed in `docs/agents/platform-mapping.md` § Auto-Investigate routing, and, when a skill host root exists (`.claude/`, `.codex/`, `.agents/`), that `platform-mapping.md` § Skills lists the rendered skill set as found on disk (host skill directories, rendered skills, gating rules; seed-050 specifies the section, seed-100 points `docs/prompts/index.md` at it)
6. **Operator follow-up** — Codex: MCP reloads from committed `.codex/config.toml` automatically; Cursor/Claude: attach MCP and restart host; all hosts: restart MCP + project index per checklist below

## Secrets scan and resume

The 1.6 upgrade includes a secrets scan; understand which part blocks and how to recover:

- **Full-tree baseline (automatic, records).** The upgrade's final index phase runs the indexer's secrets scan, which auto-escalates to a **full-tree** scan when `docs/scan-findings.json` is absent (always true on a 1.5→1.6 upgrade) or when the ruleset/scanner version changed. It classifies every finding into `docs/scan-findings.json` up front. This scan **records**, it does not fail the upgrade.
- **Docs gate (incremental, records — does NOT block).** The upgrade docs gate runs an **incremental** secrets scan (changed files) in **record-only** mode (wave 1p5pz): a `pending`/`suspected-secret` finding is recorded to `docs/scan-findings.json` and surfaced as a non-fatal `[secrets]` notice, but it **does not fail the docs gate or halt the upgrade**. (Only a malformed inline-suppression directive is a lint error.) So a found secret never blocks an upgrade.
- **Enforcement is at `wf_close_wave`, not the upgrade.** Unresolved findings (`pending`/`suspected-secret`) **hard-block the next `wf_close_wave`** until classified via the security reviewer (seed-213); `confirmed-secret` is non-blocking + reminded. Classify the baseline + incremental findings before your next wave close — the upgrade itself proceeds regardless.

## Supported version range

- **Floor: 1.4.0.** Upgrading from below 1.4.0 (or from an unparseable version) prints a **warning and proceeds** — migrations for transitions older than 1.4→1.5 have been pruned, so a jump from below the floor may skip an intermediate migration. All known projects are ≥ 1.5.1, so this never fires in practice; it documents the supported range.
- **Multi-version skips are allowed.** Only downgrades are blocked. A single-run skip (e.g. 1.4.x → 1.6) works — the version-gated 1.4→1.5 migrations still fire on the way through. The common path is 1.5.x → 1.6, a single step.

## Config review recommendation (major/minor upgrades)

On a **major or minor** upgrade (e.g. 1.5 → 1.6), the upgrade summary surfaces a one-line recommendation that a **senior / principal architect or engineer** evaluate whether to run the **Framework Config Review** (`docs/prompts/framework-config-review.prompt.md`) — a removal-biased audit of the agent operating surface (AGENTS.md/CLAUDE.md, seeds, prompts, constraints, memory, doc-sync). It is **recommend-only and human-initiated**: it never runs automatically and never blocks the upgrade. Patch upgrades do not surface it. There is no state/threshold — the cadence is simply "evaluate it at each major/minor upgrade."

## Reconciliation scan

The canonical contract for this scan is the **Reconciliation on every upgrade** and **Host permission/allow-rule files** sections above (the scan runs on every upgrade, host permission/allow-rule files ARE inspected, and their hits are partitioned into a self-healing renderer-provenance channel and an operator channel). Read those; there is no separate major/minor-only behavior and no second contract here.

## Verification Checklist

See `docs/contributing/build-and-verification.md` **Wave framework pack upgrade verification** for the ordered operator commands.

1. Framework tests: `python3 .wavefoundry/framework/scripts/run_tests.py`
2. Docs gate: **`wf_garden_docs`** / **`wf_validate_docs`** over MCP when available; otherwise `wf docs-gardener && wf docs-lint`. **Gate-before-reload window:** when MCP is attached but still running the **pre-upgrade** server impl (new code is on disk but the in-process server has not reloaded yet — i.e. before the `wf_reload_mcp()` step), prefer the **`wf` CLI docs gate** here rather than the MCP `wf_validate_docs`/`wf_garden_docs` tools — those would run the stale in-process impl against the new tree. The CLI path is correct in that window, not only a no-MCP fallback; switch back to the MCP tools once the reload lands.
3. Verify host registration and CLI launch paths generated by the current pack:
   - `.cursor/mcp.json` exists and contains `mcpServers.wavefoundry` after `render_platform_surfaces --platform cursor`
   - `.mcp.json` and `.junie/mcp/mcp.json` still include the Wavefoundry stdio entry when those hosts are used
   - `.codex/config.toml` exists at the project root and contains a `[mcp_servers.wavefoundry]` entry using the venv Python launcher
   - The cross-OS `wf` entry point and generated `wf.cmd` shim route the no-PATH forms — POSIX `./.wavefoundry/bin/wf docs-lint` / `./.wavefoundry/bin/wf docs-gardener`, native Windows `.\\.wavefoundry\\bin\\wf.cmd docs-lint` / `.\\.wavefoundry\\bin\\wf.cmd docs-gardener` — to `.wavefoundry/framework/scripts/` via `wf_cli.py`
4. **Check version transitions:** A `CHUNKER_VERSION`/model bump requires a full semantic re-embed; a `GRAPH_BUILDER_VERSION` bump requires a graph re-extract (graph-only — fast). The upgrade's final index phase handles **both** automatically (incremental, or escalating to a rebuild on a version bump), so neither normally needs a manual command. 1.8.1 bumps `GRAPH_BUILDER_VERSION` only (32→35) → the upgrade graph-only re-extracts; no re-embed. Run `index_health()` to verify — a `chunker_version_mismatch` advisory flags a still-needed semantic rebuild; `graph.<layer>.last_built_at` shows graph freshness. When a manual re-embed IS needed, rebuild with the default foreground docs+code setup path:
   ```bash
   ./.wavefoundry/bin/wf setup --full
   ```
   On native Windows use `.\.wavefoundry\bin\wf.cmd setup --full`. For access failures follow **Setup on a new machine or after a pull** above. Preserve `--full` on retry.
   See `docs/contributing/build-and-verification.md` **Upgrade rebuild requirement** for time estimates (~6 min total).
5. Validate upgrade-recovery tools from the upgraded MCP server:
   - `wf_audit` returns a combined `wave` + `validation` + `index` payload
   - `wf_server_info` returns the current `repo_root` and implementation version info for the attached MCP server, including `runner_stale`: `false` confirms the captured runner identity matches disk; `true` means the un-reloadable runner files (`server.py`, `venv_bootstrap.py`) changed on disk since this process launched, and only a full host restart (quit and relaunch) loads them; an in-process reload cannot. `null` means the comparison is unavailable, so report runner freshness as **unknown**, not as proof a restart is unnecessary. Check it after every upgrade.
   - `index_build` is available for deterministic project index rebuilds
6. **Reload MCP, then re-index after the editing pass:** Reload the upgraded server in-process with `wf_reload_mcp()` (or `wf_upgrade` cleanup) so the new server code and rendered host config take effect — a full host restart is needed for hosts that cannot hot-reload, on a cutover-active 1.15 run (the upgrade response then suppresses the reload and instructs the full restart; see How Framework Updates Work above), or when the upgrade changed the un-reloadable runner files themselves: check `wf_server_info()` after the upgrade and treat `runner_stale: true` as the full-restart signal (the on-disk `server.py`/`venv_bootstrap.py` no longer match the running process, and an in-process reload cannot load them). Treat `runner_stale: null` as **unknown**, not as confirmation that the runner is current; only a full host restart guarantees runner-file changes are loaded in that case. A reload re-executes only the implementation module (`wf_server/server_impl.py`) and re-registers the tools; modules the server already imported (`chunker`, `setup_readiness`, the `index_*`, `sqlite_*` and `graph_*` modules and others) keep the version the host started with, so after an upgrade the process can run a mix of old and new code. When the upgrade changed any of them, setup readiness in the reload result reports `loaded_code_stale`: restart the host (quit and relaunch) to load them. `runner_stale: false` does not rule that out, because it covers only `server.py` and `venv_bootstrap.py`. The upgrade already ran an index update as its final phase; you only need a manual re-index **after** the agent editing pass changed docs:
   ```
   index_build(content="docs", mode="update")                          ← project
   ```
   Use `mode="rebuild"` after a version transition (moving to 1.6 bumps `CHUNKER_VERSION` and `GRAPH_BUILDER_VERSION` — see step 4). There is a single project index (the framework's seeds fold into it) — no separate framework index to rebuild. See `docs/contributing/build-and-verification.md` **Upgrade index rule**.
   - If the refresh is detached or backgrounded, poll `index_build_status(layer?)` until it finishes before you rely on the refreshed search state.
   - Treat the reload + post-edit re-index as part of the upgrade, not optional cleanup. Until the reload happens, the repository may still be running old MCP code or stale search state. **After a `GRAPH_BUILDER_VERSION` bump this is not optional:** issuing any graph query (`code_callhierarchy`, `code_impact`, `wf_graph_report`, …) before the reload makes the stale server re-extract the graph DOWN to its old builder version — reload first, then query.
7. Review diff of pack changes, hooks, `docs/prompts/`, manifests
8. Commit (operator-owned)

## Optional Dashboard Verification

If the upgraded pack includes the local dashboard feature, verify the Start / Stop / Restart dashboard surfaces exist and the start path opens cleanly:

```bash
wf dashboard --root . --open
```

The command must always print the final bound URL, even when it opens the browser automatically.

## Protected Surfaces

Inventory/drift-detection subagents run read-only. Broad edits to `docs/prompts/`, `AGENTS.md`, or hook configs require `framework_edit_allowed` guard approval and a concise file-level plan before execution.

- **Backstage/TechDocs baseline (wave 1vj4e).** The upgrade does **not** generate `catalog-info.yaml`, `mkdocs.yml`, or `docs/index.md` and never rewrites them: nothing about them runs in the pipeline, in `wf render-surfaces`, or in setup. Point operators at **Refresh TechDocs** (`docs/prompts/refresh-techdocs.prompt.md`; alias **Author TechDocs**; the doc-gated `wf-techdocs` skill), which runs the baseline (`wf_techdocs_baseline` over MCP, the CLI dispatcher `./.wavefoundry/bin/wf techdocs-baseline` as the fallback) missing-only and is safe to rerun: existing files are preserved byte-for-byte, each generated file carries a one-line generated-by stamp (not a review-protocol marker; nothing to repair or re-render), the command runs only when `docs/references/project-overview.md`, `docs/ARCHITECTURE.md`, and `docs/prompts/index.md` exist, and when the trio is mixed (some files generated, some project-owned) it prints one `techdocs-baseline: WARNING` naming the project-owned files (the `--json` envelope carries the same `partial` record) without claiming the mixed result is a validated site. Make **Refresh TechDocs** discoverable in `AGENTS.md`, `docs/prompts/index.md`, and the manifest like **Review memories** above. On the upgrade that first ships seed `178`, backfill `docs/prompts/refresh-techdocs.prompt.md` per `seed-100` and then run `wf render-surfaces` **again**, because the render passes at steps 2 and 4 of the agent procedure below ran before that prompt existed and the doc-gated `wf-techdocs` skill renders only once it does. After an upgrade, `wf_techdocs_audit` (CLI dispatcher `./.wavefoundry/bin/wf techdocs-audit`, native Windows `.\.wavefoundry\bin\wf.cmd techdocs-audit`) is the safe read-only check: it reports the publication boundary, the nav targets, links that escape that boundary and the audience invariant, and writes nothing. A new MCP tool appears to a host only after a reconnect, so use the CLI until then (wave 1vqqi).
- **Managed shortcut rows and render failures.** During the editing pass, merge the two seed 160 sections **If the installed runner rejects a managed shortcut row** and **Preview limits and recovery after a render failure** into the local upgrade prompt. Keep project guidance and renderer-owned regions intact. Update stale policy pointers and merge only the changed journal tag description from seed 211 and the skill usage note from seed 100 where applicable.
- **Storage recovery guidance in existing upgrade prompts (seed 160).** On every upgrade, including same-version retries, compare the existing `docs/prompts/upgrade-wavefoundry.prompt.md` with freshly extracted `160-upgrade-wavefoundry.prompt.md` § Local semantic storage conversion, even when the pre-apply diff reports no seed change. Retain the read-only pre-apply seed diff as context, but check the destination itself for previously missed guidance. During the agent editing pass, reconcile during the same installing run: restart checkpoint and retained CLI continuation; `--rebuild-storage` and its MCP-before-pause/CLI-after-pause boundary; package identity and receipt prohibitions; older-reader device-drift diagnosis and reviewed operator-assisted repair (including stop conditions and preservation); publication/verification gate before cleanup; and the unified index database contract (one `index.sqlite`, the versioned receipt and its protocol floor, the source graph rebuild, inventory-gated cleanup and forward-only recovery). Preserve project-only additions, metadata and all renderer-owned marker regions; merge only missing or stale storage guidance outside those regions, and never replace the project-owned prompt as a whole. If no prior storage section exists, add a single section at an unambiguous location; already-current guidance remains unchanged. If the old clause or insertion location cannot be identified uniquely, or local wording conflicts with the new contract, stop and present the conflict to the operator rather than guessing or overwriting it. Re-run `wf render-surfaces` and the docs gate after the merge; rendering alone does not reconcile project-authored prose.
- **Install reliability guidance.** Merge **Setup on a new machine or after a pull** into both local prompts and root `AGENTS.md`. Merge current seed-011 pre-Python diagnosis and seed-012/100 partial-install resume guidance into existing local prompts and `AGENTS.md` without replacing project-authored prose. Once required prompt/role sources exist, call `wf_sync_surfaces(mode='run')` over MCP or `wf render-surfaces` from CLI to fill owned upgrade-policy regions; empty markers are incomplete and no manual `UPGRADE_POLICY_BLOCK` copy is needed. Sync does not expand its MCP permission allowlist. Keep `docs_lint.framework_internal_constants` as an explicit source-repository opt-in only; target projects do not need framework model/chunker facts in posture docs. Run the docs gate and audit before declaring resumed installation complete.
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
- **Changed contribution-workflow carrier.** When seeds `170` or `190` changed, merge their AC-locality and advisory-sensor clauses into `docs/contributing/change-workflow.md`. Preserve project-only content and metadata; never replace the carrier as a whole. If the prior canonical clause cannot be identified uniquely or local wording conflicts with the new contract, stop and present the conflict to the operator instead of guessing or overwriting it.
- **Changed project-owned review carriers.** When seeds `170`, `180`, `190`, `209`, `214`, `221`, or `239` changed, merge their relevant workflow and reviewer-contract clauses into the existing project-owned carriers: `docs/prompts/plan-spec.prompt.md`, `docs/prompts/implement-wave.prompt.md`, `docs/prompts/review-wave.prompt.md`, `docs/prompts/close-wave.prompt.md`, `docs/agents/architecture-reviewer.md`, `docs/agents/code-reviewer.md`, `docs/agents/qa-reviewer.md`, `docs/agents/wave-coordinator.md`, and `docs/contributing/review-and-evals.md`. This reconciliation includes the AC-locality advisory sensor, the landing and external-blocker rules, frozen-tree review briefs and mutation tables, and Review Artifact Discipline. Preserve project-only content and metadata, preserve historical review artifacts, never replace a whole carrier, and stop for operator resolution when the old canonical clause is not unique or local wording conflicts with the new contract.
- **Engineering decisions in existing roles.** When their sources change, merge seed 180’s new-code comments guidance into the implementer role, seed 213’s protected-operation check into the security reviewer, seed 214’s contested ownership comparison into the architecture reviewer and seed 221’s comment check into the code reviewer. Include corresponding agent prompt bodies when present. Use the project’s active role paths, preserve local instructions and managed regions, and surface conflicting local policy before changing it.
 - **Changed performance-reviewer guidance.** When seed `212` changed, merge its changed guidance into the existing `docs/agents/performance-reviewer.md` and the optional `docs/prompts/agents/performance-reviewer.prompt.md` when present. Replace inherited Wavefoundry-specific review sections with the target project’s own evidenced hot paths; preserve project additions and metadata. Language-specific sections copied from the seed apply at review time, not generation time. Never replace a whole carrier; if inherited text cannot be identified uniquely or project wording conflicts, present the conflict to the operator.
 - **Changed builder guidance.** When seed `222` changed, merge its changed guidance into the existing `docs/agents/software-engineer.md`, including all-stacks guidance and the blocks for each detected substantial language that has one. When seed `180` changed, merge its changed implementation guidance into the existing `docs/prompts/implement-spec.prompt.md`; the existing review-carrier rule covers implement-wave. These are existing-document merges, not missing-only creation. Preserve project additions and metadata, never replace a whole carrier, and present ambiguous inherited text or local conflicts to the operator. Resolve renamed destinations through the recorded distribution prompt names.
- **Feature-to-change prompt rename (wave 1zyc5).** Plan and Implement became **Plan change** and **Implement change**, the single-change closure prompt was retired in favor of **Close change** (one change, `wf_close_spec`) and **Close wave** (the only wave close), and the planning skill became `wf-plan-change`. This applies to the retired feature-named prompts and skill; the upgrade scan names each file it finds. After `wf render-surfaces`:
   - The plan and implement prompts and their agent bodies have moved byte-for-byte to their current default names (`plan-spec` and `implement-spec`; see **Spec-named lifecycle prompts** below) and the manifest entries are rewritten; the retired skill files are removed and `docs/prompts/close-spec.prompt.md` is materialized missing-only. If both an old and a new prompt exist, or an old path is a symlink, the render stops before writing anything: merge the old prompt's project prose into the new one, remove the old prompt, and rerun. If the installing upgrade ran old renderer code, rerun `wf render-surfaces` to complete the move.
   - Edit the moved prompts' authored prose (titles, shortcut lines, cross-references) to the current names (**Plan spec**, **Implement spec**, **Close spec**); the move never rewrites content.
   - For each retired closure prompt the scan reports by file identity, merge any unique project guidance into `docs/prompts/close-wave.prompt.md` or `docs/prompts/close-spec.prompt.md`, then remove the retired file. Never delete a customized prompt without that merge.
   - The render reports each markdown link that still targets a moved prompt as `file:line`, and the reconcile scan reports the same links. Edit each reported link to the new path, then rerun the docs gate. The render report also covers wave records, memory files, and other history records, which the reconcile scan skips; repair each such link, including in history records, by updating only the link path and leaving the surrounding text unchanged.
   - `.claude/agents/investigator.md`: the renderer refreshes the body and replaces a `description:` line that equals a previously shipped Investigator description. A customized description is kept; when the scan flags it for the old phrase, edit that one line to say **Plan spec**.
   - Repair every other reconcile finding for the renamed names in live docs.
- **Distribution prompt names.** The lifecycle prompt names in the seeds (file names, headings, `Shortcut:` lines and skills) are framework defaults. A distribution may rename the tier-named lifecycle prompts through its vocabulary profile. The renderer moves default-named prompts and their agent bodies byte-for-byte to the profile's names and records the applied names under `prompt_names` in `docs/prompts/prompt-surface-manifest.json`. When that key is present, author or reconcile each listed prompt at its listed name: the file, its heading, its `Shortcut:` line (the shortcut its `public_prompt_surface` entry records), its `docs/prompts/index.md` row and its `AGENTS.md` shortcut row; otherwise use the defaults. Repair each reconcile finding that names a default prompt path, skill or shortcut.
- **Spec-named lifecycle prompts.** The five change-named lifecycle prompts now default to spec names: **Plan spec**, **Add spec to wave**, **Remove spec from wave**, **Implement spec** and **Close spec**, at `docs/prompts/plan-spec.prompt.md`, `add-spec-to-wave.prompt.md`, `remove-spec-from-wave.prompt.md`, `implement-spec.prompt.md` and `close-spec.prompt.md`, with their agent bodies under `docs/prompts/agents/` and the skills `wf-plan-spec` and `wf-close-spec`. After `wf render-surfaces` moves the prompts byte-for-byte to these names, edit each moved prompt's authored title and `Shortcut:` line (the new phrase first, the earlier phrase as its alias), its `docs/prompts/index.md` row, its `AGENTS.md` shortcut row, and every other mention that the render's link report or a search finds for an earlier phrase (**Plan change**, **Add change to wave**, **Remove change from wave**, **Implement change**, **Close change**), an earlier `-change` prompt path, an earlier skill name (`wf-plan-change`, `wf-close-change`) or an earlier seed file name (`170-plan-change.prompt.md` and `180-implement-change.prompt.md`, now `170-plan-spec.prompt.md` and `180-implement-spec.prompt.md`). A seed file name written as inline code is not a link, so the docs gate and the link report do not flag it: search for both names and repoint each mention. The renderer never rewrites content, and the earlier phrases stay valid aliases meanwhile and afterwards. A distribution that renames these prompts keeps its own names: follow its recorded `prompt_names` as above.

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

## Git Commits

See `AGENTS.md` → **Git commits (operator-owned)** and the **Git commits** subsection in `docs/contributing/build-and-verification.md`. Agents must not run `git commit` unless the operator explicitly instructs them to finalize the reviewed scope in the **current** request. Otherwise hand off the diff and a suggested commit message.

## Aliases

- **Upgrade wave framework** / **Upgrade wave context** — legacy; identical behavior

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

## Historical memory on demand

Setup and upgrade synchronize one advisory inventory pass and report distinct closed waves without memory plus candidates awaiting validation. Reporting reads those rows without a second inventory walk; it has no fixed time or byte bound. Inventory or memory-state errors report unavailable by exception type and never pause installation or index publication. Run **Review memories** (`memory_backfill(mode="create")`, then `memory_validate`) when you choose to curate history; ordinary incremental indexing refreshes candidates and judgments.

Legacy recovery: supported older runners, including skipped-release upgrades, pass through their memory step when installing this or later packs; `--resume-after-memory` and `resume_after_memory` remain deprecated aliases of `update_index` until runner protocol 2 leaves `SUPPORTED_RUNNER_PROTOCOLS` or a proven new-runner handoff replaces that seam; retained memory pauses finish with `update_index` then `cleanup`.

Docs-gate failures recover through `resume_after_gate`, which reruns lint and ordinary index publication without re-extracting. A post-docs hook crash uses that same recovery. Retired-sidecar cleanup, storage migration and index-guard handoffs retain their independent host-stop and recovery requirements.

<!-- wavefoundry:review-policy-upgrade:begin -->
## Versioned review-policy and bridge recovery

Upgrade maps legacy review enablement to the current default: enabled projects become
`enabled=true, delivery_mode=targeted`; disabled projects become
`enabled=false, delivery_mode=disabled`. The structured upgrade result reports the
selected delivery mode. Every non-closed declared wave is marked for re-Prepare when
the migration changes the policy (a no-op migration marks nothing); closed wave
Markdown and ledgers remain immutable. After the upgrade reload—or a
restart when `runner_stale` or cutover requires one—check from a fresh turn. If the
catalog remains stale, reconnect MCP, then restart as the final fallback. Once current,
use `wf_list_waves` for compact wave metrics and `memory_brief` for the active-memory
budget, any consolidation candidates and the `revalidation` counts. Recommend the
public **Review memories** shortcut (alias **Memory review**) when `memory_brief`
reports `curation_required=true`, returns consolidation candidates, reports
`revalidation.target_unresolved` or `revalidation.target_churn` above zero, or
reports `revalidation.churn_available=false`; state those counts in the
recommendation. Upgrade never auto-curates or
purges memory.

Every upgrade also reconciles shortcut discovery merge-safely: ensure the canonical
**Review memories** entry exists in `AGENTS.md` and `docs/prompts/index.md`, and ensure
`docs/prompts/prompt-surface-manifest.json` contains exactly the canonical shortcut
`Review memories` for `docs/prompts/memory-review.prompt.md` (the alias stays in the
human-readable surfaces). Preserve project-authored additions and prose outside the
framework-owned regions; never replace an entire discovery surface to add this entry. While
`.wavefoundry/upgrade-in-progress.json` exists, lifecycle, review-evidence,
context-efficiency, memory, docs, and index publication is blocked until the owning
upgrade continuation completes; memory curation has no checkpoint exemption.

Feature packs carry integer `upgrade_protocol_version` and
`minimum_runner_protocol`. `upgrade_protocol_invalid` means the pack is missing,
malformed, import-incomplete, or incompatible and is refused before extraction.
`bridge_release_required` means the installed protocol-1 runner must not extract the
feature. Use the same single matching `wavefoundry-<version>.zip` release package.
The agent stops the dashboard, disconnects/stops every Wavefoundry MCP server for
the repository, and leaves the current host session idle; it then runs the exact
`command_argv` through its ordinary non-MCP shell. No operator-entered terminal
command is required. The package records that confirmation, verifies both embedded
archives, swaps only
`.wavefoundry/framework/`, and immediately executes the hash-bound feature hop.
Fully restart every attached host and follow the package's structured recovery result;
retry or resume any retained failed phase until the checkpoint reaches terminal cleanup.
An already-loaded protocol-1 MCP wrapper predates the current response cap and cannot
be changed by the incoming pack. Its compact bridge JSON is emitted last; if the host
rejects or truncates that one legacy response, the agent uses its ordinary shell to
detect and execute the single installed package after Wavefoundry services stop. The
operator still does not copy or type a terminal command.
<!-- wavefoundry:review-policy-upgrade:end -->

Council signoff keys: from this release new approvals are written as `council-readiness` and `council-delivery`. The earlier `wave-council-*` spellings stay valid in workflow configs, as `wf_review_event` input and in recorded history, and every reader accepts both, so no config, wave record or `events.jsonl` ledger needs rewriting.

Review evidence status: from this release a finding recorded through `wf_review_event` may state `evidence.execution_status` (`executed`, `inferred`, `unverified` or `not_applicable`) to say how its claim was verified. The field is optional and an omitted status is stored as `executed`, so existing prompts, scripts and agent instructions that record findings need no change, and no record or `events.jsonl` ledger needs rewriting. Evidence that was not executed can open and record a finding; it clears no lane and completes no repair. Restart or reload the MCP server after the upgrade before recording a finding that is not `executed`: a server still running the earlier code refuses it with "dedup evidence must be executed".

## Host-neutral orchestration reconciliation

When seeds 050, 100 or 180 or their lifecycle templates change, reconcile the host-neutral orchestration contract during the same upgrade editing pass. Seed 180 remains the policy owner; preserve project additions, metadata and renderer-owned regions. Compare each destination with its source and merge only the changed authored clauses at a unique location; if local intent conflicts or placement is ambiguous, present the conflict instead of overwriting it. Missing-only rendering preserves existing prose and is not proof that this merge happened.

| Source | Existing project destinations |
| --- | --- |
| Seed 180, via seed 100 | prepare-wave, implement-spec, implement-wave, review-wave, pause-wave, close-wave and agent-routing-concurrency under docs/prompts/; phase-specific pointers cover task-fit model selection throughout Prepare-to-Close, honest fallbacks, integration and independent handoff. |
| Missing-only lifecycle templates | Corresponding prepare-wave, implement-wave, review-wave and close-wave prompts; compare changed authored clauses even when the destination already exists. |
| Seed 050 entry/coordinator clauses | AGENTS.md and docs/agents/wave-coordinator.md; replace presumed child MCP inheritance with actual receiving-worker capability and the seed 180 fallback. |
| Seed 100 operating guidance | docs/contributing/agent-team-workflow.md and docs/agents/platform-mapping.md; concise pointers, not separate vendor policies. |
| Seed 050 Claude wrapper defaults | **Preferred upgrade cleanup:** inventory `model:` and `effort:` pins in verified Wavefoundry-managed Claude wrappers, including `.claude/agents/investigator.md` and framework-generated factor wrappers; filenames alone do not establish ownership. In the framework templates immediately before 1.26.0, the only shipped wrapper pin was `model: sonnet` in Guru; factor wrappers had no model pin and no wrapper had an `effort:` default. This identifies the former template, not current operator intent; the protections below still apply. Remove inherited framework defaults when prior templates/history or scoped operator confirmation establishes their provenance, so host/task-level selection can apply. Preserve deliberate operator choices even when their values match an old template; current operator intent takes precedence over historical origin. Never infer ownership from a model name. For unknown, incomplete or conflicting provenance, retain the pin, recommend removing the specific `model:` or `effort:` line, and ask the operator before editing. Limit this cleanup to the selected fields; preserve other frontmatter, `tools:`, wrapper bodies and project-owned custom agents. Rerender and verify cleaned headers stay unpinned and intentional pins survive. Report removed, retained and unresolved pins in the upgrade summary. Fresh wrappers continue to omit model/effort defaults; this is an authored editing-pass cleanup, not an automatic renderer migration. The renderer also preserves `tools:` verbatim: compare each wrapper against seed 050 and add missing read-only retrieval entries when reconciling stale framework defaults. Preserve deliberate operator restrictions; surface any unresolved mismatch between the tools granted and the refreshed body instead of silently broadening permissions. |

Verify the policy reaches each applicable destination, stale inheritance claims are removed from touched guidance, customization survives and a repeat merge makes no further changes. Run `wf render-surfaces` afterward for its managed regions, then the docs gate. Do not rewrite native host configs or create a model registry. This is an agent editing obligation, not an automatic prose migration claim.

Claude wrapper rendering preserves existing frontmatter. Malformed or ambiguous model/effort frontmatter leaves the wrapper byte-for-byte unchanged throughout rendering, warns on stderr and is excluded from the written list; fix the malformed file deliberately before expecting it to refresh. This stderr warning is not added to the upgrade summary channel.

Surface rendering in the normal installing upgrade runs the on-disk renderer in a fresh subprocess after extraction; it uses the newly extracted implementation. This does not reload agent definitions already held by a running host or worker. Start a fresh agent, or restart the host when it caches definitions, before relying on the changed defaults. Do not mutate user-global host configuration, environment variables, permissions, tool allowlists, active agents or another wave's files as a migration shortcut.

### Post-Git readiness instruction reconciliation

When seed 050 changes, merge its **Check readiness after Git changes** instruction into root `AGENTS.md`, preserving project-specific guidance. Verify checkout-changing operations and conflict stops require `index_health()`, that both freshness and `data.setup_readiness` are inspected, and that the no-MCP `wf setup --check --json` fallback is described as bounded readiness only. Keep host wrappers as pointers; do not install Git hooks or automatically execute recommended repairs. The one exception is the MCP server's own startup install of missing or version-incompatible declared dependencies, which seed 050 names.

## Wavefoundry tooling Python runtime guidance

**Wavefoundry tooling Python runtime:** this policy applies to Wavefoundry’s CLI, MCP server and indexing tools. It does not change the host project’s application language or runtime requirements (for example, Java and its JDK). Python 3.14 is recommended. Python 3.11 to 3.13 remain supported and receive security fixes only; python.org publishes no installers for those fixes, so a copy installed from python.org stops receiving them, while package-manager builds may continue. The minimum is still 3.11, and no removal release is scheduled. Dependencies must support the selected interpreter; this recommendation does not qualify every future Python release.

During the editing pass, reconcile this tooling-only policy into existing install/upgrade prompts and Wavefoundry Python support guidance, preserving project additions and renderer-owned regions. Explain the once-per-`wf` invocation and once-per-MCP-serving-start stderr notice, silent dry-run verification, and structured `setup_readiness.advisories` visibility. The advisory is nonblocking and must not be treated as a setup/rebuild action.

Use `.wavefoundry/framework/README.md` **Python runtime advisory and transition** for the deliberate transition: select newer PATH `python3` for both setup and the restarted host; stop all consumers before ordinary setup replaces an incompatible shared environment, or select and propagate an isolated `WAVEFOUNDRY_TOOL_VENV`. Setup does not install Python. Preserve pending recovery ownership and perform a full host restart after changing interpreters.

## Optional combined framework and model ZIP

The lean `wavefoundry-<semver>.<build>.zip` remains available. Optional `wavefoundry-<semver>.<build>.with-models.zip` is directly upgradeable and carries one exact model companion under `upgrade/payload/models/`, described by `upgrade/payload/models.json`. Current discovery prefers lean for the same version/build; explicit selection preserves the requested variant. Standalone `wavefoundry-models-<set>.zip` is never a framework upgrade candidate.

An installed 1.31.0 runner cannot automatically discover this new filename. After stopping the target dashboard and attached MCP servers, the agent runs `python3 <combined.zip> --root <repo> --confirm-hosts-stopped` through its ordinary shell. The incoming executable stages a fresh runner outside installed framework source and passes the verified retained outer archive; it preserves the existing protocol-1 bridge route. Use the returned continuation if paused, and restart attached hosts when instructed. Do not substitute a newer pack or delete retained upgrade assets.

Setup and upgrade validate the embedded model bytes even when reusing a verified cache. They check the companion hash and validate its contents against the installed model manifest. Invalid payloads stop the operation without a network fallback. The installer checks cache identities, revisions and hashes before skipping model installation. Models never become installed framework source. Preview publishes no target or cache data.

For historical combined archives through 1.57.0, the same descriptor and model directory live under `payload/` at the archive root. For ordinary setup, use the repository launcher with `setup --model-bundle PATH` and the intact combined ZIP. No extraction is necessary. Preserve the original archive until the upgrade completes and follow any returned retained-artifact recovery command.
