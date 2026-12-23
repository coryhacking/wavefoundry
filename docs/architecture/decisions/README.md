# Architecture Decision Records

Owner: Engineering
Status: active
Last verified: 2026-12-22

Architecture Decision Records (ADRs) capture significant design decisions made for Wavefoundry.

## Naming Convention

After the operator interview and feasibility check, choose a kebab-case slug. Keep the ID and path on revision and update the row in place. For a new ADR, complete a separate UTF-8 draft from [the template](template.md). Retain `<id>` in `# <id>-adr — Title`. Use a plain title without `[`, `]`, `<`, `>`, `|`, `*`, a backtick or a backslash. Replace `Title`, choose one status (`proposed`, `accepted`, `deprecated` or `superseded`) and verify the date. Complete every section and remove the note and unused fields.

1. Preview with `wf_new_adr(slug, markdown, mode="dry_run")`. The default reserves nothing. Check the proposed path, audience and status against the operator's decision. Check for one `## Index` table in the README with the header `| ADR | Title | Status |`.
2. With write authority, call `wf_new_adr(slug, markdown, mode="create")`. Use the returned `id` and `path`, which may differ from the preview. Follow the single README link and check the heading, title and status. Maintain the architecture hub link separately.
3. If the call stops or returns an error with `partial=true`, inspect the page and index. Retry create with the same slug and byte-for-byte identical draft, including `<id>`. An exact retry adds only a missing row or changes nothing if complete. Stop on differences or duplicate links. For missing, unsupported or ambiguous indexes, have the owner resolve the layout before manual indexing. Never bypass a refusal with the CLI.

If MCP is unavailable, `wf lifecycle-id --kind adr --slug <slug>` previews a stem. From the repository root, pipe the finished Markdown to `wf lifecycle-id --kind adr --slug <slug> --create-in docs/architecture/decisions`. Use the final stem printed on success to locate `docs/architecture/decisions/<prefix>-adr <slug>.md`. Add the README index row yourself using `%20` for the space. After interruption, check the page and index first. Repair a missing link without creating another page.

## When to Create an ADR

Create an ADR when a decision:
- Affects module boundaries, integration contracts, or data flow
- Chooses between meaningfully different approaches with tradeoffs
- Introduces a constraint that future implementers must respect
- Changes how the framework interacts with target repositories

## Template

Check the saved row below. Link the decision from `docs/ARCHITECTURE.md` using `%20` for the space.

## Index

| ADR | Title | Status |
|-----|-------|--------|
| [12dzj-adr](12dzj-adr%20embedding-model-and-format.md) | Embedding Model: BAAI/bge-base-en-v1.5 via fastembed ONNX INT8 | accepted |
| [12tm5-adr](12tm5-adr%20semver-versioning-contract.md) | Semver Versioning Contract | accepted |
| [12tm5-adr](12tm5-adr%20python-tool-environment.md) | Python Tool Environment | accepted |
| [1p4xx-adr](1p4xx-adr%20fold-framework-index-into-project-docs.md) | Fold the framework index into the project docs index | accepted |
| [1p50s-adr](1p50s-adr%20docs-code-embedding-model-split.md) | Docs/code embedding-model split (arctic-embed-xs for docs) | accepted |
| [1p5be-adr](1p5be-adr%20retire-canonical-names-rename-manifest.md) | Retire the canonical-names rename manifest (removal pulled forward to 1.6) | accepted |
| [1p6q5-adr](1p6q5-adr%20dashboard-navigation-shell.md) | Dashboard navigation shell (collapsible sidebar + section registry) | accepted |
| [1p8t4-adr](1p8t4-adr%20stage-gate-canonical-structure.md) | Keep the stage gate canonically structured; add an anti-drift guard; decline consolidation and anchors | accepted |
| [1p92d-adr](1p92d-adr%20embedding-precision-policy.md) | FP16 end-to-end on GPU machines, INT8 end-to-end on CPU-bound machines (embed + rerank); queries on CPU; precision folded into model_versions | accepted |
| [1p9qj-adr](1p9qj-adr%20lifecycle-id-v2-daily-entropy-scheme.md) | Lifecycle-ID scheme v2: daily time index + 12-bit deterministic entropy, provisioning-time epoch/offset, graceful 6-char overflow | accepted |
| [1tsbu-adr](1tsbu-adr%20review-policy-and-upgrade-protocol.md) | Review-policy authority and upgrade protocol 2 | accepted |
| [1v22e-adr](1v22e-adr%20int8-encoding-is-batch-composition-sensitive.md) | INT8 activation scales are per-tensor across the batch, so the INT8 path encodes one row per call; batch shape is part of the vector contract, not an implementation detail | accepted |
| [1xjmn-adr](1xjmn-adr%20unified-sqlite-vector-storage.md) | Unified SQLite storage for docs and code retrieval | accepted |
| [1xny4-adr](1xny4-adr%20sqlite-graph-evaluation.md) | Separate graph storage consolidation from query-cache replacement | accepted |
| [1yb8v-adr](1yb8v-adr%20record-layout-config-over-resolver-protocol.md) | Record roots are fork-editable constants in `record_paths.py`, neither runtime configuration nor a discovered resolver | accepted |
| [1yb53-adr](1yb53-adr%20config-declared-phase-gates.md) | Typed configuration for required prepare/close sensors | accepted |
| [1ye5y-adr](1ye5y-adr%20flat-sibling-tool-registry.md) | The MCP tool registry and wrapper-chain applier live in a flat, stateless sibling module | superseded by 1yx4m (placement) |
| [1yx4m-adr](1yx4m-adr%20wf-server-package.md) | The MCP server implementation lives in the `wf_server` package; `server_impl` and `dashboard_handlers` keep flat `sys.modules` aliases, the other ten are reached as `wf_server.<name>` (amended by wave `1yxyw`) | accepted |
| [1z9df-adr](1z9df-adr%20psutil-process-info.md) | Process information in tool-environment code comes from `psutil` (required, capped) through one module, with no fallback; pre-dependency and old-runner code keeps its own standard-library queries | accepted |
| [1zcxi-adr](1zcxi-adr%20startup-dependency-install.md) | MCP startup installs missing or version-incompatible declared dependencies (uv only, shared lock, background when deferrable, no opt-out); the upgrade installs them as its own step and reports setup readiness; everything else stays report-only | accepted |
| [1yja8-adr](1yja8-adr%20persisted-storage-continuity.md) | Persisted path and available-inode continuity, with pure recovery reads | accepted |
| [20355-adr](20355-adr%20council-chair-actor-rename.md) | The council moderator actor and role are `council-chair`; the earlier `wave-council` is accepted on read forever and aliased on write, and recorded history is never rewritten | accepted |
| [240go-adr](240go-adr%20small-change-review-lane.md) | Plan an operator-selected small-change review lane | accepted |
| [26hz0-adr](26hz0-adr%20windows-work-cleanup.md) | Remove Windows wave work by handle | accepted |

- [Index Build Source Races](1yj14-adr%20index-build-source-races.md) — automatic-writer exclusion, bounded coherent retry and verified precommit recovery.
