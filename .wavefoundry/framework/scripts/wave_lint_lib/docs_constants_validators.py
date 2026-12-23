"""Docs-vs-code constants lint (wave 1seax / 1seau).

Declarative checks binding DOCUMENTED facts to their owning code constants so
drifted claims fail the docs gate instead of waiting for the next external
review. Two sources feed the checks:

* the canonical ``public_contract`` module (vocabularies) — imported directly
  (tiny, side-effect-free);
* module-owned scalar constants (model names, format versions) — extracted by
  targeted AST parse of the OWNING module source, never by importing the heavy
  module and never by regex over scattered literals.

Also home to the scaffolding-integrity rules (1seau AC-5): admitted
specs must carry a truthful ``Wave:`` reference, and wave records must not use
unbracketed pre-approval signoff phrasing. Both rules scope to NON-closed
waves — closed waves are history.
"""
from __future__ import annotations

import ast
import json
import os
import re
import stat
from pathlib import Path

from .helpers import read_record_text, record_entry_is_regular, resolve_record_roots
from review_policy import TOOL_CONTRACT, TOOL_CONTRACT_PATHS, active_tool_contract
import record_paths  # errno cause label (wave 1zrak, 1zu4y)
import vocabulary_profile as _vocab  # record markers are vocabulary (wave 1z8mm)

_SCRIPTS_DIR = Path(__file__).resolve().parents[1]


def _module_constant(rel_script: str, name: str) -> str | None:
    """AST-extract a top-level string-constant assignment from a script."""
    path = _SCRIPTS_DIR / rel_script
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except (OSError, SyntaxError):
        return None
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == name:
                    if isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
                        return node.value.value
    return None


def _public_contract():
    import sys
    if str(_SCRIPTS_DIR) not in sys.path:
        sys.path.insert(0, str(_SCRIPTS_DIR))
    import public_contract
    return public_contract


# Framework-source-only claim table: (doc rel path, human label, capture regex,
# expected-value callable). The regex's group(1) must equal the expected value.
# A missing claim is itself a failure: the refreshed docs carry these facts in
# a stable, checkable form, and silently dropping one is drift too.
def _claims(tool_contract=TOOL_CONTRACT):
    pc = _public_contract()
    return (
        (
            tool_contract,
            "configured_gates outcomes",
            re.compile(r"configured_gates outcomes: `([^`]+)`"),
            lambda: "/".join(pc.CONFIGURED_GATE_OUTCOMES),
        ),
        (
            "docs/architecture/performance-budget.md",
            "docs embedding model",
            re.compile(r"docs embedding model `([^`]+)`"),
            lambda: _module_constant("indexer.py", "DOCS_MODEL"),
        ),
        (
            "docs/architecture/performance-budget.md",
            "code embedding model",
            re.compile(r"code embedding model `([^`]+)`"),
            lambda: _module_constant("indexer.py", "CODE_MODEL"),
        ),
        (
            "docs/architecture/performance-budget.md",
            "reranker model",
            re.compile(r"reranker model `([^`]+)`"),
            lambda: _module_constant("indexer.py", "RERANKER_MODEL"),
        ),
        (
            "docs/RELIABILITY.md",
            "index_build content values",
            re.compile(r"index_build content values: `([^`]+)`"),
            lambda: "/".join(pc.INDEX_BUILD_CONTENT_VALUES),
        ),
        (
            "docs/RELIABILITY.md",
            "index_freshness states",
            re.compile(r"index_freshness states: `([^`]+)`"),
            lambda: "/".join(pc.INDEX_FRESHNESS_STATES),
        ),
        (
            "docs/RELIABILITY.md",
            "state-store schema version",
            re.compile(r"state-store schema version `([^`]+)`"),
            lambda: _module_constant("index_state_store.py", "STATE_STORE_SCHEMA_VERSION"),
        ),
        (
            "docs/RELIABILITY.md",
            "graph builder version",
            re.compile(r"graph builder version `([^`]+)`"),
            lambda: _module_constant("graph_indexer.py", "GRAPH_BUILDER_VERSION"),
        ),
        (
            "docs/architecture/performance-budget.md",
            "chunker version",
            re.compile(r"chunker version `([^`]+)`"),
            lambda: _module_constant("chunker.py", "CHUNKER_VERSION"),
        ),
    )


def docs_lint_input_unreadable(rel: str, exc: OSError) -> str:
    """Wave 1zrak (1zu4y): the blocking failure for a docs-lint input that
    cannot be inspected or read. A bare string (``cli._emit`` adds the
    ``ERROR: `` prefix), path-free: the repository-relative path and the
    exception class with its errno name, never ``strerror``."""
    cause = record_paths._cause_label(exc)
    return (
        f"docs_lint_input_unreadable: {rel}: cannot be inspected ({cause}); "
        f"restore read access to {rel}, then re-run docs-lint"
    )


def lint_tool_contract(root: Path, failures: list[str]) -> str | None:
    """Keep discovery failures on the same diagnostic path as claim reads."""
    try:
        return active_tool_contract(root)
    except OSError as exc:
        # A failed listing names the collection, before we know its page.
        # Preserve the established claim path for either collection root.
        rel = "docs"
        if exc.filename:
            path = Path(os.fsdecode(exc.filename))
            if path.is_relative_to(root / "docs") and ".." not in path.parts:
                rel = path.relative_to(root).as_posix()
                for default in TOOL_CONTRACT_PATHS:
                    if path == (root / default).parent:
                        rel = default
                        break
        failures.append(docs_lint_input_unreadable(rel, exc))
    except (ValueError, RuntimeError) as exc:
        failures.append(f"Cannot resolve MCP tool contract: {exc}")
    return None


def read_tool_contract(root: Path, rel: str, failures: list[str]) -> str | None:
    """Recheck the lexical path at open, preserving newlines for marker parity."""
    from contained_files import DEFAULT_MAX_BYTES, read_contained_bytes

    try:
        return read_contained_bytes(
            root, rel, max_bytes=DEFAULT_MAX_BYTES, follow_links=False
        ).decode("utf-8")
    except OSError as exc:
        failures.append(docs_lint_input_unreadable(rel, exc))
    except UnicodeError as exc:
        failures.append(f"{rel}: MCP tool contract unreadable ({exc})")
    return None


def input_lstat(path: Path, rel: str, failures: list[str]):
    """``os.lstat`` under the errno rule (wave 1zrak, 1zu4y): the stat result,
    or ``None`` when absent (``FileNotFoundError``/``NotADirectoryError``). Any
    other ``OSError`` appends :func:`docs_lint_input_unreadable` to
    ``failures`` and returns ``None``; Python 3.14 ``pathlib`` predicates
    would read it as absent and let lint pass."""
    try:
        return os.lstat(path)
    except (FileNotFoundError, NotADirectoryError):
        return None
    except OSError as exc:
        failures.append(docs_lint_input_unreadable(rel, exc))
        return None


def _framework_internal_constants_enabled(root: Path) -> tuple[bool, list[str]]:
    """Read the source repository's explicit docs-lint opt-in."""
    rel = "docs/workflow-config.json"
    path = root / rel
    failures: list[str] = []
    if input_lstat(path, rel, failures) is None:
        return False, failures
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        return False, [docs_lint_input_unreadable(rel, exc)]
    try:
        data, error = json.loads(raw), None
    except Exception as exc:  # the same breadth as ``load_json``
        data, error = None, str(exc)
    if error:
        return False, [f"ERROR: {rel}: unreadable or invalid JSON ({error})"]
    if not isinstance(data, dict):
        return False, [f"ERROR: {rel}: configuration must be an object"]
    docs_lint = data.get("docs_lint", {})
    if not isinstance(docs_lint, dict):
        return False, [f"ERROR: {rel}: docs_lint must be an object"]
    enabled = docs_lint.get("framework_internal_constants", False)
    if not isinstance(enabled, bool):
        return False, [
            f"ERROR: {rel}: docs_lint.framework_internal_constants must be a boolean"
        ]
    return enabled, []


def check_docs_constants(root: Path) -> list[str]:
    """Assert documented facts match their owning code constants."""
    enabled, failures = _framework_internal_constants_enabled(root)
    tool_contract = lint_tool_contract(root, failures) if enabled else None
    for rel, label, pattern, expected_fn in (_claims(tool_contract) if enabled else ()):
        if rel is None:
            continue
        doc = root / rel
        # Wave 1zrak (1zu4y): presence under the errno rule (``os.stat``,
        # following links as ``is_file()`` did); an uninspectable or unreadable
        # claims doc is a blocking failure, not a silent skip.
        try:
            if not stat.S_ISREG(os.stat(doc).st_mode):
                if rel == tool_contract:
                    failures.append(f"{rel}: expected a regular MCP tool contract")
                continue
        except (FileNotFoundError, NotADirectoryError) as exc:
            if rel == tool_contract:  # Already discovered, then disappeared.
                failures.append(docs_lint_input_unreadable(rel, exc))
            continue
        except OSError as exc:
            failures.append(docs_lint_input_unreadable(rel, exc))
            continue
        if rel == tool_contract:
            text = read_tool_contract(root, rel, failures)
            if text is None:
                continue
        else:
            try:
                text = doc.read_text(encoding="utf-8")
            except OSError as exc:
                failures.append(docs_lint_input_unreadable(rel, exc))
                continue
        expected = expected_fn()
        if expected is None:
            failures.append(
                f"ERROR: {rel}: docs-constants check cannot resolve the code constant "
                f"for '{label}' — the owning module's constant moved or was renamed; "
                "update wave_lint_lib/docs_constants_validators.py"
            )
            continue
        m = pattern.search(text)
        if not m:
            # 1uf66: name the exact line to add so a stranded target repo can
            # self-heal from the message alone.
            claim = pattern.pattern.replace("([^`]+)", expected)
            failures.append(
                f"ERROR: {rel}: expected the documented fact '{label}' "
                f"(pattern {pattern.pattern!r}); the claim is missing — documented "
                "facts bound to code constants must not be silently dropped; "
                f'fix: add a line containing "{claim}" (expected value '
                f"`{expected}`) to {rel}"
            )
            continue
        if m.group(1) != expected:
            line = text.count("\n", 0, m.start()) + 1
            failures.append(
                f"ERROR: {rel}:{line}: documented {label} `{m.group(1)}` does not "
                f"match the code constant `{expected}`; "
                f"fix: change `{m.group(1)}` to `{expected}` on that line"
            )
    # Wave 1wip2 (1wgwn): the CHANGELOG claims ride the same entry point so
    # every existing full-gate caller carries them with no new gate surface.
    failures.extend(check_changelog_unreleased_constants(root))
    return failures


# ---------------------------------------------------------------------------
# CHANGELOG version-constant claims (wave 1wip2, 1wgwn). ONE claims engine,
# two homes: check_docs_constants runs it over the TOP CHANGELOG section only
# when that section is `## [Unreleased]` (a dated top section is history the
# moment it is dated — checking it would deadlock the docs gate at the first
# post-release constant bump), and build_pack's changelog-first gate runs the
# same engine over the `## [<version>]` section being packed (the coverage
# the 1.20.0 pm1l pack escaped through). Claims are optional-but-must-match:
# absence never fails, and historical sections are never checked
# (historical-reference preservation).
# ---------------------------------------------------------------------------

_CHANGELOG_CONSTANT_SOURCES = {
    "CHUNKER_VERSION": ("chunker.py", "CHUNKER_VERSION"),
    "WALKER_VERSION": ("indexer.py", "WALKER_VERSION"),
    "GRAPH_BUILDER_VERSION": ("graph_indexer.py", "GRAPH_BUILDER_VERSION"),
}
# Backtick-anchored constant name, a bounded same-line connector, a numeral.
# Deliberately conservative: quoted historical numerals (`"24"` to `"25"`) and
# prose forms ("is unchanged") do not match and are outside the claim class.
_CHANGELOG_CLAIM_RE = re.compile(
    r"`(CHUNKER_VERSION|WALKER_VERSION|GRAPH_BUILDER_VERSION)`"
    r"[^`\n]{0,80}?\b(?:to|at)\s+(\d+)\b"
)


def check_changelog_section_constants(section_text: str, context: str) -> list[str]:
    """Shared claims engine over ONE changelog section body (both homes)."""
    failures: list[str] = []
    for m in _CHANGELOG_CLAIM_RE.finditer(section_text):
        name, claimed = m.group(1), m.group(2)
        rel, const = _CHANGELOG_CONSTANT_SOURCES[name]
        live = _module_constant(rel, const)
        if live is None:
            failures.append(
                f"ERROR: {context}: docs-constants check cannot resolve `{name}` "
                f"from {rel}; update wave_lint_lib/docs_constants_validators.py"
            )
        elif claimed != str(live):
            failures.append(
                f"ERROR: {context}: documented `{name}` claim `{claimed}` does not "
                f"match the code constant `{live}`; "
                f"fix: change `{claimed}` to `{live}` in that claim"
            )
    return failures


def _changelog_top_section(text: str) -> tuple[str | None, str]:
    """(top `## [` heading line, its section body) or (None, "")."""
    lines = text.splitlines()
    start = None
    heading = None
    for i, line in enumerate(lines):
        if line.startswith("## ["):
            start = i
            heading = line.rstrip()
            break
    if start is None:
        return None, ""
    body: list[str] = []
    for line in lines[start + 1:]:
        if line.startswith("## ["):
            break
        body.append(line)
    return heading, "\n".join(body)


def check_changelog_unreleased_constants(root: Path) -> list[str]:
    """Docs-gate home: top section checked ONLY while it is `## [Unreleased]`."""
    changelog = root / "CHANGELOG.md"
    if not changelog.is_file():
        return []
    try:
        text = changelog.read_text(encoding="utf-8")
    except OSError:
        return []
    heading, body = _changelog_top_section(text)
    if heading != "## [Unreleased]":
        return []  # dated top section: history; deliberately a no-op
    return check_changelog_section_constants(body, "CHANGELOG.md [Unreleased]")


_WAVE_FIELD_RE = re.compile(rf"^{_vocab.BACKREF_LABEL_RE}:\s*(.+?)\s*$", re.MULTILINE)
_SIGNOFF_LINE_RE = re.compile(r"^-\s*operator-signoff:\s*(.+?)\s*$", re.MULTILINE)
_UNBRACKETED_PREAPPROVAL_RE = re.compile(
    r"^approved\s+(when|if|once|after)\b", re.IGNORECASE
)
_STATUS_RE = re.compile(r"^Status:\s*(\w+)", re.MULTILINE)


def check_wave_scaffolding_integrity(root: Path) -> list[str]:
    """1seau AC-5: Wave-reference integrity on admitted docs; no unbracketed
    pre-approval signoff phrasing in wave records. Non-closed waves only."""
    failures: list[str] = []
    roots = resolve_record_roots(root, failures)
    if roots is None:
        return failures  # invalid record layout: fail closed
    # Discovery walk (wave 1y043), through the module-level ``record_paths``.
    if not record_paths.record_root_is_dir(roots.waves, roots.waves_rel):
        return failures

    for wave_dir in record_paths.discover_wave_dirs(root, roots):
        wave_md = wave_dir / _vocab.RECORD_FILENAME
        # Wave 200xy (200v1): record documents are read through the member-doc
        # rule; a linked or special one is recorded once in the refusal
        # registry and never read, and a folder whose record is refused is
        # skipped.
        if not record_entry_is_regular(root, wave_md):
            continue
        wave_text = read_record_text(root, wave_md)
        if wave_text is None:
            continue
        status_m = _STATUS_RE.search(wave_text)
        if status_m and status_m.group(1).lower() == "closed":
            continue  # history
        # (b) unbracketed pre-approval signoff phrasing in the wave record.
        for m in _SIGNOFF_LINE_RE.finditer(wave_text):
            value = m.group(1)
            if value.startswith("<"):
                continue  # the bracketed placeholder is the load-bearing convention
            if _UNBRACKETED_PREAPPROVAL_RE.match(value):
                line = wave_text.count("\n", 0, m.start()) + 1
                failures.append(
                    f"ERROR: {wave_md.relative_to(root).as_posix()}:{line}: "
                    f"unbracketed pre-approval signoff phrasing '{value}' — the close "
                    "gate reads an unbracketed leading 'approved' as authorization; "
                    "use the bracketed placeholder `<approved when operator confirms "
                    "closure>` until the operator actually approves"
                )
        # (a) admitted specs: truthful Wave: reference.
        for doc in sorted(wave_dir.glob("*.md")):
            if doc.name == _vocab.RECORD_FILENAME:
                continue
            if not record_entry_is_regular(root, doc):
                continue
            doc_text = read_record_text(root, doc)
            if doc_text is None:
                continue
            m = _WAVE_FIELD_RE.search(doc_text)
            if not m:
                continue  # absence handled by scaffold checks
            value = m.group(1).strip().strip("`")
            rel = doc.relative_to(root).as_posix()
            if value.upper() == "TBD":
                line = doc_text.count("\n", 0, m.start()) + 1
                failures.append(
                    f"ERROR: {rel}:{line}: admitted spec still says '{_vocab.BACKREF_LABEL}: TBD' — "
                    f"set it to `{wave_dir.name}`"
                )
            elif value != wave_dir.name and not wave_dir.name.startswith(value):
                line = doc_text.count("\n", 0, m.start()) + 1
                failures.append(
                    f"ERROR: {rel}:{line}: '{_vocab.BACKREF_LABEL}: {value}' does not match the containing "
                    f"wave directory `{wave_dir.name}`"
                )
    return failures
