# Behavior contracts

Owner: Engineering
Status: active
Last verified: 2026-12-22

Behavior contracts describe what callers and operators can rely on across releases. A change spec describes the work for one delivery and its acceptance criteria. An architecture decision records why the project chose a design.

- [MCP tool surface (repository only)](https://github.com/coryhacking/wavefoundry/blob/main/docs/architecture/contracts/mcp-tool-surface.md) lists the tools, their inputs, and what callers should expect from each response.

## Adding a contract

Follow the maintained index and its links first. Stop if two pages claim authority. Edit existing contracts in place, including project-numbered, legacy or externally maintained pages, within your existing write authority. Keep the ID, slug and links through revisions. Link related changes when useful and known. For cross-project references pair the issuing repository with the ID, for example `billing-service/26abc-contract`, and link the maintained page. A reference grants no write access to another repository.

Use an existing collection at or below `docs/architecture/contracts` (default) or `docs/specs`, excluding `docs/specs/changes/`. From the collection up to its root, look for exactly one `index.md` with a single `## Adding a contract` heading. For missing, custom or ambiguous indexes, ask the owner to identify the maintained destination and follow its manual process. Preserve publication exclusions and external links. Never bypass a refusal with the CLI.

For a new boundary, prepare the complete UTF-8 Markdown page. Start with a heading such as `# Checkout API`. Use a plain title without `[`, `]`, `<`, `>`, `|`, `*`, a backtick or a backslash. Put `Owner:`, `Status:` and `Last verified:` on separate plain lines, once each. Use a lowercase status such as `active` and the actual verification date (`YYYY-MM-DD`). State the observable promise under `## Behavior`. Under `## Evidence`, give `Source:` and `Tests:` references and explain how the tests verify the promise.

1. Preview with `wf_new_contract(slug, markdown, collection="docs/architecture/contracts", mode="dry_run")`. Use a kebab-case slug. Pass the same collection on preview and create, without a trailing slash. A preview reserves nothing. Check the destination, audience, implementation and tests.
2. With write authority, call `wf_new_contract(slug, markdown, collection=collection, mode="create")`. Use the returned `id` and `path`. The filename is the permanent ID source. Follow the single link added before `## Adding a contract` and verify the target.
3. After interruption or an error with `partial=true`, inspect the page and index. Retry create with the same collection, slug and byte-for-byte identical draft. An exact retry repairs only a missing link or changes nothing if complete. Stop on differences, conflicting claims or duplicate links.

If MCP is unavailable, preview from the repository root with `wf lifecycle-id --kind contract --slug checkout-api`. Pipe the finished Markdown to `wf lifecycle-id --kind contract --slug checkout-api --create-in docs/architecture/contracts`, substituting the chosen slug and collection. Use the returned stem and append `.md` once. Add the relative link manually, for example `[26abc-contract · Checkout API](26abc-contract%20checkout-api.md)`. After interruption, check for a saved page and repair a missing link without allocating again.
