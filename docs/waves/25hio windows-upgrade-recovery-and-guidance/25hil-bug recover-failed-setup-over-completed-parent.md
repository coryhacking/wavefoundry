# Recover failed setup over a proven completed storage receipt

Spec ID: `25hil-bug recover-failed-setup-over-completed-parent`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-18
Wave: 25hio windows-upgrade-recovery-and-guidance

## Rationale

In a disposable repository, setup wrote a checkpoint and exited before storage preparation. The completed storage receipt still matched the parent ID and digest that setup had recorded. After a fingerprinted framework file changed, inspection refused with `storage_setup_source_changed`. Readiness suggested rerunning setup. The operator therefore had a recommended command that could never pass inspection on those bytes. The report reproduced the storage and readiness behavior on macOS. The exact native SessionStart wording remains unverified. [Windows upgrade triage, WF-2](../../reports/windows-upgrade-1.35-to-1.59-triage.md#wf-2--recover-a-failed-setup-over-a-proven-completed-parent)

## Product Intent

An operator who upgrades framework files after setup fails before storage preparation can run ordinary setup again and retain the completed storage. When another operation owns the state or continuity cannot be established, the operator can identify what prevented recovery and who can resolve it. AC-1 and AC-3 establish these outcomes together.

## Requirements

1. Allow the setup owner to start a fresh attempt with the installed framework only when the checkpoint records a failed setup attempt, carries no upgrade/archive binding, and the repository and index identities match the live target. Verify the current receipt is complete, its migration ID matches both checkpoint references, and its digest matches the saved completed parent using the existing receipt digest convention. Check on-disk and recorded staging, candidates, pending publication and competing ownership. Missing, malformed, contradictory or unreadable proof fails this recovery path.
2. Inspect read-only first. Under the existing lifecycle mutation and project publication locks, reread and repeat every check before durably replacing the failed checkpoint. A busy or unavailable lock, a changed observation, or interrupted replacement must preserve an authoritative state for the next invocation. The recovery transition itself must preserve completed receipt bytes and storage. Normal setup must retain its verification and publication steps.
3. Keep strict source binding for genuinely incomplete migrations. Preserve setup's existing narrowly qualified pre-staging retirement, including the post-provisioning schema check. Preserve the existing ordinary same-source path.
4. Have read-only readiness, the launcher and the session notice convey the same actionable disposition as the setup owner on the same state. Recovery refusals must identify the failed condition and relevant repository-relative files, including `.wavefoundry/upgrade-in-progress.json` and `.wavefoundry/index/sqlite-migration.json`. Give the applicable supported action, such as resuming an archive-owned upgrade, waiting for an active publisher, or obtaining maintainer assistance with both records. Recommend source restoration only where the binding requires it. Read-only callers never replace a checkpoint.

## Scope

**In scope.** The setup owner's admission of a fresh attempt and the readiness advice for this state. Exercise existing CLI and session-start consumers through their normal entry points. Share classification where needed while retaining the lock holder's authority.

**Out of scope.** A discard option, operator deletion of a checkpoint, storage format changes, modifying completed receipt history, changes to pack verification, and Windows interpreter selection.

## Acceptance Criteria

- [x] AC-1: A disk-backed fixture fails through setup's checkpoint-writing path before preparation. After a fingerprinted input changes, a fresh setup invocation completes without source restoration. The replacement transition preserves the completed receipt bytes and database contents and identity. The same fixture with unchanged inputs also completes.
- [x] AC-2: Refusal fixtures independently exercise missing parent digest, altered receipt contents under the same ID, mismatched IDs, different root or index, absent failure evidence, archive ownership, staged work and genuine in-flight migration with changed bytes. Setup preserves checkpoint, receipt, database and staged artifacts in each refused case.
- [x] AC-3: Readiness, the launcher and the session notice agree with the owner on eligible, refused and busy fixtures. Each refusal names the failed condition, relative evidence paths and an action applicable to that condition. Read-only calls leave the fixture intact. Capture observed session output so wording is attributable to the tested version.
- [x] AC-4: A competing publisher or state change between initial inspection and the locked decision blocks replacement. Interruptions immediately before and after durable replacement leave either the failed checkpoint or a valid new attempt. Another invocation resumes or refuses for the documented cause without losing storage.
- [x] AC-5: The existing independently qualified incomplete pre-staging shape still retires after a current-schema probe. A staged candidate or older live schema retains its source binding and the fixture's receipt.

## Tasks

- [x] Capture the actual failed checkpoint through setup, the recorded parent and the unchanged database. Run it through readiness and setup with both fingerprints.
- [x] Implement the completed-parent predicate and atomic checkpoint transition in setup reconciliation. Preserve lock order and repeat the proof under both locks.
- [x] Align readiness and user-facing guidance with the owner. Exercise the launcher and generated session notice from the same fixture.
- [x] Exercise refusal, contention and interruption fixtures, and re-run the narrow pre-staging controls. Update the setup flow description and record the evidence.

## Agent Execution Graph

1. QA establishes the disk-backed baseline and observes each caller.
2. The implementer owns classification and the locked transition, then integrates read-only consumers.
3. QA exercises recovery, refusal and race cases. The architecture reviewer checks ownership and durable state at interruption boundaries.

## Serialization Points

- `.wavefoundry/framework/scripts/setup_reconciliation.py`
- `.wavefoundry/framework/scripts/setup_readiness.py`
- `.wavefoundry/framework/scripts/tests/test_setup_reconciliation.py`
- `.wavefoundry/framework/scripts/tests/test_setup_readiness_integration.py`
- `.wavefoundry/framework/scripts/tests/test_session_start_hook.py`
- `docs/architecture/data-and-control-flow.md`

## Affected Architecture Docs

Update [data and control flow](../../architecture/data-and-control-flow.md) with the completed-parent proof, the locked recheck and the read-only callers' role.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Proves recovery of the reported failure. |
| AC-2 | required | Protects existing work and other owners. |
| AC-3 | required | Prevents an unusable recovery instruction. |
| AC-4 | required | Protects the interval between inspection and replacement. |
| AC-5 | required | Preserves an existing distinct recovery path. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-07 | Verified the current completed-receipt refusal control passes. The exact-parent positive fixture remains implementation work. | `StuckPrestagingRecordTests.test_a_checkpoint_over_a_completed_receipt_keeps_its_fingerprint_check`, one test passed. The triage report separately records the disk-backed failed-attempt reproduction. |
| 2026-12-18 | Readback: AC-1 through AC-5. After a framework change, ordinary setup can retry a failed attempt over a proven completed parent instead of demanding restoration. Recheck under both locks and retain strict incomplete migration binding and pre-staging controls. | Setup reconciliation, readiness, focused fixtures and data and control flow. Gapfill: loaded MCP code and index stale, using direct files and local memory handler. |
| 2026-12-18 | The real failure writer reproduced source refusal on changed bytes and passed unchanged. After the repair both retries pass readiness, preparation and completion. | CompletedParentTests.test_changed_source and test_same_source compare database bytes, file identity and receipt bytes at admission and completion. |
| 2026-12-18 | The 10 recovery tests passed, including changed observation, live publisher, before/after replacement, independent refusal cases and two public callers. Existing pre-staging controls passed in the 160-test run with the tool venv. | CompletedParentTests, CompletedParentLauncherTests, SessionStartExecutionTests.test_completed_parent_recovery_notice and StuckPrestagingRecordTests. |
| 2026-12-18 | On macOS the generated SessionStart hook from 1.61.0+qaum with this patch printed “Setup did not finish (recorded phase: setup_storage). See the original setup output for the failed step.” Only this eligible case recommended setup. | The busy line said “Wait for the publisher.” The digest refusal said “Completed parent digest missing or changed. Contact a maintainer.” Both showed both record paths. Native Windows remains unverified. |
| 2026-12-18 | Documented setup recovery in data and control flow. The real schema-seven cutover and later failed setup retry preserve the published database and completed receipt. Other-owner and unreadable-proof controls passed. | NativeSetupTests.test_schema_seven_cutover_verifies_in_child_and_preserves_auxiliary and CompletedParentTests.test_other_owners_and_unavailable_lock and test_unreadable_or_missing_proof. |
| 2026-12-18 | On disposable script copies, 15 separate mutations failed their controls. Removing parent ID, archive, failed-phase, recorded candidate or index checks admitted unproven owners in test_checkpoint_proof. Removing digest, candidate cleanup or database identity checks failed test_receipt_proof. | CompletedParentTests.test_disk_staging, test_pending_generation, test_publisher_busy and test_linked_checkpoint each caught removal of the matching guard. test_locked_recheck caught both skipped locked inspection and ignored observation changes. test_interruption caught stale failure data. |
| 2026-12-18 | The first combined run exposed two controls bypassed by a direct inspection call. Restored session._inspect as the admission entry point. The final focused run passed 259 tests and skipped the native Windows junction control on macOS. Full read-only docs lint passed before final status recording. | From .wavefoundry/framework/scripts with PYTHONPATH=tests and the tool venv, ran python -B -m unittest test_setup_reconciliation test_setup_readiness test_setup_readiness_integration test_session_start_hook test_upgrade_failure_surfacing test_sqlite_storage_migration.ReceiptTests. System Python lacked the native dependency layout for the mismatched-venv control. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-07 | Reuse the setup owner's parent proof and its two-lock decision. | Planner default. The reported fixture preserved the completed parent across the failed attempt. Its fingerprint alone changed. Matching ID and digest establish which receipt the attempt observed. The identity, staging and publisher checks establish whether it remains safe to act. A real pending publisher or ambiguous state rules out replacement. | Updating wording alone leaves the verified fixture blocked. Discarding on ID alone accepts changed contents under that ID and can abandon work. |

## Risks

| Risk | Mitigation |
| --- | --- |
| The failure phase or absence of a named work directory can conceal pending on-disk work. | Confirm both recorded and live staging evidence under lock. Exercise disagreement between those sources. |
| A read-only check can go stale immediately. | Treat it as advice and repeat the authoritative decision on the write path. |
| An older checkpoint lacks sufficient proof, or native session output differs from the reproduction. | Retain the records and give an evidence-specific escalation. Compare the next reported failed-upgrade outcome with the qualified fixture and retain the host and framework version for any discrepancy. |

## Session Handoff

See [session handoff](../../agents/session-handoff.md) for current session state.
