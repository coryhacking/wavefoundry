from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import replace
from datetime import datetime
from pathlib import Path

from .constants import (
    ADDITIONAL_REQUIRED_DOCS,
    WAVES_ROOT_REQUIRED_DOCS,
    FORBIDDEN_ROOT_WRAPPERS_RELOCATED,
    FORBIDDEN_ROOT_WRAPPERS_RETIRED,
    MANIFEST_REQUIRED_KEYS,
    PROMPT_SURFACE_ALIASES,
    PROMPT_SURFACE_FILES,
    WORKFLOW_REQUIRED_KEYS,
)
from .docs_constants_validators import lint_tool_contract, read_tool_contract
from .helpers import read_doc_text, doc_entry_is_regular, load_json, read_record_text, record_entry_is_regular, resolve_record_roots
from record_paths import validate_record_layout
import vocabulary_profile as _vocab  # lifecycle prompt names (wave 1zyb4)
from review_policy import (
    REVIEW_POLICY_OBLIGATION_ANCHORS,
    REVIEW_POLICY_SURFACE_MARKER_BEGIN,
    RETIRED_LIFECYCLE_TOKENS,
    TOOL_CONTRACT,
    TOOL_CONTRACT_PATHS,
    UPGRADE_POLICY_MARKER_BEGIN,
    ProjectLanesConfigError,
    normalize_wave_review_policy,
    normalize_phase_gates,
    project_required_review_lanes,
    review_policy_carriers,
    serialization_point_paths,
    SCAFFOLD_DOCS,
)


def check_scaffold_declares_nothing(root: Path, only: set[Path] | None = None) -> list[str]:
    """A document meant to be COPIED must declare no review targets.

    Field report from a 1.15.5 upgrade: a target repository's
    `plan-template.md` carried an unfenced example under the
    `**Review targets (repo-relative paths):**` marker, so the scaffold itself
    declared `path/to/file.swift` and `docs/specs/`. Every plan created from it
    was born in declared mode, silently losing two required review lanes and
    gaining one from a path its author never chose.

    Wavefoundry itself was never affected, and that is exactly the problem the
    rule exists to solve: this repository is clean only because a test in ITS
    OWN suite pins the property. A target repository does not run that suite.
    What it gets is prose instruction in seed 160 telling the upgrade agent to
    fence its example — instruction the downstream repository received and
    followed, and still shipped a declaring template. Prose is not a gate.

    Extraction is DELEGATED to `serialization_point_paths`, never
    re-implemented. A second extractor would drift from the evaluator and pass
    a template the evaluator reads as declaring, recreating the same silent gap
    one layer up. The check therefore consumes parser OUTPUT only and never
    scans raw text: real scaffolds legitimately MENTION example paths in prose,
    and a text scan would fail them.

    Scope is the scaffold set alone. The upgrade can safely repair a scaffold,
    because every declaration in one is by definition an example; it cannot
    safely rewrite authored content, and a closed wave's history is not
    rewritable at all. Blocking anything the upgrade cannot repair would strand
    the repository at the docs gate, so nothing outside the set is examined.
    """

    failures: list[str] = []
    for rel in SCAFFOLD_DOCS:
        path = root / rel
        # Wave 200xy (200v1): the scaffolds lie under the plans root, so each is
        # a record document: probed with ``lstat`` (a link or special file is
        # recorded once in the refusal registry) and read through the
        # member-doc rule.
        if only is not None and path not in only:
            continue
        if not record_entry_is_regular(root, path):
            continue
        text = read_record_text(root, path)
        if text is None:
            continue
        declared = serialization_point_paths(text)
        if declared:
            named = ", ".join(f"`{target}`" for target in declared)
            # No "ERROR: " prefix here: `cli._emit` adds one, and every sibling
            # validator in this module returns a bare message. Self-prefixing
            # renders as `ERROR: ERROR: …` to the operator.
            failures.append(
                f"{rel}: scaffold declares review targets ({named}). "
                "A template is copied, so its declarations become every new "
                "spec's declarations, silently replacing the lanes its "
                "author would otherwise get. Put the example inside a fenced "
                "block — fenced regions declare nothing."
            )
    return failures


def _check_lifecycle_id_policy(data: dict) -> list[str]:
    failures: list[str] = []
    policy = data.get("lifecycle_id_policy")
    if policy is None:
        return failures
    if not isinstance(policy, dict):
        return ["docs/workflow-config.json: `lifecycle_id_policy` must be an object"]
    epoch_raw = policy.get("epoch_utc")
    if epoch_raw is not None:
        if not isinstance(epoch_raw, str) or not epoch_raw.strip():
            failures.append("docs/workflow-config.json: lifecycle_id_policy.epoch_utc must be a non-empty UTC ISO-8601 string")
        else:
            text = epoch_raw.strip()
            if text.endswith("Z"):
                text = text[:-1] + "+00:00"
            try:
                dt = datetime.fromisoformat(text)
            except ValueError:
                failures.append("docs/workflow-config.json: lifecycle_id_policy.epoch_utc must be a valid UTC ISO-8601 timestamp")
            else:
                if dt.tzinfo is None:
                    failures.append("docs/workflow-config.json: lifecycle_id_policy.epoch_utc must include a timezone (use `Z` for UTC)")
    hour_offset = policy.get("hour_offset", 0)
    if isinstance(hour_offset, bool) or not isinstance(hour_offset, int):
        failures.append("docs/workflow-config.json: lifecycle_id_policy.hour_offset must be a non-negative integer")
    elif hour_offset < 0:
        failures.append("docs/workflow-config.json: lifecycle_id_policy.hour_offset must be non-negative")
    # prefix_width 5 is the MINIMUM display width: scheme v2 never wraps, so IDs
    # may widen to 6 chars at the ~40-year overflow horizon. The config value
    # stays pinned at 5 (it names the standard width, not a hard cap).
    width = policy.get("prefix_width")
    if width is not None and width != 5:
        failures.append(
            "docs/workflow-config.json: lifecycle_id_policy.prefix_width must be 5 when set "
            "(minimum display width; IDs may widen to 6 chars at the scheme-v2 overflow horizon)"
        )
    # v2 keys — mirror lifecycle_id.load_lifecycle_policy's strict rules so
    # docs-lint catches a hand-edited malformed v2 block before a mint does.
    scheme = policy.get("scheme_version")
    if scheme is not None and scheme not in ("v1", "v2"):
        failures.append("docs/workflow-config.json: lifecycle_id_policy.scheme_version must be 'v1' or 'v2' when set")
    offset = policy.get("offset")
    if scheme == "v2":
        if isinstance(offset, bool) or not isinstance(offset, int):
            failures.append("docs/workflow-config.json: lifecycle_id_policy.offset must be an integer when scheme_version is 'v2'")
        elif offset < 36 ** 3:
            failures.append("docs/workflow-config.json: lifecycle_id_policy.offset must be >= 36^3 (46656) when scheme_version is 'v2'")
        if not (isinstance(epoch_raw, str) and epoch_raw.strip()):
            failures.append("docs/workflow-config.json: lifecycle_id_policy.epoch_utc is required when scheme_version is 'v2'")
        node_bits = policy.get("node_bits")
        if node_bits not in (None, 0):
            failures.append(
                "docs/workflow-config.json: lifecycle_id_policy.node_bits is reserved and must be 0 when set "
                "(unset = full 12-bit hash entropy)"
            )
        project_seed = policy.get("project_seed")
        if project_seed is not None and (not isinstance(project_seed, str) or not project_seed.strip()):
            failures.append("docs/workflow-config.json: lifecycle_id_policy.project_seed must be a non-empty string when set")
    return failures


# Wave 1p35d (1p35n / 1p35p enterprise-deployment hardening): directories
# `docs-lint` excludes from "checked in" classification. Named, frozen, single
# source of truth so the exclusion list is discoverable.
#
# Membership rationale: each entry is a transient cache or build artifact that
# is already excluded by `.gitignore` by ecosystem convention. Duplicating that
# exclusion in lint produced a recurring blocker for the MCP server flow (which
# generates pycache on every Python import) and would produce the same blocker
# for every Python tool that writes a cache dir (pytest, mypy, ruff, tox,
# coverage).
#
# Operator-visible documentation lives at
# `.wavefoundry/framework/docs/lint-exclusions.md` — keep that doc and this constant
# in sync.
LINT_EXCLUDED_TRANSIENT_DIRS: frozenset[str] = frozenset({
    "__pycache__",      # Python bytecode cache
    ".pytest_cache",    # pytest run cache
    ".mypy_cache",      # mypy type-check cache
    ".ruff_cache",      # ruff lint cache
    ".tox",             # tox virtualenv cache
    ".coverage",        # coverage.py data file (technically a file, listed for parity)
})


def check_pycache(root: Path) -> list[str]:
    """Always returns an empty list.

    `__pycache__` is in `LINT_EXCLUDED_TRANSIENT_DIRS`: lint defers to `.gitignore`
    as the source of truth for "should not be checked in" for this pattern. The
    function is retained as a stable callable so callers and tests don't need to
    change shape if the exclusion list ever expands and we want per-pattern checks
    again.
    """
    return []


def check_forbidden_root_wrappers(root: Path) -> list[str]:
    """Flag legacy binary wrapper files that must not exist at the repository root."""
    failures: list[str] = []
    for name in FORBIDDEN_ROOT_WRAPPERS_RETIRED:
        if (root / name).exists():
            failures.append(
                f"{name}: retired root wrapper must be removed (no replacement)"
            )
    for name in FORBIDDEN_ROOT_WRAPPERS_RELOCATED:
        if (root / name).exists():
            failures.append(
                f"{name}: root wrapper must be removed — use .wavefoundry/bin/{name} instead"
            )
    return failures


_SEED_PREFIX_RE = __import__("re").compile(r"^(\d{3})-")


def check_seed_prefix_uniqueness(root: Path) -> list[str]:
    """Fail when two framework seeds share a numeric prefix.

    The seed prefix convention treats `NNN-` as a unique key referenced from
    seed prose, consumer code, and operator docs. When two seeds ship under
    the same prefix, references like ``seed-NNN`` resolve ambiguously. Wave
    1p3dk / 1p3dm (field feedback 2026-06-04) converts the prefix
    from a soft convention to an enforced unique key.
    """
    failures: list[str] = []
    seeds_dir = root / ".wavefoundry" / "framework" / "seeds"
    if not seeds_dir.is_dir():
        return failures
    by_prefix: dict[str, list[str]] = {}
    for path in sorted(seeds_dir.glob("*.md")):
        match = _SEED_PREFIX_RE.match(path.name)
        if not match:
            continue
        by_prefix.setdefault(match.group(1), []).append(path.name)
    for prefix, names in by_prefix.items():
        if len(names) > 1:
            joined = " and ".join(f"`{n}`" for n in names)
            failures.append(
                f"seed prefix collision: `{prefix}-` shared by {joined}"
            )
    return failures


def check_required_files(root: Path) -> list[str]:
    failures: list[str] = []
    roots = resolve_record_roots(root, failures)
    if roots is None:
        return failures  # invalid record layout: fail closed, never probe a guessed root
    init_or_upgrade_started = any(
        (root / candidate).exists()
        for candidate in (
            "docs/prompts/install-wavefoundry.prompt.md",
            "docs/prompts/upgrade-wavefoundry.prompt.md",
            "docs/prompts/prompt-surface-manifest.json",
            roots.waves_rel,
            "docs/agents/journals",
            "docs/agents/personas",
        )
    )
    waves_root_docs = tuple(f"{roots.waves_rel}/{name}" for name in WAVES_ROOT_REQUIRED_DOCS)
    prompt_files = PROMPT_SURFACE_FILES
    if _vocab.custom_planning_vocabulary():
        manifest, error = load_json(root / "docs/prompts/prompt-surface-manifest.json")
        if not error and isinstance(manifest, dict):
            try:
                names = _vocab.repository_prompt_names(manifest)
            except ValueError as exc:
                failures.append(f"docs/prompts/prompt-surface-manifest.json: {exc}")
            else:
                configured = {
                    f"docs/prompts/{row['slug']}.prompt.md": f"docs/prompts/{names[key]['slug']}.prompt.md"
                    for key, row in _vocab.PROMPT_NAMES.items()
                }
                prompt_files = tuple(configured.get(path, path) for path in prompt_files)
    for relative in (*prompt_files, *ADDITIONAL_REQUIRED_DOCS, *waves_root_docs):
        path = root / relative
        if not path.exists():
            failures.append(f"{relative}: missing required Wavefoundry file")
    if init_or_upgrade_started:
        for required in (
            "docs/prompts/install-wavefoundry.prompt.md",
            "docs/prompts/upgrade-wavefoundry.prompt.md",
        ):
            if not (root / required).exists():
                failures.append(f"{required}: missing required Wavefoundry file")
    return failures


_PROMPT_EXTENSION_EXEMPT = frozenset({"index.md", "README.md"})


def check_prompt_file_extensions(root: Path) -> list[str]:
    """Flag plain .md files under docs/prompts/ that should use the .prompt.md extension.

    Exempt by filename (at any depth): index.md, README.md — these are navigation/catalog
    docs, not runnable prompts. All other .md files under docs/prompts/ must use .prompt.md.
    Only fires when docs/prompts/ exists — skips repos that haven't seeded the prompt surface.
    """
    prompts_dir = root / "docs" / "prompts"
    if not prompts_dir.exists():
        return []
    failures: list[str] = []
    for path in prompts_dir.rglob("*.md"):
        if path.name in _PROMPT_EXTENSION_EXEMPT:
            continue
        if not path.name.endswith(".prompt.md"):
            rel = path.relative_to(root).as_posix()
            failures.append(
                f"{rel}: runnable prompt file must use .prompt.md extension"
                f" (rename to {path.stem}.prompt.md)"
            )
    return failures


def inert_record_layout_findings(root: Path) -> list[str]:
    """Wave 1yyoj: configuration keys that look like the record layout but are inert.

    Record roots are the `record_paths` module constants (ADR 1yb8v); nothing
    reads these keys. Findings are routed as the advisory sensor
    `inert_record_layout_config` by the lint CLI; this never rewrites config.
    """
    path = root / "docs/workflow-config.json"
    if not path.exists():
        return []
    data, error = load_json(path)
    if error or not isinstance(data, dict):
        return []
    hint = (
        "has no effect; record roots are the constants in "
        ".wavefoundry/framework/scripts/record_paths.py (ADR 1yb8v), so remove the key"
    )
    findings: list[str] = []
    if "record_layout" in data:
        findings.append(f"docs/workflow-config.json: `record_layout` {hint}")
    for section in ("wave_implement", "wave_execution"):
        block = data.get(section)
        if isinstance(block, dict) and "wave_root" in block:
            findings.append(f"docs/workflow-config.json: `{section}.wave_root` {hint}")
    return findings


def check_workflow_config(root: Path) -> list[str]:
    path = root / "docs/workflow-config.json"
    if not path.exists():
        return []
    data, error = load_json(path)
    if error:
        return [f"docs/workflow-config.json: unreadable or invalid JSON ({error})"]
    assert data is not None
    policy_failures = _check_lifecycle_id_policy(data)
    # Wave 1y0gz: the record layout (the `record_paths` constants applied to this root) is
    # validated fail-closed here; every root-aware validator returns the same
    # `record_layout_invalid:` code and scans nothing when it is invalid.
    policy_failures.extend(validate_record_layout(root))
    if "wave_review" in data:
        _normalized_review, review_errors = normalize_wave_review_policy(
            data.get("wave_review")
        )
        policy_failures.extend(
            f"docs/workflow-config.json: {error}" for error in review_errors
        )

    _phase_gates, phase_errors = normalize_phase_gates(data)
    policy_failures.extend(f"docs/workflow-config.json: {error}" for error in phase_errors)
    # Wave 1zlu1 (1zlu4): a present, non-list `required_review_lanes` is a
    # config error, never an empty roster.
    try:
        project_required_review_lanes(data)
    except ProjectLanesConfigError as exc:
        policy_failures.append(str(exc))
    if "honest_account_check" in data and not isinstance(data["honest_account_check"], bool):
        policy_failures.append(
            "docs/workflow-config.json: `honest_account_check` must be a boolean (true or false)"
        )

    # Wave 1p337 (1p336): `WORKFLOW_REQUIRED_KEYS` entries are either strings (single
    # canonical key) or tuples (alias groups where any one key satisfies the requirement).
    # Tuple form is the back-compat affordance for seed-prose renames.
    def _requirement_satisfied(req) -> bool:
        if isinstance(req, tuple):
            return any(k in data for k in req)
        return req in data

    def _requirement_label(req) -> str:
        if isinstance(req, tuple):
            primary, *legacy = req
            if legacy:
                legacy_str = " or legacy " + " / ".join(f"`{k}`" for k in legacy)
                return f"`{primary}`{legacy_str}"
            return f"`{primary}`"
        return f"`{req}`"

    if any(_requirement_satisfied(req) for req in WORKFLOW_REQUIRED_KEYS):
        failures: list[str] = []
        for req in WORKFLOW_REQUIRED_KEYS:
            if not _requirement_satisfied(req):
                failures.append(f"docs/workflow-config.json: missing {_requirement_label(req)} section")
        return policy_failures + failures

    legacy_compatible_keys = {
        "lifecycle_mode",
        "top_level_modules",
        "spec_package_roots",
        "agent_platform_generation",
        "agent_invocation_policy",
    }
    if legacy_compatible_keys.intersection(data.keys()):
        return policy_failures

    failures = []
    for req in WORKFLOW_REQUIRED_KEYS:
        if not _requirement_satisfied(req):
            failures.append(f"docs/workflow-config.json: missing {_requirement_label(req)} section")
    return policy_failures + failures


def check_review_policy_carriers(root: Path) -> list[str]:
    """Validate the existing carrier family through its production registry."""

    failures: list[str] = []
    policy_surface_active = any(
        REVIEW_POLICY_SURFACE_MARKER_BEGIN in (read_doc_text(root, path) or "")
        for path in (
            root / _vocab.prompt_doc("prepare-wave"),
            root / _vocab.prompt_doc("review-wave"),
            root / _vocab.prompt_doc("close-wave"),
        )
        if doc_entry_is_regular(root, path)
    )
    carriers = (
        review_policy_carriers()
        if policy_surface_active
        else review_policy_carriers("lifecycle_reconciler")
    )
    contract = lint_tool_contract(root, failures) if policy_surface_active else None
    for carrier in carriers:
        if carrier.destination in TOOL_CONTRACT_PATHS:
            if not contract or carrier.destination != TOOL_CONTRACT:
                continue
            carrier = replace(carrier, destination=contract)
            text = read_tool_contract(root, contract, failures)
            if text is None:
                continue
        else:
            path = root / carrier.destination
            paths = (
                sorted(item for item in path.rglob("*.md") if doc_entry_is_regular(root, item))
                if path.is_dir()
                else [path] if doc_entry_is_regular(root, path) else []
            )
            if not paths:
                continue
            try:
                texts = [read_doc_text(root, item) for item in paths]
                if any(text is None for text in texts):
                    continue
                text = "\n".join(texts)
            except (OSError, UnicodeError) as exc:
                failures.append(f"{carrier.destination}: review-policy carrier unreadable ({exc})")
                continue
        lowered = text.lower()
        if carrier.owner == "lifecycle_reconciler":
            matches = [token for token in RETIRED_LIFECYCLE_TOKENS if token in lowered]
            if matches:
                failures.append(
                    f"{carrier.destination}: retired review-lifecycle prose remains: {matches[0]}"
                )
        for obligation in carrier.obligations:
            anchors = REVIEW_POLICY_OBLIGATION_ANCHORS.get(obligation, ())
            if not anchors or not any(anchor in lowered for anchor in anchors):
                repair = ""
                if carrier.destination == "docs/references/project-overview.md" and obligation == "policy":
                    repair = (
                        f". Include one of {', '.join(repr(anchor) for anchor in anchors)} "
                        "or run `wf render-surfaces` to restore the managed section."
                    )
                failures.append(
                    f"{carrier.destination}: registered review-policy obligation "
                    f"is missing: {obligation}{repair}"
                )
        if (
            carrier.destination == "docs/prompts/upgrade-wavefoundry.prompt.md"
            and (root / "docs/workflow-config.json").is_file()
        ):
            data, error = load_json(root / "docs/workflow-config.json")
            explicit_policy = bool(
                error is None
                and isinstance(data, dict)
                and isinstance(data.get("wave_review"), dict)
                and "delivery_mode" in data["wave_review"]
            )
            if explicit_policy and UPGRADE_POLICY_MARKER_BEGIN not in text:
                failures.append(
                    f"{carrier.destination}: missing registered review-policy/bridge recovery region"
                )
    return list(dict.fromkeys(failures))


def _check_marker_family_parity(
    root: Path,
    only: set[Path] | None,
    *,
    family: str,
    reconciler: str,
    marker_begin: str,
    marker_end: str,
    upsert: Callable[[str, str], str | None],
    entries: Iterable[tuple[str, str]],
    tool_contract: str | None = None,
) -> list[str]:
    """The one disposition every rendered-content marker family gets.

    Factored out by ``1v4mt`` because the two families had already drifted:
    ``wavefoundry:review-policy`` was gated and ``wave:executable-review-evidence``
    was not, so a half-paired marker in four reviewer role docs survived a full
    upgrade cycle downstream while ``docs-lint`` reported ok. A second copy of
    these rules is how that happens, so both families now call this. Dispositions
    are deliberate:

    - missing file: skipped (presence stays the existing checks' business);
    - file exists with NEITHER marker: skipped (an unadopted carrier; base
      lint fixtures legitimately hold this state);
    - a single or malformed marker pair: FAILURE (the reconcilers
      warn-and-skip there; a gate must not);
    - a well-formed region differing from the block: FAILURE whichever side
      drifted (block edited without re-render, or a hand-edit inside the
      region).

    ``upsert`` must be the RENDERER'S OWN region helper, never a second
    implementation of the region shape: ``1us4q``'s guard died of exactly that
    parallel reimplementation. ``entries`` supplies ``(destination, block)``
    pairs already filtered to renderer-owned rows.
    """

    from render_agent_surfaces import _contained_review_carrier_path

    only_resolved = (
        {path.resolve() for path in only} if only is not None else None
    )
    failures: list[str] = []
    for destination, block in entries:
        try:
            path = _contained_review_carrier_path(root, destination)
        except RuntimeError as exc:
            # Change 21ayx: a read-only gate reports a refused destination
            # (dangling link, .git target, escaping link) instead of raising.
            failures.append(f"{destination}: {family} carrier refused ({exc})")
            continue
        if destination != tool_contract and not path.is_file():
            continue
        if only_resolved is not None and path.resolve() not in only_resolved:
            continue
        if destination == tool_contract:
            text = read_tool_contract(root, destination, failures)
            if text is None:
                continue
        else:
            try:
                with path.open("r", encoding="utf-8", newline="") as handle:
                    text = handle.read()
            except (OSError, UnicodeError) as exc:
                failures.append(f"{destination}: {family} carrier unreadable ({exc})")
                continue
        has_begin = marker_begin in text
        has_end = marker_end in text
        if not has_begin and not has_end:
            continue
        updated = upsert(text, block)
        if updated is None:
            missing = (
                "begin marker missing"
                if has_end and not has_begin
                else "end marker missing"
                if has_begin and not has_end
                # Both present and still rejected: duplicated, or end before
                # begin. The region regex is anchored, so order counts.
                else "unbalanced, duplicated, or out of order"
            )
            failures.append(
                f"{destination}: {family} markers are malformed "
                f"({missing}); repair the markers, then run "
                f"{reconciler} to re-render the region"
            )
        elif updated != text:
            failures.append(
                f"{destination}: rendered {family} region differs "
                f"from its registered block source; run "
                f"{reconciler} to re-render it"
            )
    # A registry legitimately holds more than one renderer row per
    # destination; one destination reports once.
    return list(dict.fromkeys(failures))


def check_review_policy_carrier_parity(
    root: Path, only: set[Path] | None = None
) -> list[str]:
    """1v1c5: a rendered review-policy region must equal its block source.

    Nothing else compares this family's content: the carrier check above tests
    marker presence and obligation anchors, and the renderer test counts
    markers. Dispositions and their rationale live on
    ``_check_marker_family_parity``.
    """

    from render_agent_surfaces import _upsert_review_policy_region
    from review_policy import (
        REVIEW_POLICY_CARRIER_REGISTRY,
        REVIEW_POLICY_SURFACE_BLOCKS,
        REVIEW_POLICY_SURFACE_MARKER_END,
    )

    # `.get() is not None`, not a membership test: the pre-1v4mt code skipped a
    # registry row whose block VALUE was None, and a membership test would
    # instead hand None to the upsert helper.
    entries = [
        (carrier.destination, block)
        for carrier in REVIEW_POLICY_CARRIER_REGISTRY
        if carrier.owner == "renderer" and carrier.destination not in TOOL_CONTRACT_PATHS
        and (block := REVIEW_POLICY_SURFACE_BLOCKS.get(carrier.destination))
        is not None
    ]
    failures: list[str] = []
    contract = lint_tool_contract(root, failures)
    if contract and (block := REVIEW_POLICY_SURFACE_BLOCKS.get(TOOL_CONTRACT)) is not None:
        entries.append((contract, block))
    return failures + _check_marker_family_parity(
        root,
        only,
        family="review-policy",
        reconciler="reconcile_review_policy_surfaces",
        marker_begin=REVIEW_POLICY_SURFACE_MARKER_BEGIN,
        marker_end=REVIEW_POLICY_SURFACE_MARKER_END,
        upsert=_upsert_review_policy_region,
        entries=entries,
        tool_contract=contract,
    )


def check_review_protocol_carrier_parity(
    root: Path, only: set[Path] | None = None
) -> list[str]:
    """1v4mt: the SECOND rendered marker family gets the same disposition.

    ``wave:executable-review-evidence`` is rendered into every reviewer role
    doc by ``reconcile_review_protocol_surfaces``, which warns on stderr and
    skips when the markers are malformed. That is right for a reconciler and
    wrong for a gate: downstream, a broken begin marker left four role docs
    half-paired across releases 1.13.0 through 1.16.1, receiving no protocol
    updates, while the docs gate passed every run.

    The carrier set is resolved through ``review_protocol_carriers(root)`` so
    natively enabled wrappers (``.claude/agents/**``, ``.codex/skills/**``) are
    covered exactly when the renderer owns them, and blocks come from
    ``_carrier_protocol_block`` so destination-specific obligations are not
    re-derived here.
    """

    from render_agent_surfaces import (
        REVIEW_PROTOCOL_MARKER_BEGIN,
        REVIEW_PROTOCOL_MARKER_END,
        _carrier_protocol_block,
        _upsert_review_protocol_region,
        review_protocol_carriers,
    )

    entries = [
        (carrier.destination, _carrier_protocol_block(carrier))
        for carrier in review_protocol_carriers(root)
    ]
    return _check_marker_family_parity(
        root,
        only,
        family="review-protocol",
        reconciler="reconcile_review_protocol_surfaces",
        marker_begin=REVIEW_PROTOCOL_MARKER_BEGIN,
        marker_end=REVIEW_PROTOCOL_MARKER_END,
        upsert=_upsert_review_protocol_region,
        entries=entries,
    )


def check_prompt_name_migration(root: Path) -> list[str]:
    """A pending prompt-name migration (wave 1zyb4, change 1zxnw): the
    manifest's applied names (``prompt_names``; absent means the defaults)
    differ from the vocabulary profile's. Silent under the default profile with
    no ``prompt_names`` key, and when the manifest is absent or unreadable
    (``check_required_files`` and ``check_prompt_surface_manifest`` report it)."""
    path = root / "docs/prompts/prompt-surface-manifest.json"
    if not path.is_file():
        return []
    data, error = load_json(path)
    if error or not isinstance(data, dict):
        return []
    try:
        names = _vocab.repository_prompt_names(data)
        with _vocab.using_prompt_names(names):
            pending = _vocab.pending_prompt_name_keys(
                data.get("prompt_names"), _vocab.registered_prompt_docs(data)
            )
    except ValueError as exc:
        return [f"docs/prompts/prompt-surface-manifest.json: invalid `prompt_names` ({exc})"]
    if not pending:
        return []
    return [
        "docs/prompts/prompt-surface-manifest.json: lifecycle prompt-name migration pending for "
        + ", ".join(f"`{key}` (to `docs/prompts/{names[key]['slug']}.prompt.md`)" for key in pending)
        + "; the applied names differ from the vocabulary profile's. Run `wf render-surfaces` "
        "to move the prompts and record `prompt_names`."
    ]


def check_prompt_surface_manifest(root: Path) -> list[str]:
    path = root / "docs/prompts/prompt-surface-manifest.json"
    if not path.exists():
        return []
    data, error = load_json(path)
    if error:
        return [f"docs/prompts/prompt-surface-manifest.json: unreadable or invalid JSON ({error})"]
    if not isinstance(data, dict):
        return ["docs/prompts/prompt-surface-manifest.json: expected an object"]
    failures: list[str] = []
    from render_agent_surfaces import preflight_prompt_manifest
    try:
        with _vocab.using_prompt_names(_vocab.repository_prompt_names(data)):
            preflight_prompt_manifest(root, data)
    except (ValueError, RuntimeError) as exc:
        failures.append("docs/prompts/prompt-surface-manifest.json: compare and reconcile conflicting "
                        f"registrations or files before running `wf render-surfaces`: {exc}")
    if "public_prompts" in data:
        failures.append("docs/prompts/prompt-surface-manifest.json: legacy public_prompts registrations. "
                        "Resolve any conflicts first, then run `wf render-surfaces`.")
    for key in MANIFEST_REQUIRED_KEYS:
        if key not in data:
            failures.append(f"docs/prompts/prompt-surface-manifest.json: missing `{key}`")
    return failures
