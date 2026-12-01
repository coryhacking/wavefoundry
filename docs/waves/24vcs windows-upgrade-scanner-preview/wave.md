# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-12-01
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `24vcs windows-upgrade-scanner-preview`
Title: Windows Upgrade Scanner Preview

## Objective

Restore the Windows upgrade preview with valid local rules. Keep invalid rules blocked, distinguish unavailable validation, and verify a usable path starting from the affected release.

## Specs

Spec ID: `24vcr-bug windows-scanner-preview-home`
Spec Status: `implemented`

## Participants

- Coordinator: wave coordinator
- Write-owning roles: implementer and fixture QA
- Requested review lanes: code-reviewer, qa-reviewer, security-reviewer, release-reviewer
- Required review lanes: code-reviewer, qa-reviewer, release-reviewer, security-reviewer

Completed At: 2026-12-01

## Wave Summary

Wave `24vcs` (Windows Upgrade Scanner Preview) delivered one spec: Restore scanner pre-flight on native Windows.

Intent outcome: achieved in the mixed-version and Windows home-resolution simulations. The actual 1.57 launcher loaded the incoming scanner, accepted valid rules and continued to refuse invalid rules. The corrected launcher distinguished unavailable validation from incompatible rules without exposing the child diagnostic marker. Native Windows 11 reproduction comes from the operator on Waveforge 1.57.0; the upstream candidate ran on macOS and still requires native field confirmation. Keep the [observations and native acceptance steps](evidence/result.md) and [replay script](evidence/probe_preview.py) as version-specific proof.

**Specs delivered:**

- **Restore scanner pre-flight on native Windows** (`24vcr-bug windows-scanner-preview-home`) — AC-1, AC-2 and AC-3 completed. Key decisions: Preserve the child allowlist and isolate preview from unnecessary initialization. Validate the old-code window.

## Watchpoints

- Watchpoint — preserve the cleared environment, rule validation and bounded diagnostics. Separate simulated and native Windows observations.

## Finding Synthesis

<!-- wave:finding-synthesis begin -->
| Current finding | Disposition | Open block | Repair | Approval recheck |
| --- | --- | --- | --- | --- |
| late-parser-unavailable | do_now | no | completed | code-reviewer, council-delivery |
| public-issue-projection | do_now | no | completed | reality-checker, council-delivery |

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
| release-reviewer | readiness | approved | release-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| release-reviewer | delivery | approved | release-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| security-reviewer | readiness | approved | security-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| security-reviewer | delivery | approved | security-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| operator-signoff | delivery | approved | operator authorized closure after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| reality-checker | delivery | withheld | repaired findings require fresh approval: public-issue-projection | record a fresh independent approval for reality-checker |
<!-- wave:review-status end -->

- operator-signoff: <approved when operator confirms closure>

## Dependencies

- No external wave dependencies. Declare intra-wave dependencies with a `Depends On:` line containing full backticked spec IDs in each roster entry under `## Specs`.

## Review Checkpoints

### Current delivery assessment

Intent outcome: achieved in the mixed-version and Windows home-resolution simulations. The actual 1.57 launcher loaded the incoming scanner, accepted valid rules and continued to refuse invalid rules. The corrected launcher distinguished unavailable validation from incompatible rules without exposing the child diagnostic marker. Native Windows 11 reproduction comes from the operator on Waveforge 1.57.0; the upstream candidate ran on macOS and still requires native field confirmation. Keep the [observations and native acceptance steps](evidence/result.md) and [replay script](evidence/probe_preview.py) as version-specific proof.


### Readiness

Cold QA predicted that the v1.57.0 public entry would refuse a harmless rules fixture if its isolated validator reached home resolution with no usable home. Success under those same conditions would falsify the prediction; refusal before the validator starts would leave it untested. The full-depth primer identified two owners on the first hop. The installed runner chooses the restricted environment and emits the public message, while its helper imports the staged package's validator. Release review favored deferring finding-ID initialization so affected installations can reach the change without forwarding additional variables.

Code, QA, release and security reviewers approved receipt `011133dd0629062be037`. Tagged-function controls preserved the locale and SystemRoot allowlist. Compatible and not-applicable results passed; unsupported and unavailable results refused with the same historical recovery advice. The chair judged the spec and wave intent testable. Delivery must distinguish the upstream tagged control, a portable Windows simulation, the downstream field report and any native official-package observation.


### Final independent delivery

Code, QA, release and security approved q79m, and the delivery chair confirmed the stated intent for stock upstream within the tested platform coverage. Two earlier AC-2 findings withheld approval. A parser-worker outage late in a valid merge produced rules-conversion advice; a benign extra structured diagnostic reached the public error. Fresh reviewers confirmed the repaired scanner parses twice, configures once, and treats unavailability at each operation as incomplete. Both failure classes still exit 3 without modifying the protected files. The operator sees recognized reason codes and recovery advice. Child stderr and extra diagnostic fields stayed out of the final output.

The stock scanner derives genuine bounded field names and rule IDs from the parsed rules. A substituted child could invent a plausible location in the typed return value. Reviewers retained that observation and traced the only shipped caller, which prints allowlisted reason codes. Fresh QA reproduced the earlier standalone regression-test setup failure, then verified the corrected case alone and all 18 scanner tests. Native Windows and the renamed downstream distribution remain pending field checks. Operator signoff was pending when specialist and council review completed.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 132 | 0 |
| implement | 9 | 2,356 |
| review | 112 | 174,014 |
| **Total** | **253** | **176,370** |

<!-- wave:context-efficiency-state {"generation":144,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":9,"content_source_credit":0,"derived_artifact_credit":0,"direct_net":2356,"estimated_tokens_saved":2356,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":199,"response_debit":1097,"source_credit_count":0,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":3652},"plan":{"calls":132,"content_source_credit":296091,"derived_artifact_credit":2643,"direct_net":-581194,"estimated_tokens_saved":0,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":7173,"response_debit":879798,"source_credit_count":45,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7043},"review":{"calls":112,"content_source_credit":435723,"derived_artifact_credit":1536,"direct_net":174014,"estimated_tokens_saved":174014,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":17497,"response_debit":252727,"source_credit_count":63,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":6979}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":253,"content_source_credit":731814,"derived_artifact_credit":4179,"direct_net":-404824,"estimated_tokens_saved":176370,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":24869,"response_debit":1133622,"source_credit_count":108,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":17674},"wave_id":"24vcs windows-upgrade-scanner-preview"} -->
<!-- wave:context-efficiency end -->

## Estimated Exploration Avoided

<!-- wave:exploration-avoided begin -->

This is a bounded estimate from exact-match memory advisories. It is not added to measured Context Efficiency.

| Advisory surfaces | Citations | Records credited | Estimated tokens avoided |
| ---: | ---: | ---: | ---: |
| 3 | 0 | 3 | 3,279,581 |

estimated: a surfaced (or cited) advisory does not prove a re-exploration was avoided; this is grounded in the measured cost of the original exploration, scaled by a bounded exact-match attribution, and is NEVER summed into the measured Context Efficiency token total.

<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":3,"estimated_exploration_avoided":3279581,"surfaced_events":3} -->
<!-- wave:exploration-avoided end -->
