# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-12-23
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `26sw7 distribution-change-kind-retirement`
Title: Distribution Change Kind Retirement

## Objective

Distribution maintainers can stop new use of a legacy change kind and direct users to its replacement while keeping historical records readable. Default projects and ADR creation retain their existing behavior.

## Specs

Spec ID: `26sw5-enh retire-distribution-change-kinds`
Spec Status: `implemented`

## Participants

- Coordinator: Wave Coordinator
- Write-owning roles: Engineering, QA and technical writer
- Requested review lanes: code-reviewer, qa-reviewer, architecture-reviewer, docs-contract-reviewer, security-reviewer
- Required review lanes: code-reviewer, qa-reviewer, architecture-reviewer, docs-contract-reviewer, security-reviewer

Completed At: 2026-12-23

## Wave Summary

Wave `26sw7 distribution-change-kind-retirement` (Distribution Change Kind Retirement) delivered one spec: Retire extra change kinds without breaking historical records.

Intent outcome: Achieved for AC-1 through AC-3 in the isolated profile matrix. The same historical change resolves and admits. New requests stop before allocation and point to the configured replacement. ADR creation remains independent. The shipped profile keeps its existing behavior.

- Docs-contract review passed. The reviewer verified that the MCP contract and layering rules match historical lookup and creation across the profile matrix. No downstream profile was changed.
- Retrospective. Test a distribution setting in a loaded profile as well as in the shipped default. The retirement matrix and the separate default oracle preserve this lesson. Memory preview proposed no new records.
- The wave folder contains the admitted specs, wave record and review ledger. The progress logs and ledger preserve the results of temporary tests and review probes.

**Specs delivered:**

- **Retire extra change kinds without breaking historical records** (`26sw5-enh retire-distribution-change-kinds`) — AC-1, AC-2 and AC-3 completed. Key decisions: Use a mapping over declared extras and derive one minting policy.

## Watchpoints

- Watchpoint — Distinguish lookup from allocation. Prevent direct publication from bypassing the profile. Keep the existing core retirement fixed.

## Finding Synthesis

<!-- wave:finding-synthesis begin -->
| Current finding | Disposition | Open block | Repair | Approval recheck |
| --- | --- | --- | --- | --- |
| 26sw7-arch-01 | do_now | no | completed | architecture-reviewer, qa-reviewer, code-reviewer |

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
| architecture-reviewer | readiness | approved | architecture-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| architecture-reviewer | delivery | approved | architecture-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| docs-contract-reviewer | readiness | approved | docs-contract-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| docs-contract-reviewer | delivery | approved | docs-contract-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| security-reviewer | readiness | approved | security-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| security-reviewer | delivery | approved | security-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| operator-signoff | delivery | approved | operator authorized closure after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
<!-- wave:review-status end -->

- operator-signoff: approved on 2026-12-23 for closure and release 1.67.0.

## Dependencies

- No external dependencies. Schedule after 26sw6 to serialize work on the shared MCP contract.

## Review Checkpoints

### Current delivery assessment

2026-12-23: Intent outcome: Achieved for AC-1 through AC-3 in the isolated profile matrix. The same historical change resolves and admits. New requests stop before allocation and point to the configured replacement. ADR creation remains independent. The shipped profile keeps its existing behavior.

- Docs-contract review passed. The reviewer verified that the MCP contract and layering rules match historical lookup and creation across the profile matrix. No downstream profile was changed.
- Retrospective. Test a distribution setting in a loaded profile as well as in the shipped default. The retirement matrix and the separate default oracle preserve this lesson. Memory preview proposed no new records.
- The wave folder contains the admitted specs, wave record and review ledger. The progress logs and ledger preserve the results of temporary tests and review probes.

### Honest assessments

2026-12-23: Implementation. The original private observation did not survive the session handoff. The spec progress log records the historical and allocation controls, the profile path correction and the successful matrix. Adoption in a downstream distribution remains untested.

2026-12-23: Review. The architecture reviewer found that two assertions assumed only feat could retire. After the repair, architecture, code and QA independently reproduced the old failures and verified the active, retired and default controls. All five delivery lanes approved. The final default run passed with 14,617 tests across 283 files and 44 skips. The receipt matches framework inputs `91c95d5a`. Operator signoff was pending at review.

2026-12-23: Close. The operator approved closure and publication of 1.67.0. The close preview verified the current default receipt. All three required criteria have evidence. No deferrals or unresolved delivery findings remain. Release qualification runs separately.

### Readiness

2026-12-23: Prepare wave — readiness approved under `review-policy-fe53fb0b95ea994961eb`. The council agreed unanimously (5/5, maximum severity none). All five required specialist lanes approved. The full red-team primer covered the standard review. QA recorded its prediction before receiving the primer. The chair assessed anonymized reports in random order and reconciled identities before final approval. QA, architecture, security and reality-checker served as fixed seats. Docs-contract filled the rotating seat.

The product-owner reviewer applied the framework-operator persona and acknowledged admission of 26sw5. The plan review found no unresolved operator decision. Disposable profiles at `53c57d73` simulated retirement with the existing mechanism.

The objective and 26sw5 each received `intent_fit: establishes`. Keep the extra kind declared so existing plans still parse. Use a separate optional retirement policy to block new requests and supply the distribution's remedy. Removing the declaration broke historical grammar. Changing only the message left structured fields pointing to enhancement creation.

A direct preview reached the allocator. An explicit retired ID under an active kind published without calling either allocator. Check both requested and supplied kinds before allocation or publication. Verify `build_id` and `next_available_prefix` calls alongside files, slots and locks. Derive consistent recovery fields or omit unsupported tool suggestions. Treat recovery text as data.

Delivery must exercise actual profile loading, historical admission, default behavior and ADR publication. For a retired `decision` mapped to `wf_new_adr`, the operator should see the configured remedy and no new spec. A stale enhancement recommendation or any durable write fails the check.

The plan is ready for separate activation. The decisions above cover readiness only. Delivery review and operator signoff remain pending.

### History

2026-12-23: The coordinator selected full primer depth for cross-component changes. Independent reviewers will inspect the same planning snapshot with read-only access. QA predicts before receiving the primer. Engineering owns implementation only after separate activation. Delivery requires evidence for each required criterion and the normal review and close gates.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 24 | 0 |
| implement | 412 | 5,636,869 |
| review | 874 | 0 |
| **Total** | **1,310** | **5,636,869** |

<!-- wave:context-efficiency-state {"generation":1324,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":412,"content_source_credit":7070157,"derived_artifact_credit":0,"direct_net":5636869,"estimated_tokens_saved":5636869,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":13740,"response_debit":1424395,"source_credit_count":181,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":4847},"plan":{"calls":24,"content_source_credit":37149,"derived_artifact_credit":1446,"direct_net":-9034,"estimated_tokens_saved":0,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":8545,"response_debit":51966,"source_credit_count":15,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":12882},"review":{"calls":874,"content_source_credit":3883970,"derived_artifact_credit":1451,"direct_net":-7250699,"estimated_tokens_saved":0,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":63721,"response_debit":11079798,"source_credit_count":202,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7399}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":1310,"content_source_credit":10991276,"derived_artifact_credit":2897,"direct_net":-1622864,"estimated_tokens_saved":5636869,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":86006,"response_debit":12556159,"source_credit_count":398,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":25128},"wave_id":"26sw7 distribution-change-kind-retirement"} -->
<!-- wave:context-efficiency end -->

## Estimated Exploration Avoided

<!-- wave:exploration-avoided begin -->

This is a bounded estimate from exact-match memory advisories. It is not added to measured Context Efficiency.

| Advisory surfaces | Citations | Records credited | Estimated tokens avoided |
| ---: | ---: | ---: | ---: |
| 82 | 0 | 38 | 32,208,419 |

estimated: a surfaced (or cited) advisory does not prove a re-exploration was avoided; this is grounded in the measured cost of the original exploration, scaled by a bounded exact-match attribution, and is NEVER summed into the measured Context Efficiency token total.

<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":38,"estimated_exploration_avoided":32208419,"surfaced_events":82} -->
<!-- wave:exploration-avoided end -->
