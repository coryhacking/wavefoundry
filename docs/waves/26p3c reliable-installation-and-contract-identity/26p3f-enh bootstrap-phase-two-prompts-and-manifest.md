# Bootstrap missing lifecycle prompts and the Phase 2 manifest

Spec ID: `26p3f-enh bootstrap-phase-two-prompts-and-manifest`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-22
Wave: 26p3c reliable-installation-and-contract-identity

## Rationale

The downstream release needs a repeatable row 2.9. The operator reported manual prompt assembly and manifest drift in `docs/reports/waveforge-3.3.0-upstream-triage.md` (Phase 2 clarity and automation). Seed 100 describes three keys. A new manifest also needs the generated inventory and actual public registrations. A partial install must recover without discarding local work.

## Product Intent

An installer can run one step on a fresh or interrupted target and get the same usable lifecycle commands and layout-correct manifest. The author keeps control of project guidance. AC-1 through AC-4 prove this Horizon 1 outcome from `VISION.md` through the public install path.

## Sources and evidence

Paths below are relative to `.wavefoundry/framework/scripts/` unless rooted elsewhere.

- A read-only Python probe of `docs_gardener.py:360–381` returned seven generated entries. Switching the in-memory waves root to `docs/features` changed both the directory and README entries. Both payloads had an empty `public_prompt_surface` and lacked `framework_revision`.
- The same probe enumerated 12 destinations through `render_agent_surfaces.py:339–360`, including membership and contract prompts. The registry governs membership. Seeds 012 lines 210–218 and 100 lines 56–68 define the row and manifest instructions.
- Source review (`inferred`) places missing-only creation before region reconciliation in `render_agent_surfaces.py:5349–5397,6014–6035`. The existing interrupted-install test in `tests/test_install_resume_integration.py:206–253` restores saved bytes manually. End-to-end downstream reproduction remains `unverified`.

## Requirements

1. At first entry and resume, inventory the actual catalog, roles, registrations and profile names. Keep seed 100 authoring for project-specific guidance, optional and conditional prompts, internal companions and required sources without packaged baselines. Explicitly identify remaining author work, including Plan spec and Evaluate decision. Keep migration-only prompts out of fresh installs.
2. When the verified install log identifies Phase 2 row 2.9 as the next pending row, one `wf_sync_surfaces(mode='run')` invocation must create missing lifecycle baselines and reconcile `docs/prompts/prompt-surface-manifest.json`. Use the same renderer for `wf render-surfaces`. Resolve destinations and canonical shortcuts through the active vocabulary and recorded names. Respect protected paths and prior migrations. Never copy seed instructions into prompts.
3. Use `default_manifest_payload(root)` and `reconcile_manifest_payload` for the framework inventory. Preserve valid schema, use the configured framework source and installed `VERSION`, and merge one canonical doc/shortcut pair per applicable public prompt from seed 100. Keep project rows, extra fields and `prompt_names`. Exclude aliases and internal companions. Refuse unreadable, malformed, unsafe or conflicting inputs before replacing affected files. Give the path and repair action.
4. Render registered regions and eligible host surfaces after their sources exist. Preserve all prose outside owned regions. Report actual changed paths. Then run lint through `wf_audit_install` with existing pending rules. The coordinator verifies required files, registrations, populated regions and audit before checking 2.9, then audits again. No automatic log advancement, suppressed findings or change to final strict lint.

## Scope

**In scope** are the row-specific renderer integration, manifest merge, seed instructions, tests and contract updates.

**Out of scope**

- `26p3a` owns Investigator creation at 2.5, the Investigate catalog link at 2.9 and verification at 2.13.6. Preserve its single link to `docs/agents/investigator.md`.
- No new tool, install row, upgrade repair, pending-lint policy, general gardener change or automatic authoring of optional content. Protect existing role bodies, host permissions, project additions and self-hosted prompt prose.

## Acceptance Criteria

- [x] AC-1: On fresh default and feature-layout targets, one public sync after authoring produces every resolved baseline and a manifest matching the helper inventory, installed revision and actual canonical catalog. Compare both wave paths and registrations. A stock-only root, missing entry, duplicate default name or empty catalog fails.
- [x] AC-2: Resume a partial row with a missing baseline, stale inventory and edited prompt, catalog and manifest additions. Compare with the fresh result for required outputs and compare local content with its original bytes or JSON values. A second sync reports no changes. A conflicting registration or malformed manifest remains intact and yields a path-specific failure.
- [x] AC-3: With an applicable registered region absent or empty, the public run restores canonical content before audit and keeps surrounding edits. Verify the ordered run and the resulting files. With restoration disabled or markers malformed, the row stays pending with a diagnostic even when other files render.
- [x] AC-4: Rehearse the updated instructions with Investigator present and an authored requirement missing. The installer sees the outstanding task and cannot finish until it resolves. After authoring and rerendering, audit accepts the row with one resolving Investigate link. Disabled optional content and internal companions gain no public registrations. Dry run and ordinary sync outside the row perform no row-specific writes.

## Tasks

- [x] Extend the resume fixture to capture the missing automatic repair and compare both layouts through the public path.
- [x] Reuse `install_log_lib.parse_log` and `first_unchecked_row` for row selection. Integrate manifest preflight and change-only merge with the existing baseline and owned-region passes.
- [x] Update seeds 012 and 100 with the authoring boundary, retry and audit order. Document every generated entry from the helper, including both variable paths. Test the guidance against helper output.
- [x] Update the flow and tool contract. Run focused install, renderer and seed tests and record the joined 26p3a rehearsal and failure controls.

## Agent Execution Graph

| Workstream | Owner | Depends On | Notes |
| --- | --- | --- | --- |
| Fixtures | Test engineer | — | Own install tests and capture baseline failure. |
| Integration | Framework engineer | Fixtures | Own renderer, seed changes and contract alignment. |
| Verification | Independent QA | Integration | Read-only review of both profiles, retry diffs and audit order. |

## Serialization Points

The wave coordinator hands shared renderer, seed 012/100, contract and test files from the 26p3a owner to the named writers above in sequence. Recheck the Investigator link before the joined rehearsal. Reviewers inspect read-only. The installer remains the sole log writer.

**Review targets (repo-relative paths):**

- `.wavefoundry/framework/scripts/render_agent_surfaces.py`
- `.wavefoundry/framework/scripts/render_platform_surfaces.py`
- `.wavefoundry/framework/scripts/tests/test_install_resume_integration.py`
- `.wavefoundry/framework/scripts/tests/test_install_log_lib.py`
- `.wavefoundry/framework/seeds/012-install-wavefoundry-phase-2.prompt.md`
- `.wavefoundry/framework/seeds/100-project-prompt-surface-bootstrap.prompt.md`
- `docs/architecture/data-and-control-flow.md`
- `docs/architecture/contracts/mcp-tool-surface.md`

## Affected Architecture Docs

Update `docs/architecture/data-and-control-flow.md` paths 3 and 6 and `docs/architecture/contracts/mcp-tool-surface.md` for the row-specific sync writes and read-only audit boundary.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Both layouts must produce usable registrations. |
| AC-2 | required | Interrupted installs must preserve edits. |
| AC-3 | required | Empty regions cannot establish completion. |
| AC-4 | required | Preserve author ownership and Investigator routing. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-22 | Planned the operator-approved addition to the six-spec release scope. | Read-only helper probes and source review above. |
| 2026-12-22 | Readback: AC-1–4. Reconcile missing baselines and the layout-specific manifest through the public sync at row 2.9. Preserve authored prompts and reject duplicated or isolated rows before writing. | Reviewed plan in 26p3c. |
| 2026-12-22 | PartialPromptInstallIntegrationTests, FreshInstallContractParityTests, ManifestChannelTests and InvestigatorInstallTests passed in the prompt workstream. Before repair, sync omitted the manifest. Tests cover resume, conflicts, region repair, layout and missing author input. | Focused checks in 26p3c. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-22 | Reuse public sync only at the active row. | Planner default within the operator’s missing-only scope. The probe shows that the gardener supplies layout data but cannot supply the finished catalog alone. Verify on the next downstream install by comparing retry diffs and audit results. | Manual assembly repeats the reported omission risk. Whole-manifest replacement loses local fields. |

## Risks

| Risk | Mitigation |
| --- | --- |
| A stale log could activate installation writes elsewhere. | Require an unambiguous current row and test completed, absent and unrelated logs. |
| Invalid JSON could be silently reset. | Preflight before any writer. Source review of `docs_gardener.py:440–451` shows an empty-object fallback in `ensure_manifest`. |

## Session Handoff

See `docs/agents/session-handoff.md` for current session state.
