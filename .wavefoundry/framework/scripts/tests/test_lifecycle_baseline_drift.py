"""Lifecycle baseline comparison, upgrade replacement and retained evidence."""
from __future__ import annotations

import contextlib
import io
import hashlib
import json
import os
import re
import runpy
import shutil
import sys
import subprocess
import tempfile
import types
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
import render_agent_surfaces as renderer
import upgrade_extensions as extensions
import upgrade_lib
import upgrade_wavefoundry as upgrade

CREATE = renderer.vocabulary_profile.prompt_doc("create-wave")
IMPLEMENT = renderer.vocabulary_profile.prompt_doc("implement-wave")


class BaselineDriftTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="215a9-baselines-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "target"
        self.root.mkdir()
        self.install = self.root / ".wavefoundry/framework/install"
        self.pack = Path(self.temp.name) / "incoming.zip"

    def put(self, relative, content):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content.encode())
        return path

    def fixture(self):
        # Independent literal states: A was shipped, B arrives, Z is an
        # earlier preserved copy. No expected result calls the producer.
        self.put(".wavefoundry/framework/install/lifecycle-prompts/create-wave.prompt.md", "# Create Wave\nA\nLast verified: {{generated_at}}\n")
        self.put(CREATE, "# " + renderer.vocabulary_profile.shortcut_title("create-wave") + "\r\nA\r\nLast verified: 2024-01-02\r\n")
        self.put(".wavefoundry/framework/install/lifecycle-prompts/implement-wave.prompt.md", "A\n")
        self.put(IMPLEMENT, "Z\n")
        self.put(".wavefoundry/framework/install/lifecycle-prompts/memory-review.prompt.md", "B\n")
        self.put("docs/prompts/memory-review.prompt.md", "Z\n")
        self.put(".wavefoundry/framework/install/lifecycle-prompts/review-plan.prompt.md", "A\n")
        self.put("docs/prompts/review-plan.prompt.md", "B\n")
        self.put("docs/plans/plan-template.md", "B\n")
        return {"lifecycle-prompts/create-wave.prompt.md": "# Create Wave\nB\nLast verified: {{generated_at}}\n",
                "lifecycle-prompts/implement-wave.prompt.md": "B\n",
                "lifecycle-prompts/memory-review.prompt.md": "B\n",
                "lifecycle-prompts/review-plan.prompt.md": "B\n", "plan-template.md": "B\n"}

    def make_pack(self, incoming):
        with zipfile.ZipFile(self.pack, "w") as archive:
            for source in SCRIPTS.rglob("*.py"):
                if "tests" in source.relative_to(SCRIPTS).parts or "__pycache__" in source.parts:
                    continue
                archive.write(source, ".wavefoundry/framework/scripts/" + source.relative_to(SCRIPTS).as_posix())
            for name, content in incoming.items():
                archive.writestr(".wavefoundry/framework/install/" + name, content)
        return self.pack

    def ctx(self, dry_run=False):
        # A supported old coordinator context has no new method/capability.
        return types.SimpleNamespace(root=self.root, from_version="1.33.0", to_version="1.34.0", zip_path=self.pack, yes=True, dry_run=dry_run)

    def states(self, findings):
        return {item["file"]: item["detail"].split(":", 1)[0] for item in findings}

    def test_literal_states_dates_crlf_and_preserved_older_copy(self):
        incoming = self.fixture()
        before = {p: p.read_bytes() for p in self.root.rglob("*.md")}
        findings = renderer.lifecycle_baseline_drift(self.root, incoming)
        self.assertEqual(self.states(findings), {
            CREATE: "upstream_changed_local_matches_previous",
            IMPLEMENT: "upstream_changed_local_differs_from_previous",
            "docs/prompts/memory-review.prompt.md": "upstream_unchanged_local_differs",
            "docs/prompts/review-plan.prompt.md": "already_current",
            "docs/plans/plan-template.md": "baseline_unknown"})
        self.assertEqual({item["file"]: item["action"] for item in findings}, {
            CREATE: "overwrite: Replace the unedited local copy with the incoming template.",
            IMPLEMENT: "merge: Keep the local copy and merge .wavefoundry/framework/install/lifecycle-prompts/implement-wave.prompt.md by hand.",
            "docs/prompts/memory-review.prompt.md": "preserve: Compare the local copy with the current template before applying an earlier template update.",
            "docs/prompts/review-plan.prompt.md": "preserve: Keep the current local copy.",
            "docs/plans/plan-template.md": "preserve: Compare the files by hand before replacing anything.",
        })
        earlier_update = "; difference may be a local edit or an earlier template update that was never applied"
        self.assertEqual({item["file"]: item["detail"] for item in findings}, {
            CREATE: "upstream_changed_local_matches_previous: local copy matches previous template",
            IMPLEMENT: "upstream_changed_local_differs_from_previous: local copy differs from previous template" + earlier_update,
            "docs/prompts/memory-review.prompt.md": "upstream_unchanged_local_differs: local copy differs from previous template" + earlier_update,
            "docs/prompts/review-plan.prompt.md": "already_current: local copy matches incoming template" + earlier_update,
            "docs/plans/plan-template.md": "baseline_unknown: previous template unavailable; local copy matches incoming template",
        })
        self.assertEqual(findings[-1]["detail"], "baseline_unknown: previous template unavailable; local copy matches incoming template")
        self.assertEqual({p: p.read_bytes() for p in before}, before)

    def test_all_registry_baselines_report_and_all_current_are_omitted(self):
        incoming = {}
        expected = {renderer.vocabulary_profile.prompt_doc(key) for key in (
            "create-wave", "implement-wave", "prepare-wave", "review-wave", "close-wave", "close-change")}
        expected.update({"docs/prompts/memory-review.prompt.md", "docs/prompts/review-plan.prompt.md",
                         "docs/prompts/explain.prompt.md", "docs/prompts/author-behavior-contract.prompt.md"})
        for destination, template in renderer.LIFECYCLE_PROMPT_BASELINES:
            self.put(destination, "A\n")
            self.put(".wavefoundry/framework/install/lifecycle-prompts/" + template, "A\n")
            incoming["lifecycle-prompts/" + template] = "B\n"
        findings = renderer.lifecycle_baseline_drift(self.root, incoming)
        self.assertEqual(set(self.states(findings)), expected)
        self.assertEqual(set(self.states(findings).values()), {"upstream_changed_local_matches_previous"})
        for destination, template in renderer.LIFECYCLE_PROMPT_BASELINES:
            self.put(destination, "B\n")
            self.put(".wavefoundry/framework/install/lifecycle-prompts/" + template, "B\n")
        self.assertEqual(renderer.lifecycle_baseline_drift(self.root, incoming), [])

    def test_upgrade_preserves_membership_prompts_even_with_an_old_overwrite_record(self):
        keys = ("add-change-to-wave", "remove-change-from-wave")
        paths = [renderer.vocabulary_profile.prompt_doc(key) for key in keys]
        for path in paths:
            self.put(path, "A\r\n")
        for key in keys:
            self.put(f".wavefoundry/framework/install/lifecycle-prompts/{key}.prompt.md", "B\n")
        self.save_comparison([{"file": path, "detail": "upstream_changed_local_matches_previous: match",
                               "local_sha256": hashlib.sha256(b"A\n").hexdigest()} for path in paths])
        self.assertEqual(renderer.replace_upgrade_baselines(self.root), ([], set()))
        for path in paths:
            self.assertEqual((self.root / path).read_bytes(), b"A\r\n")

    def test_real_render_preserves_owned_regions_and_distinguishes_project_edits(self):
        for part in ("install", "seeds"):
            shutil.copytree(SCRIPTS.parent / part, self.install.parent / part)
        renderer.render_agent_surfaces(self.root)
        incoming = {p.relative_to(self.install).as_posix(): p.read_text(encoding="utf-8")
                    for p in self.install.rglob("*.md")}
        self.assertEqual(renderer.lifecycle_baseline_drift(self.root, incoming), [])
        local = self.root / CREATE
        original = local.read_text(encoding="utf-8")
        begin = "<!-- wave:context-efficiency-carrier begin -->"
        end = "<!-- wave:context-efficiency-carrier end -->"
        self.assertIn(begin, original)
        self.assertIn(renderer.REVIEW_PROTOCOL_MARKER_BEGIN, original)

        def findings_for(text):
            local.write_bytes(text.replace("\n", "\r\n").encode())
            return renderer.lifecycle_baseline_drift(self.root, incoming)

        self.assertEqual(findings_for(original.replace(begin, begin + "\nGenerated text.")), [])
        legacy = original.replace("wave:context-efficiency-carrier", "wavefoundry:context-efficiency-carrier")
        legacy = legacy.replace("wave:executable-review-evidence", "waveframework:executable-review-evidence")
        self.assertEqual(findings_for(legacy), [])
        for changed in (original + "Project text.\n", original.replace(end, "") + "Visible suffix.\n",
                        original.replace(end, end + "\nProject suffix.\n"), " " + original):
            with self.subTest(edit=changed[-50:]):
                self.assertEqual(self.states(findings_for(changed))[CREATE], "upstream_unchanged_local_differs")

        # The registered policy region belongs in other prompts, not Create.
        key = "lifecycle-prompts/create-wave.prompt.md"
        incoming[key] += "\nNew upstream paragraph.\n"
        for paired in ("<!-- wave:notes begin -->\nProject.\n<!-- wave:notes end -->",
                       renderer.REVIEW_POLICY_SURFACE_MARKER_BEGIN + "\nProject.\n" + renderer.REVIEW_POLICY_SURFACE_MARKER_END):
            with self.subTest(marker=paired[:50]):
                finding = findings_for(original + "\n" + paired + "\n")[0]
                self.assertEqual(finding["file"], CREATE)
                self.assertTrue(finding["action"].startswith("merge:"), finding)
        overwrite = findings_for(original)[0]
        self.assertTrue(overwrite["action"].startswith("overwrite:"), overwrite)
        (self.install / key).write_text(incoming[key], encoding="utf-8")
        stale = findings_for(original)[0]
        self.assertTrue(stale["action"].startswith("preserve:"), stale)
        self.assertIn("earlier template update", stale["action"])
        local.unlink()
        renderer.render_agent_surfaces(self.root)
        self.assertIn(begin, local.read_text(encoding="utf-8"))
        self.assertIn("New upstream paragraph.", local.read_text(encoding="utf-8"))
        self.assertEqual(renderer.lifecycle_baseline_drift(self.root, incoming), [])

    def test_a_baseline_at_an_earlier_default_name_is_still_reported(self):
        # Before the render moves it, a Close prompt installed under the
        # earlier default name is where the manifest registers it. The report
        # compares it there instead of dropping it for a missing new path.
        earlier = "docs/prompts/close-change.prompt.md"
        template = "lifecycle-prompts/close-change.prompt.md"
        self.put(earlier, "A\n")
        self.put(".wavefoundry/framework/install/" + template, "A\n")
        incoming = {template: "B\n"}
        # No manifest: nothing registers the earlier doc, so the profile's
        # path is used and the absent file is skipped, as before.
        self.assertEqual(renderer.lifecycle_baseline_drift(self.root, incoming), [])
        self.put("docs/prompts/prompt-surface-manifest.json", json.dumps(
            {"public_prompt_surface": [{"doc": earlier, "shortcut": "Close change"}]}))
        findings = renderer.lifecycle_baseline_drift(self.root, incoming)
        self.assertEqual(self.states(findings), {earlier: "upstream_changed_local_matches_previous"})

    @unittest.skipUnless(hasattr(os, "symlink"), "needs symbolic links")
    def test_a_manifest_linked_outside_the_repository_does_not_stop_the_report(self):
        # The manifest read is refused, not followed; the report falls back to
        # the profile's paths instead of failing as a whole.
        with tempfile.TemporaryDirectory() as outside:
            target = Path(outside) / "manifest.json"
            target.write_text("{}", encoding="utf-8")
            link = self.root / "docs/prompts/prompt-surface-manifest.json"
            link.parent.mkdir(parents=True, exist_ok=True)
            try:
                os.symlink(target, link)
            except OSError as exc:  # no link privilege on this host
                self.skipTest(f"cannot create a symbolic link: {type(exc).__name__}")
            read_bytes = renderer._read_repo_bytes

            def checked_read(root, path):
                self.assertNotEqual(path.resolve(), target.resolve(), "external manifest read attempted")
                return read_bytes(root, path)

            with patch.object(renderer, "_read_repo_bytes", side_effect=checked_read):
                self.assertEqual(renderer.lifecycle_baseline_drift(self.root, {}), [])
                template = "lifecycle-prompts/close-change.prompt.md"
                destination = renderer.vocabulary_profile.prompt_doc("close-change")
                self.put(destination, "installed")
                self.put(".wavefoundry/framework/install/" + template, "installed")
                findings = renderer.lifecycle_baseline_drift(self.root, {template: "updated"})
                self.assertEqual(self.states(findings), {destination: "upstream_changed_local_matches_previous"})

    def test_current_empty_dynamic_plans_root_and_real_materialization(self):
        with patch.object(renderer.record_paths, "PLANS_ROOT", "work/proposals"):
            self.put(".wavefoundry/framework/install/plan-template.md", "Last verified: {{generated_at}}\nB\n")
            renderer.reconcile_scaffold_baselines(self.root)
            self.assertTrue((self.root / "work/proposals/plan-template.md").exists())
            self.assertEqual(renderer.lifecycle_baseline_drift(self.root, {"plan-template.md": "Last verified: {{generated_at}}\nB\n"}), [])

    def test_contained_read_does_not_accept_outside_symlink_as_previous_match(self):
        outside = Path(self.temp.name) / "outside.md"
        outside.write_text("B\n")
        local = self.root / "docs/plans/plan-template.md"
        local.parent.mkdir(parents=True)
        local.symlink_to(outside)
        findings = renderer.lifecycle_baseline_drift(self.root, {"plan-template.md": "B\n"})
        self.assertEqual(findings, [{"channel": "lifecycle_baseline_drift", "file": "docs/plans/plan-template.md", "detail": "baseline_unknown: local copy unavailable through contained read; comparison unavailable", "action": "preserve: Compare the files by hand before replacing anything."}])
        self.assertEqual(outside.read_text(), "B\n")

    def test_incoming_old_context_preview_apply_and_resume_replay(self):
        incoming = self.fixture()
        self.make_pack(incoming)
        fixture = SCRIPTS / "tests/fixtures/upgrade_old_runner/upgrade_runner_v1_22_0.py.txt"
        with patch.object(sys, "path", sys.path.copy()), patch("cli_stdio.configure_utf8_stdio"):
            runner = runpy.run_path(str(fixture))
        extension = runner["_load_extension_module"](self.pack)
        args = (self.root, "1.22.0", "1.34.0", self.pack, True)
        before = {p: p.read_bytes() for p in self.root.rglob("*.md")}
        out = io.StringIO()
        # Public incoming post_extract dry-run dispatch used by older parents.
        with contextlib.redirect_stdout(out), patch.object(extension, "_preview_council_role_links"), patch.object(extension, "_post_extract"):
            runner["_run_hook"]("post_extract", runner["UpgradeContext"](*args, dry_run=True), extension)
        self.assertIn('"detail": "upstream_changed_local_matches_previous:', out.getvalue())
        self.assertIn('"action": "overwrite:', out.getvalue())
        self.assertFalse(upgrade_lib.upgrade_lock_path(self.root).exists())
        upgrade_lib.write_upgrade_lock(self.root, from_version="1.22.0", to_version="1.34.0", zip_path=self.pack)
        with contextlib.redirect_stdout(io.StringIO()), \
             patch.object(extension, "_preview_council_role_links"), \
             patch.object(extension, "_capture_index_guard_handoff"), \
             patch.object(extension, "_protect_existing_root_bootstrap"), \
             patch.object(extension, "_preserve_original_manifest"), \
             patch.object(extension, "_snapshot_graph_builder_doc_claim"), \
             patch.object(extension, "_cut_over_runtime_locks"):
            runner["_run_hook"]("pre_extract", runner["UpgradeContext"](*args), extension)
        captured = upgrade_lib.read_upgrade_lock(self.root)["lifecycle_baseline_drift"]
        self.assertEqual(self.states(captured)[CREATE], "upstream_changed_local_matches_previous")
        self.assertTrue(next(f for f in captured if f["file"] == CREATE)["action"].startswith("overwrite:"))
        # Simulate the actual destructive framework-only extraction boundary.
        with zipfile.ZipFile(self.pack) as archive:
            for name in archive.namelist():
                if "/install/" in name:
                    target = self.root / name
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(archive.read(name))
        recomputed = renderer.lifecycle_baseline_drift(self.root, incoming)
        self.assertNotEqual(recomputed, captured)
        with contextlib.redirect_stdout(io.StringIO()), patch.object(extension, "_incoming_renderer_query", side_effect=AssertionError("must not recompute")):
            self.assertEqual(extension.lifecycle_baseline_report(self.ctx(), persist=True), captured)
        self.assertEqual({p: p.read_bytes() for p in before if "/install/" not in str(p)}, {p: data for p, data in before.items() if "/install/" not in str(p)})
        # A full standard retry rewrites its checkpoint but preserves the
        # producer's original facts for the identical incoming artifact.
        upgrade_lib.write_upgrade_lock(self.root, from_version="1.22.0", to_version="1.34.0", zip_path=self.pack)
        self.assertEqual(upgrade_lib.read_upgrade_lock(self.root)["lifecycle_baseline_drift"], captured)
        # Standalone summary producer consumes the lock, independently of hooks.
        report = upgrade._empty_reporting("complete", "")
        summary_out = io.StringIO()
        with patch.object(upgrade, "_collect_reconciliation_report", return_value=report), patch.object(upgrade, "_historical_memory_report", return_value=None), contextlib.redirect_stdout(summary_out):
            self.assertEqual(upgrade._emit_delegated_summary(self.root), 0)
        summary = json.loads(summary_out.getvalue().split(upgrade.WAVE_UPGRADE_SUMMARY_SENTINEL)[1])
        self.assertEqual(summary["lifecycle_baseline_drift"], captured)
        for item in captured:
            expected_keys = {"channel", "file", "detail", "action"}
            if item["detail"].startswith("upstream_changed_local_matches_previous:"):
                expected_keys.add("local_sha256")
                self.assertRegex(item["local_sha256"], r"^[a-f0-9]{64}$")
            self.assertEqual(set(item), expected_keys)
        # Exercise the actual public MCP response parser/bounder with the
        # canonical producer's sentinel, rather than a hand-authored summary.
        from server_tools_support import load_server
        server = load_server()
        with patch.object(server, "_mcp_subprocess_run", return_value=subprocess.CompletedProcess([], 0, summary_out.getvalue(), "")):
            response = server.wf_upgrade_response(self.root)
        self.assertEqual(response["data"]["summary"]["lifecycle_baseline_drift"], captured)
        self.assertEqual(response["data"]["exit_code"], 0)


    def test_cleanup_preserves_bytes_exit_and_captured_machine_summary(self):
        incoming = self.fixture()
        self.make_pack(incoming)
        exit_results = []
        for drift in (True, False):
            upgrade_lib.write_upgrade_lock(self.root, from_version="1.33.0", to_version="1.34.0", zip_path=self.pack)
            with contextlib.redirect_stdout(io.StringIO()):
                captured = extensions.lifecycle_baseline_report(self.ctx(), persist=True)
            if not drift:
                upgrade_lib.update_upgrade_lock(self.root, lifecycle_baseline_drift=[])
                captured = []
            before = {p: p.read_bytes() for p in self.root.rglob("*.md")}
            out = io.StringIO()
            with patch.object(upgrade, "_collect_reconciliation_report", return_value=upgrade._empty_reporting("complete", "")), \
                 patch.object(upgrade, "_record_setup_baseline", return_value=None), \
                 patch.object(upgrade, "_regenerate_codebase_map_on_upgrade"), \
                 patch.object(upgrade, "materialize_lifecycle_policy"), \
                 contextlib.redirect_stdout(out):
                exit_results.append(upgrade.phase_cleanup(self.root, "1.33.0", "1.34.0", self.pack, 0, False))
            line = next(line for line in out.getvalue().splitlines() if line.startswith(upgrade.WAVE_UPGRADE_SUMMARY_SENTINEL))
            summary = json.loads(line[len(upgrade.WAVE_UPGRADE_SUMMARY_SENTINEL):])
            self.assertEqual(summary["lifecycle_baseline_drift"], captured)
            self.assertEqual({p: p.read_bytes() for p in before}, before)
        self.assertEqual(exit_results, [None, None])

    def test_lock_preserves_empty_same_pack_but_discards_changed_pack_or_version(self):
        self.make_pack({})
        for captured in ([], [{"channel": "lifecycle_baseline_drift", "file": "x", "detail": "baseline_unknown"}]):
            upgrade_lib.write_upgrade_lock(self.root, from_version="1.33.0", to_version="1.34.0", zip_path=self.pack)
            with patch.object(extensions, "_incoming_renderer_query", return_value=json.dumps(captured)), contextlib.redirect_stdout(io.StringIO()):
                extensions.lifecycle_baseline_report(self.ctx(), persist=True)
            # Different path, identical bytes: authority is the pack digest.
            retry = self.pack.with_name("retry.zip")
            retry.write_bytes(self.pack.read_bytes())
            upgrade_lib.write_upgrade_lock(self.root, from_version="1.33.0", to_version="1.34.0", zip_path=retry)
            self.assertEqual(upgrade_lib.read_upgrade_lock(self.root)["lifecycle_baseline_drift"], captured)
            upgrade_lib.write_upgrade_lock(self.root, from_version="1.33.0", to_version="1.35.0", zip_path=retry)
            self.assertNotIn("lifecycle_baseline_drift", upgrade_lib.read_upgrade_lock(self.root))
            upgrade_lib.update_upgrade_lock(self.root, to_version="1.34.0", lifecycle_baseline_drift=captured, lifecycle_baseline_drift_pack_sha256=extensions._pack_sha256(self.pack))
            retry.write_bytes(b"another pack")
            upgrade_lib.write_upgrade_lock(self.root, from_version="1.33.0", to_version="1.34.0", zip_path=retry)
            self.assertNotIn("lifecycle_baseline_drift", upgrade_lib.read_upgrade_lock(self.root))

    def test_new_plan_preview_is_printed_and_computed_once_then_captured(self):
        self.make_pack(self.fixture())
        extension = upgrade._load_extension_module(self.pack)
        out = io.StringIO()
        with patch.object(upgrade, "_load_extension_module", return_value=extension), \
             patch.object(extension, "_incoming_renderer_query", wraps=extension._incoming_renderer_query) as query, \
             contextlib.redirect_stdout(out):
            upgrade._print_change_plan(self.root, "1.33.0", "1.34.0", self.pack, False, [])
            ctx = upgrade.UpgradeContext(self.root, "1.33.0", "1.34.0", self.pack, True)
            upgrade_lib.write_upgrade_lock(self.root, from_version="1.33.0", to_version="1.34.0", zip_path=self.pack)
            captured = extension.lifecycle_baseline_report(ctx, persist=True)
        self.assertEqual(query.call_count, 1)
        self.assertEqual(out.getvalue().splitlines().count("Lifecycle baseline drift:"), 1)
        self.assertEqual(self.states(captured)[CREATE], "upstream_changed_local_matches_previous")
        self.assertEqual(upgrade_lib.read_upgrade_lock(self.root)["lifecycle_baseline_drift"], captured)
        upgrade._LIFECYCLE_BASELINE_PLAN_FINDINGS.clear()

    def test_local_stat_failure_is_unknown_and_does_not_abort(self):
        incoming = self.fixture()
        with patch.object(Path, "lstat", side_effect=PermissionError("denied")):
            findings = renderer.lifecycle_baseline_drift(self.root, incoming)
        self.assertEqual(self.states(findings)["docs/plans/plan-template.md"], "baseline_unknown")

    def test_current_tree_report_uses_current_install_without_archive(self):
        self.fixture()
        self.put(".wavefoundry/framework/install/plan-template.md", "B\n")
        ctx = self.ctx()
        ctx.zip_path = None
        with contextlib.redirect_stdout(io.StringIO()):
            findings = extensions.lifecycle_baseline_report(ctx)
        self.assertNotIn("docs/plans/plan-template.md", self.states(findings))
        self.assertEqual(self.states(findings)[IMPLEMENT], "upstream_unchanged_local_differs")
        self.assertTrue(all(item["file"] for item in findings))

    def test_different_pack_or_target_preview_does_not_replay_stale_snapshot(self):
        self.make_pack(self.fixture())
        upgrade_lib.write_upgrade_lock(self.root, from_version="1.33.0", to_version="1.34.0", zip_path=self.pack)
        with contextlib.redirect_stdout(io.StringIO()):
            captured = extensions.lifecycle_baseline_report(self.ctx(), persist=True)
        for changed in ("target", "pack"):
            ctx = self.ctx(True)
            if changed == "target":
                ctx.to_version = "1.35.0"
            else:
                ctx.zip_path = self.pack.with_name("different.zip")
                ctx.zip_path.write_bytes(b"different artifact")
            with patch.object(extensions, "_incoming_renderer_query", return_value="[]") as query, contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(extensions.lifecycle_baseline_report(ctx), [])
            query.assert_called_once()
            self.assertEqual(upgrade_lib.read_upgrade_lock(self.root)["lifecycle_baseline_drift"], captured)

    def test_public_dry_run_machine_summary_and_single_human_report(self):
        self.make_pack(self.fixture())
        extension = upgrade._load_extension_module(self.pack)
        out = io.StringIO()
        with patch.object(upgrade, "_load_extension_module", return_value=extension), \
             patch.object(extension, "_preview_council_role_links"), \
             patch.object(extension, "_post_extract"), \
             contextlib.redirect_stdout(out):
            code = upgrade.phase_dry_run(self.root, explicit_pack=self.pack)
        self.assertEqual(code, 0)
        self.assertEqual(out.getvalue().splitlines().count("Lifecycle baseline drift:"), 1)
        line = next(line for line in out.getvalue().splitlines() if line.startswith(upgrade.WAVE_UPGRADE_SUMMARY_SENTINEL))
        summary = json.loads(line[len(upgrade.WAVE_UPGRADE_SUMMARY_SENTINEL):])
        self.assertEqual(self.states(summary["lifecycle_baseline_drift"])[CREATE], "upstream_changed_local_matches_previous")
        self.assertFalse(upgrade_lib.upgrade_lock_path(self.root).exists())
        upgrade._LIFECYCLE_BASELINE_PLAN_FINDINGS.clear()

    def test_retained_lock_missing_capture_is_unknown_while_empty_is_known(self):
        upgrade_lib.write_upgrade_lock(self.root, from_version="1.33.0", to_version="1.34.0")
        self.assertEqual(upgrade._lifecycle_baseline_findings(self.root), [{"channel": "lifecycle_baseline_drift", "file": "", "detail": "baseline_unknown: no pre-extraction comparison captured; previous-template evidence unavailable", "action": "preserve: Compare the files by hand before replacing anything."}])
        upgrade_lib.update_upgrade_lock(self.root, lifecycle_baseline_drift=[])
        self.assertEqual(upgrade._lifecycle_baseline_findings(self.root), [])

    def test_unavailable_is_captured_and_empty_is_not_recomputed(self):
        self.make_pack({})
        upgrade_lib.write_upgrade_lock(self.root, from_version="1.33.0", to_version="1.34.0", zip_path=self.pack)
        for response in ("[]", "invalid-json"):
            upgrade_lib.update_upgrade_lock(self.root, lifecycle_baseline_drift=None)
            with patch.object(extensions, "_incoming_renderer_query", return_value=response), contextlib.redirect_stdout(io.StringIO()):
                captured = extensions.lifecycle_baseline_report(self.ctx(), persist=True)
            with patch.object(extensions, "_incoming_renderer_query", side_effect=AssertionError("recomputed")), contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(extensions.lifecycle_baseline_report(self.ctx(), persist=True), captured)
            self.assertEqual(bool(captured), response != "[]")
            if captured:
                self.assertEqual(captured[0]["action"], "preserve: Compare the files by hand before replacing anything.")


    def test_v151_upgrade_renderer_installs_proven_baselines_and_summary(self):
        # Freeze the historical install assets rather than requiring a release zip
        # or network access in projects running the suite.
        assets = json.loads((SCRIPTS / "tests/fixtures/upgrade_old_runner/lifecycle_templates_v1_51_0.json").read_text())
        for part in ("install", "seeds"):
            shutil.copytree(SCRIPTS.parent / part, self.install.parent / part)
        incoming = {name: (self.install / name).read_text() for name in assets}
        self.put("docs/prompts/prompt-surface-manifest.json", json.dumps({"prompt_names": {
            key: renderer.vocabulary_profile.prompt_slug(key) for key in renderer.vocabulary_profile.DEFAULT_PROMPT_NAMES
        }}))
        fixed_date = "2022-04-03"
        fresh = self.root.parent / "fresh"
        shutil.copytree(self.root, fresh)
        renderer.render_agent_surfaces(fresh)
        paths = {template: destination for _, destination, template in self.registered() if template in assets}
        # Previous prompt copies used localized public shortcut names, but
        # v1.51.0 installed the plan template with Change ID and Change Status.
        for name, previous in assets.items():
            (self.install / name).write_bytes(previous.encode())
            local = (previous.replace("{{generated_at}}", fixed_date) if name == "plan-template.md"
                     else renderer.materialize_baseline_template(name.rsplit("/", 1)[-1], previous, fixed_date))
            local = re.sub(r"(?m)^(Last verified: )\d{4}-\d{2}-\d{2}", r"\g<1>" + fixed_date, local)
            self.put(paths[name], local)
        renderer.render_agent_surfaces(self.root)
        before = {path: (self.root / path).read_bytes() for path in paths.values()}
        self.assertIn(b"Change ID:", before[paths["plan-template.md"]])
        self.assertIn(b"Change Status:", before[paths["plan-template.md"]])
        findings = renderer.lifecycle_baseline_drift(self.root, incoming)
        findings = [row for row in findings if row["file"] in before]
        self.assertEqual(self.states(findings), dict.fromkeys(before, "upstream_changed_local_matches_previous"))
        for name, content in incoming.items():
            (self.install / name).write_bytes(content.encode())

        def phase_one():
            home = self.root.parent / "home"
            home.mkdir(exist_ok=True)
            env = {**os.environ, "HOME": str(home), "USERPROFILE": str(home), "CODEX_HOME": str(home / "codex"),
                   "CLAUDE_CONFIG_DIR": str(home / "claude"), "WAVEFOUNDRY_MANAGED_SETTINGS_PATH": str(home / "managed")}
            result = subprocess.run([sys.executable, "-B", str(SCRIPTS / "render_platform_surfaces.py"),
                                     "--repo-root", str(self.root), "--platform", "codex", "--include-permissions",
                                     "--manifest", str(self.root.parent / "manifest.json")], env=env,
                                    capture_output=True, text=True, timeout=60)
            self.assertEqual(result.returncode, 0, result.stderr)

        phase_one()
        self.assertEqual({path: (self.root / path).read_bytes() for path in before}, before)
        self.save_comparison(findings)
        phase_one()
        self.assertEqual(self.states(upgrade._lifecycle_baseline_findings(self.root)), dict.fromkeys(before, "replaced"))
        for name, path in paths.items():
            result = (self.root / path).read_bytes()
            expected = (fresh / path).read_bytes()
            expected = re.sub(rb"(?m)^(Last verified: )\d{4}-\d{2}-\d{2}", rb"\g<1>" + fixed_date.encode(), expected)
            self.assertEqual(result, expected, path)
            if "close-wave" in name or "memory-review" in name:
                self.assertIn(b"check_note", result)
            if "close-wave" in name or "implement-wave" in name:
                self.assertIn(renderer.REVIEW_POLICY_SURFACE_MARKER_BEGIN.encode(), result)
            if name != "plan-template.md":
                self.assertNotIn(b"wf_close_change", result)
                self.assertNotIn(b"wf_get_change", result)
        captured = renderer.lifecycle_baseline_drift(self.root, incoming)
        self.save_comparison(captured)
        mtimes = {path: (self.root / path).stat().st_mtime_ns for path in before}
        phase_one()
        self.assertEqual({path: (self.root / path).stat().st_mtime_ns for path in before}, mtimes)
        self.assertNotIn("replaced", self.states(upgrade._lifecycle_baseline_findings(self.root)).values())

    def registered(self):
        with renderer._registered_upgrade_baselines(self.root) as paths:
            return paths

    def save_comparison(self, rows):
        upgrade_lib.write_upgrade_lock(self.root, from_version="1.51.0", to_version="1.52.0", zip_path=self.pack)
        self.assertTrue(upgrade_lib.update_upgrade_lock(self.root, lifecycle_baseline_drift=rows))

    def test_edited_unknown_late_changed_and_linked_paths_keep_bytes_and_findings(self):
        incoming = self.fixture()
        findings = renderer.lifecycle_baseline_drift(self.root, incoming)
        self.save_comparison(findings)
        for template, text in incoming.items():
            self.put(".wavefoundry/framework/install/" + template, text)
        self.put(CREATE, "Changed since preview\r\n")
        before = {row["file"]: (self.root / row["file"]).read_bytes() for row in findings}
        self.assertFalse(renderer.replace_upgrade_baselines(self.root)[0])
        self.assertEqual(upgrade._lifecycle_baseline_findings(self.root), findings)
        self.assertEqual({path: (self.root / path).read_bytes() for path in before}, before)
        path = self.root / CREATE
        target = self.put("another.prompt.md", "# " + renderer.vocabulary_profile.shortcut_title("create-wave")
                          + "\r\nA\r\nLast verified: 2024-01-02\r\n")
        previous = target.read_bytes()
        path.unlink()
        try:
            path.symlink_to(target)
        except OSError as exc:
            self.skipTest(str(exc))
        self.assertFalse(renderer.replace_upgrade_baselines(self.root)[0])
        self.assertTrue(path.is_symlink())
        self.assertEqual(target.read_bytes(), previous)
        self.assertEqual(upgrade._lifecycle_baseline_findings(self.root), findings)

    def test_edited_prompt_preserves_generated_region_too(self):
        for part in ("install", "seeds"):
            shutil.copytree(SCRIPTS.parent / part, self.install.parent / part)
        renderer.render_agent_surfaces(self.root)
        template = "lifecycle-prompts/implement-wave.prompt.md"
        path = self.root / IMPLEMENT
        original = path.read_bytes().replace(renderer.REVIEW_POLICY_SURFACE_MARKER_BEGIN.encode(),
                                             renderer.REVIEW_POLICY_SURFACE_MARKER_BEGIN.encode() + b"\nStale generated line.")
        original += b"Local operator decision.\n"
        path.write_bytes(original)
        incoming = {template: (self.install / template).read_text() + "\nNew requirement.\n"}
        findings = renderer.lifecycle_baseline_drift(self.root, incoming)
        self.save_comparison(findings)
        (self.install / template).write_bytes(incoming[template].encode())
        renderer.render_agent_surfaces(self.root, upgrade_baselines=True)
        self.assertEqual(path.read_bytes(), original)
        self.assertEqual(self.states(upgrade._lifecycle_baseline_findings(self.root))[IMPLEMENT],
                         "upstream_changed_local_differs_from_previous")

    def _interrupted_upgrade(self):
        for part in ("install", "seeds"):
            shutil.copytree(SCRIPTS.parent / part, self.install.parent / part)
        self.put("docs/prompts/prompt-surface-manifest.json", json.dumps({"prompt_names": {
            key: renderer.vocabulary_profile.prompt_slug(key) for key in renderer.vocabulary_profile.DEFAULT_PROMPT_NAMES
        }}))
        renderer.render_agent_surfaces(self.root)
        template = "lifecycle-prompts/implement-wave.prompt.md"
        prompt = self.root / IMPLEMENT
        before = prompt.read_bytes()
        incoming = (self.install / template).read_text() + "\nIncoming baseline change.\n"
        capture = renderer.lifecycle_baseline_drift(self.root, {template: incoming})
        self.save_comparison(capture)
        (self.install / template).write_bytes(incoming.encode())

        # A denied intent checkpoint must leave the old file intact.
        with patch.object(upgrade_lib, "update_upgrade_lock", return_value=False):
            with self.assertRaisesRegex(RuntimeError, "could not record"):
                renderer.render_agent_surfaces(self.root, upgrade_baselines=True)
        self.assertEqual(prompt.read_bytes(), before)
        update = upgrade_lib.update_upgrade_lock

        def stop_after_publish(root, **fields):
            if prompt.read_bytes() != before:
                return False
            return update(root, **fields)

        with patch.object(upgrade_lib, "update_upgrade_lock", side_effect=stop_after_publish):
            with self.assertRaisesRegex(RuntimeError, "could not record"):
                renderer.render_agent_surfaces(self.root, upgrade_baselines=True)
        self.assertIn(b"Incoming baseline change.", prompt.read_bytes())
        self.assertNotIn(renderer.REVIEW_POLICY_SURFACE_MARKER_BEGIN.encode(), prompt.read_bytes())
        return prompt

    def test_retry_finishes_recording_and_rendering_after_publish(self):
        prompt = self._interrupted_upgrade()
        renderer.render_agent_surfaces(self.root, upgrade_baselines=True)
        self.assertIn(renderer.REVIEW_POLICY_SURFACE_MARKER_BEGIN.encode(), prompt.read_bytes())
        row = next(row for row in upgrade._lifecycle_baseline_findings(self.root) if row["file"] == IMPLEMENT)
        self.assertTrue(row["detail"].startswith("replaced:"))
        self.assertNotIn("pending_replacement_sha256", row)

    def test_retry_preserves_edit_after_incomplete_receipt(self):
        prompt = self._interrupted_upgrade()
        # Even an edit ignored by the semantic baseline comparison must
        # invalidate the exact-byte publication receipt.
        data = re.sub(rb"(?m)^Last verified: .*", b"Last verified: 2000-01-01", prompt.read_bytes())
        self.assertNotEqual(data, prompt.read_bytes())
        prompt.write_bytes(data)
        renderer.render_agent_surfaces(self.root, upgrade_baselines=True)
        self.assertEqual(prompt.read_bytes(), data)
        self.assertEqual(self.states(upgrade._lifecycle_baseline_findings(self.root))[IMPLEMENT],
                         "upstream_changed_local_matches_previous")

    def test_phase_one_keeps_crlf_for_new_template_lines(self):
        incoming = self.fixture()
        findings = renderer.lifecycle_baseline_drift(self.root, incoming)
        self.save_comparison(findings)
        for name, source in incoming.items():
            self.put(".wavefoundry/framework/install/" + name, source)
        written, _ = renderer.replace_upgrade_baselines(self.root)
        self.assertEqual(written, [CREATE])
        expected = "# " + renderer.vocabulary_profile.shortcut_title("create-wave") + "\r\nB\r\nLast verified: 2024-01-02\r\n"
        self.assertEqual((self.root / CREATE).read_bytes(), expected.encode())

    def test_installing_upgrade_names_edited_memory_and_close_baselines(self):
        incoming = {}
        for key in ("memory-review", "close-wave"):
            template = "lifecycle-prompts/" + key + ".prompt.md"
            self.put(".wavefoundry/framework/install/" + template, "Previous\n")
            self.put(renderer.vocabulary_profile.prompt_doc(key) if key == "close-wave" else "docs/prompts/memory-review.prompt.md",
                     "Local edit\n")
            incoming[template] = "Incoming keep rule\n"
        self.make_pack(incoming)
        with contextlib.redirect_stdout(io.StringIO()):
            rows = extensions.lifecycle_baseline_report(self.ctx(True))
        self.assertEqual(len(rows), 2)
        self.assertEqual({row["action"] for row in rows},
                         {f"merge: Keep the local copy and merge .wavefoundry/framework/install/{template} by hand."
                          for template in incoming})

    def test_upgrade_guidance_names_automatic_replacement_and_agent_merge(self):
        from upstream_fixture_support import source_carriers
        root = SCRIPTS.parents[2]
        paths = [".wavefoundry/framework/seeds/160-upgrade-wavefoundry.prompt.md", "docs/prompts/upgrade-wavefoundry.prompt.md"]
        for path in source_carriers(self, paths, root=root):
            section = (root / path).read_text().split("## Lifecycle baseline drift report\n", 1)[1].split("\n## ", 1)[0]
            self.assertIn("rechecks its digest and replaces it", section)
            self.assertIn("incoming template to use when merging a local edit", section)
            self.assertNotIn("The report leaves the files and exit status unchanged", section)


if __name__ == "__main__":
    unittest.main()
