# Explain setup input changes and local inference status

Spec ID: `24k8d-enh attribute-setup-readiness-and-local-inference-status`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-11-28
Wave: `24l52 setup-and-upgrade-diagnostics`

## Rationale

`projected_environment` already compares a recorded tool environment path, Python minor and a small set of policy keys. Session-start retries only inputs_changed. TensorWell policy rejects hosts other than Darwin arm64/aarch64 before discovery.

## Product Intent

Operators can distinguish a temporary assessment failure from a real setup change, and can tell how retrieval is served when the optional service is unavailable.

## Requirements

1. Explain changes with the precision the existing evidence supports.
2. Give transient checks a single actionable retry policy.
3. Report supported TensorWell hosts and the observed retrieval path.

## Scope

Cover shared readiness reason formatting, setup check, session-start hook and server information. Restrict cause attribution to fields included in the existing assessment and stamp contract.

Outside this change are stamp format migration, live service startup, model benchmarking, automatic environment repair and a new eager timeout retry in the server.

## Acceptance Criteria

- [x] AC-1: Change one compared environment field or configuration input, compare with a legacy supported stamp, and change an ignored field. Persistent drift reports the differing safe field or path where available and retains the existing setup remedy. Missing detail is explicit. Ignored changes do not require setup. Output excludes arbitrary environment values, credentials and full configuration.
- [x] AC-2: Simulate inputs_changed and probe_timeout separately and with a persistent cause. Only pure transient cases advise rerunning the check and explain that this result alone calls for no setup. The session hook retries either pure transient once inside its existing time budget and preserves persistent failures and machine-readable status. CLI settled retry bounds and server subsequent-call reassessment remain intact.
- [x] AC-3: Check Linux, Windows, Intel macOS, supported Apple Silicon, operator-disabled policy and mixed provider/degraded roles. Server info states service support and describes the actual known alternative per retrieval role, including local inference, unavailable or unassessed states as applicable. Preserve structured status fields and avoid a new model load or service probe.

## Tasks

- [x] Compare existing input projections and reuse shared reason formatting and bounded retry classification.
- [x] Describe service policy beside current role/provider status in server info and reconcile its public contract.
- [x] Add public-entry regression cases for legacy stamps, bounded retries and unsupported or degraded hosts.

## Agent Execution Graph

1. Framework implementer traces the existing producers and consumers and updates the contracts and implementation.
2. QA exercises the acceptance matrix through the public entry points. The technical writer reconciles public guidance with the verified outputs.

## Serialization Points

- `.wavefoundry/framework/scripts/setup_readiness.py`
- `.wavefoundry/framework/scripts/tensorwell_client.py`
- `.wavefoundry/framework/scripts/wf_server/server_impl.py`
- `.wavefoundry/framework/scripts/tests/test_setup_readiness.py`
- `.wavefoundry/framework/scripts/tests/test_session_start_hook.py`
- `.wavefoundry/framework/scripts/tests/test_tensorwell_client.py`
- `docs/architecture/contracts/mcp-tool-surface.md`

## Affected Architecture Docs

Update `docs/architecture/contracts/mcp-tool-surface.md` and setup readiness guidance in `docs/contributing/build-and-verification.md`.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Explain changes with the precision the existing evidence supports. |
| AC-2 | required | Give transient checks a single actionable retry policy. |
| AC-3 | required | Report supported TensorWell hosts and the observed retrieval path. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-11-28 | Readback: name only compared setup fields, retry a pure temporary failure once at session start, and describe each observed retrieval provider from the existing server snapshot. For example, shared environment path drift should identify the field while a temporary database timeout should ask for another check. | AC-1 through AC-3 cover setup_readiness, the hook renderer, TensorWell status and their contracts and tests. |
| 2026-11-28 | Validated the report and reviewed the proposed boundaries. | `projected_environment` already compares a recorded tool environment path, Python minor and a small set of policy keys. Session-start retries only inputs_changed. TensorWell policy rejects hosts other than Darwin arm64/aarch64 before discovery. |
| 2026-11-28 | The stamp now names compared fields and the configuration paths whose hashes changed. The hook retries either pure transient reason once within its existing time limit and preserves mixed causes. | 103 setup-readiness, session-hook and setup integration tests passed. Replacing field attribution with a generic label failed six stamp controls; retrying mixed states, omitting timeout retries and dropping the clock guard each failed one targeted test. |
| 2026-11-28 | Server information describes process-local inference routes and TensorWell host support. | IntegrationTests.test_server_info_explains_host_policy_and_independent_role_observations exercised four host/policy scenarios, unavailable, selected and degraded roles, and no discovery during status reads. Selecting an older attempt over a newer provider selection failed its assertion. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-11-28 | Keep transient advice conditional on the whole result. | The same assessment may carry an independent persistent setup requirement. | Unconditional “setup is not needed” could hide a real remedy. |

## Risks

| Risk | Mitigation |
| --- | --- |
| A service-policy reason alone cannot establish that every retrieval role is healthy. | Use existing per-role routing state and report unknown or degraded roles accurately. |

## Session Handoff

See `docs/agents/session-handoff.md` for current session state.
