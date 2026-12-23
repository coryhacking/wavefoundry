# Behavior contracts

Owner: Engineering
Status: active
Last verified: 2026-12-22

Behavior contracts describe what callers and operators can rely on across releases. A change spec describes the work for one delivery and its acceptance criteria. An architecture decision records why the project chose a design.

- [MCP tool surface (repository only)](https://github.com/coryhacking/wavefoundry/blob/main/docs/architecture/contracts/mcp-tool-surface.md) lists the tools, their inputs, and what callers should expect from each response.

## Adding a contract

For a new boundary, prepare the complete Markdown page with one owner, status and verification date block. Cite the source, verification method and tests. From the repository root preview a name with `wf lifecycle-id --kind contract --slug checkout-api`. A preview reserves nothing. To publish, pipe the finished Markdown to `wf lifecycle-id --kind contract --slug checkout-api --create-in docs/architecture/contracts`. Use the established collection or a subfolder under it, including maintained `docs/specs` where applicable. Use the returned stem and append `.md` once. The filename is the permanent ID source. Keep a single index link such as `[26abc-contract · Checkout API](26abc-contract%20checkout-api.md)`. Preserve publication exclusions.

Before retrying, check the collection and index. Repair an interrupted index update without allocating again. Edit existing contracts in place, including project-numbered, legacy or externally maintained pages. Keep the ID, slug and links through revisions. Stop if two pages claim authority. Link related changes when useful and known. For cross-project references pair the issuing repository with the ID, for example `billing-service/26abc-contract`, and link the maintained page.
