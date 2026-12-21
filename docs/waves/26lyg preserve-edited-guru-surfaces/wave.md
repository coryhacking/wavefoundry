# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-12-20
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `26lyg preserve-edited-guru-surfaces`
Title: Automatic migration of edited Guru roles

## Objective

Projects upgrading to Investigator can retain custom role wording and harmless formatting changes without hand-editing files. The ordinary preview identifies anything that cannot migrate safely before the upgrade changes the project.

## Specs

Spec ID: `26lyh-enh preserve-edited-guru-surfaces`
Spec Status: `implemented`

## Participants

- Coordinator: wave-coordinator
- Write-owning roles: implementer, technical-writer
- Requested review lanes: architecture-reviewer, code-reviewer, qa-reviewer, docs-contract-reviewer, security-reviewer
- Required review lanes: code-reviewer, qa-reviewer, architecture-reviewer, docs-contract-reviewer, release-reviewer, security-reviewer

Completed At: 2026-12-20

## Wave Summary

Wave `26lyg preserve-edited-guru-surfaces` (Automatic migration of edited Guru roles) delivered one spec: Migrate edited Guru roles without losing project instructions.

Intent outcome: Achieved for the exercised upgrade paths. All six lanes approved. The released v1.59.0 preview passed on spaced metadata, reported the remaining caller at line 14 and preserved source bytes. Preview and render preserved literal examples and rejected conflicting identities. The earlier six-path upgrade completed through the storage continuation. After repairs we repeated preview and rendering, excluding full indexing. Native Windows ACL behavior remains unverified. The pre-indexed fixture timed out during setup.

**Specs delivered:**

- **Migrate edited Guru roles without losing project instructions** (`26lyh-enh preserve-edited-guru-surfaces`) — AC-1, AC-2, AC-3, AC-4 and AC-5 completed. Key decisions: Recognize project roles from independent identity fields and preserve unknown text; Require stronger evidence for disposable native files.

## Watchpoints

- A project role is preserved while generated host files may be replaced. Neither a matching filename nor a familiar sentence establishes ownership of a tool policy.
- Block migration on ambiguous ownership or a conflicting destination. A retry must preserve the last good copy of local guidance.

## Finding Synthesis

<!-- wave:finding-synthesis begin -->
| Current finding | Disposition | Open block | Repair | Approval recheck |
| --- | --- | --- | --- | --- |
| legacy-role-lint | do_now | no | completed | release-reviewer |
| markdown-context | do_now | no | completed | code-reviewer, qa-reviewer, docs-contract-reviewer |
| markdown-list-fence | do_now | no | completed | qa-reviewer, code-reviewer, docs-contract-reviewer |
| private-publication | do_now | no | completed | security-reviewer |
| retry-access | not_issue | no | not_required | docs-contract-reviewer |
| role-lint | do_now | no | completed | architecture-reviewer |

*Machine review state — 6 findings; current: do_now 5, maybe_later 0, dont_do_later 0, not_issue 1*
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

- operator-signoff: <approved when operator confirms closure>

## Dependencies

- One admitted spec. No external wave dependencies.

## Outputs Expected

Demonstrate ordinary upgrade preview, migration, rerender and interrupted recovery on isolated projects. Keep the retired Guru names unavailable as commands.

## Completion Criteria

Verify the admitted acceptance criteria and current independent review evidence. Report unresolved decisions before operator signoff.

## Handoff

Delivery verified and reviewed for release 1.64.0. See Review Checkpoints for evidence and limitations.

## Review Checkpoints

### Current delivery assessment

2026-12-20: Intent outcome: Achieved for the exercised upgrade paths. All six lanes approved. The released v1.59.0 preview passed on spaced metadata, reported the remaining caller at line 14 and preserved source bytes. Preview and render preserved literal examples and rejected conflicting identities. The earlier six-path upgrade completed through the storage continuation. After repairs we repeated preview and rendering, excluding full indexing. Native Windows ACL behavior remains unverified. The pre-indexed fixture timed out during setup.

### Delivery review and retrospective

All six required lanes approved the repaired tree (d8a8a948c9a42ffc62491d67106b74571a20eba1). Code, QA and documentation replayed comments, list continuations, multiline spans, literal preservation and caller locations. Architecture verified role lint. Security interrupted publication before the final mode change and found the temporary copy private. Release replayed ordinary v1.59.0 preview with spaced metadata. All five findings have completed repairs.

The key lessons are to interpret Markdown in its enclosing block, test the installed consumer before extraction and create private files with restricted access from the start. The migration tests and upgrade instructions cover them. Memory preview proposed no additional records. A separate memory would duplicate those controls.

### Honest assessments

2026-12-20 — Close. All required approvals, checklist items and release qualifications are complete. Windows ACL tests used simulated descriptors. Full legacy indexing succeeded before the final Markdown repairs. The final preview and render controls passed. No additional decision remains.

2026-12-20 — Implementation. The initial combined suite passed, but independent review found gaps. Literal handling, legacy lint and file permissions needed repair.

2026-12-20 — Review. Independent reverification is complete. The final default suite passed (wf-run:c2fe9ffed5ad4fb682b1361ee3965c90). Native Windows ACLs remain untested. The final legacy replay covered preview and focused rendering.

### Earlier assessment

2026-12-20: Intent outcome: Partial while reverification is pending. The disposable v1.59.0 runner completed the six-path migration through its ordinary storage continuation. Independent reviewers found gaps in Markdown handling, metadata syntax and creation permissions. Targeted controls now pass. Windows descriptor coverage is synthetic and the earlier pre-indexed setup trials timed out.

### Delivery observations

The released consumer ran against a disposable no-index checkout and an incoming test archive before delivery repairs. See the spec log for the storage restart, failed setup trials and limits. Independent code, QA and documentation review identified examples and comments that confused the migration. Architecture review caught role metadata rejected by lint. Security review found a window of excess access before the final mode setting. The repair uses the shared Markdown scanner, emits valid role identity metadata and limits the initial POSIX file mode. The Windows writer retains its ACL-based creation behavior.

### Readiness history

2026-12-20 — The operator requested implementation of both planned waves. Standard primer and fixed architecture, security, QA and reality seats reviewed 58122112. The rotating docs-contract reviewer required an explicit ownership and permissions check for an interrupted retry. Requirement 6 and AC-4 now cover it. All six specialists approved after focused replay at spec 3da43d0990735a43. The chair found intent fit establishes. Verify protection on the actual implementation before delivery.

QA prediction before briefing

**26lyh — AC-1, AC-5**
**Input:** A v1.59.0 project with valid Guru identity, reordered metadata, rewritten guidance, CRLF and a `GuruService` contract path.
**Predicted:** Normal preview accepts migration. Upgrade produces the Investigator role while preserving all project-owned bytes through rerender.
**Disproof:** The resulting contract path reads `InvestigatorService`.

- 2026-12-20 — Product-owner scope at admission. The operator requested wider automatic conversion. The admission covers edited roles and benign native variations. Protect local guidance and effective permissions, and show actionable conflicts during preview. Confirm the admission at Prepare. No readiness or delivery approval recorded.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 106 | 3,818 |
| implement | 25 | 0 |
| review | 1,083 | 0 |
| **Total** | **1,214** | **3,818** |

<!-- wave:context-efficiency-state {"generation":1198,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":25,"content_source_credit":0,"derived_artifact_credit":0,"direct_net":-148,"estimated_tokens_saved":0,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":673,"response_debit":4651,"source_credit_count":0,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":5176},"plan":{"calls":106,"content_source_credit":486286,"derived_artifact_credit":4842,"direct_net":3818,"estimated_tokens_saved":3818,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":23031,"response_debit":471623,"source_credit_count":55,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7344},"review":{"calls":1083,"content_source_credit":5528016,"derived_artifact_credit":1877,"direct_net":-13845457,"estimated_tokens_saved":0,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":66413,"response_debit":19316336,"source_credit_count":205,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7399}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":1214,"content_source_credit":6014302,"derived_artifact_credit":6719,"direct_net":-13841787,"estimated_tokens_saved":3818,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":90117,"response_debit":19792610,"source_credit_count":260,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":19919},"wave_id":"26lyg preserve-edited-guru-surfaces"} -->
<!-- wave:context-efficiency end -->

## Estimated Exploration Avoided

<!-- wave:exploration-avoided begin -->

This is a bounded estimate from exact-match memory advisories. It is not added to measured Context Efficiency.

| Advisory surfaces | Citations | Records credited | Estimated tokens avoided |
| ---: | ---: | ---: | ---: |
| 51 | 0 | 26 | 28,111,884 |

estimated: a surfaced (or cited) advisory does not prove a re-exploration was avoided; this is grounded in the measured cost of the original exploration, scaled by a bounded exact-match attribution, and is NEVER summed into the measured Context Efficiency token total.

<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":26,"estimated_exploration_avoided":28111884,"surfaced_events":51} -->
<!-- wave:exploration-avoided end -->
