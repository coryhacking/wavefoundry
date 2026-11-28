# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-11-28
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `24l52 setup-and-upgrade-diagnostics`
Title: Setup And Upgrade Diagnostics

## Objective

Operators can diagnose tool environment startup, identify which setup inputs changed, and inspect a retained upgrade while MCP is unavailable. Recovery guidance uses the same state and commands across entry points.

## Changes

Spec ID: `24jhx-enh explain-shared-environment-startup-and-repair`
Spec Status: `implemented`

Spec ID: `24k8d-enh attribute-setup-readiness-and-local-inference-status`
Spec Status: `implemented`

Spec ID: `24kw2-enh inspect-retained-upgrades-without-server`
Spec Status: `implemented`

## Participants

- Coordinator: Engineering
- Write-owning roles: Framework implementer, technical writer
- Requested review lanes: architecture-reviewer, security-reviewer, qa-reviewer, docs-contract-reviewer
- Required review lanes: code-reviewer, qa-reviewer, architecture-reviewer, docs-contract-reviewer, release-reviewer, security-reviewer

Completed At: 2026-11-28

## Wave Summary

Wave `24l52` (Setup And Upgrade Diagnostics) delivered 3 changes: Explain shared tool environment startup and repair, Explain setup input changes and local inference status, and Inspect retained upgrades offline and align pack selection.

Intent outcome: achieved in temporary repositories and simulated host configurations. Concurrent failing launches preserved one private diagnostic, setup distinguished transient and persistent evidence, and server information described the provider observed for each retrieval role. The public upgrade status command returned checkpoint evidence using system Python with an incompatible tool environment. Process discovery is limited to observable consumers. Editor stderr display and downstream time savings remain unmeasured.

**Changes delivered:**

- **Explain shared tool environment startup and repair** (`24jhx-enh explain-shared-environment-startup-and-repair`) — AC-1, AC-2, AC-3 and AC-4 completed. Key decisions: Keep one complete last-failure snapshot in an identified project.
- **Explain setup input changes and local inference status** (`24k8d-enh attribute-setup-readiness-and-local-inference-status`) — AC-1, AC-2 and AC-3 completed. Key decisions: Keep transient advice conditional on the whole result.
- **Inspect retained upgrades offline and align pack selection** (`24kw2-enh inspect-retained-upgrades-without-server`) — AC-1, AC-2 and AC-3 completed. Key decisions: Use the existing status projection on both entry points.

## Watchpoints

- Watchpoint: verify bounded, contained cache publication and metadata-only observation on startup. Share status producers across CLI and MCP. Coordinate common contract and setup documentation edits through a single integration owner.

## Finding Synthesis

<!-- wave:finding-synthesis begin -->
| Current finding | Disposition | Open block | Repair | Approval recheck |
| --- | --- | --- | --- | --- |
| 24l52-DOCS-1 | do_now | no | completed | docs-contract-reviewer |
| 24l52-REL-1 | do_now | no | completed | release-reviewer |

*Machine review state — 2 findings; current: do_now 2, maybe_later 0, dont_do_later 0, not_issue 0*
<!-- wave:finding-synthesis end -->

## Review Evidence

<!-- wave:review-status begin -->
| Signoff | Phase | State | Why | Next action |
| --- | --- | --- | --- | --- |
| council-readiness | readiness | approved | current executed approval by coryhacking follows every affected repair (local account: coryhacking) | none |
| council-delivery | delivery | approved | current executed approval by coryhacking, not receipt-bound, follows every affected repair (local account: coryhacking) | none |
| code-reviewer | readiness | approved | current executed approval by coryhacking follows every affected repair (local account: coryhacking) | none |
| code-reviewer | delivery | approved | current executed approval by coryhacking, not receipt-bound, follows every affected repair (local account: coryhacking) | none |
| qa-reviewer | readiness | approved | current executed approval by coryhacking follows every affected repair (local account: coryhacking) | none |
| qa-reviewer | delivery | approved | current executed approval by coryhacking, not receipt-bound, follows every affected repair (local account: coryhacking) | none |
| architecture-reviewer | readiness | approved | current executed approval by coryhacking follows every affected repair (local account: coryhacking) | none |
| architecture-reviewer | delivery | approved | current executed approval by coryhacking, not receipt-bound, follows every affected repair (local account: coryhacking) | none |
| docs-contract-reviewer | readiness | approved | current executed approval by coryhacking follows every affected repair (local account: coryhacking) | none |
| docs-contract-reviewer | delivery | approved | current executed approval by coryhacking, not receipt-bound, follows every affected repair (local account: coryhacking) | none |
| release-reviewer | readiness | approved | current executed approval by coryhacking follows every affected repair (local account: coryhacking) | none |
| release-reviewer | delivery | approved | current executed approval by coryhacking, not receipt-bound, follows every affected repair (local account: coryhacking) | none |
| security-reviewer | readiness | approved | current executed approval by coryhacking follows every affected repair (local account: coryhacking) | none |
| security-reviewer | delivery | approved | current executed approval by coryhacking, not receipt-bound, follows every affected repair (local account: coryhacking) | none |
| operator-signoff | delivery | approved | current executed approval by coryhacking, not receipt-bound, follows every affected repair (local account: coryhacking) | none |
<!-- wave:review-status end -->

- operator-signoff: <approved when operator confirms closure>

## Dependencies

- No external wave dependencies. Declare intra-wave dependencies with a `Depends On:` line containing full backticked change ids in each change's block under `## Changes`.

## Review Checkpoints

Closure retrospective. A shared environment can change outside the project. The setup and offline recovery contracts document the observed cause and remedy. Memory review proposed no new records. The wave evidence and canonical guidance retain the lesson.

2026-11-28: The cumulative suite ran 13,707 tests. It identified two stale test inventories. The startup trace is a generated LF writer with one caller; the field-level setup comparison retired two syntax entries from the storage identity census. The inventories retain their exact-set checks and negative controls.

2026-11-28: The delivery council used a full red-team primer. Architecture, security, QA and reality-checker reviewed the failure paths. The rotating docs-contract reviewer proposed troubleshooting instructions and manual inspection. The council preferred a bounded startup trace and a shared status reader because the operator may have neither stderr nor MCP. Release and docs reviewers found two incorrect instructions. The corrected guides direct the operator to recheck unsettled storage and use the discovery command for same-version packs. End-user host presentation and native Windows cache permissions have not been observed.

2026-11-28: Intent outcome: achieved in temporary repositories and simulated host configurations. Concurrent failing launches preserved one private diagnostic, setup distinguished transient and persistent evidence, and server information described the provider observed for each retrieval role. The public upgrade status command returned checkpoint evidence using system Python with an incompatible tool environment. Process discovery is limited to observable consumers. Editor stderr display and downstream time savings remain unmeasured.

Pre-implementation plan stress test resolved hidden stderr retention, incomplete storage evidence, mixed setup causes, per-role fallback, and retained locks with unknown process liveness. The three specs record the selected behavior and verification cases. No operator design questions remain.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 15 | 42,879 |
| implement | 86 | 2,313,187 |
| review | 67 | 1,616,984 |
| **Total** | **168** | **3,973,050** |

<!-- wave:context-efficiency-state {"generation":179,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":86,"content_source_credit":2368552,"derived_artifact_credit":0,"direct_net":2313187,"estimated_tokens_saved":2313187,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":2439,"response_debit":58251,"source_credit_count":53,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":5325},"plan":{"calls":15,"content_source_credit":83351,"derived_artifact_credit":2359,"direct_net":42879,"estimated_tokens_saved":42879,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":3917,"response_debit":45728,"source_credit_count":22,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":6814},"review":{"calls":67,"content_source_credit":1781729,"derived_artifact_credit":2388,"direct_net":1616984,"estimated_tokens_saved":1616984,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":16984,"response_debit":157078,"source_credit_count":45,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":6929}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":168,"content_source_credit":4233632,"derived_artifact_credit":4747,"direct_net":3973050,"estimated_tokens_saved":3973050,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":23340,"response_debit":261057,"source_credit_count":120,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":19068},"wave_id":"24l52 setup-and-upgrade-diagnostics"} -->
<!-- wave:context-efficiency end -->

## Estimated Exploration Avoided

<!-- wave:exploration-avoided begin -->

This is a bounded estimate from exact-match memory advisories. It is not added to measured Context Efficiency.

| Advisory surfaces | Citations | Records credited | Estimated tokens avoided |
| ---: | ---: | ---: | ---: |
| 19 | 0 | 10 | 8,032,857 |

estimated: a surfaced (or cited) advisory does not prove a re-exploration was avoided; this is grounded in the measured cost of the original exploration, scaled by a bounded exact-match attribution, and is NEVER summed into the measured Context Efficiency token total.

<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":10,"estimated_exploration_avoided":8032857,"surfaced_events":19} -->
<!-- wave:exploration-avoided end -->
