# MCP server implementation playbook across server_impl and its handler modules

Owner: Engineering
Status: active
Last verified: 2026-12-21

Memory ID: `26nkw-mem mcp-server-implementation-playbook-across-server-impl-and-it`
Kind: `fragile_file`
Confidence: 0.9
Created: 2026-12-21
Updated: 2026-12-21
Action delta: When a change touches an MCP server seam, start in the handler module that owns it rather than server_impl.py, then finish with focused tests and a live probe after wf_reload_mcp.
Validation rationale: run_garden, the memory write responses and the Context Efficiency projection functions are defined in their handler modules; _response and the tool registrations remain in server_impl.py.
Supersedes: `249gg-mem server-implementation-file-playbook`

## Summary

Before changing .wavefoundry/framework/scripts/wf_server/server_impl.py, name the seam and open the module that now owns it. The gardener output contract is in docs_handlers.py, memory writes are in memory_handlers.py, Context Efficiency projection is in context_efficiency_handlers.py, and lifecycle gates are in scripts/lifecycle_gate_support.py. server_impl.py keeps the response envelope and the tool registrations that call them. Verify the paired producer and consumer, check sibling lifecycle entries, forward every keyword when a function re-enters itself, and set response fields under data only on success. Break the claimed failure branch to prove the test can fail, then run focused tests and a live probe after wf_reload_mcp. These seams produced the repaired defects in the source records, and the server reloads in place, so hermetic tests alone missed them.

## Evidence

- `1t1wx-mem fragile-server-impl-py-context-efficiency-instrumentation`
- `1tboh-mem`
- `1tf7m-mem`
- `1tlaa-mem`
- `1tuyw-mem`
- `.wavefoundry/framework/scripts/wf_server/docs_handlers.py`
- `.wavefoundry/framework/scripts/wf_server/memory_handlers.py`

## Targets

- `.wavefoundry/framework/scripts/wf_server/server_impl.py`
- `.wavefoundry/framework/scripts/wf_server/docs_handlers.py`
- `.wavefoundry/framework/scripts/wf_server/memory_handlers.py`
- `.wavefoundry/framework/scripts/docs_gardener.py`
