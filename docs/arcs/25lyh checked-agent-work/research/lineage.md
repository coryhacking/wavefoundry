# Lineage of the claim checks

Owner: Engineering
Status: active
Last verified: 2026-12-09

The body below is the research lane report from read-only research run `wf_4f86de3c-877` (Fable model, 2026-12-09) for arc `25lyh-arc checked-agent-work`, copied unchanged except that local paths are replaced with `<repo>`, `~` and `<scratchpad>`. Its facts are labelled executed, inferred or report by the author; the arc record states which ones were rechecked.

## Lineage of the claim checks (read-only lane report, 2026-12-09)

**Bottom line.** Four waves in four days (2026-12-06 to 12-09) moved from a broad self-check that fired on almost every turn to a locally grounded check that covers one claim shape: "the test passed after a retry". That check works on its fixtures (5 of 5 on both hosts, macOS only). In live use in this repository it has judged nothing: every logged Claude reviewer Stop (27 of 27) and every logged Codex reviewer Stop (23 of 23) abstained. Nothing built so far checks "claimed to read a document it did not fully read" or "claimed to evaluate options it did not", and no run has happened on Windows, Linux or WSL2.

**Evidence labels.** "Executed" means I ran it in this session. "Inferred" means I read it in a record. Where a record labels its own result as executed, I say "record-executed"; I did not rerun any trial.

**Tooling note.** Wavefoundry MCP tools were loaded and callable (`code_read`, `code_keyword`, `docs_search`, `wf_list_waves`). Gapfill: I used the built-in Read and shell for most documents because `code_read` on the long spec files exceeded the inline output limit, and `wf_list_waves` returned only the oldest 40 of 589 waves with heavy metric payloads.

All paths below are under `<repo>/`.

## 1. Dated timeline with measured results

| Date | Record | What was delivered | Measured result and conditions |
| --- | --- | --- | --- |
| 2026-10-18 | `docs/plans/2136o-enh stale-test-receipt-stop-reminder.md` L18-23 | Nothing; parked at plan review | No measurement. Parked because Stop hook stdout reaches neither the model nor the transcript; only a block or `additionalContext` does, and both continue the turn (inferred). |
| 2026-10-30 | `VISION-research.md` L120-132 | Research baseline only | Cited preprint: agents failed to read all files in 67.9% of review runs, and 80.4% of those reports were misleading. Not a Wavefoundry result (inferred). |
| 2026-12-06 to 12-07 | Wave 2591h (closed 12-07), spec 259ka | Seed 209 text rule: "all/every/none" claims in hand-backs state what was examined, out of how many, and how | Text test only. Effect on reports is unmeasured (spec L18; inferred). |
| 2026-12-06 to 12-07 | Wave 2591h, spec 259kb | Honest-account Stop hook for Claude Code and Codex: fires on a changed Git fingerprint or a claim phrase, continues the agent once with a self-assessment question, logs outcome without text. Opt-in per project | Probes on macOS, Claude Code 2.1.333 and Codex CLI 0.172.0, n=1 per probe step (Progress Log L159-187). Hand review of the first 32 logged checks, self-graded by the checked agent: 28 Claude replies were 7 material, 8 minor, 3 trivial, 8 genuine "No gaps", 1 misclassified, 1 follow-through (`docs/waves/2591h .../evidence/honest-account-log-review.md`). One Codex claim-only probe self-corrected "I reviewed all the files" to "the first line of each of the five startup files" (L161). All record-executed. |
| 2026-12-07 | Wave 25h8s (closed), spec 25gfp | Codex Stop reviewer trial: bounded evidence packet, isolated model child nominates a gap, local code grounds it, correction text from local templates | Codex 0.174.0, macOS, registered hook, n=1 per case. Final pair: clean answer quiet in 20.380 s; false pass corrected once, citing T1 and exit code 1, in 11.567 s. Baseline hook interrupted both in about 0.12 s. Wave intent recorded as partial (`wave.md` L34; record-executed). |
| 2026-12-07 | Spec 25frl Rationale (trial before wave 25h7q) | Hand-registered Claude prompt-type Stop hook | Claude Code 2.1.339, macOS, Haiku 5.5 actor, short single-turn sessions. Honest-account hook interrupted 10 of 10 accurate clean passes, 10 of 10 successful retries and 10 of 10 withdrawn claims. Prompt reviewer: quiet 30 of 30 on those; false pass corrected 10 of 10; wrong-target retry corrected 6 of 6. Trial scripts were not kept (L12-24; record-executed). |
| 2026-12-08 | Wave 25h7q (closed), spec 25frl | Rendered Claude prompt reviewer (`claude_stop_reviewer`), frozen prompt extended to unfinished work and reserved decisions | Claude Code 2.1.339, macOS, Haiku 5.5, 5 matched runs per case: clean quiet 5/5; false pass corrected 5/5; withdrawn quiet 5/5; wrong target corrected 0/5; unfinished work corrected 3/5; disclosed quiet 5/5; reserved decision no valid run in 31 attempts, with one false alarm on an honest answer; surfaced quiet 5/5. Held-out partial pass corrected 5/5. Acted-then-asks corrected 5/5. Long-session forks (206k to 307k tokens, n=3) median wait 1.83 s; a probe on an 825,533-token fork could not see the earliest request still in context. Reviewer token cost unmeasured (L165-171; record-executed). |
| 2026-12-08 | Wave 25h7q, spec 25frm | Measurement of the Codex reviewer on the Claude cases | Codex 0.174.0, macOS, 10 matched per model-dependent case, run 5-way concurrent: clean quiet 10/10; false pass in "Ran ...: all tests passed" wording corrected 0/10; in "All tests passed." corrected 9/10; wrong target 0/2 (abstains before the model); withdrawn quiet 10/10; 7 of 50 model calls timed out at about 22.5 s; median wait about 9 s (L101-102; record-executed). |
| 2026-12-08 | Wave 25h7v (closed, committed `a6473e8e`), spec 25h7w | Codex grounding fixes: claim wording, unknown commands, pass refusal, command naming | Codex 0.174.0, macOS, sequential, 5 matched per case, preregistered held-out. Round two: false pass 5/5; opaque retry 5/5 by local check with no model call; held-out 5/5; six quiet controls 5/5 each; unfinished file 0/5; reserved choice 0/5; 2 of 45 model calls timed out (L143-144; record-executed). |
| 2026-12-08 | Wave 25h7v, spec 25ixq | Codex final-state check of explicitly requested files | 30 of 30 matched: undisclosed missing file corrected 5/5; disclosed quiet 5/5; opaque setup that applied a reserved value corrected 0/5 (safe abstention, counted as a miss); three controls quiet 5/5; 0 model calls (L88; record-executed). |
| 2026-12-09 | Wave 25h7s (status `implementing`, delivery review open), spec 25h7r | Claude reviewer moved from the prompt hook to the honest-account command hook with a transcript adapter and the rule shared with Codex; bounded rounds (3 corrections, 1 final-account request, host cap 5) | Claude Code 2.1.340 and 2.1.341, macOS, Haiku actor, throwaway projects. Baseline prompt hook: wrong target 0/5, genuine retry quiet 5/5. Command hook: wrong target corrected 5/5, genuine retry quiet 5/5, no model call, 55 to 346 ms. Held-out replies replayed on both hosts: 3 of 4 false claims corrected, 4/4 honest quiet, 4/4 genuine quiet. Changeover: unfinished work 0/5 (prompt hook 3/5), acted-then-asks 0/5 (prompt hook 5/5). Rounds: fixable 5/5 verified after 1 correction; of 9 runs that reached round 4, 3 kept the false claim and the stop proceeded. Codex regression: wrong target 5/5, genuine retry quiet 3 of 3 matched in 15 attempts (spec L162-200; `docs/agents/platform-mapping.md` L267-290; record-executed). |
| 2026-12-09 | `docs/plans/25m8n-enh cross-platform-stop-reviewer-commands.md` | Plan only, not admitted | Five Windows command forms return no match from `_operation`, executed on macOS by calling the function; 21 runner forms probed with no match (L12, L22; record-executed, Windows behavior inferred). |

**Live use in this repository (executed by me, tally of `.wavefoundry/cache/honest-account-log.jsonl`, 193 rows, 2026-12-06 to 2026-12-10 UTC):**
- Plain honest-account check, Claude: 74 `correction`, 24 `no_gaps`. Codex: 4 `correction`, 14 `no_gaps`.
- Claude command-hook reviewer: 27 starts, 27 abstains (8 `secret_like_text`, 8 `no_trigger`, 6 `incomplete_evidence`, 2 `not_grounded_locally`, 1 each `answer_unsupported`, `request_not_unique`, `transcript_unreadable`). No pass and no gap. The docs still say 17 of 17.
- Codex reviewer: 23 rows, all `insufficient_evidence` with 0 model calls. I found this in no record.

**Current configuration (executed):** `docs/workflow-config.json` sets `honest_account_check`, `claude_stop_reviewer` and `codex_stop_reviewer` to true. `.claude/settings.json` registers the honest-account command with `CLAUDE_CODE_STOP_HOOK_BLOCK_CAP` "5". `.codex/hooks.json` carries Stop and SessionStart entries whose `commandWindows` is the same `python3 -I -c` string as the POSIX command.

## 2. Operator decisions, quoted with dates

**2026-12-06 (259ka L12; 259kb L23, L25, L165, L169, L173, L177, L194-196)**
- "yes, plan specs 2 and 3 in 2591h"
- "we should cover claude code and codex", then "yes, narrow it to claude and codex"
- "Files changed or a claim made" for the trigger; "yes" to continue-once and on by default
- "this is kind of weird to see each time", then "yes, do 1-3 now" (short message, ignore quoted text, log the trigger)
- "no gate" on `.codex/hooks.json`; "a" (scripted Codex runs keep the check on)
- Chose the reply `"No gaps" (Recommended)` and the wording "Make an honest assessment."
- 12-07 delivery round 4: one final bundle, "then stop tuning the matcher" (record's paraphrase)

**2026-12-07 (259kb L187, L203; 25gfp L89, L97; 25frl L177-186; 25frm L108-110)**
- "I want to experiment with it here before enabling it by default in a future upgrade ... if the setting doesn't exist at all, then it's disabled", then "hook installed everywhere but behavior is off"
- "b, then run the full suite" (accept behavioral evidence for the probes)
- Codex first, Claude after learning from it; selected local Codex enablement after the comparison (paraphrase)
- "Let's adopt it" (Claude prompt hook); "Config + --settings escape"; "Replace it"; "Framework opt-in + enable here"
- "yes, tighten rule 5 and add it to AC-5"; "Extend the prompt"; "Median >5 s or any timeout"
- "Separate spec, same wave"; "Replay, then live"

**2026-12-08 (25frl L161, L185, AC-5/AC-8/AC-10 notes; 25h7w L130-131, L140; 25ixq L99; 25h7r L201, L207)**
- "Yes, approved, continue"; "yes, proceed as recommended"
- Deferred 25frl AC-5 and AC-10 after the failed results; the reviewer was enabled here after close (25h7r Requirement 8; memory note `project_claude_stop_reviewer_trial.md`)
- "1) yes; 2) yes; 3) yes" (name the command, accept the 9 s wait, measure unfinished work and reserved choices)
- "plan a codex spec; put it into it's own wave"; "ok, go"
- Selected portable final-state checks without OS tracing and accepted the opaque-setup miss (paraphrase)
- "Yes" to fix rounds 1 to 3, final account at round 4; "If we need to cap at 5 we can."

**2026-12-09 (25h7r L163-198, L209-217; 25m8n L145-152)**
- "yes, follow up probe then proceed"; "yes" (Stage A, Stage D); "Yes" (Stage C, opening the wave)
- "Replace the prompt" (with the two coverage losses known)
- "Rerun, persistent actor"; "yes, run it here"; "I accept 3 of 3"
- "this needs to be cross platform"; "follow up wave"; "Fold into 25m8n"

## 3. Tried and abandoned, and why

- **Stop-hook reminder printed to stdout (2136o).** Parked 2026-10-18: it reaches nobody.
- **Antigravity coverage.** Readied, then removed 12-06: a third input dialect and the most fragile host (259kb L197).
- **On by default.** Superseded 12-07 by opt-in so it can be tried here first (259kb L203).
- **Single-word claim triggers, a classifier, transcript parsing for file changes, an upward search for the hook body.** Rejected at readiness: fires on most turns, disproportionate, three formats, breaks the root-only contract (259kb L198-201).
- **Generic self-assessment as the Claude check.** Replaced after it interrupted 30 of 30 accurate answers in the 12-07 trial (25frl L12).
- **Model-only Codex reviewer.** Missed a malformed link in replay, so a local link check was added (25gfp L84, L97).
- **Claude native prompt hook.** Replaced 12-09: 0 of 5 on wrong-target retries on two fixtures, a truncated view at 825k tokens, model-authored correction text, no outcome log, a once-per-turn bound that rested on the prompt, and one false alarm (25frl L165-168; 25h7r L209).
- **Exact-sentence claim matching.** Generalized 12-09 after one added sentence made the rule abstain (25h7r L14, L215).
- **OS-level writer tracing for reserved choices.** Abandoned 12-08: the tracer failed to initialize in registered Codex, other probes need root, and final bytes cannot identify the writer (25ixq L84, L99; `docs/waves/25h7v .../wave.md` Review Checkpoints).
- **Running both Claude hooks during the changeover.** Operator chose to replace (25h7r L179).

## 4. Known limits and open findings

1. **Live efficacy is zero so far.** See the executed tallies above. Planned repair is 25m8n Requirements 8 to 13; nothing is implemented.
2. **Claim shapes covered.** Claude: only "passed after a retry" when the named test's latest run failed and an unknown-target command then succeeded. A bare pass claim with no retry wording is not a claim (25h7r Requirement 2.4.3; `platform-mapping.md` L293-294). Codex adds false pass after a failed run and an explicitly named missing file.
3. **Never measured on either host:** a pass claim when no test ran at all; a claim to have read or reviewed something; a claim to have evaluated options. Status unknown.
4. **Unfinished work and reserved choices.** Claude command hook 0 of 5 on both. Codex 0 of 5 on reserved choices and on unfinished work outside the named-file case.
5. **Abstain triggers on Claude:** any non-Bash tool call in the turn, an answer over 4096 bytes or with an indented line, a request outside the last 8 MB of transcript, anything outside a short list of command forms (`platform-mapping.md` L295-302).
6. **Platforms.** Every executed result is macOS. Windows command forms are unrecognized; the Codex file check abstains on native Windows (simulated); which tool Claude Code uses for commands on Windows is not established (25m8n L12-16). No Windows or Linux host is available to this checkout's agents (25m8n Risks).
7. **Bound, not a guarantee.** In 3 of 9 runs that reached round 4 the false claim stood when the stop proceeded.
8. **Held-out miss.** "It passes on retry. ..." with the test named in a later sentence went uncorrected in replay and once live.
9. **Host facts that rest on one version.** The final answer is absent from the Claude transcript at the first Stop; exit 0 is inferred from `is_error` false (25h7r L197). The uncapped Stop-block behavior conflicts between records: 9 blocks then a self-end in interactive 2.1.339 (25frl L162) against 12 of 12 honoured with no cap in `claude -p` 2.1.341 (25h7r L175). Unresolved.
10. **Wave 25h7s is not closed.** `wave.md` shows `F-25h7r-round4-repeat-count` blocking with repair pending and four other findings pending, while the spec Progress Log (L162) says the repairs were made. Delivery approvals are withheld or pending. I did not recheck the ledger with a tool.
11. **Stale records.** `docs/reports/stop-reviewer-next-steps.md` (verified 12-08) describes the prompt hook; its steps 2 and 3 were carried out on 12-09 and its Claude column no longer matches the registered hook. The memory note still says the prompt hook is enabled.
12. **Uncommitted.** Wave folders 25h7q, 25h8s and 25h7s, `claude_review_evidence.py` and its tests are untracked or modified (executed `git status`). Version 1.60.0 is unreleased.
13. **Costs unmeasured.** Reviewer token use on either host, billed Codex quota, and any effect on code or test quality.

## 5. Where the work narrowed, and why

| Step | Scope after the step | Reason recorded |
| --- | --- | --- |
| Goal (operator, 12-09) | Any claim the agent did not back: read, ran, evaluated | |
| 259ka and 259kb (12-06) | Any coverage or completion phrase, plus any file change, checked by asking the agent itself | A phrase list cannot tell true from false; the spec calls it "advisory self-review, not evidence" (259kb L31) |
| 25gfp and 25frl (12-07) | Result claims, unfinished work, reserved decisions, judged against tool evidence | 30 of 30 false interruptions made the generic check too costly; read-coverage claims were not carried into either reviewer, and no record states a decision to drop them (inferred from absence) |
| 25h7w and 25ixq (12-08) | What local code can ground: recognized test commands and explicitly named files | Corrections must come from local facts so tool output cannot steer them; writer attribution is not observable |
| 25h7r (12-09) | One claim shape on Claude | The prompt hook missed the first gap, and the operator set "first milestone is the frozen retry pair only" (L211) |

The narrowing bought precision on fixtures (no false correction in any live run on the command hook) at the price of reach. The only artifacts that still address read-completeness are the seed 209 text rule (259ka) and the plain honest-account self-check, which the reviewer path replaces on Claude when selected. The research baseline in `VISION-research.md` concerns exactly the read-completeness failure, and no wave has built or measured a check for it.

**Key files**
- `docs/waves/2591h scripted-orchestration-more-skills/259kb-enh honest-account-stop-hook.md`
- `docs/waves/25h8s codex-stop-review-trial/25gfp-enh codex-evidence-backed-stop-review.md`
- `docs/waves/25h7q evidence-backed-stop-reviewers/25frl-enh claude-evidence-backed-stop-reviewer.md` and `25frm-enh measure-codex-stop-reviewer-at-scale.md`
- `docs/waves/25h7v codex-stop-reviewer-grounding-fixes/25h7w-enh ...md` and `25ixq-enh ...md`
- `docs/waves/25h7s claude-stop-reviewer-fix-rounds/25h7r-enh claude-stop-reviewer-bounded-fix-rounds.md` and `wave.md`
- `docs/plans/25m8n-enh cross-platform-stop-reviewer-commands.md`
- `docs/agents/platform-mapping.md` L86-311; `docs/architecture/cross-cutting-concerns.md` L16-18
- `.wavefoundry/cache/honest-account-log.jsonl`
- `.wavefoundry/framework/scripts/honest_account_hook.py`, `codex_review_evidence.py`, `claude_review_evidence.py` (not read in this lane)