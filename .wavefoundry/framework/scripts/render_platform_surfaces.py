#!/usr/bin/env python3
"""Render host hook/config surfaces, including the sole Codex MCP writer."""

from __future__ import annotations

import argparse
import copy
import json
import os
import subprocess
import sys
from pathlib import Path
from textwrap import dedent

# Change 1zyv1: bytecode goes only to the project cache (``bytecode_cache``),
# never beside the sources; writes stay off until configure() enables the cache.
if __name__ == "__main__" or sys.pycache_prefix is None:
    sys.dont_write_bytecode = True
import bytecode_cache  # noqa: E402

if __name__ == "__main__":
    bytecode_cache.configure()

import contained_files  # contained repository reads and writes (wave 200ey, change 1zyv2)
import line_endings  # the in-place line-ending rule (wave 244in, change 244fj)
import subprocess_util


FRAMEWORK_RENDERER_REL = ".wavefoundry/framework/scripts/render_platform_surfaces.py"
GUARD_OVERRIDES_REL = ".wavefoundry/guard-overrides.json"

# No tracked surface embeds a machine-specific venv path. Host configs use their verified owner-root,
# workspace-root, or config-relative contract; root-only hosts remain explicitly root-only. The bin
# shims are thin `exec python3 <script>` forwarders.
# Each rendered `.py` body self-bootstraps
# into the tool venv first-line via the single `venv_bootstrap` resolver (goal B).


def discover_repo_root() -> Path:
    """Walk up from CWD to find the repo root for the renderer.

    Intentional differences from the copies in other scripts:
    - Anchors on ``FRAMEWORK_RENDERER_REL`` (presence of this script itself)
      rather than ``docs/workflow-config.json``, so it works even when the
      framework bundle is deployed without a full docs tree.
    - Never returns ``None`` — falls back to the script's own grandparent.

    Cross-reference: ``server._discover_root``, ``indexer._discover_root``,
    ``lifecycle_id.discover_repo_root``, ``docs_gardener.project_root``.
    A future consolidation task should unify these into a shared utility.
    """
    for env_key in ("PROJECT_ROOT", "REPO_ROOT"):
        raw = os.environ.get(env_key)
        if raw:
            candidate = Path(raw).expanduser().resolve()
            if (candidate / FRAMEWORK_RENDERER_REL).is_file():
                return candidate
    cwd = Path.cwd().resolve()
    for candidate in (cwd, *cwd.parents):
        if (candidate / FRAMEWORK_RENDERER_REL).is_file():
            return candidate
    return Path(__file__).resolve().parents[3]


def detect_platforms(repo_root: Path) -> set[str]:
    # Claude and Codex are framework baseline surfaces.  Codex config ownership
    # lives here even when the target does not yet have a `.codex/` directory.
    platforms: set[str] = {"claude", "codex"}
    if (repo_root / ".cursor").exists():
        platforms.add("cursor")
    if (repo_root / ".github" / "copilot-instructions.md").exists():
        platforms.add("copilot")
    if (repo_root / ".junie" / "guidelines.md").exists():
        platforms.add("junie")
    if (repo_root / ".windsurf").exists():
        platforms.add("windsurf")
    if (repo_root / ".agents").exists():
        platforms.add("antigravity")
    return platforms


def ensure_parent(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)


# Wave 1t72b (1t729): manifest of files this render actually changed. The
# collector records from INSIDE the write chokepoint (never a parallel list)
# and only new-or-changed content counts — a byte-identical rewrite is not
# "written" for manifest purposes even though the write still happens.
_MANIFEST_WRITTEN: list[Path] | None = None


def _manifest_start() -> None:
    global _MANIFEST_WRITTEN
    _MANIFEST_WRITTEN = []


def _manifest_record(path: Path, changed: bool) -> None:
    if _MANIFEST_WRITTEN is not None and changed:
        _MANIFEST_WRITTEN.append(path)


def _rel_label(repo_root: Path, path: Path) -> str:
    """``path`` relative to ``repo_root`` (as given or resolved), else its name:
    the only spelling a refusal message carries (never an absolute path)."""
    for base in (Path(repo_root), Path(repo_root).resolve()):
        try:
            return Path(path).relative_to(base).as_posix()
        except ValueError:
            continue
    return Path(path).name


def read_repo_text(repo_root: Path, path: Path, *, translate_newlines: bool = True) -> str:
    """Read a repository file through the contained read (wave 200ey, change 1zyv2).

    A link leaving the repository, a special file or a file over
    ``contained_files.DEFAULT_MAX_BYTES`` raises ``ContainedFileRefused`` (an
    ``OSError``, so each caller's existing unreadable-file handling applies)
    whose text names the repository-relative path and the cause class. Decodes
    as strict UTF-8; ``translate_newlines`` applies ``read_text``'s universal
    newlines, otherwise the text is verbatim (``open(newline="")``)."""
    try:
        data = contained_files.read_contained_bytes(
            repo_root, path, max_bytes=contained_files.DEFAULT_MAX_BYTES
        )
    except contained_files.ContainedFileRefused as exc:
        raise contained_files.ContainedFileRefused(
            f"{_rel_label(repo_root, path)} {exc.cause}"
        ) from None
    text = data.decode("utf-8")
    if translate_newlines:
        text = text.replace("\r\n", "\n").replace("\r", "\n")
    return text


def write_text(path: Path, content: str, executable: bool = False, *, root: Path) -> None:
    """Write ``content`` verbatim through the contained write rooted at ``root``.

    Wave 200ey (change 1zyv2): ``contained_files.write_contained_bytes`` refuses a
    link leaving the repository (final or directory component) and a special
    file, publishes through an exclusive temporary file and ``os.replace``, and
    sets the mode on the descriptor (``executable`` adds ``0o111``), so nothing
    is written or re-moded through a link. A refusal raises ``RuntimeError``
    naming the repository-relative path and the cause class.
    """
    # The content is encoded verbatim (no newline translation), so the embedded line
    # terminators are byte-identical on every rendering host (wave 1p7tz): the `wf.cmd`
    # source carries CRLF and the `wf` bash shim and rendered `.py` hooks carry LF.
    try:
        parts = contained_files._lexical_parts(root, path)
        # Existing skipped cleanup entries never become write authorization.
        # Inspect the raw lexical chain; the ordinary writer retains its
        # descriptor and unchanged-byte/mode behavior after this preflight.
        current = root.resolve()
        for part in parts:
            current /= part
            try:
                entry = os.lstat(current)
            except FileNotFoundError:
                break
            if contained_files._is_link_entry(current, entry):
                raise contained_files.ContainedFileRefused(contained_files.CAUSE_LINK_COMPONENT)
        changed = contained_files.write_contained_bytes(
            root, path, content.encode("utf-8"), executable=executable
        )
    except contained_files.ContainedFileRefused as exc:
        raise RuntimeError(f"refused to write {_rel_label(root, path)} ({exc.cause})") from None
    except OSError as exc:
        raise RuntimeError(f"refused to write {_rel_label(root, path)} ({type(exc).__name__})") from None
    # Wave 1zuq3: a byte-identical rewrite writes nothing (only a differing mode is set),
    # so the modification time does not churn; the manifest records changed content only.
    _manifest_record(path, changed)


def remove_files(paths: list[Path], *, root: Path) -> None:
    for path in paths:
        try:
            # Removal's ordinary read rule permits contained parent links;
            # stale platform cleanup deliberately preserves every linked entry.
            parts = contained_files._lexical_parts(root, path)
            descriptor = contained_files.open_contained_dir(root.resolve(), parts[:-1])
            if descriptor is not None:
                os.close(descriptor)
            judged, identity = contained_files.judge_contained_file(root, path)
            contained_files.unlink_contained(root, judged, expected_identity=identity)
        except FileNotFoundError:
            continue
        except OSError as exc:
            cause = getattr(exc, "cause", type(exc).__name__)
            print(f"platform cleanup skipped {_rel_label(root, path)} ({cause}); "
                  "entry preserved; restore a regular unlinked path and retry", file=sys.stderr)


def remove_copilot_artifacts(repo_root: Path) -> None:
    remove_files(
        [
            repo_root / ".github" / "hooks" / "hooks.json",
            repo_root / ".github" / "hooks" / "pre-tool-use",
            repo_root / ".github" / "hooks" / "pre-tool-use.py",
            repo_root / ".github" / "hooks" / "pre-tool-use.cmd",
            repo_root / ".github" / "hooks" / "post-tool-use",
            repo_root / ".github" / "hooks" / "post-tool-use.py",
            repo_root / ".github" / "hooks" / "post-tool-use.cmd",
            repo_root / ".github" / "hooks" / "pre-tool-use.sh",
            repo_root / ".github" / "hooks" / "post-tool-use.sh",
        ], root=repo_root
    )


_PLATFORM_WRITE_ROOTS = {
    "claude": (".claude", ".mcp.json"),
    "cursor": (".cursor",),
    "copilot": (".github",),
    "junie": (".junie", ".aiignore"),
    "windsurf": (".windsurf",),
    "antigravity": (".agents",),
}


def _preflight_platform_render_paths(
    repo_root: Path,
    platforms: set[str],
    detected_platforms: set[str],
) -> None:
    """Refuse every platform write root that resolves outside ``repo_root``.

    This is an orchestration guard, intentionally before cleanup or platform
    entrypoint rendering.  Individual writers retain their narrower checks;
    this pass prevents a late agent-carrier refusal from arriving after an
    earlier platform writer has already followed the same escaped ancestor.
    """

    root = repo_root.resolve()
    destinations = {
        ".codex",
        ".wavefoundry/bin",
        ".wavefoundry/git-hooks",
        ".gitignore",
        ".gitattributes",
    }
    for platform in platforms:
        destinations.update(_PLATFORM_WRITE_ROOTS.get(platform, ()))
    if "copilot" not in detected_platforms:
        destinations.add(".github")
    for destination in sorted(destinations):
        try:
            resolved = (repo_root / destination).resolve(strict=False)
        except OSError as exc:
            raise RuntimeError(
                f"platform render path cannot be resolved safely: {destination}: {exc}"
            ) from exc
        if not resolved.is_relative_to(root):
            raise RuntimeError(
                "platform render path escapes the repository root through a symlink: "
                f"{destination}"
            )


def launcher_command(rel_base: str, project_dir_var: str | None = None, *, fail_closed: bool = False, disable_bytecode: bool = False) -> str:
    """Launcher command for a hook config — ``python3`` invoking the ``.py`` hook body directly.

    When a host supplies an owner-root environment variable, resolve the body
    inside Python rather than relying on shell-specific ``$VAR``/``%VAR%``
    expansion.  Hosts without such an anchor retain their documented root-cwd
    contract; this function never searches upward from an arbitrary cwd.

    Wave 1z822: ``fail_closed`` is for hooks that run before an edit and block it
    by exiting 2. Such a launcher exits 2, not 1, when the project-root variable is
    missing or the body raises, because hosts treat exit 1 as a non-blocking
    warning. It installs ``sys.excepthook`` rather than a ``try`` statement, which
    cannot follow ``;`` on one line; the body's own ``SystemExit`` never reaches
    the hook. The text avoids ``$`` and inner double quotes so PowerShell passes it
    through unchanged. A missing ``python3`` still yields the shell's own status.
    """
    python_command = "python3 -B" if disable_bytecode else "python3"
    parts = ", ".join(repr(part) for part in f"{rel_base}.py".split("/"))
    hook_line = ""
    if fail_closed:
        failure = repr(f"wavefoundry hook {rel_base}.py failed; blocking the edit:")
        hook_line = (
            f"sys.excepthook=lambda t,v,b:(print({failure},repr(v),file=sys.stderr),os._exit(2)); "
        )
    if project_dir_var:
        missing_message = repr(
            f"wavefoundry hook {rel_base}.py: missing project root environment variable "
            f"{project_dir_var}"
        )
        missing = (
            f"(print({missing_message},file=sys.stderr),os._exit(2))"
            if fail_closed else f"sys.exit({missing_message})"
        )
        return (
            f'{python_command} -c "import os,runpy,sys; '
            f"{hook_line}root=os.environ.get('{project_dir_var}'); root or {missing}; "
            f"runpy.run_path(os.path.join(root, {parts}), "
            "run_name='__main__')\""
        )
    if fail_closed:
        return (
            f'{python_command} -c "import os,runpy,sys; '
            f"{hook_line}runpy.run_path(os.path.abspath(os.path.join({parts})), "
            "run_name='__main__')\""
        )
    return f'{python_command} "{rel_base}.py"'


# Single source of truth for Claude hooks. Both the settings renderer
# (render_claude_settings) and the dry-run simulate map (claude_simulate_hooks_source)
# derive from this list so they can NOT drift: every hook rendered into
# .claude/settings.json is also dry-runnable through .claude/hooks/simulate-hooks.py.
# A parity test in tests/test_render_platform_surfaces.py enforces this.
#   name:  the hook script basename under .claude/hooks/ (also the simulate entrypoint key)
#   event: the Claude settings event ("PreToolUse" / "PostToolUse" / "Stop")
#   matcher: tool matcher for the settings entry, or None for unmatched events (Stop)
#   status_message: statusMessage shown by Claude while the hook runs
#   timeout: optional seconds, emitted on the command object only when present
#   disable_bytecode: optional -B for read-only hooks, including launcher imports
# Claude's post-edit subscription names supported edits. Pre-edit receives all
# tools so its classifier can inspect supported paths on unfamiliar names.
CLAUDE_EDIT_TOOL_NAMES: tuple[str, ...] = ("Edit", "Write", "MultiEdit", "NotebookEdit")
CLAUDE_EDIT_MATCHER = "|".join(CLAUDE_EDIT_TOOL_NAMES)
CLAUDE_MODERNIZATION_MATCHER = r"^code-modernization:[A-Za-z0-9][A-Za-z0-9_-]*$"

SESSION_START_TIMEOUT = 15

# Spec 259kb: one host-neutral honest-account hook body, framework-owned. Each
# rendered command passes the host and event; the body owns the fingerprint and
# claim logic. Codex entries are identified by the body's file name.
HONEST_ACCOUNT_BODY_REL = ".wavefoundry/framework/scripts/honest_account_hook.py"
HONEST_ACCOUNT_BODY_NAME = "honest_account_hook.py"
HONEST_ACCOUNT_STOP_TIMEOUT = 30
HONEST_ACCOUNT_BASELINE_TIMEOUT = 5

# Reviewer sections below are retired pending a follow-up spec (spec 25sxh): the
# honest-account body runs the quiet trigger whatever `claude_stop_reviewer` says, so
# the key selects no reviewer. The renderer still reads it, only for the block-cap
# setting, until that follow-up removes the reviewer. The SessionStart baseline
# event is a no-op in the body now. No behavior here changed.
# Spec 25frl registered a native prompt-type Claude Stop reviewer, owned by type
# plus this statusMessage. Spec 25h7r replaced it with the honest-account command
# hook, which runs the local evidence reviewer itself when `claude_stop_reviewer`
# is selected; the renderer keeps this key only to remove a prompt entry left by
# an earlier render.
CLAUDE_STOP_REVIEWER_STATUS = "Wavefoundry Stop reviewer"
CLAUDE_STOP_REVIEWER_CONFIG_KEY = "claude_stop_reviewer"
# Spec 25h7r Requirement 9.3: a host backstop above the reviewer's own bound of
# four blocks per request. Experiment E1 (Claude Code 2.1.341, print mode):
# with the cap at N the host honours N blocks and ignores the next. The
# renderer owns the key only while the reviewer is selected and only at this
# value; an operator value is kept, and reported while the reviewer is selected.
# Retired pending a follow-up (spec 25sxh): the reviewer never runs now.
CLAUDE_STOP_BLOCK_CAP_KEY = "CLAUDE_CODE_STOP_HOOK_BLOCK_CAP"
CLAUDE_STOP_BLOCK_CAP = "5"

CLAUDE_HOOKS: tuple[dict[str, object], ...] = (
    {
        "name": "wf-modernization-briefing",
        "event": "SubagentStart",
        "matcher": CLAUDE_MODERNIZATION_MATCHER,
        "status_message": "Briefing modernization agent on Wavefoundry...",
        "timeout": 5,
        "disable_bytecode": True,
    },
    {
        "name": "pre-edit",
        "event": "PreToolUse",
        "matcher": None,
        "status_message": "Checking framework edit gates...",
    },
    {
        "name": "post-edit",
        "event": "PostToolUse",
        "matcher": CLAUDE_EDIT_MATCHER,
        "status_message": "Running docs gates...",
    },
    # Wave 1p5ti — session-end capture (capture/nudge only; never blocks).
    # Stop only: SubagentStop would fire on every subagent completion (noise +
    # redundant captures); the meaningful capture point is the main session end.
    {
        "name": "session-capture",
        "event": "Stop",
        "matcher": None,
        "status_message": "Capturing session state...",
    },
    {
        "name": "context-efficiency-project",
        "event": "Stop",
        "matcher": None,
        "status_message": "Scheduling context-efficiency projection...",
    },
    # Spec 259kb — end-of-turn honest-account check; a thin shim that runs the
    # framework body (HONEST_ACCOUNT_BODY_REL) with the `claude stop` arguments.
    {
        "name": "honest-account",
        "event": "Stop",
        "matcher": None,
        "status_message": "Checking the turn's account...",
    },
    # Wave 1yzcz — report setup readiness into the session context (report and ask;
    # never runs setup). Startup, resume and clear; not compact, which would repeat
    # the report in a context that still holds it.
    # Spec 259kb: it also stores the honest-account baseline fingerprint, which a
    # session begun with /clear needs too (Requirement 6.1).
    {
        "name": "wf-session-start",
        "event": "SessionStart",
        "matcher": "startup|resume|clear",
        "status_message": "Checking Wavefoundry setup readiness...",
        "timeout": SESSION_START_TIMEOUT,
    },
)


def write_hook_bundle(base_path: Path, python_source: str, *, root: Path) -> None:
    """Render only the ``.py`` hook body — the host launches it via ``python3 <body>.py`` directly.

    Wave 1p7pm/1p88t: the ``.sh``/``.cmd`` trampolines are retired. ``launcher_command`` names
    ``python3`` on the project-relative ``.py`` path, and the body self-bootstraps into the tool
    venv (first-line ``venv_bootstrap`` import via ``compose_script``), so no shell wrapper is
    needed and the committed launcher is byte-identical across render hosts. Any stale trampolines
    left by an older render are removed here so a re-render cleans up the cutover."""
    write_text(base_path.with_suffix(".py"), python_source, executable=True, root=root)
    remove_files([base_path, base_path.with_suffix(".cmd"), base_path.with_suffix(".sh")], root=root)


def hook_helpers() -> str:
    return dedent(
        """
        from __future__ import annotations

        import json
        import os
        import subprocess
        import sys
        from pathlib import Path

        # Wave 1p8gu: shared subprocess isolation. HOOK_BOOTSTRAP (prepended by compose_script) already
        # put the framework scripts dir on sys.path, so this resolves at hook runtime; guarded so a hook
        # rendered against a transient/old tree still loads (falls back to bare-but-isolated spawns).
        try:
            import subprocess_util as _wf_subprocess_util
        except Exception:
            _wf_subprocess_util = None

        REPO_ROOT = Path(__file__).resolve().parents[2]
        GUARD_OVERRIDES = REPO_ROOT / ".wavefoundry" / "guard-overrides.json"


        def hook_python() -> str:
            # Wave 1p8pe: prefer the console-free tool-venv pythonw.exe on Windows so these rendered
            # hook spawns (all output redirected: DEVNULL / PIPE / capture) never flash a console
            # window. Falls back to sys.executable when subprocess_util is unavailable or on POSIX
            # (windowless_pythonw() returns None). Every spawned target self-activates the venv.
            if _wf_subprocess_util is not None:
                try:
                    pythonw = _wf_subprocess_util.windowless_pythonw()
                    if pythonw is not None:
                        return pythonw
                except Exception:
                    pass
            return sys.executable


        def read_payload_text() -> str:
            try:
                if sys.stdin.isatty():
                    return ""
            except Exception:
                return ""
            return sys.stdin.read()


        def load_payload(raw: str) -> dict[str, object]:
            if not raw.strip():
                return {}
            try:
                loaded = json.loads(raw)
            except json.JSONDecodeError:
                return {}
            return loaded if isinstance(loaded, dict) else {}


        def load_guard_overrides() -> dict[str, object]:
            if not GUARD_OVERRIDES.exists():
                return {}
            try:
                loaded = json.loads(GUARD_OVERRIDES.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                return {}
            return loaded if isinstance(loaded, dict) else {}


        def guard_enabled(flag_name: str) -> bool:
            loaded = load_guard_overrides()
            value = loaded.get(flag_name)
            if not isinstance(value, dict):
                return False
            enabled = value.get("enabled")
            return enabled if isinstance(enabled, bool) else False


        def get_nested(mapping: dict[str, object], *path: str) -> str:
            value: object = mapping
            for part in path:
                if not isinstance(value, dict):
                    return ""
                value = value.get(part)
            return value if isinstance(value, str) else ""


        # Wave 1z8ot (1z8op): `tool_input.notebook_path` is Claude Code's NotebookEdit path.
        FILE_PATH_KEYS = (
            ("tool_input", "file_path"),
            ("tool_input", "notebook_path"),
            ("tool_input", "path"),
            ("tool_info", "file_path"),
            ("file_path",),
            ("path",),
        )


        def detect_file_path(payload: dict[str, object]) -> str:
            for path in FILE_PATH_KEYS:
                candidate = get_nested(payload, *path)
                if candidate:
                    return candidate
            return ""


        def detect_command(payload: dict[str, object]) -> str:
            for path in (
                ("tool_input", "command"),
                ("command",),
                ("bash",),
            ):
                candidate = get_nested(payload, *path)
                if candidate:
                    return candidate
            return ""


        _CASE_INSENSITIVE: list[bool] = []


        def _case_insensitive_fs() -> bool:
            # Wave 1z822: macOS and Windows default to case-insensitive filesystems, where a
            # variant spelling names the same guarded file.
            if not _CASE_INSENSITIVE:
                # Probe a lettered child so a root path with no letters is still detected.
                probe = REPO_ROOT / ".wavefoundry"
                if not probe.exists():
                    probe = REPO_ROOT
                swapped = probe.parent / probe.name.swapcase()
                try:
                    result = swapped != probe and os.path.samefile(probe, swapped)
                except OSError:
                    result = False
                _CASE_INSENSITIVE.append(bool(result) or (swapped == probe and os.name == "nt"))
            return _CASE_INSENSITIVE[0]


        def _fold(text: str) -> str:
            return text.casefold() if _case_insensitive_fs() else text


        def repo_relative(path: str) -> str | None:
            # Wave 1z822: hosts send absolute paths (Claude Code always does), and `..`, `./`,
            # symlinks and case variants must not slip past the prefix gates. Returns the
            # repo-relative POSIX path, or None when the path is outside the repository.
            if not path:
                return None
            candidate = Path(os.path.expanduser(str(path)))
            if not candidate.is_absolute():
                candidate = REPO_ROOT / candidate
            try:
                resolved = candidate.resolve()
            except (OSError, RuntimeError):
                # A symlink loop or similar: lexical normalization still recognizes the location.
                resolved = Path(os.path.normpath(os.path.abspath(str(candidate))))
            text = resolved.as_posix()
            root = REPO_ROOT.as_posix().rstrip("/")
            if _fold(text) == _fold(root):
                return ""
            if not _fold(text).startswith(_fold(root + "/")):
                return None
            return text[len(root) + 1:]


        def _rel_matches(rel: str | None, *prefixes: str) -> bool:
            return rel is not None and any(_fold(rel).startswith(_fold(prefix)) for prefix in prefixes)


        def is_seed_prompt(path: str) -> bool:
            rel = repo_relative(path)
            return _rel_matches(rel, ".wavefoundry/framework/seeds/") and _fold(rel).endswith(".prompt.md")


        def is_framework_maintenance_surface(path: str) -> bool:
            rel = repo_relative(path)
            if rel is None:
                return False
            path = _fold(rel)
            if path == _fold("AGENTS.md"):
                return True
            prefixes = (
                ".wavefoundry/framework/",
                "docs/prompts/",
                ".claude/hooks/",
                ".cursor/hooks/",
                ".github/hooks/",
                ".windsurf/hooks/",
                # Wave 1p6lp: registry-rendered wf- skills are framework-owned
                # surfaces on every skill host; operator-authored skills
                # outside the wf- namespace stay unguarded.
                ".claude/skills/wf-",
                ".codex/skills/wf-",
                ".agents/skills/wf-",
            )
            if path.startswith(tuple(_fold(prefix) for prefix in prefixes)):
                return True
            exact = {
                ".claude/settings.json",
                ".cursor/hooks.json",
                ".github/hooks/hooks.json",
                ".windsurf/hooks.json",
            }
            return path in {_fold(name) for name in exact}


        def run_command(argv: list[str], timeout=None) -> subprocess.CompletedProcess[str]:
            # Wave 1p9bg: `timeout` (seconds) bounds the child; on expiry subprocess raises
            # TimeoutExpired, which the caller handles. None = unbounded (existing behavior for callers
            # that don't pass one).
            # Wave 1zime (1zimk): the child (docs_lint.py) resolves its root from
            # PROJECT_ROOT before the working directory; pin it to this hook's repo
            # so an inherited value naming another repository cannot redirect it.
            child_env = {**os.environ, "PROJECT_ROOT": str(REPO_ROOT)}
            if _wf_subprocess_util is not None:
                return _wf_subprocess_util.isolated_run(
                    argv,
                    cwd=REPO_ROOT,
                    env=child_env,
                    text=True,
                    capture_output=True,
                    check=False,
                    timeout=timeout,
                )
            return subprocess.run(
                argv,
                cwd=REPO_ROOT,
                env=child_env,
                text=True,
                capture_output=True,
                check=False,
                stdin=subprocess.DEVNULL,
                creationflags=(getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0),
                timeout=timeout,
            )


        def maybe_docs_lint(file_path: str) -> tuple[bool, str]:
            if not _rel_matches(repo_relative(file_path), "docs/"):
                return False, ""
            if _WF_VENV_UNAVAILABLE:
                # Change 1zrag: the docs_lint.py child self-activates and would exit 2, which reads
                # as a lint failure. Skip it; the bootstrap already told the operator to run setup.
                return False, ""
            # Wave 1p7tz/1p802: the `bin/docs-lint` wrapper was retired — invoke docs_lint.py directly
            # via sys.executable. After in-process activation sys.executable stays the SYSTEM
            # interpreter; the spawned docs_lint.py self-activates the venv first-line, so it reaches
            # the venv packages.
            docs_lint = REPO_ROOT / ".wavefoundry" / "framework" / "scripts" / "docs_lint.py"
            # Wave 1p9bg: bound the docs-lint subprocess so a slow whole-tree lint on a large repo can't
            # hang the post-edit hook. The timeout is generous (120s default) and tunable via
            # docs/workflow-config.json `docs_lint.hook_timeout_seconds`. A TIMEOUT is ADVISORY — it does
            # NOT block the edit (wf_validate_docs / wave-close remain the hard docs gate); a real lint
            # FAILURE still blocks below.
            try:
                timeout_s = _load_indexer_hook_helpers().docs_lint_hook_timeout_seconds(REPO_ROOT)
            except Exception:
                timeout_s = 120.0
            # Wave 1p9c1: run docs-lint INCREMENTALLY in the post-edit hook — `--changed` self-detects the
            # git working-tree changed set and lints only the per-file validators on changed docs (a
            # changed config file falls back to the full lint inside the cli). The authoritative full
            # corpus lint stays at wf_validate_docs / wf_close_wave / prepare / install / upgrade, which invoke
            # docs_lint.py WITHOUT `--changed`. Incremental makes a timeout far less likely, but the 1p9bg
            # bound stays as defense-in-depth.
            try:
                result = run_command([hook_python(), str(docs_lint), "--changed"], timeout=timeout_s)
            except subprocess.TimeoutExpired:
                print(
                    f"[wavefoundry] docs-lint exceeded {timeout_s:.0f}s and was skipped for this edit "
                    f"(advisory — the edit is not blocked). Run `wf docs-lint`, or raise "
                    f"docs_lint.hook_timeout_seconds in docs/workflow-config.json.",
                    file=sys.stderr,
                )
                return False, ""
            if result.returncode == 0:
                return False, ""
            message = (result.stdout + result.stderr).strip()
            return True, message or "docs-lint failed"


        def should_reindex(path: str) -> bool:
            rel = repo_relative(path)
            if not rel:
                return False
            if _rel_matches(rel, ".wavefoundry/index/", ".wavefoundry/framework/index/"):
                return False
            path = rel
            suffix = Path(path).suffix.lower()
            skip_suffixes = {".pyc", ".npy", ".png", ".jpg", ".jpeg", ".gif", ".svg",
                             ".ico", ".woff", ".woff2", ".ttf", ".eot", ".zip"}
            return suffix not in skip_suffixes


        def _load_indexer_hook_helpers():
            import importlib.util
            indexer = REPO_ROOT / ".wavefoundry" / "framework" / "scripts" / "indexer.py"
            spec = importlib.util.spec_from_file_location("wavefoundry_indexer_hook", indexer)
            if spec is None or spec.loader is None:
                raise RuntimeError("indexer hook helpers unavailable")
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return mod


        def _spawn_reindex() -> None:
            # Spawn ONE detached incremental reindex. No coalescing decision here — callers gate. Wave
            # 1p9am split this out of maybe_trigger_reindex so the mark/flush paths share it.
            indexer = REPO_ROOT / ".wavefoundry" / "framework" / "scripts" / "indexer.py"
            if not indexer.exists() or _WF_VENV_UNAVAILABLE:
                # Change 1zrag: a degraded hook never spawns the self-activating indexer child.
                return
            # sys.executable is the SYSTEM interpreter (after in-process activation, wave 1p802) — an
            # absolute path; the spawned indexer.py self-activates the venv first-line so the child
            # reaches the venv packages. Never re-resolve a python3/python token. Wave 1p8pe: prefer the
            # console-free pythonw.exe on Windows (this is a detached all-DEVNULL spawn — textbook
            # flasher); hook_python() falls back to sys.executable on POSIX / when unavailable.
            python_exec = hook_python()
            index_dir = REPO_ROOT / ".wavefoundry" / "index"
            try:
                hook_helpers = _load_indexer_hook_helpers()
                hook_helpers.record_hook_reindex_spawn(index_dir)
            except Exception:
                pass
            # indexer.py reads docs/workflow-config.json itself for project
            # include-prefixes — launchers run bare, no prefix forwarding.
            # 1p4ww: a single bare reindex — indexer folds the framework seeds/README
            # into the project docs index, so no separate framework-index spawn.
            # Wave 1p7pn (M-3): detach per-OS — on Windows start_new_session is a no-op, so without
            # creationflags the child stays in the host's process group and dies with the hook. Mirror
            # server_impl.py / dashboard_server._daemonize.
            _detach_kwargs = {}
            if os.name == "nt":
                _detach_kwargs["creationflags"] = (
                    subprocess.DETACHED_PROCESS
                    | subprocess.CREATE_NEW_PROCESS_GROUP
                    | getattr(subprocess, "CREATE_NO_WINDOW", 0)
                )
            else:
                _detach_kwargs["start_new_session"] = True
            # 1sek8: the automatic reindex covers ALL content — the bare spawn
            # defaulted to docs-only, which never embedded code edits (their
            # freshness now heals via per-layer state, but the automatic path
            # must keep BOTH semantic layers + dual-output files current).
            subprocess.Popen(
                [python_exec, str(indexer), "--root", str(REPO_ROOT), "--content", "all"],
                stdin=subprocess.DEVNULL,  # wave 1p8gu: detached child never inherits a blocking stdin
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                cwd=str(REPO_ROOT),
                close_fds=True,  # wave 2134v: never pass the parent's handles to the detached child on Windows
                **_detach_kwargs,
            )


        def mark_reindex_pending_for(file_path: str) -> None:
            # Wave 1p9am: on an index-worthy edit, MARK the reindex-pending sentinel and DO NOT spawn a
            # reindex. The turn-end Stop hook flushes it once per turn. Used by the Claude post-edit hook.
            if not should_reindex(file_path):
                return
            if _WF_VENV_UNAVAILABLE == "activation_failed":
                return  # Change 1zrag: loading indexer.py would re-run the activation that raised.
            try:
                hook_helpers = _load_indexer_hook_helpers()
                hook_helpers.mark_reindex_pending(REPO_ROOT / ".wavefoundry" / "index")
            except Exception:
                pass


        def maybe_trigger_reindex(file_path: str) -> None:
            # Wave 1p9am: the NON-Stop-host path (Cursor/Copilot/… have no turn-end hook). Mark pending,
            # then flush under the long leading-edge debounce (best coalescing without a turn-end signal).
            if not should_reindex(file_path):
                return
            index_dir = REPO_ROOT / ".wavefoundry" / "index"
            if _WF_VENV_UNAVAILABLE == "activation_failed":
                return  # Change 1zrag: loading indexer.py would re-run the activation that raised.
            try:
                hook_helpers = _load_indexer_hook_helpers()
                hook_helpers.mark_reindex_pending(index_dir)
                if _WF_VENV_UNAVAILABLE:
                    return  # Change 1zrag: leave it pending; the first hook run after setup flushes it.
                if hook_helpers.should_coalesce_hook_reindex(index_dir):
                    return  # within the debounce window or a live build — leave it pending
                if not hook_helpers.consume_reindex_pending(index_dir):
                    return  # another consumer already took it
            except Exception:
                return
            _spawn_reindex()
        """
    ).strip()


# Wave 1p7pm/1p802 + 1p88t: the host launches each hook body via `python3 <body>.py` directly (no
# `.sh`/`.cmd` trampoline). The first thing every rendered body does — after the mandatory
# `from __future__` directive, which must stay the genuine first statement — is ACTIVATE the shared
# tool venv IN-PROCESS via the single `venv_bootstrap` resolver: stdlib-only, no-op when already in
# the venv or when it does not exist yet, NO re-exec/child process. The hook lives at `.claude/hooks/`,
# `.cursor/hooks/`, … (so parents[2] == repo root); the framework scripts dir is added to sys.path so
# the import resolves.
_FUTURE_LINE = "from __future__ import annotations"
HOOK_BOOTSTRAP = dedent(
    """
    import sys as _wf_sys
    from pathlib import Path as _WfPath

    # Change 1zyv1: no bytecode beside the sources; the project cache (``bytecode_cache``)
    # turns writes back on under ``.wavefoundry/cache/pycache`` before the framework imports.
    _wf_sys.dont_write_bytecode = True
    _WF_SCRIPTS = _WfPath(__file__).resolve().parents[2] / ".wavefoundry" / "framework" / "scripts"
    if _WF_SCRIPTS.is_dir() and str(_WF_SCRIPTS) not in _wf_sys.path:
        _wf_sys.path.insert(0, str(_WF_SCRIPTS))
    try:
        import bytecode_cache as _wf_bytecode_cache

        _wf_bytecode_cache.configure()
    except Exception:
        pass
    # Change 1zrag: a tool venv this interpreter cannot use (built for another Python version, or an
    # activation that raised, including the guard's SystemExit) degrades the hook instead of exiting
    # it. Empty means usable or not built yet; otherwise the hook skips self-activating children.
    _WF_VENV_UNAVAILABLE = ""
    try:
        import venv_bootstrap as _wf_venv_bootstrap
    except Exception:
        _wf_venv_bootstrap = None
    if _wf_venv_bootstrap is not None:
        try:
            _wf_venv_bootstrap.activate_tool_venv(allow_version_mismatch=True)
            _wf_deferred = getattr(_wf_venv_bootstrap, "activation_deferred", None)
            if callable(_wf_deferred) and _wf_deferred() == "version_mismatch":
                _WF_VENV_UNAVAILABLE = "version_mismatch"
        except KeyboardInterrupt:
            raise
        except BaseException:
            _WF_VENV_UNAVAILABLE = "activation_failed"
    if _WF_VENV_UNAVAILABLE:
        try:
            import setup_commands as _wf_setup_readiness

            print(
                "wavefoundry: hook running without the tool venv ("
                + ("it was built for another Python version" if _WF_VENV_UNAVAILABLE == "version_mismatch"
                   else "its activation failed")
                + "); run " + _wf_setup_readiness.format_command(
                    _wf_setup_readiness.repository_launcher_argv(
                        _WfPath(__file__).resolve().parents[2], "setup")) + " to rebuild it.",
                file=_wf_sys.stderr,
            )
        except Exception:
            print("wavefoundry: hook running without the tool venv; select the repository and run its local Wavefoundry setup launcher to rebuild it.", file=_wf_sys.stderr)
    try:
        import cli_stdio as _wf_cli_stdio

        _wf_cli_stdio.configure_utf8_stdio()
    except Exception:
        pass
    """
).strip()


def _strip_leading_future(text: str) -> str:
    """Drop a leading ``from __future__ import annotations`` so ``compose_script`` can hoist it.

    The directive must be the genuine first statement of the file; ``compose_script`` emits exactly
    one copy at the top, ahead of the venv bootstrap, so any copy carried by a helper/body section is
    removed here to avoid a misplaced (illegal) second occurrence."""
    lines = text.split("\n")
    out = [ln for ln in lines if ln.strip() != _FUTURE_LINE]
    # Collapse a blank line left at the very top after stripping a leading future import.
    while out and out[0].strip() == "":
        out.pop(0)
    return "\n".join(out)


def compose_script(body: str, include_helpers: bool = True) -> str:
    # `from __future__` MUST be the first statement (compiler rule); the venv bootstrap follows as the
    # first *executable* statement, then the helpers/body (with any duplicate future import stripped).
    parts = ["#!/usr/bin/env python3\n", _FUTURE_LINE, "\n\n", HOOK_BOOTSTRAP, "\n\n"]
    if include_helpers:
        parts.append(_strip_leading_future(hook_helpers()))
        parts.append("\n\n")
    parts.append(_strip_leading_future(dedent(body).strip()))
    parts.append("\n")
    return "".join(parts)


def compose_gate_script(body: str) -> str:
    message = '''
def gate_message(gate: str) -> str:
    return (f"The {gate} gate is closed. Ask the operator before opening it. "
            f"With approval, use wf_open_gate(gate='{gate}') or wf gate open {gate}.")
'''
    return compose_script(message + "\n" + dedent(body))


def compose_preactivation_script(body: str) -> str:
    """Compose a hook body WITHOUT ``HOOK_BOOTSTRAP`` or the hook helpers (wave 1yzcz).

    For hooks that run the setup-readiness check: it must run before tool-environment
    activation, so no ``.pth`` file executes and ``activate_tool_venv`` (which can
    ``sys.exit``) is never reached. The body owns its own ``sys.path`` and bytecode setup."""
    return "".join(["#!/usr/bin/env python3\n", _FUTURE_LINE, "\n\n",
                    _strip_leading_future(dedent(body).strip()), "\n"])


def claude_modernization_briefing_source() -> str:
    """Read-only context with render-time display vocabulary; no hook bootstrap imports."""
    import vocabulary_profile

    # No future import: disable bytecode before importing even stdlib modules.
    body = r'''
        import sys

        sys.dont_write_bytecode = True

        import json
        import re

        MAX_INPUT_BYTES = 16384
        AGENT_PATTERN = __AGENT_PATTERN__
        BRIEFING = (
            "Wavefoundry modernization briefing: Read AGENTS.md and follow "
            ".wavefoundry/framework/seeds/180-implement-spec.prompt.md, "
            "especially Host-neutral orchestration and its canonical retrieval rules "
            "(docs/agents/guru.md for code/documentation investigation). "
            "Stay within the assigned __ITEM_NOUN__/ACs and owned paths; honor forbidden paths "
            "and read-only assignments. Investigation may precede readiness; implementation "
            "requires the repository stage gate. Verify your actual available tools; use "
            "Wavefoundry MCP first when available, and follow the documented fallback with "
            "a Gapfill: note naming unavailable access when it is not. Return scoped cited "
            "evidence, checks and limitations to the coordinator, who owns lifecycle tracking. "
            "This briefing grants no tools or permissions. Plugin plan approval or proof "
            "does not replace Wavefoundry readiness/review or operator authorization for "
            "closure, commits and releases."
        )

        def main():
            try:
                raw = sys.stdin.buffer.read(MAX_INPUT_BYTES + 1)
                if len(raw) > MAX_INPUT_BYTES:
                    return
                payload = json.loads(raw)
                if not isinstance(payload, dict) or payload.get("hook_event_name") != "SubagentStart":
                    return
                agent_type = payload.get("agent_type")
                if not isinstance(agent_type, str) or re.fullmatch(AGENT_PATTERN, agent_type) is None:
                    return
                print(json.dumps({"hookSpecificOutput": {
                    "hookEventName": "SubagentStart",
                    "additionalContext": BRIEFING,
                }}))
            except (ValueError, UnicodeError, RecursionError, OSError):
                return

        if __name__ == "__main__":
            main()
        '''
    return "#!/usr/bin/env python3\n" + dedent(body).strip().replace(
        "__AGENT_PATTERN__", repr(CLAUDE_MODERNIZATION_MATCHER)
    ).replace("__ITEM_NOUN__", vocabulary_profile.tier_noun("item")) + "\n"


def claude_session_start_source() -> str:
    """SessionStart hook: report non-ready setup into the session context (wave 1yzcz).

    Silent when ready. Never runs setup, activates the tool environment, or writes the
    stamp; always exits 0. Plain syntax so the guard can fire on an older ``python3``.
    """
    return compose_preactivation_script(
        """
        import sys

        sys.dont_write_bytecode = True

        import os
        import time
        from pathlib import Path

        _ROOT = Path(__file__).resolve().parents[2]
        _SCRIPTS = _ROOT / ".wavefoundry" / "framework" / "scripts"
        DEADLINE = time.monotonic() + __HOOK_TIMEOUT__
        MAX_REASONS = 8
        MAX_LINE = 240
        HEADER = "Wavefoundry setup readiness (tool output from the session-start hook):"
        ASK = "Report this to the operator and ask before running any command."


        def recovery_command(*arguments):
            if str(_SCRIPTS) not in sys.path:
                sys.path.insert(0, str(_SCRIPTS))
            import setup_readiness

            root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or _ROOT)
            return setup_readiness.format_command(setup_readiness.repository_launcher_argv(
                root, "setup", "--root", str(root), *arguments))


        def _clean(text):
            text = "".join(ch if ch.isprintable() else " " for ch in str(text))
            return text[:MAX_LINE]


        def render(result, format_command):
            status = result.get("status")
            if status == "ready":
                return []
            reasons = result.get("reasons") or []
            if status != "action_required":
                first = reasons[0] if reasons else {"code": "unknown", "message": "no reason reported"}
                command = recovery_command("--check", "--json")
                if len(command) > MAX_LINE or _clean(command) != command:
                    command = "Run the repository's setup --check --json to display the full assessment."
                lines = [_clean("Wavefoundry setup readiness could not be determined ("
                               + str(first.get("code")) + ": " + str(first.get("message")) + ").")]
                lines.extend(_clean("- " + str(item.get("code")) + ": " + str(item.get("message")))
                             for item in reasons[1:MAX_REASONS])
                return [*lines, _clean(command)]
            lines = [HEADER]
            for item in reasons[:MAX_REASONS]:
                lines.append(_clean("- " + str(item.get("code")) + ": " + str(item.get("message"))))
            if len(reasons) > MAX_REASONS:
                lines.append("- (" + str(len(reasons) - MAX_REASONS) + " more reasons omitted)")
            if any(item.get("code") == "dependencies_missing" for item in reasons):
                # Wave 1zfd9: MCP startup installs missing declared dependencies itself.
                command = recovery_command()
                prefix = "The MCP server attempts to install missing dependencies at startup; if it fails to start, run "
                if len(prefix + command + ".") > MAX_LINE or _clean(command) != command:
                    command = "the selected repository's local setup launcher (path cannot be displayed safely)"
                lines.append(_clean(prefix + command + "."))
            for action in result.get("actions") or []:
                kind = action.get("kind")
                if kind == "restart":
                    lines.append("Recommended: restart the agent host.")
                    continue
                command = "Recommended: " + format_command(action.get("argv") or [])
                if len(command) > MAX_LINE:
                    # Never show a cut-off command; point at the full one instead.
                    command = "Recommended: run the repository's setup --check to display the full command (too long to show here)."
                elif _clean(command) != command:
                    command = "Recommended: run the repository's setup --check to display the full command (path cannot be displayed safely here)."
                lines.append(_clean(command))
                if kind == "setup":
                    lines.append("Setup ends by asking for an agent-host restart.")
                elif kind == "resume":
                    lines.append("Stop the Wavefoundry hosts and run it from an external terminal.")
            lines.append(ASK)
            return lines


        def main():
            if sys.version_info < (3, 11):
                # The framework modules need 3.11 (tomllib); say so instead of failing on import.
                running = str(sys.version_info[0]) + "." + str(sys.version_info[1])
                return [HEADER, _clean("- python_too_old: python3 is " + running
                                       + "; Wavefoundry needs Python 3.11 or newer on PATH."), ASK]
            root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or _ROOT)
            if str(_SCRIPTS) not in sys.path:
                sys.path.insert(0, str(_SCRIPTS))
            try:
                import cli_stdio

                cli_stdio.configure_utf8_stdio()
            except Exception:
                pass
            import setup_readiness

            result = setup_readiness.assess_setup(root)
            remaining = DEADLINE - time.monotonic()
            if setup_readiness.is_transient(result) and remaining > 0:
                # Retry either transient assessment once within the host hook timeout.
                result = setup_readiness.assess_setup(root, timeout_seconds=min(2.0, remaining))
            return render(result, setup_readiness.format_command)


        def store_honest_account_baseline():
            # Spec 259kb: the framework honest-account body stores this session's baseline
            # fingerprint. It reads the host payload from the inherited stdin; this hook never
            # reads stdin itself. Bounded by the remaining hook time; any failure is ignored.
            body = _SCRIPTS / "__HONEST_ACCOUNT_BODY__"
            remaining = DEADLINE - time.monotonic()
            if remaining <= 0 or not body.is_file():
                return
            import subprocess

            child = subprocess.Popen(
                [sys.executable, str(body), "claude", "baseline"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd=str(_ROOT),
                creationflags=(getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0),
            )
            try:
                child.wait(timeout=min(__BASELINE_TIMEOUT__, remaining))
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()


        if __name__ == "__main__":
            try:
                for _line in main():
                    print(_line)
            except BaseException as exc:
                try:
                    print(_clean("Wavefoundry setup readiness check failed (" + type(exc).__name__ + ": "
                                 + str(exc) + "); restore the framework scripts and retry this check."))
                except BaseException:
                    pass
            try:
                sys.stdout.flush()
                store_honest_account_baseline()
            except BaseException:
                pass
            raise SystemExit(0)
        """.replace("__HOOK_TIMEOUT__", str(SESSION_START_TIMEOUT))
        .replace("__HONEST_ACCOUNT_BODY__", HONEST_ACCOUNT_BODY_NAME)
        .replace("__BASELINE_TIMEOUT__", str(HONEST_ACCOUNT_BASELINE_TIMEOUT))
    )


# Wave 1z8ot (1z8op): a strict parser for the blocking pre-edit hooks only. The shared
# ``load_payload`` stays lenient because post-edit and warn hooks use it too. Composed into a
# hook body (column 0 after compose_script's dedent), never into ``hook_helpers``.
_STRICT_PAYLOAD_SOURCE = '''
def load_payload_strict(raw: str) -> tuple[object, str]:
    # Returns (payload, "") or (None, reason) when the payload cannot be inspected.
    if not raw.strip():
        return None, "stdin was empty"
    try:
        loaded = json.loads(raw)
    except (ValueError, RecursionError):
        return None, "stdin was not valid JSON"
    if not isinstance(loaded, dict):
        return None, "the payload was not a JSON object"
    return loaded, ""


def block_uninspectable(reason: str, keys: str) -> int:
    print(
        f"BLOCKED: the edit gate could not inspect this tool call ({reason}); "
        f"it looked for a path under: {keys}.",
        file=sys.stderr,
    )
    return 2
'''


# Unknown names are diagnostic labels, never arguments or an inferred write schema.
_TOOL_COMPATIBILITY_SOURCE = r'''
def report_unknown_tool(name: str, has_paths: bool = False) -> None:
    label = json.dumps(name[:80], ensure_ascii=True)
    if len(name) > 80:
        label += "..."
    coverage = ("Supported explicit paths were inspected; edit coverage is uncertain."
                if has_paths else
                "No supported explicit path was found; edit coverage could not be established.")
    print(
        f"COMPATIBILITY: unfamiliar tool {label}. {coverage} "
        "After a successful edit, run the existing integrity-boundary validation and refresh.",
        file=sys.stderr,
    )
'''

# Exact Claude identities documented at https://code.claude.com/docs/en/hooks (Read/Bash/Grep/Glob).
# Read, Grep and Glob are read-only tools, so a path they name (a scoped search included) is
# never an edit. Shell exemption means no shell interception by this file-path hook, not a
# read-only shell.
CLAUDE_NON_EDIT_TOOL_NAMES = ("Read", "Bash", "Grep", "Glob")


def _claude_core_read_contract() -> tuple[tuple[str, ...], dict[str, str]]:
    """Derive the read-tier names the pre-edit hook exempts, with their source contract.

    Change 20wqb: every name whose effective tier is read, including a
    distribution's declared aliases, overrides, replacements and extension
    tools, bound to the digests of the roster and the extensions declaration.
    """
    import hashlib
    try:
        import mcp_tool_roster as roster
        import mcp_tool_extensions as extensions
        tiers = roster.all_tool_tiers()  # Validate declarations before any exemption.
        names = tuple(sorted(roster.MCP_RULE_PREFIX + name for name, tier in tiers.items()
                             if tier == roster.TIER_READ))
        contracts = {}
        for module in (roster, extensions):
            source = Path(module.__file__)
            data = contained_files.read_contained_bytes(Path(__file__).resolve().parent, source,
                                                        max_bytes=262144, follow_links=False)
            digest = hashlib.sha256(data).hexdigest()
            if digest != getattr(module, "PERMISSION_SOURCE_DIGEST", None):
                return (), {}  # Cached permission modules changed since loading.
            contracts[source.name] = digest
        return names, contracts
    except Exception:
        return (), {}  # Missing or malformed declarations grant no exemption.


def claude_pre_edit_source() -> str:
    core_reads, read_contract = _claude_core_read_contract()
    body = _STRICT_PAYLOAD_SOURCE + _TOOL_COMPATIBILITY_SOURCE + '''

EDIT_TOOL_NAMES = {edit_tools!r}
NON_EDIT_TOOL_NAMES = {non_edit_tools!r}
CORE_READ_TOOLS = {core_read_tools!r}
CORE_READ_CONTRACT = {core_read_contract!r}


def current_core_read(tool_name: str) -> bool:
    if tool_name not in CORE_READ_TOOLS or len(CORE_READ_CONTRACT) != 2:
        return False
    import hashlib
    import stat
    scripts = REPO_ROOT / ".wavefoundry" / "framework" / "scripts"
    try:
        for name, expected in CORE_READ_CONTRACT.items():
            # Read bounded ordinary source only. A FIFO/link or stale generated
            # contract grants no exemption; no server or model import occurs.
            fd = os.open(scripts / name, os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_NOFOLLOW", 0))
            with os.fdopen(fd, "rb") as source:
                entry = os.fstat(source.fileno())
                if not stat.S_ISREG(entry.st_mode) or entry.st_size > 262144:
                    return False
                data = source.read(262145)
            if len(data) > 262144 or hashlib.sha256(data).hexdigest() != expected:
                return False
    except (OSError, ValueError):
        return False
    return True


def main() -> int:
    keys = ", ".join(".".join(key) for key in FILE_PATH_KEYS)
    payload, problem = load_payload_strict(read_payload_text())
    if payload is None:
        return block_uninspectable(problem, keys)
    tool_name = payload.get("tool_name")
    if isinstance(tool_name, str) and (tool_name in NON_EDIT_TOOL_NAMES or current_core_read(tool_name)):
        return 0
    if isinstance(tool_name, str) and tool_name and tool_name not in EDIT_TOOL_NAMES:
        # Only supported explicit fields; do not guess patch, shell or arbitrary MCP schemas.
        paths = [get_nested(payload, *key) for key in FILE_PATH_KEYS]
        paths = list(dict.fromkeys(path for path in paths if path))
        report_unknown_tool(tool_name, bool(paths))
        for path in paths:
            verdict = gate_file_path(path)
            if verdict:
                return verdict
        return 0
    # An edit tool, or a payload that does not say which tool, is gated and must name its path.
    file_path = detect_file_path(payload)
    if not file_path:
        return block_uninspectable("no file path was found", keys)
    return gate_file_path(file_path)
'''.replace("{edit_tools!r}", repr(CLAUDE_EDIT_TOOL_NAMES)).replace(
    "{non_edit_tools!r}", repr(CLAUDE_NON_EDIT_TOOL_NAMES)).replace(
    "{core_read_tools!r}", repr(core_reads)).replace("{core_read_contract!r}", repr(read_contract))
    return compose_gate_script(body + _GATE_FILE_PATH_SOURCE)


# The seed and framework gate verdict shared by the Claude and Copilot pre-edit hooks.
_GATE_FILE_PATH_SOURCE = '''

def gate_file_path(file_path: str) -> int:
    if is_seed_prompt(file_path) and not guard_enabled("seed_edit_allowed"):
        print(
            "BLOCKED: " + gate_message("seed_edit_allowed"),
            file=sys.stderr,
        )
        return 2
    if is_framework_maintenance_surface(file_path) and not guard_enabled("framework_edit_allowed"):
        print(
            "BLOCKED: " + gate_message("framework_edit_allowed"),
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
'''


def claude_post_edit_source() -> str:
    return compose_script(
        """
        def main() -> int:
            payload = load_payload(read_payload_text())
            file_path = detect_file_path(payload)
            if not file_path:
                return 0
            blocked, message = maybe_docs_lint(file_path)
            # Wave 1p9am: Claude has a turn-end Stop hook — mark the edit pending (no per-edit spawn);
            # the Stop hook flushes one coalesced reindex per turn. Wave 1z822: mark it before a lint
            # failure returns, since the edit already happened.
            mark_reindex_pending_for(file_path)
            if blocked:
                print(message, file=sys.stderr)
                return 1
            return 0


        if __name__ == "__main__":
            raise SystemExit(main())
        """
    )


def claude_simulate_hooks_source() -> str:
    # Derive the simulate HOOKS map from the shared CLAUDE_HOOKS registry so a hook
    # rendered into .claude/settings.json is always dry-runnable (no drift).
    # 4-space indent: matches the final (post-dedent) body indentation level.
    hook_lines = "\n".join(
        '    "{name}": REPO_ROOT / ".claude" / "hooks" / "{name}.py",'.format(name=hook["name"])
        for hook in CLAUDE_HOOKS
    )
    source = """
        from __future__ import annotations

        import os
        import subprocess
        import sys
        from pathlib import Path

        REPO_ROOT = Path(__file__).resolve().parents[2]
        HOOKS = {
            __HOOK_LINES__
        }


        def main(argv: list[str]) -> int:
            if len(argv) != 2:
                print("usage: simulate-hooks.py <entrypoint> <json-payload>", file=sys.stderr)
                return 2
            hook_name, payload = argv
            target = HOOKS.get(hook_name)
            if target is None:
                print(f"unknown hook entrypoint: {hook_name}", file=sys.stderr)
                return 2
            # sys.executable is the SYSTEM interpreter (after in-process activation, wave 1p802); the
            # spawned hook target self-activates the venv first-line, so it reaches the venv packages.
            # An absolute path; never re-resolve a token. Wave 1p8pe: prefer the console-free pythonw.exe
            # on Windows (this dry-run spawn is input=/redirected) so it never flashes a window; this body
            # defines no hook helpers, so resolve windowless inline with a sys.executable fallback.
            python_exec = sys.executable
            try:
                import subprocess_util as _wf_subprocess_util
                _wf_pythonw = _wf_subprocess_util.windowless_pythonw()
                if _wf_pythonw is not None:
                    python_exec = _wf_pythonw
            except Exception:
                pass
            result = subprocess.run(  # wave 1p8gu: inline no-window flag so the isolation guard sees it
                [python_exec, str(target)],
                cwd=REPO_ROOT,
                input=payload,
                text=True,
                encoding="utf-8",  # wave 1p9iv: pin UTF-8 so input=payload never encodes with a cp1252 locale codepage
                errors="replace",
                check=False,
                creationflags=(getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0),
            )
            return result.returncode


        if __name__ == "__main__":
            raise SystemExit(main(sys.argv[1:]))
        """
    # Replace after compose_script so the placeholder line is dedented to its final
    # 4-space indent; hook_lines are emitted at that same level.
    composed = compose_script(source, include_helpers=False)
    return composed.replace("    __HOOK_LINES__", hook_lines)


def cursor_seed_warn_source() -> str:
    return compose_gate_script(
        """
        def main() -> int:
            payload = load_payload(read_payload_text())
            file_path = detect_file_path(payload)
            if is_seed_prompt(file_path) and not guard_enabled("seed_edit_allowed"):
                print(gate_message("seed_edit_allowed"))
                return 10
            return 0


        if __name__ == "__main__":
            raise SystemExit(main())
        """
    )


def cursor_framework_warn_source() -> str:
    return compose_gate_script(
        """
        def main() -> int:
            payload = load_payload(read_payload_text())
            file_path = detect_file_path(payload)
            if is_framework_maintenance_surface(file_path) and not guard_enabled("framework_edit_allowed"):
                print(
                    gate_message("framework_edit_allowed")
                )
                return 10
            return 0


        if __name__ == "__main__":
            raise SystemExit(main())
        """
    )


def cursor_docs_lint_source() -> str:
    return compose_script(
        """
        def main() -> int:
            payload = load_payload(read_payload_text())
            file_path = detect_file_path(payload)
            blocked, message = maybe_docs_lint(file_path)
            if blocked:
                print(message)
                return 10
            return 0


        if __name__ == "__main__":
            raise SystemExit(main())
        """
    )


def cursor_after_file_edit_source() -> str:
    return compose_script(
        """
        GATES = (
            REPO_ROOT / ".cursor" / "hooks" / "seed-warn.py",
            REPO_ROOT / ".cursor" / "hooks" / "framework-plan-warn.py",
            REPO_ROOT / ".cursor" / "hooks" / "docs-lint.py",
        )


        def main() -> int:
            raw = read_payload_text()
            payload = load_payload(raw)
            # sys.executable is the SYSTEM interpreter (after in-process activation, wave 1p802); each
            # spawned gate script self-activates the venv first-line, so it reaches the venv packages.
            # An absolute path; never re-resolve a token. Wave 1p8pe: prefer the console-free pythonw.exe
            # on Windows (these gate spawns are input=/capture-redirected); hook_python() falls back to
            # sys.executable on POSIX / when unavailable.
            python_exec = hook_python()
            verdict = None
            for gate in GATES:
                if _wf_subprocess_util is not None:
                    result = _wf_subprocess_util.isolated_run(
                        [python_exec, str(gate)],
                        cwd=REPO_ROOT,
                        input=raw,
                        text=True,
                        capture_output=True,
                        check=False,
                    )
                else:
                    result = subprocess.run(
                        [python_exec, str(gate)],
                        cwd=REPO_ROOT,
                        input=raw,
                        text=True,
                        capture_output=True,
                        check=False,
                        creationflags=(getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0),
                    )
                output = (result.stdout + result.stderr).strip()
                if result.returncode == 10:
                    verdict = {"continue": False, "message": output or "Cursor hook blocked the edit."}
                    break
                if result.returncode != 0:
                    verdict = {"continue": False, "message": output or "Cursor hook failed."}
                    break
            # Wave 1z822: afterFileEdit runs once the edit exists, so index it whatever a gate said.
            maybe_trigger_reindex(detect_file_path(payload))
            if verdict is not None:
                print(json.dumps(verdict))
            return 0


        if __name__ == "__main__":
            raise SystemExit(main())
        """
    )


# Wave 1z8ot (1z8op): Copilot's own payload shapes. The gate read only Claude-style keys, so it
# never saw a Copilot path. Sources:
# - Copilot CLI and cloud agent send camelCase `toolName` and `toolArgs`, where `toolArgs` is a
#   JSON-encoded string; the VS Code-compatible form sends snake_case `tool_name` and `tool_input`
#   (https://docs.github.com/en/copilot/reference/hooks-reference;
#   https://github.com/github/copilot-cli/issues/3349).
# - CLI file-write tools are `create` and `edit` (https://pkg.go.dev/github.com/Checkmarx/ast-cx-hooks/copilotcli),
#   with the path in `toolArgs.path`
#   (https://htek.dev/articles/github-copilot-cli-extensions-complete-guide); the hooks reference
#   maps `edit`, `str_replace_editor` and `apply_patch` to Claude's `Edit` and `create` to `Write`.
# - VS Code tools use camelCase `tool_input.filePath`
#   (https://github.com/good-enough-productions/vscode-copilot-expert/blob/main/docs/05-hooks.md).
#   The model-facing names and input schemas are in the Copilot Chat extension source
#   (https://github.com/microsoft/vscode-copilot-chat, src/extension/tools/common/toolNames.ts and
#   package.json `languageModelTools`): `insert_edit_into_file`, `create_file`,
#   `replace_string_in_file` and `edit_notebook_file` take `filePath`;
#   `multi_replace_string_in_file` takes `replacements[].filePath`.
# - `editFiles` sends `tool_input.files`, a list of paths, and the file-writing names `createFile`,
#   `write` and `str_replace_based_edit_tool` are listed alongside it
#   (https://humanwhocodes.com/blog/2026/05/vscode-agent-hooks/); `writeFile` is listed at
#   https://aridanemartin.dev/blog/vscode-copilot-hooks/. Neither page shows an input
#   shape for `write`, `createFile` or `writeFile`, so the hook reads every known path key and
#   fails closed when none is present. `str_replace_based_edit_tool` is Anthropic's text editor
#   tool, which takes `path`
#   (https://platform.claude.com/docs/en/agents-and-tools/tool-use/text-editor-tool).
# Wave 1zyb3 (1zxny): `apply_patch` carries its paths inside the patch text, on header lines
# (`*** Add File: `, `*** Update File: `, `*** Delete File: `, `*** Move to: `). The hook reads the
# text from the arguments' `input`, then `patch`, or from a raw string arguments field, gates
# every header path (both sides of a move), and blocks as uninspectable when no header path is
# found. No Copilot reference documents the argument key, hence the candidates and the fail-closed
# rule. Codex receives workflow patch instructions, but Wavefoundry renders no native Codex hook.
COPILOT_EDIT_TOOL_NAMES: tuple[str, ...] = (
    "create", "edit", "write", "str_replace_editor", "str_replace_based_edit_tool",
    "create_file", "createFile", "writeFile", "insert_edit_into_file",
    "replace_string_in_file", "multi_replace_string_in_file", "editFiles",
    "edit_notebook_file", "apply_patch",
)
# Exact read/shell identities: https://docs.github.com/en/copilot/reference/hooks-reference
# (`view`, `bash`, `powershell`); VS Code model-facing source:
# https://github.com/microsoft/vscode-copilot-chat/blob/main/src/extension/tools/common/toolNames.ts
# (`read_file`, `run_in_terminal`). No guessed aliases or namespace exemptions.
COPILOT_NON_EDIT_TOOL_NAMES: tuple[str, ...] = ("view", "bash", "powershell", "read_file", "run_in_terminal")
COPILOT_PATCH_TOOL_NAMES: tuple[str, ...] = ("apply_patch",)
COPILOT_PATCH_HEADERS: tuple[str, ...] = (
    "*** Add File: ", "*** Update File: ", "*** Delete File: ", "*** Move to: ",
)
# The text-editor tools take a `command`. Anthropic's text editor tool documents `view` as its
# only read; `str_replace`, `create`, `insert` and (in text_editor_20241022/20250124) `undo_edit`
# modify files (https://platform.claude.com/docs/en/agents-and-tools/tool-use/text-editor-tool).
# Only a known read is exempt; a missing, non-string or unknown command stays an edit.
COPILOT_TEXT_EDITOR_TOOL_NAMES: tuple[str, ...] = ("str_replace_editor", "str_replace_based_edit_tool")
COPILOT_TEXT_EDITOR_READ_COMMANDS: tuple[str, ...] = ("view",)

_COPILOT_PAYLOAD_SOURCE = """

COPILOT_EDIT_TOOL_NAMES = __EDIT_TOOLS__
COPILOT_NON_EDIT_TOOL_NAMES = __NON_EDIT_TOOLS__
COPILOT_TEXT_EDITOR_TOOL_NAMES = __TEXT_EDITOR_TOOLS__
COPILOT_TEXT_EDITOR_READ_COMMANDS = __TEXT_EDITOR_READS__
COPILOT_PATCH_TOOL_NAMES = __PATCH_TOOLS__
COPILOT_PATCH_HEADERS = __PATCH_HEADERS__
COPILOT_PATH_KEYS = (
    "toolArgs or tool_input: path, file_path, filePath, notebook_path, files[], "
    "replacements[].filePath; then " + ", ".join(".".join(key) for key in FILE_PATH_KEYS)
    + "; for apply_patch only, the patch headers ("
    + ", ".join(header.strip() for header in COPILOT_PATCH_HEADERS)
    + ") in toolArgs or tool_input: input, patch, or the raw arguments string"
)


def copilot_tool_name(payload: dict[str, object]) -> str:
    for key in ("toolName", "tool_name"):
        value = payload.get(key)
        if isinstance(value, str) and value:
            return value
    return ""


def copilot_tool_args(payload: dict[str, object]) -> dict[str, object]:
    for key in ("toolArgs", "tool_input"):
        value = payload.get(key)
        if isinstance(value, str):
            try:
                value = json.loads(value)
            except (ValueError, RecursionError):
                value = None
        if isinstance(value, dict):
            return value
    return {}


def copilot_patch_text(payload: dict[str, object]) -> str:
    # The arguments' `input`, then `patch`; an arguments string that is not a JSON object is the patch.
    for key in ("toolArgs", "tool_input"):
        value = payload.get(key)
        if isinstance(value, str):
            try:
                parsed = json.loads(value)
            except (ValueError, RecursionError):
                parsed = None
            if not isinstance(parsed, dict):
                return value
            value = parsed
        if isinstance(value, dict):
            for name in ("input", "patch"):
                text = value.get(name)
                if isinstance(text, str) and text:
                    return text
            return ""
    return ""


def copilot_patch_paths(text: str) -> list[str]:
    # Header lines only: an added or removed hunk line starts with `+` or `-`, so it never counts.
    paths: list[str] = []
    for line in text.split("\\n"):
        if line.endswith("\\r"):
            line = line[:-1]
        line = line.lstrip()
        for header in COPILOT_PATCH_HEADERS:
            if line.startswith(header):
                path = line[len(header):].strip()
                if path and path not in paths:
                    paths.append(path)
                break
    return paths


def copilot_edit_paths(payload: dict[str, object]) -> list[str]:
    if copilot_tool_name(payload) in COPILOT_PATCH_TOOL_NAMES:
        # The header paths alone: no generic fallback stands in for the patch's real targets.
        return copilot_patch_paths(copilot_patch_text(payload))
    args = copilot_tool_args(payload)
    paths: list[str] = []
    for key in ("path", "file_path", "filePath", "notebook_path"):
        value = args.get(key)
        if isinstance(value, str) and value:
            paths.append(value)
    files = args.get("files")
    if isinstance(files, list):
        paths.extend(item for item in files if isinstance(item, str) and item)
    replacements = args.get("replacements")
    if isinstance(replacements, list):
        for item in replacements:
            value = item.get("filePath") if isinstance(item, dict) else None
            if isinstance(value, str) and value:
                paths.append(value)
    for key in FILE_PATH_KEYS:
        fallback = get_nested(payload, *key)
        if fallback and fallback not in paths:
            paths.append(fallback)
    return paths


def copilot_tool_classification(payload: dict[str, object]) -> str:
    name = copilot_tool_name(payload)
    if not name:
        return "edit"  # Absent/malformed identity retains strict path requirements.
    if name in COPILOT_NON_EDIT_TOOL_NAMES:
        return "non_edit"
    if name not in COPILOT_EDIT_TOOL_NAMES:
        return "unknown"
    if name in COPILOT_TEXT_EDITOR_TOOL_NAMES:
        command = copilot_tool_args(payload).get("command")
        if isinstance(command, str) and command in COPILOT_TEXT_EDITOR_READ_COMMANDS:
            return "non_edit"
    return "edit"  # Missing or unfamiliar text-editor commands remain edits.
""".replace("__EDIT_TOOLS__", repr(COPILOT_EDIT_TOOL_NAMES)).replace(
    "__NON_EDIT_TOOLS__", repr(COPILOT_NON_EDIT_TOOL_NAMES)).replace(
    "__TEXT_EDITOR_TOOLS__", repr(COPILOT_TEXT_EDITOR_TOOL_NAMES)).replace(
    "__TEXT_EDITOR_READS__", repr(COPILOT_TEXT_EDITOR_READ_COMMANDS)).replace(
    "__PATCH_TOOLS__", repr(COPILOT_PATCH_TOOL_NAMES)).replace(
    "__PATCH_HEADERS__", repr(COPILOT_PATCH_HEADERS))


def copilot_pre_tool_use_source() -> str:
    body = _STRICT_PAYLOAD_SOURCE + _TOOL_COMPATIBILITY_SOURCE + _COPILOT_PAYLOAD_SOURCE + """

def main() -> int:
    payload, problem = load_payload_strict(read_payload_text())
    if payload is None:
        return block_uninspectable(problem, COPILOT_PATH_KEYS)
    classification = copilot_tool_classification(payload)
    if classification == "non_edit":
        return 0
    paths = copilot_edit_paths(payload)
    if classification == "unknown":
        report_unknown_tool(copilot_tool_name(payload), bool(paths))
        if not paths:
            return 0
    if not paths:
        if copilot_tool_name(payload) in COPILOT_PATCH_TOOL_NAMES:
            return block_uninspectable("no patch file header was found", COPILOT_PATH_KEYS)
        return block_uninspectable("no file path was found", COPILOT_PATH_KEYS)
    for file_path in paths:
        verdict = gate_file_path(file_path)
        if verdict:
            return verdict
    return 0
"""
    return compose_gate_script(body + _GATE_FILE_PATH_SOURCE)


def copilot_post_tool_use_source() -> str:
    body = _TOOL_COMPATIBILITY_SOURCE + _COPILOT_PAYLOAD_SOURCE + """

def main() -> int:
    payload = load_payload(read_payload_text())
    classification = copilot_tool_classification(payload)
    if classification == "unknown":
        report_unknown_tool(copilot_tool_name(payload), bool(copilot_edit_paths(payload)))
        return 0
    if classification == "non_edit":
        return 0
    failures = []
    for file_path in copilot_edit_paths(payload):
        blocked, message = maybe_docs_lint(file_path)
        # Wave 1z822: the edit already happened, so trigger the reindex before a lint failure returns.
        maybe_trigger_reindex(file_path)
        if blocked:
            failures.append(message)
    if failures:
        print("\\n".join(failures), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
"""
    return compose_script(body)


def windsurf_seed_protect_source() -> str:
    return compose_gate_script(
        """
        def main() -> int:
            payload = load_payload(read_payload_text())
            file_path = detect_file_path(payload)
            if is_seed_prompt(file_path) and not guard_enabled("seed_edit_allowed"):
                print(
                    gate_message("seed_edit_allowed"),
                    file=sys.stderr,
                )
                return 2
            return 0


        if __name__ == "__main__":
            raise SystemExit(main())
        """
    )


def windsurf_docs_lint_source() -> str:
    return compose_script(
        """
        def main() -> int:
            payload = load_payload(read_payload_text())
            file_path = detect_file_path(payload)
            blocked, message = maybe_docs_lint(file_path)
            # Wave 1z8ot (1z8op): Windsurf has no Stop hook to flush a pending marker, so trigger
            # the debounced reindex directly, and before a lint failure returns.
            maybe_trigger_reindex(file_path)
            if blocked:
                print(message, file=sys.stderr)
                return 1
            return 0


        if __name__ == "__main__":
            raise SystemExit(main())
        """
    )


def claude_context_efficiency_source() -> str:
    """Dedicated, detached Claude Stop adapter for CE projection."""

    return compose_script(
        '''
        import os
        import subprocess
        import sys
        from pathlib import Path


        def main() -> int:
            try:
                try:
                    sys.stdin.read()
                except Exception:
                    pass
                # The owner-bound Claude launcher resolves this committed hook
                # through CLAUDE_PROJECT_DIR.  Derive the same owner from the
                # hook file itself so a host cwd outside the repository cannot
                # turn a successfully launched Stop hook into a silent no-op.
                root = Path(__file__).resolve().parents[2]
                if not (root / ".wavefoundry").is_dir():
                    return 0
                script = (
                    root / ".wavefoundry" / "framework" / "scripts"
                    / "project_context_efficiency.py"
                )
                if not script.is_file():
                    return 0
                python = sys.executable
                detached = {}
                if os.name == "nt":
                    candidate = Path(sys.executable).with_name("pythonw.exe")
                    if candidate.exists():
                        python = str(candidate)
                    detached["creationflags"] = (
                        subprocess.DETACHED_PROCESS
                        | subprocess.CREATE_NEW_PROCESS_GROUP
                        | getattr(subprocess, "CREATE_NO_WINDOW", 0)
                    )
                else:
                    detached["start_new_session"] = True
                subprocess.Popen(
                    [python, str(script), "--root", str(root)],
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    cwd=str(root),
                    close_fds=True,  # wave 2134v: never pass the parent's handles to the detached child on Windows
                    **detached,
                )
            except Exception:
                pass
            return 0


        if __name__ == "__main__":
            raise SystemExit(main())
        ''',
        include_helpers=False,
    )


def claude_honest_account_source() -> str:
    """Thin Claude Stop shim for the framework honest-account body (spec 259kb).

    The body owns all logic and its own bootstrap; this shim only locates it in the
    installation that holds the shim, passes ``claude stop`` and exits 0 when the body
    is absent or fails. The host payload reaches the body on the inherited stdin."""
    return compose_preactivation_script(
        """
        import sys

        sys.dont_write_bytecode = True

        import runpy
        from pathlib import Path

        BODY = Path(__file__).resolve().parents[2] / ".wavefoundry" / "framework" / "scripts" / "__BODY__"


        if __name__ == "__main__":
            try:
                if BODY.is_file():
                    sys.argv = [str(BODY), "claude", "stop"]
                    runpy.run_path(str(BODY), run_name="__main__")
            except BaseException:
                pass
            raise SystemExit(0)
        """.replace("__BODY__", HONEST_ACCOUNT_BODY_NAME)
    )


def codex_honest_account_command(event: str) -> str:
    """Codex launcher for the honest-account body (spec 259kb Requirement 6.3).

    Root-only, like ``launcher_command``: it resolves the body under the session
    working directory (Codex runs hook commands with the session ``cwd``) and never
    searches upward. A missing body exits 0 silently; stdin passes through because
    the body runs in this process. It fails open like the Claude shim: ``-I`` keeps
    the session directory (and ``PYTHON*`` variables) off ``sys.path``, so a
    project-root module cannot shadow a standard-library module, and any exception
    while resolving the working directory (which may have been deleted), importing
    ``os`` or ``runpy``, or loading or running the body, ``SystemExit`` included, is
    swallowed so the process exits 0 with no output. Outside the guard there are
    only literal assignments. ``try`` cannot follow ``;`` in a one-line ``-c``, so
    the guarded part runs through ``exec`` with ``\\n`` escapes inside a Python
    string literal. The text avoids ``$``, ``%`` and inner double quotes so POSIX
    shells, PowerShell and ``cmd`` pass it through unchanged; ``commandWindows`` is
    the same text."""
    parts = ", ".join(repr(part) for part in HONEST_ACCOUNT_BODY_REL.split("/"))
    return (
        'python3 -I -c "import sys; '
        f"t=({parts}); e=('codex', {event!r}); n='__main__'; "
        "exec('try:\\n import os,runpy\\n p=os.path.join(os.getcwd(), *t)\\n"
        " if os.path.isfile(p):\\n  sys.argv=[p, *e]\\n  runpy.run_path(p, run_name=n)\\n"
        "except BaseException:\\n pass')\""
    )


CODEX_HONEST_ACCOUNT_STOP_STATUS = "Wavefoundry honest-account check"
CODEX_HONEST_ACCOUNT_BASELINE_STATUS = "Wavefoundry honest-account baseline"


def _codex_owned_command(command: object) -> bool:
    return isinstance(command, dict) and any(
        HONEST_ACCOUNT_BODY_NAME in str(command.get(key, ""))
        for key in ("command", "commandWindows")
    )


def merge_codex_hooks(existing: object) -> dict:
    """Return ``existing`` (parsed ``.codex/hooks.json``) with only the owned entries replaced.

    Owned commands are those naming ``HONEST_ACCOUNT_BODY_NAME``; every other entry,
    event and top-level key is preserved as parsed. The owned Stop and SessionStart
    entries are appended after the preserved ones."""
    merged = copy.deepcopy(existing) if isinstance(existing, dict) else {}
    prior = merged.get("hooks")
    hooks: dict[str, object] = {}
    if isinstance(prior, dict):
        for event, entries in prior.items():
            if not isinstance(entries, list):
                hooks[event] = entries
                continue
            kept_entries: list[object] = []
            for entry in entries:
                commands = entry.get("hooks") if isinstance(entry, dict) else None
                if not isinstance(commands, list) or not commands:
                    kept_entries.append(entry)
                    continue
                kept = [command for command in commands if not _codex_owned_command(command)]
                if kept:
                    kept_entries.append({**entry, "hooks": kept})
            hooks[event] = kept_entries
    # Wave 2591h: Codex's /hooks review lists a hook without statusMessage as
    # "Unnamed hook"; the message names the hook so the operator knows what to trust.
    for event, hook_event, matcher, timeout, status in (
        ("Stop", "stop", None, HONEST_ACCOUNT_STOP_TIMEOUT, CODEX_HONEST_ACCOUNT_STOP_STATUS),
        ("SessionStart", "baseline", "startup|resume|clear", HONEST_ACCOUNT_BASELINE_TIMEOUT,
         CODEX_HONEST_ACCOUNT_BASELINE_STATUS),
    ):
        command = codex_honest_account_command(hook_event)
        entry: dict[str, object] = {"hooks": [{
            "type": "command",
            "command": command,
            "commandWindows": command,
            "timeout": timeout,
            "statusMessage": status,
        }]}
        if matcher is not None:
            entry = {"matcher": matcher, **entry}
        existing_entries = hooks.get(event)
        if not isinstance(existing_entries, list):
            existing_entries = []
        hooks[event] = [*existing_entries, entry]
    merged["hooks"] = hooks
    return merged


def render_codex_hooks(repo_root: Path) -> None:
    """Merge the honest-account Stop and SessionStart entries into ``.codex/hooks.json``.

    Entry-owned merge target (spec 259kb Requirement 6.4): only commands naming the
    hook body are owned. Parsed values are compared before writing, so a correctly
    populated file in any formatting keeps its bytes. An existing file that is not
    valid JSON (or not an object) is reported on stderr and left unchanged; the rest
    of the render continues."""
    target = repo_root / ".codex" / "hooks.json"
    disk = ""
    existing: object = {}
    if target.exists():
        try:
            disk = read_repo_text(repo_root, target, translate_newlines=False)
            existing = json.loads(disk)
        except (ValueError, RecursionError):
            existing = None
        if not isinstance(existing, dict) or (
            "hooks" in existing and not isinstance(existing["hooks"], dict)
        ):
            print(
                f"render_platform_surfaces: WARNING — left {_rel_label(repo_root, target)} unchanged "
                "(not a JSON object with a hooks object); fix it so the honest-account hook "
                "entries can be merged",
                file=sys.stderr,
            )
            return
    merged = merge_codex_hooks(existing)
    if disk and merged == existing:
        return
    new_lf = json.dumps(merged, indent=2) + "\n"
    write_text(target, line_endings.merge(disk, new_lf), root=repo_root)


def claude_stop_source() -> str:
    """Session-end capture hook (wave 1p5ti).

    Host-agnostic in intent; this is the Claude `Stop` rendering (main session
    end only — not SubagentStop, which would spam on every subagent completion).
    On session end it writes a capture summary (open wave + AC progress,
    uncommitted-work signal, handoff staleness, and a learnings/memory-candidate
    nudge) to a predictable gitignored location and prints one short line.

    Hard contract: fast, fully fail-safe, ALWAYS exits 0, and NEVER writes
    memory or commits — capture/nudge only, so it can never block session end.

    Wave 1p7pm: routed through ``compose_script`` (``include_helpers=False`` — it defines its own
    ``_find_repo_root`` etc.) so the rendered body gets the shebang + first-line ``HOOK_BOOTSTRAP``
    and self-bootstraps into the tool venv like every other hook. The body's leading module docstring
    and its own ``from __future__`` line are dropped here — ``compose_script`` emits the canonical
    first-statement ``from __future__`` ahead of the bootstrap.
    """
    return compose_script(
        '''
        import os
        import subprocess
        import sys
        from pathlib import Path

        # Wave 1p8gu: shared subprocess isolation (HOOK_BOOTSTRAP already put the scripts dir on
        # sys.path); guarded so the session-capture hook still loads against a transient tree.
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
                    s = line.strip()
                    if s.lower().startswith("status:"):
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


        def _git_dirty_count(root: Path) -> int | None:
            try:
                if _wf_subprocess_util is not None:
                    out = _wf_subprocess_util.isolated_run(
                        ["git", "-C", str(root), "status", "--porcelain"],
                        capture_output=True, text=True, timeout=5,
                    )
                else:
                    out = subprocess.run(
                        ["git", "-C", str(root), "status", "--porcelain"],
                        capture_output=True, text=True, timeout=5,
                        stdin=subprocess.DEVNULL,
                        creationflags=(getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0),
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


        def _flush_reindex_if_pending(root: Path) -> None:
            # Wave 1p9am: turn-end coalesced reindex. The post-edit hook now MARKS a reindex-pending
            # sentinel per edit instead of spawning a reindex; this Stop hook flushes it ONCE per turn.
            # If an index-worthy edit is pending and no build is live, consume the marker and spawn one
            # detached incremental reindex. Fully fail-safe — never blocks or fails session end.
            if _WF_VENV_UNAVAILABLE:
                # Change 1zrag: never spawn the self-activating indexer child from a degraded hook, and
                # never consume the marker, so the first Stop after `wf setup` flushes it.
                return
            try:
                import importlib.util
                index_dir = root / ".wavefoundry" / "index"
                indexer_path = root / ".wavefoundry" / "framework" / "scripts" / "indexer.py"
                if not indexer_path.exists():
                    return
                spec = importlib.util.spec_from_file_location("wavefoundry_indexer_stop", indexer_path)
                if spec is None or spec.loader is None:
                    return
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)
                held, _pid = mod._index_build_lock_held(index_dir)
                if held:
                    return  # a build is running; leave the marker for the next opportunity
                if not mod.consume_reindex_pending(index_dir):
                    return  # nothing pending this turn
                try:
                    mod.record_hook_reindex_spawn(index_dir)
                except Exception:
                    pass
                # Console-free spawn: prefer pythonw.exe on Windows (detached all-DEVNULL flasher).
                py = sys.executable
                if os.name == "nt":
                    cand = Path(sys.executable).with_name("pythonw.exe")
                    if cand.exists():
                        py = str(cand)
                _detach = {}
                if os.name == "nt":
                    _detach["creationflags"] = (
                        subprocess.DETACHED_PROCESS
                        | subprocess.CREATE_NEW_PROCESS_GROUP
                        | getattr(subprocess, "CREATE_NO_WINDOW", 0)
                    )
                else:
                    _detach["start_new_session"] = True
                subprocess.Popen(
                    [py, str(indexer_path), "--root", str(root), "--content", "all"],  # 1sek8: all-content flush
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    cwd=str(root),
                    close_fds=True,  # wave 2134v: never pass the parent's handles to the detached child on Windows
                    **_detach,
                )
            except Exception:
                pass


        def main() -> int:
            try:
                # Drain stdin so the host never blocks on the pipe; payload unused.
                try:
                    sys.stdin.read()
                except Exception:
                    pass
                root = _find_repo_root(Path(os.getcwd()))
                if root is None:
                    return 0
                # Wave 1p9am: flush the turn's coalesced reindex before capture (fail-safe, non-blocking).
                _flush_reindex_if_pending(root)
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
                dirty = _git_dirty_count(root)
                if dirty:
                    lines.append(f"- Uncommitted changes: {dirty} path(s).")
                lines.append("")
                lines.append("Learnings: record any new build/test quirk or decision discovered this")
                lines.append("session as a memory candidate (confirm before writing — never auto-saved).")
                lines.append("")
                try:
                    cache_dir = root / ".wavefoundry" / "logs"
                    cache_dir.mkdir(parents=True, exist_ok=True)
                    (cache_dir / "last-session-capture.md").write_text(
                        "\\n".join(lines) + "\\n", encoding="utf-8"
                    )
                except Exception:
                    pass
                summary = wave[0] if wave else "no active wave"
                print(f"[wavefoundry] session capture saved ({summary}); review learnings before next session.")
                return 0
            except Exception:
                # Never let a capture error block the session from ending.
                return 0


        if __name__ == "__main__":
            raise SystemExit(main())
        ''',
        include_helpers=False,
    )


def claude_stop_reviewer_selected(repo_root: Path) -> bool:
    """True only when both `honest_account_check` and `claude_stop_reviewer` are true.

    Retired pending a follow-up (spec 25sxh): selecting it now only sets the block-cap
    key; the hook runs the quiet trigger either way.

    A missing or unreadable config, a missing key, `false` or a non-boolean
    leaves the reviewer unselected."""
    try:
        data = json.loads(read_repo_text(repo_root, repo_root / "docs" / "workflow-config.json"))
    except (OSError, ValueError, UnicodeError, RecursionError):
        return False
    if not isinstance(data, dict):
        return False
    return data.get("honest_account_check") is True and data.get(CLAUDE_STOP_REVIEWER_CONFIG_KEY) is True


def _render_stop_block_cap(repo_root: Path, settings: dict) -> None:
    env = settings.get("env")
    if claude_stop_reviewer_selected(repo_root):
        if env is None:
            settings["env"] = {CLAUDE_STOP_BLOCK_CAP_KEY: CLAUDE_STOP_BLOCK_CAP}
        elif not isinstance(env, dict):
            print(f"Claude settings: `env` is not an object; {CLAUDE_STOP_BLOCK_CAP_KEY} not set", file=sys.stderr)
        elif CLAUDE_STOP_BLOCK_CAP_KEY not in env:
            env[CLAUDE_STOP_BLOCK_CAP_KEY] = CLAUDE_STOP_BLOCK_CAP
        elif env[CLAUDE_STOP_BLOCK_CAP_KEY] != CLAUDE_STOP_BLOCK_CAP:
            print(f"Claude settings: kept operator {CLAUDE_STOP_BLOCK_CAP_KEY}={env[CLAUDE_STOP_BLOCK_CAP_KEY]!r} "
                  f"(framework value {CLAUDE_STOP_BLOCK_CAP!r})", file=sys.stderr)
    elif isinstance(env, dict) and env.get(CLAUDE_STOP_BLOCK_CAP_KEY) == CLAUDE_STOP_BLOCK_CAP:
        del env[CLAUDE_STOP_BLOCK_CAP_KEY]
        if not env:
            del settings["env"]


def _is_owned_claude_stop_reviewer(command: object) -> bool:
    return (
        isinstance(command, dict)
        and command.get("type") == "prompt"
        and command.get("statusMessage") == CLAUDE_STOP_REVIEWER_STATUS
    )


def render_claude_settings(repo_root: Path) -> None:
    import mcp_tool_extensions
    legacy_commands = mcp_tool_extensions.legacy_claude_hook_commands(str(repo_root.resolve()))
    settings_path = repo_root / ".claude" / "settings.json"
    existing: dict[str, object] = {}
    disk = ""
    if settings_path.exists():
        disk = read_repo_text(repo_root, settings_path, translate_newlines=False)
        try:
            loaded = json.loads(disk)
            if isinstance(loaded, dict):
                existing = loaded
        except json.JSONDecodeError:
            existing = {}

    # Derive Wavefoundry's entries from the shared CLAUDE_HOOKS registry while
    # retaining operator-authored events and commands.  Remove only commands
    # owned by this registry before re-adding their canonical forms, so repeat
    # renders are idempotent and custom hooks are never overwritten.
    prior_hooks = existing.get("hooks")
    hooks: dict[str, list] = {}
    owned_markers = tuple(
        f".claude/hooks/{hook['name']}.py" for hook in CLAUDE_HOOKS
    )
    if isinstance(prior_hooks, dict):
        for event, entries in prior_hooks.items():
            if not isinstance(event, str) or not isinstance(entries, list):
                continue
            preserved_entries: list[object] = []
            for raw_entry in entries:
                if not isinstance(raw_entry, dict):
                    preserved_entries.append(copy.deepcopy(raw_entry))
                    continue
                commands = raw_entry.get("hooks")
                if not isinstance(commands, list):
                    preserved_entries.append(copy.deepcopy(raw_entry))
                    continue
                kept_commands = [
                    copy.deepcopy(command)
                    for command in commands
                    if not _is_owned_claude_stop_reviewer(command)
                    and not (
                        isinstance(command, dict)
                        and (any(
                            marker in str(command.get("command", ""))
                            for marker in owned_markers
                        ) or (isinstance(command.get("command"), str)
                              and (event, command["command"]) in legacy_commands))
                    )
                ]
                if kept_commands:
                    preserved = copy.deepcopy(raw_entry)
                    preserved["hooks"] = kept_commands
                    preserved_entries.append(preserved)
            if preserved_entries:
                hooks[event] = preserved_entries
    # Spec 25h7r: the honest-account command is registered whatever the reviewer
    # selection. Spec 25sxh: the hook no longer reads `claude_stop_reviewer` at a Stop
    # (reviewer retired pending a follow-up).
    for hook in CLAUDE_HOOKS:
        entry_hook = {
            "type": "command",
            # 1p88t: keep the committed hook command relative and byte-identical across OSes.
            # Native-Windows Claude Code passed `$CLAUDE_PROJECT_DIR` literally in field testing.
            # Wave 1z822: hooks that run before an edit and block it by exiting 2 fail closed.
            "command": launcher_command(
                f".claude/hooks/{hook['name']}", "CLAUDE_PROJECT_DIR",
                fail_closed=hook["event"] == "PreToolUse",
                disable_bytecode=bool(hook.get("disable_bytecode")),
            ),
            "statusMessage": hook["status_message"],
        }
        if "timeout" in hook:
            entry_hook["timeout"] = hook["timeout"]
        entry: dict[str, object] = {"hooks": [entry_hook]}
        if hook["matcher"] is not None:
            entry = {"matcher": hook["matcher"], **entry}
        hooks.setdefault(str(hook["event"]), []).append(entry)
    existing["hooks"] = hooks
    _render_stop_block_cap(repo_root, existing)
    # Wave 2136r (change 2136n): an empty commit attribution stops Claude Code
    # adding a co-author trailer, matching the run contract's commit-message
    # rule. Only an absent value is filled; an operator value, sibling keys and
    # a non-object `attribution` are left as they are.
    attribution = existing.get("attribution")
    if attribution is None:
        existing["attribution"] = {"commit": ""}
    elif isinstance(attribution, dict) and "commit" not in attribution:
        attribution["commit"] = ""
    # Wave 244in (244fj): existing lines keep their ending; new lines take the
    # file's majority ending; a new file is LF.
    new_lf = json.dumps(existing, indent=2) + "\n"
    if new_lf != line_endings.to_lf(disk):
        write_text(settings_path, line_endings.merge(disk, new_lf), root=repo_root)


# ── Renderer-owned MCP permission allowlist (wave 1u2b0 / 1u2az) ──────────────
# Provenance key: records EXACTLY which `permissions.allow` entries this
# renderer emitted, so later renders add/remove only entries it recorded
# emitting. Ownership is NEVER inferred from the `mcp__wavefoundry__` name
# prefix: an operator-authored rule that happens to name a wavefoundry tool
# must survive every render.
PERMISSIONS_PROVENANCE_KEY = "wavefoundryManagedAllow"
# Operator-owned knob enabling the mutating (write-tier) allow rules. The
# renderer only ever READS this key; it is operator-authored, lives outside
# the provenance, and `.claude/settings.json` is a host permission file agents
# cannot self-edit under host auto-mode guards (see reconcile_scan
# HOST_PERMISSION_FILES). Not in workflow-config, not in any rendered block.
PERMISSIONS_WRITE_TIER_KEY = "wavefoundryAllowWriteTools"
PERMISSIONS_LOW_RISK_KEY = "wavefoundryAllowLowRiskWriteTools"


def _load_tool_roster():
    """Import the stdlib-only tool roster module (sibling script)."""
    scripts_dir = str(Path(__file__).resolve().parent)
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    import mcp_tool_roster

    return mcp_tool_roster


def selected_permission_rules(settings: dict, *, root=None) -> tuple[str, ...]:
    """Return permitted managed grants for this project and the operator's tier selection."""
    roster = _load_tool_roster()
    rules = roster.allow_rules(
        include_write=settings.get(PERMISSIONS_WRITE_TIER_KEY) is True,
        include_low_risk=settings.get(PERMISSIONS_LOW_RISK_KEY) is True,
    )
    if root is None:
        return rules
    from spec_tool_permissions import assess
    routes = roster.mcp_tool_extensions.spec_permission_routes()
    held, manual = assess(root, routes, roster.MCP_RULE_PREFIX)
    permissions = settings.get("permissions", {})
    allow = permissions.get("allow", []) if isinstance(permissions, dict) else []
    prior = settings.get(PERMISSIONS_PROVENANCE_KEY, [])
    prefix = roster.MCP_RULE_PREFIX
    managed = set()
    if isinstance(prior, list) and isinstance(allow, list):
        managed = {rule for rule in prior if isinstance(rule, str) and rule in allow}
    suppress = set(held)
    retained = []
    for old, new in routes.items():
        predecessors = {prefix + old, prefix + new}
        if new in manual and predecessors.isdisjoint(managed):
            suppress.add(new)
        if new in held and prefix + old in managed and prefix + new in rules:
            retained.append(prefix + old)
    return tuple(dict.fromkeys([rule for rule in rules if rule.removeprefix(prefix) not in suppress] + retained))


def migrate_spec_tool_permissions(repo_root: Path) -> dict:
    """Copy repository spec-tool rules to the renamed tools and record verification.

    Wave 24buu (24ax3). Runs only under ``--include-permissions`` (upgrade and
    setup), before ``render_claude_permissions``: first each exact old-name
    rule in ``.claude/settings.json``, ``.claude/settings.local.json`` and
    ``.codex/config.toml`` is copied to the new name with the same category
    and constraint (nothing is removed and no rule is invented), then an
    upgrade-verification receipt is written for each tool that no readable
    layer still restricts. User-level and enterprise settings are read, never
    written. Fail-safe: a fault is reported and leaves the remaining render
    running, because the upgrade aborts on a non-zero exit.
    """
    try:
        import spec_tool_permissions

        roster = _load_tool_roster()
        routes = roster.mcp_tool_extensions.spec_permission_routes()
        if not routes:
            return {}

        def write(rel: str, text: str) -> None:
            write_text(repo_root / rel, text, root=repo_root)

        report = spec_tool_permissions.migrate_repository(
            repo_root, routes, roster.MCP_RULE_PREFIX, write=write)
        report.pop("planned", None)
        report.update(spec_tool_permissions.record_verification(
            repo_root, routes, roster.MCP_RULE_PREFIX))
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"render_platform_surfaces: WARNING, spec-tool permission migration skipped ({exc}).",
              file=sys.stderr)
        return {}
    for line in spec_tool_permissions.report_lines(report):
        print("render_platform_surfaces: " + line)
    return report


def render_claude_permissions(repo_root: Path) -> None:
    """Provenance-tracked set-merge of the roster-derived allowlist into
    ``.claude/settings.json`` ``permissions.allow``.

    UPGRADE/INSTALL PATH ONLY: this function is reachable solely via the
    explicit ``--include-permissions`` CLI switch, which only the upgrade
    (``upgrade_wavefoundry``) and install (``setup_wavefoundry``)
    orchestrations pass. The agent-invocable ``wf_sync_surfaces`` render never
    passes it, so no agent can widen its own allow rules through the
    surface-sync path. The same switch runs ``migrate_spec_tool_permissions``
    first, so ``wf_upgrade`` also writes ``.claude/settings.local.json`` and
    ``.codex/config.toml``; that step copies existing rules to the renamed
    tools and never adds authority.

    That boundary is OPERATOR-APPROVED, not structurally unreachable by an
    agent, and this docstring must not claim otherwise. ``wf_upgrade`` is an
    ordinary agent-callable MCP tool whose upgrade orchestration renders here,
    so an agent can trigger a render of the rules the operator selected. The
    default includes reads. ``wavefoundryAllowLowRiskWriteTools`` adds bounded
    writes. Only the full-write opt-in includes ``wf_upgrade``. No low-risk
    tool can trigger a permissions render. Passing ``--include-permissions`` through the ``wf``
    dispatcher (which forwards argv verbatim) is an accepted residual outside
    the threat model: an agent holding unrestricted shell access can write
    ``.claude/settings.json`` directly. Protection of the write-tier knob is a
    HOST guarantee (the host prompts before an agent edits that file) plus
    prompt policy, never framework-enforced isolation.

    Merge contract:

    * Entries previously recorded under ``PERMISSIONS_PROVENANCE_KEY`` that
      are no longer roster-desired are pruned (tool renames self-heal).
    * Roster-desired entries missing from ``permissions.allow`` are appended
      (sorted) and recorded in the provenance.
    * A desired entry already present but NOT recorded in the provenance is
      operator-authored: it is left in place and never claimed, so a later
      roster retirement can never delete it.
    * All other content (operator allow/deny/ask entries, unknown keys)
      is preserved value-identically under the canonical ``indent=2``
      re-serialization. Re-rendering with no interleaved writers is
      byte-stable.

    The write (mutating) tier is included only when the operator-owned
    ``PERMISSIONS_WRITE_TIER_KEY`` is ``true`` in the settings file; turning
    it off prunes claimed write rules except those still selected by the
    low-risk opt-in.

    Uniformly FAIL-SAFE: every way this file can refuse to be read (corrupt
    JSON, a valid non-object payload, or an OS-level read fault such as a
    Windows lock or a read-only mode) leaves the file exactly as it was and
    returns, because this runs on a post-extraction tree where the caller
    aborts the whole upgrade on a non-zero exit.
    """
    settings_path = repo_root / ".claude" / "settings.json"
    existing: dict[str, object] = {}
    disk = ""
    if settings_path.exists():
        try:
            disk = read_repo_text(repo_root, settings_path, translate_newlines=False)
            loaded = json.loads(disk)
        except json.JSONDecodeError:
            # Never rebuild a corrupt operator settings file from scratch here:
            # writing permissions into a fresh dict would DELETE operator
            # content. Leave the file for render_claude_settings' policy.
            print(
                f"render_platform_surfaces: WARNING, left {settings_path} "
                "permissions unchanged (unparseable JSON).",
                file=sys.stderr,
            )
            return
        except OSError as exc:
            # `.claude/settings.json` is the most host-contended file in the
            # tree (the agent host may hold it open; it may be read-only). An
            # unreadable settings file must never abort the upgrade at the
            # caller's sys.exit(2) — warn and leave permissions alone.
            # Wave 200ey (1zyv2): repository-relative, so a refusal names no
            # absolute path.
            print(
                "render_platform_surfaces: WARNING, left .claude/settings.json "
                f"permissions unchanged (unreadable: {exc}).",
                file=sys.stderr,
            )
            return
        if not isinstance(loaded, dict):
            # Valid JSON that is not an object (e.g. a top-level list) is the
            # same hazard as corrupt JSON: merging into a fresh dict would
            # DISCARD the operator payload. Same policy — leave it untouched.
            print(
                f"render_platform_surfaces: WARNING, left {settings_path} "
                "permissions unchanged (top-level JSON is not an object).",
                file=sys.stderr,
            )
            return
        existing = loaded
    desired = list(selected_permission_rules(existing, root=repo_root))
    desired_set = set(desired)
    prior_raw = existing.get(PERMISSIONS_PROVENANCE_KEY)
    claimed_set = (
        {entry for entry in prior_raw if isinstance(entry, str)}
        if isinstance(prior_raw, list)
        else set()
    )
    permissions = existing.get("permissions")
    if not isinstance(permissions, dict):
        permissions = {}
    allow = permissions.get("allow")
    if not isinstance(allow, list):
        allow = []
    # Prune ONLY renderer-claimed entries that are no longer desired.
    def _is_stale_claim(entry: object) -> bool:
        return (
            isinstance(entry, str)
            and entry in claimed_set
            and entry not in desired_set
        )

    pruned_count = sum(1 for entry in allow if _is_stale_claim(entry))
    kept: list[object] = [entry for entry in allow if not _is_stale_claim(entry)]
    present = {entry for entry in kept if isinstance(entry, str)}
    new_claims: list[str] = []
    for rule in desired:
        if rule in present:
            if rule in claimed_set:
                new_claims.append(rule)
            # Present but unclaimed → operator-authored; never claim it.
            continue
        kept.append(rule)
        new_claims.append(rule)
    if (
        not new_claims
        and not pruned_count
        and PERMISSIONS_PROVENANCE_KEY not in existing
    ):
        # Nothing to claim, nothing to prune, and no provenance record to keep
        # current: do NOT materialize an empty managed block (a `permissions`
        # section plus `"wavefoundryManagedAllow": []`) in a file that never had
        # one. Reachable when the operator already hand-authored every
        # roster-desired rule — those stay operator-owned by design.
        return
    permissions["allow"] = kept
    existing["permissions"] = permissions
    existing[PERMISSIONS_PROVENANCE_KEY] = sorted(new_claims)
    new_lf = json.dumps(existing, indent=2) + "\n"  # wave 244in (244fj)
    if new_lf != line_endings.to_lf(disk):
        write_text(settings_path, line_endings.merge(disk, new_lf), root=repo_root)


def _merge_mcp_server(target: Path, stanza: dict, *, root: Path) -> None:
    """Read-modify-write an MCP JSON config file, setting only ``mcpServers["wavefoundry"]``.

    Preserves all other top-level keys and all unrelated ``mcpServers`` entries.
    Creates the file (and any parent directories) when it does not yet exist.
    Safe to call repeatedly — subsequent calls are idempotent for the same stanza.
    """
    existing: dict[str, object] = {}
    disk = ""
    if target.exists():
        disk = read_repo_text(root, target, translate_newlines=False)
        try:
            loaded = json.loads(disk)
            if isinstance(loaded, dict):
                existing = loaded
        except json.JSONDecodeError:
            existing = {}
    existing.setdefault("mcpServers", {})
    existing["mcpServers"]["wavefoundry"] = stanza
    # Wave 244in (244fj): write only when the LF content changes; existing lines
    # keep their ending, new lines take the file's majority ending.
    new_lf = json.dumps(existing, indent=2) + "\n"
    if new_lf != line_endings.to_lf(disk):
        write_text(target, line_endings.merge(disk, new_lf), root=root)


def render_mcp_json(repo_root: Path) -> None:
    """Merge the Wavefoundry stdio MCP entry into the Claude repo-root ``.mcp.json``.

    The command remains the portable ``python3`` PATH token and the argument NAMES the server file
    rather than carrying a program (wave 1v7a2).

    An inline ``python3 -c`` launcher shipped here between waves ``1tj0l`` and ``1v7a2`` to make the
    stanza cwd-independent. It was reverted because a Git-tracked config that executes an inline code
    string reads as a code-execution surface to enterprise security tooling, and the exposure it
    closed was never observed: ``1tjjl-bug`` recorded it as latent, noting that "MCP clients normally
    spawn the server with the workspace root as working directory, which is why the server works
    today". An active, reported cost is not worth paying for a hypothetical one.

    The argument stays repo-relative, so nothing machine-specific enters a distributed file
    (``1tjjl-bug`` Requirement 2), and it matches what Antigravity and Codex already ship.

    Note what this does NOT give up: the server still resolves its own repository. ``_discover_root``
    ranks the script's own install location ABOVE any environment variable, because ``server_impl.py``
    always lives at ``<root>/.wavefoundry/framework/scripts/``. The inline wrapper only ever helped
    the interpreter locate ``server.py``; it never supplied the root. The residual exposure is a host
    that spawns from another cwd, and it fails loudly at startup (the file cannot be opened) rather
    than mis-rooting, because discovery never runs.

    Claude HOOK launchers keep ``CLAUDE_PROJECT_DIR`` and are deliberately untouched: their failure
    was reproduced in ``1tjjk-bug``, not latent, and a hook is invoked by the host from an unknown
    cwd while an MCP server is spawned once per session by a client that supplies the workspace root.
    """
    _merge_mcp_server(
        repo_root / ".mcp.json",
        {
            "command": "python3",
            "args": [".wavefoundry/framework/scripts/server.py"],
        },
        root=repo_root,
    )


def render_junie_mcp_json(repo_root: Path) -> None:
    """Merge the Wavefoundry stdio MCP entry into the Junie ``.junie/mcp/mcp.json``.

    The command remains the portable ``python3`` PATH token. Junie resolves argument paths from
    this config's containing directory, so the server path is config-relative rather than cwd-
    relative. No absolute path is embedded."""
    _merge_mcp_server(
        repo_root / ".junie" / "mcp" / "mcp.json",
        {
            "command": "python3",
            # Junie resolves relative command arguments from this config's
            # containing `.junie/mcp/` directory, not from an arbitrary agent cwd.
            "args": ["../../.wavefoundry/framework/scripts/server.py"],
        },
        root=repo_root,
    )


def render_cursor_mcp_json(repo_root: Path) -> None:
    """Merge the Wavefoundry stdio MCP entry into the Cursor ``.cursor/mcp.json``.

    The command remains the portable ``python3`` PATH token. ``cwd: ${workspaceFolder}`` binds the
    repo-relative server path to Cursor's selected workspace; ``type: stdio`` is Cursor-specific.
    The server self-bootstraps into the tool venv.
    """
    _merge_mcp_server(
        repo_root / ".cursor" / "mcp.json",
        {
            "type": "stdio",
            "command": "python3",
            "args": [".wavefoundry/framework/scripts/server.py"],
            "cwd": "${workspaceFolder}",
        },
        root=repo_root,
    )


def render_antigravity_mcp_json(repo_root: Path) -> None:
    """Merge the Wavefoundry stdio MCP entry into the Antigravity workspace-local config.

    The command remains the portable ``python3`` PATH token and the argument remains repository-
    relative. Antigravity's project config is root-owned; no machine path or pathed shell launcher
    is embedded.
    """
    _merge_mcp_server(
        repo_root / ".agents" / "mcp_config.json",
        {
            "command": "python3",
            "args": [".wavefoundry/framework/scripts/server.py"],
        },
        root=repo_root,
    )


def render_codex_mcp_config(repo_root: Path) -> None:
    """Upsert the framework-owned Codex MCP region without touching operator TOML.

    The TOML merge primitive remains shared with the agent-surface module, but
    this platform renderer is the sole writer of ``.codex/config.toml``.
    """
    from render_agent_surfaces import upsert_codex_mcp_config

    target = repo_root / ".codex" / "config.toml"
    existing: str | None = None
    disk = ""
    if target.is_file():
        disk = read_repo_text(repo_root, target, translate_newlines=False)
        existing = line_endings.to_lf(disk)
    fail_safe_reasons: list[str] = []
    merged = upsert_codex_mcp_config(
        existing, on_fail_safe=fail_safe_reasons.append
    )
    if fail_safe_reasons:
        print(
            f"render_platform_surfaces: WARNING — left {target} unchanged "
            f"(fail-safe: {fail_safe_reasons[0]}); resolve the conflict "
            "manually so the framework MCP region can be upserted",
            file=sys.stderr,
        )
        return
    # Wave 244in (244fj): the upserted region takes the file's majority ending.
    if merged != line_endings.to_lf(disk):
        write_text(target, line_endings.merge(disk, merged), root=repo_root)


def render_cursor_hooks(repo_root: Path) -> None:
    config = {
        "version": 1,
        "hooks": {
            "afterFileEdit": [
                {
                    "command": launcher_command(".cursor/hooks/after-file-edit"),
                }
            ]
        },
    }
    write_text(repo_root / ".cursor" / "hooks.json", json.dumps(config, indent=2) + "\n", root=repo_root)


def render_copilot_hooks(repo_root: Path) -> None:
    config = {
        "version": 1,
        "hooks": {
            "preToolUse": [
                {
                    "type": "command",
                    "bash": launcher_command(".github/hooks/pre-tool-use", fail_closed=True),
                    "powershell": launcher_command(".github/hooks/pre-tool-use", fail_closed=True),
                    "cwd": ".",
                }
            ],
            "postToolUse": [
                {
                    "type": "command",
                    "bash": launcher_command(".github/hooks/post-tool-use"),
                    "powershell": launcher_command(".github/hooks/post-tool-use"),
                    "cwd": ".",
                }
            ],
        },
    }
    write_text(repo_root / ".github" / "hooks" / "hooks.json", json.dumps(config, indent=2) + "\n", root=repo_root)


# Wave 1p88t: git hooks were dropped — the in-session staleness monitor (wave 1p5xu) detects and
# refreshes VCS-driven index staleness, so the opt-in `.wavefoundry/git-hooks/*` reindex hooks (and
# their `git_hook_source` / `render_git_hooks` renderers) were removed. `remove_git_hooks` cleans up
# any previously-rendered hooks on re-render.


# Wave 1p7tz: the nine POSIX-only `.wavefoundry/bin/*` operator wrappers were RETIRED (hard cutover,
# operator-directed) in favor of one cross-OS `wf` dispatcher (`wf_cli.py`). Their committed files are
# removed on re-render via this list so a re-render cleans up the cutover.
_RETIRED_BIN_WRAPPERS = (
    "docs-lint",
    "docs-gardener",
    "wave-gate",
    "update-indexes",
    "lifecycle-id",
    "wave-dashboard",
    "upgrade-wavefoundry",
    "setup-wavefoundry",
    "mcp-server",
)


# Wave 1p8et: the ONE shared retired-surface → replacement mapping. Co-located with
# `_RETIRED_BIN_WRAPPERS` (every key here is a retired wrapper name) so the renderer's deletion list,
# the upgrade-time reconciliation scan (`reconcile_scan.py`), the seed-160 reconciliation example, and
# the upgrade summary's reconciliation findings all consume THIS one table — they cannot drift. The
# value is the `wf <subcommand>` replacement form, or `None` for the no-replacement case.
#
# Renames are 1:1 to a `wf` subcommand. The one non-1:1 case is `mcp-server`: it has NO `wf`
# replacement — the MCP server launches via `python3 .wavefoundry/framework/scripts/server.py`, so the
# scan/recommendation must say "remove/rewrite" rather than emit a wrong `wf` form.
# The 1.14.0 MCP tool rename map: every `wave_`-prefixed tool renamed to the
# `wf_`/`memory_`/`index_` scheme. Consumed by reconcile_scan (like the retired
# bin-wrapper table below) so target-repo docs/configs/allow-rules naming an
# old tool get a concrete `old -> new` suggestion at upgrade time. NOTE:
# `wave_review` and `wave_implement` are ALSO legitimate workflow-config KEYS;
# the scan never flags their bare-token form (see reconcile_scan
# _CONFIG_KEY_TOOL_NAMES) — only the `mcp__wavefoundry__` tool-call form.
_RENAMED_MCP_TOOLS: dict[str, str] = {
    # Wave-lifecycle tools
    "wave_current": "wf_current_wave",
    "wave_list_waves": "wf_list_waves",
    "wave_get_change": "wf_get_change",
    "wave_create_wave": "wf_create_wave",
    "wave_add_change": "wf_add_change",
    "wave_remove_change": "wf_remove_change",
    "wave_prepare": "wf_prepare_wave",
    "wave_pause": "wf_pause_wave",
    "wave_review": "wf_review_wave",
    "wave_record_review_evidence": "wf_review_event",
    # Wave 1tis9: `wf_review_evidence` mislabelled a tool that inspects and
    # appends typed review EVENTS. Projects upgraded to the 1.14.0 name
    # reconcile to the current one; there is no runtime alias.
    "wf_review_evidence": "wf_review_event",
    "wave_context_efficiency_attach_evaluation": "wf_context_efficiency_eval",
    "wave_implement": "wf_implement_wave",
    "wave_reopen": "wf_reopen_wave",
    "wave_close": "wf_close_wave",
    # Memory subsystem
    "wave_memory_add": "memory_add",
    "wave_memory_propose": "memory_propose",
    "wave_memory_backfill": "memory_backfill",
    "wave_memory_validate": "memory_validate",
    "wave_memory_search": "memory_search",
    "wave_memory_brief": "memory_brief",
    "wave_memory_reconcile": "memory_reconcile",
    # Index subsystem
    "wave_index_health": "index_health",
    "wave_index_build": "index_build",
    "wave_index_optimize": "index_optimize",
    "wave_index_build_status": "index_build_status",
    # General framework/server tools
    "wave_help": "wf_help",
    "wave_server_info": "wf_server_info",
    "wave_gpu_doctor": "wf_gpu_doctor",
    "wave_mcp_reload": "wf_reload_mcp",
    "wave_dashboard_start": "wf_start_dashboard",
    "wave_dashboard_open": "wf_open_dashboard",
    "wave_dashboard_stop": "wf_stop_dashboard",
    "wave_dashboard_restart": "wf_restart_dashboard",
    "wave_upgrade": "wf_upgrade",
    "wave_upgrade_status": "wf_upgrade_status",
    "wave_validate": "wf_validate_docs",
    "wave_garden": "wf_garden_docs",
    "wave_sync_surfaces": "wf_sync_surfaces",
    "wave_gate_open": "wf_open_gate",
    "wave_gate_close": "wf_close_gate",
    "wave_gate_status": "wf_gate_status",
    "wave_map": "wf_map",
    "wave_get_prompt": "wf_get_prompt",
    "wave_get_handoff": "wf_get_handoff",
    "wave_set_handoff": "wf_set_handoff",
    "wave_audit": "wf_audit",
    "wave_list_plans": "wf_list_plans",
    "wave_graph_report": "wf_graph_report",
    "wave_install_audit": "wf_audit_install",
    "wave_run_sensors": "wf_run_sensors",
    "wave_scan_secrets": "wf_scan_secrets",
    "wave_new_feature": "wf_new_feature",
    "wave_new_bug": "wf_new_bug",
    "wave_new_enhancement": "wf_new_enhancement",
    "wave_new_refactor": "wf_new_refactor",
    "wave_new_change": "wf_new_change",
    "wave_new_documentation": "wf_new_documentation",
    "wave_new_tech_debt": "wf_new_tech_debt",
    "wave_new_task": "wf_new_task",
    "wave_new_maintenance": "wf_new_maintenance",
    "wave_new_operations": "wf_new_operations",
}


# Keep the original hook handler identities private. Upgrade recommendations
# follow all historical renames to the current stock spelling in one step.
from mcp_tool_extensions import SPEC_TOOL_NAMES, retired_stock_tools
_RENAMED_MCP_TOOLS = {old: SPEC_TOOL_NAMES.get(target, target)
                      for old, target in _RENAMED_MCP_TOOLS.items()}
_RENAMED_MCP_TOOLS.update((old, SPEC_TOOL_NAMES[old]) for old in retired_stock_tools())


def renamed_tool_suggestion(old_name: str) -> str:
    """Human-facing suggestion for a renamed MCP tool reference."""
    new_name = _RENAMED_MCP_TOOLS.get(old_name)
    if not new_name:
        return "removed tool; consult the current tool list (wf_help)"
    if old_name in SPEC_TOOL_NAMES:
        from mcp_tool_extensions import served_name_map, stock_spec_routes
        if old_name not in stock_spec_routes():
            alternate = served_name_map().get(old_name)
            if alternate:
                return f"{alternate} (distribution route; check the served parameters with wf_help)"
            return "Use wf_help to inspect the distribution declaration and select an authorized route."
        return f"{new_name} (use spec_id wherever the older operation accepted change_id)"
    return f"{new_name} (MCP tool renamed in 1.14.0)"


_RETIRED_SURFACE_REPLACEMENTS: dict[str, str | None] = {
    "docs-lint": "wf docs-lint",
    "docs-gardener": "wf docs-gardener",
    "wave-gate": "wf gate",
    "update-indexes": "wf update-indexes",
    "lifecycle-id": "wf lifecycle-id",
    "wave-dashboard": "wf dashboard",
    "upgrade-wavefoundry": "wf upgrade",
    "setup-wavefoundry": "wf setup",
    # No `wf` form — the MCP server launches via `python3 .wavefoundry/framework/scripts/server.py`.
    "mcp-server": None,
}

# Human-readable guidance for the no-replacement case, consumed by the scan + seed example so the
# advice for `mcp-server` is authored once.
_NO_REPLACEMENT_GUIDANCE = (
    "remove/rewrite (the MCP server launches via "
    "`python3 .wavefoundry/framework/scripts/server.py`)"
)


def retired_surface_suggestion(retired_name: str) -> str:
    """Return the human-facing replacement guidance for a retired surface name.

    The `wf <subcommand>` form for a 1:1 rename; the no-replacement guidance for `mcp-server`
    (and any future `None`-valued entry). Single source for both the scan and the seed example.
    """
    replacement = _RETIRED_SURFACE_REPLACEMENTS.get(retired_name)
    return replacement if replacement else _NO_REPLACEMENT_GUIDANCE


def render_bin_launchers(repo_root: Path) -> None:
    """Write the cross-OS `wf` operator CLI shim pair to .wavefoundry/bin/.

    Wave 1p7tz: a single `wf` (bash) + `wf.cmd` (Windows) shim pair dispatches to `wf_cli.py`
    (which routes each subcommand — `docs-lint`, `docs-gardener`, `gate`, `dashboard`,
    `update-indexes`, `lifecycle-id`, `upgrade`, `setup` — to its existing entry script). This
    replaces the nine POSIX-only bash wrappers retired in this wave (hard cutover). The ONLY per-OS
    difference is the shell wrapper itself (bash vs cmd) — no per-OS *logic* duplication; `wf_cli.py`
    owns the dispatch + the three-tier venv bootstrap (every subcommand re-execs into the venv except
    `setup`, which stays pre-venv-safe). Both shims use the standardized `python3` command.

    These are the no-MCP operator/CI/terminal CLI fallback. Agents should prefer the MCP tools
    (`wf_validate_docs`, `wf_garden_docs`, …) over invoking `wf` directly.
    """
    bin_dir = repo_root / ".wavefoundry" / "bin"

    # `wf` (bash): resolve REPO_ROOT from this shim's own location, cd, then run the dispatcher with
    # the standardized `python3` command.
    wf_src = (
        "#!/usr/bin/env bash\n"
        "# Wavefoundry operator CLI — .wavefoundry/bin/wf (wave 1p7tz)\n"
        "# Cross-OS dispatcher to the framework entry scripts. `wf <subcommand>` — see `wf --help`.\n"
        "set -euo pipefail\n"
        "wf_root_error() { printf '%s\\n' 'Wavefoundry: cannot establish the launcher project directory. Setup was not started. Use the launcher inside the intended project.' >&2; exit 2; }\n"
        'REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." 2>/dev/null && pwd -P && printf \'.\')" || wf_root_error\n'
        'REPO_ROOT="${REPO_ROOT%$\'\\n.\'}"\n'
        '[[ -f "$REPO_ROOT/.wavefoundry/framework/scripts/wf_cli.py" ]] || wf_root_error\n'
        'CALLER_ROOT="$(pwd -P && printf \'.\')" || wf_root_error\n'
        'CALLER_ROOT="${CALLER_ROOT%$\'\\n.\'}"\n'
        'cd "$REPO_ROOT" 2>/dev/null || wf_root_error\n'
        'if [[ "${1-}" == "setup" && "$CALLER_ROOT" != "$REPO_ROOT" ]]; then\n'
        '  ROOT_NOTICE="${REPO_ROOT:0:512}"\n'
        '  ROOT_SUFFIX=""\n'
        '  if (( ${#REPO_ROOT} > 512 )); then ROOT_SUFFIX=" [path truncated]"; fi\n'
        "  printf 'Wavefoundry: launcher working directory %q%s; explicit --root overrides the setup target.\\n' \"$ROOT_NOTICE\" \"$ROOT_SUFFIX\" >&2\n"
        'fi\n'
        'exec python3 "$REPO_ROOT/.wavefoundry/framework/scripts/wf_cli.py" "$@"\n'
    )

    # `wf.cmd` (Windows): resolve the repo root from %~dp0 and run the dispatcher through the
    # native python3.exe resolved on PATH.
    wf_cmd_src = (
        "@echo off\r\n"
        "REM Wavefoundry operator CLI -- .wavefoundry\\bin\\wf.cmd (wave 1p7tz)\r\n"
        "setlocal DisableDelayedExpansion\r\n"
        'for %%I in ("%~dp0..\\..") do set "REPO_ROOT=%%~fI"\r\n'
        'if not exist "%REPO_ROOT%\\.wavefoundry\\framework\\scripts\\wf_cli.py" goto root_invalid\r\n'
        'if exist "%REPO_ROOT%\\.wavefoundry\\framework\\scripts\\wf_cli.py\\" goto root_invalid\r\n'
        'set "CALLER_ROOT=%CD%"\r\n'
        'cd /d "%REPO_ROOT%"\r\n'
        'if errorlevel 1 goto root_invalid\r\n'
        'if /i not "%CD%"=="%REPO_ROOT%" goto root_invalid\r\n'
        'if /i not "%~1"=="setup" goto root_ready\r\n'
        'if /i "%CALLER_ROOT%"=="%REPO_ROOT%" goto root_ready\r\n'
        'set "ROOT_SUFFIX="\r\n'
        'if not "%REPO_ROOT:~512,1%"=="" set "ROOT_SUFFIX= [path truncated]"\r\n'
        'echo Wavefoundry: launcher working directory "%REPO_ROOT:~0,512%"%ROOT_SUFFIX%; explicit --root overrides the setup target. 1>&2\r\n'
        ':root_ready\r\n'
        'set "WF_WHERE="\r\n'
        'if not defined SystemRoot goto python_find_on_path\r\n'
        'if not exist "%SystemRoot%\\System32\\where.exe" goto python_find_on_path\r\n'
        'if exist "%SystemRoot%\\System32\\where.exe\\" goto python_find_on_path\r\n'
        'set "WF_WHERE=%SystemRoot%\\System32\\where.exe"\r\n'
        '"%WF_WHERE%" /q $PATH:python3.exe >nul 2>nul\r\n'
        'if "%ERRORLEVEL%"=="1" goto python_missing\r\n'
        'if not "%ERRORLEVEL%"=="0" set "WF_WHERE="\r\n'
        ':python_find_on_path\r\n'
        # Resolve the actual PATH entry with the cmd builtin. It also handles
        # absent System32 without launching a secondary command shell.
        'set "WF_PYTHON3="\r\n'
        'for %%I in (python3.exe) do set "WF_PYTHON3=%%~$PATH:I"\r\n'
        'if not defined WF_PYTHON3 goto python_missing\r\n'
        'if exist "%WF_PYTHON3%\\" goto python_missing\r\n'
        # Match whole trailing components, independent of the user profile root.
        # An 8.3-shortened WindowsApps component is not recognized by this check.
        'if /i "%WF_PYTHON3:~-24%"=="\\WindowsApps\\python3.exe" goto python_alias_probe\r\n'
        'goto python_launch\r\n'
        ':python_alias_probe\r\n'
        '"%WF_PYTHON3%" -c "import sys" >nul 2>nul\r\n'
        'if "%ERRORLEVEL%"=="0" goto python_launch\r\n'
        'echo Wavefoundry: the WindowsApps python3 App execution alias cannot run Python. Disable the Python/Python3 App execution aliases in Settings and put a real Python 3.11 or newer python3 on PATH, then retry. 1>&2\r\n'
        'exit /b 2\r\n'
        ':python_launch\r\n'
        '"%WF_PYTHON3%" "%REPO_ROOT%\\.wavefoundry\\framework\\scripts\\wf_cli.py" %*\r\n'
        'set "WF_EXIT=%ERRORLEVEL%"\r\n'
        # Wave 1z2m8: subcommands exit 1 or 2 for ordinary results, so only a failed
        # python3 probe shows the diagnose hint. Flat lines with string compares: a
        # parenthesised block would expand %ERRORLEVEL% before the probe ran, and
        # `if errorlevel 1` misses the negative NTSTATUS of a Python that cannot load.
        'if "%WF_EXIT%"=="0" exit /b 0\r\n'
        '"%WF_PYTHON3%" -c "import sys" >nul 2>nul\r\n'
        'if "%ERRORLEVEL%"=="0" exit /b %WF_EXIT%\r\n'
        'echo Wavefoundry: python3 could not start. Diagnose this workstation: 1>&2\r\n'
        'echo powershell -NoProfile -File "%REPO_ROOT%\\.wavefoundry\\framework\\scripts\\diagnose_python.ps1" 1>&2\r\n'
        'exit /b %WF_EXIT%\r\n'
        ':python_missing\r\n'
        'echo Wavefoundry: required python3 command was not found on PATH. Setup was not started. 1>&2\r\n'
        'echo Candidate python command paths below are discovery only, not verified interpreters: 1>&2\r\n'
        'if not defined WF_WHERE goto python_hint_on_path\r\n'
        '"%WF_WHERE%" $PATH:python.exe 1>&2 2>nul\r\n'
        'goto python_diagnose\r\n'
        ':python_hint_on_path\r\n'
        'for %%I in (python.exe) do if not "%%~$PATH:I"=="" echo "%%~$PATH:I" 1>&2\r\n'
        ':python_diagnose\r\n'
        'echo Run bounded diagnosis without Python or MCP: 1>&2\r\n'
        'echo powershell -NoProfile -File "%REPO_ROOT%\\.wavefoundry\\framework\\scripts\\diagnose_python.ps1" 1>&2\r\n'
        'echo If policy blocks diagnosis, give IT the command/path/error; do not bypass policy or reseed this checkout. 1>&2\r\n'
        'exit /b 2\r\n'
        ':root_invalid\r\n'
        'echo Wavefoundry: cannot establish the launcher project directory. Setup was not started. Use the launcher inside the intended project. 1>&2\r\n'
        'exit /b 2\r\n'
    )

    write_text(bin_dir / "wf", wf_src, executable=True, root=repo_root)
    write_text(bin_dir / "wf.cmd", wf_cmd_src, root=repo_root)

    # Hard cutover: remove the nine retired wrappers' committed files + older stale launchers.
    for stale in (
        *_RETIRED_BIN_WRAPPERS,
        "upgrade-wavefoundry.bat",
        "wave_dashboard",
        "register-codex-mcp",
        "wave-id",
        "register-antigravity-mcp",
    ):
        stale_path = bin_dir / stale
        remove_files([stale_path], root=repo_root)


def remove_git_hooks(repo_root: Path) -> None:
    """Remove any previously-rendered ``.wavefoundry/git-hooks/*`` reindex hooks (wave 1p88t).

    Git hooks were dropped — the in-session staleness monitor refreshes VCS-driven index staleness —
    so a re-render cleans up the cutover for repos that received the old opt-in hooks.
    """
    hooks_dir = repo_root / ".wavefoundry" / "git-hooks"
    remove_files([hooks_dir / n for n in ("post-commit", "post-merge", "post-rewrite", "post-checkout")], root=repo_root)
    try:
        if hooks_dir.is_dir() and not any(hooks_dir.iterdir()):
            hooks_dir.rmdir()
    except OSError:
        pass


def render_windsurf_hooks(repo_root: Path) -> None:
    config = {
        "hooks": {
            "pre_write_code": [
                {"command": launcher_command(".windsurf/hooks/seed-protect", fail_closed=True), "working_directory": ".", "show_output": True}
            ],
            "post_write_code": [
                {"command": launcher_command(".windsurf/hooks/docs-lint"), "working_directory": ".", "show_output": True}
            ],
        }
    }
    write_text(repo_root / ".windsurf" / "hooks.json", json.dumps(config, indent=2) + "\n", root=repo_root)


def render_aiignore(repo_root: Path) -> None:
    """Keep ``.aiignore`` focused on local index artifacts.

    Framework seed prompts are intentionally **not** listed: hosts that honor
    ``.aiignore`` would block reads; canonical seeds should stay readable. Seed
    edits use ``seed_edit_allowed`` and platform hooks where installed.
    """
    aiignore = repo_root / ".aiignore"
    index_block = [
        "# Wavefoundry semantic index (binary and per-machine — not project source)",
        ".wavefoundry/index/",
        ".wavefoundry/framework/index/",
        "",
        "# Wavefoundry runtime lock files (host-local process/test locks — not project source)",
        ".wavefoundry/*.lock",
        ".wavefoundry/framework/*.lock",
    ]
    lines: list[str] = []
    disk = ""
    if aiignore.exists():
        disk = read_repo_text(repo_root, aiignore, translate_newlines=False)
        for line in line_endings.to_lf(disk).splitlines():
            if ".wavefoundry/framework/seeds/*.prompt.md" in line:
                continue
            if "Protect seed prompts" in line:
                continue
            if "Protect wave seed prompts" in line:
                continue
            if "Junie to edit seed prompts" in line:
                continue
            if "Junie reads or writes" in line:
                continue
            if "explicitly updating the seed pack" in line:
                continue
            lines.append(line)

    def _is_index_meta_line(line: str) -> bool:
        s = line.strip()
        return s in (
            ".wavefoundry/index/",
            ".wavefoundry/framework/index/",
            ".wavefoundry/*.lock",
            ".wavefoundry/framework/*.lock",
        ) or s.startswith("# Wavefoundry semantic index") or s.startswith(
            "# Wavefoundry runtime lock files"
        )

    rest = [ln for ln in lines if not _is_index_meta_line(ln)]
    # 1u8o2: the filter above drops the index block's non-blank members but recognizes
    # neither the block's interior blank line nor the separator this function itself
    # appends; both land at the FRONT of ``rest`` and previously accumulated forever
    # (plus two blanks per render). Strip the leading blank run: it holds exactly the
    # block-adjacent separators plus any accumulated debris (which self-heals here in
    # one render), while intentional blank lines INSIDE project-owned content are never
    # at the head and are preserved. Residual, accepted: an intentional blank run at the
    # very head of the project-owned region is indistinguishable from debris and
    # collapses to the single canonical separator re-added below.
    while rest and rest[0] == "":
        rest.pop(0)
    while rest and rest[-1] == "":
        rest.pop()
    lines_out = list(index_block)
    if rest:
        lines_out.append("")
        lines_out.extend(rest)
    new_lf = "\n".join(lines_out).rstrip() + "\n"  # wave 244in (244fj)
    if new_lf != line_endings.to_lf(disk):
        write_text(aiignore, line_endings.merge(disk, new_lf), root=repo_root)


_GITIGNORE_BEGIN = "# >>> wavefoundry runtime (managed by render_platform_surfaces.py — edits here are overwritten) >>>"
_GITIGNORE_END = "# <<< wavefoundry runtime <<<"
# The canonical Wavefoundry runtime ignore block (single source: seed-050). Every entry is
# host-local / per-machine / regenerable and must never be committed.
_GITIGNORE_BLOCK = [
    "# Wavefoundry runtime state files (host-local — never commit)",
    ".wavefoundry/dashboard-server.json",
    ".wavefoundry/upgrade-in-progress.json",
    ".wavefoundry/guard-overrides.json",
    "",
    "# Wavefoundry runtime lock files (host-local process/test locks — never commit)",
    ".wavefoundry/**/*.lock",
    ".wavefoundry/locks/",
    "",
    "# Wavefoundry runtime logs (upgrade, index build, dashboard)",
    ".wavefoundry/logs/",
    "",
    "# Wavefoundry semantic index (binary + per-machine — never commit)",
    ".wavefoundry/index/",
    ".wavefoundry/framework/index/",
    "",
    "# Wavefoundry runtime caches, including the Python bytecode cache (per-machine; never commit)",
    ".wavefoundry/cache/",
    "",
    "# Wavefoundry disposable work (local review aids and scratch — never commit)",
    ".wavefoundry/work/",
    "",
    "# Wavefoundry upgrade recovery assets (generated locally — never commit)",
    ".wavefoundry/upgrade-assets/",
    ".wavefoundry/framework.rollback-*/",
    ".wavefoundry/framework/BRIDGE-ROLLBACK.json",
    "",
    "# Wavefoundry framework pack archives (tracked source lives under .wavefoundry/framework/; do not commit zip drops)",
    "/wavefoundry-*.zip",
]
_GITIGNORE_MANAGED_LINES = frozenset(line.strip() for line in _GITIGNORE_BLOCK if line.strip())
# Previous managed comment lines (wave 22r99): dropped as loose copies on render so
# an existing install ends with exactly one current comment. Never part of
# ``_GITIGNORE_BLOCK``, whose pattern lines also feed the tracked-runtime census.
_GITIGNORE_LEGACY_LINES = frozenset({
    "# Wavefoundry disposable wave work (local review aids and scratch — never commit)",
})


def _run_tree_kill(cmd, **kwargs):
    """Run ``cmd`` so a timeout ends its whole process tree (wave 1z8ox).

    The helper is resolved at call time: an upgrade runner may have an older
    ``subprocess_util`` loaded that lacks ``run_with_tree_kill``, so fall back
    to ``isolated_run``.
    """
    run = getattr(subprocess_util, "run_with_tree_kill", None) or subprocess_util.isolated_run
    return run(cmd, **kwargs)


def tracked_runtime_diagnostics(repo_root: Path) -> list[dict]:
    """Read-only Git census against canonical runtime rules, not project ignores.

    Git handles directory patterns, **, index entries and linked worktrees.
    NUL records preserve unusual filenames. Prefix rebasing confines a nested
    configured project to its own runtime paths inside the containing Git repo.
    Inspection failures are advisory, never an assertion that tracking is clean.
    """
    def unavailable(reason: str) -> list[dict]:
        return [{"channel": "tracked-runtime-inspection", "file": ".gitignore",
                 "detail": "Tracked runtime inspection unavailable (" + reason
                 + "); no Git tracking was changed. Retry wf render-surfaces after resolving Git access."}]

    env = os.environ.copy()
    # The explicitly configured root owns this inspection, not ambient Git
    # overrides inherited from a host or hook working on a different index.
    for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR"):
        env.pop(key, None)
    env.update({"GIT_OPTIONAL_LOCKS": "0", "LC_ALL": "C"})

    def git(*args: str):
        return _run_tree_kill(
            ["git", "-C", str(repo_root), *args],
            capture_output=True, text=False, timeout=5, check=False, env=env,
        )

    try:
        prefix_result = git("rev-parse", "--show-prefix")
        if prefix_result.returncode:
            if b"not a git repository" in prefix_result.stderr.lower():
                return []
            return unavailable("Git repository discovery failed")
        prefix = os.fsdecode(prefix_result.stdout.removesuffix(b"\n"))
        # Prefix is literal filesystem text; only the canonical suffix is a glob.
        prefix = "".join("\\" + c if c in "\\*?[]" else c for c in prefix)
        exclusions = ["--exclude=/" + prefix + line.lstrip("/")
                      for line in _GITIGNORE_BLOCK if line and not line.startswith("#")]
        result = git("ls-files", "--cached", "--ignored", "-z", *exclusions, "--", ".")
        if result.returncode:
            return unavailable("Git tracked-file census failed")
    except subprocess.TimeoutExpired:
        return unavailable("Git inspection timed out")
    except OSError as exc:
        return unavailable(type(exc).__name__)
    paths = sorted({os.fsdecode(path) for path in result.stdout.split(b"\0") if path})
    warnings = [{"channel": "tracked-runtime", "file": path,
                 "detail": "Runtime file remains tracked: " + json.dumps(path, ensure_ascii=True)
                 + ". Ignore rules do not untrack files. Review this path; with operator approval, "
                 "use git rm --cached -- <path> to stop tracking while keeping the local file."}
                for path in paths[:50]]
    if len(paths) > 50:
        warnings.append({"channel": "tracked-runtime", "file": ".gitignore",
                         "omitted_count": len(paths) - 50,
                         "detail": f"{len(paths) - 50} additional tracked runtime paths omitted from display."})
    return warnings


def render_gitignore_block(repo_root: Path) -> None:
    """Ensure the canonical Wavefoundry runtime ignore block is present in ``.gitignore``.

    Programmatic + idempotent (the same idea as :func:`render_aiignore`, with sentinel markers): the
    framework-managed block is delimited by ``_GITIGNORE_BEGIN``/``_GITIGNORE_END``; on every render
    the region between the markers is rewritten while ALL operator-authored lines are preserved
    verbatim. Loose managed patterns fold into the block unless an adjacent operator comment
    describes the exact pattern. In that case the operator's copy stays beside the comment.
    Creates ``.gitignore`` when absent.

    This is the AUTHORITATIVE writer for the runtime block — it runs on every ``wf setup`` /
    ``wf render-surfaces`` / upgrade (``main`` calls it unconditionally), so the block is enforced and
    SELF-HEALS existing repos. The previous contract was agent-prose only (seed-050/seed-160), which
    silently failed when a repo was not a git repo at install time and upgrade never backfilled it."""
    gitignore = repo_root / ".gitignore"
    existing: list[str] = []
    disk = ""
    if gitignore.exists():
        disk = read_repo_text(repo_root, gitignore, translate_newlines=False)
        existing = line_endings.to_lf(disk).splitlines()

    preserved: list[str] = []
    in_block = False
    last_custom_comment = None
    for index, line in enumerate(existing):
        stripped = line.strip()
        if stripped == _GITIGNORE_BEGIN:
            in_block = True
            continue
        if in_block:
            if stripped == _GITIGNORE_END:
                in_block = False
            continue
        if stripped in _GITIGNORE_MANAGED_LINES or stripped in _GITIGNORE_LEGACY_LINES:
            if last_custom_comment != index - 1 or line != stripped or stripped.startswith("#"):
                continue
        elif line.startswith("#"):
            last_custom_comment = index
        preserved.append(line)
    while preserved and preserved[-1] == "":
        preserved.pop()

    managed = [_GITIGNORE_BEGIN, *_GITIGNORE_BLOCK, _GITIGNORE_END]
    out = list(preserved)
    if out:
        out.append("")
    out.extend(managed)
    new_lf = "\n".join(out).rstrip() + "\n"  # wave 244in (244fj)
    if new_lf != line_endings.to_lf(disk):
        write_text(gitignore, line_endings.merge(disk, new_lf), root=repo_root)


_GITATTRIBUTES_BEGIN = "# >>> wavefoundry line-endings (managed by render_platform_surfaces.py — edits here are overwritten) >>>"
_GITATTRIBUTES_END = "# <<< wavefoundry line-endings <<<"
# Wave 1p9hm: line-ending pins for Wavefoundry-RENDERED files, propagated to every target repo (the
# 1p7pn .gitattributes previously existed only in the self-host repo). Deliberately NARROW — scoped to
# framework paths, NOT the self-host's broad `* text=auto` / `*.py eol=lf` / global `*.cmd`, which
# would override a consuming repo's own line-ending policy. git-for-Windows `autocrlf=true` would
# otherwise rewrite the LF `#!/usr/bin/env` shebang in `.wavefoundry/bin/wf` and the rendered hook
# bodies to CRLF on checkout, breaking the POSIX/WSL2 launcher fallback (the 1p7pn L-1 failure class).
_GITATTRIBUTES_BLOCK = [
    "# Shebang-bearing Wavefoundry launchers / hook bodies — always LF (autocrlf must not add CRLF).",
    ".wavefoundry/bin/* text eol=lf",
    ".claude/hooks/* text eol=lf",
    ".cursor/hooks/* text eol=lf",
    ".github/hooks/* text eol=lf",
    ".windsurf/hooks/* text eol=lf",
    "",
    "# Windows batch shim needs CRLF (cmd.exe). Listed AFTER the eol=lf line so this more-specific",
    "# rule wins for wf.cmd (gitattributes precedence is last-match, not specificity).",
    ".wavefoundry/bin/*.cmd text eol=crlf",
]
_GITATTRIBUTES_MANAGED_LINES = frozenset(line.strip() for line in _GITATTRIBUTES_BLOCK if line.strip())

# Documentation defaults precede project rules; unlike launcher pins, they must
# not adopt loose copies or override explicit project exceptions (wave 20dkl).
_DOC_GITATTRIBUTES_BEGIN = "# >>> wavefoundry docs line-endings (managed defaults) >>>"
_DOC_GITATTRIBUTES_END = "# <<< wavefoundry docs line-endings <<<"
_DOC_GITATTRIBUTES_BLOCK = [
    "# LF checkout defaults; project rules below may override these attributes.",
    "docs/**/*.md text eol=lf",
    "docs/**/*.json* text eol=lf",
    "# Packaged framework text checks out as LF. Keep compressed and vendored bytes verbatim.",
    ".wavefoundry/framework/** text=auto eol=lf",
    ".wavefoundry/framework/**/*.gz -text !eol",
    ".wavefoundry/framework/dashboard/vendor/** -text !eol",
]


def render_gitattributes_block(repo_root: Path) -> None:
    """Ensure the Wavefoundry line-ending block is present in ``.gitattributes`` (wave 1p9hm).

    Same idempotent, marker-delimited, operator-preserving contract as :func:`render_gitignore_block`:
    the existing launcher region and the leading docs-default region are rewritten on every
    render while operator-authored rules retain their relative order; only loose launcher pins
    are folded into their region. Loose docs rules remain project-owned. Creates the file when absent.

    Malformed docs-default regions are refused before writing attributes, so an unbounded region
    cannot consume project rules. The separate leading docs-default region leaves
    later project exceptions authoritative; the trailing launcher region retains its existing
    precedence. Runs on every ``wf setup`` /
    ``wf render-surfaces`` / upgrade so consuming repos self-heal (the 1p7pn policy was never
    propagated to targets before this wave)."""
    gitattributes = repo_root / ".gitattributes"
    existing: list[str] = []
    disk = ""
    if gitattributes.exists():
        disk = read_repo_text(repo_root, gitattributes, translate_newlines=False)
        existing = line_endings.to_lf(disk).splitlines()

    preserved: list[str] = []
    block_ends = {
        _GITATTRIBUTES_BEGIN: _GITATTRIBUTES_END,
        _DOC_GITATTRIBUTES_BEGIN: _DOC_GITATTRIBUTES_END,
    }
    in_block = None
    for line in existing:
        stripped = line.strip()
        if stripped in block_ends:
            if in_block and (
                stripped == _DOC_GITATTRIBUTES_BEGIN or in_block == _DOC_GITATTRIBUTES_END
            ):
                raise RuntimeError(".gitattributes: malformed managed docs line-endings region (nested marker)")
            in_block = block_ends[stripped]
            continue
        if stripped == _DOC_GITATTRIBUTES_END and in_block != _DOC_GITATTRIBUTES_END:
            raise RuntimeError(".gitattributes: malformed managed docs line-endings region (unmatched end marker)")
        if in_block:
            if stripped == in_block:
                in_block = None
            continue
        # Fold loose copies of our managed pins into the block so we never duplicate; everything else
        # is operator content — keep it verbatim.
        if stripped in _GITATTRIBUTES_MANAGED_LINES:
            continue
        preserved.append(line)
    if in_block == _DOC_GITATTRIBUTES_END:
        raise RuntimeError(".gitattributes: malformed managed docs line-endings region (unterminated marker)")
    while preserved and preserved[-1] == "":
        preserved.pop()

    managed = [_GITATTRIBUTES_BEGIN, *_GITATTRIBUTES_BLOCK, _GITATTRIBUTES_END]
    out = [_DOC_GITATTRIBUTES_BEGIN, *_DOC_GITATTRIBUTES_BLOCK, _DOC_GITATTRIBUTES_END]
    out.extend(preserved)
    out.append("")
    out.extend(managed)
    new_lf = "\n".join(out).rstrip() + "\n"  # wave 244in (244fj)
    if new_lf != line_endings.to_lf(disk):
        write_text(gitattributes, line_endings.merge(disk, new_lf), root=repo_root)


# Wave 1p6lp: render_upgrade_skill retired. The upgrade skill is a registry
# entry (wf-upgrade) rendered cross-host by render_agent_surfaces.render_skills;
# the old flat .claude/skills/upgrade-wave.md is stale-cleaned by that pass.


def render_platform_entrypoints(repo_root: Path, platform: str) -> None:
    if platform == "claude":
        remove_files(
            [
                repo_root / ".claude" / "hooks" / "common.sh",
                repo_root / ".claude" / "hooks" / "pre-edit",
                repo_root / ".claude" / "hooks" / "pre-edit.sh",
                repo_root / ".claude" / "hooks" / "pre-edit.cmd",
                repo_root / ".claude" / "hooks" / "post-edit",
                repo_root / ".claude" / "hooks" / "post-edit.sh",
                repo_root / ".claude" / "hooks" / "post-edit.cmd",
                repo_root / ".claude" / "hooks" / "pycache-cleanup",
                repo_root / ".claude" / "hooks" / "pycache-cleanup.py",
                repo_root / ".claude" / "hooks" / "pycache-cleanup.sh",
                repo_root / ".claude" / "hooks" / "pycache-cleanup.cmd",
                repo_root / ".claude" / "hooks" / "simulate-hooks",
                repo_root / ".claude" / "hooks" / "simulate-hooks.sh",
                repo_root / ".claude" / "hooks" / "simulate-hooks.cmd",
            ], root=repo_root
        )
        write_hook_bundle(repo_root / ".claude" / "hooks" / "pre-edit", claude_pre_edit_source(), root=repo_root)
        write_hook_bundle(repo_root / ".claude" / "hooks" / "post-edit", claude_post_edit_source(), root=repo_root)
        write_hook_bundle(repo_root / ".claude" / "hooks" / "simulate-hooks", claude_simulate_hooks_source(), root=repo_root)
        write_hook_bundle(repo_root / ".claude" / "hooks" / "session-capture", claude_stop_source(), root=repo_root)
        write_hook_bundle(repo_root / ".claude" / "hooks" / "wf-session-start", claude_session_start_source(), root=repo_root)
        write_hook_bundle(repo_root / ".claude" / "hooks" / "honest-account", claude_honest_account_source(), root=repo_root)
        write_hook_bundle(
            repo_root / ".claude" / "hooks" / "wf-modernization-briefing",
            claude_modernization_briefing_source(), root=repo_root,
        )
        write_hook_bundle(
            repo_root / ".claude" / "hooks" / "context-efficiency-project",
            claude_context_efficiency_source(),
            root=repo_root,
        )
        render_claude_settings(repo_root)
        render_mcp_json(repo_root)
    elif platform == "cursor":
        remove_files(
            [
                repo_root / ".cursor" / "hooks" / "after-file-edit",
                repo_root / ".cursor" / "hooks" / "after-file-edit.sh",
                repo_root / ".cursor" / "hooks" / "after-file-edit.cmd",
                repo_root / ".cursor" / "hooks" / "seed-warn",
                repo_root / ".cursor" / "hooks" / "seed-warn.sh",
                repo_root / ".cursor" / "hooks" / "seed-warn.cmd",
                repo_root / ".cursor" / "hooks" / "framework-plan-warn",
                repo_root / ".cursor" / "hooks" / "framework-plan-warn.sh",
                repo_root / ".cursor" / "hooks" / "framework-plan-warn.cmd",
                repo_root / ".cursor" / "hooks" / "docs-lint",
                repo_root / ".cursor" / "hooks" / "docs-lint.sh",
                repo_root / ".cursor" / "hooks" / "docs-lint.cmd",
                repo_root / ".cursor" / "hooks" / "reformat.sh",
                repo_root / ".cursor" / "hooks" / "reformat.py",
                repo_root / ".cursor" / "hooks" / "reformat.cmd",
            ], root=repo_root
        )
        write_hook_bundle(repo_root / ".cursor" / "hooks" / "after-file-edit", cursor_after_file_edit_source(), root=repo_root)
        write_hook_bundle(repo_root / ".cursor" / "hooks" / "seed-warn", cursor_seed_warn_source(), root=repo_root)
        write_hook_bundle(repo_root / ".cursor" / "hooks" / "framework-plan-warn", cursor_framework_warn_source(), root=repo_root)
        write_hook_bundle(repo_root / ".cursor" / "hooks" / "docs-lint", cursor_docs_lint_source(), root=repo_root)
        render_cursor_hooks(repo_root)
        render_cursor_mcp_json(repo_root)
    elif platform == "copilot":
        remove_files(
            [
                repo_root / ".github" / "hooks" / "pre-tool-use",
                repo_root / ".github" / "hooks" / "pre-tool-use.sh",
                repo_root / ".github" / "hooks" / "pre-tool-use.cmd",
                repo_root / ".github" / "hooks" / "post-tool-use",
                repo_root / ".github" / "hooks" / "post-tool-use.sh",
                repo_root / ".github" / "hooks" / "post-tool-use.cmd",
            ], root=repo_root
        )
        write_hook_bundle(repo_root / ".github" / "hooks" / "pre-tool-use", copilot_pre_tool_use_source(), root=repo_root)
        write_hook_bundle(repo_root / ".github" / "hooks" / "post-tool-use", copilot_post_tool_use_source(), root=repo_root)
        render_copilot_hooks(repo_root)
    elif platform == "windsurf":
        write_hook_bundle(repo_root / ".windsurf" / "hooks" / "seed-protect", windsurf_seed_protect_source(), root=repo_root)
        write_hook_bundle(repo_root / ".windsurf" / "hooks" / "docs-lint", windsurf_docs_lint_source(), root=repo_root)
        render_windsurf_hooks(repo_root)
    elif platform == "junie":
        render_aiignore(repo_root)
        render_junie_mcp_json(repo_root)
    elif platform == "antigravity":
        render_antigravity_mcp_json(repo_root)
    elif platform == "codex":
        render_codex_mcp_config(repo_root)
        render_codex_hooks(repo_root)


# Change 22r96: the fixed prefix of the one partial-delivery summary line.
PARTIAL_SKILL_DELIVERY_PREFIX = "render_platform_surfaces: PARTIAL SKILL DELIVERY - "


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Render repo-local hook/config surfaces from the wave framework.")
    parser.add_argument("--repo-root", default="", help="Override the repository root.")
    parser.add_argument("--fresh-install", action="store_true", help="Skip historical cleanup in a fresh project.")
    parser.add_argument("--platform", action="append", choices=("claude", "codex", "cursor", "copilot", "junie", "windsurf", "antigravity"))
    parser.add_argument("--manifest", default="", help="Write a JSON manifest of changed files to this path.")
    parser.add_argument(
        "--include-permissions",
        action="store_true",
        help=(
            "Also render the provenance-tracked MCP permission allowlist into "
            ".claude/settings.json. Upgrade/install orchestration only; the "
            "agent-invocable wf_sync_surfaces render must never pass this "
            "(wave 1u2b0 council P1: agent-reachable renders never widen "
            "permissions)."
        ),
    )
    parser.add_argument(
        "--permissions-only",
        action="store_true",
        help=(
            "Restrict this invocation to the permission allowlist merge and "
            "render no other surface. Does NOT itself enable permissions "
            "rendering: --include-permissions remains the single switch that "
            "does, so the P1 boundary keeps exactly one gate. Used by the "
            "upgrade's new-code permissions backstop, which must not re-render "
            "unrelated surfaces from the --update-index phase."
        ),
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    # Wave 1p8gv: CLI entry — UTF-8 stdout/stderr so non-ASCII prints never raise on a cp1252 console.
    try:
        _scripts_dir = str(Path(__file__).resolve().parent)
        if _scripts_dir not in sys.path:
            sys.path.insert(0, _scripts_dir)
        import cli_stdio
        cli_stdio.configure_utf8_stdio()
    except Exception:
        pass
    args = parse_args(argv or [])
    repo_root = Path(args.repo_root).resolve() if args.repo_root else discover_repo_root()
    # Reject declarations through the shared roster before any render writer.
    import mcp_tool_extensions
    import mcp_tool_roster
    try:
        mcp_tool_roster.all_tool_tiers()
    except mcp_tool_extensions.ExtensionDeclarationError as exc:
        print(f"render_platform_surfaces: ERROR — {exc}", file=sys.stderr)
        return 1
    # Wave 1p88t: self-heal `python3` resolution on every render so the committed configs we are
    # about to write stay spawnable. strict=False — warn (non-fatal) if `python3` still won't resolve,
    # never hard-fail a render. Imported lazily so a missing helper can't break rendering.
    try:
        import venv_bootstrap  # the single venv resolver + python-resolution heal (wave 1p7pl/1p7pm)

        venv_bootstrap.ensure_python_resolves(strict=False)
    except Exception:
        pass
    detected_platforms = detect_platforms(repo_root)
    platforms = set(args.platform or detected_platforms)
    # Wave 1u2b0 permissions-only backstop: render the allowlist merge and
    # NOTHING else, before any other writer runs. Still gated on
    # --include-permissions (the one permissions switch), so this narrows the
    # render scope without adding a second way to widen permissions.
    if args.permissions_only:
        if args.include_permissions:
            # Wave 24buu (24ax3): migrate repository rules and record the
            # verification before the managed render, on every platform.
            migrate_spec_tool_permissions(repo_root)
        if args.include_permissions and "claude" in platforms:
            try:
                render_claude_permissions(repo_root)
            except (RuntimeError, contained_files.ContainedFileRefused) as exc:
                print(f"render_platform_surfaces: ERROR — {exc.strerror if isinstance(exc, OSError) else exc}", file=sys.stderr)
                return 1
        return 0
    from render_agent_surfaces import preflight_agent_surface_paths, render_agent_surfaces

    # Wave 1skt1: containment is an orchestration precondition, not a late
    # writer check.  Validate every platform root and registered/native agent
    # destination before cleanup or the first platform mutation.
    try:
        _preflight_platform_render_paths(repo_root, platforms, detected_platforms)
        preflight_agent_surface_paths(repo_root)
    except RuntimeError as exc:
        print(f"render_platform_surfaces: ERROR — {exc}", file=sys.stderr)
        return 1

    # Wave 1p9pe (renderer-overwrite-safety): copilot-artifact removal keys off whether the REPO
    # has copilot surfaces (detection), never off the invocation's --platform set. An explicit
    # `--platform claude` render on a repo with .github/copilot-instructions.md must not delete
    # the committed .github/hooks/* (that clobber shipped twice before this guard).
    if not args.fresh_install and "copilot" not in detected_platforms:
        remove_copilot_artifacts(repo_root)
    if args.manifest:
        _manifest_start()
    # Wave 200ey (1zyv2): a contained read or write refusal (a link leaving the
    # repository, a special or oversized file) stops the render with a message
    # naming only the repository-relative path and the cause class.
    try:
        # Codex MCP wiring is a baseline connection surface. It must not depend on
        # filesystem detection or an explicit platform selection; direct dispatch
        # remains available for discoverability and focused tests.
        if args.include_permissions:
            # Wave 24buu (24ax3): migrate repository rules, then write the
            # verification receipts, then (below) render the managed rules, so
            # the render sees the new names unheld. Not gated on the Claude
            # platform: a Codex-only project migrates as well.
            migrate_spec_tool_permissions(repo_root)
        render_codex_mcp_config(repo_root)
        render_codex_hooks(repo_root)  # spec 259kb: baseline like the Codex MCP region
        for platform in sorted(platforms - {"codex"}):
            render_platform_entrypoints(repo_root, platform)
        # Wave 1u2b0 (1u2az): permissions rendering is upgrade/install-only:
        # default OFF, gated on the explicit CLI switch that the agent-invocable
        # wf_sync_surfaces path never passes. Runs AFTER render_claude_settings so
        # both merges compose on the same file.
        if args.include_permissions and "claude" in platforms:
            render_claude_permissions(repo_root)
        if args.include_permissions and args.manifest:
            agent_written = render_agent_surfaces(repo_root, upgrade_baselines=True)
        else:
            agent_written = render_agent_surfaces(repo_root)
        render_bin_launchers(repo_root)
        render_gitignore_block(repo_root)  # wave 1p8vj: enforce the runtime ignore block on every render/upgrade (self-heals)
        for warning in tracked_runtime_diagnostics(repo_root):
            print("render_platform_surfaces: WARNING — " + warning["detail"], file=sys.stderr)
        render_gitattributes_block(repo_root)  # wave 1p9hm: propagate the LF line-ending policy to target repos (self-heals)
    except (RuntimeError, contained_files.ContainedFileRefused) as exc:
        detail = exc.strerror if isinstance(exc, OSError) else exc
        print(f"render_platform_surfaces: ERROR — {detail}", file=sys.stderr)
        return 1
    remove_git_hooks(repo_root)  # wave 1p88t: git hooks dropped; clean up any prior renders
    for ds in (() if args.fresh_install else repo_root.rglob(".DS_Store")):
        try:
            ds.unlink()
        except OSError:
            pass
    if not args.manifest:
        # Change 22r96: one summary line for callers that read stderr (setup,
        # the render-surfaces CLI); manifest callers read the structured record.
        withheld = [c["name"] for c in getattr(agent_written, "skill_collisions", []) or []
                    if isinstance(c, dict) and isinstance(c.get("name"), str)]
        if getattr(agent_written, "partial", False) and withheld:
            print(PARTIAL_SKILL_DELIVERY_PREFIX + ", ".join(withheld)
                  + " withheld; rename each downstream skill declaration and rerun rendering.",
                  file=sys.stderr)
    if args.manifest:
        # render_agent_surfaces already returns changed-only paths (its writers
        # compare before writing); merge with this module's chokepoint records.
        written: list[str] = []
        for entry in [*(_MANIFEST_WRITTEN or []), *agent_written]:
            candidate = Path(entry)
            if not candidate.is_absolute():
                candidate = repo_root / candidate
            try:
                rel = str(candidate.resolve().relative_to(repo_root.resolve()))
            except ValueError:
                continue
            written.append(rel.replace("\\", "/"))
        manifest_path = Path(args.manifest)
        ensure_parent(manifest_path)
        manifest_path.write_text(
            json.dumps({"written": sorted(dict.fromkeys(written)),
                        "partial_skill_delivery": getattr(agent_written, "partial", None),
                        "skill_collisions": getattr(agent_written, "skill_collisions", [])}, indent=1),
            encoding="utf-8",
            newline="\n",  # generated: LF on every platform (wave 244in, change 244fj)
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
