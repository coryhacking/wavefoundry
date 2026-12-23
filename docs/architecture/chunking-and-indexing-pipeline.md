# Chunking and Indexing Pipeline

Owner: Engineering
Status: active
Last verified: 2026-12-23

This document describes how Wavefoundry builds and maintains its search indexes. It covers
every stage of the pipeline: file discovery, change detection, chunking, embedding, and
storage. The intended audience is a developer who is new to the system.

---

## Overview

The embedding stage may reuse a [qualified Tensorwell service](embedding-model.md#optional-tensorwell-execution-wave-20nju),
including for small incremental builds. It still follows the existing precision policy.
The adapter validates a complete operation before yielding vectors, so failure cannot
publish a partial service batch or mix it with a different local precision. Corpus
selection, chunking, prepared updates and atomic index publication are unchanged.

Each semantic build emits bounded `embedding_execution` start/terminal records
on stderr. A parent MCP build identity associates children with the requested job;
each indexer invocation has its own pass identity. The records aggregate accepted
embedding inputs by docs/code layer and provider, with logical Tensorwell request
counts scoped to the consuming calls. Existing incremental semantic workers receive
the build observation context explicitly, so sharing a model does not share credit.

The existing build-log/stat path carries these observations into `index_build_status`.
It rejects stale, conflicting or incomplete attribution instead of inferring execution
from an ONNX banner, log timestamp or daemon counters. Accepted inference and index
publication are separate: failed attempts may consume requests, while earlier
successful provenance is preserved. No-op activity is zero and legacy activity is
unknown. This adds no model probe, corpus walk, vector identity change or telemetry
history. See [embedding observations](embedding-model.md) for counting limits.

```
Repository files
      |
      v
  walk_repo()           -- respects .gitignore / .wavefoundryignore
      |
      v
  Filter                -- prefix filters; the `.wavefoundry/` blanket is excluded
      |                    (framework seeds + README fold into the docs table)
      v
  Project index         -- /.wavefoundry/index/   (docs + code tables)
      |
      v
        _detect_changes()     -- stat cache, then SHA-256 on cache miss
                |
                v
          Chunking             -- markdown, rst/adoc, code, plain-text, notebooks
                |
                v
          Provider selection   -- CUDA, verified CoreML, named secondary provider, or CPU
                |
                v
          Embedding            -- docs/code models; 384-dimensional vectors
                |
                v
          SQLite publication   -- one transaction: canonical chunks, FP32 vectors,
                                  external-content FTS and semantic bookkeeping
                                  (chunk delta or full layer replacement)
                |
                v
          Search               -- exact cosine scan + FTS5 BM25
```

---

## The Project Index

Wavefoundry maintains a **single** project index database at
`.wavefoundry/index/index.sqlite`. It contains separate docs/code canonical chunk,
FP32 vector and external-content FTS table families and, since wave `1xny6`, the code
graph, its per-file extraction and merge state, communities and analysis — all in the
same file.

There is no separately built or shipped "framework" index. Before wave `1p4ww` the framework
seeds/docs were embedded into their own layer at `/.wavefoundry/framework/index/` and packaged in
the distribution; that layer was **eliminated** (ADR `1p4xx`). Distributions now ship framework
**source only**, and the framework's seeds + top-level `README` are **folded into the project
`docs` table** at setup/upgrade (this is the `WALKER_VERSION` 6 change) so the framework methodology
is searchable from any consumer project. Any leftover `/.wavefoundry/framework/index/` from an old
install is a deprecated artifact that the upgrade removes.

The rest of `.wavefoundry/` (framework scripts, operational docs, dashboard, install/release) is
framework-internal and excluded from a consumer project's index by default. The Wavefoundry
repository's own self-hosting case re-includes the framework subpaths it needs (e.g.
`.wavefoundry/framework/scripts`) via `indexing.project_include_prefixes` in
`docs/workflow-config.json`.

---

## Index Update Triggers (Entry Points)

The pipeline described in the stages below is initiated from several distinct entry points. They
fall into four groups; all of them ultimately run `build_index` — directly or via a spawned
`indexer.py` / `setup_index.py` process — and all coordinate through the single build lock described
in **Build Coordination** below.

### Operator / CLI (explicit, foreground)

- **`wf setup` / `wf update-indexes`** → `setup_index.py` `main` → dependency ensure, model prewarm,
  then `build_index`. Docs, code, and graph build in the foreground by default. `--background-code`
  builds docs/graph first and detaches code; `--background-docs` builds code first and detaches docs.
- **Direct indexer CLI** — `python3 .wavefoundry/framework/scripts/indexer.py --root <root>
  --content {docs|code|graph|all} [--full]`. The low-level build entry a manual full rebuild uses.

### Upgrade

- **`wf_upgrade` phase 4** (the `upgrade_wavefoundry.py` index phases) invokes `setup_index.py`
  for the semantic rebuild and graph refresh. It auto-escalates an incremental update to a full rebuild
  when `CHUNKER_VERSION`/model or `GRAPH_BUILDER_VERSION` advanced.

### MCP — explicit

- **`index_build`** spawns `indexer.py` for a deterministic docs / code / graph
  build · update · rebuild.
  The detached build runs verbose and writes `.wavefoundry/logs/project-index-build.log`;
  `index_build_status` reports its last line as `progress`. Graph extraction logs
  `graph extraction progress` every 250 code or doc files, and `GraphIndexSession.finalize`
  logs a `graph finalize` line as each phase starts, so the last line names the running
  phase (wave `212ym`).

### Automatic / reactive

Two index-refresh triggers are **reconciled** (wave `1p9am`) so they never churn the index on top of
each other: a prompt **turn-end** trigger and a slow **quiet-period safety net**.

- **Post-edit hook → turn-end reindex (primary).** On an index-worthy edit the rendered post-edit hook
  **marks a `reindex-pending` sentinel** (`indexer.mark_reindex_pending`) and does **not** spawn a
  reindex per edit. At **Stop**, Claude Code and Codex schedule a detached worker for pending work.
  Under the refresh lock it renames the marker to `stop-refresh.inflight`, runs one incremental
  `indexer.py --content all` build and removes only that claim on success. The next Stop retries
  an abandoned claim. When neither marker exists, Codex checks freshness in the background
  and builds only on confirmed staleness. Hosts without a turn-end hook
  (Cursor/Copilot/…) consume the marker under a long leading-edge debounce
  (`HOOK_REINDEX_DEBOUNCE_SECONDS`, 45 s). Trade-off: mid-turn semantic search sees the pre-turn index
  until the turn ends (agents read their own just-written files directly).
- **In-session staleness monitor → quiet-period safety net.** The MCP server's daemon thread
  (`_start_staleness_monitor` → `_maybe_refresh_if_stale`) polls every ~20 s but only *acts* once the
  repo has been quiet for the **quiet-period** (`indexing.monitor.quiet_period_seconds`, default 300 s):
  it defers while a `reindex-pending` marker is fresh (the turn-end hook owns the next reindex) and for
  `quiet_period` seconds after the last build's `ended_at`. It fires only for drift the turn-end path
  missed — external (non-agent) edits, a turn that ended without the `Stop` hook flushing, or a
  non-Stop host — so it never competes with active editing. Before classifying persisted
  `background-refresh.json` state as active, the monitor non-blockingly reaps MCP-owned POSIX
  children and validates unregistered PIDs with the indexer's zombie/PID-reuse-safe process
  classifier. A completed child or recycled unrelated PID therefore cannot suppress the next
  eligible refresh after MCP reload; a genuine builder or held build lock remains single-flight.
  The recovery spawn passes `--content all` explicitly—`indexer.py` defaults to docs-only—so one
  project refresh converges both docs and code semantic layers.
  `index_health.data.background_monitors.index` exposes configured/alive state and the bounded last
  stale/trigger/reason decision. The lock object from `index_build_status` remains the authority for
  whether a build is running.
- **MCP mutating tools → background project refresh** — most doc-writing wave-lifecycle tools
  (`wf_new_*`, `wf_add_spec`, `wf_set_handoff`, prepare / pause / review / close / reopen,
  docs gardening) call `_trigger_background_index_refresh_for_paths` → `_start_background_index_refresh`
  after they write, launching a detached project reindex.
- **First-query lazy auto-rebuild** — a query that hits a stale or missing graph (e.g. a version bump
  the upgrade's graph phase did not cover) triggers an in-process rebuild on first access
  (`graph_query` auto-rebuild coordination). This is a safety net, not the primary path.

### Not a trigger (by design)

The **dashboard watcher** is **read-only**: it watches files only to *display* index staleness and
deliberately never initiates a build (`dashboard_server.py`). It imports the indexer module solely
for the staleness *check* (`project_index_inputs_stale`), never `build_index`. All reindexing is done
by the CLI, upgrade, MCP, and hook paths above.

## Build Coordination (single-lock lifecycle)

Every entry point above coordinates through one **whole-index build lock**
(`.wavefoundry/index/index-build.lock`, `indexer._index_build_lock`) so concurrent triggers never
corrupt the index or run two builds at once. The pattern:

- **The OS lock is the authority.** Acquisition takes a **record lock** (POSIX) / **`msvcrt`
  byte lock** (Windows) on a single **sentinel byte** (kept off the byte-0 metadata so the JSON stays
  readable while held); it is released automatically when the holder exits, even on a crash. A second
  builder that finds the lock held fails fast with `IndexBuildAlreadyRunning`. On Linux and macOS
  (64-bit, x86_64 or arm64) the record lock is an open file description (OFD) lock (wave `1zxnz`),
  which an unrelated open and close of the file in the holding process cannot release; OFD and classic
  `lockf` locks exclude each other, so an older builder still using `lockf` stays excluded. Elsewhere,
  or when the kernel or filesystem rejects OFD as unsupported, the acquire falls back to `lockf`.
- **Status tests the lock non-destructively.** `index_build_status` reports an authoritative
  `held` by *testing* the OS lock (POSIX `fcntl` `F_GETLK`, which queries without acquiring, or a
  momentary non-blocking `msvcrt` acquire on Windows), never by inferring from the lock file's presence. Read
  `lock.held`, not the file. The kernel reports an OFD holder with no pid (`-1`), so the probe then
  returns no holder pid and `lock.owner_pid` comes from the lock metadata; a `lockf` holder's pid is
  still reported by the kernel. The `struct flock` layout the probe packs is owned by `runtime_lock`.
- **A hold by the server process is answered from memory (wave `1za2y`).** A classic POSIX record lock
  (the `lockf` fallback) is released when its holder closes *any* descriptor of the file, and `F_GETLK` never reports the
  caller's own lock, so while the MCP server itself holds the lock (the `fts` rebuild, `index_optimize`)
  no code in that process may open the lock file. `_index_build_lock` records the hold in a
  process registry in `runtime_lock` (which an MCP reload reloads in place, state preserved, with its
  exception classes kept) as part of acquiring,
  under a re-entrant guard that every in-process reader also takes while it checks the registry and
  opens the file; status then reports `held: true` with this process as owner. A second acquire in
  the same process is refused with `IndexBuildAlreadyRunning` before the file is touched.
- **The lock file is a durable "last owner" breadcrumb, reclaimed lazily — not deleted on exit.** The
  metadata file (owner PID, `started_at`, `cmdline`, and `ended_at` written best-effort on a clean
  exit) is never unlinked, neither when a build finishes nor when the next build finds it stale: the next
  acquire locks the same file and rewrites its metadata in place (`classify_index_build_lock_owner` only
  decides whether to log a stale reclaim). Deleting a carrier would race a process that has just locked
  that inode, letting a third process lock a fresh file alongside it (wave `1za2y`). This is crash-safe: a hard-killed build can never leave a permanently-blocking
  lock. **`ended_at` distinguishes a clean finish from an interrupted build** — its absence (with the
  lock not held) means the last build was killed and the index may be partial.
- **Detached background builds are reaped.** The long-lived MCP server launches its reactive background
  builds detached (`start_new_session` on POSIX), which does **not** reparent them — so a finished build
  would linger as a zombie until the server exits. The server therefore tracks the PIDs it launches and
  reaps the finished ones on the next spawn. Short-lived launchers (the CLIs, the host-spawned post-edit
  hook) do not need this: their children reparent to init, which reaps them.

All process-state / command-line probes run through the windowless subprocess helper
(`subprocess_util.isolated_run`), so no console window appears on Windows — under either cmd or
PowerShell — and reaping is POSIX-only (Windows detached processes do not create zombies).

---

## Stage 1: File Discovery

`walk_repo(root)` walks the repository tree and collects every file that is not excluded by
`.gitignore` or `.wavefoundryignore`. Inside the walk, the consolidated exclusion layers apply in
order (the authoritative story is the "CORPUS EXCLUSION STORY" banner in `indexer.py`, wave
`1wfsl`/`1wfsn`): hardcoded and dot-directory pruning, exact-path exclusions, the
machine-authority path predicates (per-wave `events.jsonl` ledgers, memory-archive bodies, the
committed secret-scan findings ledger), prefix exclusions, the name layer (exact generated
filenames plus the `*.min.js`/`*.min.css` suffix patterns), the binary and generated extension
sets, the content sniff, and the ignore/size-cap checks. The per-project
`indexing.walk_reinclude_filenames` key in `docs/workflow-config.json` (default empty; exact
filenames, no paths) restores names from the NAME layer only — it never overrides the extension,
sniff, or machine-authority layers. After the walk, two filters narrow the list:

1. **`_filter_by_prefixes`** — keeps only paths that start with a configured
   `include_prefixes` list. This is the primary mechanism for telling Wavefoundry which
   directories belong to docs vs. code.

2. **`_filter_project_index_excludes`** — applies the `.wavefoundry/` blanket exclusion so
   framework-internal files (scripts, operational docs, dashboard, the deprecated
   `.wavefoundry/framework/index/`) do not enter a consumer project's index. Framework seeds and
   the top-level `README` are the deliberate exception — they fold into the `docs` table. A project
   can re-include specific framework subpaths by setting `indexing.project_include_prefixes.docs`
   or `indexing.project_include_prefixes.code` inside `docs/workflow-config.json` (this is how the
   self-hosting repo indexes its own `.wavefoundry/framework/scripts`).

The output of this stage is two lists of absolute file paths — one for docs files and one for
code files — for the single project index.

**Operational evidence (wave `2087n`, `20aqf`).** `operational_evidence.py` discovers
live and archived records through `record_paths.py`, including configured nested layouts.
Only descendants of each discovered record's immediate `evidence` or `evidence-*`
directories are omitted from docs/code discovery, explicit `files=` inputs and graph
extraction. Wave summaries, admitted specs, eligible source and curated proof outside
those directories retain their existing eligibility. An unrelated directory named `evidence`
has no effect. This retrieval-only predicate is separate from `machine_authority.py`;
`code_read` and typed review-history access retain their files and ledger access.
Missing/unreadable configured record roots or unlistable wave folders carry their prior
indexed paths through the existing unreadable-path protection instead of proving deletion.

**Hard size guard (wave 1p5c4).** During the walk, any file whose size exceeds
`indexing.max_file_bytes` (default 5 MB) is skipped entirely — never read, never parsed — and
logged once. This stops a pathologically large file (e.g. a multi-GB SQL backup) from being read
into memory and handed to tree-sitter, which would spin the indexer. A separate, smaller
**tree-sitter parse cap** (`indexing.max_treesitter_parse_bytes`, default 2 MB) is published to
the chunker and graph extractor via `WAVEFOUNDRY_MAX_TS_PARSE_BYTES`: a code file over that cap is
still indexed as plain-text chunks but skips the AST parse, degrading to the regex/line fallback
instead of spinning. Set either key to `0` to disable that cap.

For **graph extraction**, a file in the window between the tree-sitter parse cap and the walk cap no
longer contributes zero nodes (which left a silent hole — everything importing an oversized
generated/vendored file dangled to `external::`). It degrades to a bounded **line-scan tier** (wave
1p9q6): a whole-file, AST-free, comment/string-masked, line-anchored scan that recovers the file's
imports and top-level definitions only (module node + definition nodes + `defines`/`imports` edges,
every node marked `extraction: "line_scan"`), at `EXTRACTED` confidence. It emits no `calls`/`reads`
edges — a line scan cannot resolve those faithfully — but its definitions do participate as
cross-file resolution candidates (binding inbound references and correctly forcing twin-refusal). The
scan is single-pass with a per-line length guard and a whole-file scan-byte ceiling
(`WAVEFOUNDRY_MAX_LINE_SCAN_BYTES`); past the ceiling it degrades to a logged skip. Per-file counts
(`line_scan_defines`/`line_scan_imports`/`line_scan_skipped`) land on the module node with a verbose
build-log line — mirroring the SQL ERROR-region recovery convention (wave 1p9qe).

### SQL graph extraction and retry

File extraction and `sql_statement_references` share an explicit work stack in
`_sql_analyze_program`. The stack carries traversal through expressions and nested
statement dispatch, so long chains of `AND` predicates and nested queries do not
consume a Python call frame per level. The parser and file size limits above still
apply. The analyzer can still recover references around syntax errors.

If parallel extraction fails, the indexer retries serially. A persistent failure
such as `SQL graph extraction failed for 'queries/report.sql' (RuntimeError)`
identifies the stage, repository-relative path and exception type without exposing
SQL text. Setup stays incomplete and the last published graph remains intact.

After correcting the cause, rerun `wf setup` from the repository root. The indexer
retries the failed file even if its contents are unchanged because it never caches
the failure as an empty extraction. Leave the existing index in place.

---

## Stage 2: Change Detection

Running a full embed-and-store cycle on every file at every build would be slow. The change
detection step determines which files actually need to be re-processed.

`_detect_changes(files, root, old_meta)` applies a two-stage filter:

### Stat cache (cheap)

For each file, the OS-level metadata is compared against the values stored in the index-state
store's build bookkeeping (wave 1sed7 — formerly `meta.json`) from the previous build: `mtime` (modification time), `size`, and `inode` number. If all
three match, the file is considered unchanged and is skipped without reading its contents.

### SHA-256 hash (on cache miss)

If any stat field differs, the file is read and hashed with SHA-256. The hash is compared
against the stored value. The file is only marked as changed if the hash also differs. This
handles cases where mtime is updated without the content actually changing (for example, a
`git checkout` or a `touch` command).

### Results

`_detect_changes` returns three sets:

- **`changed_paths`** — files whose content has changed (new hash differs from stored hash)
- **`removed_paths`** — files present in the old metadata but missing from the current file list
- **`current_file_meta`** — updated stat+hash records for all current files

From `changed_paths` and the old metadata keys, two further sets are derived:

- **`added`** = `changed_paths` minus the set of previously known paths (new files)
- **`updated`** = `changed_paths` intersected with the set of previously known paths

### Per-layer change detection (wave 1sc7c)

The stat cache and hash walk above produce the WALK state (the store's build bookkeeping), but since
wave 1sc7c the walk hash is not what decides semantic re-processing. Each semantic
layer (docs, code) keeps its own **last-embedded hash per path** in the index-state
store's `layer_path_state` table, and a build re-processes a path for a layer only
when the current walk hash differs from that layer's own record — scoped to the
layer's eligibility set.

Why: content-scoped builds share one walk, so a docs-only build used to stamp a
changed code file's fresh hash into the walk state without embedding it, and every
later code build then saw "unchanged" — the code index froze at the last full build
on any repo whose automatic reindex was docs-scoped (all hook-enabled repos were).
Per-layer records retain the skipped layer's change signal for the next update.

Use explicit `index_health` to verify readiness. It shares the search diagnostic's
default eligibility rules and also checks the paths of retained chunks. If an
optional source such as an indexed test loses its digest, the lightweight search
diagnostic can report current while explicit health still flags the source.
Explicit health hashes files once and compares that walk with both the shared inventory
and each published layer's processed hashes. A code-only build can record a new
document digest in the inventory while the docs layer still serves the previous
text. The document stays stale until that layer catches up. Different publication
generations alone do not imply stale content. Legacy inventory-only stores keep
their broad comparison. The check does not schedule a build.

Run an incremental update covering the stale layers, then check health again.
Repeat any original `--include-tests` or `--include-generated` options to keep
the same scope. Partial builds retire hashes for deleted content alongside
the last stored rows. An update also clears leftover hashes for confirmed
deletions from older builds. Unreadable paths and retained rows stay protected.

**Eligibility per layer** (one corpus definition under every scope): the code layer
covers files under the code include-prefixes that pass the source filter
(tests/generated excluded unless `--include-tests`/`--include-generated`; known
extensionless code names like `Makefile`/`Dockerfile` included). The docs layer
covers the docs include-prefixes **plus the entire code corpus** — every code
chunker emits `kind="doc"` docstring/comment chunks that live in the docs table
(dual-output files), so a changed code file is a docs-layer change too. A
dual-output file changed for only one layer updates only that layer; the other
stays queued, never erased.

**Commit ordering and healing:** a layer's hashes commit in the same SQLite
transaction as its canonical chunks, vectors and FTS changes. A failed transaction
leaves the layer stale for retry; vectors are reused by chunk content hash. An EMPTY layer state — fresh
store, store schema bump, or a repo upgraded from before this scheme — reads as
"everything eligible is stale": the first build runs one rechunk pass with vector
reuse and converges, which is also the automatic heal for repos whose code index
was frozen by the old behavior. Reaped paths (eligibility narrowing, corpus
migration) drop their layer records so re-widening re-indexes them; reaps are
recorded in the persisted store log.

### Version-triggered convergence

Version differences trigger convergence, but they do not all require new embeddings:

- An embedding-model name/version mismatch within the same precision class forces a full rebuild and re-embed. A recognized `full`/`int8` precision change instead requires an explicit full request; an ordinary update refuses before embedding or changing the published epoch, including when an untouched sibling would cause scope expansion.
- A `WALKER_VERSION` mismatch (currently `"17"`) normally forces a full rebuild because the
  eligible file set may have changed. The exact `16` → `17` operational-evidence removal
  transition is selective: unchanged published model/precision/fingerprint, chunker and
  recorded corpus options/input hashes allow reuse. The complete walk derives actual removals
  from prior path state and converges extant semantic layers before recording walker currency.
  Unknown policies, changed options/configuration, independent model/chunker incompatibility
  and explicit rebuilds keep their existing recovery. Removed vectors, FTS, layer hashes and
  graph state publish consistently; unchanged eligible source is neither embedded nor
  extracted. Required graph membership/community analysis is separate recomputation.
  The Python build result reports removed path count and whether communities recomputed;
  this is a bounded one-time transition, not a universal upgrade-speed guarantee.
- A `CHUNKER_VERSION` mismatch (currently `"42"`) selects `rechunk_all`: every eligible file is
  reprocessed into the new chunk shape, while content-identical chunks reuse embeddings by hash.
  Versions `40` and `41` (wave `1wpif`, `1wngv`) are such boundaries: `40` changed flat-emitter
  collision-group ids and spliced-prose window ids/coordinates; `41` corrects two stored
  coordinate classes — table row-group parts now carry the lines of their own rows instead of
  the table head's, and rst/adoc preamble sections number their body from its true first source
  line instead of 1. Consumer indexes need the one-time `rechunk_all` pass before the identity
  and citation repairs take effect; non-colliding ids are preserved and unchanged chunk text
  keeps its vectors.
  Version `42` (wave `1xa00`, `1x81x`) keeps complete table rows with their headers,
  compacts generated header copies, and removes source-less mapped windows. The next
  index update re-chunks eligible files; with model and walker unchanged, only new or
  changed chunk text needs embedding.

Both full rebuild and `rechunk_all` bypass ordinary per-file change detection; only the former
necessarily recomputes every vector.

---

## Stage 3: Chunking

Chunking converts a file into a list of small, semantically coherent text units. Each unit
carries enough context to be useful as a standalone search result.

Implementation lives in `.wavefoundry/framework/scripts/chunker.py`. The indexer calls
`chunk_file(content, rel_path)` and routes each chunk to the `docs` or `code` layer
by `kind` (see below). Both layers share `index.sqlite`, with canonical
`chunks_docs` / `chunks_code` rows and keyed vector and external-content FTS tables.

### Chunk metadata

Every chunk includes:

| Field | Purpose |
|-------|---------|
| `text` | Embedded and searched (may be collapsed for very large symbol bodies) |
| `path` | Repo-relative source file path |
| `kind` | Routes to docs vs code table and signals chunk role |
| `section` | Breadcrumb, e.g. `file_stem > ClassName > method` |
| `language` | Canonical language name for `code_search(language=...)` (code paths) |
| `lines` | 1-based `(start, end)` line range in the source file |
| `id` | Stable key, e.g. `path::QualifiedName` or `path#L10-L80` |
| `chunk_hash` | Index-row fingerprint for fields that affect retrieval semantics; used for chunk-level vector reuse |

**Chunk kinds:**

| `kind` | Index layer | Typical source |
|--------|-------------|----------------|
| `doc` | `docs` | Markdown, reStructuredText, and AsciiDoc prose sections (rst/adoc since wave `1wfsl`, `1wfsm`), docstrings, HTML/XML element text |
| `doc-summary` | `docs` | One file-level summary per markdown doc |
| `doc-code` | `docs` | Fenced code blocks, rst code-directive bodies, and adoc listing blocks extracted from documentation files (wave `1wik9`, `1whup`; file-pass-scoped ordinal ids), standalone Mermaid/PlantUML/Graphviz-DOT diagram files as one title-or-stem-breadcrumbed unit each (`1whuq`), notebook code cells (wave `1wl7u`, `1wh1b`; `#cell-N` ids, outputs unindexed), plus drawio/excalidraw extracted-label units (wave `1wl7w`, `1wl7v`; per-page/per-board, raw serializations never indexed); breadcrumbed text, code size cap |
| `seed` / `prompt` | `docs` | Framework seeds and `docs/prompts/` (special markdown rules) |
| `code` | `code` | Source declarations, config blocks, Makefile rules |
| `code-summary` | `code` | File-level symbol list + module comment (many languages) |

### Dispatch (`chunk_file`)

`chunk_file` selects a chunker from the file extension and path (seeds, prompts, design JSON,
extensionless `Makefile`, secrets files, etc.). For most code extensions the order is:

1. **Tree-sitter** — if the grammar is installed and parsing succeeds
2. **Regex / AST fallback** — language-specific regex chunker or Python `ast`
3. **Line window** — `chunk_line_window` (120-line windows, logical break points)

Tree-sitter grammars are **optional at runtime**: missing wheels log a one-time warning per
language and step down to regex or line-window chunking. `setup_index.py` lists all grammar
packages in `REQUIRED_IMPORTS` so a normal install pulls them into the tool venv.

### reStructuredText / AsciiDoc chunking (`chunk_rst` / `chunk_adoc`, wave `1wfsl`, `1wfsm`)

Pure-prose documentation formats section-chunked like markdown, emitting doc-kind chunks with
breadcrumb section labels (the measured `1p4w9` lever). rst titles are recognized by
underline/overline adornment under docutils' load-bearing rules (column-0, blank-line-preceded,
underline at least title-length — so mid-paragraph separator rows and indented literal-block
adornment never split); adoc titles by `=`-run prefixes outside delimited blocks. Code
directives (`.. code-block::` etc.) and `[source]`/listing/literal blocks extract as
`doc-code` chunks routed to the docs table (wave `1wik9`, `1whup` — previously code-kind,
which the per-table eligibility gate dropped from both tables); media/table directives drop; admonition bodies stay prose; unrecognized structure
degrades to larger plain-prose chunks — never to file exclusion. Bounded framework-internal
parsing, no docutils/asciidoctor dependency. Markdown output is byte-identical
(differential-pinned against the pre-change chunker in `MarkdownDifferentialTests`).

### Diagram-file chunking (`chunk_diagram`, wave `1wik9`, `1whuq`)

Standalone hand-authored diagram files — Mermaid (`.mmd`/`.mermaid`), PlantUML
(`.puml`/`.plantuml`), Graphviz DOT (`.dot`/`.gv`) — chunk as ONE docs-routed `doc-code`
unit each: a breadcrumb line from the declared title (mermaid frontmatter or `title` line,
plantuml `title` directive, the DOT graph identifier) or the file stem, followed by the raw
diagram source. Node/edge labels are the retrieval value and the raw source already contains
every label, so there is no diagram parsing. Registration is chunker-only: the extensions
never join `_KNOWN_TEXT_EXTENSIONS` (that registration bypasses the content sniff, and
`.dot` has a binary Word-template namesake the sniff excludes), so walk behavior is
unchanged. Oversized sources split through the universal guard; empty files emit nothing;
unrecognized structure degrades to stem-breadcrumbed text. Tool-generated formats get
LABEL EXTRACTION (wave `1wl7w`, `1wl7v`, superseding both walk exclusions at
`WALKER_VERSION` 15): `chunk_drawio` emits one `doc-code` unit per `<diagram>` page
(breadcrumb from the page name, or the file stem for auto `Page-N` names; labels from
`mxCell` `value` and `object`/`UserObject` wrapper `label` attributes with a two-layer
HTML decode; the canonical compressed save inflates through a bounded `decompressobj`
seam capped at `DRAWIO_MAX_INFLATED_BYTES` per page, so a decompression bomb degrades
to zero chunks) and `chunk_excalidraw` one text-and-frame unit per board
(`originalText` preferred, `isDeleted` ghosts and empty strings skipped, the `files`
blob never read). Degenerate inputs emit ZERO chunks — a recorded departure from the
hand-authored family's raw-source degrade, because these serializations are machine
noise; ambiguous extensions (`.d2`, Structurizr `.dsl`) are out by decision.

### Markdown chunking (`chunk_markdown`)

Markdown files are split at heading boundaries, not at a fixed character count.

1. **Primary heading detection** — `_detect_primary_heading_level` scans the document. If
   any `##` headings exist, `##` is used as the split boundary. Otherwise `###` is used.

2. **Section splitting** — each top-level section becomes one chunk. The document's H1 title
   is injected into every chunk's text so that embeddings carry document-level context even
   when the chunk comes from the middle of the file. Section ids are slug-based
   (`{path}#{slug}`); duplicate-titled sections gain repeat-only file-pass ordinals (wave
   `1wl7u`, `1wh1b`): the first occurrence keeps its bare id, the k-th repeat gets `~k`
   via `_dedupe_id_base` — `~` is outside the `_slugify` alphabet, so no literal heading
   can forge the shape (a bare `-N` tail is a legal slug: a `Setup 2` title emits
   `#setup-2`). This covers the section, H3-split, and line-window id bases in markdown,
   the shared rst/adoc `_emit_prose_sections` ids, the HTML/XML regex-fallback ids, and
   the tree-sitter markup path's `{slug}-L{start}` ids (same-line sibling elements in
   compact/minified HTML share a start line — the CODE-DEL-1 delivery repair);
   previously duplicate ids collapsed silently (last-writer-wins) in the id-keyed delta
   planner and the sqlite chunk registry. Fence ids keep their raw slug base (already
   unique via the file-pass fence counter).

3. **Sub-section splitting** — long sections that contain `###` sub-headings are split
   further, subject to a length threshold. This prevents very long sections from producing
   oversized chunks.

   Oversized-prose coordinates are splice-aware and absolute (wave `1wpif`, `1wngv`):
   fenced code is character-spliced out of a section before line-windowing, so windows used
   to renumber from 1 inside the slice and every window after a fence miscited. The markdown,
   rst, and adoc section emitters now map each surviving prose line back to its one-based
   absolute source line (`_spliced_line_numbers`), window ids/ranges use those numbers, and
   each doc-family chunk carries a process-local `Chunk.line_map` (None entries mark
   generated breadcrumb/separator lines) that the universal oversize guard
   (`split_large_chunks`/`_line_wrap_chunk`, including the pipe-table decomposition)
   consumes.

   Table decomposition treats the normal 2,000-character documentation limit as a
   grouping target for every recognized table run in a section: every row-group chunk
   retains at least one complete data row with
   its header and separator, even if that unit exceeds the target (version `42`, wave
   `1xa00`). The dispatcher never line-wraps a decomposed table group. When a header
   remains at or above the target after compaction, it is emitted once with all complete
   rows; repeating that irreducible header per row would make output grow quadratically.
   A small table beside a large prelude or postlude still takes the table route.
   Surrounding prose stays subject to the universal limit: it remains on the
   first or final table group when the combined chunk fits and otherwise line-windows into
   separate source-mapped chunks before, between, or after tables. Later table runs receive
   deterministic table-qualified IDs instead of being line-wrapped as ordinary postlude. When copied
   context exceeds half the target, later groups compact header padding and separator
   hyphens while preserving escaped pipes and alignment colons; the first source-bearing
   header stays verbatim. Stored row integrity does not expand the embedding model's
   token budget.

   Markdown sectioning preserves an oversized H2/H3 body containing a recognized pipe
   table until this universal table-aware pass. Table-free oversized sections retain the
   ordinary 120-line fallback; fixed windows must not sever later rows from their header.

   Non-table mapped wrapping discards all-generated windows before deriving part totals,
   labels and IDs, including entirely generated inputs. Every source-bearing character
   fragment survives. Unmapped wrapping retains its existing output.

   **The coordinate contract, precisely** (chunker `41`, delivery repair): a chunk's `lines`
   is a contiguous **one-based absolute** range that **contains** its source-derived payload.
   Exactness is scoped by chunk class:

   - A **whole section** keeps its section span — the heading line through the section's last
     line — so the range legitimately covers content the chunk text does not repeat.
   - An **oversized-section window** and a **table row-group part** carry the **minimal**
     contiguous span containing their own payload. A window straddling an excised block
     (fence, rst code directive, adoc listing) carries the minimal span containing its
     payload, which necessarily spans the excised lines a single contiguous range cannot
     exclude.
   - **Generated context is never counted as source text**: the injected breadcrumb, the
     splice artifact left where a fence was removed, and the table header that a row-group
     part after the first repeats for column context all map to `None` in the line map, so
     they never anchor a range. A row group's range is therefore exactly its own rows, plus
     any fitting prelude on the first part or postlude on the final part.

   `ChunkCoordinateContractTests` enforces this as a census over every markdown, rst, and adoc
   file in the repository: each prose chunk is classified exact / minimal-superset / wrong,
   and wrong (a payload line outside the range, or a range opening on a non-payload line) must
   be zero.

4. **Code block extraction** — fenced code blocks inside sections are pulled out as
   separate `kind="doc-code"` chunks that route to the DOCS table (wave `1wik9`, `1whup`;
   previously `kind="code"`, dropped from both tables by the per-table eligibility gate).
   Identities carry a file-pass-scoped ordinal (`{prefix}:code-N` — one counter per
   `chunk_file` invocation, so duplicate-titled sections and multi-fence sections never
   collide). The surrounding prose remains as a `kind="doc"` chunk. Prompt-kind files keep
   fences inline instead (`suppress_code_extraction`).

5. **Breadcrumbs** — the `section` field is set to `"Document Title > Section Name"`.

Other text formats use dedicated chunkers:
- **Plain text** — `chunk_plain_text` applies a simpler line-based strategy.
- **Secrets/env files** — `chunk_secrets_file` handles `KEY=VALUE` formats.
- **Jupyter notebooks** — each cell is treated as its own chunk (`#cell-N` ids):
  markdown cells emit `doc`, code cells emit `doc-code` (wave `1wl7u`, `1wh1b` —
  docs-routed with the code cap and injected breadcrumb; the notebook-level kernel
  language is used, and cell outputs are never read).

### Code chunking

Code files are split at **declaration or block boundaries** where possible, not at fixed
character counts. Three parsing strategies apply:

| Strategy | Used for | Mechanism |
|----------|----------|-----------|
| **Python `ast`** | `.py` | `chunk_python` — classes, functions, module/method docstrings |
| **Tree-sitter AST** | See table below | Walk parse tree; optional regex fallback per language |
| **Line window** | Remaining indexed extensions | `chunk_line_window` — 120 lines per window (`WINDOW_SIZE`) |

**Module-/type-level constants are chunked** (wave 1p4mf, all 11 languages): each named module- or
type-level constant produces its own `" [const]"`-marked, breadcrumb-prefixed chunk so a constant's
NAME and VALUE are independently retrievable (`RERANKER_MODEL` → its logical L6 identifier
value). Detection is per-language by real mechanism + scope (the keyword/grammar node + an
ancestor gate to module/file/type top level), **never** a uniform `UPPER_SNAKE` casing filter —
camelCase/PascalCase/MixedCaps constants (Swift `apiURL`, C# `MaxRetries`, Go `StatusOK`) are
included and function/block locals are excluded by scope. Casing gates apply for Python only.

**Java initializer blocks are chunked** (wave `1sbfl`). Each legal Java `static { … }` and
instance `{ … }` initializer block is emitted as its own `kind="code"` chunk in **both** the
tree-sitter path (`chunk_java_treesitter`) and the regex fallback (`chunk_java`), across
`class` / `enum` / `record` containers — records get static-only because Java forbids record
instance initializers. This closes a retrieval blind spot: literal-rich initializer catalogs
(message/error tables, lookup-map registration, driver/handler registration) previously lived
in **no** chunk and were invisible to both the dense and FTS5 lexical layers. Chunk identity is
deterministic and stable: `path::{Owner}.__static_init_N__` / `path::{Owner}.__instance_init_N__`
(1-based per-container ordinals distinguish multiple same-kind blocks; the owner retains
enclosing/nested-type qualification, e.g. `Outer.Inner`). Each initializer `section` carries an
` [init]` marker so `_merge_small_chunks` never absorbs a short or empty block, and oversized
catalogs pass through `split_large_code_chunks` (every literal preserved across splits). Consumers
recognize the stable marker before either splitter suffix (`(part N/M)` or `(rows N–M of T)`), so a
generic module-summary fallback cannot replace split initializer chunks on a partial Java AST. The
fallback span walk is a single linear pass with **bounded retained state** — a streaming
`_SegmentClassifier` that keeps only the current identifier token, the first word, a few flags, and
any captured `class/interface/enum/record <name>`; it never retains annotation, expression, or
method-body text, so its memory does **not** grow with total source or segment length. Stated
honestly, this is **not** O(1): exact arbitrary-length owner identity (parity with tree-sitter)
inherently requires keeping the full identifier, so the bound is O(longest identifier token +
type-nesting depth) — a 10 000-character class name is retained in full rather than silently
truncated. Initializer spans retain source offsets and slice only when a chunk is emitted; the
scanner does not duplicate the whole file into a line array. Because the type keyword/name is
captured incrementally, a `{` opening a type body is
recognized no matter how much precedes the keyword — e.g. a multi-kilobyte annotation before
`class Registry`. The scan is Java-lexically aware of strings, text blocks,
character literals, line and block comments, and escaped quotes. A comment between tokens is
treated as whitespace (so `class /*x*/ Registry` keeps its declaration identity). Java owner names
use Java's Unicode identifier-start/identifier-part categories, including combining marks,
currency symbols, connector punctuation, and identifier-ignorable format characters; the exact
source spelling is retained without normalization. The grammar-backed path slices identifier nodes
by UTF-8 byte offsets, not Python character columns. Because the installed Java grammar can expose
some javac-legal identifier characters as `ERROR` siblings, type declarations use the grammar only
to delimit the declaration header and recover the exact owner with the same small Java lexer; this
keeps legal owners such as `Generated$Registry`, `Á`, and `€Box` distinct on both paths. A bounded
differential repair runs only when the Java parse contains errors: it adds initializer IDs missing
from a partially successful AST, covering legal single-character currency/connector owners that the
grammar represents as `ERROR` plus a sibling body. Declaration-keyword candidates are cleared by
punctuation, so a restricted identifier used as annotation data (`@Ann(record="x")`) cannot capture
the following token as the owner. Raw Java Unicode escapes in declaration keywords/owners are an
explicit unsupported boundary: Java translates them in a separate prelexical phase that this
chunker does not emulate. Those declarations degrade to generic content rather than publishing a
partial tree-sitter spelling (for example `u0041`) as a stable initializer ID. A bounded
differential generator covers the declaration-prefix grammar over ASCII owners, while separate
named javac-legal fixtures cover Unicode start/part categories, paired-owner collision resistance,
and survival through the indexer's ID-keyed delta planner. The scan is
scope-aware (only direct members of
a class/enum/record body qualify — methods, constructors, control-flow, lambdas, anonymous-class
bodies, and array/object initializers are excluded). It is isolated behind a Java-only gate so
the shared Java/Scala fallback (`_chunk_java_like`) leaves Scala output unchanged. Sibling
languages: C# static constructors are already captured by the constructor path; Kotlin `init`
blocks are a separate grammar-specific mechanism and remain uncovered (tracked for a future
change).

#### Tree-sitter installation

- Runtime: `tree-sitter>=0.24,<0.26` (pinned in `setup_index.py`)
- Grammars: individual `tree-sitter-{language}` wheels (offline; no `tree-sitter-language-pack`)
- Entry point: `_ts_parse(lang_key, source)` in `chunker.py` — returns `None` if grammar missing or parse fails

#### Tree-sitter chunking modes

1. **Structured** (`_ts_generic_structured_chunker`) — classes, methods, imports, namespaces.
   Used for Swift, ObjC, Scala, Ruby, PHP, PowerShell, and the original JS/TS/Go/Rust/Java/C/C#/Kotlin/Bash set.
2. **Flat config** (`_ts_flat_emit_chunker`) — one chunk per top-level block/attribute/pair.
   Used for HCL (`.tf`, `.hcl`), YAML, TOML, JSON, CSS, SCSS, Makefile rules. Ids ride a
   per-file collision guard (wave `1wpif`, `1wngv`): a non-colliding base and the first
   occurrence of a collision group keep the legacy bare `{path}#{slug}` id; the k-th (k>=2)
   same-slug repeat (css selector reuse, `[[...]]` toml table arrays, duplicate json keys)
   gets the deterministic line-anchored base `{slug}-L{start}`, with the `_dedupe_id_base`
   `~k` tie-break when repeats share a line. Uppercase `L` cannot be forged because
   `_slugify` lowercases every emitted slug. Before the guard, repeated selectors emitted
   identical ids and the id-keyed delta planner plus the sqlite chunk registry kept only the
   last one (live census: 150 same-ID/distinct-content groups, 563 dedupe losses).
3. **Markup** (`_ts_markup_chunker`) — shallow `element` nodes.
   Used for HTML and XML (fallback: landmark-regex `chunk_html` / `chunk_xml`).

#### Post-processing (all structured tree-sitter paths)

- **`_merge_small_chunks`** — sub-2-line code chunks merge into predecessor (scoped merge inside classes for tree-sitter)
- **`split_large_code_chunks`** — `kind="code"` chunks over `MAX_CODE_CHUNK_CHARS` (1500) split into sub-ranges
- **`_ts_collapse_body`** — symbol bodies over ~150 lines collapse to signature + `// ... N lines ...` + closing line
- **`_chunk_code_summary`** — optional file-level `code-summary` chunk prepended when symbols or module comment exist

#### Language coverage (tree-sitter → fallback)

| Language | Extensions | PyPI grammar | Tree-sitter entry | Fallback |
|----------|------------|--------------|-------------------|----------|
| TypeScript / JS | `.ts`, `.tsx`, `.js`, `.jsx`, `.mjs`, `.cjs`, `.mts`, `.cts` | `tree-sitter-typescript`, `tree-sitter-javascript` | `chunk_js_ts_treesitter` | `chunk_js_ts` |
| Go | `.go` | `tree-sitter-go` | `chunk_go_treesitter` | `chunk_go` |
| Rust | `.rs` | `tree-sitter-rust` | `chunk_rust_treesitter` | `chunk_rust` |
| Java | `.java` | `tree-sitter-java` | `chunk_java_treesitter` | `chunk_java` |
| Kotlin | `.kt`, `.kts` | `tree-sitter-kotlin` | `chunk_kotlin_treesitter` | line window |
| C / C++ | `.c`, `.h`, `.cpp`, `.hpp`, … | `tree-sitter-c`, `tree-sitter-cpp` | `chunk_c_cpp_treesitter` | `chunk_c_cpp` |
| C# | `.cs` | `tree-sitter-c-sharp` | `chunk_csharp_treesitter` | `chunk_csharp` |
| Bash | `.sh`, `.bash`, `.zsh` | `tree-sitter-bash` | `chunk_bash_treesitter` | `chunk_shell` |
| SQL | `.sql`, `.psql`, … | `tree-sitter-sql` | `_chunk_sql_treesitter` (in `chunk_sql`) | regex `chunk_sql` |
| Swift | `.swift` | `tree-sitter-swift` | `chunk_swift_treesitter` | `chunk_swift` |
| Objective-C | `.m`, `.mm` | `tree-sitter-objc` | `chunk_objc_treesitter` | `chunk_objc` |
| Scala | `.scala` | `tree-sitter-scala` | `chunk_scala_treesitter` | `chunk_scala` |
| Ruby | `.rb` | `tree-sitter-ruby` | `chunk_ruby_treesitter` | line window |
| PHP | `.php` | `tree-sitter-php` | `chunk_php_treesitter` | line window |
| PowerShell | `.ps1`, `.psm1` | `tree-sitter-powershell` | `chunk_powershell_treesitter` | line window |
| Terraform / HCL | `.tf`, `.hcl` | `tree-sitter-hcl` | `chunk_hcl_treesitter` | line window |
| YAML | `.yaml`, `.yml` | `tree-sitter-yaml` | `chunk_yaml_treesitter` | line window |
| TOML | `.toml` | `tree-sitter-toml` | `chunk_toml_treesitter` | line window |
| JSON | `.json`, `.jsonc` | `tree-sitter-json` | `chunk_json_treesitter` | line window |
| CSS | `.css` | `tree-sitter-css` | `chunk_css_treesitter` | line window |
| SCSS | `.scss` | `tree-sitter-scss` | `chunk_scss_treesitter` | line window |
| Makefile | `Makefile`, `GNUmakefile` | `tree-sitter-make` | `chunk_make_treesitter` | line window |
| HTML | `.html`, `.htm` | `tree-sitter-html` | `chunk_html_treesitter` | `chunk_html` |
| XML | `.xml`, `.jsp`, … | `tree-sitter-xml` | `chunk_xml_treesitter` | `chunk_xml` |

**Python** — always `chunk_python` (`ast`); syntax errors fall back to line window.

**No tree-sitter path today:**

| Case | Behavior |
|------|----------|
| `.fish` shell | `chunk_shell` (regex) |
| `.sass` | line window |
| `.tfvars`, `.env` | `chunk_secrets_file` (keys indexed, values redacted) |
| Helm `.tpl`, batch `.bat`/`.cmd` | line window via `CODE_EXTENSIONS` |
| Extensionless `Dockerfile`, `Jenkinsfile`, … | line window (except `Makefile` → make grammar) |

#### Doc comments with code

Many structured chunkers emit **two** chunks per symbol when a doc comment exists:

- `kind="code"` — declaration body (possibly collapsed)
- `kind="doc"` — docstring / `///` / `/** */` only (stored in the **docs** table)

Breadcrumb format: `file_stem > ClassName > method_name`. Import blocks may appear as
`file_stem > imports`.

#### Change history note

Wave `12c86` introduced the tree-sitter chunker set (JS/TS through Kotlin/SQL). Wave `12pn3`
change `12qf3-enh tree-sitter-swift-objc-and-regex-replacements` extended coverage to Swift,
ObjC, Scala, config/markup languages above, and bumped `CHUNKER_VERSION` to `"21"`.

Wave `1p4q4` (and its review) extends constant chunking into TypeScript enums and
namespaces: each `enum` / `const enum` / `export enum` **member** becomes its own
`Enum.Member` constant chunk, and each namespace-scoped `const` (export and non-export)
becomes a `Namespace.CONST` constant chunk. The `module M{}` keyword form, `export namespace`,
`declare namespace`, `declare enum`, and `declare const` are all chunked. `CHUNKER_VERSION`
is now `"29"`. The same wave makes `.mts` / `.cts` **first-class** across the main pipeline —
they are added to the chunker `JS_TS_EXTENSIONS` set and the indexer `SOURCE_CODE_EXTENSIONS`
set, both mapped to TypeScript, so these files are walked, chunked, and indexed like any
other `.ts` source.

---

## Stage 4: Embedding

Setup may skip precision preflight and model preparation only when the canonical read-only build plan is current, including the stored targeted-corpus policy. A changed policy remains pending maintenance in both dry-run and applying paths. Planning reads metadata without migrating storage, preparing models or publishing an epoch; the applying build retains its own checks.

Chunks are converted to dense vectors using an ONNX-based sentence-transformer model. Document
and code selectors remain independent, but both currently name Arctic S and reuse one process-local
instance. Both produce 384-dimensional vectors:

| Table  | Model (current in `indexer.py`) | Dimensions |
|--------|----------------------------------|------------|
| `docs` | `Snowflake/snowflake-arctic-embed-s` | 384 |
| `code` | `Snowflake/snowflake-arctic-embed-s` | 384 |

Equality of the two configured IDs enables reuse; it does not alias one selector to the other.
When `CODE_MODEL` or `DOCS_MODEL` changes, the stored `model_versions` mismatch forces the
affected re-embed. A shared model-set fingerprint change forces an atomic all-layer rebuild.
Known `full`/`int8` precision changes are checked before automatic convergence: an ordinary
update refuses with the layer names, recorded/requested precision and recovery choices.
Restore the compatible provider environment and retry the update, or deliberately use
`wf setup --full` to convert. Explicit conversion re-embeds the content before publishing
the new identity; it never relabels existing vectors. Fresh CPU-only builds and compatible
incremental updates remain allowed. Missing or unknown legacy provenance follows existing
recovery rules rather than being assumed to establish a known precision.

Docstrings and other `kind="doc"` chunks from source files are embedded with the **docs**
model even though they originate from `.py`, `.java`, etc.

### Provider Selection

`setup_index.py` and `indexer.py` share provider-selection policy through
`provider_policy.py`. The policy chooses ONNX Runtime execution providers in this order:

1. `CUDAExecutionProvider` for NVIDIA/CUDA when ONNX Runtime exposes it.
2. `CoreMLExecutionProvider` on Apple Silicon only after a bounded active-model probe produces
   valid embeddings and the exact production static graph passes a crash-isolated child-process
   probe. The child repeats a full batch, verifies Arctic S's 384-dimensional output and CPU parity,
   and must exit normally; a native ONNX/CoreML crash or timeout is cached as unsafe and the parent
   uses the CPU/full-precision fallback instead. The initial bounded provider probe also runs in a
   crash-isolated child (wave `1zime`): `setup_index._probe_embedding_provider` spawns the
   measurement (`_measure_embedding_provider`, serial, telemetry disabled) through
   `_run_install_step` with `PROVIDER_PROBE_TIMEOUT_SECONDS` (600 s), reads only its last
   `WF_PROBE_RESULT ` stdout line, and maps a death by signal, a Windows crash code (at or above
   `0xC0000000`), any other non-zero exit, an unparseable result or the timeout to a rejected
   candidate whose reason names it, so CPU stays selected and `wf setup`, `gpu_doctor.py` and
   `wf_gpu_doctor` continue instead of ending with the native fault. The initial provider probe is accepted on
   correctness alone — CoreML partitions unsupported ops back to CPU, so no speedup margin is
   required.
3. Named secondary ONNX providers such as `DmlExecutionProvider`, `OpenVINOExecutionProvider`,
   `MIGraphXExecutionProvider`, or `ROCMExecutionProvider`, only after explicit availability and
   model probing (these keep the CPU-speedup gate).
4. `CPUExecutionProvider` as the safe fallback.

Verified model files can be read-only while CoreML still needs to write a
compiled graph. Reuse requires matching model and graph bytes, runtime, shape
and provider options. The probe must execute that configuration. A missing
working directory and a failed save share one retry per probe. Setup repairs a
missing temporary directory or retries a failed save in a private writable
directory it owns. It never takes a write destination from the error message.
The runtime may still require a separate write elsewhere.

If CoreML still cannot save, only an incremental update under default `auto`
with an exact published `<model>@full@<fingerprint>` match can use the
[verified full-precision CPU fallback](embedding-model.md#coreml-save-failure-during-incremental-setup).
Setup carries the per-model choice through prewarm and the indexing worker.
The worker must embed changed inputs with the verified executor and publish
the matching class. If verification fails or the executor changes, setup
refuses publication. The previous vectors and metadata remain intact and the
changed layer stays stale. An ordinary setup that finds no indexing work skips this probe.

There is intentionally no generic GPU provider tier. Each non-CPU provider has different package,
driver, and model-compatibility constraints, so setup diagnostics report the actual provider name
and fallback reason. Every provider decision also names its source (`decision-source=` /
`decision_provenance`): `setup-cache` when a process honors the decision setup recorded in
`WAVEFOUNDRY_EMBED_PROVIDER_SELECTED`, `fresh-probe` when the availability/probe chain ran in that
process, or `operator-request` when `WAVEFOUNDRY_EMBED_PROVIDER` forced it — setup/index-build and
`wf_gpu_doctor` share the same probe chain, and process-scoped cache state is the one intentional
difference between their reports. On NVIDIA machines, setup plans the `fastembed-gpu` dependency path when local
`nvidia-smi` detection succeeds. If hardware is present but `CUDAExecutionProvider` is missing after
installation, setup keeps CPU execution and prints remediation guidance instead of failing the
index build.

### Sliding sort buffer (incremental path)

On the incremental path, embedding batches are assembled via a sliding sort buffer to
minimise wasted computation caused by padding in the ONNX runtime.

The buffer keeps a window of `SORT_WINDOW_SIZE` (2048) chunks. Within that window, chunks
are sorted by text length, and each batch of `EMBED_BATCH_SIZE` (256) chunks is drawn from
the shortest sequences available. This means sequences within a batch are similar in length,
reducing the amount of zero-padding needed to make them uniform — which reduces ONNX
inference time. Completed batches enter bounded in-memory preparation, with SQLite overflow only when needed;
the shared semantic database is changed only during final atomic publication.

### Bounded-buffer streaming (full rebuild)

The full rebuild does **not** pre-accumulate the layer's chunks or count a total upfront.
Instead it streams the whole pipeline file-by-file through a bounded buffer
(`_run_streaming_full_rebuild` → `_StreamingLayerWriter`):

1. Iterate the eligible files in walk order; chunk each file into docs/code chunks.
2. Push chunks into a per-layer buffer. When a buffer reaches `embed_buffer_chunks`
   (`EMBED_BUFFER_CHUNKS_DEFAULT` = `SORT_WINDOW_SIZE`, configurable via
   `indexing.embed_buffer_chunks`, floored at `EMBED_BATCH_SIZE` (64) to keep GPU batches
   full), embed one batch and retain the prepared rows, then flush the buffer.
3. Flush the remainder, then publish the prepared changes in one transaction (see Stage 5).

Chunk and embedding buffering does not materialize every chunk and vector at once.
Prepared operations have their own 64 MiB retention budget and overflow policy below;
model, graph and transient allocations contribute separately to process memory. The produced index is byte-identical to
the batch path (same chunks, vectors, and rows) — guarded by an output-parity test.

Progress is file-oriented (the file total is known cheaply from the walk; there is no
total-chunk pre-count):

```
build_index: indexed file 50/1044 files
```

---

## Stage 5: Atomic SQLite publication

Docs and code share `.wavefoundry/index/index.sqlite` (schema 8), with separate
`chunks_docs`/`chunks_code`, `vectors_docs`/`vectors_code` and `fts_docs`/`fts_code`
tables. Canonical text is stored once; external-content FTS indexes it without a second
text copy. Internal integer keys join vectors and FTS to each canonical chunk. Public
chunk IDs and separate docs/code BM25 populations remain unchanged.

Since wave `1xny6` the same transaction also carries the GRAPH participants: graph
nodes and edge evidence, per-file extraction and merge state, community and analysis
rows, and per-layer publication bookkeeping. Graph artifact building PREPARES rather
than writes, returning a publication the coordinator applies on the same connection
inside `BEGIN IMMEDIATE` after the trailing source validation. The named control
transactions that deliberately stay OUTSIDE it are the durable build-start fence, the
secret-scan cache write, the post-commit derived-FTS verify and repair, the freshness,
drift and reap residents, and the finalize compare-and-set that is the sole advance of
the build generation.

Incremental change detection remains file-scoped. Matching stable IDs and content hashes
reuses unchanged embeddings; metadata-only changes rewrite the row with its existing
vector. Only changed or added chunk content is embedded. Ambiguous line-window matches
remain conservative. Preparation records ordered deletes, inserts and layer
replacement operations; a full rebuild also clears a layer that now emits zero chunks.

Preparation starts in memory, with a 64 MiB budget that conservatively accounts for
encoded tuples, strings, vector blobs and container capacity. Empty and ordinary small
updates create no preparation files. On overflow, the existing SQLite operations spool
is created under the owned index directory and removed after use. Each add remains
atomic across that transition: failure discards the current add while preserving prior
successful adds; uncertain rollback refuses publication. The caller's final database
transaction still controls whether anything becomes visible.

This is not a 64 MiB process-RSS cap. An oversized operation may exist transiently while
being encoded; apply batches are bounded to 250 operations by default, not a fixed byte
count. Model memory, decoded rows, SQLite caches and overlapping graph generations are
separate costs. Large builds can still use disk overflow and temporarily consume more
memory than the former disk-only preparation path.

After embedding finishes, one writer takes `BEGIN IMMEDIATE`. It validates the publication
attempt and source/model/chunker/configuration identities, applies prepared chunks and
vectors, and writes FTS, registry/digests, file bookkeeping and layer hashes together.
It checks vector integrity and validates source identity again before committing. A failure
rolls the WHOLE delta back — semantic and graph alike, since wave `1xny6` folded graph
publication into this same transaction. There are no separate graph files left to be
non-atomic.

Wave `1yj14` serializes the builder's source-read lifetime with automatic CE
projection and missing-map resource generation using a persistent flock-backed
`index-source-mutation.lock`. The builder takes its build lock first, then source
exclusion; automatic writers try source exclusion without waiting. CE contention
preserves pending generations for the next monitor poll. Operator-triggered edits
remain outside this guard.

A caught source-drift refusal gets one complete re-preparation (two attempts
maximum), including fresh semantic staging, extraction, graph and communities.
Source checks remain in force and no partial path publication is allowed. The
secret scan runs before the recoverable fence; orphan sidecar deletions now join
the unified transaction. This may reduce scan/embedding overlap; two attempts bound
work count, not wall-clock duration.

A verified precommit rollback can restore an intact completed snapshot. The owned
connection captures its prior epoch and SQLite `data_version` before its durable
building fence. Recovery requires confirmed rollback, no publication COMMIT attempt,
no observed own commit, unchanged external data version and exact attempt ownership
inside a new writer transaction. A distinct attempt token prevents ABA while keeping
the old content generation and timestamps; valid lexical-statistics provenance is
rebound in that transaction. Missing prior snapshots, external commits, crashes,
uncertain commits and postcommit failures remain ineligible. A failed build may
therefore leave a historical snapshot queryable, but never certifies source freshness.
See [the decision record](decisions/1yj14-adr%20index-build-source-races.md).

### Advisory partial retrieval versus completed publication

Publication is one transaction and finalize is a later compare-and-set, so a store whose
epoch is `building` holds either the previous generation's rows intact or, after a crash
between the publication commit and finalize, the complete new rows; half-written rows
never exist. Since wave `215sy` the question tools (`code_ask`, `code_search`,
`docs_search`) read such a store instead of refusing, and since wave `248lb` so does
free-text `memory_search`. That read is advisory: it does not
complete the epoch, repair storage, schedule healing or start a build, and every
response carries an incomplete-coverage warning (see the MCP tool surface behavior contract).

The epoch state token does not change between the publication commit and finalize, so
the read takes its dense rows, FTS rows, build state and bookkeeping from one read-only
connection inside one read transaction (`sqlite_vector_store.read_snapshot`). Readers in
`sqlite_vector_store` and `index_state_store` that open a read-only connection to the
same file join that transaction rather than reading a newer generation. Inside it the
reader token also carries the `build_layer_state` rows, which publication writes in its
own transaction, so the loaded index, FTS verdicts and freshness cache turn over at the
publication commit. `memory_search` uses two read transactions instead of one: the
first loads the index, the query embedding runs with no transaction held, and the
second reloads and runs the dense read of published hashes and vectors. It falls back
when the recorded docs model identity differs between the two, and every record body
is still checked against its published hash in the second. Its advisory reports
`source: stored_rows` for a ranked result and `source: live_filesystem` for a fallback,
whose records come from the memory files. Before any complete build the published-identity rule does not
apply, so each layer proves its recorded embedding model identity in the same
transaction or stays unusable. A completed publication remains the only readiness
authority.

Vector queries use exact FP32 cosine scans with metadata filters applied before top-K.
There is no ANN creation threshold or secondary vector-index maintenance. Ordinary metadata
indexes support filtering. Derived FTS/registry repair reads canonical SQLite rows and
cannot replace canonical text or vectors. Native FTS integrity checks cover posting damage,
including damage that a simple row-count comparison would miss.

The dashboard's Lexical section reads a cached aggregate from state-store metadata
(wave `1xgbc`, change `1uqec`). Entries count FTS rows across docs and code, occurrences
count indexed text tokens, and distinct terms count the union of both vocabularies.
Repeated or overlapping chunks can therefore contribute repeated occurrences; these
are corpus counts, not source-file or query statistics. The panel displays a single
`FTS5 BM25 ranking` label. The home Index tile also shows distinct terms when
the cached count is ready. The payload retains the tokenizer configuration
`unicode61 tokenchars '_'`, which keeps underscores inside tokens.

Supported FTS mutations invalidate the cache in their transaction. Both normal and
staged-parent build finalization publish refreshed aggregates with the completed epoch;
unchanged-corpus finalization reuses cached aggregates. Temporary vocabulary aggregation
stays on the writer path. The dashboard reader uses a bounded, consistent, read-only
metadata snapshot and never scans vocabulary or repairs the store. Missing legacy
statistics populate at a subsequent successful build/finalization. Disabled FTS,
incomplete publication, missing/invalid statistics and an empty corpus have explicit
non-ready states without fabricated counts. Statistics failure does not add a new
retrieval publication gate, and no query history or terms are retained in the cache.

### Maintenance and recovery

`index_optimize` uses SQLite planner/FTS maintenance, a passive WAL checkpoint and bounded
incremental vacuum. Free pages can be reused during branch churn; routine maintenance does
not run a full VACUUM or forced TRUNCATE checkpoint. Semantic and graph tables receive one shared physical database maintenance pass.

An unsupported schema or corrupt canonical database is preserved with recovery guidance.
Migration uses the standard upgrade receipt/restart path; an explicit rebuild uses canonical
setup after database-owning hosts are stopped and recovery files are preserved. Obsolete
`docs.lance`, `code.lance` and `__manifest` directories are removed only after migration,
publication and new-process verification pass. See [the storage decision](decisions/1xjmn-adr%20unified-sqlite-vector-storage.md).

---

## Stage 6: Finish and Metadata Update

When all tables have been written and indexed, the build emits a summary line per built layer:

```
build_index: finished docs — 0 added, 4 updated, 46 removed | chunks: 0 added, 164 updated, 0 removed
build_index: finished code — 3 added, 1 updated, 0 removed | chunks: 12 added, 5 updated, 0 removed
```

The file-level counts (`3 added, 1 updated`) reflect source files processed. The chunk-level
counts reflect canonical SQLite rows written or removed.

The same semantic transaction publishes build bookkeeping (the sole state surface; no `meta.json`):

| Field              | Contents                                              |
|--------------------|-------------------------------------------------------|
| `file_meta`        | Stat cache: mtime, size, inode, and SHA-256 per file  |
| `model_versions`   | Names/versions of the embedding models used           |
| `chunker_versions` | The `CHUNKER_VERSION` value at build time             |
| `walker_version`   | The `WALKER_VERSION` value at build time              |
| `built_at`         | ISO 8601 timestamp of the completed build             |

On the next incremental build, `_detect_changes` reads this file to determine what has
changed since the last run.

---

## Key Constants

| Constant                  | Value  | Effect of change                                 |
|---------------------------|--------|--------------------------------------------------|
| `CHUNKER_VERSION`         | `"42"` | Chunker-only bump → re-chunk with embedding reuse (content-identical chunks keep their vectors); a model/walker change forces a full re-embed |
| `WALKER_VERSION`          | `"15"` | Forces a full rebuild (re-walk the include set)  |
| `WINDOW_SIZE`             | 120    | Line-window fallback window (lines per chunk)    |
| `WINDOW_OVERLAP`          | 10     | Reserved; structured fallbacks often advance without overlap |
| `MAX_CODE_CHUNK_CHARS`    | 1500   | Triggers sub-split of oversized `kind="code"` chunks (matches the BGE code token budget) |
| `CHUNK_MIN_LINES`         | 2      | Minimum code chunk size before merge             |
| `EMBED_BATCH_SIZE`        | 256    | Affects throughput only                          |
| `SORT_WINDOW_SIZE`        | 2048   | Affects padding efficiency only                  |

Whenever `CHUNKER_VERSION` is bumped — for example because a breadcrumb format changes or a
new tree-sitter language is added — every file is **re-chunked** on the next build, but a
chunker-only bump (model and walker unchanged) **reuses embeddings for content-identical
chunks by content hash** and only embeds new or changed chunk text (the `_plan_vector_delta_rows`
delta path). A full re-encode is forced when the embedding **model** name or compatible
identity revision changes, when `WALKER_VERSION` changes, or on an explicit `--full`.
A known precision-class change requires that explicit full request; ordinary updates refuse
instead of silently converting the corpus.

An index whose existing canonical rows predate `chunk_hash` triggers a one-time **full rebuild**
automatically (the 1p4n4 legacy-fallback preflight) so rows carry `chunk_hash` consistently
before chunk-level vector reuse applies; you can also force it (e.g.
`python3 .wavefoundry/framework/scripts/setup_wavefoundry.py --full` or `index_build`
with full mode).

---

## Configuration Reference

`docs/workflow-config.json` carries the per-project indexing knobs. The corpus covers the
WHOLE repository by default — everything outside `.wavefoundry/`, the walk exclusions, and
`.gitignore`/`.aiignore` — so ordinary directories need no configuration at all
(delivery-review correction, wave `1wfsl`: `project_include_prefixes` is NOT a root
selector; listing an ordinary directory like `src/` is a no-op).

```json
{
  "indexing": {
    "project_include_prefixes": {
      "docs": [],
      "code": [".wavefoundry/framework/scripts"]
    }
  }
}
```

`project_include_prefixes.docs` / `.code` are the OPT-BACK-IN past the `.wavefoundry/`
blanket exclusion (`_filter_project_index_excludes`): list the curated
`.wavefoundry/`-nested subpaths a self-hosting project wants in its own index, and never
widen to broad roots. Without the keys, the defaults apply: `.wavefoundry/` is excluded
from the project layer (the framework seeds + top-level `README` still fold into the docs
table), and every other path passing the walk and ignore rules is eligible. Two further
keys shipped in wave `1wfsl`: `indexing.walk_reinclude_filenames` (exact filenames
subtracted from the walk's NAME exclusion layer only) and `indexing.spec_aware_chunking`
(boolean override of the measured spec-chunking default).
