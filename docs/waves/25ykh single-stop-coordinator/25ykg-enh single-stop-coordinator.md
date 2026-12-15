# One Wavefoundry Stop command per host

Spec ID: `25ykg-enh single-stop-coordinator`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-14
Wave: 25ykh single-stop-coordinator

## Rationale

Claude starts three Python launchers on every main turn. Two drain the same input and one prints a human status line while the assessment returns structured output. A shell chain could consume the assessment input or mix output. Codex runs one assessment command but lacks turn-end capture, projection and a prompt refresh of stale indexes.

## Product Intent

Operators see one managed Stop entry and at most one assessment response while both hosts run the same maintenance tasks. Project hooks remain independent. Measure the launch and latency tradeoff before claiming a speedup.

## Requirements

1. Use one host-neutral coordinator through thin Claude and Codex adapters. Retain independently callable capture, projection and assessment tasks. Read the bounded payload once. Only the assessment may supply the host response.
2. Capture wave progress, dirty paths and handoff state, flush pending reindex and schedule detached projection even with assessment disabled. Isolate task exceptions and preserve existing silent failures, retry guards and payload limits. Resolve installed code from the owning project even when invoked elsewhere.
3. Migrate managed commands on upgrade without deleting unrelated hooks. Keep the existing honest_account_check switch scoped to assessment. Preserve fresh installation, simulation and repeat rendering.

4. Codex resolves only the session working directory, with no parent search and no Claude installation required. Both hosts use their existing response protocols and one bounded input. Retain Codex isolated execution and Windows command. Keep maintenance independent of assessment opt-in.
5. Codex has no edit marker producer. With no pending marker check existing index freshness off the response path. Refresh only demonstrably stale inputs. Preserve pending work on contention or failed launch. Respect build locks, degraded environments and detached I/O. Avoid duplicate builds and leave recovery to the monitor when uncertain.

## Scope

**In scope:** Shared coordinator, both launchers, managed registry and migration, generated files, setup ownership, tests, release notes and hook guidance.

**Out of scope:** New settings, changes to what claims trigger questions, changed lifecycle checkpoints, removing operator files and publishing a release.

## Acceptance Criteria

AC-1 through AC-6 jointly prove the operator outcome.

- [x] AC-1: Fresh render and upgrade from the three prior launchers yield one Wavefoundry Claude Stop. A second render is stable. Mixed custom entries, other events and one managed Codex command survive.
- [x] AC-2: The registered Claude command emits exactly one valid continuation for a qualifying turn and stays quiet on repeat, disabled, malformed and oversized inputs. Capture and detached scheduling still work independently of opt-in.
- [x] AC-3: Faults in each task leave siblings running without stdout contamination. A different working directory cannot redirect work to another project. Evaluate assessment before expensive capture. Test the actual launcher with a stalled Git command, a bounded wait within a 30-second launcher timeout, noisy task output and a negative control.
- [x] AC-4: Simulation and install verification match the registry. Document the change, measure comparable before and after launch counts and wall times, and report scope and limitations.
- [x] AC-5: A Codex-only install and a dual-host upgrade each have one managed Stop per enabled host. Both run the shared coordinator and demonstrate capture, projection, assessment off, correct qualifying response, retry suppression, noisy task failure isolation and root confinement. Custom commands survive repeat renders.
- [x] AC-6: Exercise quiet, stale, absent, unknown, pending, busy, degraded and failed launch cases through isolated fixtures. A stale Codex checkout schedules one incremental refresh without a PostToolUse hook. Verify that an idle checkout schedules no build, a stalled freshness probe cannot delay the reply, and measure the launcher cost.

## Tasks

- [x] Implement dispatch and independent task boundaries.
- [x] Migrate settings, update installation ownership and regenerate local hooks.
- [x] Exercise migration, output, failures and host parity. Update guidance and record measurements.
- [x] Share Stop tasks and migrate both launchers and verification.
- [x] Verify Codex freshness, host isolation, migration and latency. Align guidance and release notes.

## Agent Execution Graph

1. Coordinator captures baseline and updates the renderer.
2. Coordinator integrates tests and generated hooks on the settled interface.
3. Verify the combined tree.

## Serialization Points

One writer owns the renderer and regeneration.

- `.wavefoundry/framework/scripts/render_platform_surfaces.py`, `.wavefoundry/framework/scripts/fresh_install.py`, `.wavefoundry/framework/scripts/honest_account_hook.py`
- `.wavefoundry/framework/scripts/tests/`, `.claude/hooks/`, `.claude/settings.json`, `docs/agents/platform-mapping.md`
- `.wavefoundry/framework/seeds/050-agent-entry-surface-bootstrap.prompt.md`, `.wavefoundry/framework/seeds/160-upgrade-wavefoundry.prompt.md`
- `.wavefoundry/framework/scripts/stop_coordinator.py`, `.wavefoundry/framework/scripts/stop_capture.py`, `.wavefoundry/framework/scripts/stop_projection.py`, `.wavefoundry/framework/scripts/project_context_efficiency.py`, `.codex/hooks.json`
- `.wavefoundry/framework/scripts/indexer.py`, `.wavefoundry/framework/scripts/mcp_tool_extensions.py`

## Affected Architecture Docs

Update platform mapping and relevant architecture hook references. The host response protocol stays unchanged.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | One command and no loss of custom hooks |
| AC-2 | required | Existing behavior and valid output |
| AC-3 | required | Failure and ownership boundaries |
| AC-4 | required | Installation parity and an honest cost comparison |
| AC-5 | required | Host parity without cross-project execution |
| AC-6 | required | Refresh promptly without blocking Stop or starting speculative builds |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-14 | Reviewed the intent against mixed registration, disabled assessment and process failure cases. | Current Claude registry has three Stop entries. Codex has one. |
| 2026-12-14 | Implemented the single coordinator, separate maintenance tasks, exact command migration and a 30-second timeout. | Host process tests exercised noisy children, owner roots, opt-out, stalled Git and isolated exceptions. |
| 2026-12-14 | Measured warm command wall time in two local macOS checkout fixtures based on 4e73faa3 with a short no-claim payload. Rotated execution order across 12 trials per case after warm-up. | Median of three previous commands in parallel 541.9 ms, sequential 785.2 ms, one coordinator 265.1 ms. These measurements omit detached worker completion and live host scheduling. |
| 2026-12-14 | The first focused alternate run detected bytecode from a direct renderer import. Moved it into wave scratch and repeated with bytecode disabled. All 296 selected tests passed. | Second profile, renderer, fresh install, honest-account and line-ending census. |
| 2026-12-14 | Corrected the old test that prohibited Stop timeouts. Three one-second action-record checks failed under load and passed unchanged on retry. | Both affected files passed 109 tests. Full four-worker run passed 14,164 tests across 272 files with 17 skips. |
| 2026-12-14 | Readback: the operator extended scope to Codex session capture, projection and freshness-driven reindex. Repeat readiness and reverify prior acceptance after integration. | Existing Claude-only results are historical. |
| 2026-12-14 | The council approved the expanded scope after a fresh readiness review. Both hosts now call the shared coordinator. Codex checks markerless freshness in a detached worker. | 613 alternate-profile tests passed across nine files. The Stop fixtures exercised stalled probes, overlapping refreshes and failed builds. The repeat-capture test exposed a stale snapshot. The writer now checks the original file identity before replacement. |
| 2026-12-14 | Rotated registered commands in local macOS checkout fixtures without an index, one warm-up and 11 samples per command with the same short no-claim input. Both new launchers refreshed the capture and returned silently on each run. | Median wall times were 73.2 ms for the old Codex command, 184.0 ms for shared Codex and 186.4 ms for shared Claude. These exclude live host scheduling and background completion. |
| 2026-12-14 | Interrupted the first expanded full run after the reader census flagged the module move. Updated the reader census, status and vocabulary tests to inspect the shared capture module. | 62 tests passed in the three affected files under direct unittest. |
| 2026-12-14 | The expanded suite caught bytecode, Windows process isolation, timeout handling and a stale indexer assertion. Applied guarded cache setup, isolated launch and Git process-tree timeout handling. Updated the indexer assertion to check the coordinator. | The last four-worker run passed 14,174 tests across 273 files with 17 skips. The receipt matches the current inputs. |
| 2026-12-14 | Repeated the same 11-sample timing comparison after the process changes. | Final medians were 73.4 ms for previous Codex, 181.3 ms for shared Codex and 183.5 ms for shared Claude. No live host or native Windows run. |
| 2026-12-14 | The delivery council withheld approval. Four repair groups cover launcher ownership and verification, crash recovery, owner isolation and architecture guidance. | The initial 39 targeted tests passed, followed by 535 tests in seven files after repair. Independent checks pending. |
| 2026-12-14 | Fresh reviewers also caught custom Claude commands mentioning managed paths, the projection timing distinction and mixed Codex overrides alongside valid registrations. Repaired all three before approval. | Repeat render, preview and verification preserved both override directions in both orders. The 234-test renderer pass preceded the final preview repair. All 41 focused checks passed afterward. All five specialist lanes and the council approved. |
| 2026-12-15 | The superseded run failed the reload download ownership check under concurrent work. The unchanged check passed on the final tree. The cause of the earlier failure remains uncertain. | Default suite passed 14,181 tests across 273 files with 17 skips. Second and declared comparisons matched with 50 and 17 skips respectively, including 33 expected default-only skips on second. |
| 2026-12-15 | Built the local lean package 1.60.0+qaag from a copy matching the verified framework input hash. No publication or checkout stamp. | Archive CRC and changelog verified. Fresh install previews passed on both hosts. Mixed override preview refused without mutation. Registered commands from the extracted package returned silently with assessment disabled and replaced the session capture on both turns. SHA-256 `953fed549d520892e0cfe276d5536d495cc43fb3612ef3039c17311a96dc5452`. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-14 | One Claude launcher calling separate tasks in process. | Share input and control output while preserving maintenance. | Chaining scripts keeps startup costs and risks stdin starvation. Removing tasks loses behavior. |
| 2026-12-14 | Share the implementation and keep host-specific response formats. | Operator requested parity now. | Waiting only for the MCP monitor leaves capture absent. A synchronous checkout walk delays Stop. |

## Risks

Serial work may cost more elapsed time than parallel launches. Measure both. A stuck task can exhaust the shared host timeout. Keep maintenance bounded and projection detached.

## Session Handoff

See `docs/agents/session-handoff.md`.
