# Jev article prompts

Owner: Engineering
Status: active
Last verified: 2026-12-19

Source — Nick Babich, [Jev can 10x your Claude Code](https://uxplanet.org/jev-can-10x-your-claude-code-ddb5752a5db2), UX Planet, November 17, 2026. The operator supplied the article text. These two prompt transcripts preserve the author's examples for comparison. The automation section gives examples without a third complete prompt.

These examples assume a configured service. They are reference material only. The [independent pilot](../arcs/26f2c%20prompt-first-orchestration/arc.md) uses its own instructions. It sends no requests to Jev and assumes no calibrated confidence threshold.

## Claude AI model router

```text
Build me a **model router for product design tasks** using Jev,
already configured in my workspace.

The goal is to automatically assign each task to the cheapest
AI model capable of producing high-quality design work.

**1. Classify design tasks**

For each message, Jev selects the lowest sufficient capability level:

- **Tiny:** UX copy edits, naming, simple design questions, component properties.
- **Standard:** UX writing, design critiques, basic wireframes, component specifications.
- **Advanced:** Multi-screen UI design, interactive prototypes, design system development, UX research synthesis.
- **Expert:** Complex product architecture, end-to-end UX strategy, accessibility audits, high-stakes design decisions.

**2. Route to available models**

Map each level to an available model, from cheapest to most capable. Create one helper agent per level. If fewer models are available, merge levels. Every helper must identify the model used at the end of its response.

**3. Routing rules**

- Delegate only when Jev's confidence is at least 70%.
- Handle ambiguous requests and short, context-dependent follow-ups directly.
- Consider task complexity, required design reasoning, visual fidelity, and implementation effort.
- Never interrupt the workflow. If routing fails or times out, process the request normally.

**4. Controls and monitoring**

Provide ON/OFF commands (OFF by default) and a status
command showing task counts by level, models used, and
cumulative Jev costs.

**5. Environment compatibility**

Verify whether per-message model switching is supported.
If not, implement the closest working alternative and clearly
explain its limitations.

**6. Real-world testing**

Test with 10 messages: 8 product design tasks covering all
four levels, plus 2 contextual follow-ups
(e.g., "Make it more accessible" or "Use the same component style").
Display classifications, confidence scores, selected models, and
routing decisions in a table.

**7. Activation and privacy**

Leave routing OFF after testing and provide the exact command
to activate it. Explain that routed messages pass
to Jev's provider and advise disabling routing for
confidential product designs, proprietary research, or
sensitive business information.
```

## Claude skill selector

```text
Build a **skill picker for product design workflows** using Jev,
already configured in my workspace.

The goal is to automatically identify the most relevant design
skill without loading unnecessary instructions.

**1. Build a skill index**

Scan all installed skills and create a compact directory
containing each skill's name and a one-line description of its purpose.
Include skills related to UI design, UX research, prototyping,
design systems, accessibility, and frontend development.

**2. Match requests to skills**

For each new design request, send Jev the request and skill
directory. Ask it to select the single best skill or return
**"None"** if no suitable match exists.

Consider the task's intent, required deliverable, design
complexity, and workflow stage.

**3. Selection rules**

- If confidence is ≥70%, load the selected skill and briefly report its name and confidence score.
- Below 70%, use the workspace's default skill-selection process.
- Never force a match or load unrelated skills.
- Jev only selects skills; it never executes them or generates design outputs.

**4. Large skill libraries**

If the directory exceeds Jev's context limit, classify skills into groups and perform a final selection among the best candidates.

**5. Controls**

Provide a command to test routing on demand and an optional automatic mode (OFF by default). Routing must never block requests or noticeably delay design work. Fall back to normal selection if Jev fails.

**6. Validation**

Test with 10 realistic product design requests covering UI generation, UX audits, component design, design systems, accessibility, research synthesis, prototyping, and design-to-code.
Report results in a table showing:
- Design request
- Selected skill
- Confidence
- Correctness (pass/fail)

For incorrect matches, suggest improved one-line skill descriptions to increase routing accuracy.

**7. Activation**

Show the exact commands for testing, enabling, and disabling automatic routing. Leave automatic routing OFF after setup.
```
