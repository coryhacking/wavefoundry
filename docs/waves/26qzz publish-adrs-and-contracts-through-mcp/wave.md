# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-12-22
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `26qzz publish-adrs-and-contracts-through-mcp`
Title: Publish ADRs and behavior contracts through MCP

## Objective

Decision authors and contract maintainers can save a completed page through MCP and find it in the right index. A retry after interruption restores the missing link without duplicating the page or changing its approval status.

## Specs

Spec ID: `26r96-enh publish-adrs-through-mcp`
Spec Status: `implemented`

Spec ID: `26rd1-enh publish-contracts-through-mcp`
Spec Status: `implemented`
Depends On: `26r96-enh publish-adrs-through-mcp`

## Participants

- Coordinator: Wave Coordinator
- Write-owning roles: Framework engineer, MCP engineer, technical writer and QA
- Requested review lanes: code-reviewer, qa-reviewer, architecture-reviewer, docs-contract-reviewer, security-reviewer
- Required review lanes: code-reviewer, qa-reviewer, architecture-reviewer, docs-contract-reviewer, security-reviewer

Completed At: 2026-12-22

## Wave Summary

Wave `26qzz` (Publish ADRs and behavior contracts through MCP) delivered two specs: Publish architecture decisions through MCP and Publish behavior contracts through MCP.

Intent outcome: achieved for both specs and the shared objective. QA measured one resolving link after normal creation and after recovering an interrupted publication for each tool. Replay preserved page and index bytes, file identity, modification time and status. The registered tests in `test_artifact_tools.py` also verify refusal when the saved page differs. The tools check supported layouts and draft structure. Authors still judge content, verify evidence and resolve ambiguous indexes.

**Specs delivered:**

- **Publish architecture decisions through MCP** (`26r96-enh publish-adrs-through-mcp`) — AC-1, AC-2, AC-3 and AC-4 completed. Key decisions: Use the requested named tool with a shared writer and default preview.
- **Publish behavior contracts through MCP** (`26rd1-enh publish-contracts-through-mcp`) — AC-1, AC-2, AC-3 and AC-4 completed. Key decisions: Use the requested named tool with a shared writer and default preview.

## Watchpoints

- Watchpoint — integrate ADR publication before contract creation. Keep spec dispatch and auto-approval separate. Check conflicts and legacy links before publishing.
- Product-owner admission review against f8e31ba0 endorsed both outcomes with safe preview, containment, recovery and unchanged author authority. The independent integration review identified roster, action logging and upgrade guards. Both planning lanes were read-only.

## Finding Synthesis

<!-- wave:finding-synthesis begin -->
| Current finding | Disposition | Open block | Repair | Approval recheck |
| --- | --- | --- | --- | --- |
| 26qzz-drafts | do_now | no | completed | code-reviewer, qa-reviewer, docs-contract-reviewer |
| 26qzz-exclusions | do_now | no | completed | security-reviewer |
| 26qzz-links | do_now | no | completed | code-reviewer, qa-reviewer, architecture-reviewer, docs-contract-reviewer, security-reviewer |
| 26qzz-upgrade | do_now | no | completed | security-reviewer |

*Machine review state — 4 findings; current: do_now 4, maybe_later 0, dont_do_later 0, not_issue 0*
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
| architecture-reviewer | readiness | approved | architecture-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| architecture-reviewer | delivery | approved | architecture-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| docs-contract-reviewer | readiness | approved | docs-contract-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| docs-contract-reviewer | delivery | approved | docs-contract-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| security-reviewer | readiness | approved | security-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| security-reviewer | delivery | approved | security-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| operator-signoff | delivery | approved | operator authorized closure after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
<!-- wave:review-status end -->

- operator-signoff: <approved when operator confirms closure>

## Dependencies

- No external wave dependencies. Declare intra-wave dependencies with a `Depends On:` line containing full backticked spec IDs in each roster entry under `## Specs`.

## Review Checkpoints

### Current delivery assessment

Intent outcome: achieved for both specs and the shared objective. QA measured one resolving link after normal creation and after recovering an interrupted publication for each tool. Replay preserved page and index bytes, file identity, modification time and status. The registered tests in `test_artifact_tools.py` also verify refusal when the saved page differs. The tools check supported layouts and draft structure. Authors still judge content, verify evidence and resolve ambiguous indexes.

### Honest assessments

- 2026-12-22 implementation. The initial checks supported all eight criteria on the cases exercised. The first assessment identified no further gap. It missed the cases below, so the initial suite alone did not establish the full objective.
- 2026-12-22 review. The first independent verdicts established partial delivery. The repaired code passed 143 focused tests across publication, handlers and allocation. Five fresh reviewers verified the affected boundaries, including negative controls. The release matrix remains a separate check.
- 2026-12-22 close. Complete for both specs. The default suite and both release profiles passed. The original 1,000-candidate timing measurement exceeded its 75 ms budget at 92 ms. The isolated file and the full rerun passed without changes to code or budgets. The cause remains unconfirmed.

### Review history

2026-12-22: Readiness. The full red-team primer highlighted historical duplicates and excluded pages. QA predicted the nested recovery outcome independently. Architecture, security, QA, reality and rotating docs-contract seats supported candidate-scoped checks, author-confirmed audience and CLI fallback. Code review agreed. Five independent specialists and the council chair approved both outcomes against the current receipt.

2026-12-22: Allocation. The coordinator owned the shared publisher, allocation and integration. Independent writing lanes handled MCP registration and host fixtures, seed and local instructions, and publisher tests. Each worked from f8e31ba0 and the same agreed API with disjoint edits. The ADR adapter preceded contract registration. Guard probes ran in memory. Temporary evidence lives under the wave work folder.

2026-12-22 delivery. The first reviewers blocked publication after finding duplicate Markdown links, unfinished drafts, an exclusion hidden by a UTF-8 signature and a checkpoint race with upgrades. Reverification extended the failing cases to nested lists, seed instructions, multiline comments, redirected contract claims and YAML comments. The initial verdict was partial for both specs. These findings retain their impact rating in the review history.

2026-12-22 repair verification. Code, QA, architecture, docs-contract and security approved both specs on the 38 reviewed files at `6418a8e04138842dcc76f76d7e119ed3d9b0f376`. The registered tests detected removal of the relevant guards. QA confirmed concurrent recovery with distinct IDs. Docs-contract checked local and installed guidance, including status preservation and the separate CLI fallback. The current Prepare receipt required council readiness only. The ledger records the independent findings, repairs and approvals.

2026-12-22 retrospective. A saved page can outlive an interrupted index update. Always compare the exact saved bytes and check that the proposed link is visible before reporting recovery. The MCP tool contract and the registered replay, conflict and visibility tests preserve this lesson. The wave memory preview proposed no records. A separate memory would duplicate these checks. The record folder contains the wave, two specs and their review ledger. Temporary probes and logs have no unique approval evidence and can expire with the owned work folder.

2026-12-22 release verification. Each profile ran 283 files. The default suite reported 14,547 tests and 44 skips (wf-run:81c133c9905e482595a4af4240c73e05). The second profile reported 14,511 tests and 79 skips. The declared profile reported 14,547 tests and 44 skips. Both comparisons passed, including the 35 default-only skips in the second profile. The operator authorized closure and publication after verification. No findings were waived.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 349 | 274,575 |
| implement | 266 | 7,788,233 |
| review | 801 | 0 |
| **Total** | **1,416** | **8,062,808** |

<!-- wave:context-efficiency-state {"generation":1159,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":266,"content_source_credit":8727838,"derived_artifact_credit":0,"direct_net":7788233,"estimated_tokens_saved":7788233,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":8352,"response_debit":936724,"source_credit_count":288,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":5471},"plan":{"calls":349,"content_source_credit":4170726,"derived_artifact_credit":4288,"direct_net":274575,"estimated_tokens_saved":274575,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":13454,"response_debit":3894333,"source_credit_count":151,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7348},"review":{"calls":801,"content_source_credit":9022719,"derived_artifact_credit":1562,"direct_net":-4473030,"estimated_tokens_saved":0,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":56263,"response_debit":13453266,"source_credit_count":286,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":12218}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":1416,"content_source_credit":21921283,"derived_artifact_credit":5850,"direct_net":3589778,"estimated_tokens_saved":8062808,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":78069,"response_debit":18284323,"source_credit_count":725,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":25037},"wave_id":"26qzz publish-adrs-and-contracts-through-mcp"} -->
<!-- wave:context-efficiency end -->

## Estimated Exploration Avoided

<!-- wave:exploration-avoided begin -->

This is a bounded estimate from exact-match memory advisories. It is not added to measured Context Efficiency.

| Advisory surfaces | Citations | Records credited | Estimated tokens avoided |
| ---: | ---: | ---: | ---: |
| 104 | 0 | 34 | 60,413,454 |

estimated: a surfaced (or cited) advisory does not prove a re-exploration was avoided; this is grounded in the measured cost of the original exploration, scaled by a bounded exact-match attribution, and is NEVER summed into the measured Context Efficiency token total.

<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":34,"estimated_exploration_avoided":60413454,"surfaced_events":104} -->
<!-- wave:exploration-avoided end -->
