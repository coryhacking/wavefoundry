# Subprocess stdout is a contract when something parses it

Owner: Engineering
Status: active
Last verified: 2026-12-21

Memory ID: `26nyd-mem subprocess-stdout-is-a-contract-when-something-parses-it`
Kind: `failed_attempt`
Confidence: 0.85
Created: 2026-12-21
Updated: 2026-12-21
Action delta: When a change alters a script's printed output, search for code that parses it, keep or add an exact-prefix machine line, and test the parser against the real script's full output.
Validation rationale: run_garden() now lives in wf_server/docs_handlers.py, not server_impl.py; both sides carry the contract comment, and the gardener test drives the real parser.
Supersedes: `1tax0-mem stdout-is-a-contract-when-something-parses-it`

## Summary

Before changing what a framework script prints, find every reader that parses its output. Wave 1tbvp changed the docs gardener's stdout summary and silently broke run_garden(), which detected updates by searching for 'wrote': wf_garden_docs reported files_updated 0 and stopped triggering the docs-index refresh. The suite missed it because its fixture was a hand-written 'Wrote docs/foo.md' line, not real gardener output. The contract is now the exact-prefix line `docs-gardener: updated <path>`, printed by docs_gardener.py and parsed by run_garden() in wf_server/docs_handlers.py. The parser reads the complete stdout, never the bounded display text, because parsing the shortened text under-counted large runs.

## Evidence

- `run-garden-stdout-contract-break`
- `ev-run-garden-stdout-contract-break-3`
- `1tbvp`
- `test_docs_gardener.test_updated_lines_and_run_garden_list_exactly_the_written_documents`

## Targets

- `.wavefoundry/framework/scripts/docs_gardener.py`
- `.wavefoundry/framework/scripts/wf_server/docs_handlers.py`
