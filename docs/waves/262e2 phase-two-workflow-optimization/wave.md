# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-12-15
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `262e2 phase-two-workflow-optimization`
Title: Phase Two Workflow Optimization

## Objective

An installer can ground role, architecture and quality guidance without repeating an unchanged discovery pass or replacing project-owned text.

## Specs

Spec ID: `261bu-enh reuse-verified-install-evidence`
Spec Status: `implemented`

## Participants

- Coordinator: Engineering
- Write-owning roles: Framework maintainer, test maintainer and technical writer
- Requested review lanes: qa-reviewer, docs-contract-reviewer, performance-reviewer
- Required review lanes: code-reviewer, qa-reviewer, docs-contract-reviewer, performance-reviewer

Completed At: 2026-12-15

## Wave Summary

Wave `262e2` (Phase Two Workflow Optimization) delivered one spec: Reuse verified project evidence across Phase 2.

Intent outcome: achieved for the verified drafting exercise. Six retrieval calls versus 33 successful independent lookups produced grounded drafts. Fresh and resumed fixtures preserved custom prompts. Real installation savings remain unmeasured.

Code, QA, docs contract and performance approved after focused rechecks. QA confirmed all four required ACs without deferrals. Fresh and resumed prompt checks contradicted the overwrite prediction. Operator signoff remains outstanding.

**Specs delivered:**

- **Reuse verified project evidence across Phase 2** (`261bu-enh reuse-verified-install-evidence`) — AC-1, AC-2, AC-3 and AC-4 completed. Key decisions: Reuse verified project evidence across Phase 2.

## Watchpoints

- Watchpoint — Recheck current definitions and rebuild evidence after a handoff.

## Finding Synthesis

<!-- wave:finding-synthesis begin -->
| Current finding | Disposition | Open block | Repair | Approval recheck |
| --- | --- | --- | --- | --- |
| 262e2-contract | do_now | no | completed | code-reviewer, qa-reviewer, docs-contract-reviewer, performance-reviewer |

*Machine review state — 1 findings; current: do_now 1, maybe_later 0, dont_do_later 0, not_issue 0*
<!-- wave:finding-synthesis end -->

## Review Evidence

<!-- wave:review-status begin -->
| Signoff | Phase | State | Why | Next action |
| --- | --- | --- | --- | --- |
| council-readiness | readiness | approved | council-chair approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| code-reviewer | readiness | approved | code-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| code-reviewer | delivery | approved | code-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| qa-reviewer | readiness | approved | qa-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| qa-reviewer | delivery | approved | qa-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| docs-contract-reviewer | readiness | approved | docs-contract-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| docs-contract-reviewer | delivery | approved | docs-contract-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| performance-reviewer | readiness | approved | performance-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| performance-reviewer | delivery | approved | performance-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| operator-signoff | delivery | approved | operator authorized closure after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
<!-- wave:review-status end -->

- operator-signoff: <approved when operator confirms closure>

## Dependencies

Study 261bt measured duplicate reads. Retain all audit decisions. Coordinate edits to seed 012 and the seed contract tests with the parallel initialization wave.

## Review Checkpoints

### Readiness

QA prediction — **262e2** — Prediction: Fresh 2.9 execution overwrites a customized prompt because reconciliation currently targets resume. Disproof: Run fresh and resumed fixtures with identical customizations. Both preserve operator text and pass manifest and catalog audits.

- **Benefit** — Fewer redundant lookups while drafting project guidance.
- **Uncertainty** — Freshness checks may consume the savings or miss stale claims.
- **Simpler alternative** — Repeat discovery independently for each step.
- **Reviewer question** — Does reuse reduce retrievals while preserving accuracy and customized prompts after source changes?

The code, QA, documentation and performance reviewers and the rotating alternative seat approved all four required criteria. Reuse findings only after checking current files. Keep audit decisions independent.

Council — **262e2 — APPROVE.** AC-1–4 fit the intent. Replay reduced reads from 2,529 to 513 with identical outputs. Known-bad controls rejected fabricated symbols, renames, stale snapshots and overwritten prompts. **QA:** Verify fresh and resumed customization preservation. **Control:** Recheck material claims against current source and retain independent audits. Simulated lint reuse missed two blockers.

### Implementation checkpoint

The new seed test failed before the change. All 63 install-log tests and two partial-install integration tests passed afterward. Fresh and resumed disposable 2.9 fixtures retained identical operator text through sync and complete audit. A damaged manifest blocked until restored. Draft replay matched all 24 outputs and rejected rename, invented class and prompt replacement. Two independent read-only tasks drafted tester, architecture and quality guidance. Shared evidence took six reported calls including a freshness check versus 39 attempts (33 successful) with independent discovery. Checked all six claims against install_audit.py lines 190–237, upgrade_handlers.py line 218 and server_impl.py lines 5508–5528. Both described supervised deadlines correctly, with differing coverage of standalone diagnostics. The shared draft emphasized cleanup. Counts include different lookup strategies and failed calls. No elapsed savings established.

### Current delivery assessment

2026-12-15: Intent outcome: achieved for the verified drafting exercise. Six retrieval calls versus 33 successful independent lookups produced grounded drafts. Fresh and resumed fixtures preserved custom prompts. Real installation savings remain unmeasured.

Code, QA, docs contract and performance approved after focused rechecks. QA confirmed all four required ACs without deferrals. Fresh and resumed prompt checks contradicted the overwrite prediction. Operator signoff remains outstanding.

### Delivery review history

2026-12-15: Documentation review caught two AC-1 regressions that survived the original test on f4c3569d. The test now checks the reuse decision and names both personas and TechDocs. Fresh reviewers on f79e1997 rejected reversed discovery and missing consumers. All 64 install-log tests passed on the original instructions. The subsequent migration assertion changes only the sibling test. No shipped instruction changed during review.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 36 | 41,424 |
| implement | 65 | 1,406,804 |
| review | 31 | 0 |
| **Total** | **132** | **1,448,228** |

<!-- wave:context-efficiency-state {"generation":133,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":65,"content_source_credit":1481146,"derived_artifact_credit":0,"direct_net":1406804,"estimated_tokens_saved":1406804,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":1573,"response_debit":76991,"source_credit_count":17,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":4222},"plan":{"calls":36,"content_source_credit":101045,"derived_artifact_credit":4112,"direct_net":41424,"estimated_tokens_saved":41424,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":9358,"response_debit":61641,"source_credit_count":28,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7266},"review":{"calls":31,"content_source_credit":117588,"derived_artifact_credit":0,"direct_net":-44057,"estimated_tokens_saved":0,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":1870,"response_debit":167158,"source_credit_count":20,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7383}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":132,"content_source_credit":1699779,"derived_artifact_credit":4112,"direct_net":1404171,"estimated_tokens_saved":1448228,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":12801,"response_debit":305790,"source_credit_count":65,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":18871},"wave_id":"262e2 phase-two-workflow-optimization"} -->
<!-- wave:context-efficiency end -->

## Estimated Exploration Avoided

<!-- wave:exploration-avoided begin -->

This is a bounded estimate from exact-match memory advisories. It is not added to measured Context Efficiency.

| Advisory surfaces | Citations | Records credited | Estimated tokens avoided |
| ---: | ---: | ---: | ---: |
| 1 | 0 | 1 | 1,534,073 |

estimated: a surfaced (or cited) advisory does not prove a re-exploration was avoided; this is grounded in the measured cost of the original exploration, scaled by a bounded exact-match attribution, and is NEVER summed into the measured Context Efficiency token total.

<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":1,"estimated_exploration_avoided":1534073,"surfaced_events":1} -->
<!-- wave:exploration-avoided end -->
