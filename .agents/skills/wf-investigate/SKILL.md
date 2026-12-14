---
name: wf-investigate
description: PROACTIVELY use when the user asks how repository source code or project documentation works and answering needs an investigation — explaining behavior, pipelines, architecture, behavior contracts, framework scripts, indexing, chunking, retrieval, or MCP tools. A direct lookup, such as finding a definition or reading one value, needs no skill; call the code_* tools directly. Not for wave lifecycle commands (Plan spec, Implement wave, Close wave, etc.).
---

# Wavefoundry Investigator (skill — optional native surface)

Canonical rules for **all** hosts: `AGENTS.md` § **Codebase and documentation questions (auto-Investigate)** and `docs/agents/investigator.md`.

## Trigger

Use this skill for **code** and **documentation** Q&A. Skip when the user is running a wave lifecycle shortcut from `docs/prompts/index.md`.

## Instructions

1. Read `AGENTS.md` § **Codebase and documentation questions (auto-Investigate)**.
2. Read and follow `docs/agents/investigator.md` (classification, retrieval loop, Pass 3, citations).
3. Attach the `wavefoundry` MCP server via your host's project-local registration (see Step 2 of `docs/prompts/install-wavefoundry.prompt.md`; Codex loads it automatically from the committed `.codex/config.toml`).
4. Prefer **`code_ask`** and **`docs_search`** over ad-hoc search when MCP is available.
5. Complete Pass 3 validation before answering; never paraphrase only the `code_ask` `answer` field.

## Notes

- Operators do not need to say **Investigate**; this skill is the default path for questions about how code or docs work. Direct `code_*` lookups need no skill.
- Explicit shortcut **Investigate** remains in `docs/prompts/index.md`.
