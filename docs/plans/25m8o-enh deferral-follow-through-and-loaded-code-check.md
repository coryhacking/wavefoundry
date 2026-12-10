# Follow deferred verification to its destination, and detect a stale loaded server

Spec ID: `25m8o-enh deferral-follow-through-and-loaded-code-check`
Spec Status: `planned`
Owner: coordinator
Status: planned
Last verified: 2026-12-09
Wave: TBD

## Rationale

The wave 25h7s delivery review (2026-12-09) raised two gaps that were folded into spec 25m8n and then split out when the operator chose to replace 25m8n with arc `25lyh-arc checked-agent-work` (operator, 2026-12-09: "Yes" to splitting 25m8n). Neither gap concerns claim checking, so each is planned here on its own.

1. Spec 25h7t lets the operator defer a waived finding's owed delivery verification to a named wave or spec (`deferred_to`). Nothing after the deferring wave reads that destination (inferred from the 25h7s review), so deferred verification can be lost.
2. `wf_server_info` reports `impl_matches_disk` from the version string only. In wave 25h7s the running server predated the 25h7u code on disk, its close dry run lacked the new warnings, and it still looked current (executed observation in that wave).

## Product Intent

An operator who defers verification sees it again where it was sent, and an operator whose MCP server runs code older than the files on disk is told so instead of trusting stale behavior.

## Requirements

1. **Deferral follow-through.** Prepare and Close of the wave or spec named in a `deferred_to` report the inherited owed verification, with the source wave and finding id. A destination that matches no plan or wave is reported at the deferring wave's Close.
2. **Loaded-code check.** `impl_matches_disk` compares the loaded framework code with the files on disk (for example a content digest of the reloadable modules), not only the version string, and `wf_server_info` reports a mismatch with the restart or reload remedy.
3. **No other change.** The deferral rules of spec 25h7t and the reload mechanism are otherwise unchanged.

## Scope

**Problem statement:** deferred verification has no reader at its destination, and a stale loaded server is reported as current.

**In scope:**

- Reading `deferred_to` destinations at Prepare and Close.
- The loaded-code comparison behind `impl_matches_disk`.
- Tests and the affected contract text.

**Out of scope:**

- Claim checking (arc `25lyh-arc checked-agent-work`).
- Changes to how deferrals are recorded.

## Acceptance Criteria

- [ ] AC-1: A deferral naming an existing wave or spec is reported at that destination's Prepare and Close; one naming nothing that exists is reported at the deferring wave's Close.
- [ ] AC-2: With framework code changed on disk after the server loaded it, `wf_server_info` reports the mismatch.
- [ ] AC-3: The change's own tests pass, including each new test failing when the code it protects is removed.

## Tasks

- [ ] Add the destination reader and its Prepare and Close reporting.
- [ ] Replace the version-only comparison behind `impl_matches_disk`.
- [ ] Tests and contract text.

## Agent Execution Graph

1. Deferral follow-through.
2. Loaded-code check (independent of step 1).

## Serialization Points

- `.wavefoundry/framework/scripts/review_evidence.py`
- `.wavefoundry/framework/scripts/wf_server/server_impl.py`
- `.wavefoundry/framework/scripts/server.py`

## Affected Architecture Docs

`docs/architecture/contracts/mcp-tool-surface.md` for `wf_server_info`; no boundary change otherwise.

## AC Priority

| AC   | Priority  | Rationale |
| ---- | --------- | --------- |
| AC-1 | required  | Deferred verification must not be lost |
| AC-2 | important | A stale server hid the 25h7u warning |
| AC-3 | required  | Guards must be pinned |

## Progress Log

| Date | Update | Evidence |
| ---- | ------ | -------- |
| 2026-12-09 | Planned from 25m8n Requirements 14 and 15 when 25m8n was split. Not admitted. | 25m8n Decision Log; arc `25lyh-arc checked-agent-work` |

## Decision Log

| Date | Decision | Reason | Alternatives |
| ---- | -------- | ------ | ------------ |
| 2026-12-09 | Plan these two items apart from claim checking. | Operator chose to split 25m8n. | Keep them in 25m8n. |

## Risks

| Risk | Mitigation |
| ---- | ---------- |
| A content digest on every `wf_server_info` call is slow. | Compute it once per call over the reloadable modules only, and measure. |

## Session Handoff

See `docs/agents/session-handoff.md` for current session state.
