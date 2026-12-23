"""Declared extra change kinds (wave 1zimf, change 1zimp).

The change-kind token of a change id comes from one source,
``vocabulary_profile.CHANGE_KINDS`` (the fixed core kinds plus the
distribution-declared ``EXTRA_CHANGE_KINDS``). Docs-lint, the server and the
``lifecycle_id`` CLI derive from it.

Scratch profiles exercise the shipped grammar and the same decision records
before and after retirement (wave 26sw7). The core retirement of ``feat``
holds in every profile.
"""
from __future__ import annotations

import ast
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from record_layout_support import (
    DOCS_LINT_FIXTURE,
    SCRIPTS_DIR,
    SHIPPED_DEFAULTS,
    apply_profile,
    copy_scripts_tree,
    localized_docs_lint_fixture,
    shipped_default_profile,
)
import test_docs_lint as docs_lint_tests  # the fixture's record-reference localizer
import vocabulary_profile

# Today's kinds, frozen: the default grammar must stay exactly this.
FROZEN_KINDS = ("bug", "feat", "enh", "change", "doc", "debt", "ref", "task", "maint", "ops")
# The kinds no creation path mints (wave 1zli8), frozen.
FROZEN_RETIRED = ("feat",)
FROZEN_KIND_PATTERN = r"(?:bug|feat|enh|change|doc|debt|ref|task|maint|ops)"

FIXTURE_CHANGE = "00059-enh fixture-follow-up"
FEAT_CHANGE = "00059-feat fixture-follow-up"
FEAT_PLAN = "00060-feat fixture-plan"
DECISION_CHANGE = "00059-decision fixture-follow-up"
DECISION_PLAN = "00060-decision fixture-plan"


EXTRAS = ["decision", "spike"]
GUIDANCE = "Use wf_new_adr for new decisions."


def _scratch_scripts(tmp: Path, extra_kinds: list, *, retired: dict[str, str] | None = None) -> Path:
    """Apply the distribution declarations to a copy of the shipped profile."""
    profile = shipped_default_profile()
    profile["modules"]["vocabulary_profile"].update(
        EXTRA_CHANGE_KINDS=list(extra_kinds), EXTRA_RETIRED_CHANGE_KINDS=retired or {},
    )
    scripts = copy_scripts_tree(tmp / "framework")
    apply_profile(scripts, profile, modules=("vocabulary_profile", "record_paths"))
    return scripts


def _run_in(scripts: Path, code: str, *args: str, cwd: "Path | None" = None, env: "dict | None" = None) -> dict:
    environ = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    environ.update(env or {})
    environ["PYTHONDONTWRITEBYTECODE"] = "1"
    done = subprocess.run(
        [sys.executable, "-B", "-c", code, str(scripts), *args],
        cwd=str(cwd or scripts), env=environ, capture_output=True, text=True, timeout=300,
    )
    if done.returncode != 0:
        raise AssertionError(f"scratch driver failed:\n{done.stdout[-3000:]}\n{done.stderr[-6000:]}")
    return json.loads(done.stdout.strip().splitlines()[-1])


_PLAN_TEXT = (
    "# Fixture Plan\n\nOwner: Engineering\nStatus: active\nLast verified: 2026-03-21\n\n"
    "Change ID: `{change_id}`\n\n## Rationale\n\nFixture plan for the change-kind checks.\n"
)


def _plant(root: Path, *, old: str, new: str, plan_id: "str | None", waves_dir: Path) -> None:
    """Rename the fixture's follow-up change to ``new`` everywhere, and add a plan."""
    for path in sorted(root.rglob("*.md")):
        text = path.read_text(encoding="utf-8")
        if old in text:
            path.write_text(text.replace(old, new), encoding="utf-8")
    for path in sorted(waves_dir.rglob(f"{old}.md")):
        path.rename(path.with_name(f"{new}.md"))
    if plan_id is not None:
        plans = root / "docs" / "plans"
        plans.mkdir(parents=True, exist_ok=True)
        (plans / f"{plan_id}.md").write_text(_PLAN_TEXT.format(change_id=plan_id), encoding="utf-8")


_LINT_DRIVER = r"""
import json, os, shutil, subprocess, sys
from pathlib import Path
scripts = Path(sys.argv[1])
fixture, root = Path(sys.argv[2]), Path(sys.argv[3])
shutil.copytree(fixture, root)
plant = json.loads(sys.argv[4])
for path in sorted(root.rglob("*.md")):
    text = path.read_text(encoding="utf-8")
    if plant["old"] in text:
        path.write_text(text.replace(plant["old"], plant["new"]), encoding="utf-8")
for path in sorted(root.rglob(plant["old"] + ".md")):
    path.rename(path.with_name(plant["new"] + ".md"))
journal = root / "docs/agents/journals/wave-coordinator.md"
with journal.open("a", encoding="utf-8") as stream:
    stream.write("\nChange ID: `" + plant["new"] + "`\n")
plans = root / "docs" / "plans"
plans.mkdir(parents=True, exist_ok=True)
for plan_id, text in plant["plans"].items():
    (plans / (plan_id + ".md")).write_text(text, encoding="utf-8")
env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
env["PROJECT_ROOT"] = str(root)
lint = subprocess.run([sys.executable, "-B", str(scripts / "docs_lint.py")], cwd=str(root), env=env,
                      capture_output=True, text=True, timeout=300)
sys.path.insert(0, str(scripts))
os.environ["PROJECT_ROOT"] = str(root)
import vocabulary_profile
from wave_lint_lib import constants
from wave_lint_lib import wave_validators
event = "Source event: `decision-log:" + plant["new"] + ":0123456789abcdef`"
# A slug ending in "secret" trips the memory lint rule unless the validator
# recognizes the generated decision-log separator.
secret_event = event.replace("fixture-follow-up:", "fixture-secret:")
mint = subprocess.run([sys.executable, "-B", str(scripts / "lifecycle_id.py"), "--kind", "decision", "--slug", "minted"],
                      cwd=str(root), env=env, capture_output=True, text=True, timeout=120)
from wf_server import server_impl
history = {}
if "admit" in plant:
    member, plan = plant["new"], plant["admit"]
    wave = next(root.rglob(member + ".md")).parent
    spec = wave / (member + ".md")
    before = spec.read_bytes()
    for token in (member, plan):
        lookup = server_impl.wf_get_change_response(root, token)
        history[token] = lookup["data"]["change"]["path"]
    admission = server_impl.wf_add_change_response(root, wave.name, plan, mode="create")
    history["admission"] = admission
    history["moved"] = (wave / (plan + ".md")).is_file() and not (plans / (plan + ".md")).exists()
    history["recorded"] = plan in (wave / vocabulary_profile.RECORD_FILENAME).read_text(encoding="utf-8")

    import server
    folder = root / "docs/architecture/decisions"
    folder.mkdir(parents=True, exist_ok=True)
    index = folder / "README.md"
    index.write_text("## Index\n\n| ADR | Title | Status |\n| --- | --- | --- |\n", encoding="utf-8")
    tools = server.build_server(root)._tool_manager._tools
    adr = tools["wf_new_adr"].fn(slug="record-decisions", mode="create", markdown=plant["draft"])
    history["adr"] = adr
    if adr["status"] == "ok":
        history["page"] = (root / adr["data"]["path"]).read_text(encoding="utf-8")
        history["index"] = index.read_text(encoding="utf-8")
    history["unchanged"] = before == spec.read_bytes()
created = server_impl.change_doc_response(root, "decision", "made-here")
refused = server_impl.change_doc_response(root, "decison", "typo")
upper = server_impl.change_doc_response(root, "DECISION", "upper")
core = server_impl.change_doc_response(root, "enh", "core-kind")
retired = server_impl.change_doc_response(root, "feat", "retired-kind")
print(json.dumps({
    "history": history,
    "kinds": list(vocabulary_profile.CHANGE_KINDS),
    "lint_rc": lint.returncode,
    "lint_out": lint.stdout[-8000:] + lint.stderr[-2000:],
    "event_exempt": bool(wave_validators._DECISION_LOG_SOURCE_EVENT_RE.match(event)),
    "event_reasons": sorted(wave_validators._memory_forbidden_match(secret_event)),
    "reference": constants.CHANGE_REFERENCE_PATTERN.findall(journal.read_text(encoding="utf-8").splitlines()[-1]),
    "mint_rc": mint.returncode,
    "mint_out": mint.stdout.strip(),
    "mint_err": mint.stderr[-2000:],
    "created": created,
    "created_exists": (root / created.get("data", {}).get("path", "missing")).is_file(),
    "refused": refused,
    "upper": upper,
    "adr": server_impl.change_doc_response(root, "adr", "not-delivery"),
    "contract": server_impl.change_doc_response(root, "contract", "not-delivery"),
    "core": core,
    "retired": retired,
    "feat_files": sorted(p.name for p in plans.glob("*-feat retired-kind.md")),
}, default=str))
"""


def _decision_fixture(scripts: Path, base: Path) -> dict:
    plant = {
        "old": FIXTURE_CHANGE, "new": DECISION_CHANGE, "admit": DECISION_PLAN,
        "plans": {DECISION_PLAN: _PLAN_TEXT.format(change_id=DECISION_PLAN)},
        "draft": (
            "# <id>-adr — Record decisions\n\nOwner: Engineering\nStatus: accepted\nLast verified: 2026-12-23\n"
            "\n## Context\nReaders need the rationale for each decision.\n"
            "\n## Decision\nPublish new decisions as ADRs.\n"
            "\n## Consequences\nExisting specs keep their IDs.\n"
            "\n## Alternatives Considered\nRenaming old specs would break references.\n"
        ),
    }
    return _run_in(scripts, _LINT_DRIVER, str(DOCS_LINT_FIXTURE), str(base / "repo"), json.dumps(plant))


def _check_decision_history(case: unittest.TestCase, out: dict) -> None:
    case.assertEqual(out["lint_rc"], 0, out["lint_out"])
    case.assertIn("docs-lint: ok", out["lint_out"])
    case.assertTrue(out["event_exempt"])
    case.assertEqual(out["event_reasons"], [])
    case.assertEqual(out["reference"], [DECISION_CHANGE])
    history = out["history"]
    roots = SHIPPED_DEFAULTS["record_paths"]
    case.assertEqual(history[DECISION_CHANGE], f"{roots['WAVES_ROOT']}/change-2026-03/{DECISION_CHANGE}.md")
    case.assertEqual(history[DECISION_PLAN], f"{roots['PLANS_ROOT']}/{DECISION_PLAN}.md")
    case.assertEqual(history["admission"]["status"], "ok", history["admission"])
    case.assertTrue(history["moved"])
    case.assertTrue(history["recorded"])
    adr = history["adr"]
    case.assertEqual(adr["status"], "ok", adr)
    case.assertTrue(adr["data"]["created"])
    identity = adr["data"]["id"]
    case.assertRegex(identity, r"^[0-9a-z]{5,6}-adr$")
    case.assertEqual(adr["data"]["path"], f"docs/architecture/decisions/{identity} record-decisions.md")
    case.assertTrue(history["page"].startswith(f"# {identity} — Record decisions\n"))
    case.assertIn(adr["data"]["link"], history["index"])
    case.assertTrue(history["unchanged"])


class DefaultGrammarTests(unittest.TestCase):
    """AC-1: with ``EXTRA_CHANGE_KINDS = ()`` the grammar is byte-for-byte today's."""

    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        scripts = _scratch_scripts(Path(cls._tmp.name), [])
        cls.out = _run_in(scripts, r"""
import argparse, json, re, sys
from pathlib import Path
scripts = Path(sys.argv[1])
sys.path.insert(0, str(scripts))
import vocabulary_profile as v
from wave_lint_lib import constants as c
import lifecycle_id
frozen = re.compile(rf"^{v.MEMBER_ID_LABEL_RE}:\s+`({c.LIFECYCLE_PREFIX_PATTERN}-(?:bug|feat|enh|change|doc|debt|ref|task|maint|ops) {c.SLUG_PATTERN})`$", re.MULTILINE)
corpus = [f"{v.MEMBER_ID_LABEL}: `{body}`" for body in (
    "1abcd-feat a", "1abcd-bug x-y", "00000-change z", "1abcde-ops 9", "1abcd-ref r", "1abcd-task t",
    "1abcd-maint m", "1abcd-debt d", "1abcd-doc d", "1abcd-enh e",
    "1abcd-decision a", "1abcd-feature a", "1abcd-Feat a", "1abcd-feat A", "1abcd-feat", "1abc-feat a",
    "1abcd-contract a", "1abcd-wave a", "1abcd-mem a", "1abcd-sec a", "1abcd-adr a", "1abcd-feat  a", "1abcd--feat a",
    "1abcd-featx a", "1abcd-xfeat a", "1abcd-feat a b", "1abcd-feat a-", "1abcd-feat\ta",
)] + ["Change ID: `1abcd-feat a`", "Item ID: `1abcd-feat a`", f"{v.MEMBER_ID_LABEL}:  `1abcd-feat a`"]
def accepts(pattern):
    return [bool(pattern.match(line)) for line in corpus]
choices = []
for kind in list(v.CORE_CHANGE_KINDS) + ["wave", "arc", "contract", "adr", "decision"]:
    try:
        lifecycle_id.parse_args(["--kind", kind, "--slug", "s"])
        choices.append(kind)
    except SystemExit:
        pass
from wf_server import server_impl
print(json.dumps({
    "core": list(v.CORE_CHANGE_KINDS), "extra": list(v.EXTRA_CHANGE_KINDS), "kinds": list(v.CHANGE_KINDS),
    "kind_re": v.CHANGE_KIND_RE, "kind_pattern": c.CHANGE_KIND_PATTERN,
    "valid": sorted(server_impl.VALID_CHANGE_KINDS), "valid_type": type(server_impl.VALID_CHANGE_KINDS).__name__,
    "cli_choices": list(lifecycle_id.KIND_CHOICES), "cli_accepts": choices,
    "retired": list(v.RETIRED_CHANGE_KINDS), "mintable": list(v.MINTABLE_CHANGE_KINDS),
    "accepts": accepts(c.CHANGE_ID_PATTERN), "frozen_accepts": accepts(frozen),
    "reference_is_id": c.CHANGE_REFERENCE_PATTERN is c.CHANGE_ID_PATTERN,
    "corpus_size": len(corpus),
}))
""")

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def test_core_kinds_are_todays_kinds_and_extra_is_empty(self):
        self.assertEqual(self.out["core"], list(FROZEN_KINDS))
        self.assertEqual(self.out["extra"], [])
        self.assertEqual(self.out["kinds"], list(FROZEN_KINDS))

    def test_consumers_equal_todays_sets(self):
        self.assertEqual(self.out["kind_pattern"], FROZEN_KIND_PATTERN)
        self.assertEqual(self.out["kind_re"], FROZEN_KIND_PATTERN)
        self.assertEqual(self.out["valid"], sorted(FROZEN_KINDS))
        self.assertEqual(self.out["valid_type"], "frozenset")
        self.assertEqual(self.out["cli_choices"], list(FROZEN_KINDS) + ["wave", "arc", "contract", "adr"])
        self.assertEqual(self.out["cli_accepts"], list(FROZEN_KINDS) + ["wave", "arc", "contract", "adr"])

    def test_the_retired_kinds_are_frozen_and_stay_in_the_grammar(self):
        self.assertEqual(self.out["retired"], list(FROZEN_RETIRED))
        self.assertEqual(self.out["mintable"], [k for k in FROZEN_KINDS if k not in FROZEN_RETIRED])
        for kind in FROZEN_RETIRED:
            self.assertIn(kind, self.out["kinds"])
            self.assertIn(kind, self.out["valid"])

    def test_change_id_pattern_matches_the_frozen_pattern_on_a_fixed_corpus(self):
        self.assertEqual(self.out["accepts"], self.out["frozen_accepts"])
        self.assertGreaterEqual(sum(self.out["frozen_accepts"]), 10)
        self.assertGreaterEqual(self.out["frozen_accepts"].count(False), 15)
        self.assertGreaterEqual(self.out["corpus_size"], 30)
        self.assertTrue(self.out["reference_is_id"])


class ExtraKindValidationTests(unittest.TestCase):
    """AC-2: a bad ``EXTRA_CHANGE_KINDS`` fails closed at import."""

    BAD = {
        "non-tuple": (["decision"], "must be a tuple"),
        "non-string": ((5,), "must be a string"),
        "uppercase": (("Decision",), "must match"),
        "hyphenated": (("my-kind",), "must match"),
        "spaced": (("my kind",), "must match"),
        "one character": (("d",), "must match"),
        "seventeen characters": (("a" * 17,), "must match"),
        "core kind": (("feat",), "is a core change kind"),
        "duplicate": (("decision", "decision"), "is declared twice"),
        "wave": (("wave",), "is reserved"),
        "mem": (("mem",), "is reserved"),
        "sec": (("sec",), "is reserved"),
        "adr": (("adr",), "is reserved"),
        "contract": (("contract",), "is reserved"),
        "jrnl": (("jrnl",), "is reserved"),
        "trailing newline": (("decision\n",), "must match"),
    }

    def test_valid_declarations_pass(self):
        for value in ((), ("decision",), ("ab",), ("a" * 16,), ("decision", "spike2")):
            with self.subTest(value=value), mock.patch.multiple(
                vocabulary_profile, EXTRA_CHANGE_KINDS=value, EXTRA_RETIRED_CHANGE_KINDS={},
            ):
                self.assertEqual(vocabulary_profile.validation_errors(), [])

    def test_each_bad_declaration_is_refused_naming_the_constant(self):
        for label, (value, needle) in self.BAD.items():
            with self.subTest(case=label), mock.patch.multiple(
                vocabulary_profile, EXTRA_CHANGE_KINDS=value, EXTRA_RETIRED_CHANGE_KINDS={},
            ):
                errors = vocabulary_profile.validation_errors()
                self.assertTrue(errors, label)
                self.assertTrue(all("EXTRA_CHANGE_KINDS" in e for e in errors), errors)
                self.assertTrue(any(needle in e for e in errors), errors)

    def test_the_archive_profile_ignores_change_kinds(self):
        archive = {name: getattr(vocabulary_profile, name) for name in vocabulary_profile.FIELD_NAMES}
        self.assertEqual(vocabulary_profile.validation_errors(archive), [])
        self.assertIn("unknown field(s): EXTRA_CHANGE_KINDS",
                      vocabulary_profile.validation_errors({**archive, "EXTRA_CHANGE_KINDS": ()}))

    def test_importing_a_bad_declaration_raises(self):
        source = (SCRIPTS_DIR / "vocabulary_profile.py").read_text(encoding="utf-8")
        pattern = re.compile(r"^EXTRA_CHANGE_KINDS(?:[ \t]*:[^=\n]*)?[ \t]*=[ \t]*[^\n]*$", re.MULTILINE)
        self.assertEqual(len(pattern.findall(source)), 1, "EXTRA_CHANGE_KINDS is assigned on one line")
        for label, (value, needle) in self.BAD.items():
            with self.subTest(case=label), tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "vocabulary_profile_copy.py"
                # A function replacement: a string replacement would turn a repr's
                # backslash-n escape into a real newline.
                assignment = f"EXTRA_CHANGE_KINDS = {value!r}"
                path.write_text(pattern.sub(lambda _m: assignment, source), encoding="utf-8")
                spec = importlib.util.spec_from_file_location("vocabulary_profile_copy", path)
                module = importlib.util.module_from_spec(spec)
                with self.assertRaises(Exception) as raised:
                    spec.loader.exec_module(module)
                self.assertEqual(type(raised.exception).__name__, "VocabularyProfileInvalid")
                self.assertIn("EXTRA_CHANGE_KINDS", str(raised.exception))
                self.assertIn(needle, str(raised.exception))


class DeclaredKindTests(unittest.TestCase):
    """AC-3: a declared kind works end to end in a scratch tree."""

    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        base = Path(cls._tmp.name)
        scripts = _scratch_scripts(base, EXTRAS)
        cls.out = _decision_fixture(scripts, base)

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def test_kinds_include_the_declared_kind(self):
        self.assertEqual(self.out["kinds"], list(FROZEN_KINDS) + EXTRAS)

    def test_active_history_resolves_lints_and_admits_alongside_adr_publication(self):
        _check_decision_history(self, self.out)

    def test_the_cli_mints_an_id_of_the_declared_kind(self):
        self.assertEqual(self.out["mint_rc"], 0, self.out["mint_err"])
        self.assertRegex(self.out["mint_out"], r"^[0-9a-z]{5,6}-decision minted$")

    def test_change_doc_response_creates_the_doc_with_the_wf_new_envelope(self):
        created = self.out["created"]
        self.assertEqual(created["status"], "ok", created)
        self.assertTrue({"change_id", "created", "exists", "kind", "mode", "path", "slug"} <= set(created["data"]))
        self.assertEqual(created["data"]["kind"], "decision")
        self.assertTrue(created["data"]["change_id"].endswith("-decision made-here"))
        self.assertTrue(created["data"]["created"])
        self.assertTrue(self.out["created_exists"])
        self.assertEqual(self.out["core"]["status"], "ok")
        self.assertEqual(self.out["core"]["data"]["kind"], "enh")
        self.assertEqual(sorted(self.out["core"]["data"]), sorted(created["data"]))

    def test_change_doc_response_refuses_the_retired_core_kind(self):
        retired = self.out["retired"]
        self.assertEqual(retired["status"], "error", retired)
        self.assertEqual([d["code"] for d in retired["diagnostics"]], ["change_kind_retired"])
        self.assertEqual(self.out["feat_files"], [])

    def test_other_kinds_are_refused_with_invalid_arguments(self):
        for label in ("refused", "upper", "adr", "contract"):
            with self.subTest(case=label):
                result = self.out[label]
                self.assertEqual(result["status"], "error")
                self.assertEqual([d["code"] for d in result["diagnostics"]], ["invalid_arguments"])


class ExistingFeatIdsTests(unittest.TestCase):
    """Wave 1zli8 AC-3: a plan, spec and wave record using ``-feat`` lint
    clean under the default grammar, although ``feat`` is retired for new docs."""

    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        base = Path(cls._tmp.name)
        scripts = _scratch_scripts(base, [])
        plant = {"old": FIXTURE_CHANGE, "new": FEAT_CHANGE,
                 "plans": {FEAT_PLAN: _PLAN_TEXT.format(change_id=FEAT_PLAN)}}
        cls.out = _run_in(scripts, _LINT_DRIVER, str(DOCS_LINT_FIXTURE), str(base / "repo"), json.dumps(plant))

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def test_the_feat_plan_change_doc_and_wave_record_lint_clean(self):
        self.assertEqual(self.out["lint_rc"], 0, self.out["lint_out"])
        self.assertIn("docs-lint: ok", self.out["lint_out"])
        self.assertEqual(self.out["reference"], [FEAT_CHANGE])
        self.assertTrue(self.out["event_exempt"])


_RETIRED_DRIVER = r"""
import contextlib, io, json, os, sys
from pathlib import Path
from unittest import mock
scripts, root = Path(sys.argv[1]), Path(sys.argv[2])
(root / "docs").mkdir(parents=True)
(root / "docs" / "workflow-config.json").write_text("{}", encoding="utf-8")
os.environ["PROJECT_ROOT"] = str(root)
sys.path.insert(0, str(scripts))
import lifecycle_lock
import vocabulary_profile as vocab
from wf_server import server_impl as server

# The server loads its own lifecycle module. Call the original entry points
# directly so each spy counts only calls downstream of the boundary under test.
ids = server._lifecycle_module()
build, allocate = ids.build_id, ids.next_available_prefix

def snapshot():
    return {
        "slot": (ids._last_assigned_prefix, ids._last_assigned_policy),
        "tree": {p.relative_to(root): p.read_bytes() if p.is_file() else None for p in root.rglob("*")},
    }

def cli(kind, *flags):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = ids.main(["--kind", kind, "--slug", "probe", *flags])
    return rc, out.getvalue().strip(), err.getvalue()

effects = {}
def probe(label, fn, *args, **kwargs):
    before = snapshot()
    for spy in spies.values():
        spy.reset_mock()
    try:
        result = fn(*args, **kwargs)
    except ValueError as exc:
        result = str(exc)
    effects[label] = [name for name, spy in spies.items() if spy.called]
    effects[label].extend(name for name, value in snapshot().items() if value != before[name])
    return result

direct, structured = {}, {}
with contextlib.ExitStack() as stack:
    spies = {}
    for module, name in [
        (ids, "build_id"), (ids, "next_available_prefix"), (ids, "build_prefix"),
        (ids, "_existing_prefixes"), (lifecycle_lock, "lifecycle_mutation_lock"),
        (server, "_plan_change_doc_path"), (server, "_trigger_background_index_refresh_for_paths"),
    ]:
        spies[name] = stack.enter_context(mock.patch.object(module, name, wraps=getattr(module, name)))

    mint = probe("cli", cli, "decision")
    legacy = probe("cli legacy", cli, "decision", "--legacy")
    for commit in (True, False):
        key = f"next_available_prefix commit={commit}"
        direct[key] = probe(key, allocate, repo_root=root, kind="decision", slug="probe", commit=commit)
        for old in (False, True):
            key = f"build_id commit={commit} legacy={old}"
            direct[key] = probe(key, build, "decision", "probe", legacy=old, commit=commit, repo_root=root)
    for mode in ("dry_run", "create", "apply"):
        key = "change_create " + mode
        direct[key] = probe(key, server.change_create, root, "decision", "probe", mode=mode)
        key = "_change_create_response " + mode
        structured[key] = probe(key, server._change_create_response, root, "decision", "probe", mode=mode)
    for kind, explicit in [
        ("decision", None), ("decision", "00000-decision probe"),
        ("decision", "00000-enh probe"), ("enh", "00000-decision probe"),
    ]:
        key = f"new_change {kind} id={explicit}"
        direct[key] = probe(key, server.new_change, root, kind, "probe", change_id=explicit)
    structured["extension"] = probe("extension", server.change_doc_response, root, "decision", "probe")
    unknown = [
        probe("unknown extension", server.change_doc_response, root, "decison", "probe"),
        probe("unknown preview", server._change_create_response, root, "decison", "probe"),
    ]
    active = probe("active", server.change_create, root, "spike", "probe")
    control = effects.pop("active")

import server as runner
tools = runner.build_server(root)._tool_manager._tools
print(json.dumps({
    "retired": vocab.RETIRED_CHANGE_KINDS, "tuple": isinstance(vocab.RETIRED_CHANGE_KINDS, tuple),
    "mintable": vocab.MINTABLE_CHANGE_KINDS, "message": vocab.retired_kind_message("decision"),
    "mint": mint, "legacy": legacy, "direct": direct, "structured": structured, "unknown": unknown,
    "effects": effects, "control": control, "active": active,
    "active_exists": (root / active["path"]).is_file(), "active_cli": cli("spike"),
    "feature": tools["wf_new_feature"].fn(slug="via-tool"),
    "bug": tools["wf_new_bug"].fn(slug="via-tool"),
}, default=str))
"""


class RetiredKindsSingleSourceTests(unittest.TestCase):
    """Wave 26sw7. Retirement changes creation policy while preserving history."""

    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls._tmp.cleanup)
        base = Path(cls._tmp.name)
        scripts = _scratch_scripts(base, EXTRAS, retired={"decision": GUIDANCE})
        cls.out = _run_in(scripts, _RETIRED_DRIVER, str(base / "empty"))
        cls.fixture = _decision_fixture(scripts, base)

    def test_retired_history_resolves_lints_and_admits_alongside_adr_publication(self):
        _check_decision_history(self, self.fixture)

    def test_distribution_retirement_preserves_core_policy(self):
        self.assertTrue(self.out["tuple"])
        self.assertEqual(self.out["retired"], ["feat", "decision"])
        self.assertEqual(self.fixture["kinds"], list(FROZEN_KINDS) + EXTRAS)
        self.assertEqual(self.out["mintable"], [k for k in FROZEN_KINDS if k != "feat"] + ["spike"])
        self.assertIn(GUIDANCE, self.out["message"])
        self.assertIn("decision", self.out["message"])
        self.assertNotIn("wf_new_enhancement", self.out["message"])
        self.assertEqual(self.out["feature"]["diagnostics"][0]["code"], "change_kind_retired")
        self.assertEqual(self.out["bug"]["status"], "ok")

    def test_cli_refuses_retired_mint_and_legacy_with_the_profile_remedy(self):
        for rc, stdout, stderr in (self.out["mint"], self.out["legacy"],
                                   (self.fixture["mint_rc"], self.fixture["mint_out"], self.fixture["mint_err"])):
            self.assertEqual(rc, 2, stderr)
            self.assertEqual(stdout, "")
            self.assertIn(self.out["message"], stderr)

    def test_direct_helpers_refuse_retired_kinds_and_explicit_ids(self):
        for label, result in self.out["direct"].items():
            with self.subTest(surface=label):
                self.assertEqual(result, self.out["message"])

    def test_structured_refusals_distinguish_retired_from_unknown(self):
        for label, result in self.out["structured"].items():
            with self.subTest(surface=label):
                self.assertEqual(result["status"], "error", result)
                diagnostic, = result["diagnostics"]
                self.assertEqual(diagnostic["code"], "change_kind_retired")
                self.assertEqual(diagnostic["message"], self.out["message"])
                self.assertNotIn("wf_new_enhancement", json.dumps(result))
        for result in self.out["unknown"]:
            self.assertEqual(result["status"], "error", result)
            self.assertEqual([d["code"] for d in result["diagnostics"]], ["invalid_arguments"])

    def test_refusal_precedes_allocation_and_leaves_no_slot_files_or_locks(self):
        for label, effects in self.out["effects"].items():
            with self.subTest(surface=label):
                self.assertEqual(effects, [])

    def test_active_extra_still_mints_and_exercises_the_spies(self):
        self.assertTrue(self.out["active"]["created"])
        self.assertTrue(self.out["active"]["id"].endswith("-spike probe"))
        self.assertTrue(self.out["active_exists"])
        for effect in ("build_id", "next_available_prefix", "_plan_change_doc_path", "slot", "tree"):
            self.assertIn(effect, self.out["control"])
        rc, out, err = self.out["active_cli"]
        self.assertEqual(rc, 0, err)
        self.assertRegex(out, r"^[0-9a-z]{5,6}-spike probe$")


class UndeclaredKindTests(unittest.TestCase):
    """AC-4: an undeclared kind lints by name; other malformed ids keep today's messages."""

    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        base = Path(cls._tmp.name)
        scripts = _scratch_scripts(base, [])
        plant = {"old": FIXTURE_CHANGE, "new": DECISION_CHANGE, "plans": {
            DECISION_PLAN: _PLAN_TEXT.format(change_id=DECISION_PLAN),
            "not-an-id": _PLAN_TEXT.format(change_id="not an id"),
        }}
        cls.out = _run_in(scripts, _LINT_DRIVER, str(DOCS_LINT_FIXTURE), str(base / "repo"), json.dumps(plant))
        # A wave record whose malformed member id is not change-id shaped.
        malformed = {"old": FIXTURE_CHANGE, "new": "00059-Enh Fixture", "plans": {}}
        cls.malformed = _run_in(scripts, _LINT_DRIVER, str(DOCS_LINT_FIXTURE), str(base / "malformed"),
                                json.dumps(malformed))
        # An uppercase kind with a valid slug is not change-id shaped either.
        upper = {"old": FIXTURE_CHANGE, "new": "00059-Feat fixture", "plans": {}}
        cls.upper = _run_in(scripts, _LINT_DRIVER, str(DOCS_LINT_FIXTURE), str(base / "upper"),
                            json.dumps(upper))

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def test_the_change_doc_plan_and_wave_record_name_the_undeclared_kind(self):
        out = self.out["lint_out"]
        self.assertNotEqual(self.out["lint_rc"], 0)
        self.assertFalse(self.out["event_exempt"])
        self.assertIn("secret", self.out["event_reasons"])
        self.assertEqual(self.out["reference"], [])
        lines = [line for line in out.splitlines() if "uses undeclared change kind 'decision'" in line]
        self.assertTrue(any(f"plans/{DECISION_PLAN}.md" in line for line in lines), out)
        # The scratch tree is on the shipped vocabulary whatever the run profile.
        record = SHIPPED_DEFAULTS["vocabulary_profile"]["RECORD_FILENAME"]
        self.assertTrue(any(f"change-2026-03/{record}:" in line for line in lines), out)
        self.assertTrue(any(f"{DECISION_CHANGE}.md" in line for line in lines), out)
        for line in lines:
            self.assertIn("vocabulary_profile.EXTRA_CHANGE_KINDS", line)
            self.assertIn(", ".join(FROZEN_KINDS), line)

    def test_the_misleading_messages_are_gone_for_those_lines(self):
        out = self.out["lint_out"]
        self.assertNotIn(f"unstable Spec ID `{DECISION_CHANGE}`", out)
        self.assertFalse([line for line in out.splitlines()
                          if f"plans/{DECISION_PLAN}.md" in line and "is missing a" in line], out)

    def test_a_malformed_id_that_is_not_change_shaped_keeps_todays_message(self):
        out = self.out["lint_out"]
        self.assertTrue([line for line in out.splitlines()
                         if "plans/not-an-id.md" in line and "plan is missing a `Spec ID:`" in line], out)
        malformed = self.malformed["lint_out"]
        # Wave 1zxo0 (1zxns): the line number and reason class, never the value.
        self.assertRegex(malformed, r"unstable Spec ID on line \d+ \(shape\)")
        self.assertNotIn("unstable Spec ID `00059-Enh Fixture`", malformed)
        self.assertNotIn("undeclared change kind", malformed)
        upper = self.upper["lint_out"]
        self.assertRegex(upper, r"unstable Spec ID on line \d+ \(shape\)")
        self.assertNotIn("00059-Feat fixture`", upper.split("unstable", 1)[-1].split("\n", 1)[0])
        self.assertNotIn("undeclared change kind", upper)

    def test_change_doc_response_refuses_the_undeclared_kind(self):
        refused = self.out["created"]
        self.assertEqual(refused["status"], "error")
        self.assertEqual([d["code"] for d in refused["diagnostics"]], ["invalid_arguments"])
        self.assertEqual(self.out["core"]["status"], "ok")


class LoadedProfileDecisionKindTests(unittest.TestCase):
    """Requirement 7: under the loaded profile (``--profile second`` declares
    ``decision``) a planted ``decision`` spec lints clean; under a
    profile that does not declare it, it lints by name."""

    def test_planted_decision_change_doc_under_the_loaded_profile(self):
        import record_paths
        root = Path(tempfile.mkdtemp(prefix="wave-change-kinds-"))
        root.rmdir()
        try:
            localized_docs_lint_fixture(root)
            for rel in docs_lint_tests._FIXTURE_RECORD_REFERENCE_DOCS:
                doc = root / rel
                doc.write_text(docs_lint_tests._v(doc.read_text(encoding="utf-8")), encoding="utf-8")
            waves_dir = root / Path(record_paths.WAVES_ROOT)
            _plant(root, old=FIXTURE_CHANGE, new=DECISION_CHANGE, plan_id=None, waves_dir=waves_dir)
            planted = list(waves_dir.rglob(f"{DECISION_CHANGE}.md"))
            env = os.environ.copy()
            env["PROJECT_ROOT"] = str(root)
            env["PYTHONPATH"] = str(SCRIPTS_DIR) + os.pathsep + env.get("PYTHONPATH", "")
            result = subprocess.run([sys.executable, "-B", str(SCRIPTS_DIR / "docs_lint.py")],
                                    cwd=str(root), env=env, text=True, capture_output=True, timeout=300)
        finally:
            shutil.rmtree(root, ignore_errors=True)
        self.assertEqual(len(planted), 1)
        if "decision" in vocabulary_profile.CHANGE_KINDS:
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("docs-lint: ok", result.stdout)
        else:
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("uses undeclared change kind 'decision'", result.stdout + result.stderr)


# --- Census (AC-5) ------------------------------------------------------------

_CORE = frozenset(FROZEN_KINDS)
_ALTERNATION = re.compile(r"\b(?:" + "|".join(FROZEN_KINDS) + r")\|(?:" + "|".join(FROZEN_KINDS) + r")\b")
_JS_QUOTED = re.compile(r"""["'](""" + "|".join(FROZEN_KINDS) + r""")["']""")
# The one source of kinds; the per-kind wf_new_<kind> registrations name a
# single kind each and are not collections, so they never match.
CENSUS_ALLOWED = {"vocabulary_profile.py"}


def kind_list_sites(paths: "list[Path]", base: Path) -> "list[str]":
    """``path:line`` of every kind literal list (three or more core kinds as
    string elements of one tuple, list or set) or kind alternation in a
    string, in ``.py`` and ``.js`` files."""
    sites: list[str] = []
    for path in paths:
        rel = path.relative_to(base).as_posix()
        text = path.read_text(encoding="utf-8")
        if path.suffix == ".py":
            for node in ast.walk(ast.parse(text)):
                if isinstance(node, (ast.Tuple, ast.List, ast.Set)):
                    kinds = {e.value for e in node.elts if isinstance(e, ast.Constant) and e.value in _CORE}
                    if len(kinds) >= 3:
                        sites.append(f"{rel}:{node.lineno}")
                elif isinstance(node, ast.Constant) and isinstance(node.value, str) and _ALTERNATION.search(node.value):
                    sites.append(f"{rel}:{node.lineno}")
        else:
            for match in _ALTERNATION.finditer(text):
                sites.append(f"{rel}:{text.count(chr(10), 0, match.start()) + 1}")
            hits = [(m.start(), m.group(1)) for m in _JS_QUOTED.finditer(text)]
            for i, (start, _kind) in enumerate(hits):
                window = {k for s, k in hits[i:] if s - start <= 200}
                if len(window) >= 3:
                    sites.append(f"{rel}:{text.count(chr(10), 0, start) + 1}")
                    break
    return sorted(set(sites))


def census_paths() -> "list[Path]":
    framework = SCRIPTS_DIR.parent
    scripts = [p for p in sorted(SCRIPTS_DIR.rglob("*.py"))
               if "tests" not in p.relative_to(SCRIPTS_DIR).parts
               and "__pycache__" not in p.parts and "benchmarks" not in p.relative_to(SCRIPTS_DIR).parts]
    dashboard = sorted((framework / "dashboard").glob("*.js"))
    return scripts + dashboard


class KindCensusTests(unittest.TestCase):
    """AC-5: one source of kinds stays one source."""

    def test_no_kind_list_outside_the_profile(self):
        framework = SCRIPTS_DIR.parent
        sites = kind_list_sites(census_paths(), framework)
        outside = [s for s in sites if s.split(":")[0].removeprefix("scripts/") not in CENSUS_ALLOWED]
        self.assertEqual(outside, [], "derive change kinds from vocabulary_profile.CHANGE_KINDS")
        self.assertTrue([s for s in sites if s.startswith("scripts/vocabulary_profile.py:")],
                        "the census must see the one allowed source, or it scans nothing")

    def test_the_census_scans_scripts_and_dashboard_assets_only(self):
        rels = {p.relative_to(SCRIPTS_DIR.parent).as_posix() for p in census_paths()}
        self.assertIn("scripts/wave_lint_lib/constants.py", rels)
        self.assertIn("scripts/wf_server/server_impl.py", rels)
        self.assertIn("dashboard/dashboard.js", rels)
        self.assertFalse([r for r in rels if r.startswith("scripts/tests/") or r.startswith("seeds/")])

    def test_the_census_detects_each_shape(self):
        samples = {
            "tuple.py": 'KINDS = ("bug", "feat", "enh")\n',
            "nested.py": 'def f():\n    return {"doc", "debt", "ref", "x"}\n',
            "multiline.py": 'K = [\n    "task",\n    "maint",\n    "ops",\n]\n',
            "alternation.py": 'P = r"(?:feat|bug)"\n',
            "array.js": 'const kinds = ["bug", "feat",\n  "enh"];\n',
            "regex.js": "const re = /-(?:feat|enh) /;\n",
        }
        clean = {
            "single.py": '_new("feat", slug)\n_new("bug", slug)\n',
            "prose.py": 'DOC = "Prefer feat, bug, enh, ref or doc first."\n',
            "tokens.py": 'LANES = ("-feat ", "-enh ", "-bug ")\n',
            "split.js": 'a("bug");\n// ' + "x" * 250 + '\nb("feat");\n// ' + "y" * 250 + '\nc("enh");\n',
        }
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            for name, text in {**samples, **clean}.items():
                (base / name).write_text(text, encoding="utf-8")
            found = {s.split(":")[0] for s in kind_list_sites(sorted(base.iterdir()), base)}
        self.assertEqual(found, set(samples))


if __name__ == "__main__":
    unittest.main()
