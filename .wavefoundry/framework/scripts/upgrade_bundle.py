#!/usr/bin/env python3
"""Run the protocol bridge and selected feature upgrade from one release zipapp."""

from __future__ import annotations

# Change 1zyv1: no bytecode beside the sources. This file also runs as a member of the
# release upgrade zipapp and as a standalone copied bridge, where ``bytecode_cache`` is not
# importable, so it only disables writes, before any other import, and never caches.
import sys

sys.dont_write_bytecode = True

import argparse
import json
import os
import subprocess
import sys
import zipfile
import tempfile
import hashlib
import shutil
from pathlib import Path, PurePosixPath, PureWindowsPath

if __package__:
    from . import embedded_model_bundle as envelope
    from . import upgrade_bridge_bootstrap, subprocess_util
else:
    import embedded_model_bundle as envelope
    import upgrade_bridge_bootstrap
    import subprocess_util


PAYLOAD_PREFIX = "upgrade/payload/"
SELECTION_SUFFIX = ".json"
OUTPUT_LIMIT = 16 * 1024
RENDER_RECOVERY = "WF_RENDER_RECOVERY="
SUMMARY = "WAVE_UPGRADE_SUMMARY_JSON:"
FEATURE_MEMBER_PREFIX = ".wavefoundry/"
FEATURE_ROOT_MEMBERS = {"install-wavefoundry.md"}


def _safe_artifact_basename(name: object) -> bool:
    if not isinstance(name, str) or not name or name in {".", ".."}:
        return False
    return PurePosixPath(name).name == name and PureWindowsPath(name).name == name


def _safe_payload_name(name: str, prefix: str = PAYLOAD_PREFIX) -> bool:
    leaf = PurePosixPath(name).name
    return name == prefix + leaf and _safe_artifact_basename(leaf)


def _materializer(bundle: Path):
    def materialize(destination: Path) -> Path:
        try:
            with zipfile.ZipFile(bundle, "r") as archive:
                names = [info.filename for info in archive.infolist()]
                if "upgrade/runner.py" in names:
                    prefix = PAYLOAD_PREFIX
                    allowed_runner = {
                        "__main__.py", "upgrade/__init__.py", "upgrade/runner.py",
                        "upgrade/upgrade_bridge_bootstrap.py", "upgrade/subprocess_util.py",
                        "upgrade/embedded_model_bundle.py", "upgrade/fresh_install.py", "upgrade/contained_files.py",
                    }
                else:
                    prefix = "payload/"
                    allowed_runner = {"__main__.py", "upgrade_bridge_bootstrap.py", "subprocess_util.py"}
                    if "embedded_model_bundle.py" in names:
                        allowed_runner.add("embedded_model_bundle.py")
                allowed_feature = {
                    name
                    for name in names
                    if name.startswith(FEATURE_MEMBER_PREFIX)
                    or name in FEATURE_ROOT_MEMBERS
                }
                declaration = envelope.inspect(archive)
                model_members = {prefix + "models.json", declaration["member"]} if declaration else set()
                allowed_payload = {
                    name for name in names if name.startswith(prefix)
                }
                if len(names) != len(set(names)) or set(names) != (
                    allowed_runner | allowed_feature | allowed_payload
                ):
                    raise upgrade_bridge_bootstrap.BridgeError(
                        "upgrade_protocol_invalid: bundle contains an unexpected member"
                    )
                payload = [name for name in names if name.startswith(prefix) and name not in model_members]
                if (
                    not payload
                    or len(payload) != len(set(payload))
                    or any(not _safe_payload_name(name, prefix) for name in payload)
                ):
                    raise upgrade_bridge_bootstrap.BridgeError(
                        "upgrade_protocol_invalid: bundle payload paths are malformed"
                    )
                selections = [name for name in payload if name.endswith(SELECTION_SUFFIX)]
                if len(selections) != 1:
                    raise upgrade_bridge_bootstrap.BridgeError(
                        "upgrade_protocol_invalid: bundle must contain one selection"
                    )
                selection = json.loads(archive.read(selections[0]).decode("utf-8"))
                if not isinstance(selection, dict):
                    raise upgrade_bridge_bootstrap.BridgeError(
                        "upgrade_protocol_invalid: bundle selection must be an object"
                    )
                bridge_name = selection.get("bridge_archive")
                feature_name = selection.get("feature_archive")
                if not all(
                    _safe_artifact_basename(value)
                    for value in (bridge_name, feature_name)
                ):
                    raise upgrade_bridge_bootstrap.BridgeError(
                        "upgrade_protocol_invalid: selected artifact names are not local basenames"
                    )
                expected = {
                    selections[0],
                    prefix + str(bridge_name),
                    prefix + str(feature_name),
                }
                if set(payload) != expected:
                    raise upgrade_bridge_bootstrap.BridgeError(
                        "upgrade_protocol_invalid: bundle payload does not match selection"
                    )
                for name in sorted(expected):
                    target = destination / PurePosixPath(name).name
                    with target.open("xb") as output:
                        envelope.copy_member(archive, archive.getinfo(name), output, limit=envelope.MAX_BUNDLE_BYTES)
                return destination / PurePosixPath(selections[0]).name
        except (OSError, UnicodeError, ValueError, zipfile.BadZipFile) as exc:
            if isinstance(exc, upgrade_bridge_bootstrap.BridgeError):
                raise
            raise upgrade_bridge_bootstrap.BridgeError(
                f"upgrade_protocol_invalid: bundle is unreadable: {exc}"
            ) from exc

    return materialize


def _bounded(text: str) -> str:
    if len(text) <= OUTPUT_LIMIT:
        return text
    return "…[truncated]…\n" + text[-OUTPUT_LIMIT:]


def _without_stage(text: str, stage: Path) -> str:
    # A setup failure can recommend a launcher inside the deleted runner.
    # Replacing the path alone would still advertise an unusable command.
    lines = []
    for line in text.splitlines(keepends=True):
        if stage.name in line:
            if "tool venv is not set up" in line:
                lines.append("The Wavefoundry tool venv is not set up.\n")
            else:
                lines.append("Omitted a diagnostic referring to the temporary runner.\n")
        else:
            lines.append(line)
    return "".join(lines)


def _summary(stdout: str) -> dict:
    for line in reversed(stdout.splitlines()):
        if line.startswith(SUMMARY):
            try:
                value = json.loads(line[len(SUMMARY):])
            except (ValueError, RecursionError):
                return {}
            return value if isinstance(value, dict) else {}
    return {}


def _feature_state(root: Path, returncode: int, stdout: str = "") -> tuple[str, dict]:
    checkpoint = root / ".wavefoundry" / "upgrade-in-progress.json"
    state: dict = {}
    try:
        parsed = json.loads(checkpoint.read_text(encoding="utf-8"))
        if isinstance(parsed, dict):
            state = {
                key: parsed[key]
                for key in (
                    "from_version",
                    "to_version",
                    "current_phase",
                    "failed_phase",
                    "started_at",
                )
                if key in parsed
            }
    except (OSError, ValueError, RecursionError):
        pass
    if returncode == 0:
        if not os.path.lexists(checkpoint) and _summary(stdout).get("cleanup_complete") is True:
            return "cleanup_complete", state
        return "primary_phase_complete", state
    if returncode == 4 and state.get("failed_phase") != "surface_rendering":
        return "awaiting_memory_validation", state
    failed = str(state.get("failed_phase") or "").strip()
    return (f"failed:{failed}" if failed else "failed"), state


def _blocked(reason: str) -> dict:
    return {"kind": "upgrade_recovery_unavailable", "instruction": reason + " "
            "Keep hosts stopped and preserve the checkpoint, MANIFEST snapshot and original archive. "
            "Inspect the upgrade status before choosing a continuation."}


def _checkpoint_recovery(root: Path, checkpoint: dict, stderr: str) -> dict:
    """Only publish a continuation that still agrees with durable recovery authority."""
    render = checkpoint.get("failed_phase") == "surface_rendering"
    if render:
        markers = [line[len(RENDER_RECOVERY):] for line in stderr.splitlines()
                   if line.startswith(RENDER_RECOVERY)]
        try:
            decision = json.loads(markers[0]) if len(markers) == 1 else None
        except (ValueError, RecursionError):
            decision = None
        if (not isinstance(decision, dict) or decision.get("failed_phase") != "surface_rendering"
                or not isinstance(decision.get("guidance"), str)):
            return _blocked("The render failure has no valid recovery decision.")
    try:
        # The executable ZIP supplies its own scripts via _add_bundle_scripts_path.
        # Recheck after child exit, including any stricter storage or index handoff.
        from upgrade_wavefoundry import _pending_upgrade, _render_recovery
        pending = _render_recovery(root) if render else _pending_upgrade(root)
    except (ImportError, OSError, ValueError, RuntimeError, TypeError, KeyError):
        return _blocked("The runner could not verify the checkpoint and retained package.")
    if not pending or (render and pending != decision):
        return _blocked("The retained state does not confirm the reported continuation.")
    if pending["code"] == "upgrade_recovery_unavailable":
        return {"kind": pending["code"], "instruction": pending["guidance"]}
    action = pending["action_required"]
    argv = action.get("command_argv")
    runner = root.resolve() / ".wavefoundry/framework/scripts/upgrade_wavefoundry.py"
    if (not isinstance(argv, list) or argv[1:2] != [str(runner)] or not runner.is_file()
            or ("--pack" in argv and "--confirm-hosts-stopped" not in argv)):
        return _blocked("The installed runner or its confirmed continuation is unavailable.")
    return {"kind": "retained_checkpoint", "argv": argv, "command": action["command"],
            "command_shell": action["command_shell"], "instruction": pending["guidance"],
            "pending_upgrade": pending}


def _recovery(root: Path, bridge: dict, feature_state: str, *, checkpoint=None, stderr="") -> dict:
    if feature_state == "awaiting_memory_validation":
        return {"kind": "continue_index_then_cleanup",
                "instruction": "Continue with wf_upgrade(phase='update_index'), then wf_upgrade(phase='cleanup')."}
    if feature_state == "cleanup_complete":
        return {"kind": "reconcile_then_audit",
                "instruction": "Cleanup is complete. Restart attached hosts, complete the editing pass, "
                               "and refresh the index only if edits changed indexed files. Run wf_audit."}
    if feature_state == "primary_phase_complete":
        return {
            "kind": "restart_reconcile_then_cleanup",
            "instruction": (
                "Restart every attached agent/MCP host, complete the "
                "reconciliation/editing pass reported by the upgrade, then call "
                "wf_upgrade(phase='cleanup'). After cleanup succeeds, call "
                "wf_upgrade_status and wf_audit."
            ),
        }
    if (os.path.lexists(root / ".wavefoundry/upgrade-in-progress.json")
            or RENDER_RECOVERY in stderr or feature_state == "failed:surface_rendering"):
        return _checkpoint_recovery(root, checkpoint or {}, stderr)
    if feature_state == "spawn_failed":
        argv = list(bridge["next_argv"])
        return {
            "kind": "retry_feature_runner",
            "argv": argv,
            "command": upgrade_bridge_bootstrap._render_command(argv),
            "instruction": (
                "Keep every attached host stopped, resolve the process-launch failure, "
                "then have the agent execute the exact recovery argv through its ordinary "
                "non-MCP shell; the operator does not copy or type it. Restart every "
                "attached host only after it completes or returns a retained checkpoint."
            ),
        }
    return _blocked("The failed upgrade left no verified checkpoint.")


def _incoming_runner(bundle: Path, root: Path, *, dry_run=False):
    """Run current pack code without swapping a protocol-2 installed framework."""
    root = root.resolve(strict=True)
    if os.path.lexists(root / ".wavefoundry/upgrade-in-progress.json"):
        raise upgrade_bridge_bootstrap.BridgeError("upgrade_in_progress: resume the retained upgrade first")
    retained = None
    stage = Path(tempfile.mkdtemp(prefix="wf-incoming-runner-"))
    try:
        # A preview owns only temporary system storage; no target locks or files.
        if not dry_run:
            from contextlib import ExitStack
            with ExitStack() as locks:
                for relative, offset, style in (
                    (upgrade_bridge_bootstrap.LIFECYCLE_LOCK, upgrade_bridge_bootstrap.LIFECYCLE_OFFSET, "record"),
                    (upgrade_bridge_bootstrap.PUBLICATION_LOCK, 0, "flock"),
                    (upgrade_bridge_bootstrap.DASHBOARD_LOCK, upgrade_bridge_bootstrap.LIFECYCLE_OFFSET, "flock")):
                    locks.enter_context(upgrade_bridge_bootstrap._StrictLock(root / relative, offset, style=style))
                retained = envelope.retain(root, bundle)
            selected = Path(retained["path"])
            expected = retained["sha256"]
        else:
            selected = stage / "preview.zip"
            shutil.copyfile(bundle, selected)
            expected = upgrade_bridge_bootstrap._sha256(selected)
        payload = stage / "payload"
        payload.mkdir()
        selection_path = _materializer(selected)(payload)
        selection = upgrade_bridge_bootstrap._load_selection(selection_path)
        feature = payload / selection["feature_archive"]
        if upgrade_bridge_bootstrap._sha256(feature) != selection["feature_sha256"]:
            raise ValueError("selected feature hash mismatch")
        upgrade_bridge_bootstrap._verify_bridge_archive(payload / selection["bridge_archive"], selection["bridge_sha256"])
        with zipfile.ZipFile(feature) as archive:
            infos = [i for i in archive.infolist() if i.filename.startswith(".wavefoundry/framework/")]
            if sum(i.file_size for i in infos) > envelope.MAX_MEMBER_BYTES:
                raise ValueError("incoming runner exceeds extraction budget")
            for info in infos:
                if not envelope.regular_member(info):
                    raise ValueError("incoming runner contains unsafe member")
                target = stage / info.filename
                target.parent.mkdir(parents=True, exist_ok=True)
                with target.open("xb") as output:
                    envelope.copy_member(archive, info, output, limit=64 * 1024 * 1024)
        argv = [sys.executable, "-B", str(stage / ".wavefoundry/framework/scripts/upgrade_wavefoundry.py"),
                "--root", str(root), "--pack", str(selected), "--expected-pack-sha256", expected, "--yes"]
        if dry_run:
            argv.append("--dry-run")
        return ({"status": "incoming_runner_ready", "source_version": (root / ".wavefoundry/framework/VERSION").read_text().strip(),
                 "source_protocol": 2, "target_version": selection["feature_release_version"], "target_protocol": 2,
                 "rollback": None, "next_argv": argv, "feature_archive": str(selected)}, stage, retained)
    except BaseException:
        shutil.rmtree(stage, ignore_errors=True)
        if retained:
            envelope.cleanup(root, retained)
        raise


def _preview(code: int, stdout: str, stderr: str, stage: Path, bundle: Path) -> dict:
    # The ordinary summary also contains apply-only fields (zip_applied,
    # cleanup_complete and index instructions). Publish only preview evidence.
    summary = _summary(stdout)
    preflight = summary.get("docs_preflight")
    refused = isinstance(preflight, dict) and preflight.get("verdict") == "would_be_refused"
    if code or refused:
        reason = "The document checks would refuse this upgrade." if refused else (
            "Resolve the reported issue before previewing again.")
        instruction = "Preview refused. No upgrade was applied. " + reason
    else:
        instruction = ("Preview only. No upgrade was applied. Review the plan and get approval. "
                       "Before applying, verify the same ZIP against the approved release checksum again.")
    # Keep the actual change plan, omitting the child's standalone execution advice.
    plan = "" if code or refused else stdout.partition("── End Dry Run")[0].partition(SUMMARY)[0]
    plan = plan.replace("preview.zip", bundle.name)
    return {
        "dry_run": True, "feature_state": "preview_refused" if code or refused else "preview",
        "restart_required": False, "checkpoint": {}, "upgrade_log": None,
        "preview_logs": summary.get("preview_logs", []), "docs_preflight": preflight,
        "recovery": {"kind": "preview_refused" if code or refused else "review_preview",
                     "instruction": instruction},
        "stdout": _bounded(_without_stage(plan, stage)), "stderr": _bounded(_without_stage(stderr, stage)),
    }


def _bridge_preflight(root: Path, scripts: Path, feature: Path) -> None:
    # Isolate imports from both the old installation and the zipapp itself.
    check = """import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from upgrade_wavefoundry import check_bridge_preflight
check_bridge_preflight(Path.cwd(), Path(sys.argv[2]))
"""
    result = subprocess_util.isolated_run(
        [subprocess_util.windowless_pythonw() or sys.executable, "-I", "-B", "-c",
         check, str(scripts), str(feature)],
        cwd=str(root), capture_output=True, text=True, encoding="utf-8", errors="replace", check=False,
    )
    if result.returncode:
        reason = result.stderr.strip() if result.returncode == 3 else "Incoming checks could not run."
        raise upgrade_bridge_bootstrap.BridgeError(
            "bridge_preflight_failed: The original framework and project documents are unchanged. "
            "Correct the issue and retry the same verified ZIP.\n" + _bounded(reason)
        )


def run(bundle: Path, root: Path, *, hosts_stopped: bool, dry_run: bool = False) -> tuple[int, dict]:
    if not hosts_stopped:
        raise upgrade_bridge_bootstrap.BridgeError(
            "host_quiescence_required: fully stop dashboard and attached agent/MCP hosts, "
            "then retry with --confirm-hosts-stopped"
        )
    protocol_path = root / ".wavefoundry/framework/UPGRADE-PROTOCOL.json"
    protocol = json.loads(protocol_path.read_text())["upgrade_protocol_version"] if protocol_path.exists() else 1
    declaration = None
    if bundle.is_file():
        with zipfile.ZipFile(bundle) as archive:
            declaration = envelope.inspect(archive)
    retained = None
    runner_stage = None
    if protocol == 2 or dry_run:
        bridge, runner_stage, retained = _incoming_runner(bundle, root, dry_run=dry_run)
    else:
        bridge = upgrade_bridge_bootstrap.install(
            root, None, hosts_stopped=True, materialize=_materializer(bundle),
            preflight=_bridge_preflight)
        if declaration is not None:
            retained = envelope.retain(root, bundle)
            argv = bridge["next_argv"]
            argv[argv.index("--pack") + 1] = retained["path"]
            argv[argv.index("--expected-pack-sha256") + 1] = retained["sha256"]
    child_env = dict(os.environ)
    child_env.pop(envelope.SOURCE_PROOF_ENV, None)
    if retained is not None:
        child_env[envelope.SOURCE_PROOF_ENV] = json.dumps(retained, sort_keys=True)
    payload = {
        "source_version": bridge["source_version"],
        "source_protocol": protocol,
        "target_version": bridge["target_version"],
        "target_protocol": bridge["target_protocol"],
        "bridge_state": bridge["status"],
        "rollback": bridge["rollback"],
    }
    try:
        result = subprocess_util.isolated_run(
            bridge["next_argv"],
            cwd=str(root),
            env=child_env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
    except OSError as exc:
        code, stdout, stderr = 2, "", str(exc)
        payload["feature_exit_code"] = None
    else:
        code, stdout, stderr = result.returncode, result.stdout or "", result.stderr or ""
        payload["feature_exit_code"] = code
    finally:
        if runner_stage is not None:
            shutil.rmtree(runner_stage, ignore_errors=True)
    payload["status"] = "ok" if code == 0 else "action_required"
    if dry_run:
        payload.update(_preview(code, stdout, stderr, runner_stage, bundle))
        if payload["feature_state"] == "preview_refused":
            # The runner also reports a deterministic document refusal as a
            # successful inspection. Keep its exit code separately.
            payload["status"] = "action_required"
            return code or 3, payload
        return code, payload
    if retained is not None:
        checkpoint_path = root / ".wavefoundry/upgrade-in-progress.json"
        try:
            state = json.loads(checkpoint_path.read_text()) if checkpoint_path.exists() else None
        except (OSError, ValueError, RecursionError):
            state = {}  # Unreadable recovery authority never authorizes deletion.
        if state is None and code == 0:
            envelope.cleanup(root, retained)
        elif isinstance(state, dict):
            child_proof = state.get("embedded_source_proof")
            if (isinstance(child_proof, dict) and child_proof.get("path") != retained["path"]
                    and child_proof.get("sha256") == retained["sha256"]):
                try:
                    envelope.validate_retained(root, child_proof)
                except (OSError, ValueError):
                    pass
                else:
                    envelope.cleanup(root, retained)
    feature_state, checkpoint = _feature_state(root, code, stdout)
    if payload["feature_exit_code"] is None:
        feature_state = "spawn_failed"
    if feature_state == "spawn_failed" and runner_stage is not None:
        recovery = _blocked("The incoming runner could not start. Verify the release checksum before retrying.")
    else:
        recovery = _recovery(root, bridge, feature_state, checkpoint=checkpoint, stderr=stderr)
    if code and (os.path.lexists(root / ".wavefoundry/upgrade-in-progress.json")
                 or RENDER_RECOVERY in stderr):
        # Neither raw hook output nor a stale nested summary may compete with
        # the verified continuation after the temporary runner is gone.
        stdout, stderr = "", recovery["instruction"]
    elif code and retained is not None:
        recovery["retained_archive"] = retained["path"]
    if runner_stage is not None:
        stdout = _without_stage(stdout, runner_stage)
        stderr = _without_stage(stderr, runner_stage)
    payload.update({
        "feature_state": feature_state,
        "upgrade_log": str(root / ".wavefoundry/logs/upgrade.log"),
        "restart_required": True,
        "checkpoint": checkpoint,
        "recovery": recovery,
        "stdout": _bounded(stdout),
        "stderr": _bounded(stderr),
    })
    return code, payload


def _add_bundle_scripts_path(bundle: Path) -> None:
    """Resolve framework imports from this zip's own scripts (change 24bn7).

    Entry code such as ``embedded_model_bundle.retain`` imports framework modules
    inside functions (``contained_files``). The zip carries the framework scripts
    under ``.wavefoundry/framework/scripts/``, so that directory is put on
    ``sys.path`` through zipimport at index 1, after the zip's own root entry.
    The runner package uses relative imports for its archive-local helpers. The
    entry is built with ``os.path.join`` from the zip path, which zipimport reads
    the same way on Windows, macOS, Linux and WSL2. A standalone copied bridge is
    not a zip and gets no entry.
    """
    if not zipfile.is_zipfile(bundle):
        return
    entry = os.path.join(str(bundle), ".wavefoundry", "framework", "scripts")
    if entry not in sys.path:
        sys.path.insert(1, entry)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True)
    parser.add_argument("--confirm-hosts-stopped", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    _add_bundle_scripts_path(Path(sys.argv[0]).resolve())
    try:
        code, payload = run(
            Path(sys.argv[0]).resolve(),
            Path(args.root),
            hosts_stopped=args.confirm_hosts_stopped,
            dry_run=args.dry_run,
        )
    except (upgrade_bridge_bootstrap.BridgeError, ValueError, OSError, zipfile.BadZipFile) as exc:
        code = 2
        payload = {
            "status": "error",
            "code": str(exc).split(":", 1)[0],
            "message": str(exc),
            "restart_required": False,
        }
        if args.dry_run:
            payload.update(dry_run=True, feature_state="preview_refused",
                           recovery={"kind": "preview_refused", "instruction": "Preview refused. No upgrade was applied."})
    print(json.dumps(payload, sort_keys=True))
    return code


def dispatch() -> int:
    """Route explicit first-install commands and preserve the upgrade invocation."""
    argv = sys.argv[1:]
    if argv and argv[0] in ("install-preview", "install-apply"):
        from . import fresh_install
        return fresh_install.main(argv)
    return main(argv)


if __name__ == "__main__":
    raise SystemExit(main())
