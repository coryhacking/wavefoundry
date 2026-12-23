#!/usr/bin/env python3
"""Check index dependencies and build the Wavefoundry semantic index."""
from __future__ import annotations

import argparse
import contextlib
import contextvars
import datetime
import errno
import hashlib
import importlib.util
import json
import math
import os

os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
import queue
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time
import zipfile
from pathlib import Path
from typing import NamedTuple

# Change 1zyv1: bytecode goes only to the project cache (``bytecode_cache``),
# never beside the sources; writes stay off until configure() enables the cache.
if __name__ == "__main__" or sys.pycache_prefix is None:
    sys.dont_write_bytecode = True

FASTEMBED_CACHE_DEFAULT = Path.home() / ".wavefoundry" / "cache" / "fastembed"
if not os.environ.get("FASTEMBED_CACHE_PATH"):
    os.environ["FASTEMBED_CACHE_PATH"] = str(FASTEMBED_CACHE_DEFAULT)

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import bytecode_cache  # noqa: E402

if __name__ == "__main__":
    bytecode_cache.configure()

# Change 22qoy: framework imports follow the bytecode guard, or a direct run writes
# ``setup_commands`` bytecode beside the sources.
from setup_commands import setup_command as _setup_command  # noqa: E402
import venv_bootstrap  # the single venv resolver (wave 1p7pl)
import provider_policy
import subprocess_util  # shared subprocess isolation (wave 1p8gu)
import cli_stdio  # shared UTF-8 stdio reconfigure (wave 1p8gv)
import workflow_include_prefixes  # stdlib-only workflow prefix reader (change 2038p)
from trust_bundles import (
    _GENERIC_CA_ENV_VARS, _HOST_AGENT_CA_ENV_VARS, _certifi_default_bundle,
    trust_bundle_candidates,
)
from contained_files import DEFAULT_MAX_BYTES, read_contained_bytes

# Wave 1p8gv: setup is a direct CLI entry (`wf update-indexes`, setup_wavefoundry step 1) that prints
# non-ASCII; reconfigure stdout/stderr to UTF-8 so it never raises on a cp1252 Windows console.
cli_stdio.configure_utf8_stdio()

TIMESTAMP_LOGS_ENV = "WAVEFOUNDRY_TIMESTAMP_LOGS"
from setup_requirements import (APSW_REQUIREMENT, SQLITE_VEC_REQUIREMENT,
                                REQUIRED_IMPORTS, CUDA_DEPENDENCY_IMPORTS, GPU_ACCEL_IMPORTS, parse_args,
                                retry_command, setup_request)


class _TimestampedStream:
    """Line-buffering stream wrapper for log files."""

    def __init__(self, wrapped):
        self._wrapped = wrapped
        self._buffer = ""

    def write(self, text: str) -> int:
        if not text:
            return 0
        self._buffer += text
        while "\n" in self._buffer:
            line, self._buffer = self._buffer.split("\n", 1)
            self._wrapped.write(f"{_utc_log_timestamp()} {line}\n")
        return len(text)

    def flush(self) -> None:
        if self._buffer:
            self._wrapped.write(f"{_utc_log_timestamp()} {self._buffer}")
            self._buffer = ""
        self._wrapped.flush()

    def isatty(self) -> bool:
        return bool(getattr(self._wrapped, "isatty", lambda: False)())

    def __getattr__(self, name: str):
        return getattr(self._wrapped, name)


def _utc_log_timestamp() -> str:
    return datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds")


def _enable_timestamped_stdio() -> None:
    sys.stdout = _TimestampedStream(sys.stdout)
    sys.stderr = _TimestampedStream(sys.stderr)

class ModelPrewarmError(RuntimeError):
    """Raised when a required model cache could not be prepared for setup."""


class ModelPrewarmTimeout(ModelPrewarmError):
    """Deadline abort of an in-process model warm (wave 1p9j0 DF-1). Distinct from a plain
    ``ModelPrewarmError`` because the abandoned warm thread may still be writing the model cache:
    the cache-corruption check would misread an in-flight download as corruption and the quarantine
    would move a directory with live open handles (a raw sharing violation on Windows). Callers
    that repair-and-retry on warm failure must let this propagate instead."""


def _tool_venv_python() -> Path:
    """Tool-venv Python path — delegates to the single resolver (wave 1p7pl)."""
    return venv_bootstrap.tool_venv_python()


def _rmtree_clearing_readonly(path: Path) -> None:
    """Wave 1p9hk: ``shutil.rmtree`` that clears the Windows read-only attribute and retries the failing
    op. On Windows a venv's pip-installed ``.pyd``/``.dll`` native extensions (onnxruntime/apsw/
    fastembed) and mmap'd model artifacts are frequently read-only or held open, and ``os.remove`` raises
    ``PermissionError`` on a read-only file. Mirrors ``upgrade_wavefoundry._remove_deprecated_framework_
    index`` (wave 1p6d6). POSIX has no read-only-blocks-delete semantics, so the handler is a harmless
    no-op there. Unlike ``ignore_errors=True``, this does NOT hide a genuine failure: if a file is held
    open the handler swallows that single op, rmtree still returns, and the CALLER checks ``exists()``
    afterward to surface an actionable error rather than proceeding with a half-gutted venv."""
    def _clear_readonly_and_retry(func, p, _exc):
        try:
            os.chmod(p, stat.S_IWRITE)
            func(p)
        except OSError:
            pass
    _rm_kw = ({"onexc": _clear_readonly_and_retry} if sys.version_info >= (3, 12)
              else {"onerror": _clear_readonly_and_retry})
    shutil.rmtree(path, **_rm_kw)


def _bootstrap_venv(root: Path | None = None, *, lock=None) -> Path:
    """Ensure the tool venv exists; return the path to its Python binary.

    Callers hold the shared dependency-install lock (wave 1zfd9), since this may
    delete and recreate the shared venv; ``lock`` passes its carrier to the
    ``venv`` child on POSIX.
    """
    venv_python = _tool_venv_python()
    venv_dir = venv_python.parent.parent

    # Wave 1p9hk: track whether we attempted a recreate-triggering removal so we can distinguish a
    # healthy existing venv (leave it alone) from a venv we tried and FAILED to remove (surface an error).
    removal_attempted = False

    built_for = venv_bootstrap._venv_python_version(venv_dir)
    if venv_python.exists() and built_for is not None and built_for != sys.version_info[:2]:
        print(
            f"Tool venv at {venv_dir} was built for Python {built_for[0]}.{built_for[1]} "
            f"but setup is running on {sys.version_info[0]}.{sys.version_info[1]}; recreating ...",
            flush=True,
        )
        _rmtree_clearing_readonly(venv_dir)
        removal_attempted = True

    if venv_dir.exists() and not venv_python.exists():
        # Partial venv: directory present but Python binary absent — delete and recreate.
        print(f"Incomplete venv detected at {venv_dir}; recreating ...", flush=True)
        _rmtree_clearing_readonly(venv_dir)
        removal_attempted = True

    # Wave 1p9hk: if a removal was attempted but the directory is still present, rmtree could not fully
    # remove it — on Windows a running MCP host, IDE extension, or terminal commonly holds a .pyd/.dll
    # open (an unclearable lock, not just a read-only attribute). Previously ``ignore_errors=True`` hid
    # this, the ``if not venv_dir.exists()`` gate below was skipped, and _bootstrap_venv returned a
    # mismatched/half-gutted venv_python — the documented ``wf setup`` recovery path dead-ended silently.
    # Surface an actionable error instead of proceeding.
    if removal_attempted and venv_dir.exists():
        raise RuntimeError(
            (f"Could not recreate the tool venv at {venv_dir}: a previous version could not be fully "
            f"removed. On Windows this usually means a running process is holding a file open — close "
            f"the MCP host (quit/restart your agent), any IDE extension using this project, and other "
            f"terminals, then rerun `wf setup`. If it persists, delete {venv_dir} manually and retry.").replace("wf setup", _setup_command(root))
        )

    if not venv_dir.exists():
        print(f"Creating tool venv at {venv_dir} ...", flush=True)
        venv_timeout = _setup_deadlines(root)["venv_create_timeout_seconds"]
        try:
            _run_install_step(
                [sys.executable, "-m", "venv", str(venv_dir)],
                check=True,
                timeout=venv_timeout,
                **_lock_passing_kwargs(lock),
            )
        except subprocess.CalledProcessError as exc:
            print(
                f"Could not create the tool environment at {venv_dir} (exit {exc.returncode}). "
                "Check the Python error above. If access was denied, ask for permission to retry "
                "or use a terminal outside the sandbox.\n" + retry_command(root),
                file=sys.stderr,
            )
            raise SystemExit(2) from exc
        except subprocess.TimeoutExpired:
            # Wave 1p9it: creating a venv is a LOCAL op, so a stall is almost always antivirus/endpoint
            # security scanning the new files, a slow/overloaded disk, or a filesystem lock — not the
            # network. Fail loud rather than hang.
            print(
                (f"Tool-venv creation timed out after {venv_timeout:g}s (`python -m venv {venv_dir}`). "
                "A venv is a local operation, so a stall usually means realtime antivirus/endpoint "
                "security is scanning the new files, the disk is slow/overloaded, or a filesystem lock "
                "is held. Exclude the venv path from realtime AV / free the disk and rerun `wf setup`; "
                "raise `setup.venv_create_timeout_seconds` in docs/workflow-config.json if the machine "
                "is legitimately slow.").replace("wf setup", _setup_command(root)),
                file=sys.stderr,
            )
            raise SystemExit(2)

    return venv_python


def _planned_required_imports() -> dict[str, str]:
    required = dict(REQUIRED_IMPORTS)
    if _should_plan_cuda_dependencies():
        required.update(CUDA_DEPENDENCY_IMPORTS)
    if _should_plan_gpu_accel_dependencies():
        required.update(GPU_ACCEL_IMPORTS)
    return required


def _should_plan_cuda_dependencies() -> bool:
    requested = os.environ.get(provider_policy.REQUESTED_PROVIDER_ENV, "auto").strip().lower()
    if requested in {"cpu", "coreml", "dml", "directml", "openvino", "migraphx", "rocm"}:
        return False
    return provider_policy.nvidia_gpu_present()


def _should_plan_gpu_accel_dependencies() -> bool:
    """Plan `onnx` when a static-shape model path can run.

    GPU embedders need it for CoreML/CUDA/ROCm/DirectML acceleration. Wave 1p52p also made the
    cross-encoder reranker hardware-selected: GPU uses FP16 and CPU uses INT8, but BOTH paths build a
    static ONNX graph. Therefore CPU-only installs still need `onnx` unless reranking is explicitly
    disabled.
    """
    if os.environ.get("WAVEFOUNDRY_DISABLE_RERANKER", "").strip().lower() in {"1", "true", "yes", "on"}:
        requested = os.environ.get(provider_policy.REQUESTED_PROVIDER_ENV, "auto").strip().lower()
        if requested == "cpu" or not (provider_policy.apple_silicon_present() or provider_policy.nvidia_gpu_present()):
            return False
    return True


def _missing_in_venv(venv_python: Path, required_imports: dict[str, str] | None = None) -> list[str]:
    """Return dist specs for packages that are absent OR whose installed version violates their pin.

    Wave 1p95u: the check is version-aware, not presence-only. A dependency is flagged when it is not
    importable (as before) OR when it carries a version constraint (e.g. ``apsw==3.53.4.0``,
    ``tree-sitter>=0.24,<0.26``) and the version installed in the tool venv falls outside that
    specifier — so a pinned version bump reaches existing installs on ``wf setup`` / ``wf_upgrade``,
    not just fresh installs. The returned spec IS the ``REQUIRED_IMPORTS`` key, so ``_install_deps``
    resolves the venv to exactly the pinned version (an ``==`` pin downgrades a newer build; a range
    pin leaves any satisfying version untouched — see the spec's Decision Log). Version checking
    uses ``packaging`` in the venv; if ``packaging`` is unavailable or a spec/version cannot be parsed,
    that dependency falls back to presence-only behavior (never raises, never spuriously reinstalls)."""
    required_imports = required_imports or _planned_required_imports()
    mod_to_dist = {mod: dist for dist, mod in required_imports.items()}
    gpu_dists = [dist for dist in CUDA_DEPENDENCY_IMPORTS if dist in required_imports]
    # Wave 1p95u: version-aware probe. Emits the dist spec (the REQUIRED_IMPORTS key) for anything
    # absent OR pin-violating, so _install_deps installs exactly the pinned version. GPU dists keep the
    # dist-name presence check (their import name collides with the CPU package, so find_spec can't tell
    # them apart). packaging is used for specifier satisfaction; any parse/metadata failure degrades to
    # presence-only for that dep (never raises, never spuriously reinstalls).
    probe_source = f'''\
import importlib.util
import importlib.metadata as metadata
mod_to_dist = {mod_to_dist!r}
gpu_dists = {gpu_dists!r}
try:
    from packaging.requirements import Requirement
    _HAVE_PACKAGING = True
except Exception:
    _HAVE_PACKAGING = False


def _violates(spec):
    if not _HAVE_PACKAGING:
        return False
    try:
        req = Requirement(spec)
        if not str(req.specifier):
            return False
        return not req.specifier.contains(metadata.version(req.name), prereleases=True)
    except Exception:
        return False


missing = []
for _mod, _dist in mod_to_dist.items():
    if importlib.util.find_spec(_mod) is None or _violates(_dist):
        if _dist not in missing:
            missing.append(_dist)
for _dist in gpu_dists:
    try:
        _name = Requirement(_dist).name if _HAVE_PACKAGING else _dist
    except Exception:
        _name = _dist
    try:
        metadata.version(_name)
        _present = True
    except metadata.PackageNotFoundError:
        _present = False
    if not _present or _violates(_dist):
        if _dist not in missing:
            missing.append(_dist)
print("\\n".join(missing))
'''
    # Wave 1p8pe: prefer the console-free tool-venv pythonw.exe on Windows for this captured import probe
    # so it does not flash a window; pythonw shares the same venv site-packages, so the probe result is
    # identical. Falls back to the passed-in venv Python (POSIX returns None).
    probe_interp = subprocess_util.windowless_pythonw() or str(venv_python)
    result = subprocess_util.isolated_run([probe_interp, "-c", probe_source], capture_output=True, text=True)
    if result.returncode != 0:
        return list(required_imports.keys())
    missing: list[str] = []
    for dist in (line.strip() for line in result.stdout.strip().splitlines()):
        if dist and dist not in missing:
            missing.append(dist)
    return missing


def _exclude_newer_cutoff(days: int = 21) -> str:
    """Return an ISO-8601 UTC timestamp for ``days`` ago — used as the uv --exclude-newer cutoff."""
    import datetime
    cutoff = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=days)
    return cutoff.strftime("%Y-%m-%dT%H:%M:%SZ")


def _path_inside(path: str, folder: str) -> bool:
    """True when ``path`` is ``folder`` or lies under it, after resolving symlinks and case."""
    try:
        path_real = os.path.normcase(os.path.realpath(path))
        folder_real = os.path.normcase(os.path.realpath(folder))
        return os.path.commonpath([path_real, folder_real]) == folder_real
    except ValueError:  # different drives on Windows, or an empty path
        return False


def _trusted_path_uv(root: Path | None, *, skipped: list[str] | None = None) -> Path | None:
    """Find ``uv`` on PATH without trusting anywhere the repository controls (wave 1zv87, 1zv84).

    ``shutil.which`` is not used: on Windows it adds the current folder even with ``path=``, and an
    empty or ``.`` entry resolves there on POSIX, so a ``uv`` planted in the repository could run.
    Empty, ``.`` and other relative entries are skipped. With a known target, entries
    and resolved candidates inside that root are refused; an ancestor or unrelated
    working directory adds no exclusion. Without a target, CWD remains conservative.
    Windows accepts only ``uv.exe``, never a ``.cmd``/``.bat`` shim.
    """
    refused = [os.path.abspath(str(root))] if root is not None else [os.getcwd()]
    boundary = "target repository" if root is not None else "working directory (target unknown)"
    def record(entry: str, reason: str) -> None:
        if skipped is not None and len(skipped) < 5:
            label = ascii(entry)
            if len(label) > 128:
                label = label[:48] + "..." + label[-77:]
            skipped.append(label + ": " + reason)
    name = "uv.exe" if os.name == "nt" else "uv"
    for entry in os.environ.get("PATH", "").split(os.pathsep):
        entry = entry.strip().strip('"')
        if not entry or entry == "." or not os.path.isabs(entry):
            record(entry, "empty PATH entry" if not entry else "relative PATH entry")
            continue
        if any(_path_inside(entry, folder) for folder in refused):
            record(entry, "entry resolves inside " + boundary)
            continue
        candidate = os.path.join(entry, name)
        if any(_path_inside(candidate, folder) for folder in refused):
            record(entry, "candidate resolves inside " + boundary)
            continue
        if os.path.isfile(candidate) and (os.name == "nt" or os.access(candidate, os.X_OK)):
            return Path(candidate)
        if os.path.lexists(candidate):
            record(entry, "no regular executable " + name)
    return None


def _uv_skipped_notice(skipped: list[str] | None) -> str:
    return "Skipped PATH entries: " + "; ".join(skipped[:5]) + ". " if skipped else ""


def _uv_bin(venv_python: Path, root: Path | None = None) -> Path | None:
    """Return the path to a uv binary usable from the tool venv, or None if unavailable."""
    # Prefer uv installed inside the venv so it uses the same Python.
    venv_dir = venv_python.parent.parent
    candidates = [
        venv_dir / ("Scripts" if os.name == "nt" else "bin") / ("uv.exe" if os.name == "nt" else "uv"),
    ]
    # Fall back to a trusted uv on PATH (never one inside the repository).
    path_uv = _trusted_path_uv(root)
    if path_uv is not None:
        candidates.append(path_uv)
    for candidate in candidates:
        # On Windows, os.X_OK doesn't test execute permission (the concept
        # doesn't exist); is_file() is sufficient since we look for uv.exe.
        if candidate.is_file() and (os.name == "nt" or os.access(candidate, os.X_OK)):
            return candidate
    return None


def _run_install_step(cmd, **kwargs):
    """Run a timed install step so its timeout ends the child's whole process tree
    (venv/ensurepip, pip and uv start children of their own; wave 1z8tr).

    The helper is looked up at call time: a 1.27.0 upgrade runner imports this
    module lazily while its own older ``subprocess_util`` (without
    ``run_with_tree_kill``) is already loaded, so fall back to ``isolated_run``.
    """
    run = getattr(subprocess_util, "run_with_tree_kill", None) or subprocess_util.isolated_run
    return run(cmd, **kwargs)


# The exact uv a bootstrap installs when neither the tool venv nor PATH has one (wave 1zicq). An
# existing uv of any version is used as-is. Review and bump at release (package-wavefoundry checklist)
# to a release public for at least the package-age window.
UV_BOOTSTRAP_REQUIREMENT = "uv==0.13.10"

# Every wheel PyPI publishes for UV_BOOTSTRAP_REQUIREMENT, as (filename, sha256) from
# https://pypi.org/pypi/uv/<version>/json (wave 1zimd). pip installs only a wheel matching one of
# these hashes; the filenames are for review. A version bump replaces the whole table in the same
# commit (package-wavefoundry checklist step 3); the suite fails on a filename for another version.
UV_BOOTSTRAP_WHEEL_SHA256 = (
    ("uv-0.13.10-py3-none-linux_armv6l.whl",
     "c85a2ecb62d09d61904f5405b525fcc51f971d081f8508a881fa2f9bae7543a7"),
    ("uv-0.13.10-py3-none-macosx_10_12_x86_64.whl",
     "19a76fd50a6a2bba38ee088d8336566856569be08196865f98132a08806581fc"),
    ("uv-0.13.10-py3-none-macosx_11_0_arm64.whl",
     "2a9ff188b442419c7aadebc445fcc1f287b25f99af50fa6d563b90cc0047b7cf"),
    ("uv-0.13.10-py3-none-manylinux_2_17_aarch64.manylinux2014_aarch64.musllinux_1_1_aarch64.whl",
     "e89dd26ea831dde70639ba0a798fa04a4c7c0226fd2b241da86218bfa370e495"),
    ("uv-0.13.10-py3-none-manylinux_2_17_armv7l.manylinux2014_armv7l.musllinux_1_1_armv7l.whl",
     "5bcf77c50760146ff7b41022ab7aeb1954d42dd47b89fad36b43a1a8a43da994"),
    ("uv-0.13.10-py3-none-manylinux_2_17_armv7l.manylinux2014_armv7l.whl",
     "bf7174b00c88879d4a1019b51256bbdb2dd61c55c7dc896031e16d090e380ce6"),
    ("uv-0.13.10-py3-none-manylinux_2_17_i686.manylinux2014_i686.whl",
     "7fa025c4b0f33b9a5357252e1be058d94157e13bfb8ae45d7e27cfce3759c65d"),
    ("uv-0.13.10-py3-none-manylinux_2_17_ppc64le.manylinux2014_ppc64le.whl",
     "50bee2a59ea9422b493aabc0cde9288f58fbcf6e8d688c30c4ecd8309459cac1"),
    ("uv-0.13.10-py3-none-manylinux_2_17_s390x.manylinux2014_s390x.whl",
     "e52a1af7f97b717572f9e2bd69e54eb253b2c88a705500e35811c21106c439d4"),
    ("uv-0.13.10-py3-none-manylinux_2_17_x86_64.manylinux2014_x86_64.whl",
     "7cc9c41b43d583e34c781fd3446405b06e9c5fa2db468ce2a534d353db6429e5"),
    ("uv-0.13.10-py3-none-manylinux_2_28_aarch64.whl",
     "ee3bca6523ed93c3ae0d1a90c2733be307f5f7cc5287c746214e93a3bae0da13"),
    ("uv-0.13.10-py3-none-manylinux_2_31_riscv64.musllinux_1_1_riscv64.whl",
     "a52ee170c00d4de1d42026c4dbb00c5d7f327edcf2b2bddeecd0cfb169868ac7"),
    ("uv-0.13.10-py3-none-manylinux_2_31_riscv64.whl",
     "a9636b4430a9b8a37ecc4d85111d1fd2560ef616edf5301b84f474073bf89e2f"),
    ("uv-0.13.10-py3-none-musllinux_1_1_i686.whl",
     "771a749b34477501092c9fe6d5e52f45cef944d875b0f2e2c989047a2ee647ab"),
    ("uv-0.13.10-py3-none-musllinux_1_1_x86_64.whl",
     "ee403b6bbcfda1bc7db269be5c40c1624df27b3b838d3f8a416648e00e2de5d4"),
    ("uv-0.13.10-py3-none-win32.whl",
     "3bf1c1b13cac2533a342ca16b1c5f41347cd399404c9477a04ff79c5f7cb4dea"),
    ("uv-0.13.10-py3-none-win_amd64.whl",
     "d87b9cf8165f2b3cc596e856b5bf794da9cfad6d1b110ca9d87eed42a15b3684"),
    ("uv-0.13.10-py3-none-win_arm64.whl",
     "8b0a15613aae9a3e1c134bb5ee706583af0addced7eb1add992f8b1b3e3a92a0"),
)


# Every uv before 0.13.4 trusts a compromised root CA in its vendored TLS bundle
# (GHSA-hq85-5cpj-mr62). ``wf setup`` advises upgrading such a uv and never replaces one
# unless asked with ``--upgrade-uv`` (wave 22upa, change 22ube).
UV_TLS_ADVISORY_ID = "GHSA-hq85-5cpj-mr62"
UV_TLS_ADVISORY_FIXED_IN = (0, 13, 4)
UV_VERSION_PROBE_TIMEOUT_SECONDS = 10.0
_UV_VERSION_RE = re.compile(r"^uv (\d+)\.(\d+)\.(\d+)(?:\s|$)")
# Test seam: a command prefix replacing the resolved uv for the version probe only
# (for example ``[sys.executable, "fake_uv.py"]``), so a fake uv runs on every platform.
_UV_PROBE_COMMAND: list[str] | None = None


def _pinned_uv_version() -> tuple[int, int, int]:
    return tuple(int(part) for part in UV_BOOTSTRAP_REQUIREMENT.split("==", 1)[1].split("."))  # type: ignore[return-value]


def _venv_uv_path(venv_python: Path) -> Path:
    venv_dir = Path(os.path.abspath(venv_python)).parent.parent
    return venv_dir / ("Scripts" if os.name == "nt" else "bin") / ("uv.exe" if os.name == "nt" else "uv")


def _uv_command_version(command: list[str]) -> tuple[int, int, int] | None:
    """The version exactly ``command --version`` reports, or None when it cannot be read.

    Bounded by ``UV_VERSION_PROBE_TIMEOUT_SECONDS``; the child's stdout is captured, so
    nothing reaches this process's stdout. Never raises.
    """
    try:
        result = _run_install_step(
            [*command, "--version"], capture_output=True, text=True,
            timeout=UV_VERSION_PROBE_TIMEOUT_SECONDS, check=False)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    if result.returncode != 0:
        return None
    match = _UV_VERSION_RE.match((result.stdout or "").strip())
    return tuple(int(part) for part in match.groups()) if match else None  # type: ignore[return-value]


def _uv_version(uv_path: Path) -> tuple[int, int, int] | None:
    """The version ``uv --version`` reports, or None when it cannot be read. Never raises."""
    return _uv_command_version(
        list(_UV_PROBE_COMMAND) if _UV_PROBE_COMMAND is not None else [str(uv_path)])


def _version_text(version: tuple[int, int, int]) -> str:
    return ".".join(str(part) for part in version)


def uv_tls_advisory(uv_path: Path, version: tuple[int, int, int], *, in_tool_venv: bool,
                    root: Path | None = None) -> str:
    """The advisory text for an affected uv; the remedy depends on where that uv lives."""
    upgrade = _setup_command(root, "--upgrade-uv")
    fixed = _version_text(UV_TLS_ADVISORY_FIXED_IN)
    lines = [
        f"ADVISORY: uv {_version_text(version)} at {uv_path} is affected by {UV_TLS_ADVISORY_ID}: "
        f"uv before {fixed} trusts a compromised TLS root certificate for package downloads.",
    ]
    if in_tool_venv:
        lines.append(f"To upgrade it to the pinned, hash-verified uv, run: {upgrade}")
    else:
        lines.append(
            "This uv is on PATH. Update it with the installer that provided it "
            "(for example `uv self update`, your package manager, or `pipx upgrade uv`), "
            f"or run {upgrade} so setup uses a pinned uv in its tool environment ahead of PATH.")
    lines.append("Setup does not change uv unless asked; an agent can run the upgrade with your approval.")
    return "\n".join(lines)


# The status ``install_requirement_specs`` returns when it refuses the selected uv.
STARTUP_UV_REFUSED = "uv_refused"


def _startup_uv_refusal(uv_command: list[str], version: tuple[int, int, int] | None, *,
                        venv_python: Path, root: Path | None = None) -> tuple[str, dict]:
    """The refusal for a selected uv that is affected or unverifiable (change 230k7).

    Returns the operator message and its structured form. The remedy is the operator-owned
    ``--upgrade-uv`` path for the selected root; it differs by who owns that uv.
    """
    fixed = _version_text(UV_TLS_ADVISORY_FIXED_IN)
    upgrade = _setup_command(root, "--upgrade-uv")
    shown = " ".join(uv_command)
    in_tool_venv = len(uv_command) == 1 and (
        os.path.abspath(uv_command[0]) == os.path.abspath(_venv_uv_path(venv_python)))
    if version is None:
        lead = (
            f"the version of the uv selected for the install ({shown}) could not be read, so it "
            f"cannot be shown to include the fix for {UV_TLS_ADVISORY_ID} (uv {fixed} or later)")
    else:
        lead = (
            f"the uv selected for the install ({shown}) is {_version_text(version)}, which is "
            f"affected by {UV_TLS_ADVISORY_ID}: uv before {fixed} trusts a compromised TLS root "
            "certificate for package downloads")
    if in_tool_venv:
        remedy = (
            "It is the tool environment's uv. To replace it with the pinned, hash-verified uv, "
            f"run: {upgrade}")
    else:
        remedy = (
            "It is a uv on PATH, which Wavefoundry does not own. Update it with the installer "
            "that provided it, or put a pinned uv in the tool environment ahead of PATH by "
            f"running: {upgrade}")
    message = (
        f"MCP startup did not install dependencies: {lead}. "
        f"Nothing was installed and uv was not changed. {remedy}")
    return message, {
        "reason": "unverifiable" if version is None else "below_floor",
        "uv": shown,
        "version": None if version is None else _version_text(version),
        "required": fixed,
        "ownership": "tool_environment" if in_tool_venv else "path",
        "remedy": upgrade,
    }


def uv_tls_step(root: Path | None = None, *, upgrade: bool = False) -> tuple[int, str | None]:
    """The once-per-``wf setup`` uv check, run before any dependency install.

    Returns ``(exit_code, advisory)``. Without ``upgrade`` it only probes, takes no lock and
    never fails setup. With ``upgrade`` it replaces an affected or older tool-venv uv with the
    pinned, hash-verified one under the install lock; a failed install returns exit code 2.
    """
    if upgrade:
        with _held_install_lock(root) as lock:
            venv_python = _bootstrap_venv(root, lock=lock)
            venv_uv = _venv_uv_path(venv_python)
            pinned = _pinned_uv_version()
            current = _uv_version(venv_uv) if venv_uv.is_file() else None
            if current is not None and current >= pinned:
                print(f"uv {_version_text(current)} in the tool environment already satisfies "
                      f"{UV_BOOTSTRAP_REQUIREMENT}; nothing to upgrade.", flush=True)
            else:
                print(f"Upgrading uv to the pinned {UV_BOOTSTRAP_REQUIREMENT} ({UV_TLS_ADVISORY_ID}) ...",
                      flush=True)
                if _install_pinned_uv(venv_python, root, lock=lock) is None:
                    return 2, None
                installed = _uv_version(venv_uv)
                print(f"uv in the tool environment is now "
                      f"{_version_text(installed) if installed else 'installed (version unreadable)'}.",
                      flush=True)
    venv_python = Path(os.path.abspath(_tool_venv_python()))
    uv_path = _uv_bin(venv_python, root)
    if uv_path is None:
        return 0, None
    version = _uv_version(uv_path)
    if version is None or version >= UV_TLS_ADVISORY_FIXED_IN:
        return 0, None
    in_tool_venv = os.path.abspath(uv_path) == os.path.abspath(_venv_uv_path(venv_python))
    return 0, uv_tls_advisory(uv_path, version, in_tool_venv=in_tool_venv, root=root)


def _uv_bootstrap_failed(detail: str = "", *, pip_ran: bool = True) -> None:
    # pip_ran=False (the requirements file could not be written): there is no pip output to point at.
    pointer = "; see pip's output above" if pip_ran else ""
    print(
        f"Could not install the pinned uv ({UV_BOOTSTRAP_REQUIREMENT}) with its recorded hashes"
        f"{': ' + detail if detail else ''}{pointer}. No unverified uv was installed.",
        file=sys.stderr,
    )


def _bootstrap_uv(venv_python: Path, root: Path | None = None, *, lock=None) -> Path | None:
    """Install the pinned uv wheel into the tool venv via pip and return its path, or None on failure.

    Wheel only, so a platform without a published wheel fails fast instead of building uv's sdist.
    pip checks the download against ``UV_BOOTSTRAP_WHEEL_SHA256`` (``--require-hashes``) and refuses
    any other bytes, so a failure here never leaves an unverified uv behind (wave 1zimd).
    """
    print("uv not found — installing uv for package age enforcement ...", flush=True)
    return _install_pinned_uv(venv_python, root, lock=lock)


def _install_pinned_uv(venv_python: Path, root: Path | None = None, *, lock=None) -> Path | None:
    """Install ``UV_BOOTSTRAP_REQUIREMENT`` into the tool venv with its recorded hashes.

    Shared by the no-uv bootstrap and ``wf setup --upgrade-uv`` (wave 22upa, change 22ube).
    pip replaces an older pip-installed uv because the exact pin is unsatisfied, and it
    verifies the download before replacing anything. Returns the uv path, or None on failure.
    """
    venv_python = Path(os.path.abspath(venv_python))
    uv_timeout = _setup_deadlines(root)["uv_bootstrap_timeout_seconds"]
    # pip accepts --hash only inside a requirements file, and ignores --hash options on lines of
    # their own, so the requirement and every hash share one logical line.
    line = " ".join([UV_BOOTSTRAP_REQUIREMENT, *(f"--hash=sha256:{digest}" for _, digest in UV_BOOTSTRAP_WHEEL_SHA256)])
    requirements = None
    try:
        try:
            fd, requirements = tempfile.mkstemp(
                prefix="uv-bootstrap-", suffix=".txt", dir=str(venv_bootstrap.tool_venv_base()))
            requirements = os.path.abspath(requirements)
            try:
                os.write(fd, (line + "\n").encode("utf-8"))
            finally:
                # Closed before pip runs so Windows can open it.
                os.close(fd)
        except OSError as exc:
            _uv_bootstrap_failed(f"the requirements file could not be written ({exc})", pip_ran=False)
            if _access_error(exc):
                print(_access_guidance("Write uv requirements", exc, root), file=sys.stderr)
            return None
        try:
            result = _run_install_step(
                [str(venv_python), "-m", "pip", "install", "--require-hashes", "--only-binary", ":all:",
                 "--no-deps", "-r", requirements],
                check=False,
                env=_installer_env(_pip_tls_env()),
                timeout=uv_timeout,
                cwd=str(venv_bootstrap.tool_venv_base()),
                **_lock_passing_kwargs(lock),
            )
        except subprocess.TimeoutExpired:
            # Wave 1p9it: a stalled `pip install uv` (hung PyPI fetch behind a corp MITM / flaky proxy) must
            # not hang setup, so fail loud for THIS stage. Wave 1zls6: dependencies install only through uv,
            # so the caller then refuses to install rather than falling back to plain pip.
            print(
                f"Installing uv timed out after {uv_timeout:g}s (`pip install uv`). This is almost always a "
                "stalled PyPI fetch — check network/proxy/TLS reachability to https://pypi.org (corp MITM / "
                "flaky proxy). Setup cannot continue without uv; raise "
                "`setup.uv_bootstrap_timeout_seconds` in docs/workflow-config.json if the network is "
                "legitimately slow.",
                file=sys.stderr,
            )
            return None
        if result.returncode != 0:
            _uv_bootstrap_failed()
            return None
        return _uv_bin(venv_python, root)
    finally:
        if requirements is not None:
            with contextlib.suppress(OSError):
                os.unlink(requirements)


DEPENDENCY_INSTALL_LOCK_SUFFIX = ".install.lock"
# A foreground MCP startup waits at most this long for another installer (wave 1zfd9).
STARTUP_INSTALL_LOCK_WAIT_SECONDS = 30.0
# Test seam: a command prefix replacing the resolved uv binary (for example
# ``[sys.executable, "fake_uv.py"]``), so the startup installer is testable on
# every platform without a real uv.
_STARTUP_UV_COMMAND: "list[str] | None" = None


def dependency_install_lock_path() -> Path:
    """The OS lock every dependency install into the shared tool venv takes (wave 1zfd9).

    Beside the tool-venv base, not inside it: setup may remove and recreate the venv.
    The whole base is resolved, so a per-user ``~/.wavefoundry`` that is a symlink or
    junction (relocated to another disk) is not refused by the repository
    ``.wavefoundry`` link check in ``runtime_lock``, and every spelling of a linked
    venv directory shares one lock beside its real location. Resolution can raise
    ``OSError`` (on Windows, for a winerror outside ``realpath``'s allowlist);
    callers treat that as an unavailable lock.
    """
    real = Path(os.path.realpath(venv_bootstrap.tool_venv_base()))
    return real.with_name(real.name + DEPENDENCY_INSTALL_LOCK_SUFFIX)


def _dependency_install_lock(*, blocking: bool):
    import runtime_lock

    return runtime_lock.RuntimeFileLock(dependency_install_lock_path(), blocking=blocking)


def _lock_passing_kwargs(lock) -> dict:
    """On POSIX the installer child inherits the lock carrier, so a parent killed
    mid-install cannot let a second installer start while the child still runs."""
    handle = getattr(lock, "handle", None)
    if lock is None or handle is None or os.name == "nt":
        return {}
    return {"pass_fds": (handle.fileno(),)}


def _access_error(exc: BaseException) -> OSError | None:
    """A contended lock can also report EACCES, especially on Windows."""
    import runtime_lock

    seen = set()
    while exc is not None and id(exc) not in seen:
        seen.add(id(exc))
        if isinstance(exc, runtime_lock.RuntimeLockBusy):
            return None
        if isinstance(exc, PermissionError) or (
            isinstance(exc, OSError) and exc.errno in (errno.EACCES, errno.EPERM, errno.EROFS)
        ):
            return exc
        exc = exc.__cause__ or exc.__context__
    return None


def _access_guidance(operation, exc, root, path=None):
    denied = _access_error(exc)
    location = getattr(denied, "filename", None) or path
    where = f" at {location}" if location else ""
    return (
        f"{operation} failed{where}. {denied}\n"
        "An agent sandbox or filesystem policy may restrict access. "
        "Check permissions and ask for approval to retry with the required access. "
        "Alternatively, run the same command in a terminal outside the sandbox. "
        "If setup reports pending recovery, follow its instructions first.\n"
        f"{retry_command(root)}"
    )


@contextlib.contextmanager
def _held_install_lock(root=None):
    """Hold the shared install lock for an operator-run install (``wf setup``, upgrade).

    Blocks while another installer runs. A lock that cannot be opened (for
    example a linked directory) fails closed with ``SystemExit(2)``.
    """
    import runtime_lock

    lock = None
    try:
        # Building the lock resolves its path, which can itself raise OSError.
        lock = _dependency_install_lock(blocking=True)
        probe = _dependency_install_lock(blocking=False)
        try:
            probe.acquire()
            probe.release()
        except runtime_lock.RuntimeLockBusy:
            print(
                "Waiting for another dependency install into the shared tool environment "
                f"({getattr(lock, 'path', '')}) to finish ...",
                file=sys.stderr,
                flush=True,
            )
        except runtime_lock.RuntimeLockError:
            pass  # the blocking acquire below reports it
        lock.acquire()
    except OSError as exc:
        # Fail closed (RuntimeLockError is an OSError): an install without
        # ownership could race another installer or a venv recreation in the
        # shared tool environment.
        where = getattr(lock, "path", None)
        if _access_error(exc):
            print("Dependency install lock unavailable. Setup stopped and nothing was installed.", file=sys.stderr)
            print(_access_guidance("Open dependency install lock", exc, root, where), file=sys.stderr)
            raise SystemExit(2)
        print(
            (f"Dependency install lock unavailable ({exc}); nothing was installed. Fix the lock path"
            f"{f' ({where})' if where else ''}, then rerun `wf setup`.").replace("wf setup", _setup_command(root)),
            file=sys.stderr,
        )
        raise SystemExit(2)
    try:
        yield lock
    finally:
        try:
            lock.release()
        except runtime_lock.RuntimeLockError:
            pass


def _stderr_fd():
    try:
        return sys.stderr.fileno()
    except (AttributeError, OSError, ValueError):
        return subprocess.DEVNULL


def _operator_uv_config_files() -> list[Path]:
    """The operator's user- and system-level ``uv.toml`` locations, in uv's precedence order."""
    files: list[Path] = []
    if os.name == "nt":
        for var in ("APPDATA", "PROGRAMDATA"):
            base = os.environ.get(var)
            if base:
                files.append(Path(base) / "uv" / "uv.toml")
    else:
        config_home = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
        files.append(Path(config_home) / "uv" / "uv.toml")
        for base in (os.environ.get("XDG_CONFIG_DIRS") or "/etc/xdg").split(os.pathsep):
            if base:
                files.append(Path(base) / "uv" / "uv.toml")
        files.append(Path("/etc/uv/uv.toml"))
    return files


def _uv_config_args() -> list[str]:
    """Configuration arguments that keep repository ``uv.toml`` / ``[tool.uv]`` out (wave 1zfd9).

    uv discovers configuration from its working directory and every parent, so
    the working directory alone is no isolation when the tool venv lives inside a
    checkout. An explicit ``--config-file`` skips discovery, so the operator's own
    user- or system-level file is passed explicitly when one exists, and
    ``--no-config`` otherwise. An operator-set ``UV_CONFIG_FILE``, or a truthy
    ``UV_NO_CONFIG``, already disables discovery and is left to uv; a falsy
    ``UV_NO_CONFIG`` such as ``0`` does not, so isolation stays on. uv
    environment variables such as ``UV_INDEX_URL`` still apply.
    """
    no_config = os.environ.get("UV_NO_CONFIG", "").strip().lower()
    if os.environ.get("UV_CONFIG_FILE") or no_config in {"1", "true", "yes", "on"}:
        return []
    for candidate in _operator_uv_config_files():
        if candidate.is_file():
            return ["--config-file", str(candidate)]
    return ["--no-config"]


_WINDOWS_IN_USE_HINT = (
    "On Windows a package in use cannot be replaced: stop other Wavefoundry hosts, "
    "index builds and the dashboard, then retry or run `wf setup`."
)


def install_requirement_specs(
    specs: list[str],
    *,
    root: Path | None = None,
    lock_wait_seconds: float | None = None,
    recheck=None,
) -> dict:
    """Install exactly ``specs`` into the existing tool venv, through uv only (wave 1zfd9).

    Used by MCP startup. Never creates or recreates the venv, never bootstraps
    uv or falls back to pip, never adds packages it was not given, and never
    writes to stdout: output goes to stderr and each child's stdout is fd 2.
    Repository ``uv.toml`` and ``[tool.uv]`` settings never apply
    (``_uv_config_args``); uv runs from the tool-venv base. Holds the shared install lock until the
    installer tree has exited; ``lock_wait_seconds`` bounds the wait (``None``
    waits). ``recheck`` returns the specs still missing once the lock is held,
    so a waiter does not install what another installer just installed.

    Once the lock is held and ``recheck`` still reports work, the exact uv command about to
    run is probed (change 230k7): a version below ``UV_TLS_ADVISORY_FIXED_IN``, or one that
    cannot be read, refuses the install with status ``uv_refused`` and a ``uv_refusal``
    detail. No other installer is tried and uv is never upgraded here. A call that finds
    nothing left to install never probes.

    Returns ``{"status", "packages", "message"}`` with status ``installed``,
    ``already_installed``, ``no_uv``, ``busy``, ``uv_refused`` or ``failed``. Never raises.
    """
    import runtime_lock

    packages = [str(spec) for spec in specs]
    from setup_commands import setup_recovery
    outcome = {"status": "failed", "packages": packages, "message": "", **setup_recovery(root)}
    # Absolute: uv runs from the tool-venv base, so a relative tool-venv override would misresolve.
    venv_python = Path(os.path.abspath(venv_bootstrap.tool_venv_python()))
    if not venv_python.exists():
        outcome["message"] = ("the tool environment is missing; run `wf setup`").replace("wf setup", _setup_command(root))
        return outcome
    if _STARTUP_UV_COMMAND is not None:
        uv_command = list(_STARTUP_UV_COMMAND)
    else:
        uv_path = _uv_bin(venv_python, root)
        if uv_path is None:
            outcome["status"] = "no_uv"
            skipped = []
            _trusted_path_uv(root, skipped=skipped)
            outcome["message"] = _uv_skipped_notice(skipped) + (
                ("uv is not available, and startup installs only through uv with its package-age "
                "guard; run `wf setup`").replace("wf setup", _setup_command(root))
            )
            return outcome
        uv_command = [str(uv_path)]
    try:
        lock = _dependency_install_lock(blocking=False)
    except OSError as exc:  # resolving the lock path failed
        outcome["message"] = (f"dependency install lock unavailable ({exc}); run `wf setup`").replace("wf setup", _setup_command(root))
        return outcome
    started = time.monotonic()
    while True:
        try:
            lock.acquire()
            break
        except runtime_lock.RuntimeLockBusy:
            if lock_wait_seconds is not None and time.monotonic() - started >= lock_wait_seconds:
                outcome["status"] = "busy"
                outcome["message"] = ("another dependency install is running; retry or run `wf setup`").replace("wf setup", _setup_command(root))
                return outcome
            time.sleep(0.2)
        except OSError as exc:
            outcome["message"] = (f"dependency install lock unavailable ({exc}); run `wf setup`").replace("wf setup", _setup_command(root))
            return outcome
    try:
        remaining = packages
        if recheck is not None:
            try:
                remaining = [str(spec) for spec in recheck()]
            except Exception as exc:  # noqa: BLE001 - a failed recheck installs the original list
                print(f"Dependency recheck failed ({exc}); installing the reported packages.", file=sys.stderr)
        if not remaining:
            outcome["status"] = "already_installed"
            return outcome
        outcome["packages"] = remaining
        # Change 230k7: probe the command that runs the install, here, so a check of some
        # other uv made earlier never authorizes it.
        uv_version = _uv_command_version(uv_command)
        if uv_version is None or uv_version < UV_TLS_ADVISORY_FIXED_IN:
            outcome["status"] = STARTUP_UV_REFUSED
            outcome["message"], outcome["uv_refusal"] = _startup_uv_refusal(
                uv_command, uv_version, venv_python=venv_python, root=root)
            return outcome
        cutoff = _exclude_newer_cutoff(days=21)
        print(
            f"Installing missing dependencies with uv (--exclude-newer {cutoff}): {' '.join(remaining)}",
            file=sys.stderr,
            flush=True,
        )
        cmd = (
            uv_command
            + ["pip", "install", *_uv_config_args(), "--python", str(venv_python), "--exclude-newer", cutoff]
            + remaining
        )
        timeout = _setup_deadlines(root)["dep_install_timeout_seconds"]
        stderr_fd = _stderr_fd()
        try:
            completed = _run_install_step(
                cmd,
                check=False,
                env=_installer_env(_uv_install_env()),
                timeout=timeout,
                cwd=str(venv_bootstrap.tool_venv_base()),
                stdout=stderr_fd,
                stderr=stderr_fd,
                **_lock_passing_kwargs(lock),
            )
        except subprocess.TimeoutExpired:
            outcome["message"] = (
                (f"dependency install timed out after {timeout:g}s; check network, proxy or TLS "
                "access to https://pypi.org, then run `wf setup`").replace("wf setup", _setup_command(root))
            )
            return outcome
        except OSError as exc:
            outcome["message"] = (f"dependency install could not start ({exc}); run `wf setup`").replace("wf setup", _setup_command(root))
            return outcome
        if completed.returncode != 0:
            message = (
                (f"uv install failed (exit {completed.returncode}); the usual cause is network, proxy "
                "or TLS access to the package index (uv's output above has the detail); run `wf setup`").replace("wf setup", _setup_command(root))
            )
            if os.name == "nt":
                message += ". " + _WINDOWS_IN_USE_HINT.replace("wf setup", _setup_command(root))
            outcome["message"] = message
            return outcome
        outcome["status"] = "installed"
        return outcome
    except Exception as exc:  # noqa: BLE001 - never raise into MCP startup
        outcome["message"] = (f"dependency install failed ({type(exc).__name__}: {exc}); run `wf setup`").replace("wf setup", _setup_command(root))
        return outcome
    finally:
        try:
            lock.release()
        except OSError:
            pass


def _uv_required_message(*, root=None, windows: bool | None = None, skipped: list[str] | None = None) -> str:
    """The refusal ``_install_deps`` prints when no uv can be found or installed (wave 1zls6)."""
    if windows is None:
        windows = os.name == "nt"
    rerun = ("`" + _setup_command(root, windows=windows) + "`" if root is not None
             else "setup through the selected repository's local setup launcher")
    shim_names = set()
    if windows:
        for entry in os.environ.get("PATH", "").split(os.pathsep):
            entry = entry.strip().strip('"')
            if not entry or not os.path.isabs(entry):
                continue
            for name in ("uv.cmd", "uv.bat"):
                if os.path.isfile(os.path.join(entry, name)):
                    shim_names.add(name)
    shim_notice = ("Found PATH command shim(s) " + ", ".join(sorted(shim_names))
                   + "; these are refused, not executed. Use uv.exe or the pinned bootstrap below. ") if shim_names else ""
    return _uv_skipped_notice(skipped) + shim_notice + (
        "Dependencies are installed only through uv, which applies the 21-day package-age guard, and uv "
        "could not be found or installed, so nothing was installed. To recover, either rerun "
        f"{rerun} once network, proxy or TLS access to the package index works, which retries the "
        "pinned, hash-verified uv bootstrap (an index mirror must be configured for both installers: "
        "pip's settings for the bootstrap, and UV_INDEX_URL for the dependency install, since uv does "
        "not read pip's settings); or install uv through one of its official methods (the standalone "
        "installer at https://docs.astral.sh/uv/, an OS package manager, or `pipx install uv`) so it is "
        f"on PATH, then rerun {rerun}. Do not install the dependencies with pip by hand: that bypasses "
        "the package-age guard."
    )


def _install_deps(missing: list[str], venv_python: Path, root: Path | None = None, *, lock=None) -> None:
    """Install missing packages into the tool venv.

    Installs only through ``uv`` with ``--exclude-newer`` (21-day package age guard) to
    reduce supply-chain risk from newly published packages. When no uv exists and the
    hash-pinned bootstrap fails, nothing is installed and setup exits with
    ``SystemExit(2)``; there is no plain-pip fallback (wave 1zls6).
    """
    display = " ".join(
        f'"{dep}"' if ("[" in dep or ">=" in dep or "<" in dep) else dep
        for dep in missing
    )
    print(f"Installing missing dependencies: {display}", flush=True)
    # Installs run from the tool-venv base so a repository uv.toml is never discovered (wave 1zicq);
    # absolute so a relative tool-venv override does not misresolve there.
    venv_python = Path(os.path.abspath(venv_python))

    uv = _uv_bin(venv_python, root) or _bootstrap_uv(venv_python, root, lock=lock)

    if uv is None:
        # Wave 1zls6: fail closed. A plain-pip install would drop the package-age guard on exactly the
        # machines where something already failed. The callers hold the install lock, which their
        # context manager releases on the way out.
        skipped = []
        _trusted_path_uv(root, skipped=skipped)
        print(_uv_required_message(root=root, skipped=skipped), file=sys.stderr)
        raise SystemExit(2)

    cutoff = _exclude_newer_cutoff(days=21)
    print(f"Using uv with --exclude-newer {cutoff} (21-day package age guard)", flush=True)
    cmd = [
        str(uv), "pip", "install", *_uv_config_args(),
        "--python", str(venv_python),
        "--exclude-newer", cutoff,
    ] + missing
    # uv treats SSL_CERT_FILE as its EXCLUSIVE trust anchor; scrub it + use native TLS so a
    # corp bundle set for the model download cannot break uv's PyPI verification (wave 1p8tf).
    run_env = _uv_install_env()

    deps_timeout = _setup_deadlines(root)["dep_install_timeout_seconds"]
    try:
        result = _run_install_step(
            cmd,
            check=False,
            env=_installer_env(run_env),
            timeout=deps_timeout,
            cwd=str(venv_bootstrap.tool_venv_base()),
            **_lock_passing_kwargs(lock),
        )
    except subprocess.TimeoutExpired:
        # Wave 1p9it: a stalled dependency download/resolve (hung PyPI fetch behind a corp MITM / flaky
        # proxy) is a Phase-1 hang path. Fail loud with network/proxy/TLS guidance rather than blocking
        # setup forever.
        print(
            (f"Dependency install timed out after {deps_timeout:g}s (uv). A stalled package "
            "download/resolve is almost always a network/proxy/TLS problem — check reachability to "
            "https://pypi.org (corp MITM / flaky proxy / offline). Fix connectivity and rerun "
            "`wf setup`; raise `setup.dep_install_timeout_seconds` in docs/workflow-config.json (at most "
            f"{_LOCK_HELD_DEADLINE_CAPS['dep_install_timeout_seconds']:g}s) if a legitimately slow link "
            "needs longer.").replace("wf setup", _setup_command(root)),
            file=sys.stderr,
        )
        raise SystemExit(2)
    if result.returncode != 0:
        print(
            (f"uv install failed (exit {result.returncode}). "
            "Check uv's output above for package index, TLS or local write errors. "
            "For denied access, ask for approval to retry with the required permissions "
            "or run in a terminal outside the sandbox. To keep the package-age guard, "
            "do not install the dependencies with pip by hand. "
            f"Retry with {retry_command(root)}"),
            file=sys.stderr,
        )
        if SQLITE_VEC_REQUIREMENT in missing:
            from sqlite_runtime import BINARY_SUPPORT_GUIDANCE
            print(BINARY_SUPPORT_GUIDANCE, file=sys.stderr)
        raise SystemExit(2)
    print("Dependencies installed successfully.", flush=True)


def _venv_needs_bootstrap() -> bool:
    """True when ``_bootstrap_venv`` would create or recreate the tool venv. Read-only."""
    venv_python = _tool_venv_python()
    if not venv_python.exists():
        return True
    built_for = venv_bootstrap._venv_python_version(venv_python.parent.parent)
    return built_for is not None and built_for != sys.version_info[:2]


def _satisfied_without_lock(required_imports: dict[str, str]) -> bool:
    """A read-only check that nothing needs to change, so no lock is taken (wave 1zfd9).

    A check that installs and recreates nothing must not fail on lock errors.
    """
    return not _venv_needs_bootstrap() and not _missing_in_venv(_tool_venv_python(), required_imports)


def ensure_deps(root: Path | None = None) -> None:
    # Wave 1zfd9: the shared install lock owns every mutation of the tool venv,
    # including its creation or recreation, so it is taken before bootstrap and
    # the check repeats under it. A check that changes nothing takes no lock.
    required_imports = _planned_required_imports()
    if _satisfied_without_lock(required_imports):
        print(f"Dependencies satisfied ({', '.join(required_imports)})", flush=True)
        return
    with _held_install_lock(root) as lock:
        venv_python = _bootstrap_venv(root, lock=lock)
        missing = _missing_in_venv(venv_python, required_imports)
        if not missing:
            print(f"Dependencies satisfied ({', '.join(required_imports)})", flush=True)
            return
        _install_deps(missing, venv_python, root, lock=lock)
        still_missing = _missing_in_venv(venv_python, required_imports)
    if still_missing:
        print(
            f"Dependencies installed but still not importable: {', '.join(still_missing)}\n"
            "This may mean the installer wrote into a different environment. "
            "Try running setup_index.py with the correct Python interpreter.",
            file=sys.stderr,
        )
        raise SystemExit(2)


def ensure_migration_deps(root: Path) -> None:
    """Provision the pinned reader only for an explicitly detected legacy index."""
    from sqlite_storage_migration import LEGACY_READER_VERSION
    requirements = {f"lancedb=={LEGACY_READER_VERSION}": "lancedb"}
    if _satisfied_without_lock(requirements):
        return
    with _held_install_lock(root) as lock:
        venv_python = _bootstrap_venv(root, lock=lock)
        missing = _missing_in_venv(venv_python, requirements)
        if missing:
            _install_deps(missing, venv_python, root, lock=lock)
        still_missing = _missing_in_venv(venv_python, requirements)
    if still_missing:
        raise SystemExit("Legacy vector reader unavailable; index preserved for upgrade retry.")


def _reexec_with_venv_if_needed() -> None:
    """Activate the tool venv in-process — delegates to the single bootstrap (wave 1p7pl/1p802).

    No-ops when already in the venv or when it does not exist yet (fresh install,
    before ``ensure_deps()`` builds it), so it never blocks venv creation. (Name kept
    for back-compat with callers/tests; the behavior is now activate, not re-exec.)
    """
    venv_bootstrap.activate_tool_venv()


def _indexer_models(include_code: bool, code_only: bool = False) -> list[str]:
    indexer_path = SCRIPTS_DIR / "indexer.py"
    spec = importlib.util.spec_from_file_location("wavefoundry_indexer_for_setup", indexer_path)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    if code_only:
        models = [mod.CODE_MODEL]
    else:
        models = [mod.DOCS_MODEL]
    if include_code:
        models.append(mod.CODE_MODEL)
    deduped: list[str] = []
    for model in models:
        if model not in deduped:
            deduped.append(model)
    return deduped


def _indexer_reranker_model() -> str:
    indexer_path = SCRIPTS_DIR / "indexer.py"
    spec = importlib.util.spec_from_file_location("wavefoundry_indexer_for_setup", indexer_path)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod.RERANKER_MODEL


def _load_indexer_module():
    indexer_path = SCRIPTS_DIR / "indexer.py"
    spec = importlib.util.spec_from_file_location("wavefoundry_indexer_for_setup", indexer_path)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


def _optimize_after_build(root: Path) -> None:
    """Run bounded maintenance once after synchronous publication.

    Semantic and graph state share one database (wave 1xny6), so this reports
    exactly one store line — one pass, one storage/reclamation entry. The
    indexer owns the build lock. Busy/error results remain visible and do not
    turn routine setup into a full database rewrite.
    """
    try:
        mod = _load_indexer_module()
        index_dir = root / ".wavefoundry" / "index"
        results = mod.optimize_index_tables(index_dir)
    except Exception as exc:  # noqa: BLE001 - reclaim is best-effort
        print(f"index optimize skipped: {exc}", flush=True)
        return
    if isinstance((results or {}).get("error"), str):
        print(f"index optimize skipped: {results['error']}", flush=True)
        return
    for name, res in (results or {}).get("stores", {}).items():
        if not isinstance(res, dict) or not res.get("present"):
            continue
        if res.get("error"):
            print(f"index optimize: store '{name}' skipped — {res['error']}", flush=True)
            continue
        reclaimed = int(res.get("reclaimed_bytes") or 0)
        verdict = res.get("integrity") or "not requested"
        print(f"index optimize: store '{name}' — integrity {verdict}, "
              f"reclaimed {reclaimed:,} bytes", flush=True)
    if (results or {}).get("finalize", {}).get("error"):
        print(f"index optimize: {results['finalize']['error']}", flush=True)


@contextlib.contextmanager
def _offline_env():
    prior = os.environ.get("HF_HUB_OFFLINE")
    os.environ["HF_HUB_OFFLINE"] = "1"
    try:
        yield
    finally:
        if prior is None:
            os.environ.pop("HF_HUB_OFFLINE", None)
        else:
            os.environ["HF_HUB_OFFLINE"] = prior


# Change 1p9p9 (wave 1p9pe): the Hugging Face Hub socket-timeout knobs the model warm patches, mapped
# constant name -> workflow-config key (`setup.<key>`). huggingface_hub reads the SAME-NAMED env vars
# once at import into these module constants and the download code reads the CONSTANTS at call time —
# it never re-reads os.environ after import — so mutating the env around the warm would be a silent
# no-op (the same import-time-caching hazard class as the cached global httpx.Client that
# `_apply_ca_bundle` works around via `close_session()`). The scoped patch below therefore targets the
# module constants directly; an operator-set env var is honored as the SOURCE of the value to apply.
_HF_HUB_TIMEOUT_CONSTANTS: dict[str, str] = {
    "HF_HUB_DOWNLOAD_TIMEOUT": "hf_hub_download_timeout_seconds",
    "HF_HUB_ETAG_TIMEOUT": "hf_hub_etag_timeout_seconds",
}


def _hf_hub_timeout_value(constant_name: str, config_key: str, settings=None) -> float:
    """The value to apply for one HF Hub timeout constant. Precedence: an operator-set, valid
    (positive numeric) env var of the same name wins as the source of the value — never override an
    explicit operator choice with a lower default; otherwise the per-run workflow-config value
    (``setup.<config_key>``, resolved once by ``main`` into ``_ACTIVE_HF_HUB_SOCKET_TIMEOUTS``);
    otherwise the shipped default. A malformed/non-positive env value falls through fail-safe,
    mirroring ``_setup_deadlines``."""
    raw = os.environ.get(constant_name)
    if raw is not None:
        try:
            operator_value = float(raw)
        except ValueError:
            operator_value = None
        if operator_value is not None and operator_value > 0:
            return operator_value
    active = settings if settings is not None else _ACTIVE_HF_HUB_SOCKET_TIMEOUTS
    if active is not None and config_key in active:
        return active[config_key]
    return _SETUP_DEADLINE_KEYS[config_key]


@contextlib.contextmanager
def _hf_hub_timeout_scope(settings=None):
    """Scoped HF Hub socket timeouts for the model warm (change 1p9p9). Mirrors ``_offline_env``'s
    save/set/restore shape but patches ``huggingface_hub.constants.*`` module attributes rather than
    ``os.environ`` (see ``_HF_HUB_TIMEOUT_CONSTANTS`` for why an env mutation here is a no-op).
    Bounded socket timeouts make the common stalled-socket fetch (connected but hung mid-transfer, or
    a dead etag/HEAD request) raise ON the worker thread, inside the wall-clock deadline, so the warm
    fails in-thread with the cache quiescent instead of via the abandoning wall-clock abort. This
    COMPLEMENTS — never replaces — the DF-1 wall-clock deadline (``_run_in_process_with_deadline``):
    a drip-feed connection (each chunk arriving just under the read timeout) or a non-Hub stall still
    needs the deadline backstop. Best-effort: a missing huggingface_hub or a renamed constant makes
    this a (partial) no-op and never breaks the warm. Exception-safe: every patched constant is
    restored on every exit."""
    try:
        from huggingface_hub import constants as hf_constants
    except Exception:  # noqa: BLE001 — hub absent/unimportable: nothing to patch
        yield
        return
    saved: dict[str, object] = {}
    try:
        try:
            for constant_name, config_key in _HF_HUB_TIMEOUT_CONSTANTS.items():
                if not hasattr(hf_constants, constant_name):
                    continue  # renamed/removed in a future hub release: skip it, never break the warm
                saved[constant_name] = getattr(hf_constants, constant_name)
                setattr(hf_constants, constant_name, _hf_hub_timeout_value(constant_name, config_key, settings))
        except Exception:  # noqa: BLE001 — application is best-effort by contract
            pass
        if hasattr(hf_constants, "HF_HUB_DISABLE_XET"):
            saved["HF_HUB_DISABLE_XET"] = hf_constants.HF_HUB_DISABLE_XET
            hf_constants.HF_HUB_DISABLE_XET = os.environ.get("HF_HUB_DISABLE_XET", "1").strip().upper() in {"1", "ON", "YES", "TRUE"}
        else:
            print("[wavefoundry] WARNING: huggingface_hub has no HF_HUB_DISABLE_XET constant; the download deadline remains enforced.", file=sys.stderr, flush=True)
        yield
    finally:
        for constant_name, prior_value in saved.items():
            setattr(hf_constants, constant_name, prior_value)


def _embedding_providers_for_setup() -> list[str]:
    selected = os.environ.get(provider_policy.SETUP_SELECTED_ENV)
    if selected and selected != provider_policy.CPU_PROVIDER:
        return [selected, provider_policy.CPU_PROVIDER]
    return [provider_policy.CPU_PROVIDER]


# Operator-stack CA env vars the fallback may pre-configure (the ones the TLS stack actually reads).
_STACK_CA_ENV_VARS = ("SSL_CERT_FILE", "REQUESTS_CA_BUNDLE")


def _os_trust_store_candidates() -> list[str]:
    """Setup's compatibility entry point for ordered trust bundle discovery."""
    return trust_bundle_candidates()


def _os_trust_store_bundle() -> "str | None":
    """First trusted CA bundle from the ordered candidate list (wave 1p7s6), or ``None``.

    Back-compat thin accessor over ``_os_trust_store_candidates`` (host-agent vars → operator vars →
    platform locations → certifi default). Verification stays ON — never disables verification."""
    candidates = _os_trust_store_candidates()
    return candidates[0] if candidates else None


_CA_MERGE_CACHE_DIR = Path.home() / ".wavefoundry" / "cache" / "ca"
_CERT_BLOCK_RE = re.compile(
    r"-----BEGIN CERTIFICATE-----.*?-----END CERTIFICATE-----",
    re.DOTALL,
)
# uv (and the rustls/reqwest stack under it) treats SSL_CERT_FILE as its EXCLUSIVE trust anchor — it
# loads ONLY that file and rejects the rest of the chain. A single corporate-root PEM (set so the
# certifi-based fastembed/HuggingFace model download trusts a TLS-intercepting proxy) therefore
# breaks `uv pip install` against PyPI. These are the vars that poison uv; scrub them from uv's
# child env and let uv use the OS/native store instead (wave 1p8tf).
_UV_TLS_SCRUB_VARS = ("SSL_CERT_FILE", "REQUESTS_CA_BUNDLE", "SSL_CERT_DIR")


def _merged_trust_bundle() -> "str | None":
    """A single merged-superset CA bundle: the union of every readable trust store the host already
    trusts (host-agent vars → operator vars → platform stores → certifi), deduped by certificate
    block (wave 1p8tf). Additive to the per-store ladder in ``_warm_model`` — that ladder is unchanged.

    Why a union: a consumer that reads ONE bundle file (pip points requests at a single
    ``SSL_CERT_FILE``; uv treats it as its exclusive anchor) can then validate BOTH a corporate-MITM
    host AND a public host like PyPI from the same file. Built only when the environment signals a
    corporate/proxy trust setup (a host-agent CA var or an operator ``SSL_CERT_FILE`` /
    ``REQUESTS_CA_BUNDLE`` is set) AND at least two stores contribute — a plain environment returns
    ``None`` so the default certifi/OS path is unchanged. Tolerates unreadable/malformed candidates
    (skipped). Verification stays ON — this only widens trust to the union the host already trusts."""
    has_corp_material = any(
        os.environ.get(v) for v in (*_HOST_AGENT_CA_ENV_VARS, *_GENERIC_CA_ENV_VARS)
    )
    if not has_corp_material:
        return None
    blocks: list[str] = []
    seen: set[str] = set()
    sources = 0
    for path in _os_trust_store_candidates():
        try:
            text = Path(path).read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        added = False
        for block in _CERT_BLOCK_RE.findall(text):
            key = "".join(block.split())
            if key and key not in seen:
                seen.add(key)
                blocks.append(block.strip())
                added = True
        if added:
            sources += 1
    if not blocks or sources < 2:
        return None
    payload = "\n".join(blocks) + "\n"
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]
    out = _CA_MERGE_CACHE_DIR / f"merged-ca-{digest}.pem"
    try:
        _CA_MERGE_CACHE_DIR.mkdir(parents=True, exist_ok=True)
        if not out.exists():
            out.write_text(payload, encoding="utf-8", newline="\n")
    except OSError:
        return None
    return str(out)


def _uv_install_env() -> "dict[str, str] | None":
    """Child env for a ``uv`` invocation, or ``None`` to inherit unchanged (wave 1p8tf).

    Returns ``None`` (inherit) when no CA-file env var is set — the conflict only arises when
    ``SSL_CERT_FILE`` (or a peer) is present, so a plain environment is untouched. Otherwise copies
    ``os.environ`` (never mutates it), scrubs the vars uv treats as an exclusive anchor, and sets
    ``UV_NATIVE_TLS=1`` so uv verifies against the OS/platform trust store. Verification stays ON."""
    if not any(os.environ.get(v) for v in _UV_TLS_SCRUB_VARS):
        return None
    env = dict(os.environ)
    for var in _UV_TLS_SCRUB_VARS:
        env.pop(var, None)
    env["UV_NATIVE_TLS"] = "1"
    return env


def _pip_tls_env() -> "dict[str, str] | None":
    """Child env for a ``pip`` invocation, or ``None`` to inherit unchanged (wave 1p8tf).

    Unlike uv, pip cannot portably use the OS trust store, so point it at the merged-superset bundle
    (corp + certifi roots) when one exists so pip reaches PyPI whether PyPI is public or
    MITM-intercepted. Copies ``os.environ`` (never mutates it). Returns ``None`` (inherit) in a plain
    environment where no merged bundle is built. Verification stays ON."""
    merged = _merged_trust_bundle()
    if not merged:
        return None
    env = dict(os.environ)
    env["SSL_CERT_FILE"] = merged
    env["REQUESTS_CA_BUNDLE"] = merged
    return env


# Path-valued settings uv and pip read from the environment. Installs run from the tool-venv base
# (wave 1zicq), so a relative value is resolved against the caller's working directory first, where
# it resolved before; repository config discovery stays off.
_INSTALLER_PATH_ENV_VARS = (
    "UV_CONFIG_FILE",
    "UV_CACHE_DIR",
    "PIP_CONFIG_FILE",
    "PIP_CERT",
    "PIP_CLIENT_CERT",
    "PIP_CACHE_DIR",
    "SSL_CERT_FILE",
    "REQUESTS_CA_BUNDLE",
)
# pip expands "~" in its path options (cmdoptions ``type="path"``); the others above (uv, pip's
# PIP_CONFIG_FILE, OpenSSL, requests) read a leading "~" literally, as a relative folder name.
_PIP_EXPANDED_PATH_ENV_VARS = frozenset({"PIP_CACHE_DIR", "PIP_CERT", "PIP_CLIENT_CERT"})


def _installer_env(env: "dict[str, str] | None") -> "dict[str, str] | None":
    """``env`` (or the inherited environment) with relative installer path settings made absolute.

    Each value keeps its consumer's meaning: pip-expanded settings get pip's home expansion first.
    Returns ``env`` unchanged when nothing is relative, so an inherited environment stays inherited.
    """
    base = os.environ if env is None else env
    relative = {}
    for name in _INSTALLER_PATH_ENV_VARS:
        value = base.get(name)
        if not value or value == os.devnull:
            continue
        if name in _PIP_EXPANDED_PATH_ENV_VARS:
            value = os.path.expanduser(value)
        if not os.path.isabs(value) or value != base.get(name):
            relative[name] = value
    if not relative:
        return env
    resolved = dict(base)
    for name, value in relative.items():
        resolved[name] = os.path.abspath(value)
    return resolved


def _is_cert_verify_error(exc: BaseException) -> bool:
    """True if exc (or its cause/context chain) is a TLS CERTIFICATE_VERIFY_FAILED."""
    seen: set[int] = set()
    cur: "BaseException | None" = exc
    while cur is not None and id(cur) not in seen:
        seen.add(id(cur))
        if "certificate verify failed" in f"{type(cur).__name__}: {cur}".lower():
            return True
        cur = cur.__cause__ or cur.__context__
    return False


def _host_agent_ca_bundle() -> "str | None":
    """The first host-agent CA env var (``CODEX_CA_CERTIFICATE`` → ``CLAUDE_CODE_CERT_STORE`` →
    ``NODE_EXTRA_CA_CERTS``) that
    points at a real file (wave 1p7s6), or ``None``. A set one implies a TLS-intercepting environment."""
    for env in _HOST_AGENT_CA_ENV_VARS:
        val = os.environ.get(env)
        if val and os.path.isfile(val):
            return val
    return None


def _apply_ca_bundle(bundle: str) -> None:
    """Point the TLS stack's CA env vars at ``bundle`` and rebuild huggingface_hub's cached session.

    huggingface_hub (which fastembed's snapshot_download uses) caches a GLOBAL httpx.Client whose SSL
    context is built ONCE — setting the env after the client exists is a no-op against it. ``close_session``
    (documented for exactly "an SSL certificate updated") forces the next request to rebuild the client
    against ``bundle``. Verification stays ON — this only swaps WHICH trusted bundle is verified against."""
    os.environ["SSL_CERT_FILE"] = bundle
    os.environ["REQUESTS_CA_BUNDLE"] = bundle
    try:
        import huggingface_hub
        huggingface_hub.close_session()
    except Exception:  # noqa: BLE001
        pass


_ca_bundle_apply_attempted = False
_ca_bundle_apply_lock = threading.Lock()


def ensure_ca_bundle_applied() -> None:
    """Idempotent, process-wide proactive CA-bundle application for launchers that don't go through
    ``_warm_model``'s full retry ladder (wave 1p939: MCP ``index_build``, the dashboard's
    file-watcher, the server's background index refresh, and the server's own model-cache/embedder
    paths). Mirrors ``_warm_model``'s proactive pre-config: an operator-set stack CA env
    (``SSL_CERT_FILE``/``REQUESTS_CA_BUNDLE``) always wins and is left untouched; otherwise, a
    host-agent CA var (``CODEX_CA_CERTIFICATE``/``CLAUDE_CODE_CERT_STORE``/``NODE_EXTRA_CA_CERTS``)
    pointing at a real file is applied. The module-level flag (lock-protected: the long-lived MCP
    server process can reach this from more than one worker thread, delivery-phase council finding)
    makes every call after the first a no-op (AC-3: zero added cost on a hot path that calls this on
    every download attempt). Unlike ``_warm_model``, this does NOT restore the mutated env on exit:
    the launcher processes that call it (short-lived indexer subprocesses, or the long-lived MCP
    server) never themselves shell out to ``uv``/``pip`` in the same process, so the env-leak risk
    that motivates ``_warm_model``'s try/finally restore does not apply here (spec 1p92t
    Decision Log)."""
    global _ca_bundle_apply_attempted
    with _ca_bundle_apply_lock:
        if _ca_bundle_apply_attempted:
            return
        _ca_bundle_apply_attempted = True
        if any(os.environ.get(v) for v in _STACK_CA_ENV_VARS):
            return  # operator already configured their own trust anchor — never override it
        bundle = _host_agent_ca_bundle()
        if bundle is not None:
            _apply_ca_bundle(bundle)


def raise_with_ca_bundle_diagnostic(model_name: str, exc: BaseException) -> None:
    """Re-raise ``exc`` with operator CA-var guidance when it is a CERTIFICATE_VERIFY_FAILED that
    persisted after ``ensure_ca_bundle_applied()`` (wave 1p939); re-raises ``exc`` unchanged
    otherwise. Mirrors ``_warm_model``'s terminal diagnostic message so the operator gets the same
    actionable guidance regardless of which launcher hit the failure."""
    if not _is_cert_verify_error(exc):
        raise exc
    raise ModelPrewarmError(
        f"Model '{model_name}' download failed TLS verification (CERTIFICATE_VERIFY_FAILED). Behind a "
        "TLS-inspecting proxy or with a private root CA, point the CA bundle at the right store and "
        "retry — set your host agent's CA var (CODEX_CA_CERTIFICATE / CLAUDE_CODE_CERT_STORE / "
        "NODE_EXTRA_CA_CERTS) or the generic SSL_CERT_FILE / REQUESTS_CA_BUNDLE, e.g. "
        "export SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt "
        "REQUESTS_CA_BUNDLE=/etc/ssl/certs/ca-certificates.crt"
    ) from exc


def retry_with_ca_bundle_ladder(attempt, model_name: str):
    """Call ``attempt()`` (a zero-arg callable performing one model-download attempt). On a
    CERTIFICATE_VERIFY_FAILED, walk the REACTIVE candidate ladder ``_warm_model`` already uses on a
    confirmed failure — ``_os_trust_store_candidates()`` (host-agent vars -> operator vars -> platform
    OS-bundle paths -> certifi default) — retrying ``attempt()`` once per untried candidate, applying
    each via ``_apply_ca_bundle`` first (wave 1p939 delivery-phase council finding:
    ``ensure_ca_bundle_applied()`` alone only covers the PROACTIVE host-agent-var rung, never this
    reactive ladder, so a corporate-proxy environment whose only working trust rung is an OS-bundle
    file remained broken for non-setup launchers even though ``wf setup`` succeeds there). Mirrors
    ``_warm_model``'s reactive loop minus its interactive ``print()`` progress messages and its
    restore-on-exit (already separately justified as unnecessary at these call sites, spec
    1p92t Decision Log). Re-raises a non-cert-verify error unchanged. When every candidate also fails
    a cert-verify check, raises via ``raise_with_ca_bundle_diagnostic``. Returns ``attempt()``'s
    result on success."""
    try:
        return attempt()
    except Exception as exc:
        if not _is_cert_verify_error(exc):
            raise
        last_exc: BaseException = exc
    tried = {v for v in (os.environ.get(k) for k in _STACK_CA_ENV_VARS) if v}
    if not tried:
        certifi_default = _certifi_default_bundle()
        if certifi_default is not None:
            tried.add(certifi_default)
    for bundle in _os_trust_store_candidates():
        if bundle in tried:
            continue
        tried.add(bundle)
        _apply_ca_bundle(bundle)
        try:
            return attempt()
        except Exception as retry_exc:
            if not _is_cert_verify_error(retry_exc):
                raise
            last_exc = retry_exc
            continue
    raise_with_ca_bundle_diagnostic(model_name, last_exc)


def _warm_model(model_name: str, *, local_files_only: bool, deadline_seconds: float | None = None) -> None:
    """Bounded in-process model warm (wave 1p9it). Runs the reactive CA-retry warm ladder
    (``_warm_model_inner``) under a wall-clock deadline so a hung TLS model fetch behind a corp
    MITM/flaky proxy fails loud with model-download reachability guidance instead of stalling setup
    forever. The deadline is the explicit ``deadline_seconds`` when given, else the per-run value
    ``main`` set from workflow-config (``setup.model_warm_timeout_seconds``), else
    ``MODEL_WARM_TIMEOUT_DEFAULT``. Within the deadline this behaves exactly as before — the full
    CA-retry ladder runs inside the bounded attempt and its error semantics are preserved."""
    if deadline_seconds is None:
        deadline_seconds = _ACTIVE_MODEL_WARM_DEADLINE_SECONDS or MODEL_WARM_TIMEOUT_DEFAULT
    # Change 1p9p9: the bounded attempt runs under scoped HF Hub socket timeouts so the common
    # stalled-socket fetch fails in-thread BEFORE this wall-clock deadline fires. The socket timeouts
    # complement the deadline; they do not replace it (drip-feed and non-Hub stalls still need it).
    # The scope wraps the deadline runner on THIS thread (module constants are process-global, so the
    # worker thread sees them) so restore is guaranteed on every exit — including a deadline timeout.
    with _hf_hub_timeout_scope():
        _run_in_process_with_deadline(
            lambda: _warm_model_inner(model_name, local_files_only=local_files_only),
            deadline_seconds=deadline_seconds,
            timeout_error=ModelPrewarmTimeout(
                f"Model '{model_name}' warm exceeded the {deadline_seconds:g}s deadline and was aborted. A "
                "hung model download is almost always a network/proxy/TLS problem — check reachability to "
                "the model host (Hugging Face) behind a corp MITM / flaky proxy, or point the CA bundle at "
                "the right store (SSL_CERT_FILE / REQUESTS_CA_BUNDLE / host-agent CA var). Raise "
                "`setup.model_warm_timeout_seconds` in docs/workflow-config.json if the link is legitimately "
                "slow. If the network is healthy, a corrupted model cache can also hang the warm — clear "
                "the fastembed cache directory (FASTEMBED_CACHE_PATH, default ~/.wavefoundry/cache/fastembed) "
                "and rerun."
            ),
        )


def _warm_model_inner(model_name: str, *, local_files_only: bool) -> None:
    from fastembed import TextEmbedding
    venv_bootstrap.disable_onnxruntime_telemetry()

    def _build() -> None:
        embedding = TextEmbedding(
            model_name=model_name,
            local_files_only=local_files_only,
            providers=_embedding_providers_for_setup(),
        )
        next(iter(embedding.embed(["wavefoundry cache verification"])))

    # Scope/restore the operator's original stack CA env (security finding, Req 2/3): per-attempt env
    # mutation must never silently discard a set SSL_CERT_FILE/REQUESTS_CA_BUNDLE. The TRUE original is
    # snapshotted ONCE here; when the operator HAD set their env, a try/finally restores it on EVERY exit
    # (success or failure) so a clobbered trust anchor can never leak out. When the operator left it
    # unset, the winning bundle is left in place on success (so the rest of the run reuses it).
    _orig_stack_env = {k: os.environ.get(k) for k in _STACK_CA_ENV_VARS}
    _operator_set_stack = any(v is not None for v in _orig_stack_env.values())
    _tried: set[str] = set()

    def _restore_stack_env() -> None:
        for k, v in _orig_stack_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    _succeeded = False
    try:
        # Proactive pre-config (Req 2): when a host-agent CA var points at a real file and the operator's
        # stack CA env is UNSET, configure the bundle from it BEFORE the first fetch — a set host-agent
        # var implies a TLS-intercepting env where the default certifi bundle fails anyway, so this skips
        # the guaranteed-fail certifi round-trip. (When the operator set their own, that always wins.)
        proactive = None
        if not _operator_set_stack:
            proactive = _host_agent_ca_bundle()
            if proactive is not None:
                print(
                    f"Host-agent CA bundle detected; configuring the model fetch for '{model_name}' "
                    f"against it before the first attempt ({proactive}). TLS verification stays ON.",
                    flush=True,
                )
                _apply_ca_bundle(proactive)
                _tried.add(proactive)

        try:
            _build()
            _succeeded = True
            return
        except Exception as exc:  # noqa: BLE001
            # Only intervene on a genuine cert-verify failure during an ONLINE fetch — never a cache
            # miss (local_files_only) or any other error.
            if local_files_only or not _is_cert_verify_error(exc):
                raise
            # Mark the bundle the FIRST attempt effectively used so the iteration does not re-run it:
            # if the operator set their own stack CA env, that bundle was used; otherwise the attempt
            # ran against the certifi default. (The proactive bundle, if any, is already in _tried.)
            if proactive is None:
                if _operator_set_stack:
                    for k in _STACK_CA_ENV_VARS:
                        v = _orig_stack_env.get(k)
                        if v and os.path.isfile(v):
                            _tried.add(v)
                else:
                    certifi_default = _certifi_default_bundle()
                    if certifi_default is not None:
                        _tried.add(certifi_default)

            # Candidate iteration (Req 5): host-agent → operator → platform → certifi-default last.
            # Each tried at most once; verification stays ON; rebuild the hf session between attempts.
            for bundle in _os_trust_store_candidates():
                if bundle in _tried:
                    continue
                _tried.add(bundle)
                print(
                    f"Model download for '{model_name}' failed TLS verification; retrying against the "
                    f"trust store ({bundle}). TLS verification stays ON.",
                    flush=True,
                )
                _apply_ca_bundle(bundle)
                try:
                    _build()
                    _succeeded = True
                    return
                except Exception as retry_exc:  # noqa: BLE001
                    if not _is_cert_verify_error(retry_exc):
                        raise
                    # cert-verify failed for this bundle too — degrade to the next candidate.
                    continue

            # Every candidate failed cert-verify — fail loud.
            raise ModelPrewarmError(
                f"Model '{model_name}' download failed TLS verification (CERTIFICATE_VERIFY_FAILED) and "
                "no trusted CA bundle resolved it. Behind a TLS-inspecting proxy or with a private root "
                "CA, point the CA bundle at the right store and retry — set your host agent's CA var "
                "(CODEX_CA_CERTIFICATE / CLAUDE_CODE_CERT_STORE / NODE_EXTRA_CA_CERTS) or the generic "
                "SSL_CERT_FILE / REQUESTS_CA_BUNDLE, e.g. export SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt "
                "REQUESTS_CA_BUNDLE=/etc/ssl/certs/ca-certificates.crt"
            ) from exc
    finally:
        # Restore the operator's TRUE original stack CA env on EVERY exit when they had set it (a
        # clobbered trust anchor must never leak out — success or failure). When the operator left it
        # unset, leave the winning bundle in place on success, but restore (pop) on failure so a
        # non-working bundle is not left set.
        if _operator_set_stack or not _succeeded:
            _restore_stack_env()


# Wave 1p9lj: the Apple CoreML framework error raised when the model-compile working directory
# under the per-user temp root (/var/folders/.../T/) is unusable — the one transient failure shape
# the probe retries. The text is not a stable API contract, so the marker set stays narrow: an
# unrecognized failure shape falls back to CPU fail-safe (protects AC-5).
_COREML_TEMPDIR_ERROR_MARKERS: tuple[str, ...] = ("Failed to create a working directory",)


def _is_coreml_tempdir_error(exc: BaseException) -> bool:
    text = str(exc)
    return any(marker in text for marker in _COREML_TEMPDIR_ERROR_MARKERS)


def _probe_disk_full(exc: BaseException) -> bool:
    return getattr(exc, "errno", None) == errno.ENOSPC or bool(
        re.search(r"\bENOSPC\b|no space left on device|disk (?:is )?full|\berrno 28\b", str(exc), re.I)
    )


def _invalid_probe_model(exc: BaseException) -> bool:
    # ORT uses InvalidProtobuf for the exception and INVALID_PROTOBUF in its text.
    return bool(re.search(r"invalid[ _-]?(?:protobuf|graph)|protobuf parsing failed",
                          f"{type(exc).__name__} {exc}", re.I))


def _coreml_save_failure(exc: BaseException) -> str | None:
    """Recognize the converter's SaveModel failure without reusing its path or runtime text."""
    message = str(exc)
    if _probe_disk_full(exc) or _invalid_probe_model(exc) or not re.search(
        r"\bSaveModel\b|saving (?:the )?CoreML model failed|failed to save (?:the )?CoreML model",
        message, re.I,
    ):
        return None
    location = ""
    if "/var/folders/" in message:
        location = " in the macOS temporary directory (/var/folders/…)"
    elif "/tmp/" in message:
        location = " in a temporary directory (/tmp/…)"
    denied = (isinstance(exc, PermissionError) or getattr(exc, "errno", None) in (errno.EPERM, errno.EACCES)
              or re.search(r"permission denied|operation not permitted|access denied|\b(?:EACCES|EPERM)\b"
                           r"|\berrno (?:1|13)\b", message, re.I))
    cause = ("Write permission was denied." if denied else
             "Sandbox restrictions or file permissions may have blocked the write.")
    return f"CoreML SaveModel failed while saving the converted model{location}. {cause}"


def _probe_failure_reason(exc: BaseException) -> str:
    if _probe_disk_full(exc):
        return "No space left on device (ENOSPC). Free disk space before retrying."
    if isinstance(exc, FileNotFoundError):
        return "The local model file was not found."
    if isinstance(exc, PermissionError):
        return "Permission denied during the provider probe."
    if _invalid_probe_model(exc):
        return "The local model file is invalid."
    return "Provider probe failed. Check for a model loading error or an unrelated compile failure."


@contextlib.contextmanager
def _coreml_probe_scratch():
    """Keep one private conversion directory alive through both inference passes."""
    root = SCRIPTS_DIR.parents[1]
    cache = root / "cache"
    if root.is_symlink() or cache.is_symlink():
        raise OSError("redirected probe cache")
    # The doctor can run before setup has created a persistent cache.
    with tempfile.TemporaryDirectory(prefix="coreml-probe-", dir=cache if cache.exists() else root) as name:
        scratch = Path(name)
        with tempfile.NamedTemporaryFile(dir=scratch) as check:
            check.write(b"1")
        previous = os.environ.get("TMPDIR")
        os.environ["TMPDIR"] = name
        try:
            yield name
        finally:
            if previous is None:
                os.environ.pop("TMPDIR", None)
            else:
                os.environ["TMPDIR"] = previous


def _mkdir_private(path: Path, *, create: bool = True) -> None:
    """Create ``path`` and any missing ancestors, EACH with mode 0o700 — private per-user temp
    permissions on every platform (macOS ships /var/folders per-user dirs 0700; the same posture
    applies to Linux/WSL2 temp paths; the mode is a harmless no-op on Windows ACL filesystems).
    ``Path.mkdir(parents=True, mode=...)`` applies the mode only to the LEAF, leaving umask-default
    intermediates, so missing ancestors are created explicitly from the root.
    With create=False only validate existing components, without probing with a write."""
    if not path.is_absolute() or ".." in path.parts:
        raise OSError("Unsafe temporary directory")
    for directory in (*reversed(path.parents), path):
        try:
            info = directory.lstat()
        except FileNotFoundError:
            if not create:
                return
            directory.mkdir(mode=0o700)
            continue
        if (sys.platform == "darwin" and directory in (Path("/var"), Path("/tmp"))
                and stat.S_ISLNK(info.st_mode) and info.st_uid == 0
                and directory.resolve(strict=True) == Path("/private") / directory.name):
            continue
        if (not stat.S_ISDIR(info.st_mode)
                or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
            raise OSError("Redirected temporary directory")


def _check_probe_tempdirs() -> None:
    """Even gettempdir() and a cold dependency import may create a test file."""
    for candidate in (tempfile.tempdir, *(os.environ.get(key) for key in ("TMPDIR", "TEMP", "TMP"))):
        if candidate:
            _mkdir_private(Path(os.fsdecode(candidate)), create=False)


def _repair_probe_tempdir() -> str:
    """Cheap, bounded repair for the CoreML compile working-directory failure (wave 1p9lj): recreate
    the process temp directory if macOS periodic cleanup reaped it while a stale path lingered in
    TMPDIR. Two env-derived tiers (the repair target NEVER comes from error text — security
    boundary): (1) a set-but-absent ``TMPDIR`` path is recreated directly, because
    ``tempfile.gettempdir()`` silently skips an unusable candidate and falls back to ``/tmp`` —
    repairing the fallback would miss the directory CoreML actually resolves in a fresh process
    with a stale TMPDIR; (2) the ``gettempdir()`` answer is recreated when missing, covering the
    mid-process-reap window where the stale path is already cached in ``tempfile.tempdir``.
    Every created directory (including intermediates, on every platform) gets private 0o700 via
    ``_mkdir_private``. Best-effort — a failure to repair only means the single retry probes the
    unrepaired state. Never raises."""
    import tempfile

    try:
        _check_probe_tempdirs()
        notes: list[str] = []
        env_tmp = os.environ.get("TMPDIR")
        if env_tmp:
            env_path = Path(env_tmp)
            if not env_path.exists():
                _mkdir_private(env_path)
                notes.append("recreated missing TMPDIR")
        tmp = Path(tempfile.gettempdir())
        if not tmp.exists():
            _mkdir_private(tmp)
            notes.append("recreated missing temp directory")
        if not notes:
            notes.append("temp directory present")
        return "; ".join(notes)
    except Exception:  # noqa: BLE001 — repair is best-effort by contract
        return "temp-directory repair failed"


_COREML_TEMPDIR_RECOVERY = (
    "CoreML could not create its model-compile working directory (macOS may have reaped the "
    "per-user temp dir under /var/folders while a stale path lingered in TMPDIR); a bounded "
    "repair+retry already ran. Recovery: open a fresh shell (re-resolves TMPDIR) or clear a stale "
    "TMPDIR override, then rerun setup using the selected repository's local launcher."
)


# Wave 1zime (1zimk): the provider probe runs its measurement in a child process, so a native
# fault in ONNX Runtime or a provider library (a segmentation fault, an abort, a Windows access
# violation) rejects the candidate instead of ending `wf setup` or the MCP server (wf_gpu_doctor).
# First-time CoreML compilation can take minutes, so the bound is generous.
PROVIDER_PROBE_TIMEOUT_SECONDS = 600
PROVIDER_PROBE_RESULT_PREFIX = "WF_PROBE_RESULT "
_PROVIDER_PROBE_STDERR_TAIL_LINES = 5
_WINDOWS_CRASH_CODE_FLOOR = 0xC0000000


def _provider_probe_child_command(provider: str, model_name: str | None) -> list[str]:
    """The probe child: this interpreter, importing this module and running
    ``_provider_probe_child_main``. The child inherits the parent environment."""
    code = (
        "import sys; sys.path.insert(0, sys.argv[1]); import setup_index; "
        "sys.exit(setup_index._provider_probe_child_main(sys.argv[2:]))"
    )
    cmd = [sys.executable, "-B", "-c", code, str(SCRIPTS_DIR), provider]
    if model_name:
        cmd.append(model_name)
    return cmd


def _provider_probe_result_line(result: provider_policy.ProviderProbeResult) -> str:
    return PROVIDER_PROBE_RESULT_PREFIX + json.dumps({
        "provider": result.provider,
        "ok": bool(result.ok),
        "reason": result.reason,
        "candidate_seconds": result.candidate_seconds,
        "cpu_seconds": result.cpu_seconds,
        "coreml_write_failure": result.coreml_write_failure,
        "cpu_verified": result.cpu_verified,
        "coreml_fallback_eligible": result.coreml_fallback_eligible,
    })


def _provider_probe_child_main(argv: list[str]) -> int:
    """Entry point of the probe child: measure, then write the result as the last stdout line."""
    import faulthandler

    # A native fault leaves a Python-level trace in the captured stderr. Python
    # 3.14 also dumps the C stack by default, about twenty lines of interpreter
    # frames that push the Python frames out of the five-line stderr tail, so
    # the C stack is turned off there. The keyword does not exist before 3.14.
    if sys.version_info >= (3, 14):
        faulthandler.enable(c_stack=False)
    else:
        faulthandler.enable()
    provider = argv[0]
    model_name = argv[1] if len(argv) > 1 else None
    # A second candidate imports the same dependencies after CoreML fails.
    try:
        _check_probe_tempdirs()
    except OSError:
        result = provider_policy.ProviderProbeResult(
            provider, False, "Unsafe temporary directory. Check TMPDIR, TEMP and TMP before retrying.")
        print(_provider_probe_result_line(result), flush=True)
        return 0
    venv_bootstrap.activate_tool_venv()
    try:
        result = _measure_embedding_provider(provider, model_name=model_name)
    except Exception as exc:  # noqa: BLE001 - any failure rejects the candidate, as before
        result = provider_policy.ProviderProbeResult(provider, False, _probe_failure_reason(exc))
    sys.stdout.flush()
    print(_provider_probe_result_line(result), flush=True)
    return 0


def _provider_probe_stderr_tail(stderr) -> str:
    if isinstance(stderr, bytes):
        stderr = stderr.decode("utf-8", errors="replace")
    if not stderr:
        return "; no stderr"
    # Keep actionable fault frames without filenames, terminal controls or native log text.
    error = RuntimeError(stderr)
    if _probe_disk_full(error):
        return f"; stderr: {_probe_failure_reason(error)}"
    save = _coreml_save_failure(error)
    if save:
        return f"; stderr: {save}"
    frames = re.findall(r', line \d+ in (\w{1,64})$', stderr, re.M)
    if frames:
        return "; stderr: " + " | ".join(f"in {name}" for name in frames[-_PROVIDER_PROBE_STDERR_TAIL_LINES:])
    if re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_-]{0,47}", stderr.strip()):
        return f"; stderr: {stderr.strip()}"
    return "; stderr withheld"


def _provider_probe_outcome(provider: str, returncode: int, stdout, stderr) -> provider_policy.ProviderProbeResult:
    """Parse the final result and relay only bounded progress from the child."""
    if isinstance(stdout, bytes):
        stdout = stdout.decode("utf-8", errors="replace")
    lines = (stdout or "").splitlines()
    while lines and not lines[-1].strip():
        lines.pop()
    payload = None
    if lines and lines[-1].startswith(PROVIDER_PROBE_RESULT_PREFIX):
        payload = lines.pop()[len(PROVIDER_PROBE_RESULT_PREFIX):]
    for line in lines:
        if re.fullmatch(r"[A-Za-z]{1,32}\.\.\.", line) or (
            line.startswith("CoreML probe hit a temp working-directory failure; ")
            and re.fullmatch(r"[a-zA-Z ;.-]{1,160}", line)
        ):
            print(line, flush=True)
    tail = _provider_probe_stderr_tail(stderr)
    if returncode < 0:
        import signal as _signal

        try:
            name = _signal.Signals(-returncode).name
        except ValueError:
            name = "unknown signal"
        return provider_policy.ProviderProbeResult(
            provider, False, f"provider probe crashed (signal {-returncode}, {name}){tail}")
    if returncode >= _WINDOWS_CRASH_CODE_FLOOR:
        return provider_policy.ProviderProbeResult(
            provider, False, f"provider probe crashed (exception code 0x{returncode:08X}){tail}")
    if returncode != 0:
        return provider_policy.ProviderProbeResult(provider, False, f"provider probe exited {returncode}{tail}")
    try:
        data = json.loads(payload) if payload is not None else None
        if not isinstance(data, dict) or not isinstance(data["ok"], bool) or not isinstance(data["reason"], str):
            raise ValueError("result fields")
        cpu_verified = data.get("cpu_verified", False)
        write_failure = data.get("coreml_write_failure")
        eligible = data.get("coreml_fallback_eligible", False)
        if not isinstance(eligible, bool) or (eligible and not (cpu_verified and write_failure)):
            raise ValueError("CoreML fallback eligibility")
        if data.get("provider") != provider or not isinstance(cpu_verified, bool):
            raise ValueError("probe identity or CPU evidence")
        if len(data["reason"]) > 1024 or not data["reason"].isprintable():
            raise ValueError("unsafe probe reason")
        if write_failure is not None and (
            data["ok"] or provider != provider_policy.COREML_PROVIDER
            or not isinstance(write_failure, str) or not write_failure or len(write_failure) > 256
            or not write_failure.isprintable()
        ):
            raise ValueError("CoreML failure")
        timings = []
        for key in ("candidate_seconds", "cpu_seconds"):
            value = data.get(key)
            timings.append(None if value is None else float(value))
    except (ValueError, KeyError, TypeError):
        return provider_policy.ProviderProbeResult(
            provider, False, f"provider probe returned no parseable result{tail}")
    return provider_policy.ProviderProbeResult(
        provider, data["ok"], data["reason"], candidate_seconds=timings[0], cpu_seconds=timings[1],
        coreml_write_failure=write_failure, cpu_verified=cpu_verified, coreml_fallback_eligible=eligible)


def _probe_embedding_provider(provider: str, *, model_name: str | None = None) -> provider_policy.ProviderProbeResult:
    """Bounded, crash-isolated provider probe (wave 1zime / 1zimk).

    Runs ``_measure_embedding_provider`` in a child Python process through the call-time resolver
    ``_run_install_step`` (a timeout ends the child's whole tree), stdin closed and output captured.
    A death by signal, a Windows crash code, any other non-zero exit, an unparseable result or the
    timeout rejects the candidate with a reason naming it, which leaves CPU selected exactly as an
    ordinary probe failure does."""
    timeout = PROVIDER_PROBE_TIMEOUT_SECONDS
    cmd = _provider_probe_child_command(provider, model_name)
    try:
        proc = _run_install_step(
            cmd,
            capture_output=True,
            text=True,
            errors="replace",
            check=False,
            stdin=subprocess.DEVNULL,
            timeout=PROVIDER_PROBE_TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired as exc:
        return provider_policy.ProviderProbeResult(
            provider, False,
            f"provider probe timed out after {timeout:g}s{_provider_probe_stderr_tail(exc.stderr)}")
    except OSError as exc:
        return provider_policy.ProviderProbeResult(
            provider, False, f"provider probe could not start: {_probe_failure_reason(exc)}")
    return _provider_probe_outcome(provider, proc.returncode, proc.stdout, proc.stderr)


@_offline_env()
def _measure_embedding_provider(provider: str, *, model_name: str | None = None) -> provider_policy.ProviderProbeResult:
    """Compare one offline CPU run with a candidate inside the isolated probe child.

    CoreML has one retry total, shared between stale working-directory repair
    and private conversion scratch. Never retry a failed CPU comparison.
    """
    import io
    import time as _time

    from fastembed import TextEmbedding
    venv_bootstrap.disable_onnxruntime_telemetry()

    model = model_name or _indexer_models(include_code=False)[0]
    sample = [
        "wavefoundry provider verification",
        "A short setup probe is not representative of a full semantic index rebuild.",
        "Provider selection should compare realistic embedding work across multiple chunks.",
        "The Wavefoundry framework index includes prompt docs, architecture docs, wave records, and code snippets.",
        "CoreMLExecutionProvider can be available while still partitioning meaningful work back to CPU.",
        "CUDA, CoreML, DirectML, OpenVINO, MIGraphX, ROCm, and CPU have different provider behavior.",
        "This bounded probe uses a mixed text batch so setup does not choose a provider based on one tiny input.",
        "If a provider cannot beat CPU by a material margin for the active model, CPU remains the default.",
    ]

    def measure(embedding):
        # Stay serial. FastEmbed parallel workers would start extra ORT sessions.
        list(embedding.embed(sample))
        started = _time.perf_counter()
        vectors = [list(vector) for vector in embedding.embed(sample)]
        return vectors, _time.perf_counter() - started

    def invalid_vectors(vectors, width):
        if len(vectors) != len(sample) or not width or any(len(row) != width for row in vectors):
            return "embedding shape mismatch"
        if not all(math.isfinite(float(value)) for row in vectors for value in row):
            return "embedding contains non-finite values"
        return None

    try:
        cpu_embedding = TextEmbedding(
            model_name=model, local_files_only=True, providers=[provider_policy.CPU_PROVIDER],
        )
        cpu_vectors, cpu_seconds = measure(cpu_embedding)
        width = getattr(cpu_embedding, "embedding_size", None)
        if width is None and cpu_vectors:
            width = len(cpu_vectors[0])
        invalid = invalid_vectors(cpu_vectors, width)
        if invalid:
            return provider_policy.ProviderProbeResult(provider, False, f"CPU {invalid}")
    except Exception as exc:
        return provider_policy.ProviderProbeResult(provider, False, _probe_failure_reason(exc))

    def reject(reason, write_failure=None, *, eligible=False):
        return provider_policy.ProviderProbeResult(
            provider, False, reason, cpu_seconds=cpu_seconds,
            coreml_write_failure=write_failure, cpu_verified=True,
            coreml_fallback_eligible=eligible,
        )

    coreml = provider == provider_policy.COREML_PROVIDER
    first_save = None

    def reject_retry(reason):
        # Keep the initiating cause and CPU measurement for diagnosis.
        # An unrelated retry failure disqualifies the fallback.
        if not first_save:
            return reject(reason)
        return reject(f"{first_save} Private retry failed. {reason}", first_save)

    for attempt in range(2):
        scratch = None
        try:
            with _coreml_probe_scratch() if first_save else contextlib.nullcontext() as scratch:
                candidate = (provider, {"ModelCacheDirectory": scratch}) if scratch else provider
                # ORT can print a failure and implicitly recreate a CPU-only session.
                # Inspect the active session after inference, including lazy loads.
                with contextlib.redirect_stdout(io.StringIO()) as output:
                    candidate_embedding = TextEmbedding(
                        model_name=model, local_files_only=True,
                        providers=[candidate, provider_policy.CPU_PROVIDER],
                    )
                    candidate_vectors, candidate_seconds = measure(candidate_embedding)
                # Invalid output takes precedence over a recoverable message from ORT.
                invalid = invalid_vectors(candidate_vectors, width)
                if invalid:
                    return reject_retry(invalid)
                session = getattr(getattr(candidate_embedding, "model", None), "model", None)
                if coreml and session is not None and provider not in session.get_providers():
                    raise RuntimeError(output.getvalue() or "CoreML session unavailable")
            break
        except Exception as exc:
            if _probe_disk_full(exc) or _invalid_probe_model(exc):
                return reject_retry(_probe_failure_reason(exc))
            # An unavailable or redirected cache prevents the alternate save.
            # Keep the original failure only if we never entered the retry.
            if first_save and scratch is None and isinstance(exc, OSError):
                return reject(f"{first_save} Private scratch is unavailable.", first_save, eligible=True)
            if coreml and _is_coreml_tempdir_error(exc):
                if attempt == 0:
                    repair_note = _repair_probe_tempdir()
                    print(f"CoreML probe hit a temp working-directory failure; {repair_note}; retrying once.",
                          flush=True)
                    continue
                if first_save:
                    # A writable scratch directory does not prove the native working directory is writable.
                    detail = f"{first_save} CoreML could not create its working directory on the private retry."
                    return reject(detail, detail, eligible=True)
                return reject(_COREML_TEMPDIR_RECOVERY)
            save = _coreml_save_failure(exc) if coreml else None
            if save and attempt == 0:
                first_save = save
                continue
            if first_save and save:
                retry = ("Write permission was denied on the private retry."
                         if "permission was denied" in save else "The private retry also failed.")
                detail = f"{first_save} {retry}"
                return reject(detail, detail, eligible=True)
            if first_save:
                return reject_retry(_probe_failure_reason(exc))
            # A missing working directory may already have used the one retry.
            # A save failure on that retry still qualifies for verified CPU.
            if save:
                detail = f"CoreML could not create its working directory. Retry failed. {save}"
                return reject(detail, detail, eligible=True)
            return reject(_probe_failure_reason(exc))
    # Wave 1p4u1: CoreML is accepted as the Apple Silicon provider path on CORRECTNESS alone — it is
    # NOT required to beat CPU by a benchmark margin. CoreML transparently partitions unsupported ops
    # back to CPU, so "CoreML selected, CPU still does meaningful work" is the intended local-setup
    # contract, not a failure. A tiny setup probe is also unrepresentative of a full-corpus rebuild
    # (observed: CoreML-selected docs rebuild 420.13s vs prior 422.08s — no material speedup), so a
    # speedup gate on it can spuriously reject (or over-favour) CoreML. Other probed providers
    # (DML/OpenVINO/…) keep the speedup gate below; CUDA bypasses the probe entirely.
    if provider == provider_policy.COREML_PROVIDER:
        recovery = f"{first_save} CoreML succeeded with private scratch. " if first_save else ""
        return provider_policy.ProviderProbeResult(
            provider,
            True,
            f"{recovery}{provider} accepted as the Apple Silicon provider path on correctness alone (valid "
            f"embeddings; unsupported ops fall back to CPU; not a speedup gate). NOTE: the times below are "
            f"a tiny correctness micro-benchmark, NOT representative throughput — the accelerated "
            f"FP16/static-shape path runs at index time (probe {candidate_seconds:.3f}s vs CPU {cpu_seconds:.3f}s)",
            candidate_seconds=candidate_seconds,
            cpu_seconds=cpu_seconds,
            cpu_verified=True,
        )
    min_speedup = float(os.environ.get("WAVEFOUNDRY_EMBED_PROVIDER_MIN_SPEEDUP", "1.25"))
    if candidate_seconds <= 0 or (cpu_seconds / candidate_seconds) < min_speedup:
        return provider_policy.ProviderProbeResult(
            provider,
            False,
            f"candidate did not beat CPU by {min_speedup:.2f}x ({candidate_seconds:.3f}s vs {cpu_seconds:.3f}s)",
            candidate_seconds=candidate_seconds,
            cpu_seconds=cpu_seconds,
            cpu_verified=True,
        )
    return provider_policy.ProviderProbeResult(
        provider,
        True,
        f"{provider} passed embedding probe ({candidate_seconds:.3f}s vs CPU {cpu_seconds:.3f}s)",
        candidate_seconds=candidate_seconds,
        cpu_seconds=cpu_seconds,
        cpu_verified=True,
    )


def report_embedding_provider_decision(*, model_name: str | None = None) -> provider_policy.ProviderDecision:
    probe = (_probe_embedding_provider if model_name is None else
             lambda provider: _probe_embedding_provider(provider, model_name=model_name))
    decision = provider_policy.select_embedding_providers(provider_probe=probe)
    os.environ[provider_policy.SETUP_SELECTED_ENV] = decision.selected_provider
    print(provider_policy.format_provider_decision(decision), flush=True)
    if decision.remediation:
        print(f"Embedding provider remediation: {decision.remediation}", flush=True)
    return decision


def _coreml_recovery(root: Path) -> str:
    return (
        "CoreML could not save the converted model. The published index was retained and may be stale. "
        "Let any active refresh finish and check index freshness. Once writers are idle, resolve the "
        "reported local error before retrying. For a blocked write, request permission or use an "
        f"authorized terminal outside the sandbox. Retry with {retry_command(root)}"
    )


def _select_local_models(root: Path, models: list[str], *, full: bool) -> None:
    """Probe each distinct local model without inheriting the first probe's result."""
    import inference_provider
    import model_bundle

    selected = provider_policy.SETUP_SELECTED_ENV
    decisions = {}
    for model in dict.fromkeys(models):
        if decisions:
            os.environ.pop(selected, None)
        decision = report_embedding_provider_decision(model_name=model)
        if isinstance(decision, provider_policy.ProviderDecision):
            decisions[model] = decision
    if not decisions:
        return

    # A GPU success for another model cannot authorize retrying a rejected graph.
    cpu = {m: d for m, d in decisions.items() if d.selected_provider == provider_policy.CPU_PROVIDER}
    if not cpu:
        return
    os.environ[selected] = provider_policy.CPU_PROVIDER
    if full or not any(d.coreml_write_failure for d in cpu.values()):
        return

    indexer = _load_indexer_module()
    index_dir = root / ".wavefoundry" / "index"
    previous = {item["model"] for item in indexer._recognized_index_precisions(index_dir)
                if item["recorded"] == "full"}
    affected = [m for m in cpu if m in previous and cpu[m].coreml_write_failure]
    if not affected:
        return
    automatic = os.environ.get(provider_policy.REQUESTED_PROVIDER_ENV, "auto").strip().lower() in ("", "auto")
    if (not automatic or inference_provider.mode() == "extension"
            or not all(cpu[m].cpu_verified and cpu[m].coreml_fallback_eligible
                       and indexer._has_matching_full_index(index_dir, m) for m in affected)
            or not model_bundle.canonical_cache_matches()):
        raise ModelPrewarmError(
            "Cannot verify a compatible full-precision CPU fallback. " + _coreml_recovery(root))
    os.environ[provider_policy.SETUP_FULL_CPU_ENV] = json.dumps(affected)
    # Other verified models may still accelerate. The per-model exception
    # takes priority over the common provider in both prewarm and the child.
    if len(cpu) == len(affected):
        for decision in decisions.values():
            if decision.selected_provider != provider_policy.CPU_PROVIDER:
                os.environ[selected] = decision.selected_provider
                break
    for model in affected:
        print(f"CoreML save failed for {model}. Using verified full-precision CPU inference "
              "from cached weights. Indexing may be slower.", flush=True)


def _fastembed_cache_dir() -> Path:
    return Path(os.getenv("FASTEMBED_CACHE_PATH") or str(FASTEMBED_CACHE_DEFAULT))


_MODEL_CACHE_DIR_ALIASES: dict[str, tuple[str, ...]] = {
    # FastEmbed normalizes the Snowflake model
    # name to lowercase ``snowflake/…`` and downloads from that HF repo, so the
    # offline cache uses a lower-case repository directory.
    "Snowflake/snowflake-arctic-embed-s": ("snowflake/snowflake-arctic-embed-s",),
}


def _model_cache_dir_candidates(model_name: str) -> tuple[Path, ...]:
    names = [model_name, *_MODEL_CACHE_DIR_ALIASES.get(model_name, ())]
    deduped: list[Path] = []
    seen: set[str] = set()
    for name in names:
        repo_dir = f"models--{name.replace('/', '--')}"
        if repo_dir in seen:
            continue
        seen.add(repo_dir)
        deduped.append(_fastembed_cache_dir() / repo_dir)
    return tuple(deduped)


def _cache_stat(path: Path) -> os.stat_result | None:
    # Path predicates can hide permission failures as absence on Python 3.14.
    try:
        return path.stat()
    except (FileNotFoundError, NotADirectoryError):
        return None


def _iter_model_cache_paths(directory: Path):
    # rglob suppresses scan errors, which can make a restricted tree look empty.
    for path in directory.iterdir():
        mode = path.lstat().st_mode
        yield path, mode
        if stat.S_ISDIR(mode):
            yield from _iter_model_cache_paths(path)


class _CacheDamage(NamedTuple):
    path: Path
    identity: os.stat_result
    reason: str


def _find_cache_damage(model_name: str) -> _CacheDamage | None:
    for model_dir in _model_cache_dir_candidates(model_name):
        identity = _cache_stat(model_dir)
        if identity is None:
            continue
        reason = _inspect_model_cache(model_dir)
        if reason:
            return _CacheDamage(model_dir, identity, reason)
    return None


def _model_cache_corruption_reason(model_name: str) -> str | None:
    """Diagnostic only. Failed inspection must never authorize a repair."""
    try:
        damage = _find_cache_damage(model_name)
    except OSError:
        return "snapshot onnx directory unreadable"
    return damage.reason if damage else None


def _inspect_model_cache(model_dir: Path) -> str | None:
    for path, mode in _iter_model_cache_paths(model_dir):
        if stat.S_ISLNK(mode):
            target = _cache_stat(path)
            if target is None:
                return f"cache symlink target missing: {path.relative_to(model_dir)}"
            if path.resolve(strict=True).suffix == ".incomplete":
                return f"cache symlink points at incomplete blob: {path.relative_to(model_dir)}"
            if stat.S_ISREG(target.st_mode) and target.st_size == 0:
                return f"cache symlink target is zero-byte file: {path.relative_to(model_dir)}"
        elif path.suffix == ".incomplete" and stat.S_ISREG(mode) and path.stat().st_size == 0:
            return f"incomplete zero-byte blob present: {path.relative_to(model_dir)}"

    snapshots_dir = model_dir / "snapshots"
    snapshots = _cache_stat(snapshots_dir)
    if snapshots is None or not stat.S_ISDIR(snapshots.st_mode):
        return None
    for snapshot_dir in snapshots_dir.iterdir():
        onnx_dir = snapshot_dir / "onnx"
        onnx = _cache_stat(onnx_dir)
        if onnx is None or not stat.S_ISDIR(onnx.st_mode):
            continue
        found = False
        for path, _ in _iter_model_cache_paths(onnx_dir):
            if not path.match("*.onnx"):
                continue
            # Windows may materialize plain files instead of blob symlinks.
            artifact = path.stat()
            if stat.S_ISREG(artifact.st_mode):
                found = True
                if artifact.st_size == 0:
                    return f"zero-byte onnx model artifact: {path.relative_to(model_dir)}"
        if not found:
            return f"missing onnx model artifact: {snapshot_dir.relative_to(model_dir)}"
    return None


def _quarantine_model_cache(damage: _CacheDamage) -> Path:
    import model_bundle

    with model_bundle.cache_writer(damage.path.parent):
        return _move_damaged_cache(damage)


def _move_damaged_cache(damage: _CacheDamage) -> Path:
    model_dir = damage.path
    stamp = int(time.time())
    target = model_dir.with_name(f"{model_dir.name}.broken.{stamp}")
    suffix = 0
    while _cache_stat(target) is not None:
        suffix += 1
        target = model_dir.with_name(f"{model_dir.name}.broken.{stamp}.{suffix}")
    # Never reselect an alias. Another setup may have repaired or replaced
    # the directory since inspection. Stop before moving that replacement.
    if (_inspect_model_cache(model_dir) != damage.reason
            or not os.path.samestat(damage.identity, model_dir.stat())):
        raise OSError(f"Model cache changed during inspection at {model_dir}. Retry setup.")
    # Both paths share a parent. A denied rename must not fall back to copying.
    model_dir.rename(target)
    # A non-cooperating writer can still swap directories in the last
    # instruction window. Restore a replacement when the slot is vacant.
    if not os.path.samestat(damage.identity, target.stat()):
        if _cache_stat(model_dir) is None:
            target.rename(model_dir)
        raise OSError(f"Model cache changed during quarantine at {model_dir}. Retry setup.")
    return target


def _exception_chain_messages(exc: BaseException) -> str:
    parts: list[str] = []
    seen: set[int] = set()
    current: BaseException | None = exc
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        text = str(current).strip()
        if text:
            parts.append(text)
        current = current.__cause__ or current.__context__
    return " | ".join(parts)


def _looks_like_network_failure(exc: BaseException) -> bool:
    text = _exception_chain_messages(exc).lower()
    markers = (
        "connecterror",
        "nodename nor servname provided",
        "temporary failure in name resolution",
        "name or service not known",
        "failed to resolve",
        "connection refused",
        "connection reset",
        "timed out",
        "timeout",
        "network is unreachable",
        "offline",
    )
    return any(marker in text for marker in markers)


def _model_failure_message(
    *,
    model_name: str,
    model_kind: str,
    action: str,
    exc: BaseException,
    root: Path | None = None,
    corruption_reason: str | None = None,
    quarantined_to: Path | None = None,
) -> str:
    import runtime_lock

    if isinstance(exc, runtime_lock.RuntimeLockBusy):
        return (f"Model cache writer is busy ({exc}). Wait for setup to finish, "
                f"then retry with {retry_command(root)}")
    if _access_error(exc):
        cache = os.getenv("FASTEMBED_CACHE_PATH") or FASTEMBED_CACHE_DEFAULT
        return _access_guidance(f"Prepare {model_kind} model {model_name!r} for {action}", exc, root, cache)
    if _is_cert_verify_error(exc):
        cause = "TLS certificate verification failed"
        remedy = "Check the approved trust store and proxy configuration. Keep TLS verification enabled."
    elif _looks_like_network_failure(exc):
        cause = "network or download host unavailable"
        remedy = ("Check connectivity, proxy and VPN settings. If the agent lacks network access, "
                  "ask for permission to retry with network access or use a terminal outside the sandbox.")
    else:
        cause = "model initialization failed"
        remedy = "Check the model files and provider configuration before retrying."
    details = [f"Required {model_kind} model '{model_name}' could not be prepared for {action}: {cause}."]
    if corruption_reason:
        details.append(f"Detected corrupted cache state: {corruption_reason}.")
    if quarantined_to is not None:
        details.append(f"Quarantined corrupted cache to: {quarantined_to}.")
    details.append(f"Underlying error: {_exception_chain_messages(exc)}")
    details.append(f"{remedy} Offline installation requires a writable model cache.")
    import model_bundle
    details.append(model_bundle.manual_recovery_guidance(root=root))
    return " ".join(details)


def _prewarm_required_model(
    model_name: str,
    *,
    model_kind: str,
    action: str,
    warm_fn,
    root: Path | None = None,
) -> None:
    quarantined_to: Path | None = None
    repaired = False
    provision = False
    while True:
        try:
            if provision:
                warm_fn(model_name, local_files_only=False)
            else:
                # Hub captures HF_HUB_OFFLINE on import. Do not leave a cold
                # download stuck offline after the first local-only probe.
                with contextlib.suppress(ImportError):
                    import huggingface_hub.constants  # noqa: F401
            with _offline_env():
                warm_fn(model_name, local_files_only=True)
            return
        except ModelPrewarmTimeout:
            # Deadline abort: the abandoned warm thread may still be writing this cache, so the
            # corruption check below would flag the in-flight download and the quarantine would
            # move a directory with live open handles. Propagate to main's handler; process exit
            # reaps the daemon worker.
            raise
        except Exception as exc:
            failure = exc

        corruption_reason = None
        denied = _access_error(failure)
        if denied is not None:
            failure = denied
            break
        try:
            damage = _find_cache_damage(model_name)
            corruption_reason = damage.reason if damage else None
            if damage and not repaired:
                quarantined_to = _quarantine_model_cache(damage)
                repaired = True
                print(
                    f"Detected corrupted {model_kind} cache for {model_name}: {corruption_reason}",
                    flush=True,
                )
                print(f"Quarantined cache to {quarantined_to}; retrying once.", flush=True)
            elif provision:
                # A plain miss gets one download. Only proven corruption earns a repair.
                break
        except OSError as cache_error:
            failure = cache_error
            break
        provision = True

    raise ModelPrewarmError(
        _model_failure_message(
            model_name=model_name,
            model_kind=model_kind,
            action=action,
            exc=failure,
            root=root,
            corruption_reason=corruption_reason,
            quarantined_to=quarantined_to,
        )
    ) from failure


_SETUP_SELECTION_REASONS = frozenset({
    "qualified_pair", "declared_provider", "unsupported_model", "index_precision_mismatch",
    "provider_policy", "disabled", "unsupported_host", "discovery_contended", "discovery_backoff",
    "incompatible_profiles", "client_reloaded", "capabilities_unsupported", "discovery_unavailable",
    "provider_unavailable", "reranker_disabled", "selection_unknown",
})


def _report_setup_selection(workload: str, diagnostic: dict, resident) -> None:
    # Only public symbolic vocabulary, never exception text or discovery data.
    reason = diagnostic.get("reason")
    diagnostic.clear()
    diagnostic["reason"] = reason if isinstance(reason, str) and reason in _SETUP_SELECTION_REASONS else "selection_unknown"
    decision = "qualified service selected (selection only)" if resident is not None else "service not selected by this process"
    print(f"Setup {workload} selection: {diagnostic['reason']}; {decision}.", flush=True)


def _resident_setup_embedder(model_name: str, *, diagnostic=None):
    """Skip local preparation only for the same precision the indexer will use."""
    import inference_provider
    diagnostic = {} if diagnostic is None else diagnostic
    try:
        resident = inference_provider.select_embedder(model_name, diagnostic=diagnostic)
        if resident is not None and _load_indexer_module()._predicted_precision_class(model_name, []) != "full":
            diagnostic["reason"] = "index_precision_mismatch"
            resident = None
    except inference_provider.ProviderUnavailable:
        diagnostic["reason"] = "provider_unavailable"
        _report_setup_selection(f"embedding ({model_name})", diagnostic, None)
        raise ModelPrewarmError("Declared inference provider is unavailable or incompatible; check its configuration before retrying setup.") from None
    except Exception:
        diagnostic["reason"] = "selection_unknown"
        resident = None
    _report_setup_selection(f"embedding ({model_name})", diagnostic, resident)
    return resident


def _setup_semantic_work_is_current(
    root: Path, *, full: bool, rechunk: bool, content: str,
    include_tests: bool = False, include_generated: bool = False,
) -> bool:
    """A canonical current plan permits skipping preparation, never execution."""
    if full or rechunk:
        return False
    try:
        result = _load_indexer_module().build_index(
            root, content=content, include_tests=include_tests,
            include_generated=include_generated, dry_run=True,
        )
    except (Exception, SystemExit):
        # A failed assessment grants no exemption. Do not expose arbitrary
        # exception text; the normal guarded build owns the actionable failure.
        print("Semantic work assessment unavailable; retaining normal preparation.", flush=True)
        return False
    return isinstance(result, dict) and result.get("up_to_date") is True and not result.get("failed")


def _check_setup_precision(root: Path, model_name: str, resident, diagnostic: dict) -> None:
    """Refuse a known conversion; optional service absence is not incompatibility."""
    indexer = _load_indexer_module()
    index_dir = root / ".wavefoundry" / "index"
    reason = diagnostic.get("reason", "selection_unknown")
    if reason == "unsupported_model":
        recovery = "Choose a compatible local provider configuration for this unsupported service model."
    elif reason in {"provider_policy", "disabled", "index_precision_mismatch"}:
        recovery = "Check explicit provider controls and restore a compatible provider configuration."
    elif reason in {"incompatible_profiles", "capabilities_unsupported", "provider_unavailable"}:
        recovery = "Restore a service configuration compatible with this release, or explicitly choose a compatible local provider."
    elif reason == "selection_unknown":
        recovery = "The selection cause is unknown; check this process's service visibility or choose a compatible provider configuration."
    else:
        recovery = "Restore compatible service visibility for this process or explicitly choose a compatible provider configuration and retry."
    changes = indexer._implicit_precision_changes(index_dir)
    if changes:
        detail = "; ".join(f"{item['layer']}: recorded {item['recorded']}, requested {item['requested']}" for item in changes)
        raise ModelPrewarmError(
            (f"Implicit precision conversion refused before local preparation ({detail}; selection: {reason}). "
            f"{recovery} A deliberate `wf setup --full` "
            "is a separate rebuild choice. Existing published index retained.").replace('wf setup --full', _setup_command(root, '--full')))


def prewarm_models(*, include_code: bool, code_only: bool = False, precision_check=None, root: Path | None = None) -> None:
    models = _indexer_models(include_code, code_only=code_only)
    for model_name in models:
        diagnostic = {}
        resident = _resident_setup_embedder(model_name, diagnostic=diagnostic)
        if precision_check is not None:
            precision_check(model_name, resident, diagnostic)
        if resident is not None:
            print(f"Using qualified service for semantic model: {model_name}", flush=True)
            continue
        print(f"Prewarming semantic model cache: {model_name}", flush=True)
        _prewarm_required_model(
            model_name,
            model_kind="embedding",
            action="semantic index setup",
            warm_fn=_warm_model,
            root=root,
        )
        print(f"Verified offline semantic model cache: {model_name}", flush=True)

    # Wave 1p52p: the reranker (Xenova export via accel_embedder) is prewarmed in _prewarm_gpu_accel,
    # NOT here — it is no longer a fastembed model to download/verify. It runs on either hardware
    # (GPU FP16 / CPU INT8); search degrades to vector order only when reranking is explicitly disabled.


def _prewarm_gpu_accel(models: list[str], *, precision_check=None) -> list[tuple[str, str]]:
    """Wave 1p517 (extended 1p935): build each model's static-shape ONNX session once at setup —
    downloads + caches the clean ONNX (offline-ready) and pays the ONNX Runtime compile here (GPU
    CoreML sessions cache via ``ModelCacheDirectory``), so the first index build doesn't. On a GPU
    machine this prewarms the FP16 GPU path; on a CPU-bound machine it prewarms the INT8 CPU path
    (wave 1p935) instead of no-op'ing. No-op only without ``onnx``/``accel_embedder``.

    Wave 1zu53: returns the ``(workload, model)`` pairs whose isolated CoreML probe failed, read
    from ``accel_embedder._coreml_static_probe_cache`` (the only failure signal: the make_*
    builders swallow it, and a CPU provider alone is also the normal INT8 path without a GPU).
    """
    import inference_provider
    # Match initial provisioning and the indexer's precision decision before
    # skipping native construction for each individual workload.
    resident_models = set()
    for model in models:
        diagnostic = {}
        resident = _resident_setup_embedder(model, diagnostic=diagnostic)
        if precision_check is not None:
            precision_check(model, resident, diagnostic)
        if resident is not None:
            resident_models.add(model)
    diagnostic = {}
    try:
        resident_reranker = inference_provider.select_reranker(_indexer_reranker_model(), diagnostic=diagnostic)
    except inference_provider.ProviderUnavailable:
        diagnostic["reason"] = "provider_unavailable"
        _report_setup_selection("reranking", diagnostic, None)
        raise ModelPrewarmError("Declared reranking provider is unavailable or incompatible; check its configuration before retrying setup.") from None
    except Exception:
        diagnostic["reason"] = "selection_unknown"
        resident_reranker = None
    _report_setup_selection("reranking", diagnostic, resident_reranker)
    if len(resident_models) == len(set(models)) and resident_reranker is not None:
        return []
    try:
        import accel_embedder
    except ImportError:
        return []
    providers = list(provider_policy.select_embedding_providers().providers)

    # Wave 1p52p: prewarm the cross-encoder reranker REGARDLESS of GPU — it runs FP16 on the GPU
    # (~350 ms) or INT8 on the CPU (~960 ms). Pays the download + compile once so the first server
    # query is fast. No-op when reranking is disabled (WAVEFOUNDRY_DISABLE_RERANKER).
    reranker_model = _indexer_reranker_model()
    try:
        reranker = resident_reranker or accel_embedder.make_reranker(reranker_model, providers)
        if reranker is not None:
            print(f"Prewarmed reranker ({reranker.provider}, compile cached): {reranker_model}", flush=True)
        else:
            print(f"Reranker not used for {reranker_model} (disabled or unbuildable)", flush=True)
    except Exception as exc:  # noqa: BLE001 - prewarm is best-effort
        print(f"Reranker prewarm skipped for {reranker_model}: {exc}", flush=True)

    # Wave 1p935: make_embedder now handles BOTH precision paths internally — FP16 on a GPU that
    # offloads this model's graph, else INT8 on the CPU EP when an INT8 clean-export source exists
    # — so this loop runs regardless of GPU availability (mirrors the reranker block above), not
    # gated behind a GPU-availability early return. make_embedder falls back to AVAILABLE GPU
    # providers if the selection lacks one, so we don't short-circuit on a (possibly flaky) decision
    # either — let it decide.
    for model_name in models:
        if model_name in resident_models:
            continue
        if model_name in json.loads(os.environ.get(provider_policy.SETUP_FULL_CPU_ENV, "[]")):
            # The bounded probe already ran the offline CPU graph. Building a
            # static CPU model here would prepare a different (INT8) graph.
            continue
        diagnostic = {}
        resident = _resident_setup_embedder(model_name, diagnostic=diagnostic)
        if precision_check is not None:
            precision_check(model_name, resident, diagnostic)
        if resident is not None:
            continue
        try:
            embedder = accel_embedder.make_embedder(model_name, providers)
        except Exception as exc:  # noqa: BLE001 - prewarm is best-effort
            print(f"Embedder prewarm skipped for {model_name}: {exc}", flush=True)
            continue
        if embedder is not None:
            kind = "CPU-INT8" if embedder.provider == "CPUExecutionProvider" else "GPU"
            cache_note = "compile cached" if kind == "GPU" else "INT8 graph cached"
            print(f"Prewarmed {kind} embedder ({embedder.provider}, {cache_note}): {model_name}", flush=True)
        else:
            print(f"Embedder not accelerated for {model_name} (no GPU offload, no INT8 source) — "
                  "fastembed path", flush=True)
    probes = getattr(accel_embedder, "_coreml_static_probe_cache", {})
    return [key for key in ((("reranker", reranker_model),) + tuple(("embedder", m) for m in models))
            if probes.get(key) is False]


def _spawn_background_semantic_build(root: Path, args: argparse.Namespace, content: str) -> None:
    """Spawn a detached background process to build one semantic index layer."""
    if content not in {"docs", "code"}:
        raise ValueError(f"unsupported background semantic content: {content}")
    # Wave 1p8pe: prefer the console-free tool-venv pythonw.exe on Windows so this detached background
    # build (log-file stdout/stderr) never flashes a console window; falls back to the tool-venv Python
    # (POSIX returns None). The :134 _tool_venv_python resolver stays unchanged (it feeds venv path-math
    # + the console-streaming pip install).
    interp = subprocess_util.windowless_pythonw() or str(_tool_venv_python())
    layer_flag = "--code-only" if content == "code" else "--docs-only"
    cmd = [interp, __file__, "--root", str(root), layer_flag]
    if args.full:
        cmd.append("--full")
    if args.rechunk:
        cmd.append("--rechunk")
    if content == "code" and args.include_tests:
        cmd.append("--include-tests")
    if content == "code" and args.include_generated:
        cmd.append("--include-generated")
    if args.verbose:
        cmd.append("--verbose")
    log_name = "project-background-build.log" if content == "code" else "project-background-docs-build.log"
    log_path = root / ".wavefoundry" / "logs" / log_name
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_file = open(log_path, "w", encoding="utf-8")  # noqa: SIM115
    try:
        # Wave 1p8gu: shared isolated Popen — keeps the log-file stdout/stderr while supplying detached
        # stdin + the detached/no-window Windows creationflags (no flashing console on Windows).
        # Wave 1p8gv: force UTF-8 stdio in the spawned child so its non-ASCII prints (e.g. `→`) never
        # raise UnicodeEncodeError on a cp1252 Windows console and silently fail the background build.
        child_env = {
            **os.environ,
            TIMESTAMP_LOGS_ENV: "1",
        }
        # A lifecycle-owned historical-memory receipt authorizes exactly the
        # foreground publication pass. Detached follow-up layers must never
        # inherit and consume that one-shot authorization after the lifecycle
        # command has checkpointed the run.
        proc = subprocess_util.isolated_popen(
            cmd,
            stdout=log_file,
            stderr=log_file,
            env=subprocess_util.utf8_child_env(child_env),
        )
    finally:
        log_file.close()
    pid_path = root / ".wavefoundry" / "index" / "background-build.pid"
    pid_path.write_text(str(proc.pid), encoding="utf-8", newline="\n")
    label = "Code" if content == "code" else "Docs"
    print(
        f"{label} index build started in background (PID {proc.pid}).\n"
        f"Progress: {log_path}\n"
        f"Foreground index layer is ready.",
        flush=True,
    )


def _spawn_background_code_build(root: Path, args: argparse.Namespace) -> None:
    """Spawn a detached background process to build the code index."""
    _spawn_background_semantic_build(root, args, "code")


def _spawn_background_docs_build(root: Path, args: argparse.Namespace) -> None:
    """Spawn a detached background process to build the docs index."""
    _spawn_background_semantic_build(root, args, "docs")


def _run_indexer(
    root: Path,
    full: bool,
    content: str,
    verbose: bool,
    include_tests: bool,
    include_generated: bool,
    rechunk: bool = False,
) -> None:
    # Wave 1p8pe: prefer the console-free tool-venv pythonw.exe on Windows for this foreground indexer
    # spawn (one-way PIPE — the parent reads its stdout, the child never prints to a console) so it does
    # not flash a window; falls back to the tool-venv Python (POSIX returns None).
    interp = subprocess_util.windowless_pythonw() or str(_tool_venv_python())
    cmd = [interp, str(SCRIPTS_DIR / "indexer.py"), "--root", str(root), "--content", content]
    if full:
        cmd.append("--full")
    if rechunk:  # Wave 1p4n4: re-chunk all + reuse embeddings by hash (no version change)
        cmd.append("--rechunk")
    if include_tests:
        cmd.append("--include-tests")
    if include_generated:
        cmd.append("--include-generated")
    # Change 2038p: no --project-include-prefix. The indexer reads docs/workflow-config.json
    # itself, exactly as every other launcher, so setup and incremental builds agree on the corpus
    # (a forwarded override made framework tests docs-eligible here and nowhere else).
    if verbose:
        cmd.append("--verbose")
    # indexer.py always timestamps its own output.  Stream line-by-line and write to the raw
    # underlying stream so the parent's _TimestampedWriter doesn't double-stamp.
    # Wave 1p8gv: force UTF-8 stdio in the child so its `→`/em-dash prints never raise on a cp1252
    # console; AND decode the captured pipe as UTF-8 (errors=replace) so non-ASCII child output is
    # readable on the parent side regardless of OS.
    child_env = subprocess_util.utf8_child_env()
    # Wave 1p8gu: foreground streaming Popen — the parent reads this child's piped stdout line-by-line,
    # so it must NOT detach. Pass the no-window flag (suppress the console flash on Windows) inline and
    # keep the explicit stdin=DEVNULL / PIPE wiring; isolated_popen's detach default is wrong here.
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        stdin=subprocess.DEVNULL,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
        env=child_env,
        creationflags=subprocess_util.no_window_creationflags(),
    )
    collected: list[str] = []
    assert proc.stdout is not None
    raw_out = getattr(sys.stdout, "_wrapped", sys.stdout)

    # Wave 1p9it: no-progress watchdog. A reader thread pushes each stdout line onto a queue; the main
    # loop waits up to `stall_timeout` for the next line. A bare `for line in proc.stdout:` would pin the
    # parent forever on a child that emits nothing and never exits (the ~4h stall-at-step-2.3 field
    # report). The stall window is RESET on every line, so a legit long large-repo build that keeps
    # emitting progress runs as long as it needs and only a genuinely silent/stalled child trips it. On
    # stall: terminate, escalate to kill, drain, and fail loud so the child is reaped (no orphan).
    stall_timeout = _setup_deadlines(root)["index_build_stall_timeout_seconds"]
    line_queue: queue.Queue = queue.Queue()

    def _pump() -> None:
        try:
            for line in proc.stdout:
                line_queue.put(line)
        finally:
            # Sentinel: stream reached EOF (child exited or was killed → pipe closed).
            line_queue.put(None)

    reader = threading.Thread(target=_pump, name="wavefoundry-indexer-reader", daemon=True)
    reader.start()
    while True:
        try:
            item = line_queue.get(timeout=stall_timeout)
        except queue.Empty:
            _terminate_and_reap(proc)
            reader.join(timeout=5)
            raise TimeoutError(
                f"Index build produced no output for {stall_timeout:g}s and was terminated as stalled. "
                "A hung index build is usually a resource problem — check free disk (the SQLite index "
                "and temp files), CPU load, and available memory/swap (embedding is memory-heavy; a "
                "low-RAM or paused/frozen host can stall it). Free resources and rerun "
                "`wf update-indexes`; raise `setup.index_build_stall_timeout_seconds` in "
                "docs/workflow-config.json if a legitimately slow host needs a longer stall window."
            )
        if item is None:
            break
        collected.append(item)
        raw_out.write(item)
        raw_out.flush()
    reader.join(timeout=5)
    try:
        # Bounded: a reader-thread failure is indistinguishable from EOF via the sentinel, so an
        # unbounded wait here could hang on a live silent child with nobody draining its pipe.
        proc.wait(timeout=stall_timeout)
    except subprocess.TimeoutExpired:
        _terminate_and_reap(proc)
        raise TimeoutError(
            f"Index build reached end-of-output but the child did not exit within {stall_timeout:g}s "
            "and was terminated as stalled. A hung index build is usually a resource problem — check "
            "free disk, CPU load, and available memory/swap, then rerun `wf update-indexes`; raise "
            "`setup.index_build_stall_timeout_seconds` in docs/workflow-config.json if a legitimately "
            "slow host needs a longer window."
        ) from None
    combined_output = "".join(collected)
    if "Another index build is already running" in combined_output or "lock file busy" in combined_output:
        index_dir = root / ".wavefoundry" / "index"
        lock_path = index_dir / "index-build.lock"
        detail = f"The existing build holds {lock_path}; wait for it to finish, then rerun `wf update-indexes` if you still need a refresh."
        try:
            spec = importlib.util.spec_from_file_location(
                "wavefoundry_indexer_for_setup_lock",
                SCRIPTS_DIR / "indexer.py",
            )
            if spec and spec.loader:
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)
                detail = mod.format_index_build_lock_conflict(index_dir, lock_path=lock_path)
        except Exception:
            pass
        print(f"Index update skipped: {detail}", file=sys.stderr)
        return
    if proc.returncode == 0:
        return

    if proc.returncode < 0:
        signal_number = -proc.returncode
        if signal_number == 9:  # SIGKILL — almost always the OS OOM-killer during embedding
            print(
                "Index build was OOM-KILLED (SIGKILL): the host ran out of memory during embedding. "
                "Remediation — lower the embedding footprint via docs/workflow-config.json "
                "(`indexing.code_embed_batch_size` / `docs_embed_batch_size`, default 32 — try 16/8), "
                "build layers sequentially (`--content docs` then `--content code`), or raise the host / "
                "WSL2 memory cap (`.wslconfig`).",
                file=sys.stderr,
            )
        else:
            print(f"Index build was killed by signal {signal_number}.", file=sys.stderr)
    raise subprocess.CalledProcessError(proc.returncode, cmd, output=combined_output)


def build_index(
    root: Path,
    full: bool,
    include_code: bool,
    verbose: bool,
    include_tests: bool = False,
    include_generated: bool = False,
    rechunk: bool = False,
    code_only: bool = False,
) -> None:
    if code_only:
        print("Building code semantic index...", flush=True)
        content = "code"
    elif include_code:
        print("Building docs and code semantic index (single indexer pass)...", flush=True)
        content = "all"
    else:
        print("Building docs/seed semantic index...", flush=True)
        content = "docs"
    _run_indexer(
        root,
        full=full,
        content=content,
        verbose=verbose,
        include_tests=include_tests,
        include_generated=include_generated,
        rechunk=rechunk,
    )
    # Wave 1p601: the codebase map is decoupled from the index build (it lives in
    # the indexed docs/references/ tree, so regenerating on every build would
    # create a write→reindex loop). No map regen here. The owners are create-mode
    # prepare-and-open/close, upgrade, forced index_build content="map", the direct
    # change-only CLI, and the resource's missing-file fallback. Ready-only/dry-run
    # lifecycle modes and reads of an existing map do not regenerate it.


# ---------------------------------------------------------------------------
# Wave 1p9it: Phase-1 setup child deadlines
# ---------------------------------------------------------------------------
#
# Every `wf setup` Phase-1 child (venv create, uv bootstrap, dependency install, in-process model warm,
# index-build subprocess) is bounded by a per-step deadline / no-progress watchdog so a single stalled
# child fails loud with stage-specific guidance instead of hanging setup indefinitely (the native-
# Windows field defect: a reboot-needed post-Phase-1 hang and a ~4h stall). Defaults are conservative,
# sized for slow-but-legit environments (corp proxy, low-RAM WSL2); every value is overridable via
# docs/workflow-config.json `setup.<key>`. INDEX_BUILD_STALL is a NO-PROGRESS window (reset on each
# output line), NOT a total cap — a legit long large-repo build that keeps emitting progress never
# trips, only a genuinely silent/stalled child does. stdlib threading/subprocess/queue only; no new dep.
SETUP_WORKFLOW_KEY = "setup"
VENV_CREATE_TIMEOUT_DEFAULT = 300.0          # local `python -m venv`
UV_BOOTSTRAP_TIMEOUT_DEFAULT = 600.0         # `pip install uv` (network)
DEP_INSTALL_TIMEOUT_DEFAULT = 1800.0         # full dependency resolve + download (network, large wheels)
MODEL_WARM_TIMEOUT_DEFAULT = 1800.0          # in-process model download + load (network)
INDEX_BUILD_STALL_TIMEOUT_DEFAULT = 1800.0   # no-progress window for the index-build child stdout stream
# Change 1p9p9: HF Hub SOCKET timeouts for the model warm — unlike the wall-clock deadlines above,
# these are per-request/no-progress read timeouts (a download that keeps making progress resets the
# download read timeout; it is not a total cap). Conservative (3x the HF library default of 10s) for
# slow-but-legit links, and sized well below MODEL_WARM_TIMEOUT_DEFAULT so a stalled socket fails
# in-thread BEFORE the wall-clock deadline abandons the warm thread.
HF_HUB_DOWNLOAD_TIMEOUT_DEFAULT = 30.0       # per-chunk download read timeout (socket-level)
HF_HUB_ETAG_TIMEOUT_DEFAULT = 30.0           # metadata/HEAD (etag) request timeout (socket-level)

_SETUP_DEADLINE_KEYS: dict[str, float] = {
    "venv_create_timeout_seconds": VENV_CREATE_TIMEOUT_DEFAULT,
    "uv_bootstrap_timeout_seconds": UV_BOOTSTRAP_TIMEOUT_DEFAULT,
    "dep_install_timeout_seconds": DEP_INSTALL_TIMEOUT_DEFAULT,
    "model_warm_timeout_seconds": MODEL_WARM_TIMEOUT_DEFAULT,
    "index_build_stall_timeout_seconds": INDEX_BUILD_STALL_TIMEOUT_DEFAULT,
    "hf_hub_download_timeout_seconds": HF_HUB_DOWNLOAD_TIMEOUT_DEFAULT,
    "hf_hub_etag_timeout_seconds": HF_HUB_ETAG_TIMEOUT_DEFAULT,
}

# Deadlines that run under the shared dependency-install lock are capped at twice their defaults, so a
# repository's workflow config cannot hold that per-user lock indefinitely (wave 1zicq).
_LOCK_HELD_DEADLINE_CAPS: dict[str, float] = {
    key: 2 * _SETUP_DEADLINE_KEYS[key]
    for key in ("venv_create_timeout_seconds", "uv_bootstrap_timeout_seconds", "dep_install_timeout_seconds")
}

# Set once per run by ``main`` from ``_setup_deadlines(root)`` before prewarm, then read by
# ``_warm_model`` when its ``deadline_seconds`` arg is left default. A module-level channel (rather than
# threading root through ``prewarm_models`` -> ``_prewarm_required_model`` -> ``warm_fn``) keeps the
# generic ``_prewarm_required_model`` warm_fn contract — ``(model_name, local_files_only)`` — unchanged.
_ACTIVE_MODEL_WARM_DEADLINE_SECONDS: float | None = None

# Change 1p9p9: per-run HF Hub socket-timeout values (config_key -> seconds), resolved once by ``main``
# from ``_setup_deadlines(root)`` alongside the model-warm deadline and read by
# ``_hf_hub_timeout_value`` when ``_warm_model`` enters ``_hf_hub_timeout_scope``. Same module-level
# channel rationale as ``_ACTIVE_MODEL_WARM_DEADLINE_SECONDS``. ``None`` (e.g. a direct unit-test
# call) falls back to the shipped defaults.
_ACTIVE_HF_HUB_SOCKET_TIMEOUTS: "dict[str, float] | None" = None


def _setup_deadlines(root: Path | None) -> dict[str, float]:
    """Resolve Phase-1 setup child deadlines (seconds) from ``docs/workflow-config.json`` ``setup.<key>``
    (wave 1p9it). Analogous to ``workflow_include_prefixes.read_project_include_prefixes``. Fail-safe: a missing file,
    malformed JSON, missing block/key, or a non-positive/non-finite/non-numeric value falls back to the shipped
    default for that key and never raises. A lock-held deadline above its cap
    (``_LOCK_HELD_DEADLINE_CAPS``) resolves to the cap. ``root=None`` (e.g. a direct unit-test call)
    yields all defaults."""
    resolved = dict(_SETUP_DEADLINE_KEYS)
    if root is None:
        return resolved
    try:
        raw = read_contained_bytes(root, root / "docs" / "workflow-config.json",
                                   max_bytes=DEFAULT_MAX_BYTES)
        data = json.loads(raw.decode("utf-8"))
        block = data.get(SETUP_WORKFLOW_KEY) if isinstance(data, dict) else None
        if isinstance(block, dict):
            for key in _SETUP_DEADLINE_KEYS:
                val = block.get(key)
                try:
                    if isinstance(val, (int, float)) and not isinstance(val, bool) and val > 0 and math.isfinite(val):
                        resolved[key] = min(float(val), _LOCK_HELD_DEADLINE_CAPS.get(key, float("inf")))
                except OverflowError:
                    # A JSON integer can exceed float range; retain only this key's default.
                    continue
    except Exception:
        pass
    return resolved


_MODEL_DOWNLOAD_ROOT = contextvars.ContextVar("wavefoundry_model_download_root", default=None)
_MODEL_DOWNLOAD_LOCK = threading.Lock()
_MODEL_DOWNLOAD_OWNERS: dict[tuple[str, str], object] = {}


class ModelDownloadDeadline(TimeoutError):
    """A required download timed out, or its previous native worker still owns the cache."""


@contextlib.contextmanager
def model_download_root(root):
    token = _MODEL_DOWNLOAD_ROOT.set(Path(root) if root is not None else None)
    try:
        yield
    finally:
        _MODEL_DOWNLOAD_ROOT.reset(token)


def _model_download_key(model_name, cache_dir):
    # Hub repository IDs are case-insensitive; absolute real paths merge cache aliases.
    return (os.path.normcase(os.path.realpath(cache_dir)), model_name.casefold())


def _release_model_download(key, owner):
    with _MODEL_DOWNLOAD_LOCK:
        if _MODEL_DOWNLOAD_OWNERS.get(key) is owner:
            del _MODEL_DOWNLOAD_OWNERS[key]


def download_with_deadline(attempt, model_name, cache_dir, *, root=None):
    """Bound one complete CA ladder. Only the worker may release its cache ownership.

    Native calls cannot be cancelled. Different-model workers can overlap process-global
    Hub/CA settings, as before; this is a same-model/cache writer guard, not isolation.
    """
    root = root if root is not None else _MODEL_DOWNLOAD_ROOT.get()
    settings = _setup_deadlines(root)
    deadline = settings["model_warm_timeout_seconds"]
    key = _model_download_key(model_name, cache_dir)
    owner = object()
    with _MODEL_DOWNLOAD_LOCK:
        if key in _MODEL_DOWNLOAD_OWNERS:
            raise ModelDownloadDeadline(f"Model {model_name!r} cache {cache_dir!s}: a previous download worker is still running; retry after it exits. Do not clear its cache while it is alive.")
        _MODEL_DOWNLOAD_OWNERS[key] = owner
    box = {}
    started = time.monotonic()
    def worker():
        try:
            with _hf_hub_timeout_scope(settings):
                ensure_ca_bundle_applied()
                box["result"] = retry_with_ca_bundle_ladder(attempt, model_name)
        except BaseException as exc:
            box["exc"] = exc
        finally:
            _release_model_download(key, owner)
    thread = threading.Thread(target=worker, name="wavefoundry-model-download-deadline", daemon=True)
    try:
        thread.start()
    except BaseException:
        _release_model_download(key, owner)
        raise
    # The configured duration can exceed the OS wait range. Every slice shares
    # the original monotonic budget; completing the worker ends the wait early.
    while thread.is_alive():
        remaining = deadline - (time.monotonic() - started)
        if remaining <= 0:
            break
        thread.join(min(remaining, threading.TIMEOUT_MAX))
    if thread.is_alive():
        raise ModelDownloadDeadline(f"Model {model_name!r} cache {cache_dir!s}: download exceeded {deadline:g}s deadline (elapsed {time.monotonic()-started:.3f}s). The native worker may still be running; do not clear the cache until it exits. Check network/proxy/TLS access, pre-download with HF_HUB_DISABLE_XET=1, or set HF_HUB_DISABLE_XET=0 to opt into Xet. Adjust setup.model_warm_timeout_seconds for a slow link.")
    if "exc" in box:
        raise box["exc"]
    return box.get("result")


def _run_in_process_with_deadline(fn, *, deadline_seconds: float, timeout_error: BaseException) -> None:
    """Run in-process ``fn()`` under a wall-clock deadline (wave 1p9it). Executes ``fn`` on a daemon
    worker thread joined in platform-representable slices sharing ``deadline_seconds``; if the thread is still alive at the deadline, raise
    ``timeout_error``. The daemon worker is then abandoned — a blocked native call (e.g. a hung fastembed
    TLS fetch) cannot be interrupted from outside, so the abort path fails loud and the process should be
    exited rather than resumed. On the within-deadline path this is behaviorally identical to calling
    ``fn()`` directly: any exception ``fn`` raised is re-raised here, preserving existing error semantics
    exactly."""
    box: dict[str, BaseException] = {}

    def _worker() -> None:
        try:
            fn()
        except BaseException as exc:  # noqa: BLE001 — surfaced on the joining thread
            box["exc"] = exc

    started = time.monotonic()
    worker = threading.Thread(target=_worker, name="wavefoundry-model-warm", daemon=True)
    worker.start()
    while worker.is_alive():
        remaining = deadline_seconds - (time.monotonic() - started)
        if remaining <= 0:
            break
        worker.join(min(remaining, threading.TIMEOUT_MAX))
    if worker.is_alive():
        raise timeout_error
    if "exc" in box:
        raise box["exc"]


def _terminate_and_reap(proc) -> None:
    """Terminate a stalled child, escalate to kill, and reap it so no orphan/zombie survives (wave
    1p9it). Best-effort at each step: ``terminate()``; if it does not exit within a short grace window,
    ``kill()``; then ``wait()`` to reap. A child that is already gone raises harmlessly and is ignored."""
    try:
        proc.terminate()
    except Exception:
        pass
    try:
        proc.wait(timeout=5)
        return
    except Exception:
        pass
    try:
        proc.kill()
    except Exception:
        pass
    try:
        proc.wait(timeout=5)
    except Exception:
        pass


def main(argv: list[str] | None = None) -> int:
    if os.environ.get(TIMESTAMP_LOGS_ENV) == "1":
        _enable_timestamped_stdio()
    args = parse_args(argv)
    root = Path(args.root).expanduser().resolve() if args.root else Path.cwd().resolve()
    with setup_request(sys.argv[1:] if argv is None else argv), _provider_scope():
        try:
            return _run_setup_index(root, args)
        except OSError as exc:
            if not _access_error(exc):
                raise
            print(_access_guidance("Setup", exc, root), file=sys.stderr)
            return 2


@contextlib.contextmanager
def _provider_scope():
    # Setup is also invoked in-process. Children inherit the selection, but
    # subsequent commands in this interpreter must make their own decision.
    keys = (provider_policy.SETUP_SELECTED_ENV, provider_policy.SETUP_FULL_CPU_ENV)
    previous = {key: os.environ.pop(key, None) for key in keys}
    try:
        yield
    finally:
        for key, value in previous.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


def _run_setup_index(root: Path, args: argparse.Namespace) -> int:
    if args.deps_only:
        # The outer setup calls us again for indexing. Leave model archives and
        # the cache untouched until then, including on a new machine.
        ensure_deps(root)
        _reexec_with_venv_if_needed()
        print("Done. Wavefoundry dependencies provisioned; indexes were not published.", flush=True)
        return 0
    import model_bundle
    model_bundle_path = args.model_bundle or (Path(os.environ["WAVEFOUNDRY_MODEL_BUNDLE"]) if os.environ.get("WAVEFOUNDRY_MODEL_BUNDLE") else None)
    bundle_search_dirs = (root, Path.home(), Path("~/.wavefoundry").expanduser(),
                          Path("~/.wavefoundry/dist").expanduser(), Path("~/Downloads").expanduser())
    if model_bundle_path is None:
        model_bundle_path = model_bundle.find_local_bundle(bundle_search_dirs)
    if model_bundle_path is not None:
        try:
            import runtime_lock
            materialized = model_bundle.materialize_source(
                model_bundle_path,
                expected_model_set_version=(args.model_bundle_model_set_version
                                            or os.environ.get("WAVEFOUNDRY_MODEL_BUNDLE_MODEL_SET_VERSION")
                                            or model_bundle.MODEL_SET_VERSION),
            )
        except runtime_lock.RuntimeLockBusy as exc:
            print(f"Model cache writer is busy ({exc}). Wait for setup to finish, then retry with "
                  f"{retry_command(root)}", file=sys.stderr)
            return 2
        except (OSError, zipfile.BadZipFile, RuntimeError, ValueError) as exc:
            if _access_error(exc):
                print(_access_guidance("Prepare model bundle", exc, root, model_bundle_path), file=sys.stderr)
            else:
                print(f"Cannot prepare model bundle {model_bundle_path}: {exc}. "
                      "Check the selected archive and model set before retrying.", file=sys.stderr)
            return 2
        print(f"Materialized model bundle {materialized['model_set_version']} ({materialized['published_components']} component(s) updated)", flush=True)
    else:
        hint = model_bundle.unused_bundle_hint(bundle_search_dirs)
        if hint:
            print(hint, flush=True)
        model_status = model_bundle.local_model_set_status()
        if model_status == "older":
            print(
                "A newer release-pinned model set is available, but this standard package carries no model bytes. "
                "Retaining the verified local cache; place the matching independently versioned wavefoundry-models "
                "asset in a standard distribution directory for the deterministic offline update path.",
                flush=True,
            )
        elif model_status == "unmanaged":
            print(
                "Existing model cache is not release-pinned, so its model version cannot be verified. "
                "Place the matching independently versioned wavefoundry-models asset in a standard distribution directory "
                "to adopt the declared model set.",
                flush=True,
            )
        elif model_status in {"mixed", "incompatible"}:
            print(
                "Managed model cache identity is mixed or incompatible; the semantic index will rebuild for the release policy. "
                "Use the matching independently versioned wavefoundry-models asset to repair the declared model set.",
                flush=True,
            )

        if model_status in {"older", "unmanaged", "mixed", "incompatible"}:
            print(model_bundle.manual_recovery_guidance(root=root), flush=True)

    print(f"Wavefoundry index setup: root={root}", flush=True)
    for ds in root.rglob(".DS_Store"):
        try:
            ds.unlink()
        except OSError:
            pass
    ensure_deps(root)
    _reexec_with_venv_if_needed()
    # Wave 1p9it: establish the in-process model-warm deadline for THIS run from workflow-config (the
    # default applies when unset). Read once here; `_warm_model` reads it when its `deadline_seconds`
    # arg is left default. This keeps the `prewarm_models`/`_prewarm_required_model` warm_fn contract
    # unchanged (see `_ACTIVE_MODEL_WARM_DEADLINE_SECONDS`). Change 1p9p9: the HF Hub socket timeouts
    # for the warm resolve from the same config block here (see `_ACTIVE_HF_HUB_SOCKET_TIMEOUTS`).
    global _ACTIVE_MODEL_WARM_DEADLINE_SECONDS, _ACTIVE_HF_HUB_SOCKET_TIMEOUTS
    _run_deadlines = _setup_deadlines(root)
    _ACTIVE_MODEL_WARM_DEADLINE_SECONDS = _run_deadlines["model_warm_timeout_seconds"]
    _ACTIVE_HF_HUB_SOCKET_TIMEOUTS = {
        config_key: _run_deadlines[config_key] for config_key in _HF_HUB_TIMEOUT_CONSTANTS.values()
    }
    if args.prewarm_only:
        # Storage recovery uses the canonical model provisioning path before
        # cutover; never open the legacy database or publish an index here.
        try:
            prewarm_models(include_code=True, root=root)
        except (ModelPrewarmError, ModelPrewarmTimeout) as exc:
            print(str(exc), file=sys.stderr, flush=True)
            return 1
        print("Done. Both semantic models are ready; indexes were not published.", flush=True)
        return 0
    # Informational only (change 2038p): the indexer resolves these prefixes itself on every launch.
    include_prefixes = workflow_include_prefixes.read_project_include_prefixes(root)
    docs_prefixes = include_prefixes[workflow_include_prefixes.DOCS_KEY]
    code_prefixes = include_prefixes[workflow_include_prefixes.CODE_KEY]
    if docs_prefixes or code_prefixes:
        print(
            "Workflow policy: project include-prefixes enabled "
            f"(docs={list(docs_prefixes)}, code={list(code_prefixes)})",
            flush=True,
        )
    if args.graph_only:
        try:
            _run_indexer(
                root,
                full=args.full,
                content="graph",
                verbose=args.verbose,
                include_tests=False,
                include_generated=False,
            )
        except TimeoutError as exc:
            # Stall watchdog abort: exit clean with the stage-named message, matching the
            # venv/deps/model-warm deadline convention (no raw traceback, exit code 2).
            print(str(exc), file=sys.stderr)
            return 2
        except subprocess.CalledProcessError as exc:
            print(
                f"index build failed (exit {exc.returncode}). See the build output above; "
                "rerun setup (or index_build) after fixing the cause.",
                file=sys.stderr,
            )
            return 2
        print("\nDone. Graph index rebuild complete.", flush=True)
        return 0

    if args.docs_only and args.code_only:
        print("ERROR: --docs-only and --code-only are mutually exclusive.", file=sys.stderr)
        return 2
    if args.background_docs and args.background_code:
        print("ERROR: --background-docs and --background-code cannot be combined; run separate commands for two detached layers.", file=sys.stderr)
        return 2
    if (args.docs_only or args.code_only) and (args.background_docs or args.background_code):
        print("ERROR: --docs-only/--code-only cannot be combined with background layer flags.", file=sys.stderr)
        return 2

    # Probe only disposable owned storage, before model work or index publication.
    # Graph-only and dependency-only paths above do not require semantic WAL storage.
    import sqlite_runtime
    import sqlite_storage_migration
    try:
        index_dir = sqlite_storage_migration._safe(root / ".wavefoundry" / "index")
        sqlite_runtime.preflight(index_dir)
    except (sqlite_runtime.RuntimeUnavailable, sqlite_runtime.StorageRecoveryRequired,
            sqlite_storage_migration.MigrationRequired) as exc:
        print(str(exc), file=sys.stderr)
        return 2

    background_code = args.background_code and not args.include_code
    background_docs = args.background_docs
    if background_code:
        # H1 (Phase 4b reliability): stamp THIS process's pid into the background-build marker BEFORE
        # the synchronous docs build, so a crash here (prewarm / docs build) leaves a dead-pid record —
        # `index_build_status` then reports `completed` (attempted-and-exited) instead of `none`
        # (never run), which is what masked the silent failure the JS/TS team hit. On success,
        # `_spawn_background_code_build` overwrites this with the detached code-build pid.
        try:
            _bg_pid = root / ".wavefoundry" / "index" / "background-build.pid"
            _bg_pid.parent.mkdir(parents=True, exist_ok=True)
            _bg_pid.write_text(str(os.getpid()), encoding="utf-8", newline="\n")
        except OSError:
            pass
    _code_only = args.code_only or background_docs
    _include_code = not background_code and not args.docs_only
    precision_check = (None if args.full else
                       lambda model, resident, diagnostic: _check_setup_precision(root, model, resident, diagnostic))
    assessment_content = ("all" if background_code or background_docs else
                          "code" if _code_only else "all" if _include_code else "docs")
    gpu_fallbacks = []
    if _setup_semantic_work_is_current(
        root, full=args.full, rechunk=args.rechunk, content=assessment_content,
        include_tests=args.include_tests, include_generated=args.include_generated,
    ):
        print("Requested semantic indexes are current; native embedding preparation skipped. "
              "Normal index validation continues.", flush=True)
    else:
        try:
            # Assess every requested semantic layer, including a detached layer,
            # before any model preparation. Later selections are checked again.
            if precision_check is not None:
                requested_models = _indexer_models(
                    include_code=_include_code or background_code, code_only=_code_only and not background_docs)
                for model in requested_models:
                    diagnostic = {}
                    resident = _resident_setup_embedder(model, diagnostic=diagnostic)
                    precision_check(model, resident, diagnostic)
            # Download/verify the models BEFORE the provider probe — the probe loads with
            # local_files_only and would transiently fail on a fresh/cleared cache (model absent),
            # silently dropping the whole build to CPU. Order: download → probe → GPU accel prewarm.
            prewarm_models(include_code=_include_code, code_only=_code_only, precision_check=precision_check, root=root)
            models = _indexer_models(include_code=_include_code, code_only=_code_only)
            local_models = []
            for model in models:
                diagnostic = {}
                resident = _resident_setup_embedder(model, diagnostic=diagnostic)
                if precision_check is not None:
                    precision_check(model, resident, diagnostic)
                if resident is None:
                    local_models.append(model)
            if local_models:
                # Probe only a model whose current selection requires local work.
                _select_local_models(root, local_models, full=args.full)
            else:
                print("Embedding preparation: qualified service covers the requested models; "
                      "local embedding provider probe skipped (selection only).", flush=True)
            with model_download_root(root):
                gpu_fallbacks = _prewarm_gpu_accel(models, precision_check=precision_check)
        except ModelPrewarmError as exc:
            print(str(exc), file=sys.stderr)
            return 2
    if model_bundle_path is None and model_status != "current" and model_bundle.attest_online_cache():
        print("Verified downloaded model cache matches the declared model set.", flush=True)
    try:
        build_index(
            root,
            full=args.full,
            rechunk=args.rechunk,
            include_code=_include_code,
            verbose=args.verbose,
            include_tests=args.include_tests,
            include_generated=args.include_generated,
            code_only=_code_only,
        )
    except TimeoutError as exc:
        # Stall watchdog abort: exit clean with the stage-named message, matching the
        # venv/deps/model-warm deadline convention (no raw traceback, exit code 2).
        print(str(exc), file=sys.stderr)
        return 2
    except subprocess.CalledProcessError as exc:
        # A non-zero subprocess result includes preflight refusals that retain
        # a completed epoch; do not infer reader state from the exit code.
        if os.environ.get(provider_policy.SETUP_FULL_CPU_ENV):
            print("Full-precision CPU update failed. Check the build output above. "
                  f"Once writers are idle, retry with {retry_command(root)}", file=sys.stderr)
            return 2
        print(
            f"index build failed (exit {exc.returncode}). See the build output above; "
            "rerun setup (or index_build) after fixing the cause.",
            file=sys.stderr,
        )
        return 2
    # Wave 1p9aj: reclaim any accumulated table bloat now that the synchronous build has released the
    # build lock and before the background code build (if any) is spawned — so it never races a build.
    _optimize_after_build(root)
    if background_code:
        _spawn_background_code_build(root, args)
    if background_docs:
        _spawn_background_docs_build(root, args)
    # Wave 1zu53: name a GPU fallback at the end, not only in a mid-run WARNING. Anything but a
    # list (a test double, None) counts as no fallbacks.
    for workload, model_name in gpu_fallbacks if isinstance(gpu_fallbacks, list) else []:
        print(
            (f"GPU acceleration NOT used for the {workload} ({model_name}): its isolated CoreML probe "
            "failed (see the WARNING above), so it runs on the CPU. Indexing and search still work; "
            "diagnose with `wf setup --check-gpu`.").replace('wf setup --check-gpu', _setup_command(root, '--check-gpu')),
            flush=True,
        )
    print(
        f"\nDone. Project index update complete.\n"
        f"MCP handoff: restart your AI agent so the Wavefoundry MCP server attaches "
        f"(the committed config launches `python .wavefoundry/framework/scripts/server.py`).",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
