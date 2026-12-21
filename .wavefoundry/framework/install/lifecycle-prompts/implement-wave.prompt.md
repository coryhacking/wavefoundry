# Implement Wave

Owner: Engineering
Status: active
Last verified: {{generated_at}}

Shortcut: **`Implement wave`**

## Host-neutral orchestration

Follow `.wavefoundry/framework/seeds/180-implement-spec.prompt.md` **Host-neutral orchestration** across the lifecycle. Choose models and reasoning effort per implementation or verification task; accept changes only after coordinator integration checks. Use only available host capabilities; sequential implementation does not satisfy required independent review.

For a consequential engineering decision, use the project’s `docs/principles/README.md` to find the relevant page or established owner. Give a delegated worker that exact project-relative path, its assigned decision, allowed work and expected observation. The worker opens the source and reports its choice and evidence. If the source cannot be read, identify the missing evidence. Keep settled work on its ordinary path.

### While an operator decision is pending

Ask once. Explain what happened, which work depends on the answer and what you can still do. Give each feasible choice and its material consequence. Recommend one and name the evidence or assumption behind it. In that same message, identify any explicit hold that survives either choice and who or what can release it. For simple approval, ask one short question with its consequence.

Continue authorized independent work. Give each delegated check an owner, a specific input and an observable finish condition. Keep any publication or other explicit hold in force. Use the existing Progress Log or handoff to record the unanswered question, dependent work, owner, assignment handle, last observation and result reference when available.

On restart or retry, check that record against the live assignment or its result for the same input. Follow the existing worker or reuse the verified result. If ownership is uncertain, checkpoint the uncertainty before any new dispatch. When all remaining work depends on the answer, checkpoint the missing evidence and stop. Resume when the decision or relevant evidence arrives.

## Purpose

Open a readied wave and execute all admitted changes through a focused
implement and verify loop, then hand the completed evidence to `Review wave`.

## Readiness handoff

Before the first code edit, confirm `Prepare wave` completed and its current
typed readiness approval is recorded. Prepare owns the failure-first critique
and packet-completeness decision; implementation does not repeat that review.

**Before the first implementation edit**, check whether the operator has seen the `wf-explain` walkthrough of this reviewed revision. Reuse visible coverage, explain only material changes, or give a concise recap if the earlier account is unavailable. Keep the readback for each change.

**Readback before editing:**

Before the first implementation edit for each admitted work item, record a concise `Readback:` in its existing Progress Log and surface its substance to the operator: intended behavior, relevant ACs, important scope boundary, and expected affected files. Include one before/after example for nontrivial behavior changes; keep clear tasks brief. Briefly relate the chosen work to Product Intent (or the shared Objective); name how the mechanism serves the intended outcome. Intent does not authorize broader scope or silent contract changes: preserve existing requirement-amendment, re-Prepare and operator-authorization rules.

Correct an agent-only misreading directly from the established requirement. Route an actual contract contradiction or missing consequential decision back to planning under existing escalation rules, pausing only dependent work. A readback correction is not automatically Level 3 and adds no second approval. Refresh only materially changed understanding after scope changes or handoff; do not repeat an unchanged readback or create another artifact.

## When two repairs share a premise

If two repairs leave the same consumer failure and both rely on the same assumption, pause the next edit that depends on it. Before probing, record the assumption and the observation that would disprove it in the existing Progress Log. Choose the smallest authorized check that distinguishes the explanations. For example, inspect what input the failing consumer actually used.

If the observation contradicts the assumption, revise the diagnosis and repair the cause within scope. If it supports the assumption, use the evidence to choose the next bounded step. Verify any repair through the original consumer, preserving its contract and relevant controls. Record the observation and outcome. If the check is unsafe, unavailable or inconclusive, checkpoint what is missing and hold the dependent work.

When independent evidence shows a transient condition has cleared, use the existing retry allowance and verify the original operation. A repeated error alone grants no extra attempts or authority.

## Execution

1. Use repository-native navigation and the Wavefoundry code tools to identify
   ownership, callers, and established patterns before editing.
2. Implement only admitted scope and preserve unrelated working-tree changes.
3. Update AC and task checkboxes as evidence is produced. When one change
   finishes before the others, `wf_close_spec(wave_id, spec_id, mode)`
   closes it to `complete` (dry-run first) and moves the dependents whose
   `Depends On:` names it to `ready`; the wave stays open and `Close wave`
   remains the only wave close.
4. Run focused tests after each bounded repair and the canonical project suite
   before delivery review.
5. Record findings when discovered during an exceptional named checkpoint or
   the later delivery review, record `repair_start` before mutation,
   repair immediately, and reverify in the currently open partial repair cycle.
   Advancing a cycle number is chronology, not a reason to delay the repair or
   summon another council.
6. Re-prepare only when scope, required contracts, architecture ownership,
   trust boundaries, or readiness semantics materially change.
7. When a choice or discovery occurs, record in the affected spec what the next
   engineer needs that the diff and tests cannot reliably show. Follow seed
   180's **Rationale for the next engineer** for what belongs in
   `## Decision Log` and `## Progress Log`. A routine fix needs only its
   ordinary completion entry. Seed 180's **Retrospective on rationale records**
   sets the later review of this guidance.

## When the Wavefoundry MCP is attached

Before the first edit, call `memory_brief(context='pre_implementation', targets=[...])` for the files in scope. At completion, run full `wf_validate_docs` and resolve its findings. Delegate code work through a role-typed agent or carry the MCP-first navigation directive in the worker's prompt, checking its actual tools and allowlist.

Without MCP, follow the repository's documented navigation and validation fallbacks.

Follow seed 180's **Wave orchestration contract → Allocation** for implementation lane selection on every host.

`wf_implement_wave` checks and consumes current readiness authority; it does not call Prepare automatically. If readiness is missing or stale, follow the returned Prepare/review remedy before source edits.

## Completion

**After verification passes**, automatically start or resume **Review wave**. Pass the current wave’s full ID to `wf_review_wave(wave_id="<full wave ID>", phase="implementation")` and follow its current actions without waiting for another request. First perform the configured implementation assessment and keep it private through independent first judgments. Reuse current approvals. Use fresh independent reviewers for outstanding lanes under the applicable policy. If review is disabled, say so and explain the verified result without claiming independent approval.

Honor an explicit implementation-only request or handoff to another host. For a hold, failed check, stale readiness, unavailable reviewer or unresolved decision, report the evidence, pending work, owner and next action. Resolve authorized work within scope. Follow the existing repair limits and independent reverification rules. Give the delivery walkthrough with the verdict and stop for operator signoff unless the next action is already authorized.

Keep routine briefings, per-seat reports, probe captures, source baselines and green logs in task context or the lifecycle-reported disposable work area. Consolidate final outcomes and evidence in the existing wave/change records under seed 209's Review Artifact Discipline; preserve cited and unique proof, explaining retained exceptions inline in `wave.md`.

Consume successful typed-write continuation actions and confirm current readiness/delivery authority without repeating unchanged review or list calls. Finish material verification-input edits before the canonical suite; validated routine ledger/projection updates and normalized progress/status/completion may continue under seed 209's Continuation And Qualification Discipline. Use Progress Log during a run; the standalone session handoff and other documentation outside the wave under test may also change during it, as seed 209 describes. Routine recording alone does not require another suite or reviewer cycle; reuse only a successful receipt matching current inputs. Required lanes, focused independent repair review and final full docs validation remain unchanged. An operator-authorized close uses one canonical mutation; dry-run resolves uncertain checks and is not a compulsory extra gate.

Implementation is complete only when the admitted behavior, docs, tests, and
review evidence agree. It does not authorize commit, release, or wave closure.

## Disposable work

Use the lifecycle-reported `.wavefoundry/work/<wave-id>/`, keyed by the resolved unique prefix, for shared temporary work; include the path and availability notices in coordinator briefs. Follow seed 180’s **Disposable work** and seed 209’s **Review Artifact Discipline**. Reads and dry-runs create nothing; unavailable work is advisory and existing host permissions apply.

Write every file you create for a wave, including coordinator briefs, logs, captured test output and build output, inside that wave's own work folder, in a child folder when that helps; never write a file directly in `.wavefoundry/work/`. Before the wave exists, keep the content in task context until a lifecycle call reports the work area. `wf_audit` and close report files and links left directly in the work root as the advisory `work_root_loose_files`. If you wrote such a file for a wave, move it into that wave's folder while the wave is open, or delete it. Leave any other loose file in place, including one you are not sure you wrote (a name that starts with a wave id does not prove who wrote it), and report it to the operator, who decides. Never move a file you did not write into a wave's folder: close removes that folder with everything in it.
