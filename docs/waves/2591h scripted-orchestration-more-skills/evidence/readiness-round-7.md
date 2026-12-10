# Readiness round 7, C6 repairs (2026-12-06)

Owner: Engineering
Status: active
Last verified: 2026-12-06

Scripted run wf_db9fead5-190: five lanes (low effort) then council-chair.

## red-team: PASS; intent fit establishes

- R7-1 (non-blocking): If a turn is interrupted after a continuation, the marker stays set, so the next unrelated stop is silently skipped once. Evidence: Requirement 5, line 44: the marker is cleared only on the next stop. The failure is fail-open: one check is missed and nothing loops. Implementation note: also clear the marker at session start or after a time limit, and log the skip.
- R7-2 (non-blocking): Word-boundary single-quote pairing can still pair a plural possessive apostrophe ("the files' ...") with a later quote that opens a word, and so hide a claim between them. Evidence: Requirement 3.2, line 41. This is a rare edge. Add an AC-2 negative-control test case if it is cheap.
- Executed: grep on 259kb-enh honest-account-stop-hook.md for marker, stop_hook_active, word boundary, executionNum and the AC lines

The C6-1 repair is correct. The hook keeps its own per-session marker and never continues when the host flag is true or the marker is set (Requirement 5), and AC-4 covers the case with no host flag, including clearing the marker. The contraction fix in Requirement 3.2 matches the new AC-2 case. executionNum is gone from Requirement 5. Two non-blocking residuals. First, after an interrupted turn the marker can stay set, so the next unrelated stop skips one check; it fails open and cannot loop. Second, a plural possessive apostrophe can still pair with a later quote and hide a claim, but this is rare.

## code-reviewer: FINDINGS; intent fit establishes

- C7-1 (non-blocking): AC-4 still shows [x] although round 6 added a new case to it (host flag absent, own marker guards and clears). That case is not yet implemented or tested. Evidence: Spec line 79 reads '- [x] AC-4: ... with the host flag absent, the stop after a continuation is still guarded by the hook's own marker'. The amendment row at line 162 reopened AC-2 and AC-7 only.
- C7-2 (non-blocking): If a turn is interrupted after the marker is set, the marker suppresses the next real stop once and then clears. This fails open and does not loop, but no test pins it. Evidence: Requirement 5 (line 44) sets the marker on continue and clears it on the next stop, with no turn or time scoping. Add an AC-4 test case or a Progress Log note.
- C7-3 (non-blocking): A plural-possessive trailing apostrophe can pair with a later quote that opens at a word boundary, so a real claim between them would be ignored. This is a narrow false negative. Evidence: Requirement 3.2 (line 41) counts single quotes that open and close at word boundaries. In "the users' files: I reviewed all 'x'", the apostrophe in users' can act as an opener.
- Executed: grep -n -i -E 'marker|stop_hook_active|word bound|contraction|executionNum|AC-4|AC-2' on the 259kb-enh spec

The repairs are correct and consistent. Requirement 5's own marker guards the stop even when the host flag is absent, so C6-1 is resolved. The Requirement 3.2 word-boundary quote rule and its AC-2 case are consistent, and executionNum is gone from Requirement 5. Nothing found blocks. AC-4 shows [x] after gaining a new case and should be reopened. If a turn is interrupted after the marker is set, the next real stop goes unchecked once (it fails open and does not loop) and needs a test. A plural-possessive apostrophe can hide a claim.

## qa-reviewer: FINDINGS; intent fit partially

- Q7-1 (blocking): AC-4 is still marked [x], but it now adds the host-flag-absent marker case, which the existing hook does not yet implement. The Progress Log reopens only AC-2 and AC-7. Evidence: 259kb-enh honest-account-stop-hook.md line 79 '- [x] AC-4: ... with the host flag absent, the stop after a continuation is still guarded by the hook's own marker'; line 162 'AC-2 and AC-7 reopened'. Fix: set AC-4 back to [ ].
- Q7-2 (non-blocking): If a continued turn is interrupted, the marker stays set, so the next real stop in that session skips the check once. This fails safe (no loop), but the spec does not state it. Evidence: Requirement 5 (line 44) clears the marker only at the next stop. Add a sentence and an AC-4 test that the next stop clears the marker and skips the check.
- Q7-3 (non-blocking): Under the word-boundary single-quote rule, a plural possessive such as "users'" ends at a word boundary and can pair with a later quote, which hides text between them. The miss is rare and in the non-firing direction. Evidence: Requirement 3.2 (line 41). An optional AC-2 negative could cover it.
- Executed: grep of the relevant lines in 259kb-enh honest-account-stop-hook.md (read-only)

The C6-1 repair is correct. Requirement 5 now keeps a per-session marker that does not depend on the host flag, and AC-4 tests the case where the host flag is absent. The C6-2 contraction fix and its AC-2 case are consistent, and executionNum is gone from Requirement 5. One blocker: AC-4 is still checked [x] after gaining a new case and should go back to [ ]. Non-blocking: an interrupted continuation leaves the marker set, so the next real stop skips the check once; this fails safe but should be written down and tested. A plural-possessive apostrophe can pair with a later quote and hide a claim.

## architecture-reviewer: FINDINGS; intent fit establishes

- C7-1 (non-blocking): AC-4 is still marked [x] although round 6 added a new obligation to it (the stop after a continuation is guarded by the hook's marker even when the host flag is absent). The existing implementation cannot yet satisfy it, so AC-4 should be reopened to [ ], as AC-2 and AC-7 were. Evidence: In 259kb-enh honest-account-stop-hook.md, line 79 is '- [x] AC-4: ... with the host flag absent, the stop after a continuation is still guarded by the hook's own marker'. Line 162 reopens only AC-2 and AC-7.
- C7-2 (non-blocking): If a continued turn is interrupted, the marker stays set. The next stop in that session is then treated as already continued and is skipped. This fails safe: one check is missed, the marker clears, and no loop can occur. The tradeoff should be stated, with a test that the marker clears on that skipped stop. Evidence: Requirement 5 (line 44): the next stop 'is treated as already continued, and clears the marker'. The marker has no turn binding.
- C7-3 (non-blocking): The word-boundary quote rule is sound for contractions. A trailing possessive apostrophe ("users'") could still pair with a later opening quote and hide a claim. This is minor, and an AC-2 negative case would cover it. Evidence: Requirement 3.2 (line 41) and the AC-2 contraction case (line 77).
- Executed: grep over the 259kb-enh spec for marker, flag, quote, AC-2, AC-4 and executionNum text

The round-6 repairs are correct and consistent. The hook's own per-session marker closes C6-1 even when the host flag is absent. Counting single quotes only at word boundaries fixes contractions, and AC-2 tests it. executionNum is gone from Requirement 5. Nothing is blocking. Three small points remain: AC-4 is still [x] although its text changed and needs reopening; a marker left set after an interrupted turn skips one later check, which fails safe and should be stated with a test; possessive apostrophes are an edge case for the quote rule.

## docs-contract-reviewer: FINDINGS; intent fit establishes

- R6-N1 (non-blocking): Requirement 5 does not say when a stale per-session continuation marker is cleared if the continued turn is interrupted. Because the marker is cleared only at the next stop, an interrupted continuation could suppress the next turn's legitimate continuation (a missed continuation). Evidence: Line 44: the marker is set on continue and cleared on the next stop. Fail-safe direction (no loop), but add a note or a bounded lifetime (for example a session-start reset or a short TTL) at implementation.
- R6-N2 (non-blocking): The Requirement 3.2 quote rule depends on a rule for single quotes at word boundaries. An unmatched opening single quote could ignore the rest of the message. Implementation should treat an unclosed quote as not opening. Evidence: Line 41: "single quotation marks that open and close at word boundaries". AC-2 covers only the contraction case ('I've ... it's' fires), not the unclosed-quote case.
- R6-N3 (non-blocking): The Antigravity executionNum is gone from Requirement 5. The remaining mentions are in the Progress Log (line 147), the historical record, and are consistent. Evidence: grep found executionNum only at line 147.
- Executed: cd to the wave folder, then grep -n -i for marker, stop_hook_active, word boundar, apostrophe, executionNum and I've in 259kb-enh honest-account-stop-hook.md

The round-6 repairs are correct and consistent. Requirement 5 now has its own per-session marker, set on continue and cleared at the next stop whether or not the host flag is set. AC-4 covers the flag-absent case. Requirement 3.2 and AC-2 cover contraction apostrophes, including "I've checked every file and it's done". executionNum is removed from Requirement 5. C6-1 is resolved. Two non-blocking implementation notes remain: a marker left set after an interrupted turn fails safe but could suppress one continuation, and an unclosed single quote should not open a quoted span.

## council-chair: FINDINGS; intent fit partially

- CH7-1 (blocking): AC-4 is still marked [x], although round 6 added a host-flag-absent marker case to it that is not yet built or tested. The round-6 amendment reopened only AC-2 and AC-7. Raised by qa-reviewer as Q7-1 (blocking) and by code-reviewer and architecture-reviewer as C7-1 (non-blocking). The chair rates it blocking, because [x] claims that evidence exists for an obligation added after the check was made. Evidence: Spec line 79: '- [x] AC-4: ... with the host flag absent, the stop after a continuation is still guarded by the hook's own marker, and the marker is cleared afterwards'. Line 162: 'AC-2 and AC-7 reopened'. Line 163 (round 6) adds AC-4 but does not reopen it. Fix: set AC-4 to [ ] and say so in the Progress Log.
- CH7-2 (non-blocking): If a turn is interrupted after a continuation, the marker stays set, so the next real stop in that session skips the check once and then clears it. This fails open and cannot loop. Write the tradeoff down, and add an AC-4 test that the marker clears on that skipped stop, or bound its lifetime (session start or a time limit). Evidence: Requirement 5, line 44: the marker is cleared only on the next stop and is not tied to a turn. Raised as R7-1, C7-2, Q7-2, architecture C7-2 and R6-N1.
- CH7-3 (non-blocking): Under the word-boundary single-quote rule, a plural possessive such as "users'" can pair with a later opening quote and hide a claim between them. In the same way, an unclosed opening quote could hide the rest of the message. Both are rare misses in the direction of not firing. Optional AC-2 negative-control cases would cover them. Evidence: Requirement 3.2, line 41. Raised as R7-2, C7-3, Q7-3, architecture C7-3 and R6-N2.
- Executed: grep -n -E 'AC-4|AC-2|reopen|marker' on docs/waves/2591h scripted-orchestration-more-skills/259kb-enh honest-account-stop-hook.md (read-only)

C6-1 is resolved. Under Requirement 5 the hook keeps its own per-session marker, sets it when it continues the agent, and clears it on the next stop. It never continues the agent while the host flag or the marker is set, whether or not the host sets its flag. AC-4 covers the case with no host flag. All five lanes agree. The C6-2 contraction fix matches the new AC-2 case, and executionNum is no longer in Requirement 5. One blocker remains (CH7-1): AC-4 is still marked [x] after gaining a case that is not built yet, and it must go back to [ ]. Two non-blocking residuals fail open: a marker left set after an interrupted turn, and possessive or unclosed quotes. Verdict: FINDINGS until AC-4 is reopened.

