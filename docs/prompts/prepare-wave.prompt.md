# Prepare Wave

Owner: Engineering
Status: active
Last verified: 2026-12-20

Shortcut: **`Prepare wave`** | Alias: **`Ready wave`**

## Publish the readiness receipt

On a typed wave, call `wf_prepare_wave(mode='ready')` before recording readiness approvals. If Prepare refuses before publication, follow the reported repair and retry. If it publishes a receipt and reports missing approvals, record the readiness run, review the pending specialist obligations and obtain any required council verdict against that receipt. Call `ready` again to confirm readiness. Use `create` only when you intend to open the wave.

Use `dry_run` or `evaluate` to preview the work without publishing. `review_policy.required_lanes` lists the selected specialists. `pending_readiness_lanes` lists those who still need to act. Council signoffs appear separately. When `readiness_coverage_stage` is `prospective`, publish the receipt before recording the predicted approvals. An unavailable result leaves the pending list null.

## Operator-selected small changes

Check the effective lane returned by Prepare. If the operator selected the small-change lane at admission and the change qualifies, obtain an independent code-reviewer readiness approval on the current receipt. The reviewer must inspect the intended effect, including whether an internal helper changes public behavior. Request ordinary review if that effect is public or uncertain. Follow the council steps below for ordinary review.

## Readiness after a policy narrowing

When project policy narrows, run Prepare before dispatching reviewers. In ordinary typed review, Prepare can reuse independent specialist and council evidence from the same wave after delivery Council changes from `universal` to `targeted`, project lane defaults or phase-gate requirements are removed, or those edits are combined. Check each effective obligation. A lane selected by another rule still needs coverage. If only delivery mode changed and Prepare reports every readiness obligation covered, proceed to activation with zero repeat reviews or reviewer entries. Apply the new policy at delivery.

Read `data.review_policy.readiness_coverage` for the removed lanes and the state of each surviving obligation. For reused evidence, follow `reused_approval` to the original approval and its receipt, and read the reason coverage holds on the current receipt. Request review only for pending obligations. A changed check or shared prerequisite requires fresh evidence wherever it affects the remit. Changed specs or evaluator, unknown policy differences, invalidated evidence or older receipts lacking comparison detail require fresh review. All independent gates still apply. The reuse rule covers ordinary typed readiness only.

## Host-neutral orchestration

Follow `.wavefoundry/framework/seeds/180-implement-spec.prompt.md` **Host-neutral orchestration** across the lifecycle. Choose models and reasoning effort for readiness analysis by task fit, and record the bounded work allocation in the existing wave record. Use only available host capabilities; sequential implementation does not satisfy required independent review.

## Purpose

In existing readiness and delivery reviews, ask whether meeting Requirements and ACs would establish Product Intent and the wave Objective, and whether added complexity, runtime cost or operator burden undermines that outcome. At delivery, distinguish evidenced outcomes from intended benefits; checked implementation steps alone prove neither benefit nor approval. Use the existing lanes and gates.

Prepare wave has passed cleanly; declared review-enabled waves in ordinary review require current or reused typed `council-readiness` evidence. An eligible operator-selected small change requires current independent code-reviewer readiness approval. Legacy prose-verdict and review-disabled behavior are preserved.

## Steps

For readiness, collect one assigned independent reviewer’s prediction before sharing the primer or separate answer-bearing material with that reviewer. Prefer QA when assigned. Use the two exchanges in the council-chair guidance and keep the original prediction in ordinary readiness evidence.

1. Validate that every admitted spec already lives in `docs/waves/<wave-id>/`. If an admitted doc is still staged in `docs/plans/`, repair the placement by moving it into the wave folder; if duplicate staged and wave copies exist, stop and resolve the conflict explicitly.
2. Confirm each spec is complete: Rationale, Requirements, Scope, Acceptance Criteria, Affected architecture docs.
3. Select required review lanes for each admitted change (see `docs/contributing/agent-team-workflow.md`).
4. For ordinary review, confirm `qa-reviewer` is included for any bug fix (`review_policies.require_qa_reviewer_for_bug_fixes: true`).
5. If ordinary review requires fresh council evidence, run the Wave Council readiness pass in two phases: first, the `council-chair` declares a **primer depth tier** (`lightweight` / `standard` / `full`) based on trust boundaries touched, files in scope, and change type — this sets how many stances and `primer_questions` Phase 1 produces; (1) `red-team` runs the adversarial primer (`council-adversarial-primer` mode) first in isolation at the declared depth — strongest challenge, best alternative, `primer_questions`, and an `efficacy_replay` of each change's motivating case through its mechanism; (2) fixed seats each receive the standard briefing plus the primer output and must address `strongest_challenge` and `primer_questions` and engage with the `efficacy_replay` before producing their own findings; a rotating fifth seat finds the strongest alternative path the wave did not take; `council-chair` synthesizes all outputs. On declared waves, record `council-readiness` as a typed approval event via `wf_review_event`; this typed record is the sole machine authority, and any structured `prepare-council` checkpoint is narrative only. Legacy prose waves retain the structured checkpoint compatibility gate. Call `wf_prepare_wave` again after the current typed approval is recorded (`ready` to ready without opening, or `create` to prepare and open).
6. **AC priority check:** categorize each admitted change's ACs as required / important / nice-to-have / not-this-scope; record in `## AC priority` on the spec; interrogate required and important ACs until each classification is explicitly justified. ACs admitted with the `[~]` marker (intentionally not met from the outset) are unusual but accepted — they must already carry an inline status note explaining the deferral, in the canonical `*Status: <reason>*` form, and the `## AC priority` row must still record their priority. See `.wavefoundry/framework/seeds/170-plan-spec.prompt.md` *"AC and task checkbox states — the `[~]` marker"* for the canonical convention. Note the close-time hard gate: silent `[ ]` items block `wf_close_wave`, so prepare-time AC tracking habits matter.
7. Record product-owner acknowledgment for product-impacting waves (feature changes shifting product behavior/UX/acceptance).
8. Record the readiness verdict; the wave stays **readied** (`Status: planned`). Readiness no longer flips the wave to `active` (wave 1p45l) — opening it is a separate, single-OPEN-gated step. Complete readiness with `wf_prepare_wave(mode='ready')` (readies without opening — works while another wave is OPEN) or `wf_prepare_wave(mode='create')` (prepare-and-open in one step, the common single-wave flow). Use `mode='evaluate'` as the documented read-only alias for `dry_run`.

## Bounded readiness review

After the first full readiness review, focused review is the default. Collect typed findings, perform one bounded repair pass, publish the repaired packet with `wf_prepare_wave(mode="ready")`, and run one focused verification round. Include original findings, repair diff and directly affected contracts, including unchanged context needed to detect contradictions and regressions. When the receipt requires Council, the following approval rule applies. After a substantive plan repair, each required lane and any required council record fresh readiness approvals; source/blocking lanes replay findings, other approving lanes review repair effects, and newly required lanes review their remit once. At the end of focused verification, escalate every remaining blocker to the operator, whether original or new. No further automatic repair/review round begins. Record the operator's choice and scope in `## Review Checkpoints`. Use the typed waiver action below if the operator expressly chooses to accept a named risk. Approval is not promised; this protocol never waives required-lane authority. Settlement is descriptive only. Carry wording preferences as implementation notes; never suppress a demonstrated defect. Delivery's automatic repair behavior is unchanged.

Follow `.wavefoundry/framework/seeds/215-council-chair.prompt.md` **Bounded readiness review** and **Focused readiness briefing**; seed 209 owns the readiness finding bar. Material scope or authority changes follow existing replanning/full-council rules. Review rounds are not aggregate repair-cycle numbers and do not reset the single convergence checkpoint.

## Readiness Verdict

Record a readiness verdict in the wave record `## Review Checkpoints` (e.g., `Prepare wave — readiness verdict`). The wave is ready when:
- All admitted specs are complete and wave-owned
- Any admitted-doc placement drift was repaired or explicitly resolved
- Prepare recognizes current or reused readiness evidence for every required lane
- `council-readiness` is recorded for ordinary review when `wave_review.enabled`, and the council-chair's `intent_fit` states, for each admitted change and the wave Objective, whether meeting its Requirements and ACs would establish its Product Intent, citing the measure of success and whether it can be read after release (seed 215); the typed `council-readiness` approval records that verdict as `evidence.intent_fit` (`establishes` or `partially`), and a plan that will not establish its intent is a finding, not an approval
- AC priority is recorded on each spec
- Product-owner acknowledgment is recorded (when applicable)

A clean readiness verdict confirms the wave is **admissible** and is the single pre-code review decision. The lifecycle sequence is: `Prepare wave` (failure-first critique, packet completeness, current readiness approval) → `Implement wave` → first code edit.

## Single-OPEN-Wave Rule

Only one wave may be **OPEN** (`active` or `implementing`) per configured activation scope at a time — but any number of waves may be **planned, admitted, and fully readied** in parallel. Readiness never takes the OPEN slot (wave 1p45l).

- `wf_prepare_wave(mode='ready')` records full readiness and leaves the wave **readied** (`Status: planned`); it is **not** blocked while another wave is OPEN. Ready as many waves as you like.
- The single-OPEN guard fires only at **activation** — `wf_implement_wave` (open a readied wave), `wf_reopen_wave`, and `wf_prepare_wave(mode='create')` (prepare-and-open). When another wave in the same configured activation scope is already OPEN, these return an `another_wave_active` diagnostic; recover by **pausing** the open wave, or by **readying** the target instead (`mode='ready'`) without opening it.

To open a second wave while one is OPEN, free the slot first:

1. `wf_pause_wave(wave_id='<current-open>', mode='create')` — transitions the OPEN wave to `paused` and records a session-handoff entry. (Readying another wave needs no pause.)
2. Open the target: `wf_implement_wave(wave_id='<readied-target>', mode='create')` for a readied `planned` wave, or `wf_prepare_wave(wave_id='<target>', mode='create')` to prepare-and-open in one step.

**Resume semantics:** a paused wave is resumed by `wf_prepare_wave(mode='create')` (paused → active) — an activation, so the single-OPEN guard applies; pause any other OPEN wave in the same configured activation scope first.

The `wf_current_wave` tool returns `data.waves[]` with all non-closed waves: OPEN first (active/implementing), then planned, then paused. Each entry's `next_action`: `implement_wave` (active), `prepare_wave` (planned — readies it; open later), or `resume_wave` (paused).

## Wavefoundry-Specific Review Lane Selection

For ordinary review, assign lanes at Prepare time and record them in the wave record `## Participants` section. Two tiers:

**Tier 1 — assign whenever the change type matches (most waves will have all three):**

| Trigger | Lane |
|---------|------|
| Any change to `.wavefoundry/framework/scripts/*.py` | `code-reviewer` |
| Any spec with an AC priority table | `qa-reviewer` |
| MCP tool contract, index routing, or module boundary change | `architecture-reviewer` |

**Tier 2 — assign only when specifically applicable:**

| Trigger | Lane |
|---------|------|
| Seed edit that defines a behavioral contract agents rely on | `docs-contract-reviewer` |
| Packaging, build, or VERSION change | `release-reviewer` |
| New or modified chunker/indexer hot paths, per-file loops, or regex scan patterns | `performance-reviewer` |
| New file-access tools, path argument from MCP caller, `re.compile` with user input, or write-path constraint on a read-only tool | `security-reviewer` |

**Ordinary review policy:** `qa-reviewer` is required for bug fixes (`review_policies.require_qa_reviewer_for_bug_fixes: true`).

When the current receipt requires readiness Council, `red-team` always runs first as the adversarial primer (Phase 1) before any other seat. The fixed Phase 2 seats are `architecture-reviewer`, `security-reviewer`, `qa-reviewer`, and `reality-checker` — each receives the red-team primer and must engage with it. The fifth seat rotates from the admitted wave evidence: prefer `docs-contract-reviewer` for seed/prompt/contract work, `performance-reviewer` for indexing/search/hot-path work, `release-reviewer` for packaging/distribution work, or an applicable persona when operator-facing acceptance is central.

**Do not assign** legacy factor lanes (`factor-12`, `factor-13`) — these have no governing prompt body and their review obligations are covered by the lanes above.

<!-- wavefoundry:review-policy:begin -->
## Review-policy readiness

Prepare Wave is the single readiness authority. It evaluates the configured
`wave_review.delivery_mode`, records the review-policy receipt, and requires a
re-Prepare whenever policy inputs change before implementation.
Prepare reports the original approval and receipts for each covered readiness key.
Request another independent review for each key that still requires action.

Editing the digest canonicalizer is itself a policy-input change, and it moves
every spec at once. `canonical_review_policy_body` and its
normalizers decide what the digest sees, so changing them re-digests the whole
repository and lapses every readiness approval in every open wave without a
single document being edited. Expect one re-Prepare per open wave, disclose it
in the spec, and avoid making the edit while waves are readied but
unclosed without saying so.
<!-- wavefoundry:review-policy:end -->

## Distribution activation scope

Repository-wide single-OPEN activation is the default. Distributions may set `record_paths.OPEN_CONTAINER_SCOPE = "parent"` only with `NESTED = True`: each canonical immediate parent of a wave directory has one OPEN slot, and direct children share the waves root. Prepare activation, Implement and Reopen share this guard; repository publication and lifecycle locks remain global. When several waves are OPEN, implicit current-wave selection reports ambiguity and requires an explicit ID; it never selects the first parent or falls back to a planned wave.

## Distribution upgrade preview

Declared compatible Prepare/close overrides may opt in through `EXTENSION_UPGRADE_PREVIEW_TOOLS`. Only supported dry-run modes run during a compatible retained upgrade with current loaded core, launcher, declaration, module and helper provenance. `mcp.upgrade_preview_active()` exposes the inherited no-publication context, including through `core_handler`. Framework publication APIs refuse writes; trusted extension code is responsible for direct I/O. This preview grants no mutation or recovery authority.

## Readiness decision handoff

At the existing operator handoff after focused readiness verification, compare the next proposed repair with the outcome of the applied repair. If it would undo that outcome, cite the finding or repair evidence for each request, explain exactly what would be lost, and ask which behavior the next repair must preserve. Wait for operator direction. A revision that preserves the earlier outcome needs only the ordinary handoff.

Use `wf_review_wave(phase="prepare")` for `data.review_actions.readiness_decision_packet` and its `focused_rereview` navigation. The compact packet exposes existing canonical finding/approval facts, not a second classifier or approval. Distinguish unresolved required blockers, nonblocking notes, ordinary missing approvals and unavailable/omitted detail; inspect the named full authority when the summary is incomplete. Do not infer readiness from empty actions or a review-round stop from receipt-publication counts.

After the bounded repair and focused verification, give the operator a short decision handoff before any further automatic round. Name each remaining blocker, its evidence or uncertainty, the affected lanes and current approvals, and any unmet obligation. Report advisory findings separately. Offer a scoped repair with focused verification, a plan amendment with re-Prepare, a pause for missing evidence, or an applicable named waiver. Ordinary unfinished readiness alone does not trigger this stop.

Use the named choice in Review’s `operator_waiver_options` to present the exact finding head, the waiver scope and risk, and the option to require delivery verification for an ordinary readiness blocker. Record the waiver only on the operator's explicit instruction in the current request. Use the action's `blocking_constraint.expected_head_id` for that decision. If the head changes, show the new finding state and get renewed direction. Follow the successful write's returned actions, obtain any missing approvals, then call Prepare again. A waiver clears the named finding's hold and leaves independent reviews and acceptance criteria to their own gates.

Use the existing cumulative `focused_rereview` packet: source/blocking lanes replay each finding; other approving lanes assess only delta effects plus necessary unchanged context; new lanes assess their remit once. Full amended plans remain available for context, not an invitation to an unrelated whole-document sweep. After a substantive plan repair, every required lane and any required council record fresh approvals.

## Explain the plan in the readiness report

After independent judgments and revisions, use [`wf-explain`](explain.prompt.md#explain-the-plan) to show the **final reviewed plan** before the first implementation edit. Link the current spec and baseline. Trace one example, including what reviewers changed and why, the expected result, boundaries and a planned check that would disprove the design. A draft Review plan discussion is advisory. If readiness is withheld, explain the open decision instead.

Prepare alone ends at readiness. If the operator also requested implementation, give the walkthrough in the conversation and continue without asking again.

Keep the walkthrough out of the independent reviewer’s first prediction. For a focused refresh, explain the material change. If the scope is unchanged, briefly identify reused coverage.

## Focused readiness re-review

For stale readiness, use the guided review actions and seed 209’s **Focused readiness re-review**. Compare cumulatively from each lane’s last approved receipt, with its prior approval/evidence, changed sections and a verified normalized before/after delta when available; provide the full amended plans and affected dependency context, and ask whether the change alters the verdict. Newly required lanes perform normal initial review. Exact raw receipt snapshots under `.wavefoundry/work/<wave-id>/receipts/` are optional aids, never approval authority. Missing legacy metadata, missing/corrupt/cleaned snapshots, stale inputs, incompatible normalization or truncated output must be explicit; obtain full text or fall back to normal full review. Reads create no snapshots. Only the validated ledger and Prepare receipts can establish that an earlier readiness approval covers a current obligation.

## Disposable work

Use the lifecycle-reported `.wavefoundry/work/<wave-id>/`, keyed by the resolved unique prefix, for shared temporary work; include the path and availability notices in coordinator briefs. Follow seed 180’s **Disposable work** and seed 209’s **Review Artifact Discipline**. Reads and dry-runs create nothing; unavailable work is advisory and existing host permissions apply. Receipt copies and review notes are disposable aids; preserve unique proof before final evidence and keep durable approval authority in its existing records.

Write every file you create for a wave, including coordinator briefs, logs, captured test output and build output, inside that wave's own work folder, in a child folder when that helps; never write a file directly in `.wavefoundry/work/`. Before the wave exists, keep the content in task context until a lifecycle call reports the work area. `wf_audit` and close report files and links left directly in the work root as the advisory `work_root_loose_files`. If you wrote such a file for a wave, move it into that wave's folder while the wave is open, or delete it. Leave any other loose file in place, including one you are not sure you wrote (a name that starts with a wave id does not prove who wrote it), and report it to the operator, who decides. Never move a file you did not write into a wave's folder: close removes that folder with everything in it.
