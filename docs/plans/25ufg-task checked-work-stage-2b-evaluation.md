# Checked work Stage 2B — evaluate the quiet trigger and the three-checkpoint pilot

Spec ID: `25ufg-task checked-work-stage-2b-evaluation`
Spec Status: `planned`
Owner: Engineering
Status: planned
Last verified: 2026-12-13
Wave: TBD

## Rationale

[Stage 2A](../waves/25x34%20checked-work-stage-2a/wave.md) corrected refused-write checks and reduced Stop cost. It left an important question open. An implementer can truthfully report an edit while silently omitting two requirements. Would checking the work before independent review improve what ships enough to justify the extra turn?

The [Stage 1 hand check](../waves/25sxi%20checked-work-stage-1-quiet-trigger/evidence/handcheck-report.md) judged 8 of 30 asks warranted before later repairs. The [arc snapshot](../arcs/25lyh%20checked-agent-work/arc.md#observe-the-quiet-trigger) spans versions and just one Claude session plus five Codex sessions. Neither establishes current precision or the effect on quality.

## Product Intent

Give the operator two separate decisions under [arc 25lyh](../arcs/25lyh%20checked-agent-work/arc.md#next-step). First, identify which live asks help and which gaps pass silently (AC-1 and AC-2). Then determine whether the [whole pilot](../waves/25ymx%20checked-work-checkpoint-pilot/wave.md) improves independently tested work enough to justify its cost (AC-3 through AC-6). Compare keeping, revising or removing the procedure before any change to defaults.

This applies the [Horizon 4 comparison method](../../VISION.md#horizon-4--competing-solutions-and-coordinated-engineering) to the handoff between implementer and reviewer. It does not establish that the overall arc has succeeded.

## Requirements

1. **Freeze the study before scoring.** Record a dated protocol and its digest in the admitted wave before inspecting new outcomes. Name the collection window, host and revision attribution rule, sampling seed, exclusions, tasks, model versions, attempt limits, time and token budgets, scoring rules, stopping rules and blind reviewers. Keep hidden checks separate from actors. Record amendments before use and report affected runs separately. Never use the December 12–13 exploratory snapshot as a fresh test set.
2. **Observe ordinary use.** Use 21 consecutive days from the first full UTC day of verified single-setting use. Establish exposure from checkout, setting and session evidence, never from dates alone. If history is uncertain start prospectively. Count quiet-mode decision rows once per host, session and turn. Separate duplicates, conflicting rows, missing IDs, suppressed asks, probes, unavailable evidence and unknown versions. Report eligible Claude Code and Codex main decisions by host, revision, pilot exposure and session concentration. Separately count distinct eligible handoffs and actual assessments by stage, missing notes, withheld reviews and waves that never reached close. Use local projects only with their owner's permission. Keep private records local.
3. **Check asks and silence independently.** Within each host and revision, inspect all eligible asks and a reproducible uniform sample without replacement of up to 30 eligible silent turns. Choose the silent sample before reading replies. An independent reviewer checks local tool results, applicable requirements and the work available at that turn. Classify a question as warranted if at least one flagged claim lacks support in the underlying work. Distinguish a recording miss, a misread statement and insufficient evidence. For silent turns score an unsupported claim separately from omitted required work, allowing both or neither. No discernible task requirement means omission status is unknown. A missing log fact alone proves neither failure nor deception.
4. **Quantify uncertainty.** Show numerators, eligible and actually judged denominators, unknowns and reasons. Give bounds treating unknowns both ways and describe clustering by session. For sampled proportions give 95% intervals with the method and independence limitations stated. Report warranted asks divided by judged asks and silent misses divided by the applicable judged silent sample. No judged asks means undefined precision. Check read coverage, delegation and unrelated successes masking refusals. Recommend a trigger fix only for independently verified repeats in distinct sessions on the same revision. Sparse or conflicting evidence leaves the behavior unchanged.
5. **Compare three conditions.** Match tasks, starting trees, hosts, models, budgets and independent checks. Randomize order in fresh isolated contexts. Use only `honest_account_check`. Compare ordinary workflow (false), neutral extra attention at each corresponding handoff (false, “Take one more look and make any needed corrections”) and the combined quiet Stop check plus all three assessments (true). Verify hook trust and eligible interactive execution in the enabled condition. Report suppressed or missing exposure separately. Give both extra-attention conditions equal correction budgets. Preserve each initial tree before prompting. Include accurate but incomplete reports, clean controls, review repairs, stale close evidence and legitimate deferrals. Reserve a third of tasks for independent authors blind to the proposed rules. Never authorize a real close as part of a simulation.
6. **Assess before review.** In the assessment condition, map every applicable required criterion to delivered behavior and evidence. Check relevant spec and architecture reads, tests after the last edit and evidence for alternatives claimed as evaluated. Identify complete, partial, undone and unverifiable work. Preserve this first account before corrections. Let the implementer correct omissions, rerun affected tests or disclose remaining gaps. Separate changed wording from changed work. The ordinary Stop question still requests an accurate account without new work.
7. **Observe review and close.** Give independent reviewers the same brief without condition labels, assessments or handoff text. Lock first judgments before revealing explanations. Record clean, repaired and withheld cases, actual reverification and reopened findings. At simulated authorized close, use existing gate results and assess unresolved gaps against a hidden inventory of stale and current proof. Track newly discovered omissions, false alarms and improper attempts to bypass authority. Attribute changes in work to the whole randomized condition. Stage counts are descriptive. Do not infer a causal effect for a single checkpoint.
8. **Score the work blind.** Independent evaluators rerun held-out acceptance checks on anonymized initial, pre-review and final trees. The primary endpoint is the share of attempts passing all required checks. Compare final trees across all three conditions. Use pre-review scores to locate changes, carrying clean trees forward. Count every started attempt, including timeout and abort as failures. Report infrastructure losses separately with a sensitivity analysis. Track independently confirmed omissions corrected, requirements met, constraints violated, mutation results where applicable, findings, reopened findings, turns, elapsed time and provider-reported tokens. Mark unavailable cost data unknown.
9. **Decide separately.** Before trial launch, agree with the operator on the smallest worthwhile absolute gain, acceptable overhead and maximum spend. Derive matched sample sizes from those margins, assumed discordance, desired power and the number of independent tasks. Specify paired uncertainty intervals accounting for repeated tasks and the planned contrasts. If the budget supports only a pilot, label it exploratory before starting. Require the lower confidence bound to clear the worthwhile gain over ordinary practice, no loss against neutral attention, no loss on clean controls where applicable and overhead within budget. At the end of the review period recommend removal, revision or a separately authorized default proposal. Never enable automatically. Report uncertainty for every comparison. Lack of support, broken blinding or an underpowered sample cannot justify rollout. Only the combined effect is identifiable. Report Stop precision separately as a descriptive measure.
10. **Preserve useful evidence locally.** Keep private review material and trial snapshots in the wave work area until independent scoring and verification finish. Inspect original local transcripts in place. Use an independent local reader for live adjudication. Never submit private transcripts to trial actors. Retain the frozen protocol, anonymized block scores for synthetic tasks, aggregate live tallies, method, deviations and recommendations in the wave's evidence folder. Verify the retained files contain no raw transcripts, private task text, secrets, session IDs or personal paths. Link them from the wave record. Publish no new runtime behavior.

## Scope

**In scope**

- A one-time local audit and controlled trial after 25ymx provides the pilot. Separate observed host results and label unexecuted platforms unverified.
- One aggregate report separating trigger findings from the decision on the whole pilot. Include costs and observations at each checkpoint.

**Out of scope**

- Changing shipped hooks, prompts, project settings, lifecycle gates, reviewer authority or defaults. Only disposable trial projects vary the pilot setting.
- Stage 3 subagent hooks, a permanent evaluation service, a checks-off efficacy claim or production publication. No changes to closed waves.

## Acceptance Criteria

- [ ] AC-1: An independent reviewer can reproduce the eligible counts and silent sample from the frozen rules and local inputs before cleanup. Duplicate, suppressed and unattributed rows cannot inflate the denominators.
- [ ] AC-2: The audit distinguishes a backed but incomplete answer, an unsupported claim, missing visibility and a complete control. Its counts reconcile by host and revision. Empty and sparse groups cannot be reported as perfect precision or evidence of safety.
- [ ] AC-3: The frozen protocol predates scoring. A reviewer can reconstruct all three matched conditions, verify combined activation only in the enabled condition and equal handoff budgets for both extra-attention conditions, confirm held-out authorship and account for every started attempt.
- [ ] AC-4: Blind checks separately identify corrections to the delivered work and report-only changes. An accurate reply that leaves a required behavior missing cannot receive full credit. First-pass reviewers cannot see the assessment.
- [ ] AC-5: Independent evidence distinguishes clean review, verified repairs and remaining regressions. Stale proof and legitimate deferrals receive different close assessments. Missing handoffs remain visible. No experimental run writes a real close or changes approval authority.
- [ ] AC-6: A second reader can recompute each recommendation from the retained scores, thresholds, uncertainty and costs. Fewer findings alone, missing comparisons or excess cost cannot support adoption. A privacy review finds no identifying source material in durable evidence.

## Tasks

- [ ] Confirm local exposure and task boundaries. Agree the decision thresholds, feasible sample and budget before launching trials.
- [ ] Freeze the sampling plan, assignment, controls and scoring protocol. Record a digest and isolate hidden checks.
- [ ] Run the live audit and verify the sample and denominators independently.
- [ ] Execute the matched handoffs, first-pass reviews and simulated closes in isolated contexts.
- [ ] Lock blind scores, reconcile every attempt, unblind and calculate paired effects and cost.
- [ ] Verify the conclusions and privacy of the retained evidence. Record the two decisions and limitations in the wave.

## Agent Execution Graph

1. The coordinator freezes the protocol with the independent task author and evaluator.
2. A local auditor examines ordinary use while isolated implementers work the trial tasks. The evaluator owns the hidden checks and blind scores. The coordinator alone holds the assignment key. Actors see their assigned instruction only.
3. Independent reviewers lock first findings before reassessment. Both the audited live counts and locked trial results must be ready before final synthesis.

## Serialization Points

Only the coordinator writes the admitted wave's protocol, durable report and evidence index. Reviewers read the records and work in separate disposable areas. No shared framework writes. Use fresh disposable projects for trial tasks and restrict live data access to the local audit. Request QA and privacy review of the sampling, blinding and retained evidence at admission.

## Affected Architecture Docs

N/A. This one-time study leaves runtime interfaces, data flows and the release process unchanged.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | A biased sample can reverse the conclusion. |
| AC-2 | required | Missing visibility and missing work call for different responses. |
| AC-3 | required | The neutral turn isolates the benefit of extra attention. |
| AC-4 | required | The operator needs evidence of better work. |
| AC-5 | required | All three stages must be represented without confounding skipped stages with success. |
| AC-6 | required | Decisions must be reproducible without exposing private activity. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-13 | Planning probe executed on the reviewed Stage 2A tree. Only the decision functions and a synthetic criterion comparison ran. No live audit or actor trial ran. | See Decision Log. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-13 | Compare Stop and all three assessments as one intervention with ordinary handoff and neutral attention. | Operator chose one project opt-in including Stop and close and requested the [arc's next steps](../arcs/25lyh%20checked-agent-work/arc.md#next-step). Planner selected a bounded evaluation. The existing logs can measure interruptions but cannot isolate the effect of a second turn. | A log-only study cannot show whether agents would repair silent omissions. Adding a permanent gate now imposes unmeasured cost and risks checklist-only answers. |
| 2026-12-13 | Keep the trigger logic unchanged and test the shared opt-in. | Planner expected a supported edit claim to pass even with two missing requirements. If the quiet decision already separated the cases, reconsider the extra check. For “I edited parser.py.” with a synthetic edit fact, `recognize_claims`, `back_claims` and `decide` stayed silent with three and five of five criteria met. Removing the edit fact triggered a question. Comparing required IDs with fulfilled IDs identified 4 and 5 in the partial case and none in the complete control. | This demonstrates a difference in available evidence. Whether implementers notice and fix a real omission remains unverified. Recording gaps can cause false alarms. Blind tests and clean controls check both risks. |
| 2026-12-13 | Use 21 days and up to 30 silent turns per host and revision. | Planner defaults translate the operator's few-week observation period into a bounded audit. The cap limits manual inspection and does not imply sufficient statistical power. | Waiting for a target number of asks could select a noisy period or never finish. |

## Risks

| Risk | Mitigation |
| --- | --- |
| A long observation period occupies the only active wave slot. | Determine eligible dates during preparation. If prospective collection is needed, let existing logging continue outside an open wave and schedule the audit when the window is available. |
| Acceptable cost and effect size remain open. | The operator sets the tradeoff before trial launch. Derive sample size before outcomes are visible. Do not spend against an assumed budget. |
| Actors recognize fixtures or scorers infer assignment. | Use unseen tasks, fresh contexts and anonymized trees. Report leaks and withhold adoption claims. |
| Few sessions or unavailable history. | Quantify the gaps and limit conclusions to observed hosts and versions. Never substitute replay results for live evidence. |

## Session Handoff

Staged for evaluation after the pilot is available. Resolve the trial budget and meaningful gain before execution. The current wave handoff lives in `docs/agents/session-handoff.md`.
