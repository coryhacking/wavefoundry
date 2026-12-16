# Find the shortest safe path through Phase 2 installation

Spec ID: `262ty-task measure-project-initialization-performance`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-15
Wave: 261bt initialization-performance-baseline

## Rationale

The operator identifies Phase 2 agent workflows and indexing as the main delays. The current Phase 2 template has 21 rows. Seed 012 calls for an audit after every step and the audit runs full lint before classifying expected omissions. At a reported 24–31 seconds per call, 21 such calls would consume 8 minutes 24 seconds to 10 minutes 51 seconds. This is an illustrative cost, not a measured install or guaranteed saving.

## Product Intent

Maintainers can identify which agent work to remove, reuse or overlap and decide whether a faster installation preserves useful, accurate project guidance. Measure elapsed time to an audited installation and full index readiness separately. Advance Horizon 4 in `VISION.md` through matched comparisons.

## Requirements

1. Trace a fresh install from setup through restart, Phase 2 rows and final readiness. Record wall time by row, critical path, agent calls, available token counts, repeated reads, rendered versus agent-authored outputs, retries, lint and audit time. Separate model work, tool waits, overlap and operator waits. Report unavailable data explicitly.
2. Compare the existing workflow with reuse of one cited evidence inventory from 2.3 and an inventory of existing renderer outputs before 2.5 and 2.9. Identify repeat discovery, unchanged boilerplate and duplicate validation with actual examples. Preserve project-specific decisions and report stale evidence after edits.
3. Compare sequential work with concurrent read-only discovery and drafting for role guidance, architecture and quality posture (2.5–2.7) after prerequisites. Enumerate dependencies and shared targets first. Serialize writes, audit decisions, gate ownership and log advancement. Keep dependent personas and TechDocs downstream of verified inputs.
4. Evaluate overlapping code embeddings with safe early work using the existing opt-in background mode in disposable installations. Compare against the same foreground setup. Prove which steps can proceed using only ready layers. Identify first required code query, failures, lock contention, changes during indexing, restart and resume. Do not treat a spawned process as completed indexing.
5. Measure the potential of avoiding repeated global validation separately. Keep full current checks in live workflows. In a replay, compare decisions after each change against the full audit, including new blocking errors outside the changed file, baseline changes, expected future omissions, resume and the final gate. Reject any variant that masks a failure.

## Scope

A measurement and recommendation task only. No edits to shipped code, seeds, audit policy, templates, permissions or default setup behavior. No indexing algorithm optimization, broad parallel writes, silent gate bypass or automatic enrollment of other projects. Use synthetic fixtures and authorized local checkouts only.

## Candidate schedule to test

| Boundary | Work to test for overlap | Evidence required before advancing |
| --- | --- | --- |
| 1.1 through restart | Compare default setup with explicit `--background-code`. The default indexer already overlaps graph extraction with semantic preparation (`indexer.py:5815–5947`). | Confirm foreground success, record layer status and honor synchronous migration. A failed graph build still stops setup. |
| 2.1 through 2.4.4 | Time documentation inventory, restart, operator decisions and evidence gathering against the remaining code build. Mark exactly which inputs each step consumes. | Keep Phase 1 audit, operator gates, legacy baseline and scan baseline in order. Wait for a required unavailable layer. |
| 2.5 through 2.8 | Share the verified inventory. Compare concurrent evidence gathering for roles, architecture and quality with serial discovery. | Resolve contradictory findings before writing. Publish each row in order and retain its audit. |
| 2.9 through 2.15 | Compare generated prompt inventory against what the agent actually rewrites. Reuse unchanged evidence for personas and TechDocs. | Reconcile the manifest, remaining artifacts and install gates. Confirm the final audit and index state independently. |

## Acceptance Criteria

- [x] AC-1: The report reconstructs an end-to-end timeline with row-level evidence, highlights the top three avoidable waits or repeated tasks, and reconciles overlapping work without adding simultaneous durations twice.
- [x] AC-2: Matched trials isolate evidence reuse, safe drafting concurrency and index overlap. For each, report total elapsed time, agent work, time to first useful query, time to all layers ready, and time to final audit, with comparable cache states and ranges.
- [x] AC-3: Quality comparison checks required artifacts, verified project symbols and paths, operator-authored text, audit status and resume position, gates and search results. A delayed or failed background build cannot yield false readiness.
- [x] AC-4: A ranked recommendation identifies the smallest justified follow-up, evidence that would reverse it and work that must remain serial. Report no winner if the evidence is inconclusive.

## Tasks

- [x] Inventory seed 011, seed 012 and log rows, then record the dependency and write ownership map.
- [x] Collect a baseline and matched runs on a small fresh project and a representative larger SQL-heavy fixture. Keep host, model, checkout and operator answers fixed.
- [x] Replay failure, resume and stale evidence cases, then have an independent reviewer check output quality against source.
- [x] Deliver `docs/reports/project-initialization-performance.md` with reproducible commands, anonymized aggregates and ranked options.

## Agent Execution Graph

Measure baseline first. Evaluate each variant separately against that baseline, then compare only safe combinations. A single coordinator integrates findings after the independent quality check.

## Serialization Points

The performance reviewer owns the report. The coordinator alone advances each disposable install. Analysts read the seeds, renderer and workflow outputs. No concurrent writes to shared project files.

**Review targets (repo-relative paths):**

- `docs/reports/project-initialization-performance.md`
- `.wavefoundry/framework/seeds/011-install-wavefoundry-phase-1.prompt.md`
- `.wavefoundry/framework/seeds/012-install-wavefoundry-phase-2.prompt.md`
- `.wavefoundry/framework/install/install-log.template.md`
- `.wavefoundry/framework/scripts/render_agent_surfaces.py`
- `.wavefoundry/framework/scripts/setup_index.py`
- `.wavefoundry/framework/scripts/wf_server/upgrade_handlers.py`

## Affected Architecture Docs

No architecture change in this study. Compare findings with `docs/architecture/data-and-control-flow.md` and the MCP contract. Any behavior change needs its own admitted spec.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Identifies actual cost. |
| AC-2 | required | Distinguishes shorter work from shifted work. |
| AC-3 | required | Rejects hollow speedups. |
| AC-4 | required | Gives the operator a decision. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-15 | Preliminary probes on an already initialized macOS checkout. | Three `wf setup --check --json` calls took 0.21, 0.19 and 0.19 s. Three `indexer.py --content all --dry-run` calls took 1.96, 1.95 and 1.97 s for four changed documents. Neither measures an index build. One `wf_validate_docs` call took about 15 s including MCP overhead. |
| 2026-12-15 | Checked mechanical prompt reuse in a temporary empty target. | `reconcile_lifecycle_prompt_baselines` wrote 12 files in about 9 ms and zero on repeat. This does not measure agent time or prove any files are currently rewritten. |
| 2026-12-15 | Checked the overlap boundary. | Seed 011 permits intentional background completion of one semantic layer. `setup_index.py:3095–3172` still runs a foreground build before scheduling the other layer. No cold-install timing yet. Measure any loss of concurrency inside the foreground build when comparing split and combined modes. |
| 2026-12-15 | Implementation evidence | The [study](../../reports/project-initialization-performance.md) and [replay notebook](../../reports/initialization-replay.md) cover all four ACs. Independent QA reran 24 draft trials and verified outputs, citations, controls and overlap arithmetic. The timeline combines separate probes. Actual install savings remain unknown. Reject lint reuse and broader overlap. A clean stale-path list concealed an edited document served from the old index. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-15 | Investigate repeated agent work first and overlap indexing where safe. | Operator priority. Planner proposes three paired runs per variant and fixture, alternating order. Prefer a shorter median outside observed baseline variation without quality regressions or longer time to both completion conditions. Record extra agent cost and flag tradeoffs. | Blindly adding workers can repeat discovery and increase contention. Faster embedding alone leaves Phase 2 untouched. |
| 2026-12-15 | Use the current audit as the reference. | Planner choice. An audit can reject a previously checked artifact even if the latest edit is elsewhere. Any mismatch rules out reuse for that case. | Batching by row count alone changes when agents learn about a blocking error. |

## Risks

| Risk | Mitigation |
| --- | --- |
| No representative host trace or warm cache dominates. | Separate cold and warm results. Label simulations and withhold projected field savings. |
| A fast draft invents a project symbol. | Use source-grounded checks, including a plausible nonexistent class and an existing customized prompt. |

## Session Handoff

Staged for investigation. Coordinate with 262u0 to reuse timing evidence when available. No dependency on its implementation. Report the first useful artifact and full completion separately.
