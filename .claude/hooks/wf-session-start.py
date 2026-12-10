#!/usr/bin/env python3
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import os
import time
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
_SCRIPTS = _ROOT / ".wavefoundry" / "framework" / "scripts"
DEADLINE = time.monotonic() + 15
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
    body = _SCRIPTS / "honest_account_hook.py"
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
        child.wait(timeout=min(5, remaining))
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
