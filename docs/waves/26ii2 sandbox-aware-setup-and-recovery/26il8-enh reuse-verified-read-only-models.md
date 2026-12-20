# Reuse verified models in a read-only cache

Spec ID: `26il8-enh reuse-verified-read-only-models`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-19
Wave: 26ii2 sandbox-aware-setup-and-recovery

## Rationale

A guarded probe hid the model markers on a release-identical cache. The standalone ZIP path attempted staging under fastembed and raised PermissionError. The reported agent failure itself remains unconfirmed.

## Product Intent

People who have the correct model files can index without permission to reinstall them.

## Requirements

1. Use release manifest bytes and normalized on-disk revisions to prove exact matches even without marker files. Do not require marker publication on verified warm setup. Honor explicit archive validation, conflicting identities and newer managed versions.
2. Prefer offline local execution for cached embeddings before online provisioning. Preserve cold downloads, verified repairs, deadlines, integrity checks, compatible provider selection and atomic replacement.
3. Do not treat permission denial alone as corruption, quarantine healthy models or replace persistent caches with temporary storage.

## Scope

**In scope:**

- model_bundle.py, setup_index.py, related model loading and cache identity consumers and their tests. The implementer owns edits. Reviewers have read-only access.

**Out of scope:**

- Changes to OS permissions, the runtime architecture, release packaging and user credentials.

## Acceptance Criteria

- [x] AC-1: Guarded tests with and without markers show release-matching bytes reused with no cache writes or network on the verified warm path, including a standalone bundle.
- [x] AC-2: Mismatch, invalid explicit archive, and cold-cache controls preserve validation or provisioning. A blocked write does not remove existing good data.
- [x] AC-3: A local-only warm succeeds without an online attempt. Genuine misses can download and must pass offline verification.

## Tasks

- [x] Reuse verified models in a read-only cache and update the affected guidance.
- [x] Exercise the success and failure cases with focused checks.

## Agent Execution Graph

1. Implement the requirements against the released behavior.
2. Check the observable results and hand off the evidence to independent review.

## Serialization Points

The coordinator integrates shared setup files and documentation before the full suite.

## Affected Architecture Docs

Update docs/architecture/embedding-model.md for the changed setup contract.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Establish the intended user experience. |
| AC-2 | required | Guard the recovery boundary. |
| AC-3 | required | Check the caller contract. |

## Progress Log

| Date | Update | Evidence |
| ---- | ------ | -------- |
| 2026-12-19 | Planned the change. | A guarded probe hid the model markers on a release-identical cache. The standalone ZIP path attempted staging under fastembed and raised PermissionError. The reported agent failure itself remains unconfirmed. |
| 2026-12-19 | Readback: People who have the correct model files can index without permission to reinstall them. Preserve current authority and verification. | AC-1 through AC-3. model_bundle.py, setup_index.py, related model loading and cache identity consumers and their tests. |
| 2026-12-19 | An offline probe with hidden markers reused the local embedding model and published zero ZIP components. An additional marked-cache denial control caught staging after unreadable files. Installation now propagates that error. | test_model_bundle, test_setup_index and 21 deadline tests. The deadline fixture forces the initial cache miss. |
| 2026-12-19 | Delivery probes caught healthy sibling quarantine and stale reuse after a concurrent revision change. Bound repair to the inspected directory and rechecked damage, directory identity and the verified cache before reuse. | test_prewarm_quarantines_only_the_damaged_alias, test_quarantine_refuses_repaired_or_replaced_model_cache and test_changed_cache_during_companion_verification_refuses_reuse passed. |
| 2026-12-19 | The next review interleaved bundle publication at rename and changed an earlier standalone component while checking a later one. Coordinated cache mutations through shared writer locks, restored a swapped replacement and rechecked observed files. Verified warm reads require no lock creation. | The publication, replacement and standalone controls failed before repair and passed afterward. The guarded installed-model probe still reported zero updates and no denied attempts. |
| 2026-12-19 | Repeated the marker identity decision under the writer locks before modifying any component. An interleaved attestation now preserves a newer version with identical bytes. | test_attestation_rechecks_newer_identity_under_lock failed on the previous version and passed with the fix. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| ---- | -------- | ------ | ------------ |
| 2026-12-19 | Use release manifest bytes and normalized on-disk revisions to prove exact matches even without marker files. Do not require marker publication on verified warm setup. Honor explicit archive validation, conflicting identities and newer managed versions. | Planner default for the operator’s sandbox recovery request. Revisit if the checks expose an unsafe retry or false readiness. | Trust existence, which misses changed bytes. Copy models into temp storage, which duplicates hundreds of megabytes. |

## Risks

| Risk | Mitigation |
| ---- | ---------- |
| A warm checkout hides cold start failures. | Exercise both missing and installed inputs. |

## Session Handoff

See `docs/agents/session-handoff.md` for current session state.
