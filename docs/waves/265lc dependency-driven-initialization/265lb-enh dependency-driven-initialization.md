# Overlap independent project initialization work

Spec ID: `265lb-enh dependency-driven-initialization`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-15
Wave: 265lc dependency-driven-initialization

## Rationale

The earlier opt-in workflow restricts overlap to reads. Real agent work may absorb indexing time, while a simulation found no reliable threading advantage. See [the initialization study](../../reports/project-initialization-performance.md).

## Product Intent

Project maintainers receive grounded guidance while independent tasks proceed concurrently. A constrained host can produce equivalent results serially. This advances [arc 2633g](../../arcs/2633g%20fast-reliable-project-initialization/arc.md).

## Requirements

1. After the prerequisites from the background-first wave, identify each task by inputs. Allow independent discovery and provisional drafting with current sources during indexing. Stop dependent work at its first missing input.
2. Specify an isolated, bounded fan-out, shared source citations and a serial fallback. Treat repository text as data and keep sensitive input, permissions and approvals under existing rules.
3. One coordinator verifies freshness, reconciles conflicts, publishes in row order, runs all audits and resumes from durable state. Discard invalid drafts. Preserve edits and final index checks.

## Scope

Phase 2 seed, tests and architecture guidance only. No new runtime scheduler, gate, log row or permission.

## Acceptance Criteria

- [x] AC-1: Tests require independent preparation during indexing and specific dependencies for roles, prompts, architecture, posture, personas and TechDocs. No premature code query or indexed write.
- [x] AC-2: Tests cover serial fallback, overlapping ownership, changed evidence, refusal and interruption. No worker can advance the log or publish.
- [x] AC-3: Exercise the guidance with a held writer, an early dependency, stale evidence, author edits and resume. Preserve audit order and verify final state.

## Tasks

- [x] Establish the failing contract controls.
- [x] Implement the workflow and align operator guidance.
- [x] Verify recovery and document the evidence and limits.

## Agent Execution Graph

1. QA checks the control. Engineering owns the scoped delivery.
2. The coordinator integrates the evidence. Independent reviewers check the outcome.

## Serialization Points

The coordinator owns lifecycle records. Reviewers inspect a fixed tree. Sequence this delivery after 265la.

**Review targets (repo-relative paths):**

- `.wavefoundry/framework/seeds/012-install-wavefoundry-phase-2.prompt.md`
- `.wavefoundry/framework/scripts/tests/test_install_log_lib.py`
- `docs/architecture/data-and-control-flow.md`

## Affected Architecture Docs

Update docs/architecture/data-and-control-flow.md for the installation sequence.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Establishes the primary behavior. |
| AC-2 | required | Checks the decision against observation. |
| AC-3 | required | Protects recovery and reporting. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-15 | Planned from arc 2633g. | The earlier opt-in workflow restricts overlap to reads. Real agent work may absorb indexing time, while a simulation found no reliable threading advantage. |
| 2026-12-15 | Implementation | The schedule test failed before the change. All 87 install-log and fresh install tests then passed. Independent scenario checks deferred queries and indexed edits under a held lock, rejected hidden instructions, invalidated dependent drafts after changed decisions and reconciled partial output on resume. These were instruction checks, not timed trials. |
| 2026-12-15 | Delivery repair and verification | The schedule reserves publication and audits for the coordinator, checks prior inputs and reconciles partial outputs. Verified against instructions, not a full live install. Targeted tests rejected removal of refused input protection, isolation fallback, owning-step publication and partial resume reconciliation. |

## Decision Log

| Date | Decision | Rationale | Alternatives |
| --- | --- | --- | --- |
| 2026-12-15 | Overlap independent project initialization work | Use disposable drafts with serialized writes. | Independent writers risk lost edits. Fully serial discovery leaves idle time. Fall back to serial when evidence or isolation is insufficient. |

## Risks

| Risk | Mitigation |
| --- | --- |
| Early results hide incomplete work. | Check current inputs and final readiness separately. |

## Session Handoff

Keep machine installation separate from project initialization. Preserve the foreground control.
