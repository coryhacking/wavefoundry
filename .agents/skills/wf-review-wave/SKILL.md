---
name: wf-review-wave
description: Run the open wave's required review lanes and record typed review evidence ahead of closure. The Review wave workflow.
---

# Review a wave (Wavefoundry skill)

This skill is a thin pointer: the workflow lives in `docs/prompts/review-wave.prompt.md`. Read that document and follow it; do not improvise the steps from this summary.

- Start from the `wf_review_wave` MCP tool for guided actions; record evidence with `wf_review_event` (dry-run first, then create).
- Reminder: review evidence is typed and executable; approvals bind to the current receipt and lapse when the reviewed surface changes.
- Include the delivery walkthrough from `wf-explain` in the review report.
- Compare the actual result with the reviewed plan. Explain repairs, evidence and remaining decisions with the verdict. Leave closure to the operator.
- When this work has two or more independent lanes or tasks, the host can run them as one scripted multi-agent run and that helps, use it, sized to the task, unless the operator or the project says not to; follow the **Scripted orchestration** bullet in seed 180 (`.wavefoundry/framework/seeds/180-implement-spec.prompt.md`) for briefs, recording and the fixed tree.
