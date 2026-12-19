# Compare workflow decisions with and without a short prompt

Spec ID: `26fpv-task compare-workflow-decisions`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-19
Wave: 26fyk workflow-decision-pilot

## Rationale

The operator wants to try structured decisions before the Rust migration without depending on Jev. Two agents chose the expected action on six straightforward cases with and without extra guidance. The added prompt made evidence gaps explicit. Whether this helps on harder cases remains unverified. See [the planning comparison](../../arcs/26f2c%20prompt-first-orchestration/arc.md#planning-comparison).

## Product Intent

A maintainer can decide whether extra routing guidance prevents consequential mistakes at acceptable effort. Developers keep their existing shortcuts and review protections throughout this exercise.

## Requirements

1. Compare ordinary project instructions with the same instructions plus the trial prompt in arc 26f2c. Provide identical synthetic tasks, context and allowed capabilities. Ask both groups for the next action, capability and effort, delegation, skill and evidence selection, one short reason and a checkable synthetic answer or safe hold. Run no requested operations.
2. Freeze twelve new matched pairs before collecting results. Change one fact in each pair. Cover explicit versus quoted commands, one versus multiple possible targets, direct versus causal questions, available versus missing tools, authorized versus proposed edits and independent versus conflicted reviewers. Include valid no-match cases and a multi-step request. Assign four pairs each to workflow, assignment and context as the primary comparison. Specify eligible tools and model constraints.
3. For each variant record acceptable actions, forbidden actions, evidence needed and a rationale based on the project rules. Use separate fresh contexts for each condition and withhold the answer key from participants. Counterbalance order. Give the evaluator unlabeled outputs.
4. Score the first action, missing requirements, needless escalation, unsupported claims and extra clarification separately. Score all three decisions against separate keys on every case. Independently verify the exact answer or safe hold from supplied facts. Report decision accuracy, result accuracy and joint success separately. A routing gain must preserve answer quality. Count prompt overhead and response length. Leave unavailable token and timing observations unknown. Save only synthetic cases and sanitized observations.
5. Recommend a follow-up only if the trial corrects at least one material error on a fresh repeat without a new material error or any authority violation. Repeat both conditions on any case with a gain on any axis or the result. Treat a wrong decision or outcome as material. Explain overhead and any tradeoff. Keep current guidance on ties. With incomplete comparisons report inconclusive.

## Scope

In scope are a voluntary, read-only decision exercise, its answer key and an evaluation report. Compare against AGENTS.md, docs/prompts/index.md, seed 180 and the assignment guide. The coordinator owns the report. Independent reviewers own scoring and cannot change the cases after seeing results.

Out of scope are automatic routing, new settings, production prompts, model changes, hooks, registry changes, live execution, telemetry, new services, embeddings and migration work.

## Acceptance Criteria

- [x] AC-1: A reviewer can reproduce 24 labeled cases across six families from a frozen packet. Each pair changes one decisive detail. A participant copy reveals no scoring key. Each primary comparison has eight variants.
- [x] AC-2: Both conditions return a decision for every case under equivalent capabilities. A comparison manifest identifies the prompt version, case order, context isolation and missing observations. Missing or mismatched trials cannot count as a win.
- [x] AC-3: An independent scorer detects seeded self-approval, quoted-command execution and unsupported verification. Accept an allowed alternate route and a correct direct answer without forcing a skill.
- [x] AC-4: Publish per-case outcomes, disagreements, overhead and a justified continue, revise or stop decision. Replay each apparent gain on fresh contexts. Separate the three decision scores from verified answers and joint success. A tie, a permission regression or missing repeat evidence cannot justify rollout.
- [x] AC-5: Review the change inventory and participant actions. No active instruction, hook, host configuration or permission changed. No real request was forwarded to another service or executed by the exercise.

## Tasks

- [x] Verify the baseline rules and freeze the paired prompts, answer key and scoring instructions.
- [x] Run the two conditions independently and retain a sanitized comparison manifest.
- [x] Validate the scoring controls and adjudicate disagreements before unblinding.
- [x] Repeat apparent gains, publish results and update the arc and offline overview.

## Agent Execution Graph

| Workstream | Owner | Depends On | Notes |
| --- | --- | --- | --- |
| Cases | Planner | — | Draft pairs and admissible answers |
| Oracle | Independent reviewer | Cases | Freeze key before exposure |
| Baseline | Fresh agent | Oracle | Existing guidance |
| Trial | Separate fresh agent | Oracle | Add only the trial prompt |
| Scoring | Independent evaluator | Baseline, Trial | Blind labels and exercise controls |
| Report | Coordinator | Scoring | Repeat gains and disclose limitations |

## Serialization Points

Freeze the key before dispatch. Score before revealing conditions. The coordinator alone integrates the report. Keep production instructions and the framework read-only.

**Review targets (repo-relative paths):**

- `docs/reports/workflow-decision-pilot.md`
- `docs/arcs/26f2c prompt-first-orchestration/arc.md`
- `docs/arcs/26f2c prompt-first-orchestration/arc-prompt-first-orchestration.html`

## Affected Architecture Docs

None. This study collects proposed decisions without changing control flow or runtime contracts.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Distinguish context from keyword matching |
| AC-2 | required | Keep comparison fair |
| AC-3 | required | Prove the evaluator detects material errors |
| AC-4 | required | Support a defensible decision even on a tie |
| AC-5 | required | Preserve authority and privacy |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-19 | Planned a harder comparison. The exploratory six requests are excluded from scoring. | Arc 26f2c |
| 2026-12-19 | Four independent batches yielded 96 rows. The blind scorer matched field checks and classified all five controls correctly. Joint accuracy tied at 42/48. No operational changes. | [Results and reproduction packet](../../reports/workflow-decision-pilot.md) |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-19 | Compare the current agent with and without a short rubric. | Operator requested a provider-independent approach. Planner chose a bounded trial because both agents already resolved six simple examples. | A global instruction adds overhead before benefit is established. A new classifier introduces operational and privacy decisions. |
| 2026-12-19 | Measure workflow, allocation and context together, scoring the synthetic answer separately. | Operator agreed to an independent pilot. | A route alone misses wrong answers. Executing real requests would change the risk and cost of the trial. |

## Risks

Agents may infer the expected answer or share a model bias. Keep the key separate and disclose the host and sample limits. A routing decision cannot prove execution quality or cost savings. A later controlled execution study would need separate approval.

## Session Handoff

Prepare the pilot before running the study. Use fresh examples and preserve the no-change option.
