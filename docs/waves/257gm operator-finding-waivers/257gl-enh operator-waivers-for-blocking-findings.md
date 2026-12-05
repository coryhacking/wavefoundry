# Operator waivers for blocking findings

Spec ID: `257gl-enh operator-waivers-for-blocking-findings`
Spec Status: `complete`
Owner: Engineering
Status: complete
Last verified: 2026-12-05
Wave: 257gm operator-finding-waivers

## Rationale

On 1.59.0+q7yp an operator could accept the risk of a readiness finding only by routing it through repair and reverification, even when the operator wanted the actual repair during delivery. In a temporary repository a required-AC readiness finding became `do_now` and blocked QA. The public review-event handler rejected its explicit waiver with `invalid_review_event` and appended nothing. The readiness projection offered only `repair_start`. The existing unsettled-security waiver passed as a control.

## Product Intent

Operators can accept the risk of a specific blocking finding and proceed with the reviews required for the wave. A later reader can recover the original judgment, the attributed decision and the work still owed. AC-1 through AC-3 establish this outcome. This advances the Vision's dependable-change horizon by making the engineering record distinguish review evidence from human tradeoffs. In a downstream rehearsal, the original case should advance after one waiver and the normal approvals, without a repair cycle before implementation.

## Requirements

1. The existing operator finding-waiver event must accept a current pending blocking finding and keep support for current pending `security_unsettled` candidates. It requires the four waiver fields, a named finding and explicit operator direction in the current request. For an ordinary waiver, the request must also identify the current synthesis head that the operator considered. If that head moves before append, the tool must refuse the stale decision and have the agent inspect the new finding state. An identical retry of an already-published decision replays the original record. Existing security requests can omit the head identifier. The declaration is protocol attribution. It does not authenticate the caller or prove consent.
2. The event must preserve the finding's judgment, provenance and approval recheck scope. It records `operator_waived`, clears its required-lane blockers and runs no check. Other findings, actual receipt currency, required approvals, acceptance criteria and the remaining close gates retain their own authorities.
3. Prepare and Review must offer the applicable named waiver as a choice that awaits the operator. Current risk and scope must be visible in Review, Close and delivery signoff. Delivery approvals affected by a later waiver require a fresh verdict. A valid readiness approval can stand when the only subsequent resolution is the waiver.
4. The operator may explicitly require a delivery verification when waiving an ordinary readiness blocker. Delivery and Close must show this obligation until it is settled by the existing independently verified repair process. The follow-up must start after the waiver and the delivery review launch, use the ordinary repair-cycle rules and cover the lanes still blocking when the waiver was granted. Starting the work, recording an approval or repeating the waiver must not satisfy the obligation. The linked independent review has to prove the repair or substantiate that the finding no longer applies.
5. Previously valid ledgers must continue to load, including historical operator waivers and closed waves. Upgrading requires no rewrite or receipt rotation. Test the released reader on newly recorded ordinary waivers and document the resulting rollback boundary.

## Scope

**In scope:** Typed finding events, canonical ledger validation and projection, lifecycle presentation and delivery signoff, focused regression tests and shipped review guidance. Update the MCP contract and the review section of Data and control flow. Product-owner judgment is grounded in the operator's request to record risk acceptance and in the approved implementation direction.

**Out of scope:** Automatic waivers, blanket gate overrides, rewriting historical evidence, a dashboard redesign, and a new global approval role. The lifecycle coordinator owns writes. Readiness and delivery reviewers inspect and report through the typed workflow.

## Acceptance Criteria

- [x] AC-1: A public handler probe shows that a named pending ordinary readiness blocker can be waived without repair, preserving its judgment and attribution. A wrong actor, stale head, invalid field or unrelated request leaves the ledger unchanged. An identical committed retry replays once and existing security waiver requests still work.
- [x] AC-2: Review and Close identify each current waiver and its risk. An affected delivery approval from before a waiver cannot count, while separately valid readiness decisions and other independent gates retain their effect.
- [x] AC-3: An ordinary readiness waiver with a delivery check clears the readiness hold. Delivery identifies the pending obligation and withholds its required signoff and Close until fresh independent evidence settles it. A waiver with no delivery check leaves no such obligation.
- [x] AC-4: A regression check loads existing ledger shapes and identifies whether a released reader accepts a new ordinary waiver. Shipped guidance documents the action, consent, verification and compatibility boundary.

## Tasks

- [x] Extend the typed event and ledger validation for named operator waivers.
- [x] Project waiver risk, applicable choices and pending verification into the existing gates.
- [x] Add focused public-path checks and update shipped and self-hosted guidance.

## Agent Execution Graph

Extend the typed write and validator first. Use their ledger records to implement the shared gate and action projections. Run the public-path and released-reader checks against the integrated behavior.

## Serialization Points

- `.wavefoundry/framework/scripts/review_evidence.py`
- `.wavefoundry/framework/scripts/lifecycle_gates.py`
- `.wavefoundry/framework/scripts/wf_server/server_impl.py`
- `.wavefoundry/framework/scripts/tests/test_review_evidence.py`
- `.wavefoundry/framework/scripts/tests/test_server_tools_lifecycle.py`
- `.wavefoundry/framework/scripts/tests/test_lifecycle_golden.py`
- `.wavefoundry/framework/seeds/209-agent-harness-core.prompt.md`
- `docs/architecture/contracts/mcp-tool-surface.md`
- `docs/architecture/data-and-control-flow.md`

## Affected Architecture Docs

Update the MCP tool surface contract and Data and control flow with the ledger source, pending delivery verification and signoff chronology.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Establishes the action at the original public failure boundary. |
| AC-2 | required | Keeps accepted risk visible and each review's coverage honest. |
| AC-3 | required | Keeps a promised delivery check from disappearing at readiness. |
| AC-4 | required | Protects existing evidence and describes the release boundary. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-05 | Reproduced the ordinary finding refusal, empty waiver action set for that finding, and unchanged ledger. | Temporary project using `ReviewEventExecutionStatusTests` with `required_ac`; existing security-waiver test passed. |
| 2026-12-05 | Implemented the named waiver, scoped approval chronology and independently verified delivery follow-up. Repaired the phase, lane, proof, cycle, retry and partial-reverification defects from review. | `ReviewEventExecutionStatusTests`, `TypedExclusiveGateDerivationTests` and the typed review evidence in the containing wave. |
| 2026-12-05 | Verified the rollback boundary. The unchanged 1.59.0 validator read a security waiver and refused ordinary waivers with and without a delivery check. | Public-handler-generated scratch ledgers tested against `git archive v1.59.0` source. The security control had zero errors. |
| 2026-12-05 | Completed independent delivery review and passed the full framework suite. | Delivery signoffs in the wave ledger. Framework receipt `1149aa5be25cdbeb3ed6a67b614861eef8169b82cd9431d995fdf026e8e78b3f` covers 264 test files, 13,788 tests and 17 skips. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-05 | Extend the typed operator-waiver path and reuse the existing repair and reverification process for an explicitly owed delivery check. | Planner default based on operator direction. The original handler accepts the security control and rejects equivalent ordinary input. The existing ledger already distinguishes waiver from completed repair. A current-head transition records who accepts the risk, and delivery can enforce the optional check from the same history. Supporting the old request without a new tool keeps the client action small. A scratch replay will test that a late approval or second waiver cannot clear pending verification. | A free-text watchpoint leaves decisions and completion outside the machine gate. A distinct waiver ledger or separate gate override would duplicate finding identity and broaden authority. |
| 2026-12-05 | Bind a new ordinary waiver to the reviewed synthesis head. | Security readiness reproduced a successful waiver preview followed by a same-cycle change to the pending finding. The original create then closed the replacement head under the old risk text. A head identifier from Review lets the locked append reject that stale request. Previously valid security calls retain their input contract. | Binding only the finding ID and cycle cannot detect a change within a cycle. |

## Risks

| Risk | Mitigation |
| --- | --- |
| The next repair cycle or an earlier delivery verdict could accidentally conceal an obligation. | Derive it from the ledger and test chronology through a genuine repair and independently verified outcome. |
| New readers accept a record that a previous writer did not support. | Preserve legacy reads, exercise the released reader and document rollback behavior. |

## Session Handoff

See the containing wave for the current review and implementation state.
