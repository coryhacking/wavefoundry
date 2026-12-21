# Continue into delivery review and explain both reviewed outcomes

Spec ID: `26krv-enh automatic-delivery-review-and-walkthroughs`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-20
Wave: 26kru automatic-delivery-review-and-walkthroughs

## Rationale

The operator wants one implementation request to carry a wave through independent review. Seed 180 already aims for closure readiness. The project and installed prompts describe a handoff, and the MCP implementation response lists review among the next tools. The coordinator still has to decide when to continue and which version to explain. An early walkthrough can miss a decision changed by reviewers.

## Product Intent

The operator should understand what the team agreed to build before edits start, then see what actually passed review and what remains to decide. The first useful outcome is a walkthrough of the reviewed plan (AC-1). The same plan gives the delivery explanation its baseline. AC-2 through AC-5 test whether a single request reaches that comparison while preserving human control. This supports VISION.md Horizons 1–3 on dependable delivery, understanding and handoffs.

## Requirements

1. Use the existing read-only wf-explain planning walkthrough in the successful Prepare report, after independent readiness judgments and any revisions. Show the final scope, what reviewers changed and why, one input and expected result, boundaries and a planned check that could disprove the design. Link the current spec and baseline. A draft Review plan walkthrough remains advisory. Withheld readiness must say what remains unresolved. Prepare alone ends at readiness.
2. When implementation is authorized, give the reviewed plan in the conversation before the first edit if the operator has not seen it for this revision. A combined request continues without another confirmation. On resume, reuse visible coverage and explain only material changes. If the earlier explanation is unavailable, give a concise recap. Preserve implementation readback, the configured honest assessment and independent first judgments.
3. Once admitted work and required implementation checks pass, the coordinator starts or resumes Review wave automatically using wf_review_wave with phase implementation. Use current review actions, fresh independent contexts for outstanding approvals, and the applicable ordinary, small-change or review-disabled policy. Reuse current evidence. Surface a disabled review explicitly. Never infer approval from tests, a recommendation or an explanation.
4. Honor explicit implementation-only requests, cross-host handoffs, unavailable reviewers, stale readiness, failed checks and unresolved decisions. Report pending work, its owner and the next action. Repair authorized in-scope findings, rerun affected checks and obtain independent reverification under existing escalation limits. Retain standalone Review wave, batch holds and existing close checks.
5. With the final delivery verdict, give one integrated wf-explain walkthrough of the reviewed implementation. Revisit the same example through the actual files and symbols. Compare with the reviewed plan, explain repairs and tradeoffs, cite checks and results, distinguish unverified claims and name outstanding work. A blocked review reports partial evidence and the next decision. Update the account after repair. No quiz, extra report file, silent signoff, closure, commit, push or release. Stop for the operator unless they already authorized the next action.

## Scope

**In scope:**

The coordinator owns the lifecycle instructions and generated guidance below. The implementer owns MCP continuation wording and regression tests. Inspect the successful and resumed implementation responses and make the timing explicit without launching reviewers at activation or changing response schemas. Reviewers inspect the fixed tree read-only. Keep shipped templates and local copies aligned and preserve project edits on upgrade.

**Review targets (repo-relative paths):**

- `.wavefoundry/framework/seeds/001-framework-lifecycle-overview.md`
- `.wavefoundry/framework/seeds/180-implement-spec.prompt.md`
- `.wavefoundry/framework/install/lifecycle-prompts/prepare-wave.prompt.md`
- `.wavefoundry/framework/install/lifecycle-prompts/implement-wave.prompt.md`
- `.wavefoundry/framework/install/lifecycle-prompts/review-wave.prompt.md`
- `.wavefoundry/framework/scripts/render_agent_surfaces.py`
- `.wavefoundry/framework/scripts/wf_server/server_impl.py`
- `.wavefoundry/framework/scripts/tests/test_render_agent_surfaces.py`
- `.wavefoundry/framework/scripts/tests/test_mcp_lifecycle.py`
- `docs/prompts/prepare-wave.prompt.md`
- `docs/prompts/implement-wave.prompt.md`
- `docs/prompts/review-wave.prompt.md`
- `docs/contributing/delivery-workflow.md`

Regenerate only affected Prepare, Implement and Review skill pointers on configured hosts and their managed manifest entries.

**Out of scope:**

Protect AGENTS.md, hook configuration, approval policy, ledger formats, standalone Explain and Review plan semantics. Exclude new settings, background jobs, new lifecycle states and changes to single-spec authority.

## Acceptance Criteria

- [x] AC-1: A rehearsal where readiness changes the design shows the revised plan and planned disproof before editing. Prepare alone stops. A combined request proceeds. An unchanged resume avoids a second full walkthrough.
- [x] AC-2: A single Implement wave request with passing checks reaches independent delivery review without another operator turn. A failing check or explicit host handoff yields pending evidence and no premature approval.
- [x] AC-3: An in-scope blocker withholds approval until repair and independent reverification. The final explanation ties the actual result to the revised plan, names the repair, cites executed checks and identifies an untested case. A withheld verdict cannot read as a completed review.
- [x] AC-4: Lifecycle controls cover stale readiness, missing reviewers, review-disabled and small-change projects, authorized batches and standalone review. No walkthrough or automatic transition grants operator authority or repeats current approvals.
- [x] AC-5: Fresh install, upgrade and self-hosted checks agree on the sequence across prompt and skill entry points. MCP start and resume guide the coordinator without dispatching a reviewer or writing review evidence. Record observed agent behavior separately from rendered text.

## Tasks

- [x] Trace Prepare, Implement and Review entry points and capture the current responses and rendered instructions.
- [x] Align the canonical workflow, MCP guidance, prompt copies and skill pointers. Preserve explicit stops and existing authorization.
- [x] Exercise the scenario and controls with fresh coordinator contexts. Check generated outputs and actual review evidence separately.
- [x] Check lifecycle documentation, run focused and required verification and report limitations.

## Agent Execution Graph

1. Coordinator fixes the scenario and the expected operator decisions.
2. Prompt and MCP owners work on separate paths. Integrate before generating host surfaces.
3. QA exercises the integrated paths. Independent reviewers compare the results with the agreed plan.

## Serialization Points

Settle the reviewed plan before implementation. Finish verification before initiating outstanding delivery review. Collect independent judgments before synthesizing the final walkthrough.

## Affected Architecture Docs

Update the lifecycle handoff in `docs/architecture/data-and-control-flow.md` and delivery workflow. Check `docs/architecture/contracts/mcp-tool-surface.md` against the unchanged tool authority.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Explain the decision the team will implement. |
| AC-2 | required | Remove the routine second request. |
| AC-3 | required | Explain the verified result after repairs. |
| AC-4 | required | Respect authorization and evidence. |
| AC-5 | required | Cover installed and local workflows. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-20 | All required delivery reviewers approved after focused independent replay. The repaired tree passed the full default suite on four workers. | wf-run:c2fe9ffed5ad4fb682b1361ee3965c90 ran 14,395 tests across 279 files with 37 skips. See Review Checkpoints for limits and prior failed attempts. |
| 2026-12-20 | Corrected the generated review example after independent replay of the registered API. All managed copies now include the required wave ID. | The focused workflow and migration run passed 31 tests. Recheck the managed carrier as part of the final suite. |
| 2026-12-20 | The post-repair suite ran all 14,391 tests but refused the run because I edited the active wave record during verification. Repeat against a fixed tree. | Refused run 123d7ddca1fb41ebbc3fdf168cde4b33 provides no green receipt. |
| 2026-12-20 | Independent delivery review withheld approval. Added the current wave ID to the handoff and repeated readiness checks before advising review on resume. Recorded actual coordinator observations and separate simulations under Review Checkpoints. | 42 focused tests across both waves passed. ImplementationHandoffTests rejected a stale roster in preview and create. SkillRegistryTests checked fresh, upgraded and self-hosted prompts. SmallChangeLifecycleTests checked readiness and content changes. |
| 2026-12-20 | Full docs lint passed. The combined framework run completed with 14,389 tests across 279 files and 37 skips on three workers. Both prior timeouts passed under the existing limit. | wf-run:5dd50025d25841a78a3af418775ce02f. Delivery review follows separately. |
| 2026-12-20 | Full docs lint passed. Hold independent delivery review for a green framework run. | The six-worker run timed out in test_indexer and test_server_tools_lifecycle. The three failing assertions in memory records and model download deadline passed in isolation under the tool venv. Retry the complete suite with reduced concurrency after the second implementation. |
| 2026-12-20 | A disposable MCP start and resume returned the post-verification review guidance. The readiness ledger stayed byte-identical and explicit inspection still found required review pending. Fresh coordinator simulations showed the revised plan before editing and a repaired verdict after independent reverification. They honored the cross-host stop, stale readiness, failed checks, disabled review, missing reviewer and batch controls. | 28 focused tests passed including ImplementationHandoffTests, SkillRegistryTests and the v1.51.0 baseline upgrade test. A separate HEAD-to-tree upgrade replaced three stock prompts and preserved all three customized copies. Two before and two after scenarios simulated agent decisions only. No comparative improvement measured. |
| 2026-12-20 | Readback: Explain the agreed design before edits and continue automatically to independent review after verification. Preserve implementation-only stops and closure authority. AC-1 through AC-5 cover the two accounts and exceptions. | The existing disposable MCP rehearsal started with checklist advice and resumed with wf_current_wave(). Neither response described the timing. No review record changed. |
| 2026-12-20 | Two independent coordinator simulations at 58122112 compared the current prompts with an explicit continuation instruction. Both continued, repaired, explained and honored the handoff control. | Read-only scenarios with a changed readiness decision and an in-scope delivery defect. Neither ran lifecycle operations. A missed transition was not reproduced. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-20 | Make the coordinator continue by default and explain both reviewed outcomes. | Operator requested both walkthroughs and agreed to automatic review. The coordinator sees holds and verification results. A prompt can be ignored. Sample the first eligible deliveries for extra nudges, skipped explanations or premature review. Revisit if handoffs still stall. | A server trigger at activation runs before evidence exists. A new setting adds configuration for a default the operator already selected. |
| 2026-12-20 | Reuse the existing Explain reports in conversation. | Planner default. Prepare and Review wave already reference Explain. Keep planned checks distinct from observed results and avoid duplicating unchanged reports. | Another durable report could diverge from the evidence after repairs. |

## Risks

| Risk | Mitigation |
| --- | --- |
| A reviewer adopts the coordinator’s conclusion. | Preserve blind first judgments and use fresh reviewer contexts. |
| A multi-step request hides the first walkthrough until the end. | Check the ordering in a real coordinator transcript and distinguish simulated observations. |

## Session Handoff

See `docs/agents/session-handoff.md` for current session state.
