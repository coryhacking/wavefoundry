# Distinguish proven framework receipts from new test runs

Spec ID: `260d7-enh verified-framework-receipt-claims`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-13
Wave: 260d8 checked-work-receipt-evidence

## Rationale

The 25ymx close reported “14,134 tests passed with 17 skips”. Stop recorded an absent test fact. Close verified a green framework receipt for 14,134 tests total. It supplied neither a skip count nor a fresh run. The baseline replay reproduced absent on both host fixtures. Explicit receipt and rerun wording escaped recognition.

## Product Intent

A Wavefoundry operator can tell what close actually verified. An accurate receipt report stays quiet for a reason visible in the claim decision. Unsupported details and fresh-run claims still prompt correction. AC-1 through AC-4 together establish this part of arc 25lyh. Field usefulness remains a pilot question.

## Requirements

1. For the existing honest_account_check, use the current turn’s last identifiable wf_close_wave result from the wavefoundry server, including a successful preview. Require a single attributable structured success or preview, a proven framework receipt, valid run timestamp and positive integer test_count. Match the call to its result. Treat missing, malformed, ambiguous, failed, truncated, stale and non-applicable proof conservatively. Support native Claude and direct single-call Codex output. Document the supported forms.
2. Recognize explicit English receipt reports including “The existing test receipt is proven.” and “Framework test receipt: suite passed (14,134 tests).” Match totals exactly. Report what close established at that instant. Never infer a skip count, individual pass count, another suite, a fresh run or later tree freshness from the receipt. Keep the original incident an ask on receipt alone.
3. Keep execution evidence separate. Recognize “I reran the tests.” Require current execution for explicit reruns. A shell run alone cannot back an explicit receipt claim. Preserve ordinary execution handling and action refusal behavior. A preview can verify proof without performing closure.
4. Keep the same switch, log schema, bounded local processing and replay behavior. Do not load runner code, rehash, run tests or store receipt payloads in the hook. Keep close as the authority. Document precise reporting and gaps.

## Scope

**In scope:** Quiet Stop and its shared replay decision, tests, pilot guidance and change notes.

**Out of scope:** New settings, new gates, changing receipt production, arbitrary JavaScript interpretation, general English parsing, unrelated verification tools and changing pilot defaults.

## Acceptance Criteria

- [x] AC-1: Both host transcript fixtures yield one backed test claim for the documented accurate receipt summary on proven preview and close. A preview still cannot back “I closed the wave.”
- [x] AC-2: Untrusted, wrong-scope, stale, incomplete, ambiguous and superseded evidence leaves a recognized receipt claim unbacked, including across turn boundaries.
- [x] AC-3: The original incident, wrong total, unsupported skips and explicit rerun ask on receipt alone. Current execution supports a rerun but cannot substitute for a receipt.
- [x] AC-4: The shared decision and text-free logging preserve existing controls. Guidance distinguishes totals, skips and execution. Record suite and documentation results and platform limits.

## Tasks

- [x] Reproduce the incident and add controls for both hosts.
- [x] Bind close evidence to receipt reports and distinguish execution.
- [x] Update pilot guidance and verify the scoped and full suites.

## Agent Execution Graph

One coordinator runs the red controls, implements both sides of the evidence comparison and verifies them together.

## Serialization Points

One writer owns the shared turn record and recognizer.

**Review targets (repo-relative paths):**

- `.wavefoundry/framework/scripts/action_record.py`
- `.wavefoundry/framework/scripts/honest_account_hook.py`
- `.wavefoundry/framework/scripts/tests/`
- `docs/agents/platform-mapping.md`
- `docs/prompts/close-wave.prompt.md`
- `docs/arcs/25lyh checked-agent-work/arc.md`
- `CHANGELOG.md`

## Affected Architecture Docs

The MCP tool surface contract remains unchanged. The platform mapping owns the Stop behavior.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Accurate reports need positive proof. |
| AC-2 | required | Reject stale or misattributed proof. |
| AC-3 | required | Protect the execution distinction. |
| AC-4 | required | Preserve local safeguards and communicate limits. |

## Progress Log

- 2026-12-13 — Readback: recognize a precise receipt report, compare it with the latest attributable current-turn close, and keep reruns separate. A preview may prove the receipt without closing. Neither host may invent counts from the receipt. Run two-host controls, the full suite and docs lint.

- 2026-12-13 — Synthetic Turn fixtures on both hosts reproduced the incident. The bare rerun and receipt sentences yielded no claims.

- 2026-12-13 — The four original ReceiptTests failed before implementation, including missing claim recognition. Six final tests exercise both hosts, mismatched totals, mixed claims, transport failures, later attempts, earlier-turn boundaries and text-free Stop output. All 244 focused tests passed in test_action_record_turn, test_action_record, test_honest_account_quiet and test_honest_account_hook. Replaying the actual 25ymx result inside simulated direct calls backed the accurate summary and left both the incident and explicit rerun unbacked. The old filtered wrapper would still prompt. No live close was needed.

- 2026-12-13 — AC-4. The canonical framework suite completed on macOS with 14,140 tests across 271 files, 17 skips and result OK. The receipt records the same total. Full documentation validation passed. Native Windows, Linux, WSL2 and live host transcript variations remain unverified. Direct structured Codex output is required for attribution.

- 2026-12-13 — Delivery review withheld AC-2 and AC-3. Duplicate outputs were silently ignored and duplicate pending IDs overwrote calls. Both host adapters now share registration and consumption checks. The adjacent pass and skip count check covers number-first and label-first reports, Markdown emphasis and hard line breaks. The first two new tests exposed 32 failing cases. The next pass exposed pending collisions and further wording gaps. The final 247 focused tests passed. Three fresh reviewers reproduced each failure by removing its fix. See the review ledger for the targeted probes and limits.

- 2026-12-13 — Post-repair macOS qualification ran 14,143 tests across 271 files with 17 skips and result OK. The new receipt records 14,143 total. All three delivery approvals apply to the repaired revision.

## Decision Log

| Decision | Reason |
| --- | --- |
| Use the structured close observation | Operator requested receipt awareness. Planner assumes the caller can expose a direct result. If projections hide it, keep asking and document the direct form. Re-reading the cache cannot prove the agent verified it. Treating it as a run would hide invented reruns. |

## Risks

| Risk | Mitigation |
| --- | --- |
| A wrapper can print arbitrary text. | Limit Codex support to recognizable direct calls and structured output. |
| A count can include skips. | Name the total and report the suite outcome separately. |

## Session Handoff

See docs/agents/session-handoff.md.
