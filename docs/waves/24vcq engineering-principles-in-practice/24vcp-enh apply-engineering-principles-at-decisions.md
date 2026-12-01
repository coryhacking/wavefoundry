# Put engineering principles where agents make decisions

Spec ID: `24vcp-enh apply-engineering-principles-at-decisions`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-11-30
Wave: 24vcq engineering-principles-in-practice

## Rationale

pstack’s poteto-mode gives agents short situation descriptions and routes them to detailed principles on demand. Wavefoundry already ships broad conduct rules in seed 050 and specialized guidance in role and lifecycle instructions. The [arc inventory](../../arcs/24ts1%20evidence-led-autonomy/pstack-tools.md) maps all 24 upstream principles. A disposition there establishes neither discoverability in a target repository nor a better engineering decision.

## Product Intent

A maintainer should be able to give an ordinary implementation or review task to a fresh agent and see it find the relevant engineering guidance, use it to choose a meaningful check, and explain the result. AC-1 and AC-2 exercise this through coordinator and delegated contexts. This supports the arc’s Horizon 4 comparison of alternative instructions on matched tasks.

## Requirements

1. Reconcile the 24 inventory entries with the current canonical owner, installed entry point and scope. Preserve the distinction between delivered guidance, demonstrated behavior, planned work and deliberate exclusions. Link existing owners instead of creating parallel definitions.
2. Ship a project-visible `docs/principles/README.md` indexed by situation, linked from normal project instructions. Place distinct guidance in concise pages in that directory and point to the established owner when it already defines the principle. Each page explains when the principle applies, the decision it changes and how to check the result. For each adopted principle, identify when it matters, the engineering choice it informs, the limits of its use, and the evidence a maintainer could inspect. Keep routine work short. A delegated worker receives a resolvable project-local pointer with its task and authority boundary.
3. Use the existing progress or review record when the principle changes a consequential decision. Identify the choice and observed evidence. A missing or unread source is reported as such. A name, citation count or assertion of compliance cannot establish a result.
4. Keep project-wide engineering references under docs/principles. Link them from project and agent workflows. Use ordinary documentation validation there and the existing role rules for docs/agents. Remove the candidate-only role exceptions and preserve project-owned material during install and upgrade.
5. Exercise safe retry through a supported Wavefoundry operation in an isolated target. Choose an operation with a durable write and safe interruption boundary. Use the caller-visible and persistent outcomes as the oracle. Record whether entering instructions already produce the same behavior. Treat a discovered production defect as separate work.

## Scope

The root AGENTS.md links the installed index. Seed 050 provisions missing pages during install. Upgrade reconciles the changed guidance with project-authored content. Implementer owns generic instructions, short canonical reference material where needed, and the corresponding self-hosted instructions. QA owns disposable matched cases. Independent reviewers inspect the recorded outcomes and target delivery. Preserve the four seed-050 defaults, operator gates and target customizations. Wave 24vco owns changes to ownership, authorization and new-comment guidance. Wave 24v4c owns the workflow measurement procedure. No new public command, approval lane, enforcement service or language-specific ruleset is proposed.

## Acceptance Criteria

- [x] AC-1: Through ordinary freshly installed instructions, both a coordinator and a separately briefed worker can find the applicable source and explain the consequential choice it supports. A routine control completes without a principle checklist. A broken pointer or a claim resting solely on a principle name fails.
- [x] AC-2: A reviewer exercises one real operation against a disposable target after interruption around a durable effect. It checks that an authorized retry reaches the expected state once, that a genuinely distinct request still works, and that its observation would detect a missing or duplicate effect. Preserve adverse or inconclusive results and distinguish defects in the trial from product behavior.
- [x] AC-3: Compare existing instructions with the proposed route using equivalent briefs and budgets. Record the choices, observed outcomes, missing evidence and unnecessary reads. Check that reference pages pass ordinary validation and malformed role documents elsewhere still fail their metadata checks. Verify the index and its local links in a fresh installation, account for every upstream principle, and preserve customized index and page content on the supported upgrade path. A maintainer can trace all 24 inventory decisions to an owner or a reason for exclusion without treating the inventory as installed instructions.

## Tasks

- [x] Inspect current owners and the installed instructions. Record the baseline and freeze an ordinary task, matched interruption cases and a routine control.
- [x] Implement concise routing and explicit worker handoff. Compare with direct role guidance on the same tasks. Keep the simpler route when both are equally effective.
- [x] Verify installed and customized targets, independently replay the consequential observation and record what improved or was already effective.

## Agent Execution Graph

QA freezes the cases before the guidance edit. The implementer reconciles the routes. Independent QA and docs-contract reviewers verify the observed decisions and installed paths.

## Serialization Points

- `.wavefoundry/framework/seeds/050-agent-entry-surface-bootstrap.prompt.md`, `.wavefoundry/framework/seeds/180-implement-spec.prompt.md`, `.wavefoundry/framework/docs/`
- `docs/prompts/implement-wave.prompt.md`, `.wavefoundry/framework/install/lifecycle-prompts/implement-wave.prompt.md`

- `docs/principles/`

- `.wavefoundry/framework/docs/principles/`, `.wavefoundry/framework/seeds/160-upgrade-wavefoundry.prompt.md`, `docs/prompts/upgrade-wavefoundry.prompt.md`

- `.wavefoundry/framework/scripts/wave_lint_lib/wave_validators.py`, `.wavefoundry/framework/scripts/upgrade_extensions.py`, `.wavefoundry/framework/scripts/tests/test_docs_lint.py`, `.wavefoundry/framework/scripts/tests/test_upgrade_wavefoundry.py`

## Affected Architecture Docs

N/A. The planned behavior concerns how installed agents find and apply guidance. The production operation serves as a verification target.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Exercise discovery and transfer to a fresh worker. |
| AC-2 | required | Establish an engineering consequence. |
| AC-3 | required | Establish scope, delivery and comparative limits. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-11-30 | Seed 050 contains four general principles. Prior wave 24v4g exercised interrupted writes in a SQLite fixture and recorded its limits. | Seed 050 and the linked arc inventory |

| 2026-11-30 | Operator approved a project-visible principles directory and index with distinct pages or links to existing owners. | Operator instruction and requirements 1–2 |

**Readback.** Deliver a project-local principles index, distinct guidance where useful and links to existing owners. Verify discovery by coordinator and fresh worker, customized upgrade preservation, and the observable effect of retrying Pause. Keep unrelated production repair separate.

**Previous layout.** The three criteria were exercised on the installed and upgraded targets. The wave checkpoint and [trial evidence](evidence/result.md) identify the current verdicts and outstanding product issue.

**2026-12-01 operator amendment.** Move the newly proposed project references from the agent directory to docs/principles before release, remove the associated product exceptions, and recheck the fresh install and customized upgrade. Earlier delivery results describe the original candidate.

**Final delivery.** The installed coordinator and its independently briefed worker both read the relocated guide. Ordinary upgrades exercised the customized index, companion page, and renamed prompt. The 29 links resolved in both layouts. See [final trials](evidence/result.md) and [upgrade verification](evidence/principle-map.md).

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-11-30 | Deliver selective routing through existing workflows and compare against direct role guidance. | Planner choice based on the operator’s interest in how principles reach agents. A fresh worker and a routine control distinguish practical value from extra reading. | Importing 24 public skills adds discovery work for the operator. Copying every rule into every role creates multiple owners. |

## Risks

A case that names the principle in its brief cannot test discovery. A fresh worker may lack the coordinator’s prior context. Verify using ordinary briefs and the files actually available to each worker. Respect explicit holds even when an upstream autonomy principle recommends continuing.

## Session Handoff

Prepare this planned wave before implementation. Coordinate changes to shared prompts with wave 24vco and capture the baseline at the entering revision.
