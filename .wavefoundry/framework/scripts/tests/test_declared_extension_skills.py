"""Wave 1zv8c (change 1zv89): a distribution declares its own skills.

``mcp_tool_extensions.EXTENSION_SKILLS`` is a renderer-only declaration:
``render_agent_surfaces`` reads it at call time, validates it in the
preflight before any write, and renders each entry as a thin-pointer
SKILL.md; the server only lists it and never fails on it.
"""

from __future__ import annotations

import contextlib
import copy
import io
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

TESTS_ROOT = Path(__file__).resolve().parent
SCRIPTS_ROOT = TESTS_ROOT.parent
sys.path.insert(0, str(SCRIPTS_ROOT))
sys.path.insert(0, str(TESTS_ROOT))

import mcp_tool_extensions as ext  # noqa: E402
import mcp_tool_roster  # noqa: E402
import render_agent_surfaces as ras  # noqa: E402
from declaration_support import base_declaration  # noqa: E402
import vocabulary_profile as vp  # noqa: E402
from prompt_vocabulary_support import prime_profile_render  # noqa: E402

INVESTIGATOR_STUB = "# Investigator\n\nRole: investigator\n"
HOSTS = (".codex", ".claude", ".agents")
PROMPT_DOC = "docs/prompts/acme-deploy.prompt.md"
VALID_SPEC = {
    "title": "Deploy Acme",
    "description": "Deploy the Acme service with the distribution's checklist. The Acme deploy workflow.",
    "prompt_doc": PROMPT_DOC,
    # A list, as a JSON profile asset declares it.
    "summary": ["Read the prompt doc before the first step.", "Never deploy without operator approval."],
}
VALID = {"acme-deploy": VALID_SPEC}
MARKER = "<!-- wavefoundry:declared-skill -->"
# The wave 1zv8c rendering, before the ownership marker (wave 1zyb3, change 1zxnu).
LEGACY_DOCUMENT = (
    "---\nname: acme-deploy\n"
    "description: Deploy the Acme service with the distribution's checklist. The Acme deploy workflow.\n"
    "---\n\n"
    "# Deploy Acme (skill)\n\n"
    "This skill is a thin pointer: the workflow lives in `docs/prompts/acme-deploy.prompt.md`. "
    "Read that document and follow it; do not improvise the steps from this summary.\n\n"
    "- Read the prompt doc before the first step.\n"
    "- Never deploy without operator approval.\n"
)
EXPECTED_DOCUMENT = (
    "---\nname: acme-deploy\n"
    "description: Deploy the Acme service with the distribution's checklist. The Acme deploy workflow.\n"
    "---\n\n"
    "<!-- wavefoundry:declared-skill -->\n\n"
    "# Deploy Acme (skill)\n\n"
    "This skill is a thin pointer: the workflow lives in `docs/prompts/acme-deploy.prompt.md`. "
    "Read that document and follow it; do not improvise the steps from this summary.\n\n"
    "- Read the prompt doc before the first step.\n"
    "- Never deploy without operator approval.\n"
)


def _spec(**changes: object) -> dict:
    spec = copy.deepcopy(VALID_SPEC)
    for key, value in changes.items():
        if value is _DROP:
            spec.pop(key)
        else:
            spec[key] = value
    return spec


_DROP = object()


def _repo(root: Path, *, prompt: bool = True, hosts: "tuple[str, ...]" = HOSTS) -> None:
    (root / "docs" / "agents").mkdir(parents=True)
    (root / "docs" / "agents" / "investigator.md").write_text(INVESTIGATOR_STUB, encoding="utf-8")
    (root / "docs" / "prompts").mkdir(parents=True)
    if prompt:
        (root / PROMPT_DOC).write_text("# Acme deploy\n", encoding="utf-8")
    for host in hosts:
        (root / host).mkdir()


def _snapshot(root: Path) -> "dict[str, bytes | None]":
    """Every path under ``root`` with its bytes (None for a directory)."""
    out: "dict[str, bytes | None]" = {}
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root).as_posix()
        out[rel] = None if path.is_dir() else path.read_bytes()
    return out


class DeclaredSkillRenderTests(unittest.TestCase):
    """AC-1 and AC-3: a valid declared skill renders; the stock declaration is unchanged."""

    def test_valid_declared_skill_renders_to_every_active_host(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir, base_declaration(EXTENSION_SKILLS=VALID):
            root = Path(temp_dir)
            _repo(root)
            written = ras.render_skills(root)
            for host in HOSTS:
                rel = f"{host}/skills/acme-deploy/SKILL.md"
                self.assertIn(rel, written)
                self.assertEqual((root / rel).read_bytes(), EXPECTED_DOCUMENT.encode("utf-8"))
            # Framework skills still render, byte for byte, beside it.
            for skill in ras.SKILL_REGISTRY:
                if skill.requires_doc and not (root / skill.requires_doc).is_file():
                    continue
                self.assertEqual((root / ".claude" / "skills" / skill.name / "SKILL.md").read_text(
                    encoding="utf-8"), ras.skill_document(skill, ".claude/skills"))
            before = _snapshot(root)
            self.assertEqual(ras.render_skills(root), [])
            self.assertEqual(_snapshot(root), before)

    def test_frontmatter_parses_as_the_declared_strings(self) -> None:
        try:
            import yaml  # type: ignore[import-not-found]
        except ImportError:
            self.skipTest("PyYAML is not installed")
        front = EXPECTED_DOCUMENT.split("---\n")[1]
        self.assertEqual(yaml.safe_load(front),
                         {"name": "acme-deploy", "description": VALID_SPEC["description"]})

    def test_tuple_summary_renders_the_same_bytes(self) -> None:
        declaration = {"acme-deploy": _spec(summary=tuple(VALID_SPEC["summary"]))}
        with tempfile.TemporaryDirectory() as temp_dir, base_declaration(EXTENSION_SKILLS=declaration):
            root = Path(temp_dir)
            _repo(root, hosts=(".claude",))
            ras.render_skills(root)
            self.assertEqual((root / ".claude/skills/acme-deploy/SKILL.md").read_text(encoding="utf-8"),
                             EXPECTED_DOCUMENT)

    def test_absent_prompt_doc_writes_nothing_for_that_skill(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir, base_declaration(EXTENSION_SKILLS=VALID):
            root = Path(temp_dir)
            _repo(root, prompt=False)
            written = ras.render_skills(root)
            self.assertFalse(any("acme-deploy" in rel for rel in written))
            for host in HOSTS:
                self.assertFalse((root / host / "skills" / "acme-deploy").exists())
            self.assertNotIn(".claude/skills/acme-deploy/SKILL.md", ras._skill_output_destinations(root))

    def test_full_render_includes_the_declared_skill_and_converges(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir, base_declaration(EXTENSION_SKILLS=VALID):
            root = Path(temp_dir)
            _repo(root)
            written = ras.render_agent_surfaces(root)
            self.assertIn(".codex/skills/acme-deploy/SKILL.md", written)
            before = _snapshot(root)
            again = ras.render_agent_surfaces(root)
            self.assertFalse(any("acme-deploy" in rel for rel in again), again)
            self.assertEqual(_snapshot(root), before)

    def test_stock_declaration_renders_exactly_the_framework_skills(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir, base_declaration():
            root = Path(temp_dir)
            _repo(root)
            self.assertEqual(ras.declared_skills(), ())
            self.assertEqual(ras.declared_skill_problems(), [])
            ras.render_skills(root)
            expected = {skill.name for skill in ras.SKILL_REGISTRY
                        if not skill.requires_doc or (root / skill.requires_doc).is_file()}
            for host in HOSTS:
                self.assertEqual({p.name for p in (root / host / "skills").iterdir()}, expected)

    def test_framework_thin_pointers_keep_the_wavefoundry_label(self) -> None:
        plan = next(skill for skill in ras.SKILL_REGISTRY if skill.name == vp.skill_name("plan-change"))
        self.assertTrue(plan.body.startswith(f"# Plan {vp.tier_noun('item', article=True)} (Wavefoundry skill)\n\n"))
        with base_declaration(EXTENSION_SKILLS=VALID):
            (declared,) = ras.declared_skills()
        self.assertTrue(declared.body.startswith("# Deploy Acme (skill)\n\n"))
        self.assertEqual(declared.requires_doc, PROMPT_DOC)

    def test_the_declaration_is_read_at_call_time(self) -> None:
        with base_declaration(EXTENSION_SKILLS=VALID):
            self.assertEqual([s.name for s in ras.declared_skills()], ["acme-deploy"])
        with base_declaration():
            self.assertEqual(ras.declared_skills(), ())


class SharedPrefixSkillTests(unittest.TestCase):
    """Synthetic names, not a field reproduction or downstream rename."""

    def test_shared_prefix_renders_rerenders_and_cleans_on_all_hosts(self):
        declaration = {"wf-synthetic-deploy": VALID_SPEC}
        self.assertEqual(ext.skill_declaration_problems(declaration), [])
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            _repo(root)
            custom = root / ".agents/skills/wf-local/SKILL.md"
            custom.parent.mkdir(parents=True)
            custom.write_text("# Unmarked local skill\n")
            with base_declaration(EXTENSION_SKILLS=declaration):
                ras.render_skills(root)
                self.assertEqual(ras.render_skills(root), [])
                for host in HOSTS:
                    self.assertTrue(ras.has_declared_skill_marker(
                        (root / host / "skills/wf-synthetic-deploy/SKILL.md").read_text()))
            with base_declaration():
                ras.render_skills(root)
            for host in HOSTS:
                self.assertFalse((root / host / "skills/wf-synthetic-deploy").exists())
            self.assertEqual(custom.read_text(), "# Unmarked local skill\n")

    def test_collisions_preserve_name_and_render_unrelated_on_both_paths(self):
        from dataclasses import replace
        from unittest.mock import patch
        gated = next(skill for skill in ras.SKILL_REGISTRY if skill.requires_doc)
        for entrypoint in (ras.render_skills, ras.render_agent_surfaces):
            for name in (gated.name, vp.skill_name("close-wave"), "wf-investigate", "wf-plan-feature", "auto-guru", "wf-synthetic-upgrade"):
                with self.subTest(entrypoint=entrypoint.__name__, name=name), tempfile.TemporaryDirectory() as temp:
                    root = Path(temp)
                    _repo(root)
                    preserved = {}
                    for host in HOSTS:
                        target = root / host / "skills" / name / "SKILL.md"
                        target.parent.mkdir(parents=True)
                        target.write_text(MARKER + "\nOwner's existing skill\n")
                        preserved[target] = target.read_bytes()
                        policy = target.parent / "agents/openai.yaml"
                        policy.parent.mkdir()
                        policy.write_text("# Existing operator policy must survive\n")
                        preserved[policy] = policy.read_bytes()
                    registry_patch = contextlib.nullcontext()
                    if name == "wf-synthetic-upgrade":
                        registry = (*ras.SKILL_REGISTRY, replace(gated, name=name))
                        registry_patch = patch.object(ras, "_skill_registry", return_value=registry)
                    declaration = {name: _spec(prompt_doc_template="missing-template.prompt.md"), "wf-independent": VALID_SPEC}
                    with registry_patch, base_declaration(EXTENSION_SKILLS=declaration):
                        result = entrypoint(root)
                        self.assertTrue(result.partial)
                        self.assertTrue(any(name in note and "rename" in note for note in result.diagnostics))
                        for target, before in preserved.items():
                            self.assertEqual(target.read_bytes(), before)
                        for host in HOSTS:
                            self.assertTrue((root / host / "skills/wf-independent/SKILL.md").is_file())
                            self.assertTrue((root / host / "skills" / vp.skill_name("review-wave") / "SKILL.md").is_file())
                        entrypoint(root)
                        for target, before in preserved.items():
                            self.assertEqual(target.read_bytes(), before)
                    with base_declaration(EXTENSION_SKILLS={"wf-renamed": VALID_SPEC, "wf-independent": VALID_SPEC}):
                        if name == "auto-guru":
                            # Renaming the declaration alone leaves a custom file
                            # on a retired path. Require explicit manual recovery.
                            legacy = root / ".codex/skills/auto-guru/SKILL.md"
                            with self.assertRaisesRegex(RuntimeError, "custom or unrecognized skill"):
                                entrypoint(root)
                            self.assertEqual(legacy.read_bytes(), preserved[legacy])
                            legacy.rename(root / "saved-codex-skill.md")
                        resumed = entrypoint(root)
                        self.assertFalse(resumed.partial)
                        self.assertTrue((root / ".claude/skills/wf-renamed/SKILL.md").is_file())

    def test_colliding_link_still_refuses_before_any_mutation(self):
        for entrypoint in (ras.render_skills, ras.render_agent_surfaces):
            with tempfile.TemporaryDirectory() as temp, base_declaration(EXTENSION_SKILLS={"wf-investigate": VALID_SPEC, "wf-independent": VALID_SPEC}):
                root = Path(temp)
                _repo(root)
                target = root / ".codex/skills/wf-investigate"
                target.parent.mkdir(parents=True)
                outside = root / "untouched"
                outside.mkdir()
                (outside / "SKILL.md").write_text("owner bytes")
                target.symlink_to(outside, target_is_directory=True)
                before = _snapshot(root)
                with self.assertRaises((RuntimeError, OSError)):
                    entrypoint(root)
                self.assertEqual(_snapshot(root), before)

    def test_reconciliation_registry_remains_usable_with_collision(self):
        from types import SimpleNamespace
        import reconcile_scan
        class Work:
            limits = SimpleNamespace(entries=10000)
            result = SimpleNamespace(visited_entries=0)
            def entry(self):
                self.result.visited_entries += 1
        with base_declaration(EXTENSION_SKILLS={"wf-investigate": VALID_SPEC, "wf-independent": VALID_SPEC}):
            paths = list(reconcile_scan._mandatory_paths(Work()))
            self.assertIn(".claude/skills/wf-independent/SKILL.md", paths)
            self.assertNotIn(".claude/skills/wf-investigate/SKILL.md", paths)

    def test_case_variant_existing_collision_survives(self):
        with tempfile.TemporaryDirectory() as temp, base_declaration(EXTENSION_SKILLS={"wf-plan-feature": VALID_SPEC}):
            root = Path(temp)
            _repo(root)
            target = root / ".codex/skills/WF-PLAN-FEATURE/SKILL.md"
            target.parent.mkdir(parents=True)
            target.write_text(MARKER + "\nOwner bytes")
            before = target.read_bytes()
            self.assertTrue(ras.render_agent_surfaces(root).partial)
            self.assertEqual(target.read_bytes(), before)

    def test_configured_core_collision_is_protected_even_without_gate_doc(self):
        from dataclasses import replace
        from unittest.mock import patch
        gated = next(skill for skill in ras.SKILL_REGISTRY if skill.requires_doc)
        configured = replace(gated, name="wf-configured-synthetic")
        registry = tuple(configured if skill is gated else skill for skill in ras.SKILL_REGISTRY)
        with patch.object(ras, "SKILL_REGISTRY", registry), base_declaration(EXTENSION_SKILLS={configured.name: VALID_SPEC}):
            self.assertNotIn(configured.name, [skill.name for skill in ras._all_skills()])
            self.assertIn(configured.name, ras.skill_name_collisions())



class SkillDeclarationProblemTests(unittest.TestCase):
    """AC-2: every rule in Requirement 2 reports a named problem."""

    def assert_refused(self, declaration: object, name: str, key: str) -> None:
        problems = ext.skill_declaration_problems(declaration)
        self.assertTrue(problems, f"accepted: {declaration!r}")
        self.assertTrue(any(f"skill {name!r}" in p and key in p for p in problems), problems)

    def test_valid_declarations_have_no_problems(self) -> None:
        self.assertEqual(ext.skill_declaration_problems(VALID), [])
        self.assertEqual(ext.skill_declaration_problems({"acme-deploy": _spec(summary=("one line",))}), [])
        self.assertEqual(ext.skill_declaration_problems({}), [])
        # Summary lines skip the YAML scalar rules.
        self.assertEqual(ext.skill_declaration_problems({"acme-deploy": _spec(summary=["true", "42"])}), [])
        self.assertEqual(ext.skill_declaration_problems({"a" * 64: VALID_SPEC}), [])
        self.assertEqual(ext.skill_declaration_problems({"acme": _spec(description="x" * 1024)}), [])

    def test_the_declaration_must_be_a_mapping(self) -> None:
        self.assertTrue(ext.skill_declaration_problems(["acme-deploy"]))

    def test_name_rules(self) -> None:
        for name in ("Acme", "acme_deploy", "acme--deploy", "-acme", "acme-", "acme deploy", "a" * 65,
                     "claude-helper", "acme-anthropic"):
            with self.subTest(name=name):
                self.assert_refused({name: VALID_SPEC}, name, "name")
        self.assertTrue(ext.skill_declaration_problems({7: VALID_SPEC}))

    def test_entry_shape_rules(self) -> None:
        self.assert_refused({"acme": "not a mapping"}, "acme", "entry")
        for key in ext.SKILL_KEYS:
            with self.subTest(missing=key):
                self.assert_refused({"acme": _spec(**{key: _DROP})}, "acme", key)
        self.assert_refused({"acme": _spec(body="free form")}, "acme", "body")

    def _text_cases(self) -> "list[object]":
        cases: "list[object]" = ["", 5, None, "a\nb", "a\rb", "a\tb", "a\x00b", "a\x1fb", "a\x7fb", "a\x85b",
                                 "a\x9bb", "a\u2028b", "a\u2029b", " lead", "trail ", "key: value", "a #b",
                                 "ends:"]
        cases += [f"{ch}x" for ch in "-?:,[]{}#&*!|>'\"%@`"]
        return cases

    def test_title_and_description_rules(self) -> None:
        scalar_cases = ["true", "False", "YES", "no", "On", "OFF", "null", "Null", "~",
                        "42", "-1.5", "+3", "1e3", "0x1F", "0o17", "0b101", "017", "1_000", ".5", "1:20",
                        ".inf", ".NaN", "inf", "nan"]
        for key in ("title", "description"):
            for value in self._text_cases() + scalar_cases:
                with self.subTest(key=key, value=value):
                    self.assert_refused({"acme": _spec(**{key: value})}, "acme", key)
        self.assert_refused({"acme": _spec(description="x" * 1025)}, "acme", "description")

    def test_summary_rules(self) -> None:
        for value in ([], ["x"] * 9, "oneline", None, {"a": 1}):
            with self.subTest(summary=value):
                self.assert_refused({"acme": _spec(summary=value)}, "acme", "summary must be a list or tuple")
        for line in self._text_cases():
            with self.subTest(line=line):
                self.assert_refused({"acme": _spec(summary=["fine", line])}, "acme", "summary[1]")
        self.assertEqual(ext.skill_declaration_problems({"acme": _spec(summary=["x"] * 8)}), [])

    def test_prompt_doc_rules(self) -> None:
        for value in ("docs\\prompts\\acme.prompt.md", "docs/prompts\\acme.prompt.md", "C:/docs/prompts/a.prompt.md",
                      "c:docs/prompts/a.prompt.md", "/docs/prompts/a.prompt.md", "docs/prompts/../a.prompt.md",
                      "docs/prompts/sub/../../a.prompt.md", "docs/prompts/./a.prompt.md",
                      "docs/prompts//a.prompt.md", "docs/other/a.prompt.md", "docs/prompts/a.md",
                      "docs/prompts/.prompt.md", "prompts/a.prompt.md", "docs/prompts/a`b.prompt.md",
                      "docs/prompts/a\nb.prompt.md", "", None, 3):
            with self.subTest(prompt_doc=value):
                self.assert_refused({"acme": _spec(prompt_doc=value)}, "acme", "prompt_doc")
        self.assertEqual(ext.skill_declaration_problems(
            {"acme": _spec(prompt_doc="docs/prompts/acme/deploy.prompt.md")}), [])
        # Each form is named by its own rule, even inside an otherwise valid path.
        for value, rule in (("docs/prompts/a\\b.prompt.md", "backslash"), ("docs/prompts/a:b.prompt.md", "':'"),
                            ("/docs/prompts/a.prompt.md", "absolute"), ("docs/prompts/../prompts/a.prompt.md", "'..'")):
            with self.subTest(prompt_doc=value, rule=rule):
                self.assert_refused({"acme": _spec(prompt_doc=value)}, "acme", rule)

    def test_every_problem_is_reported_at_once(self) -> None:
        problems = ext.skill_declaration_problems(
            {"wf-one": _spec(title="true"), "two": _spec(prompt_doc="x.md", summary=[])})
        self.assertFalse(any("prefix" in p for p in problems))
        self.assertTrue(any("'wf-one' title" in p for p in problems))
        self.assertTrue(any("'two' prompt_doc" in p for p in problems))
        self.assertTrue(any("'two' summary" in p for p in problems))

    def test_the_renderer_also_refuses_a_retired_skill_path(self) -> None:
        # ".codex/skills/auto-guru/SKILL.md" is a retired path every render removes.
        self.assertEqual(ext.skill_declaration_problems({"auto-guru": VALID_SPEC}), [])
        problems = ras.declared_skill_problems({"auto-guru": VALID_SPEC})
        self.assertTrue(any("'auto-guru'" in p and ".codex/skills/auto-guru" in p for p in problems), problems)
        self.assertEqual(ras.declared_skill_problems(VALID), [])

    def test_the_retired_planning_skill_name_is_refused(self) -> None:
        # Wave 1zyc5 retired the feature-named planning skill; its rendered
        # paths are in STALE_SKILL_PATHS, so a distribution cannot revive it.
        problems = ras.declared_skill_problems({"wf-plan-feature": VALID_SPEC})
        self.assertTrue(
            any("'wf-plan-feature'" in p and "skills/wf-plan-feature" in p for p in problems), problems
        )


INVALID = {vp.skill_name("plan-change"): VALID_SPEC, "auto-guru": VALID_SPEC, "bad-title": _spec(title="null")}


class InvalidDeclarationRefusesRenderTests(unittest.TestCase):
    """AC-2: an invalid declaration refuses every render before its first write."""

    def assert_names_every_problem(self, message: str) -> None:
        for name in INVALID:
            self.assertIn(repr(name), message)

    def test_render_agent_surfaces_refuses_and_writes_nothing(self) -> None:
        for state in ("fresh", "rendered"):
            with self.subTest(state=state), tempfile.TemporaryDirectory() as temp_dir:
                root = Path(temp_dir)
                _repo(root)
                if state == "rendered":
                    with base_declaration(EXTENSION_SKILLS=VALID):
                        ras.render_agent_surfaces(root)
                # A legacy prompt the first mutating step would migrate.
                (root / ras.REVIEW_PLAN_OLD_PROMPT).write_text("# legacy\n", encoding="utf-8")
                before = _snapshot(root)
                with base_declaration(EXTENSION_SKILLS=INVALID):
                    with self.assertRaises(RuntimeError) as caught:
                        ras.render_agent_surfaces(root)
                self.assert_names_every_problem(str(caught.exception))
                self.assertEqual(_snapshot(root), before)

    def test_render_skills_rechecks_before_its_own_writes(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            _repo(root)
            before = _snapshot(root)
            with base_declaration(EXTENSION_SKILLS=INVALID), self.assertRaises(RuntimeError) as caught:
                ras.render_skills(root)
            self.assert_names_every_problem(str(caught.exception))
            self.assertEqual(_snapshot(root), before)

    def test_preflight_allows_name_collisions_only(self):
        for declaration in ({vp.skill_name("plan-change"): VALID_SPEC}, {"auto-guru": VALID_SPEC}):
            with tempfile.TemporaryDirectory() as temp_dir, base_declaration(EXTENSION_SKILLS=declaration):
                root = Path(temp_dir)
                _repo(root)
                before = _snapshot(root)
                ras.preflight_agent_surface_paths(root)
                self.assertEqual(_snapshot(root), before)

    def _run_main(self, module: str, root: Path, declaration: dict, manifest: str | None = None) -> subprocess.CompletedProcess:
        driver = (
            "import json, sys\n"
            "sys.path.insert(0, sys.argv[1])\n"
            "import mcp_tool_extensions\n"
            "mcp_tool_extensions.EXTENSION_SKILLS = json.loads(sys.argv[2])\n"
            f"import {module} as target\n"
            "argv = ['--repo-root', sys.argv[3]]\n"
            "if len(sys.argv) > 4: argv += ['--manifest', sys.argv[4]]\n"
            "sys.exit(target.main(argv) if target.main.__code__.co_argcount else "
            "(sys.argv.__setitem__(slice(1, None), argv) or target.main()))\n"
        )
        env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env["WAVEFOUNDRY_SKIP_PYTHON_HEAL"] = "1"
        return subprocess.run(
            [sys.executable, "-B", "-c", driver, str(SCRIPTS_ROOT), json.dumps(declaration), str(root),
             *([manifest] if manifest else [])],
            cwd=str(SCRIPTS_ROOT), env=env, capture_output=True, text=True, encoding="utf-8",
            errors="replace", check=False, timeout=300,
        )

    def test_both_render_entry_points_refuse_and_write_nothing(self) -> None:
        for module in ("render_platform_surfaces", "render_agent_surfaces"):
            with self.subTest(module=module), tempfile.TemporaryDirectory() as temp_dir:
                root = Path(temp_dir)
                _repo(root)
                (root / "CLAUDE.md").write_text("# Claude\n", encoding="utf-8")
                (root / ras.REVIEW_PLAN_OLD_PROMPT).write_text("# legacy\n", encoding="utf-8")
                before = _snapshot(root)
                result = self._run_main(module, root, INVALID)
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertIn("EXTENSION_SKILLS", result.stderr)
                self.assertNotIn("Traceback", result.stderr)
                self.assert_names_every_problem(result.stderr)
                self.assertEqual(_snapshot(root), before)

    def test_partial_render_diagnostic_reaches_sync_and_upgrade_consumers(self):
        from unittest.mock import patch
        from server_tools_support import load_server
        from test_upgrade_wavefoundry import load_upgrade_module
        from wf_server.docs_handlers import wf_sync_surfaces_response
        import upgrade_lib
        declaration = {"wf-plan-feature": VALID_SPEC, "wf-independent": VALID_SPEC}
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            _repo(root)
            srv = load_server()

            def render_child(argv, **kwargs):
                result = self._run_main("render_platform_surfaces", root, declaration,
                                        manifest=argv[argv.index("--manifest") + 1])
                self.assertEqual(result.returncode, 0, result.stderr)
                # No prose available: every consumer must use the manifest.
                return subprocess.CompletedProcess(argv, result.returncode, "", "")

            with patch.object(srv, "_mcp_subprocess_run", side_effect=render_child), \
                 patch.object(srv, "_attach_lint_to_response", side_effect=lambda envelope, *_: envelope):
                response = wf_sync_surfaces_response(root, "run")
            self.assertEqual(response["status"], "ok")
            self.assertTrue(response["data"]["partial_skill_delivery"])
            self.assertEqual(response["data"]["skill_collisions"][0]["name"], "wf-plan-feature")
            self.assertIn("skill_collision", [d["code"] for d in response["diagnostics"]])
            self.assertTrue((root / ".claude/skills/wf-independent/SKILL.md").is_file())
            upgrade_lib.write_upgrade_lock(root, "1.38.0", "1.39.0")
            upgrade = load_upgrade_module()
            with patch.object(upgrade, "_run_upgrade_child", side_effect=render_child), \
                 patch.object(upgrade.venv_bootstrap, "ensure_python_resolves", return_value="ok"), \
                 patch.object(upgrade, "_log"):
                upgrade.phase_surface_rendering(root)
            # Reloaded module represents the separate cleanup/summary process.
            fresh = load_upgrade_module()
            observed = fresh._read_skill_delivery(root)
            self.assertTrue(observed["partial_skill_delivery"])
            self.assertEqual(observed["skill_collisions"][0]["name"], "wf-plan-feature")
            summary = fresh._build_upgrade_summary("1.38.0", "1.39.0", None, 0, False, None, [], root=root)
            self.assertTrue(summary["partial_skill_delivery"])
            # Cleanup holds this record before deleting its checkpoint.
            upgrade_lib.upgrade_lock_path(root).unlink()
            summary = fresh._build_upgrade_summary("1.38.0", "1.39.0", None, 0, False, None, [],
                                                  root=root, skill_delivery=observed)
            self.assertTrue(summary["partial_skill_delivery"])
            self.assertIsNone(fresh._read_skill_delivery(root)["partial_skill_delivery"])
            upgrade_lib.write_upgrade_lock(root, "1.38.0", "1.39.0")
            declaration = {"wf-renamed": VALID_SPEC, "wf-independent": VALID_SPEC}
            with patch.object(upgrade, "_run_upgrade_child", side_effect=render_child), \
                 patch.object(upgrade.venv_bootstrap, "ensure_python_resolves", return_value="ok"), \
                 patch.object(upgrade, "_log"):
                upgrade.phase_surface_rendering(root)
            self.assertEqual(fresh._read_skill_delivery(root),
                             {"partial_skill_delivery": False, "skill_collisions": []})
            with patch.object(srv, "_mcp_subprocess_run", side_effect=render_child), \
                 patch.object(srv, "_attach_lint_to_response", side_effect=lambda envelope, *_: envelope):
                response = wf_sync_surfaces_response(root, "run")
            self.assertFalse(response["data"]["partial_skill_delivery"])
            self.assertNotIn("skill_collision", [d["code"] for d in response["diagnostics"]])
            with tempfile.TemporaryDirectory() as other:
                self.assertIsNone(fresh._read_skill_delivery(Path(other))["partial_skill_delivery"])
            upgrade_lib.update_upgrade_lock(root, skill_delivery=observed)
            with patch.object(upgrade, "_run_upgrade_child", return_value=subprocess.CompletedProcess([], 2, "", "failed")), \
                 patch.object(upgrade.venv_bootstrap, "ensure_python_resolves", return_value="ok"), \
                 patch.object(upgrade, "_log"), patch.object(upgrade, "_err"), self.assertRaises(SystemExit):
                upgrade.phase_surface_rendering(root)
            self.assertIsNone(fresh._read_skill_delivery(root)["partial_skill_delivery"])

    def test_legacy_and_malformed_skill_manifest_do_not_claim_complete_delivery(self):
        from unittest.mock import patch
        from server_tools_support import load_server
        from wf_server.docs_handlers import run_sync_surfaces
        from test_upgrade_wavefoundry import load_upgrade_module
        srv = load_server()
        upgrade = load_upgrade_module()
        for payload in ({"written": []}, {"partial_skill_delivery": True},
                        {"partial_skill_delivery": False, "skill_collisions": None}):
            with self.subTest(payload=payload), tempfile.TemporaryDirectory() as temp:
                def child(argv, **kwargs):
                    Path(argv[argv.index("--manifest") + 1]).write_text(json.dumps(payload))
                    return subprocess.CompletedProcess(argv, 0, "", "")
                with patch.object(srv, "_mcp_subprocess_run", side_effect=child):
                    result = run_sync_surfaces(Path(temp))
                self.assertTrue(result["passed"])
                self.assertIsNone(result["partial_skill_delivery"])
                self.assertIsNone(upgrade._skill_delivery_fields(payload)["partial_skill_delivery"])

    def _render_argv(self, root: Path, declaration: dict, argv: "list[str]") -> subprocess.CompletedProcess:
        driver = (
            "import json, sys\n"
            "sys.path.insert(0, sys.argv[1])\n"
            "import mcp_tool_extensions\n"
            "mcp_tool_extensions.EXTENSION_SKILLS = json.loads(sys.argv[2])\n"
            "import render_platform_surfaces as target\n"
            "sys.exit(target.main(json.loads(sys.argv[3])))\n"
        )
        env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env["WAVEFOUNDRY_SKIP_PYTHON_HEAL"] = "1"
        return subprocess.run(
            [sys.executable, "-B", "-c", driver, str(SCRIPTS_ROOT), json.dumps(declaration), json.dumps(argv)],
            cwd=str(SCRIPTS_ROOT), env=env, capture_output=True, text=True, encoding="utf-8",
            errors="replace", check=False, timeout=300,
        )

    def test_partial_skill_delivery_summary_is_one_line_without_manifest(self):
        # Change 22r96 (AC-4): setup and the CLI read stderr; manifest callers do not.
        from unittest.mock import patch
        import render_platform_surfaces as rps
        import setup_wavefoundry
        prefix = "render_platform_surfaces: PARTIAL SKILL DELIVERY - "
        declaration = {"wf-plan-feature": VALID_SPEC, "wf-investigate": VALID_SPEC, "wf-independent": VALID_SPEC}

        def summaries(stderr: str) -> "list[str]":
            return [line for line in stderr.splitlines() if line.startswith(prefix)]

        def assert_one_summary(result):
            self.assertEqual(result.returncode, 0, result.stderr)
            lines = summaries(result.stderr)
            self.assertEqual(len(lines), 1, result.stderr)
            for name in ("wf-plan-feature", "wf-investigate"):
                self.assertIn(name, lines[0])
            self.assertNotIn("wf-independent", lines[0])
            self.assertIn("rename", lines[0])
            # The per-collision lines are unchanged.
            self.assertEqual(sum(line.startswith("render_agent_surfaces: PARTIAL - ")
                                 for line in result.stderr.splitlines()), 2, result.stderr)

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            _repo(root)
            assert_one_summary(self._render_argv(root, declaration, ["--repo-root", str(root)]))
            observed = []

            def setup_child(argv, **kwargs):
                self.assertNotIn("--manifest", argv)
                self.assertEqual(Path(argv[1]).name, "render_platform_surfaces.py")
                result = self._render_argv(root, declaration, list(argv[2:]))
                observed.append(result)
                return subprocess.CompletedProcess(argv, result.returncode, result.stdout, result.stderr)

            with patch.object(setup_wavefoundry.subprocess_util, "isolated_run", side_effect=setup_child):
                self.assertEqual(setup_wavefoundry._run_render_platform_surfaces(root), 0)
            self.assertEqual(len(observed), 1)
            assert_one_summary(observed[0])
            manifest = Path(temp) / "manifest.json"
            result = self._render_argv(root, declaration, ["--repo-root", str(root), "--manifest", str(manifest)])
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(summaries(result.stderr), [])
            self.assertTrue(json.loads(manifest.read_text())["partial_skill_delivery"])
            clean = self._render_argv(root, {"wf-independent": VALID_SPEC}, ["--repo-root", str(root)])
            self.assertEqual(clean.returncode, 0, clean.stderr)
            self.assertEqual(summaries(clean.stderr), [])
        self.assertEqual(rps.PARTIAL_SKILL_DELIVERY_PREFIX, prefix)

    def test_platform_entry_point_renders_a_valid_declaration(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            _repo(root)
            result = self._run_main("render_platform_surfaces", root, VALID)
            self.assertEqual(result.returncode, 0, result.stderr)
            for host in HOSTS:
                self.assertEqual((root / host / "skills" / "acme-deploy" / "SKILL.md").read_text(encoding="utf-8"),
                                 EXPECTED_DOCUMENT)


class ServerToleratesSkillDeclarationTests(unittest.TestCase):
    """AC-3: the skill declaration is never fatal to the server."""

    def test_a_skills_only_declaration_is_not_a_tool_declaration(self) -> None:
        with base_declaration():
            stock_tiers = mcp_tool_roster.all_tool_tiers()
        with base_declaration(EXTENSION_SKILLS=INVALID):
            self.assertFalse(ext.declared())
            self.assertEqual(mcp_tool_roster.all_tool_tiers(), stock_tiers)
            mcp_tool_roster.allow_rules(include_write=True)
            ext.validate_declaration(core_tools=set(mcp_tool_roster.TOOL_TIERS) - mcp_tool_roster.RUNNER_TOOLS,
                                     runner_tools=mcp_tool_roster.RUNNER_TOOLS)

    def test_server_info_lists_declared_skills_and_problems(self) -> None:
        from server_tools_support import load_server
        srv = load_server()
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            with base_declaration():
                stock = srv.wf_server_info_response(root)["data"]["extensions"]
            self.assertEqual(stock["skills"], [])
            self.assertNotIn("skill_problems", stock)
            with base_declaration(EXTENSION_SKILLS=VALID):
                valid = srv.wf_server_info_response(root)
            self.assertEqual(valid["data"]["extensions"]["skills"], ["acme-deploy"])
            self.assertNotIn("skill_problems", valid["data"]["extensions"])
            declaration = {**VALID, "wf-acme": _spec(title="true")}
            with base_declaration(EXTENSION_SKILLS=declaration):
                response = srv.wf_server_info_response(root)
            extensions = response["data"]["extensions"]
            self.assertEqual(extensions["skills"], ["acme-deploy", "wf-acme"])
            self.assertEqual(extensions["skill_problems"], ext.skill_declaration_problems(declaration))
            self.assertTrue(any("'wf-acme' title" in p for p in extensions["skill_problems"]))


# ---- Wave 1zyb3 (change 1zxnu): ownership marker, orphans, templates ----------

TEMPLATE = "lifecycle-prompts/review-plan.prompt.md"
PACKAGED_TEMPLATE = SCRIPTS_ROOT.parent / "install" / TEMPLATE
KEEP_SPEC = _spec(title="Keep Me", prompt_doc="docs/prompts/keep-me.prompt.md")


# Wave 2136r (change 2136l): the operator-owned skills, named literally so the
# oracle does not read the registry field it checks (default vocabulary profile).
# The close skills by key: a renamed profile names them its own way (change 2134q).
MANUAL_ONLY_CLAUDE_SKILLS = frozenset({vp.skill_name("close-wave"), vp.skill_name("close-change"),
                                       "wf-package", "wf-upgrade"})


def _head_document(skill: "ras.Skill", host: "str | None" = None) -> str:
    """The SKILL.md bytes HEAD renders for a framework skill: frontmatter, blank line, body.

    On the Claude host an operator-owned skill also carries the manual-only key.
    """
    manual_only = (
        "disable-model-invocation: true\n"
        if host == ".claude" and skill.name in MANUAL_ONLY_CLAUDE_SKILLS
        else ""
    )
    description = skill.description
    body = skill.body
    if host == ".claude" and skill.name == "wf-investigate":
        description += " Use wf-explain for plan, spec or wave walkthroughs, even when checking evidence."
        body = ras._CLAUDE_INVESTIGATOR_SKILL_BODY
    if skill.scripted_orchestration:
        # Wave 25a5t: the review and implementation skills append a per-host line.
        line = ras.scripted_orchestration_line(f"{host}/skills" if host else None)
        body = f"{body.rstrip(chr(10))}\n{line}\n"
    return f"---\nname: {skill.name}\ndescription: {description}\n{manual_only}---\n\n{body}"


def _render_capturing(func, root: Path) -> "tuple[list[str], str]":
    err = io.StringIO()
    with contextlib.redirect_stderr(err):
        written = func(root)
    return written, err.getvalue()


def _dir_link(link: Path, target: Path) -> str:
    """A directory symlink, or a junction on Windows when symlinks need a privilege."""
    try:
        link.symlink_to(target, target_is_directory=True)
        return "symlink"
    except (OSError, NotImplementedError):
        if os.name == "nt":
            import _winapi  # noqa: PLC0415

            _winapi.CreateJunction(str(target), str(link))
            return "junction"
        raise unittest.SkipTest("directory links are unavailable here")


def _write(path: Path, content: "str | bytes") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(content, bytes):
        path.write_bytes(content)
    else:
        path.write_bytes(content.encode("utf-8"))


class DeclaredSkillMarkerTests(unittest.TestCase):
    """AC-1: declared skills carry the marker as the first body line; wf- skills do not move."""

    def test_rendered_declared_skill_has_two_frontmatter_keys_and_the_marker_first(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir, base_declaration(EXTENSION_SKILLS=VALID):
            root = Path(temp_dir)
            _repo(root)
            ras.render_skills(root)
            for host in HOSTS:
                lines = (root / host / "skills/acme-deploy/SKILL.md").read_text(encoding="utf-8").split("\n")
                self.assertEqual(lines[0], "---")
                close = lines.index("---", 1)
                self.assertEqual([line.split(":", 1)[0] for line in lines[1:close]], ["name", "description"])
                self.assertEqual(lines[close + 1], "")
                self.assertEqual(lines[close + 2], MARKER)

    def test_marker_detection_needs_the_first_body_line(self) -> None:
        self.assertTrue(ras.has_declared_skill_marker(EXPECTED_DOCUMENT))
        self.assertTrue(ras.has_declared_skill_marker(EXPECTED_DOCUMENT.replace("\n", "\r\n")))
        self.assertFalse(ras.has_declared_skill_marker(LEGACY_DOCUMENT))
        elsewhere = LEGACY_DOCUMENT.replace("# Deploy Acme (skill)\n", f"# Deploy Acme (skill)\n\n{MARKER}\n")
        self.assertIn(MARKER, elsewhere)
        self.assertFalse(ras.has_declared_skill_marker(elsewhere))
        self.assertFalse(ras.has_declared_skill_marker(f"{MARKER}\n# no frontmatter\n"))
        self.assertFalse(ras.has_declared_skill_marker(f"---\nname: x\n{MARKER}\n"))
        self.assertFalse(ras.has_declared_skill_marker(EXPECTED_DOCUMENT.replace(MARKER, MARKER + " ")))

    def test_framework_skills_keep_their_head_bytes(self) -> None:
        for skill in ras.SKILL_REGISTRY:
            with self.subTest(skill=skill.name):
                self.assertFalse(skill.declared)
                self.assertEqual(ras.skill_document(skill), _head_document(skill))
                self.assertEqual(ras.skill_document(skill, ".claude/skills"), _head_document(skill, ".claude"))
                self.assertNotIn(MARKER, ras.skill_document(skill))
        with tempfile.TemporaryDirectory() as temp_dir, base_declaration(EXTENSION_SKILLS=VALID):
            root = Path(temp_dir)
            _repo(root)
            ras.render_skills(root)
            for skill in ras.SKILL_REGISTRY:
                if skill.requires_doc and not (root / skill.requires_doc).is_file():
                    continue
                for host in HOSTS:
                    self.assertEqual((root / host / "skills" / skill.name / "SKILL.md").read_bytes(),
                                     _head_document(skill, host).encode("utf-8"))


class DeclaredSkillOwnershipTests(unittest.TestCase):
    """AC-2 and AC-3: an unmarked SKILL.md is never overwritten unless it is the pre-marker rendering."""

    HAND = "---\nname: acme-deploy\ndescription: Mine.\n---\n\n# My own skill\n"

    def test_hand_written_skill_is_refused_and_reported(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir, base_declaration(EXTENSION_SKILLS=VALID):
            root = Path(temp_dir)
            _repo(root)
            hand = root / ".claude/skills/acme-deploy/SKILL.md"
            _write(hand, self.HAND)
            # A renamed profile's install carries the manifest (else the render
            # adds its migration notice); a no-op under the shipped names (2134q).
            prime_profile_render(root)
            written, err = _render_capturing(ras.render_agent_surfaces, root)
            self.assertEqual(hand.read_bytes(), self.HAND.encode("utf-8"))
            self.assertNotIn(".claude/skills/acme-deploy/SKILL.md", written)
            notices = [line for line in err.splitlines() if "NOTICE" in line]
            self.assertEqual(len(notices), 1, err)
            self.assertIn(".claude/skills/acme-deploy/SKILL.md", notices[0])
            self.assertIn("rename the declared skill", notices[0])
            self.assertIn("remove or rename the hand-written folder", notices[0])
            # Every other skill and surface still renders.
            for host in (".codex", ".agents"):
                self.assertIn(f"{host}/skills/acme-deploy/SKILL.md", written)
            self.assertIn(f".claude/skills/{vp.skill_name('plan-change')}/SKILL.md", written)
            self.assertIn(".claude/agents/investigator.md", written)

    def test_pre_marker_rendering_is_adopted_lf_and_crlf(self) -> None:
        for label, legacy in (("lf", LEGACY_DOCUMENT), ("crlf", LEGACY_DOCUMENT.replace("\n", "\r\n"))):
            with self.subTest(label), tempfile.TemporaryDirectory() as temp_dir, \
                    base_declaration(EXTENSION_SKILLS=VALID):
                root = Path(temp_dir)
                _repo(root)
                for host in HOSTS:
                    _write(root / host / "skills/acme-deploy/SKILL.md", legacy)
                written, err = _render_capturing(ras.render_skills, root)
                self.assertNotIn("NOTICE", err)
                for host in HOSTS:
                    rel = f"{host}/skills/acme-deploy/SKILL.md"
                    self.assertIn(rel, written)
                    self.assertEqual((root / rel).read_bytes(), EXPECTED_DOCUMENT.encode("utf-8"))

    def test_one_byte_off_the_pre_marker_rendering_is_refused(self) -> None:
        near = LEGACY_DOCUMENT.replace("Never deploy", "Never Deploy")
        self.assertEqual(len(near), len(LEGACY_DOCUMENT))
        for label, content in (("changed", near), ("appended", LEGACY_DOCUMENT + "x")):
            with self.subTest(label), tempfile.TemporaryDirectory() as temp_dir, \
                    base_declaration(EXTENSION_SKILLS=VALID):
                root = Path(temp_dir)
                _repo(root)
                target = root / ".codex/skills/acme-deploy/SKILL.md"
                _write(target, content)
                written, err = _render_capturing(ras.render_skills, root)
                self.assertEqual(target.read_bytes(), content.encode("utf-8"))
                self.assertNotIn(".codex/skills/acme-deploy/SKILL.md", written)
                self.assertIn(".codex/skills/acme-deploy/SKILL.md", err)

    def test_a_marked_file_is_overwritten(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir, base_declaration(EXTENSION_SKILLS=VALID):
            root = Path(temp_dir)
            _repo(root)
            target = root / ".claude/skills/acme-deploy/SKILL.md"
            _write(target, EXPECTED_DOCUMENT.replace("Never deploy", "Old text"))
            written, err = _render_capturing(ras.render_skills, root)
            self.assertNotIn("NOTICE", err)
            self.assertIn(".claude/skills/acme-deploy/SKILL.md", written)
            self.assertEqual(target.read_bytes(), EXPECTED_DOCUMENT.encode("utf-8"))


class DeclaredSkillOrphanTests(unittest.TestCase):
    """AC-4 and AC-5: undeclared marked folders are removed; everything else is left alone."""

    def test_removed_declaration_removes_only_the_owned_folder(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir, tempfile.TemporaryDirectory() as outside_dir:
            root = Path(temp_dir)
            outside = Path(outside_dir)
            _repo(root)
            with base_declaration(EXTENSION_SKILLS={**VALID, "keep-me": KEEP_SPEC}):
                ras.render_skills(root)  # keep-me is gated off: no prompt doc
            skills = root / ".claude/skills"
            kept = {
                # Marked, and its name casefolds to the still-declared keep-me.
                "Keep-Me/SKILL.md": EXPECTED_DOCUMENT,
                # Unmarked, hand-written.
                "hand-made/SKILL.md": LEGACY_DOCUMENT,
                # A shared prefix conveys no ownership.
                "wf-custom/SKILL.md": LEGACY_DOCUMENT,
                # Marked, with an extra entry.
                "wf-extra-entry/SKILL.md": EXPECTED_DOCUMENT,
                "wf-extra-entry/notes.txt": "operator notes\n",
            }
            for rel, content in kept.items():
                _write(skills / rel, content)
            _write(outside / "target/SKILL.md", EXPECTED_DOCUMENT)
            kind = _dir_link(skills / "wf-linked", outside / "target")
            # A real folder whose SKILL.md is a link to a marked file elsewhere.
            (skills / "wf-file-link").mkdir()
            try:
                (skills / "wf-file-link" / "SKILL.md").symlink_to(outside / "target" / "SKILL.md")
                file_link = True
            except (OSError, NotImplementedError):
                file_link = False
            before_kept = {rel: (skills / rel).read_bytes() for rel in kept}
            before_outside = _snapshot(outside)
            with base_declaration(EXTENSION_SKILLS={"keep-me": KEEP_SPEC}):
                written, err = _render_capturing(ras.render_skills, root)
            for host in HOSTS:
                rel = f"{host}/skills/acme-deploy/SKILL.md"
                self.assertIn(rel, written)
                self.assertFalse((root / host / "skills" / "acme-deploy").exists(), host)
            self.assertEqual({rel: (skills / rel).read_bytes() for rel in kept}, before_kept)
            self.assertEqual(sorted(p.name for p in (skills / "wf-extra-entry").iterdir()), ["SKILL.md", "notes.txt"])
            self.assertEqual(_snapshot(outside), before_outside, kind)
            self.assertTrue(os.path.lexists(skills / "wf-linked"))
            if file_link:
                self.assertTrue((skills / "wf-file-link" / "SKILL.md").is_symlink())
            notices = [line for line in err.splitlines() if "NOTICE" in line]
            self.assertEqual(len(notices), 1, err)
            self.assertIn(".claude/skills/wf-extra-entry", notices[0])
            self.assertFalse(any("wf-linked" in rel or "Keep-Me" in rel or "hand-made" in rel
                                 or "wf-custom" in rel or "wf-extra-entry" in rel for rel in written), written)

    def test_gated_off_declared_skill_keeps_its_marked_folder(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir, base_declaration(EXTENSION_SKILLS=VALID):
            root = Path(temp_dir)
            _repo(root)
            ras.render_skills(root)
            (root / PROMPT_DOC).unlink()
            before = _snapshot(root)
            self.assertEqual(ras.render_skills(root), [])
            self.assertEqual(_snapshot(root), before)
            self.assertTrue((root / ".claude/skills/acme-deploy/SKILL.md").is_file())

    def test_linked_host_skills_root_still_raises_before_any_write(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir, tempfile.TemporaryDirectory() as outside_dir:
            root = Path(temp_dir)
            outside = Path(outside_dir)
            _repo(root)
            _write(outside / "orphan/SKILL.md", EXPECTED_DOCUMENT)
            _dir_link(root / ".claude/skills", outside)
            before = _snapshot(root)
            before_outside = _snapshot(outside)
            with base_declaration(), self.assertRaises(RuntimeError):
                ras.render_skills(root)
            self.assertEqual(_snapshot(root), before)
            self.assertEqual(_snapshot(outside), before_outside)

    def test_orphan_folder_gaining_an_entry_after_the_decision_survives(self) -> None:
        """Wave 1zyb3 delivery repair (DEL-4b): removal is unlink + rmdir,
        never rmtree; an entry that appears between the orphan decision and
        the removal survives with its folder, reported in a NOTICE."""
        from unittest import mock

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            _repo(root)
            with base_declaration(EXTENSION_SKILLS=VALID):
                ras.render_skills(root)
            real = ras._declared_skill_orphans

            def _decide_then_add(active_skill_roots):
                orphans = real(active_skill_roots)
                for orphan in orphans:
                    (orphan.folder / ".DS_Store").write_bytes(b"late")
                return orphans

            with base_declaration(), mock.patch.object(ras, "_declared_skill_orphans", _decide_then_add):
                written, err = _render_capturing(ras.render_skills, root)
            for host in HOSTS:
                folder = root / host / "skills" / "acme-deploy"
                self.assertIn(f"{host}/skills/acme-deploy/SKILL.md", written)
                self.assertFalse((folder / "SKILL.md").exists(), host)
                self.assertEqual((folder / ".DS_Store").read_bytes(), b"late", host)
                self.assertIn(f"{host}/skills/acme-deploy could not be removed", err)
            notices = [line for line in err.splitlines() if "NOTICE" in line]
            self.assertEqual(len(notices), len(HOSTS), err)
            self.assertNotIn(str(root), err)
            # Wave 200xy (200v2): the NOTICE names the rmdir failure's class.
            for notice in notices:
                self.assertIn("(OSError)", notice)

    def test_failed_orphan_unlink_raises_path_free_before_any_write(self) -> None:
        """Wave 200xy (200v2): a failed orphan SKILL.md unlink raises
        RuntimeError naming the relative path and the exception class only,
        and stops the render before any skill write or prompt creation."""
        from unittest import mock

        other_prompt = "docs/prompts/other-skill.prompt.md"
        other = {"other-skill": _spec(title="Other Skill", prompt_doc=other_prompt,
                                      prompt_doc_template=TEMPLATE)}
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            _repo(root)
            with base_declaration(EXTENSION_SKILLS=VALID):
                ras.render_skills(root)
            before = _snapshot(root)
            real_unlink = os.unlink

            def _locked_unlink(path, *args, **kwargs):
                # Wave 200ey (200eu): the removal is descriptor-relative on
                # POSIX (``os.unlink("SKILL.md", dir_fd=...)``) and by path on
                # Windows; both spellings end in SKILL.md.
                if os.fspath(path).endswith("SKILL.md"):
                    raise PermissionError(13, "Permission denied", str(root / "x" / "SKILL.md"))
                return real_unlink(path, *args, **kwargs)

            with base_declaration(EXTENSION_SKILLS=other), \
                    mock.patch.object(ras.os, "unlink", _locked_unlink), \
                    self.assertRaises(RuntimeError) as caught:
                ras.render_skills(root)
            message = str(caught.exception)
            self.assertRegex(message, r"(\.codex|\.claude|\.agents)/skills/acme-deploy/SKILL\.md")
            self.assertIn("(PermissionError)", message)
            self.assertNotIn(str(root), message)
            self.assertNotIn(str(root.resolve()), message)
            self.assertNotIn("Permission denied", message)
            # Nothing was written after the failure: no skill folder for the
            # newly declared skill, no materialized prompt creation, and the
            # tree is exactly as before the render.
            self.assertFalse((root / other_prompt).exists())
            for host in HOSTS:
                self.assertFalse((root / host / "skills" / "other-skill").exists(), host)
            self.assertEqual(_snapshot(root), before)


class JudgedRemovalTests(unittest.TestCase):
    """Wave 200ey (change 200eu), AC-1 and AC-8: an orphan or stale skill path
    is removed only while it is still the entry judged. Each case runs the
    descriptor-relative branch (Linux, macOS, WSL2) and the by-path branch
    native Windows takes (simulated here by turning ``dir_fd`` off). On real
    Windows the by-path re-check leaves the documented window between the
    re-check and the removal, which an injection at the decision boundary
    cannot reach."""

    BRANCHES = ("descriptor", "by-path")

    @staticmethod
    def _branch(name: str):
        from unittest import mock

        if name == "descriptor":
            # ``getattr``: the same test runs against the unfixed module.
            if not getattr(ras, "_descriptor_removal", lambda: True)():
                raise unittest.SkipTest("dir_fd removal is unavailable on this platform")
            return contextlib.nullcontext()
        return mock.patch.object(ras.contained_files, "_dir_fd_supported", return_value=False)

    def _orphaned_repo(self, root: Path) -> None:
        _repo(root, hosts=(".claude",))
        with base_declaration(EXTENSION_SKILLS=VALID):
            ras.render_skills(root)

    def _render_with_swap(self, root: Path, swap, branch: str) -> "tuple[list[str], str]":
        from unittest import mock

        real = ras._declared_skill_orphans

        def _decide_then_swap(active_skill_roots):
            orphans = real(active_skill_roots)
            for orphan in orphans:
                swap(orphan[2])  # the folder (index: the unfixed module returns tuples)
            return orphans

        with base_declaration(), self._branch(branch), \
                mock.patch.object(ras, "_declared_skill_orphans", _decide_then_swap):
            return _render_capturing(ras.render_skills, root)

    def _assert_skipped_notice(self, err: str, rel: str, root: Path) -> None:
        notices = [line for line in err.splitlines() if "NOTICE" in line]
        self.assertEqual(len(notices), 1, err)
        self.assertIn(rel, notices[0])
        self.assertIn("the entry changed after it was judged", notices[0])
        self.assertNotIn(str(root), err)
        self.assertNotIn(str(root.resolve()), err)

    def test_an_unchanged_orphan_is_removed_on_both_branches(self) -> None:
        for branch in self.BRANCHES:
            with self.subTest(branch=branch), tempfile.TemporaryDirectory() as temp_dir:
                root = Path(temp_dir)
                self._orphaned_repo(root)
                written, err = self._render_with_swap(root, lambda folder: None, branch)
                self.assertIn(".claude/skills/acme-deploy/SKILL.md", written)
                self.assertFalse(os.path.lexists(root / ".claude/skills/acme-deploy"))
                self.assertNotIn("NOTICE", err)

    def test_a_folder_replaced_after_the_decision_is_left_in_place(self) -> None:
        def swap(folder: Path) -> None:
            folder.rename(folder.with_name("moved-away"))
            _write(folder / "SKILL.md", EXPECTED_DOCUMENT)

        for branch in self.BRANCHES:
            with self.subTest(branch=branch), tempfile.TemporaryDirectory() as temp_dir:
                root = Path(temp_dir)
                self._orphaned_repo(root)
                written, err = self._render_with_swap(root, swap, branch)
                folder = root / ".claude/skills/acme-deploy"
                self.assertEqual((folder / "SKILL.md").read_bytes(), EXPECTED_DOCUMENT.encode("utf-8"))
                self.assertNotIn(".claude/skills/acme-deploy/SKILL.md", written)
                self._assert_skipped_notice(err, ".claude/skills/acme-deploy/SKILL.md", root)

    def test_a_skill_file_replaced_after_the_decision_is_left_in_place(self) -> None:
        def swap(folder: Path) -> None:
            _write(folder / "replacement.tmp", EXPECTED_DOCUMENT)
            os.replace(folder / "replacement.tmp", folder / "SKILL.md")

        for branch in self.BRANCHES:
            with self.subTest(branch=branch), tempfile.TemporaryDirectory() as temp_dir:
                root = Path(temp_dir)
                self._orphaned_repo(root)
                written, err = self._render_with_swap(root, swap, branch)
                self.assertTrue((root / ".claude/skills/acme-deploy/SKILL.md").is_file())
                self.assertNotIn(".claude/skills/acme-deploy/SKILL.md", written)
                self._assert_skipped_notice(err, ".claude/skills/acme-deploy/SKILL.md", root)

    def test_a_skill_file_swapped_for_a_link_is_left_and_its_target_untouched(self) -> None:
        with tempfile.TemporaryDirectory() as outside_dir:
            outside = Path(outside_dir) / "SKILL.md"
            _write(outside, EXPECTED_DOCUMENT)

            def swap(folder: Path) -> None:
                (folder / "SKILL.md").unlink()
                try:
                    (folder / "SKILL.md").symlink_to(outside)
                except (OSError, NotImplementedError):
                    raise unittest.SkipTest("file links are unavailable here")

            for branch in self.BRANCHES:
                with self.subTest(branch=branch), tempfile.TemporaryDirectory() as temp_dir:
                    root = Path(temp_dir)
                    self._orphaned_repo(root)
                    written, err = self._render_with_swap(root, swap, branch)
                    self.assertTrue((root / ".claude/skills/acme-deploy/SKILL.md").is_symlink())
                    self.assertEqual(outside.read_bytes(), EXPECTED_DOCUMENT.encode("utf-8"))
                    self.assertNotIn(".claude/skills/acme-deploy/SKILL.md", written)
                    self._assert_skipped_notice(err, ".claude/skills/acme-deploy/SKILL.md", root)

    def test_a_folder_replaced_by_one_holding_a_hard_link_to_the_judged_file_is_left(self) -> None:
        """The judged file's identity alone is not enough: the folder holding
        it must still be the judged folder (a hard link keeps the file's
        identity in a different folder)."""

        def swap(folder: Path) -> None:
            moved = folder.with_name("moved-away")
            folder.rename(moved)
            folder.mkdir()
            try:
                os.link(moved / "SKILL.md", folder / "SKILL.md")
            except (OSError, NotImplementedError):
                raise unittest.SkipTest("hard links are unavailable here")

        for branch in self.BRANCHES:
            with self.subTest(branch=branch), tempfile.TemporaryDirectory() as temp_dir:
                root = Path(temp_dir)
                self._orphaned_repo(root)
                written, err = self._render_with_swap(root, swap, branch)
                self.assertTrue((root / ".claude/skills/acme-deploy/SKILL.md").is_file())
                self.assertNotIn(".claude/skills/acme-deploy/SKILL.md", written)
                self._assert_skipped_notice(err, ".claude/skills/acme-deploy/SKILL.md", root)

    def test_a_skill_file_swapped_while_its_marker_is_read_is_not_judged(self) -> None:
        """The marker is read from the file whose identity is recorded: a
        SKILL.md swapped between the ``lstat`` and the read is not an orphan."""
        from unittest import mock

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self._orphaned_repo(root)
            skill = root / ".claude/skills/acme-deploy/SKILL.md"
            real = ras.contained_files.read_contained
            swapped = []

            def _swap_then_read(read_root, path, **kwargs):
                # Between the orphan judgment's ``lstat`` and the contained read.
                if Path(path).parts[-2:] == ("acme-deploy", "SKILL.md") and not swapped:
                    swapped.append(True)
                    _write(skill.with_name("replacement.tmp"), EXPECTED_DOCUMENT)
                    os.replace(skill.with_name("replacement.tmp"), skill)
                return real(read_root, path, **kwargs)

            with base_declaration(), mock.patch.object(ras.contained_files, "read_contained", _swap_then_read):
                written, err = _render_capturing(ras.render_skills, root)
            self.assertTrue(swapped)
            self.assertTrue(skill.is_file())
            self.assertNotIn(".claude/skills/acme-deploy/SKILL.md", written)
            self.assertNotIn("NOTICE", err)

    # ---- AC-2: render_skills messages ----------------------------------------

    SENTINEL = "zq-sentinel-oserror-text"

    def _assert_path_free(self, message: str, root: Path, label: str, cls: str) -> None:
        self.assertNotIn(self.SENTINEL, message)
        for part in (str(root), str(root.resolve()), root.name):
            self.assertNotIn(part, message)
        self.assertIn(label, message)
        self.assertIn(cls, message)

    def _failing_resolve(self, name: str):
        real = Path.resolve

        def _resolve(path, *args, **kwargs):
            if path.name == name and ".claude" in path.parts:
                raise PermissionError(13, self.SENTINEL, str(path))
            return real(path, *args, **kwargs)

        return _resolve

    def test_render_skills_failure_messages_are_path_free(self) -> None:
        from unittest import mock

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self._stale_repo(root)
            with base_declaration(), mock.patch.object(Path, "resolve", self._failing_resolve("skills")), \
                    self.assertRaises(RuntimeError) as caught:
                ras.render_skills(root)
            self._assert_path_free(str(caught.exception), root, ".claude/skills", "PermissionError")
            with base_declaration(), mock.patch.object(Path, "resolve", self._failing_resolve("wf-plan-feature")), \
                    self.assertRaises(RuntimeError) as caught:
                ras.render_skills(root)
            self._assert_path_free(str(caught.exception), root, self.STALE, "PermissionError")
            real_unlink = os.unlink

            def _unlink(path, *args, **kwargs):
                if os.fspath(path).endswith("SKILL.md"):
                    raise PermissionError(13, self.SENTINEL, str(root / self.STALE))
                return real_unlink(path, *args, **kwargs)

            for branch in self.BRANCHES:
                with self.subTest(branch=branch), base_declaration(), self._branch(branch), \
                        mock.patch.object(ras.os, "unlink", _unlink), self.assertRaises(RuntimeError) as caught:
                    ras.render_skills(root)
                self._assert_path_free(str(caught.exception), root, self.STALE, "PermissionError")
            self.assertTrue((root / self.STALE).is_file())

    def test_orphan_listing_and_skill_read_failures_are_path_free(self) -> None:
        from unittest import mock

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self._orphaned_repo(root)
            real_iterdir = Path.iterdir

            def _iterdir(path):
                if path.name == "skills":
                    raise PermissionError(13, self.SENTINEL, str(path))
                return real_iterdir(path)

            with base_declaration(), mock.patch.object(Path, "iterdir", _iterdir), \
                    self.assertRaises(RuntimeError) as caught:
                ras.render_skills(root)
            self._assert_path_free(str(caught.exception), root, ".claude/skills", "PermissionError")
            with base_declaration(EXTENSION_SKILLS=VALID), \
                    mock.patch.object(ras, "_read_repo_bytes",
                                      side_effect=PermissionError(13, self.SENTINEL, str(root))), \
                    self.assertRaises(RuntimeError) as caught:
                ras.render_skills(root)
            self._assert_path_free(str(caught.exception), root, ".claude/skills/acme-deploy/SKILL.md",
                                   "PermissionError")

    # ---- AC-8: stale skill paths ---------------------------------------------

    STALE = ".claude/skills/wf-plan-feature/SKILL.md"

    def _stale_repo(self, root: Path) -> None:
        _repo(root, hosts=(".claude",))
        _write(root / self.STALE, "# retired skill\n")

    def _render_stale_with_swap(self, root: Path, swap, branch: str) -> "tuple[list[str], str]":
        from unittest import mock

        real = ras._judge_stale_skill_paths

        def _judge_then_swap(judge_root, stale_paths):
            judged = real(judge_root, stale_paths)
            swap(root / self.STALE)
            return judged

        with base_declaration(), self._branch(branch), \
                mock.patch.object(ras, "_judge_stale_skill_paths", _judge_then_swap):
            return _render_capturing(ras.render_skills, root)

    def test_an_unchanged_stale_file_and_its_folder_are_removed(self) -> None:
        for branch in self.BRANCHES:
            with self.subTest(branch=branch), tempfile.TemporaryDirectory() as temp_dir:
                root = Path(temp_dir)
                self._stale_repo(root)
                written, err = self._render_stale_with_swap(root, lambda path: None, branch)
                self.assertIn(self.STALE, written)
                self.assertFalse(os.path.lexists(root / ".claude/skills/wf-plan-feature"))
                self.assertNotIn("NOTICE", err)

    def test_a_stale_file_replaced_after_the_decision_is_left_in_place(self) -> None:
        def swap(path: Path) -> None:
            _write(path.with_name("replacement.tmp"), "# operator file\n")
            os.replace(path.with_name("replacement.tmp"), path)

        for branch in self.BRANCHES:
            with self.subTest(branch=branch), tempfile.TemporaryDirectory() as temp_dir:
                root = Path(temp_dir)
                self._stale_repo(root)
                written, err = self._render_stale_with_swap(root, swap, branch)
                self.assertEqual((root / self.STALE).read_bytes(), b"# operator file\n")
                self.assertNotIn(self.STALE, written)
                self._assert_skipped_notice(err, self.STALE, root)

    def test_a_stale_file_swapped_for_a_link_is_left_and_its_target_untouched(self) -> None:
        with tempfile.TemporaryDirectory() as outside_dir:
            outside = Path(outside_dir) / "target.md"
            _write(outside, "# outside\n")

            def swap(path: Path) -> None:
                path.unlink()
                try:
                    path.symlink_to(outside)
                except (OSError, NotImplementedError):
                    raise unittest.SkipTest("file links are unavailable here")

            for branch in self.BRANCHES:
                with self.subTest(branch=branch), tempfile.TemporaryDirectory() as temp_dir:
                    root = Path(temp_dir)
                    self._stale_repo(root)
                    written, err = self._render_stale_with_swap(root, swap, branch)
                    self.assertTrue((root / self.STALE).is_symlink())
                    self.assertEqual(outside.read_bytes(), b"# outside\n")
                    self.assertNotIn(self.STALE, written)
                    self._assert_skipped_notice(err, self.STALE, root)


class PromptDocTemplateTests(unittest.TestCase):
    """AC-6 and AC-7: the optional prompt_doc_template key."""

    def assert_refused(self, value: object, rule: str) -> None:
        problems = ext.skill_declaration_problems({"acme": _spec(prompt_doc_template=value)})
        named = [p for p in problems if "prompt_doc_template" in p and rule in p]
        self.assertEqual(len(named), 1, problems)

    def test_valid_template_is_accepted(self) -> None:
        self.assertEqual(ext.SKILL_OPTIONAL_KEYS, ("prompt_doc_template",))
        for value in (TEMPLATE, "acme.prompt.md", "acme/sub/deploy.prompt.md"):
            with self.subTest(value=value):
                self.assertEqual(ext.skill_declaration_problems({"acme": _spec(prompt_doc_template=value)}), [])

    def test_each_rule_is_named(self) -> None:
        for value, rule in (("/install/a.prompt.md", "absolute"), ("a/../b.prompt.md", "'..'"),
                            ("a\\b.prompt.md", "backslash"), ("c:a.prompt.md", "':'"),
                            ("a/b.md", "must end in .prompt.md"), (7, "non-empty string"),
                            ("a/./b.prompt.md", "'..'"), ("a//b.prompt.md", "'..'"),
                            ("a`b.prompt.md", "backtick"), ("a\nb.prompt.md", "control")):
            with self.subTest(value=value):
                self.assert_refused(value, rule)
        problems = ext.skill_declaration_problems({"acme": _spec(prompt_doc_template=TEMPLATE, extra=1)})
        self.assertEqual([p for p in problems if "unknown key" in p], ["skill 'acme': unknown key(s) extra"])
        problems = ext.skill_declaration_problems({"acme": _spec(prompt_doc=_DROP, prompt_doc_template=TEMPLATE)})
        self.assertTrue(any("missing key(s) prompt_doc" in p for p in problems), problems)

    def test_absent_doc_is_created_from_the_template_and_the_skill_renders(self) -> None:
        declaration = {"acme-deploy": _spec(prompt_doc_template=TEMPLATE)}
        with tempfile.TemporaryDirectory() as temp_dir, base_declaration(EXTENSION_SKILLS=declaration):
            root = Path(temp_dir)
            _repo(root, prompt=False)
            written = ras.render_skills(root)
            self.assertIn(PROMPT_DOC, written)
            expected = PACKAGED_TEMPLATE.read_text(encoding="utf-8").replace(
                "{{generated_at}}", time.strftime("%Y-%m-%d"))
            self.assertIn("{{generated_at}}", PACKAGED_TEMPLATE.read_text(encoding="utf-8"))
            self.assertEqual((root / PROMPT_DOC).read_text(encoding="utf-8"), expected)
            for host in HOSTS:
                self.assertIn(f"{host}/skills/acme-deploy/SKILL.md", written)
            # The doc now exists, so a second render creates nothing and is quiet.
            self.assertEqual(ras._declared_prompt_doc_creations(root), {})
            self.assertEqual(ras.render_skills(root), [])

    def test_a_skipped_prompt_doc_is_not_created_and_its_skill_waits(self) -> None:
        """Wave 200xy (200xx): a prompt doc in ``skip_paths`` (an unrecorded
        profile prompt path) is not created; its skill renders once it is."""
        declaration = {"acme-deploy": _spec(prompt_doc_template=TEMPLATE)}
        with tempfile.TemporaryDirectory() as temp_dir, base_declaration(EXTENSION_SKILLS=declaration):
            root = Path(temp_dir)
            _repo(root, prompt=False)
            written = ras.render_skills(root, skip_paths=frozenset({PROMPT_DOC}))
            self.assertFalse(os.path.lexists(root / PROMPT_DOC))
            self.assertNotIn(PROMPT_DOC, written)
            for host in HOSTS:
                self.assertFalse((root / host / "skills" / "acme-deploy").exists(), host)
            written = ras.render_skills(root)
            self.assertIn(PROMPT_DOC, written)
            self.assertIn(".codex/skills/acme-deploy/SKILL.md", written)

    def test_target_template_wins_and_an_existing_doc_is_kept(self) -> None:
        declaration = {"acme-deploy": _spec(prompt_doc_template="acme/deploy.prompt.md")}
        with tempfile.TemporaryDirectory() as temp_dir, base_declaration(EXTENSION_SKILLS=declaration):
            root = Path(temp_dir)
            _repo(root, prompt=False)
            _write(root / ".wavefoundry/framework/install/acme/deploy.prompt.md", "# Acme\n\nLast verified: {{generated_at}}\n")
            ras.render_skills(root)
            self.assertTrue((root / PROMPT_DOC).read_text(encoding="utf-8").startswith("# Acme\n\nLast verified: 2"))
            _write(root / PROMPT_DOC, "# operator copy\n")
            written = ras.render_agent_surfaces(root)
            self.assertNotIn(PROMPT_DOC, written)
            self.assertEqual((root / PROMPT_DOC).read_bytes(), b"# operator copy\n")

    def test_missing_template_raises_naming_it_before_any_write(self) -> None:
        declaration = {"acme-deploy": _spec(prompt_doc_template="acme/none.prompt.md")}
        for render in (ras.render_agent_surfaces, ras.render_skills, ras.preflight_agent_surface_paths):
            with self.subTest(render=render.__name__), tempfile.TemporaryDirectory() as temp_dir, \
                    base_declaration(EXTENSION_SKILLS=declaration):
                root = Path(temp_dir)
                _repo(root, prompt=False)
                (root / ras.REVIEW_PLAN_OLD_PROMPT).write_text("# legacy\n", encoding="utf-8")
                before = _snapshot(root)
                with self.assertRaises(RuntimeError) as caught:
                    render(root)
                self.assertIn("acme/none.prompt.md", str(caught.exception))
                # Wave 200ey (200eu): labels only, never an absolute path.
                self.assertIn(".wavefoundry/framework/install/acme/none.prompt.md", str(caught.exception))
                self.assertIn("the packaged fallback install/acme/none.prompt.md", str(caught.exception))
                for absolute in (str(root), str(root.resolve()), str(PACKAGED_TEMPLATE.parents[1])):
                    self.assertNotIn(absolute, str(caught.exception))
                self.assertEqual(_snapshot(root), before)
        # With the doc present the template is never needed.
        with tempfile.TemporaryDirectory() as temp_dir, base_declaration(EXTENSION_SKILLS=declaration):
            root = Path(temp_dir)
            _repo(root)
            ras.render_skills(root)
            self.assertEqual((root / PROMPT_DOC).read_text(encoding="utf-8"), "# Acme deploy\n")

    def test_preflight_contains_the_template_destination(self) -> None:
        # The prompt doc sits in its own folder, linked outside the repository,
        # so only the template destination itself can trip the containment.
        nested = "docs/prompts/acme/deploy.prompt.md"
        declaration = {"acme-deploy": _spec(prompt_doc=nested, prompt_doc_template=TEMPLATE)}
        with tempfile.TemporaryDirectory() as temp_dir, tempfile.TemporaryDirectory() as outside_dir, \
                base_declaration(EXTENSION_SKILLS=declaration):
            root = Path(temp_dir)
            _repo(root, prompt=False)
            _dir_link(root / "docs/prompts/acme", Path(outside_dir))
            for check in (ras.preflight_agent_surface_paths, ras.render_skills):
                with self.subTest(check=check.__name__), self.assertRaises(RuntimeError) as caught:
                    check(root)
                self.assertIn(nested, str(caught.exception))
            self.assertEqual(list(Path(outside_dir).iterdir()), [])

    def test_dangling_link_at_the_prompt_doc_is_present_and_never_written_through(self) -> None:
        """Wave 1zyb3 delivery repair (DEL-4a): ``lexists``, so a dangling
        link at the prompt doc is never followed by the template creation."""
        declaration = {"acme-deploy": _spec(prompt_doc_template=TEMPLATE)}
        with tempfile.TemporaryDirectory() as temp_dir, base_declaration(EXTENSION_SKILLS=declaration):
            root = Path(temp_dir)
            _repo(root, prompt=False)
            try:
                (root / PROMPT_DOC).symlink_to("acme-elsewhere.prompt.md")
            except (OSError, NotImplementedError) as exc:
                self.skipTest(f"symlinks unavailable: {exc}")
            self.assertEqual(ras._declared_prompt_doc_creations(root), {})
            written = ras.render_skills(root)
            self.assertNotIn(PROMPT_DOC, written)
            self.assertFalse((root / "docs/prompts/acme-elsewhere.prompt.md").exists())
            self.assertTrue((root / PROMPT_DOC).is_symlink())

    def test_template_creation_never_overwrites_a_doc_that_appears_after_the_check(self) -> None:
        """Wave 1zyb3 delivery repair (DEL-4c): the create is ``O_EXCL``, so
        a prompt doc written between the presence check and the create is
        neither truncated nor overwritten."""
        from unittest import mock

        declaration = {"acme-deploy": _spec(prompt_doc_template=TEMPLATE)}
        with tempfile.TemporaryDirectory() as temp_dir, base_declaration(EXTENSION_SKILLS=declaration):
            root = Path(temp_dir)
            _repo(root, prompt=False)
            real = ras._declared_prompt_doc_creations

            def _check_then_appear(repo_root):
                creations = real(repo_root)
                (root / PROMPT_DOC).write_bytes(b"# operator copy\n")
                return creations

            with mock.patch.object(ras, "_declared_prompt_doc_creations", _check_then_appear), \
                    self.assertRaises(RuntimeError):
                ras.render_skills(root)
            self.assertEqual((root / PROMPT_DOC).read_bytes(), b"# operator copy\n")


class StockDeclarationSkillBytesTests(unittest.TestCase):
    """AC-8: under the shipped empty declaration every skill path keeps its HEAD bytes."""

    def test_stock_render_matches_head_bytes(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir, base_declaration():
            root = Path(temp_dir)
            _repo(root)
            (root / "docs/prompts/package-wavefoundry.prompt.md").write_text("# p\n", encoding="utf-8")
            written = ras.render_agent_surfaces(root)
            skill_paths = sorted(rel for rel in written if "/skills/" in rel and rel.endswith("/SKILL.md"))
            expected = sorted(
                f"{host}/skills/{skill.name}/SKILL.md"
                for skill in ras.SKILL_REGISTRY for host in HOSTS
                if not skill.requires_doc or (root / skill.requires_doc).is_file()
            )
            self.assertEqual(skill_paths, expected)
            policy_paths = sorted(rel for rel in written if "/skills/" in rel and not rel.endswith("/SKILL.md"))
            expected_policies = sorted(
                f"{host}/skills/{name}/agents/openai.yaml"
                for host in (".codex", ".agents")
                for name in (vp.skill_name("close-wave"), vp.skill_name("close-change"), "wf-package", "wf-upgrade")
            )
            self.assertEqual(policy_paths, expected_policies)
            for rel in policy_paths:
                self.assertEqual((root / rel).read_bytes(), b"policy:\n  allow_implicit_invocation: false\n")
            by_name = {skill.name: skill for skill in ras.SKILL_REGISTRY}
            for rel in skill_paths:
                text = (root / rel).read_text(encoding="utf-8")
                if rel.startswith(".codex/skills/wf-investigate/"):
                    # The Codex investigator skill is also a review carrier with reconciled regions.
                    self.assertTrue(text.startswith(_head_document(by_name["wf-investigate"])[:200]))
                    continue
                self.assertEqual(text, _head_document(by_name[rel.split("/")[2]], rel.split("/")[0]), rel)
            self.assertFalse(any(MARKER in (root / rel).read_text(encoding="utf-8") for rel in skill_paths))


class ManualOnlyClaudeSkillTests(unittest.TestCase):
    """Wave 2136r (change 2136l): operator-owned skills are manual-only on the Claude host."""

    def _marked(self, root: Path) -> "set[str]":
        return {
            path.parent.name
            for path in (root / ".claude" / "skills").glob("*/SKILL.md")
            if "\ndisable-model-invocation: true\n" in path.read_text(encoding="utf-8").split("\n---\n", 1)[0] + "\n"
        }

    def test_exactly_the_operator_owned_skills_are_manual_only_on_claude(self) -> None:
        for with_package in (True, False):
            with self.subTest(with_package=with_package), tempfile.TemporaryDirectory() as temp_dir, base_declaration():
                root = Path(temp_dir)
                _repo(root)
                if with_package:
                    (root / "docs/prompts/package-wavefoundry.prompt.md").write_text("# p\n", encoding="utf-8")
                ras.render_skills(root)
                expected = set(MANUAL_ONLY_CLAUDE_SKILLS)
                if not with_package:
                    expected.discard("wf-package")
                self.assertEqual(self._marked(root), expected)
                for host in (".codex", ".agents"):
                    for path in (root / host / "skills").glob("*/SKILL.md"):
                        self.assertNotIn("disable-model-invocation", path.read_text(encoding="utf-8"), path)

    def test_rerender_over_pre_change_skill_updates_it_then_writes_nothing(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir, base_declaration():
            root = Path(temp_dir)
            _repo(root)
            ras.render_skills(root)
            close = next(skill for skill in ras.SKILL_REGISTRY if skill.name == vp.skill_name("close-wave"))
            rel = f".claude/skills/{close.name}/SKILL.md"
            (root / rel).write_text(_head_document(close), encoding="utf-8")
            self.assertEqual(ras.render_skills(root), [rel])
            self.assertEqual((root / rel).read_text(encoding="utf-8"), _head_document(close, ".claude"))
            self.assertEqual(ras.render_skills(root), [])


if __name__ == "__main__":
    unittest.main()
