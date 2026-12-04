# Wave Record

Owner: Engineering
Status: closed
Last verified: 2026-12-03
review-evidence-source: events.jsonl

review-policy-reprepare-required: false
wave-id: `25463 windows-launcher-and-renamed-zip-scans`
Title: Windows Launcher And Renamed Zip Scans

## Objective

Operators can upgrade from a native Windows agent shell where System32 is absent from PATH. A renamed ZIP backup is still an intentional scanner omission, and oversized text still blocks the docs gate.

## Specs

Spec ID: `2537g-bug windows-resolve-python-without-system32-path`
Spec Status: `implemented`

Spec ID: `2537h-bug oversized-renamed-zip-scan-classification`
Spec Status: `implemented`

## Participants

- Coordinator: Engineering
- Write-owning roles: Implementer
- Requested review lanes: security-reviewer, qa-reviewer, release-reviewer
- Required review lanes: code-reviewer, qa-reviewer, release-reviewer, security-reviewer

Completed At: 2026-12-03

## Wave Summary

Wave `25463` (Windows Launcher And Renamed Zip Scans) delivered two specs: Resolve Python from native Windows agent shells and Recognize oversized ZIP archives under unfamiliar names.

Intent outcome: established for the archive through the scanner on macOS. The scanner intentionally omits both names of the same oversized ZIP and still evaluates path-only rules. Oversized text and damaged directory controls still report incomplete scans. Windows intent is partially established by the renderer and its known-bad controls. The native launcher must still execute in the affected downstream agent shell after upgrade. The release guidance names the installed build, missing-System32 fallback and missing-interpreter control.

The delivery chair considered the red-team primer and the architecture, security, QA and reality seats. Release review was the rotating seat. The reviewers agreed on approval with partial overall intent until native Windows confirmation. The released scanner returned exit 2 with only the renamed archive incomplete. The candidate returned exit 0 on the same scratch project after an incremental retry. With oversized UTF-8, UTF-16 and truncated ZIP controls added, those three still failed. The launcher and scanner focused run passed 362 tests across two files. The ZIP comment check can include adjacent raw bytes within its cap. It does not open or decompress entries.

The integrated run found that the venv-layout census mistook the two launcher PATH hints for hardcoded venv paths. Independent reverification confirmed the repair permits those exact lines in the renderer and still rejects genuine venv literals inside and outside the launcher text. The model deadline file also failed under load and passed all 21 tests in the focused retry. Both affected files passed together. The first full run was stopped after the census failure.

The four-worker full run passed 263 files. The sole error was a documentation assertion tied to a README heading removed by the earlier onboarding edit. Independent code review reproduced that error and verified the redirected assertion still rejects omissions in the canonical install-log guide. The retrieval suite passed all 1,063 tests with the repair. The chair reconfirmed approval on the unchanged launcher and scanner behavior.

The final four-worker framework run passed 13,781 tests across 264 files with 17 skips. The receipt records input hash `9d71ee49bbcc42d9a758d10f78c2ebb6e6fca4d348cb26715a54d322d5e4ae56`. Native Windows remains a downstream verification item. The operator owns closure and release.

**Specs delivered:**

- **Resolve Python from native Windows agent shells** (`2537g-bug windows-resolve-python-without-system32-path`) — AC-1, AC-2 and AC-3 completed. Key decisions: Prefer System32 and search directly for Python when discovery needs a fallback.
- **Recognize oversized ZIP archives under unfamiliar names** (`2537h-bug oversized-renamed-zip-scan-classification`) — AC-1, AC-2 and AC-3 completed. Key decisions: Recognize oversized ZIPs by bounded archive structure.

## Watchpoints

- Follow-up: retain native Windows verification for the downstream operator after release. Use the same archive under two names for the scanner comparison.

## Finding Synthesis

<!-- wave:finding-synthesis begin -->
| Current finding | Disposition | Open block | Repair | Approval recheck |
| --- | --- | --- | --- | --- |
| audit-readme-anchor | do_now | no | completed | code-reviewer, council-delivery |
| launcher-venv-census-path-hints | do_now | no | completed | code-reviewer, council-delivery |

*Machine review state — 2 findings; current: do_now 2, maybe_later 0, dont_do_later 0, not_issue 0*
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
| release-reviewer | readiness | approved | release-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| release-reviewer | delivery | approved | release-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| security-reviewer | readiness | approved | security-reviewer approved readiness after every affected repair (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| security-reviewer | delivery | approved | security-reviewer approved delivery after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
| operator-signoff | delivery | approved | operator authorized closure after every affected repair (not receipt-bound) (recording handle (Git email): coryhacking) (local account: coryhacking) | none |
<!-- wave:review-status end -->

- operator-signoff: <approved when operator confirms closure>

## Dependencies

- No external wave dependencies. Declare intra-wave dependencies with a `Depends On:` line containing full backticked spec IDs in each roster entry under `## Specs`.

## Review Checkpoints

### Current delivery assessment

2026-12-03: Intent outcome: established for the archive through the scanner on macOS. The scanner intentionally omits both names of the same oversized ZIP and still evaluates path-only rules. Oversized text and damaged directory controls still report incomplete scans. Windows intent is partially established by the renderer and its known-bad controls. The native launcher must still execute in the affected downstream agent shell after upgrade. The release guidance names the installed build, missing-System32 fallback and missing-interpreter control.

The delivery chair considered the red-team primer and the architecture, security, QA and reality seats. Release review was the rotating seat. The reviewers agreed on approval with partial overall intent until native Windows confirmation. The released scanner returned exit 2 with only the renamed archive incomplete. The candidate returned exit 0 on the same scratch project after an incremental retry. With oversized UTF-8, UTF-16 and truncated ZIP controls added, those three still failed. The launcher and scanner focused run passed 362 tests across two files. The ZIP comment check can include adjacent raw bytes within its cap. It does not open or decompress entries.

The integrated run found that the venv-layout census mistook the two launcher PATH hints for hardcoded venv paths. Independent reverification confirmed the repair permits those exact lines in the renderer and still rejects genuine venv literals inside and outside the launcher text. The model deadline file also failed under load and passed all 21 tests in the focused retry. Both affected files passed together. The first full run was stopped after the census failure.

The four-worker full run passed 263 files. The sole error was a documentation assertion tied to a README heading removed by the earlier onboarding edit. Independent code review reproduced that error and verified the redirected assertion still rejects omissions in the canonical install-log guide. The retrieval suite passed all 1,063 tests with the repair. The chair reconfirmed approval on the unchanged launcher and scanner behavior.

The final four-worker framework run passed 13,781 tests across 264 files with 17 skips. The receipt records input hash `9d71ee49bbcc42d9a758d10f78c2ebb6e6fca4d348cb26715a54d322d5e4ae56`. Native Windows remains a downstream verification item. The operator owns closure and release.

### Readiness assessment

2026-12-03: The readiness chair approved after the adversarial primer, the architecture, security, QA and reality checks, and the rotating release review. Code review confirmed the interpreter selection constraint. QA predicted both outcomes before receiving the primer and independently reproduced the archive failure through the public scanner. The plan covers an installed launcher using System32 by full path, a built-in PATH fallback and the same executable at dispatch. The archive check classifies bounded structural metadata and preserves filename rules. Native Windows process behavior remains a downstream observation.

Implementer ownership split by code path. The coordinator owns the launcher and native field guidance. The delegated scanner implementer owns scanner classification, its tests and coverage guide. Both assignments use the session model, with separate contexts for the independent reviews.

## Context Efficiency

<!-- wave:context-efficiency begin -->

Estimated context avoided uses whole eligible text-file, workflow-prompt and derived-artifact credits, minus recorded request and response tokens. This baseline does not prove what an agent otherwise would have read or spent. Any quality-equivalent paired-evaluation residual is recorded separately in the checkpoint state and included in the total.

| Stage | Tool calls | Estimated context avoided |
| --- | ---: | ---: |
| plan | 58 | 1,421,667 |
| implement | 73 | 404,121 |
| review | 92 | 1,066,411 |
| **Total** | **223** | **2,892,199** |

<!-- wave:context-efficiency-state {"generation":174,"measurement_status":"healthy","pending":false,"schema_version":1,"stages":{"implement":{"calls":73,"content_source_credit":476435,"derived_artifact_credit":0,"direct_net":404121,"estimated_tokens_saved":404121,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":2632,"response_debit":74112,"source_credit_count":22,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":4430},"plan":{"calls":58,"content_source_credit":1527296,"derived_artifact_credit":4307,"direct_net":1421667,"estimated_tokens_saved":1421667,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":5232,"response_debit":111747,"source_credit_count":37,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":7043},"review":{"calls":92,"content_source_credit":1303108,"derived_artifact_credit":3469,"direct_net":1066411,"estimated_tokens_saved":1066411,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":17238,"response_debit":229907,"source_credit_count":66,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":6979}},"store_instance_id":"f294635fbf24489a9a50af63451b2532","totals":{"calls":223,"content_source_credit":3306839,"derived_artifact_credit":7776,"direct_net":2892199,"estimated_tokens_saved":2892199,"matched_pair_residual":0,"paired_evaluation_count":0,"request_debit":25102,"response_debit":415766,"source_credit_count":125,"source_credit_drop_count":0,"structural_source_credit":0,"workflow_prompt_credit":18452},"wave_id":"25463 windows-launcher-and-renamed-zip-scans"} -->
<!-- wave:context-efficiency end -->

## Estimated Exploration Avoided

<!-- wave:exploration-avoided begin -->

This is a bounded estimate from exact-match memory advisories. It is not added to measured Context Efficiency.

| Advisory surfaces | Citations | Records credited | Estimated tokens avoided |
| ---: | ---: | ---: | ---: |
| 20 | 0 | 14 | 7,291,655 |

estimated: a surfaced (or cited) advisory does not prove a re-exploration was avoided; this is grounded in the measured cost of the original exploration, scaled by a bounded exact-match attribution, and is NEVER summed into the measured Context Efficiency token total.

<!-- wave:exploration-avoided-state {"cited_events":0,"credited_records":14,"estimated_exploration_avoided":7291655,"surfaced_events":20} -->
<!-- wave:exploration-avoided end -->
