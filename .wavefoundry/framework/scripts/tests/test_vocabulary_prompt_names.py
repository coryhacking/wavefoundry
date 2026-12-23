"""Vocabulary-derived lifecycle prompt names (wave 1zyb4, change 1zxnw).

``vocabulary_profile.PROMPT_NAME_OVERRIDES`` renames the eleven tier-named
lifecycle prompts; every consumer reads the derived names, and the renderer
moves already-rendered prompts, recording the applied names under
``prompt_names`` in the prompt-surface manifest.

Default pins (AC-1, AC-3, the per-template identity of AC-4) are marked
default-profile-only. Every profile test copies the scripts tree, applies the
``prompt-names`` asset to the copy the way a fork does, and runs a fresh
interpreter over it, so the module-level derived constants are the profile's.
"""
from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from record_layout_support import (
    DOCS_LINT_FIXTURE,
    apply_profile,
    copy_scripts_tree,
    default_profile_only,
    load_profile,
    shipped_default_profile,
)

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = SCRIPTS_DIR.parents[2]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import vocabulary_profile  # noqa: E402

PROFILE = load_profile("prompt-names")
OVERRIDES = PROFILE["modules"]["vocabulary_profile"]["PROMPT_NAME_OVERRIDES"]

# The shipped literal table (AC-1). The five item-tier prompts carry the
# spec names, with their earlier phrases as aliases.
DEFAULT_TABLE = {
    "plan-change": ("plan-spec", "Plan spec", ("Plan change",)),
    "create-wave": ("create-wave", "Create wave", ()),
    "add-change-to-wave": ("add-spec-to-wave", "Add spec to wave", ("Add change to wave",)),
    "remove-change-from-wave": ("remove-spec-from-wave", "Remove spec from wave", ("Remove change from wave",)),
    "prepare-wave": ("prepare-wave", "Prepare wave", ("Ready wave",)),
    "implement-wave": ("implement-wave", "Implement wave", ()),
    "implement-change": ("implement-spec", "Implement spec", ("Implement change",)),
    "pause-wave": ("pause-wave", "Pause wave", ()),
    "review-wave": ("review-wave", "Review wave", ()),
    "close-wave": ("close-wave", "Close wave", ()),
    "close-change": ("close-spec", "Close spec", ("Close change",)),
    "plan-arc": ("plan-arc", "Plan arc", ("Plan initiative",)),
}


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _tree_digest(root: Path) -> "dict[str, str]":
    out = {}
    for path in sorted(root.rglob("*")):
        if path.is_file() and ".git" not in path.relative_to(root).parts:
            out[path.relative_to(root).as_posix()] = _sha(path)
    return out


def _scripts_tree(dest: Path, profile: "dict | None") -> Path:
    scripts = copy_scripts_tree(dest, with_support=False)
    apply_profile(scripts, shipped_default_profile())
    if profile is not None:
        apply_profile(scripts, profile)
    return scripts


# One child interpreter per call: ``sys.argv[1]`` the scripts tree, then a JSON
# job list. Each job names an action and a root; the output is one JSON line.
DRIVER = r'''
import json, os, shutil, subprocess, sys
from pathlib import Path
scripts = Path(sys.argv[1])
sys.path.insert(0, str(scripts))
import render_agent_surfaces as ras
import vocabulary_profile as vp

class Crash(BaseException):
    pass

def digest(root):
    import hashlib
    out = {}
    for path in sorted(root.rglob("*")):
        if path.is_file():
            out[path.relative_to(root).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    return out

def render(root):
    try:
        return {"written": ras.render_agent_surfaces(root)}
    except RuntimeError as exc:
        return {"error": str(exc)}

def crashing(root, point, index):
    """Render with an interruption at ``point`` number ``index``; True when it fired."""
    count = {"n": 0}
    fired = {"v": False}
    def hit():
        count["n"] += 1
        if count["n"] == index:
            fired["v"] = True
            raise Crash()
    patches = []
    if point == "after_copy":
        original = ras._write_move_target
        def wrapper(path, content, **kwargs):
            identity = original(path, content, **kwargs)
            if isinstance(content, bytes):
                hit()
            return identity
        patches.append(("_write_move_target", wrapper))
    elif point == "after_move":
        original_move = ras._move_prompt_pair
        def wrapper(repo_root, pair):
            done = original_move(repo_root, pair)
            if done:
                hit()
            return done
        patches.append(("_move_prompt_pair", wrapper))
    elif point == "before_record":
        original_record = ras._record_applied_prompt_name
        def wrapper(repo_root, key, applied_slug):
            hit()
            return original_record(repo_root, key, applied_slug)
        patches.append(("_record_applied_prompt_name", wrapper))
    saved = {name: getattr(ras, name) for name, _ in patches}
    for name, value in patches:
        setattr(ras, name, value)
    try:
        ras.render_agent_surfaces(root)
    except Crash:
        pass
    finally:
        for name, value in saved.items():
            setattr(ras, name, value)
    return fired["v"]

jobs = json.loads(sys.argv[2])
out = []
for job in jobs:
    root = Path(job["root"])
    action = job["action"]
    if action == "render":
        out.append(render(root))
    elif action == "route":
        import server_impl
        path = server_impl._profile_prompt_path(root, job["shortcut"])
        out.append({"path": str(path.relative_to(root)) if path else None,
                    "body": server_impl.get_prompt(root, job["shortcut"])})
    elif action == "migrate":
        try:
            result = ras.migrate_profile_prompt_names(root)
            out.append({"written": list(result.written), "links": list(result.link_report),
                        "diagnostics": list(result.diagnostics)})
        except RuntimeError as exc:
            out.append({"error": str(exc)})
    elif action == "crash_sweep":
        base = Path(job["base"])
        results = []
        for point in ("after_copy", "after_move", "before_record"):
            index = 1
            while True:
                work = Path(job["work"]) / f"{point}-{index}"
                shutil.copytree(base, work, symlinks=True)
                fired = crashing(work, point, index)
                if not fired:
                    shutil.rmtree(work)
                    break
                rerun = render(work)
                results.append({"point": point, "index": index, "rerun": rerun,
                                "digest": digest(work), "root": str(work)})
                index += 1
        out.append({"results": results})
    elif action == "constants":
        import context_efficiency, reconcile_scan, review_policy, review_policy_reconcile
        from wave_lint_lib import constants as lint_constants
        out.append({
            "names": vp.PROMPT_NAMES,
            "context_destination": ras.CONTEXT_EFFICIENCY_DESTINATION,
            "baselines": [list(row) for row in ras.LIFECYCLE_PROMPT_BASELINES],
            "close_change": [ras.CLOSE_CHANGE_PROMPT, ras.CLOSE_CHANGE_SHORTCUT],
            "skills": {skill.name: [skill.description, skill.body] for skill in ras.SKILL_REGISTRY},
            "stale": list(ras.stale_skill_paths()),
            "blocks": review_policy.REVIEW_POLICY_SURFACE_BLOCKS,
            "carriers": sorted({c.destination for c in review_policy.REVIEW_POLICY_CARRIER_REGISTRY}),
            "known": sorted(review_policy_reconcile.KNOWN_SECTION_REPLACEMENTS),
            "known_text": json.dumps(review_policy_reconcile.KNOWN_SECTION_REPLACEMENTS),
            "lifecycle_map": {k: str(v).replace(os.sep, "/") for k, v in context_efficiency.LIFECYCLE_PROMPT_MAP.items()},
            "surface_files": list(lint_constants.PROMPT_SURFACE_FILES),
            "finalize": reconcile_scan._RETIRED_FINALIZE_PROMPT_SUGGESTION,
            "close_or_wave": reconcile_scan._CLOSE_CHANGE_OR_WAVE_SUGGESTION,
            "change_patterns": [[r, s] for _p, r, s in reconcile_scan._RETIRED_CHANGE_PROMPT_PATTERNS],
            "cursor": ras.CURSOR_AUTO_INVESTIGATOR_MDC,
            "investigator": ras.CLAUDE_INVESTIGATOR_AGENT,
            "localized": {key: vp.localize_prompt_template(key, "# Heading\n\nOwner: x\nShortcut: **`Old`**\nBody.\n")
                          for key in vp.DEFAULT_PROMPT_NAMES},
        })
    elif action == "unlink_fail":
        # The first prompt-file unlink (a move's source) raises, as a locked
        # file does on Windows; every later unlink (the rollback) succeeds.
        original_unlink = ras.contained_files.unlink_contained
        failed = []
        def failing_unlink(repo_root, path, *args, **kwargs):
            if not failed and path.name.endswith(".prompt.md"):
                failed.append(path.relative_to(root.resolve()).as_posix())
                raise PermissionError(13, "locked by another process", str(path))
            return original_unlink(repo_root, path, *args, **kwargs)
        ras.contained_files.unlink_contained = failing_unlink
        try:
            result = render(root)
        finally:
            ras.contained_files.unlink_contained = original_unlink
        out.append({"result": result, "failed": failed})
    elif action == "ensure_manifest":
        import docs_gardener
        _path, created = docs_gardener.ensure_manifest(root)
        out.append({"created": created})
    elif action == "render_without_skip":
        # Today's behavior (wave 200xy, change 200xx): no path is skipped.
        original_paths = ras.unrecorded_profile_prompt_paths
        ras.unrecorded_profile_prompt_paths = lambda migration: frozenset()
        try:
            out.append(render(root))
        finally:
            ras.unrecorded_profile_prompt_paths = original_paths
    elif action == "scan":
        import reconcile_scan
        out.append([[f.file, f.line, f.retired_surface, f.matched, f.suggested]
                    for f in reconcile_scan.scan_repo(root)])
    elif action == "lint":
        env = dict(os.environ, PROJECT_ROOT=str(root), PYTHONPATH=str(scripts))
        lint = subprocess.run([sys.executable, "-B", str(scripts / "docs_lint.py")], env=env,
                              text=True, capture_output=True, check=False)
        from wave_lint_lib.core_validators import check_prompt_name_migration
        out.append({"rc": lint.returncode, "output": lint.stdout + lint.stderr,
                    "pending": check_prompt_name_migration(root)})
print(json.dumps(out))
'''


def _drive(scripts: Path, jobs: list) -> "tuple[list, str]":
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    result = subprocess.run(
        [sys.executable, "-B", "-c", DRIVER, str(scripts), json.dumps(jobs)],
        env=env, text=True, capture_output=True, check=False, timeout=900,
    )
    if result.returncode != 0:
        raise AssertionError(f"driver failed ({result.returncode}):\n{result.stderr[-6000:]}")
    return json.loads(result.stdout.strip().splitlines()[-1]), result.stderr


def _shipped_slug(key: str) -> str:
    """A key's shipped default slug; a fixed prompt's slug is its name."""
    return DEFAULT_TABLE[key][0] if key in DEFAULT_TABLE else key


# Prompt keys and fixed prompt names; the files are at the shipped slugs.
MANIFEST_DOCS = (
    "plan-change", "create-wave", "add-change-to-wave", "remove-change-from-wave", "prepare-wave",
    "implement-wave", "implement-change", "pause-wave", "review-wave", "memory-review", "close-wave",
    "close-change", "review-plan",
)
AGENT_BODIES = ("plan-change", "implement-change", "implement-wave", "prepare-wave", "close-wave")
LINK_DOC = "docs/references/prompt-links.md"
# Authored prose, not baselines: CRLF line endings on the item implement prompt.
IMPLEMENT_CHANGE_BYTES = (
    b"# Implement Change\r\n\r\nOwner: Local team\r\nStatus: active\r\nLast verified: 2026-01-01\r\n\r\n"
    b"Shortcut: **`Implement change`**\r\n\r\nProject single-change implementation prose.\r\n"
)


def _authored(title: str) -> str:
    return (f"# {title}\n\nOwner: Local team\nStatus: active\nLast verified: 2026-01-01\n\n"
            f"Project prose for {title}.\n")


def build_fixture(default_scripts: Path, root: Path, *, close_change: bool = True) -> Path:
    """A lint-clean target rendered under the defaults, with every mapped
    public prompt, five agent bodies, a manifest and a link to the item
    implement prompt (a chain name: it still resolves after the move). ``close_change=False`` drops the Close change prompt and
    its manifest entry (the 1zyc5 repair case)."""
    shutil.copytree(DOCS_LINT_FIXTURE, root)
    for host in (".claude", ".codex", ".agents"):
        (root / host).mkdir()
    (out,), _stderr = _drive(default_scripts, [{"action": "render", "root": str(root)}])
    assert "error" not in out, out
    prompts = root / "docs" / "prompts"
    for key, title in (("add-change-to-wave", "Add Change To Wave"),
                       ("remove-change-from-wave", "Remove Change From Wave"),
                       ("pause-wave", "Pause Wave")):
        (prompts / f"{_shipped_slug(key)}.prompt.md").write_text(_authored(title), encoding="utf-8")
    (prompts / f"{_shipped_slug('implement-change')}.prompt.md").write_bytes(IMPLEMENT_CHANGE_BYTES)
    for key in AGENT_BODIES:
        (prompts / "agents").mkdir(exist_ok=True)
        (prompts / "agents" / f"{_shipped_slug(key)}.prompt.md").write_text(
            _authored(f"Agent body {key}"), encoding="utf-8")
    link = root / LINK_DOC
    link.write_text(_authored("Prompt Links").replace(
        "Project prose for Prompt Links.",
        f"See [the implement prompt](../prompts/{_shipped_slug('implement-change')}.prompt.md) for the steps."),
        encoding="utf-8")
    manifest_path = prompts / "prompt-surface-manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    entries = list(manifest["public_prompt_surface"])
    known = {entry["doc"] for entry in entries}
    shortcuts = {key: shortcut for key, (_slug, shortcut, _aliases) in DEFAULT_TABLE.items()}
    shortcuts.update({"memory-review": "Review memories", "review-plan": "Review plan"})
    for key in MANIFEST_DOCS:
        doc = f"docs/prompts/{_shipped_slug(key)}.prompt.md"
        if doc not in known:
            entries.append({"doc": doc, "shortcut": shortcuts[key]})
    if not close_change:
        close_doc = f"docs/prompts/{_shipped_slug('close-change')}.prompt.md"
        entries = [e for e in entries if e["doc"] != close_doc]
        (root / close_doc).unlink()
    # Stage the synthetic first profile without changing the shipped default
    # key table: the final container profile reuses these neutral item names.
    staged = {"implement-change": ("implement-parcel", "Implement parcel"),
              "close-change": ("close-parcel", "Close parcel")}
    for key, (old_slug, old_shortcut) in staged.items():
        shipped = _shipped_slug(key)
        for folder in (prompts, prompts / "agents"):
            source = folder / f"{shipped}.prompt.md"
            if source.exists():
                source.rename(folder / f"{old_slug}.prompt.md")
        for host in (".claude", ".codex", ".agents"):
            source = root / host / "skills" / f"wf-{shipped}"
            if source.exists():
                source.rename(source.with_name(f"wf-{old_slug}"))
        for entry in entries:
            if entry["doc"] == f"docs/prompts/{shipped}.prompt.md":
                entry.update(doc=f"docs/prompts/{old_slug}.prompt.md", shortcut=old_shortcut)
    link.write_text(link.read_text(encoding="utf-8").replace(
        f"../prompts/{_shipped_slug('implement-change')}.prompt.md", "../prompts/implement-parcel.prompt.md"),
        encoding="utf-8")
    manifest["prompt_names"] = {key: row[0] for key, row in staged.items()}
    manifest["public_prompt_surface"] = entries
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return root


class _Trees:
    """Shared scratch trees: the shipped defaults and the prompt-names asset."""

    tmp: "tempfile.TemporaryDirectory | None" = None

    @classmethod
    def get(cls) -> "tuple[Path, Path, Path]":
        if cls.tmp is None:
            cls.tmp = tempfile.TemporaryDirectory()
            base = Path(cls.tmp.name)
            cls.default = _scripts_tree(base / "default", None)
            cls.profiled = _scripts_tree(base / "profiled", PROFILE)
            cls.base = base
        return cls.default, cls.profiled, cls.base


# ---------------------------------------------------------------------------
# AC-1: default literal pins
# ---------------------------------------------------------------------------

@default_profile_only("pins the shipped prompt names and their pre-change consumer literals")
class DefaultNamePinTests(unittest.TestCase):
    def test_prompt_names_equal_the_literal_table(self) -> None:
        self.assertEqual(vocabulary_profile.PROMPT_NAME_OVERRIDES, {})
        self.assertEqual(
            {key: (e["slug"], e["shortcut"], tuple(e["aliases"])) for key, e in vocabulary_profile.PROMPT_NAMES.items()},
            DEFAULT_TABLE)
        self.assertEqual(list(vocabulary_profile.PROMPT_NAMES), list(DEFAULT_TABLE))

    def test_consumers_equal_their_pre_change_literals(self) -> None:
        import context_efficiency
        import reconcile_scan
        import render_agent_surfaces as ras
        import review_policy
        import review_policy_reconcile
        from wave_lint_lib import constants as lint_constants

        self.assertEqual(ras.CONTEXT_EFFICIENCY_DESTINATION, "docs/prompts/create-wave.prompt.md")
        self.assertEqual(ras.LIFECYCLE_PROMPT_BASELINES, (
            ("docs/prompts/create-wave.prompt.md", "create-wave.prompt.md"),
            ("docs/prompts/add-spec-to-wave.prompt.md", "add-change-to-wave.prompt.md"),
            ("docs/prompts/remove-spec-from-wave.prompt.md", "remove-change-from-wave.prompt.md"),
            ("docs/prompts/implement-wave.prompt.md", "implement-wave.prompt.md"),
            ("docs/prompts/memory-review.prompt.md", "memory-review.prompt.md"),
            ("docs/prompts/prepare-wave.prompt.md", "prepare-wave.prompt.md"),
            ("docs/prompts/review-wave.prompt.md", "review-wave.prompt.md"),
            ("docs/prompts/close-wave.prompt.md", "close-wave.prompt.md"),
            ("docs/prompts/review-plan.prompt.md", "review-plan.prompt.md"),
            ("docs/prompts/close-spec.prompt.md", "close-change.prompt.md"),
            ("docs/prompts/explain.prompt.md", "explain.prompt.md"),
            ("docs/prompts/author-behavior-contract.prompt.md", "author-behavior-contract.prompt.md"),
        ))
        self.assertEqual((ras.CLOSE_CHANGE_PROMPT, ras.CLOSE_CHANGE_SHORTCUT),
                         ("docs/prompts/close-spec.prompt.md", "Close spec"))
        self.assertEqual([s.name for s in ras.SKILL_REGISTRY], [
            "wf-plan-spec", "wf-prepare-wave", "wf-implement-wave", "wf-review-wave", "wf-close-wave",
            "wf-close-spec", "wf-review-plan", "wf-evaluate-decision", "wf-memory-review", "wf-pause-wave",
            "wf-council", "wf-investigate", "wf-upgrade", "wf-package", "wf-code-cleanup", "wf-envision", "wf-techdocs",
            "wf-plan-arc", "wf-contract", "wf-explain", "wf-stats",
        ])
        # The two skills named for an earlier default are retired on render.
        self.assertEqual(ras.stale_skill_paths(), ras.STALE_SKILL_PATHS + tuple(
            f"{folder}/{name}/SKILL.md" for name in ("wf-plan-change", "wf-close-change")
            for folder in (".codex/skills", ".claude/skills", ".agents/skills")))
        self.assertIn("The Prepare wave / Ready wave workflow.", ras.SKILL_REGISTRY[1].description)
        self.assertIn("Single-spec variant: Implement spec (`docs/prompts/implement-spec.prompt.md`).",
                      ras.SKILL_REGISTRY[2].body)
        self.assertIn("(**Plan spec**, **Implement wave**, **Close wave**, etc.)", ras.CURSOR_AUTO_INVESTIGATOR_MDC)
        self.assertIn("(Plan spec, Implement wave, Close wave, Prepare wave, etc.)", ras.CLAUDE_INVESTIGATOR_AGENT)
        self.assertEqual(list(review_policy.REVIEW_POLICY_SURFACE_BLOCKS)[:5], [
            "docs/prompts/prepare-wave.prompt.md", "docs/prompts/review-wave.prompt.md",
            "docs/prompts/close-wave.prompt.md", "docs/prompts/implement-wave.prompt.md",
            "docs/prompts/agents/review-wave.prompt.md",
        ])
        blocks = review_policy.REVIEW_POLICY_SURFACE_BLOCKS
        self.assertIn("\nPrepare Wave is the single readiness authority. It evaluates",
                      blocks["docs/prompts/prepare-wave.prompt.md"])
        self.assertIn("\nReview Wave consumes the shared", blocks["docs/prompts/review-wave.prompt.md"])
        self.assertIn("\nClose Wave consumes the same", blocks["docs/prompts/close-wave.prompt.md"])
        self.assertIn("\nPrepare Wave is the single readiness authority. Implementation",
                      blocks["docs/prompts/implement-wave.prompt.md"])
        destinations = [c.destination for c in review_policy.REVIEW_POLICY_CARRIER_REGISTRY]
        self.assertEqual(destinations[:12], [
            "docs/prompts/prepare-wave.prompt.md", "docs/prompts/review-wave.prompt.md",
            "docs/prompts/close-wave.prompt.md", "docs/prompts/upgrade-wavefoundry.prompt.md",
            "docs/prompts/implement-wave.prompt.md", "docs/prompts/review-wave.prompt.md",
            "docs/prompts/agents/review-wave.prompt.md", "docs/prompts/council-review.prompt.md",
            "docs/prompts/prepare-wave.prompt.md", "docs/prompts/implement-wave.prompt.md",
            "docs/prompts/agents/review-wave.prompt.md", "docs/prompts/council-review.prompt.md",
        ])
        self.assertEqual(destinations[-4:-1], [
            "docs/prompts/review-wave.prompt.md", "docs/prompts/agents/review-wave.prompt.md",
            "docs/prompts/create-wave.prompt.md",
        ])
        self.assertEqual(review_policy.REVIEW_POLICY_OBLIGATION_ANCHORS["single_prepare"],
                         ("is the single readiness authority", "prepare is the single"))
        self.assertEqual(list(review_policy_reconcile.KNOWN_SECTION_REPLACEMENTS), [
            "docs/prompts/implement-wave.prompt.md", "docs/prompts/review-wave.prompt.md",
            "docs/prompts/agents/review-wave.prompt.md", "docs/prompts/council-review.prompt.md",
            "docs/prompts/prepare-wave.prompt.md", "docs/prompts/upgrade-wavefoundry.prompt.md",
        ])
        implement = review_policy_reconcile.KNOWN_SECTION_REPLACEMENTS["docs/prompts/implement-wave.prompt.md"]
        self.assertTrue(implement[0][1].endswith("run afterward through **Review wave**."))
        self.assertIn("**Prepare wave** owns the one pre-code critique", implement[2][1])
        self.assertIn("participates during **Review wave** after", implement[3][1])
        prepare = review_policy_reconcile.KNOWN_SECTION_REPLACEMENTS["docs/prompts/prepare-wave.prompt.md"]
        self.assertIn("`Prepare wave` (failure-first critique, packet completeness, current readiness approval)"
                      " → `Implement wave` → first code edit.", prepare[1][1])
        self.assertEqual({k: v.as_posix() for k, v in context_efficiency.LIFECYCLE_PROMPT_MAP.items()}, {
            "wf_create_wave": "docs/prompts/create-wave.prompt.md",
            "wf_prepare_wave": "docs/prompts/prepare-wave.prompt.md",
            "wf_implement_wave": "docs/prompts/implement-wave.prompt.md",
            "wf_review_wave": "docs/prompts/review-wave.prompt.md",
            "wf_close_wave": "docs/prompts/close-wave.prompt.md",
        })
        self.assertEqual(lint_constants.PROMPT_SURFACE_FILES, (
            "docs/prompts/index.md", "docs/prompts/plan-spec.prompt.md",
            "docs/prompts/implement-spec.prompt.md", "docs/prompts/close-spec.prompt.md",
            "docs/prompts/agent-routing-concurrency.prompt.md",
        ))
        self.assertEqual(reconcile_scan._RETIRED_FINALIZE_PROMPT_SUGGESTION, (
            "merge unique guidance into docs/prompts/close-wave.prompt.md or "
            "docs/prompts/close-spec.prompt.md, then remove the retired prompt"))
        self.assertEqual(reconcile_scan._CLOSE_CHANGE_OR_WAVE_SUGGESTION,
                         "Close spec (one spec) or Close wave (the wave)")
        suggestions = {retired: suggestion for _p, retired, suggestion in reconcile_scan._RETIRED_CHANGE_PROMPT_PATTERNS}
        self.assertEqual(suggestions["wf-plan-feature"], "wf-plan-spec")
        self.assertEqual(suggestions["docs/prompts/agents/implement-feature.prompt.md"],
                         "docs/prompts/agents/implement-spec.prompt.md")
        self.assertEqual(suggestions["Plan feature"], "Plan spec")
        self.assertEqual(suggestions["Implement feature"], "Implement spec")
        self.assertEqual(reconcile_scan._PROFILE_PROMPT_NAME_PATTERNS, ())
        self.assertEqual(reconcile_scan._PROFILE_INVESTIGATOR_DESCRIPTION_PHRASES, ())

    def test_carrier_check_reports_nothing_on_this_repository(self) -> None:
        from wave_lint_lib.core_validators import check_prompt_name_migration, check_review_policy_carriers

        self.assertEqual(check_review_policy_carriers(REPO_ROOT), [])
        self.assertEqual(check_prompt_name_migration(REPO_ROOT), [])
        manifest = json.loads((REPO_ROOT / "docs/prompts/prompt-surface-manifest.json").read_text(encoding="utf-8"))
        self.assertNotIn("prompt_names", manifest)


# ---------------------------------------------------------------------------
# AC-2: validation and the fixed copies
# ---------------------------------------------------------------------------

class ValidationTests(unittest.TestCase):
    def _refused(self, overrides: dict, key: str) -> str:
        with mock.patch.object(vocabulary_profile, "PROMPT_NAME_OVERRIDES", overrides):
            with self.assertRaises(vocabulary_profile.VocabularyProfileInvalid) as ctx:
                vocabulary_profile.validate()
        message = str(ctx.exception)
        self.assertIn("PROMPT_NAME_OVERRIDES", message)
        self.assertIn(repr(key), message)
        return message

    def test_investigator_lookup_names_cannot_be_reassigned(self):
        key = "prepare-wave"
        good = {"slug": "prepare-task", "shortcut": "Prepare task"}
        self.assertEqual(vocabulary_profile.prompt_name_errors({key: good}), [])
        for name in ("investigate", "wf-investigate"):
            for override in ({"slug": name}, {"shortcut": name.upper()}, {"aliases": [name]}):
                with self.subTest(override=override):
                    self._refused({key: {**good, **override}}, key)

    def test_each_rule_is_refused(self) -> None:
        good = {"slug": "plan-task", "shortcut": "Plan task"}
        cases = {
            "unknown key": ({"plan-feature": good}, "plan-feature"),
            "not a dict": ({"plan-change": "plan-task"}, "plan-change"),
            # Partial overrides are valid for the five planning prompts in
            # custom vocabularies. Prepare always requires both fields.
            "missing shortcut": ({"prepare-wave": {"slug": "prepare-task"}}, "prepare-wave"),
            "unknown field": ({"plan-change": {**good, "title": "x"}}, "plan-change"),
            "slug pattern": ({"plan-change": {"slug": "Plan_Task", "shortcut": "Plan task"}}, "plan-change"),
            "slug length": ({"plan-change": {"slug": "p" + "-x" * 40, "shortcut": "Plan task"}}, "plan-change"),
            "duplicate slug": ({"plan-change": {"slug": "pause-wave", "shortcut": "Plan task"}}, "plan-change"),
            "fixed slug": ({"plan-change": {"slug": "review-plan", "shortcut": "Plan task"}}, "plan-change"),
            "fixed skill": ({"plan-change": {"slug": "council", "shortcut": "Plan task"}}, "plan-change"),
            "retired skill": ({"plan-change": {"slug": "interrogate-plan", "shortcut": "Plan task"}}, "plan-change"),
            "empty shortcut": ({"plan-change": {"slug": "plan-task", "shortcut": ""}}, "plan-change"),
            "multi-line shortcut": ({"plan-change": {"slug": "plan-task", "shortcut": "Plan\ntask"}}, "plan-change"),
            "padded shortcut": ({"plan-change": {"slug": "plan-task", "shortcut": " Plan task"}}, "plan-change"),
            "long shortcut": ({"plan-change": {"slug": "plan-task", "shortcut": "P" * 65}}, "plan-change"),
            "backtick": ({"plan-change": {"slug": "plan-task", "shortcut": "Plan `task`"}}, "plan-change"),
            "star": ({"plan-change": {"slug": "plan-task", "shortcut": "Plan *task*"}}, "plan-change"),
            "pipe": ({"plan-change": {"slug": "plan-task", "shortcut": "Plan | task"}}, "plan-change"),
            "bracket": ({"plan-change": {"slug": "plan-task", "shortcut": "Plan [task]"}}, "plan-change"),
            "bad alias": ({"plan-change": {**good, "aliases": ["ok", "bad]"]}}, "plan-change"),
            "aliases not a list": ({"plan-change": {**good, "aliases": "Plan it"}}, "plan-change"),
            "shortcut clash": ({"plan-change": {"slug": "plan-task", "shortcut": "Pause wave"}}, "plan-change"),
            "alias clash": ({"plan-change": {**good, "aliases": ["Plan TASK"]}}, "plan-change"),
            "fixed shortcut, case-insensitive": (
                {"plan-change": {"slug": "plan-task", "shortcut": "review PLAN"}}, "plan-change"),
            "two-key cycle": ({
                "implement-wave": {"slug": "implement-spec", "shortcut": "Implement batch"},
                "implement-change": {"slug": "implement-wave", "shortcut": "Do task"},
            }, "implement-wave"),
        }
        for name, (overrides, key) in cases.items():
            with self.subTest(rule=name):
                message = self._refused(overrides, key)
                if name == "two-key cycle":
                    self.assertIn("rename cycle", message)
                if name == "fixed shortcut, case-insensitive":
                    self.assertIn("fixed framework shortcut", message)

    def test_partial_planning_override_requires_a_custom_vocabulary(self) -> None:
        partial = {"plan-change": {"slug": "plan-task"}}
        with mock.patch.multiple(vocabulary_profile, ITEM_NAME=vocabulary_profile.SHIPPED_ITEM_NAME,
                                 CONTAINER_NAME="Wave"):
            self.assertIn("missing 'shortcut'", self._refused(partial, "plan-change"))
        with mock.patch.multiple(vocabulary_profile, ITEM_NAME="Ticket", CONTAINER_NAME="Batch"):
            self.assertEqual(vocabulary_profile.prompt_name_errors(partial), [])
            row = vocabulary_profile.derive_prompt_names(partial)["plan-change"]
            self.assertEqual((row["slug"], row["shortcut"]), ("plan-task", "Plan ticket doc"))

    def test_a_chain_validates(self) -> None:
        self.assertEqual(vocabulary_profile.prompt_name_errors(OVERRIDES), [])
        chain = vocabulary_profile.derive_prompt_names(OVERRIDES)
        # A synthetic first profile gives the item the neutral name that the
        # final container profile takes; production key identity is unchanged.
        first = {key: dict(row) for key, row in vocabulary_profile.DEFAULT_PROMPT_NAMES.items()}
        first["implement-change"] = {"slug": "implement-parcel", "shortcut": "Implement parcel", "aliases": ()}
        first["close-change"] = {"slug": "close-parcel", "shortcut": "Close parcel", "aliases": ()}
        with mock.patch.object(vocabulary_profile, "DEFAULT_PROMPT_NAMES", first):
            self.assertEqual(vocabulary_profile.prompt_name_errors(OVERRIDES), [])
            self.assertEqual(first["implement-change"]["slug"], chain["implement-wave"]["slug"])
            self.assertEqual(first["close-change"]["slug"], chain["close-wave"]["slug"])
        self.assertEqual(chain["implement-wave"]["slug"], "implement-parcel")
        self.assertEqual(chain["implement-change"]["slug"], "do-task")
        self.assertEqual(chain["prepare-wave"]["aliases"], ("Gather items",))

    def test_example_names_are_neutral(self) -> None:
        """Neutral values rename all eleven prompts and retain an alias;
        build_fixture stages the independent neutral reuse chain."""
        import re

        self.assertEqual(set(OVERRIDES), set(vocabulary_profile.DEFAULT_PROMPT_NAMES))
        shipped = {name for entry in vocabulary_profile.DEFAULT_PROMPT_NAMES.values()
                   for name in (entry["slug"], entry["shortcut"])}
        for key, spec in OVERRIDES.items():
            for value in (spec["slug"], spec["shortcut"], *spec.get("aliases", ())):
                with self.subTest(key=key, value=value):
                    self.assertNotIn(value, shipped)
                    self.assertIsNone(re.search(r"(?i)(?:^|[^a-z])(set|wave)(?:$|[^a-z])", value))
        self.assertTrue(any(spec.get("aliases") for spec in OVERRIDES.values()))
        default_slugs = {entry["slug"] for entry in vocabulary_profile.DEFAULT_PROMPT_NAMES.values()}
        self.assertFalse(any(spec["slug"] in default_slugs for spec in OVERRIDES.values()))

    def test_fixed_skill_names_match_the_registry(self) -> None:
        import render_agent_surfaces as ras

        mapped = {vocabulary_profile.skill_name(key) for key in ras.SKILL_PROMPT_KEYS}
        self.assertEqual(set(vocabulary_profile.FIXED_SKILL_NAMES),
                         {skill.name for skill in ras.SKILL_REGISTRY} - mapped)
        stale = {Path(rel).parent.name for rel in ras.STALE_SKILL_PATHS if rel.endswith("/SKILL.md")}
        self.assertEqual(set(vocabulary_profile.FIXED_STALE_SKILL_NAMES), stale)
        self.assertEqual(set(ras.SKILL_PROMPT_KEYS) <= set(vocabulary_profile.DEFAULT_PROMPT_NAMES), True)

    @default_profile_only("reads this repository's own manifest and prompt files")
    def test_fixed_shortcuts_and_slugs_match_this_repository(self) -> None:
        manifest = json.loads((REPO_ROOT / "docs/prompts/prompt-surface-manifest.json").read_text(encoding="utf-8"))
        mapped_docs = {vocabulary_profile.prompt_doc(key) for key in vocabulary_profile.DEFAULT_PROMPT_NAMES}
        self.assertEqual(
            set(vocabulary_profile.FIXED_PROMPT_SHORTCUTS),
            {e["shortcut"] for e in manifest["public_prompt_surface"] if e["doc"] not in mapped_docs})
        stems = {p.name[: -len(".prompt.md")] for d in ("docs/prompts", "docs/prompts/agents")
                 for p in (REPO_ROOT / d).glob("*.prompt.md")}
        retired = {"interrogate-plan", "plan-feature", "implement-feature", "finalize-feature", "index", "plan-initiative"}
        default_slugs = {entry["slug"] for entry in vocabulary_profile.DEFAULT_PROMPT_NAMES.values()}
        self.assertEqual(set(vocabulary_profile.FIXED_PROMPT_SLUGS) - retired, stems - default_slugs)

    def test_no_default_prompt_is_named_for_change(self) -> None:
        """The rename rule, derived from the table: no default slug or
        shortcut has "change" as a word, and every key renamed by it keeps
        its earlier slug and phrase (the "spec" word back to "change")."""
        import re

        word = re.compile(r"(?i)(?:^|[^a-z])change(?:$|[^a-z])")
        for key, row in vocabulary_profile.DEFAULT_PROMPT_NAMES.items():
            with self.subTest(key=key):
                self.assertIsNone(word.search(row["shortcut"]), row["shortcut"])
                self.assertIsNone(word.search(row["slug"]), row["slug"])
        renamed = {key for key in vocabulary_profile.DEFAULT_PROMPT_NAMES if word.search(key)}
        self.assertEqual(renamed, set(vocabulary_profile.EARLIER_DEFAULT_PROMPT_SLUGS))
        self.assertEqual(len(renamed), 5)
        for key, earlier in vocabulary_profile.EARLIER_DEFAULT_PROMPT_SLUGS.items():
            row = vocabulary_profile.DEFAULT_PROMPT_NAMES[key]
            with self.subTest(key=key):
                self.assertEqual(earlier, key)
                self.assertEqual(row["slug"], re.sub(r"(?<![a-z])change(?![a-z])", "spec", earlier))
                earlier_phrase = re.sub(r"(?<![a-z])spec(?![a-z])", "change", row["shortcut"])
                self.assertNotEqual(earlier_phrase, row["shortcut"])
                self.assertIn(earlier_phrase, row["aliases"])

    def test_applied_record_problems(self) -> None:
        self.assertEqual(vocabulary_profile.applied_prompt_slugs(None)["close-change"], "close-spec")
        for record in ([], {"bogus": "x"}, {"close-change": "Close Wave"}):
            with self.subTest(record=record), self.assertRaises(ValueError):
                vocabulary_profile.applied_prompt_slugs(record)


# ---------------------------------------------------------------------------
# AC-4: consumers under the profile, and per-template identity under defaults
# ---------------------------------------------------------------------------

class ProfileConsumerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        _default, profiled, _base = _Trees.get()
        (cls.out,), _ = _drive(profiled, [{"action": "constants", "root": "."}])

    def test_names_and_paths_follow_the_profile(self) -> None:
        out = self.out
        self.assertEqual(out["context_destination"], "docs/prompts/create-batch.prompt.md")
        self.assertEqual(out["baselines"][0], ["docs/prompts/create-batch.prompt.md", "create-wave.prompt.md"])
        self.assertIn(["docs/prompts/finish-task.prompt.md", "close-change.prompt.md"], out["baselines"])
        self.assertIn(["docs/prompts/close-parcel.prompt.md", "close-wave.prompt.md"], out["baselines"])
        self.assertEqual(out["close_change"], ["docs/prompts/finish-task.prompt.md", "Finish task"])
        self.assertEqual(sorted(out["carriers"]) , sorted(set(out["carriers"])))
        for path in ("docs/prompts/prepare-batch.prompt.md", "docs/prompts/review-batch.prompt.md",
                     "docs/prompts/agents/review-batch.prompt.md", "docs/prompts/create-batch.prompt.md"):
            self.assertIn(path, out["carriers"])
        self.assertNotIn("docs/prompts/prepare-wave.prompt.md", out["carriers"])
        self.assertIn("docs/prompts/implement-parcel.prompt.md", out["known"])
        self.assertIn("**Review batch**", out["known_text"])
        self.assertIn("`Prepare batch`", out["known_text"])
        self.assertEqual(out["lifecycle_map"]["wf_close_wave"], "docs/prompts/close-parcel.prompt.md")
        self.assertEqual(out["surface_files"][1:4], [
            "docs/prompts/plan-task.prompt.md", "docs/prompts/do-task.prompt.md",
            "docs/prompts/finish-task.prompt.md"])
        self.assertEqual(out["close_or_wave"], "Finish task (one spec) or Close parcel (the wave)")
        self.assertIn("docs/prompts/close-parcel.prompt.md", out["finalize"])
        self.assertIn(["wf-plan-feature", "wf-plan-task"], out["change_patterns"])
        self.assertIn("(**Plan task**, **Implement parcel**, **Close parcel**, etc.)", out["cursor"])
        self.assertIn("(Plan task, Implement parcel, Close parcel, Prepare batch, etc.)", out["investigator"])
        blocks = out["blocks"]
        self.assertIn("\nPrepare Batch is the single readiness authority.", blocks["docs/prompts/prepare-batch.prompt.md"])
        self.assertIn("\nClose Parcel consumes", blocks["docs/prompts/close-parcel.prompt.md"])
        self.assertIn("docs/prompts/agents/review-batch.prompt.md", blocks)

    def test_skill_registry_renders_derived_names(self) -> None:
        skills = self.out["skills"]
        for name in ("wf-plan-task", "wf-prepare-batch", "wf-implement-parcel", "wf-review-batch",
                     "wf-close-parcel", "wf-finish-task", "wf-pause-batch"):
            self.assertIn(name, skills)
        for name in ("wf-plan-change", "wf-prepare-wave", "wf-implement-wave", "wf-close-wave"):
            self.assertNotIn(name, skills)
        self.assertIn("The Prepare batch / Gather items workflow.", skills["wf-prepare-batch"][0])
        self.assertIn("`docs/prompts/prepare-batch.prompt.md`", skills["wf-prepare-batch"][1])
        self.assertIn("Single-spec variant: Do task (`docs/prompts/do-task.prompt.md`).",
                      skills["wf-implement-parcel"][1])
        self.assertIn("The Finish task workflow.", skills["wf-finish-task"][0])
        self.assertIn("Close parcel (`wf-close-parcel`) remains the only wave close", skills["wf-finish-task"][1])
        self.assertIn("use `wf-review-batch` for", skills["wf-review-plan"][1])
        self.assertIn("(`wf-review-batch`)", skills["wf-council"][1])
        stale = set(self.out["stale"])
        self.assertIn(".claude/skills/wf-prepare-wave/SKILL.md", stale)
        self.assertIn(".codex/skills/wf-implement-wave/SKILL.md", stale)
        self.assertIn(".claude/skills/wf-close-wave/SKILL.md", stale)
        self.assertIn(".claude/skills/wf-close-change/SKILL.md", stale)
        self.assertNotIn(".claude/skills/wf-close-parcel/SKILL.md", stale)  # neutral chain name

    def test_localized_heading_and_shortcut_line(self) -> None:
        localized = self.out["localized"]
        self.assertEqual(localized["prepare-wave"],
                         "# Prepare Batch\n\nOwner: x\nShortcut: **`Prepare batch`** | Alias: **`Gather items`**\nBody.\n")
        self.assertEqual(localized["close-change"], "# Finish Task\n\nOwner: x\nShortcut: **`Finish task`**\nBody.\n")


@default_profile_only("materializes the shipped templates with the shipped names")
class DefaultTemplateIdentityTests(unittest.TestCase):
    def test_membership_prompts_preserve_mixed_and_local_copies(self) -> None:
        import render_agent_surfaces as ras

        for first, second in (("add-change-to-wave", "remove-change-from-wave"),
                              ("remove-change-from-wave", "add-change-to-wave")):
            with self.subTest(first=first), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                local, missing = (root / vocabulary_profile.prompt_doc(key) for key in (first, second))
                local.parent.mkdir(parents=True)
                custom = b"# Operator procedure\r\nKeep this exact ending."
                local.write_bytes(custom)
                ras.render_agent_surfaces(root)
                self.assertEqual(local.read_bytes(), custom)
                self.assertTrue(missing.is_file())
                missing.write_bytes(b"# Other local procedure\n")
                for _ in range(2):
                    ras.render_agent_surfaces(root)
                    self.assertEqual(local.read_bytes(), custom)
                    self.assertEqual(missing.read_bytes(), b"# Other local procedure\n")

    def test_each_lifecycle_template_materializes_byte_identical(self) -> None:
        import time

        import render_agent_surfaces as ras

        template_root = SCRIPTS_DIR.parent / "install" / "lifecycle-prompts"
        for destination, template in ras.LIFECYCLE_PROMPT_BASELINES:
            with self.subTest(template=template), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                with mock.patch.object(ras, "LIFECYCLE_PROMPT_BASELINES", ((destination, template),)):
                    ras.reconcile_lifecycle_prompt_baselines(root)
                with (template_root / template).open("r", encoding="utf-8", newline="") as handle:
                    expected = handle.read().replace("{{generated_at}}", time.strftime("%Y-%m-%d"))
                self.assertEqual((root / destination).read_bytes(), expected.encode("utf-8"))
        prepare = (template_root / "prepare-wave.prompt.md").read_text(encoding="utf-8")
        self.assertIn("Shortcut: **`Prepare wave`** | Alias: **`Ready wave`**", prepare)
        for key in vocabulary_profile.DEFAULT_PROMPT_NAMES:
            path = template_root / f"{key}.prompt.md"
            if path.is_file():
                text = path.read_text(encoding="utf-8")
                self.assertEqual(vocabulary_profile.localize_prompt_template(key, text), text)


# ---------------------------------------------------------------------------
# AC-5 to AC-9: migration, crash and retry, conflicts, lint, scan
# ---------------------------------------------------------------------------

class ProfileMigrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.default, cls.profiled, base = _Trees.get()
        cls.work = Path(tempfile.mkdtemp(dir=base))
        cls.fixture = build_fixture(cls.default, cls.work / "fixture")
        cls.no_close = build_fixture(cls.default, cls.work / "no-close", close_change=False)

    def _copy(self, source: Path, name: str) -> Path:
        dest = self.work / name
        shutil.copytree(source, dest, symlinks=True)
        return dest

    def _manifest(self, root: Path) -> dict:
        return json.loads((root / "docs/prompts/prompt-surface-manifest.json").read_text(encoding="utf-8"))

    def test_migration_moves_byte_for_byte_and_records_names(self) -> None:
        root = self._copy(self.fixture, "migrate-only")
        before = {rel: (root / rel).read_bytes() for rel in (
            "docs/prompts/plan-spec.prompt.md", "docs/prompts/implement-wave.prompt.md",
            "docs/prompts/implement-parcel.prompt.md", "docs/prompts/close-wave.prompt.md",
            "docs/prompts/close-parcel.prompt.md", "docs/prompts/agents/implement-wave.prompt.md",
            "docs/prompts/agents/implement-parcel.prompt.md", "docs/prompts/prepare-wave.prompt.md")}
        (out,), _ = _drive(self.profiled, [{"action": "migrate", "root": str(root)}])
        self.assertNotIn("error", out)
        prompts = root / "docs" / "prompts"
        self.assertEqual((prompts / "plan-task.prompt.md").read_bytes(), before["docs/prompts/plan-spec.prompt.md"])
        # The chain: the container prompt now holds the item's old name, and
        # the item prompt (CRLF) moves on first.
        self.assertEqual((prompts / "implement-parcel.prompt.md").read_bytes(),
                         before["docs/prompts/implement-wave.prompt.md"])
        self.assertEqual((prompts / "do-task.prompt.md").read_bytes(), IMPLEMENT_CHANGE_BYTES)
        self.assertEqual((prompts / "close-parcel.prompt.md").read_bytes(), before["docs/prompts/close-wave.prompt.md"])
        self.assertEqual((prompts / "finish-task.prompt.md").read_bytes(), before["docs/prompts/close-parcel.prompt.md"])
        self.assertEqual((prompts / "prepare-batch.prompt.md").read_bytes(), before["docs/prompts/prepare-wave.prompt.md"])
        self.assertEqual((prompts / "agents/implement-parcel.prompt.md").read_bytes(),
                         before["docs/prompts/agents/implement-wave.prompt.md"])
        self.assertEqual((prompts / "agents/do-task.prompt.md").read_bytes(),
                         before["docs/prompts/agents/implement-parcel.prompt.md"])
        for gone in ("plan-spec", "implement-wave", "close-wave", "prepare-wave", "pause-wave"):
            self.assertFalse((prompts / f"{gone}.prompt.md").exists(), gone)
        manifest = self._manifest(root)
        self.assertEqual(manifest["prompt_names"], {key: spec["slug"] for key, spec in OVERRIDES.items()})
        entries = {e["doc"]: e["shortcut"] for e in manifest["public_prompt_surface"]}
        self.assertEqual(entries["docs/prompts/do-task.prompt.md"], "Do task")
        self.assertEqual(entries["docs/prompts/implement-parcel.prompt.md"], "Implement parcel")
        self.assertEqual(entries["docs/prompts/close-parcel.prompt.md"], "Close parcel")
        self.assertEqual(entries["docs/prompts/finish-task.prompt.md"], "Finish task")
        self.assertEqual(entries["docs/prompts/prepare-batch.prompt.md"], "Prepare batch")
        self.assertEqual(len(manifest["public_prompt_surface"]), len(self._manifest(self.fixture)["public_prompt_surface"]))
        self.assertEqual(out["links"], [f"{LINK_DOC}:7"])

    def test_render_converges_and_reports_links(self) -> None:
        root = self._copy(self.fixture, "render")
        link_before = (root / LINK_DOC).read_bytes()
        (first, second, lint), stderr = _drive(self.profiled, [
            {"action": "render", "root": str(root)}, {"action": "render", "root": str(root)},
            {"action": "lint", "root": str(root)}])
        self.assertNotIn("error", first)
        self.assertEqual(second, {"written": []})
        self.assertIn(f"{LINK_DOC}:7", stderr)
        self.assertEqual((root / LINK_DOC).read_bytes(), link_before)
        for host in (".claude", ".codex", ".agents"):
            skills = root / host / "skills"
            for gone in ("wf-plan-spec", "wf-plan-change", "wf-prepare-wave", "wf-implement-wave", "wf-review-wave",
                         "wf-close-wave", "wf-pause-wave"):
                self.assertFalse((skills / gone).exists(), f"{host} {gone}")
            for present in ("wf-plan-task", "wf-prepare-batch", "wf-implement-parcel", "wf-finish-task",
                            "wf-pause-batch"):
                self.assertTrue((skills / present / "SKILL.md").is_file(), f"{host} {present}")
            reused = (skills / "wf-close-parcel" / "SKILL.md").read_text(encoding="utf-8")
            self.assertIn("name: wf-close-parcel", reused)
            self.assertIn("# Close a wave", reused)
            if host in (".codex", ".agents"):
                for name in ("wf-close-parcel", "wf-finish-task"):
                    self.assertEqual((skills / name / "agents/openai.yaml").read_bytes(),
                                     b"policy:\n  allow_implicit_invocation: false\n")
        # No baseline over a moved prompt: the item prompts keep their moved bytes.
        self.assertEqual((root / "docs/prompts/do-task.prompt.md").read_bytes(), IMPLEMENT_CHANGE_BYTES)
        self.assertEqual((root / "docs/prompts/finish-task.prompt.md").read_bytes(),
                         (self.fixture / "docs/prompts/close-parcel.prompt.md").read_bytes())
        # AC-8: lint passes after the render; the pending check is silent.
        self.assertEqual(lint["pending"], [])
        self.assertEqual(lint["rc"], 0, lint["output"][-3000:])

    def test_missing_close_change_ends_with_one_entry_at_the_derived_name(self) -> None:
        root = self._copy(self.no_close, "no-close-render")
        (out,), _ = _drive(self.profiled, [{"action": "render", "root": str(root)}])
        self.assertNotIn("error", out)
        entries = self._manifest(root)["public_prompt_surface"]
        close = [e for e in entries if e["doc"] == "docs/prompts/finish-task.prompt.md"]
        self.assertEqual(close, [{"doc": "docs/prompts/finish-task.prompt.md", "shortcut": "Finish task"}])
        self.assertEqual(len([e for e in entries if e["shortcut"] == "Finish task"]), 1)
        import time

        template = (SCRIPTS_DIR.parent / "install/lifecycle-prompts/close-change.prompt.md").read_text(
            encoding="utf-8").replace("{{generated_at}}", time.strftime("%Y-%m-%d"))
        text = (root / "docs/prompts/finish-task.prompt.md").read_text(encoding="utf-8")
        self.assertTrue(text.startswith("# Finish Task\n"))
        self.assertIn("\nShortcut: **`Finish task`**\n", text)
        self.assertEqual(text.split("\n")[1:6], template.split("\n")[1:6])
        self.assertEqual(text.split("\n")[7:], template.split("\n")[7:])

    def test_every_interruption_converges(self) -> None:
        reference = self._copy(self.fixture, "reference")
        (ref,), _ = _drive(self.profiled, [{"action": "render", "root": str(reference)}])
        self.assertNotIn("error", ref)
        ref_digest = _tree_digest(reference)
        for fixture, name in ((self.fixture, "close-present"), (self.no_close, "close-missing")):
            if fixture is self.no_close:
                expected_root = self._copy(self.no_close, "reference-no-close")
                _drive(self.profiled, [{"action": "render", "root": str(expected_root)}])
                expected = _tree_digest(expected_root)
            else:
                expected = ref_digest
            sweep_dir = self.work / f"sweep-{name}"
            sweep_dir.mkdir()
            (out,), _ = _drive(self.profiled, [{"action": "crash_sweep", "base": str(fixture),
                                                "work": str(sweep_dir), "root": str(fixture)}])
            points = {r["point"] for r in out["results"]}
            self.assertEqual(points, {"after_copy", "after_move", "before_record"})
            self.assertGreaterEqual(len(out["results"]), 20)
            for result in out["results"]:
                with self.subTest(fixture=name, point=result["point"], index=result["index"]):
                    self.assertNotIn("error", result["rerun"])
                    self.assertEqual(result["digest"], expected)
                    entries = self._manifest(Path(result["root"]))["public_prompt_surface"]
                    self.assertEqual(
                        len([e for e in entries if e["doc"] == "docs/prompts/finish-task.prompt.md"]), 1)

    def test_reverting_to_the_defaults_drops_the_record(self) -> None:
        """A render under the defaults moves the prompts back, drops each key
        at its default and removes the emptied ``prompt_names`` object; a
        second render writes nothing."""
        root = self._copy(self.fixture, "revert")
        (profiled,), _ = _drive(self.profiled, [{"action": "render", "root": str(root)}])
        self.assertNotIn("error", profiled)
        self.assertIn("prompt_names", self._manifest(root))
        (first, second), _ = _drive(self.default, [
            {"action": "render", "root": str(root)}, {"action": "render", "root": str(root)}])
        self.assertNotIn("error", first)
        self.assertIn("docs/prompts/prompt-surface-manifest.json", first["written"])
        self.assertNotIn("prompt_names", self._manifest(root))
        self.assertEqual(second, {"written": []})
        prompts = root / "docs" / "prompts"
        self.assertEqual((prompts / "implement-spec.prompt.md").read_bytes(), IMPLEMENT_CHANGE_BYTES)
        for gone in ("plan-task", "do-task", "finish-task", "prepare-batch"):
            self.assertFalse((prompts / f"{gone}.prompt.md").exists(), gone)

    def test_a_locked_source_rolls_the_copy_back(self) -> None:
        """When removing a move's source fails (a locked file on Windows), the
        copy is removed, the source kept, and no key is recorded."""
        root = self._copy(self.fixture, "locked-source")
        before = _tree_digest(root)
        names_before = self._manifest(root)["prompt_names"]
        (out,), _ = _drive(self.profiled, [{"action": "unlink_fail", "root": str(root)}])
        self.assertEqual(len(out["failed"]), 1)
        source = out["failed"][0]
        self.assertTrue(source.startswith("docs/prompts/"), source)
        error = out["result"]["error"]
        self.assertIn(f"prompt name migration blocked while removing {source}", error)
        self.assertIn("was removed", error)
        # Wave 200ey (200eu): the class, never the OSError text or a path.
        self.assertIn("(PermissionError)", error)
        self.assertNotIn("locked by another process", error)
        self.assertNotIn(str(root), error)
        self.assertNotIn(str(root.resolve()), error)
        self.assertTrue((root / source).is_file())
        self.assertEqual(self._manifest(root)["prompt_names"], names_before)
        # Nothing else changed: no target copy and no temporary file remains.
        self.assertEqual(_tree_digest(root), before)
        (rerun,), _ = _drive(self.profiled, [{"action": "render", "root": str(root)}])
        self.assertNotIn("error", rerun)
        self.assertEqual(self._manifest(root)["prompt_names"],
                         {key: spec["slug"] for key, spec in OVERRIDES.items()})

    def test_conflicts_write_nothing(self) -> None:
        cases = {}
        root = self._copy(self.fixture, "conflict-target")
        (root / "docs/prompts/plan-task.prompt.md").write_text(_authored("Plan Task"), encoding="utf-8")
        cases["target exists"] = (root, ["docs/prompts/plan-spec.prompt.md -> docs/prompts/plan-task.prompt.md"])
        root = self._copy(self.fixture, "conflict-cycle")
        (root / "docs/prompts/do-task.prompt.md").write_text(_authored("Do Task"), encoding="utf-8")
        manifest = self._manifest(root)
        manifest["prompt_names"].update({"implement-wave": "do-task"})
        (root / "docs/prompts/prompt-surface-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n",
                                                                         encoding="utf-8")
        cases["cycle"] = (root, ["rename cycle"])
        for name, (root, needles) in cases.items():
            with self.subTest(case=name):
                before = _tree_digest(root)
                (out,), _ = _drive(self.profiled, [{"action": "render", "root": str(root)}])
                self.assertIn("prompt name migration blocked", out["error"])
                self.assertIn("All files were preserved and nothing was written", out["error"])
                for needle in needles:
                    self.assertIn(needle, out["error"])
                self.assertEqual(_tree_digest(root), before)

    def test_lint_reports_a_pending_migration(self) -> None:
        root = self._copy(self.fixture, "lint-pending")
        (lint,), _ = _drive(self.profiled, [{"action": "lint", "root": str(root)}])
        self.assertNotEqual(lint["rc"], 0)
        self.assertEqual(len(lint["pending"]), 1)
        self.assertIn("migration pending", lint["pending"][0])
        for key in OVERRIDES:
            self.assertIn(f"`{key}`", lint["pending"][0])
        self.assertIn("wf render-surfaces", lint["pending"][0])
        self.assertIn("docs/prompts/plan-task.prompt.md", lint["output"])  # required at the derived path
        control = self._copy(self.fixture, "default-lint-control")
        (rendered, default_lint), _ = _drive(self.default, [
            {"action": "render", "root": str(control)}, {"action": "lint", "root": str(control)}])
        self.assertNotIn("error", rendered)
        self.assertEqual(default_lint["pending"], [])

    def test_scan_reports_default_tokens_but_not_chain_tokens(self) -> None:
        root = self._copy(self.fixture, "scan")
        (root / "docs/references/names.md").write_text(
            _authored("Names") + "\nRun **Prepare wave**, then `Implement parcel`, then **Close parcel**.\n"
            "Use `wf-prepare-wave` and see docs/prompts/agents/prepare-wave.prompt.md.\n",
            encoding="utf-8")
        investigator = root / ".claude/agents/investigator.md"
        investigator.parent.mkdir(parents=True, exist_ok=True)
        investigator.write_text("---\nname: investigator\ndescription: Not for Plan change or Implement parcel.\n---\n\nBody.\n",
                        encoding="utf-8")
        (out,), _ = _drive(self.profiled, [{"action": "scan", "root": str(root)}])
        names = [row for row in out if row[0] == "docs/references/names.md"]
        self.assertIn(["docs/references/names.md", 9, "Prepare wave", "**Prepare wave**", "Prepare batch"], names)
        self.assertIn(["docs/references/names.md", 10, "wf-prepare-wave", "wf-prepare-wave", "wf-prepare-batch"], names)
        self.assertIn(["docs/references/names.md", 10, "docs/prompts/agents/prepare-wave.prompt.md",
                       "docs/prompts/agents/prepare-wave.prompt.md", "docs/prompts/agents/prepare-batch.prompt.md"],
                      names)
        matched = {row[3] for row in names}
        self.assertNotIn("`Implement parcel`", matched)  # a chain token: the container's current name
        self.assertNotIn("**Close parcel**", matched)
        investigator_rows = [row for row in out if row[0] == ".claude/agents/investigator.md"]
        self.assertEqual(investigator_rows, [[".claude/agents/investigator.md", 3, "Plan change (investigator agent description)",
                                      "Plan change", "Plan task"]])
        (default_out,), _ = _drive(self.default, [{"action": "scan", "root": str(root)}])
        self.assertEqual([row for row in default_out if row[0] in ("docs/references/names.md",
                                                                   ".claude/agents/investigator.md")], [])

    def test_scan_reports_a_default_alias_but_not_current_names(self) -> None:
        """AC-3 (wave 200xy, change 200xx): a bold or backticked default alias
        is reported with the key's current shortcut; a current shortcut or a
        current alias never is."""
        root = self._copy(self.fixture, "scan-alias")
        (root / "docs/references/aliases.md").write_text(
            _authored("Aliases") + "\nSay **Ready wave** or `Ready wave`.\n"
            "Say **Prepare batch** or `Gather items`.\n",
            encoding="utf-8")
        investigator = root / ".claude/agents/investigator.md"
        investigator.parent.mkdir(parents=True, exist_ok=True)
        investigator.write_text("---\nname: investigator\ndescription: Not for Ready wave or Gather items.\n---\n\nBody.\n",
                        encoding="utf-8")
        (out,), _ = _drive(self.profiled, [{"action": "scan", "root": str(root)}])
        rows = [row for row in out if row[0] == "docs/references/aliases.md"]
        self.assertIn(["docs/references/aliases.md", 9, "Ready wave", "**Ready wave**", "Prepare batch"], rows)
        self.assertIn(["docs/references/aliases.md", 9, "Ready wave", "`Ready wave`", "Prepare batch"], rows)
        self.assertEqual([row for row in rows if row[1] == 10], [])
        investigator_rows = [row for row in out if row[0] == ".claude/agents/investigator.md"]
        self.assertEqual(investigator_rows, [[".claude/agents/investigator.md", 3, "Ready wave (investigator agent description)",
                                      "Ready wave", "Prepare batch"]])
        (default_out,), _ = _drive(self.default, [{"action": "scan", "root": str(root)}])
        self.assertEqual([row for row in default_out if row[0] in ("docs/references/aliases.md",
                                                                   ".claude/agents/investigator.md")], [])


    def test_a_manifest_nested_past_the_recursion_limit_is_reported_not_raised(self) -> None:
        """Wave 200ey (200eu), AC-3: under a profile, a manifest nested past
        the recursion limit is reported unreadable (class only) and the
        render completes."""
        deep = "[" * 1_000_000 + "]" * 1_000_000
        try:
            json.loads(deep)
        except RecursionError:
            pass
        else:  # pragma: no cover - an interpreter without a nesting limit
            self.skipTest("json.loads parsed the nesting without a RecursionError")
        root = self._copy(self.fixture, "deep-manifest")
        (root / "docs/prompts/prompt-surface-manifest.json").write_text(deep, encoding="utf-8")
        (migrated, rendered), stderr = _drive(self.profiled, [
            {"action": "migrate", "root": str(root)}, {"action": "render", "root": str(root)}])
        self.assertNotIn("error", migrated)
        self.assertEqual(migrated["written"], [])
        self.assertEqual(len(migrated["diagnostics"]), 1)
        self.assertIn("is unreadable or not valid JSON (RecursionError)", migrated["diagnostics"][0])
        self.assertNotIn(str(root), migrated["diagnostics"][0])
        self.assertNotIn("error", rendered)
        self.assertIn("(RecursionError)", stderr)


# ---------------------------------------------------------------------------
# Wave 200xy (change 200xx): a fresh profiled install converges
# ---------------------------------------------------------------------------

def build_fresh_target(root: Path) -> Path:
    """A target with no prompt-surface manifest and no mapped lifecycle prompt,
    as a fresh install is when seed 050 first renders (before seed 012 step
    2.9 writes the manifest)."""
    shutil.copytree(DOCS_LINT_FIXTURE, root)
    for host in (".claude", ".codex", ".agents"):
        (root / host).mkdir()
    prompts = root / "docs" / "prompts"
    (prompts / "prompt-surface-manifest.json").unlink()
    for key in ("plan-change", "implement-change", "close-change"):
        (prompts / f"{_shipped_slug(key)}.prompt.md").unlink()
    return root


def _mapped_profile_paths() -> "set[str]":
    return {path for spec in OVERRIDES.values()
            for path in _prompt_pair(spec["slug"])}


def _prompt_pair(slug: str) -> "tuple[str, str]":
    return f"docs/prompts/{slug}.prompt.md", f"docs/prompts/agents/{slug}.prompt.md"


class FreshProfiledInstallTests(unittest.TestCase):
    """AC-1 and AC-2: with no manifest record, no pass writes at a renamed
    key's prompt paths; the render after the manifest exists materializes
    them with the record, and the next render writes nothing."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.default, cls.profiled, base = _Trees.get()
        cls.work = Path(tempfile.mkdtemp(dir=base))

    def test_first_render_skips_profile_paths_and_the_sequence_converges(self) -> None:
        root = build_fresh_target(self.work / "fresh-profiled")
        before = _tree_digest(root)
        (first,), first_err = _drive(self.profiled, [{"action": "render", "root": str(root)}])
        self.assertNotIn("error", first)
        after_first = _tree_digest(root)
        new_files = {rel for rel in after_first if after_first.get(rel) != before.get(rel)}
        self.assertTrue(new_files, "the first render wrote nothing at all")
        self.assertEqual(new_files & _mapped_profile_paths(), set())
        self.assertEqual(set(first["written"]) & _mapped_profile_paths(), set())
        self.assertIn("were not materialized in this render", first_err)
        self.assertIn("a rerun after the manifest exists creates them", first_err)
        (created, second, third, constants), _ = _drive(self.profiled, [
            {"action": "ensure_manifest", "root": str(root)},
            {"action": "render", "root": str(root)},
            {"action": "render", "root": str(root)},
            {"action": "constants", "root": str(root)}])
        self.assertEqual(created, {"created": True})
        self.assertNotIn("error", second)
        self.assertEqual(third, {"written": []})
        destinations = [row[0] for row in constants["baselines"]]
        for key in ("create-wave", "implement-wave", "prepare-wave", "review-wave", "close-wave",
                    "close-change"):
            self.assertIn(_prompt_pair(OVERRIDES[key]["slug"])[0], destinations)
        for key in ("add-change-to-wave", "remove-change-from-wave"):
            name = OVERRIDES[key]
            prompt = root / _prompt_pair(name["slug"])[0]
            body = prompt.read_text(encoding="utf-8")
            self.assertIn(f'Shortcut: **`{name["shortcut"]}`**', body)
            self.assertNotIn("{{generated_at}}", body)
        for destination in destinations:
            self.assertTrue((root / destination).is_file(), destination)
        self.assertTrue((root / "docs/prompts/agents/review-batch.prompt.md").is_file())
        manifest = json.loads((root / "docs/prompts/prompt-surface-manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["prompt_names"], {key: spec["slug"] for key, spec in OVERRIDES.items()})

    def test_an_investigator_enabled_first_render_also_skips_profile_paths(self) -> None:
        # With Investigator available the render runs a second carrier reconciliation
        # after the native wrappers; it must honor the same skip set.
        root = build_fresh_target(self.work / "fresh-profiled-investigator")
        investigator = root / "docs" / "agents" / "investigator.md"
        investigator.parent.mkdir(parents=True, exist_ok=True)
        investigator.write_text("# Investigator\n\nOwner: x\nStatus: active\nLast verified: 2026-01-01\n", encoding="utf-8")
        before = _tree_digest(root)
        (first,), _ = _drive(self.profiled, [{"action": "render", "root": str(root)}])
        self.assertNotIn("error", first)
        after_first = _tree_digest(root)
        new_files = {rel for rel in after_first if after_first.get(rel) != before.get(rel)}
        self.assertIn(".claude/agents/investigator.md", new_files, "the Investigator pass did not run")
        self.assertEqual(new_files & _mapped_profile_paths(), set())
        self.assertEqual(set(first["written"]) & _mapped_profile_paths(), set())

    def test_default_profile_sequence_is_unchanged(self) -> None:
        trees = {}
        for action in ("render", "render_without_skip"):
            root = build_fresh_target(self.work / f"fresh-default-{action}")
            (first, created, second), _ = _drive(self.default, [
                {"action": action, "root": str(root)},
                {"action": "ensure_manifest", "root": str(root)},
                {"action": action, "root": str(root)}])
            self.assertNotIn("error", first)
            self.assertNotIn("error", second)
            self.assertEqual(created, {"created": True})
            trees[action] = (first, second, _tree_digest(root))
        self.assertEqual(trees["render"], trees["render_without_skip"])
        self.assertIn("docs/prompts/prepare-wave.prompt.md", trees["render"][0]["written"])


class AtomicPromptCopyTests(unittest.TestCase):
    """The prompt moves publish their copy whole or not at all."""

    def setUp(self) -> None:
        import render_agent_surfaces as ras

        self.ras = ras
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name) / "prompts"
        self.target = self.folder / "plan-task.prompt.md"

    def test_an_interrupted_copy_leaves_no_target_and_no_temporary_file(self) -> None:
        with mock.patch.object(os, "fsync", side_effect=OSError(28, "No space left on device")):
            with self.assertRaises(OSError):
                self.ras._write_review_carrier_text(self.target, b"prompt\r\nbody\r\n", exclusive=True, root=self.folder.parent)
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_the_copy_is_exact_and_refuses_an_existing_target(self) -> None:
        self.ras._write_review_carrier_text(self.target, b"prompt\r\nbody\r\n", exclusive=True, root=self.folder.parent)
        self.assertEqual(self.target.read_bytes(), b"prompt\r\nbody\r\n")
        with self.assertRaises(RuntimeError):
            self.ras._write_review_carrier_text(self.target, b"other\n", exclusive=True, root=self.folder.parent)
        self.assertEqual(self.target.read_bytes(), b"prompt\r\nbody\r\n")
        self.assertEqual([p.name for p in self.folder.iterdir()], ["plan-task.prompt.md"])

    def test_without_hard_links_the_copy_still_refuses_an_existing_target(self) -> None:
        with mock.patch.object(os, "link", side_effect=OSError(1, "Operation not permitted")):
            self.ras._write_review_carrier_text(self.target, b"prompt\n", exclusive=True, root=self.folder.parent)
            self.assertEqual(self.target.read_bytes(), b"prompt\n")
            with self.assertRaises(RuntimeError):
                self.ras._write_review_carrier_text(self.target, b"other\n", exclusive=True, root=self.folder.parent)
        self.assertEqual(self.target.read_bytes(), b"prompt\n")
        self.assertEqual([p.name for p in self.folder.iterdir()], ["plan-task.prompt.md"])

    def test_without_hard_links_a_failed_direct_copy_leaves_no_target(self) -> None:
        """The no-hard-link fallback writes the target directly; when that
        write fails after creating it, the partial target is removed (a
        leftover would block every later run) and the move source stays."""
        repo = self.folder.parent
        pair = self.ras._PromptMovePair("plan", "prompts/old.prompt.md", "prompts/plan-task.prompt.md")
        self.folder.mkdir(parents=True)
        source = repo / pair.source
        source.write_bytes(b"prompt\r\nbody\r\n")
        real_open, real_fdopen = os.open, os.fdopen
        target_fds: set = set()

        def tracking_open(path, flags, *args, **kwargs):
            fd = real_open(path, flags, *args, **kwargs)
            # Wave 200ey (1zyv2): the writer opens relative to the folder's
            # descriptor where dir_fd is supported, so match the bare name too.
            if kwargs.get("dir_fd") is not None:
                if os.fsdecode(path) == self.target.name:
                    target_fds.add(fd)
            elif os.path.realpath(path) == os.path.realpath(self.target):
                target_fds.add(fd)
            return fd

        class _FailingWrite:
            def __init__(self, handle):
                self.handle = handle

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                self.handle.close()
                return False

            def write(self, data):
                self.handle.write(data[:3])
                self.handle.flush()
                raise OSError(28, "No space left on device")

        def failing_fdopen(fd, *args, **kwargs):
            handle = real_fdopen(fd, *args, **kwargs)
            return _FailingWrite(handle) if fd in target_fds else handle

        with mock.patch.object(os, "link", side_effect=OSError(1, "Operation not permitted")), \
                mock.patch.object(os, "open", tracking_open), \
                mock.patch.object(os, "fdopen", failing_fdopen):
            with self.assertRaises(OSError):
                self.ras._move_prompt_pair(repo, pair)
        self.assertTrue(target_fds, "the direct fallback write was not exercised")
        self.assertFalse(os.path.lexists(self.target))
        self.assertEqual(source.read_bytes(), b"prompt\r\nbody\r\n")
        self.assertEqual([p.name for p in self.folder.iterdir()], ["old.prompt.md"])


    def test_move_failures_name_relative_paths_and_classes(self) -> None:
        """Wave 200ey (200eu), AC-2: a move's read and source-unlink failures
        name the repository-relative paths and the exception class only."""
        sentinel = "zq-sentinel-oserror-text"
        repo = self.folder.parent
        pair = self.ras._PromptMovePair("plan", "prompts/old.prompt.md", "prompts/plan-task.prompt.md")
        self.folder.mkdir(parents=True)
        (repo / pair.source).write_bytes(b"prompt\n")
        with mock.patch.object(self.ras, "_read_move_source_identity",
                               side_effect=OSError(5, sentinel, str(repo / pair.source))), \
                self.assertRaises(RuntimeError) as raised:
            self.ras._move_prompt_pair(repo, pair)
        messages = [str(raised.exception)]
        real_unlink = self.ras.contained_files.unlink_contained

        def failing_unlink(root, path_self, *args, **kwargs):
            if path_self.name == "old.prompt.md":
                raise PermissionError(13, sentinel, str(path_self))
            return real_unlink(root, path_self, *args, **kwargs)

        with mock.patch.object(self.ras.contained_files, "unlink_contained", failing_unlink), self.assertRaises(RuntimeError) as raised:
            self.ras._move_prompt_pair(repo, pair)
        messages.append(str(raised.exception))
        for message, cls in zip(messages, ("(OSError)", "(PermissionError)")):
            self.assertIn("prompts/old.prompt.md", message)
            self.assertIn(cls, message)
            self.assertNotIn(sentinel, message)
            self.assertNotIn(str(repo), message)
            self.assertNotIn(str(repo.resolve()), message)
        self.assertTrue((repo / pair.source).is_file())


class RetiredNameScanAliasTests(unittest.TestCase):
    """A live alias is current: the scan never reports it as retired."""

    def test_a_default_phrase_kept_as_an_alias_is_not_reported(self) -> None:
        import reconcile_scan

        names = {key: dict(spec, aliases=list(spec["aliases"]))
                 for key, spec in vocabulary_profile.DEFAULT_PROMPT_NAMES.items()}
        names["prepare-wave"] = {"slug": "prepare-batch", "shortcut": "Prepare batch",
                                 "aliases": ["Prepare wave", "Ready wave"]}
        with reconcile_scan.vocabulary_profile.using_prompt_names(names):
            patterns, investigator = reconcile_scan._profile_prompt_name_tables()
        tokens = {token for _pattern, token, _suggestion in patterns}
        self.assertNotIn("Prepare wave", tokens)
        self.assertNotIn("Prepare wave", {token for _pattern, token, _suggestion in investigator})
        # The retired path and skill name are still reported.
        self.assertIn("docs/prompts/prepare-wave.prompt.md", tokens)
        self.assertIn("wf-prepare-wave", tokens)
        # Wave 200xy (200xx): a default alias kept as a current alias is
        # current, so it is not reported either.
        self.assertNotIn("Ready wave", tokens)

    def test_a_default_alias_is_reported_with_the_current_shortcut(self) -> None:
        import reconcile_scan

        names = {key: dict(spec, aliases=list(spec["aliases"]))
                 for key, spec in vocabulary_profile.DEFAULT_PROMPT_NAMES.items()}
        names["prepare-wave"] = {"slug": "prepare-batch", "shortcut": "Prepare batch", "aliases": ["Gather items"]}
        with reconcile_scan.vocabulary_profile.using_prompt_names(names):
            patterns, investigator = reconcile_scan._profile_prompt_name_tables()
        self.assertIn(("Ready wave", "Prepare batch"), {(token, suggestion) for _p, token, suggestion in patterns})
        self.assertIn(("Ready wave", "Prepare batch"), {(token, suggestion) for _p, token, suggestion in investigator})
        tokens = {token for _pattern, token, _suggestion in patterns}
        self.assertNotIn("Gather items", tokens)
        self.assertNotIn("Prepare batch", tokens)


# ---------------------------------------------------------------------------
# AC-10: the installing upgrade runs the migration
# ---------------------------------------------------------------------------

class ProfileInstallingUpgradeTests(unittest.TestCase):
    def test_installing_upgrade_moves_prompts_and_records_names(self) -> None:
        default, _profiled, base = _Trees.get()
        work = Path(tempfile.mkdtemp(dir=base))
        root = build_fixture(default, work / "target")
        framework = root / ".wavefoundry" / "framework"
        scripts = copy_scripts_tree(framework, with_support=False)
        apply_profile(scripts, shipped_default_profile())
        apply_profile(scripts, PROFILE)
        shutil.copytree(SCRIPTS_DIR.parent / "seeds", framework / "seeds")
        spec = importlib.util.spec_from_file_location("upgrade_wavefoundry_1zxnw", SCRIPTS_DIR / "upgrade_wavefoundry.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        import venv_bootstrap

        with mock.patch.object(venv_bootstrap, "ensure_python_resolves", return_value="ok"), \
                mock.patch.object(mod, "SCRIPTS_DIR", scripts), \
                mock.patch.object(mod, "_preferred_python", return_value=sys.executable), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            mod.phase_surface_rendering(root)
        prompts = root / "docs" / "prompts"
        self.assertEqual((prompts / "do-task.prompt.md").read_bytes(), IMPLEMENT_CHANGE_BYTES)
        self.assertTrue((prompts / "implement-parcel.prompt.md").is_file())
        self.assertNotEqual((prompts / "implement-parcel.prompt.md").read_bytes(), IMPLEMENT_CHANGE_BYTES)
        self.assertFalse((prompts / "implement-wave.prompt.md").exists())
        manifest = json.loads((prompts / "prompt-surface-manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["prompt_names"], {key: spec["slug"] for key, spec in OVERRIDES.items()})
        self.assertTrue((root / ".codex/skills/wf-prepare-batch/SKILL.md").is_file())
        self.assertFalse((root / ".codex/skills/wf-prepare-wave").exists())


@default_profile_only("renders this repository's own surfaces with the shipped names")
class DefaultRenderIdentityTests(unittest.TestCase):
    """AC-3: under the defaults a render of this repository's surfaces writes nothing."""

    COPIED = (".claude", ".codex", ".agents", ".cursor", "CLAUDE.md", "AGENTS.md", ".github",
              ".junie", "WARP.md")

    def test_render_of_this_repository_writes_nothing(self) -> None:
        import render_agent_surfaces as ras
        from declaration_support import base_declaration

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in self.COPIED:
                source = REPO_ROOT / name
                if source.is_dir():
                    shutil.copytree(source, root / name, symlinks=True)
                elif source.is_file():
                    shutil.copy2(source, root / name)
            shutil.copytree(REPO_ROOT / "docs", root / "docs", symlinks=True,
                            ignore=shutil.ignore_patterns("waves", "memory", "history", "reports"))
            before = _tree_digest(root)
            # The copied surfaces are stock, even when this suite is running
            # with a distribution declaration that adds its own skills.
            with base_declaration(), contextlib.redirect_stderr(io.StringIO()) as err:
                with mock.patch.object(ras, "SKILL_REGISTRY", ras._build_skill_registry()):
                    written = ras.render_agent_surfaces(root)
            self.assertEqual(written, [], err.getvalue())
            self.assertEqual(_tree_digest(root), before)
            manifest = json.loads((root / "docs/prompts/prompt-surface-manifest.json").read_text(encoding="utf-8"))
            self.assertNotIn("prompt_names", manifest)


# ---------------------------------------------------------------------------
# The default rename from "change" to "spec": installed repositories migrate
# ---------------------------------------------------------------------------

SKILL_FOLDERS = (".claude/skills", ".codex/skills", ".agents/skills")
EARLIER_SKILLS = ("wf-plan-change", "wf-close-change")
EARLIER_AGENT_BODIES = ("plan-change", "implement-change")
_EARLIER_ANCHOR = "# Framework prompt slugs a renamed prompt may not take:"


def _earlier_scripts_tree(dest: Path) -> Path:
    """A scripts tree that ships the earlier default names: each renamed key
    takes back its earlier slug and its alias as its shortcut. It stands for
    the framework a repository was rendered with before the rename."""
    scripts = _scripts_tree(dest, None)
    path = scripts / "vocabulary_profile.py"
    text = path.read_text(encoding="utf-8")
    assert text.count(_EARLIER_ANCHOR) == 1, "anchor moved"
    restore = (
        "DEFAULT_PROMPT_NAMES = {\n"
        "    key: ({**row, 'slug': EARLIER_DEFAULT_PROMPT_SLUGS[key], 'shortcut': row['aliases'][0], 'aliases': ()}\n"
        "          if key in EARLIER_DEFAULT_PROMPT_SLUGS else row)\n"
        "    for key, row in DEFAULT_PROMPT_NAMES.items()\n"
        "}\n"
        "EARLIER_DEFAULT_PROMPT_SLUGS = {}\n"
    )
    path.write_text(text.replace(_EARLIER_ANCHOR, restore + _EARLIER_ANCHOR), encoding="utf-8")
    return scripts


def _write_manifest(root: Path, manifest: dict) -> None:
    (root / "docs/prompts/prompt-surface-manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


def _read_manifest(root: Path) -> dict:
    return json.loads((root / "docs/prompts/prompt-surface-manifest.json").read_text(encoding="utf-8"))


def build_earlier_default_tree(earlier_scripts: Path, root: Path) -> Path:
    """A lint-clean target rendered by the earlier framework: the five
    prompts, two agent bodies and two skills at the earlier default names,
    every prompt registered in the manifest, no ``prompt_names`` record."""
    shutil.copytree(DOCS_LINT_FIXTURE, root)
    for host in (".claude", ".codex", ".agents"):
        (root / host).mkdir()
    prompts = root / "docs" / "prompts"
    manifest = _read_manifest(root)
    # The fixture models a current repository; take it back to the earlier names.
    for key in ("plan-change", "implement-change", "close-change"):
        (prompts / f"{_shipped_slug(key)}.prompt.md").rename(prompts / f"{key}.prompt.md")
    for entry in manifest["public_prompt_surface"]:
        if entry["doc"] == f"docs/prompts/{_shipped_slug('plan-change')}.prompt.md":
            entry.update(doc="docs/prompts/plan-change.prompt.md", shortcut="Plan change")
    _write_manifest(root, manifest)
    (out,), _stderr = _drive(earlier_scripts, [{"action": "render", "root": str(root)}])
    assert "error" not in out, out
    for key, title in (("add-change-to-wave", "Add Change To Wave"),
                       ("remove-change-from-wave", "Remove Change From Wave")):
        (prompts / f"{key}.prompt.md").write_text(_authored(title), encoding="utf-8")
    (prompts / "implement-change.prompt.md").write_bytes(IMPLEMENT_CHANGE_BYTES)
    (prompts / "agents").mkdir(exist_ok=True)
    for key in EARLIER_AGENT_BODIES:
        (prompts / "agents" / f"{key}.prompt.md").write_text(_authored(f"Agent body {key}"), encoding="utf-8")
    manifest = _read_manifest(root)
    known = {entry["doc"] for entry in manifest["public_prompt_surface"]}
    # Every mapped public prompt present is registered, as an install does.
    for key, (slug, shortcut, aliases) in DEFAULT_TABLE.items():
        if key in vocabulary_profile.EARLIER_DEFAULT_PROMPT_SLUGS:
            slug, shortcut = key, aliases[0]
        doc = f"docs/prompts/{slug}.prompt.md"
        if doc not in known and (root / doc).is_file():
            manifest["public_prompt_surface"].append({"doc": doc, "shortcut": shortcut})
    _write_manifest(root, manifest)
    return root


def _earlier_files(root: Path) -> "dict[str, bytes]":
    """The bytes of every earlier-named prompt and agent body, by path."""
    out = {}
    for key in vocabulary_profile.EARLIER_DEFAULT_PROMPT_SLUGS:
        for rel in _prompt_pair(key):
            if (root / rel).is_file():
                out[rel] = (root / rel).read_bytes()
    return out


def _renamed_rel(rel: str) -> str:
    """The path an earlier-named prompt or agent body moves to."""
    folder, name = rel.rsplit("/", 1)
    key = name[: -len(".prompt.md")]
    return f"{folder}/{_shipped_slug(key)}.prompt.md"


class DefaultSpecRenameMigrationTests(unittest.TestCase):
    """The shipped prompts renamed from "change" to "spec": a repository
    rendered under the earlier defaults moves on render, by the
    ``EARLIER_DEFAULT_PROMPT_SLUGS`` rule, and nothing of a distribution's
    moves."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.default, cls.profiled, base = _Trees.get()
        cls.work = Path(tempfile.mkdtemp(dir=base))
        cls.earlier = _earlier_scripts_tree(cls.work / "earlier-scripts")
        cls.tree = build_earlier_default_tree(cls.earlier, cls.work / "earlier-tree")

    def _copy(self, name: str, source: "Path | None" = None) -> Path:
        dest = self.work / name
        shutil.copytree(source or self.tree, dest, symlinks=True)
        return dest

    def test_the_earlier_tree_holds_the_earlier_names(self) -> None:
        # The fixture is what it claims to be, or the tests below prove nothing.
        files = _earlier_files(self.tree)
        self.assertEqual(len(files), 7, sorted(files))
        for folder in SKILL_FOLDERS:
            for name in EARLIER_SKILLS:
                self.assertTrue((self.tree / folder / name / "SKILL.md").is_file(), f"{folder} {name}")
        for folder in (".codex/skills", ".agents/skills"):
            self.assertTrue((self.tree / folder / "wf-close-change/agents/openai.yaml").is_file(), folder)
        manifest = _read_manifest(self.tree)
        self.assertNotIn("prompt_names", manifest)
        docs = {entry["doc"] for entry in manifest["public_prompt_surface"]}
        for key in (*vocabulary_profile.EARLIER_DEFAULT_PROMPT_SLUGS, "implement-wave"):
            self.assertIn(f"docs/prompts/{key}.prompt.md", docs)

    def _assert_migrated(self, root: Path, before: "dict[str, bytes]") -> None:
        for rel, data in before.items():
            with self.subTest(moved=rel):
                self.assertFalse(os.path.lexists(root / rel), rel)
                self.assertEqual((root / _renamed_rel(rel)).read_bytes(), data)
        manifest = _read_manifest(root)
        self.assertNotIn("prompt_names", manifest)
        entries = manifest["public_prompt_surface"]
        docs = [entry["doc"] for entry in entries]
        shortcuts = [entry["shortcut"] for entry in entries]
        self.assertEqual(len(docs), len(set(docs)), docs)
        self.assertEqual(len(shortcuts), len(set(shortcuts)), shortcuts)
        for key in vocabulary_profile.EARLIER_DEFAULT_PROMPT_SLUGS:
            self.assertIn({"doc": f"docs/prompts/{_shipped_slug(key)}.prompt.md",
                           "shortcut": DEFAULT_TABLE[key][1]}, entries)
            self.assertNotIn(f"docs/prompts/{key}.prompt.md", docs)
        for folder in SKILL_FOLDERS:
            for name in ("wf-plan-spec", "wf-close-spec"):
                self.assertTrue((root / folder / name / "SKILL.md").is_file(), f"{folder} {name}")
            for name in EARLIER_SKILLS:
                self.assertFalse(os.path.lexists(root / folder / name), f"{folder} {name}")
        claude_close = (root / ".claude/skills/wf-close-spec/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("\ndisable-model-invocation: true\n", claude_close)

    def test_render_moves_the_earlier_names_and_converges(self) -> None:
        root = self._copy("render")
        before = _earlier_files(root)
        (first, second, lint), _stderr = _drive(self.default, [
            {"action": "render", "root": str(root)}, {"action": "render", "root": str(root)},
            {"action": "lint", "root": str(root)}])
        self.assertNotIn("error", first)
        self._assert_migrated(root, before)
        self.assertEqual(second, {"written": []})
        self.assertEqual(lint["pending"], [])
        self.assertEqual(lint["rc"], 0, lint["output"][-3000:])

    def test_render_from_the_feature_names_ends_at_the_spec_names(self) -> None:
        root = self._copy("feature")
        prompts = root / "docs" / "prompts"
        manifest = _read_manifest(root)
        for key, shortcut in (("plan-change", "Plan feature"), ("implement-change", "Implement feature")):
            feature = key.replace("change", "feature")
            for folder in (prompts, prompts / "agents"):
                (folder / f"{key}.prompt.md").rename(folder / f"{feature}.prompt.md")
            for entry in manifest["public_prompt_surface"]:
                if entry["doc"] == f"docs/prompts/{key}.prompt.md":
                    entry.update(doc=f"docs/prompts/{feature}.prompt.md", shortcut=shortcut)
        _write_manifest(root, manifest)
        before = {rel.replace("feature", "change"): data for rel, data in (
            (str(path.relative_to(root).as_posix()), path.read_bytes())
            for path in sorted(prompts.rglob("*feature.prompt.md")))}
        self.assertEqual(len(before), 4, sorted(before))
        before.update(_earlier_files(root))
        (first, second, lint), _stderr = _drive(self.default, [
            {"action": "render", "root": str(root)}, {"action": "render", "root": str(root)},
            {"action": "lint", "root": str(root)}])
        self.assertNotIn("error", first)
        self.assertEqual(list(prompts.rglob("*feature.prompt.md")), [])
        self._assert_migrated(root, before)
        self.assertEqual(second, {"written": []})
        self.assertEqual(lint["rc"], 0, lint["output"][-3000:])

    def test_differing_files_at_both_names_write_nothing(self) -> None:
        root = self._copy("both-names")
        (root / "docs/prompts/plan-spec.prompt.md").write_text(_authored("Plan Spec"), encoding="utf-8")
        before = _tree_digest(root)
        (out,), _stderr = _drive(self.default, [{"action": "render", "root": str(root)}])
        self.assertIn("prompt name migration blocked", out["error"])
        self.assertIn("docs/prompts/plan-change.prompt.md -> docs/prompts/plan-spec.prompt.md", out["error"])
        self.assertIn("All files were preserved and nothing was written", out["error"])
        self.assertEqual(_tree_digest(root), before)

    def test_lint_reports_the_pending_migration_before_the_render(self) -> None:
        root = self._copy("lint-pending")
        (lint,), _stderr = _drive(self.default, [{"action": "lint", "root": str(root)}])
        self.assertNotEqual(lint["rc"], 0)
        self.assertEqual(len(lint["pending"]), 1, lint["pending"])
        self.assertIn("migration pending", lint["pending"][0])
        for key in vocabulary_profile.EARLIER_DEFAULT_PROMPT_SLUGS:
            self.assertIn(f"`{key}`", lint["pending"][0])
        self.assertIn("wf render-surfaces", lint["pending"][0])

    def test_a_missing_or_unreadable_manifest_adds_no_baseline_beside_an_earlier_prompt(self) -> None:
        for case in ("missing", "unreadable"):
            with self.subTest(manifest=case):
                root = self._copy(f"manifest-{case}")
                manifest = root / "docs/prompts/prompt-surface-manifest.json"
                if case == "missing":
                    manifest.unlink()
                else:
                    manifest.write_text("{not json", encoding="utf-8")
                close_before = (root / "docs/prompts/close-change.prompt.md").read_bytes()
                (migrated, rendered), stderr = _drive(self.default, [
                    {"action": "migrate", "root": str(root)}, {"action": "render", "root": str(root)}])
                self.assertEqual(migrated["written"], [])
                self.assertEqual(len(migrated["diagnostics"]), 1, migrated["diagnostics"])
                self.assertIn("repair or create it", migrated["diagnostics"][0])
                self.assertIn("were not materialized in this render", migrated["diagnostics"][0])
                self.assertNotIn("error", rendered)
                self.assertIn("repair or create it", stderr)
                for key in ("add-change-to-wave", "remove-change-from-wave", "close-change"):
                    self.assertFalse(os.path.lexists(root / vocabulary_profile.prompt_doc(key)))
                self.assertEqual((root / "docs/prompts/close-change.prompt.md").read_bytes(), close_before)

    def test_a_declared_skill_may_take_an_earlier_default_name(self) -> None:
        declared = {"wf-plan-change": {
            "title": "Distribution planning",
            "description": "Plan with the distribution's checklist. The distribution planning workflow.",
            "prompt_doc": "docs/prompts/dist-plan.prompt.md",
            "summary": ["Read the prompt doc before the first step."],
        }}
        scripts = _scripts_tree(self.work / "declared-scripts", None)
        apply_profile(scripts, {"description": "A skill at an earlier default name.",
                                "modules": {"mcp_tool_extensions": {"EXTENSION_SKILLS": declared}}})
        # A distribution that adopts the name after the rename: no earlier
        # core skill is left at it. The declared skill renders there and a
        # second render keeps it.
        root = self._copy("declared")
        for folder in SKILL_FOLDERS:
            shutil.rmtree(root / folder / "wf-plan-change")
        (root / "docs/prompts/dist-plan.prompt.md").write_text(_authored("Dist Plan"), encoding="utf-8")
        (out, second), stderr = _drive(scripts, [{"action": "render", "root": str(root)},
                                                 {"action": "render", "root": str(root)}])
        self.assertNotIn("error", out)
        self.assertEqual(second, {"written": []})
        self.assertNotIn("retired skill path", stderr)
        for folder in SKILL_FOLDERS:
            skill = (root / folder / "wf-plan-change/SKILL.md").read_text(encoding="utf-8")
            self.assertIn("name: wf-plan-change", skill)
            self.assertIn("The distribution planning workflow.", skill)
            self.assertTrue((root / folder / "wf-plan-spec/SKILL.md").is_file())
            # Not declared: still the earlier default, so it is removed.
            self.assertFalse(os.path.lexists(root / folder / "wf-close-change"), folder)
        # With the earlier core skill still there, the declared name keeps
        # the folder: it is not removed as retired (the existing file is
        # not the declared skill's, so the render leaves it as it is).
        root = self._copy("declared-over-core")
        (root / "docs/prompts/dist-plan.prompt.md").write_text(_authored("Dist Plan"), encoding="utf-8")
        before = {folder: (root / folder / "wf-plan-change/SKILL.md").read_bytes() for folder in SKILL_FOLDERS}
        (out,), stderr = _drive(scripts, [{"action": "render", "root": str(root)}])
        self.assertNotIn("error", out)
        self.assertNotIn("retired skill path", stderr)
        for folder in SKILL_FOLDERS:
            self.assertEqual((root / folder / "wf-plan-change/SKILL.md").read_bytes(), before[folder])
            self.assertFalse(os.path.lexists(root / folder / "wf-close-change"), folder)

    def _profile_scripts(self, name: str, overrides: dict) -> Path:
        scripts = _scripts_tree(self.work / name, None)
        apply_profile(scripts, {"description": "Reuses an earlier default slug.",
                                "modules": {"vocabulary_profile": {"PROMPT_NAME_OVERRIDES": overrides}}})
        return scripts

    def _fork_scripts(self, name, **values):
        return _scripts_tree(self.work / name, {
            "description": "Repository-scoped planning vocabulary",
            "modules": {"vocabulary_profile": values},
        })

    def test_custom_vocabulary_preserves_distinct_registered_roots_in_one_process(self):
        scripts = self._fork_scripts("noun-scripts", ITEM_NAME="Ticket", CONTAINER_NAME="Batch")
        first, second = self._copy("keep-a"), self._copy("keep-b")
        before = _earlier_files(first)
        # A registered custom slug and shortcut, without any distribution override.
        manifest = _read_manifest(second)
        manifest["prompt_names"] = {"plan-change": "design-ticket"}
        for entry in manifest["public_prompt_surface"]:
            if entry.get("doc") == _prompt_pair("plan-change")[0]:
                entry.update(doc=_prompt_pair("design-ticket")[0], shortcut="Design this ticket")
        for old, new in zip(_prompt_pair("plan-change"), _prompt_pair("design-ticket")):
            (second / old).rename(second / new)
        _write_manifest(second, manifest)
        jobs = []
        for root, shortcut in [(first, "Plan change"), (second, "Design this ticket"), (first, "Plan change")]:
            jobs.extend([dict(action="render", root=str(root)), dict(action="route", root=str(root), shortcut=shortcut)])
        results, stderr = _drive(scripts, jobs)
        for i, (root, slug) in enumerate([(first, "plan-change"), (second, "design-ticket"), (first, "plan-change")]):
            self.assertNotIn("error", results[2*i], results[2*i])
            route = results[2*i+1]
            self.assertEqual(route["path"], _prompt_pair(slug)[0])
            self.assertEqual(route["body"], (root / route["path"]).read_text())
            for folder in SKILL_FOLDERS:
                self.assertIn(route["path"], (root / folder / f"wf-{slug}/SKILL.md").read_text())
        self.assertEqual(results[4]["written"], [])
        self.assertEqual(before, _earlier_files(first))
        self.assertIn("Kept registered planning prompt names", stderr)
        self.assertIn("PROMPT_NAME_OVERRIDES", stderr)

    def test_reconciliation_preserves_the_registered_shortcut(self):
        scripts = self._fork_scripts("scan-custom", ITEM_NAME="Ticket")
        root = self._copy("scan-registered")
        doc = root / "docs/references/names.md"
        doc.parent.mkdir(parents=True, exist_ok=True)
        doc.write_text(_authored("Names") + "\nRun **Plan change**. Retire **Plan spec**.\n")
        (findings,), _ = _drive(scripts, [dict(action="scan", root=str(root))])
        matches = [(row[3], row[4]) for row in findings if row[0] == "docs/references/names.md"]
        self.assertEqual(matches, [("**Plan spec**", "Plan change")])

    def test_container_only_keeps_migrated_names_and_partial_override(self):
        scripts = self._fork_scripts("container-only", CONTAINER_NAME="Batch",
                                     PROMPT_NAME_OVERRIDES={"plan-change": {"shortcut": "Draft work",
                                                                           "aliases": ["Outline work"]}})
        root = self._copy("keep-migrated")
        _drive(self.default, [dict(action="render", root=str(root))])
        before = (root / _prompt_pair("plan-spec")[0]).read_bytes()
        result, _ = _drive(scripts, [dict(action="render", root=str(root)),
                                     dict(action="route", root=str(root), shortcut="Outline work")])
        self.assertNotIn("error", result[0], result[0])
        self.assertEqual(result[1]["path"], _prompt_pair("plan-spec")[0])
        self.assertEqual(before, (root / _prompt_pair("plan-spec")[0]).read_bytes())
        self.assertIn({"doc": _prompt_pair("plan-spec")[0], "shortcut": "Draft work"},
                      [{k: e[k] for k in ("doc", "shortcut")} for e in _read_manifest(root)["public_prompt_surface"]])

    def test_custom_unregistered_names_derive_from_nouns_and_explicit_override(self):
        scripts = self._fork_scripts("fresh-nouns", ITEM_NAME="Ticket", CONTAINER_NAME="Batch",
                                     PROMPT_NAME_OVERRIDES={"plan-change": {"slug":"draft-work", "shortcut":"Draft work"}})
        root = self._copy("fresh-nouns-target")
        # Five unregistered copied prompt templates and a new, empty manifest.
        manifest = _read_manifest(root)
        manifest["public_prompt_surface"] = []
        for key in vocabulary_profile.EARLIER_DEFAULT_PROMPT_SLUGS:
            for old, new in zip(_prompt_pair(key), _prompt_pair(_shipped_slug(key))):
                if (root / old).exists():
                    (root / old).rename(root / new)
        _write_manifest(root, manifest)
        names = {"plan-change": "draft-work", "implement-change": "implement-ticket-doc",
                 "close-change": "close-ticket-doc", "add-change-to-wave": "add-ticket-doc-to-batch",
                 "remove-change-from-wave": "remove-ticket-doc-from-batch"}
        jobs = [dict(action="render", root=str(root))] + [
            dict(action="route", root=str(root), shortcut=slug.replace("-", " ")) for slug in names.values()]
        results, _ = _drive(scripts, jobs)
        self.assertNotIn("error", results[0], results[0])
        self.assertEqual(_read_manifest(root)["prompt_names"], names)
        for result, slug in zip(results[1:], names.values()):
            self.assertEqual(result["path"], _prompt_pair(slug)[0])
            self.assertTrue(result["body"])

    def test_custom_explicit_slug_moves_only_that_registration_and_refuses_a_conflict(self):
        scripts = self._fork_scripts("explicit-registered", ITEM_NAME="Ticket",
                                     PROMPT_NAME_OVERRIDES={"plan-change": {"slug": "draft-ticket"}})
        root = self._copy("explicit-registered-target")
        old, dest = _prompt_pair("plan-change"), _prompt_pair("draft-ticket")
        before = _earlier_files(root)
        (root / dest[0]).write_text("Operator-authored document", encoding="utf-8")
        blocked, _ = _drive(scripts, [dict(action="render", root=str(root))])
        self.assertIn("prompt name migration blocked", blocked[0]["error"])
        self.assertEqual(_earlier_files(root), before)
        self.assertEqual((root / dest[0]).read_text(), "Operator-authored document")
        (root / dest[0]).unlink()
        results, _ = _drive(scripts, [dict(action="render", root=str(root)),
                                     dict(action="route", root=str(root), shortcut="Plan change"),
                                     dict(action="render", root=str(root))])
        self.assertNotIn("error", results[0], results[0])
        self.assertEqual(results[1]["path"], dest[0])
        for source, target in zip(old, dest):
            self.assertFalse((root / source).exists())
            self.assertEqual((root / target).read_bytes(), before[source])
        for rel, content in before.items():
            if rel not in old:
                self.assertEqual((root / rel).read_bytes(), content)
        self.assertEqual(results[2], {"written": []})

    def test_invalid_fresh_derived_names_refuse_before_render(self):
        root = build_fresh_target(self.work / "invalid-fresh-target")
        before = _tree_digest(root)
        # Distribution profile validation runs before the renderer receives a root.
        with self.assertRaisesRegex(ValueError, r"PROMPT_NAME_OVERRIDES\['plan-change'\] slug"):
            self._fork_scripts("invalid-fresh-names", ITEM_NAME="Issue/Request")
        self.assertEqual(_tree_digest(root), before)

    def test_a_profile_keeps_its_names(self) -> None:
        """Under the prompt-names profile a render of an applied tree moves or
        removes none of the profile's prompts or skills."""
        root = self._copy("profiled", self.tree)
        (applied,), _ = _drive(self.profiled, [{"action": "render", "root": str(root)}])
        self.assertNotIn("error", applied)
        self.assertEqual(_read_manifest(root)["prompt_names"],
                         {key: spec["slug"] for key, spec in OVERRIDES.items()})
        owned = {rel: digest for rel, digest in _tree_digest(root).items()
                 if any(rel in _prompt_pair(spec["slug"]) for spec in OVERRIDES.values())
                 or any(rel.startswith(f"{folder}/wf-{spec['slug']}/")
                        for folder in SKILL_FOLDERS for spec in OVERRIDES.values())}
        self.assertTrue(any(rel.endswith("/SKILL.md") for rel in owned))
        self.assertIn("docs/prompts/do-task.prompt.md", owned)
        (second, lint), _ = _drive(self.profiled, [
            {"action": "render", "root": str(root)}, {"action": "lint", "root": str(root)}])
        self.assertEqual(second, {"written": []})
        after = _tree_digest(root)
        self.assertEqual({rel: after.get(rel) for rel in owned}, owned)
        self.assertEqual(lint["pending"], [])
        self.assertEqual(lint["rc"], 0, lint["output"][-3000:])

    def test_a_profile_giving_the_container_an_earlier_default_slug(self) -> None:
        """The container prompt at ``implement-change`` (an earlier default
        slug, recorded as applied) stays put with its skill, whether the
        profile also renames the item prompt or leaves it at its default; and
        the same profile adopted from an earlier-default tree chains."""
        container_name = {"slug": "implement-change", "shortcut": "Implement batch"}
        profiles = {
            "item-renamed": ({"implement-wave": container_name,
                              "implement-change": {"slug": "do-item", "shortcut": "Do item"}}, "do-item"),
            "item-default": ({"implement-wave": container_name}, _shipped_slug("implement-change")),
        }
        for name, (overrides, item_slug) in profiles.items():
            with self.subTest(profile=name):
                scripts = self._profile_scripts(f"container-scripts-{name}", overrides)
                root = self._copy(f"container-{name}")
                (root / "docs/prompts/agents/implement-wave.prompt.md").write_text(
                    _authored("Agent body implement-wave"), encoding="utf-8")
                container = (root / "docs/prompts/implement-wave.prompt.md").read_bytes()
                container_agent = (root / "docs/prompts/agents/implement-wave.prompt.md").read_bytes()
                item_agent = (root / "docs/prompts/agents/implement-change.prompt.md").read_bytes()
                (adopted,), _ = _drive(scripts, [{"action": "render", "root": str(root)}])
                self.assertNotIn("error", adopted)
                prompts = root / "docs" / "prompts"
                # The adoption chains: the item leaves the earlier default slug first.
                self.assertEqual((prompts / f"{item_slug}.prompt.md").read_bytes(), IMPLEMENT_CHANGE_BYTES)
                self.assertEqual((prompts / f"agents/{item_slug}.prompt.md").read_bytes(), item_agent)
                self.assertEqual((prompts / "implement-change.prompt.md").read_bytes(), container)
                self.assertEqual((prompts / "agents/implement-change.prompt.md").read_bytes(), container_agent)
                self.assertFalse(os.path.lexists(prompts / "implement-wave.prompt.md"))
                self.assertEqual(_read_manifest(root)["prompt_names"],
                                 {key: spec["slug"] for key, spec in overrides.items()})
                kept = {rel: digest for rel, digest in _tree_digest(root).items()
                        if rel in (*_prompt_pair("implement-change"), *_prompt_pair(item_slug))
                        or any(rel.startswith(f"{folder}/wf-implement-change/") for folder in SKILL_FOLDERS)}
                self.assertIn(".claude/skills/wf-implement-change/SKILL.md", kept)
                (second,), _ = _drive(scripts, [{"action": "render", "root": str(root)}])
                self.assertEqual(second, {"written": []})
                after = _tree_digest(root)
                self.assertEqual({rel: after.get(rel) for rel in kept}, kept)


# ---------------------------------------------------------------------------
# Wave 23z45 (change 23z8y): planning names derive from each key's role
# ---------------------------------------------------------------------------

# A distribution that vendors the framework through a word map (the shipped
# item word to "wave", the shipped container word to "set"): item Wave,
# container Set, the container prompts at their Set names, and the earlier
# default slug VALUES rewritten by the same map. The prompt keys are not.
_RENAMED_VOCABULARY = {"ITEM_NAME": "Wave", "ITEM_NAME_PLURAL": "Waves",
                       "CONTAINER_NAME": "Set", "CONTAINER_NAME_PLURAL": "Sets"}
_RENAMED_CONTAINER_NAMES = {
    "create-wave": {"slug": "create-set", "shortcut": "Create set"},
    "prepare-wave": {"slug": "prepare-set", "shortcut": "Prepare set"},
    "implement-wave": {"slug": "implement-set", "shortcut": "Implement set"},
    "pause-wave": {"slug": "pause-set", "shortcut": "Pause set"},
    "review-wave": {"slug": "review-set", "shortcut": "Review set"},
    "close-wave": {"slug": "close-set", "shortcut": "Close set"},
}
_RENAMED_EARLIER_SLUGS = {
    "plan-change": "plan-wave",
    "add-change-to-wave": "add-wave-to-set",
    "remove-change-from-wave": "remove-wave-from-set",
    "implement-change": "implement-wave",
    "close-change": "close-wave",
}
# The two keys whose word-derived names collided with the container prompts.
_RENAMED_TWO_PINS = {
    "implement-change": {"slug": "implement-wave", "shortcut": "Implement wave"},
    "close-change": {"slug": "close-wave", "shortcut": "Close wave"},
}
# (slug, shortcut, aliases) per planning key: what each profile derived
# before this change, recorded by execution against the unmodified module.
_SHIPPED_PLANNING_NAMES = {
    "plan-change": ("plan-spec", "Plan spec", ("Plan change",)),
    "add-change-to-wave": ("add-spec-to-wave", "Add spec to wave", ("Add change to wave",)),
    "remove-change-from-wave": ("remove-spec-from-wave", "Remove spec from wave", ("Remove change from wave",)),
    "implement-change": ("implement-spec", "Implement spec", ("Implement change",)),
    "close-change": ("close-spec", "Close spec", ("Close change",)),
}
_TICKET_BATCH_PLANNING_NAMES = {
    "plan-change": ("plan-ticket-doc", "Plan ticket doc", ()),
    "add-change-to-wave": ("add-ticket-doc-to-batch", "Add ticket doc to batch", ()),
    "remove-change-from-wave": ("remove-ticket-doc-from-batch", "Remove ticket doc from batch", ()),
    "implement-change": ("implement-ticket-doc", "Implement ticket doc", ()),
    "close-change": ("close-ticket-doc", "Close ticket doc", ()),
}
_WAVE_SET_PLANNING_NAMES = {
    "plan-change": ("plan-wave-doc", "Plan wave doc", ()),
    "add-change-to-wave": ("add-wave-doc-to-set", "Add wave doc to set", ()),
    "remove-change-from-wave": ("remove-wave-doc-from-set", "Remove wave doc from set", ()),
    "implement-change": ("implement-wave-doc", "Implement wave doc", ()),
    "close-change": ("close-wave-doc", "Close wave doc", ()),
}
_EARLIER_TABLE_RE = re.compile(r'(?ms)^EARLIER_DEFAULT_PROMPT_SLUGS: "dict\[str, str\]" = \{\n.*?^\}\n')

# ``sys.argv[1]`` the scripts tree: import the profile as a fresh interpreter
# does and print every derived name for a repository with no manifest.
_IMPORT_PROBE = r"""
import json, sys
sys.path.insert(0, sys.argv[1])
import vocabulary_profile as vp
names = vp.derive_prompt_names(manifest={})
print(json.dumps({key: [row["slug"], row["shortcut"], list(row["aliases"])] for key, row in names.items()}))
"""


def _renamed_scripts_tree(dest: Path, pins: "dict | None" = None) -> Path:
    """A scripts tree as the renaming distribution vendors it. The vocabulary
    and the overrides are applied (and validated) the way a fork edits them;
    the earlier slug values are then rewritten as its word map does, with no
    validation, so the caller observes the import itself."""
    scripts = _scripts_tree(dest, {
        "description": "A distribution whose rename also rewrites upstream's file words.",
        "modules": {"vocabulary_profile": {
            **_RENAMED_VOCABULARY, "PROMPT_NAME_OVERRIDES": {**_RENAMED_CONTAINER_NAMES, **(pins or {})}}},
    })
    path = scripts / "vocabulary_profile.py"
    text = path.read_text(encoding="utf-8")
    rows = "".join(f'    "{key}": "{slug}",\n' for key, slug in _RENAMED_EARLIER_SLUGS.items())
    rewritten, count = _EARLIER_TABLE_RE.subn(
        lambda _m: 'EARLIER_DEFAULT_PROMPT_SLUGS: "dict[str, str]" = {\n' + rows + "}\n", text)
    assert count == 1, "the earlier default slug table moved"
    path.write_text(rewritten, encoding="utf-8")
    return scripts


def _import_names(scripts: Path) -> "tuple[int, dict, str]":
    """(return code, derived names, stderr) of a fresh interpreter importing
    ``scripts``' vocabulary profile."""
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    result = subprocess.run([sys.executable, "-B", "-c", _IMPORT_PROBE, str(scripts)],
                            env=env, text=True, capture_output=True, check=False, timeout=300)
    names = json.loads(result.stdout.strip().splitlines()[-1]) if result.returncode == 0 else {}
    return result.returncode, names, result.stderr


def _role_table_problems(roles: dict, keys, tier_words) -> "list[str]":
    """Why ``roles`` is not a usable role declaration for ``keys``: a key
    without a role, a role for no key, or a phrase holding a tier word."""
    problems = [f"{key}: no role declared" for key in keys if key not in roles]
    problems += [f"{key}: a role for a key that is not a planning key" for key in roles if key not in keys]
    banned = {word.casefold() for word in tier_words}
    for key, phrase in roles.items():
        for word in re.findall(r"[A-Za-z0-9]+", str(phrase)):
            if word.casefold() in banned:
                problems.append(f"{key}: the phrase {phrase!r} holds the tier word {word!r}")
    return problems


@contextlib.contextmanager
def _planning_vocabulary(item: str, container: str, **tables):
    """The loaded module under an item and container name (both are read at
    call time), with any of its tables replaced."""
    with contextlib.ExitStack() as stack:
        for name, value in {"ITEM_NAME": item, "CONTAINER_NAME": container, **tables}.items():
            stack.enter_context(mock.patch.object(vocabulary_profile, name, value))
        yield


def _planning_rows(overrides: dict) -> dict:
    names = vocabulary_profile.derive_prompt_names(overrides, manifest={})
    return {key: (names[key]["slug"], names[key]["shortcut"], tuple(names[key]["aliases"]))
            for key in vocabulary_profile.EARLIER_DEFAULT_PROMPT_SLUGS}


class _RenamedTrees:
    """The renamed distribution's scripts trees, built once on first use."""

    trees: "dict[str, Path]" = {}

    @classmethod
    def get(cls, name: str) -> Path:
        if name not in cls.trees:
            _default, _profiled, base = _Trees.get()
            pins = {"renamed": None, "renamed-two-pins": _RENAMED_TWO_PINS}[name]
            cls.trees[name] = _renamed_scripts_tree(Path(tempfile.mkdtemp(dir=base)) / name, pins)
        return cls.trees[name]


class RoleDerivedPlanningNameTests(unittest.TestCase):
    """A custom planning vocabulary names each unregistered planning key from
    its role and the profile's nouns, whatever a rename did to the earlier
    default slugs."""

    def test_a_renamed_vocabulary_imports_with_role_correct_names(self) -> None:
        # AC-1. Before the change this import raised VocabularyProfileInvalid:
        # ``implement-set`` and ``close-set`` were each derived for two keys.
        code, names, stderr = _import_names(_RenamedTrees.get("renamed"))
        self.assertEqual(code, 0, stderr[-3000:])
        derived = {key: tuple(names[key][:2]) + (tuple(names[key][2]),) for key in _RENAMED_EARLIER_SLUGS}
        self.assertEqual(derived, _WAVE_SET_PLANNING_NAMES)
        for key in ("plan-change", "implement-change", "close-change"):
            words = names[key][0].split("-")
            self.assertEqual(words[1:], ["wave", "doc"], key)
            self.assertNotIn("set", words, key)
        for key in ("add-change-to-wave", "remove-change-from-wave"):
            words = names[key][0].split("-")
            self.assertEqual(words[1:3], ["wave", "doc"], key)
            self.assertEqual(words[-1], "set", key)
            self.assertEqual(words.count("set"), 1, key)
        slugs = [row[0] for row in names.values()]
        shortcuts = [row[1].casefold() for row in names.values()]
        self.assertEqual(len(slugs), len(set(slugs)), slugs)
        self.assertEqual(len(shortcuts), len(set(shortcuts)), shortcuts)
        self.assertEqual({names[key][0] for key in _RENAMED_CONTAINER_NAMES},
                         {spec["slug"] for spec in _RENAMED_CONTAINER_NAMES.values()})

    def test_two_pins_leave_the_other_keys_at_their_role_names(self) -> None:
        # AC-4. Before the change the plan key came out as ``plan-set``.
        code, names, stderr = _import_names(_RenamedTrees.get("renamed-two-pins"))
        self.assertEqual(code, 0, stderr[-3000:])
        for key in ("plan-change", "add-change-to-wave", "remove-change-from-wave"):
            self.assertEqual((names[key][0], names[key][1]), _WAVE_SET_PLANNING_NAMES[key][:2], key)
        self.assertNotIn("set", names["plan-change"][0].split("-"))
        for key, spec in _RENAMED_TWO_PINS.items():
            self.assertEqual((names[key][0], names[key][1]), (spec["slug"], spec["shortcut"]), key)

    def test_unrenamed_profiles_keep_the_names_they_had(self) -> None:
        # AC-2: the literal tables above were recorded before the change.
        for item, container, overrides, expected in (
                ("Spec", "Wave", {}, _SHIPPED_PLANNING_NAMES),
                ("Change", "Wave", {}, _SHIPPED_PLANNING_NAMES),
                ("Ticket", "Batch", {}, _TICKET_BATCH_PLANNING_NAMES),
                ("Wave", "Set", _RENAMED_CONTAINER_NAMES, _WAVE_SET_PLANNING_NAMES)):
            with self.subTest(item=item, container=container), _planning_vocabulary(item, container):
                self.assertEqual(vocabulary_profile.prompt_name_errors(overrides, manifest={}), [])
                self.assertEqual(_planning_rows(overrides), expected)

    def test_the_derivation_reads_no_slug_word(self) -> None:
        # Requirement 2: neither table's slug words reach a derived name.
        earlier = {key: f"zz-change-{index}-wave" for index, key in enumerate(_RENAMED_EARLIER_SLUGS)}
        defaults = {key: ({**row, "slug": f"yy-wave-{key}-change"} if key in earlier else row)
                    for key, row in vocabulary_profile.DEFAULT_PROMPT_NAMES.items()}
        with _planning_vocabulary("Ticket", "Batch", EARLIER_DEFAULT_PROMPT_SLUGS=earlier,
                                  DEFAULT_PROMPT_NAMES=defaults):
            self.assertEqual(_planning_rows({}), _TICKET_BATCH_PLANNING_NAMES)
        with _planning_vocabulary("Wave", "Set", EARLIER_DEFAULT_PROMPT_SLUGS=dict(_RENAMED_EARLIER_SLUGS)):
            self.assertEqual(vocabulary_profile.prompt_name_errors(_RENAMED_CONTAINER_NAMES, manifest={}), [])
            self.assertEqual(_planning_rows(_RENAMED_CONTAINER_NAMES), _WAVE_SET_PLANNING_NAMES)

    def test_the_role_table_covers_the_planning_keys_and_holds_no_tier_word(self) -> None:
        # AC-3. The tier words are the shipped ones, whatever profile is loaded.
        shipped = shipped_default_profile()["modules"]["vocabulary_profile"]
        with _planning_vocabulary(shipped["ITEM_NAME"], shipped["CONTAINER_NAME"]):
            planning = vocabulary_profile.planning_noun().split()
        tier_words = {"change", shipped["ITEM_NAME"], shipped["CONTAINER_NAME"], *planning}
        self.assertEqual({word.casefold() for word in tier_words}, {"change", "wave", "spec"})
        roles = vocabulary_profile.PLANNING_PROMPT_ROLES
        keys = tuple(vocabulary_profile.EARLIER_DEFAULT_PROMPT_SLUGS)
        self.assertEqual(_role_table_problems(roles, keys, tier_words), [])
        for phrase in roles.values():
            self.assertIn("{item}", phrase)
        # Each check reports its own defect, by name.
        for key in keys:
            dropped = {k: v for k, v in roles.items() if k != key}
            self.assertEqual(_role_table_problems(dropped, keys, tier_words), [f"{key}: no role declared"])
            self.assertEqual(_role_table_problems(roles, [k for k in keys if k != key], tier_words),
                             [f"{key}: a role for a key that is not a planning key"])
            for word in sorted(tier_words):
                planted = {**roles, key: roles[key].replace("{item}", word.lower())}
                problems = _role_table_problems(planted, keys, tier_words)
                self.assertEqual(len(problems), 1, problems)
                self.assertIn(f"holds the tier word {word.lower()!r}", problems[0])
                self.assertTrue(problems[0].startswith(f"{key}: "), problems[0])


class FreshRenamedInstallTests(unittest.TestCase):
    """AC-6: a fresh install under the renamed distribution records the
    role-derived names and routes each planning shortcut to its own key's
    prompt path, never to a container prompt."""

    @classmethod
    def setUpClass(cls) -> None:
        _default, _profiled, base = _Trees.get()
        cls.work = Path(tempfile.mkdtemp(dir=base))

    def _install(self, scripts: Path, name: str, shortcuts) -> "tuple[Path, list]":
        root = build_fresh_target(self.work / name)
        (first, created, second, third, *routes), _ = _drive(scripts, [
            {"action": "render", "root": str(root)},
            {"action": "ensure_manifest", "root": str(root)},
            {"action": "render", "root": str(root)},
            {"action": "render", "root": str(root)},
            *({"action": "route", "root": str(root), "shortcut": shortcut} for shortcut in shortcuts)])
        self.assertNotIn("error", first)
        self.assertEqual(created, {"created": True})
        self.assertNotIn("error", second)
        self.assertEqual(third, {"written": []})
        return root, routes

    def test_the_unpinned_install_records_and_routes_the_role_names(self) -> None:
        expected = {key: row[0] for key, row in _WAVE_SET_PLANNING_NAMES.items()}
        shortcuts = {key: row[1] for key, row in _WAVE_SET_PLANNING_NAMES.items()}
        root, routes = self._install(_RenamedTrees.get("renamed"), "fresh-renamed", shortcuts.values())
        for slug, expected_clause in (
                ("create-set", "the shared outcome of the admitted work"),
                ("implement-set", "Before the first implementation edit for each admitted work item")):
            with self.subTest(prompt=slug):
                body = (root / _prompt_pair(slug)[0]).read_text(encoding="utf-8")
                self.assertIn(expected_clause, body)
        recorded = _read_manifest(root)["prompt_names"]
        self.assertEqual({key: recorded.get(key) for key in expected}, expected)
        self.assertEqual({key: recorded.get(key) for key in _RENAMED_CONTAINER_NAMES},
                         {key: spec["slug"] for key, spec in _RENAMED_CONTAINER_NAMES.items()})
        container_paths = {_prompt_pair(spec["slug"])[0] for spec in _RENAMED_CONTAINER_NAMES.values()}
        for key, route in zip(shortcuts, routes):
            self.assertEqual(route["path"], _prompt_pair(expected[key])[0], key)
            self.assertNotIn(route["path"], container_paths, key)
        close_doc = root / _prompt_pair(expected["close-change"])[0]
        self.assertTrue(close_doc.is_file())
        self.assertTrue(close_doc.read_text(encoding="utf-8").strip())
        for key in ("plan-change", "close-change"):
            for folder in SKILL_FOLDERS:
                skill = (root / folder / f"wf-{expected[key]}/SKILL.md").read_text(encoding="utf-8")
                self.assertIn(_prompt_pair(expected[key])[0], skill, (key, folder))
                for path in container_paths:
                    self.assertNotIn(path, skill, (key, folder))

    def test_the_two_pin_install_keeps_the_plan_shortcut_off_the_container(self) -> None:
        # Before the change this arrangement offered "Plan set" for the plan key.
        root, (plan, container_phrase) = self._install(
            _RenamedTrees.get("renamed-two-pins"), "fresh-renamed-two-pins", ("Plan wave doc", "Plan set"))
        self.assertEqual(plan["path"], _prompt_pair("plan-wave-doc")[0])
        self.assertIsNone(container_phrase["path"])
        recorded = _read_manifest(root)["prompt_names"]
        self.assertEqual(recorded.get("plan-change"), "plan-wave-doc")
        self.assertEqual({key: recorded.get(key) for key in _RENAMED_TWO_PINS},
                         {key: spec["slug"] for key, spec in _RENAMED_TWO_PINS.items()})


def tearDownModule() -> None:  # noqa: N802 (unittest name)
    if _Trees.tmp is not None:
        _Trees.tmp.cleanup()
        _Trees.tmp = None


if __name__ == "__main__":
    unittest.main()
