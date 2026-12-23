from __future__ import annotations

import contextlib
import json
import io
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
import stat
from pathlib import Path
from unittest.mock import patch
from framework_files import source_path  # wf_server-aware source locations (wave 1yzd0)

from upstream_fixture_support import tool_contract_rel


TESTS_ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = TESTS_ROOT.parents[2]
SCRIPT_PATH = PROJECT_ROOT / "framework" / "scripts" / "render_platform_surfaces.py"


class RenderWriteRemedyTests(unittest.TestCase):
    def test_containment_precedes_permission_and_space_remedies(self):
        import errno
        renderer = _load_render_module()
        files = renderer.contained_files
        cases = [
            (files.ContainedFileRefused(files.CAUSE_LINK_COMPONENT), files.CAUSE_LINK_COMPONENT),
            (PermissionError(errno.EPERM, 'private raw error'), 'EPERM'),
            (PermissionError(errno.EACCES, 'private raw error'), 'EACCES'),
            (OSError(errno.ENOSPC, 'private raw error'), 'Free disk space'),
        ]
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            dest = root / 'AGENTS.md'
            dest.write_text('keep')
            for error, label in cases:
                with self.subTest(label=label), patch.object(files, 'write_contained_bytes', side_effect=error):
                    with self.assertRaises(RuntimeError) as caught:
                        renderer.write_text(dest, 'changed', root=root)
                    message = str(caught.exception)
                    self.assertIn('refused to write AGENTS.md', message)
                    self.assertIn(label, message)
                    self.assertEqual('sandbox' in message, isinstance(error, PermissionError))
                    self.assertNotIn('private raw error', message)
                    self.assertNotIn(str(root), message)
                    self.assertEqual(dest.read_text(), 'keep')


def _load_render_module():
    import importlib.util

    spec = importlib.util.spec_from_file_location("render_platform_surfaces_canonical", SCRIPT_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# Wave 1z8ox (change 1z8ow): the timed sites these tests fake now call
# run_with_tree_kill; route it back through isolated_run so the existing fakes
# still intercept (each test asserts its fake was called).
_TREE_KILL_SHIM = None


def setUpModule():
    global _TREE_KILL_SHIM
    tests_dir = str(Path(__file__).resolve().parent)
    if tests_dir not in sys.path:
        sys.path.insert(0, tests_dir)
    from tree_kill_support import ModuleShim

    _TREE_KILL_SHIM = ModuleShim()
    _TREE_KILL_SHIM.start()


def tearDownModule():
    if _TREE_KILL_SHIM is not None:
        _TREE_KILL_SHIM.stop()


class TrackedRuntimeDiagnosticsTests(unittest.TestCase):
    """Real Git validates pattern semantics and the non-mutating boundary."""

    def setUp(self):
        self.mod = _load_render_module()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.git("init", "-q")

    def git(self, *args, root=None):
        return subprocess.run(["git", "-C", str(root or self.root), *args],
                              check=True, capture_output=True)

    def populate(self, root):
        names = [".wavefoundry/guard-overrides.json", ".wavefoundry/dashboard-server.json",
                 ".wavefoundry/upgrade-in-progress.json", ".wavefoundry/deep/active.lock",
                 ".wavefoundry/locks/pid", ".wavefoundry/logs/space name",
                 ".wavefoundry/index/index.sqlite", ".wavefoundry/framework/index/old.db",
                 ".wavefoundry/upgrade-assets/backup", ".wavefoundry/framework.rollback-1/source",
                 "wavefoundry-local.zip"]
        # Windows filenames cannot contain control characters.
        if os.name != "nt":
            names.append(".wavefoundry/logs/new\nline")
        for name in names + ["project-only.txt", "global-only.txt"]:
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"preserved content")
        (root / ".gitignore").write_text("project-only.txt\n", encoding="utf-8")
        global_ignore = self.root / "global-ignore"
        global_ignore.write_text("global-only.txt\n", encoding="utf-8")
        self.git("config", "core.excludesFile", str(global_ignore))
        self.git("add", "-f", "--", ".", root=root)
        (root / ".wavefoundry/logs/untracked").write_bytes(b"not tracked")
        return names

    def assert_census(self, root, names):
        index = Path(os.fsdecode(self.git("rev-parse", "--git-path", "index", root=root).stdout).strip())
        if not index.is_absolute():
            index = root / index
        before = index.read_bytes()
        files = {name: (root / name).read_bytes() for name in names}
        first = self.mod.tracked_runtime_diagnostics(root)
        self.assertEqual({r["file"] for r in first}, set(names))
        self.assertTrue(all(r["channel"] == "tracked-runtime" for r in first))
        self.assertEqual(first, self.mod.tracked_runtime_diagnostics(root))
        self.assertEqual(index.read_bytes(), before)
        self.assertEqual(files, {name: (root / name).read_bytes() for name in names})
        for row in first:
            self.assertNotIn("\n", row["detail"])
            self.assertIn("operator approval", row["detail"])
        return first

    def test_canonical_rules_only_and_no_tracking_or_content_mutation(self):
        self.assert_census(self.root, self.populate(self.root))

    def test_nested_root_with_literal_glob_characters_excludes_sibling(self):
        root = self.root / "nested[1]" / "project"
        root.mkdir(parents=True)
        names = self.populate(root)
        sibling = self.root / ".wavefoundry/guard-overrides.json"
        sibling.parent.mkdir()
        sibling.write_text("sibling")
        self.git("add", "-f", "--", str(sibling))
        self.assert_census(root, names)

    def test_linked_worktree_git_file(self):
        # Fixture-only commit object avoids depending on a configured identity.
        tree = self.git("write-tree").stdout.strip().decode()
        commit = self.git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                          "commit-tree", tree, "-m", "Fixture").stdout.strip().decode()
        root = self.root / "linked"
        self.git("worktree", "add", "--detach", str(root), commit)
        self.assertTrue((root / ".git").is_file())
        self.assert_census(root, self.populate(root))

    def test_failures_are_advisory_and_nonrepo_is_harmless(self):
        for failure in (FileNotFoundError("git"), subprocess.TimeoutExpired("git", 5)):
            with self.subTest(failure=type(failure).__name__), \
                 patch.object(self.mod.subprocess, "run", side_effect=failure) as run:
                rows = self.mod.tracked_runtime_diagnostics(self.root)
                self.assertEqual(rows[0]["channel"], "tracked-runtime-inspection")
                self.assertIn("unavailable", rows[0]["detail"])
                run.assert_called_once()
        with tempfile.TemporaryDirectory() as outside:
            self.assertEqual(self.mod.tracked_runtime_diagnostics(Path(outside)), [])
        for phase in ("discovery", "census"):
            failed = subprocess.CompletedProcess([], 128, b"", b"access refused")
            replies = [failed] if phase == "discovery" else [
                subprocess.CompletedProcess([], 0, b"\n", b""), failed]
            with patch.object(self.mod.subprocess, "run", side_effect=replies) as run:
                self.assertEqual(self.mod.tracked_runtime_diagnostics(self.root)[0]["channel"],
                                 "tracked-runtime-inspection")
            self.assertEqual(run.call_count, len(replies))

    def test_display_cap_reports_omitted_count(self):
        folder = self.root / ".wavefoundry/logs"
        folder.mkdir(parents=True)
        for i in range(53):
            (folder / str(i)).write_text("x")
        self.git("add", "--", ".")
        rows = self.mod.tracked_runtime_diagnostics(self.root)
        self.assertEqual(len(rows), 51)
        self.assertEqual(rows[-1]["omitted_count"], 3)

    def test_public_render_warns_but_permissions_only_does_not_inspect(self):
        import io
        from contextlib import redirect_stderr
        names = self.populate(self.root)
        output = io.StringIO()
        before = (self.root / ".git/index").read_bytes()
        with redirect_stderr(output):
            self.assertEqual(self.mod.main(["--repo-root", str(self.root), "--platform", "claude"]), 0)
        for name in names:
            self.assertIn(json.dumps(name, ensure_ascii=True), output.getvalue())
        self.assertEqual((self.root / ".git/index").read_bytes(), before)
        with patch.object(self.mod, "tracked_runtime_diagnostics", side_effect=AssertionError("wrong scope")):
            self.assertEqual(self.mod.main(["--repo-root", str(self.root), "--permissions-only"]), 0)


class CodexPlatformOwnershipTests(unittest.TestCase):
    """1tjjj: the platform renderer owns Codex MCP config unconditionally."""

    def test_codex_trust_advice_is_scoped_to_managed_stop_changes(self):
        mod = _load_render_module()
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        path = root / ".codex/hooks.json"

        def render():
            with contextlib.redirect_stderr(io.StringIO()) as err:
                mod.render_codex_hooks(root)
            return err.getvalue()

        self.assertEqual(mod.codex_stop_guidance(root), {})
        with contextlib.redirect_stderr(io.StringIO()) as inactive:
            mod.render_codex_hooks(root, notify=False)
        self.assertEqual(inactive.getvalue(), "")
        path.unlink()
        self.assertIn("/hooks", render())
        original = json.loads(path.read_text())
        original["hooks"]["PreToolUse"] = [{"hooks": [{"type": "command", "command": "custom"}]}]
        path.write_text(json.dumps(original))
        self.assertEqual(render(), "")
        self.assertIn("inconclusive", mod.codex_stop_guidance(root)["codex_stop_review"])
        foreign = {"hooks": [{"type": "command", "command": "foreign Stop"}]}
        original["hooks"]["Stop"].append(foreign)
        path.write_text(json.dumps(original))
        before = path.read_bytes()
        preview = mod.codex_stop_guidance(root, preview=True)
        self.assertNotIn("may add or change", preview["codex_stop_review"])
        self.assertEqual(render(), "")
        self.assertEqual(path.read_bytes(), before)
        managed = original["hooks"]["Stop"][0]["hooks"][0]
        for key in ("command", "commandWindows"):
            managed[key] = managed[key].replace("stop_coordinator.py", "honest_account_hook.py")
        path.write_text(json.dumps(original))
        self.assertIn("may add or change", mod.codex_stop_guidance(root, preview=True)["codex_stop_review"])
        self.assertIn("/hooks", render())
        self.assertEqual(render(), "")
        self.assertIn("custom", path.read_text())
        self.assertIn(foreign, json.loads(path.read_text())["hooks"]["Stop"])
        for invalid in ("{", '{"hooks":{"Stop":{}}}'):
            path.write_text(invalid)
            self.assertNotIn("/hooks in this repository", render())
            self.assertEqual(path.read_text(), invalid)
            self.assertEqual(mod.codex_stop_guidance(root, preview=True), {})

    def test_empty_foreign_hook_entries_survive_render_and_rerender(self):
        mod = _load_render_module()
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir).resolve()
            target = root / ".codex" / "hooks.json"
            target.parent.mkdir()
            empty_group = {"matcher": "Bash", "hooks": []}
            foreign = {"UserPromptSubmit": [], "PreToolUse": [empty_group], "Stop": [empty_group]}
            target.write_text(json.dumps({"hooks": foreign}), encoding="utf-8")
            mod.render_codex_hooks(root)
            first = target.read_bytes()
            hooks = json.loads(first)["hooks"]
            self.assertEqual(hooks["UserPromptSubmit"], [])
            self.assertEqual(hooks["PreToolUse"], [empty_group])
            self.assertEqual(hooks["Stop"][0], empty_group)
            self.assertEqual(len(hooks["Stop"]), 2)
            command, = hooks["Stop"][1]["hooks"]
            self.assertTrue(command["command"].startswith("python3 -I -c "))
            self.assertIn("stop_coordinator.py", command["command"])
            self.assertNotIn(".claude", command["command"])
            self.assertEqual(command["timeout"], 30)
            self.assertEqual(command["statusMessage"], "Finishing Wavefoundry tasks...")
            self.assertFalse((root / ".claude").exists())
            mod.render_codex_hooks(root)
            self.assertEqual(target.read_bytes(), first)

    def test_public_render_warns_and_continues_for_invalid_utf8_hooks(self):
        mod = _load_render_module()
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir).resolve()
            target = root / ".codex" / "hooks.json"
            target.parent.mkdir()
            original = b'{"hooks": "\xff"}'
            target.write_bytes(original)
            warning = io.StringIO()
            with contextlib.redirect_stderr(warning):
                self.assertEqual(mod.main(["--repo-root", str(root), "--platform", "codex"]), 0)
            self.assertIn(".codex/hooks.json", warning.getvalue())
            self.assertEqual(target.read_bytes(), original)
            self.assertTrue((root / ".codex" / "config.toml").is_file())

    def test_first_render_creates_codex_config_without_investigator_or_codex_directory(self):
        scripts_dir = str(SCRIPT_PATH.parent)
        if scripts_dir not in sys.path:
            sys.path.insert(0, scripts_dir)
        mod = _load_render_module()
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir).resolve()
            self.assertFalse((root / "docs" / "agents" / "investigator.md").exists())
            self.assertFalse((root / ".codex").exists())
            # An explicit non-Codex platform selection is the negative control:
            # the common writer must still run on the first public render.
            self.assertEqual(mod.main(["--repo-root", str(root), "--platform", "claude"]), 0)

            config = root / ".codex" / "config.toml"
            self.assertTrue(config.is_file())
            self.assertIn("generated by render_platform_surfaces.py", config.read_text(encoding="utf-8"))

    def test_upgrade_refuses_edited_guru_before_platform_writes(self):
        mod = _load_render_module()
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        wrapper = root / ".claude/agents/guru.md"
        wrapper.parent.mkdir(parents=True)
        original = b"---\nname: guru\ntools: Read, Edit\n---\nLocal guidance.\n"
        wrapper.write_bytes(original)
        manifest = root / "written.json"
        errors = io.StringIO()
        with patch.object(mod, "migrate_spec_tool_permissions") as migrate, contextlib.redirect_stderr(errors):
            status = mod.main(["--repo-root", str(root), "--include-permissions", "--manifest", str(manifest)])
        self.assertEqual(status, 1, errors.getvalue())
        self.assertIn(".claude/agents/guru.md", errors.getvalue())
        self.assertEqual(wrapper.read_bytes(), original)
        self.assertFalse((root / ".codex/config.toml").exists())
        self.assertFalse(manifest.exists())
        migrate.assert_not_called()

    def test_investigator_present_first_render_writes_codex_before_second_render(self):
        scripts_dir = str(SCRIPT_PATH.parent)
        if scripts_dir not in sys.path:
            sys.path.insert(0, scripts_dir)
        mod = _load_render_module()
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir).resolve()
            investigator = root / "docs" / "agents" / "investigator.md"
            investigator.parent.mkdir(parents=True)
            investigator.write_text("# Investigator\n", encoding="utf-8")

            self.assertEqual(mod.main(["--repo-root", str(root), "--platform", "claude"]), 0)
            config = root / ".codex" / "config.toml"
            first = config.read_bytes()
            self.assertEqual(mod.main(["--repo-root", str(root), "--platform", "claude"]), 0)
            self.assertEqual(config.read_bytes(), first)


class PublicRenderReviewProtocolIntegrationTests(unittest.TestCase):
    """The public render entrypoint owns carrier reconciliation."""

    @staticmethod
    def _load_agent_renderer():
        scripts_dir = str(SCRIPT_PATH.parent)
        if scripts_dir not in sys.path:
            sys.path.insert(0, scripts_dir)
        import render_agent_surfaces
        return render_agent_surfaces

    @staticmethod
    def _seed_stale_carrier(root: Path, ras) -> tuple[Path, str, str]:
        import vocabulary_profile

        target = root / vocabulary_profile.prompt_doc("review-wave")
        target.parent.mkdir(parents=True)
        prefix = "# Project Review Wave\n\nproject-prefix\n\n"
        suffix = "\n\n## Project extension\n\n- preserve this exactly\n"
        target.write_text(
            prefix
            + ras.REVIEW_PROTOCOL_MARKER_BEGIN
            + "\nstale protocol revision\n"
            + ras.REVIEW_PROTOCOL_MARKER_END
            + suffix,
            encoding="utf-8",
        )
        return target, prefix, suffix

    def test_public_render_reconciles_before_investigator_guard_and_is_idempotent(self) -> None:
        mod = _load_render_module()
        ras = self._load_agent_renderer()
        import venv_bootstrap

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir).resolve()
            target_seeds = root / ".wavefoundry" / "framework" / "seeds"
            target_seeds.mkdir(parents=True)
            target_seeds.joinpath("239-qa-reviewer.prompt.md").write_text(
                (PROJECT_ROOT / "framework" / "seeds" / "239-qa-reviewer.prompt.md").read_text(encoding="utf-8"),
                encoding="utf-8",
            )
            target, prefix, suffix = self._seed_stale_carrier(root, ras)
            # Under a renamed profile an install carries the manifest record the
            # render needs for the renamed paths; a no-op otherwise (2134q).
            from prompt_vocabulary_support import prime_profile_render
            import vocabulary_profile

            prime_profile_render(root)
            with patch.object(venv_bootstrap, "ensure_python_resolves", return_value="ok"):
                self.assertEqual(mod.main(["--repo-root", str(root), "--platform", "claude"]), 0)
                first = target.read_bytes()
                self.assertEqual(mod.main(["--repo-root", str(root), "--platform", "claude"]), 0)

            text = first.decode("utf-8")
            self.assertTrue(text.startswith(prefix))
            self.assertTrue(text.endswith(suffix))
            self.assertNotIn("stale protocol revision", text)
            self.assertIn("wf_review_wave(wave_id=wave_id, phase='implementation')", text)
            for rel in (
                "docs/agents/qa-reviewer.md",
                vocabulary_profile.prompt_doc("create-wave"),
                "docs/contributing/review-and-evals.md",
            ):
                created = root / rel
                self.assertTrue(created.is_file(), rel)
                self.assertIn(ras.REVIEW_PROTOCOL_MARKER_BEGIN, created.read_text(encoding="utf-8"))
            self.assertIn(
                "zero unintended skips",
                (root / "docs" / "agents" / "qa-reviewer.md").read_text(encoding="utf-8"),
            )
            self.assertEqual(target.read_bytes(), first)
            self.assertFalse(
                (root / "docs" / "agents" / "investigator.md").exists(),
                "carrier reconciliation must precede the Investigator-availability guard",
            )

    def test_public_render_preflights_claude_ancestor_before_any_write(self) -> None:
        mod = _load_render_module()
        self._load_agent_renderer()
        import venv_bootstrap

        with tempfile.TemporaryDirectory() as temp_dir:
            outer = Path(temp_dir)
            root = (outer / "repo").resolve()
            outside = outer / "outside"
            root.mkdir()
            outside.mkdir()
            try:
                (root / ".claude").symlink_to(outside, target_is_directory=True)
            except OSError as exc:  # native Windows may not grant symlink privilege
                self.skipTest(f"directory symlinks unavailable: {exc}")

            with patch.object(venv_bootstrap, "ensure_python_resolves", return_value="ok"):
                self.assertEqual(
                    mod.main(["--repo-root", str(root), "--platform", "claude"]),
                    1,
                )

            self.assertEqual(
                list(outside.rglob("*")),
                [],
                "platform containment must fail before hooks/config/skill writes",
            )

    def test_unwired_agent_renderer_negative_control_leaves_stale_carrier(self) -> None:
        """Prove platform rendering cannot repair a carrier by incidental side effect."""

        mod = _load_render_module()
        ras = self._load_agent_renderer()
        import venv_bootstrap

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir).resolve()
            target, _prefix, _suffix = self._seed_stale_carrier(root, ras)
            original = target.read_bytes()
            # Keep the real preflights and shared merge helpers wired.
            with patch.object(venv_bootstrap, "ensure_python_resolves", return_value="ok"), \
                 patch.object(ras, "render_agent_surfaces", return_value=[]):
                self.assertEqual(mod.main(["--repo-root", str(root), "--platform", "claude"]), 0)

            self.assertEqual(target.read_bytes(), original)
            self.assertIn("stale protocol revision", target.read_text(encoding="utf-8"))


class RenderPlatformSurfacesScriptTests(unittest.TestCase):
    def test_renders_python_hook_entrypoints_and_configs(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            repo_root = Path(temp_dir).resolve()
            (repo_root / ".wavefoundry" / "framework" / "scripts").mkdir(parents=True)
            (repo_root / ".claude").mkdir()
            (repo_root / ".claude" / "hooks").mkdir()
            (repo_root / ".cursor" / "rules").mkdir(parents=True)
            (repo_root / ".cursor" / "hooks").mkdir()
            (repo_root / ".github").mkdir()
            (repo_root / ".github" / "hooks").mkdir(parents=True)
            (repo_root / ".github" / "workflows").mkdir(parents=True)
            (repo_root / ".git" / "hooks").mkdir(parents=True)
            (repo_root / ".junie").mkdir()
            (repo_root / ".github" / "copilot-instructions.md").write_text("", encoding="utf-8")
            (repo_root / ".github" / "workflows" / "ci.yml").write_text("name: ci\n", encoding="utf-8")
            (repo_root / ".git" / "hooks" / "pre-push").write_text("#!/bin/sh\n", encoding="utf-8")
            (repo_root / ".junie" / "guidelines.md").write_text("", encoding="utf-8")
            (repo_root / ".claude" / "hooks" / "pre-edit.sh").write_text("# legacy\n", encoding="utf-8")
            (repo_root / ".claude" / "hooks" / "pycache-cleanup.py").write_text("# legacy\n", encoding="utf-8")
            (repo_root / ".cursor" / "hooks" / "reformat.py").write_text("# legacy\n", encoding="utf-8")
            (repo_root / ".github" / "hooks" / "pre-tool-use.sh").write_text("# legacy\n", encoding="utf-8")

            # Wave 1p7pm: render `main` calls venv_bootstrap.ensure_python_resolves(), which is
            # SIDE-EFFECTING (creates ~/.local/bin/python3 + may append to the shell rc). This is a
            # real subprocess, so in-process patching can't reach it — set the documented opt-out env
            # var so the heal is a complete no-op and the test never mutates the operator's box.
            sub_env = {**os.environ, "WAVEFOUNDRY_SKIP_PYTHON_HEAL": "1"}
            result = subprocess.run(
                ["python3", str(SCRIPT_PATH), "--repo-root", str(repo_root)],
                cwd=PROJECT_ROOT,
                text=True,
                capture_output=True,
                check=False,
                env=sub_env,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

            # Owner-bound hosts resolve through their documented root signal;
            # root-cwd hosts keep explicit repository-relative commands.
            mod = _load_render_module()
            # Wave 1z822: pre-edit launchers fail closed; post-edit ones keep the plain form.
            expected_claude_command = mod.launcher_command(
                ".claude/hooks/pre-edit", "CLAUDE_PROJECT_DIR", fail_closed=True
            )
            expected_cursor_command = 'python3 ".cursor/hooks/after-file-edit.py"'
            expected_copilot_command = mod.launcher_command(".github/hooks/pre-tool-use", fail_closed=True)

            claude_settings = json.loads((repo_root / ".claude" / "settings.json").read_text(encoding="utf-8"))
            self.assertEqual(
                claude_settings["hooks"]["PreToolUse"][0]["hooks"][0]["command"],
                expected_claude_command,
            )

            # One managed coordinator handles main-session Stop.
            expected_stop_command = mod.launcher_command(
                ".claude/hooks/wf-stop", "CLAUDE_PROJECT_DIR"
            )
            self.assertEqual(
                claude_settings["hooks"]["Stop"][0]["hooks"][0]["command"],
                expected_stop_command,
            )
            # Stop only — SubagentStop would fire on every subagent completion (noise).
            self.assertNotIn("SubagentStop", claude_settings["hooks"])

            cursor_hooks = json.loads((repo_root / ".cursor" / "hooks.json").read_text(encoding="utf-8"))
            self.assertEqual(
                cursor_hooks["hooks"]["afterFileEdit"][0]["command"],
                expected_cursor_command,
            )

            copilot_hooks = json.loads((repo_root / ".github" / "hooks" / "hooks.json").read_text(encoding="utf-8"))
            self.assertEqual(
                copilot_hooks["hooks"]["preToolUse"][0]["bash"],
                expected_copilot_command,
            )
            self.assertEqual(
                copilot_hooks["hooks"]["preToolUse"][0]["powershell"],
                expected_copilot_command,
            )
            self.assertEqual(copilot_hooks["hooks"]["preToolUse"][0]["cwd"], ".")
            # Wave 1p7pm (1p7pb-adr): Junie MCP names the byte-identical `python` command on the
            # repo-relative server.py — never the bash .wavefoundry/bin/mcp-server wrapper.
            junie_mcp = json.loads((repo_root / ".junie" / "mcp" / "mcp.json").read_text(encoding="utf-8"))
            self.assertEqual(
                junie_mcp["mcpServers"]["wavefoundry"]["command"],
                "python3",
            )
            self.assertEqual(
                junie_mcp["mcpServers"]["wavefoundry"]["args"],
                ["../../.wavefoundry/framework/scripts/server.py"],
            )

            # Wave 1p7pm: only the `.py` body is rendered — the `.sh`/`.cmd` trampolines are retired.
            self.assertTrue((repo_root / ".claude" / "hooks" / "pre-edit.py").exists())
            self.assertFalse((repo_root / ".claude" / "hooks" / "pre-edit").exists())
            self.assertFalse((repo_root / ".claude" / "hooks" / "pre-edit.cmd").exists())
            self.assertTrue((repo_root / ".claude/hooks/wf-stop.py").is_file())
            for retired in ("session-capture.py", "context-efficiency-project.py"):
                self.assertFalse((repo_root / ".claude/hooks" / retired).exists())
            self.assertFalse((repo_root / ".claude" / "hooks" / "session-capture").exists())
            self.assertFalse((repo_root / ".claude" / "hooks" / "session-capture.cmd").exists())
            self.assertTrue((repo_root / ".cursor" / "hooks" / "framework-plan-warn.py").exists())
            self.assertFalse((repo_root / ".cursor" / "hooks" / "framework-plan-warn").exists())
            self.assertFalse((repo_root / ".wavefoundry" / "bin" / "register-codex-mcp").exists())
            self.assertFalse((repo_root / ".cursor" / "hooks" / "framework-plan-warn.cmd").exists())
            self.assertTrue((repo_root / ".github" / "hooks" / "post-tool-use.py").exists())
            self.assertFalse((repo_root / ".github" / "hooks" / "post-tool-use").exists())
            self.assertFalse((repo_root / ".github" / "hooks" / "post-tool-use.cmd").exists())
            self.assertFalse((repo_root / ".claude" / "hooks" / "pre-edit.sh").exists())
            self.assertFalse((repo_root / ".claude" / "hooks" / "pycache-cleanup.py").exists())
            self.assertFalse((repo_root / ".cursor" / "hooks" / "reformat.py").exists())
            self.assertFalse((repo_root / ".github" / "hooks" / "pre-tool-use.sh").exists())
            self.assertTrue((repo_root / ".github" / "workflows" / "ci.yml").exists())
            self.assertTrue((repo_root / ".git" / "hooks" / "pre-push").exists())
            self.assertIn(
                "def read_payload_text()",
                (repo_root / ".claude" / "hooks" / "pre-edit.py").read_text(encoding="utf-8"),
            )
            self.assertIn(
                'GUARD_OVERRIDES = REPO_ROOT / ".wavefoundry" / "guard-overrides.json"',
                (repo_root / ".claude" / "hooks" / "pre-edit.py").read_text(encoding="utf-8"),
            )
            post_edit = (repo_root / ".claude" / "hooks" / "post-edit.py").read_text(encoding="utf-8")
            # 1p4ww: the reindex hook is a single bare project spawn (framework seeds/README
            # fold into the project docs index) — no separate framework-index reindex.
            self.assertIn("maybe_trigger_reindex", post_edit)
            self.assertNotIn("--index-dir", post_edit)
            self.assertNotIn("should_reindex_framework", post_edit)
            # Wave 1p7pm/1p802 (1p7pb-adr): the body ACTIVATES the tool venv in-process first-line via
            # the single `venv_bootstrap` resolver — no rendered `_venv_python_path` resolver remains, no
            # re-exec. Wave 1p8pe: inner spawns now resolve the interpreter via hook_python() (the
            # console-free pythonw.exe on Windows, else sys.executable; the re-spawned script
            # self-activates the venv).
            # Change 1zrag: with the setup allowance, so a stale venv degrades the hook instead of exiting.
            self.assertIn("activate_tool_venv(allow_version_mismatch=True)", post_edit)
            self.assertNotIn("reexec_into_tool_venv", post_edit)
            self.assertIn("import venv_bootstrap", post_edit)
            self.assertNotIn("_venv_python_path", post_edit)
            self.assertIn("python_exec = hook_python()", post_edit)
            self.assertIn("return sys.executable", post_edit)  # hook_python()'s POSIX/unavailable fallback
            # Wave 1p35d (1p35n, AC-9): the rendered hook helper source must no longer
            # contain the dead `maybe_cleanup_pycache` helper or its `shutil` dependency.
            # The previous third hook was never actually wired in any host's settings,
            # but the helper code shipped in every rendered hook regardless. Verify it's
            # gone across every rendered hook file, not just one.
            rendered_hooks = [
                repo_root / ".claude" / "hooks" / "pre-edit.py",
                repo_root / ".claude" / "hooks" / "post-edit.py",
                repo_root / ".claude" / "hooks" / "simulate-hooks.py",
                repo_root / ".cursor" / "hooks" / "after-file-edit.py",
                repo_root / ".cursor" / "hooks" / "docs-lint.py",
                repo_root / ".cursor" / "hooks" / "framework-plan-warn.py",
                repo_root / ".cursor" / "hooks" / "seed-warn.py",
                repo_root / ".github" / "hooks" / "pre-tool-use.py",
                repo_root / ".github" / "hooks" / "post-tool-use.py",
            ]
            for path in rendered_hooks:
                if not path.exists():
                    continue
                body = path.read_text(encoding="utf-8")
                self.assertNotIn("maybe_cleanup_pycache", body, f"{path.name} still ships the retired pycache helper")
                self.assertNotIn("import shutil", body, f"{path.name} still imports shutil (only the pycache helper used it)")
                # Wave 1p7pm/1p802 (1p7pb-adr): EVERY rendered hook body must self-activate the tool
                # venv in-process first-line — no exceptions, and no leftover re-exec.
                self.assertIn(
                    "activate_tool_venv(allow_version_mismatch=True)", body,
                    f"{path.name} is missing the first-line venv activation",
                )
                self.assertNotIn("reexec_into_tool_venv", body, f"{path.name} still calls the removed re-exec")
                self.assertIn("import venv_bootstrap", body, f"{path.name} is missing the venv_bootstrap import")
            # 1sek8: the automatic reindex spawn covers ALL content — pin the
            # argument so a regression to the docs-only default (the historic
            # code-staleness vector) fails loudly.
            self.assertIn(
                "[python_exec, str(indexer), \"--root\", str(REPO_ROOT), \"--content\", \"all\"]",
                post_edit,
            )
            cursor_after = (repo_root / ".cursor" / "hooks" / "after-file-edit.py").read_text(encoding="utf-8")
            self.assertNotIn("_venv_python_path", cursor_after)
            # Wave 1p8pe: cursor gate spawns resolve the interpreter via hook_python() (windowless pythonw
            # on Windows, else sys.executable).
            self.assertIn("python_exec = hook_python()", cursor_after)
            self.assertIn("[python_exec, str(gate)]", cursor_after)
            claude_sim = (repo_root / ".claude" / "hooks" / "simulate-hooks.py").read_text(encoding="utf-8")
            self.assertNotIn("_venv_python_path", claude_sim)
            # Wave 1p8pe: simulate-hooks has no shared helpers (include_helpers=False) — it keeps the
            # sys.executable default and resolves a windowless interpreter inline.
            self.assertIn("python_exec = sys.executable", claude_sim)
            self.assertIn("windowless_pythonw()", claude_sim)
            self.assertIn("[python_exec, str(target)]", claude_sim)
            # Wave 1p6lp: the upgrade skill is registry-rendered as wf-upgrade
            # (standard SKILL.md with frontmatter); the old flat file is gone.
            self.assertFalse((repo_root / ".claude" / "skills" / "upgrade-wave.md").exists())
            upgrade_skill = (
                repo_root / ".claude" / "skills" / "wf-upgrade" / "SKILL.md"
            ).read_text(encoding="utf-8")
            self.assertIn("name: wf-upgrade", upgrade_skill)
            self.assertIn('wf_open_gate(gate="framework_edit_allowed")', upgrade_skill)
            self.assertIn('wf_close_gate(gate="framework_edit_allowed")', upgrade_skill)
            self.assertNotIn(".wavefoundry/guard-overrides.json", upgrade_skill)
            # Wave 1p88t: the skill's docs-gardener/docs-lint steps must give BOTH the POSIX `wf` and
            # the native-Windows `wf.cmd` forms (the bash `wf` shim does not run in cmd/PowerShell).
            self.assertIn("./.wavefoundry/bin/wf docs-lint", upgrade_skill)
            self.assertIn(".\\.wavefoundry\\bin\\wf.cmd docs-lint", upgrade_skill)
            self.assertIn("./.wavefoundry/bin/wf docs-gardener", upgrade_skill)
            self.assertIn(".\\.wavefoundry\\bin\\wf.cmd docs-gardener", upgrade_skill)
            # Wave 1p6lp: the rendered hook's maintenance guard covers the
            # wf- skill namespace on every skill host and no longer pins the
            # retired flat path; operator skills outside wf- stay unguarded.
            pre_edit_hook = (repo_root / ".claude" / "hooks" / "pre-edit.py").read_text(encoding="utf-8")
            self.assertIn('".claude/skills/wf-"', pre_edit_hook)
            self.assertIn('".codex/skills/wf-"', pre_edit_hook)
            self.assertIn('".agents/skills/wf-"', pre_edit_hook)
            self.assertNotIn(".claude/skills/upgrade-wave.md", pre_edit_hook)
            aiignore_text = (repo_root / ".aiignore").read_text(encoding="utf-8")
            self.assertIn(".wavefoundry/index/", aiignore_text)
            self.assertIn(".wavefoundry/framework/index/", aiignore_text)
            self.assertIn(".wavefoundry/*.lock", aiignore_text)
            self.assertIn(".wavefoundry/framework/*.lock", aiignore_text)
            self.assertNotIn(".wavefoundry/framework/seeds/*.prompt.md", aiignore_text)

            # Wave 1p7tz: the nine bash wrappers are retired — render_bin_launchers writes ONLY the
            # cross-OS `wf` (bash) + `wf.cmd` (Windows) shim pair dispatching to wf_cli.py.
            bin_dir = repo_root / ".wavefoundry" / "bin"
            wf = bin_dir / "wf"
            wf_cmd = bin_dir / "wf.cmd"
            self.assertTrue(wf.exists(), ".wavefoundry/bin/wf should be created")
            self.assertTrue(wf_cmd.exists(), ".wavefoundry/bin/wf.cmd should be created")
            # The nine retired wrappers must NOT be present.
            for retired in ("docs-lint", "docs-gardener", "wave-gate", "update-indexes",
                            "lifecycle-id", "wave-dashboard", "upgrade-wavefoundry",
                            "setup-wavefoundry", "mcp-server"):
                self.assertFalse((bin_dir / retired).exists(),
                                 f".wavefoundry/bin/{retired} must be retired (wave 1p7tz)")
            self.assertFalse((bin_dir / "wave_dashboard").exists(), "stale wave_dashboard should be removed")
            self.assertFalse((bin_dir / "register-codex-mcp").exists(), "register-codex-mcp should be removed")
            if os.name != "nt":
                self.assertTrue(os.access(wf, os.X_OK), "wf should be executable")
            wf_src = wf.read_text(encoding="utf-8")
            self.assertIn(".wavefoundry/framework/scripts/wf_cli.py", wf_src)


class RenderBinLaunchersTests(unittest.TestCase):
    """Wave 1p7tz: render_bin_launchers now emits ONLY the cross-OS `wf` (bash) + `wf.cmd` (Windows)
    shim pair dispatching to `wf_cli.py`; the nine individual bash wrappers are retired (hard cutover)."""

    RETIRED_WRAPPERS = (
        "docs-lint", "docs-gardener", "wave-gate", "update-indexes", "lifecycle-id",
        "wave-dashboard", "upgrade-wavefoundry", "setup-wavefoundry", "mcp-server",
    )

    def _load_rps(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("rps", SCRIPT_PATH)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod

    def test_renders_wf_shim_pair(self):
        # AC-2: `wf` (bash) + `wf.cmd` (Windows) are emitted and dispatch to wf_cli.py.
        rps = self._load_rps()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rps.render_bin_launchers(root)
            wf = root / ".wavefoundry" / "bin" / "wf"
            wf_cmd = root / ".wavefoundry" / "bin" / "wf.cmd"
            self.assertTrue(wf.exists())
            self.assertTrue(wf_cmd.exists())
            wf_src = wf.read_text(encoding="utf-8")
            wf_cmd_src = wf_cmd.read_text(encoding="utf-8")
            wf_bytes = wf.read_bytes()
            wf_cmd_bytes = wf_cmd.read_bytes()
        # AC-3: the bash shim uses the standardized `python3` command.
        self.assertIn("#!/usr/bin/env bash", wf_src)
        self.assertIn(".wavefoundry/framework/scripts/wf_cli.py", wf_src)
        self.assertIn('exec python3 "$REPO_ROOT/.wavefoundry/framework/scripts/wf_cli.py" "$@"', wf_src)
        self.assertNotIn('PYTHON="python"', wf_src)
        self.assertNotIn("WAVEFOUNDRY_VENV", wf_src)
        # The cmd shim launches the native interpreter resolved on PATH.
        self.assertIn("@echo off", wf_cmd_src)
        self.assertIn("wf_cli.py", wf_cmd_src)
        self.assertIn('for %%I in (python3.exe) do set "WF_PYTHON3=%%~$PATH:I"', wf_cmd_src)
        self.assertNotRegex(wf_cmd_src, r"(?mi)^(?:where\.exe|python(?:3)?)(?:\s|$)")
        self.assertIn('diagnose_python.ps1', wf_cmd_src)
        self.assertIn('exit /b %WF_EXIT%', wf_cmd_src)
        # Wave 1p7tz (newline fix): the line terminators are written VERBATIM regardless of the
        # rendering host's os.linesep. `wf.cmd` is CRLF (cmd.exe) with NO doubled CR; the `wf` bash
        # shim is pure LF (no CR — a CRLF shebang breaks git-bash/WSL2).
        self.assertIn(b"\r\n", wf_cmd_bytes)
        self.assertNotIn(b"\r\r", wf_cmd_bytes)  # no doubled CR (the newline=None translation bug)
        self.assertNotIn(b"\r", wf_bytes)  # bash shim has zero CR
        # The cmd comment must be ASCII-safe on legacy Windows codepages (no em-dash).
        self.assertNotIn("—".encode("utf-8"), wf_cmd_bytes)

    @unittest.skipUnless(os.name != "nt" and shutil.which("bash"), "requires POSIX bash")
    def test_public_wf_selects_its_owner_and_preserves_arguments(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve() / "project space '$()\n"
            foreign = Path(tmp) / "foreign"
            nested = root / "docs" / "nested"
            foreign.mkdir()
            nested.mkdir(parents=True)
            self._load_rps().render_bin_launchers(root)
            dispatcher = root / ".wavefoundry/framework/scripts/wf_cli.py"
            dispatcher.parent.mkdir(parents=True)
            dispatcher.write_text(
                "import json, os, sys\n"
                "print(json.dumps({'cwd':os.getcwd(),'args':sys.argv[1:]}))\n"
                "raise SystemExit(7 if '--probe-exit' in sys.argv else 0)\n")
            env = {**os.environ, "PATH": str(root / ".wavefoundry/bin") + os.pathsep + os.environ["PATH"]}
            for cwd in (root, nested, foreign):
                for args in (["setup"], ["setup", "--root", str(foreign / "explicit target")],
                             ["setup", "--root=" + str(foreign)], ["setup", "--help"],
                             ["setup", "--probe-exit"], ["--help"]):
                    with self.subTest(cwd=cwd, args=args):
                        before = sorted(str(p.relative_to(foreign)) for p in foreign.rglob("*"))
                        run = subprocess.run(["wf", *args], cwd=cwd, env=env,
                                             text=True, capture_output=True, timeout=10)
                        self.assertEqual(run.returncode, 7 if "--probe-exit" in args else 0, run.stderr)
                        observed = json.loads(run.stdout)
                        self.assertEqual(Path(observed["cwd"]), root)
                        self.assertEqual(observed["args"], args)
                        if cwd != root and args[0] == "setup":
                            self.assertIn("launcher working directory", run.stderr)
                            self.assertIn("explicit --root overrides", run.stderr)
                            self.assertEqual(len(run.stderr.splitlines()), 1)
                            self.assertLess(len(run.stderr), 2200)
                        else:
                            self.assertEqual(run.stderr, "")
                        self.assertEqual(sorted(str(p.relative_to(foreign)) for p in foreign.rglob("*")), before)

    @unittest.skipUnless(os.name != "nt" and shutil.which("bash"), "requires POSIX bash")
    def test_public_wf_refuses_missing_dispatcher_and_directory_failure_before_python(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp).resolve()
            root, foreign, probes = base / "owner", base / "foreign", base / "probes"
            root.mkdir()
            foreign.mkdir()
            probes.mkdir()
            self._load_rps().render_bin_launchers(root)
            marker = probes / "python-invoked"
            interpreter = probes / "python3"
            interpreter.write_text('#!/bin/sh\nprintf invoked > "$WF_TEST_MARKER"\n')
            interpreter.chmod(0o755)
            launcher = root / ".wavefoundry/bin/wf"
            env = {**os.environ, "PATH": str(probes) + os.pathsep + os.environ["PATH"],
                   "WF_TEST_MARKER": str(marker), "WF_TEST_ROOT": str(root)}
            dispatcher = root / ".wavefoundry/framework/scripts/wf_cli.py"
            for case in ("missing", "directory", "resolve_failure", "cd_failure"):
                with self.subTest(case=case):
                    if case == "directory":
                        dispatcher.mkdir(parents=True)
                    elif case == "resolve_failure":
                        dispatcher.rmdir()
                        dispatcher.write_text("must not execute")
                    prefix = ""
                    if case == "resolve_failure":
                        prefix = 'cd() { return 1; }; export -f cd; '
                    elif case == "cd_failure":
                        prefix = 'cd() { if [[ "$1" == "$WF_TEST_ROOT" ]]; then return 1; fi; builtin cd "$@"; }; export -f cd; '
                    run = subprocess.run(["bash", "-c", prefix + 'exec "$@"', "probe", str(launcher), "setup"],
                                         cwd=foreign, env=env, text=True, capture_output=True, timeout=10)
                    self.assertEqual(run.returncode, 2, run.stderr)
                    self.assertIn("cannot establish the launcher project directory", run.stderr)
                    self.assertEqual(run.stdout, "")
                    self.assertFalse(marker.exists(), "root refusal must precede any Python invocation")
                    self.assertEqual(list(foreign.iterdir()), [])

    @unittest.skipUnless(os.name != "nt" and shutil.which("bash"), "requires POSIX bash")
    def test_public_wf_bounds_notice_without_truncating_the_real_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve() / ("a" * 180) / ("b" * 180) / ("c" * 180)
            root.mkdir(parents=True)
            self._load_rps().render_bin_launchers(root)
            dispatcher = root / ".wavefoundry/framework/scripts/wf_cli.py"
            dispatcher.parent.mkdir(parents=True)
            dispatcher.write_text("import os, json\nprint(json.dumps(os.getcwd()))\n")
            run = subprocess.run([str(root / ".wavefoundry/bin/wf"), "setup"],
                                 cwd=tmp, text=True, capture_output=True, timeout=10)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertEqual(json.loads(run.stdout), str(root))
            self.assertIn("[path truncated]", run.stderr)
            self.assertLess(len(run.stderr), 2200)
            self.assertEqual(len(run.stderr.splitlines()), 1)

    def test_windows_owner_guards_precede_interpreter_and_preserve_dispatch(self):
        """Inspect the emitted cmd contract; no native Windows execution claim."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._load_rps().render_bin_launchers(root)
            lines = (root / ".wavefoundry/bin/wf.cmd").read_text().splitlines()
        self.assertIn("setlocal DisableDelayedExpansion", lines)
        owner = lines.index('for %%I in ("%~dp0..\\..") do set "REPO_ROOT=%%~fI"')
        guard = lines.index('if not exist "%REPO_ROOT%\\.wavefoundry\\framework\\scripts\\wf_cli.py" goto root_invalid')
        directory = lines.index('if exist "%REPO_ROOT%\\.wavefoundry\\framework\\scripts\\wf_cli.py\\" goto root_invalid')
        change = lines.index('cd /d "%REPO_ROOT%"')
        self.assertLess(owner, guard)
        self.assertLess(guard, directory)
        self.assertLess(directory, change)
        self.assertEqual(lines[change + 1], 'if errorlevel 1 goto root_invalid')
        self.assertEqual(lines[change + 2], 'if /i not "%CD%"=="%REPO_ROOT%" goto root_invalid')
        notice = next(i for i, line in enumerate(lines) if "launcher working directory" in line)
        first_probe = lines.index('"%WF_WHERE%" /q $PATH:python3.exe >nul 2>nul')
        self.assertLess(change + 2, notice)
        self.assertLess(notice, first_probe)
        self.assertIn('"%REPO_ROOT:~0,512%"', lines[notice])
        self.assertTrue(lines[notice].endswith('1>&2'))
        self.assertIn('"%WF_PYTHON3%" "%REPO_ROOT%\\.wavefoundry\\framework\\scripts\\wf_cli.py" %*', lines)
        refusal = lines[lines.index(':root_invalid') + 1:]
        self.assertIn("Setup was not started", refusal[0])
        self.assertEqual(refusal[1], "exit /b 2")

    def test_wf_cmd_hints_only_when_python_cannot_start(self):
        # Wave 1z2m8: ordinary non-zero exits pass through with no Python hint.
        rps = self._load_rps()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rps.render_bin_launchers(root)
            rendered = (root / ".wavefoundry" / "bin" / "wf.cmd").read_bytes()
        lines = rendered.decode("utf-8").split("\r\n")
        success = lines.index('if "%WF_EXIT%"=="0" exit /b 0')
        probe = lines.index('"%WF_PYTHON3%" -c "import sys" >nul 2>nul', success)
        passthrough = lines.index('if "%ERRORLEVEL%"=="0" exit /b %WF_EXIT%')
        hint = next(i for i, line in enumerate(lines) if "could not start" in line)
        self.assertLess(success, probe)
        self.assertLess(probe, passthrough)
        self.assertLess(passthrough, hint)
        # No parenthesised block (it would expand %ERRORLEVEL% before the probe) and
        # no `if errorlevel` for the probe (a negative NTSTATUS would pass it).
        body = rendered.decode("utf-8").split(":python_missing")[0]
        self.assertNotIn("(\r\n", body)
        self.assertNotIn("EnableDelayedExpansion", body)
        # The checked-in launcher is the rendered one.
        self.assertEqual((PROJECT_ROOT / "bin" / "wf.cmd").read_bytes(), rendered)

    def test_windowsapps_selected_placeholder_has_one_silent_preflight_and_remedy(self):
        """Simulate rendered branch selection; this does not qualify cmd.exe execution."""
        rps = self._load_rps()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rps.render_bin_launchers(root)
            lines = (root / '.wavefoundry/bin/wf.cmd').read_text().splitlines()
        select = next(line for line in lines if line.startswith('if /i "%WF_PYTHON3:'))
        import re
        selection = re.fullmatch(r'if /i "%WF_PYTHON3:~-(\d+)%"=="([^"]+)" goto python_alias_probe', select)
        self.assertIsNotNone(selection)
        suffix_length, expected = int(selection[1]), selection[2]
        self.assertEqual(expected, r'\WindowsApps\python3.exe')
        self.assertEqual(suffix_length, len(expected))
        probe_block = lines[lines.index(':python_alias_probe') + 1:lines.index(':python_launch')]
        self.assertEqual(probe_block[0], '"%WF_PYTHON3%" -c "import sys" >nul 2>nul')
        self.assertEqual(probe_block[1], 'if "%ERRORLEVEL%"=="0" goto python_launch')
        self.assertEqual(probe_block[-1], 'exit /b 2')
        remedies = [line for line in probe_block if line.startswith('echo ')]
        self.assertEqual(len(remedies), 1)
        self.assertIn('Disable the Python/Python3 App execution aliases', remedies[0])
        self.assertIn('real Python 3.11 or newer python3 on PATH', remedies[0])
        self.assertNotIn('admin', remedies[0].lower())
        fixtures = [(r'C:\Users\Some User\AppData\Local\Microsoft\WindowsApps\python3.exe', True),
                    (r'D:\Redirected Profile\WindowsApps\python3.exe', True),
                    (r'C:\USERS\SOMEUS~1\APPDATA\LOCAL\MICROS~1\WINDOWSAPPS\PYTHON3.EXE', True),
                    (r'C:\Approved Python\python3.exe', False),
                    (r'C:\Other\WindowsApps\python3.exe', True),
                    (r'C:\Other\NotWindowsApps\python3.exe', False),
                    (r'C:\Other\WindowsApps\python3.exe.old', False),
                    (r'C:\Other\WINDOW~1\python3.exe', False),
                    (r'C:\Approved Python\python3.cmd', False)]
        for selected, alias in fixtures:
            with self.subTest(selected=selected):
                self.assertEqual(selected[-suffix_length:].lower() == expected.lower(), alias)
        # Real-interpreter success still reaches the dispatcher without any -c probe.
        normal_path = lines[lines.index('goto python_launch'):lines.index(':python_alias_probe')]
        self.assertEqual(normal_path, ['goto python_launch'])
        self.assertIn('if not defined WF_PYTHON3 goto python_missing', lines)
        self.assertIn('if "%WF_EXIT%"=="0" exit /b 0', lines)

    def test_windows_interpreter_discovery_uses_system_helper_or_path_only_builtins(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._load_rps().render_bin_launchers(root)
            lines = (root / ".wavefoundry/bin/wf.cmd").read_text().splitlines()
        lookup = lines[lines.index(":root_ready") + 1:lines.index(":python_alias_probe")]
        self.assertEqual(lookup[:8], [
            'set "WF_WHERE="',
            'if not defined SystemRoot goto python_find_on_path',
            'if not exist "%SystemRoot%\\System32\\where.exe" goto python_find_on_path',
            'if exist "%SystemRoot%\\System32\\where.exe\\" goto python_find_on_path',
            'set "WF_WHERE=%SystemRoot%\\System32\\where.exe"',
            '"%WF_WHERE%" /q $PATH:python3.exe >nul 2>nul',
            'if "%ERRORLEVEL%"=="1" goto python_missing',
            'if not "%ERRORLEVEL%"=="0" set "WF_WHERE="',
        ])
        start = lookup.index(":python_find_on_path")
        self.assertEqual(lookup[start + 1:start + 5], [
            'set "WF_PYTHON3="',
            'for %%I in (python3.exe) do set "WF_PYTHON3=%%~$PATH:I"',
            'if not defined WF_PYTHON3 goto python_missing',
            'if exist "%WF_PYTHON3%\\" goto python_missing',
        ])
        missing = lines[lines.index(":python_missing") + 1:lines.index(":root_invalid")]
        self.assertIn("required python3 command was not found on PATH", missing[0])
        self.assertIn('if not defined WF_WHERE goto python_hint_on_path', missing)
        self.assertIn('"%WF_WHERE%" $PATH:python.exe 1>&2 2>nul', missing)
        fallback = missing.index(":python_hint_on_path")
        self.assertEqual(missing[fallback + 1], 'for %%I in (python.exe) do if not "%%~$PATH:I"=="" echo "%%~$PATH:I" 1>&2')
        self.assertEqual(missing[-1], "exit /b 2")

    def test_retired_wrappers_not_rendered(self):
        # AC-2: none of the nine individual bash wrappers is written; a re-render removes any present.
        rps = self._load_rps()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bin_dir = root / ".wavefoundry" / "bin"
            bin_dir.mkdir(parents=True, exist_ok=True)
            # Simulate a pre-cutover install: the old wrappers exist on disk.
            for name in self.RETIRED_WRAPPERS:
                (bin_dir / name).write_text("#!/usr/bin/env bash\nlegacy\n", encoding="utf-8")
            rps.render_bin_launchers(root)
            for name in self.RETIRED_WRAPPERS:
                self.assertFalse((bin_dir / name).exists(),
                                 f"retired wrapper {name} must be removed on re-render")
            # Only the wf shim pair remains (plus any unrelated files the test didn't create).
            self.assertTrue((bin_dir / "wf").exists())
            self.assertTrue((bin_dir / "wf.cmd").exists())

    def test_wf_executable(self):
        if os.name == "nt":
            self.skipTest("executable bit not applicable on Windows")
        rps = self._load_rps()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rps.render_bin_launchers(root)
            self.assertTrue(os.access(root / ".wavefoundry" / "bin" / "wf", os.X_OK))

    def test_render_bin_launchers_is_idempotent(self):
        rps = self._load_rps()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rps.render_bin_launchers(root)
            first_wf = (root / ".wavefoundry" / "bin" / "wf").read_text(encoding="utf-8")
            rps.render_bin_launchers(root)
            second_wf = (root / ".wavefoundry" / "bin" / "wf").read_text(encoding="utf-8")
        self.assertEqual(first_wf, second_wf)

    def test_render_bin_launchers_removes_stale_windows_upgrade_wrapper(self):
        rps = self._load_rps()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            stale = root / ".wavefoundry" / "bin" / "upgrade-wavefoundry.bat"
            stale.parent.mkdir(parents=True, exist_ok=True)
            stale.write_text("stale\n", encoding="utf-8")
            rps.render_bin_launchers(root)
            self.assertFalse(stale.exists())


class WriteTextNewlineFidelityTests(unittest.TestCase):
    """Wave 1p7tz (MAJOR review fix): `write_text` must write embedded line terminators VERBATIM,
    regardless of the rendering host's os.linesep. The default `Path.write_text` (newline=None)
    translates every `\\n` → os.linesep on write, which on native Windows doubles the CR in the
    CRLF-embedded `wf.cmd` (`\\r\\r\\n`) and gives CRLF shebangs to the LF bash/`.py` surfaces — both
    corrupt the re-render. `write_text` opens with newline="" to disable translation."""

    def _load_rps(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("rps", SCRIPT_PATH)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod

    def test_crlf_string_written_verbatim(self):
        rps = self._load_rps()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "cmd.txt"
            rps.write_text(path, "a\r\nb\r\n", root=Path(tmp))
            self.assertEqual(path.read_bytes(), b"a\r\nb\r\n")  # no doubling, no translation

    def test_lf_string_written_verbatim(self):
        rps = self._load_rps()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bash.sh"
            rps.write_text(path, "a\nb\n", root=Path(tmp))
            self.assertEqual(path.read_bytes(), b"a\nb\n")  # stays LF even if os.linesep is \r\n

    def test_write_text_survives_patched_linesep(self):
        # Even if os.linesep were "\r\n" (Windows), newline="" must keep the bytes exact.
        rps = self._load_rps()
        with tempfile.TemporaryDirectory() as tmp, patch.object(rps.os, "linesep", "\r\n"):
            lf = Path(tmp) / "lf"
            crlf = Path(tmp) / "crlf"
            rps.write_text(lf, "x\ny\n", root=Path(tmp))
            rps.write_text(crlf, "x\r\ny\r\n", root=Path(tmp))
            self.assertEqual(lf.read_bytes(), b"x\ny\n")
            self.assertEqual(crlf.read_bytes(), b"x\r\ny\r\n")


class MergeMcpServerTests(unittest.TestCase):
    """Unit tests for _merge_mcp_server, render_cursor_mcp_json, render_mcp_json, render_junie_mcp_json."""

    def _load_rps(self):
        import importlib.util, sys
        spec = importlib.util.spec_from_file_location("rps", SCRIPT_PATH)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod

    def test_render_cursor_mcp_json_creates_stanza(self):
        rps = self._load_rps()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rps.render_cursor_mcp_json(root)
            data = json.loads((root / ".cursor" / "mcp.json").read_text(encoding="utf-8"))
        wf = data["mcpServers"]["wavefoundry"]
        self.assertEqual(wf["type"], "stdio")
        # Wave 1p7pm (1p7pb-adr): byte-identical `python` on the repo-relative server.py.
        self.assertEqual(wf["command"], "python3")
        self.assertEqual(wf["args"], [".wavefoundry/framework/scripts/server.py"])
        self.assertEqual(wf["cwd"], "${workspaceFolder}")

    def test_render_cursor_mcp_json_preserves_existing_servers(self):
        rps = self._load_rps()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cursor_dir = root / ".cursor"
            cursor_dir.mkdir()
            (cursor_dir / "mcp.json").write_text(
                json.dumps({"mcpServers": {"other-tool": {"command": "node", "args": ["other.js"]}}}),
                encoding="utf-8",
            )
            rps.render_cursor_mcp_json(root)
            data = json.loads((cursor_dir / "mcp.json").read_text(encoding="utf-8"))
        # Pre-existing entry preserved
        self.assertIn("other-tool", data["mcpServers"])
        self.assertEqual(data["mcpServers"]["other-tool"]["command"], "node")
        # Wavefoundry entry written (wave 1p7pm: byte-identical `python` command)
        self.assertEqual(data["mcpServers"]["wavefoundry"]["command"], "python3")

    def test_render_mcp_json_uses_python_command(self):
        rps = self._load_rps()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rps.render_mcp_json(root)
            data = json.loads((root / ".mcp.json").read_text(encoding="utf-8"))
        wf = data["mcpServers"]["wavefoundry"]
        self.assertEqual(wf["command"], "python3")
        # 1v7a2 AC-1: the stanza NAMES the server, it does not carry a program.
        # An inline `python3 -c` launcher shipped here between 1tj0l and 1v7a2;
        # a Git-tracked config that executes a code string reads as a
        # code-execution surface to enterprise security tooling, and the
        # cwd exposure it closed was recorded as latent in 1tjjl-bug.
        self.assertEqual(wf["args"], [".wavefoundry/framework/scripts/server.py"])
        self.assertNotIn("-c", wf["args"])
        for arg in wf["args"]:
            self.assertNotIn("runpy", arg)
            self.assertNotIn("CLAUDE_PROJECT_DIR", arg)

    def test_render_migrates_an_existing_inline_stanza(self):
        """1v7a2 AC-5: already-installed repositories must be MIGRATED.

        This is the operator's actual problem: without it, every repository that
        installed between waves 1tj0l and 1v7a2 keeps the flagged stanza
        forever. The failure mode to exclude is a merge that leaves the inline
        program in place beside the new args, so the assertion is on the whole
        args list plus an explicit absence of the program text.
        """
        rps = self._load_rps()
        inline = (
            "import os,runpy; runpy.run_path(os.path.join("
            "os.environ['CLAUDE_PROJECT_DIR'], '.wavefoundry', 'framework', "
            "'scripts', 'server.py'), run_name='__main__')"
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".mcp.json").write_text(
                json.dumps({"mcpServers": {
                    "wavefoundry": {"command": "python3", "args": ["-c", inline]},
                    "my-other-server": {"command": "npx", "args": ["-y", "my-pkg"]},
                }}),
                encoding="utf-8",
            )
            rps.render_mcp_json(root)
            raw = (root / ".mcp.json").read_text(encoding="utf-8")
            data = json.loads(raw)
        self.assertEqual(
            data["mcpServers"]["wavefoundry"]["args"],
            [".wavefoundry/framework/scripts/server.py"],
        )
        self.assertNotIn("runpy", raw)
        # A foreign server in the same file is still not ours to touch.
        self.assertEqual(data["mcpServers"]["my-other-server"]["args"], ["-y", "my-pkg"])

    def test_render_mcp_json_embeds_no_absolute_path(self):
        """1v7a2 AC-2, preserving 1tjjl-bug Requirement 2: every distributed MCP
        registration is Git-tracked, so no machine path may enter it. Asserted
        against a root whose absolute path is known, so a renderer that
        interpolated it would be caught rather than merely looking relative."""
        rps = self._load_rps()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rps.render_mcp_json(root)
            data = json.loads((root / ".mcp.json").read_text(encoding="utf-8"))
        wf = data["mcpServers"]["wavefoundry"]
        for arg in wf["args"]:
            self.assertNotIn(str(root), arg)
            self.assertFalse(arg.startswith("/"), arg)
            self.assertNotRegex(arg, r"^[A-Za-z]:[\\/]")

    def test_render_mcp_json_matches_the_other_path_naming_hosts(self):
        """1v7a2 AC-6: five registrations, one idiom. Antigravity and Codex
        already ship this exact argument with no working-directory anchor, so
        pinning the correspondence is what stops Claude drifting into a sixth
        shape the next time cwd independence looks attractive."""
        rps = self._load_rps()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rps.render_mcp_json(root)
            rps.render_antigravity_mcp_json(root)
            claude = json.loads((root / ".mcp.json").read_text(encoding="utf-8"))
            antigravity = json.loads(
                (root / ".agents" / "mcp_config.json").read_text(encoding="utf-8")
            )
        self.assertEqual(
            claude["mcpServers"]["wavefoundry"]["args"],
            antigravity["mcpServers"]["wavefoundry"]["args"],
        )

    def test_render_mcp_json_preserves_existing_servers(self):
        rps = self._load_rps()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".mcp.json").write_text(
                json.dumps({"mcpServers": {"my-other-server": {"command": "npx", "args": ["-y", "my-pkg"]}}}),
                encoding="utf-8",
            )
            rps.render_mcp_json(root)
            data = json.loads((root / ".mcp.json").read_text(encoding="utf-8"))
        self.assertIn("my-other-server", data["mcpServers"])
        self.assertIn("wavefoundry", data["mcpServers"])

    def _run_claude_stanza(self, cwd: Path, root: Path):
        """Execute the rendered Claude stanza from *cwd*, serving *root*."""
        rps = self._load_rps()
        rps.render_mcp_json(root)
        stanza = json.loads(
            (root / ".mcp.json").read_text(encoding="utf-8")
        )["mcpServers"]["wavefoundry"]
        env = dict(os.environ)
        env["CLAUDE_PROJECT_DIR"] = str(root)
        return subprocess.run(
            [stanza["command"], *stanza["args"]],
            cwd=cwd,
            env=env,
            text=True,
            capture_output=True,
            check=False,
        )

    def _seed_owner_tree(self, tmp: str):
        root = Path(tmp) / "outer"
        nested = root / "nested" / "work"
        server = root / ".wavefoundry" / "framework" / "scripts" / "server.py"
        server.parent.mkdir(parents=True)
        nested.mkdir(parents=True)
        server.write_text("print('outer-server')\n", encoding="utf-8")
        return root, nested

    def test_claude_mcp_stanza_runs_owner_server_from_the_repository_root(self):
        """1v7a2: the SUPPORTED contract, executed rather than assumed.

        This replaces a test that asserted the stanza also worked from a nested
        cwd. Wave 1tj0l bought that with an inline `python3 -c` launcher, and
        1v7a2 gave it back deliberately: a Git-tracked config carrying a program
        is flagged by enterprise security tooling, while the cwd exposure it
        closed was recorded as latent in 1tjjl-bug. Repository-root launch is
        what MCP clients do and what three other hosts already rely on.
        """
        with tempfile.TemporaryDirectory() as tmp:
            root, _nested = self._seed_owner_tree(tmp)
            result = self._run_claude_stanza(root, root)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "outer-server")

    def test_claude_mcp_stanza_fails_loudly_from_a_nested_cwd(self):
        """1v7a2: the re-accepted limitation, pinned so it stays HONEST.

        The point is not that a nested cwd fails; it is that it fails at
        startup, before the server runs, so the failure mode is a missing file
        rather than a server that starts and serves the WRONG repository.
        `_discover_root` never executes, so mis-rooting is impossible. If a
        future change ever made this path start successfully against some other
        root, that would be the dangerous outcome and this test would catch it.
        """
        with tempfile.TemporaryDirectory() as tmp:
            root, nested = self._seed_owner_tree(tmp)
            result = self._run_claude_stanza(nested, root)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("No such file or directory", result.stderr)
        # Never a silent success against a different tree.
        self.assertNotIn("outer-server", result.stdout)

    def test_render_junie_mcp_json_uses_python_command(self):
        # Wave 1p7pm (1p7pb-adr): Junie MCP names the byte-identical `python` command on the
        # repo-relative server.py — never the bash .wavefoundry/bin/mcp-server wrapper.
        rps = self._load_rps()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rps.render_junie_mcp_json(root)
            data = json.loads((root / ".junie" / "mcp" / "mcp.json").read_text(encoding="utf-8"))
        wf = data["mcpServers"]["wavefoundry"]
        self.assertEqual(wf["command"], "python3")
        self.assertEqual(wf["args"], ["../../.wavefoundry/framework/scripts/server.py"])

    def test_merge_mcp_server_is_idempotent(self):
        rps = self._load_rps()
        stanza = {"command": "python3", "args": ["server.py", "--root", "."]}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / ".mcp.json"
            rps._merge_mcp_server(target, stanza, root=root)
            first = target.read_text(encoding="utf-8")
            rps._merge_mcp_server(target, stanza, root=root)
            second = target.read_text(encoding="utf-8")
        self.assertEqual(first, second)

    def test_render_antigravity_mcp_json_uses_python_command(self):
        rps = self._load_rps()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rps.render_antigravity_mcp_json(root)
            data = json.loads((root / ".agents" / "mcp_config.json").read_text(encoding="utf-8"))
        wf = data["mcpServers"]["wavefoundry"]
        self.assertEqual(wf["command"], "python3")
        self.assertEqual(wf["args"], [".wavefoundry/framework/scripts/server.py"])


def _waves_dir(root: Path) -> Path:
    """The configured live waves root under ``root`` (the shipped layout, or a
    profile's); the hook reads the same ``record_paths`` constants."""
    from record_layout_support import RecordTreeBuilder

    return RecordTreeBuilder(root).waves_dir


def _write_active_record(wave_dir: Path) -> None:
    """An active record for ``wave_dir`` in the loaded profile's vocabulary."""
    import vocabulary_profile as vp

    (wave_dir / vp.RECORD_FILENAME).write_text(
        f"{vp.RECORD_TITLE}\nStatus: active\n{vp.ID_KEY}: `{wave_dir.name}`\n", encoding="utf-8"
    )


class SessionCaptureHookTests(unittest.TestCase):
    """The standalone capture task records progress without changing project history."""

    script = SCRIPT_PATH.with_name("stop_capture.py")

    def _run(self, cwd: Path):
        return subprocess.run(
            [sys.executable, "-B", str(self.script)],
            cwd=cwd, text=True, capture_output=True, input="{}", timeout=15,
        )

    def test_captures_active_wave_and_ac_progress(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            wave_dir = _waves_dir(root) / "1abc demo"
            wave_dir.mkdir(parents=True)
            _write_active_record(wave_dir)
            (wave_dir / "1abc-enh thing.md").write_text(
                "- [x] AC-1: done\n- [ ] AC-2: todo\n", encoding="utf-8"
            )
            res = self._run(root)
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            capture = root / ".wavefoundry" / "logs" / "last-session-capture.md"
            self.assertTrue(capture.exists())
            text = capture.read_text(encoding="utf-8")
            self.assertIn("1abc demo", text)
            self.assertIn("1/2", text)
            self.assertIn("memory candidate", text)

    def _run_with_layout(self, cwd: Path, **layout):
        # Set record_paths constants before the capture task imports the module.
        from record_layout_support import layout_prelude

        code = "\n".join([
            layout_prelude(**layout),
            "import runpy",
            f"sys.argv = [{str(self.script)!r}]",
            f"runpy.run_path({str(self.script)!r}, run_name='__main__')",
        ])
        return subprocess.run(
            ["python3", "-B", "-c", code],
            cwd=str(cwd), text=True, capture_output=True, input="{}", timeout=15,
        )

    def test_captures_a_nested_wave_through_the_shared_discovery(self) -> None:
        # Finding `cycle2-adjacent-gaps` (e): the hook walks through
        # `record_paths.discover_wave_dirs`, so a wave one level deeper is
        # found under NESTED=True (a flat `iterdir` would report no wave).
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            wave_dir = _waves_dir(root) / "team" / "1abc nested"
            wave_dir.mkdir(parents=True)
            _write_active_record(wave_dir)
            (wave_dir / "1abc-enh thing.md").write_text("- [x] AC-1: done\n", encoding="utf-8")
            res = self._run_with_layout(root, nested=True)
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            text = (root / ".wavefoundry" / "logs" / "last-session-capture.md").read_text(encoding="utf-8")
            self.assertIn("1abc nested", text)
            self.assertIn("1/1", text)
            flat = self._run_with_layout(root, nested=False)
            self.assertEqual(flat.returncode, 0, flat.stdout + flat.stderr)
            self.assertIn("No active wave", (root / ".wavefoundry" / "logs" / "last-session-capture.md").read_text())

    def test_no_active_wave_is_clean_exit(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            _waves_dir(root).mkdir(parents=True)
            res = self._run(root)
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            self.assertIn("No active wave", (root / ".wavefoundry" / "logs" / "last-session-capture.md").read_text())

    def test_not_a_repo_is_fail_safe(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            # No docs/waves and no .wavefoundry: must still exit 0, never raise.
            res = self._run(Path(d).resolve())
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)

    def test_never_writes_memory_or_commits(self) -> None:
        # The capture source must not write memory files or invoke git commit.
        src = self.script.read_text(encoding="utf-8")
        self.assertNotIn("git commit", src)
        self.assertNotIn("/memory/", src)


class ContextEfficiencyStopHookTests(unittest.TestCase):
    """The shared projection task detaches its child from the Stop caller."""

    script = SCRIPT_PATH.with_name("stop_projection.py")

    def test_stop_adapter_uses_owner_root_when_cwd_is_outside_repo(self):
        with tempfile.TemporaryDirectory() as tmp:
            outer = Path(tmp).resolve()
            root = outer / "project"
            outside = outer / "outside"
            outside.mkdir()
            scripts = root / ".wavefoundry" / "framework" / "scripts"
            shutil.copytree(SCRIPT_PATH.parent, scripts,
                            ignore=shutil.ignore_patterns("tests", "__pycache__", "*.pyc", "benchmarks"))
            hook = scripts / self.script.name
            marker = root / ".wavefoundry" / "projection-ran"
            release = root / ".wavefoundry" / "release-projection"
            completed = root / ".wavefoundry" / "projection-completed"
            (scripts / "project_context_efficiency.py").write_text(
                "from pathlib import Path\n"
                "import sys\n"
                "import time\n"
                "root = Path(sys.argv[sys.argv.index('--root') + 1])\n"
                "(root / '.wavefoundry' / 'projection-ran').write_text('ok')\n"
                "while not (root / '.wavefoundry' / 'release-projection').exists():\n"
                "    time.sleep(0.01)\n"
                "(root / '.wavefoundry' / 'projection-completed').write_text('ok')\n",
                encoding="utf-8",
            )
            env = dict(os.environ)
            env.pop("CLAUDE_PROJECT_DIR", None)
            result = subprocess.run(
                [sys.executable, "-B", str(hook)],
                cwd=outside,
                env=env,
                input="{}",
                text=True,
                capture_output=True,
                timeout=3,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            deadline = time.monotonic() + 3
            while not marker.exists() and time.monotonic() < deadline:
                time.sleep(0.02)
            self.assertEqual(marker.read_text(encoding="utf-8"), "ok")
            self.assertFalse(
                completed.exists(),
                "the Stop adapter must return before the detached projector completes",
            )
            release.write_text("ok", encoding="utf-8")
            deadline = time.monotonic() + 3
            while not completed.exists() and time.monotonic() < deadline:
                time.sleep(0.02)
            self.assertEqual(completed.read_text(encoding="utf-8"), "ok")

    def test_session_capture_remains_projection_free(self):
        capture = SCRIPT_PATH.with_name("stop_capture.py").read_text(encoding="utf-8")
        adapter = self.script.read_text(encoding="utf-8")
        self.assertNotIn("project_context_efficiency.py", capture)
        self.assertIn("project_context_efficiency.py", adapter)
        self.assertIn("detach(worker", adapter)
        coordinator = SCRIPT_PATH.with_name("stop_coordinator.py").read_text(encoding="utf-8")
        self.assertIn("start_new_session", coordinator)
        self.assertIn("CREATE_NO_WINDOW", coordinator)


class ModernizationBriefingTests(unittest.TestCase):
    """Execute the shipped adapter without a framework install or plugin cache."""

    def setUp(self):
        self.mod = _load_render_module()
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.mod.render_platform_entrypoints(self.root, "claude")
        self.hook = self.root / ".claude/hooks/wf-modernization-briefing.py"
        self.settings = self.root / ".claude/settings.json"
        self.entry = next(
            entry for entry in json.loads(self.settings.read_bytes())["hooks"]["SubagentStart"]
            if "wf-modernization-briefing.py" in entry["hooks"][0]["command"]
        )

    def payload(self, agent="code-modernization:future-agent_42", **extra):
        return json.dumps({"hook_event_name": "SubagentStart", "agent_type": agent, **extra}).encode()

    def run_hook(self, payload, *, command=None):
        argv = shlex.split(command or self.entry["hooks"][0]["command"])
        env = dict(os.environ, CLAUDE_PROJECT_DIR=str(self.root),
                   PYTHONPYCACHEPREFIX=str(self.root / "must-not-create-cache"))
        env.pop("PYTHONDONTWRITEBYTECODE", None)
        result = subprocess.run(argv, input=payload, cwd=self.root, env=env,
                                capture_output=True, timeout=5, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, b"")
        return result.stdout

    def snapshot(self):
        return {str(p.relative_to(self.root)): (p.read_bytes(), stat.S_IMODE(p.stat().st_mode))
                for p in self.root.rglob("*") if p.is_file()}

    def test_configured_launcher_delivers_fixed_host_context(self):
        self.assertEqual(self.entry["hooks"][0]["timeout"], 5)
        self.assertIsNotNone(re.search(self.entry["matcher"], "code-modernization:new-specialist"))
        response = json.loads(self.run_hook(self.payload()))
        self.assertEqual(set(response), {"hookSpecificOutput"})
        context = response["hookSpecificOutput"]
        self.assertEqual(set(context), {"hookEventName", "additionalContext"})
        self.assertEqual(context["hookEventName"], "SubagentStart")
        self.assertIsInstance(context["additionalContext"], str)
        self.assertLess(len(context["additionalContext"]), 1400)
        second = self.run_hook(self.payload("code-modernization:another-agent", prompt="DO_NOT_ECHO_SECRET"))
        self.assertEqual(json.loads(second), response)
        self.assertNotIn(b"DO_NOT_ECHO_SECRET", second)

    def test_alternate_vocabulary_reaches_executed_briefing_without_renaming_seed(self):
        import vocabulary_profile as vp

        with patch.object(vp, 'ITEM_NAME', 'Proposal'):
            self.mod.render_platform_entrypoints(self.root, 'claude')
        context = json.loads(self.run_hook(self.payload()))['hookSpecificOutput']['additionalContext']
        self.assertIn('assigned proposal/ACs', context)
        self.assertNotIn('assigned change/ACs', context)
        self.assertIn('Wavefoundry modernization briefing', context)
        self.assertIn('.wavefoundry/framework/seeds/180-implement-spec.prompt.md', context)
        self.assertIn('docs/agents/investigator.md', context)

    def test_unrelated_misleading_and_malformed_payloads_are_silent(self):
        for agent in ("Explore", "modernization-planner", "code-modernization", "code-modernization:",
                      "other:code-modernization:agent", "my-code-modernization:agent",
                      "code-modernization:agent:other", "code-modernization:../agent",
                      "code-modernization:agent\n", "code-modernization:agent extra", None, 1, [], {}):
            with self.subTest(agent=agent):
                self.assertEqual(self.run_hook(self.payload(agent)), b"")
        for raw in (b"", b"{", b"[]", b"null", b"42", b'"text"', b"\xff", b"{}",
                    b"[" * 2000 + b"]" * 2000,
                    self.payload(hook_event_name="SubagentStop"),
                    b'{"agent_type":"code-modernization:agent"}'):
            with self.subTest(raw=raw[:80]):
                self.assertEqual(self.run_hook(raw), b"")

    def test_bounded_input_accepts_limit_and_silences_overflow(self):
        base = self.payload()
        at_limit = base + b" " * (16384 - len(base))
        self.assertTrue(self.run_hook(at_limit))
        self.assertEqual(self.run_hook(at_limit + b" "), b"")

    def test_configured_launcher_preserves_fixture_and_creates_no_bytecode(self):
        import vocabulary_profile as vp

        record = _waves_dir(self.root) / "example" / vp.RECORD_FILENAME
        for rel in (record, ".claude/settings.local.json",
                    "plugin/agents/agent.md", "transcript.jsonl", "lifecycle-state.json"):
            target = self.root / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("PRIVATE_FIXTURE_CONTENT", encoding="utf-8")
        before = self.snapshot()
        output = self.run_hook(self.payload(
            transcript_path=str(self.root / "transcript.jsonl"),
            cwd=str(self.root / "plugin"), instructions="write lifecycle-state.json",
        ))
        self.assertNotIn(b"PRIVATE_FIXTURE_CONTENT", output)
        self.assertNotIn(str(self.root).encode(), output)
        self.assertEqual(self.snapshot(), before)
        self.assertFalse((self.root / "must-not-create-cache").exists())

    def test_delivered_body_attempts_no_filesystem_children_or_network(self):
        # Read/compile and preload the hook's stdlib dependencies BEFORE auditing.
        # The audit records attempted I/O even if the hook catches the refusal.
        harness = '''
import io, json, re, sys
source = open(sys.argv[1], encoding="utf-8").read()
compiled = compile(source, sys.argv[1], "exec")
events = []
reads = []
original_stdin = sys.stdin
class BoundedInput:
    def read(self, size=-1):
        reads.append(size)
        if size < 0 or size > 16385:
            raise AssertionError("unbounded input read")
        return original_stdin.buffer.read(size)
class Input:
    buffer = BoundedInput()
sys.stdin = Input()
def audit(event, args):
    if event == "open" or event.startswith(("os.", "socket.", "subprocess.", "ctypes.")):
        events.append(event)
        raise OSError("unexpected hook I/O")
sys.addaudithook(audit)
exec(compiled, {"__name__": "__main__"})
print(json.dumps({"events": events, "reads": reads}), file=sys.stderr)
'''
        result = subprocess.run([sys.executable, "-B", "-c", harness, str(self.hook)],
                                input=self.payload(), cwd=self.root, capture_output=True,
                                timeout=5, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stderr), {"events": [], "reads": [16385]})
        self.assertEqual(json.loads(result.stdout), json.loads(self.run_hook(self.payload())))

    def test_reconciliation_preserves_custom_settings_and_one_owned_entry(self):
        existing = json.loads(self.settings.read_bytes())
        custom = {"matcher": ".*", "hooks": [{"type": "command", "command": "python custom.py"}]}
        # A mixed entry exercises preservation at command granularity.
        existing["hooks"]["SubagentStart"][0]["hooks"].extend(custom["hooks"])
        existing["hooks"]["SubagentStart"].append(custom)
        existing["hooks"]["Notification"] = [custom]
        existing["permissions"] = {"allow": ["Read"], "deny": ["Bash"]}
        existing["enabledPlugins"] = {"unrelated@market": True}
        existing["theme"] = "dark"
        self.settings.write_text(json.dumps(existing), encoding="utf-8")
        self.mod.render_platform_entrypoints(self.root, "claude")
        first = self.snapshot()
        actual = json.loads(self.settings.read_bytes())
        for key in ("permissions", "enabledPlugins", "theme"):
            self.assertEqual(actual[key], existing[key])
        self.assertEqual(actual["hooks"]["Notification"], [custom])
        self.assertIn(custom, actual["hooks"]["SubagentStart"])
        commands = [c for e in actual["hooks"]["SubagentStart"] for c in e["hooks"]]
        self.assertEqual(sum("wf-modernization-briefing.py" in c["command"] for c in commands), 1)
        self.assertEqual(sum(c["command"] == "python custom.py" for c in commands), 2)
        self.mod.render_platform_entrypoints(self.root, "claude")
        self.assertEqual(self.snapshot(), first)

    def test_other_hosts_do_not_consume_the_new_registry_entry_or_body(self):
        for host in ("cursor", "copilot", "windsurf", "junie", "antigravity", "codex"):
            with self.subTest(host=host), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp).resolve()
                self.mod.render_platform_entrypoints(root, host)
                before = {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()}
                without = tuple(h for h in self.mod.CLAUDE_HOOKS if h["name"] != "wf-modernization-briefing")
                with patch.object(self.mod, "CLAUDE_HOOKS", without), patch.object(
                    self.mod, "claude_modernization_briefing_source", side_effect=AssertionError("Claude-only")
                ):
                    self.mod.render_platform_entrypoints(root, host)
                after = {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()}
                self.assertEqual(after, before)
                self.assertFalse((root / ".claude").exists())

    def test_context_preserves_canonical_guidance_and_authority(self):
        context = json.loads(self.run_hook(self.payload()))["hookSpecificOutput"]["additionalContext"]
        for required in ("AGENTS.md", "180-implement-spec.prompt.md", "docs/agents/investigator.md",
                         "owned paths", "forbidden paths", "Investigation may precede readiness",
                         "repository stage gate", "actual available tools", "MCP first", "Gapfill:",
                         "coordinator", "no tools or permissions", "operator authorization"):
            self.assertIn(required, context)


class ClaudeHookSimulateParityTests(unittest.TestCase):
    """Wave 1p607: the simulate-hooks HOOKS map and the hooks rendered into
    .claude/settings.json must derive from one shared source so they cannot drift.
    Every Claude hook rendered into settings must be dry-runnable via simulate-hooks.
    """

    def setUp(self) -> None:
        self.mod = _load_render_module()

    def _settings_hook_names(self, settings: dict) -> set[str]:
        """Script basenames referenced by every hook entry in .claude/settings.json.
        """
        names: set[str] = set()
        for entries in settings.get("hooks", {}).values():
            for entry in entries:
                for hook in entry.get("hooks", []):
                    command = hook["command"]
                    for declared in self.mod.CLAUDE_HOOKS:
                        name = str(declared["name"])
                        if f"'{name}.py'" in command or f'/{name}.py"' in command:
                            names.add(name)
        return names

    def test_every_rendered_settings_hook_is_in_simulate_map(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            self.mod.render_claude_settings(root)
            settings = json.loads((root / ".claude" / "settings.json").read_text(encoding="utf-8"))

        rendered = self._settings_hook_names(settings)
        self.assertTrue(rendered, "expected at least one rendered Claude hook")

        simulate_src = self.mod.claude_simulate_hooks_source()
        for name in sorted(rendered):
            # The simulate HOOKS map keys each rendered hook by its script basename.
            self.assertIn(
                f'"{name}": REPO_ROOT / ".claude" / "hooks" / "{name}.py"',
                simulate_src,
                f"hook {name!r} is rendered into .claude/settings.json but is missing "
                f"from the simulate-hooks HOOKS map (drift)",
            )

    def test_stop_coordinator_is_simulatable(self) -> None:
        simulate_src = self.mod.claude_simulate_hooks_source()
        self.assertIn(
            '"wf-stop": REPO_ROOT / ".claude" / "hooks" / "wf-stop.py"',
            simulate_src,
            "the Stop coordinator must be present in the simulate HOOKS map",
        )


_STUB_INDEXER = """
from pathlib import Path


def docs_lint_hook_timeout_seconds(root):
    return 30.0


def mark_reindex_pending(index_dir):
    Path(index_dir).mkdir(parents=True, exist_ok=True)
    (Path(index_dir) / "pending-marked").write_text("1")


def should_coalesce_hook_reindex(index_dir):
    # Only maybe_trigger_reindex asks this; mark_reindex_pending_for never does.
    (Path(index_dir) / "coalesce-checked").write_text("1")
    return True


def consume_reindex_pending(index_dir):
    return False


def record_hook_reindex_spawn(index_dir):
    pass
"""


@unittest.skipIf(os.name == "nt", "POSIX shell and symlink fixture")
class RenderedEditHookPathTests(unittest.TestCase):
    """Wave 1z822: rendered edit hooks classify host paths through one resolver."""

    def setUp(self):
        self.mod = _load_render_module()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name).resolve()
        self.root = self.base / "repo"
        scripts = self.root / ".wavefoundry" / "framework" / "scripts"
        scripts.mkdir(parents=True)
        (self.root / ".wavefoundry" / "framework" / "seeds").mkdir()
        (self.root / "docs").mkdir()
        (scripts / "indexer.py").write_text(_STUB_INDEXER, encoding="utf-8")
        (scripts / "docs_lint.py").write_text(
            "import sys\nprint('docs-lint: stub failure')\nsys.exit(1)\n", encoding="utf-8")
        self.hooks = {
            ".claude/hooks/pre-edit.py": self.mod.claude_pre_edit_source(),
            ".claude/hooks/post-edit.py": self.mod.claude_post_edit_source(),
            ".github/hooks/post-tool-use.py": self.mod.copilot_post_tool_use_source(),
            ".github/hooks/pre-tool-use.py": self.mod.copilot_pre_tool_use_source(),
            ".cursor/hooks/after-file-edit.py": self.mod.cursor_after_file_edit_source(),
            ".windsurf/hooks/seed-protect.py": self.mod.windsurf_seed_protect_source(),
            ".windsurf/hooks/docs-lint.py": self.mod.windsurf_docs_lint_source(),
        }
        for rel, source in self.hooks.items():
            target = self.root / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(source, encoding="utf-8")
        for gate in ("seed-warn", "framework-plan-warn", "docs-lint"):
            (self.root / ".cursor" / "hooks" / f"{gate}.py").write_text(
                "import sys\nprint('gate warns')\nsys.exit(10)\n", encoding="utf-8")

    def _gates(self, seed=False, framework=False):
        (self.root / ".wavefoundry" / "guard-overrides.json").write_text(json.dumps({
            "seed_edit_allowed": {"enabled": seed},
            "framework_edit_allowed": {"enabled": framework},
        }), encoding="utf-8")

    def _run(self, rel, path):
        payload = json.dumps({"tool_input": {"file_path": str(path)}})
        return subprocess.run([sys.executable, str(self.root / rel)], input=payload, text=True,
                              capture_output=True, cwd=str(self.base), timeout=60)

    def _pending(self):
        marker = self.root / ".wavefoundry" / "index" / "pending-marked"
        found = marker.exists()
        if found:
            marker.unlink()
        return found

    def _case_insensitive(self):
        return os.path.exists(str(self.root).swapcase())

    def test_pre_edit_gates_every_spelling_of_a_guarded_path(self):
        seed = self.root / ".wavefoundry" / "framework" / "seeds" / "100-x.prompt.md"
        script = self.root / ".wavefoundry" / "framework" / "scripts" / "tool.py"
        link = self.base / "link-to-framework"
        link.symlink_to(self.root / ".wavefoundry" / "framework")
        spellings = [
            seed,
            "./.wavefoundry/framework/seeds/100-x.prompt.md",
            "docs/../.wavefoundry/framework/scripts/tool.py",
            script,
            link / "scripts" / "tool.py",
        ]
        if self._case_insensitive():
            spellings.append(Path(str(self.root) + "/.WAVEFOUNDRY/framework/scripts/tool.py"))
            spellings.append(Path(str(self.root).swapcase() + "/.wavefoundry/framework/scripts/tool.py"))
        self._gates()
        for spelling in spellings:
            with self.subTest(path=str(spelling)):
                self.assertEqual(self._run(".claude/hooks/pre-edit.py", spelling).returncode, 2)
        self._gates(seed=True, framework=True)
        for spelling in spellings:
            with self.subTest(path=str(spelling), gates="open"):
                self.assertEqual(self._run(".claude/hooks/pre-edit.py", spelling).returncode, 0)
        self._gates()
        outside = self.base / "elsewhere" / ".wavefoundry" / "framework" / "scripts" / "tool.py"
        self.assertEqual(self._run(".claude/hooks/pre-edit.py", outside).returncode, 0)
        self.assertEqual(self._run(".claude/hooks/post-edit.py", outside).returncode, 0)
        self.assertFalse(self._pending())

    def test_post_edit_reindexes_even_when_lint_or_a_gate_fails(self):
        doc = self.root / "docs" / "guide.md"
        claude = self._run(".claude/hooks/post-edit.py", doc)
        self.assertEqual(claude.returncode, 1)
        self.assertIn("stub failure", claude.stderr)
        self.assertTrue(self._pending())
        copilot = self._run(".github/hooks/post-tool-use.py", doc)
        self.assertEqual(copilot.returncode, 1)
        self.assertTrue(self._pending())
        cursor = self._run(".cursor/hooks/after-file-edit.py", doc)
        self.assertEqual(json.loads(cursor.stdout)["continue"], False)
        self.assertTrue(self._pending())

    def _launch(self, command, env_overrides=None, cwd=None):
        env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}
        env.update(env_overrides or {})
        return subprocess.run(command, shell=True, cwd=str(cwd or self.root), env=env,
                              capture_output=True, text=True, timeout=60).returncode

    def test_pre_edit_launchers_fail_closed_and_others_do_not(self):
        bodies = {
            ".claude/hooks/pre-edit.py": "raise RuntimeError('boom')\n",
            ".claude/hooks/wf-stop.py": "raise RuntimeError('boom')\n",
            ".github/hooks/pre-tool-use.py": "raise RuntimeError('boom')\n",
            ".windsurf/hooks/seed-protect.py": "raise RuntimeError('boom')\n",
        }
        for rel, body in bodies.items():
            (self.root / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.root / rel).write_text(body, encoding="utf-8")
        root_env = {"CLAUDE_PROJECT_DIR": str(self.root)}
        claude_pre = self.mod.launcher_command(".claude/hooks/pre-edit", "CLAUDE_PROJECT_DIR", fail_closed=True)
        claude_stop = self.mod.launcher_command(".claude/hooks/wf-stop", "CLAUDE_PROJECT_DIR")
        self.assertEqual(self._launch(claude_pre, root_env), 2)
        self.assertEqual(self._launch(claude_pre), 2)
        self.assertEqual(self._launch(claude_stop, root_env), 1)
        self.assertEqual(self._launch(claude_stop), 1)
        for rel_base in (".github/hooks/pre-tool-use", ".windsurf/hooks/seed-protect"):
            with self.subTest(launcher=rel_base):
                self.assertEqual(self._launch(self.mod.launcher_command(rel_base, fail_closed=True)), 2)
        (self.root / ".claude/hooks/pre-edit.py").write_text("raise SystemExit(0)\n", encoding="utf-8")
        self.assertEqual(self._launch(claude_pre, root_env), 0)
        settings = {}
        with patch.object(self.mod, "write_text", side_effect=lambda path, text, **kw: settings.update(json.loads(text))):
            self.mod.render_claude_settings(self.root)
        commands = {event: entries[0]["hooks"][0]["command"] for event, entries in settings["hooks"].items()}
        self.assertIn("os._exit(2)", commands["PreToolUse"])
        for event in ("PostToolUse", "Stop", "SessionStart"):
            self.assertNotIn("os._exit(2)", commands[event])

    # Wave 1z8ot (1z8op) -------------------------------------------------------------------------

    def _run_raw(self, rel, stdin):
        return subprocess.run([sys.executable, str(self.root / rel)], input=stdin, text=True,
                              capture_output=True, cwd=str(self.base), timeout=60)

    def _seed(self):
        return str(self.root / ".wavefoundry" / "framework" / "seeds" / "100-x.prompt.md")

    def test_claude_matcher_covers_every_edit_tool_in_settings_and_seeds(self):
        settings = {}
        with patch.object(self.mod, "write_text", side_effect=lambda path, text, **kw: settings.update(json.loads(text))):
            self.mod.render_claude_settings(self.root)
        expected = "Edit|Write|MultiEdit|NotebookEdit"
        self.assertNotIn("matcher", settings["hooks"]["PreToolUse"][0])
        self.assertEqual(settings["hooks"]["PostToolUse"][0]["matcher"], expected)
        seeds = PROJECT_ROOT / "framework" / "seeds"
        for name in ("050-agent-entry-surface-bootstrap.prompt.md", "160-upgrade-wavefoundry.prompt.md"):
            with self.subTest(seed=name):
                text = (seeds / name).read_text(encoding="utf-8")
                self.assertIn(expected, text)
                # No shorter Claude matcher survives anywhere in the seed.
                self.assertEqual(text.count("Edit|Write"), text.count(expected))

    def test_rendered_pre_subscription_dispatches_unknown_tools_and_preserves_project_hooks(self):
        settings_path = self.root / ".claude/settings.json"
        project_hook = {"type": "command", "command": "echo project-hook"}
        old_owned = {"type": "command", "command": self.mod.launcher_command(
            ".claude/hooks/pre-edit", "CLAUDE_PROJECT_DIR", fail_closed=True)}
        settings_path.write_text(json.dumps({"project_setting": True, "hooks": {
            "PreToolUse": [{"matcher": "Edit|Write|MultiEdit|NotebookEdit",
                            "hooks": [old_owned, project_hook]}]}}), encoding="utf-8")
        self.mod.render_claude_settings(self.root)
        first = settings_path.read_bytes()
        self.mod.render_claude_settings(self.root)
        self.assertEqual(settings_path.read_bytes(), first)
        settings = json.loads(first)
        self.assertTrue(settings["project_setting"])
        pre = settings["hooks"]["PreToolUse"]
        self.assertEqual(pre[0]["hooks"], [project_hook])
        owned = [entry for entry in pre if any(
            ".claude/hooks/pre-edit.py" in hook["command"] for hook in entry["hooks"])]
        self.assertEqual(len(owned), 1)
        self.assertNotIn("matcher", owned[0])

        # Model the documented host subscription, then execute its actual command.
        # Calling the generated body directly would miss a restrictive matcher.
        def selected(entry, name):
            matcher = entry.get("matcher")
            return matcher in (None, "", "*") or re.fullmatch(matcher, name) is not None

        self._gates()
        cases = [("fixture_future_edit", {"path": self._seed()}, 2),
                 ("fixture_future_edit", {}, 0),
                 ("Read", {"file_path": self._seed()}, 0),
                 ("Bash", {"command": "echo ignored"}, 0),
                 ("Edit", {"file_path": self._seed()}, 2)]
        for name, args, expected in cases:
            with self.subTest(tool=name, args=args):
                commands = [h["command"] for entry in owned if selected(entry, name)
                            for h in entry["hooks"]]
                self.assertEqual(len(commands), 1)
                env = dict(os.environ, CLAUDE_PROJECT_DIR=str(self.root))
                result = subprocess.run(commands[0], shell=True, cwd=self.base, env=env,
                                        input=json.dumps({"tool_name": name, "tool_input": args}),
                                        text=True, capture_output=True, timeout=60)
                self.assertEqual(result.returncode, expected, result.stderr)
                if name == "fixture_future_edit":
                    self.assertIn("COMPATIBILITY:", result.stderr)
                self.assertFalse(self._pending())
        post = settings["hooks"]["PostToolUse"]
        self.assertFalse(any(selected(entry, "fixture_future_edit") for entry in post))
        self.assertTrue(any(selected(entry, "Edit") for entry in post))

    def test_notebook_edit_of_a_seed_follows_the_seed_gate(self):
        # Claude Code's NotebookEdit tool takes `notebook_path` (its tool schema: "The absolute path
        # to the Jupyter notebook file to edit"), not `file_path`.
        payload = json.dumps({"tool_name": "NotebookEdit",
                              "tool_input": {"notebook_path": self._seed(), "new_source": "x"}})
        self._gates()
        self.assertEqual(self._run_raw(".claude/hooks/pre-edit.py", payload).returncode, 2)
        self._gates(seed=True, framework=True)
        self.assertEqual(self._run_raw(".claude/hooks/pre-edit.py", payload).returncode, 0)

    def test_claude_pre_edit_fails_closed_on_payloads_it_cannot_inspect(self):
        self._gates()
        pathless = [
            "", "   \n", "{not json", "[1, 2]", '"text"', "null",
            json.dumps({"tool_input": {}}),
            json.dumps({"tool_name": None, "tool_input": {}}),
        ] + [json.dumps({"tool_name": name, "tool_input": {"content": "x"}})
             for name in ("Edit", "Write", "MultiEdit", "NotebookEdit")]
        for stdin in pathless:
            with self.subTest(stdin=stdin):
                result = self._run_raw(".claude/hooks/pre-edit.py", stdin)
                self.assertEqual(result.returncode, 2)
                for key in ("tool_input.file_path", "tool_input.notebook_path", "tool_info.file_path"):
                    self.assertIn(key, result.stderr)
        # A non-edit tool with no path is allowed.
        bash = json.dumps({"tool_name": "Bash", "tool_input": {"command": "ls"}})
        self.assertEqual(self._run_raw(".claude/hooks/pre-edit.py", bash).returncode, 0)
        # Positive controls: an ordinary Write of a seed is blocked, of another path allowed.
        write_seed = json.dumps({"tool_name": "Write", "tool_input": {"file_path": self._seed()}})
        self.assertEqual(self._run_raw(".claude/hooks/pre-edit.py", write_seed).returncode, 2)
        write_doc = json.dumps({"tool_name": "Write", "tool_input": {"file_path": str(self.root / "src" / "a.py")}})
        self.assertEqual(self._run_raw(".claude/hooks/pre-edit.py", write_doc).returncode, 0)
        # Hooks that share the lenient load_payload are unchanged: unreadable stdin is not an error.
        for rel in (".claude/hooks/post-edit.py", ".github/hooks/post-tool-use.py",
                    ".windsurf/hooks/seed-protect.py", ".windsurf/hooks/docs-lint.py"):
            for stdin in ("", "{not json", "[1]"):
                with self.subTest(hook=rel, stdin=stdin):
                    self.assertEqual(self._run_raw(rel, stdin).returncode, 0)
        self.assertEqual(self.mod.hook_helpers().count("def load_payload("), 1)
        self.assertNotIn("load_payload_strict", self.mod.hook_helpers())

    def test_host_payload_fixtures_reach_the_gate(self):
        seed = self._seed()
        other = str(self.root / "src" / "app.py")
        self._gates()
        blocked_copilot = {
            # Copilot CLI and cloud agent: camelCase `toolName`, `toolArgs` as a JSON-encoded string
            # (https://docs.github.com/en/copilot/reference/hooks-reference;
            # https://github.com/github/copilot-cli/issues/3349); file writes are `create`/`edit`
            # with `toolArgs.path` (https://pkg.go.dev/github.com/Checkmarx/ast-cx-hooks/copilotcli).
            "cli edit": {"sessionId": "s", "timestamp": 1, "cwd": str(self.root), "toolName": "edit",
                         "toolArgs": json.dumps({"path": seed, "old_str": "a", "new_str": "b"})},
            "cli create": {"toolName": "create", "toolArgs": json.dumps({"path": seed, "file_text": "x"})},
            # The hooks reference allows `toolArgs: unknown`; an object form is read too.
            "cli edit object args": {"toolName": "edit", "toolArgs": {"path": seed}},
            # VS Code-compatible form: snake_case `tool_name`/`tool_input` (hooks reference above);
            # VS Code tools use camelCase `tool_input.filePath`
            # (https://github.com/good-enough-productions/vscode-copilot-expert/blob/main/docs/05-hooks.md).
            "vscode create_file": {"hook_event_name": "PreToolUse", "tool_name": "create_file",
                                   "tool_input": {"filePath": seed, "content": "x"}},
            # Model-facing tool names and input schemas: Copilot Chat extension source
            # (https://github.com/microsoft/vscode-copilot-chat, src/extension/tools/common/toolNames.ts
            # and package.json `languageModelTools`).
            "vscode notebook": {"tool_name": "edit_notebook_file", "tool_input": {"filePath": seed}},
            "vscode replace_string": {"tool_name": "replace_string_in_file", "tool_input": {
                "filePath": seed, "oldString": "a", "newString": "b"}},
            # The hooks reference names `str_replace_editor` without an input shape; this fixture
            # uses the CLI `path` key.
            "cli str_replace_editor": {"toolName": "str_replace_editor",
                                       "toolArgs": json.dumps({"command": "str_replace", "path": seed})},
            "vscode insert_edit_into_file": {"tool_name": "insert_edit_into_file",
                                             "tool_input": {"filePath": seed, "code": "x", "explanation": "e"}},
            "vscode multi_replace": {"tool_name": "multi_replace_string_in_file", "tool_input": {
                "explanation": "e",
                "replacements": [{"filePath": other, "oldString": "a", "newString": "b"},
                                 {"filePath": seed, "oldString": "a", "newString": "b"}]}},
            # Multi-file: `editFiles` sends `tool_input.files`, a captured payload in
            # https://humanwhocodes.com/blog/2026/05/vscode-agent-hooks/.
            "vscode editFiles": {"tool_name": "editFiles", "tool_input": {"files": [other, seed]}},
            # File-writing names listed by humanwhocodes (above) and
            # https://aridanemartin.dev/blog/vscode-copilot-hooks/; neither shows an input shape, so
            # these fixtures use the camelCase `filePath` (VS Code form) or `path` (CLI form).
            "cli write": {"toolName": "write", "toolArgs": json.dumps({"path": seed, "content": "x"})},
            "vscode createFile": {"tool_name": "createFile", "tool_input": {"filePath": seed, "content": "x"}},
            "vscode writeFile": {"tool_name": "writeFile", "tool_input": {"filePath": seed, "content": "x"}},
            # Anthropic's text editor tool takes `path`
            # (https://platform.claude.com/docs/en/agents-and-tools/tool-use/text-editor-tool).
            "str_replace_based_edit_tool": {"tool_name": "str_replace_based_edit_tool", "tool_input": {
                "command": "str_replace", "path": seed, "old_str": "a", "new_str": "b"}},
            # Wave 1zyb3 (1zxny): apply_patch names its paths on patch header lines.
            "cli apply_patch": {"toolName": "apply_patch", "toolArgs": json.dumps(
                {"input": f"*** Begin Patch\n*** Update File: {seed}\n@@\n-a\n+b\n*** End Patch\n"})},
        }
        for name, payload in blocked_copilot.items():
            with self.subTest(host="copilot", case=name):
                self.assertEqual(self._run_raw(".github/hooks/pre-tool-use.py", json.dumps(payload)).returncode, 2)
        self._gates(seed=True, framework=True)
        for name, payload in blocked_copilot.items():
            with self.subTest(host="copilot", case=name, gate="open"):
                self.assertEqual(self._run_raw(".github/hooks/pre-tool-use.py", json.dumps(payload)).returncode, 0)
        self._gates()
        # Every gated tool name has a blocked-seed fixture above.
        covered = {payload.get("toolName") or payload.get("tool_name") for payload in blocked_copilot.values()}
        self.assertEqual(set(self.mod.COPILOT_EDIT_TOOL_NAMES) - covered, set())
        # A multi-replace touching only non-gated paths is allowed with the gate closed.
        multi_other = {"tool_name": "multi_replace_string_in_file", "tool_input": {
            "explanation": "e", "replacements": [{"filePath": other, "oldString": "a", "newString": "b"}]}}
        self.assertEqual(self._run_raw(".github/hooks/pre-tool-use.py", json.dumps(multi_other)).returncode, 0)
        # Shell and read tools are never blocked, even when they name a gated path.
        for payload in ({"toolName": "bash", "toolArgs": json.dumps({"command": "cat " + seed})},
                        {"toolName": "view", "toolArgs": json.dumps({"path": seed})},
                        {"tool_name": "read_file", "tool_input": {"filePath": seed}}):
            with self.subTest(host="copilot", allowed=payload):
                self.assertEqual(self._run_raw(".github/hooks/pre-tool-use.py", json.dumps(payload)).returncode, 0)
        # An edit tool with unreadable args, or unparseable stdin, fails closed.
        for stdin in (json.dumps({"toolName": "edit", "toolArgs": "{broken"}), "not json"):
            with self.subTest(host="copilot", stdin=stdin):
                result = self._run_raw(".github/hooks/pre-tool-use.py", stdin)
                self.assertEqual(result.returncode, 2)
                self.assertIn("toolArgs", result.stderr)
        # Copilot post-tool-use now sees a CLI path too.
        doc = str(self.root / "docs" / "guide.md")
        post = self._run_raw(".github/hooks/post-tool-use.py",
                             json.dumps({"toolName": "edit", "toolArgs": json.dumps({"path": doc})}))
        self.assertEqual(post.returncode, 1)
        self.assertTrue(self._pending())
        # Windsurf pre_write_code: `tool_info.file_path` (https://docs.windsurf.com/windsurf/cascade/hooks,
        # now served at https://docs.devin.ai/desktop/cascade/hooks); notebooks and multi-file edits are
        # not expressible (one file per event).
        windsurf = {"agent_action_name": "pre_write_code", "trajectory_id": "t", "execution_id": "e",
                    "tool_info": {"file_path": seed, "edits": [{"old_string": "a", "new_string": "b"}]}}
        self.assertEqual(self._run_raw(".windsurf/hooks/seed-protect.py", json.dumps(windsurf)).returncode, 2)
        # Cursor afterFileEdit: top-level `file_path` (https://cursor.com/docs/agent/hooks). It runs
        # after the edit, so the gate halts the agent with `continue: false` rather than blocking.
        (self.root / ".cursor" / "hooks" / "seed-warn.py").write_text(
            self.mod.cursor_seed_warn_source(), encoding="utf-8")
        cursor = self._run_raw(".cursor/hooks/after-file-edit.py",
                               json.dumps({"file_path": seed, "edits": [{"old_string": "a", "new_string": "b"}]}))
        verdict = json.loads(cursor.stdout)
        self.assertEqual(verdict["continue"], False)
        self.assertIn("seed_edit_allowed", verdict["message"])

    @staticmethod
    def _text_editor_payload(tool, shape, args):
        # Copilot CLI sends `toolArgs` as a JSON string; the VS Code form sends a `tool_input` object.
        if shape == "cli":
            return json.dumps({"toolName": tool, "toolArgs": json.dumps(args)})
        return json.dumps({"tool_name": tool, "tool_input": args})

    def test_text_editor_view_is_a_read_and_other_commands_stay_edits(self):
        # Anthropic's text editor tool documents `view` as its only read; `str_replace`, `create`,
        # `insert` and `undo_edit` modify files
        # (https://platform.claude.com/docs/en/agents-and-tools/tool-use/text-editor-tool).
        seed = self._seed()
        self._gates()
        for tool in self.mod.COPILOT_TEXT_EDITOR_TOOL_NAMES:
            for shape in ("cli", "vscode"):
                view = self._text_editor_payload(tool, shape, {"command": "view", "path": seed})
                with self.subTest(tool=tool, shape=shape, command="view"):
                    self.assertEqual(self._run_raw(".github/hooks/pre-tool-use.py", view).returncode, 0)
                edits = [{"command": name, "path": seed}
                         for name in ("str_replace", "create", "insert", "undo_edit", "rewrite", "View", "")]
                edits += [{"command": None, "path": seed}, {"command": ["view"], "path": seed}, {"path": seed}]
                for args in edits:
                    payload = self._text_editor_payload(tool, shape, args)
                    with self.subTest(tool=tool, shape=shape, args=args):
                        self.assertEqual(self._run_raw(".github/hooks/pre-tool-use.py", payload).returncode, 2)
        # The post hook shares the classifier: a view of a doc runs no lint and marks no reindex.
        doc = str(self.root / "docs" / "guide.md")
        for tool in self.mod.COPILOT_TEXT_EDITOR_TOOL_NAMES:
            for shape in ("cli", "vscode"):
                view = self._text_editor_payload(tool, shape, {"command": "view", "path": doc})
                with self.subTest(tool=tool, shape=shape, hook="post", command="view"):
                    result = self._run_raw(".github/hooks/post-tool-use.py", view)
                    self.assertEqual(result.returncode, 0)
                    self.assertNotIn("stub failure", result.stdout + result.stderr)
                    self.assertFalse(self._pending())
                edit = self._text_editor_payload(tool, shape, {"command": "str_replace", "path": doc})
                with self.subTest(tool=tool, shape=shape, hook="post", command="str_replace"):
                    result = self._run_raw(".github/hooks/post-tool-use.py", edit)
                    self.assertEqual(result.returncode, 1)
                    self.assertIn("stub failure", result.stderr)
                    self.assertTrue(self._pending())
        # Other Copilot edit tools are unaffected by a `command: view` argument.
        other = json.dumps({"toolName": "edit", "toolArgs": json.dumps({"command": "view", "path": seed})})
        self.assertEqual(self._run_raw(".github/hooks/pre-tool-use.py", other).returncode, 2)

    def test_claude_pre_edit_allows_named_non_edit_tools_and_gates_unnamed_ones(self):
        seed = self._seed()
        self._gates()
        # Requirement 3 of 1z8op: any tool_name outside the edit set is allowed, whatever its path.
        read = json.dumps({"tool_name": "Read", "tool_input": {"file_path": seed}})
        self.assertEqual(self._run_raw(".claude/hooks/pre-edit.py", read).returncode, 0)
        # A payload that does not name its tool, but names a gated path, is treated as an edit.
        for tool_name in (None, "", 7):
            payload = {"tool_input": {"file_path": seed}}
            if tool_name is not None:
                payload["tool_name"] = tool_name
            with self.subTest(tool_name=tool_name):
                self.assertEqual(self._run_raw(".claude/hooks/pre-edit.py", json.dumps(payload)).returncode, 2)
        for name in self.mod.CLAUDE_EDIT_TOOL_NAMES:
            payload = json.dumps({"tool_name": name, "tool_input": {"file_path": seed, "notebook_path": seed}})
            with self.subTest(tool_name=name):
                self.assertEqual(self._run_raw(".claude/hooks/pre-edit.py", payload).returncode, 2)

    # Wave 20cw2: exercise generated received-payload handlers, not live host interception.
    def test_named_dispatcher_census_is_source_derived(self):
        import ast
        import inspect
        named = set()
        name_free = set()
        for name, factory in vars(self.mod).items():
            if not name.endswith("_source") or not callable(factory):
                continue
            if inspect.signature(factory).parameters:
                continue
            tree = ast.parse(factory())
            fields = {node.value for node in ast.walk(tree)
                      if isinstance(node, ast.Constant) and isinstance(node.value, str)}
            (named if fields & {"tool_name", "toolName"} else name_free).add(name)
        self.assertEqual(named, {"claude_pre_edit_source", "copilot_pre_tool_use_source",
                                 "copilot_post_tool_use_source"})
        self.assertTrue({"claude_post_edit_source", "cursor_after_file_edit_source",
                         "windsurf_seed_protect_source", "windsurf_docs_lint_source"} <= name_free)

    def test_unknown_pre_tools_gate_all_supported_explicit_paths(self):
        seed = self._seed()
        framework = str(self.root / ".wavefoundry/framework/scripts/x.py")
        ordinary = str(self.root / "src/app.py")
        claude = ".claude/hooks/pre-edit.py"
        copilot = ".github/hooks/pre-tool-use.py"
        shapes = [(claude, {"tool_name": "fixture_future_edit", "tool_input": {"file_path": ordinary,
                   "notebook_path": seed}, "path": framework})]
        for key in ("path", "file_path", "filePath", "notebook_path", "files", "replacements"):
            value = [ordinary, seed] if key == "files" else ([{"filePath": ordinary}, {"filePath": seed}]
                    if key == "replacements" else seed)
            shapes.append((copilot, {"toolName": "fixture_future_edit", "toolArgs": json.dumps({key: value})}))
        for rel in (claude, copilot):
            # Every existing fallback field is exercised independently as the protected endpoint.
            for keys in (("tool_input", "file_path"), ("tool_input", "notebook_path"),
                         ("tool_input", "path"), ("tool_info", "file_path"), ("file_path",), ("path",)):
                payload = {"tool_name": "fixture_future_edit", "tool_input": {"file_path": ordinary}}
                if len(keys) == 1:
                    payload[keys[0]] = seed
                else:
                    payload.setdefault(keys[0], {})[keys[1]] = seed
                shapes.append((rel, payload))
            shapes.extend((rel, {"tool_name": "fixture_future_edit", "tool_input": {"file_path": ordinary},
                                  "tool_info": {"file_path": path}}) for path in (seed, framework))
        for rel, payload in shapes:
            for gate, expected in ((False, 2), (True, 0)):
                self._gates(seed=gate, framework=gate)
                result = self._run_raw(rel, json.dumps(payload))
                with self.subTest(hook=rel, payload=payload, gates=gate):
                    self.assertEqual(result.returncode, expected, result.stderr)
                    self.assertIn("COMPATIBILITY:", result.stderr)
        self._gates(framework=True)
        for rel in (claude, copilot):
            for path, expected in ((seed, 2), (framework, 0), (ordinary, 0)):
                result = self._run_raw(rel, json.dumps({"tool_name": "fixture_future_edit",
                                                      "tool_input": {"path": path}}))
                self.assertEqual(result.returncode, expected, result.stderr)

    def test_unknown_no_path_reports_bounded_escaped_label_only(self):
        label = 'fixture_future\n\r\x1b[31m\u202e' + "x" * 4000
        for rel in (".claude/hooks/pre-edit.py", ".github/hooks/pre-tool-use.py",
                    ".github/hooks/post-tool-use.py"):
            payload = {"tool_name": label, "tool_input": {"command": "PRIVATE_ARGUMENT",
                       "input": "*** Add File: PRIVATE_PATCH", "opaque": {"path": self._seed()}}}
            result = self._run_raw(rel, json.dumps(payload))
            with self.subTest(hook=rel):
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("edit coverage could not be established", result.stderr)
                self.assertIn("\\n\\r\\u001b", result.stderr)
                self.assertNotIn("\x1b", result.stderr)
                self.assertNotIn("\u202e", result.stderr)
                self.assertLess(len(result.stderr), 1400)
                self.assertNotIn("PRIVATE_", result.stderr)
                self.assertFalse(self._pending())

        # Unfamiliar named calls are advisory; absent/malformed identity and known edits are strict.
        for rel, key, edit in ((".claude/hooks/pre-edit.py", "tool_name", "Edit"),
                               (".github/hooks/pre-tool-use.py", "toolName", "edit")):
            for name in (None, "", 7, False, {}, edit):
                payload = {key: name, "tool_input": {"content": "PRIVATE_ARGUMENT"}}
                result = self._run_raw(rel, json.dumps(payload))
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn("could not inspect", result.stderr)
                self.assertNotIn("PRIVATE_ARGUMENT", result.stderr)
            result = self._run_raw(rel, json.dumps({"tool_input": {}}))
            self.assertEqual(result.returncode, 2, result.stderr)

    def test_unknown_post_paths_never_launch_edit_feedback(self):
        # The fixture docs-lint always fails and the indexer records a pending mark.
        for name in ("fixture_future_edit", "mcp__fixture__read_file"):
            result = self._run_raw(".github/hooks/post-tool-use.py", json.dumps({"toolName": name,
                                  "toolArgs": {"path": str(self.root / "docs/guide.md")}}))
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("COMPATIBILITY:", result.stderr)
            self.assertNotIn("stub failure", result.stdout + result.stderr)
            self.assertFalse(self._pending())

    def test_evidenced_non_edit_names_preserve_no_feedback(self):
        # Exact identities from primary host docs/source; never namespace or substring matching.
        expected = {"claude": ("Read", "Bash", "Grep", "Glob"),
                    "copilot": ("view", "bash", "powershell", "read_file", "run_in_terminal")}
        for host, names in expected.items():
            for name in names:
                path = str(self.root / "docs/guide.md")
                payload = {"tool_name": name, "tool_input": {"path": path, "file_path": path,
                           "filePath": path, "command": "cat " + self._seed()}}
                hooks = ([".claude/hooks/pre-edit.py"] if host == "claude" else
                         [".github/hooks/pre-tool-use.py", ".github/hooks/post-tool-use.py"])
                for rel in hooks:
                    result = self._run_raw(rel, json.dumps(payload))
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(result.stderr, "")
                    self.assertFalse(self._pending())

    def test_claude_read_only_search_tools_pass_on_gated_paths(self):
        """Change 21ayv AC-1: Grep and Glob scoped to the seeds folder run with both gates closed."""
        self._gates()
        seeds = str(self.root / ".wavefoundry" / "framework" / "seeds")
        payloads = {
            "Grep": {"pattern": "Stage Gate", "path": seeds},
            "Glob": {"pattern": "*.prompt.md", "path": seeds},
        }
        for tool, tool_input in payloads.items():
            with self.subTest(tool=tool):
                result = self._run_raw(".claude/hooks/pre-edit.py",
                                       json.dumps({"tool_name": tool, "tool_input": tool_input}))
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stderr, "")

    def test_claude_edit_and_unfamiliar_tools_stay_gated_on_seed_paths(self):
        """Change 21ayv AC-2: edit tools and an unfamiliar tool naming a seed path are refused."""
        self._gates()
        seed = self._seed()
        cases = {
            "Edit": {"file_path": seed, "old_string": "a", "new_string": "b"},
            "Write": {"file_path": seed, "content": "x"},
            "MultiEdit": {"file_path": seed, "edits": []},
            "NotebookEdit": {"notebook_path": seed, "new_source": "x"},
            "ExampleUnfamiliarTool": {"path": seed},
        }
        for tool, tool_input in cases.items():
            with self.subTest(tool=tool):
                result = self._run_raw(".claude/hooks/pre-edit.py",
                                       json.dumps({"tool_name": tool, "tool_input": tool_input}))
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn("BLOCKED: The seed_edit_allowed gate is closed.", result.stderr)

    # Wave 1zyb3 (1zxny) -------------------------------------------------------------------------

    @staticmethod
    def _patch(*lines, newline="\n"):
        return newline.join(("*** Begin Patch",) + lines + ("*** End Patch",)) + newline

    @staticmethod
    def _patch_payloads(patch_text):
        # No Copilot reference documents the apply_patch argument key; these are the shapes the
        # hook reads: the CLI form (`toolArgs` a JSON string holding `input`), the VS Code form
        # (`tool_input.input`), the `patch` key, and a raw `toolArgs` patch string.
        return {
            "cli input": {"toolName": "apply_patch", "toolArgs": json.dumps({"input": patch_text})},
            "vscode input": {"tool_name": "apply_patch", "tool_input": {"input": patch_text}},
            "cli patch key": {"toolName": "apply_patch", "toolArgs": json.dumps({"patch": patch_text})},
            "raw string": {"toolName": "apply_patch", "toolArgs": patch_text},
        }

    def _pre(self, payload):
        return self._run_raw(".github/hooks/pre-tool-use.py", json.dumps(payload))

    def test_apply_patch_gates_every_header_kind_in_every_payload_shape(self):
        """AC-1 and AC-2."""
        seed = ".wavefoundry/framework/seeds/100-x.prompt.md"
        script = str(self.root / ".wavefoundry" / "framework" / "scripts" / "tool.py")
        other, other2 = "src/app.py", str(self.root / "src" / "lib.py")
        gated = {
            "add seed": self._patch(f"*** Add File: {seed}", "+x"),
            "update script": self._patch(f"*** Update File: {script}", "@@", "-a", "+b"),
            "delete seed": self._patch(f"*** Delete File: {seed}"),
            "move ungated to gated": self._patch(f"*** Update File: {other}", f"*** Move to: {seed}", "@@", "-a", "+b"),
            "move gated to ungated": self._patch(f"*** Update File: {script}", f"*** Move to: {other}", "@@", "-a", "+b"),
            "multi-file": self._patch(f"*** Add File: {other}", "+x", f"*** Update File: {other2}", "@@", "-a", "+b",
                                      f"*** Delete File: {seed}"),
        }
        for label, patch_text in gated.items():
            for shape, payload in self._patch_payloads(patch_text).items():
                with self.subTest(case=label, shape=shape):
                    self._gates()
                    result = self._pre(payload)
                    self.assertEqual(result.returncode, 2, result.stderr)
                    self._gates(seed=True, framework=True)
                    self.assertEqual(self._pre(payload).returncode, 0)
        # The right gate is consulted: a seed stays blocked with only the framework gate open.
        self._gates(framework=True)
        self.assertEqual(self._pre(self._patch_payloads(gated["add seed"])["cli input"]).returncode, 2)
        self.assertEqual(self._pre(self._patch_payloads(gated["update script"])["cli input"]).returncode, 0)
        # A patch touching only ungated files is allowed with every gate closed.
        self._gates()
        plain = self._patch(f"*** Add File: {other}", "+x", f"*** Update File: {other2}", f"*** Move to: docs/x.md")
        for shape, payload in self._patch_payloads(plain).items():
            with self.subTest(shape=shape, ungated=True):
                self.assertEqual(self._pre(payload).returncode, 0)

    def test_apply_patch_reads_header_lines_only_with_crlf_and_indent_parity(self):
        """AC-3."""
        seed = ".wavefoundry/framework/seeds/x.prompt.md"
        self._gates()
        content = self._patch("*** Add File: src/notes.md", f"+*** Add File: {seed}", f"+*** Update File: {seed}",
                              "+*** Move to: .wavefoundry/framework/scripts/x.py")
        removed = self._patch("*** Update File: src/notes.md", "@@", f"-*** Delete File: {seed}", "+fine")
        for label, patch_text in (("added", content), ("removed", removed)):
            for shape, payload in self._patch_payloads(patch_text).items():
                with self.subTest(content=label, shape=shape):
                    self.assertEqual(self._pre(payload).returncode, 0)
        plain = self._patch("*** Add File: src/ok.py", "+x", f"*** Update File: {seed}", "@@", "-a", "+b")
        crlf = plain.replace("\n", "\r\n")
        indented = "".join("    " + line if line.startswith("***") else line for line in plain.splitlines(True))
        indented_crlf = indented.replace("\n", "\r\n")
        for label, patch_text in (("lf", plain), ("crlf", crlf), ("indented", indented),
                                  ("indented crlf", indented_crlf), ("tab indent", plain.replace("*** Update", "\t*** Update"))):
            for shape, payload in self._patch_payloads(patch_text).items():
                with self.subTest(form=label, shape=shape):
                    self._gates()
                    self.assertEqual(self._pre(payload).returncode, 2)
                    self._gates(seed=True, framework=True)
                    self.assertEqual(self._pre(payload).returncode, 0)
        self._gates()
        # A stray top-level `file_path` never stands in for the patch's headers.
        for payload in ({"toolName": "apply_patch", "toolArgs": json.dumps({"input": "no headers here\n"}),
                         "file_path": "src/app.py"},
                        {"tool_name": "apply_patch", "tool_input": {"input": "+only content\n", "file_path": "src/app.py"}}):
            with self.subTest(fallback=payload):
                result = self._pre(payload)
                self.assertEqual(result.returncode, 2)
                self.assertIn("no patch file header was found", result.stderr)
        # Nor does it add a gated path to an ungated patch.
        payload = {"toolName": "apply_patch", "toolArgs": json.dumps({"input": self._patch("*** Add File: src/a.py", "+x")}),
                   "file_path": seed}
        self.assertEqual(self._pre(payload).returncode, 0)

    def test_apply_patch_without_a_header_path_is_uninspectable(self):
        """AC-4."""
        self._gates(seed=True, framework=True)
        payloads = {
            "no args": {"toolName": "apply_patch"},
            "empty args": {"toolName": "apply_patch", "toolArgs": json.dumps({})},
            "empty input": {"tool_name": "apply_patch", "tool_input": {"input": ""}},
            "non-string input": {"tool_name": "apply_patch", "tool_input": {"input": ["*** Add File: a.py"]}},
            "empty raw string": {"toolName": "apply_patch", "toolArgs": ""},
            "no header": {"toolName": "apply_patch", "toolArgs": json.dumps({"input": "*** Begin Patch\n+x\n*** End Patch\n"})},
            "empty header path": {"tool_name": "apply_patch", "tool_input": {"input": "*** Add File:   \n+x\n"}},
            "header without space": {"tool_name": "apply_patch", "tool_input": {"input": "*** Add File:a.py\n"}},
            "json string args": {"toolName": "apply_patch", "toolArgs": json.dumps("no header")},
        }
        for label, payload in payloads.items():
            with self.subTest(label):
                result = self._pre(payload)
                self.assertEqual(result.returncode, 2)
                self.assertIn("could not inspect", result.stderr)
                self.assertIn("patch headers (*** Add File:, *** Update File:, *** Delete File:, *** Move to:)",
                              result.stderr)

    def test_apply_patch_post_hook_lints_and_reindexes_every_header_path(self):
        """AC-5: one docs-lint run per docs header path, one reindex mark per header path."""
        scripts = self.root / ".wavefoundry" / "framework" / "scripts"
        calls = self.base / "calls"
        (scripts / "indexer.py").write_text(_STUB_INDEXER + (
            "\n\n_mark = mark_reindex_pending\n\n\n"
            "def mark_reindex_pending(index_dir):\n"
            f"    with open({str(calls / 'reindex')!r}, 'a') as fh:\n"
            "        fh.write('x')\n"
            "    _mark(index_dir)\n"), encoding="utf-8")
        (scripts / "docs_lint.py").write_text(
            "import sys\n"
            f"open({str(calls / 'lint')!r}, 'a').write('x')\n"
            "print('docs-lint: stub failure')\nsys.exit(1)\n", encoding="utf-8")
        calls.mkdir()
        patch_text = self._patch("*** Update File: docs/a.md", "*** Move to: docs/b.md", "@@", "-a", "+b",
                                 "*** Delete File: docs/c.md", "*** Add File: src/x.py", "+x",
                                 "+*** Add File: docs/not-a-header.md")
        for shape, payload in self._patch_payloads(patch_text.replace("\n", "\r\n")).items():
            with self.subTest(shape=shape):
                for name in ("lint", "reindex"):
                    (calls / name).write_text("", encoding="utf-8")
                result = self._run_raw(".github/hooks/post-tool-use.py", json.dumps(payload))
                self.assertEqual(result.returncode, 1)
                self.assertEqual(result.stderr.count("stub failure"), 3)
                self.assertEqual((calls / "lint").read_text(encoding="utf-8"), "xxx")
                self.assertEqual((calls / "reindex").read_text(encoding="utf-8"), "xxxx")
                self._pending()

    def test_windsurf_docs_lint_triggers_a_debounced_reindex(self):
        coalesce = self.root / ".wavefoundry" / "index" / "coalesce-checked"
        for path, code in ((self.root / "docs" / "guide.md", 1), (self.root / "src" / "app.py", 0)):
            with self.subTest(path=str(path)):
                payload = json.dumps({"agent_action_name": "post_write_code",
                                      "tool_info": {"file_path": str(path)}})
                result = self._run_raw(".windsurf/hooks/docs-lint.py", payload)
                self.assertEqual(result.returncode, code)
                self.assertTrue(self._pending())
                # maybe_trigger_reindex, not the Stop-flushed mark_reindex_pending_for.
                self.assertTrue(coalesce.exists())
                coalesce.unlink()


if __name__ == "__main__":
    unittest.main()


class LauncherCommandTests(unittest.TestCase):
    """Owner-bound hosts resolve paths without shell-specific interpolation."""

    def setUp(self):
        self.mod = _load_render_module()

    def test_launcher_command_nt_invokes_python_on_py_body(self):
        mod = self.mod
        with patch.object(mod.os, "name", "nt"):
            anchored = mod.launcher_command(".claude/hooks/wf-stop", "CLAUDE_PROJECT_DIR")
            self.assertNotIn("\\", anchored)
            self.assertNotIn("cmd.exe", anchored)
            self.assertIn("os.environ.get('CLAUDE_PROJECT_DIR')", anchored)
            self.assertIn("runpy.run_path", anchored)
            bare = mod.launcher_command(".cursor/hooks/after-file-edit")
            self.assertNotIn("\\", bare)
            self.assertEqual(bare, 'python3 ".cursor/hooks/after-file-edit.py"')

    def test_launcher_command_posix_invokes_python_on_py_body(self):
        mod = self.mod
        with patch.object(mod.os, "name", "posix"):
            anchored = mod.launcher_command(
                ".claude/hooks/wf-stop", "CLAUDE_PROJECT_DIR"
            )
            self.assertIn("os.environ.get('CLAUDE_PROJECT_DIR')", anchored)
            self.assertEqual(
                mod.launcher_command(".cursor/hooks/after-file-edit"),
                'python3 ".cursor/hooks/after-file-edit.py"',
            )

    def test_launcher_command_interpreter_and_path_byte_identical_across_os(self):
        """The interpreter and the `.py` path are byte-identical across render hosts."""
        mod = self.mod
        with patch.object(mod.os, "name", "posix"):
            posix = mod.launcher_command(".claude/hooks/pre-edit", "CLAUDE_PROJECT_DIR")
        with patch.object(mod.os, "name", "nt"):
            nt = mod.launcher_command(".claude/hooks/pre-edit", "CLAUDE_PROJECT_DIR")
        self.assertEqual(nt, posix)
        self.assertIn("runpy.run_path", posix)

    def test_claude_launcher_stays_bound_to_configured_owner_from_nested_cwd(self):
        with tempfile.TemporaryDirectory() as tmp:
            outer = Path(tmp) / "outer"
            nested = outer / "nested" / "work"
            hook = outer / ".claude" / "hooks" / "pre-edit.py"
            hook.parent.mkdir(parents=True)
            nested.mkdir(parents=True)
            hook.write_text("print('owner-bound')\n", encoding="utf-8")
            env = dict(os.environ)
            env["CLAUDE_PROJECT_DIR"] = str(outer)
            result = subprocess.run(
                self.mod.launcher_command(
                    ".claude/hooks/pre-edit", "CLAUDE_PROJECT_DIR"
                ),
                cwd=nested,
                env=env,
                shell=True,
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.strip(), "owner-bound")

    def test_claude_launcher_missing_owner_fails_with_named_diagnostic(self):
        command = self.mod.launcher_command(
            ".claude/hooks/pre-edit", "CLAUDE_PROJECT_DIR"
        )
        env = dict(os.environ)
        env.pop("CLAUDE_PROJECT_DIR", None)
        result = subprocess.run(
            command,
            env=env,
            shell=True,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("CLAUDE_PROJECT_DIR", result.stderr)
        self.assertIn(".claude/hooks/pre-edit.py", result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertNotIn("KeyError", result.stderr)

    def test_upgrade_refuses_to_take_over_a_project_stop_script(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            script = root / ".claude/hooks/wf-stop.py"
            script.parent.mkdir(parents=True)
            script.write_text("print('custom')")
            with self.assertRaisesRegex(ValueError, "not managed"):
                self.mod.render_platform_entrypoints(root, "claude")
            self.assertEqual(script.read_text(), "print('custom')")
            self.assertFalse((root / ".claude/settings.json").exists())

    def test_upgrade_leaves_retired_stop_helpers_on_disk_but_unregistered(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            hooks = root / ".claude/hooks"
            hooks.mkdir(parents=True)
            retired = ("session-capture.py", "context-efficiency-project.py")
            for name in retired:
                (hooks / name).write_bytes(b"# existing helper")
            self.mod.render_platform_entrypoints(root, "claude")
            settings = json.loads((root / ".claude/settings.json").read_bytes())
            for name in retired:
                self.assertEqual((hooks / name).read_bytes(), b"# existing helper")
                self.assertNotIn(name, json.dumps(settings["hooks"]["Stop"]))

    def test_claude_settings_preserve_operator_hooks_and_replace_only_owned_entries(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            settings = root / ".claude" / "settings.json"
            settings.parent.mkdir(parents=True)
            custom_stop = {
                "hooks": [{"type": "command", "command": "python custom-stop.py"}]
            }
            custom_notification = {
                "hooks": [{"type": "command", "command": "python notify.py"}]
            }
            custom = {"type": "command", "command": "echo .claude/hooks/session-capture.py"}
            old_owned = {"hooks": [
                {"type": "command", "command": self.mod.launcher_command(
                    f".claude/hooks/{name}", "CLAUDE_PROJECT_DIR")}
                for name in ("session-capture", "context-efficiency-project", "honest-account")
            ] + [custom, {"type": "command", "command": "python3 .claude/hooks/context-efficiency-project.py"}]}
            settings.write_text(
                json.dumps({
                    "theme": "dark",
                    "hooks": {
                        "Stop": [custom_stop, old_owned],
                        "Notification": [custom_notification],
                    },
                }),
                encoding="utf-8",
            )

            self.mod.render_claude_settings(root)
            first = settings.read_bytes()
            rendered = json.loads(first)
            self.assertEqual(rendered["theme"], "dark")
            self.assertIn(custom_stop, rendered["hooks"]["Stop"])
            self.assertEqual(rendered["hooks"]["Notification"], [custom_notification])
            stops = rendered["hooks"]["Stop"]
            self.assertEqual(stops[:-1], [custom_stop, {"hooks": [custom]}])
            self.assertEqual(len(stops[-1]["hooks"]), 1)
            coordinator = stops[-1]["hooks"][0]
            self.assertEqual(coordinator["command"], self.mod.launcher_command(
                ".claude/hooks/wf-stop", "CLAUDE_PROJECT_DIR"))
            self.assertEqual(coordinator["timeout"], 30)

            self.mod.render_claude_settings(root)
            self.assertEqual(settings.read_bytes(), first)

    def test_claude_settings_add_empty_commit_attribution_when_absent(self):
        # Wave 2136r (change 2136n), AC-1.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            settings = root / ".claude" / "settings.json"
            settings.parent.mkdir(parents=True)
            settings.write_text(json.dumps({"theme": "dark"}), encoding="utf-8")
            self.mod.render_claude_settings(root)
            first = settings.read_bytes()
            self.assertEqual(json.loads(first)["attribution"], {"commit": ""})
            self.mod.render_claude_settings(root)
            self.assertEqual(settings.read_bytes(), first)

    def test_claude_settings_keep_existing_attribution(self):
        # Wave 2136r (change 2136n), AC-2: operator values, sibling keys and a
        # non-object attribution are left unchanged.
        cases = (
            {"commit": "custom", "pr": "x"},
            {"pr": "x"},
            "not an object",
        )
        for attribution in cases:
            with self.subTest(attribution=attribution), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                settings = root / ".claude" / "settings.json"
                settings.parent.mkdir(parents=True)
                settings.write_text(json.dumps({"attribution": attribution}), encoding="utf-8")
                self.mod.render_claude_settings(root)
                rendered = json.loads(settings.read_text(encoding="utf-8"))["attribution"]
                if attribution == {"pr": "x"}:
                    self.assertEqual(rendered, {"pr": "x", "commit": ""})
                else:
                    self.assertEqual(rendered, attribution)


class ClaudeHonestAccountRenderTests(unittest.TestCase):
    """The Claude settings render registers the honest-account command hook whatever the workflow
    config holds, and owns no `env` key and no prompt-type Stop entry (spec 25vw3)."""

    def setUp(self):
        self.mod = _load_render_module()

    def _write_config(self, root: Path, raw) -> None:
        config = root / "docs" / "workflow-config.json"
        config.parent.mkdir(parents=True, exist_ok=True)
        config.write_text(raw if isinstance(raw, str) else json.dumps(raw), encoding="utf-8")

    def _settings(self, root: Path) -> dict:
        return json.loads((root / ".claude" / "settings.json").read_text(encoding="utf-8"))

    def _stop_commands(self, root: Path) -> list[dict]:
        return [command for entry in self._settings(root)["hooks"].get("Stop", [])
                for command in entry.get("hooks", [])]

    def _honest_account_entries(self, root: Path) -> list[dict]:
        return [c for c in self._stop_commands(root)
                if ".claude/hooks/wf-stop.py" in str(c.get("command", ""))]

    def test_every_configuration_renders_one_command_entry_and_no_env(self):
        cases = {
            "missing file": None,
            "check on": {"honest_account_check": True},
            "check off": {"honest_account_check": False},
            "unreadable json": '{"honest_account_check": true',
            "not an object": "[true]",
            "retired reviewer keys on": {"honest_account_check": True, "claude_stop_reviewer": True,
                                         "codex_stop_reviewer": True},
        }
        rendered = {}
        for name, raw in cases.items():
            with self.subTest(case=name), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                if raw is not None:
                    self._write_config(root, raw)
                self.mod.render_claude_settings(root)
                honest = self._honest_account_entries(root)
                self.assertEqual(len(honest), 1)
                self.assertEqual(honest[0]["type"], "command")
                self.assertEqual(honest[0]["statusMessage"], "Finishing Wavefoundry tasks...")
                self.assertEqual([c for c in self._stop_commands(root) if c.get("type") == "prompt"], [])
                first = (root / ".claude" / "settings.json").read_bytes()
                self.mod.render_claude_settings(root)
                self.assertEqual((root / ".claude" / "settings.json").read_bytes(), first)
                rendered[name] = self._settings(root)
                self.assertNotIn("env", rendered[name])
        self.assertEqual(len({json.dumps(value, sort_keys=True) for value in rendered.values()}), 1)

    def test_operator_env_and_prompt_entries_are_left_as_they_are(self):
        operator_prompt = {"hooks": [{
            "type": "prompt", "prompt": "Operator check: $ARGUMENTS",
            "statusMessage": "Operator review"}]}
        operator_command = {"hooks": [{"type": "command", "command": "echo operator-stop"}]}
        for env in ({"OTHER": "x"}, {}, "not an object", {"CLAUDE_CODE_STOP_HOOK_BLOCK_CAP": "5"}):
            with self.subTest(env=env), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                self._write_config(root, {"honest_account_check": True})
                settings = root / ".claude" / "settings.json"
                settings.parent.mkdir(parents=True)
                settings.write_text(json.dumps({"env": env, "hooks": {
                    "Stop": [operator_prompt, operator_command]}}), encoding="utf-8")
                for _ in range(2):
                    self.mod.render_claude_settings(root)
                    rendered = self._settings(root)
                    self.assertEqual(rendered["env"], env)
                    self.assertEqual(len(self._honest_account_entries(root)), 1)
                    self.assertIn(operator_prompt, rendered["hooks"]["Stop"])
                    self.assertIn(operator_command, rendered["hooks"]["Stop"])

    def test_checked_in_settings_carry_no_block_cap(self):
        # Spec 25vw3 AC-4: the repository's own settings hold no block-cap key and no empty `env`.
        repo = Path(self.mod.__file__).resolve().parents[3]
        settings = json.loads((repo / ".claude" / "settings.json").read_text(encoding="utf-8"))
        env = settings.get("env")
        self.assertNotEqual(env, {})
        self.assertNotIn("CLAUDE_CODE_STOP_HOOK_BLOCK_CAP", env if isinstance(env, dict) else {})


class GpuDoctorLauncherTests(unittest.TestCase):
    """1p6et: there is NO dedicated GPU-doctor bin launcher — the diagnostic is reached via
    `wf setup --check-gpu` (wave 1p7tz; was `setup-wavefoundry --check-gpu`) and the `wf_gpu_doctor`
    MCP tool (regression guard against re-adding a launcher)."""

    def setUp(self):
        self.mod = _load_render_module()

    def test_no_dedicated_gpu_doctor_launcher_rendered(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo_root = Path(tmp)
            self.mod.render_bin_launchers(repo_root)
            bin_dir = repo_root / ".wavefoundry" / "bin"
            self.assertFalse((bin_dir / "wave-gpu-doctor").exists())
            self.assertFalse((bin_dir / "wave-doctor").exists())
            # The cross-OS `wf` dispatcher (which routes `wf setup --check-gpu`) is rendered.
            self.assertTrue((bin_dir / "wf").exists())


class NoPathedLauncherScanTests(unittest.TestCase):
    """Wave 1p7pm (1p7pb-adr) AC-3/AC-2: standing guard that NO committed MCP config names a pathed
    launcher (the bash `.wavefoundry/bin/mcp-server`) — they all name the byte-identical `python3`
    command and use their host's verified owner/config anchor for server.py. The scan enumerates the ACTUAL on-disk config set,
    INCLUDING the separately managed `.air/mcp.json`; `.codex/config.toml` is
    now owned by `render_platform_surfaces.py` alongside the JSON configs."""

    EXPECTED_COMMAND = "python3"
    EXPECTED_ARGS = [".wavefoundry/framework/scripts/server.py"]
    # 1v7a2: Claude's args are no longer a special case. The constant is kept
    # as an alias rather than deleted so the two use sites below stay readable
    # about WHICH host they are pinning.
    CLAUDE_ARGS = EXPECTED_ARGS

    def _render_all_json_mcp(self, repo_root: Path) -> None:
        mod = _load_render_module()
        mod.render_mcp_json(repo_root)
        mod.render_cursor_mcp_json(repo_root)
        mod.render_junie_mcp_json(repo_root)
        mod.render_antigravity_mcp_json(repo_root)

    def test_rendered_json_mcp_configs_name_python_byte_identical(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo_root = Path(tmp).resolve()
            self._render_all_json_mcp(repo_root)
            on_disk = {
                repo_root / ".mcp.json": self.CLAUDE_ARGS,
                repo_root / ".cursor" / "mcp.json": self.EXPECTED_ARGS,
                repo_root / ".junie" / "mcp" / "mcp.json": ["../../.wavefoundry/framework/scripts/server.py"],
                repo_root / ".agents" / "mcp_config.json": self.EXPECTED_ARGS,
            }
            for path, expected_args in on_disk.items():
                self.assertTrue(path.exists(), f"{path} not rendered")
                wf = json.loads(path.read_text(encoding="utf-8"))["mcpServers"]["wavefoundry"]
                self.assertEqual(wf["command"], self.EXPECTED_COMMAND, f"{path.name}: wrong command")
                self.assertEqual(wf["args"], expected_args, f"{path.name}: wrong args")
                raw = path.read_text(encoding="utf-8")
                self.assertNotIn("bin/mcp-server", raw, f"{path.name} references a pathed launcher")

    def test_committed_on_disk_configs_have_no_pathed_launcher(self):
        """Scan the REAL committed config set in this repo with STRICT structural equality (not a weak
        substring) — incl. `.codex/config.toml` + `.air/mcp.json`, the separate-file configs an in-temp
        render of `render_platform_surfaces` would miss. Every config's wavefoundry server stanza must
        have `command == 'python'` exactly and `args == ['.wavefoundry/framework/scripts/server.py']`."""
        import tomllib

        repo = PROJECT_ROOT.parent  # PROJECT_ROOT is `.wavefoundry`; its parent is the repo root
        json_configs = [
            repo / ".mcp.json",
            repo / ".cursor" / "mcp.json",
            repo / ".junie" / "mcp" / "mcp.json",
            repo / ".agents" / "mcp_config.json",
            repo / ".air" / "mcp.json",
        ]
        present_json = [c for c in json_configs if c.exists()]
        self.assertTrue(present_json, "expected at least one committed JSON MCP config to scan")
        for path in present_json:
            data = json.loads(path.read_text(encoding="utf-8"))
            wf = data["mcpServers"]["wavefoundry"]
            self.assertEqual(wf["command"], "python3", f"{path}: command must be exactly 'python3'")
            expected_args = (
                ["../../.wavefoundry/framework/scripts/server.py"]
                if path == repo / ".junie" / "mcp" / "mcp.json"
                else self.CLAUDE_ARGS
                if path == repo / ".mcp.json"
                else self.EXPECTED_ARGS
            )
            self.assertEqual(wf["args"], expected_args, f"{path}: wrong args")

        codex = repo / ".codex" / "config.toml"
        if codex.exists():
            cfg = tomllib.loads(codex.read_text(encoding="utf-8"))
            wf = cfg["mcp_servers"]["wavefoundry"]
            self.assertEqual(wf["command"], "python3", ".codex/config.toml: command must be exactly 'python3'")
            self.assertEqual(
                wf["args"], self.EXPECTED_ARGS,
                f".codex/config.toml: args must be exactly {self.EXPECTED_ARGS}",
            )


class HookReindexDetachTests(unittest.TestCase):
    """Wave 1p7pn / 1p88t: the post-edit reindex spawn (`hook_helpers.maybe_trigger_reindex`) must
    detach per-OS — on Windows start_new_session is a no-op, so without creationflags the child stays
    in the host's process group and dies with the hook. (Git hooks were DROPPED in wave 1p88t — the
    in-session staleness monitor covers VCS-driven index refresh — so only the post-edit reindex
    spawn remains.)"""

    def setUp(self):
        self.mod = _load_render_module()

    def test_docs_lint_hook_is_bounded_and_advisory_on_timeout(self):
        # Wave 1p9bg: maybe_docs_lint must bound the docs-lint subprocess with a configurable timeout
        # and treat a TimeoutExpired as ADVISORY (not blocking) so it can never hang the post-edit hook.
        src = self.mod.hook_helpers()
        self.assertIn("docs_lint_hook_timeout_seconds", src, "docs-lint hook must read the configurable timeout")
        self.assertIn("timeout=timeout_s", src, "docs-lint spawn must pass the timeout through run_command")
        self.assertIn("subprocess.TimeoutExpired", src, "docs-lint hook must catch a timeout")
        # run_command must accept + forward a timeout to both the isolated and fallback spawn paths.
        self.assertIn("def run_command(argv: list[str], timeout=None)", src)
        self.assertIn("timeout=timeout", src)

    def test_post_edit_reindex_spawn_has_per_os_detach_branch(self):
        src = self.mod.hook_helpers()
        self.assertIn('os.name == "nt"', src, "hook_helpers: missing the per-OS detach branch")
        self.assertIn("subprocess.DETACHED_PROCESS", src, "hook_helpers: missing DETACHED_PROCESS")
        self.assertIn("subprocess.CREATE_NEW_PROCESS_GROUP", src, "hook_helpers: missing CREATE_NEW_PROCESS_GROUP")
        self.assertIn("CREATE_NO_WINDOW", src, "hook_helpers: missing Windows no-window flag")
        self.assertIn("start_new_session", src, "hook_helpers: missing POSIX start_new_session else-branch")
        # Wave 2134v: close_fds=True on every OS (Windows children must not inherit the hook's pipes).
        self.assertIn("close_fds=True", src, "hook_helpers: missing close_fds=True")
        self.assertNotIn('close_fds=os.name', src, "hook_helpers: per-OS close_fds is back")

    def test_background_spawns_keep_their_isolation_arguments(self):
        import ast as _ast

        def is_devnull(value):
            return (isinstance(value, _ast.Attribute) and value.attr == "DEVNULL"
                    and isinstance(value.value, _ast.Name) and value.value.id == "subprocess")

        sources = {"hook_helpers": self.mod.hook_helpers()}
        sources["stop_coordinator"] = SCRIPT_PATH.with_name("stop_coordinator.py").read_text(encoding="utf-8")
        for name, source in sources.items():
            with self.subTest(source=name):
                tree = _ast.parse(source)
                spawns = [node for node in _ast.walk(tree)
                          if isinstance(node, _ast.Call) and isinstance(node.func, _ast.Attribute)
                          and node.func.attr == "Popen"
                          and (name != "hook_helpers" or any(k.arg == "close_fds" for k in node.keywords))]
                self.assertTrue(spawns, f"{name}: expected a background Popen")
                for spawn in spawns:
                    keywords = {k.arg: k.value for k in spawn.keywords}
                    for stream in ("stdin", "stdout", "stderr"):
                        self.assertTrue(is_devnull(keywords.get(stream)), f"{name}: {stream} is not subprocess.DEVNULL")
                    self.assertIn("cwd", keywords, f"{name}: missing cwd")
                    self.assertNotIsInstance(keywords["cwd"], _ast.Constant, f"{name}: cwd must name the repository root")
                    self.assertIn(None, keywords, f"{name}: missing the detach keyword splat")
                    self.assertTrue(isinstance(keywords["close_fds"], _ast.Constant) and keywords["close_fds"].value is True)

    def test_no_spawn_passes_close_fds_other_than_true(self):
        # Wave 2134v census: every framework script outside tests/ and every
        # rendered hook body (the templates are strings, so they are rendered
        # and parsed here) passes close_fds only as the literal True.
        import ast as _ast
        import inspect as _inspect

        def offenders_in(label, source):
            found = []
            for node in _ast.walk(_ast.parse(source)):
                # A close_fds carried in a dict (``**{"close_fds": ...}``,
                # ``kwargs["close_fds"] = ...``) is invisible to the keyword
                # check below, so any such string is an offender too.
                if isinstance(node, _ast.Constant) and node.value == "close_fds":
                    found.append(f"{label}:{node.lineno}: close_fds passed through a mapping")
                if isinstance(node, _ast.Call):
                    for keyword in node.keywords:
                        if keyword.arg == "close_fds" and not (
                                isinstance(keyword.value, _ast.Constant) and keyword.value.value is True):
                            found.append(f"{label}:{node.lineno}: close_fds={_ast.unparse(keyword.value)}")
            return found

        offenders = []
        scripts = Path(self.mod.__file__).resolve().parent
        for path in sorted(scripts.rglob("*.py")):
            rel = path.relative_to(scripts)
            if rel.parts[0] in ("tests", "__pycache__"):
                continue
            offenders += offenders_in(rel.as_posix(), path.read_text(encoding="utf-8"))
        rendered = 0
        for name, fn in sorted(vars(self.mod).items()):
            if not callable(fn) or not (name.endswith("_source") or name == "hook_helpers"):
                continue
            try:
                if any(p.default is p.empty and p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD)
                       for p in _inspect.signature(fn).parameters.values()):
                    continue
            except (TypeError, ValueError):
                continue
            body = fn()
            if not isinstance(body, str) or "close_fds" not in body:
                continue
            rendered += 1
            offenders += offenders_in(f"render_platform_surfaces.{name}()", body)
        self.assertGreaterEqual(rendered, 3, "the census must reach the rendered hook-helper spawns")
        self.assertEqual(offenders, [])

    def test_every_rendered_hook_body_spawn_is_isolated(self):
        # GUARD-4: re-parse EVERY rendered hook body that spawns a child and run the PRODUCTION
        # stdin/no-window AST scan over it — not just the one post-edit body. A new hook body added with
        # a bare spawn (the templates do not get subprocess_util on a transient/old tree, so each
        # carries a guarded inline fallback) must be caught.
        import ast as _ast

        # The framework-wide scan seams are pure support callables (wave 1tmtx):
        # import them instead of executing a discovered test module.
        import server_tools_support

        Guard = server_tools_support

        # Every rendered body source function that may contain a child spawn.
        body_funcs = [
            "claude_pre_edit_source", "claude_post_edit_source", "claude_simulate_hooks_source",
            "cursor_after_file_edit_source", "claude_stop_coordinator_source",
            "cursor_seed_warn_source", "cursor_framework_warn_source", "cursor_docs_lint_source",
            "windsurf_seed_protect_source", "windsurf_docs_lint_source",
        ]
        offenders: list[str] = []
        bodies_with_spawns = 0
        for fname in body_funcs:
            fn = getattr(self.mod, fname, None)
            if fn is None:
                continue
            body = fn()
            tree = _ast.parse(body)
            lines = body.splitlines()
            for node in Guard._spawn_calls(tree):
                if Guard._is_isolated_helper_call(node):
                    continue  # routed through _wf_subprocess_util.isolated_*
                bodies_with_spawns += 1
                if not Guard._call_has_devnull_or_input(node):
                    offenders.append(f"{fname}:{node.lineno}: missing stdin isolation: {lines[node.lineno-1].strip()}")
                if not Guard._call_has_no_window(node):
                    offenders.append(f"{fname}:{node.lineno}: missing no-window: {lines[node.lineno-1].strip()}")
        # Non-vacuous: several rendered bodies DO spawn (run_command, gate runners, reindex Popen).
        self.assertGreaterEqual(
            bodies_with_spawns, 2,
            "rendered-hook-body spawn scan found too few spawns — the body set or AST walk likely broke",
        )
        self.assertEqual(
            offenders, [],
            "rendered hook bodies must isolate every child spawn (stdin DEVNULL/input + no-window):\n"
            + "\n".join(offenders),
        )

    def test_hook_helpers_defines_windowless_hook_python(self):
        # Wave 1p8pe AC-4: hook_helpers() exposes hook_python() — the console-free interpreter resolver
        # that prefers the tool-venv pythonw.exe on Windows (via the guarded _wf_subprocess_util) and
        # falls back to sys.executable on POSIX / when subprocess_util is unavailable.
        src = self.mod.hook_helpers()
        self.assertIn("def hook_python()", src, "hook_helpers must define the windowless hook_python()")
        self.assertIn("windowless_pythonw()", src, "hook_python must call windowless_pythonw()")
        self.assertIn("return sys.executable", src, "hook_python must fall back to sys.executable")

    def test_converted_hook_bodies_launch_via_windowless_pythonw(self):
        # Wave 1p8pe AC-4: the four converted rendered hook bodies launch python via the windowless path
        # (hook_python() for the helper-bearing bodies; an inline guarded windowless resolution for
        # claude_simulate_hooks_source which carries no helpers) with a sys.executable fallback, while
        # preserving their existing input=/stdin/capture wiring.
        # docs-lint (run_command) + post-edit reindex Popen + cursor gate runners → hook_python().
        for fname in ("claude_post_edit_source", "cursor_after_file_edit_source"):
            body = getattr(self.mod, fname)()
            self.assertIn("hook_python()", body, f"{fname} must launch python via hook_python()")
        # The docs-lint launch lives in hook_helpers() (shared into post-edit/cursor bodies).
        # Wave 1p9bg: the call carries a bounded timeout (`, timeout=timeout_s`).
        # Wave 1p9c1: the post-edit call runs INCREMENTALLY (`--changed`); the full gate omits the flag.
        self.assertIn(
            'run_command([hook_python(), str(docs_lint), "--changed"], timeout=timeout_s)',
            self.mod.hook_helpers(),
        )
        # simulate-hooks body: no shared helpers (include_helpers=False) → inline guarded windowless.
        sim = self.mod.claude_simulate_hooks_source()
        self.assertIn("windowless_pythonw()", sim,
                      "claude_simulate_hooks_source must resolve a windowless interpreter inline")
        self.assertIn("python_exec = sys.executable", sim,
                      "claude_simulate_hooks_source must keep the sys.executable fallback")
        # Preserve the existing input= wiring (PIPE payload) in the converted bodies.
        self.assertIn("input=payload", sim, "simulate-hooks must preserve input=payload")
        self.assertIn("input=raw", self.mod.cursor_after_file_edit_source(),
                      "cursor after-file-edit must preserve input=raw")

    def test_every_rendered_mcp_command_stays_python3(self):
        # Wave 1p8pe AC-5: the MCP JSON-RPC stdio transport must NOT be pythonw-converted. The
        # interpreter stays byte-identical while each host uses its verified owner/config anchor.
        renderers = {
            ".mcp.json": (
                "render_mcp_json",
                lambda r: r / ".mcp.json",
                # 1v7a2: Claude now names the server like the other path-naming
                # hosts; it previously carried an inline `python3 -c` program.
                lambda args: args == [".wavefoundry/framework/scripts/server.py"],
            ),
            "cursor": (
                "render_cursor_mcp_json",
                lambda r: r / ".cursor" / "mcp.json",
                lambda args: args == [".wavefoundry/framework/scripts/server.py"],
            ),
            "junie": (
                "render_junie_mcp_json",
                lambda r: r / ".junie" / "mcp" / "mcp.json",
                lambda args: args == ["../../.wavefoundry/framework/scripts/server.py"],
            ),
            "antigravity": (
                "render_antigravity_mcp_json",
                lambda r: r / ".agents" / "mcp_config.json",
                lambda args: args == [".wavefoundry/framework/scripts/server.py"],
            ),
        }
        for host, (fn_name, path_of, valid_args) in renderers.items():
            with self.subTest(host=host):
                with tempfile.TemporaryDirectory() as tmp:
                    root = Path(tmp)
                    getattr(self.mod, fn_name)(root)
                    data = json.loads(path_of(root).read_text(encoding="utf-8"))
                wf = data["mcpServers"]["wavefoundry"]
                self.assertEqual(wf["command"], "python3",
                                 f"{host} MCP command must stay python3 (never pythonw)")
                self.assertTrue(valid_args(wf["args"]), f"unexpected {host} owner-bound args")

    def test_git_hooks_are_not_rendered(self):
        # Wave 1p88t: git hooks were dropped; the renderer must no longer expose git_hook_source /
        # render_git_hooks, and a render must leave no .wavefoundry/git-hooks/ behind.
        self.assertFalse(hasattr(self.mod, "git_hook_source"), "git_hook_source should be removed")
        self.assertFalse(hasattr(self.mod, "render_git_hooks"), "render_git_hooks should be removed")
        with tempfile.TemporaryDirectory() as tmp:
            repo_root = Path(tmp).resolve()
            # Seed a stale hook to prove remove_git_hooks cleans it up on re-render.
            stale_dir = repo_root / ".wavefoundry" / "git-hooks"
            stale_dir.mkdir(parents=True)
            (stale_dir / "post-commit").write_text("#!/usr/bin/env python3\n", encoding="utf-8")
            self.mod.remove_git_hooks(repo_root)
            self.assertFalse(stale_dir.exists(), "remove_git_hooks should delete the git-hooks dir")


class GitAttributesTests(unittest.TestCase):
    """Wave 1p7pn (1p7pb-adr, L-1): a repo-root `.gitattributes` pins shebang-bearing files to LF so
    git-for-Windows `autocrlf` cannot corrupt the launcher/hook shebangs on checkout."""

    def test_committed_gitattributes_pins_shebang_files_to_lf(self):
        repo = PROJECT_ROOT.parent  # PROJECT_ROOT is `.wavefoundry`; its parent is the repo root
        ga = repo / ".gitattributes"
        self.assertTrue(ga.exists(), ".gitattributes must exist at the repo root")
        text = ga.read_text(encoding="utf-8")
        self.assertIn("* text=auto", text)
        self.assertIn("*.py text eol=lf", text)
        for prefix in (
            ".wavefoundry/bin/*",
            ".claude/hooks/*",
            ".cursor/hooks/*",
            ".github/hooks/*",
        ):
            self.assertIn(f"{prefix} text eol=lf", text, f"{prefix} not pinned to eol=lf")


class RenderGitignoreBlockTests(unittest.TestCase):
    """Wave 1p8vj: the runtime .gitignore block is written programmatically + idempotently, and
    self-heals on every render/upgrade, instead of relying on agent prose."""

    _CANONICAL = (
        ".wavefoundry/index/",
        ".wavefoundry/framework/index/",
        ".wavefoundry/logs/",
        ".wavefoundry/**/*.lock",
        ".wavefoundry/locks/",
        ".wavefoundry/work/",
        ".wavefoundry/dashboard-server.json",
        ".wavefoundry/upgrade-in-progress.json",
        ".wavefoundry/guard-overrides.json",
        ".wavefoundry/upgrade-assets/",
        ".wavefoundry/framework.rollback-*/",
        ".wavefoundry/framework/BRIDGE-ROLLBACK.json",
        "/wavefoundry-*.zip",
    )

    def setUp(self):
        self.mod = _load_render_module()

    def test_creates_gitignore_with_block_when_missing(self):
        # AC-1 + AC-4: a fresh repo gets .gitignore with the full canonical runtime block.
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            self.mod.render_gitignore_block(root)
            text = (root / ".gitignore").read_text(encoding="utf-8")
        self.assertIn(self.mod._GITIGNORE_BEGIN, text)
        self.assertIn(self.mod._GITIGNORE_END, text)
        for entry in self._CANONICAL:
            self.assertIn(entry, text, f"managed block must contain {entry}")

    def test_appends_block_and_is_idempotent(self):
        # AC-2: an existing .gitignore without the block gets it appended; a second run does not
        # duplicate the markers or entries.
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            (root / ".gitignore").write_text("node_modules/\n*.log\n", encoding="utf-8")
            self.mod.render_gitignore_block(root)
            once = (root / ".gitignore").read_text(encoding="utf-8")
            self.mod.render_gitignore_block(root)
            twice = (root / ".gitignore").read_text(encoding="utf-8")
        self.assertEqual(once, twice, "render must be idempotent")
        self.assertEqual(twice.count(self.mod._GITIGNORE_BEGIN), 1, "exactly one managed block")
        self.assertEqual(twice.count(".wavefoundry/index/"), 1, "no duplicate entries")

    def test_wave_work_ignored_on_install_and_upgrade_without_hiding_source(self):
        if shutil.which("git") is None:
            self.skipTest("git is not available")
        for existing in ("", "# operator rule\ncustom/\n"):
            with self.subTest(existing=bool(existing)), tempfile.TemporaryDirectory() as td:
                root = Path(td).resolve()
                subprocess.run(["git", "init", "-q", str(root)], check=True)
                (root / ".gitignore").write_text(existing, encoding="utf-8")
                self.mod.render_gitignore_block(root)
                first = (root / ".gitignore").read_bytes()
                self.mod.render_gitignore_block(root)
                self.assertEqual((root / ".gitignore").read_bytes(), first)
                self.assertTrue(first.startswith(existing.encode()))
                for path, expected in ((".wavefoundry/work/21luh/tests/probe.py", 0),
                                       (".wavefoundry/work/other/reviews/report.md", 0),
                                       (".wavefoundry/framework/scripts/source.py", 1),
                                       (".wavefoundry/workspace/source.py", 1)):
                    result = subprocess.run(["git", "check-ignore", "--no-index", path],
                                            cwd=root, capture_output=True)
                    self.assertEqual(result.returncode, expected, path)

    def test_wave_work_excluded_from_index_and_pack_with_live_source_control(self):
        import indexer
        import build_pack
        from machine_authority import is_machine_authority_path
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            files = (".wavefoundry/work/21luh/scratch/probe.py",
                     ".wavefoundry/framework/scripts/source.py",
                     ".wavefoundry/workspace/source.py", "src/source.py")
            for rel in files:
                path = root / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("value = 1\n", encoding="utf-8")
            self.assertTrue(is_machine_authority_path(files[0], root))
            self.assertFalse(is_machine_authority_path(files[1], root))
            self.assertFalse(is_machine_authority_path(files[2], root))
            walked = {p.relative_to(root).as_posix()
                      for p in indexer.walk_repo(root, respect_ignore=False)}
            self.assertNotIn(files[0], walked)
            self.assertIn(files[1], walked)
            self.assertIn(files[3], walked)
            packed = {p.relative_to(root).as_posix()
                      for p, _ in build_pack.collect_files(root / ".wavefoundry/framework")}
            self.assertEqual(packed, {files[1]})

    def test_preserves_user_entries(self):
        # AC-3: operator-authored lines outside the managed region are kept verbatim.
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            (root / ".gitignore").write_text("node_modules/\n.env\n# my custom rule\nbuild/\n", encoding="utf-8")
            self.mod.render_gitignore_block(root)
            text = (root / ".gitignore").read_text(encoding="utf-8")
        for user_line in ("node_modules/", ".env", "# my custom rule", "build/"):
            self.assertIn(user_line, text, f"user entry {user_line!r} must be preserved")

    def test_folds_loose_managed_entries_without_duplicating(self):
        # A repo with the canonical entries as LOOSE lines (older hand-seeded block) must end up with
        # them ONLY inside the managed block — no duplicates — while user entries stay.
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            (root / ".gitignore").write_text(
                "node_modules/\n.wavefoundry/index/\n.wavefoundry/logs/\n", encoding="utf-8"
            )
            self.mod.render_gitignore_block(root)
            text = (root / ".gitignore").read_text(encoding="utf-8")
        self.assertEqual(text.count(".wavefoundry/index/"), 1)
        self.assertEqual(text.count(".wavefoundry/logs/"), 1)
        self.assertIn("node_modules/", text)

    def test_annotated_rule_keeps_comment_and_git_precedence_through_repair(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            path = root / ".gitignore"
            archive = b"/wavefoundry-*.zip"
            comments = b"# Local packs\r\n# Kept for testing\n"
            other = b"scratch/\r\n!wavefoundry-keep.zip\n"
            # This is the previous render's operator section, with the loose copy folded.
            path.write_bytes(comments + other)
            self.mod.render_gitignore_block(root)
            probes = ["wavefoundry-test.zip", "wavefoundry-keep.zip", "scratch/a", "tracked.txt"]

            def decisions():
                return [subprocess.run(["git", "check-ignore", "-q", "--no-index", name],
                                       cwd=root).returncode for name in probes]

            before = decisions()
            self.assertEqual(before, [0, 0, 0, 1])
            custom = comments + archive + b"\r\n" + other
            path.write_bytes(custom)
            self.mod.render_gitignore_block(root)
            rendered = path.read_bytes()
            self.assertTrue(rendered.startswith(custom))
            self.assertEqual(rendered.count(archive), 2)
            self.assertEqual(decisions(), before)
            self.mod.render_gitignore_block(root)
            self.assertEqual(path.read_bytes(), rendered)
            block = rendered[len(custom):].splitlines(keepends=True)
            path.write_bytes(custom + b"".join(line for line in block if line.rstrip(b"\r\n") != archive))
            self.mod.render_gitignore_block(root)
            self.assertEqual(path.read_bytes(), rendered)

    def test_only_immediately_adjacent_custom_comments_preserve_loose_patterns(self):
        archive = "/wavefoundry-*.zip"
        within_block = f"{self.mod._GITIGNORE_BEGIN}\n# generated slot\n{self.mod._GITIGNORE_END}\n"
        for prefix in ("# explanatory\n\n", self.mod._GITIGNORE_BLOCK[0] + "\n",
                       next(iter(self.mod._GITIGNORE_LEGACY_LINES)) + "\n", within_block):
            with self.subTest(prefix=prefix), tempfile.TemporaryDirectory() as d:
                root = Path(d).resolve()
                path = root / ".gitignore"
                path.write_bytes((prefix + archive + "\n").encode())
                self.mod.render_gitignore_block(root)
                self.assertEqual(path.read_text(encoding="utf-8").count(archive), 1)

    def test_seed_050_canonical_block_matches_the_renderer_constant(self):
        # Wave 1xny6 AC-10: seed 050 reproduces `_GITIGNORE_BLOCK` verbatim and calls itself the
        # source of truth for `render_gitignore_block`, but nothing bound the two. It had already
        # drifted twice (missing `.wavefoundry/guard-overrides.json`, then `.wavefoundry/locks/`),
        # so an operator following the seed would hand-seed an INCOMPLETE block and the renderer
        # would silently disagree with its own documentation. This test is the binding: the fenced
        # block that follows the seed's "canonical entries" sentence must equal the constant
        # line for line, so adding an entry to one without the other fails here.
        seed_path = (PROJECT_ROOT / "framework" / "seeds"
                     / "050-agent-entry-surface-bootstrap.prompt.md")
        seed = seed_path.read_text(encoding="utf-8")
        marker = "The canonical entries"
        self.assertIn(marker, seed, "seed 050 must still introduce the canonical ignore entries")
        after = seed.split(marker, 1)[1]
        fence = "```gitignore\n"
        self.assertIn(fence, after, "the canonical entries must be a ```gitignore fenced block")
        block = after.split(fence, 1)[1].split("\n```", 1)[0]
        self.assertEqual(
            block.split("\n"),
            list(self.mod._GITIGNORE_BLOCK),
            "seed 050's canonical block has drifted from "
            "render_platform_surfaces._GITIGNORE_BLOCK; update the seed (under "
            "seed_edit_allowed) so the documented source of truth matches the writer",
        )

    def test_locks_directory_ignored_by_real_git_and_rendered_once(self):
        # AC-12 (wave 1xny6): `.wavefoundry/locks/` must make EVERYTHING under that directory
        # ignored — not just `*.lock` files — while the `.wavefoundry/**/*.lock` wildcard stays.
        # The oracle is real `git check-ignore`: only git decides what a pattern actually covers,
        # so a substring assertion on the rendered text would not prove the rule works.
        if shutil.which("git") is None:  # pragma: no cover - git is present in this repo's CI
            raise unittest.SkipTest("git unavailable")
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            init = subprocess.run(["git", "init", "-q", str(root)], capture_output=True)
            if init.returncode != 0:  # pragma: no cover - defensive
                raise unittest.SkipTest(
                    f"git init failed: {init.stderr.decode('utf-8', 'replace').strip()}"
                )
            self.mod.render_gitignore_block(root)
            for rel in (".wavefoundry/locks/probe.txt", ".wavefoundry/locks-other/probe.txt"):
                target = root / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text("x", encoding="utf-8")

            def check_ignore(rel: str) -> int:
                # 0 = ignored, 1 = not ignored (128 would be an error, which must not pass).
                return subprocess.run(
                    ["git", "-C", str(root), "check-ignore", "-q", rel], capture_output=True
                ).returncode

            self.assertEqual(
                check_ignore(".wavefoundry/locks/probe.txt"), 0,
                "a non-.lock file under .wavefoundry/locks/ must be ignored",
            )
            self.assertEqual(
                check_ignore(".wavefoundry/locks-other/probe.txt"), 1,
                ".wavefoundry/locks-other/ must NOT be swept up by the locks-directory rule",
            )

            # Repeated render: the entry must appear exactly once inside the managed block.
            self.mod.render_gitignore_block(root)
            text = (root / ".gitignore").read_text(encoding="utf-8")
        self.assertEqual(text.count(".wavefoundry/locks/"), 1,
                         "repeated renders must not duplicate the locks-directory entry")
        self.assertIn(".wavefoundry/**/*.lock", text,
                      "the lock-file wildcard must be retained alongside the directory rule")

    # Wave 22r99 (change 22r98): the work-area comment names no container tier.
    _NEW_WORK_COMMENT = "# Wavefoundry disposable work (local review aids and scratch — never commit)"
    _OLD_WORK_COMMENT = "# Wavefoundry disposable wave work (local review aids and scratch — never commit)"

    def _render_lines(self, existing: str) -> list[str]:
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            (root / ".gitignore").write_text(existing, encoding="utf-8")
            self.mod.render_gitignore_block(root)
            once = (root / ".gitignore").read_text(encoding="utf-8")
            self.mod.render_gitignore_block(root)
            self.assertEqual((root / ".gitignore").read_text(encoding="utf-8"), once)
        return [line.strip() for line in once.splitlines()]

    def test_previous_managed_block_is_rewritten_with_one_new_work_comment(self):
        old_block = [self.mod._GITIGNORE_BEGIN,
                     *[self._OLD_WORK_COMMENT if line == self._NEW_WORK_COMMENT else line
                       for line in self.mod._GITIGNORE_BLOCK],
                     self.mod._GITIGNORE_END]
        self.assertIn(self._OLD_WORK_COMMENT, old_block)
        lines = self._render_lines("node_modules/\n\n" + "\n".join(old_block) + "\n")
        self.assertEqual(lines.count(self._NEW_WORK_COMMENT), 1)
        self.assertNotIn(self._OLD_WORK_COMMENT, lines)
        self.assertIn("node_modules/", lines)

    def test_loose_previous_work_comment_is_dropped(self):
        lines = self._render_lines("node_modules/\n" + self._OLD_WORK_COMMENT + "\n.wavefoundry/work/\n")
        self.assertEqual(lines.count(self._NEW_WORK_COMMENT), 1)
        self.assertNotIn(self._OLD_WORK_COMMENT, lines)
        self.assertEqual(lines.count(".wavefoundry/work/"), 1)

    def test_legacy_comment_stays_out_of_the_managed_block_and_this_repository_carries_the_new_one(self):
        self.assertIn(self._NEW_WORK_COMMENT, self.mod._GITIGNORE_BLOCK)
        self.assertNotIn(self._OLD_WORK_COMMENT, self.mod._GITIGNORE_BLOCK)
        self.assertEqual(self.mod._GITIGNORE_LEGACY_LINES, frozenset({self._OLD_WORK_COMMENT}))
        self.assertFalse(self.mod._GITIGNORE_LEGACY_LINES & self.mod._GITIGNORE_MANAGED_LINES)
        tracked = TESTS_ROOT.parents[3] / ".gitignore"
        if not tracked.is_file():
            self.skipTest("no repository .gitignore beside this framework")
        repo_lines = [line.strip() for line in tracked.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(repo_lines.count(self._NEW_WORK_COMMENT), 1)
        self.assertNotIn(self._OLD_WORK_COMMENT, repo_lines)

    def test_main_wires_gitignore_render(self):
        # AC-5: render_platform_surfaces.main() calls render_gitignore_block (runs on every
        # render / setup / upgrade) so the block is enforced and self-heals.
        src = SCRIPT_PATH.read_text(encoding="utf-8")
        start = src.index("def main(")
        body = src[start:]
        self.assertIn("render_gitignore_block(repo_root)", body,
                      "main() must call render_gitignore_block so the block is enforced on every render")


class RenderAiignoreIdempotencyTests(unittest.TestCase):
    """Wave 1u8o2 (1u725): render_aiignore must be idempotent for every input composition.

    Field defect: the meta-line filter recognized only the six non-blank index-block members,
    so the block's interior blank plus the separator the function itself appends both survived
    into the FRONT of ``rest`` while only trailing blanks were popped: plus two blank lines per
    render whenever any project-owned pattern trails the index block, unbounded (one fielded
    repo grew 189 blanks in four months)."""

    # Interior blank BETWEEN two project-owned patterns: must survive every render
    # (a blank-eating fix converges by render two but destroys this; AC-1 catches it).
    _PROJECT_REGION = "# build artifacts\ndist/\n\n# deps\nnode_modules/\n"

    def setUp(self):
        self.mod = _load_render_module()

    def _canonical_index_only(self) -> str:
        """First render into an empty repo: the canonical index-block-only content."""
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            self.mod.render_aiignore(root)
            return (root / ".aiignore").read_text(encoding="utf-8")

    def test_trailing_pattern_first_render_exact_then_byte_stable(self):
        # AC-1: exact expected content on the FIRST render (single canonical separator,
        # interior project-owned blank preserved), then byte-stability across renders 2-4.
        expected = self._canonical_index_only() + "\n" + self._PROJECT_REGION
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            self.mod.render_aiignore(root)
            f = root / ".aiignore"
            f.write_text(
                f.read_text(encoding="utf-8") + "\n" + self._PROJECT_REGION,
                encoding="utf-8",
            )
            self.mod.render_aiignore(root)
            first = f.read_text(encoding="utf-8")
            self.assertEqual(
                first,
                expected,
                "first render must produce exactly one separator after the index block "
                "and preserve the interior project-owned blank line",
            )
            renders = []
            for _ in range(3):
                self.mod.render_aiignore(root)
                renders.append(f.read_text(encoding="utf-8"))
        for i, text in enumerate(renders, start=2):
            self.assertEqual(text, first, f"render {i} must be byte-identical to render 1")

    def test_accumulated_blank_run_self_heals_in_one_render(self):
        # AC-2: a file already carrying the accumulated head-of-rest blank run (the field
        # shape) collapses to canonical form in a single render.
        index_only = self._canonical_index_only()
        accumulated = index_only + ("\n" * 10) + "node_modules/\n"
        expected = index_only + "\n" + "node_modules/\n"
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            f = root / ".aiignore"
            f.write_text(accumulated, encoding="utf-8")
            self.mod.render_aiignore(root)
            healed = f.read_text(encoding="utf-8")
        self.assertEqual(
            healed,
            expected,
            "one render must collapse the accumulated blank run to the single canonical separator",
        )

    def test_index_block_only_stays_byte_stable(self):
        # AC-3: the previously-idempotent path (nothing below the index block) does not regress.
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            f = root / ".aiignore"
            self.mod.render_aiignore(root)
            first = f.read_text(encoding="utf-8")
            for _ in range(2):
                self.mod.render_aiignore(root)
            final = f.read_text(encoding="utf-8")
        self.assertEqual(final, first, "index-block-only renders must stay byte-identical")


class RenderGitattributesBlockTests(unittest.TestCase):
    """Wave 1p9hm: the LF line-ending policy for Wavefoundry-rendered files is propagated to target
    repos programmatically + idempotently, self-healing on every render/upgrade (previously the 1p7pn
    .gitattributes existed only in the self-host repo, so a git-for-Windows autocrlf checkout could
    rewrite the LF shebang in .wavefoundry/bin/* to CRLF and break the launcher)."""

    _PINS = (
        ".wavefoundry/bin/* text eol=lf",
        ".claude/hooks/* text eol=lf",
        ".wavefoundry/bin/*.cmd text eol=crlf",
    )

    def setUp(self):
        self.mod = _load_render_module()

    @staticmethod
    def _age(path: Path) -> int:
        """Set the file's mtime well into the past and return it (ns), so a rewrite is visible."""
        past = path.stat().st_mtime_ns - 3_600_000_000_000
        os.utime(path, ns=(past, past))
        return path.stat().st_mtime_ns

    def test_second_render_leaves_gitattributes_untouched(self):
        """Wave 1zuq3 field report: every setup rewrote `.gitattributes` with identical bytes,
        so the index re-queued it (0 chunks) as "drifted" on every run."""
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            self.mod.render_gitattributes_block(root)
            path = root / ".gitattributes"
            before = self._age(path)
            self.mod.render_gitattributes_block(root)
            self.assertEqual(path.stat().st_mtime_ns, before)

    def test_write_text_skips_identical_bytes_but_writes_changes_and_restores_exec_bit(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d).resolve() / "bin" / "wf"
            manifest = []
            with patch.object(self.mod, "_MANIFEST_WRITTEN", manifest):
                self.mod.write_text(path, "#!/bin/sh\necho one\n", executable=True, root=Path(d).resolve())
                before = self._age(path)
                self.mod.write_text(path, "#!/bin/sh\necho one\n", executable=True, root=Path(d).resolve())
                self.assertEqual(path.stat().st_mtime_ns, before, "identical bytes must not be rewritten")
                self.assertEqual(manifest, [path], "an unchanged write is not a manifest entry")
                if os.name != "nt":
                    path.chmod(0o644)
                    self.mod.write_text(path, "#!/bin/sh\necho one\n", executable=True, root=Path(d).resolve())
                    self.assertTrue(path.stat().st_mode & 0o111, "the exec bit is still repaired")
                    self.assertEqual(path.stat().st_mtime_ns, before)
                self.mod.write_text(path, "#!/bin/sh\necho two\n", executable=True, root=Path(d).resolve())
                self.assertEqual(path.read_text(encoding="utf-8"), "#!/bin/sh\necho two\n")
                self.assertNotEqual(path.stat().st_mtime_ns, before)
                self.assertEqual(manifest, [path, path])

    def test_creates_gitattributes_with_block_when_missing(self):
        # AC-1: a fresh repo gets .gitattributes with the managed line-ending block and the pins.
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            self.mod.render_gitattributes_block(root)
            text = (root / ".gitattributes").read_text(encoding="utf-8")
        self.assertIn(self.mod._GITATTRIBUTES_BEGIN, text)
        self.assertIn(self.mod._GITATTRIBUTES_END, text)
        for pin in self._PINS:
            self.assertIn(pin, text, f"managed block must contain {pin!r}")
        # AC-scope: the narrow block must NOT overreach into the target's own sources.
        self.assertNotIn("* text=auto", text.splitlines(), "must not force a global text policy on a target repo")
        self.assertNotIn("*.py text eol=lf", text, "must not force all target Python to LF")

    def test_appends_block_and_is_idempotent(self):
        # AC-1: existing .gitattributes without the block gets it appended; a second run does not
        # duplicate the markers or entries.
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            (root / ".gitattributes").write_text("*.bin -text\n", encoding="utf-8")
            self.mod.render_gitattributes_block(root)
            once = (root / ".gitattributes").read_text(encoding="utf-8")
            self.mod.render_gitattributes_block(root)
            twice = (root / ".gitattributes").read_text(encoding="utf-8")
        self.assertEqual(once, twice, "render must be idempotent")
        self.assertEqual(twice.count(self.mod._GITATTRIBUTES_BEGIN), 1, "exactly one managed block")
        self.assertEqual(twice.count(".wavefoundry/bin/* text eol=lf"), 1, "no duplicate pins")

    def test_preserves_user_entries(self):
        # AC-1 (non-destructive): operator-authored attribute rules outside the block are kept verbatim.
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            (root / ".gitattributes").write_text(
                "*.bin -text\n*.md diff=markdown\n# custom\n", encoding="utf-8"
            )
            self.mod.render_gitattributes_block(root)
            text = (root / ".gitattributes").read_text(encoding="utf-8")
        for user_line in ("*.bin -text", "*.md diff=markdown", "# custom"):
            self.assertIn(user_line, text, f"user entry {user_line!r} must be preserved")

    def test_malformed_docs_regions_leave_operator_bytes_and_mtime_untouched(self):
        begin, end = self.mod._DOC_GITATTRIBUTES_BEGIN, self.mod._DOC_GITATTRIBUTES_END
        launcher_begin, launcher_end = self.mod._GITATTRIBUTES_BEGIN, self.mod._GITATTRIBUTES_END
        malformed = {
            "unterminated": [begin, "docs/**/*.md text eol=lf"],
            "unmatched-end": [end],
            "nested-docs": [begin, begin, end],
            "launcher-inside-docs": [begin, launcher_begin, launcher_end, end],
            "docs-inside-launcher": [launcher_begin, begin, end, launcher_end],
        }
        for name, markers in malformed.items():
            with self.subTest(name=name), tempfile.TemporaryDirectory() as d:
                root = Path(d).resolve()
                path = root / ".gitattributes"
                original = ("\r\n".join([
                    "# project café", *markers,
                    "docs/operator.md text eol=crlf", "other.bin -text", "",
                ])).encode("utf-8")
                path.write_bytes(original)
                before = self._age(path)
                mode = path.stat().st_mode
                for _ in range(2):
                    with self.assertRaisesRegex(RuntimeError, "malformed managed docs line-endings"):
                        self.mod.render_gitattributes_block(root)
                    self.assertEqual(path.read_bytes(), original)
                    self.assertEqual(path.stat().st_mtime_ns, before)
                    self.assertEqual(path.stat().st_mode, mode)

    def test_public_cli_refuses_unterminated_docs_region_without_attributes_write(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            path = root / ".gitattributes"
            original = (
                self.mod._DOC_GITATTRIBUTES_BEGIN + "\r\n"
                "docs/**/*.md text eol=lf\r\n"
                "docs/operator.md text eol=crlf\r\nother.bin -text\r\n"
            ).encode("utf-8")
            path.write_bytes(original)
            before = self._age(path)
            env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
            env.pop("PYTHONPYCACHEPREFIX", None)
            result = subprocess.run(
                [sys.executable, "-B", str(Path(self.mod.__file__).resolve()),
                 "--repo-root", str(root), "--platform", "codex"],
                cwd=root, env=env, capture_output=True, text=True, encoding="utf-8", timeout=30,
            )
            self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn(".gitattributes: malformed managed docs line-endings", result.stderr)
            self.assertNotIn("Traceback", result.stderr)
            self.assertEqual(path.read_bytes(), original)
            self.assertEqual(path.stat().st_mtime_ns, before)

    def test_folds_loose_managed_pins_without_duplicating(self):
        # A repo that already has a pin as a LOOSE line ends up with it ONLY inside the managed block.
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            (root / ".gitattributes").write_text(
                "*.bin -text\n.wavefoundry/bin/* text eol=lf\n", encoding="utf-8"
            )
            self.mod.render_gitattributes_block(root)
            text = (root / ".gitattributes").read_text(encoding="utf-8")
        self.assertEqual(text.count(".wavefoundry/bin/* text eol=lf"), 1)
        self.assertIn("*.bin -text", text)

    @unittest.skipUnless(shutil.which("git"), "git not available")
    def test_framework_checkout_preserves_bytes_in_both_distribution_layouts(self):
        import runpy

        source = SCRIPT_PATH.read_text(encoding="utf-8")
        framework = SCRIPT_PATH.parents[1]
        for private, folder in ((".wavefoundry", "framework"), (".test-harness", "tooling")):
            with self.subTest(folder=folder), tempfile.TemporaryDirectory() as directory:
                root = Path(directory) / "consumer"
                root.mkdir()
                prefix = f"{private}/{folder}"
                # A downstream distribution rewrites the shipped source's finite path vocabulary.
                script = Path(directory) / "renderer.py"
                script.write_bytes(source.replace(".wavefoundry/framework", prefix)
                                   .replace(".wavefoundry", private).encode())
                render = runpy.run_path(str(script))
                attrs = root / ".gitattributes"
                attrs.write_bytes(f"{prefix}/exception.md text eol=crlf\n".encode())
                render["render_gitattributes_block"](root)
                before = attrs.read_bytes()
                render["render_gitattributes_block"](root)
                self.assertEqual(attrs.read_bytes(), before)
                render["render_bin_launchers"](root)

                fixture_paths = ("VERSION", "scripts/wave_gate.py", "install/install-log.template.md",
                                 "seeds/040-docs-structure-bootstrap.prompt.md", "scan/words.txt.gz",
                                 "dashboard/vendor/react/react.production.min.js")
                inputs = {f"{prefix}/{name}": (framework / name).read_bytes() for name in fixture_paths}
                # This license deliberately contains CRLF, so an accidental LF conversion is visible.
                inputs[f"{prefix}/dashboard/vendor/component/LICENSE"] = b"license\r\nterms\r\n"
                inputs[f"{prefix}/exception.md"] = b"project override\n"
                inputs["outside.md"] = b"project default\n"
                for rel, data in inputs.items():
                    path = root / rel
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(data)
                shim = f"{private}/bin/wf.cmd"
                inputs[shim] = (root / shim).read_bytes()
                self.assertIn(b"\r\n", inputs[shim])
                git = ["git", "-C", str(root), "-c", "core.autocrlf=true"]
                subprocess.run([*git, "init", "-q"], check=True)
                subprocess.run([*git, "add", "--", ".gitattributes", *inputs], check=True, capture_output=True)
                export = Path(directory) / "checkout"
                subprocess.run([*git, "checkout-index", "-a", f"--prefix={export.as_posix()}/"], check=True)
                resolved = subprocess.check_output([*git, "check-attr", "text", "eol", "--", *inputs]).decode()
                for rel, data in inputs.items():
                    if rel in ("outside.md", f"{prefix}/exception.md"):
                        data = data.replace(b"\n", b"\r\n")
                    self.assertEqual((export / rel).read_bytes(), data, rel)
                for name in ("scan/words.txt.gz", "dashboard/vendor/component/LICENSE"):
                    self.assertIn(f"{prefix}/{name}: text: unset\n", resolved)
                for name in fixture_paths[:4]:
                    self.assertIn(f"{prefix}/{name}: eol: lf\n", resolved)
                self.assertIn(f"{shim}: eol: crlf\n", resolved)
                self.assertIn(f"{prefix}/exception.md: eol: crlf\n", resolved)
                self.assertIn("outside.md: eol: unspecified\n", resolved)

    def test_main_wires_gitattributes_render(self):
        # render_platform_surfaces.main() must call render_gitattributes_block so it self-heals.
        src = SCRIPT_PATH.read_text(encoding="utf-8")
        body = src[src.index("def main("):]
        self.assertIn("render_gitattributes_block(repo_root)", body,
                      "main() must call render_gitattributes_block so the block is enforced on every render")

    def test_docs_defaults_precede_project_rules_and_preserve_loose_copies(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            path = root / ".gitattributes"
            operator = ("# Project rules\ndocs/**/*.md text eol=lf\n"
                        "docs/special.md text eol=crlf\ndocs/blob.json -text\n*.bin -text\n")
            path.write_bytes(operator.encode())
            self.mod.render_gitattributes_block(root)
            before = path.read_bytes()
            text = before.decode()
            self.assertTrue(text.startswith(self.mod._DOC_GITATTRIBUTES_BEGIN + "\n"))
            self.assertEqual(text.count(self.mod._DOC_GITATTRIBUTES_BEGIN), 1)
            self.assertEqual(text.count(self.mod._GITATTRIBUTES_BEGIN), 1)
            self.assertIn(operator, text.split(self.mod._DOC_GITATTRIBUTES_END, 1)[1])
            self.assertNotIn("docs/**/*.md text eol=lf", self.mod._GITATTRIBUTES_MANAGED_LINES)
            self.assertLess(text.index("docs/blob.json -text"), text.index(self.mod._GITATTRIBUTES_BEGIN))
            mtime = self._age(path)
            self.mod.render_gitattributes_block(root)
            self.assertEqual(path.read_bytes(), before)
            self.assertEqual(path.stat().st_mtime_ns, mtime)

    @unittest.skipUnless(shutil.which("git"), "git not available")
    def test_real_git_docs_checkout_defaults_and_project_exceptions(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()

            def git(*args):
                result = subprocess.run(
                    ["git", "-C", str(root), "-c", "core.autocrlf=true", *args],
                    capture_output=True, timeout=30,
                )
                self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace"))
                return result.stdout.decode()

            git("init")
            (root / ".gitattributes").write_bytes(
                b"docs/crlf.md text eol=crlf\ndocs/binary.json -text\n"
            )
            self.mod.render_gitattributes_block(root)
            fixtures = {
                "docs/plain.md": b"one\ntwo\n",
                "docs/nested/plain.md": b"one\ntwo\n",
                "docs/nested/data.json": b"one\ntwo\n",
                "docs/events.jsonl": b"one\ntwo\n",
                "docs/data.jsonc": b"one\ntwo\n",
                "docs/crlf.md": b"one\ntwo\n",
                "docs/binary.json": b"\x00one\r\ntwo\r\n",
                ".wavefoundry/bin/wf": b"#!/bin/sh\necho one\n",
                ".wavefoundry/bin/wf.cmd": b"@echo off\necho one\n",
                "outside.md": b"one\ntwo\n",
            }
            for rel, data in fixtures.items():
                path = root / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
            attrs = git("check-attr", "text", "eol", "--", *fixtures)
            for rel in ("docs/plain.md", "docs/nested/plain.md", "docs/nested/data.json",
                        "docs/events.jsonl", "docs/data.jsonc", ".wavefoundry/bin/wf"):
                self.assertIn(f"{rel}: eol: lf\n", attrs)
            self.assertIn("docs/crlf.md: eol: crlf\n", attrs)
            self.assertIn("docs/binary.json: text: unset\n", attrs)
            self.assertIn(".wavefoundry/bin/wf.cmd: eol: crlf\n", attrs)
            self.assertIn("outside.md: eol: unspecified\n", attrs)
            git("add", ".")
            for rel in fixtures:
                (root / rel).unlink()
            git("checkout-index", "-a", "-f")
            for rel, data in fixtures.items():
                expected = (data.replace(b"\n", b"\r\n")
                            if rel in ("docs/crlf.md", ".wavefoundry/bin/wf.cmd", "outside.md")
                            else data)
                self.assertEqual((root / rel).read_bytes(), expected, rel)


class HookStdinUtf8Tests(unittest.TestCase):
    """Wave 1p9j0 / change 1p9iv: rendered hooks must decode their host JSON payload from stdin as
    UTF-8 (HOOK_BOOTSTRAP calls cli_stdio.configure_utf8_stdio()), and the dev-simulation spawn must
    encode its input=payload as UTF-8 — so a native-Windows cp1252 console never mis-decodes / fails
    to encode a non-ASCII payload (a file path / message / diff excerpt carrying em-dash / box-drawing
    / accented characters)."""

    def setUp(self):
        self.mod = _load_render_module()

    def test_hook_bootstrap_calls_configure_utf8_stdio_guarded(self):
        # AC-2: HOOK_BOOTSTRAP calls configure_utf8_stdio() via a guarded import, AFTER the framework
        # scripts dir is on sys.path (so the import resolves), and the composed hook source carries it.
        bootstrap = self.mod.HOOK_BOOTSTRAP
        self.assertIn("import cli_stdio as _wf_cli_stdio", bootstrap)
        self.assertIn("_wf_cli_stdio.configure_utf8_stdio()", bootstrap)
        self.assertLess(
            bootstrap.index("_wf_sys.path.insert"),
            bootstrap.index("import cli_stdio"),
            "configure_utf8_stdio import must come after the sys.path insert",
        )
        # Best-effort: the import + call are wrapped in try/except so a hook rendered against an
        # old/transient tree lacking cli_stdio still runs.
        guarded = (
            "try:\n"
            "    import cli_stdio as _wf_cli_stdio\n"
            "\n"
            "    _wf_cli_stdio.configure_utf8_stdio()\n"
            "except Exception:\n"
            "    pass"
        )
        self.assertIn(guarded, bootstrap)
        composed = self.mod.compose_script("def main() -> int:\n    return 0\n")
        self.assertIn("_wf_cli_stdio.configure_utf8_stdio()", composed)

    def test_hook_bootstrap_tolerates_unimportable_cli_stdio(self):
        # AC-2 (best-effort): executing HOOK_BOOTSTRAP when cli_stdio (and venv_bootstrap) are
        # unimportable must NOT raise — the guarded try/except swallows the ImportError so the hook
        # still runs. Setting sys.modules[name] = None makes `import name` raise ImportError.
        import sys as _sys

        with tempfile.TemporaryDirectory() as tmp:
            ns = {"__file__": str(Path(tmp) / ".claude" / "hooks" / "hook.py")}
            with patch.dict(
                _sys.modules,
                {"cli_stdio": None, "venv_bootstrap": None, "subprocess_util": None},
            ):
                exec(compile(self.mod.HOOK_BOOTSTRAP, "<bootstrap>", "exec"), ns)  # must not raise

    def test_rendered_hook_body_decodes_utf8_stdin_payload(self):
        # AC-3: a composed hook body (real read_payload_text/load_payload/detect_file_path helpers)
        # decodes a non-ASCII UTF-8 stdin payload correctly. The child's std streams are forced to
        # cp1252 (simulating a native-Windows console) via PYTHONIOENCODING; without the bootstrap
        # stdin reconfigure the UTF-8 bytes would mis-decode. Platform-independent: cp1252 is always
        # available, so this runs identically on POSIX and never depends on the host being Windows.
        body = """
            def main() -> int:
                payload = load_payload(read_payload_text())
                sys.stdout.write("DECODED:" + detect_file_path(payload))
                sys.stdout.flush()
                return 0

            if __name__ == "__main__":
                raise SystemExit(main())
        """
        script = self.mod.compose_script(body)
        scripts_dir = SCRIPT_PATH.parent
        non_ascii = "docs/café/—résumé⚠.md"
        payload = json.dumps({"tool_input": {"file_path": non_ascii}})
        with tempfile.TemporaryDirectory() as tmp:
            hook = Path(tmp) / "hook.py"
            hook.write_text(script, encoding="utf-8")
            env = {
                **os.environ,
                "PYTHONIOENCODING": "cp1252:replace",
                "PYTHONPATH": str(scripts_dir),
                "WAVEFOUNDRY_SKIP_PYTHON_HEAL": "1",
            }
            result = subprocess.run(
                ["python3", str(hook)],
                input=payload,
                text=True,
                encoding="utf-8",
                capture_output=True,
                env=env,
                timeout=60,
            )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("DECODED:" + non_ascii, result.stdout)

    def test_simulate_spawn_encodes_input_as_utf8(self):
        # AC-4: the claude_simulate_hooks_source() spawn encodes input=payload as UTF-8 (errors=replace)
        # so a non-ASCII payload never triggers a locale-codepage encode error on Windows. Exec the
        # generated simulate source with the bootstrap imports stubbed (deterministic, no real spawn)
        # and a patched subprocess.run that records the kwargs the spawn is invoked with.
        import sys as _sys
        import types as _types

        sim_src = self.mod.claude_simulate_hooks_source()
        recorded: dict[str, object] = {}

        def fake_run(args, **kwargs):
            recorded["args"] = args
            recorded["kwargs"] = kwargs

            class _R:
                returncode = 0

            return _R()

        stub_vb = _types.ModuleType("venv_bootstrap")
        stub_vb.activate_tool_venv = lambda: None
        stub_cs = _types.ModuleType("cli_stdio")
        stub_cs.configure_utf8_stdio = lambda: None
        stub_su = _types.ModuleType("subprocess_util")
        stub_su.windowless_pythonw = lambda: None

        payload = "payload-—⚠"
        with patch.dict(
            _sys.modules,
            {"venv_bootstrap": stub_vb, "cli_stdio": stub_cs, "subprocess_util": stub_su},
        ), patch.object(subprocess, "run", fake_run):
            with tempfile.TemporaryDirectory() as tmp:
                ns = {
                    "__name__": "wavefoundry_sim_under_test",
                    "__file__": str(Path(tmp) / ".claude" / "hooks" / "simulate-hooks.py"),
                }
                exec(compile(sim_src, "<simulate>", "exec"), ns)
                rc = ns["main"](["post-edit", payload])
        self.assertEqual(rc, 0)
        kwargs = recorded["kwargs"]
        self.assertEqual(kwargs.get("encoding"), "utf-8", "simulate spawn must pin encoding=utf-8")
        self.assertEqual(kwargs.get("errors"), "replace", "simulate spawn must use errors=replace")
        self.assertEqual(kwargs.get("input"), payload, "the payload must be passed through unchanged")


class CopilotRemovalDetectionGateTests(unittest.TestCase):
    """Wave 1p9pe (1p9p7-bug renderer-overwrite-safety): copilot-artifact
    removal must key off `detect_platforms(repo_root)` — whether the REPO has
    copilot surfaces — never off the invocation's explicit `--platform` set.
    Pre-fix, `render_platform_surfaces --platform claude` on a copilot repo
    deleted the committed `.github/hooks/*` (the wave-1p9j0 DF-2 clobber).
    """

    _HOOK_SENTINEL = '{"sentinel": "operator-committed copilot hooks"}\n'

    def _run_main(self, repo_root: Path, *platform_args: str) -> None:
        sub_env = {**os.environ, "WAVEFOUNDRY_SKIP_PYTHON_HEAL": "1"}
        result = subprocess.run(
            ["python3", str(SCRIPT_PATH), "--repo-root", str(repo_root), *platform_args],
            cwd=PROJECT_ROOT,
            text=True,
            capture_output=True,
            check=False,
            env=sub_env,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def _seed_copilot_hooks(self, repo_root: Path) -> Path:
        hooks_dir = repo_root / ".github" / "hooks"
        hooks_dir.mkdir(parents=True)
        hooks_json = hooks_dir / "hooks.json"
        hooks_json.write_text(self._HOOK_SENTINEL, encoding="utf-8")
        (hooks_dir / "pre-tool-use.py").write_text("# committed hook body\n", encoding="utf-8")
        return hooks_json

    def test_explicit_non_copilot_render_preserves_copilot_hooks(self) -> None:
        # AC-4: `--platform claude` on a repo WITH .github/copilot-instructions.md
        # must not delete .github/hooks/* — detection, not the invocation's
        # platform set, decides removal.
        with tempfile.TemporaryDirectory() as temp_dir:
            repo_root = Path(temp_dir).resolve()
            (repo_root / ".github").mkdir()
            (repo_root / ".github" / "copilot-instructions.md").write_text("", encoding="utf-8")
            hooks_json = self._seed_copilot_hooks(repo_root)

            self._run_main(repo_root, "--platform", "claude")

            self.assertTrue(
                hooks_json.is_file(),
                ".github/hooks/hooks.json must survive an explicit non-copilot render on a copilot repo",
            )
            self.assertEqual(
                hooks_json.read_text(encoding="utf-8"), self._HOOK_SENTINEL,
                "the committed copilot hooks must be untouched (copilot was not in scope to re-render)",
            )
            self.assertTrue((repo_root / ".github" / "hooks" / "pre-tool-use.py").is_file())

    def test_no_copilot_repo_still_removes_stale_artifacts(self) -> None:
        # AC-5: on a repo with NO copilot surfaces, stale .github/hooks/*
        # copilot artifacts are still cleaned up — no regression.
        with tempfile.TemporaryDirectory() as temp_dir:
            repo_root = Path(temp_dir).resolve()
            hooks_json = self._seed_copilot_hooks(repo_root)  # stale, no instructions file

            self._run_main(repo_root, "--platform", "claude")

            self.assertFalse(hooks_json.exists(), "stale copilot hooks.json must be removed")
            self.assertFalse((repo_root / ".github" / "hooks" / "pre-tool-use.py").exists())

    def test_copilot_in_scope_still_renders_artifacts(self) -> None:
        # AC-8: the removal-guard fix must not suppress legitimate copilot
        # rendering — both via auto-detect and via an explicit --platform copilot.
        with tempfile.TemporaryDirectory() as temp_dir:
            # Auto-detect: repo with copilot-instructions.md renders/refreshes hooks.
            repo_root = Path(temp_dir).resolve()
            (repo_root / ".github").mkdir()
            (repo_root / ".github" / "copilot-instructions.md").write_text("", encoding="utf-8")
            self._run_main(repo_root)
            hooks_json = repo_root / ".github" / "hooks" / "hooks.json"
            self.assertTrue(hooks_json.is_file(), "auto-detect on a copilot repo must render copilot hooks")
            rendered = json.loads(hooks_json.read_text(encoding="utf-8"))
            self.assertIn("preToolUse", rendered["hooks"])

        with tempfile.TemporaryDirectory() as temp_dir:
            # Explicit --platform copilot on a repo without the instructions file:
            # cleanup (detection says no copilot) runs BEFORE the render, so the
            # explicit render still leaves fresh artifacts in place.
            repo_root = Path(temp_dir).resolve()
            self._run_main(repo_root, "--platform", "copilot")
            hooks_json = repo_root / ".github" / "hooks" / "hooks.json"
            self.assertTrue(hooks_json.is_file(), "explicit --platform copilot must render copilot hooks")


if __name__ == "__main__":
    unittest.main()


class ManifestChannelTests(unittest.TestCase):
    """Wave 1t72b (1t729): the renderer emits a JSON manifest of changed files
    recorded inside the write chokepoints — canonical producer, no log parsing."""

    def _render(self, root, manifest):
        mod = _load_render_module()
        import venv_bootstrap
        with patch.object(venv_bootstrap, "ensure_python_resolves", return_value="ok"):
            code = mod.main([
                "--repo-root", str(root), "--platform", "claude",
                "--manifest", str(manifest),
            ])
        self.assertEqual(code, 0)
        return json.loads(manifest.read_text(encoding="utf-8"))

    def test_first_render_lists_changed_files_and_rerender_is_empty(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir).resolve()
            (root / ".wavefoundry" / "framework" / "seeds").mkdir(parents=True)
            # Investigator-enabled repo with native surface dirs: render_agent_surfaces
            # must actually render its tier-3 files, not early-return — the
            # live-caught blind spot where a fixture without Investigator hid the
            # unconditional agent-surface writes.
            investigator = root / "docs" / "agents" / "investigator.md"
            investigator.parent.mkdir(parents=True)
            investigator.write_text("# Investigator\n", encoding="utf-8")
            (root / ".cursor").mkdir()
            (root / ".claude").mkdir()
            manifest = root / "m1.json"
            payload = self._render(root, manifest)
            self.assertIn("written", payload)
            self.assertTrue(payload["written"], "first render must write files")
            self.assertIn(".claude/agents/investigator.md", payload["written"],
                          "tier-3 agent surfaces are manifest-covered")
            for entry in payload["written"]:
                self.assertFalse(Path(entry).is_absolute(), "repo-relative paths only")
                self.assertTrue((root / entry).is_file(), f"manifest names a real file: {entry}")
            manifest2 = root / "m2.json"
            payload2 = self._render(root, manifest2)
            self.assertEqual(payload2["written"], [],
                             "byte-identical re-render changes nothing, "
                             "including the tier-3 agent surfaces")

    def test_no_manifest_argument_writes_no_manifest(self):
        mod = _load_render_module()
        import venv_bootstrap
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir).resolve()
            (root / ".wavefoundry" / "framework" / "seeds").mkdir(parents=True)
            with patch.object(venv_bootstrap, "ensure_python_resolves", return_value="ok"):
                self.assertEqual(
                    mod.main(["--repo-root", str(root), "--platform", "claude"]), 0
                )
            self.assertFalse(
                (root / "render-manifest.json").exists(),
                "no manifest file without the --manifest argument",
            )

    def test_claude_preferences_survive_actual_render_entry_and_repeat(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir).resolve()
            investigator = root / "docs/agents/investigator.md"
            investigator.parent.mkdir(parents=True)
            investigator.write_text("# Investigator\n", encoding="utf-8")
            wrapper = root / ".claude/agents/investigator.md"
            wrapper.parent.mkdir(parents=True)
            header = b"---\r\nname: custom-investigator\r\nmodel: sonnet\r\neffort: high\r\ntools: Read\r\ncustom: retained\r\n---\r\n"
            wrapper.write_bytes(header + b"\r\nStale generated body\r\n")
            payload = self._render(root, root / "m1.json")
            self.assertIn(".claude/agents/investigator.md", payload["written"])
            first = wrapper.read_bytes()
            self.assertTrue(first.startswith(header))
            self.assertIn(b"## Your job", first)
            second = self._render(root, root / "m2.json")
            self.assertEqual(second["written"], [])
            self.assertEqual(first, wrapper.read_bytes())

    def test_malformed_claude_header_warns_without_write_or_failed_exit(self):
        for header in (b"---\r\nmodel: sonnet\r\n", b"---\r\nmodel: sonnet\r\nmodel: inherit\r\n---\r\n"):
            with self.subTest(header=header), tempfile.TemporaryDirectory() as temp_dir:
                root = Path(temp_dir).resolve()
                investigator = root / "docs/agents/investigator.md"
                investigator.parent.mkdir(parents=True)
                investigator.write_text("# Investigator\n", encoding="utf-8")
                wrapper = root / ".claude/agents/investigator.md"
                wrapper.parent.mkdir(parents=True)
                original = header + b"\r\nExisting body without protocol markers\r\n"
                wrapper.write_bytes(original)
                for i in range(2):
                    with patch("sys.stderr", new_callable=io.StringIO) as stderr:
                        payload = self._render(root, root / f"m{i}.json")
                    self.assertIn("render_agent_surfaces: WARNING", stderr.getvalue())
                    self.assertNotIn(".claude/agents/investigator.md", payload["written"])
                    self.assertEqual(original, wrapper.read_bytes())


class ClaudePermissionsRenderTests(unittest.TestCase):
    """Wave 1u2b0 (1u2az): provenance-tracked MCP permission allowlist rendered
    into .claude/settings.json on the upgrade/install path only."""

    def setUp(self):
        scripts_dir = str(SCRIPT_PATH.parent)
        if scripts_dir not in sys.path:
            sys.path.insert(0, scripts_dir)
        self.mod = _load_render_module()
        import mcp_tool_roster
        self.roster = mcp_tool_roster

    @staticmethod
    def _settings_path(root: Path) -> Path:
        return root / ".claude" / "settings.json"

    def _read(self, root: Path) -> dict:
        return json.loads(self._settings_path(root).read_text(encoding="utf-8"))

    def test_low_risk_tools_and_published_lists_match_reviewed_membership(self):
        from upstream_fixture_support import source_repository_fixture

        expected = {
            "wf_mark_ac", "wf_mark_task", "wf_garden_docs", "index_build", "index_optimize",
            "wf_new_bug", "wf_new_change", "wf_new_documentation", "wf_new_enhancement",
            "wf_new_feature", "wf_new_maintenance", "wf_new_operations", "wf_new_refactor",
            "wf_new_task", "wf_new_tech_debt", "wf_memory_eval",
        }
        excluded = {
            "wf_upgrade", "wf_sync_surfaces", "wf_reload_mcp", "wf_open_gate", "wf_close_gate",
            "wf_close_wave", "wf_close_change", "wf_cleanup_work", "wf_run_sensors", "wf_review_event",
        }
        self.assertEqual(self.roster.LOW_RISK_WRITE_TOOLS, expected)
        self.assertTrue(excluded.isdisjoint(expected))
        self.assertEqual(set(self.roster.TOOL_TIERS.values()), {"read", "write"})
        for name in expected:
            self.assertEqual(self.roster.TOOL_TIERS[name], "write", name)
        framework = SCRIPT_PATH.parent.parent
        for path in (framework / "seeds/050-agent-entry-surface-bootstrap.prompt.md",
                     source_repository_fixture(SCRIPT_PATH.parents[3] / tool_contract_rel(SCRIPT_PATH.parents[3]))):
            with self.subTest(document=path.name):
                line, = [line for line in path.read_text(encoding="utf-8").splitlines()
                         if line.lstrip("- ").startswith("Low-risk tools:")]
                self.assertEqual(set(re.findall(r"`([a-z_]+)`", line)),
                                 expected - {"wf_new_change"} | {"wf_new_spec"})

    def test_low_risk_settings_select_only_literal_true_and_preserve_manual_rules(self):
        from declaration_support import base_declaration

        low_key = "wavefoundryAllowLowRiskWriteTools"
        full_key = "wavefoundryAllowWriteTools"
        owned = self.mod.PERMISSIONS_PROVENANCE_KEY
        with base_declaration(), tempfile.TemporaryDirectory() as td:
            root = Path(td)
            path = self._settings_path(root)
            path.parent.mkdir()
            reads = set(self.roster.allow_rules())
            low_rules = {self.roster.MCP_RULE_PREFIX + n for n in self.roster.LOW_RISK_WRITE_TOOLS - {"wf_new_change"} | {"wf_new_spec"}}
            for value in (None, False, "true", 1, True):
                with self.subTest(value=repr(value)):
                    settings = {} if value is None else {low_key: value}
                    path.write_text(json.dumps(settings), encoding="utf-8")
                    self.mod.render_claude_permissions(root)
                    result = self._read(root)
                    expected = reads | low_rules if value is True else reads
                    self.assertEqual(set(result["permissions"]["allow"]), expected)
                    self.assertEqual(set(result[owned]), expected)
            manual = self.roster.MCP_RULE_PREFIX + "wf_mark_task"
            path.write_text(json.dumps({low_key: True, "permissions": {"allow": [manual]}}), encoding="utf-8")
            self.mod.render_claude_permissions(root)
            result = self._read(root)
            self.assertNotIn(manual, result[owned])
            result[full_key] = True
            path.write_text(json.dumps(result), encoding="utf-8")
            self.mod.render_claude_permissions(root)
            result = self._read(root)
            self.assertEqual(set(result["permissions"]["allow"]), set(self.roster.allow_rules(True)))
            for key in (full_key, low_key):
                result.pop(key)
                path.write_text(json.dumps(result), encoding="utf-8")
                self.mod.render_claude_permissions(root)
                result = self._read(root)
                self.assertIn(manual, result["permissions"]["allow"])
                self.assertNotIn(manual, result[owned])
                expected = reads | low_rules if low_key in result else reads | {manual}
                self.assertEqual(set(result["permissions"]["allow"]), expected)

    # AC-1: read-tier allowlist matches the roster; byte-stable re-render.
    def test_render_emits_read_tier_allowlist_and_is_byte_stable(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            self.assertEqual(
                self.mod.main(
                    ["--repo-root", str(root), "--platform", "claude", "--include-permissions"]
                ),
                0,
            )
            data = self._read(root)
            self.assertNotIn("wavefoundryAllowLowRiskWriteTools", data)
            expected = list(self.roster.allow_rules(include_write=False))
            allow = data["permissions"]["allow"]
            self.assertEqual(sorted(r for r in allow if isinstance(r, str)), expected)
            self.assertEqual(data[self.mod.PERMISSIONS_PROVENANCE_KEY], expected)
            # No write-tier rule leaks into the default render.
            write_rules = set(self.roster.allow_rules(include_write=True)) - set(expected)
            self.assertTrue(write_rules, "roster sanity: a write tier exists")
            self.assertFalse(write_rules & set(allow))
            first = self._settings_path(root).read_bytes()
            self.assertEqual(
                self.mod.main(
                    ["--repo-root", str(root), "--platform", "claude", "--include-permissions"]
                ),
                0,
            )
            self.assertEqual(
                self._settings_path(root).read_bytes(),
                first,
                "re-render with no interleaved writers must be byte-stable",
            )

    # AC-1: operator/host entries survive value-identically after a host write.
    def test_operator_and_host_entries_preserved_value_identically(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            self.mod.main(
                ["--repo-root", str(root), "--platform", "claude", "--include-permissions"]
            )
            # Simulated host/operator write: appended allow rules (one naming a
            # wavefoundry write-tier tool), a deny list, an unknown key.
            data = self._read(root)
            data["permissions"]["allow"].append("Bash(npm test:*)")
            data["permissions"]["allow"].append("mcp__wavefoundry__wf_review_event")
            data["permissions"]["deny"] = ["WebFetch"]
            data["operatorCustomKey"] = {"kept": True}
            self._settings_path(root).write_text(
                json.dumps(data, indent=2) + "\n", encoding="utf-8"
            )
            self.mod.main(
                ["--repo-root", str(root), "--platform", "claude", "--include-permissions"]
            )
            after = self._read(root)
            allow = after["permissions"]["allow"]
            self.assertIn("Bash(npm test:*)", allow)
            self.assertIn("mcp__wavefoundry__wf_review_event", allow)
            self.assertEqual(allow.count("mcp__wavefoundry__wf_review_event"), 1)
            self.assertEqual(after["permissions"]["deny"], ["WebFetch"])
            self.assertEqual(after["operatorCustomKey"], {"kept": True})
            # The operator's wavefoundry-named rule is NEVER claimed.
            self.assertNotIn(
                "mcp__wavefoundry__wf_review_event",
                after[self.mod.PERMISSIONS_PROVENANCE_KEY],
            )

    # AC-2: a roster rename self-heals with no renderer code edit; the
    # operator-authored rule naming the SAME retired tool survives.
    def test_roster_rename_self_heals_and_operator_rule_survives(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            self.mod.main(
                ["--repo-root", str(root), "--platform", "claude", "--include-permissions"]
            )
            # Simulate a tool rename purely in roster data: retire code_hover,
            # introduce code_hover_v2. No renderer code edit.
            renamed = dict(self.roster.TOOL_TIERS)
            self.assertEqual(renamed.pop("code_hover"), "read")
            renamed["code_hover_v2"] = "read"
            # Operator separately authored a rule naming the retired tool.
            data = self._read(root)
            operator_rule = "mcp__wavefoundry__code_hover"
            self.assertIn(operator_rule, data[self.mod.PERMISSIONS_PROVENANCE_KEY])
            data["permissions"]["allow"].append("mcp__wavefoundry__code_hover(deep:*)")
            self._settings_path(root).write_text(
                json.dumps(data, indent=2) + "\n", encoding="utf-8"
            )
            with patch.dict(self.roster.TOOL_TIERS, renamed, clear=True):
                self.mod.render_claude_permissions(root)
            after = self._read(root)
            allow = after["permissions"]["allow"]
            self.assertNotIn(operator_rule, allow, "retired claimed rule must be pruned")
            self.assertIn("mcp__wavefoundry__code_hover_v2", allow)
            self.assertIn(
                "mcp__wavefoundry__code_hover(deep:*)", allow,
                "operator-authored rule naming a retired wavefoundry tool must survive",
            )
            self.assertIn(
                "mcp__wavefoundry__code_hover_v2",
                after[self.mod.PERMISSIONS_PROVENANCE_KEY],
            )

    # AC-3: write tier renders only under the operator-owned knob; clearing the
    # knob prunes the renderer's write-tier rules again.
    def test_write_tier_gated_by_operator_knob(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            self.mod.main(
                ["--repo-root", str(root), "--platform", "claude", "--include-permissions"]
            )
            probe = "mcp__wavefoundry__wf_close_wave"
            self.assertNotIn(probe, self._read(root)["permissions"]["allow"])
            data = self._read(root)
            data[self.mod.PERMISSIONS_WRITE_TIER_KEY] = True
            self._settings_path(root).write_text(
                json.dumps(data, indent=2) + "\n", encoding="utf-8"
            )
            self.mod.render_claude_permissions(root)
            enabled = self._read(root)
            self.assertIn(probe, enabled["permissions"]["allow"])
            self.assertIn(probe, enabled[self.mod.PERMISSIONS_PROVENANCE_KEY])
            enabled[self.mod.PERMISSIONS_WRITE_TIER_KEY] = False
            self._settings_path(root).write_text(
                json.dumps(enabled, indent=2) + "\n", encoding="utf-8"
            )
            self.mod.render_claude_permissions(root)
            disabled = self._read(root)
            self.assertNotIn(probe, disabled["permissions"]["allow"])
            self.assertNotIn(probe, disabled[self.mod.PERMISSIONS_PROVENANCE_KEY])

    # AC-3: the default (agent-reachable) render leaves permissions untouched.
    def test_default_render_never_touches_permissions(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            settings = self._settings_path(root)
            settings.parent.mkdir(parents=True)
            operator_permissions = {
                "allow": ["Bash(npm test:*)", "mcp__wavefoundry__wf_review_event"],
                "deny": ["WebFetch"],
            }
            settings.write_text(
                json.dumps({"permissions": operator_permissions}, indent=2) + "\n",
                encoding="utf-8",
            )
            self.assertEqual(
                self.mod.main(["--repo-root", str(root), "--platform", "claude"]), 0
            )
            after = self._read(root)
            self.assertEqual(after["permissions"], operator_permissions)
            self.assertNotIn(self.mod.PERMISSIONS_PROVENANCE_KEY, after)
            # And no wavefoundry read-tier rule appeared.
            self.assertNotIn("mcp__wavefoundry__code_search", after["permissions"]["allow"])

    def test_corrupt_settings_json_leaves_file_untouched(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            settings = self._settings_path(root)
            settings.parent.mkdir(parents=True)
            settings.write_text("{not json", encoding="utf-8")
            self.mod.render_claude_permissions(root)
            self.assertEqual(settings.read_text(encoding="utf-8"), "{not json")

    def test_valid_non_object_payload_leaves_file_untouched(self):
        # A top-level list is the same hazard as corrupt JSON: merging into a
        # fresh dict would DISCARD the operator payload. Same policy.
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            settings = self._settings_path(root)
            settings.parent.mkdir(parents=True)
            settings.write_text('["operator", "payload"]\n', encoding="utf-8")
            self.mod.render_claude_permissions(root)
            self.assertEqual(
                settings.read_text(encoding="utf-8"), '["operator", "payload"]\n'
            )

    def test_unreadable_settings_file_warns_and_does_not_raise(self):
        # `.claude/settings.json` is the most host-contended file in the tree
        # (Windows lock, read-only mode). The caller aborts the whole upgrade on a
        # non-zero exit on a post-extraction tree, so an OSError must never escape.
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            settings = self._settings_path(root)
            settings.parent.mkdir(parents=True)
            settings.write_text("{}\n", encoding="utf-8")
            # Wave 200ey (1zyv2): the renderer reads through the contained read.
            real_read = self.mod.contained_files.read_contained_bytes

            def boom(read_root, path, *args, **kwargs):
                if Path(path) == settings:
                    raise OSError(13, "locked by the host")
                return real_read(read_root, path, *args, **kwargs)

            with patch.object(self.mod.contained_files, "read_contained_bytes", boom):
                self.mod.render_claude_permissions(root)  # must not raise
            self.assertEqual(settings.read_text(encoding="utf-8"), "{}\n")

    def test_no_empty_managed_block_when_nothing_is_claimed_or_pruned(self):
        # The operator already hand-authored every roster-desired rule: those stay
        # operator-owned (never claimed), so the render must NOT materialize a
        # `wavefoundryManagedAllow: []` block in a file that had none.
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            settings = self._settings_path(root)
            settings.parent.mkdir(parents=True)
            payload = json.dumps(
                {"permissions": {"allow": list(self.roster.allow_rules(include_write=False))}},
                indent=2,
            ) + "\n"
            settings.write_text(payload, encoding="utf-8")
            self.mod.render_claude_permissions(root)
            self.assertEqual(settings.read_text(encoding="utf-8"), payload)
            self.assertNotIn(self.mod.PERMISSIONS_PROVENANCE_KEY, self._read(root))
            # Positive control: one missing rule and the render DOES write + claim.
            partial = list(self.roster.allow_rules(include_write=False))
            dropped = partial.pop()
            settings.write_text(
                json.dumps({"permissions": {"allow": partial}}, indent=2) + "\n",
                encoding="utf-8",
            )
            self.mod.render_claude_permissions(root)
            after = self._read(root)
            self.assertIn(dropped, after["permissions"]["allow"])
            self.assertEqual(after[self.mod.PERMISSIONS_PROVENANCE_KEY], [dropped])

    def test_permissions_only_renders_the_allowlist_and_nothing_else(self):
        # The upgrade's new-code backstop scope: the allowlist merge without
        # re-rendering unrelated surfaces mid-upgrade.
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            self.assertEqual(
                self.mod.main(
                    [
                        "--repo-root", str(root),
                        "--platform", "claude",
                        "--include-permissions",
                        "--permissions-only",
                    ]
                ),
                0,
            )
            self.assertEqual(
                sorted(
                    r for r in self._read(root)["permissions"]["allow"]
                    if isinstance(r, str)
                ),
                list(self.roster.allow_rules(include_write=False)),
            )
            for other in (".mcp.json", ".codex/config.toml", ".claude/hooks", ".wavefoundry/bin"):
                self.assertFalse((root / other).exists(), other)

    def test_permissions_only_alone_never_widens_permissions(self):
        # --permissions-only narrows SCOPE; --include-permissions remains the one
        # switch that enables permission rendering, so the P1 boundary keeps
        # exactly one gate to pin.
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            self.assertEqual(
                self.mod.main(
                    ["--repo-root", str(root), "--platform", "claude", "--permissions-only"]
                ),
                0,
            )
            self.assertFalse(self._settings_path(root).exists())


class SyncSurfacesNeverRendersPermissionsTests(unittest.TestCase):
    """Wave 1u2b0 council P1 (AC-3): permissions rendering is structurally
    unreachable from the agent-invocable render entry point. server_impl's
    wf_sync_surfaces shells out to this renderer with a fixed argv that never
    names the include-permissions switch; pinned here at source level, with
    the upgrade/install orchestrations as positive controls proving the pin is
    not vacuous."""

    SCRIPTS = SCRIPT_PATH.parent
    SWITCH = "--include-permissions"

    def test_server_impl_never_names_the_permissions_switch(self):
        source = source_path("server_impl.py").read_text(encoding="utf-8")
        self.assertNotIn(
            self.SWITCH,
            source,
            "server_impl.py (the agent-invocable wf_sync_surfaces path) must "
            "never name the renderer's permissions switch",
        )

    def test_server_runner_never_names_the_permissions_switch(self):
        source = (self.SCRIPTS / "server.py").read_text(encoding="utf-8")
        self.assertNotIn(self.SWITCH, source)

    def test_upgrade_and_install_orchestrations_pass_the_switch(self):
        # Positive controls: the two operator-run orchestrations DO pass it,
        # proving the negative pins above cannot rot into vacuity via a rename.
        for name in ("upgrade_wavefoundry.py", "setup_wavefoundry.py"):
            source = source_path(name).read_text(encoding="utf-8")
            self.assertIn(self.SWITCH, source, f"{name} must pass {self.SWITCH}")

    def test_renderer_default_is_off(self):
        mod = _load_render_module()
        args = mod.parse_args([])
        self.assertFalse(args.include_permissions)
        self.assertFalse(args.permissions_only)

    def test_server_impl_never_names_the_permissions_renderer_internals(self):
        # Stronger than the switch spelling alone: the agent-invocable server must
        # not reach the permissions renderer under ANY name — not the function, not
        # the provenance key, not the scope-narrowing switch.
        for name in ("server_impl.py", "server.py"):
            source = source_path(name).read_text(encoding="utf-8")
            for symbol in (
                "render_claude_permissions",
                "PERMISSIONS_PROVENANCE_KEY",
                "wavefoundryManagedAllow",
                "--permissions-only",
            ):
                self.assertNotIn(symbol, source, f"{name} must never name {symbol}")

    def test_permissions_only_switch_is_upgrade_orchestration_only(self):
        # Positive control for the negative pin above: the new-code backstop in the
        # upgrade orchestration DOES pass it, so a rename cannot make the pin vacuous.
        source = (self.SCRIPTS / "upgrade_wavefoundry.py").read_text(encoding="utf-8")
        self.assertIn("--permissions-only", source)


class RosterShipsInPackTests(unittest.TestCase):
    """The stdlib tool roster the permission render derives from must SHIP —
    mirrors reconcile_scan's pack-inclusion gate (a renderer dependency missing
    from the pack breaks every target's render, not just this repo's)."""

    SCRIPTS = SCRIPT_PATH.parent

    def test_mcp_tool_roster_not_excluded_from_pack(self):
        import importlib.util

        build_pack_path = self.SCRIPTS / "build_pack.py"
        spec = importlib.util.spec_from_file_location("build_pack_canonical", build_pack_path)
        bp = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(bp)
        self.assertNotIn("scripts/mcp_tool_roster.py", bp.EXCLUDED_REL_PATHS)
        # Assert the REAL ship gate, not just list membership.
        self.assertFalse(
            bp.should_exclude("scripts/mcp_tool_roster.py", "mcp_tool_roster.py"),
            "mcp_tool_roster.py must ship in the pack (should_exclude returned True)",
        )
        roster_path = self.SCRIPTS / "mcp_tool_roster.py"
        self.assertTrue(roster_path.is_file())
        self.assertNotIn("tests", roster_path.relative_to(self.SCRIPTS).parts)


class RosterRegistrationParityTests(unittest.TestCase):
    """Wave 1u2az AC-5: the stdlib roster module and the registered MCP
    surface agree exactly (AST census over server_impl.register_mcp_surface
    plus the server.py runner survivors)."""

    SCRIPTS = SCRIPT_PATH.parent

    def _census(self, file_name: str, fn_name: str, source: str | None = None) -> set[str]:
        import ast as _ast

        # Both def forms and both decorator forms: an `async def` tool, or a bare
        # `@mcp.tool` (no call parens), must not be invisible to this hard gate
        # while the runtime parity check only warns.
        def_kinds = (_ast.FunctionDef, _ast.AsyncFunctionDef)

        def _is_tool_decorator(dec) -> bool:
            target = dec.func if isinstance(dec, _ast.Call) else dec
            return isinstance(target, _ast.Attribute) and target.attr == "tool"

        if source is None:
            source = source_path(file_name).read_text(encoding="utf-8")
        found: set[str] = set()
        for node in _ast.walk(_ast.parse(source)):
            if isinstance(node, def_kinds) and node.name == fn_name:
                for inner in _ast.walk(node):
                    if isinstance(inner, def_kinds) and inner is not node:
                        if any(_is_tool_decorator(d) for d in inner.decorator_list):
                            found.add(inner.name)
        return found

    def test_census_sees_async_and_bare_decorator_tool_definitions(self):
        # Guards the census itself (runs the REAL _census over synthetic source):
        # a future `async def` tool or a bare `@mcp.tool` decorator must be
        # counted, or this hard gate silently stops gating while the runtime
        # parity check only ever warns.
        import textwrap

        source = textwrap.dedent(
            """
            def register_mcp_surface(mcp):
                @mcp.tool()
                def plain_tool():
                    pass

                @mcp.tool
                def bare_decorator_tool():
                    pass

                @mcp.tool()
                async def async_tool():
                    pass

                def not_a_tool():
                    pass
            """
        )
        self.assertEqual(
            self._census("<synthetic>", "register_mcp_surface", source=source),
            {"plain_tool", "bare_decorator_tool", "async_tool"},
        )

    def test_roster_matches_registration_census(self):
        scripts_dir = str(self.SCRIPTS)
        if scripts_dir not in sys.path:
            sys.path.insert(0, scripts_dir)
        import mcp_tool_roster as roster

        impl = self._census("server_impl.py", "register_mcp_surface")
        runner = self._census("server.py", "build_server")
        self.assertGreater(len(impl), 60, "census sanity: the surface is large")
        self.assertTrue(runner, "runner survivors must be registered in build_server")
        self.assertEqual(
            set(roster.TOOL_TIERS),
            impl | runner,
            "mcp_tool_roster.TOOL_TIERS must equal the registered tool surface "
            "(update the roster in the same change as any tool add/rename/remove)",
        )
        self.assertEqual(
            set(roster.RUNNER_TOOLS),
            runner,
            "RUNNER_TOOLS must be exactly the server.py-registered survivors",
        )
        self.assertTrue(
            set(roster.TOOL_TIERS.values()) <= {roster.TIER_READ, roster.TIER_WRITE}
        )

    def test_register_mcp_surface_consumes_the_roster(self):
        # The implementation side asserts parity at registration time
        # (warning-only; this test is the hard gate).
        source = source_path("server_impl.py").read_text(encoding="utf-8")
        self.assertIn('_load_script("mcp_tool_roster")', source)


# Rendered hooks that carry HOOK_BOOTSTRAP. The thin Stop launcher delegates to framework scripts.
_BOOTSTRAP_HOOKS = {
    ".claude/hooks/pre-edit.py": ("claude_pre_edit_source", "gate"),
    ".claude/hooks/post-edit.py": ("claude_post_edit_source", "degrade"),
    ".claude/hooks/simulate-hooks.py": ("claude_simulate_hooks_source", "spawner"),
    ".cursor/hooks/seed-warn.py": ("cursor_seed_warn_source", "gate"),
    ".cursor/hooks/framework-plan-warn.py": ("cursor_framework_warn_source", "gate"),
    ".cursor/hooks/docs-lint.py": ("cursor_docs_lint_source", "degrade"),
    ".cursor/hooks/after-file-edit.py": ("cursor_after_file_edit_source", "degrade"),
    ".github/hooks/pre-tool-use.py": ("copilot_pre_tool_use_source", "gate"),
    ".github/hooks/post-tool-use.py": ("copilot_post_tool_use_source", "degrade"),
    ".windsurf/hooks/seed-protect.py": ("windsurf_seed_protect_source", "gate"),
    ".windsurf/hooks/docs-lint.py": ("windsurf_docs_lint_source", "degrade"),
}
_NOTICE = "wavefoundry: hook running without the tool venv"
_SPAWN_RECORDER = (
    "import os as _wf_t_os, sys as _wf_t_sys\n"
    "if __name__ == '__main__' and _wf_t_os.environ.get('WF_TEST_SPAWN_LOG'):\n"
    "    with open(_wf_t_os.environ['WF_TEST_SPAWN_LOG'], 'a', encoding='utf-8') as _wf_t_log:\n"
    "        _wf_t_log.write(_wf_t_os.path.basename(__file__) + '\\n')\n"
    "    raise SystemExit(0)\n"
)


class HookVenvMismatchTests(unittest.TestCase):
    """Change 1zrag AC-10 to AC-13: rendered hooks degrade on an unusable tool venv."""

    def setUp(self):
        self.mod = _load_render_module()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.root = self.base / "repo"
        scripts = self.root / ".wavefoundry/framework/scripts"
        shutil.copytree(SCRIPT_PATH.parent, scripts,
                        ignore=shutil.ignore_patterns("tests", "__pycache__", "*.pyc", "benchmarks"))
        # Spawn recorder: a CHILD run of indexer.py or docs_lint.py logs itself and exits before any
        # activation; in-process loads (``__name__`` is not ``__main__``) are unaffected.
        for name in ("indexer.py", "docs_lint.py"):
            path = scripts / name
            text = path.read_text(encoding="utf-8")
            marker = "from __future__ import annotations\n"
            self.assertIn(marker, text)
            path.write_text(text.replace(marker, marker + _SPAWN_RECORDER, 1), encoding="utf-8")
        (self.root / "docs").mkdir()
        (self.root / "src").mkdir()
        self.index = self.root / ".wavefoundry/index"
        self.spawn_log = self.base / "spawns.log"
        for rel, (source, _cls) in _BOOTSTRAP_HOOKS.items():
            target = self.root / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(getattr(self.mod, source)(), encoding="utf-8")
        minor = sys.version_info[1]
        self.mismatched = self._venv("mismatched", f"{sys.version_info[0]}.{minor - 1}.0", site=False)
        self.usable = self._venv("usable", f"{sys.version_info[0]}.{minor}.0", site=True)

    def _venv(self, name, version, *, site):
        # The layout comes from the bootstrap itself, so it is the platform's
        # (``Scripts\python.exe`` and ``Lib\site-packages`` on Windows).
        import venv_bootstrap
        venv = self.base / name
        with patch.dict(os.environ, {"WAVEFOUNDRY_TOOL_VENV": str(venv)}):
            python = venv_bootstrap.tool_venv_python()
        python.parent.mkdir(parents=True)
        python.write_text("")
        (venv / "pyvenv.cfg").write_text(f"version = {version}\n", encoding="utf-8")
        if site:
            venv_bootstrap._venv_site_packages(venv).mkdir(parents=True)
        return venv

    def _payload(self, path):
        path = str(path)
        return json.dumps({"tool_name": "Edit", "tool_input": {"file_path": path},
                           "toolName": "edit", "toolArgs": json.dumps({"path": path}),
                           "file_path": path})

    def _run(self, rel, payload, venv, *, args=(), isolated=True):
        env = {k: v for k, v in os.environ.items() if k not in {"PYTHONPATH", "WAVEFOUNDRY_TOOL_VENV"}}
        env.update(WAVEFOUNDRY_TOOL_VENV=str(venv), WF_TEST_SPAWN_LOG=str(self.spawn_log),
                   CLAUDE_PROJECT_DIR=str(self.root))
        # -S: the hook interpreter has no site-packages, like a system python3 after an upgrade.
        argv = [sys.executable, "-B", *(["-S"] if isolated else []), str(self.root / rel), *args]
        return subprocess.run(argv, input=payload, text=True, capture_output=True, cwd=str(self.root),
                              env=env, timeout=120, check=False)

    def _guards(self, enabled):
        path = self.root / ".wavefoundry/guard-overrides.json"
        if enabled:
            path.write_text(json.dumps({"seed_edit_allowed": {"enabled": True},
                                        "framework_edit_allowed": {"enabled": True}}), encoding="utf-8")
        else:
            path.unlink(missing_ok=True)

    def _spawns(self):
        return self.spawn_log.read_text(encoding="utf-8").split() if self.spawn_log.exists() else []

    def test_every_census_hook_degrades_with_one_stderr_notice_and_no_exit_two(self):
        # AC-10: an ungated, non-docs path, so every hook's own verdict is 0.
        payload = self._payload(self.root / "src/app.py")
        for rel in _BOOTSTRAP_HOOKS:
            with self.subTest(rel):
                args = ("pre-edit", payload) if rel.endswith("simulate-hooks.py") else ()
                result = self._run(rel, payload, self.mismatched, args=args)
                notices = [line for line in result.stderr.splitlines() if line.startswith(_NOTICE)]
                # One notice per bootstrap: simulate-hooks also passes through the stderr of the
                # hook body it spawns, which carries its own.
                self.assertEqual(len(notices), 2 if args else 1, result.stderr)
                self.assertIn("wf setup", notices[0])
                self.assertNotIn("built for Python", result.stderr)
                self.assertNotIn(_NOTICE, result.stdout)
                self.assertEqual(result.returncode, 0, result.stderr)

    def test_usable_and_absent_venvs_keep_hooks_silent(self):
        payload = self._payload(self.root / "src/app.py")
        for venv in (self.usable, self.base / "absent"):
            for rel in (".claude/hooks/pre-edit.py", ".claude/hooks/post-edit.py"):
                with self.subTest(venv=venv.name, hook=rel):
                    result = self._run(rel, payload, venv)
                    self.assertNotIn(_NOTICE, result.stderr)
                    self.assertEqual(result.returncode, 0, result.stderr)

    def test_raised_activation_degrades_the_same_way(self):
        # AC-10: an activation that raises something other than SystemExit (here the
        # console-encoding failure a guard print can hit) sets the same degraded state.
        bootstrap = self.root / ".wavefoundry/framework/scripts/venv_bootstrap.py"
        text = bootstrap.read_text(encoding="utf-8")
        anchor = "    venv_base = tool_venv_base()\n"
        self.assertEqual(text.count(anchor), 1)
        bootstrap.write_text(
            text.replace(anchor, "    raise UnicodeEncodeError('cp1252', 'x', 0, 1, 'patched')\n" + anchor),
            encoding="utf-8")
        self.index.mkdir(parents=True)
        docs_payload = self._payload(self.root / "docs/page.md")
        for rel in _BOOTSTRAP_HOOKS:
            with self.subTest(rel):
                args = ("pre-edit", docs_payload) if rel.endswith("simulate-hooks.py") else ()
                result = self._run(rel, docs_payload, self.usable, args=args)
                notices = [line for line in result.stderr.splitlines() if line.startswith(_NOTICE)]
                self.assertEqual(len(notices), 2 if args else 1, result.stderr)
                self.assertIn("activation failed", notices[0])
                self.assertEqual(result.returncode, 0, result.stderr)
        # A raised activation records no deferral, so the in-process indexer.py loads are skipped.
        self.assertFalse((self.index / "reindex-pending").exists())
        self.assertEqual(self._spawns(), [])

    def test_gate_hooks_explain_approval_and_identify_guarded_install_hosts(self):
        # Discover the installed gate hooks from rendered bodies, independently of the seed.
        import ast
        hosts = {".claude": "Claude", ".github": "Copilot", ".cursor": "Cursor",
                 ".windsurf": "Windsurf"}
        for platform in self.mod.detect_platforms(self.root) | {"copilot"}:
            self.mod.render_platform_entrypoints(self.root, platform)
        files = ("AGENTS.md", "docs/prompts/install.prompt.md",
                 ".wavefoundry/framework/seeds/100-x.prompt.md")
        install_hosts = {rel: set() for rel in files[:2]}
        self._guards(False)
        candidates = [p for p in self.root.glob(".*/hooks/*.py")
                      if any(isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                             and node.func.id == "guard_enabled"
                             for node in ast.walk(ast.parse(p.read_text(encoding="utf-8"))))]
        self.assertTrue(candidates)
        for hook in candidates:
            rel = hook.relative_to(self.root).as_posix()
            host = hosts[hook.relative_to(self.root).parts[0]]
            for path in files:
                with self.subTest(host=host, hook=rel, path=path):
                    result = self._run(rel, self._payload(self.root / path), self.usable)
                    if result.returncode == 0:
                        continue
                    self.assertEqual(result.returncode, 10 if host == "Cursor" else 2)
                    message = (result.stdout if host == "Cursor" else result.stderr).strip()
                    if host in {"Claude", "Copilot"}:
                        self.assertTrue(message.startswith("BLOCKED:"), message)
                    message.encode("ascii")
                    gate = "seed_edit_allowed" if "seed_edit_allowed" in message else "framework_edit_allowed"
                    self.assertIn(f"wf_open_gate(gate='{gate}')", message)
                    self.assertIn(f"wf gate open {gate}", message)
                    self.assertIn("Ask the operator before opening", message)
                    self.assertNotIn("enabled: true", message)
                    if path in install_hosts:
                        self.assertEqual(gate, "framework_edit_allowed")
                        install_hosts[path].add(host)
        seed = next((SCRIPT_PATH.parents[1] / "seeds").glob("012-*.md")).read_text(encoding="utf-8")
        section = seed.split("### 2.1.5 ", 1)[1].split("\n### ", 1)[0]
        named = section.split("The affected hosts are ", 1)[1].split(".", 1)[0]
        for path, observed in install_hosts.items():
            self.assertEqual(observed, {host for host in hosts.values() if host in named}, path)
        self.assertIn("With Windsurf alone, mark this row `[~]`", section)

    def test_gate_verdicts_match_a_usable_venv_path_for_path(self):
        # AC-11: per-host block signals, unchanged by the mismatch.
        seed = self.root / ".wavefoundry/framework/seeds/100-x.prompt.md"
        framework = self.root / ".wavefoundry/framework/scripts/x.py"
        ungated = self.root / "src/app.py"
        closed = {  # (exit, message stream) with every gate closed
            ".claude/hooks/pre-edit.py": {seed: (2, "stderr"), framework: (2, "stderr"), ungated: (0, None)},
            ".github/hooks/pre-tool-use.py": {seed: (2, "stderr"), framework: (2, "stderr"), ungated: (0, None)},
            ".windsurf/hooks/seed-protect.py": {seed: (2, "stderr"), framework: (0, None), ungated: (0, None)},
            ".cursor/hooks/seed-warn.py": {seed: (10, "stdout"), framework: (0, None), ungated: (0, None)},
            ".cursor/hooks/framework-plan-warn.py": {seed: (10, "stdout"), framework: (10, "stdout"),
                                                     ungated: (0, None)},
        }
        def verdict(rel, path, venv, isolated):
            result = self._run(rel, self._payload(path), venv, isolated=isolated)
            stderr = "\n".join(line for line in result.stderr.splitlines() if not line.startswith(_NOTICE))
            stream = "stderr" if stderr.strip() else "stdout" if result.stdout.strip() else None
            return result.returncode, stream
        for enabled in (False, True):
            self._guards(enabled)
            for rel, expected in closed.items():
                for path, signal in expected.items():
                    with self.subTest(gates_open=enabled, hook=rel, path=path.name):
                        mismatched = verdict(rel, path, self.mismatched, True)
                        usable = verdict(rel, path, self.usable, False)
                        self.assertEqual(mismatched, usable)
                        self.assertEqual(mismatched, (0, None) if enabled else signal)

    def test_degrade_hooks_complete_quietly_and_keep_the_reindex_marker(self):
        # AC-12, with a control run proving the spawn recorder sees real children.
        self.index.mkdir(parents=True)
        marker = self.index / "reindex-pending"
        docs_payload = self._payload(self.root / "docs/page.md")
        stop = ".claude/hooks/wf-stop.py"
        (self.root / "AGENTS.md").touch()
        (self.root / stop).write_text(self.mod.claude_stop_coordinator_source(), encoding="utf-8")
        # Projection has independent detached-process coverage and must not
        # keep writing cache files during this fixture's teardown.
        (self.root / ".wavefoundry/framework/scripts/project_context_efficiency.py").unlink()
        for rel in (".claude/hooks/post-edit.py", ".cursor/hooks/docs-lint.py", ".cursor/hooks/after-file-edit.py",
                    ".github/hooks/post-tool-use.py", ".windsurf/hooks/docs-lint.py", stop):
            with self.subTest(rel):
                payload = "{}" if rel == stop else docs_payload
                result = self._run(rel, payload, self.mismatched)
                self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(marker.exists(), "the deferral keeps the in-process indexer.py loads marking")
        result = self._run(".claude/hooks/simulate-hooks.py", "", self.mismatched,
                           args=("pre-edit", self._payload(self.root / ".wavefoundry/framework/seeds/1.prompt.md")))
        self.assertEqual(result.returncode, 2, "simulate-hooks returns its spawned hook's exit code")
        time.sleep(1.0)
        self.assertNotIn("docs_lint.py", self._spawns())
        self.assertNotIn("indexer.py", self._spawns())
        self.assertTrue(marker.exists(), "a skipped flush never consumes the marker")
        # Control: with a usable venv the same hooks DO spawn the children the recorder logs.
        result = self._run(".claude/hooks/post-edit.py", docs_payload, self.usable, isolated=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("docs_lint.py", self._spawns())
        result = self._run(stop, "{}", self.usable, isolated=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        deadline = time.time() + 30
        finished = self.index / "hook-reindex.last-spawn"
        while not finished.exists() and time.time() < deadline:
            time.sleep(0.2)
        self.assertTrue(finished.exists(), self._spawns())
        self.assertIn("indexer.py", self._spawns())
        self.assertFalse(marker.exists(), "the usable-venv flush consumed the marker")

    def test_committed_rendered_hooks_match_the_renderer(self):
        # AC-13: every committed hook is byte-identical to a fresh render of all hosts.
        # Change 20rvq: under a changed distribution declaration (a profile run whose
        # loaded declaration differs from the shipped one) the pre-edit hook's two
        # declaration-dependent assignments are verified against the effective roster
        # and the actual source bytes instead; every other byte and every other hook
        # stays byte-exact. The branch is chosen by the loaded declaration, never by an
        # observed difference. A profile overlay may also change the modernization
        # briefing's single item noun; only that anchored occurrence is substituted.
        # The base profile still uses raw equality, including the extensions digest.
        from declaration_support import _normalized, declaration_profile_mismatch
        from record_layout_support import SHIPPED_DECLARATION, SHIPPED_DEFAULTS, expected_profile
        expected = expected_profile()
        base_item = expected.base.modules.get("vocabulary_profile", {}).get(
            "ITEM_NAME", SHIPPED_DEFAULTS["vocabulary_profile"]["ITEM_NAME"]).lower()
        effective_item = expected.constants()["vocabulary_profile"]["ITEM_NAME"].lower()
        declaration_aware = _normalized(expected.declaration()) != _normalized(SHIPPED_DECLARATION)
        if declaration_aware:
            self.assertIsNone(declaration_profile_mismatch(expected))
        repo = PROJECT_ROOT.parent
        render_root = self.base / "render"
        for directory in (".claude/hooks", ".cursor/hooks", ".github/hooks", ".windsurf/hooks"):
            (render_root / directory).mkdir(parents=True)
        result = subprocess.run(
            [sys.executable, str(SCRIPT_PATH), "--repo-root", str(render_root),
             "--platform", "claude", "--platform", "cursor", "--platform", "copilot", "--platform", "windsurf"],
            cwd=str(repo), text=True, capture_output=True, check=False,
            env={**os.environ, "WAVEFOUNDRY_SKIP_PYTHON_HEAL": "1"}, timeout=300)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        for rel in [*_BOOTSTRAP_HOOKS, ".claude/hooks/wf-session-start.py", ".claude/hooks/wf-modernization-briefing.py",
                    ".claude/hooks/wf-stop.py"]:
            with self.subTest(rel):
                committed = (repo / rel).read_bytes()
                fresh = (render_root / rel).read_bytes()
                if declaration_aware and rel == ".claude/hooks/pre-edit.py":
                    problems = _declaration_aware_pre_edit_parity(
                        committed, fresh, expected_names=_expected_core_read_names(committed, expected.declaration()),
                        roster_digest=_source_digest(repo, "mcp_tool_roster.py"),
                        extensions_digest=_source_digest(repo, "mcp_tool_extensions.py"))
                    self.assertEqual(problems, [], f"{rel} differs from the renderer beyond the declaration data")
                    hidden = expected.declaration().get("EXTENSION_HIDDEN_TOOLS") or ()
                    if "wf_gpu_doctor" in hidden:  # The declared profile's literal anchor.
                        fresh_names, _matches = _assignment_value(fresh.splitlines(keepends=True), _CORE_READ_TOOLS_LINE)
                        self.assertNotIn("mcp__wavefoundry__wf_gpu_doctor", fresh_names)
                    continue
                if rel == ".claude/hooks/wf-modernization-briefing.py" and base_item != effective_item:
                    before = f"Stay within the assigned {base_item}/ACs".encode("utf-8")
                    after = f"Stay within the assigned {effective_item}/ACs".encode("utf-8")
                    self.assertEqual(committed.count(before), 1, "committed briefing must have exactly one base noun")
                    self.assertEqual(fresh.count(after), 1, "rendered briefing must have exactly one effective noun")
                    committed = committed.replace(before, after, 1)
                self.assertEqual(committed, fresh, f"{rel} differs from the renderer; regenerate with wf_sync_surfaces")


_CORE_READ_TOOLS_LINE = b"CORE_READ_TOOLS = "
_CORE_READ_CONTRACT_LINE = b"CORE_READ_CONTRACT = "


def _source_digest(repo: Path, name: str) -> str:
    import hashlib
    return hashlib.sha256((repo / ".wavefoundry/framework/scripts" / name).read_bytes()).hexdigest()


def _assignment_value(lines, prefix):
    """The parsed right-hand side of the single line starting with ``prefix``,
    and its index; ``None`` unless exactly one such line exists."""
    import ast
    matches = [index for index, line in enumerate(lines) if line.startswith(prefix)]
    if len(matches) != 1:
        return None, matches
    return ast.literal_eval(lines[matches[0]][len(prefix):].decode("utf-8").strip()), matches


def _expected_core_read_names(committed_hook: bytes, declaration: dict) -> tuple:
    """Names the fresh hook must grant under ``declaration``, derived without
    the renderer's code (change 20wqb: every effective read-tier name). Start
    from the committed default hook's names (proven byte-exact by the default
    run), drop replacements raised to ``write``, add read ``alias_for_core``
    names, declared ``read`` extension tools and aliases of read names (judged
    before hiding), then drop hidden names and sort."""
    import mcp_tool_roster as roster
    prefix = roster.MCP_RULE_PREFIX
    names, _matches = _assignment_value(committed_hook.splitlines(keepends=True), _CORE_READ_TOOLS_LINE)
    committed = {name[len(prefix):] for name in names}
    read = set(committed)
    for entries in (declaration.get("EXTENSION_REPLACEMENTS") or {}).values():
        for core, spec in (entries.items() if isinstance(entries, dict) else ()):
            if not isinstance(spec, dict):
                continue
            if spec.get("tier") == "write":
                read.discard(core)
            if core in committed and spec.get("alias_for_core"):
                read.add(spec["alias_for_core"])
    read.update(name for name, tier in (declaration.get("EXTENSION_TOOL_TIERS") or {}).items() if tier == "read")
    for alias, canonical in (declaration.get("EXTENSION_TOOL_ALIASES") or {}).items():
        if canonical in read:
            read.add(alias)
    read -= set(declaration.get("EXTENSION_HIDDEN_TOOLS") or ())
    return tuple(sorted(prefix + name for name in read))


def _declaration_aware_pre_edit_parity(committed: bytes, fresh: bytes, *, expected_names, roster_digest, extensions_digest) -> list:
    """Problems with ``fresh`` as a render of the committed pre-edit hook under a
    changed declaration; empty when parity holds. Only the ``CORE_READ_TOOLS`` line
    and the ``mcp_tool_extensions.py`` digest value may differ, each pinned to an
    independent oracle; the roster digest stays byte-exact."""
    problems = []
    committed_lines = committed.splitlines(keepends=True)
    fresh_lines = fresh.splitlines(keepends=True)
    if len(committed_lines) != len(fresh_lines):
        return ["line count differs"]
    allowed = set()
    values = {}
    positions = {}
    for label, prefix in (("tools", _CORE_READ_TOOLS_LINE), ("contract", _CORE_READ_CONTRACT_LINE)):
        for side, lines in (("committed", committed_lines), ("fresh", fresh_lines)):
            value, matches = _assignment_value(lines, prefix)
            if len(matches) != 1:
                problems.append(f"{side} hook has {len(matches)} {label} assignment lines")
                continue
            values[(side, label)] = value
            positions[(side, label)] = matches[0]
        if positions.get(("committed", label)) != positions.get(("fresh", label)):
            problems.append(f"{label} assignment line moved")
        allowed.add(positions.get(("committed", label)))
    if problems:
        return problems
    differing = [index for index, (left, right) in enumerate(zip(committed_lines, fresh_lines)) if left != right]
    unexpected = [index for index in differing if index not in allowed]
    if unexpected:
        problems.append(f"bytes differ outside the declaration data at line(s) {unexpected}")
    if tuple(values[("fresh", "tools")]) != tuple(expected_names) or not expected_names:
        problems.append("fresh CORE_READ_TOOLS does not equal the expected names")
    contract = values[("fresh", "contract")]
    if not isinstance(contract, dict) or len(contract) != 2 or set(contract) != {"mcp_tool_roster.py", "mcp_tool_extensions.py"}:
        problems.append("fresh CORE_READ_CONTRACT does not hold exactly the two permission sources")
        return problems
    if contract["mcp_tool_roster.py"] != roster_digest or contract["mcp_tool_roster.py"] != values[("committed", "contract")].get("mcp_tool_roster.py"):
        problems.append("roster digest is not byte-exact")
    if contract["mcp_tool_extensions.py"] != extensions_digest:
        problems.append("extensions digest does not match the actual source bytes")
    return problems


class DeclarationAwareHookParityTests(unittest.TestCase):
    """Change 20rvq AC-4: the declaration-aware comparison refuses every known-bad
    shape, in every profile, so the relaxed branch cannot hide a hook regression."""

    def _hook(self, names="('a', 'b')", roster="r1", extensions="e1", *, tail=b"print('tail')\n"):
        return (b"#!/usr/bin/env python3\n" + b"CORE_READ_TOOLS = " + names.encode() + b"\n"
                + b"CORE_READ_CONTRACT = {'mcp_tool_roster.py': " + repr(roster).encode()
                + b", 'mcp_tool_extensions.py': " + repr(extensions).encode() + b"}\n" + tail)

    def _check(self, fresh, committed=None, expected=("a",)):
        return _declaration_aware_pre_edit_parity(committed or self._hook(), fresh, expected_names=expected,
                                                   roster_digest="r1", extensions_digest="e2")

    def test_only_the_names_line_and_extensions_digest_may_differ(self):
        self.assertEqual(self._check(self._hook("('a',)", extensions="e2")), [])

    def test_known_bad_shapes_are_refused(self):
        # Each case is refused for its own named reason, at an equal line count where
        # the shape allows it, so a case cannot pass through a different check.
        contract = b"CORE_READ_CONTRACT = {'mcp_tool_roster.py': 'r1', 'mcp_tool_extensions.py': 'e2'}\n"
        cases = {
            "name added": (self._hook("('a', 'c')", extensions="e2"), "expected names"),
            "name removed": (self._hook("()", extensions="e2"), "expected names"),
            "roster digest changed": (self._hook("('a',)", roster="r2", extensions="e2"), "roster digest"),
            "unrelated byte": (self._hook("('a',)", extensions="e2", tail=b"print('tail!')\n"), "outside the declaration data"),
            "duplicated assignment": (self._hook("('a',)", extensions="e2", tail=b"CORE_READ_TOOLS = ('a',)\n"), "assignment lines"),
            "moved assignment": (b"#!/usr/bin/env python3\nprint('tail')\nCORE_READ_TOOLS = ('a',)\n" + contract, "line moved"),
            "swapped assignments": (b"#!/usr/bin/env python3\n" + contract + b"CORE_READ_TOOLS = ('a',)\nprint('tail')\n", "line moved"),
            "stale extensions digest": (self._hook("('a',)", extensions="e1"), "extensions digest"),
            "line count differs": (self._hook("('a',)", extensions="e2") + b"x = 1\n", "line count"),
            "fail-closed empty render": (b"#!/usr/bin/env python3\nCORE_READ_TOOLS = ()\nCORE_READ_CONTRACT = {}\nprint('tail')\n", "expected names"),
        }
        for label, (fresh, reason) in cases.items():
            with self.subTest(label):
                problems = self._check(fresh)
                self.assertTrue(any(reason in problem for problem in problems), problems)
        with self.subTest("empty expectation"):
            self.assertIn("fresh CORE_READ_TOOLS does not equal the expected names",
                          self._check(self._hook("()", extensions="e2"), expected=()))

    def test_expected_names_follow_effective_read_tiers(self):
        # Change 20wqb: overrides and read replacements stay exempt, a read
        # replacement's alias_for_core and an alias of a hidden read name are
        # added, the hidden name and a replacement raised to write are dropped.
        committed = self._hook("('mcp__wavefoundry__code_read', 'mcp__wavefoundry__wf_gpu_doctor', 'mcp__wavefoundry__wf_help')")
        declaration = {"EXTENSION_HIDDEN_TOOLS": ["wf_gpu_doctor"], "EXTENSION_OVERRIDES": {"m": ["code_read"]},
                       "EXTENSION_REPLACEMENTS": {"m": {"wf_help": {"alias_for_core": "x"}}},
                       "EXTENSION_TOOL_TIERS": {"dist_read": "read", "dist_write": "write"},
                       "EXTENSION_TOOL_ALIASES": {"wf_alias_gpu_doctor": "wf_gpu_doctor", "y": "dist_write"}}
        self.assertEqual(_expected_core_read_names(committed, declaration),
                         ("mcp__wavefoundry__code_read", "mcp__wavefoundry__dist_read",
                          "mcp__wavefoundry__wf_alias_gpu_doctor", "mcp__wavefoundry__wf_help",
                          "mcp__wavefoundry__x"))
        raised = {"EXTENSION_REPLACEMENTS": {"m": {"wf_help": {"alias_for_core": "x", "tier": "write"}}}}
        self.assertEqual(_expected_core_read_names(committed, raised),
                         ("mcp__wavefoundry__code_read", "mcp__wavefoundry__wf_gpu_doctor", "mcp__wavefoundry__x"))
        self.assertEqual(_expected_core_read_names(committed, {}),
                         ("mcp__wavefoundry__code_read", "mcp__wavefoundry__wf_gpu_doctor", "mcp__wavefoundry__wf_help"))


class IdentityBoundPlatformRemovalTests(unittest.TestCase):
    def test_cleanup_preserves_directory_fifo_and_continues_to_regular_file(self):
        mod = _load_render_module()
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            directory = root / 'stale-dir'; directory.mkdir()
            ordinary = root / 'stale-file'; ordinary.write_bytes(b'old')
            refused = [directory]
            fifo = root / 'stale-fifo'
            if hasattr(os, 'mkfifo'):
                os.mkfifo(fifo); refused.append(fifo)
            error = io.StringIO()
            refusal = None
            with contextlib.redirect_stderr(error):
                try:
                    mod.remove_files(refused + [ordinary], root=root)
                except OSError as exc:
                    refusal = exc
            self.assertIsNone(refusal, 'refused cleanup must report and continue')
            self.assertTrue(directory.is_dir()); self.assertFalse(ordinary.exists())
            if hasattr(os, 'mkfifo'): self.assertTrue(stat.S_ISFIFO(fifo.lstat().st_mode))
            self.assertIn('entry preserved', error.getvalue()); self.assertIn('retry', error.getvalue())

    def test_skipped_link_does_not_authorize_write_and_inspection_is_path_free(self):
        mod = _load_render_module()
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve(); path = root / 'stale'; target = root / 'target'
            target.write_bytes(b'protected')
            if os.name != 'nt':
                path.symlink_to(target)
                with contextlib.redirect_stderr(io.StringIO()): mod.remove_files([path], root=root)
                with self.assertRaisesRegex(RuntimeError, 'refused to write stale'):
                    mod.write_text(path, 'unsafe', root=root)
                self.assertEqual(target.read_bytes(), b'protected'); self.assertTrue(path.is_symlink())
            actual = os.lstat
            def deny(candidate, *args, **kwargs):
                if Path(candidate) == path: raise PermissionError('private absolute inspection detail')
                return actual(candidate, *args, **kwargs)
            with patch.object(mod.os, 'lstat', side_effect=deny):
                with self.assertRaisesRegex(RuntimeError, r'^refused to write stale \(PermissionError\)$'):
                    mod.write_text(path, 'unsafe', root=root)

    def test_ordinary_missing_internal_parent_and_final_link_cells(self):
        mod = _load_render_module()
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            actual = root / "actual"
            actual.mkdir()
            old = actual / "old"
            old.write_bytes(b"old")
            if os.name != "nt":
                linked = root / "linked"
                linked.symlink_to(actual, target_is_directory=True)
                mod.remove_files([linked / "old", linked / "missing"], root=root)
                self.assertEqual(old.read_bytes(), b"old")
                old.write_bytes(b"preserved")
                final = actual / "final"
                final.symlink_to(old)
                mod.remove_files([final], root=root)
                self.assertTrue(final.is_symlink())
                self.assertEqual(old.read_bytes(), b"preserved")
            else:
                mod.remove_files([old, root / "missing"], root=root)
                self.assertFalse(old.exists())

    def test_remove_files_and_retired_launchers_preserve_replaced_entries(self):
        mod = _load_render_module()
        for retired in (False, True):
            for descriptor in ((True, False) if mod.contained_files._DIR_FD_SUPPORTED else (False,)):
                with self.subTest(retired=retired, descriptor=descriptor), tempfile.TemporaryDirectory() as temporary:
                    root = Path(temporary).resolve()
                    old = root / ".wavefoundry" / "bin" / "upgrade-wavefoundry.bat"
                    old.parent.mkdir(parents=True)
                    old.write_bytes(b"original")
                    saved = old.with_name("saved")
                    fired = []

                    def replace(stage):
                        if stage == "unlink" and not fired:
                            old.rename(saved)
                            old.write_bytes(b"replacement")
                            fired.append(True)

                    with patch.object(mod.contained_files, "_checkpoint", side_effect=replace), \
                            patch.object(mod.contained_files, "_dir_fd_supported", return_value=descriptor):
                        if retired:
                            mod.render_bin_launchers(root)
                        else:
                            mod.remove_files([old], root=root)
                    self.assertEqual(fired, [True])
                    self.assertEqual(old.read_bytes(), b"replacement")
                    self.assertEqual(saved.read_bytes(), b"original")

    def test_regular_removal_census_covers_the_named_platform_paths(self):
        import ast
        tree = ast.parse(SCRIPT_PATH.read_text())
        for owner in ("remove_files", "render_bin_launchers"):
            fn = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == owner)
            calls = [node for node in ast.walk(fn) if isinstance(node, ast.Call)]
            self.assertFalse(any(isinstance(node.func, ast.Attribute) and node.func.attr == "unlink" for node in calls))
        fn = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "remove_files")
        self.assertIn("contained_files.unlink_contained", ast.unparse(fn))


class DeclaredLegacyHookTests(unittest.TestCase):
    def test_exact_event_command_preserves_mixed_foreign_metadata_and_rerender(self):
        import mcp_tool_extensions as ext
        import render_platform_surfaces as renderer
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / ".claude/settings.json"
            path.parent.mkdir()
            legacy = str(root.resolve()) + "/.claude/hooks/old-launcher"
            foreign = {"type": "command", "command": legacy + " --foreign", "timeout": 17}
            original = {"custom": True, "hooks": {"Stop": [{"matcher": "*", "custom": 7,
                "hooks": [{"type": "command", "command": legacy}, foreign]}],
                "OtherEvent": [{"hooks": [{"type": "command", "command": legacy}]}]}}
            path.write_text(json.dumps(original))
            declaration = ({"event": "Stop", "command": "{{repo_root}}/.claude/hooks/old-launcher"},)
            with patch.object(ext, "EXTENSION_LEGACY_CLAUDE_HOOK_COMMANDS", declaration):
                renderer.render_claude_settings(root)
                once = path.read_bytes()
                result = json.loads(once)
                self.assertEqual(result["hooks"]["Stop"][0], {"matcher": "*", "custom": 7, "hooks": [foreign]})
                self.assertEqual(result["hooks"]["OtherEvent"], original["hooks"]["OtherEvent"])
                self.assertTrue(result["custom"])
                renderer.render_claude_settings(root)
                self.assertEqual(path.read_bytes(), once)
            for bad in ([], ({"event": "Stop", "command": "{{other}}/old"},),
                        ({"event": "Stop", "command": "{{repo_root}}/{{repo_root}}"},)):
                with patch.object(ext, "EXTENSION_LEGACY_CLAUDE_HOOK_COMMANDS", bad):
                    with self.assertRaises(ext.ExtensionDeclarationError):
                        renderer.render_claude_settings(root)
                self.assertEqual(path.read_bytes(), once)


def _first_line_crlf(text: str) -> str:
    head, sep, rest = text.partition("\n")
    return head + ("\r\n" if sep else "") + rest


class LineEndingPreservationTests(unittest.TestCase):
    """Wave 244in (change 244fj): every in-place writer in this module keeps
    each existing line's ending, gives inserted lines the file's majority
    ending (ties to CRLF), writes a new file LF, writes only when the LF
    content changes, and never emits ``\\r\\r\\n``, natively and under the
    shared Windows-write simulation."""

    def setUp(self) -> None:
        from declaration_support import base_declaration
        from line_ending_support import mixed, windows_text_writes

        self.mod = _load_render_module()
        self.mixed = mixed
        self.windows_text_writes = windows_text_writes
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self._declaration = base_declaration()
        self._declaration.__enter__()

    def tearDown(self) -> None:
        self._declaration.__exit__(None, None, None)
        self._tmp.cleanup()

    @staticmethod
    def _expected(after_lf: str, input_text: str) -> str:
        """Independent oracle: an output line equal to an input line keeps that
        line's ending; any other line takes the input's majority ending (ties
        to CRLF; no terminated line gives LF). Fixtures use unique, non-blank
        input lines."""
        endings: dict[str, str] = {}
        crlf = lf = 0
        for line in input_text.splitlines(keepends=True):
            if line.endswith("\r\n"):
                endings[line[:-2]] = "\r\n"
                crlf += 1
            elif line.endswith("\n"):
                endings[line[:-1]] = "\n"
                lf += 1
        majority = "\r\n" if crlf and crlf >= lf else "\n"
        out = []
        for line in after_lf.splitlines(keepends=True):
            body = line[:-1] if line.endswith("\n") else line
            if not line.endswith("\n"):
                out.append(body)
            else:
                out.append(body + endings.get(body, majority))
        return "".join(out)

    def _matrix(self, path: Path, run_writer, before_lf: str, *, expect_in: str) -> str:
        def write_input(text: str) -> None:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(text.encode("utf-8"))

        def read_output() -> bytes:
            return path.read_bytes()

        def run() -> None:
            with contextlib.redirect_stderr(io.StringIO()):
                run_writer()

        write_input(before_lf)
        run()
        after = read_output()
        self.assertNotIn(b"\r", after, "an LF input stays LF")
        after_lf = after.decode("utf-8")
        self.assertNotEqual(after_lf, before_lf, "the writer must change the fixture")
        self.assertIn(expect_in, after_lf)
        shapes = (
            ("lf", before_lf),
            ("crlf", before_lf.replace("\n", "\r\n")),
            ("mixed", self.mixed(before_lf)),
            ("lf_majority_one_crlf", _first_line_crlf(before_lf)),
        )
        for shape, text in shapes:
            for simulated in (False, True):
                with self.subTest(shape=shape, windows_simulation=simulated):
                    write_input(text)
                    if simulated:
                        with self.windows_text_writes():
                            run()
                    else:
                        run()
                    data = read_output()
                    self.assertNotIn(b"\r\r\n", data)
                    self.assertEqual(data, self._expected(after_lf, text).encode("utf-8"))
        # A new file is LF, natively and under the simulation.
        for simulated in (False, True):
            with self.subTest(shape="new_file", windows_simulation=simulated):
                path.unlink()
                if simulated:
                    with self.windows_text_writes():
                        run()
                else:
                    run()
                if path.exists():
                    self.assertNotIn(b"\r", read_output())
        return after_lf

    def test_merge_mcp_server(self) -> None:
        path = self.root / ".mcp.json"
        before = '{\n  "mcpServers": {\n    "other": {\n      "command": "x"\n    }\n  }\n}\n'
        self._matrix(path, lambda: self.mod._merge_mcp_server(path, {"command": "python3"}, root=self.root),
                     before, expect_in='"wavefoundry"')

    def test_merge_mcp_server_skips_unchanged_mixed_file(self) -> None:
        """AC-5: unchanged LF content leaves a mixed file's bytes and mtime."""
        path = self.root / ".mcp.json"
        self.mod._merge_mcp_server(path, {"command": "python3"}, root=self.root)
        mixed = self.mixed(path.read_text(encoding="utf-8")).encode("utf-8")
        self.assertIn(b"\r\n", mixed)
        path.write_bytes(mixed)
        os.utime(path, ns=(1_000_000_000_000_000_000, 1_000_000_000_000_000_000))
        before_stat = path.stat()
        for simulated in (False, True):
            with self.subTest(windows_simulation=simulated):
                if simulated:
                    with self.windows_text_writes():
                        self.mod._merge_mcp_server(path, {"command": "python3"}, root=self.root)
                else:
                    self.mod._merge_mcp_server(path, {"command": "python3"}, root=self.root)
                self.assertEqual(path.read_bytes(), mixed)
                self.assertEqual(path.stat().st_mtime_ns, before_stat.st_mtime_ns)

    def test_render_claude_settings(self) -> None:
        path = self.root / ".claude" / "settings.json"
        before = '{\n  "custom": 1\n}\n'
        self._matrix(path, lambda: self.mod.render_claude_settings(self.root), before,
                     expect_in='"custom": 1')

    def test_render_claude_permissions(self) -> None:
        path = self.root / ".claude" / "settings.json"
        before = '{\n  "custom": 1\n}\n'
        self._matrix(path, lambda: self.mod.render_claude_permissions(self.root), before,
                     expect_in=self.mod.PERMISSIONS_PROVENANCE_KEY)

    def test_render_gitignore_block(self) -> None:
        path = self.root / ".gitignore"
        before = "node_modules/\n*.log\n/build/\n*.tmp\n"
        self._matrix(path, lambda: self.mod.render_gitignore_block(self.root), before,
                     expect_in=self.mod._GITIGNORE_BEGIN)

    def test_render_gitattributes_block(self) -> None:
        path = self.root / ".gitattributes"
        before = "*.png binary\n*.sh text eol=lf\n*.jpg binary\n*.ps1 text eol=crlf\n"
        after = self._matrix(path, lambda: self.mod.render_gitattributes_block(self.root), before,
                             expect_in=self.mod._GITATTRIBUTES_BEGIN)
        self.assertTrue(after.startswith(self.mod._DOC_GITATTRIBUTES_BEGIN))

    def test_render_aiignore(self) -> None:
        path = self.root / ".aiignore"
        before = "# Project ignores\nsecrets/\nbuild/\ncoverage/\n"
        self._matrix(path, lambda: self.mod.render_aiignore(self.root), before,
                     expect_in="secrets/")

    def test_render_codex_mcp_config(self) -> None:
        path = self.root / ".codex" / "config.toml"
        before = "# Operator config\nmodel = \"o4\"\napproval_policy = \"never\"\nsandbox = \"workspace-write\"\n"
        self._matrix(path, lambda: self.mod.render_codex_mcp_config(self.root), before,
                     expect_in="[mcp_servers.wavefoundry]")
