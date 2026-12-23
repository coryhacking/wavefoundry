"""Declared MCP tool extensions for a downstream distribution (wave 1yv9l).

A distribution that ships its own framework pack edits the declarations below
at merge time to add tools to, or explicitly override tools on, the one
Wavefoundry MCP server. Nothing is discovered: the server loads only the
modules named here, each a single-file module directly in this scripts
directory that defines ``register(mcp, get_handler)``. Wave 1z8oz adds served
aliases, hidden canonical names and replacements of core names. Wave 1zls8 adds
declared helper modules, which extension modules import and the server hashes
and reloads, and declared response-key renames for parameter-mapped aliases.

Stdlib-only and import-light on purpose: the permission-allowlist renderer
and upgrade read the declared tiers through ``mcp_tool_roster`` without
starting the server, and both paths apply the same validation helpers as the
server so an invalid declaration can never reach a rendered allowlist.

Wave 1zv8c (change 1zv89) adds ``EXTENSION_SKILLS``, the distribution's own
skills. It is read only by the agent-surface renderer, at call time, and is
never part of ``declared()``, ``declaration_problems`` or
``validate_declaration``: an invalid skill entry refuses the skill render and
is never fatal to the server, the tool roster or the allowlist render.

Wave 1zyb3 (change 1zxnv) adds ``EXTENSION_JOURNAL_TEMPLATES`` and
``EXTENSION_JOURNAL_PRE_MIGRATION_HOOK`` for the upgrade's journal migration.
They are read only by the upgrade and, like the skills, are never part of
``declared()`` or the server's validation (see
``journal_declaration_problems``).

Shipped values are empty, which leaves the stock tool surface unchanged.
"""
from __future__ import annotations

import keyword
import re
import sys
from typing import Collection, Mapping

# Core tool-name prefixes. The single source of the prefix contract: the
# server's ``MCP_TOOL_PREFIXES`` is this tuple.
CORE_TOOL_PREFIXES: tuple[str, ...] = ("wf_", "memory_", "index_", "docs_", "code_", "seed_")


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

# ---- Distribution-edited declarations ---------------------------------------

# Flat module names, in registration order.
EXTENSION_MODULES: tuple[str, ...] = ()

# Flat helper module names that extension modules import, in load order (wave
# 1zls8, change 1zltx). Each is a single ``.py`` file directly in this scripts
# directory, loaded before any extension module, hashed into provenance and
# re-executed on reload; its ``register``, if any, is never called. A helper
# may import only helpers declared before it.
EXTENSION_HELPER_MODULES: tuple[str, ...] = ()

# Opt-in lifecycle completion callbacks (wave 20k5w). Each value names one
# synchronous function in a declared helper: ``{canonical_tool: "module:function"}``.
# It receives root, tool_name, arguments and a detached response as keywords,
# and returns JSON data placed only under data.extension_response. Trusted
# callbacks inspect without publishing or external work; they cannot veto or
# roll back the completed core operation. Mutating modes keep their existing
# publication hold; previews do not acquire one for the callback.
EXTENSION_LIFECYCLE_RESPONSE_CALLBACKS: Mapping[str, str] = {}

# Prefixes every NEW extension tool name must start with. A core prefix such
# as "wf_" is allowed; a distribution-specific prefix is recommended, because a
# later core release that adds the same tool name makes the server refuse to
# start until the extension tool is renamed or declared as an override.
EXTENSION_TOOL_PREFIXES: tuple[str, ...] = ()

# Permission tier ("read" or "write") for every NEW extension tool.
EXTENSION_TOOL_TIERS: Mapping[str, str] = {}

# Core tools each module replaces, keyed by module name. An override keeps
# the core name and tier; it is never listed in EXTENSION_TOOL_TIERS.
EXTENSION_OVERRIDES: Mapping[str, tuple[str, ...]] = {}

# Compatible overrides of canonical Prepare/close that explicitly support the
# inherited no-publication context. Query mcp.upgrade_preview_active() inside
# the handler; core_handler delegation inherits it. Trusted Python is not sandboxed.
EXTENSION_UPGRADE_PREVIEW_TOOLS: tuple[str, ...] = ()

# Renderer-only exact legacy ownership: tuple of {"event": ..., "command": ...}.
# A command may contain one {{repo_root}} placeholder for an absolute launcher.
# No substring, glob, regex or shell evaluation; unrelated commands survive.
EXTENSION_LEGACY_CLAUDE_HOOK_COMMANDS: tuple[Mapping[str, str], ...] = ()


# Additional served names, ``{alias: canonical_name}`` (wave 1z8oz). An alias is
# a copy of the canonical tool as served, so the lifecycle lock, publication
# guard and cost accounting keyed on the canonical name apply to it, and it
# takes the canonical tier.
EXTENSION_TOOL_ALIASES: Mapping[str, str] = {}

# Parameter mappings for declared aliases (wave 1zim3):
# ``{alias: {"rename": {alias_param: canonical_param}, "fixed": {canonical_param: value},
#            "description": text, "response_keys": {path: new_key}}}``.
# Every canonical parameter that is neither renamed nor fixed passes through
# under its own name. The alias serves a translator into the canonical tool's
# wrapped callable, so every control stays keyed on the canonical name. Top-level
# response ``data`` keys that echo a renamed parameter carry the alias name. The
# optional ``description`` (wave 1zime) replaces the canonical description for
# this alias only; it needs a non-empty ``rename``, ``fixed`` or ``response_keys``
# and is at most ALIAS_DESCRIPTION_MAX_CHARS characters. The optional
# ``response_keys`` (wave 1zls8, change 1zlty) renames keys of the canonical
# response ``data``: each path names one key in canonical names, dot-separated,
# with ``[]`` meaning each element of the list at that key (for example
# ``{"changes": "items", "changes[].id": "item_id"}``); the new name replaces
# the last key only, and values never change.
EXTENSION_TOOL_PARAMETERS: Mapping[str, Mapping[str, object]] = {}

# Canonical names that are not served. Each must have an alias without fixed
# parameters.
EXTENSION_HIDDEN_TOOLS: tuple[str, ...] = ()

# Core names a module reuses with an incompatible handler, keyed by module:
# ``{module: {core_name: {"alias_for_core": name, "tier": "read" | "write"}}}``.
# The module's handler is served under the core name; the core behaviour stays
# reachable under ``alias_for_core``. ``tier`` is optional and replaces the
# core name's tier, but never lowers it: a write tool stays write (wave 1zicq).
EXTENSION_REPLACEMENTS: Mapping[str, Mapping[str, Mapping[str, str]]] = {}

# New extension tools that run under the lifecycle mutation lock, exactly as
# the core lifecycle tools do (wave 1zimf). A new extension tool that writes
# wave lifecycle records must be declared here. Each entry is a write-tier
# tool declared in EXTENSION_TOOL_TIERS; core names keep the core lock set.
EXTENSION_LIFECYCLE_TOOLS: tuple[str, ...] = ()

# ``{tool: data_field}`` (wave 1zimf): the response ``data`` field holding the
# repository-relative paths a new write-tier extension tool wrote, credited as
# derived artifacts by the core contract. The declaration is the
# distribution's assertion that the tool wrote those files.
EXTENSION_ARTIFACT_PATH_FIELDS: Mapping[str, str] = {}

# Skills the distribution renders to every active skill host (wave 1zv8c,
# change 1zv89): ``{name: {"title": text, "description": text,
# "prompt_doc": "docs/prompts/<name>.prompt.md", "summary": [line, ...]}}``.
# Each renders as a thin-pointer SKILL.md only where its prompt doc exists.
# Wave 1zyb3 (change 1zxnu): the optional "prompt_doc_template" names a
# template relative to the framework install/ directory, ending in .prompt.md;
# when the prompt doc is absent the renderer creates it from that template
# (never overwriting it). A rendered declared skill carries a marker line, so
# the renderer refuses to overwrite a hand-written SKILL.md and removes the
# marked folder of a skill the distribution stops declaring.
# Renderer-only: the server never validates it, so a bad entry refuses the
# skill render (see ``skill_declaration_problems``) and never stops the server.
# A distribution-specific prefix reduces future collisions; nonconflicting
# wf- names are allowed. The renderer rejects effective core and retired names
# before mutation; skills have no override or alias mechanism.
EXTENSION_SKILLS: Mapping[str, Mapping[str, object]] = {}

# Extra pristine journal scaffolds for the upgrade's one-time journal migration
# (wave 1zyb3, change 1zxnv). A journal whose text (CRLF read as LF) fully
# matches one of these, with each placeholder standing for one line fragment,
# is deleted like the built-in scaffold. Placeholders: {{wave_id}}, {{title}}
# and {{date}} (YYYY-MM-DD); every occurrence of one placeholder must match the
# same text. A template is the distribution's assertion that a journal equal
# to it carries zero operator content, so keep it exact. Read only by the
# upgrade; built-in deletion remains inside the pre-1.15.0 migration gate.
# A selected later journal hook also validates the declaration; an invalid
# entry refuses that upgrade and never stops the server.
EXTENSION_JOURNAL_TEMPLATES: tuple[str, ...] = ()

# ``"module:function"`` called once as ``function(root)``, with the repository
# root ``pathlib.Path``, at the pre_docs_gate journal boundary (wave
# 1zyb3, change 1zxnv). ``module`` must be declared in EXTENSION_HELPER_MODULES,
# so the server also loads and hashes it: it must import cleanly there, and its
# ``register``, if any, is never called. What the function does on each
# platform is the distribution's responsibility. If it raises, the migration is
# skipped for that upgrade. Hook-owned partial effects are not rolled back.
EXTENSION_JOURNAL_PRE_MIGRATION_HOOK: str = ""

# Upgrade-only scheduling, outside the MCP extension activation contract.
# Declare exactly one module-level literal string (plain or annotated).
# The default preserves the pre-1.15 cutover. Opt in to "journals_present"
# for a once-per-invocation hook while standard qualifying journals remain;
# that policy never grants permission for the built-in legacy migration.
EXTENSION_JOURNAL_PRE_MIGRATION_TRIGGER: str = "legacy_cutover"

# ------------------------------------------------------------------------------

# Edit-gate tools no declaration may override, replace or hide (wave 1zicq):
# hooks and prompts call them by name. Aliases stay allowed, since an alias
# serves the core handler. Extension modules are trusted code in the server
# process, so this catches a careless declaration; it is not a sandbox.
EDIT_GATE_TOOLS = frozenset({"wf_open_gate", "wf_close_gate"})

# The longest description a parameter-mapped alias may declare (wave 1zime).
# It clears the longest core tool description (about 11,600 characters) and
# keeps a runaway declaration out of every tool listing.
ALIAS_DESCRIPTION_MAX_CHARS = 16_384

# The most segments one response_keys path may have, and the most entries one
# alias may declare (wave 1zls8, change 1zlty). Core responses nest well under
# eight levels, and the rename walk stays proportional to the declaration.
RESPONSE_KEY_MAX_DEPTH = 8
RESPONSE_KEY_MAX_ENTRIES = 64

# Validation-only target set: these native handlers reach their completion
# helper inside the existing mutation publication hold.
LIFECYCLE_RESPONSE_CALLBACK_TOOLS = frozenset({
    "wf_create_wave", "wf_prepare_wave", "wf_implement_wave", "wf_close_wave",
})
LIFECYCLE_RESPONSE_MAX_BYTES = 65_536
LIFECYCLE_RESPONSE_MAX_NODES = 4096

# A response_keys path: dot-separated keys, each optionally ending in "[]".
_RESPONSE_KEY_PATH = re.compile(r"[A-Za-z_][A-Za-z0-9_]*(\[\])?(\.[A-Za-z_][A-Za-z0-9_]*(\[\])?)*")

# Names a declared module may never take: the extension machinery itself and
# the server's composition modules. Standard-library names are refused too,
# and the server additionally refuses any name it has already imported.
RESERVED_MODULE_NAMES = frozenset({
    "mcp_tool_extensions",
    "mcp_tool_roster",
    "server",
    "wf_server",
    # The wf_server package modules (wave 1yzd0): the two retained flat aliases
    # and the ten retired flat names (wave 1yxyw). test_server_package pins this
    # set to server_impl._FLAT_ALIASES, server_impl._RETIRED_FLAT_NAMES and
    # "wf_server".
    "server_impl",
    "mcp_tool_registry",
    "codenav_handlers",
    "graph_handlers",
    "techdocs_handlers",
    "memory_handlers",
    "index_handlers",
    "upgrade_handlers",
    "edit_gate_handlers",
    "dashboard_handlers",
    "docs_handlers",
    "context_efficiency_handlers",
})


# The stem of every flat ``.py`` file the framework ships in this scripts
# directory (wave 1zls8, change 1zltx). No extension or helper module may take
# one: the server's collision check catches only a script it has already
# imported, and a helper needs no ``register``, so a helper declaration naming
# a framework script would otherwise execute that script as a hashed helper. A
# census test pins this set to the directory, less the names the declaration
# lists.
FRAMEWORK_SCRIPT_MODULE_NAMES = frozenset({
    '_tag_utils', 'accel_embedder', 'action_record', 'advisory_lint_identity', 'agent_surface_integrity', 'ann_reference_eval',
    'arc_markdown', 'arc_page', 'arc_walkthrough', 'artifact_publication', 'build_pack',
    'build_scan_allowlist', 'bytecode_cache', 'change_doc_checklist', 'check_version', 'child_tee', 'chunker', 'cli_stdio',
    'commit_provenance', 'contained_files', 'contract_migration',
    'context_efficiency', 'dashboard_handlers', 'dashboard_lib',
    'dashboard_server', 'design_token_build', 'docs_gardener', 'docs_lint', 'embedded_model_bundle', 'eval_chunker',
    'exploration_avoided', 'fresh_install', 'gardener_metadata', 'gen_codebase_map', 'gpu_doctor',
    'graph_call_census', 'graph_cluster', 'graph_di_signals', 'graph_indexer',
    'graph_quality_eval', 'graph_query', 'graph_snapshot', 'graph_store', 'history_paths', 'honest_account_hook',
    'index_compatibility', 'index_paths', 'index_source_guard', 'index_state_store', 'indexer', 'install_audit', 'install_log_lib', 'install_prompt_manifest',
    'investigator_migration',
    'lexical_ranking_eval', 'lifecycle_gate_support', 'lifecycle_gates', 'lifecycle_id', 'line_endings',
    'lifecycle_lock', 'machine_authority', 'markdown_layout', 'marker_namespaces', 'mcp_tool_extensions',
    'mcp_tool_roster', 'memory_backfill', 'memory_cli', 'memory_eval', 'memory_records',
    'memory_supply', 'model_bundle', 'operational_evidence', 'operator_identity', 'path_containment', 'process_info',
    'project_context_efficiency', 'project_stats', 'provider_policy', 'prune_framework', 'public_contract',
    'publication_control', 'qualification_report', 'qualification_worker', 'reconcile_scan', 'record_paths', 'release_publication', 'render_agent_surfaces',
    'render_platform_surfaces', 'repair_ppol_memory_staging', 'repo_root', 'retrieval_eval',
    'review_plan_prompt_check', 'review_evidence', 'review_policy', 'review_policy_reconcile', 'review_policy_upgrade',
    'run_secrets_scan', 'run_tests', 'runtime_advisory', 'runtime_lock', 'scan_secrets',
    'scanner_skips', 'scanner_upgrade', 'score_context_efficiency_pairs', 'sensor_runner', 'server', 'server_impl',
    'setup_commands', 'setup_index', 'setup_readiness', 'setup_reconciliation', 'setup_requirements',
    'setup_wavefoundry', 'small_change_lane', 'sqlite_runtime', 'sqlite_storage_migration', 'sqlite_vector_store',
    'spec_tool_permissions', 'stop_capture', 'stop_coordinator', 'stop_projection', 'storage_identity', 'subprocess_util', 'techdocs_audit', 'techdocs_audit_lib',
    'inference_profile', 'inference_provider', 'techdocs_baseline', 'tensorwell_client', 'test_worker_guard', 'tree_sitter_cache', 'trust_bundles', 'upgrade_bridge_bootstrap', 'upgrade_bundle',
    'upgrade_extensions', 'upgrade_lib', 'upgrade_protocol', 'upgrade_wavefoundry',
    'vendored_integrity', 'venv_bootstrap', 'verify_vendored_scripts', 'vocabulary_profile',
    'wave_gate', 'wave_work', 'wf_cli', 'windows_work_io', 'workflow_include_prefixes',
})


class ExtensionDeclarationError(ValueError):
    """The extension declaration is invalid; nothing may be served from it."""


def declared() -> bool:
    """True when any extension declaration is non-empty."""
    return bool(
        EXTENSION_MODULES or EXTENSION_HELPER_MODULES or EXTENSION_TOOL_PREFIXES or EXTENSION_TOOL_TIERS
        or EXTENSION_OVERRIDES or EXTENSION_UPGRADE_PREVIEW_TOOLS or not isinstance(EXTENSION_UPGRADE_PREVIEW_TOOLS, tuple) or EXTENSION_LIFECYCLE_RESPONSE_CALLBACKS
        or EXTENSION_LEGACY_CLAUDE_HOOK_COMMANDS or not isinstance(EXTENSION_LEGACY_CLAUDE_HOOK_COMMANDS, tuple)
        or EXTENSION_TOOL_ALIASES or EXTENSION_TOOL_PARAMETERS or EXTENSION_HIDDEN_TOOLS
        or EXTENSION_REPLACEMENTS or EXTENSION_LIFECYCLE_TOOLS or EXTENSION_ARTIFACT_PATH_FIELDS
    )


def override_targets() -> dict[str, str]:
    """Map each declared override target to the module that declares it."""
    targets: dict[str, str] = {}
    for module_name, names in EXTENSION_OVERRIDES.items():
        for name in names:
            targets.setdefault(name, module_name)
    return targets


def replacement_targets() -> dict[str, tuple[str, Mapping[str, str]]]:
    """Map each replaced core name to ``(module, spec)``, first declaration first."""
    targets: dict[str, tuple[str, Mapping[str, str]]] = {}
    for module_name, entries in EXTENSION_REPLACEMENTS.items():
        if not isinstance(entries, Mapping):
            continue
        for core_name, spec in entries.items():
            if isinstance(spec, Mapping):
                targets.setdefault(core_name, (module_name, spec))
    return targets


# Private handler IDs stay stable for existing extension declarations and records.
SPEC_TOOL_NAMES = {
    "wf_new_change": "wf_new_spec",
    "wf_get_change": "wf_get_spec",
    "wf_add_change": "wf_add_spec",
    "wf_remove_change": "wf_remove_spec",
    "wf_close_change": "wf_close_spec",
}


def stock_spec_routes() -> dict[str, str]:
    """Expose stock schemas only where the distribution leaves both bindings free."""
    replacements = replacement_targets()
    occupied = set(EXTENSION_TOOL_TIERS) | set(EXTENSION_TOOL_ALIASES)
    occupied.update(spec.get("alias_for_core") for _, spec in replacements.values())
    protected = set(EXTENSION_HIDDEN_TOOLS) | set(replacements) | set(override_targets())
    return {old: new for old, new in SPEC_TOOL_NAMES.items() if old not in protected and new not in occupied}


def aliased_spec_routes() -> dict[str, str]:
    """Return declared aliases that use the replacement spelling for its predecessor."""
    return {old: new for old, new in SPEC_TOOL_NAMES.items() if EXTENSION_TOOL_ALIASES.get(new) == old}


def spec_permission_routes() -> dict[str, str]:
    """Renames that require permission carry-over, irrespective of schema ownership."""
    return {**stock_spec_routes(), **aliased_spec_routes()}


def retired_stock_tools() -> set[str]:
    """An explicitly rebound old spelling belongs to the distribution."""
    return set(SPEC_TOOL_NAMES) - set(override_targets()) - set(replacement_targets()) - set(EXTENSION_TOOL_ALIASES)


def pinned_aliases() -> frozenset[str]:
    """Aliases whose parameter mapping fixes at least one canonical parameter."""
    return frozenset(
        alias for alias, spec in EXTENSION_TOOL_PARAMETERS.items()
        if isinstance(spec, Mapping) and spec.get("fixed")
    )


def served_name_map() -> dict[str, str]:
    """Canonical name to the name response hints should use.

    A replaced core name maps to its ``alias_for_core``; any other aliased
    name maps to its first-declared plain alias, else its first-declared
    alias without fixed parameters, so a name-only hint never selects a
    pinned call (wave 1zim3). A name whose only aliases are pinned keeps its
    canonical name. Empty for the stock declaration.
    """
    served: dict[str, str] = {}
    pinned = pinned_aliases()
    for alias, canonical in EXTENSION_TOOL_ALIASES.items():
        if alias not in EXTENSION_TOOL_PARAMETERS:
            served.setdefault(canonical, alias)
    for alias, canonical in EXTENSION_TOOL_ALIASES.items():
        if alias not in pinned:
            served.setdefault(canonical, alias)
    for core_name, (_module, spec) in replacement_targets().items():
        served[core_name] = spec.get("alias_for_core")
    return served


def declaration_problems(
    *,
    core_tools: Collection[str],
    runner_tools: Collection[str],
    core_tiers: Mapping[str, str] | None = None,
) -> list[str]:
    """Return every problem with the declaration; empty means valid.

    ``core_tools`` are the tool names core registration serves (runner tools
    excluded); ``runner_tools`` can never be overridden or reused.
    ``core_tiers`` maps core names to their tiers; when given, a replacement
    may not lower a write tool to read (this module cannot import the roster).
    """
    problems: list[str] = []
    core = set(core_tools)
    runner = set(runner_tools)

    seen_modules: set[str] = set()
    problems.extend(_module_name_problems("module", EXTENSION_MODULES, seen_modules))
    problems.extend(_helper_module_problems(seen_modules))

    for prefix in EXTENSION_TOOL_PREFIXES:
        if not isinstance(prefix, str) or not prefix:
            problems.append(f"extension prefix {prefix!r} must be a non-empty string")

    for name, tier in EXTENSION_TOOL_TIERS.items():
        if tier not in (TIER_READ, TIER_WRITE):
            problems.append(f"tool {name!r} declares tier {tier!r}; use 'read' or 'write'")
        if name in core or name in runner:
            problems.append(f"tool {name!r} is an existing tool; declare it as an override, not a tier")
        if not any(isinstance(p, str) and p and name.startswith(p) for p in EXTENSION_TOOL_PREFIXES):
            problems.append(f"tool {name!r} does not start with a declared extension prefix")

    owners: dict[str, str] = {}
    for module_name, names in EXTENSION_OVERRIDES.items():
        if module_name not in seen_modules:
            problems.append(f"overrides are declared for undeclared module {module_name!r}")
        for name in names:
            if name in runner:
                problems.append(f"module {module_name!r} may not override runner tool {name!r}")
            elif name in EDIT_GATE_TOOLS:
                problems.append(f"module {module_name!r} may not override edit-gate tool {name!r}")
            elif name not in core:
                problems.append(f"module {module_name!r} overrides {name!r}, which core does not register")
            if name in EXTENSION_TOOL_TIERS:
                problems.append(f"override {name!r} may not declare a tier; it keeps the core tier")
            if name in owners and owners[name] != module_name:
                problems.append(
                    f"override {name!r} is declared by both {owners[name]!r} and {module_name!r}"
                )
            elif name in owners:
                problems.append(f"override {name!r} is declared twice by {module_name!r}")
            owners[name] = module_name
    previews = EXTENSION_UPGRADE_PREVIEW_TOOLS
    if not isinstance(previews, tuple) or any(not isinstance(name, str) for name in previews):
        problems.append("EXTENSION_UPGRADE_PREVIEW_TOOLS must be a tuple of canonical tool names")
    else:
        if len(previews) != len(set(previews)):
            problems.append("EXTENSION_UPGRADE_PREVIEW_TOOLS contains duplicate names")
        for name in previews:
            if name not in ("wf_prepare_wave", "wf_close_wave") or name not in owners or name in replacement_targets():
                problems.append("upgrade preview requires a compatible declared Prepare/close override")
    problems.extend(_alias_hide_replacement_problems(core, runner, seen_modules, owners, core_tiers or {}))
    problems.extend(_lock_and_credit_problems(core, runner))
    problems.extend(_lifecycle_response_callback_problems(core))
    problems.extend(_legacy_claude_hook_problems())
    return problems


def _lifecycle_response_callback_problems(core: set[str]) -> list[str]:
    callbacks = EXTENSION_LIFECYCLE_RESPONSE_CALLBACKS
    if not isinstance(callbacks, Mapping):
        return ["EXTENSION_LIFECYCLE_RESPONSE_CALLBACKS must be a mapping"]
    problems: list[str] = []
    helpers = EXTENSION_HELPER_MODULES if isinstance(EXTENSION_HELPER_MODULES, tuple) else ()
    for target, reference in callbacks.items():
        if not isinstance(target, str) or target not in LIFECYCLE_RESPONSE_CALLBACK_TOOLS or target not in core:
            problems.append("lifecycle response callback targets an unsupported core tool")
        parts = reference.split(":") if isinstance(reference, str) else []
        if (len(parts) != 2 or not all(part.isascii() and part.isidentifier()
                                      and not keyword.iskeyword(part) for part in parts)):
            problems.append("lifecycle response callback must name module:function")
        elif parts[0] not in helpers:
            problems.append("lifecycle response callback must use a declared helper module")
    return problems


def _module_name_problems(label: str, names: Collection[object], seen: set[str]) -> list[str]:
    """The flat module name rules for ``EXTENSION_MODULES`` and
    ``EXTENSION_HELPER_MODULES``; each valid identifier is added to ``seen``."""
    problems: list[str] = []
    for module_name in names:
        if not isinstance(module_name, str) or not module_name.isidentifier():
            problems.append(f"{label} {module_name!r} is not a flat single-file module name")
            continue
        if not module_name.isascii():
            # Wave 1zls8: a non-ASCII identifier (an NFD "acmé" among them)
            # would pass here and fail only at load; file names on disk may be
            # normalized differently per platform.
            problems.append(
                f"{label} {module_name!r} is not an ASCII module name; use ASCII letters, digits and underscores"
            )
            continue
        if module_name in seen:
            problems.append(f"{label} {module_name!r} is declared twice")
        seen.add(module_name)
        if module_name in RESERVED_MODULE_NAMES or module_name in sys.stdlib_module_names:
            problems.append(f"{label} {module_name!r} collides with a framework or standard-library module")
        elif module_name in FRAMEWORK_SCRIPT_MODULE_NAMES:
            problems.append(
                f"{label} {module_name!r} matches the framework script {module_name}.py; "
                "give it a distribution-specific name"
            )
    return problems


def _helper_module_problems(extension_modules: set[str]) -> list[str]:
    """``EXTENSION_HELPER_MODULES`` (wave 1zls8, change 1zltx): the extension
    module name rules, no name in both declarations, and a tuple value. A wrong
    container type is reported, never raised."""
    helpers = EXTENSION_HELPER_MODULES
    if not isinstance(helpers, tuple):
        return [f"EXTENSION_HELPER_MODULES must be a tuple of module names, not {type(helpers).__name__}"]
    problems = _module_name_problems("helper module", helpers, set())
    for module_name in helpers:
        if isinstance(module_name, str) and module_name in extension_modules:
            problems.append(f"helper module {module_name!r} is also declared in EXTENSION_MODULES")
    return problems


def _lock_and_credit_problems(core: set[str], runner: set[str]) -> list[str]:
    """``EXTENSION_LIFECYCLE_TOOLS`` and ``EXTENSION_ARTIFACT_PATH_FIELDS`` (wave 1zimf).

    Every entry must be a new extension tool declared ``write`` in
    ``EXTENSION_TOOL_TIERS``: a core name's lock membership and extractors are
    fixed by core (overrides and replacements keep the core name's), and a
    read tool neither mutates lifecycle state nor writes artifacts. A wrong
    container type is reported, never raised.
    """
    problems: list[str] = []
    entries: list[tuple[str, object]] = []
    lifecycle = EXTENSION_LIFECYCLE_TOOLS
    if not isinstance(lifecycle, tuple):
        problems.append(f"EXTENSION_LIFECYCLE_TOOLS must be a tuple of tool names, not {type(lifecycle).__name__}")
    else:
        seen: set[str] = set()
        for name in lifecycle:
            if isinstance(name, str) and name in seen:
                problems.append(f"lifecycle tool {name!r} is declared twice")
                continue
            if isinstance(name, str):
                seen.add(name)
            entries.append(("lifecycle tool", name))
    fields = EXTENSION_ARTIFACT_PATH_FIELDS
    if not isinstance(fields, Mapping):
        problems.append(
            "EXTENSION_ARTIFACT_PATH_FIELDS must map tool names to response data fields, "
            f"not {type(fields).__name__}"
        )
    else:
        for name, field in fields.items():
            if not isinstance(field, str) or not field.isidentifier():
                problems.append(f"artifact path field for {name!r} is {field!r}; use a non-empty identifier string")
            entries.append(("artifact path field for", name))
    aliases = set(EXTENSION_TOOL_ALIASES) | {
        spec.get("alias_for_core")
        for entries_ in EXTENSION_REPLACEMENTS.values() if isinstance(entries_, Mapping)
        for spec in entries_.values() if isinstance(spec, Mapping)
    }
    taken_by_core = core | set(override_targets()) | set(replacement_targets())
    tiers = EXTENSION_TOOL_TIERS if isinstance(EXTENSION_TOOL_TIERS, Mapping) else {}
    for label, name in entries:
        if not isinstance(name, str) or not name:
            problems.append(f"{label} {name!r} must be a non-empty tool name string")
        elif name in runner:
            problems.append(f"{label} {name!r} is a runner tool; only new write-tier extension tools may be declared")
        elif name in EDIT_GATE_TOOLS:
            problems.append(f"{label} {name!r} is an edit-gate tool; only new write-tier extension tools may be declared")
        elif name in taken_by_core:
            problems.append(
                f"{label} {name!r} is a core tool; its lock membership and extractors are fixed by core"
            )
        elif name in aliases:
            problems.append(f"{label} {name!r} is an alias; declare the canonical extension tool instead")
        elif name not in tiers:
            problems.append(f"{label} {name!r} is not a new extension tool declared in EXTENSION_TOOL_TIERS")
        elif tiers[name] != TIER_WRITE:
            problems.append(f"{label} {name!r} is a read tool; lifecycle and artifact declarations require tier 'write'")
    return problems


def _alias_hide_replacement_problems(
    core: set[str],
    runner: set[str],
    modules: set[str],
    override_owners: Mapping[str, str],
    core_tiers: Mapping[str, str],
) -> list[str]:
    """Aliases, hidden names and replacements (wave 1z8oz).

    A served name is a core name or a declared extension tool. Reserved-name
    collisions are checked by the server, which owns those collections.
    """
    problems: list[str] = []
    served = core | set(EXTENSION_TOOL_TIERS)
    prefixes = tuple(p for p in CORE_TOOL_PREFIXES + tuple(EXTENSION_TOOL_PREFIXES) if isinstance(p, str) and p)
    taken: dict[str, str] = {}

    def check_alias(alias: object, label: str) -> None:
        if not isinstance(alias, str) or not alias:
            problems.append(f"{label} {alias!r} must be a non-empty string")
            return
        if alias in runner:
            problems.append(f"{label} {alias!r} collides with runner tool {alias!r}")
        elif alias in served and not (alias in SPEC_TOOL_NAMES and EXTENSION_TOOL_ALIASES.get(alias) == alias and label == "alias"):
            problems.append(f"{label} {alias!r} collides with an existing tool")
        if alias in taken:
            problems.append(f"{label} {alias!r} is already declared as {taken[alias]}")
        else:
            taken[alias] = label
        if not alias.startswith(prefixes):
            problems.append(f"{label} {alias!r} does not start with a core or declared extension prefix")

    replaced: dict[str, str] = {}
    for module_name, entries in EXTENSION_REPLACEMENTS.items():
        if module_name not in modules:
            problems.append(f"replacements are declared for undeclared module {module_name!r}")
        if not isinstance(entries, Mapping):
            problems.append(f"replacements for module {module_name!r} must map core names to specs")
            continue
        for core_name, spec in entries.items():
            if core_name in runner:
                problems.append(f"module {module_name!r} may not replace runner tool {core_name!r}")
            elif core_name in EDIT_GATE_TOOLS:
                problems.append(f"module {module_name!r} may not replace edit-gate tool {core_name!r}")
            elif core_name not in core:
                problems.append(f"module {module_name!r} replaces {core_name!r}, which core does not register")
            if core_name in override_owners:
                problems.append(f"{core_name!r} is declared both as an override and as a replacement")
            if core_name in replaced:
                problems.append(
                    f"replacement {core_name!r} is declared by both {replaced[core_name]!r} and {module_name!r}"
                )
            replaced.setdefault(core_name, module_name)
            if not isinstance(spec, Mapping):
                problems.append(f"replacement {core_name!r} must be a mapping with 'alias_for_core'")
                continue
            unknown = sorted(set(spec) - {"alias_for_core", "tier"})
            if unknown:
                problems.append(f"replacement {core_name!r} has unknown keys {unknown}")
            if "tier" in spec and spec["tier"] not in (TIER_READ, TIER_WRITE):
                problems.append(f"replacement {core_name!r} declares tier {spec['tier']!r}; use 'read' or 'write'")
            elif spec.get("tier") == TIER_READ and core_tiers.get(core_name) == TIER_WRITE:
                problems.append(f"replacement {core_name!r} may not lower its tier from 'write' to 'read'")
            check_alias(spec.get("alias_for_core"), f"alias_for_core of {core_name!r}")

    aliases = dict(EXTENSION_TOOL_ALIASES)
    alias_names = set(aliases) | {
        spec.get("alias_for_core")
        for entries in EXTENSION_REPLACEMENTS.values() if isinstance(entries, Mapping)
        for spec in entries.values() if isinstance(spec, Mapping)
    }
    for alias, target in aliases.items():
        check_alias(alias, "alias")
        if target in runner:
            problems.append(f"alias {alias!r} targets runner tool {target!r}")
        elif target in alias_names and not (alias == target and alias in SPEC_TOOL_NAMES):
            problems.append(f"alias {alias!r} targets another alias {target!r}")
        elif target in replaced:
            problems.append(
                f"alias {alias!r} targets replaced core name {target!r}; its core behaviour is "
                "served only under its alias_for_core"
            )
        elif target not in served:
            problems.append(f"alias {alias!r} targets {target!r}, which is not a served tool")

    problems.extend(_parameter_mapping_problems(aliases, runner))
    pinned = pinned_aliases()
    aliased = set(aliases.values())
    aliased_unpinned = {target for alias, target in aliases.items() if alias not in pinned}
    seen_hidden: set[str] = set()
    for name in EXTENSION_HIDDEN_TOOLS:
        if name in seen_hidden:
            problems.append(f"hidden name {name!r} is declared twice")
            continue
        seen_hidden.add(name)
        if name in runner:
            problems.append(f"hidden name {name!r} is a runner tool")
        elif name in EDIT_GATE_TOOLS:
            problems.append(f"hidden name {name!r} is an edit-gate tool")
        elif name in replaced:
            problems.append(f"hidden name {name!r} is a replaced core name")
        elif name not in aliased:
            problems.append(f"hidden name {name!r} has no alias")
        elif name not in aliased_unpinned:
            problems.append(f"hidden name {name!r} has only aliases with fixed parameters")
    return problems


def _alias_description_problems(label: str, spec: Mapping[str, object]) -> list[str]:
    """The optional alias ``description`` (wave 1zime): a non-blank string within
    the cap, on an entry that renames, pins or renames response keys (wave
    1zls8, change 1zlty); a plain alias has the canonical parameters and
    response, so the canonical description stays accurate."""
    problems: list[str] = []
    description = spec["description"]
    if not isinstance(description, str):
        problems.append(f"{label}: 'description' must be a string, not {type(description).__name__}")
    elif not description:
        problems.append(f"{label}: 'description' is empty")
    elif not description.strip():
        problems.append(f"{label}: 'description' is whitespace only")
    elif len(description) > ALIAS_DESCRIPTION_MAX_CHARS:
        problems.append(
            f"{label}: 'description' has {len(description)} characters, more than {ALIAS_DESCRIPTION_MAX_CHARS}"
        )
    if not spec.get("rename") and not spec.get("fixed") and not spec.get("response_keys"):
        problems.append(
            f"{label} declares 'description' without a non-empty 'rename', 'fixed' or 'response_keys'; "
            "a plain alias keeps the canonical description"
        )
    return problems


def _response_key_problems(label: str, response_keys: object, rename: Mapping[object, object]) -> list[str]:
    """The optional ``response_keys`` map (wave 1zls8, change 1zlty).

    Each path names one key of the canonical response ``data`` in canonical
    names (``[]`` after a segment means each element of that list), and the
    new name replaces the last key only. Reported, never raised.
    """
    if not isinstance(response_keys, Mapping):
        return [f"{label}: 'response_keys' must map response key paths to new key names, "
                f"not {type(response_keys).__name__}"]
    problems: list[str] = []
    if len(response_keys) > RESPONSE_KEY_MAX_ENTRIES:
        problems.append(
            f"{label}: 'response_keys' has {len(response_keys)} entries, more than {RESPONSE_KEY_MAX_ENTRIES}"
        )
    renamed_canonical = set(rename.values())
    alias_parameters = set(rename)
    targets: dict[tuple[str, str], str] = {}
    for path, new_key in response_keys.items():
        if not isinstance(path, str) or not _RESPONSE_KEY_PATH.fullmatch(path):
            problems.append(f"{label}: response key path {path!r} is not a dot-separated key path")
            continue
        segments = path.split(".")
        if segments[-1].endswith("[]"):
            problems.append(f"{label}: response key path {path!r} must end in a key, not '[]'")
            continue
        if len(segments) > RESPONSE_KEY_MAX_DEPTH:
            problems.append(
                f"{label}: response key path {path!r} has {len(segments)} segments, more than {RESPONSE_KEY_MAX_DEPTH}"
            )
        if not isinstance(new_key, str) or not new_key.isidentifier():
            problems.append(f"{label}: response key path {path!r} renames to {new_key!r}, which is not an identifier")
            continue
        if new_key == segments[-1]:
            problems.append(f"{label}: response key path {path!r} renames {new_key!r} to itself")
        parent = ".".join(segments[:-1])
        if (parent, new_key) in targets:
            problems.append(
                f"{label}: response key paths {targets[(parent, new_key)]!r} and {path!r} both rename to {new_key!r}"
            )
        else:
            targets[(parent, new_key)] = path
        if len(segments) == 1 and path in renamed_canonical:
            problems.append(
                f"{label}: response key path {path!r} is a renamed parameter, whose echoed key 'rename' already renames"
            )
        if len(segments) == 1 and new_key in alias_parameters:
            problems.append(
                f"{label}: response key path {path!r} renames to {new_key!r}, an alias parameter name in 'rename'"
            )
    return problems


def _parameter_mapping_problems(aliases: Mapping[str, str], runner: set[str]) -> list[str]:
    """Structural checks on ``EXTENSION_TOOL_PARAMETERS`` (wave 1zim3).

    Checks that need the canonical argument model (a rename or fixed name
    that is not a canonical parameter, a fixed value the canonical field
    rejects, an alias parameter that collides with a pass-through parameter
    or a model attribute) run in the server, which owns that model.
    """
    problems: list[str] = []
    if not isinstance(EXTENSION_TOOL_PARAMETERS, Mapping):
        return ["EXTENSION_TOOL_PARAMETERS must map aliases to parameter mappings"]
    for alias, spec in EXTENSION_TOOL_PARAMETERS.items():
        label = f"parameter mapping for {alias!r}"
        if alias not in aliases:
            problems.append(f"{label}, which is not an alias")
            continue
        target = aliases[alias]
        if target in runner:
            problems.append(f"{label} maps an alias of runner tool {target!r}")
        elif target in EDIT_GATE_TOOLS:
            problems.append(f"{label} maps an alias of edit-gate tool {target!r}")
        if not isinstance(spec, Mapping):
            problems.append(f"{label} must be a mapping with 'rename' and/or 'fixed'")
            continue
        unknown = sorted(set(spec) - {"rename", "fixed", "description", "response_keys"})
        if unknown:
            problems.append(f"{label} has unknown keys {unknown}")
        if "description" in spec:
            problems.extend(_alias_description_problems(label, spec))
        rename = spec.get("rename", {})
        fixed = spec.get("fixed", {})
        if not isinstance(rename, Mapping) or not isinstance(fixed, Mapping):
            problems.append(f"{label}: 'rename' and 'fixed' must be mappings")
            continue
        targets: set[object] = set()
        for alias_param, canonical_param in rename.items():
            if not isinstance(alias_param, str) or not alias_param.isidentifier() or alias_param.startswith("_"):
                problems.append(f"{label} renames to {alias_param!r}, which is not a parameter name")
            elif keyword.iskeyword(alias_param):
                problems.append(f"{label} renames to {alias_param!r}, which is a Python keyword")
            elif alias_param == "kwargs" or alias_param.startswith("model_"):
                problems.append(f"{label} renames to reserved parameter name {alias_param!r}")
            if not isinstance(canonical_param, str) or not canonical_param:
                problems.append(f"{label} renames {alias_param!r} from {canonical_param!r}, which is not a parameter name")
            elif canonical_param in targets:
                problems.append(f"{label} renames canonical parameter {canonical_param!r} twice")
            targets.add(canonical_param)
        for canonical_param in fixed:
            if not isinstance(canonical_param, str) or not canonical_param:
                problems.append(f"{label} fixes {canonical_param!r}, which is not a parameter name")
            elif canonical_param in targets:
                problems.append(f"{label} fixes {canonical_param!r}, which it also renames")
        if "response_keys" in spec:
            problems.extend(_response_key_problems(label, spec["response_keys"], rename))
    return problems


def validate_declaration(
    *,
    core_tools: Collection[str],
    runner_tools: Collection[str],
    core_tiers: Mapping[str, str] | None = None,
) -> None:
    """Raise ``ExtensionDeclarationError`` listing every declaration problem."""
    problems = declaration_problems(core_tools=core_tools, runner_tools=runner_tools, core_tiers=core_tiers)
    if problems:
        raise ExtensionDeclarationError(
            "invalid MCP tool extension declaration: " + "; ".join(problems)
        )


# ---- Declared skills (wave 1zv8c, change 1zv89) ------------------------------
# Renderer-only: ``render_agent_surfaces`` calls this before any write and
# also refuses a name whose rendered path is one of its stale skill paths.

SKILL_KEYS = ("title", "description", "prompt_doc", "summary")
# Optional keys (wave 1zyb3, change 1zxnu); every other key is unknown.
SKILL_OPTIONAL_KEYS = ("prompt_doc_template",)
SKILL_NAME_MAX_CHARS = 64
SKILL_DESCRIPTION_MAX_CHARS = 1024
SKILL_SUMMARY_MAX_LINES = 8
SKILL_PROMPT_DOC_PREFIX = "docs/prompts/"
SKILL_PROMPT_DOC_SUFFIX = ".prompt.md"

_SKILL_NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
# Characters that start a YAML indicator when they lead a plain scalar.
_YAML_INDICATORS = frozenset("-?:,[]{}#&*!|>'\"%@`")
# Plain scalars YAML reads as booleans or null rather than as text.
_YAML_SPECIAL_SCALARS = frozenset({"true", "false", "yes", "no", "on", "off", "null", "~"})
# YAML numbers that float() and int(text, 0) do not parse: base-60 such as
# "1:20" (YAML 1.1) and the ".inf" and ".nan" forms.
_YAML_SEXAGESIMAL = re.compile(r"[-+]?[0-9][0-9_]*(?::[0-5]?[0-9])+(?:\.[0-9_]*)?")
_YAML_SPECIAL_FLOAT = re.compile(r"[-+]?\.(?:inf|nan)", re.IGNORECASE)


def _breaks_single_line(text: str) -> bool:
    """True when ``text`` holds a C0 or C1 control (CR, LF, tab and U+0085
    among them) or a Unicode line or paragraph separator."""
    return any(ord(ch) < 0x20 or 0x7F <= ord(ch) <= 0x9F or ch in "\u2028\u2029" for ch in text)


def _is_yaml_number(text: str) -> bool:
    try:
        float(text)
        return True
    except ValueError:
        pass
    try:
        int(text, 0)
        return True
    except ValueError:
        pass
    return bool(_YAML_SEXAGESIMAL.fullmatch(text) or _YAML_SPECIAL_FLOAT.fullmatch(text))


def _skill_text_problems(label: str, value: object, *, scalar_rules: bool) -> list[str]:
    """The plain-text rules for a title, a description or a summary line:
    safe as a YAML plain scalar and as one markdown line."""
    if not isinstance(value, str) or not value:
        return [f"{label} must be a non-empty string"]
    problems: list[str] = []
    if _breaks_single_line(value):
        problems.append(f"{label} must be a single line without control characters")
    if value != value.strip():
        problems.append(f"{label} must not start or end with a space")
    if ": " in value or " #" in value:
        problems.append(f"{label} must not contain ': ' or ' #'")
    if value.endswith(":"):
        problems.append(f"{label} must not end with ':'")
    if value[0] in _YAML_INDICATORS:
        problems.append(f"{label} must not start with the YAML indicator {value[0]!r}")
    if scalar_rules and value.strip().lower() in _YAML_SPECIAL_SCALARS:
        problems.append(f"{label} must not be the YAML scalar {value!r}")
    if scalar_rules and _is_yaml_number(value.strip()):
        problems.append(f"{label} must not be a number")
    return problems


def _skill_prompt_doc_problems(label: str, value: object) -> list[str]:
    if not isinstance(value, str) or not value:
        return [f"{label} must be a non-empty string"]
    problems: list[str] = []
    if "\\" in value:
        problems.append(f"{label} must use '/' separators, not a backslash")
    if ":" in value:
        problems.append(f"{label} must not contain ':' (a drive or scheme)")
    if value.startswith("/"):
        problems.append(f"{label} must be repository-relative, not absolute")
    if _breaks_single_line(value) or "`" in value:
        problems.append(f"{label} must not contain control characters or a backtick")
    if any(part in ("", ".", "..") for part in value.split("/")):
        problems.append(f"{label} must not contain empty, '.' or '..' segments")
    name = value.rsplit("/", 1)[-1]
    if (not value.startswith(SKILL_PROMPT_DOC_PREFIX) or not name.endswith(SKILL_PROMPT_DOC_SUFFIX)
            or name == SKILL_PROMPT_DOC_SUFFIX):
        problems.append(
            f"{label} must be a path under {SKILL_PROMPT_DOC_PREFIX} ending in {SKILL_PROMPT_DOC_SUFFIX}"
        )
    return problems


def _skill_template_problems(label: str, value: object) -> list[str]:
    """The ``prompt_doc_template`` rules: a POSIX path relative to the
    framework install directory, ending in the prompt-doc suffix."""
    if not isinstance(value, str) or not value:
        return [f"{label} must be a non-empty string"]
    problems: list[str] = []
    if "\\" in value:
        problems.append(f"{label} must use '/' separators, not a backslash")
    if ":" in value:
        problems.append(f"{label} must not contain ':' (a drive or scheme)")
    if value.startswith("/"):
        problems.append(f"{label} must be relative to the framework install directory, not absolute")
    if _breaks_single_line(value) or "`" in value:
        problems.append(f"{label} must not contain control characters or a backtick")
    if any(part in ("", ".", "..") for part in value.split("/")):
        problems.append(f"{label} must not contain empty, '.' or '..' segments")
    name = value.rsplit("/", 1)[-1]
    if not name.endswith(SKILL_PROMPT_DOC_SUFFIX) or name == SKILL_PROMPT_DOC_SUFFIX:
        problems.append(f"{label} must end in {SKILL_PROMPT_DOC_SUFFIX}")
    return problems


def skill_declaration_problems(skills: object = None) -> list[str]:
    """Every problem with a skill declaration (``EXTENSION_SKILLS`` read now
    when ``skills`` is None), one message per problem naming the skill and
    key; empty means valid. Never consulted by the server."""
    if skills is None:
        skills = EXTENSION_SKILLS
    if not isinstance(skills, Mapping):
        return [f"EXTENSION_SKILLS must be a mapping of skill name to entry, not {type(skills).__name__}"]
    problems: list[str] = []
    for name, spec in skills.items():
        if not isinstance(name, str):
            problems.append(f"skill name {name!r} must be a string")
            continue
        label = f"skill {name!r}"
        if not _SKILL_NAME.fullmatch(name):
            problems.append(f"{label}: the name must be lower-case letters and digits joined by single hyphens")
        if len(name) > SKILL_NAME_MAX_CHARS:
            problems.append(f"{label}: the name is longer than {SKILL_NAME_MAX_CHARS} characters")
        lowered = name.lower()
        for reserved in ("claude", "anthropic"):
            if reserved in lowered:
                problems.append(f"{label}: the name must not contain {reserved!r}")
        if not isinstance(spec, Mapping):
            problems.append(f"{label}: the entry must be a mapping with keys {', '.join(SKILL_KEYS)}")
            continue
        missing = [key for key in SKILL_KEYS if key not in spec]
        extra = sorted(
            str(key) for key in spec if key not in SKILL_KEYS and key not in SKILL_OPTIONAL_KEYS
        )
        if missing:
            problems.append(f"{label}: missing key(s) {', '.join(missing)}")
        if extra:
            problems.append(f"{label}: unknown key(s) {', '.join(extra)}")
        if "title" in spec:
            problems.extend(_skill_text_problems(f"{label} title", spec["title"], scalar_rules=True))
        if "description" in spec:
            description = spec["description"]
            problems.extend(_skill_text_problems(f"{label} description", description, scalar_rules=True))
            if isinstance(description, str) and len(description) > SKILL_DESCRIPTION_MAX_CHARS:
                problems.append(
                    f"{label} description is longer than {SKILL_DESCRIPTION_MAX_CHARS} characters"
                )
        if "prompt_doc" in spec:
            problems.extend(_skill_prompt_doc_problems(f"{label} prompt_doc", spec["prompt_doc"]))
        if "prompt_doc_template" in spec:
            problems.extend(
                _skill_template_problems(f"{label} prompt_doc_template", spec["prompt_doc_template"])
            )
        if "summary" in spec:
            summary = spec["summary"]
            if not isinstance(summary, (list, tuple)) or not 1 <= len(summary) <= SKILL_SUMMARY_MAX_LINES:
                problems.append(
                    f"{label} summary must be a list or tuple of 1 to {SKILL_SUMMARY_MAX_LINES} strings"
                )
            else:
                for index, line in enumerate(summary):
                    problems.extend(
                        _skill_text_problems(f"{label} summary[{index}]", line, scalar_rules=False)
                    )
    return problems


# ---- Declared journal migration (wave 1zyb3, change 1zxnv) -------------------
# Upgrade-only: ``upgrade_extensions.pre_docs_gate`` calls this inside its
# pre-1.15.0 journal migration gate and refuses that upgrade on any problem.

JOURNAL_PLACEHOLDERS = ("wave_id", "title", "date")
JOURNAL_TEMPLATE_MAX_CHARS = 65_536

_JOURNAL_TOKEN = re.compile(r"\{\{([^\n]*?)\}\}")
_JOURNAL_PLACEHOLDER = re.compile(r"\{\{(?:wave_id|title|date)\}\}")
_JOURNAL_ADJACENT = re.compile(r"\{\{(?:wave_id|title|date)\}\}\{\{(?:wave_id|title|date)\}\}")


def _journal_template_problems(label: str, template: object) -> list[str]:
    if not isinstance(template, str) or not template:
        return [f"{label} must be a non-empty string"]
    problems: list[str] = []
    if len(template) > JOURNAL_TEMPLATE_MAX_CHARS:
        problems.append(f"{label} is longer than {JOURNAL_TEMPLATE_MAX_CHARS} characters")
    if "\r" in template:
        problems.append(f"{label} must not contain a carriage return; write LF line endings")
    unknown = sorted({token for token in _JOURNAL_TOKEN.findall(template) if token not in JOURNAL_PLACEHOLDERS})
    if unknown:
        problems.append(
            f"{label} has unknown placeholder(s) {', '.join('{{' + t + '}}' for t in unknown)}; "
            "only {{wave_id}}, {{title}} and {{date}} are allowed"
        )
    if not any(line.strip() and not _JOURNAL_PLACEHOLDER.search(line) for line in template.split("\n")):
        problems.append(f"{label} needs at least one non-blank line without a placeholder")
    if _JOURNAL_ADJACENT.search(template):
        problems.append(f"{label} has two placeholders with no literal text between them")
    return problems


def journal_declaration_problems(templates: object = None, hook: object = None,
                                 helper_modules: object = None, *,
                                 trigger: object = None) -> list[str]:
    """Every problem with the journal migration declaration
    (``EXTENSION_JOURNAL_TEMPLATES``, ``EXTENSION_JOURNAL_PRE_MIGRATION_HOOK``
    ``EXTENSION_JOURNAL_PRE_MIGRATION_TRIGGER`` and, for the hook's module,
    ``EXTENSION_HELPER_MODULES``, each read now
    when its argument is None), one message per problem; empty means valid.
    Imports nothing: whether the hook function exists and takes one
    positional argument is checked when the upgrade loads it."""
    if templates is None:
        templates = EXTENSION_JOURNAL_TEMPLATES
    if hook is None:
        hook = EXTENSION_JOURNAL_PRE_MIGRATION_HOOK
    if helper_modules is None:
        helper_modules = EXTENSION_HELPER_MODULES
    if trigger is None:
        trigger = EXTENSION_JOURNAL_PRE_MIGRATION_TRIGGER
    problems: list[str] = []
    if not isinstance(trigger, str) or trigger not in ("legacy_cutover", "journals_present"):
        problems.append(
            "EXTENSION_JOURNAL_PRE_MIGRATION_TRIGGER must be 'legacy_cutover' or 'journals_present'"
        )
    if not isinstance(templates, (tuple, list)):
        problems.append(
            f"EXTENSION_JOURNAL_TEMPLATES must be a tuple of template strings, not {type(templates).__name__}"
        )
    else:
        for index, template in enumerate(templates):
            problems.extend(_journal_template_problems(f"journal template [{index}]", template))
    if not isinstance(hook, str):
        problems.append(
            f"EXTENSION_JOURNAL_PRE_MIGRATION_HOOK must be a 'module:function' string, not {type(hook).__name__}"
        )
    elif hook:
        label = f"journal pre-migration hook {hook!r}"
        if hook.count(":") != 1:
            problems.append(f"{label} must be exactly one 'module:function'")
        else:
            module_name, function_name = hook.split(":")
            problems.extend(_module_name_problems(f"{label} module", (module_name,), set()))
            helpers = helper_modules if isinstance(helper_modules, (tuple, list)) else ()
            if module_name not in helpers:
                problems.append(f"{label} module {module_name!r} is not declared in EXTENSION_HELPER_MODULES")
            if not function_name.isidentifier() or keyword.iskeyword(function_name):
                problems.append(f"{label} function {function_name!r} is not an identifier")
    return problems


def _legacy_claude_hook_problems() -> list[str]:
    entries = EXTENSION_LEGACY_CLAUDE_HOOK_COMMANDS
    if not isinstance(entries, tuple):
        return ["EXTENSION_LEGACY_CLAUDE_HOOK_COMMANDS must be a tuple"]
    problems = []
    for entry in entries:
        if not isinstance(entry, Mapping) or set(entry) != {"event", "command"}:
            problems.append("legacy hook entries require exactly event and command")
            continue
        event, command = entry["event"], entry["command"]
        if not isinstance(event, str) or not event.strip() or not isinstance(command, str) or not command.strip():
            problems.append("legacy hook event and command must be nonempty strings")
            continue
        if command.count("{{repo_root}}") > 1 or "{{" in command.replace("{{repo_root}}", "") or "}}" in command.replace("{{repo_root}}", ""):
            problems.append("legacy hook commands support only one {{repo_root}} placeholder")
    return problems


def legacy_claude_hook_commands(repo_root: str) -> set[tuple[str, str]]:
    """Expand the literal placeholder after shared declaration preflight."""
    problems = _legacy_claude_hook_problems()
    if problems:
        raise ExtensionDeclarationError("; ".join(problems))
    return {(entry["event"], entry["command"].replace("{{repo_root}}", repo_root))
            for entry in EXTENSION_LEGACY_CLAUDE_HOOK_COMMANDS}
