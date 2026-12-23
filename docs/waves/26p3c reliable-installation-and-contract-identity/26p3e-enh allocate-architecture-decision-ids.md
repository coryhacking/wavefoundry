# Allocate architecture decision IDs directly

Spec ID: `26p3e-enh allocate-architecture-decision-ids`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-22
Wave: 26p3c reliable-installation-and-contract-identity

## Rationale

The upstream probe at `7968ce8c` in `docs/reports/waveforge-3.3.0-upstream-triage.md` (ADR command) recorded exit 2 for both `adr` and `decision`. Evaluate decision requests `doc`, which returned `26nbl-doc sample-decision`. The decision README recommends `wf_new_spec`. Neither instruction gives authors the required ADR stem directly. The operator included this correction in the six-spec release scope for `26p3c`. Downstream CLI behavior remains unverified.

## Product Intent

An author recording a settled decision can use the command in the project instructions and append `.md` to its output. The next maintainer can follow the existing decision index across upgrades. AC-1 and AC-4 demonstrate this Horizon 3 handoff in `VISION.md`. AC-2 and AC-3 protect other records sharing the allocator.

## Requirements

1. Advertise and accept `wf lifecycle-id --kind adr --slug <slug>`. Return exit 0 and one bare `<prefix>-adr <slug>` line on stdout. Keep diagnostics on stderr and omit the spec or wave MCP reminder for ADRs. Allocation creates no record.
2. Use the target repository’s lifecycle policy, slug validation and shared collision scan with `adr` as the actual kind. Preserve preview semantics and refusal on unreadable prefix sources. Keep `adr` reserved outside delivery kinds and independent of the configured arc and contract tokens. Add no `decision` alias.
3. Teach seed 040 to supply the command in the decision README and template. Align seed 176 and the local Evaluate decision prompt. After the interview and feasibility check, allocate once for a new decision, copy the template to `docs/architecture/decisions/<prefix>-adr <slug>.md` and link the saved file with the space encoded as `%20`. Retain the ID on revision. Stop on allocation failure or an occupied destination.

## Scope

**In scope** — CLI selection, help, diagnostics, decision authoring guidance and focused compatibility tests.

**Out of scope** — contract identity and shared contract discovery (26p39), new MCP tools, installation-time ADR creation, historical renames, new allocation schemes and changes to decision approval or spec admission.

## Acceptance Criteria

- [x] AC-1: Under both supported ID schemes, a public CLI capture for `sample-decision` matches the shared allocator’s ADR preview at the same time and root. Appending `.md` alone yields the expected filename. Reject extra stdout, a spec-minting suggestion or any created record. Missing and malformed slugs fail with empty stdout.
- [x] AC-2: In isolated repositories, a fresh ADR process skips a forced occupied prefix held by a saved ADR, contract or delivery record. A saved ADR likewise blocks reuse by a contract or delivery record. An empty control permits the candidate and an unreadable decisions root fails without an ID. Existing records remain byte-identical.
- [x] AC-3: Stock and customized vocabulary fixtures expose `adr` and `contract` alongside the configured arc and delivery kinds after reload. ADR stems fail delivery-kind classification and conflicting `adr` declarations fail validation. Stock `decision` still exits 2. A normal `doc` request retains its own stem and reminder.
- [x] AC-4: Follow seed 040 in a clean fixture and compare the resulting README and template with both Evaluate decision instructions and the self-hosted decision guidance. Bootstrap leaves zero decision records. Following each command in equivalent fixtures yields a usable ADR path and resolving index link. A `doc` substitution, placeholder spec or duplicate suffix fails the walkthrough. Refresh preserves an existing ADR and its link.

## Tasks

- [x] Capture the rejected CLI case and add positive and negative allocator, vocabulary and reload fixtures.
- [x] Extend shared kind selection, help and reminder handling after integrating 26p39.
- [x] Update canonical instructions and reconcile the three local authoring documents.
- [x] Run focused regressions and the authoring walkthrough. Record command streams, fixture comparisons and failure controls in wave evidence.

## Agent Execution Graph

1. QA captures the baseline and fixtures with the allocator owner.
2. The framework engineer integrates CLI behavior. The technical writer reconciles guidance against the agreed output.
3. QA verifies both together before read-only delivery review.

## Serialization Points

Use the same framework engineer as 26p39 for allocator and CLI changes. Land 26p39’s artifact support first, then add ADR support in that implementation sequence. Coordinate vocabulary changes with 26p3a through that owner. This spec consumes the existing ADR reservation read-only. One QA writer updates shared test expectations for both artifacts. One technical writer merges seed 040 edits with other bootstrap work before reconciling local guidance. Protect existing ADRs, project prose, unrelated prompt sections and generated host surfaces.

**Review targets (repo-relative paths):**

- `.wavefoundry/framework/scripts/lifecycle_id.py`, `.wavefoundry/framework/scripts/wf_cli.py`
- `.wavefoundry/framework/scripts/vocabulary_profile.py`
- `.wavefoundry/framework/scripts/tests/test_lifecycle_id.py`, `.wavefoundry/framework/scripts/tests/test_change_kinds.py`
- `.wavefoundry/framework/scripts/tests/test_vocabulary_profile.py`, `.wavefoundry/framework/scripts/tests/test_upgrade_wavefoundry.py`
- `.wavefoundry/framework/seeds/040-docs-structure-bootstrap.prompt.md`, `.wavefoundry/framework/seeds/176-evaluate-decision.prompt.md`
- `docs/architecture/decisions/README.md`, `docs/architecture/decisions/template.md`
- `docs/prompts/evaluate-decision.prompt.md`

## Affected Architecture Docs

Update the naming convention in `docs/architecture/decisions/README.md` and the author note in `docs/architecture/decisions/template.md`. Preserve the decision index and title format. The MCP contract remains unchanged.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Authors can use the output verbatim. |
| AC-2 | required | Saved artifacts protect their prefixes across processes. |
| AC-3 | required | Distribution profiles retain distinct artifact and delivery kinds. |
| AC-4 | required | Installed and local instructions lead to the same usable path. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-22 | Checked the reported upstream failure against source. No new allocation ran during planning. | `lifecycle_id.py:450-458,645-661,724-732` shows the ADR scan, formatter, restricted choices and generic reminder. `vocabulary_profile.py:193-212` reserves `adr`. `test_change_kinds.py:228-229` and `test_upgrade_wavefoundry.py:7860` pin CLI choices. |
| 2026-12-22 | Readback: AC-1–4. Use the shared allocator for ADRs. The CLI should return a ready-to-use stem without a temporary spec, and seed 040 and decision guidance should agree. | Reviewed plan in 26p3c. |
| 2026-12-22 | InstalledArtifactTests and vocabulary tests cover both schemes and conflicting names. The candidate launcher printed an adr stem, with no placeholder record. The CLI rejects decision. | Focused checks in 26p3c. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-22 | Expose the reserved ADR kind through the existing allocator. | Operator selected first-class `adr`. Planner default reuses the shared scan and formatter. Verify the documented command with AC-1 and AC-4 on the release candidate. | The report’s prefix rewrite leaves a manual conversion. A delivery kind would make decisions eligible for the wrong workflow. |

## Risks

| Risk | Mitigation |
| --- | --- |
| Separate processes may request an ID before its file exists. | Explain that the stem is not a durable reservation. Save without overwriting and allocate afresh on conflict. |
| Combined changes lose one artifact or retain stale guidance. | Check both kinds after reload and run the documented command against the integrated CLI. |

## Session Handoff

Planned for admission. Coordinate shared edits with 26p39 before implementation. See `docs/agents/session-handoff.md`.
