# Reconcile setup after a pull

Spec ID: `26ii3-enh reconcile-setup-after-pull`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-19
Wave: 26ii2 sandbox-aware-setup-and-recovery

## Rationale

The released setup check reported action_required with VERSION as the sole changed input here. A local version label alone cannot establish whether machine or index work is needed.

## Product Intent

An operator pulling a release avoids unnecessary setup requests and still gets actionable warnings about missing or incompatible inputs.

## Requirements

1. Treat a changed, present framework version alone as advisory only when the saved and current setup sources agree and the remaining observed inputs agree. Keep live readiness checks authoritative.
2. Keep setup required for version plus source drift or changed configuration, environment or missing dependencies. Preserve stale host, migration and database safeguards.
3. Keep explicit setup capable of repair and incremental indexing. Dependency-only provisioning must avoid model discovery and publication. Preserve explicit bundle handling on the semantic pass.

## Scope

**In scope:**

- setup_readiness.py, setup_index.py, setup_wavefoundry.py and readiness tests. The implementer owns edits. Reviewers have read-only access.

**Out of scope:**

- Changes to OS permissions, the runtime architecture, release packaging and user credentials.

## Acceptance Criteria

- [x] AC-1: A version-only fixture with healthy live checks returns ready with an advisory explanation and no stamp write.
- [x] AC-2: Fixtures with combined drift, missing runtime or unsafe state retain their actionable result.
- [x] AC-3: A dependency pass never opens an archive. The subsequent setup pass still handles requested models and incremental freshness.

## Tasks

- [x] Reconcile setup after a pull and update the affected guidance.
- [x] Exercise the success and failure cases with focused checks.

## Agent Execution Graph

1. Implement the requirements against the released behavior.
2. Check the observable results and hand off the evidence to independent review.

## Serialization Points

The coordinator integrates shared setup files and documentation before the full suite.

## Affected Architecture Docs

Update docs/architecture/data-and-control-flow.md and domain-map.md for the changed setup contract.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Establish the intended user experience. |
| AC-2 | required | Guard the recovery boundary. |
| AC-3 | required | Check the caller contract. |

## Progress Log

| Date | Update | Evidence |
| ---- | ------ | -------- |
| 2026-12-19 | Planned the change. | The released setup check reported action_required with VERSION as the sole changed input here. A local version label alone cannot establish whether machine or index work is needed. |
| 2026-12-19 | Readback: An operator pulling a release avoids unnecessary setup requests and still gets actionable warnings about missing or incompatible inputs. Preserve current authority and verification. | AC-1 through AC-3. setup_readiness.py, setup_index.py, setup_wavefoundry.py and readiness tests. |
| 2026-12-19 | Version-only and combined drift fixtures passed. Dependency provisioning leaves discovery to the later pass. | test_setup_readiness and test_setup_access. Removing the source equality check failed the combined drift control. |
| 2026-12-19 | The first suite flagged a duplicate source comparison. Reused the existing source comparison for both advisory paths. | Readiness tests and the storage identity check passed. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| ---- | -------- | ------ | ------------ |
| 2026-12-19 | Treat a changed, present framework version alone as advisory only when the saved and current setup sources agree and the remaining observed inputs agree. Keep live readiness checks authoritative. | Planner default for the operator’s sandbox recovery request. Revisit if the checks expose an unsafe retry or false readiness. | Blindly skip all setup on version changes, which can hide a missing runtime. Always rerun setup, which duplicates model work. |

## Risks

| Risk | Mitigation |
| ---- | ---------- |
| A warm checkout hides cold start failures. | Exercise both missing and installed inputs. |

## Session Handoff

See `docs/agents/session-handoff.md` for current session state.
