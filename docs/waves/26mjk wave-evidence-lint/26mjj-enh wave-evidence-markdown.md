# Preserve raw Markdown evidence in wave folders

Spec ID: `26mjj-enh wave-evidence-markdown`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-21
Wave: 26mjk wave-evidence-lint

## Rationale

A downstream team stored Markdown as .md.txt to avoid changing captured evidence to satisfy document lint. Raw output can contain headings, links and even fragments of other specs. Garden can also change a captured verification date.

## Product Intent

Teams can hand off original, readable Markdown with a wave and still trust the references and review records. This supports Horizon 3 in VISION.md.

## Requirements

1. Use existing wave discovery and the configured record layout. Treat Markdown below the direct evidence directory of a discovered wave as captured material, including nested files.
2. Skip document metadata, heading spacing, outgoing Markdown links and interpretation as lifecycle records. Keep ordinary Markdown checks elsewhere, inbound references, size and file safety checks, control character detection, secrets scanning and review integrity.
3. Leave captured Markdown unchanged during gardening. Document the default without requiring local exclusions.

## Scope

Full and changed-file docs lint, gardener target selection, tests and guidance. No archive, index, review ledger, approval policy, file migration or configuration changes.

## Acceptance Criteria

- [x] AC-1: Full and incremental lint accept raw evidence with missing metadata, tight headings, broken outgoing links and quoted spec fields, including nested captures.
- [x] AC-2: A configured nested wave works. Ordinary files and unrelated evidence directories retain checks. A missing evidence target linked by a checked record is still reported.
- [x] AC-3: Oversized, unsafe and control-character evidence remains detectable. Captures cannot supply wave or spec state. Review and secrets checks stay in place.
- [x] AC-4: Changed, all and explicit gardener scopes preserve captured dates and bytes while ordinary documents remain eligible. Guidance explains where to save Markdown.

## Tasks

- [x] Classify wave evidence and separate document checks from safety checks.
- [x] Preserve evidence during metadata gardening and document the scope.
- [x] Exercise both lint paths, boundary controls and gardener behavior with regression tests.

## Agent Execution Graph

1. Implementer establishes one path rule for both tools.
2. Implementer integrates both checks, then runs fixtures and the framework suite.
3. Independent reviewers verify the result before operator closure.

## Serialization Points

**Review targets (repo-relative paths):**

- `.wavefoundry/framework/scripts/wave_lint_lib/helpers.py`
- `.wavefoundry/framework/scripts/wave_lint_lib/cli.py`
- `.wavefoundry/framework/scripts/wave_lint_lib/wave_validators.py`
- `.wavefoundry/framework/scripts/docs_gardener.py`
- `.wavefoundry/framework/scripts/tests/test_docs_lint.py`
- `.wavefoundry/framework/scripts/tests/test_docs_gardener.py`
- `.wavefoundry/framework/docs/lint-exclusions.md`
- `docs/contributing/build-and-verification.md`

## Affected Architecture Docs

N/A. Existing wave discovery, record ownership and the review protocol stay unchanged. Document the lint policy in the exclusion reference and contributor guide.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Remove the extension workaround. |
| AC-2 | required | Bound the exception to real wave captures. |
| AC-3 | required | Preserve safety and evidence integrity. |
| AC-4 | required | Prevent accidental edits. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-21 | Planned after a downstream team had to disguise Markdown output. | 26mjj |
| 2026-12-21 | Readback: filter Markdown under a discovered wave’s direct evidence folder before semantic checks. Retain bounded safety scans, ordinary records and incoming links. Protect resolved gardener targets. QA predicted raw metadata and link failures and captured date changes. Reviewers reproduced both. Council approved. | 26mjj |
| 2026-12-21 | Six focused tests passed with unittest discovery on test_docs_*.py filtered to test_wave_evidence. Disabled is_wave_evidence in memory in cli, wave_validators and docs_gardener separately. The tests detected authoring findings, a phantom inventory entry and changes in all three gardener scopes. No skips or errors in the mutation checks. Full framework suite started. | 26mjj |
| 2026-12-21 | Implemented and submitted for delivery review. Reverted a routine status edit in Session Handoff because it changed the readiness digest. The reviewed requirements remain unchanged. Gapfill: MCP code reads during planning covered the validator and gardener boundaries. I used shell reads to match patch context and fixture helpers during implementation, then checked the edited functions through MCP during review. | 26mjj |
| 2026-12-21 | Code, QA and docs-contract reviewers approved without repairs. The first full run completed 14,410 tests across 279 files with 44 skips. The runner refused the receipt because I updated review records concurrently. Reconciliation rejected the ledger change. Repeat with the wave records settled and use the framework receipt for the final result. | 26mjj |
| 2026-12-21 | The settled framework run passed. The command python3 .wavefoundry/framework/scripts/run_tests.py reported 14,410 tests across 279 files with 44 skips. Run ID 3e94095d28714213b397bd4eade0e99c. | 26mjj |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-21 | Use the owning wave and direct evidence directory. | Existing discovery accounts for custom record layouts. | Global directory matching hides unrelated docs. Removing files from discovery loses safety findings. |

## Risks

Raw transcripts may resemble records. Check fake fields, missing targets and unsafe inputs separately. Avoid scanning all waves for each file.

## Session Handoff

Pending readiness and implementation. Leave closure to the operator.
