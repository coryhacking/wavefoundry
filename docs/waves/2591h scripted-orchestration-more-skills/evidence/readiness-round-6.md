# Readiness round 6, noise-fix amendment (2026-12-06)

Owner: Engineering
Status: active
Last verified: 2026-12-06

Scripted run wf_f4eb4ad9-a83: five lanes (low effort) then council-chair.

## red-team: FINDINGS; intent fit establishes

- RT6-1 (non-blocking): Nothing in the spec says what happens if Claude Code does not set stop_hook_active on the stop after an additionalContext continuation. Today the loop guard (Requirement 5, AC-4) assumes it does. Evidence: Spec line 18 lists stop_hook_active for Claude Code, but the documentation ties it to continuations made through decision: block. AC-8 only probes the flag. AC-4 uses fixtures that set the flag, so it passes even if the real host never sets it. Requirement 4 stores the fingerprint only when the flag is true, so a correction turn that edits files could trigger the check again on every stop. Add a fallback, such as storing the fingerprint on every invocation or a per-session marker that limits the check to one continuation, or block delivery until the AC-8 probe confirms the flag is set.
- RT6-2 (non-blocking): Requirement 5 still lists executionNum, the Antigravity field that was removed. This cosmetic leftover was noted in round 5 and is still in the text. Evidence: Spec line 44: turn locator (`turn_id`, `executionNum` or the transcript line count).
- Executed: grep -nE over 259kb-enh honest-account-stop-hook.md

The amendment is internally consistent: the host table, Requirements 3.2, 4 and 5, AC-1, AC-2, AC-7, AC-8, the Rationale table and the Decision Log agree. Without the fix, each changed AC fails: AC-1 on the 200-character limit and the per-host output field, AC-2 on the quoted and code-span negatives, AC-7 on the trigger field. The new risk is RT6-1. The loop guard assumes Claude Code sets stop_hook_active after an additionalContext continuation. Only the AC-8 probe checks this, and the spec has no fallback if the flag is missing. This is not blocking, but it should be resolved before delivery. RT6-2 is the leftover executionNum.

## code-reviewer: PASS; intent fit establishes

- R6-1 (non-blocking): If Claude Code's additionalContext continuation does not set stop_hook_active on the next stop, the spec has no fallback. Requirement 5's guard would never run, and a correction that repeats a claim phrase could trigger the check again. Evidence: Requirement 4 now sends the Claude Code continuation through hookSpecificOutput.additionalContext. AC-8 only records whether the already-continued flag is set on the follow-up stop. Neither the Requirements nor the Decision Log says what to do if the probe finds it unset, for example falling back to decision: block.
- R6-2 (non-blocking): Treating single quotation marks as quotes in Requirement 3.2 can hide real claims, because apostrophes look like the same character. Evidence: In a message such as "I've reviewed all files, it's done", the text between the two apostrophes would be read as a quoted span, so the claim would not match. AC-2 has no apostrophe case that would catch this.
- R6-3 (non-blocking): Requirement 5 still lists executionNum, the removed Antigravity field, as a turn locator. Evidence: Line 44 of the spec. The round-5 Decision Log row already notes this as a cosmetic leftover.
- Executed: grep -n -iE on 259kb-enh honest-account-stop-hook.md for the changed requirements, ACs and log rows

PASS. The amendment fits the rest of the spec: Requirements 3.2, 4 and 5 agree with AC-1, AC-2, AC-7 and AC-8, the host table, the Rationale table and the Decision Log. Each changed AC would fail with its fix missing. AC-1 checks the additionalContext output and the 200-character limit, AC-2 adds the quoted and code-span negatives, and AC-7 checks the logged trigger. Three non-blocking points. R6-1 is new: the spec has no fallback if additionalContext does not set stop_hook_active. AC-8 only records the result, so the loop guard is unproven until that probe runs. R6-2 is also new: single-quote handling can mistake apostrophes for quotes and hide real claims. R6-3: executionNum is still listed as a turn locator.

## qa-reviewer: FINDINGS; intent fit partially

- Q1 (blocking): The loop guard and logging assume Claude Code sets stop_hook_active after an additionalContext continuation. That is unverified, and the spec states no fallback. Evidence: Req 4 (line 43) switches Claude Code to additionalContext. Req 5 (line 44) stores the fingerprint and writes the log line only when the flag is true. AC-4 tests only with the flag set to true. AC-8 (line 83) probes the flag but does not say what happens if it is absent. If the flag stays false, the hook can continue the agent again on every claim-triggered stop and never writes the log, so AC-7 cannot hold in a real session. Fix: name a fallback, either a per-session marker the hook keeps itself or reverting to decision:block on Claude Code.
- Q2 (non-blocking): Treating single quotes as quotation marks clashes with apostrophes, so a real claim can be ignored. Evidence: Req 3.2 (line 41): in "I've reviewed all files and it's done" the two apostrophes would bracket the claim phrase, so the claim test would not fire. The AC-2 corpus has no negative of this kind. Suggest ignoring only quote pairs that sit on word boundaries, and adding that case to the corpus.
- Q3 (non-blocking): Req 5 still lists executionNum as a turn locator, a leftover from the removed Antigravity scope. Evidence: Line 44; the round-5 note on line 147 already flags it, and the amendment did not clean it up.
- Executed: grep -n over the 259kb-enh spec

The amendment is mostly consistent with the rest of the spec. AC-1 (the 200-character instruction), AC-2 (quoted and code-span negatives) and AC-7 (the trigger field) each fail with the fix absent. The new risk: the guard assumes Claude Code sets stop_hook_active after an additionalContext continuation. AC-8 probes this but the spec has no fallback, so a negative probe result means repeated continuations and no log lines. Fix that before readying. Smaller points: the single-quote rule misreads apostrophes, and the executionNum leftover is still in Req 5.

## architecture-reviewer: FINDINGS; intent fit establishes

- R6-1 (non-blocking): Requirement 4 assumes Claude Code sets stop_hook_active on the stop after an additionalContext continuation; the spec gives no fallback if it does not. Evidence: Spec line 43 (Req 4) and line 18 (host table) list stop_hook_active as the flag, but Claude Code documents that flag for decision:block continuations. AC-8 (line 83) only records whether it is set. If it is not, a correction reply that contains a listed phrase (for example "verified that") fires again with no bound. The stored fingerprint stops only the files trigger. Implementation note: test and probe the claim-on-correction path. If the flag is absent, fall back to a per-session once-per-turn marker.
- R6-2 (non-blocking): Treating single quotation marks as delimiters in Requirement 3.2 can hide real claims between apostrophes. Evidence: Line 41. In "I've checked every file and it's done", the text between the apostrophe in I've and the one in it's would be ignored. Implementation note: treat an apostrophe as a delimiter only at a word boundary, and add this message as an AC-2 positive.
- R6-3 (non-blocking): Requirement 5 still names executionNum, an Antigravity leftover. Evidence: Line 44. The round-5 Decision Log (line 147) already records it as cosmetic.
- Executed: grep -nE on "259kb-enh honest-account-stop-hook.md" for Requirement, AC, additionalContext, quote, trigger and 200

The amendment is consistent: Requirements 3.2, 4 and 5 match AC-1, AC-2, AC-7 and AC-8, the host table, and the Rationale and Decision Log rows. Without the fix, AC-1 fails on the length limit or the output channel, AC-2 on the quoted and code-span negatives, and AC-7 on the trigger field. New risk (non-blocking): the loop guard depends on Claude Code setting stop_hook_active after an additionalContext continuation. AC-8 only records whether it does, and the spec gives no fallback, so a correction reply containing a listed phrase could fire again with no bound. Also non-blocking: treating apostrophes as quote marks can hide real claims, and the executionNum leftover remains.

## docs-contract-reviewer: FINDINGS; intent fit partially

- F1 (blocking): The one-continuation guard may not hold on Claude Code now that continuation goes through additionalContext, so the hook could loop. Evidence: Requirement 5 relies on stop_hook_active being true on the follow-up stop. Whether additionalContext sets it is undocumented. AC-8 only records the observation and has no fallback. A hook-side guard (one continuation per turn locator or session fingerprint) would remove the dependency.
- F2 (non-blocking): Ignoring text inside single quotation marks can pair apostrophes in contractions and swallow a genuine claim. Evidence: Requirement 3.2 ignores text in double or single quotes. AC-2 has no negative case for contractions such as "don't ... it's" around a claim. Add one.
- Executed: cd to the wave folder; wc -c and cat on the spec; sed and cut for lines 20-400; grep for headings, ACs and key terms; sed -n for lines 38, 41, 43, 44, 76, 77, 82, 83, 168 and 169-172. All read-only.

The amendment is internally consistent. Requirements 3.2, 4 and 5, AC-1, AC-2, AC-7, AC-8, the Rationale table and the Decision Log agree, and each changed AC still fails with the fix absent. Two risks: the already-continued guard is unproven for the additionalContext path (blocking), and single-quote stripping can swallow claims around apostrophes (non-blocking). The stray executionNum in Requirement 5 is already logged as cosmetic.

## council-chair: FINDINGS; intent fit partially

- C6-1 (blocking): With Claude Code now continuing through additionalContext, the loop guard depends entirely on stop_hook_active being set on the next stop. If the flag is not set, the spec has no fallback, so the check can fire on every stop and the log is never written. Evidence: I checked this myself. Req 4 (spec line 43) sends the continuation through hookSpecificOutput.additionalContext. Req 5 (line 44) blocks a second continuation, stores the fingerprint and writes the log line only when the already-continued flag is true. AC-8 (line 83) only records whether the flag was set. A grep for fallback, per-session and marker finds only line 51 (install marker) and line 151 (a fixture fallback), so no hook-side guard exists. Two lanes rated this blocking (qa Q1, docs-contract F1) and three rated it non-blocking. The chair keeps it blocking because a missing flag means unbounded continuation and AC-7 cannot hold, and the fix is one sentence.
- C6-2 (non-blocking): Treating single quotation marks as quotes in Req 3.2 lets the apostrophes in contractions bracket a real claim and hide it. Evidence: Line 41 says 'double or single quotation marks'. In "I've reviewed all files, it's done" the claim sits between two apostrophes. AC-2 has no case like this. Treat an apostrophe as a quote mark only at a word boundary, and add this message as an AC-2 positive. Raised by four lanes.
- C6-3 (non-blocking): Req 5 still lists executionNum, the removed Antigravity field, as a turn locator. Evidence: Line 44 still reads (`turn_id`, `executionNum` or the transcript line count).
- Executed: sed -n '18p;41p;43p;44p;83p' and grep -n -iE 'fallback|per-session|marker|apostroph' on "259kb-enh honest-account-stop-hook.md" (read-only)

FINDINGS: one blocking finding (C6-1) remains. Otherwise the amendment is consistent: Reqs 3.2, 4 and 5 agree with AC-1, AC-2, AC-7, AC-8, the host table, the Rationale table and the Decision Log, and each changed AC fails without its fix.

Strongest challenge: Claude Code's docs describe stop_hook_active as set whenever Claude is already continuing because of a stop hook, which suggests additionalContext sets it too, and AC-8 tests that on a real session. But Req 5 needs the flag to stop a second continuation, store the fingerprint and write the log, and nothing backs it up. I confirmed at lines 43, 44 and 83 that no fallback exists.

Fix: add one sentence to Req 5 giving the hook its own once-per-turn marker, keyed on session id and turn locator. The alternative is to say Claude Code falls back to decision: block if AC-8 finds the flag unset.

Fold in the apostrophe word-boundary rule plus an AC-2 case (C6-2) and remove executionNum (C6-3).

