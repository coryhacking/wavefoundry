#!/usr/bin/env python3
"""Durable, Git-independent historical-memory backfill coordination.

Mechanical extraction is deliberately separate from agent judgment.  This
module inventories locally present closed waves, checkpoints bounded extraction
in the existing ``memory-state.sqlite`` authority, and exposes short random
claim tokens.  It never creates review ledgers or promotes memory records.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import secrets
import sqlite3
import sys
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

# Change 1zyv1: bytecode goes only to the project cache (``bytecode_cache``),
# never beside the sources; writes stay off until configure() enables the cache.
if __name__ == "__main__" or sys.pycache_prefix is None:
    sys.dont_write_bytecode = True
import bytecode_cache  # noqa: E402

if __name__ == "__main__":
    bytecode_cache.configure()

import vocabulary_profile as _vocab  # record markers are vocabulary (wave 1z8mm)
from typing import Any, Iterable


MAX_WAVES_PER_CALL = 10
MAX_CANDIDATES_PER_CALL = 20
MAX_RESPONSE_BYTES = 64 * 1024
ACTION_REQUIRED_EXIT = 4
RUN_STATES = (
    "inventory_pending",
    "awaiting_validation",
    "indexed",
)
_CLOSED_STATES = {"closed", "complete", "completed"}
ENTRY_PATHS = frozenset({"manual", "setup", "upgrade"})
# Legacy runner compatibility lasts until its supported protocol is retired.
_LIFECYCLE_UNAVAILABLE = "lifecycle-inventory-unavailable"
_lifecycle_runs: dict[tuple[str, str], str] = globals().get("_lifecycle_runs", {})
_lifecycle_sync: dict[tuple[str, str], dict[str, Any]] = {}
_RETIRED_STATES = frozenset({"ready_for_index", "publishing_index"})
RETRY_REPORT = "Check the historical memory state and retry the inventory."


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _db_path(root: Path) -> Path:
    return root / ".wavefoundry" / "index" / "memory-state.sqlite"


def _connect(root: Path) -> sqlite3.Connection:
    path = _db_path(root)
    root_real = root.resolve(strict=True)
    framework_dir = root / ".wavefoundry"
    index_dir = framework_dir / "index"
    for directory in (framework_dir, index_dir):
        if directory.is_symlink():
            raise OSError(
                f"historical-memory state directory may not be a symlink: {directory}"
            )
        directory.mkdir(exist_ok=True)
        if not directory.resolve(strict=True).is_relative_to(root_real):
            raise OSError(
                f"historical-memory state directory escapes repository root: {directory}"
            )
    if path.is_symlink():
        raise OSError("memory-state.sqlite may not be a symlink")
    if path.exists() and not path.resolve(strict=True).is_relative_to(
        index_dir.resolve(strict=True)
    ):
        raise OSError("memory-state.sqlite escapes its canonical index directory")
    conn = sqlite3.connect(str(path), timeout=10.0, isolation_level=None)
    try:
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA busy_timeout=10000")
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS memory_backfill_runs (
              run_id TEXT PRIMARY KEY,
              entry_path TEXT NOT NULL,
              state TEXT NOT NULL,
              created_at TEXT NOT NULL,
              updated_at TEXT NOT NULL,
              last_failure TEXT NOT NULL DEFAULT '',
              publication_attempt_id TEXT NOT NULL DEFAULT '',
              publication_generation INTEGER NOT NULL DEFAULT 0,
              publication_inventory_digest TEXT NOT NULL DEFAULT ''
            );
            CREATE INDEX IF NOT EXISTS memory_backfill_runs_entry
              ON memory_backfill_runs(entry_path, updated_at);
            CREATE UNIQUE INDEX IF NOT EXISTS memory_backfill_one_active_run
              ON memory_backfill_runs(entry_path) WHERE state!='indexed';
            CREATE TABLE IF NOT EXISTS memory_backfill_waves (
              run_id TEXT NOT NULL,
              wave_id TEXT NOT NULL,
              source_fingerprint TEXT NOT NULL,
              state TEXT NOT NULL,
              claim_token TEXT NOT NULL DEFAULT '',
              candidate_count INTEGER NOT NULL DEFAULT 0,
              outcome TEXT NOT NULL DEFAULT '',
              last_failure TEXT NOT NULL DEFAULT '',
              updated_at TEXT NOT NULL,
              PRIMARY KEY (run_id, wave_id)
            );
            CREATE TABLE IF NOT EXISTS memory_backfill_sources (
              run_id TEXT NOT NULL,
              wave_id TEXT NOT NULL,
              source_event TEXT NOT NULL,
              memory_id TEXT NOT NULL DEFAULT '',
              PRIMARY KEY (run_id, source_event)
            );
            """
        )
        run_columns = {
            str(row[1]) for row in conn.execute("PRAGMA table_info(memory_backfill_runs)")
        }
        for name, declaration in (
            ("publication_attempt_id", "TEXT NOT NULL DEFAULT ''"),
            ("publication_generation", "INTEGER NOT NULL DEFAULT 0"),
            ("publication_inventory_digest", "TEXT NOT NULL DEFAULT ''"),
        ):
            if name not in run_columns:
                conn.execute(
                    f"ALTER TABLE memory_backfill_runs ADD COLUMN {name} {declaration}"
                )
    except Exception:
        conn.close()
        raise
    return conn


def _canonical_waves_dir(root: Path, *, archive: bool = False) -> Path | None:
    """Return the contained physical waves root, rejecting parent escapes.

    ``archive=True`` returns the read-only archive root instead (wave 1z8tt),
    or ``None`` when ``record_paths.ARCHIVE_ROOT`` is unset or absent."""

    import record_paths  # record roots (wave 1y0gz); lazy like the other sibling imports

    label = "archive" if archive else "waves"
    try:
        roots = record_paths.load_record_roots(root)
    except record_paths.RecordLayoutInvalid as exc:
        # The resolver already refused (for example the waves root is a symlink
        # escaping the repository); keep this site's OSError contract so the
        # inventory callers report historical_memory_inventory_failed.
        raise OSError(f"historical-memory {label} directory refused: {exc}") from exc
    waves_dir = roots.archive if archive else roots.waves
    if waves_dir is None:
        return None
    # ``os.lstat`` rather than ``exists()``/``is_symlink()``, which read any
    # ``OSError`` as absent from Python 3.14 (wave 1zrak): only not-found and
    # ``NotADirectoryError`` mean absent; every other ``OSError`` propagates
    # under this site's OSError contract.
    try:
        os.lstat(waves_dir)
    except (FileNotFoundError, NotADirectoryError):
        return None
    try:
        root_real = root.resolve(strict=True)
        waves_real = waves_dir.resolve(strict=True)
        if (
            not waves_dir.is_dir()
            or not waves_real.is_relative_to(root_real)
        ):
            raise OSError(
                f"historical-memory {label} directory escapes the repository root"
            )
        return waves_real
    except RuntimeError as exc:
        raise OSError(
            f"historical-memory {label} directory could not be resolved safely"
        ) from exc


def _contained_source_file(
    root: Path, wave_dir: Path, path: Path, base: Path | None = None
) -> bool:
    """Accept only ordinary files physically contained by this project wave.

    ``base`` is the resolved record root the wave came from (the live waves
    root or the archive root); ``None`` means the live waves root."""
    from path_containment import contained_resolved_path


    try:
        base_real = _canonical_waves_dir(root) if base is None else base
        if base_real is None:
            return False
        wave_real = wave_dir.resolve(strict=True)
        path_real = path.resolve(strict=True)
        return (
            not wave_dir.is_symlink()
            and not path.is_symlink()
            and contained_resolved_path(base_real, wave_real) is not None
            and contained_resolved_path(wave_real, path_real) is not None
            and path.is_file()
        )
    except (OSError, RuntimeError):
        return False


def _wave_status(
    root: Path, path: Path, *, profile: Any = None, base: Path | None = None
) -> tuple[str, str]:
    record = (profile or _vocab).RECORD_FILENAME
    wave_md = path / record
    if not _contained_source_file(root, path, wave_md, base):
        return "unsupported", f"{record} is not an ordinary contained wave source"
    try:
        text = wave_md.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        return "unreadable", str(exc)
    for line in text.splitlines():
        if line.lower().startswith("status:"):
            return line.split(":", 1)[1].strip().lower(), ""
    return "unsupported", f"{record} has no Status field"


def _inventory_rows(
    root: Path,
    candidates: Iterable[Path],
    *,
    profile: Any = None,
    base: Path | None = None,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for wave_dir in candidates:
        status, error = _wave_status(root, wave_dir, profile=profile, base=base)
        if status not in _CLOSED_STATES and status not in {"unreadable", "unsupported"}:
            continue
        row = {
            "wave_id": wave_dir.name,
            "path": wave_dir,
            "status": status,
            "error": error,
            "fingerprint": source_fingerprint(root, wave_dir, profile=profile, base=base),
        }
        if profile is not None:
            row["archived"] = True
        rows.append(row)
    return rows


def _inventory(
    root: Path,
) -> tuple[tuple[dict[str, Any], ...], tuple[dict[str, str], ...]]:
    """The inventory rows plus the archived waves a live wave shadows.

    Live waves come first. An archived closed wave (wave 1z8tt) is added only
    when no live wave has the same id token (``record_paths.wave_id_of``,
    exact equality): prefix matching resolves user queries and would hide a
    distinct archived wave. Rows stay keyed by folder name."""

    import record_paths  # lazy like the other sibling imports (wave 1y043)

    # Wave 1zrak (1zu4y): a waves or archive root, or a wave folder, that the
    # discovery walk cannot inspect refuses under this site's OSError contract
    # (callers report historical_memory_inventory_failed), path-free.
    try:
        return _inventory_walk(root, record_paths)
    except record_paths.RecordRootUnreadable as exc:
        raise OSError(f"historical-memory inventory refused: {exc}") from None


def _inventory_walk(
    root: Path, record_paths: Any
) -> tuple[tuple[dict[str, Any], ...], tuple[dict[str, str], ...]]:
    """The body of :func:`_inventory`, which converts a discovery refusal."""

    waves_dir = _canonical_waves_dir(root)
    archive_dir = _canonical_waves_dir(root, archive=True)
    rows: list[dict[str, Any]] = []
    if waves_dir is not None:
        # The shared discovery walk (flat or nested). The flat listing matches
        # the pre-change ``iterdir`` enumeration, so this site keeps its own
        # symlink exclusion as before.
        rows.extend(
            _inventory_rows(
                root,
                sorted(
                    (
                        path
                        for path in record_paths.walk_wave_candidates(root)
                        if not path.is_symlink()
                    ),
                    key=lambda path: path.name,
                ),
            )
        )
    archived, shadowed = _archive_partition(root, waves_dir, archive_dir)
    if archived:
        rows.extend(
            _inventory_rows(
                root,
                archived,
                profile=_vocab.archive_profile(),
                base=archive_dir,
            )
        )
    return tuple(rows), tuple(shadowed)


def _archive_partition(
    root: Path, waves_dir: Path | None, archive_dir: Path | None
) -> tuple[list[Path], list[dict[str, str]]]:
    """Split the archived wave folders into those to inventory and those a
    live wave with the same id token shadows. Reads no record content."""

    import record_paths

    if archive_dir is None:
        return [], []
    live_by_id: dict[str, Path] = {}
    if waves_dir is not None:
        for live in record_paths.discover_wave_dirs(root):
            live_by_id.setdefault(record_paths.wave_id_of(live), live)
    archived: list[Path] = []
    shadowed: list[dict[str, str]] = []
    for path in sorted(
        (p for p in record_paths.discover_archive_dirs(root) if not p.is_symlink()),
        key=lambda path: path.name,
    ):
        live = live_by_id.get(record_paths.wave_id_of(path))
        if live is not None:
            shadowed.append(
                {
                    "wave_id": path.name,
                    "archived_path": record_paths._repo_rel(root, path),
                    "live_path": record_paths._repo_rel(root, live),
                }
            )
            continue
        archived.append(path)
    return archived, shadowed


def inventory_closed_waves(root: Path, *, with_shadowed: bool = False) -> Any:
    """Return a deterministic local-only inventory; Git is never consulted.

    Includes archived closed waves not shadowed by a live wave (wave 1z8tt).
    ``with_shadowed=True`` returns ``(rows, shadowed)`` from the same single
    walk, so a caller that also reports shadowed waves partitions once."""

    rows, shadowed = _inventory(root)
    return (rows, shadowed) if with_shadowed else rows


def shadowed_archive_waves(root: Path) -> tuple[dict[str, str], ...]:
    """Archived waves skipped because a live wave has the same id token."""

    return tuple(
        _archive_partition(
            root, _canonical_waves_dir(root), _canonical_waves_dir(root, archive=True)
        )[1]
    )


def shadowed_archive_diagnostics(
    shadowed: Iterable[dict[str, str]],
) -> list[dict[str, Any]]:
    """One advisory ``archived_wave_shadowed`` diagnostic per shadowed wave."""

    return [
        {
            "code": "archived_wave_shadowed",
            "message": (
                f"Archived wave {item['archived_path']} was skipped: live wave "
                f"{item['live_path']} has the same id, and the live copy is used."
            ),
            "advisory": True,
        }
        for item in shadowed
    ]


def source_fingerprint(
    root: Path, wave_dir: Path, *, profile: Any = None, base: Path | None = None
) -> str:
    """Hash only stable local backfill sources, in deterministic path order."""

    record = (profile or _vocab).RECORD_FILENAME
    digest = hashlib.sha256()
    paths = [wave_dir / record, wave_dir / "events.jsonl"]
    paths.extend(
        path
        for path in sorted(wave_dir.glob("*.md"))
        if path.name != record
    )
    for path in paths:
        digest.update(path.name.encode("utf-8", errors="surrogateescape"))
        digest.update(b"\0")
        if not _contained_source_file(root, wave_dir, path, base):
            digest.update(b"<unsafe-or-missing-source>")
            digest.update(b"\0")
            continue
        try:
            digest.update(path.read_bytes())
        except OSError as exc:
            digest.update(f"<unreadable:{type(exc).__name__}>".encode("ascii"))
        digest.update(b"\0")
    return digest.hexdigest()



def _source_rows(conn) -> list[sqlite3.Row]:
    rows = conn.execute(
        "SELECT s.wave_id,s.source_event,s.memory_id FROM memory_backfill_sources s "
        "JOIN memory_backfill_runs r ON r.run_id=s.run_id "
        "ORDER BY r.created_at DESC,r.run_id DESC,s.source_event"
    ).fetchall()
    newest = {}
    for row in rows:
        newest.setdefault(str(row["source_event"]), row)
    return sorted(newest.values(), key=lambda row: (row["wave_id"], row["source_event"]))


def _wave_rows(conn, run_id: str | None = None) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT w.*,r.created_at FROM memory_backfill_waves w "
        "JOIN memory_backfill_runs r ON r.run_id=w.run_id "
        "ORDER BY w.updated_at DESC,r.created_at DESC,r.run_id DESC"
    ).fetchall()
    covered = {(str(row["wave_id"]), str(row["source_fingerprint"]))
               for row in rows if row["state"] in {"complete", "no_source"}}
    newest = {}
    for row in rows:
        if run_id is None or row["run_id"] == run_id:
            newest.setdefault(str(row["wave_id"]), dict(row))
    for row in newest.values():
        if (row["wave_id"], row["source_fingerprint"]) in covered:
            row["state"] = "complete"
    return list(newest.values())


def _lifecycle_entry(root: Path, run_id: str) -> str | None:
    key = (str(root.resolve()), run_id)
    if run_id == _LIFECYCLE_UNAVAILABLE:
        return _lifecycle_runs.get(key, "upgrade")
    if key in _lifecycle_runs:
        return _lifecycle_runs[key]
    conn = _connect(root)
    try:
        row = conn.execute("SELECT entry_path FROM memory_backfill_runs WHERE run_id=?", (run_id,)).fetchone()
        entry = str(row[0]) if row else None
        if entry in {"setup", "upgrade"}:
            _lifecycle_runs[key] = entry
            return entry
        return None
    finally:
        conn.close()


def _advisory_failure(root: Path, run_id: str, exc: Exception) -> dict[str, Any]:
    reason = type(exc).__name__
    print("Historical memory report unavailable: " + reason, file=sys.stderr)
    return {"run_id": run_id, "entry_path": _lifecycle_runs.get((str(root.resolve()), run_id), "upgrade"),
            "state": "indexed", "eligible_waves": 0, "remaining_waves": 0,
            "waves_complete": 0, "waves_no_source": 0, "waves_unsupported": 0,
            "failures": 0, "candidates_drafted": 0, "candidates_pending": 0,
            "promoted": 0, "retained": 0, "rejected": 0, "rewritten": 0,
            "last_failure": reason, "report_status": "unavailable"}


def begin_lifecycle_inventory(root: Path) -> None:
    """Start one invocation; the old incoming-hook/main pair share its result."""
    root_key = str(root.resolve())
    for key in list(_lifecycle_sync):
        if key[0] == root_key:
            _lifecycle_sync.pop(key)


def project_historical_memory_report(value: object) -> dict[str, Any]:
    """Publish only the fixed advisory shape, never arbitrary checkpoint data."""
    unavailable = {"status": "unavailable", "reason": "invalid_report", "next_step": RETRY_REPORT}
    if not isinstance(value, dict):
        return unavailable
    if "status" in value:
        reason = value.get("reason")
        if (value["status"] == "unavailable" and isinstance(reason, str)
                and reason.isidentifier() and len(reason) <= 80):
            unavailable["reason"] = reason
        return unavailable

    waves = value.get("closed_waves_without_memory")
    pending = value.get("candidates_awaiting_validation")
    missing = value.get("missing_records", 0)
    if any(type(n) is not int or n < 0 for n in (waves, pending, missing)) or missing > pending:
        return unavailable

    # Older checkpoints have only aggregate counts. Inspect before suggesting validation.
    report = {"closed_waves_without_memory": waves, "candidates_awaiting_validation": pending}
    if missing:
        report["missing_records"] = missing
    reasons = []
    if pending > missing:
        reasons.append("inspect outstanding sources before validation")
    if waves:
        reasons.append("check closed waves for possible backfill")
    steps = ["Run Review memories to " + " and ".join(reasons) + "."] if reasons else []
    if missing:
        steps.append("Investigate missing records in the backfill worklist.")
    report["next_step"] = " ".join(steps) or "No historical memory work pending."
    return report


def ensure_run(root: Path, entry_path: str = "manual") -> str:
    """Keep lifecycle callers advisory; manual backfill owns real work."""
    entry = str(entry_path or "manual").strip() or "manual"
    if entry not in {"setup", "upgrade"}:
        return _ensure_run(root, entry)
    try:
        run_id = _ensure_run(root, entry)
    except Exception as exc:
        run_id = _LIFECYCLE_UNAVAILABLE
        _lifecycle_runs[(str(root.resolve()), run_id)] = entry
        _lifecycle_sync[(str(root.resolve()), run_id)] = _advisory_failure(root, run_id, exc)
    _lifecycle_runs[(str(root.resolve()), run_id)] = entry
    return run_id


def sync_inventory(root: Path, run_id: str, *, inventory=None, shadowed=None) -> dict[str, Any]:
    """Sync once for a lifecycle invocation; manual calls remain retry boundaries."""
    key = (str(root.resolve()), run_id)
    lifecycle = _lifecycle_entry(root, run_id)
    if lifecycle and key in _lifecycle_sync:
        return dict(_lifecycle_sync[key])
    try:
        result = _sync_inventory(root, run_id, inventory=inventory, shadowed=shadowed)
    except Exception as exc:
        if not lifecycle:
            raise
        result = _advisory_failure(root, run_id, exc)
    if lifecycle:
        _lifecycle_sync[key] = dict(result)
    return result


def run_summary(root: Path, run_id: str) -> dict[str, Any]:
    lifecycle = _lifecycle_entry(root, run_id)
    key = (str(root.resolve()), run_id)
    if lifecycle and _lifecycle_sync.get(key, {}).get("report_status") == "unavailable":
        return dict(_lifecycle_sync[key])
    try:
        return _run_summary(root, run_id)
    except Exception as exc:
        if not lifecycle:
            raise
        return _advisory_failure(root, run_id, exc)


def validation_worklist(root: Path, run_id: str, *, limit: int = MAX_CANDIDATES_PER_CALL) -> dict[str, Any]:
    lifecycle = _lifecycle_entry(root, run_id)
    try:
        return _validation_worklist(root, run_id, limit=limit)
    except Exception as exc:
        if not lifecycle:
            raise
        return {**_advisory_failure(root, run_id, exc), "validation_worklist": [],
                "validation_worklist_count": 0, "validation_worklist_remaining": 0}


def historical_memory_report(root: Path, *, entry_path: str | None = None) -> dict[str, Any]:
    """Read advisory rows; only an explicit lifecycle entry performs inventory."""
    try:
        if entry_path is not None:
            run_id = ensure_run(root, entry_path)
            summary = sync_inventory(root, run_id)
        else:
            entries = [(key, value) for key, value in _lifecycle_sync.items() if key[0] == str(root.resolve())]
            if entries:
                summary = entries[-1][1]
            else:
                conn = _connect(root)
                try:
                    summary = _cross_run_summary(root, conn)
                finally:
                    conn.close()
        if summary.get("report_status") == "unavailable":
            return project_historical_memory_report({"status": "unavailable", "reason": summary["last_failure"]})
        return project_historical_memory_report({
            "closed_waves_without_memory": summary["remaining_waves"] + summary.get("failures", 0),
            "candidates_awaiting_validation": summary["candidates_pending"],
            "missing_records": summary.get("missing_records", 0),
        })
    except Exception as exc:
        return project_historical_memory_report({"status": "unavailable", "reason": type(exc).__name__})


def _cross_run_summary(root: Path, conn) -> dict[str, Any]:
    waves = _wave_rows(conn)
    grouped = {}
    for row in waves:
        grouped[row["state"]] = grouped.get(row["state"], 0) + 1
    return {"eligible_waves": len(waves),
            "remaining_waves": sum(grouped.get(state, 0) for state in ("pending", "claimed")),
            "waves_complete": grouped.get("complete", 0), "waves_no_source": grouped.get("no_source", 0),
            "waves_unsupported": grouped.get("unsupported", 0), "failures": grouped.get("failed", 0),
            **_memory_outcomes(root, "")}


def _ensure_run(root: Path, entry_path: str = "manual") -> str:
    """Return the durable run for ``entry_path`` or create its first one."""

    entry = str(entry_path or "manual").strip() or "manual"
    if entry not in ENTRY_PATHS:
        raise ValueError(
            "entry_path must be one of " + ", ".join(sorted(ENTRY_PATHS))
        )
    conn = _connect(root)
    try:
        # Lifecycle entry points may race before any run exists.  Serialize the
        # active-run lookup and insert in SQLite itself; callers cannot rely on
        # the public MCP lock because setup/upgrade invoke this primitive
        # directly and may run in separate processes.
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            "SELECT run_id FROM memory_backfill_runs "
            "WHERE entry_path=? ORDER BY created_at DESC LIMIT 1",
            (entry,),
        ).fetchone()
        if row:
            conn.execute("COMMIT")
            return str(row["run_id"])
        run_id = secrets.token_hex(16)
        now = _now()
        conn.execute(
            "INSERT INTO memory_backfill_runs"
            "(run_id,entry_path,state,created_at,updated_at) VALUES(?,?,?,?,?)",
            (run_id, entry, "inventory_pending", now, now),
        )
        conn.execute("COMMIT")
        return run_id
    except Exception:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        raise
    finally:
        conn.close()


def latest_run_id(root: Path, entry_path: str) -> str | None:
    """Return the newest run for an entry path, including terminal runs."""

    entry = str(entry_path or "").strip()
    if entry not in ENTRY_PATHS:
        raise ValueError(
            "entry_path must be one of " + ", ".join(sorted(ENTRY_PATHS))
        )
    conn = _connect(root)
    try:
        row = conn.execute(
            "SELECT run_id FROM memory_backfill_runs WHERE entry_path=? "
            "ORDER BY created_at DESC LIMIT 1",
            (entry,),
        ).fetchone()
        return str(row["run_id"]) if row is not None else None
    finally:
        conn.close()




def _reconcile_migrated_memory_source_ids(
    root: Path, conn: sqlite3.Connection
) -> int:
    """Repair uniquely resolvable legacy source ids inside the caller's txn.

    This is deliberately part of ordinary inventory synchronization rather
    than only the version-gated filename migration.  Successor builds within
    the same release therefore converge after an interrupted rename too.
    Missing records stay untouched and visible to the validation worklist;
    ambiguous or internally inconsistent records raise and roll the caller's
    transaction back.
    """

    import memory_records

    repaired = 0
    rows = conn.execute(
        "SELECT DISTINCT memory_id FROM memory_backfill_sources "
        "WHERE memory_id LIKE 'mem-%'"
    ).fetchall()
    for row in rows:
        stale_id = str(row["memory_id"] or "")
        replacement = memory_records.resolve_migrated_memory_id(root, stale_id)
        if replacement is None:
            continue
        repaired += int(
            conn.execute(
                "UPDATE memory_backfill_sources SET memory_id=? WHERE memory_id=?",
                (replacement, stale_id),
            ).rowcount
        )
    return repaired


def _sync_inventory(
    root: Path,
    run_id: str,
    *,
    inventory: Iterable[dict[str, Any]] | None = None,
    shadowed: Iterable[dict[str, str]] | None = None,
) -> dict[str, int]:
    if inventory is None:
        inventory_rows, shadowed_rows = _inventory(root)
    else:
        inventory_rows = tuple(inventory)
        shadowed_rows = tuple(
            shadowed_archive_waves(root) if shadowed is None else shadowed
        )
    conn = _connect(root)
    now = _now()
    references_repaired = 0
    try:
        conn.execute("BEGIN IMMEDIATE")
        run = conn.execute(
            "SELECT state FROM memory_backfill_runs WHERE run_id=?", (run_id,)
        ).fetchone()
        if run is None:
            raise ValueError(f"unknown memory backfill run {run_id}")
        references_repaired = _reconcile_migrated_memory_source_ids(root, conn)
        inventory_changed = False
        for item in inventory_rows:
            wave_id = str(item["wave_id"])
            fingerprint = str(item["fingerprint"])
            prior = conn.execute(
                "SELECT source_fingerprint,state FROM memory_backfill_waves "
                "WHERE run_id=? AND wave_id=?",
                (run_id, wave_id),
            ).fetchone()
            if prior is None:
                inventory_changed = True
                state = (
                    "failed"
                    if item["status"] == "unreadable"
                    else ("unsupported" if item["status"] == "unsupported" else "pending")
                )
                conn.execute(
                    "INSERT INTO memory_backfill_waves"
                    "(run_id,wave_id,source_fingerprint,state,outcome,last_failure,updated_at) "
                    "VALUES(?,?,?,?,?,?,?)",
                    (
                        run_id,
                        wave_id,
                        fingerprint,
                        state,
                        state if state in {"failed", "unsupported"} else "",
                        str(item["error"]),
                        now,
                    ),
                )
            elif str(prior["source_fingerprint"]) != fingerprint:
                inventory_changed = True
                conn.execute(
                    "UPDATE memory_backfill_waves SET source_fingerprint=?,state='pending',"
                    "claim_token='',outcome='',last_failure='',updated_at=? "
                    "WHERE run_id=? AND wave_id=?",
                    (fingerprint, now, run_id, wave_id),
                )
            elif str(prior["state"]) == "failed":
                # A new bounded call is the retry boundary. Preserve the last
                # failure for diagnosis while requeueing the wave; no elapsed
                # lease or PID authorizes recovery.
                conn.execute(
                    "UPDATE memory_backfill_waves SET state='pending',claim_token='',"
                    "updated_at=? WHERE run_id=? AND wave_id=?",
                    (now, run_id, wave_id),
                )
        if inventory_changed and str(run["state"]) == "indexed":
            conn.execute(
                "UPDATE memory_backfill_runs SET state='awaiting_validation',"
                "updated_at=? WHERE run_id=?",
                (now, run_id),
            )
        conn.execute(
            "UPDATE memory_backfill_runs SET state='awaiting_validation',updated_at=? "
            "WHERE run_id=? AND state='inventory_pending'",
            (now, run_id),
        )
        conn.execute("COMMIT")
    except Exception:
        conn.execute("ROLLBACK")
        raise
    finally:
        conn.close()
    summary = run_summary(root, run_id)
    summary["memory_id_references_repaired"] = references_repaired
    summary["archived_waves_shadowed"] = len(shadowed_rows)
    return summary


def claim_next(root: Path, run_id: str) -> dict[str, str] | None:
    """Claim the next deterministic wave. Caller already owns the OS lock."""

    conn = _connect(root)
    try:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            "SELECT wave_id,source_fingerprint FROM memory_backfill_waves "
            "WHERE run_id=? AND state IN ('pending','claimed') "
            "AND NOT EXISTS (SELECT 1 FROM memory_backfill_waves covered "
            "WHERE covered.wave_id=memory_backfill_waves.wave_id "
            "AND covered.source_fingerprint=memory_backfill_waves.source_fingerprint "
            "AND covered.state IN ('complete','no_source')) "
            "ORDER BY wave_id LIMIT 1",
            (run_id,),
        ).fetchone()
        if row is None:
            conn.execute("COMMIT")
            return None
        token = secrets.token_hex(16)
        conn.execute(
            "UPDATE memory_backfill_waves SET state='claimed',claim_token=?,updated_at=? "
            "WHERE run_id=? AND wave_id=?",
            (token, _now(), run_id, row["wave_id"]),
        )
        conn.execute("COMMIT")
        return {
            "wave_id": str(row["wave_id"]),
            "source_fingerprint": str(row["source_fingerprint"]),
            "claim_token": token,
        }
    except Exception:
        conn.execute("ROLLBACK")
        raise
    finally:
        conn.close()


def complete_claim(
    root: Path,
    run_id: str,
    wave_id: str,
    claim_token: str,
    *,
    outcome: str,
    candidate_count: int,
    source_records: Iterable[dict[str, Any]] = (),
    exhausted: bool,
) -> None:
    """Complete only the random token currently owning the short claim."""

    conn = _connect(root)
    try:
        conn.execute("BEGIN IMMEDIATE")
        terminal_state = (
            outcome
            if exhausted and outcome in {"no_source", "unsupported"}
            else ("complete" if exhausted else "pending")
        )
        updated = conn.execute(
            "UPDATE memory_backfill_waves SET state=?,claim_token='',"
            "outcome=?,last_failure='',updated_at=? "
            "WHERE run_id=? AND wave_id=? AND claim_token=?",
            (
                terminal_state,
                outcome,
                _now(),
                run_id,
                wave_id,
                claim_token,
            ),
        ).rowcount
        if updated != 1:
            raise RuntimeError("backfill claim token no longer owns this wave")
        for source in source_records:
            source_event = str(source.get("source_event") or "")
            if not source_event:
                continue
            conn.execute(
                "INSERT INTO memory_backfill_sources(run_id,wave_id,source_event,memory_id) "
                "VALUES(?,?,?,?) ON CONFLICT(run_id,source_event) DO UPDATE SET "
                "memory_id=CASE WHEN memory_id='' THEN excluded.memory_id ELSE memory_id END",
                (run_id, wave_id, source_event, str(source.get("memory_id") or "")),
            )
        exact_count = int(
            conn.execute(
                "SELECT COUNT(*) FROM memory_backfill_sources "
                "WHERE run_id=? AND wave_id=?",
                (run_id, wave_id),
            ).fetchone()[0]
        )
        conn.execute(
            "UPDATE memory_backfill_waves SET candidate_count=? "
            "WHERE run_id=? AND wave_id=?",
            (exact_count, run_id, wave_id),
        )
        conn.execute("COMMIT")
    except Exception:
        conn.execute("ROLLBACK")
        raise
    finally:
        conn.close()


def fail_claim(
    root: Path, run_id: str, wave_id: str, claim_token: str, message: str
) -> None:
    conn = _connect(root)
    try:
        conn.execute(
            "UPDATE memory_backfill_waves SET state='failed',claim_token='',"
            "outcome='failed',last_failure=?,updated_at=? "
            "WHERE run_id=? AND wave_id=? AND claim_token=?",
            (str(message), _now(), run_id, wave_id, claim_token),
        )
        conn.execute(
            "UPDATE memory_backfill_runs SET last_failure=?,updated_at=? WHERE run_id=?",
            (str(message), _now(), run_id),
        )
    finally:
        conn.close()


_VERDICTS = {"promote": "promoted", "retain": "retained", "reject": "rejected", "rewrite": "rewritten"}


def _reported_sources(root: Path) -> Iterable[tuple[sqlite3.Row, str]]:
    """Classify each newest source across runs, leaving draft history intact."""
    import memory_records

    purged = memory_records.load_purged_source_event_digests(root)
    records = {
        (record["memory_id"], record.get("source_event") or ""): record
        for record in memory_records.load_memory_records(root)
        if record.get("memory_id")
    }
    conn = _connect(root)
    try:
        sources = _source_rows(conn)
    finally:
        conn.close()
    for row in sources:
        mid, event = row["memory_id"], row["source_event"]
        # IDs can be reused. Only eventless legacy records allow an ID-only match.
        record = records.get((mid, event)) or records.get((mid, ""))
        if record is not None:
            # A purge can stop between recording its disposition and deleting the body.
            yield row, _VERDICTS.get(record.get("validation"), "pending")
        elif memory_records.source_event_digest(event) not in purged:
            yield row, "missing"


def _memory_outcomes(root: Path, run_id: str) -> dict[str, int]:
    """Count outstanding sources and current verdicts across runs."""
    result = {
        "candidates_pending": 0,
        "promoted": 0,
        "retained": 0,
        "rejected": 0,
        "rewritten": 0,
    }
    for _, state in _reported_sources(root):
        if state in {"pending", "missing"}:
            result["candidates_pending"] += 1
            if state == "missing":
                result["missing_records"] = result.get("missing_records", 0) + 1
        else:
            result[state] += 1
    return result


def _validation_worklist(
    root: Path,
    run_id: str,
    *,
    limit: int = MAX_CANDIDATES_PER_CALL,
) -> dict[str, Any]:
    """Filter resolved events before calculating the next cross-run page."""
    pending = [
        {
            "wave_id": str(row["wave_id"]),
            "source_event": str(row["source_event"]),
            "memory_id": str(row["memory_id"] or ""),
            "state": state,
        }
        for row, state in _reported_sources(root)
        if state in {"pending", "missing"}
    ]
    page_limit = max(1, min(int(limit), MAX_CANDIDATES_PER_CALL))
    page = pending[:page_limit]
    return {
        "validation_worklist": page,
        "validation_worklist_count": len(pending),
        "validation_worklist_remaining": max(0, len(pending) - len(page)),
    }


def _run_summary(root: Path, run_id: str) -> dict[str, Any]:
    conn = _connect(root)
    try:
        run = conn.execute("SELECT * FROM memory_backfill_runs WHERE run_id=?", (run_id,)).fetchone()
        if run is None:
            raise ValueError("unknown memory backfill run")
        lifecycle = str(run["entry_path"]) in {"setup", "upgrade"}
        rows = _wave_rows(conn, None if lifecycle else run_id)
        grouped = {}
        for row in rows:
            grouped[row["state"]] = grouped.get(row["state"], 0) + 1
        outcomes = _memory_outcomes(root, run_id)
        remaining = grouped.get("pending", 0) + grouped.get("claimed", 0)
        failures = grouped.get("failed", 0)
        state = str(run["state"])
        if lifecycle or state in _RETIRED_STATES:
            state = "indexed"
        elif remaining + outcomes["candidates_pending"] + failures == 0:
            state = "indexed"
            if str(run["state"]) != "indexed":
                conn.execute("UPDATE memory_backfill_runs SET state='indexed',updated_at=? WHERE run_id=?", (_now(), run_id))
        else:
            # Loss can surface after completion without a changed wave fingerprint.
            state = "awaiting_validation"
        return {"run_id": run_id, "entry_path": str(run["entry_path"]), "state": state,
                "eligible_waves": len(rows), "remaining_waves": remaining,
                "waves_complete": grouped.get("complete", 0), "waves_no_source": grouped.get("no_source", 0),
                "waves_unsupported": grouped.get("unsupported", 0), "failures": failures,
                "candidates_drafted": 0 if lifecycle else len(_source_rows(conn)),
                **outcomes, "last_failure": str(run["last_failure"])}
    finally:
        conn.close()


@contextmanager
def index_publication_scope(run_id: str):
    """Deprecated old-runner compatibility; does not authorize publication."""
    yield




def run_state(root: Path, run_id: str) -> str | None:
    """Compatibility state read, with retired labels interpreted as terminal."""
    return run_summary(root, run_id)["state"]






def reconcile_index_publication(root: Path, run_id: str) -> dict[str, Any]:
    """Deprecated old-runner compatibility; return advisory state only."""
    return run_summary(root, run_id)


def complete_index_publication(*args, **kwargs):
    """Deprecated old-runner compatibility; no publication authority."""
    return None


def mark_indexed(*args, **kwargs):
    """Deprecated old-runner compatibility; no publication authority."""
    return None




def main(argv: list[str] | None = None) -> int:
    import repo_root

    parser = argparse.ArgumentParser(description="Historical Wavefoundry memory backfill")
    parser.add_argument("--root", default=None, help="Repository root (default: discovered from the script's install location, not cwd)")
    parser.add_argument("--entry-path", default="manual")
    parser.add_argument("--status", action="store_true")
    args = parser.parse_args(argv)
    root = repo_root.discover_root(args.root)
    run_id = ensure_run(root, args.entry_path)
    summary = sync_inventory(root, run_id)
    print(json.dumps(summary, indent=2, sort_keys=True))
    return ACTION_REQUIRED_EXIT if summary["state"] == "awaiting_validation" else 0


if __name__ == "__main__":
    raise SystemExit(main())
