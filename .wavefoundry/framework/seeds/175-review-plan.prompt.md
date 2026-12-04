# 175 - Review Plan (Shortcut)

Use this when you want a single command-style request such as:

- `Review plan`
- `Interrogate this plan` (accepted natural-language alias)
- `Stress-test this plan` (accepted natural-language alias)

Intent:

- Given a spec as context, or the current wave record when no change is specified, walk every unresolved decision branch one question at a time, provide a recommended answer derived from project resources when possible, and surface only questions that genuinely require operator judgment. It may run before or after plan admission, but only before implementation. Stop when all branches in Requirements, Acceptance Criteria, and Scope are resolved.

- During plan review, ACs marked `[~]` (intentionally not met) are treated as resolved and skipped — the convention's contract is that a `[~]` AC carries its rationale inline. See `170-plan-spec.prompt.md` "AC and task checkbox states — the `[~]` marker" for the canonical definition.

Before reviewing, consult all available project resources to self-answer questions without operator input:

- Source code under the target repository's product, package, app, service, library, or shared module roots
- The maintained behavior contracts index and its authoritative pages — standing promises and acceptance expectations
- `docs/architecture/` — module boundaries, layering rules, data/control flows, decisions
- `docs/references/` — project context memory, recurring patterns, durable constraints
- `docs/agents/` — role docs, personas, memory records, operating identity
- `docs/contributing/` — workflow rules, review policies, verification contracts
- `docs/waves/` — prior wave records, change history, decision logs
- Any other checked-in project knowledge base artifact

When a decision hinges on two competing outcomes, name both outcomes and the assumption that puts them in conflict. Try one concrete way to satisfy both. Compare its cost, risk and remaining limits with the original options. If the constraint still binds, explain why or identify the missing evidence. Use the ordinary review response or decision log. If the alternatives represent a consequential architectural choice that warrants an ADR, offer the operator the existing Evaluate decision workflow. Let the operator choose whether to start it. Skip this question when the plan presents no consequential tradeoff.

**Compare the draft with its brief:**

Compare Requirements, ACs and Scope with Product Intent (or the wave Objective): would satisfying them establish the intended outcome, and could complexity, runtime cost or operator burden undermine it? Keep this within the existing decision-branch walk; use Rationale for why now and do not reopen resolved choices or expand scope.

At the start of this optional review, compare drafted Requirements, Acceptance Criteria, and Scope against the brief in Rationale, the operator's request, and relevant established context. When no change is specified, use the corresponding current-wave planning content. Consider what is strong, vague, missing, removable, or less useful to the consumer, which statements in the plan contradict each other, and which definitions the plan copies from another document instead of referencing it; report only meaningful observations and feed unresolved discrepancies into the existing decision-branch walk.

Read Rationale as reference for the brief, without reopening the whole section or resolved Decision Log entries. New ideas remain proposals, not authorized scope. This comparison adds no document, gate, or signoff; preserve the existing stop condition and one-question-at-a-time flow.

## Explain the plan

Include planning Explain in the first operator response after comparing the draft with its brief. Use the project's shared Explain prompt. Show the proposed behavior and the planned observation that would refute it. Then continue the existing decision-branch walk.

Plan-review contract:

1. Walk every unresolved decision branch in the spec's **Requirements**, **Acceptance Criteria**, and **Scope** sections, or the corresponding planning sections of the current wave record when no change is specified.
2. Ask one question at a time in default interactive mode.
3. With each question, provide a recommended answer and cite the project resource or reasoning that supports it.
4. Before asking the operator, attempt to self-answer from the project resources listed above. Only surface the question to the operator when it genuinely requires human judgment (product intent, business priority, user expectation, or an architectural tradeoff not resolvable from project evidence).
5. Show self-answered questions briefly (question + answer + source) so the operator can see what was resolved without their input.
6. Stop when all branches in Requirements + Acceptance Criteria + Scope are resolved, or when the operator says "enough" or "stop".

`--batch` mode:

- When the operator appends `--batch` to any accepted phrase (for example, `Review plan --batch`), dump all unresolved questions as a numbered list rather than asking one at a time. Each item includes the recommended answer and source citation. Useful for operators who prefer a complete list over interactive back-and-forth.

Scope of plan review:

- Bounded to the **Requirements**, **Acceptance Criteria**, and **Scope** sections of the spec (or current wave record when no change is specified).
- Do not re-derive the full plan from scratch or extend this into a re-planning exercise.
- Use the brief in Rationale as reference; review decisions remain bounded to Requirements, Acceptance Criteria, and Scope. Explicitly resolved Decision Log entries are not in scope.
- Do not require the operator to answer questions that project resources already answer.

Required output:

1. `Self-Answered Questions`
- Brief list of branches resolved from project resources, with source citation per item. Keeps the operator informed of what was settled without their input.

2. `Operator Questions` (interactive) or `Question List` (--batch)
- Each question names the specific requirement, AC, or scope boundary it addresses; includes the recommended answer; and states why operator judgment is needed rather than a project-resource answer.

3. `Stop Condition`
- Confirmation that all branches in Requirements + ACs + Scope are resolved (or operator-triggered stop).

This is an optional planning stress test, not a lifecycle review lane or required gate. It may run before or after plan admission, at the operator's discretion, before implementation begins. It records no typed signoff and satisfies no prepare or delivery gate. **Review wave** / `wf-review-wave` remains the distinct workflow that runs an open wave's required implementation-review lanes and records typed evidence.

*Consider **Archetype review** as a stance-based alternative or complement to this plan-review pass when the plan's load-bearing surface is AC text precision rather than execution risk. Default seats: Sun Tzu, Yoda, Spock, Marcus Aurelius, Feynman. Use either; use both when the plan is high-stakes. Optional and operator-invoked. Seed: `236-archetype-council.prompt.md`.*

Guardrails:

- Do not loop indefinitely — stop as soon as Requirements + ACs + Scope branches are all resolved.
- Do not treat this as a required gate before `Prepare wave` or `Implement wave`; it is entirely voluntary.
- Do not ask questions about implementation details not captured in Requirements, ACs, or Scope.
- Do not introduce new scope or requirements during plan review; record emergent items as follow-on candidates.
- Do not repeat a question the operator has already answered (including partial answers from prior turns).
- Keep `--batch` output parallel to interactive output: same questions, same recommendations, same source citations — delivered as a list rather than one at a time.
