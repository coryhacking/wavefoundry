---
name: wf-investigate
description: PROACTIVELY use when the user asks how repository source code or project documentation works and answering needs an investigation — explaining behavior, pipelines, architecture, behavior contracts, framework scripts, indexing, chunking, retrieval, or MCP tools. A direct lookup, such as finding a definition or reading one value, needs no skill; call the code_* tools directly. Not for wave lifecycle commands (Plan spec, Implement wave, Close wave, etc.). Use wf-explain for plan, spec or wave walkthroughs, even when checking evidence.
---

# Wavefoundry Investigator

The main session delegates every code or documentation question that needs investigation to the `investigator` subagent. If `investigator` is unavailable, the main session follows `docs/agents/investigator.md` directly. Keep direct lookups and wave lifecycle commands in the main session.

Give plan, spec or wave walkthroughs priority in the main session with `wf-explain`, including proposed work, delivered work and teach-back. “Explain this wave” stays a walkthrough even when checking evidence. “Explain how authentication works in this wave” goes to the `investigator` subagent.

The `investigator` subagent follows `docs/agents/investigator.md`. Only use these steps in the main session when the subagent is unavailable.

1. Follow `docs/agents/investigator.md` for classification, retrieval and citations.
2. Use the project’s Wavefoundry MCP registration in `.mcp.json`. Prefer `code_ask` and `docs_search` when available.
3. Complete Pass 3 validation before answering. Verify the sources behind the `code_ask` answer.
