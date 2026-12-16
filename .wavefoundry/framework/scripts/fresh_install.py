"""Preview and apply a verified Wavefoundry release to a fresh project."""
from __future__ import annotations

import argparse
from datetime import date
import hashlib
import json
import ntpath
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import stat
import sys
import tempfile
import tomllib
import zipfile

if __package__:
    from . import contained_files, subprocess_util

    # Fresh preview runs before extraction. Resolve the same shipped layout and
    # environment policy that setup will use, directly from the verified ZIP.
    scripts = Path(__file__).parent.parent / ".wavefoundry/framework/scripts"
    sys.path.insert(0, str(scripts))
    try:
        import record_paths
        import render_platform_surfaces as renderer
        from venv_bootstrap import tool_venv_base
    finally:
        sys.path.pop(0)
else:
    import contained_files
    import record_paths
    import render_platform_surfaces as renderer
    import subprocess_util
    from venv_bootstrap import tool_venv_base

BOOTSTRAP = "install-wavefoundry.md"
LOG = ".wavefoundry/install-log.md"
TEMPLATE = ".wavefoundry/framework/install/install-log.template.md"
SETUP = ".wavefoundry/framework/scripts/setup_wavefoundry.py"

# These are the host choices of render_platform_surfaces.parse_args.
HOST_CONFIGS = {
    "claude": (".claude/settings.json", ".mcp.json"),
    "codex": (".codex/config.toml", ".codex/hooks.json"),
    "cursor": (".cursor/hooks.json", ".cursor/mcp.json"),
    "copilot": (".github/hooks/hooks.json",),
    "junie": (".junie/mcp/mcp.json", ".aiignore"),
    "windsurf": (".windsurf/hooks.json",),
    "antigravity": (".agents/mcp_config.json",),
    "air": (),
    "warp": (),
}
# These renderers own whole legacy scripts or hook manifests. An existing
# project-authored entry deserves a conflict before any install bytes land.
HOOK_NAMES = {
    "claude": (".claude/hooks", {"common", "pre-edit", "post-edit", "pycache-cleanup",
                                 "simulate-hooks", "wf-session-start",
                                 "wf-modernization-briefing",
                                 "wf-stop"}),
    "cursor": (".cursor/hooks", {"after-file-edit", "seed-warn", "framework-plan-warn",
                                 "docs-lint", "reformat"}),
    "copilot": (".github/hooks", {"pre-tool-use", "post-tool-use"}),
    "windsurf": (".windsurf/hooks", {"seed-protect", "docs-lint"}),
}
FULL_FILE_CONFIGS = {".cursor/hooks.json", ".github/hooks/hooks.json", ".windsurf/hooks.json"}
# Spec 259kb: entry-owned merge targets. The renderer owns only the entries whose
# command names this marker and preserves every other entry, so an existing file
# is merged, never a whole-file conflict.
CODEX_HOOKS = ".codex/hooks.json"

def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _file_hash(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _encoded(value) -> bytes:
    return json.dumps(value, sort_keys=True, ensure_ascii=True, separators=(",", ":")).encode()


def _linked(info: os.stat_result) -> bool:
    return stat.S_ISLNK(info.st_mode) or bool(getattr(info, "st_file_attributes", 0) & 0x400)


def _checked(root: Path, rel: str) -> Path:
    path = root
    for part in PurePosixPath(rel).parts:
        path = path / part
        try:
            info = path.lstat()
        except FileNotFoundError:
            break
        if _linked(info) or not (stat.S_ISREG(info.st_mode) or stat.S_ISDIR(info.st_mode)):
            raise ValueError(f"unsafe install destination: {rel}")
    return root / rel


def _state(root: Path, rel: str, files: dict) -> str:
    """Fingerprint each material path even when a directory is presently empty."""
    path = _checked(root, rel)
    if not path.exists():
        return "create"
    if path.is_dir():
        files[rel] = "directory"
        for child in sorted(path.iterdir()):
            _state(root, child.relative_to(root).as_posix(), files)
        return "merge"
    files[rel] = _file_hash(path)
    return "merge"


def _reserved_member(part: str) -> bool:
    if hasattr(ntpath, "isreserved"):
        return ntpath.isreserved(part)
    return PureWindowsPath(part).is_reserved()


def _install_members(archive: zipfile.ZipFile) -> list[zipfile.ZipInfo]:
    members = []
    names = set()
    for item in archive.infolist():
        name = item.filename
        if name != BOOTSTRAP and not name.startswith(".wavefoundry/"):
            continue
        parts = name.rstrip("/").split("/")
        win = PureWindowsPath(name)
        if (any(p in ("", ".", "..") or p.endswith((".", " ")) or ":" in p
                or _reserved_member(p) for p in parts)
                or "\\" in name or win.drive or stat.S_ISLNK(item.external_attr >> 16)):
            raise ValueError(f"unsafe archive member: {name}")
        key = name.rstrip("/").casefold()
        if key in names:
            raise ValueError(f"duplicate archive member: {name}")
        names.add(key)
        if not item.is_dir():
            members.append(item)
    for required in (BOOTSTRAP, TEMPLATE, SETUP):
        if required not in [member.filename for member in members]:
            raise ValueError(f"required install member missing: {required}")
    return members


SERVER_SCRIPT = ".wavefoundry/framework/scripts/server.py"


def _registered(entry: object, argument: str = SERVER_SCRIPT) -> bool:
    return (isinstance(entry, dict) and entry.get("command") == "python3"
            and entry.get("args") == [argument] and entry.get("enabled") is not False)


def _codex_stop_registered(settings: object) -> bool:
    """True when the renderer-owned Stop entry is present."""
    hooks = settings.get("hooks") if isinstance(settings, dict) else None
    if not isinstance(hooks, dict):
        return False
    try:
        owned = [
            (event, command)
            for event, entries in hooks.items() if isinstance(entries, list)
            for entry in entries if isinstance(entry, dict) and isinstance(entry.get("hooks"), list)
            for command in entry["hooks"] if renderer._codex_owned_command(command)
        ]
    except ValueError:  # A managed launcher paired with a custom platform override.
        return False
    if len(owned) != 1:
        return False
    event, command = owned[0]
    expected = renderer.codex_stop_command("stop")
    return event == "Stop" and command.get("command") == command.get("commandWindows") == expected


def _codex_merge_possible(text: str) -> None:
    """Decide whether a fresh registration can coexist with the operator's TOML."""
    config = tomllib.loads(text)
    servers = config.get("mcp_servers", {})
    if not isinstance(servers, dict):
        raise ValueError("mcp_servers must be a TOML table")
    if "wavefoundry" in servers:
        if not _registered(servers["wavefoundry"]):
            raise ValueError("an existing wavefoundry registration needs an explicit reconciliation")
        return
    # Adding a subtable to a sealed inline table fails even when the input
    # itself parses. The normal renderer preserves the original on that failure.
    if "wave:codex-mcp " in text or "waveframework:codex-mcp " in text:
        raise ValueError("incomplete Codex MCP marker region needs reconciliation")
    tomllib.loads(text + '\n[mcp_servers.wavefoundry]\ncommand = "python3"\n')


def _host_footprint(root: Path, hosts: list[str]) -> tuple[list[dict], dict, list[str]]:
    # Setup always maintains the Codex MCP baseline. Agent carriers also
    # reconcile in existing host folders independently of explicit --platform.
    configs = {c for host in hosts for c in HOST_CONFIGS[host]}
    configs.update((".codex/config.toml", CODEX_HOOKS, "docs/workflow-config.json", ".gitignore",
                    ".gitattributes"))
    configs.update(("docs/contributing/review-and-evals.md", "docs/scan-findings.json",
                    f"{record_paths.load_record_roots(root).plans_rel}/plan-template.md"))
    bounds = {"docs/prompts", "docs/agents"}
    host_bounds = {}
    # Only inspect framework-owned destinations within hook/skill directories.
    # An unrelated history or plugin file under .claude is never an install input.
    for folder in (".codex", ".claude", ".agents"):
        if folder == ".codex" or (root / folder).exists() or folder[1:] in hosts or (
                folder == ".agents" and "antigravity" in hosts):
            skill_dir = f"{folder}/skills"
            host_bounds[skill_dir] = [p.relative_to(root).as_posix()
                                      for p in _checked(root, skill_dir).glob("wf-*")]
    for host in hosts:
        if host in HOOK_NAMES:
            folder, names = HOOK_NAMES[host]
            host_bounds[folder] = [p.relative_to(root).as_posix()
                                   for p in _checked(root, folder).glob("*") if p.stem in names]
    for optional in (".claude/settings.json", ".claude/settings.local.json",
                     ".cursor/rules/project-context.mdc", ".junie/guidelines.md"):
        if os.path.lexists(root / optional):
            configs.add(optional)
    if (root / "docs/agents/investigator.md").is_file():
        for folder, rel in ((".claude", ".claude/agents/investigator.md"),
                            (".cursor", ".cursor/rules/auto-investigate.mdc")):
            if (root / folder).exists() or folder[1:] in hosts:
                configs.add(rel)
    for optional in ("AGENTS.md", "CLAUDE.md", "WARP.md", ".github/copilot-instructions.md"):
        if os.path.lexists(root / optional):
            configs.add(optional)
    state = {}
    actions = []
    conflicts = []
    for folder, selected in sorted(host_bounds.items()):
        path = _checked(root, folder)
        if path.exists() and not path.is_dir():
            conflicts.append(f"{folder}: expected a directory")
        actions.append({"path": folder, "action": "merge" if path.exists() else "create",
                        "scope": "Wavefoundry hooks or workflow skills"})
        for rel in selected:
            _state(root, rel, state)
    for rel in sorted(configs | bounds):
        action = _state(root, rel, state)
        actions.append({"path": rel, "action": action, "scope": "bounded" if rel in bounds else "file"})
        path = root / rel
        if rel in configs and path.exists():
            if path.is_dir() or rel in FULL_FILE_CONFIGS:
                conflicts.append(f"{rel}: conflicts with the setup writer")
            elif rel.endswith(".json") and rel != "docs/scan-findings.json":
                try:
                    value = json.loads(path.read_bytes())
                    if not isinstance(value, dict):
                        raise ValueError("expected an object")
                    if "mcpServers" in value and not isinstance(value["mcpServers"], dict):
                        raise ValueError("expected an mcpServers object")
                    if rel in (".claude/settings.json", CODEX_HOOKS):
                        hooks = value.get("hooks", {})
                        if not isinstance(hooks, dict) or not all(isinstance(v, list) for v in hooks.values()):
                            raise ValueError("expected hook event lists")
                        if rel == CODEX_HOOKS:
                            renderer.merge_codex_hooks(value)  # Check platform ownership before extraction.
                        if rel == ".claude/settings.json" and not isinstance(value.get("permissions", {}), dict):
                            raise ValueError("expected a permissions object")
                except (ValueError, UnicodeError) as exc:
                    conflicts.append(f"{rel}: cannot merge existing JSON ({exc})")
            elif rel == ".codex/config.toml":
                try:
                    _codex_merge_possible(path.read_text(encoding="utf-8"))
                except (ValueError, UnicodeError) as exc:
                    conflicts.append(f"{rel}: cannot merge existing TOML ({exc})")
    for host in hosts:
        if host in HOOK_NAMES:
            folder, names = HOOK_NAMES[host]
            for path in (root / folder).glob("*"):
                if path.stem in names:
                    conflicts.append(f"{path.relative_to(root)}: existing hook uses a framework-owned name")
    return actions, state, conflicts


def _shared_path(root: Path, variable: str, default: Path) -> str:
    path = Path(os.getenv(variable) or default).expanduser()
    return str((root / path).resolve())


def plan(root: Path, archive_path: Path, archive: zipfile.ZipFile, hosts: list[str],
         *, foreground: bool = False) -> dict:
    if not root.is_dir():
        raise ValueError("select an existing target directory with --root")
    info = root.stat()
    hosts = sorted(set(hosts))
    members = _install_members(archive)
    actions, state, conflicts = _host_footprint(root, hosts)
    wfdir = _checked(root, ".wavefoundry")
    if wfdir.exists():
        conflicts.append(".wavefoundry already exists: use the retained install log to resume, or Upgrade Wavefoundry")
    bootstrap = _checked(root, BOOTSTRAP)
    if bootstrap.exists():
        if bootstrap.is_file() and _file_hash(bootstrap) == digest(archive.read(BOOTSTRAP)):
            bootstrap_action = "reuse"
        else:
            conflicts.append(f"{BOOTSTRAP}: different existing project file")
            bootstrap_action = "conflict"
    else:
        bootstrap_action = "create"
    cache = Path.home() / ".wavefoundry/cache"
    shared = {"tool_environment": str((root / tool_venv_base()).resolve()),
              "embedding_models": _shared_path(root, "FASTEMBED_CACHE_PATH", cache / "fastembed"),
              "onnx_models": _shared_path(root, "WAVEFOUNDRY_ONNX_SRC_CACHE", cache / "onnx-src"),
              "merged_ca_cache": str(cache / "ca")}
    shared["compiled_models"] = str(cache)
    if os.name == "nt":
        default_uv = Path(os.getenv("LOCALAPPDATA") or Path.home() / "AppData/Local") / "uv/cache"
    else:
        default_uv = Path(os.getenv("XDG_CACHE_HOME") or Path.home() / ".cache") / "uv"
    shared["uv_cache"] = _shared_path(root, "UV_CACHE_DIR", default_uv)
    shared_state = {k: "reuse or reconcile" if Path(v).exists() else "create when needed"
                    for k, v in shared.items()}
    actions.extend(({"path": ".wavefoundry/", "action": "create", "scope": "framework, bin launchers, install log, index, cache and runtime state"},
                    {"path": BOOTSTRAP, "action": bootstrap_action, "scope": "file"}))
    bundle = "upgrade/payload/models.json" in archive.namelist()
    report = {
        "root": str(root), "hosts": hosts, "baseline": "Codex MCP registration and skills in present host directories",
        "actions": actions, "conflicts": conflicts, "shared_paths": shared, "shared_actions": shared_state,
        "archive_sha256": _file_hash(archive_path), "install_member_count": len(members),
        "models_in_archive": bundle,
        "package_cache": "uv uses its default or UV_CACHE_DIR above unless its own configuration overrides it. A no-cache configuration uses temporary storage.",
        "permissions": "Host configuration includes project MCP registration. Claude setup grants the read tool tier by default and grants write tiers only for existing explicit project opt-ins." if "claude" in hosts else "The selected host retains its own MCP permission policy.",
        "network": "Setup may fetch pinned uv and dependencies from configured package sources and models when local caches or a companion do not supply them.",
        "trust": "Downloads verify TLS with existing CA settings; setup may cache a merged PEM.",
        "scan": "Phase 1 runs a local full secrets scan of eligible repository files under the scanner’s inclusion and exclusion rules as part of the initial index build. Findings are recorded in docs/scan-findings.json. Phase 2 separately records the project scan policy and full baseline.",
        "index_mode": "foreground" if foreground else "background-code",
        "index": ("Setup builds documentation and code indexes in the foreground." if foreground else
                  "Setup builds documentation and graph first. Local code indexing continues in the "
                  "background after setup returns. Verify readiness after restart. For synchronous setup "
                  "use --foreground on both install-preview and install-apply."),
        "mechanical": "Stage verified framework files in a temporary directory in the target, then run canonical setup, including host hooks, agent workflow surfaces and MCP startup check.",
        "handoff": "Restart the host after successful setup. Phase 2 uses the install log for guided project authoring and the full secrets baseline.",
    }
    settings_path = root / ".claude/settings.json"
    if "claude" in hosts and settings_path.is_file() and not conflicts:
        settings = json.loads(settings_path.read_bytes())
        opt_ins = [label for flag, label in (("wavefoundryAllowWriteTools", "write"),
                                             ("wavefoundryAllowLowRiskWriteTools", "low-risk write"))
                   if settings.get(flag) is True]
        if opt_ins:
            report["permissions"] += " Active opt-ins: " + ", ".join(opt_ins) + "."
    manual_hosts = [host for host in hosts if host in ("air", "warp", "copilot", "windsurf")]
    if manual_hosts:
        report["handoff"] = ("Attach the local stdio MCP server in the host settings for "
                             + ", ".join(manual_hosts) + ". " + report["handoff"])
    # Bind scope, existing host settings and filesystem identity without
    # printing the contents of any configuration, hook or credential.
    env_keys = ("CODEX_CA_CERTIFICATE", "CLAUDE_CODE_CERT_STORE", "SSL_CERT_FILE",
                "REQUESTS_CA_BUNDLE", "NODE_EXTRA_CA_CERTS", "WAVEFOUNDRY_MODEL_BUNDLE",
                "UV_CONFIG_FILE", "UV_NO_CACHE")
    settings = {key: os.environ[key] for key in env_keys if key in os.environ}
    report["fingerprint"] = digest(_encoded([report, state, settings, [info.st_dev, info.st_ino]]))
    return report


def _show(report: dict) -> None:
    print(f"Fresh install in {report['root']} for {', '.join(report['hosts'])}")
    print(f"Baseline: {report['baseline']}")
    for action in report["actions"]:
        print(f"  {action['action']:8} {action['path']} ({action['scope']})")
    for key, value in report["shared_paths"].items():
        print(f"  {report['shared_actions'][key]}: {value} ({key})")
    for key in ("mechanical", "permissions", "network", "package_cache", "trust", "scan", "index", "handoff"):
        print(report[key])
    for conflict in report["conflicts"]:
        print(f"Conflict: {conflict}")
    print("Keep the externally verified archive bytes for apply.")
    print(f"Fingerprint: {report['fingerprint']}")


def _stage(root: Path, archive: zipfile.ZipFile, report: dict) -> None:
    with tempfile.TemporaryDirectory(dir=root, prefix=".wavefoundry-install-") as tmp:
        staging = Path(tmp)
        for item in _install_members(archive):
            member = item.filename
            # Archive members are validated before this private staging tree is made.
            path = staging / member
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(archive.read(item))
            if item.external_attr >> 16 & 0o111:
                path.chmod(path.stat().st_mode | 0o111)
        template = (staging / TEMPLATE).read_bytes().replace(b"{{generated_at}}", date.today().isoformat().encode("ascii"))
        flags = " ".join(f"--install-host {h}" for h in _renderer_hosts(report["hosts"]))
        mode = report["index_mode"]
        background = mode == "background-code"
        recovery = f"Index mode: {mode}."
        if background:
            recovery += " Row 1.3: code indexing unverified. Check status after restart before using code."
            flags = "--background-code " + flags
        recovery += (" Never start a second setup while the previous worker is active or unknown."
                     f" After confirming it stopped, resume interrupted Phase 1 with python3 {SETUP} --root . {flags}.")
        if report["models_in_archive"]:
            recovery += " Include --model-bundle with the path to the same externally verified combined archive."
        recovery += " After setup exits successfully, follow the Phase 1 verification and restart rows above."
        newline = b"\r\n" if b"\r\n" in template else b"\n"
        (staging / LOG).write_bytes(template + newline + recovery.encode() + newline)
        # Re-evaluate the complete decision after staging and before publishing any member.
        actual = plan(root, Path(archive.filename), archive, report["hosts"], foreground=not background)
        if actual["fingerprint"] != report["fingerprint"]:
            raise ValueError("install inputs changed while staging; run install-preview again")
        if not (root / BOOTSTRAP).exists():
            contained_files.write_contained_bytes(root, root / BOOTSTRAP,
                                                  (staging / BOOTSTRAP).read_bytes(), no_links=True)
        if os.path.lexists(root / ".wavefoundry"):
            raise ValueError("another install created .wavefoundry; inspect its install log")
        (staging / ".wavefoundry").rename(root / ".wavefoundry")


def _renderer_hosts(hosts: list[str]) -> list[str]:
    # Air and Warp attach manually. Setup still maintains its Codex baseline.
    return [host for host in hosts if host not in ("air", "warp")] or ["codex"]


def _verify_host_outputs(root: Path, hosts: list[str]) -> None:
    # Codex is always a baseline registration, even if a different host was
    # selected. A renderer can preserve conflicting input and return success.
    for host in set(hosts) | {"codex"}:
        for rel in HOST_CONFIGS[host]:
            if rel == ".aiignore":
                continue
            raw = contained_files.read_contained_bytes(root, root / rel, max_bytes=8 * 1024 * 1024,
                                                       follow_links=False)
            if rel == ".codex/config.toml":
                servers = tomllib.loads(raw.decode("utf-8")).get("mcp_servers")
            elif rel == CODEX_HOOKS:
                if not _codex_stop_registered(json.loads(raw)):
                    raise ValueError(f"setup did not register the Stop hook entry at {rel}; "
                                     "resolve the conflict and follow the install log's Phase 1 recovery")
                continue
            else:
                settings = json.loads(raw)
                if not isinstance(settings, dict):
                    raise ValueError(f"setup did not produce a valid host configuration at {rel}")
                if rel in FULL_FILE_CONFIGS or rel == ".claude/settings.json":
                    if rel == ".claude/settings.json":
                        hooks = settings.get("hooks")
                        stops = hooks.get("Stop") if isinstance(hooks, dict) else None
                        if not isinstance(stops, list) or sum(
                            isinstance(c, dict) and c.get("type") == "command"
                            and c.get("command") == renderer.launcher_command(
                                ".claude/hooks/wf-stop", "CLAUDE_PROJECT_DIR")
                            for row in stops if isinstance(row, dict) and isinstance(row.get("hooks"), list)
                            for c in row["hooks"]
                        ) != 1:
                            raise ValueError(f"setup did not register one Wavefoundry Stop command at {rel}")
                    if not settings.get("hooks"):
                        raise ValueError(f"setup did not register host hooks at {rel}")
                    continue
                servers = settings.get("mcpServers")
            argument = "../../" + SERVER_SCRIPT if host == "junie" else SERVER_SCRIPT
            if not isinstance(servers, dict) or not _registered(servers.get("wavefoundry"), argument):
                raise ValueError(f"setup left the required Wavefoundry MCP registration unavailable at {rel}; "
                                 "resolve the conflict and follow the install log's Phase 1 recovery")


def _setup(root: Path, archive_path: Path, report: dict) -> int:
    args = [sys.executable, "-I", str(root / SETUP), "--root", str(root)]
    background = report["index_mode"] == "background-code"
    if background:
        args.append("--background-code")
    for host in _renderer_hosts(report["hosts"]):
        args.extend(("--install-host", host))
    if report["models_in_archive"]:
        args.extend(("--model-bundle", str(archive_path)))
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    result = subprocess_util.isolated_run(args, cwd=root, env=env, check=False)
    if result.returncode:
        # json.dumps keeps each OS-native path and argv boundary unambiguous.
        print("Phase 1 setup paused. Confirm the previous worker stopped and resolve the cause "
              "before you rerun this setup argv in the target:",
              json.dumps(args), file=sys.stderr)
        return result.returncode
    _verify_host_outputs(root, report["hosts"])
    config = json.loads((root / "docs/workflow-config.json").read_bytes())
    if config.get("lifecycle_id_policy", {}).get("scheme_version") != "v2":
        raise ValueError("setup returned success without the required lifecycle policy; inspect the install log")
    for key in ("wave_implement", "wave_review", "agent_memory", "project_persona_generation",
                "prompt_generation", "factor_review_policy", "persona_review_policy"):
        if key not in config:
            raise ValueError(f"setup returned success without required workflow default {key}; rerun setup")
    path = root / LOG
    data, info = contained_files.read_contained(root, path, max_bytes=1024 * 1024, follow_links=False)
    for row in ("1.1", "1.2", "1.3"):
        data = data.replace(f"- [ ] {row} —".encode(), f"- [x] {row} —".encode(), 1)
    if background:
        print("Harness installed, code indexing unverified. Wait for the existing worker before any retry.")
    # Row 1.3 records delivery of this instruction, even if the process exits just after writing.
    print("After Phase 1 succeeds: Restart the agent host in this project, then resume Install Wavefoundry.",
          flush=True)
    contained_files.write_contained_bytes(root, path, data, no_links=True,
                                          expected_identity=(info.st_dev, info.st_ino))
    print("Phase 1 complete.")
    return 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Inspect or apply an externally verified Wavefoundry archive.")
    parser.add_argument("mode", choices=("install-preview", "install-apply"))
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--host", required=True, choices=tuple(HOST_CONFIGS), action="append")
    parser.add_argument("--json", action="store_true", help="print machine-readable preview")
    parser.add_argument("--fingerprint", help="approved install-preview decision")
    parser.add_argument("--foreground", action="store_true",
                        help="wait for code indexing during fresh setup (use on both preview and apply)")
    args = parser.parse_args(argv)
    if args.mode == "install-apply" and (not args.fingerprint or args.json):
        parser.error("install-apply requires --fingerprint from the approved preview and prints setup progress")
    root = args.root.expanduser().resolve()
    archive_path = Path(sys.argv[0]).resolve()
    try:
        with zipfile.ZipFile(archive_path) as archive:
            report = plan(root, archive_path, archive, args.host, foreground=args.foreground)
            if args.mode == "install-preview":
                if args.json:
                    print(json.dumps(report, indent=2))
                else:
                    _show(report)
                return 1 if report["conflicts"] else 0
            if report["conflicts"]:
                raise ValueError("; ".join(report["conflicts"]))
            if args.fingerprint != report["fingerprint"]:
                raise ValueError("approved fingerprint differs; run install-preview and review changed inputs")
            _stage(root, archive, report)
        return _setup(root, archive_path, report)
    except (OSError, ValueError, RuntimeError, record_paths.RecordLayoutInvalid, zipfile.BadZipFile) as exc:
        print(f"Wavefoundry install: {exc}", file=sys.stderr)
        return 1
