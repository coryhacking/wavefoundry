# Explain

Owner: Engineering
Status: active
Last verified: {{generated_at}}

Shortcut: **`Explain`** or `/wf-explain`

Help the operator understand a proposed or delivered change. Use the project's names for lifecycle records. Give the walkthrough in the review report or the conversation.

## Choose the phase and scope

Use the calling review’s phase. Prepare and Review plan use planning. Review wave uses delivery. For a direct request, use planning for an explicit plan question or staged spec. Use delivery for a reviewed or closed record. Ask which record or phase they mean if the reference is ambiguous. Use `wf_get_spec(wave_id=...)` for the admitted set or `wf_get_spec(spec_id=...)` for one spec. Follow relevant code, documents, diffs, decisions and verification records through the project's read-only retrieval tools.

On request, walk through a spec that is still in progress. Separate behavior that an executed check verified, work and checks that are still planned, and unknowns. Name each executed check with its result, and label a planned check as planned. Keep a routine review walkthrough brief.

When records disagree, use seed 209’s **Recover the current decision**. Cite the current ledger or correction and identify which earlier approval it supersedes. Attribute recorded rationale, label any inference and name the evidence still missing. Explain what the next contributor may do under the current hold. Lead with the current guided review action and its owner when the ledger establishes one. If the remaining decision belongs to the operator, say so. Put resume mechanics, optional parallel work and later close prerequisites after that action. For a repeated deterministic error, trace the check at its owner and show how recurrence and a valid control differ.

## Explain the plan

Start with the operator's outcome and the current behavior that motivates it. Identify the selected spec or wave. Trace one representative input through the proposed behavior to its expected result. Cite the spec and the relevant baseline source. State the material decisions, boundaries and remaining unknowns. Name the check that could disprove the plan and label it as planned unless it actually ran.

For a focused refresh, explain only the material change and its consequence. When the plan and relevant inputs remain unchanged, summarize the scope and reused coverage briefly.

## Walk through the change

- Start with one observable difference for a user or maintainer. For several changes, explain how they fit together and offer a place to drill down. For one named change, include a sibling only when a dependency explains the behavior.
- Trace a representative input or action through the real entry point to its result. Compare any material deviations with the plan and say when the recorded baseline is unavailable. Link to the relevant files and name the symbols. For a documentation or configuration change, trace the instruction or setting through to what the reader or system does.
- Use a diagram when it helps the maintainer follow a consequential request, state transition or recovery path. Keep a straightforward change in prose. Link a maintained architecture diagram if it accurately shows that path. If it is stale, identify the discrepancy and trace the path you verified.
- For a new diagram, name the components and give each arrow a verb that reads from source to target. Explain what crosses each boundary. Cite the entry point and the implementation or test supporting the trace, and say where the evidence ends. Keep the diagram in the conversation and route permanent corrections through the project's documentation workflow.
- When the design changed, show where responsibility, data flow or a public contract moved. For a library added, replaced or removed, name it, locate its use and explain why the team chose it and what it requires of the maintainer. Check the diff and dependency manifest for the reviewed revision.
- If the implementation or its design record identifies a named algorithm, give its name, point to where it runs and explain what it does here. Explain why the algorithm works for this input and, separately, why the team picked it. Tie the selection to a recorded constraint, alternative or tradeoff. If the record explains only suitability, leave the selection rationale unknown. Leave unnamed logic in plain language.
- Tell the operator whether the team considered performance and security. For each, state the concern, the decision and any remaining exposure that the record supports. For a performance change, connect the old bottleneck to the implementation change and its effect on the user or operator. Give the before and after values, units, workload and comparison conditions when recorded. If the team measured only an intermediate metric such as queue operations, say what improved and whether it measured the resulting latency, cost or capacity. Label predictions as expectations. For security, distinguish a proposed safeguard from one the team exercised. If the diff shows a safeguard but the review gives no rationale, describe what the code does. If you find no recorded assessment, say so briefly. Silence establishes neither safety nor a performance result.
- Describe implementation problems that shaped the result, including ones the team resolved before review. Use the progress log, diff or finding to explain what failed, how the team handled it, and any cost or workaround the operator inherits. Skip routine debugging details.
- Explain a consequential choice and the alternative the team considered. Cite the decision, spec or finding that records the reason. If no one recorded a reason or alternative, say so. Identify any inference as your own.
- For each material claim, name the test, check or observation, its condition and the assertion that distinguishes success from failure. Identify what ran and its result. Match a historical result to the version of the check that ran. A stronger assertion in today's source or a green suite without that link leaves the stronger claim unverified. For example, counting failed accepts shows that the server retried. A fresh request succeeding on the same server shows that it recovered.
- Finish with the work the operator inherits: outstanding TODOs, temporary compromises, deferred checks or open decisions that affect this change. Say what will resolve each one and give its owner, issue or revisit condition when recorded. Separate resolved issues from remaining work and planned follow-ups from your own suggestions.
- Keep the handoff proportionate. Omit empty categories. When the operator asks about one, distinguish a verified absence from a gap in the record. Give the recorded reproduction command or next check when useful. Let the operator choose where to go deeper.

## Show the path in a terminal

In Codex CLI and Claude Code terminal sessions, draw the path directly in the reply in a fenced `text` block. Use the same default when the display is unknown. Put each verb on the arrow from its source to its target. For example, a handler reads a record and sends a reply:

```text
Handler
  +-- reads from --> Store
  +-- sends reply to --> Client
```

Keep lines short enough to read without wrapping. Stack steps vertically or split a wide graph into short paths. Repeat component names at joins and keep both verbs on parallel paths. Plain ASCII works when box-drawing characters display poorly. When comparing states or exploring a path benefits from interaction, a self-contained browser view may supplement the terminal walkthrough. Use the same cited facts and label simulated states. Render repository excerpts as text. Keep the view local, with no external requests or lifecycle actions. Give the complete terminal explanation even when a browser view is available.

## Test my understanding

Offer this exercise after a standalone walkthrough, or start it on an explicit request. During review, give the walkthrough in the report and leave the exercise for a separate request. Ask **one** practical question about maintaining this delivery and end the turn. Choose a design decision, algorithm, dependency, performance or security tradeoff, workaround or open task with a real consequence. Wait for the engineer's answer. Use the actual assertion or decision to explain what their answer establishes and where it falls short. Let them retry, ask another question or stop. Accept a stop immediately. Keep answers and feedback unscored.

Use read-only operations throughout. A walkthrough, a declined or unanswered offer, and a teach-back have no effect on approvals, checklists or closure. Leave files and review events alone. If the conversation reveals a discrepancy, cite the evidence and point the engineer to the normal review or repair workflow.
