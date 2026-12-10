# Call for scripted orchestration from five more skills

Spec ID: `2591g-enh scripted-orchestration-more-skills`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-07
Wave: 2591h scripted-orchestration-more-skills

## Rationale

Wave 25a5t added seed 180's **Scripted orchestration** bullet and a per-host skill line on the council, prepare, implement and review skills. The line is rendered by `scripted_orchestration_line(skills_dir)` in `skill_document` for any registry entry whose `Skill.scripted_orchestration` flag is set. At planning, five more skills were judged good fits and deferred to this follow-up: `wf-code-cleanup` (whole-codebase sweep, a find-then-verify fan-out), `wf-techdocs` (writer plus independent fact suppliers), `wf-evaluate-decision` (red-team and council in parallel; the operator interview stays inline), `wf-plan-spec` (the required two or three independent approaches, for large changes) and `wf-envision` (advisory reviews by role). The operator chose to close 25a5t and plan these separately (2026-12-06: "option 1, close, commit and push, then plan the follow-up").

25a5t also produced one lesson the seed bullet does not yet state. A review workflow ran beside the post-repair full suite, and the machine load pushed a warm latency budget over its limit (`test_server_context_efficiency`, 40.0 ms against 14.5 ms); the file passed alone and the suite passed on a quiet rerun. The bullet's fixed-tree rule covers edits, not load.

## Product Intent

Operators whose agents run code cleanup, TechDocs, decision evaluation, large-spec planning or Envision get the same scripted-orchestration call, under the same rules, as the review and implementation skills; and agents stop running workers beside timing-sensitive test runs. Before: only four skills call for it, and nothing warns about load. After: nine skills carry the line, and seed 180 says not to run workers beside a timing-sensitive run. Boundaries: the line, its wording and its rules are unchanged; interactive, sequential and operator-owned skills stay without it; no gate or ledger change.

AC-1 establishes the skill coverage and AC-2 the load rule. Whether agents use it well can be observed only in later waves that use these skills.

## Requirements

1. The `Skill.scripted_orchestration` flag is set on the registry entries for `wf-code-cleanup`, `wf-techdocs`, `wf-evaluate-decision`, `wf-envision` and the plan-spec skill (vocabulary name `_vp_skill("plan-change")`), in addition to the four from 25a5t. The rendered line is unchanged; its "two or more independent lanes or tasks ... helps ... sized to the task" wording already keeps a small plan or a single-stance step from calling for it.
2. No other skill gains the flag. Interactive (`wf-review-plan`), sequential or operator-owned skills (`wf-close-wave`, `wf-close-spec`, `wf-package`, `wf-upgrade`, `wf-memory-review`, `wf-pause-wave`) and tool-only or explanation skills (`wf-stats`, `wf-explain`, `wf-guru`, `wf-plan-arc`) stay unchanged.
3. Seed 180's **Scripted orchestration** bullet gains one sentence: do not run workers beside a timing-sensitive test run, because machine load can fail timing budgets; run the suite alone. The existing bullet text is otherwise unchanged.
4. The `AGENTS.md` Skills paragraph and `docs/agents/platform-mapping.md` clause list the nine skills.

## Scope

**Problem statement:** five skills that fit scripted orchestration do not call for it, and seed 180 does not warn that workers running beside a timing-sensitive suite can fail it.

**In scope:**

- Five registry entries in `render_agent_surfaces.py` and the re-rendered skill files (15).
- One sentence in seed 180's **Scripted orchestration** bullet.
- `ScriptedOrchestrationSkillLineTests` and `ScriptedOrchestrationGuidanceTests` updates.
- `AGENTS.md`, `docs/agents/platform-mapping.md`, CHANGELOG.

**Out of scope:**

- Changing the line's wording or adding per-skill wording.
- Doc-gated rendering rules: skills whose backing prompt is absent still do not render.
- Coverage statements in reports (spec `259ka-enh coverage-statements-in-reports`) and the end-of-turn honest-account check (spec `259kb-enh honest-account-stop-hook`), both in this wave; the diff sensor is not planned.

## Acceptance Criteria

- [x] AC-1: Exactly nine registry skills carry the scripted-orchestration line: the four from 25a5t plus code cleanup, TechDocs, evaluate decision, Envision and plan spec, selected in the test through `_vp_skill` names or the registry entry, never by literal name alone. Oracle: `ScriptedOrchestrationSkillLineTests` asserts the flagged set equals those nine and that every other skill carries neither "Scripted orchestration" nor "Workflow tool"; it fails today because the flagged set has four.
- [x] AC-2: Seed 180's **Scripted orchestration** bullet says not to run workers beside a timing-sensitive test run. Oracle: `ScriptedOrchestrationGuidanceTests` asserts the phrase "timing-sensitive"; it fails today.
- [x] AC-3: The change's own suites and every test it adds pass, including the second profile for each touched test file; the documents this change authors or edits validate; and no failure elsewhere is attributable to this change.

## Tasks

- [x] Set the flag on the five registry entries (under `framework_edit_allowed`) and re-render the skills.
- [x] Add the seed 180 sentence (under `seed_edit_allowed`).
- [x] Update the two test classes.
- [x] Update `AGENTS.md`, `docs/agents/platform-mapping.md` and the CHANGELOG.

## Agent Execution Graph

1. Registry flags and seed sentence.
2. Tests, re-render, docs.
3. Guard tests, the touched test files in default, `second` and `declared` profiles, then one full run alone, with no review workers running beside it.

| Workstream | Owner | Depends On | Notes |
| --- | --- | --- | --- |
| change | implementer | — | Flags, seed sentence, tests, docs |

## Serialization Points

- `.wavefoundry/framework/scripts/render_agent_surfaces.py`
- `.wavefoundry/framework/scripts/tests/test_render_agent_surfaces.py`
- `.wavefoundry/framework/scripts/tests/test_shipped_reference_docs.py`
- `.wavefoundry/framework/seeds/180-implement-spec.prompt.md`
- `.claude/skills/`, `.codex/skills/`, `.agents/skills/`

## Affected Architecture Docs

N/A: five more registry flags and one guidance sentence; no module boundary, data flow or verification seam changes.

## Platform Behaviour

Rendered skill text and guidance only; identical on Windows, macOS, Linux and WSL2.

cross_platform_changed: false

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | The skill coverage the operator chose |
| AC-2 | important | The load lesson from 25a5t |
| AC-3 | required | Change-local verification |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-06 | Planned as the 25a5t follow-up at the operator's request | Wave 25a5t Scope (Out of scope) and Progress Log |
| 2026-12-06 | Readback: set `scripted_orchestration=True` on the five registry entries (plan spec via `_vp_skill("plan-change")`, the other four by literal name), extend the two test classes to the nine-skill set and the "timing-sensitive" clause, add the seed 180 sentence, re-render, and update the nine-skill lists in `AGENTS.md` and `docs/agents/platform-mapping.md`. Before: four skills carry the line; after: nine | Wave opened 2026-12-06 |
| 2026-12-06 | Implemented: `scripted_orchestration=True` on five more registry entries (nine flagged in total); seed 180 sentence "Do not run workers beside a timing-sensitive test run"; `ScriptedOrchestrationSkillLineTests` now expects the nine-skill set; "timing-sensitive" added to the seed clause test; the Envision bullet-count pin now counts three Envision bullets plus the orchestration line; nine-skill lists in `AGENTS.md` and `docs/agents/platform-mapping.md`. Focused: three skill suites OK (353 tests). Known-bad, in memory: five flags removed (16 failures), a tenth skill flagged (4), seed 180 without the sentence (1). Re-render waits for 259kb (watchpoint) | Session evidence |
| 2026-12-07 | Full default suite passed with 13,866 tests across 265 files and 17 skips. The second profile passed all nine changed test files and the line-ending census (1,089 tests, four skips). | Framework receipt `d3e5837c8206481700275fdc3f8a3eecc5f78affa38c11c08c24ed868db0d24a`. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-06 | Reuse the 25a5t line unchanged on five more skills | Planner default: the line's "two or more independent lanes or tasks ... helps ... sized to the task" wording already limits plan spec to large changes and keeps single-stance work out, so no per-skill wording or new mechanism is needed. Efficacy: replaying this session's planning, a large spec would have called for an approach panel and a small one would not | Per-skill wording (rejected: more surface, same effect); a "large changes only" flag for plan spec (rejected: the line's condition already does it) |
| 2026-12-06 | State the load lesson in seed 180 rather than in the test runner | Planner default: the failure came from agent scheduling, not the runner; one sentence where scripted runs are described reaches every host | A runner check for concurrent workers (rejected: cannot see other processes' intent; disproportionate) |

## Risks

| Risk | Mitigation |
| --- | --- |
| Plan spec calls for a workflow on small changes | The line's "two or more independent lanes or tasks" and "helps" conditions; reviewers check sizing in waves that use it |
| A doc-gated skill does not render in a project | Unchanged behaviour: the flag only affects skills that render |

## Session Handoff

See `docs/agents/session-handoff.md` for current session state.
