# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-12-21
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `26mji windows-role-permissions`
Title: Windows Role Permissions

## Objective

Windows projects can migrate edited roles with inherited access and retain the original on unsafe retries.

## Specs

Spec ID: `26mjh-bug windows-inherited-role-acl`
Spec Status: `implemented`

## Participants

- Coordinator: wave-coordinator
- Write-owning roles: implementer
- Requested review lanes: code-reviewer, qa-reviewer, security-reviewer, release-reviewer
- Required review lanes: code-reviewer, qa-reviewer, release-reviewer, security-reviewer

Completed At: 2026-12-21

## Wave Summary

Wave `26mji windows-role-permissions` (Windows Role Permissions) delivered one spec: Preserve inherited Windows permissions during Investigator migration.

Intent outcome: Achieved for the tested role migration. GitHub Actions run 50841344193 showed the 1.64.0 failure and ten passing candidate checks on each of Windows Server 2022 and 2025. The fix preserves edited instructions and inherited access on NTFS and stops conflicting retries before source removal. The native tests covered the migration and renderer, without a full Windows desktop installation. No criteria were deferred.

**Specs delivered:**

- **Preserve inherited Windows permissions during Investigator migration** (`26mjh-bug windows-inherited-role-acl`) — AC-1, AC-2, AC-3 and AC-4 completed. Key decisions: Use GetNamedSecurityInfoW and retain the strict validator.

## Watchpoints

- The installed 1.64.0 runner can block migration before it opens a new ZIP. The release notes explain how to use the incoming package when no upgrade is pending.

## Finding Synthesis

<!-- wave:finding-synthesis begin -->
| Current finding | Disposition | Open block | Repair | Approval recheck |
| --- | --- | --- | --- | --- |
| permission-guard-coverage | do_now | no | completed | code-reviewer, qa-reviewer, security-reviewer |

*Machine review state — 1 findings; current: do_now 1, maybe_later 0, dont_do_later 0, not_issue 0*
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
<!-- wave:review-status end -->

- operator-signoff: <approved when operator confirms closure>

## Dependencies

- No external wave dependencies. Declare intra-wave dependencies with a `Depends On:` line containing full backticked spec IDs in each roster entry under `## Specs`.

## Review Checkpoints

- The readiness council requested complete validation of owner and group references and inheritance flags. QA predicted a distinct owner rejection. The first native comparison had stopped earlier on file identity, so delivery verified both checks independently.
- [Windows comparison](https://github.com/coryhacking/wavefoundry/actions/runs/50841344193) reproduced the 1.64.0 refusal and passed ten candidate checks on each NTFS runner. PowerShell supplied the independent permissions reference. The local default suite reported 14,404 tests with 44 skips across 279 files.
- Review found missing tests for individual descriptor guards. The revised tests rejected all eight in-memory mutations. Keep the native fixtures for future Windows changes.
- Docs-contract review: not applicable. No behavior contract changed. The migration restores the existing preservation guarantee.
- Memory review found no separate candidate. The native tests and comments capture the Windows reader and timestamp differences.

### Current delivery assessment

Intent outcome: Achieved for the tested role migration. GitHub Actions run 50841344193 showed the 1.64.0 failure and ten passing candidate checks on each of Windows Server 2022 and 2025. The fix preserves edited instructions and inherited access on NTFS and stops conflicting retries before source removal. The native tests covered the migration and renderer, without a full Windows desktop installation. No criteria were deferred.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 26 | 0 |
| implement | 188 | 0 |
| review | 234 | 0 |
| **Total** | **448** | **0** |

<!-- wave:context-efficiency-state {"generation":280,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":188,"content_source_credit":669347,"derived_artifact_credit":0,"direct_net":-354356,"estimated_tokens_saved":0,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":4843,"response_debit":1023439,"source_credit_count":43,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":4579},"plan":{"calls":26,"content_source_credit":32859,"derived_artifact_credit":2145,"direct_net":-4139,"estimated_tokens_saved":0,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":4835,"response_debit":41656,"source_credit_count":14,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7348},"review":{"calls":234,"content_source_credit":1257210,"derived_artifact_credit":913,"direct_net":-114889,"estimated_tokens_saved":0,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":14298,"response_debit":1366113,"source_credit_count":94,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7399}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":448,"content_source_credit":1959416,"derived_artifact_credit":3058,"direct_net":-473384,"estimated_tokens_saved":0,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":23976,"response_debit":2431208,"source_credit_count":151,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":19326},"wave_id":"26mji windows-role-permissions"} -->
<!-- wave:context-efficiency end -->

## Estimated Exploration Avoided

<!-- wave:exploration-avoided begin -->

This is a bounded estimate from exact-match memory advisories. It is not added to measured Context Efficiency.

| Advisory surfaces | Citations | Records credited | Estimated tokens avoided |
| ---: | ---: | ---: | ---: |
| 13 | 0 | 8 | 12,414,599 |

estimated: a surfaced (or cited) advisory does not prove a re-exploration was avoided; this is grounded in the measured cost of the original exploration, scaled by a bounded exact-match attribution, and is NEVER summed into the measured Context Efficiency token total.

<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":8,"estimated_exploration_avoided":12414599,"surfaced_events":13} -->
<!-- wave:exploration-avoided end -->
