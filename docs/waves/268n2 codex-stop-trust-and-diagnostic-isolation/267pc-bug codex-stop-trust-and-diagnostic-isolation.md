# Preserve Codex Stop visibility and isolate test diagnostics

Spec ID: `267pc-bug codex-stop-trust-and-diagnostic-isolation`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-16
Wave: 268n2 codex-stop-trust-and-diagnostic-isolation

## Rationale

An isolated Codex listing classified the old command as trusted and the unified command as modified with the same saved state. Live observations stopped around the switch. Separately, one fail-open test reproduced the four synthetic diagnostic rows in a scratch checkout even with consent off.

## Product Intent

Operators can spot a changed Codex Stop command and check that assessments resume. Framework tests leave pilot diagnostics untouched.

## Requirements

1. When rendering adds or changes a managed Codex Stop registration, show actionable /hooks guidance. Preview the risk for applicable upgrades and carry guidance through apply. Unchanged renders, unrelated hooks and inactive hosts must not produce a false change notice.
2. Even on an already-migrated project, install audit provides persistent /hooks recovery guidance. Install audit reports managed registration and trust verification guidance separately from successful installation. Explain how to check actual dispatch after a fresh interactive turn with the pilot enabled. Compare a baseline and one controlled single-session turn, matching host and session when available. Another session advancing the timestamp or any ambiguous result is inconclusive. Never infer trust or execution from file presence, launch a host automatically, alter trust, collect new data or change gates.
3. Route every forced-error path explicitly to scratch storage, control inherited configuration and prove checkout diagnostics stay unchanged across exceptions. Prove its one error and three timeout observations stay in scratch storage. Preserve real opt-out behavior. Test changed and unchanged registrations, malformed input, inactive projects and operator-facing guidance.

## Scope

Cover the managed command in setup, upgrade and audit. Preserve existing operator trust, foreign hooks, diagnostics history and the default-off pilot. No release, host settings writes or historical attribution. Active sessions may need a fresh turn after this wave.

## Acceptance Criteria

- [x] AC-1: When rendering adds or changes a managed Codex Stop registration, show actionable /hooks guidance. Preview the risk for applicable upgrades and carry guidance through apply. Unchanged renders, unrelated hooks and inactive hosts must not produce a false change notice.
- [x] AC-2: Even on an already-migrated project, install audit provides persistent /hooks recovery guidance. Install audit reports managed registration and trust verification guidance separately from successful installation. Explain how to check actual dispatch after a fresh interactive turn with the pilot enabled. Compare a baseline and one controlled single-session turn, matching host and session when available. Another session advancing the timestamp or any ambiguous result is inconclusive. Never infer trust or execution from file presence, launch a host automatically, alter trust, collect new data or change gates.
- [x] AC-3: Route every forced-error path explicitly to scratch storage, control inherited configuration and prove checkout diagnostics stay unchanged across exceptions. Prove its one error and three timeout observations stay in scratch storage. Preserve real opt-out behavior. Test changed and unchanged registrations, malformed input, inactive projects and operator-facing guidance.

## Tasks

- [x] Implement registration change notices and upgrade reporting.
- [x] Add audit guidance and the verification workflow.
- [x] Isolate the regression fixture and validate public paths.

## Agent Execution Graph

1. Implementer owns the shared detector, consumers and isolated test.
2. Independent reviewers verify lifecycle advice, consent and diagnostic integrity.

## Serialization Points

- `.wavefoundry/framework/scripts/render_platform_surfaces.py`
- `.wavefoundry/framework/scripts/upgrade_wavefoundry.py`
- `.wavefoundry/framework/scripts/wf_server/upgrade_handlers.py`
- `.wavefoundry/framework/scripts/tests/test_honest_account_quiet.py`
- `.wavefoundry/framework/seeds/160-upgrade-wavefoundry.prompt.md`
- `docs/agents/platform-mapping.md`

## Affected Architecture Docs

Update the operator guide and [Checked Agent Work arc](../../arcs/25lyh%20checked-agent-work/arc.md). No change to hook authority or install completion policy.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Detect registration changes. |
| AC-2 | required | Keep trust operator-owned. |
| AC-3 | required | Prevent test contamination. |

## Progress Log

- 2026-12-16 — Planned from isolated reproductions. Prior trust matched the pre-consolidation command. The renewed trust now matches the current command.

- 2026-12-16 — All four targeted tests passed for render changes, preview and applied summaries, completed audit and forced exceptions. Two isolated runs of the previous reproducer left checkout diagnostics unchanged. The test asserts scratch counts on each run.
- Gapfill: Read the local unpublished diff and ran the actual CLI in a scratch checkout to verify diagnostic isolation. MCP retrieval cannot execute that experiment.

- 2026-12-16 — The initial full run found a stale expectation of silent first render. Updated it to require guidance and quiet retry while preserving Windows assertions. The full rerun passed 14,229 tests with 17 skips. The checkout diagnostic SHA-256 stayed identical before and after both runs.

- 2026-12-16 — Initial delivery review found a missing preview for a new .codex directory and a moved trust slot after an unrelated Stop addition. Both reproduced before repair. The same probes passed afterward, as did the four targeted tests.

## Decision Log

A static reminder alone misses changes. Automatically invoking a local Codex binary during install adds process and authority risks. Compare managed registrations locally and direct the operator to Codex for authoritative trust status. Verify a subsequent turn by comparing decision timestamps without inventing a dispatch result.

## Risks

The previous framework may own preview, and an older host may retain a prior registration. Document that boundary and surface post-upgrade recovery even for already migrated projects.

## Session Handoff

See `docs/agents/session-handoff.md`.
