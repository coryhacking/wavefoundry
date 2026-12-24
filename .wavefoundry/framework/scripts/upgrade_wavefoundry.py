#!/usr/bin/env python3
"""Automated Wavefoundry upgrade script.

Handles the mechanical phases of a framework upgrade so the agent retains
ownership of high-judgment editing work (drift detection, journal
reconciliation, behavior contract gap remediation).

Usage:
    python3 .wavefoundry/framework/scripts/upgrade_wavefoundry.py [options]

Phases (run in order when no phase flag given):
    Phase 0 — Pre-flight: dashboard check, version guard, MANIFEST backup,
              zip detection, change plan, confirmation prompt, lock file write.
    Phase 1 — Surface rendering: render_platform_surfaces.py
    Phase 2 — Pruning: prune_framework.py --old-manifest <saved MANIFEST>
    Phase 3 — Docs gate: docs-gardener && docs-lint

Index publication (also available as a separate phase):
    Phase 4 — Index update: one blocking setup_index.py pass publishes a complete
              docs+code semantic epoch, then the graph index is rebuilt.

Phase 5 — Cleanup (called after phase 4, or via --cleanup):
    Remove upgrade lock; print operator summary.

The CLI and release-zip entry run cleanup in the newly installed framework after
successful index publication when the running upgrade program is 1.52.0 or later.
A CLI upgrade from 1.51.0 still needs one manual --cleanup. MCP and
--no-auto-cleanup keep the separate cleanup step. When a retained continuation
owns the next step, follow its recovery command before cleanup.

Exit codes:
    0 — success
    1 — docs gate failed
    2 — surface rendering failed
    3 — pre-flight check failed (downgrade detected, lock already present, etc.)
"""
from __future__ import annotations

import argparse
import time
import math
import datetime
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import types
import zipfile
from pathlib import Path
from typing import Any

# ── Resolve paths ─────────────────────────────────────────────────────────────

SCRIPTS_DIR = Path(__file__).resolve().parent
FRAMEWORK_DIR = SCRIPTS_DIR.parent
BIN_DIR = FRAMEWORK_DIR / "bin"

if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

# Change 1zyv1: bytecode goes only to the project cache (``bytecode_cache``),
# never beside the sources; writes stay off until configure() enables the cache.
if __name__ == "__main__" or sys.pycache_prefix is None:
    sys.dont_write_bytecode = True
import bytecode_cache  # noqa: E402

if __name__ == "__main__":
    bytecode_cache.configure(read_only="--status" in sys.argv[1:])

# Change 22qoy: framework imports follow the bytecode guard, or a direct run writes
# ``setup_commands`` bytecode beside the sources.
from setup_commands import setup_command as _setup_command  # noqa: E402
import venv_bootstrap  # the single venv resolver (wave 1p7pl)
import subprocess_util  # shared subprocess isolation (wave 1p8gu)
import cli_stdio  # shared UTF-8 stdio reconfigure (wave 1p8gv)
import line_endings  # the in-place line-ending rule (wave 244in, change 244fj)

# Wave 1p8gv: a native-Windows upgrade crashed printing `⚠` because nothing reconfigured stdout to
# UTF-8. Reconfigure at import so EVERY entry into this module (CLI, `wf upgrade`, MCP `wf_upgrade`
# which re-execs this script) prints non-ASCII without raising on a cp1252 console.
cli_stdio.configure_utf8_stdio()

# Wave 1p8gv: `/tmp` does not exist on native Windows — the old fallback raised FileNotFoundError when
# copying the pre-upgrade MANIFEST. `tempfile.gettempdir()` resolves the correct OS temp dir (honors
# TMPDIR/TEMP/TMP) cross-platform.
OLD_MANIFEST_SNAPSHOT = "upgrade-manifest-old.json"

UPGRADE_LOG_FILENAME = "upgrade.log"

# Wave 1p8eu: the operator summary is built ONCE as a dict and emitted machine-readably on a single
# line prefixed with this sentinel (alongside the human prose). ``server_impl.wf_upgrade_response``
# parses the line back into ``data['summary']`` (fail-safe: an absent/malformed line falls back to the
# raw ``output``). Keep this string stable — it is the parse contract between the two modules.
WAVE_UPGRADE_SUMMARY_SENTINEL = "WAVE_UPGRADE_SUMMARY_JSON:"

_RETIRED_MODEL_CLEANUP_KEYS = (
    "retired_model_cleanup_status",
    "retired_model_cleanup_removed",
    "retired_model_cleanup_absent",
    "retired_model_cleanup_unowned",
    "retired_model_cleanup_failed",
)
_RETIRED_MODEL_ALLOWLIST = {
    "fastembed": (
        "models--BAAI--bge-small-en-v1.5",
        "models--qdrant--bge-small-en-v1.5-onnx-q",
        "models--BAAI--bge-base-en-v1.5",
        "models--qdrant--bge-base-en-v1.5-onnx-q",
        "models--BAAI--bge-reranker-base",
        # The docs model of v1.6.0 to v1.15.4, retired by model set 2 (wave 1zilw / 1zico).
        "models--snowflake--snowflake-arctic-embed-xs",
    ),
    "clean-onnx": (
        "models--Xenova--bge-small-en-v1.5",
        "models--Xenova--bge-reranker-base",
        "models--Snowflake--snowflake-arctic-embed-xs",
    ),
    "static-onnx": (
        "BAAI__bge-small-en-v1.5",
        "BAAI__bge-base-en-v1.5",
        "BAAI__bge-reranker-base",
        "Snowflake__snowflake-arctic-embed-xs",
    ),
    "coreml": (
        "BAAI__bge-small-en-v1.5",
        "BAAI__bge-base-en-v1.5",
        "BAAI__bge-reranker-base",
        "Snowflake__snowflake-arctic-embed-xs",
    ),
}
_RETIRED_V1_MODEL_SET_VERSION = "1"
_RETIRED_V1_FINGERPRINT = "wf-model-set-1-20260803"


def _retired_model_cleanup_result(status: str = "not_applicable") -> dict[str, Any]:
    return {
        "retired_model_cleanup_status": status,
        "retired_model_cleanup_removed": [],
        "retired_model_cleanup_absent": [],
        "retired_model_cleanup_unowned": [],
        "retired_model_cleanup_failed": [],
    }


def _retired_model_cleanup_from_mapping(value: object) -> dict[str, Any]:
    """Read cleanup results and any dry-run plan from a summary."""
    result = _retired_model_cleanup_result()
    if not isinstance(value, dict):
        return result
    status = value.get("retired_model_cleanup_status")
    if status in {"not_applicable", "dry_run", "complete", "failed"}:
        result["retired_model_cleanup_status"] = status
    for key in _RETIRED_MODEL_CLEANUP_KEYS[1:]:
        items = value.get(key)
        if isinstance(items, list):
            result[key] = sorted({str(item) for item in items})
    if status == "dry_run" and "retired_model_cleanup_planned" in value:
        planned = value["retired_model_cleanup_planned"]
        allowed = {
            f"{kind}:{scope}:{component}"
            for kind, components in _RETIRED_MODEL_ALLOWLIST.items()
            for scope in ("default", "custom")
            for component in components
        }
        result["retired_model_cleanup_planned"] = sorted({
            item for item in planned if isinstance(item, str) and item in allowed
        }) if isinstance(planned, list) else []
    return result

# Wave 1u44o: the delegated primary-phase summary contract (old-calls-new). These pins are a
# TRIPWIRE against SILENT drift, not an unpassable boundary: additive evolution needs no ceremony;
# deliberate breaking evolution is supported by bumping SUMMARY_SCHEMA_VERSION (old runners route
# to marked degradation for their transition run) and updating the contract test in the same
# change; only a silent rename/reshape is blocked. The primary-phase summary is produced by a
# subprocess running the FRESHLY EXTRACTED tree's `upgrade_wavefoundry.py --emit-summary --root
# <root>` (see `_emit_delegated_summary` for the full pinned contract). The payload carries
# `SUMMARY_SCHEMA_KEY: SUMMARY_SCHEMA_VERSION`; a FROM-side parent that does not recognize the
# token degrades to its own in-process summary with the `SUMMARY_DEGRADATION_MARKER_KEY` marker;
# an unrecognized token is NEVER treated as new-schema output. The timeout is pinned (precedent:
# `_HOOK_TIMEOUT_S`) and injectable for tests only.
SUMMARY_SCHEMA_KEY = "summary_schema_version"
SUMMARY_SCHEMA_VERSION = 1
_RECOGNIZED_SUMMARY_SCHEMAS = frozenset({SUMMARY_SCHEMA_VERSION})
SUMMARY_DEGRADATION_MARKER_KEY = "summary_source_degraded"
_REPORTING_WORK_SECONDS = 30.0
_REPORTING_BUDGET_ENV = "WAVEFOUNDRY_REPORTING_SECONDS"
_REPORTING_PROGRESS_ENV = "WAVEFOUNDRY_REPORTING_PROGRESS"
_SUMMARY_DELEGATE_TIMEOUT_S = 300  # 5 minutes: matches the _HOOK_TIMEOUT_S precedent

# Wave 1p5do: the lowest installed version this pack still carries migrations for. Migrations for
# transitions older than 1.4→1.5 have been pruned, so upgrading from below this floor may silently
# skip an intermediate migration. Enforced as a loud WARNING (not an abort): all known projects are
# ≥ 1.5.1, so nothing is actually below it — the floor makes the published 1.5.0 "floor is 1.4.0"
# claim real and self-documents the supported range without blocking a legitimate edge case.
SUPPORTED_UPGRADE_FLOOR = "1.4.0"


def upgrade_log_path(root: Path) -> Path:
    return root / ".wavefoundry" / "logs" / UPGRADE_LOG_FILENAME


def _tool_venv_base() -> Path:
    """Tool-venv base path — delegates to the single resolver (wave 1p7pl)."""
    return venv_bootstrap.tool_venv_base()


def _preferred_python() -> str:
    """Return the spawn interpreter: tool-venv ``pythonw.exe`` on Windows, else tool-venv Python.

    Builds the venv path via the single resolver (wave 1p7pl). On native Windows, prefers the
    console-free tool-venv ``pythonw.exe`` when present so spawned framework processes never flash a
    console window (wave 1p8pe). Every consumer of this resolver is non-interactive and redirects its
    output. POSIX is unchanged (``windowless_pythonw()`` returns ``None``).
    """
    pythonw = subprocess_util.windowless_pythonw()
    if pythonw is not None:
        return pythonw
    vp = venv_bootstrap.tool_venv_python()
    return str(vp) if vp.exists() else sys.executable


_VERIFIED_PACK_IDENTITIES: dict[str, dict] = {}


def _pack_entry_identity(path: Path, *, entry=None) -> list[int] | None:
    import contained_files
    try:
        entry = path.lstat() if entry is None else entry
    except OSError:
        return None
    identity = [entry.st_dev, entry.st_ino, entry.st_size, entry.st_mtime_ns, entry.st_ctime_ns]
    if (not stat.S_ISREG(entry.st_mode) or entry.st_nlink != 1
            or contained_files._is_link_metadata(entry)
            or any(type(value) is not int or value <= 0 for value in identity)):
        return None
    return identity


def _cross_kind_pack_identity_matches(handle_identity, path_identity) -> bool:
    """Compare an open-handle identity with a path identity, ignoring ctime.

    Windows with Python 3.12 can report a different ``st_ctime`` from
    ``fstat`` than from a path ``lstat`` of the same unchanged file. Device,
    inode, size and mtime still bind; same-kind comparisons keep ctime.
    """
    return (handle_identity is not None and path_identity is not None
            and handle_identity[:4] == path_identity[:4])


def _cleanup_verified_pack(path: Path | None, proof: dict | None) -> bool:
    """Use recorded temporary-parent authority and freshly anchored file identity."""
    if path is None:
        return True
    path = Path(path)
    parent_proof = proof.get("parent") if isinstance(proof, dict) else None
    kind = "temporary" if isinstance(parent_proof, dict) and parent_proof.get("kind") == "temporary" else "legacy/unproven"

    def retained(reason):
        # Basenames only, escaped and bounded: recovery logs disclose no roots.
        label = json.dumps(path.name[:120], ensure_ascii=True)
        parent_label = json.dumps(path.parent.name[:80], ensure_ascii=True)
        _log(f"  Verified private pack retained ({kind} parent {parent_label}, archive {label}): {reason}. Preserve the recorded proof and retry cleanup after resolving it.")
        return False

    stored = proof.get("identity") if isinstance(proof, dict) else None
    if (not path.is_absolute() or ".." in path.parts or not path.name.startswith("wf-verified-pack-")
            or not isinstance(stored, list) or len(stored) != 5
            or any(type(value) is not int or value <= 0 for value in stored)
            or proof.get("path") != str(path)):
        return retained("ownership proof is unproven")
    directory = None
    try:
        if parent_proof is None:
            legacy_parent = path.parent.resolve(strict=True)
            if legacy_parent != Path(tempfile.gettempdir()).resolve(strict=True):
                return retained("legacy parent ownership cannot be proved across sessions")
            # Old proofs may spell the temporary parent through an OS alias
            # (/var on macOS). Walk its canonical directory, keeping the final
            # entry unresolved and the original proof/path binding checked above.
            path = legacy_parent / path.name
            parent_identity = None
        elif (not isinstance(parent_proof, dict) or parent_proof.get("kind") != "temporary"
                or parent_proof.get("path") != str(path.parent)
                or not isinstance(parent_proof.get("identity"), list)
                or len(parent_proof["identity"]) != 2
                or any(type(value) is not int or value <= 0 for value in parent_proof["identity"])):
            return retained("recorded temporary parent proof is invalid")
        else:
            parent_identity = parent_proof["identity"]
        import contained_files
        anchor = Path(path.anchor)
        parent_parts = path.parent.relative_to(anchor).parts
        directory = contained_files.open_contained_dir(anchor, parent_parts, refuse_reparse=True)
        parent = os.fstat(directory) if directory is not None else path.parent.lstat()
        if (not stat.S_ISDIR(parent.st_mode) or parent.st_dev <= 0 or parent.st_ino <= 0
                or contained_files._is_link_metadata(parent)
                or parent_identity is not None and parent_identity[1] != parent.st_ino):
            return retained("recorded temporary parent identity changed or is unproven")
        try:
            entry = (os.stat(path.name, dir_fd=directory, follow_symlinks=False)
                     if directory is not None else path.lstat())
        except FileNotFoundError:
            return True if parent_identity is not None else retained("legacy absence has no recorded parent authority")
        current = _pack_entry_identity(path, entry=entry)
        if current is None or stored[1:] != current[1:]:
            return retained("verified file identity changed or is unproven")
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
        file_fd = (os.open(path.name, flags, dir_fd=directory) if directory is not None else os.open(path, flags))
        try:
            if not _cross_kind_pack_identity_matches(_pack_entry_identity(path, entry=os.fstat(file_fd)), current):
                return retained("fresh opened file identity changed")
        finally:
            os.close(file_fd)
        # Re-walk the pathname before using the pinned parent for deletion.
        # Device equality remains mandatory for these fresh same-process checks.
        checked_dir = contained_files.open_contained_dir(anchor, parent_parts, refuse_reparse=True)
        try:
            checked_parent = os.fstat(checked_dir) if checked_dir is not None else path.parent.lstat()
            if (checked_parent.st_dev, checked_parent.st_ino) != (parent.st_dev, parent.st_ino):
                return retained("fresh temporary parent identity changed")
        finally:
            if checked_dir is not None:
                os.close(checked_dir)
        checked = (os.stat(path.name, dir_fd=directory, follow_symlinks=False)
                   if directory is not None else path.lstat())
        if _pack_entry_identity(path, entry=checked) != current:
            return retained("fresh file identity changed before unlink")
        if directory is not None:
            os.unlink(path.name, dir_fd=directory)
        else:
            # Existing bounded fallback rechecks ancestry and current identity.
            contained_files.unlink_contained(anchor, path, expected_identity=tuple(current[:2]))
        return True
    except (OSError, ValueError, NotImplementedError, TypeError) as exc:
        return retained("ownership or removal refused: " + type(exc).__name__)
    finally:
        if directory is not None:
            os.close(directory)


def _stage_pack_for_consumption(
    path: Path, expected_sha256: str | None = None
) -> Path:
    """Copy a selected pack once and consume only the verified private copy."""

    fd, raw_path = tempfile.mkstemp(prefix="wf-verified-pack-", suffix=".zip")
    staged = Path(raw_path)
    initial = os.fstat(fd)
    digest = hashlib.sha256()
    try:
        staged = staged.parent.resolve(strict=True) / staged.name
        import contained_files
        anchor = Path(staged.anchor)
        parent_fd = contained_files.open_contained_dir(anchor, staged.parent.relative_to(anchor).parts, refuse_reparse=True)
        try:
            parent = os.fstat(parent_fd) if parent_fd is not None else staged.parent.lstat()
            if parent.st_dev <= 0 or parent.st_ino <= 0:
                raise ValueError("verified private pack parent identity is unproven")
            parent_proof = {"kind": "temporary", "path": str(staged.parent), "identity": [parent.st_dev, parent.st_ino]}
        finally:
            if parent_fd is not None:
                os.close(parent_fd)
        target_stream = os.fdopen(fd, "wb")
        fd = None
        with target_stream as target, path.open("rb") as source:
            for block in iter(lambda: source.read(1024 * 1024), b""):
                digest.update(block)
                target.write(block)
            target.flush()
            os.fsync(target.fileno())
            copied_identity = _pack_entry_identity(staged, entry=os.fstat(target.fileno()))
        actual = digest.hexdigest()
        if expected_sha256 is not None and actual != expected_sha256:
            raise ValueError("selected feature archive hash does not match bridge selection")
        import upgrade_protocol

        before_validation = _pack_entry_identity(staged)
        if not _cross_kind_pack_identity_matches(copied_identity, before_validation):
            raise ValueError("verified private pack changed before validation")
        upgrade_protocol.validate_feature_pack(staged)
        identity = _pack_entry_identity(staged)
        # Same-kind path stats bracket validation, so ctime still binds there.
        if not _cross_kind_pack_identity_matches(copied_identity, identity) or identity != before_validation:
            raise ValueError("verified private pack identity could not be established")
        checked_parent = staged.parent.lstat()
        if (checked_parent.st_dev, checked_parent.st_ino) != (parent.st_dev, parent.st_ino):
            raise ValueError("verified private pack parent changed during validation")
        _VERIFIED_PACK_IDENTITIES[str(staged)] = {"path": str(staged), "identity": identity, "parent": parent_proof}
        return staged
    except BaseException:
        if fd is not None:
            os.close(fd)
        try:
            import contained_files
            contained_files.unlink_contained(Path(staged.anchor), staged, expected_identity=(initial.st_dev, initial.st_ino))
        except (OSError, ValueError, NotImplementedError):
            pass  # Preserve a replaced or otherwise unproven entry.
        raise


# ── Log file tee ──────────────────────────────────────────────────────────────
# All _log() / _err() output goes to stdout AND to the upgrade log file so
# operators can `tail -f .wavefoundry/logs/upgrade.log` for real-time progress.

import io as _io

_log_file: "_io.TextIOWrapper | None" = None


def _open_log(root: Path, mode: str = "w") -> None:
    """Open (or reopen) the upgrade log file.

    ``mode="w"`` truncates for a fresh upgrade run (phases 0–3).
    ``mode="a"`` appends for continuation phases (--update-index, --cleanup).
    """
    global _log_file
    _close_log()
    log_path = upgrade_log_path(root)
    try:
        import contained_files
        _log_file = contained_files.open_contained_append(root, log_path, truncate=mode == "w")
    except OSError as exc:
        print(f"  ⚠  Could not open upgrade log {log_path}: {exc}", flush=True)


def _close_log() -> None:
    global _log_file
    if _log_file is not None:
        try:
            _log_file.close()
        except OSError:
            pass
        _log_file = None


# ── Helpers ───────────────────────────────────────────────────────────────────

def _log(msg: str) -> None:
    print(msg, flush=True)
    if _log_file is not None:
        try:
            ts = datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds")
            _log_file.write(f"{ts} {msg}\n")
        except OSError:
            pass


def _strict_transaction_refusal(exc: BaseException) -> str:
    """The refusal line for a strict upgrade transaction that could not start.

    Wave 1zv8c: a link to the lifecycle lock is not a concurrent upgrade, so it
    gets its own code and keeps the refusal's remedy instead of reading as busy.
    """
    import lifecycle_lock

    if isinstance(exc, lifecycle_lock.LifecycleLockLinkRefused):
        return f"lifecycle_lock_link_refused: {exc}"
    return f"upgrade_in_progress: cannot acquire strict upgrade transaction: {exc}"


def _err(msg: str) -> None:
    full = f"ERROR: {msg}"
    print(full, file=sys.stderr, flush=True)
    if _log_file is not None:
        try:
            ts = datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds")
            _log_file.write(f"{ts} {full}\n")
        except OSError:
            pass


def _detect_dashboard(root: Path) -> tuple[bool, int | None, str | None]:
    """Return (running, pid, url) from the lifetime lock plus metadata.

    The OS lock is the service-lifetime authority.  Metadata enriches the
    result but may be absent, stale, or unreadable; it may never override a
    held lock and make the upgrade plan claim the dashboard is stopped.
    """
    # Upgrade-only compatibility probe: recognize the canonical carrier first
    # and the pre-cutover root carrier second so the one-way migration can stop
    # an old dashboard before installing canonical-only runtime code.
    candidates = (
        root / ".wavefoundry" / "locks" / "dashboard-server.lock",
        root / ".wavefoundry" / "dashboard-server.lock",
    )
    meta = next((path for path in candidates if path.exists()), None)
    if meta is None:
        return False, None, None
    pid: int | None = None
    url: str | None = None
    try:
        data = json.loads(meta.read_text(encoding="utf-8"))
        raw_pid = data.get("pid")
        raw_url = data.get("url")
        pid = raw_pid if isinstance(raw_pid, int) and raw_pid > 0 else None
        url = raw_url if isinstance(raw_url, str) and raw_url else None
    except (OSError, json.JSONDecodeError):
        pass

    try:
        import dashboard_lib
        from runtime_lock import probe_runtime_lock

        lock_probe = probe_runtime_lock(
            meta,
            offset=dashboard_lib._LOCK_BYTE_OFFSET,
            style="flock",
        )
    except Exception:  # noqa: BLE001 — metadata liveness remains the compatibility fallback
        lock_probe = None
    if lock_probe is not None and lock_probe.held is True:
        return True, pid, url
    if lock_probe is not None and lock_probe.held is False and meta == candidates[0]:
        return False, None, None

    if pid is not None:
        try:
            # Wave 1p654 (review follow-up): harden the liveness check to match the
            # lifecycle tools — a bare os.kill(pid, 0) accepts a zombie or a recycled
            # PID. Verify the recorded PID is actually a live dashboard for THIS root
            # via the shared cmdline scan; fall back to the pid-liveness helper when the
            # scan is unavailable (Windows / ps error).
            live = dashboard_lib.dashboard_cmdline_pids(root)
            if live is not None and pid not in live:
                return False, None, None
            # Wave 1p9hi: use the cross-OS liveness helper, NOT a bare os.kill(pid, 0). On Windows
            # os.kill(pid, 0) routes to GenerateConsoleCtrlEvent/TerminateProcess (signal 0 ==
            # signal.CTRL_C_EVENT), not a benign probe: it can raise OSError (mis-reporting a live
            # dashboard as absent → the upgrade never pauses it) or fire a spurious Ctrl+C event.
            # This is the last unmigrated liveness site — the three siblings (upgrade_lib,
            # indexer, server_impl) already branch on os.name. _pid_is_running uses tasklist on
            # Windows; on POSIX it is the same os.kill(pid, 0) probe, so POSIX behavior is unchanged.
            import upgrade_lib
            if upgrade_lib._pid_is_running(pid):
                return True, pid, url
        except Exception:  # noqa: BLE001 — unreadable metadata/liveness is not proof of a running service
            pass
    return False, None, None


import re as _re

_ZIP_NAME_RE = _re.compile(r"^wavefoundry-(\d+\.\d+\.\d+)\.([A-Za-z0-9]+)(\.with-models)?\.zip$")
_MODEL_SET_VERSION_RE = _re.compile(
    r'^MODEL_SET_VERSION\s*=\s*["\'](\d+(?:\.\d+)*)["\']\s*$', _re.MULTILINE
)
_HOME_DIR = Path("~")
_HOME_WAVEFOUNDRY_DIR = Path("~/.wavefoundry")


def _model_set_version_from_pack(feature_zip: Path) -> str | None:
    """Read the target pack's declared model set without extracting it."""
    try:
        with zipfile.ZipFile(feature_zip) as archive:
            source = archive.read(
                ".wavefoundry/framework/scripts/model_bundle.py"
            ).decode("utf-8")
    except (KeyError, OSError, UnicodeDecodeError, zipfile.BadZipFile):
        return None
    match = _MODEL_SET_VERSION_RE.search(source)
    return match.group(1) if match else None


def _matching_model_bundle(feature_zip: Path) -> Path | None:
    """Find the target pack's independently versioned model-set asset."""
    model_set_version = _model_set_version_from_pack(feature_zip)
    if model_set_version is None:
        return None
    import embedded_model_bundle
    with zipfile.ZipFile(feature_zip) as archive:
        if embedded_model_bundle.inspect(archive, model_set_version) is not None:
            return feature_zip
    name = f"wavefoundry-models-{model_set_version}.zip"
    search_dirs = (
        feature_zip.parent,
        _HOME_DIR,
        _HOME_WAVEFOUNDRY_DIR,
        _DIST_DIR,
        _DOWNLOADS_DIR,
    )
    seen: set[Path] = set()
    for directory in search_dirs:
        directory = directory.expanduser()
        if directory in seen:
            continue
        seen.add(directory)
        candidate = directory / name
        if candidate.is_file():
            return candidate
    return None


def _file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _model_bundle_lock_fields(feature_zip: Path, companion: Path | None) -> dict[str, str | None]:
    """Return durable companion handoff fields for an upgrade that may pause."""
    if companion is None:
        return {
            "model_bundle_path": None,
            "model_bundle_model_set_version": None,
        }
    return {
        "model_bundle_path": str(companion),
        "model_bundle_model_set_version": _model_set_version_from_pack(feature_zip),
    }
_DIST_DIR = Path("~/.wavefoundry/dist")
_DOWNLOADS_DIR = Path("~/Downloads")  # 1p5dk: browser-downloaded packs commonly land here


# 1p8xl: pack-search locations that could not be read (e.g. a macOS-TCC-sandboxed ``~/Downloads``).
# A permission/sandbox error on ONE location must never abort the upgrade — it is logged, skipped, and
# recorded here so the upgrade summary can surface it for operator acknowledgment.
_PACK_SCAN_SKIPPED: list[str] = []


def _record_skipped_scan_location(search_dir: Path, exc: OSError) -> None:
    """Log + record a pack-search location that could not be scanned (permission/sandbox)."""
    loc = str(search_dir)
    if loc not in _PACK_SCAN_SKIPPED:
        _PACK_SCAN_SKIPPED.append(loc)
    _log(
        f"⚠  Could not scan {loc} for packs ({type(exc).__name__}); skipping that location. "
        "If a newer pack lives there, grant the host access to it and re-run."
    )


def _scan_dir_entries(search_dir: Path) -> "list | None":
    """Return the directory listing, or ``None`` when the location is absent or unreadable.

    A non-directory is skipped silently (``None``); a permission/sandbox ``OSError`` (e.g. macOS TCC
    on ``~/Downloads``) is logged + recorded via ``_record_skipped_scan_location`` and skipped — it
    never propagates, so one inaccessible location cannot abort pack discovery (1p8xl)."""
    try:
        # ``os.stat`` rather than ``is_dir()``, which reads any ``OSError`` as
        # "not a directory" from Python 3.14 (wave 1zrak) and would skip an
        # inaccessible location silently instead of recording it.
        try:
            if not stat.S_ISDIR(os.stat(search_dir).st_mode):
                return None
        except (FileNotFoundError, NotADirectoryError):
            return None
        return list(search_dir.iterdir())
    except OSError as exc:
        _record_skipped_scan_location(search_dir, exc)
        return None


def _find_latest_release_zip(root: Path) -> Path | None:
    """Return the highest-semver wavefoundry zip across the supported search paths.

    Search locations:
      1. repository root
      2. ~/
      3. ~/.wavefoundry/
      4. ~/.wavefoundry/dist/
      5. ~/Downloads/

    Non-matching filenames are skipped silently. When multiple zips share the
    same MAJOR.MINOR.PATCH, the file with the most recent mtime is returned
    (wave 131bt 131ht). Lexicographic build-suffix comparison is the deterministic
    fallback when mtimes tie exactly, so the selection is stable across reruns.

    Background: 1.3.4+ build suffixes are temporally lex-monotonic by construction
    (wave 131bt 131bu integer-packed encoding), so semver+suffix would also give
    the right answer for those builds. Mtime is preferred regardless because it
    handles same-bucket builds (5-minute collision window) and any future scheme
    change correctly without the selector having to track build-encoding versions.
    """
    try:
        from check_version import _to_version
    except (ImportError, ModuleNotFoundError):
        return None
    best: tuple | None = None
    best_path: Path | None = None
    candidates = []
    search_dirs = (
        root,
        _HOME_DIR.expanduser(),
        _HOME_WAVEFOUNDRY_DIR.expanduser(),
        _DIST_DIR.expanduser(),
        _DOWNLOADS_DIR.expanduser(),
    )
    _PACK_SCAN_SKIPPED.clear()
    for search_dir in search_dirs:
        entries = _scan_dir_entries(search_dir)
        if entries is None:
            continue
        for entry in entries:
            m = _ZIP_NAME_RE.match(entry.name)
            if not m:
                continue
            ver_str, build = m.group(1), m.group(2)
            try:
                v = _to_version(ver_str)
            except (ValueError, Exception):
                continue
            try:
                mtime = entry.stat().st_mtime
            except OSError:
                mtime = 0.0
            candidates.append((v, mtime, build, bool(m.group(3)), entry))
    lean_builds = {(v, build) for v, _, build, combined, _ in candidates if not combined}
    for v, mtime, build, combined, entry in candidates:
        if combined and (v, build) in lean_builds:
            continue
        key = (v, mtime, build, str(entry))
        if best is None or key > best:
            best = key
            best_path = entry
    return best_path


def _find_zip(root: Path) -> Path | None:
    """Return the best available wavefoundry zip, or None.

    Search order:
      1. highest semver zip across repo root, ~/, ~/.wavefoundry/, ~/.wavefoundry/dist/, and ~/Downloads/
    """
    return _find_latest_release_zip(root)


def _print_all_release_zips(root: Path) -> None:
    """Print every matching wavefoundry zip across all search paths, semver-sorted.

    Highest version first. The selected-latest is prefixed with `* `. Format
    per line is `<marker> <version> <path>`. Output stays empty when no zips
    are found (callers can grep / wc on it without special-casing).

    Used by `upgrade_wavefoundry.py --list-zips` to give agents an
    authoritative inventory instead of having them shell out to `ls -1`
    (which sorts lexicographically and ranks `1.3.9` above `1.3.30`).
    """
    try:
        from check_version import _to_version
    except (ImportError, ModuleNotFoundError):
        return
    seen: dict[Path, tuple] = {}
    search_dirs = (
        root,
        _HOME_DIR.expanduser(),
        _HOME_WAVEFOUNDRY_DIR.expanduser(),
        _DIST_DIR.expanduser(),
        _DOWNLOADS_DIR.expanduser(),
    )
    for search_dir in search_dirs:
        entries = _scan_dir_entries(search_dir)
        if entries is None:
            continue
        for entry in entries:
            m = _ZIP_NAME_RE.match(entry.name)
            if not m:
                continue
            ver_str, build = m.group(1), m.group(2)
            try:
                v = _to_version(ver_str)
            except (ValueError, Exception):
                continue
            try:
                mtime = entry.stat().st_mtime
            except OSError:
                mtime = 0.0
            # Dedupe by resolved absolute path so symlinked dirs don't
            # emit duplicate entries.
            seen[entry.resolve()] = (v, mtime, build, ver_str)
    if not seen:
        return
    # Sort highest-first by (semver, mtime, build).
    ordered = sorted(seen.items(), key=lambda kv: kv[1], reverse=True)
    selected = _find_latest_release_zip(root)
    selected = selected.resolve() if selected is not None else None
    for path, (_v, _mtime, _build, ver_str) in ordered:
        marker = "*" if path == selected else " "
        print(f"{marker} {ver_str} {path}")


def _read_pack_version(root: Path) -> str | None:
    p = root / ".wavefoundry" / "framework" / "VERSION"
    try:
        return p.read_text(encoding="utf-8").strip() or None
    except OSError:
        return None


def _tree_already_at(root: Path, to_version: str | None) -> bool:
    """Wave 1p44r — True when the on-disk framework already equals *to_version*, so
    re-extracting the pack would be a redundant (and destructive) no-op. False for
    an unknown/None target so a genuine upgrade is never skipped."""
    if to_version in (None, "unknown"):
        return False
    return _read_pack_version(root) == to_version


def _read_installed_revision(root: Path) -> str | None:
    """Installed framework revision — delegates to the single canonical resolver in
    check_version (wave 1p44p), so there is exactly one place that resolves the
    installed revision (`framework_revision` from prompt-surface-manifest.json,
    falling back to framework/VERSION). The old MANIFEST `json.loads` path (which
    always raised → None, disabling the downgrade guard) is removed."""
    from check_version import _read_installed_revision as _resolve
    return _resolve(root)


def _stamp_manifest_revision(root: Path) -> bool:
    """Wave 1p44p follow-up — stamp the just-installed framework version into
    ``docs/prompts/prompt-surface-manifest.json``'s ``framework_revision`` after the
    tree is extracted and surfaces are rendered.

    The pack ships ``framework/VERSION`` but NOT the consumer's manifest, and only
    the self-host packager (``build_pack.update_manifest_revision``) ever wrote this
    field — so on a consumer upgrade ``VERSION`` advances while ``framework_revision``
    stays frozen at the pre-upgrade value, leaving the downgrade guard / seed-160
    step-3 version check reading a stale revision. Stamping here makes the field
    authoritative again and self-heals an already-stale consumer on its next upgrade.

    Read-modify-write preserves every other manifest key (matches build_pack's
    ``indent=2`` + trailing-newline format). No-op — returns False — when VERSION is
    unreadable or the manifest is absent/unparseable; never CREATES the manifest."""
    version = _read_pack_version(root)
    if not version:
        return False
    manifest = root / "docs" / "prompts" / "prompt-surface-manifest.json"
    if not manifest.is_file():
        return False
    try:
        original = manifest.read_bytes().decode("utf-8")
        data = json.loads(original)
    except (OSError, ValueError):
        return False
    if not isinstance(data, dict) or data.get("framework_revision") == version:
        return False
    data["framework_revision"] = version
    # Wave 244in (244fj): the reserialized manifest keeps its own line endings.
    updated = line_endings.merge(original, json.dumps(data, indent=2) + "\n")
    try:
        manifest.write_text(updated, encoding="utf-8", newline="")
    except OSError:
        return False
    return True


def _read_zip_version(zip_path: Path) -> str | None:
    """Read VERSION from inside the zip without extracting."""
    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            names = zf.namelist()
            # VERSION lives at .wavefoundry/framework/VERSION inside the zip
            for candidate in (".wavefoundry/framework/VERSION", "framework/VERSION"):
                if candidate in names:
                    return zf.read(candidate).decode("utf-8").strip() or None
    except (OSError, zipfile.BadZipFile, KeyError):
        pass
    return None


def _detect_prompt_files(root: Path) -> list[str]:
    """Find docs/prompts/*.md files that lack .prompt.md extension (migration needed)."""
    prompts_dir = root / "docs" / "prompts"
    if not prompts_dir.is_dir():
        return []
    results = []
    for p in sorted(prompts_dir.rglob("*.md")):
        if p.name in ("index.md", "README.md"):
            continue
        if p.name.endswith(".prompt.md"):
            continue
        rel = p.relative_to(root)
        # Only maxdepth 2 from docs/prompts
        if len(rel.parts) <= 4:
            results.append(str(rel))
    return results


def _compute_seed_diffs(
    root: Path, zip_path: Path
) -> list[tuple[str, str, str]]:
    """Compare seeds inside *zip_path* to seeds currently on disk.

    Returns a list of ``(filename, status, unified_diff_text)`` tuples, one per
    changed seed, where *status* is ``"modified"``, ``"added"``, or
    ``"removed"``.  Unchanged seeds are omitted.  Never raises — errors reading
    individual entries are logged and skipped.
    """
    import difflib

    # Seeds live at one of two paths inside the zip depending on how it was built.
    SEED_PREFIXES = (
        ".wavefoundry/framework/seeds/",
        "framework/seeds/",
    )

    # ── Read seeds from disk ──────────────────────────────────────────────────
    disk_seeds: dict[str, str] = {}
    seeds_dir = root / ".wavefoundry" / "framework" / "seeds"
    if seeds_dir.is_dir():
        for f in sorted(seeds_dir.rglob("*.md")):
            rel = f.relative_to(seeds_dir).as_posix()
            try:
                disk_seeds[rel] = f.read_text(encoding="utf-8")
            except OSError as exc:
                _log(f"  ⚠  Could not read disk seed {rel}: {exc}")

    # ── Read seeds from zip ───────────────────────────────────────────────────
    zip_seeds: dict[str, str] = {}
    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            for name in zf.namelist():
                for prefix in SEED_PREFIXES:
                    if name.startswith(prefix) and name.endswith(".md"):
                        rel = name[len(prefix):]
                        if not rel:  # directory entry
                            break
                        try:
                            zip_seeds[rel] = zf.read(name).decode("utf-8")
                        except Exception as exc:  # noqa: BLE001
                            _log(f"  ⚠  Could not read zip seed {rel}: {exc}")
                        break
    except (OSError, zipfile.BadZipFile) as exc:
        _log(f"  ⚠  Could not read seeds from zip: {exc}")
        return []

    # ── Diff ──────────────────────────────────────────────────────────────────
    results: list[tuple[str, str, str]] = []
    for filename in sorted(set(disk_seeds) | set(zip_seeds)):
        old_text = disk_seeds.get(filename, "")
        new_text = zip_seeds.get(filename, "")
        if old_text == new_text:
            continue
        if not old_text:
            status = "added"
            from_label, to_label = "/dev/null", f"b/{filename}"
        elif not new_text:
            status = "removed"
            from_label, to_label = f"a/{filename}", "/dev/null"
        else:
            status = "modified"
            from_label, to_label = f"a/{filename}", f"b/{filename}"
        diff_lines = list(difflib.unified_diff(
            old_text.splitlines(keepends=True),
            new_text.splitlines(keepends=True),
            fromfile=from_label,
            tofile=to_label,
        ))
        # Keep adjacent additions and deletions separate when a source lacks a final LF.
        diff_text = "".join(line if line.endswith("\n") else line + "\n\\ No newline at end of file\n"
                            for line in diff_lines)
        results.append((filename, status, diff_text))
    return results


# ── Framework version transition detection (1p3dk / 1p3ho) ──────────────────
#
# Operator-visible logging of any framework version constant change at upgrade
# time. The indexer's `build_index` auto-escalate handles chunker/walker
# mismatches via full rebuild. The graph layer is materialized DURING the upgrade
# by Phase 4b (`phase_index_update` runs `setup_index --graph-only` as a fresh
# subprocess): opening the per-file graph state store calls
# `GraphStateStore.ensure_current()`, which resets the store and forces a
# full-corpus re-extraction whenever the pack's `GRAPH_BUILDER_VERSION` differs
# from the persisted one — independent of `--full`. The in-process first-query
# rebuild (`graph_query._ensure_graph_builder_current`) is only a SAFETY NET for
# when Phase 4b is skipped; note it can DOWNGRADE the graph if an already-running
# MCP server holds the pre-upgrade extractor in memory (hence the mandatory
# post-upgrade `wf_reload_mcp`/restart — see the upgrade prompt). This module's
# job is to surface those transitions in the upgrade log so operators see what
# changed, then trust Phase 4b / the graph layer to do the right thing.

_VERSION_CONSTANT_RE_TEMPLATE = (
    r'^{name}\s*=\s*["\']([^"\']+)["\']'
)


def _read_version_constant(file_path: Path, constant_name: str) -> str:
    """Read a top-level `CONSTANT = "value"` declaration from a Python file
    via regex (no import — avoids stale sys.modules / cwd issues during
    upgrade). Returns empty string when file or constant is missing.
    """
    if not file_path.is_file():
        return ""
    try:
        text = file_path.read_text(encoding="utf-8")
    except OSError:
        return ""
    pattern = _re.compile(
        _VERSION_CONSTANT_RE_TEMPLATE.format(name=constant_name),
        _re.MULTILINE,
    )
    m = pattern.search(text)
    return m.group(1) if m else ""


def _read_index_build_meta(root: Path) -> dict:
    """1sed6 (review-hardened): build-state read is STORE-ONLY — a legacy
    ``meta.json`` is never read, not even for version comparison. An absent or
    empty store returns {} = UNKNOWN, and every caller treats unknown as
    stale/needs-convergence, so a pre-1sed6 consumer converges by
    reconstruction (empty layer state → one re-chunk pass with vector reuse)
    rather than letting stale JSON claims skip required work. Bounded read —
    summary scalars only, no per-file rows."""
    index_dir = root / ".wavefoundry" / "index"
    try:
        import importlib.util as _ilu
        _spec = _ilu.spec_from_file_location(
            "index_state_store", SCRIPTS_DIR / "index_state_store.py"
        )
        _mod = _ilu.module_from_spec(_spec)
        _spec.loader.exec_module(_mod)
        summary = _mod.read_build_summary(index_dir)
        return summary if isinstance(summary, dict) else {}
    except Exception:
        return {}


# Backwards-compatible name (1p3ho v1 callers; kept for the existing test surface).
def _snapshot_pre_extract_chunker_versions(root: Path) -> dict[str, str]:
    """Read the consumer's pre-existing per-layer ``chunker_versions`` from
    the index-state store (1sed6: store-only — a legacy meta.json is never
    read). Empty dict when the store is absent/unreadable = unknown, which
    every caller treats as needing convergence."""
    data = _read_index_build_meta(root)
    if not data:
        return {}
    versions = data.get("chunker_versions")
    if isinstance(versions, dict):
        return {k: str(v) for k, v in versions.items() if isinstance(v, (str, int))}
    legacy = data.get("chunker_version")
    if isinstance(legacy, (str, int)) and str(legacy).strip():
        return {"docs": str(legacy), "code": str(legacy)}
    return {}


def _read_chunker_version_from_pack(root: Path) -> str:
    """Read CHUNKER_VERSION from the extracted pack's chunker.py."""
    return _read_version_constant(
        root / ".wavefoundry" / "framework" / "scripts" / "chunker.py",
        "CHUNKER_VERSION",
    )


def _read_walker_version_from_pack(root: Path) -> str:
    """Read WALKER_VERSION from the extracted pack's indexer.py."""
    return _read_version_constant(
        root / ".wavefoundry" / "framework" / "scripts" / "indexer.py",
        "WALKER_VERSION",
    )


def _read_graph_builder_version_from_pack(root: Path) -> str:
    """Read GRAPH_BUILDER_VERSION from the extracted pack's graph_indexer.py."""
    return _read_version_constant(
        root / ".wavefoundry" / "framework" / "scripts" / "graph_indexer.py",
        "GRAPH_BUILDER_VERSION",
    )


# Read through the tool venv: the shared index database may be opened ONLY by
# the pinned native runtime (the single-binding rule), and this module is
# deliberately stdlib-only and import-light. Same pattern as
# `_verify_storage_publication`. The probe imports the INSTALLED framework's
# own graph module, so a pre-rename install reads its own old state layout.
# Change 1zyv1: the flag comes first so no ``__pycache__`` lands beside those
# sources; an install that predates ``bytecode_cache`` simply stays uncached.
_GRAPH_BUILDER_PROBE = (
    "import sys, pathlib\n"
    "sys.dont_write_bytecode = True\n"
    "sys.path.insert(0, sys.argv[1])\n"
    "try:\n"
    "    import bytecode_cache\n"
    "    bytecode_cache.configure(read_only=True)\n"
    "except ImportError:\n"
    "    pass\n"
    "import graph_indexer\n"
    "sys.stdout.write(graph_indexer.read_state_builder_version("
    "pathlib.Path(sys.argv[2]) / '.wavefoundry' / 'index'))"
)


def _read_installed_graph_builder_version(root: Path) -> str:
    """Read the INSTALLED (pre-extract) project graph builder version.

    Wave 1xny6: the graph state moved into the shared index database
    (``meta``, key ``graph:builder_version``), bound to the published graph
    generation. Only the pinned native runtime may open that file, so this
    stdlib-only module reads the canonical resident probe
    (``graph_indexer.read_state_builder_version``) through a tool-venv
    subprocess instead of opening the database itself.

    Returns ``""`` when the tool venv is absent, when the state is absent or
    unreadable, or when the probe fails for any reason — FAIL-SAFE: the
    upgrade must never abort because this operator-log version probe could not
    read state (matches ``read_state_builder_version``'s own contract).
    """
    # An absent tool venv is a fail-safe empty through the spawn failure below;
    # no separate existence guard, which would be unpinnable duplication.
    python = venv_bootstrap.tool_venv_python()
    try:
        # Wave 1z8tr: a timeout ends the probe's whole process tree.
        probe = subprocess_util.run_with_tree_kill(
            [str(python), "-B", "-c", _GRAPH_BUILDER_PROBE, str(SCRIPTS_DIR), str(root)],
            cwd=str(root), check=False, capture_output=True, text=True, timeout=300,
            env=subprocess_util.utf8_child_env({
                **{k: v for k, v in os.environ.items() if k != "PYTHONPYCACHEPREFIX"},
                "PYTHONDONTWRITEBYTECODE": "1",
            }),
        )
    except (OSError, ValueError, subprocess.SubprocessError):
        return ""
    if probe.returncode != 0 or not isinstance(probe.stdout, str):
        return ""
    return probe.stdout.strip()


# The archive retains this entry for fresh-install discovery. Upgrades never
# materialize it: process-local cleanup ownership cannot survive a restart.
_ROOT_BOOTSTRAP_FILENAME = "install-wavefoundry.md"


# Wave 1u0cc: the combined release zip also carries the zipapp bridge-runner members at the zip root
# (payload/*, __main__.py, upgrade_bridge_bootstrap.py, subprocess_util.py — build_pack.py appends
# them to the feature zip). Extracting them would leave multi-MB installer debris at the target
# project root and could overwrite a project's own same-named files, so extraction is allowlisted to
# the feature members only. These constants MIRROR upgrade_bundle.FEATURE_MEMBER_PREFIX /
# FEATURE_ROOT_MEMBERS — they cannot be imported here because extraction replaces framework code
# mid-upgrade and this runner may execute from the pre-upgrade tree; a test pins them equal.
_EXTRACT_MEMBER_PREFIX = ".wavefoundry/"
_EXTRACT_ROOT_MEMBERS = frozenset({_ROOT_BOOTSTRAP_FILENAME})


def _extract_feature_members(zf: "zipfile.ZipFile", root: Path) -> int:
    """Extract framework members, withholding the fresh-install root bootstrap.

    Archive layout constants still include the bootstrap for package validation;
    upgrade selection excludes it even when no project file exists. Unexpected
    root members and zipapp runner payloads are never written.
    """
    allowed = [
        name
        for name in zf.namelist()
        if name.startswith(_EXTRACT_MEMBER_PREFIX) or name in _EXTRACT_ROOT_MEMBERS
        if name != _ROOT_BOOTSTRAP_FILENAME
    ]
    skipped = len(zf.namelist()) - len(allowed)
    zf.extractall(str(root), members=allowed)
    return skipped


def _withheld_member_names(zf: "zipfile.ZipFile") -> list[str]:
    """The members ``_extract_feature_members`` withholds, in archive order."""
    return [
        name
        for name in zf.namelist()
        if not (name.startswith(_EXTRACT_MEMBER_PREFIX) or name in _EXTRACT_ROOT_MEMBERS)
        or name == _ROOT_BOOTSTRAP_FILENAME
    ]


def _describe_withheld_members(names: list[str], limit: int = 10) -> str:
    shown = ", ".join(names[:limit])
    rest = len(names) - limit
    return f"{shown}, and {rest} more" if rest > 0 else shown


def _snapshot_pre_extract_versions(root: Path) -> dict[str, str]:
    """Snapshot all relevant framework version constants from the consumer's
    pre-existing index/graph state files. Returns a flat dict with keys
    `chunker_docs`, `chunker_code`, `walker`, `graph_builder` (any subset
    when the corresponding state isn't present)."""
    out: dict[str, str] = {}
    # Chunker + walker live in the index-state store's build snapshot
    chunker_versions = _snapshot_pre_extract_chunker_versions(root)
    if "docs" in chunker_versions:
        out["chunker_docs"] = chunker_versions["docs"]
    if "code" in chunker_versions:
        out["chunker_code"] = chunker_versions["code"]
    _bm = _read_index_build_meta(root)
    walker = _bm.get("walker_version")
    if isinstance(walker, (str, int)) and str(walker).strip():
        out["walker"] = str(walker)
    # Wave 1rvfx: graph builder version lives in the INSTALLED project graph state
    # (.wavefoundry/index/graph/), read via _read_installed_graph_builder_version. The old read pointed
    # at the retired framework-graph layer's dead path, so this transition never fired in production.
    gb = _read_installed_graph_builder_version(root)
    if gb:
        out["graph_builder"] = gb
    return out


def _detect_chunker_version_bump(
    pre_extract: dict[str, str], new_version: str,
) -> tuple[bool, tuple[str, str] | None]:
    """Backwards-compat helper: returns (bumped, transition) for chunker only.
    Used by existing 1p3ho v1 tests. New code should use
    `_detect_version_transitions` which covers all three constants."""
    if not pre_extract or not new_version:
        return False, None
    old_docs = pre_extract.get("docs", "")
    old_code = pre_extract.get("code", "")
    diff = (old_docs and old_docs != new_version) or (old_code and old_code != new_version)
    if not diff:
        return False, None
    old_for_display = old_docs or old_code or next(iter(pre_extract.values()), "")
    return True, (old_for_display, new_version)


def _detect_version_transitions(
    pre_extract: dict[str, str], root: Path,
) -> list[tuple[str, str, str]]:
    """Compare pre-extract snapshot against the just-extracted pack's version
    constants. Returns a list of `(constant_name, old, new)` for each
    transition detected. Empty list when nothing changed or no baseline."""
    transitions: list[tuple[str, str, str]] = []
    if not pre_extract:
        return transitions
    # Chunker (per-layer)
    new_chunker = _read_chunker_version_from_pack(root)
    if new_chunker:
        for layer in ("docs", "code"):
            old = pre_extract.get(f"chunker_{layer}", "")
            if old and old != new_chunker:
                transitions.append((f"CHUNKER_VERSION ({layer} index)", old, new_chunker))
    # Walker
    new_walker = _read_walker_version_from_pack(root)
    if new_walker:
        old = pre_extract.get("walker", "")
        if old and old != new_walker:
            transitions.append(("WALKER_VERSION", old, new_walker))
    # Graph builder
    new_graph = _read_graph_builder_version_from_pack(root)
    if new_graph:
        old = pre_extract.get("graph_builder", "")
        if old and old != new_graph:
            transitions.append(("GRAPH_BUILDER_VERSION", old, new_graph))
    return transitions


def _verify_chunker_rebuild_succeeded(root: Path) -> bool:
    """After Phase 4 ran, verify the docs index reflects the new chunker
    version. Backwards-compat helper retained for the existing test surface;
    no longer load-bearing in the upgrade flow (operator's direction: trust
    the indexer, just log)."""
    data = _read_index_build_meta(root)
    if not data:
        return True
    stored = data.get("chunker_versions") or {}
    if not isinstance(stored, dict) or "docs" not in stored:
        return True
    new_version = _read_chunker_version_from_pack(root)
    if not new_version:
        return True
    return str(stored.get("docs", "")) == new_version


# ── Extension hook model (12r1y) ─────────────────────────────────────────────

# Current-run preview facts only; durable replay belongs to the upgrade lock.
_LIFECYCLE_BASELINE_PLAN_FINDINGS: dict[tuple[str, str], list[dict]] = {}


class UpgradeContext:
    """Context passed to every extension hook function.

    Hooks can inspect ``from_version`` and ``to_version`` to self-select.
    Use ``_to_version()`` from ``check_version`` for version-aware comparison
    (handles both semver and legacy date strings):

        from check_version import _to_version
        from packaging.version import Version

        def pre_surface_rendering(ctx):
            if ctx.from_version and _to_version(ctx.from_version) < Version("1.0.0"):
                # migration only needed when upgrading from before v1.0.0
                ...
    """

    def __init__(
        self,
        root: Path,
        from_version: str | None,
        to_version: str | None,
        zip_path: Path | None,
        yes: bool,
        dry_run: bool = False,
    ) -> None:
        self.root = root
        self.from_version = from_version
        self.to_version = to_version
        self.zip_path = zip_path
        self.yes = yes
        # Incoming hooks use this explicit ABI. Supported-floor runners do not
        # define it, which lets a protocol-2 feature pack refuse them before
        # extraction through ``post_preflight``.
        self.runner_protocol = 2
        self.index_guard_coordinator_capability = 1
        self.index_published = None  # Populated only from the observed phase result.
        # Storage-conversion protocol. 2 declares that this coordinator can run
        # the schema-8 kind in-process; 1 (or an older context that defines
        # nothing) receives the restart handoff and the installed CLI resumes
        # it. `runner_protocol` and the packaged `minimum_runner_protocol` stay
        # 2, so this bump needs no bridge release.
        self.storage_migration_protocol = 2
        # Wave 1p3b9 (1p3b6): when True, post_extract migrations call their
        # `_preview_*` variants (zero filesystem mutations) and write a
        # preview-log instead of the action log. Propagated from the upgrade
        # orchestrator's --dry-run flag.
        self.dry_run = dry_run
        self.lifecycle_baseline_findings = _LIFECYCLE_BASELINE_PLAN_FINDINGS.get((str(root), str(zip_path)))
        self.lifecycle_baseline_reported = self.lifecycle_baseline_findings is not None
        # Wave 1p3dk / 1p3ho: chunker-version transition tracking. Populated
        # before extract (pre_extract_chunker_versions) and after extract
        # (chunker_version_bumped, chunker_version_transition) so Phase 4 can
        # route to phase_index_rebuild instead of phase_index_update when the
        # consumer's existing index was built with an older CHUNKER_VERSION.
        # Closes the field failure mode where 1.5.0's chunker bump
        # didn't trigger a rebuild because the auto-escalate in build_index
        # was silent (no operator-visible decision) and unverified.
        self.pre_extract_chunker_versions: dict[str, str] = {}
        self.chunker_version_bumped: bool = False
        self.chunker_version_transition: tuple[str, str] | None = None

    def __repr__(self) -> str:
        return (
            f"UpgradeContext(from={self.from_version!r}, to={self.to_version!r}, "
            f"root={str(self.root)!r}, dry_run={self.dry_run!r})"
        )


def _load_extension_module(zip_path: Path | None) -> types.ModuleType | None:
    """Load ``upgrade_extensions.py`` from inside the zip without extracting it.

    The extension module is read from the *new* pack before any files are
    written to disk, so its ``pre_extract`` hook fires at the right time.

    Returns the loaded module, or ``None`` when:
    - no zip is provided (upgrading from current tree)
    - the zip contains no extension module
    - loading fails (logged as a warning — never fatal)
    """
    if zip_path is None:
        return None

    frozen_archive = None
    if zip_path.name == "index-guard-feature.zip":
        import io
        import upgrade_lib
        import upgrade_extensions
        recovery_root = zip_path.parents[3]
        lock = upgrade_lib.read_upgrade_lock(recovery_root)
        if isinstance(lock, dict) and isinstance(lock.get("index_guard_handoff"), dict) and "durable_pack" in lock["index_guard_handoff"]:
            proven = upgrade_extensions.validate_index_guard_durable_pack(recovery_root, lock)
            data, _opened, _resolved = upgrade_extensions._read_guard_pack(recovery_root, proven, upgrade_extensions._guard_contained_helper())
            if hashlib.sha256(data).hexdigest() != lock["index_guard_handoff"]["durable_pack"]["sha256"]:
                raise ValueError("index_guard_durable_pack_invalid: changed bytes before extension loading")
            frozen_archive = io.BytesIO(data)

    CANDIDATES = (
        ".wavefoundry/framework/scripts/upgrade_extensions.py",
        "framework/scripts/upgrade_extensions.py",
    )

    try:
        with zipfile.ZipFile(frozen_archive if frozen_archive is not None else zip_path, "r") as zf:
            names = set(zf.namelist())
            for candidate in CANDIDATES:
                if candidate not in names:
                    continue
                source = zf.read(candidate).decode("utf-8")
                mod = types.ModuleType("upgrade_extensions")
                mod.__file__ = candidate
                try:
                    exec(compile(source, candidate, "exec"), mod.__dict__)
                except SyntaxError as exc:
                    _log(f"  ⚠  upgrade_extensions.py syntax error — skipping: {exc}")
                    return None
                except Exception as exc:  # noqa: BLE001
                    _log(f"  ⚠  upgrade_extensions.py load error — skipping: {exc}")
                    return None
                _log(f"  Extension module loaded from zip ({candidate}).")
                return mod
    except (OSError, zipfile.BadZipFile) as exc:
        _log(f"  ⚠  Could not open zip to load upgrade_extensions: {exc}")
    return None


def _run_hook(
    name: str,
    ctx: UpgradeContext,
    ext_mod: types.ModuleType | None,
) -> None:
    """Run a named hook through both the extension module and convention scripts.

    Layers are called in order — extension module first, convention script second.
    Both always run for a given hook name (additive, not exclusive).

    Hook names use underscores (``pre_surface_rendering``); convention script
    filenames use dashes (``pre-surface-rendering``).

    A hook failure (exception or non-zero exit) calls ``sys.exit(3)``.
    """
    # 1. Extension module hook
    if ext_mod is not None:
        hook_fn = getattr(ext_mod, name, None)
        if callable(hook_fn):
            try:
                hook_fn(ctx)
            except SystemExit:
                raise
            except Exception as exc:  # noqa: BLE001
                _err(f"Extension hook '{name}' raised: {exc}")
                sys.exit(3)

    # 2. Convention script: .wavefoundry/hooks/<name-with-dashes>
    script_name = name.replace("_", "-")
    hooks_dir = ctx.root / ".wavefoundry" / "hooks"
    # Wave 1p9hm: resolve the convention hook in an OS-aware way. On POSIX an extensionless executable
    # is run directly — os.access(X_OK) is meaningful there. On Windows os.access(X_OK) is a no-op
    # (True for any file) and an extensionless file cannot be spawned by path — the resulting OSError
    # previously escaped the TimeoutExpired-only except and crashed the upgrade. So on Windows prefer an
    # explicit `<name>.py` (run via the interpreter) or `<name>.cmd`/`.bat` (self-executable by
    # extension), and skip a bare extensionless hook with a warning rather than crashing.
    hook_cmd: list[str] | None = None
    if os.name == "nt":
        py_hook = hooks_dir / f"{script_name}.py"
        ext_hook = next(
            (hooks_dir / f"{script_name}{suffix}" for suffix in (".cmd", ".bat")
             if (hooks_dir / f"{script_name}{suffix}").exists()),
            None,
        )
        if py_hook.exists():
            hook_cmd = [_preferred_python(), str(py_hook)]
        elif ext_hook is not None:
            # Run the batch hook through `cmd /c` — isolated_run calls subprocess.run WITHOUT
            # shell=True, and Windows CreateProcess cannot launch a .cmd/.bat by path (it raises
            # WinError 193, which would escape the TimeoutExpired-only except and crash the upgrade —
            # the very crash class this branch exists to prevent).
            hook_cmd = ["cmd", "/c", str(ext_hook)]
        elif (hooks_dir / script_name).exists():
            _log(
                f"  Skipping convention hook '{script_name}': on Windows a hook needs a runnable "
                f"extension — add {script_name}.py or {script_name}.cmd."
            )
    else:
        hook_path = hooks_dir / script_name
        if hook_path.exists() and os.access(str(hook_path), os.X_OK):
            hook_cmd = [str(hook_path)]

    if hook_cmd is not None:
        env = {
            **os.environ,
            "WF_FROM_VERSION": ctx.from_version or "",
            "WF_TO_VERSION": ctx.to_version or "",
            "WF_ROOT": str(ctx.root),
            "WF_YES": "1" if ctx.yes else "0",
        }
        try:
            # Wave 1z8tr: a hook is an arbitrary command; a timeout ends its whole tree.
            result = subprocess_util.run_with_tree_kill(
                hook_cmd, env=env, cwd=str(ctx.root),
                check=False, timeout=_HOOK_TIMEOUT_S,
            )
        except subprocess.TimeoutExpired:
            _err(
                f"Convention hook '{script_name}' timed out after "
                f"{_HOOK_TIMEOUT_S}s — aborting upgrade."
            )
            sys.exit(3)
        if result.returncode != 0:
            _err(
                f"Convention hook '{script_name}' exited {result.returncode} "
                "— aborting upgrade."
            )
            sys.exit(3)


# All known hook names in call order — used by dry-run to inventory convention hooks.
HOOK_NAMES = [
    "post_preflight",
    "pre_extract", "post_extract",
    "pre_surface_rendering", "post_surface_rendering",
    "pre_pruning", "post_pruning",
    "pre_docs_gate", "post_docs_gate",
    "pre_index_rebuild", "post_index_rebuild",
    "pre_cleanup", "post_cleanup",
]

# Convention hook subprocess timeout in seconds.
_HOOK_TIMEOUT_S = 300  # 5 minutes


def _is_interactive() -> bool:
    return sys.stdin.isatty()


def _confirm_proceed(yes: bool) -> bool:
    if yes or not _is_interactive():
        return True
    try:
        answer = input("Proceed? [y/N] ").strip().lower()
        return answer in ("y", "yes")
    except (EOFError, KeyboardInterrupt):
        return False


def _run_upgrade_child(cmd, root: Path, phase: str, **kwargs):
    import child_tee
    result = child_tee.run(cmd, root=root, phase=phase, **kwargs)
    tail = getattr(result, "tail", "")
    if result.returncode and isinstance(tail, str) and tail:
        _log("  Child failure tail (stream order is best-effort):\n" + tail)
    return result


def _auto_cleanup_ready(root: Path, opted_out: bool) -> bool:
    """Require an observed index publication and a checkpoint owned by cleanup."""
    if opted_out or "WAVEFOUNDRY_STORAGE_OLD_MCP_PID" in os.environ:
        return False
    import sqlite_storage_migration as migration
    import upgrade_lib

    lock = upgrade_lib.read_upgrade_lock(root)
    if (not isinstance(lock, dict) or not lock.get("index_rebuilt_at") or lock.get("failed_phase")
            or lock.get("action_required") or lock.get("index_publication_failed")
            or lock.get("dependency_provisioning_failed") or lock.get("current_phase") != "index_complete"):
        return False
    if "index_guard_handoff" in lock:
        import upgrade_extensions
        guard = lock["index_guard_handoff"]
        try:
            upgrade_extensions._validate_index_guard_handoff(root, lock, guard)
        except (OSError, ValueError, TypeError) as exc:
            _err(f"Could not verify the index guard for automatic cleanup: {exc}")
            return False
        if "action" in guard or "terminal_cleanup" in guard:
            return False
        if guard["required"]:
            if guard.get("hosts_stopped_confirmed") is not True:
                return False
        else:
            # Pre-extract records capability even when no stop is required.
            # The recovery selector treats a present guard as a handoff.
            lock = {key: value for key, value in lock.items() if key != "index_guard_handoff"}
    if migration._checkpoint_resume_flag(lock) != "--cleanup":
        return False
    try:
        receipt = migration.read_receipt(root / ".wavefoundry/index")
    except (OSError, migration.MigrationRequired) as exc:
        _err(f"Could not verify storage readiness for automatic cleanup: {exc}")
        return False
    return receipt is None or receipt["state"] in migration.READABLE_STATES


def _run_auto_cleanup(root: Path) -> int:
    """The installed child owns the terminal summary and appends to the same log."""
    import setup_commands
    import upgrade_lib

    # Gate resume has already closed its log. Append these primary facts on
    # both paths before handing the same log and terminal sentinel to cleanup.
    _open_log(root, mode="a")
    checkpoint = upgrade_lib.read_upgrade_lock(root) or {}
    _log("Primary upgrade complete.")
    recorded_zip = checkpoint.get("zip_path")
    _emit_primary_summary_via_delegate_or_fallback(
        root, checkpoint.get("from_version"), checkpoint.get("to_version"),
        Path(recorded_zip) if recorded_zip else None, checkpoint.get("pruned_count") or 0,
        review_sidecar_cleanup=checkpoint.get("review_sidecar_cleanup"),
        index_published=True, terminal=False,
    )
    _log("Index publication succeeded. Running cleanup.")
    _close_log()
    runner = root / ".wavefoundry/framework/scripts/upgrade_wavefoundry.py"
    argv = [_preferred_python(), str(runner), "--root", str(root), "--cleanup", "--yes"]
    try:
        status = _run_upgrade_child(argv, root, "cleanup", cwd=str(root)).returncode
    except OSError as exc:
        _err(f"Could not start cleanup: {exc}")
        status = 1
    if status or os.path.lexists(upgrade_lib.upgrade_lock_path(root)):
        lock = upgrade_lib.read_upgrade_lock(root) or {}
        phase = lock.get("failed_phase") or lock.get("current_phase") or "unavailable"
        _err(f"Cleanup did not finish. Retained checkpoint phase: {phase}. "
             f"Inspect wf_upgrade_status and retry: {setup_commands.format_command(argv)}")
        return status or 1
    return 0


def _child_failure(message: str, result) -> str:
    tail = getattr(result, "tail", "")
    return message + ("\n" + tail if isinstance(tail, str) and tail else "")


def _run(cmd: list[str], root: Path, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess_util.isolated_run(cmd, cwd=str(root), check=check)


# ── Dry-run (--dry-run / -n) ──────────────────────────────────────────────────

_EXTENSION_PREVIEW_LOG = ".wavefoundry/logs/upgrade-extension-module.preview.log"


def _read_extension_source(zip_path: Path | None) -> tuple[str, bytes] | None:
    """Return ``(zip_entry_path, source_code)`` from the zip without executing.

    Returns ``None`` when the zip is absent, unreadable, or contains no
    ``upgrade_extensions.py``.  The source is returned as-is so callers can
    display or analyse it before the real upgrade runs.
    """
    if zip_path is None:
        return None
    candidates = (
        ".wavefoundry/framework/scripts/upgrade_extensions.py",
        "framework/scripts/upgrade_extensions.py",
    )
    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            names = set(zf.namelist())
            for candidate in candidates:
                if candidate in names:
                    return candidate, zf.read(candidate)
    except (OSError, zipfile.BadZipFile):
        pass
    return None


def _write_upgrade_review_log(root: Path, rel: str, data: bytes) -> None:
    """Write complete bytes through the same contained, identity-checked path for each log."""
    import contained_files

    target = root / rel
    try:
        info = target.lstat()
        identity = (info.st_dev, info.st_ino)
    except FileNotFoundError:
        identity = None
    contained_files.write_contained_bytes(root, target, data, no_links=True,
                                          expected_identity=identity)


def _ensure_scripts_on_path() -> None:
    """Ensure SCRIPTS_DIR is importable so upgrade_lib and check_version can be imported.

    ``main()`` inserts SCRIPTS_DIR into sys.path before dispatching to phases.
    Phase functions that are called directly (e.g. from tests or dry-run) call
    this guard themselves so they are not coupled to the main() entry point.
    """
    if str(SCRIPTS_DIR) not in sys.path:
        sys.path.insert(0, str(SCRIPTS_DIR))


def _check_investigator_upgrade(root: Path) -> bool:
    from render_agent_surfaces import check_investigator_surfaces

    try:
        notices = []
        paths = check_investigator_surfaces(root, notices=notices)
    except (OSError, ValueError, RuntimeError) as exc:
        _err(str(exc))
        return False
    if paths:
        _log("Investigator migration checked: " + ", ".join(paths))
    for notice in notices:
        _log("Investigator migration: " + notice)
    return True


def _check_installed_review_plan_prompt(root: Path) -> None:
    # A legacy installed tree may lack this helper; incoming post_preflight is
    # the early-detection authority for that supported old-code window.
    try:
        import review_plan_prompt_check
    except ImportError:
        return
    result = review_plan_prompt_check.check_review_plan_prompt(root)
    if result["blocked"]:
        _err(result["message"])
        raise SystemExit(3)


def _check_project_scan_rules(root: Path, zip_path: Path | None) -> bool:
    """Refuse incompatible incoming rules before the framework is published."""
    from scanner_upgrade import inspect_project_rules, public_issue, MAX_ISSUES
    result = inspect_project_rules(root, zip_path)
    if result["status"] in {"compatible", "not_applicable"}:
        return True
    if result["status"] == "incomplete":
        _err("scan_rules_validation_incomplete: the incoming scanner could not complete validation.")
        recovery = ("Check that the verified package and Python runtime are available and the project "
                    "rules are readable and stable, then retry the same upgrade.")
    else:
        _err("scan_rules_incompatible: incoming scanner validation is unsupported.")
        recovery = ("Review docs/scan-rules.toml against the incoming Python scanner profile. "
                    "Convert unsupported fields or filter syntax explicitly, then retry the same upgrade. "
                    "No rule has been rewritten or discarded.")
    for issue in result.get("issues", [])[:MAX_ISSUES]:
        try:
            diagnostic = public_issue(issue)
        except ValueError:
            continue
        _err("  " + diagnostic["code"])
    _err(recovery)
    return False


def _docs_resume_command(platform_name: str | None = None) -> str:
    windows = (platform_name or os.name) == "nt"
    launcher = r".\.wavefoundry\bin\wf.cmd" if windows else "./.wavefoundry/bin/wf"
    return f"{launcher} upgrade --resume-after-gate (MCP: wf_upgrade(phase='resume_after_gate'))"


def phase_dry_run(root: Path, *, explicit_pack: Path | None = None,
                  confirm_hosts_stopped: bool = False) -> int:
    """Report retained state, or preview the selected pack without applying it.

    Intended for agent-side safety review before committing to the real upgrade:
    the agent can inspect full seed diffs and exact extension bytes in named logs.
    The inventory prints the extension entry name, line count and SHA-256, plus
    project convention hook scripts.

    Wave 200ey (200ev): the incoming pack's migration preview may write
    ``*.preview.log`` files under ``.wavefoundry/logs/``; the final
    human-readable line and the summary's ``preview_logs`` name each one this
    run wrote, repository-relative.

    Exit codes: 0, 3 for refusal, or 5 for a retained continuation.
    """
    _ensure_scripts_on_path()
    _log("\n── Dry Run ── (no changes will be made) ─────────────────────────────────")

    retained = _report_pending_upgrade(root, explicit_pack=explicit_pack,
                                       confirm_hosts_stopped=confirm_hosts_stopped)
    if retained is not None:
        return retained

    preview_limits = (
        "This preview checks the command table with the running renderer. "
        "It cannot verify write access or rules from a different renderer. "
        "Apply checks the table again before extraction."
    )
    _log(preview_limits)
    _check_installed_review_plan_prompt(root)
    if not _check_investigator_upgrade(root):
        return 3

    # Dashboard
    dash_running, dash_pid, dash_url = _detect_dashboard(root)
    if dash_running:
        _log(f"⚠  Dashboard is running (pid={dash_pid}, url={dash_url}) — would pause during upgrade.")

    # Versions
    from_version = _read_installed_revision(root)
    zip_path = explicit_pack.resolve() if explicit_pack is not None else _find_zip(root)
    if explicit_pack is not None and not zip_path.is_file():
        _err(f"Explicit pack does not exist: {zip_path}")
        return 3
    if zip_path:
        to_version = _read_zip_version(zip_path) or "unknown"
    else:
        to_version = _read_pack_version(root) or "unknown"

    if not _check_project_scan_rules(root, zip_path):
        return 3

    # Version direction (advisory)
    from check_version import compare_versions
    if from_version and to_version and to_version != "unknown":
        direction = compare_versions(to_version, from_version)
        if direction == "downgrade":
            _log(
                f"⚠  WOULD ABORT: pack downgrade detected "
                f"(installed={from_version}, pack={to_version})."
            )

    # Change plan
    prompt_files = _detect_prompt_files(root)
    seed_diffs = _compute_seed_diffs(root, zip_path) if zip_path else None
    seed_preview_log = _print_change_plan(
        root=root,
        from_version=from_version,
        to_version=to_version,
        zip_path=zip_path,
        dash_running=dash_running,
        prompt_files=prompt_files,
        seed_diffs=seed_diffs,
        dry_run=True,
    )

    # ── Hook inventory ────────────────────────────────────────────────────────
    _log("── Hook Inventory ──────────────────────────────────────────────────────")

    extension_log = None
    ext_entry = _read_extension_source(zip_path)
    if zip_path is None:
        _log("\nExtension module:   n/a (no zip)")
    elif ext_entry is None:
        _log("\nExtension module:   none (upgrade_extensions.py not in zip)")
    else:
        candidate, source = ext_entry
        digest = hashlib.sha256(source).hexdigest()
        _log(f"\nExtension module:   {candidate} (lines: {len(source.splitlines())}, SHA-256 {digest})")
        try:
            _write_upgrade_review_log(root, _EXTENSION_PREVIEW_LOG, source)
        except (OSError, ValueError) as exc:
            _log(f"  Warning: preview log unavailable ({type(exc).__name__}); inspect {candidate} in the pack.")
        else:
            extension_log = _EXTENSION_PREVIEW_LOG
            _log(f"  Full extension module: {extension_log}")

    # Convention hooks
    hooks_dir = root / ".wavefoundry" / "hooks"
    found: list[tuple[str, Path]] = []
    for hook_name in HOOK_NAMES:
        script_name = hook_name.replace("_", "-")
        hook_path = hooks_dir / script_name
        if hook_path.exists():
            found.append((script_name, hook_path))

    if not found:
        _log("\nConvention hooks:   none (.wavefoundry/hooks/<name> scripts absent)")
    else:
        _log(f"\nConvention hooks:   {len(found)} found")
        for script_name, hook_path in found:
            _log(f"\n── Convention hook: {hook_path} ──")
            try:
                _log(hook_path.read_text(encoding="utf-8").rstrip())
            except OSError as exc:
                _log(f"  (could not read: {exc})")
            _log(f"── End {script_name} ──")

    # Wave 1p3b9 (1p3b6): migration preview. When the new pack's
    # upgrade_extensions.py defines `post_extract`, call it with
    # `dry_run=True` so its preview helpers fire without mutating state.
    # The preview log lands at `.wavefoundry/logs/upgrade-migration-1.5.0.preview.log`
    # with a distinct filename from the real-run log so a subsequent real
    # run's report does not shadow it. Operators can review the planned
    # actions before committing.
    model_bundle_path: Path | None = _matching_model_bundle(zip_path) if zip_path is not None else None
    if model_bundle_path is not None:
        os.environ["WAVEFOUNDRY_MODEL_BUNDLE"] = str(model_bundle_path)
        os.environ["WAVEFOUNDRY_MODEL_BUNDLE_MODEL_SET_VERSION"] = _model_set_version_from_pack(zip_path) or ""
        _log(f"  Matching offline model-set asset found: {model_bundle_path.name}")
    else:
        os.environ.pop("WAVEFOUNDRY_MODEL_BUNDLE", None)
        os.environ.pop("WAVEFOUNDRY_MODEL_BUNDLE_MODEL_SET_VERSION", None)
    # Wave 200ey (200ev): the preview logs this run wrote, found by an identity
    # snapshot around the incoming post_extract (any writer, old or new pack).
    preview_logs: list[str] = []
    docs_preflight = None
    if zip_path is not None:
        ext_module = _load_extension_module(zip_path)
        if ext_module is not None and hasattr(ext_module, "post_extract"):
            preview_ctx = UpgradeContext(
                root=root,
                from_version=from_version,
                to_version=to_version if to_version != "unknown" else None,
                zip_path=zip_path,
                yes=True,
                dry_run=True,
            )
            _log("\n── Migration preview (post_extract, dry_run=True) ──")
            # A protocol-1 ZIP preview must see the same docs rules as the
            # staged bridge, even if the old linter lacks --read-only.
            if not (root / ".wavefoundry/framework/UPGRADE-PROTOCOL.json").exists():
                import review_policy_upgrade
                try:
                    review_policy_upgrade.plan_review_policy_upgrade(root)
                except ValueError as exc:
                    _err(str(exc))
                    return 3
                preview_ctx.bridge_scripts = Path(__file__).resolve().parent
            identities_before = _preview_log_identities(root)
            try:
                ext_module.post_extract(preview_ctx)
            except Exception as exc:
                _log(f"  (preview failed: {exc})")
            docs_preflight = getattr(preview_ctx, "docs_preflight", None)
            preview_logs = [
                rel for rel in _preview_logs_written(identities_before, _preview_log_identities(root))
                if rel not in (seed_preview_log, _EXTENSION_PREVIEW_LOG)
            ]
            for rel in preview_logs:
                _log(f"  preview log: {rel}")
                try:
                    _log((root / rel).read_text(encoding="utf-8").rstrip())
                except OSError as exc:
                    _log(f"  (could not read preview log: {type(exc).__name__})")
            if not preview_logs:
                _log("  no planned actions (dry-run produced no preview log)")
            _log("── End migration preview ──")

    from render_platform_surfaces import codex_stop_guidance
    stop_review = codex_stop_guidance(root, preview=True)
    if stop_review:
        _log(stop_review["codex_stop_review"])
    retired_model_cleanup = _preview_retired_model_cleanup(to_version)
    _log("\n── End Dry Run ──────────────────────────────────────────────────────────")
    if seed_preview_log:
        preview_logs.append(seed_preview_log)
    if extension_log:
        preview_logs.append(extension_log)
    if preview_logs:
        outcome = f"No upgrade changes were made; wrote preview log(s) {', '.join(preview_logs)}."
    else:
        outcome = "No changes were made."
    if isinstance(docs_preflight, dict) and docs_preflight.get("verdict") == "would_be_refused":
        _log(outcome + " The upgrade would be refused. Repair the named documents and retry.")
    else:
        _log(outcome + " Run without --dry-run to execute the upgrade.")
    dry_summary = _build_upgrade_summary(
        root=root,
        from_version=from_version,
        to_version=to_version,
        zip_path=zip_path,
        pruned_count=0,
        ran_index_rebuild=False,
        failed_phase=None,
        reconciliation=[],
        lifecycle_baseline_drift=_LIFECYCLE_BASELINE_PLAN_FINDINGS.get((str(root), str(zip_path))),
        retired_model_cleanup=retired_model_cleanup,
    )
    dry_summary.update(stop_review)
    dry_summary[SUMMARY_SCHEMA_KEY] = SUMMARY_SCHEMA_VERSION
    # Wave 200ey (200ev): additive, dry-run only; the schema version stays 1.
    dry_summary["preview_logs"] = list(preview_logs)
    dry_summary["render_preview"] = preview_limits
    if isinstance(docs_preflight, dict):
        dry_summary["docs_preflight"] = docs_preflight
    _emit_summary_line(dry_summary)
    return 0


_PREVIEW_LOG_SUFFIX = ".preview.log"


def _preview_log_identities(root: Path) -> dict[str, tuple[int, int]]:
    """``{name: (st_mtime_ns, st_size)}`` of each ``*.preview.log`` under
    ``.wavefoundry/logs/``, from ``lstat`` (wave 200ey, change 200ev). An
    absent or unreadable folder is empty."""
    identities: dict[str, tuple[int, int]] = {}
    try:
        with os.scandir(root / ".wavefoundry" / "logs") as entries:
            for entry in entries:
                if not entry.name.endswith(_PREVIEW_LOG_SUFFIX):
                    continue
                try:
                    st = entry.stat(follow_symlinks=False)
                except OSError:
                    continue
                identities[entry.name] = (st.st_mtime_ns, st.st_size)
    except OSError:
        pass
    return identities


def _preview_logs_written(
    before: dict[str, tuple[int, int]], after: dict[str, tuple[int, int]]
) -> list[str]:
    """Repository-relative POSIX paths, sorted, of the preview logs that are
    new or whose identity changed between the two snapshots. A rewrite within
    one timestamp tick that keeps the size is the documented miss."""
    return sorted(
        f".wavefoundry/logs/{name}"
        for name, identity in after.items()
        if before.get(name) != identity
    )


# ── Phase 0 — Pre-flight ──────────────────────────────────────────────────────

def _clear_stale_upgrade_lock_for_preflight(root: Path, upgrade_lib: Any) -> None:
    """Clear ordinary stale locks, but retain failed dashboard restart intent."""
    import sqlite_storage_migration
    migration = sqlite_storage_migration.restore_checkpoint(root)
    if migration is not None and migration["state"] != "complete":
        return
    existing_lock = upgrade_lib.read_upgrade_lock(root)
    if existing_lock is None or not upgrade_lib.is_lock_stale(root):
        return
    if "index_guard_handoff" in existing_lock or (
        existing_lock.get("manifest_pack_sha256") and _read_old_manifest_snapshot(root) is not None
    ):
        return
    if (
        existing_lock.get("failed_phase")
        and existing_lock.get("dashboard_restart_pending")
    ):
        _log(
            "⚠  Failed upgrade lock detected (PID not running) — "
            "preserving dashboard restart intent for the recovery run."
        )
        return
    if isinstance(existing_lock.get("graph_builder_doc_claim_pre_extract"), str) and existing_lock.get(
        "graph_builder_doc_claim_pre_extract"
    ):
        _log(
            "⚠  Stale upgrade lock contains pre-extract reconciliation evidence — "
            "preserving it until the requested target is known."
        )
        return
    _log("⚠  Stale upgrade lock detected (PID not running) — clearing it.")
    upgrade_lib.remove_upgrade_lock(root)


def check_bridge_preflight(root: Path, feature: Path) -> None:
    """Run only read-only checks, using the staged bridge's linter and layout."""
    import review_policy_upgrade
    import upgrade_extensions

    _check_installed_review_plan_prompt(root)
    if not _check_investigator_upgrade(root) or not _check_project_scan_rules(root, feature):
        raise SystemExit(3)
    try:
        ctx = UpgradeContext(root, None, None, feature, True)
        upgrade_extensions._docs_preflight(ctx, scripts=Path(__file__).parent)
        review_policy_upgrade.plan_review_policy_upgrade(root)
    except (RuntimeError, ValueError, OSError) as exc:
        # The temporary feature archive is removed when the bridge exits.
        _err(str(exc).partition("\nRepair the documents, then retry")[0])
        raise SystemExit(3) from None


def phase_preflight(
    root: Path, yes: bool, *, explicit_pack: Path | None = None,
    retained_recovery: bool = False,
) -> tuple[str | None, str | None, Path | None]:
    """Run pre-flight checks, compute seed diffs, and print change plan.

    Returns (from_version, to_version, zip_path).
    Exits with code 3 on any blocking pre-flight failure.
    """
    import upgrade_lib

    _check_installed_review_plan_prompt(root)
    if not _check_investigator_upgrade(root):
        raise SystemExit(3)

    # Check for existing lock
    existing_lock = upgrade_lib.read_upgrade_lock(root)
    if existing_lock is not None:
        # Wave 1zrak: an uninspectable lock is neither a live nor a stale
        # upgrade; refuse with its own path-free cause and recovery. getattr:
        # an older cached upgrade_lib may lack the helper.
        unreadable_cause = getattr(upgrade_lib, "upgrade_lock_unreadable_cause", None)
        unreadable = unreadable_cause(root) if unreadable_cause and not existing_lock else None
        if unreadable is not None:
            _err(upgrade_lib.upgrade_lock_unreadable_message(unreadable))
            sys.exit(3)
        import sqlite_storage_migration
        receipt = sqlite_storage_migration.read_receipt(root / ".wavefoundry/index")
        restored_owner = bool(receipt and receipt["state"] != "complete"
                              and existing_lock.get("pid") == os.getpid()
                              and existing_lock.get("storage_migration_id") == receipt["migration_id"])
        if restored_owner:
            # main restored the receipt-owned fence before this preflight.
            # It belongs to this new coordinator, not a concurrent upgrade.
            pass
        elif upgrade_lib.is_lock_stale(root):
            _clear_stale_upgrade_lock_for_preflight(root, upgrade_lib)
        else:
            _err(
                "Upgrade already in progress (upgrade-in-progress.json exists and PID is running).\n"
                f"  Lock: {upgrade_lib.upgrade_lock_path(root)}\n"
                "  If the previous upgrade crashed, remove the lock manually:\n"
                f"    rm {upgrade_lib.upgrade_lock_path(root)}"
            )
            sys.exit(3)

    # Dashboard check
    dash_running, dash_pid, dash_url = _detect_dashboard(root)
    if dash_running:
        _log(f"⚠  Dashboard is running (pid={dash_pid}, url={dash_url}) — it will pause during upgrade.")

    # Installed revision
    from_version = _read_installed_revision(root)

    # Detect zip
    zip_path = explicit_pack.resolve() if explicit_pack is not None else _find_zip(root)
    if explicit_pack is not None and not zip_path.is_file():
        _err(f"upgrade_protocol_invalid: explicit pack does not exist: {zip_path}")
        sys.exit(3)
    if zip_path:
        try:
            import upgrade_protocol

            protocol_metadata = upgrade_protocol.validate_feature_pack(zip_path)
            compatibility = upgrade_protocol.runner_compatibility(
                upgrade_protocol.UPGRADE_PROTOCOL_VERSION, protocol_metadata
            )
            if compatibility != "compatible":
                raise upgrade_protocol.UpgradeProtocolError(
                    f"runner/pack protocol is {compatibility}"
                )
        except (OSError, ValueError) as exc:
            _err(
                "upgrade_protocol_invalid: refusing the pack before extraction: "
                f"{exc}. For a legacy runner, execute the builder-emitted bridge "
                "bootstrap and retry this exact feature pack with --pack."
            )
            sys.exit(3)
        zip_version = _read_zip_version(zip_path) or "unknown"
        to_version = zip_version
    else:
        # No zip — upgrading using the current tree as-is
        to_version = _read_pack_version(root) or "unknown"
        zip_path = None

    # Equality is not evidence of health. Refuse ordinary repeated adoption,
    # including same-label content collisions, before creating its checkpoint.
    # Retained recovery was inspected first; explicit index repair uses its own
    # entry path, and applicable storage recovery must retain its original pack.
    if (not retained_recovery and from_version not in (None, "unknown")
            and from_version == to_version):
        _err(f"already_installed_build: {to_version}; repeated adoption refused. "
             "This does not attest installation health. Use --update-index or "
             "--rebuild-index for index repair, or the retained continuation "
             "for an unfinished upgrade. Same-build content changes require a "
             "distinct build identity.")
        sys.exit(3)

    # Version guard (R4)
    from check_version import compare_versions
    if from_version and to_version and to_version != "unknown":
        direction = compare_versions(to_version, from_version)
        if direction == "downgrade":
            _err(
                f"Pack downgrade detected: installed={from_version}, pack={to_version}.\n"
                "Downgrade is not supported. To force, manually unzip and run phases individually."
            )
            sys.exit(3)

    # Upgrade floor (1p5do): WARN — do not block — when upgrading from below the supported floor.
    if from_version and _below_upgrade_floor(from_version):
        _log(
            f"  WARNING: installed version {from_version!r} is below the supported upgrade "
            f"floor {SUPPORTED_UPGRADE_FLOOR}. Migrations for transitions older than 1.4→1.5 "
            "have been pruned, so this jump may skip an intermediate migration. Proceeding — "
            "verify the result, or upgrade in steps if anything looks off."
        )

    # Prompt file detection (R9)
    if not _check_project_scan_rules(root, zip_path):
        sys.exit(3)
    prompt_files = _detect_prompt_files(root)

    # Seed diff (12r1b) — computed from zip vs disk before any extraction.
    # None means "no zip" (→ "n/a" in plan); [] means "zip present, nothing changed".
    seed_diffs = _compute_seed_diffs(root, zip_path) if zip_path else None

    # Change plan (R6)
    _print_change_plan(
        root=root,
        from_version=from_version,
        to_version=to_version,
        zip_path=zip_path,
        dash_running=dash_running,
        prompt_files=prompt_files,
        seed_diffs=seed_diffs,
    )

    if not _confirm_proceed(yes):
        _log("Aborted.")
        sys.exit(0)

    return from_version, to_version, zip_path


def _print_change_plan(
    root: Path,
    from_version: str | None,
    to_version: str | None,
    zip_path: Path | None,
    dash_running: bool,
    prompt_files: list[str],
    seed_diffs: list[tuple[str, str, str]] | None = None,
    *, dry_run: bool = False,
) -> str | None:
    _log("")
    _log("Wavefoundry Upgrade Plan")
    _log("=" * 40)
    _log(f"Pack version:       {to_version or '(unknown)'}")
    _log(f"Installed revision: {from_version or '(none)'}")
    if zip_path:
        _log(f"Zip to apply:       {zip_path.name}")
    else:
        _log("Zip to apply:       none (using current tree)")
    _log("Surfaces to render: hooks, MCP config, bin launchers, agent surfaces")
    if from_version:
        _log(f"Prune mode:         MANIFEST diff (old={from_version})")
    else:
        _log("Prune mode:         legacy removal list (no prior MANIFEST)")
    _log("Docs gate:          .wavefoundry/bin/wf docs-gardener && .wavefoundry/bin/wf docs-lint")
    if dash_running:
        _log("Dashboard:          running — will pause during upgrade, auto-restart after")
    else:
        _log("Dashboard:          not running")
    if prompt_files:
        _log("Prompt files needing .prompt.md rename:")
        for f in prompt_files:
            _log(f"  {f}")
    else:
        _log("Prompt files:       none (all already use .prompt.md extension)")

    # Seed diff summary
    if seed_diffs is None:
        _log("Seeds changed:      n/a (no zip — current tree already applied)")
    elif not seed_diffs:
        _log("Seeds changed:      none")
    else:
        n_modified = sum(1 for _, s, _ in seed_diffs if s == "modified")
        n_added = sum(1 for _, s, _ in seed_diffs if s == "added")
        n_removed = sum(1 for _, s, _ in seed_diffs if s == "removed")
        parts = []
        if n_modified:
            parts.append(f"{n_modified} modified")
        if n_added:
            parts.append(f"{n_added} added")
        if n_removed:
            parts.append(f"{n_removed} removed")
        _log(f"Seeds changed:      {len(seed_diffs)} ({', '.join(parts)})")

    _log("")

    diff_log = None
    if seed_diffs:
        for filename, status, diff_text in seed_diffs:
            changes = diff_text.split("\n")[2:]  # Exclude the old and new file headers.
            added = sum(line.startswith("+") for line in changes)
            removed = sum(line.startswith("-") for line in changes)
            _log(f"  {filename} [{status}] +{added} -{removed}")
        name = "upgrade-seed-diffs.preview.log" if dry_run else "upgrade-seed-diffs.log"
        rel = f".wavefoundry/logs/{name}"
        try:
            data = "".join(diff for _, _, diff in seed_diffs).encode("utf-8")
            _write_upgrade_review_log(root, rel, data)
        except (OSError, ValueError) as exc:
            _log(f"  Warning: could not write {rel} ({type(exc).__name__}).")
        else:
            diff_log = rel
            _log(f"  Full seed diffs: {rel}")
    if zip_path:
        extension = _load_extension_module(zip_path)
        report = getattr(extension, "lifecycle_baseline_report", None)
        if callable(report):
            preview = UpgradeContext(root, from_version, to_version, zip_path, True, dry_run=True)
            preview.lifecycle_baseline_findings = None
            preview.lifecycle_baseline_reported = False
            _LIFECYCLE_BASELINE_PLAN_FINDINGS[(str(root), str(zip_path))] = report(preview)

    return diff_log



# ── Phase 1 — Surface rendering ───────────────────────────────────────────────

# Wave 1u2b0 (1u2az): the rendered-permissions delta captured by this run's
# phase_surface_rendering (or the --update-index new-code backstop), or None when
# no permissions render ran in this process (e.g. the separate --cleanup
# invocation, which instead adopts the record this run persisted into the upgrade
# lock). INTERNAL carrier shape:
# {"file": str, "added": [rule...], "removed": [rule...], "unmanaged_present": int|None}.
# `_build_upgrade_summary` FLATTENS it into scalar/list summary fields
# (permissions_file / permissions_added / permissions_removed /
# permissions_changed / permissions_unmanaged_present) because the MCP response
# bounder treats a nested dict as one scalar value and drops the whole consent
# delta once it exceeds the per-value character cap.
_PERMISSIONS_DELTA: dict | None = None

# The lock field the delta rides in so the operator prose survives the
# process boundary (see `_persist_permissions_delta`).
_PERMISSIONS_DELTA_LOCK_FIELD = "permissions_delta"


def _read_permissions_allow(root: Path) -> list[str]:
    """Fail-safe read of the `.claude/settings.json` `permissions.allow` rule
    strings (empty list when the file/keys are absent or unreadable)."""
    try:
        loaded = json.loads(
            (root / ".claude" / "settings.json").read_text(encoding="utf-8")
        )
        permissions = loaded.get("permissions") if isinstance(loaded, dict) else None
        allow = permissions.get("allow") if isinstance(permissions, dict) else None
        if isinstance(allow, list):
            return [entry for entry in allow if isinstance(entry, str)]
    except (OSError, ValueError):
        pass
    return []


def _permissions_unmanaged_present(root: Path) -> int | None:
    """Count roster-desired allow rules ALREADY present in `.claude/settings.json`
    `permissions.allow` but NOT recorded in the renderer's provenance.

    The renderer deliberately never claims a desired rule it did not add, so an
    operator's own `mcp__wavefoundry__…` rule always survives a later roster
    retirement. The consequence is invisible without this count: a repo that
    hand-added the rules before upgrading gets an empty provenance, therefore NO
    rename self-heal, and an otherwise reassuring "Permissions: unchanged" line.
    Reporting the count lets the operator see the managed surface is inert for
    them (delete those rules and re-render to hand them over).

    Fail-safe: returns None when the count cannot be established.
    """
    try:
        import render_platform_surfaces as renderer

        loaded = json.loads(
            (root / ".claude" / "settings.json").read_text(encoding="utf-8")
        )
        if not isinstance(loaded, dict):
            return None
        permissions = loaded.get("permissions")
        allow = permissions.get("allow") if isinstance(permissions, dict) else None
        present = (
            {entry for entry in allow if isinstance(entry, str)}
            if isinstance(allow, list)
            else set()
        )
        prior = loaded.get(renderer.PERMISSIONS_PROVENANCE_KEY)
        claimed = (
            {entry for entry in prior if isinstance(entry, str)}
            if isinstance(prior, list)
            else set()
        )
        desired = set(renderer.selected_permission_rules(loaded, root=root))
        return len(desired & (present - claimed))
    except Exception:
        return None


def _permissions_delta_record(
    root: Path, allow_before: list[str], allow_after: list[str]
) -> dict:
    """Build the internal permissions-delta carrier for one render."""
    before_set, after_set = set(allow_before), set(allow_after)
    return {
        "file": ".claude/settings.json",
        "added": sorted(after_set - before_set),
        "removed": sorted(before_set - after_set),
        "unmanaged_present": _permissions_unmanaged_present(root),
    }


def _persist_permissions_delta(root: Path, delta: dict) -> None:
    """Record this process's permissions delta in the upgrade lock.

    The MCP flow renders in one process and prints the operator prose in ANOTHER
    (the separate `--cleanup` invocation), where the in-process global is None —
    so without a persisted record the consent line silently vanishes from the
    human summary exactly when it matters. The upgrade lock is the established
    cross-process carrier for this kind of run fact (`review_sidecar_cleanup`
    rides the same way). Fail-safe: a missing lock or a write fault is a no-op.
    """
    try:
        import upgrade_lib

        upgrade_lib.update_upgrade_lock(
            root, **{_PERMISSIONS_DELTA_LOCK_FIELD: delta}
        )
    except Exception:
        pass


def _skill_delivery_fields(payload: object) -> dict:
    """Normalize additive renderer fields; old/missing reports make no completeness claim."""
    if not isinstance(payload, dict) or type(payload.get("partial_skill_delivery")) is not bool:
        return {"partial_skill_delivery": None, "skill_collisions": []}
    collisions = payload.get("skill_collisions")
    if (not isinstance(collisions, list)
            or any(not isinstance(entry, dict) or entry.get("code") != "skill_collision"
                   or not all(isinstance(entry.get(key), str) for key in ("name", "reason", "message"))
                   for entry in collisions)
            or bool(collisions) != payload["partial_skill_delivery"]):
        return {"partial_skill_delivery": None, "skill_collisions": []}
    return {
        "partial_skill_delivery": payload["partial_skill_delivery"],
        "skill_collisions": collisions,
    }


def _read_skill_delivery(root: Path | None) -> dict:
    import upgrade_lib
    try:
        lock = upgrade_lib.read_upgrade_lock(root) if root is not None else None
    except Exception:
        lock = None
    return _skill_delivery_fields((lock or {}).get("skill_delivery"))


def _persist_skill_delivery(root: Path, payload: object) -> None:
    import upgrade_lib
    try:
        if not upgrade_lib.update_upgrade_lock(root, skill_delivery=_skill_delivery_fields(payload)):
            _log("  Skill delivery reporting unavailable: no owning upgrade checkpoint.")
    except Exception:
        _log("  Skill delivery reporting could not be retained for cleanup; inspect the render output.")


_WRITE_REMEDIES = {
    "permission": "Check permissions or sandbox access for this file.",
    "space": "Free disk space.",
    "other": "Check the destination and preserve path protections.",
}


def _render_write_cause(output: str) -> dict | None:
    """Keep only a bounded relative path and a known remedy from the writer."""
    if not isinstance(output, str):
        return None
    for line in reversed(output.splitlines()):
        match = re.search(r"refused to write ([\w. /@+-]{1,240}) \(([^()]{1,160})\)$", line)
        if not match:
            continue
        name, reason = match.groups()
        kind = "other"
        if reason.startswith(("EPERM.", "EACCES.")):
            kind = "permission"
        elif reason.startswith("ENOSPC."):
            kind = "space"
        cause = {"path": name, "kind": kind}
        return cause if _render_failure_message(cause) else None
    return None


def _render_failure_message(cause: object) -> str:
    """Revalidate retained data and supply our own instructions."""
    if not isinstance(cause, dict):
        return ""
    name, kind = cause.get("path"), cause.get("kind")
    if (not isinstance(name, str) or not re.fullmatch(r"[\w. /@+-]{1,240}", name)
            or name.startswith("/") or ".." in name.split("/")
            or not isinstance(kind, str) or kind not in _WRITE_REMEDIES):
        return ""
    return f"Could not write {name}. {_WRITE_REMEDIES[kind]} "


def phase_surface_rendering(root: Path) -> None:
    global _PERMISSIONS_DELTA
    _log("\n── Phase 1: Surface rendering ──")
    # Clear this attempt's prior observation before launch, including failed retries.
    _persist_skill_delivery(root, None)
    # Wave 1p88t (1p7pb-adr): VERIFY the committed `command: "python3"` launchers resolve on every
    # upgrade (detect + guide — no shim/symlink creation, no PATH edit). strict=False — warn
    # (non-fatal) if `python3` does not resolve; the upgrade does not abort on it.
    try:
        venv_bootstrap.ensure_python_resolves(strict=False)
    except Exception:
        pass
    script = SCRIPTS_DIR / "render_platform_surfaces.py"
    if not script.exists():
        _log("  render_platform_surfaces.py not found — skipping surface rendering.")
        return
    # Wave 1u2b0 (1u2az): the upgrade is one of the two orchestrations allowed
    # to render the MCP permission allowlist (`--include-permissions`); the
    # agent-invocable wf_sync_surfaces render never passes that switch. Capture
    # the permissions.allow set before/after so the delta is surfaced as an
    # explicit operator consent line, never folded into the generic
    # surfaces-rendered line.
    allow_before = _read_permissions_allow(root)
    with tempfile.TemporaryDirectory(prefix="wavefoundry-surface-report-") as report_dir:
        manifest = Path(report_dir) / "render.json"
        result = _run_upgrade_child(
            [_preferred_python(), str(script), "--repo-root", str(root), "--include-permissions",
             "--manifest", str(manifest)],
            cwd=str(root), check=False, root=root, phase="surface-render")
        try:
            skill_delivery = _skill_delivery_fields(json.loads(manifest.read_text(encoding="utf-8")))
        except (OSError, ValueError, TypeError):
            skill_delivery = _skill_delivery_fields(None)
    if result.returncode != 0:
        import upgrade_lib
        cause = _render_write_cause(getattr(result, "stderr", "") or getattr(result, "tail", ""))
        if cause:
            upgrade_lib.update_upgrade_lock(root, render_failure=cause)
        _err(_child_failure("Surface rendering failed.", result))
        sys.exit(2)
    for line in (result.stderr or "").splitlines():
        if line.startswith("Codex Stop registration updated. "):
            _log(line)
    _persist_skill_delivery(root, skill_delivery)
    if skill_delivery["partial_skill_delivery"] is True:
        _log("  Surfaces rendered with partial skill delivery; conflicting names were preserved.")
        for diagnostic in skill_delivery["skill_collisions"]:
            _log("  " + diagnostic["message"])
    elif skill_delivery["partial_skill_delivery"] is None:
        _log("  Surfaces rendered; structured skill delivery reporting unavailable.")
        # Retain useful old-renderer prose without interpreting it as typed evidence.
        for line in (result.stderr or "").splitlines():
            if line.startswith("render_agent_surfaces: PARTIAL - "):
                _log("  " + line)
    else:
        _log("  Surfaces rendered.")
    try:
        allow_after = _read_permissions_allow(root)
        _PERMISSIONS_DELTA = _permissions_delta_record(root, allow_before, allow_after)
        added = _PERMISSIONS_DELTA["added"]
        removed = _PERMISSIONS_DELTA["removed"]
        # Persist so the separate --cleanup process can still print the consent
        # prose (the global is None over there).
        _persist_permissions_delta(root, _PERMISSIONS_DELTA)
        if added or removed:
            _log(
                "  Permissions delta (.claude/settings.json permissions.allow); "
                "review before relying on the new prompting posture:"
            )
            for rule in added:
                _log(f"    + {rule}")
            for rule in removed:
                _log(f"    - {rule}")
        else:
            _log("  Permissions delta: none (.claude/settings.json permissions.allow unchanged).")
        _log_permissions_unmanaged_present(_PERMISSIONS_DELTA)
    except Exception:
        # The consent line is best-effort; a delta-report fault never fails the phase.
        pass


def _log_permissions_unmanaged_present(delta: dict | None) -> None:
    """Name the roster-desired rules the render deliberately left operator-owned."""
    unmanaged = (delta or {}).get("unmanaged_present")
    if unmanaged:
        _log(
            f"  Permissions: {unmanaged} roster-desired rule(s) were already present and "
            "operator-owned, so the render left them unmanaged — they will NOT self-heal on a "
            "later tool rename. Delete them and re-render to hand them over."
        )


def _ensure_rendered_permissions_backstop(root: Path) -> None:
    """New-code permissions-render backstop, called from TWO phases of one upgrade.

    The permissions allowlist render is a Phase 1 step, but the in-process orchestrator
    that runs Phase 1 is the OLD code (the module was imported before extraction
    replaced the tree), and the old module body never passes ``--include-permissions``.
    Without a backstop the upgrade that INSTALLS this feature renders no permission
    block at all and the operator first sees one a full upgrade cycle later. Healing
    therefore has to happen from a process that loaded the freshly extracted NEW code,
    which means a phase the upgrade runs in a SEPARATE process.

    There are two such phases, and both call this:

    * ``--update-index`` — the subprocess every MCP upgrade flow runs post-extract.
    * ``--cleanup`` (Phase 5) — the phase EVERY documented upgrade path reaches in a
      fresh process, on the CLI (``upgrade-wavefoundry --cleanup``) and through MCP
      (``wf_upgrade(phase="cleanup")`` spawns the same ``--cleanup`` subprocess). This
      is the default-path site: an ordinary ``wf upgrade`` renders surfaces and runs
      Phase 4 inline in the old-code process and never invokes ``--update-index``, so
      without the cleanup site the backstop would be unreachable on that path.

    Same two-site precedent as ``_ensure_lifecycle_policy_backstop``, which pairs its
    ``--update-index`` call with one inside ``phase_cleanup``.

    Properties:

    * PERMISSIONS ONLY — ``--permissions-only`` restricts the renderer to the
      allowlist merge, so this never re-renders unrelated surfaces mid-upgrade.
    * still inside the upgrade trust boundary: this is upgrade orchestration passing
      the one ``--include-permissions`` switch, and ``--include-permissions`` remains
      the single gate — no other render path acquires permissions authority from it.
    * IDEMPOTENT — a no-op when an earlier phase already rendered the block (the merge
      is byte-stable, so the delta comes back empty), which is what makes calling it
      from both phases of the same upgrade safe.
    * reports through the SAME consent fields, and only overwrites a persisted
      delta when it actually changed something (so a new-code Phase 1 render's
      consent record is never laundered into "unchanged" by a later pass).
    * fail-safe: never fails its calling phase.
    """
    global _PERMISSIONS_DELTA
    try:
        script = SCRIPTS_DIR / "render_platform_surfaces.py"
        if not script.exists():
            return
        allow_before = _read_permissions_allow(root)
        result = _run_upgrade_child(
            [
                _preferred_python(),
                str(script),
                "--repo-root",
                str(root),
                "--platform",
                "claude",
                "--include-permissions",
                "--permissions-only",
            ],
            cwd=str(root),
            check=False, root=root, phase="permissions-backstop")
        if result.returncode != 0:
            _log(
                f"  ⚠  Permissions render backstop exited {result.returncode} — continuing "
                "(the next upgrade's Phase 1 render remains the safety net)."
            )
            return
        delta = _permissions_delta_record(root, allow_before, _read_permissions_allow(root))
        added, removed = delta["added"], delta["removed"]
        if added or removed:
            _log(
                "  Permissions delta (.claude/settings.json permissions.allow, new-code "
                "backstop); review before relying on the new prompting posture:"
            )
            for rule in added:
                _log(f"    + {rule}")
            for rule in removed:
                _log(f"    - {rule}")
        _log_permissions_unmanaged_present(delta)
        _PERMISSIONS_DELTA = delta
        if added or removed:
            _persist_permissions_delta(root, delta)
        else:
            import upgrade_lib

            lock = upgrade_lib.read_upgrade_lock(root) or {}
            if lock.get(_PERMISSIONS_DELTA_LOCK_FIELD) is None:
                _persist_permissions_delta(root, delta)
    except Exception as exc:
        _log(f"  ⚠  Permissions render backstop skipped ({exc}) — continuing.")


# ── Phase 2 — Pruning ─────────────────────────────────────────────────────────

def _remove_deprecated_framework_index(root: Path) -> bool:
    """1p5ik: `.wavefoundry/framework/index/` is a deprecated pre-1p4ww artifact — the framework
    index layer was removed (framework content now folds into the project docs index) and no pack
    ships it. Manifest-prune cannot remove it (index `.lance` files were never in any MANIFEST), so
    remove it explicitly. Called from `phase_cleanup` AFTER the index rebuild — not the prune phase —
    because a live index `update` can run on the OLD code earlier in the upgrade (before the new code
    is in effect) and re-create the directory; only after the rebuild lands on the new code (which
    never touches it) is removal durable. Returns True when a directory was removed; a no-op (no
    error) when absent. Safe: every framework-layer read path is dead, and the self-host has none."""
    stale = root / ".wavefoundry" / "framework" / "index"
    if not stale.is_dir():
        return False
    # Wave 1p6d6: on Windows a read-only (or memory-mapped) child file makes shutil.rmtree raise,
    # so the bare rmtree left the deprecated dir in place. Clear the read-only attribute and retry
    # the failing op. POSIX is unaffected (no read-only-blocks-delete semantics there).
    def _clear_readonly_and_retry(func, path, _exc):
        try:
            os.chmod(path, stat.S_IWRITE)
            func(path)
        except OSError:
            pass
    _rm_kw = ({"onexc": _clear_readonly_and_retry} if sys.version_info >= (3, 12)
              else {"onerror": _clear_readonly_and_retry})
    try:
        shutil.rmtree(stale, **_rm_kw)
        _log("  Removed stale .wavefoundry/framework/index/ (deprecated pre-1p4ww framework index).")
        return True
    except OSError as exc:
        _log(f"  Could not remove stale .wavefoundry/framework/index/ ({exc}) — continuing.")
        return False


def _old_manifest_snapshot(root: Path) -> Path:
    """Fixed repository-local recovery authority, outside the extracted tree."""
    parent = root / ".wavefoundry"
    path = parent / OLD_MANIFEST_SNAPSHOT
    if parent.is_symlink() or path.is_symlink():
        raise ValueError("upgrade MANIFEST snapshot may not use symlinks")
    if path.exists() and not path.is_file():
        raise ValueError("upgrade MANIFEST snapshot must be a regular file")
    return path


def _read_old_manifest_snapshot(root: Path) -> dict | None:
    path = _old_manifest_snapshot(root)
    if not path.exists():
        return None
    value = json.loads(path.read_text(encoding="utf-8"))
    if (not isinstance(value, dict) or set(value) != {"target_version", "manifest"}
            or not isinstance(value["target_version"], str) or not value["target_version"]
            or not isinstance(value["manifest"], str)):
        raise ValueError("invalid upgrade MANIFEST snapshot; preserve it for recovery")
    return value


def _save_old_manifest_snapshot(root: Path, target_version: str) -> bool:
    """Return whether this attempt created the snapshot; never overwrite a retry."""
    existing = _read_old_manifest_snapshot(root)
    if existing is not None:
        if existing["target_version"] != target_version:
            raise ValueError(
                f"pending MANIFEST recovery targets {existing['target_version']}; "
                "retry that target pack before selecting another target"
            )
        return False
    manifest = root / ".wavefoundry" / "framework" / "MANIFEST"
    if not manifest.exists():
        _log("  No pre-upgrade MANIFEST; diff-based pruning cannot be proven.")
        return False
    value = {"target_version": target_version,
             "manifest": manifest.read_bytes().decode("utf-8")}
    path = _old_manifest_snapshot(root)
    # Exclusive random staging avoids a process-global or predictable temp file.
    temp = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="",
                                         dir=path.parent, prefix=".manifest-", delete=False) as stream:
            temp = Path(stream.name)
            json.dump(value, stream)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, path)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)
    return True


def _discard_old_manifest_snapshot(root: Path) -> None:
    try:
        _old_manifest_snapshot(root).unlink(missing_ok=True)
    except (OSError, ValueError) as exc:
        _log(f"  Could not retire MANIFEST snapshot: {exc}")


def phase_pruning(root: Path) -> int | None:
    """Return deleted count on observed success, None when pruning is unproven."""
    _log("\n── Phase 2: Pruning ──")
    script = SCRIPTS_DIR / "prune_framework.py"
    if not script.is_file():
        _log("  prune_framework.py not found; retaining MANIFEST snapshot.")
        return None
    try:
        snapshot = _read_old_manifest_snapshot(root)
        # prune_framework treats missing manifests as successful no-ops. Do not
        # confuse those with a completed diff when deciding to retire authority.
        installed_manifest = root / ".wavefoundry" / "framework" / "MANIFEST"
        installed_manifest.read_bytes().decode("utf-8")
        if snapshot is None:
            _log("  No original MANIFEST snapshot; pruning is unproven.")
            return None
        with tempfile.TemporaryDirectory(prefix="wf-prune-", dir=root / ".wavefoundry") as staging:
            old_manifest = Path(staging) / "MANIFEST"
            old_manifest.write_bytes(snapshot["manifest"].encode("utf-8"))
            cmd = [_preferred_python(), str(script), "--old-manifest", str(old_manifest)]
            result = _run_upgrade_child(cmd, cwd=str(root), capture_output=True, text=True, check=False, root=root, phase="pruning")
    except (OSError, ValueError) as exc:
        _log(f"  Pruning could not be proven; retaining MANIFEST snapshot: {exc}")
        return None
    if result.stdout:
        _log(result.stdout.rstrip())
    if result.returncode != 0:
        _log(f"  Pruning exited {result.returncode} — retaining snapshot (non-fatal).")
        return None
    if getattr(result, "capture_truncated", {}).get("stderr", False):
        _log("  Pruning stderr was truncated; completion is unproven, retaining MANIFEST snapshot.")
        return None
    # Wave 1p44q — read the authoritative count from prune_framework.py's stderr
    # summary ("prune: deleted N item(s)" / "prune: would delete N item(s)").
    # The old heuristic scanned stdout for "removed"/"pruned", but the per-file
    # stdout lines say "deleted:" / "[dry-run] would delete:" — neither substring —
    # so the count was structurally always 0.
    pruned = 0
    m = _re.search(r"prune:\s+(?:would delete|deleted)\s+(\d+)\s+item", result.stderr or "")
    if m:
        pruned = int(m.group(1))
    _log(f"  Pruning complete — {pruned} item(s) pruned.")
    return pruned


# ── Phase 3 — Docs gate ───────────────────────────────────────────────────────

def _atomic_write_text(path: Path, text: str, label: str) -> None:
    """Atomically replace one UTF-8 text file beside its destination."""

    temp = path.with_name(f".{path.name}.{os.getpid()}.{label}.tmp")
    try:
        temp.write_text(text, encoding="utf-8", newline="")
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def _path_free_cause(exc: BaseException) -> str:
    """The cause of ``exc`` without the absolute path its message embeds.

    ``OSError.__str__``, ``RuntimeLockError`` messages and the symlink-loop
    message all carry the absolute filesystem path, so the cause is the
    errno text, or the exception type when there is no errno.
    """

    code = getattr(exc, "errno", None)
    if isinstance(code, int) and code > 0:
        return os.strerror(code)
    return type(exc).__name__


def _retired_sidecar_member_lstat(member: Path) -> os.stat_result | None:
    """``lstat`` one retired-sidecar path member; ``None`` only when absent.

    Python 3.14 ``pathlib`` predicates return ``False`` on any ``OSError``, so
    they cannot tell an absent member from one the guard could not inspect.
    The errno rule follows ``review_evidence._authority_member_lstat`` (wave
    1zqe4): only ``FileNotFoundError`` (Windows WinError 2 and 3) and
    ``NotADirectoryError`` read as absent; access denial, ``ELOOP`` and every
    other ``OSError`` propagate to the "not safely resolvable" refusal.
    Stdlib-only, because this guard runs on both sides of the extraction
    boundary.
    """

    try:
        return os.lstat(member)
    except (FileNotFoundError, NotADirectoryError):
        return None


def _record_layout_refusal(exc: BaseException) -> str:
    """Path-free retired-sidecar refusal for an invalid record layout.

    The layout diagnostics name the offending ``record_paths`` constant by its
    configured value, never by an absolute path.
    """

    return (
        f"{exc}. Correct the record layout, then re-run the upgrade so the "
        "retired-sidecar cleanup runs again."
    )


def _retired_sidecar_path_error(root: Path, candidate: Path) -> str | None:
    """Prove a fixed-name retired sidecar resolves inside the repository.

    Deletion is confined: a symlinked ``docs/waves`` parent or a symlinked
    candidate refuses cleanup, and an outside-root sentinel is left untouched.
    Path state comes from ``os.lstat`` under one errno rule (see
    ``_retired_sidecar_member_lstat``), so an undetermined path refuses on
    Python 3.11 through 3.14, and the refusal names the member, the cause and
    the recovery without an absolute path.
    """

    def _is_link_metadata(info) -> bool:
        """Refuse links/name surrogates and unclassified Windows reparse metadata."""
        import stat

        if stat.S_ISLNK(getattr(info, "st_mode", 0)):
            return True
        tag = getattr(info, "st_reparse_tag", None)
        if type(tag) is int and 0 < tag <= 0xFFFFFFFF:
            return bool(tag & 0x20000000)
        return bool(getattr(info, "st_file_attributes", 0)
                    & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400))

    import record_paths  # record roots (wave 1y0gz); lazy like the other sibling imports

    try:
        roots = record_paths.load_record_roots(root)
    except record_paths.RecordLayoutInvalid as exc:
        return _record_layout_refusal(exc)
    waves_rel = roots.waves_rel
    member = "the repository root"
    try:
        root_real = root.resolve(strict=True)
        waves_dir = roots.waves
        member = waves_rel
        waves_stat = _retired_sidecar_member_lstat(waves_dir)
        if waves_stat is None:
            return None
        if _is_link_metadata(waves_stat):
            return f"{waves_rel} may not be a symlink"
        waves_real = waves_dir.resolve(strict=True)
        if not waves_real.is_relative_to(root_real):
            return f"{waves_rel} escapes the repository root"
        member = f"{waves_rel}/{candidate.name}"
        candidate_stat = _retired_sidecar_member_lstat(candidate)
        if candidate_stat is not None and _is_link_metadata(candidate_stat):
            return f"{candidate.name} may not be a symlink"
        if candidate_stat is not None and not candidate.resolve(
            strict=True
        ).is_relative_to(waves_real):
            return f"{candidate.name} escapes {waves_rel}"
    except (OSError, RuntimeError) as exc:
        return (
            f"retired sidecar path is not safely resolvable: {member}: "
            f"{_path_free_cause(exc)}. Restore access to {waves_rel}, then "
            "re-run the upgrade so the retired-sidecar cleanup runs again."
        )
    return None


# v1.13 shipped the publication lock at the repository root; 1.14+ ship it
# under .wavefoundry/locks/. Both paths must be held — not merely probed —
# while the retired sidecars are removed: a held lock is a live pre-upgrade
# writer, and mixed-version lifecycle mutation during upgrade is unsupported.
_LEGACY_V1_13_ROOT_LOCK_REL = Path(".wavefoundry/review-evidence-adoptions.lock")

# The events-only review-evidence authority shipped in 1.15; upgrades from any
# earlier (or unprovable) installed version cross that cutover boundary.
_EVENTS_AUTHORITY_CUTOVER = (1, 15)


def _from_version_predates_events_cutover(from_version: str | None) -> bool:
    """True when ``from_version`` is older than 1.15 or cannot be proven newer.

    Fail-safe by design: an unknown or unparseable installed version is treated
    as pre-1.15 so the cutover's full-restart instruction is emitted. A wrongly
    emitted instruction costs one restart; a wrongly suppressed one risks a
    split-authority host. Stdlib-only string parsing — this function runs on
    both sides of the upgrade extraction boundary and must not import
    replaceable framework modules.
    """

    parts = (from_version or "").strip().split(".")
    try:
        parsed = (int(parts[0]), int(parts[1]))
    except (IndexError, ValueError):
        return True
    return parsed < _EVENTS_AUTHORITY_CUTOVER


def phase_review_evidence_sidecar_cleanup(
    root: Path, *, from_version: str | None = None, current_lock_held: bool = False
) -> dict[str, Any]:
    """One-way removal of the retired project-global review-evidence sidecars.

    The events-only contract (1.15): each wave's fixed sibling ``events.jsonl``
    is the sole review authority. Upgrade deletes the obsolete
    ``docs/waves/review-evidence-adoptions.json`` and
    ``docs/waves/review-evidence-migration.json`` without reading either as
    authority or migration input, and leaves every ``wave.md`` and
    ``events.jsonl`` byte-for-byte untouched.

    Locking: both shipped publication-lock paths (the current
    ``.wavefoundry/locks/`` lock and the v1.13 root-level lock) are acquired
    non-blocking and HELD for the whole sidecar-deletion window, so no
    concurrent acquirer can interleave with the deletions. A lock held by
    another process, or a lock whose state cannot be proven, refuses the
    cleanup via ``SystemExit`` before anything is deleted. When the v1.13
    root-lock file does not yet exist, acquiring it mints the file; the minted
    (or pre-existing) carrier is released and then unlinked LAST, after every
    sidecar deletion, because Windows cannot delete a file that is open and
    locked. ``removed_stale_root_lock`` counts only a pre-existing carrier.

    Residual sliver, stated honestly on both platforms: the root-lock file
    itself cannot be deleted while held. On Windows an open locked file cannot
    be unlinked at all, so release must precede unlink. On POSIX, unlinking the
    path while a concurrent acquirer holds the open descriptor splits the lock
    domain — a later v1.13-era writer would recreate the path on a fresh inode
    and both processes would believe they hold the lock. Both slivers are
    bounded in practice by the cutover's full-restart instruction: every
    attached MCP/agent host (including the invoking one) must fully restart
    before lifecycle mutation resumes; an in-process ``wf_reload_mcp`` alone is
    not sufficient for this cutover.

    ``restart_required`` is scoped to cutover-active runs: true when this run
    removed a sidecar or the pre-existing stale root lock, or when
    ``from_version`` predates 1.15 (unknown/unparseable is fail-safe true).
    A converged rerun with a known post-1.15 ``from_version`` reports false.
    """

    from review_evidence import PROJECT_STATE_PUBLICATION_LOCK_REL
    from runtime_lock import RuntimeFileLock, RuntimeLockBusy, RuntimeLockError

    counts: dict[str, Any] = {
        "removed_sidecars": 0,
        "removed_stale_root_lock": 0,
        "restart_required": True,
    }
    legacy_root_lock = root / _LEGACY_V1_13_ROOT_LOCK_REL
    legacy_preexisting = legacy_root_lock.exists()

    # Every refusal raised from an exception below is path-free (wave 1zrak):
    # it names the member by its repository-relative spelling, the cause by
    # its errno text, and the recovery.
    def _acquire_held(label: str, lock: "RuntimeFileLock", rel: Path) -> None:
        try:
            lock.acquire()
        except RuntimeLockBusy:
            raise SystemExit(
                f"the {label} project-state publication lock at {rel.as_posix()} is "
                "held by a running process. Stop the dashboard and every "
                "attached MCP/agent host, then re-run the upgrade; "
                "mixed-version lifecycle mutation during upgrade is unsupported."
            )
        except RuntimeLockError as exc:
            raise SystemExit(
                f"cannot prove the {label} publication lock at {rel.as_posix()} is "
                f"released: {_path_free_cause(exc)}. Stop the dashboard and "
                "every attached MCP/agent host, then re-run the upgrade."
            )

    current_lock = RuntimeFileLock(
        root / PROJECT_STATE_PUBLICATION_LOCK_REL, blocking=False
    )
    legacy_lock = RuntimeFileLock(legacy_root_lock, blocking=False)

    if not current_lock_held:
        _acquire_held("current", current_lock, PROJECT_STATE_PUBLICATION_LOCK_REL)
    try:
        _acquire_held("v1.13 root", legacy_lock, _LEGACY_V1_13_ROOT_LOCK_REL)
        try:
            import record_paths  # record roots (wave 1y0gz); lazy like the other sibling imports

            try:
                roots = record_paths.load_record_roots(root)
            except record_paths.RecordLayoutInvalid as exc:
                raise SystemExit(
                    f"refusing retired-sidecar cleanup: {_record_layout_refusal(exc)}"
                )
            waves_dir = roots.waves
            for name in (
                "review-evidence-adoptions.json",
                "review-evidence-migration.json",
            ):
                candidate = waves_dir / name
                error = _retired_sidecar_path_error(root, candidate)
                if error:
                    raise SystemExit(f"refusing retired-sidecar cleanup: {error}")
                try:
                    # ``os.lstat`` under the guard's errno rule, not
                    # ``Path.exists``, which reads an error as absent on 3.14.
                    if _retired_sidecar_member_lstat(candidate) is not None:
                        candidate.unlink()
                        counts["removed_sidecars"] += 1
                except OSError as exc:
                    raise SystemExit(
                        f"cannot remove retired sidecar {name}: "
                        f"{_path_free_cause(exc)}. Restore write access to "
                        f"{roots.waves_rel}, then re-run the upgrade so the "
                        "retired-sidecar cleanup runs again."
                    )
            # The root-lock carrier is released and then unlinked LAST (see
            # docstring: Windows cannot delete an open locked file).
            try:
                legacy_lock.release()
                legacy_root_lock.unlink()
            except (OSError, RuntimeLockError) as exc:
                raise SystemExit(
                    "cannot remove the stale v1.13 root lock "
                    f"{_LEGACY_V1_13_ROOT_LOCK_REL.as_posix()}: "
                    f"{_path_free_cause(exc)}. Restore write access to "
                    f"{_LEGACY_V1_13_ROOT_LOCK_REL.parent.as_posix()}, then "
                    "re-run the upgrade."
                )
            if legacy_preexisting:
                counts["removed_stale_root_lock"] = 1
        except BaseException:
            # Refusal path: release the legacy hold and never leave behind a
            # carrier this run minted (a pre-existing carrier stays untouched).
            try:
                legacy_lock.release()
            except RuntimeLockError:
                pass
            if not legacy_preexisting:
                try:
                    legacy_root_lock.unlink(missing_ok=True)
                except OSError:
                    pass
            raise
    finally:
        if not current_lock_held:
            try:
                current_lock.release()
            except RuntimeLockError:
                pass

    counts["restart_required"] = bool(
        counts["removed_sidecars"]
        or counts["removed_stale_root_lock"]
        or _from_version_predates_events_cutover(from_version)
    )
    return counts


def phase_docs_gate(root: Path) -> None:
    _log("\n── Phase 3: Docs gate ──")
    # Wave 1p7tz: the `bin/docs-gardener`/`bin/docs-lint` wrappers were retired (the cross-OS `wf`
    # dispatcher replaced them), so run the scripts directly under the venv interpreter.
    for label, py_name in [("docs-gardener", "docs_gardener.py"), ("docs-lint", "docs_lint.py")]:
        py_script = SCRIPTS_DIR / py_name
        if not py_script.exists():
            _log(f"  {label} not found — skipping.")
            continue
        # Wave 1zime (1zimk): both children resolve their root from PROJECT_ROOT
        # before the working directory, so pin it to the target; an inherited
        # value naming another repository would garden and lint THAT tree.
        result = _run_upgrade_child(
            [_preferred_python(), str(py_script)], cwd=str(root), check=False,
            env={**os.environ, "PROJECT_ROOT": str(root)}, root=root, phase="docs-gate")
        if result.returncode != 0:
            _err(_child_failure(f"Docs gate failed: {label} exited {result.returncode}", result))
            sys.exit(1)

    _log("  Docs gate: PASSED")


# ── Phase 4 — Index update / rebuild ──────────────────────────────────────────

def _index_child_publisher_grant(root: Path) -> str | None:
    """Mint or reuse the value-bound Phase 4 publisher token (wave 1u44n).

    ``index_state_store.begin_build_epoch`` refuses any caller while the
    upgrade checkpoint exists unless it is the checkpoint-owning pid, a
    staged-receipt child, or a caller whose
    ``WAVEFOUNDRY_UPGRADE_PUBLISHER_TOKEN`` MATCHES the checkpoint's recorded
    ``publisher_grant``. The Phase 4 ``setup_index.py`` children are separate
    processes, so without this grant publication is refused on every upgrade
    with real index work. Returns ``None`` when no upgrade lock exists (no
    checkpoint means no refusal, so no grant is needed). Reuses a token the
    ``pre_index_update`` bridge may already have recorded; fail-safe, because
    an ungranted child degrades to the pre-existing refusal, never worse.
    """
    import upgrade_lib

    try:
        lock = upgrade_lib.read_upgrade_lock(root)
        if not isinstance(lock, dict):
            return None
        token = str(lock.get("publisher_grant") or "").strip()
        if not token:
            import uuid

            token = uuid.uuid4().hex
            upgrade_lib.update_upgrade_lock(root, publisher_grant=token)
        return token
    except (OSError, ValueError, RuntimeError):
        return None


def _provision_upgrade_dependencies(root: Path) -> bool:
    """Install the declared dependencies before Phase 4 indexing (wave 1zfd9).

    An explicit step, so a failure (offline, proxy or TLS interception,
    application control) is reported as a dependency failure naming
    ``wf setup``, and the index children are skipped rather than reported as a
    failed publication. Records ``dependency_provisioning_failed`` in the lock.
    """
    import upgrade_lib

    try:
        # A metadata read (no subprocess) decides whether an install is needed;
        # the Phase 4 child's own ensure_deps still verifies imports.
        import setup_readiness

        missing = setup_readiness._dependencies()
    except Exception:  # noqa: BLE001 - unproven metadata falls through to the installer
        missing = None
    if missing == []:
        try:
            upgrade_lib.update_upgrade_lock(root, dependency_provisioning_failed=False)
        except (OSError, ValueError):
            pass
        return True
    _log("  Provisioning declared dependencies ...")

    def _install() -> None:
        import setup_index

        setup_index.ensure_deps(root)

    return _run_dependency_install(root, _install)


# What a dependency install raises when it fails; deliberately not `Exception`,
# so an unrelated error is never relabelled as a dependency failure.
_DEPENDENCY_INSTALL_FAILURES = (SystemExit, RuntimeError, OSError, subprocess.CalledProcessError)

_MIGRATION_DEPENDENCY_FAILURE = (
    "dependency provisioning failed; storage migration retains its receipt and "
    "legacy sources; run `wf setup`, then retry"
)


def _run_dependency_install(root: Path, install) -> bool:
    """Run one dependency install and classify a failure (waves 1zfd9, 1zep5).

    The single place that decides what a dependency failure is: it logs the
    ``Dependency provisioning FAILED ... wf setup`` line (which ``wf_upgrade``
    matches for its diagnostic) and records ``dependency_provisioning_failed``
    in the upgrade lock. Returns True on success.
    """
    import upgrade_lib

    failed = False
    try:
        install()
    except _DEPENDENCY_INSTALL_FAILURES as exc:
        failed = True
        _err(
            (f"Dependency provisioning FAILED ({type(exc).__name__}: {exc}); the index "
            "update did not run. Fix network, proxy or TLS access to the package index, "
            "then run `wf setup`.").replace("wf setup", _setup_command(root))
        )
    try:
        upgrade_lib.update_upgrade_lock(root, dependency_provisioning_failed=failed)
    except (OSError, ValueError):
        pass
    return not failed


def _record_index_publication_outcome(root: Path, published: bool) -> None:
    """Stamp the upgrade lock from the OBSERVED publication result (1u44n).

    ``index_rebuilt_at`` is written only when publication was observed
    successful; a failed publication clears it and records
    ``index_publication_failed`` instead, so the cleanup summary's
    ``index_update`` field derives from the outcome, never from the phase
    having been attempted. No lock present is a no-op.
    """
    import upgrade_lib

    lock = upgrade_lib.read_upgrade_lock(root)
    if lock is None:
        return
    if not published and lock.get("dependency_provisioning_failed"):
        # Wave 1zfd9: the index children never ran; nothing was published or failed.
        upgrade_lib.update_upgrade_lock(root, index_rebuilt_at=None, index_publication_failed=False)
        return
    if published:
        upgrade_lib.update_upgrade_lock(
            root,
            index_rebuilt_at=datetime.datetime.now(
                datetime.timezone.utc
            ).isoformat(),
            index_publication_failed=False,
            current_phase="index_complete",
        )
    else:
        upgrade_lib.update_upgrade_lock(
            root,
            index_rebuilt_at=None,
            index_publication_failed=True,
        )


def _verify_storage_publication(root: Path) -> None:
    """Verify migration only after its authoritative epoch has been published."""
    import sqlite_storage_migration

    receipt = sqlite_storage_migration.read_receipt(root / ".wavefoundry/index")
    if receipt is None or receipt["state"] == "complete":
        return
    if receipt["state"] not in {"published", "verified", "cleanup_pending"}:
        raise RuntimeError("storage_publication_incomplete: resume standard wf_upgrade; receipt retained")
    verification = _run_upgrade_child(
        [_preferred_python(), str(SCRIPTS_DIR / "sqlite_storage_migration.py"),
         "--verify", str(root)], cwd=str(root), check=False, root=root, phase="storage-verify")
    if verification.returncode != 0:
        raise RuntimeError(_child_failure("storage_new_process_verification_failed: cleanup remains blocked", verification))


def _enforce_index_guard_before_children(root: Path) -> None:
    import upgrade_lib
    import upgrade_extensions
    lock = upgrade_lib.read_upgrade_lock(root) or {}
    ctx = UpgradeContext(root, lock.get("from_version"), lock.get("to_version"),
                         Path(lock["zip_path"]) if lock.get("zip_path") else None, True)
    upgrade_extensions.enforce_index_guard_handoff(ctx)


def phase_index_update(root: Path) -> bool:
    """Incremental index update — re-embeds only changed files.

    Auto-escalates to a full rebuild when chunker or embedding model version
    changed.  Use when source files have been edited but the format is stable.

    Returns True when the blocking all-layer publication was observed
    successful, False when the child exited non-zero (1u44n: the outcome is
    OBSERVED, not assumed; callers derive the summary field from it).
    """
    _enforce_index_guard_before_children(root)
    import sqlite_storage_migration
    migration_receipt = sqlite_storage_migration.read_receipt(root / ".wavefoundry/index")
    migration_pending = migration_receipt is not None and migration_receipt["state"] != "complete"
    rebuild_storage = migration_pending and migration_receipt.get("strategy") == "rebuild"
    if not _provision_upgrade_dependencies(root):
        if migration_pending:
            raise RuntimeError(_MIGRATION_DEPENDENCY_FAILURE.replace("wf setup", _setup_command(root)))
        return False
    migration_state = sqlite_storage_migration.detect(root / ".wavefoundry/index")
    if migration_state["migration_required"]:
        # Dependency provisioning stays on canonical setup, before native
        # conversion is imported. The reader remains migration-only. ensure_deps
        # stays: it repairs a venv that needs rebuilding, which the dependency
        # step's metadata precheck cannot see. A failure is classified like the
        # dependency step's and always raises here, before anything migrates
        # (wave 1zep5), whether or not a migration receipt is pending.
        import setup_index

        def _install_migration_dependencies() -> None:
            setup_index.ensure_deps(root)
            if not rebuild_storage and any(name in migration_state["legacy"] for name in ("docs.lance", "code.lance")):
                setup_index.ensure_migration_deps(root)

        if not _run_dependency_install(root, _install_migration_dependencies):
            raise RuntimeError(_MIGRATION_DEPENDENCY_FAILURE.replace("wf setup", _setup_command(root)))
        if rebuild_storage:
            # Validate the normal setup model path before replacing the live
            # database. This process must not attempt indexing a legacy store.
            import upgrade_lib
            model_lock = upgrade_lib.read_upgrade_lock(root) or {}
            model_env = dict(os.environ)
            if model_lock.get("embedded_source_proof"):
                import embedded_model_bundle
                embedded_model_bundle.validate_retained(root, model_lock["embedded_source_proof"])
            if model_lock.get("model_bundle_path"):
                model_env["WAVEFOUNDRY_MODEL_BUNDLE"] = str(model_lock["model_bundle_path"])
                model_env["WAVEFOUNDRY_MODEL_BUNDLE_MODEL_SET_VERSION"] = str(model_lock.get("model_bundle_model_set_version") or "")
            warm = _run_upgrade_child(
                [_preferred_python(), str(SCRIPTS_DIR / "setup_index.py"), "--root", str(root), "--prewarm-only"],
                cwd=str(root), check=False, env=model_env, root=root, phase="prewarm")
            if warm.returncode != 0:
                raise sqlite_storage_migration.MigrationRequired(
                    _child_failure("storage_rebuild_models_unavailable: model preflight failed; legacy sources and receipt retained", warm))
        sqlite_storage_migration.migrate_legacy(root)
    sqlite_storage_migration.begin_upgrade_publication(root)
    _log("\n── Phase 4: Index update ──")
    setup_script = SCRIPTS_DIR / "setup_index.py"
    if not setup_script.exists():
        if migration_pending:
            raise RuntimeError("storage_publication_unavailable: setup_index.py missing; receipt retained")
        _log("  setup_index.py not found — skipping index update.")
        return True

    _log("  Phase 4a: updating docs and code index layers (blocking) ...")
    grant_token = _index_child_publisher_grant(root)
    child_env = dict(os.environ)
    import upgrade_lib
    lock = upgrade_lib.read_upgrade_lock(root) or {}
    if lock.get("embedded_source_proof"):
        import embedded_model_bundle
        embedded_model_bundle.validate_retained(root, lock["embedded_source_proof"])
    if lock.get("model_bundle_path"):
        child_env["WAVEFOUNDRY_MODEL_BUNDLE"] = str(lock["model_bundle_path"])
        child_env["WAVEFOUNDRY_MODEL_BUNDLE_MODEL_SET_VERSION"] = str(lock.get("model_bundle_model_set_version") or "")
    if grant_token:
        child_env["WAVEFOUNDRY_UPGRADE_PUBLISHER_TOKEN"] = grant_token
    published = True
    _enforce_index_guard_before_children(root)
    result = _run_upgrade_child(
        [_preferred_python(), str(setup_script), "--root", str(root)] + (["--full"] if rebuild_storage else []),
        cwd=str(root),
        check=False,
        env=child_env, root=root, phase="index-update")
    if result.returncode != 0:
        message = _child_failure(f"Semantic index update exited {result.returncode}", result)
        if migration_pending:
            raise RuntimeError(message + " — storage migration retains its receipt and legacy sources")
        # 1u44n: OBSERVED failure, not a silent warning. The upgrade
        # continues (the documented recovery does not need a retained lock),
        # but the outcome propagates to the summary and MCP diagnostic.
        published = False
        _err(
            "Index publication FAILED: "
            + message
            + "; the semantic index epoch is incomplete. Recover with "
            "index_build, then confirm with index_health."
        )

    # Phase 4b: update the GRAPH index too (blocking; graph-only is fast, ~seconds,
    # no embedding). Symmetric with the semantic update: `--graph-only` (no --full)
    # is an UPDATE that auto-escalates to a full re-extract when GRAPH_BUILDER_VERSION
    # advanced (graph_indexer's version check) — so a graph-builder bump materializes
    # during the upgrade instead of waiting for the first-query lazy rebuild.
    _log("  Phase 4b: updating graph index (blocking) ...")
    followup_env = subprocess_util.utf8_child_env()
    # 1u44n: the blocking graph child is an upgrade-owned publisher, but the
    # DETACHED Phase 4c child below is NOT (it outlives the parent and the
    # lock). Strip the grant from the shared env and add it only to the graph
    # child's own copy, so the background child's environment carries no
    # publisher grant even when the pre_index_update bridge exported one.
    followup_env.pop("WAVEFOUNDRY_UPGRADE_PUBLISHER_TOKEN", None)
    graph_env = dict(followup_env)
    if grant_token:
        graph_env["WAVEFOUNDRY_UPGRADE_PUBLISHER_TOKEN"] = grant_token
    _enforce_index_guard_before_children(root)
    graph_result = _run_upgrade_child(
        [_preferred_python(), str(setup_script), "--root", str(root), "--graph-only"] + (["--full"] if rebuild_storage else []),
        cwd=str(root),
        check=False,
        env=graph_env, root=root, phase="graph-update")
    if graph_result.returncode != 0:
        if migration_pending:
            raise RuntimeError(_child_failure("Graph index update failed during storage migration; receipt and legacy sources retained", graph_result))
        # 1u44n recorded justification: the graph store sits outside the
        # semantic build epoch and the first-query rebuild remains its safety
        # net, so this stays a warning — it cannot produce a false-success
        # `index_update` field.
        _log(_child_failure(f"  ⚠  Graph index update exited {graph_result.returncode} — continuing (first-query rebuild remains the safety net).", graph_result))

    _log("  Phase 4c: skipped — the foreground setup pass published one complete docs+code semantic epoch.")
    migration_receipt = sqlite_storage_migration.read_receipt(root / ".wavefoundry/index")
    if published and migration_receipt is not None and migration_receipt["state"] in {"published", "verified", "cleanup_pending"}:
        sqlite_storage_migration.record_upgrade_publication(root)
        _verify_storage_publication(root)
    return published





def phase_index_rebuild(root: Path) -> bool:
    """Full index rebuild — re-embeds every file from scratch.

    Use when a chunker version bump, embedding model change, or index corruption
    requires starting fresh.  Prefer phase_index_update for normal upgrades.

    Returns True when the blocking all-layer publication was observed
    successful, False when the child exited non-zero (1u44n).
    """
    _enforce_index_guard_before_children(root)
    _log("\n── Phase 4: Index rebuild (full) ──")
    if not _provision_upgrade_dependencies(root):
        return False
    setup_script = SCRIPTS_DIR / "setup_index.py"
    if not setup_script.exists():
        _log("  setup_index.py not found — skipping index rebuild.")
        return True

    grant_token = _index_child_publisher_grant(root)
    rebuild_env = subprocess_util.utf8_child_env()
    # 1u44n: blocking children are upgrade-owned publishers; the DETACHED
    # Phase 4c child below is not. Grant only the blocking children.
    rebuild_env.pop("WAVEFOUNDRY_UPGRADE_PUBLISHER_TOKEN", None)
    blocking_env = dict(rebuild_env)
    if grant_token:
        blocking_env["WAVEFOUNDRY_UPGRADE_PUBLISHER_TOKEN"] = grant_token
    published = True
    _log("  Phase 4a: rebuilding docs and code index layers (blocking) ...")
    _enforce_index_guard_before_children(root)
    result = _run_upgrade_child(
        [_preferred_python(), str(setup_script), "--root", str(root), "--full"],
        cwd=str(root),
        check=False,
        env=blocking_env, root=root, phase="index-rebuild")
    if result.returncode != 0:
        # 1u44n: OBSERVED failure, not a silent warning (see phase_index_update).
        published = False
        _err(_child_failure(
            f"Index publication FAILED: Semantic index rebuild exited "
            f"{result.returncode}; the semantic index epoch is incomplete. "
            "Recover with index_build, then confirm with index_health.", result
        ))

    # Phase 4b: rebuild the GRAPH index too (blocking; fast, no embedding) —
    # symmetric with the semantic full rebuild.
    _log("  Phase 4b: rebuilding graph index (blocking) ...")
    _enforce_index_guard_before_children(root)
    graph_result = _run_upgrade_child(
        [_preferred_python(), str(setup_script), "--root", str(root), "--graph-only", "--full"],
        cwd=str(root),
        check=False,
        env=blocking_env, root=root, phase="graph-rebuild")
    if graph_result.returncode != 0:
        # 1u44n recorded justification: graph sits outside the semantic build
        # epoch; the first-query rebuild remains the safety net (warning only).
        _log(_child_failure(f"  ⚠  Graph index rebuild exited {graph_result.returncode} — continuing (first-query rebuild remains the safety net).", graph_result))

    _log(
        "  Phase 4c: skipped — the foreground setup pass already published "
        "one complete docs+code semantic epoch."
    )
    return published


# ── Phase 5 — Cleanup & summary ───────────────────────────────────────────────

def _cleanup_version_eligible(to_version: object) -> bool:
    """Stdlib-only SemVer precedence check for the 1.16 cleanup boundary."""
    if not isinstance(to_version, str):
        return False
    match = re.fullmatch(
        r"v?(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)"
        r"(?:-([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?"
        r"(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?",
        to_version,
    )
    if match is None:
        return False
    prerelease = match.group(4)
    if prerelease is not None and any(
        identifier.isdigit()
        and len(identifier) > 1
        and identifier.startswith("0")
        for identifier in prerelease.split(".")
    ):
        return False
    core = tuple(int(match.group(index)) for index in (1, 2, 3))
    # Any prerelease of 1.16.0 sorts below the stable cleanup boundary.  A
    # prerelease with a later core tuple (for example 1.16.1-rc.1) sorts above it.
    return core > (1, 16, 0) or (core == (1, 16, 0) and prerelease is None)


def _verified_active_model_authority(root: Path) -> tuple[str, str, str] | None:
    """Return canonical (docs model, code model, fingerprint), or fail closed."""
    del root  # Installed framework modules are authoritative in this fresh process.
    try:
        import indexer
        import model_bundle

        manifest = model_bundle.load_canonical_verification_manifest()
        if tuple(int(part) for part in str(manifest["model_set_version"]).split(".")) < (2,):
            return None
        if model_bundle.local_model_set_status() != "current":
            return None
        active_directories = {
            str(component.get("directory"))
            for component in manifest.get("components", [])
            if isinstance(component, dict)
        }
        if any(
            component in active_directories
            for components in _RETIRED_MODEL_ALLOWLIST.values()
            for component in components
        ):
            return None
        upstreams = {
            str(component.get("upstream"))
            for component in manifest.get("components", [])
            if isinstance(component, dict)
        }
        docs_model = str(indexer.DOCS_MODEL)
        code_model = str(indexer.CODE_MODEL)
        fingerprint = str(manifest["embedding_compatibility_fingerprint"])
        if (
            docs_model not in upstreams
            or code_model not in upstreams
            or fingerprint != str(indexer.EMBEDDING_MODEL_SET_FINGERPRINT)
        ):
            return None
        return docs_model, code_model, fingerprint
    except (ImportError, KeyError, OSError, TypeError, ValueError, RuntimeError):
        return None


def _semantic_epoch_matches_active_models(
    root: Path, authority: tuple[str, str, str]
) -> bool:
    """Validate one stable complete all-layer SQLite epoch."""
    try:
        import index_state_store

        index_dir = root / ".wavefoundry" / "index"
        token_before = index_state_store.build_epoch_token(index_dir)
        summary = index_state_store.read_build_summary(index_dir)
        token_after = index_state_store.build_epoch_token(index_dir)
    except (ImportError, OSError, RuntimeError, ValueError):
        return False
    if token_before is None or token_before != token_after or not isinstance(summary, dict):
        return False
    if not {"docs", "code"}.issubset(set(summary.get("content") or [])):
        return False
    versions = summary.get("model_versions")
    if not isinstance(versions, dict):
        return False
    docs_model, code_model, fingerprint = authority
    # Wave 1v454: the recorded identity fingerprint is CLASS-SCOPED. An int8 layer carries the
    # single-row encoding revision appended to the model-set fingerprint, because int8 vectors
    # changed with that encoding while full-class vectors did not. Comparing every layer against
    # the bare manifest fingerprint would therefore reject a perfectly current int8 epoch, and
    # this predicate gates the retired-model cleanup -- so a CPU-bound host would silently keep
    # the retired components forever. Derive the expectation per class through the indexer helper
    # that writes it, never a second copy of the rule. A framework that predates the helper keeps
    # the old bare comparison, which is correct for the identities that code writes.
    try:
        import indexer

        int8_revision = str(indexer.INT8_ENCODING_REVISION)
    except (AttributeError, ImportError):
        int8_revision = ""

    def expected_fingerprint_for(precision_class: str) -> str:
        # Derived from the AUTHORITY fingerprint (already verified equal to the indexer constant
        # by _verified_active_model_authority) rather than re-reading the constant, so this stays
        # correct for any authority the caller established. Only the revision token comes from
        # indexer, keeping one source of truth for it.
        if precision_class == "int8" and int8_revision:
            return f"{fingerprint}-{int8_revision}"
        return fingerprint
    for layer, expected_model in (("docs", docs_model), ("code", code_model)):
        value = versions.get(layer)
        if not isinstance(value, str):
            return False
        parts = value.rsplit("@", 2)
        if (
            len(parts) != 3
            or parts[0] != expected_model
            or parts[1] not in {"full", "int8"}
            or parts[2] != expected_fingerprint_for(parts[1])
        ):
            return False
    return True


def _file_sha256_no_follow(path: Path) -> str | None:
    try:
        if stat.S_ISLNK(path.lstat().st_mode) or not path.is_file():
            return None
        digest = hashlib.sha256()
        with path.open("rb") as source:
            for block in iter(lambda: source.read(1024 * 1024), b""):
                digest.update(block)
        return digest.hexdigest()
    except OSError:
        return None


def _legacy_custom_component_owned(component: Path) -> bool:
    """Verify the exact legacy marker domain plus referenced HF blobs."""
    try:
        if stat.S_ISLNK(component.lstat().st_mode) or not component.is_dir():
            return False
        marker_path = component / ".wavefoundry-model-bundle.json"
        marker = json.loads(marker_path.read_text(encoding="utf-8"))
    except (OSError, TypeError, ValueError):
        return False
    if not isinstance(marker, dict):
        return False
    files = marker.get("files")
    if (
        marker.get("model_set_version") != _RETIRED_V1_MODEL_SET_VERSION
        or marker.get("fingerprint") != _RETIRED_V1_FINGERPRINT
        or not isinstance(files, dict)
        or not files
    ):
        return False
    expected_paths: set[str] = set()
    referenced_blobs: set[str] = set()
    for relative, expected_hash in files.items():
        if (
            not isinstance(relative, str)
            or not isinstance(expected_hash, str)
            or Path(relative).is_absolute()
            or ".." in Path(relative).parts
            or not Path(relative).parts
            or Path(relative).parts[0] not in {"refs", "snapshots"}
        ):
            return False
        candidate = component / relative
        try:
            mode = candidate.lstat().st_mode
        except OSError:
            return False
        if stat.S_ISLNK(mode):
            try:
                target = os.readlink(candidate)
                resolved = (candidate.parent / target).resolve()
                blobs = (component / "blobs").resolve()
                resolved.relative_to(blobs)
                referenced_blobs.add(resolved.relative_to(component.resolve()).as_posix())
                digest = hashlib.sha256(resolved.read_bytes()).hexdigest()
            except (OSError, ValueError):
                return False
        else:
            digest = _file_sha256_no_follow(candidate)
        if digest != expected_hash:
            return False
        expected_paths.add(relative)
    actual_paths: set[str] = set()
    try:
        for candidate in component.rglob("*"):
            relative = candidate.relative_to(component).as_posix()
            mode = candidate.lstat().st_mode
            if stat.S_ISDIR(mode):
                continue
            actual_paths.add(relative)
    except OSError:
        return False
    allowed = expected_paths | referenced_blobs | {".wavefoundry-model-bundle.json"}
    return actual_paths == allowed


def _retired_cleanup_targets() -> list[tuple[str, str, Path, str]]:
    home_cache = Path.home() / ".wavefoundry" / "cache"
    roots: list[tuple[str, str, Path]] = [
        ("fastembed", "default", home_cache / "fastembed"),
        ("clean-onnx", "default", home_cache / "onnx-src"),
        ("static-onnx", "default", home_cache / "onnx"),
        ("coreml", "default", home_cache / "coreml"),
    ]
    for kind, env_name, default in (
        ("fastembed", "FASTEMBED_CACHE_PATH", home_cache / "fastembed"),
        ("clean-onnx", "WAVEFOUNDRY_ONNX_SRC_CACHE", home_cache / "onnx-src"),
    ):
        configured = os.environ.get(env_name)
        if configured:
            custom = Path(configured).expanduser()
            try:
                distinct = custom.resolve(strict=False) != default.resolve(strict=False)
            except OSError:
                distinct = True
            if distinct:
                roots.append((kind, "custom", custom))
    targets: list[tuple[str, str, Path, str]] = []
    for kind, scope, cache_root in roots:
        for component in _RETIRED_MODEL_ALLOWLIST[kind]:
            target_id = f"{kind}:{scope}:{component}"
            targets.append((target_id, scope, cache_root, component))
    return sorted(targets, key=lambda item: item[0])


def _remove_retired_component_no_follow(target: Path) -> str:
    """Fallback removal for hosts without fd-anchored deletion capabilities.

    1v0r0 repair (F1): native Windows never provides ``os.stat``/``os.unlink``
    in ``os.supports_dir_fd`` nor ``shutil.rmtree.avoids_symlink_attacks``, so
    failing on missing capabilities wedged every Windows upgrade. This path
    re-verifies the component with ``lstat`` immediately before removal.

    1v0r0 repair (F9/F10): it treats every reparse point (symlink OR junction)
    as a NODE to unlink rather than descend, and re-checks the top ``target``
    for a reparse point immediately before descent. A top-level directory
    swapped for a symlink or junction in the lstat-to-descent window is
    therefore refused rather than walked (the bare ``os.walk`` root followed
    such a swap because ``followlinks=False`` governs only sub-symlinks). A
    Windows junctions and other reparse points are classified from non-followed
    ``st_file_attributes`` metadata, including on Python 3.11 where junction
    convenience APIs do not exist, and unlinked as nodes instead of walked into. Regular files are unlinked
    and real subdirectories are removed with ``rmdir`` only after their
    non-followed contents are gone. The check-to-use guarantee is narrower than
    the fd-anchored path by design: a residual window remains between the
    pre-descent re-check and the ``scandir`` that follows it.
    """
    from sqlite_storage_migration import _is_link_or_reparse

    def _unlink_node(node: Path) -> None:
        # Remove a reparse point (symlink OR junction) as a NODE without
        # following it. A Windows junction / directory symlink is removed with
        # ``rmdir``; a file symlink with ``unlink``. Try ``rmdir`` first, then
        # fall back to ``unlink``; a genuine failure raises and is mapped to
        # ``failed`` by the caller.
        try:
            os.rmdir(node)
        except OSError:
            os.unlink(node)

    def _remove_tree(directory: Path) -> None:
        # Manual bottom-up recursion. Every reparse point (symlink or junction,
        # file or dir) is unlinked as a node; only a real subdirectory is
        # recursed into and then ``rmdir``'d; a regular file is unlinked.
        if _is_link_or_reparse(directory.lstat()):
            raise OSError("directory changed to a reparse point before descent")
        with os.scandir(directory) as scan:
            entries = list(scan)
        for entry in entries:
            entry_path = Path(entry.path)
            entry_stat = entry_path.lstat()
            if _is_link_or_reparse(entry_stat):
                _unlink_node(entry_path)
            elif stat.S_ISDIR(entry_stat.st_mode):
                _remove_tree(entry_path)
                os.rmdir(entry_path)
            else:
                os.unlink(entry_path)

    try:
        target_stat = target.lstat()
    except FileNotFoundError:
        return "absent"
    except OSError:
        return "failed"
    try:
        if _is_link_or_reparse(target_stat):
            _unlink_node(target)
            return "removed"
        if not stat.S_ISDIR(target_stat.st_mode):
            return "unowned"
        # Re-lstat the top target immediately before descent: refuse a
        # directory that has become a symlink or junction in the
        # entry-lstat -> descent window instead of walking (and following) it.
        pre_descent = target.lstat()
        if _is_link_or_reparse(pre_descent):
            return "failed"
        _remove_tree(target)
        os.rmdir(target)
    except FileNotFoundError:
        return "absent"
    except (NotImplementedError, OSError, TypeError):
        return "failed"
    return "removed"


def _inspect_retired_component(
    cache_root: Path, component: str, custom: bool, *, ownership_root: Path | None = None,
) -> str | tuple[os.stat_result, os.stat_result]:
    """Return a refusal or the non-followed identities that removal must recheck."""
    # 1v0r0 repair (F5): allowlisted component keys are flat directory names.
    # Refuse any separator- or traversal-shaped key BEFORE the first
    # filesystem access; a non-flat key could ride the dir_fd anchor to
    # entries outside the cache root.
    if (
        not component
        or component in {".", ".."}
        or "/" in component
        or "\\" in component
        or ".." in Path(component).parts
    ):
        return "unowned"
    from sqlite_storage_migration import _is_link_or_reparse, _is_reparse
    target = cache_root / component
    try:
        if ownership_root is not None:
            # Migration supplies its resolved, receipt-validated repository.
            # A redirected profile above that boundary is not owned storage;
            # every descendant between it and the index still must be real.
            boundary = ownership_root.absolute()
            relative = cache_root.absolute().relative_to(boundary)
            for depth in range(1, len(relative.parts) + 1):
                if _is_link_or_reparse(boundary.joinpath(*relative.parts[:depth]).lstat()):
                    return "unowned"
        elif any(_is_reparse(parent.lstat()) for parent in cache_root.absolute().parents):
            # Shared model-cache cleanup retains its original ancestry policy.
            return "unowned"
        root_stat = cache_root.lstat()
    except FileNotFoundError:
        return "absent"
    except (OSError, ValueError):
        return "unowned"
    if _is_link_or_reparse(root_stat) or not stat.S_ISDIR(root_stat.st_mode):
        return "unowned"
    try:
        target.relative_to(cache_root)
        target_stat = target.lstat()
    except FileNotFoundError:
        return "absent"
    except (OSError, ValueError):
        return "unowned"
    if not (_is_link_or_reparse(target_stat) or stat.S_ISDIR(target_stat.st_mode)):
        return "unowned"
    if custom and not _legacy_custom_component_owned(target):
        return "unowned"
    return root_stat, target_stat


def _preview_retired_model_cleanup(to_version: object) -> dict[str, Any]:
    result = _retired_model_cleanup_result("dry_run")
    planned: list[str] = []
    result["retired_model_cleanup_planned"] = planned
    if not _cleanup_version_eligible(to_version):
        _log("Retired model cleanup will not run for this target version.")
        return result
    for target_id, scope, cache_root, component in _retired_cleanup_targets():
        check = _inspect_retired_component(cache_root, component, scope == "custom")
        if not isinstance(check, str):
            planned.append(target_id)
    _log("Retired models eligible for shared-cache cleanup under the installed runner's allowlist:")
    for target_id in planned:
        _log(f"  - {target_id}")
    if not planned:
        _log("  (none)")
    _log("Apply checks the active model set and index epoch after reindexing.")
    return result


def _remove_retired_component(cache_root: Path, component: str, custom: bool,
                              *, ownership_root: Path | None = None) -> str:
    """Return removed/absent/unowned/failed without exposing filesystem data."""
    check = _inspect_retired_component(cache_root, component, custom, ownership_root=ownership_root)
    if isinstance(check, str):
        return check
    root_stat, target_stat = check
    target = cache_root / component
    root_fd: int | None = None
    try:
        # The cache root is mutable operator-controlled state. Anchor the
        # destructive operation to the exact directory inode that was checked;
        # a path-based rmtree here lets a concurrent rename+symlink substitution
        # redirect cleanup outside the cache.
        if (
            os.stat not in os.supports_dir_fd
            or os.unlink not in os.supports_dir_fd
            or not getattr(shutil.rmtree, "avoids_symlink_attacks", False)
        ):
            # 1v0r0 repair (F1): the fd-anchored capabilities are permanently
            # unavailable on native Windows; use the revalidated no-follow
            # fallback instead of wedging every upgrade on those hosts. The
            # fd-anchored path below remains the primary whenever the
            # capabilities exist.
            return _remove_retired_component_no_follow(target)
        flags = os.O_RDONLY
        flags |= getattr(os, "O_DIRECTORY", 0)
        flags |= getattr(os, "O_NOFOLLOW", 0)
        root_fd = os.open(cache_root, flags)
        opened_root = os.fstat(root_fd)
        if not os.path.samestat(root_stat, opened_root):
            return "unowned"
        anchored_target = os.stat(component, dir_fd=root_fd, follow_symlinks=False)
        if not os.path.samestat(target_stat, anchored_target):
            return "unowned"
        if stat.S_ISLNK(anchored_target.st_mode):
            os.unlink(component, dir_fd=root_fd)
        elif stat.S_ISDIR(anchored_target.st_mode):
            shutil.rmtree(component, dir_fd=root_fd)
        else:
            return "unowned"
    except FileNotFoundError:
        return "absent"
    except (NotImplementedError, OSError, TypeError):
        return "failed"
    finally:
        if root_fd is not None:
            os.close(root_fd)
    return "removed"


def _run_retired_model_cleanup(root: Path, to_version: object) -> dict[str, Any]:
    """Remove only retired Wavefoundry-owned components after durable proof."""
    result = _retired_model_cleanup_result()
    authority = _verified_active_model_authority(root)
    if (
        not _cleanup_version_eligible(to_version)
        or authority is None
        or not _semantic_epoch_matches_active_models(root, authority)
    ):
        return result
    for target_id, scope, cache_root, component in _retired_cleanup_targets():
        outcome = _remove_retired_component(cache_root, component, scope == "custom")
        key = f"retired_model_cleanup_{outcome}"
        if outcome == "failed":
            result[key].append(f"{target_id}|remove_failed")
        else:
            result[key].append(target_id)
    for key in _RETIRED_MODEL_CLEANUP_KEYS[1:]:
        result[key] = sorted(set(result[key]))
    result["retired_model_cleanup_status"] = (
        "failed" if result["retired_model_cleanup_failed"] else "complete"
    )
    return result


# Wave 1z1vs: readiness reasons that mean "try again in a moment", typically the
# post-upgrade reindex writing the index while cleanup assesses it.
_TRANSIENT_SETUP_REASONS = frozenset({"inputs_changed", "probe_timeout"})
_SETUP_BASELINE_RETRY_WAITS = (2.0, 5.0, 10.0)


def _setup_result_is_transient(result: dict) -> bool:
    """An indeterminate result whose every reason is transient; no reasons is not."""
    reasons = result.get("reasons") or []
    return (result.get("status") == "indeterminate" and bool(reasons)
            and all(isinstance(r, dict) and r.get("code") in _TRANSIENT_SETUP_REASONS for r in reasons))


def _record_setup_baseline(root: Path, *, sleep=None, stamp: bool = True) -> dict | None:
    """Refresh the advisory setup stamp after a successful upgrade (wave 1yzcz).

    Runs only on phase_cleanup's success path, after the upgrade lock is removed,
    in the standalone new-code ``--cleanup`` process. The stamp is written only
    when a live assessment (ignoring the old stamp) is ready, and an existing
    readable stamp is kept when its compared environment differs from the current
    one, so an operator environment change the live checks cannot see is not
    hidden. Any failure is logged and never fails the upgrade. An indeterminate
    result whose reasons are all transient is retried up to three more times
    (wave 1z1vs).

    Wave 1zfd9: returns the assessment (``None`` when it could not run) for the
    summary's setup fields; ``stamp=False`` assesses without writing the stamp.

    Wave 1zu53: when the live result is ready but no stamp is written, the
    returned assessment is the stamp-aware one, which is what every later
    readiness check reports against the stamp left in place.
    """
    try:
        import setup_readiness
        import time

        sleep = sleep or time.sleep

        def assess(**kwargs) -> dict:
            result = setup_readiness.assess_setup(root, **kwargs)
            # Wave 1z1vs: a transient result (the reindex still writing) is retried a
            # bounded number of times; anything else is judged on the first attempt.
            for wait in _SETUP_BASELINE_RETRY_WAITS:
                if not _setup_result_is_transient(result):
                    break
                sleep(wait)
                result = setup_readiness.assess_setup(root, **kwargs)
            return result

        identity = setup_readiness.capture_loaded_identity()
        result = assess(use_stamp=False)
        status = result.get("status")
        if status != "ready":
            command = _setup_command(root) if status == "action_required" else _setup_command(root, "--check")
            _log(f"  Setup baseline not recorded (setup readiness: {status}); run `{command}`.")
            return result
        if not stamp:
            return assess()
        prior = setup_readiness.read_setup_stamp(root)
        if prior is not None and (
            setup_readiness.projected_environment(prior.get("environment"))
            != setup_readiness.projected_environment(setup_readiness._environment_identity())
        ):
            _log(
                ("  Setup baseline not recorded: the environment differs from the one setup "
                "last recorded; run `wf setup`.").replace("wf setup", _setup_command(root))
            )
            return assess()
        setup_readiness.write_setup_stamp(root, provenance="upgrade", identity=identity)
        _log("  Setup baseline recorded.")
        return result
    except Exception as exc:  # the stamp is advisory; never fail the upgrade on it
        _log(f"  ⚠  Setup baseline not recorded: {exc}; run `{_setup_command(root, '--check')}`.")
        return None


def phase_cleanup(
    root: Path,
    from_version: str | None,
    to_version: str | None,
    zip_path: Path | None,
    pruned_count: int,
    ran_index_rebuild: bool,
    failed_phase: str | None = None,
    lock_present: bool = True,
    review_sidecar_cleanup: dict | None = None,
    index_update_failed: bool = False,
    retired_model_cleanup: dict | None = None,
    dependency_provisioning_failed: bool = False,
) -> None:
    import upgrade_lib
    import sqlite_storage_migration

    _log("\n── Phase 5: Cleanup ──")
    if not lock_present:
        # Wave 1p44o — there is no upgrade lock to clean up. Do NOT print an
        # all-defaults "Upgrade complete" summary (Version: (none) → (unknown),
        # Files pruned: 0) as if a real upgrade had happened; that misleads the
        # operator into thinking a phantom upgrade completed.
        _log("  ⚠  No upgrade lock found — nothing to clean up.")
        _log("     The upgrade may not have run, or cleanup already completed.")
        return

    lock_state = upgrade_lib.read_upgrade_lock(root) or {}
    verified_pack_identity = lock_state.get("verified_pack_identity")
    if not isinstance(verified_pack_identity, dict):
        verified_pack_identity = _VERIFIED_PACK_IDENTITIES.get(str(zip_path))
    restart_pending = bool(lock_state.get("dashboard_restart_pending"))
    restart_port = lock_state.get("dashboard_restart_port")
    # Wave 1u2b0: cleanup usually runs in a DIFFERENT process from the render, so the
    # in-process delta carrier is None here and the operator would lose the permissions
    # consent line from the human summary. Adopt the record the rendering process
    # persisted (read BEFORE the lock is removed below). A dict is the only shape the
    # summary builder accepts; anything else degrades to "no claim".
    _cl_baseline_drift = _lifecycle_baseline_findings(root)
    _cl_permissions = lock_state.get(_PERMISSIONS_DELTA_LOCK_FIELD)
    _cl_skill_delivery = _skill_delivery_fields(lock_state.get("skill_delivery"))
    if not isinstance(_cl_permissions, dict):
        _cl_permissions = None
    if failed_phase:
        _log(
            f"  Upgrade lock retained — it carries a failure marker (phase: "
            f"{failed_phase}) and the tree may be half-replaced."
        )
        if restart_pending:
            _log(
                "  Dashboard restart intent retained; it will run only after a "
                "successful recovery cleanup."
            )
        if failed_phase == "docs_gate":
            _log(
                f"  Resolve the docs findings, run {_docs_resume_command()}, then "
                "--update-index and --cleanup."
            )
        elif failed_phase == POST_DOCS_GATE_PHASE:
            _log(
                "  The docs gate passed and a later step failed. Run "
                f"{_docs_resume_command()}, then --update-index and --cleanup."
            )
        elif failed_phase == "review_sidecar_cleanup":
            _log(
                "  Stop the dashboard and every attached MCP/agent host, then "
                "re-run the full upgrade."
            )
        elif failed_phase == "retired_model_cleanup":
            _log(
                "  Resolve the failure on the reported exact component "
                "(commonly permissions, ownership, or a file held open by "
                "another process), then retry wf_upgrade(phase='cleanup')."
            )
        else:
            _log("  Re-run the full upgrade to restore a clean state.")
        _print_operator_summary(
            from_version=from_version,
            to_version=to_version,
            zip_path=zip_path,
            pruned_count=pruned_count,
            ran_index_rebuild=ran_index_rebuild,
            failed_phase=failed_phase,
            root=root,
            review_sidecar_cleanup=review_sidecar_cleanup,
            lifecycle_baseline_drift=_cl_baseline_drift,
            permissions_delta=_cl_permissions, skill_delivery=_cl_skill_delivery,
            index_update_failed=index_update_failed,
            retired_model_cleanup=retired_model_cleanup,
            dependency_provisioning_failed=dependency_provisioning_failed,
        )
        raise SystemExit(1)

    # Storage format failures and missing new-process verification are fatal,
    # unlike ordinary historical index failures. Do this before lock removal.
    sqlite_storage_migration.cleanup_legacy(root)
    staging_receipt = root / ".wavefoundry/index/upgrade-index-staging-receipt.json"
    try:
        retained_entry = staging_receipt.lstat()
    except FileNotFoundError:
        pass
    else:
        import contained_files
        contained_files.unlink_contained(root, staging_receipt,
            expected_identity=(retained_entry.st_dev, retained_entry.st_ino))

    if restart_pending:
        try:
            import dashboard_handlers

            previous = os.environ.get("WAVEFOUNDRY_SUPPRESS_DASHBOARD_BROWSER")
            os.environ["WAVEFOUNDRY_SUPPRESS_DASHBOARD_BROWSER"] = "1"
            try:
                restart = dashboard_handlers.wf_start_dashboard_response(
                    root,
                    port=restart_port if isinstance(restart_port, int) else None,
                )
            finally:
                if previous is None:
                    os.environ.pop("WAVEFOUNDRY_SUPPRESS_DASHBOARD_BROWSER", None)
                else:
                    os.environ["WAVEFOUNDRY_SUPPRESS_DASHBOARD_BROWSER"] = previous
            if restart.get("status") != "ok":
                raise RuntimeError("dashboard restart returned an error")
            upgrade_lib.update_upgrade_lock(root, dashboard_restart_pending=False)
            _log("  Dashboard restarted on the pre-upgrade port.")
        except Exception as exc:
            upgrade_lib.update_upgrade_lock(
                root,
                failed_phase="dashboard_restart",
                failed_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),
            )
            _err(
                f"Dashboard restart failed; upgrade lock retained for recovery: {exc}"
            )
            raise SystemExit(1)

    guard_record = lock_state.get("index_guard_handoff")
    if isinstance(guard_record, dict) and "durable_pack" in guard_record:
        import upgrade_extensions
        if (index_update_failed or lock_state.get("index_publication_failed")
                or not lock_state.get("index_rebuilt_at")
                or guard_record.get("hosts_stopped_confirmed") is not True):
            _err("Owned continuation archive retained: index/host completion is not proven.")
            raise SystemExit(1)
        # Re-read after fatal storage/dashboard obligations; terminal proof must
        # bind the same owned file before its deliberately irreversible unlink.
        completed_lock = upgrade_lib.read_upgrade_lock(root) or {}
        guard_record = completed_lock.get("index_guard_handoff")
        try:
            upgrade_extensions.validate_index_guard_durable_pack(root, completed_lock)
            guard_record["terminal_cleanup"] = {
                "version": 1, "state": "fatal_obligations_complete",
                "proof": dict(guard_record["durable_pack"]), "storage_cleanup_complete": True,
                "dashboard_restart_complete": True, "fatal_cleanup_complete": True,
            }
            if not upgrade_lib.update_upgrade_lock(root, index_guard_handoff=guard_record):
                raise ValueError("index_guard_terminal_checkpoint_write_failed")
            completed_lock = upgrade_lib.read_upgrade_lock(root)
            upgrade_extensions.finalize_index_guard_terminal_cleanup(root, completed_lock, _cleanup_verified_pack)
        except (OSError, ValueError) as exc:
            _err(f"Owned archive cleanup failed; checkpoint retained for --cleanup retry: {exc}")
            raise SystemExit(1) from None
    elif not upgrade_lib.remove_upgrade_lock(root):
        _err("Upgrade checkpoint removal failed; retry --cleanup.")
        raise SystemExit(1)
    import embedded_model_bundle
    embedded_proof = lock_state.get("embedded_source_proof")
    retained_reasons = []
    if embedded_proof and not embedded_model_bundle.cleanup(root, embedded_proof, on_retain=retained_reasons.append):
        reason = retained_reasons[-1] if retained_reasons else "cleanup could not prove ownership or remove it"
        _log(f"  Owned embedded archive retained — {reason}.")
    _log("  Upgrade lock removed — dashboard will trigger post-upgrade reindex.")
    _remove_bridge_rollback_record(root)

    _warn_if_background_code_incomplete(root)
    _warn_if_migration_errors(root)
    # 1p5ik: remove the deprecated framework/index/ HERE, in cleanup (after the index rebuild), not
    # earlier in the prune phase. A live index "update" can run on the OLD code during the upgrade —
    # before the new code is in effect — and re-create framework/index/; only after the rebuild lands
    # on the new code (which never touches it) is removal durable. manifest-prune can't remove it
    # (its `.lance` files were never in MANIFEST), so this explicit step is the only thing that does.
    _remove_deprecated_framework_index(root)

    # Wave 1p601: map regen is decoupled from the index build, so a fresh upgrade
    # would otherwise never generate docs/references/codebase-map.md (field report).
    # Regenerate it once here, after the index phase, fail-safe — a generator error
    # must never fail the upgrade. ``generate_safe`` is change-only/idempotent.
    _regenerate_codebase_map_on_upgrade(root)
    # End-of-upgrade lifecycle-policy backstop (operator directive): Phase 2c
    # already provisioned scheme v2 earlier in the pipeline; re-verify here at
    # reconciliation time and heal via the idempotent materialization if it
    # somehow did not land (soft failure, out-of-band edit, or a transition
    # upgrade that ran an older pipeline without Phase 2c).
    _ensure_lifecycle_policy_backstop(root)
    # Wave 1zfd9: assess even when the index update failed (without stamping),
    # so the summary carries the setup state and its recommended command.
    stamp_baseline = not index_update_failed and not dependency_provisioning_failed
    setup_assessment = _record_setup_baseline(root, stamp=stamp_baseline)
    if not stamp_baseline:
        _log(("  Setup baseline not recorded (index update did not complete); run `wf setup`.").replace("wf setup", _setup_command(root)))

    try:
        _print_operator_summary(
            from_version=from_version,
            to_version=to_version,
            zip_path=zip_path,
            pruned_count=pruned_count,
            ran_index_rebuild=ran_index_rebuild,
            failed_phase=failed_phase,
            root=root,
            review_sidecar_cleanup=review_sidecar_cleanup,
            lifecycle_baseline_drift=_cl_baseline_drift,
            permissions_delta=_cl_permissions, skill_delivery=_cl_skill_delivery,
            index_update_failed=index_update_failed,
            retired_model_cleanup=retired_model_cleanup,
            setup_assessment=setup_assessment,
            dependency_provisioning_failed=dependency_provisioning_failed,
        )
    except Exception as exc:
        # Optional prose/serialization faults cannot undo observed publication
        # or prevent owned-resource cleanup. Recovery uses already held facts.
        summary = _build_upgrade_summary(
            from_version, to_version, zip_path, pruned_count, ran_index_rebuild,
            failed_phase, [], root=root, review_sidecar_cleanup=review_sidecar_cleanup,
            lifecycle_baseline_drift=_cl_baseline_drift,
            permissions_delta=_cl_permissions, skill_delivery=_cl_skill_delivery,
            index_update_failed=index_update_failed,
            retired_model_cleanup=retired_model_cleanup, setup_assessment=setup_assessment,
            dependency_provisioning_failed=dependency_provisioning_failed, cleanup_complete=True)
        summary.update(_report_fields(_empty_reporting("error", "emitter_" + type(exc).__name__)))
        summary[SUMMARY_SCHEMA_KEY] = SUMMARY_SCHEMA_VERSION
        _emit_summary_line(summary)
    finally:
        # Embedded archives have their own proof and were handled above.
        # A distinct staged copy still needs its own identity check.
        if not (isinstance(embedded_proof, dict) and embedded_proof.get("path") == str(zip_path)):
            _cleanup_verified_pack(zip_path, verified_pack_identity)


def _ensure_lifecycle_policy_backstop(root: Path) -> None:
    """Reconciliation-time re-check that the scheme-v2 lifecycle policy landed.

    Calls the idempotent ``materialize_lifecycle_policy``: a repo Phase 2c
    already provisioned is a no-op; an un-provisioned repo (Phase 2c soft
    failure, out-of-band edit mid-upgrade, or a transition upgrade whose old
    pipeline predated Phase 2c) is healed here. Fail-safe — a backstop error
    must never fail cleanup; it degrades to a loud pointer at the recovery
    command.
    """
    try:
        msg = materialize_lifecycle_policy(root)
    except RuntimeError as exc:
        _log(
            f"  ⚠  Lifecycle policy check: {exc}\n"
            "     Fix the config, then run `wf upgrade --materialize-lifecycle-policy`."
        )
        return
    if "left unchanged" in msg:
        _log("  Lifecycle policy check: scheme v2 present — OK.")
    else:
        _log(f"  Lifecycle policy check (backstop healed): {msg}")


def _regenerate_codebase_map_on_upgrade(root: Path) -> None:
    """Fail-safe one-shot codebase-map regen on upgrade (wave 1p601).

    Map regen is decoupled from the index build, so a fresh upgrade would never
    produce docs/references/codebase-map.md without this explicit call. Loaded via
    importlib (registered in sys.modules so dataclass annotations resolve); all
    exceptions are swallowed — regenerating the map must NEVER fail the upgrade.
    """
    try:
        import importlib.util as _ilu

        mod = sys.modules.get("gen_codebase_map")
        if mod is None:
            spec = _ilu.spec_from_file_location(
                "gen_codebase_map", SCRIPTS_DIR / "gen_codebase_map.py"
            )
            if not (spec and spec.loader):
                return
            mod = _ilu.module_from_spec(spec)
            sys.modules["gen_codebase_map"] = mod
            spec.loader.exec_module(mod)
        if mod.generate_safe(root):
            _log("  Codebase map refreshed → docs/references/codebase-map.md")
    except Exception as exc:  # noqa: BLE001 — fail-safe: never break the upgrade
        _log(f"  Codebase map refresh skipped ({exc}).")


BRIDGE_ROLLBACK_RECORD = ".wavefoundry/framework/BRIDGE-ROLLBACK.json"


def _remove_bridge_rollback_record(root: Path) -> None:
    """Remove the protocol bridge's rollback record once the upgrade succeeded (change 2134y).

    Called only after the upgrade lock is released, so a failed or interrupted
    run (which exits earlier with the lock retained) keeps the record as
    evidence for recovery. Same-protocol upgrades never write one. Removal
    goes through the contained file operations, so a symlink or other
    non-regular entry at the path is refused and left in place; a refusal
    only warns, because the upgrade itself has already succeeded.
    """
    root = Path(root).resolve()  # the root itself is trusted; containment applies below it
    record = root / BRIDGE_ROLLBACK_RECORD
    try:
        entry = record.lstat()
    except FileNotFoundError:
        return
    except OSError as exc:
        _log(f"  Warning: bridge rollback record could not be inspected and was left in place ({exc}).")
        return
    import contained_files
    try:
        contained_files.unlink_contained(root, record, expected_identity=(entry.st_dev, entry.st_ino))
    except FileNotFoundError:
        return
    except OSError as exc:  # includes contained_files.ContainedFileRefused
        _log(f"  Warning: bridge rollback record was left in place ({exc}); remove {BRIDGE_ROLLBACK_RECORD} by hand.")
        return
    _log("  Bridge rollback record removed.")


def _warn_if_background_code_incomplete(root: Path) -> None:
    """H1 (Phase 4b reliability): warn when the BACKGROUND code re-embed left the code layer behind the
    (synchronously-built) docs layer — the silent-failure case (status 'idle', code chunker stale) the
    JS/TS team hit on p4g3/p4su. A stale code layer must not be mistaken for a finished upgrade."""
    meta = _read_index_build_meta(root)
    if not meta:
        return
    cv = meta.get("chunker_versions") or {}
    docs_v, code_v = cv.get("docs"), cv.get("code")
    if docs_v and code_v and str(docs_v) != str(code_v):
        _log(
            f"  ⚠  Code index chunker version ({code_v}) is still BEHIND the docs layer ({docs_v}) — "
            "the background code build (Phase 4b) may have failed or not yet finished."
        )
        _log(
            "     Check .wavefoundry/logs/project-background-build.log + project-upgrade-bgcode.log, "
            "then run: index_build(content='code', mode='rebuild')"
        )


def _below_upgrade_floor(from_version: str) -> bool:
    """1p5do: True when ``from_version`` is below ``SUPPORTED_UPGRADE_FLOOR`` or is unparseable
    (``compare_versions`` raises ValueError) — in both cases we can't confirm the pruned migration
    chain covers the transition, so the caller warns."""
    from check_version import compare_versions
    try:
        return compare_versions(from_version, SUPPORTED_UPGRADE_FLOOR) == "downgrade"
    except ValueError:
        return True


def _warn_if_no_version_baseline(pre_extract: dict, root: Path) -> bool:
    """1p5do: when an index exists but there is no version baseline to compare against (index/graph
    state absent or unreadable), _detect_version_transitions can't detect a bump and would go silent
    exactly when the rebuild signal matters most. Surface it anyway. Returns True when it warned."""
    if not pre_extract and (root / ".wavefoundry" / "index").is_dir():
        _log(
            "\n⚠  No framework version baseline found (index/graph state absent) — cannot "
            "detect version transitions. Phase 4 may run a full re-embed / graph re-extract."
        )
        return True
    return False


def _warn_if_migration_errors(root: Path) -> None:
    """1p5do: the post_extract migrations (convergence + 1.4→1.5) isolate their own failures to a
    report log and continue WITHOUT setting ``failed_phase``, so the summary can read 'Docs gate:
    PASSED' over a partially-failed migration. Scan the real (non-preview) migration logs for
    ``ERROR:`` records and surface a warning pointing at them so a green summary can't mask them."""
    import glob as _glob
    logs_dir = root / ".wavefoundry" / "logs"
    if not logs_dir.is_dir():
        return
    flagged: set[str] = set()
    for pattern in ("upgrade-migration-*.log", "upgrade-convergence-migration.log"):
        for path_str in _glob.glob(str(logs_dir / pattern)):
            name = Path(path_str).name
            if ".preview." in name:  # dry-run preview reports are not real migrations
                continue
            try:
                text = Path(path_str).read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            if any("ERROR:" in line for line in text.splitlines()):
                flagged.add(name)
    if flagged:
        _log(
            "  ⚠  Migration log(s) recorded ERROR entries: " + ", ".join(sorted(flagged)) + ". "
            "The tree may be PARTIALLY MIGRATED despite a passed docs gate — review "
            ".wavefoundry/logs/ and resolve before treating this upgrade as complete."
        )


# Wave 1zeyo (1zeyn): the failed phase for a crash after the docs gate passed
# and before the historical-memory checkpoint is recorded (the post_docs_gate
# hook or the memory bootstrap). ``awaiting_memory_validation`` stays reserved
# for the real memory pause, which always arms ``action_required``.
POST_DOCS_GATE_PHASE = "post_docs_gate"


def _is_post_docs_gate_failure(lock: dict | None) -> bool:
    """True for a retained lock whose upgrade failed after the docs gate passed.

    Also recognises the label a pre-1.28 runner writes for the same crash: the
    memory-pause name, but with the docs gate complete and no armed
    ``action_required`` (a real pause always writes both ``action_required``
    and ``current_phase: awaiting_memory_validation``). The retired label is
    recovery provenance only; continuation performs no memory work.
    """
    if not isinstance(lock, dict):
        return False
    failed_phase = lock.get("failed_phase")
    if failed_phase == POST_DOCS_GATE_PHASE:
        return True
    return (
        failed_phase == "awaiting_memory_validation"
        and lock.get("current_phase") == "docs_gate_complete"
        and not lock.get("action_required")
    )


def _docs_gate_summary_line(failed_phase: str | None) -> str:
    """Render the 'Docs gate:' summary value from real lock state (wave 1p44o).

    Replaces a previously hardcoded ``PASSED`` constant. ``failed_phase`` is the
    failure marker read from the upgrade lock:

    - ``None``       → the upgrade reached cleanup without a recorded failure → PASSED.
    - ``"docs_gate"`` → the docs gate itself failed → FAILED.
    - ``"post_docs_gate"`` → the gate passed and a later step failed → PASSED.
    - any other phase → the upgrade failed before the docs gate ran → NOT RUN.
    """
    if failed_phase is None or failed_phase == POST_DOCS_GATE_PHASE:
        return "PASSED"
    if failed_phase == "docs_gate":
        return "FAILED"
    return f"NOT RUN (upgrade failed at phase: {failed_phase})"


def _is_major_or_minor_upgrade(from_version: str | None, to_version: str | None) -> bool:
    """True when ``from_version`` → ``to_version`` is a major or minor bump.

    Wave 1p5tk. Fully fail-safe: any unparseable/absent version returns False so
    the caller stays quiet rather than recommending on noise. Never raises.
    """
    if not from_version or not to_version:
        return False
    try:
        from check_version import _to_version

        old = _to_version(from_version)
        new = _to_version(to_version)
    except Exception:
        return False
    # major or minor changed (patch-only bumps and downgrades are excluded).
    return new[:2] != old[:2] and new > old


def _config_review_recommendation_lines(
    from_version: str | None, to_version: str | None
) -> list[str]:
    """Recommendation to evaluate the Framework Config Review on a major/minor upgrade.

    Wave 1p5tk. Stateless (no marker/threshold) — surfaced on every major/minor
    upgrade; the owner decides each time. Recommend-only; never blocks the upgrade.
    Returns [] (silent) on patch upgrades or any parse failure.
    """
    try:
        if not _is_major_or_minor_upgrade(from_version, to_version):
            return []
        return [
            "",
            f"Config review recommended (major/minor upgrade {from_version} → {to_version}):",
            "  A senior/principal architect or engineer should evaluate whether to run the",
            "  Framework Config Review (docs/prompts/framework-config-review.prompt.md) to audit",
            "  and retire stale agent config. Optional, human-initiated — it does not block anything.",
        ]
    except Exception:
        return []


def _repair_declaring_scaffold_on_resume(root: Path) -> list[str]:
    """Reach the scaffold repair from the resume path, which runs no hooks.

    ``--resume-after-gate`` re-enters only ``phase_docs_gate``; it builds no
    extension module and has no zip to load one from, so the ``pre_docs_gate``
    repair is unavailable there by construction. Resume is also the ONLY path
    a repository that already halted on a declaring scaffold can travel, so
    without this call the scaffold rule would permanently strand exactly the
    repositories it exists to protect.

    Safe to call unconditionally: the repair is a no-op when the scaffold
    declares nothing, and never fatal.
    """

    try:
        import upgrade_extensions  # noqa: PLC0415 — post-extraction by construction
    except Exception:  # noqa: BLE001
        return []
    repair = getattr(upgrade_extensions, "repair_declaring_scaffold", None)
    if repair is None:
        return []
    try:
        return repair(root) or []
    except Exception as exc:  # noqa: BLE001 — advisory, never blocks a resume
        _log(f"  ⚠  scaffold repair skipped on resume: {exc}")
        return []


def _reporting_budget() -> float:
    try:
        requested = float(os.environ.get(_REPORTING_BUDGET_ENV, _REPORTING_WORK_SECONDS))
        return min(_REPORTING_WORK_SECONDS, max(0.0, requested))
    except ValueError:
        return _REPORTING_WORK_SECONDS


def _empty_reporting(state="incomplete", reason="not_assessed") -> dict:
    return {"reconciliation": [], "host_permission_flags": [], "renderer_provenance_flags": [],
            "reconciliation_state": state, "reconciliation_reason": reason[:160],
            "reconciliation_last_path": "", "reconciliation_last_stage": "start",
            "reconciliation_elapsed": 0.0, "reconciliation_visited_entries": 0,
            "reconciliation_eligible_files": 0, "reconciliation_read_files": 0,
            "reconciliation_read_bytes": 0, "reconciliation_candidates": 0,
            "disposition_diagnostics": [], "renderer_warnings": [],
            "agent_surface_integrity": {"available": False, "finding_count": 0},
            "work_root": _not_reported_work_root(reason)}


def _report_fields(report):
    # Change 23phc: the leftover work fields ride with the reporting fields so
    # every summary emit site carries them.
    return {**{key: value for key, value in report.items() if key.startswith("reconciliation_")},
            **_work_root_fields(report),
            **report.get("delivery_coverage", {"delivery_coverage_state": "not_assessed"})}


def _produce_reconciliation_report(root: Path) -> int:
    """Owned, non-publishing worker. Parent enforces the hard timeout."""
    import reconcile_scan
    budget = _reporting_budget()
    started = time.monotonic()
    progress_path = os.environ.get(_REPORTING_PROGRESS_ENV)
    last_coordinate = None
    last_persisted_elapsed = -1.0
    def progress(value):
        # No text/matches/contents, only bounded relative coordinates and counts.
        # Checkpoints remain per-line; durable progress does not need per-line I/O.
        nonlocal last_coordinate, last_persisted_elapsed
        if not progress_path or value["last_stage"] == "candidate":
            return
        coordinate = (value["last_path"], value["last_stage"])
        elapsed = value["elapsed"]
        if coordinate != last_coordinate or elapsed - last_persisted_elapsed >= .1:
            Path(progress_path).write_text(json.dumps(value), encoding="utf-8", newline="\n")
            last_coordinate = coordinate
            last_persisted_elapsed = elapsed
    if not hasattr(reconcile_scan, "scan_repo_result"):
        # Compatibility fixture/older scanner: the owned parent still enforces
        # its deadline, and malformed tuple shapes fail rather than look clean.
        report = _empty_reporting("complete", "")
        channels = _run_reconciliation_scan(root)
        for key, values in zip(("reconciliation", "host_permission_flags", "renderer_provenance_flags"), channels):
            report[key] = values
        report["renderer_warnings"] = _run_renderer_warning_scan(root)
        report["work_root"] = _run_work_root_inventory(root)
        report["delivery_coverage"] = _run_delivery_coverage(root)
        print(json.dumps(report, ensure_ascii=False), flush=True)
        return 0
    result = (reconcile_scan.ScanResult(state="incomplete", reasons=["upgrade_failed"])
              if os.environ.get("WAVEFOUNDRY_REPORTING_SKIP_SCAN") == "1" else
              reconcile_scan.scan_repo_result(
                  root, limits=reconcile_scan.ScanLimits(seconds=budget), progress=progress))
    report = _empty_reporting(result.state, ",".join(result.reasons))
    for key in ("reconciliation", "host_permission_flags", "renderer_provenance_flags"):
        report[key] = [ref.as_dict() for ref in getattr(result, key)]
    for key in ("last_path", "last_stage", "elapsed", "visited_entries", "eligible_files", "read_files", "read_bytes", "candidates"):
        report["reconciliation_" + key] = getattr(result, key)
    # Change 23phc: entry-bounded and metadata-only, so it runs before the
    # time-budgeted diagnostics below.
    report["work_root"] = _run_work_root_inventory(root)
    if time.monotonic() - started < budget:
        report["delivery_coverage"] = _run_delivery_coverage(root)
    if time.monotonic() - started < budget:
        report["disposition_diagnostics"] = reconcile_scan.disposition_diagnostics(root, findings=result.findings)
    if time.monotonic() - started < budget:
        report["renderer_warnings"] = _run_renderer_warning_scan(root)
    if time.monotonic() - started < budget:
        report["agent_surface_integrity"] = _run_agent_surface_integrity_scan(root)
    print(json.dumps(report, ensure_ascii=False), flush=True)
    return 0


def _collect_reconciliation_report(root: Path | None, *, budget_s=None, skip_scan=False) -> dict:
    """One owned child for all optional scans/diagnostics; no fallback rescan."""
    if root is None:
        return _empty_reporting()
    started = time.monotonic()
    budget = _reporting_budget() if budget_s is None else max(0.0, min(_REPORTING_WORK_SECONDS, budget_s))
    report = _empty_reporting()
    with tempfile.TemporaryDirectory(prefix="wf-report-") as td:
        progress_path = Path(td) / "progress.json"
        env = subprocess_util.utf8_child_env()
        env.pop("WAVEFOUNDRY_UPGRADE_PUBLISHER_TOKEN", None)
        env.pop("PYTHONPYCACHEPREFIX", None)
        env["WAVEFOUNDRY_REPORTING_SKIP_SCAN"] = "1" if skip_scan else "0"
        env[_REPORTING_PROGRESS_ENV] = str(progress_path)
        env[_REPORTING_BUDGET_ENV] = str(max(0.0, budget - (time.monotonic() - started)))
        try:
            remaining = budget - (time.monotonic() - started)
            if remaining <= 0:
                raise subprocess.TimeoutExpired("reporting", budget)
            child = subprocess_util.run_with_tree_kill(
                [_preferred_python(), "-B", str(Path(__file__).resolve()),
                 "--reconciliation-report", "--root", str(root)],
                cwd=str(root), env=env, capture_output=True, text=True,
                check=False, timeout=remaining)
            if child.returncode:
                report = _empty_reporting("error", "worker_exit_" + str(child.returncode))
            else:
                parsed = json.loads(child.stdout)
                if not isinstance(parsed, dict) or parsed.get("reconciliation_state") not in ("complete", "incomplete", "error"):
                    raise ValueError("report protocol")
                report = parsed
        except subprocess.TimeoutExpired:
            report = _empty_reporting("incomplete", "reporting_timeout")
        except Exception as exc:
            report = _empty_reporting("error", "reporting_" + type(exc).__name__)
        if report["reconciliation_state"] != "complete":
            try:
                with progress_path.open("rb") as stream:
                    progress = json.loads(stream.read(4096))
                for key in ("last_path", "last_stage", "elapsed", "visited_entries", "eligible_files", "read_files", "read_bytes", "candidates"):
                    if key in progress:
                        report["reconciliation_" + key] = progress[key]
            except (OSError, ValueError):
                pass
    report["reconciliation_elapsed"] = time.monotonic() - started
    return report


def _run_reconciliation_scan(
    root: Path | None,
) -> tuple[list[dict], list[dict], list[dict]]:
    """Wave 1p8et / 1p8o5 / 1u2az: run the shipped retired-surface reconciliation scan over *root*.

    Returns ``(reconciliation, host_permission_flags, renderer_provenance_flags)``, three lists of
    ``{file, line, retired_surface, matched, suggested}`` dicts (report-only — the scan never mutates
    any file):

    * ``reconciliation`` — stale refs in editable repo docs/prompts/configs/scripts (the agent edits).
    * ``host_permission_flags`` — stale refs in host permission/allow-rule files the agent cannot
      self-edit under host auto-mode guards (flagged for the operator; wave 1p8o5).
    * ``renderer_provenance_flags``: stale allow rules in `.claude/settings.json` that the
      permissions renderer recorded emitting (wave 1u2az): these SELF-HEAL at the next
      upgrade/install permissions render; no operator edit needed.

    Returns ``([], [], [])`` only when *root* is None. Import and scan errors propagate;
    the owned reporting boundary converts them into explicit error state.
    """
    if root is None:
        return [], [], []
    import reconcile_scan
    reconciliation, host_perm, renderer_prov = reconcile_scan.scan_repo_channels(root)
    return ([ref.as_dict() for ref in reconciliation],
            [ref.as_dict() for ref in host_perm],
            [ref.as_dict() for ref in renderer_prov])


def _run_reconciliation_disposition_diagnostics(root: Path | None) -> list[dict]:
    """Return store-level reconciliation states without altering the three finding channels."""

    if root is None:
        return []
    try:
        import reconcile_scan

        return reconcile_scan.disposition_diagnostics(root)
    except Exception:  # noqa: BLE001 — diagnostics remain report-only and fail-safe
        return []


def _run_renderer_warning_scan(root: Path | None) -> list[dict]:
    """1v4mt: surface the renderer's warn-and-skip findings in the summary.

    ``reconcile_review_protocol_surfaces`` leaves a carrier untouched and prints
    one stderr line when its ``wave:executable-review-evidence`` markers are
    malformed. Downstream that line sat among roughly 90 gardener lines, absent
    from ``data.summary``, with ``failed_phase: null``, and four reviewer role
    docs silently received no protocol updates from 1.13.0 through 1.16.1.

    The finding is RE-DERIVED here rather than scraped from the renderer
    subprocess's stderr: the condition is a property of the tree, so a read-only
    rescan reports it without any cross-process plumbing, exactly as
    ``_run_reconciliation_scan`` above already does for its channels.

    It is derived from ``render_agent_surfaces``, NOT from the docs-lint
    validator that gates the same condition. This module is a mandatory feature
    module under ``upgrade_protocol``, whose ``_validate_imports`` admits only
    top-level pack modules, and ``wave_lint_lib`` is a package. Importing it
    here fails the pack protocol, and the fix for that is to derive the finding
    from an admitted module rather than to disguise the import. Both paths still
    bottom out in one disposition: ``_upsert_review_protocol_region`` returning
    ``None``.

    Runtime tracking warnings use the same canonical census as the renderer.
    Failures remain advisory and do not claim that Git tracking is clean.
    """
    if root is None:
        return []
    warnings = []
    try:
        import render_agent_surfaces

        warnings = [
            {
                "channel": "review-protocol",
                "file": destination,
                "detail": (
                    f"{destination}: review-protocol markers are malformed, so the "
                    "render SKIPPED this carrier and its content did not update; "
                    "these do NOT self-heal — repair the markers, then re-render"
                ),
            }
            for destination in (
                render_agent_surfaces.review_protocol_carriers_skipped_by_render(root)
            )
        ]
    except Exception:  # noqa: BLE001 — fail-safe: a scan fault must never break the upgrade
        pass
    try:
        import render_platform_surfaces

        warnings.extend(render_platform_surfaces.tracked_runtime_diagnostics(root))
    except Exception:  # advisory summary must survive an unavailable renderer
        warnings.append({"channel": "tracked-runtime-inspection", "file": ".gitignore",
                         "detail": "Tracked runtime inspection unavailable; retry wf render-surfaces. "
                         "No Git tracking was changed."})
    return warnings


def _run_agent_surface_integrity_scan(root: Path | None) -> dict:
    """Read-only advisory duplicate-role scan for the upgrade summary."""
    if root is None:
        return {"available": False, "finding_count": 0}
    try:
        import agent_surface_integrity
        return agent_surface_integrity.audit_agent_surfaces(root)
    except Exception:  # noqa: BLE001
        return {"available": False, "finding_count": 0}


def _run_delivery_coverage(root: Path) -> dict:
    if os.environ.get("WAVEFOUNDRY_REPORTING_SKIP_SCAN") == "1":
        return {"delivery_coverage_state": "not_assessed"}
    try:
        import lifecycle_gate_support
        return lifecycle_gate_support.open_delivery_coverage(root)
    except Exception as exc:  # Reporting must not change the upgrade outcome.
        return {"delivery_coverage_state": "incomplete", "delivery_coverage_limitations": [
            {"reason": "inspection_" + type(exc).__name__}
        ]}


def _delivery_coverage_lines(summary: dict) -> list[str]:
    state = summary.get("delivery_coverage_state", "not_assessed")
    if state == "not_assessed":
        return ["Delivery approval coverage was not assessed."]
    import vocabulary_profile

    affected = summary.get("delivery_coverage_affected", [])
    noun = vocabulary_profile.tier_noun("container", plural=len(affected) != 1)
    lines = [f"Delivery approval coverage ({state}): {len(affected)} open {noun} identified with missing criterion status."]
    for row in affected:
        lines.append(f"  {row['path']!r}: " + ", ".join(row["signoff_keys"]))
    for row in summary.get("delivery_coverage_limitations", []):
        lines.append(f"  Coverage unknown: {row.get('path', '')!r} {row.get('signoff_key', '')} ({row['reason']})")
    if summary.get("delivery_coverage_action"):
        lines.append("  " + summary["delivery_coverage_action"])
    return lines


def _not_reported_work_root(reason: str) -> dict:
    return {"reported": False, "reason": reason[:160], "complete": False, "leftovers": [], "next_action": ""}


def _run_work_root_inventory(root: Path | None) -> dict:
    """Change 23phc: the leftover work folders for the upgrade report.

    Read-only, through the same inventory and classifier as close and
    wf_audit; deletes nothing. A process holding an older ``wave_work``
    without the inventory reports ``not_reported``; any error reports an
    incomplete result and never raises.
    """
    if root is None:
        return _not_reported_work_root("no_root")
    try:
        import wave_work
    except Exception as exc:  # noqa: BLE001
        return _not_reported_work_root("import_" + type(exc).__name__)
    if not hasattr(wave_work, "inventory_work_root"):
        return _not_reported_work_root("older_modules")
    try:
        inventory = wave_work.inventory_work_root(root)
    except Exception as exc:  # noqa: BLE001
        return _not_reported_work_root("inventory_" + type(exc).__name__)
    return {
        "reported": True,
        "reason": inventory.get("reason") or "",
        "complete": bool(inventory.get("complete")),
        "leftovers": [
            {"path": item.get("path"), "state": item.get("state"), "state_note": item.get("state_note") or "",
             "bytes": item.get("bytes"), "entries": item.get("entries"),
             "complete": bool(item.get("complete")), "reason": item.get("reason") or ""}
            for item in inventory.get("leftovers") or []
        ][:100],
        "next_action": inventory.get("next_action") or "",
    }


def _work_root_fields(report: dict) -> dict:
    """Flat summary fields (lists and scalars survive the response bounder)."""
    work_root = report.get("work_root")
    if not isinstance(work_root, dict):
        work_root = _not_reported_work_root("older_worker")
    if not work_root.get("reported"):
        state = "not_reported"
    else:
        state = "complete" if work_root.get("complete") else "incomplete"
    return {
        "work_root_state": state,
        "work_root_reason": str(work_root.get("reason") or "")[:160],
        "work_leftovers": list(work_root.get("leftovers") or []),
        "work_leftovers_next_action": str(work_root.get("next_action") or ""),
    }


def _work_root_summary_lines(summary: dict) -> list[str]:
    leftovers = summary.get("work_leftovers") or []
    lines: list[str] = []
    if leftovers:
        lines += ["", f"  Retained work: {len(leftovers)} leftover folder(s) under .wavefoundry/work/ (report only; nothing was deleted):"]
        for item in leftovers:
            size = f"{item.get('bytes')} logical bytes" + ("" if item.get("complete") else f" (lower bound: {item.get('reason')})")
            note = f"; {item['state_note']}" if item.get("state_note") else ""
            lines.append(f"    {item.get('path')}: {item.get('state')}, {size}{note}")
        if summary.get("work_leftovers_next_action"):
            lines.append("    " + summary["work_leftovers_next_action"])
    if summary.get("work_root_state") == "incomplete":
        lines.append(f"  Retained work: inventory incomplete ({summary.get('work_root_reason')}); counts are lower bounds.")
    return lines


def _reconciliation_recommendation_lines(
    from_version: str | None,
    to_version: str | None,
    findings: list[dict] | None = None,
    host_permission_flags: list[dict] | None = None,
    renderer_provenance_flags: list[dict] | None = None,
    disposition_diagnostics: list[dict] | None = None,
) -> list[str]:
    """Recommendation to reconcile local surfaces against changed/retired framework surfaces.

    Wave 1p7ww / 1p8et / 1p8kz. Runs on EVERY upgrade (operator direction — a patch or a same-version
    build-successor can change/retire a surface during testing); NOT gated to major/minor like its
    sibling ``_config_review_recommendation_lines``. The mechanical reconciliation (prune pack-removed files,
    re-render surfaces, re-heal the ``python`` symlink) is automatic in the upgrade phases; this
    surfaces the *local-surface* part agents must still judge: docs/configs/scripts in THIS repo that
    referenced a framework surface the bump changed or RETIRED.

    Wave 1p8et: when ``findings`` (from the shipped ``reconcile_scan`` helper) are supplied, this emits
    the ACTIONABLE ``file:line → suggested wf form`` list instead of the recommend-only prose — the
    scan replaces the prose. Report-only by default; never blocks. An empty findings list still emits
    the heading + a "no stale references found" line so the operator sees the scan ran. Returns []
    (silent) only on a parse failure.

    Wave 1p8o5: ``host_permission_flags`` (stale refs in host permission/allow-rule files the agent
    cannot self-edit) are emitted in a DISTINCT section so the operator — not the agent — makes those
    edits. They are never folded into the editable list above (seed-160 "flagged separately").

    Wave 1u2az: ``renderer_provenance_flags`` (stale allow rules the permissions renderer recorded
    emitting into `.claude/settings.json`) are emitted as a SELF-HEALING section: the next
    upgrade/install permissions render prunes/replaces them; nobody hand-edits these.
    """
    try:
        # Wave 1p8kz (operator direction): run on EVERY upgrade, not only major/minor. A patch — or a
        # same-version build-successor during testing — can change or RETIRE a surface, and the scan is
        # report-only + cheap + exclusion-aware, so there is no reason to skip it.
        lines = [
            "",
            f"Reconciliation scan ({from_version} → {to_version}) — report-only:",
            "  Local surfaces (docs, prompts, configs, scripts) that named a framework surface this",
            "  upgrade CHANGED or RETIRED — e.g. the 1.9.0 cutover retired the `.wavefoundry/bin/*`",
            "  wrappers in favor of the cross-OS `wf` dispatcher. Repair each live instruction below;",
            "  for truthful historical narrative, explicitly record its printed v2 key once as",
            "  `historical-record` in `docs/reconcile-dispositions.json`. Legacy 16-hex entries are",
            "  preserved but fail open: they never suppress and instead request v2 reclassification.",
            "  Duplicate v2 fingerprints and malformed or unknown keys also suppress nothing. The scan",
            "  never auto-fixes findings or rewrites the operator-owned disposition store.",
        ]
        if findings:
            for ref in findings:
                # Print the ACTUAL matched reference (ref['matched']) — the literal bin path or the
                # .py-join text — not an assumed `.wavefoundry/bin/<name>` form (wrong for joins).
                # Tolerate a missing 'matched' (fail-safe) by falling back to the retired name.
                matched = ref.get("matched") or f".wavefoundry/bin/{ref['retired_surface']}"
                disposition = ref.get("disposition_key")
                state = ref.get("disposition_state") or "unrecorded"
                suffix = (
                    f" [disposition_key: {disposition}] [disposition_state: {state}]"
                    if disposition
                    else f" [disposition_state: {state}]"
                )
                lines.append(
                    f"    {ref['file']}:{ref['line']} ({matched}) → {ref['suggested']}{suffix}"
                )
                if state == "legacy-reclassification-required" and disposition:
                    lines.append(
                        "      Verify this finding is historical, then add the proposed v2 key above; "
                        "the legacy entry remains unchanged and does not suppress."
                    )
                elif state in {"legacy-ambiguous", "v2-ambiguous"}:
                    lines.append(
                        "      Ambiguous identity: keep every candidate reported and make the source "
                        "text or heading context distinct before recording a v2 judgment."
                    )
        else:
            lines.append("    No stale retired-surface references found in local surfaces.")
        if disposition_diagnostics:
            lines.append("")
            lines.append("  Disposition-store diagnostics (read-only; store bytes unchanged):")
            for diagnostic in disposition_diagnostics:
                # Wave 215xx (215xw): a folder from reconcile_scan.excluded_dirs.
                if "excluded_directory" in diagnostic:
                    state = diagnostic.get("disposition_state") or "unrecorded"
                    line = f"    excluded directory {diagnostic['excluded_directory']} [{state}]"
                    if diagnostic.get("reason"):
                        line += f" reason={diagnostic['reason']}"
                    lines.append(line)
                    continue
                key = diagnostic.get("disposition_key") or "(missing key)"
                state = diagnostic.get("disposition_state") or "unrecorded"
                count = diagnostic.get("candidate_count", 0)
                lines.append(f"    {key} [{state}] candidates={count}")
                proposed = diagnostic.get("proposed_v2_keys") or []
                if proposed and state.startswith("legacy-"):
                    lines.append(
                        "      Reclassify explicitly after review with: " + ", ".join(proposed)
                    )
        # Wave 1p8o5 — host permission/allow-rule files: a SEPARATE operator-flag section. The agent
        # cannot self-edit these under host auto-mode guards; name each stale rule + the new wf form
        # and let the operator make the edit (seed-160). Only emit the section when there are hits.
        if host_permission_flags:
            lines.append("")
            lines.append(
                "  Host permission/allow-rule files (flag for the OPERATOR — agents cannot self-edit"
            )
            lines.append(
                "  these under host auto-mode guards). Name the stale rule + the new wf form:"
            )
            for ref in host_permission_flags:
                matched = ref.get("matched") or f".wavefoundry/bin/{ref['retired_surface']}"
                lines.append(
                    f"    {ref['file']}:{ref['line']} ({matched}) → {ref['suggested']}"
                )
        # Wave 1u2az, renderer-provenance allow rules: SELF-HEALING. These are stale
        # wavefoundry rules the permissions renderer recorded emitting; the next
        # upgrade/install permissions render prunes/replaces them automatically. A hit
        # here after this run's render usually means the render was skipped; no
        # manual edit either way.
        if renderer_provenance_flags:
            lines.append("")
            lines.append(
                "  Renderer-provenance allow rules (SELF-HEALING, no edit needed; the"
            )
            lines.append(
                "  upgrade/install permissions render prunes/replaces these automatically):"
            )
            for ref in renderer_provenance_flags:
                matched = ref.get("matched") or f".wavefoundry/bin/{ref['retired_surface']}"
                lines.append(
                    f"    {ref['file']}:{ref['line']} ({matched}) → {ref['suggested']}"
                )
        return lines
    except Exception:
        return []


def _historical_memory_report(root: Path) -> dict:
    import upgrade_lib
    import memory_backfill
    if root is None:
        return {"status": "unavailable", "reason": "root_not_provided", "next_step": memory_backfill.RETRY_REPORT}
    lock = upgrade_lib.read_upgrade_lock(root) or {}
    recorded = lock.get("historical_memory_report")
    if recorded is not None:
        return memory_backfill.project_historical_memory_report(recorded)
    return memory_backfill.historical_memory_report(root)


def _lifecycle_baseline_findings(root: Path | None) -> list[dict]:
    """Read captured facts only; never infer previous templates after extraction."""
    if root is None:
        return []
    import upgrade_lib
    state = upgrade_lib.read_upgrade_lock(root) or {}
    findings = state.get("lifecycle_baseline_drift")
    if isinstance(findings, list):
        return findings
    if state:
        return [{"channel": "lifecycle_baseline_drift", "file": "",
                 "detail": "baseline_unknown: no pre-extraction comparison captured; previous-template evidence unavailable",
                 "action": "preserve: Compare the files by hand before replacing anything."}]
    return []


def _spec_tool_permission_summary(root):
    if root is None:
        return {}
    import mcp_tool_roster
    import spec_tool_permissions
    routes = mcp_tool_roster.mcp_tool_extensions.spec_permission_routes()
    layers = spec_tool_permissions.assess_layers(root, routes, mcp_tool_roster.MCP_RULE_PREFIX)
    # Wave 24buu (24ax3): the Phase 1 render child migrates the repository
    # rules and records the verification; this reports what remains.
    return {"spec_tool_permission_holds": list(mcp_tool_roster.spec_permission_holds(root).values()),
            "spec_tool_permission_recommendations": list(layers["recommendations"]),
            "spec_tool_outside_layers": [f"{item['path']} ({item['state']})" for item in layers["outside_files"]]}


def _contract_migration_summary(root):
    if root is None or not os.path.lexists(root / "docs/specs"):
        return {}
    from contract_migration import recovery, remaining
    try:
        paths = remaining(root)
    except (ValueError, OSError) as error:
        return {"contract_migration_state": "incomplete", "contract_migration_reason": str(error),
                "contract_migration_preview": recovery(root)}
    if not paths:
        return {}
    return {"contract_migration_state": "available", "contract_migration_paths": paths,
            "contract_migration_count": len(paths), "contract_migration_preview": recovery(root)}


def _build_upgrade_summary(
    from_version: str | None,
    to_version: str | None,
    zip_path: Path | None,
    pruned_count: int,
    ran_index_rebuild: bool,
    failed_phase: str | None,
    reconciliation: list[dict],
    host_permission_flags: list[dict] | None = None,
    review_sidecar_cleanup: dict | None = None,
    renderer_provenance_flags: list[dict] | None = None,
    permissions_delta: dict | None = None,
    index_update_failed: bool = False,
    retired_model_cleanup: dict | None = None,
    renderer_warnings: list[dict] | None = None,
    reconciliation_disposition_diagnostics: list[dict] | None = None,
    setup_assessment: dict | None = None,
    dependency_provisioning_failed: bool = False,
    historical_memory: dict | None = None,
    lifecycle_baseline_drift: list[dict] | None = None,
    root: Path | None = None,
    skill_delivery: dict | None = None,
    cleanup_complete: bool = False,
) -> dict:
    """Wave 1p8eu — assemble the operator summary ONCE as a dict.

    ``ran_index_rebuild`` (wave 1u44n semantics): True means the Phase 4
    complete docs+code epoch publication was OBSERVED successful (the child
    exited zero and the epoch completed), never merely that the phase was attempted. Do not
    reintroduce a hardcoded ``True`` at any caller. ``index_update_failed``
    distinguishes an observed failed/refused publication from a phase that was
    not run at all; together they select the ``index_update`` value domain:
    success, "publication failed" (recover with ``index_build``, confirm with
    ``index_health``), or "not run".

    Both the human prose and the machine-readable sentinel line are rendered from this single dict so
    they cannot drift. Reuses ``_docs_gate_summary_line`` and ``_is_major_or_minor_upgrade`` (the
    computed values that agents previously regex-scraped from prose). ``reconciliation`` carries the
    1p8et scan findings in editable repo surfaces (``[]`` when the scan found nothing).

    Wave 1p8o5: ``host_permission_flags`` carries the DISTINCT host permission/allow-rule findings the
    agent cannot self-edit (operator must edit them). Additive — it never disturbs ``reconciliation``.

    ``review_sidecar_cleanup`` carries this run's 1.15 cutover counts (including the scoped
    ``restart_required`` boolean) into the machine-readable channel so ``wf_upgrade_response`` can
    suppress the in-process reload on cutover-active runs. ``None`` when the run recorded no
    cleanup counts (e.g. a pre-1.15 failure before Phase 2d).

    ``permissions_delta`` (wave 1u2b0) overrides the in-process ``_PERMISSIONS_DELTA`` carrier with
    a record persisted by an EARLIER process of the same upgrade (the `--cleanup` invocation passes
    the lock's copy). The delta is FLATTENED into ``permissions_added`` / ``permissions_removed``
    (lists, which the MCP response bounder pages instead of dropping) plus the scalars
    ``permissions_file`` / ``permissions_changed`` / ``permissions_unmanaged_present``; it is never
    emitted as a nested dict, because the bounder treats a dict as one scalar VALUE and drops the
    entire consent delta once it exceeds the per-value character cap — which the write tier does.
    ``permissions_changed`` is the tri-state: ``None`` when no permissions render ran for this
    upgrade at all (no consent claim to make), ``0`` when a render ran and changed nothing, and the
    added+removed count otherwise.
    """
    delta = permissions_delta if permissions_delta is not None else _PERMISSIONS_DELTA
    permissions_added = [str(rule) for rule in (delta or {}).get("added") or []]
    permissions_removed = [str(rule) for rule in (delta or {}).get("removed") or []]
    from render_platform_surfaces import codex_stop_guidance
    cleanup = _retired_model_cleanup_from_mapping(retired_model_cleanup)
    return {
        **codex_stop_guidance(root),
        **(_skill_delivery_fields(skill_delivery) if skill_delivery is not None else _read_skill_delivery(root)),
        **_contract_migration_summary(root),
        **_spec_tool_permission_summary(root),
        "historical_memory": historical_memory,
        "review_sidecar_cleanup": review_sidecar_cleanup,
        "from_version": from_version,
        "to_version": to_version,
        "zip_applied": zip_path.name if zip_path else None,
        "pruned_count": pruned_count,
        "cleanup_complete": cleanup_complete,
        "docs_gate": _docs_gate_summary_line(failed_phase),
        "index_update": (
            "docs and code layers complete"
            if ran_index_rebuild
            else (
                "not run: dependency provisioning failed; " + _setup_command(root)
                if dependency_provisioning_failed
                else (
                    "publication failed: semantic index epoch incomplete; run "
                    "index_build, then confirm with index_health"
                    if index_update_failed
                    else "not run — call with --update-index after editing pass"
                )
            )
        ),
        # Wave 1zfd9: flat fields (ADR 1u49j); produced by the new-code --cleanup
        # process, not_assessed in the primary-phase summary.
        "dependency_provisioning_failed": bool(dependency_provisioning_failed),
        **_setup_summary_fields(setup_assessment, root=root),
        "failed_phase": failed_phase,
        "is_major_or_minor": _is_major_or_minor_upgrade(from_version, to_version),
        "reconciliation": reconciliation,
        "reconciliation_disposition_diagnostics": (
            reconciliation_disposition_diagnostics or []
        ),
        "host_permission_flags": host_permission_flags or [],
        # 1u2az: stale allow rules inside the permissions renderer's provenance;
        # SELF-HEALING at the next upgrade/install permissions render.
        "renderer_provenance_flags": renderer_provenance_flags or [],
        # 1v4mt: surfaces the renderer's warn-and-skip findings, which were
        # previously stderr-only and therefore invisible to anything reading
        # this summary. NOT self-healing — a malformed marker pair stays
        # malformed until an operator repairs it.
        "renderer_warnings": renderer_warnings or [],
        "lifecycle_baseline_drift": lifecycle_baseline_drift or [],
        # 1u2az/1u2b0: this upgrade's rendered-permissions delta (the operator
        # consent point), FLATTENED so the response bounder pages the rule lists
        # instead of dropping a nested dict as one over-cap scalar.
        "permissions_file": (delta or {}).get("file"),
        "permissions_added": permissions_added,
        "permissions_removed": permissions_removed,
        "permissions_changed": (
            None if delta is None else len(permissions_added) + len(permissions_removed)
        ),
        # Roster-desired rules already present but operator-owned: the render
        # leaves them unmanaged by design, so they never self-heal on a rename.
        # None when the count could not be established.
        "permissions_unmanaged_present": (delta or {}).get("unmanaged_present"),
        # 1p8xl: pack-search locations skipped because they were unreadable (e.g. a TCC-sandboxed
        # ~/Downloads). Surfaced so the operator can acknowledge — and grant access + re-run if a
        # newer pack lives there. Empty when every location read cleanly.
        "skipped_scan_locations": list(_PACK_SCAN_SKIPPED),
        **cleanup,
    }


def _setup_summary_fields(result: dict | None, *, root=None) -> dict:
    """``setup_status``, ``setup_reasons`` and ``setup_command`` from a readiness result (wave 1zfd9)."""
    if not isinstance(result, dict):
        return {"setup_status": "not_assessed", "setup_reasons": [], "setup_command": None}
    status = str(result.get("status") or "indeterminate")
    reasons = [
        str(item.get("code"))
        for item in result.get("reasons") or []
        if isinstance(item, dict) and item.get("code")
    ]
    command = None
    command_argv = []
    command_dialect = None
    if status != "ready":
        for action in result.get("actions") or []:
            if not isinstance(action, dict):
                continue
            argv = action.get("argv") or []
            if argv:
                # Platform quoting, so a root with spaces stays one argument.
                import setup_readiness

                from setup_commands import command_shell
                command_argv = [str(part) for part in argv]
                command = setup_readiness.format_command(command_argv)
                command_dialect = command_shell()
                break
            if action.get("kind") == "restart":
                command = "restart the Wavefoundry host"
                break
        if command is None:
            from setup_commands import setup_recovery
            remedy = setup_recovery(root, "--check")
            command = remedy["recovery_usage"]
            command_argv = remedy["recovery_argv"]
            command_dialect = remedy["recovery_shell"]
    return {"setup_status": status, "setup_reasons": reasons, "setup_command": command,
            "setup_argv": command_argv, "setup_shell": command_dialect}


def _emit_summary_line(summary: dict) -> None:
    """Wave 1p8eu/1p8kz — emit the machine-readable summary sentinel (fail-safe).

    ``wf_upgrade_response`` parses this single line into ``data['summary']``. Rendered from the
    SAME ``_build_upgrade_summary`` dict everywhere (prose + sentinel + primary-phase emit) so they
    cannot drift."""
    try:
        _log(WAVE_UPGRADE_SUMMARY_SENTINEL + json.dumps(summary, ensure_ascii=False))
    except (TypeError, ValueError):
        pass


def _emit_primary_phase_summary(
    from_version: str | None,
    to_version: str | None,
    zip_path: Path | None,
    pruned_count: int,
    root: Path | None,
    review_sidecar_cleanup: dict | None = None,
    *,
    index_published: bool,
    degradation_marker: str | None = None,
    terminal: bool = True,
) -> None:
    """Wave 1p8kz — emit the structured summary sentinel at the end of the primary upgrade phase
    (phases 0–4, the default ``wf_upgrade()`` call) so agents get ``data['summary']`` — including
    the 1p8et reconciliation findings — without waiting for the separate ``--cleanup`` phase. The full
    human operator prose still prints only at cleanup (``phase_cleanup`` → ``_print_operator_summary``);
    this emits the sentinel only, to avoid duplicating the prose. Wave 1p8kz (operator direction): the
    reconciliation scan runs on EVERY upgrade — not only major/minor — since a patch or same-version
    build-successor can change/retire a surface during testing (the rendered surfaces it needs are in
    place by phase 1); fail-safe.

    The marked DEGRADATION FALLBACK of the delegated summary producer
    (`_emit_primary_summary_via_delegate_or_fallback`) uses already observed facts only, with
    no second scan or diagnostic run. Without a marker, reporting uses the owned,
    bounded worker. ``degradation_marker`` names the
    delegation failure class; when set, the summary carries ``SUMMARY_DEGRADATION_MARKER_KEY`` so
    the degradation is disclosed, and it NEVER carries ``SUMMARY_SCHEMA_KEY``: a fallback summary
    must not present itself as new-schema output."""
    report = (_empty_reporting("incomplete", degradation_marker)
              if degradation_marker else _collect_reconciliation_report(root))
    reconciliation = report["reconciliation"]
    host_permission_flags = report["host_permission_flags"]
    renderer_provenance_flags = report["renderer_provenance_flags"]
    disposition_diagnostics = report["disposition_diagnostics"]
    renderer_warnings = report["renderer_warnings"]
    summary = _build_upgrade_summary(
        root=root,
        lifecycle_baseline_drift=_lifecycle_baseline_findings(root),
        historical_memory=_historical_memory_report(root),
        from_version=from_version,
        to_version=to_version,
        zip_path=zip_path,
        pruned_count=pruned_count,
        # 1u44n: derived from the OBSERVED Phase 4 outcome the caller passes in
        # (required keyword — never assumed from the phase having run).
        ran_index_rebuild=index_published,
        # failed_phase=None is audit-and-justify (1u44n requirement 6): this
        # emit site is unreachable on failure — main() raises past it and the
        # failure summary is rendered by the cleanup path from the lock marker.
        failed_phase=None,
        reconciliation=reconciliation,
        reconciliation_disposition_diagnostics=disposition_diagnostics,
        host_permission_flags=host_permission_flags,
        review_sidecar_cleanup=review_sidecar_cleanup,
        renderer_provenance_flags=renderer_provenance_flags,
        renderer_warnings=renderer_warnings,
        index_update_failed=not index_published,
    )
    summary.update(_report_fields(report))
    if degradation_marker is not None:
        # 1u44o: disclose the degradation as a flat, small scalar so it survives
        # the response bounder on both the terminal-key path and (for a stale
        # server without the registration) the unknown-scalar budget path.
        summary[SUMMARY_DEGRADATION_MARKER_KEY] = degradation_marker
    if terminal:
        _emit_summary_line(summary)
    else:
        _log(json.dumps(summary, indent=2, ensure_ascii=False))


def _persist_skipped_scan_locations(root: Path) -> None:
    """Wave 1u44o: persist the parent-only summary fact to the upgrade lock.

    ``skipped_scan_locations`` (`_PACK_SCAN_SKIPPED`) is filled during the PARENT
    process's pack search; per-process permission grants make it non-rescannable
    from a child, so the delegated producer reads it from the lock. Fail-safe:
    a missing lock is a no-op (the child then degrades to ``[]``, matching its
    own empty module global)."""
    try:
        import upgrade_lib

        upgrade_lib.update_upgrade_lock(
            root, skipped_scan_locations=list(_PACK_SCAN_SKIPPED)
        )
    except Exception:  # noqa: BLE001 - a lock hiccup must never break the emit
        pass


def _delegated_summary_payload(
    root: Path,
    *,
    timeout_s: float = _SUMMARY_DELEGATE_TIMEOUT_S,
) -> tuple[str | None, str | None]:
    """Wave 1u44o: run the extracted tree's summary producer; return its payload.

    Spawns ``<tool-venv python> <root>/.wavefoundry/framework/scripts/upgrade_wavefoundry.py
    --emit-summary --root <root>`` (the pinned requirement-5 contract; see
    ``_emit_delegated_summary``), captures stdout, and returns
    ``(payload_json, None)`` on success or ``(None, degradation_reason)`` on any
    failure. ``payload_json`` is the BYTE-VERBATIM JSON payload text after the
    child's sentinel prefix; the caller re-emits it unchanged under the
    parent's own sentinel constant so the upgrade-log contract holds.

    Failure classes (each returns a marker-carrying reason, never raises):

    - ``entry_point_absent``: no producer script in the extracted tree;
    - ``spawn_failed: ...``: the subprocess could not be launched;
    - ``timeout_after_<N>s``: the pinned timeout expired;
    - ``exit_status_<N>``: non-zero child exit (includes an older extracted
      tree rejecting ``--emit-summary`` via argparse, exit 2; the realistic
      downgrade/old-pack case);
    - ``sentinel_missing_or_malformed``: no parseable sentinel dict in stdout;
    - ``unrecognized_schema_token_<T>``: the payload's ``summary_schema_version`` is
      not in ``_RECOGNIZED_SUMMARY_SCHEMAS`` (silent-drift guard: an unknown
      token is degradation, never new-schema output).
    """
    script = root / ".wavefoundry" / "framework" / "scripts" / "upgrade_wavefoundry.py"
    if not script.exists():
        return None, "entry_point_absent"
    cmd = [
        _preferred_python(),
        str(script),
        "--emit-summary",
        "--root",
        str(root),
    ]
    summary_env = subprocess_util.utf8_child_env()
    # The summary child reports; it never publishes. Same containment as the
    # detached index children (1u44n): no publisher grant in a non-publishing
    # child's environment.
    summary_env.pop("WAVEFOUNDRY_UPGRADE_PUBLISHER_TOKEN", None)
    summary_env.pop("PYTHONPYCACHEPREFIX", None)
    summary_env[_REPORTING_BUDGET_ENV] = str(min(_REPORTING_WORK_SECONDS, timeout_s))
    try:
        # Wave 1z8tr: a timeout ends the summary child's whole process tree.
        result = subprocess_util.run_with_tree_kill(
            cmd,
            env=summary_env,
            cwd=str(root),
            capture_output=True,
            text=True,
            check=False,
            timeout=timeout_s,
        )
    except subprocess.TimeoutExpired:
        return None, f"timeout_after_{math.ceil(timeout_s)}s"
    except Exception as exc:  # noqa: BLE001 - spawn failure degrades, never raises
        return None, f"spawn_failed: {type(exc).__name__}"
    if result.returncode != 0:
        return None, f"exit_status_{result.returncode}"
    payload: str | None = None
    for line in (result.stdout or "").splitlines():
        if line.startswith(WAVE_UPGRADE_SUMMARY_SENTINEL):
            payload = line[len(WAVE_UPGRADE_SUMMARY_SENTINEL):].strip()
    if not payload:
        return None, "sentinel_missing_or_malformed"
    try:
        parsed = json.loads(payload)
    except Exception:  # noqa: BLE001 - malformed JSON degrades
        return None, "sentinel_missing_or_malformed"
    if not isinstance(parsed, dict):
        return None, "sentinel_missing_or_malformed"
    token = parsed.get(SUMMARY_SCHEMA_KEY)
    if token not in _RECOGNIZED_SUMMARY_SCHEMAS:
        # Clamp the child-controlled value so an oversized drifted token cannot
        # push the marker past the server's per-value cap and silence the very
        # disclosure this branch exists to make.
        return None, f"unrecognized_schema_token_{token!r:.40}"
    return payload, None


def _emit_primary_summary_via_delegate_or_fallback(
    root: Path,
    from_version: str | None,
    to_version: str | None,
    zip_path: Path | None,
    pruned_count: int,
    review_sidecar_cleanup: dict | None = None,
    *,
    index_published: bool,
    timeout_s: float = _SUMMARY_DELEGATE_TIMEOUT_S,
    terminal: bool = True,
) -> None:
    """Wave 1u44o: the SINGLE primary-phase summary emit site (mutually exclusive).

    Persists the parent-only facts to the upgrade lock, then either:

    - re-emits the delegated producer's JSON payload byte-verbatim through
      ``_log`` under the parent's own ``WAVE_UPGRADE_SUMMARY_SENTINEL`` (the
      upgrade-log contract and the truncation hint pointing at ``log_path``
      depend on the sentinel flowing through ``_log``), or
    - falls back to the in-process ``_emit_primary_phase_summary`` with the
      degradation marker naming the failure class.

    Exactly one sentinel per run BY CONSTRUCTION: the two branches of one
    if/else at one call site; the server parser is last-sentinel-wins, so a
    successful delegate must never be followed by a fallback emit (and vice
    versa). Never fails the upgrade."""
    started = time.monotonic()
    _persist_skipped_scan_locations(root)
    remaining = max(0.001, min(timeout_s, _reporting_budget()) - (time.monotonic() - started))
    payload, degradation = _delegated_summary_payload(root, timeout_s=remaining)
    if payload is not None:
        returned = json.loads(payload)
        # Same-schema facts may not contradict this parent's observed outcome.
        # Missing additive fields remain legal for divergent/older producers.
        expected_index = "docs and code layers complete" if index_published else None
        mismatch = ("index_update" in returned and
                    ((index_published and returned["index_update"] != expected_index) or
                     (not index_published and returned["index_update"] == "docs and code layers complete")))
        if _PERMISSIONS_DELTA is not None:
            mismatch = mismatch or any(
                key in returned and returned[key] != value for key, value in {
                    "permissions_added": _PERMISSIONS_DELTA.get("added") or [],
                    "permissions_removed": _PERMISSIONS_DELTA.get("removed") or []}.items())
        if mismatch:
            payload, degradation = None, "parent_fact_mismatch"
    if payload is not None:
        if terminal:
            _log(WAVE_UPGRADE_SUMMARY_SENTINEL + payload)
        else:
            _log(json.dumps(returned, indent=2, ensure_ascii=False))
    else:
        _emit_primary_phase_summary(
            from_version,
            to_version,
            zip_path,
            pruned_count,
            root,
            review_sidecar_cleanup=review_sidecar_cleanup,
            index_published=index_published,
            degradation_marker=degradation or "delegation_failed",
            terminal=terminal,
        )


def _emit_delegated_summary(root: Path) -> int:
    """``--emit-summary``: the delegated primary-phase summary producer (wave 1u44o).

    PINNED COMPATIBILITY CONTRACT (old-calls-new; pinned since 1.15.0). Every
    fielded runner that ships wave 1u44o invokes this entry point on the
    FRESHLY EXTRACTED tree on every future upgrade, forever. The pins are a
    tripwire against SILENT drift, not an unpassable boundary: additive
    evolution needs no ceremony; deliberate breaking evolution is supported by
    bumping ``SUMMARY_SCHEMA_VERSION`` (old parents then route to marked
    degradation for their transition run instead of mis-parsing) and updating
    the permanent contract test in the same change. Only a SILENT rename or
    reshape of the flag, argv, sentinel prefix, or token is blocked: the
    contract test (`tests/test_upgrade_wavefoundry.py`
    DelegatedSummaryContractTests) exists to catch accidental drift and fails
    on any unversioned change.

    - **Identity:** the fixed standalone flag ``--emit-summary`` on
      ``upgrade_wavefoundry.py`` (precedent: ``--update-index`` / ``--cleanup``).
      NOT a hook (hook failures abort the upgrade with exit 3) and NOT an
      in-process import (the pg1a cross-version defect mechanism).
    - **Input:** ``--root`` argv plus the upgrade lock as the state carrier.
      Old-schema locks are tolerated: every read is a defaulted ``.get``, so a
      FROM runner that predates any newer lock field still gets a valid summary.
    - **Output:** exactly one stdout line
      ``WAVE_UPGRADE_SUMMARY_JSON:{json}`` whose payload carries
      ``summary_schema_version: SUMMARY_SCHEMA_VERSION``. The upgrade log is NOT written
      here; the parent captures stdout and re-emits the payload through its own
      ``_log``.
    - **Failure semantics:** any error exits non-zero; the parent degrades to
      its own in-process summary with a disclosure marker (never fails the
      upgrade).
    - **Import surface:** stdlib-only at module import time for this module and
      everything it imports; runnable under the FROM version's tool venv against
      a partially upgraded target; no dependence on post-upgrade state
      (published index, completed docs gate, memory checkpoints).
    """
    started = time.monotonic()
    import upgrade_lib

    lock = upgrade_lib.read_upgrade_lock(root) or {}
    from_version = lock.get("from_version")
    to_version = lock.get("to_version")
    recorded_zip = lock.get("zip_path")
    pruned = lock.get("pruned_count")
    review_sidecar = lock.get("review_sidecar_cleanup")
    permissions_delta = lock.get(_PERMISSIONS_DELTA_LOCK_FIELD)
    skipped = lock.get("skipped_scan_locations")
    # The owned worker imports reconcile_scan from the extracted tree, the same
    # code version as this producer, preserving the version-coherent scan shape.
    report = _collect_reconciliation_report(root, budget_s=max(0.0, _reporting_budget() - (time.monotonic() - started)))
    reconciliation = report["reconciliation"]
    host_permission_flags = report["host_permission_flags"]
    renderer_provenance_flags = report["renderer_provenance_flags"]
    disposition_diagnostics = report["disposition_diagnostics"]
    renderer_warnings = report["renderer_warnings"]
    summary = _build_upgrade_summary(
        root=root,
        lifecycle_baseline_drift=_lifecycle_baseline_findings(root),
        historical_memory=_historical_memory_report(root),
        from_version=from_version if isinstance(from_version, str) else None,
        to_version=to_version if isinstance(to_version, str) else None,
        zip_path=Path(str(recorded_zip)) if recorded_zip else None,
        pruned_count=pruned if isinstance(pruned, int) else 0,
        # Same observed-outcome semantics as the parent emit: the lock was
        # stamped by _record_index_publication_outcome before the delegation.
        ran_index_rebuild=bool(lock.get("index_rebuilt_at")),
        # The primary emit site is unreachable on failure (main() raises past
        # it); the audit-and-justify None matches _emit_primary_phase_summary.
        failed_phase=None,
        reconciliation=reconciliation,
        reconciliation_disposition_diagnostics=disposition_diagnostics,
        host_permission_flags=host_permission_flags,
        review_sidecar_cleanup=(
            review_sidecar if isinstance(review_sidecar, dict) else None
        ),
        renderer_provenance_flags=renderer_provenance_flags,
        renderer_warnings=renderer_warnings,
        permissions_delta=(
            permissions_delta if isinstance(permissions_delta, dict) else None
        ),
        index_update_failed=bool(lock.get("index_publication_failed")),
        retired_model_cleanup=_retired_model_cleanup_from_mapping(lock),
        dependency_provisioning_failed=bool(lock.get("dependency_provisioning_failed")),
    )
    # Parent-only fact: the pack-search skip list lives in the PARENT's memory
    # (per-process permission grants make it non-rescannable here); the parent
    # persisted it to the lock before delegating. An old-schema lock without
    # the field degrades to []; matching this process's empty module global.
    summary["skipped_scan_locations"] = (
        [str(loc) for loc in skipped] if isinstance(skipped, list) else []
    )
    summary.update(_report_fields(report))
    summary[SUMMARY_SCHEMA_KEY] = SUMMARY_SCHEMA_VERSION
    print(
        WAVE_UPGRADE_SUMMARY_SENTINEL + json.dumps(summary, ensure_ascii=False),
        flush=True,
    )
    return 0


def _print_operator_summary(
    from_version: str | None,
    to_version: str | None,
    zip_path: Path | None,
    pruned_count: int,
    ran_index_rebuild: bool,
    failed_phase: str | None = None,
    root: Path | None = None,
    review_sidecar_cleanup: dict | None = None,
    permissions_delta: dict | None = None,
    index_update_failed: bool = False,
    retired_model_cleanup: dict | None = None,
    setup_assessment: dict | None = None,
    dependency_provisioning_failed: bool = False,
    lifecycle_baseline_drift: list[dict] | None = None,
    skill_delivery: dict | None = None,
) -> None:
    # Wave 1p8et/1p8kz: run the shipped retired-surface reconciliation scan on EVERY upgrade (operator
    # direction — a patch or same-version build-successor can change/retire a surface too), report-only
    # + fail-safe. Wave 1p8eu: build the summary dict ONCE so the prose + machine-readable sentinel
    # cannot drift.
    report = _collect_reconciliation_report(root, skip_scan=bool(failed_phase))
    reconciliation = report["reconciliation"]
    host_permission_flags = report["host_permission_flags"]
    renderer_provenance_flags = report["renderer_provenance_flags"]
    disposition_diagnostics = report["disposition_diagnostics"]
    renderer_warnings = report["renderer_warnings"]
    summary = _build_upgrade_summary(
        root=root,
        lifecycle_baseline_drift=(lifecycle_baseline_drift if lifecycle_baseline_drift is not None else _lifecycle_baseline_findings(root)),
        historical_memory=_historical_memory_report(root),
        from_version=from_version,
        to_version=to_version,
        zip_path=zip_path,
        pruned_count=pruned_count,
        ran_index_rebuild=ran_index_rebuild,
        failed_phase=failed_phase,
        reconciliation=reconciliation,
        reconciliation_disposition_diagnostics=disposition_diagnostics,
        host_permission_flags=host_permission_flags,
        review_sidecar_cleanup=review_sidecar_cleanup,
        renderer_provenance_flags=renderer_provenance_flags,
        renderer_warnings=renderer_warnings,
        permissions_delta=permissions_delta,
        skill_delivery=skill_delivery,
        index_update_failed=index_update_failed,
        retired_model_cleanup=retired_model_cleanup,
        setup_assessment=setup_assessment,
        dependency_provisioning_failed=dependency_provisioning_failed,
        cleanup_complete=failed_phase is None,
    )

    if summary.get("codex_stop_review"):
        _log(summary["codex_stop_review"])
    summary.update(_report_fields(report))
    if report["reconciliation_state"] != "complete":
        _log("  Reconciliation reporting " + report["reconciliation_state"] + ": " + report["reconciliation_reason"])
    from_str = from_version or "(none)"
    to_str = to_version or "(unknown)"
    _log("")
    if failed_phase:
        _log(f"Upgrade INCOMPLETE — failed during phase: {failed_phase}")
    else:
        _log("Upgrade complete")
    _log("Historical memory: " + json.dumps(summary.get("historical_memory"), sort_keys=True))
    for remedy in summary.get("spec_tool_permission_holds", []):
        _log("Withheld renamed tool: " + remedy)
    for advice in summary.get("spec_tool_permission_recommendations", []):
        _log("Recommended host rule: " + advice)
    if summary.get("spec_tool_permission_holds") or summary.get("spec_tool_permission_recommendations"):
        for layer in summary.get("spec_tool_outside_layers", []):
            _log("Host policy layer read: " + layer)
    if summary.get("contract_migration_preview"):
        _log("Review retained behavior contracts: " + summary["contract_migration_preview"])
    if summary.get("partial_skill_delivery") is True:
        _log("Skills: partial delivery; rename colliding downstream declarations and rerun rendering.")
        for collision in summary.get("skill_collisions") or []:
            _log("  " + collision["message"])
    _log("=" * 40)
    _log(f"Version:            {from_str} → {to_str}")
    if zip_path:
        _log(f"Zip applied:        {zip_path.name}")
        _log("Zip retained:       yes (gitignored per seed-050)")
    else:
        _log("Zip applied:        none (upgraded from current tree)")
    _log("Surfaces rendered:  hooks, MCP config, bin launchers, agent surfaces")
    # Wave 1u2az: the rendered-permissions delta is the operator's CONSENT
    # point for the prompting-posture change; name it explicitly, never fold it
    # into the generic surfaces-rendered line. Wave 1u2b0: the delta reaches this
    # process either from its own render (the module carrier) or from the record
    # the rendering process persisted into the upgrade lock, so the separate
    # --cleanup invocation prints the consent line too. `permissions_changed` is
    # None only when no permissions render ran for this upgrade at all.
    changed = summary["permissions_changed"]
    if changed:
        added = summary["permissions_added"]
        removed = summary["permissions_removed"]
        _log(
            "Permissions:        CHANGED: .claude/settings.json permissions.allow "
            f"(+{len(added)} added, -{len(removed)} removed); review before relying on the new prompting posture"
        )
        for rule in added:
            _log(f"                    + {rule}")
        for rule in removed:
            _log(f"                    - {rule}")
    elif changed is not None:
        _log("Permissions:        unchanged (.claude/settings.json permissions.allow)")
    if changed is not None and summary["permissions_unmanaged_present"]:
        _log(
            f"Permissions:        {summary['permissions_unmanaged_present']} roster-desired rule(s) "
            "already present and operator-owned — left UNMANAGED (no self-heal on a later tool "
            "rename); delete them and re-render to hand them over"
        )
    _log(f"Files pruned:       {summary['pruned_count']}")
    _log(f"Docs gate:          {summary['docs_gate']}")
    _log(f"Index update:       {summary['index_update']}")
    if summary["setup_status"] != "not_assessed":
        setup_line = summary["setup_status"]
        if summary["setup_reasons"]:
            setup_line += " (" + ", ".join(summary["setup_reasons"]) + ")"
        if summary["setup_command"]:
            setup_line += f"; next: {summary['setup_command']}"
        _log(f"Setup:              {setup_line}")
    _log(
        "Retired models:      "
        f"{summary['retired_model_cleanup_status']} "
        f"(removed={len(summary['retired_model_cleanup_removed'])}, "
        f"absent={len(summary['retired_model_cleanup_absent'])}, "
        f"unowned={len(summary['retired_model_cleanup_unowned'])}, "
        f"failed={len(summary['retired_model_cleanup_failed'])})"
    )
    if summary["skipped_scan_locations"]:
        _log("")
        _log("⚠  Pack-search locations SKIPPED (permission/sandbox — could not read):")
        for loc in summary["skipped_scan_locations"]:
            _log(f"   - {loc}")
        _log("   These were NOT searched for a newer pack. If a newer pack lives in one of them, grant")
        _log("   the host access to that folder and re-run; otherwise acknowledge and proceed.")
    _log("Dashboard:          lock removed; auto-reindex will trigger on lock removal")
    # Cutover-conditional reload guidance: on a run where the 1.15 review-evidence
    # cutover acted, an in-process reload is NOT sufficient — instruct the full
    # host restart instead. Non-cutover runs keep the established reload line.
    if review_sidecar_cleanup and review_sidecar_cleanup.get("restart_required"):
        _log(
            "MCP reload: NOT sufficient for this run — the 1.15 review-evidence "
            "cutover acted; fully restart every attached MCP/agent host "
            "(including this one) before lifecycle mutation resumes"
        )
    else:
        _log("MCP reload: call wf_reload_mcp() (or wf_upgrade cleanup) to load upgraded server code in-process")
    _log("")
    # Wave 1p5tk — on a major/minor upgrade, recommend (don't run) the Framework
    # Config Review for a senior/principal owner to evaluate. Stateless + fail-safe.
    # Wave 1p7ww / 1p8et — and run the local-surface reconciliation scan (same major/minor gate),
    # surfacing the actionable file:line → suggested wf form list (report-only).
    if not failed_phase:
        for line in _config_review_recommendation_lines(from_version, to_version):
            _log(line)
        for line in _reconciliation_recommendation_lines(
            from_version,
            to_version,
            reconciliation,
            host_permission_flags,
            renderer_provenance_flags,
            disposition_diagnostics,
        ):
            _log(line)
    # 1v4mt: NOT inside the `not failed_phase` guard and NOT inside the
    # major/minor-gated reconciliation prose above. A malformed marker pair is
    # what makes the renderer skip a carrier silently, so it must be visible on
    # every run that produces one — including a patch upgrade and a failed
    # phase, which are exactly the runs where it went unnoticed downstream.
    if renderer_warnings:
        _log("")
        _log("  Renderer warnings (follow the recovery guidance for each item):")
        for warning in renderer_warnings:
            _log(f"    {warning.get('detail') or warning}")
    # Change 23phc: leftover work folders, report only, on every run.
    for line in _delivery_coverage_lines(summary):
        _log(line)
    for line in _work_root_summary_lines(summary):
        _log(line)
    if summary["lifecycle_baseline_drift"]:
        _log("  Lifecycle baseline drift:")
        for finding in summary["lifecycle_baseline_drift"]:
            _log("    " + json.dumps(finding, ensure_ascii=True))
    # Wave 1vgep: this line already acts on the upgrade that DELIVERS the audit, because
    # phase_cleanup runs in the standalone --cleanup process from the freshly extracted
    # runner (see _new_code_upgrade_backstop). It is the advisory's single owner; a
    # zip-loaded extension hook would print it a second time.
    agent_surface_integrity = report["agent_surface_integrity"]
    if agent_surface_integrity.get("finding_count", 0):
        _log("")
        _log(
            "  Agent-role integrity: "
            f"{agent_surface_integrity['finding_count']} advisory finding(s); "
            "merge local content into the canonical carrier before retiring duplicates "
            "(details: wf_audit)."
        )
        for entry in agent_surface_integrity.get("duplicate_roles") or []:
            paths = ", ".join(str(item.get("path")) for item in entry.get("paths") or [])
            _log(f"    {entry.get('role')}: {paths} -> {entry.get('canonical_path')}")
    # Set here, at the emit site, and never in `_build_upgrade_summary` or
    # `_emit_summary_line`: both are shared with the primary-phase degradation
    # fallback, whose invariant is that it carries NO token.
    summary[SUMMARY_SCHEMA_KEY] = SUMMARY_SCHEMA_VERSION
    # Wave 1p8eu/1p8kz — emit the summary machine-readably so wf_upgrade_response parses it into
    # data['summary'] (fail-safe). Rendered from the SAME dict as the prose above (one source).
    _emit_summary_line(summary)
    # Wave 1p454 — defer to seed-160 as the authoritative editing-pass checklist
    # (do NOT enumerate its step-8 backfills here — they drift); prepend a
    # secrets-resolution step before the docs-gate re-run.
    # 1v4mv: the journal-reconciliation step is GONE, not renamed. It was wrong
    # twice over: the journal system is retired (seed-120, seed-160), and
    # seed-160's step 0 is pack adoption, not journal work. Do not reintroduce a
    # step here without checking the seed step it cites still means what the
    # label claims.
    if failed_phase:
        # The recovery instruction printed before this summary is the next step.
        return
    _log("Upgrade complete. Agent editing pass, if not done yet:")
    _log("  See seed-160 for the full editing-pass sequence; key steps:")
    _log("  1. Drift detection (seed-160 step 6)")
    _log("  2. Behavior contract gaps via seed-230 (seed-160 step 4 / 160 step 8)")
    _log("  3. Resolve any docs/scan-findings.json entries via seed-213 (security reviewer) before re-running the docs gate")
    _log("  4. Docs gate re-run after edits (wf_garden_docs → wf_validate_docs, or wf docs-lint)")
    _log("  5. Only if those edits changed indexed files: wf upgrade --update-index")
    _log("")


def _finalize_failed_upgrade(root: Path, tree_mutated: bool, current_phase: str) -> None:
    """Decide the upgrade lock's fate when an in-progress upgrade phase fails.

    Wave 1p44o data-safety contract:

    - ``tree_mutated`` True  → the tree is half-replaced (zip extracted and/or
      surfaces rendered/pruned). RETAIN the lock and stamp it with a failure
      marker (``failed_phase`` / ``failed_at``) so the dashboard watcher stays
      paused and ``--cleanup`` / resume can read the real state. Do NOT remove it.
    - ``tree_mutated`` False → failure happened before any tree mutation; remove
      the lock so a clean retry isn't blocked (pre-1p44o behavior preserved).

    Extracted from the ``except SystemExit:`` handler so the data-safety decision
    is unit-testable in isolation.
    """
    import upgrade_lib

    state = upgrade_lib.read_upgrade_lock(root) or {}
    restart_pending = bool(state.get("dashboard_restart_pending"))
    if tree_mutated or restart_pending or "index_guard_handoff" in state:
        upgrade_lib.update_upgrade_lock(
            root,
            failed_phase=current_phase,
            failed_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        )
        if current_phase == "docs_gate":
            recovery = (
                f"Resolve the docs findings, then run {_docs_resume_command()}. "
                "Index publication and cleanup remain blocked until that "
                "recovery succeeds."
            )
        elif current_phase == POST_DOCS_GATE_PHASE:
            recovery = (
                "The docs gate passed; a later step failed before the "
                "post-docs hook completed. Resolve the error, "
                f"then run {_docs_resume_command()}; "
                "it re-runs the docs gate and continues without re-extracting."
            )
        elif current_phase == "surface_rendering":
            pending = _render_recovery(root)
            recovery = pending["guidance"]
            _emit_summary_line({"pending_upgrade": pending})
            print("WF_RENDER_RECOVERY=" + json.dumps(pending), file=sys.stderr)
        elif current_phase == "review_sidecar_cleanup":
            recovery = (
                "Stop the dashboard and every attached MCP/agent host, then "
                "re-run the full upgrade; mixed-version lifecycle mutation "
                "during upgrade is unsupported."
            )
        else:
            recovery = (
                "Resolve the failure, then re-run the full upgrade to restore "
                "a clean state."
            )
        _err(
            f"Upgrade failed during phase '{current_phase}'. The upgrade lock "
            "has been RETAINED with a failure marker so dashboard restart intent "
            "and any partially replaced tree remain visible. Inspect "
            f".wavefoundry/upgrade-in-progress.json. {recovery}"
        )
    else:
        upgrade_lib.remove_upgrade_lock(root)








# ── Wave 1p44z — secrets policy materialization (pre-gate) ────────────────────

def _count_committers(root: Path) -> int:
    """Count unique committer emails (last 24 months; all-time fallback when the
    windowed count is 0). Returns 0 on any git failure (no repo / no git)."""
    def _count(extra: list[str]) -> int:
        try:
            r = subprocess_util.isolated_run(
                ["git", "log", "--format=%ae", *extra],
                cwd=str(root), capture_output=True, text=True, check=False,
            )
        except Exception:
            return 0
        if r.returncode != 0:
            return 0
        return len({e.strip() for e in r.stdout.splitlines() if e.strip()})

    n = _count(["--since=2 years ago"])
    return n if n else _count([])


def _committer_threshold(n: int) -> int:
    """Map committer count to false_positive_confirmations_required (0–1→1, 2–6→2, 7+→3)."""
    if n <= 1:
        return 1
    return 2 if n <= 6 else 3


def materialize_secrets_policy(root: Path) -> str:
    """Wave 1p44z — ensure the project's committer-derived secrets policy is in
    effect BEFORE the first upgrade docs gate, so a fresh project is never blocked
    by the framework default (`false_positive_confirmations_required = 2`).

    Creates ``docs/scan-rules.toml`` with a ``[policy]`` threshold mapped from the
    committer count ONLY when the file is absent; it never overwrites an existing
    file or value (operator settings win). Returns an operator-visible status line.
    """
    proj = root / "docs" / "scan-rules.toml"
    if proj.exists():
        return "scan-rules policy: docs/scan-rules.toml already present — left unchanged."
    n = _count_committers(root)
    threshold = _committer_threshold(n)
    content = (
        "# wavefoundry project scan rules\n"
        "# false_positive_confirmations_required: auto-detected from git committer "
        "count (last 24 months) at upgrade.\n"
        "# Override this value if your team size has changed, then delete this comment.\n"
        "# confirmation_valid_days: a false-positive confirmation counts only while it is "
        "this many days old (default 365; set 0 to disable expiry).\n"
        "#   Solo maintainers (single committer) may set 0 — yearly re-confirmation is a "
        "no-op when you are the only reviewer who can re-confirm.\n"
        "# Add project-specific [[rules]] entries below to extend the framework default ruleset.\n"
        "\n[policy]\n"
        f"false_positive_confirmations_required = {threshold}\n"
        "confirmation_valid_days = 365\n"
    )
    try:
        proj.parent.mkdir(parents=True, exist_ok=True)
        proj.write_text(content, encoding="utf-8", newline="\n")
    except OSError as exc:
        return f"scan-rules policy: could not materialize docs/scan-rules.toml: {exc}"
    return (
        f"scan-rules policy: detected {n} committer(s) → "
        f"false_positive_confirmations_required = {threshold} "
        "(materialized docs/scan-rules.toml before the gate)."
    )


def _atomic_write_json(path: Path, data: "dict | str") -> None:
    """Atomically write ``data`` as JSON via same-directory temp + os.replace.

    ``data`` is a dict, serialized as LF JSON, or the already serialized text
    an in-place caller merged with ``line_endings.merge`` (wave 244in, change
    244fj). Either way the text is written with no newline translation.

    Same-directory temp (not /tmp) so the rename never crosses devices; bounded
    retry on the replace for Windows sharing violations (WinError 5/32 — the
    1p9iw pattern). A crash before the replace leaves the original file intact.
    """
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        text = data if isinstance(data, str) else json.dumps(data, indent=2, ensure_ascii=False) + "\n"
        tmp.write_text(text, encoding="utf-8", newline="")
        if sys.platform == "win32":
            import time
            for attempt in range(5):
                try:
                    os.replace(tmp, path)
                    return
                except PermissionError:
                    if attempt == 4:
                        raise
                    time.sleep(0.2 * (attempt + 1))
        else:
            os.replace(tmp, path)
    finally:
        # No-op after a successful replace (the temp name no longer exists);
        # cleans up a partial temp after a failed write or exhausted retry.
        tmp.unlink(missing_ok=True)


def materialize_lifecycle_policy(root: Path) -> str:
    """Provision the lifecycle-ID scheme-v2 policy in docs/workflow-config.json.

    Deterministic, idempotent, atomic — the code path behind both the install
    seed (fresh epoch + scattered offset) and the upgrade pipeline (v1→v2
    migration: epoch = rollout date, offset = scanned max + merge margin).
    Idempotence is keyed on ``scheme_version == "v2"`` presence, all-or-nothing:
    a partial prior write (no scheme_version) is re-attempted; a repo already
    v2 is never re-epoched or re-offset. Existing IDs are never rewritten.

    Read-modify-write: only the ``lifecycle_id_policy`` value is replaced;
    every other top-level key is preserved byte-for-byte. An unparseable
    existing file fails loudly with NO write — never replace a
    corrupt-but-recoverable operator file. (The materialize_secrets_policy
    precedent above supplies the phase shape only; it is create-only and does
    not need any of this.)
    """
    import lifecycle_id

    cfg = root / "docs" / "workflow-config.json"
    data: dict = {}
    original = ""
    # ``os.stat`` rather than ``cfg.is_file()``, which reads any ``OSError``
    # as absent from Python 3.14 (wave 1zrak) and would overwrite a config
    # the upgrade could not inspect. Only not-found and ``NotADirectoryError``
    # mean absent.
    try:
        cfg_is_file = stat.S_ISREG(os.stat(cfg).st_mode)
    except (FileNotFoundError, NotADirectoryError):
        cfg_is_file = False
    except OSError as exc:
        raise RuntimeError(
            "lifecycle policy: docs/workflow-config.json could not be inspected "
            f"({_path_free_cause(exc)}); refusing to overwrite a file the upgrade "
            "cannot read. Restore access to docs/workflow-config.json, then "
            "re-run the upgrade."
        ) from exc
    if cfg_is_file:
        try:
            original = cfg.read_bytes().decode("utf-8")
            data = json.loads(original)
        except json.JSONDecodeError as exc:
            # Path-free (wave 1zrak): the decoder's position, never ``{cfg}``.
            raise RuntimeError(
                "lifecycle policy: docs/workflow-config.json exists but could not "
                f"be parsed ({exc.msg} at line {exc.lineno} column {exc.colno}); "
                "refusing to overwrite a corrupt-but-recoverable file. Fix the "
                "JSON in docs/workflow-config.json, then re-run the upgrade."
            ) from exc
        except UnicodeDecodeError as exc:
            raise RuntimeError(
                "lifecycle policy: docs/workflow-config.json exists but is not "
                f"valid UTF-8 (byte {exc.start}); refusing to overwrite a "
                "corrupt-but-recoverable file. Save docs/workflow-config.json as "
                "UTF-8, then re-run the upgrade."
            ) from exc
        except OSError as exc:
            raise RuntimeError(
                "lifecycle policy: docs/workflow-config.json exists but could not "
                f"be read ({_path_free_cause(exc)}); refusing to overwrite a file "
                "the upgrade cannot read. Restore access to "
                "docs/workflow-config.json, then re-run the upgrade."
            ) from exc
        if not isinstance(data, dict):
            raise RuntimeError(
                "lifecycle policy: docs/workflow-config.json must contain a JSON "
                f"object at the top level, not {type(data).__name__}. Make its top "
                "level an object, then re-run the upgrade."
            )

    policy = data.get("lifecycle_id_policy")
    if not isinstance(policy, dict):
        policy = {}
    if policy.get("scheme_version") == "v2":
        return "lifecycle policy: scheme_version v2 already provisioned — left unchanged (idempotent)."

    now_utc = datetime.datetime.now(datetime.timezone.utc)
    fields = lifecycle_id.compute_v2_policy_fields(root, now_utc, root.name)
    migrated = "project_seed" not in fields

    # Preserve operator/unknown keys inside the block; replace the
    # framework-owned descriptive keys that describe the retired v1 packing.
    new_policy = dict(policy)
    for stale_key in ("time_unit", "buckets_per_day"):
        new_policy.pop(stale_key, None)
    new_policy.update(fields)
    new_policy.setdefault("prefix_width", 5)
    new_policy["notes"] = (
        "Scheme v2 (provisioned at "
        f"{fields['epoch_utc']}): value = offset + days_since_epoch * 4096 + "
        "blake2s-hash entropy (12 deterministic bits of kind+slug), base36, "
        "minimum width 5, no modulo — past 36^5 (~40 yr) IDs widen gracefully "
        "to 6 chars, never wrap. Lex/value order == time order for existing "
        "and new IDs (offset clears all pre-provisioning values); within a "
        "single day, IDs order by hash entropy, not mint time. node_bits is "
        "reserved (0 = full 12-bit hash entropy); hour_offset is v1-only and "
        "ignored under v2. Do not hand-edit epoch_utc, offset, or "
        "scheme_version after provisioning — issued IDs depend on them."
    )
    data["lifecycle_id_policy"] = new_policy

    try:
        cfg.parent.mkdir(parents=True, exist_ok=True)  # brand-new repo may lack docs/
        # Wave 244in (244fj): an existing config keeps its own line endings;
        # a new one is LF.
        _atomic_write_json(
            cfg,
            line_endings.merge(original, json.dumps(data, indent=2, ensure_ascii=False) + "\n"),
        )
    except OSError as exc:
        # Fail LOUD: a soft return here would report exit 0 while the repo
        # silently keeps minting v1 (idempotence re-attempts on the next run,
        # but the caller must know THIS run did not provision).
        raise RuntimeError(f"lifecycle policy: could not write {cfg}: {exc}") from exc
    mode = (
        f"migrated v1→v2 (offset = scanned max + {lifecycle_id.V1_MERGE_MARGIN} margin)"
        if migrated
        else "fresh install (scattered start band, 40-year horizon floor)"
    )
    message = (
        f"lifecycle policy: provisioned scheme v2 — epoch {fields['epoch_utc']}, "
        f"offset {fields['offset']}; {mode}."
    )
    # Sanity backstop (delivery red-team): a genuine v1 history tops out around
    # a few million; an anomalously large scanned max (e.g. a word-like filename
    # matching the prefix pattern) silently burns the 5-char horizon. Warn loudly
    # when fewer than ~5 years of 5-char space remain so the operator can rename
    # the offending artifact and re-provision before the offset is depended upon.
    five_years_of_values = 1826 * 4096  # 5 yr × 365.25 d × 4096/day
    if fields["offset"] > 36 ** 5 - five_years_of_values:
        max_token = lifecycle_id.encode_base36(
            lifecycle_id.scan_max_prefix_value(root) or 0
        ).rjust(5, "0")
        message += (
            f" WARNING: the provisioned offset leaves under ~5 years of 5-character ID "
            f"space (scanned max prefix `{max_token}`) — if that prefix belongs to a stray "
            "word-like filename rather than a real ID, rename it, delete the "
            "lifecycle_id_policy block, and re-run provisioning."
        )
    return message


# ── Main ──────────────────────────────────────────────────────────────────────

def _installed_runner_matches(root: Path, pack: Path) -> bool:
    """Only advertise the installed runner extracted from the verified target."""
    member = ".wavefoundry/framework/scripts/upgrade_wavefoundry.py"
    runner = root / member
    try:
        if runner.is_symlink() or not runner.is_file() or runner.resolve() != root.resolve() / member:
            return False
        with zipfile.ZipFile(pack) as archive:
            info = archive.getinfo(member)
            if not info.file_size or runner.stat().st_size != info.file_size:
                return False
            return runner.read_bytes() == archive.read(info)
    except (OSError, KeyError, RuntimeError, zipfile.BadZipFile):
        return False


def _manifest_retry_digest(lock: dict) -> str:
    proofs = [lock.get("manifest_pack_sha256")]
    for field, key in (("index_guard_handoff", "pack_sha256"), ("embedded_source_proof", "sha256")):
        if isinstance(lock.get(field), dict):
            proofs.append(lock[field].get(key))
    known = [digest for digest in proofs if digest is not None]
    if not known or any(not isinstance(value, str) or not re.fullmatch("[0-9a-f]{64}", value)
                        or value != known[0] for value in known):
        raise ValueError("upgrade_manifest_recovery_pending: cannot verify original package identity. "
                         "Preserve the package, checkpoint and MANIFEST snapshot for recovery.")
    return known[0]


def _pending_upgrade(root: Path, *, explicit_pack: Path | None = None,
                     confirm_hosts_stopped: bool = False) -> dict | None:
    """Read retained authority before default-run discovery or checkpoint writes.

    Phase choice belongs to the existing continuation contract. This probe never
    restores a receipt, updates a checkpoint, loads archive code or checks PIDs.
    Explicit recovery phases do not pass through it.
    """
    import upgrade_lib
    import sqlite_storage_migration as migration

    lock = upgrade_lib.read_upgrade_lock(root)
    if isinstance(lock, dict) and lock.get("entry_path") == "setup":
        raise ValueError(migration.setup_resume_refusal(root, "preserve its checkpoint"))
    if lock is None:
        # Recheck absence before admitting a fresh run if a lock appeared after inspection.
        try:
            upgrade_lib.upgrade_lock_path(root).stat()
        except (FileNotFoundError, NotADirectoryError):
            pass
        else:
            raise ValueError("upgrade_checkpoint_invalid: null checkpoint; preserve checkpoint and inspect wf_upgrade_status")
    if lock is not None:
        if not isinstance(lock, dict) or not lock:
            cause = upgrade_lib.upgrade_lock_unreadable_cause(root)
            raise ValueError(upgrade_lib.upgrade_lock_unreadable_message(cause) if cause else
                             "upgrade_checkpoint_invalid: preserve the checkpoint and original package; inspect wf_upgrade_status before choosing recovery")
        if not isinstance(lock.get("to_version"), str) or not lock["to_version"] or not lock.get("started_at"):
            raise ValueError("upgrade_checkpoint_invalid: missing retained run identity; preserve checkpoint and original package and inspect wf_upgrade_status")
    receipt = migration.read_receipt(root / ".wavefoundry/index")
    pending_receipt = receipt is not None and receipt["state"] != "complete"
    ordinary_storage_continuation = False
    if lock is None and not pending_receipt:
        if explicit_pack is None and _read_old_manifest_snapshot(root) is not None:
            raise ValueError("upgrade_manifest_recovery_pending: preserve the original MANIFEST snapshot and explicitly retry its original target --pack; no archive was selected")
        return None

    # read_receipt authenticates the repository identity. Bind an extant
    # checkpoint to that same migration before considering its original pack.
    if pending_receipt:
        if receipt.get("entry_path") == "setup":
            raise ValueError(migration.setup_resume_refusal(root, "preserve its receipt"))
        if lock is not None and (lock.get("storage_migration_id") != receipt["migration_id"]
                                 or lock.get("to_version") != receipt.get("target_version")):
            raise ValueError("storage_checkpoint_identity_mismatch: preserve checkpoint, receipt and original package; inspect wf_upgrade_status")
        pack = receipt.get("pack_path")
        digest = receipt.get("pack_sha256")
        if pack:
            candidate = explicit_pack if explicit_pack is not None and confirm_hosts_stopped else Path(pack)
            if not re.fullmatch(r"[0-9a-f]{64}", str(digest)) or migration._file_hash(candidate) != digest:
                raise ValueError("storage_pack_changed: restore the recorded byte-identical archive, or explicitly continue with its relocated --pack and --confirm-hosts-stopped; preserve receipt")
        elif digest is not None or explicit_pack is not None:
            raise ValueError("storage_pack_changed: receipt belongs to a current-tree upgrade; preserve receipt")
        if (explicit_pack is not None and confirm_hosts_stopped
                and migration._checkpoint_resume_flag(lock or {}) is None
                and receipt["state"] not in migration.READABLE_STATES):
            # The ordinary storage continuation deliberately re-enters phases
            # 0–3; its existing prepare_upgrade gates remain the authority.
            ordinary_storage_continuation = True

    lock = lock or {}
    guard = lock.get("index_guard_handoff")
    terminal = isinstance(guard, dict) and "terminal_cleanup" in guard
    if "index_guard_handoff" in lock:
        import upgrade_extensions as extensions
        if terminal:
            extensions.validate_index_guard_terminal_cleanup(root, lock)
            extensions.validate_index_guard_durable_pack(root, lock, allow_terminal_absence=True)
        elif pending_receipt and isinstance(guard, dict) and "durable_pack" not in guard:
            # A restart receipt deliberately outlives the dispatcher's private
            # archive. The canonical guard accepts its verified original (or
            # explicitly relocated identical) package as the locator.
            extensions._validate_index_guard_handoff(root, lock, guard,
                package=candidate if receipt.get("pack_path") else None)
        elif explicit_pack is not None and isinstance(guard, dict) and "durable_pack" not in guard and _read_old_manifest_snapshot(root) is not None:
            # The original MANIFEST may outlive a private staged locator too;
            # the existing handoff digest authenticates its explicit archive.
            extensions._validate_index_guard_handoff(root, lock, guard, package=explicit_pack)
        else:
            extensions._validate_index_guard_handoff(root, lock, guard)
    elif lock.get("zip_path"):
        # Legacy checkpoints have no digest proof. Preserve their existing
        # target binding; never replace an absent locator with ambient discovery.
        retained = Path(lock["zip_path"])
        if _read_zip_version(retained) != lock["to_version"]:
            raise ValueError("upgrade_retained_pack_invalid: restore the original package matching the retained target; preserve checkpoint")

    guidance = migration.resume_guidance(root, lock)
    action = lock.get("action_required")
    if action is not None and not isinstance(action, dict):
        raise ValueError("upgrade_checkpoint_invalid: malformed action_required; preserve checkpoint and inspect wf_upgrade_status")
    if isinstance(action, dict) and action.get("kind") not in {"historical_memory", "storage_migration", "index_guard_handoff"}:
        raise ValueError("upgrade_checkpoint_invalid: unknown action_required; preserve checkpoint and inspect wf_upgrade_status")
    if isinstance(action, dict) and action.get("kind") == "storage_migration" and (not pending_receipt or action != receipt.get("restart_action")):
        raise ValueError("storage_checkpoint_identity_mismatch: retained action differs from receipt; preserve checkpoint and receipt")
    if isinstance(action, dict) and action.get("kind") == "index_guard_handoff" and not isinstance(guard, dict):
        raise ValueError("index_guard_checkpoint_invalid: missing retained handoff; preserve checkpoint and original package")
    if isinstance(action, dict) and action.get("kind") == "historical_memory":
        if (action.get("resume_phase") != "resume_after_memory"
                or action.get("state") not in {"awaiting_memory_validation", "awaiting_memory_publication"}
                or not action.get("token") or not action.get("run_id")
                or action.get("run_id") != lock.get("memory_backfill_run_id")):
            raise ValueError("upgrade_checkpoint_invalid: historical-memory action identity mismatch; preserve checkpoint and inspect wf_upgrade_status")
    if ordinary_storage_continuation:
        return None
    snapshot = _read_old_manifest_snapshot(root) if lock else None
    manifest_retry = bool(snapshot is not None and not terminal and not pending_receipt and not action
        and snapshot["target_version"] == lock.get("to_version")
        and ((guidance is None and lock.get("failed_phase") in {"extract", "surface_rendering", "pruning"})
             or (not lock.get("failed_phase") and lock.get("pruned_count") is None
                 and lock.get("index_rebuilt_at"))))
    if manifest_retry:
        retained_pack = lock.get("zip_path")
        if not retained_pack:
            raise ValueError("upgrade_manifest_recovery_pending: original pack authority is missing; preserve checkpoint and MANIFEST snapshot")
        expected_digest = _manifest_retry_digest(lock)
        candidate = explicit_pack or Path(retained_pack)
        if (_read_zip_version(candidate) != snapshot["target_version"]
                or migration._file_hash(candidate) != expected_digest):
            raise ValueError("upgrade_manifest_pack_changed: restore the original byte-identical target pack and preserve the checkpoint and MANIFEST snapshot")
        if explicit_pack is not None and confirm_hosts_stopped:
            return None
        if lock.get("failed_phase") == "surface_rendering" and not _installed_runner_matches(root, candidate):
            return {"code": "upgrade_recovery_unavailable", "failed_phase": "surface_rendering",
                    "state": "surface_rendering", "to_version": lock.get("to_version"),
                    "guidance": "Surface rendering failed. The installed upgrade runner is missing "
                                "or does not match the retained package. Preserve the package, checkpoint "
                                "and MANIFEST snapshot. Verify the installed runner before checking "
                                "wf_upgrade_status again."}
        guidance = migration.restart_command(root, str(candidate))
        reason = ""
        if lock.get("failed_phase") == "surface_rendering":
            reason = "Surface rendering failed. "
            reason += _render_failure_message(lock.get("render_failure"))
        guidance["guidance"] = (
            reason + "Preserve the original MANIFEST snapshot. Stop the dashboard and all attached "
            "agent and MCP hosts because retry can replace files they have loaded. "
            "Retry the retained pack in an external terminal: " + guidance["command"]
        )
    if terminal:
        guidance = migration.resume_guidance(root, resume_flag="--cleanup")
    elif guidance is None and pending_receipt:
        guidance = migration.restart_command(root, receipt.get("pack_path"), migration.rebuild_requested(receipt))
        guidance["guidance"] = "Stop every Wavefoundry host, then run the exact retained-pack continuation from an external terminal: " + guidance["command"]
    elif guidance is None and isinstance(guard, dict):
        import upgrade_extensions as extensions
        action = extensions.read_index_guard_action(root, 3)
        if action is not None:
            guidance = {**action, "guidance": extensions.INDEX_GUARD_NEXT_STEP}
            if explicit_pack is not None and confirm_hosts_stopped:
                if extensions._pack_sha256(explicit_pack) != guard.get("pack_sha256"):
                    raise ValueError("index_guard_package_changed: continue with the recorded byte-identical --pack")
                return None
    if guidance is None:
        from setup_commands import format_command, repository_launcher_argv
        inspect = format_command(repository_launcher_argv(root, "upgrade", "--status", "--root", str(root)))
        raise ValueError(
            "upgrade_checkpoint_ambiguous: retained run has no recognized continuation; "
            f"preserve the checkpoint and original package. Inspect the recorded phase and action "
            f"with {inspect} or wf_upgrade_status before choosing recovery."
        )
    state = "terminal_cleanup" if terminal else (
        (action.get("state") if isinstance(action, dict) and action.get("kind") == "historical_memory" else None)
        or lock.get("current_phase") or lock.get("failed_phase"))
    return {"code": "upgrade_pending", "state": state or "storage_restart_required",
            "from_version": lock.get("from_version"),
            "to_version": lock.get("to_version") or receipt.get("target_version"),
            "started_at": lock.get("started_at"), "failed_phase": lock.get("failed_phase"),
            "resume_phase": next((flag[2:].replace("-", "_") for flag in guidance.get("command_argv", [])
                                  if flag in migration._RESUME_FLAGS), "preflight_to_docs_gate"),
            "action_required": {**(action or {}), **guidance},
            "guidance": guidance["guidance"]}


def _render_recovery(root: Path) -> dict:
    """Use the same authority for the original failure and later inspection."""
    try:
        pending = _pending_upgrade(root)
        if pending and pending.get("failed_phase") == "surface_rendering":
            return pending
    except (OSError, ValueError, RuntimeError, TypeError, KeyError):
        pass
    return {"code": "upgrade_recovery_unavailable", "failed_phase": "surface_rendering",
            "guidance": "Surface rendering failed. Cannot verify a continuation. Preserve the original "
                        "package, checkpoint and MANIFEST snapshot and inspect wf_upgrade_status."}


def _report_pending_upgrade(root: Path, *, explicit_pack: Path | None = None,
                            confirm_hosts_stopped: bool = False) -> int | None:
    """Share the read-only decision and presentation before preview/apply discovery."""
    try:
        pending = _pending_upgrade(root, explicit_pack=explicit_pack,
                                   confirm_hosts_stopped=confirm_hosts_stopped)
    except (OSError, ValueError, RuntimeError, TypeError, KeyError) as exc:
        _log("docs_preflight_indeterminate: could not verify retained upgrade state; skipped document preflight.")
        _err(f"Retained upgrade refused before pack discovery; nothing restored or cleared: {exc}")
        return 3
    if pending is not None:
        reason = f"retained upgrade checkpoint ({pending['state']}); skipped document preflight"
        _log(f"docs_preflight_indeterminate: {reason}.")
        _log(f"Pending upgrade to {pending['to_version']} ({pending['state']}); checkpoint retained. No new pack selected.")
        _log(pending["guidance"])
        _emit_summary_line({"pending_upgrade": pending, "docs_preflight": {"verdict": "indeterminate", "reason": reason}})
        return 5
    return None


def _clear_legacy_memory_checkpoint(root: Path) -> None:
    """Retire only legacy memory fields after ordinary index success."""
    import upgrade_lib
    lock = upgrade_lib.read_upgrade_lock(root)
    if not isinstance(lock, dict):
        return
    action = lock.get("action_required")
    if isinstance(action, dict) and action.get("kind") != "historical_memory":
        return
    for key in list(lock):
        if key.startswith("memory_backfill_"):
            lock.pop(key)
    if isinstance(action, dict) and action.get("kind") == "historical_memory":
        lock.pop("action_required", None)
    if lock.get("failed_phase") in {"awaiting_memory_validation", "historical_memory_backfill"}:
        lock["failed_phase"] = None
        lock["failed_at"] = None
    upgrade_lib._durable_json_replace(upgrade_lib.upgrade_lock_path(root), lock)


def main(argv: list[str] | None = None) -> int:
    arguments = sys.argv[1:] if argv is None else argv
    if arguments[:1] == ["spec-permissions"]:
        from spec_tool_permissions import acknowledge
        return acknowledge(arguments[1:])
    if arguments[:1] == ["contracts"]:
        from contract_migration import main as migrate_contracts
        return migrate_contracts(arguments[1:])
    parser = argparse.ArgumentParser(
        description="Automated Wavefoundry framework upgrade.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument(
        "--root",
        default=".",
        help="Repository root (default: current directory)",
    )
    parser.add_argument(
        "--pack",
        metavar="ZIP",
        help=(
            "Use this exact feature archive. Protocol 2 validates its mandatory "
            "metadata before extraction and never falls back to ambient selection."
        ),
    )
    parser.add_argument(
        "--expected-pack-sha256",
        dest="expected_pack_sha256",
        help="Bind an explicit feature pack to the builder selection hash.",
    )
    parser.add_argument(
        "--yes", "-y",
        action="store_true",
        help="Non-interactive mode: skip confirmation prompt",
    )
    parser.add_argument("--confirm-hosts-stopped", action="store_true",
                        help="Confirm old Wavefoundry hosts were fully stopped before storage migration; identified live hosts still block.")
    parser.add_argument("--rebuild-storage", action="store_true",
                        help="Explicitly rebuild legacy semantic storage from current source during ordinary upgrade resume; retain the receipt and original archive.")
    parser.add_argument(
        "--update-index",
        action="store_true",
        dest="update_index",
        help="Run phase 4 as incremental update — re-embeds only changed files (auto-escalates to full when chunker/model version changed)",
    )
    parser.add_argument(
        "--rebuild-index",
        action="store_true",
        dest="rebuild_index",
        help="Run phase 4 as full rebuild — re-embeds every file from scratch (use when --update-index is insufficient)",
    )
    parser.add_argument("--no-auto-cleanup", action="store_true",
                        help="Keep cleanup as a separate phase after successful index publication")
    parser.add_argument(
        "--cleanup",
        action="store_true",
        help="Run phase 5 (cleanup) only — removes the upgrade lock and prints summary",
    )
    parser.add_argument(
        "--resume-after-gate",
        action="store_true",
        dest="resume_after_gate",
        help=(
            "Resume an upgrade that failed at or after the docs gate: re-run "
            "docs-gardener + docs-lint against the already-extracted tree (no "
            "extract/render/prune), then continue the ordinary index phase. "
            "Requires a retained lock whose failed_phase is 'docs_gate' or "
            "'post_docs_gate' (or the pre-1.28 label for the same crash)."
        ),
    )
    parser.add_argument(
        "--resume-after-memory",
        action="store_true",
        dest="resume_after_memory",
        help=(
            "Deprecated alias of --update-index while older runner protocols remain supported."
        ),
    )
    parser.add_argument(
        "--dry-run", "-n",
        action="store_true",
        dest="dry_run",
        help=(
            "Preview the upgrade plan and convention hooks. Print the extension name, line count "
            "and SHA-256; save its exact bytes and full seed diffs in named review logs."
        ),
    )
    parser.add_argument("--status", action="store_true",
                        help="Print retained upgrade checkpoint status as JSON and exit without running an upgrade.")
    parser.add_argument(
        "--detect-zip",
        action="store_true",
        dest="detect_zip",
        help=(
            "Print the absolute path of the highest-semver `wavefoundry-*.zip` "
            "across all search paths (repo root, ~/, ~/.wavefoundry/, "
            "~/.wavefoundry/dist/, ~/Downloads/), then exit 0. Exit 1 with empty output if no "
            "matching zip is found. Use this instead of `ls -1` so the answer "
            "comes from the same semver comparator the upgrade itself uses — "
            "`ls -1` sorts lexicographically, which puts `1.3.9` after `1.3.30`."
        ),
    )
    parser.add_argument(
        "--list-zips",
        action="store_true",
        dest="list_zips",
        help=(
            "Print every matching `wavefoundry-*.zip` across all search paths, "
            "one per line, semver-sorted (highest first), with the selected-"
            "latest prefixed by `* `. Use this when you need to see everything "
            "available, not just the selected pack. Exits 0 even when no zips "
            "are found (prints nothing in that case)."
        ),
    )
    parser.add_argument("--reconciliation-report", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument(
        "--emit-summary",
        action="store_true",
        dest="emit_summary",
        help=(
            "Emit the machine-readable primary-phase upgrade summary sentinel "
            "(WAVE_UPGRADE_SUMMARY_JSON:) from THIS tree's code and exit. "
            "PINNED old-calls-new contract (wave 1u44o): the pre-extraction "
            "parent process of every future upgrade spawns this flag on the "
            "freshly extracted tree so the summary and the reconciliation scan "
            "are produced by new code. Input is --root plus the upgrade lock "
            "(old-schema tolerant); output is one sentinel line whose payload "
            "carries summary_schema_version. Never rename or reshape silently; "
            "deliberate versioned evolution bumps the schema token (see "
            "_emit_delegated_summary)."
        ),
    )
    parser.add_argument(
        "--materialize-lifecycle-policy",
        action="store_true",
        dest="materialize_lifecycle_policy",
        help=(
            "Run ONLY the lifecycle-ID policy provisioning (Phase 2c) against "
            "--root and exit: computes and atomically writes the scheme-v2 "
            "epoch/offset into docs/workflow-config.json (fresh install → "
            "install-date epoch + deterministic scattered offset; existing v1 "
            "history → rollout-date epoch + offset above the scanned max). "
            "Idempotent — a repo already on v2 is left unchanged. This is the "
            "command the install and upgrade seeds call; agents must not "
            "hand-compute epochs or offsets."
        ),
    )
    args = parser.parse_args(argv)
    if args.status:
        from upgrade_lib import upgrade_status
        print(json.dumps(upgrade_status(Path(args.root).resolve()), sort_keys=True))
        return 0
    if args.resume_after_memory:
        args.update_index = True
    root = Path(args.root).resolve()

    # Ensure upgrade_lib is importable (same directory as this script)
    if str(SCRIPTS_DIR) not in sys.path:
        sys.path.insert(0, str(SCRIPTS_DIR))

    # Storage recovery belongs to the initiating lifecycle. A setup receipt
    # cannot become permission to extract a package or rewrite project docs.
    if not any((args.dry_run, args.emit_summary, args.reconciliation_report, args.detect_zip, args.list_zips)):
        import upgrade_lib
        import sqlite_storage_migration
        checkpoint = upgrade_lib.read_upgrade_lock(root)
        checkpoint = checkpoint if isinstance(checkpoint, dict) else {}
        try:
            receipt = sqlite_storage_migration.read_receipt(root / ".wavefoundry/index")
        except (OSError, ValueError, RuntimeError) as exc:
            _err(f"Retained storage receipt refused before checkpoint restoration; preserve receipt and inspect wf_upgrade_status: {exc}")
            return 3
        if (checkpoint.get("entry_path") == "setup"
                or (receipt and receipt.get("entry_path") == "setup" and receipt["state"] != "complete")):
            _err(sqlite_storage_migration.setup_resume_refusal(root, "upgrade has changed nothing"))
            return 3

    # ── Agent-facing zip-discovery helpers ────────────────────────────────
    # Routed before any other phase so they short-circuit without spawning
    # the upgrade pipeline. Both produce stable, machine-readable output for
    # agents that previously fell back to `ls -1` (broken under lex sort).
    if args.materialize_lifecycle_policy:
        try:
            print(materialize_lifecycle_policy(root))
        except RuntimeError as exc:
            print(f"upgrade: error: {exc}", file=sys.stderr)
            return 1
        return 0
    if args.reconciliation_report:
        return _produce_reconciliation_report(root)
    if args.emit_summary:
        # Wave 1u44o: delegated summary producer (see _emit_delegated_summary
        # for the pinned contract). Read-only + report-only: no lock mutation,
        # no log-file writes, no lifecycle transaction; the parent owns all of
        # those. Any exception exits non-zero and the parent degrades.
        try:
            return _emit_delegated_summary(root)
        except Exception as exc:  # noqa: BLE001 - non-zero exit IS the contract
            print(f"emit-summary failed: {type(exc).__name__}: {exc}", file=sys.stderr)
            return 1
    if args.detect_zip:
        z = _find_latest_release_zip(root)
        if z is None:
            return 1
        print(str(z))
        return 0
    if args.list_zips:
        _print_all_release_zips(root)
        return 0

    import upgrade_lib

    # ── Dry-run ────────────────────────────────────────────────────────────
    if args.dry_run:
        return phase_dry_run(root, explicit_pack=Path(args.pack) if args.pack else None,
                             confirm_hosts_stopped=args.confirm_hosts_stopped)

    if args.rebuild_storage and any((args.update_index, args.rebuild_index,
                                    args.cleanup, args.resume_after_gate,
                                    args.resume_after_memory)):
        _err("--rebuild-storage selects recovery during ordinary upgrade resume; use the retained continuation command with its original --pack, not a standalone phase.")
        return 2

    if not any((args.update_index, args.rebuild_index, args.cleanup,
                args.resume_after_gate, args.resume_after_memory)):
        retained = _report_pending_upgrade(root, explicit_pack=Path(args.pack) if args.pack else None,
                                           confirm_hosts_stopped=args.confirm_hosts_stopped)
        if retained is not None:
            return retained
        # Recheck the approved bytes while copying, closing the interval
        # between the read-only decision and private staging.
        prior = upgrade_lib.read_upgrade_lock(root) or {}
        if args.pack and prior.get("failed_phase") in {"surface_rendering", "extract", "pruning"}:
            import sqlite_storage_migration
            if sqlite_storage_migration.discover_hosts(root)[0]:
                _err("Stop the dashboard and attached repository hosts before retrying.")
                return 3
            if prior.get("manifest_pack_sha256"):
                expected = prior["manifest_pack_sha256"]
                if args.expected_pack_sha256 and args.expected_pack_sha256 != expected:
                    _err("The selected pack does not match the retained MANIFEST recovery.")
                    return 3
                args.expected_pack_sha256 = expected

    if args.rebuild_storage:
        import sqlite_storage_migration
        state = sqlite_storage_migration.detect(root / ".wavefoundry/index")
        receipt = state["receipt"]
        if (sqlite_storage_migration.is_kind_receipt(receipt)
                or sqlite_storage_migration._kind_dispatch(state)
                or (receipt is None and not state["migration_required"])
                or (receipt is not None and receipt["state"] == "complete"
                    and not state["kind_required"])):
            _err("storage_rebuild_not_applicable: no pending legacy storage conversion; "
                 "use --update-index or --rebuild-index for an existing current index.")
            return 3

    # Terminal finalization precedes receipt restoration, index recovery backstops and
    # archive resolution. It can authorize absence only after fatal obligations.
    if args.cleanup:
        terminal_lock = upgrade_lib.read_upgrade_lock(root)
        terminal_record = terminal_lock.get("index_guard_handoff") if isinstance(terminal_lock, dict) else None
        if isinstance(terminal_record, dict) and "terminal_cleanup" in terminal_record:
            import lifecycle_lock
            import upgrade_extensions
            _open_log(root, mode="a")
            try:
                with lifecycle_lock.lifecycle_publication_transaction(root):
                    terminal_lock = upgrade_lib.read_upgrade_lock(root)
                    upgrade_extensions.finalize_index_guard_terminal_cleanup(root, terminal_lock, _cleanup_verified_pack)
                _log("Terminal cleanup finalized; upgrade checkpoint removed.")
                return 0
            except (OSError, ValueError, lifecycle_lock.LifecycleLockBusy, lifecycle_lock.LifecycleLockUnavailable) as exc:
                _err(f"Terminal cleanup refused; checkpoint retained for --cleanup retry: {exc}")
                return 1
            finally:
                _close_log()

    locator_lock = upgrade_lib.read_upgrade_lock(root)
    locator_record = locator_lock.get("index_guard_handoff") if isinstance(locator_lock, dict) else None
    if isinstance(locator_record, dict) and "durable_pack" in locator_record:
        import upgrade_extensions
        try:
            if "terminal_cleanup" in locator_record:
                raise ValueError("index_guard_terminal_cleanup_only: run --cleanup")
            upgrade_extensions.validate_index_guard_durable_pack(root, locator_lock)
        except (OSError, ValueError) as exc:
            _err(f"Retained continuation refused before archive loading: {exc}")
            return 1

    import sqlite_storage_migration
    sqlite_storage_migration.restore_checkpoint(root)
    if args.confirm_hosts_stopped:
        os.environ[sqlite_storage_migration.CONFIRM_ENV] = "1"
    else:
        os.environ.pop(sqlite_storage_migration.CONFIRM_ENV, None)

    def _zip_from_lock(lock: dict | None) -> Path | None:
        """Resolve the zip used in the original upgrade from the lock file.

        Prefers the ``zip_path`` field recorded at lock-write time so that
        standalone --update-index and --cleanup use the same extension module
        as the original run, even if a new zip has since arrived in the repo root.
        Falls back to ``_find_zip`` for locks written before this field existed.
        """
        if lock and isinstance(lock.get("index_guard_handoff"), dict) and "durable_pack" in lock["index_guard_handoff"]:
            import upgrade_extensions
            return upgrade_extensions.validate_index_guard_durable_pack(root, lock)
        if lock:
            recorded = lock.get("zip_path")
            if recorded:
                p = Path(recorded)
                if p.exists():
                    return p
        return _find_zip(root)

    def _unrecovered_review_or_docs_gate(lock: dict | None) -> bool:
        """Refuse every publication/cleanup path while a typed gate is failed."""

        failed_phase = (
            lock.get("failed_phase") if isinstance(lock, dict) else None
        )
        if _is_post_docs_gate_failure(lock):
            _err(
                "Index publication and cleanup are refused while the retained "
                f"upgrade lock has failed_phase={failed_phase!r}: the docs gate "
                f"passed and a later step failed. Run {_docs_resume_command()}, then "
                "retry the requested phase."
            )
            return True
        if failed_phase not in {"review_sidecar_cleanup", "docs_gate"}:
            return False
        if failed_phase == "review_sidecar_cleanup":
            _err(
                "Index publication and cleanup are refused while the retained "
                "upgrade lock has failed_phase='review_sidecar_cleanup'. Stop "
                "the dashboard and every attached MCP/agent host, then re-run "
                "the full upgrade."
            )
            return True
        _err(
            "Index publication and cleanup are refused while the retained "
            f"upgrade lock has failed_phase={failed_phase!r}. Resolve the "
            f"docs findings, run {_docs_resume_command()}, then retry the requested "
            "phase."
        )
        return True

    def _new_code_upgrade_backstop(
        lock: dict | None,
        *,
        current_lock_held: bool = False,
    ) -> tuple[object | None, str | None, dict | None, int | None]:
        """Materialize migrations that a pre-upgrade runner could not know.

        The parent process may have loaded an older ``upgrade_wavefoundry``
        before extracting this release.  Its next ``--update-index`` or
        ``--cleanup`` invocation does run this newly installed module, so this
        is the mandatory fail-closed boundary before index publication.
        """

        if not isinstance(lock, dict):
            return None, None, None, None
        # The cutover decision needs the pre-upgrade installed version, which
        # cannot be recomputed from disk post-extract; the upgrade lock state
        # (written at preflight) is its carrier. A lock without a usable
        # from_version falls to the cleanup's fail-safe pre-1.15 default.
        lock_from_version = lock.get("from_version")
        try:
            sidecar_counts = phase_review_evidence_sidecar_cleanup(
                root,
                from_version=(
                    lock_from_version
                    if isinstance(lock_from_version, str)
                    else None
                ),
                current_lock_held=current_lock_held,
            )
        except SystemExit as exc:
            message = str(exc)
            upgrade_lib.update_upgrade_lock(
                root,
                failed_phase="review_sidecar_cleanup",
            )
            _err(
                "Retired review-evidence sidecar cleanup is refused before "
                f"index publication: {message}"
            )
            return None, None, None, 1
        upgrade_lib.update_upgrade_lock(root, review_sidecar_cleanup=sidecar_counts)
        return None, None, None, None

    # Index/cleanup verbs are retained upgrade phases, not independent
    # maintenance commands.  Reacquire the exact lifecycle -> publication
    # transaction before their first checkpoint-dependent read and retain it
    # through every mutation.  This also makes the publication guard return
    # immediately while a standalone phase is running instead of letting a
    # lifecycle caller wait on a different lock domain.
    standalone_transaction = None
    if args.update_index or args.rebuild_index or args.cleanup:
        import lifecycle_lock

        standalone_transaction = lifecycle_lock.lifecycle_publication_transaction(root)
        try:
            standalone_transaction.__enter__()
            lock = upgrade_lib.read_upgrade_lock(root)
            if _unrecovered_review_or_docs_gate(lock):
                standalone_transaction.__exit__(None, None, None)
                return 1
            backfill, _run_id, summary, gate_error = _new_code_upgrade_backstop(
                lock, current_lock_held=True
            )
            if gate_error is not None:
                standalone_transaction.__exit__(None, None, None)
                return gate_error
        except (
            lifecycle_lock.LifecycleLockBusy,
            lifecycle_lock.LifecycleLockUnavailable,
        ) as exc:
            _err(_strict_transaction_refusal(exc))
            return 3
        except BaseException:
            standalone_transaction.__exit__(*sys.exc_info())
            raise

    # ── Standalone --update-index ──────────────────────────────────────────────
    if args.update_index:
        _open_log(root, mode="a")
        try:
            lock = upgrade_lib.read_upgrade_lock(root)
            _rb_from = lock.get("from_version") if lock else None
            _rb_to = lock.get("to_version") if lock else None
            _rb_zip = _zip_from_lock(lock)
            _rb_ctx = UpgradeContext(root, _rb_from, _rb_to, _rb_zip, args.yes)
            _rb_ext = _load_extension_module(_rb_zip)
            _run_hook("pre_index_update", _rb_ctx, _rb_ext)
            # Wave 1p3dk / 1p3ho: always call phase_index_update — the indexer's
            # internal auto-escalate handles the chunker/walker bump full-rebuild
            # case. Trust the indexer; no explicit force-rebuild routing.
            _ui_published = bool(phase_index_update(root))
            # Wave 1ryce: lifecycle scheme-v2 provisioning backstop from NEW code. An MCP wf_upgrade
            # from a version BEFORE 1.10.1 runs the pre-upgrade orchestrator through preflight (which
            # therefore has no Phase 2c) and the old server may never reach the phase_cleanup backstop —
            # so the repo silently stays on v1 IDs. This `--update-index` subprocess runs the freshly
            # extracted (NEW) code and is invoked by every MCP upgrade flow post-extract, so it is the
            # reliable new-code place to heal. Idempotent (a repo already on scheme_version v2 is a no-op)
            # and fail-safe (a config error degrades to a recovery pointer — never fails the index phase).
            _ensure_lifecycle_policy_backstop(root)
            # Wave 1u2b0: rendered-permissions backstop from NEW code, same old-code-window
            # precedent as the two backstops above — an upgrade runs Phase 1 on the
            # already-imported OLD orchestrator, which never passes --include-permissions, so
            # without a backstop the upgrade that installs the permission surface renders none.
            # This site covers the MCP flows that run --update-index; the DEFAULT path (which
            # never does) is covered by the sibling call in the `--cleanup` branch below.
            # Permissions-only, idempotent, fail-safe.
            _ensure_rendered_permissions_backstop(root)
            _rb_ctx.index_published = _ui_published
            if _ui_published:
                _run_hook("post_index_update", _rb_ctx, _rb_ext)
            # 1u44n: stamp the lock from the OBSERVED outcome only; a failed
            # publication records index_publication_failed and exits non-zero
            # instead of a false process-level success.
            _record_index_publication_outcome(root, _ui_published)
            if not _ui_published:
                return 1
            _clear_legacy_memory_checkpoint(root)
            upgrade_lib.clear_failed_phase(root, "index_update")
        finally:
            _close_log()
            if standalone_transaction is not None:
                standalone_transaction.__exit__(*sys.exc_info())
        return 0

    # ── Standalone --rebuild-index ─────────────────────────────────────────────
    if args.rebuild_index:
        _open_log(root, mode="a")
        try:
            lock = upgrade_lib.read_upgrade_lock(root)
            _rb_from = lock.get("from_version") if lock else None
            _rb_to = lock.get("to_version") if lock else None
            _rb_zip = _zip_from_lock(lock)
            _rb_ctx = UpgradeContext(root, _rb_from, _rb_to, _rb_zip, args.yes)
            _rb_ext = _load_extension_module(_rb_zip)
            _run_hook("pre_index_rebuild", _rb_ctx, _rb_ext)
            _ri_published = bool(phase_index_rebuild(root))
            _run_hook("post_index_rebuild", _rb_ctx, _rb_ext)
            # 1u44n: stamp the lock from the OBSERVED outcome only (see
            # --update-index above).
            _record_index_publication_outcome(root, _ri_published)
            if not _ri_published:
                return 1
            _clear_legacy_memory_checkpoint(root)
            upgrade_lib.clear_failed_phase(root, "index_rebuild")
        finally:
            _close_log()
            if standalone_transaction is not None:
                standalone_transaction.__exit__(*sys.exc_info())
        return 0

    # ── Standalone --cleanup ───────────────────────────────────────────────
    if args.cleanup:
        _open_log(root, mode="a")
        try:
            lock = upgrade_lib.read_upgrade_lock(root)
            # Wave 1p44o — distinguish "no lock" (warn, don't print a phantom
            # summary) from a real or failed lock, and surface the failure phase.
            _cl_present = lock is not None
            _cl_from = lock.get("from_version") if lock else None
            _cl_to = lock.get("to_version") if lock else None
            _cl_zip = _zip_from_lock(lock)
            _cl_pruned = (lock.get("pruned_count") or 0) if lock else 0
            # True when a Phase 4 publication was OBSERVED successful and its
            # completion recorded (1u44n: never merely attempted).
            _cl_rebuilt = bool(lock.get("index_rebuilt_at")) if lock else False
            # 1u44n: an OBSERVED failed/refused publication recorded by any of
            # the three writers; distinguishes "failed" from "not run".
            _cl_index_failed = (
                bool(lock.get("index_publication_failed")) if lock else False
            )
            _cl_failed = lock.get("failed_phase") if lock else None
            # This run's cutover counts (recorded by the new-code backstop above)
            # ride into the operator summary so the machine-readable channel can
            # scope reload-vs-restart guidance after the lock is removed.
            _cl_sidecar = lock.get("review_sidecar_cleanup") if lock else None
            _cl_ctx = UpgradeContext(root, _cl_from, _cl_to, _cl_zip, args.yes)
            _cl_ext = _load_extension_module(_cl_zip)
            # Wave 1u2b0: DEFAULT-PATH permissions backstop. The `--update-index` site
            # below covers MCP flows that run that subprocess, but an ordinary upgrade
            # never does: its primary phase renders surfaces and runs Phase 4 inline and
            # then exits. Cleanup is the one phase every documented upgrade path reaches
            # in a FRESH process (`upgrade-wavefoundry --cleanup` on the CLI, and the
            # `--cleanup` subprocess the MCP `wf_upgrade(phase="cleanup")` spawns), so it
            # is the reliable new-code place on the default path — the same reasoning that
            # gives `_ensure_lifecycle_policy_backstop` a second site inside phase_cleanup.
            # Placed BEFORE phase_cleanup so the delta this pass records in the upgrade
            # lock is still there when phase_cleanup reads it for the operator consent
            # line, and before the lock is removed. Gated on the lock: with no upgrade in
            # flight, cleanup prints its "nothing to clean up" warning and returns, and
            # mutating a committed operator file there would be a silent write outside an
            # upgrade. Permissions-only, idempotent, fail-safe.
            if _cl_present:
                _ensure_rendered_permissions_backstop(root)
            _cl_retired = _retired_model_cleanup_result()
            if _cl_present and _cl_failed in {None, "retired_model_cleanup"}:
                _cl_retry = _cl_failed == "retired_model_cleanup"
                _cl_retired = _run_retired_model_cleanup(root, _cl_to)
                _cl_status = _cl_retired["retired_model_cleanup_status"]
                if _cl_retry and _cl_status == "not_applicable":
                    # 1v0r0 repair (F2): a RETRY of a failed cleanup whose
                    # authority revalidation refused (`not_applicable`, e.g.
                    # an in-flight index build opened a new epoch) must not
                    # clear the failure or overwrite the partial lists the
                    # failed run preserved in the lock. Only a `complete`
                    # retry clears the failed phase below.
                    _cl_retired = _retired_model_cleanup_from_mapping(lock)
                    _err(
                        "retired_model_cleanup retry refused: the semantic "
                        "authority (current model-set manifest plus a stable "
                        "index.sqlite epoch) could not be revalidated, "
                        "for example while an index build is in flight. The "
                        "failure marker and partial cleanup lists are "
                        "retained; retry wf_upgrade(phase='cleanup') once "
                        "the index is stable."
                    )
                else:
                    upgrade_lib.update_upgrade_lock(root, **_cl_retired)
                    if _cl_status == "failed":
                        _cl_failed = "retired_model_cleanup"
                        upgrade_lib.update_upgrade_lock(
                            root,
                            failed_phase=_cl_failed,
                            failed_at=datetime.datetime.now(
                                datetime.timezone.utc
                            ).isoformat(),
                        )
                        _err(
                            "retired_model_cleanup_failed: an owned retired model "
                            "component could not be removed; the upgrade lock is "
                            "retained. Retry with wf_upgrade(phase='cleanup')."
                        )
                    elif _cl_retry:
                        upgrade_lib.clear_failed_phase(root, "retired_model_cleanup")
                        _cl_failed = None
            elif _cl_present:
                _cl_retired = _retired_model_cleanup_from_mapping(lock)
            _run_hook("pre_cleanup", _cl_ctx, _cl_ext)
            phase_cleanup(
                root=root,
                from_version=_cl_from,
                to_version=_cl_to,
                zip_path=_cl_zip,
                pruned_count=_cl_pruned,
                ran_index_rebuild=_cl_rebuilt,
                failed_phase=_cl_failed,
                lock_present=_cl_present,
                review_sidecar_cleanup=(
                    _cl_sidecar if isinstance(_cl_sidecar, dict) else None
                ),
                index_update_failed=_cl_index_failed,
                retired_model_cleanup=_cl_retired,
                dependency_provisioning_failed=(
                    bool(lock.get("dependency_provisioning_failed")) if lock else False
                ),
            )
            _run_hook("post_cleanup", _cl_ctx, _cl_ext)
        finally:
            _close_log()
            if standalone_transaction is not None:
                standalone_transaction.__exit__(*sys.exc_info())
        return 0

    # ── Standalone --resume-after-gate (waves 1p44r / 1t3dm) ──────────────
    if getattr(args, "resume_after_gate", False):
        _open_log(root, mode="a")
        gate_transaction = None
        try:
            import lifecycle_lock
            import review_policy_upgrade

            gate_transaction = lifecycle_lock.lifecycle_publication_transaction(root)
            try:
                gate_transaction.__enter__()
                # A pause invalidates earlier observations.  Repeat the full
                # policy/carrier/nonclosed-wave preflight before the docs gate
                # can clear its retained failure marker.
                review_policy_upgrade.plan_review_policy_upgrade(root)
            except (
                ValueError,
                lifecycle_lock.LifecycleLockBusy,
                lifecycle_lock.LifecycleLockUnavailable,
            ) as exc:
                if gate_transaction is not None:
                    gate_transaction.__exit__(*sys.exc_info())
                    gate_transaction = None
                _err(f"upgrade resume preflight failed: {exc}")
                return 1
            lock = upgrade_lib.read_upgrade_lock(root)
            if lock is None:
                _err("No upgrade lock found — nothing to resume.")
                return 1
            failed_phase = lock.get("failed_phase") if isinstance(lock, dict) else None
            if failed_phase != "docs_gate" and not _is_post_docs_gate_failure(lock):
                _err(
                    "Resume-after-gate requires a retained lock whose failed_phase is "
                    f"'docs_gate' or '{POST_DOCS_GATE_PHASE}'; found "
                    f"failed_phase={failed_phase!r}. Resolve the upgrade manually or "
                    "re-run the full upgrade."
                )
                return 1
            _log(
                "\n── Resume: re-running the docs gate against the "
                "already-extracted tree ──"
            )
            try:
                # The resume branch builds no ext_mod and dispatches no hook —
                # it has no zip to load one from — so the pre_docs_gate repair
                # cannot reach it. Call the INSTALLED extension directly. That
                # is not the class-b trap Requirement 7 warns about: resume
                # runs strictly post-extraction (it requires a docs_gate or
                # post_docs_gate failure), so the installed module is
                # already the new one. Without this, a repository that halted
                # on a declaring scaffold stays halted on every resume, which
                # is the one path it can travel.
                _repair_declaring_scaffold_on_resume(root)
                review_policy_upgrade.refresh_review_status_blocks(root)
                phase_docs_gate(root)
            except SystemExit:
                upgrade_lib.update_upgrade_lock(
                    root,
                    failed_phase="docs_gate",
                    failed_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                )
                _err(
                    "Docs gate still failing — lock retained "
                    "(failed_phase=docs_gate); resolve the findings and run "
                    f"{_docs_resume_command()} again."
                )
                _close_log()
                raise
            # Gate passed. The docs failure becomes a post_docs_gate failure
            # until ordinary index publication succeeds, so a failure below
            # remains resumable without extracting the pack again.
            def _retain_post_docs_gate_failure() -> None:
                current = upgrade_lib.read_upgrade_lock(root) or {}
                # A sidecar-cleanup failure keeps its own label: its recovery
                # (stop attached hosts, re-run the full upgrade) differs.
                if current.get("failed_phase") == "review_sidecar_cleanup":
                    return
                upgrade_lib.update_upgrade_lock(
                    root,
                    failed_phase=POST_DOCS_GATE_PHASE,
                    failed_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                )

            _retain_post_docs_gate_failure()
            lock = upgrade_lib.read_upgrade_lock(root)
            backfill, run_id, summary, gate_error = _new_code_upgrade_backstop(
                lock,
                current_lock_held=True,
            )
            if gate_error is not None:
                # The backstop labels its own failure; restore the
                # resumable one unless it is the sidecar cleanup's.
                _retain_post_docs_gate_failure()
                return gate_error
            _gate_zip = _zip_from_lock(lock)
            _gate_ctx = UpgradeContext(root, lock.get("from_version"), lock.get("to_version"), _gate_zip, args.yes)
            _gate_ext = _load_extension_module(_gate_zip)
            _run_hook("post_docs_gate", _gate_ctx, _gate_ext)
            _run_hook("pre_index_update", _gate_ctx, _gate_ext)
            published = bool(phase_index_update(root))
            _gate_ctx.index_published = published
            _record_index_publication_outcome(root, published)
            if not published:
                return 1
            _run_hook("post_index_update", _gate_ctx, _gate_ext)
            _clear_legacy_memory_checkpoint(root)
            upgrade_lib.update_upgrade_lock(root, failed_phase=None, failed_at=None, current_phase="index_complete")
        finally:
            _close_log()
            if gate_transaction is not None:
                gate_transaction.__exit__(*sys.exc_info())
        if _auto_cleanup_ready(root, args.no_auto_cleanup):
            return _run_auto_cleanup(root)
        _log("Docs gate and index publication complete. Run --cleanup to finish the upgrade.")
        return 0

    # ── Full upgrade: phases 0–3 ───────────────────────────────────────────
    _log(f"\nWavefoundry Upgrade — {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')}")
    _log(f"Repository root: {root}")

    # Phase 0 — Pre-flight. Upgrade joins the exact lifecycle/publication lock
    # domain before inspecting mutable project state and holds both throughout
    # this process-bounded transaction.
    import lifecycle_lock

    upgrade_transaction = lifecycle_lock.lifecycle_publication_transaction(root)
    try:
        upgrade_transaction.__enter__()
    except (lifecycle_lock.LifecycleLockBusy, lifecycle_lock.LifecycleLockUnavailable) as exc:
        _err(_strict_transaction_refusal(exc))
        return 3
    upgrade_transaction_open = True
    try:
        _open_log(root, mode="w")
        log_path = upgrade_log_path(root)
        _log(f"  Upgrade log: {log_path}")
        _log(f"  Watch:       tail -f {log_path}")
        import upgrade_lib
        previous_embedded_source_proof = (upgrade_lib.read_upgrade_lock(root) or {}).get("embedded_source_proof")
        try:
            from_version, to_version, zip_path = phase_preflight(
                root,
                yes=args.yes,
                explicit_pack=Path(args.pack) if args.pack else None,
                # _report_pending_upgrade already validated any retained full
                # continuation before restoration. Its same target is recovery,
                # not an ordinary repeated adoption.
                retained_recovery=(args.rebuild_storage or upgrade_lib.read_upgrade_lock(root) is not None),
            )
        except BaseException:
            upgrade_transaction.__exit__(*sys.exc_info())
            upgrade_transaction_open = False
            raise

        selected_feature_zip = zip_path
        embedded_source_proof = None
        preserved_source_proof = previous_embedded_source_proof
        import embedded_model_bundle
        raw_source_proof = os.environ.get(embedded_model_bundle.SOURCE_PROOF_ENV)
        if (raw_source_proof is not None
                and not (isinstance(previous_embedded_source_proof, dict)
                         and str(selected_feature_zip) == previous_embedded_source_proof.get("path"))):
            preserved_source_proof = embedded_model_bundle.source_handoff(
                root, selected_feature_zip, args.expected_pack_sha256, raw_source_proof)
        selected_model_bundle = _matching_model_bundle(selected_feature_zip) if selected_feature_zip is not None else None
        if zip_path is not None:
            try:
                zip_path = _stage_pack_for_consumption(
                    zip_path,
                    args.expected_pack_sha256,
                )
            except (OSError, ValueError) as exc:
                upgrade_transaction.__exit__(*sys.exc_info())
                upgrade_transaction_open = False
                _err(f"upgrade_protocol_invalid: cannot freeze selected feature pack: {exc}")
                return 3

        if zip_path is not None and (selected_model_bundle == selected_feature_zip or preserved_source_proof is not None):
            import embedded_model_bundle
            has_embedded_models = selected_model_bundle == selected_feature_zip
            if (isinstance(preserved_source_proof, dict)
                    and str(selected_feature_zip) == preserved_source_proof.get("path")):
                embedded_model_bundle.validate_retained(root, preserved_source_proof)
                if _file_sha256(zip_path) != preserved_source_proof["sha256"]:
                    raise ValueError("retained source changed during staging")
                embedded_source_proof = preserved_source_proof
            else:
                embedded_source_proof = embedded_model_bundle.retain(root, zip_path)
            _cleanup_verified_pack(zip_path, _VERIFIED_PACK_IDENTITIES.get(str(zip_path)))
            zip_path = Path(embedded_source_proof["path"])
            selected_feature_zip = zip_path
            if has_embedded_models:
                selected_model_bundle = zip_path

        # Build context and load extension module from zip (before extraction).
        ctx = UpgradeContext(root, from_version, to_version, zip_path, args.yes)
        # Hooks consume the private verified copy, but restart commands need the
        # selected archive's locator. Content hashes, not temporary names, bind it.
        ctx.selected_feature_zip = selected_feature_zip
        ctx.rebuild_storage = args.rebuild_storage
        ext_mod = _load_extension_module(zip_path)

        try:
            _run_hook("post_preflight", ctx, ext_mod)
        except BaseException:
            if embedded_source_proof is not None:
                embedded_model_bundle.cleanup(root, embedded_source_proof, preserve=preserved_source_proof)
            else:
                _cleanup_verified_pack(zip_path, _VERIFIED_PACK_IDENTITIES.get(str(zip_path)))
            raise

        # The complete review-policy/config/carrier/wave plan is a true preflight:
        # no manifest copy, checkpoint, extraction, rendering, or policy write may
        # precede it. The immutable observations are revalidated by the apply step.
        import review_policy_upgrade

        try:
            policy_plan = review_policy_upgrade.plan_review_policy_upgrade(root)
        except ValueError as exc:
            upgrade_transaction.__exit__(*sys.exc_info())
            upgrade_transaction_open = False
            _err(f"upgrade review-policy preflight failed before mutation: {exc}")
            return 1

        # Preserve target-bound authority even when a previous partial extraction
        # replaced MANIFEST but never reached VERSION.
        try:
            snapshot_created = _save_old_manifest_snapshot(
                root, str(to_version or _read_pack_version(root)),
            )
        except (OSError, ValueError) as exc:
            upgrade_transaction.__exit__(*sys.exc_info())
            upgrade_transaction_open = False
            _err(f"upgrade stopped before extraction: cannot preserve MANIFEST: {exc}")
            return 1

        try:
            # Write upgrade lock (zip_path recorded so --rebuild-index / --cleanup can
            # reload the same extension module without guessing from the current repo state).
            pack_protocol = 2
            if zip_path is not None:
                try:
                    pack_protocol = int(
                        __import__("upgrade_protocol").read_pack_protocol(zip_path)[
                            "upgrade_protocol_version"
                        ]
                    )
                except ValueError:
                    # phase_preflight is the mandatory fail-closed validator. This
                    # compatibility fallback is reachable only by tests/embedded
                    # callers that replace that boundary wholesale.
                    pack_protocol = 2
            upgrade_lib.write_upgrade_lock(
                root,
                from_version=from_version,
                to_version=to_version or "unknown",
                zip_path=zip_path,
                runner_protocol=2,
                pack_protocol=pack_protocol,
            )
            verified_pack_identity = _VERIFIED_PACK_IDENTITIES.get(str(zip_path))
            if verified_pack_identity is not None:
                upgrade_lib.update_upgrade_lock(root, verified_pack_identity=verified_pack_identity)
            if selected_feature_zip is not None:
                upgrade_lib.update_upgrade_lock(
                    root,
                    **_model_bundle_lock_fields(selected_feature_zip, selected_model_bundle),
                )
                if selected_model_bundle is not None:
                    _log(f"  Matching offline model-set asset found: {selected_model_bundle.name}")
            if embedded_source_proof is not None:
                upgrade_lib.update_upgrade_lock(root, embedded_source_proof=embedded_source_proof)
            _log("  Upgrade lock written — dashboard will pause indexing.")


        except BaseException:
            if snapshot_created:
                _discard_old_manifest_snapshot(root)
            upgrade_transaction.__exit__(*sys.exc_info())
            upgrade_transaction_open = False
            _close_log()
            raise

        # Wave 1p44o — data-safety: track whether the tree has been mutated (zip
        # extracted / surfaces rendered / files pruned) and which phase is running,
        # so the except SystemExit handler can RETAIN the lock with a failure marker
        # on a post-mutation failure instead of tearing the guard down on a
        # half-replaced tree.
        tree_mutated = False
        current_phase = "init"

        try:
            # Packaged upgrades execute the new pre-extract migration from the zip.
            # A current-tree upgrade has no extension module, so run that same
            # shipped migration directly before any framework mutation.
            if zip_path is None:
                current_phase = "runtime_lock_cutover"
                import upgrade_extensions

                upgrade_extensions.pre_extract(ctx)
                import sqlite_storage_migration
                sqlite_storage_migration.prepare_upgrade(ctx)

            # Wave 1p3dk / 1p3ho: snapshot the consumer's pre-existing framework
            # version constants BEFORE extract so we can log any transitions in
            # the upgrade output. The transitions themselves are operator-visible
            # signals; the indexer's `build_index` auto-escalate handles
            # chunker/walker rebuilds and the graph layer rebuilds on first query
            # when GRAPH_BUILDER_VERSION advances. We log, then trust.
            ctx.pre_extract_chunker_versions = _snapshot_pre_extract_chunker_versions(root)
            _pre_extract_all_versions = _snapshot_pre_extract_versions(root)

            # Apply zip if found
            if zip_path:
                current_phase = "extract"
                _run_hook("pre_extract", ctx, ext_mod)
                # Recheck the private verified pack and current project data
                # after hooks; the preview/initial check is not publication authority.
                if not _check_project_scan_rules(root, zip_path):
                    raise SystemExit(3)
                # Wave 1p44r — extract idempotence: if the on-disk framework already
                # equals to_version, do NOT destructively re-extract (e.g. when retrying
                # preflight_to_docs_gate after a docs-gate failure on an at-target tree).
                if _tree_already_at(root, to_version):
                    _log(
                        f"\n── Phase 0b: Tree already at {to_version} — "
                        "skipping re-extract (idempotent) ──"
                    )
                else:
                    _log(f"\n── Phase 0b: Applying zip {zip_path.name} ──")
                    with zipfile.ZipFile(zip_path, "r") as zf:
                        tree_mutated = True  # A failed extraction can already have written files.
                        _skipped_members = _extract_feature_members(zf, root)
                        _withheld_names = _withheld_member_names(zf)
                    # Tree is now half-replaced — from here a failure must RETAIN the
                    # lock (wave 1p44o) rather than remove it.
                    tree_mutated = True
                    _log(f"  Extracted {zip_path.name}")
                    if _skipped_members:
                        _log(
                            f"  Withheld {_skipped_members} non-feature or preexisting "
                            "project-owned member(s) from extraction: "
                            f"{_describe_withheld_members(_withheld_names)}."
                        )
                _run_hook("post_extract", ctx, ext_mod)

                # Note any framework version transitions in the upgrade log.
                # Don't branch on them — Phase 4 always runs phase_index_update at
                # the end, and the indexer's auto-escalate routes to full rebuild
                # when needed. The log is the operator-visible signal that the
                # rebuild will be substantial rather than incremental.
                _transitions = _detect_version_transitions(_pre_extract_all_versions, root)
                if _transitions:
                    _log("\n⚠  Framework version transitions detected:")
                    for _name, _old, _new in _transitions:
                        _log(f"   {_name}: {_old} → {_new}")
                    _log(
                        "   Phase 4 will run a full re-embed where the semantic "
                        "versions changed (indexer auto-escalate); the graph layer "
                        "is re-extracted in Phase 4b during THIS upgrade when "
                        "GRAPH_BUILDER_VERSION advanced (graph-only, fresh "
                        "subprocess). Reload MCP (wf_reload_mcp) or restart the "
                        "host after the upgrade so a running server does not keep "
                        "the old graph extractor."
                    )
                    # Track for compat with v1 tests + post-condition path.
                    _chunker_transition = next(
                        ((o, n) for nm, o, n in _transitions if nm.startswith("CHUNKER_VERSION")),
                        None,
                    )
                    if _chunker_transition is not None:
                        ctx.chunker_version_bumped = True
                        ctx.chunker_version_transition = _chunker_transition
                else:
                    # 1p5do: no transitions detected — surface the rebuild signal when there was no
                    # baseline to compare against (otherwise this stays silent exactly when it matters).
                    _warn_if_no_version_baseline(_pre_extract_all_versions, root)

            # Apply the preflighted review-policy plan before any renderer can
            # rewrite the carrier bytes that the plan deliberately fingerprints.
            # Extraction may replace framework code, but the already-imported
            # module and immutable plan remain the transaction authority.
            current_phase = "review_policy_migration"

            def _policy_checkpoint(phase: str, relative_path: str) -> None:
                upgrade_lib.update_upgrade_lock(
                    root,
                    current_phase=phase,
                    last_completed_path=relative_path,
                )

            policy_summary = review_policy_upgrade.apply_review_policy_upgrade(
                root, policy_plan, checkpoint=_policy_checkpoint
            )
            upgrade_lib.update_upgrade_lock(
                root,
                current_phase="review_policy_migration_complete",
                review_policy_migration=policy_summary,
            )
            _log(
                "\n── Phase 0c: Review-policy migration ──\n  "
                + json.dumps(policy_summary, sort_keys=True)
            )

            # Phase 1
            current_phase = "surface_rendering"
            _run_hook("pre_surface_rendering", ctx, ext_mod)
            tree_mutated = True  # Rendering may partially mutate before raising.
            phase_surface_rendering(root)
            # Surface rendering mutates the tree even when no zip was applied
            # (upgrade-from-current-tree path) — mark mutated here too.
            tree_mutated = True
            _run_hook("post_surface_rendering", ctx, ext_mod)

            # Wave 1p44p follow-up — stamp framework_revision now that VERSION is
            # extracted and the manifest is rendered, so the installed-revision marker
            # tracks the pack instead of freezing at the pre-upgrade value.
            if _stamp_manifest_revision(root):
                _log(f"  Installed revision: stamped framework_revision = {_read_pack_version(root)}")

            # Phase 2
            current_phase = "pruning"
            _run_hook("pre_pruning", ctx, ext_mod)
            pruned_count = phase_pruning(root)
            if pruned_count is not None:
                _discard_old_manifest_snapshot(root)
            # Persist the prune count so --cleanup can report it accurately.
            upgrade_lib.update_upgrade_lock(root, pruned_count=pruned_count)
            _run_hook("post_pruning", ctx, ext_mod)

            # Wave 1u8r2: retire the old generated per-record memory pointers
            # before docs lint and index publication. The archive bodies are the
            # authority; projects without the exact legacy directory are untouched.
            current_phase = "legacy_memory_pointer_migration"
            import memory_records
            migrated_manifest = memory_records.migrate_legacy_memory_pointers(root)
            if migrated_manifest is not None:
                _log(f"  Migrated legacy memory pointers to {migrated_manifest}")

            # Phase 2b — Wave 1p44z: materialize the committer-derived secrets policy
            # BEFORE the first docs gate (which runs the secrets scan), so a fresh
            # project is never blocked by the framework-default confirmation threshold.
            current_phase = "policy_materialization"
            _log("\n── Phase 2b: Secrets policy ──")
            _log(f"  {materialize_secrets_policy(root)}")

            # Phase 2c — provision/migrate the lifecycle-ID scheme-v2 policy
            # (epoch = rollout date, offset clears scanned history). Idempotent:
            # a repo already on v2 is left unchanged. RuntimeError (corrupt config /
            # failed atomic write) converts to SystemExit so the pipeline's failure
            # handler records failed_phase in the retained lock and closes the log
            # instead of leaking a raw traceback.
            current_phase = "lifecycle_policy_materialization"
            _log("\n── Phase 2c: Lifecycle-ID policy ──")
            try:
                _log(f"  {materialize_lifecycle_policy(root)}")
            except RuntimeError as exc:
                _err(f"  ERROR: {exc}")
                raise SystemExit(1)

            current_phase = "review_sidecar_cleanup"
            sidecar_counts = phase_review_evidence_sidecar_cleanup(
                root, from_version=from_version, current_lock_held=True
            )
            upgrade_lib.update_upgrade_lock(
                root,
                current_phase="review_sidecar_cleanup_complete",
                review_sidecar_cleanup=sidecar_counts,
            )
            _log(
                "\n── Phase 2d: Retired review-evidence sidecar cleanup ──\n  "
                + json.dumps(sidecar_counts, sort_keys=True)
                + (
                    "\n  Full restart of every attached MCP/agent host (including "
                    "this one) is required before lifecycle mutation resumes."
                    if sidecar_counts.get("restart_required")
                    else ""
                )
            )

            # Phase 3
            current_phase = "docs_gate"
            _run_hook("pre_docs_gate", ctx, ext_mod)
            phase_docs_gate(root)
            # A prior attempt may have retained a docs-gate failure before the
            # operator repaired the exact worklist.  Successful lint is the
            # authority that clears that stale marker before ordinary indexing.
            upgrade_lib.update_upgrade_lock(
                root,
                current_phase="docs_gate_complete",
                failed_phase=None,
                failed_at=None,
            )
            # A post-docs-gate hook failure retains the existing recovery label.
            current_phase = POST_DOCS_GATE_PHASE
            import memory_backfill
            memory_backfill.begin_lifecycle_inventory(root)
            _run_hook("post_docs_gate", ctx, ext_mod)
            import memory_backfill
            report = memory_backfill.historical_memory_report(root, entry_path="upgrade")
            upgrade_lib.update_upgrade_lock(root, historical_memory_report=report)

            # Phase 4 — Wave 1p3dk / 1p3ho: always run index update at the end of
            # upgrade so operators don't have to remember a separate
            # `--update-index` invocation. The indexer's `build_index`
            # auto-escalate handles both cases (chunker/walker bumped → full
            # rebuild; otherwise → incremental). Trust the indexer to do whatever
            # it needs; the version-transition log in Phase 0b already signals to
            # the operator what to expect.
            current_phase = "index_update"
            _run_hook("pre_index_update", ctx, ext_mod)
            index_published = bool(phase_index_update(root))
            ctx.index_published = index_published
            _record_index_publication_outcome(root, index_published)
            if index_published:
                _run_hook("post_index_update", ctx, ext_mod)
        except SystemExit as exc:
            # A phase or hook failed (phase_docs_gate raises sys.exit(1) on a docs
            # gate failure; hooks may sys.exit too). Only discard a snapshot created
            # by this attempt when no framework writer has started.
            if snapshot_created and not tree_mutated:
                _discard_old_manifest_snapshot(root)
            # Wave 1uf67: the typed action-required memory checkpoint (exit code 4
            # with a token/run-id-bearing action_required block in the lock) is a
            # designed pause, not a failure. Skip failure finalization so the
            # checkpoint's lock state stays untouched, and print checkpoint
            # wording instead of failure prose.
            import upgrade_extensions
            guard_action = upgrade_extensions.read_index_guard_action(root, exc.code)
            if guard_action is not None and getattr(exc, "index_guard_token", None) == guard_action.get("token"):
                _log("Index upgrade paused: stop the repository hosts and run the reported confirmation command. The upgrade checkpoint is retained.")
                upgrade_transaction.__exit__(*sys.exc_info())
                upgrade_transaction_open = False
                _close_log()
                raise
            _finalize_failed_upgrade(root, tree_mutated, current_phase)
            upgrade_transaction.__exit__(*sys.exc_info())
            upgrade_transaction_open = False
            _close_log()
            raise
        except BaseException:
            if snapshot_created and not tree_mutated:
                _discard_old_manifest_snapshot(root)
            _finalize_failed_upgrade(root, tree_mutated, current_phase)
            upgrade_transaction.__exit__(*sys.exc_info())
            upgrade_transaction_open = False
            _close_log()
            raise

        upgrade_transaction.__exit__(None, None, None)
        upgrade_transaction_open = False

        if index_published and _auto_cleanup_ready(root, args.no_auto_cleanup):
            return _run_auto_cleanup(root)

        # Wave 1p8kz — emit the structured summary sentinel now (end of the default primary phase) so the
        # wf_upgrade() call returns data['summary'] WITH the 1p8et reconciliation findings, instead of
        # only on the separate --cleanup phase (where the agent often isn't looking). Full operator prose
        # still prints at cleanup. Wave 1u44o: the summary is DELEGATED to the freshly extracted tree's
        # producer (this process imported the OLD module before Phase 0b extraction, so its own builder
        # is the one-cycle-late reporting window); the in-process builder survives only as the marked
        # degradation fallback inside this single mutually exclusive emit site.
        _emit_primary_summary_via_delegate_or_fallback(
            root,
            from_version,
            to_version,
            zip_path,
            pruned_count,
            review_sidecar_cleanup=sidecar_counts,
            index_published=index_published,
        )

        if not index_published:
            _err("Index publication failed; phases 0–4 are not complete. "
                 "Inspect the reported index repair and retained recovery state "
                 "before continuing with --cleanup.")
            _close_log()
            return 1

        _log(
            "\n✓ Phases 0–4 complete. Proceed with agent editing pass, then run:\n"
            "    upgrade-wavefoundry --cleanup\n"
            "\n(Re-run upgrade-wavefoundry --update-index manually only if you edit "
            "additional files post-upgrade and want the index refreshed.)"
        )
        _close_log()

        return 0

    finally:
        try:
            if upgrade_transaction_open:
                upgrade_transaction.__exit__(*sys.exc_info())
        finally:
            _close_log()

if __name__ == "__main__":
    sys.exit(main())
