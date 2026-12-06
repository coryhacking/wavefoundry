---
name: wf-council
description: Convene an on-demand review on one artifact, choosing among the role-based Wave Council, the stance-based Archetype Council, and standalone Red-team review. Not the open wave's required lanes (Review wave) and not Review plan, the optional spec or current-wave stress test whose aliases are Interrogate this plan and Stress-test this plan.
---

# Convene a review council (Wavefoundry skill)

This skill is a router: pick the review form that fits the artifact, then read and follow that form's prompt doc. The full chooser table lives in `docs/prompts/archetype-council.prompt.md`.

- Code, architecture, or trust-boundary artifact: **Council review**, `docs/prompts/council-review.prompt.md`.
- Prose, naming, AC formulation, or decision narrative: **Archetype review**, `docs/prompts/archetype-council.prompt.md`.
- One sharp adversarial challenge on a single artifact: **Red-team review**, `docs/prompts/red-team-review.prompt.md`.
- These on-demand reviews record no lifecycle signoffs and satisfy no gate; when a prompt directs recording against a wave, use the `wf_review_event` MCP tool.
- Boundary: the open wave's REQUIRED review lanes run under Review wave (`wf-review-wave`), and a spec or current wave record gets Review plan (`wf-review-plan`; aliases: Interrogate this plan, Stress-test this plan) before implementation; this router is for on-demand reviews outside both.
- When this work has two or more independent lanes or tasks, the host can run them as one scripted multi-agent run and that helps, use it, sized to the task, unless the operator or the project says not to; follow the **Scripted orchestration** bullet in seed 180 (`.wavefoundry/framework/seeds/180-implement-spec.prompt.md`) for briefs, recording and the fixed tree.
