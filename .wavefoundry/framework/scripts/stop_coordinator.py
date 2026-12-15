#!/usr/bin/env python3
"""Turn-end dispatch shared by the Claude and Codex Stop adapters."""

from __future__ import annotations

import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import time

if __name__ == "__main__" or sys.pycache_prefix is None:
    sys.dont_write_bytecode = True
SCRIPTS = Path(__file__).resolve().parent
ROOT = SCRIPTS.parents[2]
INDEX = ROOT / ".wavefoundry" / "index"


def detach(script: Path, *args: str) -> None:
    """Do not keep a host pipe or Windows console alive in the child."""
    python = Path(sys.executable)
    options = {}
    if os.name == "nt":
        if python.with_name("pythonw.exe").is_file():
            python = python.with_name("pythonw.exe")
        options["creationflags"] = (subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
                                    | getattr(subprocess, "CREATE_NO_WINDOW", 0))
    else:
        options["start_new_session"] = True
    subprocess.Popen([str(python), "-I", "-B", str(script), *args], cwd=str(ROOT),
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     close_fds=True, **options)


def schedule_refresh(host: str) -> None:
    if not INDEX.is_dir() or INDEX.is_symlink() or not (SCRIPTS / "indexer.py").is_file():
        return
    # Only Claude produces edit markers. Never walk the checkout on the host pipe.
    if host == "codex" or any((INDEX / name).is_file() for name in ("reindex-pending", "stop-refresh.inflight")):
        detach(SCRIPTS / "stop_coordinator.py", "--refresh", host)


def refresh(host: str) -> None:
    """Serialize overlapping Stops through build completion, outside the host."""
    from runtime_lock import RuntimeFileLock

    if not INDEX.is_dir() or INDEX.is_symlink():
        return
    with RuntimeFileLock(INDEX / "stop-refresh.lock"):
        if (SCRIPTS / "venv_bootstrap.py").is_file():
            import venv_bootstrap
            venv_bootstrap.activate_tool_venv(allow_version_mismatch=True)
            if venv_bootstrap.activation_deferred() == "version_mismatch":
                return
        import indexer
        import subprocess_util
        if indexer._index_build_lock_held(INDEX)[0] is not False:
            return
        pending = INDEX / "reindex-pending"
        claim = INDEX / "stop-refresh.inflight"
        marked = pending.is_file() or claim.is_file()
        if not marked and (host != "codex" or indexer.project_index_inputs_stale(ROOT) is not True):
            return
        if indexer._index_build_lock_held(INDEX)[0] is not False:
            return
        # Rename competes atomically with the monitor's unlink. If this worker
        # dies, the next lock holder retries the claim. One build covers both
        # an abandoned claim and a more recent pending edit.
        if marked and pending.is_file():
            try:
                pending.replace(claim)
            except FileNotFoundError:
                pass
        if marked and not claim.is_file():
            return
        # The indexer still takes the canonical whole-index lock. A separate
        # edit during the build owns its own marker, which we never clear here.
        try:
            interpreter = subprocess_util.windowless_pythonw() or sys.executable
            subprocess_util.isolated_run(
                [interpreter, "-I", "-B", str(SCRIPTS / "indexer.py"),
                 "--root", str(ROOT), "--content", "all"], cwd=str(ROOT),
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True, check=True,
            )
        except (OSError, subprocess.CalledProcessError):
            if marked:
                indexer.mark_reindex_pending(INDEX)
            return
        if marked:
            claim.unlink(missing_ok=True)
        indexer.record_hook_reindex_spawn(INDEX)


def coordinate(host: str) -> None:
    deadline = time.monotonic() + 25
    # Reserve a private, non-inheritable response stream. Imports and children
    # can bypass Python stream redirection, so silence descriptor 1 itself.
    with os.fdopen(os.dup(1), "w", encoding="utf-8", newline="\n") as response:
        with open(os.devnull, "wb") as sink:
            os.dup2(sink.fileno(), 1)
        try:
            result = runpy.run_path(str(SCRIPTS / "honest_account_hook.py"))["stop_response"]([host, "stop"])
            if result is not None:
                print(json.dumps(result), file=response, flush=True)
        except BaseException:
            pass
        try:
            runpy.run_path(str(SCRIPTS / "stop_projection.py"))["main"]()
        except BaseException:
            pass
        try:
            schedule_refresh(host)
        except BaseException:
            pass
        try:
            runpy.run_path(str(SCRIPTS / "stop_capture.py"))["main"](ROOT, deadline)
        except BaseException:
            pass


if __name__ == "__main__":
    try:
        sys.path.insert(0, str(SCRIPTS))
        try:
            import bytecode_cache
            bytecode_cache.configure()
        except Exception:
            pass
        if len(sys.argv) == 3:
            first, second = sys.argv[1:]
            if first in ("claude", "codex") and second == "stop":
                coordinate(first)
            elif first == "--refresh" and second in ("claude", "codex"):
                refresh(second)
    except BaseException:
        # A missing dependency or busy refresh lock never requests a continuation.
        pass
