# Measure workflow quality and cost together

Spec ID: `24v4d-enh compare-workflow-evidence`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-11-30
Wave: `24v4c workflow-measurement`

## Rationale

Fewer questions, lower latency or a larger savings estimate can conceal wrong results, transferred work, or unmeasured costs.

## Product Intent

Maintainers can tell whether a workflow change improves observed outcomes at a cost worth paying. AC-1, AC-2 and AC-4 test this outcome. The comparison advances Horizon 4 of the project roadmap. [Arc and sequencing](../../arcs/24ts1%20evidence-led-autonomy/24ts1-arc%20evidence-led-autonomy.md)

### Intent behind the upstream guidance

**Know what would change a decision before measuring.** The benchmark checklist starts with the claim someone intends to make. Explain the Number asks what the run actually counted, what limits the result, and whether noise or skipped work could explain it. The blinded evaluation playbook adds a way to separate the quality of an answer from the identity of its author. [benchmark-checklist](https://github.com/cursor/plugins/blob/eb55343ae3a4756eb49fee9367d1e870992414b4/pstack/skills/benchmark-checklist/SKILL.md) · [principle-explain-the-number](https://github.com/cursor/plugins/blob/eb55343ae3a4756eb49fee9367d1e870992414b4/pstack/skills/principle-explain-the-number/SKILL.md) · [eval](https://github.com/cursor/plugins/blob/eb55343ae3a4756eb49fee9367d1e870992414b4/pstack/skills/poteto-mode/playbooks/eval.md)

Predeclare the decision threshold. Verify that both arms completed comparable useful work. Keep run counts, spread and any observed limiter beside the estimate. Include a deceptively fast run that omitted required work. The method must let the maintainer say the result is inconclusive.

## Requirements

1. Deliver a reusable maintainer evaluation procedure through the existing performance-review guidance. Specify inputs, paired execution, scoring, tolerances, effort and output format so another maintainer can rerun it on a different case. Separate observed cost and quality from estimated savings. Use the [component inventory](../../arcs/24ts1%20evidence-led-autonomy/pstack-tools.md) for individual dispositions and exclusions.
2. Verify the shipped workflow using the following acceptance case. Use a correct control and a wrong-but-green candidate, plus a performance workload with a known regression. Record comparable workload, revision, repetitions, environment, worker effort and unavailable measurements.
3. Define the comparison rule and tolerances before observing results. Track representative latency and a tail statistic where the sample supports it. Keep machine setup and hosted spending optional. Use matched inputs and budget when comparing revisions. Record observed results and remaining limits.

### First comparison

Use a fixed local workload, a correct candidate and an incorrect candidate with a green summary. Keep the outcome labels with the scorer. Pair baseline and candidate runs on the same inputs and alternate order. Include a known extra unit of work so the evaluator can attribute a cost change even when wall-clock noise obscures it. Report per-case verdicts, work counts and unavailable cost data separately.

## Scope

The owned behavior is the existing performance reviewer workflow. Implement the capability in its canonical owner and reconcile the installed operating surface. Preserve other project-owned text and use existing evidence records. External integrations, new mandatory gates, automatic commits and publication are excluded. Each inventory entry has one primary wave for disposition.

## Acceptance Criteria

- [x] AC-1: The comparison reports both false blocks and missed defects. Reversed or anonymized variant labels do not change the scoring rule.
- [x] AC-2: The report surfaces the performance regression and observed variation, separates measured cost from estimated context avoided, and explains when the result is inconclusive.
- [x] AC-3: A reviewer can locate the required behavior in the shipped performance review workflow and reproduce AC-1, AC-2 and AC-4 through its ordinary entry point. Ship one worked example and a reusable procedure referenced by the performance reviewer. Have a second reader use the procedure on a held-out case and compare their verdict to the frozen oracle; record uncertainty and coverage limits. Existing guidance satisfies this criterion only when source, installed instructions and execution evidence establish the full capability.

- [x] AC-4: A fresh maintainer rejects a faster arm that skipped required work and withholds a winner when variation obscures the effect. The report preserves the predeclared decision rule, completed work and uncertainty.

## Tasks

- [x] Map the assigned inventory rows to the existing owner and check the shipped entry point for gaps.
- [x] Freeze the acceptance cases, expected observations and valid controls; record current behavior.
- [x] Implement the missing behavior in the canonical source and reconcile the installed instructions. Ship one worked example and a reusable procedure referenced by the performance reviewer. Have a second reader use the procedure on a held-out case and compare their verdict to the frozen oracle; record uncertainty and coverage limits.
- [x] Exercise the shipped path, retain actual results and identify unverified conditions. For behavior already present, cite the source and repeatable verification.

## Agent Execution Graph

QA freezes the controls. The workflow owner traces current coverage and fills the gaps. An independent reviewer exercises the resulting performance review path and checks the evidence against the acceptance criteria.

## Serialization Points

- `.wavefoundry/framework/seeds/212-performance-reviewer.prompt.md`, `docs/prompts/review-wave.prompt.md`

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
| 2026-11-30 | Readback: give a maintainer a reusable paired comparison and worked example. Test the rule on hidden labels, missed defects, false blocks, skipped work and inconclusive timing. Update the performance reviewer and installed Review wave entry point. | Admitted scope and review checkpoints. |
| 2026-11-30 | Independent reviewers counted missed defects and false blocks, found four duplicate checks and withheld a speed winner for equivalent variants. The held-out reader rejected the arm completing 48 of 60 items and withheld a noisy 0.25% speed claim. Fresh entry-point and role links resolved the procedure. | See [comparison evidence](evidence/result.md). |
| 2026-11-30 | Delivery review found the installed agent body excluded all latency benchmarks. The repaired seed, role and agent body now permit bounded matched measurements for an authorized comparison and retain structural review for routine work. Both role links resolved, and all 20 reviewer carrier tests passed. | Admitted scope and review checkpoints. |
| 2026-11-30 | The repaired installed agent body exercised the authorized paired measurements, finding a 49.83% median saving for L versus E and an inconclusive L/T comparison. Its ordinary structural control counted row visits and reported complexity without claiming measured latency. Fresh specialist reverification is in progress. | Admitted scope and review checkpoints. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-11-30 | Compare baseline and candidate on matched workloads using an existing fixture and blind scoring where judgment matters. | Planner default based on the operator’s direction to adapt existing skills and protect engineering quality. | Aggregate estimates alone hide false positives. A mandatory live model matrix imposes cost on every wave. |

| 2026-11-30 | Deliver the capability through the existing workflow and use the trial as acceptance evidence. | Operator requested replanning around implementation. | A successful one-off agent response cannot establish shipped coverage. |

## Risks

A small fixture may reward a rehearsed answer. Judge the observed behavior and include a valid control. Retain inconclusive outcomes and limit claims to exercised cases.

## Session Handoff

Start with the assigned rows in the arc inventory and the existing performance reviewer workflow.
