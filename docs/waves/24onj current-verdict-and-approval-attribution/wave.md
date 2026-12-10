# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-12-06
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `24onj current-verdict-and-approval-attribution`
Title: Current Verdict And Approval Attribution

## Objective

A maintainer can identify the reviewed delivery verdict and the role responsible for each approval. A correction remains traceable to the earlier assessment.

## Changes

Spec ID: `24ma7-bug select-current-delivery-verdict`
Spec Status: `implemented`

Spec ID: `24oni-bug attribute-approval-to-recorded-role`
Spec Status: `implemented`

## Participants

- Coordinator: Engineering
- Write-owning roles: Lifecycle summary and prompt implementer for 24ma7; review projection implementer for 24oni. Coordinate shared test and contract edits.
- Requested review lanes: docs-contract-reviewer
- Required review lanes: code-reviewer, qa-reviewer, architecture-reviewer, docs-contract-reviewer

Completed At: 2026-11-28

## Wave Summary

Wave `24onj` (Current Verdict And Approval Attribution) delivered two changes: Select the current delivery verdict at close and Attribute approval decisions to the recorded role.

Intent outcome: Achieved in the exercised close and review flows. Close selects the designated verdict with its evidence and limitations across same-day corrections. Review rows distinguish the recorded reviewer’s decision from operator authorization even when both share a recording account. These records describe role decisions and recorder metadata. Actual human identity and program execution require separate evidence.

**Changes delivered:**

- **Select the current delivery verdict at close** (`24ma7-bug select-current-delivery-verdict`) — AC-1, AC-2 and AC-3 completed.
- **Attribute approval decisions to the recorded role** (`24oni-bug attribute-approval-to-recorded-role`) — AC-1, AC-2 and AC-3 completed.

## Watchpoints

- Watchpoint: preserve historical summaries and approval authority. Coordinate edits to shared lifecycle tests and the tool-surface contract.

## Finding Synthesis

<!-- wave:finding-synthesis begin -->
| Current finding | Disposition | Open block | Repair | Approval recheck |
| --- | --- | --- | --- | --- |
| fenced-summary-publication | do_now | no | completed | qa-reviewer |
| unclosed-markdown-verdict | do_now | no | completed | code-reviewer |
| unterminated-summary-transplant | do_now | no | completed | code-reviewer, qa-reviewer, architecture-reviewer |

*Machine review state — 3 findings; current: do_now 3, maybe_later 0, dont_do_later 0, not_issue 0*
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
| operator-signoff | delivery | approved | operator authorized closure after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
<!-- wave:review-status end -->

- operator-signoff: <approved when operator confirms closure>

## Dependencies

- The two fixes can proceed independently. Integrate their public lifecycle tests and MCP contract changes together.

## Review Checkpoints

### Current delivery assessment

2026-11-28: Intent outcome: Achieved in the exercised close and review flows. Close selects the designated verdict with its evidence and limitations across same-day corrections. Review rows distinguish the recorded reviewer’s decision from operator authorization even when both share a recording account. These records describe role decisions and recorder metadata. Actual human identity and program execution require separate evidence.

### Delivery review history

2026-11-28: Code review reproduced selection of a hidden verdict after an unclosed fence or comment. QA reproduced publication into a fenced Wave Summary example. Both findings entered repair cycle 1. The close and checklist tests now exercise these cases through public preview and publication.

2026-11-28: Cycle 2 addressed a publication failure that appeared only when rereading the closed record. Close now asks the author to finish a Markdown fence or HTML comment that would hide later sections. The public regression verifies refusal without a write, successful retry and an identical archived reread.

2026-11-28: Code, QA, architecture and docs-contract reviewers approved the repaired implementation. QA confirmed the current assessment and all six required criteria. An upgrade rehearsal using the published 1.56.1 artifact retained the readied receipt, both event ledgers and the archived record. It exercised prompt reconciliation and the docs gate. Dependency setup and index publication were outside that rehearsal.

2026-11-28: Full framework verification passed, 13,739 tests across 262 files with 17 skips. The first run found one legacy actor-name literal in a test expectation. The corrected test reads the actor from the fixture. The final run wrote a successful receipt for framework inputs `071217557b15726f220f6244d9eeb53dcb38a6819d02523da4cf4a7911259e71`.

2026-11-28: Closure reconciliation retained the wave record, both admitted specs and the authoritative event ledger. The public Close round-trip tests and tool contract already capture the two repair lessons about Markdown visibility and preserving the qualified verdict. No additional memory candidate was needed.

### Readiness review

2026-11-28: Plan review resolved the two presentation contracts. Use one visible third-level heading for the current assessment. End its body at the next peer or higher-level heading. Preserve the existing summary on a closed record with ambiguous historical candidates. Attribute a decision to its recorded role, label identity fields by their source and preserve active and closed projection compatibility.

QA prediction before receiving the primer, recorded verbatim:

> Independent prediction, before primer. Input: a wave with two same-date opposing review assessments, the explicitly designated expanded assessment first, with a separate limitations paragraph, and QA delivery approval plus operator signoff recorded under one Git handle/OS account. Close preview and publication should select the expanded assessment with its complete limitation in either paragraph order. Public review/projection should describe QA approval and operator authorization as distinct role actions, with recorder provenance separate. Falsifier: reorder the paragraphs and change the selected text, omit the qualification, attribute both decisions to the handle, or imply either role ran a program. Negative control: mark both assessments current; preview must report ambiguity and publication must preserve preexisting summary bytes.

2026-11-28: Standard readiness primer. On 22bs0, both candidates say achieved, and v1.56.1 selected the older scope. On 24o8w, both explanations name the same handle while the ledger records different actors. Code, QA, architecture and docs-contract reviewers checked the clarified specs. Security checked marker spoofing and name escaping; reality checked scope and recorder identity against the retained records. Docs-contract considered a stable pointer; the designated heading avoids pointer management and still covers same-day corrections. Dropping recording provenance would remove useful audit information. No context-savings work is admitted.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 55 | 2,902,087 |
| implement | 23 | 436,979 |
| review | 34 | 2,074,879 |
| **Total** | **112** | **5,413,945** |

<!-- wave:context-efficiency-state {"generation":84,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":23,"content_source_credit":449075,"derived_artifact_credit":0,"direct_net":436979,"estimated_tokens_saved":436979,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":533,"response_debit":15648,"source_credit_count":6,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":4085},"plan":{"calls":55,"content_source_credit":3027855,"derived_artifact_credit":4208,"direct_net":2902087,"estimated_tokens_saved":2902087,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":4682,"response_debit":137561,"source_credit_count":65,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":12267},"review":{"calls":34,"content_source_credit":2195226,"derived_artifact_credit":2794,"direct_net":2074879,"estimated_tokens_saved":2074879,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":835,"response_debit":122306,"source_credit_count":17,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":0}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":112,"content_source_credit":5672156,"derived_artifact_credit":7002,"direct_net":5413945,"estimated_tokens_saved":5413945,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":6050,"response_debit":275515,"source_credit_count":88,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":16352},"wave_id":"24onj current-verdict-and-approval-attribution"} -->
<!-- wave:context-efficiency end -->

## Estimated Exploration Avoided

<!-- wave:exploration-avoided begin -->

This is a bounded estimate from exact-match memory advisories. It is not added to measured Context Efficiency.

| Advisory surfaces | Citations | Records credited | Estimated tokens avoided |
| ---: | ---: | ---: | ---: |
| 5 | 0 | 5 | 2,208,681 |

estimated: a surfaced (or cited) advisory does not prove a re-exploration was avoided; this is grounded in the measured cost of the original exploration, scaled by a bounded exact-match attribution, and is NEVER summed into the measured Context Efficiency token total.

<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":5,"estimated_exploration_avoided":2208681,"surfaced_events":5} -->
<!-- wave:exploration-avoided end -->
