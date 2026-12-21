---
name: wf-implement-wave
description: Open a readied wave and coordinate multi-spec implementation with real-time AC and task tracking. The Implement wave workflow.
---

# Implement a wave (Wavefoundry skill)

This skill is a thin pointer: the workflow lives in `docs/prompts/implement-wave.prompt.md`. Read that document and follow it; do not improvise the steps from this summary.

- Prefer the `wf_implement_wave` MCP tool to open the readied wave and receive the ordered spec list and watchpoints.
- Show the final reviewed plan with `wf-explain` before editing, reusing visible coverage. After verification passes, automatically continue to Review wave unless an explicit handoff, implementation-only request, hold or review policy prevents it.
- Gate reminder: the stage gate applies before any code edit (spec, wave admission, recorded readiness); mark ACs and tasks as work completes, not at wave end.
- Single-spec variant: Implement spec (`docs/prompts/implement-spec.prompt.md`).
- When this work has two or more independent lanes or tasks, the host can run them as one scripted multi-agent run and that helps, use it, sized to the task, unless the operator or the project says not to; follow the **Scripted orchestration** bullet in seed 180 (`.wavefoundry/framework/seeds/180-implement-spec.prompt.md`) for briefs, recording and the fixed tree.
