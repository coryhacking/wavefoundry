# Reuse readiness evidence after a review policy narrows

Spec ID: `24l4z-enh reuse-readiness-evidence-after-policy-narrowing`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-11-28
Wave: 24l50 readiness-evidence-reuse

## Rationale

A downstream operator reports that a planned policy edit in wave t23bq will require another round of readiness approvals. The edit changes delivery council from universal to targeted, removes four project lane defaults and trims phase gates. The operator reports two earlier rounds during an upgrade. The actual before-and-after gate obligations for that wave are unverified. This is a low-priority opportunity to reduce repeat work.

## Product Intent

Reviewers spend their next round checking obligations that changed. Operators can trace every satisfied readiness requirement to the independent review that covered it. The first useful outcome is a delivery-only policy change that requires zero repeat readiness reviews or approval entries by reviewers (AC-1). AC-2 and AC-3 establish where reuse stops. This advances Horizon 3 of the project vision by making prior work usable after a policy change.

## Requirements

1. Prepare must issue the current policy receipt and evaluate readiness coverage for each required specialist and the council. Reuse requires a valid approval for the same wave whose reviewed specs, authority, remit, required checks and evidence cover the current obligation. A removed obligation needs no approval.
2. For the initial change, recognize a switch from universal to targeted delivery and removal of project lane or phase-gate requirements, alone or together. Compare effective obligations after lane selection and gate resolution. A change to a shared prerequisite affects every approval that depends on it. Treat unknown policy differences, evaluator changes and changes to reviewed spec content as requiring fresh review.
3. Preserve the original reviewer, evidence and receipt. A reuse decision must identify the original approval, the prior and current receipts and the reason coverage holds. Prepare must distinguish reused evidence from a new review. Repeated Prepare calls must yield the same result without duplicate records.
4. All lifecycle consumers must agree on readiness currency. Report which approvals count, which require action and why. All independent gate checks and the new delivery policy still apply. Reuse must never restore withdrawn, superseded or otherwise invalid evidence.

## Scope

- In scope are ordinary typed readiness approvals, including council, and a policy-only narrowing within one wave. Legacy receipts with insufficient evidence use fresh review.
- Out of scope are reuse across waves, delivery approvals, operator waivers, and changes to the small-change lane. The implementation must preserve their existing rules.

## Acceptance Criteria

- [x] AC-1: After a delivery-mode-only narrowing with identical readiness obligations, Prepare publishes the new receipt. The normal activation path accepts existing specialist and council evidence with zero repeat reviewer actions. Delivery applies the new council rule.
- [x] AC-2: In a replay combining a delivery-mode change, removed project defaults and trimmed phase gates, the operator can see which effective obligations disappeared, which prior evidence covers each remaining obligation and which lanes must act. A surviving lane selected through another rule still needs valid coverage.
- [x] AC-3: A counterexample with identical lane names and a changed required check blocks the affected approval. Unknown inputs, an evaluator change, a substantive spec change and invalid prior evidence cannot qualify through narrowing.
- [x] AC-4: Prepare, activation and later lifecycle checks resolve the same current evidence. An operator can trace reuse to the original independent approval after repeated Prepare calls and consecutive narrowings. Replaying the ledger yields the same result and preserves withdrawals.

## Tasks

- [x] Replay the delivery-only case and a representative combined edit using a scratch wave. Compare effective requirements and count reviewer actions before the change.
- [x] Identify which comparison inputs the current receipt preserves and what evidence older receipts lack. Implement the smallest comparison that proves the supported cases.
- [x] Integrate reuse with receipt publication, evidence resolution and operator diagnostics. Exercise interruption, retry and subsequent invalidation.
- [x] Verify the acceptance cases through public lifecycle tools. Update the review contract and Prepare instructions to explain the result.

## Agent Execution Graph

1. The implementer establishes the baseline and traces obligations from configuration through Prepare.
2. The implementer owns receipt, evaluator, workflow guidance and test edits. The technical writer owns the corresponding contract edits after the evidence semantics settle.
3. QA and architecture review the positive and refusal cases read-only. Prior wave ledgers and project policy configuration are protected from edits.

## Serialization Points

- `.wavefoundry/framework/scripts/review_policy.py`
- `.wavefoundry/framework/scripts/review_evidence.py`
- `.wavefoundry/framework/scripts/lifecycle_gate_support.py`
- `.wavefoundry/framework/scripts/wf_server/server_impl.py`
- `.wavefoundry/framework/scripts/tests/`
- `.wavefoundry/framework/seeds/007-review-system-overview.md`
- `docs/prompts/prepare-wave.prompt.md`

## Affected Architecture Docs

Update the Prepare and review-evidence entries in `docs/architecture/contracts/mcp-tool-surface.md`, the receipt flow in `docs/architecture/data-and-control-flow.md` and the operator guidance in `docs/contributing/review-and-evals.md`. Reconcile the Prepare prompt from its canonical source.

## AC Priority

| AC | Priority | Rationale |
| ---- | -------- | --------- |
| AC-1 | required | Demonstrates fewer reviewer actions. |
| AC-2 | required | Covers the reported combination. |
| AC-3 | required | Protects the quality gates. |
| AC-4 | required | Preserves an auditable result through later operations. |

## Progress Log

| Date | Update | Evidence |
| ---- | ------ | -------- |
| 2026-11-28 | Staged for prioritization with incoming feedback. The existing upstream test for supersession and delivery currency passed. It exercises a changed spec. The policy-only end-to-end replay is pending. | WaveCouncilPolicyTests.test_prepare_supersession_attribution_and_delivery_currency |
| 2026-11-28 | Baseline replay reproduced the two stale approvals after a delivery-only switch. The mixed replay required QA and council to act again after other obligations disappeared. | Scratch waves using public Prepare and typed approvals. |
| 2026-11-28 | Implemented and exercised the public Prepare, Review and activation paths. Delivery-only reuse needed zero new approvals. Missing legacy inputs, changed checks and withdrawn evidence required action. | WaveCouncilPolicyTests, review-policy unit tests and framework guards. |
| 2026-11-28 | Independent controls detected removal of fixed-input, sensor-order, council-seat, provenance and withdrawal checks. A historical alias fixture now mints the receipt shape that release used. QA verified all 30 compatibility cases and the tampered modern evidence refusal. | Typed code, QA, architecture and documentation delivery records. |
| 2026-11-28 | QA independently confirmed the intent outcome and all four required acceptance criteria. All four specialist delivery reviewers approved. No delivery council was required. After the historical fixture correction, QA verified 30 compatibility cases and confirmed its approval. Operator signoff remains pending. | Typed delivery approvals and final QA alias replay. |
| 2026-11-28 | The default framework suite passed 13,681 tests across 261 files with 13 skips. | Framework test receipt. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| ---- | -------- | ------ | ------------ |
| 2026-11-28 | Pursue evidence reuse per effective readiness obligation. | The operator wants fewer repeated reviews while protecting quality gates. Planner choice: let the gate accept traceable prior evidence where it can prove coverage. In the reported case, unchanged obligations qualify individually. Missing historical detail can conservatively trigger extra review. At the first downstream adoption, compare actual reviewer actions with those the old receipt required and inspect each reuse decision. | Focused re-recording by reference still requires each reviewer to act. Treating any smaller roster as sufficient could accept a materially changed check under the same lane name. |

## Risks

| Risk | Mitigation |
| ---- | ---------- |
| An unchanged lane name conceals a changed sensor, council seat or remit. | Resolve dependencies before comparing coverage. Require fresh review wherever evidence is insufficient. |
| A chain of receipts obscures the last actual review. | Trace back to the original approval and check its continued validity. |
| The comparison becomes more expensive to maintain than the review it saves. | Bound the first release to the listed edits and use the downstream replay to judge further expansion. |

## Session Handoff

The spec is staged for prioritization alongside incoming feedback.
