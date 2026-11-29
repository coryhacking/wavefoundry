# Teach Arc → Wave → Spec across the shipped workflow

Spec ID: `24onl-enh teach-arc-wave-spec-hierarchy`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-11-28
Wave: 24p4v standardize-spec-tier-vocabulary

## Rationale

Seed 171 and the self-hosted Plan arc prompt still end the hierarchy with Change. Waveforge also found ambiguous phrases, including a wave-level document called a Wave Spec. Editing only a rendered prompt allows install or upgrade to restore the old wording.

## Product Intent

A maintainer following either a new install or an upgraded project can identify the tier to plan, the record to open and the work a spec describes. Ordinary work can start with a spec.

## Requirements

1. Teach Arc → Wave → Spec. An optional Arc links Waves pursuing an outcome. A Wave admits Specs. A Spec defines a scoped change. Refer to the wave-level artifact as the wave record. Describe Vision and Horizon as planning context and enterprise terms as organizational mappings.
2. Use spec for the tier, its document, its admission and its human-facing ID. Preserve change for edits, implementation effects, change kinds, acceptance criteria about what the work controls, and the named small-change lane. Review ambiguous phrases in context. Keep exact literals when documenting compatibility interfaces.
3. Align owning seeds, installer templates, generated or reconciled local prompts, tutorial and enterprise references. Document how customized project prompts take the revision on upgrade while retaining their local instructions.

## Scope

Stock upstream tier terminology and its supported distribution and upgrade boundaries. Waveforge owns its Feature mapping, seed 470 and fork overlay tests. Release packaging and historical bulk rewrites are outside this wave.

## Acceptance Criteria

- [x] AC-1: On a fresh stock install, a reviewer can follow Plan arc, Plan spec and wave admission and identify all three tiers, the optional Arc and the wave record. The source and rendered Plan arc no longer teach Arc → Wave → Change. Reintroducing that old line in either carrier fails a focused contract check.
- [x] AC-2: Review a phrase inventory covering cleanup recommendations, change IDs, walkthroughs, the small-change lane, acceptance-criterion attribution, enterprise diagrams and public API examples. Each cited occurrence has a keep or edit rationale and a source owner. Verify the enterprise model and deck distinguish the wave record from an admitted Spec.
- [x] AC-3: Upgrade one pristine and one customized prompt set. Verify the stock text on the pristine path and the supported reconciliation of the customized prompt, preserving a project-authored paragraph. Inspect the supported distribution profile for accidental stock wording.

## Tasks

- [x] Classify the Waveforge examples against their upstream owners and record fork-only items for downstream verification.
- [x] Update canonical seeds and templates, then reconcile self-hosted prompts and reference material. Coordinate tool wording with the vocabulary spec.
- [x] Run the fresh-install and customized upgrade checks, prompt contract tests and docs validation.

## Agent Execution Graph

The implementer captures baselines, updates the owning surfaces and runs the public fixtures in that order. Independent code, QA, architecture and docs-contract reviewers inspect the result without editing it.

## Serialization Points

- `.wavefoundry/framework/seeds/171-plan-initiative.prompt.md`
- `.wavefoundry/framework/seeds/100-project-prompt-surface-bootstrap.prompt.md`
- `.wavefoundry/framework/install/lifecycle-prompts/`
- `docs/prompts/plan-arc.prompt.md`
- `README.md`
- `docs/references/enterprise-delivery-model.md`
- `docs/references/enterprise-delivery-model-deck-brief.md`
- `docs/contributing/change-workflow.md`

## Affected Architecture Docs

- `docs/references/enterprise-delivery-model.md`
- `docs/architecture/layering-rules.md`

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Correct hierarchy |
| AC-2 | required | Consistent meaning |
| AC-3 | required | Durable install and upgrade guidance |

## Decision Log

2026-11-28: The operator established Arc → Wave → Spec as the upstream hierarchy. Keep compatibility at the existing public and persisted boundaries.

## Progress Log

Readback: Deliver the six criteria across compatible stock readers, stock tier defaults and shipped planning guidance. Verify with a populated historical ledger, stock and custom prompt names and an end-to-end upgrade. Preserve public aliases and archive bytes.

2026-11-28: Planned from Waveforge feedback and the upstream read-only vocabulary review. Initial inventory is recorded below. The carrier test rejected each seed-only and prompt-only restoration of the superseded hierarchy.

### Phrase inventory

| Wording | Decision and owner |
| --- | --- |
| Arc → Wave → Change | Update the tier in seed 171 and the Plan arc prompt. |
| Reviewed change/wave | Cleanup and framework-config recommendations feed a spec for admission. Seed 238 owns framework-config review. |
| Generate change IDs | Use spec ID for planning and admission. Preserve documented API aliases in the MCP contract. |
| Walk through the changes | Keep for delivered behavior in Explain. |
| Small-change lane | Keep the review policy name. |
| Tests this change adds | Keep the causal meaning in seed 170 and the lint diagnostic. |
| Enterprise Change tier | Use Spec in the enterprise model and deck. The wave-level artifact is the wave record. |
| Feature map and seed 470 | Waveforge owns its distribution-specific mapping and tests. |

2026-11-29: Independent QA confirmed all three criteria. The stock upgrade from 1.56.1 preserved the 16,782-byte ledger and six approval states and completed the active wave in place. Fresh and customized prompt checks covered all changed clauses. Separate final-source fixtures exercised decorated Markdown headings and profile aliases.

## Risks

A global substitution would change technical examples and the meaning of tests. Sample positive tier usages and deliberate ordinary-language controls.
