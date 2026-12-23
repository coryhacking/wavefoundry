#!/usr/bin/env python3
"""Upgrade lock-file utilities shared by upgrade_wavefoundry, dashboard_server, and server.

The upgrade lock file lives at .wavefoundry/upgrade-in-progress.json and prevents the
dashboard from triggering index rebuilds while the framework tree is in a
partially-replaced state.  A lock file (rather than an in-memory flag) survives
dashboard restarts and is inspectable by humans and scripts.
"""
from __future__ import annotations

import datetime
import hashlib
import json
import os
import re
import stat
from collections.abc import Mapping
import tempfile
from pathlib import Path
from typing import Any

UPGRADE_LOCK_FILENAME = "upgrade-in-progress.json"


def _durable_json_replace(path: Path, data: dict[str, Any]) -> None:
    """Atomically replace *path* and fsync both file and containing directory."""

    path.parent.mkdir(parents=True, exist_ok=True)
    fd, raw_tmp = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent))
    tmp = Path(raw_tmp)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(data, handle, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
        try:
            dir_fd = os.open(path.parent, os.O_RDONLY)
        except OSError:
            dir_fd = -1
        if dir_fd >= 0:
            try:
                os.fsync(dir_fd)
            finally:
                os.close(dir_fd)
    finally:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass


def upgrade_lock_path(root: Path) -> Path:
    """Return the canonical path for the upgrade lock file."""
    return root / ".wavefoundry" / UPGRADE_LOCK_FILENAME


UPGRADE_LOCK_REL = f".wavefoundry/{UPGRADE_LOCK_FILENAME}"


def upgrade_lock_unreadable_cause(root: Path) -> str | None:
    """The cause, as errno text, when the lock exists but cannot be inspected.

    ``None`` when the lock is absent (not-found or ``NotADirectoryError``) or
    readable. Lets a caller tell an uninspectable lock, which
    :func:`read_upgrade_lock` returns as ``{}``, from a corrupt one, and refuse
    with :func:`upgrade_lock_unreadable_message` instead of assuming an
    upgrade it cannot see (wave 1zrak).
    """
    p = upgrade_lock_path(root)
    try:
        if not stat.S_ISREG(os.stat(p).st_mode):
            return "not a regular file"
        with open(p, "rb"):
            pass
    except (FileNotFoundError, NotADirectoryError):
        return None
    except OSError as exc:
        return _lock_error_cause(exc)
    return None


def upgrade_lock_unreadable_message(cause: str) -> str:
    """Path-free refusal for an upgrade lock that cannot be inspected."""
    return (
        f"{UPGRADE_LOCK_REL} cannot be inspected ({cause}). Restore access to "
        f"{UPGRADE_LOCK_REL}, or remove it if no upgrade is running, then re-run "
        "the command."
    )


def _inspect_upgrade_lock(root: Path) -> tuple[str, dict[str, Any], str | None]:
    path = upgrade_lock_path(root)
    try:
        info = os.stat(path)
    except (FileNotFoundError, NotADirectoryError):
        try:
            path.lstat()
        except (FileNotFoundError, NotADirectoryError):
            return "absent", {}, None
        except OSError as exc:
            return "unreadable", {}, _lock_error_cause(exc)
        return "unreadable", {}, "missing lock target"
    except OSError as exc:
        return "unreadable", {}, _lock_error_cause(exc)
    if not stat.S_ISREG(info.st_mode):
        return "unreadable", {}, "not a regular file"
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        return "unreadable", {}, _lock_error_cause(exc)
    except (ValueError, RecursionError):
        return "malformed", {}, None
    if not isinstance(value, dict) or not value:
        return "malformed", {}, None
    return "retained", value, None


def _lock_error_cause(exc: OSError) -> str:
    return os.strerror(exc.errno) if exc.errno and exc.errno > 0 else type(exc).__name__


def read_upgrade_lock(root: Path) -> dict[str, Any] | None:
    """Read the lock, returning None for absence and {} for indeterminate contents."""
    state, value, _cause = _inspect_upgrade_lock(root)
    return None if state == "absent" else value


RETIRED_MODEL_CLEANUP_KEYS = (
    "retired_model_cleanup_status",
    "retired_model_cleanup_removed",
    "retired_model_cleanup_absent",
    "retired_model_cleanup_unowned",
    "retired_model_cleanup_failed",
)


_RETIRED_MODEL_CLEANUP_ITEM_RE = re.compile(
    r"^(?:fastembed|clean-onnx|static-onnx|coreml):"
    r"(?:default|custom):[A-Za-z0-9][A-Za-z0-9_.-]{0,159}$"
)


def _project_retired_model_cleanup_fields(value: object) -> dict[str, Any]:
    """Keep path-free cleanup results and any dry-run plan."""
    projected: dict[str, Any] = {
        "retired_model_cleanup_status": "not_applicable",
        "retired_model_cleanup_removed": [],
        "retired_model_cleanup_absent": [],
        "retired_model_cleanup_unowned": [],
        "retired_model_cleanup_failed": [],
    }
    if not isinstance(value, Mapping):
        return projected
    status = value.get("retired_model_cleanup_status")
    if status in ("not_applicable", "dry_run", "complete", "failed"):
        projected["retired_model_cleanup_status"] = status
    if status == "dry_run" and "retired_model_cleanup_planned" in value:
        planned = value["retired_model_cleanup_planned"]
        projected["retired_model_cleanup_planned"] = sorted({
            item for item in planned
            if isinstance(item, str) and _RETIRED_MODEL_CLEANUP_ITEM_RE.fullmatch(item)
        }) if isinstance(planned, list) else []
    for key in RETIRED_MODEL_CLEANUP_KEYS[1:]:
        items = value.get(key)
        if not isinstance(items, list):
            continue
        accepted: set[str] = set()
        for item in items:
            if not isinstance(item, str):
                continue
            base, separator, suffix = item.partition("|")
            expected_failure = key == "retired_model_cleanup_failed"
            if expected_failure != (separator == "|" and suffix == "remove_failed"):
                continue
            if _RETIRED_MODEL_CLEANUP_ITEM_RE.fullmatch(base):
                accepted.add(item)
        projected[key] = sorted(accepted)
    return projected


def upgrade_status(root: Path) -> dict[str, Any]:
    """Project a checkpoint without mutation, including verified render recovery."""
    state, lock, cause = _inspect_upgrade_lock(root)
    if state == "retained" and not (isinstance(lock.get("to_version"), str)
                                    and lock["to_version"] and lock.get("started_at")):
        state = "malformed"
    data = {
        "lock_state": state,
        "in_progress": state != "absent",
        "started_at": lock.get("started_at"),
        "from_version": lock.get("from_version"),
        "to_version": lock.get("to_version"),
        "pid": lock.get("pid"),
        **_project_retired_model_cleanup_fields(lock),
    }
    if state != "absent":
        action = lock.get("action_required")
        data.update(current_phase=lock.get("current_phase"),
                    failed_phase=None if isinstance(action, dict) else lock.get("failed_phase"),
                    failed_at=None if isinstance(action, dict) else lock.get("failed_at"),
                    action_required=action)
    if state == "retained" and data.get("failed_phase") == "surface_rendering":
        from upgrade_wavefoundry import _render_recovery
        recovery = _render_recovery(root)
        data["guidance"] = recovery["guidance"]
        data["action_required"] = recovery.get("action_required")
    if cause is not None:
        data["lock_unreadable"] = upgrade_lock_unreadable_message(cause)
    return data


def write_upgrade_lock(
    root: Path,
    from_version: str | None,
    to_version: str,
    zip_path: Path | None = None,
    *,
    runner_protocol: int | None = None,
    pack_protocol: int | None = None,
) -> Path:
    """Write the upgrade lock file and return its path.

    ``zip_path`` (optional) records which zip was used so that standalone
    ``--rebuild-index`` and ``--cleanup`` invocations can reload the same
    extension module rather than guessing from whatever zip is currently on disk.

    Raises OSError if the file cannot be written.
    """
    p = upgrade_lock_path(root)
    prior = read_upgrade_lock(root) or {}
    guard_handoff = prior.get("index_guard_handoff")
    if "index_guard_handoff" in prior:
        from upgrade_extensions import _validate_index_guard_handoff
        _validate_index_guard_handoff(root, prior, guard_handoff, zip_path, to_version)
    data: dict[str, Any] = {
        "started_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "from_version": from_version,
        "to_version": to_version,
        "pid": os.getpid(),
        "zip_path": str(zip_path) if zip_path is not None else None,
        "pruned_count": None,  # updated after phase 2 via update_upgrade_lock
        # Failure markers (wave 1p44o) — seeded None and populated via
        # update_upgrade_lock when a post-mutation upgrade phase fails, so the
        # lock is RETAINED on a half-replaced tree rather than torn down. A
        # non-null failed_phase signals downstreams (dashboard watcher,
        # --cleanup/resume) that the tree is in a known-failed state.
        "failed_phase": None,
        "failed_at": None,
        "current_phase": "preflight",
        "runner_protocol": runner_protocol,
        "pack_protocol": pack_protocol,
        "retired_model_cleanup_status": "not_applicable",
        "retired_model_cleanup_removed": [],
        "retired_model_cleanup_absent": [],
        "retired_model_cleanup_unowned": [],
        "retired_model_cleanup_failed": [],
    }
    if "index_guard_handoff" in prior:
        data["index_guard_handoff"] = guard_handoff
    # A failed prior run may have stopped a dashboard before mutating the tree.
    # A full recovery run replaces the lock, but must carry that restart intent
    # until a successful cleanup has actually restarted the dashboard.
    if prior.get("failed_phase") and prior.get("dashboard_restart_pending"):
        data["dashboard_restart_pending"] = True
        port = prior.get("dashboard_restart_port")
        if isinstance(port, int):
            data["dashboard_restart_port"] = port
    # Storage receipts survive old finalizers; preserve their active fence
    # when a full standard retry refreshes the ordinary upgrade checkpoint.
    for field in ("storage_migration_id", "storage_migration_state"):
        if field in prior:
            data[field] = prior[field]
    prior_snapshot = prior.get("graph_builder_doc_claim_pre_extract")
    prior_pack_sha = prior.get("graph_builder_doc_claim_pack_sha256")
    prior_scalar_snapshot = prior.get("docs_scalar_claims_pre_extract")
    prior_scalar_pack_sha = prior.get("docs_scalar_claims_pack_sha256")
    prior_baseline = prior.get("lifecycle_baseline_drift")
    prior_baseline_pack_sha = prior.get("lifecycle_baseline_drift_pack_sha256")
    requested_pack_sha = ""
    pack_hint = prior_pack_sha or prior_scalar_pack_sha or prior_baseline_pack_sha
    # Bind the frozen input before extraction. The recovery locator alone
    # cannot distinguish a later replacement with the same release version.
    bind_manifest = runner_protocol == 2 and zip_path is not None and zip_path.is_file()
    if zip_path is not None and (bind_manifest or (isinstance(pack_hint, str) and pack_hint)):
        digest = hashlib.sha256()
        try:
            with zip_path.open("rb") as handle:
                for block in iter(lambda: handle.read(1024 * 1024), b""):
                    digest.update(block)
            requested_pack_sha = digest.hexdigest()
        except OSError:
            if bind_manifest:
                raise
            requested_pack_sha = ""
        if bind_manifest:
            data["manifest_pack_sha256"] = requested_pack_sha
    if (
        isinstance(prior_snapshot, str)
        and prior_snapshot
        and prior.get("to_version") == to_version
        and isinstance(prior_pack_sha, str)
        and prior_pack_sha
        and prior_pack_sha == requested_pack_sha
    ):
        data["graph_builder_doc_claim_pre_extract"] = prior_snapshot
        data["graph_builder_doc_claim_pack_sha256"] = prior_pack_sha
    if (
        isinstance(prior_scalar_snapshot, dict)
        and prior_scalar_snapshot
        and prior.get("to_version") == to_version
        and isinstance(prior_scalar_pack_sha, str)
        and prior_scalar_pack_sha
        and prior_scalar_pack_sha == requested_pack_sha
    ):
        data["docs_scalar_claims_pre_extract"] = prior_scalar_snapshot
        data["docs_scalar_claims_pack_sha256"] = prior_scalar_pack_sha
    if (
        isinstance(prior_baseline, list)
        and prior.get("to_version") == to_version
        and isinstance(prior_baseline_pack_sha, str)
        and prior_baseline_pack_sha
        and prior_baseline_pack_sha == requested_pack_sha
    ):
        # An empty list is captured evidence too. Never re-derive the previous
        # templates from the already-extracted framework during a full retry.
        data["lifecycle_baseline_drift"] = prior_baseline
        data["lifecycle_baseline_drift_pack_sha256"] = prior_baseline_pack_sha
    _durable_json_replace(p, data)
    return p


def update_upgrade_lock(root: Path, **fields: Any) -> bool:
    """Merge *fields* into the existing lock file and write it back.

    Returns True if the lock was found and updated, False if no lock is present.
    A missing lock is treated as a no-op rather than an error so callers don't
    need to guard against the lock being removed concurrently.
    """
    lock = read_upgrade_lock(root)
    if lock is None:
        return False
    if not lock and upgrade_lock_unreadable_cause(root) is not None:
        # Never replace a lock this process cannot read with ``fields`` alone.
        return False
    lock.update(fields)
    p = upgrade_lock_path(root)
    try:
        _durable_json_replace(p, lock)
        return True
    except OSError:
        return False


def clear_failed_phase(root: Path, recovered_phase: str) -> bool:
    """Reset the failure marker only when it names *recovered_phase*.

    A later successful phase must never launder an earlier unrecovered
    failure, so a marker naming any other phase is preserved untouched.
    Returns True when the marker was cleared.
    """
    lock = read_upgrade_lock(root)
    if lock is None or lock.get("failed_phase") != recovered_phase:
        return False
    return update_upgrade_lock(root, failed_phase=None, failed_at=None)


def remove_upgrade_lock(root: Path) -> bool:
    """Remove the upgrade lock file.  Returns True if removed, False if not present."""
    p = upgrade_lock_path(root)
    try:
        p.unlink()
        return True
    except FileNotFoundError:
        return False
    except OSError:
        return False


def is_lock_stale(root: Path) -> bool:
    """Return True if a lock file exists but the recorded PID is no longer running.

    Stale locks arise when an upgrade script crashes without running cleanup.
    Callers can use this to auto-clear stale locks rather than blocking indefinitely.
    """
    lock = read_upgrade_lock(root)
    if lock is None:
        return False
    if not lock and upgrade_lock_unreadable_cause(root) is not None:
        # The recorded PID cannot be read, so the lock cannot be proven stale.
        return False
    pid = lock.get("pid")
    if not isinstance(pid, int) or pid <= 0:
        return True  # Malformed — treat as stale.
    return not _pid_is_running(pid)


def _run_tree_kill(cmd, **kwargs):
    """Run ``cmd`` so a timeout ends its whole process tree (wave 1zc7n).

    Resolved at call time: an older upgrade runner may have loaded a
    ``subprocess_util`` without ``run_with_tree_kill``, so fall back to
    ``isolated_run``. This module stays standard-library (ADR 1z9df).
    """
    import subprocess_util  # shared subprocess isolation (wave 1p8gu)

    run = getattr(subprocess_util, "run_with_tree_kill", None) or subprocess_util.isolated_run
    return run(cmd, **kwargs)


def _pid_is_running(pid: int) -> bool:
    """Cross-platform check: return True if *pid* refers to a running process."""
    if os.name == "nt":
        import subprocess
        try:
            result = _run_tree_kill(
                ["tasklist", "/FI", f"PID eq {pid}", "/NH", "/FO", "CSV"],
                capture_output=True,
                text=True,
                check=False,
                timeout=10,
            )
            return str(pid) in result.stdout
        except subprocess.TimeoutExpired:
            # Can't tell: count it as running so the upgrade lock is never judged stale.
            return True
        except OSError:
            return False
    else:
        try:
            os.kill(pid, 0)
            return True
        except ProcessLookupError:
            return False
        except PermissionError:
            return True  # Process exists but we can't signal it.
        except OSError:
            return False
