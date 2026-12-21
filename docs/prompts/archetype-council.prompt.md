# Archetype Review

Owner: Engineering
Status: active
Last verified: 2026-12-20

**Shortcut phrases:** `Archetype review` · `Archetype council`

Run a stance-based council review on an artifact whose load-bearing surface is text precision, prose, decision narrative, naming, or AC formulation. Complementary to the role-based Wave Council; optional and operator-invoked.

---

## When to use this

Reach for Archetype Council when the artifact under review is **text precision**, **prose**, **decision narrative**, **naming**, or **AC formulation** — situations where the Wave Council's specialist seats (architecture, security, qa, reality-checker) are in the wrong shape and the role-based lens leaves orthogonal axes unexercised.

Reach for **Red-team review** (`docs/prompts/red-team-review.prompt.md`) when a single sharp adversarial challenge is the right shape.

Reach for the **Wave Council** when the artifact is code, architecture, trust-boundary, or implementation-shaped. Wave Council remains mandatory at Prepare wave and Review wave when `wave_review.enabled` is true — Archetype Council does not replace it.

| You need to … | Use this |
|---|---|
| Pressure-test an AC table for testable propositions | **Archetype review** |
| Sharpen a README draft for visitor reception | **Archetype review** (with Hemingway swap) |
| Stress-test an ADR's comparison logic | **Archetype review** (with Munger swap) |
| Get one sharp adversarial challenge before commit | **Red-team review** |
| Satisfy `council-readiness` for Prepare wave | **Wave Council** (`Council review`) — Archetype Council does not record this signoff |
| Review a code change for architecture / security / qa | **Wave Council** (`Council review`) |

---

## What this does

`council-chair` chairs five archetypes, each running in isolation against the artifact, then synthesizes across orthogonal stances. Default seats:

- **Sun Tzu** — strategic positioning; unforced losses; pre-positioning ("what ground is undefended?")
- **Yoda** — cognitive readiness; commitment threshold; reader orientation ("what state must the reader be in?")
- **Spock** — logical precision; testable propositions; falsification ("what evidence would falsify this?")
- **Marcus Aurelius** — durability; dichotomy of control; time-axis; scope-of-self ("will this still be right in 18 months?")
- **Feynman** — essentiality; simplicity from understanding; curse-of-knowledge ("what is the simplest version that still does the job?")

The fifth seat (Feynman) may be swapped when the artifact rewards a different stance. Documented swap-ins:

- **Hemingway** — prose craft; "cut every sentence that doesn't move the story" (prose-heavy artifacts)
- **Charlie Munger** — invert; "what would guarantee this fails?" (decision narratives, ADR comparisons)

Operators may invoke other archetypes ad hoc (e.g., `Archetype review with Da Vinci swapped in for Feynman`). Declare the swap up front so the recorded verdict reflects the actual axes exercised.

---

## How to invoke

1. Provide the artifact: a spec, AC table, README draft, ADR, naming decision, or any text-precision-heavy surface.
2. State the invocation: `Archetype review` (default five seats) or `Archetype review with <swap-in> swapped in for <default>` (declared swap).
3. The council runs Phase 0 (moderator declaration) → Phase 1 (optional primer) → Phase 2 (seats in isolation) → Phase 3 (synthesis + verdict).
4. Record the verdict line in the artifact's review section.

---

## Verdict line

Structurally consistent with the existing `prepare-council` verdict so future validator integration is straightforward. **No validator consumes this line in v1** — it is forward-compat scaffolding.

```
- **Archetype Council [archetype-review] — <date>: PASS** (moderator: council-chair; seats: sun-tzu, yoda, spock, marcus-aurelius, feynman; rotating-seat: feynman; strongest-axis: <which seat's findings bound the most must-fixes>; must-fix-count: <n>; advisory-count: <n>)
```

Verdict values: **PASS**, **PASS WITH IN-SESSION FIXES**, **NOT READY**.

---

## Worked example

The Archetype Council was first run during wave `1p31b` against `1p318-enh public-launch-surface-doc-rewrite`'s AC-20 / AC-21 (install walkthrough + Python prerequisite). The pass produced five non-overlapping must-fix findings on ACs that two role-based reviews had already cleared:

- **Sun Tzu** added agent-host MCP-support precheck and named disqualifying download patterns.
- **Yoda** added a walkthrough preview line and closed the abandoned-reader loop on prerequisite-fail branches.
- **Spock** bound AC-20 to named operator-visible signals, bound AC-21 to a testable imperative, and declared the MCP-register inline-vs-handoff scope boundary.

The findings are preserved in `1p318`'s Decision Log under "Three-persona review applied to Req-16 / Req-17 / AC-20 / AC-21" and the individual must-fix decision entries. Re-reading the seed's seat descriptions against those finding IDs is the audit trail for protocol drift.

---

## Relationship to other commands

| Command | When to use |
|---|---|
| **Archetype review** | Optional, operator-invoked, stance-based; AC text / prose / decision narrative / naming |
| **Red-team review** (`docs/prompts/red-team-review.prompt.md`) | Single adversarial stance, in isolation; or Phase 1 primer to Wave Council |
| **Wave Council** (`Council review`) | Role-based specialist seats; required at Prepare wave / Review wave when `wave_review.enabled`; code / architecture / trust-boundary work |
| **Prepare wave** | Lifecycle gate — Wave Council readiness pass is embedded; records `council-readiness` signoff |
| **Review wave** | Lifecycle gate — Wave Council delivery pass is embedded; records `council-delivery` signoff |
| **Evaluate decision** | Architecture / technology decision specifically — produces an ADR |
| **Review plan** | Optional no-signoff stress test of a spec, or current-wave fallback, before or after admission and before implementation (natural-language aliases: **Interrogate this plan**, **Stress-test this plan**); distinct from **Review wave** |

---

## Protocol

See the framework seed `.wavefoundry/framework/seeds/236-archetype-council.prompt.md` for the full protocol: phase shape, seat output schema, moderator synthesis schema, the canonical five seats' stance descriptions, the swap protocol, and the operating invariants.

<!-- wave:executable-review-evidence begin — generated by render_agent_surfaces.py; preserve project-authored content outside this region -->
## Executable review evidence

Follow the canonical **Executable Review Evidence Protocol** in
`.wavefoundry/framework/seeds/209-agent-harness-core.prompt.md` for material
approval claims, blocking findings, review policy and focused repair.
Exercise the public or registered
path when one exists; keep state/interleaving probes within the protocol's
finite risk-selected budget; record expected versus observed evidence and
honest limitations; and never broaden task authority to run destructive,
external, credential-bearing, or cost-bearing probes.

Start delivery review with `wf_review_wave(wave_id=wave_id, phase='implementation')` and
record findings and approvals through `wf_review_event`; never hand-edit
`events.jsonl`. Reviewers supply the load-bearing judgment facts to the
coordinator; a role without lifecycle mutation authority returns those
facts to its coordinator instead of writing wave state.

For each finding, a reviewer also tells the coordinator how the claim was
verified, and the coordinator records it as `evidence.execution_status`.
`executed`: a command, test, probe or handler call ran, and its result is
the observation. `inferred`: the actor read code, documents or earlier
output, or ran a read-only search such as `grep` or `code_read`.
`unverified`: neither: the claim was not run, and was not read far enough
to conclude. `not_applicable`: the state or path the claim concerns does
not exist, and the record cites the contract fact that proves it. Evidence
that was not executed can open and record a finding; it clears no lane and
completes no repair.

The tools enforce `reverification_context_not_fresh`,
`reverification_actor_not_distinct`, and `review_evidence_independence_invalid`
for decidable independence contradictions as protocol policy, not caller
authentication.
<!-- wave:executable-review-evidence end -->
