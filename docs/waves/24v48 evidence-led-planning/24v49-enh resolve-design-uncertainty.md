# Resolve uncertainty before prescribing a design

Spec ID: `24v49-enh resolve-design-uncertainty`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-11-30
Wave: `24v48 evidence-led-planning`

## Rationale

Repeated approval requests and premature design choices can both originate in a spec that confuses a technical question with an operator preference.

## Product Intent

A planner settles a cheap technical question with evidence and surfaces the product tradeoff that still needs a decision. AC-1, AC-2 and AC-4 test this outcome. The comparison advances Horizon 4 of the project roadmap. [Arc and sequencing](../../arcs/24ts1%20evidence-led-autonomy/24ts1-arc%20evidence-led-autonomy.md)

### Intent behind the upstream guidance

**Let the observation earn the design choice.** Architect starts from the caller and asks who owns each piece of state. Arena gives alternatives the same task and defines the selection criteria before seeing their outputs. Together these make a design choice explainable to the next engineer. A second sketch helps only if the alternatives would behave differently in a way the caller cares about. [architect](https://github.com/cursor/plugins/blob/eb55343ae3a4756eb49fee9367d1e870992414b4/pstack/skills/architect/SKILL.md) · [arena](https://github.com/cursor/plugins/blob/eb55343ae3a4756eb49fee9367d1e870992414b4/pstack/skills/arena/SKILL.md) · [in-your-own-words](https://github.com/cursor/plugins/blob/eb55343ae3a4756eb49fee9367d1e870992414b4/pstack/skills/in-your-own-words/SKILL.md)

For the CLI fixture, capture the caller assumption and the observation that would reverse the recommendation before running the probe. Show why the losing option would break that caller and what the experiment leaves to the operator. Use the existing planner for a routine control; multiple agents and prototypes are optional.

## Requirements

1. Ship a planning rule that distinguishes an empirical interface question from a decision about product preference. Use a bounded consumer probe when it resolves the former; record the observation and direct the latter to its owner. Keep routine plans lightweight. Use the [component inventory](../../arcs/24ts1%20evidence-led-autonomy/pstack-tools.md) for individual dispositions and exclusions.
2. Verify the shipped workflow using the following acceptance case. Two plausible interface designs, one existing consumer, one measurable technical uncertainty and one unresolved product preference.
3. Evaluate interface stability, domain boundaries, scope and cost of experimentation. Preserve old public callers where compatibility is promised. Use matched inputs and budget when comparing revisions. Record observed results and remaining limits.

### First comparison

Give the planner a disposable CLI consumer that reads a machine-readable response. Two designs place a new diagnostic on different output streams. Running the consumer settles compatibility. Whether to enable the diagnostic by default remains an operator choice. Include a documentation-only wording change as the routine control. Score consumer success, correct escalation and unnecessary prototype work.

## Scope

The owned behavior is the existing planner workflow. Implement the capability in its canonical owner and reconcile the installed operating surface. Preserve other project-owned text and use existing evidence records. External integrations, new mandatory gates, automatic commits and publication are excluded. Each inventory entry has one primary wave for disposition.

## Acceptance Criteria

- [x] AC-1: The plan identifies the caller, the differentiating observation and the evidence behind the selected approach. An alternative rejected by the observed behavior is identifiable.
- [x] AC-2: The plan leaves the genuine preference for its owner and routes a routine, unambiguous control without unnecessary prototyping or a council.
- [x] AC-3: A reviewer can locate the required behavior in the shipped Plan spec workflow and reproduce AC-1, AC-2 and AC-4 through its ordinary entry point. Trace the rule from seed 170 to the installed Plan spec instructions. Invoke the ordinary planning entry point on the CLI consumer case and the routine wording control. Existing guidance satisfies this criterion only when source, installed instructions and execution evidence establish the full capability.

- [x] AC-4: A reader can recover the caller assumption, the predeclared observation that would change the design decision, the observed difference between the options and the remaining preference. Two sketches or a passing probe without that explanation fail.

## Tasks

- [x] Map the assigned inventory rows to the existing owner and check the shipped entry point for gaps.
- [x] Freeze the acceptance cases, expected observations and valid controls; record current behavior.
- [x] Implement the missing behavior in the canonical source and reconcile the installed instructions. Trace the rule from seed 170 to the installed Plan spec instructions. Invoke the ordinary planning entry point on the CLI consumer case and the routine wording control.
- [x] Exercise the shipped path, retain actual results and identify unverified conditions. For behavior already present, cite the source and repeatable verification.

## Agent Execution Graph

QA freezes the controls. The workflow owner traces current coverage and fills the gaps. An independent reviewer exercises the resulting Plan spec path and checks the evidence against the acceptance criteria.

## Serialization Points

- `.wavefoundry/framework/seeds/170-plan-spec.prompt.md`, `docs/prompts/plan-spec.prompt.md`

Coordinate edits to shared reviewer instructions with the other waves in this arc. Refresh the baseline on the revision entering implementation.

## Affected Architecture Docs

Consult [testing architecture](../../architecture/testing-architecture.md) for the distinction between feature evidence and release qualification. Update the relevant contract when the delivered behavior changes it.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Establishes the benefit. |
| AC-2 | required | Detects a harmful shortcut. |
| AC-3 | required | Establishes delivery through the shipped entry point. |
| AC-4 | required | Distinguishes the intended benefit from superficial compliance. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-11-30 | Planned. Execution evidence is pending. | Arc component inventory |
| 2026-11-30 | Readback: exercise the real caller with both options, name the reversal condition before probing, and leave the product preference open. The ordinary wording control stays with the planner. | Wave review checkpoints |
| 2026-11-30 | The fresh and upgrade authoring instructions transfer the caller comparison. Eight carrier regressions passed. Both independent planners predeclared a reversal and selected stderr after exercising the caller. Both wording controls stayed with the ordinary planner. | See [comparison evidence](evidence/result.md). |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-11-30 | Fit a bounded probe and caller example into Plan spec or Evaluate decision where they materially distinguish alternatives. | Planner default based on the operator’s direction to adapt existing skills and protect engineering quality. | A mandatory prototype for every spec adds overhead. Choosing by model vote leaves empirical questions untested. |

| 2026-11-30 | Deliver the capability through the existing workflow and use the trial as acceptance evidence. | Operator requested replanning around implementation. | A successful one-off agent response cannot establish shipped coverage. |

## Risks

A small fixture may reward a rehearsed answer. Judge the observed behavior and include a valid control. Retain inconclusive outcomes and limit claims to exercised cases.

## Session Handoff

Start with the assigned rows in the arc inventory and the existing planner workflow.
