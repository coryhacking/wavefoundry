# Embedding Model

Owner: Engineering
Status: active
Last verified: 2026-12-23

## What This Document Covers

How semantic search works in Wavefoundry, why the design choices were made the way they were, what the regression tests protect, and what to do when the model needs to change.

---

## Why Semantic Search at All

Wavefoundry's docs corpus (wave records, specs, prompts, seeds, architecture docs) is navigated by agents that often don't know the exact file name or keyword to search for. They might ask "how do I start a wave?" when the relevant docs say "prepare wave" or "wave lifecycle." Lexical search fails this class of query; embedding-based semantic search handles it naturally.

The trade-off is operational complexity: the model must be cached locally before the server can embed queries, and the stored index vectors must have been produced by the same model that's used at query time. Both of these constraints are enforced explicitly rather than left implicit.

---

## Current Model

| Constant | Value | Dimension | Defined in |
|----------|-------|-----------|------------|
| `DOCS_MODEL` | `Snowflake/snowflake-arctic-embed-s` | 384 | `indexer.py` |
| `CODE_MODEL` | `Snowflake/snowflake-arctic-embed-s` | 384 | `indexer.py` |
| `RERANKER_MODEL` | `cross-encoder/ms-marco-MiniLM-L-6-v2` (logical) → `Xenova/ms-marco-MiniLM-L-6-v2` `onnx/model_fp16.onnx` (GPU) | logit | `indexer.py` |

### Optional Tensorwell execution (wave 20nju)

The distribution declaration in `inference_profile.py` selects `tensorwell` (the
shipped automatic default), `local`, or `extension`. All setup, index build, query,
search reranking, memory reranking and background preparation consumers select
through `inference_provider.py`. Repository configuration never selects a provider.
`local` prevents Tensorwell discovery and startup while preserving eligible local
inference. `extension` requires both pinned-model capabilities and never falls back
to local inference or Tensorwell. Only the default mode schedules Tensorwell startup;
neither changing modes nor shutting down Wavefoundry stops the shared daemon.

An extension declares full precision independently of host hardware. The same
validated identity drives index comparison, publication metadata and query
selection. An existing INT8 index still requires an explicit compatible rebuild;
mixed stored layer classes cannot select the extension. Tensorwell and local modes
retain their existing host-based build policy. The adapter receives raw query text
and applies preprocessing exactly once. Its reranker returns calibrated raw logits;
agent search applies one sigmoid and memory retains the `>= -4` cutoff.

`WAVEFOUNDRY_DISABLE_RERANKER` disables reranking in every mode.
`WAVEFOUNDRY_DISABLE_TENSORWELL` and the existing local execution-provider controls
continue to constrain the default Tensorwell mode; they do not redirect an explicitly
declared enterprise adapter. Adapter authors own endpoint, credentials, transport
deadlines and model identity assertions, with no requirement to expose local weights.
The exact contract is in `docs/architecture/contracts/mcp-tool-surface.md`, **Inference adapters**.
Synthetic fixture qualification covers dispatch and response validation, not a live
enterprise endpoint, model equivalence qualification or enterprise hardware.

`tensorwell_client.py` can reuse an installed local Tensorwell service for both pinned
models. The initial compatibility table admits the qualified macOS CoreML Arctic S
and MiniLM-L6 pair only. Matching model names is insufficient: the full immutable
profile identities bind artifact hashes, runtime, preprocessing and precision to the
Wavefoundry model-set fingerprint. Unknown identities or partial configurations keep
the local path. Model pins and the `full`/`int8` index compatibility rules are unchanged.

Index builds, including small incremental batches, select a compatible service before
constructing local sessions. Queries follow recorded index precision; a shared model
with conflicting layer precisions is not eligible for service selection. Explicit
provider controls and `WAVEFOUNDRY_DISABLE_TENSORWELL=1` retain local inference.
`WAVEFOUNDRY_DISABLE_RERANKER` disables both normal and memory reranking. Memory
retrieval also selects the service before local caches or construction, including a
prior CPU-load failure. Its separately qualified raw-logit cutoff stays `>= -4`;
unavailable service selection retains the CPU INT8 singleton fallback. Selected-call
failure uses explicit lexical recovery without a local retry. This is retrieval
relevance, not memory approval or publication. Previously loaded fallback sessions
are not evicted by service selection.

The adapter sends raw text with an explicit document/query role. Tensorwell applies
the query prefix once; local embedding keeps its existing prefix handling. Reranking
returns raw logits in input order, leaving normal search to apply sigmoid and
ranking, and memory search to apply its unchanged raw cutoff. Requests split on serialized UTF-8 bytes and item counts, without truncating
text. One operation pins its service instance and profile identity and validates all
results, including finite float32 representability, before returning them. A failed
selected operation does not mix partial service output with local output; existing
unavailability/publication handling applies.

Discovery requires authenticated capabilities `schema_version` 1 or 2 on the same pinned
instance as readiness and model descriptors. Missing or unsupported capabilities
select the local route with `capabilities_unsupported`. Numeric limits are validated
and clamped to local bounds; capability negotiation is cached for the instance's
lifetime. The wire reader normalizes nested `limits`, `timeouts.max_ms` and
`workloads.supported` into the existing internal capability names, and validates
the fixed timing/session advertisements. Both adapters derive workload from their entry point: `embed()` is batch,
`embed_query()` and `rerank()` are interactive. Distribution callbacks retain the
existing `role`/`deadline` contract and receive no new `workload` keyword.

Tensorwell batch requests contain at most 32 items and use a negotiated service
deadline up to 300 seconds per request. Interactive service deadlines have a
30-second ceiling, respecting a smaller advertised maximum.
Connect establishment is bounded by the 2-second discovery budget; the request
watchdog adds a 10-second delivery margin. A batch operation is bounded by the
request count times its per-request allowance, and interactive work by 40 seconds.
Bodies are sized with the final workload, timeout and timing fields before sending.
Optional timing reports read `metadata.workload` and `metadata.timing`, validating
the matching workload and bounded integer queue, execution and total milliseconds
before storing the existing flat per-role observation. Schema 2's supported
`client_session` object advertises a random per-process
session hint that survives reload and changes after fork; it is not a credential.

The fixed failure vocabulary is `overloaded`, `deadline_exceeded`,
`service_unavailable`, `transport_uncertain`, `invalid_request`, `unauthorized`,
`model_not_found`, `request_timeout`, `payload_rejected` and `unexpected_response`.
Only transport uncertainty, service unavailability, exhausted credential recovery
and unexpected responses deselect the pair. Contract errors and overload leave it
qualified. All retry waits share the operation deadline and a four-attempt request
cap: overload allows three retries with bounded integer Retry-After and jitter;
batch deadline failure allows one retry after two seconds; interactive deadline
failure allows none. A 503 rechecks readiness after one then two seconds, at most
twice. Uncertain transport permits one rediscovery and retries only an unchanged
instance with unpublished output; 401 has one consistent rediscovery. Other
contract failures and unexpected statuses are not retried. One batch request and
four interactive requests have separate process-local admission limits; the slot
wait counts against the deadline. No hedged request or local-model retry is added.

Cached status separates the last readiness success from inference outcomes and
includes bounded per-role timing, outcome counters and optional capacity statistics.
The stats fetch runs after qualification at most once per cache window with its
own one-second timeout; failure does not unqualify the pair. Status itself performs
no HTTP. Wire statistics use `schema_version` 2 or 3 and a `models` array; rows
are selected by `model.id`, independent of array order, then normalized to the
two profile IDs for cached reporting. `model.load_count` is promoted to the existing
per-profile count; it is cumulative constructions, not residency. Missing/null
optional labels are omitted. Root policy fields are dropped rather than copied
into profile rows. Active and queued known-client counts remain separate.
Candidate acceptance separates real synthetic inference from isolated fault/recovery
controls in wave 20tpp; fixture checks do not establish native
Windows, Linux or WSL2 support.

Only actual MCP serving schedules one background startup attempt. A qualified installed
controller may start the configured service, with a 30-second total budget including
controller cancellation and reaping. Timeout signals only the exact owned CLI child,
never a process group or discovery PID. Starting is observed read-only; unknown
controller binaries may reuse ready compatible services but cannot auto-start them.
Imports, dry runs, reloads, status reads and standalone indexing do not start a service.
Wavefoundry neither installs/configures Tensorwell nor stops it on shutdown. Native
startup failure cleanup remains Tensorwell's responsibility.

Service selection suppresses unnecessary local session construction and optional
background downloads. Setup skips local preparation for each qualified embedding
workload at the required precision; a mixed model list is assessed per workload.
Local dependencies remain supported. Preparation messages describe selection,
not proof that an indexing child executed inference.

Before ordinary incremental setup prepares models, it asks the canonical indexer
for a dry-run plan with the requested semantic scope and inclusion flags, including
requested detached layers. Only an explicit successful current result permits
skipping native embedding preparation. The normal index build still runs: its
locking, source validation and maintenance remain authoritative. Full/rechunk,
identity changes, pending work and uncertain assessments retain normal guarded
preparation. A stale-path count alone never proves no work.

Tensorwell is optional per machine under the shipped automatic policy. An absent
or unselected service permits the normal compatible local path without a tracked
configuration edit or provider override. Setup refuses known stored/proposed
precision changes before local preparation and checks again after bounded provider
selection, which can change the precision decision. GPU availability alone is not
native-success evidence; the existing isolated probes and full/int8 rules remain.
A CPU execution label alone does not imply INT8: a GPU graph can fall back to
full-precision FastEmbed. The actual precision oracle governs compatibility.

The preliminary no-work observation grants no permission for incompatible work
that appears later. The indexer retains its all-layer guard and actual execution
checks; setup never silently rebuilds or elevates permissions. Its existing owner
writes the setup stamp only after successful complete core setup, with partial
and background semantics unchanged. Explicit local/extension policy, fresh and
legacy provisioning, and dependency-only, graph-only and migration prewarm-only
paths retain their existing contracts. Regression controls use real temporary
SQLite publication and setup completion with controlled native/provider leaves;
they do not qualify a new native platform or the operator's affected machine.

The provider owns model acquisition and file integrity. Wavefoundry validates its
supported model/configuration mapping, preprocessing, dimensions, response values
and persisted index compatibility. The service's reported profile identity is
compatibility metadata, not authentication of inaccessible weight files. Matching
dimensions alone cannot establish the same embedding space. Existing local and
bundled verification remains in place; online cache attestation is currently
non-blocking and this provider boundary does not repair or remove that legacy path.
Future API adapters need an explicit supported compatibility mapping, not access
to local weights or a new model hash. Framework provider selection is separate.

Compact state appears under `wf_server_info().data.tensorwell`.
Its legacy `qualified_pair` reason means both pinned models matched at the last
readiness/descriptor check, not that they executed. The additive `availability`
record keeps the observation time when compatibility is reused and marks stale or
unknown observations explicitly. INT8 or conflicting index precision can select
local inference while that last service observation remains compatible.
Each selection invocation carries its own fixed reason. Waiting beyond the existing
discovery deadline reports `discovery_contended`; an existing failure backoff reports
`discovery_backoff`. These selection outcomes leave the prior compatibility
observation untouched, even when another selection updates shared discovery status.

`wf_server_info().data.inference` separately reports selection, attempted provider
return, caller acceptance and the last accepted provider for query embedding,
normal search reranking and memory reranking. Failed selected service calls retain
their service provenance without inventing a local retry. `in_process` may mean
CoreML or another supported accelerator; the recorded accelerator label describes
the model's reported provider, not proof of physical device use or internal recovery.

Four fixed weak ownership slots observe the docs/code embedding and search/memory
reranker model objects independently of current selection. A retained local cache
can remain `loaded` after service selection; shared normal/memory CPU objects expose
`shared_with` rather than doubled session counts. A fresh service-only lifetime can
report `not_loaded`. Construction, untrackable/replaced objects and reload-held
references make absence `unknown` when ownership is incomplete. Weak observations
never keep a model alive and say nothing about native daemon memory or physical
memory reclamation. This change adds no eviction.

Observations belong to one MCP process and reload epoch. Reload resets execution
records and compatibility, retains live weak ownership evidence and makes absent
ownership conservative; old completions cannot publish into the new epoch. A fork
does not adopt the parent's observation history. Status reads copy only bounded
metadata under a short lock and do no model, inference or service work. See the
`docs/architecture/contracts/mcp-tool-surface.md`, "Cached inference status", for the complete contract.

Indexing children report their own `embedding_execution` separately through build
logs and `index_build_status`, using a build/pass identity and per-layer provider
aggregates. `accepted_inputs` counts inputs whose complete embedding result passed
the indexer's shape, dimension and finite-value validation; it excludes reused
vectors. Tensorwell logical-request counts exclude transport retry attempts, and
successful requests passed the client's response validation. An operation can have
successful requests but no accepted inputs if a later batch fails. Local and opaque
extension providers expose null request counts, rather than invented HTTP activity.

These counts describe observed work, not unique chunks, daemon totals, physical
device execution or exactly-once processing. Source-drift retry work remains in
the invocation totals. `state: succeeded` requires the build's successful result;
failed/incomplete attempts remain separate from the last successful execution
summary. No-op builds report zero new work. Legacy or conflicting log evidence
reports unknown. No status request sends inference or constructs models, and no
per-chunk history is retained. Model/precision compatibility identity is unchanged.
See [transport trust](threat-model.md#optional-tensorwell-client) and
[verification](testing-architecture.md#tensorwell-qualification).

### Reranker (cross-encoder), FP16-on-GPU / INT8-on-CPU (1p52p, ADR `1p52q`)

The cross-encoder reranker scores query↔passage **pairs** on every search, embedded as a
**rerank-FIRST** stage in `code_ask`'s agent ranking (see `search-architecture.md`)
(`accel_embedder.StaticShapeReranker`). It runs on whatever hardware is present: **FP16 on the GPU**
(CoreML/CUDA/ROCm/DirectML, ~350 ms/query) or **INT8 on the CPU** (`model_int8.onnx` on
`CPUExecutionProvider`, ~960 ms/query — 2× faster than FP32, no ranking loss). Reranking is skipped
(→ vector/coverage order) only when explicitly disabled (`WAVEFOUNDRY_DISABLE_RERANKER`) or unbuildable.

**Active model: `ms-marco-MiniLM-L-6-v2`** (6-layer, 22M) via its Xenova FP16 export. It was chosen
over the SOTA-but-heavy `bge-reranker-base` (278M) after a head-to-head on this index:

| | bge-reranker-base | **ms-marco-MiniLM-L-6** |
| --- | --- | --- |
| Known-answer recall (mean rank) | 1.67 | **1.07** |
| Per-query rerank (~60 cands) | ~1,650 ms | **~380 ms** |
| Process RSS | 6.3 GB | **0.77 GB** |
| Warm load / restart | ~26 s (cache ineffective) | **3.1 s** (cache works) |
| CoreML cache | 2.0 GB | **0.2 GB** |

ms-marco-L6 matched or beat bge on every axis here. The restart difference is structural: ORT's
`ModelCacheDirectory` caches the ONNX→CoreML conversion, but for a 278M model CoreML re-specializes the
2 GB MLProgram into ~6 GB of runtime every session regardless — so bge stays ~26 s/restart while
ms-marco-L6 (small enough that the cached conversion dominates) warm-loads in 3.1 s. Newer small
rerankers were evaluated and rejected: `gte-reranker-modernbert-base` fragments + crashes on CoreML
(ANE error), `jina-reranker-v2` is the same size as bge, `mxbai-rerank-xsmall` ships no FP16 export.
Confidence is calibrated on the cross-encoder `sigmoid(logit)` scale (high ≥0.5, low <0.1),
unchanged by the embedding-model swap.

### Embedder precision: FP16-on-GPU / INT8-on-CPU (1p93a, ADR `1p92d`)

The docs and code selectors both default to Arctic S. For local embedding,
`accel_embedder.make_embedder` selects a `StaticShapeEmbedder` export by provider.
The defaults from ADR `1p92d` still apply.

- **GPU** (CoreML/CUDA/ROCm/DirectML): the FP16 clean export (`CLEAN_ONNX_SOURCES`), static-shape
  `32×512`, CLS-pooled + L2-normalized. Arctic's own export is already clean
  (no `com.microsoft` contrib ops), so its `CLEAN_ONNX_SOURCES` entry points at the base Snowflake
  repo, which publishes **both** `model_fp16.onnx` (GPU) and `model_int8.onnx` (CPU).
- **CPU** (no GPU): the INT8 export (`EMBEDDER_CPU_ONNX_FILE = onnx/model_int8.onnx`,
  `_resolve_embedder_cpu_files`) on `CPUExecutionProvider`, a distinct `cpu_int8_static_…` cache key
  so it never collides with the FP16 GPU graph. A gold-labeled NL→code eval (ADR `1p92d`) showed
  **INT8 = FP16** recall on the reranked retrieval path (recall@1/3/5 identical, 0/30 regressions),
  so INT8-on-CPU is retrieval-equivalent while cutting the full CPU pipeline ~176 MB → ~80 MB.

A GPU machine can use full-precision FastEmbed on CPU when a graph cannot run on the GPU.
Before any CoreML static graph runs in a long-lived process, an isolated child executes and repeats
the exact full-batch production graph. Arctic S must produce 384-dimensional vectors with CPU parity;
the L6 reranker must produce finite scores. An abnormal child exit, native crash, or timeout marks
that workload unsafe for the process and forces the CPU/fallback route, so ONNX/CoreML cannot take
down the MCP or index-build parent. This guard covers macOS/ONNX Runtime combinations where Apple
Espresso can raise an uncatchable native `SIGSEGV` during batch input copy.

**Precision class in `model_versions` (wave `1p936`).** Each layer records
`<model>@full@<fingerprint>` for compatible FP16 and FP32 vectors or
`<model>@int8@<fingerprint>` for INT8.
Queries follow the published class even across machines. Changing class requires
an explicit rebuild that re-embeds the affected content. Switching providers
within the same class and vector profile can reuse unchanged vectors.

**Incremental small-batch → CPU routing (wave `1p938`).** The GPU accel embedder pins a `32×512`
static shape and pads every call to 32 rows — optimal for a bulk index build, wasteful for the
post-edit hook's incremental reindex of a handful of chunks. When a run on a GPU machine would embed
fewer than `INCREMENTAL_GPU_MIN_CHUNKS` (= `STATIC_BATCH` = one full GPU batch) chunks, it routes to
the full-precision CPU fastembed path instead (cos 1.0 with the FP16 index → same `full` class → no
re-embed). No effect on a CPU-bound machine (no GPU session to skip). Threshold and measurement in
ADR `1p92d`.

Wave `1v0r0` keeps the document and code selection points separate but assigns both to Arctic S.
Equality is detected at the build seam: one execution class is chosen from the larger layer
workload, one embedder is loaded, and the same object serves both layers. If a future reviewed
change gives the selectors different identifiers, each resolves independently through the same
generic path. Both remain 384-dimensional.

#### CoreML save failure during incremental setup

The downloaded weights, static ONNX graph and compiled CoreML model have
separate caches. A readable set of weights can coexist with a blocked write
to the macOS temporary folder. The isolated probe allows one retry. It can
repair a missing temporary directory or retry a failed save in a private
directory that lasts through the inference check.

Only default `auto` selection can use the CPU exception. Setup checks each affected
layer for an exact published `<model>@full@<fingerprint>` match, including when docs and code
share a model. A bare name or unknown identity cannot establish eligibility.
CoreML may still need a separate working directory even when private scratch
and `$TMPDIR` are writable. A failed save and a failure to create that
working directory qualify in either order. Repeated save failures and
unavailable private scratch after a failed save also qualify. A working
directory error alone does not qualify.

The probe reports CPU verification separately from eligibility for recovery.
Setup needs both results from the same CoreML probe. A later provider cannot
supply missing evidence. Disk exhaustion, invalid models, invalid vectors
and unrelated retry failures block the exception even if CPU inference passed.
To use CPU for that model at `full` precision, setup must verify the cached model
offline, match the revision and vector profile, and run inference successfully.
CPU may be slower. A cache hit or a successful probe alone cannot establish
which executor produced the published vectors.

The choice lasts for this operation. Fresh CPU-only setup still defaults to INT8.
Existing INT8 layers, explicit provider requests, qualified services, declared
adapters and deliberate rebuilds retain their usual behavior. Revisit ADR `1p92d`
before extending the exception.

CoreML static graphs now include the source digest and revision in their cache
key. The compiled entry also depends on the static graph, shape, runtime and
provider options. A first run may need disk space to compile a new entry.
The worker leaves older entries in place for other versions. If the cache
cannot accept a new graph, the isolated probe can fail and the workload can
fall back to CPU. The reranker chooses its own execution path and never writes
index vectors.

### Independent selectors and the Arctic query prefix

`arctic-embed` is **asymmetric**: a query carries the instruction prefix
`"Represent this sentence for searching relevant passages: "` while a document/passage carries
none. The pipeline embeds with fastembed `.embed()`, which does **not** auto-apply prefixes, so:

- The **query** prefix is applied explicitly in `server_impl._embed_query` via
  `indexer.query_embedding_prefix(model_name)` (which reads `EMBEDDING_PREFIXES`). Because both
  active selectors name Arctic S, both document-search and code-search queries receive the same
  query-only instruction.
- The **document** side stays prefix-free (correct for arctic). An import-time invariant,
  `indexer._assert_active_models_have_empty_document_prefix()`, guards that no active model declares
  a document prefix the build path would silently drop.

Changing either selector trips that layer's `model_versions` mismatch. Model-set v2 also advances
the shared compatibility fingerprint, so the v1→v2 transition opens one atomic all-layer rebuild
and cannot publish mixed vectors. Later unchanged-v2 work remains incremental. A precision-class
change (`full ↔ int8`) also forces the affected re-embed (see the precision-class section above).

### Historical: BAAI/bge-base-en-v1.5 (superseded)

The sections below record the earlier `bge-base` benchmark (wave `12br9`) and the code-specific
model research. They predate the move to `bge-small` for code and the `1p4wx` docs split, and are
retained for the decision history.

### Why BAAI/bge-base-en-v1.5

**Measured retrieval quality.** A benchmark evaluation in wave `12br9` against a 32-query ground-truth set drawn from this repository showed `bge-base` at 90.6% top-3 accuracy overall (100% code-intent, 90% docs-intent) vs `bge-small` at 81.2% (88.2% code, 80% docs). The 12pp improvement on code-intent queries was the deciding factor — `bge-small` has no code-specific training and structurally underperforms on code retrieval queries.

**fastembed offline compatibility.** The critical operational constraint is `local_files_only=True`. `bge-base-en-v1.5` is a first-class entry in fastembed's curated offline model list (served from `qdrant/bge-base-en-v1.5-onnx-q`).

**Full rebuild time is acceptable.** With sorted-batch embedding (chunks sorted by length before batching to minimise padding waste), a full rebuild of this repository's ~3,100-chunk corpus takes ~280s at 11 chunks/s. Incremental updates (633ms for 5 chunks) are fast for day-to-day use. Full rebuilds only occur on first setup or forced re-index.

**Alternatives evaluated (wave 12br9 benchmark):**

| Model | Dim | Code acc | Overall acc | Full rebuild | Reason not chosen |
|-------|-----|----------|-------------|-------------|-------------------|
| `BAAI/bge-small-en-v1.5` | 384 | 88.2% | 81.2% | 85s | Replaced — code quality gap |
| `jinaai/jina-embeddings-v2-base-code` | 768 | — | — | — | No INT8 fastembed export; FP32 too slow |
| `nomic-embed-text-v1.5` | 768 | — | — | — | FP32 only; fastembed INT8 registry broken |
| `nomic-embed-code` | 3584 | — | — | — | 28 GB 7B-parameter model; disqualified |
| `text-embedding-ada-002` (OpenAI) | 1536 | — | — | API only | Requires network; unacceptable for offline-first |

**Code-specific models researched (2026-05-04):**

Prompted by community reports (r/LocalLLaMA, March 2026) of newer code retrieval models, and decision log note in wave 12c86 to revisit when a code-specific INT8 ONNX model in fastembed outperforms bge-base on the ground truth set.

| Model | Params | CoIR | In fastembed | INT8 ONNX | Verdict |
|-------|--------|------|-------------|-----------|---------|
| `google/embeddinggemma-300m` | 300M | strong on CoIR (community reports) | ✓ (builtin_sentence_embedding.py, not yet in public docs) | ✗ FP32 only (1.24 GB) | Blocked: no INT8; 10× heavier than bge-base |
| `SFR-Embedding-Code-400M_R` (Salesforce) | 400M | 61.9 | ✗ | — | Blocked: not in fastembed |
| `CodeSage-Small` (Salesforce) | 130M | 54.4 | ✗ | — | Blocked: not in fastembed |
| `nomic-embed-code` | 7B | — | ✗ | — | Blocked: not in fastembed; 7B param model |
| `Voyage-Code-002` | — | 56.3 | ✗ | — | Blocked: cloud API only |
| `voyageai/voyage-4-nano` | 340M | RTEB-code 80.66 (not CoIR) | ✗ | int8/binary output, not via fastembed | Evaluated 2026-06-19, **not tested** — parked locally; remote-GPU candidate (see note below) |

**Conclusion (2026-05-04):** No code-specific model with INT8 ONNX exists in fastembed. `google/embeddinggemma-300m` is the closest candidate but lacks quantization and is 10× larger. Revisit when fastembed adds an INT8 build for embeddinggemma or a comparable code-specific model.

**Update — `voyageai/voyage-4-nano` (2026-06-19, evaluated only, NOT tested against our corpus):** Open-weights (Apache-2.0; loadable via Transformers / Sentence-Transformers / vLLM, so local-only-compatible — unlike API-only Voyage models), ~340M params (≈3× `bge-base`), 32k context, Matryoshka dims 256–2048, int8/binary output precision. RTEB-code 80.66 (+5.5pp over `voyage-3.5-lite`'s 75.13) — but RTEB is VoyageAI's own benchmark and the sheet had no `bge`/OpenAI/Cohere rows for an apples-to-apples comparison. **Parked for the local path** for the reasons this section already documents: it's ~3× the size (the shipped FP16/CoreML speed win is tuned for `bge-base` and would not transfer for free), and the embedder is not the code-retrieval lever here — deep-rank misses are an NL→code vocabulary gap fixed by hybrid-lexical + reranker + chunking, not a base-model swap (ADR `1p52q`, `1p50s`). The one genuinely differentiated axis is the 32k context (a capability, not quality vs `bge`'s 512). **However, the size objection inverts for a future remote embedding *compute* backend** (a planned, opt-in direction — *only the embed call is offloaded* to dedicated/enterprise GPU hardware via API; the SQLite vectors and index database, and all change-detection stay **local**): there the 3× params is not a local-throughput blocker, and the open weights mean it can be **self-hosted on the enterprise GPU** rather than consumed as VoyageAI's cloud API (fits a no-external-SaaS posture). Re-evaluate `voyage-4-nano` (and the larger `voyage-4` / `voyage-4-large` tiers) as a remote-compute candidate when that backend lands — gated on a `code_ask` test-pack head-to-head, not RTEB. Remote embedding *compute* must remain **opt-in**; the local index (unified SQLite index) and the local-compute default stay unchanged.

**Merkle tree for index change-detection — evaluated, low value (2026-06-19):** Considered a Merkle tree to answer (a) "did anything change?" (root-hash compare) and (b) "what changed?" (subtree diff) for semantic + graph indexing. **Not worth adding** for this architecture. Change-detection is already content-hash-based and entirely **local**: per-file SHA-256 in the index database's build bookkeeping (`_detect_changes`) + per-chunk `chunk_hash` in canonical SQLite rows for semantic, and per-file `source_hash` in the graph state store (`project-graph-state.sqlite`, wave `1p9q2`) for the graph — so "what changed" is already answered precisely at file/chunk granularity (a Merkle tree is just the hierarchical generalization of this flat map; it adds no precision). A Merkle tree's only real wins are (1) an O(1) root-compare to skip the no-op directory walk and (2) subtree pruning — both *optimizations of the walk*, both requiring an incrementally-maintained tree fed by a **trusted, complete change feed** (the post-edit hook misses `git pull`/`checkout` and external edits, so a fallback walk is still needed for correctness), and both marginal at the current corpus scale (~1.1k files; the no-op path already skips file *reads* via the stat cache). The one case where Merkle trees genuinely shine — diffing **remote** index state to ship only changed leaves — **does not apply here**: the planned remote backend is stateless embedding *compute* only (SQLite vectors and state stay local), so there is no remote index state to diff. Merkle is also a **weak fit for the graph** specifically — edges cross file/subtree boundaries (a change in one file invalidates referrer edges elsewhere), so subtree-locality breaks and you cannot prune cross-file edge re-resolution by subtree (the graph merge pass handles this with symbol-name-scoped invalidation — wave `1p9q2` — not subtree locality). **Revisit only** if the corpus grows large enough that the per-refresh walk becomes a *measured* bottleneck — profile first.

The model is not special or irreplaceable. The regression tests exist to make future upgrades safe and auditable.

---

## How It Works

### Reusing a read-only model cache

Setup can use a complete local model set without writing to the model cache.
`model_bundle.local_model_set_status()` reports `current` only when the files
under each component's `refs/` and `snapshots/` match the release verification
manifest and each `refs/main` contains the exact revision bytes. Hugging Face
uses those bytes verbatim, so a trailing newline still requires repair.
Component markers are optional. Any present marker must agree with the release
version, embedding fingerprint and file hashes for this check to pass.

Without a bundle, setup skips marker publication for a current cache. Explicit
`attest_online_cache()` calls still normalize legacy refs and write markers
after verification. With a bundle, setup verifies the supplied manifest and
streams each model file through the hash check even when the cache is current.
For a combined package it also checks the embedded ZIP against the descriptor.
On a cache hit it reads that ZIP in place. A corrupt archive fails before
publication. A valid bundle can repair missing or damaged components while
preserving verified newer versions and rejecting a conflicting fingerprint
for the same version.

Bundle publication, marker updates and quarantine share a writer lock in
each affected cache root. A verified read requires no lock file. Setup checks
the files again before reporting reuse, and quarantine checks that the damaged
directory still has the same identity. A busy writer calls for waiting and
retrying setup. These checks coordinate Wavefoundry processes. External
programs can still change files after verification.

When the operator uses custom cache paths, the external retry carries
`FASTEMBED_CACHE_PATH` and `WAVEFOUNDRY_ONNX_SRC_CACHE` for that command.
An archive chosen through `WAVEFOUNDRY_MODEL_BUNDLE` becomes an absolute
`--model-bundle` argument. An explicit command-line choice takes precedence.

### Index build time (`setup_index.py` + `indexer.py`)

1. `walk_repo()` yields all non-excluded files (respects `.gitignore`, `.aiignore`, hardcoded excludes)
2. `chunker.py` splits each file into chunks — Python files via AST, Markdown via header splits, JS/TS/Go/Rust/Java/C/C++/C#/Bash/Kotlin/SQL via tree-sitter AST (wave 12c86 + SQL follow-up), others via line windows. Tree-sitter grammar packages must be installed alongside `fastembed`; `setup_index.py` checks for them. Chunking quality depends on these grammars being present; fallback to regex/line-window chunkers occurs automatically if any grammar is absent.
3. `fastembed.TextEmbedding` embeds each chunk's text — chunks are globally sorted by length before batching (minimises padding waste), fastembed batches internally at 256
4. Canonical chunks, FP32 vectors, external-content FTS and indexing metadata are persisted in
   `.wavefoundry/index/index.sqlite`. Docs and code use separate logical tables in the same file.
   Embeddings are prepared outside the writer transaction; related semantic changes commit together.

Subsequent builds reuse embeddings for unchanged chunk content and update metadata as needed.
A model, precision, model-set or walker identity change can require rebuilding; conversion alone does
not change the model or vector precision.

### Query time (`wf_server/server_impl.py` `WaveIndex`)

1. `_ensure_loaded()` reads the project's shared SQLite index and layer provenance.
2. Query embeddings use the layer's compatible model configuration with offline model loading.
   The native vector adapter validates dimensions and finite values before executing exact cosine
   search. Missing, invalid or unavailable storage follows the public tool's structured error path.
3. Metadata filters constrain candidates before top-K. Separate docs/code FTS5 results feed the
   existing hybrid fusion and reranker; conversion changes neither candidate counts nor final top-K.
4. Publication-epoch checks prevent a tool from accepting results spanning an index update.


### Why `local_files_only=True` and `HF_HUB_OFFLINE=1`

Cold downloads default to `HF_HUB_DISABLE_XET=1` before dependency imports. Set `HF_HUB_DISABLE_XET=0` to opt into Xet; the live environment also wins when Hub was imported earlier. All four online routes (clean Hub file, resident fastembed model, direct CPU indexer and optional MCP background warm-up) run the whole existing CA ladder under the same configured `setup.model_warm_timeout_seconds` wall deadline (1800 seconds by default) and scoped Xet/socket constants (`hf_hub_download_timeout_seconds` and `hf_hub_etag_timeout_seconds`, both 30 seconds by default). Repository settings apply outside setup main too; root-less helpers use defaults. Positive finite wall-clock durations are preserved through platform-sized waits sharing one original deadline; nonfinite durations use the default before ownership or worker launch. Cached local reads stay synchronous and query loading stays offline.

A deadline abandons native work; it cannot cancel it. The worker retains its model/cache ownership and constants until it exits, so a same-model retry fails fast and cache files must remain untouched while it lives. Different-model workers can overlap process-global constants; this guard does not provide global isolation. The Hugging Face Hub 1.18.0 import-time constants and native `hf_xet.download_files` call support the timeout rationale; the historical Windows hang cause was inferred, and native Windows behavior and every supported dependency version were not reproduced.


MCP servers run embedded in the IDE process. A surprise network call to HuggingFace Hub during a query would stall the agent for several seconds or fail silently in air-gapped environments. Forcing local-only mode makes query time both fast and predictable. The model is pre-downloaded and verified once by `setup_index.py`, which explicitly allows network access during setup.

### Lexical fallback

When semantic search is unavailable (model not cached, fastembed not installed, or index not built yet), `docs_search` automatically falls back to `search_docs_lexical`. The response includes `data.mode: "lexical"` and a diagnostic explaining why, so agents know they are getting degraded results. The server is always functional without the index — just at lower retrieval quality.

---

## Regression Tests

`SemanticEmbeddingRegressionTests` in `test_server_tools_retrieval.py` exercises the real fastembed path — no mocks. The tests skip automatically when fastembed is not installed or the model is not locally cached, so they don't block CI environments that haven't run `setup_index.py`.

The purpose of these tests is to make model changes fail loudly rather than silently. Without them, you could change `DOCS_MODEL` and the system would appear to work — `docs_search` would return results — but those results would be garbage because the stored vectors and the query vectors were produced by different models (the layer compatibility check would catch _that_ specific case, but a dimension-compatible new model with a different embedding space would not be caught).

### What each test protects

| Test | What it pins | Why it matters |
|------|-------------|----------------|
| `test_docs_model_constant_matches_expected` | `DOCS_MODEL == "Snowflake/snowflake-arctic-embed-s"` | Records which model is intentionally in use; fails loudly on an unannounced change |
| `test_embedding_dimension_matches_expected` | output dim == 384 | A dimension change invalidates stored SQLite vectors |
| `test_embedding_is_float32` | dtype is `float32` | The cosine search and SQLite vector BLOB format use float32; this pins the embedder output before serialization |
| `test_same_text_produces_identical_vectors` | embedding is deterministic | Non-deterministic embeddings make search results unpredictable across restarts |
| `test_different_texts_produce_different_vectors` | model is not degenerate | All-same-output models pass every other test but return identical scores for every query |
| `test_similar_text_scores_higher_than_unrelated` | semantic ranking order is meaningful | The core guarantee: if this test fails after a model change, the new model doesn't work for the use case |
| `test_round_trip_search_returns_correct_chunk` | full embed → write SQLite → load → search pipeline | Exercises every link end-to-end; catches bugs in the index write or load path that unit tests miss |

### Anchor constants

Two constants at the top of `SemanticEmbeddingRegressionTests` are the single update point for a model upgrade:

```python
_EXPECTED_DOCS_MODEL = "Snowflake/snowflake-arctic-embed-s"
_EXPECTED_EMBEDDING_DIM = 384
```

When these are updated, all 7 tests should pass against the new model before the index is rebuilt.

---

## How to Upgrade the Model

When switching to a new model, follow this checklist in order. Partial upgrades leave incompatible index files on disk — the compatibility check will skip them silently, producing empty search results with no visible error.

### 1. Research the new model

- [ ] Read the model card: confirm output dimension, license, and that it supports offline-safe usage with fastembed
- [ ] Verify it is available: `python3 -c "from fastembed import TextEmbedding; print([m['model'] for m in TextEmbedding.list_supported_models()])"`
- [ ] Note the model name string exactly as fastembed expects it, and the output dimension

### 2. Update code

- [ ] Change `DOCS_MODEL` in `indexer.py` (and `CODE_MODEL` if upgrading code search)
- [ ] Update `_EXPECTED_DOCS_MODEL` in `test_server_tools_retrieval.py` (beside `SemanticEmbeddingRegressionTests`)
- [ ] Update `_EXPECTED_EMBEDDING_DIM` if the dimension changed
- [ ] Update the "Current Model" table in this file

### 3. Rebuild the index

```bash
# Delete old index — must not leave stale files
rm -rf .wavefoundry/index/

# Prewarm model cache and rebuild docs + code + graph
python3 .wavefoundry/framework/scripts/setup_index.py --root .
```

### 4. Verify

```bash
python3 .wavefoundry/framework/scripts/run_tests.py
```

All 7 `SemanticEmbeddingRegressionTests` must pass. If `test_similar_text_scores_higher_than_unrelated` or `test_round_trip_search_returns_correct_chunk` fails, the new model may not be suitable for this use case — investigate before shipping.

Also spot-check manually:

```
wf_validate_docs()                   # docs-lint still passes
docs_search(query="prepare wave") # results look reasonable
code_search(query="def walk_repo") # code results look reasonable
```

### 5. Record the decision

- [ ] Create an ADR in `docs/architecture/decisions/` describing why the new model was chosen
- [ ] Update `Last verified` on this file
