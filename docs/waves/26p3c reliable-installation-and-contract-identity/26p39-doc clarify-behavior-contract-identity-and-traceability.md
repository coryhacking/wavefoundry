# Give new behavior contracts permanent lifecycle IDs

Spec ID: `26p39-doc clarify-behavior-contract-identity-and-traceability`
Spec Status: `implemented`
Owner: Engineering
Status: implemented
Last verified: 2026-12-22
Wave: 26p3c reliable-installation-and-contract-identity

## Rationale

A project needs to refer to the same promise across many deliveries. Give a new contract a permanent ID and keep its descriptive name. For example, the first author of the checkout API contract might create `26abc-contract checkout-api.md`. A later change to the API updates that page in place. The ID identifies the contract. Linked specs, waves and ADRs explain individual changes.

Existing projects already rely on stable links and publication rules. A contract such as `mcp-tool-surface.md` keeps that name, including when this wave updates its contents.

### Evidence and limits

- At `7968ce8c` the CLI rejected `--kind contract`. The Python formatter already produces the desired filename stem. In a fixed-time temporary project, previewing `checkout-api` returned `0fiw0-contract checkout-api` even after saving that exact contract. Putting the same prefix on a decision record advanced the next preview to `0fiw1`. Adding only a CLI choice would leave a collision risk.
- The [contract index](../../architecture/contracts/index.md) and [authoring prompt](../../prompts/author-behavior-contract.prompt.md) already establish where to find and update a page. Seed 230 illustrates unprefixed filenames and shows two metadata blocks with conflicting statuses.
- In a temporary migration fixture, prefixing an existing filename broke its previous destination and its exact TechDocs exclusion. Adding a history link preserved both. No site was published.

## Product Intent

An author following the installed guidance can create a contract, refer to it by ID and find the same page after two later revisions. Readers of pre-upgrade contracts can still follow their original links. IDs are scoped to their issuing repository. For human-readable cross-project references, pair the repository with the ID, for example `billing-service/26abc-contract`. Link to the actual maintained page. This notation does not create cross-project lookup.

## Requirements

1. **Find the existing authority first.** Follow the maintained index, any legacy collection and project-owned links before allocating. Update an existing boundary in place, including a legacy, externally maintained or project-numbered page. Keep its path and ID. When two pages claim the same boundary, report the conflict before writing. Preserve existing index and template filenames.
2. **Assign a permanent ID on first creation.** For each new behavior contract, write `<prefix>-contract <descriptive-slug>.md` in the established collection. Use the repository lifecycle policy and a validated kebab-case slug. Keep the prefix and filename through revisions. Display the ID in the index with a working, space-encoded link. The filename supplies the ID. Avoid duplicating it in editable metadata.
3. **Use the shared allocator.** Support `wf lifecycle-id --kind contract --slug checkout-api` as the proposed public allocation command. Return the bare stem on stdout and give accurate guidance for contract creation. Keep the artifact distinct from delivery kinds, wave admission, ADRs and specs. Do not create a placeholder spec. Check distribution vocabulary collisions before reserving the token. Preserve historical records and report an actionable conflict if an existing profile already uses it.
4. **Protect uniqueness.** Include valid contract prefixes in the shared on-disk scan across the canonical and maintained legacy collections, including subfolders. Exclude historical change packages and unrelated Markdown. Follow existing containment and unreadable-source rules. Recheck the destination and prefix before publishing a new page. Never overwrite a concurrent creation. On retry, recheck the maintained page and repair an interrupted index update without minting a replacement ID.
5. **Preserve verification and visibility.** Show one metadata block with owner, status and verification date. Cite the verification method, source and tests. Keep optional **Related changes** links for material revisions with accessible records. Omit unknown history. Preserve project edits, link resolution, constants checks, review coverage and publication exclusions in mixed collections.

## Scope

This revision includes allocator, CLI, compatibility checks, authoring guidance and regression tests. Keep the original planning ID for continuity and review the code changes under ordinary wave policy. Apply the new naming rule during creation. Do not retroactively reject existing unprefixed pages, rename the existing inventory, add a global ID registry, or change ADR naming in this spec. The ADR command belongs to 26p3e. For path-sensitive tooling, resolve the authoritative MCP contract consistently under either naming convention and refuse ambiguous matches. Seed retrieval belongs to 26p3b and Investigator installation to 26p3a.

## Acceptance Criteria

- [x] AC-1: Follow the installed authoring instructions in a fresh project. Create a checkout contract with a real allocated ID and descriptive filename. Follow its index link and locate one metadata block and the verifying test. Revise the promise twice through the same instructions. The ID, path and single index entry persist with no additional allocation. This demonstrates continuity.
- [x] AC-2: Upgrade a mixed project with unprefixed, project-numbered, nested, legacy and externally maintained pages. Edit an existing page without renaming it. Add a new boundary and verify only the new page receives a new ID. Competing authorities stop authoring. No history section is mandatory.
- [x] AC-3: Verify space-encoded links, navigation, project statistics, constants validation, review selection and TechDocs exclusions for old and new names. For each naming convention, deliberately break the documented `configured_gates` outcome and the review-policy region. Both errors remain detectable. A render repairs only its owned region and preserves surrounding prose. A repository-only page remains private. Links to related changes resolve after wave admission.
- [x] AC-4: Compare source templates, fresh and refreshed prompts and the local index. Repeat refresh preserves local additions. An interrupted creation followed by retry produces a single page and index entry.
- [x] AC-5: Exercise the public command and shared allocator under both supported ID schemes. A persisted contract blocks reuse by another contract and by a delivery record in a fresh process. Exercise a forced collision with a decision or wave, malformed slugs, unreadable roots, preview without consumption and competing writers. Verify no file is overwritten.
- [x] AC-6: Exercise stock and customized vocabulary profiles. Verify a normal contract allocation creates no plan, wave or ADR and does not make the artifact admissible as a delivery spec. A conflicting token produces an explicit diagnostic and leaves existing records intact.

## Tasks

- [x] Capture the collision and upgrade fixtures. Check the public command, lifecycle prefix scan, vocabulary profiles and consumers of exact contract paths.
- [x] Extend allocation, collision checks and CLI guidance. Preserve distinct artifact types, safe retries and protection against conflicting writes.
- [x] Update seed 230, the installed authoring prompt and contract index template. Reconcile self-hosted guidance and tracked provenance. Show new and existing page examples.
- [x] Verify mixed collections, protected paths and project-specific vocabulary. Exercise the installed authoring flow, refresh and retry. Run focused tests, docs lint and the framework suite.

## Agent Execution Graph

| Workstream | Owner | Depends On | Notes |
| --- | --- | --- | --- |
| Fixtures | QA | None | Define the first-use and mixed-project cases. |
| Allocation | Framework engineer | Fixtures | Own artifact identity, CLI and safe allocation. |
| Guidance | Technical writer | Allocation | Use the verified public command in authoring guidance. |
| Consumers | Framework engineer | Allocation | Preserve path-dependent checks across both naming conventions. |
| Verification | Independent reviewers | Guidance, Consumers | Check upgrades, repeated authoring and visibility. |

## Serialization Points

The same framework engineer owns allocation for 26p39 and 26p3e, plus vocabulary and contract lookup. Coordinate changes to the shared vocabulary and renderer with 26p3a through one writer. The technical writer owns the authoring source, template and local guidance. The MCP owner from 26p3a and 26p3b updates the existing MCP contract at its original path. QA owns fixtures. Reviewers verify results read-only. Protect user-authored prose, legacy paths, published audiences and unrelated lifecycle kinds.

**Review targets (repo-relative paths):**

- `.wavefoundry/framework/scripts/lifecycle_id.py`, `.wavefoundry/framework/scripts/vocabulary_profile.py`
- `.wavefoundry/framework/scripts/review_policy.py`, `.wavefoundry/framework/scripts/render_agent_surfaces.py`
- `.wavefoundry/framework/scripts/wave_lint_lib/docs_constants_validators.py`, `.wavefoundry/framework/scripts/wave_lint_lib/core_validators.py`
- `.wavefoundry/framework/seeds/230-author-spec.prompt.md`
- `.wavefoundry/framework/install/behavior-contracts-index.template.md`
- `.wavefoundry/framework/install/lifecycle-prompts/author-behavior-contract.prompt.md`
- `docs/prompts/author-behavior-contract.prompt.md`, `docs/architecture/contracts/index.md`
- `.wavefoundry/framework/scripts/tests/test_lifecycle_id.py`, `.wavefoundry/framework/scripts/tests/test_vocabulary_profile.py`
- `.wavefoundry/framework/scripts/tests/test_contract_migration.py`, `.wavefoundry/framework/scripts/tests/test_render_agent_surfaces.py`
- `.wavefoundry/framework/scripts/tests/test_docs_constants_lint.py`, `.wavefoundry/framework/scripts/tests/test_review_policy.py`, `.wavefoundry/framework/scripts/tests/test_project_stats.py`

## Affected Architecture Docs

Explain initial ID assignment and in-place maintenance in [the contract index](../../architecture/contracts/index.md). Keep the existing MCP contract path and ADR numbering unchanged.

## AC Priority

| AC | Priority | Rationale |
| --- | --- | --- |
| AC-1 | required | Demonstrate durable identity on first use. |
| AC-2 | required | Preserve existing authorities. |
| AC-3 | required | Protect validation and publication boundaries. |
| AC-4 | required | Make refresh and retry safe. |
| AC-5 | required | Prevent collisions and accidental overwrites. |
| AC-6 | required | Keep contracts distinct from delivery records. |

## Progress Log

| Date | Update | Evidence |
| --- | --- | --- |
| 2026-12-22 | Reviewed path compatibility, publication behavior and lifecycle allocation. | Temporary migration and fixed-time allocation probes above. |
| 2026-12-22 | Revised the planned change after the operator selected IDs for new contracts. | The scope now includes code, tests and the installed authoring workflow. |
| 2026-12-22 | Readback: AC-1–6. Give new contracts permanent descriptive IDs in lifecycle_id.py and authoring guidance. Preserve current names. Check mixed targets and collisions across artifact kinds, including concurrent writers. | Reviewed plan in 26p3c. |
| 2026-12-22 | InstalledArtifactTests followed the authoring prompt, created the contract and checked two revisions, one index entry, collisions and retries. Atomic publication requires hard-link support. Use the returned stem for the index. | Focused checks in 26p3c. |
| 2026-12-22 | The candidate ZIP rehearsal preserved mixed pages and a custom prompt through two renders. One new contract increased the project count by one, its encoded link resolved and the TechDocs exclusion matched. Mixed declaration controls retained all three review lanes. | Focused checks in 26p3c. |
| 2026-12-22 | Default suite passed with 14,481 tests run and 44 skips across 281 files. Targeted layout fixtures exercised mixed project pages, review selection and publication exclusions. | Focused checks in 26p3c. |

## Decision Log

| Date | Decision | Reason | Alternatives |
| --- | --- | --- | --- |
| 2026-12-22 | Give new contracts a permanent lifecycle prefix and descriptive slug. Preserve existing filenames. | The operator chose this approach to support durable references without breaking existing links. | Slug-only naming lacks a separate identifier. Renaming existing pages risks broken links and publication rules. |
| 2026-12-22 | Reuse the lifecycle allocator with a distinct contract kind. | Planner default. The shared scan can check other record types and the existing formatter already supports the intended stem. | Revisit the command if a supported project vocabulary cannot distinguish the artifact safely. |

## Risks

| Risk | Mitigation |
| --- | --- |
| Parallel authors choose the same prefix. | Serialize creation through publication and retry after checking the authoritative page and on-disk prefixes. CLI output alone cannot reserve a slot across processes. |
| A path-sensitive check silently stops running. | Exercise both naming conventions with deliberate errors as well as valid pages. |
| A historical link becomes stale or exposes private information. | Verify link targets and audience. Keep direct source and test evidence for the current promise. |

## Session Handoff

Planned for the installation and contract identity wave. No production contract has been renamed or allocated an ID by this plan.
