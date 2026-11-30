"""The verified archive's fresh installation decision and write boundary."""
import contextlib
from datetime import date
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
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
            import render_platform_surfaces as renderer
            renderer.render_codex_mcp_config(self.root)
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
        self.assertNotIn(b"\n", data.replace(b"\r\n", b""))


if __name__ == "__main__":
    unittest.main()
