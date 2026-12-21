#!/usr/bin/env python3

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from datetime import date
from pathlib import Path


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

import venv_bootstrap  # the single venv resolver (wave 1p7pl)
import subprocess_util  # shared subprocess isolation (wave 1p8gu)
import record_paths  # record roots (wave 1y0gz)
import line_endings  # the in-place line-ending rule (wave 244in, change 244fj)
import cli_stdio  # shared UTF-8 stdio reconfigure (wave 1p8gv)
from wave_lint_lib.helpers import is_wave_evidence

# Activate the shared tool venv IN-PROCESS before any heavy work (wave 1p7pl/1p802). No-op when
# already in the venv or when it does not exist yet (fresh bootstrap).
venv_bootstrap.activate_tool_venv()
# Wave 1p8gv: CLI entry — UTF-8 stdout/stderr so non-ASCII prints never raise on a cp1252 console.
cli_stdio.configure_utf8_stdio()

LAST_VERIFIED_PATTERN = re.compile(r"^(Last verified:\s+)(\d{4}-\d{2}-\d{2})(?=\r?$)", re.MULTILINE)


def project_root() -> Path:
    """Return the project root from ``PROJECT_ROOT`` env var or CWD.

    Intentional differences from the copies in other scripts:
    - Only reads ``PROJECT_ROOT`` (not ``REPO_ROOT``) — the gardener is always
      invoked with an explicit env var or from the correct working directory.
    - Does not walk up the directory tree; relies on the caller to set the env.
    - Never returns ``None``.

    Cross-reference: ``server._discover_root``, ``indexer._discover_root``,
    ``lifecycle_id.discover_repo_root``, ``render_platform_surfaces.discover_repo_root``.
    A future consolidation task should unify these into a shared utility.
    """
    env_root = os.environ.get("PROJECT_ROOT")
    return (Path(env_root) if env_root else Path.cwd()).resolve()


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Wave Framework docs gardener")
    parser.add_argument("--date", required=False, help="YYYY-MM-DD date override (defaults to today)")
    parser.add_argument("--preserve-handoff", action="store_true",
                        help="Leave the shared session handoff untouched when closing another wave")
    parser.add_argument(
        "--paths",
        nargs="+",
        metavar="REL_PATH",
        help="Stamp only the named docs, excluding wave evidence and archives",
    )
    parser.add_argument(
        "--all-docs",
        action="store_true",
        help="Stamp Markdown under docs/ and record roots, excluding wave evidence and archives",
    )
    return parser.parse_args(argv)


def validate_args(args: argparse.Namespace) -> None:
    if args.all_docs and args.paths:
        raise SystemExit("docs-gardener: --all-docs and --paths are mutually exclusive")


def markdown_scan_roots(root: Path) -> list[Path]:
    """Directories the gardener walks (wave 1y0gz): ``docs/`` plus each record
    root (waves, plans) that lies outside ``docs/``, so a relocated layout is
    stamped like the shipped one. Fail-closed: an invalid layout stops the run
    with its ``record_layout_invalid:`` diagnostics rather than gardening a
    guessed root."""
    docs_root = root / "docs"
    try:
        roots = record_paths.load_record_roots(root)
    except record_paths.RecordLayoutInvalid as exc:
        raise SystemExit("docs-gardener: " + "; ".join(exc.diagnostics)) from exc
    scan_roots = [docs_root]
    for record_root in (roots.waves, roots.plans):
        try:
            record_root.relative_to(docs_root)
        except ValueError:
            if record_root not in scan_roots:
                scan_roots.append(record_root)
    return scan_roots


def _under_a_scan_root(scan_roots: list[Path], candidate: Path) -> bool:
    for scan_root in scan_roots:
        try:
            candidate.relative_to(scan_root.resolve())
            return True
        except ValueError:
            continue
    return False


def iter_markdown_docs(root: Path):
    for scan_root in markdown_scan_roots(root):
        if not scan_root.exists():
            continue
        for path in scan_root.rglob("*.md"):
            if path.is_file():
                yield path


def _run_tree_kill(cmd, **kwargs):
    """Run ``cmd`` so a timeout ends its whole process tree (wave 1z8ox).

    The helper is resolved at call time: an upgrade runner may have an older
    ``subprocess_util`` loaded that lacks ``run_with_tree_kill``, so fall back
    to ``isolated_run``.
    """
    run = getattr(subprocess_util, "run_with_tree_kill", None) or subprocess_util.isolated_run
    return run(cmd, **kwargs)


def collect_changed_markdown_paths(root: Path) -> list[Path]:
    scan_roots = markdown_scan_roots(root)
    if not (root / "docs").exists():
        return []
    try:
        proc = _run_tree_kill(
            ["git", "-C", str(root), "diff", "--name-only", "HEAD"],
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return []
    if proc.returncode != 0:
        return []
    out: list[Path] = []
    for line in proc.stdout.splitlines():
        line = line.strip()
        if not line.endswith(".md"):
            continue
        candidate = (root / line).resolve()
        if not _under_a_scan_root(scan_roots, candidate):
            continue
        if candidate.is_file():
            out.append(candidate)
    return sorted(set(out))


def resolve_path_args(root: Path, rel_parts: list[str]) -> list[Path]:
    scan_roots = markdown_scan_roots(root)
    resolved: list[Path] = []
    for raw in rel_parts:
        p = (root / raw).resolve()
        if not _under_a_scan_root(scan_roots, p):
            raise SystemExit(f"docs-gardener: path must be under docs/ or a record root: {raw}")
        if not p.is_file():
            raise SystemExit(f"docs-gardener: not a file: {raw}")
        if p.suffix.lower() != ".md":
            raise SystemExit(f"docs-gardener: expected markdown file: {raw}")
        resolved.append(p)
    return resolved


def _stampable_docs(root: Path, paths: list[Path]) -> list[Path]:
    """Protect archives and raw captures even when selected through an alias."""
    roots = record_paths.load_record_roots(root)
    archive = roots.archive.resolve() if roots.archive is not None else None
    wave_dirs = None
    kept = []
    for path in paths:
        try:
            target = path.resolve()
        except (OSError, RuntimeError):
            continue
        if archive is not None and target.is_relative_to(archive):
            continue
        if "evidence" in target.parts:
            if wave_dirs is None:
                wave_dirs = set(record_paths.discover_wave_dirs(root, roots))
            if is_wave_evidence(target, wave_dirs):
                continue
        kept.append(path)
    return kept


def _modification_time(path: Path) -> float:
    return path.stat().st_mtime


def _without_date_line(data: bytes) -> str:
    # Compare as the checkout sees it: CRLF and LF are the same content, so a
    # core.autocrlf=true working copy matches its LF blob.
    text = data.replace(b"\r\n", b"\n").decode("utf-8", errors="surrogateescape")
    return LAST_VERIFIED_PATTERN.sub(r"\g<1>", text, count=1)


# One timeout for the whole batched HEAD read (change 23qo8). With the 120
# second ``git diff`` before it, the run stays inside the callers' 180 second
# gardener limit.
HEAD_READ_TIMEOUT_SECONDS = 45
_BATCH_OBJECT_HEADER = re.compile(rb"(?:[0-9a-f]{40}|[0-9a-f]{64}) ([a-z]+) ([0-9]+)")
_BATCH_SUBMODULE_REPLY = re.compile(rb"(?:[0-9a-f]{40}|[0-9a-f]{64}) submodule")


def _read_head_versions(root: Path, paths: list[Path]) -> dict[Path, bytes]:
    """The ``HEAD`` bytes of each document in ``paths`` that Git returned,
    read with one ``git cat-file --batch`` call (change 23qo8).

    A document absent from the result has no usable ``HEAD`` version and
    counts as differing. That covers a name holding a line feed, carriage
    return or NUL (never sent), a ``missing``, ``ambiguous`` or ``submodule``
    reply and a non-blob object. Any framing violation leaves that document
    and every later one unread; a start failure, a timeout, a non-zero exit
    or bytes after the last reply leave every document unread. Input and
    output stay bytes so each reply's size frames it exactly. Nothing from
    Git's output is reported."""
    sent: list[tuple[Path, bytes]] = []
    for path in paths:
        try:
            name = b"HEAD:./" + os.fsencode(path.relative_to(root).as_posix())
        except (ValueError, UnicodeError):
            continue
        if b"\n" in name or b"\r" in name or b"\0" in name:
            continue
        sent.append((path, name))
    if not sent:
        return {}
    try:
        proc = _run_tree_kill(
            ["git", "-C", str(root), "cat-file", "--batch"],
            input=b"".join(name + b"\n" for _, name in sent),
            capture_output=True,
            timeout=HEAD_READ_TIMEOUT_SECONDS,
            check=False,
        )
    except Exception:  # never raise because of the read; nothing is stamped less
        return {}
    data = proc.stdout
    if proc.returncode != 0 or not isinstance(data, bytes):
        return {}
    versions: dict[Path, bytes] = {}
    # Git writes unpadded decimal sizes. No object in this reply can need
    # more digits than the entire reply's byte length.
    max_size_digits = len(str(len(data)))
    pos = 0
    for path, name in sent:
        end = data.find(b"\n", pos)
        if end < 0:
            return versions
        header = data[pos:end]
        if header in (name + b" missing", name + b" ambiguous") or _BATCH_SUBMODULE_REPLY.fullmatch(header):
            pos = end + 1
            continue
        match = _BATCH_OBJECT_HEADER.fullmatch(header)
        if match is None or match.end(2) - match.start(2) > max_size_digits:
            return versions
        start = end + 1
        stop = start + int(match.group(2))
        if data[stop:stop + 1] != b"\n":
            return versions
        if match.group(1) == b"blob":
            versions[path] = data[start:stop]
        pos = stop + 1
    if pos != len(data):
        return {}
    return versions


def _differs_from_head_outside_date_line(path: Path, head: bytes | None) -> bool:
    """True unless the document matches ``head``, its committed version, apart
    from the ``Last verified`` line. A version that was not obtained (``None``)
    or a working file that cannot be read counts as differing, so a failure
    never suppresses a stamp."""
    if head is None:
        return True
    try:
        return _without_date_line(head) != _without_date_line(path.read_bytes())
    except OSError:
        return True


def _changed_since_stamp(path: Path, run_date: str) -> bool:
    """True when the document's modification date is later than its stamp,
    its stamp is later than the run's date, or either cannot be read."""
    try:
        with path.open("r", encoding="utf-8", errors="replace", newline="") as handle:
            match = LAST_VERIFIED_PATTERN.search(handle.read())
    except OSError:
        return True
    if match is None:
        return True  # nothing to stamp; refresh_last_verified leaves it alone
    try:
        stamp = date.fromisoformat(match.group(2))
    except ValueError:
        return True
    try:
        if stamp > date.fromisoformat(run_date):
            return True
    except ValueError:
        return True
    try:
        modified = date.fromtimestamp(_modification_time(path))
    except (OSError, OverflowError, ValueError):
        return True
    return modified > stamp


def resolve_metadata_targets(root: Path, args: argparse.Namespace,
                             run_date: str | None = None) -> list[Path]:
    if args.all_docs:
        return _stampable_docs(root, sorted(iter_markdown_docs(root)))
    if args.paths:
        return _stampable_docs(root, resolve_path_args(root, args.paths))
    # Default mode (change 23qfz): stamp a Git-changed document only when it
    # changed since its stamp and differs from HEAD outside the date line, so
    # an uncommitted document is not re-dated on every later day.
    if run_date is None:
        run_date = date.today().isoformat()
    candidates = [
        path
        for path in _stampable_docs(root, collect_changed_markdown_paths(root))
        if _changed_since_stamp(path, run_date)
    ]
    heads = _read_head_versions(root, candidates)
    return [path for path in candidates if _differs_from_head_outside_date_line(path, heads.get(path))]


def refresh_last_verified(path: Path, date_value: str) -> bool:
    # Keep the document's terminators outside the date substitution, on every host.
    with path.open("r", encoding="utf-8", errors="replace", newline="") as handle:
        text = handle.read()
    updated = LAST_VERIFIED_PATTERN.sub(rf"\g<1>{date_value}", text, count=1)
    if updated != text:
        path.write_text(updated, encoding="utf-8", newline="")
        return True
    return False


def manifest_path(root: Path) -> Path:
    return root / "docs" / "prompts" / "prompt-surface-manifest.json"


def default_manifest_payload(root: Path | None = None) -> dict:
    # Wave 1y0gz: the waves entries follow the record layout (validated against
    # the root when one is given; the raw constant otherwise).
    waves_rel = (
        record_paths.load_record_roots(root).waves_rel
        if root is not None
        else record_paths.WAVES_ROOT
    )
    return {
        "schema_version": 1,
        "generated_artifacts": [
            "docs/prompts/prompt-surface-manifest.json",
            "docs/agents/session-handoff.md",
            f"{waves_rel}/",
            f"{waves_rel}/README.md",
            "docs/agents/personas/",
            "docs/agents/personas/README.md",
            "docs/reports/",
        ],
        "public_prompt_surface": [],
        "seed_framework_source": ".wavefoundry/framework",
    }


# 1v7a0: keys whose CONTENT the framework owns, so an existing manifest is
# reconciled against `default_manifest_payload` rather than left as installed.
# Scoped deliberately: every other key in a real manifest has a live consumer
# outside this module or in installed targets (`wave_root` is an installed
# manifest key that nothing in this repository reads, since the record layout is
# the `record_paths` constants; it is preserved for target-side consumers rather
# than clobbered; `framework_revision` is read by check_version and
# dashboard_lib; `upgrade_merge_notes` is why reconcile_scan excludes this
# file), and a wholesale payload replacement would be a working-behaviour
# regression rather than a metadata refresh.
_FRAMEWORK_OWNED_MANIFEST_KEYS: tuple[str, ...] = ("generated_artifacts",)

# Entries retired from the framework that linger in installed manifests. The
# key itself is NOT removed: nothing in this repository reads
# `enabled_internal_features`, but a target repo or host integration might, and
# a manifest is the wrong place to prove a negative about out-of-tree readers.
# Pruning the retired VALUE fixes what is demonstrably wrong (the journal
# system is retired) without asserting more than was verified.
_RETIRED_MANIFEST_FEATURES: frozenset[str] = frozenset({"agent_journals"})


def reconcile_manifest_payload(data: dict, default: dict) -> dict:
    """Reconcile framework-owned manifest keys against *default*, in place.

    Drift runs in BOTH directions and both matter: an entry retired from the
    default lingers forever (the reported symptom), and an entry ADDED to the
    default never reaches a repository installed before it existed, which
    leaves the framework's own record of what it generates wrong. Assignment
    rather than a union fixes both; a union would only ever grow the list and
    could never retire an entry.

    Keys the default does not model are untouched.
    """

    for key in _FRAMEWORK_OWNED_MANIFEST_KEYS:
        if key in default:
            data[key] = default[key]
    features = data.get("enabled_internal_features")
    if isinstance(features, list):
        pruned = [f for f in features if f not in _RETIRED_MANIFEST_FEATURES]
        if pruned != features:
            data["enabled_internal_features"] = pruned
    return data


def normalize_manifest_json(data: dict) -> str:
    return json.dumps(data, indent=2, sort_keys=True) + "\n"


def ensure_manifest(root: Path) -> tuple[Path, bool]:
    path = manifest_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        payload = default_manifest_payload(root)
        path.write_text(normalize_manifest_json(payload), encoding="utf-8", newline="")
        return path, True
    with path.open("r", encoding="utf-8", newline="") as handle:
        old_text = handle.read()
    try:
        data = json.loads(old_text)
    except json.JSONDecodeError:
        data = {}
    data.setdefault("schema_version", 1)
    data.setdefault("seed_framework_source", ".wavefoundry/framework")
    # 1v7a0: reconcile the framework-owned keys on EVERY run, including runs
    # that stamp no document, which is the steady state of a well-gardened
    # repository.
    reconcile_manifest_payload(data, default_manifest_payload(root))
    # 1z8tu: the manifest no longer carries a gardening date. Nothing read it,
    # and stamping it made the file change on every gardening day, so an
    # installed manifest drops the key once and the change-only write below
    # then leaves it untouched.
    data.pop("last_gardened_at", None)
    # Wave 244in (244fj): compare LF content, then keep each existing line's
    # ending and give a new line the file's majority ending.
    new_text = normalize_manifest_json(data)
    if new_text == line_endings.to_lf(old_text):
        return path, False
    path.write_text(line_endings.merge(old_text, new_text), encoding="utf-8", newline="")
    return path, True


def ensure_session_handoff(root: Path, date_value: str) -> tuple[Path, bool]:
    path = root / "docs" / "agents" / "session-handoff.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        return path, False
    lines = [
        "# Session Handoff",
        "",
        "Owner: Engineering",
        "Status: generated",
        f"Last verified: {date_value}",
        "",
        "## Purpose",
        "",
        "Holds paused-work state for unfinished multi-step work.",
        "",
        "## Current State",
        "",
        "- No active handoff recorded.",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="")
    return path, True


def gardener_run(root: Path, args: argparse.Namespace) -> tuple[int, list[str]]:
    root = root.resolve()
    validate_args(args)
    date_value = args.date or date.today().isoformat()
    updated_paths: list[str] = []
    stamped_paths: list[str] = []

    targets = resolve_metadata_targets(root, args, date_value)
    preserve_handoff = getattr(args, "preserve_handoff", False)
    if preserve_handoff:
        handoff = root / "docs/agents/session-handoff.md"
        targets = [path for path in targets if path != handoff]
    for path in targets:
        if refresh_last_verified(path, date_value):
            rel = path.relative_to(root).as_posix()  # Wave 1p6dx: forward-slash rels in output
            updated_paths.append(rel)
            stamped_paths.append(rel)

    manifest_p, manifest_wrote = ensure_manifest(root)
    if manifest_wrote:
        updated_paths.append(manifest_p.relative_to(root).as_posix())  # Wave 1p6dx: forward-slash

    if not preserve_handoff:
        sh_path, sh_created = ensure_session_handoff(root, date_value)
        if sh_created:
            updated_paths.append(sh_path.relative_to(root).as_posix())

    if not stamped_paths:
        print("docs-gardener: ok (nothing to report)")
        return 0, sorted(set(updated_paths))

    # Wave 1tbvo: no reindex report is written — nothing consumed the dated
    # files and every validator already exempted them. Stdout and the returned
    # list are the record of what was stamped; git history keeps the rest.
    # The per-path `docs-gardener: updated <path>` lines are a STABLE OUTPUT
    # CONTRACT parsed by run_garden() in server_impl.py — the MCP envelope's
    # updated/files_updated fields and the background index refresh depend on
    # them. Change both sides together.
    paths_for_body = sorted(set(updated_paths))
    for rel in paths_for_body:
        print(f"docs-gardener: updated {rel}")
    print(f"docs-gardener: stamped {len(stamped_paths)} doc(s)")
    return 0, paths_for_body


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    code, _paths = gardener_run(project_root(), args)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
