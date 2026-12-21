---
name: wf-prepare-wave
description: Confirm a wave's readiness before implementation (docs validation, gardening, lint, and the prepare-phase council gate). The Prepare wave / Ready wave workflow.
---

# Prepare a wave (Wavefoundry skill)

This skill is a thin pointer: the workflow lives in `docs/prompts/prepare-wave.prompt.md`. Read that document and follow it; do not improvise the steps from this summary.

- Prefer the `wf_prepare_wave` MCP tool: `dry_run` to validate, `ready` to record readiness without opening, `create` to prepare and open.
- The prepare-phase council review runs as the last prepare step; `council-readiness` must be recorded before the wave readies.
- Use `wf-explain` for the final reviewed plan before editing. Prepare alone ends at readiness.
- Gate reminder: only one wave may be OPEN at a time; readiness alone never takes that slot.
- When this work has two or more independent lanes or tasks, the host can run them as one scripted multi-agent run and that helps, use it, sized to the task, unless the operator or the project says not to; follow the **Scripted orchestration** bullet in seed 180 (`.wavefoundry/framework/seeds/180-implement-spec.prompt.md`) for briefs, recording and the fixed tree.
