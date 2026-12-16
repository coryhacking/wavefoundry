# Concurrent initialization pilot

Owner: Engineering
Status: active
Last verified: 2026-12-15

Keep background indexing available by default for new projects with a foreground override. It gave agents earlier access to useful documentation. The pilot does not establish a faster full installation. Continue measuring real projects before treating the policy as a performance win.

## Measured results

All nine local trials completed without retry. A used foreground indexing and serial drafting. B started code indexing in the background and drafted serially. C used background indexing and two simultaneous drafting agents. The [protocol and replay](concurrent-initialization-replay.md) specify the order, quality controls and decision rule. Times below are median elapsed seconds from index setup except for the drafting and wait durations. The endpoint is the later of receipt of both drafts and index verification.

| Arm | Docs | Code | Index check | Draft duration | Wait after drafts | Endpoint |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 30.447 | 31.182 | 31.489 | 5.961 | 0.000 | 36.680 |
| B | 10.773 | 35.875 | 36.167 | 6.204 | 18.856 | 36.167 |
| C | 10.152 | 33.124 | 33.422 | 3.157 | 19.867 | 33.422 |

Arm C reached the endpoint 3.258 seconds earlier than A at the median. The A range was 11.085 seconds (34.887 to 45.972). The difference falls below the predeclared threshold. The slow serial responses in trial 8 remain in the comparison. Code became available later in both background arms. In every B and C trial the index check determined completion. C returned drafts sooner than B, but differences in indexing time alone explain their endpoint difference. These measurements cannot attribute faster completion to concurrent drafting.

## Observations in execution order

All entries are seconds relative to index setup except the last three durations or endpoints. Return is the foreground process exit. Build is observed completion. D1 and D2 cover dispatch through response for architecture and policy respectively. Draft spans both requests. Wait measures elapsed time from both drafts to verified indexes, floored at zero. Values are rounded independently.

| Trial | Return | Build | Docs | Code | Check | D1 start | D1 end | D2 start | D2 end | Draft | Wait | Endpoint |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1A | 29.602 | 29.602 | 30.777 | 31.508 | 31.808 | 30.993 | 34.249 | 34.306 | 36.680 | 5.687 | 0.000 | 36.680 |
| 2B | 10.396 | 39.932 | 11.902 | 40.617 | 40.912 | 12.104 | 15.175 | 15.422 | 18.654 | 6.549 | 22.258 | 40.912 |
| 3C | 9.258 | 32.595 | 10.461 | 33.285 | 33.592 | 10.568 | 13.720 | 10.568 | 13.725 | 3.157 | 19.867 | 33.592 |
| 4B | 9.185 | 33.430 | 10.436 | 34.119 | 34.432 | 10.746 | 13.383 | 13.453 | 16.553 | 5.807 | 17.879 | 34.432 |
| 5C | 8.947 | 32.433 | 10.152 | 33.124 | 33.422 | 10.252 | 13.103 | 10.252 | 13.105 | 2.852 | 20.317 | 33.422 |
| 6A | 27.572 | 27.572 | 28.758 | 29.481 | 29.775 | 28.926 | 32.330 | 32.384 | 34.887 | 5.961 | 0.000 | 34.887 |
| 7C | 8.742 | 32.106 | 9.978 | 32.801 | 33.105 | 10.334 | 15.111 | 10.334 | 15.105 | 4.778 | 17.994 | 33.105 |
| 8A | 29.294 | 29.294 | 30.447 | 31.182 | 31.489 | 30.615 | 39.005 | 39.058 | 45.972 | 15.357 | 0.000 | 45.972 |
| 9B | 9.537 | 35.188 | 10.773 | 35.875 | 36.167 | 11.107 | 14.265 | 14.338 | 17.311 | 6.204 | 18.856 | 36.167 |

## Quality and recovery

The pilot used warm offline CPU inference on macOS with clean targets and no operator waits. Each target had a copy of the fresh installer source, its architecture guidance, a billing example and 500 generated SQL tables. All nine runs returned the expected billing passage and code snippet and reported current index health with 1,052 graph nodes and 640 edges. Matching counts alone cannot prove individual edges.

All 18 agent calls returned the requested facts and citations. Five of nine architecture drafts (2B, 3C, 7C, 8A and 9B) used two sentences despite a one-sentence instruction. The other four joined the same two clauses with a semicolon. The coordinator would need to reconcile formatting before publication. No token counts were available. Inputs were supplied excerpts. The trials omit broad discovery, approval delays, real host restart, full project authoring, publication, reconciliation and final audit. This sample cannot estimate the cost of long agent tasks.

In one separate eight-table edit control, a document changed after docs publication while code was still building. Search returned seventeen days. Explicit health named the document and withheld readiness. One incremental retry restored twenty days and current health. All 16 focused checks passed across `test_install_resume_integration`, the fresh launch interruption test and `PartialPublicationHealthTests`. These exercise contention, stale logs, recovery and publication separately from the timing trials.

## Decision and remaining evidence

The speed comparison is inconclusive. Retain the fresh-project choice for earlier input access, preserve serial fallback and repeat matched installations through terminal audit on authorized projects. Revert or narrow concurrent behavior on a quality or recovery regression. Native Windows restart and cancellation, downstream SQL, genuinely cold installs and machine-level reuse across projects remain field work. See [arc 2633g](../arcs/2633g%20fast-reliable-project-initialization/arc.md).
