#!/usr/bin/env python3
"""Canonical MCP tool roster with permission tiers (wave 1u2b0 / 1u2az).

Single stdlib-only source of truth for the wavefoundry MCP tool surface as a
*permission* concern: every first-party tool name plus a dedicated permission
tier. Consumed by:

* ``render_platform_surfaces.render_claude_permissions``, which derives the
  provenance-tracked ``permissions.allow`` allowlist rendered into the
  committed ``.claude/settings.json`` on the upgrade/install path only.
* ``server_impl.register_mcp_surface``, a fail-safe registration parity check
  (warns on stderr when the registered surface and this roster drift; the
  hard gate is the AST parity test in
  ``tests/test_render_platform_surfaces.py``).

Why a dedicated tier attribute instead of the MCP ``readOnlyHint``: the
retrieval tools are deliberately registered ``_OBSERVATIONAL_TOOL`` with
``readOnlyHint: False`` because they write telemetry (context-efficiency
ledgers). The permission tier is a *risk* classification for host allow
rules, not an MCP semantics claim, so it lives here as its own datum.

Tier semantics:

* ``read``: retrieval, listing, status, search, and report-only diagnostics.
  Rendered into the distributed default allowlist.
* ``write``: mutating lifecycle, memory, index, dashboard, and upgrade
  operations. During install or upgrade, ``wavefoundryAllowLowRiskWriteTools``
  opts into the named low-risk subset. ``wavefoundryAllowWriteTools`` opts into
  every write tool. Both settings are operator-owned and default to off.

Runner-registered reload-survivor tools (registered by ``server.py``, not
``server_impl.register_mcp_surface``) ARE roster members: they are part of
the published agent-facing tool surface and need allow rules like any other
tool. They are additionally listed in ``RUNNER_TOOLS`` so the
``register_mcp_surface`` parity check can exclude them from the
implementation-side comparison.

Declared extension tools (wave 1yv9l, ``mcp_tool_extensions``) join the
rule-producing functions through ``all_tool_tiers``; ``TOOL_TIERS`` stays
core-only. An invalid extension declaration raises before any rule is
produced, so the renderer and upgrade reconciliation fail closed with it.

This module must stay stdlib-only and import-light: the renderer runs in
hosts without the MCP runtime installed.
"""
from __future__ import annotations

import mcp_tool_extensions


def _permission_source_digest():
    """Bind permission data to its loaded source; unknown identities fail closed."""
    import hashlib
    import os
    try:
        fd = os.open(__file__, os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_NOFOLLOW", 0))
        with os.fdopen(fd, "rb") as source:
            data = source.read(262145)
        return hashlib.sha256(data).hexdigest() if len(data) <= 262144 else None
    except OSError:
        return None


PERMISSION_SOURCE_DIGEST = _permission_source_digest()

TIER_READ = "read"
TIER_WRITE = "write"

# Fully-qualified Claude Code MCP rule prefix for first-party wavefoundry tools.
MCP_RULE_PREFIX = "mcp__wavefoundry__"

# Tools registered by the server.py runner (reload survivors) rather than by
# server_impl.register_mcp_surface. Roster members; excluded from the
# implementation-side registration parity comparison.
RUNNER_TOOLS: frozenset[str] = frozenset({"wf_reload_mcp"})

# name -> tier. Keep alphabetical within each group for reviewability; the
# derivation helpers sort, so ordering here is cosmetic.
TOOL_TIERS: dict[str, str] = {
    # ── Retrieval / navigation (observational; telemetry writes do not make
    #    a tool mutating for permission purposes) ──────────────────────────
    "code_ask": TIER_READ,
    "code_callgraph": TIER_READ,
    "code_callhierarchy": TIER_READ,
    "code_commit_provenance": TIER_READ,
    "code_constants": TIER_READ,
    "code_definition": TIER_READ,
    "code_dependencies": TIER_READ,
    "code_graph_community": TIER_READ,
    "code_graph_path": TIER_READ,
    "code_hover": TIER_READ,
    "code_impact": TIER_READ,
    "code_keyword": TIER_READ,
    "code_lexical": TIER_READ,
    "code_list_files": TIER_READ,
    "code_outline": TIER_READ,
    "code_pattern": TIER_READ,
    "code_read": TIER_READ,
    "code_references": TIER_READ,
    "code_risk_score": TIER_READ,
    "code_search": TIER_READ,
    "docs_search": TIER_READ,
    "seed_get": TIER_READ,
    # ── Listing / status / report-only inspection ────────────────────────
    "index_build_status": TIER_READ,
    "index_health": TIER_READ,
    "memory_brief": TIER_READ,
    "memory_search": TIER_READ,
    "wf_stats": TIER_READ,
    "wf_audit": TIER_READ,
    "wf_audit_install": TIER_READ,
    "wf_current_wave": TIER_READ,
    "wf_gate_status": TIER_READ,
    "wf_get_change": TIER_READ,
    "wf_get_handoff": TIER_READ,
    "wf_get_prompt": TIER_READ,
    "wf_gpu_doctor": TIER_READ,
    "wf_graph_report": TIER_READ,
    "wf_help": TIER_READ,
    "wf_list_plans": TIER_READ,
    "wf_list_waves": TIER_READ,
    "wf_map": TIER_READ,
    "wf_server_info": TIER_READ,
    "wf_upgrade_status": TIER_READ,
    "wf_validate_docs": TIER_READ,
    # ── Mutating lifecycle / gates / evidence ────────────────────────────
    "wf_add_change": TIER_WRITE,
    "wf_close_change": TIER_WRITE,
    "wf_cleanup_work": TIER_WRITE,
    "wf_close_gate": TIER_WRITE,
    "wf_close_wave": TIER_WRITE,
    "wf_create_wave": TIER_WRITE,
    "wf_implement_wave": TIER_WRITE,
    "wf_open_gate": TIER_WRITE,
    "wf_pause_wave": TIER_WRITE,
    "wf_prepare_wave": TIER_WRITE,
    "wf_remove_change": TIER_WRITE,
    "wf_reopen_wave": TIER_WRITE,
    "wf_review_event": TIER_WRITE,
    "wf_mark_ac": TIER_WRITE,
    "wf_mark_task": TIER_WRITE,
    "wf_review_wave": TIER_WRITE,
    "wf_set_handoff": TIER_WRITE,
    # ── Spec creation ──────────────────────────────────────────────
    "wf_new_bug": TIER_WRITE,
    "wf_new_change": TIER_WRITE,
    "wf_new_documentation": TIER_WRITE,
    "wf_new_enhancement": TIER_WRITE,
    "wf_new_feature": TIER_WRITE,
    "wf_new_maintenance": TIER_WRITE,
    "wf_new_operations": TIER_WRITE,
    "wf_new_refactor": TIER_WRITE,
    "wf_new_task": TIER_WRITE,
    "wf_new_tech_debt": TIER_WRITE,
    # ── Architecture publication ────────────────────────────────────────
    "wf_new_adr": TIER_WRITE,
    "wf_new_contract": TIER_WRITE,
    # ── Memory writes ────────────────────────────────────────────────────
    "memory_add": TIER_WRITE,
    "memory_backfill": TIER_WRITE,
    "memory_consolidate": TIER_WRITE,
    "memory_propose": TIER_WRITE,
    "memory_purge": TIER_WRITE,
    "memory_reconcile": TIER_WRITE,
    "memory_validate": TIER_WRITE,
    # ── Index / surfaces / docs mutation ─────────────────────────────────
    "index_build": TIER_WRITE,
    "index_optimize": TIER_WRITE,
    "wf_garden_docs": TIER_WRITE,
    "wf_sync_surfaces": TIER_WRITE,
    "wf_techdocs_baseline": TIER_WRITE,
    "wf_techdocs_audit": TIER_READ,
    # ── Evals / sensors / scans (not proven report-only: they persist
    #    findings or eval artifacts) ──────────────────────────────────────
    "wf_context_efficiency_eval": TIER_WRITE,
    "wf_memory_eval": TIER_WRITE,
    "wf_run_sensors": TIER_WRITE,
    "wf_scan_secrets": TIER_WRITE,
    # ── Dashboard / process / upgrade ────────────────────────────────────
    "wf_open_dashboard": TIER_WRITE,
    "wf_restart_dashboard": TIER_WRITE,
    "wf_start_dashboard": TIER_WRITE,
    "wf_stop_dashboard": TIER_WRITE,
    "wf_upgrade": TIER_WRITE,
    # ── Runner-registered reload survivors (see RUNNER_TOOLS) ────────────
    "wf_reload_mcp": TIER_WRITE,
}


LOW_RISK_WRITE_TOOLS = frozenset({
    "index_build", "index_optimize", "wf_garden_docs", "wf_mark_ac", "wf_mark_task",
    "wf_memory_eval", "wf_new_bug", "wf_new_change", "wf_new_documentation",
    "wf_new_enhancement", "wf_new_feature", "wf_new_maintenance", "wf_new_operations",
    "wf_new_refactor", "wf_new_task", "wf_new_tech_debt",
})


def all_tool_tiers() -> dict[str, str]:
    """Core tiers plus validated declared extension tiers.

    Wave 1z8oz: aliases take their canonical tier, each ``alias_for_core``
    takes the core tier, a replacement's declared tier replaces its core
    name's tier (never lowering write to read: wave 1zicq refuses that
    declaration), and hidden names are omitted.

    Raises ``mcp_tool_extensions.ExtensionDeclarationError`` when the
    declaration is invalid, so no caller derives rules from it.
    """
    tiers = dict(TOOL_TIERS)
    if mcp_tool_extensions.declared():
        mcp_tool_extensions.validate_declaration(
            core_tools=set(TOOL_TIERS) - RUNNER_TOOLS,
            runner_tools=RUNNER_TOOLS,
            core_tiers=TOOL_TIERS,
        )
        tiers.update(mcp_tool_extensions.EXTENSION_TOOL_TIERS)
        for core_name, (_module, spec) in mcp_tool_extensions.replacement_targets().items():
            tiers[spec["alias_for_core"]] = TOOL_TIERS[core_name]
            if "tier" in spec:
                tiers[core_name] = spec["tier"]
        for alias, canonical in mcp_tool_extensions.EXTENSION_TOOL_ALIASES.items():
            tiers[alias] = tiers[canonical]
        for name in mcp_tool_extensions.EXTENSION_HIDDEN_TOOLS:
            tiers.pop(name, None)
    for old, new in mcp_tool_extensions.stock_spec_routes().items():
        tiers[new] = tiers[old]
    for old in mcp_tool_extensions.retired_stock_tools():
        tiers.pop(old, None)
    return tiers


def _served_low_risk_write_tools(tiers: dict[str, str]) -> set[str]:
    """Resolve the reviewed core handlers under the validated distribution declaration."""
    replacements = mcp_tool_extensions.replacement_targets()
    original = LOW_RISK_WRITE_TOOLS.difference(replacements)
    names = set(original)
    names.update(spec["alias_for_core"] for name, (_, spec) in replacements.items()
                 if name in LOW_RISK_WRITE_TOOLS)
    names.update(alias for alias, name in mcp_tool_extensions.EXTENSION_TOOL_ALIASES.items()
                 if name in original)
    names.update(new for old, new in mcp_tool_extensions.stock_spec_routes().items() if old in original)
    return {name for name in names if tiers.get(name) == TIER_WRITE}


def tools_for_tiers(include_write: bool = False, include_low_risk: bool = False) -> tuple[str, ...]:
    """Select served names after validating the current declaration."""
    tiers = all_tool_tiers()
    names = {name for name, tier in tiers.items() if tier == TIER_READ}
    if include_write:
        names.update(name for name, tier in tiers.items() if tier == TIER_WRITE)
    elif include_low_risk:
        names.update(_served_low_risk_write_tools(tiers))
    return tuple(sorted(names))


def allow_rules(include_write: bool = False, include_low_risk: bool = False) -> tuple[str, ...]:
    """Sorted Claude Code permission rules for the operator's selection."""
    return tuple(MCP_RULE_PREFIX + name for name in tools_for_tiers(include_write, include_low_risk))


def spec_permission_holds(root, routes=None):
    """Return project host-policy conflicts for renamed tools served through stock routes or distribution aliases."""
    from spec_tool_permissions import assess
    if routes is None:
        routes = mcp_tool_extensions.spec_permission_routes()
    return assess(root, routes, MCP_RULE_PREFIX)[0]
