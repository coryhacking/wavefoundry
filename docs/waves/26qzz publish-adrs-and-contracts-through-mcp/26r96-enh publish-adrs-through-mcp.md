# Publish architecture decisions through MCP

Spec ID: `26r96-enh publish-adrs-through-mcp`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-22
Wave: 26qzz publish-adrs-and-contracts-through-mcp

## Rationale

The lifecycle CLI saves the completed ADR page. A separate manual edit makes it discoverable. An interrupted author can leave a valid page without a link and hit a duplicate refusal on retry.

## Product Intent

Under Horizon 3 in `VISION.md`, decision authors can hand off a decision that readers find in the ADR table with its actual ID and chosen status. Measure success by following exactly one valid link after both normal creation and recovery (AC-2 and AC-3). The author still interviews the operator and checks feasibility before saving a decision.

## Requirements

1. Expose `wf_new_adr(slug, markdown, mode="dry_run")` as a write tool in the configured project, outside spec aliases and low-risk automatic approvals. Only `create` writes. Use the project allocator and `<prefix>-adr <slug>.md`. Return the final ID, relative path, index path, link and separate mutation flags. Leave previews unreserved.
2. Require a finished UTF-8 draft with the template heading `# <id>-adr — Title`, owner, supported status, verification date and populated Context, Decision, Consequences and Alternatives Considered. Substitute the prefix only in the heading. Maintain the single `## Index` ADR/Title/Status table in `docs/architecture/decisions/README.md`. Leave hub links to the author.
3. Validate draft structure, plain display fields and the index before writing. Use contained paths, reject redirects, malformed or ambiguous targets and conflicting slug or identity claims. Encode spaces as `%20`. Preserve unrelated bytes. Recheck under a single lifecycle lock, use exclusive page publication and atomic replacement of the unchanged index. Serialize cooperating writers and detect intervening edits before replacement.
4. If the index write fails, report partial success with the saved identity and a retry instruction. Reuse a unique same-kind, same-collection and same-slug page only when the draft rendered with that ID matches byte for byte. Repair only an absent link. Refuse divergence, duplicate links and conflicting entries. Make a completed retry a no-op.
5. Preserve the authoring workflow, existing review authority, upgrade guards and CLI fallback. Update tool discovery, action recording, relevant tests and installed and local instructions. State what the caller must still verify.

## Scope

Deliver the decision tool and shared publication mechanics first. Contract-specific behavior belongs to `26rd1-enh publish-contracts-through-mcp`. Exclude migrations, automatic approval, semantic validation of the author's conclusions, edits to existing pages, arbitrary file writes and publication to TechDocs.

## Acceptance Criteria

- [x] AC-1: Calling the registered `wf_new_adr` with a finished draft defaults to a read-only preview with prospective ID, page path, index path and link. Two previews reserve nothing. Explicit create returns the actual identity and paths, page creation and index update flags.
- [x] AC-2: A decision from the template keeps its status, gets the allocated heading and exactly one resolvable README row. Reject empty or unfinished drafts, invalid metadata, unsafe titles, invalid slug or mode and missing or ambiguous tables before publication.
- [x] AC-3: Concurrent creates preserve both unrelated entries and distinct IDs. An exact retry after a failed index update repairs only that link, a further retry changes nothing, and a changed draft or conflicting link fails without overwriting.
- [x] AC-4: The tools respect write permissions, containment and upgrade restrictions. Tests exercise registered handlers, negative controls, manifest compatibility, offline fallback and unchanged spec creation. The workflow and MCP contract explain creation, retry and revision.

## Tasks

- [x] Implement the ADR publisher and register the guarded MCP operation.
- [x] Exercise preview, conflict, concurrency, interruption and retry on disposable targets.
- [x] Align instructions, tool contracts and compatibility fixtures, then validate the integrated result.

## Agent Execution Graph

| Workstream | Owner | Depends On | Notes |
| --- | --- | --- | --- |
| Publication | Framework engineer | Readiness | Own the ADR validation and link path |
| Registration | MCP engineer | API agreement | Own server, permissions and fixtures |
| Guidance | Technical writer | API agreement | Own prompts and installation text |
| Verification | QA | Publication and registration | Replay through public tools before acceptance |

## Serialization Points

- `.wavefoundry/framework/scripts/lifecycle_id.py`
- `.wavefoundry/framework/scripts/artifact_publication.py`
- `.wavefoundry/framework/scripts/wf_server/server_impl.py`
- `.wavefoundry/framework/scripts/mcp_tool_roster.py`
- `.wavefoundry/framework/scripts/publication_control.py`
- `.wavefoundry/framework/scripts/action_record.py`
- `.wavefoundry/framework/scripts/tests/test_artifact_publication.py`
- `.wavefoundry/framework/scripts/tests/fixtures/tool-surface-golden.json`
- `.wavefoundry/framework/seeds/040-docs-structure-bootstrap.prompt.md`
- `.wavefoundry/framework/seeds/176-evaluate-decision.prompt.md`
- `docs/prompts/evaluate-decision.prompt.md`
- `docs/architecture/contracts/mcp-tool-surface.md`

## Affected Architecture Docs

- `docs/architecture/contracts/mcp-tool-surface.md`
- `docs/architecture/decisions/README.md`

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | The caller must distinguish a proposal from a saved file. |
| AC-2 | required | Readers need an accurate link to the authoritative page. |
| AC-3 | required | A retry must preserve work after interruption. |
| AC-4 | required | A write operation must preserve existing controls and author obligations. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-22 | Planning probe only | In a disposable repository, `lifecycle_id.py --kind adr --slug checkout-api --create-in docs/architecture/decisions` saved a minimal page with zero index links. Retry exited 2 and preserved the bytes. Adding the link separately yielded one matching target. |
| 2026-12-22 | Exercised publication and retry in registered FastMCP handlers and with copied repository indexes. | The combined publication, registration and lifecycle ID run passed 134 tests. Six earlier test failures came from fault injection on stale imports. Targeting the actual writer and scanner modules restored detection. |
| 2026-12-22 | Tested guards by substituting weaker checks in memory. Each named test failed with its check removed. | Removing the expected bytes check failed `test_intervening_same_size_edit_survives_replacement_and_retry`. Ignoring status drift failed `test_conflicting_row_or_duplicate_link_blocks_replay`. Ignoring duplicate candidate IDs failed `test_recovery_refuses_duplicate_candidate_id_even_without_index_link`. Allowing TODO failed `test_refuse_unfinished_or_unsafe_decisions`. |
| 2026-12-22 | Checked the CLI-to-MCP handoff. | In a disposable checkout with copies of the live indexes and publication settings, the CLI created the ADR without a link. The registered handler repaired one link and the second retry made no changes. Bytes, inode and modification time stayed the same. The test fixture isolated search refresh and lint. |
| 2026-12-22 | Corrected integration tests and inventories after the first full run. | Verified 92 unchanged handler digests plus two additions. Rechecked 95 public names, 17 lock participants, the extension module registry, hook rendering and the warning for a failed search refresh. The line-ending check and CRLF round trip passed. |
| 2026-12-22 | Reopened AC-2 through AC-4 after review | The first pass missed alternate links, unfinished drafts, UTF-8 signatures on exclusions and upgrade checkpoints created after dispatch. |
| 2026-12-22 | Repaired publication guards and reran the focused tests | The new tests produced 15 failing subcases before repair. All 42 tests in test_artifact_tools and test_artifact_publication passed after repair. The new tests cover both registered handlers and check the saved files. |
| 2026-12-22 | Extended the repair after independent replay | A numbered placeholder could satisfy AC-2. A link could land inside a multiline comment and break AC-3. Tests reproduced both. The publisher now ignores list markers and the contract template instructions when checking content. It checks the inserted entry for visibility before writing. All 43 focused tests passed. |
| 2026-12-22 | Checked variants at the same publication boundaries | Registered calls exposed nested list numbering and trailing YAML comments on exclusions. The contract scan also missed redirected names. The guard now refuses ambiguous exclusions and counts redirected names without following them. All 143 publication, handler and lifecycle tests passed. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-22 | Use the requested named tool with a shared writer and default preview. | A retry can finish discovery without claiming a second identity. | CLI plus manual indexing reproduced the gap. A generic spec creator would mix separate lifecycles. |

## Risks

| Risk | Mitigation |
| --- | --- |
| A custom index resembles a supported one. | Reject ambiguous layouts and keep manual authoring available. Revisit the supported patterns if field reports show common valid refusals. |
| A link implies publication to a wider audience. | Preserve existing navigation and require the author to check audience and exclusions. |

## Session Handoff

See `docs/agents/session-handoff.md` for current session state.
