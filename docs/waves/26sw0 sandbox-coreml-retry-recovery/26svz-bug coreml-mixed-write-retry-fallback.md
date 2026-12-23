# Recover full-precision setup after mixed CoreML write failures

Spec ID: `26svz-bug coreml-mixed-write-retry-fallback`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-23
Wave: 26sw0 sandbox-coreml-retry-recovery

## Rationale

On 1.66.2 a downstream sandbox blocked an incremental update despite valid cached weights. In a controlled replay, SaveModel followed by the recognized working-directory creation error caused _measure_embedding_provider to clear CPU evidence and _select_local_models to refuse the refresh. The reverse order succeeded with the same model checks. Wave 26qmy treated any different retry error as disqualifying. Its test_disk_full_and_unrelated_errors_cannot_qualify explicitly enforces this order. The underlying native directory selection remains unverified.

## Product Intent

After pulling changed files, a developer can refresh a matching full-precision index offline when CoreML cannot write its converted model or create the required working directory during the private retry. Setup preserves the previous index when it cannot verify compatible execution.

## Requirements

1. Keep a single retry. Accept SaveModel followed by the recognized CoreML working-directory error and the reverse order as write failures. Preserve successful acceleration, repeated save recovery and the existing handling of unavailable scratch. No fallback exception for temporary errors alone or arbitrary permission errors.
2. Keep CPU verification distinct from fallback eligibility from the isolated probe through provider selection. Preserve both sanitized causes. Only the same failed CoreML probe can provide the evidence. Missing, malformed or unrelated evidence cannot authorize the exception.
3. Keep all existing incremental auto-mode, cache, exact full model identity and publication checks. Reject disk exhaustion, invalid models, invalid output and unrelated retry failures even after a successful CPU baseline. Keep the precision guard, explicit provider and service behavior intact.
4. Explain the writable temporary directory limitation, retry and recovery without asserting an unverified sandbox denial. Keep setup and doctor consistent.

## Scope

**Problem statement:** Two related write errors in succession can prevent a compatible refresh.

**In scope:**

- Local setup and provider policy, focused tests, architecture guidance, the seven matching sandbox recovery blocks and 1.66.3 release notes. Engineering owns scripts and tests. Docs owns the listed guidance including AGENTS.md and CHANGELOG.md. Update canonical seeds and synchronize only the matching passages in project copies.

**Out of scope:**

- Model changes, new provider defaults, forced rebuilds, additional retries, new sandbox permissions, dependency changes and modifications to the indexer or publisher. Preserve existing unrelated host content, hooks, manifests and managed regions.

## Acceptance Criteria

- [x] AC-1: An injected SaveModel then working-directory failure reaches automatic setup and refreshes changed input in a real temporary index at its recorded full precision. Check actual updated content, provider and restoration. The reverse order also qualifies. A successful private retry still selects CoreML.
- [x] AC-2: Prove verification and eligibility travel independently through the child result and policy. Reject a disqualified retry even with a valid CPU baseline. Exercise negative controls for invalid or missing evidence, unrelated errors, disk full, invalid model, wrong vectors and identity or executor drift. Refusals leave published data intact.
- [x] AC-3: Sanitized setup and doctor diagnostics name both failures. The guidance explains why writable scratch may be insufficient and when to retry safely. Keep native observations separate from simulations. Run full docs lint and framework tests.

## Tasks

- [x] Capture the failing order and controls in focused tests.
- [x] Separate the two checks and handle the recognized write sequence within the retry budget.
- [x] Exercise stale-index recovery and refusal through setup, including cleanup and provider selection.
- [x] Synchronize guidance, architecture and release notes and run the full checks.

## Agent Execution Graph

1. Reproduce the blocked refresh and verify the negative controls.
2. Implement probe and selection changes together and verify the public path.
3. Align guidance and run full verification before independent review.

## Serialization Points

**Review targets (repo-relative paths):**

- `.wavefoundry/framework/scripts/setup_index.py`
- `.wavefoundry/framework/scripts/provider_policy.py`
- `.wavefoundry/framework/scripts/tests/test_setup_index.py`
- `.wavefoundry/framework/scripts/tests/test_setup_provider_preflight.py`
- `.wavefoundry/framework/seeds/011-install-wavefoundry-phase-1.prompt.md`
- `.wavefoundry/framework/seeds/050-agent-entry-surface-bootstrap.prompt.md`
- `.wavefoundry/framework/seeds/160-upgrade-wavefoundry.prompt.md`
- `docs/architecture/embedding-model.md`
- `docs/contributing/build-and-verification.md`
- `docs/prompts/install-wavefoundry.prompt.md`
- `docs/prompts/upgrade-wavefoundry.prompt.md`

## Affected Architecture Docs

Update `docs/architecture/embedding-model.md`. Revisited ADR 1p92d. This preserves the published full class and existing INT8 defaults. No precision conversion or model change.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Proves the update that was blocked. |
| AC-2 | required | Recovery must preserve data and precision. |
| AC-3 | required | A blocked user needs accurate recovery instructions. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-23 | Replayed SaveModel and working-directory failures in both orders on 384be9ec. | With matching guards simulated, only save first lost CPU eligibility. Disk full and invalid model also refused. |
| 2026-12-23 | Verified the changed input and refusal paths. | 51 focused tests passed. The setup regression used injected provider failures and a real temporary index. The same sequence reproduced the refusal before the fix. |
| 2026-12-23 | Checked setup and doctor output, guidance and verification. | Full docs lint passed. The default suite ran 14,581 tests with 44 skips and no failures. An Apple Silicon offline probe used the cached Snowflake model on CPU, injected both CoreML errors and confirmed eligibility, sanitized output and scratch cleanup with Python 3.14.8 and ONNX Runtime 1.30.0. |
| 2026-12-23 | QA blocked AC-2. The private retry could return invalid vectors while reporting a working-directory failure after implicit CPU selection. Reopened verification. | Initial review disabled directory recognition and killed the mutant with test_private_working_directory_failure_refreshes_changed_full_index (2 instead of 0). Removing the eligibility guard failed test_verified_cpu_cannot_override_ineligible_retry (0 instead of 2). |
| 2026-12-23 | Moved candidate validation before the implicit provider check. Only one such branch appeared in setup, provider policy, indexer and accelerator sources. | Before repair, test_implicit_retry_rejects_nan and test_implicit_retry_rejects_wrong_width each returned 0 instead of 2. After repair both retained the published snapshot. test_valid_implicit_retry_can_refresh updated the text. All 54 focused tests passed. |
| 2026-12-23 | Finished AC-3 after repair. Full docs lint passed. | The runner refused a run after concurrent QA ledger edits. A fresh run with stable records passed across 283 files, 14,584 tests, 44 skips. Receipt 73335165a79c. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-23 | Keep the private retry and recognize only the specific mixed write sequence. | Operator requested the proposed correction. A different message can still identify a CoreML filesystem failure. A private retry may succeed. | Skipping it would lose valid acceleration. Accepting any PermissionError could mask a model read failure. |
| 2026-12-23 | Carry explicit eligibility alongside CPU verification. | Planner chose separate evidence because an unrelated retry must block fallback even when CPU inference succeeded. | Inferring authorization from diagnostic text couples execution to wording. |

## Risks

| Risk | Mitigation |
| --- | --- |
| A generic error resembles the known write case. | Match the existing CoreML marker, prioritize fatal conditions and verify negative controls. |
| A synthetic probe misses native behavior. | Run the actual setup and index paths in a controlled fixture and disclose the boundary. |

## Session Handoff

See `docs/agents/session-handoff.md` for current session state.
