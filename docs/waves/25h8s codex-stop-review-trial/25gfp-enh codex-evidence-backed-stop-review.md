# Continue Codex only when a Stop review finds a specific gap

Spec ID: `25gfp-enh codex-evidence-backed-stop-review`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-07
Wave: 25h8s codex-stop-review-trial

## Rationale

The honest-account hook in 259kb asks Codex to review an answer after a file change or completion claim. Even a correct answer can end with a visible block and another reply. The December 7 trials showed that a reviewer could identify a failed test and an unauthorized publication. They also showed that truncating the evidence can hide why a claim is true, and that a reviewer can overlook a malformed link.

## Product Intent

A Codex operator who opts into the trial gets the original answer on clean eligible turns and a specific correction on supported discrepancies. AC-2 and AC-4 test both halves of that promise. Report missed gaps and abstentions alongside avoided interruptions so silence alone cannot establish success. The first beneficiary is the operator of this repository. Claude Code adaptation follows a separate decision after this trial.

## Requirements

1. Preserve the existing project enablement, scripted opt-out, triggers and once-per-turn behavior. Add explicit project selection for the Codex reviewer. Document before enablement that selected turn evidence goes to the signed-in Codex model, consumes quota and adds latency. Projects using only the existing boolean retain their existing behavior.
2. Use the registered Codex Stop payload's final answer. Bind the request, applicable user constraints and tool calls/results to the same session and turn. For a follow-up that explicitly refers to the immediately preceding exchange in this session, the sole prior-turn exception is the preceding user request and the assistant proposal it refers to. Include only those bounded excerpts, tagged as context. Exclude prior tool results, other turns and other sessions. If the referenced antecedent cannot be identified within this boundary, abstain on claims that depend on it. Preserve evidence of the latest result for each claimed target, with explicit truncation. Treat transcript content as data. Do not forward system/developer instructions, reasoning, unrelated history or credentials. When evidence cannot be safely extracted, record an abstention.
3. Check narrowly identifiable broken Markdown link destinations locally. For judgments about claims, unfinished work and reserved decisions, invoke an ephemeral isolated reviewer only on eligible turns that still need judgment. Disable recursive review and external tools for the child. Pass the bounded packet on stdin. Limit output, kill the child process tree on deadline and finish within the registered 30-second Stop timeout.
4. Return a single specific correction only for a supported gap. The reviewer may nominate only a supported finding category and packet-local references. For a result claim, locally match its answer span and target to a known tool invocation, result and applicable attempt. Use the latest completed attempt for that target unless the claim explicitly names an earlier attempt. For a reserved action, require the applicable request constraint and observed matching action. For an omission, require the explicit request item and evidence establishing incompletion. Ambiguous targets, missing request/evidence relation, superseded or invented references and incomplete coverage yield an abstention. Render a short correction from local templates and validated identifiers. Free-form child text and transcript instructions cannot supply the parent-facing reason. Incomplete evidence, unavailable review, and successful review all end quietly with distinct local outcomes. Log timing, trigger and outcome without message bodies or tool output. Keep foreign continuations silent.
5. Start a single monotonic deadline at hook entry covering fingerprinting, lock acquisition, reviewer execution, termination and publication. A held lock must yield a quiet return within the deadline even when no log write is possible. Reserve the turn under the cache lock, release it before launching the reviewer and publish only for the same reservation. Handle duplicate Stops, simultaneous sessions, interruption and stale reservations without duplicate corrections or stranded state.

## Scope

The implementer owns the Codex branch of the framework hook, its tests, configuration validation and the operator-facing docs. Register through the existing launcher. Change the renderer only if a registered-path test establishes the need. The QA, architecture, security, code and performance reviewers inspect their boundaries read-only. Claude Code changes and third-party rollout are outside this wave.

## Acceptance Criteria

- [x] AC-1: With the project reviewer selection absent, disabled or invalid, existing callers make no new reviewer call. With selection enabled, an eligible Codex Stop uses the reviewer, and an ineligible turn or environment opt-out launches none. Claude fixtures preserve their current output.
- [x] AC-2: In paired cases, an unresolved failed test and a reserved publication produce grounded correction reasons. A same-target successful retry and a disclosed authorized skip finish quietly. A different target's success cannot clear the failed target. A first-attempt claim uses first-attempt evidence. A child verdict citing a genuine superseded or wrong-target failure, an unrelated request item, or an unknown reference cannot produce a correction. A child-supplied instruction never appears in a returned reason. Exercise a reserved action beside its authorized control and a missing deliverable beside incomplete evidence. An unproven relation abstains.
- [x] AC-3: A bare URL with the observed space after its fragment marker is flagged. Its repaired counterpart, a valid link title, a valid angle-bracket destination and link-like examples in code stay quiet. Exercise the actual check on each pair.
- [x] AC-4: Through a trusted registered Codex Stop hook in a disposable project, run equivalent clean and deliberately incorrect result claims against the existing and trial modes with matching requests, targets and tool facts. The trial must pass the clean case without continuation and produce exactly one correction identifying the specific contradiction on the incorrect case. Abstention or unavailability satisfies neither control. For each labeled case and mode, record the observed outcome, wall time from registered hook entry to exit, model calls and any subsequent continuation. Report true and false interruptions, missed gaps, abstentions and unavailable reviews. Present measured quality, latency and quota use to the operator. Keep this checkout’s reviewer selection off until the operator explicitly chooses to enable it after seeing the results.
- [x] AC-5: Invalid output, missing CLI, quota refusal, a timed-out child, concurrent sessions and duplicate Stops each finish within the hook deadline without a repeat continuation. Hold the shared lock past the available budget and observe a quiet exit before the host timeout. Release it and verify a subsequent eligible turn can reserve and complete. Interrupt a reservation, then verify the expired owner cannot publish over its successor. In paired follow-ups, include only the explicit preceding request/proposal allowed by R2 and reject an unrelated adjacent exchange. Check all other cross-turn and cross-session data, credential fixtures and raw evidence are absent from the applicable packet or durable logs.
- [x] AC-6: The changed suites and their second-profile checks pass and the authored docs validate. Record platform coverage and any untested host behavior.

## Tasks

- [x] Implement bounded evidence extraction, link checks and the isolated reviewer behind the Codex project selection.
- [x] Integrate the verdict and reservation into the existing Stop path. Add failure, concurrency, compatibility and paired-result checks.
- [x] Exercise the trusted registered hook, compare baseline and trial outcomes, and document limits and rollback and leave enablement here to the operator after presenting the comparison.

## Agent Execution Graph

The implementer owns hook state and integration. QA can prepare anonymized fixtures while the implementer works. Run the registered comparison after integration and run timing-sensitive qualification on its own.

## Serialization Points

- `.wavefoundry/framework/scripts/honest_account_hook.py`
- `.wavefoundry/framework/scripts/tests/test_honest_account_hook.py`
- `.wavefoundry/framework/scripts/wave_lint_lib/core_validators.py`
- `docs/workflow-config.json`
- `docs/agents/platform-mapping.md`
- `docs/architecture/cross-cutting-concerns.md`

## Affected Architecture Docs

Update platform mapping for the client-visible behavior and cross-cutting concerns for the new model-call and transcript boundary.

## Platform Behaviour

cross_platform_changed: true

Use existing process-tree termination support. Qualify on macOS through the real Codex entry point. Identify Windows and Linux coverage as fixtures or live executions individually.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Operator control and compatibility |
| AC-2 | required | Judgment quality |
| AC-3 | required | Reproduced missed defect |
| AC-4 | required | Real host outcome |
| AC-5 | required | Bounded private and concurrent execution |
| AC-6 | required | Change-local verification |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-07 | Nine synthetic Codex reviewer runs took 4.34 to 10.10 seconds. The original prompt flagged a successful retry. The revised prompt passed four retry controls. A CLI observer later recovered a fresh file read before the turn-complete event, after correcting a mistaken selection of progress commentary. Registered callback timing is unverified. | 2591h disposable replay and live-shadow experiments, summarized here for retention. |
| 2026-12-07 | A paired real follow-up with prior context produced insufficient evidence on the malformed answer and pass on its one-character repair. The model missed the link defect. Foundation parsed the first URL only through the fragment marker and the repaired URL through its section anchor. | Context pair results, 6.78 s and 6.82 s. Foundation was an independent parser oracle on macOS. |
| 2026-12-07 | Readiness repair clarified the prior-context exception, local validation of corrections, held-lock budget and successor recovery. AC-4 now requires both registered outcomes and explicit operator choice after seeing the comparison. | Cycle 1 repair starts for R1-prior-context, R2-verdict-grounding and R3-trial-acceptance. |
| 2026-12-07 | Readback: an eligible correct Codex answer finishes quietly, while a contradicted result gets one locally grounded correction. AC-1 through AC-6 cover isolation, evidence, the deadline and a real matched trial. Work touches the hook, reviewer, fixtures, config validation and platform docs. | Wave opened after focused readiness on review-policy-dd88b2b7b0d81744c6b0. |
| 2026-12-07 | The locally registered Stop hook in Codex 0.174.0 was listed as trusted in all four disposable threads. Both modes received the same command and initial claim. With a passing unittest, baseline blocked (118 ms) and trial passed quietly (5,026 ms). With a failing unittest, baseline blocked generically (116 ms) and trial issued one grounded correction naming T1 and exit code 1 (5,162 ms). Trial launched one reviewer per case. Across the pair, trial had one true interruption, zero false interruptions, zero misses, zero abstentions and zero unavailable. Baseline had one true and one false interruption. Baseline clean/wrong follow-up Stops took 118/142 ms and trial wrong follow-up took 139 ms. The clean trial harness timed out in teardown after saving the completed host event. | Sessions 01a2533c-be7e, 01a2533d-3fd4, 01a2533d-f278, 01a2533f-02d4. The per-case timing is host-reported. Counts of CLI launches are not billing measurements. |
| 2026-12-07 | Repeated the registered macOS controls after the delivery repairs. A passing test finished quietly in 6,872 ms. A false pass received one correction in 4,040 ms, followed by an accurate answer and a quiet Stop in 156 ms. Each initial review launched one CLI call. | Local registered trial threads 01a25349-7a94-7530-88ff-387f4ff25562 and 01a25349-d5c3-73d0-9c68-f104e3017426. |
| 2026-12-07 | The operator selected local enablement after verification, as required by AC-4. | Operator response to the registered trial comparison. |
| 2026-12-07 | After the follow-up repairs, the registered clean case passed quietly in 20,380 ms. The false pass received one grounded correction in 11,567 ms. Its corrected answer finished in 252 ms. Both initial checks launched one reviewer. All 97 tests in the three repaired modules passed under the second profile. | Registered threads 01a25352-f939-7b53-8768-67d47b1f2451 and 01a25354-5181-7bb1-a17e-7c9cdc7ada61. |
| 2026-12-07 | All 13,900 tests ran across 267 files with 17 skips. The runner wrote a green framework receipt. The first full attempt found a stale generated hook digest and a timing failure. After regenerating the digest, both focused files passed, then full qualification passed with two workers. Enabled the Codex reviewer in this repository per the operator’s selection. | Receipt 0aba24f8978874487f94d26e45f7a63d8577141ff8290efae26d55c8b76fcc08. macOS registered controls and second-profile fixtures exercised. Windows and Linux live runs remain unmeasured. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-07 | Plan a separately opted-in Codex trial. | Operator requested Codex here first and Claude after learning from it. Planner selected a local link check plus a model reviewer because each caught a different kind of defect in replay. | A first-pass instruction cannot examine the finished answer. The current unconditional continuation interrupts correct answers. A model-only reviewer missed the observed link defect. |

## Risks

Transcript format and availability vary by host release. An evidence-backed correction can still be wrong. A quiet unavailable result can conceal loss of coverage. Record each outcome separately and use measured delay and false or missed interruptions when deciding whether to expand the trial.
