# Bound installation audits and show where they stall

Spec ID: `260zx-enh bound-and-diagnose-install-audits`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-15
Wave: 262u0 installation-reliability

## Rationale

A Windows 11 operator reported 1,800 seconds without a response on the first phase-one audit after MCP restart. A second connection started during that call. A retry completed in 28 seconds. Subsequent operations took 24–31 seconds. The initiating fault has not been reproduced. A client timeout does not identify the blocked stage or prove the original worker stopped.

## Product Intent

An installer sees durable evidence of the last audit stage, gets a result or actionable bounded failure and can safely resume without manually completing log rows. Preserve the checks that make installation trustworthy. This supports Horizons 1 and 3 in `VISION.md`.

## Requirements

1. Trace request arrival, handler entry, log read and parse, full lint, classification, artifact checks, applicable baseline work and response. Record stage timings and a per-call correlation ID locally. Exclude contents, secrets, user paths and raw payloads. Send stage updates through MCP when the caller supplies a progress token. Keep tokenless clients compatible.
2. Define an overall monotonic deadline covering server-owned work from dispatch through response, including waits and cleanup. Start with the effective full-lint timeout plus 60 seconds for audit work and a further 10 seconds maximum for cleanup. Preserve shorter lint limits and report the effective bound. Progress must never reset it. Distinguish a timeout, a competing audit and cancellation from completion.
3. Keep the server responsive during slow work. Ensure two MCP instances for one canonical project cannot duplicate side effects or advance a log from stale observations. Bound contention, stop owned children on cancellation or timeout, and prevent late publication. Preserve unrelated processes and independence between roots.
4. Keep phase filtering, pending lint classification, artifact verification, baseline ownership, install gates and the final full audit intact. Preserve the public tool inputs, successful response shape, telemetry and setup notices. A blocked or cancelled call leaves the next audit able to re-evaluate the actual state.

## Scope

In scope are `wf_audit_install`, its dispatch and validation boundary, bounded diagnostic output and restart tests. Examine startup readiness and dependency overlap as hypotheses. Change startup only through a separately scoped repair if demonstrated. Exclude blanket timeouts for all tools, lint skipping, automatic log edits, Windows launcher selection and failed upgrade recovery in 25hio.

## Acceptance Criteria

- [x] AC-1: A stalled stage on a registered audit leaves an identifiable last stage and elapsed duration, even without a token. Token-capable callers receive ordered progress, and a normal call retains its result and wrappers.
- [x] AC-2: With a shortened test budget, a stuck pre-lint, lint or post-lint call terminates within the stated bound. Cancellation and timeout leave no orphaned owned child, late success or incorrectly advanced install state.
- [x] AC-3: With two same-root server processes during first audit, concurrent calls complete or return a bounded retry outcome. A lightweight tool still responds during the stall, another root proceeds, and retry after release agrees with a clean audit.
- [x] AC-4: Missing-log, phase-one, expected future omissions, blocking lint, missing artifact, baseline and complete fixtures retain the existing decision matrix. No sensitive fixture value reaches progress or diagnostic logs.

## Tasks

- [x] Rehearse startup and first audit with one and two local servers. Capture stage evidence before attributing the incident.
- [x] Prototype bounded execution through the registered tool and check cancellation, telemetry and progress with both client types.
- [x] Enforce cleanup and contention rules, then compare audit outcomes and retry against controls.
- [x] Document the deadline, progress contract and safe recovery. Record Windows coverage or the precise platform gap.

## Agent Execution Graph

The MCP maintainer traces the registered path and owns dispatch. The install maintainer checks state and cleanup boundaries. QA exercises isolated processes against identical logs and an independent reviewer reconciles the protocol.

## Serialization Points

One integrator owns handler registration and timeout propagation. The coordinator owns the install log. Reviewers use disposable roots and do not modify the production log.

**Review targets (repo-relative paths):**

- `.wavefoundry/framework/scripts/wf_server/upgrade_handlers.py`
- `.wavefoundry/framework/scripts/wf_server/server_impl.py`
- `.wavefoundry/framework/scripts/install_log_lib.py`
- `.wavefoundry/framework/scripts/subprocess_util.py`
- `.wavefoundry/framework/scripts/tests/test_server_tools_retrieval.py`
- `.wavefoundry/framework/scripts/tests/test_install_resume_integration.py`
- `.wavefoundry/framework/scripts/tests/test_install_log_lib.py`
- `docs/architecture/contracts/mcp-tool-surface.md`
- `docs/architecture/data-and-control-flow.md`

## Affected Architecture Docs

Update `docs/architecture/contracts/mcp-tool-surface.md` and `docs/architecture/data-and-control-flow.md` for the registered tool, observable stages and recovery.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Locates stalls on both client types. |
| AC-2 | required | Bounds actual work. |
| AC-3 | required | Exercises the reported overlap without assuming causality. |
| AC-4 | required | Preserves installation authority and privacy. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-15 | Field evidence only. The 30-minute stall remains unverified locally. | The second connection began 15 seconds after the first audit started. The later gate call and released locks do not establish earlier lock ownership. |
| 2026-12-15 | Traced the current upstream handler. | Inferred from `wf_server/upgrade_handlers.py:105–353` and `wf_server/server_impl.py:5480–5529`. Full lint has a configurable 300-second default. The audit includes work outside it. `install_log_lib.py:431` short-circuits phase-two prerequisites for phase one. |
| 2026-12-15 | Registered audits now supervise a per-project worker from dispatch, record bounded local stage evidence and stop the process tree on cancellation or timeout. Two unmodified servers originally completed in about 15 seconds each. With supervision, a contender returned audit_busy in 0.51 seconds while the owner completed in 13.63 seconds. | All 103 focused audit, install-log, baseline and registry checks passed, including cancellation with stalled diagnostics. Native Windows, the field host transport and the cause of the original stall remain unverified. |
| 2026-12-15 | Completed combined verification after integration repairs. | The shared framework run passed with 14,190 tests across 273 files and 17 skips. The receipt hash begins with `6f06d684c0a0`. |
| 2026-12-15 | After review, separated verdict publication from cleanup and required a private launch signal before audit work. | All five lanes and the chair verified cancellation and stable verdicts. The original 14,190-test receipt was superseded. The final run passed 14,196 tests across 273 files including 17 skips after recording the binary pipe in the line-ending census. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-15 | Pair stage evidence with a fixed deadline and bounded cleanup. | Planner default. At the current lint default the proposed upper bound is 370 seconds. This would expose and end a server-owned 1,800-second stall. Measure healthy large installs and revise the margin at readiness if they exceed it. | Heartbeats alone can hide a hung worker. A client-only timeout cannot prove cancellation. |
| 2026-12-15 | Test contention before adding locking. | Planner choice. The later successful retry cannot distinguish a startup race from transport or worker failure. Track time to first progress, completed audits and retries after rollout. | A global lock risks delaying unrelated projects. A blanket readiness rewrite assumes an unproven cause. |

## Risks

| Risk | Mitigation |
| --- | --- |
| Blocking dispatch may prevent progress or cancellation. | Compare behavior through real MCP dispatch with a stalled worker and a second tool request. Reject designs that only stop waiting. |
| Host or transport can stall before handler entry. | Correlate host and server timestamps. Document the boundary outside server control. |

## Session Handoff

Prepare independently of SQL indexing. Keep the deadline margin provisional until the readiness review checks large-project timings. Use the existing install log as the source of truth.
