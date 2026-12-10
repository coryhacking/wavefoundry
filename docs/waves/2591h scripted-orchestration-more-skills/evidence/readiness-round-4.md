# Readiness round 4, final (2026-12-06)

Owner: Engineering
Status: active
Last verified: 2026-12-06

Scripted run wf_88cf1b11-5de: five lanes at low effort reading only the round-3 delta, then council-chair (Opus, high effort).

## red-team: PASS; intent fit establishes

- RT3-1: resolved. AC-5 (line 82) now has four cases matching Req 6.4 (line 50), which states the nested-installation residual. AC-8 adds the Codex subdirectory probe, and Req 9 lists the residual for platform-mapping.md. This also clears CH-1.
- RT3-2: resolved. Req 3.2 defines negation as not/never/no/n't within the three words before a phrase. AC-2 adds 'have not reviewed all' and 'haven't checked every', so an implementation without negation handling now fails.
- RT3-3: resolved. Req 9 makes platform-mapping.md state that the claim test is inactive on a host whose final message was unreadable at Stop.
- RT3-4: resolved. Req 3.1 writes the cache by replacing a temp file and treats an unparseable cache as empty, then rewrites it. AC-4 adds the corrupt-cache case.
- D-1 (non-blocking): The AC-2 negative 'did not verify that' does not exercise negation, because 'verify that' is not a listed phrase (the list has 'verified that'). It passes even without negation handling. The other two negated negatives do exercise it, so the gap is small. Evidence: Spec line 42 lists 'verified that'. Line 79 lists 'did not verify that' as a negative.
- D-2 (non-blocking): The three-word negation window can suppress a real claim when 'no' comes just before the phrase, as in 'No issues; reviewed all files'. Nothing states this miss and no test pins it. Evidence: Req 3.2 (line 42): 'no' within the three words before a phrase prevents the match.
- Executed: grep and sed (read-only) on the 259kb spec and evidence/readiness-round-3.md
- Known-bad detection: RT3-2: an implementation without negation handling now fails AC-2 on 'have not reviewed all' and 'haven't checked every'. RT3-4: a non-atomic cache, or one that does not handle corruption, fails the new AC-4 case. RT3-1: a launcher that refused the nested-installation body, or ran a decoy from a root session, fails AC-5 case 3 or case 1.

The delta resolves RT3-1 to RT3-4, and CH-1 with them. AC-5's four cases now match Requirement 6.4 and its stated residual. AC-8 adds the Codex subdirectory probe. Requirement 3.2 defines negation, and AC-2 adds negated-phrase negatives. Requirement 9 makes platform-mapping.md mark the claim test inactive where the final message is unreadable. The cache is written by replacing a temp file, an unparseable cache counts as empty, and AC-4 tests that case. The delta introduces two new non-blocking points. First, the AC-2 negative 'did not verify that' passes trivially, because 'verify that' is not a listed phrase. Second, the negation window can suppress a real claim such as 'No issues; reviewed all', and nothing states this miss. Neither blocks readiness.

## code-reviewer: PASS; intent fit establishes

- CH-1: resolved. AC-5 now has four cases that match Requirement 6.4. Case 1 covers a root session and a decoy, case 3 a nested installation as the stated residual, case 2 a subdirectory with no body, and case 4 Antigravity with no workspacePaths. AC-8 adds the Codex subdirectory probe. Requirement 9 names the nested-installation residual.
- F1-nit (non-blocking): The AC-2 negative 'did not verify that' does not exercise negation. 'verify that' is not a listed phrase, because the list has 'verified that'. The negatives 'have not reviewed all' and 'haven't checked every' still pin the rule. Evidence: Requirement 3.2 phrase list ('verified that') and the AC-2 negatives list.
- Executed: grep/sed of the 259kb spec (lines 36-55, 76-87, 149, Rationale row 20) and head of evidence/readiness-round-3.md; no edits, tests or review events.
- Known-bad detection: An implementation with no negation handling fails AC-2 on 'have not reviewed all' and 'haven't checked every'. An implementation that ignores a corrupt cache fails the AC-4 case. A launcher that searches upward fails AC-5 case 1 (ancestor decoy) and case 2.

The delta can be implemented and is consistent. AC-5's four cases match Requirement 6.4, including the residual for a nested installation, and Requirement 9 and the AC-8 Codex probe cover that residual too. Negation is defined in Requirement 3.2 and tested by negated-phrase negatives in AC-2. One nit: 'did not verify that' passes even with no negation handling. Requirement 3.1 now replaces the cache through a temporary file, treats an unparseable cache as empty, and runs Git with environment isolation; AC-4 tests the unparseable case. Requirement 2's choice for hosts with no headless signal matches AC-8. The Antigravity transcriptPath row matches Requirement 3.2. Requirement 9 says the claim test is inactive where the message cannot be read. No blocking findings.

## qa-reviewer: PASS; intent fit establishes

- F1: resolved. AC-5 now has four cases that match Req 6.4 line 50: root never runs a decoy, a subdirectory with no body does nothing, a nested installation runs its own body (a stated residual that Req 9 must record in platform-mapping.md), and Antigravity with no workspacePaths does nothing. AC-8 adds the Codex subdirectory probe. The contradiction is gone.
- F2: resolved. Req 3.2 defines negation as not, never, no or n't within three words before a phrase. AC-2 negatives now include 'have not reviewed all', 'haven't checked every' and 'did not verify that', so an implementation with no negation handling fails the test.
- Executed: grep/sed reads of the 259kb spec (Rationale, Req 2, 3.1, 3.2, 6.4, 9, AC-2/4/5/8, Progress Log) and evidence/readiness-round-3.md; no edits
- Known-bad detection: AC-2: using single common words, or dropping negation handling, makes it fail through the substring and negated negatives. AC-4: removing the guard, the store, or the corrupt-cache handling makes it fail; the unparseable-cache case is explicit. AC-5: a launcher that searches upward fails case 1 (ancestor decoy), and a launcher without the absent-body exit fails cases 2 and 4. Each case runs over Git and non-Git temp layouts.

Both findings are resolved. F1 (blocking) is fixed: AC-5's four cases agree with Req 6.4, the nested-installation residual is stated in Req 6.4 and Req 9, and AC-8 adds the Codex subdirectory probe. F2 is fixed: the negation rule is defined and AC-2 has negated-phrase negatives. AC-2, AC-4 and AC-5 can each pass against the specified design and fail on a known-bad implementation. The cache temp-file replace and the Git isolation are in Req 3.1. No new findings.

## architecture-reviewer: PASS; intent fit establishes

- A6: resolved. AC-5 (line 82) now lists four cases matching Req 6.4 (line 50). Case 3 says a directory with its own installation runs that body, stated as the root-only residual. Case 4 says missing workspacePaths does nothing. Req 9 (line 54) carries the nested-installation residual into platform-mapping.md, and AC-8 adds the Codex subdirectory probe.
- A4-residual: resolved. Req 3.1 (line 41) now requires 'the repository's Git environment isolation' in addition to the isolated subprocess helper. That covers the gap: isolated_run never provided this isolation. The wording names the concern but not its mechanics (GIT_* scrub, core.fsmonitor=, --no-ext-diff/--no-textconv). An implementer has to follow cross-cutting-concerns.md:180 or reconcile_scan.py:1372 to find them. Minor, non-blocking.
- A4-wording (non-blocking): Req 3.1 names Git environment isolation by reference only and does not list its components. Evidence: Spec line 41: 'with the repository's Git environment isolation'. It names no GIT_* scrub, fsmonitor setting or diff flags. Those live in cross-cutting-concerns.md:180 and reconcile_scan.py:1372.
- Executed: grep over the 259kb spec and evidence/readiness-round-3.md (read-only)
- Known-bad detection: Not applicable (read-only wording check)

Both are resolved. A6: the four AC-5 cases match Requirement 6.4. The case of a directory with its own installation is stated as a residual in AC-5 and Requirement 9, missing workspacePaths does nothing, and AC-8 adds a Codex subdirectory probe. A4-residual: Requirement 3.1 now requires the repository's Git environment isolation. The only nit, which does not block, is that Requirement 3.1 names this isolation by reference and does not spell out the GIT_* scrub, core.fsmonitor= or the --no-ext-diff/--no-textconv flags.

## docs-contract-reviewer: PASS; intent fit establishes

- M1: resolved. Requirement 2 now records the per-host operator choice (keep default with env opt-out, or skip that host) and says platform-mapping.md states it; matches AC-8.
- M2: resolved. Antigravity transcriptPath is in the Rationale table; Req 3.2 'nothing else' is gone; AC-2 has negated-phrase negatives.
- Executed: Read-only bash: grep and wc on the 259kb spec file; grep for M1/M2 in readiness-round-3.md. No edits, no tests.
- Known-bad detection: Not applicable. This was a read-only consistency check, with no known-bad input to run it against.

M1 and M2 are resolved. Requirement 2 records the per-host choice. Req 3.1 covers the atomic cache write and the unparseable-cache case, which AC-4 tests. Req 3.2 defines negation (not, never, no or n't within three words before the phrase), which AC-2 tests with negated negatives. Req 6.4 matches AC-5's four cases, and AC-8 has the Codex subdirectory probe. Req 9 states the claim test is inactive where the message is unreadable, and the nested-installation residual. The Rationale table lists Antigravity transcriptPath. The Progress Log row for round 3 is consistent with the text. The only em-dash in the file is a table placeholder cell at line 105, in the Agent Execution Graph. It is outside the requested sections and is not new prose.

## council-chair: PASS; intent fit establishes

- C1-headless-continuation: resolved. Still holds. Req 2 (line 39) lists the config, environment and host-signal skips. Its last sentence now records the per-host operator choice where a host has no signal, and says platform-mapping.md states it. AC-3 tests the skips; AC-8 records the choice and names WAVEFOUNDRY_HONEST_ACCOUNT=0 in the CHANGELOG.
- C2-claim-words-fire-on-most-turns: resolved. Still holds. Req 3.2 (line 42) matches phrases only and never single common words. Negation is defined as not, never, no or n't within the three words before a phrase. AC-2 (line 79) caps firing at 10% of 30 or more real hand-backs and pins the list as a literal. The negatives 'have not reviewed all' and 'haven't checked every' fail an implementation with no negation handling.
- C3-fingerprint-baseline: resolved. Still holds. Req 3.1 (line 41) stores the fingerprint on every invocation in one keyed, pruned file. It writes by temp-file replace, treats an unparseable cache as empty, and adds Git environment isolation. The baseline event covers Claude Code and Codex; Antigravity's first-turn gap is stated. AC-4 (line 81) adds the unparseable-cache case.
- C4-vacuous-lint-ac: resolved. Still holds. AC-3's lint case with the string "false" fails today, and Req 7 matches it.
- C5-json-preservation-contract: resolved. Still holds. Req 6.5 owns entries by the body file name, compares parsed values and skips equal writes, and warns and skips on invalid JSON. AC-6 pins each behaviour, including the 4-space no-rewrite case.
- C6-root-resolution: resolved. Still holds. Req 6.4 (line 50) never searches upward. Codex resolves from the session cwd, Antigravity from workspacePaths[0], and an absent body means a silent exit. The Decision Log (line 159) and Rationale (line 24) agree.
- C7-install-registries: resolved. Still holds. Req 8 (line 53) verifies the owned entry, not mcpServers, and keeps both files out of the whole-file set. AC-6 tests install with a pre-existing foreign .codex/hooks.json.
- CH1-ac5-contradicts-req64: resolved. Checked myself. AC-5's four cases (line 82) match Req 6.4 (line 50). (1) A root session never runs a subdirectory or ancestor decoy, because nothing searches upward. (2) A subdirectory with no body does nothing (absent body, silent exit). (3) A directory with its own installation runs that body, the residual stated in both. (4) No workspacePaths entry means no body, so nothing runs, which follows from 'exits silently when that body is absent'. Req 9 (line 54) lists the nested-installation residual for platform-mapping.md. AC-8 (line 85) adds the Codex subdirectory probe. The contradiction is gone.
- CC4-1 (non-blocking): The three-word negation window can cross clause punctuation, so it suppresses real claims. 'No issues; reviewed all files' and 'all tests pass, no regressions; checked every file' are both missed. No requirement states this miss and no test pins it. This is the same point as red-team D-2. The miss fails open (no continuation), which matches the spec's posture, so it does not block. Evidence: Req 3.2 line 42: 'one of "not", "never", "no", or a contraction ending in "n't" appears within the three words before it'. Nothing limits the window to the clause.
- CC4-2 (non-blocking): The AC-2 negative 'did not verify that' does not exercise negation, because 'verify that' is not a listed phrase. This is the same point as red-team D-1 and code-reviewer F1-nit. Two other negatives still pin the rule. Evidence: Req 3.2 lists 'verified that'. AC-2 line 79 lists 'did not verify that' as a negative.
- CC4-3 (non-blocking): Req 3.1 names Git environment isolation by reference only and does not list its components (GIT_* scrub, core.fsmonitor=, --no-ext-diff/--no-textconv). This is the same point as architecture A4-wording. Evidence: Line 41: 'with the repository's Git environment isolation'. The components live in cross-cutting-concerns.md:180 and reconcile_scan.py:1372.
- Executed: Read-only Bash: grep -n of the full 259kb spec (lines 1-160: Rationale, Req 2, 3.1, 3.2, 6.4, 9, AC-2, AC-4, AC-5, AC-8, Progress Log round-3 row, Decision Log) and cat of evidence/readiness-round-3.md. No edits, no tests, no review events, no MCP calls. Gapfill: two known files were read whole, so retrieval tools were not needed.
- Known-bad detection: A launcher that searches upward fails AC-5 case 1 (ancestor decoy). One without the absent-body exit fails cases 2 and 4. One that refuses a nested installation's body fails case 3. A claim matcher without negation fails AC-2 on 'have not reviewed all' and 'haven't checked every'. A cache that is not atomic or does not handle corruption fails the new AC-4 case. Single common words fail the 10% corpus cap.

Verdict: PASS. All eight findings are resolved and no blocking finding survives.

**CH-1 (checked myself).** AC-5's four cases now match Req 6.4:
1. A root session never runs a decoy, because nothing searches upward.
2. A subdirectory with no body does nothing.
3. A directory with its own installation runs that body. Both AC-5 and Req 6.4 state this as the root-only residual, and Req 9 carries it into platform-mapping.md.
4. Missing workspacePaths means there is no body, so nothing runs.

AC-8 adds the Codex subdirectory probe.

**C1 to C7 still hold.**
- Req 2 records the per-host headless choice, which AC-8 matches.
- Req 3.2 defines negation, and AC-2 has negatives that fail an implementation with no negation handling.
- Req 3.1 writes the cache atomically, treats an unparseable cache as empty and isolates Git. AC-4 tests the unparseable case.
- The JSON merge and install-registry text are unchanged and consistent.
- The Progress Log round-3 row matches the text.

**Strongest challenge.** The delta adds a new path for missed claims. The negation window can cross clause punctuation, so 'No issues; reviewed all files' and 'tests pass, no regressions; checked every file' do not fire. No requirement states this miss and no test covers it (CC4-1). The AC-2 negative 'did not verify that' is also trivially satisfied (CC4-2). Neither blocks:
- The miss fails open (no continuation), which is the spec's stated posture.
- Two other negatives still pin the negation rule.
- AC-2's corpus cap measures over-firing, which was the defect C2 named.

**Alternative.** Limit the negation window to the phrase's own clause, so it stops at ';', ',' or '.'. Swap the trivial negative for 'have not verified that' and add 'No issues; reviewed all' as a positive. These can go in a Progress Log note at implementation without another readiness round. The architecture nit (CC4-3: Git isolation named by reference, with its components in cross-cutting-concerns.md:180) can go in the same note.

No further readiness round is needed.

