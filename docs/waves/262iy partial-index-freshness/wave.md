# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-12-15
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `262iy partial-index-freshness`
Title: Partial Index Freshness

## Objective

Operators can rely on explicit index health to withhold readiness when the installed search layer still serves old content, and recover with an incremental update.

## Specs

Spec ID: `262ix-bug report-stale-semantic-layers-after-partial-indexing`
Spec Status: `implemented`

## Participants

- Coordinator: Engineering
- Write-owning roles: Framework maintainer, test maintainer and technical writer
- Requested review lanes: qa-reviewer, docs-contract-reviewer, performance-reviewer
- Required review lanes: code-reviewer, qa-reviewer, architecture-reviewer, docs-contract-reviewer, performance-reviewer

Completed At: 2026-12-15

## Wave Summary

Wave `262iy` (Partial Index Freshness) delivered one spec: Report stale search results after partial index publication.

Intent outcome: achieved on the local fixture. Explicit health flagged docs/billing.md while the stored text still said seventeen days and withheld readiness. An incremental retry served twenty days and restored current health. The offline CPU replay establishes detection and recovery only. Search may still serve old text before retry. Windows and downstream scale remain unverified.

**Specs delivered:**

- **Report stale search results after partial index publication** (`262ix-bug report-stale-semantic-layers-after-partial-indexing`) — AC-1, AC-2, AC-3 and AC-4 completed. Key decisions: Report stale search results after partial index publication.

## Watchpoints

- Watchpoint — Check actual publication and absence separately and exercise existing fixtures.

## Finding Synthesis

<!-- wave:finding-synthesis begin -->
| Current finding | Disposition | Open block | Repair | Approval recheck |
| --- | --- | --- | --- | --- |
| freshness-eligibility-parity | do_now | no | completed | — |
| optional-digest-loss | do_now | no | completed | — |
| publication-read-error | do_now | no | completed | — |

*Machine review state — 3 findings; current: do_now 3, maybe_later 0, dont_do_later 0, not_issue 0*
<!-- wave:finding-synthesis end -->

## Review Evidence

<!-- wave:review-status begin -->
| Signoff | Phase | State | Why | Next action |
| --- | --- | --- | --- | --- |
| council-readiness | readiness | approved | council-chair approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| code-reviewer | readiness | approved | code-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| code-reviewer | delivery | approved | code-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| qa-reviewer | readiness | approved | qa-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| qa-reviewer | delivery | approved | qa-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| architecture-reviewer | readiness | approved | architecture-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| architecture-reviewer | delivery | approved | architecture-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| docs-contract-reviewer | readiness | approved | docs-contract-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| docs-contract-reviewer | delivery | approved | docs-contract-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| performance-reviewer | readiness | approved | performance-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| performance-reviewer | delivery | approved | performance-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| operator-signoff | delivery | approved | operator authorized closure after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
<!-- wave:review-status end -->

- operator-signoff: <approved when operator confirms closure>

## Dependencies

Arc 2633g. Study 261bt reproduced stale served text. Preserve the opt-in checks in 262iw. No dependency on closing the three reviewed waves.

## Review Checkpoints

### Current delivery assessment

2026-12-15: Intent outcome: achieved on the local fixture. Explicit health flagged docs/billing.md while the stored text still said seventeen days and withheld readiness. An incremental retry served twenty days and restored current health. The offline CPU replay establishes detection and recovery only. Search may still serve old text before retry. Windows and downstream scale remain unverified.

### Delivery review

On 2026-12-15, code, QA, architecture, docs-contract and performance reviewers
approved delivery after three repairs. QA confirmed the intent assessment and
all four required ACs without deferrals. Operator signoff remains separate.

| Regression or mutation | Observed result |
| --- | --- |
| Empty hashes and missing or denied publication evidence | Both installed layers now signal drift or error. Reverting to the publication row alone failed three assertions. |
| Drop retained paths from the comparison | The optional test and both default owner checks caught false readiness. |
| Assume search diagnostics and explicit health always agree | Removing a test digest disproved the claim. Explicit health caught the stale file. The pipeline now documents the distinction. |

The architecture reviewer interrupted the retry before and after commit. Both
cases withheld readiness and recovered without duplicate chunks. Performance
review confirmed a single walk plus covering index scans proportional to chunk
entries. The offline CPU replay again returned corrected text after retry.
The final run passed 86 focused checks and the framework suite ran 14,210 tests
with 17 skips and no failures.

### Readiness

**QA prediction — 262ix, AC-2/3**

After indexing both layers, add a new eligible docs file and publish code only. A fresh reader will incorrectly report zero stale paths because the broad inventory includes the new file without corresponding semantic evidence.

**Disproof:** Public `index_health` reports exactly one stale path, withholds semantic readiness, and agrees with search diagnostics. An ordinary incremental retry without further edits makes the new text searchable and clears staleness. Repeat with layers reversed and an unchanged split-publication control.

**Strongest challenge:** A dual-output file can appear fresh when one layer advances while another retains stale content. Missing digests compound this risk.

**Alternative:** Compare each eligible path against every applicable published layer during the existing inventory walk. Deduplicate mismatches afterward. This preserves layer ownership without another scan.

**Efficacy replay:** Editing docs before code-only publication should expose the old docs digest, withhold readiness, and recover after incremental retry. Treating missing evidence as current defeats recovery detection.

**Questions**
1. How will tests distinguish intentionally absent layers from missing publication evidence?
2. Will retry verify stored content for both outputs independently?

All five specialists and the alternative reviewer approved. QA's addition-only control did not publish. Adding an edit in the other layer forced publication and exposed the missed path. Check both conditions.

**APPROVE — 262iy / 262ix, standard depth.**

Independent source inspection confirms explicit health trusts the broad inventory while search compares per-layer evidence. Known-bad controls reproduce false readiness in both publication orders. Addition alone correctly detects drift when publication is skipped.

**QA priorities:** Force actual publication. Distinguish intentionally absent layers from missing published digests. Verify both dual-output payloads independently after incremental retry. Deduplicate mismatches and preserve exclusions, legacy compatibility, and single-walk performance.

**Intent fit:** AC1–4 protect trustworthy readiness and incremental recovery without additional search overhead. Document recovery for either stale layer.

No blocking gaps identified. No edits or ledger changes.

### Implementation checkpoint

Explicit health now checks each published layer against the same file walk and
rejects a publication change during the check. Independent implementation checks
exposed a shared-reader race and stranded deletion hashes. Both reproduced before
repair and passed afterward. The final 83 focused tests include protection for
unreadable files and retained rows. The framework suite passed with 14,207 tests
run and 17 skipped. The offline replay verified detection and incremental recovery
on a small CPU fixture. Windows and the downstream corpus remain unverified.
Delivery review followed this implementation checkpoint.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 25 | 16,704 |
| implement | 56 | 920,796 |
| review | 69 | 469,256 |
| **Total** | **150** | **1,406,756** |

<!-- wave:context-efficiency-state {"generation":152,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":56,"content_source_credit":1099159,"derived_artifact_credit":0,"direct_net":920796,"estimated_tokens_saved":920796,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":2682,"response_debit":179997,"source_credit_count":12,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":4316},"plan":{"calls":25,"content_source_credit":55767,"derived_artifact_credit":1954,"direct_net":16704,"estimated_tokens_saved":16704,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":6465,"response_debit":41818,"source_credit_count":16,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7266},"review":{"calls":69,"content_source_credit":680695,"derived_artifact_credit":1268,"direct_net":469256,"estimated_tokens_saved":469256,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":16117,"response_debit":203973,"source_credit_count":45,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7383}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":150,"content_source_credit":1835621,"derived_artifact_credit":3222,"direct_net":1406756,"estimated_tokens_saved":1406756,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":25264,"response_debit":425788,"source_credit_count":73,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":18965},"wave_id":"262iy partial-index-freshness"} -->
<!-- wave:context-efficiency end -->

## Estimated Exploration Avoided

<!-- wave:exploration-avoided begin -->

This is a bounded estimate from exact-match memory advisories. It is not added to measured Context Efficiency.

| Advisory surfaces | Citations | Records credited | Estimated tokens avoided |
| ---: | ---: | ---: | ---: |
| 6 | 0 | 5 | 3,649,398 |

estimated: a surfaced (or cited) advisory does not prove a re-exploration was avoided; this is grounded in the measured cost of the original exploration, scaled by a bounded exact-match attribution, and is NEVER summed into the measured Context Efficiency token total.

<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":5,"estimated_exploration_avoided":3649398,"surfaced_events":6} -->
<!-- wave:exploration-avoided end -->
