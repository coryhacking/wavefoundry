# Show readiness work against the receipt Prepare will publish

Spec ID: `24l9c-bug align-prepare-preview-and-publication`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-11-28
Wave: 24l55 prepare-receipt-guidance

## Rationale

B2 reports eight selected lanes and five pending. A fresh scratch wave produced a simpler counterexample: dry-run selected QA, reported no pending lanes and left an empty ledger. Ready published 2,192 ledger bytes, returned an error and listed QA and council as missing. Exact byte counts are fixture-specific.

## Product Intent

An operator can follow one Prepare sequence from an empty ledger through valid approvals and can tell what work a proposed policy would require. This supports Horizon 3 handoffs. AC-1 and AC-2 verify the experience through the public tools.

## Requirements

1. For typed waves, give stage-aware instructions for publishing the receipt before recording its approvals. Distinguish a preflight refusal from a successful receipt publication that still requires review. After the required approvals, run Prepare again. Keep ready-only separate from activation.
2. For a computable preview, evaluate readiness on the roster and receipt that would result from Prepare, using the existing authority projection including eligible evidence reuse. Distinguish the prospective receipt from a published one. Report pending specialists as the subset that would need action. Keep required council signoffs separately identifiable.
3. If reliable coverage cannot be computed, report it as unavailable with the relevant cause. Preserve fail-closed gates, legacy behavior, operator-selected small review and the existing public response fields. Preview must not publish a receipt or approval.

## Scope

B2 covers Prepare advice and the public readiness preview. Delivery, evidence schemas and the review requirements themselves are outside scope.

## Acceptance Criteria

- [x] AC-1: Following the brief from an unprepared typed wave yields a current receipt, valid approvals and a successful second Prepare. A pre-publication refusal identifies the repair and does not send the operator to record approvals.
- [x] AC-2: For a fresh wave, a roster-changing amendment and a supported narrowing, the preview's predicted pending specialists equal those observed immediately after publication on identical inputs. Previously covered obligations are distinguishable from missing ones.
- [x] AC-3: A repeated preview preserves ledger and wave bytes. An unreadable ledger yields unavailable coverage, and council and small-change requirements remain enforced by the appropriate gates.

## Tasks

- [x] Repeat the fresh-wave replay and capture the authority and selection sources for unchanged, amended and narrowed policies.
- [x] Use one candidate roster and existing authority projection for preview accounting. Update the typed council brief and the public field contract.
- [x] Exercise public preview, publication, refusal and completion on scratch waves. Verify legacy and small-change regressions.

## Agent Execution Graph

The implementer reproduces the baseline, changes the canonical owner and reconciles its public surfaces. QA checks the public behavior and negative controls. Docs-contract reviews guidance read-only; the implementer owns relevant documentation updates.

## Serialization Points

- `.wavefoundry/framework/scripts/lifecycle_gate_support.py`
- `.wavefoundry/framework/scripts/wf_server/server_impl.py`
- `.wavefoundry/framework/scripts/tests/test_server_tools_lifecycle.py`
- `docs/architecture/contracts/mcp-tool-surface.md`

## Affected Architecture Docs

Update the Prepare contract in `docs/architecture/contracts/mcp-tool-surface.md` and reconcile `docs/prompts/prepare-wave.prompt.md` with its shipped source.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Public outcome. |
| AC-2 | required | Compatibility and authority. |
| AC-3 | required | Failure or repeat behavior. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-11-28 | Reviewed the field report against the current tree. | Baseline and limits in Rationale. |

| 2026-11-28 | Implementation readback. Project the candidate roster with the existing receipt authority and distinguish publication from permission to record approvals. Preserve the public historical count, review gates and preview byte stability. | The public scratch response selected QA but reported no pending specialists. The next ready call wrote the first receipt and reported QA pending. See the before replay in the wave work folder. |

| 2026-11-28 | Preview reproduced the same missing specialists as publication for fresh, amended and narrowed policies. Invalid ledger or preflight results reported unavailable coverage. | All 23 focused public tests passed. Two independent candidate and reuse mutations failed. The public renderer produced the documented receipt-first order. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-11-28 | Planner selected the scoped change. | Use the prospective roster for preview because a caller wants to know what the next publication will require. Forcing pending and required counts to match would demand repeated approvals; merely relabeling the current mismatch would leave the next action ambiguous. | Retain current behavior. |

## Risks

A preview might count an unverified old approval. Compare proposed and actual publication from identical inputs and include a stale approval control.
