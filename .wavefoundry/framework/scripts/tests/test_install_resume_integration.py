"""Public rendering and install-audit regression tests for partial prompt setup."""
from __future__ import annotations

import asyncio
import contextlib
import io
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
from record_layout_support import localized_docs_lint_fixture, shipped_default_profile  # noqa: E402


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
        # The rename test starts before the first migration and supplies its
        # own target vocabulary. A previous rename needs its original manifest.
        localized_docs_lint_fixture(
            self.root, migrate_prompts=self._testMethodName != "test_feature_layout_and_renamed_commands"
        )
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

    def _pending_prompts(self):
        import install_log_lib

        self.prompts = self.root / "docs/prompts"
        self.manifest = self.prompts / "prompt-surface-manifest.json"
        self.log = self.root / install_log_lib.INSTALL_LOG_REL_PATH
        template = (FRAMEWORK / "install/install-log.template.md").read_text(encoding="utf-8")
        before, marker, after = template.partition("- [ ] 2.9 ")
        self.assertTrue(marker)
        checked = before.replace("- [ ] 2.2 ", "- [~] 2.2 ").replace("- [ ]", "- [x]")
        self.pending = (checked + marker + after + "\nInstall baseline: full complete; "
                        "scanned_at=2026-12-01T00:00:00+00:00; requested_files=5; "
                        "scanner_version=1; rules_current=true\n")
        self.log.write_text(self.pending, encoding="utf-8")
        self.body = "# Project instructions\n\nOwner: Engineering\nStatus: active\nLast verified: 2026-12-01\n\nKeep this advice.\n"
        for row in install_log_lib.parse_log(checked):
            if row.is_done and row.artifact_path:
                path = self.root / row.artifact_path
                path.parent.mkdir(parents=True, exist_ok=True)
                if not path.exists():
                    path.write_text("{}" if path.suffix == ".json" else self.body, encoding="utf-8")
        (self.root / "docs/agents/specialists/council-chair.md").write_text(
            self.body.replace("Owner:", "Role: council-chair\nCategory: specialist\nOwner:"), encoding="utf-8")
        (self.root / "docs/scan-rules.toml").write_text(
            "[policy]\nfalse_positive_confirmations_required=2\nconfirmation_valid_days=30\n",
            encoding="utf-8")
        import render_agent_surfaces
        (self.root / "docs/agents/investigator.md").write_text(
            render_agent_surfaces._investigator_baseline(self.root), encoding="utf-8")
        self.index = self.prompts / "index.md"
        with self.index.open("a", encoding="utf-8") as stream:
            stream.write("\n\n| Shortcut | Purpose | Doc |\n| --- | --- | --- |\n"
                         "| **Investigate** | Project questions | `docs/agents/investigator.md` · `/wf-investigate` |\n")
        for slug in ("start-dashboard", "stop-dashboard", "restart-dashboard", "evaluate-decision",
                     "envision-project", "refresh-techdocs", "council-review", "plan-arc", "pause-wave"):
            (self.prompts / f"{slug}.prompt.md").write_text(self.body, encoding="utf-8")

    def test_fresh_manifest_and_retry(self):
        import docs_gardener
        import render_agent_surfaces
        import vocabulary_profile

        self._pending_prompts()
        self.manifest.unlink()
        index = self.index.read_bytes()
        baselines = dict(render_agent_surfaces._lifecycle_prompt_baselines())
        for rel in baselines:
            (self.root / rel).unlink(missing_ok=True)
        dry = docs_handlers.wf_sync_surfaces_response(self.root, mode="dry_run")
        self.assertTrue(dry["data"]["skipped"])
        self.assertFalse(self.manifest.exists())
        result = self._sync()
        self.assertEqual(result["status"], "ok", result)
        written = result["data"]["written"]
        self.assertIn("docs/prompts/prompt-surface-manifest.json", written)
        self.assertTrue(set(baselines).issubset(written), written)
        data = json.loads(self.manifest.read_bytes())
        self.assertEqual(data["generated_artifacts"], docs_gardener.default_manifest_payload(self.root)["generated_artifacts"])
        self.assertEqual(data["framework_revision"], (FRAMEWORK / "VERSION").read_text().strip())
        self.assertEqual(data["schema_version"], 1)
        self.assertEqual(data["seed_framework_source"], ".wavefoundry/framework")
        expected = {vocabulary_profile.prompt_doc(key): vocabulary_profile.shortcut(key)
                    for key in vocabulary_profile.DEFAULT_PROMPT_NAMES}
        expected.update({f"docs/prompts/{slug}.prompt.md": shortcut for slug, shortcut in (
            ("install-wavefoundry", "Init Wavefoundry"), ("upgrade-wavefoundry", "Upgrade Wavefoundry"),
            ("start-dashboard", "Start dashboard"), ("stop-dashboard", "Stop dashboard"),
            ("restart-dashboard", "Restart dashboard"), ("memory-review", "Review memories"),
            ("review-plan", "Review plan"), ("evaluate-decision", "Evaluate decision"),
            ("refresh-techdocs", "Refresh TechDocs"), ("envision-project", "Envision project"),
            ("explain", "Explain"), ("author-behavior-contract", "Author behavior contract"),
            ("council-review", "Council review"))})
        self.assertCountEqual([(r["doc"], r["shortcut"]) for r in data["public_prompt_surface"]],
                              expected.items())
        for doc in expected:
            self.assertTrue((self.root / doc).read_bytes().strip(), doc)
        self.assertEqual(self.index.read_bytes(), index)
        self.assertEqual(self.log.read_text(encoding="utf-8"), self.pending)
        self.assertEqual(self._sync()["data"]["written"], [])

    def test_manifest_changed_at_publication_survives_sync_and_retry(self):
        import contained_files
        import render_platform_surfaces

        self._pending_prompts()
        project = {"doc": "docs/prompts/project.prompt.md", "shortcut": "Project check"}
        (self.root / project["doc"]).write_text(self.body, encoding="utf-8")
        data = json.loads(self.manifest.read_bytes())
        data.setdefault("public_prompt_surface", []).append(project)
        data["local"] = {"retain": True}
        edited = json.dumps(data).encode()

        # Inject the competing writer after staging, immediately before publication.
        def compete(stage):
            nonlocal injected
            if stage == "publish" and not injected:
                self.manifest.write_bytes(edited)
                injected = True

        for initial in ("partial", "absent"):
            with self.subTest(initial=initial):
                injected = False
                if initial == "absent":
                    self.manifest.unlink()
                errors = io.StringIO()
                with patch.object(contained_files, "_checkpoint", compete), contextlib.redirect_stderr(errors):
                    status = render_platform_surfaces.main(["--repo-root", str(self.root)])
                self.assertTrue(injected, errors.getvalue())
                self.assertEqual(status, 1, errors.getvalue())
                self.assertIn(self.manifest.name, errors.getvalue())
                self.assertEqual(self.manifest.read_bytes(), edited)
                self.assertFalse((self.root / ".codex/config.toml").exists())

        result = self._sync()
        self.assertEqual(result["status"], "ok", result)
        self.assertIn("docs/prompts/prompt-surface-manifest.json", result["data"]["written"])
        repaired = json.loads(self.manifest.read_bytes())
        self.assertEqual(repaired["local"], data["local"])
        self.assertIn(project, repaired["public_prompt_surface"])
        self.assertEqual(self._sync()["data"]["written"], [])

    def test_edited_legacy_wrapper_blocks_sync_before_manifest_and_platform_writes(self):
        self._pending_prompts()
        before = self.manifest.read_bytes()
        role = self.root / "docs/agents/investigator.md"
        role.unlink()
        rel = ".claude/agents/guru.md"
        wrapper = self.root / rel
        wrapper.parent.mkdir(parents=True, exist_ok=True)
        fixture = SCRIPTS / "tests/fixtures/guru-5852e869.fixture"
        parts = json.loads(fixture.read_bytes())[rel]
        stock = "".join([*parts["before"], parts["shortcut_line"]["stock"], *parts["after"]]).encode()
        edited = stock.replace(b"tools: Read,", b"tools: Read, Edit,", 1)
        self.assertNotEqual(edited, stock)
        wrapper.write_bytes(edited)

        result = self._sync()
        self.assertEqual(result["status"], "error", result)
        self.assertIn(rel, result["data"]["output"])
        self.assertEqual(wrapper.read_bytes(), edited)
        self.assertEqual(self.manifest.read_bytes(), before)
        self.assertFalse((self.root / ".codex/config.toml").exists())
        self.assertFalse(role.exists())

        wrapper.write_bytes(stock)
        result = self._sync()
        self.assertEqual(result["status"], "ok", result)
        self.assertFalse(wrapper.exists())
        self.assertTrue(role.is_file())
        self.assertTrue((self.root / ".claude/agents/investigator.md").is_file())
        self.assertIn("docs/prompts/prompt-surface-manifest.json", result["data"]["written"])

    def test_feature_layout_and_renamed_commands(self):
        from record_layout_support import apply_profile, load_profile

        self._pending_prompts()
        profile = load_profile("prompt-names")
        profile["modules"]["record_paths"] = {"WAVES_ROOT": "docs/features"}
        apply_profile(self.scripts_dir, profile)
        self.manifest.unlink()
        result = self._sync()
        self.assertEqual(result["status"], "ok", result)
        data = json.loads(self.manifest.read_bytes())
        self.assertIn("docs/features/", data["generated_artifacts"])
        self.assertIn("docs/features/README.md", data["generated_artifacts"])
        default_root = shipped_default_profile()["modules"]["record_paths"]["WAVES_ROOT"]
        self.assertNotIn(default_root + "/", data["generated_artifacts"])
        self.assertNotIn(default_root + "/README.md", data["generated_artifacts"])
        entries = data["public_prompt_surface"]
        for key, name in profile["modules"]["vocabulary_profile"]["PROMPT_NAME_OVERRIDES"].items():
            doc = f"docs/prompts/{name['slug']}.prompt.md"
            self.assertEqual([row["shortcut"] for row in entries if row["doc"] == doc], [name["shortcut"]])
            self.assertTrue((self.root / doc).is_file(), doc)
            self.assertEqual(data["prompt_names"][key], name["slug"])
        self.assertFalse((self.prompts / "create-wave.prompt.md").exists())
        self.assertEqual(self._sync()["data"]["written"], [])

    def test_resume_preserves_local_content_and_repairs_before_audit(self):
        import vocabulary_profile

        self._pending_prompts()
        self.assertEqual(self._sync()["status"], "ok")
        original = json.loads(self.manifest.read_bytes())
        data = json.loads(self.manifest.read_bytes())
        missing = vocabulary_profile.prompt_doc("review-wave")
        (self.root / missing).unlink()
        data["public_prompt_surface"] = [row for row in data["public_prompt_surface"] if row["doc"] != missing]
        project = {"doc": "docs/prompts/project.prompt.md", "shortcut": "Project check", "custom": 5}
        data["public_prompt_surface"].append(project)
        data["public_prompt_surface"][0]["note"] = "keep"
        data.update(generated_artifacts=["stale"], framework_revision="old", local={"retain": True})
        self.manifest.write_text(json.dumps(data), encoding="utf-8")
        (self.root / project["doc"]).write_text(self.body, encoding="utf-8")
        with self.index.open("a", encoding="utf-8") as stream:
            stream.write("| Project check | Local | project.prompt.md |\n")
        index = self.index.read_bytes()
        edited = self.prompts / "memory-review.prompt.md"
        edited.write_bytes(edited.read_bytes() + b"\nLocal advice.\n")
        before = edited.read_bytes()
        policy = self.prompts / "upgrade-wavefoundry.prompt.md"
        policy.write_text(self.body + "\nLocal ending.\n", encoding="utf-8")
        result = self._sync()
        self.assertEqual(result["status"], "ok", result)
        self.assertIn(missing, result["data"]["written"])
        self.assertTrue((self.root / missing).is_file())
        self.assertIn(review_policy.UPGRADE_POLICY_BLOCK, policy.read_text(encoding="utf-8"))
        self.assertTrue(policy.read_text(encoding="utf-8").startswith(self.body + "\nLocal ending."))
        self.assertEqual(self.index.read_bytes(), index)
        self.assertEqual(edited.read_bytes(), before)
        restored = json.loads(self.manifest.read_bytes())
        for key in ("generated_artifacts", "framework_revision", "schema_version", "prompt_names"):
            self.assertEqual(restored.get(key), original.get(key))
        self.assertEqual(restored["local"], data["local"])
        original["public_prompt_surface"][0]["note"] = "keep"
        self.assertCountEqual(restored["public_prompt_surface"], [*original["public_prompt_surface"], project])
        self.assertEqual(self._audit()["data"]["status"], "next_step")
        self.assertEqual(self._sync()["data"]["written"], [])

    def test_authored_requirement_blocks_audit_until_repaired(self):
        self._pending_prompts()
        authored = self.prompts / "evaluate-decision.prompt.md"
        authored.unlink()
        self.assertEqual(self._sync()["status"], "ok")
        self.assertFalse(authored.exists())
        blocked = self._audit()["data"]
        self.assertEqual(blocked["status"], "lint_errors", blocked)
        self.assertIn(authored.name, str(blocked["errors"]))
        self.assertEqual(self.log.read_text(encoding="utf-8"), self.pending)
        authored.write_text(self.body, encoding="utf-8")
        self.assertEqual(self._sync()["status"], "ok")
        ready = self._audit()["data"]
        self.assertEqual(ready["status"], "next_step", ready)
        self.assertEqual(ready["row"]["number"], "2.9")
        self.assertEqual(self.index.read_text(encoding="utf-8").count("docs/agents/investigator.md"), 1)
        self.assertTrue((self.root / "docs/agents/investigator.md").is_file())
        self.log.write_text(self.pending.replace("[ ] 2.9 ", "[x] 2.9 "), encoding="utf-8")
        self.assertEqual(self._audit()["data"]["row"]["number"], "2.10")

    def test_invalid_registration_or_manifest_fails_before_render(self):
        self._pending_prompts()
        original = json.loads(self.manifest.read_bytes())
        for bad in (
            b"{", b"[]", b"\xff", b'{"schema_version":1,"schema_version":2}',
            b'{"schema_version":true}', b'{"generated_artifacts":{}}', b'{"prompt_names":[]}',
            b'{"framework_revision":0}', b'{"seed_framework_source":null}', b'{"extra":NaN}',
            b'{"public_prompt_surface":[{"doc":"../file","shortcut":"Outside"}]}',
            b'{"public_prompt_surface":[{"doc":"docs/prompts/local.prompt.md","shortcut":"Explain"}]}',
            b'{"public_prompt_surface":[{"doc":"docs/prompts/explain.prompt.md","shortcut":"Other"}]}',
        ):
            with self.subTest(bad=bad):
                self.manifest.write_bytes(bad)
                result = self._sync()
                self.assertEqual(result["status"], "error", result)
                self.assertIn(self.manifest.name, result["data"]["output"])
                self.assertEqual(self.manifest.read_bytes(), bad)
                self.assertFalse((self.root / ".codex/config.toml").exists())
                self.assertFalse((self.prompts / "explain.prompt.md").exists())
        self.manifest.write_text(json.dumps(original), encoding="utf-8")
        self.assertEqual(self._sync()["status"], "ok")

    def test_untrusted_log_never_bootstraps_manifest(self):
        self._pending_prompts()
        self.manifest.unlink()
        row = next(line for line in self.pending.splitlines() if line.startswith("- [ ] 2.9 "))
        for text in ("## Phase 2\n" + row, self.pending + row, self.pending.replace("seed-100", "seed-050"),
                     self.pending.replace("[x] 2.8 ", "[~] 2.8 "),
                     self.pending.replace("rules_current=true", "rules_current=false")):
            with self.subTest(log=text[-90:]):
                self.log.write_text(text, encoding="utf-8")
                result = self._sync()
                self.assertEqual(result["status"], "error", result)
                self.assertIn("install-log.md", result["data"]["output"])
                self.assertFalse(self.manifest.exists())
                self.assertFalse((self.root / ".codex/config.toml").exists())
        for text in (None, "## Phase 2\n- [ ] 2.6 — Architecture (instruction)",
                     self.pending.replace("[x] 2.8 ", "[ ] 2.8 "), self.pending.replace("[ ]", "[x]")):
            if text is None:
                self.log.unlink()
            else:
                self.log.write_text(text, encoding="utf-8")
            result = self._sync()
            self.assertEqual(result["status"], "ok", result)
            self.assertFalse(self.manifest.exists())

    def test_disabled_optional_prompts_and_configured_framework(self):
        self._pending_prompts()
        self.log.write_text(self.pending.replace("[x] 2.1.5 ", "[~] 2.1.5 "), encoding="utf-8")
        config = self.root / "docs/workflow-config.json"
        settings = json.loads(config.read_bytes())
        settings["wave_review"]["enabled"] = False
        settings["prompt_generation"]["seed_framework_source"] = "vendor/framework"
        config.write_text(json.dumps(settings), encoding="utf-8")
        (self.prompts / "council-review.prompt.md").unlink()
        version = self.root / "vendor/framework/VERSION"
        version.parent.mkdir(parents=True)
        before = self.manifest.read_bytes()
        failed = self._sync()
        self.assertEqual(failed["status"], "error")
        self.assertIn("vendor/framework/VERSION", failed["data"]["output"])
        self.assertEqual(self.manifest.read_bytes(), before)
        version.write_text("\n", encoding="utf-8")
        self.assertEqual(self._sync()["status"], "error")
        version.write_text("2.0.1\n", encoding="utf-8")
        result = self._sync()
        self.assertEqual(result["status"], "ok", result)
        data = json.loads(self.manifest.read_bytes())
        self.assertEqual(data["framework_revision"], "2.0.1")
        self.assertEqual(data["seed_framework_source"], "vendor/framework")
        self.assertNotIn("Council review", str(data["public_prompt_surface"]))
        self.assertNotIn("docs/prompts/agents/", str(data["public_prompt_surface"]))
        self.assertNotIn("migrate-journals", str(data["public_prompt_surface"]))

    def test_public_preflights_preserve_partial_install(self):
        self._pending_prompts()
        before = self.manifest.read_bytes()
        for rel, content in (
            ("docs/agents/investigator.md", "# Local role\n"),
            ("docs/workflow-config.json", '{"prompt_generation":{"seed_framework_source":"../other"}}'),
            ("docs/QUALITY_SCORE.md", None),
        ):
            with self.subTest(path=rel):
                path = self.root / rel
                saved = path.read_bytes()
                if content is None:
                    path.unlink()
                else:
                    path.write_text(content, encoding="utf-8")
                result = self._sync()
                self.assertEqual(result["status"], "error", result)
                self.assertIn(rel, result["data"]["output"])
                self.assertEqual(self.manifest.read_bytes(), before)
                self.assertFalse((self.root / ".codex/config.toml").exists())
                path.write_bytes(saved)

    def test_malformed_markers_and_unsafe_paths_do_not_advance(self):
        self._pending_prompts()
        policy = self.prompts / "upgrade-wavefoundry.prompt.md"
        valid = policy.read_bytes()
        broken = valid.replace(review_policy.UPGRADE_POLICY_MARKER_END.encode(), b"")
        self.assertNotEqual(valid, broken)
        policy.write_bytes(broken)
        original = self.manifest.read_bytes()
        result = self._sync()
        self.assertEqual(result["status"], "error", result)
        self.assertIn(policy.name, result["data"]["output"])
        self.assertEqual(policy.read_bytes(), broken)
        self.assertEqual(self.log.read_text(encoding="utf-8"), self.pending)
        self.assertEqual(self.manifest.read_bytes(), original)
        policy.write_bytes(valid)
        saved = self.root / "project.json"
        self.manifest.rename(saved)
        try:
            self.manifest.symlink_to(saved)
        except OSError as exc:
            self.skipTest(f"symlinks unavailable: {exc}")
        result = self._sync()
        self.assertEqual(result["status"], "error", result)
        self.assertIn(self.manifest.name, result["data"]["output"])
        self.assertEqual(saved.read_bytes(), original)

    def test_seed_inventory_and_audit_order(self):
        import docs_gardener
        import record_paths

        seed = (FRAMEWORK / "seeds/100-project-prompt-surface-bootstrap.prompt.md").read_text(encoding="utf-8")
        for waves in (shipped_default_profile()["modules"]["record_paths"]["WAVES_ROOT"], "docs/features"):
            with patch.object(record_paths, "WAVES_ROOT", waves):
                for rel in docs_gardener.default_manifest_payload()["generated_artifacts"]:
                    self.assertIn(f"`{rel}`", seed)
        phase = (FRAMEWORK / "seeds/012-install-wavefoundry-phase-2.prompt.md").read_text(encoding="utf-8")
        row = phase.split("### 2.9 ", 1)[1].split("### 2.10 ", 1)[0]
        for instruction in (row, seed):
            self.assertIn("Plan spec", instruction)
            self.assertIn("Evaluate decision", instruction)
            self.assertIn("wf_audit_install", instruction.split("wf_sync_surfaces(mode='run')", 1)[1])
        self.assertEqual(seed.count("| **Investigate** |"), 1)
        self.assertNotIn("Ask CIA", seed)
        self.assertNotIn("Ask codebase", seed)
