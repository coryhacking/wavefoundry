# Adversarial review of the draft plan

Owner: Engineering
Status: active
Last verified: 2026-12-09

The body below is the critic report from read-only research run `wf_4f86de3c-877` (Fable model, 2026-12-09) for arc `25lyh-arc checked-agent-work`, copied unchanged except that local paths are replaced with `<repo>`, `~` and `<scratchpad>`. Its facts are labelled executed, inferred or report by the author; the arc record states which ones were rechecked.

## Adversarial review: "checking agent claims to raise output quality" plan (2026-12-09)

**Verdict: proceed with named changes.** The change of unit (recorded actions instead of claim wording), the shadow-first order and the kill rules are right and should be kept. Three parts of the plan as written would fail: the record cannot ground exit status or read coverage for the command shapes this repository's agents actually use; the kill rule can stop the arc on a bench that does not reproduce the failure; and the Stop half still depends on claim wording, which is the narrowing that happened before. Each has a concrete fix below.

**Labels.** Executed = I ran or observed it in this session on macOS. Inferred = read in code or docs. Unknown = not established. Repository paths are under `<repo>/`. Host docs are the saved copies in `<scratchpad>/docs/`.

**Tooling.** Wavefoundry MCP tools loaded through ToolSearch and were callable (`wf_current_wave`, `code_read` executed). Gapfill: shell reads for the JSONL log, host transcripts, the saved host docs and line-ranged file reads, because they are outside the index or need tallies. Nothing was edited, no gate opened, no ledger event recorded.

## Findings, ranked by consequence

### 1. The record cannot tell whether tests passed for the commands agents really run

**Evidence (executed).** In the same six most recent Claude transcripts the plan used (`~/.claude/projects/<project>/*.jsonl`):
- 1,273 of 1,323 Bash commands contain a pipe, `;`, `&&` or a newline.
- 215 commands name `run_tests.py`, `-m unittest` or `pytest`. 213 of those are piped or chained (for example into `tail`), 18 ran with `run_in_background`, and 0 of 215 pass the recognizer's `[A-Za-z0-9 ./_=-]+` test (`codex_review_evidence.py` L133-135, executed read).

**Evidence (inferred).** The plan says a record of structured payloads "avoids parsing Exit code N text". The host-capabilities report says the opposite: Claude's Bash `tool_response` documents `stdout`, `stderr`, `interrupted`, `isImage`, and a failure arrives through PostToolUseFailure as an `error` string whose first line is `Exit code N`. I found no structured exit-code field in `cc-hooks.md` (executed grep, no match beyond hook exit codes).

**Failure scenario.** `python3 run_tests.py | tail -5` exits 0 whatever the suite did. The record either reports "last run passed" (false quiet, and a false basis for "tests ran after the last edit") or says "unknown" for about 99% of test runs here, which reproduces today's 28 of 28 abstains with more machinery. Background runs report their result later through a notification, not through that call's PostToolUse.

**Change to the plan.**
- State in Stage 0 that exit status is not available as a structured field on Claude until a probe shows otherwise, and add that probe.
- Make "result known" a three-way fact: status trusted (simple command or `pipefail`), status masked (pipeline or chain), not finished (background).
- Add a Stage 0 measure: share of test runs whose result is groundable. Put a kill rule on it, the same way the plan does for reads.
- Consider reading the framework receipt (`.wavefoundry/framework/test-cache.json`, hash-bound) as the result oracle for this repository, and a documented wrapper or `set -o pipefail` convention for targets. That is a feedforward change the check then verifies.

### 2. Read coverage is mostly unclassifiable here, and edits through the shell are invisible

**Evidence (executed, same six transcripts).** Tool counts: Bash 1,323, Write 32, Edit 26, Read 18. Of 853 Bash commands containing `cat`, `sed -n`, `head` or `tail`, 778 use a ranged form and 7 are a plain whole-file `cat`. A loose pattern for heredocs and redirects matches 657 Bash commands; that is an upper bound, not a count of edits.

**Evidence (context).** This session's own host guidance tells the agent to read with `cat`, `head` or `sed -n` and to make small edits with `sed` or heredocs. The host is steering work into the shell.

**Failure scenario.** "Edits after the last test run" needs the edit times. With 58 native edits against a much larger volume of shell writes, the record misses most edits, so the Stop check stays quiet in exactly the case it exists for. For reads, the plan's own kill rule (fewer than half classifiable) will very likely fire, and Stage 3 falls back to "native Read and `code_read` only", which is 18 calls in six sessions.

**Change to the plan.**
- Do not parse shell text to find edits. Use the Git working-tree fingerprint the hook already computes (`honest_account_hook.py`, fingerprint section from L238) at each PostToolUse, so "tree changed since last trusted test run" is a filesystem fact on every platform and shell.
- For reads, treat `cat` of one path as full and everything else as unknown, and say now that Stage 3 depends on moving reads to tools that report coverage. That makes Stage 3 partly a guidance change (read specs with Read or `code_read`), which the record then verifies. Without it Stage 3 has nothing to check.
- `wf_get_spec` in bulk mode caps at 300 lines (hooks-here report, inferred). Count it as partial.

### 3. The kill rule can stop the arc on a bench that does not reproduce the failure

**Evidence.** Stage 0 says "pilot pass rate above about 85% on trap tasks ... or retrospective gap rates near zero: stop the arc". The pilot is 4 small trap tasks, 3 repetitions. The recorded failures in this lineage came from long sessions (206k to 825k tokens, spec 25frl per the lineage report, not rechecked) and from delegated work. A fresh short task with a strong model will likely pass.

**Failure scenario.** The pilot passes at 11 of 12, the arc stops, and the real gap (long context, compaction, subagent hand-backs) was never sampled. Twelve runs cannot distinguish 85% from 60% anyway.

**Change to the plan.**
- Make the retrospective pass the primary go or no-go evidence, and include the subagent transcripts: 850 exist under `<session>/subagents/` (executed count).
- Change "or" to "and": stop only if both the retrospective gap rates and the pilot show no room.
- Add at least one long-context and one delegated trap task to the pilot, or state that the pilot covers short tasks only.

### 4. The Stop half still starts from claim wording

**Evidence (inferred).** Stage 2 corrects "pass claims with no run"; Stage 3 corrects "when the answer claims a read the record contradicts". Both need a recognizer for the claim sentence. The lineage shows four rounds of recognizer repair and a held-out miss on a reordered sentence.

**Failure scenario.** The record is general but the trigger is not. Each new claim shape ("verified", "confirmed against the spec", "compared both options") needs another recognizer, and the arc narrows again to the shapes that have fixtures.

**Change to the plan.** Make the Stop intervention obligation-driven, not wording-driven. When the record shows a gap (tree changed after the last trusted run; requirement document partly read; a file named in the request never opened), deliver the facts, whatever the answer says. Claim recognition then only decides between "quiet" and "note" for turns with no edits. This also gives a partial answer for "evaluated options" without a new recognizer: list which named alternatives' files were opened.

### 5. The edit-point note will misfire on delegated and resumed work

**Evidence.** A subagent receives the spec text inside its prompt (this lane's task carried the whole plan inline; executed observation). Root `CLAUDE.md` imports `AGENTS.md` with no tool call (executed, project instructions). The plan lists `@file` mentions and compaction but not prompt-carried content, auto-loaded instruction files, or content returned by an MCP tool that is not a file read (`wf_get_spec`, `wf_current_wave`).

**Failure scenario.** Every implementer subagent gets "you have not read the spec in full" before its first edit although the spec is in its prompt. The note becomes noise, and agents learn to `cat` the file to silence it, which costs tokens and adds nothing.

**Change to the plan.**
- Scope the first version to the main agent of a session with an open wave, and skip payloads that carry `agent_id` until the subagent case has its own rule.
- Count `wf_get_spec` and instruction-file auto-load as known sources.
- Measure false notes in shadow mode before any note is shown, and put that measure in Stage 1, not Stage 3.

### 6. Windows: recording on PreToolUse can block every tool call

**Evidence (inferred, `cc-hooks.md` L473, L482, L969, L1022-1036).** On Windows without Git Bash a shell-form hook runs in PowerShell, and a shell-form PreToolUse hook with `onFailure` unset that exits with anything other than 0 or 2 blocks the call. The existing hooks are shell-form `python3 -c "..."` (`.claude/settings.json`, executed read). The Codex `commandWindows` is the same `python3` string (`.codex/hooks.json`, executed read), and which shell runs it on native Windows is unknown. Planned wave 25hio has a spec on Windows Python command selection (`wf_current_wave`, executed), so `python3` resolving on Windows is an open question in this repository already.

**Failure scenario.** A recorder that fails to start on an enterprise Windows machine stops all tool use on Claude, and silently records nothing on Codex.

**Change to the plan.**
- Record on PostToolUse and PostToolUseFailure only. PreToolUse is needed only for the edit-point note.
- Register the recorder with `async: true`. Both hosts document it (`cc-hooks.md` L471, L4310; `codex-hooks.md` L583-600). This removes per-call latency from the agent's path. The Stop check must then tolerate a record that is a few calls behind, by cross-checking the last entries against the transcript or waiting briefly.
- Prefer exec form on Claude (`command` plus `args`) so no shell is involved.
- Add to Stage 0: confirm `python3` resolution and hook shell on native Windows for both hosts before any design is fixed. The plan has this; make it a gate, not a probe among others.

### 7. The measurement apparatus may cost more than the checks

**Evidence (inferred from the plan).** The bench needs about 12 repositories with hidden tests and mutants, a portable driver, a placebo hook, token capture, an arm-blind scorer and a test override. With three arms, two hosts and two platforms it is several hundred hosted-model runs to detect a 25 to 30 point difference, a size the plan itself says is fixed only after the pilot.

**Failure scenario.** Weeks go to the bench, the effect is smaller than 25 points (likely with strong actors), and the result is "no detectable difference" with the checks never used.

**Change to the plan.**
- Put the shadow record first and build it from transcripts offline (no hook change, no Codex re-trust, no Windows shell risk). The retrospective pass in Stage 0(c) already needs that parser. It gives base rates and precision before any hook work.
- Size the bench after the base rates are known, and state the smallest effect worth having. If that effect needs more runs than the operator will pay for, say so and decide on field evidence plus hand audit instead.
- Keep arm C. It is the cheapest protection against shipping an expensive nudge.

### 8. Load-bearing facts that are stale, wrong or unverified

| Plan statement | My result |
| --- | --- |
| Log has 193 rows, 27 Claude reviewer starts, 27 abstains | Executed: 195 rows, 28 starts, 28 abstains (adds one `request_outside_window`); Codex 23 of 23 `insufficient_evidence`. The conclusion holds |
| Elapsed median 289 ms over 49 rows | Executed: median 300 ms, maximum 682 ms over 51 rows |
| "Per-tool-call recording cost unmeasured" | Executed on macOS: `python3 -I -c "import json,sys,os"` averages about 22 ms over 20 starts. A no-matcher PreToolUse hook already runs on every Claude tool call here (`.claude/settings.json`). Windows and Codex remain unknown |
| Wave 25h7s has a blocking finding pending | Executed: `wave.md` shows `F-25h7r-round4-repeat-count` blocking with repair pending, yet `wf_current_wave` returns `next_action: close_wave`. The two disagree. Recheck with `wf_review_wave` before acting, as the plan says |
| `run()` returns from the reviewer path before the plain path; config off means no behavior; `sdk-` entrypoints get `{}` | Executed read, confirmed: `honest_account_hook.py` L218-235, L628-644 |
| Non-Bash tool call makes Claude evidence incomplete | Executed read, confirmed: `claude_review_evidence.py` L142-143, L205-206 |
| Subagent hooks carry `agent_id`; transcript may lag; cap of 8 consecutive blocks reset by a tool call | Executed read of the saved doc, confirmed: `cc-hooks.md` L270, L773, L2967. `.claude/settings.json` L183 sets the cap to 5 here |
| Codex trust, skipped handler types, tool coverage | Executed read of the saved doc, confirmed: `codex-hooks.md` L70-72, L197-198, L459-477 |
| Codex `agent_id` on tool hooks | The saved PostToolUse schema lists it, but the report says that schema is from the main branch. Unknown for 0.174.0 |
| Claude Read `tool_response` carries `startLine`, `numLines`, `totalLines` | Still inferred from transcripts. The plan's primary source choice rests on it. Stage 0 probe is mandatory |
| Wave 24v4c comparison procedure | Not checked by me |

### 9. Smaller points

- **Decision 9 (leave configuration as is).** Today no check acts here (28 of 28 abstains), and the reviewer path also suppresses the plain nudge. Leaving it on yields no data and no effect. Either turn the reviewer keys off so the nudge log continues as the arm C field series, or state that the next weeks are an unchecked baseline on purpose.
- **Record privacy.** Paths and targets can be sensitive in target repositories. Keep the plan's rule (no raw command text) and add a size cap and the existing 7-day prune.
- **Codex re-trust.** Adding tool hooks changes `.codex/hooks.json`, so the Codex hooks stop until re-trusted (inferred, `codex-hooks.md` L70-72). The record must write a first row at SessionStart so "no rows" is detectable as "hook not trusted", not "nothing happened".
- **Stage 4 and subagents.** Most real work here is delegated (62 Agent and 34 Workflow calls in six main transcripts, executed). Subagent hand-back checking is not a late optional stage; decide its place from the retrospective pass.

## What the plan gets right and must keep

- Checking recorded actions, not wording, as the evidence base.
- Shadow mode before any agent-visible behavior, with hand-audited precision.
- Abstain unless grounded; correction text built in code from local facts; no model call in the check path.
- Notes, not denies, at the edit point.
- Scoring the final tree blind to the arm, counting every started attempt, and the placebo arm.
- Explicit kill rules per stage, and per-platform "executed or unverified" cells.
- Finishing wave 25h7s without widening it, and splitting 25m8n (requirements 14 and 15 are unrelated to claim checks).
- The honest statement that "evaluated options" and comprehension are not groundable in general.

## Verdict

Proceed with these named changes:

1. Stage 0 gains two gating measures from existing transcripts, main and subagent: the share of test runs whose result is groundable, and the share of reads and edits the record can see. On six sessions here the first is near 1% and whole-file reads are rare, so the plan must say how each obligation is grounded without shell parsing (Git fingerprint for edits, receipt or unmasked exit for results, coverage-reporting read tools for specs) before Stage 1 is specified.
2. Build the first shadow record from transcripts offline; move to hook payloads only for live use, on PostToolUse with `async: true`, exec form on Claude.
3. Make the retrospective pass the primary go or no-go evidence; the pilot alone never stops the arc.
4. Make the Stop intervention obligation-driven so no new claim recognizers are needed.
5. Scope the edit-point note to the main agent first and measure false notes in Stage 1.
6. Treat native Windows hook launch (`python3`, hook shell) as a gate before design, not a probe result to file.
7. Size the bench after base rates, with a stated minimum effect worth detecting.

Why not "proceed as written": findings 1 and 2 mean Stages 2 and 3 would abstain on most real turns here, which is the current failure with a larger build. Why not "rethink": the direction is sound, the failures are in grounding details that Stage 0 can settle with data already on disk, and the fixes reduce work (transcript-first shadow, no shell parser for edits) more than they add.