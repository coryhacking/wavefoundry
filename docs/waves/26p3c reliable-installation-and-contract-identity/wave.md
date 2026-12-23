# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-12-22
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `26p3c reliable-installation-and-contract-identity`
Title: Reliable installation and contract identity

## Objective

A project team can complete Phase 2 with usable prompts and review roles, then ask Investigator a question and verify its answer. Authors can allocate distinct IDs for architecture decisions and new behavior contracts while existing links and publication settings stay intact.

## Specs

Spec ID: `26p3b-bug resolve-complete-framework-seeds-by-number`
Spec Status: `implemented`

Spec ID: `26p3a-bug restore-investigator-discovery-across-installs-and-upgrades`
Spec Status: `implemented`

Spec ID: `26p39-doc clarify-behavior-contract-identity-and-traceability`
Spec Status: `implemented`

Spec ID: `26p3e-enh allocate-architecture-decision-ids`
Spec Status: `implemented`

Spec ID: `26p3f-enh bootstrap-phase-two-prompts-and-manifest`
Spec Status: `implemented`

Spec ID: `26p3d-enh provide-docs-contract-reviewer-when-required`
Spec Status: `implemented`

## Participants

- Coordinator: Wave Coordinator
- Write-owning roles: Framework engineer, MCP engineer, install engineer, upgrade engineer, technical writer and QA
- Requested review lanes: architecture-reviewer, security-reviewer, docs-contract-reviewer, qa-reviewer, release-reviewer
- Required review lanes: code-reviewer, qa-reviewer, architecture-reviewer, docs-contract-reviewer, release-reviewer, security-reviewer

Completed At: 2026-12-22

## Wave Summary

Wave `26p3c reliable-installation-and-contract-identity` (Reliable installation and contract identity) delivered 6 specs: Return the complete requested framework seed, Require Investigator in Phase 2 and restore it on upgrade, Give new behavior contracts permanent lifecycle IDs, Allocate architecture decision IDs directly, Bootstrap missing lifecycle prompts and the Phase 2 manifest, and Provide a docs-contract reviewer when required.

Intent outcome: Achieved in the tested configurations. Independent reviewers verified all seven repairs and QA checked the six intended outcomes. The seed tool and resource return complete source (26p3b). Phase 2 supplies Investigator and checks a cited answer (26p3a), and row 2.9 preserves local prompts while identifying remaining author work (26p3f). Enabled projects can select the contract reviewer (26p3d). New contracts retain descriptive names and stable IDs alongside legacy records (26p39). ADR authors obtain a stem and publish the decision and index separately (26p3e). The delegated setup answer matched setup_wavefoundry.py lines 451–530. A fresh MCP session showed ready indexes and confirmed the installer dispatch in upgrade_bundle.py lines 465–471. Host fixture results do not establish live behavior on other operators’ machines.

**Specs delivered:**

- **Return the complete requested framework seed** (`26p3b-bug resolve-complete-framework-seeds-by-number`) — AC-1, AC-2, AC-3 and AC-4 completed. Key decisions: Planner prefers reading the selected installed file.
- **Require Investigator in Phase 2 and restore it on upgrade** (`26p3a-bug restore-investigator-discovery-across-installs-and-upgrades`) — AC-1, AC-2, AC-3, AC-4, AC-5, AC-6, AC-7, AC-8 and AC-9 completed. Key decisions: Planner recommends a single role and explicit resolution; Operator requires Investigator on every Phase 2 install. Create the role at 2.5 and verify it at 2.13.6.
- **Give new behavior contracts permanent lifecycle IDs** (`26p39-doc clarify-behavior-contract-identity-and-traceability`) — AC-1, AC-2, AC-3, AC-4, AC-5 and AC-6 completed. Key decisions: Give new contracts a permanent lifecycle prefix and descriptive slug. Preserve existing filenames; Reuse the lifecycle allocator with a distinct contract kind.
- **Allocate architecture decision IDs directly** (`26p3e-enh allocate-architecture-decision-ids`) — AC-1, AC-2, AC-3 and AC-4 completed. Key decisions: Expose the reserved ADR kind through the existing allocator.
- **Bootstrap missing lifecycle prompts and the Phase 2 manifest** (`26p3f-enh bootstrap-phase-two-prompts-and-manifest`) — AC-1, AC-2, AC-3 and AC-4 completed. Key decisions: Reuse public sync only at the active row.
- **Provide a docs-contract reviewer when required** (`26p3d-enh provide-docs-contract-reviewer-when-required`) — AC-1, AC-2, AC-3 and AC-4 completed. Key decisions: Provision configured projects and use the installed seed for later selection.

## Watchpoints

- Use the complete installed role seed for 26p3a. A short search result or a list of available skills cannot establish successful installation.
- The Phase 2 gate already requires MCP. Create Investigator at 2.5, link it at 2.9 and verify actual use at 2.13.6. Preserve host permissions and project edits.
- 26p39 retains its original planning ID. Its revised scope includes code and tests. Verify the shared allocator and both contract naming conventions. Keep the current MCP contract in place.
- Keep the docs-contract reviewer conditional on the project review policy. Preserve existing authored files during role creation and prompt generation. Generate the required row 2.9 baseline before checking it.
- Keep remaining upgrade, platform and test reliability items in [the downstream review](../../reports/waveforge-3.3.0-upstream-triage.md) for follow-up waves.

## Finding Synthesis

<!-- wave:finding-synthesis begin -->
| Current finding | Disposition | Open block | Repair | Approval recheck |
| --- | --- | --- | --- | --- |
| 26p3c-adr | do_now | no | completed | architecture-reviewer |
| 26p3c-catalog | do_now | no | completed | release-reviewer |
| 26p3c-manifest | do_now | no | completed | architecture-reviewer |
| 26p3c-resume | do_now | no | completed | security-reviewer |
| 26p3c-reviewer | do_now | no | completed | docs-contract-reviewer |
| 26p3c-role | do_now | no | completed | qa-reviewer |
| 26p3c-wrapper | do_now | no | completed | code-reviewer |

*Machine review state — 7 findings; current: do_now 7, maybe_later 0, dont_do_later 0, not_issue 0*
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
| security-reviewer | readiness | approved | security-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| security-reviewer | delivery | approved | security-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| operator-signoff | delivery | approved | operator authorized closure after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
<!-- wave:review-status end -->

- operator-signoff: The operator authorized closure, commit, push and publication of 1.65.0 after all checks pass.

## Dependencies

- No external prerequisites or required ordering between specs. Each outcome can be tested independently. Integrate seed lookup first so the install rehearsal can exercise the public tool.
- One MCP engineer owns server and shared retrieval edits for 26p3b and 26p3a. One allocator owner integrates 26p39 and 26p3e. The coordinator serializes edits to the MCP contract, vocabulary, renderer, installation seeds and shared tests.
- Develop role, prompt and ID changes against isolated examples. Rehearse the combined install in row order using the same packaged sources. The new roles have different rules. Every project gets Investigator, while project policy selects the contract reviewer.

## Review Checkpoints

- 2026-12-22 — prepare-council passed. Six specialist approvals and a full council review with a red-team primer, four fixed seats and the rotating docs-contract reviewer. The chair found majority support and no blockers. See events.jsonl for the QA prediction and checks against each intent. Delivery must exercise mixed contract and code targets, concurrent ID publication and ordered install logs. The operator authorized closure and publication of 1.65.0 after checks pass and kept uv at 0.13.10.

- Product-owner admission review, 2026-12-22. The planning reviewer recommended all three changes once 26p39 covered real allocation and compatibility. The revised spec includes those checks. This is an admission assessment only.
- Product-owner expansion, 2026-12-22. The operator approved adding the contract reviewer, ADR allocation and Phase 2 prompt generation. Acceptance requires usable installed guidance, safe repeat runs and no new review obligation for an unrelated project.
- Work allocation. Three isolated planning lanes own 26p3d, 26p3e and 26p3f. The coordinator checks scope and shared edits. Use independent specialists and a full-depth council for trusted content and upgrade boundaries. Reserve the suite for an isolated run.
- Readiness review should check complete trusted seed access, preservation of edited host files, install-log compatibility and project-scoped ID uniqueness. Reviewers inspect the proposed changes independently.
- Delivery review should compare fresh and upgraded projects. Check the installed tools, cited answer and contract links with both deliberate failures and working controls.

### Current delivery assessment

Intent outcome: Achieved in the tested configurations. Independent reviewers verified all seven repairs and QA checked the six intended outcomes. The seed tool and resource return complete source (26p3b). Phase 2 supplies Investigator and checks a cited answer (26p3a), and row 2.9 preserves local prompts while identifying remaining author work (26p3f). Enabled projects can select the contract reviewer (26p3d). New contracts retain descriptive names and stable IDs alongside legacy records (26p39). ADR authors obtain a stem and publish the decision and index separately (26p3e). The delegated setup answer matched setup_wavefoundry.py lines 451–530. A fresh MCP session showed ready indexes and confirmed the installer dispatch in upgrade_bundle.py lines 465–471. Host fixture results do not establish live behavior on other operators’ machines.

### Delivery repairs

- Code, QA, architecture, security, release and docs-contract reviewers approved delivery. The typed ledger records the seven repairs. The checks covered 73 installed seeds, all five generated wrappers, hidden evidence, incomplete instructions, edited wrappers and overlapping writes.
- ADR preview remains read-only. For publication, pass a completed draft to the same allocator with `--create-in docs/architecture/decisions`. Use the final stem to update the index. Reusing the contract lock prevents competing previews from assigning the same saved prefix.

- Docs-contract review: performed. Seed 007 now explains persistent and one-time reviewer selection. The reviewer checked reordered catalogs, hidden-only instructions and conflicts with local edits. The final mapping preserved local bytes.
- Retrospective. A successful render alone cannot prove that an agent can use the role. Install audit checks the actual workflow, wrapper destinations and one live record. The workflow guidance, source checks and regression tests carry this lesson. Memory preview found no additional candidate to promote.

### Release qualification follow-up

The second profile exposed two test setup errors. The rename test had already migrated its inputs before removing the manifest. It now starts at first migration. The shortcut test changed a global table that this vocabulary recomputes per project. It now injects the ambiguity at the resolved table and checks that the resolver ran. Both original tests passed in clean copies of the default, second and declared configurations. The shipped code and expectations stayed the same.

The independent QA replay passed both profile tests and rejected six deliberately broken cases. Full qualification passed on 2026-12-22. The default and declared runs each counted 14,501 tests with 44 skips. The second vocabulary counted 14,465 with 79 skips. Both compatibility comparisons matched across 281 files. The extra 35 skips were designated default-only. No qualification exception was used.

### Installation and upgrade evidence

- The seed client compared complete source text through the tool and resource. Phase 2 tests exercised the configured record layouts, a missing authored prompt, an edited prompt and a repeated sync. A separate extracted candidate with all four wrapper families restored the role after deletion.
- The historical renderer supplied five native files per vocabulary. Before repair only the stock set matched. The migration fixture recognized the alternate sets and refused local wrapper edits. Native Windows permission cases require a Windows runner.
- The isolated reviewer received seed 241 (SHA-256 `704858cf86304e13a3e75deb159f555a4fdd7640955eb11c23a9b060ade89939`) with the brief to verify the ADR command’s stdout and filesystem effects. The reviewer identified DOC-001 at `26aaa-contract decision-authoring.md` line 3 (SHA-256 `f43e028fa5fbf4fa73b3389859af519ed9efbcdfa7a5d16c7a08c961e826c4e4`). The command printed a stem and created no page. The repaired example (SHA-256 `fbd4d033610536284e6705f04d72133d1c77a3647f09085eca980e74b97368bb`) passed independent replay with five refusal controls. The separate `test_docs_contract_lifecycle.py` fixture exercises typed findings, repair, independent approval and close with scripted verdicts.
- The project retained existing and nested pages, an external authority and custom instructions through repeated rendering. A new contract raised the project count by one. The encoded link and exclusion checks passed. The allocator uses a no-replace hard link for completed Markdown. Filesystems without hard links refuse that operation.

## Current assumptions

The default contract home is `docs/architecture/contracts/`. A project may already maintain a different authority. The lifecycle prefix is local to the issuing project.

## Outputs produced or expected

- Complete seed retrieval through MCP, required Investigator setup and a verifiable Phase 2 install log.
- A contract allocation command, updated authoring guidance and mixed-project regression coverage.

- A usable contract reviewer where policy requires one, an ADR allocation command and repeatable prompt and manifest generation at row 2.9.

## Completion criteria

- Compare seeds 030 and 211 with installed sources. Confirm the right file and complete content through the public tool and resource.
- Rehearse installation, repair and upgrade. Observe native routing where permitted and the canonical workflow on an instruction-only host. Check citations against project files.
- Create two contracts and revise the first twice. Verify stable identity, collision protection, existing links, review and lint coverage, and publication boundaries.
- Rehearse enabled and disabled reviewer selection, a custom records root, an edited prompt and a retry. Check the generated ADR filename against the decision index and verify the release includes the new assets.
- Record review evidence and any remaining limitations through the standard wave process.

## Handoff or next-wave notes

The reviewers verified the repaired installation and publication paths. Keep the remaining upgrade, reviewer and test reliability findings in the upstream triage for separate planning.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 854 | 8,095,602 |
| implement | 669 | 7,939,810 |
| review | 797 | 4,962,469 |
| **Total** | **2,320** | **20,997,881** |

<!-- wave:context-efficiency-state {"generation":1575,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":669,"content_source_credit":9473254,"derived_artifact_credit":0,"direct_net":7939810,"estimated_tokens_saved":7939810,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":20353,"response_debit":1517202,"source_credit_count":265,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":4111},"plan":{"calls":854,"content_source_credit":11436439,"derived_artifact_credit":9523,"direct_net":8095602,"estimated_tokens_saved":8095602,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":30211,"response_debit":3327497,"source_credit_count":699,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7348},"review":{"calls":797,"content_source_credit":8378132,"derived_artifact_credit":1212,"direct_net":4962469,"estimated_tokens_saved":4962469,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":51502,"response_debit":3372772,"source_credit_count":292,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7399}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":2320,"content_source_credit":29287825,"derived_artifact_credit":10735,"direct_net":20997881,"estimated_tokens_saved":20997881,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":102066,"response_debit":8217471,"source_credit_count":1256,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":18858},"wave_id":"26p3c reliable-installation-and-contract-identity"} -->
<!-- wave:context-efficiency end -->

## Estimated Exploration Avoided

<!-- wave:exploration-avoided begin -->

This is a bounded estimate from exact-match memory advisories. It is not added to measured Context Efficiency.

| Advisory surfaces | Citations | Records credited | Estimated tokens avoided |
| ---: | ---: | ---: | ---: |
| 112 | 0 | 41 | 32,557,097 |

estimated: a surfaced (or cited) advisory does not prove a re-exploration was avoided; this is grounded in the measured cost of the original exploration, scaled by a bounded exact-match attribution, and is NEVER summed into the measured Context Efficiency token total.

<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":41,"estimated_exploration_avoided":32557097,"surfaced_events":112} -->
<!-- wave:exploration-avoided end -->
