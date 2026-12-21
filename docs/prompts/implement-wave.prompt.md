# Implement Wave

Owner: Engineering
Status: active
Last verified: 2026-12-20

Shortcut: **`Implement wave`**

## Host-neutral orchestration

Follow `.wavefoundry/framework/seeds/180-implement-spec.prompt.md` **Host-neutral orchestration** across the lifecycle. Choose models and reasoning effort per implementation or verification task; accept changes only after coordinator integration checks. Use only available host capabilities; sequential implementation does not satisfy required independent review.

For a consequential engineering decision, use the project’s `docs/principles/README.md` to find the relevant page or established owner. Give a delegated worker that exact project-relative path, its assigned decision, allowed work and expected observation. The worker opens the source and reports its choice and evidence. If the source cannot be read, identify the missing evidence. Keep settled work on its ordinary path.

### While an operator decision is pending

Ask once. Explain what happened, which work depends on the answer and what you can still do. Give each feasible choice and its material consequence. Recommend one and name the evidence or assumption behind it. In that same message, identify any explicit hold that survives either choice and who or what can release it. For simple approval, ask one short question with its consequence.

Continue authorized independent work. Give each delegated check an owner, a specific input and an observable finish condition. Keep any publication or other explicit hold in force. Use the existing Progress Log or handoff to record the unanswered question, dependent work, owner, assignment handle, last observation and result reference when available.

On restart or retry, check that record against the live assignment or its result for the same input. Follow the existing worker or reuse the verified result. If ownership is uncertain, checkpoint the uncertainty before any new dispatch. When all remaining work depends on the answer, checkpoint the missing evidence and stop. Resume when the decision or relevant evidence arrives.

## Purpose and readiness

Implement the admitted changes, then hand the evidence to **Review wave**. **Prepare wave** must have passed; declared review-enabled waves in ordinary review require the typed `council-readiness` approval on the current receipt. An eligible operator-selected small change requires current independent code-reviewer readiness approval. Legacy prose-verdict and review-disabled behavior are preserved. Implementation consumes that authority without repeating the critique.

Activation enforces the single-OPEN invariant: pause any other OPEN wave in the same configured activation scope before `wf_implement_wave` opens this readied wave.

**Structural workarounds.** When the only local fix to a compiler, borrow-checker or type-checker error is a structural workaround, stop and report the ownership or type conflict to the coordinator. With no coordinator, record the conflict in the spec and resolve it within admitted scope; ask the operator only when the fix leaves that scope. This adds no approval or gate and preserves the existing operator decision for deviation from a dominant pattern.

**Before the first implementation edit**, check whether the operator has seen the `wf-explain` walkthrough of this reviewed revision. Reuse visible coverage, explain only material changes, or give a concise recap if the earlier account is unavailable. Keep the readback for each change.

**Readback before editing:**

Before the first implementation edit for each admitted work item, record a concise `Readback:` in its existing Progress Log and surface its substance to the operator: intended behavior, relevant ACs, important scope boundary, and expected affected files. Include one before/after example for nontrivial behavior changes; keep clear tasks brief. Briefly relate the chosen work to Product Intent (or the shared Objective); name how the mechanism serves the intended outcome. Intent does not authorize broader scope or silent contract changes: preserve existing requirement-amendment, re-Prepare and operator-authorization rules.

Correct an agent-only misreading directly from the established requirement. Route an actual contract contradiction or missing consequential decision back to planning under existing escalation rules, pausing only dependent work. A readback correction is not automatically Level 3 and adds no second approval. Refresh only materially changed understanding after scope changes or handoff; do not repeat an unchanged readback or create another artifact.

## When two repairs share a premise

If two repairs leave the same consumer failure and both rely on the same assumption, pause the next edit that depends on it. Before probing, record the assumption and the observation that would disprove it in the existing Progress Log. Choose the smallest authorized check that distinguishes the explanations. For example, inspect what input the failing consumer actually used.

If the observation contradicts the assumption, revise the diagnosis and repair the cause within scope. If it supports the assumption, use the evidence to choose the next bounded step. Verify any repair through the original consumer, preserving its contract and relevant controls. Record the observation and outcome. If the check is unsafe, unavailable or inconclusive, checkpoint what is missing and hold the dependent work.

When independent evidence shows a transient condition has cleared, use the existing retry allowance and verify the original operation. A repeated error alone grants no extra attempts or authority.

## Execution

1. Orient per change with the code tools and the tool's `retrieval_posture` directive; follow seed 180's exploration contract and its unavailable-MCP fallback.
2. Follow seed 180's ReAct execution model; implement admitted scope only, follow `docs/repo-profile.json` `code_patterns`, and mark each completed AC and task in the completing pass with `wf_mark_ac` and `wf_mark_task`. When one change finishes before the others, `wf_close_spec(wave_id, spec_id, mode)` closes it to `complete` (dry-run first) and moves the dependents whose `Depends On:` names it to `ready`; the wave stays open and `Close wave` remains the only wave close.
3. Follow seed 180's **Wave orchestration contract → Allocation** and **Host-neutral orchestration** for lane selection and delegated work (`frontend-developer` for UI; `data-engineer` only where seed 050's database evidence renders that role).
4. Run focused tests per change and the canonical suite before delivery review; verify that the change addresses the stated problem.
5. Follow seed 209's typed authoring contract: the coordinator is the writing hand; record `repair_start` before mutation and obtain distinct fresh reverification, treating `recommended_fix` as a hypothesis to re-derive from the code.
6. When a choice or discovery occurs, record in the affected spec what the next engineer needs that the diff and tests cannot reliably show. Follow seed 180's **Rationale for the next engineer** for what belongs in `## Decision Log` and `## Progress Log`. A routine fix needs only its ordinary completion entry. Seed 180's **Retrospective on rationale records** sets the later review of this guidance.

- **Landing rule for guards** (seed 180/209, wave `1wuju`): a guard, validator member, carve-out, or tuning constant is landed only when a named test fails with it deleted or loosened; record the mutant and the failing test in the spec's Progress Log before requesting review. A pin that passes for an unrelated reason is not a pin.
- **External blockers** (seed 209): when a gate is blocked by an artifact this wave does not own, present the exact fix and a yes/no decision to the operator in the same message that reports the block.

## Framework Script Changes

After framework script changes, run `python3 .wavefoundry/framework/scripts/run_tests.py`.

At every completion boundary, run full **`wf_validate_docs`** with MCP attached; use **`wf_garden_docs`** when metadata needs refresh. Without MCP, use `wf docs-gardener && wf docs-lint`. Fix failures before declaring implementation complete.

## Agent Memory Briefing

Before the first edit, call `memory_brief(context='pre_implementation', targets=[...])` with the files in scope — active memory records (fragile files, prior failed attempts, operator preferences) surface as capped, cited advisories. Treat a `needs_reverification` fragile-file advisory as a prompt to re-check the concern against current code before editing. `wf_prepare_wave` responses carry the same advisories for the admitted change set. Absence of records is not absence of risk.

`wf_implement_wave` checks and consumes current readiness authority; it does not call Prepare automatically. If readiness is missing or stale, follow the returned Prepare/review remedy before source edits.

## Completion

**After verification passes**, automatically start or resume **Review wave**. Pass the current wave’s full ID to `wf_review_wave(wave_id="<full wave ID>", phase="implementation")` and follow its current actions without waiting for another request. First perform the configured implementation assessment and keep it private through independent first judgments. Reuse current approvals. Use fresh independent reviewers for outstanding lanes under the applicable policy. If review is disabled, say so and explain the verified result without claiming independent approval.

Honor an explicit implementation-only request or handoff to another host. For a hold, failed check, stale readiness, unavailable reviewer or unresolved decision, report the evidence, pending work, owner and next action. Resolve authorized work within scope. Follow the existing repair limits and independent reverification rules. Give the delivery walkthrough with the verdict and stop for operator signoff unless the next action is already authorized.

Keep routine briefings, per-seat reports, probe captures, source baselines and green logs in task context or the lifecycle-reported disposable work area. Consolidate final outcomes and evidence in the existing wave/change records under seed 209's Review Artifact Discipline; preserve cited and unique proof, explaining retained exceptions inline in `wave.md`.

Consume successful typed-write continuation actions and confirm current readiness/delivery authority without repeating unchanged review or list calls. Finish material verification-input edits before the canonical suite; validated routine ledger/projection updates and normalized progress/status/completion may continue under seed 209's Continuation And Qualification Discipline. Use Progress Log during a run; the standalone session handoff and other documentation outside the wave under test may also change during it, as seed 209 describes. Routine recording alone does not require another suite or reviewer cycle; reuse only a successful receipt matching current inputs. Required lanes, focused independent repair review and final full docs validation remain unchanged. An operator-authorized close uses one canonical mutation; dry-run resolves uncertain checks and is not a compulsory extra gate.

Implementation is complete only when the admitted behavior, docs, tests, and review evidence agree. It does not authorize commit, release, or wave closure.

<!-- wavefoundry:review-policy:begin -->
## Review-policy implementation

At implementation completion before review, read the current `docs/workflow-config.json`.
Run **Implementation** and **Report** under **Honest assessment pilot** in
seed 180 (`.wavefoundry/framework/seeds/180-*.prompt.md`) only if
`honest_account_check` is the JSON boolean `true`.
Otherwise skip the pilot without a note or question.

Prepare Wave is the single readiness authority. Implementation consumes the
current shared delivery evaluator and never recreates a separate readiness
review gate.

Record test observations, repair progress, evidence locations, retries and
completion notes in the canonical `## Progress Log`. For session continuity,
use the standalone `docs/agents/session-handoff.md`. Leave the spec's `## Session Handoff` unchanged
during routine updates. Editing that section can invalidate readiness approval.
Keep weighed plan choices and material decisions in `## Decision Log`. Before or with
narration, amend the owning digested section for a change to scope, requirements,
acceptance, task meaning, priority, review targets or authority; the log may link
or summarize that edit, never substitute for it. Follow the existing re-Prepare
and affected readiness approval rules. Legitimate material decision receipt
rotation is intentional.

For example, "Reran tests on Windows; repair passed" belongs in Progress Log.
Changing who may approve a release artifact amends Requirements and any owning
review targets or authority section, with a weighed design choice in Decision
Log when needed. Guidance and existing review enforce authoring discipline;
they do not automatically discover semantic amendments hidden only in narration.
Use the canonical heading; unsupported or ambiguous Progress Log headings may
remain digested.

### Codex patch-write instructions

Treat `apply_patch` as a write regardless of wrapper spelling, including
`tools.apply_patch` inside `functions.exec`. Before invoking a patch, establish
all intended write paths from `*** Add File:`, `*** Update File:`,
`*** Delete File:` and `*** Move to:` headers. A move writes both the Update
source and Move-to destination; inspect and authorize both paths. For example,
`*** Update File: src/old.py` followed by `*** Move to: src/new.py` requires
both `src/old.py` and `src/new.py` to pass the existing stage gate and applicable
approval policy. Add and Delete destinations require the same checks.

Honor the repository stage gate and existing seed/framework approval policy
before invocation, including `seed_edit_allowed` and `framework_edit_allowed`
where applicable. Stop when intended write paths cannot be established. A patch
executed through a shell remains a write under these instructions.

This guidance reaches the profile-resolved Implement wave prompt through its
existing managed policy region and the `wf-implement-wave` skill pointer. It is
workflow-scoped instruction delivery, without native Codex enforcement or proof
of agent adherence. It does not automatically refresh existing root AGENTS,
universal startup instructions or single-change workflows.
<!-- wavefoundry:review-policy:end -->

## Distribution activation scope

Repository-wide single-OPEN activation is the default. Distributions may set `record_paths.OPEN_CONTAINER_SCOPE = "parent"` only with `NESTED = True`: each canonical immediate parent of a wave directory has one OPEN slot, and direct children share the waves root. Prepare activation, Implement and Reopen share this guard; repository publication and lifecycle locks remain global. When several waves are OPEN, implicit current-wave selection reports ambiguity and requires an explicit ID; it never selects the first parent or falls back to a planned wave.

## Disposable work

Use the lifecycle-reported `.wavefoundry/work/<wave-id>/`, keyed by the resolved unique prefix, for shared temporary work; include the path and availability notices in coordinator briefs. Follow seed 180’s **Disposable work** and seed 209’s **Review Artifact Discipline**. Reads and dry-runs create nothing; unavailable work is advisory and existing host permissions apply.

Write every file you create for a wave, including coordinator briefs, logs, captured test output and build output, inside that wave's own work folder, in a child folder when that helps; never write a file directly in `.wavefoundry/work/`. Before the wave exists, keep the content in task context until a lifecycle call reports the work area. `wf_audit` and close report files and links left directly in the work root as the advisory `work_root_loose_files`. If you wrote such a file for a wave, move it into that wave's folder while the wave is open, or delete it. Leave any other loose file in place, including one you are not sure you wrote (a name that starts with a wave id does not prove who wrote it), and report it to the operator, who decides. Never move a file you did not write into a wave's folder: close removes that folder with everything in it.
