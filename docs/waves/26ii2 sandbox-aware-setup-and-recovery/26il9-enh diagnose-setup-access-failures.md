# Diagnose setup access failures

Spec ID: `26il9-enh diagnose-setup-access-failures`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-19
Wave: 26ii2 sandbox-aware-setup-and-recovery

## Rationale

A checkout on a new laptop can reach the shared install lock before any models exist. The model failure formatter currently recommends network retry even for local filesystem failures (inferred from setup_index.py).

## Product Intent

Operators see what failed, what access may be missing and how to resume setup on their machine.

## Requirements

1. Distinguish permission and read-only filesystem errors at dependency lock or provisioning, model staging and warm boundaries from network unavailability, invalid archives, TLS errors and contention. Use operation and path when known. Do not infer sandboxing solely from the host.
2. On suspected restrictions give a permission-scoped retry and an external terminal alternative with the repository launcher and correct root. Preserve explicit bundle selection when retrying. For network trouble give the matching offline asset and explain its writable destination requirement.
3. Retain failure status and useful cause. Keep diagnostics safe even when directory creation fails. Never auto-escalate, weaken verification, or print credentials from environment variables.

## Scope

**In scope:**

- setup_index.py, setup_wavefoundry.py, focused setup diagnostics helpers and tests. The implementer owns edits. Reviewers have read-only access.

**Out of scope:**

- Changes to OS permissions, the runtime architecture, release packaging and user credentials.

## Acceptance Criteria

- [x] AC-1: Injected denied lock and denied cache writes return failure with operation, likely restriction and an actionable retry. The formatter does not itself create a cache.
- [x] AC-2: A network failure offers network and offline options. TLS, invalid ZIP and busy lock do not trigger false filesystem advice.
- [x] AC-3: Tests verify a quoted target command for a path containing spaces, explicit model choice and unchanged failure status.

## Tasks

- [x] Diagnose setup access failures and update the affected guidance.
- [x] Exercise the success and failure cases with focused checks.

## Agent Execution Graph

1. Implement the requirements against the released behavior.
2. Check the observable results and hand off the evidence to independent review.

## Serialization Points

The coordinator integrates shared setup files and documentation before the full suite.

## Affected Architecture Docs

Update docs/architecture/data-and-control-flow.md for the changed setup contract.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Establish the intended user experience. |
| AC-2 | required | Guard the recovery boundary. |
| AC-3 | required | Check the caller contract. |

## Progress Log

| Date | Update | Evidence |
| ---- | ------ | -------- |
| 2026-12-19 | Planned the change. | A checkout on a new laptop can reach the shared install lock before any models exist. The model failure formatter currently recommends network retry even for local filesystem failures (inferred from setup_index.py). |
| 2026-12-19 | Readback: Operators see what failed, what access may be missing and how to resume setup on their machine. Preserve current authority and verification. | AC-1 through AC-3. setup_index.py, setup_wavefoundry.py, focused setup diagnostics helpers and tests. |
| 2026-12-19 | Injected lock and staging denials returned failure with the original options. Busy lock and certificate controls avoided filesystem advice. | test_setup_access and test_setup_wavefoundry. The pre-change denied lock control dropped explicit options. |
| 2026-12-19 | The first suite flagged bootstrap imports, writer ownership and the missing lock outcome. Moved retry state to the CLI parser, refreshed the writer record and restored the no-install message. Kept a single quoted retry command. | 189 focused checks passed. The deadline module conflicted with test doubles in a single interpreter and passed all 21 tests in a separate worker. |
| 2026-12-19 | The first external retry omitted environment-only archive selection. Render the absolute archive and selected model-set version unless the command supplied them. | test_staging_retry_keeps_effective_archive_and_version_in_a_new_shell passed with implicit and explicit choices. |
| 2026-12-19 | Preserved non-default cache paths for external retries and made busy-writer guidance explicit. Only the two cache variables are forwarded. | The fresh-shell cache override control failed before repair and passed afterward, including PowerShell formatting. No native Windows shell ran. |
| 2026-12-19 | Preserved parent traversal through linked directories for cache overrides and model bundles in the direct and external entry points. | test_retry_preserves_parent_traversal_after_link failed before repair and passed with explicit and environment-selected archives. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| ---- | -------- | ------ | ------------ |
| 2026-12-19 | Distinguish permission and read-only filesystem errors at dependency lock or provisioning, model staging and warm boundaries from network unavailability, invalid archives, TLS errors and contention. Use operation and path when known. Do not infer sandboxing solely from the host. | Planner default for the operator’s sandbox recovery request. Revisit if the checks expose an unsafe retry or false readiness. | Assume all failures are sandbox denials, which misroutes integrity problems. Show only raw errors, which leaves the operator guessing. |

## Risks

| Risk | Mitigation |
| ---- | ---------- |
| A warm checkout hides cold start failures. | Exercise both missing and installed inputs. |

## Session Handoff

See `docs/agents/session-handoff.md` for current session state.
