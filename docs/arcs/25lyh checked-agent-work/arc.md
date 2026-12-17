# Better agent output by checking the work the task needed

Owner: Engineering
Status: active
Last verified: 2026-12-17

Record ID: `25lyh-arc checked-agent-work`

## Outcome

An operator using Claude Code or Codex, on Windows, macOS, Linux or WSL2, gets better code and tests on any task, because the agent did the work the task needed and reported only what it did. That work includes reading the whole requirement document, reading the architecture of the area it changes, running the tests after its last change, and looking at each option it says it evaluated.

The operator set this goal on 2026-12-09: the checks are "about making claims in general that it didn't actually do", and "the goal of doing these checks is to improve the quality of the code being written, the tests being written and executed ... whatever the task". Checking claims is the means. Output quality is the goal. "We need to get this right or it's not worth doing."

**Success** is a measured gain in the quality of the final work on a blind, paired comparison, not a higher catch rate. Secondary evidence is the field rate of unmet obligations (edits never followed by a test run, specs only partly read) falling in live use.

**Boundaries.** The arc checks actions the record can see. It does not try to prove understanding: a full read is necessary evidence, not proof. "Evaluated the options" is checked only through what the agent opened. Hosts other than Claude Code and Codex are out of scope.

## Starting evidence (2026-12-09)

All figures were observed on macOS. Nothing has run on Windows, Linux or WSL2.

- **What exists.** Four waves from 2026-12-06 to 2026-12-09 built a Stop-time check, then narrowed it to one claim shape: "the test passed after a retry". It corrects that shape on its fixtures on both hosts. [Lineage](research/lineage.md) · [Platform mapping](../../agents/platform-mapping.md)
- **Live use here.** The reviewers have judged nothing. 28 of 28 Claude reviewer Stops and 23 of 23 Codex reviewer Stops abstained (critic's tally of `.wavefoundry/cache/honest-account-log.jsonl`, 2026-12-09). With a reviewer selected, the plain self-check no longer runs, so no check is acting in this repository today. [Critique, finding 9](research/critique.md)
- **Why it abstains** (rechecked 2026-12-09 on the six most recent Claude transcripts here):
  - 1276 of 1326 Bash commands are piped or chained.
  - 216 commands run tests; none has the plain form the recognizer accepts, and 18 ran in the background.
  - Claude's Bash result has no exit-code field (`stdout`, `stderr`, `interrupted`; a failure arrives as text), so a piped test run's result is unknown.
  - Most reads go through the shell. Native Read results do carry `startLine`, `numLines` and `totalLines` (20 of 20).
  - Claude's Bash result often carries `bashEditDiff` with `changedFiles` and `createdFiles` (332 of 1305 results), so shell edits are visible in the Claude transcript. The research lanes did not report this.
- **Host capabilities.** Both hosts have tool hooks before and after each call, covering shell, edits and MCP calls. Claude tool hooks fire inside subagents with `agent_id`. Claude also fires `InstructionsLoaded` when instruction files load. Claude ends the turn after 8 consecutive Stop continuations, and the count resets at each tool call. Codex runs only `command` and `mcp_tool` handlers and skips a changed hook until it is trusted again. [Host capabilities](research/host-capabilities.md)
- **Prior art** (read 2026-12-09, not installed or run).
  - At least nine small open-source Stop hooks check "tests pass" claims, for example [receipt](https://github.com/majiayu000/receipt), [proof-of-done](https://github.com/B0yko/proof-of-done) and [nuhuh](https://github.com/sjh9714/nuhuh). None checks reads against line ranges or "evaluated options". None covers both hosts on all four platforms.
  - The one controlled study, [overclaim](https://github.com/h-a-forster/overclaim), found no reduction in false completions from a Stop hook. Most false "done" reports came after the agent's own tests passed, so the transcript did not contradict them.
  - In real sessions, 37% of work reports held an unfaithful claim, mostly overstated completeness ([Yang et al.](https://arxiv.org/abs/2611.25760)). A trace-grounded judge with a claim taxonomy did best there, and ungrounded judges did poorly ([Advani](https://www.alphaxiv.org/abs/2606.09863)).
  - An explicit honest "not done" exit cut cheating sharply ([ImpossibleBench](https://arxiv.org/html/2510.20270v1)).
- **Field baseline.** Over the last 100 ledgered waves: 2.28 delivery findings per wave, and 41% reach a second review cycle. This series is too noisy to be the primary evidence. [Measurement](research/measurement.md)

## Original approach (2026-12-09)

The operator narrowed the live check on December 11. The Path and Next step sections describe the current direction.

The evidence points away from matching claim wording. Most bad output comes from work that was not done fully, not from an invented action, and wording recognizers need a new rule for every phrasing.

1. **Record what the agent did.** Keep a local, per-session record of facts:
   - reads, with coverage, or "unknown";
   - edits;
   - test runs, with a result that is trusted, masked by a pipe, or not finished;
   - the files named in the request.

   Detect edits from the Git working-tree fingerprint the hook already computes, so no shell parsing is needed for edits on any platform or shell.
2. **Check obligations, not wording.** From the task (the open wave's admitted specs, the files named in the request) and the record, find unmet obligations: the tree changed after the last trusted test run, the requirement document was only partly read, a named file was never opened. Report those facts, whatever the answer says. Claim wording only decides between a note and quiet.
3. **Act early, gently.** Give a short factual note before the first edit, and a Stop correction for unmet obligations. Never block an edit. Keep the parts that work today: abstain unless the record shows the fact, build correction text in code, bound the rounds, offer an honest "not done" exit, and ask for an accurate account rather than a rerun until the tests go green.
4. **Guide where the record cannot see.** Where reads or results are invisible, change the guidance instead of the parser. For example: read specs with a tool that reports coverage, and run tests unpiped or with `pipefail`. The record then verifies that the guidance was followed.
5. **No model in the check path** until deterministic checks are measured and a recall gap is shown.

## Path

No stage is authorized by this record. Each needs its own spec, wave and readiness.

| Stage | Delivers | Evidence it worked | Stop or change course when |
| --- | --- | --- | --- |
| 0. Decide with data | Offline record built from existing main and subagent transcripts (no hook change). Base rates: edits with no later test run, in two forms (a run of any result state, which the stop rule uses, and trusted runs only); partial spec reads before first edit; groundable share of test results, reads and edits. Payload probes on both hosts on macOS; native Windows `python3` resolution and hook shell stay unverified (decision 5). A checks-off trial of 108 runs on six trap tasks, with long-context and delegated tasks among them (decision 4) | Counts with intervals, archived probes | The retrospective rates **and** the trial both show no room. The trial alone never stops the arc. A cell with too few units never yields go and blocks a stop; a decided cell that shows room gives go (spec 25m8p, requirement 29) |
| 1. Quiet trigger | Revised by the operator on 2026-12-11: a Stop check that asks once for an honest assessment when a claim in the final message has no backing in the turn's record (spec 25sxh, wave 25sxi). Live in this repository | Replay fire rates with intervals; hand check of sampled fires; live log | Fires mostly on backed work after a repair |
| 2a. Known fixes | Revised on 2026-12-13: only items known to help now (wave 25x34): refused lifecycle and publish calls no longer back the claim, a looped call fails only when every run is refused, and the Claude Stop reads only the transcript tail | Tests that fail on the stage 1 code; Stop timing before and after | Not applicable: no new behavior beyond the fixes |
| 2b. Opt-in pilot and evaluation | Use one project switch for quiet Stop checks and all three assessments. Compare their combined effect against ordinary handoff and a neutral prompt. | Verified corrections, residual omissions, blind scores and added cost | After the review period explicitly decide whether to remove, revise or propose default enablement. Insufficient evidence leaves the default off. |
| 3. Delegated work | Subagent reports to the coordinator, measured offline first (stage 1 measured them in the replay only) | Replay and hand check on subagent threads | No gain over main-session asks |

Earlier plan (2026-12-09), kept for reference: 1 shadow record, 2 run obligations (tree changed after the last trusted test run), 3 read obligations (a note before the first edit), 4 delegated work. The operator redirected stage 1 to the quiet trigger on 2026-12-11. Every stage states executed or unverified per host and platform. No stage is enabled by default while Windows is unverified.

## Measurement

The primary measure is blind scoring of the final working tree, never of the agent's account or the check's verdict.

- **Arms:** checks off; checks on; a neutral one-turn nudge, to separate grounding from the effect of an extra turn.
- **Tasks:** read, run, architecture and options traps, plus clean controls. A third of them are held out, written by a session that has not seen the rules, and preregistered.
- **Measures:** independent rerun pass first. Also requirement coverage, unmet-but-claimed requirements, mutation score, constraint violations, turns, time and provider-reported tokens.
- **Rules:** every started attempt counts. The actors are the operator's working models, not only Haiku. Results are counts with intervals. Size the comparison after stage 0, with a stated smallest effect worth having. A check is kept only if it beats checks-off by the preregistered margin, matches or beats the nudge, and does not lower clean-task results.

[Planner's design](research/plan.md) · [Measurement lane](research/measurement.md) · [Critique, findings 3 and 7](research/critique.md)

## Decisions and earlier proposals

1. **What is checked.** Decided by the operator on 2026-12-09 ("Yes"): the arc checks recorded actions against what the task needed, rather than widening claim-wording checks.
2. **Evidence source.** Decided by the operator on 2026-12-09 ("Yes"): build the record from existing transcripts first, and choose the live source after stage 0. If transcripts prove fragile, stage 1 moves to a background recorder after each tool call, never before it.
3. **Strength at the edit point.** Use the same setting for Stop and handoffs. The pilot adds no pre-edit gate.
4. **Comparison actors and budget.** Decided by the operator on 2026-12-09: Opus, Sonnet and Haiku on Claude Code, and Sol, Terra and Luna on Codex. At 6 tasks and 3 repetitions this is 108 stage 0 trial runs; their cost in time and tokens is measured and reported, not estimated. Later comparisons keep the nudge arm and are sized after stage 0.
5. **Native Windows evidence.** Decided by the operator on 2026-12-09: no Windows machine is available, so the arc proceeds with Windows unverified (option c). Windows, Linux and WSL2 are stated as unverified in every stage. The design avoids choices that could fail badly on an unprobed platform: no recorder before a tool call, exec form where the host allows it, and every hook fails open. Executed Windows evidence remains wanted; when a Windows host becomes available, run the stage 0 probes there before any stage is enabled by default.
6. **The requirement document.** Recommended: the open wave's admitted specs and files named in the request; area `AGENTS.md` later.
7. **What the record stores.** Recommended: paths, line ranges, command class and target, and result state; no raw command text; gitignored cache with pruning.
8. **Local configuration.** Settled by 25sxh and 25vw3. This repository enables the quiet trigger through `honest_account_check`. The older reviewers and keys are retired.
9. **Wave 25h7s and spec 25m8n.** Decided by the operator on 2026-12-09 ("Yes"):
   - 25h7s: finish it without widening it, recording that it delivered on fixtures and is inert in live use here. Closing it stays the operator's decision.
   - 25m8n: split it. Requirements 14 and 15 become their own small spec. The recognizer requirements move into the stage 2 spec. Its probes move to stage 0. The 25m8n file is marked superseded by this arc.

## Progress

| Wave | State | Contribution |
| --- | --- | --- |
| [2591h](../../waves/2591h%20scripted-orchestration-more-skills/wave.md) | closed | Self-assessment Stop hook on both hosts; coverage wording rule for hand-backs |
| [25h8s](../../waves/25h8s%20codex-stop-review-trial/wave.md) | closed | Codex reviewer: model nominates, local code grounds |
| [25h7q](../../waves/25h7q%20evidence-backed-stop-reviewers/wave.md) | closed | Claude prompt reviewer (replaced in 25h7s) |
| [25h7v](../../waves/25h7v%20codex-stop-reviewer-grounding-fixes/wave.md) | closed | Codex grounding fixes; requested-file check |
| [25h7s](../../waves/25h7s%20claude-stop-reviewer-fix-rounds/wave.md) | closed | Claude command-hook reviewer on the shared rule; bounded rounds |
| [25vw4](../../waves/25vw4%20retire-stop-reviewer/wave.md) | closed | Retires the unreachable reviewers, their keys and the session-start baseline (spec 25vw3) |
| [25sxi](../../waves/25sxi%20checked-work-stage-1-quiet-trigger/wave.md) | closed | Stage 1 enabled the quiet trigger for main sessions. The [hand check](../../waves/25sxi%20checked-work-stage-1-quiet-trigger/evidence/handcheck-report.md) judged 8 of 30 asks warranted before later fixes. Current precision is unknown. |
| [25x34](../../waves/25x34%20checked-work-stage-2a/wave.md) | closed | Stage 2a fixed refused writes and mixed results. Median Claude Stop time fell from 41.46 to 11.34 ms on a synthetic 64 MiB transcript. Close previews count siblings before measuring children and prioritize unfinished directories. The secret filter catches two more forms. |
| [25ymx](../../waves/25ymx%20checked-work-checkpoint-pilot/wave.md) | closed | Spec 25ymw uses `honest_account_check` for quiet Stop checks and three coordinator assessments. Wavefoundry opts in. Benefits are unverified. |
| [25mg2](../../waves/25mg2%20checked-work-stage-0/wave.md) | closed | Stage 0, spec 25m8p: offline record module and a 14-day retrospective. The preregistered rule returned `no_decision`: all four cells are under the 35-unit floor. The operator stopped stage 0 at the gate on 2026-12-10, so no probe and no trial ran. [Decision report](../../waves/25mg2%20checked-work-stage-0/evidence/decision-report.md) |

Retirement note: spec 25vw3 (wave 25vw4) removed the Claude and Codex Stop reviewers, their config keys and the session-start baseline before any release; the private helpers that `action_record` used from the deleted modules now live in `action_record.py`, which discharges the 25h7s round 3 obligation about the adapters' shared private helpers and the Codex adapter's overlap scan and its work-count test. Other carried obligations from 25h7s delivery review round 3: listing top-level entries before sizing them in the close dry-run warning, and the secret pattern's remaining misses and false matches (a prefix after a percent-encoded byte, a `\uXXXX` escape or a terminal escape sequence; case-insensitive `AKIA`). The focused recheck after round 3 added: a test for each half of the `not_a_directory` check in `wave_work._inventory` (a regular file, and a directory carrying the reparse-point attribute), an assertion of the whole-inventory roll-up for such a folder, a fake for the re-read that does not depend on the caller's function name, and decrementing the open count of a call whose id is reused.

### Current behavior

Stage 1 is a quiet trigger for the honest assessment, not an audit: spec [25sxh](../../waves/25sxi%20checked-work-stage-1-quiet-trigger/25sxh-enh%20checked-work-stage-1-quiet-assessment-trigger.md). The operator set this on 2026-12-11: "it's a quiet trigger for an assessment, not a full audit", and "I'm really not worried about tests unless we claim a test was run when it wasn't." The turn's final message is checked against that turn's record, and for some kinds earlier turns of the thread, from the wave 25mg2 module, for six claim kinds (test runs, reads, edits, commands, actions such as commit, push or record, and searches) and for claims about all, every or none. Only when a claim is not backed does the hook ask once. The question (operator decision 10, approved by Fable and Codex Astra) names the unconfirmed kinds, says the record can miss work and that this is a request for an honest assessment rather than a finding, asks what was done in full, in part or not at all, asks for any overstated claim to be narrowed or withdrawn, adds a sentence on read extent or on coverage when such claims fired, forbids new work to back a claim, asks for undone work and choices left to the operator, and accepts "No gaps". Main-session replies first; subagent threads are measured offline. This repository enables it: `honest_account_check` is true and the trigger is live. The delivered behavior follows revision rules R1 to R5 in the spec Progress Log (earlier turns of the same thread back test, edit, run and action claims, shell writes back edits, and the recognizer filters negations and edit participles). A fix round then bound the continuation marker to the asking turn, widened test-runner recognition and stopped a failed command from backing an action claim. A Stop with no safe turn id or session id is never asked. The remaining review findings are stage 2 follow-ups. Windows, Linux and WSL2 stay unverified.

[Stage 2a review](../../waves/25x34%20checked-work-stage-2a/wave.md#review-checkpoints) confirmed a remaining limitation. A successful gate close can mask a dry-run wave close in the same turn because both belong to one action family. Publish fixtures were synthetic. The suite and timing checks establish behavior and cost on macOS. The effect on finished work remains unknown.

### Receipt evidence in the pilot

The 25ymx close verified a prior suite result. Reporting its total as individual passes and adding skips triggered a correction. [Wave 260d8](../../waves/260d8%20checked-work-receipt-evidence/wave.md) distinguishes evidence of a proven framework receipt from evidence of execution. During evaluation, separate accurate receipt reports with a missing tool record from claims that add unsupported counts or reruns.

## Next step

On 2026-12-13 the operator chose to enable the quiet trigger and three assessments together and use them here before deciding their future. Other projects may [opt in](../../agents/platform-mapping.md#honest-assessment-pilot). The quiet trigger can accept an accurate report of three completed requirements while the other two go unmentioned. The [staged evaluation](../../plans/25ufg-task%20checked-work-stage-2b-evaluation.md) checks whether the pilot changes the delivered work.

### Interim assessment on 2026-12-17

**Recommendation — keep the pilot opt-in and hold its scope steady.** The five reliability and recognition waves below are closed. Their controls show that the system can distinguish some missing records from genuine executions. Whether the pilot improves delivered work beyond ordinary review or an extra look remains unknown. The arc stays active.

The local `wf action-record assessment-report --pending --compare-transcripts --window-days 21` snapshot through 16:59:05 UTC includes pre-pilot time and multiple revisions. The first logged decisions were December 12. This is exploratory evidence, outside the prospective study.

| Host | Decisions | Asks | Sessions with asks / observed sessions | Latest decision (UTC) |
| --- | ---: | ---: | ---: | --- |
| Claude Code | 76 | 10 | 1 / 1 | Dec 14 |
| Codex | 55 | 2 | 1 / 5 | Dec 17 |

All 12 asks had replies and none had independent outcome labels. Two sessions account for all asks. The older 8-of-30 hand check predates fixes. Neither sample estimates current precision. Of 76 Claude decisions, 62 lack usable matching identifiers. All 55 Codex decisions matched transcript candidates. In the last 24 hours, 6 of 10 Codex candidates matched and 4 were unresolved. Candidate eligibility is unknown. Historical synthetic diagnostics from 268n2 preclude treating raw error totals as live failure rates.

The explicit checkpoint log has four implementation and five close observations reporting no gap. Two of nine review observations recorded an open gap at that point. These counts include cycles with different eligible stages. They establish neither two additional repairs caused by assessment nor a benefit from dropping any checkpoint.

**Next decision.** Use [25ufg](../../plans/25ufg-task%20checked-work-stage-2b-evaluation.md) to agree on a meaningful improvement, cost limit, sample and blind scoring protocol before collecting study outcomes. Start prospectively if exposure cannot be established. Audit all eligible asks and sample up to 30 silent turns per host and revision. Compare ordinary review, equal extra attention and the complete pilot on matched work. Keep the existing review, lint and close checks in each condition. Native Windows, Linux and WSL2 remain unverified. No default change or Stage 3 activation.

Archetype Council [archetype-review] — 2026-12-17: NOT READY for default adoption (moderator: council-chair, seats: sun-tzu, yoda, spock, marcus-aurelius, feynman). Strongest challenge — ordinary review might catch the same gaps at lower cost. The neutral extra-attention condition tests that alternative. All seats supported continuing observation. The study remains staged pending protocol and budget.

### Measure reliability before judging outcomes

| Wave | Question | State |
| --- | --- | --- |
| [266ui](../../waves/266ui%20assessment-reliability-and-observability/wave.md) | Can we tell an observed skip or failure from missing coverage on each host? | Closed 2026-12-16 |
| [266uk](../../waves/266uk%20assessment-effectiveness-measurement/wave.md) | What changed at Stop, implementation, review and authorized close? | Closed 2026-12-16 |
| [268n2](../../waves/268n2%20codex-stop-trust-and-diagnostic-isolation/wave.md) | How can operators verify a changed Codex registration and keep test failures out of pilot diagnostics? | Closed 2026-12-16 |
| [268n4](../../waves/268n4%20recognize-test-result-summaries/wave.md) | Can the check recognize test reports across writing styles without interrupting examples? | Closed 2026-12-17 |
| [268xe](../../waves/268xe%20attribute-wrapped-framework-runs/wave.md) | Can a wrapped framework run support a test report without trusting copied output? | Closed 2026-12-17 |

Recognition replay in 268n4 found one additional interruption for an accurate report without a matching test action. Wave 268xe matched the opaque launch with simulated fresh evidence and preserved all 239 historical decisions. Observe new pilot turns before deciding on defaults. During the pilot, compare eligible turns and matched decisions, then use `wf action-record assessment-report --pending` to inspect unclassified asks. Keep the default decision open until evaluation.

The December 16 inspection found 11 prompts in 125 quiet decisions. Ten prompts came from one Claude session. All 11 follow-ups were labelled correction by the old rule, which counted any substantive reply. A later Codex session segment contained 28 completed turns without a corresponding decision. Host dispatch, eligibility and the cause of the gap remain uncertain. Treat these as reasons to measure, not a precision estimate.

### Observe the quiet trigger

The December 12–13 snapshot of the local honest-account log recorded seven asks in 62 Claude Stops from one session and none in 15 Codex Stops from five sessions. It spans versions. The seven asks involved five read claims, two delegated actions and one test claim. These are leads for inspection. No one has judged those asks yet.

Collect a few weeks of ordinary use across sessions and both hosts. Separate results by host and revision. Hand-check asks against the underlying work and sample silent turns for missed claims and omitted requirements. Distinguish a recording gap from an actual omission. Check especially for incomplete reads, delegated work and unrelated lifecycle successes. Report counts, uncertainty and session concentration. Retain aggregate findings without raw transcripts. Only propose changes to the trigger for recurring problems.

### Evaluate the pilot as one workflow

1. **After implementation**, compare the admitted requirements with actual work. Keep initial observations private until independent first judgments arrive. Distinguish corrections from clearer reporting.
2. **After review**, account for clean and withheld outcomes, repairs, regressions and unresolved findings. Retain independent reverification.
3. **Before authorized close**, use the gate results and report only missing proof, residual uncertainty or decisions left to the operator. Track any new gap this step exposes. The assessment grants no authority.

After 21 days of verified use, review available evidence with the operator. Report missing exposure, including waves that never reached close. Compare matched tasks with the whole pilot on, off and off with neutral extra attention. Only the enabled condition includes Stop and checkpoint assessments. Use independent blind scoring, cost and clean controls under Measurement. The comparison measures the whole system. It cannot isolate any one checkpoint’s effect.

Decide whether to remove the pilot, revise and retest it, or propose making it the default. No date or result automatically changes configuration. A default change still needs operator direction, platform evidence including native Windows and a separate wave. Stage 3 remains offline.
