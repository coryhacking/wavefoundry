# Compare concurrent project initialization with serial work

Spec ID: `265ld-enh concurrent-initialization-validation`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-15
Wave: 265le concurrent-initialization-validation

## Rationale

The earlier timeline modeled agent effort. A faster first document alone cannot establish faster completion. See [the initialization study](../../reports/project-initialization-performance.md).

## Product Intent

Operators can decide whether to retain the new policy from measured work, quality controls and a reproducible field protocol. This advances [arc 2633g](../../arcs/2633g%20fast-reliable-project-initialization/arc.md).

## Requirements

1. Following the first two waves compare foreground serial, background serial and background concurrent work with the same inputs and completion criteria. Time real agent tasks and actual index processes separately from any model.
2. Use disposable local copies and preserve original projects. Include large SQL, mid-build edit, interruption and scoped retry controls. Provide native Windows restart and cancellation instructions where the host is unavailable.
3. Record raw timings, quality, waits, cost and limits. Prefer a faster median beyond variation only with equal completion, quality and recovery. Treat unavailable or unmatched full trials as inconclusive.

## Scope

Local study and replay instructions only. Full downstream installations and native Windows results require available hosts and authorized projects.

## Acceptance Criteria

- [x] AC-1: Provide a repeatable comparison with fixed inputs, task assignments, endpoints, safe isolation, observations and an explicit decision rule.
- [x] AC-2: Execute matched available arms and verify output against source. Distinguish observed agent, indexing and audit evidence from projections. Record failures and unknowns.
- [x] AC-3: Report recovery evidence, recommendation and pending field trials including Windows and complete projects. Make no unmeasured speed claim.

## Tasks

- [x] Define the matched protocol and controls.
- [x] Execute matched trials and capture evidence.
- [x] Verify recovery and document the evidence and limits.

## Agent Execution Graph

1. QA checks the control. Engineering owns the scoped delivery.
2. The coordinator integrates the evidence. Independent reviewers check the outcome.

## Serialization Points

The coordinator owns lifecycle records. Reviewers inspect a fixed tree. Sequence this delivery after 265lc.

**Review targets (repo-relative paths):**

- `docs/reports/concurrent-initialization.md`
- `docs/reports/concurrent-initialization-replay.md`

## Affected Architecture Docs

N/A. Measurement only.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Establishes the primary behavior. |
| AC-2 | required | Checks the decision against observation. |
| AC-3 | required | Protects recovery and reporting. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-15 | Planned from arc 2633g. | The earlier timeline modeled agent effort. A faster first document alone cannot establish faster completion. |
| 2026-12-15 | Implementation | The concurrent initialization report and replay record nine measured pilot runs, 18 drafting calls, an edit control with successful retry and 16 passing recovery checks. The endpoint difference fell within baseline variation. Native Windows and complete downstream installs remain unverified. |
| 2026-12-15 | Delivery repair and verification | Recounted 18 draft responses and confirmed five two-sentence replies. The measured endpoint advantage is below baseline variation. Full installation speed remains unknown. The raw response recount rejects the earlier six-draft claim. Five replies split at the second sentence. |

## Decision Log

| Date | Decision | Rationale | Alternatives |
| --- | --- | --- | --- |
| 2026-12-15 | Compare concurrent project initialization with serial work | Use matched local pilots and a repeatable field protocol. | A synthetic timeline alone omits agent overhead. Unapproved installs in other projects risk modifying working state. Require field evidence before claiming a speedup. |

## Risks

| Risk | Mitigation |
| --- | --- |
| Early results hide incomplete work. | Check current inputs and final readiness separately. |

## Session Handoff

Keep machine installation separate from project initialization. Preserve the foreground control.
