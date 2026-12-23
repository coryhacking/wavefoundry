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
3. Update the existing authoritative page in place. If the behavior has no contract, create a page in the project's established contract home (the default is `docs/architecture/contracts/`) and link it from the index. Respect any deferred migration. Cite the source entry point and the tests that verify each promise. Link to the maintained page wherever readers need it.
4. Check that the index link resolves and that the source and test references support the wording. Preserve the existing publication audience, navigation and exclusions. Label repository-only material and use a verified repository URL when the project provides one.

For a new boundary, prepare the complete Markdown page with one owner, status and verification date block. Cite the source, verification method and tests. From the repository root preview a name with `wf lifecycle-id --kind contract --slug checkout-api`. A preview reserves nothing. To publish, pipe the finished Markdown to `wf lifecycle-id --kind contract --slug checkout-api --create-in docs/architecture/contracts`. Use the established collection or a subfolder under it, including maintained `docs/specs` where applicable. Use the returned stem and append `.md` once. The filename is the permanent ID source. Keep a single index link such as `[26abc-contract · Checkout API](26abc-contract%20checkout-api.md)`. Preserve publication exclusions.

Before retrying, check the collection and index. Repair an interrupted index update without allocating again. Edit existing contracts in place, including project-numbered, legacy or externally maintained pages. Keep the ID, slug and links through revisions. Stop if two pages claim authority. Link related changes when useful and known. For cross-project references pair the issuing repository with the ID, for example `billing-service/26abc-contract`, and link the maintained page.

Report the contract path, the behavior it covers, its evidence and any verification gap.
