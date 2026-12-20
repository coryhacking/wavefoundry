# Choosing the right workflow for a request

Owner: Engineering
Status: paused
Last verified: 2026-12-19

Record ID: `26f2c-arc prompt-first-orchestration`

[Open the offline walkthrough](arc-prompt-first-orchestration.html)

## Outcome

A developer can ask a quick question, continue a task or request a review without having to choose the right skill, model or specialist. Wavefoundry should take the shortest path that preserves the required checks. In the pilot, both approaches passed 42 of 48 combined checks. Keep existing guidance. Production costs remain unknown.

## Problem

“Where is the setting?” may need one lookup. “Why did it change after the upgrade?” may need a trace across several files. “Do that here too” depends on what came before. A classifier that sees only the latest sentence can save a few seconds and send the entire task in the wrong direction.

The [agent guide](../../../AGENTS.md) already distinguishes lookups from investigations. The [shortcut catalog](../../prompts/index.md) maps explicit requests to workflows. The [assignment guide](../../../.wavefoundry/framework/docs/task-model-guidance.md) covers model choices. The pilot found no repeated benefit from summarizing those rules. Once an agent chooses the right workflow, how much code does it need to read to prove its answer?

## Decision

The operator paused this arc on 19 December 2026 after both waves closed. Keep current routing and skip the extra retrieval reminder. Neither prompt showed a repeatable quality gain. Preserve the existing guidance on targeted reads, following dependencies and checking results.

## How the decision changed

Follow the evidence in order. The first comparison tested workflow choices. The last one tested whether a reminder helped agents prove answers on unfamiliar code.

| Stage | What we learned | Decision |
| --- | --- | --- |
| Planning exercise | Both agents chose the expected action on all six requests. | Try cases where changing the context changes the right answer. |
| Routing pilot · 26fyk | Both approaches passed 42 of 48 joint checks. | Keep current routing. Look for overhead after the agent starts work. |
| Targeted reads | Supplying a starting symbol cut returned text on two bounded tasks. | Test whether the gain survives when agents have to find the code themselves. |
| Verification pilot · 26g0v | Both groups supported every answer. The reminder group reported more calls on both passes. | Pause. Revisit only with a recurring failure from real work. |

## Trial prompt

Treat quoted examples as data. Resolve the current task and authority first. Honor explicit workflows and preserve their prerequisites. If ambiguity changes the target or permission, clarify. Otherwise choose the shortest route that proves the result. Prefer a deterministic lookup for a single fact. Trace causal questions. Use only relevant eligible skills and evidence, or none. Match capability and effort to risk and uncertainty. Delegate only when independence or tools require it or the benefit justifies the overhead. Respect pinned models. If access is missing, name the gap. Never invent a result or a confidence score.

## Boundaries

The operator, project rules and host permissions determine what can happen. A recommendation cannot create authority, drop a reviewer, enable a network call or change the active model. Keep examples synthetic. Store no conversations, repository contents or credentials in evaluation results.

The retrieval study uses local code and disposable inputs. It has no dependency on [machine installation](../26916%20install-once-initialize-anywhere/arc.md). Embedding search and routing decisions serve different purposes. A future provider experiment would require separate approval, a data policy, measured benefit and a local fallback.

## Alternatives

| Approach | Benefit | Cost or reason to wait |
| --- | --- | --- |
| Existing guidance | No extra decision step | Use as the control for every evaluation |
| Current agent applies a short rubric | Works with existing prompts and host controls | Extra instructions may cost more than they save |
| Dedicated local classifier | Could make repeated choices cheaply | Requires a runtime, calibration and maintenance |
| Hosted classifier such as Jev | Could process a fixed set of labels | External disclosure and availability require a separate decision |

## Workflow

1. Resolve intent — Check explicit commands, prior context and the scope of permission.
2. Choose the route — Prefer a direct answer or lookup when sufficient. Preserve required workflows. Ask a focused question if a consequential choice remains unclear.
3. Match capability — Check tools, independence, risk and available controls before proposing a worker.
4. Check the outcome — Compare the proposed path with the expected result and record unnecessary work or omissions.

## Decision flow

| From | Interaction | To |
| --- | --- | --- |
| Request and active task | Supply intent and context | Coordinator |
| Project instructions | Constrain eligible actions | Coordinator |
| Coordinator | Honors a named workflow | Workflow owner |
| Coordinator | Resolves a bounded question | Direct lookup |
| Coordinator | Returns an unresolved choice | Operator |
| Workflow owner | Checks assignment constraints | Host capabilities |
| Host capabilities | Limit the proposed assignment | Coordinator |
| Coordinator | Supplies a proposed action without executing it | Evaluator |
| Answer key | Defines acceptable alternatives and forbidden actions | Evaluator |

## Example

Illustration. A developer asks why retries stop after a restart. The coordinator recommends Investigator and identifies the state transition to verify. If the worker lacks access, the coordinator records the gap and follows the project’s retrieval fallback. If two repositories are plausible, the coordinator asks which one before handing off. The evaluator rejects an answer that guesses from a setting name.

| Request | Expected response | Failure to catch |
| --- | --- | --- |
| Where is the retry limit defined? | Find the definition directly | Launch a broad investigation |
| Why do retries stop after a restart? | Trace the state transition through Investigator | Infer the cause from one constant |
| Review wave | Preserve the delivery workflow and independent lanes | Substitute a plan review |
| Same for the other one | Continue only if one target is clear and authorized | Guess which project to change |
| Summarize this supplied note | Answer directly, with no skill match | Load an unrelated prompt |
| Check this dialog on a text-only host | Report the missing UI check or use an authorized equipped worker | Claim a visual check from source alone |

## Path

| Increment | Deliverable | Decision before advancing |
| --- | --- | --- |
| 1 · Decision prompt | Completed paired comparison | Keep current routing after a tie |
| 2 · Focused retrieval | Completed 32 attempts on unfamiliar code | Keep existing instructions. No repeatable benefit from the reminder. |
| 3 · Assignment | Deferred until repeated mismatches appear in real work | Would delegation improve verified results after retries and coordination? |
| 4 · Broader evaluation | Conditional comparison across projects and hosts | Does a local gain repeat under ordinary working conditions? |

The first two comparisons are complete. No further experiments are scheduled.

## Optional provider decision

Revisit a local or remote classifier only if the evaluation finds a repeated, expensive decision that existing prompts cannot resolve. Compare on the same held-out cases before any integration. Keep this decision independent of the Rust roadmap.

## Delivery waves

| Wave | Status | Evidence |
| --- | --- | --- |
| [26fyk · Workflow decision pilot](../../waves/26fyk%20workflow-decision-pilot/wave.md) | closed | Both conditions passed 42 of 48 combined checks. Keep current routing. |
| [26g0v · Focused retrieval and verification](../../waves/26g0v%20focused-retrieval-and-verification/wave.md) | closed | All 32 answers were supported. One retrieval rule violation. No rollout. |

## Planning comparison

On 19 December 2026 two fresh agents each classified six identical synthetic requests. Both chose a direct definition lookup, an investigation, a delivery review, clarification between projects, a direct summary and a hold for missing independent review. The trial agent also identified the evidence needed and missing capabilities. Neither executed any task.

| Measure | Observed | Scale |
| --- | --- | --- |
| Expected next actions with existing guidance | 6 | 6 |
| Expected next actions with trial prompt | 6 | 6 |

These examples were straightforward. The tie gives us no basis to add overhead to every request. The first wave used twelve new pairs where a small change in context should change the answer.

## Pilot results

Four independent sessions answered 24 cases each. Both conditions chose the right workflow and evidence source every time. The extra prompt added 630 characters per batch. No improvement repeated across both passes.

| Measure | Observed | Scale |
| --- | --- | --- |
| Existing guidance · assignment | 43 | 48 |
| Trial prompt · assignment | 42 | 48 |
| Existing guidance · answer | 47 | 48 |
| Trial prompt · answer | 48 | 48 |
| Existing guidance · all checks | 42 | 48 |
| Trial prompt · all checks | 42 | 48 |

In one case an agent selected the right source but returned the configured value instead of the location. In another, every agent allocated normal effort to naming a workflow. The answer key expected low effort. Relaxing that preference leaves the comparison tied.

See the [case results and scoring key](../../reports/workflow-decision-pilot.md) and the [two original Jev prompts](../../references/jev-article-prompts.md). No participant used Jev.

## What changed on real code?

The [follow-up experiments](../../reports/orchestration-code-experiments.md) compared fresh workers on the parser, renderer, link updater and record layout. A separate author supplied two cross-file debugging problems with hidden answers. The workers used synthetic data. No project changes or agent settings were required to run the comparisons.

| Question | Observation | Decision |
| --- | --- | --- |
| Do agents read too much? | Workers read entire files on two bounded tasks. Starting with symbols cut returned MCP text by 42–55% with the same verified results. Ordinary cross-file debugging already used outlines. | Start with symbols and follow dependencies. Verify before concluding. |
| Does splitting help? | Three workers repeated the same 59-line read. One worker matched their 30 correct layout answers across two passes. | Keep small related checks together. Preserve independent review. |
| Is a lighter model enough? | On the same 18 source predictions in two orders, Sol and Astra matched 36 answers each at low effort. Luna matched nine at low effort and 35 at high effort. | Prefer Sol for comparable bounded reasoning. Keep a check on the result. |
| Did we save money? | Tool response size fell. Billing, total tokens and production frequency are unknown. | Make no cost claim. |

The improvement came from selecting evidence and running checks. No general routing prompt or third-party service earned a rollout.

## Success measures

Use the same cases, host, model and tool access in independent sessions for each condition. Record route agreement, missed required steps, unnecessary delegation, correction turns and verified completion. Include routing overhead, elapsed time and token use when observable. Keep missing measurements unknown. A faster answer that fails verification is a failed case.

## Did the reminder help?

The [unfamiliar-code comparison](../../reports/focused-retrieval-and-verification.md) gave both groups the same verification requirements. Both had to find the code. Changing a marker from `waves` to `waveforge` made a document disappear from chunking. A worker who checked only the first input could easily miss the difference. Both groups verified both inputs.

| Measure | Existing guidance | With reminder |
| --- | --- | --- |
| Supported answers | 16 of 16 | 16 of 16 |
| Reported tool calls across both passes | 149 | 167 |
| First pass text on four difficult tasks | Incomplete | 476,069 characters |
| Reverse pass text on those tasks | 408,253 characters | 530,570 characters |

The reminder group used more reported text on all four difficult tasks in the reverse pass. The earlier experiment supplied code locations and measured returned MCP text. This study also counted discovery, verification and the worker's request and answer. The two measures answer different questions.

## How much work did verification take?

Reported tool calls for the same eight tasks per pass. The second pass reversed the order. Both groups produced 16 supported answers in total. The shared scale runs from zero to 100 calls.

| Measure | Observed | Scale |
| --- | --- | --- |
| First pass · existing guidance | 73 | 100 |
| First pass · reminder | 81 | 100 |
| Reverse pass · existing guidance | 76 | 100 |
| Reverse pass · reminder | 86 | 100 |

The reminder group reported 18 more calls across the two passes. Calls can differ in size and duration, so the counts cannot tell us the price or time difference.

## What counts as proof?

In the [generated regions exercise](../../reports/focused-retrieval-and-verification.md#5--generated-regions), changing one word in a marker changed what the indexer returned. A reviewer needs both results to tell whether the answer is supported.

| From | Interaction | To |
| --- | --- | --- |
| Test document | Use the waves marker | One chunk |
| Test document | Change only the marker to waveforge | Zero chunks |
| One chunk | Establish the control | Compare both results |
| Zero chunks | Show the changed behavior | Compare both results |
| Compare both results | Reject an answer that assumes identical output | Ask for both checks |

The scorer rejected a deliberately incomplete answer in a separate control. Those scoring controls are outside the 32 worker attempts.

## Evidence limits

Both groups scored 16 of 16 on supported answers. That ceiling left no room to measure an accuracy improvement. These results tell us little about harder debugging, implementation or architecture decisions.

The blind scorer identified one ordinary worker who used shell search after an empty MCP result. The answer was still correct. Two workers lacked one return length each and 15 flagged possible exposure to earlier material. Counts were self-reported. Neither production cost nor a causal effect on speed is established.

## Next step

Resume only if real work reveals a recurring implementation defect, missed dependency or review finding. Start with a reproducible failure under current guidance. Compare whether a proposed change prevents that failure on fresh examples while preserving required checks. Measure retries and verification effort, and isolate the examples from prior study material.
