# Fast, reliable project initialization

Owner: Engineering
Status: active
Last verified: 2026-12-15

Record ID: `2633g-arc fast-reliable-project-initialization`

## Outcome

Engineers install Wavefoundry once on their machine and initialize each repository independently. They can start useful work while indexing runs, finish with accurate project guidance and recover from interruptions without guessing which steps succeeded. Large SQL repositories and Windows installations are the first field cases.

This supports [Horizons 2 and 3](../../../VISION.md#roadmap) through reliable discovery and handoff. It applies Horizon 4 by comparing workflows on the same projects. Cross-repository coordination and general embedding optimization are outside this arc.

## Target lifecycle

| Phase | Responsibility | Completion |
| --- | --- | --- |
| 1 — Install on the machine | Install the Wavefoundry runtime and shared dependencies locally outside the project. Verify the tools can run without choosing a repository. | The machine can initialize another project without reinstalling Wavefoundry. |
| 2 — Initialize a project | Select the repository, check machine readiness, configure project access, build its indexes and generate its guidance. Keep evidence, settings, approvals and recovery state scoped to that project. | The project passes the full audit and its required indexes return verified, current results. |

Today the bootstrap combines machine setup with repository work. In the target design, even the first project index build belongs to Phase 2. Existing phase numbers in the delivery records describe the current installer. The next waves can improve project initialization while packaging still uses the current layout. Moving the runtime outside repositories remains a separate migration decision.

## Progress and path

| Increment | Current evidence | Remaining work |
| --- | --- | --- |
| [262tz — SQL indexing resilience](../../waves/262tz%20sql-indexing-resilience/wave.md) | Closed. The [SQL reproduction](../../waves/262tz%20sql-indexing-resilience/260zw-bug%20index-deep-sql-expressions.md#progress-log) now passes at 1,200 predicates and 500 nested subqueries. An injected parser fault preserved the old graph, and retry matched a clean build. | Confirm behavior on a downstream SQL corpus when available. |
| [262u0 — Installation reliability](../../waves/262u0%20installation-reliability/wave.md) | Closed. A [Windows field report](../../waves/262u0%20installation-reliability/260zx-enh%20bound-and-diagnose-install-audits.md#progress-log) describes 1,800 seconds of silence and a 28-second retry. The cause remains unknown. Local tests verified stage reporting, timeout, child cleanup and same-root contention. | Verify restart and cancellation on native Windows. |
| [261bt — Initialization performance](../../waves/261bt%20initialization-performance-baseline/wave.md) | Closed study 262ty. Independent QA checked the [report](../../reports/project-initialization-performance.md) and [notebook](../../reports/initialization-replay.md). | Verify modeled timing on real installations. |
| [262e2 — Phase 2 workflow optimization](../../waves/262e2%20phase-two-workflow-optimization/wave.md) | Reuse current project evidence and preserve authored prompts on first entry and resume. | Closed. Check whether the six versus 33 calls observed in one comparison carry over to other projects. |
| [262iw — Parallel initialization](../../waves/262iw%20parallel-initialization/wave.md) | Initially limited opt-in background indexing to independent reads across restart. The follow-up waves below extend the workflow. | Closed. Independent restart replay passed. Verify live restarts in field trials. |

## Decisions after measurement

1. Carry forward session-local citations and recheck claims. Repeating discovery used 2,529 reads against 513 on the larger replay. Threading did not beat serial reuse reliably.
2. Keep full audits. Six simulated cache hits reduced time but unrelated edits escaped detection twice, including a false completion.
3. Earlier docs access is useful when explicitly chosen. On 500 tables the median docs result came 17.007 seconds earlier while full checks finished 3.145 seconds later. There is no demonstrated overall winner.

## Partial publication and recovery

The [edit control](../../reports/project-initialization-performance.md#untimed-controls-and-decision-boundary) changed a billing document during detached code indexing. A new reader reported no stale paths and served the old settlement window. A subsequent CPU-pinned setup recovered the new text. The code build advanced the shared inventory while the docs layer retained its previous digest.

[262iy — Partial index freshness](../../waves/262iy%20partial-index-freshness/wave.md) is closed. In the offline replay the old text remained searchable, but explicit health identified the document and withheld readiness. An incremental update returned the revised text and restored readiness. Use explicit health to verify retained optional paths when digest evidence is missing.

## Project initialization deliveries

The following three waves passed independent delivery review and are closed. The implementation changes the fresh install workflow. The machine-level migration remains future work.

1. [265la — Background indexing by default](../../waves/265la%20background-first-initialization/wave.md). Start code indexing in the background during project initialization as soon as its inputs are ready. Keep a foreground override. Preserve pending work across restart, avoid duplicate builds and verify each required layer before relying on it. Fresh ZIP preview binds the choice to approval. Plain setup remains synchronous.
2. [265lc — Dependency-driven Phase 2](../../waves/265lc%20dependency-driven-initialization/wave.md). Start independent discovery, documentation inventory and operator decisions while indexing runs. Share verified evidence across concurrent drafts of role guidance, prompts, architecture and project posture. Wait only where a task needs an unfinished input. One coordinator rechecks sources, reconciles drafts, owns writes and approvals, records progress and refreshes affected indexes before final verification. Preserve a serial fallback and test resume after interruption.
3. [265le — Concurrent initialization validation](../../waves/265le%20concurrent-initialization-validation/wave.md). The [pilot](../../reports/concurrent-initialization.md) compared three schedules using real agents for two short drafts on disposable local fixtures. All nine runs finished. A separate mid-build edit control recovered after one incremental update. The trial clock stopped at verified indexes and both drafts, before publication and final audit.

## Success evidence

Measure machine installation separately from each project initialization. Record completion and recovery rates with attempt counts, time to first correct search, time blocked on indexing, time to final audit, time to all required indexes ready, and agent calls and tokens where available. Separate cold and warm runs. Count operator waits and retries explicitly. Once machine installation is available, initialize a second repository on the same machine and verify that the first project's state stays isolated.

Prefer a workflow that shortens median time beyond baseline variation without delaying the point when both the audit and indexes are complete. Reject any variant that loses expected SQL edges, introduces unsupported project claims, overwrites custom content, misses blocking findings or resumes at the wrong step. Report extra agent cost and inconclusive comparisons. At arc close, compare delivered behavior with these measures and document remaining field gaps.

## Advisory closure review

On 2026-12-15 the independent reviewer and coordinator both recommended **extend for one field-validation wave**. After that review the operator authorized closure of the seven remaining deliveries. All nine waves are closed. The arc stays active for field validation.

| Dimension | Assessment |
| --- | --- |
| Outcome | Earlier useful search and local recovery are demonstrated. Faster, accurate initialization through final audit remains unproven. |
| Effectiveness | Recalculation of all nine pilot rows puts median first documentation at 10.152 seconds with concurrent work versus 30.447 in foreground. The pilot endpoint improved by 3.258 seconds, within the 11.085-second foreground range. In all six background runs indexing finished last. The pilot cannot attribute an overall gain to concurrent drafting. |
| Integration | Fresh ZIP approval binds the indexing choice. After restart one coordinator verifies inputs, publishes in order and audits each row. Old results can remain searchable, so explicit health and a source check matter. Plain setup still runs synchronously. |
| Completeness | The SQL and audit controls passed locally. The original Windows stall remains unexplained. Native restart and cancellation, downstream SQL relationships and recovery through final audit still need field evidence. |
| Sustainability | Shared evidence and a serial fallback limit repeated work. Five of nine architecture drafts needed a formatting correction. Reconciliation effort and token cost remain unknown. |

## Next step

Run the [matched field protocol](../../reports/concurrent-initialization-replay.md#decision-before-timing) on authorized project copies through both terminal audit and verified indexes. Include cold and warm trials, Windows restart and cancellation, a representative downstream SQL corpus, concurrent edits, authored guidance and interrupted resume. Report attempts, failures, waits, retries and cost. Compare concurrent drafting with background serial work separately.

Retain a speed claim only if median savings exceed baseline variation without delaying full readiness or losing quality or recovery. If the result is inconclusive, decide explicitly whether earlier documentation alone justifies the default. Revise or revert on a regression. Record the decision and outstanding wave dispositions before closure. Keep machine-wide installation and second-project isolation in the proposed successor arc.
