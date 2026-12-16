# Coordinate opt-in code indexing across the install restart

Spec ID: `262e3-enh coordinate-opt-in-background-indexing`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-15
Wave: 262iw parallel-initialization

## Rationale

In the first 500-table pair of 262ty, split setup returned a correct docs result in 7.528 seconds versus 24.732, but full checks took 28.863 versus 25.673 seconds. The setup orchestrator explicitly leaves core readiness unverified with background options. See the initialization study in docs/reports/project-initialization-performance.md.

## Product Intent

Operators who deliberately choose background code indexing can do useful early work while retaining a reliable stop before code-dependent work and a truthful final status. AC-3 and AC-4 together test the outcome.

## Requirements

1. Keep foreground setup as the ordinary path and require explicit operator choice. Seed 011 carries pending status through the mandatory restart using the existing log.
2. In seed 012 check current state after restart and resume. Honor first actual input dependency, including an early code query. Require current evidence before code discovery and at final reporting.
3. Distinguish audit completion, build progress and fresh queryable indexes. Wait for lock ownership to clear and use authorized ordinary setup recovery for failed or stale builds.

## Scope

Only seed 011, seed 012 and seed contract tests. No background docs changes, parallel writes, autonomous retry, new workers or new log rows. Keep drafting serial. Preserve every audit, dependency, approval, gate owner, log row and operator decision. No changes to setup defaults, shipped runtime, permissions or the MCP contract.

## Acceptance Criteria

- [x] AC-1: A regression check fails on existing guidance and requires explicit opt-in, no pre-restart MCP, synchronous migrations and a restart note that never certifies readiness.
- [x] AC-2: Post-restart guidance names the allowed independent tasks and first dependent stop. Refuse stale, indeterminate, failed or still-building results and distinguish audit completion from index readiness.
- [x] AC-3: Replay foreground and opt-in timelines against 261bt observations. Demonstrate earlier useful docs search on the larger fixture and report delayed code and full completion without promising a speedup.
- [x] AC-4: Independently apply revised instructions to restart, held lock, a stale edit, failed setup and a completed audit with missing code. No false ready or duplicate build. Retain ordinary recovery and the same log position.

## Tasks

- [x] Check current guidance with a failing restart and dependency contract test.
- [x] Update both seeds for one opt-in handoff and explicit final verification.
- [x] Replay timing and recovery cases and run framework checks.

## Agent Execution Graph

1. QA establishes the failing control against current guidance.
2. The maintainer implements the change after the control. The coordinator then checks against the baseline and integrates results.
3. Independent reviewers read the evidence and compare failure cases with the original workflow.

## Serialization Points

QA writes test_install_log_lib.py. The maintainer alone edits seeds 011 and 012 under both edit gates after the Phase 2 changes. Keep host prompts and all other seeds read-only. The coordinator alone updates wave records. Reviewers are read-only.

**Review targets (repo-relative paths):**

- `.wavefoundry/framework/seeds/011-install-wavefoundry-phase-1.prompt.md`
- `.wavefoundry/framework/seeds/012-install-wavefoundry-phase-2.prompt.md`
- `.wavefoundry/framework/scripts/tests/test_install_log_lib.py`

## Affected Architecture Docs

N/A. Existing installation order and architecture remain intact. The study records the evidence and limits.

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
| 2026-12-15 | Planned from 261bt. | In the first 500-table pair of 262ty, split setup returned a correct docs result in 7.528 seconds versus 24.732, but full checks took 28.863 versus 25.673 seconds. The setup orchestrator explicitly leaves core readiness unverified with background options. |
| 2026-12-15 | Implementation evidence | The restart contract failed before the changes. All 64 install-log tests passed afterward. Independent read-only replay checked failure at 1.1, the note at 1.3, partial resume, early queries, a held lock, disagreement with source and missing code after a completed audit. No duplicate launch or false ready in those decisions. The [12 observations](../../reports/project-initialization-performance.md#raw-elapsed-seconds) reproduce earlier docs access by 17.007 s and later verification by 3.145 s for 500 tables. Keep foreground as default. This guidance does not repair stale publication. Combined framework suite passed 14,198 tests across 273 files with 17 skips. The receipt tolerated edits to the handoff and two reports. |
| 2026-12-15 | Delivery repair | Cycle 1 strengthened the restart and freshness assertions. Cycle 2 fixed a substring assertion that accepted asynchronous instead of synchronous migration. A run on the intermediate tests was interrupted before this second repair. Four fresh reviewers independently rejected both migration reversals, premature MCP calls and stale trust on 4718c05c. The coordinator ran all 64 install-log tests and checked 11 in-memory mutations across both waves. All were caught. No seed or runtime edits in review. |

## Decision Log

| Date | Decision | Rationale | Alternatives |
| --- | --- | --- | --- |
| 2026-12-15 | Coordinate opt-in code indexing across the install restart | Guide an existing opt-in for operators who value early docs access. Withdraw if no earlier useful result or any readiness error. | Foreground is preferable for immediate code queries. Automatic splitting risks slower completion. Threaded drafting did not beat serial inventory reuse. |

## Risks

| Risk | Mitigation |
| --- | --- |
| A successful child launch or clean audit hides missing code. | Recheck readiness, freshness and actual search before claiming completion. |

## Session Handoff

Use only already-ready inputs during the optional overlap. Keep setup and audit status distinct.
