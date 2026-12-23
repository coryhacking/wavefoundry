# <id>-adr — Title

Owner: Engineering
Status: proposed
Last verified: 2026-12-22
Superseded by: [<id>-adr] (when applicable)

<!-- Remove this author note from the completed record.
After the operator interview and feasibility check, choose a kebab-case slug. Keep the ID and path on revision and update the row in place. For a new ADR, complete a separate UTF-8 draft from `template.md`. Retain `<id>` in `# <id>-adr — Title`. Use a plain title without `[`, `]`, `<`, `>`, `|`, `*`, a backtick or a backslash. Replace `Title`, choose one status (`proposed`, `accepted`, `deprecated` or `superseded`) and verify the date. Complete every section and remove the note and unused fields.

1. Preview with `wf_new_adr(slug, markdown, mode="dry_run")`. The default reserves nothing. Check the proposed path, audience and status against the operator's decision. Check for one `## Index` table in the README with the header `| ADR | Title | Status |`.
2. With write authority, call `wf_new_adr(slug, markdown, mode="create")`. Use the returned `id` and `path`, which may differ from the preview. Follow the single README link and check the heading, title and status. Maintain the architecture hub link separately.
3. If the call stops or returns an error with `partial=true`, inspect the page and index. Retry create with the same slug and byte-for-byte identical draft, including `<id>`. An exact retry adds only a missing row or changes nothing if complete. Stop on differences or duplicate links. For missing, unsupported or ambiguous indexes, have the owner resolve the layout before manual indexing. Never bypass a refusal with the CLI.

If MCP is unavailable, `wf lifecycle-id --kind adr --slug <slug>` previews a stem. From the repository root, pipe the finished Markdown to `wf lifecycle-id --kind adr --slug <slug> --create-in docs/architecture/decisions`. Use the final stem printed on success to locate `docs/architecture/decisions/<prefix>-adr <slug>.md`. Add the README index row yourself using `%20` for the space. After interruption, check the page and index first. Repair a missing link without creating another page.
-->

## Context

What is the background and the problem being solved? What forces are at play?

## Decision

What was decided? State it as a declarative sentence.

## Consequences

**Positive:**
- …

**Negative / tradeoffs:**
- …

**Constraints imposed:**
- …

## Alternatives Considered

| Alternative | Reason rejected |
|-------------|----------------|
| | |

## References

- [Related seed, doc, or behavior contract file]
