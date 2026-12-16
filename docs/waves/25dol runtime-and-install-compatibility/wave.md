# Wave Record

Owner: Engineering
Status: planned
Last verified: 2026-12-06
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `25dol runtime-and-install-compatibility`
Title: Runtime and install compatibility

## Objective

Fresh and upgraded installations should recover SQL graph relationships, preserve telemetry when launchers use different SQLite builds, and accept nonredirecting Windows reparse entries. Maintainers should be able to verify those outcomes without changing original databases or weakening installation containment.

## Specs

Spec ID: `25doh-bug qualify-sql-grammar-for-graph-recovery`
Spec Status: `planned`

Spec ID: `25doi-bug make-wal-test-fixtures-portable`
Spec Status: `planned`

Spec ID: `25doj-bug read-telemetry-across-sqlite-builds`
Spec Status: `planned`

Spec ID: `25dok-bug align-fresh-install-reparse-checks`
Spec Status: `planned`

## Participants

- Coordinator: wave-coordinator
- Write-owning roles: implementer for admitted source and tests, coordinator for wave records
- Requested review lanes: code-reviewer, qa-reviewer, architecture-reviewer, security-reviewer, release-reviewer
- Required review lanes: code-reviewer, qa-reviewer, architecture-reviewer, release-reviewer, security-reviewer

## Wave Summary

Four specs address five downstream findings. The SQL dependency fix can deliver value first. The fixture and Windows changes have independent verification paths. The telemetry work starts by comparing read strategies against an active writer.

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
| council-delivery | delivery | pending | no current executed approval | record approval evidence for council-delivery |
| code-reviewer | readiness | approved | code-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| code-reviewer | delivery | pending | no current executed approval | record approval evidence for code-reviewer |
| qa-reviewer | readiness | approved | qa-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| qa-reviewer | delivery | pending | no current executed approval | record approval evidence for qa-reviewer |
| architecture-reviewer | readiness | approved | architecture-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| architecture-reviewer | delivery | pending | no current executed approval | record approval evidence for architecture-reviewer |
| release-reviewer | readiness | approved | release-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| release-reviewer | delivery | pending | no current executed approval | record approval evidence for release-reviewer |
| security-reviewer | readiness | approved | security-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| security-reviewer | delivery | pending | no current executed approval | record approval evidence for security-reviewer |
| operator-signoff | delivery | pending | no current executed approval | record approval evidence for operator-signoff |
<!-- wave:review-status end -->

- operator-signoff: <approved when operator confirms closure>

## Dependencies

- All four specs can proceed independently after activation. Verify the telemetry design before changing its readers. Rejoin at delivery review after the per-spec controls and full framework suite.

## Review Checkpoints

2026-12-06: Readiness Council approved the four plans. The independent chair judged that the acceptance criteria establish the wave objective. The full-tier red-team primer challenged a reader that reports plausible stale telemetry. The chair replayed the live-writer control. An immutable reader missed a row committed before its first SELECT, while the ordinary reader saw both rows. If a safe strategy cannot meet that test or needs more write authority, the implementer must return the decision to the operator before integration.

The architecture reviewer exercised the phase reader and the absent-store control. QA predicted a falsifier for each spec before receiving the primer and replayed the read boundary on two SQLite builds. Security compared the current and proposed install-preview classifications while preserving rejection of redirecting entries. The reality-checker distinguished supported-runtime and native-Windows qualification from diagnostic and modeled results; that seat received the primer before its independent read. The rotating release reviewer exercised the setup probe across three grammar versions and favored qualifying SQL first. The independent code reviewer replayed both named SQL failures and representative cases for each remaining spec. No material disagreement remained. A separate SQL release is an option if telemetry stalls and the operator chooses to change admission.

QA prediction before the red-team primer, retained as received:

> QA pre-primer, four admitted specs read via wf_get_spec. (1) Normal setup starting from tree-sitter-sql 0.3.13 should replace it, second check accept it, and the resulting SQL graph include procedure body and partial-loop DML. Keeping the bad version or missing either structure falsifies. (2) Sidecar-free closed WAL plus an active committed WAL fixture should give identical expected private dumps while original file inventory/bytes persist. A busy/nonempty sentinel checkpoint must abort before cleanup; missing committed row or changing source falsifies. (3) Switch writer/reader builds; commit an additional row after file-state inspection but before the read transaction. Three production calls must reflect a valid committed snapshot while missing stores stay absent. A missing value, stale row or new write requirement falsifies. (4) Compare plain and modeled nonredirecting Windows install inputs through preview/apply, include intermediate and final components. Preview must leave target untouched, apply produce the same intended in-root contents; rejection of a valid control, mutation on refusal, mutation on preview, or acceptance of an unclassified component falsifies. Native Windows evidence and supported Python pair remain delivery qualification. Awaiting primer.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 25 | 12,257 |
| review | 1 | 0 |
| **Total** | **26** | **12,257** |

<!-- wave:context-efficiency-state {"generation":26,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"plan":{"calls":25,"content_source_credit":50135,"derived_artifact_credit":1604,"direct_net":12257,"estimated_tokens_saved":12257,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":4187,"response_debit":42561,"source_credit_count":16,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7266},"review":{"calls":1,"content_source_credit":0,"derived_artifact_credit":0,"direct_net":-3121,"estimated_tokens_saved":0,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":10,"response_debit":3111,"source_credit_count":0,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":0}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":26,"content_source_credit":50135,"derived_artifact_credit":1604,"direct_net":9136,"estimated_tokens_saved":12257,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":4197,"response_debit":45672,"source_credit_count":16,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7266},"wave_id":"25dol runtime-and-install-compatibility"} -->
<!-- wave:context-efficiency end -->

<!-- wave:exploration-avoided begin -->
<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":0,"estimated_exploration_avoided":0,"surfaced_events":0} -->
<!-- wave:exploration-avoided end -->
