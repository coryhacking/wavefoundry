# Provide a docs-contract reviewer when required

Spec ID: `26p3d-enh provide-docs-contract-reviewer-when-required`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-22
Wave: 26p3c reliable-installation-and-contract-identity

## Rationale

The Waveforge 3.3.0 release triage identified a staffing gap. A contract change can require an independent reviewer whose instructions a new project lacks. Seed 178 lets QA or the writer check TechDocs pages. That check cannot stand in for an independent lane approval.

## Product Intent

Teams can complete a required contract review on their first change and catch a promise the implementation breaks. Projects keep their own reviewers and review obligations. AC-1 through AC-4 establish this Horizon 1 outcome from `VISION.md` through installation, selection, preservation and observed review.

## Requirements

1. Ship a complete portable `docs-contract-reviewer` role. Include role metadata, tool posture, scope, inputs, read-only limits and verdict format. Compare changed promises with caller-visible behavior and tests, and changed prompts with their controlling seeds and public surfaces. Cite the obligation, independent reference, observed result, impact and correction or limits. Refer to seed 209 for the evidence protocol.
2. Keep the current selector and phase rules authoritative. At install or subsequent render, supply a missing canonical role when `docs/workflow-config.json` requires it through `required_review_lanes` or `phase_gates.prepare.required_lanes` or `phase_gates.close.required_lanes`. When the current roster first requires it later, including by requested lane or risk selection, brief the independent reviewer directly from the full installed seed if no project role exists. Do not mutate the reviewed tree during dispatch.
3. Honor the project's designated reviewer and existing role instructions first. Never shadow a project-only mapping or replace local prose. Register the dedicated seed as the conditional carrier source. The renderer owns only the single `wave:executable-review-evidence` region on existing registered carriers. Report unusable sources or conflicting mappings and leave the lane outstanding until resolved.
4. Keep reviewer availability separate from selection. Neither an installed role nor the mere presence of a contracts index adds a lane. Preserve existing triggers for actual declared targets. Only the coordinator records reviewer results through the existing evidence workflow.

## Scope

**In scope:** Dedicated seed, conditional provisioning, reviewer dispatch guidance, existing carrier reconciliation and focused install and review tests.

**Out of scope:** New policy keys, triggers, council rules, approval types, native wrappers, general role migration or TechDocs staffing changes. Contract IDs belong to `26p39`, Investigator to `26p3a`, seed retrieval to `26p3b`, ADR IDs to `26p3e` and general prompt bootstrap to `26p3f`.

## Acceptance Criteria

- [x] AC-1: From the candidate distribution, each supported configuration in requirement 2 yields a usable `docs/agents/docs-contract-reviewer.md` on fresh install and on upgrade from a missing role. Inspect the full lane instructions and one protocol region. A pointer alone, bootstrap text or absent role fails. A second render makes no change.
- [x] AC-2: Compare Prepare rosters and reasons before and after installation for identical inputs. A contract target and an explicit lane request each select the reviewer. An unrelated code change with only an index present neither provisions nor selects it. An existing role alone adds no obligation. Configured lanes retain their original phases.
- [x] AC-3: With a distinctive local reviewer instruction, observe the actual brief use it ahead of the stock seed. Verify no duplicate role and byte-identical content outside the managed region after rerender. Broken markers leave the file unchanged with a diagnostic. With no local role and the seed missing, required dispatch reports the gap and claims no review.
- [x] AC-4: In an isolated project installed before any lane was selected, carry a real contract change through Prepare, delivery review and Close dry-run. A fresh independent reviewer using the shipped role identifies a false promise by exercising the public behavior. Retain the brief, fingerprint, cited finding and typed evidence. With other gates satisfied, missing lane approval or a writer's TechDocs check leaves Close blocked. After repair, independent recheck and current approval, Close dry-run passes.

## Tasks

- [x] Add the portable role seed and align the reviewer catalog, install, refresh and review instructions. Preserve the TechDocs fallback's limited remit.
- [x] Bind the carrier and configured creation to existing policy helpers. Exercise install, upgrade, local precedence and repeat render against the packaged seed.
- [x] Run the selection controls and independent change rehearsal. Record evidence and limitations for each AC.

## Agent Execution Graph

| Workstream | Owner | Depends On | Notes |
| --- | --- | --- | --- |
| Role | Technical writer | — | Own the new seed and supply wording to integration. |
| Integration | Framework engineer | Role | Own policy registry, renderer, shared guidance and focused tests. |
| Verification | Independent QA and docs-contract reviewers | Integration | Read-only review of the same fixed tree. Coordinator records results. |

## Serialization Points

Use one framework engineer across `26p3a`, `26p3d` and `26p3f` for shared renderer, tests and seeds 050, 100 and 160. Merge those changes once before testing the packaged install. Protect project roles, workflow config, existing wave evidence, host files and unrelated marker regions.

**Review targets (repo-relative paths):**

- `.wavefoundry/framework/seeds/241-docs-contract-reviewer.prompt.md`, `.wavefoundry/framework/seeds/007-review-system-overview.md`
- `.wavefoundry/framework/seeds/050-agent-entry-surface-bootstrap.prompt.md`, `.wavefoundry/framework/seeds/100-project-prompt-surface-bootstrap.prompt.md`
- `.wavefoundry/framework/seeds/150-refresh-wavefoundry.prompt.md`, `.wavefoundry/framework/seeds/160-upgrade-wavefoundry.prompt.md`, `.wavefoundry/framework/seeds/178-refresh-techdocs.prompt.md`
- `.wavefoundry/framework/scripts/review_policy.py`, `.wavefoundry/framework/scripts/render_agent_surfaces.py`
- `.wavefoundry/framework/scripts/tests/test_render_agent_surfaces.py`, `.wavefoundry/framework/scripts/tests/test_review_policy.py`
- `docs/prompts/review-wave.prompt.md`, `docs/agents/platform-mapping.md`, `docs/contributing/review-and-evals.md`
- `docs/architecture/data-and-control-flow.md`

## Affected Architecture Docs

Update `docs/architecture/data-and-control-flow.md` for the handoff from roster selection to role resolution. Keep the existing review evidence and MCP contracts.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Configured projects need usable instructions. |
| AC-2 | required | Installation must preserve policy. |
| AC-3 | required | Local authority and failure visibility are essential. |
| AC-4 | required | Only an observed review demonstrates independent use. |

## Sources

- `docs/reports/waveforge-3.3.0-upstream-triage.md:48` identifies the downstream need. Seed 178 line 48 describes the narrower fallback.
- In `.wavefoundry/framework/scripts/`, `review_policy.py:538,692–717,1153–1232` defines the carrier, project phases and selection. `render_agent_surfaces.py:430–457,5037–5085` limits native carriers and skips missing conditional files. Seeds 050 item 22 and 100 item 13 describe project enablement.
- `docs/agents/docs-contract-reviewer.md:9–19` contains project-specific pack checks. `docs/agents/platform-mapping.md:485–487` bounds marker ownership. Preserve this local example without exporting its release rules.

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-22 | Probed the pure selector and carrier registry. | A declared contract path selected architecture and docs-contract review. A Python path selected code alone, adding docs-contract on request or base configuration. The renderer row names seed 050 with conditional existing true and create if missing false. Downstream dispatch remains unverified. |
| 2026-12-22 | Readback: AC-1–4. Supply seed 241 for the existing docs-contract review lane. Respect local roles and project selection. Exercise a broken promise through an independent reviewer. | Reviewed plan in 26p3c. |
| 2026-12-22 | DocsContractReviewerTests compared fresh and upgraded configuration, local mappings, missing sources and request-only dispatch. Roster reasons remained stable. The reviewer worker reported 102 checks across five targeted groups. | Focused checks in 26p3c. |
| 2026-12-22 | Independent seed 241 review of trial contract 26aaa-contract decision-authoring.md line 3 found DOC-001. The ADR command returned a stem and created no file. A fresh reviewer confirmed the repaired wording and five refusals. The lifecycle regression tests typed verdicts and Close dry-run separately. | Focused checks in 26p3c. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-22 | Provision configured projects and use the installed seed for later selection. | Planner default under the operator's no-expansion constraint. The selector can require a role after install. Dispatch guidance depends on coordinator use. Check the first required review after release for a cited independent result. | Install-time configuration alone misses later triggers. Inferring obligation from an index recruits unrelated work. |

## Risks

| Risk | Mitigation |
| --- | --- |
| A valid marker can mask a missing role body or unused instructions. | Inspect the actual brief and require the mismatch and repair replay in AC-4. |

## Session Handoff

See `docs/agents/session-handoff.md` for current session state.
