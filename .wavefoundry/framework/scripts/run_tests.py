#!/usr/bin/env python3
"""Run Wavefoundry framework unit tests without writing __pycache__ under scripts/.

Test cache
----------
After a successful run, the result is recorded in
``.wavefoundry/framework/test-cache.json`` (gitignored, excluded from the
distribution zip).  Subsequent invocations hash all test-relevant files under
the framework directory and compare to the stored hash.  If the hash matches
the last green run, the suite is skipped and the cached count is reported.

    python3 run_tests.py              # skip if nothing has changed
    python3 run_tests.py --no-cache   # force a full run regardless
    python3 run_tests.py --help       # every option

The hash covers every file under ``.wavefoundry/framework/`` except packaging
artifacts (``VERSION``, ``MANIFEST``), the cache file itself, and the binary
index directory.  This includes all Python scripts, seed documents, dashboard
assets, and any test fixture files — anything that could change a test result.

Parallel execution
------------------
Each test file runs in its own subprocess.  Up to 6 files run concurrently
(capped below cpu_count to leave headroom for subprocess-heavy test files).
Each file's ok/FAIL status line prints as that file completes; the full output
of failing files is buffered and printed file-by-file after all workers finish so
that output lines are never interleaved. Full runs start the guard files
(``GUARD_TEST_FILES``) first, so a guard failure's status line appears early.
"""

from __future__ import annotations

import concurrent.futures
import contextlib
import datetime
import difflib
import hashlib
import json
import math
import os
import re
import stat
import subprocess
import sys
import time
import uuid
from pathlib import Path
from typing import NamedTuple

sys.dont_write_bytecode = True

# Suppress dashboard browser open for the entire test suite (see dashboard_lib).
os.environ.setdefault("WAVEFOUNDRY_SUPPRESS_DASHBOARD_BROWSER", "1")

_SCRIPT_DIR = Path(__file__).resolve().parent
_TESTS_DIR = _SCRIPT_DIR / "tests"
# Wave 24buu (24ax3): a per-run directory that is never created; see _run_file.
_NO_HOST_POLICY = Path(os.path.realpath(os.sep)) / f"wavefoundry-tests-no-host-policy-{uuid.uuid4().hex}"
_HOST_POLICY_ISOLATION = {
    "CLAUDE_CONFIG_DIR": str(_NO_HOST_POLICY / "claude"),
    "CODEX_HOME": str(_NO_HOST_POLICY / "codex"),
    "WAVEFOUNDRY_MANAGED_SETTINGS_PATH": str(_NO_HOST_POLICY / "managed-settings.json"),
}
_FRAMEWORK_DIR = _SCRIPT_DIR.parent
_CACHE_FILE = _FRAMEWORK_DIR / "test-cache.json"
_LOCK_FILE = _FRAMEWORK_DIR / "test-run.lock"
# Wave 1z8ox (1z8ov): the repository the standing repository-state guard
# snapshots, the edit-gate file it always includes, and the only paths it
# excludes (the receipt and lock this runner writes itself, and the disposable work area).
_REPO_ROOT = _FRAMEWORK_DIR.parent.parent
_GUARD_OVERRIDES_REL = ".wavefoundry/guard-overrides.json"
_REPO_GUARD_EXCLUDE = frozenset({
    ".wavefoundry/framework/test-cache.json",
    ".wavefoundry/framework/test-run.lock",
})
# Change 23nqu: the documentation root, the same literal the reconcile path
# uses. A change under it during a run is tolerated (listed in the output and
# the receipt) unless it lands in a wave that was open when the run started or
# in one of these policy files, which set review, gate, attribution and scan
# behaviour. The producers own no shared constant this module can import
# cheaply; a test pins each path to its producer.
_DOCS_ROOT_REL = "docs"
_POLICY_FILES = frozenset({
    "docs/workflow-config.json",
    "docs/repo-profile.json",
    "docs/contributors.json",
    "docs/scan-rules.toml",
    "docs/reconcile-dispositions.json",
})
# The receipt's informational list of tolerated paths is bounded.
_TOLERATED_RECEIPT_MAX_PATHS = 200
_TOLERATED_HEADING = (
    "FILES CHANGED DURING THE TEST RUN AND TOLERATED: these paths under docs/ "
    "changed during the run; they are outside the waves open at its start and "
    "the policy files, so the run was not refused for them. A write here that "
    "bypasses the in-worker guard (a child process started without it, a shell "
    "or git command, a native write) is not caught by the end-of-run comparison:"
)
_LAST_TOLERATED_CHANGES: "list[str]" = []
_LAST_TOLERANCE_OFF_REASON = ""

# Wave 1p9j0: msvcrt.locking (native Windows) is mandatory byte-range, so the run lock is taken on
# a SENTINEL byte at this high fixed offset — NOT byte 0 — so the same-handle pid write/truncate at
# byte 0 below is not blocked, mirroring dashboard_lib.py's sentinel-offset rationale.
_LOCK_BYTE_OFFSET = 1 << 30  # 1 GiB — well beyond the short pid line written at byte 0

# Wave 1t72b (1t727): defense-in-depth exclusion against the background project
# indexer. A bounded reproduction effort (isolated x3, full suite vs live code
# rebuild, six parallel runs vs rebuild) could NOT reproduce the test_indexer
# interference on demand, so the suite waits for a running index build rather
# than racing it. Bounded: on timeout the run fails with a diagnostic naming
# the holder instead of starting a contended run.
_INDEX_BUILD_WAIT_SECONDS = 600
_INDEX_BUILD_POLL_SECONDS = 2.0
_INDEX_BUILD_PROBE = None  # test seam; defaults to indexer._index_build_lock_held


def _probe_index_build_lock() -> "tuple[bool, object]":
    """One non-destructive probe of the project index-build lock."""
    index_dir = _FRAMEWORK_DIR.parent / "index"
    probe = _INDEX_BUILD_PROBE
    if probe is None:
        try:
            import indexer as _indexer
            probe = _indexer._index_build_lock_held
        except Exception:
            return (False, None)
    try:
        held, holder = probe(index_dir)
    except Exception:
        return (False, None)
    return (bool(held), holder)


def _wait_for_index_build() -> "str | None":
    """Wait (bounded) for a running project index build; None means proceed."""
    index_dir = _FRAMEWORK_DIR.parent / "index"
    probe = _INDEX_BUILD_PROBE
    if probe is None:
        try:
            import indexer as _indexer
            probe = _indexer._index_build_lock_held
        except Exception:
            return None  # best-effort: never let the guard break the runner
    deadline = time.monotonic() + _INDEX_BUILD_WAIT_SECONDS
    announced = False
    while True:
        try:
            held, holder_pid = probe(index_dir)
        except Exception:
            return None
        if not held:  # False or undetermined (None): proceed
            return None
        if not announced:
            print(
                "run_tests: waiting for the running project index build to "
                f"finish (holder pid {holder_pid or 'unknown'}) …"
            )
            announced = True
        if time.monotonic() >= deadline:
            return (
                "run_tests: a project index build is still running after "
                f"{_INDEX_BUILD_WAIT_SECONDS}s (holder pid {holder_pid or 'unknown'}, "
                f"lock {index_dir / 'index-build.lock'}); refusing to start a "
                "contended run. Re-run once the build finishes."
            )
        time.sleep(_INDEX_BUILD_POLL_SECONDS)

# Ensure scripts/ is on sys.path explicitly — tests/__init__.py handles this
# for individual-file runs; repeat it here so run_tests.py is self-contained
# and does not rely on Python's implicit entry-point path insertion.
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

import subprocess_util  # UTF-8 child env for worker spawns (wave 1p9j0)
import venv_bootstrap  # the single venv resolver (wave 1p7pl)

# Activate the shared tool venv IN-PROCESS before any heavy work (wave 1p7pl/1p802 AC-3): every
# direct-launch entry self-bootstraps so a bare `python run_tests.py` runs the suite with the venv
# packages. No-op when already in the venv or when it does not exist yet (fresh bootstrap).
venv_bootstrap.activate_tool_venv()


# Files and directories under _FRAMEWORK_DIR excluded from the cache hash.
# These are packaging artifacts, runtime state, or generated bytecode — changes
# to them do not affect test outcomes.
_HASH_EXCLUDE_NAMES = {"VERSION", "MANIFEST", "test-cache.json", "test-run.lock"}
_HASH_EXCLUDE_DIRS = {"index", "__pycache__", ".pytest_cache"}

# Per-file worker timeout (seconds). Also the upper validity bound for
# advisory ``durations_s`` values (Requirement 3 of 1tm6d).
_FILE_TIMEOUT_SECONDS = 600

# Benchmark-only schedule-control modes (Requirement 4 of 1tm6d).
_SCHEDULE_MODES = ("bootstrap", "alphabetical", "timing")

# Wave 24jwg (change 24jwe): guard files assert a source-wide invariant and finish
# in seconds. `--guards` runs exactly these (focused, no receipt); full runs start
# them first. Behaviour suites whose names contain "guard" do not belong here, and
# test_line_ending_census.py (about a minute) is left to the full run.
GUARD_TEST_FILES = (
    "test_mcp_tool_registry.py",           # pinned handler digests (register-surface fixture)
    "test_venv_bootstrap.py",              # single-reader scans (tool-venv override, venv layout)
    "test_events_only_residue_census.py",  # events-only deletion census
    "test_graph_call_census.py",           # graph call-site census
    "test_label_reader_census.py",         # label reader census
    "test_profile_literal_census.py",      # literal-path census over the framework tests
    "test_record_layout_census.py",        # record-layout census
    "test_vocabulary_census.py",           # vocabulary census
    "test_child_spawn_bytecode_guard.py",  # test children run with -B
)


def _guard_first(order: "list[Path]") -> "list[Path]":
    """Production full-run order: existing guard files first (in GUARD_TEST_FILES
    order), then every other file in its previous order. A missing guard name is
    skipped here so a renamed guard never blocks the run that writes the receipt."""
    by_name = {p.name: p for p in order}
    guards = [by_name[name] for name in GUARD_TEST_FILES if name in by_name]
    guard_names = {p.name for p in guards}
    return guards + [p for p in order if p.name not in guard_names]

# Change 1zyv1: the project bytecode cache (``bytecode_cache``). ``main()`` sets
# the prefix this run hands its workers, warm-up and profile child; it stays
# ``None`` when the cache was refused or the layout is absent, and importing this
# module never sets it (the close gate borrows the runner in-process).
_BYTECODE_PREFIX_ENV = "PYTHONPYCACHEPREFIX"
_BYTECODE_CHILD_ENV = "WAVEFOUNDRY_TEST_RUNNER_CHILD"
_BYTECODE_PREFIX: "str | None" = None
_QUALIFICATION_REQUESTED = False
_RECONCILIATION_CAPTURE = False
_LAST_EXECUTION_EVIDENCE = None
_RECONCILIATION_DOC_BYTES = 256 * 1024
_RECONCILIATION_TOTAL_BYTES = 32 * 1024 * 1024
_RECONCILIATION_REMAINING_BYTES = _RECONCILIATION_TOTAL_BYTES
_RECONCILIATION_MAX_PATHS = 20000
_BYTECODE_WARM_TIMEOUT_SECONDS = 900
# Whether the warm-up also compiles each interpreter's stdlib, purelib and
# platlib. A prefix makes Python ignore the installation's own ``__pycache__``,
# so ordinary writable runs may warm their imported installation modules;
# read-only workers do not consume this prefix. Fixture runners may skip warming.
_BYTECODE_WARM_INSTALLATION = True
# Compiles the framework scripts directory (argv[1]) and, when argv[2] is "1",
# the interpreter's stdlib (minus test and GUI packages), purelib and platlib,
# into the prefix named by PYTHONPYCACHEPREFIX.
_BYTECODE_WARM_CODE = (
    "import compileall, os, re, sys, sysconfig\n"
    "targets = [(sys.argv[1], None)]\n"
    "if sys.argv[2] == '1':\n"
    "    paths = sysconfig.get_paths()\n"
    "    std = paths.get('stdlib') or ''\n"
    "    skip = re.compile(re.escape(os.path.join(std, '')) + "
    "r'(?:test|idlelib|turtledemo|tkinter|site-packages)[\\\\/]')\n"
    "    targets += [(std, skip), (paths.get('purelib'), None), (paths.get('platlib'), None)]\n"
    "seen = set()\n"
    "for path, rx in targets:\n"
    "    if not path or path in seen or not os.path.isdir(path):\n"
    "        continue\n"
    "    seen.add(path)\n"
    "    compileall.compile_dir(path, quiet=2, rx=rx, workers=0)\n"
)

_USAGE = """usage: run_tests.py [--no-cache | [--guards] --file NAME ... | --profile NAME [--guards] [--file NAME ...]
                    | --qualify-profile NAME --qualification-report PATH
                    | --schedule-control MODE --timings-file PATH]
                    [--qualification-report PATH]

Run the framework test suite, one subprocess per test file.

  (no option)               full run; skipped when the last green receipt
                            matches the framework tree, and a green run
                            writes the receipt (test-cache.json); refused
                            (exit 2) while WAVEFOUNDRY_TEST_PROFILE is set
  --no-cache                full run even when the receipt is current
  --file NAME               focused run of one discovered test_*.py file
                            (repeatable); writes no receipt and is not
                            delivery evidence
  --guards                  focused run of the guard files (GUARD_TEST_FILES:
                            pins, scans, censuses; seconds); combines with
                            --file as a deduplicated union, guards first;
                            writes no receipt and is not delivery evidence
  --profile NAME            second-profile run (change 1zim1): copy the
                            git-tracked and untracked non-ignored files into a
                            temporary git repository, apply the profile asset
                            tests/fixtures/profiles/NAME.json to its
                            vocabulary_profile.py, record_paths.py and
                            mcp_tool_extensions.py, write
                            the configured waves-root README, and run the
                            suite there as a focused run (all files, or the
                            --file selection) with WAVEFOUNDRY_TEST_PROFILE=NAME
                            set for the copy, so its guards expect the
                            profile. Reports a per-file result,
                            never writes this tree's receipt, and is not
                            delivery evidence. On demand and at release.
  --schedule-control MODE   benchmark-only run (bootstrap|alphabetical|timing);
                            needs --timings-file PATH
  --qualify-profile NAME    release compatibility scope from the reviewed
                            inventory, falling back to the full profile on
                            uncertainty; requires --qualification-report;
                            never writes this tree's receipt
  --qualification-report PATH
                            export bounded exact execution detail under
                            .wavefoundry/cache/qualification/; profiles export
                            before cleanup; cache hits reuse matching detail
                            or report unavailable. Successful complete default
                            runs retain last-default.json automatically.
                            Never receipt authority.
  --help                    show this message
  --reconcile REPORT        inspect a preserved guard-refused complete run;
                            no workers or bytecode warming
                            The token binds inspected inputs; it proves neither
                            operator identity nor authorization.
  --accept TOKEN --operator-reviewed TEXT
                            accept the inspected exact differences on the
                            operator's explicit editorial-review instruction;
                            requires --reconcile; never waives failed tests
"""


def _hash_inputs() -> str:
    """Return a SHA-256 digest of all test-relevant files under the framework directory.

    Covers Python scripts, seed documents, dashboard assets, and any other
    fixture files that could change a test result.  Excludes packaging
    artifacts (VERSION, MANIFEST), the cache file itself, and the binary
    index directory.

    Both relative paths and file contents are hashed so renames, additions,
    deletions, and edits all produce a different digest.
    """
    h = hashlib.sha256()
    for path in sorted(_FRAMEWORK_DIR.rglob("*")):
        if path.is_dir():
            continue
        rel = path.relative_to(_FRAMEWORK_DIR)
        # Any component match (wave 1tmtx): a NESTED scripts/__pycache__/*.pyc
        # (created by an external import of run_tests before its
        # dont_write_bytecode takes effect) slipped past the old parts[0]
        # check and, together with the per-run test-run.lock pid write, made
        # the digest unstable across runs — found when it invalidated the
        # schedule-control comparison.
        if any(part in _HASH_EXCLUDE_DIRS for part in rel.parts[:-1]):
            continue
        if rel.name in _HASH_EXCLUDE_NAMES:
            continue
        h.update(rel.as_posix().encode())
        h.update(path.read_bytes())
    return h.hexdigest()


def _read_cache() -> dict | None:
    """Read and parse the test cache file, returning None on any error."""
    try:
        return json.loads(_CACHE_FILE.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None


def _write_cache(inputs_hash: str, test_count: int,
                 durations: dict[str, float] | None = None, *, execution=None) -> None:
    """Write a successful test cache entry atomically.  Silent on failure (non-fatal).

    ``durations`` (wave 1tmtx): optional advisory per-file elapsed seconds,
    persisted as ``durations_s`` beside the last-green fields. Values are
    clamped to the per-file timeout so a written entry is always valid under
    the reader's schema. Advisory only — never skip authority.
    """
    data = {
        "inputs_hash": inputs_hash,
        "ran_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "test_count": test_count,
        "result": "ok",
    }
    if execution is not None:
        data.update(execution)
    if durations:
        data["durations_s"] = {
            name: round(min(float(seconds), float(_FILE_TIMEOUT_SECONDS)), 3)
            for name, seconds in sorted(durations.items())
        }
    try:
        tmp = _CACHE_FILE.with_name(_CACHE_FILE.name + ".tmp")
        tmp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8", newline="\n")
        os.replace(tmp, _CACHE_FILE)
    except Exception:  # noqa: BLE001
        pass  # cache write failure is non-fatal


def _clean_pycache() -> None:
    """Remove all __pycache__ directories under the framework directory.

    Called immediately before running the test suite to ensure no stale
    bytecode affects test behaviour.  Silent on any I/O error.
    """
    import shutil
    for pycache in _FRAMEWORK_DIR.rglob("__pycache__"):
        if pycache.is_dir():
            try:
                shutil.rmtree(pycache)
            except Exception:  # noqa: BLE001
                pass


def framework_bytecode_paths(framework_dir: Path | None = None) -> list[str]:
    """Change 22qoy: ``__pycache__`` directories and ``.pyc`` files under the framework.

    Framework bytecode belongs only in ``.wavefoundry/cache/pycache/`` (changes
    ``1zyv1``, ``206fi``), so anything found here was written beside the sources.
    Links are not followed. Returns sorted paths relative to the framework
    directory; empty when clean.
    """
    base = framework_dir or _FRAMEWORK_DIR
    found: list[str] = []
    for dirpath, dirnames, filenames in os.walk(base):
        for name in dirnames:
            if name == "__pycache__":
                found.append(os.path.relpath(os.path.join(dirpath, name), base))
        for name in filenames:
            if name.endswith((".pyc", ".pyo")) and os.path.basename(dirpath) != "__pycache__":
                found.append(os.path.relpath(os.path.join(dirpath, name), base))
    return sorted(Path(p).as_posix() for p in found)


def _framework_bytecode_failure(framework_dir: Path | None = None) -> str | None:
    """The census failure message when bytecode exists beside the framework sources."""
    paths = framework_bytecode_paths(framework_dir)
    if not paths:
        return None
    shown = paths[:20]
    more = f"\n  ... and {len(paths) - len(shown)} more" if len(paths) > len(shown) else ""
    return (
        "FRAMEWORK BYTECODE BESIDE THE SOURCES (change 22qoy): a process wrote Python "
        f"bytecode under {framework_dir or _FRAMEWORK_DIR} instead of .wavefoundry/cache/pycache:\n  "
        + "\n  ".join(shown) + more
        + "\nFind the entry point that imports a framework module before its bytecode guard."
    )


def stray_artifact_paths(scripts_dir: Path | None = None) -> list[str]:
    """Wave 1t3ek (1t231): paths of stray state artifacts a test run created.

    A test that writes durable state relative to cwd (instead of its fixture
    root) lands a nested ``.wavefoundry`` directory under the scripts
    directory. Returns repo-style relative paths; empty when clean.
    """
    base = (scripts_dir or _SCRIPT_DIR) / ".wavefoundry"
    if not base.exists():
        return []
    if base.is_file():
        return [base.name]
    return sorted(
        str(p.relative_to(base.parent)) for p in base.rglob("*") if p.is_file()
    ) or [base.name]


# Wave 1z8ox (1z8ov, delivery finding DEL-F1): regions of a wave record the
# framework rewrites on its own while tests run. MCP calls record context
# usage, and the Claude Stop hook and the MCP quiet-period monitor publish it by
# rewriting the open wave record (context_efficiency.replace_checkpoint_block,
# then exploration_avoided.replace_checkpoint_block). Each entry is (optional
# heading, begin marker, end marker); the state comments sit inside the
# markers. Pinned against the owning modules' constants by
# tests/test_run_tests_repo_guard.py, so run_tests never imports them.
_PROJECTED_WAVE_REGIONS = (
    ("## Context Efficiency",
     "<!-- wave:context-efficiency begin -->",
     "<!-- wave:context-efficiency end -->"),
    ("## Estimated Exploration Avoided",
     "<!-- wave:exploration-avoided begin -->",
     "<!-- wave:exploration-avoided end -->"),
)
# Legacy marker names the context-efficiency projection canonicalizes in the
# whole record (context_efficiency._LEGACY_CONTEXT_EFFICIENCY_MARKERS).
_LEGACY_PROJECTION_MARKERS = (
    ("<!-- wavefoundry:context-efficiency begin -->", "<!-- wave:context-efficiency begin -->"),
    ("<!-- wavefoundry:context-efficiency end -->", "<!-- wave:context-efficiency end -->"),
    ("<!-- wavefoundry:context-efficiency-state ", "<!-- wave:context-efficiency-state "),
    ("<!-- wavefoundry:context-efficiency-carrier begin -->", "<!-- wave:context-efficiency-carrier begin -->"),
    ("<!-- wavefoundry:context-efficiency-carrier end -->", "<!-- wave:context-efficiency-carrier end -->"),
)
_PROJECTED_REGION_PATTERNS = tuple(
    re.compile(
        r"(?:" + re.escape(heading) + r"[ \t]*\r?\n\s*)?"
        + re.escape(begin) + r".*?" + re.escape(end),
        re.S,
    )
    for heading, begin, end in _PROJECTED_WAVE_REGIONS
)
_REGION_SEAM = "\x00"
_GIT_LISTING_TIMEOUT_SECONDS = 60
# Why the most recent repo_state_snapshot returned None (stated to the operator).
_repo_state_unavailable_reason = ""


def _run_tree_kill(cmd, **kwargs):
    """Run ``cmd`` so a timeout ends its whole process tree (wave 1z8ox, 1z8ow).

    The helper is resolved at call time: an upgrade runner may have an older
    ``subprocess_util`` loaded that lacks ``run_with_tree_kill``, so fall back
    to ``isolated_run``. Raises ``AttributeError`` when neither exists.
    """
    run = getattr(subprocess_util, "run_with_tree_kill", None) or subprocess_util.isolated_run
    return run(cmd, **kwargs)


def _wave_record_matcher(root: Path) -> "tuple[str, str] | None":
    """(waves-root prefix, record file name) for ``root``, or ``None``.

    Both come from the stdlib-only layout modules (``record_paths``,
    ``vocabulary_profile``). When they cannot be imported there is no matcher:
    no file is treated as a wave record, so the projection tolerance is off and
    the guard stays strict rather than guessing a layout.
    """
    try:
        import record_paths as _record_paths
        import vocabulary_profile as _vocabulary_profile
        waves_rel = _record_paths.unvalidated_record_roots(root).waves_rel
        record_name = _vocabulary_profile.RECORD_FILENAME
        if waves_rel and isinstance(record_name, str) and record_name:
            return waves_rel.rstrip("/") + "/", record_name
    except Exception:  # noqa: BLE001
        pass
    return None


def _is_wave_record(rel: str, matcher: "tuple[str, str] | None") -> bool:
    if matcher is None:
        return False
    prefix, record_name = matcher
    return rel.startswith(prefix) and rel.rsplit("/", 1)[-1] == record_name


def _content_digest(path: Path, st: os.stat_result) -> str:
    """SHA-256 of a file's content, or of its link target for a symlink."""
    import stat as _stat
    if _stat.S_ISLNK(st.st_mode):
        return "link:" + hashlib.sha256(os.fsencode(os.readlink(path))).hexdigest()
    return hashlib.sha256(path.read_bytes()).hexdigest()


class _RepoSnapshot(dict):
    """The existing observation plus enough identity to classify its carriers."""

    def __init__(self, root: Path, carriers: dict[str, str]):
        super().__init__()
        self.root = root
        self.carriers = carriers
        self.observation = {}
        self.editorial = {}
        self.capture_error = None
        # Change 23nqu: set only when both the record layout and the wave
        # record matcher were read for this snapshot. An empty carrier map
        # alone cannot tell "no records" from "layout unreadable".
        self.layout_known = False


def _capture_reconciliation(snapshot: _RepoSnapshot) -> None:
    """Optional recovery proof; failure never changes an ordinary run's result."""
    global _RECONCILIATION_REMAINING_BYTES
    try:
        if len(snapshot) > _RECONCILIATION_MAX_PATHS:
            raise ValueError("recovery path inventory exceeds bound")
        budget = _RECONCILIATION_REMAINING_BYTES
        import contained_files
        for rel in sorted(snapshot):
            path = snapshot.root / rel
            try:
                st = path.lstat()
            except FileNotFoundError:
                snapshot.observation[rel] = None
                continue
            if not stat.S_ISREG(st.st_mode) or not _regular_carrier(snapshot.root, path):
                snapshot.observation[rel] = {"kind": "special", "mode": st.st_mode,
                                             "digest": _content_digest(path, st) if path.is_symlink() else None}
                continue
            digest = hashlib.sha256()
            # Content hashes cover binary and ordinary source as well as docs.
            with path.open("rb") as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(chunk)
            final = path.stat()
            if ((final.st_dev, final.st_ino, final.st_mode, final.st_size, final.st_mtime_ns)
                    != (st.st_dev, st.st_ino, st.st_mode, st.st_size, st.st_mtime_ns)):
                raise ValueError("recovery observation changed while reading")
            snapshot.observation[rel] = {"kind": "regular", "mode": stat.S_IMODE(st.st_mode),
                                         "digest": digest.hexdigest()}
            eligible = (rel == _GUARD_OVERRIDES_REL or
                        (rel.startswith("docs/") and path.suffix == ".md" and rel not in snapshot.carriers))
            if eligible and st.st_size <= min(_RECONCILIATION_DOC_BYTES, budget):
                data = contained_files.read_contained_bytes(snapshot.root, path, max_bytes=_RECONCILIATION_DOC_BYTES)
                if hashlib.sha256(data).hexdigest() != digest.hexdigest():
                    raise ValueError("recovery document changed while reading")
                try:
                    snapshot.editorial[rel] = data.decode("utf-8")
                except UnicodeError:
                    continue
                budget -= len(data)
                _RECONCILIATION_REMAINING_BYTES = budget
    except (OSError, ValueError, RuntimeError) as exc:
        snapshot.capture_error = f"optional recovery capture unavailable ({type(exc).__name__})"


def _record_layout(root: Path):
    try:
        import record_paths
        return record_paths.load_record_roots(root)
    except Exception:  # No guessed layout may enable bookkeeping tolerance.
        return None


def _carrier_kinds(root: Path, rels: set[str]) -> dict[str, str]:
    return _carrier_kinds_for(_record_layout(root), _wave_record_matcher(root), rels)


def _carrier_kinds_for(roots, matcher, rels: set[str]) -> dict[str, str]:
    if roots is None or matcher is None:
        return {}
    kinds = {}
    depth = roots.max_depth if roots.nested else 1
    for rel in rels:
        path = Path(rel)
        if rel.startswith(roots.plans_prefix) and len(path.relative_to(roots.plans_rel).parts) == 1:
            if path.suffix == ".md":
                kinds[rel] = "change"
        elif rel.startswith(roots.waves_prefix):
            parts = path.relative_to(roots.waves_rel).parts
            if not 2 <= len(parts) <= depth + 1:
                continue
            if path.name == matcher[1]:
                kinds[rel] = "wave"
            elif (path.parent / matcher[1]).as_posix() in rels:
                if path.name == "events.jsonl":
                    kinds[rel] = "ledger"
                elif path.suffix == ".md":
                    kinds[rel] = "change"
    return kinds


@contextlib.contextmanager
def _observation_lock(root: Path):
    """Observe publication endpoints together, with a short bounded wait."""
    import review_evidence

    # Never wait while holding this lock and never retain it during workers.
    for attempt in range(21):
        with contextlib.ExitStack() as stack:
            try:
                stack.enter_context(review_evidence.project_state_publication_lock(root, wait=False))
            except review_evidence.ProjectPublicationUnavailable:
                if attempt == 20:
                    raise RuntimeError("project publication remained busy during the 1s observation window") from None
            else:
                yield
                return
        time.sleep(0.05)


def _regular_carrier(root: Path, path: Path) -> bool:
    # Do not follow a linked ancestor into an apparently ordinary carrier.
    while path != root:
        if path.is_symlink():
            return False
        path = path.parent
    return True


def repo_state_snapshot(repo_root: Path | None = None) -> "dict[str, tuple | None] | None":
    """Wave 1z8ox (1z8ov): snapshot of the repository state a test must never change.

    Covers every tracked file and every untracked file git does not ignore
    (``git ls-files -co --exclude-standard``), plus the edit-gate state file
    ``.wavefoundry/guard-overrides.json`` (ignored by git, but a security
    control). Each entry maps a repo-relative POSIX path to ``(size,
    mtime_ns)``, or ``None`` when the path is absent. The edit-gate file is
    compared by content hash (``("sha256", digest)``), not size and mtime, and
    canonical bookkeeping carriers also keep bytes (``(size, mtime_ns, bytes)``)
    for semantic comparison and validation against their own ledger endpoints.
    These observations briefly hold the existing publication lock. Other files
    are stat only; the final framework hash also detects restored-mtime source
    changes. Ignored runtime paths and ``.git/`` remain outside this guard.
    Supported worker writes to record roots are refused before mutation; this
    is not isolation against arbitrary native or bootstrap-bypassing writes.
    The runner's own receipt and lock, and the designated
    ``.wavefoundry/work/`` scratch tree, are excluded, including tracked scratch.
    Returns ``None`` when git is unavailable,
    the root is not a git checkout or the listing timed out, with the cause in
    ``_repo_state_unavailable_reason``, so the caller can state it.
    """
    global _repo_state_unavailable_reason
    _repo_state_unavailable_reason = ""
    root = (repo_root or _REPO_ROOT).absolute()
    try:
        # The listing ends its whole process tree on timeout (wave 1z8ox, 1z8ow).
        listing = _run_tree_kill(
            ["git", "ls-files", "-co", "--exclude-standard", "-z"],
            cwd=str(root),
            capture_output=True,
            check=False,
            stdin=subprocess.DEVNULL,
            timeout=_GIT_LISTING_TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired:
        _repo_state_unavailable_reason = (
            f"git ls-files did not finish within {_GIT_LISTING_TIMEOUT_SECONDS}s"
        )
        return None
    except AttributeError:
        _repo_state_unavailable_reason = "subprocess_util has no process runner"
        return None
    except (OSError, subprocess.SubprocessError):
        _repo_state_unavailable_reason = "git is unavailable"
        return None
    if listing.returncode != 0:
        _repo_state_unavailable_reason = "the root is not a git checkout"
        return None
    rels = {p for p in listing.stdout.decode("utf-8", errors="surrogateescape").split("\0") if p}
    rels.add(_GUARD_OVERRIDES_REL)
    roots, matcher = _record_layout(root), _wave_record_matcher(root)
    carriers = _carrier_kinds_for(roots, matcher, rels)
    snapshot = _RepoSnapshot(root, carriers)
    snapshot.layout_known = roots is not None and matcher is not None
    try:
        with _observation_lock(root) if carriers else contextlib.nullcontext():
            for rel in rels:
                if rel in _REPO_GUARD_EXCLUDE or rel.startswith(".wavefoundry/work/"):
                    continue
                path = root / rel
                try:
                    st = os.lstat(path)
                    if rel == _GUARD_OVERRIDES_REL:
                        snapshot[rel] = ("sha256", _content_digest(path, st))
                    elif rel in carriers and stat.S_ISREG(st.st_mode) and _regular_carrier(root, path):
                        snapshot[rel] = (st.st_size, st.st_mtime_ns, path.read_bytes())
                    else:
                        snapshot[rel] = (st.st_size, st.st_mtime_ns)
                except OSError:
                    snapshot[rel] = None
            if _RECONCILIATION_CAPTURE:
                _capture_reconciliation(snapshot)
    except (OSError, RuntimeError) as exc:
        _repo_state_unavailable_reason = f"consistent publication observation unavailable ({type(exc).__name__})"
        # A Git checkout that could not be observed is not the legacy no-Git
        # skip. Propagate to the execution boundary so no receipt is issued.
        raise RuntimeError(_repo_state_unavailable_reason) from exc
    return snapshot


def _strip_projected_regions(data: bytes) -> str:
    """A wave record's text with the framework-projected regions removed.

    Legacy marker names are canonicalized first (the projection does the same
    to the whole record), each projected region and its heading becomes one
    seam, the whitespace the projection rewrites around a region collapses
    into that seam, and seams at the ends of the record are dropped (the
    projection appends a region the record lacked).
    """
    text = data.decode("utf-8", errors="surrogateescape")
    for legacy, canonical in _LEGACY_PROJECTION_MARKERS:
        text = text.replace(legacy, canonical)
    for pattern in _PROJECTED_REGION_PATTERNS:
        text = pattern.sub(_REGION_SEAM, text)
    text = re.sub(r"\s*" + _REGION_SEAM + r"\s*", _REGION_SEAM, text)
    text = re.sub(_REGION_SEAM + "+", _REGION_SEAM, text)
    return text.strip().strip(_REGION_SEAM).strip()


def _projection_only_change(before: "tuple | None", after: "tuple | None") -> bool:
    """True when two wave-record entries differ only inside projected regions."""
    if not (isinstance(before, tuple) and isinstance(after, tuple)
            and len(before) == 3 and len(after) == 3):
        return False
    return _strip_projected_regions(before[2]) == _strip_projected_regions(after[2])


def _carrier_bytes(snapshot: dict, rel: str) -> bytes:
    value = snapshot.get(rel)
    if not isinstance(value, tuple) or len(value) != 3 or not isinstance(value[2], bytes):
        raise ValueError("carrier is absent, linked or unreadable")
    return value[2]


def _change_body(data: bytes, rel: str) -> bytes:
    import gardener_metadata
    import vocabulary_profile

    text = data.decode("utf-8")
    header = text.split("\n## ", 1)[0]
    ids = re.findall(rf"(?m)^{vocabulary_profile.MEMBER_ID_LABEL_RE}: `([^`]+)`[ \t]*$", header)
    stem = Path(rel).stem
    if (ids != [stem] or not re.match(
            r"^[a-z0-9]{5,6}-" + vocabulary_profile.CHANGE_KIND_RE + r"(?: |-)\S", stem)
            or gardener_metadata.ambiguous_excluded_headings(text)):
        raise ValueError("not an unambiguous canonical change carrier")
    return gardener_metadata.canonical_review_policy_body(data)


def _ledger_rows(data: bytes):
    import review_evidence

    rows, errors = review_evidence.parse_review_event_bytes(data)
    if errors or review_evidence.validate_review_evidence_records(rows):
        raise ValueError("invalid canonical ledger")
    return rows


def _wave_body(snapshot: _RepoSnapshot, rel: str, rows) -> bytes:
    """Verify each generated view, then compare its authored remainder."""
    import gardener_metadata
    import review_evidence

    text = _carrier_bytes(snapshot, rel).decode("utf-8")
    source, errors = review_evidence.parse_review_evidence_source(text)
    if errors or source != review_evidence.REVIEW_EVIDENCE_SOURCE:
        raise ValueError("wave does not declare canonical external authority")
    if gardener_metadata.ambiguous_excluded_headings(text):
        raise ValueError("ambiguous bookkeeping carrier")
    rendered = review_evidence.render_review_evidence_projection(text, rows)
    rendered = review_evidence.render_review_status_projection(
        rendered, rows, review_evidence.required_review_status_keys(snapshot.root, text, rows),
    )
    for begin, end in (
            (review_evidence.FINDING_SYNTHESIS_MARKER_BEGIN, review_evidence.FINDING_SYNTHESIS_MARKER_END),
            (review_evidence.REVIEW_STATUS_MARKER_BEGIN, review_evidence.REVIEW_STATUS_MARKER_END)):
        if text.count(begin) != 1 or text.count(end) != 1:
            raise ValueError("missing or duplicate generated view")
        left, right = text.index(begin), text.index(end) + len(end)
        if right <= left:
            raise ValueError("reversed generated view")
        rleft, rright = rendered.index(begin), rendered.index(end) + len(end)
        if gardener_metadata.normalize_carriers(text[left:right]) != gardener_metadata.normalize_carriers(rendered[rleft:rright]):
            raise ValueError("generated view differs from its ledger")
        # The renderer also removes historical generated signoff lines. Its
        # own output, not an independently duplicated rule, owns that delta.
        rendered = rendered[:rleft] + "\n\n" + rendered[rright:]
    # Normalize authored sections while their headings are still line-aligned;
    # the telemetry seam deliberately collapses surrounding whitespace.
    canonical = gardener_metadata.canonical_review_policy_body(rendered.encode("utf-8"))
    return _strip_projected_regions(canonical).encode("utf-8")


def _bookkeeping_changes(before: dict, after: dict, changed: set[str]) -> set[str]:
    """Return only proved harmless deltas; any ambiguity keeps the strict guard."""
    if not isinstance(before, _RepoSnapshot) or not isinstance(after, _RepoSnapshot):
        return set()
    import review_evidence

    allowed = set()
    waves = set()
    matcher = _wave_record_matcher(before.root)
    for rel in changed:
        kind = before.carriers.get(rel)
        if kind != after.carriers.get(rel) or kind is None:
            continue
        try:
            if kind == "change":
                if _change_body(_carrier_bytes(before, rel), rel) == _change_body(_carrier_bytes(after, rel), rel):
                    allowed.add(rel)
            elif kind in {"wave", "ledger"} and matcher is not None:
                waves.add(rel if kind == "wave" else (Path(rel).parent / matcher[1]).as_posix())
        except (UnicodeError, ValueError):
            pass
    for wave_rel in waves:
        ledger_rel = (Path(wave_rel).parent / review_evidence.EVENTS_FILENAME).as_posix()
        try:
            old, new = _carrier_bytes(before, ledger_rel), _carrier_bytes(after, ledger_rel)
            if not new.startswith(old):
                continue
            old_rows, new_rows = _ledger_rows(old), _ledger_rows(new)
            if any(row.get("record_type") == review_evidence.REVIEW_POLICY_RECEIPT_RECORD_TYPE
                   for row in new_rows[len(old_rows):]):
                continue
            if _wave_body(before, wave_rel, old_rows) == _wave_body(after, wave_rel, new_rows):
                allowed.update({wave_rel, ledger_rel} & changed)
        except (UnicodeError, ValueError, OSError, KeyError, TypeError):
            pass
    return allowed


def _repo_state_changes(before: "dict[str, tuple | None]",
                        after: "dict[str, tuple | None]") -> list[str]:
    """Paths created, modified or deleted between two ``repo_state_snapshot`` results.

    A wave record whose only difference is the framework's own
    context-efficiency projection (DEL-F1) is not a change.
    """
    changed = set()
    for rel in sorted(set(before) | set(after)):
        b, a = before.get(rel), after.get(rel)
        # Keep the pre-existing telemetry-only tolerance for wave records;
        # ordinary three-part carrier tuples must never inherit it by shape.
        telemetry = (getattr(before, "carriers", {}).get(rel) == "wave"
                     and getattr(after, "carriers", {}).get(rel) == "wave"
                     and _projection_only_change(b, a))
        if b != a and not telemetry:
            changed.add(rel)
    return sorted(changed - _bookkeeping_changes(before, after, changed))


def _open_wave_folders(before) -> "tuple[set[str] | None, str]":
    """Change 23nqu: folders of the waves open at the start of the run.

    Decided only from the record bytes captured in the start snapshot. Returns
    ``(None, reason)`` when the set cannot be determined: the record layout
    or the wave record matcher could not be read, a wave record has no
    captured bytes (absent, not a regular file, or under a linked ancestor),
    or its status is unparseable (not UTF-8, no ``Status:`` line or more than
    one, or a value that is not a known container status). The caller then
    tolerates nothing.
    """
    if not isinstance(before, _RepoSnapshot) or not before.layout_known:
        return None, "the record layout could not be read"
    try:
        # Imported lazily: the close gate loads this module by path.
        from change_doc_checklist import wave_status_match
        from wave_lint_lib.constants import CONTAINER_STATUSES, OPEN_CONTAINER_STATUSES
    except Exception:  # noqa: BLE001
        return None, "the open wave statuses could not be loaded"
    folders = set()
    for rel, kind in sorted(before.carriers.items()):
        if kind != "wave":
            continue
        value = before.get(rel)
        if not isinstance(value, tuple) or len(value) != 3 or not isinstance(value[2], bytes):
            return None, f"the wave record {rel} could not be read or is a link"
        try:
            text = value[2].decode("utf-8")
        except UnicodeError:
            return None, f"the status of {rel} could not be parsed"
        match = wave_status_match(text, allow_backticks=True)
        status = match.group(1).lower() if match else ""
        if status not in CONTAINER_STATUSES:
            return None, f"the status of {rel} could not be parsed"
        if status in OPEN_CONTAINER_STATUSES:
            folders.add(Path(rel).parent.as_posix() + "/")
    return folders, ""


def _tolerated_changes(before, changed: "list[str]") -> "tuple[list[str], str]":
    """Change 23nqu: the changed paths a run tolerates, and why none may be.

    A path is tolerated when it is under the documentation root, is not a
    policy file, and is not under the folder of a wave that was open at the
    start of the run. Everything else (the framework tree, the edit-gate file,
    any path outside the documentation root) keeps refusing the run. When the
    open-wave set cannot be determined nothing is tolerated.
    """
    folders, reason = _open_wave_folders(before)
    if folders is None:
        return [], reason
    prefix = _DOCS_ROOT_REL + "/"
    return sorted(rel for rel in changed
                  if rel.startswith(prefix) and rel not in _POLICY_FILES
                  and not any(rel.startswith(folder) for folder in folders)), ""


def _stray_artifact_failure(preexisting: list[str],
                            repo_before: "dict[str, tuple | None] | None" = None,
                            repo_root: Path | None = None) -> str | None:
    """Return a failure message when the run created stray artifacts or changed repository state.

    ``repo_before`` (wave 1z8ox, 1z8ov) is the ``repo_state_snapshot`` taken
    after the run lock was acquired; when given, the repository is snapshotted
    again and every created, modified or deleted tracked or non-ignored file,
    and any change to the edit-gate file, fails the run. A second snapshot
    that cannot be taken (for example a timed-out listing) also fails the run,
    with the cause stated. Change 23nqu: a changed path under the
    documentation root outside the waves open at the start and the policy
    files is tolerated instead, kept in ``_LAST_TOLERATED_CHANGES``.
    """
    global _LAST_EXECUTION_EVIDENCE, _LAST_TOLERATED_CHANGES, _LAST_TOLERANCE_OFF_REASON
    created = [p for p in stray_artifact_paths() if p not in preexisting]
    changed: list[str] = []
    unverified = ""
    repo_after = None
    if repo_before is not None:
        try:
            repo_after = repo_state_snapshot(repo_root)
        except RuntimeError:
            repo_after = None
        if repo_after is None:
            unverified = _repo_state_unavailable_reason or "the second snapshot failed"
        else:
            changed = _repo_state_changes(repo_before, repo_after)
    # Change 23nqu: the recovery evidence stays the change comparison's own
    # result; documentation tolerance applies only to the message and exit.
    if _RECONCILIATION_CAPTURE:
        _LAST_EXECUTION_EVIDENCE = (repo_before, repo_after, created, unverified, changed)
    tolerated, off_reason = _tolerated_changes(repo_before, changed) if changed else ([], "")
    _LAST_TOLERATED_CHANGES = tolerated
    _LAST_TOLERANCE_OFF_REASON = off_reason
    tolerated_set = set(tolerated)
    changed = [rel for rel in changed if rel not in tolerated_set]
    if not created and not changed and not unverified:
        return None
    parts = []
    if created:
        parts.append(
            "STRAY TEST ARTIFACTS: a test wrote durable state relative to cwd "
            "instead of its fixture root:\n  "
            + "\n  ".join(created)
            + "\nFix the offending test (see the 1t231 pattern: unmocked "
            "cwd-relative write paths) and delete the artifacts."
        )
    if changed:
        parts.append(
            "REPOSITORY CHANGED DURING THE TEST RUN: tests must write only under "
            "temporary roots, but these tracked, non-ignored or edit-gate paths "
            "were created, modified or deleted:\n  "
            + "\n  ".join(changed)
            + "\nA concurrent edit by an operator or agent during the run also "
            "trips this guard when it touches the framework tree, the edit gate "
            "(including opening or closing an edit gate), the folder of a wave "
            "that was open when the run started (unless it is validated canonical "
            "bookkeeping), a policy file under docs/, or any path outside docs/. "
            "Other changes under docs/ are tolerated and listed."
            + (f" Documentation tolerance is off for this run: {_LAST_TOLERANCE_OFF_REASON}."
               if _LAST_TOLERANCE_OFF_REASON else "")
            + " Re-run after material inputs settle. Otherwise fix "
            "the offending test to write under a temporary root."
        )
    if unverified:
        parts.append(
            "REPOSITORY STATE NOT VERIFIED AFTER THE TEST RUN: the end-of-run "
            f"snapshot could not be taken ({unverified}), so the run cannot show "
            "it left the repository unchanged. Re-run once git responds."
        )
    return "\n\n".join(parts)


def _cache_hit(inputs_hash: str, cache: dict | None = None) -> dict | None:
    """Return the cached entry if its hash matches and the run was passing, else None.

    ``cache`` lets main() pass its single up-front ``_read_cache()`` result
    (Requirement 3 of 1tm6d: an ordinary run reads the cache once); calling
    without it preserves the standalone read-then-check behavior.
    """
    if cache is None:
        cache = _read_cache()
    # Valid-JSON-but-not-an-object cache content (a list, string, or number)
    # must degrade to a miss, not an AttributeError (delivery-review finding).
    if not isinstance(cache, dict):
        return None
    if cache.get("inputs_hash") == inputs_hash and cache.get("result") == "ok":
        return cache
    return None


def _validated_durations(cache: dict | None, test_files: list[Path]) -> dict[str, float]:
    """Advisory per-file durations from a cache-shaped entry, independently validated.

    Keeps only entries whose key is a currently discovered test-file basename
    and whose value is a finite, non-boolean, nonnegative number no greater
    than the per-file timeout (Requirement 3 of 1tm6d). Malformed containers
    and entries, and unknown/stale keys, are dropped independently and never
    invalidate the surrounding last-green entry. Timing is advisory ordering
    input only; it never authorizes a skip or a pass.
    """
    if not isinstance(cache, dict):
        return {}
    raw = cache.get("durations_s")
    if not isinstance(raw, dict):
        return {}
    current = {p.name for p in test_files}
    validated: dict[str, float] = {}
    for key, value in raw.items():
        if not isinstance(key, str) or key not in current:
            continue
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            continue
        seconds = float(value)
        if not math.isfinite(seconds) or seconds < 0 or seconds > _FILE_TIMEOUT_SECONDS:
            continue
        validated[key] = seconds
    return validated


def _write_timings_manifest(path_str: str, source_digest: str,
                            results: list["FileResult"]) -> str | None:
    """Atomically write the schedule-control timing manifest; error string on failure.

    Unlike the last-green cache, a bootstrap manifest write failure is loud —
    the manifest IS the bootstrap deliverable (Requirement 4 of 1tm6d).
    """
    data = {
        "source_digest": source_digest,
        "durations_s": {
            r.name: round(min(r.elapsed_s, float(_FILE_TIMEOUT_SECONDS)), 3)
            for r in sorted(results, key=lambda r: r.name)
        },
    }
    try:
        path = Path(path_str)
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8", newline="\n")
        os.replace(tmp, path)
    except Exception as exc:  # noqa: BLE001
        return f"failed to write timings manifest {path_str}: {exc}"
    return None


def _read_timings_manifest(path_str: str, source_digest: str,
                           test_files: list[Path]) -> tuple[dict[str, float] | None, str | None]:
    """Validate and read the manifest for a schedule-control candidate run.

    The comparison is invalid (error) when the manifest is unreadable or
    malformed, its source digest does not match the current tree, or any
    discovered file lacks a valid measured duration (Requirement 4 of 1tm6d).
    Candidate runs never modify the manifest.
    """
    try:
        data = json.loads(Path(path_str).read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        return None, f"timings manifest {path_str} is unreadable: {exc}"
    if not isinstance(data, dict) or data.get("source_digest") != source_digest:
        return None, (
            "timings manifest source digest does not match the current tree; "
            "re-run --schedule-control bootstrap on the frozen layout"
        )
    durations = _validated_durations({"durations_s": data.get("durations_s")}, test_files)
    missing = sorted(p.name for p in test_files if p.name not in durations)
    if missing:
        return None, (
            "timings manifest lacks a valid duration for: "
            + ", ".join(missing)
            + "; the schedule comparison is invalid"
        )
    return durations, None


class _UsageError(Exception):
    """Invalid command line; the message is printed to stderr and main exits 2."""


def _parse_args(argv: list[str]) -> dict:
    """Strict argv parsing (Requirement 9 of 1tm6d).

    Unknown options, positional arguments, missing values, and invalid flag
    combinations fail clearly and deterministically — and always before any
    input hashing, cache read, or timing-map read. A prepare-time caller
    census (2026-08-27) confirmed every in-tree invocation is the bare form
    or ``--no-cache`` only, so this narrowing strands no caller.
    """
    opts: dict = {"no_cache": False, "files": [], "schedule_control": None, "timings_file": None,
                  "profile": None, "qualify_profile": None, "help": False, "qualification_report": None,
                  "reconcile": None, "accept": None, "operator_reviewed": None, "guards": False}
    args = argv[1:]
    i = 0
    while i < len(args):
        arg = args[i]
        if arg == "--no-cache":
            opts["no_cache"] = True
        elif arg in ("--help", "-h"):
            opts["help"] = True
        elif arg in ("--reconcile", "--accept", "--operator-reviewed"):
            key = arg[2:].replace("-", "_")
            if i + 1 >= len(args) or args[i + 1].startswith("-") or opts[key] is not None:
                raise _UsageError(f"{arg} requires one value and may be given only once")
            opts[key] = args[i + 1]
            i += 1
        elif arg == "--qualification-report":
            if i + 1 >= len(args) or args[i + 1].startswith("-"):
                raise _UsageError("--qualification-report requires a path")
            if opts["qualification_report"] is not None:
                raise _UsageError("--qualification-report may be given only once")
            opts["qualification_report"] = args[i + 1]
            i += 1
        elif arg in ("--profile", "--qualify-profile"):
            key = "profile" if arg == "--profile" else "qualify_profile"
            if i + 1 >= len(args):
                raise _UsageError(f"{arg} requires a value (a profile asset name under tests/fixtures/profiles)")
            if opts[key] is not None:
                raise _UsageError(f"{arg} may be given only once")
            opts[key] = args[i + 1]
            i += 1
        elif arg == "--guards":
            if opts["guards"]:
                raise _UsageError("--guards may be given only once")
            opts["guards"] = True
        elif arg == "--file":
            if i + 1 >= len(args):
                raise _UsageError("--file requires a value (a discovered test_*.py basename)")
            opts["files"].append(args[i + 1])
            i += 1
        elif arg == "--schedule-control":
            if i + 1 >= len(args):
                raise _UsageError("--schedule-control requires a value (bootstrap|alphabetical|timing)")
            if opts["schedule_control"] is not None:
                raise _UsageError("--schedule-control may be given only once")
            value = args[i + 1]
            if value not in _SCHEDULE_MODES:
                raise _UsageError(
                    f"invalid --schedule-control value {value!r} (bootstrap|alphabetical|timing)"
                )
            opts["schedule_control"] = value
            i += 1
        elif arg == "--timings-file":
            if i + 1 >= len(args):
                raise _UsageError("--timings-file requires a path value")
            if opts["timings_file"] is not None:
                raise _UsageError("--timings-file may be given only once")
            opts["timings_file"] = args[i + 1]
            i += 1
        else:
            kind = "unknown option" if arg.startswith("-") else "positional argument"
            raise _UsageError(f"{kind} {arg!r} is not accepted")
        i += 1
    if opts["guards"]:
        # Wave 24jwg (24jwe): expand before every combination rule below, so
        # --guards is accepted or refused exactly where --file is. User
        # selections keep the duplicate refusal; only overlap with the guard
        # set is deduplicated.
        error = _selector_format_error(opts["files"])
        if error is not None:
            raise _UsageError(error)
        opts["files"] = list(GUARD_TEST_FILES) + [f for f in opts["files"] if f not in GUARD_TEST_FILES]
    if opts["reconcile"] is not None:
        if (opts["files"] or any(opts[k] is not None for k in
                ("profile", "qualify_profile", "schedule_control", "timings_file", "qualification_report"))
                or opts["no_cache"] or opts["help"]):
            raise _UsageError("--reconcile excludes execution/report options")
        if bool(opts["accept"]) != bool(opts["operator_reviewed"]):
            raise _UsageError("--accept requires --operator-reviewed and vice versa")
    elif opts["accept"] is not None or opts["operator_reviewed"] is not None:
        raise _UsageError("--accept and --operator-reviewed require --reconcile")
    if opts["qualify_profile"] is not None and (
            opts["profile"] is not None or opts["files"] or not opts["qualification_report"]):
        raise _UsageError("--qualify-profile requires --qualification-report and excludes --profile and --file")
    if (opts["profile"] is not None or opts["qualify_profile"] is not None) and (
        opts["no_cache"] or opts["schedule_control"] is not None or opts["timings_file"] is not None
    ):
        raise _UsageError(
            "--profile is mutually exclusive with --no-cache, --schedule-control and --timings-file"
        )
    if opts["files"] and opts["no_cache"]:
        flag = "--guards" if opts["guards"] else "--file"
        raise _UsageError(
            f"{flag} and --no-cache are mutually exclusive (focused runs never touch the cache)"
        )
    if opts["schedule_control"] is not None:
        if opts["qualification_report"] is not None:
            raise _UsageError("--qualification-report is mutually exclusive with --schedule-control")
        if opts["files"] or opts["no_cache"]:
            raise _UsageError("--schedule-control is mutually exclusive with --file and --no-cache")
        if opts["timings_file"] is None:
            raise _UsageError("--schedule-control requires --timings-file <path>")
    elif opts["timings_file"] is not None:
        raise _UsageError("--timings-file requires --schedule-control")
    return opts


def _selector_format_error(selectors: list[str]) -> str | None:
    """The first ``--file`` selector that is not a unique ``test_*.py``
    basename, as a message; ``None`` when every selector is well-formed.
    Needs no discovered set, so the second-profile run checks it before it
    copies the tree."""
    seen: set[str] = set()
    for raw in selectors:
        if raw in seen:
            return f"duplicate --file selector {raw!r}"
        seen.add(raw)
        if not raw or "/" in raw or "\\" in raw or Path(raw).is_absolute() or Path(raw).name != raw:
            return f"--file takes an exact test file basename, not a path: {raw!r}"
        if not (raw.startswith("test_") and raw.endswith(".py")):
            return f"--file selector {raw!r} is not a test_*.py basename"
    return None


def _validate_focus_selectors(selectors: list[str],
                              test_files: list[Path]) -> tuple[list[Path] | None, str | None]:
    """Validate ``--file`` selectors against the discovered direct-child set.

    Selectors are exact discovered ``test_*.py`` basenames. Duplicates,
    path-like values, non-test names, and absent files fail deterministically
    (Requirement 9 of 1tm6d). Validation runs before any hashing, cache, or
    timing-map access — focused runs never reach those seams at all.
    """
    error = _selector_format_error(selectors)
    if error is not None:
        return None, error
    discovered = {p.name: p for p in test_files}
    selected: list[Path] = []
    for raw in selectors:
        if raw not in discovered:
            return None, f"--file selector {raw!r} is not a discovered test file under {_TESTS_DIR}"
        selected.append(discovered[raw])
    return selected, None


def _test_runner_python() -> str:
    """Return the Python executable used for per-file test workers.

    Builds the path via the single resolver (wave 1p7pl); semantics unchanged
    (venv Python when it exists, else the current interpreter).
    """
    venv_python = venv_bootstrap.tool_venv_python()
    return str(venv_python if venv_python.exists() else Path(sys.executable))


def _acquire_run_lock():
    """Acquire the runner lock or return (None, diagnostic) when already held.

    Wave 1p9j0: branch on ``os.name`` so the runner imports and runs on native Windows —
    ``fcntl`` does not exist there. Mirrors dashboard_lib.py's fcntl/msvcrt split: POSIX uses
    ``fcntl.flock``; Windows uses ``msvcrt.locking`` on a SENTINEL byte (``_LOCK_BYTE_OFFSET``)
    so the same-handle pid write/truncate at byte 0 below is not blocked. POSIX mutual-exclusion
    ("already running" busy diagnostic) is preserved unchanged.
    """
    try:
        lock_file = _LOCK_FILE.open("a+", encoding="utf-8", newline="\n")
    except Exception as exc:  # noqa: BLE001
        return None, f"Could not open test runner lock file {_LOCK_FILE}: {exc}"

    busy_msg = f"Another run_tests.py invocation is already running; lock file busy: {_LOCK_FILE}"
    try:
        if os.name == "nt":
            import msvcrt
            lock_file.seek(_LOCK_BYTE_OFFSET)
            acquired = False
            for attempt in range(3):
                try:
                    msvcrt.locking(lock_file.fileno(), msvcrt.LK_NBLCK, 1)
                    acquired = True
                    break
                except OSError:
                    # Wave 1t72b (1t727): a lock PROBE (indexer deferral check)
                    # holds the lock for microseconds; retry briefly before
                    # concluding another suite run is active.
                    time.sleep(0.1)
            if not acquired:
                lock_file.close()
                return None, busy_msg
        else:
            import fcntl
            acquired = False
            for attempt in range(3):
                try:
                    fcntl.flock(lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    acquired = True
                    break
                except BlockingIOError:
                    # Wave 1t72b (1t727): see the probe-collision note above.
                    time.sleep(0.1)
            if not acquired:
                lock_file.close()
                return None, busy_msg
    except Exception as exc:  # noqa: BLE001
        lock_file.close()
        return None, f"Could not acquire test runner lock: {exc}"

    try:
        lock_file.seek(0)
        lock_file.truncate()
        lock_file.write(f"{os.getpid()}\n")
        lock_file.flush()
    except Exception:  # noqa: BLE001
        pass

    return lock_file, None


def _release_run_lock(lock_file) -> None:
    """Release the runner lock and close the underlying file handle."""
    try:
        if os.name == "nt":
            import msvcrt
            lock_file.seek(_LOCK_BYTE_OFFSET)  # unlock the SAME sentinel byte we locked
            msvcrt.locking(lock_file.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(lock_file, fcntl.LOCK_UN)
    except Exception:  # noqa: BLE001
        pass
    try:
        lock_file.close()
    except Exception:  # noqa: BLE001
        pass


class FileResult(NamedTuple):
    """Outcome of one per-file worker, with telemetry (wave 1tmtx / 1tm6d).

    ``elapsed_s`` is the child-subprocess elapsed time measured around the
    worker invocation; ``skip_count`` is parsed from the unittest result tail
    (``OK (skipped=N)`` / ``FAILED (..., skipped=N)``). Telemetry is advisory:
    it never affects pass/fail or cache authority.
    """

    name: str
    returncode: int
    output: str
    test_count: int
    elapsed_s: float
    skip_count: int
    qualification: "dict | None" = None


def _run_file(file_path: Path) -> FileResult:
    """Run one test file in a subprocess.

    Returns a FileResult (filename, returncode, combined_output, test_count,
    child elapsed seconds, skipped-test count).
    unittest writes its verbose output to stderr; stdout carries any print()
    calls made by tests themselves.  Both are captured and merged.
    A 600 s per-file timeout prevents a hung test from blocking the whole run;
    timeout is surfaced as a failure rather than propagating.
    """
    env = os.environ.copy()
    env["WAVEFOUNDRY_SUPPRESS_DASHBOARD_BROWSER"] = "1"
    # Always isolate ordinary workers from the real optional shared service.
    # Tensorwell fixture tests explicitly enable only their private fixtures.
    env["WAVEFOUNDRY_DISABLE_TENSORWELL"] = "1"
    # Wave 1p52p: the test suite is hardware-INDEPENDENT (CI has no GPU, so it must pass on CPU).
    # Force the CPU provider so tests never build/run the real CoreML/CUDA embedder OR cross-encoder
    # reranker — that downloads models, pays the ~20s CoreML compile per process, runs ~0.8s/rerank
    # across the many code_ask integration tests, and (with 6 files in parallel) widens the
    # onnx/protobuf+CoreML abort surface. The GPU accel paths are unit-tested via mocks
    # (make_embedder/make_reranker dispatch); real-GPU parity is an operator-side validation.
    # A test that specifically needs a GPU provider can override this in its own env.
    env.setdefault("WAVEFOUNDRY_EMBED_PROVIDER", "cpu")
    # Wave 1p52p (CPU reranker fallback): with the CPU INT8 reranker, `EMBED_PROVIDER=cpu` would now
    # build a REAL CPU reranker in the integration tests (~960 ms/query → slow suite). The dedicated
    # disable flag turns reranking off entirely for the suite — fast + deterministic. Tests that
    # exercise the reranker mock `_get_reranker`/`make_reranker` directly.
    env.setdefault("WAVEFOUNDRY_DISABLE_RERANKER", "1")
    # Wave 24buu (24ax3): spec-tool permission assessment reads user-level and
    # enterprise host settings. Point every location it resolves at a path that
    # never exists, so no test reads the real home or system policy files.
    # Tests that need an outside layer set their own temporary paths.
    env.update(_HOST_POLICY_ISOLATION)
    # Wave 1p9j0 (F13): force UTF-8 in the worker so its output is emitted as UTF-8 regardless of
    # the host locale (native Windows defaults to cp1252), and decode the captured text as UTF-8
    # with an error-tolerant policy — consistent with the timeout branch's replace-decode below.
    # utf8_child_env sets PYTHONUTF8=1 AND PYTHONIOENCODING=utf-8: an inherited
    # PYTHONIOENCODING=cp1252 would otherwise win over PYTHONUTF8 in the child.
    env = subprocess_util.utf8_child_env(env)
    # Wave 1z8ox (1z8ov): ``-B`` below covers only the worker interpreter; the
    # environment variable also reaches every Python child a test spawns, so
    # none of them writes ``__pycache__`` into the repository.
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    # Read-only workers must receive no prefix before interpreter startup.
    _apply_bytecode_prefix(env)
    import test_worker_guard
    roots = _record_layout(_REPO_ROOT)
    if roots is None:
        return FileResult(file_path.name, 1, "Cannot establish worker record protection: invalid record layout.\n", 0, 0, 0, None)
    # Change 23nqu: the documentation root is protected as well, because the
    # end-of-run comparison now tolerates most changes under it.
    env = test_worker_guard.worker_environment(env, _REPO_ROOT, (roots.waves_rel, roots.plans_rel, _DOCS_ROOT_REL))
    nonce = uuid.uuid4().hex
    cmd = [_test_runner_python(), "-B", "-c",
           "import test_worker_guard; test_worker_guard.install(); "
           "import runpy; runpy.run_module('unittest', run_name='__main__')", "discover",
           "-s", str(_TESTS_DIR), "-p", file_path.name, "-v"]
    if _QUALIFICATION_REQUESTED:
        cmd = [_test_runner_python(), "-B", str(_SCRIPT_DIR / "qualification_worker.py"),
               str(_TESTS_DIR), file_path.name, nonce]
    start = time.monotonic()
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            cwd=str(_SCRIPT_DIR),
            env=env,
            timeout=_FILE_TIMEOUT_SECONDS,
        )
        output = (result.stdout + result.stderr) if result.stdout else result.stderr
        rc = result.returncode
    except subprocess.TimeoutExpired as exc:
        out = exc.stdout.decode(errors="replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        err = exc.stderr.decode(errors="replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
        output = (out + err if out else err) + (
            f"\nTIMEOUT: {file_path.name} exceeded {_FILE_TIMEOUT_SECONDS} s per-file limit.\n"
        )
        rc = 1
    elapsed = time.monotonic() - start
    # Parse counts from unittest's OWN final summary — the LAST anchored
    # "Ran N tests in X.XXXs" match — never from earlier output. Tests that
    # exercise main() print runner-style "Ran N tests across M files" lines to
    # stdout, and a first-unanchored match read those mock lines as the file's
    # count (found 2026-08-27 during 1tm6d: test_run_tests_cache.py reported
    # its mock default 42 instead of its real count, inflating the suite
    # total). Skip counts bind to the same final summary block.
    tail_matches = list(re.finditer(r"Ran (\d+) tests? in [\d.]+s", output))
    if tail_matches:
        count = int(tail_matches[-1].group(1))
        tail = output[tail_matches[-1].end():]
        skip_matches = re.findall(r"\bskipped=(\d+)", tail)
        skipped = int(skip_matches[-1]) if skip_matches else 0
    else:
        count = 0
        skipped = 0
    qualification = None
    if _QUALIFICATION_REQUESTED:
        import qualification_report
        qualification = qualification_report.worker_detail(output, nonce, rc, count, skipped)
        output = "\n".join(line for line in output.splitlines()
                           if not line.startswith(f"WF_QUALIFICATION:{nonce}:")) + "\n"
    return FileResult(file_path.name, rc, output, count, elapsed, skipped, qualification)


def _apply_bytecode_prefix(env: dict) -> dict:
    """Remove every inherited prefix before a read-only child starts."""
    env.pop(_BYTECODE_PREFIX_ENV, None)
    return env


def _configure_bytecode_cache() -> "tuple[str | None, bool]":
    """Configure ordinary runs; read-only children never warm or prune a cache.

    Child identity is independent of cache policy. Interpreter and environment
    opt-outs apply to top-level runs too; runner authority never overrides them.
    """
    import bytecode_cache

    if os.environ.get(_BYTECODE_CHILD_ENV) == "1":
        return bytecode_cache.configure(read_only=True), False
    return bytecode_cache.configure(runner=True), True


def _warm_interpreters() -> "list[str]":
    """The worker interpreter, this runner's interpreter, and ``$PYTHON`` when set."""
    found = [_test_runner_python(), sys.executable, os.environ.get("PYTHON") or ""]
    return [python for python in dict.fromkeys(found) if python]


def _warm_bytecode_cache(prefix: str) -> None:
    """Compile into the ordinary runner's active ``prefix`` (change 1zyv1).

    Used only for ordinary writable runs. One child per interpreter writes the
    active prefix; a failure or timeout costs speed only and is reported."""
    env = subprocess_util.utf8_child_env(dict(os.environ))
    env.pop("PYTHONDONTWRITEBYTECODE", None)
    env[_BYTECODE_PREFIX_ENV] = prefix
    scope = "1" if _BYTECODE_WARM_INSTALLATION else "0"
    start = time.monotonic()
    for python in _warm_interpreters():
        try:
            done = _run_tree_kill(
                [python, "-c", _BYTECODE_WARM_CODE, str(_SCRIPT_DIR), scope],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                env=env, timeout=_BYTECODE_WARM_TIMEOUT_SECONDS,
            )
            if done.returncode != 0:
                print(f"run_tests: bytecode cache warm-up exited {done.returncode} for {python}; "
                      "continuing uncached for what it missed.", file=sys.stderr)
        except Exception as exc:  # noqa: BLE001 - warming is an optimization
            print(f"run_tests: bytecode cache warm-up failed for {python} "
                  f"({type(exc).__name__}); continuing.", file=sys.stderr)
    print(f"Bytecode cache warm ({time.monotonic() - start:.1f}s).", flush=True)


def _remove_bytecode_temp_mirrors(prefix: str) -> None:
    """Remove the cache's mirrors of the temporary directory (both spellings)."""
    try:
        import bytecode_cache

        bytecode_cache.remove_temp_mirrors(prefix)
    except Exception:  # noqa: BLE001 - cleanup is best effort
        pass


def _schedule_order(test_files: list[Path], durations: dict[str, float], mode: str) -> list[Path]:
    """Deterministic submission order for the worker pool (Requirement 4 of 1tm6d).

    ``timing`` orders longest-first by measured seconds with a stable name
    tiebreak; schedule-control candidates enforce map completeness before
    calling. Every other mode is the existing alphabetical name ordering (the
    production full run wraps it in ``_guard_first``, wave 24jwg), which is also the fallback when timing data is absent or
    invalid. Ordering is advisory: it never authorizes a skip or a pass.
    """
    if mode == "timing":
        return sorted(test_files, key=lambda p: (-durations.get(p.name, 0.0), p.name))
    return sorted(test_files)


def _execute_files(ordered_files: list[Path]) -> tuple[int, list[FileResult]]:
    """Run the given files through the canonical lock/subprocess/guard path.

    Shared by full, focused, and schedule-control runs. Owns the index-build
    yield loop, the runner lock, bytecode cleanup, the stray-artifact guard,
    per-file telemetry output, and the summary lines. Never touches the
    last-green cache or any timing file — callers own persistence decisions.
    """
    # Wave 1t72b (1t727 TOCTOU repair): check-then-act raced the indexer's
    # mirrored sequence — both sides could see the other's lock free, then
    # acquire their own and run concurrently. Both sides now re-check the
    # other's lock only AFTER acquiring their own (atomic with ownership) and
    # neither waits while holding: the suite releases and re-waits here when a
    # build holds; the build releases its lock before waiting on the suite.
    # Bounded cycles with safe endgames on both sides make ties converge.
    global _LAST_TOLERATED_CHANGES, _LAST_TOLERANCE_OFF_REASON
    # Change 23nqu: tolerated paths belong to this execution only.
    _LAST_TOLERATED_CHANGES = []
    _LAST_TOLERANCE_OFF_REASON = ""
    lock_file = None
    for _yield_cycle in range(3):
        build_wait_error = _wait_for_index_build()
        if build_wait_error is not None:
            print(build_wait_error, file=sys.stderr)
            return 1, []
        lock_file, lock_error = _acquire_run_lock()
        if lock_error is not None:
            print(lock_error, file=sys.stderr)
            return 1, []
        held, _holder = _probe_index_build_lock()
        if not held:
            break
        _release_run_lock(lock_file)
        lock_file = None
    if lock_file is None:
        print(
            "run_tests: an index build kept starting during three yield "
            "cycles; refusing to start a contended run. Re-run once builds "
            "settle.",
            file=sys.stderr,
        )
        return 1, []
    # Wave 1t3ek (1t231): snapshot pre-existing stray artifacts so the
    # end-of-run guard flags only what THIS run created.
    preexisting_strays = stray_artifact_paths()
    # Wave 1z8ox (1z8ov): snapshot tracked and non-ignored files plus the
    # edit-gate file, after the lock, so the end-of-run guard can name any
    # repository path the run created, modified or deleted.
    try:
        repo_before = repo_state_snapshot()
    except RuntimeError as exc:
        print(f"REPOSITORY STATE NOT VERIFIED BEFORE THE TEST RUN: {exc}", file=sys.stderr)
        _release_run_lock(lock_file)
        return 1, []
    if repo_before is None:
        print(
            f"run_tests: {_REPO_ROOT} could not be snapshotted "
            f"({_repo_state_unavailable_reason or 'not a git checkout, or git is unavailable'}); "
            "the repository-state guard is skipped for this run.",
            flush=True,
        )

    try:
        # Remove stale bytecode before spawning workers.
        _clean_pycache()

        # Cap at 6: many test files spawn subprocesses; beyond 6 concurrent workers
        # the system gets CPU/IO-saturated and individual file times balloon.
        workers = min(len(ordered_files), min(os.cpu_count() or 4, 6))

        wall_start = time.monotonic()
        file_results: list[FileResult] = []

        print(f"Running {len(ordered_files)} test files across {workers} workers …", flush=True)

        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as executor:
            futures = {executor.submit(_run_file, f): f for f in ordered_files}
            done_count = 0
            for future in concurrent.futures.as_completed(futures):
                result = future.result()
                done_count += 1
                status = "ok" if result.returncode == 0 else "FAIL"
                print(
                    f"  [{done_count}/{len(ordered_files)}] {result.name} — "
                    f"{result.test_count} tests {status} ({result.elapsed_s:.1f}s)",
                    flush=True,
                )
                file_results.append(result)

        wall_elapsed = time.monotonic() - wall_start

        # Print each file's full output in stable filename order.
        file_results.sort(key=lambda r: r.name)
        failed_files: list[str] = []
        total_tests = 0

        for res in file_results:
            total_tests += res.test_count
            if res.returncode != 0:
                failed_files.append(res.name)
                print(f"\n{'=' * 70}")
                print(f"FAILED: {res.name}")
                print("=" * 70)
                print(res.output, end="")

        print(f"\n{'-' * 70}")
        # Telemetry summary (wave 1tmtx): advisory measurement only — never
        # affects pass/fail, cache authority, or the lines below it.
        slowest = sorted(file_results, key=lambda r: r.elapsed_s, reverse=True)[:10]
        print(f"Slowest files (top {len(slowest)} of {len(file_results)}):")
        for res in slowest:
            print(f"  {res.name:<44} {res.elapsed_s:9.3f}s  ({res.test_count} tests)")
        service_time = sum(r.elapsed_s for r in file_results)
        total_skipped = sum(r.skip_count for r in file_results)
        print(
            f"Worker service time: {service_time:.3f}s across "
            f"{len(file_results)} files; skipped {total_skipped} tests"
        )
        # Evaluated before the failed-files branch so a failing run still
        # names any repository path it changed (wave 1z8ox, 1z8ov).
        stray_failure = _stray_artifact_failure(preexisting_strays, repo_before)
        if _LAST_TOLERATED_CHANGES:
            print(_TOLERATED_HEADING + "\n  " + "\n  ".join(_LAST_TOLERATED_CHANGES), flush=True)
        # Change 22qoy: census the real framework tree after the pool and before
        # the exit clean below removes the evidence; it can fail every outcome.
        bytecode_failure = _framework_bytecode_failure()
        if bytecode_failure is not None:
            print(f"\n{bytecode_failure}", file=sys.stderr)
        if failed_files:
            if stray_failure is not None:
                print(f"\n{stray_failure}", file=sys.stderr)
            print(f"FAILED ({', '.join(failed_files)})")
            print(f"Ran {total_tests} tests across {len(ordered_files)} files in {wall_elapsed:.3f}s")
            _clean_pycache()
            return 1, file_results

        if stray_failure is not None:
            print(f"\n{stray_failure}", file=sys.stderr)
            print(f"Ran {total_tests} tests across {len(ordered_files)} files in {wall_elapsed:.3f}s")
            print("FAILED (stray test artifacts or repository changes)")
            _clean_pycache()
            return 1, file_results

        if bytecode_failure is not None:
            print(f"Ran {total_tests} tests across {len(ordered_files)} files in {wall_elapsed:.3f}s")
            print("FAILED (framework bytecode beside the sources)")
            _clean_pycache()
            return 1, file_results

        print(f"Ran {total_tests} tests across {len(ordered_files)} files in {wall_elapsed:.3f}s")
        print("OK")
        _clean_pycache()
        return 0, file_results
    finally:
        _release_run_lock(lock_file)


def _run_schedule_control(mode: str, timings_file: str, test_files: list[Path]) -> int:
    """Benchmark-only schedule-control runs (Requirement 4 of 1tm6d).

    ``bootstrap`` executes alphabetically and, only after a fully green,
    artifact-clean run, atomically writes the digest-bound timing manifest.
    ``alphabetical`` and ``timing`` validate and read that manifest, execute
    their candidate order, and modify nothing. No mode reads or writes the
    production last-green cache; the manifest cannot authorize a skip.
    """
    source_digest = _hash_inputs()
    durations: dict[str, float] = {}
    if mode in ("alphabetical", "timing"):
        read, error = _read_timings_manifest(timings_file, source_digest, test_files)
        if error is not None:
            print(f"run_tests: {error}", file=sys.stderr)
            return 2
        durations = read or {}
    order = _schedule_order(test_files, durations, "timing" if mode == "timing" else "alphabetical")
    print(
        f"SCHEDULE CONTROL ({mode}) — benchmark-only run; production cache untouched.",
        flush=True,
    )
    rc, results = _execute_files(order)
    if mode == "bootstrap":
        if rc != 0:
            print(
                "run_tests: bootstrap run was not green; no timing manifest written.",
                file=sys.stderr,
            )
            return rc
        error = _write_timings_manifest(timings_file, source_digest, results)
        if error is not None:
            print(f"run_tests: {error}", file=sys.stderr)
            return 1
        print(f"Timing manifest written: {timings_file}", flush=True)
    return rc


# Change 1zim1 (wave 1zim5): the second-profile run. The copy's own runner is
# launched as a focused run, so the copy never writes a receipt, and this
# tree's receipt is checked byte-for-byte before and after.
_PROFILE_GIT_TIMEOUT_SECONDS = 300
_PROFILE_NOT_EVIDENCE = (
    "SECOND-PROFILE run ({name}): not delivery evidence; this tree's framework "
    "test receipt is never written."
)
# The copy's per-file progress line: ``  [3/146] test_x.py <dash> 12 tests FAIL (1.2s)``.
_PROFILE_PROGRESS_RE = re.compile(r"^\s*\[\d+/\d+\] (test_\S+\.py) \S+ (\d+) tests? (ok|FAIL) \(", re.M)
_PROFILE_FAILED_HEADER_RE = re.compile(r"^={70}\nFAILED: (test_\S+\.py)\n={70}\n", re.M)
_PROFILE_SUMMARY_RE = re.compile(r"^FAILED \(([^)]*)\)\s*$", re.M)
_PROFILE_CLOSING_RE = re.compile(r"^-{70}\nSlowest files \(top", re.M)


def _git_env() -> dict:
    """The environment for git in the temporary repository: no inherited
    repository selection (a hook's ``GIT_DIR``), no system configuration."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    return env


def _beneath_copied_symlink(dest: Path, dst: Path) -> bool:
    """Whether a directory between ``dest`` and ``dst`` is a symlink in the copy."""
    current = dest
    for part in dst.relative_to(dest).parts[:-1]:
        current = current / part
        if os.path.islink(current):
            return True
        if not os.path.lexists(current):
            return False
    return False


def _copy_listed_tree(source: Path, dest: Path) -> "tuple[int, str | None]":
    """Copy ``git ls-files -co --exclude-standard`` of ``source`` into ``dest``.

    Returns (files copied, error). A listed path that is gone from disk (a
    tracked deletion) is skipped; a symlink is copied as a symlink, or as its
    target's content where symlinks cannot be created. The profile's writes
    into the copy replace a symlinked file instead of following it and refuse
    a directory that resolves outside the copy, so a kept symlink never
    carries a write out of the temporary repository."""
    import shutil
    try:
        listing = _run_tree_kill(
            ["git", "-C", str(source), "ls-files", "-z", "-co", "--exclude-standard"],
            capture_output=True, timeout=_PROFILE_GIT_TIMEOUT_SECONDS, env=_git_env(),
        )
    except Exception as exc:  # noqa: BLE001
        return 0, f"git ls-files failed: {exc}"
    if listing.returncode != 0:
        detail = listing.stderr.decode("utf-8", "replace") if isinstance(listing.stderr, bytes) else listing.stderr
        return 0, f"git ls-files failed: {(detail or '').strip()}"
    raw = listing.stdout if isinstance(listing.stdout, bytes) else listing.stdout.encode("utf-8")
    copied = 0
    for rel in sorted({p for p in raw.decode("utf-8", "surrogateescape").split("\0") if p}):
        src = source / rel
        dst = dest / rel
        if not os.path.lexists(src) or (src.is_dir() and not src.is_symlink()):
            continue
        if _beneath_copied_symlink(dest, dst):
            # A listed file under a directory the copy already holds as a
            # symlink (a tracked directory replaced on disk by a link): the
            # link carries what the working tree shows, and writing through
            # it could land outside the temporary repository.
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        if src.is_symlink():
            try:
                os.symlink(os.readlink(src), dst)
                copied += 1
                continue
            except OSError:
                if not src.exists():
                    continue
        shutil.copy2(src, dst)
        copied += 1
    return copied, None


def _profile_run_report(output: str) -> "list[dict]":
    """Per-file results parsed from the copy's focused-run output: name,
    status, tests, failures and errors (``None`` when the file has no unittest
    summary, for example a timeout), sorted by failures plus errors, then name.

    The progress lines are read only before the first failure block and each
    block only up to the runner's closing summary, so test output that quotes
    runner-style lines is never counted."""
    closing = list(_PROFILE_CLOSING_RE.finditer(output))
    body = output[:closing[-1].start()] if closing else output
    headers = list(_PROFILE_FAILED_HEADER_RE.finditer(body))
    progress = body[:headers[0].start()] if headers else body
    rows: dict[str, dict] = {}
    for match in _PROFILE_PROGRESS_RE.finditer(progress):
        rows[match.group(1)] = {"name": match.group(1), "tests": int(match.group(2)),
                                "status": match.group(3), "failures": 0, "errors": 0}
    seen: set[str] = set()
    for index, header in enumerate(headers):
        name = header.group(1)
        row = rows.get(name)
        if row is None or row["status"] != "FAIL" or name in seen:
            continue
        seen.add(name)
        end = headers[index + 1].start() if index + 1 < len(headers) else len(body)
        summaries = _PROFILE_SUMMARY_RE.findall(body[header.end():end])
        if not summaries:
            row["failures"] = row["errors"] = None
            continue
        counts = dict(re.findall(r"(\w+)=(\d+)", summaries[-1]))
        row["failures"] = int(counts.get("failures", 0))
        row["errors"] = int(counts.get("errors", 0))
    return sorted(rows.values(), key=lambda r: (-((r["failures"] or 0) + (r["errors"] or 0)), r["name"]))


def _print_profile_report(name: str, rows: "list[dict]", expected: str = "") -> None:
    """The per-file result. ``expected`` names the expected profile the
    copy's guards check, with each layer's source (change 1zima)."""
    failing = [r for r in rows if r["status"] != "ok"]
    print(f"\n{'-' * 70}")
    where = f"; expected profile: {expected}" if expected else ""
    print(f"Second-profile per-file result (profile {name!r}{where}): "
          f"{len(failing)} of {len(rows)} files failed")
    for row in failing:
        counts = ("no unittest summary" if row["failures"] is None
                  else f"failures={row['failures']} errors={row['errors']}")
        print(f"  {row['name']:<52} {row['tests']:>5} tests  {counts}")
    total = sum((r["failures"] or 0) + (r["errors"] or 0) for r in failing)
    print(f"Total failures and errors: {total} in {len(failing)} files; "
          f"{len(rows) - len(failing)} files passed")


def _remove_work_tree(path: Path) -> None:
    """Remove the run's temporary tree, read-only entries included.

    Git writes its object files read-only, and on Windows ``rmtree`` cannot
    delete a read-only file, so a plain ``ignore_errors`` removal would leave
    the whole copy behind. The retry clears the read-only bit on the entry and
    makes its parent writable (a read-only directory blocks deleting its
    entries on POSIX), the pattern ``setup_index`` uses for the venv."""
    import shutil
    import stat

    def _clear_readonly_and_retry(func, entry, _exc):
        try:
            os.chmod(os.path.dirname(entry) or ".", stat.S_IRWXU)
            os.chmod(entry, stat.S_IWRITE | stat.S_IREAD | (stat.S_IXUSR if os.path.isdir(entry) else 0))
            func(entry)
        except OSError:
            pass

    kwargs = ({"onexc": _clear_readonly_and_retry} if sys.version_info >= (3, 12)
              else {"onerror": _clear_readonly_and_retry})
    if os.path.lexists(path):
        shutil.rmtree(path, **kwargs)


def _child_runner_env(profile_env: "dict[str, str] | None" = None) -> dict:
    """The copy's runner environment: UTF-8, no bytecode, and no inherited
    ``GIT_*`` repository selection, so its tests read the temporary repository.
    ``profile_env`` names the run-mode profile (change 1zima:
    ``WAVEFOUNDRY_TEST_PROFILE``), so the copy's guards expect the profile
    the run applied."""
    env = subprocess_util.utf8_child_env({k: v for k, v in os.environ.items() if not k.startswith("GIT_")})
    env.update(profile_env or {})
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env[_BYTECODE_CHILD_ENV] = "1"
    _apply_bytecode_prefix(env)
    return env


def _install_sigterm_as_interrupt():
    """Make SIGTERM raise ``KeyboardInterrupt`` so the run's cleanup runs;
    returns the previous handler, or ``None`` when not installed (Windows, or
    not the main thread)."""
    import signal
    import threading

    if os.name == "nt" or not hasattr(signal, "SIGTERM") or threading.current_thread() is not threading.main_thread():
        return None

    def _interrupt(_signum, _frame):
        raise KeyboardInterrupt

    return signal.signal(signal.SIGTERM, _interrupt)


def _restore_sigterm(previous) -> None:
    if previous is not None:
        import signal
        signal.signal(signal.SIGTERM, previous)


def _profile_run_in(work: Path, name: str, profile: dict, profiles, scripts_rel: Path,
                    selectors: "list[str]", state: dict) -> "tuple[int, str, bool]":
    """Copy, apply, commit and run inside ``work``: (rc, output, ran). The
    child process is kept in ``state['proc']`` so the caller can end it."""
    repo = work / "repo"
    repo.mkdir()
    copied, error = _copy_listed_tree(_REPO_ROOT, repo)
    if error is not None:
        print(f"run_tests: {error}", file=sys.stderr)
        return 1, "", False
    scripts = repo / scripts_rel
    copied_tests = sorted((scripts / "tests").glob("test_*.py"))
    names = [p.name for p in copied_tests]
    if selectors:
        selected, error = _validate_focus_selectors(selectors, copied_tests)
        if error is not None:
            print(f"run_tests: {error}", file=sys.stderr)
            return 2, "", False
        names = [p.name for p in selected]
    try:
        loaded = profiles.apply_profile(scripts, profile, repo_root=repo, python=_test_runner_python())
    except profiles.ProfileInvalid as exc:
        print(f"run_tests: profile {name!r} does not apply: {exc}", file=sys.stderr)
        return 1, "", False
    try:
        readme = profiles.write_waves_readme(
            repo, vocabulary=loaded["vocabulary_profile"], layout=loaded["record_paths"])
    except profiles.ProfileInvalid as exc:
        print(f"run_tests: profile {name!r} does not apply: {exc}", file=sys.stderr)
        return 1, "", False
    # No background gc or maintenance: it could outlive the run and hold the tree.
    git = ["git", "-C", str(repo), "-c", "user.name=wf-profile-run",
           "-c", "user.email=wf-profile-run@localhost", "-c", "commit.gpgsign=false",
           "-c", "gc.auto=0", "-c", "maintenance.auto=false"]
    for args in (["init", "-q"], ["add", "-A"],
                 ["commit", "-q", "--no-verify", "-m", f"Second-profile run ({name})"]):
        done = _run_tree_kill(git + args, capture_output=True, text=True,
                              timeout=_PROFILE_GIT_TIMEOUT_SECONDS, env=_git_env())
        if done.returncode != 0:
            print(f"run_tests: git {args[0]} failed in the temporary repository: "
                  f"{(done.stderr or '').strip()}", file=sys.stderr)
            return 1, "", False
    print(
        f"Copied {copied} files into a temporary git repository; applied profile {name!r}; "
        f"waves root {loaded['record_paths']['WAVES_ROOT']} (README {readme.relative_to(repo).as_posix()}).",
        flush=True,
    )
    cmd = [_test_runner_python(), "-B", str(scripts / "run_tests.py")]
    if state.get("qualification"):
        state["report_path"] = ".wavefoundry/cache/qualification/profile.json"
        state["loaded_profile"] = loaded
        cmd += ["--qualification-report", ".wavefoundry/cache/qualification/profile.json"]
    for test_name in names:
        cmd += ["--file", test_name]
    # Its own process group, so the cleanup can end the runner and its workers together.
    group = ({"creationflags": int(getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))}
             if os.name == "nt" else {"start_new_session": True})
    proc = subprocess.Popen(cmd, cwd=str(repo), env=_child_runner_env({profiles.TEST_PROFILE_ENV: name}),
                            stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, encoding="utf-8", errors="replace", **group)
    state["proc"] = proc
    lines: list[str] = []
    assert proc.stdout is not None
    for line in proc.stdout:
        sys.stdout.write(line)
        sys.stdout.flush()
        lines.append(line)
    rc = proc.wait()
    if state.get("qualification"):
        import qualification_report
        try:
            state["report"] = qualification_report.read_report(repo, state["report_path"])
        except (ValueError, OSError) as exc:
            state["report_error"] = str(exc)[:256]
    return rc, "".join(lines), True


def _run_profile(name: str, selectors: "list[str]", qualification_path=None, *, qualify=False) -> int:
    """The second-profile run (change 1zim1, Requirement 4)."""
    import tempfile
    # The runner is test infrastructure, so it may use the test support's
    # profile helpers; production code never imports them.
    from tests import record_layout_support as profiles

    error = _selector_format_error(selectors)
    if error is not None:
        print(f"run_tests: {error}", file=sys.stderr)
        return 2
    try:
        profile = profiles.load_profile(name)
        # What the copy's guards will expect (change 1zima): the base (the
        # active asset, else the shipped defaults) with this profile over it.
        expected = profiles.expected_profile({profiles.TEST_PROFILE_ENV: name}).describe()
    except profiles.ProfileInvalid as exc:
        print(f"run_tests: {exc}", file=sys.stderr)
        return 2
    try:
        scripts_rel = _SCRIPT_DIR.relative_to(_REPO_ROOT)
    except ValueError:
        print(f"run_tests: {_SCRIPT_DIR} is not inside {_REPO_ROOT}", file=sys.stderr)
        return 2
    receipt_before = _CACHE_FILE.read_bytes() if _CACHE_FILE.exists() else None
    discovered = sorted(p.name for p in (_SCRIPT_DIR / "tests").glob("test_*.py"))
    scope = {"kind": "diagnostic" if selectors else "full", "discovered_workers": discovered}
    if qualify:
        scope = profiles.qualification_scope(name, _SCRIPT_DIR)
        selectors = scope.get("selected_workers", discovered)
        print(f"Compatibility scope: {len(selectors)} of {len(discovered)} files "
              f"({'reviewed inventory' if scope['kind'] == 'compatibility' else 'full fallback: coverage unproven'}).", flush=True)
    print(_PROFILE_NOT_EVIDENCE.format(name=name), flush=True)
    print(f"Expected profile: {expected}.", flush=True)
    work = Path(tempfile.mkdtemp(prefix="wf-profile-run-"))
    state: dict = {"proc": None, "qualification": bool(qualification_path)}
    if qualification_path:
        import qualification_report
        original_hash = _hash_inputs()
    previous = _install_sigterm_as_interrupt()
    rc, output, ran = 1, "", False
    try:
        rc, output, ran = _profile_run_in(work, name, profile, profiles, scripts_rel, selectors, state)
    finally:
        proc = state["proc"]
        try:
            if proc is not None and proc.returncode is None:
                # Interrupted while the copy's runner was going: end its group, then reap it.
                subprocess_util._kill_process_tree(proc)
                proc.wait()
        finally:
            _remove_work_tree(work)
            _restore_sigterm(previous)
    receipt_after = _CACHE_FILE.read_bytes() if _CACHE_FILE.exists() else None
    if receipt_after != receipt_before:
        print(f"run_tests: {_CACHE_FILE} changed during the second-profile run", file=sys.stderr)
        rc = 1
    # Change 22qoy: the profile run never cleans the real tree, so any bytecode
    # beside the real framework sources is reported and fails the run.
    bytecode_failure = _framework_bytecode_failure(_SCRIPT_DIR.parent)
    if bytecode_failure is not None:
        print(f"run_tests: {bytecode_failure}", file=sys.stderr)
        rc = 1
    if ran:
        _print_profile_report(name, _profile_run_report(output), expected)
        print(_PROFILE_NOT_EVIDENCE.format(name=name))
    if qualification_path:
        report = state.get("report")
        if report is None:
            report = qualification_report.make_report(
                {"source_hash": original_hash, "profile": name}, selectors, [], rc, "unavailable")
        else:
            expected_workers = sorted(selectors or discovered)
            if report.get("expected_workers") != expected_workers:
                report["complete"] = False
                report["issues"] = ["profile worker inventory mismatch"]
            report["executed_identity"] = report["identity"]
            report["identity"] = {"source_hash": original_hash, "profile": name,
                                  "profile_input_hash": qualification_report.digest(profile),
                                  "applied_profile_hash": qualification_report.digest(state["loaded_profile"])}
            report["applied_profile"] = state["loaded_profile"]
            report["scope"] = scope
            report["returncode"] = rc
            if _hash_inputs() != original_hash:
                report["complete"] = False
                report["issues"] = ["original source changed during profile execution"]
        try:
            qualification_report.write_report(_REPO_ROOT, qualification_path, report)
        except (ValueError, OSError) as exc:
            print(f"run_tests: qualification report refused: {str(exc)[:256]}", file=sys.stderr)
            return 2
    return rc


def _profile_support():
    """The test support's profile helpers (test infrastructure, like this runner)."""
    if str(_SCRIPT_DIR) not in sys.path:
        sys.path.insert(0, str(_SCRIPT_DIR))
    from tests import record_layout_support
    return record_layout_support


def _stray_profile_refusal(environ=None) -> "str | None":
    """The refusal message when ``WAVEFOUNDRY_TEST_PROFILE`` is set for a run
    that can write the receipt, else ``None``. The variable is read through
    the test support's one reader."""
    profiles = _profile_support()
    name = profiles.run_mode_profile_name(environ)
    if name is None:
        return None
    return (f"run_tests: {profiles.TEST_PROFILE_ENV} is set ({name!r}); a full run writes the framework test "
            f"receipt, so it does not run under a run-mode profile. Unset {profiles.TEST_PROFILE_ENV}, or use "
            "--profile NAME (or --file NAME for a focused run).")


def _preserve_refused_run(report, after_hash):
    """Retain the failed execution, never a reconstructed or successful run."""
    import qualification_report as evidence
    try:
        if _LAST_EXECUTION_EVIDENCE is None:
            return
        before, after, strays, unverified, changed = _LAST_EXECUTION_EVIDENCE
        if (not isinstance(before, _RepoSnapshot) or not isinstance(after, _RepoSnapshot)
                or before.capture_error or after.capture_error):
            return
        observed_changes = {rel for rel in set(before.observation) | set(after.observation)
                            if before.observation.get(rel) != after.observation.get(rel)}
        # The existing guard has already proved these canonical publications.
        tolerated = sorted(rel for rel in observed_changes - set(changed)
                           if rel in before.carriers and before.carriers.get(rel) == after.carriers.get(rel))
        proof_paths = set(tolerated)
        matcher = _wave_record_matcher(before.root)
        for rel in tolerated:
            if before.carriers[rel] in {"wave", "ledger"} and matcher is not None:
                proof_paths.update({(Path(rel).parent / matcher[1]).as_posix(),
                                    (Path(rel).parent / "events.jsonl").as_posix()})
        paths = sorted(set(changed) | (observed_changes - set(tolerated)))
        report["recovery"] = {
            "version": 1, "framework_after": after_hash,
            "before": before.observation, "after": after.observation,
            "guard_changed": changed, "strays": strays, "unverified": unverified,
            "canonical_bookkeeping": tolerated,
            "canonical_evidence": {rel: {"before": _carrier_bytes(before, rel).decode("utf-8"),
                                         "after": _carrier_bytes(after, rel).decode("utf-8")}
                                   for rel in sorted(proof_paths)},
            "changes": {rel: {"before": before.editorial.get(rel), "after": after.editorial.get(rel),
                              "authority": rel in before.carriers or rel in after.carriers}
                        for rel in paths},
        }
        path = f".wavefoundry/cache/qualification/refused-{report['run_id']}.json"
        evidence.write_report(_REPO_ROOT, path, report, immutable=True)
        print(f"Preserved failed execution for inspection: {path}", flush=True)
    except (ValueError, OSError, KeyError, TypeError, UnicodeError) as exc:
        report.pop("recovery", None)
        print(f"run_tests: optional recovery evidence unavailable: {str(exc)[:256]}", file=sys.stderr)


def _tolerated_receipt_field() -> "dict | None":
    """Change 23nqu: the receipt's informational list; no gate reads it."""
    if not _LAST_TOLERATED_CHANGES:
        return None
    paths = sorted(_LAST_TOLERATED_CHANGES)
    return {"tolerated_changes": {
        "paths": paths[:_TOLERATED_RECEIPT_MAX_PATHS],
        "count": len(paths),
        "truncated": len(paths) > _TOLERATED_RECEIPT_MAX_PATHS,
    }}


def _codex_execution(started, inputs_hash):
    """Optional correlation for a wrapped launch. Never used for cache eligibility."""
    thread = os.environ.get("CODEX_THREAD_ID")
    if not started or not thread:
        return None
    try:
        import contained_files
        import honest_account_hook as hook
        if os.environ.get(hook.ENV_OPT_OUT, "").strip() == "0":
            return None
        config = json.loads(contained_files.read_contained_bytes(
            _REPO_ROOT, _REPO_ROOT / "docs/workflow-config.json", max_bytes=262144, follow_links=False))
        if not isinstance(config, dict) or config.get(hook.CONFIG_KEY) is not True:
            return None
        token = uuid.uuid4().hex
        finished = datetime.datetime.now(datetime.timezone.utc).isoformat()
        digest = hook.framework_run_digest(_REPO_ROOT, thread, token, inputs_hash, started, finished)
        return token, {"ran_at": finished, "codex_execution": {"started": started, "digest": digest}}
    except (OSError, ValueError, ImportError, RecursionError):
        return None


def _publish_default_success(report, inputs_hash, results, *, started=None):
    """Share receipt publication ownership with reconciliation, after workers."""
    import qualification_report
    lock, error = _acquire_run_lock()
    if error:
        print(f"run_tests: green receipt publication refused: {error}", file=sys.stderr)
        return 1
    try:
        if _hash_inputs() != inputs_hash:
            print("FRAMEWORK INPUTS CHANGED BEFORE RECEIPT PUBLICATION: no new green receipt.", file=sys.stderr)
            return 1
        execution = _tolerated_receipt_field() or {}
        correlation = _codex_execution(started, inputs_hash)
        if correlation:
            execution.update(correlation[1])
        _write_cache(inputs_hash, sum(r.test_count for r in results), {r.name: r.elapsed_s for r in results},
                     execution=execution or None)
        if correlation:
            print(f"wf-run:{correlation[0]}")
        try:
            qualification_report.validate(report)
            qualification_report.write_report(_REPO_ROOT, qualification_report.LAST_DEFAULT, report)
        except (ValueError, OSError, KeyError, TypeError) as exc:
            # Optional detail retains its existing nonfatal meaning.
            print(f"run_tests: default qualification detail unavailable: {str(exc)[:256]}", file=sys.stderr)
        return 0
    finally:
        _release_run_lock(lock)


def _closed_gate_delta(old, new):
    """Only known enabled booleans may change, strictly true to false."""
    from wf_server.edit_gate_handlers import _VALID_GATES
    import qualification_report as evidence
    def unique_object(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate gate configuration key")
            result[key] = value
        return result
    before, after = (json.loads(value, object_pairs_hook=unique_object) for value in (old, new))
    if not isinstance(before, dict) or not isinstance(after, dict) or before.keys() != after.keys():
        return False
    changed = False
    for key in before:
        if evidence.digest(before[key]) == evidence.digest(after[key]):
            continue
        left, right = before[key], after[key]
        if (key not in _VALID_GATES or not isinstance(left, dict) or not isinstance(right, dict)
                or left.get("enabled") is not True or right.get("enabled") is not False
                or evidence.digest({k: v for k, v in left.items() if k != "enabled"})
                != evidence.digest({k: v for k, v in right.items() if k != "enabled"})):
            return False
        changed = True
    return changed


def _inspect_reconciliation(path):
    """Recompute all eligibility and binding facts; never invoke a worker."""
    import qualification_report as evidence
    original = evidence.read_report(_REPO_ROOT, path)
    if original.get("returncode") != 1 or original.get("availability") != "executed":
        raise ValueError("not a preserved failed execution")
    # Validate the worker facts separately from the original guard exit.
    workers = dict(original, returncode=0)
    evidence.validate(workers)
    expected = sorted(p.name for p in _TESTS_DIR.glob("test_*.py"))
    if (not expected or original.get("expected_workers") != expected
            or original.get("scope") != {"kind": "full", "discovered_workers": expected}):
        raise ValueError("not a complete current canonical worker inventory")
    recovery = original.get("recovery")
    if not isinstance(recovery, dict) or recovery.get("version") != 1:
        raise ValueError("prospective recovery evidence unavailable")
    identity = original.get("identity")
    if (identity != {"source_hash": _hash_inputs(), "profile": "default"}
            or recovery.get("framework_after") != identity["source_hash"]):
        raise ValueError("framework inputs changed; this execution cannot qualify current code")
    if recovery.get("strays") != [] or recovery.get("unverified") != "":
        raise ValueError("stray artifacts or unverifiable repository observation")
    before, after = recovery.get("before"), recovery.get("after")
    if (not isinstance(before, dict) or not isinstance(after, dict)
            or not before or max(len(before), len(after)) > _RECONCILIATION_MAX_PATHS):
        raise ValueError("missing or excessive content-hash observation")
    for manifest in (before, after):
        for rel, item in manifest.items():
            if (not isinstance(rel, str) or len(rel) > evidence.MAX_FIELD
                    or Path(rel).is_absolute() or ".." in Path(rel).parts):
                raise ValueError("invalid observed path")
            if item is not None and (not isinstance(item, dict) or item.get("kind") not in ("regular", "special")
                    or (item["kind"] == "regular" and (type(item.get("mode")) is not int
                        or not isinstance(item.get("digest"), str)
                        or not re.fullmatch(r"[0-9a-f]{64}", item["digest"])) )):
                raise ValueError("missing content-hash proof")
    guard_changed = recovery.get("guard_changed")
    if (not isinstance(guard_changed, list) or not guard_changed
            or any(not isinstance(rel, str) for rel in guard_changed)):
        raise ValueError("no exact guard-refused paths")
    tolerated = recovery.get("canonical_bookkeeping")
    if not isinstance(tolerated, list) or any(not isinstance(rel, str) for rel in tolerated):
        raise ValueError("missing canonical bookkeeping disposition")
    proof = recovery.get("canonical_evidence")
    if not isinstance(proof, dict):
        raise ValueError("canonical bookkeeping proof unavailable")
    old_records = _RepoSnapshot(_REPO_ROOT, _carrier_kinds(_REPO_ROOT, set(before)))
    new_records = _RepoSnapshot(_REPO_ROOT, _carrier_kinds(_REPO_ROOT, set(after)))
    for rel, pair in proof.items():
        if not isinstance(pair, dict) or rel not in old_records.carriers or rel not in new_records.carriers:
            raise ValueError("invalid canonical bookkeeping proof")
        for snapshot, manifest, endpoint in ((old_records, before, "before"), (new_records, after, "after")):
            text = pair.get(endpoint)
            item = manifest.get(rel)
            if (not isinstance(text, str) or not isinstance(item, dict) or item.get("kind") != "regular"
                    or hashlib.sha256(text.encode()).hexdigest() != item.get("digest")):
                raise ValueError("canonical bookkeeping endpoint proof mismatch")
            snapshot[rel] = (len(text.encode()), 0, text.encode())
    proved = _bookkeeping_changes(old_records, new_records, set(tolerated))
    proved.update(rel for rel in tolerated if old_records.carriers.get(rel) == "wave"
                  and _projection_only_change(old_records.get(rel), new_records.get(rel)))
    if proved != set(tolerated):
        raise ValueError("canonical bookkeeping was not proved by existing classifiers")
    changed = sorted(set(guard_changed) | ({rel for rel in set(before) | set(after)
                                          if before.get(rel) != after.get(rel)} - set(tolerated)))
    changes = recovery.get("changes")
    if not isinstance(changes, dict) or sorted(changes) != changed:
        raise ValueError("missing exact changed-path evidence")
    dispositions = {}
    differences = {}
    for rel in changed:
        b, a, delta = before.get(rel), after.get(rel), changes[rel]
        if (not isinstance(b, dict) or not isinstance(a, dict) or b.get("kind") != "regular"
                or a.get("kind") != "regular" or b.get("mode") != a.get("mode")
                or not isinstance(delta, dict) or delta.get("authority") is not False):
            raise ValueError(f"added/deleted, linked, authority or mode change refused: {rel}")
        old, new = delta.get("before"), delta.get("after")
        if (not isinstance(old, str) or not isinstance(new, str)
                or max(len(old.encode()), len(new.encode())) > _RECONCILIATION_DOC_BYTES
                or hashlib.sha256(old.encode()).hexdigest() != b["digest"]
                or hashlib.sha256(new.encode()).hexdigest() != a["digest"]):
            raise ValueError(f"exact before/after text unavailable: {rel}")
        if rel == _GUARD_OVERRIDES_REL:
            if not _closed_gate_delta(old, new):
                raise ValueError("gate change is not exclusively known boolean gate closure")
            dispositions[rel] = "known-gate-closure"
        elif rel.startswith("docs/") and Path(rel).suffix == ".md":
            dispositions[rel] = "operator-reviewed-editorial"
        else:
            raise ValueError(f"not eligible documentation: {rel}")
        differences[rel] = {"before": old, "after": new, "diff": "".join(difflib.unified_diff(
            old.splitlines(keepends=True), new.splitlines(keepends=True), fromfile=f"before/{rel}", tofile=f"after/{rel}"))}
    current = repo_state_snapshot()
    if (not isinstance(current, _RepoSnapshot) or current.capture_error
            or current.observation != after):
        raise ValueError("repository content changed since the preserved observation")
    # Re-derive authority from the current layout rather than trusting a label.
    if any(rel in current.carriers for rel in changed):
        raise ValueError("canonical authority is not editorial documentation")
    if any(rel not in current.carriers or rel in guard_changed for rel in tolerated):
        raise ValueError("unproved canonical bookkeeping disposition")
    ran_at = original.get("ran_at")
    if not isinstance(ran_at, str) or datetime.datetime.fromisoformat(ran_at).tzinfo is None:
        raise ValueError("original execution time unavailable")
    binding = {"original_digest": evidence.digest(original), "run_id": original["run_id"],
               "observation": current.observation, "dispositions": dispositions}
    return original, {"eligible": True, "run_id": original["run_id"], "token": evidence.digest(binding),
                      "differences": differences, "dispositions": dispositions}


def _reconcile(opts):
    """One inspect/accept operation under the existing supported-writer locks."""
    import qualification_report as evidence
    global _RECONCILIATION_CAPTURE, _RECONCILIATION_REMAINING_BYTES
    previous_capture = _RECONCILIATION_CAPTURE
    previous_budget = _RECONCILIATION_REMAINING_BYTES
    lock = None
    try:
        _RECONCILIATION_CAPTURE = True
        # Inspection only needs fresh content hashes, not a second text archive.
        _RECONCILIATION_REMAINING_BYTES = 0
        lock, error = _acquire_run_lock()
        if error:
            raise ValueError(error)
        with _observation_lock(_REPO_ROOT):
            original, inspection = _inspect_reconciliation(opts["reconcile"])
            token, note = opts["accept"], opts["operator_reviewed"]
            if token is None:
                print(json.dumps(dict(inspection, token_notice=(
                    "The token binds inspected inputs; it proves neither operator identity nor authorization. "
                    "Acceptance requires the operator's explicit editorial-review instruction."
                )), sort_keys=True))
                return 0
            if token != inspection["token"]:
                raise ValueError("inspection binding changed or acceptance token does not match")
            if not isinstance(note, str) or not note.strip() or len(note) > evidence.MAX_FIELD:
                raise ValueError("explicit bounded operator editorial-review attestation required")
            acceptance_id = evidence.digest({"token": token, "operator_reviewed": note})
            annotation = {"acceptance_id": acceptance_id, "token": token, "operator_reviewed": note,
                          "original_run_id": original["run_id"], "original_returncode": original["returncode"],
                          "original_report": str(evidence.output_path(_REPO_ROOT, opts["reconcile"]).relative_to(_REPO_ROOT.resolve())),
                          "original_digest": evidence.digest(original), "dispositions": inspection["dispositions"]}
            cache = _read_cache()
            if cache and cache.get("reconciliation") != annotation:
                timestamp = cache.get("ran_at")
                if (not isinstance(timestamp, str) or datetime.datetime.fromisoformat(timestamp).tzinfo is None
                        or datetime.datetime.fromisoformat(timestamp) >= datetime.datetime.fromisoformat(original["ran_at"])):
                    raise ValueError("newer or ambiguous unrelated receipt must not be replaced")
            try:
                retained = evidence.read_report(_REPO_ROOT, evidence.LAST_DEFAULT)
            except FileNotFoundError:
                retained = None
            if retained and retained.get("reconciliation") != annotation and retained.get("ran_at"):
                retained_at = datetime.datetime.fromisoformat(retained["ran_at"])
                if retained_at.tzinfo is None or retained_at >= datetime.datetime.fromisoformat(original["ran_at"]):
                    raise ValueError("newer or ambiguous unrelated detail must not be replaced")
            accepted = dict(original, returncode=0, reconciliation=annotation)
            accepted.pop("recovery", None)
            evidence.validate(accepted)
            accepted_path = f".wavefoundry/cache/qualification/accepted-{acceptance_id}.json"
            # Recheck after validation, immediately adjacent to publication.
            rechecked, latest = _inspect_reconciliation(opts["reconcile"])
            if latest["token"] != token or rechecked != original:
                raise ValueError("inspection changed before publication")
            evidence.write_report(_REPO_ROOT, accepted_path, accepted, immutable=True)
            evidence.write_report(_REPO_ROOT, evidence.LAST_DEFAULT, accepted)
            _write_cache(original["identity"]["source_hash"], sum(row["tests"] for row in original["workers"]),
                         execution={"ran_at": original["ran_at"], "run_id": original["run_id"], "reconciliation": annotation})
            receipt = _read_cache()
            if (not receipt or receipt.get("reconciliation") != annotation
                    or receipt.get("run_id") != original["run_id"] or receipt.get("result") != "ok"
                    or receipt.get("inputs_hash") != original["identity"]["source_hash"]
                    or evidence.read_report(_REPO_ROOT, evidence.LAST_DEFAULT) != accepted):
                raise ValueError("acceptance publication incomplete; retry the same inspected acceptance")
            print(json.dumps({"accepted": True, "run_id": original["run_id"],
                              "acceptance_id": acceptance_id, "original_returncode": 1}, sort_keys=True))
            return 0
    except (ValueError, OSError, RuntimeError, KeyError, TypeError, AttributeError) as exc:
        print(json.dumps({"eligible": False, "reason": str(exc)[:512]}, sort_keys=True))
        return 1
    finally:
        _RECONCILIATION_CAPTURE = previous_capture
        _RECONCILIATION_REMAINING_BYTES = previous_budget
        if lock is not None:
            _release_run_lock(lock)


def main() -> int:
    global _QUALIFICATION_REQUESTED
    # Strict mode validation first (Requirement 9 of 1tm6d): every flag is
    # parsed and validated before any input hashing, cache, or timing read.
    try:
        opts = _parse_args(sys.argv)
    except _UsageError as exc:
        print(f"run_tests: {exc}", file=sys.stderr)
        return 2

    if opts["help"]:
        print(_USAGE, end="")
        return 0
    if opts["reconcile"] is not None:
        return _reconcile(opts)
    started = datetime.datetime.now(datetime.timezone.utc).isoformat()

    # Change 1zyv1: configure here, never at import (the close gate borrows this
    # module in-process). A top-level run warms the cache and prunes its temp
    # mirrors; a read-only child does neither and receives no prefix.
    global _BYTECODE_PREFIX
    _BYTECODE_PREFIX, top_level = _configure_bytecode_cache()
    if top_level and _BYTECODE_PREFIX:
        _warm_bytecode_cache(_BYTECODE_PREFIX)
    previous_qualification = _QUALIFICATION_REQUESTED
    try:
        return _main(opts, started=started)
    finally:
        _QUALIFICATION_REQUESTED = previous_qualification
        if top_level and _BYTECODE_PREFIX:
            _remove_bytecode_temp_mirrors(_BYTECODE_PREFIX)


def _main(opts: dict, *, started=None) -> int:
    global _QUALIFICATION_REQUESTED, _RECONCILIATION_CAPTURE, _LAST_EXECUTION_EVIDENCE, _RECONCILIATION_REMAINING_BYTES
    qualification_path = opts.get("qualification_report")
    _QUALIFICATION_REQUESTED = bool(qualification_path)
    if qualification_path:
        import qualification_report
        try:
            requested = qualification_report.output_path(_REPO_ROOT, qualification_path)
            if requested == _REPO_ROOT / qualification_report.LAST_DEFAULT:
                raise ValueError("last-default.json is runner-owned; request a different report path")
            path = Path(qualification_path)
            if not path.is_absolute():
                path = _REPO_ROOT / path
            if path.exists():
                qualification_report.read_report(_REPO_ROOT, path)
        except (ValueError, OSError) as exc:
            print(f"run_tests: qualification report refused: {str(exc)[:256]}", file=sys.stderr)
            return 2
    if opts.get("qualify_profile") is not None:
        return _run_profile(opts["qualify_profile"], [], qualification_path, qualify=True)
    if opts["profile"] is not None:
        if qualification_path:
            return _run_profile(opts["profile"], opts["files"], qualification_path)
        return _run_profile(opts["profile"], opts["files"])

    if not opts["files"] and opts["schedule_control"] is None:
        # A run that can write the receipt (change 1zima, Requirement 10):
        # refused before anything is hashed, read or run while a run-mode
        # profile is named, so a stray variable never yields a green receipt.
        refusal = _stray_profile_refusal()
        if refusal is not None:
            print(refusal, file=sys.stderr)
            return 2

    test_files = sorted(_TESTS_DIR.glob("test_*.py"))

    if opts["files"]:
        selected, error = _validate_focus_selectors(opts["files"], test_files)
        if error is not None:
            print(f"run_tests: {error}", file=sys.stderr)
            return 2
        # Focused diagnostic run (Requirements 8/9 of 1tm6d): same lock,
        # subprocess, environment, timeout, and artifact-guard path as a full
        # run, but no hash/cache/timing seam is ever reached and nothing is
        # persisted — focused output is never delivery evidence.
        print(
            f"FOCUSED diagnostic run ({len(selected)} of {len(test_files)} test files) — "
            "not delivery evidence; the full-suite cache is untouched.",
            flush=True,
        )
        identity = ({"source_hash": _hash_inputs(), "profile": os.environ.get("WAVEFOUNDRY_TEST_PROFILE", "default")}
                    if qualification_path else None)
        rc, _results = _execute_files(selected)
        if qualification_path:
            return _publish_qualification(qualification_path, identity, selected, _results, rc,
                                          scope={"kind": "diagnostic", "discovered_workers": [p.name for p in test_files]})
        return rc

    if opts["schedule_control"] is not None:
        return _run_schedule_control(opts["schedule_control"], opts["timings_file"], test_files)

    # Ordinary complete run. Compute the hash once — before any test execution —
    # so the cache entry always reflects the state that caused the run, not
    # post-run file changes.
    inputs_hash = _hash_inputs()
    # Exact detail is captured once during the canonical run, even when its
    # caller did not anticipate a later package request. This does not change
    # receipt authority or enable reports for focused/schedule/profile runs.
    _QUALIFICATION_REQUESTED = True
    import qualification_report

    # One cache read per ordinary run (Requirement 3 of 1tm6d). Only a matching
    # inputs_hash with result "ok" authorizes a skip. The advisory durations_s
    # map is validated independently and survives a hash mismatch and
    # --no-cache as scheduling input — never as skip or pass authority.
    cache = _read_cache()
    if not opts["no_cache"] and cache is not None:
        hit = _cache_hit(inputs_hash, cache)
        if hit:
            ts = hit.get("ran_at", "")[:19].replace("T", " ")
            print(
                f"Tests current — {hit.get('test_count', '?')} passed"
                + (f" at {ts} UTC" if ts else "")
                + ". Run with --no-cache to force."
            )
            if qualification_path:
                identity = {"source_hash": inputs_hash, "profile": "default"}
                old = _reusable_default_detail(identity, test_files, qualification_path)
                if old:
                    old["availability"] = "reused"
                    try:
                        qualification_report.write_report(_REPO_ROOT, qualification_path, old)
                    except (ValueError, OSError) as exc:
                        print(f"run_tests: qualification report refused: {str(exc)[:256]}", file=sys.stderr)
                        return 2
                    print("Qualification detail reused from exact matching executed report.")
                else:
                    published = _publish_qualification(qualification_path, identity, test_files, [], 0, "unavailable")
                    if published:
                        return published
                    print("Qualification executed detail unavailable; use --no-cache for an authorized qualifying run.")
            return 0
    durations = _validated_durations(cache, test_files)

    # Production order: guard files first (wave 24jwg, change 24jwe), then the
    # alphabetical order the 1tm6d control comparison measured. Schedule-control
    # modes keep their own orders, so `--schedule-control alphabetical` no longer
    # matches production exactly.
    order = _guard_first(_schedule_order(test_files, durations, "alphabetical"))
    ran_at = datetime.datetime.now(datetime.timezone.utc).isoformat()
    _LAST_EXECUTION_EVIDENCE = None
    previous_capture = _RECONCILIATION_CAPTURE
    previous_budget = _RECONCILIATION_REMAINING_BYTES
    try:
        _RECONCILIATION_CAPTURE = True
        _RECONCILIATION_REMAINING_BYTES = _RECONCILIATION_TOTAL_BYTES
        rc, results = _execute_files(order)
    finally:
        _RECONCILIATION_CAPTURE = previous_capture
        _RECONCILIATION_REMAINING_BYTES = previous_budget
    after_hash = _hash_inputs()
    if rc == 0 and after_hash != inputs_hash:
        print("FRAMEWORK INPUTS CHANGED DURING THE TEST RUN: no new green receipt; rerun after material inputs settle.", file=sys.stderr)
        rc = 1
    report = qualification_report.make_report(
        {"source_hash": inputs_hash, "profile": "default"}, [p.name for p in order], results, rc)
    report["ran_at"] = ran_at
    if rc != 0:
        _preserve_refused_run(report, after_hash)
    if rc == 0:
        rc = _publish_default_success(report, inputs_hash, results, started=started)
        report["returncode"] = rc
    if qualification_path:
        return _write_qualification_report(qualification_path, report, rc)
    return rc


def _reusable_default_detail(identity, files, requested_path):
    """Called only behind a current green receipt; never starts a worker."""
    import qualification_report
    expected = [p.name for p in files]
    for path in (qualification_report.LAST_DEFAULT, requested_path):
        try:
            report = qualification_report.read_report(_REPO_ROOT, path)
            qualification_report.validate(report)
            if (report.get("identity") == identity and report.get("expected_workers") == expected
                    and report.get("scope") == {"kind": "full", "discovered_workers": expected}):
                return report
        except (ValueError, OSError, KeyError, TypeError):
            pass
    return None


def _publish_qualification(path, identity, files, results, rc, availability="executed", *, scope=None):
    import qualification_report
    report = qualification_report.make_report(identity, [p.name for p in files], results, rc, availability, scope=scope)
    return _write_qualification_report(path, report, rc)


def _write_qualification_report(path, report, rc):
    import qualification_report
    try:
        qualification_report.write_report(_REPO_ROOT, path, report)
    except (ValueError, OSError) as exc:
        print(f"run_tests: qualification report refused: {str(exc)[:256]}", file=sys.stderr)
        return 2
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
