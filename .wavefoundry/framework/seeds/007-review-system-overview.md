# Review System Overview

## Purpose

Explain the shared Wave Framework review model: what review is for, how it fits into a wave, and where project-specific gate logic belongs.

## Shared Review Model

- Review begins with a readiness evaluation before implementation and resumes as a distinct delivery review after implementation; routine inferential review does not run inside implementation.
- Required review depth depends on change type, risk, and project policy.
- The shared framework supplies generic review lanes and expects seeded repositories to define exact triggers and local reviewer surfaces.
- A wave is not complete until required review outputs are collected and addressed.
- The same readiness evaluation used before implementation should be rerun during final review before closure.

## Readiness after a policy narrowing

When project policy narrows, run Prepare before dispatching reviewers. In ordinary typed review, Prepare can reuse independent specialist and council evidence from the same wave after delivery Council changes from `universal` to `targeted`, project lane defaults or phase-gate requirements are removed, or those edits are combined. Check each effective obligation. A lane selected by another rule still needs coverage. If only delivery mode changed and Prepare reports every readiness obligation covered, proceed to activation with zero repeat reviews or reviewer entries. Apply the new policy at delivery.

Inspect the original approval, its receipt, the current receipt and the reason coverage holds. Request review only for pending obligations. A changed check or shared prerequisite requires fresh evidence wherever it affects the remit. Changed specs or evaluator, unknown policy differences, invalidated evidence or older receipts lacking comparison detail require fresh review. All independent gates still apply. The reuse rule covers ordinary typed readiness only.

## Bounded readiness orchestration

After the first full readiness review, focused review is the default. Collect typed findings, perform one bounded repair pass, publish the repaired packet with `wf_prepare_wave(mode="ready")`, and run one focused verification round. Include original findings, repair diff and directly affected contracts, including unchanged context needed to detect contradictions and regressions. When the receipt requires Council, the following approval rule applies. After a substantive plan repair, each required lane and any required council record fresh readiness approvals; source/blocking lanes replay findings, other approving lanes review repair effects, and newly required lanes review their remit once. At the end of focused verification, escalate every remaining blocker to the operator, whether original or new. No further automatic repair/review round begins. The operator chooses another bounded repair and focused verification, or replanning; record the decision and scope in `## Review Checkpoints`. Approval is not promised; this protocol never waives required-lane authority. Settlement is descriptive only. Carry wording preferences as implementation notes; never suppress a demonstrated defect. Delivery's automatic repair behavior is unchanged.

Seed `215-council-chair.prompt.md` owns the bounded protocol and briefing template; seed `209-agent-harness-core.prompt.md` owns the readiness finding bar and unchanged actionability derivations. Readiness adds no settlement control state, ledger record or runtime review-round counter. The single convergence checkpoint and aggregate repair-cycle bookkeeping remain unchanged. Prepare receipt-publication telemetry is advisory supporting evidence, not a count of review rounds or proof of convergence.

## Wave Council Meta-Review

Projects may enable **Wave Council** as a phase-specific meta-review. Wave Council does **not** replace specialist review lanes. An eligible operator-selected small change uses independent code review at both phases. In ordinary review, enabled review requires readiness Council, and delivery Council follows `wave_review.delivery_mode` (`universal`, risk-selected `targeted`, or the valid review-disabled `disabled` pairing). `targeted` is the default: it escalates to full Council for upgrade/release, permission or trust boundaries, cross-platform behavior, and the other shared boundary triggers (a spec that only names operating systems can rule out the cross-platform trigger for itself with `cross_platform_changed: false`); ordinary work keeps its required specialist lanes:

- **`council-readiness`** — before implementation begins; declared waves record this authority as a typed approval event in `events.jsonl`, while legacy waves retain the structured prose verdict gate. A declared wave may keep a structured checkpoint as narrative, but it is not machine authority.
- **`council-delivery`** — after implementation and before closure only when selected by the current Prepare receipt

Wave Council uses a two-phase structured protocol:

1. The council-chair declares a **primer depth tier** based on trust boundaries touched, files in scope, and change type:

   | Tier | Stances | `primer_questions` | When |
   |---|---|---|---|
   | `lightweight` | 1 (most relevant) | 1 | Doc/style/minor config; no trust boundary; single-module |
   | `standard` | 3 | 2 | Implementation changes; clear scope; no trust boundary crossing |
   | `full` | All 5 | 3 | Trust boundary, architectural, data-path, security, or cross-cutting changes |
2. **Phase 1 — Red-team adversarial primer**: `red-team` runs in `council-adversarial-primer` mode in isolation at the declared depth. Its output — `strongest_challenge`, `best_alternative`, `thinking_stances_applied`, `primer_questions`, `efficacy_replay` — is added to the briefing packet.
3. **Phase 2 — Fixed seats**: each fixed seat runs in isolation and receives the standard briefing *plus* the Phase 1 primer. Each seat must explicitly address the primer's `strongest_challenge`, answer `primer_questions` and engage with the `efficacy_replay` from its lane's perspective.
4. The rotating fifth seat runs after fixed seats and surfaces the strongest alternative the wave did not take.
5. The **council-chair** synthesizes across primer and all seat outputs into a single verdict. The first synthesis pass runs on **anonymized** seat outputs (seat/role identity stripped) so findings are weighed on merit before identity is re-attached, reducing authority-anchoring across seats. The primer is first-class evidence in synthesis. **Non-waiver guard:** anonymization governs only the convergence/agreement assessment — a finding carrying blocking authority from a required specialist lane keeps its lane attribution and blocking status at all times and must never be merit-weighted below blocking.
6. The moderator records a **`seat_agreement_aggregate`** — `seat_agreement` (`unanimous` / `majority` / `split`) and `max_severity` (per the severity ladder below) — as a triage signal in `## Review checkpoints`. When the aggregate is `split` (or `max_severity` is `high`/`critical` with disagreement on whether it blocks), the council-chair may run **one targeted challenge round** on the disputed claims only.

The council-chair is distinct from the wave-coordinator. The wave-coordinator owns lifecycle routing, readiness, and closure state. The council-chair owns council synthesis and council verdict text.

### Default seat model

The framework default is a two-phase structure:

**Phase 1 — Adversarial primer (universal):**
- `red-team` — always runs first in `council-adversarial-primer` mode; not a configured fixed seat but a protocol-defined universal role present in every Wave Council regardless of `fixed_seats` configuration

**Phase 2 — Fixed seats (run after receiving the Phase 1 primer):**
- `architecture-reviewer`
- `security-reviewer`
- `qa-reviewer`
- `reality-checker`
- one rotating domain seat selected from repo-local evidence, such as `performance-reviewer`, `docs-contract-reviewer`, `release-reviewer`, or an applicable persona

Projects may adapt the rotating-seat policy locally, but the non-waiver rule is framework-wide: **Wave Council may summarize or escalate specialist findings, but it may not waive blocking required lanes by itself.**

## Archetype Council Meta-Review (Optional)

A third adversarial-review primitive, complementary to `red-team` (single-stance, in isolation) and Wave Council (role-based specialist seats). The **Archetype Council** runs orthogonal stance-based seats (Sun Tzu, Yoda, Spock, Marcus Aurelius, Feynman; with documented Hemingway / Munger swap-ins) and is invoked **optionally** by the operator. It does not gate Prepare wave, Review wave, or Close wave and does not record lifecycle signoffs. Reach for it when the artifact's load-bearing surface is AC text precision, prose, decision narrative, or naming. Required Wave Council phases still follow `wave_review.enabled` plus the explicit delivery mode; Archetype Council runs *in addition*, not in place of. Seed: `236-archetype-council.prompt.md`.

| Surface | When to invoke |
|---|---|
| **`red-team`** alone | A focused artifact needs one sharp challenge before commit; or as Phase 1 primer to Wave Council |
| **Wave Council** | Code, architecture, trust-boundary, implementation-shaped work; mandatory at Prepare when enabled and at Review when the delivery mode/receipt requires it |
| **Archetype Council** | AC text precision, prose drafts, naming decisions, decision narratives; optional and operator-invoked |

## Generic Review Lanes

The framework commonly expects some combination of these lanes in seeded repositories:

- **operator review** — mandatory for all waves; the operator must explicitly approve before `wf_close_wave` is called (see below)
- code correctness and maintainability review
- QA / verification review
- architecture and boundary review
- security review
- performance review
- docs-contract review (`241-docs-contract-reviewer.prompt.md`)
- release / packaging review

## Brief the docs-contract reviewer

Use the current phase’s roster. A role file or contracts index alone adds no obligation. During install or refresh, the renderer supplies a missing canonical role from seed 241 when `required_review_lanes`, `phase_gates.prepare.required_lanes` or `phase_gates.close.required_lanes` requires `docs-contract-reviewer`. Preserve any project designation and local instructions. The renderer owns only the executable review evidence region in an existing registered role.

When the roster selects the lane, including by request or risk, the coordinator briefs a fresh independent reviewer. Supply the project’s designated instructions first, including the local role at `docs/agents/docs-contract-reviewer.md` when applicable. If the project has no role, supply the entire installed `.wavefoundry/framework/seeds/241-docs-contract-reviewer.prompt.md`. Dispatch never creates files. The read-only helper `review_policy.docs_contract_brief(root, designated=...)` returns the source path and full instructions. Pass the project’s repository-relative role path when it designates one.

To keep a project designation through installation, list the reviewer and its document in the Role and Doc columns of `docs/agents/README.md`, or declare `Role: docs-contract-reviewer` near the top of the role file in `docs/agents/` or `docs/reviews/`. A path supplied only at dispatch takes precedence over an unmodified generated default. Rendering cannot discover that one-time choice.

If designations conflict or the chosen instructions are missing, incomplete or unreadable, report the source and leave the lane outstanding. Resolve the conflict or restore the source before retrying. Only the coordinator records the result under seed 209. A writer’s or QA reviewer’s TechDocs page check cannot satisfy this lane.

## Agent Harness Core

All review lane participants share a common grounding contract defined in `209-agent-harness-core.prompt.md`. This seed defines:
- Evidence grounding table (repository evidence over memory; stricter project rules win; missing docs = gap to record)
- Briefing packet required fields: `wave_id`, `phase`, `change_ids`, `trust_boundaries_touched`, `files_in_scope`
- Finding record schema including `reachability` and `confidence` fields
- Executable Evidence Records for material approvals and blocking findings
- The ordered five-way actionability gate: `do_now`, `maybe_later`, `dont_do_later`, `not_issue`, or `security_unsettled` (a real finding whose attacker reachability or authority delta is unknown, or whose impact or containment is unknown under a named authority domain; not terminal, it holds `operator-signoff` withheld until settled)
- Reachability labels and coordination behaviors (narrow scope, no self-approval, split questions, parallel merge and deduplicate, gapfill pointer)

All participants must reference `209-agent-harness-core.prompt.md` for the briefing packet, finding, executable-evidence, safe-execution, finite-risk-budget, and actionability contracts. Material behavioral claims exercise the public/registered path and name selected transition/interleaving cells when stateful; lanes record evidence and semantic facts, the moderator synthesizes them, and the validator derives disposition, blocking, and review depth. Severity, repair size, and reviewer preference do not replace that gate.

## Inferential Sensor Lanes

Inferential sensors are LLM-run reviewer agents that assess semantic quality. The framework ships these canonical inferential sensor seeds:

| Lane name (= `required_review_lanes` key) | Seed |
|---|---|
| `architecture-review` | `214-architecture-reviewer.prompt.md` |
| `security-review` | `213-security-reviewer.prompt.md` |
| `performance-review` | `212-performance-reviewer.prompt.md` |
| `code-review` | `221-code-reviewer.prompt.md` |

## Harness Specialist Table

Harness specialists are invoked by the coordinator or council-chair for targeted analysis. They are not required review lanes by default — they are activated by policy or coordinator decision.

| Specialist | Seed | Modes |
|---|---|---|
| `senior-engineering-challenger` | `217-senior-engineering-challenger.prompt.md` | `plan-challenge`, `delivery-challenge` |
| `environment-auditor` | `218-environment-auditor.prompt.md` | (single mode) |
| `operating-surface-gardener` | `219-operating-surface-gardener.prompt.md` | (single mode) |
| `reality-checker` | `216-reality-checker.prompt.md` | `assumption-audit`, `finding-validation`, `implementation-challenge` |
| `red-team` | `225-red-team.prompt.md` | `abuse-path-review`, `failure-pressure-test`, `option-challenge`, `technology-evaluation`, `workflow-challenge`, `feature-definition-challenge`, `design-provocation`, `council-adversarial-primer`, `council-seat` (non-exhaustive) |

## Question Ownership

Use this table to route questions to the correct lane:

| Question type | Assigned lane |
|---|---|
| Is this code correct? Does it satisfy the AC? | `code-review` |
| Can an attacker reach this code? What is the reachability? | `security-reviewer` |
| Is this assumption evidenced or fabricated? | `reality-checker` (`finding-validation` mode) |
| Is this plan internally consistent and pressure-tested? | `senior-engineering-challenger` (`plan-challenge` mode) |
| Is the delivered result genuinely complete? | `senior-engineering-challenger` (`delivery-challenge` mode) |
| What is the operating surface health? | `environment-auditor` |
| Is the project's agent-operating surface drifted? | `operating-surface-gardener` |
| How can this design/decision/workflow be broken, bypassed, or improved by a competing alternative? | `red-team` (mode depends on artifact: `abuse-path-review`, `failure-pressure-test`, `option-challenge`, `workflow-challenge`, etc.) |
| Which library/framework/tool is the best fit before we commit? | `red-team` (`technology-evaluation` mode) |
| Is this the right feature to build? | `red-team` (`feature-definition-challenge` mode) |

### Declaring required lanes

Projects declare which lanes are required in `docs/workflow-config.json`:

```json
{
  "required_review_lanes": ["security-review", "architecture-review"]
}
```

`wf_review_wave` reads this config and includes all declared lanes in `required_lanes` alongside the always-required operator lane. `wf_close_wave` blocks if any declared lane lacks a recorded signoff.

`required_review_lanes` lanes apply at readiness (Prepare) and delivery (Review and Close). A lane that can only judge one phase is declared under `phase_gates` instead: `"phase_gates": {"close": {"required_lanes": ["release-review"]}}` requires it at delivery only, `phase_gates.prepare.required_lanes` at readiness only. Prepare reports delivery-only lanes and records them on a `- Required delivery lanes:` line after `- Required review lanes:` in the wave record (written only when the rosters differ). A `required_review_lanes` value that is not a list is a config error that lint and the lifecycle gates report, never an empty roster.

Projects that enable Wave Council should also declare an explicit council policy in `docs/workflow-config.json`, for example:

```json
{
  "wave_review": {
    "enabled": true,
    "delivery_mode": "targeted",
    "evidence_section": "## Review Evidence",
    "transition_policy": "applies-from-next-prepare",
    "phases": {
      "prepare": {
        "signoff_key": "council-readiness",
        "moderator_role": "council-chair"
      },
      "review": {
        "signoff_key": "council-delivery",
        "moderator_role": "council-chair"
      }
    }
  }
}
```

`transition_policy` controls rollout for waves already in flight. The framework default, `applies-from-next-prepare`, means:

- the next `Prepare wave` pass must record `council-readiness` when its receipt requires readiness Council
- waves already past readiness still require the delivery-phase council pass before closure when the receipt selects it
- closure does not retroactively require a readiness signoff for a wave that has never recorded one, carries no published review-policy receipt, and whose event ledger is readable. A wave becomes governed by publishing a receipt — normally at `Prepare wave`, but also through `wf_mark_ac(state='~')` on a wave that uses external review evidence with `wave_review` configured, which can publish a receipt from an empty ledger.

### Recording signoff

After running an inferential sensor, record its verdict (on a declared wave, a typed approval event via `wf_review_event`, projected into `## Review Evidence`; only legacy prose waves write the line into the `## Review Evidence` section of `wave.md` directly) using this format:

```
- security-review: approved
- architecture-review: approved-with-notes (medium — no boundary violations; layering-rules.md absent)
- performance-review: needs-revision (high — O(n²) loop in chunker.py:142)
```

The format is: `- <lane-name>: <verdict> [(<severity> — <one-line summary>)]`. The severity annotation is required when severity is `medium` or above.

When the current receipt requires Council for a phase, record its machine-readable council signoff the same way (on a declared wave, typed approval events via `wf_review_event`, projected into `## Review Evidence`; only legacy prose waves write the lines into the **same** `## Review Evidence` section directly):

```
- council-readiness: approved (moderator: council-chair — seats aligned on scope, lane selection, and protected surfaces; prepare-council verdict recorded with structured fields)
- council-delivery: approved-with-notes (moderator: council-chair — ship path accepted; follow-up docs-contract work noted)
```

Keep the detailed narrative synthesis in `## Review checkpoints`. At minimum, record:

- the full seat roster for the phase, including the rotating fifth seat — the seats actually run, each at most once, never a pasted template roster
- per-seat findings (or an explicit no-findings note) for every rostered seat, so the roster is corroborated by evidence somewhere other than the verdict line itself
- the moderator's synthesis summary
- any material disagreements between seats
- how those disagreements were resolved, or why they remain unresolved

This preserves a single machine-readable evidence location while leaving tradeoff reasoning in the wave narrative.

### Severity levels

Each inferential sensor verdict includes a `severity` field. Levels and their meaning:

| Level | Meaning |
|---|---|
| `critical` | Reproducible critical observable impact or authority delta on a supported path |
| `high` | Reproducible material observable impact or authority delta on a supported path |
| `medium` | Limited or conditional impact supported by evidence |
| `low` | Low-impact drift or quality concern supported by evidence |
| `none` | No findings |

Severity is a triage signal, not a disposition or blocking decision. Classify it from supported reachability, observable impact, containment, and authority delta per seed 209; do not infer it from the defect-class label. When `max_severity` is `critical` or `high`, `wf_review_wave` emits a `high_severity_finding` advisory diagnostic to direct operator attention before closure.

## Operator Review Lane

The operator review lane is required for every wave. It gives the operator an opportunity to do manual testing, spot-checks, or any other review before the wave is permanently sealed. Approval is satisfied by either of two paths:

1. **Operator-initiated close** — the operator explicitly asks to close the wave (e.g., "close the wave", "yes, close it") in the current session. This constitutes implicit approval.
2. **Agent-prompted approval** — the agent asks the operator for review approval before calling `wf_close_wave`. The prompt should invite the operator to do any manual tests or review they want. The operator's positive confirmation is the approval.

When the agent is about to call `wf_close_wave(mode="create")` and the operator has not already issued a close request in the current session, the agent **must** pause and ask for operator approval before proceeding.

The machine-readable marker for this lane is the line `operator-signoff: approved` in the `## Review Evidence` section of `wave.md` (on a declared wave, a typed operator approval event via `wf_review_event`, projected into `## Review Evidence`; only legacy prose waves write the line directly). `wf_review_wave` returns a lint error if this marker is absent, and `wf_close_wave` blocks until it is present.

## Security Reachability Labels

When recording security findings, use the generic reachability labels defined in `209-agent-harness-core.prompt.md`:

| Label | Meaning |
|-------|---------|
| `reachable-from-caller-input` | An attacker or untrusted caller can reach this code through normal API or tool inputs |
| `reachable-from-untrusted-content` | The vulnerable behavior is triggered by content read from an untrusted source (e.g. user files, repository content, config) |
| `not-externally-reachable` | The code path is only reachable from internal or trusted caller contexts |

Example exploit-chain: a finding rated `low` for unsafe regex and a finding rated `medium` for missing escape together compose to `high` if an attacker can supply a crafted file name that reaches the regex via the untrusted-content path.

## Stateful Logic And Re-Entrant Review (Shared Heuristic)

Seeded closure and review prompts (`190-close-wave.prompt.md`, `docs/prompts/review-wave.prompt.md`) should steer `code-reviewer` and `qa-reviewer` toward bugs that only appear across **repeated calls** or **incomplete branches**:

- **Per-key mutable state** (dictionaries, caches, grace timestamps): reviewers should verify **set / clear / leave unchanged** on **every** exit from the control-flow region that references the state, including `else` arms when a boolean gate (for example `powerStateChanged`) splits mismatch vs match paths.
- **Re-entrancy**: if a function runs every step, tick, or timer fire, reviewers should ask what happens to that state when the **same** external condition holds on consecutive calls (stale timestamps, leaked entries).
- **Parallel helpers**: when two functions implement the same policy (for example `*WithDelays` vs a simpler checker), reviewers should compare them for **symmetry** unless the spec records an intentional difference.

This complements **docs-contract review** (behavior contract vs code): contract review catches documented invariants; **code review** catches branch gaps the behavior contract did not yet encode.

## Relationship To Personas

- Personas may add specialized domain context to a review, but they do not replace the repository's generic review gates.
- Repo-local policy should decide when persona participation is selected during readiness evaluation and whether those persona findings are gating.
- Shared framework guidance assumes persona lanes can be required both before implementation and again at final review when the delivered behavior warrants it.
- An applicable persona may also serve as the rotating fifth Wave Council seat when the repo-local council policy says persona evidence is part of the decision.

## Seeded Repository Expectations

Init and upgrade should generate or refresh review docs in the repository that define:

- the actual reviewer roles available in the repository
- whether Wave Council is enabled and, if so, which phases and seat templates are required
- which change types trigger which review lanes
- how the readiness evaluation selects implementer lanes, reviewer lanes, and persona lanes before implementation begins
- how the readiness evaluation selects or confirms the rotating fifth Wave Council seat
- what evidence each reviewer should inspect
- which reviewer, council, and persona outputs are gating for readiness and closure

In a seeded project, that local source of truth lives in `docs/contributing/review-and-evals.md` plus related agent-role docs.

## Related Docs

- `.wavefoundry/framework/seeds/001-framework-lifecycle-overview.md`
- `docs/contributing/review-and-evals.md`
- `docs/contributing/agent-team-workflow.md`
