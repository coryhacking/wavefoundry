#!/usr/bin/env python3
"""Shared readers and helpers for the local dashboard server."""
from __future__ import annotations

import gzip
import json
import os
import re
import sys
import time
import zlib
import contextlib
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from itertools import groupby
from pathlib import Path
import vocabulary_profile as _vocab  # record markers are vocabulary (wave 1z8mm)
from typing import Any

import change_doc_checklist
from markdown_layout import split_table_row
import server
import subprocess_util  # shared subprocess isolation (wave 1p8gu)
import record_paths  # record roots (wave 1y0gz)
import lifecycle_gate_support  # change-id allow-list and member-doc read rule (wave 1zxo0)
import lifecycle_gates
from runtime_lock import (
    RuntimeFileLock,
    RuntimeLockBusy,
    RuntimeLockError,
    write_json_in_place,
)
from review_evidence import (
    REVIEW_EVIDENCE_SOURCE,
    canonicalize_finding_synthesis_markers,
    empty_external_finding_synthesis_section,
    parse_review_evidence_source,
    read_review_event_ledger,
    render_review_evidence_projection,
    render_review_status_projection,
    required_review_status_keys,
    review_status_display_keys,
    review_status_human_table,
    review_status_rows,
    validate_review_evidence_records,
    wave_record_closed,
    wave_record_historical,
)


_TITLE_RE = re.compile(r"^#\s+(.+)$", re.MULTILINE)
_OWNER_RE = re.compile(r"^Owner:\s+(.+)$", re.MULTILINE)
_WAVE_RE = re.compile(rf"^{_vocab.BACKREF_LABEL_RE}:\s+`([^`]+)`", re.MULTILINE)
_SECTION_RE = re.compile(r"^##\s+(.+)$", re.MULTILINE)
# Wave 1p31b (1p32k): include `~` as a valid checkbox mark for intentionally-deferred
# tasks and ACs. The dashboard renders `[~]` as a distinct third state (not done, not
# pending) and excludes `[~]` items from progress denominators.
_TASK_ITEM_START_RE = re.compile(
    r"^(?P<indent>[ \t]*)-\s+(?:(?:\[(?P<mark>[ xX~])\])\s+)?(?P<text>.+?)\s*$"
)
_AC_ITEM_START_RE = re.compile(
    r"^(?P<indent>[ \t]*)(?:-|\d+\.)\s+"
    r"(?:(?:\[(?P<mark>[ xX~])\])\s+)?(?P<text>.+?)\s*$"
)
_ANY_LIST_ITEM_RE = re.compile(r"^(?:[-+*]|\d+[.)])(?:\s+|$)")
_MARKDOWN_STRUCTURAL_LINE_RE = re.compile(
    r"^(?:#{1,6}(?:\s+|$)|>|`{3,}|~{3,}|\|)"
)
_MARKDOWN_THEMATIC_BREAK_RE = re.compile(
    r"^(?:(?:\*\s*){3,}|(?:-\s*){3,}|(?:_\s*){3,})$"
)
_MARKDOWN_TABLE_SEPARATOR_RE = re.compile(
    r"^\|?\s*:?-{3,}:?\s*(?:\|\s*:?-{3,}:?\s*)+\|?$"
)
# `---` is intentionally reserved for the section grammar's thematic-break
# boundary. Recognizing it as a Setext underline would retroactively consume
# the preceding accepted continuation; `=` is the unambiguous Setext form.
_MARKDOWN_SETEXT_UNDERLINE_RE = re.compile(r"^=+\s*$")
_ACTIVE_WAVE_RE = re.compile(r"^\*\*Active wave:\*\*\s+(.+)$", re.MULTILINE)
# Wave 1p9hl: extract the `--root` value from a process command line, quote-aware. Handles both
# `--root <value>` and `--root=<value>`, each either double-quoted (spaces allowed — the Windows
# Win32_Process.CommandLine form from subprocess.list2cmdline) or a bare whitespace-delimited token.
# Backslashes are literal (no escape handling), so Windows paths survive intact.
_ROOT_ARG_RE = re.compile(r'--root(?:=|\s+)(?:"(?P<quoted>[^"]*)"|(?P<bare>\S+))')
DASHBOARD_START_LOCK_NAME = "dashboard-start.lock"
DASHBOARD_SERVER_LOCK_NAME = "dashboard-server.lock"
# Wave 1p8pf: on native Windows `msvcrt.locking` is MANDATORY byte-range (unlike POSIX advisory
# `flock`). The server lock file IS the metadata store (wave 1p64x), and the daemon rewrites its
# metadata (incl. `url`) through a SEPARATE handle (`write_dashboard_metadata`) while holding the
# lifetime lock. If the lifetime lock covers byte 0, that separate rewrite hits ERROR_LOCK_VIOLATION
# on Windows and the daemon can never publish its `url` → the start poll false-reports `url_not_ready`.
# Locking a SENTINEL byte at a high fixed offset (far beyond any metadata length, which is small JSON
# written at byte 0+) gates concurrency without overlapping the metadata region, so the same-process
# rewrite succeeds. POSIX keeps its whole-file advisory `flock` (no offset, unchanged).
_LOCK_BYTE_OFFSET = 1 << 30  # 1 GiB — well beyond any dashboard metadata length


class DashboardLockBusy(RuntimeError):
    """Raised when another process holds a dashboard coordination lock."""


def discover_root(override: str | None = None) -> Path:
    """Discover the project root for dashboard reads."""
    if override:
        return Path(override).expanduser().resolve()
    for env_key in ("PROJECT_ROOT", "REPO_ROOT"):
        raw = os.environ.get(env_key)
        if not raw:
            continue
        candidate = Path(raw).expanduser().resolve()
        if (candidate / "docs" / "workflow-config.json").is_file():
            return candidate
    cwd = Path.cwd().resolve()
    for candidate in (cwd, *cwd.parents):
        if (candidate / "docs" / "workflow-config.json").is_file():
            return candidate
    sys.stderr.write(
        "[dashboard] WARNING: no workflow-config.json found; using cwd as project root.\n"
    )
    return cwd


def _read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        raw = path.read_bytes()
        # Wave 1p9q3 (1p9py): graph artifacts are gzip-compressed compact JSON;
        # sniff the magic bytes so this shared reader handles both formats
        # (plain JSON files — workflow-config, index-build-stats, … — are unaffected).
        if raw[:2] == b"\x1f\x8b":
            raw = gzip.decompress(raw)
        return json.loads(raw.decode("utf-8"))
    except (OSError, ValueError, EOFError, zlib.error):
        return default


# Wave 21s7b: index-compatibility refusals keep their own code so the Index dialog can tell
# "restart the dashboard" apart from "not built"; any other read failure gets a generic code.
def _store_read_diagnostic(exc: Exception) -> dict[str, Any]:
    # Wave 21rft: imported lazily; importing index_compatibility captures producer sources.
    # This runs inside a read failure's handler, so an unimportable module still yields
    # index_read_failed rather than escaping collect_health.
    try:
        from index_compatibility import INDEX_COMPATIBILITY_CODES
    except ImportError:
        INDEX_COMPATIBILITY_CODES = frozenset()
    code = str(getattr(exc, "code", "") or "")
    if code not in INDEX_COMPATIBILITY_CODES:
        code = "index_read_failed"
    if code == "index_runtime_stale":
        recovery_usage = "Restart dashboard (wf_restart_dashboard)"
    else:
        recovery_usage = "index_health()"
    return {"code": code, "message": str(exc), "recovery_usage": recovery_usage}


def _read_store_build_meta(index_dir: Path) -> tuple[dict, dict[str, Any] | None]:
    """1sed6: the build-state snapshot from the index-state store (meta.json retired).

    Returns ``(summary, diagnostic)``. An absent store is ``({}, None)``; a store that
    exists but cannot be read is ``({}, diagnostic)`` (wave 21s7b), never a bare ``{}``.
    """
    import index_paths
    if not (Path(index_dir) / index_paths.RUNTIME_DATABASE_FILENAME).exists():
        return {}, None
    try:
        import importlib.util as _ilu
        _spec = _ilu.spec_from_file_location(
            "index_state_store", Path(__file__).resolve().parent / "index_state_store.py"
        )
        _mod = _ilu.module_from_spec(_spec)
        _spec.loader.exec_module(_mod)
        # Review fix: bounded summary (scalars + COUNT), never the per-file rows.
        return _mod.read_build_summary(index_dir) or {}, None
    except Exception as exc:  # noqa: BLE001 - reported as a typed diagnostic
        return {}, _store_read_diagnostic(exc)


def _vector_table_stats(index_dir: Path | None) -> tuple[int, int]:
    """Read bounded canonical layer counts without loading models or vectors."""
    if index_dir is None:
        return 0, 0
    try:
        import sqlite_vector_store
        counts = sqlite_vector_store.layer_counts(index_dir)
        return counts.get("docs", 0), counts.get("code", 0)
    except Exception:
        return 0, 0


def read_workflow_config(root: Path) -> dict[str, Any]:
    cfg = _read_json(root / "docs" / "workflow-config.json", {})
    return cfg if isinstance(cfg, dict) else {}


def read_repo_profile(root: Path) -> dict[str, Any]:
    data = _read_json(root / "docs" / "repo-profile.json", {})
    return data if isinstance(data, dict) else {}


def read_prompt_manifest(root: Path, *, strict: bool = False) -> dict[str, Any]:
    import contained_files

    path = root / "docs" / "prompts" / "prompt-surface-manifest.json"
    try:
        raw = contained_files.read_contained_bytes(root, path, max_bytes=contained_files.DEFAULT_MAX_BYTES)
        data = json.loads(raw.decode("utf-8"))
        if not isinstance(data, dict):
            raise ValueError("Invalid prompt manifest")
        return data
    except FileNotFoundError:
        return {}
    except (OSError, ValueError, RecursionError):
        if strict:
            raise ValueError("Planning shortcut unavailable") from None
        return {}


def read_dashboard_config(root: Path) -> dict[str, Any]:
    cfg = read_workflow_config(root).get("dashboard", {})
    if not isinstance(cfg, dict):
        cfg = {}
    # Wave 1z8mm: tier labels default to the vocabulary profile's names (lower-cased,
    # as before); `dashboard.terminology` still overrides them for one release.
    terminology = {"wave": _vocab.CONTAINER_NAME.lower(), "change": _vocab.ITEM_NAME.lower(), "task": "task"}
    terminology_ignored = []
    raw_terminology = cfg.get("terminology")
    if isinstance(raw_terminology, dict):
        for key, value in raw_terminology.items():
            if key in terminology and isinstance(value, str) and value.strip():
                terminology[key] = value.strip()
            else:
                terminology_ignored.append(key)
    preferred = cfg.get("preferred_port")
    start = cfg.get("port_range_start", preferred if isinstance(preferred, int) else 43127)
    end = cfg.get("port_range_end", start + 20 if isinstance(start, int) else 43147)
    try:
        manifest = read_prompt_manifest(root, strict=True) if _vocab.custom_planning_vocabulary() else {}
        plan_shortcut = _vocab.repository_prompt_names(manifest)["plan-change"]["shortcut"]
    except ValueError:
        plan_shortcut = "Planning shortcut unavailable"
    return {
        "planning": {
            "shortcut": plan_shortcut,
            "doc": _vocab.planning_noun(),
            "docs": _vocab.planning_noun("docs"),
        },
        "enabled": bool(cfg.get("enabled", True)),
        "entrypoint": str(cfg.get("entrypoint", "dashboard.html")).strip() or "dashboard.html",
        "preferred_port": preferred if isinstance(preferred, int) else 43127,
        "port_range_start": start if isinstance(start, int) else 43127,
        "port_range_end": end if isinstance(end, int) else 43147,
        "poll_interval_ms": int(cfg.get("poll_interval_ms", 2000) or 2000),
        "host": str(cfg.get("host", "127.0.0.1")).strip() or "127.0.0.1",
        "project_label": str(cfg.get("project_label", "")).strip(),
        "terminology": terminology,
        "terminology_ignored": sorted(terminology_ignored),
        "include_dirs": [str(d) for d in cfg.get("include_dirs", []) if isinstance(d, str)] if isinstance(cfg.get("include_dirs"), list) else [],
        # 1p7it: the dashboard is a read-only viewer — index updates are owned by the MCP/hook
        # background path (post-edit hook + the MCP server's background refresh + index_build),
        # never the dashboard. The former `auto_index` / `auto_index_delay_seconds` settings were removed.
    }


def dashboard_metadata_path(root: Path) -> Path:
    # Wave 1p64x: the server lock file IS the startup-metadata store — one sidecar,
    # not two. `flock` is advisory and per-open-file-description, so the lock holder
    # can rewrite this file's content in place (see write_dashboard_metadata) while
    # keeping its lifetime lock. (Was a separate `dashboard-server.json`.)
    # Wave 1p8pf: on Windows `msvcrt.locking` is mandatory, so the lifetime lock is taken on a
    # SENTINEL byte at `_LOCK_BYTE_OFFSET` (not byte 0) — the metadata JSON written at byte 0+ stays
    # disjoint from the lock region, so the holder's own metadata rewrite is not blocked.
    return root / ".wavefoundry" / "locks" / DASHBOARD_SERVER_LOCK_NAME


def dashboard_lock_path(root: Path, name: str) -> Path:
    return root / ".wavefoundry" / "locks" / name


@contextlib.contextmanager
def dashboard_lock(root: Path, name: str):
    """Acquire a non-blocking OS lock for dashboard process coordination."""
    lock_path = dashboard_lock_path(root, name)
    lock = RuntimeFileLock(
        lock_path,
        blocking=False,
        offset=_LOCK_BYTE_OFFSET,
    )
    try:
        lock.acquire()
    except RuntimeLockBusy as exc:
        raise DashboardLockBusy(f"Dashboard lock busy: {lock_path}") from exc
    try:
        lock.write_metadata({"pid": os.getpid(), "started_at": time.time(), "lock": name})
        yield
    finally:
        # Preserve the dashboard wrapper's established best-effort release
        # policy. The generic engine exposes typed release errors so stricter
        # consumers may fail closed; dashboard shutdown must not mask the
        # result of the operation that ran while the lock was held.
        try:
            lock.release()
        except RuntimeLockError:
            pass


def dashboard_start_lock(root: Path):
    return dashboard_lock(root, DASHBOARD_START_LOCK_NAME)


def dashboard_server_lock(root: Path):
    return dashboard_lock(root, DASHBOARD_SERVER_LOCK_NAME)


def read_dashboard_metadata(root: Path) -> dict[str, Any]:
    data = _read_json(dashboard_metadata_path(root), {})
    return data if isinstance(data, dict) else {}


def write_dashboard_metadata(root: Path, payload: dict[str, Any]) -> None:
    # Wave 1p64x: this writes the server LOCK file's content (the lock and the
    # metadata are one file). The write MUST stay an in-place truncate-write — do
    # NOT switch to a temp-file + os.replace/rename: a rename points the path at a
    # new inode, orphaning the lifetime `flock` the running server holds on the old
    # inode, which would let a second server acquire the lock and run concurrently.
    # In-place truncate keeps the holder's per-open-file-description lock intact.
    # Wave 1p8pf: this is a SEPARATE handle from the lifetime lock; on Windows the lock sits on the
    # sentinel byte at `_LOCK_BYTE_OFFSET`, so this byte-0+ rewrite no longer collides with the
    # daemon's own mandatory byte-range lock (the bug: it could not publish `url`).
    path = dashboard_metadata_path(root)
    write_json_in_place(path, payload)


def _run_tree_kill(cmd, **kwargs):
    """Run ``cmd`` so a timeout ends its whole process tree (wave 1z8ox).

    The helper is resolved at call time: an upgrade runner may have an older
    ``subprocess_util`` loaded that lacks ``run_with_tree_kill``, so fall back
    to ``isolated_run``.
    """
    run = getattr(subprocess_util, "run_with_tree_kill", None) or subprocess_util.isolated_run
    return run(cmd, **kwargs)


def _windows_process_cmdlines() -> str | None:
    """Wave 1p6eq: best-effort ``<pid> <command line>`` listing on native Windows, one process per
    line, via PowerShell + CIM (``Get-CimInstance Win32_Process`` — the only built-in that exposes a
    process's full CommandLine; ``tasklist`` does not). Pre-filtered to dashboard_server.py. Returns
    None on ANY failure so the caller falls back to bare recorded-PID liveness (no regression).
    FORWARD-COMPAT: unverified on a real Windows host (native Windows is Area-1) — Windows-smoke-deferred.
    """
    ps_script = (
        "Get-CimInstance Win32_Process | "
        "Where-Object { $_.CommandLine -and $_.CommandLine -like '*dashboard_server.py*' } | "
        "ForEach-Object { \"$($_.ProcessId) $($_.CommandLine)\" }"
    )
    try:
        result = _run_tree_kill(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_script],
            capture_output=True, text=True, check=False, timeout=10,
        )
    except Exception:  # noqa: BLE001 — best-effort; any failure → fall back to bare-PID liveness
        return None
    if result.returncode != 0:
        return None
    return result.stdout


def dashboard_cmdline_pids(root: Path) -> list[int] | None:
    """Live `dashboard_server.py --root <root>` PIDs, by process-cmdline scan (1p654).

    Reconciliation against actual processes — not just the recorded-PID metadata —
    so a drifted/removed metadata file can't hide an orphaned dashboard, and a
    recycled/zombie PID can't masquerade as the running server. Uses `ps` on POSIX
    and a best-effort PowerShell/CIM scan on native Windows (1p6eq); returns ``None``
    when a scan is unavailable/failed (PowerShell or `ps` error) so callers fall back
    to the bare liveness check (no regression).
    Matches ONLY processes whose `--root` resolves to this exact root; the current
    process is excluded. Shared home (1p654 review follow-up): consumed by both the
    server lifecycle (server_impl) and upgrade dashboard detection.
    """
    # Wave 1p6eq: native Windows now gets a cmdline scan too (was `return None`, which disabled the
    # 1p654 orphan reconciliation on Windows). Best-effort — the helper returns None on any failure,
    # so the isinstance guard below falls back to bare recorded-PID liveness (no regression).
    if os.name == "nt":
        out = _windows_process_cmdlines()
    else:
        try:
            out = _run_tree_kill(
                ["ps", "-axww", "-o", "pid=,command="],
                capture_output=True, text=True, check=False, timeout=10,
            ).stdout
        except Exception:  # noqa: BLE001 — best-effort scan; any failure → fall back
            return None
    if not isinstance(out, str):
        return None
    try:
        target = Path(root).resolve()
    except OSError:
        target = Path(root)
    self_pid = os.getpid()
    pids: list[int] = []
    for line in out.splitlines():
        line = line.strip()
        if not line or "dashboard_server.py" not in line:
            continue
        head, _, rest = line.partition(" ")
        try:
            pid = int(head)
        except ValueError:
            continue
        if pid == self_pid:
            continue
        # Refuse duplicate roots, even when one happens to match. POSIX ps is
        # flattened, not shell-quoted: only an entire trailing value can safely
        # represent a spaced root. Never reinterpret an option-like suffix.
        roots = list(re.finditer(r"(?<!\S)--root(?==|\s|$)", rest))
        if len(roots) != 1:
            continue
        value = rest[roots[0].end():].removeprefix("=").strip()
        if os.name == "nt" or value.startswith('"'):
            matches = list(_ROOT_ARG_RE.finditer(rest))
            if len(matches) != 1:
                continue
            suffix = rest[matches[0].end():]
            if suffix and (not suffix[0].isspace() or (os.name != "nt" and suffix.strip())):
                continue
            cand = matches[0].group("quoted") or matches[0].group("bare")
        else:
            if re.search(r"(?:^|\s)-", value) or '"' in value or "'" in value:
                continue
            cand = value
        if not cand:
            continue
        try:
            matched = Path(cand).resolve() == target
        except OSError:
            matched = cand == str(target)
        if matched:
            pids.append(pid)
    return pids


def read_graph_cluster_payload(root: Path, layer: str) -> dict[str, Any]:
    """The dashboard's community view, served from the published rows.

    Wave 1xny6: reads the generation-bound snapshot instead of the retired
    ``project-graph-clusters.json``. ``cluster_mtime`` is gone — a file mtime
    was never a fact about the served content — and ``community_generation``
    replaces it as the change signal.
    """
    import graph_snapshot

    snapshot = graph_snapshot.acquire(root, layer)
    return _cluster_view(snapshot, layer)


def _cluster_view(snapshot, layer: str) -> dict[str, Any]:
    import graph_snapshot

    base = {
        "layer": layer,
        "cluster_schema_version": "1",
        "community_generation": snapshot.community_content_generation,
        "generation": snapshot.generation,
        "cluster_path": graph_snapshot.component_path(graph_snapshot.COMMUNITY_COMPONENT),
    }
    if not snapshot.clusters_present:
        return {**base, "present": False, "communities": [], "community_count": 0,
                "state": snapshot.state, "diagnostic": snapshot.diagnostic}
    data = dict(snapshot.clusters)
    data.update(base)
    # Copy each community out of the shared resident view: the dashboard's
    # enrichment pass mutates what it is handed, and the resident object is
    # shared with every other reader in this process.
    data["communities"] = [
        {**c, "node_ids": list(c.get("node_ids") or [])}
        for c in (snapshot.clusters.get("communities") or []) if isinstance(c, dict)
    ]
    data["community_count"] = len(data["communities"])
    data["present"] = True
    return data


def _enrich_graph_nodes_for_dashboard(data: dict[str, Any]) -> None:
    """Attach server-computed degree and community_id for dashboard rendering (12yro)."""
    nodes = data.get("nodes")
    edges = data.get("edges")
    if not isinstance(nodes, list) or not isinstance(edges, list):
        return
    degree: dict[str, int] = {}
    for edge in edges:
        if not isinstance(edge, dict):
            continue
        src = str(edge.get("source") or "")
        tgt = str(edge.get("target") or "")
        if src:
            degree[src] = degree.get(src, 0) + 1
        if tgt:
            degree[tgt] = degree.get(tgt, 0) + 1
    community_by_node: dict[str, str] = {}
    clusters = data.get("clusters") if isinstance(data.get("clusters"), dict) else {}
    for cluster in clusters.get("communities") or []:
        if not isinstance(cluster, dict):
            continue
        community_id = str(cluster.get("community_id") or "").strip()
        if not community_id:
            continue
        for node_id in cluster.get("node_ids") or []:
            community_by_node[str(node_id)] = community_id
    for node in nodes:
        if not isinstance(node, dict):
            continue
        node_id = str(node.get("id") or "")
        node["degree"] = int(degree.get(node_id, 0))
        if node.get("community_id") is None and node_id in community_by_node:
            node["community_id"] = community_by_node[node_id]


def read_graph_payload(root: Path, layer: str) -> dict[str, Any]:
    """The dashboard's graph view, served from one published generation.

    Wave 1xny6: the graph and its communities come from ONE pinned snapshot, so
    the node set the dashboard renders and the community colouring it applies
    can never be from two different builds — the shape that made a re-render
    mid-build show nodes with communities that no longer contained them.

    ``graph_version`` (the browser's re-render signal) is the published
    generation. It replaces ``max(graph_mtime, cluster_mtime)``: the files
    those mtimes described are retired, and a generation moves exactly when the
    served content is republished.

    The node dicts are copied before enrichment. ``_enrich_graph_nodes_for_dashboard``
    writes ``degree``/``community_id`` INTO them, and the resident payload is
    shared with every other reader in this process.
    """
    import graph_snapshot

    with graph_snapshot.pinned(root, layer) as snapshot:
        cluster_data = _cluster_view(snapshot, layer)
        graph_component = graph_snapshot.component_path(graph_snapshot.GRAPH_COMPONENT)
        if not snapshot.present:
            return {
                "layer": layer,
                "schema_version": "1",
                "graph_generation": snapshot.graph_content_generation,
                "generation": snapshot.generation,
                "graph_version": snapshot.generation,
                "present": False,
                "graph_path": graph_component,
                "state": snapshot.state,
                "diagnostic": snapshot.diagnostic,
                "nodes": [],
                "edges": [],
                "counts": {"files": 0, "nodes": 0, "edges": 0},
                "clusters": cluster_data,
            }
        source = snapshot.graph
        data = dict(source)
        data["nodes"] = [dict(n) if isinstance(n, dict) else n
                         for n in (source.get("nodes") or [])]
        data["edges"] = list(source.get("edges") or [])
        data.setdefault("schema_version", "1")
        data.setdefault("counts", {
            "files": 0,
            "nodes": len(data["nodes"]),
            "edges": len(data["edges"]),
        })
        data["layer"] = layer
        data["graph_generation"] = snapshot.graph_content_generation
        data["generation"] = snapshot.generation
        data["graph_version"] = snapshot.generation
        data["clusters"] = cluster_data
        data["present"] = True
        data["graph_path"] = graph_component
        _enrich_graph_nodes_for_dashboard(data)
        return data


def dashboard_browser_open_enabled() -> bool:
    """Return False when the dashboard must not open a browser (tests, CI, operator opt-out).

    Set ``WAVEFOUNDRY_SUPPRESS_DASHBOARD_BROWSER=1`` (``run_tests.py`` and ``tests/__init__``
  do this automatically). Use ``=0`` to force enable inside a test that asserts browser open.
    """
    val = os.environ.get("WAVEFOUNDRY_SUPPRESS_DASHBOARD_BROWSER", "").strip().lower()
    if val in ("0", "false", "no", "off"):
        return True
    if val in ("1", "true", "yes", "on"):
        return False
    return True


def read_framework_version(root: Path) -> str:
    version_path = root / ".wavefoundry" / "framework" / "VERSION"
    if not version_path.exists():
        return ""
    try:
        return version_path.read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def read_readme_title(root: Path) -> str:
    readme = root / "README.md"
    if not readme.exists():
        return ""
    try:
        text = readme.read_text(encoding="utf-8")
    except OSError:
        return ""
    m = _TITLE_RE.search(text)
    return m.group(1).strip() if m else ""


def derive_project_name(root: Path) -> str:
    dashboard_cfg = read_dashboard_config(root)
    if dashboard_cfg["project_label"]:
        return dashboard_cfg["project_label"]
    profile = read_repo_profile(root)
    explicit = profile.get("project_name")
    if isinstance(explicit, str) and explicit.strip():
        return explicit.strip()
    readme_title = read_readme_title(root)
    if readme_title:
        return readme_title
    return root.name


def _extract_section(text: str, heading: str) -> str:
    heading_re = re.compile(rf"^##\s+{re.escape(heading)}\s*$", re.MULTILINE)
    match = heading_re.search(text)
    if not match:
        return ""
    body = text[match.end() :].lstrip("\r\n")
    end_match = re.search(r"(?m)^##\s+", body)
    section = body[: end_match.start()] if end_match else body
    # Preserve horizontal indentation. The AC/task parser uses common marker
    # indentation to distinguish top-level siblings from nested list content.
    return section.strip("\r\n")


def _markdown_table_rows(section_text: str) -> list[list[str]]:
    rows: list[list[str]] = []
    for raw in section_text.splitlines():
        line = raw.strip()
        if not line.startswith("|") or line.count("|") < 2:
            continue
        if set(line.replace("|", "").replace("-", "").replace(":", "").strip()) == set():
            continue
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        rows.append(cells)
    return rows


_AC_ID_RE = re.compile(r"(AC-[\w\-]+)")


def _parse_ac_priority_counts(section_text: str) -> dict[str, int]:
    counts = {
        "required": 0,
        "important": 0,
        "nice-to-have": 0,
        "not-this-scope": 0,
        "unknown": 0,
    }
    rows = _markdown_table_rows(section_text)
    for row in rows[1:]:
        if len(row) < 2:
            continue
        value = row[1].strip().lower()
        if value in counts:
            counts[value] += 1
        elif value.replace(" ", "-") in counts:
            counts[value.replace(" ", "-")] += 1
        else:
            counts["unknown"] += 1
    return counts


def _lint_constants():
    """``wave_lint_lib.constants``, imported when first needed (wave 1zoju,
    1zody): the upgrade imports this module to stop the dashboard from a tree
    whose scripts may predate ``wave_lint_lib``."""
    from wave_lint_lib import constants

    return constants


def _is_terminal_change_status(status: str) -> bool:
    """A change is done by the framework's one done set (wave 1zoju, 1zody):
    ``DONE_CHANGE_STATUSES``, read at call time, which wave close and the
    docs-lint dependency rule read too."""
    return status.strip().lower() in _lint_constants().DONE_CHANGE_STATUSES


def _parse_progress_log(document: str) -> list[dict[str, str]]:
    """Read dated updates under their own table's header in the Progress Log."""
    if "```" in document or "~~~" in document or "<!--" in document:
        document = change_doc_checklist.unfenced_text(document)
    section = _extract_section(document, "Progress Log")
    result = []
    for is_table, lines in groupby(section.splitlines(), lambda line: bool(re.match(r"^ {0,3}\|", line))):
        if not is_table:
            continue
        columns = [cell.lower() for cell in split_table_row(next(lines))]
        separator = next(lines, "").strip()
        if not {"date", "update"}.issubset(columns) or not _MARKDOWN_TABLE_SEPARATOR_RE.fullmatch(separator):
            continue
        for line in lines:
            cells = split_table_row(line)
            if len(cells) != len(columns):
                # Historical prose may quote a lone backtick or a backslash.
                # Plain separators still identify its cells when the width agrees.
                cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
                if len(cells) != len(columns):
                    continue
            entry = dict(zip(columns, cells))
            try:
                day = date.fromisoformat(entry["date"])
            except ValueError:
                continue
            if entry["date"] == day.isoformat() and entry["update"]:
                result.append(entry)
    return result


def _indent_width(indent: str) -> int:
    """Return a stable display width for list indentation."""

    return len(indent.expandtabs(4))


def _is_list_item_boundary(stripped: str) -> bool:
    """Return whether a nonblank indented line is structural, not prose continuation."""

    if _ANY_LIST_ITEM_RE.match(stripped):
        return True
    if _MARKDOWN_STRUCTURAL_LINE_RE.match(stripped):
        return True
    if _MARKDOWN_THEMATIC_BREAK_RE.match(stripped):
        return True
    # A conventional Markdown table row may omit the leading pipe.
    if stripped.endswith("|") and "|" in stripped[:-1]:
        return True
    return False


def _parse_bounded_list_items(
    section_text: str,
    start_re: re.Pattern[str],
) -> list[dict[str, str]]:
    """Parse top-level list items and their indented prose continuations.

    This intentionally implements only the dashboard's AC/task section grammar,
    not general Markdown. The shallowest accepted marker indentation defines the
    section's top level. Blank, unindented, structural, or nested-list lines end
    the current item and are never absorbed into its inline dialog text.
    """

    lines = section_text.splitlines()
    paired_structural_boundaries: set[int] = set()
    for index, line in enumerate(lines):
        stripped = line.strip()
        if _MARKDOWN_TABLE_SEPARATOR_RE.match(stripped):
            paired_structural_boundaries.add(index)
            if index > 0 and "|" in lines[index - 1]:
                paired_structural_boundaries.add(index - 1)
        if _MARKDOWN_SETEXT_UNDERLINE_RE.match(stripped):
            paired_structural_boundaries.add(index)
            if index > 0 and lines[index - 1].strip():
                paired_structural_boundaries.add(index - 1)
    starts = [
        match
        for line in lines
        if (match := start_re.match(line)) is not None
    ]
    if not starts:
        return []
    base_indent = min(_indent_width(match.group("indent")) for match in starts)
    items: list[dict[str, str]] = []
    current: dict[str, Any] | None = None

    def finish_current() -> None:
        nonlocal current
        if current is None:
            return
        items.append(
            {
                "mark": str(current["mark"]),
                "text": " ".join(current["parts"]),
            }
        )
        current = None

    for index, line in enumerate(lines):
        match = start_re.match(line)
        if match is not None and _indent_width(match.group("indent")) == base_indent:
            finish_current()
            current = {
                "mark": (match.group("mark") or "").strip().lower(),
                "parts": [match.group("text").strip()],
            }
            continue
        if current is None:
            continue
        stripped = line.strip()
        if not stripped:
            finish_current()
            continue
        leading = line[: len(line) - len(line.lstrip(" \t"))]
        if (
            _indent_width(leading) <= base_indent
            or index in paired_structural_boundaries
            or _is_list_item_boundary(stripped)
        ):
            finish_current()
            continue
        current["parts"].append(stripped)

    finish_current()
    return items


def _parse_tasks(tasks_section: str, change_status: str) -> dict[str, Any]:
    tasks = []
    completed = 0
    deferred = 0
    for parsed in _parse_bounded_list_items(tasks_section, _TASK_ITEM_START_RE):
        mark = parsed["mark"]
        # Preserve legacy card semantics; shared Progress uses checkbox_mark instead
        # of inferring completion from the containing change's terminal status.
        is_deferred = mark == "~"
        done = (mark == "x") if mark else _is_terminal_change_status(change_status)
        if is_deferred:
            deferred += 1
        elif done:
            completed += 1
        tasks.append({
            "label": parsed["text"],
            "checkbox_mark": mark,
            "done": done,
            "deferred": is_deferred,
        })
    # Legacy `completed` includes terminal-status inference; `deferred` remains
    # available to detail cards and is not subtracted from `total`.
    total = len(tasks)
    return {
        "total": total,
        "completed": completed,
        "open": max(0, total - completed),
        "deferred": deferred,
        "items": tasks,
    }


def _parse_ac_items(ac_section: str, priority_section: str, change_status: str) -> list[dict[str, Any]]:
    """Keep literal checkbox markers alongside legacy card status and priority."""
    priority_rows: list[str] = []
    priority_map: dict[str, str] = {}
    for row in _markdown_table_rows(priority_section)[1:]:
        if len(row) >= 2:
            ac_id = row[0].strip()
            priority = row[1].strip().lower().replace(" ", "-")
            priority_rows.append(priority)
            priority_map[ac_id] = priority

    items = []
    for index, parsed in enumerate(
        _parse_bounded_list_items(ac_section, _AC_ITEM_START_RE)
    ):
        mark = parsed["mark"]
        is_deferred = mark == "~"
        done = (mark == "x") if mark else _is_terminal_change_status(change_status)
        text = parsed["text"]
        id_match = _AC_ID_RE.search(text)
        ac_id = id_match.group(1) if id_match else ""
        priority = priority_map.get(ac_id)
        if priority is None and index < len(priority_rows):
            priority = priority_rows[index]
        if priority is None:
            priority = "unknown"
        items.append({
            "id": ac_id,
            "text": text,
            "checkbox_mark": mark,
            "done": done and not is_deferred,
            "deferred": is_deferred,
            "priority": priority,
        })
    return items


def _completed_ac_counts(items: list[dict[str, Any]]) -> dict[str, int]:
    counts: dict[str, int] = {"required": 0, "important": 0, "nice-to-have": 0, "not-this-scope": 0, "unknown": 0}
    for item in items:
        if item.get("deferred"):
            continue
        if not item.get("done"):
            continue
        priority = str(item.get("priority") or "unknown")
        counts[priority] = counts.get(priority, 0) + 1
    return counts


def _deferred_ac_counts(items: list[dict[str, Any]]) -> dict[str, int]:
    """Wave 1p31b (1p32k): per-priority counts of `[~]` (intentionally-deferred) ACs."""
    counts: dict[str, int] = {"required": 0, "important": 0, "nice-to-have": 0, "not-this-scope": 0, "unknown": 0}
    for item in items:
        if not item.get("deferred"):
            continue
        priority = str(item.get("priority") or "unknown")
        counts[priority] = counts.get(priority, 0) + 1
    return counts


def _sum_change_ac_counts(changes: list[dict[str, Any]], key: str) -> int:
    return sum(sum(int(v) for v in (c.get(key) or {}).values()) for c in changes)


def _visible_ac_items(change: dict[str, Any]) -> list[dict[str, Any]]:
    items = change.get("ac_items") or []
    if not isinstance(items, list):
        return []
    return [item for item in items if isinstance(item, dict) and item.get("priority") != "not-this-scope"]


def _sum_visible_ac_counts(changes: list[dict[str, Any]]) -> tuple[int, int]:
    total = 0
    done = 0
    for change in changes:
        for item in _visible_ac_items(change):
            total += 1
            if item.get("done"):
                done += 1
    return total, done


def _sum_change_task_counts(changes: list[dict[str, Any]], key: str) -> int:
    return sum(int(c.get(key) or 0) for c in changes)


def _is_pending_wave(status: str) -> bool:
    return status != "active" and status not in _lint_constants().HISTORICAL_CONTAINER_STATUSES


def _wave_only_metric_counts(
    waves: list[dict[str, Any]],
    wave_changes: list[dict[str, Any]],
    plan_changes: list[dict[str, Any]],
    current_wave_id: str | None,
) -> dict[str, Any]:
    active_wave_ids = {wave["wave_id"] for wave in waves if wave.get("status") == "active"}
    if active_wave_ids:
        active_changes = [c for c in wave_changes if c.get("wave_id") in active_wave_ids]
        current_wave_changes = [c for c in active_changes if c.get("wave_id") == current_wave_id] if current_wave_id else active_changes
        scope = "active_wave"
    else:
        pending_wave_ids = {
            wave["wave_id"]
            for wave in waves
            if _is_pending_wave(wave.get("status", ""))
        }
        current_wave_changes = [
            *[c for c in wave_changes if c.get("wave_id") in pending_wave_ids],
            *plan_changes,
        ]
        scope = "pending_changes"

    closed_wave_ids = {wave["wave_id"] for wave in waves if wave.get("status") in {"closed", "completed"}}

    change_total = len(current_wave_changes)
    change_done = sum(
        1 for c in current_wave_changes
        if _is_terminal_change_status(str(c.get("status") or "")) or c.get("wave_id") in closed_wave_ids
    )
    task_total = _sum_change_task_counts(current_wave_changes, "tasks_total")
    task_done = sum(
        int(c.get("tasks_total") or 0) if c.get("wave_id") in closed_wave_ids
        else int(c.get("tasks_completed") or 0)
        for c in current_wave_changes
    )
    ac_total = 0
    ac_done = 0
    ac_deferred = 0
    for c in current_wave_changes:
        items = _visible_ac_items(c)
        # Wave 1p458 (1p45a): `[~]` deferred ACs stay IN the denominator. While the wave is
        # open they read as outstanding (not done); once the wave is closed every in-scope
        # item — including deferred — counts as done. `ac_deferred` is retained as an
        # informational count for the detail-dialog marker, not subtracted from totals.
        # (`_visible_ac_items` already drops `not-this-scope`, so a `[~]` not-this-scope AC
        # is excluded from both total and done.)
        ac_deferred += sum(1 for item in items if item.get("deferred"))
        ac_total += len(items)
        if c.get("wave_id") in closed_wave_ids:
            ac_done += len(items)
        else:
            ac_done += sum(1 for item in items if item.get("done"))

    return {
        "changes": {
            "total": change_total,
            "done": change_done,
            "pending": max(0, change_total - change_done),
        },
        "tasks": {
            "total": task_total,
            "done": task_done,
            "pending": max(0, task_total - task_done),
        },
        "acs": {
            "total": ac_total,
            "done": ac_done,
            "pending": max(0, ac_total - ac_done),
            "deferred": ac_deferred,
        },
        "scope": scope,
    }


def _parse_participants(section_text: str) -> list[dict[str, str]]:
    rows = _markdown_table_rows(section_text)
    if len(rows) < 2:
        return []
    result: list[dict[str, str]] = []
    for row in rows[1:]:
        if len(row) < 3:
            continue
        result.append({"role": row[0], "lane": row[1], "scope": row[2]})
    return result


def _review_evidence_dashboard_state(
    root: Path, wave_md: Path, text: str
) -> dict[str, Any]:
    """Derive dashboard review state from the external authority, never Markdown.

    A valid ledger remains readable when the generated Markdown projection is
    stale or missing.  Authority/source failures fail closed and do not expose
    the on-disk projection as though it were current.
    """

    source, source_errors = parse_review_evidence_source(text)
    inline_marker = re.search(r"(?mi)^review-evidence-protocol\s*:", text) is not None
    if source is None and not source_errors and not inline_marker:
        return {
            "integrity": "legacy",
            "projection_status": "unavailable",
            "projection": None,
            "approvals": [],
            "diagnostics": [],
        }
    diagnostics = list(source_errors)
    if source is None and not source_errors:
        diagnostics.append("wave header is missing review-evidence-source: events.jsonl")
    elif source != REVIEW_EVIDENCE_SOURCE and not source_errors:
        diagnostics.append("wave header does not name the canonical events.jsonl authority")

    records, ledger_errors = read_review_event_ledger(wave_md)
    diagnostics.extend(ledger_errors)
    if not ledger_errors:
        # Wave 22upa (change 22ubf): a closed wave's dispositions are not re-derived.
        diagnostics.extend(validate_review_evidence_records(
            records,
            closed=wave_record_closed(text),
        ))

    if diagnostics:
        return {
            "integrity": "invalid",
            "projection_status": "unavailable",
            "projection": None,
            "approvals": [],
            "diagnostics": diagnostics,
        }

    status_keys = required_review_status_keys(root, text, records)
    # Wave 1zyb4: the rows read like the wave's status block, which keeps the
    # council-key spelling it already uses (comparison stays canonical).
    display_keys = review_status_display_keys(text, status_keys)
    # Change 23q1g: a closed wave's status is not re-derived under the
    # delivery membership rule; both status calls pass the record's status.
    closed = wave_record_closed(text)
    projection = (
        render_review_evidence_projection(
            empty_external_finding_synthesis_section(), records
        ).strip()
        + "\n\n"
        + review_status_human_table(records, display_keys, wave_closed=closed)
    )
    try:
        expected_wave = render_review_evidence_projection(text, records)
        if not wave_record_historical(text):
            expected_wave = render_review_status_projection(
                expected_wave,
                records,
                status_keys,
                owned_block_only=True,
            )
    except ValueError:
        projection_status = "missing"
    else:
        # Compare in canonical form (same as the lint path): legacy marker
        # namespaces and the retired bodyless-details projection form (wave
        # 1tb4z) are current, not stale — archives are never rewritten.
        projection_status = (
            "current"
            if expected_wave == canonicalize_finding_synthesis_markers(text)
            else "stale"
        )
    projection_diagnostics: list[str] = []
    if projection_status != "current":
        projection_diagnostics.append(
            f"{_vocab.RECORD_FILENAME} review evidence projection is "
            f"{projection_status}; current state was derived from events.jsonl"
        )
    approvals = [
        {
            "key": str(row["signoff_key"]),
            "value": str(row["state"]),
            "why": str(row["why"]),
            "next_action": str(row["next_action"]),
        }
        for row in review_status_rows(records, display_keys, wave_closed=closed)
    ]
    return {
        "integrity": "ok",
        "projection_status": projection_status,
        "projection": projection,
        "approvals": approvals,
        "diagnostics": projection_diagnostics,
    }


@dataclass
class ChangeRecord:
    change_id: str
    title: str
    description: str
    status: str
    path: str
    scope: str
    wave_id: str | None
    kind: str
    owner: str
    tasks_total: int
    tasks_completed: int
    tasks_deferred: int  # Wave 1p31b (1p32k): count of `[~]` tasks intentionally deferred
    tasks_items: list[dict[str, Any]]
    ac_priority_counts: dict[str, int]
    ac_completed_counts: dict[str, int]
    ac_deferred_counts: dict[str, int]  # Wave 1p31b (1p32k): per-priority counts of `[~]` ACs
    ac_items: list[dict[str, Any]]
    latest_progress: dict[str, str] | None
    progress_log: list[dict[str, str]] = None  # type: ignore[assignment]
    # Wave 1v1df: set ONLY on unreadable-change records (operator-safe cause,
    # never an absolute path). None on healthy records, and stripped from the
    # snapshot payload by _change_payload so a healthy corpus renders unchanged.
    read_error: str | None = None

    def __post_init__(self) -> None:
        if self.progress_log is None:
            self.progress_log = []


def _root_anchored(root: Path, raw_path: str) -> Path:
    """Anchor an enumeration ``path`` value: absolute passes through, relative
    joins against ``root`` -- never the process CWD (wave 1v1df).

    The enumeration seam (wave 1v0lw) emits repo-relative paths for degraded
    entries and absolute paths for readable ones; resolving the relative form
    against the CWD reopened the broken file at the repo root (decode crash)
    and vanished the wave from anywhere else (FileNotFoundError, skipped).
    """
    path = Path(raw_path)
    return path if path.is_absolute() else root / path


def _repo_rel_or_name(root: Path, path: Path) -> str:
    """Repo-relative posix path; never raises and never returns an absolute
    path (wave 1v1df fail-closed render path + 1v0lw leak class).

    Mirrors the healthy ``relative_to`` output byte-for-byte, adds the
    resolve-based fallback from the seam's ``_repo_rel``, and degrades to the
    bare filename rather than crash the snapshot or leak an absolute path.
    """
    try:
        return str(path.relative_to(root)).replace("\\", "/")
    except ValueError:
        pass
    try:
        return str(
            path.resolve(strict=False).relative_to(root.resolve())
        ).replace("\\", "/")
    except (ValueError, OSError):
        return path.name


def _stat_mtime_iso(path: Path) -> str | None:
    """File mtime as ISO-8601, or None when the file vanished in the
    enumeration-to-render window (wave 1v1df Requirement 3: every raw
    filesystem touch on the render path fails closed per entry)."""
    try:
        return datetime.fromtimestamp(path.stat().st_mtime, UTC).isoformat()
    except OSError:
        return None


def parse_change_doc(root: Path, change_path: Path, text: str | None = None) -> ChangeRecord:
    """Parse one spec. Wave 1zxo0 (1zxns): a caller that already read
    the doc under the member-doc rule passes ``text``, and no read happens here."""
    try:
        if text is None:
            text = change_path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        # Wave 1v1df AC-7: BOTH causes degrade to a record whose unreadability
        # is BOUND to `read_error`, never inferred from status "unknown". The
        # previous OSError-only wrap substituted empty text, which silently
        # misparsed a permission-broken document (file stem as change_id,
        # status unknown, no marker) and let UnicodeDecodeError crash the
        # snapshot one function above.
        return _unreadable_change_record(
            root, change_path, server._read_error_detail(exc))
    change_match = server._CHANGE_ID_PATTERN.search(text)
    # Prefer the spec lifecycle field, including its legacy spelling, over document metadata.
    status_match = server._CHANGE_STATUS_PATTERN.search(text) or server._STATUS_PATTERN.search(text)
    title_match = _TITLE_RE.search(text)
    owner_match = _OWNER_RE.search(text)
    wave_match = _WAVE_RE.search(text)
    change_id = change_match.group(1) if change_match else change_path.stem
    change_status = status_match.group(1) if status_match else "unknown"
    title = title_match.group(1).strip() if title_match else change_path.stem
    owner = owner_match.group(1).strip() if owner_match else "unknown"
    wave_id = wave_match.group(1) if wave_match else (change_path.parent.name if change_path.parent.name != "plans" else None)
    kind = change_id.split("-", 1)[1].split(" ", 1)[0] if "-" in change_id and " " in change_id else "change"
    rationale = _extract_section(text, "Rationale")
    _first_para = next((ln.strip() for ln in rationale.splitlines() if ln.strip()), "")
    _sent_end = _first_para.find(". ")
    description = _first_para[: _sent_end + 1] if _sent_end != -1 else _first_para
    ac_priority_section = _extract_section(text, "AC Priority")
    ac_section = _extract_section(text, "Acceptance Criteria")
    tasks_section = _extract_section(text, "Tasks")
    ac_counts = _parse_ac_priority_counts(ac_priority_section)
    ac_items = _parse_ac_items(ac_section, ac_priority_section, change_status)
    ac_completed = _completed_ac_counts(ac_items)
    ac_deferred = _deferred_ac_counts(ac_items)
    tasks = _parse_tasks(tasks_section, change_status)
    progress = _parse_progress_log(text)
    latest = progress[-1] if progress else None
    waves_prefix = record_paths.load_record_roots(root).waves_prefix
    scope = "wave" if waves_prefix in str(change_path).replace("\\", "/") else "plan"
    return ChangeRecord(
        change_id=change_id,
        title=title,
        description=description,
        status=change_status,
        path=_repo_rel_or_name(root, change_path),
        scope=scope,
        wave_id=wave_id,
        kind=kind,
        owner=owner,
        tasks_total=tasks["total"],
        tasks_completed=tasks["completed"],
        tasks_deferred=tasks.get("deferred", 0),
        tasks_items=tasks["items"],
        ac_priority_counts=ac_counts,
        ac_completed_counts=ac_completed,
        ac_deferred_counts=ac_deferred,
        ac_items=ac_items,
        latest_progress=latest,
        progress_log=progress,
    )


def _unreadable_change_record(
    root: Path, change_path: Path, read_error: str
) -> ChangeRecord:
    """Degraded record for a spec that cannot be read (wave 1v1df).

    Identity fields keep the same stem-derived fallbacks the misparse produced
    (so nothing downstream loses its join key), but the unreadability is now
    observable: ``read_error`` carries the operator-safe cause.
    """
    stem = change_path.stem
    kind = (
        stem.split("-", 1)[1].split(" ", 1)[0]
        if "-" in stem and " " in stem
        else "change"
    )
    return ChangeRecord(
        change_id=stem,
        title=stem,
        description="",
        status="unknown",
        path=_repo_rel_or_name(root, change_path),
        scope=(
            "wave"
            if record_paths.load_record_roots(root).waves_prefix
            in str(change_path).replace("\\", "/")
            else "plan"
        ),
        wave_id=change_path.parent.name if change_path.parent.name != "plans" else None,
        kind=kind,
        owner="unknown",
        tasks_total=0,
        tasks_completed=0,
        tasks_deferred=0,
        tasks_items=[],
        ac_priority_counts=_parse_ac_priority_counts(""),
        ac_completed_counts=_completed_ac_counts([]),
        ac_deferred_counts=_deferred_ac_counts([]),
        ac_items=[],
        latest_progress=None,
        progress_log=[],
        read_error=read_error,
    )


def _change_payload(record: ChangeRecord) -> dict[str, Any]:
    """Snapshot payload for a change record.

    ``read_error`` appears only on degraded records: a healthy corpus must
    render byte-identically to the pre-1v1df snapshot (AC-5), with no
    ``read_error: null`` sprayed across every healthy change.
    """
    payload = dict(record.__dict__)
    payload["spec_id"] = record.change_id
    if payload.get("read_error") is None:
        payload.pop("read_error", None)
    return payload


def collect_changes(root: Path) -> dict[str, list[dict[str, Any]]]:
    wave_changes: list[dict[str, Any]] = []
    plan_changes: list[dict[str, Any]] = []

    for wave in server.list_waves(root):
        # Root-anchored (wave 1v1df): a degraded enumeration entry carries a
        # repo-relative path and `changes: []`, so this join never re-reads a
        # broken record today -- but the anchor keeps the path lawful if that
        # invariant ever loosens, instead of resolving against the CWD.
        wave_md = _root_anchored(root, str(wave["path"]))
        for change in wave.get("changes", []):
            # Wave 1zxo0 (1zxns): the asserting path helper (ids reaching here
            # are allow-listed) and one read under the member-doc rule; a
            # refused or undecodable doc degrades to the unreadable record.
            try:
                change_path = lifecycle_gate_support._wave_change_doc_path(root, wave_md, change["id"])
            except lifecycle_gate_support.ChangeIdRejected:
                continue
            if not os.path.lexists(change_path):
                continue
            try:
                text = lifecycle_gate_support._read_member_doc_text(
                    change_path.parent, change_path, root=root
                )
            except (OSError, UnicodeError) as exc:
                wave_changes.append({**_change_payload(_unreadable_change_record(
                    root, change_path, server._read_error_detail(exc))),
                    "admitted_wave_id": wave["wave_id"]})
                continue
            record = parse_change_doc(root, change_path, text=text)
            wave_changes.append({**_change_payload(record), "admitted_wave_id": wave["wave_id"]})

    for plan in server.list_plans(root):
        # Wave 1zxo0 (1zxns): the same member-doc read rule as the wave rows,
        # so a staged link or non-regular entry is never followed or opened.
        plan_path = root / plan["path"]
        if not os.path.lexists(plan_path):
            continue
        try:
            text = lifecycle_gate_support._read_member_doc_text(
                plan_path.parent, plan_path, root=root
            )
        except (OSError, UnicodeError) as exc:
            plan_changes.append(_change_payload(_unreadable_change_record(
                root, plan_path, server._read_error_detail(exc))))
            continue
        record = parse_change_doc(root, plan_path, text=text)
        plan_changes.append(_change_payload(record))

    return {"wave": wave_changes, "plan": plan_changes}


def _degraded_wave_row(
    root: Path, wave: dict[str, Any], wave_md: Path, read_error: str
) -> dict[str, Any]:
    """Visible degraded row for an unreadable wave record (wave 1v1df).

    Mirrors ``wf_list_waves``' per-entry degrade: the broken wave is the one
    entry an operator most needs to see, so it renders with its id, status,
    and the path-free ``read_error`` instead of crashing the snapshot (decode
    cause) or silently vanishing (permission cause). The cause reaches the
    existing frontend tooltip by reusing the review-evidence integrity surface
    (``integrity: "invalid"`` + ``diagnostics``); substituted-empty text must
    NOT route through ``_review_evidence_dashboard_state``, which would
    mislabel the row ``integrity: "legacy"`` -- silent, not visible.
    """
    changes = list(wave.get("changes") or [])
    return {
        "wave_id": wave["wave_id"],
        "status": wave["status"],
        "title": wave["wave_id"],
        "objective": "",
        "path": _repo_rel_or_name(root, wave_md),
        "change_count": len(changes),
        "changes": changes,
        "participants": [],
        "review_evidence": [],
        "review_evidence_projection": None,
        "review_evidence_status": {
            "integrity": "invalid",
            "projection": "unavailable",
            "diagnostics": [read_error],
        },
        "review_checkpoint_preview": [],
        "last_updated": _stat_mtime_iso(wave_md),
        "read_error": read_error,
    }


def collect_waves(root: Path) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    waves = server.list_waves(root)
    ambiguous_ids = record_paths.ambiguous_wave_ids([Path(wave["path"]).parent for wave in waves])
    for wave in waves:
        wave_md = _root_anchored(root, str(wave["path"]))
        # Trust the seam (wave 1v1df): a degraded enumeration entry already
        # carries the operator-safe `read_error`; re-reading it here would
        # re-derive what wf_list_waves already reported (or crash on it).
        read_error = str(wave.get("read_error") or "") or None
        text: str | None = None
        if read_error is None:
            try:
                text = wave_md.read_text(encoding="utf-8")
            except (OSError, UnicodeError) as exc:
                # BOTH causes degrade. The previous `except OSError: continue`
                # let a decode-broken record crash the snapshot and silently
                # hid a permission-broken one -- on the diagnostic surface an
                # operator opens to investigate exactly that input.
                read_error = server._read_error_detail(exc)
        presentation = {}
        if wave["status"] == "paused":
            ambiguous = record_paths.wave_id_of(wave_md.parent) in ambiguous_ids
            presentation = lifecycle_gates.paused_wave_presentation(
                root, wave_md, None if ambiguous else text
            )
        if text is None:
            result.append({**_degraded_wave_row(root, wave, wave_md, read_error), **presentation})
            continue
        title_match = re.search(r"^Title:\s+(.+)$", text, re.MULTILINE)
        objective = _extract_section(text, "Objective")
        participants = _parse_participants(_extract_section(text, "Participants"))
        evidence_state = _review_evidence_dashboard_state(root, wave_md, text)
        checkpoints = _extract_section(text, "Review Checkpoints").splitlines()
        result.append(
            {
                "wave_id": wave["wave_id"],
                "status": wave["status"],
                **presentation,
                "title": title_match.group(1).strip() if title_match else wave["wave_id"],
                "objective": objective.splitlines()[0].strip() if objective else "",
                "path": _repo_rel_or_name(root, wave_md),
                "change_count": len(wave.get("changes", [])),
                "changes": wave.get("changes", []),
                "participants": participants,
                "review_evidence": evidence_state["approvals"],
                "review_evidence_projection": evidence_state["projection"],
                "review_evidence_status": {
                    "integrity": evidence_state["integrity"],
                    "projection": evidence_state["projection_status"],
                    "diagnostics": evidence_state["diagnostics"],
                },
                "review_checkpoint_preview": [line.strip() for line in checkpoints if line.strip()][:4],
                "last_updated": _stat_mtime_iso(wave_md),
            }
        )
    return result


def _iter_porcelain_z(raw: str):
    """Yield ``(xy, path)`` for each record in ``git status --porcelain -z`` output.

    In ``-z`` mode paths are emitted raw and unquoted (no C-octal escaping, no
    surrounding quotes), so non-ASCII / spaced names resolve on disk directly.
    A rename/copy entry emits the destination path in the ``XY`` record followed
    by a separate NUL-terminated origin-path token; the origin token is consumed
    here (not yielded), matching the prior behaviour of reporting the new path.
    """
    tokens = raw.split("\0")
    i, n = 0, len(tokens)
    while i < n:
        tok = tokens[i]
        i += 1
        if len(tok) < 4:  # empty trailing token, or malformed record
            continue
        xy, path = tok[:2], tok[3:]
        if ("R" in xy or "C" in xy) and i < n:
            i += 1  # consume the rename/copy origin-path token
        yield xy, path


def list_git_changed_files(root: Path, since: date | None = None, limit: int = 500) -> list[dict[str, str]]:
    """Return changed files as {path, status} dicts.

    When ``since`` is set, combines:
    - Committed changes on or after ``since`` (git log)
    - Uncommitted changes with mtime >= ``since`` (git status)
    Uncommitted status takes precedence for files appearing in both.
    When ``since`` is None, returns all uncommitted files (git status only).
    """
    def run(*args: str) -> str:
        try:
            r = _run_tree_kill(
                ["git", *args], cwd=root, capture_output=True, text=True, timeout=10
            )
            return r.stdout if r.returncode == 0 else ""
        except Exception:
            return ""

    # Collect uncommitted files from git status
    seen: dict[str, str] = {}  # path → status, uncommitted takes precedence
    for xy, rel in _iter_porcelain_z(run("status", "--porcelain", "--untracked-files=all", "-z")):
        # --untracked-files=all expands fully-untracked dirs into individual files;
        # -z gives raw, unquoted paths. The trailing-slash skip remains a harmless
        # guard for entries git still reports as dirs (e.g. nested worktrees).
        if not rel or rel.endswith("/"):
            continue
        if "D" in xy:
            status = "deleted"
        elif xy == "??" or "A" in xy:
            status = "added"
        else:
            status = "modified"
        if since is not None:
            if status == "deleted":
                continue
            try:
                cutoff = datetime(since.year, since.month, since.day).astimezone().timestamp()
                if (root / rel).stat().st_mtime < cutoff:
                    continue
            except OSError:
                continue
        seen[rel] = status

    # When filtering by date, also include files touched in commits since ``since``
    if since is not None:
        since_str = since.strftime("%Y-%m-%d")
        log_out = run("log", f"--since={since_str} 00:00:00", "--name-only", "--pretty=format:", "--diff-filter=ACDMR")
        for line in log_out.splitlines():
            rel = line.strip()
            if rel and not rel.endswith("/") and rel not in seen:
                seen[rel] = "modified"

    # Build line-count map from numstat (covers tracked modified/deleted files)
    numstat_map: dict[str, tuple[int | None, int | None]] = {}
    for numstat_args in (["diff", "--numstat", "HEAD"], ["diff", "--numstat", "--cached"]):
        for line in run(*numstat_args).splitlines():
            parts = line.split("\t", 2)
            if len(parts) != 3:
                continue
            added_s, deleted_s, rel_path = parts
            rel_path = rel_path.strip()
            try:
                a = int(added_s)
            except ValueError:
                a = None
            try:
                d = int(deleted_s)
            except ValueError:
                d = None
            existing = numstat_map.get(rel_path, (None, None))
            numstat_map[rel_path] = (
                (existing[0] or 0) + (a or 0) if (existing[0] is not None or a is not None) else None,
                (existing[1] or 0) + (d or 0) if (existing[1] is not None or d is not None) else None,
            )

    result = []
    for p, s in seen.items():
        la, ld = numstat_map.get(p, (None, None))
        # Untracked new files don't appear in numstat — count lines directly
        if la is None and s == "added":
            try:
                la = (root / p).read_text(encoding="utf-8", errors="replace").count("\n")
            except OSError:
                pass
        entry: dict[str, object] = {"path": p, "status": s}
        if la is not None:
            entry["lines_added"] = la
        if ld is not None:
            entry["lines_deleted"] = ld
        result.append(entry)
    return result[:limit]


def get_file_diff(root: Path, rel_path: str) -> tuple[str, int]:
    """Return (diff_text, http_status) for rel_path within root.

    Returns 400 for path traversal attempts. Untracked files are rendered
    as synthetic full-addition diffs. All other files use git diff HEAD.
    """
    try:
        resolved = (root / rel_path).resolve()
        resolved.relative_to(root.resolve())
    except (ValueError, OSError):
        return ("", 400)

    def _run(*args: str) -> str:
        try:
            r = _run_tree_kill(
                list(args), cwd=root, capture_output=True, text=True, timeout=10
            )
            return r.stdout
        except Exception:
            return ""

    status_out = _run("git", "status", "--porcelain", "--", rel_path)
    is_untracked = any(line.startswith("??") for line in status_out.splitlines())

    if is_untracked:
        try:
            content = resolved.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return ("", 200)
        lines = content.splitlines()
        n = len(lines)
        header = f"--- /dev/null\n+++ b/{rel_path}\n@@ -0,0 +1,{n} @@\n"
        body = "".join(f"+{line}\n" for line in lines)
        return (header + body, 200)

    return (_run("git", "diff", "HEAD", "--", rel_path), 200)


def collect_activity(root: Path, change_sets: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    handoff_path = root / "docs" / "agents" / "session-handoff.md"
    handoff_text = handoff_path.read_text(encoding="utf-8") if handoff_path.exists() else ""
    active_match = _ACTIVE_WAVE_RE.search(handoff_text)
    recent_progress: list[dict[str, Any]] = []
    latest_by_document: dict[tuple[str, ...], dict[str, Any]] = {}
    for item in change_sets["wave"] + change_sets["plan"]:
        path = item.get("path") or ""
        wave_id = item.get("wave_id") or ""
        identity = (path,) if path else (item["scope"], wave_id, item["change_id"])
        for entry in item.get("progress_log", []):
            row = {
                "change_id": item["change_id"],
                "spec_id": item["change_id"],
                "wave_id": wave_id,
                "path": path,
                "title": item["title"],
                "scope": item["scope"],
                "date": entry["date"],
                "update": entry["update"],
                "evidence": entry.get("evidence", ""),
            }
            recent_progress.append(row)
            previous = latest_by_document.get(identity)
            if previous is None or row["date"] >= previous["date"]:
                latest_by_document[identity] = row
    recent_changes = sorted(latest_by_document.values(), key=lambda row: row["date"], reverse=True)
    recent_progress.sort(key=lambda row: row.get("date", ""), reverse=True)
    return {
        "session_handoff_path": "docs/agents/session-handoff.md",
        "session_handoff_active_wave": active_match.group(1).strip() if active_match else "",
        "recent_progress": recent_progress[:10],
        "recent_changes": recent_changes[:10],
        "files_changed_all": list_git_changed_files(root),
    }


def _index_stats(meta: Any, build_stats: Any, index_dir: "Path | None" = None) -> dict[str, Any]:
    """Merge the store build snapshot + index-build-stats.json into a flat stats dict.

    Files and chunk counts are read from the actual chunk data when index_dir is
    provided. The local index uses SQLite vector layers,
    so the dashboard no longer reads legacy `docs.json` / `code.json` chunks.
    """
    m = meta if isinstance(meta, dict) else {}
    s = build_stats if isinstance(build_stats, dict) else {}
    model_versions = m.get("model_versions") or {}

    doc_chunks = 0
    code_chunks = 0
    if index_dir is not None:
        doc_chunks, code_chunks = _vector_table_stats(index_dir)
    # Files-indexed: the store's bounded file_count (review fix), then the
    # build-stats sidecar, then chunk totals as the last resort.
    files_indexed = int(
        m.get("file_count", 0)
        or s.get("files_indexed", 0)
        or len(m.get("file_meta") or {})
        or (doc_chunks + code_chunks)
    )
    if not doc_chunks:
        doc_chunks = int(s.get("doc_chunks", 0))
    if not code_chunks:
        code_chunks = int(s.get("code_chunks", 0))

    docs_model = str(model_versions.get("docs", "") or "")
    code_model = str(model_versions.get("code", "") or "")
    return {
        "present": bool(m),
        "built_at": m.get("built_at", "") or s.get("built_at", ""),
        "files_indexed": files_indexed,
        "doc_chunks": doc_chunks,
        "code_chunks": code_chunks,
        "elapsed_seconds": int(s.get("elapsed_seconds") or 0),
        "mode": str(s.get("mode", "")),
        "model": docs_model or code_model,
        "docs_model": docs_model,
        "code_model": code_model,
    }


def collect_health(root: Path, wave_count: int, change_sets: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    from index_state_store import lexical_statistics

    # Wave 1p4ww: single project index — the framework layer is folded in.
    index_dir        = root / ".wavefoundry" / "index"
    index_meta, index_diagnostic = _read_store_build_meta(index_dir)  # 1sed6: bounded store summary (scalars + file_count)
    index_stats      = _read_json(index_dir    / "index-build-stats.json", {})
    project_graph    = read_graph_payload(root, "project")
    project_build    = server.index_build_status_response(root, layer="project").get("data", {})
    project_health   = _index_stats(index_meta,    index_stats,    index_dir)
    if index_diagnostic is not None:
        # Wave 21s7b: the store was not read, so the build-stats sidecar's built_at is not
        # the index's update time.
        project_health["diagnostic"] = index_diagnostic
        project_health["built_at"] = ""
    if isinstance(project_build, dict):
        project_state = str(project_build.get("build_status") or project_build.get("state") or "").strip().lower()
        if project_state in {"running", "failed"}:
            if "state" in project_build and "build_status" not in project_build:
                project_build = {**project_build, "build_status": project_build.get("state")}
            project_health.update(project_build)
        elif project_build.get("stale_locks_cleaned"):
            project_health["stale_locks_cleaned"] = project_build["stale_locks_cleaned"]
    return {
        "docs_lint": {"status": "unknown", "reason": "Run on demand outside the dashboard poll loop."},
        "index": {
            "project": project_health,
        },
        "graph": {
            "project": project_graph,
        },
        "lexical": {
            "project": lexical_statistics(index_dir),
        },
        "counts": {
            "waves": wave_count,
            "wave_changes": len(change_sets["wave"]),
            "planned_changes": len(change_sets["plan"]),
        },
    }


_AGENT_ROLE_RE   = re.compile(r"^Role:\s+(.+)$", re.MULTILINE)
_AGENT_CATEGORY_RE = re.compile(r"^Category:\s+(.+)$", re.MULTILINE)

_HEADER_STRIP_PREFIXES = (
    "Owner:", "Status:", "Category:", "Last verified:", "Role:", "Actor:",
    "Schema version:", "Last distilled:",
)


def _strip_agent_header(text: str) -> str:
    """Strip the metadata header block from an agent doc, returning the body.

    Tolerates blank lines within the header block (common in journal files).
    Stops at the first non-blank line that does not match a known metadata prefix.
    """
    lines = text.splitlines()
    i = 0
    if lines and lines[i].startswith("# "):
        i += 1
    while i < len(lines):
        stripped = lines[i].strip()
        if not stripped:
            i += 1
            continue
        if any(stripped.startswith(p) for p in _HEADER_STRIP_PREFIXES):
            i += 1
            continue
        break
    return "\n".join(lines[i:]).strip()


_REVIEW_SUFFIXES = ("-reviewer", "-auditor", "-tester")
_REVIEW_STEMS = frozenset({"reality-checker"})
_COORDINATE_STEMS = frozenset({"investigator", "planner", "wave-coordinator", "council-chair", "wave-council", "platform-mapping", "session-handoff"})
_COORDINATE_SUFFIXES = ("-coordinator", "-moderator")
_FACTOR_PREFIX = "factor-"
# Pattern-based: any stem ending with these suffixes is a hands-on builder.
# Exact matches cover framework agents whose stems don't end in a build suffix.
_BUILD_SUFFIXES = ("-engineer", "-developer", "-builder", "-automator", "-programmer", "-coder")
_BUILD_STEMS = frozenset({"implementer"})


def _classify_agent_category(stem: str, group: str) -> str:
    """Map an agent file stem + group to a functional display category."""
    if stem.startswith(_FACTOR_PREFIX):
        return "factor"
    if group == "persona":
        return "persona"
    if group == "journal":
        return "journal"
    if group == "factor":
        return "factor"
    if group == "specialist":
        return "specialist"
    if stem in _REVIEW_STEMS or any(stem.endswith(s) for s in _REVIEW_SUFFIXES):
        return "review"
    if stem in _COORDINATE_STEMS or any(stem.endswith(s) for s in _COORDINATE_SUFFIXES):
        return "coordinate"
    if stem in _BUILD_STEMS or any(stem.endswith(s) for s in _BUILD_SUFFIXES):
        return "build"
    return "specialist"


def _build_participant_usage_map(waves: list[dict[str, Any]]) -> dict[str, int]:
    """Count wave participations per role name (file-stem key: lowercase, hyphenated)."""
    counts: dict[str, int] = {}
    for wave in waves:
        seen_in_wave: set[str] = set()
        for pt in wave.get("participants", []):
            role = re.sub(r"\s+", "-", pt.get("role", "").strip().lower())
            if role and role not in seen_in_wave:
                counts[role] = counts.get(role, 0) + 1
                seen_in_wave.add(role)
    return counts


def _collect_agents_from_dir(
    agents_dir: Path, group: str, usage_map: dict[str, int] | None = None
) -> list[dict[str, Any]]:
    results = []
    for path in sorted(agents_dir.glob("*.md")):
        if path.name.lower() == "readme.md":
            continue
        if group == "agent" and path.stem.startswith(_FACTOR_PREFIX):
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            continue
        role_m = _AGENT_ROLE_RE.search(text)
        if not role_m:
            continue  # No Role: field — not an agent role doc
        category_m = _AGENT_CATEGORY_RE.search(text)
        title_m = _TITLE_RE.search(text)
        title = title_m.group(1).strip() if title_m else path.stem.replace("-", " ").title()
        for prefix in ("Persona — ", "Persona: ", "Journal — ", "Specialist — "):
            if title.startswith(prefix):
                title = title[len(prefix):]
                break
        usage = (usage_map or {}).get(path.stem, 0)
        results.append({
            "name": title,
            "group": group,
            "category": category_m.group(1).strip() if category_m else _classify_agent_category(path.stem, group),
            "role": role_m.group(1).strip(),
            "usage_count": usage,
            "path": str(path.relative_to(path.parent.parent.parent)).replace("\\", "/"),
            "body": _strip_agent_header(text),
        })
    return results


def _collect_factor_agents(root: Path, usage_map: dict[str, int] | None = None) -> list[dict[str, Any]]:
    """Collect factor-review agents from canonical docs, falling back to wrappers."""
    factors_dirs = []
    docs_factor_dir = root / "docs" / "agents"
    if docs_factor_dir.is_dir():
        factors_dirs.append(docs_factor_dir)
    legacy_factor_dir = root / ".claude" / "agents"
    if not factors_dirs and legacy_factor_dir.is_dir():
        factors_dirs.append(legacy_factor_dir)
    results: list[dict[str, Any]] = []
    for factors_dir in factors_dirs:
        for path in sorted(factors_dir.glob("factor-*.md")):
            try:
                text = path.read_text(encoding="utf-8")
            except OSError:
                continue
            category_m = _AGENT_CATEGORY_RE.search(text)
            title_m = _TITLE_RE.search(text)
            title = title_m.group(1).strip() if title_m else path.stem.replace("-", " ").title()
            if title.startswith("Factor ") and " — " in title:
                title = title.split(" — ", 1)[1].strip() or title
            usage = (usage_map or {}).get(path.stem, 0)
            results.append({
                "name": title,
                "group": "factor",
                "category": category_m.group(1).strip() if category_m else _classify_agent_category(path.stem, "factor"),
                "role": path.stem,
                "usage_count": usage,
                "path": str(path.relative_to(root)).replace("\\", "/"),
                "body": _strip_agent_header(text),
            })
    return results


def collect_agents(root: Path, usage_map: dict[str, int] | None = None) -> list[dict[str, Any]]:
    agents_root = root / "docs" / "agents"
    if not agents_root.is_dir():
        return []
    agents: list[dict[str, Any]] = []
    agents.extend(_collect_agents_from_dir(agents_root, "agent", usage_map))
    for sub, group in [("personas", "persona"), ("specialists", "specialist")]:
        subdir = agents_root / sub
        if subdir.is_dir():
            agents.extend(_collect_agents_from_dir(subdir, group, usage_map))
    agents.extend(_collect_factor_agents(root, usage_map))
    agents.sort(key=lambda a: a["name"])
    return agents


def collect_git_stats(root: Path) -> dict[str, Any]:
    """Collect local git statistics for the dashboard hero area."""
    def run(*args: str) -> str:
        try:
            r = _run_tree_kill(
                ["git", *args], cwd=root, capture_output=True, text=True, timeout=5
            )
            return r.stdout.strip() if r.returncode == 0 else ""
        except Exception:
            return ""

    def run_raw(*args: str) -> str:
        # NUL-delimited (-z) output must NOT be stripped: leading whitespace is
        # significant — an unstaged-change record begins with a space in its XY code
        # (" M path"), and a filename may itself begin/end with whitespace. Stripping
        # the whole blob corrupts the first/last token (and can drop a short first
        # record below the 4-char floor). Mirror list_git_changed_files's raw read.
        try:
            r = _run_tree_kill(
                ["git", *args], cwd=root, capture_output=True, text=True, timeout=5
            )
            return r.stdout if r.returncode == 0 else ""
        except Exception:
            return ""

    branch = run("rev-parse", "--abbrev-ref", "HEAD")
    if branch == "HEAD":
        branch = run("rev-parse", "--short", "HEAD")

    commit_hash = run("rev-parse", "--short", "HEAD")
    commit_msg  = run("log", "-1", "--format=%s")
    commit_date = run("log", "-1", "--format=%cd", "--date=short")

    # File count: all modified/deleted/untracked files, enumerated individually.
    # --untracked-files=all expands fully-untracked dirs (default porcelain collapses
    # them to one "?? dir/" line) and -z gives raw paths + structural rename handling,
    # matching list_git_changed_files so the tile count equals the dialog list length
    # (below the dialog's 500-row cap).
    status_out = run_raw("status", "--porcelain", "--untracked-files=all", "-z")
    files_changed = sum(
        1 for _xy, rel in _iter_porcelain_z(status_out) if rel and not rel.endswith("/")
    )

    # Line stats: tracked file changes vs HEAD (staged + unstaged)
    shortstat = run("diff", "HEAD", "--shortstat")
    lines_added = lines_removed = 0
    if shortstat:
        if m := re.search(r"(\d+) insertion", shortstat):
            lines_added = int(m.group(1))
        if m := re.search(r"(\d+) deletion", shortstat):
            lines_removed = int(m.group(1))

    # Add lines from untracked files (git diff HEAD omits these entirely).
    # -z yields raw, unquoted, NUL-delimited paths so non-ASCII / spaced names
    # resolve on disk (a bare line-based listing would octal-escape them).
    untracked = run_raw("ls-files", "--others", "--exclude-standard", "-z")
    for rel in (untracked.split("\0") if untracked else []):
        if not rel or rel.endswith("/"):  # skip directory entries (e.g. nested worktrees)
            continue
        try:
            data = (root / rel).read_bytes()
            if b"\x00" in data:  # binary file — skip to avoid garbage line counts
                continue
            lines_added += data.count(b"\n") + (1 if data and not data.endswith(b"\n") else 0)
        except OSError:
            pass

    ahead = behind = 0
    upstream = run("rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}")
    if upstream:
        ab = run("rev-list", "--count", "--left-right", f"{upstream}...HEAD")
        if "\t" in ab:
            b, a = ab.split("\t", 1)
            behind = int(b) if b.isdigit() else 0
            ahead  = int(a) if a.isdigit() else 0

    return {
        "branch": branch,
        "commit_hash": commit_hash,
        "commit_message": (commit_msg[:72] + "…") if len(commit_msg) > 72 else commit_msg,
        "commit_date": commit_date,
        "files_changed": files_changed,
        "lines_added": lines_added,
        "lines_removed": lines_removed,
        "ahead": ahead,
        "behind": behind,
    }


def collect_checklist_counts(changes: list[dict[str, Any]]) -> dict[str, dict[str, int]]:
    """Count literal markers in readable documents, without lifecycle inference."""
    counts = {
        "criteria": {"done": 0, "deferred": 0, "open": 0, "total": 0, "not_this_scope": 0},
        "tasks": {"done": 0, "deferred": 0, "open": 0, "total": 0},
    }
    for change in changes:
        if change.get("read_error"):
            continue
        for group, field in (("criteria", "ac_items"), ("tasks", "tasks_items")):
            for item in change.get(field, []):
                if group == "criteria" and item.get("priority") == "not-this-scope":
                    counts[group]["not_this_scope"] += 1
                    continue
                mark = item.get("checkbox_mark")
                state = "done" if mark == "x" else "deferred" if mark == "~" else "open"
                counts[group][state] += 1
                counts[group]["total"] += 1
    return counts


def collect_progress(waves: list[dict[str, Any]], change_sets: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    """Shared all-admitted Progress; lifecycle rows and literal checklists are distinct."""
    closed_ids = {w["wave_id"] for w in waves if str(w.get("status") or "").lower() in {"closed", "completed"}}
    in_waves = change_sets.get("wave", [])
    counts = collect_checklist_counts(in_waves)
    missing = max(0, sum(int(w.get("change_count") or 0) for w in waves) - len(in_waves))
    unreadable = sum(bool(c.get("read_error")) for c in in_waves)
    closed_changes = sum(w.get("change_count") or 0 for w in waves if w["wave_id"] in closed_ids)
    done_statuses = _lint_constants().DONE_CHANGE_STATUSES
    return {
        "waves": {"done": sum(1 for w in waves if w["wave_id"] in closed_ids), "total": len(waves)},
        "changes": {"done": closed_changes + sum(1 for c in in_waves if c.get("admitted_wave_id", c.get("wave_id")) not in closed_ids and str(c.get("status") or "").lower() in done_statuses),
                    "total": len(in_waves) + missing},
        **counts,
        "coverage": {
            "complete": not (missing or unreadable),
            "missing_admitted_documents": missing,
            "unreadable_change_documents": unreadable,
            "warning": "Checklist coverage is incomplete; counts include only readable admitted documents." if missing or unreadable else None,
        },
    }


def collect_dashboard_snapshot(root: Path, skip_git: bool = False) -> dict[str, Any]:
    config = read_dashboard_config(root)
    waves = collect_waves(root)
    change_sets = collect_changes(root)
    current_diagnostic = None
    try:
        current = server.current_wave(root)
    except server.AmbiguousCurrentWave as exc:
        current = None
        current_diagnostic = {"code": "ambiguous_current_wave", "message": str(exc)}
    manifest = read_prompt_manifest(root)
    project_name = derive_project_name(root)
    change_lookup = {c["change_id"]: c for c in change_sets["wave"]}
    metrics = _wave_only_metric_counts(
        waves,
        change_sets["wave"],
        change_sets["plan"],
        current.get("wave_id") if isinstance(current, dict) else None,
    )
    for wave in waves:
        wave["changes"] = [
            {
                "id": c["id"],
                "status": c.get("status", "unknown"),
                "title": change_lookup.get(c["id"], {}).get("title", c["id"]),
                "description": change_lookup.get(c["id"], {}).get("description", ""),
                "kind": change_lookup.get(c["id"], {}).get("kind", "change"),
            }
            for c in wave.get("changes", [])
        ]
    wave_status_counts: dict[str, int] = {}
    for wave in waves:
        status = str(wave["status"]).lower()
        wave_status_counts[status] = wave_status_counts.get(status, 0) + 1
    return {
        "generated_at": datetime.now(UTC).isoformat(),
        "config": {
            "poll_interval_ms": config["poll_interval_ms"],
            "entrypoint": config["entrypoint"],
            "terminology": config["terminology"],
            "planning": config["planning"],
            "terminology_ignored": config["terminology_ignored"],
            # Wave 1zoju (1zody): the page's isDone reads this, not a list of its own.
            "done_change_statuses": sorted(_lint_constants().DONE_CHANGE_STATUSES),
        },
        "project": {
            "name": project_name,
            "repo_root": str(root),
            "repo_basename": root.name,
            "readme_title": read_readme_title(root),
            "framework_revision": str(manifest.get("framework_revision", "")),
            "framework_version": read_framework_version(root),
            "project_archetypes": read_repo_profile(root).get("project_archetypes", []),
            "active_wave_id": current.get("wave_id") if isinstance(current, dict) else None,
            "current_wave_diagnostic": current_diagnostic,
            "wave_status_counts": wave_status_counts,
            "public_prompt_count": len(manifest.get("public_prompt_surface", [])) if isinstance(manifest.get("public_prompt_surface"), list) else 0,
        },
        "waves": waves,
        "changes": {
            "in_waves": change_sets["wave"],
            "staged": change_sets["plan"],
        },
        "progress": collect_progress(waves, change_sets),
        "metrics": {
            "waves": {
                "active": len([wave for wave in waves if wave["status"] == "active"]),
                "pending": sum(_is_pending_wave(wave["status"]) for wave in waves),
                "total": len(waves),
            },
            **metrics,
        },
        "activity": collect_activity(root, change_sets),
        "health": collect_health(root, len(waves), change_sets),
        "agents": collect_agents(root, _build_participant_usage_map(waves)),
        "git": {} if skip_git else collect_git_stats(root),
    }
