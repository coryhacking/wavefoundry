# Explain the Plan and Implementation During Review

Spec ID: `25467-enh explain-plans-and-implementation-during-review`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-04
Wave: 25466 visual-explanations-in-reviews

## Rationale

The operator wants Explain during both reviews. Today Prepare has no operator walkthrough and Review wave offers one after reporting the result. The operator's command-line client could not display an interactive conversation visual. The review needs a useful view inline, with browser interaction available when it adds something.

## Product Intent

A maintainer can follow what a plan proposes before implementation, then see what the team delivered and check the evidence behind it. Both walkthroughs work in a terminal and point to the same source records the reviewers use.

## Requirements

1. Extend the shared Explain prompt with planning and delivery modes. The planning mode uses the selected spec or wave, the operator's intent, and cited baseline sources. It covers the proposed behavior, important decisions and unknowns, and a motivating case with its expected result and failure condition. Mark planned checks as planned.
2. Include a concise plan walkthrough in Prepare's readiness review report and in the optional Review plan when invoked. An assigned independent reviewer gives their initial prediction before receiving any answer-bearing walkthrough. Report material revisions on focused re-review and summarize an unchanged scope or reused approvals without repeating the whole walkthrough.
3. Include a concise delivery walkthrough with the implementation review result. Cite the actual public path, implementation, evidence and known limits. Explain material deviations from the plan. For batches, give each wave its own scope and report without interrupting authorized subsequent work. Optional deeper explanation and teach-back remain available on request.
4. Show a compact labeled text diagram inline on terminal or unknown displays when behavior has a consequential branch, state transition, dependency or recovery. Simple work can use prose or a sequence. Offer a self-contained browser presentation as a supplement when it helps compare states or inspect evidence. Derive it from the same cited records. Evaluate the text version without relying on the browser.
5. Preserve review independence, existing policy, typed evidence, and approval and closure authority. Explain reads sources and produces presentation. It does not mutate project or review state. Keep install baselines, upgrade reconciliation guidance and rendered self-hosted prompts aligned.

## Scope

**In scope**

- Prepare readiness, optional Review plan, delivery review, and direct Explain routing.
- Inline terminal diagrams and guidance for a separate read-only browser comparison.

**Out of scope**

- Dashboard integration and changes to the dashboard's state model.
- New approval records, UI controls that act on a wave, and a browser runtime requirement.

## Acceptance Criteria

- [x] AC-1: The rendered readiness and optional plan-review paths use planning Explain. A terminal readiness rehearsal traces the public path and labels its expected result and failure check as planned. The independent prediction stays isolated.
- [x] AC-2: The rendered delivery path includes the walkthrough in its report. The rehearsal traces delivered behavior, names an executed check and limitation, and distinguishes a planned check from observed evidence.
- [x] AC-3: Both rehearsals remain usable with terminal text alone. A batch, a focused refresh, and a direct Explain use the appropriate scoped continuation without adding signoff requirements. A standalone browser comparison uses the same facts and leaves the terminal result complete.
- [x] AC-4: A clean install renders the prompts and skills on active hosts. An upgrade rehearsal adds planning Explain to customized Prepare and Review plan prompts and replaces the old ask-and-wait instruction in a customized Review wave prompt. It preserves unrelated project text and produces the same result on a retry.

## Tasks

- [x] Add phase-aware Explain and wire both review phases through the shipped and local prompts.
- [x] Update install, upgrade guidance, skill routing and affected contract.
- [x] Verify rendered delivery and rehearse the plan and delivery views from terminal text.

## Agent Execution Graph

1. Implement Explain phase selection and review handoff routing.
2. Verify distribution parity and rehearse the resulting terminal explanations.

## Serialization Points

- `.wavefoundry/framework/install/lifecycle-prompts/explain.prompt.md`, `.wavefoundry/framework/install/lifecycle-prompts/prepare-wave.prompt.md`, `.wavefoundry/framework/install/lifecycle-prompts/review-plan.prompt.md`, `.wavefoundry/framework/install/lifecycle-prompts/review-wave.prompt.md`
- `.wavefoundry/framework/scripts/render_agent_surfaces.py`, `.wavefoundry/framework/scripts/tests/test_render_agent_surfaces.py`
- `.wavefoundry/framework/seeds/100-project-prompt-surface-bootstrap.prompt.md`, `.wavefoundry/framework/seeds/160-upgrade-wavefoundry.prompt.md`, `.wavefoundry/framework/seeds/175-review-plan.prompt.md`
- `docs/prompts/explain.prompt.md`, `docs/prompts/prepare-wave.prompt.md`, `docs/prompts/review-plan.prompt.md`, `docs/prompts/review-wave.prompt.md`, `docs/prompts/agents/review-wave.prompt.md`, `docs/prompts/agents/prepare-wave.prompt.md`, `docs/prompts/index.md`, `docs/architecture/data-and-control-flow.md`
- Keep the root AGENTS Explain entry aligned with the public catalog.

## Affected Architecture Docs

- `docs/architecture/data-and-control-flow.md` records when the phase walkthrough runs and the relationship to authoritative evidence.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Readers must be able to explain the plan before code. |
| AC-2 | required | Delivery must account for behavior and evidence. |
| AC-3 | required | Terminal readers and multi-wave work need a working path. |
| AC-4 | required | New and existing projects need the same workflow. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-04 | Drafted a shared two-phase walkthrough with terminal text as the baseline. | The operator reported that the interactive conversation example was unavailable in their client. |
| 2026-12-04 | Expanded review coverage to internal routes and added an upgrade and browser comparison rehearsal. | The QA, code, and primer passes found that existing internal routing and upgrade instructions could retain the old question. |
| 2026-12-04 | The upgrade rehearsal will also exercise a customized Explain prompt through both modes. | Architecture confirmed that the baseline comparator treats customized Explain like the three callers. Requirements 1 and 5 cover its authored merge. |
| 2026-12-04 | Readback: Prepare and Review plan call planning Explain. Review wave includes delivery Explain in its result. | Update the shared prompt, its callers, and the distribution instructions. Verify all four ACs with terminal and upgrade rehearsals. Browser presentation stays separate from the dashboard. |
| 2026-12-04 | Implemented both phases and rehearsed the terminal and optional browser presentations. | The [rehearsal](evidence/rehearsal.md) records render, upgrade, and terminal checks. The delivery fixes scope Pause to authorized batches and preserve the separate Plan spec backfill. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-04 | Reuse Explain with a planning and a delivery mode. | One prompt owns what a walkthrough can claim. Each review supplies the present phase and report timing. | Duplicate guidance in both reviews would drift. A dashboard-only workflow would omit the operator's current client. |

## Risks

| Risk | Mitigation |
| --- | --- |
| A planning walkthrough gives a reviewer the intended answer before their check. | Preserve the existing independent prediction order and keep the operator walkthrough out of the isolated brief. |
| A browser visualization hides a missing result or stale source. | Show exact evidence and limits in the terminal report. Test both phases with the browser unavailable. |

## Session Handoff

See `docs/agents/session-handoff.md` for current session state.
