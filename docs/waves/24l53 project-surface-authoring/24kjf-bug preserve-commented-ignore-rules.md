# Preserve operator comments beside managed ignore patterns

Spec ID: `24kjf-bug preserve-commented-ignore-rules`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-11-28
Wave: 24l53 project-surface-authoring

## Rationale

An isolated render with a custom comment, /wavefoundry-*.zip, and an unrelated rule moved the archive pattern into the managed block. The retained comment then described the unrelated rule.

## Product Intent

An operator can rerender surfaces while keeping their explanation beside the ignore rule it describes. This advances the project vision's first horizon of dependable local workflows.

## Requirements

1. In render_gitignore_block retain an exact current managed pattern outside the markers when it immediately follows an operator-authored comment. Retain the managed copy for canonical enforcement. Preserve contiguous operator comments and distinguish existing known framework comment headers.
2. Keep unannotated loose pattern folding and existing legacy cleanup. Honor the existing line-ending and canonical block placement contracts.

## Scope

Keep the annotated rule in operator space as well as the canonical block. Apply only to current managed patterns immediately following custom commentary.

## Acceptance Criteria

- [x] AC-1: On a real temporary Git repo with two custom comments, the archive pattern and an unrelated rule, rerender keeps the comment block immediately above its original pattern. A second render produces identical bytes.
- [x] AC-2: Unannotated duplicate and canonical framework header fixtures still fold. Test a blank-line separator, a custom negation and adjacent unrelated patterns. Compare git check-ignore outcomes against the prior renderer on the same inputs.
- [x] AC-3: Mixed or CRLF operator lines retain their existing line-ending behavior. The managed block still self-heals after an entry is removed.

## Tasks

- [x] Add a focused regression alongside RenderGitignoreBlockTests and pin existing loose-entry folding and legacy cleanup.
- [x] Implement the narrow adjacency rule, align seed 050 guidance if it describes unconditional folding, and replay actual git check-ignore and two renders in a disposable target.

## Agent Execution Graph

1. The implementer owns the renderer or validator changes and regression fixtures. The technical writer owns canonical guidance and checks its wording against the fixtures.
2. QA independently replays the documented boundary cases. The docs-contract reviewer compares public outputs with the source instructions. Both review roles are read-only.

## Serialization Points

- `.wavefoundry/framework/scripts/render_platform_surfaces.py`
- `.wavefoundry/framework/scripts/tests/test_render_platform_surfaces.py`
- `.wavefoundry/framework/seeds/050-agent-entry-surface-bootstrap.prompt.md`

## Affected Architecture Docs

N/A. The change refines the preservation rule inside the existing platform-surface writer.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Establishes the reported operator outcome. |
| AC-2 | required | Covers a distinct lifecycle or ownership boundary. |
| AC-3 | required | Protects existing consumers on repeat runs. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-11-28 | Readback: preserve an operator comment beside its exact loose managed pattern when rendering. Keep the canonical copy at the end and fold unannotated entries and old framework headers as before. | AC-1 through AC-3 exercise Git decisions, repeat rendering, line endings and self-healing in render_gitignore_block. |
| 2026-11-28 | Preserved the exact pattern following an operator comment. Seed 050 already directs operators to edit outside the canonical block. | All 14 RenderGitignoreBlockTests passed. The mixed-ending fixture reproduced the original failure, then passed repeat-render and repair byte comparisons. |
| 2026-11-28 | Replayed the HEAD renderer and the updated renderer on identical input in two Git repositories. | git check-ignore returned 0, 0, 0, 1 for the archive, negated archive, scratch path and unrelated file in both repositories. The archive rule occurred once before and twice after. |
| 2026-11-28 | Mutated the adjacency condition in memory in both directions. | The mixed-ending fixture caught unconditional folding. The blank-line fixture caught unconditional loose-pattern retention. |
| 2026-11-28 | Validated the existing behavior and reviewed the plan against the downstream report. | Scratch render began with operator comment, then unrelated rule. Existing test_folds_loose_managed_entries_without_duplicating uses unannotated entries. |

## Decision Log

| Date | Decision | Reason |
| --- | --- | --- |
| 2026-11-28 | Keep the annotated rule in operator space as well as the canonical block. Apply only to current managed patterns immediately following custom commentary. | Moving comments into the generated region would lose them on rewrite. Moving the canonical block could change last-match Git semantics. |

## Risks

Moving comments into the generated region would lose them on rewrite. Moving the canonical block could change last-match Git semantics.

## Session Handoff

See `docs/agents/session-handoff.md`.
