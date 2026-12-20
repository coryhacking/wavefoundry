# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-12-19
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `26ii2 sandbox-aware-setup-and-recovery`
Title: Sandbox-aware setup and recovery

## Objective

Operators can reuse verified models on a restricted machine and recover from missing runtime or model access on a fresh laptop. Setup preserves validation and permission boundaries.

## Specs

Spec ID: `26ii3-enh reconcile-setup-after-pull`
Spec Status: `implemented`

Spec ID: `26il8-enh reuse-verified-read-only-models`
Spec Status: `implemented`

Spec ID: `26il9-enh diagnose-setup-access-failures`
Spec Status: `implemented`

Spec ID: `26ila-enh guide-sandbox-setup-recovery`
Spec Status: `implemented`

## Participants

- Coordinator: Coordinator
- Write-owning roles: Implementer
- Requested review lanes: architecture-reviewer, security-reviewer, qa-reviewer, docs-contract-reviewer
- Required review lanes: code-reviewer, qa-reviewer, architecture-reviewer, docs-contract-reviewer, security-reviewer

Completed At: 2026-12-19

## Wave Summary

Wave `26ii2 sandbox-aware-setup-and-recovery` (Sandbox-aware setup and recovery) delivered 4 specs: Reconcile setup after a pull, Reuse verified models in a read-only cache, Diagnose setup access failures, and Guide setup recovery in agent sessions.

Intent outcome: Achieved for all 11 required criteria. A guarded local model warm completed with metadata hidden and no denied writes or connections. Tests cover missing resources, restricted access, corrupt payloads and exact retries. Native Windows execution and a live agent permission prompt remain unverified.

2026-12-19: Delivery review. Code, QA, architecture, security and docs-contract reviewers approved the repairs. The reality checker and council chair agreed. Docs-contract held the rotating seat. The standard primer expanded to a full review after a healthy cache moved during repair. The reviewers reproduced overlapping publication, stale verification, newer identity loss and linked path redirection. Three repair rounds resolved ten findings. All five specialists and the chair checked the same final implementation. QA found no deferrals. No disagreement remains. The operator authorized closure and release 1.63.1 after verification.

2026-12-19: Writer coordination covers Wavefoundry bundle publication, attestation and quarantine. Verified reads need no writable lock. The guarded local test and targeted regressions establish those behaviors without reproducing the operator’s exact agent session. External programs can still modify a cache after verification.

2026-12-19: Final verification. The first full run found four regressions. After repair the suite passed 14,368 tests including 37 skips. Additional review led to new regression tests. The final run of `python3 .wavefoundry/framework/scripts/run_tests.py` passed with 14,374 tests across 279 files, including 37 skips. Run `cf621dfa630f411589338761cd1e1dea` covered the reviewed code. All ten findings have independent reverification. The wave folder contains only the record, four specs and typed evidence. Temporary logs, probes and the isolated framework copy can be discarded at close.

**Specs delivered:**

- **Reconcile setup after a pull** (`26ii3-enh reconcile-setup-after-pull`) — AC-1, AC-2 and AC-3 completed. Key decisions: Treat a changed, present framework version alone as advisory only when the saved and current setup sources agree and the remaining observed inputs agree. Keep live readiness checks authoritative.
- **Reuse verified models in a read-only cache** (`26il8-enh reuse-verified-read-only-models`) — AC-1, AC-2 and AC-3 completed. Key decisions: Use release manifest bytes and normalized on-disk revisions to prove exact matches even without marker files. Do not require marker publication on verified warm setup. Honor explicit archive validation, conflicting identities and newer managed versions.
- **Diagnose setup access failures** (`26il9-enh diagnose-setup-access-failures`) — AC-1, AC-2 and AC-3 completed. Key decisions: Distinguish permission and read-only filesystem errors at dependency lock or provisioning, model staging and warm boundaries from network unavailability, invalid archives, TLS errors and contention. Use operation and path when known. Do not infer sandboxing solely from the host.
- **Guide setup recovery in agent sessions** (`26ila-enh guide-sandbox-setup-recovery`) — AC-1 and AC-2 completed. Key decisions: Explain that the repository may already be initialized on an unprovisioned machine. Prefer reuse, then normal setup. Give cause-specific advice for writes, connectivity and offline assets.

## Watchpoints

- Watchpoint — Keep recovery ownership and persistent storage intact. Exercise warm and cold paths independently.

## Finding Synthesis

<!-- wave:finding-synthesis begin -->
| Current finding | Disposition | Open block | Repair | Approval recheck |
| --- | --- | --- | --- | --- |
| attest-identity | do_now | no | completed | code-reviewer, qa-reviewer, architecture-reviewer, docs-contract-reviewer, security-reviewer |
| bundle-env-retry | do_now | no | completed | qa-reviewer, architecture-reviewer, docs-contract-reviewer, security-reviewer, code-reviewer |
| cache-publication-race | do_now | no | completed | code-reviewer, qa-reviewer, architecture-reviewer, docs-contract-reviewer, security-reviewer |
| combined-cache-change | do_now | no | completed | security-reviewer |
| combined-guide | do_now | no | completed | docs-contract-reviewer |
| linked-retry | do_now | no | completed | code-reviewer, qa-reviewer, architecture-reviewer, docs-contract-reviewer, security-reviewer |
| model-cache-alias | do_now | no | completed | code-reviewer, architecture-reviewer, qa-reviewer, security-reviewer, docs-contract-reviewer |
| recovery-consistency | do_now | no | completed | code-reviewer, qa-reviewer, architecture-reviewer, docs-contract-reviewer, security-reviewer |
| retry-cache-overrides | do_now | no | completed | code-reviewer, qa-reviewer, architecture-reviewer, docs-contract-reviewer, security-reviewer |
| standalone-stale-reuse | do_now | no | completed | code-reviewer, qa-reviewer, architecture-reviewer, docs-contract-reviewer, security-reviewer |

*Machine review state — 10 findings; current: do_now 10, maybe_later 0, dont_do_later 0, not_issue 0*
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
| council-delivery | delivery | approved | council-chair approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
<!-- wave:review-status end -->

- operator-signoff: <approved when operator confirms closure>

## Dependencies

- No external wave dependencies. Declare intra-wave dependencies with a `Depends On:` line containing full backticked spec IDs in each roster entry under `## Specs`.

## Review Checkpoints

2026-12-19: Plan review resolved the setup scope. A healthy version-only change stays advisory. Source drift together with a version change, missing dependencies and pending recovery still require attention. The standard readiness primer and five specialist reviews required corrupt ZIP controls and preservation of original retry options. The reality checker and chair concurred. No operator question remained.

### Current delivery assessment

2026-12-19: Intent outcome: Achieved for all 11 required criteria. A guarded local model warm completed with metadata hidden and no denied writes or connections. Tests cover missing resources, restricted access, corrupt payloads and exact retries. Native Windows execution and a live agent permission prompt remain unverified.

2026-12-19: Delivery review. Code, QA, architecture, security and docs-contract reviewers approved the repairs. The reality checker and council chair agreed. Docs-contract held the rotating seat. The standard primer expanded to a full review after a healthy cache moved during repair. The reviewers reproduced overlapping publication, stale verification, newer identity loss and linked path redirection. Three repair rounds resolved ten findings. All five specialists and the chair checked the same final implementation. QA found no deferrals. No disagreement remains. The operator authorized closure and release 1.63.1 after verification.

2026-12-19: Writer coordination covers Wavefoundry bundle publication, attestation and quarantine. Verified reads need no writable lock. The guarded local test and targeted regressions establish those behaviors without reproducing the operator’s exact agent session. External programs can still modify a cache after verification.

2026-12-19: Final verification. The first full run found four regressions. After repair the suite passed 14,368 tests including 37 skips. Additional review led to new regression tests. The final run of `python3 .wavefoundry/framework/scripts/run_tests.py` passed with 14,374 tests across 279 files, including 37 skips. Run `cf621dfa630f411589338761cd1e1dea` covered the reviewed code. All ten findings have independent reverification. The wave folder contains only the record, four specs and typed evidence. Temporary logs, probes and the isolated framework copy can be discarded at close.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 224 | 423,237 |
| implement | 241 | 4,522,751 |
| review | 468 | 370,915 |
| **Total** | **933** | **5,316,903** |

<!-- wave:context-efficiency-state {"generation":769,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":241,"content_source_credit":5584534,"derived_artifact_credit":0,"direct_net":4522751,"estimated_tokens_saved":4522751,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":8065,"response_debit":1058573,"source_credit_count":154,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":4855},"plan":{"calls":224,"content_source_credit":1339755,"derived_artifact_credit":7152,"direct_net":423237,"estimated_tokens_saved":423237,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":12632,"response_debit":918304,"source_credit_count":48,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7266},"review":{"calls":468,"content_source_credit":1810541,"derived_artifact_credit":1922,"direct_net":370915,"estimated_tokens_saved":370915,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":53379,"response_debit":1395568,"source_credit_count":118,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7399}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":933,"content_source_credit":8734830,"derived_artifact_credit":9074,"direct_net":5316903,"estimated_tokens_saved":5316903,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":74076,"response_debit":3372445,"source_credit_count":320,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":19520},"wave_id":"26ii2 sandbox-aware-setup-and-recovery"} -->
<!-- wave:context-efficiency end -->

## Estimated Exploration Avoided

<!-- wave:exploration-avoided begin -->

This is a bounded estimate from exact-match memory advisories. It is not added to measured Context Efficiency.

| Advisory surfaces | Citations | Records credited | Estimated tokens avoided |
| ---: | ---: | ---: | ---: |
| 46 | 0 | 19 | 15,268,066 |

estimated: a surfaced (or cited) advisory does not prove a re-exploration was avoided; this is grounded in the measured cost of the original exploration, scaled by a bounded exact-match attribution, and is NEVER summed into the measured Context Efficiency token total.

<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":19,"estimated_exploration_avoided":15268066,"surfaced_events":46} -->
<!-- wave:exploration-avoided end -->
