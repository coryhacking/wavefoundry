# Publish behavior contracts through MCP

Spec ID: `26rd1-enh publish-contracts-through-mcp`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-22
Wave: 26qzz publish-adrs-and-contracts-through-mcp

## Rationale

The lifecycle CLI saves the completed contract page. A separate manual edit makes it discoverable. An interrupted author can leave a valid page without a link and hit a duplicate refusal on retry.

## Product Intent

Under Horizon 3 in `VISION.md`, maintainers can hand off an evidence-backed promise that readers find from the established contract index, including nested collections. Measure success by following exactly one valid link after both normal creation and recovery (AC-2 and AC-3). The author still checks implementation, tests, publication audience and competing sources before saving a new promise.

## Requirements

1. Expose `wf_new_contract(slug, markdown, collection="docs/architecture/contracts", mode="dry_run")` as a write tool in the configured project, outside spec aliases and low-risk automatic approvals. Only `create` writes. Use the project allocator and `<prefix>-contract <slug>.md`. Return the final ID, relative path, index path, link and separate mutation flags. Leave previews unreserved.
2. Require a UTF-8 draft with title, owner, status, verification date, substantive behavior and evidence references. Restrict collection to existing folders under `docs/architecture/contracts` or `docs/specs` excluding change packages. Maintain one bullet before `## Adding a contract` in the single matching `index.md` from the collection to its allowed root. Preserve legacy pages, external links and publication exclusions. Refer custom layouts and semantic conflicts to the owner.
3. Validate draft structure, plain display fields and the index before writing. Use contained paths, reject redirects, malformed or ambiguous targets and conflicting slug or identity claims. Encode spaces as `%20`. Preserve unrelated bytes. Recheck under a single lifecycle lock, use exclusive page publication and atomic replacement of the unchanged index. Serialize cooperating writers and detect intervening edits before replacement.
4. If the index write fails, report partial success with the saved identity and a retry instruction. Reuse a unique same-kind, same-collection and same-slug page only when the draft rendered with that ID matches byte for byte. Repair only an absent link. Refuse divergence, duplicate links and conflicting entries. Make a completed retry a no-op.
5. Preserve the authoring workflow, existing review authority, upgrade guards and CLI fallback. Update tool discovery, action recording, relevant tests and installed and local instructions. State what the caller must still verify.

## Scope

Reuse the publication path from `26r96-enh publish-adrs-through-mcp`. Deliver collection resolution, evidence checks and index integration. Exclude migrations, automatic approval, semantic validation of the author's conclusions, edits to existing pages, arbitrary file writes and publication to TechDocs.

## Acceptance Criteria

- [x] AC-1: Calling the registered `wf_new_contract` with a finished draft defaults to a read-only preview with prospective ID, page path, index path and link. Two previews reserve nothing. Explicit create returns the actual identity and paths, page creation and index update flags.
- [x] AC-2: A supported default or nested collection under either root gets one linked page, with draft bytes intact. Refuse invalid drafts and unsafe or unsupported collection, missing or ambiguous index, legacy collision and conflicting authority with no writes.
- [x] AC-3: Concurrent creates preserve both unrelated entries and distinct IDs. An exact retry after a failed index update repairs only that link, a further retry changes nothing, and a changed draft or conflicting link fails without overwriting.
- [x] AC-4: The tools respect write permissions, containment and upgrade restrictions. Tests exercise registered handlers, negative controls, manifest compatibility, offline fallback and unchanged spec creation. The workflow and MCP contract explain creation, retry and revision.

## Tasks

- [x] Implement the contract publisher and register the guarded MCP operation.
- [x] Exercise preview, conflict, concurrency, interruption and retry on disposable targets.
- [x] Align instructions, tool contracts and compatibility fixtures, then validate the integrated result.

## Agent Execution Graph

| Workstream | Owner | Depends On | Notes |
| --- | --- | --- | --- |
| Publication | Framework engineer | Shared ADR publication | Own the contract validation and link path |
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
- `.wavefoundry/framework/install/lifecycle-prompts/author-behavior-contract.prompt.md`
- `docs/prompts/author-behavior-contract.prompt.md`
- `docs/architecture/contracts/mcp-tool-surface.md`

## Affected Architecture Docs

- `docs/architecture/contracts/mcp-tool-surface.md`
- `docs/architecture/contracts/index.md`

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
| 2026-12-22 | Planning probe only | In a disposable repository, `lifecycle_id.py --kind contract --slug checkout-api --create-in docs/architecture/contracts` saved a minimal page with zero index links. Retry exited 2 and preserved the bytes. Adding the link separately yielded one matching target. |
| 2026-12-22 | Replayed the predicted nested recovery with a parent index and checked registered concurrent creates. | `test_failed_index_write_repairs_only_the_link` and `test_concurrent_contract_creates` passed. The second writer received the lock refusal, then succeeded on retry. |
| 2026-12-22 | Tested guards by substitution in memory. Each named test failed with the indicated check disabled. | Legacy slug matching and index target recognition failed `test_legacy_slug_and_other_collection_ownership_conflict` and `test_legacy_link_claim_without_page_and_duplicate_link` respectively. Ignoring competing owners failed `test_missing_ambiguous_or_hidden_index`. Bypassing audience checks failed `test_techdocs_excluded_index_or_page_blocks_preview_and_creation`. Dropping evidence validation failed `test_decline_placeholder_evidence_and_ambiguous_identity`. |
| 2026-12-22 | Checked the CLI-to-MCP handoff. | In a disposable checkout with copies of the live indexes and publication settings, the CLI created the nested contract without a link. The registered handler repaired one link and the second retry made no changes. Bytes, inode and modification time stayed the same. The test fixture isolated search refresh and lint. |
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
