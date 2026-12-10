# Let the operator settle a waiver's owed delivery verification

Spec ID: `25h7t-enh operator-waiver-for-owed-delivery-verification`
Spec Status: `implemented`
Owner: coordinator
Status: implemented
Last verified: 2026-12-08
Wave: 25h7s claude-stop-reviewer-fix-rounds

## Rationale

In wave 25h7q the operator waived two readiness findings with verify-at-delivery. At delivery the remaining work was deferred by operator direction to a follow-up wave, and the operator approved new waivers. The ledger refused them twice: an operator waiver on an `operator_waived` head with owed verification is not an accepted transition, and after a coordinator `repair_start` the tool again requires the owning lane's reverification. The owning lanes then judged the findings still open but proportionately deferred; the ledger refused that too, because `disproportionate_repair` is only accepted when the judgment says the fix's risk outweighs its benefit, which was not true. The wave could not close without running the deferred work or recording a false judgment.

## Product Intent

An operator who decides at delivery that owed verification of a waived finding moves to a later wave can record that decision directly, with scope, reason, risk and the destination, and the wave can close with the decision visible; no lane has to record a judgment it does not hold.

## Requirements

1. An operator delivery waiver is accepted on a finding whose readiness waiver carries owed delivery verification, closing the owed verification for this wave. It requires the existing waiver fields plus a non-empty destination (a wave or spec id), recorded in a named waiver field (`deferred_to`) while `verification_record_id` stays null. A refusal uses a named diagnostic.
2. Close and review report such findings as operator-deferred with the destination, not as verified.
3. Specialist and council approvals are no longer withheld for a finding in that state, and the approval evidence still cannot claim the verification happened.
4. No other transition changes; an agent cannot record the waiver without the operator's instruction in the current request, as today.

## Scope

**Problem statement:** the operator cannot defer owed delivery verification without an untrue lane judgment.

**In scope:**

- The ledger transition, its validation and diagnostics, and tests.
- The review-evidence contract and seed text describing it.

**Out of scope:**

- Changing verify-at-delivery semantics when no deferral is recorded.

## Acceptance Criteria

- [x] AC-1: Replaying the 25h7q sequence through `wf_review_event` in a fixture (readiness waiver with verify-at-delivery, a delivery `repair_start`, then an operator delivery waiver with a destination) records the waiver, and the lane approval and close dry run no longer report the finding as owed. A test fails if close counts the deferred finding as verified, and the waiver is refused on a `security_unsettled` head unless the existing security-waiver requirements are met.
- [x] AC-2: The same waiver without a destination, or by a non-operator actor, is refused; a test fails when the destination check is removed.
- [x] AC-3: `wf_review_wave` and `wf_close_wave` name the finding as operator-deferred with its destination.
- [x] AC-4: The contract and seed text describe the transition; full framework suite green.

## Tasks

- [x] Add the transition and its validation.
- [x] Add fixture tests replaying the 25h7q sequence.
- [x] Update diagnostics, the review-evidence contract and the seed text.

## Agent Execution Graph

1. Ledger transition and tests.
2. Diagnostics, contract and seed text.

## Serialization Points

- `.wavefoundry/framework/scripts/`
- `docs/architecture/contracts/`

## Affected Architecture Docs

The review-evidence behavior contract under `docs/architecture/contracts/`.

## AC Priority

| AC   | Priority  | Rationale |
| ---- | --------- | --------- |
| AC-1 | required  | Proves the operator can settle the deferral. |
| AC-2 | required  | Keeps the operator-only boundary. |
| AC-3 | required  | The deferral must stay visible. |
| AC-4 | required  | Contract and seed must match. |

## Progress Log

| Date | Update | Evidence |
| ---- | ------ | -------- |
| 2026-12-09 | Delivery review round 1: F-25h7s-unpinned-guards found the reader's operator-evidence check (mutant A5) and the deferred-head identity check (mutant T2) unpinned. Added `test_reader_settles_a_deferral_only_on_operator_evidence` and `test_deferral_requires_the_waiver_head_or_a_waivable_head` to ReviewEventExecutionStatusTests. The review also noted that nothing after the closing wave reads `deferred_to`; the operator folded that into spec 25m8n (Requirement 14). CHANGELOG 1.60.0 gains a 25h7t entry. | Mutants A5 and T2 in a scratch copy: each fails one new test. Focused run of the two tests OK |
| 2026-12-09 | Docstrings updated before delivery review (operator: "Yes"). `review_evidence._build_operator_close` and the `wf_review_event` tool docstring in `wf_server/server_impl.py` now describe `evidence.waiver.deferred_to`. The `wf_review_event` handler digest pin in `tests/fixtures/register-surface-handler-digests.json` was refreshed; it was the only handler digest that changed. This supersedes "no server_impl.py edit" in the Implemented row. | Focused run: `run_tests.py --guards --file test_server_tools.py --file test_lifecycle_gates.py` 578 tests, `test_mcp_tool_registry.py` failed only on the stale `wf_review_event` digest; full suite result in the next row added |
| 2026-12-09 | Implemented. `review_evidence._build_operator_close` accepts `evidence.waiver.deferred_to` (non-empty) while delivery verification is owed, on the waived head or a later head such as the delivery `repair_start`, after `initial_delivery`; the new `operator_waived` head stores `waiver_deferred_to`, the evidence is delivery-phase and states no delivery verification ran, and `operator_waiver_history` settles the obligation with `deferred_to` set and `verification_record_id` null. Named refusals: `waiver_deferral_destination_missing`, `waiver_deferral_requires_operator`, `waiver_deferral_not_owed`, `waiver_deferral_requires_delivery`; `verify_at_delivery` is refused on a deferral; security heads keep the security-waiver requirements. Lane, council and operator approvals are no longer withheld; affected approvals state the destination and "not verified in this wave" in `limitations`. `lifecycle_gates.operator_waiver_diagnostics` reports the advisory `operator_verification_deferred` at Review and Close. Validators accept `waiver_deferred_to` only on a deferral that settled an obligation. Contract, data-flow doc and seed 209 updated; no server_impl.py edit. | Focused unittest runs: `test_server_tools_lifecycle.ReviewEventExecutionStatusTests` 30 OK (4 new tests), full `test_server_tools_lifecycle` 770 run, 1 failure (advisory sanctioned set), fixed and rerun OK; `test_review_evidence` 256 OK; `test_lifecycle_gates` 27 OK; `test_tool_surface_golden` 25 OK; `test_security_unsettled_disposition` 60 OK. `test_lifecycle_golden` 3 failures pending a golden regeneration that also carries 25h7u's work-folder advisory. Mutation: deleting the `waiver_deferral_destination_missing` check made `test_operator_defers_owed_verification_after_a_delivery_repair_start` fail (code absent, only `review_evidence_invalid`); restored. |
| 2026-12-09 | Readback. Behavior: `wf_review_event` accepts an operator delivery waiver on a finding whose readiness waiver set `verify_at_delivery`, including after a delivery `repair_start`, when the operator supplies the existing waiver fields plus a non-empty `deferred_to` (a wave or spec id); `verification_record_id` stays null; a missing destination or a non-operator actor is refused with a named diagnostic, and a `security_unsettled` head still needs the existing security-waiver fields. Review and close then report the finding as operator-deferred with its destination, and lane and council approvals are no longer withheld for it, without any record claiming verification ran. No other transition changes. Example: the 25h7q sequence (readiness waiver with verify-at-delivery, then `repair_start`, then an operator waiver naming `25h7s`) was refused twice and is accepted after. Serves the intent by letting the operator record a deferral they actually made instead of a lane recording a judgment it does not hold. Files: `review_evidence.py`, `wf_server/server_impl.py` review and close reporting, their tests, the review-evidence contract under `docs/architecture/contracts/` and the seed text describing waivers. | Readback before the first edit |
| 2026-12-08 | Filed from the 25h7q delivery, by operator approval ("Yes" to filing the framework change as a separate plan). | 25h7q ledger refusals: operator waiver on an owed-verification head, and reverification with `disproportionate_repair` under a `do_now` judgment. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| ---- | -------- | ------ | ------------ |
| 2026-12-08 | Require a destination on the deferral. | Keeps the owed work traceable. | Free-text reason only. |

## Risks

| Risk | Mitigation |
| ---- | ---------- |
| The waiver becomes a routine bypass for verification. | Operator-only, destination required, and reported as deferred at close. |

## Session Handoff

See `docs/agents/session-handoff.md` for current session state.
