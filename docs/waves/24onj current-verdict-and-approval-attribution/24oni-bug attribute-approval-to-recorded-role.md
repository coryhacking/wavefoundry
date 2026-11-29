# Attribute approval decisions to the recorded role

Spec ID: `24oni-bug attribute-approval-to-recorded-role`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-11-28
Wave: 24onj current-verdict-and-approval-attribution

## Rationale

The 24o8w QA delivery row says the approval was by the operator handle. The ledger records a QA reviewer as actor, a Git-derived operator handle and a local OS account. One coordinator can record multiple distinct decisions on the same machine.

## Product Intent

A reader can tell who approved the work, who authorized closure, and what the recording account establishes. AC-1 covers the shared-account case without requiring additional attestations.

## Requirements

1. Render the recorded specialist or council role as the actor of its approval. Describe operator signoff as operator authorization. Preserve readiness and delivery distinctions.
2. Display a recording handle, local account or explicitly self-attested name only with its actual provenance. None proves who personally ran a test. Apply the same rule to reused approvals while retaining the link to the original evidence. Derive the role from the recorded approval actor; label Git-derived and explicit operator handles with the stored source. Keep self-attestation visibly separate from authentication.
3. Preserve approval currency, withdrawal, receipt binding and existing ledger identities. Render older records with missing optional identity fields using the recorded role.

## Scope

Cover the shared approval explanation, projections and affected public readers. Rewriting ledger history, verifying real-world identity and redesigning finding execution status are outside this change.

## Acceptance Criteria

- [x] AC-1: A review containing QA approval and operator signoff under the same Git and OS account shows two different role actions. Neither decision alone claims a program run.
- [x] AC-2: Current and reused approvals identify their acting role. Optional self-attestation and account information remain distinguishable and the original receipt link is retained on reuse.
- [x] AC-3: Public review and projection fixtures retain the same approval states before and after the display change, including legacy missing attribution, invalidation and withdrawal. An existing active projection in the old wording can refresh through a supported operation with identical approval decisions and ledger bytes. An existing closed record remains readable without a projection rewrite.

## Tasks

- [x] Trace attribution through the shared renderer and the public surfaces that consume it.
- [x] Update descriptions and projection compatibility for existing records.
- [x] Replay same-account and missing-identity cases; restore the former handle-as-actor rule and demonstrate a failing assertion.

## Serialization Points

- `.wavefoundry/framework/scripts/review_evidence.py`
- `.wavefoundry/framework/scripts/tests/test_review_evidence.py`
- `.wavefoundry/framework/scripts/tests/test_server_tools_lifecycle.py`
- `docs/architecture/contracts/mcp-tool-surface.md`

## Agent Execution Graph

Trace render and replay paths, change the role wording, then compare public output with the original immutable ledger.

## Affected Architecture Docs

Document role and recorder semantics in the MCP tool surface contract.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Reproduces incorrect personal attribution. |
| AC-2 | required | Preserves context on optional and reused identities. |
| AC-3 | required | Presentation must preserve gate behavior. |

## Decision Log

Planner selected rendering from the existing role and provenance fields. Removing all identity information loses audit context. Introducing mandatory identity credentials adds a new trust system without fixing how existing approval rows read.

## Progress Log

Readback: Public approval explanations must distinguish QA approval and operator authorization under one account while preserving original ledger bytes, binding and withdrawal. Implementation touches the shared renderer, tests and upgrade checks.

2026-11-28: The internal review compared the 24o8w approval display with its QA and operator delivery records under v1.56.1.

2026-11-28: The shared-account approval test distinguishes QA delivery approval and operator authorization. Restoring the former renderer in memory attributed both to the coordinator and failed the assertion. The upgrade status fixture refreshed the managed active block and retained the closed record and authoritative ledger.

## Risks

A wording change can make a stored projection appear stale. Verify the normal upgrade or refresh path for active records and preservation of closed records.
