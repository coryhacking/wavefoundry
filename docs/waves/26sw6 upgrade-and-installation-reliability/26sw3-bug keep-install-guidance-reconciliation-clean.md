# Keep install guidance consistent with reconciliation

Spec ID: `26sw3-bug keep-install-guidance-reconciliation-clean`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-23
Wave: 26sw6 upgrade-and-installation-reliability

## Rationale

The downstream report identified retired instructions in project-facing guidance. A seed 211 baseline triggered the journal-path detector. The skill-host wording requested in seed 100 triggered the retired plan-review detector when used in a project index. Seed 100 also points to a heading seed 050 does not explicitly require.

## Product Intent

A fresh project gets an Investigator guide and prompt index free of those two stale references. Maintainers can follow the commit-policy pointer without guessing which document it names. AC-1 and AC-2 test the published instructions.

## Requirements

1. Give the current review command and historical retrieval scope without reproducing the retired skill token or journal path in live guidance. Keep the scanner and existing migration rules strict. Preserve the meaning of older records.
2. Have seed 050 define the exact Git commits (operator-owned) heading in AGENTS.md. Seed 100 must link or direct readers to its actual location. Align seed 160 and seed 040 pointers while keeping the contributing guide's own Git commits subsection and explicit current-request authorization.
3. Exercise an actual fresh Investigator baseline and a representative agent-authored prompt index built from seed 100 instructions, with and without skill hosts. Identify which outputs were generated and which were authored in the fixture.

## Scope

**Problem statement:** The downstream report identified retired instructions in project-facing guidance.

**In scope:**

- Docs owns the named seed wording, documented policy locations and any corresponding stale passages in project copies. QA owns generation-to-scan checks. Coordinate seed 160 with `26sw2-bug align-upgrade-preview-and-render-recovery`. Change matching passages only.

**Out of scope:**

- New reconciliation exemptions, blanket dispositions, rewriting existing project customizations, changing commit authority or promising automatic compliance by an agent.

## Acceptance Criteria

- [x] AC-1: The two specific findings disappear on freshly produced project files with no dispositions. Each real live obsolete command or journal instruction independently restores its finding. Verify the scanner completed and included the rendered directories.
- [x] AC-2: Compare the promised heading, location and authorization in seeds 040, 050, 100 and 160 against representative AGENTS and contributor pages. Verify that an absent heading or stale Start Here pointer fails the check and that unrelated project prose survives.

## Tasks

- [x] Reproduce both findings in generated and authored project files and retain live positive controls.
- [x] Reword the source instructions and synchronize affected copies only.
- [x] Verify the fresh install and upgrade baselines, policy links and targeted scan results.

## Agent Execution Graph

1. QA reproduces the motivating case and a valid control on the baseline.
2. Engineering implements the bounded change after the fixture establishes the failure. Docs aligns the named instructions with the settled behavior.
3. QA verifies the changed consumer and its controls before independent delivery review.

## Serialization Points

The coordinator serializes edits to shared files. Independent reviewers have read-only access. Preserve unrelated local prose, historical records, hooks and generated regions. Record any newly discovered write target and reassess coverage before editing it.

**Review targets (repo-relative paths):**

- `.wavefoundry/framework/seeds/040-docs-structure-bootstrap.prompt.md`
- `.wavefoundry/framework/seeds/050-agent-entry-surface-bootstrap.prompt.md`
- `.wavefoundry/framework/seeds/100-project-prompt-surface-bootstrap.prompt.md`
- `.wavefoundry/framework/seeds/160-upgrade-wavefoundry.prompt.md`
- `.wavefoundry/framework/seeds/211-investigator.prompt.md`
- `.wavefoundry/framework/scripts/tests/test_reconcile_scan.py`
- `.wavefoundry/framework/scripts/tests/test_render_agent_surfaces.py`
- `AGENTS.md`
- `docs/agents/investigator.md`
- `docs/prompts/index.md`
- `docs/prompts/upgrade-wavefoundry.prompt.md`
- `docs/contributing/build-and-verification.md`

## Affected Architecture Docs

N/A. The existing source-to-project boundary, scanner and authorization stay intact. Verify the installation guidance against docs/architecture/contracts/mcp-tool-surface.md.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | A scan that ignores the inputs would hide actual defects. |
| AC-2 | required | A policy pointer must lead to usable instructions. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-23 | Planning probe against upstream 1.66.3 in disposable fixtures. | Prefer source wording over scanner exceptions if neutral wording clears generated guidance and leaves the active-reference control detectable. |
| 2026-12-23 | Readback: AC-1/2. Correct seeds 040, 050, 100, 160 and 211 and their project copies. Fresh guidance should reconcile while actual retired instructions still fail. | Wave 26sw6 |
| 2026-12-23 | Guidance worker ran 109 targeted checks without skips. Fresh and upgraded outputs passed reconciliation with and without a skill host. Restoring journal and retired-command instructions restored findings. Five independent controls caught removal of the two detectors, policy heading, current-request requirement and approved checksum recheck. Preserved local prose and documented the first upgrade and link examples. | Wave 26sw6 |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-23 | Fix the text at its source and test the rendered consumer. | Planner default. scan_repo_result found two issues on the reported wording, zero on neutral guidance and two on the active legacy controls. Check the same two categories on the next fresh project without suppressions. | A broad historical exemption can hide live instructions. Editing one installed copy leaves the next generation exposed. |

## Risks

| Risk | Mitigation |
| --- | --- |
| The prompt index includes authored prose | Test the operative seed instruction and a faithful authored fixture separately. Avoid claiming agent performance. |

## Session Handoff

See `docs/agents/session-handoff.md` for current session state.
