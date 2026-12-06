# Model selection by assignment

Spec ID: `257gn-enh task-model-guidance`
Spec Status: `complete`
Owner: Engineering
Status: complete
Last verified: 2026-12-05
Wave: 257go

## Rationale

Coordinators have task-fit principles but lack concrete starting points when choosing models.

## Product Intent

A coordinator on Codex or Claude Code can select an available model for a specific assignment and explain the choice. A maintainer can update examples in one shipped reference.

## Requirements

1. Give distinct examples for bounded, ordinary, visual, high-consequence and open-ended work. Cover Fable and start Claude bounded work on Sonnet.
2. Limit Haiku to optional trials whose complete output can be checked independently. Require task-specific quality evidence before recommending routine use.
3. Keep operator choices, host capabilities, independent review and actual execution evidence authoritative.

## Scope

Ship an advisory framework reference and link it from canonical orchestration and platform guidance across install and upgrade.

## Acceptance Criteria

- [x] AC-1: A coordinator can resolve bounded inventory, ordinary implementation, visual QA and ambiguous upgrade investigation examples for each host.
- [x] AC-2: An unavailable model or missing visual tool produces an explicit capability decision. A Haiku trial includes an independent correctness check and a comparison that accounts for rework.
- [x] AC-3: The self-hosted, new-install and upgrade instructions reach the same shipped guidance.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Core routing guidance. |
| AC-2 | required | Preserves quality. |
| AC-3 | required | Reaches installed projects. |

## Tasks

- [x] Write the shared reference and connect canonical and self-hosted entry points.
- [x] Trace install and upgrade paths and exercise representative routing decisions.

## Agent Execution Graph

The implementer writes the guide, then independent reviewers check the scenarios and publication paths.

## Serialization Points

- `.wavefoundry/framework/docs/`, `.wavefoundry/framework/seeds/`, `docs/agents/platform-mapping.md`

## Affected Architecture Docs

Existing platform mapping describes the guidance. Runtime interfaces stay compatible.

## Decision Log

A single shipped reference permits model updates. Fixed role defaults would misroute mixed assignments. Copying tables into each host wrapper would allow versions to drift.
