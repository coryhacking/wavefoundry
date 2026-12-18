# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-12-18
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `25dol runtime-and-install-compatibility`
Title: Runtime and install compatibility

## Objective

Fresh and upgraded installations should recover SQL graph relationships, preserve telemetry when launchers use different SQLite builds, and accept nonredirecting Windows reparse entries. Maintainers should be able to verify those outcomes without changing original databases or weakening installation containment.

## Specs

Spec ID: `25doh-bug qualify-sql-grammar-for-graph-recovery`
Spec Status: `implemented`

Spec ID: `25doi-bug make-wal-test-fixtures-portable`
Spec Status: `implemented`

Spec ID: `25doj-bug read-telemetry-across-sqlite-builds`
Spec Status: `implemented`

Spec ID: `25dok-bug align-fresh-install-reparse-checks`
Spec Status: `implemented`

## Participants

- Coordinator: wave-coordinator
- Write-owning roles: implementer for admitted source and tests, coordinator for wave records
- Requested review lanes: code-reviewer, qa-reviewer, architecture-reviewer, security-reviewer, release-reviewer
- Required review lanes: code-reviewer, qa-reviewer, architecture-reviewer, release-reviewer, security-reviewer

Completed At: 2026-12-18

## Wave Summary

Wave `25dol runtime-and-install-compatibility` (Runtime and install compatibility) delivered 4 specs: Keep SQL recovery working on freshly provisioned installations, Make the SQLite snapshot and stats fixtures portable across WAL policies, Preserve telemetry reads across SQLite builds with different WAL policies, and Allow classified nonredirecting Windows reparse entries during fresh install.

Intent outcome: Achieved in local qualification. Fresh and repaired environments resolved the SQL grammar to 0.3.11 and all 573 graph tests passed. The private WAL fixtures preserved source bytes under both tested SQLite policies. The telemetry reader uses a bounded read-only schema probe and retries the native transaction on macOS, preserving current commits. SQLite may create sidecars. A protected directory without sidecars can remain unavailable. Windows reparse controls use modeled metadata and do not establish native hydration behavior.

All five delivery reviewers and the chair approved. CPython 3.14.8 with a disposable adapter reproduced the mixed-build failure and confirmed recovery, including a writer committing before retry. The adapter disabled unavailable extension-loading calls. The Apple Python 3.9 run was diagnostic only. Review also confirmed the documented helper boundary. Integration checks caught a missing dependency reload and an incompatible setup fixture version. The final suite passed with 14,298 tests and 17 skips (9567983b43054dbf94be45b8160ed8cc).

**Specs delivered:**

- **Keep SQL recovery working on freshly provisioned installations** (`25doh-bug qualify-sql-grammar-for-graph-recovery`) — AC-1 and AC-2 completed. Key decisions: Use the reported upper bound.
- **Make the SQLite snapshot and stats fixtures portable across WAL policies** (`25doi-bug make-wal-test-fixtures-portable`) — AC-1 and AC-2 completed. Key decisions: Normalize only disposable fixtures.
- **Preserve telemetry reads across SQLite builds with different WAL policies** (`25doj-bug read-telemetry-across-sqlite-builds`) — AC-1 and AC-2 completed. Key decisions: Track a product bug and qualify the read strategy before selecting a fallback; The coordinator selected isolated pinned APSW with read-only access. Use a fixed schema read then retry the native transaction once.
- **Allow classified nonredirecting Windows reparse entries during fresh install** (`25dok-bug align-fresh-install-reparse-checks`) — AC-1 and AC-2 completed. Key decisions: Share the existing classifier.

## Watchpoints

- Watchpoint: use disposable environments for grammar changes and WAL fixtures. Do not open a live telemetry store as immutable or silently add write authority. Keep modeled Windows metadata and native qualification distinguishable.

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
| qa-reviewer | readiness | approved | qa-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| qa-reviewer | delivery | approved | qa-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| architecture-reviewer | readiness | approved | architecture-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| architecture-reviewer | delivery | approved | architecture-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| release-reviewer | readiness | approved | release-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| release-reviewer | delivery | approved | release-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| security-reviewer | readiness | approved | security-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| security-reviewer | delivery | approved | security-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| operator-signoff | delivery | approved | operator authorized closure after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
<!-- wave:review-status end -->

- operator-signoff: <approved when operator confirms closure>

## Dependencies

- All four specs can proceed independently after activation. Verify the telemetry design before changing its readers. Rejoin at delivery review after the per-spec controls and full framework suite.

## Review Checkpoints

### Current delivery assessment

2026-12-18: Intent outcome: Achieved in local qualification. Fresh and repaired environments resolved the SQL grammar to 0.3.11 and all 573 graph tests passed. The private WAL fixtures preserved source bytes under both tested SQLite policies. The telemetry reader uses a bounded read-only schema probe and retries the native transaction on macOS, preserving current commits. SQLite may create sidecars. A protected directory without sidecars can remain unavailable. Windows reparse controls use modeled metadata and do not establish native hydration behavior.

All five delivery reviewers and the chair approved. CPython 3.14.8 with a disposable adapter reproduced the mixed-build failure and confirmed recovery, including a writer committing before retry. The adapter disabled unavailable extension-loading calls. The Apple Python 3.9 run was diagnostic only. Review also confirmed the documented helper boundary. Integration checks caught a missing dependency reload and an incompatible setup fixture version. The final suite passed with 14,298 tests and 17 skips (9567983b43054dbf94be45b8160ed8cc).

### History

2026-12-06: Readiness Council approved the four plans. The independent chair judged that the acceptance criteria establish the wave objective. The full-tier red-team primer challenged a reader that reports plausible stale telemetry. The chair replayed the live-writer control. An immutable reader missed a row committed before its first SELECT, while the ordinary reader saw both rows. If a safe strategy cannot meet that test or needs more write authority, the implementer must return the decision to the operator before integration.

The architecture reviewer exercised the phase reader and the absent-store control. QA predicted a falsifier for each spec before receiving the primer and replayed the read boundary on two SQLite builds. Security compared the current and proposed install-preview classifications while preserving rejection of redirecting entries. The reality-checker distinguished supported-runtime and native-Windows qualification from diagnostic and modeled results; that seat received the primer before its independent read. The rotating release reviewer exercised the setup probe across three grammar versions and favored qualifying SQL first. The independent code reviewer replayed both named SQL failures and representative cases for each remaining spec. No material disagreement remained. A separate SQL release is an option if telemetry stalls and the operator chooses to change admission.

QA prediction before the red-team primer, retained as received:

> QA pre-primer, four admitted specs read via wf_get_spec. (1) Normal setup starting from tree-sitter-sql 0.3.13 should replace it, second check accept it, and the resulting SQL graph include procedure body and partial-loop DML. Keeping the bad version or missing either structure falsifies. (2) Sidecar-free closed WAL plus an active committed WAL fixture should give identical expected private dumps while original file inventory/bytes persist. A busy/nonempty sentinel checkpoint must abort before cleanup; missing committed row or changing source falsifies. (3) Switch writer/reader builds; commit an additional row after file-state inspection but before the read transaction. Three production calls must reflect a valid committed snapshot while missing stores stay absent. A missing value, stale row or new write requirement falsifies. (4) Compare plain and modeled nonredirecting Windows install inputs through preview/apply, include intermediate and final components. Preview must leave target untouched, apply produce the same intended in-root contents; rejection of a valid control, mutation on refusal, mutation on preview, or acceptance of an unclassified component falsifies. Native Windows evidence and supported Python pair remain delivery qualification. Awaiting primer.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 34 | 24,424 |
| implement | 26 | 24,718 |
| review | 30 | 63,483 |
| **Total** | **90** | **112,625** |

<!-- wave:context-efficiency-state {"generation":91,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":26,"content_source_credit":81947,"derived_artifact_credit":832,"direct_net":24718,"estimated_tokens_saved":24718,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":5005,"response_debit":56792,"source_credit_count":14,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":3736},"plan":{"calls":34,"content_source_credit":68886,"derived_artifact_credit":1846,"direct_net":24424,"estimated_tokens_saved":24424,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":4842,"response_debit":59644,"source_credit_count":18,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":18178},"review":{"calls":30,"content_source_credit":115319,"derived_artifact_credit":829,"direct_net":63483,"estimated_tokens_saved":63483,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":5017,"response_debit":55031,"source_credit_count":14,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7383}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":90,"content_source_credit":266152,"derived_artifact_credit":3507,"direct_net":112625,"estimated_tokens_saved":112625,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":14864,"response_debit":171467,"source_credit_count":46,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":29297},"wave_id":"25dol runtime-and-install-compatibility"} -->
<!-- wave:context-efficiency end -->

## Estimated Exploration Avoided

<!-- wave:exploration-avoided begin -->

This is a bounded estimate from exact-match memory advisories. It is not added to measured Context Efficiency.

| Advisory surfaces | Citations | Records credited | Estimated tokens avoided |
| ---: | ---: | ---: | ---: |
| 2 | 0 | 2 | 592,170 |

estimated: a surfaced (or cited) advisory does not prove a re-exploration was avoided; this is grounded in the measured cost of the original exploration, scaled by a bounded exact-match attribution, and is NEVER summed into the measured Context Efficiency token total.

<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":2,"estimated_exploration_avoided":592170,"surfaced_events":2} -->
<!-- wave:exploration-avoided end -->
