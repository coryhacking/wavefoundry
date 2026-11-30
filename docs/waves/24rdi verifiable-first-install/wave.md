# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-11-30
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `24rdi verifiable-first-install`
Title: Verifiable First Install

## Objective

A first-time project owner can verify the download without GitHub CLI, preview its effects on their repository and machine, and authorize the mechanical install from that preview. Release maintainers can verify the artifacts published under a future immutable release. Project-specific authoring decisions stay with the owner.

## Specs

Spec ID: `24rdj-enh preview-and-apply-fresh-install`
Spec Status: `implemented`

Spec ID: `24rdk-ops verify-immutable-release-assets`
Spec Status: `implemented`

Spec ID: `24rw3-doc verify-and-explain-first-install`
Spec Status: `implemented`
Depends On: `24rdj-enh preview-and-apply-fresh-install`, `24rdk-ops verify-immutable-release-assets`

## Participants

- Coordinator: wave-coordinator
- Write-owning roles: installer implementer, release engineer, technical writer
- Requested review lanes: code-reviewer, architecture-reviewer, qa-reviewer, security-reviewer, docs-contract-reviewer, release-reviewer
- Required review lanes: code-reviewer, qa-reviewer, architecture-reviewer, docs-contract-reviewer, release-reviewer, security-reviewer

Completed At: 2026-11-30

## Wave Summary

Wave `24rdi` (Verifiable First Install) delivered 3 specs: Preview and apply a fresh install, Verify immutable release assets, and Verify and explain a first install without GitHub CLI.

Intent outcome: achieved for the exercised macOS portfolio and release rehearsals. The rdi3 and final rdi5 portfolios each started with an existing host registration and the ZIP outside the target. A no-gh preview preceded a single authorized apply using the verified private copy after the original download was replaced. Apply preserved the existing registration, disclosed the Claude read-access tier and rendered 44 allow rules, and all 1,569 observed file changes were inside the preview. Installed CLI and MCP startup probes passed. Rechecks on rdi5 verified the full scan disclosure, stamped live log and refusal of unsupported Codex TOML before extraction. Independently verified release evidence covers exact candidate membership, tag, digests, draft recovery and verification-only retry against a simulated GitHub service. Actual GitHub immutable publication, native Linux and Windows execution, host restart into Phase 2 and the reporting user's own experience remain unmeasured.

The tagged 1.57.0 extractor demonstrated why the operator-approved root `upgrade/` is necessary. Separate lean and combined upgrade rehearsals retained the project setting, completed the storage-restart continuation, and left the root free of archive-only files. The old cleanup policy retained a private cached ZIP when it could not prove ownership. Setup recovery after interruption directs the owner to verify the remaining install-log rows before restart.

Review participants were code, architecture, QA, documentation, release and security specialists. The red-team primer challenged archive identity after preview, partial-release recovery and consent carry-through. Reality and architecture checks exercised host merge refusal and postconditions. The rotating documentation reviewer checked all three entry surfaces. The reviewers found and rechecked omitted host grants/cache and scan effects, incomplete candidate validation, an unrenderable Codex merge and an unstamped install log.

**Specs delivered:**

- **Preview and apply a fresh install** (`24rdj-enh preview-and-apply-fresh-install`) — AC-1, AC-2, AC-3, AC-4 and AC-5 completed. Key decisions: Planner selected a verified-archive entry with shared plan/apply decisions; Keep a delegating root entry and move the implementation under the archive-only `upgrade/` directory.
- **Verify immutable release assets** (`24rdk-ops verify-immutable-release-assets`) — AC-1, AC-2 and AC-3 completed. Key decisions: Planner selected GitHub immutable releases and publisher-side verification.
- **Verify and explain a first install without GitHub CLI** (`24rw3-doc verify-and-explain-first-install`) — AC-1, AC-2 and AC-3 completed. Key decisions: Planner selected a shared short guide plus external release checksums.

## Watchpoints

- Keep the public checksum outside the archive it covers. A user who has only a browser, Python and an OS hashing tool must be able to start.
- Serialize shared packaging file edits through the release engineer. Keep the direct archive command compatible with a minimal root launcher and archive-only `upgrade/`. Check extraction by current and 1.57.0 tooling before accepting the layout. Qualify lean and combined packs from an actual 1.57.0 install and compare the documented root layout with both packaged archives.
- Release follow-up requires the repository owner's authority to enable immutability and publish. Record the first live hosted verification during an authorized release. A local rehearsal establishes only its exercised paths.

## Finding Synthesis

<!-- wave:finding-synthesis begin -->
| Current finding | Disposition | Open block | Repair | Approval recheck |
| --- | --- | --- | --- | --- |
| codex-registration | do_now | no | completed | — |
| empty-publication | do_now | no | completed | — |
| install-log-date | do_now | no | completed | — |
| missing-install-effects | do_now | no | completed | — |
| phase-one-scan | do_now | no | completed | — |

*Machine review state — 5 findings; current: do_now 5, maybe_later 0, dont_do_later 0, not_issue 0*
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
| release-reviewer | readiness | approved | release-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| release-reviewer | delivery | approved | release-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| security-reviewer | readiness | approved | security-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| security-reviewer | delivery | approved | security-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| operator-signoff | delivery | approved | operator authorized closure after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
<!-- wave:review-status end -->

- operator-signoff: <approved when operator confirms closure>

## Dependencies

- The install and publisher specs can proceed independently. Their public commands and evidence boundaries must be settled before integrating and exercising the shared quick start.

## Review Checkpoints

The final default qualification ran 13,771 tests across 264 files with 17 skips and passed. Full docs validation passed. The prior run caught a stale module digest in the committed Claude pre-edit hook. The surface renderer regenerated that hook, and all 186 platform-renderer tests passed in the final run.

- Operator authorized the root `upgrade/` fallback. The tagged 1.57.0 extractor copied a fixture under `.wavefoundry/upgrade/` and withheld the identical fixture under `upgrade/`. Use the root folder. QA, security, architecture, code, release and docs reviewers own read-only readiness and delivery checks. The implementers own only their assigned surfaces.

- Product-owner admission review, 2026-11-30 (document inspection): all three specs serve the first-install decision. The reviewer found that the walkthrough could pass despite repeated requests for the same permission or unclear CA scope. The guide spec now requires observing both at first contact and through Phase 1.
- At readiness, review the authority boundary between verifying a download and executing its preview, and agree how to detect stale plans and unexpected writes.
- At delivery, replay the portfolio case with an archive outside the repo, existing host settings and no gh. Record before/after evidence, an altered download refusal, and the platforms exercised.

Readiness repair records the QA prediction that a checkout-local test could mask a missing shipped dependency. Separate CLI and MCP probes must run from an isolated target. The red-team primer also identified preview replay, unexpected assets after partial publication and archive-controlled checksum instructions. All three specs now include these controls.

### Current delivery assessment

Intent outcome: achieved for the exercised macOS portfolio and release rehearsals. The rdi3 and final rdi5 portfolios each started with an existing host registration and the ZIP outside the target. A no-gh preview preceded a single authorized apply using the verified private copy after the original download was replaced. Apply preserved the existing registration, disclosed the Claude read-access tier and rendered 44 allow rules, and all 1,569 observed file changes were inside the preview. Installed CLI and MCP startup probes passed. Rechecks on rdi5 verified the full scan disclosure, stamped live log and refusal of unsupported Codex TOML before extraction. Independently verified release evidence covers exact candidate membership, tag, digests, draft recovery and verification-only retry against a simulated GitHub service. Actual GitHub immutable publication, native Linux and Windows execution, host restart into Phase 2 and the reporting user's own experience remain unmeasured.

The tagged 1.57.0 extractor demonstrated why the operator-approved root `upgrade/` is necessary. Separate lean and combined upgrade rehearsals retained the project setting, completed the storage-restart continuation, and left the root free of archive-only files. The old cleanup policy retained a private cached ZIP when it could not prove ownership. Setup recovery after interruption directs the owner to verify the remaining install-log rows before restart.

Review participants were code, architecture, QA, documentation, release and security specialists. The red-team primer challenged archive identity after preview, partial-release recovery and consent carry-through. Reality and architecture checks exercised host merge refusal and postconditions. The rotating documentation reviewer checked all three entry surfaces. The reviewers found and rechecked omitted host grants/cache and scan effects, incomplete candidate validation, an unrenderable Codex merge and an unstamped install log.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 126 | 3,736,876 |
| implement | 23 | 58,809 |
| review | 80 | 499,558 |
| **Total** | **229** | **4,295,243** |

<!-- wave:context-efficiency-state {"generation":141,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":23,"content_source_credit":94143,"derived_artifact_credit":0,"direct_net":58809,"estimated_tokens_saved":58809,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":789,"response_debit":37540,"source_credit_count":18,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":2995},"plan":{"calls":126,"content_source_credit":3993647,"derived_artifact_credit":5834,"direct_net":3736876,"estimated_tokens_saved":3736876,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":7321,"response_debit":262327,"source_credit_count":98,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7043},"review":{"calls":80,"content_source_credit":717194,"derived_artifact_credit":2783,"direct_net":499558,"estimated_tokens_saved":499558,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":25146,"response_debit":202252,"source_credit_count":70,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":6979}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":229,"content_source_credit":4804984,"derived_artifact_credit":8617,"direct_net":4295243,"estimated_tokens_saved":4295243,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":33256,"response_debit":502119,"source_credit_count":186,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":17017},"wave_id":"24rdi verifiable-first-install"} -->
<!-- wave:context-efficiency end -->

## Estimated Exploration Avoided

<!-- wave:exploration-avoided begin -->

This is a bounded estimate from exact-match memory advisories. It is not added to measured Context Efficiency.

| Advisory surfaces | Citations | Records credited | Estimated tokens avoided |
| ---: | ---: | ---: | ---: |
| 11 | 0 | 7 | 5,027,143 |

estimated: a surfaced (or cited) advisory does not prove a re-exploration was avoided; this is grounded in the measured cost of the original exploration, scaled by a bounded exact-match attribution, and is NEVER summed into the measured Context Efficiency token total.

<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":7,"estimated_exploration_avoided":5027143,"surfaced_events":11} -->
<!-- wave:exploration-avoided end -->
