# Instruction Surface Audit Fixes

Spec ID: `25y03-enh instruction-surface-audit-fixes`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-13
Wave: `25y1c instruction-surface-audit-fixes`

## Rationale

A prompt audit of the Claude Code instruction surface ran on 2026-12-13 against Opus 5.5. It found no dated pressure language, thinking scaffolds or verification rituals. It found stale facts, one routing conflict and some repetition. The operator chose to fix all of them except the `wf-upgrade` approval gate, which stays as written.

- `AGENTS.md` § Agent platform routing lists the "Current entries" of the skill set without `wf-contract` and `wf-explain`, both of which are in `render_agent_surfaces.SKILL_REGISTRY`. The next sentence says "Both are available after seed 100…" after a list of five doc-gated entries; only `wf-techdocs` and `wf-envision` are described as rendering once their prompt exists.
- The retrieval-intent reminder in seed 050 § Codebase and documentation questions and in `AGENTS.md` tells agents to route delegated code work through "a role-typed agent (`implementer`/`guru`)", and seed 050's `wave-coordinator.md` guidance says "(`implementer`, `guru`, a builder specialist)". Claude Code has no `implementer` subagent. The reminder also restates the pre-flight question that the section opens with. `RoutingGuidanceTextTests.DELEGATED_CLAUSE` pins the reminder byte for byte in both files.
- On Claude Code, the `guru` subagent description says "PROACTIVELY use" for every code or documentation question that needs an investigation. Seed 050's Claude Code host template ("`CLAUDE.md` must tell the main agent to delegate large code/doc investigations to the **guru** subagent") and the generated `CLAUDE.md` block (`render_agent_surfaces.CLAUDE_AUTO_GURU_SECTION`: "when the investigation is large or would flood the main thread") say to delegate only large ones. The operator chose the subagent's rule: the main session delegates every investigation to the `guru` subagent.
- `render_agent_surfaces.WF_GURU_SKILL_BODY` step 1 tells the agent to read `AGENTS.md` § auto-Guru, and its note calls the skill "the default path" for code and docs questions. On Claude Code, `AGENTS.md` is already loaded through the `CLAUDE.md` import, and once the main session delegates every investigation, the skill applies only inside the `guru` subagent or when that subagent is unavailable.
- `docs/design-system/AGENTS.md` ends with a comment that "Split B will extend this file" with microcopy, icon, form validation and state pattern lookup rules. Split B (spec 12arn, wave 12as1) was delivered, and `content/microcopy.json`, `icons/_index.json`, `validation-patterns/` and `state-patterns/_index.json` exist, but the rules were never added. `microcopy.json` and `icons/_index.json` hold empty lists.
- An empty `wf-interrogate-plan` folder remains under `.claude/skills`, `.codex/skills` and `.agents/skills`, left from the retired skill. The renderer removes a retired skill's folder only in the pass that deletes its `SKILL.md` (`_judge_stale_skill_paths` lists only present files), so it never revisits these. They load nothing and git does not track them.

No behavior contract changes; no contract indexed in `docs/architecture/contracts/index.md` promises the delegation rule, the `wf-guru` steps or the design-system agent rules.

## Product Intent

Agents working in Wavefoundry and in target repositories get instructions that match the installed skills and subagents and agree with each other. On Claude Code, the main session hands every code or documentation question that needs an investigation to the `guru` subagent, when available. Otherwise the main session follows `docs/agents/guru.md` directly. Direct lookups, lifecycle commands and `wf-explain` walkthroughs stay in the main session.

## Requirements

1. The `AGENTS.md` skill paragraph classifies skills by `SKILL_REGISTRY.requires_doc`. `wf-explain` is ungated. `wf-contract` requires `docs/prompts/author-behavior-contract.prompt.md` (installed when missing during full render). The sentence about seed 100 names `wf-techdocs` and `wf-envision` instead of "Both".
2. The retrieval-intent reminder in seed 050 and in `AGENTS.md` names role-typed agents by what the host defines (for example `guru`, or an `implementer` where the host provides one) and refers back to the pre-flight question instead of restating it. Each file keeps its own tool list. Seed 050's `wave-coordinator.md` guidance gets the same host-defined wording. `RoutingGuidanceTextTests.DELEGATED_CLAUSE` is updated to the new clause.
3. `CLAUDE_AUTO_GURU_SECTION` tells the main session to delegate every code or documentation question that needs an investigation to the `guru` subagent. If unavailable, the block itself tells the main session to follow `docs/agents/guru.md` directly. It keeps direct lookups and wave lifecycle commands in the main session. Seed 050's Claude Code host template states the same rule. The rendered `CLAUDE.md` block matches.
4. On the Claude skill host only, the rendered `wf-guru` skill drops the step that reads `AGENTS.md` and says that on Claude Code the main session delegates the investigation to the `guru` subagent, so these steps apply inside that subagent or when it is unavailable. `skill_document` applies this per host, as it already does for the manual-only key and the orchestration line. The `.codex/skills` and `.agents/skills` copies are unchanged.
5. `docs/design-system/AGENTS.md` replaces the Split B comment with lookup rules for microcopy (`content/microcopy.json`), icons (`icons/_index.json`), form validation (`validation-patterns/`) and states (`state-patterns/_index.json`). Each rule follows the file's pattern: check the index, use a match, and otherwise propose an addition and record the gap, since two of the indexes are empty.
6. The empty `wf-interrogate-plan` folders under all three skill hosts are removed.
7. `CHANGELOG.md` records the delegation change, the Claude `wf-guru` wording and the routing-reminder wording under `## [1.60.0] - Unreleased` → `### Changed`, as plain sentences ending "Wave 25y1c.".
8. Keep named plan, spec and wave walkthroughs in the main session with `wf-explain`, including proposed work, delivered work and teach-back. Route investigative questions such as “explain how authentication works” by intent. State this distinction in the Claude block, Claude skill and seed 050 host guidance. Give walkthroughs priority even when they require evidence. Exclude them from both proactive Claude Guru descriptions and the matching seed subagent template.

## Scope

**Problem statement:** The instruction surface has stale facts, one conflict on when to delegate, and repeated text. On Opus 5.5 these cost turns, or send the agent to a subagent that does not exist.

**In scope:**

- Seed 050: the retrieval-intent reminder, the `wave-coordinator.md` guidance clause, and the Claude Code host template's `CLAUDE.md` rule and Guru subagent description.
- `AGENTS.md`: the retrieval-intent reminder and the skill paragraph.
- `render_agent_surfaces.py`: `CLAUDE_AUTO_GURU_SECTION`, both Claude Guru descriptions, the Claude-host `wf-guru` wording in `skill_document`, and tests in `test_render_agent_surfaces.py` including `RoutingGuidanceTextTests.DELEGATED_CLAUSE`; the regenerated `CLAUDE.md`, `.claude/agents/guru.md` and `.claude/skills/wf-guru/SKILL.md`.
- `docs/design-system/AGENTS.md`, the three empty folders, and `CHANGELOG.md`.

**Out of scope:**

- The `wf-upgrade` skill's approval gate (the operator kept it).
- `AGENTS.md` tier 1, which tells any host's main session to run the Guru workflow; the Claude `CLAUDE.md` rule is the narrower host override.
- Seed 050's Codex `wf-guru` template and Cursor template (`_CURSOR_GURU_TEMPLATE`), including the Cursor "large investigations" line; they are other hosts.
- Seed 211, `docs/agents/guru.md` and seed 180 wording on the pre-flight question and role-typed agents; seed 180 already gives the fallback of carrying the directive in the subagent prompt.
- Seed 040's instruction to mark Split B sections in a new design-system stub.
- Plugin and synced Anthropic skills.

## Acceptance Criteria

- [x] AC-1: Every skill in `SKILL_REGISTRY` is named in the `AGENTS.md` skill paragraph in the correct group by `requires_doc` (including the Guru role document), and the paragraph no longer says "Both are available".
- [x] AC-2: `test_carriers_permit_direct_retrieval_and_keep_delegated_clause` asserts the new clause in seed 050 and `AGENTS.md` and fails on today's files; neither file contains "role-typed agent (`implementer`/`guru`)" or "ask the pre-flight question again", and seed 050's `wave-coordinator.md` guidance no longer names `implementer` unconditionally.
- [x] AC-3: A test renders the Claude block through `render_agent_surfaces` into a temporary root, fails on today's code, and asserts that the block names `guru` for every investigation, keeps direct lookups and wave lifecycle commands in the main session, and contains neither "when the investigation is large" nor "flood the main thread". Also render with `CLAUDE.md` and `docs/agents/guru.md` but no `.claude` directory. Both blocks and seed 050 must give the direct fallback. The second fixture must lack both native Guru surfaces. Seed 050 drops "delegate large".
- [x] AC-4: A test loops over `SKILL_HOSTS` through `skill_document`: the Claude copy of `wf-guru` contains no "Read `AGENTS.md`" step and states the delegation and fallback, and the `.codex/skills` and `.agents/skills` copies equal today's text.
- [x] AC-5: After `wf render-surfaces`, a second run with `--manifest` under the wave work folder lists none of `CLAUDE.md`, `.claude/agents/guru.md` or the `wf-guru` skill files, and `git diff` on rendered files shows only the intended lines.
- [x] AC-6: `docs/design-system/AGENTS.md` has no "Split B will extend" comment, and every path its new rules name exists.
- [x] AC-7: After the final render, `ls -d` finds no `wf-interrogate-plan` folder under `.claude/skills`, `.codex/skills` or `.agents/skills`.
- [x] AC-8: `test_render_agent_surfaces.py` passes under the default profile and `--profile second --file test_render_agent_surfaces.py`, the full framework suite passes once before close, no `__pycache__` appears under `.wavefoundry/framework/`, and docs lint is clean.
- [x] AC-9: Tests on rendered `CLAUDE.md`, Claude `wf-guru` and seed 050 keep plan, spec and wave walkthroughs with `wf-explain` in the main session and distinguish investigative explanations. Assert paired examples with explicit priority and check walkthrough exclusions in both proactive Claude descriptions and seed 050’s subagent template. Leave `wf-explain` unchanged.

## Tasks

- [x] Open `seed_edit_allowed`; edit seed 050's retrieval-intent reminder, `wave-coordinator.md` clause and Claude Code host rule and subagent description; close the gate.
- [x] Apply the reminder clause to `AGENTS.md`, keeping its tool list, and fix the skill paragraph.
- [x] Open `framework_edit_allowed`; update `DELEGATED_CLAUSE` and write the failing tests for AC-1, AC-3, AC-4 and AC-9; update `CLAUDE_AUTO_GURU_SECTION` and both Claude Guru descriptions and skill body; close the gate.
- [x] Run `wf render-surfaces`, then the AC-5 manifest check.
- [x] Rewrite the end of `docs/design-system/AGENTS.md`.
- [x] Remove the three empty folders and run the AC-7 check.
- [x] Add the CHANGELOG entries.
- [x] Run the targeted tests on both profiles, then the full suite last.

## Agent Execution Graph

One implementer works in sequence; the edits are small enough that splitting them would cost more than it saves.

| Workstream | Owner | Depends On | Notes |
| ---------- | ----- | ---------- | ----- |
| seed-and-agents-md | implementer | — | seed gate |
| renderer-and-tests | implementer | seed-and-agents-md | framework gate; the pinned clause test reads seed 050 and `AGENTS.md` |
| render-and-docs | implementer | renderer-and-tests | regenerate, design-system file, folders, changelog |
| verification | implementer | render-and-docs | targeted tests, full suite last |

## Serialization Points

- `.wavefoundry/framework/seeds/050-agent-entry-surface-bootstrap.prompt.md`
- `.wavefoundry/framework/scripts/render_agent_surfaces.py`, `.wavefoundry/framework/scripts/tests/test_render_agent_surfaces.py`
- `docs/design-system/AGENTS.md`
- Root files: `AGENTS.md`, `CLAUDE.md`, `CHANGELOG.md`.

## Affected Architecture Docs

N/A: wording in rendered instruction surfaces and renderer constants; no boundary, flow or verification change.

## AC Priority

| AC   | Priority     | Rationale |
| ---- | ------------ | --------- |
| AC-1 | required     | Stale fact the agent reads every session |
| AC-2 | required     | Names a subagent that does not exist on Claude Code; pinned by a test |
| AC-3 | required     | Operator decision on delegation; the test proves the conflict is gone and the limits hold |
| AC-4 | important    | Claude skill wording matches the delegation rule |
| AC-5 | required     | Rendered surfaces must match their source |
| AC-6 | important    | Rules for files that already exist |
| AC-7 | nice-to-have | Leftover folders that load nothing |
| AC-8 | required     | Verification |
| AC-9 | required | Preserve walkthrough routing |

## Progress Log

| Date | Update | Evidence |
| ---- | ------ | -------- |
| 2026-12-13 | Planned from the prompt audit and the operator's three scope decisions. | Prompt audit report in session; operator answers |
| 2026-12-13 | Readiness round 1: code, QA, docs-contract and red-team all requested changes. Revised before any approval was recorded: added the pinned clause test, seed 050 line 271 and the `wave-coordinator.md` clause; scoped the Claude block to the main session with its carve-outs; made the `wf-guru` change Claude-host only; covered all three empty folders; restated AC-5 and AC-7 as real checks; named the CHANGELOG section. | `.wavefoundry/work/25y1c/readiness/` |
| 2026-12-13 | Readiness recheck: all four seats approve. Implementation readings, scope unchanged: (1) keep `WF_GURU_SKILL_BODY` as the registry body and vary only the Claude copy inside `skill_document`, because `RoutingGuidanceTextTests._host_surfaces` selects the skill by that constant (CR-7). (2) AC-4 asserts literals: on `.codex` and `.agents` the "1. Read `AGENTS.md` §" step and the "default path" note are present and the delegation sentence absent; on Claude the reverse. No comparison against the edited constant (CR-8, QA-R1, RT-5). (3) AC-3 asserts the "main session" addressee as a literal (RT-2). (4) The Claude `wf-guru` paragraph says the `guru` subagent follows `docs/agents/guru.md` and that these steps are for the main session only when the subagent is unavailable; it does not imply the subagent loads the skill (RT-3). (5) Add an `assertNotIn` on seed 050 for "(`implementer`, `guru`, a builder specialist)" (QA-R2). (6) Derive the AC-1 skill list from `SKILL_REGISTRY` names at delivery (RT-9). (7) The 1.60.0 section has only `### Added` and `### Fixed` (checked); add `### Changed` (DC-R1). | `.wavefoundry/work/25y1c/readiness/*-recheck.json` |
| 2026-12-13 | Council chair approves, intent fit `establishes`. Readings: (8) the Claude `wf-guru` body opens with the redirect to the `guru` subagent, since its shared description still says "PROACTIVELY use" (CH-1). (9) The new `CLAUDE.md` bullet reads as the main session's override of `AGENTS.md` tier 1 (CH-2). (10) The AC-3 test also asserts that seed 050 no longer contains "delegate large" (CH-3). | `.wavefoundry/work/25y1c/readiness/council-chair.json` |
| 2026-12-13 | Revised skill eligibility and routing after plan review. Refresh readiness before implementation. | AC-1, AC-3, AC-4, AC-9 |
| 2026-12-13 | Extended AC-9 to proactive descriptions after the code reviewer reproduced the missing exclusion. | Claude native selection precedes reading the skill body. |
| 2026-12-13 | Readback: preserve registry gates and other hosts. Test Claude routing with and without native surfaces, refresh previous descriptions and verify both renders. | Revised readiness approved. Use real renderer fixtures and remove only empty directories. |
| 2026-12-13 | Updated the Claude routing, managed description migration, inventory, lookup rules and release notes. Removed three empty directories. Only the intended three Claude files changed on render. The second render wrote nothing. | `.wavefoundry/work/25y1c/` contains both manifests and renderer logs. Both profiles passed with 256 tests each and three skips on the second profile. |
| 2026-12-13 | Full run reported three failures in the shared byte expectation in `test_declared_extension_skills.py`. Updated that test helper for Claude Guru only. Its focused run passed all 69 tests. The operator deferred a further full run. AC-8 remains open. | `.wavefoundry/work/25y1c/full.log` records 14,147 tests and 17 skips. Live host selection was not exercised. |
| 2026-12-14 | Verified combined framework tree with 2608i. Full runner reported 14,157 tests and 17 skips. Both profiles passed targeted renderer checks. No framework bytecode directories. Documentation validation passed with one AC wording advisory. | Receipt 750fb6f957c2aa13608c59f09477745feff354b136eacf3ca6fb8ede6d667fe7 |

## Decision Log

| Date | Decision | Reason | Alternatives |
| ---- | -------- | ------ | ------------ |
| 2026-12-13 | The main session on Claude Code delegates every code or documentation investigation to the `guru` subagent. | Operator decision. The subagent description already says so. | Delegate only large investigations (the audit's recommendation); leave the conflict. |
| 2026-12-13 | Keep the `wf-upgrade` approval gate as written. | Operator decision; a manual-only skill the operator owns, backed by the edit gates. | Name the gated actions. |
| 2026-12-13 | Change the `wf-guru` skill on the Claude host only. | The operator's choice; red-team showed the Claude copy must also stop calling itself the default path once the main session delegates, which other hosts do not do. `skill_document` already varies per host. | Remove the step from the shared body for all three hosts. |
| 2026-12-13 | Remove the empty folders by hand; no renderer change. | The renderer already removes a retired skill's folder when it deletes the file; these were emptied outside that pass. | Make the renderer sweep empty retired folders. |
| 2026-12-13 | Route by intent and include fallback in the entry file. | Native surfaces can be absent and walkthroughs use `wf-explain`. | Rely on the skill alone. |

## Risks

| Risk | Mitigation |
| ---- | ---------- |
| Delegating every investigation spawns more subagents on Opus 5.5 and costs more tokens. | Accepted by the operator; direct lookups and lifecycle commands stay in the main session. |
| An “explain” request could bypass the intended workflow. | AC-9 checks both intents. |
| Subagents also load `CLAUDE.md` and could read the rule as theirs. | The block addresses the main session explicitly; AC-3 pins that wording. |
| Target repositories keep the old `AGENTS.md` reminder until seed 160's agent merge runs on upgrade. | Seed 050 is the source. Wording only; not verified on Windows, Linux or WSL2. |

## Session Handoff

See `docs/agents/session-handoff.md` for current session state.
