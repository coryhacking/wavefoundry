# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-12-19
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `26j02 native-windows-work-folder-cleanup`
Title: Native Windows work-folder cleanup

## Objective

Windows operators can safely remove owned work after close while keeping unrelated files intact.

## Specs

Spec ID: `25lsf-enh native-windows-work-folder-removal`
Spec Status: `implemented`

## Participants

- Coordinator: Coordinator
- Write-owning roles: Implementer
- Requested review lanes: security-reviewer, architecture-reviewer, qa-reviewer, docs-contract-reviewer
- Required review lanes: code-reviewer, qa-reviewer, architecture-reviewer, docs-contract-reviewer, security-reviewer

Completed At: 2026-12-19

## Wave Summary

Wave `26j02` (Native Windows work-folder cleanup) delivered one spec: Remove a closed wave's work folder on native Windows.

Intent outcome: Achieved after repair on Windows Server 2025. Run 50566714122 confirms the corrected state checks for each explicit removal. The native lifecycle tests warned before close, removed owned work, refused stale tokens, protected external targets and reported sharing failures. macOS and Linux retained descriptor cleanup. Windows client editions and WSL were not run.

**Specs delivered:**

- **Remove a closed wave's work folder on native Windows** (`25lsf-enh native-windows-work-folder-removal`) — AC-1, AC-2, AC-3, AC-4, AC-5, AC-6, AC-7 and AC-8 completed. Key decisions: Plan a native Windows backend as its own wave after 25h7s; Handle-based deletion with reparse points not followed and parents pinned by share mode.

## Watchpoints

- Watchpoint — Require native Windows proof for handle-relative opens, rename protection, junction safety and deletion by handle. Preserve refusal if evidence is missing.

## Finding Synthesis

<!-- wave:finding-synthesis begin -->
| Current finding | Disposition | Open block | Repair | Approval recheck |
| --- | --- | --- | --- | --- |
| cleanup-state-drift | do_now | no | completed | — |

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
| architecture-reviewer | readiness | approved | architecture-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| architecture-reviewer | delivery | approved | architecture-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| docs-contract-reviewer | readiness | approved | docs-contract-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| docs-contract-reviewer | delivery | approved | docs-contract-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| security-reviewer | readiness | approved | security-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| security-reviewer | delivery | approved | security-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| operator-signoff | delivery | approved | operator authorized closure after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
<!-- wave:review-status end -->

- operator-signoff: <approved when operator confirms closure>

## Dependencies

- No external wave dependencies. Declare intra-wave dependencies with a `Depends On:` line containing full backticked spec IDs in each roster entry under `## Specs`.

## Review Checkpoints

- Prepare wave passed with code, QA, security, architecture, documentation and council approval. The coordinator owns integration, an implementer drafts native primitives, QA drafts tests and the writer prepares guidance. The Windows probe tests primitives only.

### Current delivery assessment

2026-12-19: Intent outcome: Achieved after repair on Windows Server 2025. Run 50566714122 confirms the corrected state checks for each explicit removal. The native lifecycle tests warned before close, removed owned work, refused stale tokens, protected external targets and reported sharing failures. macOS and Linux retained descriptor cleanup. Windows client editions and WSL were not run.

### Delivery review

2026-12-19 — QA, code, architecture, security, docs and the council agreed on one blocking issue. The council chair, red team and rotating docs-contract reviewer found that a newly live record or a final status change could escape validation. Windows run 50566230953 confirmed both. Ordinary lifecycle locks cannot prevent external checkout changes.

The repair uses the council’s strongest alternative. Full reclassification before each explicit deletion handles absent, archived, ambiguous and reopened records. The tradeoff is extra lookup time on large checkouts. QA and the council confirmed the repaired intent. All lanes approved after the contract clarified that a mid-deletion change reports `preview_stale` with `partially_removed` if any entry was removed.

### Honest assessments

- 2026-12-19 — Implementation. Evidence initially supported AC-1 through AC-8 on the tested hosts. The pre-review checks caught an enumeration bound collision, stale tool and hook digests, module registration and identity checks. The corrected run passed. The three unsupported-host fixtures now disable both backends. No Windows client edition or WSL run.
- 2026-12-19 — Review. The initial assessment missed two state transitions. The council withheld approval for cleanup-state-drift. Recheck the complete record classification before every explicit removal and verify both cases independently.

- 2026-12-19 — Reverification. The first docs reviewer ran an apply probe against the real work key despite the read-only assignment. The ignored work folder disappeared, including its optional preparation snapshot. The ledger and source remained intact. Recreated the work area, recovered the native evidence from GitHub and retained the blocked report in the ledger. A fresh reviewer independently checked the contract and native results through read-only checks. That review supersedes the first docs recheck. All 278 workers passed, but the suite refused the receipt after concurrent review and contract edits. Repeat qualification on the final bootstrap source. Operator signoff remains open.
- 2026-12-19 — Close. No further gaps surfaced. All eight criteria have evidence. The two status races were repaired and independently verified. The [native run](https://github.com/coryhacking/wavefoundry/actions/runs/50566714122) passed 29 checks on Windows Server 2025 with Python 3.12.10. Windows 11 and WSL remain untested. The work folder contains copies of the CI logs. The spec and maintained regression tests preserve the findings.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 200 | 0 |
| implement | 492 | 0 |
| review | 275 | 0 |
| **Total** | **967** | **0** |

<!-- wave:context-efficiency-state {"generation":819,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":492,"content_source_credit":6128709,"derived_artifact_credit":0,"direct_net":-527137,"estimated_tokens_saved":0,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":13544,"response_debit":6647109,"source_credit_count":386,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":4807},"plan":{"calls":200,"content_source_credit":1105148,"derived_artifact_credit":1993,"direct_net":-594948,"estimated_tokens_saved":0,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":12776,"response_debit":1696579,"source_credit_count":58,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7266},"review":{"calls":275,"content_source_credit":2051158,"derived_artifact_credit":1635,"direct_net":-1249162,"estimated_tokens_saved":0,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":26564,"response_debit":3282790,"source_credit_count":91,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7399}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":967,"content_source_credit":9285015,"derived_artifact_credit":3628,"direct_net":-2371247,"estimated_tokens_saved":0,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":52884,"response_debit":11626478,"source_credit_count":535,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":19472},"wave_id":"26j02 native-windows-work-folder-cleanup"} -->
<!-- wave:context-efficiency end -->

## Estimated Exploration Avoided

<!-- wave:exploration-avoided begin -->

This is a bounded estimate from exact-match memory advisories. It is not added to measured Context Efficiency.

| Advisory surfaces | Citations | Records credited | Estimated tokens avoided |
| ---: | ---: | ---: | ---: |
| 51 | 0 | 24 | 22,948,786 |

estimated: a surfaced (or cited) advisory does not prove a re-exploration was avoided; this is grounded in the measured cost of the original exploration, scaled by a bounded exact-match attribution, and is NEVER summed into the measured Context Efficiency token total.

<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":24,"estimated_exploration_avoided":22948786,"surfaced_events":51} -->
<!-- wave:exploration-avoided end -->
