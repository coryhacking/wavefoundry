# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-12-13
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `2608i rename-guru-to-investigator`
Title: Rename Guru to Investigator

## Objective

Maintainers find `wf-investigate` and the `investigator` role across supported hosts. Upgrades preserve project guidance and keep the routing introduced by 25y1c.

## Specs

Spec ID: `25zdu-enh rename-guru-to-investigator`
Spec Status: `implemented`

## Participants

- Coordinator: Main session
- Write-owning roles: implementer
- Requested review lanes: none
- Required review lanes: code-reviewer

Completed At: 2026-12-14

## Wave Summary

Wave `2608i` (Rename Guru to Investigator) delivered one spec: Rename Guru to Investigator.

Intent outcome: achieved for installed instructions and tested upgrade fixtures. Both vocabulary profiles exercised routing and the second project render wrote nothing. Unrecognized customization requires manual recovery. Live agent selection was not exercised.

The independent code reviewer confirmed all four required criteria after INV-1 repair. The final check covered 15 custom bullets and headings and five linked paths across five hosts. Repeated agent rendering preserved bytes, file identities and timestamps. The platform CLI may create unrelated configuration before refusing a conflict.

**Specs delivered:**

- **Rename Guru to Investigator** (`25zdu-enh rename-guru-to-investigator`) — AC-1, AC-2, AC-3 and AC-4 completed. Key decisions: Use `wf-investigate` and `investigator`; Plan a coordinated rename with one advertised workflow.

## Watchpoints

- Follow-up to 25y1c. The operator retired the former names without aliases. Preserve custom guidance on upgrade.

## Finding Synthesis

<!-- wave:finding-synthesis begin -->
| Current finding | Disposition | Open block | Repair | Approval recheck |
| --- | --- | --- | --- | --- |
| INV-1 | do_now | no | completed | — |

*Machine review state — 1 findings; current: do_now 1, maybe_later 0, dont_do_later 0, not_issue 0*
<!-- wave:finding-synthesis end -->

## Review Evidence

<!-- wave:review-status begin -->
| Signoff | Phase | State | Why | Next action |
| --- | --- | --- | --- | --- |
| council-readiness | readiness | approved | council-chair approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| code-reviewer | readiness | approved | code-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| code-reviewer | delivery | approved | code-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| operator-signoff | delivery | approved | operator authorized closure after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
<!-- wave:review-status end -->

- operator-signoff: <approved when operator confirms closure>

## Dependencies

- No external wave dependencies. Declare intra-wave dependencies with a `Depends On:` line containing full backticked spec IDs in each roster entry under `## Specs`.

## Review Checkpoints

### Current delivery assessment

2026-12-13: Intent outcome: achieved for installed instructions and tested upgrade fixtures. Both vocabulary profiles exercised routing and the second project render wrote nothing. Unrecognized customization requires manual recovery. Live agent selection was not exercised.

The independent code reviewer confirmed all four required criteria after INV-1 repair. The final check covered 15 custom bullets and headings and five linked paths across five hosts. Repeated agent rendering preserved bytes, file identities and timestamps. The platform CLI may create unrelated configuration before refusing a conflict.

### Honest assessments

- 2026-12-14 — Close assessment complete. The shared receipt and recorded delivery approvals cover the agreed criteria. No further gaps surfaced. Routing evidence covers rendered fixtures, with live host selection unverified. The checkpoints summarize disposable logs. Original pre-rename snapshots were copied to the local cache before cleanup.

- 2026-12-14 — After the earlier suite repairs, the next combined run found a stale generated pre-edit hook digest. Rendering updated only `.claude/hooks/pre-edit.py`. The repeat render made no changes. The focused check and final combined run passed. The framework receipt covers 14,157 tests across 272 files with 17 skipped, input hash `750fb6f957c2aa13608c59f09477745feff354b136eacf3ca6fb8ede6d667fe7`. INV-1 remains visible in the severity summary. The independent code reviewer approved the repairs. Fresh operator signoff is outstanding.

- 2026-12-13 — Delivery follow-up after combined-suite failures. Registered the migration module and its byte-preserving write, updated only the code_search orientation digest and corrected handling of declared collisions and orphan ownership. A focused rerun passed 79 extension and migration tests. A fresh reviewer approved after killing both ownership mutants. Docs-contract review passed with no findings. The contract reference resolves to Index Scope. All 24 Claude tool permissions were preserved.

- 2026-12-13 — Implementation initially missed a historical mapping and the difference between a quiet manifest and a physical rewrite. The mapping was corrected. The first review withheld approval on preservation and repeat writes.
- 2026-12-13 — Delivery review found four issues under INV-1. The first repair protected old Codex and Claude content, moved recovery instructions to project guidelines and eliminated repeat wrapper writes. Reverification found adjacent unmarked guidance at risk. Extended the guard across five hosts and restored symlink diagnostic precedence. A fresh reviewer approved after 16 focused tests and a killed heading mutation. Final second profile checks reported 266 tests with three skips. Live delegation remains unverified.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 88 | 1,547,988 |
| implement | 55 | 1,698,220 |
| review | 24 | 164,383 |
| **Total** | **167** | **3,410,591** |

<!-- wave:context-efficiency-state {"generation":101,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":55,"content_source_credit":2148141,"derived_artifact_credit":0,"direct_net":1698220,"estimated_tokens_saved":1698220,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":1498,"response_debit":453015,"source_credit_count":74,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":4592},"plan":{"calls":88,"content_source_credit":2470458,"derived_artifact_credit":479,"direct_net":1547988,"estimated_tokens_saved":1547988,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":9914,"response_debit":920301,"source_credit_count":53,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7266},"review":{"calls":24,"content_source_credit":220180,"derived_artifact_credit":186,"direct_net":164383,"estimated_tokens_saved":164383,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":8692,"response_debit":54674,"source_credit_count":18,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7383}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":167,"content_source_credit":4838779,"derived_artifact_credit":665,"direct_net":3410591,"estimated_tokens_saved":3410591,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":20104,"response_debit":1427990,"source_credit_count":145,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":19241},"wave_id":"2608i rename-guru-to-investigator"} -->
<!-- wave:context-efficiency end -->

## Estimated Exploration Avoided

<!-- wave:exploration-avoided begin -->

This is a bounded estimate from exact-match memory advisories. It is not added to measured Context Efficiency.

| Advisory surfaces | Citations | Records credited | Estimated tokens avoided |
| ---: | ---: | ---: | ---: |
| 11 | 0 | 6 | 7,957,153 |

estimated: a surfaced (or cited) advisory does not prove a re-exploration was avoided; this is grounded in the measured cost of the original exploration, scaled by a bounded exact-match attribution, and is NEVER summed into the measured Context Efficiency token total.

<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":6,"estimated_exploration_avoided":7957153,"surfaced_events":11} -->
<!-- wave:exploration-avoided end -->
