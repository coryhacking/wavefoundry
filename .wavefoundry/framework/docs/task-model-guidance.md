# Choose a model for an assignment

Owner: Engineering
Status: active
Last verified: 2026-12-05

Use the operator’s approved models and the tools available to the worker. Start with the row that describes the decision the worker must make. Reassess when new evidence changes the difficulty or consequences.

The table uses family names. At dispatch, select an available model from that family using the identifier your host accepts.

| Assignment | Codex starting point | Claude Code starting point |
| --- | --- | --- |
| Inventory files or apply a bounded edit whose complete result can be checked | Luna | Sonnet |
| Implement a defined spec, diagnose an ordinary bug or independently review a bounded diff | Sol | Sonnet |
| Review a migration, authority boundary or architecture decision with material consequences | Astra | Opus |
| Verify visible behavior by interacting with the UI | Terra with browser or desktop tools | Sonnet with browser or desktop tools |
| Lead an open-ended investigation across components, such as an intermittent downstream upgrade failure with competing explanations | Astra | Fable when available |

Use a deterministic command directly when it answers the question. For visual verification, give the reviewer the original requirement and access to the running interface. If the tools are missing, route the check to an equipped worker or report the observation as outstanding. Select a capable available alternative when a suggested model is unavailable. Keep review independent and state any effect on coverage.

Use per-assignment model and reasoning-effort controls when available. Start at the host’s supported default effort and increase it for unresolved hypotheses or consequential tradeoffs. Record requested settings and observed identity in existing work notes when the host reports them. Record unknown identity as unknown. The same per-assignment choice applies to each worker in a scripted run: set model and effort per worker, not once for the whole run. Use lower effort for narrow checks on small changes and high effort for adversarial and synthesis roles.

## Evaluate a new model

Use these criteria for a new family or a new release of an existing family on either host.

1. **What does the assignment require?** Identify the inputs, context and tools the worker needs. For a screenshot check, verify that the worker can see the image and interact with the interface. For an investigation, check whether it can follow evidence across components and revise an incorrect hypothesis.
2. **What would a wrong answer cost?** Match reasoning depth to ambiguity, domain knowledge and the consequences of a missed error. For a migration review, include a realistic compatibility failure and check whether the reviewer detects it independently.
3. **How does it compare on our work?** Run the candidate and the current choice on representative assignments with the same inputs, tool access and acceptance criteria. Check correctness and consistency across repeated trials. Among models that meet the quality bar, compare time and measured cost per accepted result, including retries and human or reviewer rework. Use that evidence to update the starting point for the task class tested.

### Qualify a lighter model

Sonnet is the Claude starting point even for bounded tasks. An optional Haiku trial needs a complete independent check, such as a known fixture inventory with a reference manifest. Compare against Sonnet on the same assignment and acceptance criteria. Check missing and extra entries, accuracy, retries, reviewer effort and total time or measured cost per accepted result. Adopt lighter routing only for task classes where repeated trials meet the same quality bar. One successful inventory provides no evidence about architecture judgment or review independence.

Revisit the examples when host capabilities change or project evidence supports a different choice. Consult the [Codex model guide](https://learn.chatgpt.com/docs/model-selection) and [Claude Code model aliases](https://code.claude.com/docs/en/model-config#model-aliases).
