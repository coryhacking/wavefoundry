# Guidance for scripted multi-agent orchestration

Spec ID: `25a5s-enh scripted-multi-agent-orchestration-guidance`
Spec Status: `complete`
Owner: Engineering
Status: complete
Last verified: 2026-12-06
Wave: 25a5t scripted-orchestration-guidance

## Rationale

Some agent hosts can now run a script that starts several workers in the background, passes one stage's results to the next and returns a single result at the end. Claude Code's Workflow tool is one example. That host's own rule runs it only on an explicit opt-in, which includes a skill the user invoked whose instructions call for a workflow. Prepare wave, Review wave and Wave Council already follow the shape such a script runs well: independent review lanes in parallel, then a separate check of each lane's findings, then a council-chair synthesis.

Seed 180 **Host-neutral orchestration** covers delegation one worker at a time: briefing, tool access, model choice per task, serialized writes, fresh contexts for independent review, and integrated evidence. Seed 209 **Typed authoring and human view** already makes the coordinator the writing hand for every typed review event, with the actor naming the lane whose judgment is recorded. Neither says anything about a run the coordinator cannot watch while it works, whose workers all finish before the coordinator sees anything, and that can stop partway. Three gaps follow (verified 2026-12-06: no file under `.wavefoundry/framework/` mentions scripted or multi-agent orchestration; the readiness red-team seat repeated the search):

1. The tree under review. A background run reviews a tree the coordinator might edit meanwhile, which voids the reviewed-tree fingerprint.
2. A run that stops partway. Some lanes return and some do not; nothing says what the missing lanes mean for approvals.
3. Checker stages. Such a script naturally adds a stage that checks each lane's findings. If that stage drops findings it judges wrong before the run returns, a context that is not the lane can suppress a required lane's blocker, against seed 007's rule never to suppress a demonstrated defect.

The existing rules on recording, MCP-first briefs and per-task model choice also apply to every worker in such a run, and a short pointer to them where scripted runs are described keeps an agent from treating the run as exempt.

The operator asked for this to be planned after confirming the Workflow tool is available in this host (2026-12-06), then decided that scripted orchestration is allowed by default and should be called for by the council, prepare, implement and review skills.

## Product Intent

Operators whose agents use scripted orchestration for a review or implementation stage, in this repository or any project that installs Wavefoundry, get the same records they get from one-at-a-time delegation: the coordinator records every review event after checking the run's results, each worker uses the project's MCP tools and a model chosen for its task, and the reviewed tree matches the recorded fingerprint. Before: the agent improvises these rules or misses them, and on a host with its own opt-in rule it never uses scripted orchestration unless the operator asks each time. After: seed 180 states the rules for every host, and the four lifecycle review and implementation skills call for scripted orchestration where it helps, which on such a host is the opt-in the host recognises. Boundaries: scripted orchestration is allowed by default wherever the host lets the agent start it, unless the operator or the project's own instructions or settings say not to; the agent sizes each run to the task rather than using it for every task. A host's own opt-in rule still applies; where that rule is not met by a skill's instructions, the default does not take effect on that host. No gate, approval rule or ledger format changes.

AC-1 and AC-2 establish the guidance every project receives; AC-3 establishes that the skills call for it; AC-4 records whether the host treats that call as the opt-in. Whether agents follow the rules can be observed only in later waves that use scripted orchestration: every typed review event in that wave's ledger is recorded by the coordinator after the run returns, and each lane's run entry names its model.

## Requirements

1. Seed 180 **Host-neutral orchestration** gains one bullet on scripted orchestration that names no host or product. It states:
   1. Scripted orchestration is allowed unless the operator or the project's own instructions or settings (the project's agent instructions, the host's entry file or the host's settings) say not to, and only where the host lets the agent start it. Use it when the benefit outweighs its cost, as **Delegate useful independent work** requires for any delegation, and size the run to the task: it is not a default for every task. Tell the operator what is starting and why. The delegation rules above it still apply to every worker.
   2. Workers return findings, verdicts and evidence as data; the coordinator records every review event after the run returns, as seed 209 **Typed authoring and human view** requires, including the verdict of an independent reviewer on an eligible small change. Workers do not write wave state or the review ledger.
   3. Each worker's brief carries the MCP-first directive from **Delegating code work to a subagent**, and each worker's model and effort are chosen for its task as **Choose for the task** says.
   4. Review workers inspect a fixed tree: the coordinator makes no edits to the reviewed paths while a review run is in progress, and records the reviewed tree fingerprint as **Hand off through existing artifacts** requires. Workers that write own paths that do not overlap; a worker in a separate copy of the repository checks code-tool results against its own copy, because the project index describes the main checkout.
   5. A run that stops partway yields no approval for the lanes that did not return. Rerun only those lanes; results already returned are checked and recorded as usual.
   6. A stage that checks other workers' findings returns its verdicts alongside every original finding, unfiltered; only the coordinator decides what to record. Each worker that gives an approval-bearing verdict starts in a fresh context, as **Preserve independent review** requires.
2. Seed 180's existing bullets are not reworded.
3. `.wavefoundry/framework/docs/task-model-guidance.md` gains one sentence saying that the same per-assignment choice applies to each worker in a scripted run.
4. The skills rendered from the skill registry for Council (`wf-council`), Prepare wave (`wf-prepare-wave`), Implement wave (`wf-implement-wave`) and Review wave (`wf-review-wave`), under whatever names the project's vocabulary profile gives them, gain one line calling for scripted orchestration of independent lanes or tasks when it helps, unless the operator or the project says not to, and pointing to the seed 180 **Scripted orchestration** bullet. The Claude Code skill root (`.claude/skills`) names that host's Workflow tool; the other skill roots carry the host-neutral wording. No other skill changes.
5. At delivery, the coordinator observes on Claude Code whether a skill invoked by the agent (not typed by the operator) is treated as the opt-in, and records the result and its conditions in the Progress Log without claiming more than was observed.

## Scope

**Problem statement:** scripted multi-agent orchestration is available on at least one supported host, the framework gives no rules for recording, tool access, model choice or tree stability when it is used, and no Wavefoundry skill calls for it, so on a host with an opt-in rule it is never used by default.

**In scope:**

- Seed 180 **Host-neutral orchestration** (one new bullet).
- One sentence in `.wavefoundry/framework/docs/task-model-guidance.md`.
- A seed text test in `.wavefoundry/framework/scripts/tests/test_shipped_reference_docs.py`, which already reads seed 180.
- One line on four skill registry entries in `render_agent_surfaces.py`, rendered per host, with render tests in `test_render_agent_surfaces.py`, and the re-rendered skill files under `.claude/skills/`, `.codex/skills/` and `.agents/skills/`.
- CHANGELOG.

**Out of scope:**

- Shipping ready-made orchestration scripts (rejected for now: the script format belongs to one host; the skills call for orchestration and the agent writes the script for the task).
- The same skill line on other skills that would benefit (`wf-code-cleanup`, `wf-techdocs`, `wf-evaluate-decision`, `wf-plan-spec` for large changes, `wf-envision`): a follow-up after the first wave that uses scripted orchestration shows the guidance works. Skills that are interactive, sequential or operator-owned stay unchanged.
- Showing a running orchestration in a terminal status surface (belongs to the planned terminal status and guidance arc).
- Any change to gates, approvals, the review ledger or `wf_review_event`.
- Host-specific guidance in other rendered host surfaces (`CLAUDE.md`, `AGENTS.md`, `.codex/config.toml`).

## Acceptance Criteria

- [x] AC-1: Seed 180 **Host-neutral orchestration** carries the Requirement 1 bullet. Oracle: a test in `test_shipped_reference_docs.py` that finds the bullet by its bold lead `**Scripted orchestration.**` and asserts, case-insensitively, one clause per point: "unless the operator or the project", "not a default for every task" and "where the host lets the agent start it" (1), "Typed authoring and human view" (2), "Delegating code work to a subagent" (3), "fixed tree" (4), "did not return" (5) and "unfiltered" (6); and that the bullet contains none of the host or product names `Claude`, `Codex`, `Cursor`, `Copilot` and `Workflow tool` (Wavefoundry's own tool names such as `wf_review_event` are allowed). It fails today because the bullet is absent. That the existing bullets are unchanged is checked at delivery review from the diff.
- [x] AC-2: `.wavefoundry/framework/docs/task-model-guidance.md` carries the Requirement 3 sentence. Oracle: the same test asserts the phrase "each worker in a scripted run"; it fails today.
- [x] AC-3: The four skills carry the Requirement 4 line and no other skill does. Oracle: a render test in `test_render_agent_surfaces.py` over the skill registry asserting that, for each of the four, the `.claude/skills` document contains "Workflow tool" and "Scripted orchestration", the `.codex/skills` and `.agents/skills` documents contain "Scripted orchestration" and not "Workflow tool", and every other registry skill contains neither; it fails today because no skill carries the line. The committed rendered skill files match the renderer (the existing surface drift check).
- [x] AC-4: The Progress Log records the Requirement 5 observation: host and version, how the skill was invoked, and whether a workflow ran without a separate operator request, or that the observation could not be made and why. Oracle: delivery review reads the entry against the session evidence.
- [x] AC-5: The change's own suites and every test it adds pass, including the second profile for each touched test file; the documents this change authors or edits validate; and no failure elsewhere is attributable to this change.

## Tasks

- [x] Add the seed 180 bullet under `seed_edit_allowed`.
- [x] Add the task-model-guidance sentence under `framework_edit_allowed`.
- [x] Add the test to `test_shipped_reference_docs.py`.
- [x] Add the skill line to the four registry entries with per-host wording, add the render test, and re-render the skill surfaces.
- [x] Observe and record the Requirement 5 host behaviour.
- [x] CHANGELOG entry.

## Agent Execution Graph

1. Seed 180 bullet and task-model-guidance sentence.
2. Seed text test; skill registry line, render test and re-render.
3. CHANGELOG, then guard tests, `test_shipped_reference_docs.py` and `test_render_agent_surfaces.py` in both profiles, and one full run before close.
4. Requirement 5 observation, before delivery review.

| Workstream | Owner | Depends On | Notes |
| --- | --- | --- | --- |
| guidance | implementer | — | Seed 180 and task-model-guidance |
| test | implementer | guidance | Seed text test |
| skills | implementer | guidance | Registry line, render test, re-render |
| observe | coordinator | skills | Requirement 5 host observation |

## Serialization Points

- `.wavefoundry/framework/seeds/180-implement-spec.prompt.md`
- `.wavefoundry/framework/docs/task-model-guidance.md`
- `.wavefoundry/framework/scripts/render_agent_surfaces.py`
- `.wavefoundry/framework/scripts/tests/test_render_agent_surfaces.py`
- `.claude/skills/`, `.codex/skills/`, `.agents/skills/`

## Affected Architecture Docs

`docs/agents/platform-mapping.md` if it describes skill bodies as pointer-only; otherwise N/A (guidance and one rendered line; no module boundary, data flow or verification seam changes).

## Platform Behaviour

Guidance text and rendered skill text only; identical on Windows, macOS, Linux and WSL2. The host observation in Requirement 5 runs on macOS only.

cross_platform_changed: false

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | The guidance every project receives |
| AC-2 | important | Keeps model choice consistent across delegation modes |
| AC-3 | required | Makes the default reachable on hosts with an opt-in rule |
| AC-4 | important | States honestly whether the skill call is the host's opt-in |
| AC-5 | required | Change-local verification |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-06 | Planned at the operator's request ("Write this up in a new wave") | Seed 180 **Host-neutral orchestration** read; no seed mentions scripted orchestration |
| 2026-12-06 | Readiness repairs before any approval: red-team F1 to F5 and docs-contract F1 and F2 (non-blocking). Rationale now credits seed 209's coordinator-writes rule; Requirement 1 adds unfiltered checker findings, the small-change reviewer case and separate-copy index checks; AC-1 names its clauses, denylist and test file | Readiness seat reports in `.wavefoundry/work/25a5t/` |
| 2026-12-06 | Readiness recheck: both seats PASS. Implementation note (docs-contract N1): add the new test class above the `if __name__ == "__main__"` block in `test_shipped_reference_docs.py` | `.wavefoundry/work/25a5t/readiness-round-1.md` |
| 2026-12-06 | Council-chair PASS. Implementation note: `test_render_agent_surfaces.py` pins `POLICY_CLAUSES` inside seed 180 Host-neutral orchestration and cuts the section at "Wave orchestration contract:"; place the bullet before the "For a consequential engineering decision" paragraph and run that file in both profiles with `test_shipped_reference_docs.py` | `.wavefoundry/work/25a5t/readiness-round-1.md` |
| 2026-12-06 | Operator amendment: allowed by default (Decision Log), then the skill line on four skills (Requirements 4 and 5, AC-3, AC-4). Applied with the round-2 recheck findings CH-1 to CH-5, all non-blocking: opt-in wording replaced, AC-1 checks the operator's limits, the host opt-in limit stated, the places to look for a project's "no" named | `.wavefoundry/work/25a5t/readiness-round-2.md` |
| 2026-12-06 | Readiness round 3: council-chair PASS, no blocking findings; intent fit partially (whether the host counts an agent-invoked skill as the opt-in is unverified until Requirement 5). Implementation notes, all within the approved requirements: (1) CH3-1: add a boolean on `Skill`, set on the four entries by registry position (never by literal name, so vocabulary renames apply), and append the per-host line inside `skill_document(skill, skills_dir)` so every ownership, adoption and drift comparison sees it; `skill.body` stays unchanged; update `test_skill_documents_keep_the_existing_host_contract` to expect the line on those four. (2) CH3-3: word the line for two or more independent lanes or tasks, so a single-stance Red-team review or a one-task step does not call for it; in the council router, put it on the Council review and Archetype review routes. (3) CH3-3: the AC-4 entry separates a host decision (a tool result or permission prompt was seen) from the agent declining under its own reading of the rule; a could-not-be-made entry is not evidence about the host. (4) CH3-2: the condition in Affected Architecture Docs is met (`docs/agents/platform-mapping.md` describes skill bodies as pointers), so that edit is made: four skills carry one pointer line to seed 180, with Claude wording on `.claude/skills`; `AGENTS.md` Skills paragraph gets a matching clause through the project-surface render path if it is rendered, else directly. (5) CH3-4: the AC-3 drift oracle is a re-render followed by an empty `git diff` under the three skill roots; the render test selects skills through `_vp_skill` or the new flag and excludes declared skills; verification adds `--guards`, then `test_vocabulary_tier_nouns.py`, `test_vocabulary_prompt_names.py`, `test_distribution_seams.py` and `test_declared_extension_skills.py` with `--file` in both profiles. | `.wavefoundry/work/25a5t/readiness-round-3.md` |
| 2026-12-06 | Operator direction after readiness ("Yes, let's address all of these points"), from the review-round retrospective; implementation notes within Requirements 1 and 3, no scope change: (a) point 3 of the bullet also says each review worker gets a narrow remit and a short list of facts already grounded against the tree, so seats do not re-derive the same claims, and the chair merges overlapping findings; (b) point 6 also says a recheck after repairs resumes the same reviewer's context where the host allows it, rather than starting a fresh full review, and a first full review starts fresh; (c) the task-model-guidance sentence also says effort is set per worker: lower for narrow checks on small changes, high for adversarial and synthesis roles. The retrospective's fourth point (settle scope decisions before the first readiness round) is already seed 170's briefing rule and needs no change. Round costs: round 2 three agents, 237k subagent tokens, 74 s; round 3 five agents, 460k, 118 s | `.wavefoundry/work/25a5t/readiness-round-3.md` |
| 2026-12-06 | Readback: add one host-neutral **Scripted orchestration.** bullet to seed 180 Host-neutral orchestration (Requirement 1, with notes a and b), one task-model-guidance sentence (Requirement 3, note c), a per-host skill line on the council, prepare, implement and review skills rendered in `skill_document` (Requirement 4), the platform-mapping and AGENTS.md pointer clause, tests, re-render, CHANGELOG, then the Requirement 5 observation. Serves Product Intent: every host gets the same rules, and on a host with an opt-in rule the skill call is what lets the default apply. Before: no skill mentions orchestration; after: `.claude/skills/wf-prepare-wave/SKILL.md` names the Workflow tool for two or more independent lanes, and the Codex copy says the same without naming a host tool | Wave opened 2026-12-06 |
| 2026-12-06 | Implemented: seed 180 **Scripted orchestration.** bullet (with notes a and b); task-model-guidance sentence (note c); `Skill.scripted_orchestration` set on the four entries and `scripted_orchestration_line(skills_dir)` appended in `skill_document`; 12 skill files re-rendered (one line each); pointer clause in `AGENTS.md` and `docs/agents/platform-mapping.md`; CHANGELOG. Tests: `ScriptedOrchestrationGuidanceTests` (above `__main__`), `ScriptedOrchestrationSkillLineTests`, and the per-host line added to `test_skill_documents_keep_the_existing_host_contract` and `test_declared_extension_skills._head_document` | `git diff` |
| 2026-12-06 | Known-bad controls, in memory with no file edits: Claude wording replaced by neutral (4 failures), flag removed (13), fifth skill flagged (4), seed and guide at HEAD (3 of 3), one clause removed (1), host name added (1) | Session evidence |
| 2026-12-06 | Verification: `--guards` plus the six skill-text suites pass in the default, `second` and `declared` profiles. `prompt-names` profile: 51 failures in three of those files on this tree against 52 on a scratch HEAD worktree (`test_render_agent_surfaces.py`, `test_distribution_seams.py`, `test_shipped_reference_docs.py`; missing renamed prompt files such as `prepare-batch.prompt.md`), so none is attributable to this change. Full `run_tests.py --no-cache`: 13794 tests, 17 skipped, OK in 1144 s; receipt `ok` | `.wavefoundry/work/25a5t/` logs |
| 2026-12-06 | Requirement 5 observation (Claude Code 2.1.333, macOS). Host decision: the host ran every Workflow call this session and returned a task id with no refusal, including round 3 (run wf_807b1fab-a6c), started in a turn whose operator message was "Yes" with no fresh opt-in words (the agent relied on the operator's earlier standing statement that workflows are allowed unless they say no); no host-layer opt-in gate was observed. Agent rule: the opt-in requirement is stated in the Workflow tool's own description as an instruction to the agent, listing "the user invoked a skill or slash command whose instructions tell you to call Workflow"; by that wording a skill the agent invokes itself is not the user's opt-in. Not tested: an agent-invoked wf skill followed by a Workflow call. Conclusion: the skill line applies when the operator invokes the skill or otherwise opts in; whether an agent-invoked skill counts is a reading of the agent's instructions, not host enforcement, and is not established | Session transcript |
| 2026-12-06 | Gapfill: implementation used shell reads (`grep`, `sed`) and scripted Python edits rather than the MCP code tools. The targets were exact, already-located anchors named by the readiness reviewers (`skill_document`, the `Skill` dataclass, the four registry entries, two test helpers, one seed bullet position), so exact-string reads and asserted replacements were the right instrument; the delivery reviewers are briefed MCP-first | Session evidence |
| 2026-12-06 | Delivery review (scripted run wf_92957cdf-3d6, three required lanes, narrow remits and five shared checked facts): code-reviewer, qa-reviewer and docs-contract-reviewer approve on substance with non-blocking findings T1 (Claude skill line lacked "when it helps"), T2 (bullet lacked "size the run to the task"), QA-N1/R1 (no test pinned the line text independently). Repaired before any delivery approval was recorded; focused recheck (run wf_a0d2b663-e9a) by fresh narrow lanes, because workflow agents cannot be resumed: all approve; QA-R2-N1 (bare "helps" substring) accepted as a nit | `.wavefoundry/work/25a5t/delivery-review.md` |
| 2026-12-06 | Post-repair verification: focused suites pass in default, second and declared profiles. The first post-repair full run failed one timing budget (`test_server_context_efficiency` warm p95 40.0 ms against 14.5 ms) while the recheck workflow ran beside it; the file passed alone, and a rerun on a quiet machine passed: 13794 tests, 17 skipped, OK, receipt `ok` | `.wavefoundry/work/25a5t/full-suite-2.log`, `full-suite-3.log` |
| 2026-12-06 | Lesson for scripted runs: the fixed-tree rule does not cover machine load; do not run review workers beside a timing-sensitive suite. Candidate for the follow-up spec, not this wave | This wave |
| 2026-12-06 | After close: the disposable work folder cited above was removed by close before its notes were copied. The review notes were rebuilt from the scripted runs' returned results and the coordinator's session record, and archived in `evidence/review-notes.tar.gz` (readiness rounds 1 to 3, delivery review, delivery recheck). Test logs were not kept; their results are in the rows above | `evidence/review-notes.tar.gz` |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-06 | One host-neutral bullet in seed 180 | Planner default: seed 180 already owns delegation rules and keeps provider and model names out of its policy, so the new rules sit beside the ones they extend. Efficacy: replaying this session's review lanes as a scripted run, the bullet would have the coordinator record every approval after the run and brief each worker with tool loading and a model, which are the gaps listed in Rationale. It advises; agents act on it because seed 180 is read at every implementation and review stage. It could be missed when an agent uses scripted orchestration outside a lifecycle stage; that path writes no wave records. Measured after release in the ledger of the first wave that uses scripted orchestration (who recorded each event) and run entries (model named) | Ready-made review scripts (rejected for now: one host's format, and the rules must exist first); host-specific guidance in `CLAUDE.md` (rejected: other hosts with the feature would miss it, and seed 180 keeps provider and model names out of its policy) |
| 2026-12-06 | Keep the bullet in seed 180, pointing to seed 209 for recording, rather than adding clauses to seed 209 | Planner default after the readiness red-team seat proposed seed 209: the brief, model and tree rules extend seed 180's delegation bullets, and seed 209 stays the single owner of the recording rule, which the bullet cites instead of restating | Three clauses in seed 209's recording discipline (rejected: splits delegation guidance across two seeds) |
| 2026-12-06 | Allowed by default; the operator or project instructions and settings can say no; size each run to the task | Operator: "general workflow should just be allowed unless explicitly told no by the operator or project settings", and "Not ultracode per se automatically without any guidance". Planner default: "project settings" means the project's existing instructions or configuration; no new configuration key, since no project has asked for one | Always require an explicit operator choice (rejected by the operator); a `docs/workflow-config.json` key listing allowed stages (rejected for now: a new mechanism no project needs yet) |
| 2026-12-06 | Call for scripted orchestration from the council, prepare, implement and review skills, with Claude Code wording naming its Workflow tool | Operator: "let's add it to the council reviews, prepare, and implment skills", then "Yes" to adding Review wave. On a host whose opt-in rule accepts a skill's instructions, this is what makes the default take effect | Leave skills unchanged (rejected: the default would never apply on such a host); a line in `CLAUDE.md` (rejected: that host does not list project instructions as an opt-in); all skills that could benefit (deferred to a follow-up after the first measured wave) |
| 2026-12-06 | Workers return data; only the coordinator writes wave state | Planner default: one writer keeps the ledger consistent when a run stops partway, matching seed 178's rule that suppliers return facts to the coordinating agent | Let review workers record their own events (rejected: partial ledgers and interleaved writes) |

## Risks

| Risk | Mitigation |
| --- | --- |
| The guidance goes unused | The skills call for it; the first wave that uses it measures uptake |
| A worker records events anyway | Point 2 states the rule; delivery review of a wave that uses scripted orchestration checks who recorded each event |
| A host treats only operator-typed skills as the opt-in, so an agent-invoked skill does not count | Requirement 5 observes and records it; the default then applies when the operator invokes the skill, and the limit is stated rather than worked around |
| Agents use scripted orchestration where one worker would do, spending tokens for no gain | Point 1 requires benefit over cost and sizing to the task, and the agent says what is starting and why |
| Host behaviour changes (opt-in rules, resume) | The bullet defers to the host's rules and names no host feature |

## Session Handoff

See `docs/agents/session-handoff.md` for current session state.
