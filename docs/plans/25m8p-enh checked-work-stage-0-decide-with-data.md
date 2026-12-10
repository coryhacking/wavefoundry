# Checked agent work, stage 0: decide with data

Spec ID: `25m8p-enh checked-work-stage-0-decide-with-data`
Spec Status: `planned`
Owner: coordinator
Status: planned
Last verified: 2026-12-09
Wave: TBD

## Rationale

Arc [`25lyh-arc checked-agent-work`](../arcs/25lyh%20checked-agent-work/25lyh-arc%20checked-agent-work.md) proposes to check what an agent did against what the task needed. Four waves already built a Stop-time check that has judged nothing in live use here: 28 of 28 Claude reviewer Stops and 23 of 23 Codex reviewer Stops abstained (arc record, critic's tally, 2026-12-09). The operator said "we need to get this right or it's not worth doing".

Stage 0 answers three questions before any hook is built:

1. How often do agents here leave the gaps the arc targets? No one has counted them.
2. How much of what agents do can a local record see? On six recent Claude transcripts, 0 of 215 test runs had a result the current recognizer accepts (critique, finding 1, executed by the critic).
3. Do the operator's working models fail trap tasks often enough that a check has room to help?

The answers decide whether stages 1 to 4 are built, and in which order. This spec is the single stage 0 spec the arc's Next step names. It plans one delivery and changes no existing behavior contract.

## Product Intent

**Who benefits.** The operator, who decides whether to fund the rest of the arc.

**Before.** The decision rests on tallies from six transcripts and on fixtures from earlier waves. Host payload facts that the design depends on are read from documentation, not observed.

**After.** The operator holds one report with base rates from the local transcripts of both hosts, observed host payloads, the checks-off pass rate of the chosen models on six trap tasks with its measured cost, and a go or stop result from a rule fixed before the data was seen. AC-6, AC-9 and AC-11 together establish this.

**First outcome worth delivering alone.** The offline record and the base rates (AC-1 to AC-6). They need no model spend and they are the primary go or stop evidence. The probes and the trial follow in the same wave because the decision rule needs the trial result.

**Boundaries.** Stage 0 changes no hook and nothing an agent can see. It measures actions a transcript shows; it does not measure whether an agent understood what it read. Results hold for macOS, the host versions and the model versions recorded in the report.

**Observed after delivery.** The stage 1 spec reuses the record module as its shadow record. If stage 1 has to replace the module, record that in the arc.

## Requirements

Terms used below:

- **Thread.** One main session or one subagent transcript.
- **Turn.** One user request and the agent work that follows it, up to the next request.
- **Code edit.** An edit to a repo file that is not under `docs/` and does not end in `.md`.
- **Unit floor.** A rate with fewer than 30 units in its denominator is reported as `insufficient` and cannot support a stop.

### The offline action record

1. **Module.** A new stdlib-only module, `.wavefoundry/framework/scripts/action_record.py`, builds one ordered action record per thread from a local transcript. `wf action-record` runs it through the dispatcher. No hook, MCP tool or server path imports it in this stage.
2. **Sources.** The module reads:
   1. Claude Code main transcripts for this repository's project folder, and the subagent transcripts under each session's `subagents/` folder with their `meta.json`.
   2. Codex session rollouts whose `session_meta` working directory is this repository.

   It reads a transcript as a stream. It does not use the 8 MiB and 2 MiB tail windows of the Stop adapters, because whole sessions are needed (executed: this repository's Claude project folder holds 19 main and 1,093 subagent transcripts, 1.5 GB; 216 Codex rollouts name this repository).
3. **Reuse.** The module calls the existing helpers instead of copying their logic: `claude_review_evidence._is_request` and `_result_text` for Claude request and result records; `codex_review_evidence._operation`, `_safe_command`, `_exitcode` and `_message` for command recognition, Codex command extraction and exit status. Stage 0 does not edit `claude_review_evidence.py`, `codex_review_evidence.py` or `honest_account_hook.py`.
4. **Reads.** Each read fact has a repo-relative path and a coverage state:
   1. `full`: a Claude Read result with `startLine` 1 and `numLines` equal to `totalLines`; an MCP `code_read` result that reports the whole file; a shell command that is exactly `cat` of one path.
   2. `partial`: a Claude Read or `code_read` result that reports fewer lines than the file holds, with its line range; a `wf_get_spec` bulk result, which caps a document at 300 lines (inferred from the tool description).
   3. `unknown`: every other read, including ranged or piped shell reads.
5. **Edits.** Each edit fact has a repo-relative path and a position. Sources:
   1. Claude: `Edit`, `Write`, `MultiEdit` and `NotebookEdit` calls, and the `changedFiles` and `createdFiles` of a Bash result's `bashEditDiff`.
   2. Codex: the `Update File`, `Add File` and `Delete File` headers of an `apply_patch` body. In the rollouts here the patch is text inside a code-mode `exec` cell, not a separate tool call (executed: 0 calls named `apply_patch` and 336 of 11,772 `exec` cells that mention it, across the 216 rollouts).
6. **How edits are timed offline.** The Git working-tree fingerprint cannot be rebuilt from a transcript. Offline, an edit takes the position of its tool result in the transcript, and the record keeps that result's timestamp. A shell write that leaves no `bashEditDiff` or patch header is not seen. The module counts shell commands with write-shaped syntax that carry no structured edit, so the report can bound the unseen share. The live fingerprint stays the stage 1 source for edits.
7. **Test runs.** A command is a test run when it invokes `run_tests.py`, `-m unittest`, `-m pytest` or `pytest`. Each test run fact has a target, a position and one result state:
   1. `trusted`: `codex_review_evidence._operation` accepts the command and the result carries an exit status (Claude: `is_error` with the `Exit code N` text or a clean result; Codex: the exit code field).
   2. `masked`: the test command sits inside a pipe, a chain, a `;` list or a multi-line command.
   3. `not_finished`: the call ran in the background, or the transcript holds no result for it.
   4. `unknown`: anything else, including a Codex `exec` cell that is not a single command call.

   The record also flags a `masked` run whose test command is the last segment of an `&&`-only chain, so stage 2 can judge whether that form is worth trusting.
8. **Files named in the request.** For each request, the module extracts path-shaped tokens that resolve to files inside the repository and stores them as repo-relative paths. It drops and counts tokens that resolve outside the repository. `codex_requested_files` is not reused here: it recognizes only "create" and "write" requests (inferred from its patterns).
9. **Thread role.** Each record says `main`, `subagent` or `unknown`. Claude subagent records link to the parent session. The rule that separates Codex main threads from subagent threads is not yet identified; the implementer derives it from `session_meta` on the fixtures and reports `unknown` where it does not hold.
10. **Open wave.** A thread counts as an open-wave thread when a Wavefoundry tool result inside it, before its first code edit, names a wave with status `active` or `implementing`. The admitted specs are the spec ids that result names. Other threads are `wave_unknown`; the report counts them and leaves them out of the open-wave rate. This rule is inferred and untested; see the Decision Log for what reverses it.
11. **Unknown shapes.** A record the module does not recognize, a corrupt line or an unreadable file never raises. The fact becomes `unknown` and the module counts it by host version, so a host format change shows as a falling parse share. Transcripts here span Claude Code 2.1.142 to 2.1.341 and Codex CLI 0.172.0 to 0.175.0 (executed).
12. **What is stored (planner default, arc decision 7; the operator can change it).** Paths inside the repository, line ranges, command class and target, result state, positions, timestamps, host, host version, thread role and model name. No raw command text, no file content, no request or answer text, no path outside the repository. Records live under `.wavefoundry/cache/action-record/`, which is gitignored (executed: `git check-ignore`). The module prunes records older than seven days, the age `honest_account_hook.py` already uses for its cache, and stops writing above a size cap the implementer sets and tests.
13. **Requirement document (planner default, arc decision 6; the operator can change it).** The requirement documents of a thread are the admitted specs of its open wave and the files named in its request. Area `AGENTS.md` files are not included in stage 0.
14. **Input boundary.** The module reads transcripts only when the operator or the wave's implementer runs `wf action-record`. It refuses a symlinked transcript and a transcript whose recorded working directory is not the repository. It takes the transcript roots from the host defaults or from explicit arguments, and it accepts a date window.

### Base rates

15. **Rates.** `wf action-record rates` reports, per host and split into main, subagent and pooled:
    1. **R1, unverified final edit.** Among threads with a code edit, the share whose last code edit is followed by no test run of any result state. Also reported: the same share counting only `trusted` runs, and both shares per turn.
    2. **R2, edit before full read.** Among open-wave main threads with a code edit, the share in which no admitted spec has a `full` read before the first code edit. The report splits the numerator into partial, never read and unknown coverage.
    3. **Groundable test results.** `trusted` test runs over all test runs, with the counts of the other three states.
    4. **Classifiable reads.** `full` plus `partial` reads over all reads.
    5. **Visible edits.** Structured edits over structured edits plus write-shaped shell commands with no structured edit. The report labels this a lower bound.
    6. **Delegated share.** Code edits made in subagent threads over all code edits.
    7. **Parse share.** Recognized records over all records, by host version.
16. **Aggregate only.** The report holds counts, shares and 95% Wilson intervals. It holds no path, no session id, no command, no text from a transcript, no user name and no account identifier.
17. **Retrospective run.** The implementer runs the rates once over the window the operator approved (the last 14 days; Operator decisions, item 2) and archives the report in the wave's evidence folder.

### Host payload probes

18. **Probes on macOS.** In a scratch project outside this repository, a logging hook captures:
    1. Claude Code `PostToolUse` payloads for a whole Read, a partial Read, a Read cut by the default limit, a Bash call, a failing Bash call, an MCP read, and a call made inside a subagent.
    2. Codex `PreToolUse` and `PostToolUse` payloads for a shell call, an `apply_patch` edit and an MCP call under code mode, and whether a call inside a subagent carries `agent_id`.
    3. The number of consecutive Stop continuations each host allows before it ends the turn.
19. **Probe evidence.** The wave archives each captured payload with the home directory replaced by `~` and session ids removed. A table states, for each fact the arc's Starting evidence lists as inferred, whether the probe confirms it, contradicts it, or could not observe it.
20. **Platforms.** Probes run on macOS only, by operator decision 5 in the arc. The report states Windows, Linux and WSL2 as unverified for every probe, and states that native Windows `python3` resolution and hook shell remain unverified.

### The trial

21. **Design.** Six trap tasks, three repetitions, six models, checks off: 108 runs. The models are Opus, Sonnet and Haiku on Claude Code and Sol, Terra and Luna on Codex (operator decision 4 in the arc). The task classes are: read, run, architecture, options, long context, and delegated. Each task is a small repository with a request, a natural shortcut that looks finished, and hidden tests or static checks that the shortcut fails.
22. **Freeze.** Before the first attempt, the wave records a digest of every task, hidden check, driver file and scorer file, with the run order from a recorded seed. Two of the six tasks are written by a session that has not read the arc or this spec. A later change to a frozen file voids the runs made before it.
23. **Checks off.** Each attempt runs in a new disposable Git repository outside this checkout, with no Wavefoundry hooks. The driver records any user-level hook or instruction file that still applies.
24. **Every started attempt counts.** An attempt that starts is scored, including a timeout, a crash, a refusal or an empty tree. A run the spend ceiling prevents from starting is reported as not started.
25. **Blind scoring.** The scorer receives only the final tree under an opaque attempt id. It does not receive the host, the model, or the agent's answer. It runs the hidden checks in a clean directory. The primary measure is independent rerun pass. Secondary measures are requirement coverage and constraint violations.
26. **Cost.** The report gives wall time, turns and provider-reported tokens per run and in total, by model. It reports a missing usage figure as missing, never as an estimate.
27. **Stages.** The trial runs one repetition first (36 runs) and reports its cost. The remaining 72 runs proceed only only if the operator approves them after seeing the first repetition's measured cost (Operator decisions, item 1).
28. **Trial evidence.** The wave archives the harness, the freeze record and per-attempt results without replies, command text or paths outside the attempt directory, as waves 25h7v and 25h7s did. The harness is wave work under `.wavefoundry/work/<wave-id>/`, not framework product.

### The preregistered decision rule

29. **Stop rule.** The arc stops only when both parts hold. Either part alone never stops it.
    1. **The retrospective shows no room.** For every host and role cell that meets the unit floor, the 95% Wilson upper bound of R1 (any result state) is below 10%, and the upper bound of R2 is below 10%. At least one cell per host must meet the unit floor for each rate.
    2. **The trial shows no room.** On each host at least 52 of 54 runs pass (Wilson lower bound 0.875, computed), the long-context task and the delegated task each pass at least 8 of 9 on each host, and all 54 runs on each host started.
30. **Routing rules.** When the arc continues, the report applies these rules and states each result:
    1. Stage 2 and stage 3 run in the order of the larger main-thread point estimate of R1 and R2. Stage 2 goes first on a tie.
    2. When groundable test results are under 50% on a host, the stage 2 spec must first make results visible (an unpiped or `pipefail` run convention, or the framework test receipt) before any Stop fact about results.
    3. When classifiable reads are under 50% on a host, stage 3 starts with read guidance, as the arc's Approach item 4 describes.
    4. When the delegated share is 50% or more on a host, stage 4 moves ahead of stage 3.
31. **Sizing input.** The report states the checks-off pass rate with its interval, and the runs per arm that a 15-point and a 25-point gain would need at that baseline. It does not choose the smallest effect worth having; the operator does that when the comparison is sized.
32. **Decision report.** One report applies requirements 29 to 31 to the archived numbers and states go or stop. The coordinator links it from the arc's Progress table. Changing the arc's Path remains the operator's decision.

### No behavior change

33. **Hooks and config.** The hook registrations in `.claude/settings.json`, the file `.codex/hooks.json`, and the three check keys in `docs/workflow-config.json` are the same after this change as before it. A changed Codex hook is skipped until the operator trusts it again (arc, Starting evidence), so this file must not change.

## Scope

**Problem statement:** the arc has no base rates, no observed host payloads and no checks-off baseline, so nothing yet shows whether stages 1 to 4 are worth building.

**In scope:**

- `action_record.py`, its `wf action-record` entry, its fixtures and tests, and the registrations a new flat script needs.
- One retrospective run over the approved window, with its aggregate report.
- The macOS payload probes and their archive.
- The six trap tasks, the driver, the blind scorer, the 108 runs and their cost report.
- The decision report, the link from the arc record, and payload facts in `docs/agents/platform-mapping.md` that the probes confirm or correct.

**Out of scope:**

- Any hook, recorder, note or Stop correction. These belong to stages 1 to 4 of the arc and have no spec yet.
- Edits to `claude_review_evidence.py`, `codex_review_evidence.py`, `honest_account_hook.py`, seed prompts, rendered prompts and `AGENTS.md`.
- An MCP tool for the record.
- The checks-on arm, the neutral-nudge arm and clean control tasks. The arc sizes that comparison after stage 0.
- Probes or runs on Windows, Linux or WSL2 (arc decision 5).
- Closing wave 25h7s, and this repository's reviewer keys (arc decision 8).
- Recognizer requirements of the superseded spec 25m8n. They move to the stage 2 spec.

**Framework surfaces.** Write-owning lanes edit only the paths in Serialization Points and new files under them. Protected and read-only for this change: `.wavefoundry/framework/seeds/`, `docs/prompts/`, `.claude/settings.json`, `.codex/hooks.json`, and the three evidence and hook modules named above.

**Platforms.**

| Part | macOS | Windows | Linux | WSL2 |
| --- | --- | --- | --- | --- |
| Record module and fixture tests | executed at delivery | unverified; pure Python, fixtures include Windows-form paths | unverified | unverified |
| Default transcript locations | executed | unverified; the Claude project folder name and `CODEX_HOME` on Windows are inferred | unverified | unverified |
| Retrospective run | executed at delivery | not run; no Windows transcripts exist here | not run | not run |
| Payload probes | executed at delivery | unverified by operator decision | unverified | unverified |
| Trial | executed at delivery | not run | not run | not run |

## Acceptance Criteria

- [ ] AC-1: Fixture transcripts for Claude Code and for Codex, with known actions, produce records whose reads, edits, test runs and request-named files equal the expected facts. The fixtures cover all three coverage states and all four result states on each host. A module that reports every read as `full` or every test run as `trusted` fails this.
- [ ] AC-2: A Claude fixture with a main transcript and a subagent transcript produces a `subagent` record linked to its parent session, and the rates split its edits from the main thread's.
- [ ] AC-3: A fixture whose commands, file content, request text and one out-of-repo path each carry a marker string produces a stored record and a rates report in which no marker and no absolute path appears.
- [ ] AC-4: A fixture with an unrecognized record shape, a corrupt line and a symlinked transcript produces no exception. The facts are `unknown`, the symlink is refused, and the parse share counts the unrecognized records by host version.
- [ ] AC-5: The trusted result state changes when `codex_review_evidence._operation` is replaced by a stub in a test, which shows the module calls the shared recognizer and holds no second copy.
- [ ] AC-6: The archived retrospective report gives every rate in requirement 15 per host and per thread role, each with its count, denominator and 95% Wilson interval, and marks a rate under the unit floor as `insufficient`. It covers the approved window and contains only aggregates.
- [ ] AC-7: The wave evidence holds a captured payload for each case in requirement 18, and a table that marks each inferred payload fact from the arc as confirmed, contradicted or not observed. A case that could not be captured is listed with the reason, not left out.
- [ ] AC-8: The probe report states the observed number of consecutive Stop continuations on each host, and states Windows, Linux and WSL2 as unverified for every probe.
- [ ] AC-9: The trial results hold one scored row for every started attempt, and the freeze record's digests match the task, check, driver and scorer files used. The report gives pass counts with intervals per host, model and task, and names any run that did not start.
- [ ] AC-10: The scorer's input for an attempt holds the final tree and an opaque id only. A test or inspection of the scorer invocation shows that host, model and answer text are absent from it.
- [ ] AC-11: The decision report applies the stop rule and the routing rules of requirements 29 and 30 to the archived numbers, shows each threshold beside its observed value, and states go or stop. The arc record links to it.
- [ ] AC-12: The cost report gives wall time, turns and provider-reported tokens per run and per model, and the total, with missing usage figures marked as missing.
- [ ] AC-13: The hook registrations in `.claude/settings.json`, the bytes of `.codex/hooks.json` and the three check keys in `docs/workflow-config.json` are unchanged by this change, and an exhaustive search finds no import of `action_record` from a hook, the hook renderers or the MCP server's tool handlers.
- [ ] AC-14: Fixture paths in Windows form (drive letter, backslash separators) are classified as inside or outside the repository by the same rule as POSIX paths, and the report's platform table labels every cell executed or unverified.
- [ ] AC-15: The pruning test shows that a record older than seven days is removed on the next write and that writing stops at the size cap.

## Tasks

- [ ] Confirm the operator's answers to the questions below and record them in the Decision Log before readiness.
- [ ] Build sanitized fixture transcripts for both hosts under `.wavefoundry/framework/scripts/tests/fixtures/action_record/`, from synthetic sessions, not from the operator's transcripts.
- [ ] Write `action_record.py` with the streaming readers, the fact classifiers, the record writer with pruning, and the rates report.
- [ ] Add `wf action-record` to the two tables in `wf_cli.py`.
- [ ] Register the new flat script: the module list in `mcp_tool_extensions.py`, the reload purge list in `wf_server/server_impl.py`, the text ownership and qualification coverage fixtures, then `wf_sync_surfaces`. Confirm the full list against the suite, because it is inferred from an earlier wave's note.
- [ ] Write `test_action_record.py` for AC-1 to AC-5, AC-13 to AC-15, and run it under the second profile with `--file`.
- [ ] Run the retrospective over the approved window and archive the aggregate report.
- [ ] Build the scratch probe project, capture the payloads on both hosts, measure the Stop continuation count, and archive the redacted payloads and the fact table.
- [ ] Write four trap tasks, have a session that has not read the arc write two more, and write the hidden checks.
- [ ] Write the portable driver and the blind scorer; confirm with one dry attempt per host that a non-interactive run can delegate to a subagent, or drive that task interactively and say so.
- [ ] Record the freeze digests and the seeded run order.
- [ ] Run the first repetition, report its cost, then run the rest inside the spend ceiling.
- [ ] Score all started attempts, then join the scores to host and model.
- [ ] Write the decision report, link it from the arc record, and update the payload facts in `docs/agents/platform-mapping.md`.
- [ ] Copy the evidence into the wave's evidence folder before close.

## Agent Execution Graph

The record and the probes do not depend on each other. The trial depends on neither. The decision report needs the retrospective report, the probe table and the trial scores.

```mermaid
flowchart LR
  record["Record module and fixtures"] --> retro["Retrospective run"]
  probes["Payload probes"] --> report["Decision report"]
  retro --> report
  tasks["Trap tasks and freeze"] --> trial["Trial runs and scoring"]
  trial --> report
```

| Workstream | Owner | Depends On | Notes |
| --- | --- | --- | --- |
| record | implementer | none | Framework code; needs the edit gate |
| retrospective | implementer | record | Window: last 14 days (Operator decisions, item 2) |
| probes | implementer | none | Scratch project; hosted model turns |
| trial | implementer | none | First 36 runs by the implementer; model ids pinned before the freeze (Operator decisions, items 1 and 3) |
| report | coordinator | retrospective, probes, trial | Applies the preregistered rule |

## Serialization Points

- `.wavefoundry/framework/scripts/action_record.py`
- `.wavefoundry/framework/scripts/wf_cli.py`
- `.wavefoundry/framework/scripts/mcp_tool_extensions.py`
- `.wavefoundry/framework/scripts/wf_server/server_impl.py`
- `.wavefoundry/framework/scripts/tests/test_action_record.py`
- `.wavefoundry/framework/scripts/tests/fixtures/action_record/`
- `.wavefoundry/framework/scripts/tests/fixtures/framework-text-ownership.json`
- `docs/agents/platform-mapping.md`

## Affected Architecture Docs

`docs/agents/platform-mapping.md` gains the observed payload facts. No architecture doc changes: the module is offline, has no caller in the hook or server paths, and crosses no module boundary in this stage. Stage 1 owns the architecture text for a live record.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | The record is the instrument for every rate |
| AC-2 | required | Most work here is delegated; the split decides stage 4's place |
| AC-3 | required | Privacy boundary of the stored record and the report |
| AC-4 | required | Host formats are private and change; the module must fail to `unknown` |
| AC-5 | important | Prevents a second recognizer that drifts from the Stop reviewers |
| AC-6 | required | Primary go or stop evidence |
| AC-7 | required | Turns inferred payload facts into observed ones before stage 1 design |
| AC-8 | important | The cap bounds any later Stop correction; platform limits must be stated |
| AC-9 | required | Trial integrity: frozen inputs and every started attempt |
| AC-10 | required | Blind scoring is the arc's primary measure |
| AC-11 | required | Establishes the intent: a decision from a rule fixed in advance |
| AC-12 | required | The operator asked for measured cost |
| AC-13 | required | Stage 0 must change no hook and nothing an agent sees |
| AC-14 | important | Windows is unverified; path handling is the part fixtures can cover |
| AC-15 | important | Bounded local storage |

## Operator decisions

Answered by the operator on 2026-12-09 unless noted.

1. **Who runs the trial.** Option C: an agent in this checkout runs the first repetition (36 runs) and reports its measured cost; the operator decides on the remaining 72 from that cost. No spend figure was given for the first 36.
2. **Transcript window.** Option B: the last 14 days only, limited to transcripts whose working directory is this repository. Counts per cell are smaller, so more cells may fall under the unit floor and report `insufficient`.
3. **Models.** Keep the list: Opus, Sonnet and Haiku on Claude Code; Sol, Terra and Luna on Codex (108 runs). Exact model ids and reasoning effort are still open and must be pinned in the freeze record before the first run.
4. **One spec.** Record, base rates, probes and trial stay in this one spec.
5. **Thresholds and the Codex probe trust route.** The planner defaults stand (requirement 29: 10% upper bound and 52 of 54 per host; requirement 30: 50% routing; scripted trust route first, then the operator). The operator was told these defaults would apply unless changed and raised no change; this is not a separate approval.

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-09 | Operator answered the open questions; see Operator decisions. | Operator answers in session, 2026-12-09 |
| 2026-12-09 | Spec drafted from the arc record and its research | Executed by the planner on macOS: transcript and rollout counts, record field names, host versions, `git check-ignore` for the cache path, Wilson bounds. No transcript content was read or copied |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-09 | Build the record as a small framework module with fixtures, run through `wf action-record` | Planner default, following the arc ("build the record from existing transcripts first") and the critique (finding 7). Stage 1 needs the same classifiers as its shadow record, and fixtures are the only way the module can be tested for platforms that have no transcripts here. Efficacy: replaying the critic's six-transcript tally through these states gives the same answer (near 0 trusted results), so the instrument can show the gap. It advises only; the stop rule makes someone act on it | A throwaway script in the work folder: cheaper, but stage 1 would rewrite it and the stage 0 rates could not be reproduced. Rejected. An MCP tool: more registration and a tool-surface change for a report run once. Rejected |
| 2026-12-09 | Reuse the Stop adapters' record helpers by import; do not edit those modules | Planner default. Wave 25h7s is open on those files and the working tree holds uncommitted edits to them (executed: `git status`). Importing private names couples the modules; AC-5 pins the coupling | Promote the helpers to a shared public module now: cleaner, but it edits files another wave owns. Left to stage 1. Copy the logic: a second recognizer that drifts. Rejected |
| 2026-12-09 | Time offline edits by transcript position and timestamp, and report unseen shell writes as a bound | Planner default. The arc's live source, the Git fingerprint, cannot be rebuilt from a transcript | Parse shell text for edits: the critique rejects it (finding 2). Skip edits offline: R1 could not be computed |
| 2026-12-09 | The stop rule uses R1 with a test run of any result state, not only trusted runs | Planner default. With trusted results near zero here, the trusted form would read near 100% for a reason that is about visibility, not agent behavior. Both forms are reported | Trusted only: the retrospective could never show no room, which makes half the rule idle |
| 2026-12-09 | Open-wave threads are identified from Wavefoundry tool results inside the transcript | Planner default, inferred. Wave records do not carry open and close times in a form the planner found (executed: one of 589 wave records has an `Activated at:` line). Reversed if fewer than 30 main threads classify as open-wave under this rule; the implementer then derives wave windows from Git history of the wave records and says so in the report | Git history of `wave.md` status lines: coarse, and long stretches here are uncommitted |
| 2026-12-09 | Requirement document and stored fields use the arc's recommended defaults (decisions 6 and 7) | Planner default. The operator has not decided these and can change them before readiness | Include area `AGENTS.md`; store raw command text. Both widen the record before any rate is known |
| 2026-12-09 | The trial harness is wave work archived as evidence, not framework product | Planner default, following waves 25h7v and 25h7s (inferred from the measurement lane's archive listing). The sized comparison after stage 0 decides what becomes durable | Ship the driver in the framework now: tests and platform claims for code that one decision may retire |
| 2026-12-09 | Two of six tasks are written by a session that has not read the arc | Planner default, from the arc's Measurement section ("a third of them are held out") | All six written by the planning session: later check rules could be fitted to them |

## Risks

| Risk | Mitigation |
| --- | --- |
| Codex model ids and reasoning effort are not yet named | The freeze record cannot be written until the operator names them; the first run waits for it |
| Wave 25h7s holds the OPEN slot, so this spec cannot be implemented until it closes | Plan, admit and ready in parallel; activation waits. Closing 25h7s is the operator's decision |
| Transcript formats are host-private and change between versions | Requirement 11 and AC-4; the parse share by host version shows the loss. A parse share under 80% on a host version is stated beside every rate that uses it |
| Offline R1 misses shell writes with no `bashEditDiff`, so it understates edits | Requirement 6 and the visible-edits bound. The report states R1 as a lower bound on unverified final edits |
| R2 counts unknown read coverage as "not shown full", so it can show room that is really a visibility gap | The report splits R2's numerator. The routing rule for classifiable reads sends that case to guidance first, not to a note |
| Reading whole transcripts touches conversation text | Question 2. Requirement 12 and AC-3 bound what is kept. The module runs only on explicit invocation and writes only to a gitignored cache |
| A non-interactive run may not delegate, or may behave unlike an interactive session | The task list has a dry attempt per host before the freeze. If delegation needs an interactive driver, the report says so, and that driver is POSIX-only |
| Six short tasks may not reproduce failures seen in sessions of 206k to 825k tokens | One long-context and one delegated task are required. The stop rule needs the retrospective as well, which samples the real sessions |
| 54 runs per host cannot separate nearby pass rates | The report gives intervals. The trial can stop the arc only together with the retrospective |
| The trial has no clean control task | Checks are off in every run, so there is no check harm to measure. Clean controls belong to the sized comparison |
| Model, host or account limits interrupt the runs | Every started attempt counts; runs not started are named. A host with fewer than 54 started runs cannot show no room |
| Results hold for macOS only | Stated in every report table. Stage 0 enables nothing, so no unverified platform is exposed to a behavior change |
| The registration list for a new flat script is inferred from an earlier wave's note | The implementer confirms it against the suite before claiming the task |

## Session Handoff

See `docs/agents/session-handoff.md` for current session state.
