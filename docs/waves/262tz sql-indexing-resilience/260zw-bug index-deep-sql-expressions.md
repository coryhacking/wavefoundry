# Index deeply nested SQL without losing references

Spec ID: `260zw-bug index-deep-sql-expressions`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-15
Wave: 262tz sql-indexing-resilience

## Rationale

A downstream database installation reported a RecursionError in `walk_reads` during setup. One small generated file reproduces it here. No duplicate tree or large checkout is necessary. The last logged filename does not identify the failing input.

## Product Intent

Database maintainers can finish indexing deep predicates and trust the resulting read and write relationships. When extraction really fails, the operator can identify the file and retry without mistaking an incomplete graph for current data. This supports Horizon 2 of the roadmap in `VISION.md`.

## Requirements

1. Remove dependence on Python call depth for SQL expression descent in `_sql_analyze_program`. Trace each reachable traversal from file extraction and `sql_statement_references`, including nested statement dispatch. Preserve source order, scope, owner, clause, direction, CTE suppression, recovery and deduplication.
2. Keep the existing parser size and resource limits. Distinguish an unexpected traversal failure from intentional degradation or recoverable syntax errors. For a traversal failure report the repository-relative file, stage and exception category without SQL text.
3. Keep unrelated inputs processable and preserve the last valid published graph on an unresolved failure. Do not cache a failed extraction as a successful empty artifact or mark setup ready. A retry must reconsider the failed input even when its bytes are unchanged. Honor existing serial retry after parallel failure.

## Scope

In scope are the SQL graph traversal, extraction failure propagation, regression tests and operator guidance. The grammar pin belongs to 25doh in 25dol. Exclude broad parser policy changes, recursion-limit increases, source exclusion as a fix, repository federation and indexing throughput tuning.

## Acceptance Criteria

- [x] AC-1: A generated in-limit file with 1,200 chained AND predicates completes through `update_graph_index` and standalone analysis with the expected read edge. The short control agrees and the process recursion limit stays unchanged.
- [x] AC-2: Exact edge, owner and clause comparisons pass for deep nested reads, CTEs, joins, routines, multi-row inserts and unions. Existing malformed and over-limit controls retain their documented outcomes.
- [x] AC-3: A mixed-file setup with a persistent injected traversal fault identifies the correct relative path and stage without exposing statement text. No partial success, false readiness or replacement of prior valid graph data occurs.
- [x] AC-4: Serial and supported parallel extraction agree on graph contents. After interrupting or failing extraction, an unchanged-input retry produces the same graph as a clean run and releases the build lock.

## Tasks

- [x] Capture a failing deep statement and passing controls in the graph suite.
- [x] Replace the depth-sensitive walk and check neighboring dispatch paths against the same fixtures.
- [x] Verify worker error propagation, publication and cache identity. Change the graph builder version only if compatibility evidence warrants it.
- [x] Run setup on an isolated generated corpus, verify retry and update the indexing guide.

## Agent Execution Graph

QA establishes the reference cases. The graph maintainer owns traversal and publication changes. Independent QA compares the resulting edges and setup outcome before delivery review.

## Serialization Points

One maintainer integrates graph and cache changes. Coordinate edits to shared SQL tests with 25doh. Reviewers inspect without editing.

**Review targets (repo-relative paths):**

- `.wavefoundry/framework/scripts/graph_indexer.py`
- `.wavefoundry/framework/scripts/indexer.py`
- `.wavefoundry/framework/scripts/tests/test_graph_indexer.py`
- `.wavefoundry/framework/scripts/tests/test_indexer.py`
- `docs/architecture/chunking-and-indexing-pipeline.md`

## Affected Architecture Docs

Update `docs/architecture/chunking-and-indexing-pipeline.md` with traversal limits, failure evidence and retry behavior.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Replays the reported failure. |
| AC-2 | required | Protects graph accuracy. |
| AC-3 | required | Prevents silent loss. |
| AC-4 | required | Protects incremental retries. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-15 | Reproduced on Python 3.14.8 with tree-sitter-sql 0.3.11 and recursion limit 1,000. | A disposable `deep.sql` used SELECT id FROM items WHERE followed by 1,200 copies of id=1 joined with AND. `update_graph_index` reached `_sql_apply_file_extraction` then failed in `walk_reads`. Eight terms gave one edge. |
| 2026-12-15 | Compared statement shapes through `sql_statement_references`. | The deep AND failed at graph_indexer.py:9690. UNION ALL and multi-row INSERT at 1,200 terms passed. The downstream source file remains unknown. |
| 2026-12-15 | Replaced recursive descent and fixed the graph-only incremental path after the fault probe exposed an incorrect up-to-date result. Existing successful artifacts keep the same semantics and version. | All 77 SQL, graph-only and publication tests passed. The mixed-file setup test failed safely, retained the prior graph and released the lock. Retrying unchanged inputs matched a clean graph. Field data remains untested. |
| 2026-12-15 | Child access exceptions previously became empty subtrees. SQL traversal now propagates these and identifier access faults. | The revised setup test injected an exception from named_children and saw exit 0 before repair. All 77 checks passed after repair, including exit 2 and clean recovery. |
| 2026-12-15 | Completed combined verification after integration repairs. | The shared framework run passed with 14,190 tests across 273 files and 17 skips. The receipt hash begins with `6f06d684c0a0`. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-15 | Use an explicit traversal stack carrying SQL context. | Planner choice. The failing call chain tracks expression depth. Existing iterative `_sql_collect_cte_names` handles the same subtree. Reject any rewrite that changes reference semantics. | A higher recursion limit shifts the crash threshold. Dropping deep branches hides edges. |
| 2026-12-15 | Fail publication when extraction cannot recover. | Planner choice. Existing callers need a trustworthy graph. Verify recovery by comparing a later retry to a clean build. | An unqualified partial result can mislead refactoring. A new partial-readiness protocol needs separate design. |

## Risks

| Risk | Mitigation |
| --- | --- |
| Nested dispatch can reintroduce recursion. | Test alternating expression and statement shapes and inspect all re-entry points. |
| Parser incompatibility can mimic missing graph edges. | Record the grammar version and run ordinary SQL controls first. |

## Session Handoff

Prepare this wave independently of the grammar constraint. Field verification should record success and any failing stage without collecting source text.
