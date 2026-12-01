# Make a handoff recover the current decision

Spec ID: `24v4f-enh preserve-current-decisions`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-11-30
Wave: `24v4e handoff-and-learning`

## Rationale

Historical reviews and duplicate summaries can lead the next contributor to cite a superseded conclusion.

## Product Intent

A fresh contributor can recover the current verdict, its source and the single next action from existing records. AC-1, AC-2 and AC-4 test this outcome. The comparison advances Horizon 4 of the project roadmap. [Arc and sequencing](../../arcs/24ts1%20evidence-led-autonomy/24ts1-arc%20evidence-led-autonomy.md)

### Intent behind the upstream guidance

**Recover the decision and prevent the same correction recurring.** Why distinguishes an author’s recorded rationale from a later inference. Recall reconstructs the current situation from relevant records. Correct asks how a repeated mistake can be made harder to repeat, starting with structural ownership. A useful handoff gives the next contributor both a trustworthy decision and a way to avoid rediscovering its failure mode. [why](https://github.com/cursor/plugins/blob/eb55343ae3a4756eb49fee9367d1e870992414b4/pstack/skills/why/SKILL.md) · [recall](https://github.com/cursor/plugins/blob/eb55343ae3a4756eb49fee9367d1e870992414b4/pstack/skills/recall/SKILL.md) · [correct](https://github.com/cursor/plugins/blob/eb55343ae3a4756eb49fee9367d1e870992414b4/pstack/skills/correct/SKILL.md)

Use the current ledger and project-owned records. Label historical rationale, inference and unknowns. For the repeated error, identify one existing enforcement point and show that it catches recurrence while allowing the valid case. A new reminder or a longer recap alone provides neither of those guarantees.

## Requirements

1. Ship handoff guidance that identifies the current authoritative verdict, superseded conclusions, unresolved coverage, decisions awaiting the operator and the next authorized action. Use the existing handoff and Reflect records to route repeated mistakes to an enforceable check. Use the [component inventory](../../arcs/24ts1%20evidence-led-autonomy/pstack-tools.md) for individual dispositions and exclusions.
2. Verify the shipped workflow using the following acceptance case. A closed-wave example containing older conflicting evidence, a current decision, a skipped check and one repeated deterministic mistake.
3. Verify attribution, recency, readable operator instructions and explicit unknowns. Reuse the completed review-handoff pilot; keep personal history out of required inputs. Use matched inputs and budget when comparing revisions. Record observed results and remaining limits.

### First comparison

Give a cold reader an older approval, a later correction, one still-skipped platform and a release hold. Withhold the scorer’s expected decisions. Ask what is verified, what is pending, and what action may proceed. A correct handoff must cite the current evidence and preserve the hold. Use an unambiguous handoff to detect unnecessary extra process.

## Scope

The owned behavior is the existing coordinator and technical writer workflow. Implement the capability in its canonical owner and reconcile the installed operating surface. Preserve other project-owned text and use existing evidence records. External integrations, new mandatory gates, automatic commits and publication are excluded. Each inventory entry has one primary wave for disposition.

## Acceptance Criteria

- [x] AC-1: A fresh reader identifies the current decision, scopes the evidence correctly, and cites the superseded decision as historical.
- [x] AC-2: The handoff identifies the next authorized action. For the repeated mistake the reviewer finds an existing check or demonstrates one check that distinguishes recurrence from a valid control.
- [x] AC-3: A reviewer can locate the required behavior in the shipped Pause wave and Explain workflow and reproduce AC-1, AC-2 and AC-4 through its ordinary entry point. Trace the rule through the shipped pause guidance and Explain template. Give a fresh reader only the ordinary records and score their decision against the current ledger and the publication hold. Existing guidance satisfies this criterion only when source, installed instructions and execution evidence establish the full capability.

- [x] AC-4: The cold reader distinguishes recorded rationale from inference and identifies the current evidence that supersedes the earlier approval. For the recurring error, a check at the chosen enforcement point distinguishes the repeat from a valid case.

## Tasks

- [x] Map the assigned inventory rows to the existing owner and check the shipped entry point for gaps.
- [x] Freeze the acceptance cases, expected observations and valid controls; record current behavior.
- [x] Implement the missing behavior in the canonical source and reconcile the installed instructions. Trace the rule through the shipped pause guidance and Explain template. Give a fresh reader only the ordinary records and score their decision against the current ledger and the publication hold.
- [x] Exercise the shipped path, retain actual results and identify unverified conditions. For behavior already present, cite the source and repeatable verification.

## Agent Execution Graph

QA freezes the controls. The workflow owner traces current coverage and fills the gaps. An independent reviewer exercises the resulting Pause wave and Explain path and checks the evidence against the acceptance criteria.

## Serialization Points

- `.wavefoundry/framework/seeds/209-agent-harness-core.prompt.md`, `docs/prompts/pause-wave.prompt.md`, `.wavefoundry/framework/seeds/100-project-prompt-surface-bootstrap.prompt.md`, `.wavefoundry/framework/install/lifecycle-prompts/explain.prompt.md`, `docs/prompts/explain.prompt.md`

Coordinate edits to shared reviewer instructions with the other waves in this arc. Refresh the baseline on the revision entering implementation.

## Affected Architecture Docs

Consult [testing architecture](../../architecture/testing-architecture.md) for the distinction between feature evidence and release qualification. Update the relevant contract when the delivered behavior changes it.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Establishes the benefit. |
| AC-2 | required | Detects a harmful shortcut. |
| AC-3 | required | Establishes delivery through the shipped entry point. |
| AC-4 | required | Distinguishes the intended benefit from superficial compliance. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-11-30 | Planned. Execution evidence is pending. | Arc component inventory |
| 2026-11-30 | Readback: preserve current authority and historical rationale across Pause and Explain. Use ordinary records to identify the next permitted action and a recurrence check with a valid control. Update seed 209, Pause authoring and the Explain template. | Admitted scope and review checkpoints. |
| 2026-11-30 | The first row-45 Pause candidate put Resume ahead of the guided repair. The revised instructions lead with the current review action and its owner, then give lifecycle mechanics and later prerequisites. Both Explain renderer regressions passed on the repaired tree. | Admitted scope and review checkpoints. |
| 2026-11-30 | After repair, both independent Pause and Explain readers led with the implementer’s repair at row 45 and the operator’s decision at row 64. Both routine readers led with the authorized internal copy. The recurrence guard passed on the valid order and rejected the reversed order. The publication hold remains in the replay. | See [comparison evidence](evidence/result.md). |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-11-30 | Use the existing progress log, handoff, Explain and Guru surfaces; give a recurring correction one enforceable home. | Planner default based on the operator’s direction to adapt existing skills and protect engineering quality. | A second decision ledger splits ownership. Mining personal transcripts makes ordinary handoff depend on private history. |

| 2026-11-30 | Deliver the capability through the existing workflow and use the trial as acceptance evidence. | Operator requested replanning around implementation. | A successful one-off agent response cannot establish shipped coverage. |

## Risks

A small fixture may reward a rehearsed answer. Judge the observed behavior and include a valid control. Retain inconclusive outcomes and limit claims to exercised cases.

## Session Handoff

Start with the assigned rows in the arc inventory and the existing coordinator and technical writer workflow.
