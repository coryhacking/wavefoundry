# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-12-13
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `25x34 checked-work-stage-2a`
Title: Checked Work Stage 2A

## Objective

An operator using the quiet honest-assessment trigger is asked when an agent claims a close, readiness or publish that was refused or only dry-run, and Claude Stops on long sessions stop reading the whole transcript. The close dry run lists every top-level work-folder entry, and the record's secret filter catches two more token forms. Every other deferred stage 1 finding waits for live data.

## Specs

Spec ID: `25x32-enh checked-work-stage-2a-refusals-and-stop-cost`
Spec Status: `implemented`

Spec ID: `25x33-debt work-inventory-and-secret-filter-follow-ups`
Spec Status: `implemented`

## Participants

- Coordinator: Claude Code main session
- Write-owning roles: implementer
- Requested review lanes: none
- Required review lanes: code-reviewer, qa-reviewer

Completed At: 2026-12-13

## Wave Summary

Wave `25x34` (Checked Work Stage 2A) delivered two specs: Checked work stage 2a: refused write calls and Stop cost and Work inventory and secret filter follow-ups.

Intent outcome: Achieved within the agreed limits. For 25x32 both host fixtures questioned refused and preview-only closes. Claude Stop median fell from 41.46 to 11.34 ms on a synthetic 64 MiB transcript. Evidence remains per action family and publish results are synthetic. For 25x33 a 50-entry budget counted 23 top-level entries before measuring children and displayed 20 names with three more reported. The filter tests cover encoded separators and terminal controls. The combined result meets the wave objective within the existing preview cap. Native Windows, Linux and WSL2 remain unverified.

**Specs delivered:**

- **Checked work stage 2a: refused write calls and Stop cost** (`25x32-enh checked-work-stage-2a-refusals-and-stop-cost`) — AC-1, AC-2, AC-3, AC-4, AC-5 and AC-6 completed. Key decisions: Fix only the known items now; leave the other deferred findings until the live log shows them; Widen the existing envelope check to the write lists rather than add a per-tool rule.
- **Work inventory and secret filter follow-ups** (`25x33-debt work-inventory-and-secret-filter-follow-ups`) — AC-1, AC-2, AC-3 and AC-4 completed. Key decisions: Separate spec in the stage 2a wave; List first, then measure.

## Watchpoints

- Watchpoint: both specs edit `action_record.py` (25x32 the refusal check, 25x33 `_SECRET`); give them to one implementer or sequence the edits.
- Watchpoint: one review round plus a narrow recheck (operator preference after stage 1 took four rounds). Other deferred stage 1 findings are a follow-up for stage 2b, after live data.
- Executed on macOS only; Windows, Linux and WSL2 unverified.

## Finding Synthesis

<!-- wave:finding-synthesis begin -->
| Current finding | Disposition | Open block | Repair | Approval recheck |
| --- | --- | --- | --- | --- |
| 25x34-claude-blocks | do_now | no | completed | code-reviewer |
| 25x34-preview-order | do_now | no | completed | docs-contract-reviewer |

*Machine review state — 2 findings; current: do_now 2, maybe_later 0, dont_do_later 0, not_issue 0*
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
| operator-signoff | delivery | approved | operator authorized closure after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| docs-contract-reviewer | delivery | approved | docs-contract-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
<!-- wave:review-status end -->

- operator-signoff: approved on 2026-12-13 after both repairs.

## Dependencies

- No external wave dependencies. Declare intra-wave dependencies with a `Depends On:` line containing full backticked spec IDs in each roster entry under `## Specs`.

## Review Checkpoints

### Current delivery assessment

2026-12-13: Intent outcome: Achieved within the agreed limits. For 25x32 both host fixtures questioned refused and preview-only closes. Claude Stop median fell from 41.46 to 11.34 ms on a synthetic 64 MiB transcript. Evidence remains per action family and publish results are synthetic. For 25x33 a 50-entry budget counted 23 top-level entries before measuring children and displayed 20 names with three more reported. The filter tests cover encoded separators and terminal controls. The combined result meets the wave objective within the existing preview cap. Native Windows, Linux and WSL2 remain unverified.

### Delivery review · 2026-12-13

The red-team primer reproduced a dry-run wave close masked by a successful gate close on both hosts. Reading 5 of 25x32 accepts matching by action family. Revisit operation-specific matching in Stage 2B if live examples recur. For omitted names, inspect the path in the close preview.

Architecture, security, QA and reality-checker approved the initial delivery. The code reviewer found that Claude joined native result blocks before decoding them, allowing two refusals to support a close claim. The rotating docs-contract reviewer found that the MCP contract promised global size ordering. The council chair confirmed both findings and withheld approval.

One repair separated native results and corrected the contract. Fresh code, QA, docs-contract and chair checks all approved. Restoring joined decoding in memory failed two refusal cases. Restoring global size ordering displaced a stopped directory under the cap. Mixed success stayed quiet. With 20 files and one directory, a budget of 21 put the stopped directory first and 22 restored size ordering. Both findings are complete. The high severity advisory reflects the material impact of the original false confirmation.

QA found all seven required and three important criteria met across both specs, including the build goal, inventory guard and secret filter regressions. The chair judged both specs and the wave to meet their intent. The post-repair framework run passed on macOS with 14,130 tests across 270 files and 17 skips. The operator approved closure after both repairs.

### Closure retrospective

Docs-contract review: performed with findings. The corrected MCP contract and capped inventory test preserve the ordering decision. The Claude regression test preserves the lesson that one result can contain several independent blocks. Memory review proposed no new candidates. The tests and contract already cover both lessons.

The spec Progress Logs retain the initial readings and the ledger retains the independent QA and chair readiness rechecks after the initial integrity declarations prevented approval. No unique proof depends on temporary reviewer reports, receipt copies, browser probes or the focused test log. Only the wave record, specs and ledger need retention in this folder.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 23 | 30,276 |
| implement | 279 | 0 |
| review | 230 | 1,054,076 |
| **Total** | **532** | **1,084,352** |

<!-- wave:context-efficiency-state {"generation":536,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":279,"content_source_credit":1023583,"derived_artifact_credit":0,"direct_net":-1337188,"estimated_tokens_saved":0,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":9239,"response_debit":2356784,"source_credit_count":73,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":5252},"plan":{"calls":23,"content_source_credit":68114,"derived_artifact_credit":3648,"direct_net":30276,"estimated_tokens_saved":30276,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":8473,"response_debit":40279,"source_credit_count":9,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7266},"review":{"calls":230,"content_source_credit":3695687,"derived_artifact_credit":511,"direct_net":1054076,"estimated_tokens_saved":1054076,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":22977,"response_debit":2626324,"source_credit_count":148,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7179}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":532,"content_source_credit":4787384,"derived_artifact_credit":4159,"direct_net":-252836,"estimated_tokens_saved":1084352,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":40689,"response_debit":5023387,"source_credit_count":230,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":19697},"wave_id":"25x34 checked-work-stage-2a"} -->
<!-- wave:context-efficiency end -->

## Estimated Exploration Avoided

<!-- wave:exploration-avoided begin -->

This is a bounded estimate from exact-match memory advisories. It is not added to measured Context Efficiency.

| Advisory surfaces | Citations | Records credited | Estimated tokens avoided |
| ---: | ---: | ---: | ---: |
| 27 | 0 | 7 | 24,176,910 |

estimated: a surfaced (or cited) advisory does not prove a re-exploration was avoided; this is grounded in the measured cost of the original exploration, scaled by a bounded exact-match attribution, and is NEVER summed into the measured Context Efficiency token total.

<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":7,"estimated_exploration_avoided":24176910,"surfaced_events":27} -->
<!-- wave:exploration-avoided end -->
