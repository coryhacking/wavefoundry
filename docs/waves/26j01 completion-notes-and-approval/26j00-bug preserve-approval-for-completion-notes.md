# Preserve approval when agents record completion

Spec ID: `26j00-bug preserve-approval-for-completion-notes`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-19
Wave: 26j01 completion-notes-and-approval

## Rationale

During 26g0v an agent added a completion note to the approved spec's Session Handoff. Review required fresh readiness until the agent restored the original handoff and moved the note to Progress Log. The implementation and review instructions both allow an ambiguous “existing session handoff”. On 26g0u, inserting the same completion sentence under each heading changed the canonical review bytes only in Session Handoff (executed on macOS).

## Product Intent

Agents can record routine completion and continue to delivery review with existing approval. Reviewers still see changes to scope or authority, including instructions in the approved handoff.

## Requirements

1. Direct participants, implementers and delivery reviewers to use the spec's canonical `## Progress Log` for completion, verification, repair and retry notes. Identify the standalone project handoff by path for session continuity. Leave the spec's `## Session Handoff` intact for routine updates and explain why.
2. Keep the existing material amendment and re-Prepare rules. Changing an approved handoff or scope must still change review input. Do not alter canonicalization or existing receipts.
3. Cover both generated prompt regions and the participant seed. Include every active instance of the same fallback in contributor and architecture guidance, across line breaks. Verify the recommended route on a representative approved spec and a material edit control.

## Scope

The implementer owns seed 180, the managed implementation and review text in `.wavefoundry/framework/scripts/review_policy.py`, corresponding regions in `docs/prompts/implement-wave.prompt.md` and `docs/prompts/review-wave.prompt.md`, the two guides `docs/contributing/change-workflow.md` and `docs/architecture/data-and-control-flow.md`, and focused tests under `.wavefoundry/framework/scripts/tests/`. Reviewers are read-only. Protect custom prose, unrelated prompts, historical records, gates and evaluator behavior. Windows cleanup has its own wave.

## Acceptance Criteria

- [x] AC-1: Whitespace-normalized regression assertions reject the old fallback. Both guides, seed 180 and both managed prompt regions distinguish the project handoff file from the approved spec heading and direct routine completion to Progress Log. The rendered copies match the source.
- [x] AC-2: A regression test shows that recording completion as directed preserves review input while changes to handoff authority and scope change it.

## Tasks

- [x] Pin the routing rule and exercise the approval boundary.
- [x] Update the canonical instructions and their two local projections plus both guides.
- [x] Run focused tests, framework suite and documentation validation.

## Affected Architecture Docs

Update the narration guidance in `docs/architecture/data-and-control-flow.md`. The existing approval and receipt contract stays intact.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Removes the ambiguous instruction used in 26g0v. |
| AC-2 | required | Protects both routine work and meaningful review. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-19 | Fix the writing instructions at the source. | Planner default following the operator's request. Moving the note preserves the original digest on the observed spec. | Ignoring the entire section hides approval changes. Guessing which free text is harmless risks the same failure. |

## Risks

Agents can still invalidate approval by disregarding the instructions. Only restore an earlier handoff after verifying the difference is routine narration. Never discard a material decision to recover approval.

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-19 | Reproduced with the same completion text under both headings. | 26g0u and gardener_metadata.canonical_review_policy_body |
| 2026-12-19 | Readback: AC-1 routes routine completion to Progress Log across seed 180, policy prompts and both guides. AC-2 compares that entry with authority and scope edits. Keep the digest rules intact. | 26g0v and 26j00 |
| 2026-12-19 | The new routing assertion failed on all seven original sites. All eight focused tests passed after repair. Full docs passed after an incremental rescan. Paused while the suite runs. | ImplementationNarrationGuidanceTests and ImplementationNarrationRoutingTests |
| 2026-12-19 | Completed verification. The timing check passed in isolation and in the fresh full run. The original wording failed test_completion_routes_to_progress_log_in_all_live_guidance. The handoff and scope controls changed the digest as intended. | Default suite cf78d158fe06436a9f859e2ce70ac745, 14,336 tests including 35 skips |

## Session Handoff

See `docs/agents/session-handoff.md` for current session state.
