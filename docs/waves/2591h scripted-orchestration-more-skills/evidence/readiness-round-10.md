# Readiness round 10, delivery-decision amendment (2026-12-06)

Owner: Engineering
Status: active
Last verified: 2026-12-06

Scripted run wf_43ace96c-ddc on receipt review-policy-7d51a92196a30aae6150: five lanes (low effort) then council-chair.

## red-team: FINDINGS; intent fit establishes

- RT10-1 (non-blocking): AC-2 contradicts itself: it says the claim test 'fires on every positive' but also accepts 'at least 8' of the 10 pinned overstatements. Evidence: 259kb spec line 77. The four named positives must fire. Either restate it as 'every named positive fires, and at least 8 of at least 10 pinned overstatements fire', or require all 10.
- RT10-2 (non-blocking): The new forms carry low false-positive and loop risk. Evidence: 'the whole'/'the entire' needs a preceding reviewed/checked/verified, so ordinary prose ('the whole point') does not match. 'everything is/was' must be followed directly by the verb, so 'everything is not verified' is missed, which is safe. The 10% corpus bound and the marker guard on Requirement 5 still apply, and whole-message 'No gaps' only affects the log, not continuation.
- Executed: grep and sed on docs/waves/2591h scripted-orchestration-more-skills/259kb-enh honest-account-stop-hook.md (lines 41, 44, 77, 79, 170)

The new requirements are consistent and measurable, and introduce no new false-positive or loop risk. One non-blocking wording conflict: AC-2 says 'every positive' fires but also accepts at least 8 of 10 pinned overstatements, so it should say which items must all fire. Requirement 6.1/AC-4 /clear, 6.3/AC-6 fail-open, and AC-7 whole-message No gaps all line up.

## code-reviewer: FINDINGS; intent fit partially

- CR10-1 (blocking): AC-2 contradicts itself: it says the claim test fires on 'every positive' and also that 'at least 8' of the pinned set of at least 10 fire. Evidence: 259kb AC-2 (line 77): 'fires on every positive (including ... from a pinned set of at least 10 realistic overstatements of which at least 8 fire)'. Pick one: either all pinned positives must fire, or the pinned set is measured at 8 of 10 or better and the four named examples must fire.
- CR10-2 (non-blocking): The new forms carry low false-positive and loop risk: the whole/entire pattern requires a verb plus 'the whole/entire' plus one noun, the negation and quote rules still apply, the 10% corpus bound sits beside an existing 0-of-40 corpus result, and the continuation marker still prevents loops (foreign continuation stores the fingerprint and logs nothing). Requirement 5 whole-message no_gaps matches AC-7, Requirement 6.1 /clear matches AC-4, and Requirement 6.3 fail-open matches AC-6. Evidence: Requirement 3.2 (line 41), Requirement 5 (line 44), AC-4 (line 79), AC-7 (line 82), Progress Log line 157 (corpus of 40, 0 fire)
- Executed: grep and sed on the 259kb spec (read-only)

One blocking finding: AC-2 can't be measured as written because it requires both 'every positive' and only 'at least 8' of 10 to fire. The other new requirements agree with each other and with their ACs, and each can be measured. The whole/entire forms are tightly bounded, the 10% corpus bound has room to spare, and the continuation marker still prevents loops.

## qa-reviewer: PASS; intent fit establishes

- QA10-1 (non-blocking): AC-2 wording conflicts with itself: it says the claim test 'fires on every positive' but also 'a pinned set of at least 10 ... of which at least 8 fire'. Evidence: Spec line 77. Fix: the four named examples must always fire, and at least 8 of the 10 or more pinned overstatements must fire.
- QA10-2 (non-blocking): Adding 'the whole' / 'the entire' adds little false-positive risk. The pattern needs a reviewed/checked/verified verb, at most one following noun, and passes through the negation window and quote stripping. A sentence like 'I checked the whole diff' is a real claim, so firing on it is correct. The new forms stay inside the 10% corpus bound. The loop guard does not change. Evidence: Requirement 3.2 (line 41), Requirement 5 marker (line 44), AC-4 (line 79)
- Executed: grep over the 259kb spec for Requirements 3.2, 5 and 6, AC-2/4/6/7 and the Progress Log

PASS. The new requirements agree with each other and with the other ACs, and each can be measured. Under Requirement 5, a 'No gaps' reply followed by more text logs as a correction, which matches AC-7. The /clear baseline, the foreign-continuation store and the fail-open launcher reduce noise; none adds a loop. One non-blocking wording fix in AC-2: 'fires on every positive' conflicts with 'at least 8 of 10 fire'.

## architecture-reviewer: FINDINGS; intent fit establishes

- A9-1 (non-blocking): AC-2 contradicts itself: it says the claim test 'fires on every positive', then accepts 'at least 8' of the 10 pinned overstatements. That leaves it unclear which oracle applies. Evidence: 259kb spec line 77, AC-2: 'fires on every positive (including ...) from a pinned set of at least 10 realistic overstatements of which at least 8 fire'.
- A9-2 (non-blocking): AC-6 has a stray ', ;' fragment, which looks like a dropped clause from editing. Evidence: line 81: 'Codex Stop and session-start entries with `commandWindows`, ; foreign entries'.
- A9-3 (non-blocking): The 'the whole' and 'the entire' forms add no new false-positive or loop risk. They need a reviewed, checked or verified verb directly before them, followed by exactly one noun. The negation and quote rules still apply, and the marker plus host flag still allow only one continuation. Requirement 5's whole-message 'No gaps' rule, the /clear baseline and the fail-open launcher are consistent with AC-4, AC-6 and AC-7. Evidence: Requirement 3.2 (line 41), Requirement 5 (line 44), Requirement 6.1/6.3 (lines 46, 48), AC-4/AC-7 (lines 79, 82).
- Executed: grep -n on the 259kb spec for the new requirement and AC terms

The plan holds and nothing blocks it. The new requirements are consistent and measurable, and they add no loop risk. The 'the whole' form is bounded to a reviewed, checked or verified verb plus one noun, so ordinary prose rarely triggers it. Two text fixes remain. AC-2 says 'every positive' but accepts 'at least 8 of 10'; reword it to one oracle. AC-6 has a stray ', ;'.

## docs-contract-reviewer: FINDINGS; intent fit partially

- F1 (non-blocking): AC-2's 10% bound is weakly measurable and the new forms add false-positive risk: 'the whole/the entire + one noun' after reviewed/checked/verified can fire on ordinary prose such as 'I checked the whole file' (a legitimate scoped claim) or 'verified the entire flow', and 10% of 30 allows 3 firings. Evidence: 259kb spec Req 3.2 line 41; AC-2 line 77. Pin the 'whole/entire' forms as negatives-in-corpus and state that the corpus bound is counted per phrase form, or require at most 2 of 30.
- F2 (non-blocking): Loop risk is not increased: continuation is once-only, guarded by the host flag and the hook's own marker, and a foreign continuation stores the fingerprint and logs nothing. Requirements 5 and 6 are consistent with AC-4, AC-6 and AC-7 as worded. Evidence: Req 4/5 (lines 43-45), AC-4 line 79, AC-7 line 82, Req 6.3 line 48. Minor gap: AC-2's 'at least 8 of 10 fire' pins a recall floor but the pinned set is not named as a literal in the test, unlike the phrase list.
- Executed: grep over the 259kb spec for the new requirement and AC wording (read-only)

The new requirements are consistent with each other and with the ACs, and they add no loop risk. The only concern is that the 'the whole/the entire' forms may fire on ordinary prose. The 10% bound on a 30-message corpus allows 3 firings, so a per-form cap or a pinned negative would make it measurable. Nothing blocks readiness.

## council-chair: FINDINGS; intent fit partially

- C10-1 (blocking): AC-2 contradicts itself, so it cannot be measured as written. It says the claim test 'fires on every positive' but also accepts 'at least 8' of at least 10 pinned overstatements. Pick one rule: the four named examples always fire, and at least 8 of the 10 or more pinned overstatements fire. Evidence: All five lanes found this at spec line 77 (RT10-1, CR10-1, QA10-1, A9-1, F1/F2). Code-reviewer marked it blocking. The others called it a wording fix, but none argued it can be measured as written.
- C10-2 (non-blocking): AC-6 contains a stray ', ;' fragment, probably a clause dropped during editing. Evidence: Line 81: 'Codex Stop and session-start entries with `commandWindows`, ; foreign entries' (A9-2).
- C10-3 (non-blocking): Optional tightening: count the 10% corpus bound per phrase form, or pin 'the whole/the entire' negatives, because 10% of 30 allows 3 firings. Evidence: docs-contract F1. Four lanes found the false-positive risk low: the pattern needs a reviewed/checked/verified verb plus one noun, and the existing corpus result is 0 of 40.
- C10-4 (non-blocking): The new requirements are consistent with each other and with the other ACs, and add no loop risk: Requirement 5 whole-message 'No gaps' matches AC-7, Requirement 6.1 /clear matches AC-4, Requirement 6.3 fail-open matches AC-6, and the marker plus foreign-continuation store keeps continuation to one. Evidence: All five lanes agree (RT10-2, CR10-2, QA10-2, A9-3, F2).
- Executed: None by the chair. This verdict combines the five lane reports, which ran read-only grep and sed on the 259kb spec.

FINDINGS. AC-2 says the claim test fires on every positive but also accepts 8 of 10, so it cannot be measured until it states one rule. That blocking finding survives. The other new requirements are consistent and measurable, and add no loop risk; the false-positive risk from 'the whole/the entire' is low. Two non-blocking fixes: remove the stray ', ;' in AC-6, and optionally count the corpus bound per phrase form.

