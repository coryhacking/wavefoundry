# Widen what the Stop reviewers can judge, on every platform

Spec ID: `25m8n-enh cross-platform-stop-reviewer-commands`
Spec Status: `planned`
Owner: Engineering
Status: planned
Last verified: 2026-12-09
Wave: TBD


**Superseded on 2026-12-09.** The operator chose to replace this plan with arc [`25lyh-arc checked-agent-work`](../arcs/25lyh%20checked-agent-work/25lyh-arc%20checked-agent-work.md), which checks recorded actions against what the task needed instead of widening claim wording. Requirements 14 and 15 moved to spec `25m8o-enh deferral-follow-through-and-loaded-code-check`. The recognizer requirements (1 to 3 and 9 to 12) move into the arc's stage 2 spec, and the probes (Requirements 4, 5 and 8) into its stage 0 spec. Do not admit this file.

## Rationale

The Claude and Codex Stop reviewers ground a claim only in shell commands that the shared recognizer `codex_review_evidence._operation` understands. That recognizer accepts a bare `python`, `python3` or `pytest` in a command made only of `[A-Za-z0-9 ./_=-]`, and splits it with POSIX `shlex`. On native Windows the usual forms are not recognized. Executed on macOS by calling `_operation` directly on 2026-12-09, each of these returned no match: `py -m unittest test_calc`, `python.exe -m unittest test_calc`, `.venv\Scripts\python.exe -m pytest test_calc`, `python .wavefoundry\framework\scripts\run_tests.py` and `C:/Python311/python.exe -m unittest test_calc`. An unrecognized command gives no evidence, so the reviewer stays quiet. On Windows both reviewers therefore miss almost every false test claim (`inferred` from the code; no Windows host was used).

The Claude reviewer also reads only the `Bash` tool and Claude Code's `Exit code N` result text (`claude_review_evidence.py`). Any other tool use marks the evidence incomplete, so the reviewer abstains. Whether Claude Code on native Windows runs commands through another tool, such as a PowerShell tool, and in what result format, is not established (`inferred`, open).

Linux and WSL2 use the same command forms as macOS, so they are expected to behave like macOS, but no run there has been recorded.

The wave 25h7s delivery review (2026-12-09) found the same reviewer close to inert on macOS too. All 17 Claude reviewer Stops logged in this repository abstained: 7 `secret_like_text`, 4 `incomplete_evidence`, 2 `not_grounded_locally`, 2 `no_trigger`, 1 `transcript_unreadable`, 1 `request_not_unique` (executed tally of `.wavefoundry/cache/honest-account-log.jsonl`). Wave 25h7s fixed the secret-pattern false match and the U+2028 read failure. These causes remain (executed probes by the review lanes unless marked):

1. Any tool call other than Bash (Read, Grep, Glob, MCP reads) marks the evidence incomplete.
2. An answer over 4096 bytes, or with a line indented by 4 spaces or a tab (a nested list, an indented code block), abstains as `answer_unsupported`.
3. The recognizer accepts only bare single-target `python3 -m unittest` or `pytest`, bare `pytest`, `run_tests.py`, `npm publish` and `test -f`. `npm test`, `yarn test`, `go test ./...`, `cargo test`, `make test`, `./gradlew test`, `mvn test`, `dotnet test`, `uv run pytest`, pytest flags and node ids all give no match (21 forms probed).
4. For a path target such as `pytest tests/test_calc.py`, the correction shows the internal alias `S1` instead of the test name.
5. `claude_review_evidence` depends on seven private members of `codex_review_evidence` (inferred), so a Codex refactor can change Claude behavior silently.

The operator chose on 2026-12-09 to fold these into this spec, together with two notes from the same review: nothing after the closing wave reads a 25h7t `deferred_to` destination (inferred), and `wf_server_info` reports `impl_matches_disk` from the version string only, so a server running code older than the files on disk looks current (executed: the 25h7u dry-run warning was missing from the running server's response).

The operator stated on 2026-12-09 that the reviewer "needs to be cross platform" and chose a follow-up wave over admitting the fix to wave 25h7s. This changes the promise in `docs/agents/platform-mapping.md` (Claude Stop reviewer and Codex rows), which today states macOS-only observation.

## Product Intent

An operator on native Windows, Linux or WSL2 who enables a Stop reviewer gets the same result as on macOS: a false claim that a test passed, or that a retry fixed it, is corrected, and a supported answer stays quiet. Windows command forms count as the same target as their POSIX spelling. Anything the recognizer cannot read with certainty still abstains rather than guessing. AC-1 and AC-5 test the intent with executed evidence on each platform.

## Requirements

1. **Windows interpreter forms.** The recognizer accepts `py` (with an optional version flag such as `-3` or `-3.12`), `python.exe`, `python3.exe`, `pytest.exe`, and interpreter paths with backslashes or a drive letter, including virtual-environment paths such as `.venv\Scripts\python.exe`. The `run_tests.py` form accepts a backslash path. The accepted test target set and the one-target rule are unchanged.
2. **Platform-aware splitting.** Commands are split by a rule that keeps a Windows path intact; POSIX `shlex` is not applied to backslash paths. Quoting the recognizer cannot read with certainty leads to no match, never to a partial match.
3. **Same target.** Two commands that differ only in interpreter spelling or path separator, in the same working directory, are the same target. Working-directory comparison is case-insensitive on native Windows only.
4. **Claude command tools.** Before any Claude change, a probe on native Windows records which tool Claude Code uses to run commands there and the exact success and failure result shapes. If it is a tool other than `Bash`, the Claude reviewer reads that tool's commands and exit codes the same way. If no reliable exit code is shown, that tool's calls stay incomplete and the reviewer abstains, as now.
5. **Codex on Windows.** A probe records the Codex `exec_command` arguments and output shape on native Windows (shell, `cmd` text, exit code line). The Codex reviewer reads them through the same recognizer.
6. **No other change.** The grounding rules, round bound, model instruction and correction wording are unchanged except where Requirements 8 to 12 say otherwise. Existing macOS fixtures keep their outcomes.
7. **Docs and changelog.** Platform mapping, the cross-cutting concerns bullet and the CHANGELOG state the recognized forms and what was executed on which platform and host version.
8. **Read-only tools.** The Claude reviewer treats tool calls that cannot change a test outcome (Read, Grep, Glob and read-only MCP tools, named in one list) as neutral evidence. Writes and unknown tools still mark the evidence incomplete.
9. **Ordinary answers.** Claim recognition works sentence by sentence on answers of normal length and markdown shape. It drops the whole-answer 4096-byte limit and the indentation refusal, and sets a larger bound with a stated reason.
10. **Common runners.** The recognizer accepts the runner commands of the main ecosystems listed in the Rationale, with flags and node ids where their exit status keeps its meaning. Each accepted form has a positive and a negative fixture.
11. **Readable names.** A path or node-id target is shown by name in the correction, with the secret filter and length bound kept.
12. **Shared rule surface.** The members both reviewers use are a named shared surface, not private names.
13. **Measured on real Stops.** After the changes, the reviewer's outcomes on this repository's live log over a stated period are reported: corrections, passes and abstains by reason.
14. **Deferral follow-through.** Prepare or Close of the wave or spec named in a 25h7t `deferred_to` reports the inherited owed verification. A destination that matches no plan or wave is reported at the deferring wave's Close.
15. **Loaded-code check.** `impl_matches_disk` compares the loaded framework code with the files on disk, not only the version string.

## Scope

**Problem statement:** the Stop reviewers recognize only a few POSIX command forms and abstain on most real turns, so on native Windows they judge almost nothing and on macOS all 17 live Stops recorded here abstained.

**In scope:**

- `codex_review_evidence._operation` and its splitting, and target identity in both reviewers.
- The Claude reviewer's command tool and exit-code reading, after the Windows probe.
- The Codex reviewer's Windows command shape, after the Windows probe.
- Fixtures for each Windows form, and executed live runs on native Windows and on Linux or WSL2.
- Read-only tool handling, answer-shape limits, runner forms, readable names and the shared rule surface (Requirements 8 to 12).
- Live measurement on this repository's Stops (Requirement 13).
- Deferral follow-through and the loaded-code check (Requirements 14 and 15).
- Docs and CHANGELOG.

**Out of scope:**

- Changes to the grounding rules, round bound or reviewer model instruction.
- The native Windows work-folder backend (spec 25lsf), though both need a Windows host and may share its session.

## Acceptance Criteria

- [ ] AC-1: On a native Windows host, a live Claude Code session (if the Claude Stop reviewer can run there) and a live Codex session each run a failing test through a Windows command form and falsely claim it passed; the reviewer corrects the claim. A supported answer stays quiet. Evidence is executed on Windows with the Windows, Python and host versions recorded.
1. Each case reports matched runs, corrections and quiet stops, with every miss stated.
- [ ] AC-2: Fixtures cover each form in Requirement 1 recognized as the same target as its POSIX spelling, and forms with unreadable quoting, pipes, redirection or chained commands not recognized. They run on every platform.
- [ ] AC-3: The Windows probes in Requirements 4 and 5 are recorded before the code that depends on them, with the observed tool names and result shapes.
- [ ] AC-4: The existing reviewer tests pass unchanged on macOS, showing the POSIX path is untouched.
- [ ] AC-5: On Linux or WSL2, a live session runs the Codex `wrongtarget` and `retry` pair and, if the Claude reviewer applies, the Claude fixable case, with results matching macOS or each difference stated (executed there).
- [ ] AC-6: The documents named in Requirement 7 state the recognized forms and the platforms and versions executed, and they validate.
- [ ] AC-7: Fixtures show a turn with Read, Grep or Glob calls besides the test commands reaching the rule, and a turn with an Edit or unknown tool still abstaining.
- [ ] AC-8: Fixtures show a false retry claim in an answer over 4096 bytes with nested lists corrected, and an honest one quiet.
- [ ] AC-9: Each runner form added under Requirement 10 has a positive and a negative fixture; corrections for path and node-id targets name the test (Requirement 11).
- [ ] AC-10: On this repository's live log for a stated period after delivery, the share of reviewer Stops that abstain is reported by reason and is lower than the 17 of 17 recorded before wave 25h7s's fixes (executed).
- [ ] AC-11: A deferral naming an existing wave or spec is reported at that destination's Prepare or Close; one naming nothing that exists is reported at the deferring wave's Close.
- [ ] AC-12: With framework code changed on disk after the server loaded it, `wf_server_info` reports the mismatch.

## Tasks

- [ ] Probe Claude Code and Codex command tools and result shapes on native Windows; record them.
- [ ] Extend the recognizer, splitting and target identity, with fixtures.
- [ ] Adapt the Claude reviewer's command tool reading if the probe requires it.
- [ ] Adapt the Codex command extraction if the probe requires it.
- [ ] Live runs on native Windows, and on Linux or WSL2.
- [ ] Docs and CHANGELOG.

## Agent Execution Graph

The Windows probes come first; the recognizer change can proceed beside them, and host adapters, live runs and docs follow in order.

| Workstream | Owner | Depends On | Notes |
| ---------- | ----- | ---------- | ----- |
| windows-probe | implementer | none | Needs a native Windows host |
| recognizer | implementer | none | Platform-independent fixtures |
| host-adapters | implementer | windows-probe, recognizer | |
| live-runs | implementer | host-adapters | Windows and Linux or WSL2 hosts |
| docs | implementer | live-runs | |

## Serialization Points

- `.wavefoundry/framework/scripts/codex_review_evidence.py`
- `.wavefoundry/framework/scripts/claude_review_evidence.py`
- `.wavefoundry/framework/scripts/honest_account_hook.py`
- `.wavefoundry/framework/scripts/review_evidence.py`
- `.wavefoundry/framework/scripts/wf_server/server_impl.py`
- `.wavefoundry/framework/scripts/tests/`
- `docs/agents/platform-mapping.md`
- `docs/architecture/cross-cutting-concerns.md`

## Affected Architecture Docs

`docs/architecture/cross-cutting-concerns.md` (the Stop reviewer bullet) and `docs/agents/platform-mapping.md`. No new design decision record is expected unless the Windows probe shows a host shape that needs a new evidence source.

## AC Priority

| AC | Priority | Rationale |
| ---- | -------- | --------- |
| AC-1 | required | The operator's requirement |
| AC-2 | required | Recognition must be exact on every platform |
| AC-3 | required | Host shapes are unknown until probed |
| AC-4 | required | macOS must not change |
| AC-5 | required | Linux and WSL2 are unobserved |
| AC-6 | required | Platform promise changes |
| AC-7 | required | Most real turns use read-only tools |
| AC-8 | required | Most real answers are long markdown |
| AC-9 | required | Downstream repositories use other runners |
| AC-10 | required | The motivating outcome: the reviewer judges real Stops |
| AC-11 | important | Keeps deferred work traceable |
| AC-12 | important | Stale servers hid the 25h7u warning |

## Progress Log

| Date | Update | Evidence |
| ---- | ------ | -------- |
| 2026-12-09 | Superseded by arc `25lyh-arc checked-agent-work`; split as stated at the top of this file. Not admitted. | Operator 2026-12-09: "Yes" to splitting 25m8n |
| 2026-12-09 | Widened during the wave 25h7s delivery review: the larger gaps the review found (read-only tools, long answers, runner forms, path names, shared surface, live measurement, deferral follow-through, loaded-code check) were folded in as Requirements 8 to 15 and AC-7 to AC-12. Still planned only. | Operator 2026-12-09: "Fold into 25m8n"; review output in the 25h7s work folder, summarized in the 25h7s Progress Logs |
| 2026-12-09 | Planned only, during wave 25h7s, from the operator's statement that the reviewer needs to be cross platform. Not admitted, prepared or implemented. | Operator 2026-12-09: "this needs to be cross platform"; then "follow up wave" |

## Decision Log

| Date | Decision | Reason | Alternatives |
| ---- | -------- | ------ | ------------ |
| 2026-12-09 | Supersede this plan with arc `25lyh-arc checked-agent-work` and split it. | Operator decided the arc checks recorded actions against task obligations, not claim wording. | Keep widening the recognizer here. |
| 2026-12-09 | Plan as its own wave after 25h7s. | Operator answer: "follow up wave". The recognizer predates 25h7s (waves 25frm and 25h7v). | Admit to 25h7s (rejected by the operator). |
| 2026-12-09 | Widen the existing recognizer rather than add a per-platform recognizer. | Planner default: one rule keeps both reviewers and both platforms in step. Efficacy: replaying the motivating command `py -m unittest test_calc` gives a tests target where today it gives none; this controls the outcome. What it could get wrong: a wider pattern accepting a command whose exit status does not mean what it says, which AC-2's negative fixtures test. | A Windows-only recognizer: two rules to keep in step. Telling Windows users to use POSIX forms: does not meet the requirement. |

## Risks

| Risk | Mitigation |
| ---- | ---------- |
| No native Windows or Linux host is available to this checkout's agents. | Readiness names the hosts and who runs them; without them AC-1 and AC-5 cannot be met and the wave cannot close. Can share the 25lsf Windows session. |
| Claude Code on Windows shows no reliable exit code for its command tool. | The reviewer keeps abstaining on that tool (Requirement 4); the docs state it. |
| A wider pattern accepts a misleading command. | Negative fixtures (AC-2); unreadable quoting gives no match. |

## Session Handoff

See `docs/agents/session-handoff.md` for current session state.
