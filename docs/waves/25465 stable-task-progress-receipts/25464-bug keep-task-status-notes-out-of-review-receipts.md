# Preserve review receipts when task status notes change

Spec ID: `25464-bug keep-task-status-notes-out-of-review-receipts`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-03
Wave: 25465 stable-task-progress-receipts

## Rationale

A 1.58.0 field report records repeated readiness review after adding a task deferral note during close. A local policy digest replay reproduced the change. Flipping a task checkbox by itself is already normalized. The canonical trailing task note remains in the digest, while the equivalent acceptance-criterion note is excluded.

## Product Intent

A coordinator can record task progress without repeating readiness review. A change to what the spec commits to still requires normal review. AC-1 and AC-2 establish these outcomes at the receipt and lifecycle boundaries.

## Requirements

1. Use the existing canonical status-note grammar to exclude trailing inline status notes on visible checklist items under `## Tasks`. Preserve the task label, surrounding notes in other forms, task prose, comments, fenced examples and the existing acceptance-criteria behavior.
2. Apply the same canonical text to receipt hashing and all existing semantic review readers. A task label change still makes a receipt stale. Existing AC deferral and operator signoff rules continue to apply.
3. Describe checkbox mutations and canonical inline task notes in the `wf_mark_task` help. The existing tool signature remains the same.
4. Preserve normal receipt identity for previously readied specs without inline task notes as long as other review inputs are the same. An older receipt whose input already included a task note can require one re-prepare. Recompute through normal Prepare, without reusing an approval based on an unverifiable old plan.

## Scope

Canonical review-text normalization, task-marking help, focused receipt/lifecycle tests and release notes. Task note formatting and lifecycle approval authority stay with the existing code. A new task note API, changes to the close prompt, and a migration that carries forward old approvals based only on a hash are outside scope.

## Acceptance Criteria

- [x] AC-1: Marking or deferring an admitted task and adding, editing or removing its canonical inline note preserves its review-policy receipt and allows normal delivery review and Close validation.
- [x] AC-2: Rewording the task, changing fenced examples or changing prose outside the inline note still changes the digest. Existing AC deferral checks continue to distinguish readiness currency from delivery approval.
- [x] AC-3: The no-note receipt remains reusable across the version boundary. A receipt created with a task note in the 1.58.0 digest follows ordinary re-prepare once, and subsequent inline progress edits never rotate the new receipt.
- [x] AC-4: `wf_mark_task` documentation states what marking does to the current receipt and how an inline status note is treated.

## Tasks

- [x] Normalize canonical inline notes on task checklist lines.
- [x] Update task tool help and the release notes.
- [x] Verify the receipt controls, legacy behavior and lifecycle consumers.

## Agent Execution Graph

One implementation sequence covers the canonical normalizer, the public contract and independent tests.

## Serialization Points

- `.wavefoundry/framework/scripts/gardener_metadata.py`
- `.wavefoundry/framework/scripts/wf_server/server_impl.py`
- `.wavefoundry/framework/scripts/tests/test_review_policy.py`
- `.wavefoundry/framework/scripts/tests/test_server_tools_lifecycle.py`
- `docs/architecture/contracts/mcp-tool-surface.md`

## Affected Architecture Docs

Update the existing MCP contract. The receipt builder and the delivery evaluator retain their existing ownership.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Eliminates the duplicate review in the field report. |
| AC-2 | required | Preserves review coverage of substantive edits. |
| AC-3 | required | Makes existing receipt behavior explicit and testable. |
| AC-4 | required | Gives coordinators the contract at the normal entry point. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-03 | Reproduced task checkbox stability, task-note churn, and AC-note stability. | A scratch call to `policy_input_digest` discriminated all three and rejected a task label edit. |

| 2026-12-03 | The registered Review and Close dry run accepted note add, edit and removal after approvals. Old normalizer substitution failed the add and edit assertions. Real task wording still refused both tools. | One registered lifecycle regression and 145 policy tests passed. |
| 2026-12-03 | Replayed the v1.58.0 canonicalizer with the same receipt builder. A no-note receipt was reused. The previously hashed note rotated once, then later note edits reused the replacement receipt. | Scratch replay loaded the tagged normalizer and used production policy snapshot and receipt construction. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-03 | Normalize only trailing inline task notes with the existing grammar. | Planner default based on the field case and positive and negative digest controls. | Ignoring an entire Tasks section obscures task changes. Adding a new task-note format would leave hand-edited existing notes in the digest. |
| 2026-12-03 | Use normal re-prepare when a legacy receipt recorded the note as review input. | Planner default. A stored hash alone cannot establish which past input was note text. A current receipt without task notes keeps its identity. | Broad reuse would clear approvals without proving the older reviewed scope. Changing evaluator version would lap unrelated waves. |

## Risks

A receipt published over an old task note may need one transition approval. Include an old-note control and a no-note control in upgrade verification.
