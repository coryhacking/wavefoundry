# Start code indexing in the background for fresh projects

Spec ID: `2641x-enh background-first-initialization`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-15
Wave: 265la background-first-initialization

## Rationale

Fresh ZIP apply launches canonical setup directly. Seed guidance alone cannot change this entry point. The 500-table replay delivered useful docs 17 seconds earlier but completed verification three seconds later. See [the initialization study](../../reports/project-initialization-performance.md).

## Product Intent

An operator initializing a fresh project can use independent inputs sooner, request foreground setup and distinguish launch from readiness after restart. This advances [arc 2633g](../../arcs/2633g%20fast-reliable-project-initialization/arc.md).

## Requirements

1. Bind background code by default and --foreground to fresh ZIP preview, apply and staging recheck. Expose the choice before consent. Preserve hosts, bundle, permissions and conflict handling.
2. Forward only the approved mode to setup. Persist the mode and unverified background state at handoff, including failed setup recovery. Respect migration, restart, contention and completion checks.
3. Keep plain setup, upgrade and already seeded checkout behavior unchanged. Map machine and project work without moving runtime files.

## Scope

Fresh bootstrap only. Do not change shared setup defaults, migration or upgrade behavior.

## Acceptance Criteria

- [x] AC-1: Preview and apply agree in both modes. A mode mismatch refuses before staging. Existing trust and conflict controls still pass.
- [x] AC-2: Successful default and foreground calls forward correct arguments and produce distinct log guidance. Failure keeps rows unchecked and preserves retry options.
- [x] AC-3: Fresh install guidance and seed tests cover restart, migration, active or failed jobs, early inputs and final verification. No duplicate worker or premature readiness.

## Tasks

- [x] Establish the failing contract controls.
- [x] Implement the workflow and align operator guidance.
- [x] Verify recovery and document the evidence and limits.

## Agent Execution Graph

1. QA checks the control. Engineering owns the scoped delivery.
2. The coordinator integrates the evidence. Independent reviewers check the outcome.

## Serialization Points

The coordinator owns lifecycle records. Reviewers inspect a fixed tree. Keep archive approval and apply in one decision.

**Review targets (repo-relative paths):**

- `.wavefoundry/framework/scripts/fresh_install.py`
- `.wavefoundry/framework/scripts/tests/test_fresh_install.py`
- `.wavefoundry/framework/scripts/tests/test_build_pack.py`
- `.wavefoundry/framework/install/install-wavefoundry.template.md`
- `.wavefoundry/framework/seeds/011-install-wavefoundry-phase-1.prompt.md`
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
| 2026-12-15 | Planned from arc 2633g. | Fresh ZIP apply launches canonical setup directly. Seed guidance alone cannot change this entry point. The 500-table replay delivered useful docs 17 seconds earlier but completed verification three seconds later. |
| 2026-12-15 | Implementation | The old archive failed five new checks and the seed failed its default check. All 205 fresh install, log, reconciliation and setup tests passed after repair. The approved flag reaches staging, setup and the restart note. A mocked interruption left pending work and unchecked rows. Full verification follows the batch. |
| 2026-12-15 | Delivery repair and verification | Fresh preview discloses both modes. Setup interruption around the checked-log write preserved restart guidance and the approved mode. Setup was mocked at this boundary. Removing the human preview mode or delaying the restart instruction past the checkpoint failed the focused tests. Gapfill: MCP discovery preceded activation. The archive lookup pointed to architecture and earlier plans. Direct reads verified staged files, working-tree source, test output and generated log ordering. |

## Decision Log

| Date | Decision | Rationale | Alternatives |
| --- | --- | --- | --- |
| 2026-12-15 | Start code indexing in the background for fresh projects | Prefer existing setup flags at the fresh entry point. | A global CLI flip exposes unrelated recovery callers. Seed-only instructions miss ZIP apply. Reverse on unsafe handoff or confirmed regression. |

## Risks

| Risk | Mitigation |
| --- | --- |
| Early results hide incomplete work. | Check current inputs and final readiness separately. |

## Session Handoff

Keep machine installation separate from project initialization. Preserve the foreground control.
