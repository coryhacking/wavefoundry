# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-11-30
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `24vcq engineering-principles-in-practice`
Title: Engineering Principles In Practice

## Objective

A coordinator or fresh worker can find the engineering principle relevant to an ordinary task and show which decision it changed.

## Specs

Spec ID: `24vcp-enh apply-engineering-principles-at-decisions`
Spec Status: `implemented`

## Participants

- Coordinator: wave coordinator
- Write-owning roles: implementer and fixture QA
- Requested review lanes: qa-reviewer, docs-contract-reviewer
- Required review lanes: code-reviewer, qa-reviewer, docs-contract-reviewer

Completed At: 2026-12-01

## Wave Summary

Wave `24vcq` (Engineering Principles In Practice) delivered one spec: Put engineering principles where agents make decisions.

Intent outcome: achieved at docs/principles. The coordinator selected the local safe-retry page and the separately briefed worker opened it and distinguished normal replacement from delayed replay. A routine control stayed direct. Three customized-target trials checked discovery, correct links and preservation. The underlying role-classification and upgrade code is back to its pre-wave behavior. See [final trials](evidence/result.md) and [source and upgrade verification](evidence/principle-map.md). The [public install trial](evidence/fresh-archive.md) reached row 2.5 and verified all 29 links. Later fresh-install rows were outside the trial. The customized upgrade completed after a same-package retry.

Retained for replay and independent inspection: [fresh-archive.md](evidence/fresh-archive.md), [guide_links.py](evidence/guide_links.py), [pause_probe.py](evidence/pause_probe.py), [prepare_public_upgrade.py](evidence/prepare_public_upgrade.py), [principle-map.md](evidence/principle-map.md), [public-upgrade-receipt.json](evidence/public-upgrade-receipt.json), [reference_only.py](evidence/reference_only.py), [result.md](evidence/result.md), [verify_fresh_archive.py](evidence/verify_fresh_archive.py), [verify_principles.py](evidence/verify_principles.py), [verify_public_upgrade.py](evidence/verify_public_upgrade.py).

**Specs delivered:**

- **Put engineering principles where agents make decisions** (`24vcp-enh apply-engineering-principles-at-decisions`) — AC-1, AC-2 and AC-3 completed. Key decisions: Deliver selective routing through existing workflows and compare against direct role guidance.

## Watchpoints

- Watchpoint — preserve target customizations, existing authority and wave 24vco’s ownership of its three role changes.

## Finding Synthesis

<!-- wave:finding-synthesis begin -->
| Current finding | Disposition | Open block | Repair | Approval recheck |
| --- | --- | --- | --- | --- |
| boundary-guide-scope | do_now | no | completed | qa-reviewer |
| custom-index-root-link | do_now | no | completed | code-reviewer |
| effect-oracle | do_now | no | completed | qa-reviewer |
| package-to-target-continuity | do_now | no | completed | docs-contract-reviewer |
| reference-only-upgrade | do_now | no | completed | docs-contract-reviewer |
| reference-role-classification | do_now | no | completed | docs-contract-reviewer |
| relocated-carrier-link | do_now | no | completed | qa-reviewer |
| relocation-review-targets | do_now | no | completed | docs-contract-reviewer |

*Machine review state — 8 findings; current: do_now 8, maybe_later 0, dont_do_later 0, not_issue 0*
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
| docs-contract-reviewer | readiness | approved | docs-contract-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| docs-contract-reviewer | delivery | approved | docs-contract-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| operator-signoff | delivery | approved | operator authorized closure after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
<!-- wave:review-status end -->

- operator-signoff: <approved when operator confirms closure>

## Dependencies

- No external wave dependencies. Declare intra-wave dependencies with a `Depends On:` line containing full backticked spec IDs in each roster entry under `## Specs`.

## Review Checkpoints

### Current delivery assessment

Intent outcome: achieved at docs/principles. The coordinator selected the local safe-retry page and the separately briefed worker opened it and distinguished normal replacement from delayed replay. A routine control stayed direct. Three customized-target trials checked discovery, correct links and preservation. The underlying role-classification and upgrade code is back to its pre-wave behavior. See [final trials](evidence/result.md) and [source and upgrade verification](evidence/principle-map.md). The [public install trial](evidence/fresh-archive.md) reached row 2.5 and verified all 29 links. Later fresh-install rows were outside the trial. The customized upgrade completed after a same-package retry.

Retained for replay and independent inspection: [fresh-archive.md](evidence/fresh-archive.md), [guide_links.py](evidence/guide_links.py), [pause_probe.py](evidence/pause_probe.py), [prepare_public_upgrade.py](evidence/prepare_public_upgrade.py), [principle-map.md](evidence/principle-map.md), [public-upgrade-receipt.json](evidence/public-upgrade-receipt.json), [reference_only.py](evidence/reference_only.py), [result.md](evidence/result.md), [verify_fresh_archive.py](evidence/verify_fresh_archive.py), [verify_principles.py](evidence/verify_principles.py), [verify_public_upgrade.py](evidence/verify_public_upgrade.py).

### Earlier delivery assessment

Intent outcome: achieved in the installed coordinator and delegated worker trials. The revised coordinator chose the singleton handoff oracle and the delayed-retry check before briefing the worker. The worker opened the local guide, distinguished both immediate retries from the superseded request, and reproduced the latter overwriting the newer pointer. The routine control completed directly. The existing owner also exposed the hazard in the sparse comparison. All 24 situation entries are accounted for, with behavioral evidence limited to the exercised cases. See [matched trials](evidence/result.md) and [source and upgrade verification](evidence/principle-map.md).


Cold QA predicted that an interrupted admission of A followed by its retry would leave exactly one A, then a separate request for B would leave one of each. Declaring success from the retry response alone falsifies that prediction. The full-depth primer identified an attribution problem. Capture each agent’s chosen source, check and predicted failure before independent QA reveals the scorer. The scorer rejected A/A despite the right total and a correct roster with a stray planned copy.

The four fixed seats, rotating docs-contract reviewer and chair reviewed the plan. The direct link to the existing owner supplies a matched alternative to index discovery. Fresh QA, docs-contract and an independent focused chair reviewed the amended carriers under receipt `64257cc434c6c854242d` and approved. Seven of the nine declared paths exist at readiness. The other two are the source and target principles directories proposed in this wave. The chair judged the three criteria sufficient to establish spec and wave intent when implemented. Agent choices, persistent effects, unnecessary reads and customized-upgrade preservation remain delivery questions.

### Focused readiness for reference-page classification

Receipt `196734adf4104d764f27` includes the role validators and both upgrade backfill paths. Code, QA and docs-contract reviewers reproduced the earlier misclassification on disposable inputs. Role checks rejected valid reference prose, preview selected it for a role field, and apply changed its bytes. Ordinary role, missing metadata and broken-link controls distinguish the intended boundary. A fresh chair approved the amended spec and objective with the original discovery, retry, comparison and upgrade obligations intact. Delivery must show that both backfill paths preserve the reference pages and that general documentation checks and genuine role checks still operate.

### Independent delivery review

Code, QA and docs-contract approved the final receipt after fresh reviewers reverified four initial findings. Role-only validation and upgrade backfill now preserve reference pages. General documentation checks still reject a missing metadata field or a broken link, and genuine roles still require valid role metadata. All 24 inventory identities matched unique situations and all 29 final links resolved. The boundary row reaches distinct guidance for malformed input and well-formed requests outside their grant.

Both real reference-only upgrade trials had 76 unchanged seed files and no seed diff. The retained-prior case merged the authenticated sentence. The missing-prior case preserved local content and reported the evidence needed to proceed. Both used the renamed Implement carrier. These trials exercise the authored post-extraction step.

Fresh QA checked 23 persisted snapshots and 11 Pause outcomes. Unlike the first candidate, the repaired worker accepted B replacing A, then correctly reported that delayed A displaced B. Both underlying waves remained paused and the unrelated reviewer note survived. The coordinator prescribed the cuts and order. The direct-owner and entering workers also found the delayed replay. Operator signoff remains pending.

### Readiness for the project-wide principles directory

The operator moved the proposed guide to `docs/principles/` before deployment. Cold QA predicted that a separately briefed worker would reach the relocated source and verify the durable effect after a lost reply. Two effects attributable to one request would falsify that prediction. The focused primer called for testing links from both the package and installed project, preserving reachable local guidance on upgrade and comparing the index with direct owner guidance.

Docs-contract and the chair withheld readiness on receipt `166ae8b5ba5d9ef121df` because the regression tests were listed without both production files that must lose the candidate-only role exceptions. Fresh QA, code, docs-contract and chair compared the final receipt `d849d5409d8c1b3915f9` with the first. The repair named precisely those two files. All approved readiness. Earlier installed results describe the previous directory. Fresh install, customized upgrade, link resolution and coordinator-to-worker discovery on the relocated guide remain delivery obligations.

### Final independent delivery at docs/principles

QA, code and docs-contract approved the relocated delivery on `d849d5409d8c1b3915f9`. A preliminary comparison verified matching files in a package and in an authored target. Docs-contract withheld approval until the public operations connected those observations. A single q774 distribution archive then served both trials. The public fresh-install preview and fingerprinted apply ran against an empty target. After restart, the target MCP accepted row 2.5 and a new worker discovered the guide in that installation. Five published files and all 29 links passed verification. Row 2.6 and subsequent unrelated installation rows remain open. The customized upgrade retained the five previous sources before extraction. Initial surface rendering stopped at a permissions boundary. The same-package public retry completed the docs gate, indexing and cleanup. The authored changes preserved local policy and repeated without further edits.

The actors’ actual root and renamed-carrier links worked. Reviewers found and corrected two verifier false positives. On disposable copies, correct links passed while wrong-depth destinations, code examples and a path through an absent directory failed the full checks. The package and installed guide use different relative paths to reach the same owner sections. All 24 inventory identities matched their situations. The coordinator and worker observed normal replacement by B and displacement by delayed A. The routine control finished without a guide checklist. The full framework suite passed 13,773 tests across 264 files with 17 skips before the final evidence-verifier repairs. The final targeted verifiers were rerun after those repairs. Operator signoff remains pending.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 30 | 992 |
| implement | 12 | 2,098 |
| review | 304 | 1,369,092 |
| **Total** | **346** | **1,372,182** |

<!-- wave:context-efficiency-state {"generation":321,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":12,"content_source_credit":0,"derived_artifact_credit":0,"direct_net":2098,"estimated_tokens_saved":2098,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":215,"response_debit":1233,"source_credit_count":0,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":3546},"plan":{"calls":30,"content_source_credit":30882,"derived_artifact_credit":2416,"direct_net":992,"estimated_tokens_saved":992,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":3267,"response_debit":46548,"source_credit_count":13,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":17509},"review":{"calls":304,"content_source_credit":2360212,"derived_artifact_credit":4230,"direct_net":1369092,"estimated_tokens_saved":1369092,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":53524,"response_debit":948805,"source_credit_count":181,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":6979}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":346,"content_source_credit":2391094,"derived_artifact_credit":6646,"direct_net":1372182,"estimated_tokens_saved":1372182,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":57006,"response_debit":996586,"source_credit_count":194,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":28034},"wave_id":"24vcq engineering-principles-in-practice"} -->
<!-- wave:context-efficiency end -->

## Estimated Exploration Avoided

<!-- wave:exploration-avoided begin -->

This is a bounded estimate from exact-match memory advisories. It is not added to measured Context Efficiency.

| Advisory surfaces | Citations | Records credited | Estimated tokens avoided |
| ---: | ---: | ---: | ---: |
| 8 | 0 | 2 | 10,544,392 |

estimated: a surfaced (or cited) advisory does not prove a re-exploration was avoided; this is grounded in the measured cost of the original exploration, scaled by a bounded exact-match attribution, and is NEVER summed into the measured Context Efficiency token total.

<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":2,"estimated_exploration_avoided":10544392,"surfaced_events":8} -->
<!-- wave:exploration-avoided end -->
