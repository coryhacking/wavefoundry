# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-12-23
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `26sw6 upgrade-and-installation-reliability`
Title: Upgrade And Installation Reliability

## Objective

Upgrade a project to the selected release's standards while preserving its local commands and minimizing operator work. Give projects blocked by their installed runner a tested first upgrade without table edits. Keep normal upgrades simple, respect host protections and give one reliable next action after interruption. Fresh guidance should reconcile cleanly and valid links should work with spaces.

## Specs

Spec ID: `26sw1-bug preserve-investigate-shortcut-tables`
Spec Status: `implemented`

Spec ID: `26sw2-bug align-upgrade-preview-and-render-recovery`
Spec Status: `implemented`
Depends On: `26sw1-bug preserve-investigate-shortcut-tables`

Spec ID: `26sw3-bug keep-install-guidance-reconciliation-clean`
Spec Status: `implemented`

Spec ID: `26sw4-bug validate-bracketed-markdown-destinations`
Spec Status: `implemented`

## Participants

- Coordinator: Wave Coordinator
- Write-owning roles: Engineering, QA and technical writer
- Requested review lanes: code-reviewer, qa-reviewer, architecture-reviewer, docs-contract-reviewer, release-reviewer, performance-reviewer, security-reviewer
- Required review lanes: code-reviewer, qa-reviewer, architecture-reviewer, docs-contract-reviewer, release-reviewer, performance-reviewer, security-reviewer

Completed At: 2026-12-23

## Wave Summary

Wave `26sw6 upgrade-and-installation-reliability` (Upgrade And Installation Reliability) delivered 4 specs: Preserve customized Investigate shortcut tables, Align upgrade preview and recovery after rendering fails, Keep install guidance consistent with reconciliation, and Validate angle-bracket Markdown link destinations.

Intent outcome: Achieved for all 12 required criteria on the tested macOS targets. The verified incoming ZIP preserved a customized four-column table on 1.66.3. The next upgrade took the ordinary path. Both interrupted applies recovered after confirmation. Candidate a1ec0998 passed final audit with two fixture status warnings and no pending upgrade. Confirmation remains required for retained retries.

- Docs-contract review passed. The reviewer verified the managed-row behavior, recovery instructions, host safeguards and link examples. The final rehearsal used local builds. Native Windows execution remains unverified.
- Retrospective. The installed runner can refuse an upgrade before the incoming package opens. Test the first upgrade with a real tagged installation, then exercise the next ordinary upgrade. The upgrade instructions and the retained-runner regression cases preserve this lesson. Memory preview proposed no new records.
- Keep [the rehearsal evidence](evidence/upgrade-rehearsal.json) with the specs, wave record and ledger. It ties both sets of disposable candidate archives to their checksums, scenarios and final audit results. The progress logs and regression tests explain the controls.

**Specs delivered:**

- **Preserve customized Investigate shortcut tables** (`26sw1-bug preserve-investigate-shortcut-tables`) — AC-1 and AC-2 completed. Key decisions: Use header meaning and preserve unknown fields.
- **Align upgrade preview and recovery after rendering fails** (`26sw2-bug align-upgrade-preview-and-render-recovery`) — AC-1, AC-2, AC-3, AC-4, AC-5 and AC-6 completed. Key decisions: Keep existing stops and reuse the executable ZIP for the first blocked upgrade.
- **Keep install guidance consistent with reconciliation** (`26sw3-bug keep-install-guidance-reconciliation-clean`) — AC-1 and AC-2 completed. Key decisions: Fix the text at its source and test the rendered consumer.
- **Validate angle-bracket Markdown link destinations** (`26sw4-bug validate-bracketed-markdown-destinations`) — AC-1 and AC-2 completed. Key decisions: Normalize the paired destination before link checks.

## Watchpoints

- Watchpoint — Keep ambiguous edits fail-closed. Retain host confirmation. Verify the first upgrade through the built package. Serialize shared seed 040, seed 160, rendering and contract edits.

## Finding Synthesis

<!-- wave:finding-synthesis begin -->
| Current finding | Disposition | Open block | Repair | Approval recheck |
| --- | --- | --- | --- | --- |
| 26sw6-fixture-01 | do_now | no | completed | architecture-reviewer, code-reviewer, qa-reviewer, release-reviewer |
| 26sw6-link-01 | do_now | no | completed | code-reviewer, docs-contract-reviewer, qa-reviewer |
| 26sw6-rt-01 | do_now | no | completed | code-reviewer, qa-reviewer, architecture-reviewer, docs-contract-reviewer, release-reviewer, security-reviewer |
| 26sw6-rt-02 | do_now | no | completed | code-reviewer, qa-reviewer, architecture-reviewer, docs-contract-reviewer, release-reviewer, security-reviewer |

*Machine review state — 4 findings; current: do_now 4, maybe_later 0, dont_do_later 0, not_issue 0*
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
| architecture-reviewer | readiness | approved | architecture-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| architecture-reviewer | delivery | approved | architecture-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| docs-contract-reviewer | readiness | approved | docs-contract-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| docs-contract-reviewer | delivery | approved | docs-contract-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| release-reviewer | readiness | approved | release-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| release-reviewer | delivery | approved | release-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| performance-reviewer | readiness | approved | performance-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| performance-reviewer | delivery | approved | performance-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| security-reviewer | readiness | approved | security-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| security-reviewer | delivery | approved | security-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| operator-signoff | delivery | approved | operator authorized closure after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
<!-- wave:review-status end -->

- operator-signoff: approved on 2026-12-23 for closure and release 1.67.0.

## Dependencies

- No external dependencies. Integrate the catalog before end-to-end recovery. Guidance and lint fixtures can proceed independently.

## Review Checkpoints

### Current delivery assessment

2026-12-23: Intent outcome: Achieved for all 12 required criteria on the tested macOS targets. The verified incoming ZIP preserved a customized four-column table on 1.66.3. The next upgrade took the ordinary path. Both interrupted applies recovered after confirmation. Candidate a1ec0998 passed final audit with two fixture status warnings and no pending upgrade. Confirmation remains required for retained retries.

- Docs-contract review passed. The reviewer verified the managed-row behavior, recovery instructions, host safeguards and link examples. The final rehearsal used local builds. Native Windows execution remains unverified.
- Retrospective. The installed runner can refuse an upgrade before the incoming package opens. Test the first upgrade with a real tagged installation, then exercise the next ordinary upgrade. The upgrade instructions and the retained-runner regression cases preserve this lesson. Memory preview proposed no new records.
- Keep [the rehearsal evidence](evidence/upgrade-rehearsal.json) with the specs, wave record and ledger. It ties both sets of disposable candidate archives to their checksums, scenarios and final audit results. The progress logs and regression tests explain the controls.

### Honest assessments

2026-12-23: Implementation. The original private observation did not survive the session handoff. Progress logs record the eight-case rehearsal, corrections to cleanup guidance and final three-case rehearsal. PowerShell quoting was tested without a native Windows host.

2026-12-23: Review. The red team found missing and replaced runners. Code review found that a quoted title could hide a broken link. The shared check now compares the installed runner with the verified archive before offering it. Lint consumes a complete title. Reviewers then found an obsolete empty-runner fixture. Matching the installed and packaged runner fixed the positive control. All 66 combined checks and 10 guidance checks passed. Independent retests caught the old defects. Seven specialist lanes and all five council seats approved. The final default run passed with 14,617 tests across 283 files and 44 skips. The receipt matches framework inputs `91c95d5a`. Operator signoff was pending at review.

2026-12-23: Close. The operator approved closure and publication of 1.67.0. The close preview verified the current default receipt. All 12 required criteria have evidence. No deferrals or unresolved delivery findings remain. Release qualification runs separately.

### Amended plan

2026-12-23: The independent review supersedes the first readiness assessment under `review-policy-8d4e9bf7015987ce5752`. It missed the installed runner's refusal before pack lookup. We withdrew the proposed stop exemption and scoped the zero-extra-work goal to ordinary upgrades. The writer must preserve containment refusals before interpreting an error code. The earlier review remains in the ledger. The first red-team pass found contradictory instructions from the executable ZIP. We added 26sw2 AC-6 to test the wrapper after temporary cleanup and execute its recovery instructions. The amended scope received a fresh full-depth council review.

### Readiness after amendment

2026-12-23: Prepare wave — council approved unanimously (5/5, maximum severity none). All seven specialist lanes approved. The product-owner reviewer acknowledged the updated scope. QA predicted the result of an interrupted ZIP upgrade before seeing the primer. Independent reviewers checked the four specs against `53c57d73` and receipt `review-policy-c3409e794ea894e0d1e7`. Full-depth red-team review found no remaining plan blocker after AC-6. The chair assessed the five reports anonymously in random order before reconciling identities.

The objective and 26sw1 through 26sw4 each received `intent_fit: establishes`. The release instructions reach affected projects before the new prompt is installed. A separate recovery release would add an unnecessary intermediate upgrade. Preserve the independently published checksum across approval and have the agent verify the selected ZIP before each launch. Never derive the approved value from the file being checked.

Baseline controls covered both installed preflight outcomes, containment and permission errors, ZIP confirmation and misleading preview responses. A 1.66.3 ZIP preview on a disposable 1.64.3 project reported primary completion for the stock table. On the four-column fixture its recovery referenced a removed runner and temporary ZIP. Compare nested diagnostics with the durable continuation. A correct exit code alone cannot establish recovery.

Delivery still needs the candidate ZIP rehearsal from 1.66.3, interrupted recovery and ordinary follow-on upgrade. Keep the earlier archive substitution and malformed adjacent-link controls. Record any operator work beyond the ordinary path. No delivery or release approval is implied.

### History

2026-12-23: The coordinator selected full primer depth for cross-component changes. Independent reviewers will inspect the same planning snapshot with read-only access. QA predicts before receiving the primer. Engineering owns implementation only after separate activation. Delivery requires evidence for each required criterion and the normal review and close gates.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 1,146 | 0 |
| implement | 717 | 7,506,581 |
| review | 122 | 1,097,282 |
| **Total** | **1,985** | **8,603,863** |

<!-- wave:context-efficiency-state {"generation":991,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":717,"content_source_credit":10266420,"derived_artifact_credit":0,"direct_net":7506581,"estimated_tokens_saved":7506581,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":23891,"response_debit":2743131,"source_credit_count":300,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7183},"plan":{"calls":1146,"content_source_credit":8620628,"derived_artifact_credit":13033,"direct_net":-1966757,"estimated_tokens_saved":0,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":90023,"response_debit":10620339,"source_credit_count":359,"source_credit_drop_count":0,"structural_source_credit":91528,"workflow_prompt_credit":18416},"review":{"calls":122,"content_source_credit":2216697,"derived_artifact_credit":0,"direct_net":1097282,"estimated_tokens_saved":1097282,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":3648,"response_debit":1123166,"source_credit_count":80,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7399}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":1985,"content_source_credit":21103745,"derived_artifact_credit":13033,"direct_net":6637106,"estimated_tokens_saved":8603863,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":117562,"response_debit":14486636,"source_credit_count":739,"source_credit_drop_count":0,"structural_source_credit":91528,"workflow_prompt_credit":32998},"wave_id":"26sw6 upgrade-and-installation-reliability"} -->
<!-- wave:context-efficiency end -->

## Estimated Exploration Avoided

<!-- wave:exploration-avoided begin -->

This is a bounded estimate from exact-match memory advisories. It is not added to measured Context Efficiency.

| Advisory surfaces | Citations | Records credited | Estimated tokens avoided |
| ---: | ---: | ---: | ---: |
| 47 | 0 | 30 | 18,637,657 |

estimated: a surfaced (or cited) advisory does not prove a re-exploration was avoided; this is grounded in the measured cost of the original exploration, scaled by a bounded exact-match attribution, and is NEVER summed into the measured Context Efficiency token total.

<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":30,"estimated_exploration_avoided":18637657,"surfaced_events":47} -->
<!-- wave:exploration-avoided end -->
