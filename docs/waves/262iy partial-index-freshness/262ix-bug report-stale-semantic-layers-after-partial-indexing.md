# Report stale search results after partial index publication

Spec ID: `262ix-bug report-stale-semantic-layers-after-partial-indexing`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-15
Wave: 262iy partial-index-freshness

## Rationale

After a docs build, an edit to docs/guide.md and a code-only build, a new WaveIndex reported no stale paths while project_layer_freshness reported docs behind. The inverse and a simultaneous code edit reproduced the disagreement. An ordinary all-layer retry cleared it. The broad file inventory can advance beyond the hashes actually embedded by a skipped layer. See the [initialization study](../../reports/project-initialization-performance.md).

## Product Intent

Operators can rely on explicit index health to withhold readiness when the installed search layer still serves old content, and recover with an incremental update. AC-3 and AC-4 together test the outcome.

## Requirements

1. Compare current eligible inputs with published semantic evidence as well as the broad build snapshot. Preserve the layer owner and its last processed hash across partial publication.
2. Report affected paths once with consistent counts and readiness. Account for dual-output sources and unprocessed additions. Preserve the established treatment of inaccessible paths, generated exclusions, missing indexes and legacy metadata.
3. Test fresh and reloaded readers at deterministic publication boundaries, including retry. Keep the existing search diagnostic and explicit health consistent for the reproduced cases.

## Scope

Limit changes to index freshness comparison, explicit health, focused tests and the related documentation. Do not change the stored broad inventory to stand in for unbuilt layers. Preserve setup defaults, the storage format and the MCP response shape. No automatic rebuild, parallel writes or query-time repository walks.

## Acceptance Criteria

- [x] AC-1: A reproducible docs-first build, edit and code-only publication leaves the edited path stale in explicit health. A fresh reader cannot report current or semantic readiness for the old text. Include a concurrent code edit control.
- [x] AC-2: Reverse order and newly eligible paths cannot hide drift. Deduplicate broad and layer mismatches. An unchanged split publication passes and missing or unreadable evidence cannot silently certify an affected published layer.
- [x] AC-3: A normal incremental retry with no further edit serves the new content and clears staleness. Exercise the public health response and actual stored text, and contrast the old failing behavior.
- [x] AC-4: Check legacy and missing layers, unreadable paths and generated exclusions. Avoid a second corpus walk or any new work on the search hot path. Document recovery and rerun focused and framework tests.

## Tasks

- [x] Reproduce split publication and stale text with a deterministic fixture.
- [x] Correct the explicit freshness comparison and verify symmetric cases and retry.
- [x] Document the health contract and recovery, then verify regression and framework checks.

## Agent Execution Graph

1. QA establishes the failing control against the current reader.
2. The maintainer implements the change after the control. The coordinator then checks against the baseline and integrates results.
3. Independent reviewers read the evidence and compare failure cases with the original workflow.

## Serialization Points

Test maintainer owns regression fixtures. Framework maintainer owns health and shared freshness code under the framework edit gate. Technical writer owns contract and pipeline prose. The coordinator alone updates wave records. Reviewers are read-only.

**Review targets (repo-relative paths):**

- `.wavefoundry/framework/scripts/indexer.py`
- `.wavefoundry/framework/scripts/wf_server/server_impl.py`
- `.wavefoundry/framework/scripts/wf_server/index_handlers.py`
- `.wavefoundry/framework/scripts/tests/test_indexer.py`
- `.wavefoundry/framework/scripts/tests/test_server_tools_retrieval.py`
- `docs/architecture/contracts/mcp-tool-surface.md`
- `docs/architecture/chunking-and-indexing-pipeline.md`

## Affected Architecture Docs

Update the index health section of docs/architecture/contracts/mcp-tool-surface.md and the pipeline description in docs/architecture/chunking-and-indexing-pipeline.md.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Defines the positive path. |
| AC-2 | required | Protects existing work. |
| AC-3 | required | Checks observed behavior. |
| AC-4 | required | Tests a failure and the decision boundary. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-15 | Reproduced with temporary repositories. | After a docs build, an edit to docs/guide.md and a code-only build, a new WaveIndex reported no stale paths while project_layer_freshness reported docs behind. The inverse and a simultaneous code edit reproduced the disagreement. An ordinary all-layer retry cleared it. The broad file inventory can advance beyond the hashes actually embedded by a skipped layer. |
| 2026-12-15 | Implementation evidence | The offline CPU replay flagged docs/billing.md as stale and withheld semantic readiness while search returned seventeen days. An incremental update restored twenty days and current health. All 83 focused tests passed, including shared-reader movement, deleted paths and unreadable files. The full suite passed with 14,207 tests run and 17 skipped. |
| 2026-12-15 | Delivery review | Reproduced false readiness on missing or denied publication evidence and on loss of an optional digest. Explicit health now checks retained paths for both owners. Corrected the pipeline comparison with the lightweight diagnostic. All five lanes approved after reverification. The final 86 focused tests and 14,210-test framework run passed with 17 framework skips. |

## Decision Log

| Date | Decision | Rationale | Alternatives |
| --- | --- | --- | --- |
| 2026-12-15 | Report stale search results after partial index publication | Use the published per-layer digests. Existing storage already records them for incremental work. | Forcing full setup loses useful overlap. Rewinding broad metadata hides fresh graph state. Rewalking on every query adds unnecessary cost. |

## Risks

| Risk | Mitigation |
| --- | --- |
| Cold or intentionally absent layers are confused with stale installed ones. | Check actual publication and absence separately and exercise existing fixtures. |

## Session Handoff

Keep overlap opt-in. Confirm edited text after ordinary recovery before treating a project as current.
