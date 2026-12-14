# Testing Architecture

Owner: Engineering
Status: active
Last verified: 2026-12-14

## Tensorwell qualification

Ordinary qualification workers force the Tensorwell opt-out; adapter tests explicitly
enable isolated discovery/HTTP/controller fixtures. Registered-path checks exercise
indexing, query roles, reranking, MCP serving lifespan, dry-run/reload and publication
failure. They must not contact or manage the operator's service. Control-removal mutants
verify identity, transport and lifecycle guards through their owning assertions.

Separate bounded macOS native checks use synthetic text and the installed ready pair.
Before measurement, wave 20nju froze embedding cosine at least 0.999 against local full
inference, matching nearest-document top-1, and raw reranker maximum absolute delta
strictly below 0.05 with order preserved for reference margins above 0.10. Empty text,
Unicode, long input, repeated calls and batch composition are included. A failing
profile is not admitted. Artifact identity, simulated lifecycle ownership, native
inference and performance claims are distinct; no speed claim follows from parity.

The opt-in [native parity harness](../../.wavefoundry/framework/scripts/tests/oracle/tensorwell_parity.py)
uses the production adapters and cached local references with a 120-second process
deadline. Run it with the tool environment's Python and a ready service; it performs
no downloads, service lifecycle actions or index writes. Ordinary contract/integration
coverage lives in `test_tensorwell_client.py` and `test_tensorwell_integration.py`.

Memory retrieval has a separate [native quality oracle](../../.wavefoundry/framework/scripts/tests/oracle/tensorwell_memory_parity.py)
against the frozen 24-case, 120-pair memory corpus and cached CPU INT8 singleton.
It retains the `>= -4` cutoff and existing blind relevance judgments, with one
explicit independent nonblind judgment for a newly admitted candidate. It requires
no useful-support, recall@3/10, MRR or direct-support-precision regression and no
new no-match returns; numerical logit equality is not a requirement. Its 120-second
deadline, pinned input/reference/profile identities and already-ready service
requirement keep it separate from the hermetic suite. It does not measure latency
or memory usage. Hermetic integration tests trap local model construction across
embedding, normal reranking and memory retrieval, exercise raw-cutoff boundaries,
late service failure, disable controls and local fallback, and reject degraded
oracle scores. No previously loaded local model is evicted by this change.

## Bounded ordinary test work

Reusable docs-lint fixtures live in helper-only bases, separate from runnable
`TestCase` classes. Each distinct test method runs once; fixture reuse must not
silently rediscover the base class's tests in every subclass. CLI subprocess
isolation and the assertions remain unchanged.

The prefix-collapse suite uses a fixed scratch corpus for exact file eligibility,
completed no-keyword scans, positive findings, existing input guards and dense-input
cost reporting. Ordinary discovery does not scan the growing checkout or its large
historical cost artifact. Both diagnostic checks remain available explicitly:

```sh
python3 -B .wavefoundry/framework/scripts/tests/test_secrets_prefix_collapse.py --checkout-audit
```

This audit reads the current checkout and historical artifact under the existing
no-repository-write boundary. A missing historical artifact is reported as an audit
skip; ordinary discovery adds no skips. A bounded scratch test exercises the audit
dispatch and verifies unchanged file contents, including the findings ledger.
Audit results are optional diagnostics, not a canonical green test receipt.
Production scanner scope, rules, input guards, and qualification settings are unchanged.

## Test Tiers

| Tier | Scope | Location | Runner |
|------|-------|----------|--------|
| Framework script unit tests | `docs_lint.py`, `build_pack.py` behavior | `.wavefoundry/framework/scripts/tests/` | `python3 .wavefoundry/framework/scripts/run_tests.py` |
| Install reliability (wave 1yp0y) | Source opt-in for nine mandatory framework-internal constant claims; consumer fixture with packaged scripts remains exempt while structural checks stay active; invalid opt-in errors. Windows tests cover bounded `python3`/`python` diagnosis, strict early stop before setup writes, completed-log independent diagnosis, and policy-blocked IT guidance. Public sync fills an empty upgrade-policy region and preserves authored prose/permission boundaries; partial row 2.9 resumes by conditional catalog plus manifest and audits before completion. Mocked Windows branches do not qualify native execution; native diagnostic branches, standard-user repair, fresh-host MCP and hook evidence remain unverified and are operator-deferred to external testing after the next release (2026-09-22); see the wave post-release-windows-validation.md protocol. | Focused validator, setup, launcher, renderer and install-audit tests; native Windows runbook in `docs/references/native-windows-support.md` | Focused tests; native execution receipt pending |
| Dashboard reader/server unit tests | `dashboard_lib.py`, `dashboard_server.py` snapshot and HTTP-handler contract | `.wavefoundry/framework/scripts/tests/test_dashboard_server.py` | `python3 .wavefoundry/framework/scripts/run_tests.py` |
| Bounded upgrade diagnostics (wave 20gx0) | Real children measure UTF-8 filesystem bytes at 1 MiB minus one, exactly 1 MiB and plus one, asserting exact small bytes, opening context, explicit elision and final tail. Both pipes, nonzero/check failures, timeout finalization and final-append error reporting run through the owned append handle. CRLF byte accounting is simulated; native Windows execution remains unqualified. Registered upgrade success/error and restart controls preserve raw summary/status/recovery while proving known-token/control cleaning precedes the display cap. Disposable cap-removal and cleaning-removal controls must fail the owning assertions. Captured parser stdout and stderr are separately capped at 1 MiB of UTF-8 text each, including elision, with an opening head and final tail; the primary upgrade log remains outside the cap claim. Truncated stderr makes pruning unproven and retains its manifest snapshot; stdout-only truncation preserves an intact stderr count. | `test_child_tee.py`, `test_upgrade_failure_surfacing.py`, `test_server_tools.py` | canonical focused runner; final combined qualification is separate |
| Historical memory backfill | no-Git inventory, SQLite claim/replay, candidate-only writes, on-demand validation, cross-run coverage, advisory old-runner compatibility | `.wavefoundry/framework/scripts/tests/test_memory_backfill.py`; setup/upgrade integration suites | canonical runner |
| Review current-state projection | per-signoff derivation, causal withholding/reapproval, narrative preservation, malformed markers, bounded output | `test_review_evidence.py`; `test_server_tools_lifecycle.py`; upgrade suite | canonical runner |
| CRLF review seams (wave 20b39) | Canonical CRLF fixtures pin both upgrade payloads, exact owned-region parity/newline preservation, LF byte identity, explicit LF-only ledger refusal and Prepare all-LF publication (the Prepare all-LF publication is superseded by wave 244in: Prepare keeps a CRLF wave record CRLF) | `test_review_policy.py`, `test_review_evidence.py`, `test_render_agent_surfaces.py`, `test_docs_lint.py`, `test_server_tools_lifecycle.py` | canonical runner |
| Docs LF defaults and gardener preservation (wave 20dkl) | Real Git checkout under autocrlf=true verifies leading Markdown/JSON-family defaults, later project CRLF/binary exceptions and unchanged launcher/batch policy; byte/mtime tests pin all four gardener publications, existing LF/CRLF preservation and fresh LF files; the public gardener CLI feeds real managed-region validators with drift/malformed controls. Malformed new docs attribute markers refuse without changing attribute bytes/mtime. A real-I/O default-newline translation simulation is explicitly not native Windows qualification. No extra upgrade scan or retained evidence report. | `GardenerLineEndingTests`, `ReviewCarrierCRLFParityTests`, `RenderGitattributesBlockTests` in their existing modules | canonical runner; native Windows execution not yet qualified |
| Line-ending preservation for in-place writers (wave 244in) | An AST census over every non-test framework script classifies each writer function and wrapper call site in `tests/fixtures/line-ending-census.json` and fails on an unclassified writer or call site, a stale entry, a changed call count, an `in_place` writer that does not call `line_endings.merge`, and a text-mode write with `newline` unset. A writer matrix runs the lifecycle, memory, render, upgrade, setup and reconcile writers on LF, CRLF and mixed files, natively and under a Windows-write simulation that translates unset-`newline` text writes to CRLF and sets `os.linesep`; each output must keep its existing lines' endings, give new lines the majority ending and contain no `\r\r\n`. Generated writers are checked for LF bytes under the simulation. The simulation is not native Windows qualification. | `test_line_ending_census.py`, `test_line_endings.py`, `test_line_ending_writers.py`, `LineEndingPreservationTests` and the line-ending classes in the writers' own modules | canonical runner; native Windows execution not yet qualified |
| Retained repair-context independence (wave 1ypy6) | Producer-built fixtures and public event boundary tests cover cross-finding refusal, append non-mutation, replay, both close audit consumers, delivery advisories, current-authority supersession, receipt rotation and summary history; guard-removal probes fail the targeted assertions. Dependency fixtures exercise exact wave-record IDs, legacy unique prefixes and ignored prose/table mentions. | `test_review_evidence.py`; `test_server_tools_lifecycle.py` | canonical runner |
| Dashboard Markdown presentation | executed shared-renderer DOM behavior, hidden comments, soft wraps/lists, exact shared-caller census, fixed-width overflow geometry, and execution from canonical plus extracted install/upgrade assets | `test_dashboard_server.py`; `test_build_pack.py`; upgrade suites; checked-in 1440×900 and 390×844 browser regression | canonical runner + `WAVEFOUNDRY_BROWSER_TESTS=1` browser tier |
| Fixture-based integration | Docs-lint against fixture repos | `.wavefoundry/framework/scripts/tests/fixtures/` | Same runner |
| Semantic embedding regression | Real fastembed path, model name/dim/determinism/ranking anchors — **skipped** when fastembed is not installed or model not cached | `SemanticEmbeddingRegressionTests` in `test_server_tools_retrieval.py` | Same runner |
| Model-set identity | Synthetic warmed-cache fixtures verify independent model-set selection and matching online-cache attestation, manual-recovery wording (exact asset, standard locations, and no-replacement guarantee), component/file hashes, traversal/link rejection, idempotence, corruption repair, mismatch refusal, and no-downgrade behavior without downloading model bytes | `test_model_bundle.py`, `test_setup_index.py`, `test_build_pack.py` | Same runner |
| Distribution extension tools (wave 1yv9l) | The real server in a scratch copy of the scripts tree: stock build reports empty extension provenance; a declared module's new tools and explicit overrides are served, tiered, allowlisted and wrapped exactly like the core tools they add to or replace; write-tier tools fail fast during an upgrade checkpoint; edited modules are served after reload with a new executed-bytes hash; twenty-seven refusal fixtures (including async handlers, a changed parameter type, reserved tool names, registrations outside `FastMCP.add_tool`, staging tampering, withdrawn registrations, direct served-table writes, resources and prompts) plus an incompatible-override fixture serve nothing; since wave `1zicq` a replacement lowering a `write` tool to `read`, and an override, replacement or hidden name targeting an edit-gate tool, refuse too, and dropping `core_tiers` from the server's extension load fails the downgrade fixture; `build_server` refuses an invalid declaration and serves no tool; overrides, write-during-upgrade and unknown arguments are also driven through FastMCP `call_tool`, with the lifecycle lock observed held inside the override body; a failed reload serves only runner tools; an invalid tier declaration stops the allowlist renderer. Mutants removing the strip, attempt recording, compatibility check, extension guard, roster validation, location check, async refusal, unrecorded-registration check, withdrawn-registration check, served-table check, schema-preservation check or relative provenance path each fail the file; a changed default alone, and an added optional parameter with a custom title, stay call-compatible and serve through `call_tool`; a new `wf_`-prefixed extension tool is served, tiered, wrapped and allowlisted (wave 1yyoj); a census classifies each module-level assignment in `scripts/` and `wave_lint_lib/` whose literals include a served or retired tool name, or that is derived from a classified collection, as reserved, non-behavior or derived, and fails on an unclassified one; a membership test keeps the reserved collections to served core or retired names; a collection naming only unserved tools, or one built inside a function, is outside the census (a documented surviving mutant) | `test_extension_tool_modules.py` | Same runner |
| Differential equivalence harnesses (wave 1rsh9) | Optimized path vs authoritative path over identical inputs — the registry-backed incremental skip vs the canonical-row delta plan (`RegistryDifferentialTests`), and the secret-scan cache path vs a no-cache full scan through a six-mutation git fixture matrix with the REAL scanner (`DifferentialEquivalenceTests`). Any divergence fails; these are the adoption gates for skip-class optimizations | `test_fts_lexical_layer.py`, `test_secret_scan_cache.py` | Same runner |
| TechDocs external publication oracle (wave 1vry5) | Version-pinned MkDocs/pathspec publication differential, escaped-separator classification table, and finite before/after matcher-cost corpus. This is a permanent source-repository harness, not a runtime dependency or ordinary unit test | `.wavefoundry/framework/scripts/tests/oracle/techdocs_boundary_differential.py`; wave-scoped retained JSON artifact | Disposable scratch venv with `mkdocs==1.6.1` and `pathspec==1.1.1`; exact command in the harness docstring |
| Independent-reference review contract (waves 1shv4/1sq4a) | Contract and distribution tests pin the bounded independent-reference rule, code/QA carrier wording, proof ceiling, and install/upgrade propagation. They prove the rule is delivered and internally coherent—not that an agent adhered to it during a review | `test_render_agent_surfaces.py`, `test_setup_wavefoundry.py`, `test_upgrade_wavefoundry.py`, existing `test_review_evidence.py` independence checks | Same runner |
| Build-epoch fault injection (wave 1sed7) | The SQLite-only state contract: epoch state-machine/CAS unit tests (`BuildEpochTests`), structured no-fallback failure injection at every mandatory boundary + a fresh-process kill between fence and finalize (`EpochOrderingAndFaultTests`), legacy meta.json convergence-by-reconstruction (`LegacyConvergenceTests`), and the reader seqlock at the MCP tool boundary — mid-search epoch mutation discards results (`EpochSeqlockConcurrencyTests`) | `test_index_state_store.py`, `test_indexer.py`, `test_server_tools_lifecycle.py` | Same runner |
| Review-protocol propagation and state (waves 1skt1/1slep/1stwj/1tomw/1to78) | Typed carrier-registry census plus public-path integration through fresh setup, packaged install, real full-upgrade extraction, direct `wf render-surfaces`, and self-host reconciliation. Fixtures pin receipt-delta attribution, delivery currency across receipt rotation, temporary-evidence advisories, compact authoring, direct canonical `events.jsonl` parsing (the sole machine authority; no receipt or hash sidecar), required judgment refusal, lane-scoped approval chronology, generated-Markdown non-authority, empty-run provenance, serialized append/replay/fault recovery, public MCP registration/schema, missing-carrier creation, Investigator-absent execution, idempotency, malformed-ledger fail-closed behavior, initial-delivery close gating, multi-finding repair cycles, progressive multi-lane reverification, legacy batch-run compatibility, aggregate convergence timing, and fixed-role semantic-index exclusion. The crash matrix at the ledger's atomic-replace seam is two-tier: exception-injection cuts at the named boundaries remain as fast equivalents, and true-termination cuts kill a spawned child process (venv python) via `os._exit` at each named boundary (before the ledger replace; after the replace, before projection), with the parent asserting the surviving on-disk state, canonical parseability, and exact-replay convergence; a shipped torn-write known-bad control proves those oracles can fail. A rollback-boundary negative control restores a complete older but internally valid ledger and proves local structural validation accepts it (the documented boundary; Git/backups are the optional history authority) while corruption, partial writes, invalid relationships, and declared-missing authority remain rejected. A role-aware live-surface deletion census fails when shipped code, current seeds/carriers, install/upgrade/package assets, or current architecture/behavior contract docs retain the removed adoption sidecar names, adoption-only symbols, deleted inline-ledger machinery, or prose-evidence helpers outside their bounded roles (the authority facade module is the one legitimate home for the prose helpers); the census is test-inclusive, covering `.wavefoundry/framework/scripts/tests/` with per-file allowances for named negative-assertion and probe sites, every allowance load-bearing (an allowance whose file is gone or no longer carries the token fails the census); archived closed-wave records are excluded. Setup/upgrade/package tests place byte sentinels in historical target waves and prove those paths install source/carriers without scanning or mutating wave history; subsequent public creation is external-ledger-only | `test_review_evidence.py`, `test_events_only_residue_census.py`, `test_render_agent_surfaces.py`, `test_server_tools_lifecycle.py`, `test_indexer.py`, build-pack/setup/upgrade/render integration tests | Same runner |
| Context-efficiency telemetry (wave 1stwj) | Closed-ledger arithmetic for 18 retrieval and five lifecycle tools; exact structural-path census; phase/source/version and event uniqueness across real processes; general attribution; store-identity-loss freeze; accounting-gap poisoning; paired-evaluation quality gate/attachment; lifecycle/reload/upgrade projection; install/package/upgrade non-mutation | `test_context_efficiency.py`, `test_server_context_efficiency.py`, the `test_server_tools*` shards, render/setup/package/upgrade integration tests | Same runner |
| Memory supply and exploration-estimate integrity (waves 1stwm/1sxj7) | Real compact review-event repair chains, admitted-change Decision Logs, escaped pipes, implementation-only anchors, Unicode/evidence identity, concurrent add/propose idempotency, SQLite event replay and origin budgets, exact-match passive/explicit surfaces, current source-cost authority, lazy schema extension, and lifecycle/reload/upgrade projection | `test_memory_records.py`, `test_context_efficiency.py` | Same runner |
| Commit provenance integrity (waves 1sufq/1sxj7) | Canonical local commit identity, anchored landing grammar, explicit metadata authority, mixed blame coverage, conflict propagation, file-relevance labeling, exact public input union, and read-only/traversal controls | `test_commit_provenance.py`, `test_server_context_efficiency.py` | Same runner |
| Memory-retrieval eval (waves 1sufo / 1tbt5 / 245na) | Hermetic golden set over a synthetic memory corpus scoring the shipped search path and an evaluation-only BM25+semantic RRF candidate: recall@k / MRR, 11 policy/archive/adaptive-freshness invariants, deterministic single-stream controls, and an explicit adoption decision. The curated pass (wave 245na) scores a frozen situation-language query set (`docs/evals/memory-query-set.json` and its lock) with answerable, null and stale cases against no-memory, grep, BM25-only, dense-only, hybrid, production and full-context arms over one corpus, with a record-level dev/held-out split, a pinned cluster bootstrap and memory index signals (stale-versus-missing vector coverage, target retrievability); the old self-summary sample survives only as a labeled sanity floor, and the report is explicitly nonqualifying. Wave 1yad2 adds strict frozen-manifest/adoption helpers, independent holdout and failure evidence, SQL group-before-limit controls, and production summary5/RRF query tests. Blind per-record support judgments complement query recall; explicit useful-answer acceptance keeps adjacent context distinct from direct support. Model/provider isolation, no unchecked refill, filters/history and lexical recovery require public-path tests. A missing docs layer, failed semantic query or incomplete measurement cannot earn qualification credit. The registered 1,000-record lexical budget guards its single-pass cost. See `docs/references/memory-retrieval-eval.md`. | `memory_eval.py` (shipped engine), `tests/eval/memory_golden.json` (test-only fixture), `test_memory_eval.py`, `tests/perf_budget_policy.py` | Same engine; the live pass is the `wf_memory_eval` MCP tool (CLI fallback `--curated-root <repo>`) |
| Memory archival lifecycle and curation (waves 1t8la/1u7uy/1u8r2) | Rename-only body migration, indexed compact-register schema with index-excluded bodies, setup/upgrade retirement of legacy pointer copies plus hard index exclusion and lint refusal, protected-kind eligibility, destructive purge metadata/refusals, purge staging with register-failure rollback and interruption/retry convergence, repo-visible hash-only purged-source suppression across index reset/setup/upgrade, cross-process serialization, consolidation rollback, forbidden-content refusal, bounded detailed consolidation previews, default/history retrieval isolation, semantic/graph explicit-file corpus boundaries, and fixed active-budget signals | `test_memory_records.py`, the `test_server_tools*` shards, `test_indexer.py`, `test_graph_indexer.py`, `test_setup_wavefoundry.py`, `test_upgrade_wavefoundry.py`, `test_docs_lint.py` | Same runner |
| Corpus exclusion census and hygiene (wave 1wfsl, 1wfsn) | Executed-census classification pins at mechanism-class granularity (name / extension-or-sniff / corpus-filter / machine-authority path) over a constructed fixture through the REAL `walk_repo` + `_filter_code_files` (never grep — the wave's false grep censuses are the reason), straggler exclusion (`npm-shrinkwrap.json`, `packages.lock.json`, `*.min.js`, `*.min.css`), re-include hatch scoping (name layer only; extension/sniff/machine-authority non-override incl. a canonical `events.jsonl` and `docs/scan-findings.json` resurrection attempt), the `files=` seam scan-findings boundary, the walker-version bump, and secret-scanner candidate non-narrowing over a real git fixture | `test_indexer.py` (`CorpusExclusionCensusTests`) | Same runner |
| Eligibility reap absence guards (wave 1x54z) | Injection at the seams, never `chmod`: `os.scandir` denied for one directory (or the root) drives `os.walk`'s `onerror` collector, and `_orphan_path_stat` injected with EACCES drives the stat classification. The build-path seam is exercised with an unrelated edit during the outage (canonical chunk/vector rows, layer hashes, bookkeeping, freshness and graph rows all kept; recovery re-hashes and re-extracts nothing) and the zero-change seam with the 1p312 strand technique; the breaker's two legs are pinned at their boundaries with absent candidates (8 of 15 defers, 8 of 16 reaps, 7 of 13 reaps) and present scope departures are pinned to reap whatever their count, including an `include_tests` narrowing end to end; the build result's deferral and preservation fields are asserted at both seams. A fixture note: a non-git repository's secrets candidate walk can include index internals, so the sidecar reconcile is neutralised where an assertion is about the reap alone | `test_indexer.py` (`EligibilityReapAbsenceGuardTests`) | Same runner |
| Prose-format section chunking (wave 1wfsl, 1wfsm) | rst underline/overline adornment and adoc `=`-run section recognition with positive and adversarial-negative fixtures (mid-paragraph separator rows, literal-block adornment, `=`-lines inside listing blocks), breadcrumb + doc-kind emission, code-directive/listing extraction as code-kind, noise bounding on code-heavy fixtures, corpus-membership + `_KNOWN_TEXT_EXTENSIONS` + version-bump pins, and the markdown byte-identity differential against a pre-change-chunker snapshot fixture | `test_chunker.py` (`RstChunkerTests`, `AdocChunkerTests`, `ProseFormatNoiseBoundingTests`, `MarkdownDifferentialTests`), `test_indexer.py` (`CorpusExclusionCensusTests.test_rst_adoc_walk_and_docs_layer_membership`) | Same runner |
| Spec-format family (wave 1wik9, 1wfso) | per-format detection positives (AsyncAPI 2.x YAML and 3.x JSON incl. the detection-order pin against schema-shaped roots; SDL with and without descriptions; proto2 and proto3), unit shapes with symbol-path breadcrumbs and deterministic identities, detached-comment and option non-units, gate-off and degenerate byte-identical line-window fallbacks, other-extension lookalike negatives in the extended negatives snapshot (mutation-proven), the AC-4 grammar-independence pin (parsers consult no tree-sitter loader), per-format golden subsets with the specs harness per-format grouping, and per-format content-coverage differentials with revert-simulation | `test_chunker.py` (`SpecFamilyTests`, `SpecChunkingTests`), `tests/fixtures/retrieval_golden/specs/` | Same runner |
| Guidance-surface drift guards (wave 1wip2, 1wgwn) | seed-211/investigator.md Index Scope byte-parity with heading-uniqueness pins (mutation-proven on a one-byte scratch divergence; cross-referenced with the pre-existing Citation-block oracle in test_server_tools_lifecycle), and the CHANGELOG version-constant claims engine in both homes: docs-gate Unreleased-only scoping (dated-top-section no-op pinned — the post-release deadlock case), seeded-stale catch, historical-quoted-phrasing immunity, and the packaging-gate refusal reproducing the pm1l escape | `test_shipped_reference_docs.py` (`InvestigatorIndexScopeParityTests`), `test_docs_constants_lint.py` (`ChangelogConstantsTests`), `test_build_pack.py` (stale-claim refusal) | Same runner |
| Retrieval loose ends (wave 1wl7u, 1wh1b) | notebook doc-code routing (docs-table eligibility, breadcrumb injection, code cap, output invisibility, oversized-cell split, the rewritten kind pins that supersede the 1whup preserved-invisibility disposition), repeat-only prose-id ordinals (`ProseIdOrdinalTests`: md/rst/adoc duplicates, H3-split composed bases, line-window bases, preamble and doc-summary sentinel reservations, the `Setup 2` legal-slug trap, tilde unforgeability, fence-base stability, single-title bare-id stability), the `.drawio` generated-walk exclusion (the 1wl7w/1wl7v label-extraction supersession later re-admitted both tool-diagram extensions; the reinclude pin survives on `.snap`), the regenerated markdown differential with a duplicate-titled and a notebook source (classified deltas, revert-simulation discrimination), and the per-line coverage differential over id-collapse surviving rows | `test_chunker.py` (`ProseIdOrdinalTests`, `DocCodeRoutingTests`, `JupyterChunkerTests`, `MarkdownDifferentialTests`), `test_indexer.py` (walk + reinclude pins), `tests/fixtures/retrieval_golden/prose/ipynb/` | Same runner |
| Diagram label extraction (wave 1wl7w, 1wl7v) | drawio extraction shape (compressed/plain form equivalence by executed re-inflation, object/UserObject wrapper labels, two-layer HTML decode, auto `Page-N` stem fallback, multi-page `#diagram`/`#diagram~k` ids with oversized-split composition, the bounded per-page inflate cap pinned by an under-disk-cap deflate bomb, degenerate zero-chunk classes, docs membership/language/cap pins, injection idempotence, committed-fixture wrapper extraction), excalidraw extraction (originalText preference, isDeleted ghost and empty-string skipping, files-blob blindness, degenerate classes, committed-fixture ghost pin), the walk re-admission supersession pins (both extensions out of the generated set, WALKER 15, `.snap`-anchored layer non-vacuity, hatch pin), the extraction extension-set disjointness census, and the authored-label coverage differential with revert-simulation and chunk-level anchor uniqueness | `test_chunker.py` (`DrawioChunkerTests`, `ExcalidrawChunkerTests`), `test_indexer.py` (re-admission pins), `tests/fixtures/retrieval_golden/diagrams/` | Same runner |
| Diagram-file chunking (wave 1wik9, 1whuq) | per-family fixture shape and breadcrumb tests (mermaid frontmatter title, plantuml title directive, DOT graph identifier incl. quoted names, stem fallback), degenerate inputs (empty, oversized via the universal guard), chunker-only registration pins (extension-set disjointness in the chunker; never `_KNOWN_TEXT_EXTENSIONS`, `SOURCE_CODE_EXTENSIONS`, `BINARY_EXTENSIONS`, or the generated set in the indexer), docs-split membership in and out of docs roots, the binary-impostor OLE `.dot` sniff exclusion, and the frozen 9-query `diagrams` golden set with its executed eligibility census | `test_chunker.py` (`DiagramChunkerTests`), `test_indexer.py` (`DiagramCorpusMembershipTests`), `tests/fixtures/retrieval_golden/diagrams/` | Same runner |
| Doc-code routing and kind filtering (wave 1wik9, 1whup) | doc-code emission from all three doc-family emitters with file-pass-scoped ordinal identities (duplicate-titled-section collision pins), per-emitter breadcrumb truth (baked markdown, injected rst/adoc, bare preamble), code-cap selection, prompt fence-inline exemption, notebook doc-code routing (the 1wl7u/1wh1b executable supersession of the preserved state), per-emission-site content-coverage invariant, docs-table routing via `_is_docs_kind`, and the server-side kind-filter enforcement including a native SQLite semantic-path raw-SQL filter regression and the `code_ask` partition-tuple complementarity pin; the regenerated markdown differential snapshot with the specs-negatives zero-delta assertion; the extended prose golden set with unique-anchor fence queries and the content-anchored recall supplement | `test_chunker.py` (`DocCodeRoutingTests`, `MarkdownDifferentialTests`), `test_indexer.py` (`DocCodeTableRoutingTests`), `test_server_tools_retrieval.py` (`DocCodeKindFilterTests`), `tests/fixtures/retrieval_golden/` | Same runner |
| Spec-aware chunking detection and differential (wave 1wfsl, 1wfr8) | Detection positives (OpenAPI 3.x YAML+JSON, Swagger 2.x, JSON Schema dialect-URI and schema-shaped roots) and negatives (kubernetes/CI/compose configs, schemastore `$schema` configs, arbitrary JSON, and the adversarial schema-shaped data file) over the COMMITTED spec fixture corpus; operation/definition chunk shapes with baked breadcrumbs and deterministic identities; kind="code" layer-boundary pin; the `indexing.max_treesitter_parse_bytes` cap boundary on the spec path; the config gate (`WAVEFOUNDRY_SPEC_CHUNKING`); the non-spec byte-identity differential against a pre-change-chunker snapshot; and the golden-set measurement harness (`run_retrieval_eval.py`) whose before/after results are wave evidence | `test_chunker.py` (`SpecChunkingTests`), `tests/fixtures/retrieval_golden/` | Same runner |
| Standing production retrieval evaluation (wave 1seaw, 1sear) | Generation-frozen, cached/offline evaluation of the current public `code_ask`, `code_search`, `docs_search`, and `code_lexical` response paths over a versioned calibration/holdout corpus. Reports Recall@k, nDCG@k, agentic MRR@10, abstention, warm p95, cold start, and serialized-envelope size, and binds each report to the production-module identity digest, run timestamps, and the resolved declaration spans behind symbol anchors (declaration-span intersection, never a same-file mention); it is intentionally outside the hermetic default test run because it requires a published index and cached models. | `.wavefoundry/framework/scripts/retrieval_eval.py`; `docs/evals/retrieval-quality-golden.json`; former standing baseline `docs/reports/retrieval-quality-1yxyw-e3.json` (wave `1yxyw`, a single-run baseline on the final tree with the evaluator bytes of that wave; the removal is measured by `1yxyw-e2c` against `1yxyw-e1`, with no quality violations and operator review for latency only; there is no signed comparison against the `1yzd0` receipts; it was the reference only until the next evaluator edit, and that edit has happened: `retrieval_eval.py` changed after it was measured, including wave `1z8ox`'s routing of its git probes, so its recorded `evaluator_identity.source_sha256` no longer matches the current evaluator and `retrieval_eval.py` refuses it as a `--baseline`. No committed report currently binds the current evaluator; the next measurement records its own baseline run first and compares against that) | `python3 -B .wavefoundry/framework/scripts/retrieval_eval.py --root . --fixtures docs/evals/retrieval-quality-golden.json --out docs/reports/retrieval-quality-<change-id>.json --baseline <report whose evaluator_identity matches the current evaluator>` (not `--baseline docs/reports/retrieval-quality-1yxyw-e3.json`) |
| Manual docs gate | MCP **`wf_validate_docs`** succeeds, **or** `wf docs-lint` passes | MCP / repo root | `wf_validate_docs` / `wf docs-lint` |
| Manual gardener | MCP **`wf_garden_docs`**, **or** `wf docs-gardener` | MCP / repo root | `wf_garden_docs` / `wf docs-gardener` |

### Profile qualification fixtures (wave 2071n)

Evidence classification, report partitioning and node lookup tests extract a
bounded scratch corpus and publish it through the canonical graph/store
producers. They read the published SQLite snapshot, require indexed positive
and ordinary negative controls, and retain independent ranking and lookup
expectations. They do not require the operator's local index. Curated community
membership verifies report partitioning; it does not qualify clustering.

Historical compatibility fixtures retain byte-exact documents and entry scripts
from pinned revisions, with source paths, explicit historical absence and
SHA-256 checks. The review-policy cases use historical documents with the
current reconciler; the upgrade and storage-reader cases use historical entry
scripts with current sibling modules. Missing or corrupt fixtures fail rather
than skipping or substituting current source. Tests and fixture bundles are
excluded from distribution packs.

### Unified SQLite conversion (wave 1xjmm)

Native `test_sqlite_publication.py`, `test_sqlite_serving.py` and
`test_sqlite_storage_migration.py` cover shared transaction rollback, stable
reader snapshots, external-content FTS, vector coverage, schema refusal and
receipt-bound upgrade recovery. Wave `1xny6` extended that tier to the graph
participants of the same transaction: `test_graph_snapshot_readers.py` pins the
generation-bound snapshot, the one-generation-per-response pin and cache reuse;
`test_storage_upgrade_resume.py` pins the versioned receipt, the restart pause
and resumable cutover; `test_graph_incremental_merge.py` and
`test_graph_indexer.py` pin bounded row writes on a small delta and the
equivalence invariant against a from-scratch build; and the paired parity
fixture at `tests/fixtures/graph_parity_baseline_golden_corpus.json`, captured
from the PRE-change builder over the golden corpus, makes same-source graph
parity a repeatable test rather than a one-shot qualification. Existing indexing, FTS, serving and setup suites
exercise the SQLite adapters rather than an Arrow compatibility layer.
`sqlite_conversion_eval.py` freezes the corrected Lance baseline source hashes,
migrates a disposable corpus copy and compares the actual public query adapters.
It is a development-only driver, excluded with other tests from destination
packages. Its receipts distinguish executed local results from pending native
platform tests; the conversion change's G2–G6 gates remain the delivery authority.

### Lifecycle and shared-store failure controls (wave 1xq4f)

Dashboard regressions exercise real daemon identity and stop behavior in temporary
repositories, plus refused stop, exited child, pending startup and competing
server outcomes. Successful process discovery must still exclude unverified live
PIDs from signal targets. Native process inspection needs a host that permits it.

Shared-store tests commit from a second connection between graph reads, retain
exception tracebacks after failed builds, and compare every participant after a
targeted update. These detect mixed-generation citations, leaked connections and
loss of unselected content. Graph consumer tests distinguish missing content,
in-flight publication and typed runtime/storage/migration failure.

Migration inventory tests skip only real symlink creation cases when the host
lacks that capability. An injected Windows privilege error proves that ordinary
file/directory assertions still execute; simulated reparse/ownership controls
remain active. Named mutants remove the individual repairs and must fail their
corresponding regressions. These local controls do not qualify native Windows,
Linux or Intel macOS package execution.

### Canonical Runner, Measured Scheduling, and the Server-Tools Shard Family (wave 1tmtx)

The canonical runner (`python3 .wavefoundry/framework/scripts/run_tests.py`)
runs each `tests/test_*.py` file in its own subprocess, capped at six
concurrent workers. Since wave 24jwg the production order starts the guard
files (`GUARD_TEST_FILES`: pins, scans and censuses that finish in seconds), so
a guard failure's FAIL line appears early, then runs every other file in
alphabetical name order; the wall-time effect of the guard prefix was not
measured. Alphabetical was the MEASURED schedule: a counterbalanced comparison (A-T-T-A) against a timing-guided
longest-first candidate, run on a byte-identical digest-bound timing manifest
and unchanged runner source, selected alphabetical (means 130.5 s vs 136.8 s;
evidence under `docs/waves/1tmtx test-suite-performance/evidence/`). The
benchmark-only interface `--schedule-control bootstrap|alphabetical|timing
--timings-file <path>` reproduces that comparison and never touches the
production last-green cache; its `alphabetical` mode no longer matches the
production order exactly, because production adds the guard prefix.

Every run prints per-file elapsed seconds, a bounded top-10 slowest-file
summary, aggregate worker service time, and the aggregate skip count; a
successful complete run persists an advisory `durations_s` map beside the
last-green cache entry. Timing data never authorizes a skip or a pass, and
neither the cache file nor the timing manifest is a public compatibility API.
`--file <basename>` (repeatable) is the focused diagnostic mode for repair
loops: the same lock/subprocess/timeout/artifact-guard path, no cache or
timing access, output labeled as focused. Focused runs are never delivery
evidence — one full canonical run in isolated worker processes remains the
delivery authority.

**Repository-state guard (waves 1z8ox, 20gfj).** Tests write under temporary
fixture roots; a test that needs repository content reads it and writes
elsewhere. Full, focused and schedule-control runs use the same guard in
`_execute_files`. After acquiring its run lock, the runner observes tracked
and non-ignored untracked files (`git ls-files -co --exclude-standard`) plus
`.wavefoundry/guard-overrides.json`, then compares the end state. The runner's
receipt and run lock retain their existing exclusions. Material or
unclassified changes fail with the affected paths and no new green receipt;
edit-gate content is hashed. A final framework input hash also detects source
changes even when size and modification time are restored. These are
in-memory observations of the current checkout, not copied qualification
checkouts. A complete default run additionally captures bounded reconciliation
evidence as described below; ordinary guard semantics remain unchanged.

Change 23nqu narrows what the end-of-run comparison refuses. A changed path
under `docs/` is tolerated: it is listed under `FILES CHANGED DURING THE TEST
RUN AND TOLERATED` and recorded in the receipt's informational
`tolerated_changes` field. These still refuse: the framework tree, the edit-gate
file, the folder of any wave whose record status was open in the start snapshot
(other than the bookkeeping below), the five policy files
(`docs/workflow-config.json`, `docs/repo-profile.json`, `docs/contributors.json`,
`docs/scan-rules.toml`, `docs/reconcile-dispositions.json`) and any path outside
`docs/`. Open status is read from the record bytes captured in the start
snapshot, through the layout and vocabulary owners, so a wave opened during the
run is not in the set. The snapshot carries an explicit flag that both the
record layout and the wave record matcher were read; without it, or when a
record in the start snapshot has no captured bytes (absent, linked or not a
regular file) or an unparseable status, nothing is tolerated. Tolerance is
applied only to the refusal message and exit status: a refused run's recovery
evidence keeps the comparison's full change list.

Existing canonical wave/change carriers and declared sibling ledgers are
recognized through the layout/profile owners. Under the existing publication
lock, the runner takes a short consistent observation of related bytes; it
never holds that lock across test execution. A bounded lock/observation
failure is reported. Both ledger endpoints must parse and validate, old bytes
must remain an exact prefix, and no new policy receipt is tolerated. Generated
review views must match their endpoint's canonical renderer. The authored
remainder uses `gardener_metadata.canonical_review_policy_body`: ordinary
status/date/completion and deferral marks, a criterion's canonical
`*Status: ...*` note and the canonical Progress Log may change, while AC
labels, substantive handoff prose and plan meaning remain material.
Existing context-efficiency projection normalization remains. A new, deleted,
linked, malformed or uncertain carrier, a forged view or rewritten ledger
cannot obtain the bookkeeping exemption. The standalone session handoff gets
no filename exemption either; it is tolerated, with any other document under
`docs/` outside the waves open at the start, and may be updated during a run.

`test_worker_guard.py` installs an audit hook before test imports in ordinary
and optional-report workers. An inherited source-only
`test_worker_bootstrap/sitecustomize.py` shim covers ordinary Python exec
children, preserves ordered nonempty search entries and chains the next file-based
site customization; empty inherited entries are dropped rather than adding the child
working directory. The shim compiles the guard source directly, bypassing adjacent
guard bytecode; this does not authenticate source or other imports. Fork inherits
the hook. Guard source-load and installation failures are fatal. Protected carrier writes through audited opens, replacement,
deletion and relevant link/directory operations are refused, including
supported relative, symlink-alias and descriptor-relative paths. The
protected roots are the configured waves and plans roots and, since change
23nqu, the whole `docs/` directory of the repository under test, so a Python
write there fails at the write. Creating an already existing directory stays
allowed. Nested runners retain outer protected roots; unrelated scratch
fixtures stay writable. Canonical publication also checks the inherited marker before
mutating a protected root, including descendants launched without site
initialization. Expected guard refusals and malformed-marker errors are translated
to the normal publication-unavailable result before any lock or write. The helper ships as a declared dependency of `review_evidence`;
the bootstrap directory is excluded from packs. Unmarked production imports
install no hook and change no cache policy.

This is an accidental-write guard, not writer authentication or hostile-code
isolation. Isolated/site-disabled Python, a cleared bootstrap environment,
native or ctypes writes, shell programs and pre-opened descriptors are not
universally intercepted. Unclassified resulting changes still fail when they
land outside `docs/`, in a wave open at the start of the run or in a policy
file; such a bypass writing elsewhere under `docs/` is tolerated and listed
rather than refused, which is the detection change 23nqu gives up. A bypass
that produces exactly valid exempt bookkeeping can be indistinguishable from
an external coordinator. The environment marker does not prove identity.
The Git listing retains its 60-second process-tree deadline; absent Git or a
failed initial listing reports the existing unavailable-guard condition, and
an unavailable final listing fails. Ignored runtime paths and `.git/` remain
outside the standing comparison; the nested framework-artifact check remains.
No recurring copied-checkout census, extra receipt, upgrade scan or review
stage is introduced. Workers retain `-B`, `PYTHONDONTWRITEBYTECODE=1` and removal
of `PYTHONPYCACHEPREFIX` before startup.

**Bytecode cache (changes `1zyv1`, `206fi`).** `main()` (never the import, which the
close gate borrows) configures the project cache `.wavefoundry/cache/pycache/`
through `bytecode_cache.configure`. `-B`, `PYTHONDONTWRITEBYTECODE=1`, explicit
read-only configuration and `WAVEFOUNDRY_DISABLE_BYTECODE_CACHE=1` disable
project-cache reads and writes after configuration, with no flush, warm-up or
pruning; runner authority does not override them. Ordinary writable top-level
runs may flush on VERSION change and warm the active process-wide prefix,
including installation modules, through `_run_tree_kill`; warm-up failure is
diagnostic only. Workers keep `-B` and `PYTHONDONTWRITEBYTECODE=1` and receive
no `PYTHONPYCACHEPREFIX`. Profile-child identity uses
`WAVEFOUNDRY_TEST_RUNNER_CHILD`, independently of cache policy; those runners
use read-only configuration and never warm or prune. Only a writable
top-level run with an active prefix removes its contained temporary mirrors.
For an externally configured direct invocation, unset `PYTHONPYCACHEPREFIX`
before startup: configuration cannot undo startup imports. Source/pack
integrity does not authenticate cached bytecode. The cache remains outside the
framework receipt hash. The worker bootstrap preserves these existing rules.

The former 37k-line `test_server_tools.py` monolith is a three-shard family
plus a non-discovered support module: `test_server_tools.py` (server
core/infra; hosts the framework-wide subprocess isolation guard and the
reader-census test), `test_server_tools_retrieval.py` (retrieval, graph, and
index tools), `test_server_tools_lifecycle.py` (wave lifecycle, review, and
governance tools), and `server_tools_support.py` (shared fixtures and the
subprocess-scan seams; no `TestCase`, no `test_*` names, no module-level
mutable server state). The split preserved the exact frozen
`(class, test_method)` identity set and per-class AST fingerprints (mechanical
proof in the wave's `verify_shards.py` evidence).

### Framework-owned distribution oracles (wave 204mp)

The actor census reads the explicit framework-relative inventory at `tests/fixtures/framework-text-ownership.json`, including zero-hit production files, framework tests/fixtures and the inventory itself. The loader accepts valid unique paths in any input order and returns a sorted tuple; duplicate, escaping, absolute and non-string paths still refuse. Ordinary test runs never add files found in a downstream checkout; an absent owned file, unexpected owned occurrence or stale occurrence allowance fails. Maintainers update/check ownership from the upstream tracked tree with `python3 -B .wavefoundry/framework/scripts/tests/framework_text_ownership.py --update` or `--check`. Stage new owned files first, or supply each new path with `--include <framework-relative-path>` to both commands. A zero-hit owned omission is detected by that explicit tracked-set comparison.

Reconcile expectations use literal canonical keys. The hook-contract test reads the shipped journal seed rather than a checkout-owned behavior contract. Council digest tests derive earlier spellings from the legacy table and built-in actor but encode the tiny historical payload through an independent test-local frozen reference (explicit schema/evaluator/fields/body hash, JSON and hashlib); shipped-default and no-phases goldens cross-check it. Renamed trees keep the historical assertion without a profile skip. Neutral parcel/task examples stage real prior slug ownership to retain two-stage prompt reuse, collision, rollback, retry and first-render coverage.

`test_legacy_council_actors` loads copied declarations and real lifecycle producers to verify canonical writes, byte-preserved replay, request conflicts, authority refusals, runtime role collisions and actual MCP reload. Its repair controls preserve both council actor equivalence and a legitimate distinct-reviewer case. Fixture gardening and post-write lint are stubbed in this actor owner; role-link upgrade tests separately use the real docs gate. Local subprocess and scratch-tree results do not qualify native Windows execution or a downstream merge.

`PostWriteLintFreshGitTests` compares each nested untracked fallback trigger in a real no-commit Git repository with the actual changed-file collector and CLI scope, then checks the real lint subprocess's timeout and advisory flags. The predictor requests `git status --porcelain --untracked-files=all` so Git cannot collapse a new directory into one entry. Unrelated nested docs retain incremental scope and the hook bound; tracked edits, supported rename parsing and Git failure controls retain their existing selection. The advisory reuse suite also checks a no-commit tree's first full fallback and subsequent identical-proof incremental scan. These scratch regressions do not qualify native Windows execution.

### Upstream-only fixtures (change 21ile)

Source-project prose and closed-ledger assertions use `source_repository_fixture`, which requires the explicit `testing.upstream_fixtures_required` opt-in even when a consuming project's file exists. An existing file is not upstream provenance. `source_carriers` skips only source-specific subtests, including exact overridable seed prose. Portable template and renderer checks still run, and a missing required canonical asset fails. Lifecycle template paths resolve through the vocabulary profile. The committed lifecycle golden pins default display nouns during capture; separate alternate-profile tests retain coverage of renamed output, and changed diagnostics still fail comparison. Missing or malformed opt-in configuration still fails closed. The source corpus uses configured live/archive roots and closed records; lifecycle validation remains responsible for active records. Portable synthetic corruption checks run independently of that corpus.

The state-table snapshot helper and the reported `DryRunIdleMaintenanceTests._snapshot` consumer copy quiescent SQLite fixtures and their existing WAL/SHM sidecars to private scratch before opening them. This retains committed WAL rows without letting SQLite create or change sidecars beside the original fixture. Explicit absent/SHM-only/empty-WAL/populated-WAL controls invoke the original snapshot caller with multiple databases and check both committed-row visibility and unchanged original entries and bytes; non-SQLite artifact comparisons remain effective. This helper changes no runtime database policy. Archive-discovery fixtures likewise pin all dist, downloads and home search roots rather than inspect the developer's actual folders.

Some tests read content that only the framework source repository hosts: evaluation corpora under `docs/evals/`, history under `docs/waves/` and `docs/agents/history/`, and report artifacts under `docs/reports/`. Each such read goes through `upstream_fixture(path)` in `tests/upstream_fixture_support.py`, which returns the path when it exists. When it is absent, the outcome comes from the source-repository opt-in `testing.upstream_fixtures_required` in `docs/workflow-config.json`, resolved from the repository root above the helper's own file rather than the current directory: `true` fails the test naming the path; absent or `false` skips it with `upstream-only fixture absent: <path>`, which is what a distribution sees; a missing, unreadable or malformed config, a non-object `testing` or a non-boolean key fails, naming the cause. A missing config fails closed, the opposite of the docs-lint opt-in, because every distribution ships the config. This repository pins the key `true`, and the install defaults never carry a `testing` key, so the opt-in cannot reach consumers. The routed set is derived mechanically: run the suite in a full working-tree copy with and without the upstream-only content (and with a config lacking the key); the tests that fail only in the second run are the set. Tests that build their own fixtures are not routed. The same opt-in also gates the credible-threat carrier census in `tests/test_credible_threat_unknown_factor.py` (change 21ild), which checks this repository's own role docs; a later split of the key must keep that census running here.

### Profile-Aware Fixtures and the Second-Profile Run (wave 1zim5)

A distribution edits the constants in `vocabulary_profile.py` and
`record_paths.py` at merge time. The suite runs under such a profile through
four pieces, all test infrastructure in
`tests/record_layout_support.py` (production code never imports it):

- **Profile asset.** `tests/fixtures/profiles/<name>.json` names
  fork-editable constants per module. `second.json` is the shared second
  profile, mirroring a distribution that renamed its tiers to Set and Wave:
  Set records holding Waves (`set.md`, `set-id`, `## Waves`, `Wave ID`,
  `Wave Status`, back-reference `Set`), a nested live root
  `docs/delivery/sets`, and the pre-adoption records kept as a read-only
  archive at `docs/waves` in the default vocabulary (`ARCHIVE_PROFILE`), so
  the live item label Wave shares its name with the archive's container
  label. It also declares one extra change kind, `decision`
  (`EXTRA_CHANGE_KINDS`, wave `1zimf`). Tests that pin its values read them from `load_profile("second")`.
  `apply_profile` edits a COPIED scripts tree the way a fork does: each
  constant's assignment must match exactly once, then a fresh interpreter
  imports both modules, checks the loaded values and, given a repository,
  validates the layout. It refuses the canonical tree.
  `test_vocabulary_second_profile` uses the same asset and function; its
  control tree applies only the asset's layout, so the controls differ from
  the profile tree in vocabulary alone.
- **Builders.** `RecordTreeBuilder` writes records the way a profile expects:
  the waves root and its required `README.md`, container records with the
  profile's filename and markers, member blocks, specs and plans
  (written in the shipped labels, then passed through
  `vocabulary_profile.localize_template`), and archive records in the archive
  profile's vocabulary. `localized_docs_lint_fixture` copies the docs-lint
  fixture tree into a profile's layout and vocabulary, including the waves
  root in the prompt-surface manifest and a waves-root README in the
  profile's names. `localize_record_text`, `waves_dir` and `waves_rel` expose
  the same rewriting and the configured waves root to tests that write their
  own records. Left without arguments, all of them read the loaded modules,
  so under a profile run they follow the profile.
- **Default-profile-only marker.** `@default_profile_only("<one-line
  reason>")` marks a test method or class whose subject is the shipped
  profile (golden outputs, stock-surface pins, censuses of this repository's
  own documents, the default-path constants). It compares every loaded copy
  of the two modules with `SHIPPED_DEFAULTS`, a frozen snapshot kept in test
  support, never with the modules themselves (which a distribution edits),
  and skips with the reason and the differing constants. On a method the skip
  is decided before `setUp` runs; on a class, before `setUpClass`. A test pins
  the snapshot's key sets to the modules' own name lists, and
  `test_loaded_constants_are_the_expected_profile` requires the loaded
  constants to equal the expected profile exactly (below). A shipped default
  changed without the snapshot, or a tree left on another profile, therefore
  fails loudly instead of skipping every marked test.
- **Expected profile (change 1zima).** `expected_profile(environ,
  profiles_dir)` resolves the profile the loaded constants must be, as
  layers. The base is the single asset marked `"active": true` (a boolean;
  any other value is an invalid asset), else the shipped defaults. When
  `WAVEFOUNDRY_TEST_PROFILE` names a profile, that asset is the run-mode
  layer, overlaid on the base constant by constant the way `apply_profile`
  edits the copy (which in a distribution already carries its active
  profile). More than one active asset, or a variable value with no asset, is
  an error that fails the guards; nothing falls back to another match. The
  variable is read only by `run_mode_profile_name` in
  `record_layout_support`, which `declaration_support` and the runner use.
  `expected_profile_mismatch(expected)` (record constants) and
  `declaration_profile_mismatch(expected)` (tool declarations) compare every
  loaded copy with the shipped values overlaid with each layer, both in JSON
  form (tuples as lists, as an asset writes them; wave `1zimf`), and a
  mismatch names each layer, its source (`WAVEFOUNDRY_TEST_PROFILE`, the
  active asset, or the shipped defaults) and each differing constant. The
  framework's own assets (`second.json`, `declared.json`) are never marked
  active, and a test pins that. A distribution commits its own asset (for
  example `waveforge.json`) beside them with `"active": true` and its
  constants, so its default run checks its intended profile and a run mode
  layers the framework's assets over it.
- **Throughput-budget bypass (change 242yq).** A distribution whose machines
  cannot meet upstream throughput budgets adds a top-level
  `"skip_timing_budgets": "<reason>"` to its active asset. The reason is a
  one-line string (non-empty, no line break) of at most 200 characters.
  `load_profile` refuses the key in any asset that is not marked active, so a
  run-mode layer and the framework's own `second.json`, `declared.json` and
  `prompt-names.json` cannot declare it. `timing_budget_bypass_reason()` in
  `record_layout_support` reads the active asset only and propagates
  `ProfileInvalid`; it never turns a load error into "no bypass". No
  environment variable enables the bypass: a stray shell value would skip
  upstream budgets unseen. In this repository a test fails if any profile
  asset declares the key; in a distribution that test skips as an
  upstream-only assertion. The budgets it skips are described under
  "Performance-Test Budget Policy" below.
- **Second-profile run.** `run_tests.py --profile NAME [--file NAME ...]`,
  exclusive with `--no-cache` and the schedule-control options, copies
  `git ls-files -co --exclude-standard` into a temporary git repository
  (committed, so the copy's repository guard and git-reading tests see a
  clean checkout), applies the asset, writes the configured waves-root README,
  and runs the copy's own runner there as a focused run with
  `WAVEFOUNDRY_TEST_PROFILE=NAME` in its environment, so the copy's guards
  expect that profile over the base. It streams that output, prints a
  per-file result (failures and errors per failing file and a total) beside
  the profile name and the expected profile with each layer's source, checks
  that this tree's `test-cache.json` is byte-identical
  afterwards, and states that the result is not delivery evidence. It runs on
  demand and at release, never as part of the default run. The asset format
  also takes distribution tool declarations (below). Malformed `--file` selectors are
  refused before anything is copied. The copy's runner gets no inherited
  `GIT_*` variables and runs in its own process group; the temporary
  repository's git commands disable automatic gc and maintenance. SIGTERM is
  turned into an interrupt for the run (not on Windows), and on any exit the
  runner's group is ended and reaped and the temporary tree removed,
  read-only entries included (git writes its objects read-only, which a plain
  removal cannot delete on Windows). A tracked symlink is copied as a symlink,
  but every file the run writes into the copy (the edited modules and the
  waves-root README) replaces the path rather than following it, and a write
  whose directory resolves outside the copy is refused, so the run never
  modifies anything outside its temporary repository. A run that can write
  the receipt (no `--file`, `--profile` or `--schedule-control`) refuses with exit 2, naming
  `WAVEFOUNDRY_TEST_PROFILE`, while that variable is set, before anything is
  hashed or run, so a stray value in a shell never produces a green receipt.
- **Distribution-owned state (change 200ex).** A framework test does not read
  what a distribution owns as framework state: the live declaration modules,
  the live record file name, live prompt docs or the running checkout's
  workflow config. Nor does it hard-code names a distribution may own, such as
  the earlier council key spellings or example prompt names. The history-literal
  census scans only `FRAMEWORK_SCRIPT_MODULE_NAMES` stems and the framework
  subpackages, the per-profile golden boot resets the copied tree to the
  shipped declaration first, the prompt lookup runs on a fixture repository,
  the member-doc containment test uses a literal review config, and the
  council key test derives the earlier spellings from `review_evidence`.
  These tests are the pattern for new ones.
- **Container fixture profile (wave 22r99).** `tests/container_fixture_profile.py`
  is fork-editable like `vocabulary_profile.py`: its
  `container_fixture_args(tool_name, root)` returns the extra arguments a
  distribution's served `wf_create_wave` or `wf_close_wave` needs, and `{}` by
  default. Upstream changes nothing beyond the defaults. `create_container` and
  `close_container` in `tests/server_tools_support.py` read it at each call,
  merge its arguments into the served call and raise when a key collides with
  one the test passes. A guard test keeps `test_wave_work_lifecycle.py` and
  `ReceiptSnapshotPublicIntegrationTests` free of direct container calls.
- **Active-declaration fixture routing (change 230k7).** The profile's
  arguments belong to the handler a distribution serves, so the helpers apply
  them only when the active declaration serves one for that tool.
  `declaration_support.distribution_handler_served(tool_name)` decides: with no
  `base_declaration` active the checkout's own declaration applies and the
  arguments are passed; inside one, the core handler is served and they are
  passed only when the pinned declaration names the tool in
  `EXTENSION_OVERRIDES` or `EXTENSION_REPLACEMENTS`. `RetainedUpgradePreviewTests`
  pins the base declaration, so its close calls reach the core tool without
  them. Nested and sequential contexts restore the earlier state.
- **Served-close seam (change 230k6).** `close_member(call, root, wave_id,
  change_id, ...)` in `tests/server_tools_support.py` calls the registered
  `wf_close_spec` through the same profile, so a closure test exercises the
  handler a distribution serves under that name instead of the core response
  function. `test_security_unsettled_disposition.py` closes through it, and
  `ServedCloseSeamTests` drives it with an overriding handler that requires a
  fork-only argument.
- **Canonical and source-owned carriers (change 230k6).** The
  `security_unsettled` surface census judges the framework's own files outside
  the seeds on every tree, and a missing required one fails. Seeds and project
  documents carry wording a distribution owns, so their checks run through
  `source_carriers` and `source_repository_fixture` and skip outside the source
  repository.

**Declared-alias run (change 1zim4).** A distribution also edits the tool
declarations in `mcp_tool_extensions.py`, so a profile asset may name that
module's `EXTENSION_*` constants as well. `declared.json` keeps the shipped
vocabulary and layout and declares one plain alias and one parameter-mapped
alias (a renamed parameter and a pinned one) on stock tools;
`run_tests.py --profile declared` runs the suite with that declaration
present. `apply_profile` writes the constants exactly once each (tuple-typed
ones as tuples), and the fresh interpreter also checks the declaration as the
roster does, refusing an invalid one; a tree without the module still takes
a record-only profile. A declaration never changes what the
default-profile-only marker or `expected_profile_mismatch` compare: the frozen
declaration `SHIPPED_DECLARATION` is kept apart from `SHIPPED_DEFAULTS`.
Tests whose subject is the shipped tool surface (tool lists, tiers, rosters,
provenance) and tests that exercise the declaration machinery with their own
declaration use one helper in `tests/declaration_support.py`:
`base_declaration(**declaration)` (or `apply_base_declaration(test, ...)`,
bound to the test's cleanup; `base_declaration_source(...)` for a copied tree
or a subprocess) sets every declaration constant, on every loaded copy of the
module, to the shipped empty value plus the test's own declaration, clears
the provenance and replaced-core state a server built from a declaration, and
restores both afterwards. Apply it after anything that re-imports the module
(`load_server`) and before the surface is built.
`declaration_profile_mismatch` pins the declaration the way
`expected_profile_mismatch` pins the record profile: the loaded declaration
is exactly the expected profile's (the empty one, overlaid with the active
asset's and the run mode's declarations).

Since wave `1zyb3` an asset may also name `module_files`,
`{module_name: path relative to tests/fixtures/profiles/}`. Each named module
must be in that asset's `EXTENSION_MODULES` or `EXTENSION_HELPER_MODULES` and
each source must exist; `apply_profile` copies it into the copied scripts
directory as `<module_name>.py` when it edits the declaration module, never
into the canonical tree. `declared.json` now also declares the extension
module `dist_tools` (its source `dist_tools.py` serves `dist_inventory` with
its own schema and replaces `wf_open_dashboard`, whose core behaviour stays
reachable as `dist_open_dashboard_core`), hides `wf_gpu_doctor` behind the
plain alias `wf_alias_gpu_doctor`, and declares the skill `dist-review`, whose
prompt doc comes from the shipped `lifecycle-prompts/review-plan.prompt.md`
template; so under `--profile declared` every render also creates that prompt
doc and marked skill. The run-mode asset still layers over a distribution's
own declaration constant by constant, so under `--profile declared` the
framework asset's `EXTENSION_MODULES` replaces the distribution's tuple: the
distribution's module files stay in the copy, undeclared, and `dist_tools.py`
is copied beside them.

The run does lint this repository's own documents where a test does, and
they do not lint clean under the second profile: the copy keeps them
unchanged, so the live plans root holds plans in the default vocabulary
(without a `Wave ID:` line) and the prompt-surface manifest names
`docs/waves/` rather than the configured waves root. Tests over this
repository's own documents are therefore default-profile subjects.

### Semantic Embedding Regression Tier

These tests exercise the real `fastembed` embedding path — no mocks. They pin four properties as regression anchors so that a future model upgrade fails loudly rather than silently:

- **Model name** — independent `DOCS_MODEL` and `CODE_MODEL` selectors both equal `Snowflake/snowflake-arctic-embed-s`
- **Dimension** — output vector length == 384
- **Determinism** — same text always produces the same vector
- **Ranking order** — a semantically close query ranks its best match above an unrelated chunk

When a model upgrade is intentional, update the two `_EXPECTED_*` constants beside `SemanticEmbeddingRegressionTests` in `test_server_tools_retrieval.py` and follow the checklist in `docs/architecture/embedding-model.md`.

### Independent-Reference Review Evidence

Independent-reference verification is a review-evidence technique for any implementation change, not a new test tier or a replacement for independent approval. Within seed 209's finite probe budget, code review identifies a credible reference that does not share the implementation's assumptions and the exact promised property; QA names the assertion that would falsify each load-bearing correctness, complexity, compatibility, or parity claim. For deterministic mechanisms a fixed seed or durable fixture makes generative probes reproducible, invalid inputs are rejected before comparison, and incidental representation differences stay outside the assertion.

The worked pattern is a fallback parser compared with a grammar-backed parser over valid generated declarations, asserting only initializer ownership identity. Named fixtures retain diagnosed edge cases; the differential comparison diversifies the reference used to explore the valid surface. Because both parsers can still share a misunderstanding, specification-derived or metamorphic assertions cover plausible common-mode failures. Implementer-produced results remain `independent: false`; carrier and rendering tests prove distribution only.

### Golden Tool-Surface Guard (wave 1y0do)

The public MCP tool surface is a verification seam that the server refactor waves (`1y0h1` registry, `1y0h2` handler split) and the record-layout wave (`1y0gz`) are judged against. `tests/test_tool_surface_golden.py` boots the real `server.build_server` with `build_handler` stubbed and compares a deterministic serialization of every registered tool (name, roster tier, input schema, annotations; prose descriptions excluded) to the committed fixture `tests/fixtures/tool-surface-golden.json`. Regeneration requires `WF_UPDATE_TOOL_SURFACE_GOLDEN=1` and is a named step in the spec that alters the surface. Each profile asset under `tests/fixtures/profiles/` that declares tools also has a golden of the surface served under that declaration alone, at `tests/fixtures/tool-surface-golden/<profile>.json` (wave `1zyc3`); the same flag regenerates it. Because `_load_extension_module` loads a declared module only from the real scripts directory, an asset that declares `EXTENSION_MODULES` or `EXTENSION_HELPER_MODULES` boots in a scratch copy made by `copy_scripts_tree` and `apply_profile`, in a subprocess with a timeout of at least 300 seconds; module-free assets boot in process. Both boots share one serializer in the stdlib-only `tests/tool_surface_support.py`, which `copy_scripts_tree` copies with the other support modules (wave `1zyb3`). Skills are not part of a golden, since the server never serves them; `DeclaredProfileSkillTests` pins the `declared` asset's skill by rendering a temporary repository. The module also pins runtime roster parity in both directions and proves the wrapper composition order by behavior through a triple-wrapped tool, with the five wrong permutations as negative controls. See `docs/contributing/build-and-verification.md` for the regeneration command.

### TechDocs External Oracle Tier

The TechDocs matcher has a permanent differential harness under
`.wavefoundry/framework/scripts/tests/oracle/`. It provisions no dependencies
itself: the operator creates a disposable virtual environment and installs the
exact MkDocs and pathspec versions named in the harness docstring. The harness
prints the observed versions, compares the audit's computed Markdown survivor
set with `mkdocs.structure.files.get_files`, regenerates the escaped-separator
classification table, and writes the wave-scoped finite cost-corpus artifact.

The canonical framework runner discovers only top-level `tests/test_*.py`, so
this tier does not introduce skips or optional imports into the dependency-free
unit suite. Packaging excludes `scripts/tests`, so the oracle is source-repo
verification rather than shipped runtime surface. Its cost result is explicitly
the slowest observation in the named finite corpus; the public worker deadline,
not this sample, remains the aggregate availability bound.

### Dashboard Browser Geometry Tier

The canonical per-file runner always discovers the fixed-viewport dashboard
regression, but skips its Chrome-dependent execution unless
`WAVEFOUNDRY_BROWSER_TESTS=1` is set and both Node and Chrome are available.
The opt-in tier executes the checked-in `wfds.js` renderer with the real
dashboard stylesheet, loads the result into exact-size 1440×900 and 390×844
iframes, and queries browser DOM geometry. It asserts page, dialog, and body
`scrollWidth <= clientWidth`, non-vacuous prose/inline/table coverage, zero
ordinary-prose or inline-code overflow, hidden ownership comments, and
table-local horizontal scrolling. This is a portable capability-gated browser
tier; retained screenshots are supporting evidence, not the executable gate.

### Context-Efficiency Telemetry Verification

The telemetry suite treats efficiency reporting as a closed accounting contract:

- An exact public-tool census pins the `context_avoided` field on all 18 eligible
  retrieval/navigation tools, including `code_keyword`, `code_pattern`, and
  `code_constants`, and excludes path-list-only tools.
- Independent helpers compute `ceil(UTF-8 bytes / 4)` for request, complete
  response, prompt, and source size. Fixtures pin the closed equation rather
  than trusting per-call display fields.
- Baseline-classification tests grow and shrink an indexed file after a build,
  mutate it between capture and comparison, remove it after capturing indexed
  metadata, and exercise paths with no size-bearing proof. Stable matches classify
  as verified; current or captured sizes classify as estimated; no-baseline sources
  are omitted. Telemetry never performs a whole-file rescue read/hash.
- An exact graph-field census proves structural credit is derived only from each
  tool's documented public path fields. Content and structural returns of the
  same source version share one phase credit.
- Real child interpreters contend on SQLite and prove global event replay
  protection plus `(wave, phase, source, version)` uniqueness. New phases and
  changed versions re-credit deliberately.
- Lifecycle fixtures prove every reached handler retains request/response debits,
  while only a newly completed milestone receives the mapped prompt credit.
  General events are producer-scoped. Barrier tests keep two live lease owners
  isolated while two lifecycle writers race to claim one abandoned producer;
  exactly one wins. Missing/ambiguous leases fail safe, and mocked
  native-Windows plus exercised POSIX branches pin the sentinel lock contract.
- Controlled concurrent writers modify lifecycle/evidence/operator prose while a
  telemetry projection runs; a dedicated interleaving includes the mutating docs
  gardener. The shared project-global lock must preserve every unrelated byte,
  replace only the marker-owned block, and leave a failed projection pending.
  Reload and upgrade barriers refuse to proceed while pending projection fails.
- Checkpoint known-bad fixtures cover duplicate/unmatched markers, malformed JSON,
  wrong schemas, invalid state shapes, duplicate state comments, and altered
  rendered tables through the same strict validator used by runtime parsing and
  docs lint.
- Sealed-close fixtures use the publication generation as a cutoff, inject
  failure between CAS and compaction, and prove retry through the pending-wave
  census. Before/after snapshots are byte-identical, payload rows disappear,
  replay tombstones reject old event IDs, stale process focus redirects to
  general, and reopen creates a new phase above the compact floor.
- Fault injection proves a failed event transaction writes durable gap poison and
  suppresses positive totals, including exceptions raised before the ordinary
  commit call; failure to persist both event and poison returns
  `telemetry_persistence_failed`.
- This is the first shipped telemetry schema, so no versioned pre-release
  compatibility fixture or legacy-evidence table exists. Replacing the current
  store freezes active history as `credit_history_unavailable`; closed
  validator-valid state can restore only its sealed compact floor.
- Paired-evaluation fixtures require pre-registration, exact applicability,
  at least five completed quality-equivalent pairs, conservative minimum
  residual, authoritative phase-ledger direct-net equality, idempotent replay,
  explicit replacement, and revocation.
- Fresh setup and full upgrade fixtures begin without any of the six lifecycle
  prompts, exercise the public renderer, and prove packaged missing-only
  templates materialize all six, including `memory-review`, while leaving historical wave/event bytes and
  existing project prompt prose unchanged.
- Upgrade transition fixtures run an old in-process policy block followed by the
  freshly extracted renderer, then prove that only the shared upgrade-policy marker
  changes, outside prose is byte-preserved, the destination was preflighted before
  sibling writes, and memory curation/purge was never invoked.
- Direct SQL checks assert that query text, responses, prompts, source paths,
  secrets, and conversations are absent.
- Fresh setup, packaged install, public render, and full upgrade fixtures deliver
  the implementation, six prompt baselines, and managed `.wavefoundry/logs/`
  ignore without eager sidecar creation. Historical `wave.md` and `events.jsonl`
  byte sentinels remain unchanged until a later mutating lifecycle boundary.

Performance claims use repeated, warm, paired samples against an uninstrumented
control, never one-shot wall-clock assertions. Contention, source-count, and
projection samples report distributions; correctness does not depend on a
machine-specific one-shot timing threshold.

## Performance-Test Budget Policy (wave 1seax / 1t3zv)

The framework suite runs up to six parallel workers; sustained back-to-back
runs saturate the machine, and tight wall-clock budgets then flake on
scheduler contention even when the guarded operation is healthy (recorded:
an isolated 120 ms result failing a 200 ms budget; an isolated 240 ms result
failing a 3 s budget at 3.2 s contended). Every wall-clock budget in the
suite follows the policy in
`.wavefoundry/framework/scripts/tests/perf_budget_policy.py`:

- a NEW timing budget must record an isolated reference measurement (and a
  contended one when available) and set the threshold with measured
  contention headroom — at least ~3x the worst observed contended time,
  while staying an order of magnitude under a genuine regression;
- budget assertions go through `assert_within_budget`, whose failure message
  reports the observed timing, the threshold, and the isolated reference
  (the triage signal separating contention from regression);
- prefer RELATIVE bounds (a ratio of two timings from the same run — see the
  chunker's `2.6x` bound) where the invariant allows: they are
  contention-immune by construction;
- never globally serialize the suite, and never inflate a budget without the
  measured basis (a deliberately injected meaningful slowdown must still
  fail — pinned by `test_perf_budget_policy.py`).

**Distribution bypass (change 242yq).** A throughput budget measures ordinary
work against a fixed upper bound. Every throughput budget asserts through
`timing_budget(testcase, label, check)` in `perf_budget_policy.py`, directly
or through `assert_within_budget` and `assert_operation_within_budget`. The
label must be unique within its test; a repeated label raises at call time,
with or without a declaration, because two skips with one identity make
`qualification_report.worker_detail` report the worker incomplete. Without a
declaration the helper runs the bound's own assertion unchanged. When the
active profile asset declares `skip_timing_budgets` (see "Expected profile"
above), the helper records a subtest skip `<test id> (timing_budget='<label>')`
with the reason `timing-budget bypass: declared by
tests/fixtures/profiles/<name>.json: <declared reason>`, and the rest of the
test still runs. The threshold tests call the never-bypassed core
`check_operation_within_budget`.

Do not route a complexity, hang or denial-of-service guard, or a liveness
bound, through the helper. A guard proves that pathological or maximum-size
input cannot cause a super-linear or unbounded slowdown (for example the
techdocs pattern and symlink-cycle tests, the glob, parser and scanner
bounds). A liveness bound proves that a deadline, timeout, kill or fail-fast
path ends promptly. Both are correctness signals that stay on in every tree;
routing one would let the bypass hide it. `test_perf_budget_policy.py` pins
the 8 routed tests (11 bounds) and checks that the 9 listed guard tests do not
call the helper; it does not detect a new, unrouted budget elsewhere.

## Close-Time Verification: the framework test receipt (wave 1wur7)

The wave close gate gained one verification step. `wf_close_wave` reads the
existing `.wavefoundry/framework/test-cache.json` receipt written by
`run_tests.py` and requires `result == "ok"` with an `inputs_hash` matching the
current framework tree; a missing, red, stale, or unreadable receipt is reported as
`framework_test_receipt_not_proven`. The gate REUSES `run_tests.py`'s own
`_hash_inputs` so the gate and the writer cannot drift, and it runs no suite and
spawns no subprocess. The runner is loaded from the target root's own copy, and
because a server may be launched against a different `--root` the borrow is
contained: the runner path must resolve inside the target root, all FIVE of the
runner's import side effects are undone (`sys.dont_write_bytecode`, the
dashboard-suppression variable, its `sys.path` insert, the tool-venv activation
that prepends `site-packages`, and every module the borrow registers in
`sys.modules`; the runner configures the bytecode cache in `main()` only, so the
borrow leaves `sys.pycache_prefix` and `PYTHONPYCACHEPREFIX` unchanged), and any failure to load or to call it
— `SystemExit` from the venv guard included — degrades to `unreadable` rather
than raising out of the tool call.

`state` is one of `not_applicable`, `proven`, `missing`, `not_ok`, `stale`, and
`unreadable`. The receipt's hash covers `.wavefoundry/framework/` only, so only
receipt STALENESS is framework-scoped; because the receipt is written only on a
whole-suite pass, a failure triggered by content under `docs/` prevents a NEW
receipt from being written; when the framework tree also changed the standing
receipt is stale and close is blocked, while in a documentation-only wave a
current green receipt persists and close is not blocked despite a red suite. A green receipt attests the framework code, not the tree:
the check is neither a whole-repository guarantee nor a whole-repository
exemption. Run the suite last before close — any edit under
`.wavefoundry/framework/` invalidates the receipt. Where the
runner is absent — every repository that consumes the packaged framework, since
`build_pack.py` excludes the runner, `scripts/tests`, and the receipt — the check
is a documented no-op.

This is the machine-visible half of moving whole-suite assertions out of per-change
acceptance criteria; the feedforward half is seed `170-plan-spec.prompt.md`
*"Acceptance criteria assert what the change controls"* and the sensor half is the
`docs-lint` AC-shape validator.

## Standing Gate Identity and Reproducibility Contract (wave 1wur7)

**Production identity now binds the cluster carrier (wave `1wpaj`).**
`graph_cluster.py` joined the production retrieval modules and
`CLUSTER_BUILDER_VERSION` joined the production version constants, so a change in
cluster output moves the production digest. (Since wave `1xny6` that output is
community ROWS in the shared database rather than a cluster artifact file; the
identity binding is unchanged.) This is recorded as **provenance
honesty, not as a detector**: across the tool set the evaluator actually
measures, the cluster output reaches query time only through memory-advisory
ranking, so binding it does not give the gate a new way to catch a citation
regression. The graph tools do read it by other paths, which is why
the claim is scoped to the measured set rather than stated generally.

**Eleven tuning variables are identity, recorded as values (wave `1wpaj`).**
The four `WAVEFOUNDRY_GRAPH_BETWEENNESS_*` knobs,
`WAVEFOUNDRY_MAX_TS_PARSE_BYTES`, `WAVEFOUNDRY_MAX_LINE_SCAN_BYTES`, the four
`WAVEFOUNDRY_GRAPH_PARALLEL_*` knobs, and `WAVEFOUNDRY_SPEC_CHUNKING` change
centrality method, artifact shape, extraction breadth, rebuild duration, or
which chunks a spec file produces — all while moving no module hash, so a
receipt taken under different values would otherwise compare as identical. They
are recorded as resolved VALUES in their own compared key and are deliberately
**not** retrieval toggles: that set records presence rather than value, and
treats any set name as an active quality toggle requiring operator review — and
the indexer MANAGES two of the eleven in the process environment on every build,
assigning the spec-chunking one when a workflow override is present and popping it
otherwise, so either branch is what the frozen snapshot captures, which would make a run's own required verdict unreachable. The
values are frozen at evaluator import so an in-process assignment cannot move
the snapshot mid-run. `WAVEFOUNDRY_SPEC_CHUNKING` was missing from the first
delivery of this set and was added at delivery review: without it, two runs
built under different spec-chunking settings compare as identical and any
resulting quality difference is attributed to the code under test.

**Per-fixture regressions cannot hide behind an aggregate (wave `1wpaj`).** The
comparison now walks every `(fixture_id, tool)` key across both reports,
requires identical key sets and exactly one row per key, and compares every
gate metric under the evaluator's own key mapping, since two of the five gate
names do not exist on a case row. Null semantics are explicit: a baseline value
against a current null fails, a current value against a baseline null is
reported without failing, and null against null is a skip. Without the mapping
the two affected metrics would read null on both sides and silently disable
themselves, which is the masking channel this oracle exists to close.

**Report I/O is confined and never overwrites (wave `1wpaj`).** A baseline or
output path must be a regular direct child of `docs/reports/` whose basename
begins with `retrieval-quality-`; the prefix is part of the rule rather than a
convention, because the repository's ignore rule keys on it and a report written
outside it enters the retrieval corpus and contaminates the next run's own
measurement. Outside-root paths, symlinked components, hard-link and path
aliases, and non-regular files are rejected, the three confining ancestors are
checked explicitly since the no-follow open flag covers only the final
component, and the baseline is opened once without following symlinks and hashed
from that handle before parsing. Writes land in a same-directory temporary that
satisfies the same prefix rule, publish by atomic link, unlink the temporary in
a `finally`, and verify a single link afterwards. The three closed-`1seaw`
receipts are protected inputs and can never be destinations.

**Identity is compared per comparison kind.** The repository root (path, device,
inode), the index directory, and the state-store path bind every kind; the state
store file's own device and inode bind only a `same_generation_pair`, where "one
frozen physical store" is what makes a jitter measurement mean anything. Binding
the inode across generations refused the exact case `cross_generation` exists to
cover, a controlled rebuild. `SAME_GENERATION_INDEX_IDENTITY_KEYS` is the single
source of truth and a test pins it equal to what `_index_identity` emits, so a
field added later cannot go silently uncompared.

**Reproducibility is measured on the stable statistics.** A pair whose warm
sample FLOOR or MEDIAN moved past `PAIR_JITTER_THRESHOLD` was measured under
external load, is marked `pair_contended`; a later comparison that inherits its jitter
reports `inherited_contended_baseline` per tool with the recovery rather than
refusing, since latency is advisory for every kind. A baseline that is a single
run (no pair-derived `jitter_ratio`) is accepted at the 25% floor with
`jitter_source: single_run_floor` and `contention_judged: false` (wave `1wuju`);
no within-run estimator is computed, because the recorded fixture refuted every
candidate. The p95 shift
is recorded but excluded from the band, because the band is `max(25%, 3 x jitter)`
applied to the p95 and including it would both widen a quiet pair's band on tail
noise and make the latency clause unreachable.

An evaluator-only edit records no close-time baseline (wave `1wybq`): an edit
that moves `evaluator_identity` without moving `production_identity` leaves the
standing receipt incomparable, and the next wave that changes production
retrieval bytes records a before-receipt with the current evaluator and an
after-receipt, compared as `cross_generation` in this repository because the
production modules are indexed and the preflight refuses a stale index; a
cross-generation comparison attributes corpus drift to the change under the
zero-tolerance regression rule, so a `fail` is read together with the
production diff between the two receipts' identity blocks. Full
contract: `docs/contributing/review-and-evals.md`.

**Latency is advisory for every comparison kind** (operator decision at the
wave `1wur7` close): the clause is computed and recorded for
`same_generation_pair`, `production_change_same_generation`, and
`cross_generation` alike, each with a reason, and routes to
`operator_review_required`; none is a hard violation and none is dropped. The
retrieval-quality floors and the response-size ceiling remain hard.

## Landing Rule for Guards (wave 1wuju)

A guard, validator member, carve-out, or tuning constant is landed only when a
named test fails with it deleted or loosened; a pin that passes for an unrelated
reason is not a pin. The implementer records the mutant and the failing test in
the spec's Progress Log before requesting review, and each delivery
lane reports a mutation table (mechanism, mutation, failing test or NOT CAUGHT)
as the prose projection of its `known_bad_detection_method: focused-mutation`
evidence. Review rounds run against a frozen tree: the briefing packet carries a
`tree_fingerprint`, a `time_budget`, and a `sweep_rule`; repairs are batched once
per round and the tree is re-snapshotted once. A census is re-derived whenever
its predicate moves and is quoted only with the predicate that produced it; a
figure carried forward from an earlier predicate is a stale claim, not evidence.
Seeds 180, 190, 209, 214, 221, and 239 carry the rules.


## Rust Graph Identity, Location and Coverage (wave 206og)

`test_graph_rust_provenance.py` uses small generic Rust sources and the real
extraction, merge, row-publication and public `code_callgraph_response` path.
Expected spans are derived independently from exact fixture expressions. A
UTF-8 prefix and an earlier same-name call inside a macro distinguish byte
coordinates from character coordinates and prevent a correct relationship from
borrowing the wrong location. A neighboring function provides a caller-boundary
control; repeated calls verify occurrence multiplicity separately from edge
counts.

The tests compare fresh and incremental occurrences, retain a coherent pin
across a publication, and mutate a returned occurrence to verify shared snapshot
isolation. A predecessor-builder cache without provenance must re-extract even
with no changed paths; an injected failure in the real query rebuild path must
return not-ready and preserve the old generation. Legacy/no-provenance and
non-Rust controls retain relationship targets and confidence while rejecting
invented precise lines.

`test_graph_call_integrity.py` independently covers distinct trait-qualified
method nodes, supported array-loop relationships, lexical shadowing and unknown
receivers, together with the existing `.collect()` controls. Target identity,
source-span accuracy and retained expected relationships are separate assertions.
Fewer edges or a faster parser cannot substitute for any of these checks.

## Graph Fidelity Corpus and Declared Gaps (wave 1wpie)

`graph_quality_eval.py` scores the fixed corpus at
`docs/evals/graph-quality-golden.json` through a frozen relation-to-public-tool
matrix. Two rules keep it honest.

**Every scored relation needs both sides.** A relation with no expected edge, or
no forbidden opportunity, scores vacuously: precision or recall is undefined and
the relation proves nothing. `load_corpus` refuses such a corpus outright.

**False positives and recall gaps are graded differently.** A false positive is
an edge that is simply not true, so the gate is zero, always. A recall gap is a
measured limitation of the extractor, so it is DECLARED rather than hidden.
Each entry in `known_gaps` names an expected edge the graph does not currently
produce, the evidence that isolated it, and a stable id. The suite asserts the
declared set equals the actual miss set **exactly**, in both directions: a new
miss fails because it is undeclared, and a repaired miss also fails, so an
improvement cannot land while the corpus still describes it as broken. A gap
that does not correspond to an expected edge is rejected at load, because a gap
for an edge nobody expects is a claim about nothing.

**A report says what produced it.** `--report <path> --label baseline|post`
writes an identity-bound report: corpus digest, evaluator source, the extraction
and query sources actually loaded, graph and cluster builder/schema versions, the
graph input fingerprint, repository provenance, environment and clustering
backend, and a digest over the report's own content. Evaluator identity and
production identity are recorded SEPARATELY, because the normal comparison is one
instrument reading two productions; a single combined digest would hide exactly
the difference being measured. `production_identity.source_root` records where
the measured production was loaded from, so a baseline taken from a predecessor
checkout is not misread as the working repository. `verify_report_pair` reports a
delta as attributable only when the corpus and the instrument both held still.
The two report paths join `.aiignore` like every other standing report family, so
a measurement never becomes its own search answer.

**Re-measuring the shipped pair (wave 1za2y).** Any edit to
`graph_quality_eval.py` changes `evaluator_identity.source_sha256`, and
`ShippedReportPairTests` then requires both reports to be re-measured with the
edited evaluator; no report field is ever edited by hand. From the repository
root:

- **post**, from the live scripts:
  `python -B .wavefoundry/framework/scripts/graph_quality_eval.py --corpus "$PWD/docs/evals/graph-quality-golden.json" --report docs/reports/graph-quality-post.json --label post --root "$PWD"`.
- **baseline**, from the predecessor production: extract the scripts at commit
  `f6790333` into a scratch directory
  (`git archive f6790333 .wavefoundry/framework/scripts | tar -x -C <scratch>`),
  copy the edited `graph_quality_eval.py` over the extracted one, and run that
  copy with `--corpus docs/evals/graph-quality-golden.json --report docs/reports/graph-quality-baseline.json --label baseline --root "$PWD"`.
  The baseline's `subprocess_util` predates `run_with_tree_kill`, so the
  evaluator's helpers resolve it at call time and fall back to `isolated_run`.

Pass `--corpus` exactly as shown: the report records the path verbatim (absolute
for post, relative for baseline), and `corpus` must stay unchanged.

Only these fields may change: `evaluator_identity`, `run_started_at`,
`run_completed_at`, `repository_identity` (the commit becomes the current
HEAD), `environment`, `production_identity.source_root` (the scratch path for
the baseline), and `report_digest`. The post report's `production_identity`
source hashes also follow the live graph sources when those changed since the
last measurement. Every measured field (`relations`, `totals`, false-positive
counts, `scored_relations`, `builder_versions`, `corpus`,
`graph_input_fingerprint`, `classification_controls` including the baseline's
`not_observed` list, and `graph_bounds`) must be unchanged; any other difference
is a finding to investigate, not an update to accept.

**Controls live where the walker indexes them.** The Evidence/Data positive and
negative controls sit under the owning wave's `evidence/` directory, not beside
the other eval fixtures. A re-derived census of the persisted graph found
`docs/evals/` and `docs/reports/` contribute zero nodes each while wave evidence
trees contribute 2,758; a control filed with the fixtures would never be indexed
and every assertion about it would pass vacuously. Each classification assertion
is therefore preceded by a presence assertion, so an unindexed or relocated
control FAILS instead of passing silently.

## Engine Rewrites Are Judged Differentially (wave 1x4ol)

The secrets ruleset is Gitleaks schema, written for Go's RE2, and it runs on
Python's `re`. RE2 guarantees linear time; `re` backtracks. A pattern that is
safe upstream can be quadratic here. Eleven of 280 rules open with two nested
bounded lazy spans over the same class, which a backtracking engine explores at
roughly 2,600 split points per start position; a further 120 open with a single
lazy span that the collapse does not reach. Wave `1x4ol`
collapses that shape to a single span at load, in the RE2-to-Python shim, never
in the ruleset data.

**A rewrite is judged by identical match sets, not by its own output.** The
equivalence claim is that the rewritten pattern accepts exactly the language of
the original. That is asserted three ways, all against inputs frozen BEFORE the
engine edit existed: a seeded random corpus reproduced from its recorded seed, a
hand-authored true-positive and known-negative fixture validated against the
unmodified engine, and every match the unmodified engine recorded over the real
repository, replayed at the same span with the same captured groups. A single
divergence fails the change. A fixture written after the rewrite proves nothing
about what stopped matching, which is why the freeze precedes the edit in the
execution graph.

**The rewrite is surgical.** It matches one exact literal shape and leaves every
other pattern byte-identical, asserted by round-tripping the whole ruleset. A
broader rewriter would be a new engine responsibility and needs its own review.

**No coverage lever is used.** The operator declined a time bound. The scanner
scans every file it scanned before; the set is asserted identical over the real
repository, and no new skip reason exists.

## Docs-lint Sensor Polarity (wave 1wuju)

Docs-lint sensors carry a registered polarity (`wave_lint_lib/constants.py`
`SENSOR_POLARITY_REGISTRY`). An `advisory` sensor's findings travel the same
validator run as failures but reach the `WARNING:` channel with the sensor named,
so `docs_lint.py` exits 0 and `run_validate` returns `passed: true` with
`warnings`; every lifecycle gate, the install audit included, renders them as
`docs_lint_warning` diagnostics with `advisory: true`. A new sensor ships advisory and flips to `blocking` only in
a recorded change with field data; the AC-locality sensor is the first
registrant. A recorded decision may instead keep a sensor advisory permanently:
its entry names that wave in `decided_wave`, its warning says so instead of
promising a flip, and the release checklist stops listing it. Wave `1yzj9`
recorded that decision for the AC-locality sensor and for
`inert_record_layout_config`. Unregistered validators keep their blocking
polarity.

## Evaluator Reported Statistics (wave 1wur7)

The standing retrieval gate's per-tool `performance` block now records
`warm_floor_ms` and `warm_median_ms` beside `warm_p95_ms`, plus
`p95_is_maximum`, `small_sample_estimate`, and `minimum_warm_samples`. A
`same_generation_pair` additionally records `jitter_components`
(floor/median/p95), `pair_jitter_threshold`, and `pair_contended`; a comparison
whose baseline is a single run records `jitter_source: single_run_floor`,
`pair_contended: null`, and `contention_judged: false` instead. Pair jitter is
the larger of the floor and median shifts; the p95 shift is recorded but kept out
of the band, because the band is `max(25%, 3 x jitter)` applied to the p95 and
feeding the p95 shift back in would make the latency clause unreachable. Full
contract: `docs/contributing/review-and-evals.md`.

## Test File Locations

| Test File | What It Tests |
|-----------|--------------|
| `.wavefoundry/framework/scripts/tests/test_docs_gardener.py` | docs_gardener behavior |
| `.wavefoundry/framework/scripts/tests/test_build_pack.py` | build_pack.py behavior |
| `.wavefoundry/framework/scripts/tests/test_dashboard_server.py` | dashboard snapshot readers, port selection, and HTTP handler responses |
| `.wavefoundry/framework/scripts/tests/fixtures/docs_lint/base/` | Fixture target repo for docs_lint tests |
| `.wavefoundry/framework/scripts/tests/test_tool_surface_golden.py` | Golden snapshot of the public MCP tool surface, runtime roster parity, wrapper composition order |
| `.wavefoundry/framework/scripts/tests/fixtures/tool-surface-golden.json` | Committed golden fixture of every registered tool's tier, input schema, and annotations |
| `.wavefoundry/framework/scripts/tests/fixtures/tool-surface-golden/` | Committed per-profile golden fixtures, one per profile asset that declares tools, of the surface served under that declaration |

## Doubles Policy

- No mocking of file I/O; tests use fixture directories as real file trees.
- Tests do not connect to external services; all operations are local file reads/writes.
- An MCP-surface double is `RecordingFastMCP` from `tests/declaration_support.py` (change 1zim4): a real `FastMCP` whose tool table holds `Tool` objects, so the server's middleware and a distribution's declaration machinery run against it as against the server. It also records each tool function as registered (`tools`, before the middleware wraps the served copy) and each resource function by name and URI. No hand-written recorder stands in for the tool table.

## CI / CD

No automated CI pipeline currently. All tests run manually.

Minimum verification bar for any framework script change:
1. `python3 .wavefoundry/framework/scripts/run_tests.py` passes (bytecode is written only under `.wavefoundry/cache/pycache/`, with or without `-B`)
2. Docs gate: **agents** — MCP **`wf_validate_docs`** succeeds (use **`wf_garden_docs`** first when metadata needs refresh); **CI / no MCP** — `wf docs-lint` passes on the Wavefoundry repo itself

## Framework Script Hygiene

Tests write only under temporary roots, never into the repository under test. The runner's repository-state guard (see the Canonical Runner section) rejects material/unclassified tracked or non-ignored changes and edit-gate changes, apart from the tolerated documentation changes of change 23nqu; supported worker writes under the waves, plans and `docs/` roots are refused before mutation.

Run tests with `python3 -B .wavefoundry/framework/scripts/run_tests.py`. Bytecode goes only to the project cache `.wavefoundry/cache/pycache/` (see **Bytecode cache** in the Canonical Runner section); a stray `__pycache__` under `.wavefoundry/framework/` is a defect to report, not routine cleanup, although the runner still removes any it finds under the framework directory.

## Minimum Verification Bar for Cross-Module Changes

Any change touching `.wavefoundry/framework/scripts/wave_lint_lib/` or `docs_lint.py`:
- All existing fixture tests must pass
- Docs gate: **`wf_validate_docs`** (MCP) or **`wf docs-lint`** (CLI) on the Wavefoundry repo

Any change to `docs/prompts/prompt-surface-manifest.json` or `.wavefoundry/framework/VERSION`:
- **`wf_validate_docs`** or **`wf docs-lint`** must pass (manifest `framework_revision` validation)

Agent-memory supply or validation changes additionally require:

- record parser/lint parity for source-event and validation metadata;
- executable promote/retain/reject/rewrite paths, including serialized rewrite
  and explicit partial-failure recovery;
- re-proposal after rejection/supersession proving the source is not regenerated;
- close-time missing/pending validation diagnostics and a zero-memory control;
- install and upgrade carrier checks; and
- a bounded real-wave backfill report whose activated records are individually
  checked against evidence and the current target.


## Graph community publication controls (wave 207t4)

`test_graph_transactional_state.py` exercises actual build/version-reset and
orphan-reconciliation paths, complete replacement after recomputation and valid
analysis reuse, real SQLite rollback and concurrent WAL readers, source/schema
refusals, normal layer isolation versus intentional global reset, supported ID
stability, valid empty graphs, historical stamps and bounded membership deltas.
Corruption controls independently remove community/member rows, substitute an
unknown identity without changing counts, introduce duplicate/orphan memberships,
and contradict catalog metadata or fixed-category assignment. Valid unchanged
reuse forbids expensive analysis and writes no memberships.

`ControlledCommunityPublicationResponseTests` in
`test_server_tools_retrieval.py` extracts four controlled JSON artifacts through
the real graph producer: two production and two larger generated-evidence
communities. Literal independent identity, count, hub and order assertions at
limits one and two run after reset recomputation, reset reuse and same-fingerprint
membership repair. The fixture does not copy this checkout's graph. The formerly
live partition tests now use the hermetic published fixture described above
(wave 2071n). Any executed live setup or graph smoke check remains separately
labeled qualification; these fixture tests do not establish it.

Known-bad source controls must reach actual publication or stored-response
assertions: dropping reset propagation/preparation or bypassing completeness must
fail for lost rows, missing repair publication or incorrect public IDs/hubs,
without import errors or unintended skips. A full canonical suite and live setup
qualification remain separate from these focused tests and from plan readiness.

## Reviewed guard-only qualification acceptance

Wave 21k15 adds one runner-owned `--reconcile REPORT` inspect/accept operation.
It preserves three distinct facts: complete passing worker execution, the original
repository-guard refusal, and a later explicit operator acceptance of exact
non-behavioral differences. `run_tests.py` owns capture, classification, binding,
locking and receipt publication; `qualification_report.py` owns bounded contained
report storage. No new MCP tool, lifecycle approval or alternative close/package
authority is added.

A default full run observes content hashes for guard-covered files and captures
bounded optional eligible Markdown/gate bytes. Only changed before/after bytes,
original guard reasons and execution identity need persistence in the existing
qualification cache. Capture and report limits fail recovery closed without
failing an otherwise green ordinary run. Existing validated canonical bookkeeping
retains its normalization; material wave/change/ledger authority cannot be
accepted as editorial through this exception.

Inspection verifies complete terminal worker coverage, the original unchanged
framework identity, supported differences and current observations before returning
a bound token and exact documentation diffs. Acceptance requires that token and
an explicit operator review attestation; it launches no workers or bytecode warming.
Known boolean gate closure only classifies eligibility. Markdown location and a
nonempty attestation never establish semantic equivalence or human authentication.
Incomplete workers, changed inputs, unknown paths, links, stray artifacts and
uncaptured changed bytes remain refused.

Eligibility is unchanged by the documentation tolerance of change 23nqu: only an
edit to an existing non-record Markdown file under `docs/`, plus a known gate
closure, can be accepted. The recovery record is built from the guard's change
list before tolerance is applied, so inspection accepts and refuses the same
paths as before, and a refused run that also holds a created or deleted
documentation file (such as a new plan) still cannot be reconciled.

The runner and existing publication locks protect supported publication; rechecks
immediately precede writes. The failed original is immutable; a separate annotated
accepted detail and ordinary receipt preserve execution identity/time and acceptance
identity. An identical retry may recover partial publication while refusing a newer
unrelated receipt. Cache/export reuse retains the annotation. These checks do not
provide isolation against arbitrary same-user native mutations. Historical runs
without original structured evidence remain ineligible, and this runner change
cannot qualify its own unexecuted code through reconciliation.

The public success fixture must prove zero worker launches, preserved original
failure and annotated accepted provenance. Adjacent negative controls isolate each
refusal; stale inspection, partial publication, retry and existing consumer reuse
cover the state transitions. See [operator commands](../contributing/build-and-verification.md#reviewed-bookkeeping-reconciliation).

## Compact qualification and review working material

Review and hook tests separate default-byte history from configured vocabulary (wave 22lli). The council test evaluates its unchanged historical hashes under frozen default item/container names, then checks actual profile output separately, including typed authority and the next action. Lifecycle attribution and path-refusal assertions use configured names without changing machine keys or rejection behavior. Hook parity compares the copied committed hooks with a fresh render; a profile overlay may substitute only the single anchored modernization-briefing item noun from the base profile to the effective profile. The base may itself be a downstream profile. Default bytes and all unrelated hook bytes remain exact, alongside the existing declaration-specific pre-edit checks. Never regenerate the committed fixture before comparison or normalize arbitrary prose to make a profile pass. Negative controls must detect wrong labels, changed authority text and unrelated hook changes.

`run_tests.py --qualification-report .wavefoundry/cache/qualification/<name>.json` exports one bounded report from executed unittest worker callbacks. It includes module-qualified skipped-test identities/reasons and terminal/count/completeness checks; ordinary console lookalikes cannot supply a skip identity. The worker nonce is readable by tests in the same process and provides protocol correlation, not authentication against that process; a matching frame can be forged by that code. Reports and comparisons remain diagnostic observations, not independent execution attestation or canonical receipts. Complete successful default runs automatically retain one bounded `last-default.json` under the ignored qualification cache, replacing the previous success without accumulating history. Optional retention failure is reported separately and does not change receipt authority. Focused/profile reports remain diagnostic/qualification detail, independently of the default complete canonical green receipt; a profile child exports its detail before temporary-tree cleanup and never writes the source receipt. Behind a current green receipt, a cache hit can export the retained complete report at another requested path only when source identity and the discovered worker inventory match exactly. Missing or invalid detail is explicitly unavailable, never fabricated from counts; a cache hit never starts workers. Focused, profile, schedule-control and failed runs cannot directly replace retained default detail, and the retained path is reserved against explicit report writes. The reviewed guard-only exception publishes a separately annotated accepted derivative while preserving its original failed attempt. Exact qualification needs an explicitly requested uncached run only when matching detail is unavailable.

The report directory is outside framework input hashes and pack payloads. Linked, special, protected and unowned destinations are refused; an owned report is atomically replaced, including identical-content and mode-only writes. Publication carries the initially owned final identity (or initial absence), rechecks unlinked lexical parent identities against the held descriptor on POSIX, and refuses detected final or parent substitutions while preserving original and alternate targets. Native Windows checks and replaces by path; neither branch excludes all same-user changes in the final check-to-commit interval. Decoder recursion/memory failures become caught refusals. Compare reports with `qualification_report.py --compare <default> <candidate> --profile second|declared`; second-profile extras require execution-associated default-profile-only markers, while declared skips must match exactly. Missing workers, duplicates, contradictory observations and changed reasons refuse qualification. No consumer upgrade invokes this source-release facility.

`--qualify-profile NAME --qualification-report PATH` is the explicit compatibility path. The source-owned coverage inventory classifies all discovered files and pins the independent footprint plus runner, worker, profile application, profile module and profile asset contracts. The initial exemption is only `test_check_version.py`: pure version comparisons and temporary revision-file fixtures with a stdlib-only helper chain, independent of both vocabulary/layout and tool declarations. All 186 other current workers stay required or uncertain. Unknown or changed inputs fall back to all files; no import graph, filename heuristic or changed-only planner is used. Full `--profile` runs remain available. Reports distinguish full, compatibility and diagnostic scope; comparison recomputes trusted selection from the source tree, verifies exact membership and applied profile, and filters skips from the complete default baseline to the same subset. Diagnostic selectors never become compatibility qualification merely by reporting success. Initial coverage is checked against one full reference matrix and finite fault controls; no timing threshold or additional ordinary wave/upgrade gate is introduced.

Routine review working packets and green transcripts stay temporary. Final evidence, source/profile identities, disagreements, reproducible commands, limits and retained unique-proof references belong in wave.md, with typed authority in immutable events.jsonl. Reuse a matching current receipt after source qualification; validated routine bookkeeping alone does not require another suite or reviewer cycle. Independent required review and fresh full documentation gates remain mandatory.

## Combined package qualification

Combined-package coverage verifies lean/combined framework parity, one companion copy, exact asset-set guards and deterministic same-build selection. Tiny canonical model fixtures exercise cold-cache provisioning, exact-cache reuse without extraction, malformed envelopes and payload refusal with cache preservation. Public executable, CLI and MCP entry tests cover the older-runner boundary; retained-source interruption and launch-failure controls must remain recoverable after the original input disappears. Preview checks compare target/cache state. Focused controls and the normal shared qualification receipt are reused across the wave; packaging does not justify another unchanged default suite.

## Release publication evidence

The publisher rehearsal uses a local draft and published-release fixture. It exercises incomplete uploads, unexpected assets, asset substitution, tag resolution and failed attestations. Local qualification does not exercise GitHub's signing service. For a hosted release the publisher compares the remote tag with the intended stamp commit, checks the complete asset inventory and verifies the release and each local file against GitHub's release attestation, including `SHA256SUMS`. An upload response alone cannot establish that result. See [Package Wavefoundry](../prompts/package-wavefoundry.prompt.md).
