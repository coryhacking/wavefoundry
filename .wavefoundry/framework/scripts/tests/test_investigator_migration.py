"""Upgrade safety and full-render coverage for the Investigator rename."""

import hashlib
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import investigator_migration as migration
import render_agent_surfaces as renderer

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
