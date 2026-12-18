"""The verified archive's fresh installation decision and write boundary."""
import contextlib
from datetime import date
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zipfile

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
import fresh_install as install


class FreshInstallTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.root = self.base / "portfolio project"
        self.root.mkdir()
        self.archive = self.base / "verified archive.zip"
        with zipfile.ZipFile(self.archive, "w") as bundle:
            bundle.writestr(install.BOOTSTRAP, "Install directions\n")
            bundle.writestr(install.SETUP, "# setup fixture")
            bundle.writestr(install.TEMPLATE, "Last verified: {{generated_at}}\r\n- [ ] 1.1 — setup\r\n- [ ] 1.2 — config\r\n- [ ] 1.3 — restart\r\n")
            bundle.writestr("upgrade/payload/feature.zip", b"withheld")
            bundle.writestr("__main__.py", "# withheld")
        self.options = ["--root", str(self.root), "--host", "claude"]

    def invoke(self, command, *extra):
        output = io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output), patch.object(
                sys, "argv", [str(self.archive)]):
            status = install.main([command, *self.options, *extra])
        return status, output.getvalue()

    def preview(self):
        status, output = self.invoke("install-preview", "--json")
        self.assertEqual(0, status, output)
        return json.loads(output)

    def _metadata(self, target, **fields):
        # Only override lstat at the inspected component. Keep real file I/O.
        lstat = Path.lstat

        def inspect(path):
            info = lstat(path)
            if path != target:
                return info
            return SimpleNamespace(**({"st_mode": info.st_mode} | fields))

        return patch.object(Path, "lstat", inspect)

    def _snapshot(self, *, outside_root=False):
        return {p.relative_to(self.base): p.read_bytes() if p.is_file() else None
                for p in self.base.rglob("*") if not outside_root or not p.is_relative_to(self.root)}

    def test_nonredirecting_reparse_install(self):
        for tag in (0x9000001A, 0x80000013):  # cloud, dedup
            for component in (".codex", ".codex/config.toml"):
                with self.subTest(tag=tag, component=component):
                    self.root = self.base / f"project-{tag}-{Path(component).name}"
                    self.root.mkdir()
                    self.options[1] = str(self.root)
                    config = self.root / ".codex/config.toml"
                    config.parent.mkdir()
                    config.write_text('title = "existing"\n')
                    before = self._snapshot()
                    outside = self._snapshot(outside_root=True)
                    plain = self.preview()
                    with self._metadata(self.root.resolve() / component,
                                        st_file_attributes=0x400, st_reparse_tag=tag):
                        self.assertEqual(self.preview()["fingerprint"], plain["fingerprint"])
                        self.assertEqual(self._snapshot(), before)
                        with patch.object(subprocess, "run", side_effect=self._setup_side_effect()):
                            rc, out = self.invoke("install-apply", "--fingerprint", plain["fingerprint"])
                    self.assertEqual(rc, 0, out)
                    self.assertIn("mcp_servers.wavefoundry", config.read_text())
                    self.assertTrue((self.root / install.LOG).is_file())
                    self.assertEqual(self._snapshot(outside_root=True), outside)

    def test_unsafe_reparse_install_stops_before_staging(self):
        config = self.root / ".codex/config.toml"
        config.parent.mkdir()
        config.touch()
        before = self._snapshot()
        approved = self.preview()["fingerprint"]
        cases = [
            {"st_mode": stat.S_IFLNK},
            {"st_mode": stat.S_IFIFO},
            {"st_file_attributes": 0x400},
            *({"st_file_attributes": 0x400, "st_reparse_tag": tag}
              for tag in (0xA0000003, 0xA000000C, 0xA0001234, 0, -1, 2**32, True, "invalid")),
        ]
        for component in (config.parent, config):
            for fields in cases:
                with self.subTest(component=component, fields=fields), \
                     self._metadata(component.resolve(), **fields), patch.object(install, "_stage") as stage:
                    for args in (("install-preview", "--json"), ("install-apply", "--fingerprint", approved)):
                        rc, out = self.invoke(*args)
                        self.assertEqual(rc, 1, out)
                        self.assertIn("unsafe install destination", out)
                    stage.assert_not_called()
                self.assertEqual(self._snapshot(), before)

    def test_index_mode_is_an_approved_input_before_staging(self):
        default = self.preview()
        rc, out = self.invoke("install-preview", "--foreground", "--json")
        self.assertEqual(rc, 0, out)
        foreground = json.loads(out)
        self.assertEqual(default["index_mode"], "background-code")
        self.assertEqual(foreground["index_mode"], "foreground")
        self.assertNotEqual(default["fingerprint"], foreground["fingerprint"])
        for flags, wording in (([], "background"), (["--foreground"], "in the foreground")):
            status, message = self.invoke("install-preview", *flags)
            self.assertEqual(status, 0, message)
            self.assertIn(wording, message.split("Fingerprint:")[0])
        for plan, flags in ((default, ["--foreground"]), (foreground, [])):
            with patch.object(install, "_stage") as stage:
                rc, out = self.invoke("install-apply", "--fingerprint", plan["fingerprint"], *flags)
            self.assertNotEqual(rc, 0)
            self.assertIn("fingerprint differs", out)
            stage.assert_not_called()
        self.assertEqual(list(self.root.iterdir()), [])

    def test_restart_instruction_precedes_checked_log_in_both_modes(self):
        write = install.contained_files.write_contained_bytes
        for mode in ("foreground", "background-code"):
            with self.subTest(mode=mode):
                self.root = self.base / mode
                self.root.mkdir()
                self.options = ["--root", str(self.root), "--host", "claude"]
                if mode == "foreground":
                    self.options.append("--foreground")
                approved = self.preview()["fingerprint"]
                output = io.StringIO()

                def interrupt(root, path, data, **kwargs):
                    if path == root / install.LOG and b"- [x] 1.3" in data:
                        self.assertIn("Restart the agent host", output.getvalue())
                        self.assertNotIn("Phase 1 complete", output.getvalue())
                        raise KeyboardInterrupt
                    return write(root, path, data, **kwargs)

                with patch.object(install.contained_files, "write_contained_bytes", side_effect=interrupt), \
                     patch.object(subprocess, "run", side_effect=self._setup_side_effect()), \
                     patch.object(sys, "argv", [str(self.archive)]), contextlib.redirect_stdout(output), \
                     self.assertRaises(KeyboardInterrupt):
                    install.main(["install-apply", *self.options, "--fingerprint", approved])
                self.assertNotIn("- [x]", (self.root / install.LOG).read_text())

    def test_foreground_apply_and_recovery_preserve_choice(self):
        self.options.append("--foreground")
        approved = self.preview()["fingerprint"]
        with patch.object(subprocess, "run", side_effect=self._setup_side_effect()) as command:
            status, out = self.invoke("install-apply", "--fingerprint", approved)
        self.assertEqual(status, 0, out)
        self.assertNotIn("--background-code", command.call_args.args[0])
        log = (self.root / install.LOG).read_text()
        self.assertIn("Index mode: foreground", log)
        self.assertNotIn("--background-code", log)
        self.assertNotIn("code indexing unverified", out)

    def test_pending_note_survives_interruption_at_launch(self):
        with zipfile.ZipFile(self.archive, "a") as bundle:
            bundle.writestr("upgrade/payload/models.json", "{}")
        approved = self.preview()["fingerprint"]
        with patch.object(subprocess, "run", side_effect=KeyboardInterrupt) as command:
            with self.assertRaises(KeyboardInterrupt):
                self.invoke("install-apply", "--fingerprint", approved)
        argv = command.call_args.args[0]
        self.assertIn("--background-code", argv)
        self.assertEqual(argv[-2:], ["--model-bundle", str(self.archive.resolve())])
        log = (self.root / install.LOG).read_text()
        self.assertIn("code indexing unverified", log)
        self.assertIn("active or unknown", log)
        self.assertIn("--background-code", log)
        self.assertIn("--model-bundle", log)
        self.assertNotIn("- [x]", log)

    def test_preview_is_read_only_and_local_and_honors_selected_host(self):
        config = self.root / ".mcp.json"
        original = b'{"mcpServers":{"portfolio":{"command":"keep"}}}'
        config.write_bytes(original)
        with patch.object(subprocess, "run", side_effect=AssertionError("preview launched process")):
            report = self.preview()
        self.assertEqual([config], list(self.root.iterdir()))
        self.assertEqual(config.read_bytes(), original)
        self.assertIn("Phase 1 runs a local full secrets scan", report["scan"])
        self.assertIn("docs/scan-findings.json", report["scan"])
        self.assertIn("Phase 2 separately", report["scan"])
        actions = {a["path"]: a["action"] for a in report["actions"]}
        self.assertEqual(actions[".mcp.json"], "merge")
        self.assertIn(".codex/config.toml", actions)
        self.assertIn(".claude/hooks", actions)
        self.assertNotIn(".windsurf/hooks", actions)
        self.assertEqual(report["archive_sha256"], hashlib.sha256(self.archive.read_bytes()).hexdigest())

    def test_preview_uses_packaged_plans_layout(self):
        with patch.object(install.record_paths, "PLANS_ROOT", "design/proposals"):
            actions = {row["path"] for row in self.preview()["actions"]}
        self.assertIn("design/proposals/plan-template.md", actions)
        self.assertNotIn("docs/plans/plan-template.md", actions)

    def test_absent_uv_override_and_claude_grant_scope_are_visible(self):
        with patch.dict(os.environ):
            os.environ.pop("UV_CACHE_DIR", None)
            os.environ.pop("XDG_CACHE_HOME", None)
            preview = self.preview()
        expected = (Path(os.getenv("LOCALAPPDATA") or Path.home() / "AppData/Local") / "uv/cache"
                    if os.name == "nt" else Path.home() / ".cache/uv")
        self.assertEqual(preview["shared_paths"]["uv_cache"], str(expected.resolve()))
        self.assertIn("read tool tier", preview["permissions"])
        self.assertIn("explicit project opt-ins", preview["permissions"])
        settings = self.root / ".claude/settings.json"
        settings.parent.mkdir()
        settings.write_text('{"wavefoundryAllowLowRiskWriteTools": true}')
        self.assertIn("Active opt-ins: low-risk write", self.preview()["permissions"])

    def test_stale_decisions_stop_before_writes(self):
        fp = self.preview()["fingerprint"]
        (self.root / ".mcp.json").write_text('{"extra":true}')
        with patch.object(install, "_stage", side_effect=AssertionError("wrote after drift")):
            status, msg = self.invoke("install-apply", "--fingerprint", fp)
        self.assertNotEqual(status, 0)
        self.assertIn("fingerprint differs", msg)
        fp = self.preview()["fingerprint"]
        with zipfile.ZipFile(self.archive, "a") as bundle:
            bundle.writestr("upgrade/another.py", "new archive")
        self.assertNotEqual(self.invoke("install-apply", "--fingerprint", fp)[0], 0)
        self.assertFalse((self.root / ".wavefoundry").exists())

    def test_unrelated_host_content_does_not_invalidate_decision(self):
        private = self.root / ".claude" / "private" / "session.log"
        private.parent.mkdir(parents=True)
        private.write_text("before")
        before = self.preview()["fingerprint"]
        private.write_text("after")
        self.assertEqual(before, self.preview()["fingerprint"])

    def test_unparseable_project_settings_are_never_clobbered(self):
        (self.root / ".mcp.json").write_text("{bad")
        rc, result = self.invoke("install-preview", "--json")
        self.assertEqual(1, rc)
        self.assertIn("cannot merge", json.loads(result)["conflicts"][0])
        self.assertFalse((self.root / ".wavefoundry").exists())

    def test_unsafe_destination_is_refused(self):
        outside = self.base / "other project"
        outside.mkdir()
        try:
            (self.root / ".claude").symlink_to(outside, target_is_directory=True)
        except OSError as exc:
            self.skipTest(str(exc))
        rc, message = self.invoke("install-preview")
        self.assertNotEqual(rc, 0)
        self.assertIn("unsafe install destination", message)
        self.assertEqual([], list(outside.iterdir()))

    def test_apply_stages_only_feature_members_and_resumes_at_setup_failure(self):
        (self.root / ".mcp.json").write_text('{"mcpServers":{"portfolio":{}}}')
        approved = self.preview()["fingerprint"]
        with patch.object(subprocess, "run", return_value=subprocess.CompletedProcess([], 7)) as command:
            status, message = self.invoke("install-apply", "--fingerprint", approved)
        self.assertEqual(status, 7, message)
        self.assertIn("rerun this setup argv", message)
        self.assertIn("--background-code", message)
        self.assertNotIn("- [x]", (self.root / install.LOG).read_text())
        argv = command.call_args.args[0]
        self.assertEqual(argv[-2:], ["--install-host", "claude"])
        self.assertFalse((self.root / "__main__.py").exists())
        self.assertFalse((self.root / "upgrade").exists())
        log = (self.root / install.LOG).read_bytes()
        self.assertTrue(log.startswith((self.root / install.TEMPLATE).read_bytes().replace(
            b"{{generated_at}}", date.today().isoformat().encode())))
        self.assertIn(b"resume interrupted Phase 1", log)
        self.assertIn(b"--install-host claude", log)
        self.assertIn('"portfolio"', (self.root / ".mcp.json").read_text())
        second, msg = self.invoke("install-apply", "--fingerprint", approved)
        self.assertNotEqual(0, second)
        self.assertIn("resume", msg)

    def test_inline_codex_table_conflict_stops_before_extraction(self):
        import render_platform_surfaces as renderer
        path = self.root / ".codex/config.toml"
        path.parent.mkdir()
        original = 'mcp_servers={portfolio={command="node"}}'
        path.write_text(original)
        with contextlib.redirect_stderr(io.StringIO()) as warnings:
            renderer.render_codex_mcp_config(self.root)
        self.assertIn("fail-safe", warnings.getvalue())
        self.assertEqual(path.read_text(), original)
        rc, text = self.invoke("install-preview", "--json")
        self.assertEqual(rc, 1)
        self.assertIn("cannot merge existing TOML", json.loads(text)["conflicts"][0])
        self.assertFalse((self.root / ".wavefoundry").exists())

    def test_missing_host_registration_cannot_mark_setup_complete(self):
        fp = self.preview()["fingerprint"]
        def stopped_short(argv, **kwargs):
            codex = self.root / ".codex/config.toml"
            codex.parent.mkdir()
            codex.write_text('mcp_servers={portfolio={command="node"}}')
            return subprocess.CompletedProcess(argv, 0)
        with patch.object(subprocess, "run", side_effect=stopped_short):
            status, out = self.invoke("install-apply", "--fingerprint", fp)
        self.assertEqual(status, 1, out)
        self.assertNotIn(b"- [x]", (self.root / install.LOG).read_bytes())

    def test_successful_setup_verifies_config_before_marking_phase_one(self):
        approved = self.preview()["fingerprint"]
        def setup(argv, **kwargs):
            self.assertIn("--background-code", argv)
            import render_platform_surfaces as renderer
            renderer.render_codex_mcp_config(self.root)
            renderer.render_codex_hooks(self.root)
            renderer.render_platform_entrypoints(self.root, "claude")
            config = self.root / "docs/workflow-config.json"
            config.parent.mkdir()
            defaults = dict.fromkeys(("wave_implement", "wave_review", "agent_memory", "project_persona_generation",
                                      "prompt_generation", "factor_review_policy", "persona_review_policy"), {})
            defaults["lifecycle_id_policy"] = {"scheme_version": "v2"}
            config.write_text(json.dumps(defaults))
            return subprocess.CompletedProcess(argv, 0)
        with patch.object(subprocess, "run", side_effect=setup):
            status, out = self.invoke("install-apply", "--fingerprint", approved)
        self.assertEqual(0, status, out)
        data = (self.root / install.LOG).read_bytes()
        self.assertEqual(3, data.count(b"- [x]"))
        self.assertIn("code indexing unverified", out)
        self.assertIn(b"code indexing unverified", data)
        self.assertNotIn(b"\n", data.replace(b"\r\n", b""))

    def _setup_side_effect(self):
        def setup(argv, **kwargs):
            import render_platform_surfaces as renderer
            renderer.render_codex_mcp_config(self.root)
            renderer.render_codex_hooks(self.root)
            renderer.render_platform_entrypoints(self.root, "claude")
            config = self.root / "docs/workflow-config.json"
            config.parent.mkdir()
            defaults = dict.fromkeys(("wave_implement", "wave_review", "agent_memory", "project_persona_generation",
                                      "prompt_generation", "factor_review_policy", "persona_review_policy"), {})
            defaults["lifecycle_id_policy"] = {"scheme_version": "v2"}
            config.write_text(json.dumps(defaults))
            return subprocess.CompletedProcess(argv, 0)
        return setup

    def test_existing_codex_hooks_are_merged_and_verified_by_the_owned_entry(self):
        # Spec 259kb AC-6: .codex/hooks.json is an entry-owned merge target, not a
        # whole-file conflict; verification checks the owned Stop entry, not mcpServers.
        hooks = self.root / install.CODEX_HOOKS
        hooks.parent.mkdir()
        foreign = {"hooks": {"Stop": [{"hooks": [{"type": "command", "command": "python3 mine.py"}]}]},
                   "note": "operator"}
        hooks.write_text(json.dumps(foreign))
        report = self.preview()
        self.assertEqual(report["conflicts"], [])
        self.assertEqual({a["path"]: a["action"] for a in report["actions"]}[install.CODEX_HOOKS], "merge")
        with patch.object(subprocess, "run", side_effect=self._setup_side_effect()):
            status, out = self.invoke("install-apply", "--fingerprint", report["fingerprint"])
        self.assertEqual(0, status, out)
        merged = json.loads(hooks.read_text())
        self.assertEqual(merged["note"], "operator")
        self.assertEqual(merged["hooks"]["Stop"][0], foreign["hooks"]["Stop"][0])
        self.assertTrue(install._codex_stop_registered(merged))
        self.assertNotIn("SessionStart", merged["hooks"])

    def test_codex_stop_registration_requires_only_the_owned_stop_entry(self):
        import render_platform_surfaces as renderer
        command = renderer.codex_stop_command("stop")
        owned = {"hooks": [{"type": "command", "command": command, "commandWindows": command}]}
        incomplete = {"hooks": [{"type": "command", "command": command}]}
        self.assertFalse(install._codex_stop_registered({"hooks": {"Stop": [incomplete]}}))
        foreign = {"hooks": [{"type": "command", "command": "echo stop_coordinator.py"}]}
        self.assertTrue(install._codex_stop_registered({"hooks": {"Stop": [foreign, owned]}}))
        for settings in ({"hooks": {"Stop": [owned, owned]}}, {"hooks": {"Stop": [foreign]}}, {"hooks": {"SessionStart": [owned]}},
                         {"hooks": {"Stop": []}}, {"hooks": {}}, {}, []):
            with self.subTest(settings=settings):
                self.assertFalse(install._codex_stop_registered(settings))

    def test_codex_hooks_without_the_owned_entry_fail_verification(self):
        hooks = self.root / install.CODEX_HOOKS
        hooks.parent.mkdir()
        hooks.write_text('{"hooks": {}}')
        import render_platform_surfaces as renderer
        renderer.render_codex_mcp_config(self.root)
        with self.assertRaisesRegex(ValueError, "Stop hook entry"):
            install._verify_host_outputs(self.root, ["codex"])
        self.assertNotIn(install.CODEX_HOOKS, install.FULL_FILE_CONFIGS)

    def test_mixed_platform_override_conflicts_even_beside_valid_stop(self):
        import render_platform_surfaces as renderer
        path = self.root / install.CODEX_HOOKS
        path.parent.mkdir()
        renderer.render_codex_mcp_config(self.root)
        for key in ("command", "commandWindows"):
            settings = renderer.merge_codex_hooks({})
            commands = settings["hooks"]["Stop"][0]["hooks"]
            commands.append({**commands[0], key: "echo custom"})
            path.write_text(json.dumps(settings))
            rc, result = self.invoke("install-preview", "--json")
            self.assertEqual(rc, 1)
            self.assertIn("Mixed Wavefoundry", str(json.loads(result)["conflicts"]))
            self.assertFalse(install._codex_stop_registered(settings))
            with self.assertRaisesRegex(ValueError, "Stop"):
                install._verify_host_outputs(self.root, ["codex"])
            self.assertEqual(json.loads(path.read_text()), settings)

    def test_unparseable_codex_hooks_are_a_preview_conflict(self):
        hooks = self.root / install.CODEX_HOOKS
        hooks.parent.mkdir()
        hooks.write_text("{bad")
        rc, result = self.invoke("install-preview", "--json")
        self.assertEqual(1, rc)
        self.assertIn(".codex/hooks.json: cannot merge", json.loads(result)["conflicts"][0])

    def test_echo_wrappers_are_neither_required_nor_counted_as_launchers(self):
        import render_platform_surfaces as renderer
        for host in ("codex", "claude"):
            renderer.render_platform_entrypoints(self.root, host)
        for rel in (".codex/hooks.json", ".claude/settings.json"):
            path = self.root / rel
            original = path.read_text()
            config = json.loads(original)
            commands = config["hooks"]["Stop"][0]["hooks"]
            echo = {**commands[0]}
            for key in ("command", "commandWindows"):
                if key in echo:
                    echo[key] = "echo " + echo[key]
            commands.append(echo)
            path.write_text(json.dumps(config))
            install._verify_host_outputs(self.root, ["claude"])
            commands.pop(0)
            path.write_text(json.dumps(config))
            with self.assertRaisesRegex(ValueError, "Stop"):
                install._verify_host_outputs(self.root, ["claude"])
            path.write_text(original)

    def test_claude_stop_verification_requires_one_coordinator(self):
        import render_platform_surfaces as renderer
        renderer.render_codex_mcp_config(self.root)
        renderer.render_codex_hooks(self.root)
        renderer.render_platform_entrypoints(self.root, "claude")
        settings = self.root / ".claude/settings.json"
        config = json.loads(settings.read_text())
        stop = config["hooks"]["Stop"]
        for entries in ([], stop * 2, [{"hooks": [{"type": "command", "command": "echo 'wf-stop.py'"}]}]):
            config["hooks"]["Stop"] = entries
            settings.write_text(json.dumps(config))
            with self.assertRaisesRegex(ValueError, "one Wavefoundry Stop"):
                install._verify_host_outputs(self.root, ["claude"])

    def test_stop_coordinator_name_is_framework_owned(self):
        existing = self.root / ".claude/hooks/wf-stop.py"
        existing.parent.mkdir(parents=True)
        existing.write_text("print('mine')\n")
        rc, result = self.invoke("install-preview", "--json")
        self.assertEqual(1, rc)
        self.assertTrue(any("wf-stop.py: existing hook uses a framework-owned name" in c
                            for c in json.loads(result)["conflicts"]), result)


if __name__ == "__main__":
    unittest.main()
