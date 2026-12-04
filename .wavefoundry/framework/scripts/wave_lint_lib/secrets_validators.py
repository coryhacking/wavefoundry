from __future__ import annotations

import hashlib
import json
import os
import re
import struct
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import tomllib

from .cel_filter import eval_filter, _jwt_exp_claim
from . import constants as _scanner_constants
from .constants import SCAN_ALLOWLIST_PATH, SCAN_FINDINGS_PATH, SCAN_RULES_FRAMEWORK_PATH, SCAN_RULES_PROJECT_PATH

# Shared subprocess isolation (wave 1p8gu). This module lives in the wave_lint_lib subpackage; the
# helper lives one level up in the scripts dir, so ensure that dir is importable before importing it.
_SCRIPTS_DIR = str(Path(__file__).resolve().parents[1])
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)
import subprocess_util  # noqa: E402
import line_endings  # noqa: E402  the in-place line-ending rule (wave 244in, change 244fj)
from machine_authority import is_machine_authority_path  # noqa: E402
from scanner_skips import is_recordable_path, update_scanner_skips  # noqa: E402
import stat  # noqa: E402

from .helpers import (  # noqa: E402
    RECORD_CAUSE_LINK,
    RECORD_CAUSE_UNREADABLE,
    _refusal_cause,
    is_record_document,
)

# Wave 200xy (200v1): the skip reason for a record document (a ``*.md`` entry
# under the waves or plans root) that the member-doc read rule refuses. The
# detail is a path-free cause class.
RECORD_REFUSED_SKIP_REASON = "record document refused"

# Record documents the file-set filter dropped because ``lstat`` did not show a
# regular file: repository-relative path -> cause class. Reset at the start of
# each check_hardcoded_secrets run, which surfaces each entry through the skip
# channel; ``cli`` reads it for docs-lint's own one-report registry.
_FILESET_REFUSED: dict[str, str] = {}


def fileset_refusals() -> dict[str, str]:
    """The record documents the file-set filter dropped since the last reset."""
    return dict(_FILESET_REFUSED)


def _fileset_admits(root: Path, p: Path, rel: str) -> bool:
    """The file-set filter. A record document is admitted only when ``lstat``
    shows a regular file (a link or special file is never followed; it is
    recorded in ``_FILESET_REFUSED``); any other path keeps the following
    ``exists()``/``is_file()`` check."""
    from .secret_tokenizer import TARGET_ASSET_PATHS
    if rel in TARGET_ASSET_PATHS:
        # Keep dangling links and special files visible to the no-follow verifier.
        try:
            p.lstat()
        except FileNotFoundError:
            return False
        except OSError:
            pass  # Verification will report the refusal.
        return True
    if is_record_document(root, p):
        try:
            st = os.lstat(p)
        except FileNotFoundError:
            return False
        except OSError:
            _FILESET_REFUSED.setdefault(rel, RECORD_CAUSE_UNREADABLE)
            return False
        if stat.S_ISREG(st.st_mode):
            return True
        _FILESET_REFUSED.setdefault(rel, RECORD_CAUSE_LINK)
        return False
    return p.exists() and p.is_file()

_INLINE_SUPPRESS_RE = re.compile(r"#\s*wavefoundry-ignore:\s*secrets(.*)")


# ---------------------------------------------------------------------------
# TOML loading
# ---------------------------------------------------------------------------

def _load_toml(path: Path) -> dict:
    # Parsing configuration is part of the bounded worker operation too. A
    # failed worker never falls back to parsing/evaluation in this process.
    from .betterleaks_worker import worker_request
    with open(path, "rb") as f:
        data = f.read(2 * 1024 * 1024 + 1)
    if len(data) > 2 * 1024 * 1024:
        raise ValueError("configuration_size_limit")
    return worker_request("parse_toml", {"text": data.decode("utf-8")})


def _ruleset_shape_error(data: dict) -> str | None:
    """Reject malformed runtime containers without interpreting upstream actions."""
    if data.get("wavefoundryProfile", "legacy-cel") not in ("legacy-cel", "betterleaks-v2-8f376ff9"):
        return "unsupported wavefoundryProfile"
    if data.get("wavefoundryProfile") == "betterleaks-v2-8f376ff9" and set(data) - {
        "title", "minVersion", "wavefoundryProfile", "prefilter", "filter", "rules", "policy", "allowlist"
    }:
        return "unsupported upstream-profile configuration field"
    if not isinstance(data.get("policy", {}), dict):
        return "policy must be a table"
    disabled = data.get("policy", {}).get("disabled_rules", [])
    if not isinstance(disabled, list) or any(not isinstance(item, str) for item in disabled):
        return "policy.disabled_rules must be an array of strings"
    rules = data.get("rules", [])
    if not isinstance(rules, list):
        return "rules must be an array of tables"
    for i, rule in enumerate(rules):
        if not isinstance(rule, dict):
            return f"rules[{i}] must be a table"
        for key in ("id", "regex", "filter"):
            if key in rule and not isinstance(rule[key], str):
                return f"rules[{i}].{key} must be a string"
        keywords = rule.get("keywords", [])
        if not isinstance(keywords, list) or any(not isinstance(item, str) for item in keywords):
            return f"rules[{i}].keywords must be an array of strings"
    return None


def load_merged_ruleset(root: Path) -> tuple[list[dict], dict, list[str]]:
    """Return (rules, policy, errors).

    rules: merged list of rule dicts from framework + project files.
    policy: merged policy dict (project overrides framework).
    errors: fatal diagnostic messages if files are corrupt.
    """
    framework_path = root / SCAN_RULES_FRAMEWORK_PATH
    if not framework_path.exists():
        # Silent no-op: ruleset absent means this project hasn't installed secrets scanning yet.
        return [], {}, []

    try:
        fw_data = _load_toml(framework_path)
    except Exception as exc:
        return [], {}, [f"secrets scan: failed to parse {SCAN_RULES_FRAMEWORK_PATH}: {exc}"]
    if error := _ruleset_shape_error(fw_data):
        return [], {}, [f"secrets scan: invalid {SCAN_RULES_FRAMEWORK_PATH}: {error}"]

    proj_data = None
    project_path = root / SCAN_RULES_PROJECT_PATH
    if project_path.exists():
        try:
            proj_data = _load_toml(project_path)
        except Exception as exc:
            return [], {}, [f"secrets scan: failed to parse {SCAN_RULES_PROJECT_PATH}: {exc}"]
    return merge_project_ruleset(root, fw_data, proj_data)


def merge_project_ruleset(root: Path, fw_data: dict, proj_data: dict | None):
    """Merge a shape-checked framework and an optional, already-parsed project."""
    rules: list[dict] = list(fw_data.get("rules", []))
    policy: dict = dict(fw_data.get("policy", {}))
    profile = fw_data.get("wavefoundryProfile", "legacy-cel")
    if proj_data is not None:
        if error := _ruleset_shape_error({"wavefoundryProfile": profile, **proj_data}):
            return [], {}, [f"secrets scan: invalid {SCAN_RULES_PROJECT_PATH}: {error}"]
        if proj_data.get("wavefoundryProfile", profile) != profile:
            return [], {}, ["secrets scan: framework and project detection profiles differ; choose compatible rule syntax explicitly"]
        if profile == "betterleaks-v2-8f376ff9" and any(proj_data.get(k) for k in ("filter", "prefilter")):
            return [], {}, ["secrets scan: project global Expr overrides are unsupported; use rule filters or project allowlists"]

        proj_policy = proj_data.get("policy", {})
        policy.update(proj_policy)

        disabled = set(proj_policy.get("disabled_rules", []))
        if disabled:
            rules = [r for r in rules if r.get("id") not in disabled]

        proj_rules = proj_data.get("rules", [])
        existing_ids = {r.get("id") for r in rules}
        for project_rule in proj_rules:
            rid = project_rule.get("id")
            if rid and rid in existing_ids:
                rules = [existing if existing.get("id") != rid else project_rule for existing in rules]
            else:
                rules.append(project_rule)

    # Reserved internal state is constructed after the project policy merge.
    # An omitted project profile inherits the framework profile; legacy CEL
    # syntax is never silently reinterpreted as Expr.
    policy.pop("_betterleaks_config", None)
    policy.pop("_betterleaks_cache_key", None)
    if profile == "betterleaks-v2-8f376ff9":
        from .betterleaks_worker import rules_fingerprint
        merged_allowlist = {"paths": [], "regexes": [], "stopwords": []}
        for data in (fw_data, proj_data or {}):
            allowlist = data.get("allowlist", {})
            if not isinstance(allowlist, dict) or set(allowlist) - {"description", *merged_allowlist}:
                return [], {}, ["secrets scan: unsupported upstream-profile allowlist"]
            for key in merged_allowlist:
                values = allowlist.get(key, [])
                if not isinstance(values, list) or any(not isinstance(value, str) for value in values):
                    return [], {}, ["secrets scan: upstream-profile allowlist values must be arrays of strings"]
                merged_allowlist[key].extend(values)
        policy["_betterleaks_config"] = {
            "wavefoundryProfile": profile, "rules": rules,
            "prefilter": fw_data.get("prefilter") or "false",
            "filter": fw_data.get("filter") or "false",
            "allowlist": merged_allowlist,
        }
        policy["_betterleaks_cache_key"] = rules_fingerprint(root)
    return rules, policy, []


def inspect_ruleset_compatibility(data: Any) -> dict:
    """Opt-in, bounded import inspection; never scan, evaluate actions or change files.

    Runtime loading intentionally does not call this: historical upstream fields
    remain inert. A clean report covers only checked syntax/fields, not detector
    correctness, Python/RE2 equivalence, performance or credential coverage.
    """
    from .cel_filter import filter_compatibility_issues

    if isinstance(data, dict) and data.get("wavefoundryProfile") == "betterleaks-v2-8f376ff9":
        from .betterleaks_worker import WorkerError, worker_request
        from .betterleaks_worker import rules_fingerprint
        issue = None
        complete = True
        checked = 0
        try:
            result = worker_request("configure", {
                "config": data,
                "cache_key": rules_fingerprint(Path(__file__).resolve().parents[4]),
            })
            if result.get("configured") is not True or type(result.get("rule_count")) is not int:
                raise WorkerError("worker_protocol")
            checked = result["rule_count"]
        except WorkerError as exc:
            issue = exc.code
            complete = issue == "invalid_configuration"
        return {
            "status": "within_checked_subset" if issue is None else "unsupported" if complete else "incomplete",
            "complete": complete, "rules_checked": checked,
            "issues": [{"location": "$", "code": issue}] if issue else [],
            "issue_counts": {issue: 1} if issue else {},
            "limits": {"rules": 1024, "worker_seconds": 120, "request_bytes": 32 * 1024 * 1024},
            "limitations": [
                "Compiles the pinned offline Expr profile and verifies packaged assets; no match or filter execution.",
                "Provider validation, analysis and revocation programs remain inert metadata.",
                "No proof of upstream equivalence, credential coverage, runtime performance or local policy correctness.",
            ],
        }

    issues: list[dict] = []
    counts: dict[str, int] = {}
    complete = True
    checked = 0

    def add(location: str, code: str) -> None:
        nonlocal complete
        counts[code] = counts.get(code, 0) + 1
        if code.endswith("_limit"):
            complete = False
        if len(issues) < 4096:
            issues.append({"location": location, "code": code})
        else:
            complete = False

    def fields(table: dict, allowed: set[str], location: str) -> None:
        if len(table) > 64:
            add(location, "field_count_limit")
            return
        for key in table:
            if key not in allowed:
                # Identify the field without printing its potentially sensitive value.
                label = ascii(str(key)[:80])
                add(f"{location}[{label}]", "unsupported_field")

    def pattern(value: Any, location: str, rule_pattern: bool = False) -> None:
        import warnings
        if not isinstance(value, str) or not value:
            add(location, "regex_missing_or_not_string")
            return
        if len(value) > 16384:
            add(location, "regex_size_limit")
            return
        try:
            if rule_pattern:
                value = collapse_redundant_prefix(value)
            with warnings.catch_warnings(record=True) as notices:
                warnings.simplefilter("always", FutureWarning)
                try:
                    re.compile(value)
                except re.error:
                    if not rule_pattern:
                        raise
                    re.compile(_re2_to_re(value))
            if notices:
                add(location, "regex_compile_warning")
        except (re.error, RecursionError, OverflowError, ValueError):
            add(location, "regex_compile_error")

    def allowlists(value: Any, location: str, global_scope: bool = False) -> None:
        if not isinstance(value, list):
            add(location, "allowlists_not_array")
            return
        if len(value) > 32:
            add(location, "allowlist_count_limit")
        for index, table in enumerate(value[:32]):
            where = f"{location}[{index}]"
            if not isinstance(table, dict):
                add(where, "allowlist_not_table")
                continue
            allowed = {"paths", "regexes", "stopwords"} if global_scope else {"paths", "regexes"}
            fields(table, allowed, where)
            for key in allowed:
                values = table.get(key, [])
                if not isinstance(values, list) or len(values) > 256:
                    add(f"{where}.{key}", "allowlist_values_limit" if isinstance(values, list) else "allowlist_values_not_array")
                    continue
                for number, entry in enumerate(values):
                    if not isinstance(entry, str):
                        add(f"{where}.{key}[{number}]", "allowlist_value_not_string")
                    elif key != "stopwords":
                        pattern(entry, f"{where}.{key}[{number}]")

    if not isinstance(data, dict):
        add("$", "ruleset_not_table")
    else:
        fields(data, {"title", "rules", "policy", "allowlist"}, "$")
        if "allowlist" in data:
            allowlists([data["allowlist"]], "$.allowlist", True)
        rules = data.get("rules", [])
        if not isinstance(rules, list):
            add("$.rules", "rules_not_array")
        else:
            if len(rules) > 1024:
                add("$.rules", "rule_count_limit")
            for index, rule in enumerate(rules[:1024]):
                checked += 1
                where = f"$.rules[{index}]"
                if not isinstance(rule, dict):
                    add(where, "rule_not_table")
                    continue
                fields(rule, {"id", "description", "regex", "keywords", "filter", "allowlists"}, where)
                if not isinstance(rule.get("id"), str) or not rule["id"]:
                    add(where + ".id", "rule_id_missing_or_not_string")
                pattern(rule.get("regex"), where + ".regex", True)
                keywords = rule.get("keywords", [])
                if not isinstance(keywords, list):
                    add(where + ".keywords", "keywords_not_array")
                elif len(keywords) > 256:
                    add(where + ".keywords", "keyword_count_limit")
                elif any(not isinstance(word, str) for word in keywords):
                    add(where + ".keywords", "keyword_not_string")
                expression = rule.get("filter", "")
                if expression != "":
                    for code in filter_compatibility_issues(expression):
                        add(where + ".filter", code)
                if "allowlists" in rule:
                    allowlists(rule["allowlists"], where + ".allowlists")
    return {
        "status": "incomplete" if not complete else "unsupported" if counts else "within_checked_subset",
        "complete": complete,
        "rules_checked": checked,
        "issues": issues,
        "issue_counts": counts,
        "limits": {"rules": 1024, "fields_per_table": 64, "regex_characters": 16384,
                   "filter_characters": 32768, "reported_issues": 4096},
        "limitations": [
            "Checks fields, regex compilation and implemented filter constructs only; no match or filter execution.",
            "No proof of upstream semantic equivalence, extraction correctness, bounded match time or credential coverage.",
            "Local policy and version requirements are not qualified; runtime scanning and triage are unchanged.",
        ],
    }


# ---------------------------------------------------------------------------
# File discovery
# ---------------------------------------------------------------------------

def _is_inside_git(root: Path) -> bool:
    result = subprocess_util.isolated_run(
        ["git", "rev-parse", "--is-inside-work-tree"],
        cwd=root, capture_output=True, text=True,
    )
    return result.returncode == 0


def _head_exists(root: Path) -> bool:
    result = subprocess_util.isolated_run(
        ["git", "rev-parse", "--verify", "HEAD"],
        cwd=root, capture_output=True, text=True,
    )
    return result.returncode == 0


_WAVEFOUNDRY_PREFIX = ".wavefoundry/"
_WAVEFOUNDRY_LOCKS_PREFIX = ".wavefoundry/locks/"
_LOCK_SUFFIX = ".lock"


def is_wavefoundry_lock_path(rel_path: str) -> bool:
    """True for Wavefoundry's own lock files, which the scanner never opens.

    Wave 1zimc: every file under ``.wavefoundry/locks/`` (runtime lock state
    only, whatever its name) and every ``*.lock`` file elsewhere under
    ``.wavefoundry/``. The lifecycle lock is a process-owned record lock on
    POSIX, so opening and closing it in a process that holds it would release
    the hold. Compared case-insensitively with ``/`` separators; the rule only
    excludes. ``*.lock`` files outside ``.wavefoundry/`` (``Cargo.lock`` and
    the like) are still scanned.
    """
    norm = rel_path.replace("\\", "/").lower()
    if not norm.startswith(_WAVEFOUNDRY_PREFIX):
        return False
    return norm.startswith(_WAVEFOUNDRY_LOCKS_PREFIX) or norm.endswith(_LOCK_SUFFIX)


_SCAN_RUNTIME_DIRS = frozenset({"cache", "index", "logs", "dist", "work", "locks"})


def scanner_runtime_roots() -> tuple[str, ...]:
    """Read the distribution declaration without accepting paths or globs."""
    names = _scanner_constants.SCAN_RUNTIME_ROOT_NAMES
    if not isinstance(names, tuple) or not names or any(
        not isinstance(name, str) or re.fullmatch(r"\.[A-Za-z0-9][A-Za-z0-9_.-]*", name) is None
        for name in names
    ):
        raise ValueError(
            "SCAN_RUNTIME_ROOT_NAMES must be a nonempty tuple of dot-prefixed ASCII "
            "directory names; paths and wildcards are not allowed"
        )
    return names


def is_scanner_excluded_path(rel_path: str) -> bool:
    """Exclude runtime descendants at any depth and preserve legacy lock safety."""
    names = scanner_runtime_roots()
    parts = rel_path.replace("\\", "/").split("/")
    return is_wavefoundry_lock_path(rel_path) or any(
        parts[i] in names and parts[i + 1] in _SCAN_RUNTIME_DIRS
        for i in range(len(parts) - 2)
    )


def _get_changed_files(root: Path) -> list[Path]:
    scanner_runtime_roots()  # Refuse invalid declarations even with no candidates.
    # Wave 200xy (200v1): this listing repopulates the file-set refusals, so it
    # resets them first; a repeated in-process ``--changed`` run (which reads
    # them before check_hardcoded_secrets) never reports a stale refusal.
    _FILESET_REFUSED.clear()
    # Tracked files changed since HEAD (staged + unstaged)
    changed = subprocess_util.isolated_run(
        ["git", "diff", "--name-only", "-z", "HEAD"],
        cwd=root, capture_output=True,
    )
    # Untracked files that are not gitignored (new files not yet staged)
    untracked = subprocess_util.isolated_run(
        ["git", "ls-files", "--others", "--exclude-standard", "-z"],
        cwd=root, capture_output=True,
    )
    if changed.returncode != 0 and untracked.returncode != 0:
        return []
    seen: set[Path] = set()
    paths: list[Path] = []
    # Git's NUL-delimited output preserves filename bytes, including newlines
    # and characters that its human-readable listings quote.
    for raw in (changed.stdout + untracked.stdout).split(b"\0"):
        if not raw:
            continue
        rel = os.fsdecode(raw)
        if not is_scanner_excluded_path(rel):
            p = root / rel
            if p not in seen and _fileset_admits(root, p, rel):
                seen.add(p)
                paths.append(p)
    return paths


def _filter_gitignored(root: Path, paths: list[Path]) -> list[Path]:
    """Best-effort: drop paths git would ignore, via ``git check-ignore --stdin``.

    Wave 1p5rd — used only by the `rglob` fallback (when `git ls-files` failed) so the
    fallback matches the git-tracked path, which already excludes gitignored files via
    `--exclude-standard`. Returns ``paths`` unchanged when the directory is not a git
    worktree (check-ignore exits non-0/1) or on any failure. Never raises.
    """
    if not paths:
        return paths
    rels: list[str] = []
    for p in paths:
        try:
            # .as_posix() → forward-slash separators so the membership test matches
            # `git check-ignore` stdout, which emits posix paths on every host including
            # Windows (wave 1p9ix). str(PurePath) is backslash-separated on Windows, so the
            # relpaths would never match git's output and gitignored files would not be dropped.
            rels.append(p.relative_to(root).as_posix())
        except ValueError:
            rels.append(str(p))
    try:
        proc = subprocess_util.isolated_run(
            ["git", "check-ignore", "--stdin"],
            cwd=root, input="\n".join(rels), capture_output=True, text=True,
        )
    except OSError:
        return paths
    # exit 0 = at least one ignored (printed on stdout); 1 = none ignored; anything
    # else (128 = not a git repo, etc.) → can't determine, keep all.
    if proc.returncode not in (0, 1):
        return paths
    ignored = {line.strip() for line in proc.stdout.splitlines() if line.strip()}
    if not ignored:
        return paths
    return [p for p, rel in zip(paths, rels) if rel not in ignored]


def _get_all_files(root: Path) -> list[Path]:
    scanner_runtime_roots()
    tracked = subprocess_util.isolated_run(
        ["git", "ls-files"],
        cwd=root, capture_output=True, text=True,
    )
    if tracked.returncode != 0:
        # Fallback (not a usable git worktree — e.g. not a repo, git unavailable, or
        # root != worktree root): walk the tree excluding .git/, then best-effort honor
        # .gitignore via `git check-ignore` (wave 1p5rd). If the dir IS a repo and
        # `git ls-files` merely glitched, ignored paths are dropped; if truly non-git,
        # check-ignore errors and the walk is kept (the [allowlist] + binary skip still
        # exclude framework runtime artifacts before any read).
        exclude_machine_authority = not _is_inside_git(root)
        walked = [
            p for p in root.rglob("*")
            if not is_scanner_excluded_path(p.relative_to(root).as_posix())
            and ".git" not in p.parts
            and _fileset_admits(root, p, p.relative_to(root).as_posix())
            and (not exclude_machine_authority or not is_machine_authority_path(p.relative_to(root).as_posix(), root))
        ]
        return _filter_gitignored(root, walked)

    untracked = subprocess_util.isolated_run(
        ["git", "ls-files", "--others", "--exclude-standard"],
        cwd=root, capture_output=True, text=True,
    )
    seen: set[Path] = set()
    paths: list[Path] = []
    for line in (tracked.stdout + untracked.stdout).splitlines():
        line = line.strip()
        if line and not is_scanner_excluded_path(line):
            p = root / line
            if p not in seen and _fileset_admits(root, p, line):
                seen.add(p)
                paths.append(p)
    return paths


# ---------------------------------------------------------------------------
# Wave 1p4d1 — RE2 → Python `re` regex compatibility shim.
#
# The ruleset is Gitleaks-schema (Go's RE2 engine). A subset of patterns use RE2
# syntax that Python's `re` rejects, so they fail re.compile and the rule silently
# never runs. Rather than rewrite the .toml (which would re-break on the next
# Gitleaks import), translate at load — but ONLY when the original fails to compile,
# so already-valid patterns are untouched. Two RE2-isms appear in the ruleset:
#   1. an inline `(?i)` flag placed mid-pattern (RE2: scoped to the enclosing group;
#      Python: only valid at position 0) → relocate to a SCOPED group `(?i:…)` that
#      spans from the flag to the enclosing group's close, preserving the exact flag
#      scope (a case-sensitive token prefix before the flag stays case-sensitive);
#   2. the `\z` end-of-text anchor → Python's `\Z`.
# ---------------------------------------------------------------------------

_BARE_INLINE_FLAG_RE = re.compile(r"\(\?([aiLmsux]+)\)")


def _is_escaped(s: str, idx: int) -> bool:
    """True if the char at idx is escaped by an odd run of preceding backslashes."""
    bs = 0
    j = idx - 1
    while j >= 0 and s[j] == "\\":
        bs += 1
        j -= 1
    return bs % 2 == 1


def _in_char_class(s: str, idx: int) -> bool:
    """True if idx falls inside an unescaped [...] character class."""
    in_class = False
    i = 0
    while i < idx:
        c = s[i]
        if c == "\\":
            i += 2
            continue
        if in_class:
            if c == "]":
                in_class = False
        elif c == "[":
            in_class = True
        i += 1
    return in_class


def _enclosing_group_close(pat: str, pos: int) -> int:
    """Index where a scoped flag opened at ``pos`` must close: the first of (a) the
    ``)`` that closes the group ENCLOSING ``pos``, or (b) an alternation bar ``|`` at
    the same group depth, or (c) ``len(pat)`` at the top level. Stopping at a same-depth
    ``|`` is essential — a scoped ``(?…:…)`` group must not span across an alternation
    bar, or it swallows the ``|`` and restructures the alternation (wave 1p4d1: the
    ``curl-auth-header`` ``"…"|'…'`` case, where wrapping past the ``|`` killed the
    single-quote branch). RE2 inline flags are zero-width directives, so each branch's
    own ``(?i)`` independently makes that branch case-insensitive. Skips escaped chars
    and ``[...]`` character classes so their parens/brackets/bars don't miscount."""
    depth = 0
    i = pos
    n = len(pat)
    in_class = False
    while i < n:
        c = pat[i]
        if c == "\\":
            i += 2
            continue
        if in_class:
            if c == "]":
                in_class = False
            i += 1
            continue
        if c == "[":
            in_class = True
        elif c == "(":
            depth += 1
        elif c == ")":
            if depth == 0:
                return i
            depth -= 1
        elif c == "|" and depth == 0:
            return i
        i += 1
    return n


def _scope_inline_flags(pat: str) -> str:
    """Rewrite each bare mid-pattern ``(?flags)`` to a scoped ``(?flags:…)`` spanning
    to the enclosing group's close — faithful to RE2's group-scoped flag semantics."""
    guard = 0
    while True:
        guard += 1
        if guard > 200:  # pathological — bail out unchanged rather than loop
            return pat
        m = None
        for cand in _BARE_INLINE_FLAG_RE.finditer(pat):
            if _is_escaped(pat, cand.start()) or _in_char_class(pat, cand.start()):
                continue
            m = cand
            break
        if m is None:
            return pat
        close = _enclosing_group_close(pat, m.end())
        pat = pat[: m.start()] + f"(?{m.group(1)}:" + pat[m.end() : close] + ")" + pat[close:]


def _translate_end_anchor(pat: str) -> str:
    """RE2 ``\\z`` (end of text) → Python ``\\Z`` (end of string), honoring escapes
    and character classes so a literal ``z`` is never touched."""
    out: list[str] = []
    i = 0
    n = len(pat)
    in_class = False
    while i < n:
        c = pat[i]
        if c == "\\" and i + 1 < n:
            nxt = pat[i + 1]
            out.append("\\Z" if (nxt == "z" and not in_class) else "\\" + nxt)
            i += 2
            continue
        if c == "[":
            in_class = True
        elif c == "]":
            in_class = False
        out.append(c)
        i += 1
    return "".join(out)


def _re2_to_re(pattern: str) -> str:
    """Translate RE2-only constructs to Python ``re`` equivalents (wave 1p4d1).
    Faithful and minimal — only relocates inline flags to scoped groups and maps
    ``\\z``→``\\Z``. Caller applies it ONLY when the original fails to compile."""
    return _scope_inline_flags(_translate_end_anchor(pattern))


# ---------------------------------------------------------------------------
# Wave 1x4ol (1x4ok) — collapse the redundant nested prefix at load.
#
# Eleven upstream rules open with two nested bounded lazy spans over the SAME
# character class, split by a case-insensitive group boundary:
#
#     [\w.-]{0,50}?(?i:[\w.-]{0,50}?(?:secret|access|key|token) ...
#
# As a regular language that is identical to one span of the combined width:
# `[\w.-]` has no letters for `(?i)` to act on, and X{0,50}?X{0,50}? accepts
# exactly the strings X{0,100}? accepts. Under Go's RE2 (linear time) the two
# forms cost the same. Under Python's backtracking `re` the nested form tries
# ~2,600 split points per start position, restarted at every position of the
# line; on an identifier-dense line (a fully qualified test id is `[\w.-]` end
# to end) one rule cost 5.58 ms per line, and one 1.15 MB evidence file cost
# 173.6 s of a 198.5 s full scan.
#
# This is DELIBERATELY an exact-literal substitution, not a quantifier
# optimiser: it acts on this one shape, proven language-preserving by a
# differential test against a baseline frozen before the edit existed
# (tests/test_secrets_prefix_collapse.py), and leaves every other pattern
# byte-identical. A variant shape is NOT rewritten and stays slow on purpose;
# extend this with its own proof rather than widening the match. It runs on
# every pattern before compile, unlike `_re2_to_re`, which runs only on a
# compile failure -- the nested shape compiles fine, so the failure path would
# never see it.
# ---------------------------------------------------------------------------

_REDUNDANT_PREFIX_SHAPE = "[\\w.-]{0,50}?(?i:[\\w.-]{0,50}?"
_COLLAPSED_PREFIX = "(?i:[\\w.-]{0,100}?"


def collapse_redundant_prefix(pattern: str) -> str:
    """Return ``pattern`` with the one proven-redundant nested prefix collapsed.

    Exact literal match only; idempotent; every other pattern is returned
    unchanged. See the block comment above for why this is language-preserving
    and why it is not a general rewriter.
    """
    if _REDUNDANT_PREFIX_SHAPE in pattern:
        return pattern.replace(_REDUNDANT_PREFIX_SHAPE, _COLLAPSED_PREFIX, 1)
    return pattern


def get_scan_files(root: Path, scan_all: bool = False) -> list[Path]:
    if scan_all:
        return _get_all_files(root)
    if _is_inside_git(root) and _head_exists(root):
        changed = _get_changed_files(root)
        return changed if changed is not None else _get_all_files(root)
    return _get_all_files(root)


# ---------------------------------------------------------------------------
# Path allowlist matching
# ---------------------------------------------------------------------------

def _path_matches_allowlist(rel_path: str, allowlist_paths: list[str]) -> bool:
    for pattern in allowlist_paths:
        try:
            try:
                compiled = re.compile(pattern)
            except re.error:
                # An RE2-only form, such as the ``\\z`` end anchor before Python 3.14, goes through
                # the same translation rule patterns use (wave 22u26, change 22qr7).
                compiled = re.compile(_re2_to_re(pattern))
            if compiled.search(rel_path):
                return True
        except re.error:
            pass
    return False


# ---------------------------------------------------------------------------
# Redaction
# ---------------------------------------------------------------------------

def redact(text: str) -> str:
    # Wave 1p44x — length-scaled reveal window with a hard ~40% exposure cap so
    # short secrets stop leaking the fixed 4+4 (8-char) window into the committed
    # findings ledger. The full 4+4 reveal is reached only at length >= 20; the
    # cap (floor(0.4*n) characters revealed in total) tightens it further for the
    # shortest values. Long-secret output is unchanged where the cap permits.
    n = len(text)
    if n <= 8:
        return "****"
    target = 4 if n >= 20 else (3 if n >= 17 else 2)
    w = min(target, (n * 2 // 5) // 2)  # (n*2//5) == floor(0.4*n); //2 per side
    if w <= 0:
        return "****"
    return f"{text[:w]}****{text[-w:]}"


# ---------------------------------------------------------------------------
# Inline suppression
# ---------------------------------------------------------------------------

def check_inline_suppression(line: str) -> tuple[bool, str | None]:
    """Return (suppressed, error_or_none).

    suppressed=True, error=None → valid inline suppression with reason.
    suppressed=True, error=str → bare suppression (no reason) — itself a failure.
    suppressed=False, error=None → no suppression marker present.
    """
    m = _INLINE_SUPPRESS_RE.search(line)
    if not m:
        return False, None
    reason = m.group(1).strip()
    if not reason:
        return True, "bare wavefoundry-ignore: secrets suppression without a reason is a lint failure"
    return True, None


# ---------------------------------------------------------------------------
# Git identity
# ---------------------------------------------------------------------------

def get_current_git_user_email(root: Path) -> str:
    result = subprocess_util.isolated_run(
        ["git", "config", "user.email"],
        cwd=root, capture_output=True, text=True,
    )
    return result.stdout.strip() if result.returncode == 0 else ""


# ---------------------------------------------------------------------------
# Exceptions file
# ---------------------------------------------------------------------------

def load_exceptions(root: Path) -> list[dict]:
    path = root / SCAN_FINDINGS_PATH
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return data
        return []
    except Exception:
        return []


_OMIT_WHEN_EMPTY: frozenset[str] = frozenset({"override_reason", "acknowledged_for_wave", "confirmations"})


def _strip_empty_fields(entry: dict) -> dict:
    return {k: v for k, v in entry.items() if k not in _OMIT_WHEN_EMPTY or v}


def save_exceptions(root: Path, exceptions: list[dict]) -> None:
    path = root / SCAN_FINDINGS_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    cleaned = [_strip_empty_fields(e) for e in exceptions]
    # Wave 244in (244fj): the file holds operator confirmations, so an
    # existing copy keeps each line's own ending; a new one is LF.
    try:
        original = path.read_bytes().decode("utf-8")
    except FileNotFoundError:
        original = ""
    updated = json.dumps(cleaned, indent=2, ensure_ascii=False) + "\n"
    if original and updated == line_endings.to_lf(original):
        return
    path.write_text(line_endings.merge(original, updated), encoding="utf-8", newline="")


# ---------------------------------------------------------------------------
# Finding IDs (wave 1p8l0)
#
# Scanner-created secret findings use a LIFECYCLE-backed ID `<prefix>-sec`
# (e.g. `1p8l0-sec`) — the same 5-char base36 lifecycle prefix family used by
# waves/changes/ADRs, with a `sec` suffix and NO slug. Finding context lives in
# the structured record fields (file/line/rule_id/line_hash/context_hash/
# matched_text), so a generated slug would only duplicate already-structured
# data and add avoidable collision/determinism work.
#
# `sec` is deliberately scoped to the scanner + the lifecycle library here — it
# is NOT a public change kind (it never appears in `wf_new_*` kind lists,
# `VALID_CHANGE_KINDS`, or plan/wave scaffolding). The lifecycle CLI/MCP minting
# tools do not expose it; only the scanner mints `<prefix>-sec`.
# ---------------------------------------------------------------------------

# 5-6 chars: 6 is the lifecycle scheme's graceful post-horizon overflow width.
_SEC_ID_RE = re.compile(r"^[0-9a-z]{5,6}-sec$")


def _existing_finding_ids(exceptions: list[dict]) -> set[str]:
    """All `<prefix>-sec` ids already present on findings. Used so a freshly-minted `sec` id never
    collides with an existing finding (in addition to the lifecycle-prefix dedup against
    waves/changes/ADRs). Reads every `id` regardless of shape, so an imported ledger carrying an
    older id form is still deduped against."""
    out: set[str] = set()
    for e in exceptions:
        eid = e.get("id", "")
        if isinstance(eid, str) and eid:
            out.add(eid)
    return out


def _next_secret_finding_id(
    root: Path,
    exceptions: list[dict],
    *,
    timestamp: datetime | None = None,
    taken: set[str] | None = None,
    entropy_slug: str = "",
) -> str:
    """Mint the next available lifecycle-backed secret-finding id `<prefix>-sec`.

    Wave 1p8l0 — replaces the old `exc-###` sequential id. The prefix comes from
    ``lifecycle_id.next_available_prefix``, which dedupes against existing
    wave/change/ADR ids on disk under ``root``. We then additionally dedupe the
    formatted `<prefix>-sec` against existing scan-finding ids (``exceptions`` +
    ``taken``) and advance the lifecycle floor until a free prefix is found —
    this covers multiple findings minted during a single scan (each
    ``commit=True`` call advances the in-process lifecycle floor, so consecutive
    mints get distinct prefixes).

    ``timestamp`` is forwarded to the lifecycle generator so tests can pin the
    minted prefix for deterministic output (Requirement 10 / AC-10).

    ``entropy_slug`` feeds the scheme-v2 per-mint hash entropy (ignored under
    v1). Callers pass a per-finding identity (file:rule:line_hash) so distinct
    findings hash to distinct entropy — without it every sec mint on a given
    day would share one constant base value, making same-day cross-branch sec
    mints a guaranteed collision (a wider window than v1's 5-minute bucket).
    """
    # Rule-only upgrade previews never mint IDs or need the shared tool environment.
    import lifecycle_id

    used = _existing_finding_ids(exceptions)
    if taken:
        used |= taken
    # next_available_prefix(commit=True) advances the in-process lifecycle floor,
    # so re-calling on a collision yields a strictly later prefix. Bounded loop
    # guards against a pathological run rather than the expected 0–1 retries.
    for _ in range(len(used) + 2):
        prefix = lifecycle_id.next_available_prefix(
            timestamp, repo_root=root, kind="sec", slug=entropy_slug,
        )
        candidate = f"{prefix}-sec"
        if candidate not in used:
            return candidate
    # Unreachable in practice; fall through to the last advanced prefix.
    return f"{lifecycle_id.next_available_prefix(timestamp, repo_root=root, kind='sec', slug=entropy_slug)}-sec"


def _sha256_file(path: Path) -> str:
    # Wave 1p9hm: normalize CRLF→LF before hashing so the digest is line-ending independent. Non-.py
    # shipped framework files (.md/.json/.html/.js/.css) without an explicit `eol` attribute check out
    # as CRLF under git-for-Windows `core.autocrlf=true`; a raw byte hash would then differ from the
    # LF-based digest baked into the shipped scan-allowlist and the previously-suppressed framework
    # false-positive would resurface as a hard lint failure. Kept byte-identical with the copy in
    # build_scan_allowlist._sha256_file so allowlist build and lint agree.
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def load_framework_scan_allowlist(root: Path) -> set[str]:
    """Load the shipped framework scan allowlist from .wavefoundry/framework/scan-allowlist.

    Returns a set of strings in the format '<sha256>:<rel_path>:<rule_id>:<line_hash>'.
    Lines starting with '#' and blank lines are ignored.
    """
    path = root / SCAN_ALLOWLIST_PATH
    if not path.exists():
        return set()
    entries: set[str] = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            entries.add(line)
    return entries


def _hash_line(line: str) -> str:
    return hashlib.md5(line.strip().encode("utf-8")).hexdigest()[:12]


def _hash_context(lines: list[str], line_no: int) -> str:
    """Hash of the matched line plus its immediate neighbors (±1, clamped to file bounds)."""
    n = len(lines)
    idx = line_no - 1  # convert to 0-indexed
    start = max(0, idx - 1)
    end = min(n - 1, idx + 1)
    combined = "\n".join(line.strip() for line in lines[start : end + 1])
    return hashlib.md5(combined.encode("utf-8")).hexdigest()[:12]


def _find_exception(
    exceptions: list[dict],
    rel_path: str,
    line_no: int,
    rule_id: str,
    matched_ids: set[str],
    current_line_hash: str | None = None,
    current_context_hash: str | None = None,
) -> tuple[dict | None, bool]:
    """Return (exception_or_None, line_was_updated).

    Tries exact (file, line, rule_id) match first. Falls back to hash matching
    when the line has drifted: finds entries with matching line_hash for this
    file+rule, using context_hash to disambiguate when multiple entries share
    the same line hash. Updates the entry's line field in place when drifted.

    matched_ids tracks exceptions already consumed in this file scan so that
    an exact match for one line cannot also be claimed by a hash fallback for
    a second identical line in the same file.
    """
    # Exact match
    for e in exceptions:
        if e.get("file") == rel_path and e.get("line") == line_no and e.get("rule_id") == rule_id:
            matched_ids.add(e.get("id", ""))
            return e, False
    if not current_line_hash:
        return None, False
    # Hash fallback — skip exceptions already consumed by an earlier exact match
    candidates = [
        e for e in exceptions
        if e.get("file") == rel_path
        and e.get("rule_id") == rule_id
        and e.get("line_hash") == current_line_hash
        and e.get("id") not in matched_ids
    ]
    if not candidates:
        return None, False
    if len(candidates) == 1:
        candidates[0]["line"] = line_no
        matched_ids.add(candidates[0].get("id", ""))
        return candidates[0], True
    # Multiple candidates share the same line_hash — use context_hash to disambiguate
    if current_context_hash:
        for e in candidates:
            if e.get("context_hash") == current_context_hash:
                e["line"] = line_no
                matched_ids.add(e.get("id", ""))
                return e, True
    return None, False


def _sweep_stale_exceptions(exceptions: list[dict], rel_path: str, lines: list[str]) -> bool:
    """Remove exceptions for rel_path whose line_hash no longer appears anywhere in the file.

    Only sweeps entries that have a stored line_hash. Entries without line_hash (created
    before this feature) are left untouched for backward compatibility.
    Returns True if any entries were removed.
    """
    file_hashes = {_hash_line(line) for line in lines}
    to_remove = [
        e for e in exceptions
        if e.get("file") == rel_path
        and e.get("line_hash")
        and e.get("line_hash") not in file_hashes
    ]
    for e in to_remove:
        exceptions.remove(e)
    return bool(to_remove)


def _sweep_suppressed_pending(
    exceptions: list[dict], rel_path: str, matched_ids: set[str]
) -> bool:
    """Wave 1p4a2 — on a FULL scan, drop ``pending`` entries for ``rel_path`` whose
    source line still exists (they survived ``_sweep_stale_exceptions``, so a
    ``line_hash`` is present) but which the CURRENT ruleset did NOT reproduce as a hit
    this scan (``id`` absent from ``matched_ids``) — i.e. a rule/allowlist change has
    since suppressed them, leaving a phantom that keeps blocking ``wf_close_wave``.

    Strictly ``pending``-only: operator classifications (``false-positive``,
    ``suspected-secret``, ``confirmed-secret``) and legacy entries without a
    ``line_hash`` are never touched. Returns True if any entries were removed. The
    caller gates this to full scans (``scan_all=True``) so an incremental run — which
    re-evaluates only changed files — never prunes an untouched file's entries.
    """
    to_remove = [
        e for e in exceptions
        if e.get("file") == rel_path
        and e.get("status", "pending") == "pending"
        and e.get("line_hash")
        and e.get("id") not in matched_ids
    ]
    for e in to_remove:
        exceptions.remove(e)
    return bool(to_remove)


# ---------------------------------------------------------------------------
# Confirmation count logic
# ---------------------------------------------------------------------------

def _parse_confirmed_at(value: Any) -> datetime | None:
    """Parse a confirmation's ISO-8601 ``confirmed_at`` to a tz-aware UTC datetime,
    or None if missing/empty/unparseable (wave 1p457). Trailing ``Z`` is accepted;
    a naive timestamp is assumed UTC."""
    if not isinstance(value, str) or not value.strip():
        return None
    s = value.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        return None
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def _unique_confirmation_count(
    entry: dict, as_of: datetime | None = None, valid_days: int = 0,
) -> tuple[int, list[str]]:
    """Return (unique_email_count, list_of_confirmer_names).

    Wave 1p457 — when ``valid_days`` > 0, a confirmation counts only if its
    ``confirmed_at`` parses AND is no older than ``valid_days`` relative to
    ``as_of`` (default: now). Stale/unparseable confirmations are dropped from the
    count (fail-closed) but are NOT removed from ``confirmations[]`` — history is
    preserved. ``valid_days`` falsy → no expiry (legacy behavior). The
    ``(count, names)`` return shape is unchanged (1p44y reads it)."""
    cutoff: datetime | None = None
    if valid_days and valid_days > 0:
        ref = as_of or datetime.now(timezone.utc)
        cutoff = ref - timedelta(days=valid_days)
    seen_emails: set[str] = set()
    names: list[str] = []
    for c in entry.get("confirmations", []):
        email = c.get("git_user_email", "")
        if not email or email in seen_emails:
            continue
        if cutoff is not None:
            ts = _parse_confirmed_at(c.get("confirmed_at", ""))
            if ts is None or ts < cutoff:
                continue  # expired or unparseable — fail-closed
        seen_emails.add(email)
        names.append(c.get("git_user_name", email))
    return len(seen_emails), names


def _expired_confirmation_count(
    entry: dict, as_of: datetime | None, valid_days: int,
) -> int:
    """Count unique confirmer emails whose confirmations are ALL expired/unparseable
    (wave 1p457). Used only for the gate-failure message detail; 0 when expiry off."""
    if not valid_days or valid_days <= 0:
        return 0
    ref = as_of or datetime.now(timezone.utc)
    cutoff = ref - timedelta(days=valid_days)
    fresh: set[str] = set()
    stale: set[str] = set()
    for c in entry.get("confirmations", []):
        email = c.get("git_user_email", "")
        if not email:
            continue
        ts = _parse_confirmed_at(c.get("confirmed_at", ""))
        (fresh if (ts is not None and ts >= cutoff) else stale).add(email)
    return len(stale - fresh)


# Wave 1p44y — bot / no-reply author addresses that must not count as confirmable
# reviewers (they inflate the install-derived confirmation threshold but can never
# actually confirm a finding).
_BOT_EMAIL_RE = re.compile(r"(?:noreply|no-reply|\[bot\]|\+bot@|@bots?\.)", re.IGNORECASE)


def _confirmable_reviewer_emails(root: Path, days: int = 365) -> set[str]:
    """Return recent, non-bot committer/author emails — the reviewers who could
    plausibly confirm a false positive (wave 1p44y).

    Used to clamp the required-confirmation threshold DOWN (never up) so a lone
    active maintainer is not deadlocked by a threshold inflated by bots/inactive
    co-authors. Returns an empty set when git history is unavailable (then the
    caller leaves the policy threshold unchanged and relies on override_reason)."""
    try:
        result = subprocess_util.isolated_run(
            ["git", "log", f"--since={days} days ago", "--format=%ae%n%ce"],
            cwd=root, capture_output=True, text=True, check=False,
        )
    except Exception:
        return set()
    if result.returncode != 0:
        return set()
    emails: set[str] = set()
    for line in result.stdout.splitlines():
        email = line.strip().lower()
        if email and not _BOT_EMAIL_RE.search(email):
            emails.add(email)
    return emails


# ---------------------------------------------------------------------------
# Main validator
# ---------------------------------------------------------------------------

# Minimum file count before the parallel scan path is engaged.
_PARALLEL_SCAN_THRESHOLD = 50

# ── Wave 1p44s — scan_file_raw input guards ──────────────────────────────────
# Real credential tokens are short and live in normal-length lines of text files,
# so these generous caps skip the pathological inputs (multi-MB minified lines,
# oversized generated assets, binary blobs) that pin a worker and drive full-scan
# wall-clock time, WITHOUT weakening detection on in-bounds files. Framework-owned
# and tunable here in one place.
#
# Per-line length cap (characters). Generous on purpose: the longest real
# single-line secrets (an RSA-4096 PEM is ~3.2 KB, long JWTs a few KB) stay well
# under this, while multi-MB minified/generated lines are skipped.
MAX_LINE_BYTES = 32 * 1024
# Per-file size cap (bytes). Files above this are generated/data artifacts, not
# hand-authored source carrying a hidden credential.
MAX_FILE_BYTES = 5 * 1024 * 1024
# Bytes sniffed from the file head for NUL-byte binary detection.
BINARY_SNIFF_BYTES = 8192
_ZIP_LOCAL_HEADER_SIZE = 30
_ZIP_DIRECTORY_HEADER_SIZE = 46
_ZIP_END_RECORD = struct.Struct("<4s4H2IH")
_ZIP_MAX_COMMENT = 65535
# Wave 1p5qp: extension-based fast-skip — checked BEFORE stat/read so known-binary
# and data artifacts (LanceDB segments, archives, shared objects, media, model
# weights) never reach the per-file NUL-byte sniff. Field report (091yo): the
# 8 KB-per-file sniff over ~300 such files made docs-lint / wave_* tools spin (~54s).
_BINARY_SKIP_EXTENSIONS = frozenset({
    ".zip", ".gz", ".tar", ".tgz", ".bz2", ".xz", ".7z", ".rar", ".zst",
    ".so", ".dylib", ".dll", ".a", ".o", ".obj", ".lib", ".node", ".wasm",
    ".lance",  # LanceDB segment files
    ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".ico", ".webp", ".tif", ".tiff", ".svgz",
    ".pdf", ".woff", ".woff2", ".ttf", ".otf", ".eot",
    ".mp3", ".mp4", ".mov", ".avi", ".mkv", ".wav", ".flac", ".ogg", ".webm",
    ".pyc", ".pyo", ".whl", ".egg", ".bin", ".dat", ".db", ".sqlite", ".sqlite3",
    ".onnx", ".pt", ".pth", ".safetensors", ".npy", ".npz", ".parquet", ".arrow", ".feather",
    ".class", ".jar", ".war",
})


def _is_binary_path(file_path: Path) -> bool:
    """True when the path's extension marks it binary/data — including VERSIONED
    shared objects like ``libfoo.so.13`` / ``libbar.dylib.1`` (wave 1p5rd), whose
    ``Path.suffix`` is the trailing version (``.13``) rather than ``.so``. A
    ``.so``/``.dylib``/``.dll`` component followed only by numeric version segments
    counts; ``foo.so.txt`` does not (still scanned)."""
    if file_path.suffix.lower() in _BINARY_SKIP_EXTENSIONS:
        return True
    suffixes = [s.lower() for s in file_path.suffixes]
    for i, s in enumerate(suffixes):
        if s in (".so", ".dylib", ".dll"):
            trailing = suffixes[i + 1:]
            if all(t[1:].isdigit() for t in trailing):  # empty trailing → plain .so
                return True
    return False


def _has_zip_structure(archive, size: int) -> bool:
    """Recognize the metadata of an ordinary single-disk ZIP in at most 65,655 bytes."""
    local = archive.read(_ZIP_LOCAL_HEADER_SIZE)
    if len(local) != _ZIP_LOCAL_HEADER_SIZE or local[:4] != b"PK\x03\x04":
        return False
    name_size, extra_size = struct.unpack_from("<HH", local, 26)
    member_start = _ZIP_LOCAL_HEADER_SIZE + name_size + extra_size
    tail_start = size - _ZIP_END_RECORD.size
    archive.seek(tail_start)
    tail = archive.read(_ZIP_END_RECORD.size)
    footer = 0
    if tail[:4] != b"PK\x05\x06" or tail[-2:] != b"\x00\x00":
        tail_start = max(0, tail_start - _ZIP_MAX_COMMENT)
        archive.seek(tail_start)
        tail = archive.read(size - tail_start)
        footer = tail.rfind(b"PK\x05\x06")
    if footer < 0 or len(tail) - footer < _ZIP_END_RECORD.size:
        return False
    _, disk, directory_disk, disk_entries, entries, directory_size, directory_start, comment_size = (
        _ZIP_END_RECORD.unpack_from(tail, footer)
    )
    if (
        disk != 0 or directory_disk != 0 or entries == 0 or entries != disk_entries
        or entries * _ZIP_DIRECTORY_HEADER_SIZE > directory_size
        or directory_start < member_start
        or directory_start + directory_size != tail_start + footer
        or footer + _ZIP_END_RECORD.size + comment_size != len(tail)
    ):
        return False
    archive.seek(directory_start)
    central = archive.read(_ZIP_DIRECTORY_HEADER_SIZE)
    if len(central) != _ZIP_DIRECTORY_HEADER_SIZE or central[:4] != b"PK\x01\x02":
        return False
    entry_name, entry_extra, entry_comment, entry_disk = struct.unpack_from("<4H", central, 28)
    member_offset = struct.unpack_from("<I", central, 42)[0]
    compressed_size = struct.unpack_from("<I", central, 20)[0]
    return (
        name_size > 0 and entry_name == name_size and entry_disk == 0 and member_offset == 0
        and _ZIP_DIRECTORY_HEADER_SIZE + entry_name + entry_extra + entry_comment <= directory_size
        and member_start + compressed_size <= directory_start
    )


def _is_oversized_zip(path: Path, size: int) -> bool:
    """Classify one regular file without following a replaced final path."""
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0)
    flags |= getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    try:
        entry = path.lstat()
        if (
            not stat.S_ISREG(entry.st_mode)
            or getattr(entry, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
            or entry.st_size != size
        ):
            return False
        with os.fdopen(os.open(path, flags), "rb", buffering=0) as archive:
            opened = os.fstat(archive.fileno())
            if not stat.S_ISREG(opened.st_mode) or not os.path.samestat(entry, opened):
                return False
            if opened.st_size != size or opened.st_mtime_ns != entry.st_mtime_ns:
                return False
            if not _has_zip_structure(archive, size):
                return False
            current = path.lstat()
            return (
                stat.S_ISREG(current.st_mode)
                and not getattr(current, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
                and os.path.samestat(entry, current)
                and current.st_size == size and current.st_mtime_ns == entry.st_mtime_ns
            )
    except OSError:
        return False


# ── Wave 1p44s (AC-9) — skip visibility ──────────────────────────────────────
# Files skipped by the size/binary guards must be SURFACED, never silent, so a
# real secret in a skipped file leaves a trace. Two channels:
#   1. A per-skip stderr line (the authoritative, process-safe record — emitted
#      from whichever process does the skip, so parallel-worker skips are visible).
#   2. An in-process list (serial path + tests) for a queryable count/paths;
#      reset at the start of each check_hardcoded_secrets run so it stays bounded.
_SCANNER_SKIPS: list[dict] = []

# Wave 1x5tr (delivery review) — paths whose scan outcomes were NOT durably
# published by the last run: a guard-skipped path the ledger cannot name, or
# every path the run evaluated when publication itself failed (a failed clear
# must be retried too, or its stale row outlives every later cache hit).
# `scan_secrets.update_secrets_scan` and `run_secrets_scan` leave these out of
# the scan cache so the next run re-observes and republishes them instead of
# cache-hitting an outcome the ledger never learned about. Reset per run.
_SCANNER_SKIPS_UNPUBLISHED: list[str] = []


def unpublished_scanner_skips() -> list[str]:
    """Sorted, de-duplicated paths whose scan outcomes the last run failed to publish."""
    return sorted(set(_SCANNER_SKIPS_UNPUBLISHED))

# Wave 1x4ol (1x4ok) — per-file cost report. For each scanned file, the single
# most expensive rule and its wall time, so the next runaway pattern is named
# by a report rather than found by an investigation. Filled by
# check_hardcoded_secrets from the 4th element scan_file_raw returns (the
# serial path and the spawn workers both carry it), reset per run like the
# skips list. Measurement only: nothing is skipped or bounded on its basis.
_SCANNER_COSTS: list[dict] = []
COST_REPORT_TOP_N = 5


def most_expensive_rules(top_n: int = COST_REPORT_TOP_N) -> list[dict]:
    """Top-N (file, rule, seconds) rows from the last run, most costly first."""
    return sorted(_SCANNER_COSTS, key=lambda d: -d["seconds"])[:top_n]


def _record_scan_skip(rel: str, reason: str, detail: str, *, verified_asset: bool = False) -> None:
    """Record and surface a guard skip (wave 1p44s AC-9)."""
    _SCANNER_SKIPS.append({"file": rel, "reason": reason, "detail": detail})
    try:
        if verified_asset:
            print(f"secrets-scan: {rel} verified against the manifest (binary asset)", file=sys.stderr, flush=True)
            return
        print(
            f"secrets-scan: SKIPPED {rel} ({reason}: {detail}) "
            f"— NOT scanned for secrets",
            file=sys.stderr, flush=True,
        )
    except Exception:
        pass


# Module-level globals populated by _worker_init_secrets_scanner in spawned
# worker processes. Always None in the parent process.
_WORKER_COMPILED_RULES: list | None = None
_WORKER_GLOBAL_ALLOWLIST_PATHS: list[str] | None = None
_WORKER_FRAMEWORK_ALLOWLIST: set[str] | None = None
_WORKER_POLICY: dict | None = None  # wave 1p44w — policy flags for rule filters
_WORKER_GLOBAL_REGEXES: list | None = None     # wave 1p456 — global value-filter
_WORKER_GLOBAL_STOPWORDS: list | None = None   # wave 1p456 — global value-filter


def _worker_init_secrets_scanner(
    scripts_dir: str,
    raw_rules: list,
    global_allowlist_paths: list,
    framework_allowlist_list: list,
    policy: dict | None = None,
    global_regexes: list | None = None,
    global_stopwords: list | None = None,
) -> None:
    """ProcessPoolExecutor initializer for parallel secrets-scan workers.

    Fires once per worker process at startup, before the first task.
    Compiles rule patterns from raw data (list of tuples with pattern string)
    and caches them in module globals so scan_file_raw avoids per-task
    re-compilation — the dominant per-file cost on large rulesets.

    raw_rules: list of (rule_id, keywords, pattern_str, al_paths, al_regexes, cel_filter)
    framework_allowlist_list: framework allowlist entries as a list (set serialized for pickle).
    """
    global _WORKER_COMPILED_RULES, _WORKER_GLOBAL_ALLOWLIST_PATHS, _WORKER_FRAMEWORK_ALLOWLIST
    global _WORKER_POLICY, _WORKER_GLOBAL_REGEXES, _WORKER_GLOBAL_STOPWORDS
    import sys as _sys, re as _re
    if scripts_dir not in _sys.path:
        _sys.path.insert(0, scripts_dir)
    compiled = []
    for rule_id, keywords, pattern_str, al_paths, al_regexes, cel_filter_expr in raw_rules:
        try:
            pattern = _re.compile(pattern_str)
        except _re.error:
            continue
        compiled.append((rule_id, keywords, pattern, al_paths, al_regexes, cel_filter_expr))
    _WORKER_COMPILED_RULES = compiled
    _WORKER_GLOBAL_ALLOWLIST_PATHS = global_allowlist_paths
    _WORKER_FRAMEWORK_ALLOWLIST = set(framework_allowlist_list)
    _WORKER_POLICY = policy
    _WORKER_GLOBAL_REGEXES = global_regexes
    _WORKER_GLOBAL_STOPWORDS = global_stopwords
    # ppid watchdog — same pattern as graph_indexer: daemon thread polls
    # os.getppid() and exits if the parent dies to avoid orphan workers on macOS.
    try:
        import threading as _t, time as _time, os as _os
        def _ppid_watchdog() -> None:
            try:
                orig_ppid = _os.getppid()
            except Exception:
                return
            while True:
                _time.sleep(2.0)
                try:
                    cur_ppid = _os.getppid()
                except Exception:
                    return
                if cur_ppid != orig_ppid or cur_ppid == 1:
                    try:
                        print(
                            f"secrets-scan: [worker pid={_os.getpid()}] parent died "
                            f"(ppid {orig_ppid} -> {cur_ppid}); exiting",
                            file=_sys.stderr, flush=True,
                        )
                    except Exception:
                        pass
                    _os._exit(0)
        _t.Thread(target=_ppid_watchdog, daemon=True, name="ppid-watchdog").start()
    except Exception:
        pass


def _scan_with_outcome(*args, return_cost: bool = False, record_root: Path | None = None) -> tuple:
    """Internal transport; the public raw scanner still returns three values."""
    before_skips, before_costs = len(_SCANNER_SKIPS), len(_SCANNER_COSTS)
    outcome = {"complete": False}
    result = scan_file_raw(*args, _outcome=outcome, record_root=record_root)
    outcome["skips"] = _SCANNER_SKIPS[before_skips:]
    cost = (
        _SCANNER_COSTS[-1]
        if return_cost and len(_SCANNER_COSTS) > before_costs else None
    )
    return (*result, cost, outcome)


def _scan_file_secrets_worker(args: tuple) -> tuple:
    """Worker task: scan one file using initializer-compiled globals.

    ``args`` is ``(path, rel)`` or ``(path, rel, record_root)``; the record root
    (wave 200xy, 200v1) is set for a record document, read through the
    member-doc rule."""
    file_path_str, rel = args[0], args[1]
    record_root_str = args[2] if len(args) > 2 else None
    from pathlib import Path as _Path
    return _scan_with_outcome(
        _Path(file_path_str), rel,
        _WORKER_COMPILED_RULES,
        _WORKER_GLOBAL_ALLOWLIST_PATHS,
        _WORKER_FRAMEWORK_ALLOWLIST,
        _WORKER_POLICY,
        _WORKER_GLOBAL_REGEXES,
        _WORKER_GLOBAL_STOPWORDS,
        return_cost=True,
        record_root=_Path(record_root_str) if record_root_str else None,
    )


def _scan_file_secrets_batch_worker(batch_args: list) -> list:
    """Worker task: scan a batch of files — amortizes IPC overhead per batch."""
    return [_scan_file_secrets_worker(args) for args in batch_args]


# Wave 1p44v — leading inline-comment tokens by file extension. Best-effort
# triage signal only (in_comment): a commented-out secret is still a leak, so the
# flag is recorded for the reviewer and never auto-suppresses. Unknown extensions
# default to not-a-comment; no block-comment parsing.
_LINE_COMMENT_TOKENS: dict[str, tuple[str, ...]] = {
    ".py": ("#",), ".rb": ("#",), ".sh": ("#",), ".bash": ("#",), ".zsh": ("#",),
    ".yaml": ("#",), ".yml": ("#",), ".toml": ("#",), ".cfg": ("#",), ".conf": ("#",),
    ".ini": ("#", ";"), ".pl": ("#",), ".pm": ("#",), ".r": ("#",), ".tf": ("#",),
    ".js": ("//",), ".jsx": ("//",), ".ts": ("//",), ".tsx": ("//",), ".mjs": ("//",),
    ".cjs": ("//",), ".java": ("//",), ".c": ("//",), ".h": ("//",), ".cpp": ("//",),
    ".hpp": ("//",), ".cc": ("//",), ".cs": ("//",), ".go": ("//",), ".rs": ("//",),
    ".swift": ("//",), ".kt": ("//",), ".kts": ("//",), ".scala": ("//",),
    ".php": ("//", "#"), ".sql": ("--",), ".lua": ("--",), ".hs": ("--",),
    ".clj": (";",), ".lisp": (";",), ".el": (";",),
}


def _line_is_comment(rel: str, line: str) -> bool:
    """Return True if *line* begins with the leading comment token for *rel*'s
    extension (wave 1p44v). Unknown extensions → False; flag only, never suppress."""
    tokens = _LINE_COMMENT_TOKENS.get(Path(rel).suffix.lower())
    if not tokens:
        return False
    stripped = line.lstrip()
    return any(stripped.startswith(tok) for tok in tokens)


def _format_jwt_exp(secret: str) -> str | None:
    """Wave 1p44w — if *secret* is a decodable JWT with an `exp` claim, return a
    human-readable UTC expiry (suffixed ``(EXPIRED)`` when past), else None.

    Surfacing only — the reviewer sees expiry context; suppression stays
    policy-gated in the rule filter. Fail-safe: never raises."""
    exp = _jwt_exp_claim(secret)
    if exp is None:
        return None
    try:
        when = datetime.fromtimestamp(exp, tz=timezone.utc)
    except (OverflowError, OSError, ValueError):
        return None
    stamp = when.strftime("%Y-%m-%dT%H:%M:%SZ")
    return f"{stamp} (EXPIRED)" if when < datetime.now(timezone.utc) else stamp


def _valid_upstream_result(result: object, content: str, rel: str, rule_ids: set[str]) -> bool:
    """Treat malformed worker findings as incomplete, never as clean coverage."""
    import math
    if not isinstance(result, dict) or type(result.get("complete")) is not bool or not isinstance(result.get("findings"), list):
        return False
    if len(result["findings"]) > 20000 or not isinstance(result.get("diagnostics"), list):
        return False
    costs = result.get("costs", {})
    if not isinstance(costs, dict) or any(k not in rule_ids or type(v) not in (int, float) or not math.isfinite(v) or v < 0 for k, v in costs.items()):
        return False
    size = len(content.encode("utf-8", "surrogateescape"))
    def valid_finding(item):
        if not isinstance(item, dict) or item.get("rule_id") not in rule_ids:
            return False
        match, location = item.get("match"), item.get("location")
        if not isinstance(match, dict) or any(not isinstance(match.get(k), str) for k in ("full", "value", "line")):
            return False
        if not isinstance(location, dict) or location.get("path") != rel:
            return False
        if any(type(location.get(k)) is not int or location[k] < 0 for k in ("start_line", "end_line", "start_column", "end_column")):
            return False
        return type(item.get("_start")) is int and type(item.get("_end")) is int and 0 <= item["_start"] <= item["_end"] <= size
    for finding in result["findings"]:
        if not valid_finding(finding):
            return False
        sets = finding.get("component_sets", [])
        if not isinstance(sets, list) or len(sets) > 100:
            return False
        for group in sets:
            if not isinstance(group, dict) or not isinstance(group.get("components"), list) or len(group["components"]) > 64:
                return False
            if any(not valid_finding(c) or c.get("component_sets") for c in group["components"]):
                return False
    return True


def _upstream_path_excluded(rel: str, policy: dict, paths: list[str]) -> bool:
    """Run imported path expressions inside the same bounded offline worker."""
    if not paths:
        return False
    from .betterleaks_worker import worker_request, WorkerError
    config = policy["_betterleaks_config"]
    result = worker_request("path_excluded", {
        "config": {**config, "allowlist": {**config.get("allowlist", {}), "paths": paths}},
        "cache_key": policy.get("_betterleaks_cache_key", ""), "path": rel,
    })
    if type(result) is not dict or set(result) != {"excluded"} or type(result["excluded"]) is not bool:
        raise WorkerError("worker_protocol")
    return result["excluded"]


def _scan_upstream_raw(content, rel, lines, policy, global_regexes, global_stopwords, *, metadata_only=False, outcome=None):
    """Adapt isolated upstream findings to the existing private triage contract."""
    from .betterleaks_worker import worker_request
    try:
        result = worker_request("scan", {
            "config": {**policy["_betterleaks_config"], "allowlist": {
                **policy["_betterleaks_config"].get("allowlist", {}),
                "regexes": global_regexes or [], "stopwords": global_stopwords or []}},
            "cache_key": policy.get("_betterleaks_cache_key", ""),
            "content": content, "path": rel, "metadata_only": metadata_only,
        })
        if not _valid_upstream_result(result, content, rel, {r["id"] for r in policy["_betterleaks_config"]["rules"]}):
            raise ValueError("invalid_worker_result")
    except Exception as exc:
        _record_scan_skip(rel, "upstream scan incomplete", getattr(exc, "code", "worker_failure"))
        return []
    if not result["complete"]:
        # Change 22r96: a deterministic work limit is named by a fixed detail
        # chosen by exact membership; worker text is never copied.
        from scanner_skips import work_limit_detail
        _record_scan_skip(rel, "upstream scan incomplete",
                          work_limit_detail(result["diagnostics"]) or "detection_or_filter_work_incomplete")
    if outcome is not None:
        outcome["complete"] = result["complete"]
    costs = result.get("costs", {})
    if costs:
        rid, duration = max(costs.items(), key=lambda item: item[1])
        _SCANNER_COSTS.append({"file": rel, "rule": rid, "seconds": round(duration, 6), "rules_timed": len(costs)})
    findings = result["findings"]
    # Redact every known match/component on a displayed line, not just the hit
    # being reported. Otherwise a second token on that line leaks through prose.
    raw = content.encode("utf-8", "surrogateescape")
    line_starts = [0] + [m.end() for m in re.finditer(b"\n", raw)]
    spans = set()
    for finding in findings:
        for item in [finding] + [c for group in finding.get("component_sets", []) for c in group["components"]]:
            spans.add((item["_start"], item["_end"]))
    def safe_line(number, fallback):
        if number <= 0 or number > len(line_starts):
            return redact(fallback)
        start = line_starts[number - 1]
        end = line_starts[number] if number < len(line_starts) else len(raw)
        intervals = sorted((max(a, start), min(b, end)) for a, b in spans if a < end and start < b)
        chunks = []
        cursor = start
        for a, b in intervals:
            if b <= cursor:
                continue
            if a > cursor:
                chunks.append(raw[cursor:a])
            chunks.append(b"****")
            cursor = b
        chunks.append(raw[cursor:end])
        return b"".join(chunks).decode("utf-8", "replace").strip()
    hits = []
    for finding in findings:
        rid = finding["rule_id"]
        secret = finding["match"]["value"]
        full = finding["match"]["full"]
        number = finding["location"]["start_line"]
        line = lines[number - 1] if 0 < number <= len(lines) else full
        # These two policies predate the profile and remain Wavefoundry-owned.
        if rid == "generic-api-key" and (rel.endswith((".md", ".markdown")) or rel.startswith("docs/") or "/docs/" in rel):
            from .secret_tokenizer import entropy
            if entropy(secret) <= 4.2 and len(line.split()) >= 5:
                continue
        expiry = _format_jwt_exp(secret)
        if rid == "jwt" and policy.get("suppress_expired_jwts") and expiry and expiry.endswith("(EXPIRED)"):
            continue
        suppressed, suppress_error = check_inline_suppression(line)
        if suppressed and not suppress_error:
            continue
        hit = {"rule_id": rid, "line_no": number, "matched_text": full,
            "redacted_match": redact(full), "redacted_line": safe_line(number, full),
            "line_hash": _hash_line(line), "context_hash": _hash_context(lines, number),
            "in_comment": _line_is_comment(rel, line), "suppress_error": suppress_error}
        if expiry:
            hit["exp_date"] = expiry
        hits.append(hit)
    return hits


def scan_file_raw(
    file_path: Path,
    rel: str,
    compiled_rules: list,
    global_allowlist_paths: list[str],
    framework_allowlist: set[str],
    policy: dict | None = None,
    global_regexes: list[str] | None = None,
    global_stopwords: list[str] | None = None,
    *,
    _outcome: dict | None = None,
    record_root: Path | None = None,
) -> tuple[list[str], str | None, list[dict]]:
    """Scan a single file for raw rule hits and process-local instrumentation.

    Returns (lines, file_sha256_or_None, raw_hits).
    raw_hits: one dict per match that survived CEL + allowlist filtering.
    suppress_error=None means a valid (non-suppressed) hit needing exception lookup.
    suppress_error set means a bare-suppression lint error to report as a failure.
    Cleanly suppressed lines (wavefoundry-ignore with a reason) are excluded entirely.
    The internal outcome distinguishes complete empty text from skipped/unreadable
    candidates without changing the three-value return contract.

    ``record_root`` (wave 200xy, 200v1): set when ``file_path`` is a record
    document; it is then probed with ``lstat`` (never a following ``stat``),
    the size guard runs on that ``lstat`` before any read, and the bytes come
    from the member-doc rule. A refusal is surfaced through the skip channel
    with a path-free cause class and never yields text.
    """
    if _outcome is not None:
        _outcome["complete"] = False
    upstream = bool(policy and policy.get("_betterleaks_config"))
    if upstream:
        try:
            if _upstream_path_excluded(rel, policy, global_allowlist_paths):
                if _outcome is not None:
                    _outcome["complete"] = True  # Explicit current policy exclusion.
                return [], None, []
        except Exception as exc:
            # Change 22r96: a path-check timeout is told apart from a scan-time
            # timeout, because a path entry cannot clear the check that evaluates it.
            from scanner_skips import PATH_CHECK_TIMEOUT_DETAIL, SCAN_TIMEOUT_DETAIL
            code = getattr(exc, "code", "worker_failure")
            _record_scan_skip(rel, "upstream scan incomplete",
                              PATH_CHECK_TIMEOUT_DETAIL if code == SCAN_TIMEOUT_DETAIL else code)
            return [], None, []
    elif _path_matches_allowlist(rel, global_allowlist_paths):
        if _outcome is not None:
            _outcome["complete"] = True
        return [], None, []
    # Wave 1p5qp — extension fast-skip BEFORE any stat/read: known-binary/data
    # artifacts (archives, shared objects, LanceDB segments, media, model weights)
    # never reach the per-file NUL-byte sniff. Field report 091yo: the 8 KB sniff
    # over ~300 such files made docs-lint / wave_* tools spin (~54s).
    if _is_binary_path(file_path):
        from .secret_tokenizer import AssetError, verify_target_asset
        try:
            verified = verify_target_asset(file_path, rel)
        except AssetError as exc:
            _record_scan_skip(rel, "packaged asset verification failed", f"{exc}; restore the shipped scan asset and manifest")
            return [], None, []
        _record_scan_skip(rel, "binary file (extension)", "".join(file_path.suffixes).lower() or file_path.name,
                          verified_asset=verified)
        hits = _scan_upstream_raw("", rel, [], policy, global_regexes, global_stopwords, metadata_only=True, outcome=_outcome) if upstream and file_path.is_file() else []
        return [], None, hits
    # Wave 1p44s — input guards BEFORE reading the file. Each returns the same
    # ([], None, []) shape as a clean skip so phase-2 short-circuits without a
    # stale-exception sweep (AC-5). Size/binary skips are surfaced (AC-9).
    record_data: bytes | None = None
    if record_root is not None:
        try:
            entry = os.lstat(file_path)
        except FileNotFoundError:
            return [], None, []  # vanished mid-scan: treat as a clean skip
        except OSError:
            _record_scan_skip(rel, RECORD_REFUSED_SKIP_REASON, RECORD_CAUSE_UNREADABLE)
            return [], None, []
        if not stat.S_ISREG(entry.st_mode):
            _record_scan_skip(rel, RECORD_REFUSED_SKIP_REASON, RECORD_CAUSE_LINK)
            return [], None, []
        size = entry.st_size
    else:
        try:
            size = file_path.stat().st_size
        except FileNotFoundError:
            return [], None, []  # Publication confirms absence before clearing history.
        except OSError:
            _record_scan_skip(rel, "input unreadable", "stat_failed")
            return [], None, []
    if size > MAX_FILE_BYTES:
        if record_root is None and _is_oversized_zip(file_path, size):
            _record_scan_skip(rel, "binary file", "ZIP archive metadata recognized; contents omitted")
            hits = _scan_upstream_raw(
                "", rel, [], policy, global_regexes, global_stopwords, metadata_only=True, outcome=_outcome
            ) if upstream else []
            return [], None, hits
        _record_scan_skip(rel, "file too large", f"{size} bytes > {MAX_FILE_BYTES} cap")
        return [], None, []
    if record_root is not None:
        from lifecycle_gate_support import MemberDocRefused, _read_member_doc_bytes

        try:
            record_data = _read_member_doc_bytes(file_path.parent, file_path, root=record_root)
        except MemberDocRefused as exc:
            _record_scan_skip(rel, RECORD_REFUSED_SKIP_REASON, _refusal_cause(exc))
            return [], None, []
        except FileNotFoundError:
            return [], None, []  # disappeared between lstat and read: clean skip
        except OSError:
            _record_scan_skip(rel, RECORD_REFUSED_SKIP_REASON, RECORD_CAUSE_UNREADABLE)
            return [], None, []
    try:
        if record_data is not None:
            head = record_data
        else:
            with file_path.open("rb") as handle:
                head = handle.read(MAX_FILE_BYTES + 1)
        if len(head) > MAX_FILE_BYTES:
            _record_scan_skip(rel, "file too large", "file grew beyond the read limit")
            return [], None, []
        if b"\x00" in head[:BINARY_SNIFF_BYTES]:
            _record_scan_skip(
                rel, "binary file", f"NUL byte in first {BINARY_SNIFF_BYTES} bytes"
            )
            hits = _scan_upstream_raw("", rel, [], policy, global_regexes, global_stopwords, metadata_only=True, outcome=_outcome) if upstream else []
            return [], None, hits
    except FileNotFoundError:
        return [], None, []
    except OSError:
        _record_scan_skip(rel, "input unreadable", "read_failed")
        return [], None, []
    try:
        content = head.decode("utf-8", errors="replace").replace("\r\n", "\n").replace("\r", "\n")
    except Exception:
        _record_scan_skip(rel, "input unreadable", "decode_failed")
        return [], None, []
    if upstream:
        # Replacement decoding can grow invalid bytes threefold. Check the
        # engine's own fixed limits on the exact text that would be sent, so
        # the outcome names the limit instead of a worker refusal or "retry".
        from scanner_skips import DECODED_TOO_LARGE_REASON, TOO_MANY_LINES_REASON
        from .betterleaks_engine import MAX_CONTENT_BYTES, MAX_LINES, exceeded_input_limit
        limit = exceeded_input_limit(content)
        if limit == "decoded_size":
            _record_scan_skip(rel, DECODED_TOO_LARGE_REASON,
                              f"{len(content.encode('utf-8'))} bytes > {MAX_CONTENT_BYTES} decoded cap")
            return [], None, []
        if limit == "line_count":
            _record_scan_skip(rel, TOO_MANY_LINES_REASON,
                              f"{content.count(chr(10))} newlines > {MAX_LINES} cap")
            return [], None, []

    lines = content.splitlines()
    long_lines = [i for i, line in enumerate(lines, 1) if len(line) > MAX_LINE_BYTES]
    if long_lines and not upstream:
        _record_scan_skip(
            rel, "line too long",
            f"{len(long_lines)} line(s) over {MAX_LINE_BYTES} characters; first at {long_lines[0]}",
        )
    content_lower = content.lower()
    if not framework_allowlist:
        file_sha256 = None
    elif record_data is not None:
        # The bytes already read under the member-doc rule, hashed as _sha256_file does.
        file_sha256 = hashlib.sha256(record_data.replace(b"\r\n", b"\n")).hexdigest()
    else:
        file_sha256 = _sha256_file(file_path)
    if upstream:
        # The isolated full-fragment engine owns byte/line/match/time bounds.
        # Applying the legacy per-line omission would hide the rest of a bundle.
        lines = content.split("\n")
        if lines and not lines[-1]:
            lines.pop()
        return lines, file_sha256, _scan_upstream_raw(
            content, rel, lines, policy, global_regexes, global_stopwords, outcome=_outcome)
    # Wave 1p44w — policy flag a rule filter can read via attributes. Default off
    # ("") so an expired JWT still SURFACES; an opt-in policy enables suppression.
    _jwt_suppress = "1" if policy and policy.get("suppress_expired_jwts") else ""
    hits: list[dict] = []
    # Wave 1p44v — per-secret dedup. line_no → spans already recorded on that
    # line. When a later rule matches the SAME secret (an overlapping span on the
    # same line) we skip it, so one secret yields one finding instead of one per
    # matching rule. Keyed on position (not redacted_match) so two distinct
    # secrets that redact identically stay separate (AC-2); the first-matching
    # rule in ruleset order wins, making the result deterministic (AC-6).
    _kept_spans: dict[int, list[tuple[int, int]]] = {}
    # Wave 1x4ol — per-rule wall time for this file (measurement only). The
    # previous rule's clock is closed at the head of the next iteration and
    # once more after the loop, so no textual anchor inside the line loop is
    # needed.
    _rule_costs: dict[str, float] = {}
    _timing_rule: str | None = None
    _timing_t0 = 0.0

    for rule_id, keywords, pattern, al_paths, al_regexes, cel_filter_expr in compiled_rules:
        if _timing_rule is not None:
            _rule_costs[_timing_rule] = time.perf_counter() - _timing_t0
            _timing_rule = None
        if keywords and not any(kw in content_lower for kw in keywords):
            continue
        if _path_matches_allowlist(rel, al_paths):
            continue
        _timing_rule, _timing_t0 = rule_id, time.perf_counter()
        for line_no, line in enumerate(lines, start=1):
            # Wave 1p44s — skip pathological over-long lines (minified bundles,
            # generated lockfiles) before handing them to the rule regex. Real
            # credential tokens are short, but a long line can still contain one;
            # the partial-coverage record above keeps that omission visible.
            if len(line) > MAX_LINE_BYTES:
                continue
            m = pattern.search(line)
            if not m:
                continue
            matched_text = m.group(0)
            secret = m.group(1) if m.lastindex and m.lastindex >= 1 else matched_text
            if cel_filter_expr and eval_filter(
                cel_filter_expr, secret, matched_text, rel, line,
                attrs={"suppress_expired_jwts": _jwt_suppress},
            ):
                continue
            skip = False
            for al_regex in al_regexes:
                try:
                    if re.search(al_regex, matched_text) or re.search(al_regex, line):
                        skip = True
                        break
                except re.error:
                    pass
            if skip:
                continue
            # Wave 1p456 — global [allowlist] value-filter. Composes AFTER the
            # per-rule CEL filter and per-rule allowlist: a match surviving those
            # is still dropped if its VALUE is global structural noise (the WHOLE
            # value matches a global regex) or contains a global stopword.
            # Uses re.fullmatch (whole-value semantics) NOT re.search, so a real
            # secret that merely CONTAINS structural-noise text (e.g. a high-entropy
            # value containing the substring "false") is NOT over-suppressed — this
            # also defends against an un-anchored allowlist regex (delivery review,
            # wave 1p44n: the shipped `^true|false|null$` parses as three branches,
            # two of them unanchored).
            if global_regexes or global_stopwords:
                g_skip = False
                for g_regex in (global_regexes or ()):
                    try:
                        if re.fullmatch(g_regex, secret):
                            g_skip = True
                            break
                    except re.error:
                        pass
                if not g_skip and global_stopwords:
                    _sl = secret.lower()
                    for sw in global_stopwords:
                        if isinstance(sw, str) and sw.lower() in _sl:
                            g_skip = True
                            break
                if g_skip:
                    continue
            suppressed, suppress_error = check_inline_suppression(line)
            if suppressed and not suppress_error:
                continue  # valid suppression with reason — skip entirely
            # Wave 1p44v — dedup: if an earlier rule already recorded an
            # overlapping span on this line, it is the same secret → skip.
            start, end = m.start(), m.end()
            spans = _kept_spans.setdefault(line_no, [])
            if any(start < e0 and s0 < end for (s0, e0) in spans):
                continue
            spans.append((start, end))
            redacted_match = redact(matched_text)
            redacted_line = (line[:m.start()] + redacted_match + line[m.end():]).strip()
            hit = {
                "rule_id": rule_id,
                "line_no": line_no,
                "matched_text": matched_text,
                "redacted_match": redacted_match,
                "redacted_line": redacted_line,
                "line_hash": _hash_line(line),
                "context_hash": _hash_context(lines, line_no),
                "in_comment": _line_is_comment(rel, line),  # wave 1p44v — triage flag
                "suppress_error": suppress_error,  # None → normal hit; str → lint error
            }
            # Wave 1p44w — surface JWT expiry for reviewer triage (only set when the
            # secret decodes as a JWT carrying an exp claim; never for other rules).
            _exp_date = _format_jwt_exp(secret)
            if _exp_date:
                hit["exp_date"] = _exp_date
            hits.append(hit)

    if _timing_rule is not None:
        _rule_costs[_timing_rule] = time.perf_counter() - _timing_t0
    _top = max(_rule_costs.items(), key=lambda kv: kv[1], default=None)
    if _top:
        # Serial path: this is the parent's list. Worker path: the worker's own
        # list, which _scan_file_secrets_worker reads back and returns.
        _SCANNER_COSTS.append({"file": rel, "rule": _top[0],
                               "seconds": round(_top[1], 6),
                               "rules_timed": len(_rule_costs)})
    if _outcome is not None:
        _outcome["complete"] = bool(compiled_rules) and not long_lines
    return lines, file_sha256, hits


def _match_hits_for_file(
    rel: str,
    lines: list[str],
    file_sha256: str | None,
    hits: list[dict],
    exceptions: list[dict],
    framework_allowlist: set[str],
    required_confirmations: int,
    current_email: str,
    confirmation_valid_days: int = 0,
    as_of: datetime | None = None,
    prune_suppressed: bool = False,
    root: Path | None = None,
    mint_timestamp: datetime | None = None,
) -> tuple[list[str], bool]:
    """Serial exception matching for one file's pre-scanned hits.

    Returns (failures, exceptions_changed).
    Mutates exceptions in place (appending new entries, updating line drift).

    prune_suppressed: wave 1p4a2 — when True (full scan), drop ``pending`` entries the
        current ruleset no longer produces (line present, but not a hit this scan).

    root / mint_timestamp: wave 1p8l0 — new findings get a lifecycle-backed
        `<prefix>-sec` id (``_next_secret_finding_id``). ``root`` lets the
        lifecycle generator dedupe against on-disk wave/change/ADR ids;
        ``mint_timestamp`` pins the prefix for deterministic test output.
    """
    failures: list[str] = []
    exceptions_changed = False
    matched_ids: set[str] = set()

    for hit in hits:
        rule_id = hit["rule_id"]
        line_no = hit["line_no"]
        redacted_match = hit["redacted_match"]

        # Bare inline suppression (no reason) is a lint error, not a secret
        if hit["suppress_error"]:
            failures.append(f"{rel}:{line_no}: {hit['suppress_error']}")
            continue

        existing, line_drifted = _find_exception(
            exceptions, rel, line_no, rule_id, matched_ids,
            hit["line_hash"], hit["context_hash"],
        )
        if line_drifted:
            exceptions_changed = True

        if existing is None:
            # Check shipped framework allowlist before creating a pending entry.
            # Key is sha256:path:rule_id:line_hash — content-based so it survives
            # line number drift and handles identical lines at different positions.
            if file_sha256 and f"{file_sha256}:{rel}:{rule_id}:{hit['line_hash']}" in framework_allowlist:
                continue
            new_entry: dict[str, Any] = {
                "id": _next_secret_finding_id(
                    root if root is not None else Path("."),
                    exceptions,
                    timestamp=mint_timestamp,
                    entropy_slug=f"{rel}:{rule_id}:{hit['line_hash']}",
                ),
                "file": rel,
                "line": line_no,
                "line_hash": hit["line_hash"],
                "context_hash": hit["context_hash"],
                "rule_id": rule_id,
                "matched_text": hit["redacted_line"],
                "in_comment": hit.get("in_comment", False),  # wave 1p44v — triage context
                "status": "pending",
            }
            if hit.get("exp_date"):
                new_entry["exp_date"] = hit["exp_date"]  # wave 1p44w — JWT expiry context
            exceptions.append(new_entry)
            # Wave 1p4a2 — a freshly-created entry IS a current hit; register it in
            # matched_ids so the full-scan suppressed-pending sweep never prunes it.
            matched_ids.add(new_entry["id"])
            exceptions_changed = True
            failures.append(
                f"{rel}:{line_no}: [secrets] new match for rule '{rule_id}' "
                f"— appended to {SCAN_FINDINGS_PATH} with status 'pending' "
                f"(matched: {redacted_match})"
            )
            continue

        # Exact file/line/rule matches retain their existing triage identity.
        # Refresh observed evidence before the stale-line sweep: otherwise a
        # still-present hit is removed merely because surrounding text changed.
        # Classification, confirmations, overrides and history remain untouched.
        for key, value in (("line_hash", hit["line_hash"]),
                           ("context_hash", hit["context_hash"]),
                           ("matched_text", hit["redacted_line"])):
            if existing.get(key) != value:
                existing[key] = value
                exceptions_changed = True

        status = existing.get("status", "pending")

        if status == "pending":
            failures.append(
                f"{rel}:{line_no}: [secrets] rule '{rule_id}' — "
                f"exception status is 'pending'; run security reviewer to classify "
                f"(matched: {redacted_match})"
            )

        elif status == "false-positive":
            # Wave 1p44y — operator override: a non-empty override_reason dismisses
            # the finding (parity with the confirmed/suspected-secret dismissal in
            # server_impl._check_secrets_gate), even below the confirmation count.
            if existing.get("override_reason", "").strip():
                continue  # operator-dismissed false positive
            count, names = _unique_confirmation_count(
                existing, as_of, confirmation_valid_days
            )
            if count >= required_confirmations:
                pass  # suppressed
            else:
                names_str = ", ".join(names) if names else "(none)"
                # Wave 1p451 — both messages name the policy file + key, state the
                # threshold is operator-tunable and install-derived (committer count),
                # and point to the real escape paths (1p44y): another reviewer's
                # confirmation, lowering the threshold, or an override_reason. They no
                # longer instruct the impossible "needs N more from a different reviewer".
                _policy_hint = (
                    f"The threshold is `false_positive_confirmations_required` in "
                    f"{SCAN_RULES_PROJECT_PATH} (auto-detected from committer count at "
                    f"install, operator-tunable). To clear: add a confirmation from another "
                    f"reviewer, lower the threshold in {SCAN_RULES_PROJECT_PATH}, or set an "
                    f"`override_reason` on this finding in {SCAN_FINDINGS_PATH} to dismiss it."
                )
                # Wave 1p457 — when the re-open is caused by EXPIRED confirmations,
                # say so distinctly (separate from the never-confirmed wording).
                _expired = _expired_confirmation_count(
                    existing, as_of, confirmation_valid_days
                )
                _expiry_note = (
                    f" {_expired} prior confirmation(s) EXPIRED (older than "
                    f"{confirmation_valid_days} days); re-verification with a fresh dated "
                    f"confirmation is required."
                ) if _expired else ""
                if current_email and current_email in {
                    c.get("git_user_email", "") for c in existing.get("confirmations", [])
                }:
                    failures.append(
                        f"{rel}:{line_no}: [secrets] rule '{rule_id}' — false positive has "
                        f"{count} of {required_confirmations} confirmations (from: {names_str}). "
                        f"You have already confirmed.{_expiry_note} {_policy_hint}"
                    )
                else:
                    failures.append(
                        f"{rel}:{line_no}: [secrets] rule '{rule_id}' — unconfirmed false "
                        f"positive: {count} of {required_confirmations} confirmations "
                        f"(confirmed by: {names_str}).{_expiry_note} {_policy_hint}"
                    )

        elif status == "suspected-secret":
            failures.append(
                f"{rel}:{line_no}: [secrets] rule '{rule_id}' — "
                f"status is 'suspected-secret'; security reviewer must analyze and classify "
                f"as 'false-positive' or 'confirmed-secret' (matched: {redacted_match})"
            )

        elif status == "confirmed-secret":
            failures.append(
                f"{rel}:{line_no}: [secrets] rule '{rule_id}' — "
                f"confirmed secret present; wave close requires per-wave acknowledgment "
                f"(matched: {redacted_match})"
            )

    # Sweep stale exceptions for this file (line removed or content changed)
    if lines and _sweep_stale_exceptions(exceptions, rel, lines):
        exceptions_changed = True

    # Wave 1p4a2 — full-scan only: drop pending entries whose line still exists but
    # which the current ruleset no longer produces as a hit (now suppressed). Gated
    # to full scans by the caller so an incremental run never prunes an untouched file.
    if prune_suppressed and lines and _sweep_suppressed_pending(exceptions, rel, matched_ids):
        exceptions_changed = True

    return failures, exceptions_changed


def check_hardcoded_secrets(
    root: Path,
    scan_all: bool = False,
    files: list[Path] | None = None,
    max_workers: int = 1,
    as_of: datetime | None = None,
    record_only: bool = False,
    publish: bool = True,
    history_scope: str | None = None,
) -> list[str]:
    """Scan tracked/changed files for secrets matching the merged ruleset.

    Returns a list of error strings (empty = clean).

    record_only: wave 1p5pz — when True, secret *findings* (new/pending/suspected/
        confirmed/under-confirmed-false-positive, all tagged ``[secrets]``) are still
        detected and recorded to scan-findings.json, but are NOT returned as failures
        — lint errors, invalid configuration and incomplete eligible scans still fail.
        The findings gate is enforced at ``wf_close_wave`` (`_check_secrets_gate`), so
        docs-lint (post-edit hook, ``wf_validate_docs``, the upgrade docs gate) must not
        block on secret findings. A non-fatal stderr notice surfaces the recorded count.

    publish: False retains all findings in the returned assessment, even with
        record_only, and never writes findings or scanner observations.

    files: when provided, scan exactly these files instead of calling get_scan_files().
           Used by the incremental indexer path to pass pre-computed changed-file sets.
    max_workers: worker count for the parallel scan phase (phase 1). Set > 1 to
           parallelise regex matching across cores using ProcessPoolExecutor (spawn
           start method + initializer pattern). Exception matching (phase 2) is always
           serial. Falls back to serial scan on any spawn/IPC error.
    """
    # Wave 1p44s (AC-9) — reset the in-process skip ledger for this scan run so
    # its count/paths reflect only the current scan (serial path; parallel-worker
    # skips surface via the per-skip stderr line emitted in the worker process).
    _SCANNER_SKIPS.clear()
    _SCANNER_COSTS.clear()  # wave 1x4ol
    _SCANNER_SKIPS_UNPUBLISHED.clear()  # wave 1x5tr
    _FILESET_REFUSED.clear()  # wave 200xy (200v1)

    try:
        scanner_runtime_roots()
    except ValueError as exc:
        _SCANNER_SKIPS_UNPUBLISHED.extend(
            p.relative_to(root).as_posix() for p in (files or []) if p.is_relative_to(root)
        )
        return [f"secrets scan: invalid runtime directory declaration: {exc}"]

    rules, policy, load_errors = load_merged_ruleset(root)
    if load_errors:
        _SCANNER_SKIPS_UNPUBLISHED.extend(
            p.relative_to(root).as_posix() for p in (files if files is not None else get_scan_files(root, scan_all)) if p.is_relative_to(root))
        return load_errors
    if not rules:
        return []

    import indexer
    scanner_runtime = indexer._get_secrets_scanner()
    if scanner_runtime is None:
        return ["[scan-incomplete] Scanner identity unavailable."]
    scan_rules_identity = scanner_runtime._compute_rules_hash(root)

    required_confirmations: int = int(policy.get("false_positive_confirmations_required", 2))
    # Wave 1p457 — max age (days) of a false-positive confirmation; non-positive /
    # absent → 0 = no expiry (opt-out). `as_of` is the scan's reference "now"
    # (injectable by tests for deterministic age math).
    confirmation_valid_days: int = max(0, int(policy.get("confirmation_valid_days", 365)))
    scan_as_of: datetime = as_of or datetime.now(timezone.utc)
    global_allowlist_paths: list[str] = []
    # Wave 1p456 — the global [allowlist] value-filter (regexes + stopwords) was
    # authored but loaded nowhere; load it here so structural-noise values
    # ($VAR, {{template}}, %FMT%, /Users/…, stopword substrings) are suppressed
    # fleet-wide across every rule, not just per-rule allowlists.
    global_regexes: list[str] = []
    global_stopwords: list[str] = []

    if policy.get("_betterleaks_config"):
        # Use the same parsed snapshot as detection. A second failed parse must
        # never silently discard exclusions or turn incomplete work into clean.
        merged_allowlist = policy["_betterleaks_config"]["allowlist"]
        global_allowlist_paths = merged_allowlist["paths"]
        global_regexes = merged_allowlist["regexes"]
        global_stopwords = merged_allowlist["stopwords"]
    else:
        fw_path = root / SCAN_RULES_FRAMEWORK_PATH
        try:
            if fw_path.exists():
                fw_raw = _load_toml(fw_path)
                fw_allow = fw_raw.get("allowlist", {})
                global_allowlist_paths = list(fw_allow.get("paths", []))
                global_regexes = list(fw_allow.get("regexes", []))
                global_stopwords = list(fw_allow.get("stopwords", []))
        except Exception:
            pass

        proj_path = root / SCAN_RULES_PROJECT_PATH
        try:
            if proj_path.exists():
                proj_raw = _load_toml(proj_path)
                proj_allow = proj_raw.get("allowlist", {})
                global_allowlist_paths += list(proj_allow.get("paths", []))
                global_regexes += list(proj_allow.get("regexes", []))
                global_stopwords += list(proj_allow.get("stopwords", []))
        except Exception:
            pass

    if policy.get("_betterleaks_config"):
        # Validate the entire configuration before touching disposition history,
        # including rules that do not match any selected file.
        from .betterleaks_worker import worker_request, WorkerError
        policy["_betterleaks_config"]["allowlist"] = {
            "paths": global_allowlist_paths, "regexes": global_regexes, "stopwords": global_stopwords}
        try:
            worker_request("configure", {
                "config": policy["_betterleaks_config"],
                "cache_key": policy.get("_betterleaks_cache_key", ""),
            })
        except WorkerError as exc:
            _SCANNER_SKIPS_UNPUBLISHED.extend(
                p.relative_to(root).as_posix() for p in (files if files is not None else get_scan_files(root, scan_all)) if p.is_relative_to(root))
            return ["secrets scan: upstream configuration incomplete (" + exc.code + "); correct the configuration or restore its verified assets and retry"]

    exceptions = load_exceptions(root)
    exceptions_changed = False

    # Sweep findings for paths that now match the combined path allowlist.
    if policy.get("_betterleaks_config"):
        # Resolve all history exclusions before mutating any dispositions. A
        # timed-out path expression is incomplete work, never an exclusion.
        try:
            excluded_paths = {rel for rel in {e.get("file", "") for e in exceptions}
                              if _upstream_path_excluded(rel, policy, global_allowlist_paths)}
        except Exception as exc:
            _SCANNER_SKIPS_UNPUBLISHED.extend(
                p.relative_to(root).as_posix() for p in (files if files is not None else get_scan_files(root, scan_all)) if p.is_relative_to(root))
            return ["secrets scan: upstream path assessment incomplete (" + getattr(exc, "code", "worker_failure") + "); prior findings retained"]
        excluded = [e for e in exceptions if e.get("file", "") in excluded_paths]
    else:
        excluded = [e for e in exceptions if _path_matches_allowlist(e.get("file", ""), global_allowlist_paths)]
    if excluded:
        for e in excluded:
            exceptions.remove(e)
        exceptions_changed = True

    # Retire findings only for paths the shared runtime/lock policy excludes.
    lock_findings = [e for e in exceptions if is_scanner_excluded_path(str(e.get("file", "")))]
    if lock_findings:
        for e in lock_findings:
            exceptions.remove(e)
        exceptions_changed = True

    # Sweep findings for files that no longer exist on disk.
    deleted = [e for e in exceptions if not (root / e["file"]).exists()]
    if deleted:
        for e in deleted:
            exceptions.remove(e)
        exceptions_changed = True

    current_email = get_current_git_user_email(root)
    framework_allowlist = load_framework_scan_allowlist(root)

    # Wave 1p44y — clamp the false-positive confirmation threshold DOWN to the
    # count of currently-confirmable (recent, non-bot) reviewers, so a single
    # active maintainer is never blocked by a threshold inflated by bots/inactive
    # co-authors. Never raises the policy value (floor 1). Computed once, and only
    # when a false-positive entry actually exists (avoids a git call otherwise).
    effective_confirmations = required_confirmations
    if required_confirmations > 1 and any(
        e.get("status") == "false-positive" for e in exceptions
    ):
        confirmable = _confirmable_reviewer_emails(root)
        if confirmable:
            effective_confirmations = min(required_confirmations, max(1, len(confirmable)))

    # Pre-compile all rule patterns once — compiling per-file is the dominant cost.
    CompiledRule = tuple  # (rule_id, keywords, pattern, al_paths, al_regexes, cel_filter)
    compiled_rules: list[CompiledRule] = []
    # Wave 1p4a2 — track regex-compile failures. A rule that fails to compile is
    # silently dropped, so the scan runs with a DEGRADED ruleset; on a full scan the
    # 1p4a2 suppressed-pending prune must then fail CLOSED (skip pruning), because a
    # missing hit may be the broken rule, not a legitimate suppression — pruning a
    # pending entry that the broken rule would have caught is a fail-OPEN miss.
    rules_degraded = False
    for rule in (() if policy.get("_betterleaks_config") else rules):
        rule_id = rule.get("id", "")
        pattern_str = rule.get("regex", "")
        if not pattern_str:
            continue
        # Wave 1x4ol: language-preserving collapse of the nested lazy prefix,
        # applied to EVERY pattern before compile (see collapse_redundant_prefix).
        pattern_str = collapse_redundant_prefix(pattern_str)
        try:
            pattern = re.compile(pattern_str)
        except re.error:
            # Wave 1p4d1 — the pattern is RE2-schema; retry via the Python-compat
            # translation before giving up. Only a genuinely-malformed regex (not an
            # RE2-ism the shim handles) still fails, which correctly degrades the scan
            # (1p4a2 fail-closed). The shim runs ONLY on this failure path, so the 253
            # already-valid patterns are compiled once and never translated.
            try:
                pattern = re.compile(_re2_to_re(pattern_str))
            except re.error:
                rules_degraded = True
                continue
        keywords = [kw.lower() for kw in rule.get("keywords", [])]
        al_paths_r: list[str] = []
        al_regexes_r: list[str] = []
        for al in rule.get("allowlists", []):
            al_paths_r.extend(al.get("paths", []))
            al_regexes_r.extend(al.get("regexes", []))
        cel_filter_expr = rule.get("filter", "")
        compiled_rules.append((rule_id, keywords, pattern, al_paths_r, al_regexes_r, cel_filter_expr))

    if files is None:
        files = get_scan_files(root, scan_all)

    from scanner_skips import incomplete_guidance, incomplete_rows, scanner_skip_notice, scanner_completion_failures
    # Reconcile explicit current exclusions even when an incremental request
    # does not revisit the previously failed file. No content is read here.
    policy_outcomes = {}
    outstanding = scanner_skip_notice(root)
    try:
        for rel in {row["file"] for row in incomplete_rows(outstanding.get("scanner_skips", []))}:
            excluded = is_scanner_excluded_path(rel)
            if not excluded:
                excluded = (_upstream_path_excluded(rel, policy, global_allowlist_paths)
                            if policy.get("_betterleaks_config")
                            else _path_matches_allowlist(rel, global_allowlist_paths))
            if excluded:
                policy_outcomes[rel] = {"complete": True, "skips": []}
    except Exception as exc:
        return ["[scan-incomplete] Prior scan failures could not be checked against current exclusions ("
                + getattr(exc, "code", "worker_failure") + "); prior evidence retained"]

    # Build (file_path, rel) pairs, filtering explicitly excluded paths.
    file_scan_list: list[tuple[Path, str]] = []
    # Wave 200xy (200v1): record documents are read through the member-doc rule.
    record_rels: set[str] = set()
    for file_path in files:
        try:
            # Wave 1p6dx: forward-slash the rel path (.as_posix(), not str() which is `\`-separated
            # on Windows) so a Windows-generated findings JSON / shipped scan-allowlist matches a
            # POSIX scan's entries — the allowlist keys on `<sha256>:<rel>:…`.
            rel = file_path.relative_to(root).as_posix()
        except ValueError:
            rel = file_path.as_posix()
        # Explicit file lists receive the same exclusion before content reads.
        if is_scanner_excluded_path(rel):
            policy_outcomes[rel] = {"complete": True, "skips": []}
            continue
        if is_record_document(root, file_path):
            record_rels.add(rel)
        file_scan_list.append((file_path, rel))

    # Phase 1: parallel file scanning via ProcessPoolExecutor (spawn + initializer).
    # Each worker receives compiled rules via the initializer (once per process)
    # rather than per-task — avoids redundant regex compilation across all files.
    # Falls back to serial on any spawn/IPC error.
    _worker_scan_args = [
        (str(fp), rel, str(root)) if rel in record_rels else (str(fp), rel)
        for fp, rel in file_scan_list
    ]

    def _serial_scan() -> list:
        return [
            _scan_with_outcome(
                fp, rel, compiled_rules, global_allowlist_paths, framework_allowlist,
                policy, global_regexes, global_stopwords,
                record_root=root if rel in record_rels else None,
            )
            for fp, rel in file_scan_list
        ]

    if max_workers > 1 and len(file_scan_list) >= _PARALLEL_SCAN_THRESHOLD:
        _scripts_dir = str(Path(__file__).parent.parent)
        if _scripts_dir not in sys.path:
            sys.path.insert(0, _scripts_dir)
        _raw_rules = [
            (rule_id, keywords, pattern.pattern, al_paths, al_regexes, cel_filter)
            for rule_id, keywords, pattern, al_paths, al_regexes, cel_filter in compiled_rules
        ]
        _fw_list = list(framework_allowlist)
        _batch_size = max(16, len(_worker_scan_args) // (max_workers * 4))
        _batches = [
            _worker_scan_args[i : i + _batch_size]
            for i in range(0, len(_worker_scan_args), _batch_size)
        ]
        scan_results: list | None = None
        # Wave 1p8gu (review fix): the spawn pool launches console-subsystem python.exe workers, each
        # of which flashes a console window on Windows. Route through the window-free mp context
        # (pythonw.exe on Windows); when one cannot be guaranteed (Windows without pythonw), fall back
        # to the serial scan rather than open console windows.
        _mp_ctx = subprocess_util.windowless_mp_context("spawn")
        if _mp_ctx is not None:
            try:
                from concurrent.futures import ProcessPoolExecutor as _PPE
                with _PPE(
                    max_workers=max_workers,
                    mp_context=_mp_ctx,
                    initializer=_worker_init_secrets_scanner,
                    initargs=(
                        _scripts_dir, _raw_rules, global_allowlist_paths, _fw_list,
                        policy, global_regexes, global_stopwords,
                    ),
                ) as _pool:
                    _batch_results = list(_pool.map(_scan_file_secrets_batch_worker, _batches))
                scan_results = [r for batch in _batch_results for r in batch]
            except Exception:
                scan_results = None
        if scan_results is None:
            scan_results = _serial_scan()
    else:
        scan_results = _serial_scan()

    # Phase 2: serial exception matching — mutates exceptions list and collects failures.
    failures: list[str] = []
    scan_outcomes: dict[str, dict] = dict(policy_outcomes)
    # Serial and worker paths now carry the same per-file payload. Rebuild the
    # public per-run list once so serial rows are not counted a second time.
    _SCANNER_SKIPS.clear()
    for (_fp, rel), _res in zip(file_scan_list, scan_results):
        lines, file_sha256, hits = _res[0], _res[1], _res[2]
        # Wave 1x4ol — a populated 4th element arrives only from a spawn worker (the
        # serial path appends to _SCANNER_COSTS in-process, so nothing is
        # double-counted); it is None when the file was skipped or no rule ran.
        if len(_res) > 3 and _res[3]:
            _SCANNER_COSTS.append(_res[3])
        if len(_res) > 4:
            outcome = _res[4]
            if rules_degraded:
                outcome["complete"] = False
            if not outcome["complete"] and not outcome["skips"]:
                try:
                    _fp.lstat()
                except FileNotFoundError:
                    pass  # update_scanner_skips confirms removal under its lock.
                except OSError:
                    outcome["skips"].append({"file": rel, "reason": "input unreadable", "detail": "lstat_failed"})
                else:
                    outcome["skips"].append({"file": rel, "reason": "scan incomplete", "detail": "coverage_unproven"})
            _SCANNER_SKIPS.extend(outcome["skips"])
            # Explicit files= callers historically can supply outside-root paths;
            # keep their finding behavior, but root-local history stays root-local.
            # Wave 1x5tr (delivery review) — validate per path HERE, so one name the
            # ledger cannot hold (a backslash on POSIX) cannot veto the whole delta;
            # an unrecordable guard skip is warned once and re-observed next run.
            if any(row.get("reason") == RECORD_REFUSED_SKIP_REASON for row in outcome["skips"]):
                # Wave 200xy (200v1): a refused record document is never
                # cached as a clean scan; it is re-observed on the next run.
                _SCANNER_SKIPS_UNPUBLISHED.append(rel)
            if incomplete_rows(outcome["skips"]):
                # Transient worker failures must be retried even if the skip
                # ledger successfully records the incomplete observation.
                _SCANNER_SKIPS_UNPUBLISHED.append(rel)
            if is_recordable_path(rel):
                scan_outcomes[rel] = outcome
            elif outcome["skips"]:
                _SCANNER_SKIPS_UNPUBLISHED.append(rel)
                print(
                    "WARNING: secrets scanner guard coverage could not be recorded "
                    f"for a path the ledger cannot name ({rel!r}); it is re-observed "
                    "on the next scan.",
                    file=sys.stderr, flush=True,
                )
        if not lines and not hits:
            continue  # file unreadable or globally allowlisted
        file_failures, file_changed = _match_hits_for_file(
            rel, lines, file_sha256, hits,
            exceptions, framework_allowlist,
            effective_confirmations, current_email,
            confirmation_valid_days, scan_as_of,
            # Wave 1p4a2 — fail closed: never prune on a degraded ruleset (a rule
            # failed to compile), only on a clean full scan.
            prune_suppressed=scan_all and not rules_degraded and (len(_res) < 5 or _res[4].get("complete", False)),
            # Wave 1p8l0 — new findings get a lifecycle-backed `<prefix>-sec` id;
            # root enables on-disk id dedup, scan_as_of pins the prefix.
            root=root,
            mint_timestamp=scan_as_of,
        )
        failures.extend(file_failures)
        if file_changed:
            exceptions_changed = True

    # Wave 200xy (200v1): a record document the file-set filter dropped (a link
    # or special file) is surfaced through the same skip channel, recorded as
    # an incomplete scan and kept out of the scan cache, never silently.
    for rel, cause in sorted(_FILESET_REFUSED.items()):
        if rel in scan_outcomes:
            continue
        before = len(_SCANNER_SKIPS)
        _record_scan_skip(rel, RECORD_REFUSED_SKIP_REASON, cause)
        _SCANNER_SKIPS_UNPUBLISHED.append(rel)
        if is_recordable_path(rel):
            scan_outcomes[rel] = {"complete": False, "skips": _SCANNER_SKIPS[before:]}

    incomplete_paths = {row["file"] for row in incomplete_rows(_SCANNER_SKIPS)}
    if incomplete_paths:
        failures.append(f"[scan-incomplete] {len(incomplete_paths)} eligible file(s) could not be completely scanned; {incomplete_guidance(_SCANNER_SKIPS)}")

    if not publish:
        _SCANNER_SKIPS_UNPUBLISHED.extend(scan_outcomes)
        findings = [f for f in failures if "[secrets]" in f]
        if findings:
            print(f"WARNING: {len(findings)} unpublished secrets finding(s); read-only assessment did not update the findings ledger.", file=sys.stderr, flush=True)
        return failures

    try:
        update_scanner_skips(root, scan_outcomes)
    except (OSError, ValueError) as exc:
        # Wave 1x5tr (delivery review) — nothing from this run reached the ledger,
        # so every path it evaluated stays out of the scan cache (see
        # unpublished_scanner_skips) and is re-observed on the next run; parking
        # only the skipped paths would let a failed CLEAR pin its stale row.
        _SCANNER_SKIPS_UNPUBLISHED.extend(scan_outcomes)
        # WARNING is understood by the docs validator without blocking close.
        # Do not echo source data or absolute paths from an I/O exception.
        print(
            "WARNING: secrets scanner guard coverage could not be persisted "
            f"({type(exc).__name__}); prior evidence retained where present.",
            file=sys.stderr, flush=True,
        )
        failures.append("[scan-incomplete] Scanner coverage outcomes could not be persisted; prior evidence retained.")

    failures.extend(scanner_completion_failures(root))

    if exceptions_changed:
        save_exceptions(root, exceptions)
    elif scan_all and not (root / SCAN_FINDINGS_PATH).exists():
        # Wave 1p8o5 #4 — always-present ledger: a CLEAN full scan (0 findings, no prior file) writes
        # a bare `[]` so the file's PRESENCE confirms a scan ran (vs. the ambiguous "clean or never
        # ran?" of an absent file). Operator decision: a bare `[]`, NOT a metadata wrapper — a
        # `scanned_at`-style wrapper would rewrite the file on every scan → git churn (the scan-state
        # file already records timing). Gated to full scans only: an incremental scan must NOT create
        # the file, since `scan_secrets.update_secrets_scan` forces a full re-scan when it is missing
        # (its absence is the regeneration trigger). The bare `[]` loads as an empty list → the
        # `wf_close_wave` secrets gate sees no findings → no block (gate semantics unchanged). Idempotent:
        # a re-run finds the file present and writes nothing here, so the content never churns.
        save_exceptions(root, [])

    # All entry points (including per-edit lint) share executed-scan history.
    # Empty/read-only calls do not refresh it; explicit adapters may declare a
    # full candidate scope without changing scan_all's finding-pruning contract.
    if files:
        from scanner_skips import publish_scan_history, scanner_completion
        try:
            publish_scan_history(root, scope=history_scope or ("full" if scan_all else "incremental"),
                                 requested_files=len(files),
                                 complete=scanner_completion(root, failures)["complete"],
                                 scanned_at=scan_as_of.isoformat(), rules_hash=scan_rules_identity)
        except (OSError, ValueError, TypeError):
            _SCANNER_SKIPS_UNPUBLISHED.extend(scan_outcomes)
            failures.append("[scan-incomplete] Scanner run history could not be persisted; prior observations and timestamps retained.")

    # Wave 1p5pz — record-only mode (docs-lint / hook / upgrade docs gate): secret
    # findings are tagged "[secrets]" by _match_hits_for_file; a bare-suppression
    # lint error is not. Detection still recorded the findings to scan-findings.json
    # above; here we strip the finding messages from the returned failures so they
    # don't block, leaving only genuine lint errors. wf_close_wave is the sole gate.
    if record_only:
        findings = [f for f in failures if "[secrets]" in f]
        lint_errors = [f for f in failures if "[secrets]" not in f]
        if findings:
            print(
                f"[secrets] {len(findings)} finding(s) recorded in {SCAN_FINDINGS_PATH} "
                "— not blocking (the secrets gate runs at wf_close_wave); run the security "
                "reviewer to classify pending entries.",
                file=sys.stderr, flush=True,
            )
        return lint_errors

    return failures
