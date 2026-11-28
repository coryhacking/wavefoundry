# Preserve packaged framework bytes in Windows checkouts

Spec ID: `24lpp-enh preserve-framework-checkout-bytes`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-11-28
Wave: 24l54 windows-launch-and-checkout

## Rationale

C3 reports CRLF framework text under core.autocrlf=true. An isolated Git repository with the current managed attributes and a fresh checkout-index export reproduced CRLF in a framework seed, LF in docs Markdown and unchanged NUL-bearing binary bytes. The self-hosted repository also has byte-pinned vendor rules outside the generic managed block.

## Product Intent

Installing teams can check out reproducible framework text and retain exact binary assets without changing unrelated project files. AC-1 and AC-2 test the Horizon 1 outcome against real bytes.

## Requirements

1. Derive checkout rules from the distribution's shipped file types and byte contracts. Apply LF to framework-owned LF text. Preserve binary data, byte-pinned vendor material and the CRLF batch shim, including in a renamed distribution.
2. Preserve existing operator-authored attributes and documented precedence. Scope generated rules to owned paths. Updating or re-rendering the block must be idempotent and must not renormalize a target's index or working tree as a side effect.
3. Document the checkout boundary for existing clones. Verify clean checkout bytes independently of the operating system's default text writer.

## Scope

C3 covers managed attributes on install and upgrade. Bulk renormalization, repository-wide eol defaults and changes to packaged asset contents are outside scope.

## Acceptance Criteria

- [x] AC-1: A scratch target with core.autocrlf=true produces LF framework source, Markdown and templates on fresh checkout. Match the packaged reference bytes for binary assets and vendored files, including exact CRLF where a file's byte contract calls for it.
- [x] AC-2: Fresh and repeated renders preserve the batch launcher's CRLF, unrelated project file behavior, authored exceptions and the distribution's configured framework path. The relevant Git attributes and checked-out bytes agree.
- [x] AC-3: The upgrade path updates the managed attributes while leaving the existing target's staged changes and unrelated checkout bytes intact. Documentation explains when a fresh checkout sees the new policy.

## Tasks

- [x] Inventory packaged text, verbatim files and launcher exceptions and check their Git attributes in default and renamed layouts.
- [x] Implement the narrowly scoped managed rules and document precedence and rollout. Keep project-specific overrides owned by the target.
- [x] Run real Git checkout and idempotence fixtures, comparing bytes with packaged inputs.

## Agent Execution Graph

The implementer reproduces the baseline, changes the canonical owner and reconciles its public surfaces. QA checks the public behavior and negative controls. Docs-contract reviews guidance read-only; the implementer owns relevant documentation updates.

## Serialization Points

- `.wavefoundry/framework/scripts/render_platform_surfaces.py`
- `.wavefoundry/framework/scripts/tests/test_render_platform_surfaces.py`
- `docs/references/native-windows-support.md`

## Affected Architecture Docs

Update `docs/references/native-windows-support.md` and the relevant checkout or diagnostic guidance in `docs/contributing/build-and-verification.md`.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Public outcome. |
| AC-2 | required | Compatibility and authority. |
| AC-3 | required | Failure or repeat behavior. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-11-28 | Reviewed the field report against the current tree. | Baseline and limits in Rationale. |
| 2026-11-28 | Readback before implementation. Use the leading managed defaults to keep project overrides effective. Apply Git text detection and LF checkout to the packaged subtree and preserve vendor and gzip bytes explicitly. Exercise the existing upgrade renderer and Git checkout against source bytes under both distribution names. | The pack collector defines the shipping boundary. The dashboard vendor subtree and the scan archives carry byte contracts. The trailing launcher rules already preserve CRLF for `wf.cmd`. |
| 2026-11-28 | Compared an unchanged 287-member pack through fresh Git checkouts with `core.autocrlf=true`. The released policy changed 284 members. The new policy preserved every byte. | The before and after reports in `.wavefoundry/work/24l54/pack-checkout-{before,after}.json` identify the same archive digest. |
| 2026-11-28 | Verified default and renamed distributions, operator overrides, a CRLF vendor license, gzip, launcher and unrelated text. A real upgrade preserved the index and an unstaged CRLF edit. Removing each of the three new rules failed its respective fixture under both layouts. | All 14 tests in RenderGitattributesBlockTests and TrackedRuntimeUpgradeWarningTests passed. The checkout and mutation logs are in the wave work folder. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-11-28 | Planner selected the scoped change. | Select scoped attributes after inventory. A blanket text attribute risks corrupting shipped binary bytes; leaving the current rules intact preserves the reproduced CRLF drift. | Retain current behavior. |

## Risks

Last-match precedence or a renamed prefix can disable a byte pin. Test resolved attributes and checkout bytes for both layouts.
