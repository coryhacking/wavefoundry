"""Supervise the registered install audit without blocking the MCP event loop."""
from __future__ import annotations

import asyncio
import contextvars
from contextlib import suppress
import functools
import json
import math
import os
import queue
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

import contained_files
import subprocess_util
import runtime_lock

_WORK_MARGIN = 60.0
_CLEANUP = 10.0
_STAGES = ("log_read", "log_parse", "lint", "classification", "artifacts", "baseline")
_FAILURES = {
    "audit_busy": "Another audit owns this project. Retry when it finishes.",
    "audit_changed": "The install log changed. Retry against the current log.",
    "audit_timeout": "Audit deadline reached. Check the last stage and retry.",
    "audit_cancelled": "Audit cancelled. Retry against the current log.",
    "audit_failed": "Audit worker failed. Check local setup and retry.",
}
_current = contextvars.ContextVar("install_audit", default=None)
# Only true in the dedicated child. Lint must inherit its supervised group.
in_worker = False


def worker() -> None:
    """Private child protocol. Only the final result can carry tool payloads."""
    global in_worker
    in_worker = True
    from wf_server import server_impl

    root = Path(sys.argv[1])
    phase = None if sys.argv[2] == "None" else int(sys.argv[2])

    def stage(name):
        print(json.dumps({"stage": name}), flush=True)

    try:
        with runtime_lock.RuntimeFileLock(root / ".wavefoundry/locks/install-audit.lock"):
            result = server_impl.wf_audit_install_response(root, phase=phase, stage=stage)
            print(json.dumps({"result": result}), flush=True)
    except runtime_lock.RuntimeLockBusy:
        print(json.dumps({"failure": "audit_busy"}), flush=True)


def _worker_command(root, phase):
    return [sys.executable, "-B", "-c", "from wf_server import server_impl; from install_audit import worker; worker()",
            str(root), str(phase)]


def _read_messages(stream, messages):
    # A Windows pipe cannot be polled with select(). This reader owns no
    # project state and EOF follows termination of the supervised tree.
    with stream:
        try:
            for line in stream:
                messages.put(json.loads(line))
        finally:
            messages.put(None)


class _Call:
    def __init__(self):
        from wf_server import server_impl
        self.start = time.monotonic()
        self.call_id = uuid.uuid4().hex
        self.cancel = threading.Event()
        self._ownership = threading.Lock()
        self._process = None
        self._permit = None
        self.progress = queue.SimpleQueue()
        self.stages = []
        self.lint = server_impl.DOCS_LINT_FULL_SCAN_TIMEOUT_DEFAULT
        self.deadline = self.start + self.lint + _WORK_MARGIN
        self.trace = queue.SimpleQueue()
        self.flushed = threading.Event()

    def stage(self, name):
        self.stages.append({"stage": name, "elapsed_seconds": round(time.monotonic() - self.start, 3)})
        self.progress.put(name)
        self.trace.put({"call_id": self.call_id, "bound_seconds": self.deadline - self.start + _CLEANUP,
                        "stages": self.stages.copy()})

    def record(self, root):
        # Keep filesystem latency off both the event loop and the child
        # supervisor. The finite stage sequence bounds this queue per call.
        slot = int(self.call_id[:4], 16) % 64
        path = root / ".wavefoundry/cache/install-audit" / f"{slot}.json"
        try:
            while (data := self.trace.get()) is not None:
                self._write(root, path, data)
        finally:
            self.flushed.set()

    def _write(self, root, path, data):
        try:
            try:
                entry = path.lstat()
                identity = (entry.st_dev, entry.st_ino)
            except FileNotFoundError:
                identity = None
            contained_files.write_contained_bytes(
                root, path, (json.dumps(data) + "\n").encode(), mode=0o600,
                no_links=True, expected_identity=identity,
            )
        except (OSError, contained_files.ContainedFileRefused):
            # Never substitute client payloads or a less restrictive file write.
            item = data["stages"][-1]
            print(f"install audit {self.call_id} {item['stage']} {item['elapsed_seconds']}s",
                  file=sys.stderr, flush=True)

    def failure(self, code):
        from wf_server import server_impl
        last = self.stages[-1]["stage"] if self.stages else "dispatch"
        return server_impl._response(
            "error", {"status": code, "call_id": self.call_id, "last_stage": last,
                      "bound_seconds": self.deadline - self.start + _CLEANUP},
            diagnostics=[{"code": code, "message": _FAILURES[code]}],
            next_tools=["wf_audit_install"], usage="wf_audit_install()",
        )

    def _allowed(self):
        return not self.cancel.is_set() and time.monotonic() < self.deadline

    def _own(self, process):
        with self._ownership:
            self._process = process
            if self._allowed() and self._permit is not None:
                try:
                    self._permit.write(b"1")
                except OSError:
                    pass  # An exited child will fail the result check.
                else:
                    return
        # Cancellation can also arrive inside the OS spawn call.
        self._stop()

    def _exited(self):
        # Serialize reaping with group termination so a reused pid cannot
        # identify a different process between checking and signalling.
        with self._ownership:
            return self._process.poll() is not None

    def _stop(self):
        with self._ownership:
            if self._permit is not None:
                self._permit.close()
            process = self._process
            if process is None or process.returncode is not None:
                return
            stop = min(self.deadline, time.monotonic()) + _CLEANUP
            subprocess_util._kill_process_tree(process, timeout=max(0.01, stop - time.monotonic() - 0.5))
            while process.poll() is None and time.monotonic() < stop:
                time.sleep(0.01)

    def interrupt(self):
        self.cancel.set()
        # The original thread can still be inside the launcher. Termination
        # must not wait for that thread to return, or block MCP dispatch.
        return asyncio.create_task(asyncio.to_thread(self._stop))

    def supervise(self, root, phase):
        from wf_server import server_impl
        self.stage("handler")
        if self.cancel.is_set() or time.monotonic() >= self.deadline:
            return self.failure("audit_timeout")
        messages = queue.SimpleQueue()
        # Popen can block after OS launch but before returning a handle.
        # Until ownership is registered, EOF revokes the child's permission
        # to import the handler, start lint or touch the project.
        command = _worker_command(root, phase)
        command[3] = "import os\nif os.read(0, 1) != b'1': raise SystemExit(1)\n" + command[3]
        reader, writer = os.pipe()
        try:
            with os.fdopen(reader, "rb") as token, os.fdopen(writer, "wb", buffering=0) as permit:
                with self._ownership:
                    self._permit = permit
                process = subprocess_util.isolated_popen(
                    command, cwd=str(server_impl.SCRIPTS_DIR),
                    launch_allowed=self._allowed, on_spawn=self._own,
                    env=subprocess_util.utf8_child_env(), stdin=token,
                    stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
                    encoding="utf-8", errors="replace", creationflags=subprocess_util.no_window_creationflags(),
                )
        except InterruptedError:
            if self._allowed():
                raise
            return self.failure("audit_cancelled" if self.cancel.is_set() else "audit_timeout")
        try:
            threading.Thread(target=_read_messages, args=(process.stdout, messages), daemon=True).start()
            limit = self.deadline
            result = None
            while not self.cancel.is_set():
                remaining = limit - time.monotonic()
                if remaining <= 0:
                    return self.failure("audit_timeout")
                try:
                    msg = messages.get(timeout=min(0.05, remaining))
                except queue.Empty:
                    continue
                if msg is None:
                    # Do not reap before EOF. A descendant can hold the pipe
                    # open even if the immediate child has already exited.
                    while not self._exited():
                        if self.cancel.wait(0.01) or time.monotonic() >= limit:
                            return self.failure("audit_timeout")
                    if process.returncode or not isinstance(result, dict):
                        return self.failure("audit_failed")
                    return result
                if msg.get("stage") in _STAGES:
                    name = msg["stage"]
                    if name == "lint":
                        limit = min(self.deadline, time.monotonic() + self.lint)
                    elif name == "classification":
                        limit = self.deadline
                    self.stage(name)
                elif msg.get("failure") in _FAILURES:
                    result = self.failure(msg["failure"])
                elif "result" in msg:
                    result = msg["result"]
                else:
                    return self.failure("audit_failed")
            return self.failure("audit_cancelled")
        finally:
            self._stop()

    def run(self, root, original, args, kwargs):
        from wf_server import server_impl
        lint = server_impl.docs_lint_full_scan_timeout_seconds(root)
        if math.isfinite(lint) and lint > 0:
            self.lint = lint
            self.deadline = self.start + lint + _WORK_MARGIN
        token = _current.set(self)
        try:
            # Execute the usual validation, cost, guard and notice middleware.
            result = original(*args, **kwargs)
        finally:
            _current.reset(token)
        return result


def execute(root, phase):
    return _current.get().supervise(root, phase)


async def _report(mcp, call):
    try:
        context = mcp.get_context()
        meta = context.request_context.meta
        if getattr(meta, "progressToken", None) is None:
            return
        count = 0
        while True:
            try:
                name = call.progress.get_nowait()
            except queue.Empty:
                await asyncio.sleep(0.02)
                continue
            count += 1
            await context.report_progress(progress=count, message=name)
            if name == "response" or name in _FAILURES:
                return
    except Exception:
        # Tokenless/direct calls and disconnected clients still have local evidence.
        return


def register(mcp, tool, get_handler):
    """Adapt the fully decorated synchronous tool, keeping its public schema."""
    import anyio
    original = tool.fn
    # The registration already has the canonical project. Capturing just
    # its path keeps dispatch observable even during lazy handler rebuilds.
    # Roster probes also register a complete surface without a live handler.
    registered_root = getattr(get_handler(), "root", None)

    @functools.wraps(original)
    async def dispatch(*args, **kwargs):
        call = _Call()
        call.stage("dispatch")
        root = registered_root or get_handler().root
        threading.Thread(target=call.record, args=(root,), daemon=True).start()
        work = asyncio.create_task(asyncio.to_thread(call.run, root, original, args, kwargs))
        reporter = asyncio.create_task(_report(mcp, call))
        try:
            while not work.done():
                remaining = call.deadline - time.monotonic()
                if remaining <= 0:
                    await asyncio.wait({work, call.interrupt()}, timeout=max(0, remaining + _CLEANUP))
                    break
                await asyncio.wait({work}, timeout=min(remaining, 0.1))
            if time.monotonic() >= call.deadline:
                result = call.failure("audit_timeout")
            else:
                result = work.result()
            # Freeze the verdict once. Publishing the terminal progress and
            # flushing its trace spend cleanup time, never change the result.
            status = (result.get("data") or {}).get("status")
            call.stage(status if status in _FAILURES else "response")
            remaining = call.deadline + _CLEANUP - time.monotonic()
            # Only notification and trace draining remain. Cancellation can
            # shorten either wait, but cannot retract a published verdict.
            with anyio.CancelScope(shield=True), suppress(asyncio.CancelledError):
                await asyncio.wait({reporter}, timeout=max(0, min(0.1, remaining)))
        except asyncio.CancelledError:
            with anyio.CancelScope(shield=True), suppress(asyncio.CancelledError):
                remaining = call.deadline + _CLEANUP - time.monotonic()
                await asyncio.wait({work, call.interrupt()}, timeout=max(0, min(_CLEANUP, remaining)))
            call.stage("audit_cancelled")
            raise
        finally:
            reporter.cancel()
            call.trace.put(None)
            with anyio.CancelScope(shield=True), suppress(asyncio.CancelledError):
                until = min(time.monotonic() + 0.1, call.deadline + _CLEANUP)
                while not call.flushed.is_set() and time.monotonic() < until:
                    await asyncio.sleep(0.002)
        return result

    tool.fn = dispatch
    tool.is_async = True
