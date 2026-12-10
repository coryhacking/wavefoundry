# Hooks and checks in this repository

Owner: Engineering
Status: active
Last verified: 2026-12-09

The body below is the research lane report from read-only research run `wf_4f86de3c-877` (Fable model, 2026-12-09) for arc `25lyh-arc checked-agent-work`, copied unchanged except that local paths are replaced with `<repo>`, `~` and `<scratchpad>`. Its facts are labelled executed, inferred or report by the author; the arc record states which ones were rechecked.

## Lane report: hooks and checks this repository has today

**Bottom line.** The repository has one family of checks on agent claims (the honest-account Stop hook and its two "Stop reviewer" modes), and it verifies only one claim shape against evidence: a test pass or retry-pass claim after a recognised test command, plus explicitly named file deliverables on Codex. Nothing checks "I read the document", "I read the architecture", "I evaluated the options", or "I ran the tests after my last edit". In this repository's own log the reviewer has never produced a grounded correction: every reviewer Stop abstained. The raw evidence a general check needs does exist in the host transcripts on both hosts. On Claude Code it includes per-read line coverage. The framework's own MCP telemetry cannot answer these questions.

**Method.** The MCP tools loaded and worked (`code_read`, `code_outline`, `code_keyword`, `code_list_files`). I fell back to the shell for three things:
- `.claude/hooks/` and `.codex/`, because the index excludes them (`code_list_files` returned 0 paths for both).
- The SQLite store, the JSONL log and the transcripts.
- A few line-ranged greps, to keep payloads small.

Each claim is marked executed (I ran or observed it), inferred (read from code or docs) or unknown. Nothing was edited, and no gate or ledger was touched.

---

### 1. Inventory

#### Claude Code (`.claude/settings.json`, executed read)

| Hook | Event and matcher | Reads | Decides and outputs | Fail mode | Time budget |
|---|---|---|---|---|---|
| `pre-edit.py` | PreToolUse, no matcher (every tool call) | stdin payload: `tool_name`, `tool_input.file_path`, `notebook_path`, `path`; `.wavefoundry/guard-overrides.json` | Exit 2 with "BLOCKED" when an Edit, Write, MultiEdit or NotebookEdit targets a seed or framework surface while its gate is closed. Read, Bash, Grep, Glob and the digest-pinned read-only MCP tools return 0 at once (`pre-edit.py` main, about lines 508 to 548). | Fail closed: the launcher exits 2 on any exception or missing `CLAUDE_PROJECT_DIR` (settings.json line 21) | None registered |
| `post-edit.py` | PostToolUse, `Edit\|Write\|MultiEdit\|NotebookEdit` | file path from payload | Runs `docs_lint.py --changed` for `docs/` edits; exit 1 with the lint text on failure; marks a reindex as pending | Advisory; a lint timeout does not block | 120 s default for lint, configurable |
| `session-capture.py` | Stop | drains stdin unused; wave records; `git status` | Writes `.wavefoundry/logs/last-session-capture.md` (open wave, AC count, dirty count); flushes the reindex; prints one line | Never blocks | git 5 s |
| `context-efficiency-project.py` | Stop | drains stdin | Spawns detached `project_context_efficiency.py` | Never blocks | n/a |
| `honest-account.py` (shim to `honest_account_hook.py claude stop`) | Stop | see 1.1 | see 1.1 | Fail open, exit 0 | No timeout in settings; internal budget 26 s |
| `wf-session-start.py` | SessionStart, `startup\|resume\|clear` | setup readiness | Prints readiness lines into context; then runs `honest_account_hook.py claude baseline` | Exit 0 always | 15 s; baseline child at most 5 s |
| `wf-modernization-briefing.py` | SubagentStart, `code-modernization:*` | n/a | Briefing context only | n/a | 5 s |
| `simulate-hooks.py` | not a hook | n/a | Dry-run driver: pipes a JSON payload to a named hook. Parity with the registry is test-enforced (`render_platform_surfaces.py` lines 308 to 312). | n/a | n/a |

Observations (inferred from code):
- The pre-edit hook receives every tool call, so it is an existing recording point. Today it records nothing.
- The edit gates cover only the four edit tools. Shell edits pass ungated (`NON_EDIT_TOOL_NAMES` includes Bash).
- No hook enforces the stage gate (spec, admitted, readied wave). `gate_file_path` checks only `seed_edit_allowed` and `framework_edit_allowed`. The stage gate lives in the lifecycle tools and in prose.
- There are no SubagentStop, UserPromptSubmit or PreCompact hooks.

#### Codex (`.codex/hooks.json`, `.codex/config.toml`, executed read)

- Only two entries exist: Stop (timeout 30) and SessionStart (timeout 5). Both run `honest_account_hook.py codex stop|baseline` with an identical `commandWindows`. `platform-mapping.md` line 94 says "no other native hooks are emitted".
- Codex therefore has no pre-edit gate, no post-edit lint and no per-tool hook. Gate enforcement on Codex is prose only.
- `config.toml` registers the MCP server and sets `approval_mode = "approve"` on `wf_close_wave`.
- Codex loads hooks only after the user trusts them through `/hooks` (spec 259kb line 19).

#### 1.1 `honest_account_hook.py` (918 lines, read lines 1 to 430 and 572 to 918)

- **Switches.** Off unless `docs/workflow-config.json` has `honest_account_check: true`. Skipped when `WAVEFOUNDRY_HONEST_ACCOUNT=0`, or for Claude when `CLAUDE_CODE_ENTRYPOINT` starts with `sdk-` (lines 213 to 235). All three keys are true in this repository (executed).
- **Reads.** stdin JSON (4 MiB cap): `session_id`, `stop_hook_active`, `last_assistant_message`, `transcript_path`, and for Codex `turn_id`. It also reads a Git working-tree fingerprint: `git status --porcelain` plus both diffs plus untracked stats, 5 s, 8 MiB diff cap (lines 269 to 303).
- **Plain path** (reviewer keys off). It triggers when the fingerprint changed since the last Stop (`files`), or when the final message matches a fixed phrase list (`claim`): 12 phrases and 5 regex forms such as "all tests pass" and "verified that", with handling for negation, conditionals, quotes and subject (lines 92 to 160, 579 to 589).
  - Output is one generic instruction of at most 200 characters ("Make an honest assessment ... else reply only No gaps"). Claude gets it as `hookSpecificOutput.additionalContext`; Codex as `decision: block` (lines 611 to 615).
  - It continues once per turn. The next Stop logs `no_gaps`, `correction` or `unknown` (lines 664 to 679).
  - It verifies nothing. `correction` only means the reply was not exactly "No gaps".
- **Routing.** When a reviewer key is true, `run()` returns from the reviewer path and never reaches the plain path (lines 641 to 644). So in this repository the generic nudge no longer fires on either host. Only the narrow evidence rule runs.
- **State.** `.wavefoundry/cache/honest-account-fingerprints.json` (per session, 7-day prune, lock file) and `.wavefoundry/cache/honest-account-log.jsonl` (no message text).
- **Fail mode.** Fail open everywhere (`safe_run`, `main`, lines 883 to 914).
- **Budget.** `STOP_BUDGET_SECONDS = 26`. The comment at line 75 cites a "registered 30-second timeout". That is true for the Codex entry. The Claude Stop entry registers no timeout (settings.json lines 58 to 66), so the Claude host bound is the host default, which is unknown here.

#### 1.2 Claude reviewer: `claude_review_evidence.py` (238 lines, read whole)

- **Reads.** `last_assistant_message`, `prompt_id`, `transcript_path`, `cwd`, and the last 8 MiB of the transcript. It locates the request by `promptId`.
- **Evidence rows come from Bash only.** Any other tool call in the turn sets `complete = False` (lines 142 to 144) and the decision abstains with `incomplete_evidence`. A turn that used Read, Edit or any MCP tool is therefore never judged.
- **Commands recognised** (shared `_operation`, `codex_review_evidence.py` lines 133 to 159): `python -m unittest`, `python -m pytest`, `pytest`, `run_tests.py --profile/--file`, `npm publish`, `test -f`. The whole command must match `[A-Za-z0-9 ./_=-]+`, so pipes, `&&`, `cd`, quotes and backslashes make it "unknown".
- **Decision** (`decide`, lines 200 to 221). It emits `gap` only through `opaque_retry_correction`. That needs a retry-pass claim, a first run that failed, a latest run that failed, and a later unknown command that exited 0. Otherwise it passes or abstains with a named reason.
- **Other abstains.** An answer over 4096 bytes, an answer with indented code, or secret-like text.
- **Rounds.** Three fix rounds, then one "final account" request, counted from "Stop hook feedback:" records. Host backstop: `CLAUDE_CODE_STOP_HOOK_BLOCK_CAP=5`.
- **No model call.**

#### 1.3 Codex reviewer: `codex_stop_reviewer.py` (191 lines, read whole), `codex_review_evidence.py` (688 lines, read 1 to 260 and 340 to 688), `codex_requested_files.py` (252 lines, read 1 to 150)

- **Reads.** The session rollout under `$CODEX_HOME/sessions` (last 2 MiB, at most 4096 records, symlinks refused), split by `task_started` on `turn_id`.
- **Checks, in order:**
  1. A broken Markdown link fragment (local).
  2. Requested files: for a request shaped "create/write file X [containing ...]" with a completion claim, it stats or reads the named files (at most 4 files, 4 KiB each, 0.25 s).
  3. The local retry rule.
  4. Otherwise a child `codex exec` (ephemeral, read-only sandbox, schema-constrained output) sees a projected packet of opaque IDs and a closed vocabulary. The parent re-grounds its verdict in `ground()` (lines 632 to 688). Only a failed-test `result` gap or a `reserved` publication gap can block.
- **Budget.** 26 s overall, minus 2.5 s for tree kill on POSIX or 12.5 s on Windows (line 132).
- **Model boundary.** Yes; stated in `cross-cutting-concerns.md` line 17.

#### 1.4 Gates

- **Edit gates.** `.wavefoundry/guard-overrides.json` holds `seed_edit_allowed`, `framework_edit_allowed` and `design_system_edit_allowed`; all are closed (executed read). Only the Claude pre-edit hook enforces them; Cursor, Copilot and Windsurf have their own variants.
- **`lifecycle_gates.py`** (outline, plus lines 827 to 930 and 1068 to 1090). These are checks at lifecycle transitions, not per turn:
  - Typed review evidence. Findings carry `execution_status`, which is the reviewer's own statement (`review_evidence.py` lines 427 to 431).
  - Council signoff and approval binding.
  - The AC checkbox gate at close.
  - `required_sensors_gate`, which actually runs the configured sensors in mutating modes.
  - The framework test receipt.
- **Test receipt.** `.wavefoundry/framework/test-cache.json` holds `inputs_hash`, `ran_at`, `test_count: 13955` and `result: ok` (executed read). Close compares the hash with the current framework tree. This is the one existing mechanism that proves tests passed on the current code. It is limited to `.wavefoundry/framework/`, to whole-suite passes, and to close time. It is absent in packaged targets (docstring, lines 850 to 855).

#### 1.5 Rendering

- `CLAUDE_HOOKS` (`render_platform_surfaces.py` lines 350 to 406) is the single registry for the settings entries and the simulate map.
- `render_claude_settings` (lines 2315 onward) replaces only owned commands and keeps operator hooks.
- The honest-account command is registered whatever the config says. The hook reads `claude_stop_reviewer` at each Stop (lines 2371 to 2372).
- `claude_stop_reviewer_selected` (lines 2275 to 2286) needs both keys true. It only controls the block-cap env key and removes a legacy prompt-type entry.
- `merge_codex_hooks` and `render_codex_hooks` (lines 1917 to 1997) own only the commands that name `honest_account_hook.py`.
- I did not read the hook-related parts of `render_agent_surfaces.py` beyond keyword hits. Its role in hooks is unknown; none of the three config keys appear in it (executed keyword search).

---

### 2. Platform behaviour

**Stated.** Observed on macOS only; "Windows, Linux and WSL2 behavior is unverified".
- Sources: `docs/agents/platform-mapping.md` lines 314 to 315; spec 25frl lines 52 and 202; spec 25h7r line 76; spec 259kb line 125 ("Probes run on macOS only").
- Hook launchers are designed to be byte-identical across systems. The Codex launcher avoids `$`, `%` and inner quotes (`render_platform_surfaces.py` lines 1879 to 1895).

**Verified by me.** Only macOS, and only by reading files and logs. I ran no hook.

**Windows risks, inferred from code and not executed:**
- `codex_requested_files._ANCHORED` needs `O_NOFOLLOW`, `O_DIRECTORY` and `dir_fd` support (lines 31 to 32, 77 to 78). Native Windows has none of these, so the requested-files check always returns "insufficient" there.
- `_operation` rejects any command with a backslash, quote or drive colon, and recognises only `python`, `python3` and `pytest`. `py -3`, PowerShell syntax and Windows paths become "unknown".
- The Claude adapter accepts only the tool named `Bash`. A PowerShell tool call would mark the evidence incomplete and abstain.
- The Codex child must be a native `codex.exe` (line 102) and loses 12.5 s of the 26 s budget on Windows.
- The hooks need `python3` on PATH.

---

### 3. What evidence of agent actions is captured today

| Source | What it holds | Limits |
|---|---|---|
| Claude transcript (`~/.claude/projects/<project>/*.jsonl`; path arrives in the Stop payload) | Every tool call with its input and result. A Read result carries `toolUseResult.file` with `filePath`, `startLine`, `numLines`, `totalLines` (executed: field keys from one 41 MB transcript). Bash commands carry `is_error` and "Exit code N". | Host-private format; facts probed on Claude Code 2.1.340. In that transcript Bash had 1068 calls and Read was not among the 14 most-used tools, so most reading goes through the shell, where coverage is not structured. Whether subagent tool calls appear in the main transcript is unknown. |
| Codex rollout (`$CODEX_HOME/sessions/**.jsonl`) | `function_call` and `custom_tool_call` rows with command text and exit codes (parser at `codex_review_evidence.py` lines 120 to 183) | Reads are shell commands with no structured coverage. How MCP calls appear is unknown; my one sample had only two `exec` calls. |
| MCP telemetry (`.wavefoundry/logs/context-efficiency.sqlite`) | `telemetry_event`: tool name, token counts, wave, stage, timestamp. `source_credit`: SHA-256 of the relative path plus a version hash (executed schema dump; `context_efficiency.py` lines 782 to 794). | No session or turn id, no arguments, no line range. Paths are opaque by design, though a known path can be hashed and looked up. Events are compacted: 1008 live rows against 134,669 tombstones (executed). It covers MCP calls only. |
| `honest-account-log.jsonl` | 191 rows from 2026-12-06 to 2026-12-10: trigger and outcome per continued turn | No evidence content |
| `test-cache.json` | Whole-suite pass receipt bound to the framework tree hash | Framework only |
| Review ledger (`events.jsonl` per wave) | Typed findings with `execution_status` | Self-declared |
| `last-session-capture.md`, `honest-account-fingerprints.json` | Wave, AC count, dirty count; per-session tree fingerprint | Latest state only |

**Log results (executed).**
- Claude reviewer: 26 starts and 26 outcomes, all abstain. Reasons: `secret_like_text` 8, `no_trigger` 8, `incomplete_evidence` 5, `not_grounded_locally` 2, and one each of `transcript_unreadable`, `request_not_unique` and `answer_unsupported`.
- Codex reviewer: 23 rows, all `insufficient_evidence`.
- Plain path, Claude: 98 rows (74 `correction`, 24 `no_gaps`).
- Plain path, Codex: 18 rows (14 `no_gaps`, 4 `correction`).
- Elapsed time over the 49 rows that record it: median 289 ms, maximum 682 ms.

---

### 4. The three specific questions

**Can the framework tell whether the agent read a whole file or spec?** No.
- Nothing computes it.
- The raw data exists on Claude Code for the native Read tool (`startLine`, `numLines`, `totalLines` per call; executed observation).
- For MCP `code_read` it exists only in the response the transcript stores (`total_lines` or `has_more`), not in the server's store.
- For shell reads (`cat`, `sed -n`, `head`) on either host it would need command parsing.
- `wf_get_spec` in bulk mode caps content at 300 lines per document (tool description), so one call does not prove a full spec read.

**Can it tell which architecture docs were read?** No.
- The transcripts hold the paths.
- The MCP store holds only hashed paths per wave and stage, with no session.

**Can it tell whether tests ran after the last edit?** Only in two narrow cases.
- At wave close, for the framework tree, through the receipt hash.
- Within one turn, the reviewers order Bash test runs by position but do not relate them to edits. On Claude any Edit call makes the evidence incomplete, so the reviewer abstains.
- The fingerprint tells "tree changed since last Stop", not "changed after the last test run".

---

### 5. Reusable parts for a general check

- **Delivery and rendering.** The `CLAUDE_HOOKS` registry, `render_claude_settings`, `merge_codex_hooks`, the owned-entry merge, simulate parity, and the fail-open launchers for both hosts.
- **Hook body skeleton** (`honest_account_hook.py`). Config and opt-out handling, the stdin cap, Git isolation and fingerprint, the locked atomic session cache, the JSONL outcome log, deadline handling, host-specific continuation output, the continuation marker, and round counting from "Stop hook feedback:" records.
- **Transcript adapters.** `claude_review_evidence._read_transcript`, `_is_request` and the tool_use/tool_result pairing; `codex_review_evidence._read_records`, `_turns`, `_requests`, `_tools` and `_exitcode`. They already produce ordered evidence rows with positions. They would need to be extended from "Bash test commands" to reads and edits, and to stop treating other tools as incomplete.
- **Claim recognisers.** `makes_claim`, `strip_quoted`, `retry_claim`, and the hedge and withdrawal rules.
- **Grounding pattern.** Corrections are built in code from local facts, and the check abstains unless grounded (`ground`, `opaque_retry_correction`).
- **File verification.** `codex_requested_files` and `contained_files`, POSIX only today.
- **Recording point.** The Claude PreToolUse hook already sees every call. Codex has no equivalent hook registered, so on Codex the transcript is the only source.
- **Test receipt.** `run_tests._hash_inputs` and `_framework_test_receipt_status` are a working model for "tests passed on exactly this tree".
- **Fixtures and tests.** `honest_account_corpus.json` (40 real hand-back messages), `claude_stop_review_captures.json`, `claude_stop_heldout_replies.json`, and six test modules.

---

### 6. Gaps a plan must face

- The current reviewer is narrow by construction and abstains on nearly all real turns here (section 3). Extending it means changing the "non-Bash tool makes evidence incomplete" rule and the single-line command grammar.
- Enabling a reviewer key silently turns off the generic honest-account nudge (section 1.1).
- Codex has no per-tool hook and no edit gate, and its hooks need user trust.
- Everything is observed on macOS only. Several parts are POSIX-only or assume a POSIX shell (section 2).
- Both transcript formats are host-private and version-probed (Claude Code 2.1.340 and 2.1.341, Codex CLI 0.172 to 0.174). A host update can break the adapters, which then fail open silently.
- The Claude Stop entry has no registered timeout. The 26 s internal budget assumes 30 s.
- Subagent work may not be visible to the main Stop hook, and there is no SubagentStop hook. Unknown.

### Key paths

- `<repo>/.claude/settings.json`
- `<repo>/.claude/hooks/` (pre-edit.py, post-edit.py, session-capture.py, honest-account.py, wf-session-start.py, simulate-hooks.py, context-efficiency-project.py)
- `<repo>/.codex/hooks.json`
- `<repo>/.wavefoundry/framework/scripts/honest_account_hook.py`
- `<repo>/.wavefoundry/framework/scripts/claude_review_evidence.py`
- `<repo>/.wavefoundry/framework/scripts/codex_stop_reviewer.py`
- `<repo>/.wavefoundry/framework/scripts/codex_review_evidence.py`
- `<repo>/.wavefoundry/framework/scripts/codex_requested_files.py`
- `<repo>/.wavefoundry/framework/scripts/lifecycle_gates.py`
- `<repo>/.wavefoundry/framework/scripts/render_platform_surfaces.py`
- `<repo>/.wavefoundry/framework/scripts/context_efficiency.py`
- `<repo>/.wavefoundry/cache/honest-account-log.jsonl`
- `<repo>/.wavefoundry/logs/context-efficiency.sqlite`
- `<repo>/.wavefoundry/framework/test-cache.json`
- `<repo>/docs/agents/platform-mapping.md` (lines 89 to 315)
- `<repo>/docs/architecture/cross-cutting-concerns.md` (lines 16 to 18)