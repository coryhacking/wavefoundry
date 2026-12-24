"""Upgrade safety and full-render coverage for the Investigator rename."""

import hashlib
import json
import os
from pathlib import Path
import shutil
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
import vocabulary_profile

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


def _snapshot(root):
    return {
        path: path.readlink() if path.is_symlink() else path.read_bytes() if path.is_file() else None
        for path in root.rglob("*")
    }


class HistoricalGuruTests(unittest.TestCase):
    """Full render at 5852e869 with docs/agents/guru.md and four host directories.

    The fixture stores the one varying line per file for each original render.
    Use tests/record_layout_support.apply_profile on separate scripts copies
    for second and prompt-names. The custom overrides are below.
    """

    def project(self, profile):
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        fixture = Path(__file__).parent / "fixtures/guru-5852e869.fixture"
        files = json.loads(fixture.read_text(encoding="utf-8"))
        # Claude and shared skills were byte-identical in each capture.
        files[SKILLS[0]] = files[SKILLS[1]]
        for rel, parts in files.items():
            path = root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes("".join([
                *parts["before"], parts["shortcut_line"][profile], *parts["after"]
            ]).encode())
        (root / ROLE).parent.mkdir(parents=True)
        (root / ROLE).write_bytes(
            b"# Guru\n\nOwner: Engineering\nStatus: active\nRole: guru\nCategory: specialist\n"
            b"Last verified: 2026-11-30\n\nShortcut: **`Guru`** | MCP tool: **`code_ask`**\n"
            b"\n## Project notes\n\nKeep GuruService intact.\n"
        )
        return root

    def check_render(self, root):
        before = _snapshot(root)
        preview = renderer.check_investigator_surfaces(root)
        self.assertEqual(before, _snapshot(root))
        self.assertCountEqual(preview, FILES)
        written = renderer.render_agent_surfaces(root, upgrade_baselines=True)
        for rel in preview:
            self.assertIn(rel, written)
            self.assertFalse((root / rel).exists())
        for rel in [".claude/agents/investigator.md", ".cursor/rules/auto-investigate.mdc",
                    *(s.replace("wf-guru", "wf-investigate") for s in SKILLS)]:
            self.assertIn(rel, written)
            self.assertIn(b"docs/agents/investigator.md", (root / rel).read_bytes())
        role = (root / TARGET).read_bytes()
        self.assertIn(b"Role: investigator\n", role)
        self.assertIn(b"## Project notes\n\nKeep GuruService intact.\n", role)
        stable = _snapshot(root)
        self.assertEqual([], renderer.check_investigator_surfaces(root))
        self.assertEqual([], renderer.render_agent_surfaces(root, upgrade_baselines=True))
        self.assertEqual(stable, _snapshot(root))

    def test_pre_rename_profiles(self):
        for profile in ("stock", "second", "prompt-names"):
            with self.subTest(profile=profile):
                self.check_render(self.project(profile))

    def check_refusal(self, root, rel):
        before = _snapshot(root)
        for caller in (renderer.check_investigator_surfaces,
                       lambda path: renderer.render_agent_surfaces(path, upgrade_baselines=True)):
            with self.assertRaises(RuntimeError) as error:
                caller(root)
            self.assertIn(rel, str(error.exception))
            self.assertIn("rerun", str(error.exception))
            self.assertEqual(before, _snapshot(root))

    def test_only_recognized_shortcuts(self):
        root = self.project("custom")
        self.check_refusal(root, CLAUDE)
        overrides = {key: {"slug": "my-" + key, "shortcut": "My " + key}
                     for key in ("plan-change", "implement-wave", "close-wave", "prepare-wave")}
        with patch.multiple(vocabulary_profile, PROMPT_NAME_OVERRIDES=overrides,
                            PROMPT_NAMES=vocabulary_profile.derive_prompt_names(overrides)):
            self.check_render(root)

    def test_repository_planning_name_in_preview_and_apply(self):
        # The second profile can retain a registered project planning name.
        root = self.project("manifest")
        manifest = root / "docs/prompts/prompt-surface-manifest.json"
        manifest.parent.mkdir()
        manifest.write_text(json.dumps({
            "prompt_names": {"plan-change": "plan-rollout"},
            "public_prompt_surface": [
                {"doc": "docs/prompts/plan-rollout.prompt.md", "shortcut": "Plan rollout"},
            ],
        }), encoding="utf-8")
        with patch.multiple(vocabulary_profile, ITEM_NAME="Wave", CONTAINER_NAME="Set",
                            PROMPT_NAME_OVERRIDES={}):
            self.check_render(root)

    def test_one_edited_line_blocks_every_write(self):
        for rel, old, new in [
            (CLAUDE, b"tools: Read", b"tools: Write, Read"),
            (CURSOR, b"Plan task", b"Plan local task"),
            (SKILLS[0], b"Implement parcel", b"Implement wave"),
            (SKILLS[1], b"## Trigger", b"## Local trigger"),
            (SKILLS[2], b"## Instructions", b"## Local instructions"),
        ]:
            with self.subTest(rel=rel):
                root = self.project("prompt-names")
                path = root / rel
                data = path.read_bytes()
                self.assertIn(old, data)
                path.write_bytes(data.replace(old, new, 1))
                self.check_refusal(root, rel)

    def test_conflicting_destination(self):
        root = self.project("second")
        rel = ".cursor/rules/auto-investigate.mdc"
        (root / rel).write_bytes(b"local rule")
        self.check_refusal(root, rel)

    def test_linked_native_source(self):
        root = self.project("second")
        path = root / SKILLS[-1]
        path.rename(root / "outside-skill")
        try:
            path.symlink_to(root / "outside-skill")
        except OSError as exc:
            self.skipTest(str(exc))
        self.check_refusal(root, SKILLS[-1])


class HistoricalPointerTests(unittest.TestCase):
    # v1.9.8 wrote this same bullet between the delimiters on both hosts.
    bullet = (
        "- Code and documentation Q&A: follow **Codebase and documentation questions (auto-Guru)** "
        "in `AGENTS.md` and `docs/agents/guru.md`; use Wavefoundry MCP (`code_ask`, `docs_search`) "
        "when attached; do not answer from memory alone."
    )
    hosts = ("WARP.md", ".github/copilot-instructions.md")

    def check_upgrade(self, namespace, body):
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        begin = f"<!-- {namespace}:auto-guru begin — generated by render_agent_surfaces.py; do not edit -->"
        end = f"<!-- {namespace}:auto-guru end -->"
        for rel in self.hosts:
            path = root / rel
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(f"Before\r\n{begin}\r\n{body}\r\n{end}\r\n{end}\r\nAfter".encode())
        before = _snapshot(root)
        renderer.preflight_investigator(root)
        renderer.check_investigator_surfaces(root)
        self.assertEqual(before, _snapshot(root))
        written = renderer.render_agent_surfaces(root, upgrade_baselines=True)
        expected = (f"Before\r\n{renderer.MARKER_BEGIN}\r\n{renderer.AUTO_INVESTIGATOR_BULLET}"
                    f"\r\n{renderer.MARKER_END}\r\nAfter")
        for rel in self.hosts:
            self.assertIn(rel, written)
            self.assertEqual(expected.encode(), (root / rel).read_bytes())
        stable = _snapshot(root)
        self.assertEqual([], renderer.render_agent_surfaces(root, upgrade_baselines=True))
        self.assertEqual(stable, _snapshot(root))

    def test_duplicate_end_upgrade(self):
        for namespace in ("waveframework", "wave"):
            with self.subTest(namespace=namespace):
                self.check_upgrade(namespace, self.bullet)

    def test_rebranded_upgrade(self):
        with patch.multiple(
            renderer,
            MARKER_BEGIN=renderer.MARKER_BEGIN.replace("wave:", "waveforge:"),
            MARKER_END=renderer.MARKER_END.replace("wave:", "waveforge:"),
            AUTO_INVESTIGATOR_BULLET=renderer.AUTO_INVESTIGATOR_BULLET.replace("Wavefoundry", "Waveforge"),
        ):
            for namespace in ("waveframework", "wave", "waveforge"):
                with self.subTest(namespace=namespace):
                    self.check_upgrade(namespace, self.bullet.replace("Wavefoundry", "Waveforge"))

    def test_ambiguous_pointers_refuse_before_writes(self):
        begin = "<!-- wave:auto-guru begin — generated by render_agent_surfaces.py; do not edit -->"
        end = "<!-- wave:auto-guru end -->"
        block = f"{begin}\n{self.bullet}\n{end}\n{end}"
        for rel, content in (
            (self.hosts[0], "```md\n" + block + "\n```"),
            (self.hosts[1], "~~~\n" + block + "\n~~~"),
            (self.hosts[1], "~~~\n" + block),
            (self.hosts[0], "\ufeff~~~md\n" + block + "\n~~~"),
            (self.hosts[1], "\ufeff```\n" + block + "\n```"),
            (self.hosts[1], "    <!--\n\n~~~\n" + block + "\n~~~"),
            (self.hosts[0], "~~~\n" + block.rsplit("\n", 1)[0] + "\n~~~"),
            (self.hosts[1], "```\n" + block.rsplit("\n", 1)[0] + "\n```"),
            (self.hosts[0], block + "\n" + end),
            (self.hosts[1], block.replace(self.bullet, "local rule")),
            (self.hosts[0], block.replace(end + "\n", end + "\nlocal rule\n")),
            (self.hosts[1], end + "\n" + end),
            (self.hosts[0], begin + "\n" + block),
            (self.hosts[1], "<!-- wave:auto-guru begin -->\n" + block),
            (self.hosts[1], "Example " + block),
            (self.hosts[0], block + " local rule"),
            (self.hosts[1], block.replace(end, renderer.MARKER_END)),
            (self.hosts[0], block.replace(end, end.replace("wave:", "waveframework:"), 1)),
            (self.hosts[1], block.replace("auto-guru", "auto-investigate")),
            (".junie/guidelines.md", block),
        ):
            with self.subTest(rel=rel, content=content), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp).resolve()
                path = root / rel
                path.parent.mkdir(exist_ok=True)
                path.write_bytes(content.encode())
                before = _snapshot(root)
                for call in (renderer.preflight_investigator, renderer.check_investigator_surfaces,
                             lambda root: renderer.render_agent_surfaces(root, upgrade_baselines=True)):
                    with self.assertRaisesRegex(RuntimeError, "Ambiguous routing guidance"):
                        call(root)
                    self.assertEqual(before, _snapshot(root))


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
        return _snapshot(self.root)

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

    def test_no_stock_prose_and_reordered_header(self):
        role = (
            "# Guru\n\nRole :   guru\nOwner: Guru Team\n\nCategory: specialist\n"
            "Last verified: 2026-12-15\nStatus: active\nShortcut: **`Guru`**  | MCP tool: **`code_ask`**\n\n"
            "## Project notes\nConsultez docs/contracts/GuruService.md. Guru is a product.\n"
            "~~~md\nRole: guru\nUse wf-guru\n~~~\n> Role: guru\n<!--\n# Guru\n-->\n"
            "Use wf-guru to inspect logs.\n"
        ).replace("\n", "\r\n").encode()
        expected = (role.replace(b"# Guru", b"# Investigator", 1)
                    .replace(b"Role :   guru", b"Role: investigator", 1)
                    .replace(b"`Guru`", b"`Investigate`", 1))
        (self.root / ROLE).write_bytes(role)
        before = self.snapshot()
        notices = []
        self.assertIn(ROLE, renderer.check_investigator_surfaces(self.root, notices=notices))
        self.assertEqual(before, self.snapshot())
        self.assertIn("preserv", notices[0].lower())
        self.assertEqual(notices[-1], "Review possible live references at " + TARGET + ":21")
        self.assertNotIn("logs", str(notices))
        migration.migrate_investigator(self.root)
        self.assertEqual(expected, (self.root / TARGET).read_bytes())
        self.assertFalse((self.root / ROLE).exists())
        renderer.render_agent_surfaces(self.root)
        from wave_lint_lib.wave_validators import _check_agent_role_metadata
        self.assertEqual(_check_agent_role_metadata(self.root, only={self.root / TARGET}), [])

    def test_renamed_section_preserves_unrecognized_lines(self):
        role = self.custom_role().replace(b"## Purpose", b"## Other")
        self.assertEqual(migration._custom_role(role).count(b"question, Guru:"), 3)

    def test_host_presentation_only_changes(self):
        for rel in migration._NATIVE:
            (self.root / rel).write_bytes(FILES[rel].replace(b"\n", b"\r\n") + b" \t\r\n\r\n")
        folder = self.root / migration.LEGACY_CODEX
        folder.parent.mkdir(parents=True, exist_ok=True)
        folder.write_bytes(b"old skill\n\n")
        with patch.dict(migration._SHIPPED, {
            migration.LEGACY_CODEX: {hashlib.sha256(b"old skill\n").hexdigest()}
        }):
            self.assertEqual(migration.legacy_codex_bytes(self.root), folder.read_bytes())
            folder.write_bytes(b"old skill\nlocal rules\n")
            self.assert_blocked(migration.LEGACY_CODEX)
            folder.unlink()
        renderer.render_agent_surfaces(self.root, upgrade_baselines=True)
        for old, new in migration._NATIVE.items():
            self.assertFalse((self.root / old).exists())
            self.assertTrue((self.root / new).is_file(), new)
        agent = self.root / migration._NATIVE[CLAUDE]
        self.assertEqual(next(line for line in agent.read_bytes().splitlines() if line.startswith(b"tools:")),
                         next(line for line in renderer._CLAUDE_INVESTIGATOR_TEMPLATE.encode().splitlines()
                              if line.startswith(b"tools:")))
        before = self.snapshot()
        renderer.render_agent_surfaces(self.root, upgrade_baselines=True)
        self.assertEqual(before, self.snapshot())

    def test_modified_host_fails_before_publication(self):
        for rel in migration._NATIVE:
            with self.subTest(path=rel):
                original = FILES[rel]
                (self.root / rel).write_bytes(original + b"\nmodel: local\n")
                self.assert_blocked(rel)
                (self.root / rel).write_bytes(original)

    def test_private_retry_and_revalidation(self):
        if sys.platform == "win32":
            self.skipTest("POSIX permissions")
        source, dest = self.root / ROLE, self.root / TARGET
        source.chmod(0o600)
        dest.write_bytes(migration._rewrite(FILES[ROLE]))
        dest.chmod(0o600)
        self.assertTrue(upgrade._check_investigator_upgrade(self.root))
        for mode in (0o640, 0o602, 0o700):
            dest.chmod(mode)
            self.assertFalse(upgrade._check_investigator_upgrade(self.root))
            self.assert_blocked(TARGET)
            self.assertEqual(dest.stat().st_mode & 0o777, mode)
        dest.chmod(0o600)
        renderer.render_agent_surfaces(self.root, upgrade_baselines=True)
        first = self.snapshot()
        renderer.render_agent_surfaces(self.root, upgrade_baselines=True)
        self.assertEqual(first, self.snapshot())
        self.assertEqual(dest.stat().st_mode & 0o777, 0o600)

    def test_changed_publication_keeps_original(self):
        write = renderer._write_move_target

        def replace(path, *args, **kwargs):
            result = write(path, *args, **kwargs)
            path.write_bytes(b"changed")
            return result

        with patch.object(renderer, "_write_move_target", replace):
            with self.assertRaisesRegex(RuntimeError, TARGET):
                migration.migrate_investigator(self.root)
        self.assertEqual((self.root / ROLE).read_bytes(), FILES[ROLE])
        self.assertEqual((self.root / TARGET).read_bytes(), b"changed")

    def test_unverified_or_different_protection_refuses_retry(self):
        dest = self.root / TARGET
        dest.write_bytes(migration._rewrite(FILES[ROLE]))
        original = migration._acl
        for result in (b"unexpected ACL", OSError("protection unavailable")):
            def access(path):
                if path != dest:
                    return original(path)
                if isinstance(result, OSError):
                    raise result
                return result

            with patch.object(migration, "_acl", access):
                self.assert_blocked(TARGET)

    def test_owner_mismatch_refuses_retry(self):
        dest = self.root / TARGET
        dest.write_bytes(migration._rewrite(FILES[ROLE]))
        original = migration._protection

        def access(root, rel, info):
            user, group, acl = original(root, rel, info)
            return (user + 1 if rel == TARGET else user, group, acl)

        with patch.object(migration, "_protection", access):
            self.assert_blocked(TARGET)

    def test_source_edit_after_preview_cannot_retire_an_unrelated_file(self):
        self.assertIn(ROLE, renderer.check_investigator_surfaces(self.root))
        (self.root / ROLE).write_bytes(b"# Guru\nRole: owner\n")
        self.assert_blocked(ROLE)

    def test_windows_inheritance_requires_intact_inherited_entries(self):
        import struct
        sid = bytes.fromhex("010100000000000100000000")
        header = struct.pack("<BBHIIII", 1, 0, 0x8004, 20, 32, 0, 44)
        dacl = struct.pack("<BBHHH", 2, 0, 28, 1, 0)
        ace = struct.pack("<BBHI", 0, 0x10, 20, 1) + sid
        prefix = header + sid + sid
        data = prefix + dacl + ace
        migration._check_inherited_acl(data)
        # Both SID starts decode independently, but the second sits inside
        # the first SID's sub-authority array.
        overlap = header[:8] + struct.pack("<I", 28) + header[12:] + sid[:8] + sid + bytes(4)
        unaligned = prefix + struct.pack("<BBHHH", 2, 0, 29, 1, 0) + ace + b"\0"
        for bad in (data[:4], data[:-1], prefix + dacl + ace[:1] + b"\0" + ace[2:],
                    overlap + dacl + ace, unaligned,
                    prefix + dacl + b"\x05\x10\x04\x00" + ace[4:],
                    header[:3] + b"\x90" + data[4:], prefix + dacl + b"\x00\x10\x04\x00" + ace[4:],
                    data[:4] + bytes(4) + data[8:], data[:8] + bytes(4) + data[12:],
                    data[:4] + struct.pack("<I", 80) + data[8:],
                    data[:8] + struct.pack("<I", 44) + data[12:]):
            with self.subTest(descriptor=bad), self.assertRaises(OSError):
                migration._check_inherited_acl(bad)

    def test_windows_reader_releases_owned_buffers_and_propagates_failures(self):
        import ctypes
        from unittest.mock import Mock

        api = Mock()
        buffer = ctypes.create_string_buffer(b"broken descriptor")
        address = ctypes.addressof(buffer)

        def supply(path, kind, flags, owner, group, dacl, sacl, output):
            self.assertEqual((kind, flags), (1, 7))
            ctypes.cast(output, ctypes.POINTER(ctypes.c_void_p))[0] = address
            return 0

        api.GetNamedSecurityInfoW.side_effect = supply
        api.GetSecurityDescriptorLength.return_value = len(buffer)
        api.LocalFree.return_value = None
        path = self.root / ROLE
        with (patch.object(sys, "platform", "win32"),
              patch.object(ctypes, "WinDLL", return_value=api, create=True),
              patch.object(ctypes, "WinError", side_effect=OSError("denied"), create=True)):
            for valid in (False, True):
                api.IsValidSecurityDescriptor.return_value = valid
                api.LocalFree.reset_mock()
                api.GetSecurityDescriptorLength.reset_mock()
                with self.assertRaises(OSError):
                    migration._acl(path)
                # Never size or copy an invalid native descriptor, even if
                # the subsequent validator would reject the bytes too.
                self.assertEqual(api.GetSecurityDescriptorLength.call_count, int(valid))
                api.LocalFree.assert_called_once()
                self.assertEqual(api.LocalFree.call_args.args[0].value, address)
            api.LocalFree.reset_mock()
            api.GetNamedSecurityInfoW.side_effect = None
            api.GetNamedSecurityInfoW.return_value = 5
            with self.assertRaisesRegex(OSError, "denied"):
                migration._acl(path)
            api.LocalFree.assert_not_called()

    def test_replacement_during_permission_read_blocks_retirement(self):
        path = self.root / ROLE
        original = migration._acl

        def replace(file):
            result = original(file)
            if file == path:
                backup = path.with_suffix(".original")
                file.rename(backup)
                file.write_bytes(backup.read_bytes())
            return result

        with patch.object(migration, "_acl", replace), self.assertRaises(RuntimeError) as failure:
            migration.migrate_investigator(self.root)
        self.assertIn("file changed", str(failure.exception.__cause__))
        self.assertEqual(path.read_bytes(), FILES[ROLE])
        self.assertFalse((self.root / TARGET).exists())

    def test_fresh_and_already_migrated_render(self):
        for rel in FILES:
            (self.root / rel).unlink()
        self.assertEqual(renderer.check_investigator_surfaces(self.root), [TARGET])
        self.assertFalse((self.root / TARGET).exists())
        policy = (b"# Investigator\n\nOwner: Engineering\nStatus: active\nRole: investigator\n"
                  b"Category: specialist\nLast verified: 2026-12-15\n\nProject investigation policy.\n")
        (self.root / TARGET).write_bytes(policy)
        renderer.render_agent_surfaces(self.root)
        state = self.snapshot()
        self.assertEqual(renderer.check_investigator_surfaces(self.root), [])
        renderer.render_agent_surfaces(self.root)
        self.assertEqual(self.snapshot(), state)
        self.assertTrue((self.root / TARGET).read_bytes().startswith(policy))
        self.assertFalse((self.root / ROLE).exists())

    def test_comments_and_fences_preserve_examples_and_report_live_callers(self):
        head = self.custom_role().split(b"## Purpose")[0]
        path = self.root / ROLE
        path.write_bytes(head + b"Literal `<!--`\nRole: other\n")
        self.assert_blocked(ROLE)
        body = (b"## Purpose\n```md\n    ```\nWhen asked a question, Guru:\n```\n"
                b"For logs, <!-- local --> use wf-guru.\n"
                b"<!-- use wf-guru -->\n<!--\nRole: other\n--> Call wf-guru.\n")
        path.write_bytes(head + body)
        notes = []
        renderer.check_investigator_surfaces(self.root, notices=notes)
        self.assertEqual(notes[-1], f"Review possible live references at {TARGET}:16, {TARGET}:20")
        renderer.render_agent_surfaces(self.root)
        self.assertIn(body, (self.root / TARGET).read_bytes())

    def test_literal_examples_do_not_hide_later_role_or_caller(self):
        head = self.custom_role().split(b"## Purpose")[0]
        for example in (b"    <!--", b"\t<!--", b"- ```md\n  <!--\n  ```",
                        b"Use `literal <!--\nexample` here.", b"Use ``a\nb <!--``.",
                        b"<!-- example\n    -->", b"~~~md\n- ~~~\n  ~~~",
                        b"- Example\n\n  ```md\n  <!--\n    ```",
                        b"1. Outer\n   - Nested\n\n     ~~~\n     <!--\n      ~~~",
                        b"1. ~~~\n   Role: other\n   ~~~", b"* ```\n  Role: other"):
            with self.subTest(example=example):
                prefix = head + example + b"\n\n"
                path = self.root / ROLE
                path.write_bytes(prefix + b"Role: other\n")
                self.assert_blocked(ROLE)
                path.write_bytes(prefix + b"Use wf-guru.\n")
                notices = []
                renderer.check_investigator_surfaces(self.root, notices=notices)
                self.assertIn(f"{TARGET}:{len(prefix.splitlines()) + 1}", notices[-1])
                self.assertIn(example, migration._custom_role(path.read_bytes()))

    def test_multiline_literal_preserves_stock_wording_and_reports_live_suffix(self):
        head = self.custom_role().split(b"## Purpose")[0]
        body = (b"## Purpose\nExample: `<!--\nWhen asked a question, Guru:\nend` here.\n\n"
                b"Double ``tick\nRole: other\nUse wf-guru.\nend`` Use wf-guru.\n")
        (self.root / ROLE).write_bytes(head + body)
        notes = []
        renderer.check_investigator_surfaces(self.root, notices=notes)
        self.assertEqual(notes[-1], f"Review possible live references at {TARGET}:{len((head + body).splitlines())}")
        renderer.render_agent_surfaces(self.root)
        self.assertIn(body, (self.root / TARGET).read_bytes())

    def test_list_continuations_keep_live_callers_at_each_indent(self):
        head = self.custom_role().split(b"## Purpose")[0]
        for item, indent in ((b"9. Example", 3), (b"10. Example", 4), (b"1. Outer\n   - Nested", 5)):
            pad = b" " * indent
            prefix = head + item + b"\n\n" + pad + b"```\n" + pad + b"Use wf-guru\n" + pad + b"```\n\n"
            (self.root / ROLE).write_bytes(prefix + pad + b"Use wf-guru.\n")
            notes = []
            renderer.check_investigator_surfaces(self.root, notices=notes)
            self.assertEqual(notes[-1], f"Review possible live references at {TARGET}:{len(prefix.splitlines()) + 1}")

    def test_private_bytes_are_private_before_first_write(self):
        import os
        if os.name != "posix":
            self.skipTest("POSIX file creation mode")
        source = self.root / ROLE
        source.write_bytes(self.custom_role())
        source.chmod(0o600)
        observed = []
        original = renderer._exclusive_open

        def inspect(*args, **kwargs):
            fd = original(*args, **kwargs)
            observed.append(os.fstat(fd).st_mode & 0o777)
            return fd

        old = os.umask(0o022)
        try:
            with patch.object(renderer, "_exclusive_open", inspect), patch.object(
                renderer.os, "link", side_effect=OSError("force direct publication")
            ):
                migration.migrate_investigator(self.root)
        finally:
            os.umask(old)
        self.assertEqual(observed, [0o600, 0o600])
        self.assertIn(b"GuruService", (self.root / TARGET).read_bytes())

    def test_upgrade_refuses_before_mutation(self):
        role = self.custom_role()
        (self.root / ROLE).write_bytes(role)
        for rel, data in (
            (ROLE, role + b"## Purpose\n"),
            (ROLE, role.replace(b"2026-12-15", b"2026-02-31")),
            (ROLE, role.replace(b"Role: guru", b"Role: other")),
            (ROLE, role + b"  role : project\n"),
            (ROLE, role + b"Owner: two\n"),
            (ROLE, role.replace(b"Role: guru", b"<!--\nRole: guru\n-->")),
            (ROLE, role.replace(b"Role: guru", b"~~~\nRole: guru\n~~~")),
            (ROLE, role.replace(b"Role: guru", b"    Role: guru")),
            (ROLE, role.replace(b"code_ask", b"other")),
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
        (self.root / ROLE).write_bytes(self.custom_role().replace(b"## Purpose", b"## Notes")
                                       + b"Use wf-guru for private logs.\r\n")
        scripts = Path(__file__).resolve().parents[1]
        pack = self.root / "incoming pack.zip"
        with zipfile.ZipFile(pack, "w", zipfile.ZIP_DEFLATED) as archive:
            for path in scripts.rglob("*.py"):
                relative = path.relative_to(scripts)
                if not {"tests", "benchmarks"}.intersection(relative.parts):
                    archive.write(path, ".wavefoundry/framework/scripts/" + relative.as_posix())
        ctx = upgrade.UpgradeContext(self.root, "1.59.0", "1.60.0", pack, True, dry_run=True)
        before = self.snapshot()
        with patch("builtins.print") as messages:
            self.assertIsNone(extension._investigator_preflight(self.root, pack))
        output = str(messages.call_args_list)
        self.assertIn("Preserve project edits", output)
        self.assertIn(TARGET + ":", output)
        self.assertNotIn("private logs", output)
        self.assertEqual(before, self.snapshot())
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

    def test_legacy_lint_defers_only_proven_role_normalization(self):
        scripts = self.root / ".wavefoundry/framework/scripts"
        scripts.mkdir(parents=True)
        (scripts / "docs_lint.py").touch()
        ctx = upgrade.UpgradeContext(self.root, "1.59.0", "1.64.0", self.root / "pack.zip", True, dry_run=True)
        layout = subprocess.CompletedProcess([], 0, stdout='{"roots":[]}')
        metadata = f"ERROR: {ROLE}: missing required `Role:` metadata"
        unrelated = f"ERROR: {ROLE}: broken link"
        for checked in ([ROLE], []):
            reply = subprocess.CompletedProcess([], 0, stdout=json.dumps({"checked": checked, "notices": []}))
            lint = subprocess.CompletedProcess([], 1, stdout=metadata + "\n" + unrelated, stderr="")
            with patch.object(extension, "_preflight_child", side_effect=[reply, layout, lint]), patch.object(
                extension, "_preflight_error_path", return_value=ROLE
            ), patch.object(extension, "_preflight_member_status", return_value="live"):
                extension._docs_preflight(ctx)
            self.assertEqual(ctx.docs_preflight["findings"], [unrelated] if checked else [metadata, unrelated])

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

    def test_catalog_refusal_precedes_legacy_role_publication(self):
        index = self.root / "docs/prompts/index.md"
        index.parent.mkdir(parents=True)
        header = "| Phrase | Doc | Purpose | Owner |\n| --- | --- | --- | --- |\n"
        row = "| **Guru** | docs/agents/guru.md | private | team |\n"
        for catalog, line, field in (
            (header + "| Investigate | private.md | docs/agents/investigator.md | team |\n", 3, "Doc"),
            (header.replace("Owner", "Source") + row, 3, "header"),
            (header.replace("Owner", "Shortcut") + row, 3, "header"),
            ("| Command | Target | Purpose |\n| --- | --- | --- |\n"
             "| Guru | private | docs/agents/guru.md |\n", 3, "header"),
            (header.replace("---", "oops") + row, 3, "separator"),
            (header + row.replace("private", "private | extra"), 3, "column"),
            (header + row.replace("**Guru**", "**Guru** /"), 3, "shortcut"),
            (header + row.replace("**Guru**", "**Guru*"), 3, "shortcut"),
            (header + row + row.replace("Guru", "Ask CIA"), 4, "shortcut"),
            (row, 1, "header"),
            ("| **Guru** | private | docs/agents/guru.md [other](private.md) |\n", 1, "Source"),
            ("| **Guru** | private | docs/agents/guru.md https://private.example |\n", 1, "Source"),
        ):
            with self.subTest(catalog=catalog):
                index.write_bytes(catalog.encode())
                before = self.snapshot()
                for caller in (renderer.check_investigator_surfaces, renderer.preflight_investigator,
                               renderer.render_agent_surfaces,
                               lambda root: renderer.render_agent_surfaces(root, upgrade_baselines=True)):
                    with self.assertRaises(RuntimeError) as error:
                        caller(self.root)
                    message = str(error.exception)
                    self.assertIn(f"docs/prompts/index.md:{line}", message)
                    self.assertIn(field.lower(), message.lower())
                    self.assertNotIn("private", message)
                    self.assertEqual(self.snapshot(), before)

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
        self.assertTrue(guidance.read_bytes().startswith(b"local rule\n\n## Codebase and documentation questions"))
        self.assertEqual(1, guidance.read_bytes().count(b"local rule"))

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


# Inspect actual OS data independently of the product's ctypes reader.
def windows_permissions(path, change=""):
    ps = r"""
$ErrorActionPreference = 'Stop'
$p = $env:FIXTURE_PATH
$sd = Get-Acl -LiteralPath $p
$sid = [System.Security.Principal.SecurityIdentifier]
""" + change + r"""
$sd = Get-Acl -LiteralPath $p
$rules = @($sd.GetAccessRules($true,$true,$sid))
[ordered]@{
    owner = $sd.GetOwner($sid).Value
    group = $sd.GetGroup($sid).Value
    protected = $sd.AreAccessRulesProtected
    explicit = @($rules | Where-Object { !$_.IsInherited }).Count
    inherited = @($rules | Where-Object { $_.IsInherited }).Count
    extra = @($rules | Where-Object { $_.IdentityReference.Value -eq 'S-1-5-19' -and !$_.IsInherited -and $_.AccessControlType -eq 'Allow' }).Count
    sddl = $sd.Sddl
} | ConvertTo-Json -Compress
"""
    # Let the child load the security module for its own PowerShell edition.
    env = dict(os.environ, FIXTURE_PATH=str(path))
    env.pop("PSMODULEPATH", None)
    shell = shutil.which("pwsh") or "powershell.exe"
    result = subprocess.run([shell, "-NoProfile", "-NonInteractive", "-Command", ps],
                            env=env, check=True,
                            stdout=subprocess.PIPE, text=True, timeout=30)
    return json.loads(result.stdout)

PROTECT = """$sd.SetAccessRuleProtection($true,$true)
Set-Acl -LiteralPath $p -AclObject $sd
"""
EXPLICIT = """$service = [System.Security.Principal.SecurityIdentifier]::new('S-1-5-19')
$rule = [System.Security.AccessControl.FileSystemAccessRule]::new($service,'Modify','Allow')
$sd.AddAccessRule($rule)
Set-Acl -LiteralPath $p -AclObject $sd
"""
OWNER = """$me = [System.Security.Principal.WindowsIdentity]::GetCurrent().User
$admins = [System.Security.Principal.SecurityIdentifier]::new('S-1-5-32-544')
$sd.SetOwner($(if ($sd.GetOwner($sid).Value -eq $me.Value) { $admins } else { $me }))
Set-Acl -LiteralPath $p -AclObject $sd
"""


@unittest.skipUnless(sys.platform == "win32", "native Windows DACLs")
class NativeRolePermissions(unittest.TestCase):
    source = (b"# Guru\r\n\r\nOwner: Example team\r\nStatus: active\r\nRole: guru\r\nCategory: specialist\r\n"
              b"Last verified: 2026-12-20\r\n\r\nShortcut: **`Guru`** | MCP tool: **`code_ask`**\r\n\r\n"
              b"## Local\r\nKeep docs/contracts/GuruService.md intact.\r\n")
    expected = (source.replace(b"# Guru", b"# Investigator").replace(b"Role: guru", b"Role: investigator")
                .replace(b"`Guru`", b"`Investigate`"))

    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.src, self.dst = self.root / ROLE, self.root / TARGET
        self.src.parent.mkdir(parents=True)
        self.src.write_bytes(self.source)
        self.base = windows_permissions(self.src)
        self.assertFalse(self.base["protected"])
        self.assertEqual(self.base["explicit"], 0)
        self.assertGreater(self.base["inherited"], 0)

    def assert_blocked(self, problem, reason):
        def state():
            return {p: (p.stat().st_ino, p.read_bytes(), windows_permissions(p)) for p in (self.src, self.dst) if p.exists()}
        before = state()
        for call in (renderer.check_investigator_surfaces, renderer.render_agent_surfaces):
            with self.assertRaises(RuntimeError) as failure:
                call(self.root)
            self.assertEqual(before, state())
            message = str(failure.exception)
            self.assertIn(problem, message)
            self.assertIn(reason, message)

    def test_inherited_preview_apply_and_rerender(self):
        self.assertIn(ROLE, renderer.check_investigator_surfaces(self.root))
        self.assertFalse(self.dst.exists())
        self.assertEqual(self.src.read_bytes(), self.source)
        self.assertEqual(self.base, windows_permissions(self.src))
        original = migration._acl(self.src)
        renderer.render_agent_surfaces(self.root)
        self.assertFalse(self.src.exists())
        content = self.dst.read_bytes()
        self.assertEqual(content.partition(b"\r\n<!-- wave:executable-review-evidence begin")[0], self.expected)
        self.assertEqual(self.base, windows_permissions(self.dst))
        self.assertEqual(original, migration._acl(self.dst))
        renderer.render_agent_surfaces(self.root)
        self.assertEqual(content, self.dst.read_bytes())
        self.assertEqual(self.base, windows_permissions(self.dst))

    def test_identical_retry_converges(self):
        self.dst.write_bytes(self.expected)
        inode = self.dst.stat().st_ino
        self.assertEqual(self.base, windows_permissions(self.dst))
        self.assertIn(ROLE, renderer.check_investigator_surfaces(self.root))
        self.assertEqual([ROLE], migration.migrate_investigator(self.root))
        self.assertFalse(self.src.exists())
        self.assertEqual(inode, self.dst.stat().st_ino)
        self.assertEqual(self.expected, self.dst.read_bytes())
        self.assertEqual(self.base, windows_permissions(self.dst))
        self.assertEqual([], migration.migrate_investigator(self.root))

    def test_explicit_source_refuses(self):
        actual = windows_permissions(self.src, EXPLICIT)
        self.assertGreater(actual["extra"], 0)
        self.assertFalse(actual["protected"])
        self.assert_blocked(ROLE, "cannot verify ownership or ACLs")

    def test_protected_source_refuses(self):
        self.assertTrue(windows_permissions(self.src, PROTECT)["protected"])
        self.assert_blocked(ROLE, "cannot verify ownership or ACLs")

    def test_retry_broader_access_preserves_both(self):
        self.dst.write_bytes(self.expected)
        self.assertEqual(self.base, windows_permissions(self.dst))
        extra = windows_permissions(self.dst, EXPLICIT)
        self.assertGreater(extra["extra"], 0)
        self.assertNotEqual(extra["sddl"], self.base["sddl"])
        self.assert_blocked(TARGET, "cannot verify ownership or ACLs")

    def test_retry_protected_destination_preserves_both(self):
        self.dst.write_bytes(self.expected)
        self.assertTrue(windows_permissions(self.dst, PROTECT)["protected"])
        self.assert_blocked(TARGET, "cannot verify ownership or ACLs")

    def test_retry_owner_change_preserves_both(self):
        import ctypes
        if not ctypes.windll.shell32.IsUserAnAdmin():
            self.skipTest("setting another owner requires an elevated test account")
        self.dst.write_bytes(self.expected)
        changed = windows_permissions(self.dst, OWNER)
        self.assertNotEqual(self.base["owner"], changed["owner"])
        self.assertEqual(changed["explicit"], 0)
        self.assertFalse(changed["protected"])
        self.assert_blocked(TARGET, "changed identity, ownership or broader permissions")
