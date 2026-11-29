# 110 - Wave Memory Bootstrap

Intent:

- Create the repo-local wave artifact model used to coordinate non-trivial work over time.

Core rules:

- Waves are the primary unit of coordinated execution and knowledge transfer.
- A wave may contain one small change or multiple compatible feature bundles and workstreams.
- Wave artifacts must support variable depth without forcing different document types for small and large work.
- A wave may contain one or more changes, and each change may contain optional tracked tasks/subtasks when finer execution tracking is useful.
- Changes should normally remain durable across waves; unfinished work is usually carried forward under the same `Spec ID` unless the work has truly become a different change.

Wave memory goals:

- Preserve operational truth for the current wave so later agents can tell what is in scope, what is active, and what is done.
- Preserve coordination truth so later agents can tell who is coordinating, who owns which changes or tasks, and how dependencies and review checkpoints constrain execution.
- Preserve assumption truth so invalidated interfaces, changed findings, and frozen decisions remain visible rather than being rediscovered.
- Preserve operating-memory truth when role/persona behavior, operator directives, or high-salience observations must survive compaction or handoff.
- Preserve disposition truth so blocked, deferred, moved, retried, superseded, and completed work are all explicit.
- Preserve carry-forward truth so unfinished work normally continues under the same `Spec ID` unless the work has materially changed.
- Preserve handoff truth so a later wave or later session can continue without re-deriving missing context.

Required target-repo outputs:

- `docs/waves/README.md`
- per-wave roots such as `docs/waves/<wave-id>/`
- when the legacy baseline is captured into `wave-0`:
  - `docs/waves/00000 wave-zero-plans-and-specs/wave.md` (single file; no subdirectories required)

Describe the shared outcome of the admitted work under the existing `## Objective` heading. Identify who benefits, what observably improves, and the material boundaries. Keep one objective and leave detailed requirements and tasks in their individual planning documents.

Wave artifact anchors:

Every `wave.md` must carry the anchors below, grouped into the natural section layout shown in the left column:

| Section group                   | Required anchors                                                                      |
|---------------------------------|---------------------------------------------------------------------------------------|
| identity and status             | `wave-id`, `Title`, `Status`                                                          |
| scope                           | `Objective`                                                                           |
| coordinator and participants    | `Coordinator`, `Participants`                                                         |
| changes and dependencies        | `Planned or active changes`, `Dependencies`                                           |
| assumptions and findings        | `Current assumptions`                                                                 |
| outputs                         | `Outputs produced or expected`                                                        |
| review and approvals            | `Review checkpoints`                                                                  |
| watchpoints and evidence        | `Watchpoints` (legacy heading `Journal Watchpoints` on old waves), optional `Salience / Impact` where decision-relevant |
| operational telemetry           | optional generated `Context Efficiency` checkpoint when telemetry has been durably published |
| completion and handoff          | `Completion criteria`, `Handoff or next-wave notes`                                   |
| disposition (when applicable)   | `deferred`, `moved`, `retry`, or `blocked` for incomplete work                        |
| changes inside the wave         | change-level anchors in `## Specs` / `## Corpus` (see below)                        |

New stock wave records use `## Specs`. Preserve `## Changes` in an existing wave. A distribution can supply its own roster heading.

`wave-id` is the folder name under `docs/waves/`. **`Spec ID` does not belong in the wave record header** — it lives in the body (`## Specs` or `## Corpus`).

Context Efficiency telemetry, when the installed tool surface provides it:

- is an operational aggregate, not lifecycle or review authority;
- writes eligible tool events through to a host-local SQLite authority, using phase-scoped source/version uniqueness and one closed ledger: content + structural + completed-workflow + derived-artifact credit minus request and response debits; saved output or avoided tool loops enter only through quality-equivalent paired evidence;
- publishes an idempotent generated `## Context Efficiency` checkpoint at lifecycle projection boundaries and before MCP reload or upgrade, using canonical `wave:` markers and a single plain table of stage, tool-call count, and **Estimated context avoided**. The source component uses whole eligible file sizes (`ceil(UTF-8 bytes / 4)`), not proof of full-file reads avoided or measured model usage savings. Phase/version uniqueness does not prove repeated avoided reads; any paired residual remains separately identified in machine state;
- excludes known binary/runtime source paths and applies a bounded 4096-byte UTF-8/NUL prefix check to other candidate source files through the shared source-proof measurement path. This conservative heuristic does not establish that an entire file is text; unreadable or uncertain eligibility earns no credit while request/response debits remain;
- accepts exact legacy checkpoint wording with numeric/state consistency checks, preserving historical records and persisted keys without rewriting them for a label change;
- may associate only the invoking MCP process's unattributed general events at successful create or mutating prepare; another process cannot redirect them;
- must write a durable accounting-gap poison marker after a failed event transaction; only the exceptional failure to persist both event and poison may fail the public call;
- stores opaque host-local accounting state under the managed-ignored `.wavefoundry/logs/` domain and creates no SQLite store eagerly during setup, upgrade, rendering, or inspection; and
- must not scan, migrate, or rewrite historical `wave.md` or `events.jsonl` artifacts merely to adopt telemetry.

Wave identity rules:

- `wave-id` should be the folder-safe identifier for the wave under `docs/waves/`.
- Reserve `00000 wave-zero-plans-and-specs` for the closed historical baseline wave synthesized from pre-wave legacy corpora discovered during init.
- Use `docs/waves/00000 wave-zero-plans-and-specs/wave.md` as the single baseline-wave record. Keep all content inline — corpus inventory, normalization notes, review checkpoints — rather than splitting across subdirectories. A flat single-file wave is the preferred layout.
- Give the wave-0 baseline a final `Title` that starts with `Legacy`; prefer `Legacy` for a broad mixed corpus or generate a more specific title such as `Legacy plans and specs` when the captured baseline has a clearer focus.
- Use the `<prefix> <slug>` form for normal waves (from `wf lifecycle-id --kind wave --slug <slug>`), such as `00057 routine-behavior-contract`; do not insert a literal `-wave` token — that is not what the generator emits.
- Use the `<id-prefix>-<kind> <slug>` form for spec IDs, where `<kind>` is one of: `bug`, `feat`, `enh`, `change`, `doc`, `debt`, `ref`, `task`, `maint`, `ops` (`feat` is retired for new changes and stays valid for existing ids; use `enh`); for example `00051-bug runtime-retry` or `1mgvh-ref plan-spec-consolidation`.
- Generate both forms with `wf lifecycle-id --kind <kind> --slug <slug>`; the script emits a 5-character lowercase base36 time-ordered prefix (6 characters after the distant overflow horizon) derived from the provisioned lifecycle policy in `docs/workflow-config.json` (`lifecycle_id_policy`).
- A wave may contain one or more changes; keep those change references inside the wave artifact instead of making the change ID the folder key.
- When a wave-0 baseline exists, treat it as closed historical input (completed scaffold) rather than as an active delivery wave; subsequent execution waves begin after wave-0 is fully closed.
- Keep personas, workflow memory, and shared core docs in their canonical homes; the baseline wave record should reference those promoted outputs rather than duplicating them inside the legacy baseline folder.

Scalable change model:

- changes can be atomic or composite
- a wave with one simple change can stay compact as long as the required wave anchors remain explicit
- changes may represent:
  - feature
  - feature slice
  - story
  - task
  - review lane
  - integration lane
  - docs lane
- composite changes may contain optional tasks, subtasks, nested workstreams, or child work records inside the spec
- large waves should make retries, partial failure, and moved work explicit rather than implying clean completion

Required change anchors in normal wave records:

- `Spec ID`
- `Spec Status`
- optional `Previous Spec Status`
- `Depends On` when a change depends on another admitted `Spec ID`; put a `Depends On:` line with full backticked admitted change ids in that change's `## Specs` block, which `wf_implement_wave` reads to report intra-wave dependencies while preserving admission order.

New stock specs and new admission entries use `Spec ID:` and `Spec Status:`. Preserve a legacy record’s `Change ID:` and `Change Status:` when updating it. A wave may contain both generations. Use the project’s declared labels for a custom profile. A closed entry keeps the previous-status spelling for that entry’s generation.

Optional task/subtask anchors inside a spec when finer tracking is useful:

- `Task ID` or `Subtask ID`
- `Type`
- `Title` or `Scope`
- `Status`
- `Owner`
- `Depends On`
- `Inputs`
- `Expected Outputs`
- `Review Requirements`
- `Blockers or Risks`
- `Children` or `Workstreams` when composite

Recommended change-level anchors when a wave tracks multiple changes:

- `Spec ID` — belongs in the body of `wave.md` (inside `## Specs` or `## Corpus`), **never** in the wave record header
- change title or scope
- `Spec Status` in this wave
- change-specific tasks/subtasks
- change-specific risks or review requirements when they differ from the rest of the wave

Recommended participant anchors when a participant is named explicitly:

- participant identifier or role
- lane type (`implement`, `review`, `challenge`, `approve`, `coordinate`)
- owned changes or tasks
- reporting expectations
- escalation or blocking authority when relevant

Recommended assumption anchors:

- assumption identifier
- status (`frozen`, `tentative`, `invalidated`, `confirmed`)
- affected changes, tasks, or workstreams
- evidence or rationale

Recommended wave-event anchors when meaningful:

- event type
- affected changes or tasks
- triggering finding
- salience or impact signal when it affects routing, escalation, preservation, or future behavior
- coordinator action
- resulting state change

Wave status model:

- `planned` — admitted, not yet open. A `planned` wave with a recorded prepare-phase council verdict (+ required lane signoffs) is **"readied"**: fully prepared, awaiting opening. Readiness adds no separate status value (wave 1p45l).
- `active` — OPEN: prepared-and-opened; implementation may begin.
- `implementing` — OPEN: implementation in progress.
- `blocked`
- `paused` — was OPEN, parked; resume via `wf_prepare_wave(mode='create')`.
- `completed` / `closed`
- `superseded`

Only one wave may be **OPEN** (`active`/`implementing`) per configured activation scope at a time; this single-OPEN invariant is enforced at the activation transitions (`wf_implement_wave` / `wf_reopen_wave` / `wf_prepare_wave(mode='create')`), not at readiness.

Recommended change status model:

- `planned`
- `ready`
- `active`
- `blocked`
- `review`
- `complete`
- `deferred`
- `moved`
- `retry`
- `superseded`

Guardrails:

- Only one wave may be **OPEN** (`active`/`implementing`) per configured activation scope at a time — the hard single-OPEN rule, enforced at the activation transitions. Any number of waves may be planned and readied in parallel; readiness never takes the slot.
- Parallelism is allowed inside a wave only after its shared assumptions and interfaces are stable enough.
- Keep the artifact contract stable enough that later prompts, scripts, and agents can recover wave state, decisions, and carry-forward intent without requiring identical prose layout.
- Do not split a change into a new `Spec ID` merely because the wave ended; carry unfinished work forward by default and split only when the remaining work is materially different.
- Do not wait for closure to preserve compaction-sensitive operating memory. Critical or high-salience observations become typed memory candidates during planning, implementation, review, handoff, or closure; the close checkpoint validates them.
- Keep salience lightweight in wave records. Use it only when it changes admission priority, reviewer/persona routing, escalation, handoff, memory preservation, or future behavior.
- **State each wave-level rule once in its most natural `wave.md` section; cite rather than restate.** `wave.md` is a coordination record, not a marketing summary: every fact (objective, admitted changes, serialization points, protected surfaces, reviewer roster, completion criteria, etc.) should appear **in exactly one section**, namely the section whose anchor it most naturally belongs to. If another section needs to reference the fact, cite the anchor (e.g. "see `## Specs`", "per `Serialization Points` below") instead of repeating the prose. Details that belong in a spec (`## Requirements`, `## Acceptance Criteria`, `## Tasks`, `## Risks`, `## Decision Log`, `## Agent Execution Graph`) **must stay in the spec** — `wave.md` cites them, it does not duplicate them. The admitted-changes list plus the `## Specs` table is the authoritative in-scope record; prose elsewhere in `wave.md` must not re-narrate what those entries already say. Keep the scaffolding sections (`Objective`, `Participants`, `Protected Surfaces`, `Knowledge Transfer Plan`, `Persona Review Plan`, `Watchpoints`, `Review Checkpoints`, `Readiness Checkpoints`, `Serialization Points`, `Completion Criteria`, `Wave Summary`, `Changes`) — just state each bullet inside them **once**. `Wave Summary` is populated at closure and must be retained empty (`*(Populated at closure.)*` or equivalent placeholder) pre-closure rather than dropped.
- When bootstrapping from legacy material: record the closed wave-0 baseline in `docs/waves/00000 wave-zero-plans-and-specs/wave.md` with a `## Corpus` table indexing all captured plans; run applicable review lanes and document real findings per change type; capture distilled lessons as typed memory records; update `docs/references/project-context-memory.md` and other core memory docs with reusable workflow guidance; then admit subsequent execution waves only after wave-0 is fully closed with all reviews and promotions recorded.

## Distribution activation scope

Repository-wide single-OPEN activation is the default. Distributions may set `record_paths.OPEN_CONTAINER_SCOPE = "parent"` only with `NESTED = True`: each canonical immediate parent of a wave directory has one OPEN slot, and direct children share the waves root. Prepare activation, Implement and Reopen share this guard; repository publication and lifecycle locks remain global. When several waves are OPEN, implicit current-wave selection reports ambiguity and requires an explicit ID; it never selects the first parent or falls back to a planned wave.
