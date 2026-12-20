# Guide setup recovery in agent sessions

Spec ID: `26ila-enh guide-sandbox-setup-recovery`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-19
Wave: 26ii2 sandbox-aware-setup-and-recovery

## Rationale

The install prompt addresses model download failures, while an existing checkout on a new computer may also need a runtime and writable user cache.

## Product Intent

Operators and agents can recover with a single approved setup retry or a terminal command, keeping project initialization separate from machine readiness.

## Requirements

1. Explain that the repository may already be initialized on an unprovisioned machine. Prefer reuse, then normal setup. Give cause-specific advice for writes, connectivity and offline assets.
2. Ask for authorization to retry the same command with needed access where supported. Otherwise provide the exact external terminal alternative for the target platform. Verify readiness and restart the host after successful setup. Respect pending recovery.
3. Keep shipped and self-hosted guidance consistent. Leave hook configuration, sandbox policies, unrelated prompt prose and automatic permission grants untouched.

## Scope

**In scope:**

- Canonical install and upgrade guidance under .wavefoundry/framework (install prompt and seeds including 160), AGENTS.md, docs/prompts/install-wavefoundry.prompt.md, docs/prompts/upgrade-wavefoundry.prompt.md, contributor guidance and tests. The implementer owns edits. Reviewers have read-only access.

**Out of scope:**

- Changes to OS permissions, the runtime architecture, release packaging and user credentials.

## Acceptance Criteria

- [x] AC-1: Contract tests confirm shipped and local instructions cover permission, terminal and offline choices and post-retry verification.
- [x] AC-2: A walkthrough covers a new laptop and a warm pull, with no duplicate project installation or automatic bypass.

## Tasks

- [x] Guide setup recovery in agent sessions and update the affected guidance.
- [x] Exercise the success and failure cases with focused checks.

## Agent Execution Graph

1. Implement the requirements against the released behavior.
2. Check the observable results and hand off the evidence to independent review.

## Serialization Points

The coordinator integrates shared setup files and documentation before the full suite.

## Affected Architecture Docs

Update docs/architecture/data-and-control-flow.md for the changed setup contract.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Establish the intended user experience. |
| AC-2 | required | Guard the recovery boundary. |

## Progress Log

| Date | Update | Evidence |
| ---- | ------ | -------- |
| 2026-12-19 | Planned the change. | The install prompt addresses model download failures, while an existing checkout on a new computer may also need a runtime and writable user cache. |
| 2026-12-19 | Readback: Operators and agents can recover with a single approved setup retry or a terminal command, keeping project initialization separate from machine readiness. Preserve current authority and verification. | AC-1 through AC-2. Canonical install and upgrade guidance under .wavefoundry/framework (install prompt and seeds including 160), AGENTS.md, docs/prompts/install-wavefoundry.prompt.md, docs/prompts/upgrade-wavefoundry.prompt.md, contributor guidance and tests. |
| 2026-12-19 | The new laptop walkthrough preserves project setup. The warm pull uses readiness and index freshness. Updated the packaging prompt’s stale description of combined ZIP validation. | test_shipped_reference_docs and installer walkthrough fixtures. No real sandbox escalation or Windows host was used. |
| 2026-12-19 | Corrected combined archive validation in both architecture notes and compared the recovery policy across shipped and local copies. | SetupRecoveryGuidanceTests passed in the 151-test selection. |
| 2026-12-19 | Clarified offline prerequisites in packaging guidance and added an independent escalation policy assertion. | SetupRecoveryGuidanceTests passed. The three focused processes ran 169, 21 and 2 tests successfully. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| ---- | -------- | ------ | ------------ |
| 2026-12-19 | Explain that the repository may already be initialized on an unprovisioned machine. Prefer reuse, then normal setup. Give cause-specific advice for writes, connectivity and offline assets. | Planner default for the operator’s sandbox recovery request. Revisit if the checks expose an unsafe retry or false readiness. | Add a new installation command, which splits recovery paths. Change only this repository, which leaves downstream agents behind. |

## Risks

| Risk | Mitigation |
| ---- | ---------- |
| A warm checkout hides cold start failures. | Exercise both missing and installed inputs. |

## Session Handoff

See `docs/agents/session-handoff.md` for current session state.
