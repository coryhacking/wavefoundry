# Keep authorized work moving while an operator decides

Owner: Engineering
Status: complete
Last verified: 2026-12-01

Record ID: `24ts1-arc evidence-led-autonomy`

## Outcome

An operator can step away and return to completed work, an accurate account of what remains unverified, and only the decisions that still need them. A reviewer can trace an important compatibility claim to the consumer that exercised it. Deliver the selected capabilities through existing Wavefoundry workflows and verify them with representative cases and valid controls. This advances Horizon 4 by testing alternative instructions under the same conditions. [Wavefoundry roadmap](../../../VISION.md#roadmap)

[Tool-by-tool adoption assessment](pstack-tools.md)

## Starting evidence

The coordinator already assigns independent tasks, tracks dependencies and escalates blockers. The implementation prompt tells it to give the operator a concrete decision when an external artifact blocks a gate. The opportunity is to make the next action clear while that answer is pending. Wave `24rdi` supplies a separate review example. Running the released 1.57.0 extractor against two candidate ZIP layouts established which one preserved compatibility. That exercise establishes the value of the check in one case. The effect on interruptions, review time and defect detection remains unmeasured. [Coordinator instructions](../../../.wavefoundry/framework/seeds/180-implement-spec.prompt.md) · [Implementation prompt](../../prompts/implement-wave.prompt.md) · [24rdi review evidence](../../waves/24rdi%20verifiable-first-install/wave.md)

## Where the ideas belong

Prefer the existing role and the point where it makes a decision. The wave coordinator owns continuation and handoff. Guru can trace likely callers with the graph, and the code or QA reviewer selects a consequential consumer and verifies its behavior. The planner can turn a testable uncertainty into a bounded experiment. Review wave can route recurring corrections into its existing Reflect entry. Explain and Pause wave already serve teaching and catch-up requests. Each wave delivers through its named owner and exercises the installed workflow. Add a public skill only if a distinct, repeatable user task remains awkward through the existing entry points.

## Planned waves

Each wave owns the individually linked rows in the [component inventory](pstack-tools.md), including decisions to keep an existing workflow or exclude a tool. Start with coordinator continuation. The order below is recommended; none of these waves needs another wave’s new tooling to begin. Serialize any edits to shared prompts and use each wave’s entering revision for its baseline.

| Wave | Capability to deliver | Deliverable |
| --- | --- | --- |
| [24u7s](../../waves/24u7s%20coordinator-continuation/wave.md) | Keep authorized work moving | The coordinator asks the one necessary question, completes independent work, and stops at the actual authority boundary. |
| [24v48](../../waves/24v48%20evidence-led-planning/wave.md) | Resolve uncertainty before prescribing a design | A planner settles a cheap technical question with evidence and surfaces the product tradeoff that still needs a decision. |
| [24v4a](../../waves/24v4a%20consumer-impact-review/wave.md) | Check the actual consumer of a change | QA and code reviewers identify the affected consumer and produce evidence that distinguishes a compatible change from an incompatible one. |
| [24v4g](../../waves/24v4g%20engineering-quality-review/wave.md) | Exercise architecture and reliability invariants | Architecture and code reviewers can name the invariant at risk, catch a violation and explain the cost of a repair without requiring every specialist on every change. |
| [24v4c](../../waves/24v4c%20workflow-measurement/wave.md) | Measure workflow quality and cost together | Maintainers can tell whether a workflow change improves observed outcomes at a cost worth paying. |
| [24v4e](../../waves/24v4e%20handoff-and-learning/wave.md) | Make a handoff recover the current decision | A fresh contributor can recover the current verdict, its source and the single next action from existing records. |
| [24v4j](../../waves/24v4j%20premise-led-repair/wave.md) | Challenge the premise shared by failed repairs | After two repairs depend on the same explanation, test it directly before another dependent edit. Preserve bounded transient retries. |
| [24vco](../../waves/24vco%20engineering-boundary-decisions/wave.md) | Review ownership, authority and comments in new code | Compare contested designs, verify protected state and preserve useful rationale. |
| [24vcq](../../waves/24vcq%20engineering-principles-in-practice/wave.md) | Make engineering principles discoverable at the decision | Exercise on-demand guidance and delegated handoff on an interrupted operation and a routine control. |

## Quality and completion

Use the same cases and budget for baseline and candidate. Protect decision accuracy with a known failure and a valid control. Select architecture, compatibility, reliability, security and performance probes according to the change. Record missed defects, false blocks, active human interruptions, effort, and untested conditions where relevant. Measure workflow cost across workers and separate observed consumption from estimated savings. Preserve the existing operator-owned gates. Existing behavior counts as delivered when the canonical owner and installed workflow specify it and repeatable acceptance evidence demonstrates it. A baseline run alone is insufficient. The measurement wave delivers a reusable evaluation procedure with a worked example and a held-out case.

## Delivery and closure

The initial six waves passed readiness review, implementation and independent delivery review on 2026-11-30. The operator signed off and all six waves closed. The individual wave records above link to their acceptance evidence and record the current decision after any repair.

The coordinator trials caught an ambiguous publication hold. The handoff trials caught a reader placing Resume ahead of the required repair. Both were corrected and replayed. The performance review also caught conflicting instructions about timing comparisons. The repaired role ran a bounded comparison when authorized and kept an ordinary structural review untimed. Several baseline reviewers already detected the seeded defects. These results establish behavior on the exercised cases. Comparative developer time and token savings remain unmeasured.

The default framework suite ran 13,771 tests across 264 files with 17 skips and passed. Two additional matched checks ran before closure against the baseline at `4a7165fc` and the reviewed instructions. In disposable ticket-lookup projects, both coordinators implemented lowercase prefix support without an operator question and preserved the existing uppercase JSON caller. In separate reservation projects, both architecture reviewers identified a duplicate reservation on replay without being told to test retries. The current reviewer also interrupted the operation on either side of the durable write and distinguished the sound adapter on a fresh database. These single runs establish behavior on these cases. They do not quantify an improvement over baseline.

The operator resumed this arc for wave `24v4j`. Both installed versions corrected the mistaken diagnosis in the matched trial. The revised coordinator also recorded what would disprove its premise before making the fresh consumer check. It respected the retry and evidence limits in both controls. The [trial record](../../waves/24v4j%20premise-led-repair/evidence/result.md) describes what was observed. The operator signed off and the seventh wave closed. Wave `24vco` closed with operator signoff after delivery review. Wave `24vcq` also closed with operator signoff after delivering the [engineering principles index](../../principles/README.md). The [matched trial](../../waves/24vcq%20engineering-principles-in-practice/evidence/result.md) found that an immediate Pause retry converged and an older retry after a different wave’s Pause could replace the newer handoff. Production remediation remains a separate decision.

All nine waves closed with operator signoff. Installed trials demonstrated continuation under a hold, verification at the consumer and recovery of the current decision. Broad developer-time or token savings remain unmeasured. The delayed Pause replay defect, maintenance of release verification paths and a field measurement of operator interruptions remain separate follow-ups.
