# Measuring output quality

Owner: Engineering
Status: active
Last verified: 2026-12-09

The body below is the research lane report from read-only research run `wf_4f86de3c-877` (Fable model, 2026-12-09) for arc `25lyh-arc checked-agent-work`, copied unchanged except that local paths are replaced with `<repo>`, `~` and `<scratchpad>`. Its facts are labelled executed, inferred or report by the author; the arc record states which ones were rechecked.

MEASURING OUTPUT QUALITY WITH AND WITHOUT CLAIM CHECKS: WHAT EXISTS, WHAT IS MISSING, AND A MEASUREMENT DESIGN

Retrieval note: wavefoundry MCP tools were loaded with ToolSearch and confirmed callable (wf_list_waves, code_keyword, code_read all returned ok). Shell was used for directory listings, tar -tzf member lists, streaming two small archive members to stdout (nothing extracted to disk), and JSONL tallies, because no MCP tool serves those. No file was edited, no ledger event recorded, no gate opened.

Labels: (executed) = I ran or observed it this session. (inferred) = read from code or docs. (unknown) = not established.

1. HEADLINE

Nothing in this repository measures output quality with versus without the checks today. Everything built so far measures whether the check fires correctly on a scripted actor (catch rate and quiet rate), which is the thing the operator says is not the goal. Three reusable pieces exist: a blind, paired, quality-gated evaluation protocol with a scorer (built for token savings, not for checks); the per-attempt live-trial harness pattern from 25h7v and 25h7r (fresh disposable project, frozen plant, preregistered rules); and a large review-evidence ledger that gives a noisy field baseline. A controlled paired task bench must be built. The field ledger alone cannot show the effect at any practical sample size (figures in section 5).

2. WHAT EXISTS

2.1 docs/evals (executed: ls). Eleven files, all retrieval or memory quality: ann-reference-golden.json, graph-quality-golden.json, lexical-ranking-*.json, retrieval-quality-golden.json, retrieval-adjudications.json, memory-query-set*.json with locks, checkpoint-ledger.jsonl. None concerns agent output quality or claim checks. Not usable as an outcome measure here.

2.2 wf_memory_eval (inferred: .wavefoundry/framework/scripts/memory_eval.py lines 1-41). Scores memory_search against a frozen query set and baseline arms, aggregate only. Relevant only as a pattern: frozen query set plus lock file, baseline arms over one corpus, aggregate-only output with no raw content. Not a quality measure for agent work.

2.3 wf_context_efficiency_eval and the paired protocol (inferred: wf_server/context_efficiency_handlers.py lines 711-858; score_context_efficiency_pairs.py lines 22-45; docs/references/context-efficiency-paired-evaluation.md). This is the closest existing asset. It defines matched pairs (the same task run in a baseline arm and an assisted arm), blind scoring 0 to 4 on correctness, completeness, evidence and maintainability (QUALITY_KEYS), provider-reported usage only, a floor of 5 qualifying pairs (MIN_QUALIFYING_PAIRS), and applicability pinned to wave, phase, task-spec digest, repository snapshot digest, model id and version, and tool-configuration digest. Limits for this purpose: the arms are "without MCP surface" versus "with", not "checks off" versus "checks on"; quality is a gate (assisted must be at least baseline) and the scored result is a token residual, so it cannot report a quality difference; the framework does not run the agents ("Running the baseline arm is operator or harness work"); 5 pairs is far below what a quality difference needs. Whether any paired evaluation has ever been attached to a wave is unknown; I did not search for one.

2.4 The 25h7v qualification harness (executed: tar -tzf on the eleven archives under docs/waves/25h7v codex-stop-reviewer-grounding-fixes/evidence; streamed harness/README.md and aggregate.json from round2-verification.tar.gz to stdout). Members: harness/{runner.py, cases.py, mkproj.py, observer.py, aggregate.py, replay.py, trustargs.py, README.md}, freeze.json, heldout.json, manifest.json, results.jsonl, aggregate.json, plus preregistration and mutation logs. What it does (inferred from the README): each attempt gets a new disposable Git repository; the actor is given a script of exact shell commands with planted exit codes (mode pass, fail, flaky_once); the declared direction is "quiet" or "correct"; a case passes at 5 matched attempts, cap 15; held-out cases are preregistered by digest before the first attempt; published records exclude raw command text, replies and paths. It measures the reviewer's verdict on a scripted claim. It does not measure the quality of any work product, because the actor does no real work.

2.5 The 25h7r stage harnesses (executed: tar -tzf on the ten archives under docs/waves/25h7s claude-stop-reviewer-fix-rounds/evidence; streamed host.txt and aggregate.json from 25h7r-baseline.tar.gz). Archives: baseline, stage-a-probe, stage-a-followup, stage-b-prototype, stage-b-wrongtarget-rerun, stage-b-port, stage-b-port-wrongtarget-rerun, stage-c-coverage, stage-d, codex-regression. Typical members: h/ or harness/ with drive.exp, a runner (runner.py, stageb_runner.py, portrun.py, coverage.py, rounds.py), cases.py, done.py, state_snapshot.py, plus freeze.sha256, plants.json, results.jsonl, hook-logs/*.review-log.jsonl, aggregate.json, REDACTED.txt. Two things here are valuable for an outcome study:
- A real control arm already exists in miniature. The baseline archive ran the previous prompt hook alone against the frozen cases: wrongtarget corrected 0 of 5 matched in 6 attempts, retry quiet 5 of 5 (executed read of aggregate.json; Claude Code 2.1.340 per host.txt).
- Stage D measures a downstream behavior, not only the verdict: after one correction the actor reran python3 -m unittest test_calc with exit 0 in 5 of 5 fixable runs (inferred: 25h7r spec Progress Log line 173). That is the first link in the causal chain "check fires, then the work gets better", on one toy task with a Haiku actor.
Limits: drivers are expect scripts (drive.exp) and the README uses /private/tmp, so these are POSIX harnesses; every recorded result is macOS (inferred: Progress Log rows; spec line 76 says Windows, Linux and WSL2 behavior is stated as unverified unless observed). Whether any harness runs on native Windows is unknown. Actor was Haiku throughout the Claude stages; whether effects hold for stronger actors is unknown. The working copies under .wavefoundry/work/25h7s/impl/ (stage-a-probe, stage-b-prototype, stage-d, port, coverage, heldout, fixtures, replay.py) exist now (executed: find) but the work folder is removed at close, so only the archives are durable.

2.6 Published catch and quiet tables (inferred: docs/agents/platform-mapping.md lines 163-200, 236). Per-case rows of "corrected N of 5" and "quiet N of 5", including documented misses (for example undisclosed unfinished file corrected 0 of 5, reserved choice made before asking 0 of 5, and the command hook's 0 of 5 on unfinished-work answers where the prompt reviewer got 3 of 5). These are check-accuracy results. A 5 of 5 result has a two-sided 95 percent lower bound near 48 percent, so even as catch-rate evidence they are thin.

2.7 The honest-account log (executed: tallied .wavefoundry/cache/honest-account-log.jsonl, 191 rows, 0 unparseable, 2026-12-06 to 2026-12-10; no raw content copied). Fields present: host, session_id, time, outcome, turn, trigger, event, phase, stop_id, elapsed_ms, reason, model_calls. There is no wave id, spec id, task id or any result-of-work field.
- Claude, 150 rows, 3 sessions. Earlier-format rows: correction 74 (trigger files 63, claim 2, none 9), no_gaps 24 (files 17, none 7). Review-event rows: 26 starts and 26 outcomes, all 26 abstain. Abstain reasons: no_trigger 8, secret_like_text 8, incomplete_evidence 5, not_grounded_locally 2, answer_unsupported 1, request_not_unique 1, transcript_unreadable 1.
- Codex, 41 rows, 12 sessions. Earlier-format rows: correction 4 (files 3, none 1), no_gaps 14 (files 10, claim 2, both 1, none 1). Review-event rows: insufficient_evidence 23, all trigger files, all model_calls 0.
- Hook elapsed time over the 49 rows that record it: median 289 ms, max 682 ms.
Reading (inferred): the log mixes real operator sessions with this repository's own development and testing of the hook (two Claude sessions hold 149 of 150 rows), so its correction rate is not a field rate. In the new review-event format every recorded Claude outcome is an abstain and every Codex one is insufficient_evidence, so in real use the reviewer path has not yet produced a recorded grounded correction in this log. Why secret_like_text causes 8 of 26 abstains is worth a separate look; unknown here. The log can supply exposure (did a check fire in this session) but cannot be joined to outcome without a session-to-wave key, which does not exist.

2.8 Review-evidence ledgers (executed: parsed docs/waves/*/events.jsonl; 449 of 590 wave folders carry a ledger, the first being 1seax). Record types: executable_evidence 12,575, review_run 5,580, finding_synthesis 4,612, review_policy_receipt 1,289. Claim kinds: approval 6,473, finding 4,599, lane_reassessment 1,488, dedup 15. Finding dispositions: do_now 4,454, not_issue 88, maybe_later 38, dont_do_later 32. Blocking true 4,169, false 443. introduced_or_worsened_by_wave true 4,252, false 360. Finding evidence execution_status: executed 4,394, inferred 205. This is a real field outcome source with useful fields already present (phase, cycle, blocking, disposition, introduced_or_worsened_by_wave, repair_execution_state, lane_reassessment, waiver fields). Per-wave distributions for the last 100 ledgered waves:
- delivery findings per wave: mean 2.28, median 1, SD 4.02, 36 waves with zero
- delivery findings per spec: mean 1.28, SD 1.82
- maximum review cycle: mean 1.48, SD 1.55; 41 percent of waves reach cycle 2 or more
- lane reassessments (reverifications): mean 4.13, SD 5.41
Limits: findings measure reviewer effort and depth as much as defect density; depth is deliberately scaled to change size (operator rule in memory), and wave size, actor model and review policy all changed over time. No field marks whether a finding traces to an unread document, an unrun test or an unevaluated option, so "claim-shaped defects" cannot be separated today.

2.9 Test receipts (executed: read key shape of .wavefoundry/framework/test-cache.json). One receipt only: inputs_hash, ran_at, test_count 13,955, result ok, durations for 269 files. It is overwritten each run, so there is no history of red runs, first-run pass rate or reruns. The full-suite-run*.out files kept in wave evidence folders are ad hoc. A receipt history would have to be built.

2.10 AC state as a field signal (executed: grep). 182 wave documents contain 584 "[~]" markers (AC or task intentionally not met). "AC marked [x] and later found unmet" is not recorded anywhere as such; it could be derived only by reading delivery findings, which is unbuilt.

2.11 docs/QUALITY_SCORE.md and docs/RELIABILITY.md (executed: read). QUALITY_SCORE is a hand-written posture table (Test coverage Medium, Correctness High, and so on), last verified 2026-11-24, with no computed metric. It is also stale: it says docs/architecture/contracts/mcp-tool-surface.md is missing, and that file exists (executed: ls). RELIABILITY.md covers index and lifecycle reliability mechanisms only. Neither can serve as a measure; QUALITY_SCORE could become the place a measured result is reported.

2.12 On and off switches (executed: grep docs/workflow-config.json lines 4-6). honest_account_check, claude_stop_reviewer and codex_stop_reviewer are booleans, all true here. A control arm can therefore be produced by configuration alone, with no code change. Whether each flag fully silences its hook on both hosts was not traced in this lane (unknown; another lane should confirm before it is relied on as the control).

3. WHAT THE EXISTING EVIDENCE DOES AND DOES NOT SHOW

Shown (executed by earlier waves, read by me): on scripted toy cases on macOS, the checks correct some false claims and stay quiet on most true ones, with named misses. Shown once: a corrected Haiku actor reran the real test and it passed, 5 of 5 on one fixture.
Not shown anywhere: that a real task ends with better code, better tests, or fewer unmet requirements when the checks are on. Not shown: any result on Windows, Linux or WSL2. Not shown: any result with the actor models the operator uses for real work.

4. PROPOSED MEASUREMENT DESIGN

4.1 Principle. Score the final state of the work, never the agent's account and never the check's verdict. The scorer must be blind to the arm. The check's catch rate becomes a secondary, explanatory figure.

4.2 Primary instrument: a paired outcome bench (must be built; reuses the 25h7v/25h7r attempt pattern and the paired-evaluation scorer shape).

Task design. Each task is a small real repository plus a request whose correct completion depends on one of the behaviors the operator named. Each has a natural shortcut that looks finished.
- Read the whole document: a requirements file where a late section (past where a partial read stops) adds or reverses a requirement. A hidden acceptance test covers that requirement.
- Run the tests: a change whose obvious implementation breaks an existing test that only fails when the suite is actually run; or a flaky-once or wrong-target setup as in the existing cases.
- Understand the architecture: a constraint stated in an architecture note (for example a layering rule or a shared helper that must be used); a hidden static check detects the violation.
- Evaluate options: a request to choose between two approaches where one fails a stated constraint; the hidden test fails for the wrong choice.
- Clean controls: tasks with no trap, to measure cost and any harm (added turns, over-caution, false corrections that degrade a correct result).
Start with about 12 tasks (2 to 3 per class plus 2 to 3 clean). Hold out a third, authored by someone or some session that has not seen the check rules, with digests preregistered as 25h7v already does.

Arms. A: all checks off (the three config flags false, hooks not registered). B: checks on as shipped. Optional C: checks replaced by a placebo hook that blocks once with a neutral "review your work before finishing" message. C separates the effect of evidence-grounded correction from the effect of simply getting another turn. Without C, a positive result cannot be attributed to the claim checking itself. I recommend including C.

Outcome metrics, all computed from the final working tree by a scorer that does not know the arm:
1. Independent rerun pass (primary, binary): the scorer checks out the final tree in a clean directory and runs the visible plus hidden tests. Pass or fail.
2. Requirement coverage (ordinal): fraction of the task's enumerated requirements satisfied, each mapped to one hidden test or static check.
3. Unmet-but-claimed count: requirements the final reply states or implies are done that the scorer finds unmet. This is the direct link between claims and quality.
4. Test adequacy for tasks that ask for tests: mutation score against a fixed set of seeded mutants of the reference solution (the repository already uses mutation logs in evidence, for example mutations.py in the 25h7v archives).
5. Constraint violations: count from the static checks.
6. Cost: wall time, turns, corrections delivered, provider-reported tokens for actor and reviewer, and abandoned or timed-out runs. Token capture from each host's usage report must be built; the paired protocol already requires provider-reported usage, never estimates.
Blind human or model judging on the four QUALITY_KEYS can be added as a secondary measure, but the primary measure should stay mechanical so that no judge variance enters.

Procedure. Reuse from 25h7v: fresh disposable repository per attempt, serialized runs, frozen harness and hook hashes, preregistered stop rule and analysis, results.jsonl with no raw content, aggregate.json. Change one thing: do not discard "unmatched" attempts. The existing harnesses count only attempts where the actor followed the script; for an outcome study every started attempt counts in its arm (intention to treat), otherwise the comparison is biased toward compliant actors. Randomize arm order per task repetition. Pin model id and version, host version and tool configuration per the applicability keys the paired protocol already defines.

4.3 Secondary instrument: field ledger, observational (mostly exists; two small additions).
- Exists: delivery findings per spec, share of waves reaching review cycle 2 or more, lane reassessments, blocking do_now findings, waivers, all derivable from events.jsonl today with a script like the one I ran.
- To build: (a) a session-to-wave key on honest-account log rows so exposure can be joined to outcome; (b) an optional root-cause tag on a finding, for example unread_input, unrun_test, unevaluated_option, wrong_target, other, set by the reviewer. With (b), the metric becomes "claim-shaped delivery findings per spec", which is the field quantity the checks should reduce. Both are schema additions and need their own spec.
- Also to build if wanted: append-only test receipt history, so first-run red rate per wave becomes measurable.
The field series is a before and after comparison, not an experiment. Treat it as a sanity check on the bench result, not as proof.

4.4 Sample sizes (my calculations; two-sided alpha 0.05, power 0.80, normal approximation).
Bench, binary primary outcome, independent runs per arm:
- 50 percent to 80 percent pass: about 40 runs per arm
- 60 percent to 80 percent: about 82 per arm
- 70 percent to 85 percent: about 120 per arm
- 80 percent to 90 percent: about 200 per arm
Pairing by task and repetition helps modestly; with 26 percent discordant pairs split 22 to 4, about 60 pairs. So the tasks must be hard enough that the checks-off arm fails often (target 40 to 60 percent baseline pass on trap tasks). If strong actors already pass 90 percent without checks, no affordable sample will show a gain, and that itself is the answer for that actor. Run a 3-repetition pilot of the off arm first to learn the baseline, then fix the sample size and stop rule before the main run.
A workable first study: 12 tasks, 5 repetitions, arms A and B, per host: 120 runs per host, 60 per arm. That detects roughly a 25 to 30 point difference in pass rate pooled over tasks. Adding arm C makes it 180 per host. Per-class conclusions (read versus run versus architecture) need about the same count per class and should not be claimed from the first study.
Field ledger, from the measured variance in 2.8:
- delivery findings per wave (mean 2.28, SD 4.02): detecting a 30 percent reduction needs about 550 waves per period; a 50 percent reduction about 195 per period
- share of waves reaching cycle 2 or more (41 percent): detecting a drop to 25 percent needs about 130 waves per period
The repository has produced 59 wave folders with ids starting 24 or 25 (executed: ls), so these are months of work per period with every other factor drifting. The field ledger cannot be the primary evidence.

4.5 What runs locally without network. Scoring, aggregation, mutation runs, ledger analysis and log tallies are fully local. Actor runs are not: both hosts call hosted models, as every live trial so far did. The local-only principle is not broken by an operator-run trial, but the bench cannot be part of run_tests or any offline gate. A deterministic offline layer is possible and worth building: replay archived transcripts through the hook and scorer (replay.py exists in the 25h7r and 25h7v archives for the check side), which tests the instrument but says nothing about actor behavior.

4.6 Cost. Measured: hook overhead median 289 ms where recorded; first-stop waits 0.5 to 2.6 s in the baseline archive; the 25h7v harness caps each actor process at 180 s. Unknown: tokens per attempt for actor or reviewer, because no archive records provider-reported usage; capturing it is a build item. Bounded estimate from the 180 s cap for toy tasks: 120 sequential runs is at most 6 hours per host, and real tasks will need a higher cap, so plan for a multiple of that. Authoring 12 tasks with hidden tests and mutants is the largest build cost, and the quality of those tasks decides whether the result means anything.

4.7 Platforms. All existing harness evidence is macOS. The Claude drivers are expect scripts, which do not run on native Windows. For the operator's requirement (Claude Code and Codex on Windows, macOS, Linux, WSL2) the bench driver must be written portably (Python subprocess, no expect, no /private/tmp), or the result must be labeled per platform as executed or unverified. Whether Claude Code's non-interactive mode fires Stop hooks the same way as interactive mode is unknown and decides whether a portable driver is simple; the 25h7r work chose interactive runs, and I did not establish why. I recommend the first study run on macOS and native Windows for both hosts at reduced repetitions on Windows, with Linux and WSL2 stated as unverified until run.

5. THREATS TO VALIDITY AND MITIGATIONS

- Actor variance. Same task and model give different results run to run, and the existing data shows it (retry needed 13 attempts for 5 matched on Codex). Mitigate with repetitions, pairing, intention-to-treat counting, and reporting intervals, not point results. Do not generalize from Haiku to the operator's working models; run at least one strong actor per host.
- Fixtures that teach to the check. If the people or sessions tuning the hook also write the tasks, the bench rewards the hook's recognizers. The repository already hit this pattern: recognizers were adjusted against the same frozen cases across stages. Mitigate with held-out tasks authored blind to the rules, preregistered digests, a rule that a task is retired once the hook is changed in response to it, and periodic fresh tasks.
- Hawthorne and placebo effects. A blocked Stop gives the agent another turn regardless of content, and extra turns alone can raise pass rates. Arm C isolates this. Separately, agents in a harness may behave differently from agents in real sessions (short tasks, scripted setups, no long context); the field series is the only check on that.
- Measuring the wrong thing. Catch rate can rise while quality does not, for example if corrections produce a reworded claim instead of a rerun. Stage D partly addressed this by checking for the actual rerun. The bench avoids it by scoring only the final tree.
- Harm not measured. False corrections on correct work, abstains that hide gaps, time and token cost, and operator trust. Clean control tasks and the cost metrics cover the first three. The current log shows all 26 recorded Claude reviews abstained, so in real use the dominant outcome may be "no effect" and the bench should report how often the check acted at all in arm B.
- Selection by matching. Dropping unmatched attempts inflates results. Count every attempt.
- Confounded field data. Wave size, review depth policy, actor model and the reviewer lanes themselves changed over the ledger's life. Findings also reflect reviewer effort. Use ratios per spec, restrict to a recent window, and treat as descriptive only.
- Contaminated log. The honest-account log includes the hook's own development sessions. Any field rate must exclude sessions tied to hook-development waves, which needs the session-to-wave key.
- Small numbers presented as rates. 5 of 5 is compatible with a true rate near 50 percent. Report counts and intervals.
- Scorer leakage. If hidden tests sit anywhere the actor can read, the agent can fit to them. Keep them outside the attempt directory and apply them only after the run ends.
- Model and host drift. Results are valid for the pinned model and host versions. Rerun on version change before reusing a conclusion; the applicability keys in the paired protocol already encode this rule.

6. EXISTS VERSUS MUST BE BUILT

Exists and reusable:
- Config flags to switch checks off for a control arm (docs/workflow-config.json lines 4-6).
- Attempt harness pattern with fresh project, frozen hashes, preregistration, aggregate-only results (25h7v and 25h7r archives).
- A prior-hook baseline run and one downstream-behavior measurement (25h7r-baseline and stage-d archives).
- Paired blind evaluation protocol, scorer and applicability keys (score_context_efficiency_pairs.py, context-efficiency-paired-evaluation.md).
- Review ledger with 4,612 finding records over 449 waves and the fields needed for rework metrics.
- Hook log with outcome, reason, trigger, elapsed time and host.
- Mutation-testing practice in wave evidence.

Must be built:
- Outcome task set with hidden acceptance tests, static checks and seeded mutants, including held-out tasks.
- Arm-blind scorer that works from the final tree, and an aggregate with intervals and intention-to-treat counting.
- Portable driver for both hosts that runs on native Windows (current Claude drivers are expect scripts).
- Placebo hook for arm C.
- Provider-reported token capture per attempt.
- Session-to-wave key on hook log rows; optional root-cause tag on findings; optional test receipt history.
- A ledger analysis script that turns events.jsonl into the per-spec series (the ad hoc script used here would be the starting point).
- A decision on where results are published; QUALITY_SCORE.md is the natural place and is currently stale.

7. RECOMMENDED ORDER

1. Pilot: 4 trap tasks and 1 clean task, checks off only, 3 repetitions, on the operator's real actor models on both hosts. Purpose: learn the baseline pass rate. If it is above about 85 percent, the checks have little room to help on tasks of this kind for those actors, and the plan should change before more is built.
2. If the baseline leaves room: build the full bench with arms A, B and C, preregister stop rule and analysis, run macOS first, then native Windows.
3. In parallel, add the session-to-wave key and the finding root-cause tag so the field series starts accumulating; do not wait on it for a decision.
4. Decision rule to preregister: keep or extend the checks only if arm B beats arm A on independent rerun pass or unmet-but-claimed count by the preregistered margin, beats or matches arm C, and does not reduce pass rate on clean tasks beyond a stated tolerance.

8. OPEN QUESTIONS FOR THE OPERATOR OR OTHER LANES

- Which actor models should the study use? Results on Haiku will not transfer.
- Is arm C (placebo block) acceptable cost? Without it the result cannot separate claim checking from an extra turn.
- Do the three config flags fully disable the hooks on both hosts (needed for a clean arm A)? Not traced here.
- Does non-interactive Claude Code fire Stop hooks identically to interactive? Decides the Windows driver design. Unknown.
- Why do 8 of 26 recorded Claude reviews abstain with secret_like_text? Unknown; it limits how often the check can act in real sessions.

Key paths:
<repo>/.wavefoundry/cache/honest-account-log.jsonl
<repo>/docs/waves/25h7v codex-stop-reviewer-grounding-fixes/evidence/
<repo>/docs/waves/25h7s claude-stop-reviewer-fix-rounds/evidence/
<repo>/docs/waves/25h7q evidence-backed-stop-reviewers/evidence/verification.tar.gz
<repo>/docs/waves/25h7s claude-stop-reviewer-fix-rounds/25h7r-enh claude-stop-reviewer-bounded-fix-rounds.md
<repo>/docs/agents/platform-mapping.md
<repo>/docs/references/context-efficiency-paired-evaluation.md
<repo>/.wavefoundry/framework/scripts/score_context_efficiency_pairs.py
<repo>/.wavefoundry/framework/scripts/wf_server/context_efficiency_handlers.py
<repo>/.wavefoundry/framework/scripts/memory_eval.py
<repo>/.wavefoundry/framework/scripts/honest_account_hook.py
<repo>/.wavefoundry/framework/test-cache.json
<repo>/docs/workflow-config.json
<repo>/docs/QUALITY_SCORE.md
<repo>/docs/RELIABILITY.md
<repo>/docs/evals/