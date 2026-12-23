# Layering Rules

Owner: Engineering
Status: active
Last verified: 2026-12-23

## Allowed Dependencies

| Layer | May Import / Read | May Not Import / Read |
|-------|-----------------|----------------------|
| `.wavefoundry/framework/seeds/` | Nothing (text files only) | Any runtime code |
| `.wavefoundry/framework/scripts/` | Python stdlib; `.wavefoundry/framework/scripts/wave_lint_lib/` | `src/wavefoundry/` (future MCP) |
| `src/wavefoundry/` (future) | Python stdlib; third-party libs; `.wavefoundry/framework/seeds/` for seed resolution | `.wavefoundry/framework/scripts/` (use as library only if explicitly extracted) |
| `docs/` | N/A (markdown only; consumed by scripts, not importing scripts) | — |

## Boundary Invariants

The stdlib-only `tensorwell_client` owns private discovery, loopback transport,
compatibility checks and bounded controller operations. It does not import the MCP
orchestrator, index publisher or Tensorwell source. Indexer and query callers select
adapters and retain their precision/publication policy; the MCP serving lifespan alone
may request automatic start. Tensorwell owns daemon/native-session lifetime. See
[Embedding model](embedding-model.md#optional-tensorwell-execution-wave-20nju).

Controlled role/lifecycle document migration remains renderer-owned. Its two existing move tables share exact Markdown destination helpers and one bounded current-doc plan per operation, not a general migration service. Existing incoming pre-extraction/dry-run hooks invoke that read-only plan; the later renderer replans fresh rather than reusing stale bytes across extraction. No confirmed pair traverses no docs; existing role metadata can confirm modern new-only candidates. Per-file safety refusals preserve/report unrelated paths, while candidate conflicts and aggregate limits refuse before plan mutation (and in incoming preflight before extraction). Lifecycle source-present authority survives planned-edit failure; new-only authority is limited to the registered matching policy region. See [document migration flow](data-and-control-flow.md#upgrade-council-role-link-reconciliation-wave-204mp).

| Edge | Invariant | Verified / Inferred |
|------|-----------|----------------------|
| `lifecycle_gates.py`, `lifecycle_gate_support.py`, `sensor_runner.py` → `wf_server/server_impl.py` | Extracted gates and support never import the orchestrator. Evidence is consumed through the `review_evidence` facade; configuration comes through unit inputs or support readers. Gates call support helpers through module attributes, and support imports neither gates nor orchestrator. Context contains only the six shared data fields. | Mechanical import-direction, facade-only, context-reader and reload tests in `test_lifecycle_gates_structure.py` (wave `1y044`); behavioral polarity coverage in `test_lifecycle_gates.py`. The same scans cover `sensor_runner.py`. |
| `wf_server/mcp_tool_registry.py` → `wf_server/server_impl.py` | The registry module never imports the orchestrator at any scope and holds no state; everything it needs arrives as arguments. `MIDDLEWARE` in `wf_server/server_impl.py` is the only place registration-time call wrapping is applied, and the `_wrap_*` functions it names (cost, lifecycle lock, upgrade guard and, since wave `1z2mc`, setup notice) remain the only place a tool's callable is rebound. | `1y0be` AC-3 and AC-5; `test_mcp_tool_registry` module-boundary tests (`test_module_never_imports_server_impl_at_any_scope`, `test_module_never_rebinds_a_tool_callable`). |
| Flat aliases → `wf_server` package | Only `server_impl` and `dashboard_handlers` keep a flat file (wave `1yxyw`), exactly three statements that replace it in `sys.modules` with `wf_server.<name>`; the other ten moved modules have none. Package-internal code imports canonical package names, and a module the reload purge evicts is never imported with the `from wf_server import <module>` form, which would reuse the stale module left on the parent package. `wf_server/__init__.py` imports nothing. | `test_server_package` pins the package contents, the two alias files' bytes, the alias and retired-name tables, one module object per name and eager registration; `test_mcp_tool_registry` pins the registry import form; `test_lifecycle_gates_structure` derives reload coverage from the package files and checks retired flat keys are evicted |
| Upgrade-mandatory modules → `wf_server` | Never spell a package import, not even function-locally: installed 1.25 and 1.26 runners validate new packs with pack validation that counts only flat modules. They import only the flat `server_impl` and `dashboard_handlers`, the aliases that validation requires; `upgrade_extensions` keeps its own pinned copy of the retired names. | `test_server_package` runs the real `upgrade_protocol` validation over the mandatory modules and refuses package imports; old-runner matrices in waves `1yzd0` and `1yxyw` evidence |
| Other consumers outside the package → `wf_server` | Name the ten retired modules only as `wf_server.<name>` (imports, `import_module`, `sys.modules` keys, patch targets, embedded code); never by their flat names, and never with `from wf_server import <evicted module>`. | `test_server_package` census with known-bad controls for each form (wave `1yxyw`) |
| Handler siblings → `wf_server/server_impl.py` | No module-top import of the composition root or another handler sibling. Shared helpers resolve through function-local public imports; every handler sibling participates in purge-and-reimport reload. Registration remains in the composition root. | `test_handler_modules.py` checks import boundaries, re-export identity, name resolution, packaging and actual scratch reload; import-derived purge coverage is checked by `test_lifecycle_gates_structure.py`. |
| Declared extension modules → `wf_server/server_impl.py` | Registration stays in the composition root except for modules declared in `mcp_tool_extensions`, which register against a staging surface; `server_impl` imports them by declared name during registration (not at module top) and installs their tools before the prefix contract and `MIDDLEWARE`; aliases, core-behaviour aliases and hidden names (wave `1z8oz`) are applied after the chain, inside the same fail-closed block. `mcp_tool_roster` reads `mcp_tool_extensions` (the first import dependency between flat siblings, recorded in `1ye5y-adr`). | `test_extension_tool_modules.py` drives build, reload and refusal through the real server in a scratch scripts tree. |
| `render_agent_surfaces.py` → `mcp_tool_extensions.py` | The second import dependency between flat siblings (wave `1zv8c`), beside `mcp_tool_roster` → `mcp_tool_extensions`: the agent-surface renderer imports the stdlib-only declaration module at module top and reads `EXTENSION_SKILLS` through the module attribute at call time (never a `from` import), so a test base declaration and the upgrade old-code window see the current module, and an old module without the constant reads as empty. The edge points one way: `mcp_tool_extensions` imports no framework module. Syntax validation stays in that stdlib-only module; complete effective core/retired skill-name collisions stay in the renderer, which owns the registry. No reverse import or second registry is added. `EXTENSION_SKILLS` is read only by the renderer and is never fatal to the server: it is outside `declared()`, `declaration_problems` and `validate_declaration`, and `_skill_output_destinations`, which `preflight_agent_surface_paths` calls, validates it before the first write of any render. | `test_declared_extension_skills.py` (byte-identical tree on refusal for both render entry points, call-time read, skills-only declaration keeps `declared()` false) |
| Incoming `post_preflight` → installed `docs_lint.py` | Run a read-only child against the unchanged target on a fresh upgrade. | Only a documented live path can refuse the upgrade. |
| Incoming `post_preflight` → packaged Markdown control-character scan | Run the incoming Python package in an isolated child. | Installed and incoming dependencies coexist without replacing the parent’s imports. |
| `upgrade_extensions.pre_docs_gate` → extracted `review_policy_upgrade.refresh_review_status_blocks` | A child process imports the incoming renderer before docs-lint. The old runner may still hold the installed renderer in memory. Resume calls the extracted helper directly. | The live record supplies the display labels and its ledger supplies the approval states. Closed records keep the table they had at closure. |
| `upgrade_extensions.py` → `mcp_tool_extensions.py` and the declared journal hook's helper module | Waves `1zyb3`, `206is`: `pre_docs_gate` selects `legacy_cutover` (absent/shipped default) or literal `journals_present` statically, refusing invalid/nonliteral/conditional/duplicate bindings before declaration execution or dependent migration. Unknown source skips later-version execution with uncertainty; the original pre-1.15 validated apply-time fallback remains. Only contained direct regular singly linked Markdown journals excluding README qualify for opt-in, on any version; the built-in migration remains independently pre-1.15. Selected declaration validation and exact helper-file loading/call run in a journal-only incoming import context: incoming top-level modules/packages and descendants shadow old cache entries, incoming path precedes old paths, and prior module identities/path are restored with new matching modules removed on success/failure. Preview executes no declaration/hook/distribution helper. Journal declarations remain outside MCP `declared()`; the pure validator preserves third positional `helper_modules`. At most one hook call per invocation; retries require an idempotent hook, with no exactly-once-across-crashes guarantee or rollback of hook-owned partial effects. `mcp_tool_extensions` imports no framework module. See [journal flow](data-and-control-flow.md#upgrade-journal-hook-selection-and-migration-wave-206is) and the repository MCP surface contract's static decision table. | Existing `JournalDeclarationMigrationTests` cover the legacy contract. New `206is` static-decision, source/version, preview, failure/retry and actual older-runner cached dependency/restoration controls in `test_upgrade_wavefoundry.py` and `test_upgrade_protocol.py` are the integration qualification targets; this row alone does not claim those checks passed. |
| MCP server → target repo | Must never write outside configured allowed roots without mutation tool approval | Inferred from AGENTS.md and seed-050 safety rules |
| `build_pack.py` → VERSION | Must stamp VERSION before writing zip; VERSION must match zip basename date+letter | Verified from build_pack.py behavior described in seeds |
| `docs_lint.py` → manifest | Must fail (exit non-zero) when `framework_revision` in manifest does not match `.wavefoundry/framework/VERSION` | Verified from seed-010 lint gate requirement |
| `render_platform_surfaces.py` → `.github/` | Must not create or modify `.github/workflows/` — only `.github/hooks/` | Verified from seed-050 scope boundary |
| `wf techdocs-baseline` / `wf_techdocs_baseline` → `catalog-info.yaml`, `mkdocs.yml`, `docs/index.md` | A stateless materializer invoked explicitly, by the CLI or by `wf_techdocs_baseline(mode='run')` (which serializes its writes under `project_state_publication_lock` and is a registered `fail_fast` publisher; `mode='dry_run'` writes nothing): writes only absent members (`O_EXCL`), only after the navigation-target precondition and the containment classification of all three destinations, and is never called by the render pass, setup Step 1, or the upgrade surface-rendering phase; no upgrade-lock ownership; the AC-5 publication oracle is a stdlib matcher (scripts row 2 above stays stdlib-only) | Verified by `test_render_agent_surfaces.TechdocsBaselinePreconditionAndPathTests` (negative render/setup/upgrade paths, containment, `O_EXCL`), `TechdocsBaselineStateMatrixTests`, `TechdocsExcludeDocsOracleTests`, `test_wf_cli.TechdocsBaselineSubcommandTests`, `test_server_tools.TechdocsBaselineToolTests` (MCP dry_run/run, publication lock, checkpoint refusal, shared function) |
| `wf techdocs-audit` / `wf_techdocs_audit` → `mkdocs.yml`, `catalog-info.yaml`, `docs/**`, git baseline | A read-only reporter that gates nothing: no lock, no publication-writer registration, and no write on any path. It depends on the standard library plus `wave_lint_lib` (metadata and link primitives), `render_agent_surfaces` (trio state and the preserved containment wrapper, delegating its pure comparison to `path_containment`), `index_state_store` for every git read, and `subprocess_util` for the isolated, console-free, UTF-8 worker. Scripts row 2 above stays free of third-party YAML, since the `mkdocs.yml` parser is a recognized-shape stdlib parser that degrades explicitly rather than guessing. Both public entries use one ten-second worker deadline and perform no repository-derived I/O after expiry. `docs_dir` is contained through that wrapper and shared comparison; nav entries are screened lexically, then every survivor and nav candidate is checked by realpath before `is_file()` or content access. Realpath may perform metadata lookup on an external target; the audit then refuses before `is_file()`, open, or content read. Escaping nav symlinks are named logically under `publication.unsafe_nav_targets` and degrade with `nav_target_escapes_root`; escaping survivor candidates are named under `publication.unsafe_survivor_targets`, degrade with `survivor_target_escapes_root`, and remain part of link-boundary scoring for both the normalized directory node and its descendants. The read-tier MCP envelope independently caps findings, survivor pages, and unsafe survivor targets at 200, reporting the true unsafe-target total and the omitted count when that cap fires; the CLI remains uncapped. Timeout degrades with `audit_timeout`, so no incomplete path can report clean. | Verified: `test_techdocs_audit_lib.TechdocsAuditDegradeTests` (docs_dir containment with an instrumented read proof, the escaping-survivor logical-name/degrade/link-finding/no-external-read proof including exact unsafe-directory node, intentionally skipped trailing-slash link, descendant, and in-root polarity, the realpath backstop, the shape degrades, `test_the_walk_never_descends_outside_the_root`, and the escaping/in-root nav-symlink polarity control), `TechdocsAuditBoundaryAgreementTests` (the pinned oracle plus an external `git check-ignore` oracle), the bounded-runner timeout/isolation/error tests including the recorded crossing-pattern reproduction and the no-trio-state-after-expiry assertion, `test_wf_cli.TechdocsAuditSubcommandTests` (timeout envelope plus whole-tree digest unchanged), and `test_server_tools.TechdocsAuditToolTests` (read tier, no publisher, advisory timeout diagnostic, public description, cap-fired unsafe-target arithmetic, and below-cap polarity) |
| `review_policy.py` carrier registry → renderer | Renderer writes only the registered marker-owned region and preserves surrounding bytes | Verified by registry/renderer carrier tests |
| `review_policy.py` carrier registry → lifecycle reconciler | Reconciler writes only exact registered legacy markers or byte-known baseline sections after complete preflight; ambiguity or symlink escape writes nothing | Verified by reconciler mutation and containment tests |
| Fresh agent renderer → lifecycle reconciler | The lifecycle reconciler remains primary owner; after all-path containment preflight, the freshly extracted renderer may replay only the shared `UPGRADE_POLICY_BLOCK` marker in `docs/prompts/upgrade-wavefoundry.prompt.md` to close the installing-upgrade old-code window, preserving every byte outside that marker and adopting no other lifecycle carriers | Verified by transition, preservation, idempotence, and symlink-refusal tests |
| `review_policy.py` carrier registry → direct docs | Direct-doc carriers are validation-only and never target-repository writers | Verified by owner-permission registry tests |
| Upgrade → project publishers | Upgrade acquires lifecycle then publication ownership; all registered publishers, including memory writers, fail fast from the durable checkpoint | Verified by lock-order, checkpoint, and public-wrapper tests |
| FROM-runner → TO-tree summary producer | The pre-extraction parent produces the primary-phase summary only through the pinned `--emit-summary` contract on the freshly extracted tree (argv, sentinel prefix, `summary_schema_version` token, pinned timeout; upgrade lock as the sole state carrier, old-schema tolerant); the surface never changes silently (deliberate versioned evolution bumps the schema token); any contract failure degrades to the parent's marked in-process fallback, never a second sentinel and never unlabeled old-schema output. This boundary governs the PRIMARY-phase producer only; wave 1uf68 additionally has the separate cleanup process carry the same token at its own emit site, which is not a second sentinel in this stream (each subprocess invocation's stdout is parsed on its own) and does not make the token exclusive to this boundary | Verified by the permanent `DelegatedSummaryContractTests` plus the degradation and mutual-exclusion tests |
| `index_state_store` publication → upgrade cleanup | `index.sqlite` is the sole durable semantic AND graph authority. The freshly loaded cleanup process may inspect one stable complete docs-and-code token and bounded layer summary, but it must not create a second receipt or treat the upgrade lock's audit copy as authority | Verified by upgrade stable-token, incomplete-epoch, active-manifest, and cleanup-retry tests |
| `docs/workflow-config.json` → lifecycle gates | Project policy enters through typed configuration only; the server never imports repository Python. Prepare `ready`/`create` may execute list-form sensors named in `phase_gates`; close `create` executes them only when no blocking diagnostic has accumulated at the gate stage; read-only `dry_run` and its `evaluate` alias execute nothing. | Clause by clause. Typed-configuration entry: `1y0bd` AC-2, prepare clause; `1y0bd` AC-3; `1y0bd` AC-4 (the exclusivity "only" is **Inferred**: refusing malformed entries inside the key is not the proposition that no other entry path exists). No repository-Python import: **Inferred** from `1yb53-adr` and the absence of any import site; no criterion asserts it. Prepare execution: `1y0bd` AC-2, prepare clause; `1y0bd` AC-6, mutating-outcome clause, prepare portion; `1y0bd` AC-4; `1y0bd` AC-1. Close execution and its precondition: `1yd98` AC-1; `1yd98` AC-4; `1y0bd` AC-4. Read-only: `1y0bd` AC-6, read-only clause. |

> **Amended 2026-09-18 by wave `1yd97 phase-gate-follow-ups` (`1yd98-enh`).** The `docs/workflow-config.json` → lifecycle gates row gained the close precondition and its clause-by-clause Verified column; the row was corrected in place. Superseded wording, preserved verbatim: "| `docs/workflow-config.json` → lifecycle gates | Project policy enters through typed configuration only; the server never imports repository Python. Prepare `ready`/`create` and close `create` may execute list-form sensors named in `phase_gates`; read-only `dry_run` and its `evaluate` alias execute nothing. | Phase-gate execution, validation and provenance tests (`1y0bd` AC-2 and AC-6). |"

## Violation Detection

- Lifecycle boundaries: AST checks in `test_lifecycle_gates_structure.py` verify import direction, facade-only evidence and data-only context; behavior tests verify gate polarity. Other dependency edges remain code-reviewed rather than covered by a general import linter.
- Boundary invariants: enforced through MCP **`wf_validate_docs`** (agents) or **`wf docs-lint`** (hooks/CI), plus seed protection hook and framework plan gate hook.

## Shared index storage (waves 1xjmm, 1xny6)

`sqlite_runtime` is the sole runtime connection policy for `index.sqlite`, and no module
may open that file with a second SQLite library in one process. `index_paths` is
the one definition of the database's current and legacy filenames; it deliberately
does NOT decide authority when both exist — that is the migration receipt's job.
`sqlite_vector_store` owns canonical chunk/vector schema and bounded retrieval;
`graph_store` owns the graph, community and derived-output DDL, emitted into the
CALLER's transaction and never opening a connection of its own; `index_state_store`
owns bookkeeping, FTS validation and publication fences; `indexer` owns the single
transaction combining every one of their mutations. `graph_snapshot` is the only
runtime generation-bound read path for graph and community rows: it opens read-only, reads
one SQLite snapshot, and returns immutable content rather than a live handle. Query
consumers open read-only connections and cannot repair or migrate persistent data.

## Shared path resolution (waves 1t3gt, 1xjmm, 1y0gz)

Five stdlib-only modules are the single owners of path resolution and record
naming, and no other module may re-derive what they answer: `repo_root` discovers the repository root,
`path_containment` owns containment comparisons (including a pure already-resolved entry point),
`index_paths` names the index database, and `record_paths` resolves the wave and
plan record roots from its own module constants (`WAVES_ROOT = "docs/waves"`,
`PLANS_ROOT = "docs/plans"`, `NESTED = False`, `MAX_DEPTH = 4`). The constants
are the only definition of the layout: a downstream fork edits them at merge
time, nothing is read from `docs/workflow-config.json` at runtime (a
`record_layout` block or `wave_implement.wave_root` is inert), and the layout of
a process is fixed at import. `record_paths` validates the constants against the
repository fail-closed: an absolute, `..`, or empty root, a root or an ancestor of
an absent root that is a file or a dangling symlink, a root that escapes through
a symlink, a root or ancestor that is a symlink alias or case alias of the
canonical in-repository directory (an in-repository symlink is no longer
accepted), equal or nested roots (by spelling or by inode, judged against the
nearest existing ancestor of an absent root), a non-boolean `NESTED`, or a
`MAX_DEPTH` outside 1 to 8 raises
`RecordLayoutInvalid`; docs-lint reports it as the `record_layout_invalid` error
and every lifecycle tool returns the same `record_layout_invalid` diagnostic and
performs no read or write; nothing falls back silently. Discovery is fail-closed
too (wave 1zrak): a waves or archive root that cannot be inspected or listed
raises `RecordRootUnreadable` (a `RecordLayoutInvalid` subclass, kept reload-safe
against an older runner's in-place reload) with the code `record_root_unreadable`,
and a wave or archive folder the walk uses below it (a candidate's record-file
probe, a nested folder it lists, an entry's own `lstat`) raises it with the code
`record_folder_unreadable`; dot-prefixed folders, symlink targets, folders beyond
`MAX_DEPTH` and a wave folder's own subfolders never refuse. The text is
path-free (the repository-relative path, the exception class and errno name, and
a restore-access recovery). Docs-lint reports either code as an error and skips
the root-aware validators, and every decorated lifecycle tool that reaches
discovery returns the refusal's own code with that recovery rather than the
layout recovery; `wf_list_plans` never touches the waves or archive root and is
unaffected. `layout_constants()`
returns the four values at call time and every cache keyed on record discovery
(the lint roots cache, `McpRepoCache`) folds it into its key. For the shipped
constants it builds paths exactly as the call sites did before it existed, so
cache fingerprints and rendered paths are byte-identical. A census test forbids
the `docs/waves` and `docs/plans` literals in every other non-test module outside
an explicit allowlist whose reasons are comment, docstring, user-facing message,
or `pinned_evidence` (a shipped report pins the module's SHA-256). Docs-lint
requires `<waves_root>/README.md`, and the lint and gardener walkers union
`docs/` with the resolved roots when a root lies outside `docs/`.

`vocabulary_profile` (wave 1z8mm) owns the record vocabulary: the record
filename, the id key, the record title, the summary and member-list headings,
the member id and status labels, and the back-reference label, plus the tier
names. Like `record_paths` it reads no configuration; a fork edits its constants
at merge time, and it validates them at import, failing closed with
`VocabularyProfileInvalid`. It also owns the change kinds (wave 1zimf): the
change-kind token of a change id (`<prefix>-<kind> <slug>`) is one of
`CHANGE_KINDS`, the fixed `CORE_CHANGE_KINDS` (`bug`, `feat`, `enh`, `change`,
`doc`, `debt`, `ref`, `task`, `maint`, `ops`) plus the distribution-edited
`EXTRA_CHANGE_KINDS`, and docs-lint's change-id patterns, the server's
`VALID_CHANGE_KINDS` and the `lifecycle_id` CLI's `--kind` choices derive from it.
A distribution can stop creating a kind while keeping its history readable.
Keep the kind in `EXTRA_CHANGE_KINDS` and add an entry to
`EXTRA_RETIRED_CHANGE_KINDS`. The shipped mapping is empty. For example, a
distribution that used decision specs and now publishes ADRs could declare

```python
EXTRA_CHANGE_KINDS = ("decision",)
EXTRA_RETIRED_CHANGE_KINDS = {"decision": "Publish a new ADR with wf_new_adr."}
```

`RETIRED_CHANGE_KINDS` combines the fixed core retirement of `feat` with the
declared retirements. The profile rejects undeclared, reserved and core keys.
Use one nonblank line of at most 200 printable characters for each remedy. The CLI and creation helpers
show the message before allocating a slot or writing a spec. They never execute
that text. Historical IDs still use `CHANGE_KINDS` for lookup, admission and
lint. New specs use `MINTABLE_CHANGE_KINDS`. Publishing an ADR creates a separate
`adr` record and leaves the old decision spec intact.

Each extra kind must match `^[a-z][a-z0-9]{1,15}$` (lowercase ASCII, so a
spec file name never differs only by case), may not repeat or equal a core
kind, and cannot use `wave`, `mem`, `sec`, `adr`, `contract`, `jrnl`, `arc` or the
configured arc token. Declare extra kinds as a tuple of strings.
Kinds apply to live and archived records alike (`ARCHIVE_PROFILE` stays the
twelve field names), and they are additive: a change id whose kind is not
declared lints as `uses undeclared change kind`. A census test
(`tests/test_change_kinds.py`) fails on a kind literal list or kind alternation
in any other non-test script or dashboard asset. It exports strings and
regex-escaped fragments, not whole patterns, so each consuming site keeps its own grammar (anchoring,
backticks, case, legacy aliases). Everything else in a record is fixed:
`events.jsonl`, the `<!-- wave:* -->` fences, the other headings and keys, the
lane names and the folder grammar. `record_paths` imports it (the only edge
between the five; discovery asks for the profile's record filename), and it
imports nothing but `re`. A second census test forbids the default markers in
every other non-test module outside an allowlist of comment, docstring,
message, frozen oracle and retired-name sites. When the waves root holds folders
but none contains the profile's record file, docs-lint, `wf_list_waves` and
`wf_current_wave` report the advisory `record_file_not_found`.

### Lifecycle prompt names

The vocabulary profile owns the names of the tier-named lifecycle prompts and optional Plan arc command (wave 1zyb4):
a fixed `DEFAULT_PROMPT_NAMES` table (slug, shortcut and aliases per prompt)
overlaid with the fork-edited `PROMPT_NAME_OVERRIDES` into `PROMPT_NAMES`, read
through its helpers (`prompt_doc`, `agent_prompt_doc`, `skill_name`, `shortcut`,
`shortcut_aliases`) by every consumer: the agent-surface renderer (lifecycle
baselines, skill registry, investigator templates), the review-policy carrier registry
and region texts, the lifecycle reconciler, the context-efficiency prompt map,
docs-lint's required prompt files and carrier probes, and the reconcile scan's
suggestions. Untiered and product-named prompts stay fixed. Validation refuses
unknown keys, malformed or fixed slugs, colliding slugs, shortcuts and skills,
and rename cycles; a chain (one prompt taking the name another gives up) is
valid. The renderer migrates already-rendered prompts: it records the names it
applied under `prompt_names` in the prompt-surface manifest, moves prompts
byte-for-byte in dependency order before skills and baselines render, and
docs-lint reports a pending migration while that record differs from the profile.
The stock hierarchy is Arc → Wave → Spec. New stock wave records use `## Specs`. Existing records keep their `## Changes` roster. Stock planning documents continue to use the noun `spec`.

The profile keys for the five spec-named prompts (`plan-change`, `add-change-to-wave`,
`remove-change-from-wave`, `implement-change` and `close-change`) are stable
identifiers, not the default slugs: the default slugs are `plan-spec`,
`add-spec-to-wave`, `remove-spec-from-wave`, `implement-spec` and `close-spec`, and the
earlier phrases remain as aliases. Under the shipped vocabulary, a render moves earlier
default names when their manifest still registers them.

A distribution that renames the item or container keeps the five planning names already
registered in each repository. A render lists the names it kept. On a fresh installation
the planning-document and container nouns determine the default names. For example, a
distribution with item Wave and container Set gets `add-wave-doc-to-set`. Each fresh
default name comes from its key's role (the item alone, or the item in the container)
and the profile's nouns. It does not depend on the earlier default slugs, so a
distribution whose rename rewrites those slugs gets the same names. To change a
registered name deliberately, set that key in `PROMPT_NAME_OVERRIDES`. A custom profile
can set a shortcut or aliases while keeping its registered slug. Explicit slugs retain
the usual conflict checks and interruption recovery. The tool and argument identifiers
stay stable across profiles.

Optional arc planning uses separate `ARC_NAME` and `ARC_KIND` vocabulary and `record_paths.ARCS_ROOT`; it is not a third admitted lifecycle tier. The `plan-arc` prompt joins the existing mapped prompt names. `lifecycle_id` accepts the configured arc kind without adding it to `CHANGE_KINDS`, and collision discovery includes its record root. A validated path helper resolves the ID-and-slug folder and lifecycle-named document without writing it. Normal document authoring owns the content.

For an Epic distribution, set `ARC_NAME = "Epic"`, `ARC_KIND = "epic"`, `ARCS_ROOT = "docs/epics"`, and the existing prompt override:

```python
PROMPT_NAME_OVERRIDES = {
    "plan-arc": {
        "slug": "plan-epic",
        "shortcut": "Plan epic",
        "aliases": ["Plan initiative"],
    },
}
```

Merge this entry with other overrides; do not replace unrelated profile choices. The default arc file is `docs/arcs/<id> <slug>/<id>-arc <slug>.md`; the example emits `docs/epics/<id> <slug>/<id>-epic <slug>.md`. These are distribution declarations, not per-invocation settings. Seed100/160 adapt local prose and catalogs to the active names; renderer-owned skill pointers follow the profile mechanically. Keep the stable seed171 filename across distributions. Existing arc documents do not move when constants change. Before changing a populated root or kind, explicitly migrate the records with the same IDs and update their links, retaining any old records until preservation is verified. Waves remain at their existing root.

It also names the role-based council review protocol (wave 200ey, change
200ew): `COUNCIL_DISPLAY_NAME` (default "Wave Council", validated at import like
a shortcut, never `Archetype Council`, and never a name whose `<name> review`
phrase is an existing shortcut). The renderer's own strings (the `wf-council`
skill description), role and prompt docs it creates fresh from a seed, the
server's prepare and activation guidance and verdict messages, the
`wf_implement_wave` tool description, the lifecycle gate's missing-signoff
message, docs-lint's missing-verdict message and the typed verdict template's
hint follow it. Seed prose read raw by agents, docs already rendered, the parsed
legacy checkpoint format `Prepare-phase Wave Council [prepare-council]`,
diagnostic codes, ledgers, projections and closed records keep the default name.
A distribution's own earlier council signoff key spellings are declared in
`EXTRA_LEGACY_COUNCIL_SIGNOFF_KEYS`, each mapped to `council-readiness` or
`council-delivery`; the review-policy digest maps only the framework's built-in
spellings, so declaring one never changes a receipt digest.

`history_paths` (wave 1zyb2) is a stdlib-only leaf module that imports no framework module: it owns `HISTORY_PATH_COMPONENTS` and `is_history_path`, the one record-history test, and is imported by the docs-lint validators, the agent-surface renderer and integrity scan, the reconcile scanner, the upgrade role backfill (inside the function, after the target's scripts directory is on `sys.path`) and the server's retrieval demotion. Its contract is stated in the project overview.

This paragraph is the single statement of the label rule (change 1z8os). A label
(the id key, the member id and status labels, the derived previous-status label
and the back-reference label) is always written with a trailing colon, and may
not contain `:` itself. Every label reader matches the colon form anchored to
the start of a line (`(?m)^` in a regex, `startswith(label + ":")` on a line of
`splitlines()`, `fullmatch` on one line, or an exact key comparison), so labels
that are prefixes of one another in bare form, such as `Wave`, `Wave ID` and
`Wave Status`, are distinct tokens. The profile therefore refuses only duplicate
labels, compared casefolded. A label also may not equal or be a prefix of a
fixed label, or have one as its prefix, compared casefolded, because some fixed
labels (`Status:`) are read case-insensitively. Headings are still read by
substring, so the heading prefix checks compare exactly. A census test
(`tests/test_label_reader_census.py`) fails on any non-test reader of a profile
label that is not both colon-terminated and line-anchored, outside an allowlist
of messages, writers, exact-key comparisons, continuation lines that a literal
newline precedes, and labels handed on through a variable.

An optional read-only archive (wave 1z8ts) holds closed records, often frozen
under an older vocabulary. `record_paths.ARCHIVE_ROOT` (default `None`) is
validated like the live roots and must neither equal nor nest with either of
them; `layout_constants()` appends it only when set, so default cache keys are
unchanged. `vocabulary_profile.ARCHIVE_PROFILE` (default `None`, meaning the
live profile) is a mapping of exactly the twelve field names, validated at
import; `archive_profile()` returns the effective profile with the same
attribute names and fragments. Archived records are consulted for lookup in
five places, after the live roots: `wf_get_spec` (by id, results marked
`archived`), the dashboard document view (with an `X-Wavefoundry-Archived`
header), the id-collision scan in `lifecycle_id` (names only), memory
backfill and `memory_propose` (wave 1z8tz, below). The writer
refusal and the readability sensor below also read the archive. The shared resolvers do not look at the
archive by default: `memory_supply.resolve_wave_dir` reads it only when a
caller passes `include_archive=True`, which only memory backfill's claim flow
and `memory_propose` do, so the close gate stays live-only. Instead, the eleven lifecycle writers that take an existing wave or
change id refuse an archive-only id with `archived_record_read_only`. The
gardener, docs-lint's markdown walk and the upgrade's retired-reference scan
skip the archive; the secrets scan still covers it, and docs-lint only checks
that each archived record reads under the archive profile (advisory
`archive_record_unreadable`). Memory backfill (wave 1z8tz) inventories
archived closed waves read with the archive profile. An archived wave whose id
token equals a live wave's is skipped with the advisory `archived_wave_shadowed`,
and the live wave is used. Backfill writes nothing under the archive.

Wave record discovery is one walk (wave 1y043): `record_paths.walk_wave_candidates`
enumerates the waves root's child directories (flat, the shipped `NESTED = False`)
or, when `NESTED` is true, a depth-first walk bounded by `MAX_DEPTH` (1 to 8,
shipped 4; it counts the wave folder's own depth below the waves root, so 1 means
direct children only) that never enters a symlink or a dot-prefixed directory and
never descends into a folder that holds a `wave.md`; `discover_wave_dirs` keeps
the folders that hold one. The server, docs-lint (every `wave_lint_lib`
enumerator, including `_collect_wave_state`, `check_closed_wave_requirements`,
`check_wave_docs`, `check_prepare_council_verdict`, and
`check_prepare_council_roster_evidence`), memory backfill, memory supply,
lifecycle-id minting, commit provenance, and the review-policy upgrade planner all
enumerate through it, and no module discovers wave records by enumerating the
waves root itself with `iterdir`, `rglob`, or a `*/wave.md` glob of its own;
spec lookup (`_resolve_change_doc_matches`) and the docs-lint and gardener
corpus walks stay recursive over the roots by design, because they look for
documents, not for wave folders. A wave id at two paths is
`ambiguous_wave_id` from docs-lint and from every lifecycle tool that resolves a
wave (`wf_current_wave`, `wf_list_waves`, `wf_prepare_wave`, `wf_add_spec`,
`wf_review_event`, `wf_close_wave`, `wf_pause_wave`, and the rest), and no
lifecycle mutation proceeds on it. A tool invocation walks at most once:
`McpRepoCache.list_waves_cached` performs the walk, keys the cache on the
directory fingerprint, `layout_constants()`, and the discovered paths, and threads
the result as `wave_dirs` to `list_waves` and the record lookups.

The standalone `graph_call_census.py` diagnostic is an explicit exception: in its
own process, it uses stdlib SQLite to inspect relational graph rows in one
read-only transaction without loading the runtime or vector extension. It is
not a serving path and must not open a second SQLite library inside an existing
runtime process. It confines the database and required existing WAL sidecars to
the selected repository, refuses missing sidecars rather than creating them,
and closes its connection explicitly. It does not repair, migrate or publish data.

`setup_readiness.py` is a second diagnostic exception, with a distinct ownership
contract: the parent uses only stdlib metadata and never imports SQLite or the
vector runtime. At most one isolated `-I -S -B` child inspects exact relational
metadata in a read-only, query-only transaction. Normal SQLite WAL/SHM coordination
is allowed; application-data writes, checkpoints, recovery, migration and explicit
sidecar cleanup are not. Failed or inconsistent observations are indeterminate.
The child deadline does not promise a global deadline for parent filesystem reads.
`setup_requirements.py` owns the shared dependency declarations and setup CLI
grammar used by setup and the assessor; metadata inspection must not activate the tool environment or execute
its `.pth` files. Advisory stamps never replace live compatibility and ownership checks.
The same holds for its consumers that run before activation: `wf setup --check`,
MCP startup, and the Claude Code session-start hook, whose body is composed without
the tool-environment bootstrap and writes no framework bytecode. MCP startup's
dependency install (wave `1zfd9`) keeps this: `setup_index`, `setup_requirements`,
`runtime_lock` and `process_info` are imported before activation because each imports
only the standard library at module level, the installer runs
as a child process targeting the tool environment's interpreter, and the parent never
activates the tool environment to install.

`lifecycle_lock` imports `record_paths` (and through it `vocabulary_profile`) since wave `1zv8c`: lock acquisition scans the record roots for links to the lock, so the record layout now sits inside the lock primitive. It reads the layout through `unvalidated_record_roots`, never `load_record_roots`, so a layout error is never reported as a lock refusal. `runtime_lock` stays stdlib-only because it is imported before the tool environment is activated; the shared lock-path predicate `runtime_lock.is_runtime_lock_path` lives there for that reason, and the server reaches it through `lifecycle_lock`, so an MCP reload never purges the module that holds the in-process lock registry.

`sqlite_storage_migration` may load the pinned legacy reader only during supported
setup- or upgrade-owned conversion. Its durable receipt records recovery and cleanup progress;
the existing build epoch remains publication authority. Graph participates in the shared publication transaction. Memory retains
separate persistent ownership.

## Index compatibility ownership (wave 1xxc9)

`index_compatibility.py` owns stdlib-only classification, typed refusals and
producer source identity; it does not own migrations or create connections.
Ordered revisions come from producer declarations. Opaque model/FTS identities
retain their selection/integrity contracts and are never sorted as versions.
Writer owners invoke compatibility under the stable SQLite write snapshot before
mutation, preserving the existing epoch CAS and publication transaction. A
preflight alone is insufficient for a worker prepared before newer publication.
The upgrade owns first-hop host coordination through `index_guard_handoff`,
separate from the storage conversion receipt; incoming code cannot protect
already-loaded unprotected hosts without the confirmed fresh-CLI handoff.

The incoming `upgrade_extensions.post_preflight` gates protocol compatibility first, then privately loads the standard-library-only `review_plan_prompt_check` from the verified pack; it does not load the incoming renderer against installed siblings. The renderer shares the exact classifier/profile table but keeps its contained identity reader. Prompt refusals precede checkpoint, extraction and policy/wave mutation. The current runner releases its existing outer lifecycle/publication transaction on the hook's exit-3 path and cleans only its separately verified staging copy; no second transaction exit is introduced. The checker participates in the framework module roster and setup source identity without becoming a mandatory protocol-census module.

The hook also invokes the installed docs linter as a read-only child with bytecode disabled and calls the incoming Markdown control-character scan in a separate child. The incoming scan has package dependencies. Its loader isolates those imports from the installed runner.

Index-guard retention consumes the existing `sqlite_storage_migration.restart_command` API without changing storage restart semantics. `contained_files` owns descriptor reads and identity-checked deletion; the upgrade checkpoint owns the single recovery archive's root/token/target/locator/identity/hash binding and terminal lifetime. The resume resolver validates this binding before loading archive code and never replaces it with discovery. Terminal cleanup finalization precedes archive resolution and index recovery backstops, requires completed fatal obligations, and uses the existing lifecycle/publication transaction rather than introducing another archive/cache service. Exact reviewed ownership comparisons participate in the existing identity-boundary census; unlisted comparisons still fail that census.
