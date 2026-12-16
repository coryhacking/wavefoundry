"""Upgrade safety and full-render coverage for the Investigator rename."""

import hashlib
from pathlib import Path
import subprocess
import sys
import zipfile
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import investigator_migration as migration
import render_agent_surfaces as renderer
import upgrade_extensions as extension
import upgrade_wavefoundry as upgrade

ROLE = "docs/agents/guru.md"
TARGET = "docs/agents/investigator.md"
CLAUDE = ".claude/agents/guru.md"
CURSOR = ".cursor/rules/auto-guru.mdc"
SKILLS = [f".{host}/skills/wf-guru/SKILL.md" for host in ("claude", "agents", "codex")]
FILES = {
    ROLE: (b"# Guru\nRole: guru\nLast verified: 2026-11-30\nShortcut: **`Guru`**\n"
           b"Operators do not need to say **Guru**. (auto-Guru)\n"),
    CLAUDE: b"---\nname: guru\ndescription: Except Plan spec\ntools: Read, ToolSearch\n---\n",
    CURSOR: b"# Auto-Guru\nExcept **Plan spec**, **Implement wave**, **Close wave**.\n",
    **{skill: b"---\nname: wf-guru\n---\nRead docs/agents/guru.md\n" for skill in SKILLS},
}


class InvestigatorMigrationTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        for rel, data in FILES.items():
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        # Stand in for historical whole files without shipping copies of the old roles.
        self.enterContext(patch.dict(migration._SHIPPED, {
            rel: {hashlib.sha256(data).hexdigest()} for rel, data in FILES.items()
        }))

    def snapshot(self):
        return {
            path: path.readlink() if path.is_symlink() else path.read_bytes() if path.is_file() else None
            for path in self.root.rglob("*")
        }

    def assert_blocked(self, rel):
        before = self.snapshot()
        with self.assertRaises(RuntimeError) as error:
            migration.migrate_investigator(self.root)
        self.assertIn(rel, str(error.exception))
        self.assertIn("rerun", str(error.exception))
        self.assertEqual(before, self.snapshot())

    def custom_role(self):
        return (
            b"# Guru\n\nOwner: GuruTeam\nStatus: active\nRole: guru\nCategory: specialist\n"
            b"Last verified: 2026-12-15\n\nShortcut: **`Guru`** | MCP tool: **`code_ask`**\n"
            b"\n## Purpose\n\nWhen asked a question, Guru:\n"
            b"Contract index: docs/contracts/GuruService.md and docs/contracts/guru-service.md\n"
            b"~~~md\nWhen asked a question, Guru:\n~~~\n"
            b"```\nShortcut: **`Guru`**\n```\n"
            b"## Project notes\nWhen asked a question, Guru:\n"
        ).replace(b"\n", b"\r\n")

    def test_edited_role_preview_publication_and_repeat(self):
        role = self.custom_role()
        (self.root / ROLE).write_bytes(role)
        before = self.snapshot()
        self.assertTrue(upgrade._check_investigator_upgrade(self.root))
        self.assertEqual(before, self.snapshot())
        renderer.render_agent_surfaces(self.root, upgrade_baselines=True)
        self.assertFalse((self.root / ROLE).exists())
        expected = (role.replace(b"# Guru", b"# Investigator", 1)
                    .replace(b"Role: guru", b"Role: investigator", 1)
                    .replace(b"**`Guru`**", b"**`Investigate`**", 1)
                    .replace(b"question, Guru:", b"question, Investigator:", 1))
        actual = (self.root / TARGET).read_bytes()
        self.assertEqual(actual.partition(b"\r\n<!-- wave:executable-review-evidence begin")[0], expected)
        stable = self.snapshot()
        renderer.render_agent_surfaces(self.root, upgrade_baselines=True)
        self.assertEqual(stable, self.snapshot())

    def test_upgrade_refuses_before_mutation(self):
        role = self.custom_role()
        (self.root / ROLE).write_bytes(role)
        for rel, data in (
            (ROLE, role + b"## Purpose\n"),
            (ROLE, role.replace(b"2026-12-15", b"2026-02-31")),
            (ROLE, role.replace(b"Role: guru", b"Role: other")),
            (ROLE, role.replace(b"## Purpose", b"## Other")),
            (ROLE, role.replace(b"## Purpose", b"## Purpose\nWhen asked a question, Guru:")),
            (ROLE, role + b"\x00"),
            (ROLE, role + b"\xff"),
            (SKILLS[0], b"custom skill"),
            (TARGET, b"custom role"),
        ):
            with self.subTest(path=rel, data=data[:80]):
                path = self.root / rel
                original = path.read_bytes() if path.exists() else None
                path.write_bytes(data)
                before = self.snapshot()
                with patch.object(upgrade, "_err") as report:
                    self.assertEqual(upgrade.phase_dry_run(self.root), 3)
                    with self.assertRaises(SystemExit) as refusal:
                        upgrade.phase_preflight(self.root, yes=True)
                    self.assertEqual(refusal.exception.code, 3)
                    self.assertEqual(report.call_count, 2)
                    for call in report.call_args_list:
                        self.assertIn(rel, call.args[0])
                        self.assertIn("rerun", call.args[0])
                self.assertEqual(before, self.snapshot())
                self.assert_blocked(rel)
                if original is None:
                    path.unlink()
                else:
                    path.write_bytes(original)

    def test_selected_pack_checks_project_again_before_extraction(self):
        # Use the incoming hook alone, as a runner predating Investigator does.
        for rel in FILES:
            if rel != ROLE:
                (self.root / rel).unlink()
        (self.root / ROLE).write_bytes(self.custom_role())
        scripts = Path(__file__).resolve().parents[1]
        pack = self.root / "incoming pack.zip"
        with zipfile.ZipFile(pack, "w", zipfile.ZIP_DEFLATED) as archive:
            for path in scripts.rglob("*.py"):
                relative = path.relative_to(scripts)
                if not {"tests", "benchmarks"}.intersection(relative.parts):
                    archive.write(path, ".wavefoundry/framework/scripts/" + relative.as_posix())
        ctx = upgrade.UpgradeContext(self.root, "1.59.0", "1.60.0", pack, True, dry_run=True)
        self.assertIsNone(extension._investigator_preflight(self.root, pack))
        (self.root / TARGET).write_bytes(b"project role")
        before = self.snapshot()
        ctx.dry_run = False
        with patch.object(extension, "_check_protocol"), self.assertRaisesRegex(RuntimeError, TARGET):
            extension.post_preflight(ctx)
        ctx.dry_run = True
        extension._docs_preflight(ctx)
        self.assertEqual(ctx.docs_preflight["verdict"], "would_be_refused")
        self.assertIn(TARGET, ctx.docs_preflight["findings"][0])
        self.assertEqual(before, self.snapshot())

    def test_legacy_preview_reports_checker_failure_and_keeps_lint_findings(self):
        scripts = self.root / ".wavefoundry/framework/scripts"
        scripts.mkdir(parents=True)
        (scripts / "docs_lint.py").touch()
        ctx = upgrade.UpgradeContext(self.root, "1.59.0", "1.60.0", self.root / "pack.zip", True, dry_run=True)
        for failure in (subprocess.TimeoutExpired("check", 2),
                        subprocess.CompletedProcess([], 0, stdout="not JSON"),
                        subprocess.CompletedProcess([], 0, stdout='{"checked":false}'),
                        subprocess.CompletedProcess([], 1, stdout="")):
            layout = subprocess.CompletedProcess([], 0, stdout='{"roots":[]}')
            lint = subprocess.CompletedProcess([], 1, stdout="ERROR: docs/example.md: broken", stderr="")
            with self.subTest(failure=failure), patch.object(
                extension, "_preflight_child", side_effect=[failure, layout, lint]
            ), patch.object(extension, "_preflight_error_path", return_value="docs/example.md"), patch.object(
                extension, "_preflight_member_status", return_value="live"
            ):
                extension._docs_preflight(ctx)
                self.assertEqual(ctx.docs_preflight["verdict"], "would_be_refused")
                self.assertEqual(ctx.docs_preflight["blocking"], 2)
                self.assertIn("Investigator check failed", ctx.docs_preflight["findings"][0])
                self.assertIn("broken", ctx.docs_preflight["findings"][1])

    def test_full_render_retires_and_recreates_once(self):
        role = FILES[ROLE].replace(b"2026-11-30", b"2024-02-29").replace(b"\n", b"\r\n")
        (self.root / ROLE).write_bytes(role)
        written = renderer.render_agent_surfaces(self.root)
        for old in FILES:
            self.assertIn(old, written)
            self.assertFalse((self.root / old).exists())
        for skill in SKILLS:
            self.assertFalse((self.root / skill).parent.exists())
        for rel in [TARGET, ".claude/agents/investigator.md", ".cursor/rules/auto-investigate.mdc",
                    *(s.replace("wf-guru", "wf-investigate") for s in SKILLS)]:
            self.assertIn(rel, written)
            self.assertNotIn(b"guru", (self.root / rel).read_bytes().lower())
        result = (self.root / TARGET).read_bytes()
        self.assertIn(b"# Investigator\r\nRole: investigator\r\nLast verified: 2024-02-29\r\n", result)
        self.assertIn(b"Shortcut: **`Investigate`**", result)
        self.assertIn(b"say **Investigate**. (auto-Investigate)", result)
        agent = self.root / ".claude/agents/investigator.md"
        before = agent.stat()
        self.assertEqual([], renderer.render_agent_surfaces(self.root))
        after = agent.stat()
        self.assertEqual((before.st_ino, before.st_mtime_ns), (after.st_ino, after.st_mtime_ns))

    def test_unmarked_guidance_and_pre_namespace_skill_stop_publication(self):
        for rel, body in (
            ("CLAUDE.md", "# Project\n## Code and documentation questions (auto-Guru)\nKeep my rules"),
            (migration.LEGACY_CODEX, "custom skill instructions"),
        ):
            with self.subTest(path=rel):
                path = self.root / rel
                path.parent.mkdir(exist_ok=True, parents=True)
                path.write_text(body, encoding="utf-8")
                before = self.snapshot()
                with self.assertRaisesRegex(RuntimeError, "rerun"):
                    renderer.render_agent_surfaces(self.root, upgrade_baselines=True)
                if rel == migration.LEGACY_CODEX:
                    with self.assertRaisesRegex(RuntimeError, "rerun"):
                        renderer.render_skills(self.root)
                self.assertEqual(before, self.snapshot())
                path.unlink()

    def test_manual_recovery_keeps_project_guidance_outside_generated_rule(self):
        destination = self.root / ".cursor/rules/auto-investigate.mdc"
        destination.write_bytes(b"local rule")
        self.assert_blocked(".cursor/rules/auto-investigate.mdc")
        guidance = self.root / "AGENTS.md"
        guidance.write_bytes(destination.read_bytes())
        destination.unlink()
        renderer.render_agent_surfaces(self.root, upgrade_baselines=True)
        self.assertEqual([], renderer.render_agent_surfaces(self.root))
        self.assertEqual(b"local rule", guidance.read_bytes())

    def test_local_routing_guidance_outside_markers_blocks_migration(self):
        for rel in ("CLAUDE.md", ".cursor/rules/project-context.mdc", ".junie/guidelines.md",
                    ".github/copilot-instructions.md", "WARP.md"):
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            for line in ("- Code and documentation Q&A: LOCAL offline only",
                         "## Code and documentation questions (auto-Investigate)\nLOCAL offline only"):
                with self.subTest(rel=rel, line=line):
                    path.write_text(f"{renderer.MARKER_BEGIN}\nmanaged\n{renderer.MARKER_END}\n{line}\n",
                                    encoding="utf-8")
                    before = self.snapshot()
                    with self.assertRaisesRegex(RuntimeError, "rerun"):
                        renderer.render_agent_surfaces(self.root)
                    self.assertEqual(before, self.snapshot())
                    path.unlink()

    def test_only_newly_empty_skill_directories_are_removed(self):
        extra = (self.root / SKILLS[0]).with_name("notes.md")
        extra.write_bytes(b"project")
        (self.root / SKILLS[1]).unlink()
        written = migration.migrate_investigator(self.root)
        self.assertEqual(extra.read_bytes(), b"project")
        self.assertTrue((self.root / SKILLS[1]).parent.is_dir())
        self.assertFalse((self.root / SKILLS[2]).parent.exists())
        self.assertIn(str(Path(SKILLS[2]).parent.as_posix()), written)

    def test_custom_content_blocks_all_writes(self):
        for rel, old, new in [
            (CLAUDE, b"Read", b"Read, Write"),
            (CLAUDE, b"Plan spec", b"Local plan"),
            (CURSOR, b"Implement wave", b"Custom shortcut"),
            (ROLE, b"2026-11-30", b"2026-02-31"),
            (ROLE, b"2026-11-30", b"2026-01-01 extra"),
            (SKILLS[-1], b"Read", b"Also read"),
            (ROLE, b"# Guru", b"# Guru\n# Guru"),
        ]:
            with self.subTest(rel=rel, new=new):
                (self.root / rel).write_bytes(FILES[rel].replace(old, new))
                self.assert_blocked(rel)
                (self.root / rel).write_bytes(FILES[rel])

    def test_conflicting_role_or_duplicate_native_destination(self):
        for rel in (TARGET, *migration._NATIVE.values()):
            with self.subTest(rel=rel):
                path = self.root / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"project")
                self.assert_blocked(rel)
                path.unlink()

    def test_full_render_refuses_custom_skill_before_publication(self):
        (self.root / SKILLS[-1]).write_bytes(b"custom")
        before = self.snapshot()
        with self.assertRaises(RuntimeError):
            renderer.render_agent_surfaces(self.root)
        self.assertEqual(before, self.snapshot())

    def test_linked_files_and_parent_are_refused(self):
        try:
            (self.root / TARGET).symlink_to("absent")
        except OSError as exc:
            self.skipTest(str(exc))
        self.assert_blocked(TARGET)
        (self.root / TARGET).unlink()
        role = self.root / ROLE
        role.rename(self.root / "original")
        role.symlink_to(self.root / "original")
        self.assert_blocked(ROLE)
        role.unlink()
        (self.root / "original").rename(role)
        folder = (self.root / SKILLS[-1]).parent
        folder.rename(self.root / "other")
        folder.symlink_to(self.root / "other", target_is_directory=True)
        self.assert_blocked(SKILLS[-1])

    def test_retry_after_publish_before_role_unlink(self):
        remove = renderer._remove_judged_entry

        def interrupt(root, parts, name, *args, **kwargs):
            if (*parts, name) == Path(ROLE).parts:
                raise InterruptedError()
            return remove(root, parts, name, *args, **kwargs)

        with patch.object(renderer, "_remove_judged_entry", interrupt):
            with self.assertRaises(RuntimeError):
                migration.migrate_investigator(self.root)
        published = (self.root / TARGET).read_bytes()
        self.assertEqual([ROLE], migration.migrate_investigator(self.root))
        self.assertEqual(published, (self.root / TARGET).read_bytes())
        self.assertEqual([], migration.migrate_investigator(self.root))
