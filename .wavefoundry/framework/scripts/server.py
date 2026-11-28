#!/usr/bin/env python3
"""Wavefoundry MCP server — thin runner (stdio transport, reloadable impl)."""
from __future__ import annotations

import argparse
import importlib
import io
import os
import sys
import threading
from pathlib import Path
from typing import Any, Optional

# Change 1zyv1: bytecode goes only to the project cache (``bytecode_cache``),
# never beside the sources; writes stay off until configure() enables the cache.
if __name__ == "__main__" or sys.pycache_prefix is None:
    sys.dont_write_bytecode = True

_SCRIPTS_DIR = Path(__file__).resolve().parent
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))

import bytecode_cache  # noqa: E402

if __name__ == "__main__":
    bytecode_cache.configure()

import repo_root
import setup_readiness
import runtime_advisory


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Wavefoundry MCP server (stdio transport)", allow_abbrev=False)
    parser.add_argument("--root", default=None, help="Repository root (default: auto-discover)")
    parser.add_argument("--dry-run", action="store_true", help="Verify server initialization without starting stdio transport.")
    return parser.parse_args(argv)


_SETUP_LOADED_IDENTITY = setup_readiness.capture_loaded_identity()
_STARTUP_ASSESSMENT: dict[str, Any] | None = None
_STARTUP_ROOT: Path | None = None


def _setup_command(root: Path | None = None) -> str:
    root = root or _STARTUP_ROOT or repo_root.discover_root(None)
    return setup_readiness.format_command(setup_readiness.repository_launcher_argv(
        root, 'setup', '--root', str(root)))


def _assess_startup(root: Path, *, report: bool = True) -> dict[str, Any]:
    result = setup_readiness.assess_setup(root, loaded_identity=_SETUP_LOADED_IDENTITY)
    if report and result["status"] != "ready":
        print(setup_readiness.format_text(result), file=sys.stderr)
    return result


# Wave 1zfd9: MCP startup installs missing or version-incompatible declared
# dependencies when they are the only thing blocking it. The record lives in the
# runner (it survives implementation reload) and is read through a provider.
_STARTUP_INSTALL: Optional[dict[str, Any]] = None
_STARTUP_INSTALL_LOCK = threading.Lock()
_BACKGROUND_INSTALL_SPECS: list[str] = []
_INSTALL_OK = ("installed", "already_installed")
# setup_index.STARTUP_UV_REFUSED, spelled here because setup_index is imported only when an
# install is needed (its import reconfigures stdio).
_UV_REFUSED = "uv_refused"


def _uv_refusal_fields(outcome: dict[str, Any]) -> dict[str, Any]:
    """The refused-uv detail a startup install outcome carries, for the status snapshot."""
    detail = outcome.get("uv_refusal")
    return {"uv_refusal": dict(detail)} if isinstance(detail, dict) else {}


def _startup_install_snapshot() -> Optional[dict[str, Any]]:
    with _STARTUP_INSTALL_LOCK:
        return dict(_STARTUP_INSTALL) if _STARTUP_INSTALL is not None else None


def _set_startup_install(**fields: Any) -> None:
    global _STARTUP_INSTALL
    with _STARTUP_INSTALL_LOCK:
        _STARTUP_INSTALL = {**(_STARTUP_INSTALL or {}), **fields}


def _with_reason(assessment: dict[str, Any], code: str, message: str) -> dict[str, Any]:
    result = dict(assessment)
    result["reasons"] = [*(assessment.get("reasons") or []), {"code": code, "message": message}]
    return result


def _with_uv_refusal(assessment: dict[str, Any], outcome: dict[str, Any], root: Path) -> dict[str, Any]:
    """Add the refused-uv reason, and recommend the operator-owned uv upgrade (change 230k7)."""
    result = _with_reason(assessment, "startup_install_uv_refused", outcome["message"])
    result["actions"] = [{
        "kind": "setup",
        "argv": setup_readiness.repository_launcher_argv(root, "setup", "--root", str(root), "--upgrade-uv"),
    }]
    return result


def _missing_now(root: Path) -> list[str]:
    """Specs still missing, reassessed once the install lock is held."""
    result = setup_readiness.assess_setup(root, loaded_identity=_SETUP_LOADED_IDENTITY)
    return setup_readiness.missing_dependency_specs(result)


# Change 2136x: deployments that install only through setup set this switch. It is
# deliberately not in setup_readiness.ENV_KEYS, so it never changes the stamp identity.
STARTUP_INSTALL_OPT_OUT_ENV = "WAVEFOUNDRY_NO_STARTUP_INSTALL"


def _startup_install_disabled() -> bool:
    return os.environ.get(STARTUP_INSTALL_OPT_OUT_ENV, "").strip().lower() in {"1", "true", "yes", "on"}


def _startup_install_refused(assessment: dict[str, Any], specs: list[str], *, deferrable_only: bool,
                             root: Path | None = None) -> dict[str, Any]:
    """Install nothing; report the blocked state with the ``wf setup`` remedy (change 2136x)."""
    packages = ", ".join(specs)
    message = (
        f"{STARTUP_INSTALL_OPT_OUT_ENV} is set, so MCP startup did not install {packages}; run {_setup_command(root)}."
    )
    print(f"wavefoundry: {message}", file=sys.stderr)
    _set_startup_install(mode="disabled", packages=list(specs), status="disabled", message=message)
    result = _with_reason(assessment, "startup_install_disabled", message)
    if deferrable_only:
        # The server runs without deferrable packages: start, and keep the remedy visible.
        # Otherwise the entry exits on the still-blocked result after printing the remedy.
        result["startup_blocked"] = False
    return result


def _startup_install_gate(root: Path, assessment: dict[str, Any], *, dry_run: bool) -> dict[str, Any]:
    """Install what blocks startup, or plan a background install (wave 1zfd9).

    Returns the assessment startup continues with. Deferrable packages (the
    server runs without them) install in the background after the transport
    starts; anything else installs here, before ``server_impl`` is imported.
    ``--dry-run`` never installs. ``setup_index`` is imported before the
    transport starts in both cases, because its import reconfigures stdio.
    """
    try:
        return _startup_install_gate_unguarded(root, assessment, dry_run=dry_run)
    except Exception as exc:  # noqa: BLE001 - a torn tree or a bug here must not hide the guidance
        print(f"wavefoundry: startup dependency install skipped ({type(exc).__name__}: {exc})", file=sys.stderr)
        return assessment


def _startup_install_gate_unguarded(root: Path, assessment: dict[str, Any], *, dry_run: bool) -> dict[str, Any]:
    global _BACKGROUND_INSTALL_SPECS
    if dry_run:
        return assessment
    # A torn tree can pair this runner with an older assessor; no install then.
    select = getattr(setup_readiness, "startup_install_specs", None)
    specs = select(assessment) if callable(select) else []
    if not specs:
        return assessment
    import setup_index
    import setup_requirements

    deferrable_only = all(spec in setup_requirements.STARTUP_DEFERRABLE_IMPORTS for spec in specs)
    if _startup_install_disabled():
        return _startup_install_refused(assessment, specs, deferrable_only=deferrable_only, root=root)
    if deferrable_only:
        import process_info

        process_info.set_startup_install_pending(
            "MCP startup is installing " + ", ".join(specs) + "; process information is available when it finishes"
        )
        _BACKGROUND_INSTALL_SPECS = list(specs)
        _set_startup_install(mode="background", packages=list(specs), status="pending", message="")
        return _with_reason(
            assessment,
            "startup_install_running",
            "MCP startup is installing " + ", ".join(specs) + " in the background; this notice updates when it finishes.",
        )
    print(
        "wavefoundry: installing missing dependencies before starting: " + " ".join(specs)
        + ". If startup is interrupted, run " + _setup_command(root) + ".",
        file=sys.stderr,
    )
    _set_startup_install(mode="foreground", packages=list(specs), status="running", message="")
    outcome = setup_index.install_requirement_specs(
        specs,
        root=root,
        lock_wait_seconds=setup_index.STARTUP_INSTALL_LOCK_WAIT_SECONDS,
        recheck=lambda: _missing_now(root),
    )
    _set_startup_install(
        status=outcome["status"], packages=outcome["packages"], message=outcome["message"],
        **_uv_refusal_fields(outcome),
    )
    if outcome["status"] not in _INSTALL_OK:
        print(f"wavefoundry: startup dependency install did not complete: {outcome['message']}", file=sys.stderr)
    # Reassess once; a still-blocked result exits without retrying.
    reassessed = _assess_startup(root, report=False)
    if outcome["status"] == _UV_REFUSED and reassessed.get("status") != "ready":
        # Change 230k7: the refusal stays in the assessment the entry prints before exiting.
        reassessed = _with_uv_refusal(reassessed, outcome, root)
    return reassessed


def _run_background_install(root: Path) -> None:
    """Install the deferrable specs after the transport started (wave 1zfd9); never raises."""
    global _STARTUP_ASSESSMENT
    import process_info

    specs = list(_BACKGROUND_INSTALL_SPECS)
    final: dict[str, Any] = {}
    try:
        import setup_index

        _set_startup_install(status="running")
        outcome = setup_index.install_requirement_specs(specs, root=root, recheck=lambda: _missing_now(root))
        restart_needed = outcome["status"] == "installed" and process_info.psutil_loaded()
        # Recorded only after the reassessment is published (below), so a caller that
        # sees the final status also sees the matching setup notice.
        final = {
            "status": outcome["status"],
            "packages": outcome["packages"],
            "message": outcome["message"],
            "restart_required": restart_needed,
            **_uv_refusal_fields(outcome),
        }
        reassessed = setup_readiness.assess_setup(root, loaded_identity=_SETUP_LOADED_IDENTITY)
        if outcome["status"] == _UV_REFUSED:
            # Change 230k7: a refused uv is reported as a refusal, with its own remedy.
            reassessed = _with_uv_refusal(reassessed, outcome, root)
        elif outcome["status"] not in _INSTALL_OK:
            reassessed = _with_reason(
                reassessed,
                "startup_install_failed",
                "The startup dependency install did not complete: " + outcome["message"],
            )
    except Exception as exc:  # noqa: BLE001 - a background install never breaks the server
        _set_startup_install(status="failed", message=f"{type(exc).__name__}: {exc}; run {_setup_command(root)}")
        reassessed = None
    finally:
        process_info.set_startup_install_pending(None)
    if reassessed is None:
        return
    _STARTUP_ASSESSMENT = reassessed
    try:
        with _reload_lock:
            server_impl._SETUP_STARTUP_RESULT = reassessed
            if _handler is not None:
                guard = getattr(_handler, "_setup_assessment_lock", None) or threading.Lock()
                with guard:
                    _handler._setup_assessment_result = reassessed
    except Exception:  # noqa: BLE001
        pass
    finally:
        _set_startup_install(**final)


import venv_bootstrap

_diagnostic_root: Path | None = None


def _save_startup_failure(root: Path, message: str) -> None:
    """Keep one private observation if a real, locally owned project cache is available."""
    from contained_files import judge_contained_file, write_contained_bytes

    if bytecode_cache.is_linked(root):
        return
    judge_contained_file(root, root / "docs/workflow-config.json")
    target = root / ".wavefoundry/cache/last-startup-failure.log"
    try:
        entry = target.lstat()
    except FileNotFoundError:
        identity = None
    else:
        if entry.st_nlink != 1:
            return
        identity = (entry.st_dev, entry.st_ino)
    data = message.encode("utf-8", errors="backslashreplace")
    if len(data) > 8191:
        data = data[:8188].decode("utf-8", errors="ignore").encode("utf-8") + b"..."
    write_contained_bytes(root, target, data + b"\n", mode=0o600,
                          no_links=True, expected_identity=identity)


def _report_startup_mismatch(base, built_for) -> None:
    message = venv_bootstrap.report_version_mismatch(base, built_for, diagnostic_root=_STARTUP_ROOT)
    if _diagnostic_root is not None:
        try:
            _save_startup_failure(_diagnostic_root, message)
        except (OSError, ValueError, ImportError, RuntimeError):
            pass  # A cache failure must preserve the original exit and diagnostic.


# The supported executable entry assesses before activation (including .pth)
# and before importing the heavyweight implementation. Legacy import callers
# intentionally retain their existing facade behavior.
if __name__ == "__main__":
    _startup_args = parse_args()
    if not _startup_args.dry_run:
        _runtime_advisory = runtime_advisory.python_runtime_advisory()
        if _runtime_advisory is not None:
            print(runtime_advisory.format_advisory(_runtime_advisory), file=sys.stderr)
    _STARTUP_ROOT = repo_root.discover_root(_startup_args.root)
    if not _startup_args.dry_run:
        _diagnostic_root = Path(_startup_args.root).expanduser().absolute() if _startup_args.root else _STARTUP_ROOT
    _STARTUP_ASSESSMENT = _startup_install_gate(
        _STARTUP_ROOT, _assess_startup(_STARTUP_ROOT, report=False), dry_run=_startup_args.dry_run
    )
    if _STARTUP_ASSESSMENT["status"] != "ready":
        print(setup_readiness.format_text(_STARTUP_ASSESSMENT), file=sys.stderr)
    if _STARTUP_ASSESSMENT.get("startup_blocked") and not _BACKGROUND_INSTALL_SPECS:
        if _diagnostic_root is not None and any(
            reason.get("code") in {"environment_missing", "environment_incompatible"}
            for reason in _STARTUP_ASSESSMENT.get("reasons", [])
        ):
            base = venv_bootstrap.tool_venv_base()
            built_for = venv_bootstrap._venv_python_version(base)
            if built_for is not None and built_for != sys.version_info[:2]:
                _report_startup_mismatch(base, built_for)
        raise SystemExit(setup_readiness.exit_code(_STARTUP_ASSESSMENT))

# Activate the shared tool venv IN-PROCESS before any heavy import (wave 1p7pl/1p802). Stdlib-only;
# no-op when already in the venv or when it does not exist yet (fresh bootstrap). No re-exec/child process.
venv_bootstrap.activate_tool_venv(report_mismatch=_report_startup_mismatch)

# wave 1p9i7: fail fast with an actionable message when the venv is missing or broken, rather than
# producing an opaque -32000 JSON-RPC error from an unhandled ImportError during the MCP handshake.
if not venv_bootstrap.tool_venv_python().exists():
    print(
        f"wavefoundry: the tool venv is not set up — run {_setup_command()} to install required packages.",
        file=sys.stderr,
    )
    sys.exit(2)

try:
    import server_impl
except ImportError as exc:
    print(
        f"wavefoundry: server dependency import failed ({exc}) — run {_setup_command()} to reinstall required packages.",
        file=sys.stderr,
    )
    sys.exit(2)

# Un-reloadable runner set (wave 1u2b0): server.py and venv_bootstrap.py both execute at process
# launch and are never replaced by wf_reload_mcp; a change to either on disk requires a full host
# restart. The UNRESOLVED launch paths are captured so a query-time re-read follows a swapped
# symlink target (an upgrade replacing the install). The exec-vs-read launch race (an upgrade
# swapping a file between process exec and this hash read) is an accepted milliseconds-wide window.
# Each ``__file__`` is read defensively: an exotic loader that supplies no ``__file__`` must drop
# that member from the set (identity then degrades to the sentinel below), never raise at import.
SERVER_RUNNER_FILES: tuple[str, ...] = tuple(
    str(Path(candidate))
    for candidate in (
        globals().get("__file__"),
        getattr(venv_bootstrap, "__file__", None),
    )
    if candidate
)

# Capture-at-launch runner identity: a short content hash over the runner set, replacing the old
# frozen "1" protocol constant that could never distinguish a stale runner from a current one.
# This value changes whenever the on-disk runner changes, with no manual bump; wf_server_info
# recomputes the disk-side hash at query time and reports the runner_stale comparison. The
# getattr guard keeps a torn mid-upgrade tree (new runner, older impl without the hash helper)
# launching with the "unavailable" sentinel instead of crashing; comparisons then read null.
# _record_runner_identity below extends the same guarantee to the impl-side setter call.
SERVER_RUNNER_VERSION: str = (
    getattr(server_impl, "compute_runner_identity", lambda _files: None)(SERVER_RUNNER_FILES)
    or "unavailable"
)


def _reload_exception_text(exc: BaseException, context: str, root: Any = None) -> str:
    """``exc`` rendered with no absolute path for a reload diagnostic (wave 1zqe4, 1zqe3).

    Uses ``path_free_exception_text`` over ``root`` (default: the served root
    ``_root``). A ``None`` root (before ``build_server`` has run) or any failure
    falls back to the class and errno name, then to the class name, matching
    the unhandled-exception envelope. The
    original text goes to stderr for the operator. Never raises.
    """
    try:
        print(f"wavefoundry: {context}: {type(exc).__name__}: {exc}", file=sys.stderr)
    except Exception:  # noqa: BLE001 - logging never replaces the diagnostic
        pass
    try:
        lock = server_impl._lifecycle_lock_authority
        served = root if root is not None else _root
        if served is None:
            return lock._cause_label(exc)
        try:
            return lock.path_free_exception_text(exc, served)
        except Exception:  # noqa: BLE001 - echo no text of either exception
            return lock._cause_label(exc)
    except Exception:  # noqa: BLE001 - an older or torn impl may lack the helpers
        return type(exc).__name__


def _record_runner_identity() -> Optional[str]:
    """Publish the capture-at-launch runner identity into the currently loaded impl module.

    Returns ``None`` on success, or a short degradation reason. NEVER raises. Two callers depend
    on that: ``build_server`` (a raise there means the MCP server never builds) and
    ``perform_mcp_reload``, which calls this AFTER closing the old handler, where a raise would
    leave a closed handler installed in a live process.

    A torn mid-upgrade tree can pair this new runner with an older ``server_impl`` whose
    ``set_server_runner_version`` accepts only the version argument; the keyword form then raises
    TypeError. Falling back to the single-argument call keeps such a tree serving (the older impl
    records no runner-file set, so the staleness comparison degrades to null), which is the same
    "launch on the sentinel rather than crash" contract the identity-helper guard above provides.

    The first call therefore catches ``Exception``, not just ``TypeError``, and branches on
    ``TypeError`` for the single-argument retry. A setter that raises anything else (``ValueError``
    from a validating impl, ``OSError`` from one that persists the identity, ``AttributeError``
    from a partially initialised module) has no single-argument retry to offer, so it degrades to
    the returned reason string. Catching only ``TypeError`` here would let those escape and falsify
    the never-raises guarantee at the reload site, leaving the CLOSED pre-reload handler installed.

    A reason built from a caught exception carries its path-free text (wave 1zqe4, 1zqe3), because
    ``perform_mcp_reload`` forwards it to the client as ``runner_identity_unrecorded``; the full
    original text goes to stderr, once per caught exception.
    """
    # The runner survives implementation reload; never recapture updated disk
    # rules as though they were the code with which this process started.
    try:
        server_impl._SETUP_LOADED_IDENTITY = _SETUP_LOADED_IDENTITY
        server_impl._SETUP_STARTUP_ROOT = _STARTUP_ROOT
        server_impl._SETUP_STARTUP_RESULT = _STARTUP_ASSESSMENT
        server_impl._SETUP_STARTUP_INSTALL_PROVIDER = _startup_install_snapshot
    except Exception as exc:
        cause = _reload_exception_text(exc, "could not record setup assessment identity")
        return f"could not record setup assessment identity ({cause}); restart the host"
    setter = getattr(server_impl, "set_server_runner_version", None)
    if setter is None:
        return (
            "server_impl.set_server_runner_version is unavailable (torn mid-upgrade tree); "
            "runner staleness reporting is disabled until the host restarts on a complete tree"
        )
    try:
        setter(SERVER_RUNNER_VERSION, runner_files=SERVER_RUNNER_FILES)
        return None
    except TypeError:
        pass
    except Exception as exc:  # noqa: BLE001; recording identity must never break build or reload
        cause = _reload_exception_text(exc, "could not record the runner identity")
        return (
            f"could not record the runner identity ({cause}); runner "
            "staleness reporting is disabled for this process"
        )
    try:
        setter(SERVER_RUNNER_VERSION)
        return (
            "server_impl.set_server_runner_version does not accept runner_files (older impl on a "
            "torn mid-upgrade tree); runner staleness reads null until the host restarts on a "
            "complete tree"
        )
    except Exception as exc:  # noqa: BLE001; recording identity must never break build or reload
        cause = _reload_exception_text(exc, "could not record the runner identity")
        return (
            f"could not record the runner identity ({cause}); runner "
            "staleness reporting is disabled for this process"
        )


# Fingerprinted sources an in-process reload re-executes. The routing modules
# execute exact source bytes in server_impl (wave 20qvt). The
# root ``server_impl.py`` shim is aliased to it, never re-executed, so it keeps its
# launch value like every other source.
_RELOADED_SOURCES = ("wf_server/server_impl.py", "inference_profile.py", "inference_provider.py")


def _reloaded_source_digests() -> dict[str, str]:
    """Current disk digests of the reload-executed sources; empty on any failure."""
    try:
        fresh = setup_readiness.capture_loaded_identity().get("sources") or {}
        return {name: fresh[name] for name in _RELOADED_SOURCES if isinstance(fresh.get(name), str)}
    except Exception:  # noqa: BLE001 - bookkeeping must never fail a reload
        return {}


def _bytecode_cache_absent(module: Any) -> bool:
    """True when ``module`` has no bytecode cache file on disk. Never raises."""
    try:
        cached = getattr(getattr(module, "__spec__", None), "cached", None)
        return not cached or not os.path.exists(cached)
    except Exception:  # noqa: BLE001 - bookkeeping must never fail a reload
        return False


def _discard_reloaded_bytecode(module: Any) -> bool:
    """Remove ``module``'s cached bytecode so its reload compiles the source it reads.

    A timestamp ``.pyc`` stays valid when replacement source has the same size and
    whole-second mtime, and ``-B`` does not stop Python reading it; the reload would
    then execute the old bytecode while the source hash says new. Returns True only
    when no bytecode cache for the module remains. Never raises.
    """
    try:
        cached = getattr(getattr(module, "__spec__", None), "cached", None)
        if not cached:
            return True
        try:
            os.unlink(cached)
        except FileNotFoundError:
            pass
        return not os.path.exists(cached)
    except Exception:  # noqa: BLE001 - bookkeeping must never fail a reload
        return False


def _refresh_reloaded_source_identity(before_reload: dict[str, str]) -> None:
    """Mark the re-executed implementation and routing sources current in launch identity.

    Updates the runner's identity dict IN PLACE: the implementation module and the
    next handler share this object, and the next reload copies it again, so the
    update survives. Every other source (and the launch ``errors``) keeps its launch
    value. An entry is recorded only when its digest is the same before and after
    the reload, so a file rewritten while the reload read it is never marked current.
    Never raises; an entry whose hash fails is left unchanged.
    """
    try:
        sources = _SETUP_LOADED_IDENTITY.get("sources")
        if not isinstance(sources, dict):
            return
        after_reload = _reloaded_source_digests()
        for name, digest in after_reload.items():
            if digest and before_reload.get(name) == digest:
                sources[name] = digest
    except Exception:  # noqa: BLE001 - bookkeeping must never fail a reload
        return


def __getattr__(name: str) -> Any:
    """Re-export server_impl symbols for tests and legacy ``import server`` callers."""
    return getattr(server_impl, name)

_handler: Optional[server_impl.ImplHandler] = None
_mcp: Any = None  # Wave 131bt (131d8): MCP instance reference for tool re-registration on reload.
_reload_lock = threading.Lock()
_root: Optional[Path] = None  # Wave 1p8kz: stashed at build_server so _get_handler can lazy-build.


def _get_handler() -> server_impl.ImplHandler:
    # Wave 1p8kz — lazy-build the handler when it has not been set yet but the root is known, so a
    # started server never reports handler_not_ready in the startup / post-reload window. The error
    # remains only for a genuinely uninitialized server (no root known).
    global _handler
    if _handler is None:
        if _root is None:
            raise RuntimeError("MCP handler not initialized — call build_server first")
        _handler = server_impl.build_handler(_root)
    return _handler


def _set_handler(handler: server_impl.ImplHandler) -> None:
    global _handler
    _handler = handler


def _set_mcp(mcp: Any) -> None:
    global _mcp
    _mcp = mcp


# Wave 131bt (131d8): tools that survive the re-register pass.
# wf_reload_mcp is defined in build_server (this module) rather than in
# server_impl.register_mcp_surface, so it must not be removed during refresh.
_RELOAD_SURVIVOR_TOOLS: frozenset[str] = frozenset({"wf_reload_mcp"})
_MCP_RELOAD_NOTIFICATION_DISPATCH_STATES: frozenset[str] = frozenset(
    {"not_needed", "deferred", "scheduled", "no_running_loop", "completed", "failed"}
)
_MCP_RELOAD_DIRECT_PUBLIC_DISPATCH_STATES: frozenset[str] = frozenset(
    {"not_needed", "completed", "failed"}
)
_MCP_RELOAD_UPGRADE_PUBLIC_DISPATCH_STATES: frozenset[str] = frozenset(
    {"not_needed", "scheduled", "failed"}
)


def _configure_stdio_for_mcp_transport() -> None:
    """Keep MCP stdio framing byte-stable across native Windows text streams."""
    for stream_name in ("stdin", "stdout", "stderr"):
        stream = getattr(sys, stream_name, None)
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:
            continue
        try:
            kwargs: dict[str, Any] = {"encoding": "utf-8", "newline": "\n"}
            if stream_name in ("stdout", "stderr"):
                kwargs["write_through"] = True
            reconfigure(**kwargs)
        except Exception:
            # Best-effort only: some host-provided stream objects do not support
            # every TextIOWrapper option. Never block MCP startup for diagnostics.
            continue


def _isolate_native_stdout_from_protocol() -> None:
    """Give the MCP JSON-RPC protocol a PRIVATE dup of stdout and point OS fd 1 at ``os.devnull``.

    Native C/C++ extensions — onnxruntime's DirectML/CUDA execution providers enumerating GPU
    adapters on their FIRST load — write diagnostics DIRECTLY to file descriptor 1. When fd 1 is the
    stdio JSON-RPC channel, those bytes corrupt the protocol framing and hang the first call that
    triggers a model load (`wf_gpu_doctor`, and every first semantic search — `code_search` /
    `code_ask` / `docs_search` — plus the background prewarm thread). `contextlib.redirect_stdout`
    only swaps the Python `sys.stdout` object and cannot intercept native fd-1 writes; a per-call
    `os.dup2` on fd 1 is process-global and so is unsafe against the concurrent background prewarm
    thread. This isolates fd 1 ONCE, process-wide and thread-safely.

    The mcp stdio transport writes via `TextIOWrapper(sys.stdout.buffer, …)`, captured when the
    transport starts — i.e. AFTER this runs. So we dup the real stdout to a private fd, repoint
    `sys.stdout` to a buffered writer over that private fd (the transport then writes there → the
    host), and redirect fd 1 → devnull so every native fd-1 write is dropped. Best-effort: build the
    new stream first and only swap when it is ready; on any failure leave `sys.stdout` / fd 1
    untouched so the transport can never be broken by this hardening. ``sys.stderr`` (fd 2) is left
    alone — Python logs still reach the host's stderr."""
    try:
        stdout_fd = sys.stdout.fileno()
    except Exception:
        return  # no real OS fd behind sys.stdout (captured/redirected) — nothing to isolate
    try:
        saved_fd = os.dup(stdout_fd)
    except Exception:
        return
    try:
        # Buffered writer over the PRIVATE dup of the real stdout; mcp reads `sys.stdout.buffer`.
        private_stdout = io.TextIOWrapper(
            io.BufferedWriter(io.FileIO(saved_fd, "w", closefd=True)),
            encoding="utf-8",
            newline="\n",
            write_through=True,
        )
    except Exception:
        try:
            os.close(saved_fd)
        except Exception:
            pass
        return
    try:
        devnull_fd = os.open(os.devnull, os.O_WRONLY)
        os.dup2(devnull_fd, stdout_fd)  # fd 1 → devnull: native writes are dropped process-wide
        os.close(devnull_fd)
    except Exception:
        # Could not point fd 1 at devnull. fd 1 is unchanged (still the pipe); still hand the
        # protocol the private dup so output flows (degraded: no native isolation, but functional).
        pass
    sys.stdout = private_stdout


def _refresh_mcp_tool_surface(
    mcp_instance: Any,
) -> tuple[int, list[str], list[str], list[str], list[dict[str, Any]]]:
    """Tear down and re-register the FastMCP first-party tool set (wave 131d8).

    Returns ``(tools_reregistered_count, description_changed_tools,
    added_tools, removed_tools, warnings)``.
    ``description_changed_tools`` lists tools whose docstring-derived description
    differs between the pre-reload and post-reload FastMCP registry snapshots.
    Server notification dispatch and client adoption are separate states: a
    current model turn may retain its start-of-turn tool list even after the host
    accepts ``notifications/tools/list_changed``.

    Server-side re-registration completes correctly — the FastMCP registry holds
    the freshly-introspected schemas. The propagation gap is between the server
    and the host; the diagnostic tells the operator to check a fresh turn before
    escalating to reconnect and then a full host restart.

    Tools listed in ``_RELOAD_SURVIVOR_TOOLS`` (wf_reload_mcp itself) are
    NOT removed; they continue serving from the build_server closure.
    """
    warnings: list[dict[str, Any]] = []
    if mcp_instance is None:
        warnings.append(
            server_impl._diagnostic(
                "mcp_instance_unavailable",
                "MCP instance reference not set — tool re-registration skipped. "
                "Description-string and parameter changes will not be visible "
                "until a full server restart.",
            )
        )
        return 0, [], [], [], warnings
    pre_reload = server_impl._registered_mcp_tool_names(mcp_instance)
    pre_descriptions = server_impl._registered_mcp_tool_descriptions(mcp_instance)
    to_refresh = pre_reload - _RELOAD_SURVIVOR_TOOLS
    removed = 0
    for name in to_refresh:
        try:
            mcp_instance.remove_tool(name)
            removed += 1
        except Exception as exc:
            cause = _reload_exception_text(exc, f"removing tool {name!r} during reload raised")
            warnings.append(
                server_impl._diagnostic(
                    "tool_remove_warning",
                    f"Removing tool {name!r} during reload raised: {cause}",
                )
            )
    try:
        server_impl.register_mcp_surface(mcp_instance, _get_handler)
    except Exception as exc:
        cause = _reload_exception_text(exc, "register_mcp_surface re-registration failed")
        warnings.append(
            server_impl._diagnostic(
                "register_surface_failed",
                f"register_mcp_surface re-registration failed: {cause}",
            )
        )
        return 0, [], [], [], warnings
    post_reload = server_impl._registered_mcp_tool_names(mcp_instance)
    post_descriptions = server_impl._registered_mcp_tool_descriptions(mcp_instance)
    re_added = len(post_reload & to_refresh)
    # Wave 131bt (131bu): server-side description change detection. Tools whose
    # description differs from the pre-reload snapshot require a full host
    # restart to surface in the host's tool-list display.
    description_changed = sorted(
        name
        for name in (pre_reload | post_reload) - _RELOAD_SURVIVOR_TOOLS
        if pre_descriptions.get(name, "") != post_descriptions.get(name, "")
    )
    added_tools = sorted(post_reload - pre_reload)
    removed_tools = sorted(pre_reload - post_reload)
    return re_added, description_changed, added_tools, removed_tools, warnings


def perform_mcp_reload(*, notify: str = "schedule") -> dict[str, Any]:
    """Reload server_impl + refresh FastMCP tool schemas. Returns version payload.

    Wave 131bt (131d8): after reloading ``server_impl`` for response-shape
    refresh, the FastMCP tool registry is also torn down and re-registered so
    parameter schema and tool description changes land without a server
    restart. A tool-list notification asks clients to refetch, but adoption is
    not observable here: check from a fresh model turn first, reconnect the MCP
    session if it remains stale, and restart the host only as the final fallback.

    ``notify="schedule"`` is the synchronous upgrade-path default and reports
    only that the send task was scheduled. ``notify="defer"`` returns a private
    boolean handoff for the async runner-owned tool, which removes it before
    serialization and awaits the send itself. ``no_running_loop`` is defensive
    helper output; neither production caller exposes it.
    """
    global server_impl
    if notify not in {"schedule", "defer"}:
        raise ValueError(f"unsupported MCP reload notification mode: {notify}")
    with _reload_lock:
        try:
            old = _get_handler()
        except RuntimeError:
            return server_impl._response(
                "error",
                {},
                diagnostics=[server_impl._diagnostic("handler_not_ready", "MCP handler not initialized")],
            )
        try:
            preparation = old.prepare_reload()
        except Exception as exc:
            cause = _reload_exception_text(exc, "reload preparation failed", old.root)
            preparation = {"complete": False, "warnings": [{"resource": "monitor_preparation", "reason": cause}]}
        if not preparation["complete"]:
            return server_impl._response(
                "error",
                {
                    "ok": False,
                    "process": server_impl.server_process_identity(old.root),
                    "reload": {
                        "mode": "in_process", "process_restarted": False,
                        "phase": "prepare", "handler_preserved": True,
                        "message": "Implementation unchanged; preparation failed. "
                        "Handler resources preserved and monitor scheduling resumed.",
                    },
                },
                diagnostics=[server_impl._diagnostic(
                    "handler_preparation_incomplete",
                    f"Monitor preparation incomplete: {item['resource']} ({item['reason']}). "
                    "Retry after active work finishes; restart the MCP host if it remains blocked.",
                ) for item in preparation["warnings"]],
                usage="wf_reload_mcp()",
            )
        close_warnings: list[dict] = []
        try:
            cleanup = old.close()
            if isinstance(cleanup, dict) and not cleanup.get("complete", False):
                close_warnings.extend(
                    server_impl._diagnostic(
                        "handler_cleanup_warning",
                        f"Old handler cleanup incomplete: {item['resource']} ({item['reason']}).",
                    )
                    for item in cleanup.get("warnings", [])
                )
                # Even a malformed/empty failure report must not authorize a new
                # handler while cleanup has explicitly said it is incomplete.
                close_warnings.append(server_impl._diagnostic(
                    "handler_cleanup_incomplete",
                    "Implementation unchanged: old handler cleanup is incomplete. "
                    "Retry reload after its workers stop; restart the MCP host if cleanup remains blocked.",
                ))
        except Exception as exc:
            cause = _reload_exception_text(exc, "old handler close raised", old.root)
            close_warnings.append(
                server_impl._diagnostic("handler_close_warning", f"Old handler close raised: {cause}")
            )
        if close_warnings:
            # Change 22qr4: preparation paused both monitors and close stopped
            # them; the retained handler restarts neither, so say so.
            stopped = ["index_monitor", "ce_projection_monitor"]
            return server_impl._response(
                "error",
                {
                    "ok": False,
                    "process": server_impl.server_process_identity(old.root),
                    "reload": {
                        "mode": "in_process", "process_restarted": False,
                        "phase": "cleanup", "handler_preserved": False,
                        "monitors_stopped": stopped,
                        "message": "Implementation unchanged; cleanup incomplete. "
                        f"Background monitors stopped or paused and not restarted: {', '.join(stopped)}. "
                        "Retry wf_reload_mcp to recover them, or restart the MCP host.",
                    },
                },
                diagnostics=close_warnings, usage="wf_reload_mcp()",
            )
        server_impl._script_cache.clear()
        # Evict wave_lint_lib submodules so lazy imports in server_impl
        # (e.g. wf_scan_secrets_response) pick up the freshly-edited code
        # rather than the cached pre-reload module objects.
        import sys as _sys
        for _key in list(_sys.modules):
            if _key.startswith("wave_lint_lib"):
                del _sys.modules[_key]
        # Only a reload that compiled the source it read may mark that source current.
        # Change 1zyv1: the reload runs with bytecode writes off (restored after);
        # with the project cache's writes on it would write a fresh ``.pyc`` into
        # the prefix, and the check below would then stop recording identity.
        saved_dont_write_bytecode = sys.dont_write_bytecode
        sys.dont_write_bytecode = True
        try:
            before_reload = _reloaded_source_digests() if _discard_reloaded_bytecode(server_impl) else {}
            server_impl = importlib.reload(server_impl)
        finally:
            sys.dont_write_bytecode = saved_dont_write_bytecode
        # The reloaded spec may name a different cache (a changed pycache prefix), and
        # another process may have written one meanwhile; either makes the executed
        # bytes unknown, so record nothing.
        if not _bytecode_cache_absent(server_impl):
            before_reload = {}
        _refresh_reloaded_source_identity(before_reload)
        identity_warning = _record_runner_identity()
        if identity_warning:
            close_warnings.append(
                server_impl._diagnostic("runner_identity_unrecorded", identity_warning)
            )
        try:
            new_handler = server_impl.build_handler(old.root)
        except Exception as exc:
            _set_handler(old)
            cause = _reload_exception_text(exc, "MCP reload failed", old.root)
            return server_impl._response(
                "error",
                {},
                diagnostics=[server_impl._diagnostic("reload_failed", cause)] + close_warnings,
            )
        _set_handler(new_handler)
        # Wave 131bt (131d8): tear down + re-register FastMCP tool schemas so
        # parameter and description changes land in the server-side registry.
        # Wave 131bt (131bu): detect when description strings actually changed
        # and explicitly send the MCP `notifications/tools/list_changed`
        # protocol notification — FastMCP's add_tool/remove_tool do NOT send
        # this notification automatically (verified via SDK source). Without it
        # the client never knows to re-fetch tools/list, which is why a consumer
        # observed description staleness across `/mcp` reconnect. Pushing the
        # notification ourselves uses the existing MCP propagation primitive a
        # spec-conformant client honors by re-fetching. If the host doesn't
        # honor the notification, a full restart remains the fallback — the
        # response surfaces that fallback with description_changed_tools.
        (
            tools_reregistered,
            description_changed,
            added_tools,
            removed_tools,
            refresh_warnings,
        ) = _refresh_mcp_tool_surface(_mcp)
        notification_dispatch = "not_needed"
        notification_send_error: str | None = None
        tool_list_changed = bool(description_changed or added_tools or removed_tools)
        if tool_list_changed:
            if notify == "defer":
                notification_dispatch = "deferred"
            else:
                import asyncio
                try:
                    loop = asyncio.get_running_loop()
                except RuntimeError:
                    notification_dispatch = "no_running_loop"
                else:
                    try:
                        ctx = _mcp.get_context()
                        session = ctx.request_context.session
                        loop.create_task(session.send_tool_list_changed())
                        notification_dispatch = "scheduled"
                    except Exception as exc:
                        notification_dispatch = "failed"
                        notification_send_error = _reload_exception_text(
                            exc, "scheduling notifications/tools/list_changed failed", old.root
                        )
        payload = server_impl.version_payload(
            old.root, server_runner_version=SERVER_RUNNER_VERSION
        )
        payload["ok"] = True
        payload["process"] = server_impl.server_process_identity(old.root)
        payload["reload"] = {
            "mode": "in_process", "process_restarted": False,
            "message": "Implementation reloaded; process unchanged.",
        }
        payload["tools_reregistered"] = tools_reregistered
        payload["description_changed_tools"] = description_changed
        payload["added_tools"] = added_tools
        payload["removed_tools"] = removed_tools
        payload["tool_list_changed_notification_dispatch"] = notification_dispatch
        if notify == "defer":
            payload["tool_list_changed_notification_required"] = tool_list_changed
        diagnostics = close_warnings + refresh_warnings
        # Wave 1z2mc: assess the rebuilt handler now and report it, so a reload
        # tells the agent when setup needs the operator.
        try:
            readiness = new_handler.assess_setup()
        except Exception as exc:  # noqa: BLE001
            readiness = None
            diagnostics.append(
                server_impl._diagnostic(
                    "setup_readiness_unavailable",
                    _reload_exception_text(exc, "setup readiness unavailable after reload", old.root),
                )
            )
        if readiness is not None:
            payload["setup_readiness"] = readiness
            needs_notice = getattr(server_impl, "_setup_needs_agent_notice", None)
            if needs_notice is not None and needs_notice(readiness):
                try:
                    diagnostics.append(server_impl.setup_not_ready_diagnostic(readiness))
                    new_handler._setup_agent_notice_key = server_impl._setup_notice_key(readiness)
                except Exception:  # noqa: BLE001
                    pass
        # Wave 1u2b0: a reload cannot load new runner bytes, so when the runner set changed on
        # disk the reload response must say so in its own voice rather than leaving a bare
        # runner_stale flag under status ok. Same text wf_server_info attaches.
        if payload.get("runner_stale") is True:
            diagnostics.append(
                server_impl._diagnostic(
                    "runner_stale",
                    str(
                        payload.get("runner_stale_detail")
                        or server_impl._runner_stale_detail()
                    ),
                )
            )
        if tool_list_changed:
            change_summary = ", ".join(
                part
                for part in (
                    (
                        "description changes: " + ", ".join(description_changed)
                        if description_changed
                        else ""
                    ),
                    "added: " + ", ".join(added_tools) if added_tools else "",
                    "removed: " + ", ".join(removed_tools) if removed_tools else "",
                )
                if part
            )
            if notification_dispatch == "scheduled":
                diagnostics.append(
                    server_impl._diagnostic(
                        "tool_list_changed_notification_scheduled",
                        "The MCP tool list changed ({changes}). Scheduled "
                        "`notifications/tools/list_changed` on the active event loop; "
                        "this response does not claim completed delivery or client "
                        "adoption. Check from a fresh turn first; if the list is still "
                        "stale, reconnect the MCP server, then restart the host as the "
                        "final fallback.".format(changes=change_summary),
                    )
                )
            elif notification_dispatch == "no_running_loop":
                diagnostics.append(
                    server_impl._diagnostic(
                        "tool_list_changed_notification_no_running_loop",
                        "The MCP tool list changed ({changes}), but the synchronous "
                        "notification helper found no running event loop and did not "
                        "attempt a send. Reconnect the MCP server, then restart the "
                        "host if the list remains stale.".format(changes=change_summary),
                    )
                )
            elif notification_dispatch == "deferred":
                pass
            else:
                diagnostics.append(
                    server_impl._diagnostic(
                        "tool_list_changed_notification_failed",
                        "The MCP tool list changed ({changes}). "
                        "Attempted to send `notifications/tools/list_changed` but "
                        "could not reach the active session ({err}). The MCP host "
                        "will not be told to re-fetch. Reconnect the MCP server, then "
                        "restart the host if the list remains stale.".format(
                            changes=change_summary,
                            err=notification_send_error or "unknown",
                        ),
                    )
                )
        return server_impl._response(
            "ok",
            payload,
            diagnostics=diagnostics,
            usage="wf_reload_mcp()",
        )


def _fastmcp_settings_class() -> Any:
    """mcp's FastMCP ``Settings`` class, or None when this mcp release lacks it."""
    try:
        from mcp.server.fastmcp import server as fastmcp_server
    except Exception:
        return None
    return getattr(fastmcp_server, "Settings", None)


def _disable_fastmcp_dotenv() -> None:
    """Change 1zltt: stop FastMCP from reading a ``.env`` for its settings.

    In mcp 1.x (verified on 1.28.1 with pydantic-settings 2.14.2)
    ``FastMCP.__init__`` builds ``mcp.server.fastmcp.server.Settings``, whose
    ``model_config`` has ``env_file=".env"`` relative to the process working
    directory. The host may launch the server anywhere, so an unrelated
    ``.env`` that this process cannot read or decode crashed startup.
    Wavefoundry configures FastMCP only in code, so the dotenv source is
    disabled on the class (pydantic-settings consults ``model_config`` at
    each instantiation). Process-wide and idempotent; a release without the
    class or the key is left alone, and this never raises.
    """
    try:
        settings_cls = _fastmcp_settings_class()
        config = getattr(settings_cls, "model_config", None)
        if isinstance(config, dict) and "env_file" in config:
            config["env_file"] = None
    except Exception:
        return


def build_server(root: Path):
    from mcp.server.fastmcp import FastMCP
    from contextlib import asynccontextmanager

    @asynccontextmanager
    async def inference_lifespan(app):
        # FastMCP enters this after stdio transport initialization. Building a
        # server (including --dry-run) and implementation reload never enter it.
        try:
            import inference_provider
            inference_provider.start_background(root)
            yield {}
        finally:
            # Reload replaces the handler, so resolve it at exit rather than
            # capturing the startup handler. Serialize with the reload boundary.
            with _reload_lock:
                try:
                    cleanup = _get_handler().close()
                    if isinstance(cleanup, dict) and not cleanup.get("complete", False):
                        print(f"wavefoundry: shutdown cleanup incomplete: {cleanup['warnings']}", file=sys.stderr)
                except Exception as exc:  # preserve a serving exception/cancellation
                    _reload_exception_text(exc, "shutdown handler cleanup failed", root)

    global _root
    _root = root  # Wave 1p8kz: enable _get_handler lazy-build before/after the explicit _set_handler.
    identity_warning = _record_runner_identity()
    if identity_warning:
        print(f"wavefoundry: {identity_warning}", file=sys.stderr)
    _set_handler(server_impl.build_handler(root))
    _disable_fastmcp_dotenv()
    mcp = FastMCP("wavefoundry_mcp", lifespan=inference_lifespan)
    _set_mcp(mcp)  # Wave 131bt (131d8): expose for perform_mcp_reload tool refresh.
    server_impl.register_mcp_surface(mcp, _get_handler)

    _READONLY_TOOL = {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}
    _MUTATING_TOOL = {"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": False}

    @mcp.tool(annotations=_MUTATING_TOOL)
    async def wf_reload_mcp(**kwargs: Any) -> dict[str, Any]:
        """Reload MCP implementation module without restarting the stdio server.

        data.process identifies the retained process and its uptime; data.reload
        explicitly reports in_process and process_restarted=false. Monitor
        preparation pauses callback admission before cleanup; preparation failure
        resumes scheduling and preserves handler resources. data.reload.phase and
        handler_preserved distinguish preparation refusal from destructive cleanup
        failure. Retry after work finishes or restart the host if it remains
        blocked. Tensorwell's shared daemon is unaffected.

        Returns ``framework_version``, ``server_runner_version`` (the capture-at-launch
        runner identity, which a reload never changes), ``runner_disk_identity``,
        ``runner_stale``, ``server_impl_version``, and ``impl_matches_disk`` so callers
        can verify an upgrade was applied in-process. ``runner_stale: true`` means the
        un-reloadable runner files changed on disk and only a full host restart loads them, and the response then also carries a ``runner_stale`` diagnostic naming that restart. ``setup_readiness`` is the rebuilt handler's setup assessment (the same shape ``index_health`` returns); when setup needs the operator it also carries a ``setup_not_ready`` diagnostic naming the reasons and the recommended command, which the agent reports and asks about before running anything. Also returns ``tools_reregistered`` (count of FastMCP tool
        callables refreshed against the freshly-reloaded server_impl) and three
        description-change-propagation fields:

        - ``description_changed_tools`` (list[str]): tool names whose docstring-
          derived description differs from the pre-reload snapshot.
        - ``added_tools`` / ``removed_tools`` (list[str]): callable tool-set
          changes detected across the reload.
        - ``tool_list_changed_notification_dispatch`` (str): ``not_needed``,
          ``completed``, or ``failed``. ``completed`` means the server-side
          send coroutine completed before this tool returned; no value proves
          client adoption.

        The synchronous upgrade caller instead receives ``not_needed``,
        ``scheduled``, or ``failed``. The helper-only ``deferred`` and
        ``no_running_loop`` states, plus the private
        ``tool_list_changed_notification_required`` handoff key, never appear
        in this tool's response. Older transcripts may contain the retired
        ``queued`` value, ``tool_list_changed_notification_sent`` field, and
        ``tool_list_changed_notification_queued`` diagnostic.

        When descriptions or the callable tool set changed, the response also includes a
        structured diagnostic with actionable next steps. A newly added tool may
        remain absent from the current model turn's start-of-turn schema even
        after client adoption, so check a fresh turn before reconnecting; a full
        host restart remains the final fallback.
        """
        bad = server_impl._ensure_no_extra_args("wf_reload_mcp", kwargs)
        if bad is not None:
            return bad
        projection = server_impl.project_pending_context_efficiency(_get_handler())
        if not projection.get("ok"):
            return server_impl._response(
                "error",
                {
                    "failed": True,
                    "stage": "context_efficiency_projection",
                    "projection": projection,
                },
                diagnostics=[
                    server_impl._diagnostic(
                        "context_efficiency_projection_failed",
                        "MCP reload was refused because pending durable context-"
                        "efficiency telemetry could not be projected.",
                    )
                ],
                usage=((__import__("sqlite_storage_migration").accounting_gap_guidance(_get_handler().root)
                        if (projection.get("detail") or {}).get("authority_status") == "accounting_gap" else "")
                       + "Resolve the projection failure, then call wf_reload_mcp() again."),
            )
        result = perform_mcp_reload(notify="defer")
        data = result.get("data")
        if isinstance(data, dict) and projection.get("pending_general_transfer"):
            data["context_efficiency_projection"] = projection
        notification_required = False
        if isinstance(data, dict):
            notification_required = bool(
                data.pop("tool_list_changed_notification_required", False)
            )
            if data.get("tool_list_changed_notification_dispatch") == "deferred":
                data["tool_list_changed_notification_dispatch"] = "not_needed"
        if not notification_required:
            return result

        change_summary = ", ".join(
            part
            for part in (
                (
                    "description changes: "
                    + ", ".join(data.get("description_changed_tools", []))
                    if isinstance(data, dict) and data.get("description_changed_tools")
                    else ""
                ),
                (
                    "added: " + ", ".join(data.get("added_tools", []))
                    if isinstance(data, dict) and data.get("added_tools")
                    else ""
                ),
                (
                    "removed: " + ", ".join(data.get("removed_tools", []))
                    if isinstance(data, dict) and data.get("removed_tools")
                    else ""
                ),
            )
            if part
        )
        try:
            ctx = _mcp.get_context()
            session = ctx.request_context.session
            await session.send_tool_list_changed()
        except Exception as exc:
            if isinstance(data, dict):
                data["tool_list_changed_notification_dispatch"] = "failed"
            result.setdefault("diagnostics", []).append(
                server_impl._diagnostic(
                    "tool_list_changed_notification_failed",
                    "The MCP tool list changed ({changes}). The awaited "
                    "notifications/tools/list_changed send failed ({err}). "
                    "The MCP host may not refetch; reconnect the server, then "
                    "restart the host if the list remains stale.".format(
                        changes=change_summary,
                        err=_reload_exception_text(
                            exc, "awaited notifications/tools/list_changed send failed"
                        ),
                    ),
                )
            )
        else:
            if isinstance(data, dict):
                data["tool_list_changed_notification_dispatch"] = "completed"
            result.setdefault("diagnostics", []).append(
                server_impl._diagnostic(
                    "tool_list_changed_notification_sent",
                    "The MCP tool list changed ({changes}). Completed the "
                    "server-side notifications/tools/list_changed send before "
                    "returning. Client adoption is not observable here, and "
                    "the current model turn may retain its start-of-turn tool "
                    "list. Check from a fresh turn first; if the list is still "
                    "stale, reconnect the MCP server, then restart the host as "
                    "the final fallback.".format(changes=change_summary),
                )
            )
        return result

    # ``wf_reload_mcp`` is registered by this runner after server_impl's main
    # surface normalization. Normalize once more so the runner-owned survivor
    # publishes the same exact argument contract as every reloaded tool.
    server_impl._normalize_first_party_tool_argument_models(mcp)
    # Wave 1zqe4 (1zqe3): render an exception escaping ``wf_reload_mcp`` as the
    # path-free envelope every other tool returns. The pass skips entries it
    # already rendered, so only the runner tool is wrapped here, and a reload
    # keeps that one wrapper. An older impl without the helper leaves the tool
    # unrendered rather than failing the launch.
    apply_render_pass = getattr(server_impl, "_apply_render_pass", None)
    if callable(apply_render_pass):
        apply_render_pass(mcp, _get_handler)
    tool_names = server_impl._registered_mcp_tool_names(mcp)
    violations = server_impl.first_party_tool_names_violating_prefix(tool_names)
    if violations:
        raise RuntimeError(
            "MCP tool name prefix contract violated for: " + ", ".join(violations)
        )
    return mcp


def _adopt_setup_baseline(root: Path, assessment: dict[str, Any]) -> None:
    """Adopt a missing advisory setup stamp after a ready startup assessment (wave 1yzcz).

    Never replaces a readable current-schema stamp and records the sources that
    were assessed; any failure is one stderr line and never affects startup.
    """
    if assessment.get("status") != "ready":
        return
    try:
        setup_readiness.adopt_setup_stamp(root, assessment, _SETUP_LOADED_IDENTITY)
    except (OSError, ValueError) as exc:
        print(f"wavefoundry: setup baseline not recorded: {exc}", file=sys.stderr)


def main(argv: list[str] | None = None) -> int:
    global _STARTUP_ASSESSMENT, _STARTUP_ROOT
    args = parse_args(argv)
    root = repo_root.discover_root(args.root)
    if _STARTUP_ASSESSMENT is None or _STARTUP_ROOT != root or argv is not None:
        _STARTUP_ROOT = root
        _STARTUP_ASSESSMENT = _assess_startup(root)
    if _STARTUP_ASSESSMENT.get("startup_blocked") and not _BACKGROUND_INSTALL_SPECS:
        return setup_readiness.exit_code(_STARTUP_ASSESSMENT)

    if args.dry_run:
        # Wave 1p35d (1p35f): smoke test invoked by setup_wavefoundry.py during
        # install Phase 1. Build the server (verifies all framework imports, tool
        # registration, and framework state) and exit cleanly without entering
        # the stdio transport loop. Any startup failure surfaces as a non-zero
        # exit + a clear error message.
        try:
            mcp = build_server(root)
        except Exception as exc:
            print(
                f"wavefoundry mcp-server --dry-run: FAILED — server build raised "
                f"{type(exc).__name__}: {exc}",
                file=sys.stderr,
            )
            return 1
        # Touch the handler to confirm it initialized.
        try:
            handler = _get_handler()
        except RuntimeError as exc:
            print(
                f"wavefoundry mcp-server --dry-run: FAILED — handler not initialized: {exc}",
                file=sys.stderr,
            )
            return 1
        print(
            f"wavefoundry mcp-server --dry-run: OK "
            f"(root={root}, handler={type(handler).__name__})",
            file=sys.stderr,
        )
        return 0

    _adopt_setup_baseline(root, _STARTUP_ASSESSMENT)
    _configure_stdio_for_mcp_transport()
    # wave 1p8vp: isolate native fd-1 writes (onnxruntime cold-load) from the JSON-RPC channel, once,
    # before the transport captures sys.stdout.buffer. Runs only on the real stdio path (dry-run
    # returns above).
    _isolate_native_stdout_from_protocol()
    mcp = build_server(root)
    if _BACKGROUND_INSTALL_SPECS:
        threading.Thread(
            target=_run_background_install, args=(root,), name="wf-startup-install", daemon=True
        ).start()
    mcp.run(transport="stdio")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
