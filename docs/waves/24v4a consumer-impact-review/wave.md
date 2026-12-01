# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-11-30
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `24v4a consumer-impact-review`
Title: Consumer Impact Review

## Objective

Ship graph-assisted blast-radius review. Ask Guru for likely in-tree consumers via code_impact(symbol=...), confirm a consequential caller from source, identify released or artifact consumers absent from the graph, and exercise the relevant public boundary. Record evidence and gaps in existing review records.

## Specs

Spec ID: `24v4b-enh verify-affected-consumers`
Spec Status: `implemented`

## Participants

- Coordinator: wave coordinator
- Write-owning roles: <roles selected during Prepare wave>
- Requested review lanes: qa-reviewer, architecture-reviewer
- Required review lanes: qa-reviewer, architecture-reviewer, docs-contract-reviewer

Completed At: 2026-11-30

## Wave Summary

Wave `24v4a` (Consumer Impact Review) delivered one spec: Check the actual consumer of a change.

Intent outcome: The released v1.57.0 extractor installed no files from D and the expected payload from K despite two successful archive opens. The current graph identified a caller that source confirmed. The unavailable-graph replay recovered that caller from source and retained the unknown coverage of other callers. Baseline and candidate both detected the incompatible layout. This establishes consumer verification in these fixtures; the trial did not cover full upgrade or native Windows. [Fixture and results](evidence/result.md)

The independent QA, architecture and docs-contract reviewers approved all required criteria on the current installed Review wave prompt (`d0911c65fee2`). They verified the physical extraction and exact payload. The populated graph, publication-in-flight and missing-symbol paths preserved the coverage distinction. QA confirmed the scoped intent.

**Specs delivered:**

- **Check the actual consumer of a change** (`24v4b-enh verify-affected-consumers`) — AC-1, AC-2, AC-3 and AC-4 completed. Key decisions: Use existing graph impact and source retrieval to select the consumer, then exercise its supported entry point; Deliver the capability through the existing workflow and use the trial as acceptance evidence.

## Watchpoints

- Watchpoint — Use entry-point observations for behavior, fixture provenance for accuracy, and explicit limits for platform, visual or formal evidence.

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

- No external wave dependencies. Declare intra-wave dependencies with a `Depends On:` line containing full backticked spec IDs in each roster entry under `## Specs`.

## Review Checkpoints

### Current delivery assessment

2026-11-30: Intent outcome: The released v1.57.0 extractor installed no files from D and the expected payload from K despite two successful archive opens. The current graph identified a caller that source confirmed. The unavailable-graph replay recovered that caller from source and retained the unknown coverage of other callers. Baseline and candidate both detected the incompatible layout. This establishes consumer verification in these fixtures; the trial did not cover full upgrade or native Windows. [Fixture and results](evidence/result.md)

The independent QA, architecture and docs-contract reviewers approved all required criteria on the current installed Review wave prompt (`d0911c65fee2`). They verified the physical extraction and exact payload. The populated graph, publication-in-flight and missing-symbol paths preserved the coverage distinction. QA confirmed the scoped intent.

### Review history

### Closure retrospective

Retain `evidence/probe.py`, `evidence/result.md` so future reviewers can reproduce the controls and compare them with the observations on the reviewed revision. The framework guidance and this evidence already preserve the lesson. The memory proposal check returned zero candidates.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 20 | 13,463 |
| implement | 21 | 0 |
| review | 11 | 59,931 |
| **Total** | **52** | **73,394** |

<!-- wave:context-efficiency-state {"generation":53,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":21,"content_source_credit":2021,"derived_artifact_credit":0,"direct_net":-42482,"estimated_tokens_saved":0,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":520,"response_debit":48109,"source_credit_count":1,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":4126},"plan":{"calls":20,"content_source_credit":45019,"derived_artifact_credit":3506,"direct_net":13463,"estimated_tokens_saved":13463,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":5597,"response_debit":36508,"source_credit_count":18,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7043},"review":{"calls":11,"content_source_credit":7008,"derived_artifact_credit":43,"direct_net":59931,"estimated_tokens_saved":59931,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":347,"response_debit":43315,"source_credit_count":4,"source_credit_drop_count":0,"structural_source_credit":89563,"workflow_prompt_credit":6979}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":52,"content_source_credit":54048,"derived_artifact_credit":3549,"direct_net":30912,"estimated_tokens_saved":73394,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":6464,"response_debit":127932,"source_credit_count":23,"source_credit_drop_count":0,"structural_source_credit":89563,"workflow_prompt_credit":18148},"wave_id":"24v4a consumer-impact-review"} -->
<!-- wave:context-efficiency end -->

## Estimated Exploration Avoided

<!-- wave:exploration-avoided begin -->

This is a bounded estimate from exact-match memory advisories. It is not added to measured Context Efficiency.

| Advisory surfaces | Citations | Records credited | Estimated tokens avoided |
| ---: | ---: | ---: | ---: |
| 2 | 0 | 2 | 1,635,131 |

estimated: a surfaced (or cited) advisory does not prove a re-exploration was avoided; this is grounded in the measured cost of the original exploration, scaled by a bounded exact-match attribution, and is NEVER summed into the measured Context Efficiency token total.

<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":2,"estimated_exploration_avoided":1635131,"surfaced_events":2} -->
<!-- wave:exploration-avoided end -->

The implementation and its focused comparison are complete. Specialist delivery reviews remain pending for the integrated review. See [comparison evidence](evidence/result.md).
