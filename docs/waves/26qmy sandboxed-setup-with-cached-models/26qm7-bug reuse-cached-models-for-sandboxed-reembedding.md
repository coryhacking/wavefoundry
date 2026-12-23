# Update a full-precision index from cached models inside a sandbox

Spec ID: `26qm7-bug reuse-cached-models-for-sandboxed-reembedding`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-22
Wave: 26qmy sandboxed-setup-with-cached-models

## Rationale

An operator reported that after a pull, `wf setup` on Apple Silicon failed at step 4 even with usable cached models. In Claude Code on macOS 25.6, Python 3.11.15 and ONNX Runtime 1.27.0, CoreML tried to save a converted model under the per-user temporary directory. The sandbox denied a separate write there. Setup selected CPU, requested INT8 and refused to change both published `full` layers. The same setup succeeded outside the sandbox. The operator saw the failure on 1.63.0 and 1.66.0. Successful runs with no embedding work do not establish a version regression.

The 1.66.0 control flow distinguishes offline model verification, provider verification and index freshness. `setup_index._measure_embedding_provider` starts another FastEmbed session with bare provider names. `accel_embedder._coreml_cache_dir` serves a separate static graph. A cache hit on the downloaded weights cannot guarantee that this second session can compile.

## Product Intent

A developer who pulls new code or docs into a working project can run the ordinary setup command in a restricted host and search the changed content without downloading models, changing precision or gaining broader permissions. AC-1 proves that outcome. AC-2 through AC-5 establish when that promise is safe. The project must still permit writes to its index and coordination files. This advances Horizon 1 of `VISION.md` by testing the reported execution boundary.

## Requirements

1. Treat valid model files, compatible compiled artifacts and current index layers as separate facts. Keep the existing no-work path and qualified service path. For stale local inputs, verify the actual model offline and reuse valid read-only files. A failed compile must never classify these files as corrupt.
2. For automatic CoreML selection, verify the configuration that will execute the work. Reuse a compiled artifact only for matching model and graph bytes, runtime, shape and provider options. Never point a different graph at a compiled entry just because its model name matches. Preserve isolation, time limits and correctness checks. A provider name alone proves no execution.
3. When compilation needs new files, use a verified writable, process-owned directory for the attempted session. Keep it alive through execution and clean up only owned scratch. Do not follow redirects, write through an error-derived path, prune a shared cache or change sandbox permissions. Handle denial even if the runtime ignores the chosen directory. Bound retries to one alternate compilation attempt per failed probe. Preserve the existing missing-directory retry within that budget.
4. If local CoreML cannot run because its output cannot be written, allow a verified CPU execution in the existing `full` precision class for the affected automatic local model. Require an offline-compatible model, revision and vector profile. Confirm execution before using it. Keep the selection scoped to the operation. Use the same resolved choice in setup preflight, prewarm, the indexer worker, actual embedding, metadata and subsequent compatible queries. Reject a mismatched worker or stale selection before publication.
5. Preserve explicit provider requests, qualified services, declared adapters, ordinary CPU INT8 defaults, existing INT8 layers and deliberate rebuild semantics. Never treat unknown identity as proof of compatibility or relabel INT8 vectors as full. Preserve the implicit-conversion guard. If no compatible path works, report failure to the caller and retain the previous published index. Pass the local cause and outcome to `26qm8-bug explain-coreml-write-failures-during-setup`.

## Scope

In scope are incremental setup, local CoreML probe and execution paths, the matching CPU path and consistency across index consumers. Check docs and code separately, including a shared model. Include reranker preparation only where it could repeat the blocked write or stop this setup. The diagnosis and recovery wording belongs to `26qm8-bug explain-coreml-write-failures-during-setup`.

Exclude a new provider, new CLI switches, global precision changes, model downloads as a repair for compile denial, automatic full rebuilds, Tensorwell installation and unrelated upgrade work.

## Acceptance Criteria

- [x] AC-1: After changing indexed code and docs on a disposable checkout with verified read-only models and a published full index, ordinary `wf setup` completes under denied CoreML system-temp writes with a compatible local path and no service. Fresh queries find the changes. Setup reports ready, unchanged inputs retain their vectors and both layers stay full. File and network observations show no model replacement, download or elevation. Require an Apple Silicon run with real cached models and blocked conversion. Also cover each layer changed alone and distinct models in fixtures.
- [x] AC-2: A matching compiled artifact supports actual verified execution without an unnecessary cold compile. A different revision, graph, runtime or provider option cannot reuse it. A cold run with writable private scratch either verifies CoreML there or follows the tested fallback. The test distinguishes provider registration from executed inference.
- [x] AC-3: With the reported CoreML SaveModel failure (including when no permission code appears) and a compatible full CPU model, the worker embeds the changed inputs on CPU. The worker outcome, recorded class and query results agree. A fresh process can search the updated index. The same fixture fails when the worker silently chooses INT8.
- [x] AC-4: With no compatible executor or a change of executor before publication, setup exits unsuccessfully, leaves the prior vectors and publication metadata intact and never marks stale content current. A redirected scratch location leaves the external target untouched.
- [x] AC-5: Control runs cover a current index, a fresh CPU-only installation, existing INT8, a forced provider, a qualified service, an incompatible model and explicit rebuild. The new fallback cannot override those choices or trigger extra compilation on the current path.

## Tasks

- [x] Reproduce the changed-input failure and distinguish model reads, compilation, execution and index writes.
- [x] Bind provider verification to compatible artifacts and safe scratch with a bounded failure path.
- [x] Carry the verified per-model choice through precision checks, embedding, worker handoff and publication.
- [x] Exercise the public launcher, subsequent queries and failure controls on disposable targets.
- [x] Document the precision-preserving exception and the evidence limits in the architecture references.

## Agent Execution Graph

| Workstream | Owner | Depends On | Notes |
| --- | --- | --- | --- |
| Baseline | QA | — | Capture before and after with the same inputs |
| Local execution | Framework engineer | Baseline | Own probe, cache and precision changes |
| Boundary checks | QA | Local execution | Exercise the worker and actual search |
| Architecture | Technical writer | Local execution | Reconcile documented precision behavior |

## Serialization Points

The framework engineer owns the shared setup and provider files until the execution outcome is stable. Hand them to the diagnostics spec before integrated verification. Reviewers work read-only.

- `.wavefoundry/framework/scripts/setup_index.py`
- `.wavefoundry/framework/scripts/provider_policy.py`
- `.wavefoundry/framework/scripts/accel_embedder.py`
- `.wavefoundry/framework/scripts/indexer.py`
- `.wavefoundry/framework/scripts/inference_provider.py`
- `.wavefoundry/framework/scripts/tests/test_setup_provider_preflight.py`
- `.wavefoundry/framework/scripts/tests/test_setup_index.py`
- `.wavefoundry/framework/scripts/tests/test_accel_embedder.py`
- `.wavefoundry/framework/scripts/tests/test_indexer.py`

## Affected Architecture Docs

- `docs/architecture/embedding-model.md`
- `docs/architecture/chunking-and-indexing-pipeline.md`

Keep the CPU-only default in ADR 1p92d. Record how the exception preserves an existing full index on a GPU-capable machine. Revisit the ADR before expanding that policy.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | This is the reported failure. |
| AC-2 | required | A valid artifact must be usable without unsafe reuse. |
| AC-3 | required | A successful preflight alone cannot establish compatible execution. |
| AC-4 | required | Failure must preserve user data and containment. |
| AC-5 | required | The exception must stay narrow. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-22 | Replayed provider rejection in the setup caller on 1.66.0. | `SetupProviderPreflightTests.run_setup` with no service and the same published full fixture returned 2 before build under CPU INT8. Simulating a compatible CPU class by withholding the fixture's INT8 source reached the build check and returned 0. The fixture stubs inference and publication. |
| 2026-12-22 | Checked compilation paths on a small local ONNX graph. | ONNX Runtime 1.30.0 on Apple Silicon produced correct output with and without a private cache. The configured directory held compiled artifacts. The reported Claude Seatbelt and 1.27.0 combination remains unverified here. |
| 2026-12-22 | Confirmed the baseline controls. | The 25 setup-provider preflight and CoreML temp-directory tests passed before implementation. They include a refusal after generic probe rejection. Keep that negative control. |
| 2026-12-22 | Readback: AC-1 through AC-5 require a real changed-file refresh from cached models. | After a pull, retry a failed local CoreML save privately, then verify compatible CPU full through setup_index.py and indexer.py. Preserve data on mismatch. Gapfill: use the local diff for simultaneous edits, fixtures and mutations beyond indexed revisions. |
| 2026-12-22 | Guard mutation checks in test_setup_provider_preflight. | Removing full-class prediction broke test_save_failure_updates_real_index_offline_and_restores_selection. Removing the verified CPU check broke test_save_failure_refuses_unverified_cpu_and_preserves_retry_options. Removing identity or explicit-provider checks broke test_save_failure_refuses_unknown_identity_and_explicit_override. Removing child byte revalidation broke test_save_failure_rechecks_release_bytes_in_worker. Dropping session verification broke test_save_failure_worker_switch_prevents_publication. Probing only the first model broke test_save_failure_scoped_to_one_of_two_local_models. |
| 2026-12-22 | A worker switch initially left the old generation fenced as building. | The switch control exposed the failure after the model had embedded. Reuse the transactional rollback proof for this pre-publication failure, with no drift retry. Compare vectors, completion, generation and metadata after recovery, allowing only a fresh fence identity and the independently updated scan cache. |
| 2026-12-22 | Native rehearsal on Apple Silicon, macOS 27.3, Python 3.14.8 and ONNX Runtime 1.30.0. | QA intercepted CoreML session construction to inject SaveModel after nested sandbox execution was refused. Public setup changed from exit 2 to 0. Both layers stayed full, five changed vectors matched independent CPU inference and 193 unchanged vectors matched byte for byte. Separate docs-only and code-only changes passed. Fresh processes ranked both edited files first. A current repeat opened no ONNX session. All 42 model cache files retained their hashes. No network request appeared in the harness. This does not reproduce the original Claude Seatbelt or 1.27.0 environment. |
| 2026-12-22 | Cache guard checks. | A matching warm static CoreML run reproduced the 384-dimensional Arctic vector in another process. Bypassing parent checks failed test_a_symlinked_variant_directory_gets_no_writes. Dropping the hard-link check failed test_a_hardlinked_partition_file_is_rejected. Removing private ownership checks failed test_private_cache_never_adopts_or_repairs_shared_key. |
| 2026-12-22 | Repaired the read-only legacy reranker regression before delivery. | Verify the pinned graph in memory before reusing its bytes. Native replay wrote no ONNX graph and built a separate 191 MiB compiled cache once. Warm reruns wrote nothing. Cache checks ran 95 tests with one skip and caught 28 mutations. Both 1.66.0 and the patch encountered signal 11 during isolated native reranking on this host. Retrieval recovered on CPU. |
| 2026-12-22 | Repeated both-layer setup after the cache repair. | With the SaveModel error injected without a permission code, setup exited 0. Three docs and two code vectors matched independent CPU results exactly. The other 193 stayed byte-identical. A current rerun opened no inference sessions and left publication unchanged. |
| 2026-12-23 | Delivery handoff moved here from the plan section. | Implementation and focused checks complete. Keep the real CPU reference and fresh-query checks in delivery review. |
| 2026-12-23 | Delivery repair for 26qmy-session and 26qmy-scratch. | Verify the original CPU session by object identity through publication. Refuse temporary directory redirects and leave no persistent probe cache on a fresh project. Both provider drift and same-provider session swaps rolled back in focused tests. |
| 2026-12-23 | Temporary path and publication recheck. | Both CoreML and a secondary provider rejected redirected temp paths before cold imports. Same-provider replacement rolled back. The final native replay again matched five reference vectors and preserved 193, with no inference on current inputs. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-22 | Prioritize valid caches with changed inputs. | The operator highlighted failure with a valid model cache. A current index skips the failing path. | Repeating only the no-work test misses the defect. |
| 2026-12-22 | Reuse compatible execution first, then verify CPU full for this failure. | Planner default. The caller comparison reached the build only when the class matched. Reject this route for any model whose actual execution or query compatibility cannot be established. | Redirecting compilation alone cannot cover runtimes that ignore the location. A global CPU override can request INT8 and block or change other workloads. |

## Risks

| Risk | Mitigation |
| --- | --- |
| A simulated class match hides a worker that still emits INT8. | Measure actual backend, model identity and output on changed inputs. Never change the registry or mock publication in the end-to-end proof. |
| A host-specific failure escapes portable tests. | Pair deterministic denial with a native Apple Silicon run. Record host, runtime versions and whether Claude Seatbelt was actually exercised. Label any missing native reproduction explicitly. |
| The compiled cache is read-only or the provider requires another temporary write. | Treat cache presence as a candidate. Verify the session and retain the safe CPU or refusal path. |

## Session Handoff

Planning only. Begin implementation after wave readiness. Use the same disposable fixture for both specs.
