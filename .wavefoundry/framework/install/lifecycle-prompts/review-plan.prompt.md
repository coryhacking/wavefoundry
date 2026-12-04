# Review Plan

Owner: Engineering
Status: active
Last verified: {{generated_at}}

Shortcut: **`Review plan`** | Aliases: **`Interrogate this plan`**, **`Stress-test this plan`**

## Purpose

Optional stress-test of a consolidated spec, or the current wave record when no change is specified, before or after admission and before implementation. Walks every unresolved decision branch in Requirements, Acceptance Criteria, and Scope.

## Behavior

After reading the draft and its brief, use planning [Explain](explain.prompt.md#explain-the-plan) in the first review response. Include material branches and the planned check that could disprove the decision. Continue the normal decision review after the walkthrough.

When a decision hinges on two competing outcomes, name both outcomes and the assumption that puts them in conflict. Try one concrete way to satisfy both. Compare its cost, risk and remaining limits with the original options. If the constraint still binds, explain why or identify the missing evidence. Use the ordinary review response or decision log. If the alternatives represent a consequential architectural choice that warrants an ADR, offer the operator the existing Evaluate decision workflow. Let the operator choose whether to start it. Skip this question when the plan presents no consequential tradeoff.

Compare Requirements, ACs and Scope with Product Intent (or the wave Objective): would satisfying them establish the intended outcome, and could complexity, runtime cost or operator burden undermine it? Keep this within the existing decision-branch walk; use Rationale for why now and do not reopen resolved choices or expand scope.

Given a spec as context, or the current wave record when no change is specified:
1. Walk every unresolved decision branch one question at a time.
2. Provide a recommended answer and cite the supporting project resource (source code, behavior contracts, architecture docs, references, agent docs).
3. Self-answer without operator input when derivable from repository evidence.
4. Return `Self-Answered Questions`, `Operator Questions` or a batch `Question List`, and the `Stop Condition`.
5. Stop when all branches in Requirements, Acceptance Criteria, and Scope are resolved.

Support `--batch` mode for a full question list rather than interactive back-and-forth.

## When to Use

- Before or after admitting a complex or high-risk change, but before implementation
- When multiple valid approaches exist and the tradeoffs need surfacing
- When the spec's acceptance criteria feel underspecified

## This Is Not a Gate

**Review plan** is an optional stress-testing tool, not a required lifecycle step. Use it before or after plan admission, at the operator's discretion, before implementation begins.

It records no typed signoff and satisfies no prepare or delivery gate. **Review wave** / `wf-review-wave` is the distinct workflow for the open wave's required implementation-review lanes and typed evidence.

See `.wavefoundry/framework/seeds/175-review-plan.prompt.md` for the full plan-review contract.
