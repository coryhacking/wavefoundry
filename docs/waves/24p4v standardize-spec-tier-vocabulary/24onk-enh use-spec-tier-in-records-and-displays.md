# Use Spec for the stock work-item tier

Spec ID: `24onk-enh use-spec-tier-in-records-and-displays`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-11-28
Wave: 24p4v standardize-spec-tier-vocabulary

## Rationale

The stock vocabulary already writes Spec ID and Spec Status, but its tier name is Change and its roster heading is ## Changes. Changing ITEM_NAME alone produces “spec doc” and selects custom prompt naming. This was reproduced during the Waveforge feedback review.

## Product Intent

Operators see Spec consistently when they create, inspect and close a stock wave. Existing projects can read and finish their waves after upgrading.

## Requirements

1. Use Spec and Specs for the stock tier in human-facing tool results, dashboard defaults and new stock wave rosters. Emit `## Specs` on new stock records. Keep existing stock planning shortcuts and prompt filenames. Honor explicit dashboard labels and distribution vocabulary profiles.
2. Recognize legacy and current stock roster headings in all readers, validators and mutators. Preserve the heading already present when editing an active record. Reject competing visible roster headings before mutation, with an actionable diagnostic. Treat fenced examples as examples. Read archives without rewriting them.
3. Retain existing endpoint-specific spec_id and change_id behavior, diagnostic identifiers, resource URIs, configuration keys, stored kind tokens and review policy semantics. Display spec ID in prose where the endpoint supports it.

## Scope

Stock upstream tier terminology and its supported distribution and upgrade boundaries. Waveforge owns its Feature mapping, seed 470 and fork overlay tests. Release packaging and historical bulk rewrites are outside this wave.

## Acceptance Criteria

- [x] AC-1: Create a stock wave and admit a spec. Its sole roster heading is ## Specs, the fields are Spec ID and Spec Status, the dashboard stock label is Spec, and the normal Plan spec prompt resolves without “spec doc”. Repeat under the supported alternative profiles and an explicit dashboard override to verify their chosen labels and filenames.
- [x] AC-2: Upgrade a 1.56.1-style project with an in-flight ## Changes roster and a closed archive. Verify identical admitted IDs, approval currency and ledger bytes immediately after upgrade. Complete the old active wave through public lifecycle tools and read the archived summary without changing archive bytes. An ambiguous two-roster fixture refuses mutation. A fenced heading example leaves the real roster usable.
- [x] AC-3: Exercise documented identifier aliases, conflicting dual inputs, legacy resource URI and dashboard terminology key against before/after fixtures. Confirm equivalent results or diagnostics. Restoring the former stock tier or a single-heading reader must break the corresponding test.

## Tasks

- [x] Inventory tier and roster readers, writers, dashboard defaults and public schema consumers. Capture baseline fixtures before edits.
- [x] Implement compatibility reads before switching stock writers and display defaults. Extend existing vocabulary and public lifecycle tests.
- [x] Rehearse install and upgrade with stock and customized profiles. Record the accepted aliases, protected data and verification commands in the contracts.

## Agent Execution Graph

The implementer captures baselines, updates the owning surfaces and runs the public fixtures in that order. Independent code, QA, architecture and docs-contract reviewers inspect the result without editing it.

## Serialization Points

- `.wavefoundry/framework/scripts/vocabulary_profile.py`
- `.wavefoundry/framework/scripts/wave_lint_lib/wave_validators.py`
- `.wavefoundry/framework/scripts/wf_server/server_impl.py`
- `.wavefoundry/framework/scripts/tests/test_vocabulary_writers.py`
- `.wavefoundry/framework/scripts/tests/test_vocabulary_prompt_names.py`
- `docs/references/dashboard-adapter-model.md`
- `docs/architecture/contracts/mcp-tool-surface.md`

## Affected Architecture Docs

- `docs/architecture/contracts/mcp-tool-surface.md`
- `docs/references/dashboard-adapter-model.md`

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Stock and profile naming |
| AC-2 | required | Upgrade and archive integrity |
| AC-3 | required | Public caller compatibility |

## Decision Log

2026-11-28: The operator established Arc → Wave → Spec as the upstream hierarchy. Keep compatibility at the existing public and persisted boundaries.

## Progress Log

Readback: Deliver the six criteria across compatible stock readers, stock tier defaults and shipped planning guidance. Verify with a populated historical ledger, stock and custom prompt names and an end-to-end upgrade. Preserve public aliases and archive bytes.

2026-11-28: Planned from Waveforge feedback and the upstream read-only vocabulary review.

2026-11-28: The pre-switch controls exposed competing roster acceptance and a stock-only rename selecting plan-spec-doc. Post-switch stock and alternative profile lifecycle drivers passed. The declared stock fixture wrote ## Specs and Spec ID/Status and completed Close. The self-hosted render was idempotent on its second pass.

2026-11-29: Independent QA confirmed all three criteria. The stock upgrade from 1.56.1 preserved the 16,782-byte ledger and six approval states and completed the active wave in place. Fresh and customized prompt checks covered all changed clauses. Separate final-source fixtures exercised decorated Markdown headings and profile aliases.

## Risks

Changing stock detection can silently rename prompt files. Compare actual rendered names and operator-owned overrides against pre-upgrade fixtures.
