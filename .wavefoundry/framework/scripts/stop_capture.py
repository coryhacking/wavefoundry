#!/usr/bin/env python3
"""Capture wave progress, stale handoff and dirty paths at main-session Stop."""

from __future__ import annotations

import sys
if __name__ == "__main__" or sys.pycache_prefix is None:
    sys.dont_write_bytecode = True

import os
import time
from pathlib import Path

# The coordinator puts the owning scripts directory on sys.path.
try:
    import subprocess_util as _wf_subprocess_util
except Exception:
    _wf_subprocess_util = None
# Wave 1y0gz: the waves root comes from the stdlib-only record-layout resolver, guarded the
# same way. Without it the hook still finds a root by its `.wavefoundry/` marker and reports
# no active wave (capture-only, never a failure).
try:
    import record_paths as _wf_record_paths
except Exception:
    _wf_record_paths = None
# Wave 1z8mm: the record filename and id key come from the vocabulary profile at runtime,
# guarded the same way (record_paths imports it, so without it there is no active wave).
try:
    import vocabulary_profile as _wf_vocab
except Exception:
    _wf_vocab = None
try:
    from wave_lint_lib.constants import OPEN_CONTAINER_STATUSES as _wf_open_statuses
except Exception:
    _wf_open_statuses = frozenset()
_wf_record_file = getattr(_wf_vocab, "RECORD_FILENAME", None)
_wf_id_prefix = getattr(_wf_vocab, "ID_KEY", None)


def _waves_root(root: Path) -> Path | None:
    if _wf_record_paths is None:
        return None
    try:
        return _wf_record_paths.load_record_roots(root).waves
    except Exception:
        return None


def _find_repo_root(start: Path) -> Path | None:
    cur = start.resolve()
    for cand in [cur, *cur.parents]:
        waves = _waves_root(cand)
        if (waves is not None and waves.is_dir()) or (cand / ".wavefoundry").is_dir():
            return cand
    return None


def _wave_dirs(root: Path) -> list:
    # Wave 1y0gz: the same discovery walk as the lifecycle tools (flat or nested per the
    # `record_paths` constants), guarded the same way as the root lookup.
    if _wf_record_paths is None:
        return []
    try:
        return list(_wf_record_paths.discover_wave_dirs(root))
    except Exception:
        return []


def _active_wave(root: Path):
    if _wf_record_file is None:
        return None
    opened = []
    for wave_dir in _wave_dirs(root):
        wave_md = wave_dir / _wf_record_file
        try:
            text = wave_md.read_text(encoding="utf-8")
        except Exception:
            continue
        status = ""
        wave_id = wave_dir.name
        for line in text.splitlines():
            # Skip prose without lowercasing whole historical records.
            if ":" not in line:
                continue
            s = line.lstrip()
            if s[:7].lower() == "status:":
                status = s.split(":", 1)[1].strip().lower()
            elif _wf_id_prefix and s.startswith(_wf_id_prefix + ":"):
                wave_id = s.split(":", 1)[1].strip().strip("`")
        if status in _wf_open_statuses:
            opened.append((wave_id, wave_dir))
    if len(opened) > 1:
        raise ValueError("Multiple waves are open; supply an explicit wave ID.")
    return opened[0] if opened else None


def _ac_progress(wave_dir: Path):
    done = total = 0
    for md in sorted(wave_dir.glob("*.md")):
        if md.name == _wf_record_file:
            continue
        try:
            for line in md.read_text(encoding="utf-8").splitlines():
                st = line.strip()
                if st.startswith("- [ ] AC") or st.startswith("- [] AC"):
                    total += 1
                elif st.startswith("- [x] AC") or st.startswith("- [X] AC"):
                    total += 1
                    done += 1
        except Exception:
            continue
    return done, total


def _git_dirty_count(root: Path, deadline: float | None) -> int | None:
    try:
        timeout = 5 if deadline is None else min(5, deadline - time.monotonic())
        if timeout <= 0:
            return None
        if _wf_subprocess_util is None:
            return None
        # A parent Git command can export a different checkout or index.
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_") or k.upper() in (
            "GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM", "GIT_CONFIG_NOSYSTEM",
        )}
        env["GIT_CEILING_DIRECTORIES"] = str(root.parent)
        out = _wf_subprocess_util.run_with_tree_kill(
            ["git", "-C", str(root), "status", "--porcelain"],
            capture_output=True, text=True, timeout=timeout, env=env,
        )
        if out.returncode != 0:
            return None
        return len([ln for ln in out.stdout.splitlines() if ln.strip()])
    except Exception:
        return None


def _handoff_stale(root: Path, wave_dir: Path | None) -> bool | None:
    handoff = root / "docs" / "agents" / "session-handoff.md"
    if not handoff.is_file() or wave_dir is None:
        return None
    try:
        hf = handoff.stat().st_mtime
        newest = max(
            (p.stat().st_mtime for p in wave_dir.glob("*.md")), default=0.0
        )
        return newest > hf
    except Exception:
        return None


def main(root: Path | None = None, deadline: float | None = None) -> int:
    try:
        if root is None:
            root = _find_repo_root(Path(os.getcwd()))
        if root is None:
            return 0
        capture = root / ".wavefoundry" / "logs" / "last-session-capture.md"
        # A concurrent Stop may have published a newer snapshot. Replace only
        # the entry we observed, and never follow a link out of the logs folder.
        try:
            entry = capture.lstat()
            identity = (entry.st_dev, entry.st_ino)
        except FileNotFoundError:
            identity = None
        try:
            wave = _active_wave(root)
        except ValueError as exc:
            print(f"[wavefoundry] {exc}")
            return 0
        lines = ["# Session capture", ""]
        if wave:
            wave_id, wave_dir = wave
            done, total = _ac_progress(wave_dir)
            lines.append(f"- Open wave: {wave_id}")
            if total:
                lines.append(f"- AC progress: {done}/{total} checked")
            stale = _handoff_stale(root, wave_dir)
            if stale is True:
                lines.append("- Session handoff looks STALE vs the wave — update it before stopping.")
        else:
            lines.append("- No active wave.")
        dirty = _git_dirty_count(root, deadline)
        if dirty:
            lines.append(f"- Uncommitted changes: {dirty} path(s).")
        lines.append("")
        lines.append("Learnings: record any new build/test quirk or decision discovered this")
        lines.append("session as a memory candidate (confirm before writing — never auto-saved).")
        lines.append("")
        from contained_files import write_contained_bytes
        write_contained_bytes(root, capture, ("\n".join(lines) + "\n").encode("utf-8"),
                              no_links=True, expected_identity=identity)
        return 0
    except Exception:
        # Never let a capture error block the session from ending.
        return 0


if __name__ == "__main__":
    try:
        import bytecode_cache
        bytecode_cache.configure()
    except ImportError:
        pass
    raise SystemExit(main())
