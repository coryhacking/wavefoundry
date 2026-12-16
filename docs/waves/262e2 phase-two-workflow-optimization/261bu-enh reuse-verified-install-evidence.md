# Reuse verified project evidence across Phase 2

Spec ID: `261bu-enh reuse-verified-install-evidence`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-15
Wave: 262e2 phase-two-workflow-optimization

## Rationale

Study 262ty observed 513 versus 2,529 content reads in a controlled replay and 11 versus 36 reported retrieval calls in one live comparison. Simulated lint reuse missed two blockers. See the [initialization study](../../reports/project-initialization-performance.md).

## Product Intent

An installer can ground role, architecture and quality guidance without repeating an unchanged discovery pass or replacing project-owned text. AC-3 and AC-4 together test the outcome.

## Requirements

1. At 2.3 retain concise, cited, session-local evidence and applicability decisions. Check source freshness and relevance before sharing. Recheck material claims and refresh gaps.
2. At 2.5 respect authoritative seeds and actual outputs. Apply existing 2.9 reconciliation on first entry and resume, including missing, stale and customized prompts.
3. Keep every validation independent. Measure retrieval work and check content against source.

## Scope

Edit only Phase 2 instructions and focused tests. Exclude persistent caches, general concurrency and rendered project files. Preserve every audit, dependency, approval, gate owner, log row and operator decision. No changes to setup defaults, shipped runtime, permissions or the MCP contract.

## Acceptance Criteria

- [x] AC-1: A seed contract test fails on prior guidance and requires a cited 2.3 inventory with a reuse decision for 2.5–2.7 and downstream consumers.
- [x] AC-2: Fresh and resumed 2.9 instructions preserve operator text, check actual renderer ownership, conditional catalog and manifest, and retain sync and audit.
- [x] AC-3: In a paired read-only drafting exercise using the revised instructions, record retrieval counts and compare all three drafts with current source. Report any lack of reduction without claiming elapsed savings.
- [x] AC-4: Check a rename, fabricated symbol and customized prompt. Demand targeted rediscovery or a stop on uncertainty, retain per-step audits and reject adoption if accuracy suffers.

## Tasks

- [x] Exercise a failing seed contract and existing custom prompt behavior.
- [x] Update evidence reuse and reconciliation instructions in seed 012.
- [x] Compare independent drafts and run negative controls and framework checks.

## Agent Execution Graph

1. QA establishes the failing control against current guidance.
2. The maintainer implements the change after the control. The coordinator then checks against the baseline and integrates results.
3. Independent reviewers read the evidence and compare failure cases with the original workflow.

## Serialization Points

QA owns test_install_log_lib.py. The maintainer alone writes seed 012 under framework and seed gates. Protect all other seeds and host files. The coordinator alone updates wave records. Reviewers are read-only.

**Review targets (repo-relative paths):**

- `.wavefoundry/framework/seeds/012-install-wavefoundry-phase-2.prompt.md`
- `.wavefoundry/framework/scripts/tests/test_install_log_lib.py`

## Affected Architecture Docs

N/A. Existing installation order and architecture remain intact. The study records the evidence and limits.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Defines the positive path. |
| AC-2 | required | Protects existing work. |
| AC-3 | required | Checks observed behavior. |
| AC-4 | required | Tests a failure and the decision boundary. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-15 | Planned from 261bt. | Study 262ty observed 513 versus 2,529 content reads in a controlled replay and 11 versus 36 reported retrieval calls in one live comparison. Simulated lint reuse missed two blockers. |
| 2026-12-15 | Implementation evidence | The new seed test failed before the change. All 63 install-log tests and two partial-install integration tests passed afterward. Fresh and resumed disposable 2.9 fixtures retained identical operator text through sync and complete audit. A damaged manifest blocked until restored. Draft replay matched all 24 outputs and rejected rename, invented class and prompt replacement. Two independent read-only tasks drafted tester, architecture and quality guidance. Shared evidence took six reported calls including a freshness check versus 39 attempts (33 successful) with independent discovery. Checked all six claims against install_audit.py lines 190–237, upgrade_handlers.py line 218 and server_impl.py lines 5508–5528. Both described supervised deadlines correctly, with differing coverage of standalone diagnostics. The shared draft emphasized cleanup. Counts include different lookup strategies and failed calls. No elapsed savings established. |
| 2026-12-15 | Delivery repair | Documentation review caught two AC-1 regressions that survived the original test on f4c3569d. The test now checks the reuse decision and names both personas and TechDocs. Fresh reviewers on f79e1997 rejected reversed discovery and missing consumers. All 64 install-log tests passed on the original instructions. The subsequent migration assertion changes only the sibling test. No shipped instruction changed during review. |

## Decision Log

| Date | Decision | Rationale | Alternatives |
| --- | --- | --- | --- |
| 2026-12-15 | Reuse verified project evidence across Phase 2 | Prefer targeted checks to repeating broad discovery. Revert if repeated lookups or stale claims increase. | Re-reading everything wastes work. Persisting snapshots adds invalidation risk. Caching validation hid blockers. |

## Risks

| Risk | Mitigation |
| --- | --- |
| A plausible symbol no longer exists. | Recheck current definitions and rebuild evidence after a handoff. |

## Session Handoff

Carry forward only verified claims. Do not infer field speedups from the fixture.
