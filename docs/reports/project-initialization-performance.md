# Project initialization performance

Owner: Engineering
Status: active
Last verified: 2026-12-15

**Share verified evidence first. Keep the foreground default.** The larger fixture returned a useful document 17 seconds earlier in background mode but verified the whole index 3.145 seconds later. One document edited during the build was served stale despite a clean stale-path list. There is no demonstrated end-to-end winner.

## Decision for the next two waves

1. Remove repeat discovery. Carry forward cited facts from 2.3, confirm actual renderer output before 2.5 and reconcile existing prompts on first entry to 2.9 as carefully as on resume. Stop reusing claims when inputs change. Reverse if a fresh-context comparison loses accuracy or does more work.
2. Avoid waiting for every embedding before reading available docs **only** when the operator has chosen that tradeoff. Use the window for restart, approval and read-only checks. Stop before indexed writes or a dependency on unfinished work. Verify the served answer against source. Reconsider wider overlap only after fixing the stale edit and seeing earlier combined completion outside normal variation.
3. Avoid duplicate validation only if future invalidation matches every full audit decision. Reject row-based reuse now. It missed a new unrelated blocker twice. A narrower optimization to investigate is reducing full lint startup cost without changing its inputs or decisions.

These are ranked by safe next action. In absolute measured tool time, the large-project index wait exceeded the 10.279 s of audit work, which exceeded the millisecond-scale discovery replay. Threading added coordination without a reliable improvement. Real project reading and writing by agents could change that order.

## Reconstructed timeline

Each row below joins three measured components by fixture size and trial number. This is a scheduling model, **not a timed interactive installation**. Indexing used SQL tables, drafting used selects and the audit replay used one separate docs tree. Compare one change at a time. D is foreground and B is background code. R repeats discovery, I shares evidence, C uses threads and IC combines sharing and threads. Seconds show median (minimum–maximum). Check verifies docs, code and graph after both searches. Final means the modeled final audit and total time to both conditions, since this schedule waits for Check before 2.3.

| SQL | Mode | First correct docs | First correct code | Check | Final |
| ---: | --- | ---: | ---: | ---: | ---: |
| 8 | D / R | 6.593 (6.522–9.953) | 6.983 (6.877–10.299) | 7.213 (7.099–10.521) | 17.338 (17.267–20.698) |
| 8 | D / I | 6.593 (6.522–9.953) | 6.983 (6.877–10.299) | 7.213 (7.099–10.521) | 17.337 (17.267–20.697) |
| 8 | D / C | 6.593 (6.522–9.953) | 6.983 (6.877–10.299) | 7.213 (7.099–10.521) | 17.339 (17.268–20.699) |
| 8 | D / IC | 6.593 (6.522–9.953) | 6.983 (6.877–10.299) | 7.213 (7.099–10.521) | 17.338 (17.267–20.698) |
| 8 | B / R | 6.233 (6.211–6.416) | 9.424 (9.384–9.594) | 9.649 (9.609–9.818) | 18.482 (18.442–18.651) |
| 500 | D / R | 24.374 (24.165–24.732) | 25.057 (24.824–25.405) | 25.337 (25.086–25.673) | 35.192 (34.980–35.551) |
| 500 | D / I | 24.374 (24.165–24.732) | 25.057 (24.824–25.405) | 25.337 (25.086–25.673) | 35.149 (34.935–35.503) |
| 500 | D / C | 24.374 (24.165–24.732) | 25.057 (24.824–25.405) | 25.337 (25.086–25.673) | 35.193 (34.983–35.550) |
| 500 | D / IC | 24.374 (24.165–24.732) | 25.057 (24.824–25.405) | 25.337 (25.086–25.673) | 35.148 (34.939–35.506) |
| 500 | B / R | 7.367 (7.280–7.528) | 28.212 (28.146–28.594) | 28.482 (28.406–28.863) | 37.385 (37.312–37.770) |

Start at the index portion of 1.1. A fresh reader process after foreground return stands in for restart. Its launch and first query are included in Docs. The three separate phase-one checks took 0.4658, 0.4634 and 0.4447 s. Add the median to post-row audits at 2.1, 2.1.5 and 2.2 for 1.9119 s of early checks. Compute `max(Check, Docs + 1.9119) + 8.8305 + draft wall seconds`. The last 18 row audits account for 8.8305 s. Use batch wall time for concurrent drafts. This optimistic calculation allows independent checks to overlap the search worker, excludes edit contention and counts no setup time twice. Adding an extra operator wait would extend the early branch, potentially hiding more indexing.

No timed run retried. Dependencies and local model caches were warm, project indexes cold. No cold download, warm project rebuild, native Windows sample, 73,800-input corpus or field trace. The same host and checkout plus working changes served all arms, with shared OS caches and uncontrolled load. No model revision or host-load equivalence beyond the shared local caches is established. Operator answers were fixed. Interpreter provisioning, 1.2 verification, a real host restart, approvals, complete seed authoring, the separate baseline-request call at 2.4.4, scanner work and manual waits have no measurements and contribute no modeled time. Automated replays used zero model calls for drafting, separate from the live comparison below. No install-wide token, retry or operator-time estimate is available.

## What can overlap

The [Phase 1 seed](../../.wavefoundry/framework/seeds/011-install-wavefoundry-phase-1.prompt.md), [Phase 2 seed](../../.wavefoundry/framework/seeds/012-install-wavefoundry-phase-2.prompt.md) and [live log template](../../.wavefoundry/framework/install/install-log.template.md) define this order. The coordinator verifies each artifact and owns the only log writer. Every Phase 2 advance retains its audit. A return of pending work is different from a passing final audit.

| Row | Input and critical dependency | Coordinator action |
| --- | --- | --- |
| 1.1 | Interpreter, storage, dependencies and smoke test | Run setup. Foreground graph failure stops here. Respect synchronous migration. |
| 1.2 | Setup output | Verify policy and defaults on disk. |
| 1.3 | Host registration | Ask for full restart. Wait for a new host session. |
| 2.1 | Current docs inventory and attached server | Audit Phase 1 and resolve blockers. |
| 2.1.5 | Guarded paths and host | Obtain approval when required. Record who closes each gate. |
| 2.2 | Legacy corpus on disk | Capture baseline or mark inapplicable. |
| 2.3 | Current source, project choices and verified retrieval | Produce profile and evidence. Reconcile existing docs at 2.3a before writing. |
| 2.4 | Profile and collision decisions | Create missing docs structure. |
| 2.4.1 | Shipped log reference | Provision log format. |
| 2.4.2 | Shipped findings reference | Provision scan format. |
| 2.4.3 | Project history and decisions | Set scan policy. |
| 2.4.4 | Current policy and full scan | Record the baseline supplied by audit. |
| 2.5 | Verified profile, enabled roles and authoritative role seeds | Reconcile shared entry files and role docs. |
| 2.6 | Profile, actual boundaries and latest role decisions | Publish architecture hub and contracts. |
| 2.7 | Verified architecture and applicability | Publish posture and quality docs. |
| 2.8 | Current entry files and host configuration | Wire gates and hooks. |
| 2.9 | Roles, catalog, conditions, existing prompts and manifest | Reconcile prompt files and owned regions, sync and audit. |
| 2.10 | Current paths and wave policy | Bootstrap wave artifacts. |
| 2.11 | Verified profile and roles | Synthesize personas. |
| 2.13 | Current targets and configuration | Register drift expectations. |
| 2.13.5 | Verified docs and generated prompt | Refresh eligible TechDocs. |
| 2.13.7 | Ownership from 2.1.5 | Verify closure with owners. |
| 2.14 | Closed gates | Confirm bootstrap removal and next step. |
| 2.15 | Verified log and exceptions | Summarize, mark, run final audit and separately check all required indexes. |

The first semantic code dependency in this experiment is a representative source lookup at 2.3. Seed 030 requires grounded evidence without mandating a specific search. Wait earlier if an earlier task requires the missing layer. File inventory, approval and legacy checks need no semantic code results. Only speculative reads for 2.5–2.7 can share a snapshot after 2.4.4. Resolve conflicting evidence and invalidate dependent drafts after changes before serial publication. Never let a worker edit a shared file, change gates or decide audit status.

## Reusing evidence saved reads

On macOS arm64 with Python 3.14.8, each arm received a new temporary tree with warm file reads, one real Python definition, SQL selects and the same operator prompt. The renderer filled 11 missing prompts and zero on repeat. The timer excludes fixture creation. Five miniature outputs stand in for the profile, role, architecture, posture and prompt manifest. Compare the first two rows within each size for inventory reuse, the first and third for threading. The fourth tests whether threading adds value after reuse. Each cell gives median wall milliseconds with the observed range over three trials. Reverse the order in trial two.

| Discovery and drafting | 8 SQL files | 500 SQL files |
| --- | ---: | ---: |
| Repeated, serial | 2.946 (2.896–2.983) | 75.433 (72.523–76.607) |
| Shared, serial | 1.838 (1.682–2.215) | 28.481 (27.657–32.577) |
| Repeated, three threads | 3.712 (3.448–3.893) | 76.036 (75.270–76.385) |
| Shared, three threads | 2.240 (2.197–2.283) | 31.256 (31.190–31.987) |

The 500-file first serial run spent 16.810 ms at 2.3, 17.869 at 2.5, 14.098 at 2.6, 13.426 at 2.7 and 14.379 at 2.9. Repeated discovery read 2,529 files counting repeats. Sharing read 513. The smaller case went from 69 to 21. Counts exclude directory and metadata checks, setup and assertion reads. The simulation intentionally repeats source discovery four times and the prompt inventory once. It does not establish that every installer does so.

All 24 runs matched output bytes within size. The controls rejected a fabricated `InvoiceService`, a renamed `src/billing.py:1` definition of `invoice_total`, the old snapshot after editing and a replaced operator prompt. File stamps here detect ordinary changes. They cannot guarantee currency across all filesystems, hidden edits or restarts. Recheck material claims against current sources and discard uncertain evidence.

### One live agent comparison

Two independent read-only tasks started together on this checkout. Each drafted one sentence apiece for tester, architecture and quality guidance about audit timeout handling. One rediscovered the answer per sentence and reported 36 retrieval calls. The other shared citations twice and reported 11. Wall time from dispatch to observed completion was about 116 and 87 seconds respectively, including orientation and tool waits. The first estimated 135,841 returned tokens. Neither reported actual model consumption. Different contexts, host scheduling and concurrent probes prevent attributing this time difference to reuse.

Both grounded the key behavior correctly. [The handler](../../.wavefoundry/framework/scripts/wf_server/upgrade_handlers.py#L218) calls validation, [the worker](../../.wavefoundry/framework/scripts/wf_server/server_impl.py#L5516) leaves timeout enforcement to [the supervisor](../../.wavefoundry/framework/scripts/install_audit.py#L203). Repeating this comparison requires fresh contexts and the same checkout and prompt, changing only whether to share source evidence.

## Audit replay

**Reject reuse based on the current row alone.** An unrelated broken link in `docs/references/project-context-memory.md` escaped twice. Reuse advanced to 2.1.5 and even returned complete in a deliberate stale final check. Forced full validation blocked on the same final bytes. Keep full checks at every step until invalidation can detect outside changes.

Both paths deferred five expected omissions initially, rejected conflicting scan records at 2.4.4 and resumed at 2.5 after repair. The star marks the open framework gate reminder. The probe separately confirmed all fixture gates closed at 2.13.7. Resume rereads the saved log after repair in the same process.

### Paired observations

Each number is wall time inside `wf_audit_install_response`. Full runs first with real subprocess lint. Fresh repeats it independently. Reuse returns the previous variant lint dictionary in memory and reruns all other checks. The probe compares entire data payloads except for the two deliberate divergences. Equals means agreement. Numbers identify the next row. Totals exclude entry and named controls.

Across 21 normal rows full audits took **10.279 s** (10.198 s lint). Six simulated hits reduced the total to **7.393 s** (7.366 s lint), 28.1% lower. All 21 normal decisions agreed. The two missed blockers rule out adopting this shortcut.

| After | Full ms | Variant ms | Lint | Pending | Full decision | Variant |
|---|---:|---:|---|---:|---|---|
| entry | 483.5 | 478.3 | fresh | 5 | 2.1 | = |
| 2.1 | 480.5 | 0.5 | reuse | 5 | 2.1.5 | = |
| unrelated | 477.6 | 0.5 | reuse | 5 | lint_errors | 2.1.5 |
| resume | 476.1 | 475.6 | fresh | 5 | 2.1.5 | = |
| 2.1.5 | 482.8 | 0.5 | reuse | 5 | 2.2 | = |
| 2.2 | 485.2 | 0.5 | reuse | 5 | 2.3 | = |
| 2.3 | 480.3 | 476.5 | fresh | 5 | 2.4 | = |
| 2.4 | 483.9 | 480.4 | fresh | 4 | 2.4.1 | = |
| 2.4.1 | 490.7 | 491.2 | fresh | 4 | 2.4.2 | = |
| 2.4.2 | 480.3 | 513.2 | fresh | 4 | 2.4.3 | = |
| 2.4.3 | 509.5 | 470.9 | fresh | 4 | 2.4.4 | = |
| 2.4.4 | 465.9 | 1.2 | reuse | 4 | 2.5 | = |
| conflict | 466.5 | 1.5 | reuse | 4 | install_prerequisite/2.4.4 | = |
| restored | 469.7 | 484.6 | fresh | 4 | 2.5 | = |
| 2.5 | 480.5 | 475.3 | fresh | 4 | 2.6 | = |
| 2.6 | 466.1 | 480.7 | fresh | 4 | 2.7 | = |
| 2.7 | 487.4 | 471.9 | fresh | 4 | 2.8 | = |
| 2.8 | 472.4 | 472.9 | fresh | 4 | 2.9 | = |
| 2.9 | 482.5 | 485.8 | fresh | 2 | 2.10 | = |
| 2.10 | 510.7 | 519.5 | fresh | 1 | 2.11 | = |
| 2.11 | 506.2 | 516.2 | fresh | 0 | 2.13 | = |
| 2.13 | 512.8 | 527.9 | fresh | 0 | 2.13.5 | = |
| 2.13.5 | 506.6 | 487.8 | fresh | 0 | 2.13.7* | = |
| 2.13.7 | 489.4 | 1.3 | reuse | 0 | 2.14 | = |
| 2.14 | 489.3 | 1.3 | reuse | 0 | 2.15 | = |
| late | 498.2 | 1.7 | reuse | 0 | lint_errors | complete |
| forced | 511.5 | 518.9 | fresh | 0 | lint_errors | = |
| 2.15 | 516.2 | 518.1 | fresh | 0 | complete | = |

### Reproduce the audit replay

Run `~/.wavefoundry/venv/bin/python3 -B .wavefoundry/work/261bt/auditprobe.py` from the repository root. Measured on Python 3.14.8, checkout 8e44f472. One sequential paired trace with shared warm filesystem caches and no cache lookup verification cost. This measures audit latency only. It excludes install work, MCP transport, indexing and agent time.

The temporary root copies scripts and selected project docs, disables inline Markdown links in copies and uses sample artifacts, a minimal policy and synthetic saved scan evidence. Phase 1 starts checked, legacy capture is skipped and workflow config is preloaded. Row markers simulate work. Fresh lint follows artifact writes, 2.13, resume and final acceptance. The late control deliberately overrides that final refresh before testing it. No scanner run, live gate operation or SQL-scale extrapolation.

## Index measurements

Keep foreground setup as the default. With 500 SQL files, background mode delivered useful docs 17.007 s earlier but code 3.155 s later and fully checked results 3.145 s later (differences of medians). At 8 files the docs gain was 0.360 s, within default variation. Build completion was later in every background pair. A separate edit control returned old text despite an empty stale-path list.

| SQL | Mode | Median return | Median build (range) | Median docs | Median code | Median check (range) |
|---:|:---|---:|---:|---:|---:|---:|
|8|D|5.209|5.209 (5.162–8.561)|6.593|6.983|7.213 (7.099–10.521)|
|8|B|4.831|9.074 (9.024–9.232)|6.233|9.424|9.649 (9.609–9.818)|
|500|D|23.039|23.039 (22.858–23.368)|24.374|25.057|25.337 (25.086–25.673)|
|500|B|5.970|27.525 (27.488–27.919)|7.367|28.212|28.482 (28.406–28.863)|

Three pairs per size leave order and OS cache effects unresolved. The first small default run was slower than both repeats. Keep it in the sample. No end-to-end install saving is established.

### Reproduce the index runs

From repository root on macOS arm64, checkout `8e44f472`, framework `1.59.0+q7yp`, with the existing warm tool venv and local models, run sequentially.

```sh
~/.wavefoundry/venv/bin/python3 -B .wavefoundry/work/261bt/indexprobe.py
~/.wavefoundry/venv/bin/python3 -B .wavefoundry/work/261bt/indexprobe.py --controls
```

The probe clones the warm environment and caches into a temporary home using macOS copy-on-write. Hugging Face, Transformers and uv run offline with pip indexes disabled. Each fresh target contains current setup scripts, version and model manifest, a two-prefix workflow config, one billing document, Python `invoice_total` and N distinct SQL table definitions. No framework seeds, historical index, migrations, downloads, live MCP restart, agent drafting or install audits. This measures setup and a fresh local query process only. Agent calls in the benchmark are zero. Token cost and final audit time are unavailable.

### Raw elapsed seconds

Each pair uses identical content. Rows follow execution order. D runs `python3 -B .wavefoundry/framework/scripts/setup_index.py --root ROOT` in the target. B adds `--background-code`. Each time starts just before setup, excluding fixture creation. Return measures foreground exit. Build measures successful exit for D or observation of the detached setup completion message for B (50 ms polling). Docs and Code mark the first verified query responses in that order. Check includes both queries and the final freshness and graph checks. These cumulative times overlap. Build is a completion proxy validated by Check, not the earliest instant a reader could see the data.

| SQL | Pair | Mode | Return | Build | Docs | Code | Check |
|---:|---:|:---|---:|---:|---:|---:|---:|
|8|1|D|8.561|8.561|9.953|10.299|10.521|
|8|1|B|4.831|9.024|6.211|9.384|9.609|
|8|2|B|4.988|9.232|6.416|9.594|9.818|
|8|2|D|5.162|5.162|6.522|6.877|7.099|
|8|3|D|5.209|5.209|6.593|6.983|7.213|
|8|3|B|4.814|9.074|6.233|9.424|9.649|
|500|1|D|23.368|23.368|24.732|25.405|25.673|
|500|1|B|6.101|27.919|7.528|28.594|28.863|
|500|2|B|5.904|27.525|7.280|28.212|28.482|
|500|2|D|22.858|22.858|24.165|24.824|25.086|
|500|3|D|23.039|23.039|24.374|25.057|25.337|
|500|3|B|5.970|27.488|7.367|28.146|28.406|

### Evidence and limits

All 12 runs passed. After foreground exit the fresh reader called `docs_search_response` for “cobalt invoice settlement window” and found “seventeen” in billing.md (semantic). After both the docs response and build completion it called `code_search_response` for `invoice_total` and found `sum(amounts)` in billing.py (hybrid). Both required a top-three hit with no fallback reason. Code times reflect the first scheduled query, not continuous polling. The pilot correctly found the function but initially rejected hybrid mode. It is excluded. CoreML reranker probes failed to create a working directory and used CPU. Real embeddings ran throughout.

The final WaveIndex file-hash comparison was current with a complete epoch, docs and code vectors. The graph snapshot held 23 nodes and 16 edges for 11 tracked files, or 1,007 nodes and 508 edges for 503 files. Generations were 2 for D and 4 for B. The reader has a 230 s alarm, setup a 150 s timeout and background completion a 180 s deadline from launch.

### Untimed controls and decision boundary

**Edit hazard.** In a separate 8-file background run, foreground return exposed docs and a 23-node graph with code absent. Before detached setup completed, the probe replaced “seventeen” with “twenty” in docs/billing.md. After completion a newly loaded reader reported `stale_paths=[]` yet returned “seventeen”. Treat that as a failed freshness check. Default retry refused implicit int8 → full conversion on this host. Retrying with `WAVEFOUNDRY_EMBED_PROVIDER=cpu` succeeded, reported current and served “twenty”. No full rebuild was needed. The control checks the detached interval, without fixing the precise internal edit phase. Recheck edited sources against served text before relying on them.

**Failure, restart and contention.** Six selected tests passed in 5.841 s in the copied scripts tree. The exact unittest filters are in `controls()`. The SQL fault test preserved the prior graph and matched a clean build on retry. A simulated interrupted epoch remained unready across module reload and an unchanged retry restored publication. The cross-layer test retained stale docs during a code-only update with a simultaneous code change. That fixture differs from the live docs-only edit above. A second builder was refused while the first held the lock, and a monitor deferred behind another process then resumed. These are regression controls, including simulated faults and mocked embeddings, separate from the timed runs.

**Overlap boundary.** Preserve Phase 1 audit, restart and gate order. Seed 012 steps 2.1–2.2 allow operator decisions and read-only legacy inventory from local files. For 2.3 (seed 030), docs inventory and manifest inspection can proceed on verified inputs. The probe first needs semantic code at the 2.3 evidence lookup for invoice_total. That is a fixture choice, not a mandatory named query in seed 030. Wait for verified code before using it. Serialize writes, revalidate after edits and retain every required audit. No migration or operator time was hidden in the measured overlap.

See the [replay notebook](initialization-replay.md) for the disposable scripts and per-trial draft measurements.
