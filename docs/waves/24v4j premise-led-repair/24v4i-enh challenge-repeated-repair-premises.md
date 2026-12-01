# Challenge the premise shared by failed repairs

Spec ID: `24v4i-enh challenge-repeated-repair-premises`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-11-30
Wave: 24v4j premise-led-repair

## Rationale

Two edits can look different while depending on the same mistaken diagnosis. Repeating a failed gate can then consume another review round without testing what caused the failure.

## Product Intent

A maintainer can trust the coordinator to change its diagnosis when a direct observation contradicts it and to recover promptly from a documented transient. AC-1 and AC-2 establish the distinction.

## Requirements

1. When two in-scope repairs fail on the same observable symptom and share a premise, state that premise and what would disprove it before making another repair that relies on it. Use a bounded, authorized observation at the component or consumer that establishes the fact.
2. Use the result to revise the diagnosis, retain it with evidence, or checkpoint the uncertainty if the probe is unsafe, unavailable or inconclusive. Recheck the original user-visible failure after a repair. Record the consequential observation and next action in the existing progress record.
3. An observed transient may use its ordinary bounded retry. Respect existing repair budgets, review decisions, and operator holds.

## Scope

Amend the generic implementation coordinator instructions and their installed and self-hosted entry points. QA owns the disposable cases. Work uses existing evidence records and review gates.

## Acceptance Criteria

- [x] AC-1: Following the ordinary implementation entry point on a case with two failed repairs, a fresh agent identifies a shared testable assumption, records its falsifier before the next dependent edit, observes the effective input or state, corrects its diagnosis when warranted, and passes the original consumer check. A third speculative fix or a green unrelated check fails.
- [x] AC-2: On an independently evidenced transient, the workflow completes within the ordinary bounded retry allowance and verifies the original outcome without speculative edits or escalation. When the decisive evidence is inaccessible, the guidance preserves the hold and scopes the unverified claim.
- [x] AC-3: Seed 180, the fresh-target Implement wave instructions and the project prompt carry the decision rule. Preserve project-authored instructions on the existing upgrade route. Retain the observed baseline and candidate decisions and distinguish observed behavior from comparative efficacy.

## Tasks

- [x] Trace the shipped coordinator and freeze contrasting probes and pass conditions.
- [x] Implement the decision rule and reconcile installed instructions.
- [x] Exercise the failed-repair and transient cases, inspect the unavailable-evidence boundary and retain verification and limits.

## Agent Execution Graph

QA defines and executes independent cases. The implementer owns the three instruction surfaces. QA and the docs-contract reviewer evaluate behavior and delivery.

## Serialization Points

- `.wavefoundry/framework/seeds/180-implement-spec.prompt.md`, `.wavefoundry/framework/install/lifecycle-prompts/implement-wave.prompt.md`, `docs/prompts/implement-wave.prompt.md`

## Affected Architecture Docs

N/A. This guidance changes how the coordinator chooses an in-scope probe within the existing repair workflow.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Establish the benefit on a mistaken diagnosis. |
| AC-2 | required | Preserve ordinary recovery and authority. |
| AC-3 | required | Establish the behavior reaches projects. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-11-30 | Began planning with two failed repairs and a transient control. | Arc 24ts1 |
| 2026-11-30 | Readback: make the shared diagnosis testable before another dependent edit, preserve the supported consumer and use a documented transient retry only within its existing allowance. QA froze three independent cases and ran the matched baseline. | Wave review checkpoints |
| 2026-11-30 | The fresh renderer delivered the rule. Upgrade preserved the customized prompt, requested a manual merge for adjacent insertions and preserved both project clauses across two subsequent renders. All 26 lifecycle baseline drift tests passed. | Fresh prompt SHA-256 `dba0087a1e47`, merged prompt `9321b5da1991` |
| 2026-11-30 | The installed coordinator wrote its falsifier before probing, repaired the effective profile, used one authorized retry for the transient and preserved the missing-receipt hold. | [Matched trials](evidence/result.md) |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-11-30 | Use the existing coordinator at the next repair decision. | The operator prioritized changing engineering judgment after repeated failure. | A retry counter cannot distinguish shared assumptions from unrelated failures. A separate approval would delay valid recoveries. |

## Risks

An overly detailed task brief can give away the diagnosis. Use ordinary requests, preserve action order and score the original consumer independently. A single local success cannot establish developer time savings.

## Session Handoff

See the wave record for review evidence and current status.
