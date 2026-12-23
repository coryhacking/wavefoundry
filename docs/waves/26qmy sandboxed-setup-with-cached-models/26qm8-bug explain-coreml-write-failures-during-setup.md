# Explain CoreML write failures during setup

Spec ID: `26qm8-bug explain-coreml-write-failures-during-setup`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-22
Wave: 26qmy sandboxed-setup-with-cached-models

## Rationale

The operator saw CoreML fail to save a converted model under the macOS user temporary folder despite a valid model cache. The final refusal suggested restoring service visibility. A local installation can legitimately have no service. The earlier temporary-directory recovery recognizes a missing working directory, which does not explain a denied save in another directory.

## Product Intent

Developers running setup after a pull should know whether their files are current, which local provider ran and what to do if the host blocks compilation. AC-1 and AC-2 support dependable change under Horizon 1 of `VISION.md`.

## Requirements

1. Carry the first relevant local write failure and the eventual outcome through provider selection. Distinguish an explicit denial from a failed save with an unknown cause. Show a bounded, sanitized location when available. Never interpret runtime text as permission to write there.
2. On recovery, identify the verified alternative and explain that CPU may be slower. On refusal explain the failed operation, precision retained and stale index. Keep service discovery separate from the local cause.
3. Let an existing background refresh finish and verify freshness before retrying. Otherwise, once writers are idle, suggest an authorized retry of the same setup command outside the sandbox or with narrowly scoped write access. Preserve options and the repository root. Never change permissions automatically.
4. Keep setup and GPU diagnosis consistent. Maintain distinct guidance for missing model files on a new laptop, invalid files, stale temporary directories, full disks, locked indexes, downloads and genuine service errors.

## Scope

Update setup and provider diagnostics, doctor output when it uses the same probe, tests and operator guidance. `26qm7-bug reuse-cached-models-for-sandboxed-reembedding` owns the execution policy. No new tool, host policy change, automatic retry outside the sandbox or service install.

## Acceptance Criteria

- [x] AC-1: The reported SaveModel failure with valid cached weights and no service yields a local compilation diagnosis in setup and GPU doctor. Explicit permission errors show a denial. A failed save alone names sandbox restrictions or permissions as possibilities. Tests cover path redaction, length and hostile text.
- [x] AC-2: A recovered run names the verified provider and preserved precision. A refused run returns nonzero and says the old index remains stale. Neither prescribes service repair, a download, cache deletion or a forced rebuild for the local write failure.
- [x] AC-3: Recovery instructions preserve the command arguments and require checking for active work. They explain both waiting for a host refresh and retrying outside the sandbox with permission. No command escalates automatically.
- [x] AC-4: Negative controls retain separate remedies for missing or damaged models, missing temporary directories, disk space, locks, connectivity and actual service problems. Existing doctor output contracts remain usable.

## Tasks

- [x] Capture the reported failure and control messages before changing the diagnostics.
- [x] Carry the local cause to setup and doctor without leaking runtime text or masking other errors.
- [x] Explain successful fallback and safe recovery in the canonical guidance and affected project copies.
- [x] Verify messages and controls against the shared fixture and validate the resulting docs.

## Agent Execution Graph

| Workstream | Owner | Depends On | Notes |
| --- | --- | --- | --- |
| Diagnostic contract | Framework engineer | Execution choice from 26qm7 | Trace the first failed write and final outcome |
| Recovery guidance | Technical writer | Diagnostic contract | Align operator surfaces |
| Verification | QA | Both | Compare messages and actions with observed results |

## Serialization Points

The framework engineer takes shared provider code and tests after 26qm7. The technical writer owns guidance. Reviewers read the resulting diff. Protect launcher, model registry and hook behavior.

- `.wavefoundry/framework/scripts/setup_index.py`
- `.wavefoundry/framework/scripts/provider_policy.py`
- `.wavefoundry/framework/scripts/gpu_doctor.py`
- `.wavefoundry/framework/scripts/tests/test_setup_index.py`
- `.wavefoundry/framework/scripts/tests/test_setup_provider_preflight.py`
- `.wavefoundry/framework/seeds/011-install-wavefoundry-phase-1.prompt.md`
- `.wavefoundry/framework/seeds/050-agent-entry-surface-bootstrap.prompt.md`
- `.wavefoundry/framework/seeds/160-upgrade-wavefoundry.prompt.md`
- `AGENTS.md`
- `docs/prompts/install-wavefoundry.prompt.md`
- `docs/prompts/upgrade-wavefoundry.prompt.md`
- `docs/contributing/build-and-verification.md`

## Affected Architecture Docs

- `docs/architecture/embedding-model.md`
- `docs/architecture/contracts/mcp-tool-surface.md` for existing doctor behavior

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | The operator needs a reliable cause. |
| AC-2 | required | A fallback and a refusal require different actions. |
| AC-3 | required | Recovery must respect host permissions and writers. |
| AC-4 | required | Existing remedies must still apply. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-22 | Traced a simulated failed save and the refusal with no service. | The failed save bypassed the missing-directory retry. The precision refusal suggested service visibility with `discovery_backoff`. |
| 2026-12-22 | Readback: AC-1 through AC-4 distinguish local save failures and safe recovery. | Replace misleading service advice with a sanitized cause and actual outcome in setup and GPU doctor. Update install guidance and preserve unrelated remedies. |
| 2026-12-22 | Reviewed operator guidance. | The writer reported 40 focused checks passed and the parity test rejected a mismatched INT8 rewrite in scratch. The recovery sections preserve options and require an idle writer before retrying. |
| 2026-12-22 | Probe guard checks. | A private retry succeeded with the real cached model after an injected failure. The 16 mutations covered CoreML-only selection, retry budget, redirected scratch, CPU count, width and finiteness, fallback evidence, unrelated errors and stderr. Named pins include test_persistent_save_survives_child_policy_and_doctor, test_unavailable_scratch_keeps_cpu_evidence_unless_disk_full, test_invalid_cpu_output_never_authorizes_conversion_recovery and test_untrusted_output_cannot_leak_or_supply_cpu_evidence. |
| 2026-12-22 | Classified the one-byte private scratch probe in the line-ending inventory. | The original census failed for an unclassified writer. The targeted delivered-tree check then passed. |
| 2026-12-23 | Delivery handoff moved here from the plan section. | The setup and doctor messages accompany the verified execution path in 26qm7. Confirm both in delivery review. |
| 2026-12-23 | Delivery repair for 26qmy-probe. | Retain terminal save evidence after directory repair and name a confirmed retry denial. Align the fingerprint and one-retry guidance. Assert writer checks in refusal output. The 44 focused probe and setup tests passed. |
| 2026-12-23 | Rechecked both error orders and alternate providers. | Keep a blocked save and a distinct retry failure visible. Refuse CPU conversion after unrelated errors. Explicitly cover INVALID_PROTOBUF, full disks and each secondary provider. 37 focused tests passed. A superseded concurrent run observed setup_index.py changing during readiness assessment. All 68 readiness tests passed independently. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-22 | Explain the local failure at the point of action. | The discovery state does not establish what blocked compilation. | A general sandbox warning could hide a genuine service or storage problem. |

## Risks

| Risk | Mitigation |
| --- | --- |
| Runtime errors disclose private paths or malicious text. | Bound and sanitize the location and use stable explanatory text. |
| A user starts a second writer. | Check for active work and verify freshness before suggesting another run. |

## Session Handoff

Share the changed-input fixture with 26qm7. The diagnostic improvements alone cannot resolve the reported failure.
