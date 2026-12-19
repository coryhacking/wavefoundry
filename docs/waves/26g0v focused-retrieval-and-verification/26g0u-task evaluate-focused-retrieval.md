# Does a focused retrieval reminder improve verified answers?

Spec ID: `26g0u-task evaluate-focused-retrieval`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-19
Wave: 26g0v focused-retrieval-and-verification

## Rationale

The [decision pilot](../../reports/workflow-decision-pilot.md) tied. In the [code experiments](../../reports/orchestration-code-experiments.md), focused reads returned 42–55% less MCP text on two bounded jobs with the same verified results. Workers had filenames and symbols. On one job they made eight or nine source calls instead of three. Ordinary debugging already used outlines. We need to know whether an extra reminder helps when the worker has to find the code.

## Product Intent

Maintainers can tell when a shorter read actually reduces the work needed to give a developer a correct, supported answer. AC-2 through AC-5 separate the benefit of a reminder from the effect of an easy example, hidden hints or a weaker check. A credible decision to keep existing instructions is useful.

## Requirements

1. Compare the current project instructions with the same instructions plus only the reminder below. Preserve seed 020 retrieval rules, seed 180 exploration order, Investigator validation, host permissions and independent review. Let either worker expand to all relevant code. Give both the same request, allowed tools, verification obligations and fresh context on the same source revision. No forced broad reads, answer hints or line budgets.
2. Before dispatch, freeze eight unseen tasks in at least three areas outside the earlier page, record layout and ledger examples. Use two direct lookups, two bounded behavior questions in large files, two cross-file problems with a hidden dependency and two degraded cases covering stale evidence and an unavailable check. Include one example where a plausible passing check misses the decisive branch. Simulate degraded conditions with isolated fixtures. Never impair the live index or disable a host.
3. An independent author fixes the expected answer or precise limit, required evidence, allowed alternatives and a discriminating check for each case. Both groups must substantiate direct facts from current sources and run a safe representative check for executable claims when available. Score unsupported success as failure even if the answer happens to be right. Keep the key from participants and the condition labels from the scorer.
4. Repeat every pair in fresh sessions with the order reversed. Record the first answer and any correction separately. Account for the added instructions, discovery, all returned tool text including outlines, errors, shell checks and retries, and answer text. Keep elapsed time, calls, corrections, measured tokens and spend separate. Mark missing observations unknown. Distinguish replay estimates from observed totals.
5. Recommend a targeted follow-up only if both passes show lower total observed text across the four bounded and cross-file cases, with a reduction in at least three of those four cases on each pass. Require correct supported results or justified limits on every candidate case, no new permission or verification failure and no repeated increase in median completion time or total correction turns across the eight cases. Publish tradeoffs for direct and degraded cases separately. Reject a quality regression. Keep current instructions on ties or mixed outcomes. Missing decisive observations make a benefit claim inconclusive.

**Trial reminder**

> Start with the smallest source that can answer the question. Follow callers, overrides and dependencies that could change the answer. Widen the read when necessary. Check the result against an example that would distinguish the leading alternatives. Say what remains unverified.

## Scope

The coordinator owns the sanitized report and the update to [arc 26f2c](../../arcs/26f2c%20prompt-first-orchestration/arc.md). Workers may use disposable fixtures and read current project files. Use existing tools. Retain task descriptions, source identifiers, checks and counts without raw conversations, private source excerpts or credentials.

Keep AGENTS.md, seeds, prompts, roles, hooks, configuration, tools, model selection and production behavior unchanged. No new service, telemetry, vendor, Rust dependency or cross-project access. A favorable result would justify proposing a separate change.

## Acceptance Criteria

- [x] AC-1: The frozen packet identifies eight new cases, source revisions, a hidden key and independent checks. A reviewer can demonstrate why the misleading passing check is insufficient.
- [x] AC-2: A manifest accounts for 32 attempts across eight cases, two conditions and two orders. It identifies any mismatch, failed dispatch or missing result without excluding it silently.
- [x] AC-3: Blind scoring records evidence coverage, answer quality, first-pass errors, safe holds and corrections. It rejects an unsupported success and accepts justified expansion to a dependency.
- [x] AC-4: A reviewer can recompute per-case and per-pass totals and the recommendation from the report, including navigation and verification overhead. Missing decisive measurements cannot produce a win.
- [x] AC-5: The report, arc and offline overview agree on limits and next steps. The study inventory confirms that no standing instruction or setting changed.

## Tasks

- [x] Check measurement availability, source identities and isolation before freezing the packet and key.
- [x] Run the matched sessions and reversed repeats. Record missing evidence and failed attempts.
- [x] Score blind, validate controls, then reveal conditions and reconcile totals.
- [x] Publish the decision and exceptions. Refresh and check the offline overview.

## Agent Execution Graph

| Workstream | Owner | Depends On | Notes |
| --- | --- | --- | --- |
| Cases and key | Independent author | — | Prove the check distinguishes the wrong answer |
| Baseline | Fresh workers | Cases and key | Current guidance |
| Candidate | Separate fresh workers | Cases and key | Add only the reminder |
| Scoring | Independent evaluator | Baseline, Candidate | Score before revealing labels |
| Decision | Coordinator | Scoring | Publish the results and update the arc |

## Serialization Points

Freeze the inputs and source before either condition. Alternate which condition goes first and avoid competing timed runs. Score both passes before unblinding. The coordinator integrates the report before regenerating the overview.

**Review targets (repo-relative paths):**

- `docs/reports/focused-retrieval-and-verification.md`
- `docs/arcs/26f2c prompt-first-orchestration/arc.md`
- `docs/arcs/26f2c prompt-first-orchestration/arc-prompt-first-orchestration.html`

## Affected Architecture Docs

None. This is a read-only evaluation of existing retrieval and verification behavior.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Prevent a trivial check from masking a mistake |
| AC-2 | required | Compare equivalent work |
| AC-3 | required | Protect answer quality |
| AC-4 | required | Account for the extra work |
| AC-5 | required | Keep results separate from rollout |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-19 | Planned after the workflow pilot closed. No trials started. | [Earlier experiments](../../reports/orchestration-code-experiments.md) |
| 2026-12-19 | Readback: Compare ordinary answers with a single reminder across 32 attempts. A default-only check can miss an override. Require the caller result and count discovery and verification in both conditions. AC-1 through AC-5 cover isolation, completeness, scoring, measurement and publication. | Report, arc, offline overview and lifecycle notes only. No rollout. |
| 2026-12-19 | The independent scorer accepted 32 supported answers, caught the shell fallback violation and classified three controls correctly. The reverse pass missed the reduction threshold on all four difficult cases. Earlier material surfaced and two measurements were incomplete. Keep ordinary guidance. | [Report and manifest](../../reports/focused-retrieval-and-verification.md). Independently recomputed row totals, medians, calls and missing entries. Offline overview current. |
| 2026-12-19 | Gapfill: Used local literal checks for startup isolation, source fingerprints, documentation edits, arithmetic and executable probes. Participant 24 disclosed shell search after an empty MCP result. Scored as a procedure failure. | Report, attempt 24 |
| 2026-12-19 | No further trials are scheduled. Restored the original planning handoff after review detected that replacing it with a completion note changed the approved digest. Completion belongs here. | Current review-policy receipt |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-19 | Test one reminder with identical verification in both groups. | Planner default. Current workers can already focus their reads, so the extra words must earn their place. More calls could erase the gain. | Mandating outlines everywhere burdens simple lookups. Repeating the hinted benchmark cannot establish discovery cost. |
| 2026-12-19 | Keep this wave experimental. | Planner default. Repeated quality loss or overhead would rule out advancing the reminder. The operator requested planning only. | Shipping a new rule now would duplicate existing guidance before its value is clear. |

## Risks

Two passes measure repeatability on eight tasks. They cannot establish savings across projects. If the host lacks complete observations, publish the gaps and limit the conclusion to what was measured. Stop a case if verification would require changing live state.

## Session Handoff

Prepare the wave before dispatch. Confirm the host can account for tool responses and elapsed time without retaining sensitive payloads. Keep the decision independent of the general router.
