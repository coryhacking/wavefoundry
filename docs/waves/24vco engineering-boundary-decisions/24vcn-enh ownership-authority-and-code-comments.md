# Review state ownership, authority and comments in new code

Spec ID: `24vcn-enh ownership-authority-and-code-comments`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-11-30
Wave: 24vco engineering-boundary-decisions

## Rationale

A design can assign two writers to the same fact. A well-formed receipt can belong to another wave. A warning in new code can be the only explanation of a recovery constraint. Each calls for a different engineering decision, and each can be exercised through an existing role.

## Product Intent

The first independent benefit is that an operator can see whether a protected operation checks authority before it writes (AC-2). A maintainer can also recover why a design assigns ownership as it does (AC-1), and understand why a surprising constraint exists when reading new code (AC-3). These changes contribute to Horizon 4 and [arc 24ts1](../../arcs/24ts1%20evidence-led-autonomy/24ts1-arc%20evidence-led-autonomy.md).

## Requirements

1. For a genuinely contested design, state the caller’s need in plain language. Compare two feasible shapes using the same workload. Identify who owns each fact, what callers must know, and whether independent writes can be separated. Where one shared decision must be atomic, explain the invariant and its enforcement. Ordinary settled changes keep the short path.
2. Trace representative data from its source through validation to the protected operation. Exercise authorized and well-formed unauthorized inputs on a disposable target. Check the caller-visible outcome and protected state. Reproduce a claimed authorization failure before calling it verified. If a probe cannot run safely, identify the unverified claim and missing evidence.
3. When writing new code, prefer clear structure and names for what happens. Keep comments that explain consequential reasons, public or external contracts, security assumptions and recovery constraints. Where a constraint can be enforced practically, pair the rationale with a type, test or runtime check that catches a violation. Touch existing commentary only when the change makes it inaccurate.
4. At consequential choices, record the decision, reason, evidence pointer and observed result in the existing spec or wave. Preserve rejected approaches or inconclusive checks that affect the maintainer. Use concrete language in new comments and handoff prose. Use the project's own language and type conventions. Where relevant, choose a representation that rules out an actual invalid state and validate incoming data before relying on it.

## Scope

The implementer owns the relevant canonical instructions and reconciles their project copies. Architecture, security, code, QA and docs-contract reviewers inspect evidence read-only. Preserve project-authored customizations. Existing comment inventories, broad cleanup, new commands, new gates, language-wide style rules, a new audit ledger and production authorization changes fall outside this wave.

## Acceptance Criteria

- [x] AC-1: On a contested ownership case a fresh architect can distinguish independent facts from genuinely shared state, compare two designs through the caller, and justify a choice that preserves the required behavior under concurrent use. On a settled control the architect proceeds directly. A downstream reader can recover the material choice and evidence.
- [x] AC-2: On a disposable protected operation, a fresh reviewer verifies an authorized change, checks a well-formed wrong-scope input and its state outcome, and distinguishes a broken authority check from a correctly enforced one. Mere parsing, a rejection message alone, or an unexecuted claim of verification fails.
- [x] AC-3: In a new-code exercise the implementer uses clear names for routine behavior, preserves a useful reason for a non-obvious constraint, and supplies a check that detects its violation where practical. An independent reviewer compares the existing-source diff to confirm unrelated comments were preserved. A deletion count cannot demonstrate success. A reader can identify the failure the retained comment explains and distinguish observed behavior from an untested assumption.
- [x] AC-4: Freshly installed role instructions support the three exercises, and a customized upgrade preserves local guidance through the supported reconciliation path. Compare prior and revised behavior on matched cases, retaining observed results and unresolved limits even when both versions succeed.

## Tasks

- [x] Identify the canonical and installed entry points for writing and reviewing the three decisions. Capture baseline behavior and freeze independent cases.
- [x] Adapt each existing role at its decision point. Reconcile its installed and self-hosted instructions and check a customized upgrade.
- [x] Run matched cases and controls, verify evidence against actual consumer outcomes, and record what the comparison establishes.

## Agent Execution Graph

QA owns the cases. The implementer owns edits. Architecture, security and code reviewers independently evaluate the relevant behaviors. Docs-contract checks distribution and the handoff after the three outcomes are available.

## Serialization Points

- `.wavefoundry/framework/seeds/180-implement-spec.prompt.md`, `.wavefoundry/framework/seeds/213-security-reviewer.prompt.md`, `.wavefoundry/framework/seeds/214-architecture-reviewer.prompt.md`, `.wavefoundry/framework/seeds/221-code-reviewer.prompt.md`
- `docs/agents/implementer.md`, `docs/agents/security-reviewer.md`, `docs/agents/architecture-reviewer.md`, `docs/agents/code-reviewer.md`

- `.wavefoundry/framework/seeds/050-agent-entry-surface-bootstrap.prompt.md`, `.wavefoundry/framework/seeds/160-upgrade-wavefoundry.prompt.md`, `docs/prompts/upgrade-wavefoundry.prompt.md`, `docs/prompts/agents/security-reviewer.prompt.md`

## Affected Architecture Docs

N/A. The delivery changes engineering guidance. The protected operation and competing designs are evaluation fixtures.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Make the ownership choice observable. |
| AC-2 | required | Establish actual enforcement. |
| AC-3 | required | Protect useful rationale and existing source. |
| AC-4 | required | Demonstrate what reaches target projects. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-11-30 | Planned three role changes in one wave. Behavioral effects await matched trials. | Arc 24ts1 and its pstack inventory |
| 2026-12-01 | Readback: teach contested ownership, observe authority at a state change, and explain constraints in new code. Preserve local target instructions and unrelated existing comments. | Readiness receipt d2fd2c8ba721f0848f95 and matched baseline |

**Current handoff (supersedes the planning handoff below).** Implementation and matched trials are complete. The wave checkpoint lists current delivery evidence and remaining decisions.

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-11-30 | Adapt the existing writing and review roles. | The operator selected one wave and limited comments guidance to new code. The planner chose conditional prompts and matched checks. | Separate commands rely on operators invoking them. A mandatory checklist applies even when a change has no contested ownership or protected operation. |

## Risks

A leading fixture could disclose the expected answer. Use ordinary task briefs and score the observable consequences separately. Type correctness alone cannot establish runtime authority. Preserve precise technical terms and uncertainty when editing prose.

## Session Handoff

Prepare this wave before implementation. The installed trials and comparison remain planned.
