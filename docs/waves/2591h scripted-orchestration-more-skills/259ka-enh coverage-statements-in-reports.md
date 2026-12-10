# State coverage behind "all" and "none" claims in reports

Spec ID: `259ka-enh coverage-statements-in-reports`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-07
Wave: 2591h scripted-orchestration-more-skills

## Rationale

Seed 209 already requires a `census` with counts, tools and a closed universe for a universal claim inside a review finding (the paragraph beginning "Universal claims add a `census` object"). Nothing asks the same of a worker's hand-back or an agent's report to the operator, and that is where universal claims went wrong on 2026-12-06: in wave 25a5t's first readiness round the docs-contract seat reported that no test pins seed 180's Host-neutral orchestration text, and the council-chair then found `test_render_agent_surfaces.py` pinning `POLICY_CLAUSES` in that section. A public report of the same failure (an agent said it reviewed all 24 pages of a site and later admitted it had looked at 6) led the operator to ask what Wavefoundry does to prevent it. The operator chose this rule as the cheapest catch (2026-12-06: "yes, plan specs 2 and 3 in 2591h").

## Product Intent

Operators and coordinators can tell how far a worker's or agent's "all", "every" or "none" claim reaches before relying on it. Before: a hand-back or report can say "no other copies" with no count or method, and the reader cannot tell a full census from a sample. After: such claims state what was examined, out of how many, and how, and a bare universal claim is treated as unverified until checked. Boundaries: text guidance only; the finding `census` contract is unchanged; no gate.

AC-1 establishes the guidance every project receives. Whether reports change can be observed only later, in hand-backs and review notes of waves that follow.

## Requirements

1. Seed 209 **Code-Grounded Verification (All Phases)** gains a short paragraph: a worker hand-back, a progress report or a report to the operator that says "all", "every", "none" or "no other" states what was examined, out of how many, and by what method; when the count is a sample, it says so and narrows the claim. A coordinator or reviewer treats a bare universal claim in a hand-back or report as unverified and checks it before relying on it. Universal claims inside findings keep the existing `census` rule.
2. The paragraph names no host, product or tool, and seed 209's existing text is not reworded.

## Scope

**Problem statement:** universal claims in hand-backs and reports carry no coverage statement, so a sampled check reads like a complete one.

**In scope:**

- One paragraph in seed 209 **Code-Grounded Verification (All Phases)**.
- A seed text test in `.wavefoundry/framework/scripts/tests/test_shipped_reference_docs.py`.
- CHANGELOG.

**Out of scope:**

- Any change to the finding `census` schema or `wf_review_event`.
- An automated check of reports (no tool can read chat).
- The end-of-turn check, which spec `259kb-enh honest-account-stop-hook` in this wave delivers.

## Acceptance Criteria

- [x] AC-1: Seed 209 **Code-Grounded Verification (All Phases)** carries the Requirement 1 paragraph. Oracle: a test in `test_shipped_reference_docs.py`, placed above the `__main__` block, that finds the paragraph within that section and asserts the phrases "hand-back", "out of how many" and "treats a bare universal claim" and that it names none of `Claude`, `Codex`, `Cursor`, `Copilot`; it fails today because the paragraph is absent.
- [x] AC-2: The change's own suites and every test it adds pass, including the second profile for each touched test file; the documents this change authors or edits validate; and no failure elsewhere is attributable to this change.

## Tasks

- [x] Add the seed 209 paragraph under `seed_edit_allowed`.
- [x] Add the seed text test.
- [x] CHANGELOG entry.

## Agent Execution Graph

1. Seed paragraph, then test, then CHANGELOG.

| Workstream | Owner | Depends On | Notes |
| --- | --- | --- | --- |
| guidance | implementer | — | Seed 209 paragraph and test |

## Serialization Points

- `.wavefoundry/framework/seeds/209-agent-harness-core.prompt.md`
- `.wavefoundry/framework/scripts/tests/test_shipped_reference_docs.py`

## Affected Architecture Docs

N/A: guidance only.

## Platform Behaviour

Guidance text only; identical on Windows, macOS, Linux and WSL2.

cross_platform_changed: false

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | The guidance every project receives |
| AC-2 | required | Change-local verification |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-06 | Planned at the operator's request | 25a5t readiness round 1 (`docs/waves/25a5t scripted-orchestration-guidance/evidence/review-notes.tar.gz`) |
| 2026-12-06 | Readback: one paragraph in seed 209 Code-Grounded Verification on coverage statements in hand-backs and reports, and a test above the `__main__` block in `test_shipped_reference_docs.py`. Before: a hand-back can say "no other copies" bare; after: it must say what it checked, out of how many, and how | Wave opened 2026-12-06 |
| 2026-12-06 | Implemented: seed 209 paragraph "Coverage behind universal claims in reports" in Code-Grounded Verification; `CoverageStatementGuidanceTests` above the `__main__` block. Focused: `test_shipped_reference_docs.py` OK (34 tests). Known-bad, in memory: seed 209 at HEAD fails both tests | Session evidence |
| 2026-12-07 | Full default suite passed with 13,866 tests across 265 files and 17 skips. The second profile passed all nine changed test files and the line-ending census (1,089 tests, four skips). | Framework receipt `d3e5837c8206481700275fdc3f8a3eecc5f78affa38c11c08c24ed868db0d24a`. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-06 | Extend seed 209's coverage expectation from findings to hand-backs and reports, in text | Operator: "yes" to the proposed coverage rule. Planner default on placement: seed 209 Code-Grounded Verification already owns universal-claim discipline, so the rule sits beside the finding `census` rule. Efficacy: replaying 25a5t round 1, the docs-contract hand-back would have had to say which files it searched and how; "searched seeds and docs, not tests" would have shown the gap the chair found. It advises; the coordinator's duty to treat a bare universal as unverified is what makes it act | Require a full `census` object in hand-backs (rejected: heavy for chat and briefs); an automated report checker (rejected: no tool reads chat) |

## Risks

| Risk | Mitigation |
| --- | --- |
| Agents add counts that are themselves wrong | The method must be named, so a reviewer can rerun it |
| Reports get longer | One clause per universal claim only |

## Session Handoff

See `docs/agents/session-handoff.md` for current session state.
