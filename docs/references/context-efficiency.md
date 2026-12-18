# Context Efficiency Signal Contract

Owner: Engineering
Status: active
Last verified: 2026-12-18

Wavefoundry reports **Estimated context avoided** while its tools support a wave.
The source component uses whole eligible file sizes as a baseline, converted with
`ceil(UTF-8 bytes / 4)`. A partial result does not prove that an agent otherwise
would have read the entire file, and credits in different phases or versions do
not prove repeated avoided reads. The estimate is an accounting proxy, not
measured model usage, billed tokens, monetary savings, or a causal claim about
what a model would have done without Wavefoundry.

## Closed ledger

Each wave phase uses this closed equation:

```text
direct net =
  content source credit
  + structural source credit
  + workflow prompt credit
  + derived artifact credit
  - request debit
  - response debit

estimated context avoided =
  max(0, direct net + matched-pair residual)
```

Derived artifact credit uses the UTF-8/4 size of textual
artifacts a tool persisted that the caller did not supply (canonical review
ledger records and their projections, drafted memory records, generated
spec scaffolds, and the platform surfaces a sync render actually
changed — its manifest records new-or-changed content from inside the write
chokepoints, so a byte-identical re-render credits nothing), floored per
artifact after subtracting the caller-supplied request. It is a deterministic byte count of a real persisted
artifact. Counting those bytes does not establish that an agent otherwise
would have written them; that counterfactual remains gated behind paired evaluations. Tools that
derive nothing textual (validation, gardening, gates, audits) are
instrumented debit-only: every first-party `wf_`/`memory_`/`index_` call now
records its request/response cost, so phase totals no longer silently omit
the non-retrieval surface. Replays deduplicate through stable artifact event
identities derived from the operation's request digest.

Artifact tools may additionally carry content source credit for the state
files they demonstrably READ on the caller's behalf — the evidence tool
consumes the canonical ledger and the wave record to validate, order, and
re-project; the memory validator reads the candidate record; the proposer
reads its source specs; the change lookup returns the documents it
read, so it credits exactly the docs whose content its response conveys
(untruncated rows only). These ride the same source-proof machinery as
retrieval credit (opaque identifiers, stat-signature versions, once-only per
wave/phase/source/version), so an unchanged file credits once per phase while
a grown eligible text ledger may earn a fresh credit for its new version. Tools
that read nothing for the caller (memory_add, the scaffold generators) carry
no source credit. Listings credit a bounded middle ground: never the whole
swept corpus (whole-file credit for every listed document would scale with
repository history rather than information delivered), and only eligible text from the LIVE set the response enumerates. `wf_current_wave` and
`wf_list_waves` credit only non-closed wave records; `wf_list_plans` credits
the pending plan docs it lists (pending by construction); `wf_map` credits
the one resolved existing document; `memory_search` and `memory_brief`
credit eligible files from the capped set of records they surface. A surfaced
record does not prove that an agent otherwise would have opened it. These
listing credits follow work in flight; the closed-history tail never credits.
The whole-file baseline remains a proxy rather than an observation of agent behavior.

The `wave.md` projection intentionally shows only:

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |

The SQLite authority retains the components for audit and testing, including
`matched_pair_residual` and `paired_evaluation_count`. A displayed total can
include that separately evidenced residual; it is not solely source-file credit.
The existing `estimated_tokens_saved` persisted key remains readable. The
separate **Estimated Exploration Avoided** memory signal is not added to this total.

## Retrieval credit

The 20 retrieval tools are:

- `code_ask`, `code_search`, `code_lexical`, `docs_search`
- `code_keyword`, `code_pattern`, `code_constants`
- `code_read`, `code_hover`, `code_outline`, `code_definition`,
  `code_references`, `code_callhierarchy`
- `code_impact`, `code_dependencies`, `code_callgraph`,
  `code_graph_path`, `code_graph_community`, `code_risk_score`
- `code_commit_provenance`

A retrieval event always debits the canonical request arguments and the complete
public response. It may credit eligible contained project files represented
by the returned content or structure, using the qualified whole-file baseline.

Content-bearing responses use their returned file paths. Structural tools use
only their documented path fields:

- `code_dependencies.data.path`
- `code_impact.data.path`, `importers[*].file`, and
  `affected[*].source_file`
- `code_callgraph.data.nodes[*].source_file`
- `code_graph_path.data.path_nodes[*].source_file`
- `code_graph_community.data.nodes[*].source_file`
- `code_risk_score.data.results[*].source_file`

The shared `measure_source_proofs` path checks eligibility for retrieval and
first-party tool source credits. It rejects known binary/runtime paths, including
framework index, memory and telemetry stores, SQLite WAL/SHM/journals and legacy
vector-store artifacts. A database is a storage container, not the source-text
baseline for documents returned from a query. Other candidate files undergo a
bounded 4096-byte UTF-8/NUL prefix check; renamed SQLite or other recognizable
binary content is excluded. A multibyte character split at the prefix boundary
is not by itself invalid UTF-8. This conservative heuristic cannot detect every
binary payload with a text-looking prefix and does not certify the whole file
as text. Metadata-only, unreadable or uncertain sources earn no positive credit;
request/response debits remain and the retrieval result stays usable. No
telemetry-only whole-file read, cache, schema change or runtime dependency is added.

Paths are converted to opaque identifiers before persistence. A source version
is credited at most once for `(wave, phase, source, version)`, even when both a
content and a structural tool return it. A changed version or a new phase may
earn a new credit. Source size uses UTF-8 bytes divided by four; a stable serving
epoch or read boundary marks the measurement verified, while an already-known
contained current-file size is labeled estimated. Captured metadata verifies
versions but does not substitute for a missing current file. These labels describe
source-version evidence, not proof of avoided reads or measured savings.
Telemetry never performs an otherwise-unneeded whole-file read merely to
increase credit.

A phase stores at most 100,000 source identities. Later unique sources are
reported as dropped credit while their request/response debits still count.

## Lifecycle credit

The five lifecycle tools are `wf_create_wave`, `wf_prepare_wave`,
`wf_implement_wave`, `wf_review_wave`, and `wf_close_wave`.

Stage accounting uses exactly three canonical stage values — `plan`,
`implement`, `review` — and the rendered Context Efficiency table shows its
rows in that fixed order. Lifecycle tools map onto them as: create and
prepare stamp `plan`; implement stamps `implement`; review and close stamp
`review`. No other stage value is ever written, and the code recognizes no
legacy vocabulary (pre-rename records were cleaned up once, by hand, when
this model landed).

Reopening is the one transition where the stage cannot be derived from the
tool alone, so the caller states it: `wf_reopen_wave(wave_id, purpose=...)`
focuses `review` or `implement` (wave 1tj0k). Reopening a fully-implemented
wave to fix a late defect is implement work, while reopening it for a
pre-close review is not, so inference would guess. `purpose` is therefore
**required** and has no default: a missing or unrecognized value is rejected
before the wave status, the telemetry seal, or the focus stage changes. If the
focus write itself fails, the reopen still succeeds but the response reports
`focus_stage: null` with a `focus_error` and a `focus_stage_not_applied`
diagnostic, so a stage is never claimed unless it was actually applied.

### Lifecycle focus reporting (wave 1tmb3)

Every lifecycle response is processed in one canonical order: canonical-target
resolution, engagement classification, effective-attribution classification,
focus set/clear attempt with best-effort reporting, workflow-call recording,
then the existing publication policy. The classifier maps the current outcome
classes explicitly — `ok`, `dry_run`, and `ready_for_council_review` are
target-engaged, as is a review that reached prepare/implementation lane
evaluation; `error` and `partial` are not engaged; any other status fails
closed for focus and returns an `unknown_lifecycle_outcome` diagnostic until
the classifier is deliberately updated. `ready_for_council_review` is the one
deliberately target-engaged overlap between publication and focus: the call
both publishes the target wave's durable accounting and moves focus to that
wave at stage `plan`, because council review is concentrated retrieval about
exactly that wave. Genuinely failed calls still never move focus.

When a call does not move focus, the response reports a best-effort
**effective attribution destination** in `data.focus_attribution`
(`effective.destination`/`stage`/`source` plus `observed_focus`), computed by
the same telemetry-owned resolver the commit path uses: usable explicit focus
first; a sealed focused wave routes to `general`
(`source: focus_sealed_general`); with no explicit focus, the unique OPEN-wave
fallback applies (`source: open_wave`); otherwise `general`. The raw focused
wave is named only as observed state, never as a promise of where future
credits land, and an unresolved target is never echoed as canonical state.

Three diagnostic codes carry distinct meanings and recoveries:

- `focus_target_not_engaged` — the core operation did not engage its target;
  the effective destination is an unrelated wave. Recovery: repair the
  blocking condition and retry that lifecycle call. Suppressed only when the
  exact desired focus state is already current, the effective attribution
  resolves to the target, or attribution is true `general`/unattributed —
  empty explicit focus with an unrelated unique-OPEN fallback still reports.
- `focus_stage_not_applied` — the core operation succeeded but a needed focus
  write (set or clear) failed. The lifecycle result stands; recovery is a
  focus retry or the next lifecycle boundary. Suppressed only when no write
  was needed because the exact requested state was already current.
- `unknown_lifecycle_outcome` — an unmodeled status; focus is left unchanged.

A mutating pause's desired end state is no focus, so a successful pause runs
the `clear_focus` operation through the same shared primitive; if the clear
fails, the pause stays successful, prior focus remains, and the response
carries the write-failure diagnostic. A dry-run pause has `focus_action=none`:
its desired state is the unchanged current focus, so it performs no focus
write and emits no not-applied diagnostic. Diagnostic construction is
observational and best-effort throughout: it can never overturn a successful
lifecycle mutation, and credits already recorded are never re-attributed.

Checkpoint publication is symmetric with the stages: activation publishes the
`plan` totals, the implementation-phase review publishes the `implement`
totals (a review that ran publishes even when signoffs are still pending —
the normal pre-close state; a review that could not run publishes nothing),
and close publishes the `review` totals, then seals and compacts. The review
tool remains observational with respect to wave state: the only file write it
performs is the marker-owned checkpoint block.

The retrieval-posture sensor rides on this telemetry: `wf_implement_wave`'s
activation response carries an in-band `retrieval_posture` directive (rule,
`Gapfill:` escape hatch, and the advisory it clears), and the
implementation-phase review and close dry-run compute a
`retrieval_posture_gap` when implement-stage retrieval events are at or below
`sensors.retrieval_posture.max_retrieval_calls` (default 0) while the changed
non-docs file footprint is at or above `min_changed_files` (default 5). A
recorded `Gapfill:` entry anywhere in the wave record clears it.

That footprint is **bounded to the wave**, not to the whole working tree: it
counts only changed files matching the `## Serialization Points` declared by
the wave's admitted specs, so unrelated working-tree dirt cannot become
evidence about this wave. The consequence is that a wave whose admitted changes
declare no targets has no trustworthy file-count signal, and the sensor stays
**silent** rather than guessing: it never fires, in either direction. Declaring
Serialization Points is therefore what makes this advisory available at all.
"Declared" here means the machine-readable forms only: a bullet whose content
is entirely repo-relative paths, or an explicit
`**Review targets (repo-relative paths):**` block whose backtick-quoted entries
may contain spaces. Prose that merely names a path declares nothing, so a wave
whose Serialization Points are narrative sentences gets the silent sensor
rather than a footprint bounded by whatever those sentences happened to
mention. At review
the gap is an advisory diagnostic that never affects the review status; at
close it is surfaced in the response data and never blocks by itself. The
implementation-phase review response also carries an
`implement_stage_telemetry` summary (stage totals plus retrieval-call count)
so the delivery council reads the numbers in context.

Every call that reaches a lifecycle handler records its request and response
debits. A completed new milestone may also credit exactly one contained
project-local lifecycle prompt. Dry runs, refused operations, retries that do
not advance state, and incomplete reviews receive no prompt credit, but their
debits remain in the ledger.

`wf_review_event` is explicitly target-scoped even though it is not a
lifecycle transition: when its resolved target differs from the process focus,
the call's debit and any ledger-source or derived-artifact credit use that
target wave. Planned/readied and paused targets use `plan`; OPEN targets use
`implement` until the canonical evidence ledger contains a delivery run and
`review` afterward. This per-call override never changes process focus, so the
next ordinary tool call stays with the ambient wave. When the target is already
the focused wave and stage, the current phase identity is retained. Otherwise,
the call reuses the newest durable phase identity for the target wave-stage
when one exists; the bare stage is the stable fallback before that wave-stage
has minted a phase. This keeps ambient and targeted calls in the same
phase-scoped source-credit deduplication key while preserving legitimate
recredit after a real phase transition. A closed target still passes through
the sealed-wave guard and lands in the general bucket rather than changing
frozen history.

General retrieval work performed with no lifecycle focus first tries
open-wave attribution: when exactly one wave is OPEN (`active`/`implementing`),
a focus-less producer attributes the event to that wave directly — stage
`implement`, or `review` once the wave's canonical ledger holds a delivery
run record — marked with `open_wave` provenance in the store. This is what
captures helper-agent sessions (planners, reviewers, second implementers)
that never run the lifecycle gates themselves. Zero OPEN waves, more than
one, or any resolution failure keeps today's general-bucket behavior; the
resolution is TTL-cached and never blocks or fails the tool call. The
totals may therefore include exploration not exclusive to the wave — the
same honest-labeling caveat the general note has always carried.

Work that still lands in a general bucket remains isolated by producer. Each
producer holds a random identity plus a crash-released OS lease. Successful
create or prepare transfers the invoking producer's general events and source
credits into the target wave, and the implementation-phase review and a
mutating close do the same — so exited helpers' buckets land on THIS wave at
the boundary that follows their work, not on the next wave's prepare. Adopted
rows are marked `adopted` and stamped with the wave's stage at adoption time
(`plan` while planned, `implement` while OPEN, `review` once the ledger holds
a delivery run). Boundaries may atomically claim producers whose persisted
lease is provably unheld. Live peers and ambiguous/missing leases remain
untouched; concurrent claims serialize through SQLite. Events and debits move
exactly once; repeated source/version pairs from different producer buckets
collapse under the target phase's once-only source-credit key rather than
being double-counted.

A retryable own-lease or SQLite transfer failure uses one absolute busy budget and returns `deferred` after exhaustion, leaving general rows durable for the next flush; it writes no gap marker or event spool. Retries sleep outside the telemetry lock. Own lease acquisition is demanded only by flush; event recording keeps its best-effort acquisition and commit/spool semantics, and unavailable orphan leases remain skipped. A proved commit followed by close/unlock cleanup failure is successful and returns touched waves without retrying. Non-retryable transfer errors still poison accounting.

Lifecycle boundaries expose `persistence: "deferred"` and `projection: "pending"`. Public upgrade/reload responses may include `context_efficiency_projection.pending_general_transfer`; healthy pending accounting proceeds without claiming those general rows were projected. A separate already-durable workflow event remains credited. Empty and unreadable gap markers have named diagnostics explaining external creation or interrupted writes, and still name `wf clear-accounting-gap`.

## Durable authority and projection

`.wavefoundry/logs/context-efficiency.sqlite` is the live write-through
authority. It is created lazily on the first eligible recorded event, not by
installation, upgrade, rendering, or read-only inspection. SQLite uniqueness
constraints provide cross-process event replay protection and phase/source
deduplication.

Readers use a read-only SQLite transaction. On macOS, Apple SQLite can report
`SQLITE_CANTOPEN` when a different writer removed its WAL on close. In that
case a separate process uses the default managed Python and pinned APSW to
read only the schema, with a three-second timeout. The native reader then
retries once in a fresh transaction, so commits completed before that read
are visible. The helper receives no caller SQL and returns no telemetry.

SQLite may create a WAL and shared-memory file or update shared memory even
on a read-only connection. A protected directory can work with readable,
initialized sidecars. Without them, the read can remain unavailable. Missing
or denied databases stay unavailable, as does a failed fallback when the
trusted default runtime is absent. A missing WAL never proves the store is
immutable.

`wave.md` is a portable, marker-owned checkpoint:

```html
<!-- wave:context-efficiency begin -->
...
<!-- wave:context-efficiency end -->
```

The shared validator accepts both the new wording and exact legacy checkpoint
wording while checking numeric/state consistency. Changing displayed totals or
call counts without matching state is still invalid. No historical accounting
is corrected, backfilled or rewritten for this change. Existing closed-wave
wording and persisted field names remain readable.

Lifecycle projection boundaries update it under the shared wave writer lock.
Pending generations are also projected before MCP reload and before framework
upgrade. Between those hard boundaries, Claude Code's verified main-session
`Stop` event launches a dedicated, detached projection adapter, and every MCP
server runs a cross-host quiet-period safety net. The safety net observes the
durable `(wave_id, generation)` pair and projects only after the generation has
stayed unchanged for the configured interval. The default is 120 seconds;
`context_efficiency.projection.quiet_period_seconds` in
`docs/workflow-config.json` is clamped to 90–600 seconds and invalid values fall
back to 120. Hosts without a verified native turn-end contract use the MCP
safety net; Wavefoundry does not invent native hooks for them.

Both automatic triggers call the same root-bound, accounting-neutral projector.
They do not flush a process buffer, transfer general rows, record a debit or
credit, mutate focus/stage, seal, or compact a wave. Lock contention and corrupt
or missing state leave the generation pending for retry and never reject the
host turn. Projection is idempotent and uses a generation compare-and-set so a
newer event cannot be marked published by an older projection. A byte-identical
render does not replace `wave.md`.

`index_health` exposes bounded in-memory status for both MCP-owned background
monitors under `background_monitors`: configured/alive state plus the latest
check, decision, and trigger outcome. Reading that status is observational; the
pollers do not meter themselves or write status files.

Close publication seals the wave at that exact generation. After the Markdown
replacement and SQLite compare-and-set both succeed, payload-bearing event,
source, phase, and evaluation rows are replaced transactionally by the
cumulative published floor. Reads add that floor to any rows from a later
reopen. Compact event-ID tombstones retain exact replay protection; source
deduplication and paired evaluations remain fully authoritative in every active
phase. A failed compaction remains discoverable as pending and is retried at
reload/upgrade or the next lifecycle projection.

The SQLite store has a random instance identity. If an active checkpoint names
an identity that the current store cannot prove, the wave becomes
`credit_history_unavailable`; numeric totals are not reconstructed from an
active checkpoint. A closed, validator-valid checkpoint is different: it is the
durable sealed aggregate and can restore the compact floor after disposable
store loss. This is the first shipped telemetry schema, so no versioned
pre-release compatibility layer is retained.

## Failure semantics

An event transaction either commits atomically or, when it still fails after the
busy retry, is spooled as one file under
`.wavefoundry/logs/context-efficiency-spool/` and replayed later (projection
monitor ticks and lifecycle flushes, before the general-bucket transfer). A
close that cannot replay a spooled event for the closing wave marks that wave
`accounting_gap` before sealing it. Only a failure that cannot be spooled writes
the durable `.wavefoundry/logs/context-efficiency.gap` poison marker (run
`wf clear-accounting-gap` after checking its reason). While poisoned, the
public headline is zero and new positive credit is refused. If neither the event
nor the poison marker can be persisted, the public tool call fails with
`telemetry_persistence_failed`; otherwise telemetry does not alter the core tool
result. Exceptions raised before the ordinary commit path use the same poison
or fatal-failure decision; they cannot silently return an unaccounted success.

Store health is explicit: `absent`, `healthy`, `accounting_gap`, or `failed`.
It also reports `spooled_events` and `oldest_spooled_at`; waiting events never
change the status, so they do not block projection or upgrade.
An unreadable store never masquerades as authoritative zero.

## Saved output and avoided tool loops

Direct accounting covers source/prompt input credit and the request/response
debits actually observed. Saved model output and avoided tool loops are counted
only by a pre-registered, quality-equivalent paired evaluation.

The applicability key fixes the wave, phase, stage, task specification,
repository snapshot, model and model version, and tool configuration. An
artifact needs at least five completed pairs. The assisted arm must be no worse
than the baseline on correctness, completeness, evidence, and maintainability.
Each arm declares provider-reported usage and rubric scores completed blind before
the arm labels were unmasked. Attachment rechecks the five-pair quality gate and
requires every reported assisted direct-net value to match the authoritative
phase ledger; a caller cannot supply a larger or smaller unbound direct-net
subtraction.
For each qualifying pair:

```text
residual = max(
  0,
  baseline input + baseline output
  - assisted input - assisted output
  - assisted direct net
)
```

The attached residual is the minimum across qualifying pairs. One evaluation is
active per phase. Replay is idempotent; replacement must explicitly supersede
the active evaluation; revocation removes its contribution. The checkpoint
retains both `matched_pair_residual` and `paired_evaluation_count`, so a
non-zero residual and its active quality-qualified evidence count remain
auditable without expanding the human table. Pair artifacts are
operator-supplied evidence and are not collected automatically.

Producing an artifact is a guided flow: register the applicability, generate a
skeleton with `wf_context_efficiency_eval(mode='scaffold')` (its shape derives
from the scorer's own canonical constants, and unfilled placeholders are
rejected by the scorer so a scaffold can never accidentally qualify), run and
blind-score the pairs, fill, and attach. The full protocol is
`docs/references/context-efficiency-paired-evaluation.md`.

## Privacy and limits

The store retains opaque source/version identifiers, token estimates, tool
names, wave/phase/stage identifiers, event IDs, evaluation digests, and
aggregate state. It does not persist query text, response content, prompts,
source paths, or model conversations.

The estimate reports the qualified accounting proxy under this contract.
It does not establish provider billing savings, latency improvement, or
counterfactual causality.
