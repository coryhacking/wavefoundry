# Require Investigator in Phase 2 and restore it on upgrade

Spec ID: `26p3a-bug restore-investigator-discovery-across-installs-and-upgrades`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-22
Wave: 26p3c reliable-installation-and-contract-identity

## Rationale

Waveforge 3.3.0 reported two different fresh installs based on v1.64.2. One project had no role until its operator created it. The other had the files, but the lead often answered how-questions without using the subagent. The first is an installation failure. The second requires an observed routing check. A file inventory cannot prove which agent ran.

Upstream seeds 010–012 omit an Investigator creation step. Row 2.5 relies on enabled roles. Seed 050 item 22 calls Investigator optional, while seed 100 can advertise it and seed 211 contains the role. The install log goes directly from 2.13.5 to 2.13.7. The checks in `install_log_lib.install_prerequisites` and `wf_server/upgrade_handlers.py` have no corresponding role check. This gap exists in upstream v1.64.2 and v1.64.3. No downstream checkout was inspected.

Both Guru in v1.59.0 and Investigator in v1.64.3 used a role document. The [command catalog](../../prompts/index.md) points to [the role](../../agents/investigator.md). A separate `docs/prompts/investigate.prompt.md` is not expected. Check the role, catalog, host files, automatic routing and MCP lookup separately.

### Evidence at 7968ce8c

| Check | Observed result | Source |
| --- | --- | --- |
| Render in a temporary project with Claude, Codex, shared skills and Cursor enabled | Without the role, zero of three skills appeared. Adding the role and rendering produced all three, the Claude subagent, Cursor rule and Claude routing. A repeat changed nothing. | `render_agent_surfaces.py` eligibility and `render_agent_surfaces`, lines 1044–1048 and 5961–6119 |
| Remove the role after a successful render | Ordinary and upgrade-baseline renders both left the old pointers in place with zero changes. | `render_agent_surfaces.py` lines 2103–2114 and 6058 onward |
| Compare upgrade instructions | Seed 160 calls for rendering after ensuring the role. The local upgrade checklist conditions a rerender on adding the root instructions. The role alone can arrive late. Seed 100 still advertises old aliases. | [Upgrade checklist](../../prompts/upgrade-wavefoundry.prompt.md), seeds 050, 100, 160 and 211 |
| Run historical renderer output from `5852e869` through current migration preflight | Independent scratch probe recognized five of five stock native files. It recognized zero of five under each of the `second` and `prompt-names` profiles. Both upgrades stopped. | `investigator_migration.py` lines 26–56 and 495–512 compare whole-file digests. Historical output varied with lifecycle vocabulary. |
| Call the registered `wf_get_prompt` tool | `Investigate`, `wf-investigate` and retired `Guru` each returned Upgrade Wavefoundry. A search hit the migration text. | `wf_server/server_impl.py` lines 4672–4690 fall back to substring matches in prompt bodies. |

## Product Intent

Every Phase 2 installation includes Investigator. After installation or upgrade, a developer can ask how the application works or explicitly invoke Investigate and reach the same project instructions. An operator can distinguish a missing file, a protected local change and a host that still needs to reload.

## Requirements

1. Phase 2 already requires MCP. Always create `docs/agents/investigator.md` from seed 211 at row 2.5 if missing, even when `enabled_agent_roles` omits it. Preserve valid project edits. Always include the Investigate catalog entry at 2.9. Use host capabilities only to decide which native files to render. Hosts without wrappers still follow the same role.
2. Preflight legacy files and destinations before writing. Recognize exact historical output under supported vocabularies using trusted historical templates or verified complete variants. Verify the entire file, including unchanged surrounding text. Preserve existing custom-role migration protections. Stop with the affected path and recovery guidance for ambiguous ownership, conflicts or unsafe paths.
3. Migrate first on upgrade. For a missing role, use the full installed seed 211 role body and its specified header with `Role: investigator` and `Category: specialist`. Exclude authoring instructions. A live `seed_get("211")` returned only the preamble. Read the contained installed source directly until completeness is guaranteed. Preserve a valid custom role and report conflicts before writing. Reconcile the catalog and root instructions, then run public `wf render-surfaces` within the same operation even when only the role changed. Include the new files in preview, recovery and audit.
4. Align seeds 012, 050, 100, 160 and 211 and generated host guidance. Require the investigation workflow for how-and-why questions. Invoke the native Investigator subagent when the host supports it and delegation is allowed. Otherwise follow the canonical role in session and record the reason. A skill or rule does not prove delegation. Keep direct lookups direct and honor existing host permissions.
5. Resolve the fixed Investigate shortcut and skill name to the contained project role before fuzzy matching. Return the established missing-prompt result for absent or retired names and preserve safe-read refusals. Keep tool, resource and cache behavior consistent. Preserve unrelated project vocabulary and flag ambiguous name collisions. Align the catalog and upgrade guidance on the supported names.
6. Extend the install-log template, format, parser checks and read-only `wf_audit_install` prerequisites together. Add mandatory row **2.13.6 — Verify Investigator** before gate closure at 2.13.7. On resume, repair a missing role and rerender before verification. Reject a missing row, any `[~]` skip or a false completion. Verify the canonical role, metadata and nonempty body, catalog destination, routing and every applicable wrapper. Report the first failing path, row and repair action even when other files rendered. Never require unsupported wrappers. Preserve Phase 1 and historical completed logs. Give older in-progress logs an explicit insertion or resume path without losing prior approvals.
7. After rendering and refreshing stale layers, check `index_build_status()` and `index_health()`. Require a ready, current docs index and a ready, current code index for projects with code in scope. Preserve earlier background indexing. Use the existing Phase 2 readiness and background-index checks. The installer asks once, “How does this project turn its source or configuration into a working application or tool?” Follow a real entry point through the project. Verify the answer against cited files and lines. Record the host, route actually observed, index result, question, checked citations and outcome in the log. Keep missing evidence pending. For a docs-only project, require the same role and verify a cited explanation against the current docs index when code indexing is explicitly out of scope. Audit verifies recorded evidence and disk state without running a model.

## Scope

First deliver the required install row, host routing and evidence checks. Treat historical vocabulary migration and incorrect prompt lookup as independently observed repair cases. Neither is an established cause of the two fresh-install reports. No duplicate prompt body, restored Guru aliases, forced host restart or change to general retrieval. Track the separate seed lookup defect in [the upstream triage](../../reports/waveforge-3.3.0-upstream-triage.md).

## Acceptance Criteria

- [x] AC-1: A fresh install and an upgrade with existing root instructions but neither role finish with a valid role, one resolving catalog entry, the expected routing and all active host files. No extra manual render is needed. A second run produces no drift.
- [x] AC-2: Test Claude, Codex, shared skills, Cursor and an instruction-only host individually and together. Verify actual destinations and content. A reviewer can follow both a how-question and the explicit shortcut to the same role. A direct symbol lookup remains direct. Together with AC-1 this establishes the user outcome.
- [x] AC-3: Use actual pre-rename output for stock, `second` and `prompt-names` profiles without patching accepted digests. Preview and apply agree. The five recognized native files migrate where applicable. A project-edited role retains its additions. A one-line native customization, conflicting destination or unsafe link blocks before mutation.
- [x] AC-4: Exercise absent, present, deleted and repaired states. A resumed Phase 2 install restores a missing role. A standalone render outside installation and upgrade retains its existing behavior for an unconfigured project. Uncertain or protected states yield a specific diagnostic even if unrelated files changed. Check interrupted upgrade recovery and repeated renders.
- [x] AC-5: With the migration table present, `wf_get_prompt` and its corresponding resource return the role for `Investigate` and `wf-investigate`. Test warm-cache edits and removal, unsafe targets, retired names, vocabulary collisions and unrelated valid shortcuts. No investigation request returns upgrade instructions.
- [x] AC-6: Compare the fresh and upgraded catalogs and host instructions. Both advertise only the current investigation entry. Record generated-file checks separately from any live host discovery or restart checks. Report any host that was not exercised.
- [x] AC-7: Rehearse a fresh install with Investigator absent from the configured roles, a project with existing wrappers and an instruction-only host. In every case the full role exists after 2.5, the catalog links to it after 2.9 and verification runs at 2.13.6 before 2.13.7. Local edits survive a rerun.
- [x] AC-8: Remove the role, each supported wrapper and the evidence independently after marking the row complete. The audit blocks completion for missing rows, stubs, broken links or absent evidence and names the remedy. It rejects every skip. Verify recovery, old in-progress logs, historical completed logs and Phase 1 isolation.
- [x] AC-9: On a native subagent host, observe delegation and check a real answer against its citations. On an instruction-only host, demonstrate the same workflow in session. A plain lead answer on a delegation-capable host without an allowed reason, a command listing, missing citations or pending indexes cannot pass. Resume after indexing finishes without repeating completed work. This demonstrates the routing outcome.

## Tasks

- [x] Cover both reported installs, hosts with and without native wrappers and docs-only projects.
- [x] Add the ordered log row, upgrade and resume rules, required audit checks and diagnostic fixtures. Keep the audit read-only.
- [x] Exercise the cited question with live routing evidence and a direct lookup as a control. Check background-index recovery and preserve evidence without transcripts or secrets.
- [x] Verify historical provenance and extend migration recognition safely. Test local edits and atomic refusal.
- [x] Reconcile missing roles, install inventory, host rendering, audit and upgrade instructions in dependency order.
- [x] Fix exact lookup, contained reads and cache dependencies. Update the MCP contract and test the public tool and resource.
- [x] Rehearse a packaged fresh install and upgrade. Check the host matrix, repeat runs, docs lint and framework suite. Record the remaining limits of downstream reproduction.

## Agent Execution Graph

| Workstream | Owner | Depends On | Notes |
| --- | --- | --- | --- |
| Reproduction | QA | None | Establish expected project states and failing examples. |
| Audit | Install engineer | Reproduction | Own the log, resume rules, audit and integration fixtures. |
| Migration | Upgrade engineer | Reproduction | Own historical fixtures and preflight. |
| Lookup | MCP engineer | Reproduction | Own tool, cache, resource and behavior contract. |
| Install and render | Framework engineer | Migration | Own role order, host outputs, seed guidance and reconciliation. |
| Delivery review | Independent reviewers | Install and render, Lookup, Audit | Check preservation, safe reads, vocabulary and the full install path. |

## Serialization Points

The framework engineer alone edits the shared renderer, vocabulary rules and generated guidance. The migration owner settles preflight before role creation. The MCP owner owns lookup and its tests. QA runs the joined scenarios after both paths land. Review lanes inspect read-only.

**Review targets (repo-relative paths):**

- `.wavefoundry/framework/seeds/012-install-wavefoundry-phase-2.prompt.md`, `.wavefoundry/framework/install/install-log.template.md`, `.wavefoundry/framework/install/install-log-format.md`
- `.wavefoundry/framework/scripts/install_log_lib.py`, `.wavefoundry/framework/scripts/wf_server/upgrade_handlers.py`, `.wavefoundry/framework/scripts/render_platform_surfaces.py`
- `.wavefoundry/framework/scripts/tests/test_install_log_lib.py`, `.wavefoundry/framework/scripts/tests/test_install_resume_integration.py`, `docs/references/install-log-format.md`
- `.wavefoundry/framework/scripts/investigator_migration.py`, `.wavefoundry/framework/scripts/upgrade_extensions.py`
- `.wavefoundry/framework/scripts/fresh_install.py`, `.wavefoundry/framework/scripts/render_agent_surfaces.py`, `.wavefoundry/framework/scripts/vocabulary_profile.py`
- `.wavefoundry/framework/scripts/wf_server/server_impl.py`
- `.wavefoundry/framework/seeds/050-agent-entry-surface-bootstrap.prompt.md`, `.wavefoundry/framework/seeds/100-project-prompt-surface-bootstrap.prompt.md`
- `.wavefoundry/framework/seeds/160-upgrade-wavefoundry.prompt.md`, `.wavefoundry/framework/seeds/211-investigator.prompt.md`
- `.wavefoundry/framework/scripts/tests/test_investigator_migration.py`, `.wavefoundry/framework/scripts/tests/test_render_agent_surfaces.py`, `.wavefoundry/framework/scripts/tests/test_fresh_install.py`
- `.wavefoundry/framework/scripts/tests/test_server_tools.py`, `.wavefoundry/framework/scripts/tests/test_server_tools_lifecycle.py`, `.wavefoundry/framework/scripts/tests/test_vocabulary_prompt_names.py`
- `docs/prompts/index.md`, `docs/prompts/upgrade-wavefoundry.prompt.md`, `docs/agents/platform-mapping.md`, `docs/architecture/contracts/mcp-tool-surface.md`

## Affected Architecture Docs

Update the [MCP behavior contract](../../architecture/contracts/mcp-tool-surface.md) for install audit and prompt lookup and the [host mapping](../../agents/platform-mapping.md) for activation and repair. Preserve the single authoritative role.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | The normal workflow must finish the job. |
| AC-2 | required | Both invocation paths must work across hosts. |
| AC-3 | required | Protect downstream customizations and real vocabulary variants. |
| AC-4 | required | Repair missing roles on resume and preserve standalone render behavior. |
| AC-5 | required | Prevent unrelated instructions and stale responses. |
| AC-6 | required | Verify the public entry points and disclose coverage limits. |
| AC-7 | required | Install a usable role in every Phase 2 project. |
| AC-8 | required | Prevent false completion and protect resume. |
| AC-9 | required | Prove the workflow ran with evidence. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-22 | Compared Guru and Investigator, exercised local rendering and MCP lookup, and reviewed independent upgrade results. | Reproduction table above. No Waveforge checkout was tested. |
| 2026-12-22 | Incorporated two operator reports from Waveforge 3.3.0. | Checked seeds, log, audit and live seed retrieval against upstream. |
| 2026-12-22 | Readback: AC-1–9. Create the seed 211 role in Phase 2, require logged routing evidence, resolve Investigate to that role and protect custom migrations. Render and audit tests distinguish missing files from actual delegation. | Reviewed plan in 26p3c. |
| 2026-12-22 | Installer, migration and lookup tests verified deleted roles, wrappers, unsupported hosts, cached responses and five historical files per profile. HistoricalGuruTests covers the pre-fix misses. Native Windows permission cases require Windows. | Focused checks in 26p3c. |
| 2026-12-22 | Packaged assets in a disposable project verified role restoration, native wrappers and routing through 2.13.6. Four InvestigatorInstallTests passed, including standalone, deleted and interrupted states. No external application restart or Waveforge checkout tested. | Focused checks in 26p3c. |
| 2026-12-22 | Default suite passed across 281 files. The packaged rehearsal used extracted assets and the public install and upgrade fixtures. External Waveforge and native Windows remain downstream confirmation. | Focused checks in 26p3c. |
| 2026-12-22 | Codex delegated the setup question to an independent Investigator. Checked the cited launcher, wf_cli.py dispatch and setup_wavefoundry.py lines 451–530. A separate in-session run using fresh stdio MCP reported ready indexes with zero stale paths. Investigate resolved, code_ask led to source validation at upgrade_bundle.py lines 465–471 and a direct definition lookup returned the builder. This exercised in-session retrieval without a native wrapper, with no separate third-party host restart. | Focused checks in 26p3c. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-22 | Planner recommends a single role and explicit resolution. | A second body can drift. A rerender alone cannot fix an absent role, blocked migration or wrong lookup. | Revisit a generated thin prompt only if a supported client demonstrably requires a file in the prompt directory. |
| 2026-12-22 | Operator requires Investigator on every Phase 2 install. Create the role at 2.5 and verify it at 2.13.6. | Seed 012 already requires MCP. Creating the role early lets initial rendering use it. | A separate registration test could incorrectly skip the role. |

## Risks

| Risk | Mitigation |
| --- | --- |
| A permissive migration overwrites local work. | Validate complete historical output and fail safely on any unexplained difference. |
| A local repro differs from Waveforge. | Verify the two reported scenarios separately and label downstream confirmation pending. |
| The host shows stale commands after a correct render. | Check files first and record host reload results separately. |

## Session Handoff

Planned only. Prioritize this repair independently of the contract naming clarification. Start with the missing-role and skipped-routing cases. Phase 2 has no opt-out.
