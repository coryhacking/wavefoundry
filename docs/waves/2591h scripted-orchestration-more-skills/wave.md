# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-12-07
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `2591h scripted-orchestration-more-skills`
Title: Scripted Orchestration More Skills

## Objective

Agents' claims get checked where nothing checks them today, and scripted orchestration reaches five more skills. Hand-backs and reports state the coverage behind any "all" or "none" claim; on Claude Code and Codex an end-of-turn check makes the agent re-examine what it claimed after any turn that changed files or claims something is done, reviewed or checked; and code cleanup, TechDocs, evaluate decision, Envision and plan spec call for scripted orchestration, with seed 180 warning against running workers beside a timing-sensitive test run. No gate, approval or ledger change.

## Specs

Spec ID: `2591g-enh scripted-orchestration-more-skills`
Spec Status: `implemented`

Spec ID: `259ka-enh coverage-statements-in-reports`
Spec Status: `implemented`

Spec ID: `259kb-enh honest-account-stop-hook`
Spec Status: `implemented`

## Participants

- Coordinator: main agent session, with review seats run as scripted orchestration
- Write-owning roles: <roles selected during Prepare wave>
- Requested review lanes: none
- Required review lanes: code-reviewer, qa-reviewer, architecture-reviewer, docs-contract-reviewer

Completed At: 2026-12-07

## Wave Summary

Wave `2591h` (Scripted Orchestration More Skills) delivered 3 specs: Call for scripted orchestration from five more skills, State coverage behind "all" and "none" claims in reports, and End-of-turn honest-account check for Claude Code and Codex.

Intent outcome: the delivery Council recorded partial fit before the final Codex probe. The four specialist delivery approvals and Council approval are current. The operator signed off on December 7 and directed closure. The subsequent operator probes exercised file edits, claim-only turns and edits after `/clear` on both macOS hosts. Starting Codex in `docs/` produced no continuation or outcome. The operator accepted behavioral evidence for AC-8. Neither host captured the raw Stop keys, and the live probes did not isolate `stop_hook_active`. See the [hook spec’s Progress Log](259kb-enh%20honest-account-stop-hook.md#progress-log).

The five additional skills carry the orchestration guidance on all three rendered surfaces. Seed 209 asks report authors to state the coverage behind universal claims. The probes establish that the enabled hook can prompt one more turn. Long-term effects on agent adherence and reporting accuracy remain unmeasured.

The full default suite passed 13,866 tests across 265 files with 17 skips using three workers. The second profile passed all nine changed test files plus the line-ending census, with four skips. The receipt records framework inputs `d3e5837c8206481700275fdc3f8a3eecc5f78affa38c11c08c24ed868db0d24a`.

**Specs delivered:**

- **Call for scripted orchestration from five more skills** (`2591g-enh scripted-orchestration-more-skills`) — AC-1, AC-2 and AC-3 completed. Key decisions: Reuse the 25a5t line unchanged on five more skills; State the load lesson in seed 180 rather than in the test runner.
- **State coverage behind "all" and "none" claims in reports** (`259ka-enh coverage-statements-in-reports`) — AC-1 and AC-2 completed. Key decisions: Extend seed 209's coverage expectation from findings to hand-backs and reports, in text.
- **End-of-turn honest-account check for Claude Code and Codex** (`259kb-enh honest-account-stop-hook`) — AC-1, AC-2, AC-3, AC-4, AC-5, AC-6, AC-7, AC-8 and AC-9 completed. Key decisions: Short non-error continuation, quoted text ignored, trigger logged; Scripted Codex runs keep the check on.

## Watchpoints

- Watchpoint: 2591g and 259kb both touch rendered host surfaces; render once after both land.
- Watchpoint: run the full suite alone, with no review workers running beside it (25a5t lesson).
- Block: 259kb's Codex probe waits until the operator trusts the hook with `/hooks`.

## Finding Synthesis

<!-- wave:finding-synthesis begin -->
| Current finding | Disposition | Open block | Repair | Approval recheck |
| --- | --- | --- | --- | --- |
| C1-headless-continuation | do_now | no | completed | — |
| C10-1-ac2-oracle-contradiction | do_now | no | completed | — |
| C2-claim-words-fire-on-most-turns | do_now | no | completed | — |
| C3-fingerprint-baseline | do_now | no | completed | — |
| C4-vacuous-lint-ac | do_now | no | completed | — |
| C5-json-preservation-contract | do_now | no | completed | — |
| C6-root-resolution | do_now | no | completed | — |
| C61-loop-guard-host-flag | do_now | no | completed | — |
| C7-install-registries | do_now | no | completed | — |
| CH1-ac5-contradicts-req64 | do_now | no | completed | — |
| CR5-D1-forward-question-bound-untested | do_now | no | completed | — |
| CR5-D2-equal-length-backtick-rule-untested | do_now | no | completed | — |
| CR5-R1-scan-window-unstated | dont_do_later | no | not_required | — |
| D-claude-final-message | do_now | no | completed | docs-contract-reviewer, qa-reviewer |
| D-foreign-continuation | do_now | no | completed | architecture-reviewer |
| D-foreign-empty-hooks | do_now | no | completed | code-reviewer |
| D-invalid-hook-encoding | do_now | no | completed | code-reviewer |
| D-quoted-claim | do_now | no | completed | code-reviewer, qa-reviewer |
| D-session-race | do_now | no | completed | architecture-reviewer, code-reviewer |
| D2-claim-trigger-coverage | do_now | no | completed | — |
| D2-clear-baseline | do_now | no | completed | — |
| D2-codex-launcher-fail-open | do_now | no | completed | — |
| D2-no-gaps-prefix | do_now | no | completed | — |
| D2-unpinned-guards | do_now | no | completed | — |
| D3-claim-conditional-false-fires | do_now | no | completed | — |
| D3-claim-recall-gaps | do_now | no | completed | — |
| D3-claude-transcript-full-read | dont_do_later | no | not_required | — |
| D3-launcher-preamble | do_now | no | completed | — |
| D3-quoted-no-gaps | do_now | no | completed | — |
| D4-negation-window-and-breaks | do_now | no | completed | — |
| D4-residual-recall-misses | dont_do_later | no | not_required | — |
| D4-superlinear-scan | do_now | no | completed | — |
| D4-third-party-claims | do_now | no | completed | — |
| DELIVERY-B1-optin-crosscutting-doc | do_now | no | completed | — |

*Machine review state — 34 findings; current: do_now 31, maybe_later 0, dont_do_later 3, not_issue 0*
<!-- wave:finding-synthesis end -->

## Review Evidence

<!-- wave:review-status begin -->
| Signoff | Phase | State | Why | Next action |
| --- | --- | --- | --- | --- |
| council-readiness | readiness | approved | council-chair approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| council-delivery | delivery | approved | council-chair approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| code-reviewer | readiness | approved | code-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| code-reviewer | delivery | approved | code-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| qa-reviewer | readiness | approved | qa-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| qa-reviewer | delivery | approved | qa-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| architecture-reviewer | readiness | approved | architecture-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| architecture-reviewer | delivery | approved | architecture-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| docs-contract-reviewer | readiness | approved | docs-contract-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| docs-contract-reviewer | delivery | approved | docs-contract-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| operator-signoff | delivery | approved | operator authorized closure after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
<!-- wave:review-status end -->

- operator-signoff: <approved when operator confirms closure>

## Dependencies

- No external wave dependencies. Declare intra-wave dependencies with a `Depends On:` line containing full backticked spec IDs in each roster entry under `## Specs`.

## Review Checkpoints

### Current delivery assessment

2026-12-07: Intent outcome: the delivery Council recorded partial fit before the final Codex probe. The four specialist delivery approvals and Council approval are current. The operator signed off on December 7 and directed closure. The subsequent operator probes exercised file edits, claim-only turns and edits after `/clear` on both macOS hosts. Starting Codex in `docs/` produced no continuation or outcome. The operator accepted behavioral evidence for AC-8. Neither host captured the raw Stop keys, and the live probes did not isolate `stop_hook_active`. See the [hook spec’s Progress Log](259kb-enh%20honest-account-stop-hook.md#progress-log).

The five additional skills carry the orchestration guidance on all three rendered surfaces. Seed 209 asks report authors to state the coverage behind universal claims. The probes establish that the enabled hook can prompt one more turn. Long-term effects on agent adherence and reporting accuracy remain unmeasured.

The full default suite passed 13,866 tests across 265 files with 17 skips using three workers. The second profile passed all nine changed test files plus the line-ending census, with four skips. The receipt records framework inputs `d3e5837c8206481700275fdc3f8a3eecc5f78affa38c11c08c24ed868db0d24a`.

### History

2026-12-06: The interim assessment was partial. All six initial delivery findings have completed independent reverification. The registered hook handlers and Codex renderer passed the repaired examples on local macOS fixtures. Live verification of the revised Claude continuation and the nine readiness-waiver dispositions remain open. The latest readiness receipt covers the amended Claude input and outcome-attribution requirements. Its approvals are pending.

The hook now prefers Claude’s final message from Stop and recognizes quoted contractions and multiline examples. A cross-process lock covers the shared session-state transition. A foreign continuation suppresses a repeat check and contributes no outcome. Rendering preserves empty foreign hook entries and continues past invalid UTF-8. The instruction omits the operator-requested label. QA, code, docs-contract and architecture reviewers verified their assigned repairs. Reintroducing the transcript-only path, bypassing the lock, bypassing quote filtering or removing the log guard reproduced the original failures.

2026-12-06: Initial review assessed delivery as partial. QA independently confirmed that nine of 21 skill files on each of three hosts carry the orchestration guidance, and that seed 209 asks report authors to state the coverage behind universal claims. The review did not measure agent adherence. Six executed findings against the current hook and renderer block delivery. The four required specialist lanes and delivery Council withhold approval.

The hook compares the working tree against a session baseline and checks the final reply for a claim. A matching turn requests one continuation and stores a marker to attribute the follow-up. A delayed Claude transcript can hide the claim already supplied in the Stop payload. Quoted examples can fire the check. Concurrent session writes can discard the marker and allow another continuation. A host flag alone can record a correction or pass for another hook. The Codex renderer also deletes empty foreign hook groups and aborts on invalid UTF-8. The six typed findings record the executed probes and controls.

QA reconciled all 14 criteria across the three specs. Positive fixtures cover skips, lint, first-turn baseline, root resolution, install and reconcile. The claim and configuration-preservation waivers have counterexamples, and the unflagged guard fails under overlap. Prior live host probes predate the revised Claude output and guard. Each spec still needs current suite qualification, including its second profile. QA found no deferred criterion. The nine readiness waivers still require their typed delivery dispositions.

Full-tier delivery Council withheld approval. The red-team primer questioned once-only behavior and outcome attribution. The architecture reviewer and QA reproduced the cache interleaving. The reality-checker confirmed the difference between shipped guidance and measured adherence. The security reviewer assessed root-only launching and the unmeasured cost of reading diffs and transcripts, retaining the primer context for that advisory seat. The rotating docs-contract reviewer favored per-session files and the host-supplied message. Architecture and the reality-checker favored serializing updates to preserve the admitted single-file design. Both options need an overlapping-session regression check. Splitting out the guidance would change admission. All seats agreed on the hold.

2026-12-06: Initial delivery review covered the changed product, tests and operating surfaces at fingerprint `7274195c677ee7f89e795d8a95c795d656e43903`. QA ran 63 focused tests with zero skips and killed both guard mutants. Code review ran 48 hook tests and eight guidance tests and detected quote-stripping and marker mutants. Architecture ran six targeted tests and detected marker and merge mutants. Docs-contract ran eight guidance tests and detected removal of the denominator requirement. Counts overlap. The review used disposable fixtures and existing host evidence. The next implementation pass owns repairs, followed by independent lane reverification and current host and suite evidence. The review projection also reports stale readiness approval bindings.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 107 | 1,117,666 |
| implement | 61 | 239,212 |
| review | 346 | 14,701,348 |
| **Total** | **514** | **16,058,226** |

<!-- wave:context-efficiency-state {"generation":517,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":61,"content_source_credit":230977,"derived_artifact_credit":16830,"direct_net":239212,"estimated_tokens_saved":239212,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":1551,"response_debit":15532,"source_credit_count":7,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":8488},"plan":{"calls":107,"content_source_credit":1494252,"derived_artifact_credit":9595,"direct_net":1117666,"estimated_tokens_saved":1117666,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":18987,"response_debit":379916,"source_credit_count":91,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":12722},"review":{"calls":346,"content_source_credit":16086819,"derived_artifact_credit":17687,"direct_net":14701348,"estimated_tokens_saved":14701348,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":110841,"response_debit":1299296,"source_credit_count":297,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":6979}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":514,"content_source_credit":17812048,"derived_artifact_credit":44112,"direct_net":16058226,"estimated_tokens_saved":16058226,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":131379,"response_debit":1694744,"source_credit_count":395,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":28189},"wave_id":"2591h scripted-orchestration-more-skills"} -->
<!-- wave:context-efficiency end -->

## Estimated Exploration Avoided

<!-- wave:exploration-avoided begin -->

This is a bounded estimate from exact-match memory advisories. It is not added to measured Context Efficiency.

| Advisory surfaces | Citations | Records credited | Estimated tokens avoided |
| ---: | ---: | ---: | ---: |
| 12 | 0 | 11 | 2,463,523 |

estimated: a surfaced (or cited) advisory does not prove a re-exploration was avoided; this is grounded in the measured cost of the original exploration, scaled by a bounded exact-match attribution, and is NEVER summed into the measured Context Efficiency token total.

<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":11,"estimated_exploration_avoided":2463523,"surfaced_events":12} -->
<!-- wave:exploration-avoided end -->

## Closure notes

The 16 cited review files in `evidence/` retain independent review judgments, original probe results and mutation observations from earlier working trees. Keep their paths for the ledger and historical checkpoints. The current hook tests and platform mapping preserve the non-obvious rule for another hook’s continuation. The two suggested fragile-file memories target disposable review scripts, and the foreign-continuation candidate duplicates that maintained coverage. The Codex reviewer experiment continues in wave 25h8s.
