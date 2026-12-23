# Build and Verification

Owner: Engineering
Status: active
Last verified: 2026-12-23

## Verification Commands

Run these from the repository root to verify the Wavefoundry self-hosted surface is healthy:

**Agents (MCP attached):** Prefer **`wf_garden_docs`** then **`wf_validate_docs`** (or **`wf_audit`** for a combined wave + lint + index snapshot) instead of shelling out to the bin launchers. Use the tools’ structured results to fix failures.

**Cadence:** routine documentation edits receive automatic incremental changed-set lint from hooks and documentation-writing MCP tools. Run this full docs gate at explicit validation or handoff boundaries and at lifecycle, install, and upgrade gates—not after every edit. Use an explicit gardener path for an untracked document that needs a timestamp refresh.

**Operators / CI / no MCP:** Use the shell sequence below.

```bash
# Docs gate (metadata + prompt surface + manifest validation)
wf docs-gardener && wf docs-lint

# Framework script tests (bytecode only in .wavefoundry/cache/pycache)
python3 .wavefoundry/framework/scripts/run_tests.py
```

### Project documentation exclusions

Keep captured Markdown in the wave’s own `evidence/` folder. For example, save
`evidence/run-1/output.md` unchanged and link it from the wave or spec. Lint
checks the reference and file safety while skipping metadata, heading spacing,
outgoing links and record interpretation inside the capture. The docs gardener
preserves its original dates. No local rule or `.md.txt` suffix is needed.

Keep existing guides at their current locations and list deliberate generic-lint
exclusions in optional `docs/lint-rules.toml`, following the TOML naming style of
`docs/scan-rules.toml`:

```toml
[exclude]
paths = [
  "docs/user-guide/",
  "docs/api/",
  "docs/README.md",
]
```

Paths are literal and repository-relative, using `/` on every platform. A file
entry matches exactly; a trailing slash matches descendants, so `docs/api/`
does not match `docs/api-old/`. Globs, regexes, absolute paths, backslashes,
empty/dot/parent components and control characters are invalid. Only the optional
`[exclude]` table and its `paths` array are supported. Missing or empty rules
preserve normal lint behavior. Invalid rules block lint without granting partial
exclusions; the reader refuses links and special files and limits input to
64 KiB, 512 entries and 4096 characters per path.

Exclusions suppress generic metadata and outgoing-link findings only. Checked
documents still validate links into those locations against actual files. Required
file presence, lifecycle/review contracts, secrets scanning and refused-read
diagnostics remain active. Required documents and registered policy/protocol
carriers, agent/prompt trees and resolved record roots retain their checks even
under a broad exclusion. `docs/README.md` may exclude generic checks while its
presence remains required. This does not change indexing, search or gardener
behavior, and is not permission to rewrite or relocate documents.

Set the list before the first install audit, including resumed installations;
preserve an existing `docs/README.md`. No rules file is generated automatically.
Full lint, incremental lint and install/upgrade audits consume the same policy.
Adding, editing or removing the file invalidates advisory reuse and requests full
lint through the existing trigger inventory. This adds no upgrade phase or
permanent evidence files.

### Focused Diagnostic Runs (repair loops)

```bash
python3 .wavefoundry/framework/scripts/run_tests.py --file test_docs_lint.py --file test_wf_cli.py
```

`--file <basename>` (repeatable, wave 1tmtx) runs only the named discovered
test files through the same lock, subprocess, environment, timeout, and
stray-artifact-guard path as a full run. Focused runs label their output as
focused, never read or write the last-green cache or any timing data, and are
diagnostic only: they are never delivery, release, or close-gate evidence. One
complete canonical run (`python3 .wavefoundry/framework/scripts/run_tests.py`)
remains the delivery authority.

`--guards` (wave 24jwg) is a focused run of `GUARD_TEST_FILES` in `run_tests.py`:
the handler-digest pin, the single-reader scans and the census files, which
assert something about the whole framework and finish in seconds (about 9 s
wall time). It combines with `--file` as a deduplicated union, guards first, and
writes no receipt. Full runs also start these files first, so a guard
failure's FAIL line appears early. Order verification by cost:

1. After each edit, run the touched files' tests plus the guards:
   `python3 .wavefoundry/framework/scripts/run_tests.py --guards --file test_<touched>.py`.
2. After a repair, rerun only what it affects, plus the guards.
3. Run the plain full suite once per wave, after the last repair, just before
   close; it writes the receipt close checks.

Finish material source, test, configuration and edit-gate edits, and edits to
the wave under test, before that run. Planning new work may continue during it
(change 23nqu): a file of any type under `docs/` that is created, modified or
deleted during the run does not refuse it. The run lists each such path under
the heading `FILES CHANGED DURING THE TEST RUN AND TOLERATED` and records the
list in the receipt as the informational `tolerated_changes` field (sorted,
bounded with a count and a truncation flag, absent when nothing was tolerated,
read by no gate). Writing or moving a plan, creating a planned wave, and
editing the session handoff during a run are all tolerated.

These still refuse the run: any path under the framework tree; the edit-gate
file; the folder of a wave whose record status was open (`active` or
`implementing`) in the snapshot taken when the run started, apart from the
routine bookkeeping below; the policy files `docs/workflow-config.json`,
`docs/repo-profile.json`, `docs/contributors.json`, `docs/scan-rules.toml` and
`docs/reconcile-dispositions.json`; and any path outside `docs/`. A waves or
plans root configured outside `docs/` gets no tolerance. So pausing, closing or
admitting a spec to the wave open at the start refuses the run, while a wave
opened during the run is not in that set. The guard fails closed: when the
record layout cannot be read, a wave record in the start snapshot cannot be read
or is a link, or a status cannot be parsed, nothing under `docs/` is tolerated
for that run. A historical wave with `Status: superseded` leaves documentation tolerance enabled. Docs lint reports invalid wave status headers and lists the supported values. The member dispositions `deferred` and `moved` apply only to members.

Routine coordinator bookkeeping on the wave open at the start may continue
through canonical append-only review publication and normalized
progress/status/completion in existing recognized wave/change records. The
runner validates both ledger endpoints and generated views; it does not ignore
a file in that wave's folder merely because it is named `events.jsonl`. Such
bookkeeping is not a change and is not listed as tolerated. Valid routine
recording alone requires neither another test run nor another review. Real
findings retain their phase/lane effects; material plans retain the existing
re-Prepare rules.

The protection given up: the in-worker write guard now refuses a Python write
under `docs/` of the real repository, but a write there that bypasses it (a
child process started without the guard, a shell or git command, a native
write) is no longer caught by the end-of-run comparison unless it lands in a
wave open at the start or in a policy file. Before change 23nqu the end-of-run
comparison caught it. A test that reads a live document may also see it change
during the run, so do not render prompt surfaces or edit documents a test reads
while a run is in progress.

Ordinary receipt publication requires the passing full suite, the repository
guard and the final framework input-hash comparison to succeed. The explicit
reviewed-bookkeeping reconciliation below can accept a preserved guard-only
refusal without rerunning its passing workers.
Close and package consume that same matching receipt. Workers and ordinary
Python descendants get a test-only accidental-write guard; it is not a
hostile-code sandbox or authenticated writer boundary. See
[repository-state guard](../architecture/testing-architecture.md#canonical-runner-measured-scheduling-and-the-server-tools-shard-family-wave-1tmtx)
for supported operations and raw/isolated-child limits. This adds no copied
qualification checkout, permanent evidence file or consumer-upgrade work.

Timing telemetry (wave 1tmtx): every run prints per-file elapsed seconds, a
bounded top-10 slowest-file summary, and aggregate worker service time; a
successful complete run persists an advisory `durations_s` map beside the
last-green cache entry. `--no-cache` still forces a complete run and is never
forwarded to unittest; note that it still reads the cache file once for the
advisory timing map. Timing data is advisory only — it never authorizes a test
skip or a pass, and neither the cache file nor the timing manifest is a public
compatibility API.

### Distribution ownership and changed-lint seams

`test_distribution_seams.py` checks that valid unique ownership inputs converge to a sorted tuple while duplicate and invalid paths refuse. The shipped ownership inventory remains explicit; sorting never adds checkout-discovered files or bytecode exemptions. `PostWriteLintFreshGitTests` in `test_server_tools.py` uses real no-commit Git repositories to compare nested untracked triggers with the actual CLI scope and lint-subprocess timeout. `test_advisory_lint_reuse.py` checks the first full fallback and subsequent identical-proof scan under their respective full and hook bounds. Keep the unordered and trigger-positive regressions red when their repairs are removed, alongside the existing ownership, tracked-change, rename and Git-failure controls. Native Windows and release-archive qualification remain separate work.

### Bounded reconciliation and upgrade reporting

The reconciliation scanner prunes root `.local`/`target` and existing excluded
components before descent. Keep diagnostic artifacts: adding Git ignore entries
or deleting profiles is not the cost repair. Required local host settings remain
eligible even when ignored. Structured results distinguish complete scans from
incomplete or failed work; legacy list/tuple callers receive an exception with
the partial result instead of a false clean-empty result.

Upgrade reporting has one 30-second work budget enforced around an owned child;
cooperative scanner checks do not themselves bound blocked I/O. The pinned
old-calls-new producer contract and 300-second outer default remain unchanged.
Current-code failure fallback performs no second scan, preserves observed
installation/publication/consent facts and emits one marked summary. Reporting
warnings and scan completeness are separate from upgrade success, and optional
reporting cannot prevent eligible owned cleanup. An unchanged older parent's
fallback remains outside this repair; no whole-upgrade timeout is promised.

Qualify with real child success/error/malformed/timeout controls, old-schema
locks, positive and negative parser cases, parent/child fact contradictions,
owned versus unowned cleanup fixtures and the existing resume/memory/index
authorization seam tests. Exercise every scan bound and all three channels,
including candidate-dense and cumulative workloads. Small injected budgets make
these tests finite; they do not establish downstream or native Windows runtime
qualification. Run the canonical suite against the final frozen source tree.

### Bounded document migration verification

`test_lifecycle_document_names.py` covers exact lifecycle edits, source-self links, current-byte/mode moves, failed planned-write retries, registered-region authority, manual repair for unconfirmed targets, and metadata/document/byte bounds. `test_upgrade_wavefoundry.py` covers incoming preview names and count/member/aggregate preflight, bounded decompression, the actual child/renderer and pre-extraction refusal. `test_render_platform_surfaces.py` covers preserve-and-report stale cleanup and refusal of subsequent writes through skipped links. Unrelated linked/unreadable/oversized docs are preserved with retry guidance; they may require manual link repair after a source has moved. No broad all-files automatic convergence claim or permanent evidence folder is produced. Successful document reads charge actual bytes, including decode failures. A failed contained read conservatively charges its attempted cap plus the one excess-detection byte, since consumed bytes were not returned; this can refuse earlier than actual consumption. A crossing refusal stops further reads, so scan IO is bounded by the aggregate budget plus at most one crossing sentinel byte.

The incoming plan runs within the existing pre-extraction hook; the renderer computes one fresh combined plan after extraction. Each operation is bounded, with no cross-phase cached bytes or extra upgrade phase. Zero traversal applies only when no role/lifecycle pair is confirmed; a modern new-only role with valid metadata can still request repair work. The caps and failure boundaries are documented in [document migration flow](../architecture/data-and-control-flow.md#upgrade-council-role-link-reconciliation-wave-204mp). Platform lexical no-link preflight prevents a preserved existing cleanup entry authorizing a write while retaining unchanged-byte/executable-mode behavior; its same-user precheck/write interval is not atomic path authentication.

### Packaging profile qualification

Use one full default suite and the `--qualify-profile second` and
`--qualify-profile declared` compatibility runs against the same settled source tree,
each with `--qualification-report` as shown in the packaging prompt. A matching
retained default report avoids repeating the default workers. Retain
skip identities and reasons, not just totals: each extra renamed-profile skip
must explicitly come from `default_profile_only`; the declared-tools profile
must have no extra skips. The admitted-ID corpus test runs for declared tools
because its vocabulary and layout remain the shipped defaults. Isolated graph
and pinned historical fixtures keep copied checkouts independent of local
indexes and missing Git references. A local-pack operator waiver applies only
to its named artifact and does not qualify a later build.

A distribution can skip the suite's throughput budgets on its own machines by
adding `"skip_timing_budgets": "<one-line reason>"` to its active profile asset
(change 242yq; contract in `docs/architecture/testing-architecture.md`
"Expected profile" and "Performance-Test Budget Policy"). Only the active asset
may carry the key, and no environment variable enables it. Each skipped bound
is reported as `<test id> (timing_budget='<label>')` with the reason
`timing-budget bypass: declared by tests/fixtures/profiles/<name>.json: <declared reason>`.
The default and profile runs read the same asset, so their reports carry the
same skips and compare equal under the existing rule; labels are unique within
each test, so no worker reports a duplicate skipped-test identity. Complexity,
hang and denial-of-service guards and liveness bounds are never skipped. The
framework's own assets never declare the key, and a test in this repository
fails if any profile asset does, so an upstream qualification report carries
no bypass skip.

Compatibility scope comes from the reviewed `tests/fixtures/profiles/qualification/coverage.json` inventory. Its initial independent footprint is the version-comparison test and its direct stdlib-only helper chain; all other workers remain profile-required or uncertain. Pins cover the test, helper dependencies, runner/worker/profile contracts and profile assets. Unknown tests or extensions, changed contracts and invalid inventory expand to a full profile. A distribution can declare its own profile JSON files in an optional, distribution-owned `tests/fixtures/profiles/qualification/distribution-assets.json` (`{"schema_version": 1, "assets": {"tests/fixtures/profiles/<name>.json": "<sha256>"}}`) instead of editing the upstream inventory; a declared asset must be a direct child of the profiles folder, must not repeat an inventory asset or be named `second.json` or `declared.json`, and must match its digest, or the scope falls back to full. Declared assets are not coverage contracts; their bytes are bound by each report's source hash. A fork that edits pinned contracts still falls back to full. The comparator recomputes coverage from source, checks source-owned profile identity and applied-profile values for full, fallback and selected reports, and compares only the selected workers against a complete default baseline. `--profile NAME` still runs the full reference; `--file` is diagnostic even when it happens to list every worker. The initial reduction was one of 187 workers per profile, with no timing claim. The inventory now classifies 188 of 200 workers and some pins are stale, so current runs fall back to full until it is reviewed again. Pins are never refreshed automatically. When a pinned file changes, review whether its independence claim still holds, run the affected focused controls and update only the reviewed hash. Until then, full fallback is correct. A full reference matrix is required for the initial selection or a substantive expansion of its coverage claims, not for routine pin refreshes that preserve the reviewed footprint.

### Compact qualification reports

Use `--qualification-report .wavefoundry/cache/qualification/<name>.json` for an explicit qualifying run. The callback-origin report records actual worker/test/skip identities and reasons, completeness and source/profile identity without verbose transcripts. A complete successful default run automatically retains one bounded `last-default.json` in the ignored qualification cache. Focused/profile/schedule-control and failed runs never replace it or write the canonical source receipt directly. Explicit reviewed reconciliation publishes a separately annotated accepted derivative as described below. Profile detail is exported before temporary-tree cleanup. Behind a current matching green receipt, a complete retained report with the exact source and discovered worker inventory can be exported at a new requested path without executing workers. Missing, stale or invalid detail is explicitly unavailable; it is never rebuilt from counts and a cache hit never starts tests. An optional retention failure is reported separately while preserving truthful receipt authority; explicit report publication failures still fail the command.

Run `python3 .wavefoundry/framework/scripts/qualification_report.py --compare <default-report> <candidate-report> --profile second|declared` from the repository. Paths are restricted to the qualification cache; report bytes are outside framework hashes and pack payloads. Comparison rejects incomplete, substituted or malformed observations and changed reasons. Second-profile extras must carry actual default-profile-only markers; declared skips must equal default. Export and comparison are opt-in for source qualification and required for release: `build_pack.py --release` and `--release-dry-run` refuse unless `default.json`, `second.json` and `declared.json` under the qualification cache qualify the current tree (see the packaging prompt for named exceptions). Default detail retention is automatic. No consumer upgrade calls this facility.

The worker nonce is visible to code in the test process (including through its command-line arguments). It correlates a terminal protocol frame with a worker invocation; it does not authenticate the worker against its tests. Callback observations and exact comparisons are diagnostic evidence, not independent execution attestation or canonical test receipts. They add no receipt or close gate.

Before constructing a guarded child environment, `test_worker_guard.worker_environment` refuses a linked/nonregular owned bootstrap or source, and any existing adjacent `__pycache__`, `sitecustomize.pyc` or `sitecustomize.pyo`. It checks inherited directories named `test_worker_bootstrap` too, covering nested runner copies; those names are reserved for owned bootstrap carriers. Refused entries remain untouched and no unguarded fallback runs. The shim still executes its guard from source and chains legitimate customization. This is cooperative prelaunch hygiene: it cannot undo startup imports already executed, authenticate source, or exclude a same-user swap after inspection.

Report reads normalize JSON decoder `RecursionError` and `MemoryError` into a concise caught refusal. Writes retain the 8 MiB cap, complete JSON format and mode `0600`. They carry the identity of the initially owned regular file, or its initial absence, and refuse detected final-file substitutions and lexical parent links or identity changes. Even identical-content and mode-only report writes use atomic replacement so they pass the same publication checks; the retained last-successful report uses the same safe writer and bound; ordinary success does not accumulate report history or a permanent wave evidence folder. The reconciliation exception below retains its original failed attempt separately.

On POSIX with `dir_fd`/`O_NOFOLLOW`, publication uses an exclusive temporary file relative to a held parent descriptor. Immediately before replacement, the writer rechecks every lexical parent identity, the held parent identity, and the unlinked final entry against the initial ownership judgment; a detected parent rename or substitution refuses and removes the temporary file through the descriptor. Native Windows uses path checks and path replacement, with a wider check-to-commit interval and no descriptor guarantee. A parent renamed after temporary creation can make that temporary unreachable at its original path; refusal preserves targets but cannot guarantee cleanup of the moved temporary. Neither branch excludes every adversarial same-user rename between the final check and replacement. Native-Windows execution remains separately unqualified.

### Reviewed bookkeeping reconciliation

A complete default run whose workers passed but whose repository guard refused
publication may preserve an original failed-attempt report in the ignored
qualification cache. Inspect the report path printed by that run:

```bash
python3 .wavefoundry/framework/scripts/run_tests.py --reconcile <report-path>
```

Inspection launches no workers. Review its eligibility reasons and complete
before/after documentation differences. If eligible, the operator may explicitly
instruct acceptance of that run and those differences as non-behavioral:

```bash
python3 .wavefoundry/framework/scripts/run_tests.py --reconcile <report-path> --accept <inspection-token> --operator-reviewed "Reviewed the displayed differences and accept them as editorial."
```

An agent may execute acceptance only on that explicit instruction. The string
records the judgment; it neither authenticates a human nor proves prose harmless.
The inspection token binds the inspected inputs and differences; possession of
that token proves neither operator identity nor authorization to accept them.
A general instruction to run tests or implement a wave is not acceptance of a
particular exception. Existing rendered prompt Markdown is eligible for review,
not automatically harmless. Known gate closure is limited to boolean true-to-false
changes with all remaining configuration preserved and still requires acceptance.
Code, configuration, framework changes, new/deleted documents, links, canonical
authority changes, unknown differences, failed/incomplete workers, stray test
artifacts and missing evidence cannot qualify through this operation.

Eligible documentation is unchanged by the run-time tolerance above: only an
edit to an existing Markdown file under `docs/` that is not a record (wave
records, specs, ledgers and plans are canonical authority). Most documentation
changes no longer refuse a run at all, so reconciliation is needed less often,
but the recovery record of a refused run is built from the changed paths as
they stand before tolerance. A refused run that also holds a created or deleted
documentation file, such as a new plan, therefore still cannot be reconciled.

The original failed attempt and its exit status remain intact. Accepted detail
and the ordinary green receipt identify the original execution plus its separate
reconciliation; reuse retains that annotation. Inspection and acceptance bind the
original report, exact differences and current observations. A later edit invalidates
the token; an identical retry can finish partial publication without workers, but
cannot replace a newer unrelated receipt. Supported runner/publication locks and
adjacent checks coordinate cooperating writers, not arbitrary same-user filesystem
mutation. The operation reports success only after publication is verified.

Recovery is prospective. Capture is bounded and may be unavailable; an otherwise
ordinary green run is unaffected. Missing original bytes or worker observations
cannot be reconstructed from stdout, Git history or current files. In particular,
this does not recover the old 21j63 incident. A changed runner changes framework
inputs and must qualify itself through a complete ordinary run. Preserve ordinary
qualification discipline: settle edits before running, and use reconciliation only
for a proven exception.

### Golden tool-surface fixture (wave 1y0do)

`tests/test_tool_surface_golden.py` boots the real `server.build_server` with a stub handler and serializes every registered MCP tool (implementation tools and the runner survivors) to `tests/fixtures/tool-surface-golden.json`: name, roster tier, complete input schema, and annotations. Tool descriptions and prose `description` strings at schema nodes are excluded; an input property that happens to be named `description` is still covered. The test fails with a per-tool, per-key diff on any drift.

A golden diff is a public contract change. It must be named in the spec that causes it, and the fixture is regenerated as a deliberate step, never as a reflex:

```bash
WF_UPDATE_TOOL_SURFACE_GOLDEN=1 python3 .wavefoundry/framework/scripts/run_tests.py --file test_tool_surface_golden.py
```

Per-profile goldens (wave `1zyc3`): each profile asset under `tests/fixtures/profiles/` whose `mcp_tool_extensions` entry declares anything (today `declared`; a distribution's own asset is covered the same way, active or not) has its own golden at `tests/fixtures/tool-surface-golden/<profile>.json`. `ProfileToolSurfaceGoldenTests` boots the server for each such asset, one subtest per asset, on the shipped empty declaration plus that asset's tool declaration alone (JSON lists become the tuples the declaration module requires; the asset's vocabulary and record-layout parts are ignored), takes tiers from `mcp_tool_roster.all_tool_tiers()`, and compares the served surface with the asset's golden, so aliases, mapped parameters, hidden names, extension tools and overrides are pinned as served. The same flag rewrites the shipped golden and every per-profile golden. The flag rewrites a golden only when its content changes, so a regeneration with no surface change leaves the tree untouched; when a golden does change, `run_tests.py` reports the rewritten file through its repository-state guard and the run ends FAILED, which is expected for that run (rerun without the flag to confirm the new golden passes). A declaring asset without a golden fails with a message naming the missing file and the flag, and an asset whose declaration is invalid fails with the declaration problems instead of producing a golden.

Without the flag the test never writes. The fixture lives under the framework test tree, so it is inside the close-time receipt hash and outside the distribution pack. The same module carries the runtime roster parity test (registered set equals `mcp_tool_roster.all_tool_tiers()` in both directions, which for the stock declaration is `TOOL_TIERS`; with declared extensions it adds validated extension tiers, aliases and `alias_for_core` names and omits hidden names, wave `1z8oz`; the AST registration parity test in `test_render_platform_surfaces` stays on `TOOL_TIERS` as the core-source gate) and the behavioral wrapper-order test (cost innermost, lifecycle lock middle, upgrade-publication guard outermost of the three, with the five wrong permutations as negative controls). The setup-readiness notice wrapper added in wave `1z2mc` runs outside all three and only adds a diagnostic; `test_mcp_tool_registry` pins its label as the last `MIDDLEWARE` entry. The `rewrite` wrapper for aliased or replaced names (wave `1z8oz`) is appended at registration only when declared, so the pinned tuple and stock responses are unchanged.

### Vendored dashboard scripts: optional online check (wave 1zls7)

The default suite checks offline that the vendored dashboard scripts match the SHA-256 values recorded in `.wavefoundry/framework/dashboard/vendor/README.md` and that each registry row is well formed. It cannot check that the recorded `dist.integrity` is the registry's or that the files came from those tarballs. That check needs the network, so it is a separate, optional script outside the default suite:

```bash
python3 .wavefoundry/framework/scripts/verify_vendored_scripts.py
```

It downloads each recorded tarball from `https://registry.npmjs.org/` only (refusing any other URL, and checking every redirect target before it is followed so an off-registry host is never contacted, with a timeout and a size cap, honouring the standard proxy environment variables), compares the tarball's SHA-512 with the recorded integrity, and compares each vendored file with its tarball member in memory. Exit 0 means every check passed, 1 a mismatch or missing member (even when another package could not be checked), and 2 that the check could not be made and nothing mismatched (the README cannot be parsed, or a download failed or was refused). Each README table is found by its exact header line, and every row in it must match the table's format: a malformed row, an indented row, a row missing its leading pipe, or a row after a blank line inside the table (before the next `## ` heading) exits 2 and is named, never skipped. A refusal prints `refused:` (a non-registry URL, a redirect that left the registry, a tarball over the size cap) and stops a release; a download that could not complete prints `download failed:`. Run it when updating a vendored file and, when network access is available, while packaging (see **Package Wavefoundry**). The script is development-only: `build_pack` excludes it from the distribution, and its offline tests (`tests/test_verify_vendored_scripts.py`) inject the download, or serve it from a local loopback server with proxies neutralised, and never open a connection off the machine.

## Semantic Index And Offline Search

Build or refresh the local semantic index with:

```bash
wf update-indexes
```

What this does:
- checks required runtime packages
- evaluates the local embedding execution provider
- prewarms the docs and code embedding model caches
- rebuilds the project docs index (seeds + docs), semantic code index, and graph index in the foreground

**MCP search is complete when setup returns.** The default setup path treats docs and code the same: both semantic layers build in the foreground.

**Package-age guard.** When `wf setup` installs missing or out-of-range dependencies through `uv`, it passes `--exclude-newer` with a cutoff 21 days in the past, so a package release younger than that is not installed. Setup installs dependencies only through `uv` (wave `1zls6`): when `uv` cannot be found or bootstrapped, setup installs nothing and exits with guidance to rerun once access to the package index works (a mirror must be configured both in pip's settings, for the bootstrap, and in `UV_INDEX_URL`, for the dependency install) or to install `uv` through one of its official methods so it is on `PATH`; installing the dependencies with pip by hand bypasses the guard. A tool environment built by hand never passes through setup's installer at all. Setup uses an existing uv from the tool environment or an absolute `PATH` entry outside the target repository whatever its version; empty/relative entries and candidates resolving into the repository are refused. Starting from home, `/` or another directory outside the target adds no exclusion; when no target is known, lookup conservatively excludes the working directory. A no-uv refusal reports a bounded escaped sample of skipped entries and their reasons; only when neither has one does it bootstrap the exact pinned `UV_BOOTSTRAP_REQUIREMENT` as a wheel (bumped at release, see **Package Wavefoundry**). That bootstrap runs pip with `--require-hashes` against `UV_BOOTSTRAP_WHEEL_SHA256`, the recorded SHA-256 of every wheel published for the pinned version, so it installs only a wheel matching a recorded hash and fails closed otherwise: a refused hash, a network failure or a platform with no wheel installs no uv, prints that the pinned uv could not be installed with its recorded hashes (a timeout prints its own message), and setup then stops as described above. An existing uv is never checked against the hashes. Every install runs from the tool-environment folder with uv's configuration discovery off (`--no-config`, or the operator's own user or system `uv.toml`), so a repository's `uv.toml` or `[tool.uv]` never applies to the shared per-user tool environment; uv environment variables such as `UV_INDEX_URL` still do. Relative paths in the operator's uv and pip settings (for example `UV_CONFIG_FILE` or `PIP_CERT`) still resolve against the folder setup was started from. A uv too old to accept those options fails the install. `mcp` is pinned below 2 (`mcp[cli]<2`) until the server migrates to the 2.x API, which removed `mcp.server.fastmcp`; an environment that already installed 2.x is reported as needing setup, and `wf setup` reinstalls a 1.x release.

### Quick local readiness check

```bash
wf setup --check
wf setup --check --root /path/to/repo --json
```

The check reports `ready` (exit 0), `action_required` (exit 1), or `indeterminate` (exit 2).
Follow the reported action: plain setup for local preparation, a host restart for
stale loaded code, or the retained owning command for pending recovery. Do not
substitute setup for a pending upgrade continuation. The check installs nothing,
downloads no models and does not repair or rebuild indexes. It is read-only for
application data; SQLite may create or update normal WAL/SHM coordination files.
It is a bounded readiness check, not a complete integrity, freshness or search-quality audit.

Check mode accepts only `--check`, `--root` and `--json`; it rejects repair or
build options. Native Windows uses the same arguments through
`.\.wavefoundry\bin\wf.cmd setup --check`. A missing advisory setup stamp
causes live assessment, not an automatic rebuild; the check never writes the stamp.
Successful setup and upgrade cleanup write it, and MCP startup records a baseline
when no readable stamp exists and startup assessed ready. The stamp compares framework
source hashes, the configuration identity (including the framework `VERSION`) and the
setup-relevant environment. A change to `VERSION` alone is advisory when the
saved and current setup sources match and all other checks pass. A simultaneous
source change requires setup. At unchanged `VERSION`, a framework script edit
alone does not request setup. Ordinary source edits belong
to normal incremental indexing. Pending historical memory validation remains a
separate advisory and does not invalidate an otherwise usable core index.
Persistent input drift names the changed configuration path, interpreter major/minor, shared environment path or compared policy key when available. The report omits field values. When the only cause is a changing input or a database probe timeout, run the check again. The session-start hook retries once within its existing timeout; `setup --check` retains its bounded retry schedule. A mixed result reports the persistent cause. If the database assessment is still indeterminate, run the check again when the database is available. A settled check identifies the required action.
MCP startup and its existing staleness monitor use the same assessment; startup
notices use stderr so they cannot corrupt MCP protocol output.

After Git operations that change the checkout, follow `AGENTS.md` **Check readiness after Git changes**: call `index_health()` and inspect both freshness and `data.setup_readiness`. If MCP is unavailable, use `./.wavefoundry/bin/wf setup --check --json` (native Windows PowerShell `.\.wavefoundry\bin\wf.cmd setup --check --json`). This fallback does not verify source freshness. The check reports actions without automatically executing repairs; the one automatic action is the MCP server's own startup install of missing or version-incompatible declared dependencies (wave `1zfd9`).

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

To make installs happen only through setup, set `WAVEFOUNDRY_NO_STARTUP_INSTALL=1` (also `true`, `yes` or `on`, case-insensitive) in the MCP server's environment (change `2136x`). MCP startup then installs nothing, in the foreground or the background, and prints one stderr line naming the packages and the `wf setup` remedy. When only packages the server can run without are missing (today `psutil`), the server still starts and reports a `startup_install_disabled` reason in its setup readiness and `data.startup_install.status == "disabled"` in `wf_server_info`; when any other dependency is missing, startup exits with the remedy on stderr, as it does when an install fails. The switch behaves the same on Windows, macOS, Linux and WSL2, and it is not part of the setup stamp's environment identity, so setting or clearing it never asks for `wf setup`.

The startup install also checks the uv it is about to run (change `230k7`). When a package is still missing once the install lock is held, the installer runs that exact uv with `--version`, waiting at most 10 seconds. A uv below 0.13.4 (GHSA-hq85-5cpj-mr62), or one whose version cannot be read, installs nothing: the status is `uv_refused`, setup readiness carries `startup_install_uv_refused`, and the message names the uv, its version when known, and the remedy. For the tool environment's uv the remedy is `wf setup --root <root> --upgrade-uv`, which replaces it with the pinned, hash-verified uv. For a uv on `PATH`, update it with the installer that provided it, or run the same command so a pinned uv in the tool environment is used ahead of `PATH`. The server never upgrades uv, never tries another installer and never downloads anything to make this check. When only packages the server can run without are missing it still starts and reports the refusal in `wf_server_info` (`data.startup_install.status == "uv_refused"` with `uv_refusal`); otherwise startup exits with the refusal and the remedy on stderr. A startup that needs no install is not affected by an old uv, and `wf setup`'s own advisory behaviour is unchanged: it still advises and installs. The check reads the version the uv reports; it does not verify the binary, and a uv replaced between the check and the install is not detected. The behaviour is the same on Windows, macOS, Linux and WSL2.

### Onboarding

When the readiness check calls for local setup, use the default foreground build. For an existing ready checkout, refresh stale indexes separately.

```bash
./.wavefoundry/bin/wf setup
# or, after setup already exists:
wf update-indexes
```

`wf setup` checks for the required runtime packages (`fastembed`, `httpx[socks]`, `numpy`, `mcp[cli]`) and builds the project index: docs/seeds, semantic code embeddings, and graph in the foreground by default. Setup installs missing dependencies into the shared tool environment through uv. Pass `--root <path>` to target a different repository. The setup wrapper runs indexing in subprocesses to keep each pass isolated. Code indexing defaults to source files only and skips tests/generated platform hooks; add `--include-tests` or `--include-generated` when those are useful. Wavefoundry framework internals under `.wavefoundry/framework/scripts/tests/` are never included in the semantic code index.

`--include-code` remains accepted for explicit CI/full-build callers, but it is redundant with the default code-included setup path:

```bash
wf setup --include-code
```

Use the background flags only when a foreground layer must be prioritized:

```bash
wf setup --background-code  # docs/graph foreground, code detached
wf setup --background-docs  # code foreground, docs detached
```

Progress for detached setup builds is written under `.wavefoundry/logs/`. Call `index_health()` or `index_build_status(layer="code"|"docs")` to check whether a background build is still running.

### Embedding provider diagnostics

When setup needs local execution, its provider probe reports a line such as:

```text
Embedding provider: selected=CPUExecutionProvider; providers=['CPUExecutionProvider']; available=[...]; reason=...
```

Provider priority is CUDA/NVIDIA first, verified Apple CoreML second, explicit secondary ONNX
providers such as DirectML/OpenVINO/MIGraphX/ROCm third, then CPU. There is no generic GPU tier.
On NVIDIA machines, setup plans the `fastembed-gpu` dependency path when `nvidia-smi` reports a
GPU. If the machine has NVIDIA hardware but ONNX Runtime still does not expose
`CUDAExecutionProvider`, setup continues on CPU and prints a remediation hint to install a
CUDA-capable FastEmbed/ONNX Runtime stack, then rerun setup.

On Apple Silicon, setup checks CoreML for correct results without requiring a speedup.
CoreML can delegate unsupported operators to CPU. In one measurement, a full framework
docs rebuild took about 420 seconds under CoreML and 422 seconds on CPU. The
`WAVEFOUNDRY_EMBED_PROVIDER_MIN_SPEEDUP` gate (default 1.25×) still applies to the secondary ONNX
providers (DirectML/OpenVINO/MIGraphX/ROCm), and CUDA is selected from availability without a probe.

Operators can force a provider family for diagnosis with `WAVEFOUNDRY_EMBED_PROVIDER`:
`cpu`, `cuda`, `coreml`, `directml`, `openvino`, `migraphx`, or `rocm`.

### Setup service selection and early compatibility refusal

A qualified Tensorwell service skips local model preparation for covered workloads.
The setup child must be able to select that service itself; an MCP process reporting
Tensorwell available does not establish reachability from a restricted child.
Selection messages identify the observed reason, not proof that inference ran.

If setup or `wf_gpu_doctor` reports a CoreML save failure, follow **Setup on a new
machine or after a pull** above. Keep the cached weights. A local install can run
without Tensorwell. Restore service access in the setup process only if the
diagnostic identifies a problem with a service you intend to use.

An ordinary update refuses a change between `full` and `int8`. Forcing
`WAVEFOUNDRY_EMBED_PROVIDER=cpu` can select INT8. It bypasses the automatic
recovery that preserves an existing `@full` index. Reserve `wf setup --full`
for a deliberate rebuild that may change precision.

### Upgrade rebuild requirement

When a pack upgrade bumps `CHUNKER_VERSION`, a full rebuild is required for both docs and code layers — file hashes alone will not detect this. The full rebuild takes approximately 6 minutes (docs ~2.5 min + code ~3.5 min).

`index_health` will emit a `chunker_version_mismatch` advisory (distinct from `index_stale`) when the index was built with an older chunker version. If you see this advisory, run:

```bash
wf setup --full
# explicit CI/full rebuild form, equivalent for code inclusion:
wf setup --full --include-code
```

If the repo needs extra project index roots beyond the default, declare them explicitly in `docs/workflow-config.json` under `indexing.project_include_prefixes`. Use repo-relative `docs` and `code` lists rather than one-off booleans. Wavefoundry uses this in self-hosting mode to include `.wavefoundry/framework/scripts` in project code search without changing the default for ordinary target repos.

To keep a folder of evidence that quotes retired names on purpose (for example upstream merge baselines) out of the upgrade's retired-surface reconcile scan, list it under `reconcile_scan.excluded_dirs` in the same file, for example `"reconcile_scan": {"excluded_dirs": ["tools/upstream-sync/baselines"]}`. Entries are repo-relative folders matched by prefix; anything under `docs/` or a dot-directory, overlapping a registered carrier or the plans or waves root, absolute, or naming a file is refused and excludes nothing, and `AGENTS.md`, `CLAUDE.md` and `WARP.md` inside an excluded folder are still scanned. The upgrade summary lists each excluded and refused folder.

Structured-format directories (wave `1wfsl`, `1wdvr`): the code index covers every
`SOURCE_CODE_EXTENSIONS` format including YAML/JSON/TOML across the WHOLE repository by
default (everything outside `.wavefoundry/`, the corpus exclusions, and ignore files), so
OpenAPI specs, JSON Schemas, and infrastructure manifests in ordinary directories are
searchable with no configuration. When spec content is missing from `code_search`, check
`.gitignore`/`.aiignore` first (the walk respects both); for `.wavefoundry/`-nested content
(self-hosting), opt the curated subpath in via `indexing.project_include_prefixes.code`; then
rebuild (`wf update-indexes` or MCP `index_build(content='code', mode='update')`) and verify
with a `code_search` query. Detected OpenAPI / JSON Schema / AsyncAPI files and
GraphQL SDL / Protobuf files chunk structure-aware with breadcrumbed prose units
(measured default-on per format; override `indexing.spec_aware_chunking`). The DOCS layer
serves documentation content — doc-kind prose chunks (markdown, reStructuredText, and
AsciiDoc sections, plain-text/extensionless docs, docstring doc chunks, HTML/XML element text,
notebook markdown cells) plus `doc-code` chunks for the fenced code blocks, code-directive
bodies, listing blocks, and notebook code cells extracted from those formats AND standalone hand-authored diagram
files (Mermaid `.mmd`/`.mermaid`, PlantUML `.puml`/`.plantuml`, Graphviz DOT `.dot`/`.gv` —
one title-or-stem-breadcrumbed unit per file), filterable via
`docs_search(kind='doc-code')` (non-exhaustive; chunk-kind routing is the authority;
prompt-kind files keep fences inline; tool-generated diagram formats contribute extracted labels, never raw serializations) — while
machine-authority files (per-wave `events.jsonl`, memory-archive bodies, the secret-scan
findings ledger) stay excluded by path predicates and route through typed tools. CSV is never
indexed (use a markdown carrier page); `indexing.walk_reinclude_filenames` can restore a
name-layer-excluded filename but never overrides the binary/sniff/machine-authority layers.
Never widen prefixes into secret-bearing or machine-authority artifacts. The canonical
carrier of this guidance is seed 211's Index Scope section (mirrored in `docs/agents/investigator.md`).

### Dependency version sync on upgrade

The tool-venv dependency check is **version-aware**: when a pack pins a new version of a dependency (e.g. `apsw==3.53.4.0`), `wf setup` — and `wf_upgrade`, whose phase-4 index step already runs the same `ensure_deps` check — move an **existing** install to the pinned version, not just fresh installs. An exact (`==`) pin installs exactly that version (including downgrading a newer build to the framework's validated one); a range pin (`>=`, `<`) leaves any satisfying installed version untouched. Unpinned dependencies keep presence-only behavior (installed → not touched). Model weights are refreshed the same way — `prewarm_models` runs on each phase-4 setup invocation, so new/changed embedding and reranker models download during the upgrade. No separate command is needed for either.

### Update vs rebuild — decision table

| Situation | Action |
|---|---|
| Docs changed during a wave (post-edit hook ran automatically) | No manual action needed — MCP tools trigger a background refresh on write |
| Hook didn't run (Codex, Warp, or non-hook env) and docs feel stale | **Update:** `index_build(content="docs", mode="update")` — re-indexes changed files only |
| `index_health` reports `index_stale` | **Update:** `index_build(content="docs", mode="update")` |
| `index_health` reports `index_missing` | **Update (creates index):** `index_build(content="docs", mode="update")` or `wf update-indexes` |
| `index_health` reports `chunker_version_mismatch` after a pack upgrade | **Full rebuild required** — file hashes alone won't detect the version change. See *Upgrade rebuild requirement* above |
| `index_health` reports `chunk_index_undercovered` (lexical FTS/registry materially behind canonical SQLite chunks) | **Derived rebuild:** `index_build(content="fts")` — rebuilds the derived FTS/registry from canonical SQLite chunks, embedding-free, in seconds; any ordinary build's reconcile also backfills it (including zero-change builds) |
| Code navigation (`code_search`, `code_read`) feels stale or was never built | **Code update:** `index_build(content="code", mode="update")` — or `wf update-indexes`. Since wave 1sc7c each semantic layer tracks the hash it last embedded per path (index database `layer_path_state`), so a scoped update always detects the layer's own staleness — the historical no-op (content-scoped builds stamping hashes they never embedded, with the post-edit hook running docs-only) is fixed, and previously poisoned repos heal automatically on their first post-upgrade build (empty layer state reads as all-stale; vectors are reused by content hash, so the heal re-chunks without re-embedding unchanged content) |
| Framework seeds changed in the Wavefoundry source repo itself | **Project docs update:** `index_build(content="docs", mode="update")`; framework seeds are folded into the project docs index |
| First install / clean environment | `wf setup` (docs, code, and graph foreground) |
| CI deterministic full build | `wf setup --include-code` (~6 min, explicit docs and code synchronous form) |

**Update** re-indexes only changed files (fast, uses file hashes). **Rebuild** (`--full` / `mode="rebuild"`) ignores hashes and reprocesses everything — use it when `CHUNKER_VERSION` changed. For corruption, follow the preservation and recovery guidance below before attempting a rebuild.

After an ordinary upgrade, if search still looks missing or stale, stop and verify that the upgraded MCP server has been restarted before rebuilding anything. There is a single semantic index — the project index at `.wavefoundry/index/` — and framework seeds fold into that project docs index at setup/upgrade; there is no separate framework index to rebuild.

Since wave 1seav every search response tells you WHY it degraded: check `search_mode` (`lexical_fallback` = BM25 from compatible stored FTS rows; `live_fallback` = no usable indexed rows for the docs request) and `fallback_reason` (`model_unavailable`, `index_not_ready`, `query_failed`, …) before reaching for `index_health` — the explicit health verdict is still authoritative when you need layer-level detail. In clients that do not execute the post-edit hook path, assume manual reindexing is required after meaningful docs changes.

**State recovery (wave 1sed7 — SQLite-only):** `.wavefoundry/index/index.sqlite` is the sole index state authority for semantic and graph content; there is no `meta.json`. Since wave 215sy, `code_ask`, `code_search` and `docs_search` can serve compatible stored rows during building or interrupted epochs using one read transaction, with `index_coverage.complete: false` and an `index_coverage_incomplete` warning. A missing match is not proof of repository-wide absence. An `index_not_ready` refusal means the tool could not obtain usable indexed rows or a consistent read; check `index_build_status` and retry after the build completes. This advisory availability does not establish index readiness. The unified store now holds canonical chunks, vectors, and auxiliary state as well as readiness. A missing index can be rebuilt from repository sources, but lost vectors must be regenerated and auxiliary state may not be recoverable from those sources. A corrupt or unsupported store is preserved and refused; ordinary indexing does not silently replace it. Retain the database, WAL/SHM files, and migration receipt together, diagnose the runtime/filesystem error, and use an explicit recovery procedure before retrying. After conversion, retired Lance tables are no longer a recovery source. A legacy `meta.json` from a pre-1sed7 install is never read by anything — not even the upgrade's version probes (an absent/empty store reads as unknown, which forces convergence) — and is removed automatically after the first successful build. Never treat a failed build's output as current: a build reporting `failed: true` exits non-zero through CLI/setup/hooks/MCP subprocess callers. After a verified precommit source refusal, it may restore the previous completed snapshot and explicitly report that readers can serve historical content. This is availability, not current-source freshness. Crashes, uncertain commits, postcommit failures and unproven recovery remain fail-closed for publication and readiness; question tools may still serve compatible stored rows under the partial-read contract. An interrupted build (`index_build_status` reports `state: "interrupted"`) heals with any ordinary build run — a zero-change retry reconciles derived state, refreshes bookkeeping, and republishes readiness without re-embedding. The derived-FTS rebuild (`content="fts"`) and `index_optimize` are restore-only maintenance: they refuse on a store with no completed build epoch rather than manufacturing readiness, and an optimize that ends with an unreadable table deliberately leaves affected readers failed closed until a build repairs it.

When diagnosing index database anomalies (missing lexical results, unexpected reconciles, provisioning questions), check the persisted store log first: `.wavefoundry/logs/index-state.log` records the one-time diagnostics — cold-store provisioning, crash-window reconciliation, reconcile skip reasons, and legacy-FTS drops — that previously appeared only on the build process's raw stdout/stderr (wave 1sbfk). It is bounded and best-effort; the absence of a line is not proof an event didn't happen, but a present line is authoritative.

Wavefoundry MCP doc-mutating tools also request a detached background project-index refresh after successful writes. The MCP process additionally polls for stale inputs after the configured index quiet period and recovers completed/zombie children or recycled PID records before deciding a refresh is still active. Automatic project refreshes pass `content=all` so docs and code converge together. Inspect `index_health.data.background_monitors.index` for the monitor's configured/alive and latest stale/trigger/reason state; use `index_build_status.lock.held` for the authoritative live-build decision. Both automatic paths are best-effort and non-blocking, so run `index_build` when a deterministic completion boundary is required.

Context Efficiency uses a separate trigger hierarchy. Eligible accounting is written through to SQLite immediately. Claude Code renders a dedicated main-session `Stop` adapter that schedules portable `wave.md` projection, while every MCP server supplies the same accounting-neutral operation after an unchanged-generation quiet period. Configure the latter with `context_efficiency.projection.quiet_period_seconds` (default 120, clamped 90–600) and inspect `index_health.data.background_monitors.context_efficiency_projection`. Automatic projection defers under the shared source-mutation guard while a build reads sources, retaining pending work for a later poll. Missing-map resource generation uses the same guard. Builders retry caught source drift once with entirely fresh preparation; repeated drift reports refusal and actual reader availability. This does not change index cadence or replace operator-triggered lifecycle/reload/upgrade publication barriers.

**First clone in Codex:** Codex will prompt you to trust the project directory the first time you open it. Accept the prompt — the project-local `.codex/config.toml` (Wavefoundry MCP registration) only loads once trust is granted. No additional setup is required; `.codex/config.toml` is committed to the repo and generated by `render_agent_surfaces.py` on upgrade.

`index_build` accepts: `content` (`docs` | `code` | `all` | `graph` | `map` | `fts`), `mode` (`update` | `rebuild`). It targets the single project index/graph (the separate framework layer was removed in wave 1p4ww). Successful responses include structured `stats` confirming file count, chunk count, and whether the run was already up to date. `content="fts"` (wave 1sc7c) rebuilds **only the derived lexical layer** (FTS5 tables + chunk registry) from scratch off the canonical SQLite chunks — embedding-free, in-process, seconds; the clean recovery for an under-covered or corrupt lexical layer (`mode` is ignored, always from-scratch).

## Docs Gate

Same checks whether you run **`wf_validate_docs`** / **`wf_garden_docs`** over MCP or the bin scripts below.

`wf docs-lint` validates:
- Required prompt docs exist under `docs/prompts/`
- `docs/prompts/prompt-surface-manifest.json` `framework_revision` matches `.wavefoundry/framework/VERSION`
- Required metadata fields (`Owner:`, `Status:`, `Last verified:`) on canonical docs
- Wave and journal root directories exist

`wf docs-gardener` refreshes stale metadata timestamps.

Every framework writer that edits an existing file in place, including the
gardener, leaves an unchanged file's bytes and modification time intact. Edits
to a file with uniform endings keep that convention. A file with no endings
yet gets LF. For mixed endings, the writer aligns lines when the old line
count times the new line count is at most 1,000,000. Aligned lines keep their
endings, and new or replaced lines take the original majority ending (CRLF
on a tie). Above that budget the writer uses the majority ending throughout.
All paths honor the edit's requested final newline or unterminated last line.
The rule lives in `line_endings.py`, and the census in
`tests/test_line_ending_census.py` keeps every writer on it. New files and files the
framework generates in full are LF on every platform. The explicit writes do not
depend on Git's `core.autocrlf` setting or on `os.linesep`. Managed
review-policy/protocol regions accept either convention; review-event JSONL
ledgers retain their LF-only contract.

Install/setup/render/upgrade put LF checkout defaults for `docs/**/*.md` and
`docs/**/*.json*` in a leading managed `.gitattributes` region. Project-authored
rules below it can override these defaults, including explicit CRLF or binary
exceptions. Loose docs rules stay project-owned; the separate trailing launcher
region keeps its existing LF hooks/launchers and CRLF Windows batch policy.
The same leading region sets LF checkout for text under the packaged framework
folder. Git preserves compressed archives and dashboard vendor files verbatim.
A project rule below the region can override these defaults. A fresh checkout
uses the new attributes once the target tracks them. Rendering leaves staged
content and the bytes of existing framework files alone.
Repeated rendering adds no rewrite when the bytes are unchanged. Attributes
control Git checkout, not an editor's or Python's writes; upgrades do not change
Git configuration, renormalize the index or add a conversion pass. An operator
who wants to normalize existing tracked docs can review and run
`git add --renormalize docs` separately; adding defaults does not rewrite the
existing working files immediately.

A malformed managed docs-default region stops rendering before writing
`.gitattributes`. Restore its matching markers or remove the damaged managed
region, preserving project rules, then retry.

Full and incremental docs lint run the blocking `markdown_control_character` check. It flags C0 controls except TAB, LF and CR, plus DEL and all C1 controls. Closed or completed record folders, the record archive and the memory archive are exempt. At each reported file, line and column, delete the character or replace it with visible text such as `U+001B`. The first ten findings per file include coordinates. For longer lists, the final line gives the total.

**Secrets scanning** runs in the docs gate, but in **record-only** mode (wave 1p5pz). `wf docs-lint` runs `wave_lint_lib/secrets_validators.py` against the merged ruleset (`.wavefoundry/framework/scan-rules.toml` + `docs/scan-rules.toml`) and **records** new matches to `docs/scan-findings.json` as `pending` — but it does **not** fail on secret findings. Invalid configuration, malformed suppression directives and incomplete scans of eligible files are errors; record-only describes finding disposition, not permission to report an unfinished scan as successful. For an on-demand scan use `wf_scan_secrets(mode="full")` (MCP) — incremental mode invalidates scan currency when rule, profile, supporting asset or runtime-path policy identity changes. **The `wf_close_wave` secrets gate is the sole enforcement point**: `pending` and `suspected-secret` entries hard-block close until classified (via the security reviewer, `seed-213`); `confirmed-secret` is **non-blocking** and surfaces a standing reminder; `false-positive` (cleared) passes.

Both subcommands are dispatched by the single cross-OS `wf` (bash) / `wf.cmd` (Windows) shim under `.wavefoundry/bin/`, which routes through `wf_cli.py` to the corresponding scripts under `.wavefoundry/framework/scripts/` (`wf docs-lint` → `docs_lint.py`, `wf docs-gardener` → `docs_gardener.py`). This repository does not ship repo-root `./docs-lint` or `./docs-gardener` shims. **Agents should use MCP `wf_validate_docs` and `wf_garden_docs` first**; reserve **`wf docs-lint`** / **`wf docs-gardener`** for hooks, CI, and hosts without MCP.

### Exclude runtime artifacts

The scanner skips descendants of `cache`, `index`, `logs`, `dist`, `work` and `locks` immediately inside a declared framework namespace, at any nesting depth. This boundary applies independently of Git, including forced-tracked files, non-Git projects and explicit file lists, before candidate content is read or hashed.

Distributions own `SCAN_RUNTIME_ROOT_NAMES` in `.wavefoundry/framework/scripts/wave_lint_lib/constants.py`. Upstream defaults to `(".wavefoundry",)`. A fork can extend that tuple at merge time, for example:

```python
SCAN_RUNTIME_ROOT_NAMES: tuple[str, ...] = (".wavefoundry", ".waveforge")
```

This declares scanner namespaces; it does not relocate framework files or change retrieval exclusions. Each name starts with a dot and an ASCII letter or digit; remaining characters may be ASCII letters, digits, dots, underscores or hyphens. Empty or malformed declarations refuse scanning, including otherwise empty or cache-current work. Paths and wildcards are not accepted.

Names and runtime directory components match literally; slash and backslash separators are normalized. Only descendants match: `.wavefoundry/cache` as a file, `.wavefoundry/cache-tools/`, `.wavefoundry/project/cache/`, and source under `bin` or `framework` remain eligible under existing policy. The older lock-path protection retains its separate case-insensitive behavior. Excluded runtime data is outside scanner coverage, not established safe. Both cache owners include the declaration and path-policy implementation in scan currency; policy changes revisit unchanged files and apply the same existing excluded-observation cleanup without rewriting unrelated dispositions or confirmations.

### Qualify scanner rule imports

The explicit `betterleaks-v2-8f376ff9` profile implements the offline semantics required by the pinned 474-rule configuration. Wavefoundry owns the Python implementation; [the scanner notice](../../.wavefoundry/framework/scan/NOTICE.md) retains upstream rule and asset provenance. Engine and worker qualification precedes default activation; the default now selects this profile. Keep the prior configuration's provenance for recovery; do not silently restore it after an operator-selected ruleset fails. The implementation and activation evidence belongs to wave 22lwp/change 22o94, not to the rule count alone.

Framework configurations without `wavefoundryProfile` retain the legacy CEL path. A project file without that field inherits the framework's profile; explicitly mixed profiles refuse. Project same-ID replacements retain their position, and disabled-framework-rule processing still precedes project additions. Custom filters must match the selected profile. The current downstream projects report no custom detection rules, so no migration is needed for those reported configurations; this does not promise automatic translation of arbitrary legacy filters. Project-wide Expr filter/prefilter overrides are not supported: use supported rule filters or the existing project allowlist.

The scanner profile uses Python only, with no shipped executable helper or new runtime package. `.wavefoundry/framework/scan/` contains the pinned `cl100k_base.tiktoken.gz`, `words.txt.gz`, `manifest.json` and `NOTICE.md`. Integrity checks and bounded decompression precede use. Missing or corrupt assets require a visible incomplete result; they must not silently disable a filter or trigger a download. Imported validation, analysis and revocation instructions are never executed.

Parsing, regex/filter compilation and evaluation run in an owned worker with a 115-second operation deadline and at most four seconds of bounded cleanup. Timeouts, crashes, invalid responses and resource limits cannot fall back to unbounded serial scanning or mark affected files clean in either cache producer. Eligible-file byte, line-count and match limits are incomplete failures. The bounded worker receives the complete text rather than dropping long lines through the legacy line-length guard. Path-only PKCS#12 detection uses metadata without reading binary bytes; intentional binary omissions remain visible coverage limits.

`inspect_ruleset_compatibility` in `wave_lint_lib.secrets_validators` is a bounded, opt-in diagnostic, not a new MCP tool. For the explicit upstream profile it configures the owned worker, compiles the configuration and verifies packaged assets without scanning content or evaluating match filters. Legacy imports retain the static subset inspection, capped at 1,024 rules, 64 fields per table, 16,384 regex characters, 32,768 filter characters and 4,096 retained issues. A worker or budget failure is incomplete; an invalid configuration is unsupported. `within_checked_subset` proves only the checks that ran. It does not prove detection, extraction, safe scan cost, policy correctness or upstream equivalence.

Qualify every adopted rule's full-configuration detection, extraction, suppression and component contribution through actual scanner consumers, using pinned reference outputs and independent negative controls. The reference corpus exposes 473 rule IDs; the remaining `polymarket-address` is deliberately unreferenced and suppressed, so preserve its full-configuration nonreporting and separately labelled isolated detector control. The 169 rules without upstream negative fixtures still require meaningful independent coverage. Candidate performance, complete semantics and package/platform results must be reported separately; native Windows execution is not established.

Preserve local policy, redaction, JWT handling, exclusions and confirmation authority. Rules/profile/asset changes must rescan unchanged candidate files through both cache producers while retaining existing dispositions. An incomplete scan is not a clean result and cannot clear pending findings from partial output. Review observations through normal finding tools rather than rewriting confirmation history. Outstanding eligible-file failures remain failures across unrelated scans and cache hits; a complete retry, proven removal or currently applicable explicit exclusion retires them. Close reports `secret_scan_incomplete` while they remain. The scanner checks fixed input limits on read size, decoded size and newline count before detection. A retry with the same scanner, policy and file still reaches the same limit. The completion row's `remedy` names the anchored `[allowlist] paths` entry for the file. Intentional policy exclusions are reported separately and do not become failures merely because they omit content. Unreadable completion evidence is an error; missing history proves no prior whole-tree coverage. This repository's existing test/specification exclusions remain limits on any clean result.

For a regular file larger than 5 MiB with an unfamiliar suffix, the scanner checks a bounded window of ZIP metadata. It reports a recognizable single-disk ZIP as an intentional binary omission and still evaluates path-only rules in the upstream profile. The check reads at most 65,655 bytes of the archive and does not open or decompress entries. Oversized record documents, text and files with unrecognized ZIP metadata remain incomplete. To verify a downstream upgrade, scan the same ZIP under its original `.zip` name and an unfamiliar suffix. Both should report binary omissions. Run the same check with an oversized text file to confirm it still reports one incomplete scan.

Supported updated upgrade runners inspect project rules against the incoming profile before publishing it. Unsupported fields and filter syntax require an explicit repair; no automatic CEL translation or local-rule overwrite occurs. See the shipped [compatibility and external-scanner guidance](../../.wavefoundry/framework/README.md#secret-scanner-compatibility) for migration, first-rescan triage and narrow fixture exceptions. These instructions reach distributions; an old runner still needs its own supported upgrade path.

## Framework Script Hygiene

Run the tests:

```bash
python3 -B .wavefoundry/framework/scripts/run_tests.py
```

**Bytecode cache (changes `1zyv1`, `206fi`).** Ordinary framework processes write Python bytecode under `.wavefoundry/cache/pycache/`, never into `__pycache__` beside the framework sources:

- **Location.** Derived from the location of `bytecode_cache.py` alone (`<root>/.wavefoundry/framework/scripts` maps to `<root>/.wavefoundry/cache/pycache`); a copy of the scripts outside that layout runs uncached. The directory is gitignored (managed `.gitignore` block) and is outside the pack, the receipt hash, the project index, the secrets file set and the reconcile scan.
- **Scope and integrity.** The ordinary prefix applies process-wide, including standard-library and site-packages imports. Python can execute cached bytecode from this repository folder instead of installation-local bytecode. Source digests, vendored-source verification and pack integrity checks do not authenticate cached bytecode; version flushing is housekeeping, not authentication.
- **Flush.** A stamp file records the bytes of `.wavefoundry/framework/VERSION`; the first cache-enabled process that sees a different version renames the cache aside and removes it without following links. Read-only or disabled processes neither inspect the stamp for cache adoption nor flush the cache. No upgrade step is involved.
- **Opt-out.** `PYTHONDONTWRITEBYTECODE=1`, `python3 -B`, explicit `read_only=True` configuration or `WAVEFOUNDRY_DISABLE_BYTECODE_CACHE=1` clears the active prefix, disables project-cache reads and writes after configuration, and prevents creation, flushing, warming and pruning. Repeated configuration cannot override a stronger opt-out. This policy does not validate planted bytecode. For externally configured direct invocations, unset `PYTHONPYCACHEPREFIX` before launching Python: the interpreter applies it before framework configuration, and the disabling switch cannot undo startup imports already executed.
- **Test runner.** An ordinary top-level `run_tests.py` run may flush on a changed version, warm the cache with `compileall` (framework scripts plus each interpreter's stdlib, purelib and platlib) and prune temporary-directory mirrors. It never overrides `-B`, `PYTHONDONTWRITEBYTECODE` or the disabling switch. Controlled read-only workers and second-profile children launch with `-B` and without `PYTHONPYCACHEPREFIX`; child-run identity is independent of the prefix. The upgrade graph-builder identity probe and role-link preview likewise launch without the inherited prefix and configure read-only. The framework does not export its prefix to unrelated product, sensor, git or uv children.
- **Platforms.** macOS, Linux and WSL2 mirror absolute source paths under the prefix (a checkout used from both Windows and WSL2 gets separate mirrors). On native Windows the mirrored path drops the drive letter, a long path past the 260-character limit or a locked `.pyc` only skips caching, a flush blocked by open handles leaves caching off for that process, and a junction or other reparse point is refused like a symlink. The Windows behavior is inferred from CPython's documented behavior and has not been run.

A stray `__pycache__` under `.wavefoundry/framework/` is a defect to report, not routine cleanup. `run_tests.py` still removes any it finds under the framework directory before and after each run.

## Disposable work

Use the lifecycle-reported `.wavefoundry/work/<wave-id>/` (resolved unique prefix, without a `waves/` subdirectory) for shared temporary files. Include its path and availability notice in coordinator briefs. Optional `receipts/`, `reviews/`, `tests/` and `scratch/` directories are created only when needed. Successful mutating Create/Prepare/Implement/Reopen calls establish ownership lazily; read-only calls and dry-runs create nothing. Existing host permissions apply. Unavailable work adds no lifecycle gate, and unrelated pre-existing directories are never adopted silently.

Write every file you create for a wave, including coordinator briefs, logs, captured test output and build output, inside that wave's own work folder, in a child folder when that helps; never write a file directly in `.wavefoundry/work/`. Before the wave exists, keep the content in task context until a lifecycle call reports the work area. `wf_audit` and close report files and links left directly in the work root as the advisory `work_root_loose_files`. If you wrote such a file for a wave, move it into that wave's folder while the wave is open, or delete it. Leave any other loose file in place, including one you are not sure you wrote (a name that starts with a wave id does not prove who wrote it), and report it to the operator, who decides. Never move a file you did not write into a wave's folder: close removes that folder with everything in it.

The managed `.gitignore` block includes `.wavefoundry/work/` on install and upgrade while preserving unrelated rules; tracked scratch is reported, never automatically untracked. Machine-authority/index and reconciliation exclusions omit the exact work prefix, and repository-state observation omits its files even if tracked. Framework input hashing and packaging traverse only `.wavefoundry/framework/`, a sibling of work; genuine source changes remain detected.

Keep work through planned, ready, active and paused states. Before finalizing evidence, preserve unique proof in maintained records, tests or explicitly retained evidence; new durable approvals must not rely solely on scratch paths. For example, place a trial capture in `.wavefoundry/work/12345/tests/probe.log`, record its command, exact source identity, final result and limitations in that wave’s `wave.md`, and promote a unique reproducer into a maintained test or cited evidence outside work. After closure removes the capture, the final claim still has a durable explanation and reproducible basis. Do not rewrite immutable ledger references or migrate historical evidence automatically.

Only successful operator-authorized whole-wave closure attempts cleanup of the verified owned area, after the lifecycle transition commits. Dry-run, failed close and single-change close preserve work; cleanup failure is advisory and an authorized repeated close may retry. Reopening creates a new generation protected from stale cleanup. Native Windows supports cleanup when the `ctypes` API and ABI checks pass at startup and each operation verifies its handles. If the backend is unavailable, close preserves work, preview issues no token and apply refuses with `safe_work_io_unsupported`. No sweeper, expiry, process killing or new approval authority is introduced. Work that close leaves in place is reported, not deleted: the advisory `work_retained` diagnostic at close, `work_leftovers_present` at every later close, `wf_audit`'s `data.work_root` and the upgrade summary's `work_leftovers` keep it visible until someone removes it. Files and links left directly in the work root are reported the same way, by `wf_audit` and at close as the advisory `work_root_loose_files`; the upgrade summary does not list them.

On POSIX, new owner records bind the root and work directory through nonzero inode continuity, permitting actual case aliases and same-filesystem root renames. Persisted device IDs are diagnostic history, never equality requirements across reboots. Legacy records without root identity preserve work when a rename cannot be proved. Snapshot reads may reuse a positively verified internal publisher construction link, with no deletion during reads; external or unproved links still require full review. Receipt snapshots still require POSIX descriptor operations. Native Windows uses full review when snapshots are unavailable. Cross-volume moves remain unqualified.

Windows Server 2025 build 26100 with CPython 3.12.10 passed the native cleanup tests. For [native verification](../references/native-windows-support.md#wave-work-cleanup), record OS and Python versions, dry-run warnings, nested cleanup, link targets, substitution attempts, stale generations and tokens, and partial failures with a locked file. Check the unchanged descriptor path on macOS and Linux.

Ordinary `wf setup` remains supported when `wf` resolves to the repository's Wavefoundry launcher. The launcher selects its owning project as the working directory, validates the dispatcher and stops before Python if ownership or changing directory fails. When it changes directory, a bounded stderr notice names that directory; an explicit `--root` still selects the setup target and all arguments pass through unchanged. No Git checkout or PATH installation is required by these checks. Explicit-root recovery commands preserve a separately selected target and avoid ambiguous launcher lookup, including the Windows Firewall name collision. POSIX behavior is exercised through the emitted launcher; Windows ordering and formatting have controlled checks, not native qualification.

Setup recovery results expose executable argv separately from the display command and its shell dialect. Windows display commands are PowerShell, not Git Bash; consumers should use the argv with their own shell or process launcher. The pure command owner is usable before Python 3.11 validation.

Setup recovery actions use the absolute repository launcher, including `.wavefoundry/bin/wf.cmd` on native Windows, rather than relying on bare `wf` lookup. Explicit `--model-bundle PATH` or `WAVEFOUNDRY_MODEL_BUNDLE=PATH` can select a bundle under any name; model-set, hashes and license validation still control adoption. A filename-only hint inspects at most 512 entries per distinct search folder (at most 512 times the finite folder count), so crowded earlier folders do not consume the Downloads allowance. A truncated quoted label includes an ellipsis within its 120-character budget. The hint may name one unverified current-model-set archive ignored by exact-name discovery. It selects nothing, and absence of a hint does not establish that no archive exists.

## Close gate: the framework test receipt

`run_tests.py` records every successful WHOLE-suite run in
`.wavefoundry/framework/test-cache.json` with an `inputs_hash` covering every
file under `.wavefoundry/framework/` except `VERSION`, `MANIFEST`, the cache
itself, `test-run.lock`, and the `index` / `__pycache__` / `.pytest_cache`
directories, so the receipt self-invalidates the moment any framework file
changes.

`wf_close_wave` VERIFIES that receipt (wave `1wur7`). It requires
`result == "ok"` with an `inputs_hash` matching the current framework tree, and
reports a missing, red, stale, or unreadable receipt as `framework_test_receipt_not_proven`
rather than assuming green — `_write_cache` only ever records successful runs, so
"no receipt" means "not proven", never "passed". The gate runs no suite and
spawns no subprocess: record a fresh receipt yourself with
`python3 -B .wavefoundry/framework/scripts/run_tests.py`.

**Scope, stated exactly.** The hash covers `.wavefoundry/framework/`, so only
receipt STALENESS is framework-scoped: a docs edit does not invalidate a receipt.
But the receipt is written only on a whole-suite pass, so a suite failure
triggered by content under `docs/` prevents a NEW receipt from being written.
When the framework tree also changed, the standing receipt is stale and close is
blocked; in a documentation-only wave a current green receipt persists and close
is not blocked despite a red suite.
A green receipt therefore attests the framework code, not the tree. Describe it
as neither a whole-repository guarantee nor a whole-repository exemption.

**Run the suite last.** Any edit under `.wavefoundry/framework/` invalidates the
receipt, a seed edit made during closure included. The check itself costs
milliseconds; the remediation is a full suite run, so sequence the suite as the
final step before close rather than the first. Where
`.wavefoundry/framework/scripts/run_tests.py` is absent (every repository that
consumes the packaged framework — `build_pack.py` excludes the runner,
`scripts/tests`, and the receipt) the check is a documented no-op that neither
blocks close nor claims proof.

This is what keeps the whole-suite requirement machine-visible now that it no
longer belongs in per-change acceptance criteria; see **Writing Acceptance
Criteria** in `change-workflow.md`.

## Wave Framework Pack Upgrade Verification

The optional `--with-embedded-models` build adds `wavefoundry-<semver>.<build>.with-models.zip` and implies `--with-models`. It preserves the lean and standalone assets, one VERSION stamp and identical framework bytes. Release modes publish this exact three-asset set when requested. Models are built from warmed cache without downloads.

The combined archive is directly upgradeable. An existing 1.31.0 runner needs its executable entry after host quiescence: `python3 <combined.zip> --root <repo> --confirm-hosts-stopped`. The fresh runner retains the verified outer source for resume. Current discovery collapses equal-build variants with lean preferred, preserving ordering between distinct builds. Explicit selection remains authoritative. Use the returned recovery command rather than deleting retained artifacts.

Setup and upgrade validate the embedded model bytes even when reusing a verified cache. They check the companion hash and validate its contents against the installed model manifest. Invalid payloads stop the operation without a network fallback.

When a new framework version is available, upgrade using this procedure:

**Bring the pack in:**

Option A (single release package): A protocol-2 installation may select `wavefoundry-<version>.zip` directly with `--pack`. A protocol-1 installation uses that same file, stops the dashboard and every attached agent/MCP host, and runs `python <package>.zip --root <repo> --confirm-hosts-stopped`. The package contains and verifies the exact bridge and feature payload bytes, performs both hops, and returns the restart or retained-checkpoint recovery action. The internal bridge zip/bootstrap/selection remain builder composition inputs and are removed from `dist/` after assembly. The upgrade seed (`seed-160`) carries the complete recovery flow.

The upgrade also migrates the review policy explicitly: legacy enabled projects become `wave_review.enabled=true, delivery_mode=targeted`, while legacy disabled projects become `enabled=false, delivery_mode=disabled`.

Option B (direct merge): Merge or copy into `.wavefoundry/framework/` then run **Upgrade wave framework**.

**What the unpack step ignores:** archives with other names and zips outside the repository root.

**After bringing in the pack:**

```bash
# Run framework tests
python3 .wavefoundry/framework/scripts/run_tests.py

# Run docs gate
wf docs-gardener && wf docs-lint

# Review diff of pack changes, hooks, docs/prompts/, manifests
# Then commit (operator-owned — see Git commits below)
```

**Upgrade-path checks for new features (2026-04-30+):**

- Host MCP surfaces updated by `wf render-surfaces`:
  - `.cursor/mcp.json` contains `mcpServers.wavefoundry`
  - `.mcp.json` and `.junie/mcp/mcp.json` include the Wavefoundry stdio entry when those hosts are used
- The canonical cross-OS `wf` / `wf.cmd` dispatcher exists under `.wavefoundry/bin/` and resolves to packaged scripts via `wf_cli.py`:
  - `wf docs-lint` → `docs_lint.py`
  - `wf docs-gardener` → `docs_gardener.py`
- MCP recovery tools from the upgraded server are available:
  - `wf_audit` (combined wave + lint + index check)
  - `index_build` (deterministic project index rebuild path)

**Auto-Investigate routing (agents — apply on every upgrade when Investigator is in the pack):**

Agents running **Upgrade wave framework** must follow `docs/prompts/upgrade-wavefoundry.prompt.md` § **Agent surfaces and auto-Investigate** and `seed-160` § **Agent surfaces, executable review evidence, and auto-Investigate upgrade (agent procedure)**.

1. Run `wf render-surfaces` before backfilling the role. If migration stops, follow the [manual recovery steps](../prompts/upgrade-wavefoundry.prompt.md#retire-the-guru-investigation-names) before continuing.
2. Backfill `AGENTS.md` tier-1 sections (**Codebase and documentation questions (auto-Investigate)**, **Agent platform routing**) when missing.
3. Ensure `docs/agents/investigator.md` exists; migrate legacy CIA paths when needed.
4. Re-run the renderer after tier-1 backfill if it was just added.
5. Confirm generated files: `.codex/skills/wf-investigate/SKILL.md` (registry-rendered; pre-namespace `auto-guru/` is stale-cleaned), `.codex/config.toml` (Codex MCP registration); `.cursor/rules/auto-investigate.mdc` and `.claude/agents/investigator.md` when those host dirs exist; tier-2 marker blocks on thin pointers per `docs/agents/platform-mapping.md`.
6. Do not hand-edit `<!-- wave:auto-investigate begin` … `end -->` regions — fix templates in `render_agent_surfaces.py` instead.

**Upgrade index rule:** the pack ships framework **source only** — there is no framework semantic index in it. There is a single semantic index (the project index at `.wavefoundry/index/`), and framework seeds fold into that project docs index at setup/upgrade. On an ordinary target-repo upgrade, update the project index after restarting the MCP server; a `CHUNKER_VERSION` bump forces a full rebuild.

**1.15 events-only cutover (maintenance window):** upgrading across the 1.15 boundary removes the retired review-evidence sidecars (`docs/waves/review-evidence-adoptions.json`, `docs/waves/review-evidence-migration.json`) one-way, without reading either, and leaves every historical `wave.md` and `events.jsonl` byte-for-byte untouched; upgrade no longer reprojects wave review state. The cleanup refuses while either shipped publication-lock path is held (retained `failed_phase=review_sidecar_cleanup`; stop the dashboard and every attached host, then re-run the upgrade), then acquires and holds both lock paths across the sidecar deletions; the v1.13 root-level lock file is released and then unlinked last (Windows cannot delete an open locked file; on POSIX an unlink under a concurrent v1.13-era holder would split the lock domain onto a fresh inode; both residual slivers are bounded by the full-restart instruction). The restart boundary is cutover-scoped: `restart_required` is true only on cutover-active runs (the run removed a sidecar or the stale root lock, or the installed version predates 1.15, with an unknown version treated fail-safe as pre-1.15). A cutover-active run requires a full restart of every attached MCP/agent host, including the invoking one, before lifecycle mutation resumes; the upgrade suppresses its automatic in-process reload on such runs (guaranteed only from newly loaded code onward: a pre-1.15 host crossing the boundary may still fire its old unconditional reload, which does not substitute for the full restart), and `wf_reload_mcp` alone is not sufficient. Ordinary post-1.15 upgrades keep the established reload flow and report no cutover restart requirement. Mixed-version concurrent lifecycle mutation during the cutover window is unsupported.

**For full upgrade procedure:** see `docs/prompts/upgrade-wavefoundry.prompt.md` and `.wavefoundry/framework/seeds/160-upgrade-wavefoundry.prompt.md`.

**`build_pack.py` semantics:** the pack is semver-versioned — `build_pack.py --version MAJOR.MINOR.PATCH` stamps `.wavefoundry/framework/VERSION` to `MAJOR.MINOR.PATCH+<lifecycle-build-suffix>` and writes the source-only archive `wavefoundry-MAJOR.MINOR.PATCH.<build>.zip` (no semantic index is built or shipped). Beginning with 1.16.0, `--release` and `--release-dry-run` require `--with-models` and build the declared `wavefoundry-models-<MODEL_SET_VERSION>.zip` companion (set 3 from the release after 1.17.0) from the warmed local cache before publication; bare non-release builds may remain feature-only. `--release` additionally runs the preflight (clean tree on `main`, matching `## [<version>]` CHANGELOG section, unused tag, `gh auth status` succeeds, then the qualification gate over the default, second and declared reports), commits the stamp, tags, pushes, and uploads the exact assets plus `SHA256SUMS`. Every pack carries `.wavefoundry/framework/BUILD-PROVENANCE.json` naming its source commit.

**1.16 retired-model cleanup:** after the freshly loaded upgrade code verifies the installed canonical model set and a stable complete docs-and-code epoch in `index.sqlite`, cleanup removes only the exact retired Wavefoundry-owned BAAI cache components. It runs before dashboard restart and lock removal. A cleanup failure retains the upgrade lock with `failed_phase=retired_model_cleanup`; rerun the cleanup phase after correcting the reported target. The flat `retired_model_cleanup_status`, `_removed`, `_absent`, `_unowned`, and `_failed` fields are the recovery authority. Dry-run reports `dry_run` with four empty result lists. The installed runner lists eligible component IDs in `retired_model_cleanup_planned`. Apply checks the active model set and the index epoch after reindexing. A rehearsal against a scratch checkout uses the same shared workstation cache.

**Install assets:** the framework-side install assets are consolidated under `.wavefoundry/framework/install/`; where every install-related asset (templates, the release-notes install block, the format specs, the install-flow seeds) lives and the source → ship → provision role it plays is mapped in `docs/references/install-assets.md`. Each shipped format-spec template must stay byte-identical to its `docs/references/` canonical copy (guarded by `test_shipped_reference_docs.py`).

## Git commits

**Operator-owned.** Agents must not run `git commit` unless the operator explicitly instructs them to finalize that commit in the **current** request after reviewing the diff. Present or confirm the exact scope first. Approval to implement does not authorize a commit. By default, hand off a suggested commit message and diff for the operator to commit locally.

This policy applies to all changes: framework source edits, self-hosted docs changes, platform surface renders, and packaging builds.

<!-- wavefoundry:review-policy:begin -->
## Review-policy release baseline

Release verification consumes the current review policy and preserves the
documented protocol bridge boundary.
<!-- wavefoundry:review-policy:end -->

## Python runtime policy

**Wavefoundry tooling Python runtime:** this policy applies to Wavefoundry’s CLI, MCP server and indexing tools. It does not change the host project’s application language or runtime requirements (for example, Java and its JDK). Python 3.14 is recommended. Python 3.11 to 3.13 remain supported and receive security fixes only; python.org publishes no installers for those fixes, so a copy installed from python.org stops receiving them, while package-manager builds may continue. The minimum is still 3.11, and no removal release is scheduled. Dependencies must support the selected interpreter; this recommendation does not qualify every future Python release.

The notice appears once per `wf` invocation or direct MCP serving startup, on stderr. Inspect `setup_readiness.advisories` through index health when host logs are hidden. It does not request repair or change command success. Follow the [runtime transition procedure](../../.wavefoundry/framework/README.md#python-runtime-advisory-and-transition): select PATH `python3` for setup and the restarted host, stop shared-environment consumers or propagate an isolated environment override, and retain pending recovery ownership. Ordinary setup may replace an incompatible tool environment; the advisory never does.

Before setup changes the checkout, its stderr preflight lists the shared environment's Python minor, the available uv version, detected host markers and visible Wavefoundry processes for this repository. Other repositories can share that environment. Stop its consumers and run setup in an external terminal before rebuilding it. An unavailable observation means setup could not establish that fact.

When a serving MCP process detects a Python minor mismatch, stderr identifies the running interpreter, the shared environment and the checkout-local repair command. In an identified project it also attempts to retain the latest line in `.wavefoundry/cache/last-startup-failure.log`. A read-only check skips this snapshot. A partial setup refused with `storage_setup_publication_required` describes the known store conversion or retained checkpoint and gives the full setup command for that repository.


## Compact wave evidence and close work

Keep routine briefing packets, per-seat reports, raw probes, copied source and green worker logs in task context or temporary storage. wave.md retains final decisions, disagreements, source/profile identities, reproducible commands/results/limits, memory disposition and an evidence index. Keep immutable events.jsonl, admitted docs, cited originals and unreconstructable dirty-tree baselines. A permanent supporting artifact needs unique long-run value that canonical tests, exact Git history and the summary cannot preserve; explain the exception inline.

Before close, reconcile mutable watchpoints and handoff. Prune only verified wave-owned, redundant, uncited material with contained identity-checked unlink; uncertain, unique or cited proof stays. Close reports citation state for the closing wave folder's extra files in the advisory `record_extras_present`, and the Close prompt's folder-cleanup step gives each one a disposition (keep, summarize then remove, or remove); no age expiry, automatic deletion, cleanup sidecar or extra gate is introduced. Consume successful typed-write continuation actions, finish material documentation/render edits before the canonical suite, and reuse a current matching green test receipt. Validated routine bookkeeping may continue under the runner contract above without another suite or reviewer cycle solely for recording it. Changed, red or unproven inputs still require fresh qualification. A close dry-run is useful for unresolved checks; current authority permits one operator-authorized close mutation. Required specialists, readiness Council and fresh full docs gates remain unchanged.

Review memory proposals before creating files: select only source events that change a future action and supplement canonical guidance. Use `memory_propose(..., mode='dry_run')`, then create with explicit `source_events`. Omitted or empty selection writes nothing. Put a no-new-memory retrospective in wave.md; actual pending selected candidates still require validation even if their targets disappear. Consumer upgrades perform one advisory inventory pass without drafting, source/profile suites, routine evidence generation or broad memory maintenance. Their render → docs gate → incremental index order is preserved.
