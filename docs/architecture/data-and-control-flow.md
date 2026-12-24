# Data and Control Flow

Owner: Engineering
Status: active
Last verified: 2026-12-23

## Runtime advisory boundary

The readiness review response and successful typed-write continuations add a bounded `readiness_decision_packet` beside existing `focused_rereview` navigation. Both consume the same canonical review-authority projection; the packet exposes allowlisted finding/approval facts, not evidence prose or another approval/classifier. Missing approvals, unresolved blockers and unavailable/omitted detail remain distinct. Receipt-publication telemetry is not a review-round counter. The coordinator applies the existing bounded-review stop from actual review history, presents remaining obligations and safe operator choices, and preserves required current approvals. Migration reuse carries source evidence only across verified boundaries and examines destination data/access/exposure risks; documentation alone is no exemption.


`runtime_advisory.py` derives nonblocking advice from the executing interpreter and returns data without printing or changing environment state. `wf_cli.main` owns one stderr notice per command invocation; the executable MCP serving entry in `server.py` owns one per server process. MCP help and dry-run verification stay silent for this notice, preventing a duplicate during setup. Imports, hot reloads, tool handlers and readiness monitors do not emit it.

`setup_readiness.assess_setup` includes the data in `advisories`, separate from reasons and actions. Existing status, startup blocking, text formatting and exit-code decisions remain unchanged. Index health exposes the assessment for agents whose host hides stderr.

## Fresh-install entry from a verified release

The archive’s root Python launcher delegates to the `upgrade/` package. An owner or agent checks a private copy against the independently obtained release digest, previews a named target and host, and passes the accepted fingerprint to apply using the same verified copy. The installer hands off to setup and the project install log. The reviewer compares the actual project and shared-user effects with the disclosed plan. Owner decisions about Phase 2 content resume after host restart.

Fresh ZIP preview includes the indexing mode in the approved fingerprint. Background code indexing is the default. Pass `--foreground` to both preview and apply to wait. Apply rechecks the decision before staging and again before publishing files. It stages the recovery command and pending status before launching setup. A successful launch leaves verification to the restarted host. Check worker status, lock release, explicit health and representative results before using the code index. Never start a replacement while the original job is active or its status is uncertain.

Machine setup provisions shared dependencies and models. Host registration, the install log, indexes and guidance belong to the project. The current bootstrap still performs both kinds of work. Plain `wf setup` stays synchronous by default, including for existing checkouts. Required migrations still publish synchronously.

After restart the coordinator follows seed 012. While the index builds, independent inputs can support two isolated read-only drafts. The coordinator holds dependent work until its inputs are ready, rechecks source and decision dependencies, preserves authored changes and publishes in install-log order. An invalidated input discards all dependent drafts. Serial execution uses the same publication rules. After interruption the live log and verified artifacts determine the resume point. Check final audit and current indexes separately.

## Primary Control Paths

### Optional inference service

`inference_provider.py` reads the distribution-owned `inference_profile.py` for
every selection. The default delegates to the existing Tensorwell client; local-only
selection returns the existing local fallback; an explicit extension loads its
declared flat helper and validates both capabilities before use. Setup and indexing
use the same facade outside MCP. Extension factories and operations receive finite
monotonic deadlines; their trusted transports enforce them, and late or malformed
results are refused with fixed nonsecret errors. No failed extension request retries
another provider. Existing search/lexical degradation still reports unavailable
inference and does not construct a replacement model.

The server reload evicts the facade and declaration with other framework routing
modules, and the existing helper inventory reloads the adapter and reports its source
digest. The profile and facade are explicit members of the core script and setup
source inventories. Implementation reload executes their exact source bytes and
refreshes their launch digests only when pre/post source hashes agree. Before reload,
a changed profile or facade is reported as stale; after reload its current routing is
represented by the updated identity. Model compatibility pins remain bound to the
loaded index runtime and require restart when changed.
Selection and actual execution reuse the existing status fields with a bounded public
provider label. Status itself performs no adapter or network work.

Actual MCP serving enters the FastMCP lifespan and schedules a once-per-process
Tensorwell discovery/start worker; tool registration does not wait for it. The worker
uses a qualified installed controller only for a bounded start of the existing
configuration. Client deadlines terminate/reap only the exact owned CLI child and grant
no authority over the shared daemon. Ready services can also be reused by standalone
index/setup processes, whose imports never initiate startup. Inference selection and
raw query/document roles are specified in [Embedding model](embedding-model.md#optional-tensorwell-execution-wave-20nju).
Compact server-info status reads cached client state without a fresh probe.

Implementation reload refreshes the client in place while preserving its process-owned
locks, startup-once flag and any existing startup worker. It invalidates the qualified
pair cache; discovery or inference from the previous client generation cannot publish
new cached state or return service output. The existing worker keeps its original
deadline, and reload never schedules another start or stops the shared service.

### MCP process lifetime and cleanup

The agent host owns each stdio connection and its server process lifetime.
`wf_reload_mcp` updates the implementation and handler inside that same process;
it does not replace Python or disconnect another session. `wf_server_info` and
reload expose `data.process` with PID, parent PID, project root and monotonic
uptime since the first server implementation import. Uptime survives reload.
The explicit reload result says whether the implementation changed and that the
process was not restarted. Runner changes still require a host restart.

Reload first pauses monitor callback admission under a shared condition and waits
up to one second for active callbacks to drain. Admission and active bookkeeping
use the same condition; callback bodies execute outside it, and their active
interval includes status/error processing. If preparation times out or raises,
the pause is released without stopping workers or disposing handler resources.
The blocked callback continues; ordinary scheduling resumes without a reload.
Preparation refusal reports phase `prepare` and `handler_preserved: true`.
Successful preparation keeps admission paused until cleanup stops the workers.
This budget covers preparation waiting, not the existing public reload tool's
telemetry projection work. It does not quiesce arbitrary foreground tool calls.

The serving lifespan finalizer resolves and closes the current handler, including
a handler installed by reload, on normal exit or serving exception/cancellation.
`ImplHandler.close` attempts the two monitor stops, telemetry close and cache
invalidation independently, clears index references and reports named failures.
Each monitor join waits at most one second; a surviving worker retains its
thread and stop-event references for retry. Reload refuses before module
re-execution or handler replacement when cleanup is incomplete, leaving the same
handler installed. Other independent resources may already have been released;
this is a retryable cleanup failure (phase `cleanup`, `handler_preserved: false`),
not a promise of uninterrupted service. Both background monitors are already
stopped or paused and the retained handler restarts neither; the response names
them in `monitors_stopped` and says to retry `wf_reload_mcp` or restart the host,
and `index_health` reports each as `paused` even when a timed-out worker is alive. Failures after destructive cleanup begins
are not rolled back; the preservation guarantee applies only to preparation.
Shutdown failures are reported on stderr without replacing the serving error.

EOF regression coverage includes idle serving, repeated reload and finite active
work. It does not promise immediate interruption of arbitrary blocking/native
work or graceful cleanup after SIGKILL. A quiet host-held connection is not proof
of abandonment: Wavefoundry adds no idle killer or cross-session process sweep.
Cleanup never stops Tensorwell's shared daemon or menu application. If cleanup
continues to fail, restart the MCP connection through its host when other work
on that host can be interrupted.

### Lifecycle response completion

The four native create, prepare, implement and close handlers construct their core
response, then pass through `_lifecycle_context_result`. An explicitly declared
`EXTENSION_LIFECYCLE_RESPONSE_CALLBACKS` helper receives detached response/argument
copies at that point, before context-efficiency recording and checkpoint projection.
Its bounded JSON mapping occupies only `data.extension_response`; callback failures
add a bounded advisory without changing core publication truth or retrying writes.

Mutating calls keep their existing project publication hold until completion returns.
Preview retains its existing nonmutating behavior without that hold. An early return
that never reaches completion has no callback; unsupported tools have no late fallback.
Canonical aliases and overrides that delegate to the core reach this boundary once per
core execution. The helper uses the existing declared-source loader, provenance and
reload cleanup; no extra scan, evidence file, approval step or network work is added.
The callback is trusted synchronous code, not a sandbox, deadline or rollback boundary.

### Read-only lifecycle inspection during a retained upgrade

Only the native Prepare `dry_run`/`evaluate` and close-wave `dry_run` paths may inspect a retained upgrade. The registration guard binds the actual arguments and checks the native handler identity; canonical aliases use the same route, while replacement handlers and other publishers retain the guard. A private call context skips the lifecycle lock, completion callback, focus and accounting publication only after bounded checkpoint compatibility and loaded-code checks pass. Validation still runs once; no upgrade continuation, indexing, model startup or checkpoint changes occur.

The checkpoint check accepts supported protocol and legacy memory shapes, extension phase names, and checks repository identities when supplied. It compares installed VERSION with recorded versions and uses the existing loaded-source and ordered runner digest formats through capped no-follow reads. These local read adapters must stay aligned with `setup_readiness`'s source inventory/schema and the runner's two launch files. This proves advisory shape/current-code compatibility, not pack integrity, resume authority or upgraded readiness. Unreadable, incompatible or stale state refuses with `upgrade_preview_unavailable` and preserves the checkpoint.

The child uses `docs-lint --read-only` with bytecode disabled and no inherited cache prefix. This full assessment performs the existing checks but publishes neither scanner findings nor skip observations. Newly detected secret findings are returned as failures with an explicit unpublished notice, so a close preview cannot mistake an unchanged findings ledger for a clean scan. There is no second scan. `--changed`, advisory incremental options and `--write-migration-audit` are incompatible with `--read-only`. Ordinary no-upgrade previews retain their existing observation/callback behavior.

### Path 1: Lifecycle ID Generation

1. Use `wf_create_wave` for waves, the spec creators for plans, and `wf_new_adr` or `wf_new_contract` for finished documents. The tools share the project allocator. When MCP is unavailable, use `wf lifecycle-id` with the appropriate kind and slug.
2. Script reads `docs/workflow-config.json` for the `lifecycle_id_policy` block (`scheme_version`, `epoch_utc`, `offset`, `hour_offset`) once per mint
3. Encodes the base value per scheme — `v2`: `offset + days_since_epoch × 4096 + blake2s-hash entropy(kind, slug)`, min-width-5 base36, no modulo (values past 36^5 widen gracefully to 6 chars); `v1`/absent: `(days_since_epoch × 288 + bucket_5min) mod 36^5`, 5 base36 chars — then linear-probes past on-disk IDs to the final prefix. The on-disk IDs come from the plans root, every candidate wave and archive folder, `docs/architecture/decisions` and the maintained contract roots; minting never mints blind (wave 1zrak): a prefix source that is present but cannot be inspected or listed refuses with `record_root_unreadable` (the plans, waves or archive root, or the decisions directory) or `record_folder_unreadable` (a candidate wave or archive folder), path-free, instead of being read as empty, while a dot-prefixed or symlinked candidate folder it cannot list is skipped, as discovery skips it. The refusal reaches the spec creators and `wf_create_wave` as a structured error, and the CLI prints `lifecycle_id: error: <diagnostic>` and exits 2. The local dashboard's document endpoint answers the same refusal with `503` and the diagnostic.
4. The CLI prints a preview without reserving the ID. For a completed ADR or behavior contract, pass the draft on standard input with `--create-in` and an existing destination directory. The publisher rechecks the prefix under the lifecycle lock, creates a new file exclusively and prints the saved stem. Use that final stem to update the index. If publication stops midway, check for the saved page before retrying.

The `scheme_version: "v2"` policy is provisioned by code, not agents: fresh installs auto-provision via `wf setup` Step 0 (`setup_wavefoundry._provision_lifecycle_policy_if_absent`, repo-root-anchored, absent-block-only); upgrades run `upgrade_wavefoundry.py` Phase 2c (`materialize_lifecycle_policy`) automatically and re-verify at cleanup via the reconciliation backstop; the standalone `wf upgrade --materialize-lifecycle-policy` command is the recovery fallback. All paths are idempotent — a repo already on v2 is never re-provisioned.

**State read:** `docs/workflow-config.json`, occupied prefixes, target collection and index
**State written:** Preview writes no record. The CLI saves the page and leaves the index to the author. MCP also writes the index entry.
**Domain owner of mutation:** The allocator supplies IDs. The MCP registration wrapper owns locking for document creation.

#### Decision and contract publication

`wf_new_adr` and `wf_new_contract` preview without a reservation. For create, the server takes the lifecycle mutation lock, then the project publication lock. It calls `artifact_publication.publish` inside that scope. The writer validates the draft, contained paths, existing identities and index before creating the page exclusively. It checks for intervening edits before atomically replacing the index, preserving unrelated content.

The two writes can fail separately. If the page survives an index failure, the server preserves the identity and retry instructions in the error response. An identical create can add the missing entry without allocating a second ID. A completed retry changes nothing. A different draft or conflicting link needs author review. See the [publication inputs and results (repository only)](https://github.com/coryhacking/wavefoundry/blob/main/docs/architecture/contracts/mcp-tool-surface.md#document-publication).

### Path 2: Docs Lint Gate

1. **Agents:** MCP **`wf_validate_docs`** / **`wf_garden_docs`** call the same `docs_lint.py` / `docs_gardener.py` backends as the CLI launchers. **Hooks / CI:** **`wf docs-lint`** (canonical cross-OS dispatcher subcommand) calls `python3 .wavefoundry/framework/scripts/docs_lint.py`. This repository does not rely on repo-root `./docs-lint`.
2. Linter reads `docs/prompts/prompt-surface-manifest.json`, checks `framework_revision` against `.wavefoundry/framework/VERSION`
3. Validates required prompt docs exist, metadata fields are present, wave/journal roots exist. The blocking `markdown_control_character` check flags C0 controls except TAB, LF and CR, plus DEL and all C1 controls. It skips closed or completed records and their contents, the record archive and the memory archive. Delete a flagged character or replace it with its visible code point.
4. Reads optional `docs/lint-rules.toml` once per invocation through a capped,
   contained no-link read. Its literal `[exclude].paths` list filters only the
   generic metadata and outgoing-link loops in full and incremental lint.
   Existing required-document and renderer policy/protocol registries plus
   resolved record roots and agent/prompt trees protect operating contracts from
   exclusions. `docs/README.md` is the presence-only exception: its content may
   opt out while the required-file check remains. Excluded docs still receive
   bounded read/refusal checks; corpus, lifecycle and secrets checks remain active.
   Invalid rules grant no exemptions and produce a blocking diagnostic.
5. Exits 0 on pass or non-zero with actionable error on failure

The shared incremental full-fallback inventory includes the rules file. Its
creation, content change or removal invalidates advisory lint identity; there is
no persistent rules cache. Install and upgrade audits reuse this lint path, with
no new scan or upgrade phase. Search/index eligibility is independent of lint
exclusions. See [configuration and examples](../contributing/build-and-verification.md#project-documentation-exclusions).

**State read:** `docs/`, `.wavefoundry/framework/VERSION`
**State written:** scanner findings and skip observations by ordinary lint; none with `--read-only`
**Triggered by:** Claude Code post-edit hook (after any `docs/` file edit), manual operator run

### Secret scanning and the offline engine

The scanner's outer owners retain file selection, local policy, redaction, findings publication and cache eligibility. `scan_secrets.update_secrets_scan` handles the indexer's precise changed set; `run_secrets_scan.main` handles the standalone candidate set with content-addressed skips. Both incorporate rule/profile/asset and runtime-path policy identity into currency and withhold affected paths from clean caching when work or publication is incomplete.

Before candidate inspection or cache no-work shortcuts, validate `constants.SCAN_RUNTIME_ROOT_NAMES`. Its upstream default is only `.wavefoundry`; forks extend the module-owned tuple. `secrets_validators.is_scanner_excluded_path` applies the fixed six immediate runtime directory names with a required descendant, at any depth and independently of Git. Full/changed Git, non-Git, explicit-file and incremental pre-hash paths share that boundary with existing history cleanup. Invalid declarations refuse; near-miss paths and project source remain eligible. Both cache fingerprints include constants.py and secrets_validators.py so policy changes cannot reuse old selection results. See [runtime scope and fork declaration](../contributing/build-and-verification.md#exclude-runtime-artifacts).

1. Merge framework and project configuration while preserving same-ID overrides and disable/policy precedence. An unprofiled framework selects legacy CEL; an omitted project profile inherits the framework profile. Explicitly incompatible profiles refuse. Global profile metadata must survive merge and worker transport.
2. For `betterleaks-v2-8f376ff9`, send bounded data to `betterleaks_worker.py`. The owned Python child parses configuration, compiles the finite Expr/regex profile, verifies local tokenizer/dictionary assets and runs `betterleaks_engine.py`. The parent bounds each operation at 115 seconds plus at most four seconds of cleanup; failure never selects an unbounded serial fallback. `expr_filter.py` and `secret_tokenizer.py` own expression and token-efficiency semantics; legacy `cel_filter.py` remains separate.
3. The engine evaluates global/per-rule filters, captures and correlated components, then returns bounded findings or an explicit incomplete outcome. Imported provider actions remain inert. A path-only PKCS#12 rule can yield a metadata finding before binary-content refusal, without reading that binary. Eligible-file resource limits are explicit incomplete outcomes; intentional binary/policy omissions remain separate.
4. Validate worker output before applying local redaction, JWT and confirmation policy. Publish findings through existing owners; partial or failed work cannot clear pending findings or establish clean scan currency. Rule/profile/asset changes cause both consumers to revisit unchanged files without discarding prior dispositions.

The worker is a cost/ownership boundary, not a security sandbox. Its runtime uses Python and packaged local data, with no Go executable, provider action or automatic asset download. Full pinned coverage and cost require the owning wave's actual consumer qualification; a compatible parser or a count of 474 rules is insufficient. Native Windows worker execution remains unqualified.

Completion evidence reuses `scanner_skips.py` and its atomic guard-history record. CLI/MCP return bounded incomplete-file evidence; docs recording and close reject an unfinished eligible scan even when no secret finding was produced. Outstanding failures survive unrelated runs and cache hits. Complete coverage, proven removal or a currently applicable explicit exclusion resolves them. The close reader exposes `scanner_completion` and refuses `secret_scan_incomplete`; malformed coverage blocks completion, while missing history proves no prior whole-tree coverage. Findings and their dispositions remain separate from operational scan success.

### Path 3: Platform Surface Rendering

In Phase 2 the renderer restores a missing Investigator role from seed 211 starting at 2.5. During pending row 2.9, sync reconciles the layout-specific manifest before generating missing baselines, owned regions and eligible wrappers. It preserves local registrations, refuses conflicts before writing and reports changed paths. Dry runs and ordinary renders outside 2.9 skip the manifest bootstrap. The permission boundary stays the same.

1. Operator or init process runs `python3 .wavefoundry/framework/scripts/render_platform_surfaces.py`
2. Before cleanup or the first write, the orchestration layer resolves every selected platform write root (`.claude`, `.cursor`, `.github`, `.junie`, `.windsurf`, `.agents` as applicable), unconditional launcher/ignore roots, every registered review carrier, and every enabled native/Investigator destination against the resolved repository root. Any pre-existing/static final, parent, or common-ancestor symlink escape in the repository state presented to the command returns nonzero with no platform/agent mutation; fresh `wf setup` therefore stops before `setup_index.py`, and upgrade stops before pruning, the docs gate, and index update. Rendering assumes exclusive control of these path namespaces for the duration of the command; concurrent local filesystem substitution after preflight is outside the supported threat model and is not claimed race-safe
3. After the complete preflight passes, the platform renderer generates enabled platform entrypoints and merged configuration, including `.claude/hooks/*`, `.cursor/hooks/*`, `.github/hooks/*`, `.claude/settings.json`, `.mcp.json`, and `.junie/mcp/mcp.json`
3a. With `--include-permissions` (upgrade, including the 1.51.0 orchestrator's Phase 1 child and its permissions-only backstop, and `wf setup`; never `wf_sync_surfaces`), before any platform write the renderer runs the spec-tool permission migration (wave `24buu`, change `24ax3`), whatever platforms are selected. It copies each exact old-name rule in `.claude/settings.json`, `.claude/settings.local.json` and `.codex/config.toml` to the renamed tool with the same category and constraint (Codex by text insertion, re-parsed and kept only when the document differs by exactly the additions; a symlinked, outside-resolving or unparseable file is not written). It then reads, never writes, the user-level Claude and Codex settings and the enterprise managed settings (`spec_tool_permissions.outside_layer_paths`, overridable through `CLAUDE_CONFIG_DIR`, `CODEX_HOME` and `WAVEFOUNDRY_MANAGED_SETTINGS_PATH`), and writes an upgrade-verification receipt under `.wavefoundry/cache/spec-tool-permissions/<workstation scope>/` for each renamed tool that no repository or readable outside layer still restricts. The managed allow rules render after that, so they move to the new names in the same pass. `assess_layers` reports repository, outside-layer and review holds separately; setup readiness reports the routes setup would still migrate or verify as `spec_tools_withheld`.
4. It then calls `render_agent_surfaces`; its controlled council-role migration also moves named role files and repairs only exact supported local Markdown destinations in current docs (see Upgrade council-role link reconciliation below). Before that function's Investigator-availability guard, the agent renderer materializes missing-only lifecycle prompt baselines and reconciles only the typed registry's framework-owned executable-review marker regions under `docs/agents/`, `docs/prompts/`, `docs/contributing/`, and explicitly enabled native role destinations under `.claude/agents/` and `.codex/skills/`. Missing required canonical carriers are materialized, absent optional/native roles stay disabled, malformed markers fail safe, and project-authored bytes outside the marker pair remain unchanged. The exact upgrade-prompt destination joins the complete preflight. After Phase 0c may have run the old in-process lifecycle reconciler, Phase 1's freshly extracted renderer replays only the shared `UPGRADE_POLICY_BLOCK` marker through `review_policy_reconcile.py`; the lifecycle reconciler remains primary owner, surrounding project prose is preserved, and no other lifecycle carrier moves into renderer ownership
5. The renderer finishes the remaining bin-launcher, ignore/attributes, and cleanup work only after agent-surface reconciliation succeeds. It reports tracked paths matching only the canonical runtime ignore rules, using a read-only, project-scoped Git census. Failures are advisory and explicit; Git tracking and runtime files are never modified by the census

The installed runner and the incoming package both check retired investigation surfaces before extraction. A legacy runner gets this check from the incoming upgrade extension. The renderer repeats it against disk. The role is project content. Its top-level identity permits selective translation even after a full rewrite. Unrecognized prose stays intact and the report identifies possible live references by line. Disposable host files must match a known complete version after line-ending and blank-suffix normalization. Before retiring the role, migration checks the translated bytes, file identity, ownership and access, including on an interrupted retry. An unverifiable permission boundary requires owner reconciliation.

**State read:** `.wavefoundry/framework/scripts/` (templates), `.wavefoundry/framework/install/` (missing-only baseline templates), registered carrier seeds and enabled target files; with `--include-permissions`, the user-level and enterprise host settings named in step 3a, read-only
**State written:** `.claude/`, `.cursor/`, `.github/hooks/`, `.junie/mcp/mcp.json`, `.mcp.json`, framework-marked regions in registered review carriers under `docs/` plus explicitly enabled native role carriers under `.claude/agents/` and `.codex/skills/`, controlled role-file moves and exact local Markdown link destination repairs in current docs, and the missing-only whole-file baselines it materializes when absent (`docs/plans/plan-template.md`, the lifecycle prompt baselines under `docs/prompts/`, the pointer-form review carriers), each stamped `Last verified` on write. During upgrade only registered lifecycle prompts and the plan template qualify for whole-file replacement under the checks described in **Upgrade lifecycle baseline drift**
**Must not touch:** `.github/workflows/`, `.git/hooks/`, and the Backstage/TechDocs trio (`catalog-info.yaml`, `mkdocs.yml`, `docs/index.md`), which only Path 3a writes

### Optional arc planning (wave 22bs0)

**Plan arc** maintains one concise outcome and continuation record from operator intent, relevant waves/changes, decisions and handoff. Stable seed `171-plan-initiative.prompt.md` owns the workflow under its new public name. Seed100 authors missing local guidance; seed160 reconciles existing/customized prose. The renderer emits the profile-resolved thin skill only when its backing prompt exists. A manifest-registered legacy Plan initiative prompt can move byte-for-byte through the existing prompt-name migration; conflicting copies stop the move. Unregistered legacy prose is handled by the agent reconciliation instructions. Migration of a prompt does not merge its contents or migrate arc records.

Default layout is `docs/arcs/<id> <slug>/arc.md`. The record contains the outcome and success evidence, useful path and dependencies, progress with wave links, and next step. It summarizes authoritative evidence; wave closure alone does not establish benefit. Waves retain their existing folders, changes and review authority. The shared lifecycle ID producer recognizes the arc kind separately from change kinds and includes arc records in collision discovery. There is no new endpoint, status database or approval gate.

Plan arc calls `wf arc-html --arc SHORT_ID --write` after creating or revising a record.

Treat public headings, prose, tables and labels as shareable offline. A `## Private` heading hides itself and its entire subtree until a valid sibling or higher heading. The same rule applies to nested private headings. A malformed marker such as `##Private` fails closed and hides everything through the end of the file.

For an overview, follow one decision across several views. Start with the actors and handoffs, trace a normal case and a failure, then show what happened in sequence and which measurements support the next decision. The [worked example](../arcs/26f8x%20visual-architecture-and-delivery-guides/arc-visual-architecture-and-delivery-guides.html#visuals) uses the [Checked agent work field guide](../reports/checked-agent-work.html#demo). The [migration rehearsal](../arcs/26916%20install-once-initialize-anywhere/arc-install-once-initialize-anywhere.html#cutover) follows two projects on one timeline. Both examples are hand-maintained.

In hand-maintained guides, show roadmap entries, steps and screen descriptions under visible headings. Reserve disclosures for alternate representations of information already visible. The current generator still folds concept screens. Use ordinary headings and paragraphs when the full sequence needs to stay visible on a generated page. For a generated page, put milestones in order with columns for stage, change and evidence. The renderer displays this as a table. Separate proposed steps from dated observations. Place a takeaway beside each diagram or chart. Give the sample size, units, period and limitations for measured comparisons. Keep essential explanations visible, label simulations and verify that the offline copy still makes sense on a phone, in both themes and with motion reduced.

Under `## Workflow`, number one step per item. Use `1. Label — description` for a heading with its description always visible or a plain numbered item for a simple step. Without authored steps there is no automatic workflow fallback. Diagrams and reading tips never supply steps.

Use ordinary Markdown pipe tables with outer pipes, a separator row, unique nonempty headers and the same number of cells in every row. Under `## Architecture`, `## Roadmap`, `## Handoffs` or any other public H2, choose the headers by the reader’s question.

- **Who sends what to whom?** Use `| From | Interaction | To |` for directed edges. Give each branch and join its own rows. For a process, show who accepts responsibility. For an integration, name the exchange. For security, show what crosses a trust boundary and where access is checked. Label proposed dependencies explicitly.
- **How much did we measure?** Use `| Measure | Observed | Scale |` for measured bars. For performance, put the unit in Measure, such as `Latency (ms)`. Use bare decimal numbers with `0 <= Observed <= Scale` and a positive Scale. Keep unknowns in text and distinguish targets from observations.
- **What changes or what do we give up?** Compare migration stages, rollback conditions or decision tradeoffs side by side. Other tables render as ordinary text cells. Delivery waves retains its special membership rules.

The renderer specializes two additional public tables, one per H2. Exact headers `Screen | User sees | Action | Open question` give an illustrative sequence with native disclosure controls. Exact headers `Evidence | Source | Limitation | Next check` give attributed observations with explicit limits. All cells must be populated. Otherwise the ordinary table or readable text remains. Both views retain a table alternative and escape every value. The source label is inert. Neither format establishes delivery or approval.

Only local record links in the first column of the Delivery waves table (using the configured plural) select delivery records. Their statuses take precedence over summaries. Conflicts remain visible and missing records stay unknown.

Preview and `--check` leave files untouched. The generator maintains a relative backlink and a sibling `arc-<arc-slug>.html`. Normal writes protect edited pages. A targeted `--rebuild` requires `--arc` and can replace an edited marked page. Custom pages remain protected.

`vocabulary_profile.ARC_NAME` and `ARC_KIND`, the `plan-arc` prompt-name override, and `record_paths.ARCS_ROOT` supply downstream naming. An Epic distribution can use `docs/epics/<id> <slug>/epic.md` and Plan epic / wf-plan-epic. Naming changes never silently rename arc documents; an explicit migration retains IDs/content and repairs references. Read-only invocations write nothing; installation/rendering creates no arc records. Envision can suggest optional subsequent Plan arc work; Plan spec uses supplied context without redirecting requests or making arcs mandatory. Subsequent lifecycle work rechecks mutable facts and leaves vision ownership intact.

### Envision roadmap authoring and planning handoff (waves 21u1e, 21y6d, 21xq1, 220a9, 224us, 224uu)

Seed 179 owns Envision's always-read strategic core; four canonical `seeds/envision/{research,revision,review,delivery}.prompt.md` files own procedural phases. Seed100 authors missing local counterparts at `docs/prompts/envision-project.prompt.md` and `docs/prompts/agents/envision/`. Seed160's agent editing pass reconciles the entire explicit family using retained old/new canonical text and local additions, including companion-only changes, moved customized clauses and incomplete retries. Conflicting policy or ambiguous moves stop affected reconciliation; successful moves leave one owner. Setup/rendering alone does not author or merge this prose. The subsequent renderer emits the existing thin `wf-envision` skill via `SKILL_REGISTRY`/`render_skills`, gated on the core and active hosts. Helpers have no public command or registry entry. Existing package/extraction paths carry nested sources; no loader, MCP endpoint or runtime orchestration state is added. Upgrade never runs Envision or alters actual vision/evidence outputs.

The author reads each exact local companion before its dependent action: research before evidence gathering/assessment, revision before changing an existing vision, review before briefing/repair, delivery before final validation/status/adoption handoff. Missing, unreadable or conflicting required guidance stops that step without a canonical fallback around project policy or automatic setup. Core authority, preservation and authorized-research limits remain active throughout. Reviewers receive their applicable remit and necessary evidence rather than the whole authoring workflow.

Authoring distinguishes originating need, binding commitments, present deployment and possible product responsibility. For an open destination, serious alternatives receive concrete experiences, value, obligations and consistent uncertainty treatment before the recommendation is drafted; a chosen destination is preserved. Before polishing the full document, the author drafts the unified paragraph and uses it in discussion. After alternatives become concrete, the author facilitates remaining consequential choices one at a time, explains implications and reflects the operator’s answer before settling dependent direction/review work. Independent evidence work can continue; chosen destinations and explicit draft-only/no-interview requests are respected. Strategic selection is distinct from wording approval, adoption and implementation authority. Newly surfaced delivery choices return to scoped conversation without bypassing revision coverage or bounded repair. Current capabilities are classified from source, artifacts and attributed experience and remain consistent through priorities. Targeted corrections propagate into affected prerequisites, horizon order and immediate advances; unaffected work stays intact, and strategic changes return to the operator. Research distinguishes source types, dates, limits and contrary evidence; technical shifts need causal evidence and credible alternatives. For products within an organization, briefing and research use relevant mission, portfolio, customer evidence and operating context, separating commitments from public positioning and hypotheses. Existing roles challenge company fit, unjustified ambition limits and cross-product dependencies; company research is conditional and grants no strategic authority. Delivery identifies consequential company evidence and remaining assumptions. The delivered argument opens with its title immediately followed by one unified standalone vision paragraph conveying the project’s enduring purpose, intended future and beneficiary value; selected and provisional directions stay explicit. The next section is Roadmap, then reasoning and useful horizons. Routine metadata and review/adoption accounting belong at the end, with consequential provisional status and uncertainty beside affected claims. Clear, specific headings serve reader purpose without forced verbs or process preambles; explicit project schemas and genuine existing titles retain precedence. One selected product/domain reviewer first reconstructs the opening alone, then the overview, with answers retained before full explanatory context. It continues normal role review after that context arrives; other roles receive the full packet directly. Unavailable or excluded independent reading is disclosed, not replaced by a claimed independent self-check. It connects transformative capacity, unresolved breakthroughs, independent intermediate value and ordered immediate advances, with decreasing precision at distance. Consequential technical and nontechnical dependencies count toward the critical path; missing proof does not silently shrink ambition.

The default artifact is one canonical vision, with consequential citations, assumptions and open choices integrated into its argument. Full review accounting lives in the delivery response; routine metadata and a compact dated status at the vision's end name actual roles, the reviewed draft or scope, pending findings and substantive unreviewed changes. Readable labels and existing Git references are optional aids; early exploration needs no formal revision sequence or hashes, and status-only edits create no revision ceremony. Review targets stay unchanged or are supplied as an existing commit/plain copy; concurrent drafting stays outside them until the bounded repair. Retain pre-repair text through verification and delivery. Git history supplies durable checkpoints under project/operator commit rules without adopting the vision; it covers only content actually committed. Prefer formatting before review, or inspect later diffs with semantic Markdown checks; confirmed formatting-only changes need no automatic re-review. Disclose unavailable historical review text and substantive coverage gaps rather than inventing provenance. Explicit project/operator evidence-location instructions override the default. Separately reusable research needs a concrete purpose before creating a companion and must honor a single-document request. Existing siblings authorize no overwrite, deletion or silent invalidation: needed conclusions and references are preserved, historical siblings left unchanged are reported, and retirement requires operator direction. Read-only requests write nothing.

New/substantial visions default to product strategy, domain/application workflow, senior architecture and independent challenge; depth follows stakes, maturity and uncertainty, with consequential specialties. Less needs a brief-specific reason; high stakes/uncertainty retain the default unless the operator directs otherwise. Product strategy and challenge examine uneven alternatives, asymmetric evidence and conflated scope. Reviewers read identified revisions; understanding findings join the other initial findings before one bounded author repair. Affected reviewers verify the revised passages, then substantive repair stops with pending findings disclosed. The three feedback opportunities share this limit; they do not trigger full-workflow reruns. Return only for concrete mismatches, new evidence or unresolved consequential choices; stop when resolved, repetitive or dependent on missing evidence, operator choice or expanded scope. Later authorized edits receive new revision/coverage accounting. No-new-finding verification proves neither uselessness nor convergence. Shared framing, model limits and unavailable coverage remain explicit. Stakeholder prose uses plain responsibility/perspective labels. Archetypes may be internal techniques; an explicitly requested standalone Council retains its full protocol. No extra chair, consensus, lifecycle approval or implementation authority follows. Delivery reports adoption; only operator direction writes a new canonical-pointer designation, and existing adoption survives revision.

Seed 170's conditional Plan spec bridge consumes only an explicitly project-designated or operator-adopted vision; Git tracking is neither necessary nor sufficient. Root VISION.md is a discovery fallback, not automatic adoption; an undesignated file is mentioned only when the request and already available context make it plausibly relevant, without reading it to decide relevance. Planning starts with the opening, roadmap overview and relevant horizon, following references needed for consequential dependencies, constraints or conflicts. Planning names the requested change's relevant horizon, outcome and prerequisites in existing Product Intent or requirements; it does not select different work or redirect the request. Unrelated work states legitimate nonalignment and no vision means ordinary planning. Delivery evidence informs horizon progress; recording it in the vision is an Envision revision or an explicit operator edit. Seed 160's changed-seed170 mapping carries this bridge into existing Plan spec prompts with the existing preservation/conflict rules. These are advisory instructions, not a runtime write guard or proof of universal host adherence.

### Shared writing guidance (wave 224i4)

The local `AGENTS.md`, prompt index and technical-writer role point authors to `.wavefoundry/framework/docs/writing-guide.md` when they author or substantially revise prose. Seed020 supplies the shared response rule; seeds050/100/233 author those local references. Existing review carriers load seed209's Executable Review Evidence Protocol, which directs reviewers to check reader meaning and action within their existing remit. Explicit user formats and local writing policy retain precedence; machine contracts and audit history remain intact.

`build_pack.collect_files` includes the guide as a regular framework document, and `upgrade_wavefoundry._extract_feature_members` delivers its bytes independently of changed-seed detection. Seed160's **Reader-centered writing reconciliation** directs the same-run agent merge of short references and the technical-writer identity, including fresh/customized destinations and retries. It preserves local additions and metadata, stops affected conflicts and checks actual guide/reference destinations. The local upgrade prompt explicitly loads that section. Setup/rendering alone does not merge authored prose. This route adds no runtime loader, command, review lane or gate, and never rewrites historical artifacts or visions.

### Claude modernization worker briefing

`render_platform_surfaces.py` owns the `CLAUDE_HOOKS` registration, generated `.claude/hooks/wf-modernization-briefing.py` and simulation-helper mapping. The existing settings merger preserves operator entries and unrelated settings while reconciling one owned `SubagentStart` entry. No plugin install or cache discovery is required.

Claude dispatches plugin-qualified `code-modernization:` agent identifiers to the hook. The standalone stdlib body disables bytecode before its imports, reads at most 16 KiB plus one overflow byte, and validates the event, JSON object and anchored identifier before returning a fixed `hookSpecificOutput` with `hookEventName: SubagentStart` and `additionalContext`. Malformed, oversized and unrelated payloads produce no briefing and exit successfully. The host timeout is five seconds. Payload text and transcript paths are never echoed or followed; the body performs no filesystem reads/writes, framework activation, child command, MCP or network operation.

The context points workers to `AGENTS.md`, seed 180's canonical delegation/retrieval rules and Investigator. The coordinator supplies the assignment's change/ACs, path ownership and expected evidence, then records returned results. Investigation can precede readiness; implementation, review, closure and commits keep their existing authority boundaries. Context delivery grants no permissions and does not enforce worker adherence. Other hosts retain coordinator-led briefing without a new adapter.

**State read:** bounded event stdin only (apart from interpreter/module loading)
**State written:** none; fixed context on stdout only

### Path 3a: Backstage/TechDocs Baseline Command and MCP Tool (wave 1vj4e)

1. An agent calls `wf_techdocs_baseline(mode='dry_run'|'run')` over MCP (the agent-first entry: `dry_run` reports `absent_paths` and writes nothing; `run` writes under `project_state_publication_lock`, in-process, a registered `fail_fast` publisher), or an operator runs `wf techdocs-baseline [--root PATH] [--json]` (the CLI, the no-MCP fallback and what install-log row 2.13.5 names); the **Refresh TechDocs** workflow does one of these at row 2.13.5 and on demand. Both entries call the same `render_agent_surfaces.render_techdocs_baseline(repo_root)`; no render pass, setup step, or upgrade phase calls it.
2. Precondition first: unless `docs/references/project-overview.md`, `docs/ARCHITECTURE.md`, and `docs/prompts/index.md` are regular files, nothing is written, one stderr line names the missing targets, and the exit code is 1.
3. Containment classification of all three destinations through `_contained_review_carrier_path` before the first write: an in-root symlink to a regular file is present and preserved; an escaping symlink, a directory, a dangling symlink, or another non-regular object raises `RuntimeError` (exit 2) with nothing written.
4. Missing members are materialized from the packaged `.wavefoundry/framework/install/*.template.*` assets (target copy first, packaged module second) with `{{entity_name}}` and `{{generated_at}}` substituted, written with `O_EXCL` so a member that appears mid-run is never truncated; each generated file carries a one-line generated-by stamp. Present members are preserved byte-for-byte whether or not they carry the stamp.
5. The post-render tree is classified by the stamp alone (`classify_techdocs_baseline`): stamped members are generated, unstamped members are project-owned, and a mixed trio yields exactly one `techdocs-baseline: WARNING` plus the `partial` record in the `--json` envelope; a rerun recomputes the same record from the tree. Nothing is persisted in a lock.

**State read:** the three navigation targets (existence), `.wavefoundry/framework/install/catalog-info.template.yaml`, `mkdocs.template.yml`, `techdocs-index.template.md`
**State written:** `catalog-info.yaml`, `mkdocs.yml`, `docs/index.md`, missing-only; project-owned after creation. The trio is not written atomically: a failure after preflight can leave an earlier member on disk, which the error envelope names in `written_paths` and a rerun completes (missing-only)
**Must not touch:** any existing member of the trio, anything outside the repository root

### Path 3b: TechDocs Publication Audit (wave 1vqqi)

**Trigger:** `wf techdocs-audit` (CLI) or `wf_techdocs_audit` (read tier), and Step 3 of the Refresh TechDocs workflow.

**Steps:** send the request over stdin to an isolated worker with a hard ten-second worker deadline -> parse the recognized `mkdocs.yml` shape (`docs_dir`, `nav`, `exclude_docs`) -> resolve `docs_dir` through the shared containment helper and enumerate survivors per path, re-checking realpath containment before `is_file()` because enumeration follows symlinks the way MkDocs does and a link can leave the root -> retain refused logical survivor targets as an explicit `survivor_target_escapes_root` degrade and use that set when scoring links -> compute the boundary with MkDocs' own semantics (defaults prepended, last match wins) -> check `nav` targets with the same realpath-before-file-test rule, relative links, published-page metadata, the trio's marker state, and the audience invariant -> return one typed report. If the deadline expires, the parent terminates the worker and returns a constant-size degraded `audit_timeout` report without any repository-derived I/O.

**State read:** `mkdocs.yml`, `catalog-info.yaml`, `docs/**`, and a git baseline for the audience invariant, read through `index_state_store._run_git` / `_batch_git_blobs` (the sanctioned wrapper; a bare `git show` conflated a missing object with a real error and was removed for it).

**State written:** none. The audit gates nothing: findings are data, and the states where it could not compute an answer are named degrade tokens rather than silence.

**External-path boundary:** it is read-only. Realpath classification may perform metadata lookup on an escaping target; after classification, the audit refuses before `is_file()`, open, or content read on that external target.

### Path 4: Framework Packaging

1. Operator runs `python3 .wavefoundry/framework/scripts/build_pack.py --version MAJOR.MINOR.PATCH` (from repo root)
2. Script derives the current lifecycle build suffix and validates manifest `framework_revision` against the packaged revision
3. Stamps `.wavefoundry/framework/VERSION` to `MAJOR.MINOR.PATCH+<build>`
4. Zips the canonical framework **source** tree into `wavefoundry-MAJOR.MINOR.PATCH.<build>.zip` under `~/.wavefoundry/dist/` by default — no framework index is built or shipped (wave 1p4ww removed the separate framework index; framework seeds now fold into the project docs index at setup/upgrade)

**State read:** `.wavefoundry/framework/` tree, output directory listing
**State written:** `.wavefoundry/framework/VERSION`, zip archive in the dist directory (or caller-supplied output dir)
**Note:** zip file is gitignored; do not commit it

### Path 5: Semantic Index Build

1. Operator runs `python3 .wavefoundry/framework/scripts/setup_index.py [--root .] [--full]`, the shared Stop worker runs `indexer.py --content all` for pending edits or proven stale Codex inputs, or a qualifying MCP mutation requests a detached background docs refresh
   The worker claims pending edits by renaming the marker to `stop-refresh.inflight` under the refresh lock. A later Stop retries an abandoned claim. Success removes only the claim, leaving newer edits pending.
2. `setup_index.py` verifies required packages are available in the active Python runtime and prints isolated tool-venv setup commands when missing
3. `setup_index.py` prewarms the embedding model cache, then verifies the same model in offline-only mode so later `docs_search` calls do not need network access
4. Default `setup_index.py` invokes a single `indexer.py --content all` subprocess (after dependency checks and model prewarm) so docs and code share one coordinated synchronous build; setup passes no `--project-include-prefix`, and the indexer reads `docs/workflow-config.json` itself, as every launcher does (change `2038p`), so setup and incremental builds compute the same per-layer corpus; `--background-code` builds docs first and detaches code, while `--background-docs` builds code first and detaches docs
5. `walk_repo()` yields all non-excluded files (respects `.gitignore`, `.aiignore`, binary exclusions)
6. `chunker.py` dispatches each file: Python → AST-based; Markdown → header-split; others → line-window
7. Chunks classified as `code`, `doc`, or `seed` based on kind and path
8. Independent docs and code selectors both name `Snowflake/snowflake-arctic-embed-s`; equal IDs reuse one embedder instance (FP16 GPU / INT8 CPU, batch 32), both layers run in the foreground by default, and the code pass skips framework internal tests plus non-source/test/generated files unless `--include-tests` or `--include-generated` is passed. These models ship as model set 3 (the same weights as set 2); at upgrade cleanup, retired model-cache components are removed only after the freshly loaded cleanup process reads the semantic authority in `index.sqlite`, a one-way inspection boundary per `layering-rules.md`
9. Project code indexing excludes `.wavefoundry/framework/` by default; repos can explicitly opt in additional excluded paths with `docs/workflow-config.json` -> `indexing.project_include_prefixes` (`docs` and `code` lists, read by the indexer itself through the single stdlib reader `workflow_include_prefixes.py` on every build; no launcher forwards them, and `indexer.py --project-include-prefix` is an override for manual and test use only)
10. Project index written to `.wavefoundry/index/index.sqlite`: canonical docs/code chunks, float32 vectors, external-content FTS, indexing state, graph nodes and edge evidence, per-file graph extraction and merge state, communities and analysis, and the codebase-map receipt all share one local file, published in ONE transaction (wave 1xny6). Only memory keeps a separate store; framework seeds still fold into the docs layer.
11. Subsequent runs detect changes per semantic layer using file hashes and layer eligibility. Changed files are re-chunked; matching public IDs and chunk hashes reuse their vectors. Embeddings are prepared outside the shared writer transaction. The indexer validates source/configuration/model/chunker and attempt identities, then commits related chunk/vector/FTS/registry/digest/file/layer mutations together. Empty-layer updates remove their prior rows without erasing the other layer.
12. **Build epoch:** the existing FULL-durable `building` fence precedes mutation, and attempt-ID compare-and-set finalization advances the generation only after all mandatory residents reconcile. Readers validate the complete token before and after retrieval; a true no-op leaves the generation unchanged. Semantic and graph participants publish through the same SQLite transaction; the completion compare-and-set remains a separate control transaction.
13. Canonical row triggers maintain external FTS postings. Derived FTS/registry repair preserves text and vectors, and integrity checks test postings as well as canonical payloads. Freshness/attribution still use the batched git pass and skip unchanged inputs. Routine store maintenance uses passive checkpointing and bounded incremental reclamation, with no full VACUUM or forced WAL truncation after normal builds.
14. The secrets scan consults the per-file scan cache (content hash + rules fingerprint) on the index database: matching files are skipped, scanned files' rows are upserted in one transaction; any cache problem fails toward a full scan (wave 1rsh9 / 1rsha)
15. **Orphan-store reconciliation (wave 1u8o2):** every incremental build plans a read-only store-minus-authority pass over the stores that previously lacked one (the graph `files` manifest plus the `file_freshness` and `secret_scan_cache` sidecars), against the same registry/walk authority the canonical-row reap uses. Per candidate path, one `stat` classifies: absent removes, present-but-out-of-scope removes for freshness and graph (parity with the canonical eligibility reap) but is preserved for the secret-scan cache (its candidate set is all tracked files, wider than the index corpus by design), and unreadable always preserves. A mass-removal circuit breaker (over half the store's rows AND at least the floor count) defers a store's reconciliation loudly instead of cascading a transiently invisible subtree into wholesale retirement. Execution happens inside the build epoch at the existing reap seam on both the zero-change idle pass (previously the only pass that never touched these stores, so orphans survived it forever) and the ordinary build path; graph retirement routes through the normal merge (`retire_orphaned_graph_paths` delegating to `update_graph_index` with an empty changed set) so rows, edges, payload, and clusters stay consistent, and a removal-only pass opens and finalizes an epoch (the generation advance publishes the removals). **Eligibility reap absence guards (wave 1x54z):** the canonical eligibility reap that runs beside this reconciliation at both seams applies the same policy to its own stranded candidates, and the two now share one input. Upstream of both, `walk_repo` collects the directories `os.walk` could not scan through `onerror` instead of dropping them silently (printed to stderr with the root named as such, exposed to the build through `unreadable_dirs`); since wave `1zime` it also classifies each listed entry that survives the path and name filters (hard-coded excludes, ignore files) with one `os.stat` (following symlinks) instead of `Path.is_file`, which re-raised a denied stat on Python 3.13 and earlier and aborted the whole walk: an error `pathlib` reads as absence (`ENOENT`, `ENOTDIR`, `EBADF`, `ELOOP`; Windows error 21, 123, 1921) still means "not a file", while any other `OSError` (a `.env` symlink into a directory without search permission, a denied ACL) reports the file through `unreadable_files` and one stderr line. The build passes the union of unreadable directories and files to every existing `unreadable_dirs` consumer, where a file matches by exact path. Change detection treats every previously indexed path that is, or sits under, such an entry as unchanged rather than removed (the bookkeeping entry is carried forward and the path is withheld from the removal set), because three consumers delete on the removal set ahead of the reap: the incremental canonical chunk/vector write, the layer-hash commit, and the secrets ledger. The graph merge derives its own removal set from the walk, so it receives the same directories and counts their known paths as current (neither pruned nor re-extracted, and the merge's impacted-docs rescan skips a shadowed doc whose cached mentions intersect a changed symbol, keeping its stored artifact until the doc is next re-scanned, because touching it under a real permission outage raises), at the ordinary merge and at the orphan retirement; without that the subtree left the graph on any build-path run during the outage and, because recovery is a stat-cache hit, never came back (found in delivery review). The reap then classifies each stranded candidate through the same stat seam as the reconciliation, and the reconciliation's plan receives the walk's report too: absent and present-but-out-of-scope reap as before, unreadable preserves the rows and, because layer state is cleaned only for what was reaped, the layer hashes; a candidate under a reported directory is unreadable without a stat (a directory with search-but-no-read permission fails `scandir` while `stat` on its children still succeeds, so the walk report is the correctness path there, not a shortcut). The mass-removal breaker counts only the absent candidates, in distinct paths per table with the same constants: a present path is a stat-confirmed scope departure and reaps whatever its number, while an absent set of at least the floor and more than the fraction defers loudly, and the build result carries `stranded_reap_deferred` (per-table would-reap and table paths) and `stranded_reap_preserved` (per-table counts) at both seams so a build that keeps unconfirmed rows says so in the `build_index` result, not only on stderr. That result is the Python return value: the registered `index_build` tool spawns the build detached and returns a spawn acknowledgement, so since wave `1x6ti` (`1x551`) the build persists both summaries epoch-free in the index database's `meta` table (one `reap_state` record stamped with the store's published generation and a timestamp, written at every summary-carrying return of the build, removed when neither applies and on a full rebuild, skipped on a dry run, and never failing the build: a store error goes to the store log and the result still carries the summaries), and `index_build_status` and `index_health` read it through one shared reader (`reap_state_for_index`) as a `reap` block in every status state, with `index_health` raising `stranded_reap_deferred` and `stranded_reap_preserved` per non-empty map; under an MCP-driven or hook-driven build both states are therefore visible through the registered tools, not only in the build log and the index-state log. A deferred table's absent rows stay searchable until newly indexed files dilute the fraction under the breaker or an operator rebuilds once the volume is readable again (`index_build(content='all', mode='rebuild')`; a rebuild during the outage rebuilds from the current corpus, drops the subtree, and re-embeds it on recovery), the accepted posture recorded in change `1u8o3`. While a directory is unreadable its subtree is served as of the last readable build; a file modified or deleted inside it is reconciled on the first readable build, and nothing else re-embeds. Boundary: at the build-path seam the incremental write deletes the removal set before the reap runs, so a first-time mass absence with no walk error (an unmounted volume on its first build) is removed there and never reaches the breaker; the breaker protects rows whose bookkeeping an earlier build already dropped, at either seam. The explicit `files=` seam never walks; its separate selection-preservation contract below keeps unlisted paths out of removal and reconciliation authority. Its removal validation classifies each requested file through the same stat seam and absence set as `walk_repo` (wave 1zrak): a requested file whose stat fails with any other `OSError` joins the unreadable set, so its pending removal raises `SourceChanged` ("became unreadable") instead of reading as deleted

   **Idle planning and dry runs (wave `1x5tq`):** the zero-change path also checks for retained unresolved document links into current graph paths and incompatible graph builder state through a read-only SQLite preflight. Needed graph recovery runs under the existing build lock and idle epoch, reuses the preflight merge-state snapshot, and refreshes walk bookkeeping. Its merge also retires graph orphans; the sidecar reconciliation does not repeat that merge. A genuine no-op advances no generation. `build_index(dry_run=True)` bypasses the build lock, so it returns after read-only planning and before drift clearing, lost-layer hash resets, epoch creation, reaping, healing, orphan reconciliation, or graph repair. Its Python result contains `dry_run`, `pending_maintenance` flags (`drift_clear`, `stranded_reap`, `chunk_heal`, `dirty_epoch`, `orphan_reconcile`, `graph_recovery`), pending path counts for reaping/orphans, and the drift probe result; the CLI prints the pending reasons. A pending condition sets `up_to_date` false. These preview fields are Python/CLI output, not a claim about the detached MCP build acknowledgement. Read-only SQLite may update transient WAL/SHM reader-lock bookkeeping; it does not change persisted chunk, vector or index-state rows.

**State read:** entire repository tree (excluding index, binaries, ignores); git history (one batched `git log` per build for freshness)
**State written:** `.wavefoundry/index/` (gitignored), including `index.sqlite`
**Triggered by:** manual run, Stop worker (coalesced edits or stale Codex inputs), or qualifying MCP mutation tools after successful docs writes

The programmatic `build_index(files=...)` seam is a partial update. It retains
unselected canonical chunks, vectors, FTS, graph extraction state and layer
bookkeeping, including unselected paths that are now absent from disk. An
explicitly selected missing path retires only that path; an empty selection
does not change membership. `files=None` remains the authoritative full walk.
Targeted calls refuse `full=True`, pending storage rebuilds and incompatible
whole-index identities or corpus policy before reset or initialization; recovery
is a complete walk. An existing index without a current corpus-policy receipt
also needs that walk before targeted updates; a genuinely empty index can be
seeded from a selection. Targeted calls do not establish currency for content
they did not inspect. Whole-corpus freshness, drift and optional scan-cache
maintenance wait for the next complete walk so they cannot rewrite unselected
state during a partial update.

Every build-owned state-store connection closes on success, failure or
cancellation, including idle reconciliation. Publication still rolls back on
failure; keeping an exception traceback alive cannot retain the writer handle.

### Path 6: MCP Tool Calls

1. MCP client (Claude Code, Cursor, etc.) sends tool request via stdio to `server.py`
2. **Discovery tool** (`wf_help`): returns a structured catalogue of core verbs, compatibility tools, workflows, recommended chains, and exact next-call usage hints
3. **Search tools** (`docs_search`, `code_search`, `seed_get`): load the single project index from `.wavefoundry/index/` (framework seeds fold into the project `docs` table at setup/upgrade); `docs_search` embeds queries in offline-only mode. **Degradation (wave 1seav):** with a PUBLISHED index (captured complete 1sed7 epoch) but an unavailable semantic model, both search tools serve BM25 results from the FTS5 layer with filters preserved (`search_mode: lexical_fallback`); with no published index, `docs_search` serves the live-filesystem walk (`live_fallback` — its only reachable state) and `code_search` refuses (`index_not_ready`). Every response carries `search_mode` + always-present `fallback_reason` (`null` healthy; `query_failed` = infrastructure failure, typed distinctly from zero hits). `code_ask` freshness (wave 1sbxq) is the cached three-state verdict (per-layer hashes + stat-fast-path + chunker check; TTL + build-generation invalidation) — never a per-query corpus walk
4. **Anchor tool** (`wf_map`): resolves `doc:` / `code:` / `seed:` addresses against the repo root (shared containment rules with future file-navigation tools) and returns trust metadata plus excerpts
5. **Inspection tools** (`wf_current_wave`, `wf_list_waves`, `wf_list_plans`, `wf_get_spec`, `wf_get_prompt`): read the waves and plans roots (`docs/waves/` and `docs/plans/` as shipped; the roots are the module constants `record_paths.WAVES_ROOT` and `PLANS_ROOT`, edited by a downstream fork at merge time and read from no configuration at runtime, so the server, docs-lint, the gardener, the indexer, memory backfill, and the dashboard all see one layout, wave 1y0gz; wave folders are found by the single discovery walk `record_paths.discover_wave_dirs`, flat as shipped or bounded-depth when the `NESTED` constant is true, with `MAX_DEPTH` counting the wave folder's own depth so 1 means direct children, wave 1y043) and `docs/prompts/` via regex parsing and return structured data plus recovery hints (with per-process caching for wave/plan lists and prompt resolution keyed by prompt file mtimes); `wf_current_wave` returns all non-closed waves as `data.waves[]` (ordered active → planned → paused, with per-entry `next_action` — `implement_wave` / `prepare_wave` / `resume_wave` / `close_wave`) and runs advisory drift detection against the active wave only. Its context-efficiency view distinguishes the durable SQLite authority, the last published checkpoint, current process focus, producer-scoped general attribution, pending projection, and explicit store/accounting-gap health. `wf_get_spec(wave_id=...)` supports bulk mode returning all admitted changes for a wave in one call; `docs_search` responses include a `mode` field (`"semantic"` or `"lexical"`) for fallback transparency
For paused waves, lifecycle discovery and the dashboard derive the next action from the admitted records and their current delivery evidence. The label **Awaiting closure** releases no authority. An operator-authorized close acts on the named wave under lifecycle serialization and preserves shared session state when another wave is open.

5b. **Session handoff tools** (`wf_get_handoff`, `wf_set_handoff`): read and write `docs/agents/session-handoff.md` for cross-session state continuity; `wf_set_handoff` triggers a background docs-index refresh after successful writes
6. **Code navigation tools — exact layer** (`code_list_files`, `code_read`, `code_keyword`): walk repo files using indexer's ignore/exclusion rules, perform substring search or ranged file reads; all paths validated against repo root to prevent traversal; return deterministic path/line/snippet results
6b. **Code navigation tools — symbol layer** (`code_definition`, `code_references`): Python AST definitions plus tree-sitter-backed Java/C#/JS/TS navigation, with structural/text fallback for other supported non-Python languages and broad keyword fallback when unmatched. `code_references` surfaces a constant's readers in a distinct graph-sourced `reads` bucket (wave 1p4ls), not merged into callers
6c. **Cited-answer retrieval** (`code_ask`): default agent mode returns the semantic `docs`/`code` `citations` PLUS a dedicated **`graph_related` section** (wave 1p4hu): the query's resolved symbol(s) → 1-hop graph neighbors **grouped by relationship** (`callers`/`readers`/`importers`/`related`), with **seed + direction by intent** — "what calls/reads/uses X" expands the named symbol's edges INTO it (callers / readers via the 1p4ls `reads` edge / importers), while "how does X work" expands the named symbol + top semantic hits both directions (its mechanism). Citations stay purely semantic; a structural match that is also a citation is flagged `also_cited` (excerpt dropped, never sent twice). Generic-word seeds, test-file, and module nodes are suppressed. Bounded, relationship-labeled; absent when no graph/symbol resolves. Consumes the existing graph (no builder bump)
7. **Spec creators** generate a change ID and scaffold a plan in `docs/plans/`. **Document publication** uses the separate page and index flow in Path 1.
8. **Lifecycle mutation tools** (`wf_add_spec`, `wf_remove_spec`, `wf_prepare_wave`): update the wave record and keep admitted specs in the wave folder; add-change relocates immediately and inserts the new `Spec ID:` block inside the wave's `## Specs` section (tail-append, preserving admission order), remove-change moves active docs back to `docs/plans/`, and prepare validates or repairs placement drift; `wf_prepare_wave` owns the single pre-code critique and decouples readiness from activation (wave 1p45l): `mode='ready'` records full readiness and leaves the wave `planned` (readied) with no guard, while `mode='create'` runs the single-OPEN guard and flips `planned→active`. `wf_implement_wave` consumes current typed readiness approval on declared waves while legacy waves retain their structured prose verdict gate. The single-OPEN invariant (≤1 wave `active`/`implementing`) is enforced at the activation transitions — `wf_implement_wave`, `wf_reopen_wave`, and `wf_prepare_wave(create)` — via the `another_wave_active` diagnostic (recovery: pause the open wave, or ready the target with `mode='ready'`), not at readiness; successful write paths request a detached background docs-index refresh so non-hook clients do not depend on editor hooks for search freshness. In `ready` and `create`, Prepare also inserts a missing blank line before each heading in the wave record and its admitted specs (`markdown_layout.ensure_blank_line_before_headings`), after gardening and before lint, so the review-policy receipt is computed from the repaired text; a closed or completed record is left alone (change `22y1k`).
8a. **Grouped wave creation** (`wf_create_wave(..., parent=...)`, wave 1zlu1): under the nested record layout, a wave can be created inside an existing grouping folder of the waves root. The parent is validated before the lifecycle id is minted (relative, no `..` or dot component, no symlink, inside the waves root, not inside a wave folder, within the discovery depth, existing), re-checked under the publication lock together with a scan for the same id prefix at another live or archived path, and the wave folder is created with one non-recursive `mkdir`. `wf_list_waves` reports each wave's derived `parent`.
8b. **Per-change close** (`wf_close_spec`, wave 1zlu1): a second change-status writer beside the wave-level lifecycle tools. Inside an OPEN wave it gates one admitted change (closable status read from the docs-lint constants, both files agreeing, the close-wave checkbox collector filtered to the change, every wave-record `Depends On:` target done), writes `complete` to the spec header and the wave-record block (with the previous-status field in the wave record only, so the review-policy digest does not move), and moves each other change whose wave-record `Depends On:` names it, and whose dependencies are now all done, from `planned`/`blocked` to `ready`. It runs under the lifecycle mutation lock and, on `create`, the project publication lock; docs-lint scoped to the written documents runs before and after the write in process, and a failure the write introduced restores every written file. No review evidence or ledger event is written. Before planning any write it resolves review authority through `resolve_review_authority`, the reader Review and wave close use (change `230k6`): a typed record whose ledger is missing or invalid refuses with `review_ledger_unreadable`, and the pending security candidates come from `lifecycle_gates.security_candidate_diagnostics`, so the three surfaces name the same findings with the same text. Only `unsettled_security_candidate` from that source refuses; the source's advisories (selected by the `advisory` flag: a waived candidate, a pre-rule head, a finding shown unreachable with an unverified factor) are carried on a successful `dry_run` or `create` response and never on a refusal (change `23z8z`). A legacy prose record has no ledger and skips the check.
9. **Review and closure tools** (`wf_review_wave`, `wf_review_event`, `wf_close_wave`, `wf_pause_wave`): prepare/review/close resolve the fixed sibling `docs/waves/<wave>/events.jsonl` — the sole machine authority for review evidence — parse its canonical bytes, and validate record relationships through `review_evidence.py`. Declared waves with an empty required-lane roster receive an explicit non-blocking advisory at review and close; populated rosters remain enforced. There is deliberately no receipt ledger, count/hash proof, checkpoint record, or hash chain: a same-log checksum cannot prove its own tail was not deleted, so a restored complete older-but-valid ledger is not locally detectable. A surviving non-empty ledger without a readable declared (or legacy inline-marker) `wave.md` is a detected state: the docs-lint orphan-ledger check (wave 1to78) enumerates every direct wave-folder child directory holding a non-empty ledger, regardless of name shape, catching declaration-line removal, `wave.md` deletion or rename, and wave-directory renames; the undetected boundary narrows to whole-ledger rollback, empty-ledger declaration removal, and co-deletion of ledger plus declaration (an undeclared wave without a surviving non-empty ledger reads as prose-only legacy); Git or backups are the optional historical authority when rollback investigation matters. The typed evidence tool accepts explicit reviewer judgments, derives only mechanical fields, serializes the complete transaction under `project_state_publication_lock`, atomically replaces the event ledger as the authority commit point, and regenerates the non-authoritative Markdown current-head projection. When cycle-2 reverification completes after cycle 1, that same identified transaction derives and appends the mandatory convergence checkpoint, including a frozen boundary from the post-reverification current synthesis heads; there is no separate caller-authored checkpoint operation. Failures after event commit report projection-stale state and converge on identical replay without another append. Its lane-scoped chronology invalidates only approvals affected by a synthesis (with full/council and final-operator scopes preserved). `wf_review_wave` runs lint and validates the declared ledger read-only; it requests no background index refresh. For an operator-selected small change, the first observed expansion records its reason and requires re-Prepare. Other reviews preserve the escalation marker and policy receipt. Telemetry can independently refresh the Context Efficiency section. The telemetry event follows the same write-through accounting contract as other eligible lifecycle handlers. Close runs its existing garden/lint gates first. A wave carrying the source declaration fails closed, without invoking Git, when its ledger is missing, unreadable, noncanonical, schema-invalid, or relationship-invalid; removing or downgrading the declaration is prohibited as an agent obligation, with only the still-present downgraded form locally rejected. Write paths index only `wave.md`; every canonical wave-folder `events.jsonl` is excluded from semantic retrieval by that fixed role alone, while unrelated lifecycle-shaped files remain eligible. `wf_pause_wave` transitions the target wave from `active` to `paused` (idempotent on paused, advisory on other states), so the paused wave frees the single-OPEN slot; duplicate refreshes are throttled with repo-local runtime state. Close applies the same heading repair to the wave record text after inserting the Wave Summary and projecting review status, immediately before writing it; a retry on an already closed record does not (change `22y1k`).
10. **Explicit index maintenance tools** (`index_health`, `index_build`): `index_health` reports stale/missing layer status without touching the hot search path; `index_build` runs `setup_index.py` (project `content=all`, docs+code) or `indexer.py` (project `content=docs|code`) synchronously for deterministic index builds (`mode='update'` vs `mode='rebuild'`), returns structured statistics, and invalidates the in-process loaded index state afterward
11. **Operations tools** (`wf_validate_docs`, `wf_garden_docs`, `wf_sync_surfaces`): invoke `docs_lint.py`, `docs_gardener.py`, `render_platform_surfaces.py` as subprocesses and return structured pass/fail. Once prompt and role sources exist, `wf_sync_surfaces(mode='run')` fills renderer-owned upgrade-policy regions along with agent/platform surfaces; empty markers alone are incomplete. Its permission-rendering switch remains off. A partially authored install row 2.9 resumes by inventorying actual prompt files and the manifest against the conditional catalog, rendering, then auditing before marking complete. `wf_techdocs_baseline` is the one in-process exception (it calls `render_agent_surfaces.render_techdocs_baseline` directly, Path 3a, and is a registered `fail_fast` publisher). The read-tier `wf_techdocs_audit` calls `techdocs_audit_lib.run_techdocs_audit`, which isolates the raw audit behind a ten-second worker deadline and constructs expiry reports without repository I/O; it takes no lock, registers no publisher and writes nothing (Path 3b).

### Path 6 install audit

Audit reads the log and lints the rendered files. Only the installer advances 2.9 after checking authored prompts and the manifest. At 2.13.6 audit checks Investigator files and recorded evidence of routing and checked citations. It never renders a repair or runs the question.

1. The registered `wf_audit_install` handler runs asynchronously inside the existing telemetry and setup middleware. At dispatch, the server starts a monotonic clock and supervises a worker so other tools can respond. The work budget is the effective full lint timeout plus 60 seconds, with up to 10 additional seconds for cleanup. Lint starts its own timer at lint entry. Neither progress nor lock waits reset the budget.
2. The worker acquires the audit lock for the canonical project root and runs the synchronous audit. Two servers targeting that root contend for the same lock. Other roots proceed independently. The worker checks for a changed log before returning a result. The installer still owns log updates.
3. The server records each applicable stage in order in `.wavefoundry/cache/install-audit/<slot>.json` and forwards it as an MCP progress message when the caller supplies a token. The sequence is `dispatch` → `handler` → `log_read` → `log_parse` → `lint` → `classification` → `artifacts` → `baseline` → `response`. Early verdicts skip unused stages. The bounded set of files holds call IDs, time bounds and stage timings. Neither progress nor the trace includes log contents, paths, secrets or raw payloads.
4. The child waits for one byte on a private pipe before it can perform audit work. The supervisor grants permission only after it owns the process handle. Cancellation during launch closes the pipe so the child exits even if the launcher has yet to return. On timeout or cancellation the supervisor stops its worker and owned children and discards late results. A terminal failure or cancellation replaces `response` in the trace. Follow the [MCP tool contract](contracts/mcp-tool-surface.md) for retry guidance. A client timeout alone cannot establish that the worker stopped.

### Path 6 work area: disposable lifecycle work

Successful mutating Create/Prepare/Implement/Reopen operations establish `.wavefoundry/work/<resolved-prefix>/` lazily with repository/wave/generation ownership. Current-wave, Prepare, Implement and Review responses expose the path and availability; reads and dry-runs never create it. Coordinators give cooperating agents the same reported path, adding optional `receipts/`, `reviews/`, `tests/` and `scratch/` children only as needed. Unavailability is an advisory, and host permissions still apply.

The area survives planned, ready, active and paused states. Before final evidence, unique long-term proof is promoted into maintained records or fixtures. After successful authorized whole-wave close commits, cleanup checks ownership and parent/directory identity under lifecycle coordination and removes only that owned area. A cleanup failure reports remaining work without undoing closure; an authorized repeated close may retry. Reopening creates a fresh generation protected from stale cleanup. Failed/dry-run/single-change close and unsupported safe deletion preserve files. Historical wave records are not cleanup targets. The managed ignore and runtime exclusions keep scratch out of indexing and source observation; the pack and framework receipt hash already traverse only `.wavefoundry/framework/`.

Native Windows supports cleanup when the `ctypes` API and ABI checks pass at startup and each operation verifies its handles. If the backend is unavailable, close preserves work, preview issues no token and apply refuses with `safe_work_io_unsupported`. On native Windows, creation, inspection and reopen generation rotation use verified handles. Close checks the owner and generation before removal. If final directory removal fails after owner deletion, close restores the owner or reports restoration failure. Dry run warns with `work_folder_will_be_removed` when the folder contains more than its owner and cleanup is supported. Receipt snapshots still require POSIX descriptor operations. Native Windows uses full review when snapshots are unavailable.

Closure and retained work are separate outcomes: the record closes first and close reports any work left behind. Three readers report the work root from one read-only inventory and one classifier in `wave_work` that imports no server code: close (its own folder as `work_retained`; other leftover keys as `work_leftovers_present` from the immediate children only; plain files and links directly in the work root as `work_root_loose_files`; citations of its own folder as `work_path_cited`), `wf_audit` (`data.work_root` with sizes, bounded at 10,000 entries, and the same `work_root_loose_files`) and the upgrade report, which runs the inventory in its separate reporting worker and lists leftovers in the summary. The classifier walks the live and archive record roots of the vocabulary profile once, so renamed roots classify the same way for every reader. A leftover is a folder of a closed, completed, archived or not-found record. None of these readers writes, follows a link or reparse point, or crosses a device; `index_health` and the dashboard do not run the inventory. A partial deletion reports `partially_removed` with the removed count, failing entry, operation, `failed_errno` and numeric `failed_winerror` when available. Close writes no note into the closed record; the folder itself is the durable state. Close also reports the extra files in the closing record's own folder (`record_extras_present`: everything other than the record, its ledger and its admitted specs, with sizes and exact-path citation state from those texts) on every response once the record is found, blocked or not; the walk follows no link, reads no extra's content and never changes the close result.

Explicit cleanup (`wf_cleanup_work`, change `23q0s`) is the one operator-directed way to remove such a folder, and it sits beside automatic close cleanup without changing it. It takes one exact work key, previews by default and removes only on `apply` with a confirmation token from the preview. The token binds the repository root, the key, directory identity (device and inode on POSIX, volume serial and file ID on Windows), the owner hash or absence and the record state from the same classifier; it does not bind contents. Apply runs under the lifecycle mutation lock and the project publication lock, rechecks the state inside them, accepts only closed, completed, archived or not-found records, and needs no owner. Before each deletion it checks the parent chain, directory identity, volume and owner fingerprint. Explicit cleanup never writes or restores the owner. A sharing violation stops removal without retry. Resolve the cause and preview again.

### Path 6 review aids: receipt snapshots and cumulative re-review

The shared receipt-publication boundary may attach optional section fingerprints and capture immutable exact admitted-document text under the owned work area's `receipts/`. A criterion deferral publishes no receipt: its mark and canonical `*Status: ...*` note are outside the digest (change `23q1h`). Optional metadata reuses canonical normalization without changing receipt identity or approval authority. Snapshot reads verify receipt/document binding, canonical digest and exact bytes; failed publication cannot validate an orphan, and a missing historical baseline is never recreated from current text.

Guided readiness actions compare each stale lane against the receipt it last approved, supplying prior approval/evidence, cumulative section attribution and a bounded normalized diff when verified snapshots exist, plus full amended-plan access and dependency context. New lanes take initial review. The raw snapshot remains available for inspection when retained. Legacy/missing/corrupt/cleaned or incompatible aids, stale current inputs and truncation are explicit limitations with normal full-review fallback. Reads create no snapshots. Ledger authority, supersession, lane selection, invalidation and deferral rules remain unchanged; these disposable review aids cannot establish readiness coverage.

### Path 6a: Context-Efficiency Capture and Projection

1. `_CONTEXT_RETRIEVAL_TOOLS` defines the retrieval/navigation tools that attach `context_avoided` after producing their complete core response: `code_ask`, `code_search`, `code_lexical`, `docs_search`, `code_keyword`, `code_pattern`, `code_constants`, `code_read`, `code_outline`, `code_definition`, `code_references`, `code_callhierarchy`, `code_impact`, `code_dependencies`, `code_callgraph`, `code_graph_path`, `code_graph_community`, `code_commit_provenance`, `code_hover`, and `code_risk_score`.
2. Each event canonically estimates the request and complete response as `ceil(UTF-8 bytes / 4)`. Contained content-returning paths and the documented structural path fields provide eligible source-text candidates. Retrieval and first-party tool credits share `measure_source_proofs`: known binary/runtime paths (index, memory and telemetry stores, SQLite sidecars and legacy vector-store artifacts) are rejected, then other files receive a bounded 4096-byte UTF-8/NUL prefix check that handles multibyte characters split at the boundary. This conservative heuristic rejects recognizable renamed binaries, not every possible binary payload with a text-looking prefix. Metadata-only or uncertain eligibility earns no credit; debits and the retrieval result are preserved. No telemetry-only whole-file reads, cache, schema or dependency changes are needed. Paths and versions become opaque IDs before persistence. SQLite credits a source version once per wave phase across content and structural retrieval; a changed version or new phase may be credited again.
3. The lifecycle tools in `_LIFECYCLE_CONTEXT_STAGES` record request/response debits whenever their handler is reached — the create/prepare/implement/review/close set plus the tracking tools `wf_mark_ac` and `wf_mark_task`, which are attributed to the implement stage. A newly completed create, prepare, implement, full review, or close milestone may also credit exactly one contained project-local shortcut prompt. Dry runs, refusals, lifecycle no-ops, and incomplete reviews retain their debits but receive no prompt credit.
4. `ImplHandler` retains a random producer identity, a lazily acquired crash-released OS lease, and current focus in memory. Every eligible event writes through atomically to `.wavefoundry/logs/context-efficiency.sqlite`; event IDs and phase/source/version uniqueness are enforced across processes. Successful create/prepare transfers its own general rows and atomically claims only persisted peer identities whose lease is provably unheld; live or ambiguous peers remain isolated.
5. The per-stage ledger is closed: content source credit + structural source credit + workflow prompt credit + derived artifact credit − request debit − response debit. Saved output and avoided tool loops enter only as the conservative residual from a pre-registered, quality-equivalent paired evaluation (at least five completed pairs, assisted quality componentwise no worse, minimum residual across qualifying pairs). The display can include that residual; `matched_pair_residual` and `paired_evaluation_count` retain its separate evidence. The source component uses whole eligible file sizes, not measured model usage savings: partial results do not prove full-file reads avoided, and phase/version credits do not prove repeated avoided reads.
6. Lifecycle projection boundaries re-read durable state under the project-global `wave.md` lock and atomically replace only the marker-owned block. MCP reload and framework upgrade first project every pending wave generation. Claude and Codex launch the root-bound projector immediately at `Stop`. The MCP monitor separately calls it after a generation-stable quiet period (120 seconds by default, configurable at `context_efficiency.projection.quiet_period_seconds`, clamped 90–600). Automatic callers fail fast on lock contention and cannot flush telemetry, transfer general rows, mutate focus/stage, seal, or compact. A generation compare-and-set is the exact covered-row cutoff: an older projection cannot mark newer events published. Close additionally seals that generation, then transactionally replaces payload rows with the cumulative checkpoint floor plus compact event-ID replay tombstones. Reads combine the floor with later raw rows after reopen; a failed post-publication compaction stays pending and retries.
7. Runtime parsing and docs lint share one strict validator for marker uniqueness, schema, and canonical rendering. New human tables show stage, tool calls, and **Estimated context avoided**, with the whole-file baseline explained nearby; the dashboard displays that wave Markdown. Detailed ledger components remain machine-readable. Exact legacy wording and persisted `estimated_tokens_saved` keys remain accepted with numeric/state consistency checks; no historical correction or closed-wave rewrite is introduced. Legacy `wavefoundry:` markers migrate when touched.
8. The store carries a random instance ID. Loss or replacement freezes active history as `credit_history_unavailable`; a closed validator-valid checkpoint may restore its sealed compact floor because no uncovered mutation is possible. This is the first shipped schema and has no versioned pre-release compatibility layer.
9. Busy or locked event commits retain their existing 10-second retry and one-event spool fallback under `.wavefoundry/logs/context-efficiency-spool/`; replay runs before lifecycle transfer and on projection-monitor ticks. General-row `flush` separately uses `FLUSH_RETRYABLE_EXCEPTIONS` and `_is_retryable_flush_error` for permission, sharing and busy/locked lease or store failures, with one absolute budget across lease and SQL attempts and no retry sleep while holding the telemetry lock. Exhaustion returns `success=False`, `persistence="deferred"` and no touched waves: general rows stay available for exactly-once retry, no gap marker is written, and upgrade/reload report healthy pending accounting rather than claiming projection. Default new-event acquisition/commit/spool behavior and best-effort orphan probes remain unchanged. A proved committed transfer returns success and touched waves even if later cleanup raises; it is never retried. Non-retryable transfer failures, unspoolable or unreadable events and instrumentation failure with no event still write `.wavefoundry/logs/context-efficiency.gap`, suppressing positive publication. Close with an unreplayed relevant event still marks `accounting_gap`. The marker preserves the first recorded cause; empty or unreadable markers report distinct diagnostics without inventing a cause. Only failure to persist both an event and poison changes the public call to `telemetry_persistence_failed`. `wf clear-accounting-gap` marks every unsealed or not-closed wave `accounting_gap` while removing the store-wide barrier; only later-created waves report healthy totals.
10. Fresh install, package install, public render, and upgrade deliver the implementation, scorer/schema, six missing-only lifecycle prompt baselines from packaged install templates (including `memory-review`), and `.wavefoundry/logs/` ignore rule without eagerly creating telemetry state or bulk-rewriting historical wave artifacts. Upgrade preserves local prose edits. It may replace a registered lifecycle prompt that still matches the previous shipped baseline.
11. Exact-match memory-advisory events use a distinct
    `exploration_credit_event` table in the same SQLite authority. The event key
    is phase/context idempotent and all memories from one source wave share a
    receiving-phase budget. Lifecycle/reload/upgrade projection writes a separate
    `## Estimated Exploration Avoided` block; these counterfactual estimates are
    never added to the Context Efficiency total.

**State read:** current request/response, current/captured file-size and same-version metadata, bounded source prefixes for eligibility, six project-local lifecycle prompts, strict marker-owned checkpoint, and the SQLite authority when present; health is `absent | healthy | accounting_gap | failed`
Automatic CE projection also acquires the shared index source-mutation guard
nonblocking before the nonblocking project publication lock. The builder holds that
guard across source reads and at most one coherent retry. A pending generation is
not marked projected on contention. The missing-codebase-map resource takes the same
guard around generation, while explicit lifecycle and map mutations retain their
operator-driven behavior. Persistent lock-file presence alone never blocks work.

**State written:** write-through opaque event/source/evaluation accounting, producer lease files, sealed checkpoint floors and compact replay tombstones, plus separately labeled memory-advisory estimates in `.wavefoundry/logs/`; durable gap poison on failed transactions; marker-owned Context Efficiency and Estimated Exploration Avoided `wave.md` projections at lifecycle/reload/upgrade barriers and accounting-neutral turn-end/quiet-period opportunities. Monitor observations remain bounded process memory only.
**Failure semantics:** ordinary measurement uncertainty undercounts; a durable accounting gap suppresses the headline; only the inability to persist both an event and the poison barrier fails the public tool call

### Selected-root recovery advice

Index health routes setup-specific remedies through `setup_commands.setup_recovery` with the index's selected root. Responses carry display text, argv and shell dialect; rootless storage/process errors ask the caller to select a repository. Non-setup index updates, restart guidance and owned upgrade recovery retain their separate actions. A Git operation triggers a read-only readiness check, not automatic setup. Ordinary application changes affect index freshness; setup follows the existing assessment of relevant framework/environment inputs, including the documented same-VERSION source-change limitation.

### Upgrade scanner and skill reports

An older installing process can retain setup imports across extraction. The incoming extension refreshes the cached setup definitions when the new retry helper is missing. If storage conversion is pending and the process has a stale index runtime, the extension uses the normal retained storage restart before converting data. The continuation checks the same archive and project again. The role migration itself requires no separate command.

Supported updated upgrade preview/apply runners validate project rules against incoming framework rules before publication. The bounded offline check rejects unsupported fields or syntax with safe identifiers and a migration remedy, preserving installed and project bytes. Retained paths recheck where publication could occur. This does not retrofit an older runner or silently translate project expressions. Migration and external-scanner guidance ship in the framework README; canonical rule and asset provenance stays in `scan/NOTICE.md`.

The renderer emits `partial_skill_delivery` and typed `skill_collisions` in its manifest. Surface sync adds advisory `skill_collision` diagnostics, and upgrade persists the report under its owned checkpoint before rendering output is discarded. Summary/cleanup and MCP retain the partial flag even when collision detail is truncated. Missing older reports remain unknown; a subsequent clean render clears partial delivery. A collision withholds only that name and does not prevent unrelated skill delivery.

### Upgrade prompt registrations

Run `wf render-surfaces` if lint reports legacy `public_prompts[].path` in `docs/prompts/prompt-surface-manifest.json`, even if you already renamed the files. Upgrade runs the same renderer. It checks both registration lists and all public prompt and agent body moves before it writes baselines. Compatible entries become one `public_prompt_surface[].doc` list. The profile supplies the new primary shortcut and the previous project phrase remains available as an alias.

If the renderer reports a conflict, compare the named rows or files, save both originals and reconcile the differences before retrying. The renderer accepts identical copies and resumes partially completed moves. Check links to moved files yourself, then resume the upgrade so its docs gate checks the repaired project.

### Upgrade lifecycle baseline drift

The incoming extension compares registered lifecycle prompts and the plan template with the previous and incoming install templates before extraction. It normalizes generated dates and line endings, recognizes the previous shipped labels, and masks complete renderer-owned regions only at registered paths. Dry runs report the planned actions. A real upgrade stores its findings in the existing checkpoint, including a SHA-256 digest of each matching local copy outside those regions.

The extracted Phase 1 renderer checks the digest again, refuses linked destinations and replaces an unedited copy before docs validation and indexing. It retains the verification date and regenerates the owned regions. Before writing, it records a digest of the intended file bytes. If checkpoint publication is interrupted, a retry recognizes those exact bytes and finishes the render while preserving later local edits. The summary and cleanup read the `replaced` paths from the checkpoint. The merge action names the incoming template for an edited copy. An unavailable comparison or a later edit preserves the project file. Ordinary setup still materializes missing copies. The new runner's dry run saves the extension preview in `.wavefoundry/logs/upgrade-extension-module.preview.log`.

### Upgrade rerun and cleanup outcomes

Retained recovery is evaluated before ordinary build comparison. Selecting the
installed full VERSION refuses before adoption; equal semantic versions with
different build suffixes remain eligible. Equality does not prove terminal health
and no terminal receipt is created. Explicit index repair stays independent;
storage rebuild requires an applicable pending legacy conversion. After successful publication the CLI launches the installed cleanup runner in a
fresh process. The MCP primary and retained continuations keep separate cleanup.
Failed publication returns nonzero. The incoming
extension observes an older parent's index result; memory inventory grants no
publication authority.

Retired graph ownership is captured in the existing storage receipt before the
rebuild. Cleanup revalidates publication and stopped hosts, then validates the
entire graph directory before deleting regular files through its descriptor with
identity checks. Missing ownership, replaced/new/unowned entries or unsupported
safe deletion retain the directory and cleanup state. Retry reuses the original
identities. Classification preserves the whole directory before deletion; concurrent
mutation after the first unlink can leave partial progress. Deletion is not atomic.
Unchanged renderer output remains byte-stable across dates; existing
gardener behavior still records actual changed documents.

### Upgrade journal hook selection and migration (wave 206is)

1. Upgrade apply reaches the existing `upgrade_extensions.pre_docs_gate` journal boundary after extraction. It reads the incoming declaration's trigger statically before selecting executable code. Missing module/constant means `legacy_cutover`; exactly one direct plain or annotated module-level literal string assignment may select `legacy_cutover` or `journals_present`. Empty, non-string or unsupported literals, nonliteral expressions, conditional and duplicate bindings refuse before declaration execution or dependent migration. Unreadable/refused or unparseable source is unknown: later upgrades skip with a path-free uncertainty diagnostic and no declaration execution, while the original pre-1.15 validated apply-time load/refusal remains.
2. `legacy_cutover` selects the existing pre-1.15 behavior, including its hook when no journal source exists; later upgrades import no declaration or hook. `journals_present` selects the hook on any from-version only when bounded metadata checks find direct regular singly linked `*.md` journals in contained `docs/agents/journals/`, excluding `README.md`. Missing, empty, README-only, nested-only, symlink and hardlink sources select no hook on any version. Presence neither reads journal content nor uses migration preview's `left` list; no recursion or configurable source root is introduced.
3. On a selected apply path, a journal-only incoming import context spans declaration validation, exact helper-file loading and hook call. The extracted scripts directory precedes old paths even when it was already on `sys.path`. Incoming top-level module/package names and descendant module keys shadow cached old modules, so an older runner resolves declaration-time and call-time dependencies from the pack. The context restores previous `sys.modules` identities and `sys.path`, and removes newly introduced matching modules, in `finally` on success and failure; the generic `_scripts_on_sys_path` context is unchanged.
4. The hook runs at most once per invocation, with the repository root. Opted-in retries require idempotent hook code; no exactly-once-across-crashes guarantee is made. A hook failure skips dependent migration and emits a diagnostic naming only the hook and exception class. Hook-owned partial effects are not rolled back. The built-in journal migration remains independently gated to upgrades from before 1.15.0, even after a successful later-version hook.
5. Public `migrate_journals(root, apply=False, zip_path=None)` and upgrade dry-run `post_extract` read policy and templates statically and execute no declaration, hook or distribution helper; trusted shipped read-only helpers may supply bounded reads. A supplied pack owns preview policy, otherwise the target declaration does. Preview's four mechanical report lists remain, plus `hook_preview` with policy/status, current qualifying-journal presence, `hook_executed: false`, `invocation: "upgrade_apply_only"` and optional path-free invalid/unknown detail. Presence is an observation, not a promise of apply eligibility. Public `apply=True` still runs only the mechanical migration, never the hook. The Migrate journals prompt never calls it.

**State read:** incoming declaration source and selected trusted apply code, bounded journal-directory metadata, journal content for the mechanical migration or its preview, and any hook-owned reads on selected apply paths.
**State written:** selected hook-owned effects and, only under the existing cutover, mechanical migration outputs; previews write none. Temporary matching module/path state is restored.
**Declaration boundary:** journal policy stays outside MCP `declared()` activation; the pure journal validator preserves its third positional `helper_modules` argument and accepts trigger as a keyword. See the repository contract `docs/architecture/contracts/mcp-tool-surface.md`, Declared journal migration, and canonical seed `210-migrate-journals.prompt.md` for the decision table and report shape.

### Upgrade council-role link reconciliation (wave 204mp)

`render_agent_surfaces.migrate_role_and_lifecycle_documents` preflights the controlled role and lifecycle-guide renames, then combines their confirmed pairs in one bounded no-follow current-doc walk per operation. No confirmed pair means no traversal. Limits are 50,000 metadata entries (including directories and non-Markdown names), 20,000 documents, 8 MiB per document and 256 MiB total document bytes. History and record roots are pruned; linked directories are never descended. An unrelated unreadable, refused, oversized or undecodable document is preserved and reported with retry guidance while readable independent edits continue. Aggregate limits refuse the whole plan before its writes/moves. Successful document reads charge actual bytes, including decode failures. A failed contained read conservatively charges its attempted cap plus the one excess-detection byte, since consumed bytes were not returned; this can refuse earlier than actual consumption. A crossing refusal stops further reads, so scan IO is bounded by the aggregate budget plus at most one crossing sentinel byte. Supported inline/reference destinations retain labels, fragments, query suffixes, titles, line endings and file modes; code, images and history remain unchanged.

Each role move and subsequent link edit is a separate publication. Lifecycle link edits happen at old paths before moving those sources; a failed edit retains legacy sources, and the eventual move reads their current bytes and mode. New-only roles require existing Role metadata/native pointers. A new-only role or wrapper that cannot be inspected, safely read or decoded is preserved, reported and excluded from confirmed pairs in both role-only and combined preview/apply. It grants no link-rewrite authority; unrelated confirmed work may continue. Old-source conflicts and read refusals remain blocking. New-only lifecycle-overview requires exactly one balanced registered review-policy region with the current normalized carrier body. Unmarked delivery-workflow and malformed/mismatching regions grant no automatic retrospective repair authority; skipped docs may need manual link repair after the source is gone. Unsupported destinations remain unchanged and diagnostic-only. This is retryable partial progress, not a multi-file transaction or content authentication.

`upgrade_extensions` uses the same incoming dry-plan in its existing pre-extraction hook and dry-run preview. Predictable source/target conflicts and aggregate refusals stop before framework extraction. Rendering replans fresh afterward, once per operation; no plan is cached across phases and no additional upgrade phase, whole-repository pass or permanent report is added. Ordinary modern role metadata may confirm a new-only pair, so zero traversal is promised only when no pair confirms. Incoming preview validates raw portable Python names and aliases before normalization/read, preflights at most 2,000 members, 8 MiB per member and 64 MiB total, then bounds actual decompressed reads. Its temporary scripts tree and isolated `-B` child write no target file; normal surface rendering keeps the docs gate and managed-region ownership.

### Path 6b: MCP Resource and Resource-Template Reads

1. MCP client requests a **resource** or **resource template** URI via the MCP resources protocol
2. **Stable resources** (`wavefoundry://overview`, `wavefoundry://prompts`, `wavefoundry://architecture/current-state`, `wavefoundry://wave/current`, `wavefoundry://session-handoff`, `wavefoundry://agents`, `wavefoundry://index/status`, `wavefoundry://graph/status`, `wavefoundry://graph/communities`, `wavefoundry://waves`): read the corresponding file(s) or index artifacts and return raw markdown text; missing files return a structured `# Not Found` markdown message
3. **Resource templates** (`wavefoundry://spec/{spec_id}` and its compatible `wavefoundry://change/{change_id}` URI, `wavefoundry://wave/{wave_id}`, `wavefoundry://prompt/{slug}`, `wavefoundry://seed/{slug}`, `wavefoundry://architecture/{slug}`): parameterized reads of the matching doc in `docs/` or `.wavefoundry/framework/seeds/`; matched by name prefix; unknown identifiers return `# Not Found`; ambiguous change/wave IDs return markdown candidate lists instead of silently choosing one match or reporting not-found
4. Resource reads are read-only by default: no writes, side effects, or background refresh requests. The one conditional exception is a missing `wavefoundry://codebase-map`: its fail-safe fallback may write `docs/references/codebase-map.md`, the codebase-map receipt row in `index.sqlite`, and the marker-bounded modules block in `docs/repo-index.md`. Reading an existing map writes nothing and performs no general freshness check. Use tools when a structured response envelope (`diagnostics`, `next_tools`, `usage`) is needed.

**State read:** `docs/`, `.wavefoundry/framework/seeds/`; on the missing-map fallback, repository source/area topology, published graph and community rows when present, per-area `AGENTS.md` files, the codebase-map receipt, and the marker-bounded modules block in `docs/repo-index.md`
**State written:** none when the map exists; on the missing-map fallback, `docs/references/codebase-map.md`, the codebase-map receipt row in `index.sqlite` (written LAST, after both the markdown output and the repo-index marker block, and busy-tolerant — a contended write advances nothing and retries next run), and the marker-bounded modules block in `docs/repo-index.md`
**Transport:** stdio (FastMCP MCP resources protocol)

**State read (Path 6):** `.wavefoundry/index/`, `.wavefoundry/logs/context-efficiency.sqlite` when present, `docs/waves/`, `docs/plans/`, `docs/prompts/`, `docs/agents/session-handoff.md`
**State written (Path 6):** the missing-only Backstage/TechDocs trio (`wf_techdocs_baseline(mode='run')`, Path 3a); process-local context-efficiency focus; write-through `.wavefoundry/logs/context-efficiency.sqlite` accounting and optional gap poison; `docs/plans/`, `docs/waves/` (per-wave `events.jsonl` authority and marker-owned projections, including the context-efficiency projection), `docs/agents/session-handoff.md` (handoff tools), `docs/` metadata (garden tool), and the ignored host-local publication lock `.wavefoundry/locks/review-evidence-adoptions.lock` (`project_state_publication_lock`; adoption-shaped basename kept as a stable compatibility ABI)
**Transport:** stdio (FastMCP)

### Explain during review

The coordinator reports the final reviewed plan before the first implementation edit. On a combined request, the coordinator continues into implementation, then starts or resumes independent delivery review after verification. The implementation tool returns guidance at activation and resume. It cannot observe future checks or dispatch reviewers. An explicit handoff stops this progression. A blocked review identifies outstanding evidence and the next owner. The final walkthrough compares the reviewed result with the plan.

Prepare and optional Review plan use the shared Explain prompt to show the proposed path and the result that would refute it. Prepare collects the independent first prediction before the reviewer sees answer-bearing material. Review wave uses the delivery mode to trace actual behavior and cite executed evidence and limitations. Its report does not defer authorized continuation for an optional follow-up. Both phases can use a labeled diagram in terminal text. An optional standalone browser view presents the same cited facts, with no network or lifecycle action. Existing review tools and records retain authority.

### Path 7: Local Dashboard

1. Operator or agent runs `python3 .wavefoundry/framework/scripts/dashboard_server.py --root . [--open]`
2. Script reads `docs/workflow-config.json` `dashboard` settings to determine host, preferred port, fallback range, poll interval, and optional `include_dirs` for file-activity metrics
3. Script resolves the runtime port using a preference-then-fallback strategy across a configured range; reuses the recorded port from `.wavefoundry/locks/dashboard-server.lock` when available and free
4. Script holds `.wavefoundry/locks/dashboard-server.lock` for its lifetime and writes endpoint metadata into that same persistent inode (pid, host, port, url, started_at); launchers serialize the check/spawn/readiness handoff through `.wavefoundry/locks/dashboard-start.lock`
5. Browser loads `dashboard.html` (shell), `dashboard.css` (design system tokens + layout), `dashboard.js` (React application), and the pinned React, React DOM, and elkjs bundles vendored under `dashboard/vendor/`, all from the loopback server's own origin; no network access is needed and no build toolchain is required in target repos. The server answers only requests whose `Host` is a loopback name (`localhost`, `127.0.0.1`, `::1`, any port) or the explicitly bound host, sent as a single `Host` header with a path-only request target (421 otherwise); a wildcard bind records a `127.0.0.1` URL. Every response carries a same-origin Content-Security-Policy and `X-Content-Type-Options: nosniff` (wave `1zim2`).
6. Browser React app polls `/api/dashboard` on a graduated backoff schedule (2 → 5 → 8 → 13 → 21 → 30 s); resets to 2 s when the snapshot hash changes; UI state (selected agent, scroll) stays in browser memory
7. On each poll, `dashboard_lib.collect_dashboard_snapshot` assembles the snapshot from:
   - `docs/waves/` and `docs/plans/` — wave and change records (status, tasks, AC counts, progress logs, participants, review evidence)
   - `docs/agents/` tree including `personas/`, `specialists/`, `journals/` subdirectories — agent/persona metadata and section content for the detail dialog
   - `docs/agents/session-handoff.md` — active wave and recent progress context
   - `docs/prompts/prompt-surface-manifest.json` — public prompt count and framework revision
   - `docs/repo-profile.json` — project archetypes
   - `.wavefoundry/framework/VERSION` — framework version string
   - File-system mtime scan for `files_updated_today` and `files_updated_week` activity metrics

**State read:** `docs/workflow-config.json`, `docs/repo-profile.json`, `docs/waves/`, `docs/plans/`, `docs/prompts/prompt-surface-manifest.json`, `docs/agents/` tree, `.wavefoundry/framework/VERSION`, repo file mtimes
**State written:** `.wavefoundry/locks/dashboard-start.lock`, `.wavefoundry/locks/dashboard-server.lock`
**Transport:** localhost HTTP on loopback only; browser never speaks to MCP or git directly

Managed CLI and MCP launches carry exactly one resolved `--root` at the end of
the child argument list, so process discovery can identify repositories whose
paths contain spaces. A successful scan must verify repository ownership before
stop signals a process; ambiguous command lines do not grant permission to kill.
Restart starts a replacement only after stop confirms termination or confirms
that no server was running. Start reports success only for a verified serving
child, reaps an exited child and reports a still-starting child as pending.
If another verified server wins startup, its actual PID and URL are returned as
already running rather than claiming that a new server was started.

### Path 7a: MCP Startup Dependency Install (wave 1zfd9)

1. `server.py`'s executable entry assesses setup before activation (`_assess_startup`).
2. `_startup_install_gate` asks `setup_readiness.startup_install_specs` for the specs startup may install: non-empty only when startup is blocked, `dependencies_missing` lists them, and no excluded reason is present. `--dry-run` skips this.
3. If every spec is in `setup_requirements.STARTUP_DEFERRABLE_IMPORTS`, the gate marks `process_info` as waiting for the install, records a `startup_install_running` reason, and startup continues; after `build_server`, a daemon thread runs the install, reassesses, clears the `process_info` wait and publishes the new assessment to the handler.
4. Otherwise the gate prints one stderr line, installs before `server_impl` is imported, reassesses once, and startup exits with the `wf setup` guidance if still blocked.
5. Both paths call `setup_index.install_requirement_specs`: uv only, from the tool-environment directory, under the shared install lock, with the recheck under the lock, and all output on stderr. `wf_server_info` reads the runner's record (`startup_install`) through a provider that survives `wf_reload_mcp`.
6. Selected-uv guard (change `230k7`): once the lock is held and the recheck still lists a package, the installer runs the exact command it is about to use with `--version` (`_uv_command_version`, bounded by `UV_VERSION_PROBE_TIMEOUT_SECONDS`). A version below `UV_TLS_ADVISORY_FIXED_IN`, or one that cannot be read (non-zero exit, unparseable output, timeout, or a command that cannot start), returns status `uv_refused` with a `uv_refusal` detail (`reason`, `uv`, `version`, `required`, `ownership`, `remedy`) and installs nothing; no other installer is tried and uv is not upgraded. A startup with nothing left to install never probes. The foreground path prints the refusal on stderr and adds a `startup_install_uv_refused` reason to the assessment it exits with; the background path publishes the same reason with the reassessment. Both replace the recommended action with the root's `wf setup --root <root> --upgrade-uv`, and both keep the refusal in the `startup_install` record.

### Path 8: Hook- and MCP-Owned Incremental Index Refresh

1. Post-edit hooks and explicit MCP lifecycle/index tools request incremental refreshes.
2. `indexer.py` serializes each build with the resource-scoped `.wavefoundry/index/index-build.lock`; the lock remains co-located because deleting/rebuilding the index is its lifecycle boundary.
3. The dashboard only reads bounded build summaries and index row counts. It never starts an indexer or owns index freshness policy.
4. Dashboard snapshots observe external build-state changes on later reads and expose the resulting status without becoming an indexing writer.

**State read:** repository inputs, `.wavefoundry/index/index.sqlite`
**State written:** `.wavefoundry/index/` by hooks/MCP/indexer only; none by the dashboard
**Transport:** local hook or MCP request; indexer subprocesses use the configured project Python


### Path 8a: Rust Call Provenance and Graph Publication (wave 206og)

Rust extraction reads the grammar's implementing-type and optional-trait fields
separately. Trait methods have identities such as
`src/profile.rs::<Profile as FromStr>.from_str`, while receiver inference uses
`Profile`, including for `Self`. Supported macro token-tree calls retain their
original UTF-8 byte spans; synthetic parse offsets never become repository
locations. Simple loops over explicit array element types use lexical facts
within their own bodies. Unknown shadows and unsupported iterables block an
outer inference rather than borrowing a same-name project method.

Each call occurrence resolves before edge union. The producer preserves its
source file, byte span and one-based byte columns in `call_sites`; an unknown
witness cannot borrow another occurrence's target or precision. Existing edge
keys and confidence remain unchanged, and the JSON attributes hold the sorted,
deduplicated occurrence list. SQLite publication and content fingerprints include
these facts, so an edit that only moves a call still changes the graph content.

Graph builder 54 retires the prior per-file extraction cache and published graph
representation. Ordinary builds re-extract unchanged files at this boundary;
query-triggered rebuilding follows the coordinated build path. Required rebuild
failure remains not-ready. Generation-bound query pins retain their original
nodes and spans while a later build publishes a replacement. MCP projection
copies occurrence data and derives the optional legacy `line` from the first
proven occurrence; it does not scan source for a matching method label. An edge
without supported provenance has an empty occurrence list and no precise line.

## State Ownership

| State | Owner | Read By | Written By |
|-------|-------|---------|-----------|
| `docs/workflow-config.json` | Engineering | lifecycle_id.py, docs_lint.py | Wave Framework init/upgrade |
| `docs/prompts/prompt-surface-manifest.json` | Engineering | docs_lint.py | seed-100 / upgrade |
| `.wavefoundry/framework/VERSION` | build_pack.py | docs_lint.py | build_pack.py |
| `.claude/settings.json` | Engineering | Claude Code | render_platform_surfaces.py (merge) |
| `.mcp.json` | Engineering | Claude Code and compatible clients | render_platform_surfaces.py |
| `.codex/config.toml` framework marker region | Engineering | Codex | render_platform_surfaces.py (merge; operator TOML outside the region is preserved) |
| `.junie/mcp/mcp.json` | Engineering | JetBrains Junie / AI Assistant MCP | render_platform_surfaces.py |
| `.wavefoundry/index/` derived retrieval content | indexer.py | server.py, index tools | indexer.py (incremental) |
| `.wavefoundry/index/scan/guard-skips.json` | scanner_skips.py | scanner/close completion and intentional-omission reporting | check_hardcoded_secrets, including direct/CLI/index scans and existing docs validation; short locked atomic publication |
| `.wavefoundry/index/index.sqlite` | index_state_store.py (wave 1rsh9); graph_store.py owns the graph/derived DDL (wave 1xny6) | server.py (read-only per-operation connections: FTS fusion, freshness primitive, health probe), scan_secrets.py / run_secrets_scan.py (scan cache) | indexer.py build passes, secrets-scan record, `index_optimize` maintenance |
| `.wavefoundry/locks/dashboard-server.lock` | dashboard_server.py | dashboard lifecycle and upgrade tools | dashboard_server.py; persistent lifetime lock plus in-place process metadata |
| Background refresh state `.wavefoundry/index/background-refresh.json` | MCP server runtime | server.py background refresh helper | MCP mutation/review tools that request detached docs-index refresh |
| Context-efficiency focus | One MCP `ImplHandler` process | that process's lifecycle attribution | lifecycle transitions only; no event totals live solely in memory |
| `.wavefoundry/logs/context-efficiency.sqlite` | MCP operational telemetry | eligible retrieval/lifecycle calls, exact-match memory-advisory estimates, paired-evaluation attachment, lifecycle/reload/upgrade projection, `wf_current_wave`, `wf_audit` | write-through opaque accounting plus separate origin-bounded exploration events; ignored and lazy |
| Wave records `docs/waves/<id>/wave.md` | wave-coordinator | wave inspection tools | wave lifecycle commands |
| Wave event ledger `docs/waves/<id>/events.jsonl` | wave-coordinator | prepare/review/close, dashboard/resources | `wf_create_wave` (empty), locked `wf_review_event`, `wf_prepare_wave` (the `review_policy_receipt`), and `wf_mark_ac(state='~')` on an acceptance criterion when the wave uses external review evidence and `wave_review` is configured — both receipt writers publish through the same publisher. `wf_mark_task` is receipt-neutral. Sole machine authority for review evidence |
| Publication lock `.wavefoundry/locks/review-evidence-adoptions.lock` | `project_state_publication_lock` (`review_evidence.py`) | every project-state publication writer | host-local, ignored, crash-safe coordination only; basename is a stable compatibility ABI |
| Specs `docs/plans/<id>.md` | Engineering | wf_get_spec | spec creators, operator, wf_remove_spec |
| ADRs, behavior contracts and their indexes | Document owner | Authors and readers | `wf_new_adr`, `wf_new_contract` for publication, author for revisions and CLI indexing |
| Specs `docs/waves/<wave-id>/<id>.md` | Active wave | wf_get_spec, wave lifecycle tools | wf_add_spec, wf_prepare_wave |
| Session handoff `docs/agents/session-handoff.md` | Active session | wf_get_handoff, MCP resource `wavefoundry://session-handoff` | wf_set_handoff |
| Backstage catalog descriptor `catalog-info.yaml` | Engineering (project-owned after creation) | Backstage catalog / TechDocs (external), `classify_techdocs_baseline` (stamp only), `wf_techdocs_audit` (read, Path 3b) | `wf techdocs-baseline` or `wf_techdocs_baseline(mode='run')` once, missing-only (Path 3a); never the render pass, setup, or upgrade |
| TechDocs configuration `mkdocs.yml` | Engineering (project-owned after creation) | MkDocs / TechDocs (external), `wf_techdocs_audit` (read, Path 3b), which is what now computes the publication boundary the workflow previously derived by hand, `classify_techdocs_baseline` | `wf techdocs-baseline` or `wf_techdocs_baseline(mode='run')` once, missing-only (Path 3a) |
| TechDocs landing page `docs/index.md` | Engineering (project-owned after creation) | docs_lint.py, MkDocs / TechDocs, `classify_techdocs_baseline`, `wf_techdocs_audit` (read, Path 3b) | `wf techdocs-baseline` or `wf_techdocs_baseline(mode='run')` once, missing-only (Path 3a); the Refresh TechDocs writer afterwards |

## Runtime Lock Convention

Dedicated project-runtime OS-lock carriers live under `.wavefoundry/locks/`:
the dashboard launch mutex and lifetime/metadata carrier, the project-state
publication lock, and context-efficiency producer leases under `locks/producers/`.
`runtime_lock.py` is the mechanical authority for lazy parent creation, binary
open, POSIX/Windows acquire and release, byte ranges, typed busy versus I/O
outcomes, held probing, handle closure, and in-place JSON metadata. Lock files
persist after release; pathname existence never proves a live holder.

Record-style locks (the lifecycle and index-build locks) are open file
description (OFD) locks on Linux and macOS with a 64-bit interpreter on x86_64
or arm64 (wave `1zxnz`), so an unrelated open and close of the lock file in the
holding process cannot release them. Elsewhere, or when the kernel or filesystem
rejects OFD as unsupported, they fall back to classic `lockf`, decided per
acquire; a busy OFD result is busy and never falls back. OFD and `lockf` locks
exclude each other, so older processes stay excluded during an upgrade. Each
lock records its `mechanism` (`ofd`, `lockf`, `flock` or `msvcrt`) and releases
with it. `runtime_lock.py` also owns the per-platform `struct flock` layout, and
holds the in-process hold registry; `wf_reload_mcp` reloads it in place, state
preserved, keeping the registry, its guard and its exception classes, before any
evicted module is re-imported.

Resource wrappers retain policy. Dashboard code owns check → launch-lock →
recheck → spawn → lifetime-lock ordering; review evidence owns same-thread
re-entrancy; context-efficiency owns producer abandonment and reap; the indexer
owns stale-owner, F_GETLK holder-PID, `ended_at`, and interrupted-build
interpretation. `.wavefoundry/index/index-build.lock` therefore remains
co-located with the nuke-and-rebuild index resource, while
`.wavefoundry/upgrade-in-progress.json` remains a root-level transaction/state
marker rather than an OS-lock carrier. SQLite locks intrinsic to their
resource files and the framework test-run lock are outside this path convention.

Upgrade performs a one-way cutover with no runtime fallback. Before extraction,
the new pack's upgrade extension records dashboard restart intent, stops the
installed dashboard, proves the old dashboard/publication/producer carriers are
not held, and deletes those old paths. The extracted runtime recognizes only
`.wavefoundry/locks/`. Cleanup restarts a previously running dashboard on its
prior port before removing the upgrade marker; restart failure retains the
marker and intent for recovery. Every creator provisions its own lock parent,
so fresh installs and upgraded projects do not require eager directory setup.

## Temporal Metadata and Agent Memory Flows (wave 1ro44)

### Historical memory adoption

Setup and upgrade synchronize one advisory inventory pass and report distinct closed waves without memory plus candidates awaiting validation. Reporting reads those rows without a second inventory walk; it has no fixed time or byte bound. Inventory or memory-state errors report unavailable by exception type and never pause installation or index publication. Run **Review memories** (`memory_backfill(mode="create")`, then `memory_validate`) when you choose to curate history; ordinary incremental indexing refreshes candidates and judgments.

The on-demand run states are `inventory_pending`, `awaiting_validation` and `indexed` (the retained physical terminal label). SQLite owns wave fingerprints, short random claims and source dispositions. Coverage queries all runs in place: a completed wave at its current fingerprint, including no-source completion, is not reclaimed. Pending sources use their newest run outcome and are deduplicated by source event. Candidate and validation writes request ordinary incremental refresh.

Supported old runners call a report-only compatibility layer. It preserves their names and summary keys, reports lifecycle runs terminal with zero drafted candidates, catches Exception at each advisory boundary, and never grants publication authority. A per-lifecycle sync result lets the incoming hook and old main share one inventory walk. Reports query its rows. Retired run labels are interpreted terminal without a bulk rewrite. No index-store import points back into memory backfill; ordinary epoch CAS retains owner-pid, value-bound publisher grant and checkpoint checks.

Before repair, `wf setup --check` assesses a bounded census of installed framework,
configuration, environment metadata, recovery ownership and index metadata. The
check path dispatches before tool-environment activation. A separate stdlib SQLite
child reads committed WAL-backed metadata without loading a second SQLite binding
into the MCP process. Results distinguish readiness, required action and uncertainty;
the advisory `.wavefoundry/index/setup-state.json` is written by successful ordinary
setup, by successful upgrade cleanup after a live `ready` assessment, and by MCP
startup when no readable stamp exists and startup assessed `ready`. Its comparison
uses only setup-relevant environment fields, so a checker launched differently from
setup does not report changed inputs, and a difference confined to framework source
hashes at an unchanged `VERSION` adds a limitation note. A version change alone
also adds a note when both versions are present and setup source hashes and
other inputs agree. A version change together with source drift still requests
setup. Live dependency, storage and recovery checks apply in every case.
The stamp grants no recovery or publication authority. MCP startup and the existing
monitor share the assessment, invalidate it for relevant changes, and coalesce
repeated stderr notices. Changed loaded assessment code requests a fresh host;
ordinary product-source edits do not request setup.

The dependency pass leaves model archives and cache files alone. The indexing
pass validates a supplied bundle and reuses verified model files. A denied
write can mean a sandbox restriction or ordinary filesystem permissions.
Setup identifies the operation and offers an approved retry or an external
terminal command. It keeps the original checkout and setup options, excluding
private flags added by internal passes. A busy lock calls for waiting.
For a blocked download, setup also identifies the matching offline ZIP.
Installing it still needs a writable destination.

Plain setup inspects local recovery ownership before configuration or surface writes.
Its storage coordinator reuses the migration receipt and shared lifecycle/publication
fence with explicit setup ownership and an installed-framework fingerprint. It never
selects archives or takes over pending upgrade ownership. Required host-stop commands
resume setup; synchronous all-layer publication and fresh-process verification precede
owned legacy cleanup. Missing/current stores retain normal creation/incremental paths.

If setup fails before storage preparation and the installed framework changes,
ordinary setup can start a fresh attempt over the completed store. Setup checks
the failed phase, repository, index and published database identities. Both
checkpoint references must name the completed receipt, and its canonical digest
must match the saved parent. Archive ownership, live staging, pending publication
or an unavailable owner lock prevents replacement. A completed receipt can keep
historical candidate metadata after verified cleanup.

Readiness, `wf setup --check` and the generated session notice share setup’s
read-only inspection. A refusal directs the operator to the owner or a maintainer
with `.wavefoundry/upgrade-in-progress.json` and
`.wavefoundry/index/sqlite-migration.json`. Setup alone repeats the proof under
the lifecycle mutation lock followed by the project publication lock. If the
observation still matches, one durable checkpoint replacement starts the attempt.
The completed receipt and database stay in place. An interruption leaves either
the failed checkpoint or a same-source attempt that ordinary setup can resume.
Incomplete migrations retain their source binding. Only the separate pre-staging
retirement path can relax it after the post-provisioning schema probe.

Setup and upgrade synchronize one advisory inventory and report its existing
rows without a second discovery walk. A new or changed closed wave contributes
to the manual worklist; it never reopens a lifecycle validation gate. Completed
current-fingerprint work and pending candidate sources are counted across runs.
Supported older runners receive terminal compatibility summaries while ordinary
owner/grant and epoch checks govern index publication. Inventory and memory-state
failures make the report unavailable without adding a memory-specific pause or
preventing normal recovery.
The new-code index/cleanup backstop still performs the one-way retired-sidecar
cleanup when required. Before the old runner reaches its docs gate, the newly extracted
`upgrade_extensions.pre_docs_gate` loads the newly installed upgrader by file
path under a unique module name and runs the same retired-sidecar cleanup.
Protocol-2 upgrade additionally migrates review policy and, when that migration
changes the policy, reprojects every non-closed declared wave behind a re-Prepare
marker; a no-op migration (byte-identical config, zero carrier edits) marks
nothing. Before the installing docs gate, the incoming extension runs a child process with the extracted renderer to refresh stale status blocks in non-closed declared waves. This step preserves the policy marker, ledger and closed records. The upgrade lock records that cleanup, so a resumed current runner does not
repeat it. This bridge deliberately executes new code rather than falling
back to the old in-memory implementation. A refused cleanup retains
`failed_phase=review_sidecar_cleanup` (stop every attached host, re-run the
upgrade); a docs-gate failure is recovered by `resume_after_gate`, which
refreshes the same blocks with the installed renderer, then reruns the docs gate and ordinary index publication. Every publication and cleanup entry point refuses until the matching recovery succeeds and clears the marker. The sidecar cleanup holds both shipped
publication-lock paths across the deletions; the v1.13 root-lock file is
released and then unlinked last, with the residual platform slivers bounded
by the restart instruction. That restart boundary is cutover-scoped: only a
cutover-active run (one that removed a sidecar or the stale root lock, or
upgraded from a version predating 1.15, unknown treated fail-safe as
pre-1.15) requires a full restart of every attached MCP/agent host before
lifecycle mutation resumes, and on such a run the upgrade suppresses its
automatic in-process reload (guaranteed only from newly loaded code onward:
a pre-1.15 host crossing the boundary may still fire its old unconditional
reload, which does not substitute for the full restart); non-cutover runs
keep the normal reload flow.

### Upgrade preflight and retained continuation

The ordinary runner checks retained checkpoint/storage authority before checkpoint
restoration, stale-state cleanup, log opening or ambient pack selection. A pending
run returns a read-only diagnostic and its canonical explicit continuation; it does
not resume implicitly. A verified original-pack storage restart remains an ordinary
invocation with `--pack` and `--confirm-hosts-stopped`. Supported explicit manifest
repair retries remain bound to the recorded target, original manifest and retained
pack; they do not turn a default call into automatic recovery. Unknown, unreadable
or inconsistent retained state refuses rather than selecting a newer archive. The MCP
handler maps the pending response separately from an index-guard
pause and does not reload the server on this path. Existing explicit phase gates
remain responsible for validation and publication. No new durable state is added.

`phase_dry_run` and ordinary apply share `_report_pending_upgrade`, backed by
the existing `_pending_upgrade` observer. Preview returns pending exit 5 or refusal
exit 3 before discovery or incoming hooks, including for dead-PID and setup-owned
checkpoints. It passes explicit pack/host-confirmation inputs through the existing
identity checks, then uses the verified explicit pack if ordinary preview is
permitted. No recovery phase executes under dry-run. Public MCP remains apply-only;
the internal preview handler translates exit 5 consistently and never reloads.
Ordinary incoming migration previews may write separately disclosed preview logs.

For pack-backed upgrades, incoming `upgrade_extensions.post_preflight` checks runner protocol first, then privately loads the standard-library-only `review_plan_prompt_check`. Its single exact LF/CRLF classifier is also used by the renderer. The checker ships an empty `EXTRA_REVIEW_PLAN_LEGACY_CONTRACT_PROFILES` source constant for explicit distribution wording alongside the built-in profiles; declarations are validated and recognition still requires exactly one matching profile and one occurrence of each old contract line. The privately loaded checker imports no project or extension configuration. As before, customized, conflicting, linked/reparse, nonregular or non-UTF-8 legacy review-plan prompts are refused before checkpoint publication, review-policy planning, extraction or wave marking. Installed preflight and dry-run use the same guarded checker; a missing or unloadable incoming checker warns and fails open. Early diagnostics, runtime locks and verified temporary staging are permitted footprints. The current runner's outer transaction releases on refusal and separately proven staging is cleaned. Rerunning avoids re-Prepare only when migrated policy is byte-identical, carriers are unchanged and the evaluator is current. The executed historical fixture covers the v1.15.4 loader/hook ABI; older-runner dry runs do not call that hook, and edits between preflight and rendering remain a TOCTOU limit.

A fresh packaged upgrade checks the unchanged target before extraction. The incoming hook runs the installed linter read-only, then checks Markdown using the scan function from the incoming pack. Only findings attributed to live documents refuse the upgrade. The dry-run hook also reports the verdict. The installed runner controls the final invitation and the seed diff files under `.wavefoundry/logs/`. The final docs gate still runs after extraction and preserves the lock on failure.

Index-guard handoff consumes persisted post-docs provenance and the installed restart helper. A proven post-docs or legacy continuation uses ordinary update-index; pre-docs/rebuild, unknown provenance, pending storage receipts and restart actions retain the full upgrade command. Index completion is proven by its recorded publication outcome, never by memory state.

A resumable pack-backed pause retains one byte-identical ignored archive at `.wavefoundry/cache/upgrade/index-guard-feature.zip`, binding root identity, token, target, locator, file identity and hash into the existing checkpoint. Fresh resume validates this binding before extension loading; it refuses discovery fallback, foreign files, links/reparse points, FIFOs, multilinks and changed files. Paused or failed obligations retain the archive. Successful cleanup proves fatal/storage/dashboard completion and persists terminal state before removing the owned archive, separately proven temporary pack and checkpoint. Fresh `--cleanup` handles terminal state before archive resolution. Deliberate archive absence is accepted only to finalize cleanup; either deletion failing returns nonzero and preserves retry without loading, rendering or reindexing. Tests execute retained argv in fresh processes with bounded fake child publication and the actual v1.15.4 incoming-hook/fatal-finalizer ABI; physical reboot and a complete historical installed process remain unqualified.

### Review history and current state

For declared waves, `events.jsonl` is the complete machine history and sole
authority. A serialized ledger-first write regenerates two bounded Markdown
views: Finding Synthesis and `wave:review-status`. The latter contains
the signoff, phase, current state, reason and next action. A specialist with a recorded readiness approval has a readiness row directly before its delivery row. On declared waves every lifecycle gate read of review-evidence
content (operator-signoff presence, per-lane and council signoff currency,
max severity) derives exclusively from the typed records through the single
authority facade `resolve_review_authority` in `review_evidence.py`; prose
signoff lines and standalone severity words are inert narrative in both
directions, and human prose outside the owned marker is preserved but is
never approval authority. Legacy waves without the source declaration keep
the prose mechanism, their only one, inside the facade's legacy branch.

**Operator finding waivers (change `257gl`).** Review derives a named choice in `operator_waiver_options` from the current synthesis and gives the coordinator its `expected_head_id`. On an ordinary waiver, the event writer checks that ID under the publication lock before appending. An identical committed request replays its original records. The new synthesis preserves the judgment and recheck scope, clears the required-lane hold, and links the waiver attribution to the same finding. Prepare can reuse a current readiness approval. Review and wave Close surface the risk, and affected delivery approvals record the risk and must follow the waiver in ledger order.

For an expressly owed delivery check, the waiver synthesis records `waiver_verify_at_delivery` and links to its predecessor. The reader uses that predecessor to recover the lanes still blocking at waiver time. Delivery Review offers a repair start for the same finding after `initial_delivery`. The gate follows the obligation through later finding heads until fresh independent reverification settles every owed lane, or until an operator waiver with `waiver_deferred_to` defers it to a named wave or spec (change `25h7t`). A deferral settles the obligation for this wave without a verification record, and Review and Close report it as operator-deferred. Upgrade keeps historical ledger records and receipts in place.

**Security reconsideration (change `230k6`).** `derive_disposition` keeps a real
finding `security_unsettled` while `unsettled_security_factors` names an
`unverified` gate factor: attacker reachability or authority delta under any
authority domain, and impact or containment when the domain is not `none`. A
finding shown unreachable is exempt and stays `dont_do_later`; when the same
factor rule (one implementation, shared with `unsettled_security_factors`) still
names an `unverified` factor on it, `security_candidate_state` reports it in the
`shown_unreachable` class and Review and both closes name it, with its promotion
trigger, as the advisory `security_candidate_shown_unreachable` (change
`23z8z`). Reconsidering it needs a `repair_start` whose judgment no longer
records it as shown unreachable. A
terminal real finding re-enters that state through the existing repair chain:
`wf_review_event` appends a `repair_start` in the next repair cycle whose
judgment leaves the factor in question `unverified`, the builder links the new
`pending` head to the terminal one with `supersedes_record_id`, and the
unchanged fresh, independent reverification or the operator close settles it.
Nothing earlier is rewritten. `build_compact_review_event` refuses the start on
a finding recorded as `not_issue`, the validator refuses a start whose judgment
derives a terminal disposition, and the served writer refuses any repair start
on a closed record with `wave_closed`. When the superseded head was an operator
close, `security_candidate_state` reports its `waiver_id` beside the new head
and Review and Close name it.

`wf_review_event(event="list")` adds `context_summary` for the complete ledger, including superseded retained-context history. Append validation rejects a fresh approval or reverification that reuses any earlier repair-start context; delivery advisory and both close audits apply the same predicate only to current authoritative rows, preserving valid replacement and receipt-rotation recovery. Existing own-chain diagnostics retain precedence. Context identities remain caller declarations, not authenticated identity.

On receipt rotation, the readiness resolver checks each required specialist and council approval against the new obligation. For a supported same-wave ordinary policy narrowing, it traces coverage through consecutive receipts back to the original independent approval. A break in coverage or later invalidation requires fresh review. Prepare and activation consume this ledger-derived result, which requires no replacement approval event. Delivery approvals are finding-scoped (subject to affected-finding repair chronology) and membership-scoped. A delivery approval is not current when the current receipt lists a change absent from the receipt in force when the approval was recorded, inferred from ledger order; any other rotation keeps it current, and a closed wave's status is never re-derived. A criterion deferral rotates no receipt and lapses no readiness approval (change `23q1h`). Instead a `council-delivery` or `operator-signoff` approval records, as the final line of its `limitations`, which criteria were deferred or carried a canonical status note and a short hash of each note, read by the same parser the digest normalizer uses; on a wave that is not closed, the shared Review and Close gate blocks with `delivery_approval_predates_deferral` when a criterion of a listed change was deferred, noted or had its note changed since, and that approval is recorded again with a fresh context. The status rows are not changed by this rule; Review and Close name the approval to record again. A record without the line carries no information and stays current. Admitting a change makes the receipt stale until re-Prepare, so between an admission and re-Prepare the status still shows the earlier delivery approvals as current while review and close are blocked as stale and new delivery approvals are refused; re-Prepare publishes the larger change set and the approvals then show as not current. Superseding receipts name changed documents when their predecessor carries optional `policy_inputs` metadata; historical receipts without it retain the explicit not-attributable explanation. This metadata does not change receipt identity.

### Dashboard document presentation

`/api/doc` returns raw Markdown unchanged. The shared `renderMarkdownish`
presentation path hides HTML control comments outside fences, joins soft
physical lines into Markdown paragraphs/list items, and constrains ordinary
prose to the dialog. Fenced code preserves literal marker text; intrinsically
wide code and tables scroll locally. Wave and specs have no
type-specific preprocessing. The other prose contexts—framework-process
details, wave-change descriptions, activity update/evidence, and agent
details—intentionally use the same renderer; an exact caller-census regression
forces review when a new consumer is added. The checked-in browser regression
loads the real renderer and stylesheet in exact-size desktop and mobile
iframes, then asserts document/dialog/body scroll bounds, prose and inline-code
containment, hidden comments, and table-local overflow.

**Build-time temporal passes** (optional residents at the semantic-build tail, inside the index-build lock,
after the mandatory residents and before epoch finalize — never fail a build):

1. `update_freshness_from_build` — one batched `git log --name-only` → per-file `last_modified`/`churn_score`
   (`file_freshness`) + windowed commit rows (`file_commits`); zero-change skip on a git-HEAD + path-set
   fingerprint; mtime fallback labeled `source='mtime'`.
2. `update_drift_from_build` — a second batched walk with subjects → landing-commit wave→files attribution
   (`wave_landing`/`wave_change_files`, tolerant subject patterns incl. "Close wave"-as-landing) and per-doc
   drift rows (`doc_drift`: content/verification-stamp anchor, explicit path refs validated against the indexed
   path set, historical class for `docs/waves/`). Skip fingerprint = HEAD + docs path set + verification-stamp
   digest, so an uncommitted stamp still recomputes anchors.

**Zero-git query guarantee:** all git subprocesses run on the build path only; the query path (search tools,
degraded FTS serving, freshness annotation, memory tools) reads SQLite exclusively — pinned by a test that
patches subprocess and asserts zero spawns.

**Query-time annotation:** search responses attach per-citation `freshness` via one batched read-only
state-store query (`freshness_for_paths`); the drift partition (default-off) and the `wf_audit` drift
worklist consume the same rows. See `search-architecture.md` → Temporal Decay.

**Agent memory flows:** `memory_add` validates (forbidden content refused pre-write by
reason) → resolves the new record's refs against the working tree and, for a supersession,
checks that an original target that still resolves is kept (change 249aq) → **fences the memory
seqlock** → writes the record markdown under `docs/agents/memory/` → **finalizes the seqlock** → triggers the
background index refresh (docs embedding + graph per-file delta).
`memory_search`/`memory_brief` read the record files directly (source of truth),
collect all surfaced file targets, and issue one batched
`file_commit_times` read. `memory_records` derives median target cadence and
clamped adaptive churn/time half-lives in memory (most conservative target;
fixed fallback for sparse/unreadable histories). The shared sort keeps exact
target, base confidence, status, and kind-family policy ahead of adaptive
freshness, optional semantic query rank, persisted-betweenness, and id.
`memory_brief` is queryless and consumes the same policy/freshness order. With
`targets` it returns only records that match a target, so an empty briefing is a
normal result (change 249aq).
It also exposes the fixed 50-record active-corpus budget and, only when that
budget is reached, read-only same-file `fragile_file` consolidation candidates;
it never archives, merges, or deletes memory automatically.
Missing index/graph/freshness state degrades deterministically without changing
those policy boundaries.
`memory_reconcile` transitions status in place or explicitly archives an
already-retired record. Archival holds the shared cross-process mutation lock
and memory fence, renames the retired body into the index-excluded
`docs/agents/memory/archive/`, atomically rewrites archive metadata there, and
atomically rebuilds the indexed compact register at
`docs/agents/memory-archive.md`.
Setup and upgrade run the same state-derived register rebuild only when the
retired generated `docs/agents/memory/pointers/` directory exists, then remove
those copies before index publication. Index walks exclude the legacy path
independently, and docs lint rejects any residue.
Every retry derives progress from those three filesystem states. Default record
reads, advisories, semantic indexing, and
graph extraction exclude archive bodies; targeted search may return the
register entry, while an explicit history/status query returns the body. Hot read tools
and lifecycle tools attach capped advisories from the same active record store.
The rename-before-rewrite crash state is represented as a pending archive:
unfiltered/history and source-disposition consumers retain the retired body,
default-status consumers do not, and docs lint blocks with the exact reconcile
retry rather than leaving recovery implicit.

`memory_consolidate(dry_run)` groups only same-kind records with identical
canonical targets and caps both returned groups and members per apply. A
reviewed create revalidates every source under the lock, creates the replacement
through the canonical forbidden-content seam, and archives the selected sources;
failure restores the source and register snapshot so the same dry-run remains a
valid retry. `memory_purge` accepts only individually reviewed retired records,
uses the MCP destructive boundary, and writes only the SHA-256 identity of any
evidence-derived source event to the repo-visible, non-indexed
`.wavefoundry/memory-purge-dispositions.json` before staging the body under the
index-excluded archive tree. Register publication precedes final deletion;
publication failure rolls the body back and post-staging interruption converges
on retry. That
authority survives index rebuild and repository transfer; malformed authority
fails proposal closed.

Evidence-derived supply adds a semantic checkpoint without adding another event
store: `memory_supply.draft_candidates` assigns each source a stable identity →
`memory_propose(create)` writes a repo-visible `candidate` with
`Validation: pending` (dry-run drafts carry each ref's resolution, and drafts with
forbidden content are withheld by reason) → the active agent follows the evidence
and current target → `memory_validate` checks content, then resolves the refs of the
record being admitted (the candidate's own for promote and retain, the rewrite's for
rewrite), then the rewrite anchor, and records promote/retain/reject/rewrite plus the
action delta and compact judgment. Rewrites create the corrected record and supersede
the generated candidate under the shared cross-process lock; multi-file crash
atomicity is not claimed and partial failures return explicit recovery.
Proposal scans every status by source identity, including archived bodies, so
rejected, superseded, and archived history suppress regeneration.
`wf_close_wave` blocks on missing or pending
eligible sources; a wave with no eligible source passes with no memory.
Deterministic Python owns extraction/linkage/mutation while the agent owns
semantic usefulness. Contradictions remain surfaced, never auto-resolved.

**`memory-state.sqlite` (advisory-cache invalidation seqlock).** A DEDICATED store in `.wavefoundry/index/`,
owned exclusively by the memory layer — never the canonical `index.sqlite`, so a memory write can never
`ensure_current`/reset freshness, FTS, or the build epoch. It holds three keys: a random `epoch` (minted once at
creation; a delete/recreate mints a new one, defeating an ABA where a rebuilt store returns to the same
generation), a monotonic `generation`, and a `memory_writers` table of **writer-owned fence tokens**. **Writers:**
the `memory_*` tools (`memory_fence` registers a unique token BEFORE the filesystem write; `memory_finalize`
removes ONLY that token and advances the generation AFTER) and the indexer (`memory_invalidate` runs early — right
after the changed/removed path sets are known, before any vector/FTS/freshness/drift work — when a memory record
changed on disk via a hook/raw edit). **Readers** (the hot-path advisory cache) key on
`(epoch, generation, dir_mtime)` and BYPASS caching whenever the store is unreadable or any *live* writer token
exists (`read_memory_state` synthesizes a `dirty` flag from the live-token count, so the reader key contract is
unchanged). **Writer-owned tokens (not a shared flag):** a single shared `dirty` flag let one writer's finalize
clear a concurrent writer's fence (A fence, B fence, A finalize → cleared while B still mutating). Each writer owns
its token and finalize deletes only its own, so B's fence survives A's finalize. A crashed writer's token is
bounded by a TTL (`_MEMORY_WRITER_TTL_SECONDS`, 300s): readers stop bypassing on tokens older than the TTL
(self-heal) and the rw paths lazily reap them. **Failure semantics:** if the fence cannot be registered the tool
REFUSES the mutation; if a finalize fails, the token remains so every process keeps bypassing (correctness over
warm-cache performance) until the next successful mutation or the TTL. The indexer's `memory_invalidate` returns
True ONLY when the generation DURABLY advances (the sole durable invalidation for a raw content edit, which leaves
`dir_mtime` unchanged); on failure it sets a best-effort short-lived fence token and returns False, and the
**build then FAILS before recording file metadata** (`_build_failed_result`) so the edited record's old file_meta
is preserved and the recovered retry re-detects the edit and advances the generation — a "clean" build can never
strand a warm reader on the pre-edit advisory. The store is derived/rebuildable — deleting it only forces cache
reloads.

**Git→non-git drift clearing (typed authority).** `update_drift_from_build` probes git authority through the typed
`_git_authority` (not the empty-string-conflating `_git_head`), returning `git` (work tree with a resolvable HEAD),
`confirmed_non_git`, or `probe_failed`. **Every git subprocess in the derivation chain — the authority probe, the
freshness history walk, the drift history walk, `git cat-file` blob reads, and the gardener classification — routes
through ONE sanitized wrapper (`_run_git`)** that forces a C locale and STRIPS every repository-LOCAL git env var.
The strip-set is the AUTHORITATIVE `git rev-parse --local-env-vars` census (git's own list — discovery/location
`GIT_DIR`/`GIT_WORK_TREE`/`GIT_COMMON_DIR`/…, object-graph *interpretation* `GIT_SHALLOW_FILE`/`GIT_GRAFT_FILE`/
`GIT_REPLACE_REF_BASE`/`GIT_NO_REPLACE_OBJECTS`, and config injection `GIT_CONFIG*`) unioned with a hardcoded
fallback superset, so a newer git that adds a local var is covered without a code change. **Protected GLOBAL/SYSTEM
config is passed through unchanged** — it is deliberately NOT neutralized, because git only accepts `safe.directory`
trust from protected scope, and discarding it would break ordinary shared/differently-owned checkouts (containers,
CI mounts, WSL, shared workspaces) with a "dubious ownership" failure. Instead, the one parser-critical setting —
rename detection — is pinned per-command with `--no-renames` on the freshness and history walks (command flags
outrank all config levels), so path attribution is deterministic regardless of the user's `diff.renames` without the
config sledgehammer. This closes three failure modes: an inherited `GIT_DIR=/missing` no longer makes a valid repo
report "not a git repository" (authority mis-read); an ambient `GIT_DIR` pointing at an unrelated DECOY repo can no
longer redirect the downstream history/freshness/blob reads to the decoy; and an ambient `GIT_SHALLOW_FILE`/
`GIT_GRAFT_FILE` can no longer silently truncate or reshape the derived history. A genuinely-untrusted repo (real
"dubious ownership") degrades gracefully — `rev-parse` fails → `probe_failed` → drift preserved / mtime freshness
fallback. A structural AST census test asserts no process-spawn (`subprocess.run`/`Popen`/aliases/variable-built
commands) exists outside `_run_git`. A `confirmed_non_git` result requires BOTH the POSITIVE "`not a git repository`"
fatal (matched under a forced C locale) AND the genuine ABSENCE of any `.git` marker at the root or an ancestor
(`_git_marker_present`): git prints the same message for an empty/corrupt `.git/`, a broken `.git` worktree pointer,
or an unreadable marker, and those are PRESENT-BUT-INVALID repos — not non-git trees — so a present marker forces
`probe_failed`. **Every other completed-but-failing invocation — dubious ownership, permission denied, bad config,
unexpected output — is also `probe_failed`, NOT confirmed non-git**, so none can authorize a destructive clear. A
FRESH non-git project has nothing to clear, but a git-built index copied into — or a repo that dropped its git
metadata under — a now-non-git root would otherwise keep serving stale git-derived `drifted: true` rows. So on a
CONFIRMED non-git transition the git-derived wave attribution + doc-drift rows + drift fingerprint are
transactionally CLEARED (`IndexStateStore.clear_attribution_and_drift`, idempotent). A `probe_failed` result
PRESERVES last-good drift and never clears (a transient timeout, dubious-ownership error, or corrupt `.git` must not
destructively wipe valid drift); an unborn-HEAD git repo is still git and is not cleared. The no-op build path
reconciles the same transition (`reconcile_non_git_drift`, gated on the cheap `has_drift_state` so a normal git repo
pays no git probe on a zero-change build). **A failed clear on a confirmed transition returns a structured FAILED
build (not `up_to_date` / not a finalized epoch) on BOTH paths** — the no-op path fails before the up_to_date
return, and the build-tail path fails on `drift_clear_failed` before finalizing the epoch — so the stale row is
never served behind a successful build, and the retry re-attempts the clear. Ordinary drift *computation* failures
(`drift_detect_failed`, `git_probe_failed`) stay OPTIONAL (the drift table is a ranking-decay resident, not a
readiness gate); only a `drift_clear_failed` on a confirmed transition escalates to a build failure.

## Small-change review flow

The admission tool captures the operator’s small-change selection and a Git baseline. Prepare computes the effective review policy. The independent reviewer inspects the declared behavior at readiness and the actual contents at delivery. Review and Close verify that the selection, scope and approval still apply. An expanded change follows ordinary review. Existing records use ordinary policy by default.

## Review-policy and upgrade authority (protocol 2)

Prepare and `_mark_change_item_response`'s `refresh_receipt` path publish the generated review roster and the append-only
`review_policy_receipt` in the existing wave ledger through the same publisher. The receipt binds policy,
admitted change content, project/requested lanes, primer depth, seats, and the
delivery-Council decision to its immediate parent, so A → B → A cannot revive
the first A approval. These normalizers are no longer only receipt hashing: `select_required_review_lanes`
canonicalizes each undeclared document before scoring it, and Prepare feeds the same
canonical texts to full-council trigger extraction and rotating-seat selection. Trigger
extraction evaluates `cross_platform_changed` per admitted text and unions the results,
so one spec's explicit `cross_platform_changed: false`, on a line of its own, rules out only its own bare
operating-system names; every other field matches the joined texts. Adding
or changing an exclusion therefore moves lane selection, the delivery-Council decision,
and the council seat, not just receipt identity. The `changes` payload is hashed sorted
by `change_id`, so reordering `## Specs` in a wave record is order-invariant.
Admitted-change hashing first stabilizes carriers that
carry no markdown meaning (a BOM, CRLF line endings, the trailing newline, and ALL
trailing whitespace on lines OUTSIDE a fence; trailing whitespace INSIDE a fence is
preserved, because there it can be the subject rather than the formatting),
then normalizes five narrow regions to stable sentinels: leading workflow-status
metadata, the canonical top-level gardener-owned `Last verified: YYYY-MM-DD`
value, the `## Progress Log` body, a `## Session Handoff` body that exactly
matches the shipped template sentence, and completion-tracking checkbox markers
in Acceptance Criteria and Tasks. An Acceptance Criteria `[~]` is deliberately
NOT normalized, because an intentional non-delivery changes the contract. Every
other byte remains significant. `REVIEW_POLICY_EVALUATOR_VERSION` makes that boundary
explicit, so a non-closed legacy receipt converges through one re-Prepare while
closed Markdown and ledgers remain immutable. Review and Close share the common
delivery evaluator; Close owns only the registered closure-only delta.

Record test observations, repair progress, evidence locations, retries and
completion notes in the canonical `## Progress Log`. For session continuity,
use the standalone `docs/agents/session-handoff.md`. Leave the spec's `## Session Handoff` unchanged
during routine updates. Editing that section can invalidate readiness approval.
Weighed plan choices and material decisions remain in `## Decision Log`,
which stays digested. Before or with narration, amend the owning digested section
for changes to scope, requirements, acceptance, task meaning, priority, review
targets or authority; narration links or summarizes that edit rather than replacing
it. Material receipt rotation and the existing re-Prepare/affected readiness
approval rules remain intentional. Unsupported or ambiguous Progress Log headings
may remain digested. Guidance and existing review enforce authoring discipline;
this correction does not automatically discover semantic amendments hidden only
in narration. Consumer upgrades refresh the existing managed implementation/review
regions without a new qualification pass, corpus census or historical rewrite.

Upgrade and lifecycle mutation share one strict OS-lock domain. Acquisition is
always lifecycle first and project publication second, with reverse release;
authority-bearing paths never yield unlocked. The durable upgrade JSON is a
recovery checkpoint, not mutual exclusion. Outside publishers fail fast while
it exists, including `memory_backfill` and `memory_validate`. Continuation reacquires both locks and repeats
the complete read-only preflight before publication.

Foreground upgrade children continuously drain stdout and stderr through `child_tee.run`. Generated contained child logs retain five run groups and at most 1 MiB of UTF-8 bytes per file, including platform newline bytes and any explicit elision marker. The owned append handle writes the opening head while reserving space for an unwritten suffix; outputs within the cap keep their exact bytes, and larger outputs finalize the marker plus up to 64 KiB of final tail on that same handle. Completion, nonzero failure and timeout cleanup attempt finalization; log I/O errors preserve diagnostic reporting and never stop a pipe drain. The MCP handler interprets full raw captured output for summary/status/recovery before cleaning returned display text with the known publisher token and applying its display cap. The child tee separately caps captured stdout and stderr at 1 MiB of UTF-8 text each, including elision, retaining a head and final 64 KiB tail after cleaning while continuing pipe drains. Its additive `capture_truncated` stream flags make pruning unproven when stderr is truncated, retaining the manifest snapshot; stdout-only truncation leaves an intact stderr count usable. The MCP handler capture and separate primary `upgrade.log` remain outside these child-tee budgets.

Upgrade extraction excludes the root fresh-install bootstrap as well as zipapp runner members. The incoming pre-extraction hook applies that exclusion to supported older active runners before any archive write; pre-existing root installers remain untouched across restarts.

Pack protocol 2 validates mandatory metadata before extraction. A protocol-1
runner receives one builder-produced zipapp containing the framework-only
bridge archive, canonical bootstrap, hash-bound selection, and exact feature
archive. The zip's entry is not stdlib-only: before it retains the selected
archive it puts its own `.wavefoundry/framework/scripts/` on `sys.path` through
zipimport, right after the zip root, so framework modules its entry code imports
inside functions, such as `contained_files`, resolve from the same zip while the
top-level runner members stay unchanged (change 24bn7). After host shutdown, the bundle takes the existing locks,
verifies both archives and stages the bridge. The staged runner checks the
catalog, live documents and review policy against the project before the swap.
It uses the incoming linter even if the old linter lacks read-only support.
A confirmed refusal leaves the original framework in place. On success,
the bundle atomically swaps only `.wavefoundry/framework/` with
rollback retained, proves the installed runner is protocol 2, and immediately
executes the hash-pinned feature argv once. The selected feature archive is
retained under `.wavefoundry/upgrade-assets/` so the existing upgrade checkpoint
never points at temporary bundle storage. The bundle returns one bounded result
with restart and exact retained-checkpoint recovery guidance; missing, malformed,
decreasing, unknown, import-failing, or mismatched protocol state fails closed.

The primary-phase upgrade summary is built by the freshly extracted tree, not by
the process that ran the upgrade: the pre-extraction parent spawns
`upgrade_wavefoundry.py --emit-summary --root <root>` from the extracted tree
(the pinned old-calls-new contract), persists its parent-only facts to the
upgrade lock first, captures the child's single sentinel line, and re-emits the
JSON payload byte-verbatim through its own logger under its own sentinel
constant. Reconciliation uses the producer's installed module version, closing
the in-process cross-version import skew. Its optional diagnostic work runs in
an owned child under one 30-second reporting-work budget; the current parent
passes remaining time, and a new producer also bounds itself when an older
parent calls it. The pinned outer delegation default remains 300 seconds.
On delegation failure the current parent's in-process builder emits from
already observed facts, without another scan or diagnostic pass, carrying the
`summary_source_degraded` marker and no schema token; exactly one sentinel is
emitted per run. The cleanup-phase summary already runs in a fresh
post-extract process, and since wave 1uf68 its emit site sets the schema token
onto the finished builder dict on both cleanup branches, so the token is no
longer delegation-exclusive: it witnesses that post-extraction code rendered the
summary, which is true at both emit sites. The shared builder still never
carries it, which is what keeps the sentence above true. Server-resident response fields
(`runner_stale`, diagnostics composition, the summary bounder) are still
computed by the running server process and change only on host restart.

Reconciliation prunes known generated components, including `.build` at any
depth, and repository-root `.local` and `target` before directory descent.
Whole-component matching preserves near-miss source names. Ordinary candidates
use bounded, NUL-delimited Git ignore queries within the existing work deadline;
index-aware decisions preserve tracked content and Git's nested/negated rules.
Required live carriers are projected from the lifecycle, review-policy and skill
registries, fixed host entry/configuration paths and bounded direct members of
live prompt/role/rule directories. They are inspected directly even when ignored,
without recursively exempting host folders or overriding static exclusions.
Only the exact `.codex/config.toml` carrier extends eligibility to TOML.
Proven non-Git roots retain bounded static traversal; a failed required Git query
reports incomplete instead of falling back to a broader walk. All candidates
share existing entry, file, byte, matching and time limits. Eligible inputs use bounded,
contained regular-file reads with explicit link refusal. Matching and context
are processed per file; corpus text is not retained. The structured scan carries
the existing three finding channels plus complete/incomplete/error state,
bounded reasons, work counters and last-input progress. Legacy list/tuple APIs
raise with the partial result when the scan cannot establish completeness.
Intentional exclusions differ from eligible-scope omissions. Reporting failure
does not change observed installation or index-publication facts, and owned
temporary/verified-pack cleanup is attempted independently of optional reporting.
Verified-pack removal requires the regular-file identity recorded after successful
staging and validation. A matching filename alone grants no removal authority;
old-schema or changed-identity temporary packs are retained. POSIX scanning anchors
directory traversal and file opens to contained descriptors; the native Windows
fallback retains the shared helper's documented component-swap limitation.
An unchanged older parent's failure fallback remains outside this repair; the
reporting budget is not a whole-upgrade deadline.

## Semantic format upgrade (wave 1xjmm)

Standard `wf_upgrade` detects legacy Lance stores and records a durable
`sqlite-migration.json` beside the index. An old installed runner may extract the
incoming implementation, but must pause before storage changes; newly loaded
ordinary upgrade code resumes after all old database-owning hosts stop. The
receipt restores interrupted upgrade checkpoint state and binds the source,
staging candidate, rollback snapshot and verification to this project.

Conversion backs up the existing SQLite state coherently, streams unchanged
legacy vectors into a staged schema, validates keyed payload/vector equality and
FTS postings, then replaces the database only after handles are drained. Normal
publication reconciles current filesystem inputs and retains the existing docs,
publisher authorization and global epoch checks. Fresh-process verification precedes deletion of
owned `docs.lance/`, `code.lance/`, `__manifest/` and recorded staging/rollback
artifacts. The receipt records progress; it never substitutes for a complete
published build token. Failure preserves actionable recovery evidence and the
remaining coherent stores.

The schema-8 graph rebuild completes an unpublished candidate epoch before
cutover. Its context-local scope is bound to the receipt-owned staging directory
and filesystem identity. Candidate epoch completion does not authorize live
publication. The graph walk may still create
its existing disposable memory-cache fence there; that cache is never published.
Ordinary epoch and compatibility checks remain
in force. After cutover, live publication checks publisher authorization and
child outcomes, completes the authoritative epoch, and verifies
the store in a fresh process before cleanup (wave `1xxcd`).

## Monotonic index publication and first-hop handoff (wave 1xxc9)

The first producer import captures the installed producer source contract.
Later producer imports and publication verify that capture; adopting changed
producer code requires a fresh runtime. Storage initialization, build-epoch
creation, semantic/graph publication, FTS delta/heal/rebuild and completion
owners check persisted compatibility before mutation. The main publication
rechecks within `BEGIN IMMEDIATE`; direct writer transactions guard their stable
write snapshot too. A prepared stale worker cannot use a successful earlier
preflight as authority to replace newer committed revisions. Refusal retains
published participant rows and metadata, subject to the existing diagnostic and
build-epoch bookkeeping contract.

Upgrade captures the old runtime/coordinator capability before extraction in
`index_guard_handoff` in `.wavefoundry/upgrade-in-progress.json`. An unprotected
source pauses with `index_guard_restart_required`, even for a same-schema
upgrade. The fresh installed CLI resumes with the returned exact argv, the
selected package's recorded SHA-256 identity and `--confirm-hosts-stopped`.
Repository host discovery and confirmation are checked again before index
children. Actual storage conversion continues through its separate migration
receipt. Existing recovery files remain authoritative across retries; extraction
cannot erase the obligation by making installed source appear protected.


## Graph community reset and reuse (wave 207t4)

`indexer._build_graph_artifacts` and `_execute_orphan_store_reconcile` pass the
owning `GraphPublication.reset` state into `graph_cluster.update_graph_clusters`.
A scheduled global reset still deletes every graph table inside the existing
publication transaction. Community preparation compares against an empty write
baseline on reset, so unchanged community and member rows are included in the
replacement. The previous visible generation remains available for supported
community-ID remapping and concurrent readers until commit; rollback restores it.
Ordinary publication remains layer-specific and writes only changed memberships.

A matching topology fingerprint can reuse expensive clustering and betweenness
only after the stored representation passes structural checks: analysis headers,
community catalog and metadata, unique membership counts and seeds, exact eligible
projected identities, and fixed-category membership. External and constant nodes
are excluded by the existing projection. Historical community/member fingerprints
record establishment and need not equal the current analysis fingerprint. Missing
or contradictory representation forces recomputation and repair publication.
These checks occur during build/reuse, not on every public graph query. They do
not certify the exact historical production partition when a count-preserving
swap of known members leaves the representation structurally valid.

Valid unchanged analysis still requires complete replacement rows on reset;
ordinary valid reuse returns no publication. The existing `cluster_recomputed`
result reflects actual analysis recomputation rather than the existence of reset
replacement rows. No new transaction, writer or persisted digest format is added.

## Selective wave memory capture

`memory_supply` proposes only current contained regular source anchors. `memory_propose` remains read-only by default; create requires explicit reviewed source-event selection. The server derives bodies and identities, rejects unknown/ineligible selections before writes, and preserves source dispositions across retries. Omitted selection creates nothing, and an empty list is a no-op. Close checks all actual wave-linked pending candidates independently of current proposal eligibility, so a disappeared target cannot conceal unfinished validation. A no-new-memory retrospective lives in wave.md and cannot approve an existing candidate. Ordinary upgrades perform one advisory inventory pass without drafting or broad recuration.

## Combined upgrade input

The builder creates lean output once, then adds one byte-exact model companion and descriptor to a separate combined ZIP. An incoming executable on protocol 2 retains the verified outer archive and stages a fresh runner outside installed source, releasing parent locks before the runner acquires its transaction. The protocol-1 bridge remains separate. The upgrade passes its retained combined ZIP to setup. Setup validates the embedded companion even on a cache hit. It rechecks the local cache before reporting reuse and stages the companion only on a miss. A paused run retains its source after transient downloads disappear. Dry run publishes no target/cache state, and cleanup removes only recorded owned artifacts.

## Distribution activation and preview boundaries

Repository-wide single-OPEN activation is the default. Distributions may set `record_paths.OPEN_CONTAINER_SCOPE = "parent"` only with `NESTED = True`: each canonical immediate parent of a wave directory has one OPEN slot, and direct children share the waves root. Prepare activation, Implement and Reopen share this guard; repository publication and lifecycle locks remain global. When several waves are OPEN, implicit current-wave selection reports ambiguity and requires an explicit ID; it never selects the first parent or falls back to a planned wave.

Upgrade previews for explicitly declared compatible Prepare/close overrides inherit a no-publication context exposed by the staging surface. Loaded declaration, module and helper digests must match current source in addition to core/launcher identity and checkpoint compatibility. Framework publication APIs refuse publication before taking locks; delegated core calls preserve dry-run validation without focus, accounting or receipt writes. This is trusted extension code, not a direct-I/O sandbox. Renderer-only legacy hook ownership is exact event plus whole command, with one optional `{{repo_root}}` expansion; mixed foreign commands and metadata survive.

## Telemetry reads across SQLite builds

The [context-efficiency readers](../references/context-efficiency.md) open the existing database in a read-only transaction. On macOS a missing WAL can cause SQLite to report `SQLITE_CANTOPEN` on the first schema read. Only that open failure triggers a fallback.

1. The reader checks the default managed interpreter against the account home and rejects a project-selected interpreter. It runs a separate isolated process with an empty environment and a three-second timeout. This keeps the two SQLite libraries from sharing process locks.
2. The helper checks the pinned APSW and SQLite versions and reads the schema using a read-only, query-only connection. It receives the database path and no caller SQL. SQLite can initialize or update its WAL and shared-memory sidecars when permissions permit.
3. After a successful probe, the native reader retries once in a fresh transaction. That transaction sees commits completed before its first read. A missing store, unavailable runtime, failed probe or failed retry leaves the result unavailable. The helper never creates the database.

## Project statistics

The dashboard snapshot carries `progress`: wave/change rows describe lifecycle completion, while criteria/task rows count all admitted documents as done, deferred and open, with their sum as total. `ProgressCard` and `wf_stats` consume this shared `dashboard_lib` result, including not-this-scope criteria and incomplete-document coverage; unadmitted plans are reported separately.


Statistics keep three responsibilities separate. The index walker supplies eligible files and bounded exclusion observations; `project_stats` counts and classifies them without widening eligibility. Explicit profile roles describe project responsibility, while Rust item spans refine test extent. The MCP and CLI expose the same results and optional directory view.

Scanner producers own machine-local latest/last-full observations. Executed incremental scanning updates latest scope without erasing last-full evidence; no-work checks publish no scan timestamp. Stats reads those observations and outstanding coverage failures without scanning or writing. Missing history stays unknown and historical completion is not a current-tree guarantee.

Lifecycle detail reuses admitted membership and literal checklist collectors. Memory counts come from persisted records, not proposed worklists. Accounting reads healthy published checkpoints; aggregate figures are the default and per-wave detail is opt-in. These report paths do not create independent authority or change dashboard calculations.
