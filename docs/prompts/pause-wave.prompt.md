# Pause Wave

Owner: Engineering
Status: active
Last verified: 2026-11-30

Shortcut: **`Pause wave`**

## Host-neutral orchestration

Follow `.wavefoundry/framework/seeds/180-implement-spec.prompt.md` **Host-neutral orchestration** across the lifecycle. Record scope and ACs, revision or tree fingerprint, changed paths, commands/results, unresolved findings and next action in the existing handoff and wave records. The receiving context checks the current tree before resuming. Use only available host capabilities; sequential implementation does not satisfy required independent review.

## Purpose

Pause a wave to hand off unfinished work or to queue a reviewed delivery for operator closure. Both uses free the OPEN slot so the team can implement the next prepared wave. Teams can plan, admit and prepare other waves while one is open.

Follow seed 209’s **Recover the current decision** when writing the handoff. Cite the ledger entry or correction that governs now, the evidence it covers and the next authorized action. Preserve skipped checks and any operator hold. Lead with the current guided review action and its owner when the ledger establishes one. If the remaining decision belongs to the operator, say so. Put resume mechanics, optional parallel work and later close prerequisites after that action. When a deterministic error recurs, use the existing Reflect record to locate a check that rejects the recurrence and permits the valid case.

## Steps

1. Run `wf_pause_wave(wave_id=..., mode='create')`. This:
   - Transitions wave.md `Status: active` → `Status: paused` (idempotent on already-paused; advisory diagnostic when the wave is not active).
   - Writes a session-handoff entry to `docs/agents/session-handoff.md`.
   - Returns `data.status_transition: {"from": ..., "to": ...}` so you can see what changed.
2. Update `docs/agents/session-handoff.md` with a standardized structure beyond what `wf_pause_wave` recorded. Write each section in complete sentences, as `.wavefoundry/framework/docs/writing-guide.md` directs. Use these labeled sections:
   - **Done** — changes/tasks completed this session
   - **Next** — ordered next actions
   - **Files touched** — key files modified
   - **Test state** — passing/failing/untested at pause time
   - **Open questions / Deferred decisions** — unresolved intent that doesn't belong in a spec but must survive the context reset
   - Blockers (if any)
3. Update wave record progress log with current state.
4. Commit the handoff artifact (operator-owned commit).

## Dry-Run Preview

`wf_pause_wave(..., mode='dry_run')` reports the intended `status_transition` without writing anything. Use this to preview the effect before committing.

## Status Transition Semantics

| Current status | After `wf_pause_wave(mode='create')` | Handoff written? | Diagnostic                      |
| -------------- | --------------------------------- | ---------------- | ------------------------------- |
| `active` / `implementing` | `paused`               | yes              | none                            |
| `paused`       | `paused` (no-op)                  | yes              | none                            |
| `planned` / other | unchanged                      | yes              | `pause_on_non_active_wave` (advisory) |

## Resume Instructions

At next session start, read `docs/agents/session-handoff.md` and the wave record at `docs/waves/<wave-id>/wave.md` before taking any action. To transition the paused wave back to `active`, run `wf_prepare_wave(wave_id=..., mode='create')` on it (resume is an activation). The single-OPEN guard will block this if any other wave is currently OPEN (`active`/`implementing`); pause that one first.

## Work on the next wave

After implementation and delivery review, pause the wave by ID. Record what the reviewers verified and what the operator still needs to decide. Discovery and the dashboard show **Awaiting closure** when the delivery evidence is current and the admitted work is settled. The stored status stays `paused`. Other paused waves offer **Resume**. If later edits invalidate the delivery evidence, resume the affected work and review it again.

For example, after reviewing wave A, request “Pause wave A and implement prepared wave B.” When the operator is ready, “Close wave A” runs the ordinary closure checks while B keeps its handoff, focus and edit gates. Only the operator authorizes Close.

## What Belongs in Handoff vs Memory Records

- **Session handoff:** active blockers, next actions, temporary working-memory state
- **Memory records:** lessons, constraints, observations that survive beyond the current session (`memory_add(status='candidate', ...)`)
- **Wave record:** coordination truth, admitted changes, review checkpoints

## Memory Candidates at Pause

Alongside parking working state in the handoff, consider proposing agent memory candidates for durable lessons discovered mid-wave (`memory_add(status='candidate', ...)`) — a paused wave may resume in a different session, and typed, evidence-backed records survive where prose context does not. Optional and judgment-based; the close-time distillation checkpoint decides every candidate. Never store secrets, raw transcripts, or personal facts (docs-lint enforces this).

## Disposable work

Use the lifecycle-reported `.wavefoundry/work/<wave-id>/`, keyed by the resolved unique prefix, for shared temporary work; include the path and availability notices in coordinator briefs. Follow seed 180’s **Disposable work** and seed 209’s **Review Artifact Discipline**. Reads and dry-runs create nothing; unavailable work is advisory and existing host permissions apply. Pause retains this work; record its path in the handoff. Reopening uses a fresh owned generation after closure.

Write every file you create for a wave, including coordinator briefs, logs, captured test output and build output, inside that wave's own work folder, in a child folder when that helps; never write a file directly in `.wavefoundry/work/`. Before the wave exists, keep the content in task context until a lifecycle call reports the work area. `wf_audit` and close report files and links left directly in the work root as the advisory `work_root_loose_files`. If you wrote such a file for a wave, move it into that wave's folder while the wave is open, or delete it. Leave any other loose file in place, including one you are not sure you wrote (a name that starts with a wave id does not prove who wrote it), and report it to the operator, who decides. Never move a file you did not write into a wave's folder: close removes that folder with everything in it.
