# Allow classified nonredirecting Windows reparse entries during fresh install

Spec ID: `25dok-bug align-fresh-install-reparse-checks`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-18
Wave: 25dol runtime-and-install-compatibility

## Rationale

The installer refuses every entry marked FILE_ATTRIBUTE_REPARSE_POINT when checking a destination path. The existing containment classifier distinguishes name surrogates and unclassified entries from known nonredirecting metadata. A public install preview reproduced that mismatch with synthetic metadata.

## Product Intent

Windows operators should be able to preview and apply a fresh install over ordinary files backed by cloud placeholders or deduplication, while paths that can redirect the operation still stop before mutation. AC-1 and AC-2 establish both sides of the boundary.

## Requirements

1. Reuse the contained_files metadata classification for each inspected install path component. Preserve the installer’s existing regular-file and directory checks and the remaining path containment checks.
2. Preserve rejection of symbolic links, junctions, other name surrogates and unclassified reparse metadata. State the evidence level separately for modeled metadata and native Windows storage.

## Scope

Install destinations inspected by fresh_install._checked and consumers of fresh_install._linked. The downstream windows_sim.py is outside this repository. No Python source in the tracked/non-ignored checkout was found using either private shutil selector named in the report.

## Acceptance Criteria

- [x] AC-1: Public install preview and apply in a disposable target handle regular-file and directory metadata tagged as cloud or deduplication as their plain counterparts. Verify the preview has no writes and the apply result remains inside the selected root.
- [x] AC-2: A symlink, junction, other name surrogate, missing or invalid tag with the reparse attribute, or disallowed special-file type still stops the operation. Cover an intermediate component and a final destination. Record whether native Windows execution was available.

## Tasks

- [x] Use the existing classifier; audit every installer caller and retain type and containment tests.
- [x] Add public-path controls with modeled metadata and qualify a native Windows filesystem when available. Report actual execution level.

## Agent Execution Graph

Implementation handles the predicate. QA checks preview/apply and the failure controls. Security review checks that the installer’s containment boundary remains intact.

## Serialization Points

- `.wavefoundry/framework/scripts/fresh_install.py`
- `.wavefoundry/framework/scripts/contained_files.py`
- `.wavefoundry/framework/scripts/tests/test_fresh_install.py`

## Affected Architecture Docs

Review native Windows support guidance for claims about installation on cloud-backed storage. Publish only the level of qualification exercised.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Demonstrates the requested installer compatibility. |
| AC-2 | required | Preserves destination integrity. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-06 | Incoming report against v1.59.0 (1150935f) checked on 4f565966. | With only Path.lstat metadata injected for a disposable existing .mcp.json, install-preview --json returned 1 for cloud tag 0x9000001a and dedup tag 0x80000013. Substituting the existing containment classifier returned 0 for both. Junction and absent-tag reparse controls returned 1 before and after. The fixture retained only its input file. Native Windows and actual hydration were not exercised. |
| 2026-12-18 | Readback: AC-1 and AC-2. In fresh_install.py reuse contained_files so a cloud-tagged config previously rejected can preview and apply. Keep type and containment guards. | Test safe and unsafe components through both commands in test_fresh_install.py. Gapfill: loaded_code_stale and stale project index. Read local files and ran the local memory brief (no targeted advisories). |
| 2026-12-18 | AC-1 and AC-2 passed. `_checked` alone calls `_linked` for footprint scans, recursive state, framework and bootstrap paths. Existing file type checks remain. | `python3 -B .wavefoundry/framework/scripts/tests/test_fresh_install.py` passed 25 tests on macOS. `test_nonredirecting_reparse_install` matched plain fingerprints, unchanged preview snapshots and contained apply with simulated setup. `test_unsafe_reparse_install_stops_before_staging` refused 11 cases at each depth in both commands. Disposable `-k reparse` mutants failed 4 cases for blanket rejection, 18 for bypassed link checks and 2 for removed type checks. Native Windows, hydration and actual dedup storage remain unverified. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-06 | Share the existing classifier. | Planner selected the rule that passed the preview controls and already ships with the installer. | Keeping the blanket check rejects valid modeled files. Adding special cases for two vendor tags would duplicate ownership of path classification. |

## Risks

Synthetic metadata cannot establish actual OneDrive hydration, deduplication or filesystem availability on Windows. An affected entry must be in the inspected install footprint.

## Session Handoff

Admitted to this wave. See the [session handoff](../../agents/session-handoff.md) for current wave work.
