# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-12-23
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `26w3f safe-historical-upgrades`
Title: Safe Historical Upgrades

## Objective

Help teams upgrade historical installations without hand-editing known aliases or generated markers. Keep the installed framework usable after a blocked preflight.

## Specs

Spec ID: `26w3c-bug migrate-legacy-routing-aliases`
Spec Status: `implemented`

Spec ID: `26w3d-bug protect-preflight-before-bridge-replacement`
Spec Status: `implemented`

Spec ID: `26w3e-bug restore-historical-upgrade-compatibility`
Spec Status: `implemented`
Depends On: `26w3c-bug migrate-legacy-routing-aliases`, `26w3d-bug protect-preflight-before-bridge-replacement`

## Participants

- Coordinator: Wave Coordinator
- Write-owning roles: Engineering, QA and technical writer
- Requested review lanes: code-reviewer, qa-reviewer, architecture-reviewer, docs-contract-reviewer, release-reviewer, performance-reviewer, security-reviewer
- Required review lanes: code-reviewer, qa-reviewer, architecture-reviewer, docs-contract-reviewer, release-reviewer, performance-reviewer, security-reviewer

Completed At: 2026-12-23

## Wave Summary

Wave `26w3f safe-historical-upgrades` (Safe Historical Upgrades) delivered 3 specs: Preserve historical routing aliases, Prevent stranded protocol bridge upgrades, and Restore historical upgrade compatibility.

Intent outcome: Achieved for the scoped upstream fixtures. The same 85 historical catalogs that blocked routing retain their phrases and pass the second render check. The executable ZIP reaches the storage restart checkpoint on the four valid layouts. Invalid live documents and ambiguous commands leave the original framework and project documents intact. A simulated interruption after replacement retains rollback evidence without authorizing a blind retry. The rehearsals stop at the handoff. They do not establish completion on downstream overlays or repair prior partial installations.

**Specs delivered:**

- **Preserve historical routing aliases** (`26w3c-bug migrate-legacy-routing-aliases`) — AC-1 and AC-2 completed. Key decisions: Constrain edits to recognized destination cells.
- **Prevent stranded protocol bridge upgrades** (`26w3d-bug protect-preflight-before-bridge-replacement`) — AC-1 and AC-2 completed. Key decisions: Prefer prevention with incoming code. Allow bounded rollback only while the bridge owns all affected writes.
- **Restore historical upgrade compatibility** (`26w3e-bug restore-historical-upgrade-compatibility`) — AC-1 and AC-2 completed. Key decisions: Recognize only the historical producer defect and keep strict checks elsewhere.

## Watchpoints

- Watchpoint — Verify the incoming package, preserve local instructions, and serialize shared renderer and contract changes. Never restore over unknown project writes.

## Finding Synthesis

<!-- wave:finding-synthesis begin -->
| Current finding | Disposition | Open block | Repair | Approval recheck |
| --- | --- | --- | --- | --- |
| 26w3f-catalog-examples | do_now | no | completed | code-reviewer |
| 26w3f-pointer-examples | do_now | no | completed | code-reviewer, qa-reviewer, architecture-reviewer, docs-contract-reviewer, release-reviewer |

*Machine review state — 2 findings; current: do_now 2, maybe_later 0, dont_do_later 0, not_issue 0*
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
| release-reviewer | readiness | approved | release-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| release-reviewer | delivery | approved | release-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| performance-reviewer | readiness | approved | performance-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| performance-reviewer | delivery | approved | performance-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| security-reviewer | readiness | approved | security-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| security-reviewer | delivery | approved | security-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| operator-signoff | delivery | approved | operator authorized closure after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
<!-- wave:review-status end -->

- operator-signoff: <approved when operator confirms closure>

## Dependencies

- No external wave dependencies. Declare intra-wave dependencies with a `Depends On:` line containing full backticked spec IDs in each roster entry under `## Specs`.

## Review Checkpoints

- 2026-12-23: Keep `evidence/upgrade-rehearsal.json` as the package fingerprint, fixture method, boundary and recovery results. Test commands and named negative controls are in the specs. All other working logs and scratch copies are disposable.
- 2026-12-23: Initial delivery review found two ownership gaps. Indented catalog examples could count as commands and fenced host examples could be rewritten. The follow-up checked ordinary and doubled ends on both hosts, with tilde or backtick fences, a byte-order mark and a preceding indented comment. The check for stray guidance now limits leading whitespace to the current line.

- 2026-12-23: Gapfill: Used Git tags for historical files and local package artifacts for rehearsals. The current index cannot provide those versions. Used the working diff and targeted tests for edits newer than the indexed sources.

- 2026-12-23: Readiness review used the full primer for the framework swap. Architecture, security, QA and reality-checker reviewed independently. The rotating docs-contract seat favored checking the verified incoming code under existing locks. The independent code, performance and release lanes also approved. The council distinguished the existing preflight that allows an indeterminate old linter from a real incoming check. Use separate live metadata and conflicting command fixtures. Match the historical pointer body as well as adjacent markers. Keep partial writes outside inferred rollback authority.
- 2026-12-23: The operator confirmed 2.8.x is in use and requested the three repairs. The review kept the current upgrade commands, source floor and trust checks. No product choice remains open.

Initial QA prediction, before primer

**Prediction:** A protocol-1 upgrade can strand a partially replaced framework.

**Input:** Apply the 1.67.0 ZIP to a quiescent 1.9.8 installation with a malformed managed alias row.

**Expected observation:** Preflight refuses, VERSION remains 1.9.8, but installed framework bytes change and status reports no pending upgrade.

**Falsifier:** The refusal preserves every original framework and project-document byte without requiring restart.

QA confirmed this describes the defective baseline. The specified target is the falsifier. The 1.67.0 ZIP applied to a scratch 1.9.8 checkout changed 197 tracked files and returned no checkpoint. Preview preserved tracked files. On the packaged 1.58.0 layout the installed runner refused before changing tracked files.

- 2026-12-23: The code, QA, architecture, docs-contract and release reviewers independently verified the repairs. Security and performance approved their boundaries. The additional delivery council confirmed the outcome after testing visible and fenced examples on both hosts. QA confirmed each intent. A timeout or unclassified lint result still follows the existing final-gate policy.
- 2026-12-23: Memory review proposed no new records. The alias and staged-linter rules live in the upgrade guidance, architecture contract and tests. Future checks should use historical input with a rejected control before testing a recovery path.

- 2026-12-23: The additional delivery council approved the repaired outcome. The chair verified 32 fenced host examples with unchanged bytes. The final framework suite reported 14,627 tests with 44 skips. The second profile reported 14,591 tests with 79 skips, including the 35 default-only cases. The declared profile matched the default counts. Both comparison checks passed. The operator authorized 1.67.1 with the existing uv pin.

### Current delivery assessment

2026-12-23: Intent outcome: Achieved for the scoped upstream fixtures. The same 85 historical catalogs that blocked routing retain their phrases and pass the second render check. The executable ZIP reaches the storage restart checkpoint on the four valid layouts. Invalid live documents and ambiguous commands leave the original framework and project documents intact. A simulated interruption after replacement retains rollback evidence without authorizing a blind retry. The rehearsals stop at the handoff. They do not establish completion on downstream overlays or repair prior partial installations.

### Honest assessments

- 2026-12-23: Implementation covered all six required criteria in the initial fixtures. The first check missed indented command examples and quoted host instructions. Independent review exposed both gaps.
- 2026-12-23: Delivery review confirmed both repairs. The focused rerun reported 546 tests and seven skips. No requirement was deferred. Rehearsals used upstream layouts and stopped at the storage handoff.
- 2026-12-23: Closure checked all six acceptance criteria and six tasks. No open findings, missing approvals or deferrals remain. Release publication follows closure.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 255 | 1,439,105 |
| implement | 134 | 3,919,425 |
| review | 258 | 3,906,352 |
| **Total** | **647** | **9,264,882** |

<!-- wave:context-efficiency-state {"generation":458,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":134,"content_source_credit":4290806,"derived_artifact_credit":0,"direct_net":3919425,"estimated_tokens_saved":3919425,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":4177,"response_debit":371315,"source_credit_count":63,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":4111},"plan":{"calls":255,"content_source_credit":2124770,"derived_artifact_credit":6380,"direct_net":1439105,"estimated_tokens_saved":1439105,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":15797,"response_debit":683596,"source_credit_count":54,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7348},"review":{"calls":258,"content_source_credit":4643103,"derived_artifact_credit":2181,"direct_net":3906352,"estimated_tokens_saved":3906352,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":34951,"response_debit":751623,"source_credit_count":125,"source_credit_drop_count":0,"structural_source_credit":40243,"workflow_prompt_credit":7399}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":647,"content_source_credit":11058679,"derived_artifact_credit":8561,"direct_net":9264882,"estimated_tokens_saved":9264882,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":54925,"response_debit":1806534,"source_credit_count":242,"source_credit_drop_count":0,"structural_source_credit":40243,"workflow_prompt_credit":18858},"wave_id":"26w3f safe-historical-upgrades"} -->
<!-- wave:context-efficiency end -->

## Estimated Exploration Avoided

<!-- wave:exploration-avoided begin -->

This is a bounded estimate from exact-match memory advisories. It is not added to measured Context Efficiency.

| Advisory surfaces | Citations | Records credited | Estimated tokens avoided |
| ---: | ---: | ---: | ---: |
| 86 | 0 | 16 | 65,108,492 |

estimated: a surfaced (or cited) advisory does not prove a re-exploration was avoided; this is grounded in the measured cost of the original exploration, scaled by a bounded exact-match attribution, and is NEVER summed into the measured Context Efficiency token total.

<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":16,"estimated_exploration_avoided":65108492,"surfaced_events":86} -->
<!-- wave:exploration-avoided end -->
