# Claude Code and Codex hook capabilities

Owner: Engineering
Status: active
Last verified: 2026-12-09

The body below is the research lane report from read-only research run `wf_4f86de3c-877` (Fable model, 2026-12-09) for arc `25lyh-arc checked-agent-work`, copied unchanged except that local paths are replaced with `<repo>`, `~` and `<scratchpad>`. Its facts are labelled executed, inferred or report by the author; the arc record states which ones were rechecked.

## Host capabilities lane: what Claude Code and Codex CLI let a project hook observe and do

Both hosts give enough to check claims of action from recorded tool calls, but neither gives a clean "whole file was read" signal for reads done through the shell, and that is how most reads happen on Codex and many on Claude Code. No live hook payload was captured in this lane; payload facts are documented or inferred from transcripts unless marked executed.

Evidence labels: **executed** (I ran or observed it locally on macOS, 2026-12-09), **documented** (official page fetched 2026-12-09), **inferred** (my reading), **unknown**.

Method note (Gapfill): ToolSearch was not in this agent's tool list, so the wavefoundry MCP tools could not be loaded. I used shell reads for the two local hook registration files only. Nothing in the repository was edited.

Sources:
- Claude Code hooks reference: https://code.claude.com/docs/en/hooks.md
- Claude Code hooks guide: https://code.claude.com/docs/en/hooks-guide.md
- Codex hooks: https://learn.chatgpt.com/docs/hooks.md (developers.openai.com/codex/hooks redirects here with a 308)
- Codex hook schemas, main branch: https://github.com/openai/codex/tree/main/codex-rs/hooks/schema/generated
- Codex Windows pages: https://learn.chatgpt.com/docs/windows/windows-app.md and https://learn.chatgpt.com/docs/windows/wsl.md

## 1. Local probes (executed)

- `claude --version` returned `2.1.341 (Claude Code)`.
- `codex --version` returned `codex-cli 0.174.0`. `codex features list` shows `hooks  stable  true` and `code_mode_host  stable  true`.
- `codex --help` lists `exec` (non-interactive run) and `review` (non-interactive code review).
- Project registrations today:
  - `<repo>/.claude/settings.json` registers PreToolUse (no matcher, `pre-edit.py`), PostToolUse (`Edit|Write|MultiEdit|NotebookEdit`, `post-edit.py`), three Stop hooks (`session-capture.py`, `context-efficiency-project.py`, `honest-account.py`), SessionStart, and one SubagentStart. All are shell-form `python3 -c "..."` commands.
  - `<repo>/.codex/hooks.json` registers only Stop and SessionStart, both running `honest_account_hook.py`, each with a `commandWindows` twin.
  - No PostToolUse observation of reads, shell commands, subagents or MCP calls exists on either host.

## 2. Claude Code

### Events and handler types (documented)

There are 34 events: SessionStart, Setup, InstructionsLoaded, UserPromptSubmit, UserPromptExpansion, PreSkillShellCommand, MessageDisplay, PreToolUse, PermissionRequest, PermissionDenied, PostToolUse, PostToolUseFailure, PostToolBatch, Notification, SubagentStart, SubagentStop, TaskCreated, TaskCompleted, Stop, StopFailure, TeammateIdle, ConfigChange, CwdChanged, DirectoryAdded, FileChanged, WorktreeCreate, WorktreeRemove, PreCompact, PostCompact, PreModelSwitch, PostModelSwitch, Elicitation, ElicitationResult, SessionEnd.

There are five handler types: `command`, `http`, `mcp_tool`, `prompt` (one model call returning `{ok, reason, impossible}`) and `agent` (a verifier subagent with tools, up to 50 turns, marked experimental).

- All five types are supported on PreToolUse, PostToolUse, PostToolUseFailure, PostToolBatch, Stop, SubagentStop, UserPromptSubmit, UserPromptExpansion, TaskCreated, TaskCompleted, TeammateIdle and PermissionDenied.
- SessionStart supports only `command` and `mcp_tool`.
- SubagentStart, PreCompact, PostCompact and SessionEnd do not support `prompt` or `agent`.

### Input payloads (documented unless marked)

- **Common fields:** `session_id`, `prompt_id`, `transcript_path`, `cwd`, `scratchpad_dir`, `permission_mode`, `effort`, `hook_event_name`. Inside a subagent the payload also carries `agent_id` and `agent_type`.
- **PreToolUse:** `tool_name`, `tool_input`, `tool_use_id`, and `mcp_server {name, source}` for MCP tools.
  - Read: `file_path` (always absolute), optional `offset`, optional `limit`.
  - Grep: `pattern`, `path`, `glob`, `output_mode`, `-i`, `multiline`.
  - Glob: `pattern`, `path`.
  - Edit: `file_path`, `old_string`, `new_string`, `replace_all`.
  - Write: `file_path`, `content`.
  - Bash and PowerShell: `command`, `description`, `timeout`, `run_in_background`.
  - Agent: `prompt`, `description`, `subagent_type`, `model`.
  - MCP tools: their arguments.
- **PostToolUse:** adds `tool_response` and `duration_ms`. `tool_response` is "the tool's structured Output object".
  - Bash returns `stdout`, `stderr`, `interrupted`, `isImage`, plus a beta, best-effort `bashEditDiff` listing changed files.
  - Agent returns `status`, `agentId`, `content`, `totalToolUseCount`, `totalDurationMs`, `resolvedModel`. A background agent returns only `async_launched` and an `outputFile`.
  - When a subagent reports through SubagentHandback, the report is in that call's `tool_input.message`, not in `content` or `last_assistant_message`.
- **Read's `tool_response` shape is not documented.**
  - Executed: local transcripts store Read results as `toolUseResult = {type: "text", file: {filePath, content, numLines, startLine, totalLines}}`. A partial read (offset 205, limit 40, on a 203-line file) recorded `numLines 0, startLine 205, totalLines 203`.
  - Inferred: the hook's `tool_response` is the same object. The documented Write example `{filePath, type: "create"}` matches the transcript's Write keys, which supports this. If so, whole versus partial is decidable as `startLine == 1 and numLines == totalLines`.
  - Unknown: how an unbounded read cut by the default line or token limit is represented. No such sample was found in 60 recent transcripts.
- **PostToolUseFailure:** `error` string (first line `Exit code N` for shells), `is_interrupt`, `duration_ms`.
- **PostToolBatch:** `tool_calls[]`, each with `tool_response` as the serialized text the model saw (line-numbered for Read). No matcher.
- **Stop:** `stop_hook_active`, `last_assistant_message`, `background_tasks[]`, `session_crons[]`.
- **SubagentStop:** the same plus `agent_id`, `agent_type`, `agent_transcript_path`.
- **UserPromptSubmit:** `prompt`.
- **SessionStart:** `source` (`startup`, `resume`, `clear`, `compact`, `fork`), optional `model`.
- **PreCompact:** `trigger`, `custom_instructions`. **PostCompact:** `compact_summary`.

### What each event can do (documented)

| Event | Powers |
| --- | --- |
| PreToolUse | `permissionDecision` allow, deny, ask or defer; `updatedInput` (replaces the whole input); `additionalContext`. Precedence is deny > defer > ask > allow. |
| PostToolUse | `decision: "block"` adds a reason beside the result; `additionalContext`; `updatedToolOutput`. Cannot undo. |
| PostToolBatch | `additionalContext`; block stops the loop. |
| UserPromptSubmit | Block the prompt; `additionalContext` or plain stdout. Cannot rewrite the prompt. |
| Stop, SubagentStop | `decision: "block"` with a reason, or `additionalContext`, continues the turn. |
| SessionStart, SubagentStart | Context only. |
| PreCompact | Block; stdout becomes summary instructions. |
| SessionEnd, PostCompact, Notification | Side effects only. |
| Any event | `continue: false` stops Claude entirely. |

### Exit codes, timeouts, caps (documented)

- **Exit codes:** 0 is success and JSON on stdout is applied. 2 blocks on blocking events, with stderr as the reason. Any other code is a non-blocking error and the action proceeds.
- **Fail-open by default:** a crashed, missing or timed-out hook lets the action through unless `"onFailure": "block"` is set (v2.1.295 or later). `onFailure` has no effect on Stop, SubagentStop, TaskCompleted, TeammateIdle or async hooks.
- **Timeouts:** 600 s for command, http and mcp_tool; 30 s for prompt; 60 s for agent. The default drops to 30 s on UserPromptSubmit. SessionEnd hooks share 1.5 s, raisable to 60 s.
- **Stop block cap:** after 8 consecutive continuations Claude Code overrides the next block. The count resets when Claude calls a tool. `CLAUDE_CODE_STOP_HOOK_BLOCK_CAP` raises it.
- **Output cap:** `additionalContext`, `systemMessage` and plain stdout are each capped at 10,000 characters. Overflow is saved to a file and replaced with a path and a 2,000-character preview. There is no setting to raise it.
- **Wording:** injected text should be factual statements. Imperative "system command" phrasing can trigger prompt-injection defenses.
- **Parallelism:** matching hooks run in parallel. At most 12 prompt or agent hooks run at once.

### Transcripts

- **Location (executed):** `~/.claude/projects/<cwd with separators replaced by dashes>/<session-id>.jsonl`.
- **Format (executed):** JSONL, one object per line. Line types include `user`, `assistant`, `system`, `attachment`. Tool calls are `tool_use` blocks in assistant messages. Results are `tool_result` blocks on user lines that also carry the structured `toolUseResult`.
- **Subagents (executed):** `<session-id>/subagents/agent-<id>.jsonl` with a sibling `agent-<id>.meta.json` holding `agentType`, `toolUseId`, `spawnDepth` and `model`. The docs confirm the nested `subagents/` folder and `agent_transcript_path`.
- **Lag (documented):** the transcript is written asynchronously and may not include the current turn's latest messages when a hook fires. Use `last_assistant_message` for the final text.
- **Stability:** unknown. The docs make no stability promise, and the local files hold many undocumented line types and versions 2.1.149 through 2.1.339.

### Blind spots that matter for claim checking (documented)

- `@file` mentions insert file contents with no tool call, so no hook fires. `CLAUDE_CODE_DISABLE_FILE_MENTIONS=1` turns this off, but it is ignored in project settings.
- Reads through Bash (`cat`, `sed`, `head`, `grep`) show a hook only the command string and stdout. There is no line-count metadata.
- Tool calls rejected by input validation fire neither PreToolUse nor PostToolUseFailure.
- A PostToolUse hook matching `Edit|Write` does not fire when Bash rewrites a file.
- Stop does not fire on a user interrupt. API errors fire StopFailure instead.
- Hooks do fire inside subagents with the same configuration, which is the path to seeing subagent actions live.

### Native Windows and WSL2

- **Shell (documented):** a shell-form command runs in Git Bash, or in PowerShell when Git Bash is absent. `"shell": "powershell"` forces PowerShell. Exec form (`command` plus `args`) spawns with no shell and needs a real `.exe`.
- **Failure rule without Git Bash (documented):** a shell-form PreToolUse hook with `onFailure` unset that exits with anything other than 0 or 2 blocks the call.
- **Paths (documented):** `tool_input.file_path` arrives with backslashes. Normalize before matching.
- **Shell tool (documented):** on Windows without Git Bash the Bash tool is not registered and Claude uses the PowerShell tool. A matcher must be `Bash|PowerShell`.
- **Current project hooks (inferred):** the shell-form `python3 -c "..."` registrations depend on which shell runs them and on `python3` resolving. Exec form (`"command": "python3", "args": [...]`) would remove the shell dependency.
- **WSL2 (inferred):** behaves as Linux. I found no WSL-specific statement in the hooks pages.

## 3. Codex CLI

### Events and handlers (documented)

Codex has hooks, on by default (`[features] hooks`). The events are SessionStart, SessionEnd, UserPromptSubmit, PreToolUse, PermissionRequest, PostToolUse, PreCompact, PostCompact, SubagentStart, SubagentStop, Stop, Interrupt, PreModelRequest and PostModelRequest. The last two are diagnostic only.

- **Handlers:** `command` and `mcp_tool` only. "`prompt` and `agent` handlers are parsed but skipped."
- **Config:** `.codex/hooks.json` in a trusted project, or `[hooks]` in `config.toml`. User and system layers also exist.
- **Concurrency:** matching hooks run concurrently.
- **Trust gate:** a non-managed hook must be reviewed and trusted through `/hooks`. Trust is recorded against the hook's hash, so "new or changed hooks are marked for review and skipped until trusted". A framework upgrade that changes a hook command therefore silently disables it until the operator re-trusts it. Managed hooks in `requirements.toml` are trusted by policy. `--dangerously-bypass-hook-trust` exists for automation.

### Payloads (documented)

- **Common fields:** `session_id` (subagent hooks use the parent's), `transcript_path` (nullable), `cwd`, `hook_event_name`, `model`, `turn_id`, `permission_mode`.
- **PreToolUse and PostToolUse:** `tool_name`, `tool_use_id`, `tool_input`, and for Post `tool_response`.
  - Bash and `apply_patch` put everything in `tool_input.command`.
  - MCP and other function tools send their arguments.
  - The main-branch schema also lists optional `agent_id`, `agent_type`, `parent_tool_use_id`, `workspace_cwd`. The docs warn main may be ahead of the release.
- **Stop:** `stop_hook_active`, `last_assistant_message`.
- **SubagentStop:** adds `agent_id`, `agent_type`, `agent_transcript_path`.
- **UserPromptSubmit:** `prompt`.

### Tool coverage (documented)

- Hooked: shell and `exec_command` (matched as `Bash`), `apply_patch` (matched as `apply_patch`, `Edit` or `Write`), MCP tools, other local function tools, and `spawn_agent` (also matches `Agent`).
- Not hooked: hosted tools such as WebSearch.
- Calls nested inside code mode are hooked.
- The docs say: "Treat tool hooks as a useful guardrail, not a complete enforcement boundary."
- Codex has no Read, Grep or Glob tool. Executed: local rollouts show reads as `exec_command` shell commands, mostly issued from a code-mode `exec` JavaScript cell, plus `apply_patch` and MCP calls. A whole-versus-partial read can only be judged by parsing the command, except for MCP reads such as `mcp__wavefoundry__code_read`, where arguments are structured.

### Powers (documented)

| Event | Powers |
| --- | --- |
| PreToolUse | Deny (`permissionDecision: "deny"`, legacy `decision: "block"`, or exit 2); `updatedInput` with allow; `additionalContext`. `ask` is not supported. Unsupported fields fail the hook and the call continues. |
| PostToolUse | `decision: "block"` or exit 2 replaces the tool result with the hook's feedback; `additionalContext`; `continue: false`. |
| UserPromptSubmit | Block; `additionalContext` or plain stdout. |
| Stop, SubagentStop | `decision: "block"` with a reason creates a continuation prompt from the reason. Stdout must be JSON on exit 0. |
| SessionStart, SubagentStart | Context only. |

- **Stop block cap:** unknown. None is documented. `stop_hook_active` is the only guard.
- **Timeouts:** 600 s default. SessionEnd and Interrupt default to 1 s, with a 3 s maximum.
- **Output cap:** about 2,500 tokens per model-visible hook message, then spilled to a temp file with a preview. `additionalContextLimit` on the handler changes this for `additionalContext` only.
- **Background hooks:** `async: true` hooks cannot block.

### Session log

- **Location (executed):** `~/.codex/sessions/YYYY/MM/DD/rollout-<timestamp>-<uuid>.jsonl`.
- **Format (executed):** each line is `{timestamp, ordinal, type, payload}`. Types include `session_meta`, `turn_context`, `response_item`, `event_msg`, `compacted`.
  - `response_item` covers `function_call`, `custom_tool_call` and their outputs.
  - `event_msg` covers `item_completed`, `task_started`, and `task_complete` with `last_agent_message`.
  - `item_completed` items include:
    - `CommandExecution {command, cwd, parsed_cmd[{type, cmd, name, path}], aggregated_output, exit_code, duration}`
    - `McpToolCall {server, tool, arguments, result}`
    - `FileChange {changes}`
    - `SubAgentActivity {agent_thread_id, agent_path}`
    - `HookPrompt {fragments[{text, hookRunId}]}`
  - `parsed_cmd` is Codex's own classification of a shell command with a path. It is a possible aid for read detection, but it is unstudied.
- **Stability (documented):** "the transcript format isn't a stable interface for hooks and may change over time".

### Stop-like review today

- The only Codex end-of-turn mechanism is a `command` Stop hook returning `decision: "block"`. This is what `.codex/hooks.json` does now (executed read).
- An LLM reviewer at Stop must be launched by the command hook itself, since `prompt` and `agent` handlers are skipped (documented).
- `codex review` and `codex exec` exist as non-interactive entry points (executed, help only).

### Windows

- **Documented:** `hooks.json` is at `%USERPROFILE%\.codex\hooks.json` and `%ProgramData%\OpenAI\Codex\hooks.json`. `commandWindows` overrides the command on Windows. The native Windows agent runs commands in PowerShell. WSL2 is a supported alternative using Linux behavior.
- **Unknown:** which shell executes a hook `command` on native Windows, and the path form in `cwd` and `transcript_path`. The hooks page does not say.

## 4. Capability table

| Capability needed | Claude Code 2.1.341 | Codex CLI 0.174.0 |
| --- | --- | --- |
| See tool calls with full inputs before they run | Yes. PreToolUse for all built-in and MCP tools (documented). Gaps: `@file` mentions, validation-rejected calls. | Yes for shell, `apply_patch`, MCP and local function tools (documented). Not hosted tools; "not a complete enforcement boundary". |
| See results after they run | Yes. PostToolUse structured `tool_response`, PostToolUseFailure `error`, PostToolBatch serialized results (documented). | Yes. PostToolUse `tool_response` (documented). Fires for failed Bash too. |
| Whole-file versus partial read | Read tool: `offset` and `limit` in input (documented); `numLines`, `startLine`, `totalLines` in the result (executed in transcripts, inferred for the hook payload). Reads through Bash: command text only. | No read tool. Shell command text only, or structured arguments for MCP reads. `parsed_cmd` in rollouts is an unstudied aid (executed shape only). |
| See subagent actions | Yes. Tool hooks fire inside subagents with `agent_id` and `agent_type`; SubagentStop gives `agent_transcript_path`; PostToolUse on Agent gives `totalToolUseCount` (documented). Subagent transcript files exist (executed). | Partly. SubagentStart and SubagentStop with `agent_transcript_path` (documented). `agent_id` on tool hooks appears only in the main-branch schema; in 0.174.0 unknown. |
| Block or redirect before an edit | Yes. Deny, ask, `updatedInput`, exit 2 (documented). Fails open unless `onFailure: "block"`. | Yes. Deny and `updatedInput` on `apply_patch` and Bash (documented). No `ask`. Fails open. |
| Inject guidance at prompt time | Yes. UserPromptSubmit and SessionStart `additionalContext`, 10,000-character cap (documented). | Yes. UserPromptSubmit and SessionStart `additionalContext`, about 2,500 tokens by default, adjustable (documented). |
| Review at stop | Yes. Stop and SubagentStop with command, prompt or agent handlers; cap of 8 consecutive blocks; not on interrupt; transcript may lag (documented). | Yes, command or `mcp_tool` only. Block creates a continuation prompt (documented). Block cap unknown. |
| Hook survives a change to its command | Yes after workspace trust; `-p` treats the folder as trusted (documented). | No. A changed hook is skipped until re-trusted in `/hooks` (documented). |
| Native Windows | Git Bash or PowerShell; exec form avoids the shell; backslash paths; `Bash\|PowerShell` matcher (documented). | `commandWindows` and Windows config paths (documented). Hook shell unknown. |

## 5. What remains unproven and should be probed before design is fixed

1. Capture real PostToolUse payloads on Claude Code for Read (whole, partial, and limit-truncated), Grep, Glob and an MCP read, to turn the inferred Read shape into executed evidence. A throwaway `claude -p` run with a logging hook in a scratch directory would do it. I did not run one because it starts a model session.
2. Capture Codex PreToolUse and PostToolUse payloads under code mode on 0.174.0, to confirm that nested `exec_command` calls reach hooks and whether `agent_id` is present.
3. Determine the Codex Stop continuation limit, and the shell and path forms for hooks on native Windows. Neither is documented.
4. Confirm on a Windows machine which shell runs the current shell-form `python3 -c` hooks on both hosts.

Downloaded doc copies used for this report are in `<scratchpad>/docs` (temporary).