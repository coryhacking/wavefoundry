# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-12-19
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `266ug uv-bootstrap-0-13-10`
Title: Refresh the uv bootstrap pin

## Objective

Fresh installs without uv receive the eligible, hash-verified bootstrap release. Existing installations keep their current uv during ordinary setup.

## Specs

Spec ID: `265lh-maint refresh-uv-bootstrap-pin`
Spec Status: `implemented`

## Participants

- Coordinator: Coordinator
- Write-owning roles: Implementer
- Requested review lanes: release-reviewer, security-reviewer
- Required review lanes: code-reviewer, release-reviewer, security-reviewer

Completed At: 2026-12-19

## Wave Summary

Wave `266ug` (Refresh the uv bootstrap pin) delivered one spec: Refresh the uv bootstrap pin to 0.13.10.

Intent outcome: Achieved in the setup fixtures. The 18 filenames and digests match both PyPI responses. A well-formed wrong digest passes format checks and fails the exact inventory comparison. All 220 managed setup tests passed without skips. The installer tests isolate network calls. No existing uv installation was replaced.

**Specs delivered:**

- **Refresh the uv bootstrap pin to 0.13.10** (`265lh-maint refresh-uv-bootstrap-pin`) — AC-1 and AC-2 completed.

## Watchpoints

- Watchpoint — verify the complete wheel inventory before packaging.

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
| release-reviewer | readiness | approved | release-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| release-reviewer | delivery | approved | release-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| security-reviewer | readiness | approved | security-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| security-reviewer | delivery | approved | security-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| operator-signoff | delivery | approved | operator authorized closure after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
<!-- wave:review-status end -->

- operator-signoff: <approved when operator confirms closure>

## Dependencies

- No external wave dependencies. Declare intra-wave dependencies with a `Depends On:` line containing full backticked spec IDs in each roster entry under `## Specs`.

## Review Checkpoints

### Current delivery assessment

2026-12-19: Intent outcome: Achieved in the setup fixtures. The 18 filenames and digests match both PyPI responses. A well-formed wrong digest passes format checks and fails the exact inventory comparison. All 220 managed setup tests passed without skips. The installer tests isolate network calls. No existing uv installation was replaced.

### Readiness review

The council chair, red team and rotating architecture reviewer required an independent comparison because a stale hash can look valid. Security, release and code reviewers agreed. The chair tested hash failure and retention of installed uv at the dependency installation boundary.

### Delivery review

2026-12-19 — Code, security and release reviewers approved both criteria. The chair, red team and rotating architecture reviewer agreed. The altered ARMv6 hash passed format checks but failed both metadata comparisons. The setup fixtures preserved installed uv and stopped on a failed bootstrap hash. Both PyPI views share the same publisher. Recheck eligibility and published digests at release.

### Honest assessments

- 2026-12-19 — Implementation. AC-1 and AC-2 passed. Compared 18 published filename and digest pairs to the constants. No wheel payload downloads or live installs. The default suite passed 14,338 tests including 37 skips, run ccc8953bcb3a47749addce9dcdd545d8.
- 2026-12-19 — Review. No repairs needed. All required independent delivery approvals are current. Operator signoff and release authorization remain open.
- 2026-12-19 — Close. No further gaps surfaced. Both criteria have evidence. All 18 wheel hashes matched the published metadata. Ordinary setup keeps existing installations. The three release profiles passed against the same framework inputs. The work folder holds temporary metadata, snapshots and duplicate logs. The qualification reports remain in the project cache.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 88 | 0 |
| implement | 367 | 0 |
| review | 23 | 79,309 |
| **Total** | **478** | **79,309** |

<!-- wave:context-efficiency-state {"generation":223,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":367,"content_source_credit":919546,"derived_artifact_credit":0,"direct_net":-1016996,"estimated_tokens_saved":0,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":10316,"response_debit":1941207,"source_credit_count":63,"source_credit_drop_count":0,"structural_source_credit":7220,"workflow_prompt_credit":7761},"plan":{"calls":88,"content_source_credit":329342,"derived_artifact_credit":3540,"direct_net":-101181,"estimated_tokens_saved":0,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":8183,"response_debit":438602,"source_credit_count":51,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":12722},"review":{"calls":23,"content_source_credit":117569,"derived_artifact_credit":1402,"direct_net":79309,"estimated_tokens_saved":79309,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":5787,"response_debit":41274,"source_credit_count":13,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7399}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":478,"content_source_credit":1366457,"derived_artifact_credit":4942,"direct_net":-1038868,"estimated_tokens_saved":79309,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":24286,"response_debit":2421083,"source_credit_count":127,"source_credit_drop_count":0,"structural_source_credit":7220,"workflow_prompt_credit":27882},"wave_id":"266ug uv-bootstrap-0-13-10"} -->
<!-- wave:context-efficiency end -->

## Estimated Exploration Avoided

<!-- wave:exploration-avoided begin -->

This is a bounded estimate from exact-match memory advisories. It is not added to measured Context Efficiency.

| Advisory surfaces | Citations | Records credited | Estimated tokens avoided |
| ---: | ---: | ---: | ---: |
| 7 | 0 | 5 | 5,471,949 |

estimated: a surfaced (or cited) advisory does not prove a re-exploration was avoided; this is grounded in the measured cost of the original exploration, scaled by a bounded exact-match attribution, and is NEVER summed into the measured Context Efficiency token total.

<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":5,"estimated_exploration_avoided":5471949,"surfaced_events":7} -->
<!-- wave:exploration-avoided end -->
