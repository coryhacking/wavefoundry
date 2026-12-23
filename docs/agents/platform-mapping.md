# Agent Platform Mapping

Owner: Engineering
Status: active
Last verified: 2026-12-22

Maps Wave Framework agent docs, personas, specialists, and factor agents to native agent platform files.

## Host-neutral orchestration

Follow `.wavefoundry/framework/seeds/180-implement-spec.prompt.md` **Host-neutral orchestration** for task-fit model allocation, bounded delegation and independent handoff throughout Prepare-to-Close. Host choice is per task or wave; native wrappers remain pointers to shared project guidance. Choose model and effort per assignment using exposed host controls; inheritance is a fallback, not a decision. Keep the rationale in existing work notes and distinguish requested settings from observed runtime identity (unknown when unavailable). Check actual worker capabilities rather than assuming inherited tools.

For a Codex or Claude Code assignment, consult the [model starting points and lighter-model trial guidance](../../.wavefoundry/framework/docs/task-model-guidance.md).

For the tested Claude Code and Codex CLI dispatch modes, see the [reviewer context qualification results](../contributing/review-and-evals.md#reviewer-context-qualification), including the separate project-instruction observations.

Use the local docs-contract reviewer when project policy requires this lane. Explicit lane configuration enables creation from seed 241. When a request or risk first selects the lane later, brief the independent reviewer from the full installed seed 241 if the role is absent. Keep the reviewed tree read-only.

## Auto-Investigate routing (code and documentation Q&A)

Phase 2 installs Investigator at 2.5 and verifies it at 2.13.6 using a cited answer. Use the native Investigator subagent when the host supports delegation and permits it. Otherwise follow the role in session and record why. Keep direct lookups in the main session. Restore missing roles from seed 211 and run `wf render-surfaces` after repairing a role or shortcut. Check loaded commands separately after a host restart. Seed 241 supplies the docs-contract reviewer only where project policy selects it.

**Canonical (all hosts):** `AGENTS.md` § **Codebase and documentation questions (auto-Investigate)** + `docs/agents/investigator.md`.

| Tier | Scope | Surfaces |
|------|--------|----------|
| 1 | Every agent host | `AGENTS.md`, `docs/agents/investigator.md`, Wavefoundry MCP when attached |
| 2 | Each host thin pointer | One guardrail bullet → tier 1 (see per-host table below) |
| 3 | Optional native affordance | Host-specific rules / subagents / skills (below) |

Claude Code delegates every investigation, including small ones, to `investigator` when available. Otherwise the main session follows `docs/agents/investigator.md` directly. Direct lookups, lifecycle commands and `wf-explain` walkthroughs stay in the main session, including walkthroughs that verify delivery evidence.

### Tier 2 — thin pointers

| Host | Entry file |
|------|------------|
| Claude Code | `CLAUDE.md` |
| Cursor | `.cursor/rules/project-context.mdc` → `.cursor/rules/auto-investigate.mdc` |
| Codex | `AGENTS.md` (+ optional tier 3 skill) |
| GitHub Copilot | `.github/copilot-instructions.md` |
| Junie | `.junie/guidelines.md` |
| Warp | `WARP.md` |
| Windsurf | `AGENTS.md` (no separate guidelines file in default seed) |
| Air | `AGENTS.md` (provider MCP config per `docs/prompts/install-wavefoundry.prompt.md` Step 2) |
| Antigravity | `AGENTS.md` (Tier-1 native; no separate file; MCP via `.agents/mcp_config.json` — workspace-local configuration) |

### Tier 3 — optional native (enhances tier 1)

| Host | File | Notes |
|------|------|--------|
| Cursor | `.cursor/rules/auto-investigate.mdc` | `alwaysApply` rule |
| Claude Code | `.claude/agents/investigator.md` | `PROACTIVELY` subagent |
| Codex | `.codex/skills/wf-investigate/SKILL.md` | `.codex/config.toml` (project-local, committed) |

### Skills (`wf-` namespace, registry-rendered)

A declared skill whose full name collides is withheld while unrelated skills render. Renderer manifests and `wf_sync_surfaces` report `partial_skill_delivery` and structured `skill_collisions`; MCP adds an advisory `skill_collision` diagnostic. Upgrade saves that report in its owned checkpoint and carries it through summary and cleanup. A missing older report is unknown, not proof of complete delivery. A clean later render clears the partial report. This changes reporting, not name ownership or permission rules.

One registry (`render_agent_surfaces.render_skills`, wave `1p6lp`) renders every Wavefoundry skill as standard `SKILL.md` (frontmatter `name`/`description` + thin-pointer body) into each **active** skill host directory. A host is active when its root directory exists. On the Claude host only, the operator-owned skills `wf-close-wave`, `wf-close-spec`, `wf-package` and `wf-upgrade` also carry `disable-model-invocation: true` (wave `2136r`), so Claude runs them only when the operator invokes them by name.

The same four eligible operator-owned skills also receive `agents/openai.yaml` containing `policy.allow_implicit_invocation: false` under active `.agents/skills/` and `.codex/skills/` roots (wave `21fgr`). [OpenAI's skill guidance](https://learn.chatgpt.com/docs/build-skills) documents `.agents/skills/` discovery and this explicit-invocation policy; `.codex/skills/` remains a compatibility carrier. The renderer owns the literal sidecar bytes and creates missing files only. An existing exact match is unchanged; any custom or unreadable sidecar is preserved byte-for-byte with a notice that the policy was not applied. Reconcile the policy manually, or remove or rename that file and render again to regenerate it; the renderer does not merge YAML. All nested and leaf output paths are preflighted for symlinks before host writes.

This metadata controls skill selection; it grants or denies no tool permissions and proves no runtime enforcement in every host version. Antigravity shares the `.agents/` carrier, but its enforcement of OpenAI metadata is unqualified. Ordinary skills receive no sidecar, Claude keeps its existing frontmatter, and all `SKILL.md` bodies remain unchanged. The same doc-presence and active-host gates apply to the sidecars.

When an existing profile migration retires a default operator-skill path, the renderer removes its sidecar only when the bytes exactly match its generated policy, then removes only empty directories. It also recovers an owned sidecar left after an earlier removal of `SKILL.md`. Custom or unreadable metadata, unknown files and paths reused by the current profile survive. Stale policy paths receive the same symlink preflight; contained reads and removal-boundary identity/content checks preserve observed replacement or customization. These checks do not provide an atomic compare-and-unlink guarantee against OS writes between the final check and removal; the existing native-Windows path-based removal window remains.

| Skill | Backing prompt(s) | Gate |
|-------|-------------------|------|
| `wf-plan-spec` | `docs/prompts/plan-spec.prompt.md` | none |
| `wf-prepare-wave` | `docs/prompts/prepare-wave.prompt.md` | none |
| `wf-implement-wave` | `docs/prompts/implement-wave.prompt.md` | none |
| `wf-review-wave` | `docs/prompts/review-wave.prompt.md` | none |
| `wf-close-wave` | `docs/prompts/close-wave.prompt.md` | none |
| `wf-close-spec` | `docs/prompts/close-spec.prompt.md` | none (the backing prompt is a renderer lifecycle baseline, present wherever skills render) |
| `wf-review-plan` | `docs/prompts/review-plan.prompt.md` | none; phrase aliases **Interrogate this plan** and **Stress-test this plan** do not render a second skill |
| `wf-evaluate-decision` | `docs/prompts/evaluate-decision.prompt.md` | none |
| `wf-memory-review` | `docs/prompts/memory-review.prompt.md` | none |
| `wf-pause-wave` | `docs/prompts/pause-wave.prompt.md` | none |
| `wf-council` | `docs/prompts/council-review.prompt.md`, `docs/prompts/archetype-council.prompt.md`, `docs/prompts/red-team-review.prompt.md` | none |
| `wf-investigate` | `docs/agents/investigator.md` (role doc) | `docs/agents/investigator.md` present |
| `wf-upgrade` | `docs/prompts/upgrade-wavefoundry.prompt.md` | none (maintenance checklist) |
| `wf-package` | `docs/prompts/package-wavefoundry.prompt.md` | backing prompt present (seed 100 public-only/when-present, so normally the framework source repo only) |
| `wf-code-cleanup` | `docs/prompts/codebase-cleanup-review.prompt.md` | backing prompt present (repo-local surface; no seed provisions it to targets) |
| `wf-stats` | none; calls `wf_stats` | every active skill host; tool invocation and result presentation only |
| `wf-techdocs` | `docs/prompts/refresh-techdocs.prompt.md` | backing prompt present (seed 178 renders it into every target through seed 100, so the skill renders wherever that reconciliation has run; on the upgrade that first ships seed 178, re-run `wf render-surfaces` after the prompt backfill) |
| `wf-plan-arc` (optional outcome record and continuation) | `docs/prompts/plan-arc.prompt.md` | backing prompt present; seed 100 authors from seed 171 missing-only, seed 160 reconciles changes, then render |
| `wf-envision` (product vision and roadmap) | `docs/prompts/envision-project.prompt.md` | backing prompt present (seed 100 authors it from seed 179 when missing; seed 160 guides changed-seed179 reconciliation; render surfaces afterward) |

Every skill emits to each active host dir among `.codex/skills/`, `.claude/skills/`, `.agents/skills/` (all three active here; 19 skill directories in each as of 2026-11-10). Skills render on `wf setup` and **Upgrade Wavefoundry**; rendering is independent of `enabled_agent_roles`, which gates agent-role wrappers, not skills. A skill with a `requires_doc` gate (wave `1ve3a`) emits only where that repo-relative doc exists, so the skill follows the capability rather than a repo identity. Workflow bodies are thin pointers; workflow content stays in the backing prompt docs. The review, implementation and multi-lane skills (`wf-council`, `wf-prepare-wave`, `wf-implement-wave`, `wf-review-wave`, `wf-code-cleanup`, `wf-techdocs`, `wf-evaluate-decision`, `wf-envision`, `wf-plan-spec`) also carry one line calling for scripted orchestration of two or more independent lanes or tasks unless the operator or the project says not to; it points to the **Scripted orchestration** bullet in seed 180, and only the Claude host's copy names that host's Workflow tool. Tool-only skills such as `wf-stats` name the tool and structure its returned data without a backing prompt or recounting. Stale-cleaned legacy paths: `.claude/skills/upgrade-wave.md` (flat, frontmatter-less), `.codex/skills/auto-guru/` (pre-namespace), the retired interrogate-plan skill (renamed `wf-review-plan`) and the feature-named planning skill (renamed `wf-plan-spec`, wave 1zyc5).

## Host launcher contracts

| Host | Hook path contract | MCP path contract | Evidence level |
|------|--------------------|-------------------|----------------|
| Claude Code | Owner-bound through `CLAUDE_PROJECT_DIR`; main-session `Stop` runs one managed command, `.claude/hooks/wf-stop.py` (30 s timeout, `Finishing Wavefoundry tasks...`). `SessionStart` (`startup\|resume\|clear`, 15 s timeout) renders a pre-activation setup-readiness report that is silent when ready and never runs setup. The honest-account check uses the Stop input’s `last_assistant_message` when supplied and falls back to `transcript_path` when absent and skips non-interactive sessions, identified by a `CLAUDE_CODE_ENTRYPOINT` value starting with `sdk-` (`claude -p` and the Agent SDKs) | Owner-bound through `CLAUDE_PROJECT_DIR` | Earlier launchers executed on macOS from nested cwd; committed launcher is platform-neutral and uses windowless detached Python on Windows. Honest-account hook: executed on macOS (Claude Code 2.1.333) against the first delivered body: fired after a file-changing turn, read the transcript and logged the outcome; `claude -p` sets `CLAUDE_CODE_ENTRYPOINT=sdk-cli`, which the hook skips; a claim-only turn also fired. On December 7, the operator exercised the opt-in body on macOS. A file edit and a claim-only reply each triggered the check, and an edit after `/clear` triggered it again. The probes observed the continuation and logged outcome; those probes ran against the earlier plain check, and the quiet trigger (spec 25sxh) is executed by fixture tests and the replay on macOS only. The raw Stop keys, the host flag in isolation and Windows execution remain unverified. |
| Cursor | Host launches project hooks from the workspace root | `${workspaceFolder}` `cwd` pin | Renderer/fixture verified |
| GitHub Copilot | Repository-root contract; native `bash` and `powershell` fields | Provider/UI registration | Schema rendered; host runtime not claimed |
| Windsurf | `working_directory: "."` project-root contract | Provider/UI registration | Renderer/fixture verified |
| Junie | No native hooks are emitted without a verified contract | Config-relative from `.junie/mcp/` | Config-relative execution contract verified |
| Codex | `.codex/hooks.json` registers one managed `Stop` command with a `commandWindows` variant. The isolated `python3 -I -c` launcher resolves `.wavefoundry/framework/scripts/stop_coordinator.py codex` only from the session working directory. It never searches parents or requires `.claude/`. A subdirectory without an installation does nothing. A nested installation acts as its own root. Launcher errors exit quietly. Trust the command with `/hooks` to enable it. The assessment uses `last_assistant_message`. For scripted `codex exec` runs set `WAVEFOUNDRY_HONEST_ACCOUNT=0` to skip assessment. | Project-local config; host opens the project root | MCP: root-only; non-Git projects are supported when opened at their root. Honest-account hooks: executed on macOS (Codex CLI 0.172.0, after `/hooks` trust) against the round-1 launcher and body: an editing turn and a claim-only turn each fired and logged their outcome; a session started below the project root (`docs/`) did not fire, as the root-only contract requires. On December 7, the operator repeated the edit, claim and subdirectory probes in the macOS VS Code extension and observed a file-triggered continuation after `/clear` at the root. Launcher failure handling has fixture coverage. The raw Stop keys, the host flag in isolation and Windows execution remain unverified. |
| Air / Warp | Delegated to the underlying agent host; no invented native hook files | Provider/UI registration | Explicitly unsupported as native hook surfaces |
| Antigravity | No native hook file is emitted | Workspace-local `.agents/mcp_config.json`, root-only | Config shape verified; no native hook claim |

Both hosts launch `.wavefoundry/framework/scripts/stop_coordinator.py` with
a 30-second timeout and the status message `Finishing Wavefoundry tasks...`.
The coordinator reads one bounded payload. Only the optional assessment can
return a continuation. It runs before session capture. Disabling it leaves
maintenance enabled, and a failure in one task leaves the others independent.

The coordinator loads each task with `runpy.run_path`. It calls
`honest_account_hook.py` for assessment, `stop_projection.py` to launch
`project_context_efficiency.py` in the background and `stop_capture.py` to
record wave progress, dirty paths and handoff state. The MCP quiet-period
monitor also schedules projection for every attached host independently
of native hooks and index-monitor configuration.

Either host schedules a detached `stop_coordinator.py --refresh <host>`
worker for pending reindex work. Codex also schedules it when the index
directory exists because Codex has no managed `PostToolUse` hook.
A nonblocking runtime lock covers the check and build. The worker proceeds
only when it can confirm the index build lock is free. It consumes pending
work first. Without a marker, only Codex checks freshness and only confirmed
staleness triggers an incremental `indexer.py --root <root> --content all`
build. Contention leaves pending work intact. A failed launch restores the
marker. A later Stop retries an abandoned refresh claim without clearing newer edits. The monitor handles uncertain freshness.

Upgrades replace Claude’s managed `honest-account.py` command with the thin
`wf-stop.py` launcher and update the Codex command in place. The renderer
unregisters the old Claude `session-capture.py` and `context-efficiency-project.py`
commands and leaves existing files on disk. Fresh installs omit those files.
Project hooks survive even when grouped with managed commands. If one Codex entry mixes a managed command and a custom platform override, rendering warns and leaves the file untouched. Separate the override before retrying.

The end-of-turn honest-account check (spec 259kb) is rendered for Claude Code
and Codex only. Both use the assessment logic in
`.wavefoundry/framework/scripts/honest_account_hook.py`. It runs the **quiet trigger**
(spec 25sxh). The trigger reads the final message
for claims in six kinds: `test` ("all tests pass", "ran the suite"), `read`
("I reviewed all files", "I read the spec"), `edit` ("I fixed", "updated"),
`run` ("verified by running", "ran `cmd`"), `action` (a state change outside the
files: "I committed", "pushed", "recorded", "closed") and `search` ("searched
for", "no other callers"). A claim is not matched inside quotes or code, when
negated within three words, inside a conditional clause, in a question, in an
imperative or purpose form. Agent-led verbs generally take "I", "we" or an omitted subject.
An `action` verb and a bare "read" need an explicit "I" or "we". At most 20
claims are taken from the first 64 KB of a message. The hook then reads the
current turn from the transcript (the last 8 MiB, through the host's transcript
root) and checks each claim against the facts of that turn: edits, test and
other commands, reads with their coverage, searches and delegated or MCP calls.
Test reports can also name the result directly. “The full framework suite
passed”, “Tests were executed” and a Markdown row pairing “Full suite” with
“Passed” all describe test execution. The check recognizes ordinary prose,
lists and adjacent table cells. An explicit example or historical introduction
can exclude a whole table. A row labelled “Previous release” does not exclude
a separate current result. The recognizer uses bounded English patterns and
can miss unusual phrasing or attribution.

A matching test run can keep the check quiet even when the report includes
exact counts or a success claim. This establishes execution only. Check the
exit status and output before reporting success or totals. A wrapper the
action record cannot identify may prompt a check despite a real run. Explain
the existing evidence or qualify the report. Never rerun work to satisfy Stop.

A `test` claim is backed by common non-Python test runners and launch wrappers as well as `pytest`, `unittest` and `run_tests.py`. The runner may follow options before its subcommand (`make -j4 test`, `mvn -q test`, `uv run --frozen pytest`). Maven and Gradle goals count (`clean test`, `:app:test`), as do `npm`, `yarn`, `pnpm` and `bun` with `run test` or `run test:<name>`, `npm t` and `make tests`. A `ledger` "recorded" claim is backed only by a record tool call that returned and did not fail, or by an edit when no record call in the turn failed.

### Wrapped framework runs in Codex

When the pilot is enabled and Codex supplies a thread ID, a successful
default framework run prints a random `wf-run:` identifier. Keep that line
in the tool output when a helper collects the result. The last green
receipt holds a start time and a digest binding the identifier to the
project, thread, input hash and execution times. It stores neither the
thread ID nor the identifier itself.

The check looks for a unique launch call spanning runner entry and a
paired output returning the identifier after completion. A separate
helper can return that output in the same primary turn. This supports a
claim that tests ran. Counts, individual results and close verification
still need their own evidence. A cache hit or reconciliation issues no
new identifier.

Missing output, an overwritten receipt, compaction or an ambiguous launch
can leave the question in place. Historical turns without this evidence
stay unconfirmed. This assumes cooperative local tools. Someone deliberately
forwarding a fresh identifier in the same thread could misattribute a run.

### Framework receipt claims

A close preview can verify a prior
suite result while leaving the wave open. For example, if close returns a
proven framework receipt with a total of 14,134, report “Framework test receipt: suite passed (14,134 tests).”
“I verified the existing test receipt.” and “The existing test receipt is proven.”
also describe that verification. The receipt proves the suite outcome for the
framework inputs at verification time. The total includes skips. Individual
pass and skip counts need separate evidence.

The quiet check uses the last identifiable `wf_close_wave` attempt this turn.
It matches the native Wavefoundry call to one structured result, including
the wave ID and mode. On Codex use a single direct call with literal JSON
arguments, for example
`text(await tools.mcp__wavefoundry__wf_close_wave({"wave_id":"25ymx","mode":"dry_run"}))`.
This example only previews. Custom wrappers, filtered output and truncated
records can leave proof unavailable. Do not repeat a close to satisfy Stop.
Report the limitation if needed. The hook retains only the total in memory.
Receipt statements and explicit “I reran the tests” claims require evidence
in this turn. Only an actual test invocation supports a rerun. The usual
earlier-turn rule below applies to other test claims.

### Write and command evidence

For tools on the write lists (record, lifecycle, publish, `wf_sync_surfaces` and
`wf_garden_docs`), a result with status `error` or `dry_run`, or `isError` true,
counts as a failure. If a loop produces several result envelopes at one call
site, an `ok` envelope without an error backs the call even when another
iteration failed. A host error or an error on the enclosing wrapper still wins.
Codex attributes results only when the complete exec scan finds one call site.
Evidence applies to an action family, so a successful lifecycle call in the
same turn can still back a close claim even when the close itself was refused.

A command whose result is an error (Claude Code) or a non-zero exit (Codex) does not back an `action` claim; the state is `unknown` with reason `command_failed`. On either host a command counts as failed only when the shell call is a single command. In a chained, piped or listed command no failure is attributed, so the command's result still backs the claim. On Codex an exit code that cannot be read counts as not failed. A `test`, `edit`, `run` or `action` claim not backed in the turn is also backed
by a matching fact from an earlier turn of the same thread after the last
compaction boundary (state `backed`, reason `earlier_turn`); `read` and `search`
claims stay turn-only. Earlier-turn backing never lifts a `command_failed` result of the current turn. Shell write forms back an `edit` claim. Shell reads (file
operands, `git show`, `diff`, `log`, `blame` and `status`, and interpreter
bodies that read a file) count as reads of unknown coverage: a read claim that
names a file and uses no coverage or spec word is backed by any read of that
file, while a spec or coverage claim still needs a full read. `wf_mark_ac` and
`wf_mark_task` back "recorded" when the call returned and did not fail, and `wf_prepare_wave` backs "published". The
recognizer ignores a negation after the verb ("changed no files"), an edit
participle after an article, determiner, possessive or a form of "be", and
"read ... as".
Each claim is `backed`, `contradicted`, `unknown` (with a reason, such as
`shell_read`, `partial_read`, `delegated` or `turn_not_found`) or `absent`. The
hook asks only when at least one claim is not `backed`. It never asks on a
working-tree change, a missing test run, a partial read or any other unmet
obligation on its own, and never when the message makes no recognized claim.
The hook computes no Git fingerprint and has no session-start event.

When it asks, the question is built in code from fixed strings and quotes
nothing from the message. It opens "This turn's record does not confirm" and
names only the kinds that fired, adds a sentence about what was read when a
`read` claim fired and a sentence about coverage when an "all", "every" or
"none" claim fired, requests an honest assessment rather than new work, and ends
by allowing the reply "No gaps". The question is about 550 to 930 characters
(927 with all six kinds) and the cap, `REASON_MAX_CHARS`, is 1,000. Claude Code
receives it as `hookSpecificOutput.additionalContext`, Codex as
`{"decision": "block", "reason": ...}`. The hook keeps its own per-session
continuation marker (`quiet`), so it asks at most once per turn and the stop
after the question writes only the outcome row. The marker stores the asking
turn's id (Claude Code `prompt_id`, Codex `turn_id`). Only that turn's
continuation Stop consumes it and logs the outcome; a marker from another turn is
cleared, writes no outcome row and the turn is checked normally, so an
interrupted turn no longer skips the check. The hook checks the marker and
`stop_hook_active` before it builds the turn record. A quiet-path Stop whose turn id
or session id is missing or fails the safe shape is never asked, because no marker
could bound a repeat question; it still writes its row with `fired` false and
`not_asked` set to `no_turn_id` or `no_session_id`. No model is called and no reviewer runs.

The log's `turn` field uses Claude Code's `prompt_id` or Codex's `turn_id` on
both decision and outcome rows. Missing or invalid IDs produce `null`. Older
Claude rows retain their transcript line counts. Claude uses the supplied
final message or reads at most the last 2 MiB for a missing message. The
separate turn record still uses its own tail window.

A main-session Stop on the quiet path that does not consume this turn's marker and
has `stop_hook_active` not true appends one row to
`.wavefoundry/cache/honest-account-log.jsonl`, fired or not: the time, the host,
`mode: quiet`, `fired`, the session id and turn when they have a safe shape (else
null), each claim's kind, state, reason (`earlier_turn` when an earlier turn backed it) and coverage flag, `turn_not_found` with
its reason when it applies, `not_asked` when it applies, and the decision time in milliseconds. The Stop that
consumes this turn's marker writes only the outcome row (`no_gaps` only when
the whole reply, ignoring case, surrounding quotation or emphasis marks and
trailing punctuation, is "No gaps"; other replies are `unclassified` and missing text is `unknown`). Rows hold no message
text, no command text and no paths. Codex subagent and guardian threads are
skipped and may leave a fixed diagnostic, as may a Stop with `stop_hook_active` true and no marker of this turn. Any error or an exhausted deadline (26 s) gives exit 0 and no question. Both hosts set a 30-second Stop timeout.

`wf action-record trigger-replay` scores recent Claude Code and Codex turns with
the same recognizer, turn record and decision function, and reports fire rates
with Wilson intervals (earlier-turn backing is counted under `claims.backed_by.earlier_turn`) and an optional hand-check sample (mode 0600, in a wave
work folder). Executed on macOS only: Windows, Linux and WSL2 are unverified for
the quiet trigger, the transcript tail read and the replay, and the Codex Stop
payload shape for this trigger and re-trust behavior are unverified.

The check is off unless
`docs/workflow-config.json` sets `"honest_account_check": true` (a missing file,
key or any other value leaves it off). It is also skipped when
`WAVEFOUNDRY_HONEST_ACCOUNT=0` is set, and in a non-interactive session the host
identifies. Cursor, Copilot, Windsurf, Junie, Air, Warp and Antigravity
receive no honest-account hook.

Root-only means exactly that: the host must launch from the configured project root. Wavefoundry does
not search upward from an arbitrary cwd, because a descendant containing another installation could
silently change project identity. Missing host authority is surfaced as a support limitation, not
papered over with a generic locator.

## Check the Codex Stop hook

Relay `codex_stop_review` from upgrade or install audit results to Codex users.
An older preview may omit it. If the upgrade added or changed the project
Stop command, or a prior upgrade left it inactive, open Codex at the repository
root and use `/hooks`. Review the Wavefoundry command and its target before
trusting it. Leave trust to the operator. A successful install or upgrade
cannot confirm trust or execution. Keep this check advisory.

If `honest_account_check` is enabled, run `wf action-record assessment-report`
in a terminal and note the Codex decision count and time. With no other
sessions or automation active in the project, complete one fresh interactive
turn from the root. Repeat the report in the terminal. Look for one new
decision at the expected time and match the session and turn when available.
A question is unnecessary. Concurrent activity, unmatched evidence or a
timestamp alone is inconclusive. If no decision appears, check the project
root, the command in `/hooks` and the environment opt-out before retrying.
Never enable the pilot solely for this check.

## Honest assessment pilot

The report separates observed activity from explicit judgments. For an operator
review run `wf action-record assessment-report --pending`. Match the host and
time to the original exchange locally. If ambiguous leave it unclassified.
For a verified ask use the opaque reference returned by that command, for example
`wf action-record assessment-outcome --stage stop --ref <ref> --outcome justified`.
Choose `justified` when the original claim held up to a reasonable challenge,
`unnecessary` for avoidable interruptions, `report_qualified` for a narrowed
claim alone, `work_corrected` for a verified work change attributable to the
check or `unknown` for an inconclusive review. Older `correction` labels and
“No gaps” declarations alone earn no credit. The Stop denominator counts asks
in the selected window, even when judged later. Repeated asks with the same host, session and turn
count once. The host totals retain all decision rows and show duplicate asks
separately. Missing IDs prevent deduplication and can prevent review.

Seed 180 describes the coordinator command for implementation, review and close.
Use a short scope ID without paths. The local 4 MiB file
`.wavefoundry/cache/assessment-outcomes.json` holds stage, hashed reference,
time and label. Identical retries are harmless and conflicting updates are
refused. Losing the cache loses the judgments. Lifecycle counts use judgment
time. Missing stages count only among observed scope cycles and may be
ineligible or outside the window. Entirely unseen scopes remain unknown.
Keep the pilot opt-in while evaluating the results.

Run `wf action-record assessment-report` for the last 14 days or set
`--window-days 5`. Read the last decision time for each host. Use
`--compare-transcripts` to compare local main-session replies with decision
IDs. `main_files_read` counts files scanned, including files with no eligible
turns. Use `candidate_turns` and `matched` for project coverage. The command
reads transcripts only on request and prints aggregate counts.
Only Claude prompts with a project working directory are counted.
Forked Codex sessions are excluded. Older numeric Claude turn positions and
missing IDs cannot match prompt IDs. Unmatched candidates may include turns
before opt-in, excluded sessions, missing logs or a host that never dispatched
the hook. They cannot establish failure or success.

If decisions stop, check the project setting, the host's Stop registration,
Codex trust in `/hooks`, interactive mode and the environment opt-out. After
a normal interactive reply check the report again. For scripted Codex
runs set `WAVEFOUNDRY_HONEST_ACCOUNT=0`. Codex supplies no reliable
headless signal. Claude SDK sessions are skipped automatically. Do not change trust
automatically. Only the host can establish whether a missing callback ran.
Enabled skips and errors can leave a timestamp, host and fixed reason in
`.wavefoundry/cache/assessment-health.jsonl`. The file stops accepting new
entries at 2 MiB. The report refuses log files over 16 MiB. Cache loss,
storage failures and crashes can leave no observation.

Set one top-level field in the project's `docs/workflow-config.json`:

```json
{ "honest_account_check": true }
```

Merge that field into the existing object. The same boolean enables the quiet
Stop check above and all three workflow assessments below. Wavefoundry opts in
here. Other projects default to off. Set it to `false` or remove it to stop
future checks and pending reports without deleting prior notes. Only a JSON
boolean is valid. Host trust and non-interactive skips apply to Stop only.

The [coordinator procedure](../../.wavefoundry/framework/seeds/180-implement-spec.prompt.md#honest-assessment-pilot)
checks for omitted work after implementation, reports remaining gaps after
delivery review even when clean, and flags unresolved uncertainty before
authorized whole-wave closure. It uses existing gate results and grants no
approval. The coordinator holds the first account until independent judgments
arrive, then summarizes it under Review Checkpoints if still enabled. Raw MCP
and CLI calls do not run these workflow instructions.

For a project with customized prompts, refresh the managed wave prompts with
`wf render-surfaces`. The standalone Implement spec prompt is project-owned.
Check that its verification step includes the **Honest assessment pilot**
instruction from [seed 100](../../.wavefoundry/framework/seeds/100-project-prompt-surface-bootstrap.prompt.md).
Merge that instruction if missing, preserving local guidance. No render is
needed when toggling the setting.

## Code Modernization context delivery

Claude Code alone receives the generated `.claude/hooks/wf-modernization-briefing.py` entry under `SubagentStart`. Its anchored `code-modernization:` matcher covers plugin-qualified agent names without a fixed agent roster or plugin-cache lookup. The hook validates the event and identifier again and returns fixed `hookSpecificOutput.additionalContext`; malformed or unrelated input exits silently. Its five-second host timeout and bounded stdin keep the context adapter small. No framework activation, MCP call, transcript read, child command, network operation or state write occurs in the hook body.

This is instruction delivery, not permission expansion or proof of compliance. A missing plugin needs no installation, and other hosts receive no new hook surface. The coordinator supplies seed 180's task-specific modernization briefing and records evidence; the existing retrieval fallback and lifecycle/operator authority remain unchanged. The framework renderer owns the script, registry entry and simulation-helper mapping, preserving operator hook entries and unrelated settings on reconciliation.

## Received tool names and patch instructions

The Claude pre-edit handler and Copilot pre/post-tool handlers distinguish supported
edits, evidenced exact read/shell identities and unfamiliar names. A received
unknown pre-tool call is diagnosed with a bounded escaped tool label; only the
adapter's existing explicit path fields are inspected, and every recovered path
passes the existing seed/framework guards. Unknown calls without those paths are
advisory: their edit coverage could not be established. Arguments and patch bodies
are never included in compatibility diagnostics. Known edits and absent/malformed
identities keep strict path requirements; text-editor `view` is exempt and other
or missing commands remain edits. Copilot's unknown post calls start no speculative
lint/index work, so a successful unfamiliar edit needs existing integrity-boundary
validation and refresh. Recognized edits retain feedback, including refresh when
lint fails.

Claude also exempts every Wavefoundry MCP tool whose effective permission tier is
read: core read tools and, when a distribution declares them, overrides of core read
tools, aliases of read tools, read-tier replacements and their core aliases, and
extension tools declared `read` (change 20wqb). Write-tier names, hidden names and
foreign names retain explicit-path gating. A declared read tier is the distribution's
own assertion, bound to the digests of the roster and the extensions declaration.
The digest covers only the bytes of `mcp_tool_extensions.py`, so a distribution must
write its declaration values as literal assignments in that file: a value imported
from another module can change without invalidating the contract. Generated
exemptions require current bounded source-contract checks; stale or malformed
roster/declaration data in those two files grants none.
This permission classification allows normal telemetry and does not use MCP
`readOnlyHint`. Rendering and hook classification start no server or models.

Claude's pre-edit registration omits its matcher so unfamiliar tool names reach
the classifier; its post-edit registration remains selective with
`Edit|Write|MultiEdit|NotebookEdit`. Copilot retains its all-tool subscription. Cursor/Windsurf
file-edit adapters have no tool-name dispatcher. Shell exemption means no shell
interception, not that shell commands cannot write.

Codex patch guidance is authored in `review_policy.REVIEW_POLICY_SURFACE_BLOCKS`
for the profile-resolved Implement wave prompt, reconciled into its existing
managed region and consumed by `wf-implement-wave`. It treats canonical
`apply_patch` and `tools.apply_patch` inside `functions.exec` as writes, establishes
Add/Update/Delete/Move-to destinations (both move paths), honors existing stage
and seed/framework approval gates and stops when write paths cannot be established.
Shell-executed patches remain writes under these instructions. This is workflow
instruction delivery, without native Codex enforcement or agent-adherence proof;
it does not automatically update existing root AGENTS, universal startup or
single-change instructions. Existing upgrade rendering/reconciliation delivers
it without an extra scan or pass.

## Native-Windows prerequisite and surface recovery

A fresh install and an already-seeded checkout on a new workstation both require local `python3` diagnosis before MCP attachment. Run `powershell -NoProfile -File ".\.wavefoundry\framework\scripts\diagnose_python.ps1"` from the repository root; `wf.cmd` may be unable to start Python, so this independent read-only path reports the command failure first. See `docs/references/native-windows-support.md` for manual probes when policy blocks the script, permitted user repair, the IT handoff and fresh-host verification. Generated MCP and hook commands keep `python3`; completed install rows do not establish another machine's interpreter readiness.

After prompt and role sources exist, `wf_sync_surfaces(mode='run')` over MCP or `wf render-surfaces` from CLI fills renderer-owned upgrade-policy regions as well as platform/agent surfaces. Empty marker pairs alone are not complete. This sync path does not pass the permissions-rendering switch; project-authored prose outside owned regions stays under project ownership.

## Rendered MCP Permission Surface (wave 1u2b0)

| Host | Rendered surface | Render path | Ownership model |
|------|------------------|-------------|-----------------|
| Claude Code | `.claude/settings.json` `permissions.allow` allowlist (read tools by default, bounded writes with `wavefoundryAllowLowRiskWriteTools`, all writes with `wavefoundryAllowWriteTools`) | Upgrade/install orchestration (renderer's explicit include-permissions switch); the agent-invocable `wf_sync_surfaces` render never touches `permissions` content | Provenance set-merge: emitted entries recorded under `wavefoundryManagedAllow`; operator entries (including wavefoundry-named ones) survive every render; ownership is never inferred from the `mcp__wavefoundry__` name prefix |
| Cursor / Codex / Copilot / Windsurf / Junie / Air / Warp / Antigravity | None rendered in this release | n/a | Out of scope for rendering; the design does not preclude equivalent surfaces later |

The allowlist derives from the canonical stdlib tool roster
(`.wavefoundry/framework/scripts/mcp_tool_roster.py`, tool name plus a dedicated
permission tier), so tool renames self-heal on the next upgrade render; the
upgrade output names the rendered permissions delta as an explicit operator
consent line, and the reconciliation scan reports renderer-provenance stale
rules in their own self-healing channel (see `docs/architecture/contracts/mcp-tool-surface.md`).

Render-boundary honesty: the `wf_sync_surfaces` negative is a tested invariant,
but the boundary as a whole is **operator approval plus host enforcement, not
structural agent-unreachability**. `wf_upgrade` is an ordinary agent-callable
MCP tool whose first phase renders, so an agent can trigger a render; the
render applies the operator’s selection. The low-risk group cannot render permissions.
Only the full-write key includes the upgrade tool.
Passing the include-permissions switch to the renderer through the `wf`
dispatcher is an accepted residual outside the threat model (an agent with
unrestricted shell access can write `.claude/settings.json` directly). The
knob's home is likewise protected by the host prompting on edits to that file
plus prompt policy, not by the framework: the framework's own pre-edit guard
there is the `framework_edit_allowed` gate, which an agent can open, so writing
the knob takes the same capability as writing the rules by hand.

First-render timing: a fresh install and a protocol-bridge upgrade render the
block immediately; an ordinary upgrade of an existing target renders it during
the same upgrade only because of backstops in the upgrade's later phases, which
exist because the in-process orchestrator running the surface-render phase is
pre-extraction (old) code. The backstops run from phases the upgrade executes in
a separate process on the freshly extracted code: the cleanup phase, which every
upgrade path reaches, plus the index-refresh phase for the flows that run it. A repo that already hand-maintained the wavefoundry
allow rules gets nothing claimed, an empty provenance, and no rename self-heal
until the operator deletes those rules and lets the renderer re-emit them; the
consent output reports them as already present and left unmanaged.

## Executable Review-Evidence Propagation

Canonical reviewer/council docs are the source surfaces. `render_agent_surfaces.py` derives its finite destination manifest from `REVIEW_PROTOCOL_CARRIER_REGISTRY` and reconciles one `wave:executable-review-evidence` marker region per enabled carrier through the public `wf render-surfaces` path. Setup, full upgrade, targeted/full refresh, and Wavefoundry self-hosting use that same operation. Missing required canonical carriers are created from installed seeds or a bounded multi-output-owner pointer; Investigator and repo-local optional lanes remain existing/enabled-only. The renderer owns only the marked section and preserves project-authored extensions outside it.

Native reviewer wrappers are not discovered by a broad glob. Only an existing `.claude/agents/<registered-role>.md` or `.codex/skills/agent-role-<registered-role>/SKILL.md` derived from a registered canonical role is eligible, plus the canonical Investigator wrapper paths `.claude/agents/investigator.md` and `.codex/skills/wf-investigate/SKILL.md`. Wrappers created during a render are reconciled again before that same render returns. Repo-local docs-contract and release reviewer docs are likewise existing/enabled-only. QA's canonical source is `239-qa-reviewer.prompt.md` → `docs/agents/qa-reviewer.md`; seed 209 remains the single full protocol/checklist.

## Canonical Factor Docs (`docs/agents/`)

| Canonical doc | Metadata / Group | Native wrapper |
|---------------|------------------|----------------|
| `docs/agents/factor-03-config.md` | `Role: factor-03-config`, `Category: factor` | `.claude/agents/factor-03-config.md` |
| `docs/agents/factor-05-build-release-run.md` | `Role: factor-05-build-release-run`, `Category: factor` | `.claude/agents/factor-05-build-release-run.md` |
| `docs/agents/factor-12-admin-processes.md` | `Role: factor-12-admin-processes`, `Category: factor` | `.claude/agents/factor-12-admin-processes.md` |
| `docs/agents/factor-13-api-first.md` | `Role: factor-13-api-first`, `Category: factor` | `.claude/agents/factor-13-api-first.md` |

The dashboard surfaces these as a separate `Factor` group, not as specialists.

## Claude Code Native Agents (`.claude/agents/`)

| File | Role / Factor |
|------|--------------|
| `.claude/agents/investigator.md` | Investigator — codebase and documentation Q&A (auto-delegated) |

## Generic Role Docs (`docs/agents/`)

All generic role docs are in `docs/agents/`. Agent docs carry `Category:` metadata for dashboard grouping; role-bearing docs also carry `Role:`. Native platform wrappers (`.claude/agents/<role>.md`, `.codex/skills/agent-role-<role>/`) are generated by `render_platform_surfaces.py` when enabled in `docs/workflow-config.json` `agent_platform_generation`. Currently not yet generated (deferred until MCP implementation begins).

## Specialist Role Docs (`docs/agents/specialists/`)

Specialist roles should be cataloged under `docs/agents/specialists/` and, when enabled, rendered to the same native wrapper locations as generic roles. Specialist docs carry `Category: specialist`. The framework taxonomy is:

- `universal specialist` — reusable across many projects
- `archetype specialist` — enabled from repo shape such as web/full-stack, mobile/desktop, AI/agent, JVM/service, or infrastructure-heavy repos
- `repo-local specialist` — specific to one project and preserved as a local extension

Wavefoundry currently tracks the specialist shortlist in `docs/agents/specialists/README.md` and treats wrapper generation for those roles as a follow-on platform-surface enhancement.

## Persona Agent Docs (`docs/agents/personas/`)

Persona docs carry `Category: operate`.

| File | Persona |
|------|---------|
| `docs/agents/personas/framework-operator.md` | Framework Operator |
| `docs/agents/personas/wave-coordinator.md` | Wave Coordinator (persona) |
