# Verify install policy and full-scan baseline

Spec ID: `24kri-bug audit-install-scan-baseline-and-guarded-edits`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-11-28
Wave: 24l51 install-coverage-and-scan-recovery

## Rationale

Seed 012 requests an inventory, two format references, project scan policy and a full baseline. The shipped template skips straight from 2.4 to 2.5. A checked directory-creation row proves only its primary artifact. Copying the seed’s lettered identifiers into the template would silently lose those rows in the numeric parser.

## Product Intent

An installer can finish Phase 2 with a verified policy and a completed full baseline, including a clean baseline with no findings file. The designated gate owner receives the closure reminder at the existing handoff.

## Requirements

1. Keep the pre-audit inventory and step 2.3a reconciliation once each. Use the existing 2.15 summary for what was kept, skipped or conflicted, including an empty inventory. Align the seed, template and format reference using existing decimal identifiers for new rows, with one stat-able file per artifact row.
2. Verify the install-log and scan-findings format references and parse the two policy settings using existing scan-policy semantics. Preserve existing valid operator values. Require the completed full candidate-scope scan after policy provisioning using the scanner’s executed-run evidence at baseline acceptance. The findings/triage contract remains independent.
3. Identify the applicable action on a missing or incomplete baseline and let existing audit order, phase scoping and findings gates operate. Accept documented nonapplicability only for genuinely optional steps. A clean repository still needs baseline coverage.
4. When the next actionable row is the existing 2.13.7 closure verification, include its owner-aware reminder. Leave actual gate operations with the recorded owner and preserve the interrupted-install instructions.

## Scope

Includes fresh and resumed installs, template rows, the install audit, its documented return values and seed instructions. Scope covers checks during installation. Upgrade retains the operator’s log and prior completed installation records.

## Acceptance Criteria

- [x] AC-1: A scratch fresh install with the shipped template exposes each required action in order. Missing either reference, an absent policy, invalid TOML or missing policy key blocks the appropriate Phase 2 completion. Valid pre-existing policy values survive. Phase 1 completes independently.
- [x] AC-2: In a temporary tracked repository, run the supported full scanner and audit. A complete run under the installed rules satisfies the baseline even if there are no findings. A mere findings file, incremental-only history, incomplete full scan, unavailable proof or stale rules cannot satisfy first acceptance. Confirm valid full coverage with findings retains normal triage. Reading audit state never runs a full scan.
- [x] AC-3: An in-progress older log receives actionable prerequisite checks before first completion without losing its markers. An already terminal older log remains legible with its original scope identified. Upgrading leaves both files untouched. Persist accepted baseline evidence with the install record so a second machine need not repeat an accepted baseline solely because the local cache is absent.
- [x] AC-4: Exercise an empty and populated docs inventory and verify existing summary handling. With earlier guarded work pending, the audit gives no premature closure hint. At 2.13.7 the owner sees the next action. An unrelated gate, an already-closed gate and the phase-one path never trigger an automatic state change.

## Tasks

- [x] Align seed 012, the template and format reference with the parser and summary.
- [x] Use the existing audit and scan-history owners for prerequisite checks and capture baseline evidence at acceptance.
- [x] Add temp-repository public audit fixtures for fresh, old, clean and interrupted installs, plus gate ownership.

## Agent Execution Graph

1. The implementer reproduces the current producer and consumer behavior in a temporary target repository.
2. The implementer updates the owners and aligns public guidance.
3. QA verifies the normal entry points, compatibility cases and failure cases.

## Serialization Points

- `.wavefoundry/framework/install/install-log.template.md`
- `.wavefoundry/framework/install/install-log-format.md`
- `.wavefoundry/framework/seeds/012-install-wavefoundry-phase-2.prompt.md`
- `.wavefoundry/framework/scripts/install_log_lib.py`
- `.wavefoundry/framework/scripts/wf_server/upgrade_handlers.py`
- `.wavefoundry/framework/scripts/scanner_skips.py`
- `.wavefoundry/framework/scripts/tests/test_install_log_lib.py`
- `docs/architecture/contracts/mcp-tool-surface.md`

## Affected Architecture Docs

Update the install audit entry in `docs/architecture/contracts/mcp-tool-surface.md` and the canonical install-log format together.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Prevents false installation completion. |
| AC-2 | required | Tests actual baseline coverage and clean repositories. |
| AC-3 | required | Preserves existing target history and avoids repeat work. |
| AC-4 | required | Tests the inventory and gate ownership boundaries. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-11-28 | Reviewed the plan against operator feedback and existing tests. | Shipped-template probe returned only 2.3 and 2.4. A 2.4a synthetic row was ignored and 2.4.1 parsed. Executed existing parser and scan-history fixtures. |
| 2026-11-28 | Readback: align the Phase 2 seed, shipped log, format and audit. A checked directory row formerly bypassed the scan prerequisites. An installer must now provision both references and the policy, then record the scanner's full-run evidence. Keep inventory in the existing summary and retain older logs. | AC-1 through AC-4 cover install, resume, clean scans and gate ownership. |
| 2026-11-28 | Implemented. The public audit validates the project policy, regular reference files and completed candidate-scope baseline. Its observation travels in the operator-owned log. Already finished older logs disclose historical coverage. | 67 targeted parser, schema, install and scanner tests passed. The tracked-repository fixtures exercised a clean scan, an actual finding, and transfer after removing machine-local history. |
| 2026-11-28 | Guard verification used in-memory deletions. Removing either the current-rules or complete check failed test_checked_row_and_findings_file_do_not_establish_first_baseline. Removing the terminal check failed test_old_log_reports_unverified_coverage_only_once_terminal. Removing durable acceptance failed test_full_scan_acceptance_survives_checkout_without_machine_history. | Removing either explicit policy value check failed test_audit_requires_each_reference_and_both_operator_policy_values. Removing required-row skip validation failed test_required_rows_refuse_not_applicable_and_phase_one_keeps_its_scope. Removing the framework gate state check or its permission-row check failed test_gate_reminder_only_at_owned_framework_closure_step. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-11-28 | Keep inventory in the existing summary. | Seed 012 explicitly reuses the pre-audit inventory and tests pin the absence of a duplicate row. | A separate inventory artifact or repeat inventory. |
| 2026-11-28 | Use the producer’s full-run scope, completeness and rule identity. | Scan history is machine-local and a clean scan may produce no findings file. Record the accepted observation at install time. | Test for a findings file or a checked instruction alone. |
| 2026-11-28 | Use the existing gate ownership checkpoint. | Seed 012 names both owner assignment and closure verification. | Automatic closure or a second gate. |

## Risks

| Risk | Mitigation |
| --- | --- |
| A legacy log may first be inspected with every marker already checked. | Report historic template coverage explicitly when old terminal state cannot prove a modern baseline. Never imply verified new coverage. |

## Session Handoff

See `docs/agents/session-handoff.md` for current session state.
