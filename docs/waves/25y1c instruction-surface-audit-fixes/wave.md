# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-12-13
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `25y1c instruction-surface-audit-fixes`
Title: Instruction Surface Audit Fixes

## Objective

Agents in Wavefoundry and its target repositories get instruction surfaces that match the installed skills and subagents and agree with each other. On Claude Code every code or documentation investigation goes to the `guru` subagent when available. The main session follows the Guru guide otherwise and retains `wf-explain` walkthroughs. The fixes come from the 2026-12-13 prompt audit, scoped by the operator.

## Specs

Spec ID: `25y03-enh instruction-surface-audit-fixes`
Spec Status: `implemented`

## Participants

- Coordinator: Codex main session
- Write-owning roles: implementer
- Requested review lanes: none
- Required review lanes: code-reviewer, qa-reviewer, docs-contract-reviewer

Completed At: 2026-12-14

## Wave Summary

Wave `25y1c` (Instruction Surface Audit Fixes) delivered one spec: Instruction Surface Audit Fixes.

Intent outcome: achieved in the rendered instructions. The saved 25y1c files show the original Guru naming. Wave 2608i then changed those names to Investigate and investigator. The renderer fixtures exercise both investigation routes and walkthrough priority. The passing combined suite covers the renamed tree. Live selection remains unverified.

**Specs delivered:**

- **Instruction Surface Audit Fixes** (`25y03-enh instruction-surface-audit-fixes`) — AC-1, AC-2, AC-3, AC-4, AC-5, AC-6, AC-7, AC-8 and AC-9 completed. Key decisions: The main session on Claude Code delegates every code or documentation investigation to the `guru` subagent; Keep the `wf-upgrade` approval gate as written.

## Watchpoints

- Watchpoint: open `seed_edit_allowed` for seed 050 and `framework_edit_allowed` for the renderer and tests; no ledger writes while `run_tests` runs.
- Watchpoint: refresh readiness for the revised routing and skill checks; macOS only, Windows, Linux and WSL2 unverified.

## Finding Synthesis

<!-- wave:finding-synthesis begin -->
| Current finding | Disposition | Open block | Repair | Approval recheck |
| --- | --- | --- | --- | --- |
| — | — | — | — | — |

*Machine review state — 0 findings; current: do_now 0, maybe_later 0, dont_do_later 0, not_issue 0*
<!-- wave:finding-synthesis end -->

## Review Evidence

<!-- wave:review-status begin -->
| Signoff | Phase | State | Why | Next action |
| --- | --- | --- | --- | --- |
| council-readiness | readiness | approved | council-chair approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| council-delivery | delivery | approved | council-chair approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| code-reviewer | readiness | approved | code-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| code-reviewer | delivery | approved | code-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| qa-reviewer | readiness | approved | qa-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| qa-reviewer | delivery | approved | qa-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| docs-contract-reviewer | readiness | approved | docs-contract-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| docs-contract-reviewer | delivery | approved | docs-contract-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| operator-signoff | delivery | approved | operator authorized closure after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
<!-- wave:review-status end -->

- operator-signoff: <approved when operator confirms closure>

## Dependencies

- No external wave dependencies. Declare intra-wave dependencies with a `Depends On:` line containing full backticked spec IDs in each roster entry under `## Specs`.

## Review Checkpoints

### Current delivery assessment

2026-12-14: Intent outcome: achieved in the rendered instructions. The saved 25y1c files show the original Guru naming. Wave 2608i then changed those names to Investigate and investigator. The renderer fixtures exercise both investigation routes and walkthrough priority. The passing combined suite covers the renamed tree. Live selection remains unverified.

### Honest assessments

- 2026-12-14 — Close assessment complete. The shared receipt and recorded delivery approvals cover the agreed criteria. No further gaps surfaced. Routing evidence covers rendered fixtures, with live host selection unverified. The checkpoints summarize disposable logs. Original pre-rename snapshots were copied to the local cache before cleanup.

- 2026-12-14 — Implementation evidence before recovery was partial. The initial full run exposed three mismatches in the Claude skill expectations. All 69 extension skill tests passed after correction. AC-8 stayed open until the combined run passed on the renamed tree.
- 2026-12-14 — Code, QA, docs-contract and council delivery reviewers approved. No further repair was needed for 25y1c. Both renderer profiles detected broken fallback and walkthrough priority. The council reproduced stale project-owned paths after a quiet repeat render. After merging upgrade guidance, check imported role paths separately. Verification covered 13 local files and found no stale routing there. Live host selection and Windows, Linux and WSL2 behavior remain unverified.

The shared framework receipt records 14,157 tests across 272 files, 17 skipped, result OK. Input hash `750fb6f957c2aa13608c59f09477745feff354b136eacf3ca6fb8ede6d667fe7`. Operator signoff remains pending.

### History

Initially paused 25y1c before delivery review to implement 2608i. The disposable pre-rename snapshot was `.wavefoundry/work/25y1c/before-rename/surfaces.tar.gz` (SHA-256 `21bbc17a28f0fa6682cec78918da806c1549455586765555a5cc4e7eeab15798`) to the routing after the separately authorized rename. A combined run verifies the final tree only.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 140 | 154,435 |
| implement | 51 | 0 |
| review | 42 | 77,697 |
| **Total** | **233** | **232,132** |

<!-- wave:context-efficiency-state {"generation":128,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":51,"content_source_credit":5056,"derived_artifact_credit":1398,"direct_net":-5569,"estimated_tokens_saved":0,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":1419,"response_debit":16016,"source_credit_count":6,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":5412},"plan":{"calls":140,"content_source_credit":1801811,"derived_artifact_credit":1025,"direct_net":154435,"estimated_tokens_saved":154435,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":20620,"response_debit":1640503,"source_credit_count":77,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":12722},"review":{"calls":42,"content_source_credit":144495,"derived_artifact_credit":289,"direct_net":77697,"estimated_tokens_saved":77697,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":12684,"response_debit":61786,"source_credit_count":20,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7383}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":233,"content_source_credit":1951362,"derived_artifact_credit":2712,"direct_net":226563,"estimated_tokens_saved":232132,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":34723,"response_debit":1718305,"source_credit_count":103,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":25517},"wave_id":"25y1c instruction-surface-audit-fixes"} -->
<!-- wave:context-efficiency end -->

## Estimated Exploration Avoided

<!-- wave:exploration-avoided begin -->

This is a bounded estimate from exact-match memory advisories. It is not added to measured Context Efficiency.

| Advisory surfaces | Citations | Records credited | Estimated tokens avoided |
| ---: | ---: | ---: | ---: |
| 6 | 0 | 6 | 7,957,153 |

estimated: a surfaced (or cited) advisory does not prove a re-exploration was avoided; this is grounded in the measured cost of the original exploration, scaled by a bounded exact-match attribution, and is NEVER summed into the measured Context Efficiency token total.

<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":6,"estimated_exploration_avoided":7957153,"surfaced_events":6} -->
<!-- wave:exploration-avoided end -->
