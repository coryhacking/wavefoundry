# Name the arc file after its configured kind

Spec ID: `25ugt-enh arc-record-filename`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-13
Wave: 25w0b arc-record-filename

## Rationale

The folder already identifies the outcome. Repeating the ID and slug in the filename makes links longer and differs from the familiar wave.md convention.

## Product Intent

Operators can open arc.md inside each arc folder. Downstream maintainers get the same predictable layout in their own vocabulary without patching the resolver or losing earlier records.

## Requirements

1. Resolve new records as `<ARCS_ROOT>/<prefix> <slug>/<ARC_KIND>.md` using the validated installed profile. Keep the generated full Record ID in metadata and preserve folder names, ID reservation and path safety.
2. Resume a lone legacy record in place until explicitly migrated. Refuse ambiguous pairs, unsafe files and conflicting identities before writing. Never create a second record or move one on profile change.
3. Reject Windows device basenames (con, prn, aux, nul, com1–9 and lpt1–9) before constructing a new path on any platform. In the selected folder under the configured root, check immediate Markdown records for a prior kind by full Record ID or legacy filename. Refuse competing records with migration guidance. Leave unrelated supporting notes alone. A root change requires explicit migration before resuming work. Do not search arbitrary former roots.
4. Migrate this repository's three records, preserving current content and repairing live references including encoded links. Preserve historical evidence and ledgers. Explain explicit migration to downstream users in Plan arc.

## Scope

Moderate compatibility risk. Cover the resolver, tests, canonical seed, local prompt and repository records with their live inbound links. Protect unrelated edits, platform hooks, AGENTS.md, wave layout and lifecycle policy. No new profile field or automatic upgrade migration.

## Acceptance Criteria

- [x] AC-1: New and resumed default, Epic and third-kind fixtures resolve to arc.md, epic.md and track.md respectively under their configured roots with unchanged IDs. The old resolver fails the new-file assertions.
- [x] AC-2: Legacy-only resume finds existing content. Dual names, invalid kinds, symlinks, nonregular targets and conflicting IDs cannot cause writes. A migrated folder still reserves its prefix. At the same root, switching arc to epic with either old filename format present must refuse a duplicate. Test con, nul and com1 rejection and an ordinary supporting note alongside a valid record.
- [x] AC-3: All three local records open at arc.md with preserved IDs and contents. Live links resolve and both planning surfaces teach the configured filename and explicit migration without deriving identity from the basename.

## Tasks

- [x] Exercise real profile and resolver fixtures, then update resolution and legacy handling.
- [x] Align seed and prompt. Inventory references and snapshot current record bytes before moving files. Verify links, preserved edits and historical evidence.
- [x] Run arc tests, full docs validation and framework tests.

## Agent Execution Graph

1. Implementer owns tests and resolver.
2. After resolution passes, implementer owns prompt alignment and migration.
3. Independent reviewers inspect the combined result read-only.

## Serialization Points

One writer owns the migration after a fresh collision check.

**Review targets (repo-relative paths):**

- `.wavefoundry/framework/scripts/record_paths.py`
- `.wavefoundry/framework/scripts/tests/test_arc_records.py`
- `.wavefoundry/framework/seeds/171-plan-initiative.prompt.md`
- `docs/prompts/plan-arc.prompt.md`
- `docs/arcs/`
- `docs/plans/`

## Affected Architecture Docs

No separate Arc contract identified in the contract index. The Plan arc prompt and seed carry the path convention. No change to delivery tiers or MCP signatures.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Establishes the naming intent across profiles. |
| AC-2 | required | Protects existing users. |
| AC-3 | required | Makes the convention usable here. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-12 | Probed arc_record_path with prefix 12345 and slug sample. | Current names repeat the ID for arc, epic and track. Substituting the kind on the returned path produced the three intended names. Full profile integration remains unverified. |
| 2026-12-13 | Readback: AC-1–3 use the installed kind for the filename, preserve identity and legacy resume, and migrate three local records with live links. | Resolver, tests, seed 171, Plan arc and linked documents only. No automatic upgrade migration. |
| 2026-12-13 | Gapfill: local filesystem inventory includes untracked files and encoded Markdown destinations. | Compare bytes against the working tree before migration. |
| 2026-12-13 | AC-1–2. The old resolver failed 17 assertions in the expanded arc suite. The updated resolver passed all 14 tests. | In-memory guard mutations made test_reserved_arc_basenames fail for device names, test_profile_resume_and_legacy_migration for dual files and test_profile_switch_refuses_competing_records for ignored headers, legacy names or mismatched IDs. |
| 2026-12-13 | A dangling symlink also failed on open without the safety guard. Replaced that control with a link to a readable record and checked the refusal reason. | Removing the link and file-type guard now fails test_unsafe_arc_files. |
| 2026-12-13 | AC-3. All three SHA-256 hashes matched the pre-migration working copies. Repaired 16 Markdown links and three live text paths. | All 16 links resolve. Retained the dated evidence path in 248lb and left ledgers intact. Full docs validation passed. |
| 2026-12-13 | Independent code verification caught a legacy .MD alias. The new test_profile_switch_refuses_competing_records case failed before case folding and passed after it. | Reviewer repeated the uppercase duplicate probe successfully. All 14 arc tests passed. QA and docs checks found no further issues. |
| 2026-12-13 | Initial run hit sandbox restrictions, a timing failure and concurrent test edits. Final full run with the installed Wavefoundry interpreter passed. | 14,119 tests across 270 files, 17 skipped. Full docs validation clean. |
| 2026-12-13 | Implementation complete. Delivery review and operator closure remain separate. Preserve the pre-existing checked-agent-work edits when staging the rename. | Moved delivery narration out of the approved planning handoff. |
| 2026-12-13 | Working-copy SHA-256 before and after renaming 244cm-arc memory-quality. | `5668e9913dddfa455c0317018408a8a488a1e188ae6dfc340f724985e92cfe6a` |
| 2026-12-13 | Working-copy SHA-256 before and after renaming 24ts1-arc evidence-led-autonomy. | `2de5606d052aa8aa35df7167f2bc05d1b99d3e9ad183107f95299aa5e4d4b670` |
| 2026-12-13 | Working-copy SHA-256 before and after renaming 25lyh-arc checked-agent-work. | `20cb95fd27bcec86c4e4122eb8837236e16366d2a8888f745bc602648a890eb7` |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-12 | Use the installed kind as the basename. | Operator wants downstream renaming. The same folder works for each tested kind. | A literal arc.md loses downstream naming. A separate setting could drift from the kind. |
| 2026-12-12 | Preserve lone legacy records on resume. | Planner default protects downstream edits. | An unconditional new path can split a single outcome into two records. |
| 2026-12-12 | Refuse reserved names and conflicting prior kinds. | Red-team raised both cases. The current resolver accepted con, nul, com1 and a second kind for 25lyh in a read-only probe. | Silently choosing a different name breaks predictability. |

## Risks

| Risk | Mitigation |
| --- | --- |
| Concurrent edits to checked-agent-work | Compare against the working copy immediately before and after the move. |
| Historical path citations | Distinguish navigable links from immutable evidence in the reference inventory. |

## Session Handoff

Prepare independently of the current implementation wave. Activate only when the repository slot is free.
