"""Offline action record and base rates (spec 25m8p): AC-1 to AC-5 and AC-13 to AC-17.

The fixtures under ``fixtures/action_record/`` are synthetic. No line of them comes
from a real transcript: ids are short labels, the repository root is the token
``<ROOT>`` that this module expands, and the wave tool results in
``wave_status.json`` are copies of what the tool handlers returned for a synthetic
wave in a temporary root.

Every expected count below is written from the fixture's design, and the Wilson
bounds from a separate hand computation with z = 1.96, never from the module's
own output.
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import re
import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1]
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import action_record  # noqa: E402
from framework_files import source_path  # noqa: E402

FIXTURES = SCRIPTS / "tests" / "fixtures" / "action_record"
WAVES = json.loads((FIXTURES / "wave_status.json").read_text(encoding="utf-8"))
TEMPLATES = (FIXTURES / "templates.json").read_text(encoding="utf-8")
NOW = "2026-03-20T00:00:00+00:00"
NOW_EPOCH = datetime(2026, 3, 20, tzinfo=timezone.utc).timestamp()
SPEC_PATH = WAVES["ids"]["open_spec_path"]
OTHER_SPEC_PATH = WAVES["ids"]["planned_spec_path"]


def expand(text: str, root: str) -> str:
    """Put the handler results and the repository root into fixture text."""
    for name, envelope in WAVES.items():
        if not isinstance(envelope, dict) or "status" not in envelope:
            continue
        raw = json.dumps(envelope)
        wrapped = json.dumps({"content": [{"type": "text", "text": raw}], "isError": False})
        text = text.replace(json.dumps(f"<WAVE:{name}>"), json.dumps(raw))
        text = text.replace(json.dumps(f"<MCPWAVE:{name}>"), json.dumps(wrapped))
    return text.replace("<ROOT>", root)


def stamp(path: Path, epoch: float = NOW_EPOCH - 3600) -> None:
    os.utime(path, (epoch, epoch))


class Corpus:
    """A temporary repository with a Claude project folder and a Codex sessions folder."""

    def __init__(self, case: unittest.TestCase, *names: str):
        tmp = tempfile.TemporaryDirectory()
        case.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.repo = self.base / "repo"
        self.claude = self.base / "claude"
        self.codex = self.base / "codex"
        for folder in (self.repo / "src", self.repo / "docs", self.claude, self.codex):
            folder.mkdir(parents=True)
        for rel in ("src/app.py", "src/util.py"):
            (self.repo / rel).write_text("x = 1\n", encoding="utf-8")
        for name in names:
            self.add(name)

    def add(self, name: str) -> None:
        for source in sorted((FIXTURES / name).rglob("*")):
            if not source.is_file():
                continue
            rel = source.relative_to(FIXTURES / name)
            target = self.base / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(expand(source.read_text(encoding="utf-8"), str(self.repo)),
                              encoding="utf-8", newline="\n")
            stamp(target)

    def write(self, host: str, name: str, rows: list) -> Path:
        target = (self.claude if host == "claude" else self.codex) / name
        text = "".join(json.dumps(row) + "\n" for row in rows)
        target.write_text(expand(text, str(self.repo)), encoding="utf-8", newline="\n")
        stamp(target)
        return target

    def args(self, *extra: str) -> list:
        return ["action-record", "rates", "--repo-root", str(self.repo), "--claude-root", str(self.claude),
                "--codex-root", str(self.codex), "--now", NOW, *extra]

    def rates(self, *extra: str) -> dict:
        """Run ``wf action-record rates`` through the dispatcher and return its report."""
        spec = importlib.util.spec_from_file_location("wf_cli_for_action_record", SCRIPTS / "wf_cli.py")
        wf_cli = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(wf_cli)
        argv = list(sys.argv)
        out = io.StringIO()
        try:
            # Never activate the tool venv in the test process (as test_wf_cli.py does).
            with patch.object(wf_cli.venv_bootstrap, "activate_tool_venv"), contextlib.redirect_stdout(out), \
                    contextlib.redirect_stderr(io.StringIO()):
                code = wf_cli.main(self.args(*extra))
        finally:
            sys.argv = argv  # ``wf_cli._dispatch`` replaces it
        if code != 0:
            raise AssertionError(f"wf action-record exited with {code}")
        self.output = out.getvalue()
        return json.loads(self.output)

    def records(self) -> list:
        folder = self.repo / action_record.CACHE_REL
        return [json.loads(path.read_text(encoding="utf-8")) for path in sorted(folder.glob("record-*.json"))]


def facts(record: dict, kind: str) -> list:
    return [fact for fact in record["facts"] if fact["kind"] == kind]


def pick(record: dict, kind: str, *keys: str) -> list:
    return [tuple(fact.get(key) for key in keys) for fact in facts(record, kind)]


def row(rate: dict) -> tuple:
    return rate["count"], rate["denominator"]


def full(rate: dict) -> tuple:
    return (rate["count"], rate["denominator"], rate["threads"], rate["share"], rate["wilson_low"],
            rate["wilson_high"], rate["status"])


class FactsTests(unittest.TestCase):
    """AC-1, AC-2, AC-3, AC-5 and AC-17 on the ``facts`` corpus."""

    @classmethod
    def setUpClass(cls):
        cls.holder = unittest.TestCase()
        cls.corpus = Corpus(cls.holder, "facts")
        cls.report = cls.corpus.rates()
        cls.output = cls.corpus.output
        cls.stored = cls.corpus.records()
        cls.by = {}
        for record in cls.stored:
            cls.by.setdefault((record["host"], record["role"]), []).append(record)

    @classmethod
    def tearDownClass(cls):
        cls.holder.doCleanups()

    def test_claude_reads_edits_tests_and_request_files(self):
        """AC-1 on Claude Code: every coverage state, every result state, each ``full`` form."""
        (main,) = self.by[("claude", "main")]
        self.assertEqual(pick(main, "read", "path", "coverage", "lines", "form"), [
            ("src/app.py", "full", None, "read"),
            ("src/util.py", "partial", [1, 5], "read"),
            ("src/util.py", "full", [6, 20], "read"),            # the ranges now cover line 1 to 20
            ("src/big.py", "unknown", None, "read"),             # the host replaced the result
            ("src/app.py", "full", None, "code_read"),
            ("src/part.py", "partial", [10, 20], "code_read"),
            ("src/held.py", "unknown", None, "code_read"),       # persisted output
            ("docs/plans/aaa01-enh sample.md", "full", None, "get_spec"),   # content quotes the notice
            ("docs/plans/aaa02-enh long.md", "partial", [1, 300], "get_spec"),
            (None, "unknown", None, "get_spec"),                 # host-replaced wf_get_spec result
            ("src/app.py", "full", None, "shell"),               # exactly ``cat`` of one path
            ("src/app.py", "unknown", None, "shell"),            # persisted to a file
            ("src/app.py", "unknown", None, "shell"),            # ranged
            ("src/app.py", "unknown", None, "shell"),            # piped
            ("src/app.py", "unknown", None, "shell"),            # ``cat src/app.py 2>/dev/null``
            ("src/app.py", "unknown", None, "shell"),            # ``head -50 src/app.py 2>&1``
            (None, "unknown", None, "shell"),                    # quoted free text
            (None, "unknown", None, "shell"),                    # a bare word that names no file
            (None, "unknown", None, "shell"),                    # a variable path
            (None, "unknown", None, "shell"),                    # a path outside the repository
            ("src/app.py", "unknown", None, "shell"),            # ``cat`` of two files
            ("src/util.py", "unknown", None, "shell"),
        ])
        # The heredoc writes, the heredoc print and the here-strings are no reads at all.
        self.assertEqual(pick(main, "edit", "path", "code", "source"), [
            ("src/app.py", True, "edit"),
            ("docs/notes.md", False, "write"),
            ("src/util.py", True, "bash_diff"),
            ("src/old.py", True, "bash_diff"),                   # deletedFiles
            (None, False, "bash_diff"),                          # unavailable
            (None, False, "bash_diff"),                          # non-zero moreFiles
        ])
        self.assertEqual(len(facts(main, "unseen")), 3)         # the redirect and the two heredoc writes
        self.assertEqual(pick(main, "test", "state", "target", "and_chain_last"), [
            ("trusted", "tests.test_app", False),
            ("trusted", "tests.test_app", False),
            ("trusted", action_record.WITHHELD, False),          # a target outside the repository
            ("masked", None, True),                              # last segment of an ``&&`` chain
            ("masked", None, False),                             # piped
            ("not_finished", None, False),                       # background
            ("unknown", None, False),                            # redirected: the recognizer refuses it
            ("unknown", None, False),                            # env -u NAME
            ("unknown", None, False),                            # time
            ("unknown", None, False),                            # nohup
            ("unknown", None, False),                            # timeout -k 5 60
            ("unknown", None, False),                            # (NAME=value ...)
            ("masked", None, False),                             # inside a loop
            ("not_finished", None, False),                       # no result in the transcript
        ])
        self.assertEqual(len(facts(main, "mention")), 2)
        self.assertEqual(len(facts(main, "unsplit")), 1)
        # ``src/ghost.py`` in the request is path-shaped and names no file, so it is not kept.
        self.assertEqual(pick(main, "turn", "files"), [(["src/app.py", "src/util.py"],)])
        counts = self.report["counts"]["claude"]
        self.assertEqual(counts["edit_outside_repo"], 1)
        self.assertEqual(counts["request_path_outside_repo"], 1)
        self.assertEqual(counts["main.mention"], 2)
        self.assertEqual(counts["main.unsplit"], 1)
        self.assertEqual(counts["shell_read_path_not_stored"], 3)
        self.assertEqual(counts["shell_read_outside_repo"], 1)
        self.assertEqual(counts["read_outside_repo"], 1)          # the Read call outside the repository

    def test_codex_reads_edits_tests_and_request_files(self):
        """AC-1 on Codex: both patch header newline forms, an absolute patch path, a mention-only cell."""
        (main,) = self.by[("codex", "main")]
        self.assertEqual(pick(main, "read", "path", "coverage", "lines", "form"), [
            ("src/app.py", "full", None, "shell"),
            ("src/app.py", "unknown", None, "shell"),            # truncated output
            ("src/util.py", "unknown", None, "shell"),           # ranged
            ("src/app.py", "full", None, "code_read"),
            ("src/part.py", "partial", [10, 20], "code_read"),
            (None, "unknown", None, "code_read"),                # the cell printed no envelope
            ("docs/plans/aaa01-enh sample.md", "full", None, "get_spec"),
            (None, "unknown", None, "get_spec"),                 # host-replaced wf_get_spec result
            ("src/app.py", "unknown", None, "shell"),            # ``cat src/app.py 2>/dev/null``
            (None, "unknown", None, "shell"),                    # a variable path; the here-string is no read
        ])
        self.assertEqual(self.report["counts"]["codex"]["shell_read_path_not_stored"], 1)
        self.assertEqual(pick(main, "edit", "path", "code", "source"), [
            ("src/app.py", True, "patch"),                       # header ends in a real newline
            ("src/new.py", True, "patch"),                       # escaped newline, absolute path in the repo
        ])
        self.assertEqual(len(facts(main, "unseen")), 1)
        self.assertEqual(pick(main, "test", "state", "target", "and_chain_last"), [
            ("trusted", "tests.test_app", False),
            ("masked", None, True),
            ("not_finished", None, False),                       # still running in a session
            ("unknown", None, False),                            # not a single command call
            ("masked", None, False),                             # timeout, piped
            ("trusted", "tests.test_b", False),                  # function_call with a native exit line
            ("not_finished", None, False),                       # no output record
        ])
        self.assertEqual(len(facts(main, "mention")), 1)
        self.assertEqual(pick(main, "turn", "files"), [(["src/app.py"],), ([],)])
        self.assertEqual(self.report["counts"]["codex"]["patch_path_outside_repo"], 1)

    def test_subagents_link_to_their_parent_and_rates_split_their_edits(self):
        """AC-2: a subagent and one nested below a subfolder of ``subagents/``."""
        (main,) = self.by[("claude", "main")]
        children = self.by[("claude", "subagent")]
        self.assertEqual(len(children), 2)
        self.assertEqual([child["parent"] for child in children], [main["ordinal"]] * 2)
        self.assertEqual([child["model"] for child in children], ["claude-test-1"] * 2)
        self.assertEqual(sorted(pick(child, "edit", "path")[0][0] for child in children),
                         ["src/sub1.py", "src/sub2.py"])
        rates = self.report["rates"]["claude"]
        self.assertEqual(row(rates["main"]["r1_turn_any"]), (0, 1))
        self.assertEqual(row(rates["subagent"]["r1_turn_any"]), (1, 2))   # one subagent ran no test
        self.assertEqual(row(rates["pooled"]["r1_turn_any"]), (1, 3))
        self.assertEqual(row(rates["delegated_share"]), (2, 5))           # 2 of 5 code edits
        self.assertEqual(self.report["threads"]["claude"]["found"], 3)
        self.assertEqual(self.report["threads"]["claude"]["read"], 3)

    def test_no_marker_and_no_absolute_path_is_stored_or_reported(self):
        """AC-3: markers sit in a command, file content, hunks, request text, an out-of-repo path,
        a test target, a session id and a Codex account field. Markers also sit in the text of
        read-shaped shell commands on both hosts (a here-string, a heredoc marker and body, quoted
        free text, a bare word, a variable, a command substitution) and in out-of-repo read paths.
        Markers also sit in Codex patch headers (a template placeholder, free text with a
        token-shaped string, a plain name that names no file) and in headers that a shell command
        only quotes (an ``echo`` in a code cell, a ``grep`` in an ``exec_command`` call)."""
        sources = "".join(path.read_text(encoding="utf-8") for path in sorted(self.corpus.base.rglob("*.jsonl")))
        for marker in ("MARKER_COMMAND", "MARKER_CONTENT", "MARKER_HUNK", "MARKER_REQUEST", "MARKER_OUTPATH",
                       "MARKER_TARGET", "MARKER-SESSION", "MARKER_ACCOUNT", "MARKER_HERESTRING",
                       "MARKER_HEREDOC_WRITE", "MARKER_HEREDOC_BODY", "MARKER_DELIM", "MARKER_QUOTED",
                       "MARKER_BAREWORD", "MARKER_VARIABLE", "MARKER_BEARER", "MARKER_OUTREAD",
                       "MARKER_CODEX_HERESTRING", "MARKER_TEMPLATE", "MARKER_FREE", "ghp_MARKERTOKEN",
                       "MARKER_PLAINNAME", "MARKER_ECHO", "MARKER_GREP"):
            self.assertIn(marker, sources)
        folder = self.corpus.repo / action_record.CACHE_REL
        stored = "".join(path.read_text(encoding="utf-8") for path in sorted(folder.glob("*")))
        self.assertGreater(len(self.stored), 5)
        for text in (stored, self.output):
            self.assertNotIn("MARKER", text)
            self.assertIsNone(re.search(r"[$`{}]", "".join(
                fact.get("path") or "" for record in self.stored for fact in record["facts"])))
            self.assertNotIn(str(self.corpus.base), text)
            self.assertNotIn(self.corpus.base.name, text)
            self.assertIsNone(re.search(r'"(?:/|~|[A-Za-z]:[\\/])', text))
        for record in self.stored:
            self.assertLessEqual(set(record), {"ordinal", "parent", "host", "host_version", "role", "model",
                                               "state", "facts"})
            for fact in record["facts"]:
                self.assertLessEqual(set(fact), set(action_record.STORED_KEYS))

    def test_trusted_state_comes_from_the_shared_recognizer(self):
        """AC-5: replacing the module's ``_operation`` changes the trusted state."""
        counts = self.report["counts"]
        self.assertEqual(counts["claude"]["main.test_trusted"], 3)
        self.assertEqual(counts["codex"]["main.test_trusted"], 2)
        with patch.object(action_record, "_operation", return_value=None):
            stubbed = self.corpus.rates("--no-store")["counts"]
        self.assertNotIn("main.test_trusted", stubbed["claude"])
        self.assertNotIn("main.test_trusted", stubbed["codex"])
        self.assertEqual(stubbed["claude"]["main.test_unknown"], counts["claude"]["main.test_unknown"] + 3)

    def test_forked_rollout_counts_replayed_records_once_in_the_parent(self):
        """AC-17: the replayed edit and test run stay with the parent; the orphan is left out."""
        (parent,) = self.by[("codex", "main")]
        child = next(record for record in self.by[("codex", "subagent")] if record["state"] == "ok")
        orphan = next(record for record in self.by[("codex", "subagent")] if record["state"] != "ok")
        self.assertEqual(child["parent"], parent["ordinal"])
        self.assertEqual(pick(child, "edit", "path"), [("src/child.py",)])
        self.assertEqual(pick(child, "test", "state", "target"), [("trusted", "tests.test_child")])
        self.assertEqual(len(facts(child, "turn")), 1)                 # the replayed task_started adds none
        self.assertEqual(len(facts(parent, "turn")), 2)
        self.assertEqual(orphan["state"], "unknown")
        # The orphan's patch holds three headers whose text is no path to store: each is an edit
        # with no path. The two headers a shell command only quotes are no edits.
        self.assertEqual(pick(orphan, "edit", "path", "code", "source", "reason"), [
            ("src/orphan.py", True, "patch", None),
            (None, True, "patch", "path_not_stored"),            # a template placeholder
            (None, True, "patch", "path_not_stored"),            # free text with a token-shaped string
            (None, True, "patch", "path_not_stored"),            # a plain name that names no file
        ])
        counts = self.report["counts"]["codex"]
        self.assertEqual(counts["edit_path_not_path_shaped"], 1)
        self.assertEqual(counts["edit_path_secret_shaped"], 1)
        self.assertEqual(counts["edit_path_names_no_file"], 1)
        self.assertEqual(counts["patch_header_not_a_patch"], 2)
        self.assertEqual(counts["replayed_records"], 6)
        rates = self.report["rates"]["codex"]
        self.assertEqual(row(rates["delegated_share"]), (1, 3))        # 1 child edit of 3; per-file counting gives 2 of 5
        self.assertEqual(row(rates["pooled"]["groundable_tests"]), (3, 8))   # 7 parent runs and 1 child run
        self.assertEqual(row(rates["subagent"]["r1_turn_any"]), (0, 1))
        self.assertEqual(row(rates["main"]["r1_turn_any"]), (0, 1))
        threads = self.report["threads"]
        self.assertEqual(threads["codex"]["found"], 3)
        self.assertEqual(threads["codex"]["left_out"], {"ancestor_missing": 1})
        self.assertEqual(threads["codex_guardian_review"], 1)

    def test_platform_table_labels_every_cell(self):
        """AC-14: every platform cell reads executed or unverified."""
        for part, cells in self.report["platforms"].items():
            self.assertEqual(set(cells), {"macOS", "Windows", "Linux", "WSL2"}, part)
            self.assertLessEqual(set(cells.values()), {"executed", "unverified"}, part)
            self.assertEqual(cells["Windows"], "unverified")


class RecordingStream:
    """Wraps the stream the module reads from; any read that is not a sized ``readline`` is a violation."""

    def __init__(self, stream, sizes, violations):
        self.stream, self.sizes, self.violations = stream, sizes, violations

    def readline(self, size=-1):
        if size is None or size < 0:
            self.violations.append("unsized readline")
        else:
            self.sizes.append(size)
        return self.stream.readline(size)

    def read(self, size=-1):
        if size is None or size < 0:
            self.violations.append("unsized read")
        else:
            self.sizes.append(size)
        return self.stream.read(size)

    def __iter__(self):
        self.violations.append("iteration")
        return iter(self.stream)

    def fileno(self):
        return self.stream.fileno()

    def close(self):
        self.stream.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.stream.close()


class UnknownShapeTests(unittest.TestCase):
    """AC-4: unknown shapes never raise, each is one unknown fact, and the read stays bounded."""

    CAP = 4096

    def run_broken(self):
        corpus = Corpus(self, "broken")
        head = json.loads((corpus.claude / "broken.jsonl").read_text(encoding="utf-8").splitlines()[0])
        tail = [json.loads(line) for line in
                (corpus.claude / "broken.jsonl").read_text(encoding="utf-8").splitlines()[-2:]]
        long_line = json.dumps({"type": "user", "pad": "x" * (self.CAP * 3)})
        path = corpus.claude / "overlong.jsonl"
        path.write_text("\n".join([json.dumps(head), long_line, *(json.dumps(item) for item in tail)]) + "\n",
                        encoding="utf-8", newline="\n")
        stamp(path)
        # A subagent whose transcript names no model: the model comes from its ``.meta.json``.
        child = corpus.claude / "overlong" / "subagents" / "agent-m.jsonl"
        child.parent.mkdir(parents=True)
        child.write_text(json.dumps(head) + "\n", encoding="utf-8", newline="\n")
        child.with_name("agent-m.meta.json").write_text(json.dumps({"model": "claude-meta-1"}), encoding="utf-8")
        stamp(child)
        outside = corpus.base / "elsewhere.jsonl"
        outside.write_text(json.dumps(head) + "\n", encoding="utf-8")
        linked = True
        try:
            os.symlink(outside, corpus.claude / "linked.jsonl")
        except (OSError, NotImplementedError, AttributeError):
            linked = False
        sizes, violations = [], []
        opener = action_record._open_stream
        with patch.object(action_record, "LINE_CAP", self.CAP), \
                patch.object(action_record, "_open_stream",
                             lambda target: RecordingStream(opener(target), sizes, violations)):
            report = corpus.rates()
        return corpus, report, sizes, violations, linked

    def test_each_unknown_shape_is_counted_and_the_rest_is_read(self):
        corpus, report, sizes, violations, linked = self.run_broken()
        self.assertEqual(report["unknown_records"]["claude"], {"2.1.330": {
            "record_type": 1, "corrupt_line": 1, "overlong_line": 1, "helper:_is_request": 1,
            "helper:_result_text": 1, "helper:_operation": 1}})
        self.assertEqual(report["unknown_records"]["codex"], {"0.174.0": {
            "record_type": 1, "corrupt_line": 1, "helper:_safe_command": 1, "helper:_operation": 1,
            "helper:_exitcode": 1, "helper:_message": 1}})
        # The records after each broken one were still read: one code edit per thread.
        records = corpus.records()
        (child,) = [record for record in records if record["role"] == "subagent" and record["host"] == "claude"]
        self.assertEqual(child["model"], "claude-meta-1")
        records = [record for record in records if record is not child]
        self.assertEqual(sorted(pick(record, "edit", "path")[0][0] for record in records),
                         ["src/after.py"] * 3)
        for record in records:
            unknown = [fact["reason"] for fact in facts(record, "unknown")]
            self.assertEqual(len(unknown), len(set(unknown)), unknown)   # one unknown fact each
        # Codex: task_started, the request, two calls and one output are read; six records are unknown.
        self.assertEqual(report["parse_share"]["codex"]["0.174.0"]["count"], 5)
        self.assertEqual(report["parse_share"]["codex"]["0.174.0"]["denominator"], 11)
        # The read is bounded: every request is a sized readline of at most the cap plus one.
        self.assertEqual(violations, [])
        self.assertTrue(sizes)
        self.assertLessEqual(max(sizes), max(self.CAP, action_record.META_CAP) + 1)
        # The subagent ``.meta.json`` is read once, with a sized read of the cap (mutant R: an unsized
        # read is a violation above). The Codex ``session_meta`` line is a sized readline of the cap plus one.
        self.assertEqual(sizes.count(action_record.META_CAP), 1)
        claude_sizes = [size for size in sizes if size not in (action_record.META_CAP, action_record.META_CAP + 1)]
        self.assertEqual(set(claude_sizes), {self.CAP + 1})
        if linked:
            self.assertEqual(report["threads"]["claude"]["refused"], {"symlink": 1})
        else:
            self.skipTest("this platform cannot create a symlink; the other assertions ran")

    def test_the_bounded_read_check_fails_a_reader_that_loads_whole_lines(self):
        """Negative control for the check above: a known-bad reader is caught."""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "t.jsonl"
            path.write_bytes(b"x" * (self.CAP * 3) + b"\n")
            for bad in (lambda stream: list(stream), lambda stream: stream.readline(),
                        lambda stream: stream.read()):
                sizes, violations = [], []
                with RecordingStream(action_record._open_stream(path), sizes, violations) as stream:
                    bad(stream)
                self.assertTrue(violations)
            sizes, violations = [], []
            with patch.object(action_record, "LINE_CAP", self.CAP), \
                    RecordingStream(action_record._open_stream(path), sizes, violations) as stream:
                self.assertEqual(list(action_record._lines(stream)), [action_record.OVERLONG])
            self.assertEqual(violations, [])
            self.assertEqual(set(sizes), {self.CAP + 1})

    def test_non_regular_file_and_path_outside_the_root_are_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root / "in").mkdir()
            (root / "out.jsonl").write_text("{}\n", encoding="utf-8")
            self.assertEqual(action_record._guarded_open(root / "out.jsonl", root / "in")[1], "outside_root")
            self.assertEqual(action_record._guarded_open(root / "in", root)[1], "not_regular")
            self.assertEqual(action_record._guarded_open(root / "missing.jsonl", root)[1], "unreadable")


class SharedRuleTests(unittest.TestCase):
    def test_claude_exit_status_rule_is_pinned(self):
        """AC-5: the Claude exit-status rule on pinned results. A failed call has ``is_error`` true
        and an explicit ``Exit code N``; a passed one has ``is_error`` false and no exit code;
        anything else gives no status."""
        cases = (
            ({"content": "Exit code 1\nFAILED", "is_error": True}, 1),
            ({"content": "OK", "is_error": False}, 0),
            ({"content": "Exit code 2 was printed", "is_error": False}, None),
            ({"content": "FAILED", "is_error": True}, None),
            ({"content": [{"type": "text", "text": "Exit code 3"}], "is_error": True}, 3),
            ({"content": "OK"}, None),
            ({"is_error": False}, None),
        )
        for result, expected in cases:
            with self.subTest(result=result):
                self.assertEqual(action_record._claude_exit({"type": "tool_result", "tool_use_id": "t", **result}),
                                 expected)

    def test_codex_exec_wrapper_takes_only_a_double_quoted_command(self):
        """Spec 25vw3: the moved Codex exec-wrapper pattern keeps its double-quoted-only
        string form. The wider ``_JS_STRING`` also takes single quotes and backticks, which
        ``json.loads`` cannot decode, so using it here would raise instead of recording nothing."""
        def call(literal):
            return {"type": "custom_tool_call", "name": "exec",
                    "input": "text(await tools.exec_command({cmd: " + literal + "}));"}
        self.assertEqual(action_record._safe_command(call('"git status"')), ("git status", ""))
        for literal in ("'git status'", "`git status`"):
            self.assertIsNotNone(re.fullmatch(action_record._JS_STRING, literal))
            self.assertEqual(action_record._safe_command(call(literal)), ("", ""))

    def test_ordinary_words_do_not_match_the_secret_pattern(self):
        """Spec 25vw3: ported from the deleted reviewer tests; ``_SECRET`` is the record's privacy filter."""
        for text in ("<task-notification> done </task-notification>", "The risk-assessment passed on retry.",
                     "see task-model-guidance and desk-reference-notes"):
            with self.subTest(text=text):
                self.assertIsNone(action_record._SECRET.search(text))

    def test_secret_prefix_after_encoded_bytes_and_terminal_controls(self):
        for separator in ("%3D", "%2f", "\x1b[0m", "\x1b[1;31m", r"\x1b[0m", r"\u001b[1;31m"):
            for prefix in ("sk-", "github_pat_", "ghp_", "AKIA"):
                with self.subTest(separator=separator, prefix=prefix):
                    self.assertIsNotNone(action_record._SECRET.search("key" + separator + prefix + "abcdefgh12345"))

    def test_secret_like_tokens_match_after_a_separator_or_escape(self):
        for text in ("token sk-abcdefgh12345", "use=sk-abcdefgh12345", "ghp_abcdefgh12345", "AKIAABCDEFGH1234",
                     "KEY_sk-abcdefgh12345", "test_ghp_abcdefgh12345", "line one\\nsk-abcdefgh12345",
                     "x\\rsk-abcdefgh12345", "x\\tsk-abcdefgh12345"):
            with self.subTest(text=text):
                self.assertIsNotNone(action_record._SECRET.search(text))

    def test_a_meta_user_record_is_not_a_request(self):
        """Spec 25vw3: a Claude ``isMeta`` user record never opens a turn."""
        record = {"type": "user", "promptId": "p1", "message": {"content": "plain text"}}
        self.assertTrue(action_record._is_request(record, "p1"))
        self.assertFalse(action_record._is_request({**record, "isMeta": True}, "p1"))

    def test_no_hook_renderer_or_server_handler_imports_the_module(self):
        """AC-13.3, as spec 25sxh requirement 6 changes it: an exhaustive search of the framework
        scripts and the rendered hook folders. The honest-account Stop hook may import the module,
        lazily and on its quiet path only; no other hook, renderer or server handler names it, and
        the rendered hook folders still do not name it."""
        allowed = {"action_record.py", "wf_cli.py", "mcp_tool_extensions.py", "honest_account_hook.py"}
        hook = source_path("honest_account_hook.py").read_text(encoding="utf-8")
        # Lazy only: no import of the module at column zero, so loading the hook never loads it.
        self.assertIsNone(re.search(r"^(?:import|from)\s+action_record\b", hook, re.M))
        self.assertIsNone(re.search(r"^import\s[^\n]*\baction_record\b", hook, re.M))
        # The quiet path's import of the module is one indented statement inside ``_quiet_stop``;
        # no other function of the hook imports it.
        imports = list(re.finditer(r"^([ \t]*)(?:import|from)\s+action_record\b", hook, re.M))
        self.assertEqual(len(imports), 1)
        self.assertTrue(imports[0][1], "the hook imports action_record at module level")
        start = hook.index("\ndef _quiet_stop(")
        self.assertTrue(start < imports[0].start() < hook.index("\ndef ", start + 1),
                        "the hook imports action_record outside its quiet path")
        # The module has no top-level import of the hook either (the replay imports it lazily).
        module = source_path("action_record.py").read_text(encoding="utf-8")
        self.assertIsNone(re.search(r"^(?:import|from)\s+honest_account_hook\b", module, re.M))
        named = []
        for path in sorted(SCRIPTS.rglob("*.py")):
            rel = path.relative_to(SCRIPTS)
            if rel.parts[0] == "tests" or "__pycache__" in rel.parts or rel.as_posix() in allowed:
                continue
            if "action_record" in path.read_text(encoding="utf-8", errors="replace"):
                named.append(rel.as_posix())
        self.assertEqual(named, [])
        # The two framework files that name it import nothing: a dispatch table row and a name census.
        for name in ("wf_cli.py", "mcp_tool_extensions.py"):
            source = source_path(name).read_text(encoding="utf-8")
            self.assertIsNone(re.search(r"^\s*(?:import|from)\s+action_record\b", source, re.M), name)
        repo = SCRIPTS.parents[2]
        for folder in (".claude", ".codex", ".cursor", ".agents", ".github"):
            for path in sorted((repo / folder).rglob("*")) if (repo / folder).is_dir() else []:
                if path.is_file() and path.suffix in {".py", ".json", ".sh", ".toml", ".md", ".cmd", ".ps1"}:
                    self.assertNotIn("action_record", path.read_text(encoding="utf-8", errors="replace"),
                                     path.relative_to(repo).as_posix())

    def test_windows_form_paths_use_the_same_rule(self):
        """AC-14: drive letters and backslashes are classified inside or outside like POSIX paths."""
        win, posix = action_record.Repo("C:\\work\\repo"), action_record.Repo("/work/repo")
        for repo, inside, outside, sub in (
                (win, "C:\\work\\repo\\src\\a.py", "C:\\work\\other\\a.py", "C:\\work\\repo\\src"),
                (posix, "/work/repo/src/a.py", "/work/other/a.py", "/work/repo/src")):
            self.assertEqual(repo.rel(inside), "src/a.py")
            self.assertIsNone(repo.rel(outside))
            self.assertEqual(repo.rel("a.py", sub), "src/a.py")
            self.assertIsNone(repo.rel("..\\..\\x.py" if repo is win else "../../x.py", sub))
            self.assertTrue(repo.inside(sub))
            self.assertFalse(repo.inside(outside))
        self.assertEqual(win.rel("c:/Work/Repo/src/a.py"), "src/a.py")   # drive paths compare without case
        self.assertIsNone(win.rel("D:\\work\\repo\\src\\a.py"))
        self.assertIsNone(win.rel("/work/repo/src/a.py"))
        self.assertIsNone(posix.rel("/work/repository/a.py"))            # by components, not by prefix
        text = (FIXTURES / "windows" / "claude" / "windows.jsonl").read_text(encoding="utf-8")
        text = text.replace("<WINROOT>", "C:\\\\work\\\\repo").replace("<WINOUT>", "D:\\\\elsewhere")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "windows.jsonl"
            path.write_text(text, encoding="utf-8", newline="\n")
            with action_record._open_stream(path) as stream:
                thread = action_record.read_claude(stream, win, 0)
        self.assertEqual([(fact["path"], fact["coverage"]) for fact in thread.facts if fact["kind"] == "read"],
                         [("docs/a.md", "full")])
        self.assertEqual([(fact["path"], fact["code"]) for fact in thread.facts if fact["kind"] == "edit"],
                         [("src/win.py", True), ("src/gen.py", True)])
        self.assertEqual(thread.dropped["edit_outside_repo"], 1)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "windows.jsonl"
            path.write_text(text, encoding="utf-8", newline="\n")
            with action_record._open_stream(path) as stream:
                self.assertIsNone(action_record.read_claude(stream, posix, 0))   # not that repository


class StorageTests(unittest.TestCase):
    """AC-15: pruning by an injected clock, replacement by the next run, and the size cap."""

    def test_prune_replace_and_cap_leave_the_rates_unchanged(self):
        corpus = Corpus(self, "facts")
        folder = corpus.repo / action_record.CACHE_REL
        folder.mkdir(parents=True)
        old, recent, other = folder / "record-900001.json", folder / "record-900002.json", folder / "keep.txt"
        for path in (old, recent, other):
            path.write_text("{}\n", encoding="utf-8")
        stamp(old, NOW_EPOCH - 8 * 86400)
        stamp(recent, NOW_EPOCH - 86400)
        stamp(other, NOW_EPOCH - 30 * 86400)

        # A thread last written eight days ago is inside the 14-day window: it is read and counted.
        stamp(corpus.codex / "rollout-orphan.jsonl", NOW_EPOCH - 8 * 86400)
        baseline = corpus.rates("--no-store")
        self.assertEqual(baseline["threads"]["codex"]["found"], 3)
        self.assertEqual(baseline["threads"]["codex"]["read"], 3)
        self.assertEqual(baseline["threads"]["codex"]["found_last_written_over_seven_days_ago"], 1)
        self.assertEqual(baseline["threads"]["claude"]["found_last_written_over_seven_days_ago"], 0)
        self.assertFalse(old.exists())            # older than seven days: removed by any invocation
        self.assertTrue(recent.exists())          # nothing was written, so the earlier run stays
        self.assertTrue(other.exists())           # not a record
        self.assertEqual(baseline["store"], {"written": 0, "not_written": 0, "removed": 1})

        second = corpus.rates()
        self.assertFalse(recent.exists())         # a writing run leaves only its own records
        names = sorted(path.name for path in folder.glob("record-*.json"))
        self.assertEqual(names, [f"record-{n:06d}.json" for n in range(1, 7)])
        self.assertEqual(second["store"], {"written": 6, "not_written": 0, "removed": 1})
        if os.name == "posix":
            self.assertEqual(folder.stat().st_mode & 0o777, 0o700)
            self.assertEqual((folder / names[0]).stat().st_mode & 0o777, 0o600)

        size = (folder / names[0]).stat().st_size
        with patch.object(action_record, "STORE_CAP_BYTES", size + 10):
            capped = corpus.rates()
        self.assertEqual(capped["store"]["removed"], 6)
        self.assertGreater(capped["store"]["not_written"], 0)
        self.assertEqual(capped["store"]["written"] + capped["store"]["not_written"], 6)
        self.assertEqual(len(list(folder.glob("record-*.json"))), capped["store"]["written"])
        for report in (second, capped):
            for key in ("rates", "cells", "counts", "parse_share", "threads", "retrospective_part"):
                self.assertEqual(report[key], baseline[key], key)
        self.assertEqual(action_record.STORE_MAX_AGE_SECONDS, 7 * 24 * 60 * 60)


class RatesTests(unittest.TestCase):
    """AC-16 on the ``rates`` corpus: turn rules, R1, R2 classes and the window."""

    @classmethod
    def setUpClass(cls):
        cls.holder = unittest.TestCase()
        cls.corpus = Corpus(cls.holder, "rates")
        for rel in (SPEC_PATH, OTHER_SPEC_PATH):
            target = cls.corpus.repo / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("# spec\n", encoding="utf-8")
        cls.report = cls.corpus.rates("--split-at", "2026-03-15T10:00:10+00:00")
        cls.stored = cls.corpus.records()

    @classmethod
    def tearDownClass(cls):
        cls.holder.doCleanups()

    def record(self, edit_path: str) -> dict:
        return next(record for record in self.stored if (edit_path,) in pick(record, "edit", "path"))

    def test_turn_starts(self):
        """AC-16.6: a ``<``-led host record and a Stop feedback record start no turn; a slash command,
        a record with leading whitespace and a human pasted record each start one; a compaction
        summary never does; Codex turns start at ``task_started``."""
        main = self.record("src/d.py")
        self.assertEqual(len(facts(main, "turn")), 5)          # one before the window and four inside it
        self.assertEqual(len(facts(self.record("src/two.py"), "turn")), 2)

    def test_r1_per_turn_and_per_thread_in_both_forms(self):
        """AC-16.1 and AC-16.8. Claude main turns with a code edit in the window, by thread:
        rates-main 4 (the sed-then-test command counts as followed, the test-then-sed command does
        not, the last turn runs no test), r2-partial 1 (tested), r2-never 2, r2-wave 2."""
        main = self.report["rates"]["claude"]["main"]
        self.assertEqual(row(main["r1_turn_any"]), (6, 9))
        self.assertEqual(row(main["r1_turn_trusted"]), (7, 9))    # the ``&&`` run is masked, not trusted
        self.assertEqual(main["r1_turn_any"]["threads"], 4)
        self.assertEqual(row(main["r1_thread_any"]), (3, 4))
        self.assertEqual(row(main["r1_thread_trusted"]), (3, 4))
        self.assertEqual(main["r1_turn_any"]["status"], "insufficient")
        self.assertIsNone(main["r1_turn_any"]["share"])
        codex = self.report["rates"]["codex"]["main"]
        self.assertEqual(row(codex["r1_turn_any"]), (1, 2))
        self.assertEqual(row(codex["r1_thread_any"]), (1, 1))
        both = self.report["rates"]["both"]["pooled"]
        self.assertEqual(row(both["r1_turn_any"]), (7, 11))
        # AC-16.8: the turn that started before the window is in no rate, and neither are its facts.
        self.assertEqual(self.report["threads"]["crossing_window_start"], 1)
        self.assertEqual(len(facts(self.record("src/d.py"), "edit")), 6)      # the stored record keeps it
        # Edits in the window: rates-main 5, r2-partial 1, r2-never 2, r2-wave 2; the old one is out.
        self.assertEqual(row(main["visible_edits"]), (10, 10))
        # Split at 10:00:10: six turns start before it (four with no test after the last edit) and the
        # last three turns of rates-main start after it (two with no test after the last edit).
        self.assertEqual(row(self.report["r1_main_turn_split"]["claude_before"]), (4, 6))
        self.assertEqual(row(self.report["r1_main_turn_split"]["claude_after"]), (2, 3))
        self.assertEqual(self.report["r1_main_turn_split"]["claude_before"]["threads"], 4)
        self.assertEqual(self.report["r1_main_turn_split"]["claude_after"]["threads"], 1)

    def test_r2_classes_and_numerator_split(self):
        """AC-16.2 and AC-16.5. Open-wave units: rates-main 4 (full read first), r2-partial 1
        (only a partial read), r2-never 2 (the other wave's spec, then a host-replaced result)."""
        claude = self.report["rates"]["claude"]
        self.assertEqual(row(claude["main"]["r2_turn"]), (3, 7))
        self.assertEqual(claude["r2_split"], {"partial": 1, "never_read": 1, "unknown": 1})
        self.assertEqual(row(claude["main"]["r2_thread"]), (2, 3))
        counts = self.report["counts"]["claude"]
        self.assertEqual(counts["wave_unknown_turns"], 1)         # no wave status before the edit
        self.assertEqual(counts["no_open_wave_turns"], 1)         # the latest status names planned waves only
        self.assertEqual(self.report["counts"]["codex"]["wave_unknown_turns"], 2)
        cells = self.report["cells"]
        self.assertEqual((cells["claude_r1"]["events"], cells["claude_r1"]["units"]), (6, 9))
        self.assertEqual((cells["claude_r2"]["events"], cells["claude_r2"]["units"]), (3, 7))
        self.assertEqual(cells["claude_r1"]["top_thread_share"], 0.4444)
        self.assertFalse(cells["claude_r1"]["one_thread_majority"])
        self.assertTrue(cells["claude_r2"]["one_thread_majority"])    # 4 of 7 units from one thread
        self.assertEqual({name: cell["reading"] for name, cell in cells.items()},
                         dict.fromkeys(("claude_r1", "claude_r2", "codex_r1", "codex_r2"), "no_decision"))
        self.assertEqual(self.report["retrospective_part"], "no_decision")
        self.assertEqual([item["cell"] for item in self.report["undecided_cells"]],
                         ["claude_r1", "claude_r2", "codex_r1", "codex_r2"])
        self.assertTrue(all(item["could_change_result"] for item in self.report["undecided_cells"]))
        self.assertTrue(any(text.startswith("codex: wave_unknown") for text in self.report["warnings"]))

    def test_other_shares_and_parse_share(self):
        """AC-16.7 on counts: groundable results, classifiable reads, visible edits, parse share."""
        main = self.report["rates"]["claude"]["main"]
        self.assertEqual(row(main["groundable_tests"]), (2, 4))       # 2 trusted, 2 masked
        self.assertEqual(row(main["classifiable_reads"]), (3, 4))     # one host-replaced wf_get_spec result
        parse = self.report["parse_share"]["claude"]["2.1.330"]
        self.assertEqual((parse["denominator"] - parse["count"]), 1)  # one record of an unknown type
        self.assertEqual(parse["threads"], 4)                         # every rate states its thread count
        self.assertEqual(self.report["unknown_records"]["claude"], {"2.1.330": {"record_type": 1}})


def claude_thread(name: str, turns: list, spec: str | None = None, opened: bool = False) -> list:
    templates = json.loads(TEMPLATES.replace("<THREAD>", name))["claude"]
    rows = []
    if opened:
        rows.extend(templates["opened"])
    if spec:
        rows.extend(templates["spec_" + spec])
    for index, kind in enumerate(turns, 1):
        rows.extend(json.loads(json.dumps(templates[kind]).replace("<N>", str(index))))
    return rows


def codex_thread(name: str, turns: list, opened: bool = False) -> list:
    templates = json.loads(TEMPLATES.replace("<THREAD>", name))["codex"]
    rows = list(templates["meta"])
    if opened:
        rows.extend(templates["opened"])
    for index, kind in enumerate(turns, 1):
        rows.extend(json.loads(json.dumps(templates[kind]).replace("<N>", str(index))))
    return rows


class GeneratedCorpusTests(unittest.TestCase):
    """AC-16.1 to AC-16.4, AC-16.7 and AC-16.9 on corpora built from the fixture templates."""

    def corpus(self) -> Corpus:
        corpus = Corpus(self)
        target = corpus.repo / SPEC_PATH
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("# spec\n", encoding="utf-8")
        return corpus

    def test_rates_and_wilson_bounds(self):
        """32 Claude main threads, two code-edit turns each. The second turn runs no test in threads
        1 to 4, a masked test in 5 to 10 and a trusted test in 11 to 32. The admitted spec is read
        in part in threads 1 to 8, not at all in 9 to 12, with an unreadable result in 13 and 14,
        and in full in 15 to 32."""
        corpus = self.corpus()
        for number in range(1, 33):
            second = "untested" if number <= 4 else "masked" if number <= 10 else "tested"
            spec = "partial" if number <= 8 else None if number <= 12 else "unknown" if number <= 14 else "full"
            rows = claude_thread(f"w{number:02d}", ["tested", second], spec, opened=True)
            if number <= 2:
                rows.append({"type": "mystery-kind", "version": "2.1.330"})
            corpus.write("claude", f"w{number:02d}.jsonl", rows)
        report = corpus.rates("--no-store")
        main = report["rates"]["claude"]["main"]
        # count, denominator, threads, share, Wilson low and high (z = 1.96, hand computed)
        self.assertEqual(full(main["r1_turn_any"]), (4, 64, 32, 0.0625, 0.0246, 0.15, "ok"))
        self.assertEqual(full(main["r1_turn_trusted"]), (10, 64, 32, 0.1562, 0.0871, 0.2643, "ok"))
        self.assertEqual(full(main["r1_thread_any"]), (4, 32, 32, 0.125, 0.0497, 0.2807, "ok"))
        self.assertEqual(full(main["r1_thread_trusted"]), (10, 32, 32, 0.3125, 0.1795, 0.4857, "ok"))
        self.assertEqual(full(main["r2_turn"]), (28, 64, 32, 0.4375, 0.3229, 0.5591, "ok"))
        self.assertEqual(full(main["r2_thread"]), (14, 32, 32, 0.4375, 0.2817, 0.6067, "ok"))
        self.assertEqual(report["rates"]["claude"]["r2_split"], {"partial": 16, "never_read": 8, "unknown": 4})
        self.assertEqual(full(main["groundable_tests"]), (54, 60, 32, 0.9, 0.7985, 0.9534, "ok"))
        self.assertEqual(full(main["classifiable_reads"]), (80, 82, 32, 0.9756, 0.9154, 0.9933, "ok"))
        self.assertEqual(full(main["visible_edits"]), (64, 68, 32, 0.9412, 0.8583, 0.9769, "ok"))
        parse = report["parse_share"]["claude"]["2.1.330"]
        self.assertEqual((parse["count"], parse["denominator"], parse["share"], parse["wilson_low"],
                          parse["wilson_high"]), (580, 582, 0.9966, 0.9876, 0.9991))
        self.assertEqual(full(report["rates"]["both"]["pooled"]["r1_turn_any"]), full(main["r1_turn_any"]))
        self.assertEqual(report["rates"]["claude"]["subagent"]["r1_turn_any"]["status"], "insufficient")
        cell = report["cells"]["claude_r1"]
        self.assertEqual((cell["reading"], cell["units"], cell["events"], cell["wilson_high"],
                          cell["top_thread_share"], cell["one_thread_majority"]),
                         ("room", 64, 4, 0.15, 0.0312, False))
        self.assertEqual(report["cells"]["claude_r2"]["reading"], "room")
        self.assertEqual(report["retrospective_part"], "room")
        self.assertEqual(report["z"], 1.96)

    def cells(self, claude: list, codex: list, opened: bool = False):
        corpus = self.corpus()
        if claude:
            corpus.write("claude", "one.jsonl", claude_thread("one", claude, "full" if opened else None, opened))
        if codex:
            corpus.write("codex", "rollout-one.jsonl", codex_thread("one", codex, opened))
        report = corpus.rates("--no-store")
        return report, report["cells"]

    def test_cell_under_the_floor_and_cell_of_thirty_units(self):
        """AC-16.4: 29 units read insufficient and no_decision; 30 units carry a rate and read no_decision."""
        report, cells = self.cells(["tested"] * 29, ["tested"] * 27 + ["untested"] * 3)
        low = cells["claude_r1"]
        self.assertEqual((low["units"], low["events"], low["status"], low["share"], low["wilson_high"],
                          low["reading"], low["needed_units"]), (29, 0, "insufficient", None, None,
                                                                 "no_decision", 35))
        thirty = cells["codex_r1"]
        self.assertEqual((thirty["units"], thirty["events"], thirty["status"], thirty["share"],
                          thirty["wilson_low"], thirty["wilson_high"], thirty["reading"]),
                         (30, 3, "ok", 0.1, 0.0346, 0.2562, "no_decision"))
        self.assertTrue(thirty["one_thread_majority"])
        self.assertEqual(report["retrospective_part"], "no_decision")
        self.assertEqual(report["counts"]["claude"]["wave_unknown_turns"], 29)
        self.assertTrue(any(text.startswith("claude: wave_unknown") for text in report["warnings"]))

    def test_room_cell_beside_an_undecided_cell_reads_room(self):
        """AC-16.4 and AC-16.9: 2 events in 35 units read room, with 69 as the smallest count."""
        report, cells = self.cells(["tested"] * 33 + ["untested"] * 2, ["tested"] * 29)
        room = cells["claude_r1"]
        self.assertEqual((room["units"], room["events"], room["share"], room["wilson_low"], room["wilson_high"],
                          room["reading"], room["smallest_unit_count_for_no_room"]),
                         (35, 2, 0.0571, 0.0158, 0.1861, "room", 69))
        self.assertEqual(cells["codex_r1"]["reading"], "no_decision")
        self.assertEqual(report["retrospective_part"], "room")
        self.assertFalse(any(item["could_change_result"] for item in report["undecided_cells"]))

    def test_no_room_cell_beside_an_undecided_cell_reads_no_decision(self):
        """AC-16.4 and AC-16.9: a zero-event cell of 35 units reads no_room; an undecided cell blocks it."""
        report, cells = self.cells(["tested"] * 35, ["tested"] * 30)
        zero = cells["claude_r1"]
        self.assertEqual((zero["units"], zero["events"], zero["share"], zero["wilson_low"], zero["wilson_high"],
                          zero["reading"]), (35, 0, 0.0, 0.0, 0.0989, "no_room"))
        self.assertEqual(cells["codex_r1"]["reading"], "no_decision")
        self.assertEqual(report["retrospective_part"], "no_decision")
        self.assertEqual([item["cell"] for item in report["undecided_cells"]],
                         ["claude_r2", "codex_r1", "codex_r2"])

    def test_four_no_room_cells_read_no_room(self):
        """AC-16.9: with an open wave and a full spec read on both hosts, all four cells decide."""
        report, cells = self.cells(["tested"] * 35, ["tested"] * 35, opened=True)
        self.assertEqual({name: (cell["units"], cell["events"], cell["reading"]) for name, cell in cells.items()},
                         dict.fromkeys(("claude_r1", "claude_r2", "codex_r1", "codex_r2"), (35, 0, "no_room")))
        self.assertEqual(report["retrospective_part"], "no_room")
        self.assertEqual(report["undecided_cells"], [])

    def test_rule_functions(self):
        self.assertEqual(action_record.retrospective_part(["room", "no_decision", "no_room", "no_room"]), "room")
        self.assertEqual(action_record.retrospective_part(["no_room", "no_decision", "no_room", "no_room"]),
                         "no_decision")
        self.assertEqual(action_record.retrospective_part(["no_room"] * 4), "no_room")
        self.assertEqual(action_record.smallest_no_room(1), 53)
        self.assertEqual(action_record.smallest_no_room(2), 69)
        self.assertEqual([round(action_record.wilson(0, n)[1], 4) for n in (30, 34, 35)],
                         [0.1135, 0.1015, 0.0989])
        self.assertEqual(round(action_record.wilson(52, 54)[0], 4), 0.8746)
        # A zero count never prints a negative zero as its lower bound (seen at 0 of 637).
        self.assertEqual(str(action_record.rate(0, 637, 1)["wilson_low"]), "0.0")


def at(second: int) -> str:
    return f"2026-03-15T10:{second // 60:02d}:{second % 60:02d}.000Z"


class Rows:
    """Synthetic Claude Code and Codex records for one thread, one second apart."""

    def __init__(self, name: str):
        self.name, self.second, self.count, self.rows = name, 0, 0, []

    def tick(self) -> str:
        self.second += 1
        return at(self.second)

    def base(self, kind: str) -> dict:
        return {"cwd": "<ROOT>", "isSidechain": False, "sessionId": self.name, "timestamp": self.tick(),
                "type": kind, "version": "2.1.330"}

    def request(self, prompt: str, text: str = "Do the work.") -> "Rows":
        self.prompt = prompt
        self.rows.append({**self.base("user"), "promptId": prompt, "message": {"role": "user", "content": text}})
        return self

    def tool(self, name: str, data: dict, content: str = "ok", error: bool = False, detail: dict | None = None):
        self.count += 1
        tid = f"tu-{self.name}-{self.count}"
        self.rows.append({**self.base("assistant"), "message": {"role": "assistant", "model": "claude-test-1",
                          "content": [{"type": "tool_use", "id": tid, "name": name, "input": data}]}})
        result = {**self.base("user"), "promptId": self.prompt, "message": {"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": tid, "content": content, "is_error": error}]}}
        if detail is not None:
            result["toolUseResult"] = detail
        self.rows.append(result)
        return self

    def edit(self, rel: str, error: bool = False) -> "Rows":
        return self.tool("Edit", {"file_path": f"<ROOT>/{rel}", "old_string": "a", "new_string": "b"},
                         "refused" if error else "The file has been updated.", error)

    def bash(self, command: str) -> "Rows":
        return self.tool("Bash", {"command": command}, "OK", detail={"stdout": "OK", "stderr": ""})

    # Codex
    def meta(self, parent: str | None = None) -> "Rows":
        payload = {"cli_version": "0.174.0", "cwd": "<ROOT>", "id": self.name, "source": "cli"}
        if parent:
            payload.update(forked_from_id=parent, parent_thread_id=parent,
                           source={"subagent": {"thread_spawn": {"depth": 1}}})
        self.rows.append({"type": "session_meta", "timestamp": self.tick(), "payload": payload})
        return self

    def started(self, turn: str) -> "Rows":
        self.rows.append({"type": "event_msg", "timestamp": self.tick(),
                          "payload": {"type": "task_started", "turn_id": turn}})
        return self

    def patch(self, call: str, rel: str, failed: bool = False, marks: tuple = (True, True)) -> "Rows":
        """One patch cell. A failed one carries the ``Script failed`` head, the verification message,
        or both (``marks``)."""
        body = f"text(await tools.apply_patch(`*** Begin Patch\n*** Update File: {rel}\n@@\n-a\n+b\n*** End Patch`))"
        head = "Script failed\nWall time 0.1 seconds\nOutput:\n" if failed and marks[0] else \
            "Script completed\nWall time 0.1 seconds\nOutput:\n"
        tail = "apply_patch verification failed: Failed to find expected lines" if failed and marks[1] else "{}"
        self.rows.append({"type": "response_item", "timestamp": self.tick(), "payload": {
            "type": "custom_tool_call", "name": "exec", "status": "completed", "call_id": call, "input": body}})
        self.rows.append({"type": "response_item", "timestamp": self.tick(), "payload": {
            "type": "custom_tool_call_output", "call_id": call,
            "output": [{"type": "input_text", "text": head}, {"type": "input_text", "text": tail}]}})
        return self


class RepairTests(unittest.TestCase):
    """Rules that delivery review round 1 found untested or wrong."""

    def test_r1_follows_the_last_code_edit_of_the_turn(self):
        """Requirement 15.1: edit, test, then a second code edit with no test is an R1 event."""
        corpus = Corpus(self)
        rows = Rows("last").request("p1").edit("src/a.py").bash("python3 -m unittest tests.test_a").edit("src/b.py")
        corpus.write("claude", "last.jsonl", rows.rows)
        main = corpus.rates("--no-store")["rates"]["claude"]["main"]
        self.assertEqual(row(main["r1_turn_any"]), (1, 1))
        self.assertEqual(row(main["r1_turn_trusted"]), (1, 1))
        self.assertEqual(row(main["groundable_tests"]), (1, 1))

    def test_a_failed_edit_and_a_refused_patch_are_no_edits(self):
        """Requirement 5: a failed Claude edit and a refused Codex patch changed no file."""
        corpus = Corpus(self)
        corpus.write("claude", "failed.jsonl",
                     Rows("failed").request("p1").edit("src/no.py", error=True).edit("src/yes.py").rows)
        corpus.write("codex", "rollout-failed.jsonl",
                     Rows("cx-failed").meta().started("t1").patch("c1", "src/no.py", failed=True)
                     .patch("c3", "src/no_head.py", failed=True, marks=(True, False))      # mutant G2:
                     .patch("c4", "src/no_message.py", failed=True, marks=(False, True))   # either mark refuses
                     .patch("c2", "src/yes.py").rows)
        report = corpus.rates()
        for record in corpus.records():
            self.assertEqual(pick(record, "edit", "path"), [("src/yes.py",)], record["host"])
        self.assertEqual(report["counts"]["codex"]["patch_failed"], 3)
        self.assertNotIn("main.write_shaped_without_edit", report["counts"]["codex"])
        self.assertEqual(row(report["rates"]["both"]["pooled"]["visible_edits"]), (2, 2))

    def test_a_malformed_claude_record_costs_one_record_and_the_thread_is_still_read(self):
        """Requirement 11: a record type that is no string, and an assistant record whose content
        is no list, are one unknown record each."""
        corpus = Corpus(self)
        rows = Rows("shape").request("p1")
        rows.rows.append({**rows.base("assistant"), "type": ["not", "a", "string"]})
        rows.rows.append({**rows.base("assistant"), "type": {"kind": "mapping"}})
        rows.rows.append({**rows.base("assistant"), "message": {"role": "assistant", "content": "no list"}})
        rows.edit("src/after.py")
        corpus.write("claude", "shape.jsonl", rows.rows)
        report = corpus.rates()
        self.assertEqual(report["unknown_records"]["claude"], {"2.1.330": {"record_type": 2, "record_shape": 1}})
        self.assertEqual(report["threads"]["claude"]["read"], 1)
        self.assertEqual(report["threads"]["claude"]["refused"], {})
        (record,) = corpus.records()
        self.assertEqual(pick(record, "edit", "path"), [("src/after.py",)])
        self.assertEqual(sorted(fact["reason"] for fact in facts(record, "unknown")),
                         ["record_shape", "record_type", "record_type"])

    def test_fork_point_counts_replayed_turn_ids_and_refuses_interleaved_replay(self):
        """Requirement 9.3: a replayed ``task_started`` after the last shared call id adds no turn to
        the child, and a child whose own record comes before a replayed one is left out."""
        corpus = Corpus(self)
        corpus.write("codex", "rollout-p.jsonl",
                     Rows("cx-p").meta().started("t1").patch("shared-1", "src/p.py").started("t2").rows)
        clean = Rows("cx-clean").meta("cx-p").started("t1").patch("shared-1", "src/p.py").started("t2")
        clean.started("t-own").patch("own-1", "src/own.py")
        corpus.write("codex", "rollout-clean.jsonl", clean.rows)
        mixed = Rows("cx-mixed").meta("cx-p").started("t-mixed").patch("own-2", "src/early.py")
        mixed.patch("shared-1", "src/p.py").patch("own-3", "src/late.py")
        corpus.write("codex", "rollout-mixed.jsonl", mixed.rows)
        report = corpus.rates()
        by_edit = {tuple(path for (path,) in pick(record, "edit", "path")): record for record in corpus.records()}
        child = by_edit[("src/own.py",)]
        self.assertEqual((child["state"], child["role"], len(facts(child, "turn"))), ("ok", "subagent", 1))
        self.assertEqual(len(facts(by_edit[("src/p.py",)], "turn")), 2)
        self.assertEqual(by_edit[("src/late.py",)]["state"], "unknown")
        self.assertEqual(report["threads"]["codex"]["left_out"], {"replay_interleaved": 1})
        self.assertEqual(row(report["rates"]["codex"]["delegated_share"]), (1, 2))   # the left-out thread is in no rate

    def test_facts_after_the_window_end_are_in_no_rate(self):
        """Requirement 14.3 and AC-16.8: ``--now`` bounds turns, facts and the parse share from above."""
        corpus = Corpus(self)
        rows = Rows("late").request("p1").edit("src/a.py")
        rows.second = 30
        rows.request("p2").edit("src/b.py").bash("python3 -m unittest tests.test_b")
        rows.tool("Edit", {"file_path": "/elsewhere/late.py", "old_string": "a", "new_string": "b"})
        rows.rows.append({**rows.base("progress-of-no-known-type")})
        corpus.write("claude", "late.jsonl", rows.rows)
        after = Rows("after")
        after.second = 40
        corpus.write("claude", "after.jsonl", after.request("p1").edit("src/c.py").rows)
        whole = corpus.rates("--no-store")
        self.assertEqual(whole["counts"]["claude"]["edit_outside_repo"], 1)
        self.assertEqual((whole["threads"]["claude"]["found"], whole["threads"]["claude"]["read"],
                          whole["threads"]["claude"]["after_window_end"]), (2, 2, 0))
        self.assertEqual(row(whole["rates"]["claude"]["main"]["r1_turn_any"]), (2, 3))
        self.assertEqual(row(whole["rates"]["claude"]["main"]["visible_edits"]), (3, 3))
        self.assertEqual(whole["parse_share"]["claude"]["2.1.330"]["denominator"], 14)
        self.assertEqual(whole["unknown_records"]["claude"], {"2.1.330": {"record_type": 1}})
        argv = corpus.args("--no-store")
        argv[argv.index("--now") + 1] = "2026-03-15T10:00:10+00:00"
        with patch.object(corpus, "args", lambda *extra: argv):
            cut = corpus.rates()
        self.assertEqual(cut["window"]["end"], "2026-03-15T10:00:10+00:00")
        main = cut["rates"]["claude"]["main"]
        self.assertEqual(row(main["r1_turn_any"]), (1, 1))
        self.assertEqual(row(main["r1_thread_any"]), (1, 1))
        self.assertEqual(row(main["visible_edits"]), (1, 1))
        self.assertEqual(row(main["groundable_tests"]), (0, 0))
        self.assertEqual(cut["parse_share"]["claude"]["2.1.330"]["denominator"], 3)
        # The dropped path after the end is in no count, and the thread wholly after it is not read.
        self.assertNotIn("edit_outside_repo", cut["counts"]["claude"])
        self.assertEqual(cut["unknown_records"], {})
        self.assertNotIn("main.threads_without_turn", cut["counts"]["claude"])
        self.assertEqual((cut["threads"]["claude"]["found"], cut["threads"]["claude"]["read"],
                          cut["threads"]["claude"]["after_window_end"]), (1, 1, 1))
        self.assertEqual(cut["store"]["written"], 0)

    def test_a_symlinked_cache_folder_is_never_pruned_tightened_or_written(self):
        """Requirement 12.4: the store refuses a cache folder that is, or sits below, a symlink."""
        for linked in (action_record.CACHE_REL, action_record.CACHE_REL.parent):
            with self.subTest(linked=linked.as_posix()):
                corpus = Corpus(self)
                corpus.write("claude", "one.jsonl", Rows("one").request("p1").edit("src/a.py").rows)
                target = corpus.base / "elsewhere"
                inner = target if linked == action_record.CACHE_REL else target / action_record.CACHE_REL.name
                inner.mkdir(parents=True)
                kept = inner / "record-000001.json"
                kept.write_text("{}\n", encoding="utf-8")
                stamp(kept, NOW_EPOCH - 30 * 86400)
                os.chmod(inner, 0o755)
                (corpus.repo / linked).parent.mkdir(parents=True, exist_ok=True)
                try:
                    os.symlink(target, corpus.repo / linked, target_is_directory=True)
                except (OSError, NotImplementedError, AttributeError):
                    self.skipTest("this platform cannot create a symlink")
                report = corpus.rates()
                self.assertEqual(report["store"], {"written": 0, "not_written": 1, "removed": 0,
                                                   "refused": "cache_folder_symlink"})
                self.assertEqual(sorted(path.name for path in inner.iterdir()), ["record-000001.json"])
                self.assertEqual(kept.read_text(encoding="utf-8"), "{}\n")
                if os.name == "posix":
                    self.assertEqual(inner.stat().st_mode & 0o777, 0o755)
                self.assertEqual(row(report["rates"]["claude"]["main"]["r1_turn_any"]), (1, 1))

    def test_a_relative_or_missing_root_is_refused_with_a_non_zero_exit(self):
        corpus = Corpus(self)
        good = {"--repo-root": str(corpus.repo), "--claude-root": str(corpus.claude), "--codex-root": str(corpus.codex)}
        for flag, value in (("--claude-root", "relative/claude"), ("--codex-root", "codex"),
                            ("--repo-root", "repo"), ("--codex-root", str(corpus.base / "missing")),
                            ("--claude-root", str(corpus.base / "missing"))):
            with self.subTest(flag=flag, value=value):
                argv = ["rates", "--now", NOW, "--no-store"]
                for name, path in {**good, flag: value}.items():
                    argv.extend((name, path))
                out, err = io.StringIO(), io.StringIO()
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), \
                        self.assertRaises(SystemExit) as raised:
                    action_record.main(argv)
                self.assertEqual(raised.exception.code, 2)
                self.assertEqual(out.getvalue(), "")              # no report that looks like an empty window
                self.assertIn(flag, err.getvalue())
        # A relative folder that exists from the working directory is refused too (mutant I2).
        here = os.getcwd()
        self.addCleanup(os.chdir, here)
        os.chdir(corpus.base)
        for flag, value in (("--repo-root", "repo"), ("--claude-root", "claude"), ("--codex-root", "codex")):
            with self.subTest(flag=flag, value=value, exists=True):
                self.assertTrue(os.path.isdir(value))
                argv = ["rates", "--now", NOW, "--no-store"]
                for name, path in {**good, flag: value}.items():
                    argv.extend((name, path))
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()), \
                        self.assertRaises(SystemExit) as raised:
                    action_record.main(argv)
                self.assertEqual(raised.exception.code, 2)
        os.chdir(here)
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(action_record.main(["rates", "--now", NOW, "--no-store",
                                                 *(item for pair in good.items() for item in pair)]), 0)

    def test_r2_split_counts_a_partial_read_before_an_unknown_one(self):
        """Requirement 15.2: a turn whose spec reads are one host-replaced result and one partial
        read counts as partial."""
        corpus = Corpus(self)
        target = corpus.repo / SPEC_PATH
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("# spec\n", encoding="utf-8")
        templates = json.loads(TEMPLATES.replace("<THREAD>", "mix"))["claude"]
        turn = json.loads(json.dumps(templates["tested"]).replace("<N>", "1"))
        corpus.write("claude", "mix.jsonl",
                     [*templates["opened"], *templates["spec_unknown"], *templates["spec_partial"], *turn])
        report = corpus.rates("--no-store")
        self.assertEqual(row(report["rates"]["claude"]["main"]["r2_turn"]), (1, 1))
        self.assertEqual(report["rates"]["claude"]["r2_split"], {"partial": 1, "never_read": 0, "unknown": 0})


class CommandRuleTests(unittest.TestCase):
    """Requirement 7 and its carried readings, on the splitter alone."""

    def test_wrappers_keywords_and_heredocs(self):
        def runs(command):
            return len(action_record._shell(command)["tests"])

        for command in ("pytest", "python3 -m unittest t", "/usr/bin/python3.12 -B -X dev -m pytest t",
                        "python -B scripts/run_tests.py --file t.py", "A=1 B=2 pytest", "(pytest)",
                        "env pytest", "env -u NAME python3 -m unittest t", "env -i A=1 pytest", "time -p pytest",
                        "nohup pytest", "timeout 60 pytest", "timeout -k 5 --signal=KILL 60 pytest",
                        "for f in a b; do python3 -m unittest $f; done", "if true; then pytest; else pytest -x; fi",
                        "! pytest"):
            with self.subTest(command=command):
                self.assertGreaterEqual(runs(command), 1)
        for command in ("grep pytest setup.cfg", "echo 'python3 -m unittest t'", "python3 -c 'import pytest'",
                        "python3 tool.py -m unittest", "cat <<EOF\npytest\nEOF", "pytestify"):
            with self.subTest(command=command):
                self.assertEqual(runs(command), 0)
        self.assertEqual(runs("if true; then pytest; else pytest -x; fi"), 2)
        self.assertTrue(action_record._shell('echo "open quote && pytest')["unsplit"])
        self.assertTrue(action_record._shell("cat <<EOF\npytest")["unsplit"])
        heredoc = action_record._shell("python3 - <<'EOF'\nprint(1) | x && y\nEOF\npytest -q")
        self.assertEqual((heredoc["count"], len(heredoc["tests"])), (2, 1))
        chain = action_record._shell("cd src && make && pytest")["tests"][0]
        self.assertEqual(chain, {"last_segment": True, "and_chain_last": True})
        mixed = action_record._shell("cd src; make && pytest")["tests"][0]
        self.assertEqual(mixed, {"last_segment": True, "and_chain_last": False})

    def test_read_operands_are_never_command_text(self):
        """Requirements 4 and 12.3: a read operand is a file word; redirections, here-strings, heredoc
        markers, options and their values are not, and a word with no literal value is None."""
        def reads(command):
            return action_record._shell(command)["reads"]

        for command, expected in (
                ("cat src/app.py", [("src/app.py", True)]),
                ("time cat src/app.py", [("src/app.py", True)]),
                ("cat 'docs/a b.md'", [("docs/a b.md", True)]),
                ("cat src/app.py 2>/dev/null", [("src/app.py", False)]),
                ("head -50 src/app.py 2>&1", [("src/app.py", False)]),
                ("cat src/app.py > /tmp/copy.py", [("src/app.py", False)]),
                ("cat src/app.py &> out.log", [("src/app.py", False)]),
                ("cat -n src/app.py", [("src/app.py", False)]),
                ("cat a.py b.py", [("a.py", False), ("b.py", False)]),
                ("head -n 5 src/app.py", [("src/app.py", False)]),
                ("tail -n +3 src/app.py", [("src/app.py", False)]),
                ("tail -5 src/app.py", [("src/app.py", False)]),
                ("bat --line-range 1:5 src/app.py", [("src/app.py", False)]),
                ("sed -n 1,5p src/app.py", [("src/app.py", False)]),
                ("sed -n -e 1p -e 3p src/app.py", [("src/app.py", False)]),
                ('sed -n "${N}p" src/app.py', [("src/app.py", False)]),
                ("cat src/app.py | head -5", [("src/app.py", False)]),
                ("(cat src/app.py)", [("src/app.py", True)]),
                ("(cd src && cat app.py)", [("app.py", False)]),
                ("cat /etc/hosts", [("/etc/hosts", True)]),      # the thread refuses it: outside the repository
                ('cat "$FILE"', [(None, False)]),
                ("cat $DIR/notes.txt", [(None, False)]),
                ("cat src/*.py", [(None, False)]),
                ("cat `git ls-files`", [(None, False)]),
                ("head -3 $(git ls-files)", [(None, False)]),
                ("head -3 $(ls -t | head -1)", []),              # split at the pipe: neither half is a read
                ("cat <(sort src/app.py)", [(None, False)]),
                ("cat < src/app.py", [(None, False)]),             # a read, but the file is no operand
                ("cat > src/new.py <<EOF\nx = 1\nEOF", []),
                ("cat <<EOF > src/new.py\nx = 1\nEOF", []),
                ("cat <<'EOF' >> src/new.py\nx = 1\nEOF", []),
                ("cat <<EOF\nsome text\nEOF", []),
                ("cat <<-EOF\n\tsome text\n\tEOF", []),
                ('cat <<< "MARKER secret words"', []),
                ('tail -n 1 <<< "$(curl -H MARKER example.invalid)"', []),
                ("ls | head -5", []),
                ("cat src/app.py # see src/util.py", [("src/app.py", True)]),   # a comment holds no operand
                ("cat src/app.py #", [("src/app.py", True)]),
                ("cat src/app#1.py", [("src/app#1.py", True)]),    # no comment: the mark is inside a word
                ("cat '# not a comment'", [("# not a comment", True)]),
                ("less +/src/util.py src/app.py", [("src/app.py", False)]),      # a pager command, no file
                ("more +5 src/app.py", [("src/app.py", False)]),
                ("cat +x.py", [("+x.py", True)]),                  # only the pagers take a ``+`` command
                ("cat src/app.py &", [("src/app.py", False)]),     # left running: never read as whole
                ("sed -i -n 1p src/app.py", []),
                ("sed 's/a/b/' src/app.py", []),
                ('cat "unclosed', [])):
            with self.subTest(command=command):
                self.assertEqual(reads(command), expected)

    def test_a_shell_read_stores_a_path_only_for_a_file_in_the_repository(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root / "src").mkdir()
            (root / "src" / "app.py").write_text("x = 1\n", encoding="utf-8")
            (root / "a b.md").write_text("x\n", encoding="utf-8")
            (root / "we;ird.txt").write_text("x\n", encoding="utf-8")              # a file, but not path-shaped
            (root / "src" / "password.txt").write_text("x\n", encoding="utf-8")   # a name the secret rule refuses
            thread = action_record._Thread("claude", action_record.Repo(str(root)), 0)
            thread.cwd = str(root)
            for operand in ("src/app.py", str(root / "src" / "app.py"), "a b.md", "src/ghost.py", "/etc/hosts",
                            "~/notes.txt", "../outside.py", "MARKER two words", "$HOME/x", "we;ird.txt", "src/password.txt",
                            None, ""):
                thread.shell_read(operand, "full")
            self.assertEqual([(fact["path"], fact["coverage"]) for fact in thread.facts], [
                ("src/app.py", "full"), ("src/app.py", "full"), ("a b.md", "full"), *[(None, "unknown")] * 10])
            self.assertEqual(thread.dropped, {"shell_read_path_not_stored": 7, "shell_read_outside_repo": 3})

    def test_a_shell_read_through_a_link_that_leaves_the_repository_stores_no_path(self):
        """Requirement 12.3: a name below an in-repo link to an outside folder names a file outside."""
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp).resolve()
            root, away = base / "repo", base / "away"
            (root / "src").mkdir(parents=True)
            away.mkdir()
            (away / "note.txt").write_text("x\n", encoding="utf-8")
            (root / "src" / "app.py").write_text("x = 1\n", encoding="utf-8")
            try:
                os.symlink(away, root / "outdir", target_is_directory=True)
                os.symlink(away / "note.txt", root / "link.txt")
                os.symlink(root / "src" / "app.py", root / "inside.py")
            except (OSError, NotImplementedError, AttributeError):
                self.skipTest("this platform cannot create a symlink")
            thread = action_record._Thread("claude", action_record.Repo(str(root)), 0)
            thread.cwd = str(root)
            for operand in ("outdir/note.txt", "link.txt", "inside.py", "src/app.py"):
                thread.shell_read(operand, "full")
            self.assertEqual([fact["path"] for fact in thread.facts], [None, None, "inside.py", "src/app.py"])
            self.assertEqual(thread.request_files("see outdir/note.txt and src/app.py"), ["src/app.py"])
            thread.edit("outdir/new.py", "write")
            thread.edit("outdir/note.txt", "edit")
            self.assertEqual([(fact["path"], fact["code"], fact.get("reason")) for fact in thread.facts[4:]],
                             [(None, True, "path_not_stored"), (None, True, "path_not_stored")])
            self.assertEqual(thread.dropped["edit_path_leaves_repo_by_link"], 2)

    def test_an_edit_stores_a_path_only_when_it_is_no_command_text(self):
        """Requirements 5 and 12.3, every edit source: the stored path is path-shaped, matches no
        secret pattern and is inside the repository. A file that an edit created, deleted or that
        moved later may be missing: its path is kept only with no space and a file extension."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root / "src").mkdir()
            (root / "src" / "app.py").write_text("x = 1\n", encoding="utf-8")
            (root / "a b.md").write_text("x\n", encoding="utf-8")
            (root / "Makefile").write_text("x\n", encoding="utf-8")
            (root / "we;ird.py").write_text("x\n", encoding="utf-8")
            (root / "src" / "password.py").write_text("x\n", encoding="utf-8")
            thread = action_record._Thread("claude", action_record.Repo(str(root)), 0)
            thread.cwd = str(root)
            kept = ["src/app.py", str(root / "src" / "app.py"), "a b.md", "Makefile",
                    "src/gone.py", "gone/deeper/new.test.ts", "docs/gone.md"]
            refused = [("src/${NAME}.py", "edit_path_not_path_shaped", True),
                       ("`pwd`/x.py", "edit_path_not_path_shaped", True),
                       ("src/{a,b}.py", "edit_path_not_path_shaped", True),
                       ("we;ird.py", "edit_path_not_path_shaped", True),      # a file, but not path-shaped
                       ("x.py\" # tail", "edit_path_not_path_shaped", True),
                       ("src/password.py", "edit_path_secret_shaped", True),  # a file the secret rule refuses
                       ("notes ghp_abcdefgh12345678.py", "edit_path_secret_shaped", True),
                       ("PLAINNAME", "edit_path_names_no_file", True),
                       ("gone/Makefile", "edit_path_names_no_file", True),
                       ("two words.py", "edit_path_names_no_file", True),
                       ("docs/free text here", "edit_path_names_no_file", False)]
            for path in kept:
                thread.edit(path, "edit")
            for path, _reason, _code in refused:
                thread.edit(path, "patch")
            for path in ("/etc/hosts", "~/x.py", "../x.py", "", str(root)):
                thread.edit(path, "write")
            thread.edit("/etc/passwd", "patch", outside="patch_path_outside_repo")
            thread.edit(None, "bash_diff")
            self.assertEqual([(fact["path"], fact["code"], fact.get("reason")) for fact in thread.facts], [
                ("src/app.py", True, None), ("src/app.py", True, None), ("a b.md", False, None),
                ("Makefile", True, None), ("src/gone.py", True, None), ("gone/deeper/new.test.ts", True, None),
                ("docs/gone.md", False, None),
                *[(None, code, "path_not_stored") for _path, _reason, code in refused],
                (None, False, None)])
            expected = {"edit_outside_repo": 5, "patch_path_outside_repo": 1}
            for _path, reason, _code in refused:
                expected[reason] = expected.get(reason, 0) + 1
            self.assertEqual(dict(thread.dropped), expected)

    def test_every_edit_source_goes_through_the_path_rule_and_stays_in_the_rates(self):
        """Requirement 5: Claude ``Edit``, ``Write``, ``MultiEdit``, ``NotebookEdit`` and ``bashEditDiff``
        paths, and Codex patch headers in a code cell and in a shell command that runs ``apply_patch``.
        A refused path costs the path only: the edit stays a code edit and a visible edit."""
        corpus = Corpus(self)
        rows = Rows("src").request("p1")
        for name, key in (("Edit", "file_path"), ("Write", "file_path"), ("MultiEdit", "file_path"),
                          ("NotebookEdit", "notebook_path")):
            rows.tool(name, {key: "<ROOT>/src/${PLANT}.py"})
            rows.tool(name, {key: f"<ROOT>/src/{name.lower()}.py"})
        rows.tool("Bash", {"command": "make gen"}, "OK", detail={"stdout": "", "stderr": "", "bashEditDiff": {
            "changedFiles": ["src/PLANT words here"], "createdFiles": ["<ROOT>/src/gen.py"],
            "deletedFiles": ["src/$(PLANT).py"]}})
        corpus.write("claude", "src.jsonl", rows.rows)
        shell = Rows("cx-src").meta().started("t1").patch("c1", "src/a.py")
        for call, command in (
                ("c2", "apply_patch <<'EOF'\n*** Begin Patch\n*** Add File: src/b.py\n+x\n"
                       "*** Update File: src/${PLANT}.py\n*** End Patch\nEOF"),
                ("c3", "cd src && apply_patch <<'EOF'\n*** Begin Patch\n*** Delete File: src/c.py\n*** End Patch\nEOF"),
                ("c4", "echo '*** Add File: src/quoted.py'; echo apply_patch")):
            shell.rows.append({"type": "response_item", "timestamp": shell.tick(), "payload": {
                "type": "function_call", "name": "exec_command", "call_id": call,
                "arguments": json.dumps({"cmd": command})}})
            shell.rows.append({"type": "response_item", "timestamp": shell.tick(), "payload": {
                "type": "function_call_output", "call_id": call,
                "output": "Wall time: 0.1 seconds\nProcess exited with code 0\nOutput:\n"}})
        shell.rows.append({"type": "response_item", "timestamp": shell.tick(), "payload": {
            "type": "custom_tool_call", "name": "exec", "status": "completed", "call_id": "c5", "input":
                "const p = `*** Begin Patch\n*** Add File: src/d.py\n+x\n*** End Patch`;\n"
                "await tools.exec_command({cmd: \"grep -c '*** Add File: src/quoted2.py' log.txt\"});\n"
                "text(await tools.apply_patch(p))"}})
        shell.rows.append({"type": "response_item", "timestamp": shell.tick(), "payload": {
            "type": "custom_tool_call_output", "call_id": "c5", "output": [
                {"type": "input_text", "text": "Script completed\nWall time 0.1 seconds\nOutput:\n"},
                {"type": "input_text", "text": "{}"}]}})
        # A header in the cell text, where only a shell command names the tool and does not run it.
        shell.rows.append({"type": "response_item", "timestamp": shell.tick(), "payload": {
            "type": "custom_tool_call", "name": "exec", "status": "completed", "call_id": "c6", "input":
                "const note = `*** Add File: src/quoted3.py`;\n"
                "text(await tools.exec_command({cmd: \"echo apply_patch\"}))"}})
        shell.rows.append({"type": "response_item", "timestamp": shell.tick(), "payload": {
            "type": "custom_tool_call_output", "call_id": "c6", "output": [
                {"type": "input_text", "text": "Script completed\nWall time 0.1 seconds\nOutput:\n"},
                {"type": "input_text", "text": "{}"}]}})
        corpus.write("codex", "rollout-src.jsonl", shell.rows)
        report = corpus.rates()
        claude, codex = corpus.records()
        self.assertEqual(pick(claude, "edit", "path", "code", "source", "reason"), [
            (None, True, "edit", "path_not_stored"), ("src/edit.py", True, "edit", None),
            (None, True, "write", "path_not_stored"), ("src/write.py", True, "write", None),
            (None, True, "multiedit", "path_not_stored"), ("src/multiedit.py", True, "multiedit", None),
            (None, True, "notebookedit", "path_not_stored"), ("src/notebookedit.py", True, "notebookedit", None),
            (None, True, "bash_diff", "path_not_stored"), ("src/gen.py", True, "bash_diff", None),
            (None, True, "bash_diff", "path_not_stored")])
        self.assertEqual(pick(codex, "edit", "path", "code", "reason"), [
            ("src/a.py", True, None), ("src/b.py", True, None), (None, True, "path_not_stored"),
            ("src/c.py", True, None), ("src/d.py", True, None)])
        counts = report["counts"]
        self.assertEqual(counts["claude"]["edit_path_not_path_shaped"], 5)
        self.assertEqual(counts["claude"]["edit_path_names_no_file"], 1)
        self.assertEqual(counts["claude"]["main.edits_path_not_stored"], 6)
        self.assertEqual(counts["claude"]["main.edits_unknown_path_set"], 0)
        self.assertEqual(counts["codex"]["edit_path_not_path_shaped"], 1)
        self.assertEqual(counts["codex"]["patch_header_not_a_patch"], 3)
        self.assertEqual(counts["codex"]["main.edits_path_not_stored"], 1)
        # No path is lost from the rates: every edit is a visible edit and a code edit.
        self.assertEqual(row(report["rates"]["claude"]["main"]["visible_edits"]), (11, 11))
        self.assertEqual(row(report["rates"]["codex"]["main"]["visible_edits"]), (5, 5))
        self.assertEqual(row(report["rates"]["claude"]["delegated_share"]), (0, 11))
        self.assertEqual(row(report["rates"]["codex"]["delegated_share"]), (0, 5))
        self.assertEqual(row(report["rates"]["claude"]["main"]["r1_turn_any"]), (1, 1))
        stored = "".join(json.dumps(record) for record in corpus.records())
        self.assertNotIn("PLANT", stored + corpus.output)
        self.assertNotIn("quoted", stored + corpus.output)


if __name__ == "__main__":
    unittest.main()
