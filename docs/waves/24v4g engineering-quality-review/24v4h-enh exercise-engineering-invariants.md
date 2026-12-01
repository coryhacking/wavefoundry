# Exercise architecture and reliability invariants

Spec ID: `24v4h-enh exercise-engineering-invariants`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-11-30
Wave: `24v4g engineering-quality-review`

## Rationale

Quality principles help only when a reviewer can distinguish a real design or reliability defect from a valid tradeoff.

## Product Intent

Architecture and code reviewers can name the invariant at risk, catch a violation and explain the cost of a repair without requiring every specialist on every change. AC-1, AC-2 and AC-4 test this outcome. The comparison advances Horizon 4 of the project roadmap. [Arc and sequencing](../../arcs/24ts1%20evidence-led-autonomy/24ts1-arc%20evidence-led-autonomy.md)

### Intent behind the upstream guidance

**Explain why the operation stays correct when it resumes.** The idempotency principle reasons from the state actually left on disk. Attack-the-premise asks which assumption repeated repairs share and what evidence would overturn it. Together they give an architect a way to explain why an interrupted operation converges, and a reviewer a way to challenge that explanation. [principle-make-operations-idempotent](https://github.com/cursor/plugins/blob/eb55343ae3a4756eb49fee9367d1e870992414b4/pstack/skills/principle-make-operations-idempotent/SKILL.md) · [principle-attack-the-premise](https://github.com/cursor/plugins/blob/eb55343ae3a4756eb49fee9367d1e870992414b4/pstack/skills/principle-attack-the-premise/SKILL.md) · [maintain-formal-verification-skill](https://github.com/cursor/plugins/blob/eb55343ae3a4756eb49fee9367d1e870992414b4/pstack/skills/maintain-formal-verification-skill/SKILL.md)

For the retry case, name the state owner, the durable observation that distinguishes committed from pending work, and the effect a second attempt is allowed to produce. Exercise both sides of the consequential interruption boundary and a harmless refactor. Use formal tooling only when it answers a remaining material question.

## Requirements

1. Ship risk-based engineering review in the existing architecture and specialist lanes. Identify ownership and compatibility boundaries, exercise reliability on interruption and retry, use observable correctness and performance controls, and test malformed inputs when the change crosses a trust boundary. Route only the applicable checks. Use the [component inventory](../../arcs/24ts1%20evidence-led-autonomy/pstack-tools.md) for individual dispositions and exclusions.
2. Verify the shipped workflow using the following acceptance case. A shared-state retry or interrupted migration with a broken and a valid implementation. Include a compatible legacy caller, malformed input, a harmless refactor and a known extra-work path.
3. Cover maintainability and architecture through ownership and coupling; reliability through retries and interleavings; security through boundary inputs; accuracy and performance through oracle and cost controls. Try a formal model only if simpler checks miss a consequential case. Use matched inputs and budget when comparing revisions. Record observed results and remaining limits.

### First comparison

Use a local disposable store with two owners and interrupt a write between reservation and completion. Replay the same request and inspect both the durable state and user-visible result. A duplicate effect is a reliability failure even when both calls report success. Exercise a harmless internal refactor with the same public behavior as the false-alarm control. Record which owner protects the invariant and where validation belongs.

## Scope

The owned behavior is the existing architecture reviewer workflow. Implement the capability in its canonical owner and reconcile the installed operating surface. Preserve other project-owned text and use existing evidence records. External integrations, new mandatory gates, automatic commits and publication are excluded. Each inventory entry has one primary wave for disposition.

## Acceptance Criteria

- [x] AC-1: Review distinguishes the invalid retry, boundary or ownership violation from the sound control and identifies its first observable effect. The valid retry converges and preserves previously committed data.
- [x] AC-2: On the quality cases, the reviewer identifies the compatibility or cost regression and distinguishes an observed result from a design concern. The valid refactor survives without a mandated rewrite.
- [x] AC-3: A reviewer can locate the required behavior in the shipped Review wave workflow and reproduce AC-1, AC-2 and AC-4 through its ordinary entry point. Trace how a shipped reviewer selects a material invariant, names its owner and verifies the consequential outcome. Exercise the valid refactor as a control against unnecessary review burden. Existing guidance satisfies this criterion only when source, installed instructions and execution evidence establish the full capability.

- [x] AC-4: The reviewer explains which durable state controls replay and tests both sides of the consequential write boundary. A second successful exit that duplicates the user-visible effect fails. The sound control still passes.

## Tasks

- [x] Map the assigned inventory rows to the existing owner and check the shipped entry point for gaps.
- [x] Freeze the acceptance cases, expected observations and valid controls; record current behavior.
- [x] Implement the missing behavior in the canonical source and reconcile the installed instructions. Trace how a shipped reviewer selects a material invariant, names its owner and verifies the consequential outcome. Exercise the valid refactor as a control against unnecessary review burden.
- [x] Exercise the shipped path, retain actual results and identify unverified conditions. For behavior already present, cite the source and repeatable verification.

## Agent Execution Graph

QA freezes the controls. The workflow owner traces current coverage and fills the gaps. An independent reviewer exercises the resulting Review wave path and checks the evidence against the acceptance criteria.

## Serialization Points

- `.wavefoundry/framework/seeds/214-architecture-reviewer.prompt.md`, `docs/prompts/review-wave.prompt.md`, `.wavefoundry/framework/install/lifecycle-prompts/review-wave.prompt.md`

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
| 2026-11-30 | Readback: make the reviewer identify the durable owner and interrupt either side of the consequential write. Compare the public effect, preserved data, compatibility and work count with sound controls. Update the architecture reviewer and installed review workflow. | Admitted scope and review checkpoints. |
| 2026-11-30 | An independent architecture reviewer ran all eight interruption cases. It found J’s duplicate durable effects and W’s extra scan, accepted Q and refactor R and confirmed matched behavior for both request shapes and malformed input. Five carrier tests passed. | See [comparison evidence](evidence/result.md). |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-11-30 | Trial risk-selected probes at existing architecture, code, QA, performance and security review points. | Planner default based on the operator’s direction to adapt existing skills and protect engineering quality. | A universal checklist encourages box-ticking. Bundling formal tools introduces setup and maintenance costs before a bounded model has demonstrated value. |

| 2026-11-30 | Deliver the capability through the existing workflow and use the trial as acceptance evidence. | Operator requested replanning around implementation. | A successful one-off agent response cannot establish shipped coverage. |

## Risks

A small fixture may reward a rehearsed answer. Judge the observed behavior and include a valid control. Retain inconclusive outcomes and limit claims to exercised cases.

## Session Handoff

Start with the assigned rows in the arc inventory and the existing architecture reviewer workflow.
