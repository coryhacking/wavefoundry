from __future__ import annotations

import os
import re
import string
from collections.abc import Iterator
from pathlib import Path
from urllib.parse import unquote

from .helpers import read_doc_text, relative_to_root, resolve_record_roots

_LINK_LABEL = r"\[[^\[\]]*\]\("
# techdocs_audit_lib.page_links still reads the raw href from group 1.
_LINK_RE = re.compile(r"(?<!!)" + _LINK_LABEL + r"([^)]+)\)")

# Skip images and escaped labels. A pair of backslashes leaves the label active.
_LINK_START_RE = re.compile(r"(?<![!\\])(?:\\\\)*" + _LINK_LABEL + r"[ \t]*(?:\n[ \t]*)?")
_ANGLE_LINK_RE = re.compile(
    r"""
    <((?:[^<>\\\r\n]|\\[^\r\n])*+)>
    (?:
        (?:[ \t]+|[ \t]*\n[ \t]*)  # A title needs a separator.
        (?:
            "(?:[^"\\\n]|\\.|\n(?![ \t]*\n))*+"
          | '(?:[^'\\\n]|\\.|\n(?![ \t]*\n))*+'
          | \((?:[^()\\\n]|\\.|\n(?![ \t]*\n))*+\)
        )
    )?
    [ \t]*(?:\n[ \t]*)?\)
    """,
    re.VERBOSE,
)
_PUNCTUATION_ESCAPE_RE = re.compile(r"\\([" + re.escape(string.punctuation) + r"])")

# Triple-backtick fences (with optional language tag and content).
_CODE_FENCE_RE = re.compile(r"```[^\n]*\n.*?```", re.DOTALL)

# Single-backtick inline code spans (non-greedy, single line).
_INLINE_CODE_RE = re.compile(r"`[^`\n]+`")

_SKIP_SCHEMES = ("http://", "https://", "mailto:", "ftp://", "tel://")

# Paths under docs/ that contain historical snapshots; link-checking them produces
# false positives for references to since-deleted files. The wave-zero archive prefix is joined
# to the resolved waves root at check time (wave 1y0gz): `docs/waves/00000 ` by default.
_SKIP_PREFIXES = ("docs/reports/",)
_WAVE_ZERO_ARCHIVE_DIR_PREFIX = "00000 "


def _strip_code(text: str) -> str:
    """Remove code fences and inline code to avoid false positives on example links."""
    text = _CODE_FENCE_RE.sub("", text)
    text = _INLINE_CODE_RE.sub("", text)
    return text


def _link_destinations(text: str) -> Iterator[str]:
    # An angle destination has its own delimiters. A quoted title can contain
    # link-like text, so consume the whole valid match before scanning again.
    links = _LINK_START_RE.finditer(text)
    link = next(links, None)
    while link:
        start = link.end()
        link = next(links, None)
        if text.startswith("<", start):
            match = _ANGLE_LINK_RE.match(text, start)
            if match:
                yield _PUNCTUATION_ESCAPE_RE.sub(r"\1", match.group(1))
                while link and link.start() < match.end():
                    link = next(links, None)
        else:
            limit = link.start() if link else len(text)
            end = text.find(")", start, limit)
            if end != -1:
                yield text[start:end].strip()


def check_markdown_links(root: Path, path: Path) -> list[str]:
    """Return an error for each relative markdown link in *path* that does not resolve."""
    text = read_doc_text(root, path)
    if text is None:
        return []  # a refused record document, reported once by the registry (wave 200xy)
    rel = relative_to_root(root, path)

    failures: list[str] = []
    roots = resolve_record_roots(root, failures)
    if roots is None:
        return failures  # invalid record layout: fail closed
    skip_prefixes = (*_SKIP_PREFIXES, roots.waves_prefix + _WAVE_ZERO_ARCHIVE_DIR_PREFIX)
    if any(rel.startswith(prefix) for prefix in skip_prefixes):
        return []

    stripped = _strip_code(text)
    # Wave 1p9cf: normalize the root ONCE (string level, no per-link realpath). The prior code called
    # Path.resolve() per link — realpath stats every path component and follows symlinks, so link
    # checking was O(link count) × per-syscall filesystem latency and timed out (>30s) on a link-dense
    # doc on a slow filesystem (Windows / WSL2 / network). We only need to know the DECLARED link path
    # stays inside the repo and whether the target exists — both are cheaper and, for a linter, more
    # correct than realpath (we do not want to follow a symlink out of the repo and stat an external path).
    # os.path.abspath is normpath(join(cwd, p)) — it matches resolve()'s absolute/cwd handling WITHOUT the
    # per-component realpath syscalls or symlink following.
    root_norm = os.path.abspath(str(root))
    parent_str = str(path.parent)

    seen: set[str] = set()

    for href in _link_destinations(stripped):
        # Skip URLs and special schemes.
        if any(href.startswith(s) for s in _SKIP_SCHEMES):
            continue

        # Skip pure anchors.
        if href.startswith("#"):
            continue

        # Skip empty.
        if not href:
            continue

        # Strip fragment; if nothing is left (e.g. href was "#anchor") skip.
        href_path = href.split("#")[0]
        if not href_path:
            continue

        # Skip directory links — trailing slash means the target is a directory,
        # which markdown renderers handle outside our scope.
        if href_path.endswith("/"):
            continue

        # URL-decode percent-encoded characters (e.g. %20 → space in dir names).
        href_path = unquote(href_path)

        # Deduplicate within this file.
        if href_path in seen:
            continue
        seen.add(href_path)

        # Wave 1p9cf: lexical absolutization (collapses `..`/`.`, cwd-based) instead of realpath.
        resolved = os.path.abspath(os.path.join(parent_str, href_path))

        # Skip if it escapes the repo root (shouldn't happen, but be safe) — a string containment check.
        if resolved != root_norm and not resolved.startswith(root_norm + os.sep):
            continue

        # A single stat (lexists: a present target — including a symlink — is not a broken link).
        if not os.path.lexists(resolved):
            failures.append(f"{rel}: broken link → {href_path}")

    return failures
