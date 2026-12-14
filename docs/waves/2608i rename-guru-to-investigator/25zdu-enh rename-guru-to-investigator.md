# Rename Guru to Investigator

Spec ID: `25zdu-enh rename-guru-to-investigator`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-13
Wave: 2608i rename-guru-to-investigator

## Rationale

Wave 25y1c distinguishes investigations from delivery walkthroughs. The operator chose a name that makes the investigation action visible in the command list. This supports Horizon 2 of VISION.md.

## Product Intent

Maintainers can find `wf-investigate` for code and documentation questions, get the same automatic investigation without knowing a command, and continue using `wf-explain` for walkthroughs. A project upgrading from Guru keeps its local guidance.

## Requirements

1. Use Investigate for the public shortcut, `wf-investigate` for the skill and `investigator` for the role and Claude subagent. Align the canonical guide, references, seed content, registry and generated host files. Preserve existing eligibility rules and tool permissions.
2. Keep the routing decisions from 25y1c. Claude delegates investigations when available and follows the role guide directly otherwise. Lookups, lifecycle commands and walkthroughs stay with the main session. Keep retrieval, validation and citation obligations.
3. Migrate framework-owned names on upgrade. Preserve custom text and report ambiguous ownership or destination collisions with recovery steps. Keep one advertised workflow. Document the old-to-new mapping and how callers should update explicit invocations.
4. Retire Guru, `wf-guru` and the old subagent name without aliases. Keep historical references and migration input recognition only where necessary. Preserve user-owned files and report manual steps when safe automation is impossible.

## Scope

**In scope:** Derive affected files from a case-insensitive search for Guru names, old paths, shortcut and marker variants in active framework sources, consumers, templates, docs, packaging and tests. Include installed host artifacts and migration paths. Classify remaining hits by purpose. Start with `render_agent_surfaces.py`, seed 050 and `docs/agents/guru.md`.

**Out of scope:** Historical records, unrelated uses of the word, retrieval algorithms, new permissions and changes to `wf-explain` behavior.

## Acceptance Criteria

- [x] AC-1: Fresh installs across supported host fixtures expose the new names wherever eligible, with no active Guru commands, dangling imports or duplicate roles. Verify installed files and command listings.
- [x] AC-2: Upgrade a pre-rename fixture, verify the new entry points and repeat the render without further writes. Check ownership and destinations before publishing replacements. On ambiguous ownership, customized content or a conflicting destination, leave the affected files untouched, publish no additional competing route and report actionable recovery steps. Retrying an interrupted migration must converge or report the conflict safely.
- [x] AC-3: Rendered routing examples and permissions preserve the 25y1c decisions for small investigations, missing native delegation, lookups, lifecycle commands and evidence-backed walkthroughs. Verify both vocabulary profiles and distinguish instruction checks from live routing.
- [x] AC-4: The command catalog and upgrade notes show the new invocation and migration path. An active-reference audit accounts for old names retained for migration, compatibility tests or historical context.

## Tasks

- [x] Inventory active names, managed ownership markers, host-specific paths and downstream callers. Resolve compatibility policy before readiness.
- [x] Capture pre-rename install and upgrade fixtures and expected routing outcomes.
- [x] Update canonical sources, migration and collision handling, then regenerate project surfaces.
- [x] Verify fresh and upgraded projects, missing-role behavior, collisions, repeated renders and unchanged access.
- [x] Update guidance and release notes, audit references and run affected suites and docs validation.

## Agent Execution Graph

One implementer sequences the inventory, fixtures, migration, rendering and verification. Reviewers check both upgrade safety and routing.

## Serialization Points

Coordinate shared seed, renderer and generated guidance edits after wave 25y1c.

## Affected Architecture Docs

Check `docs/agents/platform-mapping.md` and active architecture references identified by the inventory. Update role paths and names while preserving retrieval contracts.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Discoverability |
| AC-2 | required | Upgrade safety |
| AC-3 | required | Routing parity |
| AC-4 | required | Caller migration |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-13 | Planned separately from 25y1c. | Operator selected the names. |
| 2026-12-13 | Readback: retire old names without aliases. Check ownership before publishing replacements and preserve 25y1c routing. Coordinator owns integration, with isolated migration, documentation and test edits. | Prior checkout fixtures in .wavefoundry/work/2608i/before.tar.gz |
| 2026-12-13 | Migrated the checked-in files, verified no writes on repeat and preserved old records through a historical test mapping. | .wavefoundry/work/2608i/targeted.log and second-profile.log. No live routing claim. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-13 | Use `wf-investigate` and `investigator`. | Operator selection. | Trace suggests path tracing, Research suggests broader inquiry and Explore suggests orientation. |
| 2026-12-13 | Plan a coordinated rename with one advertised workflow. | Planner recommendation to keep role and skill discoverable together. | A display-only rename leaves conflicting instructions. Two permanent skills could compete for automatic selection. |
| 2026-12-13 | Retire the old names and document the change. | Operator selection before readiness. | A language alias would retain a second invocation. |

## Risks

External scripts may depend on the old invocation. Publish replacement instructions. Migration behavior remains unverified until implementation.

## Session Handoff

Wave 25y1c is paused. The operator wants one full suite on the combined tree and separate delivery reviews.
