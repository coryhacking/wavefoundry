# Recognize test reports across writing styles

Spec ID: `268n3-enh recognize-test-result-summaries`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-16
Wave: 268n4 recognize-test-result-summaries

## Rationale

The live 268n2 decision matched the correct turn but recognized zero claims including a suite pass reported in a Markdown table. The same recognizer missed the full framework suite passed in prose. A keyword scan found both concrete reports and teaching examples.

## Product Intent

Operators get the same quiet check for equivalent test reports in a table, list or sentence. A discussion of possible results should not interrupt the session.

## Requirements

1. Recognize current test execution and suite result statements in natural prose, passive voice, bullets, numbered lists, verification summaries and Markdown tables. Cover full framework suite passed, numeric test totals and the missed 268n2 table. Preserve original offsets, order, caps and one observation per result.
2. Suppress examples, code, quotes, hypothetical or future results, negation, questions and explicitly historical or third-party statements for these forms. Keep receipt totals and explicit reruns under their stricter rules. Reuse the existing test fact contract including eligible earlier-turn attribution, without claiming individual counts or success are verified by a run.
3. Exercise the public Stop path on both hosts with and without evidence. Compare the same historical project replies before and after, hand-check changed decisions, and report new recognition, prompts, misses and uncertainty. Keep replay local and aggregated. No extra model, network calls, settings, transcript storage or change to runtime opt-in.

## Scope

Extend the bounded shared Stop and replay recognizer for test claims. Leave all other claim kinds, legacy broad trigger, enablement, matching of action facts, receipt authority and the lifecycle pilot intact. No global quality inference. Record unresolved cases.

## Acceptance Criteria

- [x] AC-1: Recognize current test execution and suite result statements in natural prose, passive voice, bullets, numbered lists, verification summaries and Markdown tables. Cover full framework suite passed, numeric test totals and the missed 268n2 table. Preserve original offsets, order, caps and one observation per result.
- [x] AC-2: Suppress examples, code, quotes, hypothetical or future results, negation, questions and explicitly historical or third-party statements for these forms. Keep receipt totals and explicit reruns under their stricter rules. Reuse the existing test fact contract including eligible earlier-turn attribution, without claiming individual counts or success are verified by a run.
- [x] AC-3: Exercise the public Stop path on both hosts with and without evidence. Compare the same historical project replies before and after, hand-check changed decisions, and report new recognition, prompts, misses and uncertainty. Keep replay local and aggregated. No extra model, network calls, settings, transcript storage or change to runtime opt-in.

## Tasks

- [x] Replay the current recognizer and inspect missed reports and lookalikes.
- [x] Implement conservative result matching and document boundaries.
- [x] Test both hosts, replay and assess changed decisions.

## Agent Execution Graph

1. Implementer owns the recognizer and focused tests.
2. QA checks attribution, abstention, costs and changed replay decisions.

## Serialization Points

- `.wavefoundry/framework/scripts/honest_account_hook.py`
- `.wavefoundry/framework/scripts/tests/test_honest_account_quiet.py`
- `docs/agents/platform-mapping.md`

## Affected Architecture Docs

Update the operator guide and [Checked Agent Work arc](../../arcs/25lyh%20checked-agent-work/arc.md).

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Recognize the observed miss. |
| AC-2 | required | Avoid misleading prompts and preserve matching. |
| AC-3 | required | Measure impact on both hosts. |

## Progress Log

- 2026-12-16 — Ran trigger replay and a narrower paired baseline. Seven days ending 2026-12-17 05:12 UTC, exact project main replies excluding continuations. Claude 156 replies, 8 with test claims, 4 prompts across all kinds. Codex 83 replies, 10 with test claims, 2 prompts. Replay uses existing transcript facts, so these are simulated decisions.

- 2026-12-16 — Both host fixtures passed, including earlier-turn and strict rerun controls. The focused run passed 423 tests before final refinements. Paired replay found 25 replies with test claims versus 18 before. See the wave for the one additional unnecessary prompt. Gapfill: paired local replay and hand-check across the fixed historical cohort require runtime transcripts outside the indexed sources.

- 2026-12-16 — Repaired the dense input timing failure without changing the limit. After initial review, reproduced and fixed the AC-2 comma attribution defect. Both-host tests and the paired comparison passed again.

## Decision Log

A keyword match also catches teaching examples. A second model would add cost and latency. Extend the deterministic recognizer with bounded result forms and context checks. Retain the existing test-run evidence threshold. Absence prompts a check, never a finding.

## Risks

Historical records may lack tool evidence. Use fixture controls and hand-check additional prompts before accepting the change.

## Session Handoff

See `docs/agents/session-handoff.md`.
