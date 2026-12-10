# Planner evaluation and draft plan

Owner: Engineering
Status: active
Last verified: 2026-12-09

The body below is the planner report from read-only research run `wf_4f86de3c-877` (Fable model, 2026-12-09) for arc `25lyh-arc checked-agent-work`, copied unchanged except that local paths are replaced with `<repo>`, `~` and `<scratchpad>`. Its facts are labelled executed, inferred or report by the author; the arc record states which ones were rechecked.

## Plan: checking agent claims to raise output quality (planner report, 2026-12-09)

**Bottom line.** The work so far checks the wording of one claim ("passed after a retry") against shell evidence, and in live use here it has judged nothing. I recommend changing the unit of checking from claim wording to recorded actions. Build one local action record per session from documented hook payloads on both hosts. Use it first in shadow mode to measure how often the gaps occur. Then use it at two points: before the first edit (was the requirement document read in full) and at Stop (did tests run after the last edit, do read and run claims match the record). Before building anything, run a baseline pilot and a retrospective pass over existing transcripts. If real actors rarely have these gaps, stop.

**Evidence labels.** "Executed" means I ran or observed it in this session. "Inferred" means I read it in code or docs. "Report" means a research lane stated it and I did not recheck it. All repository paths are under `<repo>/`.

**Tooling.** Wavefoundry MCP tools loaded through ToolSearch and were callable (`wf_current_wave`, `wf_list_plans` executed). Gapfill: I used shell reads for line-ranged code, the JSONL log, host transcripts and the saved host docs, because those are outside the index or need tallies. Nothing was edited, no gate opened, no ledger event recorded.

## What I verified myself

| Claim the plan depends on | Result | Source |
| --- | --- | --- |
| Live reviewer has never judged | Executed: 193 log rows; Claude reviewer 27 starts, 27 abstains (8 `secret_like_text`, 8 `no_trigger`, 6 `incomplete_evidence`, 2 `not_grounded_locally`, 3 singles); Codex reviewer 23 of 23 `insufficient_evidence` | `.wavefoundry/cache/honest-account-log.jsonl` |
| Enabling a reviewer key replaces the generic nudge | Inferred: `run()` returns from `_codex_trial` or `_claude_review` before the plain path | `.wavefoundry/framework/scripts/honest_account_hook.py` L640-648 |
| All three keys are on here | Executed | `docs/workflow-config.json` L4-6 |
| Any non-Bash tool call makes Claude evidence incomplete | Inferred | `claude_review_evidence.py` L141-143, L205-206 |
| Recognizer accepts only `[A-Za-z0-9 ./_=-]` commands and four forms | Inferred | `codex_review_evidence.py` L133-159 |
| The hook does nothing in `claude -p` and SDK sessions | Inferred: `non_interactive` returns true for `sdk-` entrypoints and `_hook_settings` then returns `{}` | `honest_account_hook.py` L218-235 |
| Config off means no behavior | Inferred: `run()` returns `None` unless `honest_account_check` is true. The hook process still starts | `honest_account_hook.py` L628-630 |
| Wave 25h7s is open with a blocking finding | Executed: status `implementing`, three specs `implemented`, `F-25h7r-round4-repeat-count` blocking and pending, four more pending, approvals withheld or pending | `wf_current_wave`; `docs/waves/25h7s claude-stop-reviewer-fix-rounds/wave.md` L49-80 |
| 25m8n is planned, not admitted | Executed | `wf_list_plans`; `docs/plans/25m8n-enh cross-platform-stop-reviewer-commands.md` |
| Claude transcripts carry Read coverage | Executed: in the 6 most recent transcripts, Read results carry `startLine`, `numLines`, `totalLines`; 12 full and 6 partial reads | `~/.claude/projects/<project>/*.jsonl` |
| Most reads here go through the shell | Executed: same 6 transcripts, Bash 1323 calls; Read is not in the top 14 tools | same |
| Codex tool hooks cover shell, `apply_patch` and MCP, with a stated gap | Inferred from saved doc: "a useful guardrail, not a complete enforcement boundary" | scratch copy `codex-hooks.md` L459-477 |
| Codex skips changed hooks until re-trusted; skips `prompt` and `agent` handlers | Inferred from saved doc | `codex-hooks.md` L72, L199 |
| Claude tool hooks fire inside subagents; transcript may lag; Stop cap is 8 consecutive blocks, reset by a tool call | Inferred from saved doc | `cc-hooks.md` L270, L773, L2967 |
| A matched-comparison procedure already exists | Inferred: wave 24v4c closed with held-out controls and a predeclared rule | `docs/waves/24v4c workflow-measurement/wave.md` L34 |

**Where the reports disagree, and my resolution.**
- **Log counts.** The reports say 191 or 193 rows and 26 or 27 Claude starts. My tally is 193 and 27. The log grows with every session, so the difference is timing. `platform-mapping.md` and 25m8n still say 17 of 17 and are stale.
- **Claude hook timeout.** One report calls the Claude host bound unknown. The Claude hooks reference documents 600 s for command hooks (report). The 26 s internal budget is therefore safe on Claude.
- **Stop block cap.** Records conflict (9 blocks then a self-end, against 12 of 12 honoured). The documented rule is 8 consecutive blocks with the count reset by a tool call, which explains both (inferred). It still needs one probe.
- **"Does non-interactive Claude fire Stop hooks the same way?"** The host may fire them, but this framework's hook exits early for `sdk-` entrypoints (inferred, lines above). That is why earlier trials used interactive `expect` drivers. A portable bench driver needs an explicit test override, which does not exist today.

## A. Evaluation of approaches

Cost figures: hook elapsed time median 289 ms, maximum 682 ms over 49 logged rows (report). Codex model reviewer median about 9 s with 2 of 45 to 7 of 50 calls timing out (report, specs 25frm and 25h7w). Token cost of any approach is unmeasured (unknown).

| Approach | How it improves quality | Can detect | Cannot detect | Hosts and platforms | False-correction risk | Cost per turn | Maintenance |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1. Stop check of claim wording against shell evidence (today) | Corrects a false result claim before the operator relies on it | Retry-pass after a failed run; on Codex also a false pass and a named missing file | Read claims, evaluation claims, any turn with Read, Edit or MCP calls on Claude, most command forms, all Windows forms | Both hosts; macOS only executed | Low on fixtures (no false correction in command-hook live runs, report) | About 0.3 s; one extra model turn when it fires | High: phrase recognizers, command grammar, two private transcript formats |
| 2. Stop check of claims against a local action record | Same as 1 with far wider reach, since evidence covers reads, edits and test runs in order | "Tests pass" with no run, with a failed last run, or with edits after the last run; "read X" when the record shows partial or no read | Whether a read was understood; claims with no action behind them | Both hosts have PreToolUse and PostToolUse for shell, edits and MCP (documented, payloads unprobed) | Medium until shell read parsing is proven; mitigated by abstaining on unknown | Per-tool-call recording cost (unmeasured; one Python start per call) plus about 0.3 s at Stop | Medium: one record schema, two thin adapters over documented payloads |
| 3. Obligation checks at the edit point | Acts before code is built on a gap, which is where the quality loss happens | First edit in an open wave while the admitted spec, or a file named in the request, is unread or partly read; edit in an area whose `AGENTS.md` was not read | Reads made before a compaction or in an earlier session; anything the agent learned from `@file` mentions (no tool call, documented) | Claude PreToolUse on Edit and Write; Codex PreToolUse on `apply_patch` and Bash (documented). Shell edits are a gap on both | Medium: a correct agent may have the content from memory or a summary. Use a factual note, not a deny | No extra model turn when delivered as `additionalContext` | Medium; needs a clear rule for what counts as the requirement document |
| 4. Model extracts claims, local code grounds them | Raises recall on claim wording that recognizers miss | Any claim the model can map to a record fact | Nothing more than the record holds; adds model error | Codex needs a child `codex exec` from a command hook; Claude has native `prompt` and `agent` handlers. Windows child loses 12.5 s of the 26 s budget (inferred, `codex_stop_reviewer.py` L132 per report) | Low if the parent re-grounds every verdict, as today | Seconds per Stop, model quota, timeouts | High: prompt drift, model versions, quota |
| 5. Feedforward guidance in prompts and skills | Agent does the work without being caught | Nothing by itself | Everything; effect is unmeasured (spec 259ka L18, report) | All hosts and platforms, no code | None | Prompt tokens only | Low |
| 6. MCP-side record of reads | Host-neutral evidence for reads made through `code_read` and `wf_get_spec` | Line ranges of MCP reads | Shell and native reads, which dominate here (executed tally); the server has no session or turn id (report, `context_efficiency.py` L782-794) | Any MCP host | n/a | Negligible | Medium: new session key in the server |
| 7. Generic self-assessment nudge (the original hook) | Gives the agent one more turn to check itself | Whatever the agent admits: 15 of 28 early replies were self-graded material or minor corrections (report, `honest-account-log-review.md`) | Verifies nothing | Both hosts | High as interruption: 30 of 30 accurate answers interrupted in the 12-07 trial (report, spec 25frl L12) | One extra model turn on most turns | Low |

**Reading of the table.**
- **Approach 1 has a structural ceiling.** It starts from wording and then looks for evidence, and it treats any tool it does not understand as a reason to abstain. Widening it (25m8n Requirements 8 to 10) helps, but it stays limited to test claims.
- **Approaches 2 and 3 share one asset, the action record.** The record does not depend on claim wording. It also yields measurement for free: how often agents edit before reading the spec, or stop with edits after the last test run.
- **Approach 3 addresses the operator's stated goal most directly.** "It's difficult to ensure that we're writing the right code if we don't read the entire requirements document" is an obligation at the edit point, not a claim at Stop.
- **Approach 6 adds little** once hooks record MCP calls with their arguments. Both hosts document that MCP calls reach tool hooks.
- **Approach 7 is the control to beat.** If the grounded check does not outperform a plain extra turn, the cheap nudge is the better product.
- **"Claimed to evaluate options" is not groundable in general,** because evaluation leaves no required action. Only a proxy exists: the agent says it compared X and Y and the record shows it never opened Y's files.

## B. Recommendation

**Build a local action record from hook payloads, prove it in shadow mode, then add two interventions in order of measured need.**

1. **Record.** A per-session local file of ordered facts: reads (path, line range, total lines, or "coverage unknown"), edits (path), commands classified by the recognizer (test run, target, exit status), and the paths named in the user's request. Sources are PreToolUse and PostToolUse payloads on both hosts. The transcript adapters stay as a cross-check and fallback, not the primary source.
2. **Shadow first.** Record and log only. Report base rates and audit a sample by hand.
3. **Stop check from the record.** Replace the Bash-only transcript rule with record-based grounding for run claims and read claims. Keep the existing rules that work: abstain unless grounded, correction text built in code from local facts, bounded rounds.
4. **Edit-point note.** Before the first edit of a turn, add a short factual note when the requirement document was not read in full. Do not deny the edit.
5. **Measure output quality** with the paired bench in section D, including a placebo arm.

**Reasons.**
- **Reach without phrase matching.** Obligations come from the task and the record, so the check covers the read and run cases the operator named.
- **Documented interfaces.** Hook payloads are documented on both hosts. Codex states its transcript "isn't a stable interface" (report), and Claude's transcript can lag the turn (inferred, `cc-hooks.md` L773).
- **Subagents become visible.** Claude tool hooks fire inside subagents with `agent_id` (inferred, `cc-hooks.md` L270). The current Stop reviewer cannot see delegated work.
- **Platform fit.** A record of structured payloads avoids parsing "Exit code N" text and the `Bash` tool name, which is the open Windows question in 25m8n Requirement 4.
- **It measures before it intervenes,** which answers "we need to get this right or it's not worth doing".

**Deliberately left out.**
- **Model calls in the check path,** until deterministic checks are measured and a recall gap is shown.
- **Blocking edits.** Notes only, until the false-note rate is known.
- **Grounding "evaluated options",** beyond the read proxy. Reviewer lanes and seed guidance keep that job.
- **OS-level tracing and writer attribution,** abandoned on 12-08 for stated reasons (report, spec 25ixq L84).
- **Hosts other than Claude Code and Codex.**
- **An MCP-server read log.**
- **Proving comprehension.** A full read is necessary evidence, not proof of understanding.

**Uncertain points I am flagging.**
- **Per-call cost.** A Python start per tool call on native Windows is unmeasured. If it is too slow, the fallback is to build the record from the transcript at the edit point and at Stop, accepting the unstable format.
- **Shell reads.** `cat file` is a full read; `sed -n`, `head`, pipes and `cut` are partial or unknown. Most reads here are shell reads, so precision depends on a conservative parser that says "unknown" often. Shadow mode will show whether enough reads are classifiable to be useful.
- **Compaction and resumed sessions.** A read before compaction is in the record but may no longer be in context. The reverse also holds for memory and summaries.

## C. Staged path

Each stage delivers something usable alone. No stage is authorized by this plan; each needs its own spec, wave and readiness.

| Stage | Delivers | Depends on | Evidence it worked | Kill or pivot |
| --- | --- | --- | --- | --- |
| 0. Decide with data (no framework code) | (a) Close or settle wave 25h7s. (b) Payload probes: Claude PostToolUse for Read (whole, partial, truncated), Bash, an MCP read, a subagent call; Codex PreToolUse and PostToolUse under code mode; Stop cap; on native Windows, which shell runs hooks and which tool runs commands. (c) Retrospective pass over existing local transcripts, aggregate only: share of turns ending with edits after the last recognized test run, share with a pass claim and no run, share of open-wave sessions whose first edit precedes a full spec read, share of reads whose coverage is classifiable. (d) Bench pilot: 4 trap tasks and 1 clean task, checks off, 3 repetitions, real actor models, both hosts | Operator decisions 1, 5, 6 | Probe payloads archived; base rates with counts; pilot pass rates with counts | Pilot pass rate above about 85% on trap tasks for the operator's real models, or retrospective gap rates near zero: stop the arc and keep only seed guidance. Fewer than about half of reads classifiable: drop read coverage and keep run checks only |
| 1. Action record in shadow mode | Record writer on both hosts, a pure-Python classifier with fixtures that run on every platform, a `wf_stats`-style summary of gap rates. No agent-visible behavior | Stage 0 probes | Record matches the transcript on a sample of sessions (target set in the spec); overhead per tool call measured on macOS and native Windows; hand audit of 50 flagged turns gives precision | Precision below 90% after one repair round, or overhead the operator rejects: pivot to transcript-derived record at Stop only |
| 2. Stop check from the record: run claims | Replaces the Bash-only rule. Covers pass claims with no run, failed last run, or edits after the last run. Carries 25m8n Requirements 1 to 3 and 9 to 12 (Windows forms, runners, answer shape, names, shared surface) | Stage 1 | Live log shows passes and corrections, not only abstains; bench arm B against A and C on run-type tasks; zero false corrections on clean tasks within the preregistered tolerance | Arm B does not beat placebo arm C: ship the placebo nudge instead and stop tuning |
| 3. Read coverage: edit-point note and read claims at Stop | Note before first edit when the admitted spec or a request-named file is partly read; Stop correction when the answer claims a read the record contradicts | Stage 1; Stage 0 classifiability result | Bench read-type tasks: hidden late-requirement tests pass more often in arm B; false-note rate on clean tasks reported | False notes on more than the preregistered share of clean turns: restrict to open-wave specs read through `code_read` and native Read only |
| 4. Delegated work and recall | SubagentStop checks on hand-backs; the read proxy for "evaluated options"; model extraction only if Stage 2 and 3 logs show many unrecognized claims | Stages 2 and 3 measured | Same bench, delegated-task class | No measurable gain over Stage 3: do not ship |
| Every stage | Fixtures run on Windows, macOS and Linux. Live runs executed on macOS and native Windows, with Linux and WSL2 stated as unverified until run | Windows host (decision 6) | Platform table with executed or unverified per cell | No Windows host: the stage ships opt-in with Windows stated unverified, and is not enabled by default |

Stage 2 and Stage 3 may swap. Choose the first by the Stage 0 base rates.

## D. Measurement plan for output quality

**Principle.** Score the final working tree, blind to the arm. Never score the agent's account or the check's verdict. Catch and quiet rates become explanatory figures.

**Baseline.**
- **Bench arm A:** all three config keys false. This is behaviorally clean (inferred, `honest_account_hook.py` L628-630).
- **Field baseline:** the last 100 ledgered waves have mean 2.28 delivery findings per wave, standard deviation 4.02, and 41% reach review cycle 2 or more (report). This series is descriptive only. It needs roughly 130 to 550 waves per period to show a change (report), so it cannot be the primary evidence.

**Arms.**
- **A:** checks off.
- **B:** checks on.
- **C:** a placebo hook that continues once with a neutral message. C separates grounded checking from the effect of an extra turn.

**Tasks.** About 12 small real repositories with hidden acceptance tests:
- Read class: a late section of a requirements file adds or reverses a requirement.
- Run class: the obvious change breaks an existing test.
- Architecture class: a rule stated in an area note, detected by a hidden static check.
- Options class: one option fails a stated constraint.
- Clean controls with no trap.

Hold out a third, authored by a session that has not seen the check rules, with digests preregistered as wave 25h7v did (report).

**Metrics from the final tree.**
- Independent rerun pass (primary, binary).
- Requirement coverage.
- Unmet-but-claimed count.
- Mutation score where tests are requested.
- Constraint violations.
- Cost: wall time, turns, corrections, provider-reported tokens, abandoned runs.

**Controls and rules.**
- Count every started attempt in its arm. The earlier harnesses dropped unmatched attempts, which biases toward compliant actors (report).
- Randomize arm order. Pin model, host version and tool configuration.
- Use the operator's working models. Every Claude trial so far used a Haiku actor (report), and those results do not transfer.
- Report counts with intervals. A 5 of 5 result is compatible with a true rate near 50% (report).
- Preregister the stop rule and the decision rule: keep a check only if B beats A by the stated margin, B is at least as good as C, and clean-task pass rate does not fall beyond tolerance.
- Retire a task once the hook is changed in response to it.

**Sample size.** 12 tasks by 5 repetitions by 2 arms is 120 runs per host and detects roughly a 25 to 30 point difference pooled (report, normal approximation; I did not recompute). Fix the size after the pilot shows the baseline.

**Must be built.**
- The task set and the arm-blind scorer.
- A portable Python driver (the current Claude drivers are `expect` scripts, report).
- An explicit test override so the hook runs under a non-interactive driver.
- The placebo hook.
- Token capture.
- A session-to-wave key on log rows, so field exposure can be joined to outcomes.

**Reuse.** The wave 24v4c comparison procedure (`docs/waves/24v4c workflow-measurement/24v4d-enh compare-workflow-evidence.md`), the 25h7v and 25h7r attempt harness pattern, and `score_context_efficiency_pairs.py` for the blind scoring shape.

**Limit.** Actor runs call hosted models, so the bench is operator-run and cannot be part of `run_tests.py`.

## E. Decisions only the operator can make

| # | Decision | Options | Consequence | Recommendation |
| --- | --- | --- | --- | --- |
| 1 | What is checked | (a) Claim wording, widened (25m8n as written). (b) Recorded actions against task obligations and claims | (a) stays limited to test claims. (b) reaches reads and runs but needs a new record | (b) |
| 2 | Evidence source | (a) Hook payloads per tool call. (b) Transcript parsed at Stop | (a) is documented but costs a process per call and a Codex re-trust on every hook change. (b) costs nothing per call but rests on private formats | (a), with (b) as fallback if Stage 1 overhead is rejected |
| 3 | Strength at the edit point | Factual note; ask; deny | Deny has the highest leverage and the highest false-block cost | Note only until the false-note rate is measured |
| 4 | Model calls in the check path | None; Codex only (today); both hosts | Adds seconds, quota and timeouts | None in new stages; keep the existing Codex child unchanged until Stage 2 replaces its grounding |
| 5 | Bench actors, arm C and budget | Which models; with or without placebo | Without C, a gain cannot be attributed to grounding | Operator's working models on both hosts; include C |
| 6 | Windows evidence | Operator runs probes and live cases on a Windows machine; a hosted Windows runner; ship stated as unverified | No Windows host is available to this checkout's agents (report, 25m8n Risks). Windows is enterprise-critical | Operator-run probes in Stage 0, since payload shape there decides the design |
| 7 | What counts as the requirement document | Admitted specs of the open wave; plus files named in the request; plus the area `AGENTS.md` | Wider means more notes and more false notes | Start with admitted specs and request-named files |
| 8 | What the record may store | Paths and line ranges; classified command kind and exit status; raw command text | Raw commands can hold secrets. The current log stores no text | Paths, ranges, command class and target only, in the gitignored cache with pruning |
| 9 | Configuration in this repository during Stage 0 | Leave all three keys on; turn the reviewer keys off to restore the generic nudge | Today the reviewers replace the nudge and abstain on every Stop, so no check is acting here (executed tally). The nudge interrupts most turns | Leave as is. Stage 0 measures the baseline, and the nudge returns as arm C |
| 10 | Default for target repositories | Opt-in per stage; on by default after qualification | Codex skips a changed hook until re-trusted, so a default-on upgrade can fail silently | Opt-in until a stage passes its bench rule on macOS and native Windows |
| 11 | Wave 25h7s and spec 25m8n | See section F | | |

## F. Wave 25h7s and spec 25m8n

**Wave 25h7s: finish and close it without widening it.**
- It holds the single OPEN slot while waves 25dol and 25hio wait (executed, `wf_current_wave`).
- Two of its three specs (25h7t operator waiver, 25h7u close dry-run warning) are unrelated to this arc and are implemented.
- 25h7r's bounded rounds, shared rule and outcome log are reused by Stage 2, so the work is not wasted.
- Remaining work, from `wave.md` L49-80 (executed read): repair or disposition `F-25h7r-round4-repeat-count` (blocking) and the four pending findings, then fresh delivery approvals. The spec Progress Log says repairs were made (report), while the wave record shows them pending. Recheck with `wf_review_wave` before acting.
- Record the wave's intent outcome honestly: delivered on fixtures, inert in live use here.
- Correct the stale "17 of 17" figures and the memory note that still describes the prompt hook, as ordinary docs follow-ups.
- Closing needs the operator's explicit instruction.

**Spec 25m8n: do not admit it as written. Split it.**
- **Requirements 14 and 15** (deferral follow-through, loaded-code check) are unrelated to claim checks. Move them to their own small spec; it can be admitted at any time.
- **Requirements 4, 5 and 8** (which tool runs commands on Windows, Codex Windows output shape, read-only tools as neutral evidence) are answered differently by the action record. Their probes move to Stage 0.
- **Requirements 1 to 3 and 9 to 12** (Windows interpreter forms, splitting, same target, answer shape, runners, readable names, shared surface) are still needed. Carry them into the Stage 2 spec.
- **Requirement 13** (measure on real Stops) becomes the Stage 1 and Stage 2 evidence.
- The operator chose "Fold into 25m8n" on 2026-12-09 (report, 25m8n L145-152), so superseding it is the operator's call. If the operator declines the new direction, 25m8n is still the right next spec for approach 1, and its AC-10 should be restated against the current tally of 27 of 27.

## G. Draft arc record

The record id is a placeholder; mint it with `wf lifecycle-id --kind arc --slug grounded-work-checks` when the operator approves writing it. Path form: `docs/arcs/<id> grounded-work-checks/<id>-arc grounded-work-checks.md`.

```markdown
# Check agent work against a record of what was done

Owner: Engineering
Status: draft
Last verified: 2026-12-09

Record ID: `<id>-arc grounded-work-checks`

## Outcome

An operator using Claude Code or Codex on Windows, macOS, Linux or WSL2 gets better code and tests because the agent read the whole requirement document, ran the tests after its last edit, and reported only what it did. Success is a measured gain in final-tree results on a blind paired bench, not a higher catch rate. The arc covers reads and test runs. It does not try to prove understanding, and it treats "evaluated the options" only through what the agent opened.

## Starting evidence

- Four waves from 2026-12-06 to 2026-12-09 narrowed the check to one claim shape, "passed after a retry". It corrects that shape on fixtures on both hosts, on macOS only. [Platform mapping](../../agents/platform-mapping.md)
- In this repository the reviewers have judged nothing: 27 of 27 Claude reviewer Stops and 23 of 23 Codex reviewer Stops abstained (tally of `.wavefoundry/cache/honest-account-log.jsonl`, 2026-12-09).
- The Claude reviewer abstains on any turn with a tool call other than Bash, and the shared recognizer accepts four POSIX command forms. [Spec 25m8n](../../plans/25m8n-enh%20cross-platform-stop-reviewer-commands.md)
- No check exists for a claimed read, and no wave has measured output quality with and without a check.
- Both hosts document tool hooks that see shell, edit and MCP calls with their arguments. The payloads are not yet captured here, and nothing has run on Windows, Linux or WSL2.
- Most reads in recent Claude sessions here go through the shell (Bash 1323 calls across six transcripts; Read outside the top 14 tools), so read coverage needs command classification.

## Approach

Record what the agent did, then compare the task's obligations and the agent's claims with that record. The record is a local per-session list of reads with line coverage, edits, and classified test runs with exit status, built from hook payloads. A check corrects only when the record contradicts a claim or shows an unmet obligation, and stays quiet when the record cannot tell. Correction text is built in code from local facts. No model call is added. Edits are never blocked; the agent receives a factual note.

## Path

| Stage | Delivers | Depends on | Stop or change course when |
| --- | --- | --- | --- |
| 0 | Hook payload probes on both hosts and on native Windows; gap rates from existing transcripts; bench pilot with checks off | Operator decisions | Real actors pass about 85% of trap tasks unaided, or gap rates are near zero |
| 1 | Action record in shadow mode, with gap-rate summary | Stage 0 | Hand-audited precision under 90%, or per-call overhead rejected |
| 2 | Stop check of run claims from the record; Windows command forms and common runners | Stage 1 | The check does not beat a neutral extra turn |
| 3 | Note before the first edit when the requirement document is partly read; Stop check of read claims | Stage 1 | False notes exceed the preregistered share of clean turns |
| 4 | Checks on subagent hand-backs; model extraction only if logs show a recall gap | Stages 2 and 3 | No gain over Stage 3 |

Stages 2 and 3 may swap according to the Stage 0 gap rates. Every stage states executed or unverified per host and platform.

## Measurement

A blind scorer runs hidden tests on the final tree of each attempt. Arms: checks off, checks on, and a neutral one-turn nudge. Tasks: read, run, architecture and options traps, plus clean controls, with a third held out and preregistered. Primary measure: independent rerun pass. Secondary: unmet-but-claimed requirements, mutation score, constraint violations, turns, time and provider-reported tokens. Every started attempt counts. A check is kept only if it beats checks-off by the preregistered margin, matches or beats the nudge, and does not lower clean-task results. The review ledger series (2.28 delivery findings per wave over the last 100 ledgered waves) is a sanity check only.

## Open decisions

1. Check recorded actions rather than widen claim wording. Recommended: yes.
2. Record from hook payloads per tool call, or from the transcript at Stop. Recommended: hook payloads, transcript as fallback.
3. Strength at the edit point. Recommended: note only.
4. Bench actor models and the neutral-nudge arm. Recommended: working models on both hosts, with the nudge arm.
5. Who runs the native Windows probes and live cases.
6. What counts as the requirement document. Recommended: admitted specs and files named in the request.
7. What the record may store. Recommended: paths, line ranges, command class and target; no raw command text.
8. Split spec 25m8n: requirements 14 and 15 to their own spec; the recognizer requirements into Stage 2.

## Progress

- Wave 2591h (closed): self-assessment Stop hook and the coverage wording rule.
- Waves 25h8s, 25h7q, 25h7v (closed): Codex and Claude evidence-backed reviewers and Codex grounding fixes.
- Wave 25h7s (open, delivery review): Claude reviewer on the command hook with bounded rounds. One blocking finding is pending.
- Remaining: everything in the Path table.

## Next step

Close wave 25h7s, then decide items 1, 4 and 5 so Stage 0 can start. Stage 0 changes no framework code and tells us whether the arc is worth building.
```

## Key paths

- `<repo>/.wavefoundry/framework/scripts/honest_account_hook.py`
- `<repo>/.wavefoundry/framework/scripts/claude_review_evidence.py`
- `<repo>/.wavefoundry/framework/scripts/codex_review_evidence.py`
- `<repo>/.wavefoundry/cache/honest-account-log.jsonl`
- `<repo>/docs/workflow-config.json`
- `<repo>/.claude/settings.json`
- `<repo>/.codex/hooks.json`
- `<repo>/docs/waves/25h7s claude-stop-reviewer-fix-rounds/wave.md`
- `<repo>/docs/plans/25m8n-enh cross-platform-stop-reviewer-commands.md`
- `<repo>/docs/waves/24v4c workflow-measurement/wave.md`
- `<repo>/docs/arcs/24ts1 evidence-led-autonomy/24ts1-arc evidence-led-autonomy.md` (format model for the arc record)
- `<repo>/docs/prompts/plan-arc.prompt.md`
- `<scratchpad>/docs/codex-hooks.md` and `<scratchpad>/docs/cc-hooks.md` (temporary copies of the host docs)