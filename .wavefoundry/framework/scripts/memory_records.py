"""Agent memory records: parsing, writing, reconciliation, kind-aware decay.

Wave 1ro44 (change 1p8gy). Records are repo-visible markdown under
``docs/agents/memory/`` — the docs-lint rules (``check_memory_docs``) are the
schema contract; this module is the runtime reader/writer the ``memory_*``
MCP tools stand on.

Design posture: the record FILES are the source of truth (live filesystem —
few, small, always current); the semantic index is an optional retrieval
assist. Decay affects ranking and briefing inclusion only — status and
supersession are the only lifecycle mechanisms, and nothing here ever deletes
or rewrites history.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import stat
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Iterable, Optional

# Change 1zyv1: a library never turns bytecode writes on, and leaves an entry's
# project cache (``bytecode_cache``) alone; with no prefix active it keeps them off.
if sys.pycache_prefix is None:
    sys.dont_write_bytecode = True

_scripts_dir = str(Path(__file__).resolve().parent)
if _scripts_dir not in sys.path:
    sys.path.insert(0, _scripts_dir)

import record_paths  # noqa: E402  record roots (wave 1y0gz)
import line_endings  # noqa: E402  in-place edits keep each line's ending (wave 244in)
import vocabulary_profile as _vocab  # record markers are vocabulary (wave 1z8mm)

MEMORY_DIR = "docs/agents/memory"
MEMORY_ARCHIVE_DIR = f"{MEMORY_DIR}/archive"
# Archive bodies stay under the memory root so explicit history can resolve
# them. Ordinary discovery reads this compact on-disk register instead of a
# file-per-record pointer directory; the register remains searchable while the
# full archive bodies are excluded from semantic indexing.
MEMORY_ARCHIVE_MANIFEST = "docs/agents/memory-archive.md"
MEMORY_PURGE_DISPOSITIONS = ".wavefoundry/memory-purge-dispositions.json"

# Memory-id grammar (security boundary, delivery-review finding 2026-07-13):
# ids are PATH COMPONENTS (`docs/agents/memory/<id>.md`), and the MCP tools
# accept caller-supplied ids — every filesystem access validates against this
# grammar FIRST, then enforces resolved-path containment as defense in depth.
# Two-form union (wave 1t9w7): new mints carry the repository-wide lifecycle
# naming `<lifecycleId>-mem <slug>`; legacy bare-slug ids remain valid
# indefinitely because field stores reference them. The single space joins two
# independently validated segments and is never a path separator, so the
# containment boundary is unchanged.
_MEMORY_SLUG_PATTERN = r"[a-z0-9][a-z0-9-]{0,63}"
_MEMORY_ID_PATTERN = (
    rf"(?:[0-9a-z]{{5,6}}-mem {_MEMORY_SLUG_PATTERN}|{_MEMORY_SLUG_PATTERN})"
)
MEMORY_ID_RE = re.compile(rf"^{_MEMORY_ID_PATTERN}$")

MEMORY_KINDS = (
    "failed_attempt",
    "successful_pattern",
    "review_finding",
    "operator_preference",
    "environment_gotcha",
    "fragile_file",
    "decision",
    "dependency_gotcha",
)
MEMORY_STATUSES = (
    "candidate", "active", "stale", "superseded", "rejected", "archived",
)
ARCHIVE_ELIGIBLE_STATUSES = ("stale", "superseded", "rejected")
ARCHIVE_PROTECTED_KINDS = ("decision", "operator_preference", "fragile_file")
# Statuses that may surface as advisories/briefings by default. Candidates are
# included so freshly-proposed lessons are visible before the close-time
# distillation checkpoint promotes or rejects them (they are labeled).
DEFAULT_SURFACED_STATUSES = ("active", "candidate")

# --- Kind-aware decay constants (1p8gy Req 13) ---
# Change 246to: churn never lowers confidence. Commits on a target's canonical
# path since the last recorded check that reach the adaptive halving count
# set the ``target_churn`` revalidation flag, for every kind.
# CHURN_DECAY_HALVING_COMMITS is the default halving count.
CHURN_DECAY_HALVING_COMMITS = 10
CHURN_DECAYED_KINDS = ("failed_attempt", "review_finding", "successful_pattern")
# Revalidation reasons in their fixed order (change 246to Requirement 1).
REVALIDATION_REASONS = ("target_unresolved", "target_churn", "target_not_canonical")
# Adaptive cadence calibration (wave 1tbt5). Seven days is the selected
# reference interval: a target changed weekly retains the established 10-commit
# half-life, faster targets receive more commit headroom, and slower targets
# receive less. Candidate reference intervals 3.5 and 14 days were rejected by
# the hermetic calibration as respectively over-eager and too permissive.
ADAPTIVE_CADENCE_MULTIPLIER_DAYS = 7.0
ADAPTIVE_CHURN_MIN_HALVING_COMMITS = 5
ADAPTIVE_CHURN_MAX_HALVING_COMMITS = 40
# Time-decayed kinds: same hyperbolic shape in days. 180 days ≈ the ecosystem
# cadence of tool/dependency releases the gotchas describe.
TIME_DECAY_HALVING_DAYS = 180
TIME_DECAYED_KINDS = ("environment_gotcha", "dependency_gotcha")
ADAPTIVE_TIME_CADENCE_MULTIPLIER = 6.0
ADAPTIVE_TIME_MIN_HALVING_DAYS = 30
ADAPTIVE_TIME_MAX_HALVING_DAYS = 365
# Briefing exclusion floor for time-decayed kinds only. Change 246to removed
# the tactical churn floor: churn flags a record and never drops it.
BRIEFING_CONFIDENCE_FLOOR = 0.2
ACTIVE_MEMORY_CAP = 50

MEMORY_KIND_POLICY_FAMILY = {
    "failed_attempt": "tactical",
    "review_finding": "tactical",
    "successful_pattern": "tactical",
    "environment_gotcha": "time_sensitive",
    "dependency_gotcha": "time_sensitive",
    "decision": "protected",
    "operator_preference": "protected",
    "fragile_file": "fragile",
}
_MEMORY_STATUS_ORDER = {
    "active": 0, "candidate": 1, "stale": 2, "superseded": 3,
    "rejected": 4, "archived": 5,
}
_MEMORY_FAMILY_ORDER = {
    "protected": 0, "fragile": 1, "tactical": 2, "time_sensitive": 3,
    "other": 4,
}

_ID_RE = re.compile(rf"^Memory ID:\s*`({_MEMORY_ID_PATTERN})`\s*$", re.MULTILINE)
_KIND_RE = re.compile(r"^Kind:\s*`([a-z_]+)`\s*$", re.MULTILINE)
_STATUS_RE = re.compile(r"^Status:\s+(\S+)\s*$", re.MULTILINE)
# Confidence grammar mirrors the lint (`MEMORY_CONFIDENCE_PATTERN`): any
# non-space token, then a `float()` + range check below (delivery-review
# parity finding — the old `[0-9.]+` rejected lint-valid `1e-1`/`+0.5`).
_CONFIDENCE_RE = re.compile(r"^Confidence:\s*(\S+)\s*$", re.MULTILINE)
_CREATED_RE = re.compile(r"^Created:\s*(\d{4}-\d{2}-\d{2})\s*$", re.MULTILINE)
_UPDATED_RE = re.compile(r"^Updated:\s*(\d{4}-\d{2}-\d{2})\s*$", re.MULTILINE)
# Change 246to: the lines a recorded check writes.
_CHECKED_AT_RE = re.compile(r"^Checked at:[ \t]*(\S+)[ \t]*\r?$", re.MULTILINE)
_CHECK_NOTE_RE = re.compile(r"^Check note:[ \t]*([^\r\n]*?)[ \t]*\r?$", re.MULTILINE)
_CHECK_FLAGS_RE = re.compile(r"^Check flags:[ \t]*([^\r\n]*?)[ \t]*\r?$", re.MULTILINE)
_CHECKED_AT_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
_ARCHIVED_RE = re.compile(r"^Archived:\s*(\d{4}-\d{2}-\d{2})\s*$", re.MULTILINE)
_ARCHIVE_REASON_RE = re.compile(r"^Archive reason:\s*(\S[^\r\n]*)$", re.MULTILINE)
_ARCHIVE_PATH_RE = re.compile(r"^Archive path:\s*`([^`\r\n]+)`\s*$", re.MULTILINE)
_POINTER_TO_RE = re.compile(
    rf"^Pointer to:\s*`({_MEMORY_ID_PATTERN})`\s*$", re.MULTILINE
)
_SUPERSEDES_RE = re.compile(
    rf"^Supersedes:\s*`({_MEMORY_ID_PATTERN})`\s*$", re.MULTILINE
)
_SUPERSEDED_BY_RE = re.compile(
    rf"^Superseded by:\s*`({_MEMORY_ID_PATTERN})`\s*$", re.MULTILINE
)
# Optional 1stwk metadata: the measured consumed-token cost of the wave that
# produced an evidence-derived candidate (grounds the 1svuk avoided estimate).
_SOURCE_COST_RE = re.compile(r"^Source exploration cost:\s*(\d+)\s*$", re.MULTILINE)
_SOURCE_EVENT_RE = re.compile(r"^Source event:\s*`([^`\r\n]+)`\s*$", re.MULTILINE)
_VALIDATION_RE = re.compile(
    r"^Validation:\s*(pending|promote|retain|reject|rewrite)\s*$", re.MULTILINE
)
_VALIDATED_BY_RE = re.compile(r"^Validated by:\s*([^\r\n]+)\s*$", re.MULTILINE)
_ACTION_DELTA_RE = re.compile(r"^Action delta:\s*([^\r\n]+)\s*$", re.MULTILINE)
_VALIDATION_RATIONALE_RE = re.compile(
    r"^Validation rationale:\s*([^\r\n]+)\s*$", re.MULTILINE
)
_EVIDENCE_VERIFIED_RE = re.compile(
    r"^Evidence verified:\s*(true|false)\s*$", re.MULTILINE
)
_CURRENT_TARGET_VERIFIED_RE = re.compile(
    r"^Current target verified:\s*(true|false)\s*$", re.MULTILINE
)
_CANONICAL_OVERLAP_RE = re.compile(
    r"^Canonical overlap:\s*(none|supplements|duplicates)\s*$", re.MULTILINE
)
_TITLE_RE = re.compile(r"^#\s+(.+)$", re.MULTILINE)
_BACKTICK_RE = re.compile(r"`([^`]+)`")
_SLUG_RE = re.compile(r"[^a-z0-9]+")


def _section(text: str, heading: str) -> str:
    start = text.find(heading)
    if start < 0:
        return ""
    start += len(heading)
    nxt = text.find("\n## ", start)
    return text[start:nxt] if nxt >= 0 else text[start:]


def _section_has_bullet(body: str) -> bool:
    """EXACT mirror of the lint's `_section_has_bullets`
    (`wave_lint_lib/helpers.py`): a line whose first non-whitespace is ``- ``.

    Must match the lint character-for-character (delivery-review parity
    finding): the lint accepts ONLY ``- `` (dash + space), not ``*`` markers
    or a tab after the dash. A looser reader would let a lint-invalid record
    surface as a live advisory.
    """
    return any(line.lstrip().startswith("- ") for line in (body or "").splitlines())


def _date_ts(value: str) -> Optional[int]:
    try:
        return int(time.mktime(time.strptime(value, "%Y-%m-%d")))
    except (ValueError, OverflowError):
        return None


def _checked_at_ts(value: str) -> Optional[int]:
    """Epoch seconds of an ISO 8601 UTC ``Checked at:`` value, or None."""
    import calendar
    try:
        return int(calendar.timegm(time.strptime(str(value or ""), _CHECKED_AT_FORMAT)))
    except (ValueError, OverflowError):
        return None


def _now() -> float:
    """The clock a recorded check reads; tests patch this one function."""
    return time.time()


def check_timestamp(now: Optional[float] = None) -> str:
    """``Checked at:`` value for ``now`` (default: the current time), in UTC."""
    return time.strftime(_CHECKED_AT_FORMAT, time.gmtime(_now() if now is None else now))


def last_check_ts(record: dict[str, Any]) -> Optional[int]:
    """The instant of a record's last recorded check (change 246to).

    ``Checked at:`` when present and valid; else the ``Updated:`` date; else
    ``Created:``. Churn counts only commits strictly after this instant.
    """
    checked = _checked_at_ts(record.get("checked_at") or "")
    if checked is not None:
        return checked
    for key in ("updated_at", "created_at"):
        if record.get(key):
            stamp = _date_ts(str(record[key]))
            if stamp is not None:
                return stamp
    return None


def parse_memory_record(path: Path, text: Optional[str] = None) -> Optional[dict[str, Any]]:
    """Parse one record file → dict, or None when the record is not valid.

    FAIL CLOSED (delivery-review finding 2026-07-13): a record is returned
    only when EVERY required field/section is present and valid — matching
    id (equal to the filename stem), known kind, valid status enum, in-range
    confidence, well-formed created/updated dates, and non-empty
    summary/evidence/targets. A malformed record parses to None and never
    surfaces as an advisory (the tolerant defaulting that let a status-less
    record surface as `candidate` is gone). Never raises — surfacing must not
    crash on a bad file.
    """
    if text is None:
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return None
    mem_id = _ID_RE.search(text)
    kind = _KIND_RE.search(text)
    if not mem_id or not kind or kind.group(1) not in MEMORY_KINDS:
        return None
    # id must be grammar-valid AND agree with the filename stem — a record
    # whose id disagrees with its path is not trustworthy.
    if not MEMORY_ID_RE.fullmatch(mem_id.group(1)) or mem_id.group(1) != path.stem:
        return None
    status = _STATUS_RE.search(text)
    if not status or status.group(1) not in MEMORY_STATUSES:
        return None
    confidence = _CONFIDENCE_RE.search(text)
    if not confidence:
        return None
    try:
        conf_value = float(confidence.group(1))
    except ValueError:
        return None
    if not 0.0 <= conf_value <= 1.0:
        return None
    created = _CREATED_RE.search(text)
    updated = _UPDATED_RE.search(text)
    if not created or _date_ts(created.group(1)) is None:
        return None
    if not updated or _date_ts(updated.group(1)) is None:
        return None
    # Status-dependent link rule (mirrors check_memory_docs): a superseded
    # record MUST carry `Superseded by:`.
    if status.group(1) == "superseded" and not _SUPERSEDED_BY_RE.search(text):
        return None
    archived = _ARCHIVED_RE.search(text)
    archive_reason = _ARCHIVE_REASON_RE.search(text)
    archive_path = _ARCHIVE_PATH_RE.search(text)
    pointer_to = _POINTER_TO_RE.search(text)
    if status.group(1) == "archived":
        if (
            not archived
            or _date_ts(archived.group(1)) is None
            or not archive_reason
            or not archive_path
            or archive_path.group(1)
            != f"{MEMORY_ARCHIVE_DIR}/{mem_id.group(1)}.md"
        ):
            return None
    elif any((archived, archive_reason, archive_path, pointer_to)):
        return None
    if pointer_to and pointer_to.group(1) != mem_id.group(1):
        return None
    summary = _section(text, "## Summary").strip()
    evidence_body = _section(text, "## Evidence")
    targets_body = _section(text, "## Targets")
    evidence_refs = _BACKTICK_RE.findall(evidence_body)
    target_refs = _BACKTICK_RE.findall(targets_body)
    # Evidence/Targets must have BULLETS carrying backticked refs — matching
    # the lint's `_section_has_bullets` + backtick rule, so a lint-invalid
    # record (backticks but no bullet) is also reader-invalid.
    if not summary or not evidence_refs or not target_refs:
        return None
    if not _section_has_bullet(evidence_body) or not _section_has_bullet(targets_body):
        return None
    title = _TITLE_RE.search(text)
    return {
        "memory_id": mem_id.group(1),
        "path": str(path),
        "title": title.group(1).strip() if title else mem_id.group(1),
        "kind": kind.group(1),
        "status": status.group(1),
        "confidence": conf_value,
        "created_at": created.group(1),
        "updated_at": updated.group(1),
        "archived_at": archived.group(1) if archived else None,
        "archive_reason": archive_reason.group(1).strip() if archive_reason else None,
        "archive_path": archive_path.group(1).strip() if archive_path else None,
        "pointer_to": pointer_to.group(1) if pointer_to else None,
        "supersedes": (m.group(1) if (m := _SUPERSEDES_RE.search(text)) else None),
        "superseded_by": (m.group(1) if (m := _SUPERSEDED_BY_RE.search(text)) else None),
        "source_exploration_cost": (
            int(m.group(1)) if (m := _SOURCE_COST_RE.search(text)) else None
        ),
        "source_event": (
            m.group(1).strip() if (m := _SOURCE_EVENT_RE.search(text)) else None
        ),
        "validation": (
            m.group(1) if (m := _VALIDATION_RE.search(text)) else None
        ),
        "validated_by": (
            m.group(1).strip() if (m := _VALIDATED_BY_RE.search(text)) else None
        ),
        "action_delta": (
            m.group(1).strip() if (m := _ACTION_DELTA_RE.search(text)) else None
        ),
        "validation_rationale": (
            m.group(1).strip()
            if (m := _VALIDATION_RATIONALE_RE.search(text))
            else None
        ),
        "evidence_verified": (
            m.group(1) == "true" if (m := _EVIDENCE_VERIFIED_RE.search(text)) else None
        ),
        "current_target_verified": (
            m.group(1) == "true"
            if (m := _CURRENT_TARGET_VERIFIED_RE.search(text))
            else None
        ),
        "canonical_overlap": (
            m.group(1) if (m := _CANONICAL_OVERLAP_RE.search(text)) else None
        ),
        "checked_at": (
            m.group(1) if (m := _CHECKED_AT_RE.search(text)) else None
        ),
        "check_note": (
            m.group(1) if (m := _CHECK_NOTE_RE.search(text)) else None
        ),
        "check_flags": (
            m.group(1) if (m := _CHECK_FLAGS_RE.search(text)) else None
        ),
        "summary": summary,
        "evidence_refs": evidence_refs,
        "target_refs": target_refs,
    }


def load_memory_records(
    root: Path, *, statuses: Optional[Iterable[str]] = None
) -> list[dict[str, Any]]:
    """All parseable records, optionally filtered by status.

    ``statuses=None`` returns everything (history included); the surfacing
    default is ``DEFAULT_SURFACED_STATUSES`` — stale/superseded/rejected
    records never appear as advisories unless explicitly requested.
    """
    # Containment BEFORE traversal (delivery-review finding): a symlinked
    # memory dir/ancestor pointing outside the repo yields None here, so
    # external records are never read or surfaced.
    memory_root = canonical_memory_root(root)
    if memory_root is None or not memory_root.is_dir():
        return []
    resolved_root = memory_root.resolve()
    wanted = set(statuses) if statuses is not None else None
    records = []
    for path in sorted(memory_root.rglob("*.md")):
        if path.name == "README.md":
            continue
        try:
            rel_parts = path.relative_to(memory_root).parts
        except ValueError:
            continue
        if rel_parts and rel_parts[0] == "pointers":
            continue
        is_archive_body = bool(rel_parts and rel_parts[0] == "archive")
        if is_archive_body and wanted is not None and "archived" not in wanted:
            continue
        # Per-record containment (delivery-review defense-in-depth): a
        # symlinked record file pointing outside the canonical memory root must
        # not be read/surfaced. Skip symlinks and any candidate whose resolved
        # path leaves the memory root — but ACCEPT records in real nested
        # subdirectories (`is_relative_to`, not `parent ==`), so a lint-valid
        # nested record surfaces (lint validates records at any depth; the
        # reader must agree — parity finding).
        try:
            if path.is_symlink() or not path.resolve().is_relative_to(resolved_root):
                continue
        except OSError:
            continue
        record = parse_memory_record(path)
        if record is None:
            continue
        if is_archive_body:
            if record["status"] == "archived" and not record.get("pointer_to"):
                record["record_type"] = "archive_body"
            elif (
                wanted is None
                and record["status"] in ARCHIVE_ELIGIBLE_STATUSES
                and not any((
                    record.get("archived_at"),
                    record.get("archive_reason"),
                    record.get("archive_path"),
                    record.get("pointer_to"),
                ))
            ):
                # Rename-first archival intentionally creates this bounded
                # crash state. Keep it visible to unfiltered/history consumers
                # (proposal/backfill disposition census and include_history)
                # without ever surfacing it through default status filters.
                record["record_type"] = "pending_archive_body"
                record["pending_archive"] = True
            else:
                continue
        elif record["status"] == "archived":
            # An interrupted archive can leave an archived-status body at its
            # old path. Never surface it; retrying the archive operation moves
            # it based on current filesystem state.
            continue
        else:
            record["record_type"] = "memory"
        if wanted is not None and record["status"] not in wanted:
            continue
        records.append(record)
    return records


def memory_body_paths(root: Path, records: list[dict[str, Any]]
                      ) -> tuple[dict[str, str], dict[str, str]]:
    """Body paths and source hashes for the records that have their own file.

    Returns ``(body_paths, expected_hashes)``, both keyed by the POSIX
    repo-relative path: ``body_paths`` maps it to the memory id and
    ``expected_hashes`` to the SHA-256 of the file bytes. Compact archive
    register entries share a manifest and are skipped; their identity is
    lexical. Raises ``ValueError`` for a path outside the root or for two
    records resolving to one path; an ``OSError`` from an unreadable body
    propagates. Read-only (wave 248lb).
    """
    body_paths: dict[str, str] = {}
    expected_hashes: dict[str, str] = {}
    canonical_root = Path(root).resolve()
    for record in records:
        if record.get("record_type") == "archive_register_entry":
            continue
        source_path = Path(record["path"])
        if not source_path.is_absolute():
            source_path = canonical_root / source_path
        path = source_path.resolve().relative_to(canonical_root).as_posix()
        if path in body_paths:
            raise ValueError("two memory records resolve to one body path")
        body_paths[path] = record["memory_id"]
        expected_hashes[path] = hashlib.sha256(source_path.read_bytes()).hexdigest()
    return body_paths, expected_hashes


def load_archive_register_entries(root: Path) -> list[dict[str, Any]]:
    """Load the compact archive register without scanning archived bodies."""
    manifest = root / MEMORY_ARCHIVE_MANIFEST
    try:
        text = manifest.read_text(encoding="utf-8")
    except OSError:
        return []
    records: list[dict[str, Any]] = []
    for block in re.split(r"(?m)^## ", text)[1:]:
        lines = block.splitlines()
        if not lines:
            continue
        memory_id = lines[0].strip()
        fields = dict(re.findall(r"^- ([A-Za-z ]+): `?([^`\n]+)`?$", block, re.M))
        if (not MEMORY_ID_RE.fullmatch(memory_id)
                or fields.get("Kind") not in MEMORY_KINDS
                or not fields.get("Archive path", "").startswith(f"{MEMORY_ARCHIVE_DIR}/")):
            continue
        targets = re.findall(r"`([^`]+)`", next((line for line in lines if line.startswith("- Targets:")), ""))
        record = {
            "memory_id": memory_id, "title": fields.get("Title", memory_id),
            "kind": fields["Kind"], "status": "archived", "target_refs": targets,
            "archived_at": fields.get("Archived"), "superseded_by": fields.get("Successor"),
            "archive_path": fields["Archive path"], "summary": "", "evidence_refs": [],
            "record_type": "archive_register_entry",
        }
        record["keywords"] = sorted({memory_id, record["title"], record["kind"], *targets})
        records.append(record)
    return records


def slugify(text: str) -> str:
    slug = _SLUG_RE.sub("-", text.lower()).strip("-")
    return slug[:60] or "record"


def validate_memory_id(memory_id: Any) -> str:
    """Validate a memory id against the documented grammar; raise ValueError.

    Ids become path components under the memory root and arrive from the MCP
    surface — anything outside ``[a-z0-9][a-z0-9-]*`` (max 64 chars) is
    refused before any filesystem access. Applies equally to ``supersedes``/
    ``superseded_by`` references.
    """
    candidate = str(memory_id or "").strip()
    if not MEMORY_ID_RE.fullmatch(candidate):
        raise ValueError(
            f"invalid memory id {memory_id!r}: must be a bare slug "
            "([a-z0-9][a-z0-9-]*, max 64 chars) or the lifecycle form "
            "'<lifecycleId>-mem <slug>'"
        )
    return candidate


def mint_memory_id(root: Path, slug_source: str, *, timestamp=None) -> str:
    """Mint a new-form memory id ``<lifecycleId>-mem <slug>`` (wave 1t9w7).

    The prefix is minted under the repository's own lifecycle policy —
    deterministic for a given (day, slug) via the v2 entropy hash, which
    makes backdated migration minting idempotent. There is no legacy
    fallback: a repository whose policy cannot resolve raises exactly as a
    wave or change mint would.
    """
    import lifecycle_id

    slug = slugify(slug_source)
    prefix = lifecycle_id.build_prefix(
        timestamp,
        policy=lifecycle_id.load_lifecycle_policy(root),
        kind="mem",
        slug=slug,
    )
    return f"{prefix}-mem {slug}"


# Migration scope (operator ruling on finding bare-legacy-id-references-
# stranded): only GENERATED legacy records — always `mem-*` — are renamed,
# so reference discovery is mem-prefixed by design. Non-mem bare ids remain
# contract-valid but frozen: never auto-renamed, so their references never
# go stale. A bare token is also indistinguishable from ordinary prose,
# which is why widening discovery was rejected.
_LEGACY_REF_TOKEN_RE = re.compile(r"`(mem-[a-z0-9][a-z0-9-]{0,60})`")


def _wave_dir_status(wave_dir: Path) -> Optional[str]:
    """The ``Status:`` value of a wave directory's wave.md; None when unreadable."""

    try:
        text = (wave_dir / _vocab.RECORD_FILENAME).read_text(encoding="utf-8")
    except OSError:
        return None
    match = re.search(r"^Status:\s+(\S+)\s*$", text, re.MULTILINE)
    return match.group(1).lower() if match else None


def resolve_migrated_memory_id(root: Path, legacy_id: str) -> Optional[str]:
    """Resolve one legacy ``mem-*`` id to its unique verified lifecycle record.

    Lifecycle-name minting canonicalizes the legacy suffix through
    :func:`slugify`.  Recovery must apply the same transform because a bounded
    legacy id can end in a truncation dash that is absent from the migrated
    filename.  No match is an ordinary unresolved candidate and returns
    ``None``.  Multiple filename matches, or a matching file whose internal
    id disagrees with its filename, are corrupt/ambiguous authority and fail
    loud rather than guessing.
    """

    token = str(legacy_id or "")
    if not token.startswith("mem-"):
        return None
    slug = slugify(token[4:])
    if len(slug) < 2:
        return None
    memory_root = canonical_memory_root(root)
    if memory_root is None or not memory_root.is_dir():
        return None
    matches = sorted(memory_root.glob(f"*-mem {slug}.md"))
    if not matches:
        return None
    verified: list[str] = []
    for path in matches:
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            raise ValueError(
                f"migrated memory record is unreadable while resolving {token!r}: "
                f"{path.name!r}"
            ) from exc
        internal_id = _ID_RE.search(text)
        if internal_id is None or internal_id.group(1) != path.stem:
            raise ValueError(
                "migrated memory record does not match its filename while "
                f"resolving {token!r}: {path.name!r}"
            )
        verified.append(path.stem)
    if len(verified) != 1:
        raise ValueError(
            f"ambiguous migrated memory id for {token!r}: "
            + ", ".join(repr(value) for value in verified)
        )
    return verified[0]


def migrate_memory_ids_to_lifecycle_naming(root: Path) -> dict[str, Any]:
    """Rename generated legacy ``mem-*`` records to ``<lifecycleId>-mem <slug>``.

    Scope (wave 1t9w7, operator ruling): only generated legacy records —
    which are always ``mem-*`` — are renamed. Explicit bare-slug ids remain
    contract-valid but FROZEN: never auto-renamed, never half-migrated, and
    therefore never a source of stranded references.

    Deterministic (each prefix is minted from the record's own ``Created``
    date, and v2 entropy is a hash of kind+slug) and interruption-safe by
    construction (operator finding, delivery cycle 0): every pass derives its
    work from CURRENT on-disk state, never from an earlier pass's in-run
    bookkeeping, so a rerun after a crash in ANY window converges.

    - Rename pass: a new-form target that already exists with the SAME
      internal memory id is this rename's own crash residue (deterministic
      minting is injective over distinct legacy records), so the leftover
      legacy file is removed to complete the interrupted step; only a target
      whose internal id disagrees raises.
    - Reference passes: stale backticked ``mem-``-prefixed tokens are
      DISCOVERED by scanning and resolved to their migrated record by applying
      the same canonical slug normalization as the rename mint, then looking
      up that slug in the directory — so references are repaired even when the
      rename happened in an earlier interrupted run (including a truncated
      legacy id whose trailing dash was stripped during minting). Scope: the memory root,
      every live doc surface (``docs/**/*.md``, configured plans/waves,
      plus repository-root markdown), and the ``memory_backfill_sources`` rows. Closed or
      unclassifiable wave directories are skipped silently — archives keep
      historical ids by policy — and only markdown is ever touched, so events
      ledgers and other append-only history are structurally out of reach.
    - A stale token on a live surface that cannot be resolved to a migrated
      record is returned in ``residual_references`` for loud reporting, never
      silently rewritten or dropped.

    Returns ``{"renamed", "skipped", "mapping", "references_repaired",
    "residual_references"}``.
    """
    from datetime import datetime as _dt
    from datetime import timezone as _tz

    memory_root = canonical_memory_root(root)
    if memory_root is None or not memory_root.is_dir():
        return {
            "renamed": 0,
            "skipped": 0,
            "mapping": {},
            "references_repaired": 0,
            "residual_references": [],
        }
    mapping: dict[str, str] = {}
    skipped = 0
    renamed = 0
    for path in sorted(memory_root.glob("*.md")):
        parsed = parse_memory_record(path)
        if not parsed:
            skipped += 1
            continue
        old_id = parsed["memory_id"]
        if " " in old_id or not old_id.startswith("mem-"):
            # New-form records AND non-mem bare ids are both left alone: the
            # migration renames only generated `mem-*` legacy records, so a
            # bare-id record is never half-migrated with stranded references
            # (operator scope ruling on the bare-id finding).
            skipped += 1
            continue
        slug_source = old_id[4:]
        timestamp = None
        created = str(parsed.get("created_at") or "")
        try:
            timestamp = _dt.strptime(created, "%Y-%m-%d").replace(tzinfo=_tz.utc)
        except ValueError:
            pass
        new_id = mint_memory_id(root, slug_source, timestamp=timestamp)
        new_path = _contained_record_path(root, new_id)
        if new_path.exists():
            existing = parse_memory_record(new_path)
            if existing and existing["memory_id"] == new_id:
                # Crash residue of this exact rename: the migrated copy is
                # already durable, so complete the interrupted step.
                path.unlink()
                mapping[old_id] = new_id
                renamed += 1
                continue
            raise ValueError(
                f"migration collision: {new_id!r} already exists with a "
                f"different internal id while renaming {old_id!r} — refusing"
            )
        original = line_endings.read(path)
        text = line_endings.to_lf(original)
        text = text.replace(f"Memory ID: `{old_id}`", f"Memory ID: `{new_id}`")
        new_path.write_text(line_endings.merge(original, text), encoding="utf-8", newline="")
        path.unlink()
        mapping[old_id] = new_id
        renamed += 1

    def _repair_text_file(path: Path) -> tuple[int, list[str]]:
        raw = line_endings.read(path)
        text = original = line_endings.to_lf(raw)
        repaired = 0
        unresolved: list[str] = []
        for token in sorted(set(_LEGACY_REF_TOKEN_RE.findall(text))):
            new_id = resolve_migrated_memory_id(root, token)
            if new_id is None:
                unresolved.append(token)
                continue
            text = text.replace(f"`{token}`", f"`{new_id}`")
            repaired += 1
        if text != original:
            path.write_text(line_endings.merge(raw, text), encoding="utf-8", newline="")
        return repaired, unresolved

    references_repaired = 0
    residual_references: list[dict[str, str]] = []

    def _repair_and_record(path: Path) -> None:
        nonlocal references_repaired
        repaired, unresolved = _repair_text_file(path)
        references_repaired += repaired
        for token in unresolved:
            residual_references.append(
                {"path": str(path.relative_to(root)), "token": token}
            )

    # Union the document corpus: configured record roots may sit outside docs.
    # Resolve ownership through bounded discovery, not the first grouping folder.
    roots = record_paths.load_record_roots(root)
    wave_statuses = {
        wave_dir: _wave_dir_status(wave_dir)
        for wave_dir in record_paths.discover_wave_dirs(root, roots)
        if (wave_dir / _vocab.RECORD_FILENAME).resolve()
        == root.resolve() / (wave_dir / _vocab.RECORD_FILENAME).relative_to(root)
    }
    paths = set(memory_root.glob("*.md")) | set(root.glob("*.md"))
    for corpus_root in (root / "docs", roots.plans, roots.waves):
        paths.update(corpus_root.rglob("*.md"))
    for path in sorted(paths):
        # Do not follow file or ancestor aliases, including aliases into closed
        # history. The repository root itself may legitimately be an OS alias.
        if path.resolve() != root.resolve() / path.relative_to(root):
            continue
        if path.is_relative_to(memory_root):
            if path.parent != memory_root:
                continue  # Archived memories retain their historical ids.
        elif roots.archive is not None and path.is_relative_to(roots.archive):
            # The read-only archive root keeps its records byte for byte
            # (change 1zim7). Decided after the memory-root branch so live
            # memory records are never skipped.
            continue
        elif path.is_relative_to(roots.waves):
            owner = next((parent for parent in path.parents if parent in wave_statuses), None)
            if owner is None or wave_statuses[owner] in (None, "closed"):
                continue
        _repair_and_record(path)

    db_path = root / ".wavefoundry" / "index" / "memory-state.sqlite"
    if db_path.exists():
        import sqlite3

        conn = sqlite3.connect(db_path)
        try:
            with conn:
                rows = conn.execute(
                    "SELECT DISTINCT memory_id FROM memory_backfill_sources "
                    "WHERE memory_id LIKE 'mem-%'"
                ).fetchall()
                for (stale_id,) in rows:
                    new_id = resolve_migrated_memory_id(root, str(stale_id))
                    if new_id is None:
                        residual_references.append(
                            {"path": "memory-state.sqlite", "token": str(stale_id)}
                        )
                        continue
                    conn.execute(
                        "UPDATE memory_backfill_sources SET memory_id=? "
                        "WHERE memory_id=?",
                        (new_id, stale_id),
                    )
                    references_repaired += 1
        finally:
            conn.close()
    return {
        "renamed": renamed,
        "skipped": skipped,
        "mapping": mapping,
        "references_repaired": references_repaired,
        "residual_references": residual_references,
    }


def canonical_memory_root(root: Path) -> Optional[Path]:
    """The memory root IFF it resolves to its canonical in-repo location.

    THE single containment chokepoint (delivery-review finding): every read
    (load/search/advisory/signature) AND write (add/reconcile) path resolves
    the memory root through here BEFORE traversing or mutating it. A symlinked
    ``docs/agents/memory`` — or any symlinked ancestor — that redirects the
    canonical path outside the repo returns None (readers degrade to empty;
    writers raise). ``resolve()`` follows every existing symlink component and
    appends the non-existent tail, so a symlinked ancestor is caught even
    before the ``memory`` child exists. Both sides are resolved, so a
    legitimately symlinked repo root (macOS ``/var``→``/private/var``) is not a
    false reject. The RETURNED path is unresolved so callers' repo-relative
    math against the unresolved ``root`` is unaffected.
    """
    repo = root.resolve()
    expected = repo / MEMORY_DIR
    memory_root = root / MEMORY_DIR
    try:
        if memory_root.resolve() != expected:
            return None
    except OSError:
        return None
    return memory_root


def _contained_record_path(root: Path, memory_id: str) -> Path:
    """Grammar-validated id → record path, with full resolved containment.

    Raises ValueError when the id is invalid OR the memory root is not
    canonically in-repo (symlink escape) OR the resolved record path would sit
    outside the canonical root. NEVER creates directories — the caller does
    ``mkdir`` only after this returns.
    """
    from path_containment import contained_resolved_path

    memory_id = validate_memory_id(memory_id)
    memory_root = canonical_memory_root(root)
    if memory_root is None:
        raise ValueError(
            "memory root resolves outside its canonical repository location "
            "(symlinked memory directory or ancestor) — refusing"
        )
    repo = root.resolve()
    expected_root = repo / MEMORY_DIR
    path = memory_root / f"{memory_id}.md"
    resolved = path.resolve()
    if resolved.parent != expected_root or contained_resolved_path(repo, resolved) is None:
        raise ValueError(f"memory id {memory_id!r} escapes the memory root")
    return path


def _contained_memory_subdir_path(root: Path, memory_id: str, subdir: str) -> Path:
    """Resolve one reserved memory subdirectory path without allowing escapes."""
    from path_containment import contained_resolved_path

    memory_id = validate_memory_id(memory_id)
    if subdir not in ("archive", "pointers"):
        raise ValueError(f"unknown memory subdirectory: {subdir!r}")
    memory_root = canonical_memory_root(root)
    if memory_root is None:
        raise ValueError(
            "memory root resolves outside its canonical repository location "
            "(symlinked memory directory or ancestor) — refusing"
        )
    repo = root.resolve()
    expected_parent = repo / MEMORY_DIR / subdir
    path = memory_root / subdir / f"{memory_id}.md"
    resolved = path.resolve()
    if resolved.parent != expected_parent or contained_resolved_path(repo, resolved) is None:
        raise ValueError(f"memory id {memory_id!r} escapes the {subdir} directory")
    return path


def _contained_purge_staging_path(root: Path, memory_id: str) -> Path:
    """Resolve the index-excluded purge staging path without allowing escapes."""
    from path_containment import contained_resolved_path

    memory_id = validate_memory_id(memory_id)
    memory_root = canonical_memory_root(root)
    if memory_root is None:
        raise ValueError(
            "memory root resolves outside its canonical repository location "
            "(symlinked memory directory or ancestor) — refusing"
        )
    repo = root.resolve()
    expected_parent = repo / MEMORY_ARCHIVE_DIR / ".purge-staging"
    path = memory_root / "archive" / ".purge-staging" / f"{memory_id}.md"
    resolved = path.resolve()
    if resolved.parent != expected_parent or contained_resolved_path(repo, resolved) is None:
        raise ValueError(f"memory id {memory_id!r} escapes the purge staging directory")
    return path


def _purge_body_present(path: Path) -> bool:
    """Whether a candidate purge body has a directory entry (link or not).

    ``os.lstat`` rather than ``exists() or is_symlink()``, which read any
    ``OSError`` as absent from Python 3.14 (wave 1zrak) and would hide a body
    the purge cannot inspect from the "refusing to guess" check. Only
    not-found and ``NotADirectoryError`` mean absent; every other ``OSError``
    propagates to the caller's ``memory_purge_failed`` refusal.
    """
    try:
        os.lstat(path)
    except (FileNotFoundError, NotADirectoryError):
        return False
    return True


def resolve_purge_memory_source(
    root: Path,
    memory_id: str,
    *,
    eligibility_confirmed: bool = False,
) -> tuple[Optional[Path], Optional[dict[str, Any]]]:
    """Resolve and validate the sole body authoritative for a purge attempt."""
    memory_id = validate_memory_id(memory_id)
    paths = (
        _contained_record_path(root, memory_id),
        _contained_memory_subdir_path(root, memory_id, "archive"),
        _contained_purge_staging_path(root, memory_id),
    )
    existing = [path for path in paths if _purge_body_present(path)]
    if len(existing) > 1:
        raise ValueError(
            f"{memory_id}: multiple active, archived, or purge-staged bodies exist; "
            "refusing to guess"
        )
    if not existing:
        return None, None
    path = existing[0]
    if path.is_symlink():
        raise ValueError(f"{memory_id}: purge source must not be a symlink")
    if not path.is_file():
        raise ValueError(f"{memory_id}: purge source is not a regular file")
    record = parse_memory_record(path)
    if record is None:
        raise ValueError(f"{memory_id}: malformed memory record")
    if record["status"] != "archived" and record["status"] not in ARCHIVE_ELIGIBLE_STATUSES:
        raise ValueError(
            f"{memory_id}: purge requires stale, superseded, rejected, or archived status"
        )
    if record["kind"] in ARCHIVE_PROTECTED_KINDS and not eligibility_confirmed:
        raise ValueError(
            f"{memory_id}: {record['kind']} is protected; set "
            "eligibility_confirmed=true after review"
        )
    return path, record


def render_memory_record(
    *,
    memory_id: str,
    kind: str,
    summary: str,
    evidence: list[str],
    targets: list[str],
    title: str = "",
    confidence: float = 0.6,
    status: str = "candidate",
    supersedes: str = "",
    source_exploration_cost: Optional[int] = None,
    source_event: str = "",
    validation: str = "",
    validated_by: str = "",
    action_delta: str = "",
    validation_rationale: str = "",
    evidence_verified: Optional[bool] = None,
    current_target_verified: Optional[bool] = None,
    canonical_overlap: str = "",
    date: Optional[str] = None,
    retarget_reason: str = "",
) -> str:
    """Render the canonical record markdown (the README template shape).

    ``source_exploration_cost`` (wave 1stwk), when set, records the measured
    consumed-token cost of the wave/repair-cycle that produced this record. It
    is the grounding unit the 1svuk estimated-exploration-avoided category
    reads; it is optional metadata, absent on manually-authored records.
    ``retarget_reason`` (change 249aq) is written as a ``Retarget reason:``
    line when a rewrite replaces targets that no longer resolve.
    """
    today = date or time.strftime("%Y-%m-%d")
    lines = [
        f"# {title or memory_id}",
        "",
        "Owner: Engineering",
        f"Status: {status}",
        f"Last verified: {today}",
        "",
        f"Memory ID: `{memory_id}`",
        f"Kind: `{kind}`",
        f"Confidence: {confidence}",
        f"Created: {today}",
        f"Updated: {today}",
    ]
    if source_exploration_cost is not None:
        lines.append(f"Source exploration cost: {int(source_exploration_cost)}")
    if source_event:
        if any(char in source_event for char in ("`", "\r", "\n")):
            raise ValueError("source_event must be a single line without backticks")
        lines.append(f"Source event: `{source_event}`")
        lines.append(f"Validation: {validation or 'pending'}")
    if validated_by:
        lines.append(f"Validated by: {validated_by}")
    if action_delta:
        lines.append(f"Action delta: {action_delta}")
    if validation_rationale:
        lines.append(f"Validation rationale: {validation_rationale}")
    if evidence_verified is not None:
        lines.append(f"Evidence verified: {str(bool(evidence_verified)).lower()}")
    if current_target_verified is not None:
        lines.append(
            f"Current target verified: {str(bool(current_target_verified)).lower()}"
        )
    if canonical_overlap:
        lines.append(f"Canonical overlap: {canonical_overlap}")
    if supersedes:
        lines.append(f"Supersedes: `{supersedes}`")
    if retarget_reason:
        # Change 249aq: a rewrite whose original targets are all gone records
        # why it names new ones.
        if not memory_single_line(retarget_reason):
            raise ValueError("retarget_reason must be a single line")
        lines.append(f"Retarget reason: {retarget_reason.strip()}")
    lines += ["", "## Summary", "", summary.strip(), "", "## Evidence", ""]
    lines += [f"- {e}" if e.lstrip().startswith("`") else f"- `{e}`" for e in evidence]
    lines += ["", "## Targets", ""]
    lines += [f"- {t}" if t.lstrip().startswith("`") else f"- `{t}`" for t in targets]
    return "\n".join(lines) + "\n"


def write_memory_record(root: Path, content: str, memory_id: str) -> Path:
    """Create a record with EXCLUSIVE creation (delivery-review finding).

    ``open(..., "x")`` is atomic O_EXCL — two concurrent adds that pick the
    same id cannot both succeed, so the TOCTOU window between an ``exists()``
    check and ``write_text`` is closed. A collision raises ``FileExistsError``
    (callers retry generated ids and surface the conflict for explicit ids).
    """
    # Validate containment BEFORE any mkdir (delivery-review finding): a
    # `mkdir(parents=True)` that ran first could materialize an external
    # `memory` directory through a symlinked ancestor even when the write is
    # ultimately refused. `_contained_record_path` proves canonical in-repo
    # containment and raises without touching the filesystem.
    path = _contained_record_path(root, memory_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with open(path, "x", encoding="utf-8", newline="") as fh:
            fh.write(content)
    except FileExistsError:
        raise FileExistsError(f"memory record already exists: {path}")
    return path


def create_memory_record(
    root: Path, content_for_id, base_id: str, *, explicit: bool
) -> tuple[Path, str]:
    """Write a record, retrying generated-id collisions atomically.

    ``content_for_id`` is a callable ``id -> rendered_markdown`` (the content
    embeds the id, so it is re-rendered per attempt). For an ``explicit`` id a
    collision is a hard ``FileExistsError``; for a generated id the collision
    is resolved by suffixing ``-2``, ``-3``, … and retrying the exclusive
    create — no pre-check, so concurrent creators converge on distinct files.
    Returns ``(path, memory_id)``.
    """
    if explicit:
        memory_id = validate_memory_id(base_id)
        return write_memory_record(root, content_for_id(memory_id), memory_id), memory_id
    base = validate_memory_id(base_id)
    memory_id = base
    n = 2
    while True:
        try:
            return write_memory_record(root, content_for_id(memory_id), memory_id), memory_id
        except FileExistsError:
            # New-form ids suffix the SLUG segment only, so truncation can
            # never corrupt the lifecycle prefix or strand the separator.
            if " " in base:
                head, slug_part = base.split(" ", 1)
                memory_id = f"{head} {slug_part[:56].rstrip('-') or 'record'}-{n}"
            else:
                memory_id = f"{base[:60]}-{n}"
            n += 1
            if n > 1000:  # pathological; never expected
                raise


_STATUS_LINE_RE = re.compile(r"^(Status:\s+)\S+\s*$", re.MULTILINE)
# Change 244fh: match only the date and leave the line ending and any
# following blank line intact (a trailing ``\s*$`` consumed the blank line
# before ``## Summary``); the lookahead also tolerates a CRLF ending.
_UPDATED_LINE_RE = re.compile(r"^(Updated:[ \t]*)\d{4}-\d{2}-\d{2}(?=[ \t]*\r?$)", re.MULTILINE)


def _replace_or_insert_metadata(text: str, pattern: re.Pattern[str], line: str) -> str:
    """Update metadata, keeping exactly one blank line before Summary."""
    header, marker, body = text.partition("\n## Summary")
    if not marker:
        if pattern.search(text):
            return pattern.sub(line, text, count=1)
        raise ValueError("memory record has no Summary section")
    if pattern.search(header):
        header = pattern.sub(line, header, count=1)
    else:
        header = header.rstrip("\r\n \t") + "\n" + line
    return header.rstrip("\r\n \t") + "\n" + marker + body


def record_memory_validation(
    root: Path,
    memory_id: str,
    *,
    verdict: str,
    action_delta: str,
    rationale: str,
    evidence_verified: bool,
    current_target_verified: bool,
    canonical_overlap: str,
    validated_by: str = "agent",
    superseded_by: str = "",
    date: Optional[str] = None,
) -> Path:
    """Persist a compact semantic validation judgment on a generated record."""
    if verdict not in ("promote", "retain", "reject", "rewrite"):
        raise ValueError("verdict must be promote, retain, reject, or rewrite")
    if canonical_overlap not in ("none", "supplements", "duplicates"):
        raise ValueError("canonical_overlap must be none, supplements, or duplicates")
    for label, value in (
        ("action_delta", action_delta),
        ("rationale", rationale),
        ("validated_by", validated_by),
    ):
        stripped = str(value or "").strip()
        problems = []
        if not stripped or not memory_single_line(value):
            problems.append(f"{label} must be a non-empty single line")
        if label != "validated_by" and len(stripped) > MEMORY_RATIONALE_MAX_CHARS:
            problems.append(f"{label} exceeds {MEMORY_RATIONALE_MAX_CHARS} characters")
        if problems:
            raise ValueError("; ".join(problems))
    path = _contained_record_path(root, memory_id)
    if not path.is_file():
        raise FileNotFoundError(f"memory record not found: {memory_id}")
    original = line_endings.read(path)
    text = line_endings.to_lf(original)
    parsed = parse_memory_record(path, text)
    if parsed is None:
        raise ValueError(f"{memory_id}: malformed memory record")
    if not parsed.get("source_event"):
        raise ValueError(f"{memory_id}: only evidence-derived records can be validated")
    if verdict in ("promote", "retain", "rewrite"):
        if not evidence_verified or not current_target_verified:
            raise ValueError(
                f"{verdict} requires evidence_verified and current_target_verified"
            )
        if canonical_overlap == "duplicates":
            raise ValueError(
                f"{verdict} cannot use canonical_overlap='duplicates'; reject the draft"
            )
    new_status = {
        "promote": "active",
        "retain": "candidate",
        "reject": "rejected",
        "rewrite": "superseded",
    }[verdict]
    if verdict == "rewrite":
        superseded_by = validate_memory_id(superseded_by)
    today = date or time.strftime("%Y-%m-%d")
    text = _STATUS_LINE_RE.sub(rf"\g<1>{new_status}", text, count=1)
    text = _UPDATED_LINE_RE.sub(rf"\g<1>{today}", text, count=1)
    replacements = (
        (_VALIDATION_RE, f"Validation: {verdict}"),
        (_VALIDATED_BY_RE, f"Validated by: {validated_by.strip()}"),
        (_ACTION_DELTA_RE, f"Action delta: {action_delta.strip()}"),
        (_VALIDATION_RATIONALE_RE, f"Validation rationale: {rationale.strip()}"),
        (_EVIDENCE_VERIFIED_RE, f"Evidence verified: {str(bool(evidence_verified)).lower()}"),
        (
            _CURRENT_TARGET_VERIFIED_RE,
            f"Current target verified: {str(bool(current_target_verified)).lower()}",
        ),
        (_CANONICAL_OVERLAP_RE, f"Canonical overlap: {canonical_overlap}"),
    )
    for pattern, line in replacements:
        text = _replace_or_insert_metadata(text, pattern, line)
    if superseded_by:
        text = _replace_or_insert_metadata(
            text, _SUPERSEDED_BY_RE, f"Superseded by: `{superseded_by}`"
        )
    path.write_text(line_endings.merge(original, text), encoding="utf-8", newline="")
    return path


def reconcile_memory_record(
    root: Path,
    memory_id: str,
    new_status: str,
    *,
    superseded_by: str = "",
    date: Optional[str] = None,
    check_note: str = "",
    checked_at: str = "",
    check_flags: Iterable[str] = (),
) -> Path:
    """Status transition preserving history — never deletes, never rewrites
    content. A ``superseded`` transition requires ``superseded_by``.

    Change 246to: without ``check_note`` only the ``Status:`` line changes.
    With one the call is a recorded check: ``Updated:`` is re-stamped with
    the check's date and ``Checked at:`` (ISO 8601 UTC, ``checked_at`` or
    now), ``Check note:`` and ``Check flags:`` (``check_flags`` joined by
    commas, or ``none``) are written. The caller content-checks the note.
    """
    if new_status not in MEMORY_STATUSES:
        raise ValueError(f"unknown memory status: {new_status!r}")
    if new_status == "superseded" and not superseded_by:
        raise ValueError("a superseded record requires superseded_by")
    if superseded_by:
        superseded_by = validate_memory_id(superseded_by)
    check_note = str(check_note or "").strip()
    if check_note and not memory_single_line(check_note):
        raise ValueError("check_note must be a single line")
    if check_note:
        checked_at = str(checked_at or "").strip() or check_timestamp()
        if _checked_at_ts(checked_at) is None:
            raise ValueError("checked_at must be an ISO 8601 UTC timestamp (YYYY-MM-DDTHH:MM:SSZ)")
    path = _contained_record_path(root, memory_id)
    if not path.is_file():
        raise FileNotFoundError(f"memory record not found: {memory_id}")
    original = line_endings.read(path)
    text = line_endings.to_lf(original)
    text, n = _STATUS_LINE_RE.subn(rf"\g<1>{new_status}", text, count=1)
    if n == 0:
        raise ValueError(f"{memory_id}: no Status line to update")
    if check_note:
        today = date or checked_at[:10]
        if _UPDATED_LINE_RE.search(text):
            text = _UPDATED_LINE_RE.sub(rf"\g<1>{today}", text, count=1)
        flags = ", ".join(str(flag) for flag in check_flags or ()) or "none"
        for label, pattern, value in (
            ("Checked at", _CHECKED_AT_RE, checked_at),
            ("Check note", _CHECK_NOTE_RE, check_note),
            ("Check flags", _CHECK_FLAGS_RE, flags),
        ):
            # Drop an earlier line, then insert, so the note is written
            # literally rather than read as a replacement template.
            header, marker, body = text.partition("\n## Summary")
            header = re.sub(rf"^{re.escape(label)}:[^\n]*\n", "", header, flags=re.MULTILINE)
            text = header + marker + body
            text = _replace_or_insert_metadata(text, pattern, f"{label}: {value}")
    if superseded_by and not _SUPERSEDED_BY_RE.search(text):
        text = text.replace(
            f"Kind: `", f"Superseded by: `{superseded_by}`\nKind: `", 1
        )
    path.write_text(line_endings.merge(original, text), encoding="utf-8", newline="")
    return path


def archive_eligibility(record: dict[str, Any]) -> dict[str, Any]:
    """Return explicit archive eligibility and the protected-kind review cue."""
    status = str(record.get("status") or "")
    kind = str(record.get("kind") or "")
    eligible = status in ARCHIVE_ELIGIBLE_STATUSES
    return {
        "eligible": eligible,
        "protected": kind in ARCHIVE_PROTECTED_KINDS,
        "reason": (
            "record status is archive-eligible"
            if eligible
            else "archive requires stale, superseded, or rejected status"
        ),
    }


def _render_archive_manifest(records: Iterable[dict[str, Any]]) -> str:
    """Render the sole ordinary-discovery view of archived memory."""
    lines = ["# Memory archive", "", "Owner: Engineering", "Role: memory-archive", "Category: specialist", "Status: active",
             f"Last verified: {time.strftime('%Y-%m-%d')}", "",
             "Searchable compact register for history-worthy retired memory. Full bodies remain under",
             "`docs/agents/memory/archive/` and are excluded from ordinary indexing; this register remains indexed.", ""]
    for record in sorted(records, key=lambda item: item["memory_id"]):
        targets = ", ".join(f"`{value}`" for value in record.get("target_refs") or []) or "—"
        archive_path = record.get("archive_path") or f"{MEMORY_ARCHIVE_DIR}/{record['memory_id']}.md"
        lines += [f"## {record['memory_id']}", "",
                  f"- Title: `{record.get('title') or record['memory_id']}`", f"- Kind: `{record['kind']}`",
                  f"- Targets: {targets}", f"- Archived: `{record.get('archived_at') or 'unknown'}`",
                  f"- Successor: `{record.get('superseded_by') or 'none'}`",
                  f"- Archive path: `{archive_path}`", ""]
    return "\n".join(lines).rstrip() + "\n"


def _atomic_replace_text(path: Path, content: str) -> None:
    """Publish one complete text file atomically in its destination directory."""
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = tempfile.NamedTemporaryFile(
        mode="w",
        encoding="utf-8",
        newline="",
        prefix=f".{path.name}.",
        suffix=".tmp",
        dir=path.parent,
        delete=False,
    )
    tmp_path = Path(handle.name)
    try:
        with handle:
            handle.write(content)
            handle.flush()
        tmp_path.replace(path)
    finally:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass


def source_event_digest(source_event: str) -> str:
    """Return the non-reversible identity stored for a purged source event."""
    return hashlib.sha256(str(source_event or "").encode("utf-8")).hexdigest()


def _purge_disposition_path(root: Path) -> Path:
    path = root / MEMORY_PURGE_DISPOSITIONS
    # is_symlink() can suppress permission errors on newer Python versions.
    for entry in (path.parent, path):
        try:
            mode = entry.lstat().st_mode
        except FileNotFoundError:
            continue
        except OSError as exc:
            raise ValueError("memory purge disposition authority is unreadable") from exc
        if stat.S_ISLNK(mode):
            raise ValueError("memory purge disposition authority must not be a symlink")
    try:
        path.parent.resolve().relative_to(root.resolve())
    except OSError as exc:
        raise ValueError("memory purge disposition authority is unreadable") from exc
    except ValueError as exc:
        raise ValueError("memory purge disposition authority escapes repository root") from exc
    return path


def load_purged_source_event_digests(root: Path) -> set[str]:
    """Load the repo-visible, non-indexed finality authority for purged sources."""
    path = _purge_disposition_path(root)
    try:
        mode = path.lstat().st_mode
    except FileNotFoundError:
        return set()
    except OSError as exc:
        raise ValueError("memory purge disposition authority is unreadable") from exc
    if not stat.S_ISREG(mode):
        raise ValueError("memory purge disposition authority must be a regular file")
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError("memory purge disposition authority is unreadable") from exc
    schema_version = payload.get("schema_version") if isinstance(payload, dict) else None
    if type(schema_version) is not int or schema_version != 1:
        raise ValueError("memory purge disposition authority has an unsupported schema")
    values = payload.get("source_event_sha256")
    if not isinstance(values, list):
        raise ValueError("memory purge disposition authority has invalid entries")
    if any(not isinstance(value, str) for value in values):
        raise ValueError("memory purge disposition authority has invalid entries")
    digests = set(values)
    if any(not re.fullmatch(r"[0-9a-f]{64}", value) for value in digests):
        raise ValueError("memory purge disposition authority has invalid entries")
    return digests


def record_purged_source_event(root: Path, source_event: str) -> Path:
    """Persist one hash-only source disposition before its memory body is deleted."""
    source_event = str(source_event or "").strip()
    if not source_event:
        raise ValueError("source_event is required")
    path = _purge_disposition_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    digests = load_purged_source_event_digests(root)
    digests.add(source_event_digest(source_event))
    _atomic_replace_text(
        path,
        json.dumps(
            {"schema_version": 1, "source_event_sha256": sorted(digests)},
            indent=2,
            sort_keys=True,
        ) + "\n",
    )
    return path


def rebuild_archive_manifest(root: Path) -> Path:
    """Atomically derive the archive manifest and retire legacy pointers.

    This is safe to retry after any interrupted archival: archive bodies are
    the source of truth, so no in-run list is needed to reconstruct the view.
    """
    memory_root = canonical_memory_root(root)
    if memory_root is None:
        raise ValueError("memory root resolves outside its canonical repository location")
    legacy_root = memory_root / "pointers"
    legacy_files: list[Path] = []
    if legacy_root.is_symlink():
        raise ValueError("legacy memory pointer directory must not be a symlink")
    if legacy_root.exists():
        if not legacy_root.is_dir():
            raise ValueError("legacy memory pointer path must be a directory")
        for path in sorted(legacy_root.iterdir()):
            if path.is_symlink() or not path.is_file() or path.suffix.lower() != ".md":
                raise ValueError(
                    f"unrecognized legacy memory pointer residue: {path.name}"
                )
            record = parse_memory_record(path)
            expected_archive_path = f"{MEMORY_ARCHIVE_DIR}/{path.stem}.md"
            if (
                record is None
                or record.get("status") != "archived"
                or record.get("memory_id") != path.stem
                or record.get("pointer_to") != path.stem
                or record.get("archive_path") != expected_archive_path
            ):
                raise ValueError(
                    f"unrecognized legacy memory pointer residue: {path.name}"
                )
            legacy_files.append(path)

    records: list[dict[str, Any]] = []
    for path in sorted((memory_root / "archive").glob("*.md")):
        record = parse_memory_record(path)
        if record is not None and record.get("status") == "archived":
            records.append(record)
    manifest_path = root / MEMORY_ARCHIVE_MANIFEST
    _atomic_replace_text(manifest_path, _render_archive_manifest(records))
    if legacy_root.is_dir():
        for path in legacy_files:
            path.unlink()
        try:
            legacy_root.rmdir()
        except OSError:
            pass
    return manifest_path


def migrate_legacy_memory_pointers(root: Path) -> Optional[Path]:
    """Replace the retired per-record pointer directory when it is present.

    Archive bodies are the authority, so setup and upgrade can safely derive
    the compact register and remove only the old generated pointer copies.
    Repositories without that exact real directory remain byte-untouched.
    """
    memory_root = canonical_memory_root(root)
    if memory_root is None:
        raise ValueError("memory root resolves outside its canonical repository location")
    legacy_root = memory_root / "pointers"
    if legacy_root.is_symlink():
        raise ValueError("legacy memory pointer directory must not be a symlink")
    if not legacy_root.exists():
        return None
    if not legacy_root.is_dir():
        raise ValueError("legacy memory pointer path must be a directory")
    return rebuild_archive_manifest(root)


def archive_memory_record(
    root: Path,
    memory_id: str,
    *,
    reason: str,
    eligibility_confirmed: bool = False,
    date: Optional[str] = None,
    _interrupt_after: str = "",
) -> dict[str, Any]:
    """State-derived rename + compact archive-register publication.

    The caller serializes this transaction with the shared cross-process
    memory/review lock and holds a writer-owned memory fence. Every retry
    re-derives progress from the active body, archive body, and register
    currently on disk. The body is renamed with ``Path.replace``; copy/delete
    is never used.
    """
    memory_id = validate_memory_id(memory_id)
    reason = str(reason or "").strip()
    if not reason or any(char in reason for char in ("\r", "\n")):
        raise ValueError("archive_reason must be a non-empty single line")
    active_path = _contained_record_path(root, memory_id)
    archive_path = _contained_memory_subdir_path(root, memory_id, "archive")

    if active_path.exists() and archive_path.exists():
        raise ValueError(
            f"{memory_id}: both active and archived bodies exist; refusing to guess"
        )

    moved = False
    if archive_path.is_file():
        original = line_endings.read(archive_path)
        text = line_endings.to_lf(original)
        record = parse_memory_record(archive_path, text)
        if record is None:
            # The first transition deliberately moves the still-retired body
            # under the index-excluded archive path before rewriting metadata.
            # Parse it against its stable id so a retry can finish that state.
            record = parse_memory_record(active_path, text)
        if record is None:
            raise ValueError(f"{memory_id}: malformed archived memory body")
    elif active_path.is_file():
        original = line_endings.read(active_path)
        text = line_endings.to_lf(original)
        record = parse_memory_record(active_path, text)
        if record is None:
            raise ValueError(f"{memory_id}: malformed memory record")
        eligibility = archive_eligibility(record)
        if not eligibility["eligible"]:
            raise ValueError(f"{memory_id}: {eligibility['reason']}")
        if eligibility["protected"] and not eligibility_confirmed:
            raise ValueError(
                f"{memory_id}: {record['kind']} is protected; set "
                "eligibility_confirmed=true only after verifying it is no longer operational"
            )
        archive_path.parent.mkdir(parents=True, exist_ok=True)
        active_path.replace(archive_path)
        moved = True
        if _interrupt_after == "body_rename":
            raise RuntimeError("injected interruption after body rename")
    else:
        raise FileNotFoundError(f"memory record not found: {memory_id}")

    if record["status"] != "archived":
        eligibility = archive_eligibility(record)
        if not eligibility["eligible"]:
            raise ValueError(f"{memory_id}: {eligibility['reason']}")
        if eligibility["protected"] and not eligibility_confirmed:
            raise ValueError(
                f"{memory_id}: {record['kind']} is protected; set "
                "eligibility_confirmed=true only after verifying it is no longer operational"
            )
        today = date or time.strftime("%Y-%m-%d")
        if _date_ts(today) is None:
            raise ValueError("archive date must be YYYY-MM-DD")
        text = _STATUS_LINE_RE.sub(r"\g<1>archived", text, count=1)
        text = _UPDATED_LINE_RE.sub(rf"\g<1>{today}", text, count=1)
        text = _replace_or_insert_metadata(text, _ARCHIVED_RE, f"Archived: {today}")
        text = _replace_or_insert_metadata(
            text, _ARCHIVE_REASON_RE, f"Archive reason: {reason}"
        )
        text = _replace_or_insert_metadata(
            text,
            _ARCHIVE_PATH_RE,
            f"Archive path: `{MEMORY_ARCHIVE_DIR}/{memory_id}.md`",
        )
        _atomic_replace_text(archive_path, line_endings.merge(original, text))
        if _interrupt_after == "status_rewrite":
            raise RuntimeError("injected interruption after status rewrite")
        record = parse_memory_record(archive_path)
        if record is None:
            raise ValueError(f"{memory_id}: archived body failed schema validation")

    record["record_type"] = "archive_body"
    no_op = not moved
    manifest_path = rebuild_archive_manifest(root)
    if _interrupt_after == "register_publish":
        raise RuntimeError("injected interruption after manifest publication")
    register_entry = dict(record)
    register_entry["record_type"] = "archive_register_entry"
    return {
        "archive_path": archive_path,
        "register_path": manifest_path,
        "record": record,
        "register_entry": register_entry,
        "moved": moved,
        "no_op": no_op,
    }


def purge_memory_record(
    root: Path,
    memory_id: str,
    *,
    eligibility_confirmed: bool = False,
    _interrupt_after: str = "",
) -> dict[str, Any]:
    """Permanently remove one reviewed, retired record and rebuild the register.

    The body first moves to an index-excluded staging path. Register publication
    either succeeds before deletion, or the move is rolled back. A retry can
    complete either interruption window from the staged body alone.
    """
    memory_id = validate_memory_id(memory_id)
    staging_path = _contained_purge_staging_path(root, memory_id)
    path, _record = resolve_purge_memory_source(
        root, memory_id, eligibility_confirmed=eligibility_confirmed
    )
    if path == staging_path:
        manifest_path = rebuild_archive_manifest(root)
        if _interrupt_after == "register_publish":
            raise OSError("injected interruption after purge register publication")
        staging_path.unlink()
        try:
            staging_path.parent.rmdir()
        except OSError:
            pass
        return {
            "purged": True,
            "no_op": False,
            "recovered": True,
            "memory_id": memory_id,
            "path": staging_path,
            "manifest_path": manifest_path,
        }

    if path is None:
        rebuild_archive_manifest(root)
        return {"purged": False, "no_op": True, "memory_id": memory_id}
    staging_path.parent.mkdir(parents=True, exist_ok=True)
    path.replace(staging_path)
    if _interrupt_after == "body_stage":
        raise OSError("injected interruption after purge body staging")
    try:
        manifest_path = rebuild_archive_manifest(root)
    except (OSError, ValueError):
        try:
            staging_path.replace(path)
            staging_path.parent.rmdir()
        except OSError as rollback_error:
            raise OSError(
                f"{memory_id}: archive-register publication failed and purge body "
                f"rollback failed; recoverable body remains at {staging_path}"
            ) from rollback_error
        raise
    if _interrupt_after == "register_publish":
        raise OSError("injected interruption after purge register publication")
    staging_path.unlink()
    try:
        staging_path.parent.rmdir()
    except OSError:
        pass
    return {
        "purged": True,
        "no_op": False,
        "recovered": False,
        "memory_id": memory_id,
        "path": path,
        "manifest_path": manifest_path,
    }


def _median_commit_interval_days(values: Iterable[int]) -> Optional[float]:
    times = sorted({int(ts) for ts in values if int(ts) > 0})
    ordered = sorted(
        newer - older for older, newer in zip(times, times[1:])
        if newer > older
    )
    if not ordered:
        return None
    middle = len(ordered) // 2
    median_gap = (
        float(ordered[middle])
        if len(ordered) % 2
        else (ordered[middle - 1] + ordered[middle]) / 2.0
    )
    return max(median_gap / 86400.0, 1.0 / 86400.0)


def _target_cadences(
    target_refs: Iterable[str],
    commit_times_by_path: Optional[dict[str, list[int]]],
) -> list[Optional[float]]:
    histories = commit_times_by_path or {}
    return [
        _median_commit_interval_days(histories.get(ref, []))
        for ref in target_refs
        if not ref.startswith(("symbol:", "community:"))
    ]


def adaptive_churn_halving_commits(
    target_refs: Iterable[str],
    commit_times_by_path: Optional[dict[str, list[int]]] = None,
) -> int:
    """Return the conservative cadence-derived tactical churn half-life."""
    candidates: list[int] = []
    for cadence_days in _target_cadences(target_refs, commit_times_by_path):
        if cadence_days is None:
            candidates.append(CHURN_DECAY_HALVING_COMMITS)
            continue
        derived = round(
            CHURN_DECAY_HALVING_COMMITS
            * ADAPTIVE_CADENCE_MULTIPLIER_DAYS
            / cadence_days
        )
        candidates.append(max(
            ADAPTIVE_CHURN_MIN_HALVING_COMMITS,
            min(ADAPTIVE_CHURN_MAX_HALVING_COMMITS, derived),
        ))
    return min(candidates, default=CHURN_DECAY_HALVING_COMMITS)


def adaptive_time_halving_days(
    target_refs: Iterable[str],
    commit_times_by_path: Optional[dict[str, list[int]]] = None,
) -> int:
    """Return the conservative cadence-derived time-sensitive half-life."""
    candidates: list[int] = []
    for cadence_days in _target_cadences(target_refs, commit_times_by_path):
        if cadence_days is None:
            candidates.append(TIME_DECAY_HALVING_DAYS)
            continue
        derived = round(cadence_days * ADAPTIVE_TIME_CADENCE_MULTIPLIER)
        candidates.append(max(
            ADAPTIVE_TIME_MIN_HALVING_DAYS,
            min(ADAPTIVE_TIME_MAX_HALVING_DAYS, derived),
        ))
    return min(candidates, default=TIME_DECAY_HALVING_DAYS)


def memory_comparability_partition(
    record: dict[str, Any], *, exact_target_match: bool = False
) -> tuple[Any, ...]:
    """Policy identity inside which freshness/relevance may reorder records."""
    return (
        round(float(record.get("confidence") or 0.5), 2),
        str(record.get("status") or ""),
        bool(exact_target_match),
        MEMORY_KIND_POLICY_FAMILY.get(str(record.get("kind") or ""), "other"),
    )


def memory_policy_sort_key(
    record: dict[str, Any],
    decay: dict[str, Any],
    *,
    exact_target_match: bool = False,
    relevance_rank: int = 0,
    centrality: float = 0.0,
) -> tuple[Any, ...]:
    """Canonical policy -> freshness -> relevance -> centrality ordering."""
    base_band, status, exact, family = memory_comparability_partition(
        record, exact_target_match=exact_target_match
    )
    return (
        0 if exact else 1,
        -base_band,
        _MEMORY_STATUS_ORDER.get(status, 99),
        _MEMORY_FAMILY_ORDER.get(family, 99),
        -round(float(decay.get("effective_confidence") or 0.0), 6),
        int(relevance_rank),
        -float(centrality),
        str(record.get("memory_id") or ""),
    )


def revalidation_state(resolution: Optional[dict[str, Any]]) -> dict[str, Any]:
    """Resolution flags and canonical churn paths from ``resolve_memory_refs``.

    Change 246to Requirement 1: reads each target ref's ``state``, never
    ``blocking``. Returns ``{"unresolved": [...], "not_canonical": [...],
    "canonical_paths": [...]}``: the target entries that set
    ``target_unresolved`` and ``target_not_canonical``, and the canonical path
    of every ``resolved`` or ``suffix_only`` file target, in ref order.
    """
    unresolved: list[dict[str, Any]] = []
    not_canonical: list[dict[str, Any]] = []
    paths: list[str] = []
    for entry in (resolution or {}).get("refs") or []:
        if entry.get("role") != "target":
            continue
        state, form = entry.get("state"), entry.get("form")
        if form == "symbol":
            if state == "unresolved":
                unresolved.append(entry)
            continue
        if form in ("community", "uri"):
            continue
        # Every other target is a file target (an over-long ref is
        # ``unresolved`` with form ``other``).
        if state in ("unresolved", "ambiguous"):
            unresolved.append(entry)
        elif state in ("resolved", "suffix_only"):
            if state == "suffix_only":
                not_canonical.append(entry)
            canonical = entry.get("resolved_path") or entry.get("ref")
            if canonical and canonical not in paths:
                paths.append(canonical)
    return {"unresolved": unresolved, "not_canonical": not_canonical,
            "canonical_paths": paths}


def apply_decay(
    record: dict[str, Any],
    *,
    index_dir: Optional[Path] = None,
    now: Optional[float] = None,
    churn_provider: Optional[Any] = None,
    commit_times_by_path: Optional[dict[str, list[int]]] = None,
    root: Optional[Path] = None,
    tree: Optional["MemoryRefTree"] = None,
    resolution: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Kind-aware effective confidence and the derived revalidation flag.

    Returns ``{effective_confidence, decay_basis, needs_reverification,
    revalidation_reasons, briefing_included, halving_commits}`` and, for
    time-decayed kinds, ``halving_days``. Nothing is written to the record.

    Change 246to: churn never lowers confidence. ``revalidation_reasons``
    holds, in this order, ``target_unresolved`` (a file target ``unresolved``
    or ``ambiguous``, or an ``unresolved`` ``symbol:`` target),
    ``target_churn`` (commits on a target's canonical path strictly after the
    last recorded check reach ``adaptive_churn_halving_commits``) and
    ``target_not_canonical`` (a ``suffix_only`` file target).
    ``needs_reverification`` is true for the first two. Only
    ``environment_gotcha`` and ``dependency_gotcha`` decay, by age since the
    last recorded check.

    ``resolution`` is ``resolve_memory_refs`` over the record's targets; with
    ``root`` instead it is computed here (reusing ``tree``). Without either,
    no resolution flag is set and the raw file refs are the churn paths.
    ``churn_provider`` is a callable ``(path, since_ts) -> int`` keyed by
    canonical path, so a batch reads the store once; without it the
    standalone per-path store read is used.
    """
    now = now or time.time()
    kind = record["kind"]
    base = float(record.get("confidence") or 0.5)
    out: dict[str, Any] = {
        "effective_confidence": base,
        "decay_basis": "none",
        "needs_reverification": False,
        "revalidation_reasons": [],
        "briefing_included": True,
    }
    if resolution is None and root is not None:
        resolution = resolve_memory_refs(
            root, targets=record.get("target_refs") or [], tree=tree)
    if resolution is not None:
        state = revalidation_state(resolution)
        churn_paths = state["canonical_paths"]
    else:
        state = {"unresolved": [], "not_canonical": []}
        churn_paths = [
            ref for ref in (record.get("target_refs") or [])
            if not ref.startswith(("symbol:", "community:"))
        ]
    since_ts = last_check_ts(record)

    def _max_target_churn() -> int:
        if not churn_paths:
            return 0
        if churn_provider is not None:
            return max((int(churn_provider(ref, since_ts)) for ref in churn_paths), default=0)
        if index_dir is None:
            return 0
        try:
            import index_state_store as iss
        except ImportError:
            return 0
        worst = 0
        for ref in churn_paths:
            fresh = iss.freshness_for_path(index_dir, ref, since_ts=since_ts)
            if fresh:
                worst = max(worst, int(fresh.get("commits_since") or 0))
        return worst

    churn = _max_target_churn()
    halving = adaptive_churn_halving_commits(churn_paths, commit_times_by_path)
    out["halving_commits"] = halving
    if churn:
        out["decay_basis"] = f"target_churn:{churn} (flag only)"
    if kind in TIME_DECAYED_KINDS and since_ts:
        age_days = max(0.0, (now - since_ts) / 86400.0)
        halving_days = adaptive_time_halving_days(churn_paths, commit_times_by_path)
        out["halving_days"] = halving_days
        if age_days > 0:
            out["effective_confidence"] = base / (
                1.0 + age_days / float(halving_days)
            )
            out["decay_basis"] = (
                f"age_days:{round(age_days)};halving_days:{halving_days}"
            )
        out["briefing_included"] = out["effective_confidence"] >= BRIEFING_CONFIDENCE_FLOOR
    # decision / operator_preference / fragile_file and the tactical kinds:
    # no confidence change from age or churn.
    reasons: list[str] = []
    if state["unresolved"]:
        reasons.append("target_unresolved")
    if churn and churn >= halving:
        reasons.append("target_churn")
    if state["not_canonical"]:
        reasons.append("target_not_canonical")
    out["revalidation_reasons"] = reasons
    out["needs_reverification"] = any(
        reason in ("target_unresolved", "target_churn") for reason in reasons)
    return out


def match_targets(record: dict[str, Any], path: str = "", symbol: str = "") -> bool:
    """Does this record target the given file path or symbol?"""
    for ref in record.get("target_refs") or []:
        if ref.startswith("symbol:"):
            if symbol and ref[len("symbol:"):] in (symbol, symbol.split(".")[-1]):
                return True
        elif ref.startswith("community:"):
            continue  # community scope resolves via the graph, not here
        elif path:
            norm = path.replace("\\", "/")
            if norm == ref or norm.endswith("/" + ref) or ref.endswith("/" + norm):
                return True
    return False


# --- Exact/near-exact duplicate detection (wave 1stwm / change 1stwl) ---
# DETECTION ONLY. This never marks a record superseded/stale, never merges, and
# never deletes — reconciliation stays an explicit operator action, preserving
# the never-auto-rewrite invariant in this module's header. It exists so
# re-running candidate supply (`memory_propose`) is idempotent and so a
# manual add that echoes an existing record is surfaced, not silently
# duplicated. This is exact/normalized detection, NOT fuzzy similarity: no
# embeddings, no similarity model, so the same inputs always yield the same
# verdict.

def normalize_summary(summary: str) -> str:
    """Fixed, documented normalization for duplicate comparison.

    Unicode-casefold, replace every run of non-letter/number characters
    (whitespace, punctuation) with a single space, and trim. Deterministic: identical
    inputs always yield the same key (the AC-4 determinism contract). Used
    only for duplicate detection, never persisted.
    """
    folded = (summary or "").casefold()
    out: list[str] = []
    separating = False
    for char in folded:
        if char.isalnum():
            if separating and out:
                out.append(" ")
            out.append(char)
            separating = False
        else:
            separating = True
    return "".join(out).strip()


def _canonical_ref(value: Any) -> str:
    return str(value or "").strip().strip("`").strip()


def _evidence_identity(value: Any) -> str:
    """Typed originating evidence identity; generic wave/path refs are context."""
    ref = _canonical_ref(value)
    return ref if re.match(r"^(?:ev-|finding[:-]|syn-)", ref) else ""


def _dup_content_key(record: dict[str, Any]) -> tuple[str, tuple[str, ...], str]:
    """The normalized ``(kind, sorted targets, normalized summary)`` identity."""
    kind = record.get("kind") or ""
    targets = tuple(sorted(
        _canonical_ref(value) for value in (record.get("target_refs") or [])
        if _canonical_ref(value)
    ))
    return (kind, targets, normalize_summary(record.get("summary") or ""))


def find_duplicates(
    record: dict[str, Any], existing: Iterable[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Existing non-history records that duplicate ``record`` — DETECTION ONLY.

    Two independent signals, reported and never auto-resolved:

    - ``evidence_ref``: the two records share at least one ``## Evidence`` ref
      (an originating event id, a wave/change id, or a path). The shared refs
      are returned so a caller (e.g. ``memory_propose``) can decide
      precisely — a re-draft of the same ledger event reproduces that event's
      id ref exactly, which is what makes candidate supply idempotent.
    - ``normalized_content``: the ``(kind, sorted targets, normalized summary)``
      identities are equal (summary compared after ``normalize_summary``).

    Only ``active``/``candidate`` records are compared — retired history
    (``stale``/``superseded``/``rejected``) is never a duplicate. The record's
    own id is skipped. Returns, per matched record,
    ``{memory_id, signals, shared_evidence}``; this function mutates nothing.
    """
    rec_id = record.get("memory_id") or ""
    rec_evidence = {
        identity for value in (record.get("evidence_refs") or [])
        if (identity := _evidence_identity(value))
    }
    rec_key = _dup_content_key(record)
    matches: list[dict[str, Any]] = []
    for other in existing:
        if other.get("status") not in ("active", "candidate"):
            continue
        other_id = other.get("memory_id") or ""
        if rec_id and other_id and other_id == rec_id:
            continue
        signals: list[str] = []
        shared = sorted(
            rec_evidence & {
                identity for value in (other.get("evidence_refs") or [])
                if (identity := _evidence_identity(value))
            }
        )
        if shared:
            signals.append("evidence_ref")
        other_key = _dup_content_key(other)
        if rec_key[2] and other_key[2] and other_key == rec_key:
            signals.append("normalized_content")
        if signals:
            matches.append({
                "memory_id": other_id,
                "signals": signals,
                "shared_evidence": shared,
            })
    return matches


# --- Admission floor: ref resolution and content reasons (change 249aq) ---
# Deterministic and model-free. Resolution reads only the working tree and the
# record roots: never Git, the index or the network. "At HEAD" in the memory
# arc means the working tree of the current checkout, so a target in an
# uncommitted new file resolves. Admission applies these to new writes only;
# a caller that judges existing records reads each ref's ``state`` instead of
# ``blocking``.

MEMORY_REF_PATH_EXTENSIONS = (
    ".py", ".pyi", ".md", ".json", ".jsonl", ".toml", ".yaml", ".yml", ".txt",
    ".ini", ".cfg", ".lock", ".ps1", ".sh", ".cmd", ".bat", ".js", ".mjs",
    ".cjs", ".ts", ".tsx", ".jsx", ".css", ".html", ".sql", ".java", ".kt",
    ".go", ".rs", ".c", ".h", ".cpp", ".hpp", ".cs", ".swift", ".rb", ".php",
)
MEMORY_REF_STATES = ("resolved", "suffix_only", "ambiguous", "unresolved", "unchecked")
# Directories the ``memory_ref_tree`` walk never enters, at any depth.
MEMORY_REF_PRUNED_DIRS = frozenset({
    ".git", "node_modules", "bower_components", "vendor", "third_party",
    "site-packages", "dist-packages", ".venv", "venv", "__pycache__", ".tox",
    ".mypy_cache", ".pytest_cache",
})
# Path components that mark text this repository's reviewers did not write.
MEMORY_UNTRUSTED_COMPONENTS = frozenset({
    "node_modules", "bower_components", "vendor", "third_party",
    "site-packages", "dist-packages", ".venv", "venv",
})
MEMORY_UNTRUSTED_PREFIXES = (".wavefoundry/work/", ".wavefoundry/cache/")
# Bounds on one ref (red-team probe: a 40k-character ``:a`` chain). A longer
# ref is not probed and is ``unresolved``, so padding cannot skip the floor.
MEMORY_REF_MAX_CHARS = 1024
MEMORY_RATIONALE_MAX_CHARS = 5000
MEMORY_REF_MAX_PREFIX_TOKENS = 32

_URI_SCHEME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*://")
_REF_LINES_RE = re.compile(r"\d+(?:-\d+)?(?:,\d+(?:-\d+)?)*")
_REF_NAME_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_.]*")
_REF_WAVE_ID_RE = re.compile(r"(?=[0-9a-z]*[0-9])[0-9a-z]{5,6}")
_REF_LIFECYCLE_ID_RE = re.compile(r"([0-9a-z]{5,6})-([a-z][a-z0-9]*) (\S+)(?:\s.*)?", re.S)
_REF_TOKEN_RE = re.compile(r"\S+")


class MemoryRefTree:
    """One walk of the repository: the files a bare-name ref may match.

    ``files`` holds POSIX repo-relative paths; ``by_name`` indexes them by
    final component so a suffix match reads only same-named files.
    """

    def __init__(self, files: Iterable[str]) -> None:
        # The record-root id sets are cached here on first use, so a batch
        # loads the records once; build a new tree after a write.
        self.ids: Optional[tuple[set[str], set[str], set[str]]] = None
        self.files = tuple(sorted(files))
        self.by_name: dict[str, list[str]] = {}
        for rel in self.files:
            self.by_name.setdefault(rel.rsplit("/", 1)[-1], []).append(rel)


def _walk_memory_ref_files(root: Path) -> list[str]:
    """Regular files under ``root``, pruned as ``memory_ref_tree`` documents."""
    root = Path(root)
    out: list[str] = []
    stack: list[tuple[Path, str]] = [(root, "")]
    while stack:
        directory, rel = stack.pop()
        try:
            entries = list(os.scandir(directory))
        except OSError:
            continue
        if rel and any(entry.name == ".git" for entry in entries):
            # A nested checkout (worktree, submodule or clone) is not this
            # repository's tree.
            continue
        for entry in entries:
            name = entry.name
            child_rel = f"{rel}/{name}" if rel else name
            try:
                if entry.is_symlink():
                    continue
                if entry.is_dir(follow_symlinks=False):
                    if name in MEMORY_REF_PRUNED_DIRS:
                        continue
                    if not rel and name == ".wavefoundry":
                        stack.append((Path(entry.path), child_rel))
                        continue
                    if rel == ".wavefoundry" and name != "framework":
                        continue
                    if _ref_entry_is_link(entry):
                        continue
                    stack.append((Path(entry.path), child_rel))
                elif entry.is_file(follow_symlinks=False):
                    if not rel and name == ".wavefoundry":
                        continue
                    if rel == ".wavefoundry":
                        continue
                    out.append(child_rel)
            except OSError:
                continue
    return out


def _ref_entry_is_link(entry: "os.DirEntry[str]") -> bool:
    """A Windows junction or other name-surrogate directory entry."""
    if os.name != "nt":
        return False
    import contained_files
    try:
        return contained_files._is_link_metadata(entry.stat(follow_symlinks=False))
    except OSError:
        return True


def memory_ref_tree(root: Path) -> MemoryRefTree:
    """Walk the repository once; pass the result to ``resolve_memory_refs``.

    The walk skips ``.git/``, ``.wavefoundry/`` except ``.wavefoundry/framework/``
    (at the root only), every directory named in ``MEMORY_REF_PRUNED_DIRS``,
    any non-root directory holding a ``.git`` entry (a worktree, submodule or
    nested clone), symlinks and Windows junctions. A batch caller reuses one
    tree for many records; exact-path resolution always reads the disk, so
    results are the same with and without a supplied tree.
    """
    return MemoryRefTree(_walk_memory_ref_files(root))


class _LazyMemoryRefTree(MemoryRefTree):
    """A ``MemoryRefTree`` that walks only when a bare-name ref first reads it.

    A batch shares one instance: an all-exact batch never walks, and a batch
    with bare names walks once. Results equal an eager ``memory_ref_tree``.
    """

    def __init__(self, root: Path) -> None:  # noqa: D107 - no eager walk
        self.ids = None
        self._root = Path(root)
        self._files: Optional[tuple[str, ...]] = None
        self._by_name: dict[str, list[str]] = {}

    def _walk(self) -> None:
        if self._files is None:
            self._files = tuple(sorted(_walk_memory_ref_files(self._root)))
            for rel in self._files:
                self._by_name.setdefault(rel.rsplit("/", 1)[-1], []).append(rel)

    @property
    def files(self) -> tuple[str, ...]:  # type: ignore[override]
        self._walk()
        return self._files or ()

    @property
    def by_name(self) -> dict[str, list[str]]:  # type: ignore[override]
        self._walk()
        return self._by_name


def lazy_memory_ref_tree(root: Path) -> MemoryRefTree:
    """A batch tree for ``resolve_memory_refs`` that walks on first need."""
    return _LazyMemoryRefTree(root)


def memory_ref_untrusted(ref: str) -> bool:
    """Whether evidence ``ref`` points at text this repository did not write."""
    text = str(ref or "").strip().strip("`").strip().replace("\\", "/")
    if _URI_SCHEME_RE.match(text):
        return True
    first = text.split(None, 1)[0] if text.split() else ""
    if any(first.startswith(prefix) for prefix in MEMORY_UNTRUSTED_PREFIXES):
        return True
    return any(part in MEMORY_UNTRUSTED_COMPONENTS for part in first.split("/"))


def _split_ref_suffix(text: str) -> tuple[str, Optional[list[tuple[int, int]]]]:
    """``(path, lines)`` with the whole trailing suffix removed.

    Parsed from the right without backtracking: a line, range or comma list
    after the last ``:`` gives ``lines``; otherwise a chain of ``:name`` and
    ``::name`` segments is removed and ``lines`` is None.
    """
    colon = text.rfind(":")
    if colon > 0:
        tail = text[colon + 1:]
        if _REF_LINES_RE.fullmatch(tail):
            spans: list[tuple[int, int]] = []
            for item in tail.split(","):
                start, _, end = item.partition("-")
                spans.append((int(start), int(end or start)))
            return text[:colon], spans
    end = len(text)
    while True:
        colon = text.rfind(":", 0, end)
        if colon <= 0 or not _REF_NAME_RE.fullmatch(text, colon + 1, end):
            break
        end = colon - 1 if text[colon - 1] == ":" and colon > 1 else colon
    return text[:end], None


class _RefContext:
    def __init__(self, root: Path, tree: Optional[MemoryRefTree]) -> None:
        self.root = Path(root)
        self._tree = tree
        self._listings: dict[str, Optional[set[str]]] = {}
        self._files: dict[str, Optional[Path]] = {}
        self._lines: dict[str, int] = {}
        self._ids: Optional[tuple[set[str], set[str], set[str]]] = None

    @property
    def tree(self) -> MemoryRefTree:
        if self._tree is None:
            self._tree = memory_ref_tree(self.root)
        return self._tree

    def _listing(self, rel_dir: str) -> Optional[set[str]]:
        if rel_dir not in self._listings:
            try:
                self._listings[rel_dir] = set(os.listdir(self.root / rel_dir if rel_dir else self.root))
            except OSError:
                self._listings[rel_dir] = None
        return self._listings[rel_dir]

    def exact_file(self, rel: str) -> Optional[Path]:
        """The judged path when ``rel`` is a contained regular file spelled
        case-exactly in every component; None otherwise."""
        if rel in self._files:
            return self._files[rel]
        found: Optional[Path] = None
        parts = rel.split("/")
        if rel and not rel.startswith("/") and ":" not in parts[0] and all(
            part not in ("", ".", "..") for part in parts
        ):
            spelled = True
            for index, part in enumerate(parts):
                listing = self._listing("/".join(parts[:index]))
                if listing is None or part not in listing:
                    spelled = False
                    break
            if spelled:
                import contained_files
                try:
                    found, _identity = contained_files.judge_contained_file(self.root, rel)
                except (OSError, ValueError):
                    found = None
        self._files[rel] = found
        return found

    def line_count(self, path: Path) -> int:
        key = str(path)
        if key not in self._lines:
            try:
                with open(path, encoding="utf-8", errors="replace", newline=None) as handle:
                    self._lines[key] = sum(1 for _ in handle)
            except OSError:
                self._lines[key] = -1
        return self._lines[key]

    def lines_ok(self, path: Path, lines: Optional[list[tuple[int, int]]]) -> bool:
        if lines is None:
            return True
        count = self.line_count(path)
        return count >= 0 and all(1 <= start <= end <= count for start, end in lines)

    def ids(self) -> tuple[set[str], set[str], set[str]]:
        """``(wave ids, change stems, memory ids)`` known to the record roots."""
        if self._ids is not None:
            return self._ids
        if self._tree is not None and self._tree.ids is not None:
            self._ids = self._tree.ids
            return self._ids
        waves: set[str] = set()
        changes: set[str] = set()
        memories: set[str] = set()
        try:
            roots = record_paths.load_record_roots(self.root)
            dirs = list(record_paths.discover_wave_dirs(self.root, roots))
            dirs += list(record_paths.discover_archive_dirs(self.root, roots))
            for wave_dir in dirs:
                waves.add(wave_dir.name.split(" ", 1)[0])
                changes.update(path.stem for path in wave_dir.glob("*.md"))
            if roots.plans.is_dir():
                changes.update(path.stem for path in roots.plans.rglob("*.md"))
        except Exception:
            pass
        try:
            memories.update(r["memory_id"] for r in load_memory_records(self.root))
            memories.update(r["memory_id"] for r in load_archive_register_entries(self.root))
        except Exception:
            pass
        self._ids = (waves, changes, memories)
        if self._tree is not None:
            self._tree.ids = self._ids
        return self._ids

    def suffix_match(self, candidate: str) -> list[str]:
        name = candidate.rsplit("/", 1)[-1]
        if not name:
            return []
        tail = "/" + candidate
        return [rel for rel in self.tree.by_name.get(name, ()) if rel.endswith(tail)]


def _resolve_path_ref(ctx: _RefContext, candidate: str,
                      lines: Optional[list[tuple[int, int]]]) -> tuple[str, Optional[str]]:
    exact = ctx.exact_file(candidate)
    if exact is not None:
        return ("resolved" if ctx.lines_ok(exact, lines) else "unresolved"), candidate
    matches = ctx.suffix_match(candidate)
    if len(matches) == 1:
        path = ctx.root / matches[0]
        if ctx.lines_ok(path, lines):
            return "suffix_only", matches[0]
        return "unresolved", None
    if len(matches) > 1:
        return "ambiguous", None
    return "unresolved", None


def _resolve_one_ref(ctx: _RefContext, ref: str, role: str) -> dict[str, Any]:
    text = str(ref or "").strip().strip("`").strip()
    entry: dict[str, Any] = {"ref": text, "role": role, "form": "other", "state": "unchecked"}
    if not text:
        return entry
    if _URI_SCHEME_RE.match(text):
        entry["form"] = "uri"
        return entry
    if text.startswith("symbol:"):
        entry["form"] = "symbol"
        return entry
    if text.startswith("community:"):
        entry["form"] = "community"
        return entry
    if len(text) > MEMORY_REF_MAX_CHARS:
        entry["state"] = "unresolved"
        return entry
    normalized = text.replace("\\", "/")
    # (c) Longest exact-file prefix, joined with the ref's own whitespace.
    ends = [match.end() for match in _REF_TOKEN_RE.finditer(normalized)]
    for end in reversed(ends[:MEMORY_REF_MAX_PREFIX_TOKENS]):
        candidate, lines = _split_ref_suffix(normalized[:end])
        exact = ctx.exact_file(candidate)
        if exact is not None:
            entry["form"] = "path"
            entry["state"] = "resolved" if ctx.lines_ok(exact, lines) else "unresolved"
            if entry["state"] == "resolved":
                entry["resolved_path"] = candidate
            return entry
    # (d) Evidence id forms.
    if role == "evidence":
        if _REF_WAVE_ID_RE.fullmatch(text):
            entry["form"] = "wave_id"
            entry["state"] = "resolved" if text in ctx.ids()[0] else "unresolved"
            return entry
        lifecycle = _REF_LIFECYCLE_ID_RE.fullmatch(text)
        if lifecycle and (lifecycle.group(2) in _vocab.CHANGE_KINDS or lifecycle.group(2) == "mem"):
            stem = f"{lifecycle.group(1)}-{lifecycle.group(2)} {lifecycle.group(3)}"
            if lifecycle.group(2) == "mem":
                entry["form"] = "memory_id"
                known = ctx.ids()[2]
            else:
                entry["form"] = "change_id"
                known = ctx.ids()[1]
            entry["state"] = "resolved" if stem in known else "unresolved"
            return entry
    # (e) First-token path form.
    first = normalized.split(None, 1)[0]
    candidate, lines = _split_ref_suffix(first)
    if role == "target" or "/" in candidate or candidate.endswith(MEMORY_REF_PATH_EXTENSIONS):
        entry["form"] = "path"
        state, resolved = _resolve_path_ref(ctx, candidate, lines)
        entry["state"] = state
        if resolved:
            entry["resolved_path"] = resolved
        return entry
    return entry


def resolve_memory_refs(
    root: Path,
    *,
    evidence: Iterable[str] = (),
    targets: Iterable[str] = (),
    tree: Optional[MemoryRefTree] = None,
) -> dict[str, Any]:
    """Resolve memory evidence and target refs against the working tree.

    Deterministic and model-free: reads only the working tree and the record
    roots, never Git, the index or the network. "At HEAD" means the working
    tree of the current checkout, so a target in an uncommitted new file
    resolves. ``tree`` is an optional ``memory_ref_tree(root)`` a batch caller
    reuses; without it the walk runs at most once, and only when a bare-name
    ref needs it.

    Each ref, backticks stripped, is classified by the first rule that
    applies: a URI scheme (``unchecked`` and untrusted); ``symbol:`` and
    ``community:``; the longest whitespace-joined prefix that is an exact file
    once its suffix (``:N``, ``:N-M``, ``:N,M`` or a ``:name``/``::name`` chain)
    is stripped, the rest being annotation; for evidence, a wave id
    (``[0-9a-z]{5,6}`` holding a digit), change id or memory id, whose slug is
    the second token and anything after it annotation; the first-token path
    form (a ``/`` or a listed extension, and every target); anything else is
    ``unchecked``. Only line, range and comma-list suffixes check line numbers.
    A ref over ``MEMORY_REF_MAX_CHARS`` is ``unresolved`` without probing. A
    supplied ``tree`` also caches the record-root id sets for its batch.

    Returns ``{"refs": [...], "blocking": [...], "untrusted": [...]}``. Each
    entry has ``ref``, ``role`` (``target`` or ``evidence``), ``form``,
    ``state`` (one of ``MEMORY_REF_STATES``) and, when found,
    ``resolved_path``. ``blocking`` is the admission rule: every ``unresolved``
    or ``ambiguous`` ref and every ``suffix_only`` target. ``untrusted`` lists
    evidence refs from a URI, a dependency tree or a scratch or cache path.
    """
    ctx = _RefContext(root, tree)
    target_list = [str(t) for t in targets or ()]
    evidence_list = [str(e) for e in evidence or ()]
    entries: list[dict[str, Any]] = []
    symbols: list[dict[str, Any]] = []
    for ref in target_list:
        entry = _resolve_one_ref(ctx, ref, "target")
        entries.append(entry)
        if entry["form"] == "symbol":
            symbols.append(entry)
    resolved_files = [
        ctx.root / entry["resolved_path"] for entry in entries
        if entry["role"] == "target" and entry["form"] == "path"
        and entry["state"] == "resolved" and entry.get("resolved_path")
    ]
    for entry in symbols:
        name = entry["ref"][len("symbol:"):].strip()
        if not resolved_files:
            continue
        pattern = re.compile(rf"\b{re.escape(name)}\b") if name else None
        hit = False
        for path in resolved_files:
            try:
                text = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            if pattern is not None and pattern.search(text):
                hit = True
                break
        entry["state"] = "resolved" if hit else "unresolved"
    for ref in evidence_list:
        entries.append(_resolve_one_ref(ctx, ref, "evidence"))
    blocking = [
        entry for entry in entries
        if entry["state"] in ("unresolved", "ambiguous")
        or (entry["role"] == "target" and entry["state"] == "suffix_only")
    ]
    untrusted = [
        entry["ref"] for entry in entries
        if entry["role"] == "evidence" and memory_ref_untrusted(entry["ref"])
    ]
    return {"refs": entries, "blocking": blocking, "untrusted": untrusted}


def memory_single_line(value: str) -> bool:
    """True when ``value`` holds no line break by ``str.splitlines`` (CR, LF,
    U+2028, U+2029, U+0085, vertical tab, form feed and the other separators)."""
    text = str(value or "")
    return len(text.splitlines()) <= 1 and "".join(text.splitlines()) == text


def forbidden_content_reasons(fields: Any) -> dict[str, list[str]]:
    """Per field name, the sorted content reason codes its text matched.

    ``fields`` maps a field name to a string or a list of strings (a sequence
    of ``(name, chunks)`` pairs is accepted too). Every line is checked with
    ``wave_lint_lib.constants.memory_line_reasons``, the checker the record
    lint uses, so reason codes agree everywhere. Clean fields are omitted, and
    the matched text is never returned.
    """
    import wave_lint_lib.constants as lint_constants

    items = fields.items() if isinstance(fields, dict) else fields
    out: dict[str, list[str]] = {}
    for name, chunks in items:
        if isinstance(chunks, str) or chunks is None:
            chunks = [chunks or ""]
        reasons: set[str] = set()
        for chunk in chunks:
            for line in str(chunk or "").splitlines():
                reasons |= lint_constants.memory_line_reasons(line)
        if reasons:
            out[str(name)] = sorted(reasons)
    return out
