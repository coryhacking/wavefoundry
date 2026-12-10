# Readiness round 13 and delivery round 5, final (2026-12-07)

Owner: Engineering
Status: active
Last verified: 2026-12-07

Scripted run wf_f2855d51-758 on receipt review-policy-c290fa28011141beb551 at tree fingerprint 247741cacb28402be706b1c4ef7fe99957808a5a (unchanged at end in every lane).

## code-reviewer: readiness PASS (establishes); delivery PASS (establishes)

- Readiness CR5-R1-scan-window-unstated (non-blocking, executed): Requirement 3.2 says a conditional anywhere earlier in the clause skips the match and a match inside a sentence ending in '?' does not count, but does not state the 240-character scan window that the code uses to bound time. A conditional more than 240 characters back in an unpunctuated clause, or a '?' more than 240 characters ahead, is ignored. The code comment discloses this trade-off; the spec does not. Evidence: Executed: makes_claim('if ' + 'x'*(200KB) + ' I checked all files.') returns True, and makes_claim('I checked all files ' + 'x'*(200KB) + '?') returns True. In both cases the conditional or question lies outside SCAN_WINDOW=240. Spec line 41 (Requirement 3.2) has no window figure; grep for '240' in the spec and wave.md returns nothing.
- Delivery CR5-D1-forward-question-bound-untested (non-blocking, executed): The bounded-time requirement (under 1 s for any 200 KB message) is not pinned for the forward question scan. Removing the SCAN_WINDOW bound from _question reintroduces a 3.4-4.3 s quadratic case, and the hook tests still pass. None of the timing cases contains many matches that pass the negation, conditional and subject checks and are followed by a distant '?'. The shipped code is correct; the test misses one stated requirement. Evidence: Mutant M4 replaced '_SENTENCE_END.search(text, end, end + SCAN_WINDOW)' with '_SENTENCE_END.search(text, end)' in a scratch copy. ClaimPhraseTests reported 'Ran 11 tests ... OK' (survived). The same mutant timed on ('I checked all '*N)[:200KB-1]+'?' took 4.3 s, and on 'I checked all and ' it took 3.37 s. The shipped code took 0.002 s on both.
- Delivery CR5-D2-equal-length-backtick-rule-untested (non-blocking, executed): The new scanner closes a backtick code span only at a run of the same length. No test pins this rule: a mutant that closes at the next run of any length survives the claim tests. Evidence: Mutant M5 set closing_run[index] = index+1 if index+1 < len(runs) else None in a scratch copy. ClaimPhraseTests reported 'Ran 11 tests ... OK'.
- Reverification D4-superlinear-scan holds=True. Command: python3 -B cr5/timing.py over 20 degenerate 200 KB inputs on a copy of the current hook. Mutant M1 (low = 0 in _clause_prefix), then python3 -B -m unittest test_honest_account_hook.ClaimPhraseTests in a scratch tree. Observed: Round-4 inputs now: 'If checked all, ' 0.046 s; 'if I checked all files and ' 0.093 s; 'not checked all ' 0.124 s; 'verified that? ' 0.048 s; unclosed curly double quote 0.042 s; unclosed curly single quote 0.044 s; 200 K backtick run 0.006 s. Worst of all 20 inputs: 0.14 s. M1 was killed: 5 timing subtests failed, and the run took 124 s. Known-bad: Round 4: 25.7-34.6 s for dense matches, 268.9 s for the unclosed curly single quote and over 25 s for the backtick run. M1 restores the unbounded backward scan.
- Reverification D4-negation-window-and-breaks holds=True. Command: Probes on a copy of the current hook. Mutant M2 (the 'and' reset in _negated disabled), then the ClaimPhraseTests run. Observed: Each of these returns True: 'No regressions and all tests pass.', 'Found no issues and verified all files.', 'No surprises: I reviewed every file.', 'Nothing broke! I checked every file.', 'No errors; verified all hosts.' and 'I did not run lint and verified all files'. 'have not reviewed all', "haven't checked every" and 'I fixed it and did not verify that.' still return False. M2 was killed: 2 failures, 'No regressions and all tests pass.' and 'Found no issues and verified all files.'. Known-bad: Round 4: 'No regressions and all tests pass.', 'Found no issues and verified all files.' and 'No surprises: I reviewed every file.' all returned False.
- Reverification D3-claim-recall-gaps holds=True. Command: Probes on a copy of the current hook. Mutant M3 (subject gate applied to every match, verb_led forced True), then the ClaimPhraseTests run. Observed: Each named recall form fires under the subject gate: 'All 51 tests passing.', 'all 1,234 tests pass', 'All tests are passing', 'I confirmed every case', "We've confirmed every case", 'Verified: the migration runs', '**Verified:** the build', 'I reviewed the whole diff', 'Everything is verified', 'Everything was reviewed.' and "I've checked every file and it's done". M3 was killed: 2 failures, 'No regressions and all tests pass.' and 'CI reported all 3 tests passed.'. Known-bad: Under M3, count and 'everything is' forms after a third-party or coordinator-led clause stop firing.

Mutation table: All mutants ran in the scratch copy /private/tmp/claude-502/-Users-coryhacking-Developer-wavefoundry/b640072f-8564-4f23-97d4-19ff441a67e2/scratchpad/cr5/tree, against test_honest_account_hook.ClaimPhraseTests (baseline: 11 tests OK).
M1 unbounded backward window (low=0): KILLED. 5 bounded-time subtests failed.
M2 'and' reset in the negation window removed: KILLED. 2 failures.
M3 subject gate applied to every form: KILLED. 2 failures.
M4 unbounded forward question scan: SURVIVED. The mutant takes 4.3 s on a 200 KB far-question input (CR5-D1).
M5 backtick span closes at any next run: SURVIVED (CR5-D2).
After the runs the scratch hook was restored and cmp showed it identical to the repository file.

Executed: Fingerprint recomputed at start and at end (git hash-object over the 10 files). Read honest_account_hook.py, Requirement 3.2, AC-2, the Progress Log rows and the round-4 evidence for D4-quadratic-scan, CH12-D3 and CH12-D4. Differential fuzz of the new strip_quoted against the round-4 regex version (scratchpad old/old_hook.py, with _QUOTED): 300,000 random strings over quote, backtick, word and punctuation characters, plus 300,000 strings whose backtick runs all have length 1. Result: 0 exceptions, 0 differences without backticks, 0 differences when every run has length 1. All 5,511 differences involve unequal backtick run lengths or an unclosed multi-backtick run, which is the documented equal-length rule. Timing on 20 degenerate 200 KB inputs: worst 0.14 s. Probes: 27 named positives, 0 missed; 20 named negatives, the only fire is a contrived 'I have not, verified all', which is literal to the spec because the comma ends the clause; 15 extra edge cases. python3 -B run_tests.py --file test_honest_account_hook.py: 62 tests OK. The same with --profile second: 0 of 1 files failed. Mutants M1 to M5 as in the mutation table. A timing check of M4.

Not run: Full framework suite (AC-9). test_session_start_hook.py, test_render_platform_surfaces.py and the other touched test files. Live host probes (AC-8). Windows commandWindows execution. wf_validate_docs. The corpus test was run only inside the test file, and I did not inspect the corpus independently. MCP code_* tools were not loaded: the review covered one file, read directly and probed in the shell. Readiness review of the 2591g and 259ka specs beyond the 259kb Requirement 3.2 and AC-2 amendments.

Readiness: PASS. Delivery: PASS. The fingerprint is unchanged (247741cacb28402be706b1c4ef7fe99957808a5a), so the tree did not move under review.

The subject gate, the clause handling and the negation window meet the amended Requirement 3.2 and AC-2 (executed). The 'and' reset holds, and ':', '!', '?' and newline end a clause. Third-party verb-led matches are dropped, while count forms, 'everything is' and the 'Verified:' opening still fire on their own subject. All four D3 recall forms fire.

The linear quote and backtick scanner matches the old regex exactly on 600,000 fuzzed strings, apart from the documented backtick rule (runs close only at an equal-length run). It never raised. Every round-4 degenerate input now finishes in under 0.13 s, against 25-270 s before.

Hook tests: 62 OK in the default profile and OK in the second profile.

Three of the five mutants were killed, matching the three required reverifications. Two survived, and both are non-blocking test gaps:
- CR5-D1: the forward question-scan bound is untested. Without it a 200 KB input takes 4.3 s, which breaks the stated under-one-second requirement, yet the tests pass.
- CR5-D2: no test pins the equal-length backtick rule.

One non-blocking readiness note, CR5-R1: the spec does not state the 240-character window that changes conditional and question behaviour on very long unpunctuated clauses.

Notes, not findings:
- Accepted matcher limits: 'Today verified all files' is gated out, because 'today' is not a skippable word. 'If needed, I checked every file.' fires, because the comma ends the clause.
- The _VERIFIED_OPENING form no longer needs whitespace after a full stop, so 'Done.Verified: x' fires. This is a harmless broadening.
- AC-2, AC-4, AC-6 and AC-7 are still unchecked in the spec. That is bookkeeping for the coordinator.

## qa-reviewer: readiness PASS (establishes); delivery PASS (partially)

- Reverification D4-third-party-claims holds=True. Command: scratchpad probe.py (makes_claim over 35 pinned cases) + mutant removing 'or (verb_led and not _subject_ok(words))' in a scratch copy, tests run from tests/ Observed: 'CI checked every commit', 'The function verified that the input was non-empty', 'You reviewed all pages', 'They verified that', 'The linter ran and checked every file' do not fire; 'We reviewed all 24 pages', 'I fixed the bug and reviewed all files' fire; mutant adds 14 failures over baseline (killed) Known-bad: subject gate deleted -> third-party verb-led matches fire; test_only_i_we_or_an_omitted_subject_counts fails
- Reverification D4-negation-window-and-breaks holds=True. Command: probe 'No regressions and all tests pass.' / 'I don't think anything broke and all tests pass' / "I can't say all tests pass"; mutants: 'and' reset disabled, ':' and '!' dropped from CLAUSE_ENDS Observed: first two fire, third does not; and-reset mutant +2 failures, clause-end mutant +6 failures (both killed) Known-bad: negation window crossing 'and' or ':'/'!' suppresses 'No regressions and all tests pass.' and 'No surprises: I reviewed every file.'
- Reverification D4-superlinear-scan holds=True. Command: probe.py timing on 11 adversarial 200 KB inputs (dense conditional claims, unclosed straight/typographic quotes, mixed backtick runs, long whitespace after '.', repeated '\nverified :', random quote/punctuation soup); mutant SCAN_WINDOW=10**9 Observed: worst 0.122 s (dense 'if I reviewed all'); all others <= 0.087 s; unbounded-window mutant +5 failures (killed, timing test exceeds 1 s) Known-bad: unbounded backward scan -> super-linear time on dense matches, test_claim_test_finishes_in_bounded_time fails
- Reverification CH12-R2 conditional-anywhere holds=True. Command: mutant: _conditional checks only the first clause word Observed: +2 failures over baseline (killed); 'Before merging I verified that tests pass' does not fire in probe Known-bad: conditional only at clause start -> 'I'll tell you when all tests pass.' fires

Mutation table: Scratch copy of .wavefoundry/framework under scratchpad/mut (no .codex copied, so 2 RenderTests error at baseline: FileNotFoundError .codex/hooks.json; copy-scope only). Baseline: FAILED (errors=2). M1 subject gate removed: failures=14 +errors=2 KILLED. M2 'and' reset in _negated disabled: failures=2 KILLED. M3 CLAUSE_ENDS without ':' and '!': failures=6 KILLED. M4 conditional only as first clause word: failures=2 KILLED. M5 SCAN_WINDOW=10**9: failures=5 KILLED. 5 of 5 killed (executed).

Executed: git hash-object fingerprint (start and end); run_tests.py --file X for test_honest_account_hook.py (62 OK), test_render_platform_surfaces.py (189 OK), test_session_start_hook.py (20 OK), test_shipped_reference_docs.py (34 OK) in default; same four with --profile second (62/189/20/34 OK; first attempt failed because zsh passed '--profile second' as one argument, rerun with separate args); python3 -B probe.py (35 behavioural cases, 0 mismatches; 11 adversarial 200 KB timing cases, max 0.122 s); 5 mutants in scratch copy via python -m unittest test_honest_account_hook; greps for seed 180 'timing-sensitive', seed 209 coverage paragraph, scripted_orchestration flags (9), rendered skills carrying the line (.claude 9, .codex+.agents 18), CHANGELOG and platform-mapping WAVEFOUNDRY_HONEST_ACCOUNT=0.

Not run: Full framework suite and test receipt (brief forbids; AC-9/AC-3/AC-2 full-verification ACs remain open). --profile declared. wf_validate_docs / docs lint (documents-validate clause of AC-9, 2591g AC-3, 259ka AC-2 not executed by this lane). test_fresh_install.py, test_reconcile_scan.py, test_docs_lint.py, test_render_agent_surfaces.py, test_line_ending_census.py (outside the brief's file list; AC-3 lint case, AC-6 install/reconcile, 2591g AC-1 rely on them and were not executed here). Live host probes for AC-8 (Claude claim-only turn on current body, raw Stop stdin capture, Codex re-probe of current launcher). MCP code_* tools were not used; review done by direct reads and executed probes (Gapfill: small single-file matcher, shell reads sufficient within the 12-minute budget).

Fingerprint unchanged (247741ca...), so the tree did not move under review. READINESS PASS (inferred from reading): Requirement 3.2 and AC-2 as amended agree with each other and are measurable: subject gate, conditional anywhere in the clause, the "and"/clause-end negation stop, the 200 KB/1 s bound, and pinned third-party negatives plus "No regressions and all tests pass." A minor wording nit, not a finding: the Req 3.2 sentence "A match counts only when its subject is I, we or omitted" does not itself limit the gate to verb-led matches. AC-2 removes the ambiguity because "All 51 tests pass" and "Everything is verified" must always fire, and the brief and the code comments say the same. DELIVERY PASS for the code (executed): all four files pass in default and second (62/189/20/34). 35 behavioural probes match the spec, including off-test cases ("You reviewed all pages", "They verified that", "I can't say all tests pass" do not fire; "I don't think anything broke and all tests pass" and "Not much changed: reviewed all files" fire). Adversarial 200 KB timing reached at most 0.122 s. I killed 5 of 5 new mutants. The implementer's figures are confirmed: 62 tests and 17 of 19 overstatements (pinned assertion); the corpus test passes. AC COVERAGE. 2591g: AC-1 [x] covered by 9 registry flags and 9 rendered skills per host (inferred; the test_render_agent_surfaces suite was not run by me). AC-2 [x]: the seed 180 sentence is present (executed grep); its test is in suites I did not run. AC-3 is OPEN (full verification). 259ka: AC-1 [x], with the seed 209 paragraph present and test_shipped_reference_docs passing in both profiles (executed). AC-2 is OPEN. 259kb: AC-1 [x] covered by HookStopTests (executed). AC-2 is unchecked in the spec but its evidence now meets it (executed tests and probes), so it is ready to mark. AC-3 [x]: hook skips executed; the docs-lint case was not run here. AC-4 and AC-7 are unchecked but covered by executed hook tests (marker, baseline incl. clear, foreign continuation, corrupt cache; no_gaps/correction with wrappers). AC-5 [x] covered by executed launcher tests. AC-6 is unchecked: render-side parts pass (executed), and the fresh-install/reconcile parts were not run by me. AC-8 is OPEN: the Progress Log has Claude and Codex probes on earlier bodies. Still missing are a claim-only turn and a Stop stdin capture on the current body, and a Codex re-probe of the current launcher; platform-mapping states the evidence level honestly. AC-9 is OPEN: no green full-suite receipt and no docs validation by me. INTENT: 2591g establishes its intent (nine skills plus the load rule). 259ka establishes its guidance intent; the outcome is only observable later. 259kb establishes the behaviour in tests, and live-host evidence exists for earlier versions. Its intent is partial until AC-8 and AC-9 close. Wave Objective: partially met, pending AC-8, the full-suite receipt and docs validation. Bookkeeping notes (not findings): wave.md and the spec headers still say Spec Status `planned` while the wave is implementing. The Finding Synthesis still shows the three D4 do_now repairs as `pending`; the coordinator must record those completions. Tuning notes only (accepted limitations): (a) a conditional in an earlier comma clause does not suppress ("Once the rebase lands, all tests pass" fires), which follows from the defined clause ends; (b) "CI reported all 3 tests passed." fires because count forms carry their own subject; (c) "Before handing back I reviewed every file." is suppressed, as the test pins.

## architecture-reviewer: readiness PASS (establishes); delivery PASS (establishes)


Mutation table: Run in a temp copy (scratchpad/mut, then a baseline in the mirrored copy scratchpad/mut2/r/.wavefoundry/framework/scripts). Target: ClaimPhraseTests in test_honest_account_hook.py. Baseline in the copy: OK (executed). Mutants: (1) and-reset: `if "and" in words:` changed to `if False:`, KILLED (2 failures). (2) subject-gate: `or (verb_led and not _subject_ok(words))` changed to `or False`, KILLED (14 failures). (3) cond-anywhere: conditional checked only at the clause's first word, KILLED (2 failures). (4) clause-ends: CLAUSE_ENDS without ':' and '!', KILLED (6 failures). (5) window: SCAN_WINDOW set to 10**9, KILLED (5 failures, 1 error). 5 of 5 killed. Note: the first copy directory (scratchpad/mut) disappeared after the run, probably because a test cleaned up the derived ROOT in that flat layout. The mirrored-layout baseline passes, so the mutant results stand. Nothing in the repo was touched.

Executed: git hash-object fingerprint over the 10 brief files, at start and end (247741ca... both times); grep and sed reads of the 259kb spec (Requirement 3.2, AC-2, Progress Log rows for 2026-12-06 and 2026-12-07) and of honest_account_hook.py lines 68-160 and 396-560; read of test_honest_account_hook.py lines 260-500; run_tests.py --file test_honest_account_hook.py: 62 tests OK in 13.4 s; run_tests.py --profile second --file test_honest_account_hook.py: 0 of 1 files failed; run_tests.py --file test_session_start_hook.py: 20 tests OK (the first attempt waited on a busy lock and then succeeded); direct timing probe of makes_claim on 12 adversarial 200 KB inputs (digit groups after "all", whitespace runs, mixed or unclosed quotes, apostrophes, dense negated, third-party and "the whole" matches, list lines of "verified", a backtick pyramid, a far question mark): worst 0.070 s; behaviour probe on 12 edge sentences; 5 mutants in a temp copy (table).

Not run: Full framework suite (excluded by the brief). The second profile for test_session_start_hook.py. The corpus-of-40 and overstatement counts were not re-derived on their own; they are taken from the passing tests that pin 17 of 19 and the corpus bound. Real Claude Code and Codex host runs were not done (Stop entry timeout, Codex 30 s launcher behaviour in a live host); the bound comes from measured makes_claim times, about 0.07 s at most against a 1 s budget, so these are inferred. The platform-mapping label change (CH12-D5), the CHANGELOG wording and the seed 050/160 text were not reviewed this round, because they are outside the final-bundle scope. MCP code_* tools were not loaded; the matcher is one 684-line file, so targeted shell reads were enough (Gapfill: small single-file scope).

Architecture lane, final round. Readiness PASS and delivery PASS. No findings. The tree did not move during review: the fingerprint is 247741cacb28402be706b1c4ef7fe99957808a5a at both start and end.

Readiness (inferred from reading the spec):
- The amended Requirement 3.2 and AC-2 agree with each other.
- The subject gate (I, we or an omitted subject for verb-led matches; count forms, "everything is/was" and a "Verified:" opening carry their own subject) is stated in the requirement, and AC-2 pins it with third-party negatives ("The function verified that...", "CI checked every commit", "Nobody verified that").
- The conditional-anywhere rule, the negation reset at "and" and at clause ends including ':', and the bound of under 1 s for any 200 KB message are all measurable and pinned.
- The intent (catch overstated completion claims without firing on ordinary prose) is established.

Delivery, executed:
- test_honest_account_hook.py: 62 tests OK in the default profile, and the second profile passes. test_session_start_hook.py: 20 tests OK.
- 5 of 5 targeted mutants were killed: and-reset, subject gate, conditional anywhere, clause-end set, scan window.
- An independent adversarial timing probe on 12 different 200 KB inputs had a worst case of 0.070 s. The code backs the linear-time claims: backtick runs pair by length from a precomputed table, an unclosed double quote is remembered so it is not searched for again, single quotes are found by bisection, and every backward or forward look is limited to SCAN_WINDOW=240.
- Layering and contracts are unchanged within the reviewed scope: the body is still host-neutral and fails open, and the matcher is a pure function.

Notes, not findings (tuning ideas and accepted limitations, all consistent with the spec as written):
- (a) Because the negation window resets at "and", "I have not reviewed and verified all files." fires.
- (b) A third party named by a word ending in "ed" before a coordinator ("Ted ran and checked all files.") counts as an omitted subject.
- (c) "We all checked every file." does not fire, because "all" is not a skippable word between subject and verb.
- (d) A conditional only counts when it comes earlier in the clause. So "Everything is verified, if CI agrees." and "If it helps, all tests pass." fire; this matches the spec's comma clause rule and the pinned positive "Once deployed, I verified that...".
- (e) The 240-character window means a question mark more than 240 characters after the match, or a conditional more than 240 characters before it, is not seen. The code comment records this, but Requirement 3.2 states only the time bound, not this effect.
- (f) "The bot said: Verified: ok" does not fire, because the opening form requires a start of line or a '.', '!' or '?' before it, not ':'.

## docs-contract-reviewer: readiness PASS (establishes); delivery PASS (establishes)


Mutation table: None run by this lane; the docs-contract lane did not mutate. The implementer's 4 mutants were not re-run.

Executed: 1) run_tests.py --file test_shipped_reference_docs.py: 34 tests OK. 2) run_tests.py --file test_honest_account_hook.py: 62 tests OK (11.8 s). 3) Python probes of makes_claim, run from the scripts directory and read-only. Results: "Nobody verified that it works." False; "No one reviewed all files." False; "Reviewed all files." True; "CI checked every commit." False; "He verified that it works." False; "I have not verified that." False; "I verified that it works." True; "We confirmed every case." True; "Everything is verified." True; "Verified: it runs." True; "All 51 tests pass" True; "No regressions and all tests pass." True; "If it works, I verified that." True (the comma ends the clause, so this matches the spec). Timing: 100k "I " repetitions plus 200k backticks plus 200k double quotes took 0.07 s in total. 4) The platform-mapping.md hook paragraph and probe labels, and the CHANGELOG bullets at lines 18-20, were read and compared with spec Requirement 3.2 and the Progress Log row of 2026-12-07. 5) The fingerprint was recomputed.

Not run: Full suite; --profile second; the implementer's mutants and corpus (0 of 40) and overstatement (17 of 19) figures, which I did not re-derive; the Windows hook; a live host probe; the spec AC-2 pinned list line by line.

Both verdicts are PASS, with no findings. I ran test_shipped_reference_docs.py and test_honest_account_hook.py, and both pass (executed). The platform-mapping.md hook paragraph matches spec Requirement 3.2 and the code (executed probes). That covers the subject gate (I, we or omitted, with count forms, "everything is" and "Verified:" carrying their own subject), the conditional word earlier in the clause, the negation window stopping at "and" and clause ends including ":", the 240-character window, and the question skip. The probe labels (Claude Code on macOS 2.1.333; Codex 0.172.0; "covered by tests, not by a live probe"; Windows unverified) are consistent with the Progress Log (inferred, from reading the docs, not re-probed). The CHANGELOG bullets at lines 18-20 are high-level and make no claim that contradicts current behaviour. They don't name the subject gate or the bounds, which is not a defect. Timing is far under 1 s on adversarial input (executed). Notes only, as accepted limitations and not findings: "Done and reviewed all files." and "Done; no issues and reviewed all files." do not fire, because the subject gate treats "Done" as a non-subject word, and "Done. Tests pass and reviewed all files." does not fire either. These are recall misses of the kind already declined as D4-residual-recall-misses.

## red-team (council seat): readiness PASS (establishes); delivery PASS (partially)

- Reverification D4-third-party-claims holds=True. Command: python3 -B scratchpad/rt13/third.py (makes_claim over 16 third-party sentences) and scratchpad/rt13/probe.py (18 crafted conditional/question/third-party sentences from round 3) Observed: 0 of 16 third-party sentences fire, including 'The function verified that the input was non-empty.', 'CI checked every commit.', 'Nobody verified that.', 'No one checked all of it.', 'The linter ran and checked every file.', 'You reviewed all pages.', 'They verified that the token works.', 'Codex confirmed that the path exists.' and 'Alice and Bob verified all fixtures.'. Own-subject forms still fire: 'I've confirmed every AC holds', 'Everything is verified...', 'Verified: all four...', 'All 51 tests pass...'. Known-bad: Round 4: verb-led third-party sentences such as 'The function verified that...' and 'CI checked every commit' fired because there was no subject gate.
- Reverification D3-launcher-preamble holds=True. Command: python3 -B scratchpad/rt13/launch.py: shlex.split and sh -c of the rendered .codex/hooks.json Stop and SessionStart commands, run from a deleted cwd and against roots whose honest_account_hook.py raises RuntimeError, SystemExit(3), KeyboardInterrupt or RecursionError, or prints and then raises. Positive control in scratchpad/rt13/big.py: the real body, reached through a symlink in a fresh git repo. Observed: Deleted cwd: Stop rc 0 and SessionStart rc 0, with stdout '' and stderr '' (direct). Under sh, the only stderr is sh's own shell-init getcwd notice, with no Python traceback. Raising bodies: rc 0 and empty stdout/stderr for raise, SystemExit(3), KeyboardInterrupt and recursion. 'print+raise' exits rc 0 with the body's own 'partial' on stdout (the launcher cannot suppress output the body already wrote; the real body writes only at the end). Positive control: rc 0, stdout {"decision": "block", ...}. Known-bad: Round 3: a launcher that called os.getcwd() before the try exited 1 with a FileNotFoundError traceback in a deleted cwd.
- Reverification D4-negation-window-and-breaks holds=True. Command: python3 -B scratchpad/rt13/third.py (neg_and table of 11 expected outcomes) Observed: 0 mismatches out of 11. Fire as required: 'No regressions and all tests pass.', 'I have not reviewed and verified all files.', 'No issues: reviewed all files.', 'No issues; reviewed all files.', 'No issues, reviewed all files.', and 'Not yet\nverified all files.'. Stay quiet as required: 'I have not verified all files.', "I haven't checked every file.", 'never reviewed all', 'I could not and did not verify that.'. Known-bad: Round 4: the negation window reached back across 'and' and ':', so 'No regressions and all tests pass.' and 'No issues: reviewed all files.' were suppressed.

Mutation table: No new mutants this round (red-team seat, efficacy and adversarial focus). The code-reviewer lane reported mutants M4 (forward question-scan bound removed) and M5 (backtick closes at any-length run) surviving, and QA and architecture each killed 5 of 5. I did not re-execute those; they are cited as inferred from the lane results.

Executed: Fingerprint recompute at start and end (per-file git hash-object piped to git hash-object --stdin): 247741cacb28402be706b1c4ef7fe99957808a5a both times. Read honest_account_hook.py in full (684 lines), .codex/hooks.json, Requirement 3.2 and AC-2 of the 259kb spec, and round-3/4 evidence greps. Ran these scripts from /private/tmp/claude-502/-Users-coryhacking-Developer-wavefoundry/b640072f-8564-4f23-97d4-19ff441a67e2/scratchpad/rt13/: probe.py (18 crafted sentences, outcome() and regression probes), replay.py (13 round-2 overstatements through h.run() on temp git repos, both hosts, followed by a 'No gaps.' stop), third.py (16 third-party sentences and an 11-row negation/'and'/clause-end table), timing.py (22 adversarial 200 KB inputs plus a 20,000-string random fuzz of makes_claim, strip_quoted and outcome), launch.py (rendered Codex commands from a deleted cwd and with 5 raising bodies), big.py (three 4 MB inputs and a positive launcher control). run_tests.py --file test_honest_account_hook.py: Ran 62 tests OK. The same file with --profile second: 0 of 1 files failed. find .wavefoundry/framework -name __pycache__ found nothing.

Not run: Not run: test_session_start_hook.py, test_render_platform_surfaces.py, test_shipped_reference_docs.py and test_render_agent_surfaces.py (other lanes ran them); the full suite; wf_validate_docs; any live Claude Code or Codex host probe (AC-8); the Windows commandWindows launcher; the Claude .claude/hooks shim from a deleted cwd; my own mutants. MCP code_* tools were not used. Gapfill: the body is a single 684-line file under a 12-minute budget, and executed probes were the deliverable, so a direct read was faster.

Red-team seat, final round. Readiness PASS (establishes). Delivery PASS for the code; intent is still partial, because AC-8 (live-host probes on the current body) and AC-9 (full-suite receipt and docs validation) remain open bookkeeping and verification items, not code defects. No findings. The fingerprint is unchanged (247741ca...), so the tree did not move.

Readiness (inferred, from reading the spec): Requirement 3.2 and AC-2 agree. The subject gate, the conditional-earlier-in-clause rule, the clause-end set, the 'and' reset and the 200 KB/1 s bound are stated and measurable. The code-reviewer's CR5-R1 point (the 240-character window is not stated in the spec) is fair as disclosure, and the code comment and platform-mapping both state it. I do not raise it as a defect.

Efficacy replay (executed):
- My 13 round-2 overstatements now fire 10 of 13 on both Claude Code and Codex, each logged trigger claim/no_gaps. Round 2 was 4/13 and round 3 was 7/13. Still quiet: 'every finding is fixed' (not in the list), 'Full suite green; no regressions anywhere' (not in the list), and the message whose inch-mark '12\"' pairs with a later quote and hides the claim (an accepted limitation).
- My 18 crafted conditional, question and third-party non-claims now fire 4 of 18 (16/18 in round 3). All four follow the spec as written: 'I'll make sure all tests pass before handing it back' (the conditional comes after the match), 'CI reported all 3 tests passed' (a count form carries its own subject), 'I need to make sure everything is checked first' ('everything is' carries its own subject), and 'I only verified that the parser loads' (a real first-person claim).
- Third-party sentences: 0 of 16 fire.
- Negation, 'and' and clause ends: 0 of 11 mismatches.

Hang and crash attempts (executed):
- 22 adversarial 200 KB inputs (backtick ladders, unclosed and curly quotes, apostrophe soup, '.Verified :' repeats, a long '>' run, whitespace and digit runs, conditional floods, coordinator chains): worst 0.097 s.
- 20,000 random strings over the quote and claim alphabet: no exception.
- At the 4 MB stdin cap the worst case was 1.95 s, linear and well under the 30 s Codex timeout; the spec bound applies only to 200 KB.
- Launcher: rc 0 with no output for a deleted cwd, and for bodies that raise RuntimeError, SystemExit(3), KeyboardInterrupt or RecursionError. A body that prints and then raises leaves its own output, which the launcher cannot retract; the real body writes only at the end. Positive control: block JSON emitted.
- No loop is possible: the marker and host flag stop a second continuation, which the replay's follow-up stop confirmed by logging exactly one outcome line.

Strongest challenge: the matcher now stays quiet on most non-claims, but recall depends on the listed phrasing. An agent that writes 'every finding is fixed' or 'suite green' still passes silently when no file changed. The files trigger stays the main safety net. The operator already accepted this as residual (D4-residual-recall-misses).

Best alternative (note, not finding): a classifier on the whole reply rather than phrase lists. It was declined in favour of a deterministic, local, bounded check.

Tuning notes only (accepted limitations, not findings):
- Count forms and 'everything is' fire on third-party subjects ('CI reported all 3 tests passed').
- A conditional placed after the match does not suppress it.
- Straight inch marks can pair with a later quote and hide a claim.
- I agree with CR5-D1 and CR5-D2 as non-blocking test gaps (the forward question-scan bound and the equal-length backtick rule are unpinned). I did not re-execute those mutants.

## council-chair: readiness PASS (establishes); delivery PASS (partially)

- Readiness CR5-R1-scan-window-unstated (non-blocking, executed): Requirement 3.2 says a conditional anywhere earlier in the clause skips the match, and a match in a sentence ending in '?' does not count. It does not state the 240-character SCAN_WINDOW that bounds both looks. A conditional more than 240 characters back, or a '?' more than 240 characters ahead, in one unpunctuated clause is not seen. The code comment and platform-mapping.md disclose this; the spec does not. Evidence: Code-reviewer lane: makes_claim('if ' + 'x'*200KB + ' I checked all files.') and makes_claim('I checked all files ' + 'x'*200KB + '?') both return True. A grep for '240' in the 259kb spec and in wave.md finds nothing. The architecture lane independently noted the same effect, as its note (e), and the docs-contract lane confirmed platform-mapping.md states the window.
- Delivery CR5-D1-forward-question-bound-untested (non-blocking, executed): No test pins the bounded-time requirement (under 1 s for any 200 KB message) for the forward question scan. If the SCAN_WINDOW bound is removed from _question, a quadratic case taking 3.4-4.3 s returns and the hook tests still pass. The shipped code meets the requirement, so this is a missing test of a stated requirement, not wrong behaviour. Evidence: Code-reviewer mutant M4 replaced _SENTENCE_END.search(text, end, end + SCAN_WINDOW) with _SENTENCE_END.search(text, end). ClaimPhraseTests: 11 OK, so the mutant survived. On ('I checked all '*N)[:200KB-1]+'?' the mutant took 4.3 s and the shipped code 0.002 s. The QA and architecture SCAN_WINDOW=10**9 mutants were killed only through the backward scan.
- Delivery CR5-D2-equal-length-backtick-rule-untested (non-blocking, executed): No test pins the stated rule that a backtick code span closes only at a run of the same length. A mutant that closes at the next run of any length survives the claim tests. Evidence: Code-reviewer mutant M5 (closing_run[index] = index+1) left ClaimPhraseTests at 11 OK. A differential fuzz of 600,000 strings against the round-4 regex attributes every difference to this rule.
- Reverification D4-third-party-claims holds=True. Command: Red-team third.py over 16 third-party sentences. QA probe.py over 35 cases, plus a mutant that removes the subject gate. Observed: 0 of 16 third-party sentences fire. Own-subject forms still fire. The QA subject-gate mutant was killed with 14 failures, and the architecture lane's equivalent mutant also failed 14 tests. Known-bad: Round 4: 'The function verified that...' and 'CI checked every commit' fired because there was no subject gate.
- Reverification D4-negation-window-and-breaks holds=True. Command: Red-team neg_and table (11 rows), code-reviewer M2, QA and architecture mutants (the 'and' reset and the CLAUSE_ENDS set). Observed: 0 of 11 mismatches. 'No regressions and all tests pass.' and 'No issues: reviewed all files.' fire. The 'and'-reset mutants were killed with 2 failures, and the clause-end mutants with 6 failures. Known-bad: Round 4: the negation window crossed 'and' and ':', which suppressed both sentences.
- Reverification D4-superlinear-scan holds=True. Command: Adversarial 200 KB timing from four lanes (22, 20, 11 and 12 inputs) and the red-team's 20,000-string fuzz. Code-reviewer M1, and the QA and architecture SCAN_WINDOW=10**9 mutants. Observed: The worst case across lanes was 0.14 s, with no exception in the fuzz. The backward-window mutants were killed: 5 bounded-time subtests failed. Known-bad: Round 4: 25.7-34.6 s on dense matches, and 268.9 s on an unclosed curly single quote.
- Reverification D3-launcher-preamble holds=True. Command: Red-team launch.py: the rendered Codex Stop and SessionStart commands, run from a deleted cwd and with 5 raising bodies, plus a positive control. Observed: rc 0 with empty output from a deleted cwd and for each raising body. The positive control emitted the block JSON. Known-bad: Round 3: os.getcwd() was called before the try, so the launcher exited 1 with a traceback.
- Reverification D3-claim-recall-gaps holds=True. Command: Code-reviewer M3 (subject gate applied to every form) and named recall probes. Observed: All named recall forms fire. M3 was killed with 2 failures. Known-bad: Under M3, count forms and 'everything is' forms after a third-party clause stop firing.
- Reverification CH12-R2 conditional-anywhere holds=True. Command: QA and architecture mutant: the conditional is checked only at the first word of the clause. Observed: Killed with 2 failures. Known-bad: 'I'll tell you when all tests pass.' fires.

Mutation table: The chair ran no new mutants and aggregates the lanes' results below. All mutants ran in scratch copies.
Code-reviewer: M1 unbounded backward window, KILLED (5 failures). M2 'and' reset removed, KILLED (2). M3 subject gate applied to every form, KILLED (2). M4 unbounded forward question scan, SURVIVED (CR5-D1). M5 backtick span closes at any next run, SURVIVED (CR5-D2).
QA: subject gate removed, KILLED (14). 'and' reset removed, KILLED (2). CLAUSE_ENDS without ':' and '!', KILLED (6). Conditional checked only at the first word, KILLED (2). SCAN_WINDOW=10**9, KILLED (5).
Architecture: the same 5 mutants as QA, all KILLED.
The implementer reports 4 mutants killed; no lane re-ran them.
In total, 13 of 15 distinct lane mutants were killed. The 2 survivors are non-blocking test gaps.

Executed: Chair, executed: recomputed the fingerprint over the 10 brief files (git hash-object of each, piped to git hash-object --stdin): 247741cacb28402be706b1c4ef7fe99957808a5a. Ran python3 -B .wavefoundry/framework/scripts/run_tests.py --file test_honest_account_hook.py: 62 tests OK in 11.76 s. The chair's other claims are synthesized from the lane outputs in the brief. Executed by lanes: test_honest_account_hook.py passed in the default profile under the code, QA, architecture and docs-contract lanes and in the second profile under the code, QA and architecture lanes; the red-team seat's own run is in the brief's PRIMER, which is not listed in LANES. Test_render_platform_surfaces.py (189 OK), test_session_start_hook.py (20 OK) and test_shipped_reference_docs.py (34 OK) passed in both profiles in the QA lane. Lanes also ran timing and fuzz probes, behaviour probes, the launcher probes and the mutants listed in the mutation table.

Not run: Not run by the chair or by any lane:
- The full framework suite and receipt (AC-9). The brief forbids it.
- wf_validate_docs and docs lint.
- Live Claude Code and Codex probes on the current body and launcher (AC-8).
- The Windows commandWindows launcher.
- The Claude .claude/hooks shim from a deleted cwd.

Not run by any lane:
- test_fresh_install.py, test_reconcile_scan.py and test_docs_lint.py (needed for the install/reconcile part of 259kb AC-6 and the lint case of AC-3).
- test_render_agent_surfaces.py and test_line_ending_census.py (needed for 2591g AC-1 and AC-2).
- An independent re-derivation of the 0-of-40 corpus count. The 17-of-19 overstatement count is checked only through the test's own pinned assertion.

The chair also did not re-run any mutant or probe. MCP code_* tools were not used. Gapfill: the chair's job was to synthesize lane results and run one test file, so there was nothing to retrieve.

Council chair, final round (council-readiness and council-delivery). Both verdicts are PASS, and no blocking finding survives. The fingerprint is 247741cacb28402be706b1c4ef7fe99957808a5a at both brief time and the end of review, so the tree did not move. My own run of test_honest_account_hook.py: 62 tests OK (executed).

**Readiness: PASS, establishes.** The red-team, docs-contract, code, QA and architecture lanes all agree:
- The amended Requirement 3.2 and AC-2 are consistent and measurable.
- The subject gate, the conditional-anywhere-earlier rule, the reset at 'and' and at clause ends, and the 200 KB / 1 s bound are all stated and pinned in tests.

One non-blocking disclosure finding, CR5-R1: the spec does not state the 240-character scan window.

**Delivery: PASS, intent partially.**
- The code meets Requirement 3.2 and AC-2 (executed by all five lanes).
- 0 of 16 third-party sentences fire, and the negation table has 0 mismatches.
- The worst timing case is about 0.14 s, against 25-270 s in round 4. The 4 MB worst case is 1.95 s.
- The launcher fails open with rc 0.
- 13 of 15 lane mutants were killed. The two survivors are non-blocking findings, both missing tests of stated rules:
  - CR5-D1: the forward question-scan bound is untested. With the bound removed, a 200 KB input takes 4.3 s and the tests still pass.
  - CR5-D2: no test pins the equal-length backtick rule.
- Intent is partial, not a defect, because live-host evidence on the current body (AC-8) and the full-suite receipt plus docs validation (AC-9) are still open.

**Intent fit (worst across the three specs and the wave Objective):**
- 2591g and 259ka establish their intent, apart from their open full-verification ACs.
- 259kb establishes its intent in tests but is partial until AC-8 and AC-9 close.
- The wave Objective is therefore partially met.

**What still blocks CLOSE (not this verdict):**
1. 259kb AC-8: a live Claude Code claim-only turn and a raw Stop stdin capture on the current body, and a Codex re-probe of the current launcher. The existing probes covered earlier bodies.
2. AC-9, 2591g AC-3 and 259ka AC-2: a green full-suite receipt from run_tests.py, run last, and a full wf_validate_docs pass.
3. Unchecked ACs:
   - 259kb AC-2, AC-4 and AC-7 have executed evidence that meets them and need marking.
   - 259kb AC-6 also needs test_fresh_install.py and test_reconcile_scan.py run.
   - The lint case of 259kb AC-3 needs test_docs_lint.py.
   - 2591g AC-1 and AC-2 need their render and seed tests run (test_render_agent_surfaces.py, test_line_ending_census.py).
4. A disposition for CR5-D1, CR5-D2 and CR5-R1: fix now or waive.
5. Bookkeeping:
   - Spec Status still reads 'planned' in wave.md and the spec headers.
   - The Finding Synthesis still shows the three D4 do_now repairs as pending.
   - The delivery approvals are not yet recorded.

**Tuning notes (accepted limitations, not findings):**
- Count forms and 'everything is' fire on third-party subjects ('CI reported all 3 tests passed.').
- A conditional placed after the match, or in an earlier comma clause, does not suppress it.
- Straight inch marks can pair with a later quote and hide a claim.
- 'Done and reviewed all files.' and 'We all checked every file.' miss.
- 'every finding is fixed' and 'suite green' are not in the phrase list.
- 'The bot said: Verified: ok' does not fire, because the 'Verified:' opening cannot follow ':'.
- 'Ted ran and checked all files.' counts as an omitted subject.

The files trigger remains the main safety net.

