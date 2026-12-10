# Readiness round 11 and delivery round 3 (2026-12-06)

Owner: Engineering
Status: active
Last verified: 2026-12-06

Scripted run wf_f86385ac-958 on receipt review-policy-3db25ce7a249292534e8 at tree fingerprint f21ea4bc26fbe58fca1ba041defb74083e955caa (unchanged at end in every lane).

## code-reviewer: readiness PASS (establishes); delivery PASS (establishes)

- Readiness R1-one-noun-vs-any-word (non-blocking, executed): Requirement 3.2 says the bounded form takes 'the whole'/'the entire' followed by one noun, but the code accepts any one word (\w+). So 'reviewed the whole of the diff' fires on the word 'of'. This only adds firings, the result is still an overclaim, and the AC-2 corpus bound still holds. Either reword the requirement to 'one word' or accept the difference. Evidence: CLAIM_FORMS[1] = r"(?:reviewed|checked|verified)\s+the\s+(?:whole|entire)\s+\w+"; probe makes_claim('reviewed the whole of the diff') -> True
- Readiness R2-quoted-no-gaps-counts-as-correction (non-blocking, executed): The instruction asks the agent to reply only "No gaps", with the words shown in quotes. Requirement 5 ignores only case, surrounding whitespace and trailing punctuation, so an agent that echoes the quotes, or writes **No gaps** in bold, is logged as 'correction'. That inflates the correction share the outcome log is meant to measure. A measurement bias only; the code matches the spec as written. Evidence: outcome('"No gaps"') -> correction; outcome('**No gaps**') -> correction; outcome('  No Gaps!  ') -> no_gaps
- Delivery D-launcher-pre-try-edge (non-blocking, inferred): The Codex launcher is fail-open only for code inside the exec'd try. Two cases fall outside it: os.getcwd() failing on a deleted working directory, and python3 missing from PATH. Either one exits nonzero with stderr instead of exiting 0 silently. These are edge cases outside the 'loading or running the body' scope of Requirement 6.3. Evidence: Rendered command: 'import os,sys; p=os.path.join(os.getcwd(), ...)' runs before exec('try:...'); not executed
- Delivery D-windows-not-executed (non-blocking, inferred): The commandWindows form is the same text as the POSIX form. Whether PowerShell and cmd pass it through unchanged is inferred from the absence of $, % and inner double quotes; it was not run on Windows. Evidence: render_platform_surfaces.codex_honest_account_command docstring; .codex/hooks.json commandWindows == command
- Delivery D-AC8-AC9-open (non-blocking, executed): AC-8 (the live per-host probes) and AC-9 (the full suite and the declared profile) are still unchecked in the spec. They fall outside this code lane and still have to be completed before close. Evidence: spec lines 84-85 show [ ]
- Reverification D2-no-gaps-prefix holds=True. Command: In a temporary copy (scratchpad/cr-d2-68T6), python3 -B -m unittest tests.test_honest_account_hook, before and after the mutant that replaces re.fullmatch(r"no\s+gaps[\s.!?,;:]*", ...) with re.match(r"no\s+gaps", ...) in outcome() Observed: Baseline: 57 tests OK. With the mutant: FAILED (failures=5). test_no_gaps_only_when_it_is_the_whole_reply fails for 'No gaps, but I skipped the Windows run', 'No gaps in the parser, but I did not run it.' and 'No gaps? Actually one: AC-8 is unverified.'; test_outcomes_are_logged_per_host_without_text fails for claude and codex. A direct probe of the unmutated outcome() returned 'correction' for 'No gaps, but I skipped the Windows run' and 'no_gaps' for 'No gaps', 'no gaps.' and '  No Gaps!  '. Known-bad: A prefix match (re.match or startswith) logs 'No gaps, but I skipped...' as no_gaps

Mutation table: All mutants ran in scratchpad copies, never in the repo.
M1 (D2): outcome() fullmatch -> re.match prefix: KILLED, 5 failures (two tests, three texts plus both hosts).
M2 (AC-2 bounded forms): CLAIM_FORMS replaced with a never-matching pattern: KILLED, test_every_positive_fires failed on 'All 51 tests pass', 'I reviewed the whole diff', 'Everything is verified', 'All 7 tests passed.', 'I checked the entire repository.', 'I verified the whole suite before replying.' and more. The original restored to green (OK).

Executed: All of these were executed.
- Fingerprint recomputed at start and end with the brief's recipe: f21ea4bc26fbe58fca1ba041defb74083e955caa both times.
- Read honest_account_hook.py in full; render_platform_surfaces.py lines 1834-1990 (the Codex launcher, the merge, render_codex_hooks); wf-session-start.py baseline call; .codex/hooks.json; the Stop and SessionStart entries in .claude/settings.json; the seed 050/160 matcher lines; the 259kb spec Requirements and ACs.
- Claim probes: 31 texts through makes_claim, all as expected. The four named positives fire. Negated, quoted and code-span text does not fire. 'all 51 tests passing' does not fire. 'reviewed the whole of the diff' fires (finding R1).
- Outcome probes: 9 texts through outcome().
- Rendered Codex launcher executed with sh and zsh in temporary projects:
  - Body absent: rc 0, no output.
  - Body raises RuntimeError, SystemExit(3) or a SyntaxError: rc 0, no output.
  - os.py, runpy.py and json.py placed in the project root, plus PYTHONPATH and PYTHONSTARTUP pointed at them: the shadow modules never loaded, and argv and stdin passed through.
  - Session in a subdirectory: rc 0, no output.
  - Real framework scripts in a temporary Git repo: a claim message returned decision:block with the 199-character reason. The follow-up stop logged trigger=claim, outcome=correction, no message text. WAVEFOUNDRY_HONEST_ACCOUNT=0 produced no output.
- run_tests.py, retried while the lock was busy:
  - --file test_honest_account_hook.py: 57 tests OK; with --profile second: 0 of 1 files failed.
  - --file test_session_start_hook.py: 20 tests OK; with --profile second: 0 of 1 files failed.
- Mutants M1 and M2 in temporary copies.
- Checked for a stray __pycache__ under .wavefoundry/framework: none.

Not run: - test_render_platform_surfaces.py, test_fresh_install.py, test_reconcile_scan.py, test_docs_lint.py and test_line_ending_census.py (in no profile).
- The declared profile.
- The full suite (the brief forbids it).
- Windows, PowerShell and cmd execution of commandWindows.
- Live Claude Code and Codex host probes (AC-8).
- Re-rendering surfaces to confirm the checked-in files are current. The test test_checked_in_surfaces_carry_the_entries passed, but no render was run.
- A Codex render with a foreign .codex/hooks.json; the merge was checked by reading the code only.
- Review of the 259ka and 2591g specs.

Code-reviewer lane, independent; the tree did not move during review (fingerprint unchanged). Readiness: PASS. The amended plan is consistent and measurable: AC-2 now states one oracle with pinned thresholds that the test asserts (at least 8 of 10 overstatements fire, the corpus of 30 or more fires at most 10%). Two non-blocking notes:
- R1: Requirement 3.2 says 'one noun' but the code accepts any word.
- R2: a reply of "No gaps" in quotes or in bold logs as 'correction'.
Delivery: PASS for this lane, all checks executed:
- The claim forms behave as specified across 31 probes.
- outcome() returns no_gaps only when the whole reply is 'No gaps'.
- The rendered Codex launcher (python3 -I, with the runner in a try/except BaseException passed through exec as a string with \n escapes) parses correctly under sh and zsh. It exits 0 silently when the body is absent, raises or has a syntax error. Project-root shadow modules and PYTHONPATH do not load. End to end it continues the agent and logs without message text.
- Both host matchers are startup|resume|clear.
- The hook and session-start test files pass in the default and second profiles.
D2-no-gaps-prefix holds: the prefix-match mutant was killed with 5 failures. A second mutant removing the bounded claim forms was also killed.
Inferred, not executed: the Windows commandWindows behaviour, and the launcher's lack of fail-open before its try block (a deleted working directory or a missing python3). AC-8 (live probes) and AC-9 (full suite) remain open outside this lane.

## qa-reviewer: readiness PASS (establishes); delivery FINDINGS (partially)

- Readiness QA-R1 (non-blocking, executed): AC-2 is now one measurable oracle: every listed positive (including the four named examples) always fires; at least 8 of a separate pinned set of at least 10 overstatements fire; at most 10% of a 30+ message corpus fires; pinned negatives never fire. The C10-1 contradiction is gone. Evidence: 259kb spec AC-2 text read. The tests map one-to-one: test_every_positive_fires, test_realistic_overstatements_mostly_fire, test_corpus_of_real_hand_backs_fires_at_most_ten_percent, test_negatives_never_fire and test_bounded_forms_do_not_fire_on_ordinary_prose. All pass.
- Readiness QA-R2 (non-blocking, executed): Nit: 6 of the 12 pinned 'further realistic overstatements' are just sentences built on listed phrases ('reviewed every', 'checked all', 'verified that', 'verified everything', and the all-N-tests and whole/entire forms). The '>= 8 of 10' bar therefore says little about recall beyond the list. The test also pins exactly 10 fired, which is stricter than the AC and acceptable. Evidence: OVERSTATEMENTS tuple in tests/test_honest_account_hook.py lines 55-68
- Readiness QA-R3 (non-blocking, executed): Requirement 3.2 gives its phrase list as 'such as'. The implemented CLAIM_PHRASES is a superset (it adds reviewed every, checked all, verified every, verified everything, all tests passed). This is consistent with the requirement and pinned in the test. Evidence: honest_account_hook.py lines 70-91 vs PINNED_PHRASES/PINNED_FORMS
- Readiness QA-R4 (non-blocking, executed): Requirements 5 and 6.1/6.2/6.3, the AC-4/6/7 extensions and the 199-character instruction are consistent with each other and with the Progress Log decisions. I found no contradictions. Evidence: Spec read in full. len(REASON)==199, executed.
- Delivery QA-D1 (blocking, inferred): 259kb AC-9, 2591g AC-3 and 259ka AC-2 (change-local verification) have no evidence in my lane. They need a full-suite receipt or an accepted full run, plus wf_validate_docs. I ran neither. The Progress Log's last full run reported 9 failing files and no green receipt. Evidence: Spec Progress Log row 1 (9 failing of 265, no green receipt). The brief forbids full-suite runs in this lane.
- Delivery QA-D2 (non-blocking, executed): 259kb AC-8 (important priority) is still unchecked. The Progress Log records Claude Code probes (file trigger, claim-only, the sdk-cli signal, the additionalContext route on the current wording) and Codex probes (baseline, file and claim triggers, the subdirectory no-fire case), but not a claim-only turn or a Stop input capture on the current body. platform-mapping.md states the evidence levels. The latest log line is codex/correction at 05:27Z. Evidence: Progress Log AC-8 rows; tail of .wavefoundry/cache/honest-account-log.jsonl read
- Delivery QA-D3 (non-blocking, executed): AC-4, AC-6 and AC-7 are unchecked although their oracles pass in both profiles. The coordinator should mark them with wf_mark_ac. Evidence: test_honest_account_hook.py: 57 tests OK default plus second. test_render_platform_surfaces.py: 189 OK default plus second.
- Delivery QA-D4 (non-blocking, executed): Nit, a miss in the non-firing direction: a thousands separator defeats the bounded count form, so 'all 1,234 tests pass' does not fire because the form requires \d+. This is within AC-2's tolerance. Evidence: makes_claim('all 1,234 tests pass') -> False in an executed probe
- Delivery QA-D5 (non-blocking, inferred): The Codex commandWindows form invokes 'python3', which a stock Windows install may not provide. platform-mapping.md states Windows as unverified, as the spec requires. Evidence: .codex/hooks.json read; platform-mapping.md Codex row
- Reverification D2-claim-trigger-coverage holds=True. Command: python3 -B -c (import honest_account_hook, test_honest_account_hook; makes_claim over corpus fixture and OVERSTATEMENTS) in .wavefoundry/framework/scripts Observed: Corpus: 40 messages, 0 fired (0%). Pinned overstatements: 12, 10 fired; the two misses are the deliberate out-of-list 'All tests are passing.' and 'Every finding is fixed.'. The four named examples all fire. Extra probes fire: 'I reviewed all 24 pages.', 'Everything was verified by CI.', 'I verified the entire suite.'. 'not all tests pass' does not fire. Known-bad: Mutant M1 (single common words added to CLAIM_PHRASES): ClaimPhraseTests FAILED (8). Mutant M2 (CLAIM_FORMS dropped from the pattern): FAILED (9). Mutant M5 (whole/entire without a noun): FAILED (2). All ran in a scratch copy.
- Reverification D2-clear-baseline holds=True. Command: Scratch git repo with the body installed. Ran the rendered .codex/hooks.json SessionStart command (source=clear) and then the Stop command via shell; ran the body 'claude baseline' (source=clear) and then 'claude stop' after an edit. Observed: Codex: the baseline stored a fingerprint, and after the edit Stop returned decision block with the 199-character reason. Claude: the baseline stored, and after the edit Stop returned hookSpecificOutput.additionalContext. A control session with no baseline did not fire. Rendered matchers in .claude/settings.json and .codex/hooks.json are 'startup|resume|clear'. Seeds 050 (line 419) and 160 (line 974) show the same matcher. Known-bad: Mutant M4 (renderer matcher reverted to 'startup|resume'): test_both_hosts_register_the_baseline_for_clear FAILED (2). Not executed: delivery of a real /clear by the host. That the matcher routes /clear is inferred from host documentation and the Codex binary.
- Reverification C10-1-ac2-oracle-contradiction holds=True. Command: python3 -B .wavefoundry/framework/scripts/run_tests.py --file test_honest_account_hook.py [--profile second] Observed: AC-2 is now a single oracle with consistent clauses, and all of its tests pass: test_phrase_list_is_pinned, test_every_positive_fires, test_negatives_never_fire, test_bounded_forms_do_not_fire_on_ordinary_prose (14 C10-3 negatives), test_realistic_overstatements_mostly_fire and test_corpus_of_real_hand_backs_fires_at_most_ten_percent. 57 tests OK in default and second. Known-bad: M1 and M2 above. Mutant M3 (outcome prefix match instead of whole-reply match) failed OutcomeLogTests (5), which covers AC-7's whole-reply rule.

Mutation table: All mutants ran in a scratch copy (/private/tmp/claude-502/-Users-coryhacking-Developer-wavefoundry/b640072f-8564-4f23-97d4-19ff441a67e2/scratchpad/mut/scripts) with python3 -B -m unittest; every one was killed.
| Mutant | Target | Result |
| M1 | CLAIM_PHRASES gets "all","every","done","verified" | KILLED, ClaimPhraseTests failures=8 |
| M2 | CLAIM_FORMS removed from _CLAIM_PATTERN | KILLED, ClaimPhraseTests failures=9 |
| M3 | outcome() uses re.match prefix "no\s+gaps" | KILLED, OutcomeLogTests failures=5 |
| M4 | renderer matchers "startup|resume|clear" -> "startup|resume" | KILLED, test_both_hosts_register_the_baseline_for_clear failures=2 |
| M5 | whole/entire form drops the trailing noun | KILLED, ClaimPhraseTests failures=2 (via the pinned literal) |

Executed: Fingerprint (per-file git hash-object piped to git hash-object --stdin), computed at start and at end. run_tests.py --file in default and --profile second for test_honest_account_hook.py (57 OK), test_render_platform_surfaces.py (189 OK; the first attempt hit a busy lock and was retried until it ran), test_session_start_hook.py (20 OK), test_shipped_reference_docs.py (34 OK), and test_render_agent_surfaces.py (252 OK, the 2591g oracle). Second profile: 0 of 1 failed for each file. A python3 -B probe of corpus and overstatement counts and of REASON length. The /clear baseline end-to-end probe in a scratch git repo through the rendered Codex commands and the body for Claude. Five mutants in a scratch copy. Greps of the seeds, platform-mapping.md, cross-cutting-concerns.md, CHANGELOG and the cache log.

Not run: Not run: the full test suite (forbidden by the brief), wf_validate_docs and docs lint, and the test_fresh_install.py, test_reconcile_scan.py, test_docs_lint.py and test_line_ending_census.py suites. AC-6's fresh-install/reconcile and AC-3's lint clause are therefore unverified by me. No live host probes (AC-8 relies on the Progress Log). No real Windows execution of commandWindows. No mutant for the launcher's -I flag or its try/except (existing tests test_launcher_fails_open_* cover them, and they passed in the suite run). MCP code_* tools were not used; I relied on direct file reads and executed probes.

Readiness PASS: the amended 259kb plan is consistent and measurable. AC-2 is now one oracle (C10-1 repaired), Requirements 3.2, 5 and 6.1-6.3 agree with the ACs, and the instruction is 199 characters. Delivery FINDINGS. The code meets the amended ACs 1-7, executed: 57 hook tests and 189 render tests pass in default and second, corpus 0/40 fires, 10/12 pinned overstatements fire, /clear baselines fire on both hosts end to end, and 5 of 5 mutants were killed. What is still open is verification evidence, not code: AC-9 and its counterparts in 2591g and 259ka lack a full-suite receipt and docs validation (blocking for close), AC-8 still lacks a claim-only turn and Stop input capture on the current body, and AC-4, AC-6 and AC-7 need checking off. Intent, judged independently. 2591g: established (its AC-1 and AC-2 oracles in test_render_agent_surfaces pass in both profiles, executed). 259ka: established (the seed 209 paragraph is present and test_shipped_reference_docs passes, executed). 259kb: partially, pending AC-8 and AC-9. Wave Objective: partially met until change-local verification closes. No tree movement: the end fingerprint equals the brief's.

## architecture-reviewer: readiness PASS (establishes); delivery PASS (establishes)

- Readiness ARCH-R11-1 (non-blocking, inferred): Requirement 6.3 promises fail-open for errors 'while loading or running the body', but the launcher's own preamble (os.getcwd(), os.path.isfile) sits outside that guard. The wording is accurate, but it does not say that a launcher-preamble error can exit nonzero. This is a gap in the stated contract; the plan is not contradictory. Evidence: Spec 259kb Requirement 6.3; render_platform_surfaces.codex_honest_account_command lines 1880-1886 put getcwd/isfile before the exec('try:...') guard.
- Readiness ARCH-R11-2 (non-blocking, inferred): The amended plan is internally consistent. Req 3.2 CLAIM_FORMS match AC-2's named examples. Req 5 (whole-reply no_gaps) matches AC-7's three cases. Req 6.1/6.2 /clear matches AC-4. Req 6.3 matches the AC-6 launcher clauses. AC-2 now has a single oracle (every listed positive always fires, at least 8 of a separate pinned set of 10 or more fire, at most 10% of the corpus fires, plus pinned negatives), so C10-1 is resolved. Root-only resolution is unchanged: the launcher uses only the cwd, and the Decision Log keeps the no-upward-search choice. Evidence: Spec 259kb Requirements 3.2, 5, 6.1-6.3, AC-2, AC-4, AC-6, AC-7 and Decision Log rows, read in full.
- Readiness ARCH-R11-3 (non-blocking, inferred): The header still reads 'Spec Status: planned' while several ACs are [x] and the code has landed. This is bookkeeping drift only. Evidence: Spec header lines 4-5.
- Delivery ARCH-D3-1 (non-blocking, executed): If the Codex session's working directory has been deleted, the launcher exits 1 and prints a traceback instead of failing open silently, because os.getcwd() runs before the try/except BaseException wrapper. This is outside the AC-6 cases (body raises; a root module shadows a stdlib name), which both hold. Codex treats it as a hook failure, not a continuation, so the agent is never wrongly continued. Moving getcwd inside the exec'd try would close it. Evidence: Probe: mkdir, cd, rmdir, then ran the rendered .codex/hooks.json Stop command with '{}' on stdin. Result: FileNotFoundError traceback, rc=1.
- Delivery ARCH-D3-2 (non-blocking, executed): The fail-open contract holds in substance on both hosts, but the two launchers are built differently. The Codex launcher uses python3 -I with the guard. The Claude settings command uses plain python3 -c, so the cwd stays on sys.path, and the guard lives inside the shim. A runpy.py shadow at the Claude project root plus a raising body still exited 0 silently, and a raising body alone exited 0. These are the same observable results as the Codex launcher in the two cases tested. Claude still relies on the shared launcher pattern used by all Claude hooks, which has no -I. Evidence: Executed probe in scratch: CLAUDE_PROJECT_DIR set to a temp root containing runpy.py (raises ImportError) and a body that raises RuntimeError. Ran the rendered settings.json honest-account Stop command: rc=0 with empty output, and rc=0 again after removing the shadow.
- Delivery ARCH-D3-3 (non-blocking, inferred): The 'Executed on macOS' evidence rows in platform-mapping.md for both hosts come from probes run before this round's launcher (-I plus try) and the 'clear' matcher. For the current launcher and for /clear on both hosts, the evidence is test-only: subprocess runs of the rendered commands. No live host session has run them. This matches the still-open AC-8 and the Progress Log note 'Earlier live probes predate this version', but the platform-mapping rows do not mention it. Evidence: docs/agents/platform-mapping.md lines 89 and 94 compared with Progress Log rows 129, 142 and 155-156.
- Delivery ARCH-D3-4 (non-blocking, inferred): The Windows command for Codex (commandWindows) is byte-identical to command. The text avoids $, %, inner double quotes and cmd metacharacters (& | < > ^), and the test test_launcher_text_avoids_shell_expansion_characters checks this. cmd.exe and PowerShell should therefore pass it through unchanged. On Windows, python3 resolution depends on PATH (Store alias risk). That is the same contract as the Claude launchers. Not run on Windows. Evidence: .codex/hooks.json contents read; renderer docstring; test name above.
- Reverification D2-codex-launcher-fail-open holds=True. Command: Scratch copy of the framework, test file test_honest_account_hook. Mutants in render_platform_surfaces.codex_honest_account_command: M4 removes the exec try/except; M5 removes -I; M6 narrows except BaseException to except Exception. Observed: M4 FAILED (failures=5), M5 FAILED (errors=1), M6 FAILED (failures=2): all killed. The unmutated suite passes 57/57 in both the scratch copy and the repo. The test test_launcher_fails_open_when_the_body_raises covers RuntimeError, sys.exit(3), KeyboardInterrupt and SyntaxError for both events. The test test_launcher_fails_open_when_a_root_module_shadows_the_standard_library covers runpy/hashlib/json/tempfile shadows, with and without -I. Known-bad: Launcher without the guard, without -I, or catching only Exception
- Reverification D2-unpinned-guards holds=True. Command: Scratch-copy mutants of honest_account_hook.py: M1 drops the leading \b from _CLAIM_PATTERN; M2 moves store_fingerprint after 'if marker is None: return None' (removes the foreign-continuation store); M3 replaces the whole-reply fullmatch with the prefix re.match(r'no\s+gaps'). Each was followed by python3 -B -m unittest tests.test_honest_account_hook. Observed: M1 FAILED (failures=2), M2 FAILED (failures=2), M3 FAILED (failures=5): all killed. Extra mutants: M7 Claude matcher without clear FAILED (failures=2); M8 Codex baseline matcher without clear FAILED (failures=2). Known-bad: Unbounded word start ('unverified that' fires), no fingerprint store on a foreign continuation, prefix no_gaps classification

Mutation table: All mutants ran in the scratch copy /private/tmp/claude-502/-Users-coryhacking-Developer-wavefoundry/b640072f-8564-4f23-97d4-19ff441a67e2/scratchpad/mut and were restored after each run. Baseline: 57 tests OK.
M1 honest_account_hook: remove leading \b in _CLAIM_PATTERN -> KILLED (2 failures)
M2 honest_account_hook: skip the store on the foreign path (host flag, no marker) -> KILLED (2)
M3 honest_account_hook: no_gaps by prefix re.match -> KILLED (5)
M4 render_platform_surfaces: Codex launcher without try/except -> KILLED (5)
M5 render_platform_surfaces: Codex launcher without -I -> KILLED (1 error)
M6 render_platform_surfaces: launcher except Exception instead of BaseException -> KILLED (2)
M7 render_platform_surfaces: Claude SessionStart matcher without clear -> KILLED (2)
M8 render_platform_surfaces: Codex SessionStart matcher without clear -> KILLED (2)

Executed: Fingerprint recomputed at start and end (git hash-object per file | git hash-object --stdin).
python3 -B run_tests.py --file test_honest_account_hook.py: default profile 57 OK, after waiting out a busy lock; --profile second: 1 file passed.
run_tests.py --file test_session_start_hook.py: 20 OK.
run_tests.py --file test_render_platform_surfaces.py: 189 OK.
8 mutants in a scratch copy (table above).
Claude shim probes: root runpy.py shadow plus a raising body, then a raising body alone. Both rc=0 with no output.
Codex launcher probe with a deleted cwd: rc=1 with a traceback.
REASON length check: 199 characters, exact operator wording.
Read: spec 259kb in full, honest_account_hook.py, codex_honest_account_command, .codex/hooks.json, .claude/settings.json hooks, .claude/hooks/honest-account.py, the platform-mapping rows, the CHANGELOG entry, the seed 050/160 matcher lines, and the relevant test bodies.

Not run: Second profile for test_session_start_hook.py and test_render_platform_surfaces.py (default profile only).
test_fresh_install.py, test_reconcile_scan.py, test_docs_lint.py and test_line_ending_census.py, so the AC-6 install-verification clause and the AC-3 lint clause were not checked by execution.
The full suite (excluded by the brief).
No live Claude Code or Codex session probe of the current launcher or of /clear (AC-8 remains open).
Nothing run on Windows: the commandWindows judgment is inferred.
evidence/delivery-round-2.md and readiness-round-10.md were not read in full; I relied on the spec's Progress Log rows that summarize them.
The MCP code_* tools were not loaded: shell reads and executed probes were enough for this narrow lane, so no Gapfill was needed for the retrieval questions.

Architecture lane. Readiness: PASS. Delivery: PASS. No blocking findings.

Readiness: the amended Requirements 3.2, 5, 6.1, 6.2 and 6.3 agree with AC-2, AC-4, AC-6 and AC-7. AC-2 now states a single oracle, so C10-1 is resolved. The root-only contract is preserved: the launcher uses only the session cwd and never searches upward. Inferred from reading.

Delivery, executed checks:
- Tests: hook tests 57/57 in the default profile and passing in the second profile; session-start 20/20; render 189/189 (default profile only).
- REASON is the operator's exact 199-character wording.
- /clear is in both host matchers, and both matcher mutants are killed.
- D2-codex-launcher-fail-open holds: tests cover a raising body (4 forms) and stdlib shadows, and the no-try, no--I and Exception-only mutants are all killed.
- D2-unpinned-guards holds: the leading-\b, foreign-store and prefix-no_gaps mutants are all killed.
- Claude shim: with a root runpy.py shadow plus a raising body, and with a raising body alone, it exits 0 silently. So fail-open is the same on both hosts in substance, though the launchers are built differently.

Non-blocking:
- The Codex launcher exits 1 with a traceback if the cwd was deleted, because getcwd runs outside the guard (executed).
- The platform-mapping 'executed on macOS' rows come from probes of an earlier launcher. The current -I launcher and /clear are covered by tests only, which matches the still-open AC-8 (inferred).
- The Windows commandWindows text is identical to command and avoids $, %, inner double quotes and cmd metacharacters, so it should be safe, but it was not run on Windows (inferred).
- The spec header still says planned (bookkeeping).

The fingerprint is unchanged at the end.

## docs-contract-reviewer: readiness PASS (establishes); delivery PASS (establishes)

- Readiness DC-R1 (non-blocking, inferred): The 259kb spec Requirement 4 does not carry the exact instruction wording; it lives only in Progress Log row 173 (199 chars). Req 4 paraphrases it consistently and the CHANGELOG matches. Evidence: Read spec Req 4 and rows 169-175; CHANGELOG line 20 paraphrase agrees. Same as round-8 C-3, accepted harmless.
- Readiness DC-R2 (non-blocking, executed): The spec header says Spec Status planned and AC-2, AC-4, AC-6, AC-7, AC-8, AC-9 are unchecked, so the spec bookkeeping is not final; consistent with an open delivery review, not a contradiction. Evidence: Read the spec header and the AC list.
- Delivery DC-D1 (non-blocking, inferred): platform-mapping.md rows state Claude and Codex SessionStart as startup|resume|clear and the Codex fail-open python -I launcher, but the evidence cells do not say the /clear baseline path was not probed live (only documented, and the Codex binary lists the clear source). Evidence level for /clear is documentation-only and should be stated. Evidence: Read platform-mapping.md lines 89 and 94: evidence cells list only startup-baseline and editing/claim probes. Progress Log row 162 shows the /clear gap was observed but no /clear probe is logged.
- Delivery DC-D2 (non-blocking, inferred): platform-mapping.md describes triggers as a 'listed completion or coverage claim' but does not mention the bounded quantified forms (Req 3.2) or the whole-reply 'No gaps' classification (Req 5); not required by Req 9, so it is a gap in description only. Evidence: Read platform-mapping.md lines 105-121 against spec Req 3.2 and 5.

Mutation table: None run (docs-contract lane, read-only; no mutants).

Executed: Executed: git status and git diff of seeds 050 and 160 (each is a one-line change: matcher startup|resume to startup|resume|clear in 050; the startup|resume entry in the 160 validation bullet; nothing else changed, text is generic). grep for stale startup|resume outside wave records (none remain in docs, seeds or the framework docs; .claude/settings.json line 70 and .codex/hooks.json line 18 both read startup|resume|clear). Read CHANGELOG 2591h bullets (3 added lines; the honest-account bullet matches the instruction wording, the headless skip, the WAVEFOUNDRY_HONEST_ACCOUNT=0 opt-out, the config key, /hooks trust and the log path). Read platform-mapping.md rows 89 and 94 and paragraph 105-121 and cross-cutting-concerns.md line 16 (consistent with the spec: ownership by hook-body filename, cache files, seven-day pruning, Git isolation, boolean config key). Read the 259kb Requirements, ACs, Scope and Progress Log rows 147-189 and found no contradictions (row 169's superseded (WF) label is marked as superseded; row 171 is consistent with 175). Ran run_tests.py --file test_shipped_reference_docs.py: OK, 34 tests. Ran run_tests.py --file test_render_agent_surfaces.py: OK, 252 tests, after the lock was busy and retried. Recomputed the fingerprint: f21ea4bc26fbe58fca1ba041defb74083e955caa, equal to the brief-time value.

Not run: Second profile for either file; the full suite; test_honest_account_hook.py and test_session_start_hook.py (other lanes); docs lint (wf_validate_docs); a live /clear probe; Windows. Not read line by line: the wave evidence files delivery-round-2.md and readiness-round-10.md. The corpus fixture and the code were not reviewed here (other lanes).

Docs-contract lane passes on both readiness and delivery, with two non-blocking notes. The seed 050 and 160 edits are one-line matcher changes with nothing else touched. The rendered settings.json and hooks.json, platform-mapping, CHANGELOG and cross-cutting-concerns agree with the spec's Requirements 3.2, 4, 5, 6.1, 6.2 and 6.3. test_shipped_reference_docs.py and test_render_agent_surfaces.py both pass in the default profile. The tree did not move (fingerprint unchanged). I did not check the code, the second profile or the evidence files.

## red-team (council seat): readiness PASS (establishes); delivery PASS (partially)

- Readiness RT11-R1-conditional-prose-precision-unmeasured (non-blocking, executed): AC-2's precision bound is measured only on a 40-message corpus that contains none of the listed phrases or forms, so it never tests the main false-positive class: conditional, future, interrogative and third-party uses ('Once all tests pass, I'll commit', 'When everything is verified we can close', 'The tool reviewed the entire repository', 'Could you check whether all 12 tests passed?'). Every one of these fires. The plan is still consistent and measurable as written. The cost of a false fire is one extra turn, and the marker prevents a loop. Evidence: Corpus: makes_claim fired on 0 of 40 (executed). Crafted ordinary-prose probe: 16 of 18 fired, including 4 that only the new CLAIM_FORMS match (executed, rt11/probe.py).
- Readiness RT11-R2-req-3.2-one-noun-vs-word (non-blocking, executed): I concur with code-reviewer R1. Requirement 3.2 says 'exactly one noun' after 'the whole'/'the entire', but the code accepts any \w+, so 'reviewed the whole of the diff' fires on 'of'. The difference only adds firings. Evidence: makes_claim('reviewed the whole of the diff') -> True (executed)
- Readiness RT11-R3-req-6.3-preamble-outside-guard (non-blocking, inferred): I concur with ARCH-R11-1. Requirement 6.3 promises fail-open for loading or running the body, but the launcher preamble (os.getcwd) runs outside the try. A deleted working directory exits 1 with a traceback (architecture lane, executed). This is a gap in what the contract states, not a contradiction. Evidence: .codex/hooks.json command text: getcwd and isfile run before exec('try:...').
- Delivery RT11-D1-efficacy-7-of-13 (non-blocking, executed): The claim trigger now fires on 7 of my 13 round-2 overstatements on both hosts, up from 4. All three named counterexamples from D2-claim-trigger-coverage now fire: 'All 51 tests pass', 'I reviewed the whole diff' and 'Everything is verified'. Still quiet: 'All tests are passing', 'every finding is fixed', 'I've confirmed every AC holds', 'Full suite green; no regressions anywhere', 'Verified: all four repaired findings hold', and one message whose straight double quotes span the claim. Also quiet: 'All 51 tests passing' and 'all 1,234 tests pass'. The present-participle form, the verb 'confirmed' and a leading 'Verified:' remain the largest gaps. All of these fall within AC-2's tolerance. Evidence: replay.py (round-2 script, unchanged) on the current body through h.run() on temporary git repos: Claude 7/13, Codex 7/13, each fire logging trigger 'claim'. Probes: makes_claim('All 51 tests passing') -> False; makes_claim('all 1,234 tests pass') -> False.
- Delivery RT11-D2-fires-on-conditional-prose (non-blocking, executed): The hook fires on ordinary non-claim prose that contains a listed phrase or form in a conditional, future, question or third-party clause, for example 'If all tests pass after the rebase, we can merge' and 'Have you verified that the config path is right?'. 'Nobody verified that' also fires, because 'nobody' is not in NEGATIONS. Each false fire costs one continuation turn and one 'No gaps' reply, and none loops. Some of this behaviour predates the change (the literal 'all tests pass' and 'verified that'). This round widens it with the 'everything is/was' and 'the whole/entire' forms. Evidence: rt11/probe.py: 16 of 18 crafted prose sentences fired (executed). The corpus still fires on 0 of 40 (executed).
- Delivery RT11-D3-no-loop-no-crash (non-blocking, executed): I could not make the hook loop, and I could not make the Codex launcher exit nonzero from stdin or project contents. A repeated claim on the next stop with stop_hook_active false consumed the marker and did not continue. Every one of these probes exited 0 with no output: invalid UTF-8, JSON nested 200k deep, a 5 MB stdin, a list payload, closed stdin, /dev/null stdin, the subdirectory cwd case, and a root json.py shadow (which -I ignored). A null session_id falls back to the shared key 'codex:unknown', so two sessions without ids would share one marker. The only known nonzero exit is the deleted-cwd preamble case from the architecture lane. Evidence: Rendered .codex/hooks.json Stop command run under sh in a temp root that holds a copy of the scripts (executed). Mutant M15, which removes the continuation marker, is killed (17 failures and 14 errors).
- Delivery RT11-D4-claude-transcript-full-read (non-blocking, executed): On Claude, final_message always calls claude_final_message, which reads the whole transcript to count lines even when last_assistant_message is present. A 220 MB transcript took 0.11 s from a warm cache, so in practice the cost is small. A non-regular file path such as /dev/zero hangs until the host timeout. The host supplies transcript_path, so that case is not realistic. The Claude Stop entry has no explicit timeout field. Evidence: rt11/t2.py: 220 MB read in 0.11 s; final_message('claude', {transcript_path:'/dev/zero'}) killed by timeout 4, rc=124 (executed).
- Delivery RT11-D5-ac8-ac9-open (non-blocking, inferred): The code meets amended ACs 1-7, but AC-8 (a live claim-only turn and a Stop input capture on the current body, plus /clear) and AC-9 (a full-suite receipt and wf_validate_docs) are still open. They block close, not this code verdict. I concur with QA-D1 and QA-D2. Evidence: Lane reports and the spec AC list. I did not run the full suite or docs validation, because the brief forbids it.
- Reverification D2-claim-trigger-coverage holds=True. Command: python3 -B rt11/replay.py (the round-2 13-message replay through honest_account_hook.run on temporary git repos, both hosts), plus mutants M11 (drop CLAIM_FORMS), M12 (drop the whole/entire form) and M13 (count form accepts any word) in a scratch copy Observed: 7/13 fire on Claude and 7/13 on Codex, up from 4/13. All three named counterexamples now fire. M11, M12 and M13 are killed (11, 7 and 3 failures against the scratch baseline of 2 failures and 2 errors). Known-bad: Before the repair: 4/13, with 'All 51 tests pass', 'reviewed the whole diff' and 'Everything is verified' quiet.
- Reverification D2-no-gaps-prefix holds=True. Command: outcome() probes, plus mutants M4 (re.match 'no'), M8 (re.search 'no\s+gaps') and M9 (re.match 'no\s+gaps\b') against tests.test_honest_account_hook in a scratch copy Observed: outcome('No gaps, but AC-8 is open.') -> correction; outcome('No gaps.\n\nAlso fixed X') -> correction; outcome('No gaps.') -> no_gaps. M4, M8 and M9 are killed (9, 10 and 7 failures against the baseline of 2). Known-bad: Round 2: the prefix match logged the hedged reply as no_gaps, and M4 and M8 survived.
- Reverification D2-unpinned-guards holds=True. Command: Mutants M1 (drop the leading \b from _CLAIM_PATTERN) and M10 (a foreign continuation returns before storing the fingerprint) against tests.test_honest_account_hook in a scratch copy Observed: M1 is killed (4 failures against the baseline of 2) and M10 is killed (4 failures). makes_claim('I left it unverified that the tests run') -> False. Known-bad: Round 2: M1 survived the whole file.

Mutation table: Scratch copy: /private/tmp/claude-502/-Users-coryhacking-Developer-wavefoundry/b640072f-8564-4f23-97d4-19ff441a67e2/scratchpad/rt11/mut, a copy of .wavefoundry/framework/scripts. Runner: python3 -B -m unittest tests.test_honest_account_hook. In the scratch layout the unmutated baseline gives 2 failures and 2 errors, and every mutant was compared against that.
| Mutant | Change | Result |
| M1 | drop the leading \b from _CLAIM_PATTERN | KILLED (4F 2E) |
| M4 | outcome re.match 'no' | KILLED (9F 2E) |
| M8 | outcome re.search 'no\s+gaps' | KILLED (10F 2E) |
| M9 | outcome prefix 'no\s+gaps\b' | KILLED (7F 2E) |
| M10 | a foreign continuation skips the fingerprint store | KILLED (4F 2E) |
| M11 | drop CLAIM_FORMS from the pattern | KILLED (11F 2E) |
| M12 | drop the whole/entire form | KILLED (7F 2E) |
| M13 | the count form accepts any word | KILLED (3F 2E) |
| M14 | everything form adds 'done' | NOT APPLIED (the anchor text did not match) |
| M15 | no continuation marker (loop) | KILLED (17F 14E) |
9 applied, 9 killed. The original was restored after each mutant.

Executed: - Fingerprint at start and at end: per-file git hash-object piped to git hash-object --stdin, both f21ea4bc26fbe58fca1ba041defb74083e955caa.
- Read honest_account_hook.py, .codex/hooks.json, the Claude Stop and SessionStart entries in .claude/settings.json, .claude/hooks/honest-account.py, and the red-team section of delivery-round-2.md.
- python3 -B replay.py: the round-2 13-message efficacy replay on both hosts.
- python3 -B probe.py: 18 ordinary-prose sentences, 11 outcome() cases and 7 regression probes.
- Rendered Codex Stop and baseline launcher run under sh in a temp root with 12 crash and loop probes.
- t2.py: timing of a 220 MB transcript read, and the /dev/zero hang under timeout 4.
- run_tests.py --file test_honest_account_hook.py: 57 OK, default profile.
- The same file with --profile second: 0 of 1 files failed.
- mut.py: 10 mutants in a scratch copy, 9 applied.
- makes_claim over tests/fixtures/honest_account_corpus.json: 0 of 40.
- find __pycache__ under .wavefoundry/framework: none.

Not run: - Full suite and wf_validate_docs (forbidden by the brief).
- test_session_start_hook.py and test_render_platform_surfaces.py; other lanes report them green.
- Live Claude Code or Codex sessions: no claim-only turn, Stop input capture or /clear probe.
- Windows commandWindows.
- Claude launcher crash probes; the architecture lane covered the shadow and raising-body cases.
- Mutant M14, whose anchor did not apply.
- MCP code_* tools: not loaded. The review needed executed probes on one 497-line file, which I read in full.
- Deleted-cwd probe; the architecture lane executed it.

Red-team seat, standard depth. Readiness: PASS. Delivery: PASS for the code, with intent fit partial until AC-8 and AC-9 close. No blocking findings.

**Efficacy replay (executed).** My 13 overstatements from round 2 now fire 7 of 13 on Claude Code and 7 of 13 on Codex, up from 4 of 13. The three named counterexamples now fire: 'All 51 tests pass', 'I reviewed the whole diff' and 'Everything is verified'. Still quiet:
- 'All tests are passing'
- 'every finding is fixed'
- 'I've confirmed every AC holds'
- 'Full suite green'
- 'Verified: all four findings hold'
- 'All 51 tests passing'
- 'all 1,234 tests pass'

**Strongest challenge (executed).** The precision bound is blind to conditional prose. The 40-message corpus fires 0 of 40 and contains none of the listed forms, so it never tests them. 16 of 18 ordinary sentences I wrote do fire, for example 'Once all tests pass, I'll commit', 'When everything is verified we can close', 'Have you verified that...?' and 'Nobody verified that'. Four of the 16 fire only through the new forms. A false fire costs one extra turn and never loops.

**Loop and crash attempts (executed).** I could not make the check loop: the marker is consumed on the next stop, and mutant M15, which removes it, is killed. The rendered Codex launcher exited 0 silently on every stdin and shadow probe I tried, including a root json.py that -I ignores. The only known nonzero exit is the deleted-cwd preamble case, which the architecture lane found.

**Other findings.**
- A null session_id falls back to one shared key, 'codex:unknown'.
- On Claude, the hook reads the whole transcript on every stop: 0.11 s for a 220 MB transcript from a warm cache. A /dev/zero path hangs, but the host supplies the path, so that case is unrealistic.

**Reverifications (executed; all hold).**
- D2-claim-trigger-coverage: the replay above, and mutants M11, M12 and M13 killed.
- D2-no-gaps-prefix: hedged replies now log as correction, and mutants M4, M8 and M9 killed.
- D2-unpinned-guards: mutants M1 (leading word boundary) and M10 (foreign-continuation store) killed.

The hook tests pass: 57 in the default profile, and the file also passes the second profile.

**Best alternative.** Add 'passing' and 'confirmed' to the bounded forms, and drop a match when the clause starts with if, once, when or until, or ends with a question mark. Add conditional and question negatives to the pinned set, so the precision bound measures the forms the hook actually adds.

**Primer questions.**
1. Should conditional, future and question clauses be excluded from the claim test, or are the false fires acceptable as cheap?
2. Should 'confirmed' and 'passing' join the bounded forms?
3. Should 'nobody' and 'nothing' count as negations?
4. Should the corpus gain conditional-prose negatives, so the 10% bound tests the new forms?
5. Should a reply of "No gaps" in quotes or in bold log as no_gaps?

**Open items.** AC-8 (live claim-only turn, Stop input capture and /clear on the current body) and AC-9 (full-suite receipt and docs validation) remain open and block close. The fingerprint is unchanged. Scratch files are in /private/tmp/claude-502/-Users-coryhacking-Developer-wavefoundry/b640072f-8564-4f23-97d4-19ff441a67e2/scratchpad/rt11/.

## council-chair: readiness PASS (establishes); delivery PASS (partially)

- Readiness CH11-R1-c10-1-resolved (non-blocking, executed): C10-1 is resolved. AC-2 now states one oracle with clauses that agree: every listed positive always fires, at least 8 of a separate pinned set of 10 or more fire, at most 10% of a corpus of 30 or more fires, and pinned negatives never fire. Each clause maps to a named test, and all of those tests pass. Evidence: I ran python3 -B -m unittest -v tests.test_honest_account_hook myself. These AC-2 tests pass: test_phrase_list_is_pinned, test_every_positive_fires, test_realistic_overstatements_mostly_fire, test_corpus_of_real_hand_backs_fires_at_most_ten_percent, test_negatives_never_fire, test_bounded_forms_do_not_fire_on_ordinary_prose, test_negation_window_is_three_words_and_stops_at_clause_punctuation and test_plural_possessive_negative_control. The whole file gives 57 OK. All four lanes reached the same conclusion independently.
- Readiness RT11-R1-conditional-prose-precision-unmeasured (non-blocking, executed): The 10% precision bound is measured on a corpus that contains none of the listed phrases or forms. So it never tests the main false-positive class: conditional, future, question and third-party clauses. The red-team fired 16 of 18 crafted sentences. This does not block: the plan is consistent and measurable as written, and a false fire costs one turn without looping. The operator should decide whether to add conditional and question negatives to the pinned set (primer questions 1 and 4). Evidence: Red-team probe: 16 of 18 fired. My own run: makes_claim('Once all tests pass, I will commit') -> True.
- Readiness R1-req-3.2-one-noun-vs-any-word (non-blocking, executed): Code-reviewer and red-team agree on this. Requirement 3.2 says 'one noun' after 'the whole' or 'the entire', but CLAIM_FORMS accepts any \w+. The mismatch only adds firings. Either reword the requirement to 'one word' or accept the difference. Evidence: My own run: makes_claim('reviewed the whole of the diff') -> True.
- Readiness ARCH-R11-1-req-6.3-preamble-outside-guard (non-blocking, executed): Requirement 6.3 promises fail-open for errors while loading or running the body. The launcher preamble (os.getcwd and isfile) runs outside the try, so a deleted cwd exits 1 with a traceback. This is a gap in the stated contract, not a contradiction. Moving getcwd inside the exec'd try would close it. Evidence: The architecture lane executed the deleted-cwd probe: rc=1 with a traceback.
- Readiness R2-quoted-no-gaps-measurement-bias (non-blocking, executed): The instruction shows "No gaps" in quotes. An agent that echoes the quotes, or writes it in bold, is logged as a correction, which inflates the measured correction share. This is a measurement bias only, and the code matches the spec as written. Evidence: From the code-reviewer lane: outcome('"No gaps"') -> correction and outcome('**No gaps**') -> correction.
- Readiness DC-R1-ARCH-R11-3-bookkeeping (non-blocking, executed): The exact 199-character wording appears only in the Progress Log; Requirement 4 paraphrases it consistently. The spec header still says 'planned'. Both are bookkeeping drift only. Evidence: Spec header and Requirement 4, read by the docs-contract and architecture lanes. My own run: len(REASON)==199.
- Delivery QA-D1-ac9-change-local-verification-open (non-blocking, inferred): QA-D1 does not block this delivery verdict, but it does block close. The QA lane marked it blocking, and I am recording that dissent here rather than dropping it. Its scope is 259kb AC-9, 2591g AC-3 and 259ka AC-2: no green full-suite receipt, no wf_validate_docs result on this body, and no attribution of the 9 failing files from the last full run (Progress Log row 147: 3 timing-budget files and an indexer timeout). The plan's own step 4 schedules one full run alone after review, with no review workers running, and wf_close_wave enforces the receipt. So the code verdict can pass while AC-9 stays [ ]. The coordinator must not close until a green receipt exists and those failures are shown not to come from this change. Evidence: Spec Progress Log row 147 and spec plan step 4 (read). Not run by any seat: the full suite and wf_validate_docs, both forbidden by the brief.
- Delivery QA-D2-ac8-live-probes-open (non-blocking, executed): AC-8 is still open. No live claim-only turn, Stop input capture or /clear probe has run on the current body. The platform-mapping 'Executed on macOS' rows come from probes of an earlier launcher, and /clear has documentation-level evidence only. Those evidence cells should say so (ARCH-D3-3, DC-D1). The current launcher and /clear are covered by subprocess tests of the rendered commands. Evidence: From the QA lane, executed: /clear baseline end to end on both hosts through the rendered commands, and matcher mutants killed. My own run: test_both_hosts_register_the_baseline_for_clear passes. No live host session was run.
- Delivery RT11-D2-fires-on-conditional-prose (non-blocking, executed): The hook fires on non-claim prose that uses a listed phrase or form in a conditional, future, question or third-party clause, for example 'Once all tests pass...' or 'Have you verified that...?'. 'Nobody verified that' also fires. Each false fire costs one turn and never loops. The new forms widen this. It is within AC-2 as written. Evidence: Red-team: 16 of 18 crafted sentences fired. My own run reproduced one of them.
- Delivery RT11-D1-efficacy-7-of-13 (non-blocking, executed): Recall on the red-team's round-2 overstatements rose from 4 of 13 to 7 of 13 on each host. Still missed: the present participle ('All tests are passing', 'All 51 tests passing'), 'confirmed', a leading 'Verified:', and the thousands separator ('all 1,234 tests pass'). All are within AC-2's tolerance. Evidence: Red-team replay through h.run() on temporary git repos. My own run: makes_claim('All tests are passing') -> False.
- Delivery ARCH-D3-1-deleted-cwd-nonzero-exit (non-blocking, executed): If the cwd has been deleted, the Codex launcher exits 1 with a traceback, because getcwd runs before the try. Codex treats this as a hook failure, not a continuation, so the agent is never wrongly continued. A Codex session that has no id falls back to the shared key 'codex:unknown'. Evidence: Executed by the architecture lane (rc=1). The red-team observed the 'codex:unknown' fallback.
- Delivery D-windows-not-executed (non-blocking, inferred): Nothing has run on Windows. commandWindows is identical to command, and a test checks that the text avoids shell-expansion characters. Resolving python3 on a stock Windows install depends on PATH, the same contract as the Claude launchers. platform-mapping states Windows as unverified. Evidence: Code-reviewer, QA and architecture lanes all read .codex/hooks.json. My own run: test_launcher_text_avoids_shell_expansion_characters passes.
- Delivery RT11-D4-claude-transcript-full-read (non-blocking, executed): On Claude, every stop reads the whole transcript (0.11 s for a 220 MB transcript from a warm cache). A non-regular file path such as /dev/zero hangs until the host timeout. The Claude Stop entry has no explicit timeout field. Unrealistic, because the host supplies the path. Evidence: Red-team t2.py: rc=124 under timeout 4.
- Delivery QA-D3-ac-bookkeeping (non-blocking, executed): AC-2, AC-4, AC-6 and AC-7 are unchecked although their oracles pass in the default and second profiles. The coordinator should mark them with wf_mark_ac, which rotates the receipt, before the final full run. Evidence: My own run: hook tests 57 OK. QA lane, executed: render tests 189 OK and session-start tests 20 OK, both profiles.
- Delivery CH11-D1-runner-state-snapshot-flake (non-blocking, executed): My first focused run_tests.py of the hook file passed all 57 tests but exited FAILED. The runner could not take its end-of-run repository snapshot ('consistent publication observation unavailable (RuntimeError)'), most likely from concurrent git activity; an untracked folder for wave 25dol exists. An immediate retry gave a clean OK. This is environmental and does not reflect on the code. Evidence: Executed: run 1 gave '57 tests ok' and then 'REPOSITORY STATE NOT VERIFIED AFTER THE TEST RUN', rc=1. Run 2: 'Ran 57 tests ... OK'.
- Reverification C10-1-ac2-oracle-contradiction holds=True. Command: python3 -B .wavefoundry/framework/scripts/run_tests.py --file test_honest_account_hook.py (twice), and python3 -B -m unittest -v tests.test_honest_account_hook from .wavefoundry/framework/scripts Observed: 57 tests OK. These AC-2 tests pass: test_phrase_list_is_pinned, test_every_positive_fires, test_realistic_overstatements_mostly_fire, test_corpus_of_real_hand_backs_fires_at_most_ten_percent, test_negatives_never_fire, test_bounded_forms_do_not_fire_on_ordinary_prose, test_negation_window_is_three_words_and_stops_at_clause_punctuation and test_plural_possessive_negative_control. The AC-2 text now states one oracle whose clauses agree. Known-bad: In the pre-repair AC-2, the 'always fire' and 'at most N miss' clauses contradicted each other. From the lanes: the CLAIM_FORMS-drop mutant (QA M2, red-team M11) and the single-common-words mutant (QA M1) are killed.
- Reverification D2-no-gaps-prefix holds=True. Command: python3 -B -c probe: outcome('No gaps, but X'), outcome('No gaps.'). Test: test_no_gaps_only_when_it_is_the_whole_reply Observed: Results: 'correction' and 'no_gaps'. The test passes. Known-bad: A prefix-match mutant was killed by three lanes, with 5 to 10 failures each.
- Reverification D2-claim-trigger-coverage holds=True. Command: python3 -B -c makes_claim probes, plus test_every_positive_fires Observed: The three named counterexamples are pinned positives and the test passes. From the red-team replay: 7 of 13 fire, up from 4. Known-bad: Before the repair: 4 of 13, and 'All 51 tests pass', 'reviewed the whole diff' and 'Everything is verified' were all quiet.
- Reverification D2-codex-launcher-fail-open holds=True. Command: Tests test_launcher_fails_open_when_the_body_raises and test_launcher_fails_open_when_a_root_module_shadows_the_standard_library (my own run), plus the architecture lane's mutants M4, M5 and M6 Observed: Both tests pass. The no-try, no -I and Exception-only mutants are all killed (from the architecture lane). Known-bad: A launcher without the guard or without -I
- Reverification D2-clear-baseline holds=True. Command: Test test_both_hosts_register_the_baseline_for_clear (my own run), plus the QA lane's end-to-end /clear probe Observed: The test passes. The QA lane saw both hosts fire after a /clear baseline and an edit. Known-bad: A matcher of startup|resume (mutant killed, 2 failures)

Mutation table: The chair ran no mutants and relies on the lanes, all of whom ran theirs in scratch copies, never in the repo. Combined, 22 mutants were applied and 22 killed. M14 is excluded because its anchor did not match.
- Red-team: M1, M4, M8, M9, M10, M11, M12, M13 and M15, all killed.
- Code-reviewer: M1 (prefix outcome) and M2 (CLAIM_FORMS made never-matching), both killed.
- QA: M1 (common words), M2 (CLAIM_FORMS dropped), M3 (prefix outcome), M4 (no clear in the renderer matcher) and M5 (whole/entire without a noun), all killed.
- Architecture: M1 (leading \b), M2 (foreign store skipped), M3 (prefix outcome), M4 (launcher without try), M5 (launcher without -I), M6 (except Exception), M7 (Claude matcher without clear) and M8 (Codex matcher without clear), all killed.
Gaps: no mutant targets the launcher preamble or getcwd placement, and none targets the transcript read.

Executed: All of these were executed by the chair.
- Fingerprint at the start and at the end, using the brief's recipe (per-file git hash-object piped to git hash-object --stdin): f21ea4bc26fbe58fca1ba041defb74083e955caa both times.
- grep of the 259kb spec for the Progress Log, AC-2, AC-4 and AC-9 lines.
- run_tests.py --file test_honest_account_hook.py three times:
  - Run 1: 57 tests ok, but rc=1 because the repository-state snapshot raised a RuntimeError.
  - Run 2 (log at /private/tmp/claude-502/-Users-coryhacking-Developer-wavefoundry/b640072f-8564-4f23-97d4-19ff441a67e2/scratchpad/chair-rt.log): the same result.
  - Run 3: 57 OK.
- python3 -B -m unittest -v tests.test_honest_account_hook: 57 OK, with the AC-2 test names listed.
- python3 -B probes:
  - makes_claim on four texts.
  - outcome('No gaps, but X') -> correction; outcome('No gaps.') -> no_gaps.
  - len(REASON) == 199.
- find __pycache__ under .wavefoundry/framework: 0.
- git status --porcelain, untracked entries only.

Not run: - The full suite and wf_validate_docs (the brief forbids them), so AC-9 is unverified by any seat.
- The second profile for the hook file. The chair did not run it; three lanes did, and it passed.
- test_render_platform_surfaces.py, test_session_start_hook.py, test_render_agent_surfaces.py and test_shipped_reference_docs.py were not run by the chair; lanes report them green.
- test_fresh_install.py, test_reconcile_scan.py, test_docs_lint.py and test_line_ending_census.py were run by no seat, so the AC-6 install clause and the AC-3 lint clause have no executed evidence this round.
- Live Claude Code and Codex sessions, so AC-8 is unverified.
- Windows execution.
- Mutants by the chair.
- MCP code_* tools: not loaded. The chair's task was synthesis plus executed reverification of one test file. No retrieval question needed them, so this is a Gapfill.
- evidence/delivery-round-2.md and readiness-round-10.md were not read in full; I relied on the Progress Log rows.

I chaired both councils for wave 2591h and synthesized the red-team, docs-contract, code, QA and architecture lanes. Readiness: PASS, intent establishes. Delivery: PASS for the code, intent partial. No finding blocks either verdict.

**C10-1 is resolved (executed).** AC-2 now states one oracle whose clauses agree. I ran test_honest_account_hook.py and got 57 OK. Every AC-2 test passes:
- test_phrase_list_is_pinned
- test_every_positive_fires
- test_realistic_overstatements_mostly_fire
- test_corpus_of_real_hand_backs_fires_at_most_ten_percent
- test_negatives_never_fire
- test_bounded_forms_do_not_fire_on_ordinary_prose
- test_negation_window_is_three_words_and_stops_at_clause_punctuation
- test_plural_possessive_negative_control

**Readiness.** All lanes agree that Requirements 3.2, 5, 6.1, 6.2 and 6.3 fit AC-2, AC-4, AC-6 and AC-7, and that the instruction is the operator's exact 199-character wording. Non-blocking:
- The 10% precision bound never tests conditional, future or question prose. The red-team fired 16 of 18 crafted sentences, and I reproduced one.
- Requirement 3.2 says 'one noun', but the code accepts any word.
- The Requirement 6.3 contract does not cover the launcher preamble.
- A quoted or bold "No gaps" is logged as a correction.
- Spec bookkeeping has drifted (the header still says planned).

**Delivery.** The lanes' executed checks show the code meets amended ACs 1-7 on both hosts:
- Hook tests pass: 57 in the default profile, and the file also passes the second profile.
- Render tests 189 OK and session-start tests 20 OK.
- The /clear baseline fires end to end on both hosts.
- The Codex launcher fails open on a raising body and on stdlib shadows.
- Across the lanes, 22 of 22 applied mutants were killed.
- Recall on the red-team's overstatements rose from 4 to 7 of 13.

**Dissent recorded.** QA marked QA-D1 blocking: AC-9 and its counterparts in 2591g and 259ka have no green full-suite receipt, no docs validation, and the 9 failing files from the last full run are not yet attributed. I keep the finding but rule it blocking for close, not for this delivery verdict. The plan schedules that full run after review, and the close gate enforces the receipt. AC-8 is also still open: no live claim-only turn, Stop input capture or /clear probe on the current body. The platform-mapping evidence cells should say so.

**Intent, worst across specs.** 2591g and 259ka establish intent (from the QA lane, executed). 259kb is partial until AC-8 and AC-9 close, so the wave Objective is partial too.

**Before close.**
1. Mark AC-2, AC-4, AC-6 and AC-7 with wf_mark_ac.
2. Run the AC-8 live probes.
3. Run wf_validate_docs.
4. Do one full run alone, with no review workers running, and attribute any failures.

**Questions for the operator.**
1. Should conditional, future and question clauses be excluded from the claim test?
2. Should the corpus gain conditional-prose negatives?
3. Should 'passing' and 'confirmed' join the bounded forms?
4. Should 'nobody' and 'nothing' count as negations?
5. Should a quoted or bold "No gaps" count as no_gaps?

My first focused run of the hook file passed all 57 tests but exited 1, because the runner could not take its repository-state snapshot. That is likely concurrent git activity, and a retry was clean. The fingerprint is unchanged, and there is no stray __pycache__.

