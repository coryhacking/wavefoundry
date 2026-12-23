# Author behavior contract

Owner: Engineering
Status: active
Last verified: {{generated_at}}

Shortcut: **Author behavior contract** or `/wf-contract`

Write or update a behavior contract using the implementation and its tests. Use seed 230 in `.wavefoundry/framework/seeds/230-author-spec.prompt.md` for the framework's guidance.

For an explicit inspection or drift check, follow **Inspect contract drift on request** in seed 230. Use the project's configured paths and include any selected legacy or unindexed contract. Return contradictions, coverage questions, verification gaps and a concise account of the examined scope in the response. Finish before the authoring steps below and leave project files and indexes untouched.

For ordinary authoring:

1. Trace the observable behavior from its entry point. Read the supporting tests and name the assertions that establish the promise. Identify missing verification explicitly. Route a proposed behavior to the project's planning prompt (Plan spec under the default vocabulary). Leave it out of the standing contract until the implementation and its tests establish it.
2. Read `docs/architecture/contracts/index.md` and any maintained legacy `docs/specs/` index or README. Follow their links, including links to authoritative pages outside the collection. If existing pages claim competing authority, report the conflict for the owner to resolve.
3. Edit existing contracts in place under the owner's authority, including project-numbered, legacy or externally maintained pages. Keep the ID, slug and links through revisions. Respect deferred migrations. Link related changes when useful and known. For cross-project references pair the issuing repository with the ID, for example `billing-service/26abc-contract`, and link the maintained page. A reference grants no write access to another repository.
4. Cite the source entry point and tests for each promise. Preserve the existing publication audience, navigation and exclusions. Label repository-only material and use a verified repository URL when the project provides one.

## Publish a new contract

Use an existing collection at or below `docs/architecture/contracts` (default) or `docs/specs`, excluding `docs/specs/changes/`. From the collection up to its root, look for exactly one `index.md` with a single `## Adding a contract` heading. For missing, custom or ambiguous indexes, ask the owner to identify the maintained destination and follow its manual process. Preserve publication exclusions and external links. Never bypass a refusal with the CLI.

For a new boundary, prepare the complete UTF-8 Markdown page. Start with a heading such as `# Checkout API`. Use a plain title without `[`, `]`, `<`, `>`, `|`, `*`, a backtick or a backslash. Put `Owner:`, `Status:` and `Last verified:` on separate plain lines, once each. Use a lowercase status such as `active` and the actual verification date (`YYYY-MM-DD`). State the observable promise under `## Behavior`. Under `## Evidence`, give `Source:` and `Tests:` references and explain how the tests verify the promise.

1. Preview with `wf_new_contract(slug, markdown, collection="docs/architecture/contracts", mode="dry_run")`. Use a kebab-case slug. Pass the same collection on preview and create, without a trailing slash. A preview reserves nothing. Check the destination, audience, implementation and tests.
2. With write authority, call `wf_new_contract(slug, markdown, collection=collection, mode="create")`. Use the returned `id` and `path`. The filename is the permanent ID source. Follow the single link added before `## Adding a contract` and verify the target.
3. After interruption or an error with `partial=true`, inspect the page and index. Retry create with the same collection, slug and byte-for-byte identical draft. An exact retry repairs only a missing link or changes nothing if complete. Stop on differences, conflicting claims or duplicate links.

If MCP is unavailable, preview from the repository root with `wf lifecycle-id --kind contract --slug checkout-api`. Pipe the finished Markdown to `wf lifecycle-id --kind contract --slug checkout-api --create-in docs/architecture/contracts`, substituting the chosen slug and collection. Use the returned stem and append `.md` once. Add the relative link manually, for example `[26abc-contract · Checkout API](26abc-contract%20checkout-api.md)`. After interruption, check for a saved page and repair a missing link without allocating again.

## Verify the result

Check that the index link resolves and that the source and test references support the wording.

Report the contract path, the behavior it covers, its evidence and any verification gap.
