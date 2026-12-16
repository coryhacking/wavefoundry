"""Public rendering and install-audit regression tests for partial prompt setup."""
from __future__ import annotations

import asyncio
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


SCRIPTS = Path(__file__).resolve().parents[1]
FRAMEWORK = SCRIPTS.parent
sys.path.insert(0, str(SCRIPTS))

import wf_server.docs_handlers as docs_handlers  # noqa: E402
import review_policy  # noqa: E402
import server_impl  # noqa: E402
from record_layout_support import localized_docs_lint_fixture  # noqa: E402


# Exercise the production worker and lock, replacing only the lint subprocess.
_LINT_WORKER = """
import sys, time
from pathlib import Path
from wf_server import server_impl
from install_audit import worker

def validate(root, *args, **kwargs):
    root = Path(root)
    if (root / "hold").exists():
        (root / "entered").touch(exist_ok=False)
        deadline = time.monotonic() + 30
        while not (root / "release").exists():
            if time.monotonic() >= deadline:
                raise TimeoutError("test never released lint")
            time.sleep(0.02)
    return {"passed": True, "errors": [], "warnings": [], "output": "ok"}

server_impl.run_validate = validate
worker()
"""


def _worker_command(root, phase):
    return [sys.executable, "-B", "-c", _LINT_WORKER, str(root), str(phase)]


async def _phase_one(server):
    _, result = await server.call_tool("wf_audit_install", {"phase": 1})
    return result["data"]


async def _other_server(root):
    import server
    import install_audit

    with patch.object(install_audit, "_worker_command", _worker_command):
        print(json.dumps(await _phase_one(server.build_server(root))))


class RegisteredInstallAuditTests(unittest.TestCase):
    async def _compete(self, root):
        process = await asyncio.create_subprocess_exec(
            sys.executable, "-B", "-c",
            "import asyncio, sys; from pathlib import Path; "
            "sys.path.insert(0, 'tests'); "
            "from test_install_resume_integration import _other_server; "
            "asyncio.run(_other_server(Path(sys.argv[1])))",
            str(root), cwd=SCRIPTS, stdout=asyncio.subprocess.PIPE,
        )
        try:
            stdout, _ = await asyncio.wait_for(process.communicate(), timeout=10)
        finally:
            if process.returncode is None:
                process.kill()
                await process.wait()
        self.assertEqual(process.returncode, 0, stdout)
        return json.loads(stdout)

    def test_first_audit_contention_stale_log_and_retry(self):
        asyncio.run(self._exercise_overlap())

    async def _exercise_overlap(self):
        import server
        import install_audit

        temp = self.enterContext(tempfile.TemporaryDirectory())
        root, control = Path(temp) / "repo", Path(temp) / "control"
        initial = (
            "## Phase 1\n- [ ] 1.2 — Setup (instruction)\n"
            "- [ ] 1.3 — Restart private-fixture-value (instruction)\n"
        )
        revised = initial.replace("[ ] 1.2", "[x] 1.2")
        for target, contents in ((root, initial), (control, revised)):
            (target / ".wavefoundry").mkdir(parents=True)
            (target / ".wavefoundry/install-log.md").write_text(contents, encoding="utf-8")
        log = root / ".wavefoundry/install-log.md"
        (root / "hold").touch()
        self.enterContext(patch.object(install_audit, "_worker_command", _worker_command))
        first = server.build_server(root)
        audit = asyncio.create_task(_phase_one(first))
        try:
            async with asyncio.timeout(10):
                while not (root / "entered").exists():
                    if audit.done():
                        self.fail(f"Audit exited before lint: {audit.result()}")
                    await asyncio.sleep(0.02)
            _, ping = await asyncio.wait_for(first.call_tool("wf_gate_status", {}), 3)
            self.assertEqual(ping["status"], "ok", ping)
            busy = await self._compete(root)
            self.assertEqual(busy["status"], "audit_busy", busy)
            clean = await self._compete(control)
            self.assertEqual(clean["status"], "next_step", clean)
            self.assertEqual(clean["row"]["number"], "1.3")
            self.assertFalse(audit.done())
            self.assertEqual(log.read_text(encoding="utf-8"), initial)
            # An installer advances a row while the first worker still holds its snapshot.
            log.write_text(revised, encoding="utf-8")
        finally:
            (root / "release").touch()
            stale = await asyncio.wait_for(audit, 5)
        self.assertEqual(stale["status"], "audit_changed", stale)
        (root / "hold").unlink()
        retry = await asyncio.wait_for(_phase_one(first), 5)
        for key in ("status", "row", "pending_lint"):
            self.assertEqual(retry[key], clean[key])
        self.assertEqual(log.read_text(encoding="utf-8"), revised)
        for target in (root, control):
            traces = list((target / ".wavefoundry/cache/install-audit").glob("*.json"))
            self.assertTrue(traces)
            for trace in traces:
                record = trace.read_text(encoding="utf-8")
                self.assertNotIn("private-fixture-value", record)
                self.assertNotIn(target.parent.name, record)


class PartialPromptInstallIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "repo"
        # The docs-lint fixture in the loaded profile's layout and vocabulary.
        localized_docs_lint_fixture(self.root)
        target = self.root / ".wavefoundry/framework"
        shutil.copytree(
            SCRIPTS, target / "scripts",
            ignore=shutil.ignore_patterns("tests", "__pycache__"),
        )
        shutil.copytree(FRAMEWORK / "install", target / "install")
        shutil.copytree(FRAMEWORK / "seeds", target / "seeds")
        shutil.copy2(FRAMEWORK / "VERSION", target / "VERSION")
        # Handlers resolve retained scripts through server_impl.SCRIPTS_DIR (wave 1yzd0).
        self.scripts_dir = target / "scripts"
        # The retained-script loader imports dependencies from this disposable
        # install. Release those imports before the copied framework disappears.
        self.enterContext(patch.object(sys, "path", sys.path.copy()))
        self.enterContext(patch.dict(sys.modules))

    def _sync(self):
        with patch.object(server_impl, "SCRIPTS_DIR", self.scripts_dir):
            return docs_handlers.wf_sync_surfaces_response(self.root, mode="run")

    def _audit(self):
        with patch.object(server_impl, "SCRIPTS_DIR", self.scripts_dir):
            return server_impl.wf_audit_install_response(self.root)

    def test_public_sync_repairs_empty_policy_region_without_permissions(self):
        path = self.root / "docs/prompts/upgrade-wavefoundry.prompt.md"
        original = path.read_text(encoding="utf-8")
        begin = review_policy.UPGRADE_POLICY_MARKER_BEGIN
        end = review_policy.UPGRADE_POLICY_MARKER_END
        left = original.index(begin)
        right = original.index(end) + len(end)
        prefix, suffix = original[:left], original[right:]
        path.write_text(prefix + begin + "\n\n" + end + suffix, encoding="utf-8")

        settings = self.root / ".claude/settings.json"
        settings.parent.mkdir(parents=True)
        permission_bytes = b'{"permissions":{"allow":["Bash(project:*)"]}}\n'
        settings.write_bytes(permission_bytes)
        original_permissions = json.loads(permission_bytes)["permissions"]

        first = self._sync()
        self.assertEqual(first["status"], "ok", first)
        self.assertIn("docs/prompts/upgrade-wavefoundry.prompt.md", first["data"]["written"])
        rendered = path.read_text(encoding="utf-8")
        self.assertTrue(rendered.startswith(prefix))
        self.assertTrue(rendered.endswith(suffix))
        self.assertIn(review_policy.UPGRADE_POLICY_BLOCK, rendered)
        self.assertEqual(rendered.count(begin), 1)
        self.assertEqual(rendered.count(end), 1)
        self.assertEqual(json.loads(settings.read_text())["permissions"], original_permissions)
        self.assertNotIn("wavefoundryAllowWriteTools", settings.read_text())
        self.assertNotIn("wavefoundryAllowLowRiskWriteTools", settings.read_text())

        snapshot = path.read_bytes()
        second = self._sync()
        self.assertEqual(second["status"], "ok", second)
        self.assertEqual(second["data"]["written"], [])
        self.assertEqual(path.read_bytes(), snapshot)
        self.assertEqual(json.loads(settings.read_text())["permissions"], original_permissions)

    def test_partial_seed_100_stays_pending_until_prompt_and_manifest_repair(self):
        self.assertEqual(self._sync()["status"], "ok")
        log = self.root / ".wavefoundry/install-log.md"
        pending_row = (
            "- [ ] 2.9 — Generate repo-local prompt surface (seed-100) "
            "— artifact: `docs/prompts/prompt-surface-manifest.json`"
        )
        log.write_text("# Install\n\n## Phase 2\n\n" + pending_row + "\n", encoding="utf-8")

        manifest = self.root / "docs/prompts/prompt-surface-manifest.json"
        manifest_bytes = manifest.read_bytes()
        data = json.loads(manifest_bytes)
        import vocabulary_profile

        # The fixture registers the shipped plan. An explicit slug override
        # moves it; changing just the vocabulary preserves that registration.
        shipped = vocabulary_profile.DEFAULT_PROMPT_NAMES["plan-change"]["slug"]
        override = vocabulary_profile.PROMPT_NAME_OVERRIDES.get("plan-change", {})
        prompt_rel = f"docs/prompts/{override.get('slug', shipped)}.prompt.md"
        self.assertIn(prompt_rel, {entry["doc"] for entry in data["public_prompt_surface"]})
        # This is a mandatory seed-100 catalog member, not an arbitrary fixture file.
        seed = (FRAMEWORK / "seeds/100-project-prompt-surface-bootstrap.prompt.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("- `docs/prompts/plan-spec.prompt.md`", seed)
        prompt = self.root / prompt_rel
        authored_bytes = prompt.read_bytes()
        prompt.unlink()
        data.pop("schema_version")
        manifest.write_text(json.dumps(data), encoding="utf-8")

        blocked = self._audit()
        self.assertEqual(blocked["data"]["status"], "lint_errors", blocked)
        errors = "\n".join(blocked["data"]["errors"])
        self.assertIn("missing `schema_version`", errors)
        self.assertIn(f"registered prompt doc `{prompt_rel}` does not exist", errors)
        self.assertIn(pending_row, log.read_text(encoding="utf-8"))

        prompt.write_bytes(authored_bytes)
        manifest.write_bytes(manifest_bytes)
        ready = self._audit()
        self.assertEqual(ready["data"]["status"], "next_step", ready)
        self.assertEqual(ready["data"]["row"]["number"], "2.9")
        self.assertEqual(prompt.read_bytes(), authored_bytes)

        log.write_text(log.read_text(encoding="utf-8").replace("- [ ] 2.9", "- [x] 2.9"), encoding="utf-8")
        complete = self._audit()
        self.assertEqual(complete["data"]["status"], "complete", complete)
