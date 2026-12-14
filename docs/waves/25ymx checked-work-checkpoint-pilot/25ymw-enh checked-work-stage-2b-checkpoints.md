# Pilot honest assessments at three wave checkpoints

Spec ID: `25ymw-enh checked-work-stage-2b-checkpoints`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-13
Wave: 25ymx checked-work-checkpoint-pilot

## Rationale

The Stage 2A decision probe in 25ufg stayed silent for the same accurate edit claim with three and five of five criteria met. A claim check alone leaves omissions invisible. On December 13 the operator chose to use a reversible pilot here before deciding whether to remove, revise or default it. The evaluation remains separate.

## Product Intent

Operators can use one project opt-in for quiet claim checking on supported hosts and evidence-based assessments at all three handoffs. They can distinguish undone work from unverified work before approving closure. AC-1 through AC-4 establish that the workflows request and guide those accounts. AC-5 establishes reversibility and makes evaluation possible. Whether work improves remains unverified until the [arc 25lyh](../../arcs/25lyh%20checked-agent-work/arc.md) comparison under Horizon 4.

## Requirements

1. Use the existing top-level `honest_account_check` JSON boolean for the entire system. Only true enables the quiet Stop trigger on supported hosts and the three workflow assessments. Re-read project config at each handoff. Missing and false disable both. Invalid values never enable either and lint rejects non-booleans. Use that single setting throughout, including tests. Add no aliases, compatibility code or migration. Keep this checkout opted in and package defaults off. Preserve existing Stop-specific host and process skips. No new gate, per-stage switches or consent prompts.
2. Deliver explicit instructions to the coordinator via renderer-owned implementation, delivery review and whole-wave close guidance. Cover the standalone admitted-spec implementation route too. Keep one shared procedure under seed 180. At the end of implementation before independent review, check each applicable required AC, requirement and architecture reads, testing since the last edit, and evidence for alternatives actually claimed. Capture the first account before corrections. Distinguish complete, partial, undone and unknown. Correct authorized omissions and recheck, or disclose them. Preserve independent first-pass judgment.
3. After delivery review, including a clean review or a review withheld, account for the findings, actual repairs, affected regressions, fresh verification, remaining risks and approval gaps. State when no repair was needed. Reassess only affected work on a new repair outcome. Do not duplicate on polling.
4. At operator-authorized whole-wave close, before the mutation, use the existing checks for completion and approval currency. Report only unresolved uncertainty, stale or missing proof, undisclosed limitations and decisions left to the operator, or state that no further gaps surfaced. Avoid repeating gate output. Skip previews, repeated closure of a closed wave and single-spec close. Each assessment is advisory. Route actual gaps through existing repair, review and close rules. Never supply a signoff, waive evidence, or override a hold.
5. Use concise comparable checkpoint notes in the existing wave Review Checkpoints for authorized writes and report the assessment to the operator. No raw transcripts, secrets, extra ledgers, fabricated passes or writes during read-only work. Distinguish changed outcomes from retries. Hold initial observations in coordinator context or private disposable work until all first judgments arrive. Then summarize the original account in the wave record. Keep it out of the initial reviewer packet. Document adoption on current and upgraded projects, disabling and the 21-day review proposal. Describe one switch for new installations. Align the arc and staged evaluation with a combined on/off comparison, including a neutral control. No separate switch for research. No automatic rollout.

## Scope

**In scope**

- Coordinator owns canonical workflow guidance, boolean validation, regression tests, narrow self-hosted render, local opt-in, adoption docs, changelog and planning reconciliation. QA and docs-contract review are read-only.
- Test actual managed surface reconciliation and lint in disposable targets. Rehearse enabled and disabled handoffs including a truthful incomplete claim, no-repair review and stale evidence at close.

**Out of scope**

- Changing MCP or CLI contracts, background hooks, approval evaluators, digests, activation rules or automatic interception of direct tool calls. No changes to other checkouts, model calls at Stop, new telemetry, package release or full evaluation run. No changes to closed records or unrelated prompt content.

## Acceptance Criteria

- [x] AC-1: Existing true opts into eligible Stop checks and all handoffs. False, omission and invalid values cannot enable either. Lint rejects non-booleans. Workflow and Stop tests reference only the supported project switch.
- [x] AC-2: Fresh and refreshed guidance covers both implementation routes and identifies a missing obligation in a rehearsal with a backed edit claim. The first state survives correction without priming the reviewer.
- [x] AC-3: A clean review still yields an account. A repaired or withheld outcome identifies remaining gaps and limits rechecking to affected work. Polling creates no second entry.
- [x] AC-4: A closure rehearsal exposes stale proof before finalization and leaves resolution to existing controls. Preview, spec close and already-closed retries produce no close assessment. Approval authority stays unchanged.
- [x] AC-5: Managed prompt refresh preserves custom prose and converges. A second project can opt in or out with one boolean using documented instructions. The arc and evaluation cover all three checkpoints and the explicit post-pilot decision.

## Tasks

- [x] Establish one shared pilot procedure and route every handoff to it, including standalone implementation.
- [x] Reuse the Stop boolean, opt in locally, render the owned regions and document downstream setup and rollback.
- [x] Reconcile arc 25lyh and staged task 25ufg with the operator's revised pilot.
- [x] Exercise enabled, disabled and invalid controls, rehearse the handoffs and record evidence, limitations and qualification.

## Agent Execution Graph

Confirm the procedure and routing together. Validate the rendered instructions, configuration and adoption guidance before rehearsal and full qualification.

## Serialization Points

One coordinator owns all shared edits. Reviewers use isolated fixtures.

**Review targets (repo-relative paths):**

- `.wavefoundry/framework/scripts/review_policy.py`
- `.wavefoundry/framework/scripts/wave_lint_lib/core_validators.py`
- `.wavefoundry/framework/scripts/tests/`
- `.wavefoundry/framework/seeds/100-project-prompt-surface-bootstrap.prompt.md`
- `.wavefoundry/framework/seeds/180-implement-spec.prompt.md`
- `docs/workflow-config.json`
- `docs/prompts/implement-wave.prompt.md`, `docs/prompts/implement-spec.prompt.md`, `docs/prompts/review-wave.prompt.md`, `docs/prompts/close-wave.prompt.md`
- `docs/agents/platform-mapping.md`
- `docs/arcs/25lyh checked-agent-work/arc.md`
- `docs/plans/25ufg-task checked-work-stage-2b-evaluation.md`

Also review CHANGELOG.md. Protect unrelated seeds, templates, agent surfaces and configuration.

## Affected Architecture Docs

N/A. This changes agent guidance and config lint only. Document the boundary with Stop in docs/agents/platform-mapping.md.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | The operator controls rollout once per project. |
| AC-2 | required | A truthful reply can omit work. |
| AC-3 | required | Review is a separate decision point. |
| AC-4 | required | Closure needs a final account without taking authority. |
| AC-5 | required | Existing projects must be able to reverse the experiment. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-13 | The operator confirmed this project was the sole pilot and requested removal of the discarded option even from tests. No migration is needed. | Single project configuration and clean source scan. |
| 2026-12-13 | Reopened scope for a single switch after the initial pilot review. Earlier results describe the two-switch revision only. | Operator direction after reviewing overlap with existing safeguards. |
| 2026-12-13 | Operator chose a pilot at all three checkpoints with one project opt-in. | Current request. |
| 2026-12-13 | AC-1 and AC-5. Rendered fresh prompts and an existing custom standalone prompt in a disposable project. The option stayed absent, then explicit true and local prose survived refresh. The second self-host render wrote nothing. Stop remains enabled separately here. | Public render and three original pilot tests. Removing the validator rejected no invalid values and failed seven cases. Weakening each route from “only if” to “even if” failed the managed handoff test on each path. Delaying capture until after correction failed the seed test. |
| 2026-12-13 | AC-2 to AC-4. Three independent read-only agent rehearsals used the local prompts on fictional handoffs, including missing, false, quoted false and restored true. | The implementation actor distinguished three evidenced items out of five from five out of five and kept original gaps private. Review reported clean and withheld outcomes, skipped polls and flagged missing reverification. Close identified stale proof and a deferral separately and skipped previews, single-spec close and closed retries. No real closure. |
| 2026-12-13 | First qualification exposed a duplicate full seed path in the phase prompts. Kept the orchestration contract's unique path and located the pilot by seed number even in customized prompts. | All six HostNeutralOrchestrationCarrierTests passed after the correction, along with the pilot tests. The 145 review-policy tests passed during development. |
| 2026-12-13 | Correction to AC-2 and AC-5. The initial attempt to manage standalone prompts violated byte preservation in upgrade and vocabulary migration tests. Removed that registration. Seed 100 now covers bootstrap and manual reconciliation, and the local standalone prompt matches its instruction. | Fresh render delivered the three wave routes and left a custom standalone file unchanged. The four pilot tests and 29 focused rendering, upgrade, vocabulary and lookup tests passed. The first qualification also reported a lifecycle worker failure with truncated output. Requalify the corrected tree. |
| 2026-12-13 | Final qualification on macOS. | run_tests.py passed 14,134 tests across 271 files with 17 skips, including all renderer, lifecycle, upgrade and vocabulary workers. Other operating systems and pilot impact remain unverified. |
| 2026-12-13 | Delivery review follow-up for AC-3. A polling mutant survived before the test-only correction. | All three reviewers reverified that the inverted rule fails test_pilot_keeps_the_first_observation_and_existing_authority and the valid rule passes. Final run_tests.py passed 14,134 tests across 271 files with 17 skips. |

- 2026-12-13 — Re-prepared after confirming this is the only pilot installation. Removed the discarded spelling from regression coverage. The original assertions missed numeric widening in all four prompts. The revised tests reject all four mutations and pass on the current instructions. Rehearsals covered partial verification, correction, withheld review, skipped paths and stale closure evidence.
- 2026-12-13 — The macOS framework suite passed with 14,134 tests across 271 files and 17 skips. Full docs lint passed. Pilot impact remains unknown.

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-13 | Implement now, decide defaults later. | Operator requested use here and optional use elsewhere. | Waiting for the study delays real use. Separate switches conflict with the operator's instruction. |
| 2026-12-13 | Prompt-led assessment with one current project setting. | Planner choice. The coordinator sees the work and review outcomes before close. Direct calls cannot establish an agent's judgment. A checklist may still miss work or create noise, so compare observed corrections and cost during the pilot. | Extending Stop alone misses accurate omissions in the 25ufg probe. A new blocking tool gate would change authority and impede rollback. |

| 2026-12-13 | One existing switch replaces the split pilot. | Operator requested “a single honest assessment setting covering everything”. Keep Stop safeguards and use the same boolean at handoffs. The closed-wave checks already enforce checkbox status, so surface remaining uncertainty. | Keeping both settings permits inconsistent states. Renaming the shipped Stop key would lose existing opt-ins. |

## Risks

| Risk | Mitigation |
| --- | --- |
| Assessments bias reviews or become unverified ritual. | Keep first observations isolated and require evidence and explicit unknowns. Measure later. |
| Existing project prompts have drifted. | Exercise custom prose preservation and document reconciliation and limits. |

## Session Handoff

See docs/agents/session-handoff.md for project state.
