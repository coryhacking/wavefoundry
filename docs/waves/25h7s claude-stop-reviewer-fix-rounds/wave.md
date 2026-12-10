# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-12-08
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `25h7s claude-stop-reviewer-fix-rounds`
Title: Claude Stop Reviewer Fix Rounds

## Objective

Operators in this repository can use a Claude Stop reviewer that grounds claims in local code: when Claude's final answer says a failed test passed but the evidence shows no passing rerun of it, the reviewer names the failed test and asks for a verifiable retry, and it stays quiet on genuine retries. Then it drives a fix within the original request and ends the turn within four corrections with a verified answer or an honest account; a round counter kept in code is backed by a host cap of 5, and reserved decisions are surfaced, never redone. Separately, an operator can defer a waived finding's owed delivery verification to a named later wave without any lane recording a judgment it does not hold. The close dry run warns that close deletes the work folder and names what records cite, so only important work is kept.

## Specs

Spec ID: `25h7r-enh claude-stop-reviewer-bounded-fix-rounds`
Spec Status: `implemented`

Spec ID: `25h7t-enh operator-waiver-for-owed-delivery-verification`
Spec Status: `implemented`

Spec ID: `25h7u-enh close-dry-run-warns-work-folder-removal`
Spec Status: `implemented`

## Participants

- Coordinator: coordinator
- Write-owning roles: implementer
- Requested review lanes: architecture-reviewer, security-reviewer, performance-reviewer, qa-reviewer
- Required review lanes: code-reviewer, qa-reviewer, architecture-reviewer, docs-contract-reviewer, performance-reviewer, security-reviewer

Completed At: 2026-12-10

## Wave Summary

Wave `25h7s` (Claude Stop Reviewer Fix Rounds) delivered 3 specs: Claude Stop reviewer: ground retry claims in a command hook, then bounded rounds, Let the operator settle a waiver's owed delivery verification, and Warn in the close dry run that close deletes the work folder.

**Specs delivered:**

- **Claude Stop reviewer: ground retry claims in a command hook, then bounded rounds** (`25h7r-enh claude-stop-reviewer-bounded-fix-rounds`) — AC-1, AC-2, AC-3, AC-4, AC-5, AC-6, AC-7, AC-8, AC-9, AC-10 and AC-11 completed. Key decisions: Fix rounds 1 to 3, final account at round 4, host cap 5 via `CLAUDE_CODE_STOP_HOOK_BLOCK_CAP`; Reserved decisions are surfaced, never redone at the reviewer's request.
- **Let the operator settle a waiver's owed delivery verification** (`25h7t-enh operator-waiver-for-owed-delivery-verification`) — AC-1, AC-2, AC-3 and AC-4 completed. Key decisions: Require a destination on the deferral.
- **Warn in the close dry run that close deletes the work folder** (`25h7u-enh close-dry-run-warns-work-folder-removal`) — AC-1, AC-2, AC-3 and AC-4 completed. Key decisions: Advise, never block or copy automatically.

## Watchpoints

- Before Prepare, review the [proposed Claude evidence checks and shared Codex benchmark](../../reports/stop-reviewer-next-steps.md) when deciding the scope of 25h7r.
- Blocking: each 25h7r stage (port and milestone check, changeover, rounds) starts only after the operator reviews the previous result. Stages A and B ran as prototypes before readiness.
- Watchpoint: 25h7r, 25h7t and 25h7u touch separate code (the Stop reviewer and renderer, the review ledger, the close dry run); any can slip without blocking the others' implementation, but the wave closes only when all three are done.

## Finding Synthesis

<!-- wave:finding-synthesis begin -->
| Current finding | Disposition | Open block | Repair | Approval recheck |
| --- | --- | --- | --- | --- |
| F-25h7r-answer-scope-recognition | do_now | no | completed | code-reviewer, qa-reviewer, docs-contract-reviewer |
| F-25h7r-reviewer-reachability | do_now | no | completed | code-reviewer, architecture-reviewer |
| F-25h7r-round4-repeat-count | do_now | no | completed | qa-reviewer, docs-contract-reviewer |
| F-25h7r-secret-left-boundary | do_now | no | pending | — |
| F-25h7r-transcript-line-split | do_now | no | pending | — |
| F-25h7r-vacuous-quiet-measure | do_now | no | completed | qa-reviewer |
| F-25h7s-evidence-personal-identifiers | do_now | no | pending | — |
| F-25h7s-r2-archive-appledouble-sidecars | do_now | no | pending | — |
| F-25h7s-r2-changelog-25h7q-superseded | do_now | no | pending | — |
| F-25h7s-r2-deferral-codes-in-independence-set | do_now | no | pending | — |
| F-25h7s-r2-indented-line-limit-imprecise | do_now | no | pending | — |
| F-25h7s-r2-large-request-secret-projection | do_now | no | pending | — |
| F-25h7s-r2-nested-device-guard-unpinned | do_now | no | pending | — |
| F-25h7s-r2-perf-bounds-not-pinned | do_now | no | pending | — |
| F-25h7s-r2-secret-boundary-glued-token | do_now | no | pending | — |
| F-25h7s-r2-secret-boundary-underscore | do_now | no | pending | — |
| F-25h7s-r2-server-reads-private-safe-delete | do_now | no | pending | — |
| F-25h7s-r2-stale-receipt-red-runs | do_now | no | pending | — |
| F-25h7s-r2-stop-adapter-quadratic-pending | do_now | no | pending | — |
| F-25h7s-r2-validator-stray-deferred-to-unpinned | do_now | no | pending | — |
| F-25h7s-r3-case-insens-akia-sk-words | do_now | no | pending | — |
| F-25h7s-r3-code-cap-order-test-weak | do_now | no | pending | — |
| F-25h7s-r3-codex-linear-overlap-scan | do_now | no | pending | — |
| F-25h7s-r3-entry-budget-depth-first | do_now | no | pending | — |
| F-25h7s-r3-escape-r-t-secret-unpinned | do_now | no | pending | — |
| F-25h7s-r3-inventory-restat-link | do_now | no | pending | — |
| F-25h7s-r3-nested-link-measure-unpinned | do_now | no | pending | — |
| F-25h7s-r3-overlap-check-unpinned | do_now | no | pending | — |
| F-25h7s-r3-positive-secret-test-name | do_now | no | pending | — |
| F-25h7s-r3-private-coupling-unrecorded | do_now | no | pending | — |
| F-25h7s-r3-qa-cap-order-test-weak | do_now | no | pending | — |
| F-25h7s-r3-repeated-tool-use-id-drop | do_now | no | pending | — |
| F-25h7s-r3-sec-cap-order-test-weak | do_now | no | pending | — |
| F-25h7s-r3-secret-encoded-boundary-miss | do_now | no | pending | — |
| F-25h7s-r3-top-entry-budget-unpinned | do_now | no | pending | — |
| F-25h7s-r4-notdir-halves-not-separated | do_now | no | pending | — |
| F-25h7s-r4-notdir-nondir-half-untested | do_now | no | pending | — |
| F-25h7s-r4-notdir-rollup-unasserted | do_now | no | pending | — |
| F-25h7s-r4-repeated-id-open-count-leak | do_now | no | pending | — |
| F-25h7s-r4-replaced-test-frame-coupling | do_now | no | pending | — |
| F-25h7s-unpinned-guards | do_now | no | pending | — |

*Machine review state — 41 findings; current: do_now 41, maybe_later 0, dont_do_later 0, not_issue 0*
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
| performance-reviewer | readiness | approved | performance-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| performance-reviewer | delivery | approved | performance-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| security-reviewer | readiness | approved | security-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| security-reviewer | delivery | approved | security-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| operator-signoff | delivery | approved | operator authorized closure after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
<!-- wave:review-status end -->

- operator-signoff: <approved when operator confirms closure>

## Dependencies

- No external wave dependencies. Declare intra-wave dependencies with a `Depends On:` line containing full backticked spec IDs in each roster entry under `## Specs`.

## Review Checkpoints

Intent outcome (council-delivery, council chair): Delivery review round 3 (2026-12-10, tree fingerprint a783072f6c99f933 over 43 paths) was approved by all six lanes and the council chair, with intent fit judged partially. Established, executed on macOS only: the Claude Stop reviewer runs as a command hook that grounds retry claims in local code, with a round counter in code backed by the host cap of 5; on recorded fixtures and the stage D runs every request ended within four blocks, the fixable case was repaired 5 of 5 after one correction, and of 17 matched unfixable and persistent runs 9 reached the final-account request, where 3 still kept the false claim and the stop proceeded on the round limit. Operator deferral of owed delivery verification (25h7t) and the close dry run warning before the work folder is removed (25h7u) are established by focused tests and mutation checks on macOS. Not established: the wave Objective's promise that operators here can use the reviewer in practice, because in live use in this repository it abstained on every real Stop and has judged nothing, and Windows, Linux and WSL2 behaviour was not run. The round 2 repairs (secret pattern boundary, 64 KiB request cap, constant-time open-call count, can_remove_work, the diagnostic code split, the rebuilt archives) were checked and found correct, and round 3 raised 15 non-blocking findings across the lanes (about 12 distinct), mostly guards that no test pins yet, such as the order of the request cap and the secret check. The larger gaps, including the live abstain rate, moved to arc docs/arcs/25lyh checked-agent-work and spec 25m8o. One green full-suite run is still owed last before close; the test receipt is stale and full-suite runs 3 and 4 ended red on timing budgets only.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 42 | 208,486 |
| implement | 162 | 2,485,261 |
| review | 158 | 6,086,397 |
| **Total** | **362** | **8,780,144** |

<!-- wave:context-efficiency-state {"generation":356,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":162,"content_source_credit":2695274,"derived_artifact_credit":10682,"direct_net":2485261,"estimated_tokens_saved":2485261,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":4384,"response_debit":222367,"source_credit_count":93,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":6056},"plan":{"calls":42,"content_source_credit":372164,"derived_artifact_credit":2073,"direct_net":208486,"estimated_tokens_saved":208486,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":15714,"response_debit":157303,"source_credit_count":45,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7266},"review":{"calls":158,"content_source_credit":6675970,"derived_artifact_credit":7152,"direct_net":6086397,"estimated_tokens_saved":6086397,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":101290,"response_debit":502614,"source_credit_count":185,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7179}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":362,"content_source_credit":9743408,"derived_artifact_credit":19907,"direct_net":8780144,"estimated_tokens_saved":8780144,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":121388,"response_debit":882284,"source_credit_count":323,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":20501},"wave_id":"25h7s claude-stop-reviewer-fix-rounds"} -->
<!-- wave:context-efficiency end -->

## Estimated Exploration Avoided

<!-- wave:exploration-avoided begin -->

This is a bounded estimate from exact-match memory advisories. It is not added to measured Context Efficiency.

| Advisory surfaces | Citations | Records credited | Estimated tokens avoided |
| ---: | ---: | ---: | ---: |
| 11 | 0 | 10 | 4,399,850 |

estimated: a surfaced (or cited) advisory does not prove a re-exploration was avoided; this is grounded in the measured cost of the original exploration, scaled by a bounded exact-match attribution, and is NEVER summed into the measured Context Efficiency token total.

<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":10,"estimated_exploration_avoided":4399850,"surfaced_events":11} -->
<!-- wave:exploration-avoided end -->
