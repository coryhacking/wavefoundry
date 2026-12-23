# Retire extra change kinds without breaking historical records

Spec ID: `26sw5-enh retire-distribution-change-kinds`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-23
Wave: 26sw7 distribution-change-kind-retirement

## Rationale

A distribution needs historical decision specs to lint but wants new decisions created as ADRs. A declared extra kind currently mints a new ID. In a scratch profile the existing retirement mechanism refused it with the wrong recovery text. The direct change_create path still admitted a retired token.

## Product Intent

A distribution maintainer can retire a declared change kind without forking the framework or converting existing records. Users get the distribution's recovery instruction before a new ID or document is created. AC-1 through AC-3 establish the contract.

## Requirements

1. Add an optional EXTRA_RETIRED_CHANGE_KINDS mapping in vocabulary_profile.py with an empty default. Keys must belong to EXTRA_CHANGE_KINDS. Reject undeclared, core and reserved keys, malformed mappings and blank, multiline, control-bearing or non-string guidance during profile validation. Constrain diagnostics to bounded plain text. Treat values as guidance only. Keep feat retirement and its existing enhancement remedy fixed.
2. Keep every declared extra in the historical grammar. Derive the retired and mintable sets from the validated profile and the fixed core rules. Preserve reading, lint, reference resolution and admission of existing records. No migration or alias between decision and adr.
3. Apply one refusal rule before allocation or writes at creation boundaries. Trace CLI lifecycle minting, server and extension responses, direct change_create and new_change, legacy and dry-run variants, explicit IDs and any reachable allocation wrappers. Reject a mismatch between retired ID and an active kind. Keep pure parsing and historical reconstruction available. Use change_kind_retired on structured surfaces with the same actionable guidance as CLI. Unknown kinds remain invalid.
4. Exercise the shipped empty default, a distribution with decision active, and the same distribution with decision retired and guidance pointing at wf_new_adr. Keep ADR creation independent and existing supported enhancement kinds working. Cover shipped profile fixtures, documentation and frozen-core expectations.

## Scope

**Problem statement:** A distribution needs historical decision specs to lint but wants new decisions created as ADRs.

**In scope:**

- Engineering owns vocabulary declarations, validation, ID allocation boundaries and creation helpers. QA owns isolated profile, lint and API fixtures. Docs owns the vocabulary rules and MCP contract. Use a portable sample distribution only.

**Out of scope:**

- Enabling decision upstream, changing ADR semantics, modifying an external distribution, allocating IDs on refusal, converting historical specs or permitting profiles to retire core kinds.

## Acceptance Criteria

- [x] AC-1: The same historical decision plan, wave, references and decision-log examples resolve and lint before and after retirement. An undeclared control fails. Normal ADR publication still creates an adr artifact and leaves the historical spec unchanged.
- [x] AC-2: With the mapping active, every supported mint or creation path identified by the caller inventory refuses the retired kind with the configured remedy before allocation, including direct helpers and preview. Capture allocator calls and durable state. Verify no slot, file or lock residue. Active extras still mint. Structured wrappers distinguish retired from unknown.
- [x] AC-3: Load valid, absent and invalid declarations in isolated profile fixtures. Verify invalid declarations fail before use, the shipped default and feat remedy stay unchanged and a profile cannot override core or reserve adr. Verify the profile loader round trip and ensure tests do not rely on a source patch.

## Tasks

- [x] Inventory allocation, publication and historical callers, separating parsing from minting. Capture the direct-helper bypass and baseline responses.
- [x] Validate the profile, derive the shared sets and enforce the retirement check before side effects. Replace retired-tuple editing in affected test fixtures with the supported profile path.
- [x] Run the profile matrix across lint, CLI, structured and direct creation and ADR publication. Document the declaration, refusal and historical guarantees.

## Agent Execution Graph

1. QA reproduces the motivating case and a valid control on the baseline.
2. Engineering implements the bounded change after the fixture establishes the failure. Docs aligns the named instructions with the settled behavior.
3. QA verifies the changed consumer and its controls before independent delivery review.

## Serialization Points

The coordinator serializes edits to shared files. Independent reviewers have read-only access. Preserve unrelated local prose, historical records, hooks and generated regions. Record any newly discovered write target and reassess coverage before editing it.

**Review targets (repo-relative paths):**

- `.wavefoundry/framework/scripts/vocabulary_profile.py`
- `.wavefoundry/framework/scripts/lifecycle_id.py`
- `.wavefoundry/framework/scripts/wf_server/server_impl.py`
- `.wavefoundry/framework/scripts/wave_lint_lib/constants.py`
- `.wavefoundry/framework/scripts/tests/record_layout_support.py`
- `.wavefoundry/framework/scripts/tests/test_change_kinds.py`
- `.wavefoundry/framework/scripts/tests/test_retired_change_kinds.py`
- `.wavefoundry/framework/scripts/tests/test_lifecycle_id.py`
- `.wavefoundry/framework/scripts/tests/test_vocabulary_profile.py`
- `.wavefoundry/framework/scripts/tests/test_server_tools.py`
- `docs/architecture/layering-rules.md`
- `docs/architecture/contracts/mcp-tool-surface.md`

## Affected Architecture Docs

Update docs/architecture/layering-rules.md and docs/architecture/contracts/mcp-tool-surface.md. Keep ADR publication separate from the change-kind grammar.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | A profile change must preserve history and the replacement route. |
| AC-2 | required | A public guard alone leaves helper callers exposed. |
| AC-3 | required | The extension must preserve compatibility across distributions. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-23 | Planning probe against upstream 1.66.3 in disposable fixtures. | Prefer retirement while retaining the declared kind. Reconsider if the existing CLI can refuse a new decision while removing the declaration still preserves historical references. |
| 2026-12-23 | Fixture inventory for AC-2 and AC-3. The independent review reported 89 errors after a trial guard. That count has not been rerun here. | Found live feat creation in test_vocabulary_writers.py, test_archive_root.py, test_memory_records.py and test_server_tools_lifecycle.py. Use active kinds for ordinary setup, preserve historical and refusal cases, and check the pinned settings in test_profile_support.py. No feat exemption. |
| 2026-12-23 | Readback: AC-1 through AC-3. Keep declared kinds in historical grammar. Refuse a retired extra before allocation in direct, CLI and structured paths, including explicit IDs and previews. Validate the profile with an empty default and keep ADR publication independent. Before edits in disposable projects, change_create created a feat spec and new_change with enh wrote 00000-feat probe.md. Include the inventoried fixtures, allocator, settings and extension helper tests. Gapfill: used direct shell for the executable bypass reproduction, test output, mechanical fixture replacement and documentation context after MCP caller searches. | Wave 26sw7 |
| 2026-12-23 | Caller inventory covers build_id, prefix allocation, CLI and artifact publication, server wave and change creation, explicit-ID reuse and the extension response. Historical grammar and raw prefix construction remain readers. The scanner has its own sec namespace. Reproduced both direct helper bypasses before editing. The mapping keeps a plain-text recovery message for extra kinds, with the fixed tool hint reserved for feat. | Wave 26sw7 |
| 2026-12-23 | Targeted runs by the profile, allocator and compatibility workers passed 97, 167 and 100 tests respectively, with overlapping coverage. Cases exercised historical lint and admission, ADR publication, unchanged prefix state, archived records and direct or structured refusals. Negative controls detected missing membership, printable guidance, allocation and explicit-ID checks and an invalid creation matrix. Configured guidance is one nonblank line of up to 200 printable characters. | Wave 26sw7 |
| 2026-12-23 | 30 matrix tests passed. Matched active and retired decision history through lint, lookup, references, decision-log resolution, admission and ADR publication. Undeclared controls failed. Allocator spies and snapshots detected no slot, file or lock residue. Removing the explicit ID guard failed two assertions and removing the change_create guard failed four. | Wave 26sw7 |
| 2026-12-23 | The profile literal check found two fixed paths in the new history fixture. Switched to the fixture profile roots and vocabulary filename. The profile literal census and change-kind matrix then passed all 38 tests. | Wave 26sw7 |
| 2026-12-23 | ARCH-01. Changed two default-only assertions to account for a distribution’s retired extras and check exact kind tokens. Ran four declaration and refusal checks under each of the default, active decision and retired decision profiles with an active featurex control in the last profile. All 12 passed. | Wave 26sw7 |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-23 | Use a mapping over declared extras and derive one minting policy. | Planner default. In copied profiles the same CLI request minted an active decision and returned 2 for simulated retirement with an enhancement remedy. Removing the declaration produced an unknown kind and broke historical validation in the earlier fixture. Verify the next downstream profile can keep its old records while refusing new ones. | A plain tuple cannot supply a kind-specific remedy. Tool-only guards leave direct creation open. Removing a kind breaks historical readers. |

## Risks

| Risk | Mitigation |
| --- | --- |
| Conflating parsing with minting or changing the default profile | Run the same record and creation request through each profile in isolated interpreters. |

## Session Handoff

See `docs/agents/session-handoff.md` for current session state.
