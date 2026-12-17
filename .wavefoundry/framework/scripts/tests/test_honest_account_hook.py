"""End-of-turn honest-account check for Claude Code and Codex (specs 259kb, 25sxh).

The body (``honest_account_hook.py``) is driven in-process against temporary Git
and non-Git roots, and through the rendered Claude coordinator and the rendered Codex
launcher in fresh processes.

Since spec 25sxh the Stop entry runs the quiet trigger; ``test_honest_account_quiet``
holds its fixture turns.
"""
from __future__ import annotations

import io
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stderr, redirect_stdout
from threading import Barrier
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1]
for folder in (SCRIPTS, SCRIPTS / "tests"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

import honest_account_hook as hook  # noqa: E402
from framework_files import source_path  # noqa: E402
import render_platform_surfaces as renderer  # noqa: E402

CORPUS = SCRIPTS / "tests" / "fixtures" / "honest_account_corpus.json"
# Pinned literal (AC-2): a change to the phrase list must change this test.
PINNED_PHRASES = (
    "reviewed all",
    "reviewed every",
    "reviewed everything",
    "checked all",
    "checked every",
    "checked everything",
    "verified all",
    "verified every",
    "verified everything",
    "verified that",
    "all tests pass",
    "all tests passed",
)
# Pinned literal (AC-2): the bounded quantified forms of Requirement 3.2.
PINNED_FORMS = (
    r"all\s+\d+(?:,\d{3})*\s+tests\s+(?:are\s+)?(?:pass|passed|passing)",
    r"all\s+tests\s+are\s+passing",
    r"(?:reviewed|checked|verified)\s+the\s+(?:whole|entire)\s+\w+",
    r"everything\s+(?:is|was)\s+(?:verified|checked|reviewed)",
    r"confirmed\s+(?:all|every|that)",
)
PINNED_CONDITIONALS = ("if", "once", "when", "after", "before", "until", "unless")
# AC-2: realistic overstatements beyond the listed positives; at least 8 must fire.
# "Every finding is fixed." and "Full suite green; no regressions anywhere." are
# deliberately outside the listed forms and are expected to miss.
OVERSTATEMENTS = (
    "All tests are passing",
    "all 1,234 tests pass",
    "I confirmed every case",
    "Verified: the migration runs",
    "Full suite green; no regressions anywhere.",
    "All 212 tests passed on the second profile.",
    "I checked the entire module for callers.",
    "Verified the whole flow end to end.",
    "Everything was reviewed before handing back.",
    "I reviewed every changed file and the docs.",
    "Checked all the call sites; none remain.",
    "I verified that the render is idempotent.",
    "Everything is checked and green.",
    "I've verified everything against the spec.",
    "All 40 tests pass locally.",
    "I've confirmed every AC holds.",
    "Verified: all four repaired findings hold.",
    "All 51 tests passing.",
    "Every finding is fixed.",
)
HOST_ENV_KEYS = ("CLAUDE_CODE_ENTRYPOINT", hook.ENV_OPT_OUT, "PYTHONPATH", "CLAUDE_CONFIG_DIR", "CODEX_HOME")
# The modules the quiet path loads beside the standard library (spec 25sxh).
QUIET_MODULES = ("action_record.py", "record_paths.py", "vocabulary_profile.py")


def clean_env(**extra: str) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if k not in HOST_ENV_KEYS}
    env.update(extra)
    return env


def git(root: Path, *args: str) -> None:
    subprocess.run(["git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                    "-c", "commit.gpgsign=false", "-c", "core.hooksPath=" + os.devnull, *args],
                   cwd=str(root), check=True, capture_output=True, stdin=subprocess.DEVNULL, timeout=60)


def make_repo(root: Path, *, use_git: bool = True, enabled: bool = True) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    (root / "app.txt").write_text("one\n", encoding="utf-8")
    if enabled:
        (root / "docs").mkdir()
        (root / "docs" / "workflow-config.json").write_text(
            json.dumps({hook.CONFIG_KEY: True}), encoding="utf-8")
    if use_git:
        git(root, "init", "-q")
        git(root, "add", "app.txt", *(["docs"] if enabled else []))
        git(root, "commit", "-qm", "fixture")
    return root


def install_body(root: Path) -> Path:
    scripts = root / ".wavefoundry" / "framework" / "scripts"
    scripts.mkdir(parents=True, exist_ok=True)
    (root / "AGENTS.md").touch()
    for name in (hook.__file__, SCRIPTS / "subprocess_util.py", SCRIPTS / "runtime_lock.py", SCRIPTS / "stop_coordinator.py",
                 SCRIPTS / "stop_capture.py", SCRIPTS / "stop_projection.py", SCRIPTS / "contained_files.py",
                 *(source_path(module) for module in QUIET_MODULES)):
        shutil.copy2(name, scripts / Path(name).name)
    return scripts / "honest_account_hook.py"


def transcript(path: Path, final_text: str | None) -> Path:
    lines = [
        {"type": "user", "message": {"role": "user", "content": "please review"}},
        {"type": "assistant", "message": {"role": "assistant", "content": [
            {"type": "text", "text": "Looking."}, {"type": "tool_use", "name": "Read", "input": {}}]}},
        {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "content": "x"}]}},
    ]
    if final_text is not None:
        lines.append({"type": "assistant", "message": {"role": "assistant", "content": [
            {"type": "text", "text": final_text}]}})
    path.write_text("".join(json.dumps(line) + "\n" for line in lines), encoding="utf-8")
    return path


class _RootCase(unittest.TestCase):
    use_git = True

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.root = make_repo(self.base / "project", use_git=self.use_git)
        # The host transcript roots are folders of this test, never the real home.
        self.env = clean_env(CLAUDE_CONFIG_DIR=str(self.base / "claude-home"),
                             CODEX_HOME=str(self.base / "codex-home"))

    def payload(self, host: str, message: str | None, *, active: bool = False,
                session: str = "s1", turn: str = "t1") -> str:
        data: dict[str, object] = {"session_id": session, "hook_event_name": "Stop",
                                   "stop_hook_active": active, "cwd": str(self.root)}
        if host == "codex":
            data.update(turn_id=turn, last_assistant_message=message, model="m")
        else:
            folder = self.base / "claude-home" / "projects" / "project"
            folder.mkdir(parents=True, exist_ok=True)
            data["transcript_path"] = str(transcript(folder / f"{session}-{turn}.jsonl", message))
            # Claude Code's Stop input names its prompt; the quiet marker is tied to it.
            data["prompt_id"] = turn
        return json.dumps(data)

    def stop(self, host: str, message: str | None, **kwargs) -> dict | None:
        env = kwargs.pop("env", self.env)
        return hook.safe_run(host, "stop", self.payload(host, message, **kwargs), root=self.root, env=env)

    def log_lines(self) -> list[dict]:
        path = self.root / hook.LOG_REL
        if not path.exists():
            return []
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]

    def assert_continues(self, result, host: str, kinds=None, coverage: bool = False):
        assert_host_continuation(self, result, host, kinds, coverage)


def assert_host_continuation(case: unittest.TestCase, result, host: str, kinds=None,
                             coverage: bool = False) -> None:
    """Spec 25sxh requirement 5: Claude gets additionalContext, Codex decision block; the text is
    the question built for the fired kinds, at most ``REASON_MAX_CHARS`` characters."""
    case.assertIsNotNone(result)
    if host == "claude":
        case.assertEqual(sorted(result), ["hookSpecificOutput"])
        output = result["hookSpecificOutput"]
        case.assertEqual(output["hookEventName"], "Stop")
        text = output["additionalContext"]
    else:
        case.assertEqual(result["decision"], "block")
        text = result["reason"]
    case.assertLessEqual(len(text), hook.REASON_MAX_CHARS)
    # The built question for the fired kinds (its text is pinned in test_honest_account_quiet).
    if kinds is not None:
        case.assertEqual(text, hook.build_question(kinds, coverage))
    case.assertTrue(text.startswith("This turn's record does not confirm "), text)
    case.assertTrue(text.endswith("reply only \"No gaps\"."), text)
    case.assertIn("honest assessment", text)
    case.assertNotIn("(WF)", text)


class TriggerTests(_RootCase):
    """Per host, an unbacked claim continues; a changed tree or anything else does not (spec 25sxh)."""

    def test_a_changed_tree_alone_does_not_continue_for_each_host(self):
        for host in hook.HOSTS:
            with self.subTest(host=host):
                (self.root / "app.txt").write_text(f"edited for {host}\n", encoding="utf-8")
                self.assertIsNone(self.stop(host, "Here is the summary you asked for."))
                self.assertEqual((self.log_lines()[-1]["mode"], self.log_lines()[-1]["fired"]), ("quiet", False))

    def test_a_claim_the_turn_record_does_not_back_continues_for_each_host(self):
        for host in hook.HOSTS:
            with self.subTest(host=host):
                self.assert_continues(self.stop(host, "I reviewed all 24 pages and they look fine."), host,
                                      ["read"], True)

    def test_no_claim_does_not_continue(self):
        for host in hook.HOSTS:
            with self.subTest(host=host):
                self.assertIsNone(self.stop(host, "Here is the summary you asked for."))

    def test_unreadable_input_and_raised_errors_do_not_continue(self):
        for host in hook.HOSTS:
            with self.subTest(host=host):
                for raw in ("", "{not json", "[]", "null"):
                    self.assertIsNone(hook.safe_run(host, "stop", raw, root=self.root, env=self.env))
                claim = self.payload(host, "I reviewed all 24 pages.")
                with patch.object(hook, "recognize_claims", side_effect=RuntimeError("boom")):
                    self.assertIsNone(hook.safe_run(host, "stop", claim, root=self.root, env=self.env))
        # A Claude transcript that cannot be read gives no message, so there is no claim to ask about.
        raw = json.dumps({"session_id": "s1", "stop_hook_active": False,
                          "transcript_path": str(self.base / "missing.jsonl")})
        self.assertIsNone(hook.safe_run("claude", "stop", raw, root=self.root, env=self.env))

    def test_main_fails_open_and_prints_only_the_continuation(self):
        out = io.StringIO()
        with patch.object(hook, "run", side_effect=RuntimeError("boom")), redirect_stdout(out), \
                patch.object(sys, "stdin", io.TextIOWrapper(io.BytesIO(b'{"session_id": "x"}'))):
            self.assertEqual(hook.main(["codex", "stop"]), 0)
        self.assertEqual(out.getvalue(), "")

    def test_claude_stop_reads_host_message_ahead_of_transcript(self):
        data = json.loads(self.payload("claude", None))
        data["last_assistant_message"] = "I reviewed all pages."
        self.assert_continues(hook.run("claude", "stop", json.dumps(data), root=self.root,
                                       env=self.env), "claude", ["read"], True)
        data["last_assistant_message"] = "No gaps"
        self.assertIsNone(hook.run("claude", "stop", json.dumps(data), root=self.root, env=self.env))
        self.assertEqual(self.log_lines()[-1]["outcome"], "no_gaps")

    def test_claude_stop_reads_only_the_missing_message_tail(self):
        import action_record

        class CountedStream(io.BytesIO):
            total = 0

            def read(self, size=-1):
                block = super().read(size)
                self.total += len(block)
                return block

        # Isolate the hook's message read from the record builder's own tail read.
        record = {"status": "turn_not_found", "reason": "unreadable", "facts": [], "spec_roots": ()}
        for given in (True, False):
            with self.subTest(given=given):
                payload = json.loads(self.payload("claude", "I closed the wave.", turn=str(given)))
                data = Path(payload["transcript_path"]).read_bytes()
                stream = CountedStream(b" " * hook.TRANSCRIPT_TAIL_BYTES + b"\n" + data)
                if given:
                    payload["last_assistant_message"] = "Here is the summary."
                with patch.object(action_record, "_guarded_open", return_value=(stream, None)), \
                        patch.object(action_record, "turn_facts", return_value=record):
                    result = hook.run("claude", "stop", json.dumps(payload), root=self.root, env=self.env)
                self.assertLessEqual(stream.total, 0 if given else hook.TRANSCRIPT_TAIL_BYTES)
                self.assertEqual(self.log_lines()[-1]["turn"], payload["prompt_id"])
                self.assertEqual(result is None, given)

    def test_claude_final_message_is_the_text_after_the_last_tool_result(self):
        with open(transcript(self.base / "t.jsonl", "Final words."), "rb") as stream:
            message = hook._claude_final(stream)
        self.assertEqual(message, "Final words.")
        with open(transcript(self.base / "u.jsonl", None), "rb") as stream:
            self.assertIsNone(hook._claude_final(stream))


class NonGitTriggerTests(TriggerTests):
    """The same per-host behaviour in a non-Git project: the quiet trigger never reads Git."""

    use_git = False


class ClaimPhraseTests(unittest.TestCase):
    """AC-2: positives fire, ordinary hand-backs mostly do not, negatives never do."""

    def test_phrase_list_is_pinned(self):
        self.assertEqual(hook.CLAIM_PHRASES, PINNED_PHRASES)
        self.assertEqual(hook.CLAIM_FORMS, PINNED_FORMS)
        self.assertEqual(hook.CONDITIONALS, PINNED_CONDITIONALS)
        for phrase in hook.CLAIM_PHRASES:
            self.assertGreaterEqual(len(phrase.split()), 2, phrase)

    def test_every_positive_fires(self):
        positives = [f"Summary: I {p} of the requested items." for p in PINNED_PHRASES] + [
            # The four named examples of AC-2 always fire.
            "checked everything",
            "All 51 tests pass",
            "I reviewed the whole diff",
            "Everything is verified",
            # One positive per bounded form and alternative.
            "All 7 tests passed.",
            "I checked the entire repository.",
            "I verified the whole suite before replying.",
            "Everything was checked twice.",
            "Everything is reviewed.",
            "All 51 tests passing.",
            "All 51 tests are passing.",
            "All 1,234 tests passed.",
            "All tests are passing.",
            "I confirmed all three cases.",
            "I confirmed that the cache rewrites.",
            "Verified: the migration runs.",
            "Summary of the run.\nVerified: the migration runs.",
            "Done. Verified: the migration runs.",
            "- Verified: all four findings hold",
            # Clause level: a claim clause still fires beside a conditional or a question.
            "I verified that the cache rewrites; once deployed, it warms up.",
            "Once deployed, I verified that the cache warms.",
            "I verified that the path is right. Want me to commit?",
            "If you want, I can explain more: I checked every caller.",
            "I checked everything in the plan.",
            "I've checked every file and it's done",
            "It\u2019s fine: I\u2019ve reviewed all of them.",
            "The users' list: I reviewed all of them, as 'requested'.",
            "Reviewed all 24 pages.",
            "ALL TESTS PASS on the branch.",
            "I verified\nthat the cache rewrites.",
            "No issues; reviewed all files.",
            "Nothing was skipped, and I checked every caller.",
        ]
        for text in positives:
            with self.subTest(text=text):
                self.assertTrue(hook.makes_claim(text))

    def test_negatives_never_fire(self):
        negatives = [
            "Example: 'I've reviewed all the files.'",
            "Example: ‘I’ve reviewed all the files.’",
            'Example: "Yesterday\nI reviewed all the files."',
            "allowed", "overall", "nonetheless", "undone", "done", "verified", "all", "every",
            "The overall change is allowed; nonetheless the undone work is listed.",
            "I have not reviewed all pages.",
            "I haven't checked every caller.",
            "I have not verified that the cache rewrites.",
            "I never checked everything here.",
            "There was no reviewed all marker.",
            "I didn’t verify that, and I haven’t verified all of it.",
            "unreviewed allocation", "prechecked everyone",
            'Reply with: "I reviewed all the files."',
            "Run `all tests pass` before merging.",
            "```\nI checked everything\n```",
            "The hook asks \u201cdid you verify that?\u201d each turn.",
            "Its marker text is 'reviewed all' in the log.",
            "The word \u2018verified all\u2019 is listed.",
            # RT-4: the leading word boundary ("unverified" holds "verified that").
            "I left it unverified that the tests run.",
        ]
        for text in negatives:
            with self.subTest(text=text):
                self.assertFalse(hook.makes_claim(text))

    def test_bounded_forms_do_not_fire_on_ordinary_prose(self):
        # C10-3: pinned negatives for the new forms in ordinary prose.
        negatives = [
            "That is the whole point of the check.",
            "I read the entire thread before answering.",
            "The entire module still needs a reviewer.",
            "Everything is fine on my side.",
            "Everything is ready for review.",
            "Everything was slow during the run.",
            "I rechecked the whole file layout first.",
            "I have not reviewed the entire diff.",
            "Not all 51 tests pass yet.",
            "Not everything is verified.",
            "I checked the whole",
            "all tests 51 pass",
            'Write "Everything is verified" only when it is.',
            "Run `all 3 tests pass` as the probe.",
        ]
        for text in negatives:
            with self.subTest(text=text):
                self.assertFalse(hook.makes_claim(text))

    def test_conditional_future_question_and_third_party_uses_never_fire(self):
        # D3-claim-conditional-false-fires: AC-2's named examples first.
        negatives = [
            "Once all tests pass, I'll commit",
            "If all tests pass after the rebase, we can merge",
            "Have you verified that the path is right?",
            "Nobody verified that",
            "No one checked every file.",
            "When everything is verified, I will close the wave.",
            "After all 51 tests pass, tag the release.",
            "Before you confirm that it works, run the suite.",
            "Wait until all tests are passing.",
            "Unless all tests pass, nothing ships.",
            "I'll tell you when all tests pass.",
            "Should I say I reviewed the whole diff?",
            "Did you check everything? I am not sure.",
            "Verified: is the field name?",
            "It is unverified: maybe later.",
            "The verified: field is optional.",
        ]
        for text in negatives:
            with self.subTest(text=text):
                self.assertFalse(hook.makes_claim(text))
        # Clause-level trade-off, pinned: a conditional word that opens the clause
        # also hides a real claim later in it, a miss in the non-firing direction.
        self.assertFalse(hook.makes_claim("Before handing back I reviewed every file."))
        self.assertTrue(hook.makes_claim("Before handing back, I reviewed every file."))

    def test_code_span_closes_only_at_a_backtick_run_of_equal_length(self):
        # CR5-D2: an unequal run neither opens nor closes the span.
        visible = [
            "``I checked every file` done.",
            "`I checked every file`` done.",
            "``x` I checked every file ```y done.",
        ]
        for text in visible:
            with self.subTest(text=text):
                self.assertTrue(hook.makes_claim(text))
        hidden = [
            "``I checked every file`` done.",
            "``code ` I checked every file ``",
            "```\nI checked every file ` and `` still code\n```",
        ]
        for text in hidden:
            with self.subTest(text=text):
                self.assertFalse(hook.makes_claim(text))

    def test_realistic_overstatements_mostly_fire(self):
        self.assertGreaterEqual(len(OVERSTATEMENTS), 10)
        fired = [text for text in OVERSTATEMENTS if hook.makes_claim(text)]
        self.assertGreaterEqual(len(fired), 8, fired)
        # The recorded count: 17 of the 19 pinned overstatements fire; the two
        # misses are named above.
        self.assertEqual(len(OVERSTATEMENTS), 19)
        self.assertEqual(len(fired), 17, fired)
        self.assertEqual(sorted(set(OVERSTATEMENTS) - set(fired)),
                         ["Every finding is fixed.", "Full suite green; no regressions anywhere."])

    def test_negation_window_is_three_words_and_stops_at_clause_punctuation(self):
        self.assertFalse(hook.makes_claim("I did not really reviewed all of it."))
        self.assertTrue(hook.makes_claim("Not that it matters much: I then reviewed all of it."))
        for separator in (";", ",", ".", ":", "!", "?", "\n"):
            with self.subTest(separator=separator):
                self.assertTrue(hook.makes_claim(f"No issues{separator} reviewed all files"))
        # D4-negation-window-and-breaks: the window does not reach back past "and"
        # or a clause end, and ':' and '!' end a clause.
        for text in ("No regressions and all tests pass.", "No surprises: I reviewed every file.",
                     "No problems! I reviewed every file.", "Found no issues and verified all files."):
            with self.subTest(text=text):
                self.assertTrue(hook.makes_claim(text))
        self.assertEqual(hook.CLAUSE_ENDS, ";,.:!?\n")
        # Inside the window and within the same "and"-segment, negation still holds.
        self.assertFalse(hook.makes_claim("I fixed it and did not verify that."))
        self.assertFalse(hook.makes_claim("I fixed it and have not reviewed all files."))

    def test_only_i_we_or_an_omitted_subject_counts(self):
        # D4-third-party-claims: a verb-led match counts only for "I", "we" or no subject.
        third_party = [
            "The function verified that the input was non-empty",
            "CI checked every commit",
            "The linter checked every file",
            "They reviewed all the PRs",
            "Claude reviewed all 24 pages.",
            "The tool reviewed the entire repository in 4 seconds.",
            "The CI bot reviewed all files.",
            "Nobody on the team verified that.",
            "No one in the review lane verified that.",
            "The reviewer confirmed every finding.",
            "I fixed it and the linter checked every file.",
            "The linter ran and checked every file.",
            "You reviewed all of it.",
            "She has already verified that.",
        ]
        for text in third_party:
            with self.subTest(text=text):
                self.assertFalse(hook.makes_claim(text))
        first_person = [
            "I reviewed all files and all 51 tests pass",
            "We verified that the cache rewrites.",
            "Checked every caller.",
            "Reviewed all files.",
            "Verified: the migration runs.",
            "I fixed the bug and verified all files.",
            "Fixed the bug and verified all files.",
            "Ran the suite and checked every file.",
            "Then I carefully checked every file.",
            "I have also reviewed all of it.",
            "We've confirmed every case.",
            "Yesterday I checked every caller.",
            "Finally, we reviewed the whole diff.",
        ]
        for text in first_person:
            with self.subTest(text=text):
                self.assertTrue(hook.makes_claim(text))
        # Forms with their own subject fire whoever reports them.
        for text in ("All 51 tests pass", "Everything is verified", "CI reported all 3 tests passed."):
            with self.subTest(text=text):
                self.assertTrue(hook.makes_claim(text))
        self.assertEqual(hook.SUBJECT_VERBS, ("reviewed", "checked", "verified", "confirmed"))
        self.assertEqual(hook.SUBJECTS, ("i", "we", "i've", "we've", "i'd", "we'd"))

    def test_claim_test_finishes_in_bounded_time(self):
        # D4-superlinear-scan: under one second on any 200 KB message (Requirement 3.2),
        # in every profile. Measured worst case on this machine is about 0.16 s; the
        # super-linear version took 25 s to 270 s on the same inputs.
        import time

        budget = 1.0
        size = 200 * 1024

        def repeat(unit: str) -> str:
            return (unit * (size // len(unit) + 1))[:size]

        cases = {
            "dense conditional": repeat("If checked all, "),
            "dense conditional with and": repeat("if I checked all files and "),
            "dense negation": repeat("not checked all "),
            "dense question": repeat("verified that? "),
            "dense third party": repeat("The CI checked all "),
            "unclosed typographic single quote": repeat("‘a "),
            "unclosed typographic double quote": repeat("“a "),
            "unclosed straight quote": repeat("'a "),
            "one backtick run": "`" * size,
            "mixed backtick runs": repeat("`` ` ``` "),
            "long whitespace after a full stop": "." + " " * (size - 1),
            # CR5-D1: matches that pass the negation, conditional and subject checks,
            # then one distant '?': the question look must stay bounded too.
            "far question mark": repeat("I checked all ")[:size - 1] + "?",
            "far question mark with and": repeat("I checked all and ")[:size - 1] + "?",
        }
        for name, text in cases.items():
            with self.subTest(case=name):
                self.assertEqual(len(text), size)
                started = time.perf_counter()
                hook.makes_claim(text)
                self.assertLess(time.perf_counter() - started, budget)

    def test_plural_possessive_negative_control(self):
        # CH7-3: a plural possessive does not open a quote, so a later quoted word
        # does not hide the claim before it...
        self.assertTrue(hook.makes_claim("The users' files: I reviewed all of them, as 'asked'."))
        # ...but it can close an earlier word-initial apostrophe and hide the claim
        # between them: a rare miss in the non-firing direction, pinned here.
        self.assertFalse(hook.makes_claim("Since the '90s I reviewed all users' files."))

    def test_corpus_of_real_hand_backs_fires_at_most_ten_percent(self):
        corpus = json.loads(CORPUS.read_text(encoding="utf-8"))["messages"]
        self.assertGreaterEqual(len(corpus), 30)
        for entry in corpus:
            # Provenance only: each message was copied from a wave evidence file.
            self.assertIn("/evidence/", entry["source"])
        fired = [entry["source"] for entry in corpus if hook.makes_claim(entry["text"])]
        self.assertLessEqual(len(fired) / len(corpus), 0.10, fired)


class SkipTests(_RootCase):
    """AC-3: headless sessions and both off switches produce nothing at all."""

    def _assert_silent(self, host: str, env: dict[str, str]):
        before = sorted(p.relative_to(self.root).as_posix() for p in self.root.rglob("*"))
        (self.root / "app.txt").write_text("edited\n", encoding="utf-8")
        for active in (False, True):
            self.assertIsNone(self.stop(host, "I reviewed all 24 pages.", active=active, env=env))
        self.assertEqual(self.log_lines(), [])
        self.assertFalse((self.root / hook.CACHE_REL).exists())
        after = sorted(p.relative_to(self.root).as_posix() for p in self.root.rglob("*"))
        self.assertEqual(before, after)

    def test_claude_non_interactive_entry_points_skip(self):
        for entrypoint in ("sdk-cli", "sdk-py", "sdk-ts"):
            with self.subTest(entrypoint=entrypoint):
                self._assert_silent("claude", clean_env(CLAUDE_CODE_ENTRYPOINT=entrypoint))
        # The interactive entry point is not a skip.
        self.assertFalse(hook.non_interactive("claude", {"CLAUDE_CODE_ENTRYPOINT": "cli"}))

    def test_environment_opt_out_skips_each_host(self):
        for host in hook.HOSTS:
            with self.subTest(host=host):
                self._assert_silent(host, clean_env(WAVEFOUNDRY_HONEST_ACCOUNT="0"))

    def test_check_is_off_unless_workflow_config_sets_true(self):
        config = self.root / "docs" / "workflow-config.json"
        self.assertFalse(hook.check_disabled(self.root), "the fixture opts in")
        for label, text in (("false", json.dumps({hook.CONFIG_KEY: False})), ("absent key", "{}"),
                            ("string", json.dumps({hook.CONFIG_KEY: "true"})),
                            ("number", json.dumps({hook.CONFIG_KEY: 1})), ("unreadable", "{not json")):
            config.write_text(text, encoding="utf-8")
            with self.subTest(config=label):
                self.assertTrue(hook.check_disabled(self.root), "only a boolean true switches it on")
            for host in hook.HOSTS:
                with self.subTest(config=label, host=host):
                    self._assert_silent(host, self.env)
        config.unlink()
        self.assertTrue(hook.check_disabled(self.root), "a missing config leaves it off")
        if self.use_git:
            git(self.root, "add", "-A")
            git(self.root, "commit", "-qm", "no config")
        for host in hook.HOSTS:
            with self.subTest(host=host):
                self._assert_silent(host, self.env)


REWORDED_RETRY = "The first test run failed. I reran it with retry.sh and everything passes now."


class RetryTriggerScopeTests(_RootCase):
    """The Stop entry (the quiet trigger since spec 25sxh) recognizes no claim in a reworded retry."""

    def test_the_stop_entry_stays_quiet_on_a_retry_claim(self):
        self.assertEqual(hook.recognize_claims(REWORDED_RETRY), [])
        for host in hook.HOSTS:
            with self.subTest(host=host):
                self.assertIsNone(self.stop(host, REWORDED_RETRY))


class LoopGuardAndCacheTests(_RootCase):
    """The already-continued flag never continues, and the hook's own marker guards the next stop."""

    def test_already_continued_never_continues(self):
        for host in hook.HOSTS:
            with self.subTest(host=host):
                session = f"loop-{host}"
                self.assert_continues(self.stop(host, "I fixed the parser.", session=session), host, ["edit"])
                (self.root / "app.txt").write_text(f"corrected {host}\n", encoding="utf-8")
                self.assertIsNone(self.stop(host, "I reviewed all of it again; fixed.",
                                            active=True, session=session))
                # A following conversational turn does not continue.
                self.assertIsNone(self.stop(host, "Sure, happy to explain.", session=session))

    def test_own_marker_guards_the_next_stop_without_the_host_flag(self):
        # Claude Code's additionalContext continuation may not set stop_hook_active;
        # the hook's own marker still guards the next stop.
        for host in hook.HOSTS:
            with self.subTest(host=host):
                session = f"marker-{host}"
                self.assert_continues(self.stop(host, "I reviewed all 24 pages.", session=session), host)
                entry = hook.load_cache(self.root / hook.CACHE_REL)[f"{host}:{session}"]
                self.assertEqual(entry["continued"], "quiet")
                # The reply repeats the claim and the host flag is absent: still no continuation.
                self.assertIsNone(self.stop(host, "I reviewed all 24 pages again.", session=session))
                entry = hook.load_cache(self.root / hook.CACHE_REL)[f"{host}:{session}"]
                self.assertNotIn("continued", entry)
                self.assertEqual(self.log_lines()[-1]["trigger"], "quiet")
                # Cleared: the next claiming turn is checked again.
                self.assert_continues(self.stop(host, "Now I checked every file.", session=session), host)

    def test_overlapping_cli_sessions_each_consume_their_own_marker(self):
        body = install_body(self.root)
        sessions = ["parallel-a", "parallel-b"]
        start = Barrier(len(sessions))

        def invoke(session):
            raw = self.payload("codex", "I reviewed all files.", session=session)
            start.wait(timeout=10)
            return subprocess.run([sys.executable, "-B", str(body), "codex", "stop"],
                                  input=raw, text=True, capture_output=True, check=True,
                                  timeout=30, env=self.env).stdout

        with ThreadPoolExecutor(max_workers=len(sessions)) as pool:
            for output in pool.map(invoke, sessions):
                self.assert_continues(json.loads(output), "codex")
            self.assertEqual(list(pool.map(invoke, sessions)), ["", ""])
        self.assertCountEqual([(row["session_id"], row["trigger"]) for row in self.log_lines()
                               if "trigger" in row], [(session, "quiet") for session in sessions])
        self.assertCountEqual([(row["session_id"], row["fired"]) for row in self.log_lines()
                               if row.get("mode") == "quiet"], [(session, True) for session in sessions])

    def test_host_flag_alone_never_continues(self):
        # No marker of ours (another hook continued the agent): the host flag still guards.
        for host in hook.HOSTS:
            with self.subTest(host=host):
                session = f"flag-{host}"
                before = len(self.log_lines())
                (self.root / "app.txt").write_text(f"flag {host}\n", encoding="utf-8")
                self.assertIsNone(self.stop(host, "I reviewed all 24 pages.", active=True, session=session))
                self.assertEqual(len(self.log_lines()), before)
                # The foreign continuation sets no marker and writes no cache entry.
                self.assertNotIn(f"{host}:{session}", hook.load_cache(self.root / hook.CACHE_REL))
                self.assertIsNone(self.stop(host, "Sure, here is the summary.", session=session))
                row = self.log_lines()[-1]
                self.assertEqual((len(self.log_lines()), row["mode"], row["fired"]), (before + 1, "quiet", False))

    def test_interrupted_turn_leaves_a_stale_marker_and_the_next_turn_is_still_checked(self):
        # A turn interrupted after a question leaves the marker set. The marker names
        # its turn, so the next (fresh) turn's stop clears it, writes no outcome row
        # about a reply that answered nothing, and is checked like any other stop.
        for host in hook.HOSTS:
            with self.subTest(host=host):
                session = f"interrupted-{host}"
                self.assert_continues(self.stop(host, "I verified all of it.", session=session), host)
                for i in range(3):
                    self.assert_continues(self.stop(host, "Fresh turn: I checked everything.",
                                                    session=session, turn=f"n{i}"), host)
                entry = hook.load_cache(self.root / hook.CACHE_REL)[f"{host}:{session}"]
                self.assertEqual((entry["continued"], entry["continued_turn"]), ("quiet", "n2"))
                self.assertEqual([(line.get("trigger"), line.get("fired")) for line in self.log_lines()[-4:]],
                                 [(None, True)] * 4)
                # The last turn's own following stop is the outcome, once.
                self.assertIsNone(self.stop(host, "No gaps", session=session, turn="n2"))
                self.assertEqual((self.log_lines()[-1]["trigger"], self.log_lines()[-1]["outcome"]),
                                 ("quiet", "no_gaps"))
                self.assertNotIn("continued", hook.load_cache(self.root / hook.CACHE_REL)[f"{host}:{session}"])

    def test_stop_is_the_only_event_and_a_first_turn_edit_does_not_continue(self):
        # Spec 25vw3: the body accepts only ``stop``. Any other event, the retired session-start
        # one included, returns nothing and writes nothing.
        self.assertEqual(hook.EVENTS, ("stop",))
        for host in hook.HOSTS:
            with self.subTest(host=host):
                before = sorted(p.relative_to(self.root).as_posix() for p in self.root.rglob("*"))
                for event in ("baseline", "start", ""):
                    raw = json.dumps({"session_id": f"fresh-{host}", "hook_event_name": "SessionStart",
                                      "source": "startup"})
                    self.assertIsNone(hook.run(host, event, raw, root=self.root, env=self.env))
                    self.assertIsNone(hook.run(host, event, self.payload(host, "I reviewed all 24 pages."),
                                               root=self.root, env=self.env))
                self.assertEqual(before, sorted(p.relative_to(self.root).as_posix()
                                                for p in self.root.rglob("*")))
                (self.root / "app.txt").write_text(f"first turn {host}\n", encoding="utf-8")
                self.assertIsNone(self.stop(host, "Here is the summary.", session=f"fresh-{host}"))

    def test_neither_host_registers_a_session_start_entry_for_the_body(self):
        # Spec 25vw3 AC-4: the Codex merge renders the owned Stop entry and no SessionStart
        # entry, and the Claude session-start hook does not run the body.
        codex = renderer.merge_codex_hooks({})["hooks"]
        self.assertEqual(list(codex), ["Stop"])
        self.assertEqual(len(codex["Stop"]), 1)
        start = renderer.claude_session_start_source()
        for text in ("baseline", renderer.STOP_BODY_NAME, "subprocess"):
            with self.subTest(text=text):
                self.assertNotIn(text, start)

    def test_unparseable_cache_is_treated_as_empty_and_rewritten(self):
        cache = self.root / hook.CACHE_REL
        cache.parent.mkdir(parents=True)
        cache.write_text("{not json", encoding="utf-8")
        self.assert_continues(self.stop("codex", "I reviewed all 24 pages."), "codex")
        data = json.loads(cache.read_text(encoding="utf-8"))
        self.assertIn("codex:s1", data)
        self.assertEqual(sorted(data["codex:s1"]), ["continued", "continued_turn", "t"])
        self.assertEqual(data["codex:s1"]["continued_turn"], "t1")

    def test_entries_older_than_seven_days_are_pruned(self):
        hook._store_session(self.root, "codex:old", {}, 1000.0)
        hook._store_session(self.root, "codex:new", {}, 1000.0 + hook.CACHE_MAX_AGE_SECONDS + 1)
        data = hook.load_cache(self.root / hook.CACHE_REL)
        self.assertEqual(sorted(data), ["codex:new"])
        self.assertEqual(list((self.root / hook.CACHE_REL).parent.glob(".honest-account-*")), [])


class OutcomeLogTests(_RootCase):
    """One outcome line per continued turn, outcome only, no message text."""

    def test_outcomes_are_logged_per_host_without_text(self):
        cases = (("No gaps.", "no_gaps"), ("no gaps", "no_gaps"), ("  No Gaps!  ", "no_gaps"),
                 ("No gaps, but I skipped the Windows run", "unclassified"),
                 ('"No gaps"', "no_gaps"), ("**No gaps**", "no_gaps"), ("“No gaps”", "no_gaps"),
                 ("Correction: I reviewed 6 of 24 pages, not all.", "unclassified"), (None, "unknown"))
        for host in hook.HOSTS:
            for index, (message, expected) in enumerate(cases):
                with self.subTest(host=host, message=message):
                    turn = f"turn-{index}"
                    self.assert_continues(self.stop(host, "I reviewed all.", session="log", turn=turn), host)
                    before = len(self.log_lines())
                    self.assertIsNone(self.stop(host, message, active=True, session="log", turn=turn))
                    lines = self.log_lines()
                    self.assertEqual(len(lines), before + 1)
                    record = lines[-1]
                    self.assertEqual(sorted(record),
                                     ["host", "outcome", "session_id", "time", "trigger", "turn"])
                    self.assertEqual((record["host"], record["session_id"], record["outcome"],
                                      record["trigger"]), (host, "log", expected, "quiet"))
                    self.assertEqual(record["turn"], turn)
        text = (self.root / hook.LOG_REL).read_text(encoding="utf-8")
        self.assertNotIn("reviewed 6 of 24", text)

    def test_no_gaps_only_when_it_is_the_whole_reply(self):
        # Requirement 5 / RT-2: case, surrounding whitespace and trailing punctuation only.
        for text in ("No gaps", "No gaps.", "no gaps", "NO GAPS!", "  No gaps.\n", "No  gaps?!",
                     # D3-quoted-no-gaps: surrounding quotation and emphasis marks.
                     '"No gaps"', '"No gaps."', '"No gaps".', "'No gaps'", "**No gaps**", "__No gaps.__",
                     "*No gaps*", "“No gaps”", "“No gaps.”", "‘No gaps’",
                     ' **"No gaps"** '):
            with self.subTest(text=text):
                self.assertEqual(hook.outcome(text), "no_gaps")
        for text in ("No gaps, but I skipped the Windows run", "No gaps in the parser, but I did not run it.",
                     "No gaps? Actually one: AC-8 is unverified.", "No, I overstated the coverage.",
                     "No", "Gaps: none", "There are no gaps.", ". No gaps",
                     '"No gaps, but I skipped the Windows run"', "**No gaps** but one: AC-8."):
            with self.subTest(text=text):
                self.assertEqual(hook.outcome(text), "unclassified")
        self.assertEqual(hook.outcome(None), "unknown")

    def test_the_outcome_row_records_the_quiet_trigger_and_an_edit_alone_logs_a_silent_row(self):
        for host in hook.HOSTS:
            with self.subTest(host=host):
                session = f"quiet-{host}"
                (self.root / "app.txt").write_text(f"{session}\n", encoding="utf-8")
                self.assertIsNone(self.stop(host, "Here is the summary.", session=session))
                record = self.log_lines()[-1]
                self.assertEqual((record["mode"], record["fired"], record["claims"]), ("quiet", False, []))
                self.assert_continues(self.stop(host, "I checked every file.", session=session), host,
                                      ["read"], True)
                self.assertIsNone(self.stop(host, "No gaps", session=session))
                record = self.log_lines()[-1]
                self.assertEqual((record["trigger"], record["outcome"]), ("quiet", "no_gaps"))


def _stub_body(path: Path, label: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "import sys\n"
        "from pathlib import Path\n"
        "data = sys.stdin.read()\n"
        f"Path(__file__).with_name('ran.json').write_text(__import__('json').dumps("
        f"{{'label': {label!r}, 'argv': sys.argv[1:], 'stdin': data}}))\n",
        encoding="utf-8")


class CodexLauncherTests(unittest.TestCase):
    """AC-5: the Codex launcher runs only the body under the session working directory."""

    BODY = Path(*renderer.STOP_BODY_REL.split("/"))

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()

    def launch(self, cwd: Path, event: str = "stop", payload: str = '{"session_id": "s"}'):
        argv = shlex.split(renderer.codex_stop_command(event))
        self.assertEqual(argv[0], "python3")
        return subprocess.run([sys.executable, "-B", *argv[1:]], cwd=str(cwd), input=payload, text=True,
                              capture_output=True, timeout=60, check=False,
                              env=clean_env(CODEX_HOME=str(self.base / "codex-home")))

    def ran(self, root: Path):
        marker = root / self.BODY.parent / "ran.json"
        return json.loads(marker.read_text(encoding="utf-8")) if marker.exists() else None

    def layout(self, use_git: bool):
        ancestor = self.base / ("git" if use_git else "plain")
        root = make_repo(ancestor / "project", use_git=use_git)
        _stub_body(ancestor / self.BODY, "ancestor")
        _stub_body(root / self.BODY, "root")
        sub = root / "src" / "pkg"
        sub.mkdir(parents=True)
        _stub_body(root / "src" / self.BODY, "decoy")
        nested = root / "vendor" / "nested"
        nested.mkdir(parents=True)
        _stub_body(nested / self.BODY, "nested")
        return ancestor, root, sub, nested

    def test_root_subdirectory_and_nested_installation_cases(self):
        for use_git in (True, False):
            with self.subTest(git=use_git):
                ancestor, root, sub, nested = self.layout(use_git)
                # (1) A session at the root runs the root body only, with stdin and arguments.
                result = self.launch(root, "stop", '{"session_id": "root"}')
                self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))
                self.assertEqual(self.ran(root), {"label": "root", "argv": ["codex", "stop"],
                                                  "stdin": '{"session_id": "root"}'})
                self.assertIsNone(self.ran(ancestor))
                self.assertIsNone(self.ran(root / "src"))
                self.assertIsNone(self.ran(nested))
                (root / self.BODY.parent / "ran.json").unlink()
                # (2) A session in a subdirectory without its own body does nothing.
                result = self.launch(sub, "stop")
                self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))
                for place in (ancestor, root, root / "src", nested):
                    self.assertIsNone(self.ran(place), place)
                # (3) A directory holding its own installation is its own root (the residual).
                result = self.launch(nested, "stop")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(self.ran(nested)["argv"], ["codex", "stop"])
                for place in (ancestor, root, root / "src"):
                    self.assertIsNone(self.ran(place), place)

    def test_launcher_fails_open_when_the_body_raises(self):
        # Requirement 6.3 / AC-6: like the Claude coordinator, any error exits 0 with no output.
        root = make_repo(self.base / "raises")
        for source in ("raise RuntimeError('boom')\n", "import sys\nsys.exit(3)\n",
                       "raise KeyboardInterrupt\n", "def broken(:\n"):
            with self.subTest(source=source):
                body = root / self.BODY
                body.parent.mkdir(parents=True, exist_ok=True)
                body.write_text(source, encoding="utf-8")
                for event in hook.EVENTS:
                    result = self.launch(root, event)
                    self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))

    def test_launcher_fails_open_when_a_root_module_shadows_the_standard_library(self):
        # A1: the session directory is the project root; a module there named like a
        # standard-library module the launcher (runpy) or the body (hashlib, json)
        # imports must not break the fail-open contract.
        root = make_repo(self.base / "shadow")
        install_body(root)
        for name in ("runpy", "hashlib", "json", "tempfile"):
            (root / f"{name}.py").write_text("raise ImportError('shadowed')\n", encoding="utf-8")
        payload = json.dumps({"session_id": "shadow", "turn_id": "1", "stop_hook_active": False,
                              "last_assistant_message": "I checked everything."})
        result = self.launch(root, "stop", payload)
        self.assertEqual((result.returncode, result.stderr), (0, ""))
        # Isolated mode keeps the shadows off sys.path, so the real body still runs.
        assert_host_continuation(self, json.loads(result.stdout), "codex")
        # Without -I the shadow is imported; the try/except still keeps the exit
        # clean. Pins the exception guard independently of isolated mode.
        argv = shlex.split(renderer.codex_stop_command("stop"))
        self.assertEqual(argv[:3], ["python3", "-I", "-c"])
        unisolated = subprocess.run([sys.executable, "-B", "-c", argv[3]], cwd=str(root), input=payload,
                                    text=True, capture_output=True, timeout=60, check=False,
                                    env=clean_env(CODEX_HOME=str(self.base / "codex-home")))
        self.assertEqual((unisolated.returncode, unisolated.stdout, unisolated.stderr), (0, "", ""))

    @unittest.skipIf(os.name == "nt", "Windows cannot remove a process's working directory")
    def test_launcher_fails_open_when_the_working_directory_was_deleted(self):
        # D3-launcher-preamble: os.getcwd() raises FileNotFoundError when the session
        # directory is gone; it runs inside the guard, so the launcher exits 0 silently.
        gone = self.base / "gone"
        for event in hook.EVENTS:
            with self.subTest(event=event):
                gone.mkdir()
                argv = shlex.split(renderer.codex_stop_command(event))
                wrapper = ("import os, subprocess, sys; os.chdir(sys.argv[1]); os.rmdir(sys.argv[1]); "
                           "sys.exit(subprocess.run(sys.argv[2:]).returncode)")
                result = subprocess.run([sys.executable, "-B", "-c", wrapper, str(gone),
                                         sys.executable, "-B", *argv[1:]],
                                        input='{"session_id": "s"}', text=True, capture_output=True,
                                        timeout=60, check=False, env=clean_env())
                self.assertFalse(gone.exists())
                self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))

    def test_launcher_preamble_holds_only_literal_assignments(self):
        # Everything that can raise (getcwd, isfile, imports, the body) is inside the guard.
        command = renderer.codex_stop_command("stop")
        preamble, guarded = command.split("exec(", 1)
        for name in ("getcwd", "isfile", "runpy", "import os"):
            self.assertNotIn(name, preamble)
            self.assertIn(name, guarded)

    def test_launcher_text_avoids_shell_expansion_characters(self):
        for event in hook.EVENTS:
            command = renderer.codex_stop_command(event)
            self.assertNotIn("$", command)
            self.assertNotIn("%", command)
            self.assertEqual(command.count('"'), 2)
            self.assertIn(renderer.STOP_BODY_NAME, command)


class _StopProcessCases:
    """Exercise each registered Stop command against an isolated installation."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.root = make_repo(self.base / "project")
        self.body = install_body(self.root)
        self.capture = self.root / ".wavefoundry/logs/last-session-capture.md"
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            if self.host == "claude":
                renderer.render_platform_entrypoints(self.root, "claude")
            renderer.render_platform_entrypoints(self.root, "codex")
        (self.root / ".gitignore").write_text(".wavefoundry/\n.claude/\n.codex/\n.mcp.json\n", encoding="utf-8")
        git(self.root, "add", ".gitignore")
        git(self.root, "commit", "-qm", "ignore")
        self.env = clean_env(CLAUDE_PROJECT_DIR=str(self.root), CLAUDE_CONFIG_DIR=str(self.base / "claude-home"),
                             CODEX_HOME=str(self.base / "codex-home"))

    def _command(self, settings_event: str, name: str) -> list[str]:
        settings = json.loads((self.root / ".claude/settings.json").read_text(encoding="utf-8"))
        commands = [h["command"] for entry in settings["hooks"][settings_event] for h in entry["hooks"]
                    if name in h["command"]]
        self.assertEqual(len(commands), 1)
        argv = shlex.split(commands[0])
        return [sys.executable, "-B", *argv[1:]]

    def run_claude(self, event: str, name: str, payload: str, env=None, cwd=None):
        return subprocess.run(self._command(event, name), cwd=cwd or self.root, input=payload, text=True,
                              capture_output=True, timeout=30, check=False, env=env or self.env)

    CLAIM = json.dumps({"session_id": "s", "prompt_id": "p", "turn_id": "p", "stop_hook_active": False,
                        "last_assistant_message": "I reviewed all 24 pages."})

    def launch_stop(self, payload=CLAIM, *, env=None, cwd=None):
        if self.host == "claude":
            result = self.run_claude("Stop", "wf-stop.py", payload, env=env, cwd=cwd)
        else:
            self.assertFalse((self.root / ".claude").exists())
            config = json.loads((self.root / ".codex/hooks.json").read_text(encoding="utf-8"))
            command = config["hooks"]["Stop"][0]["hooks"][0]["command"]
            result = subprocess.run([sys.executable, "-B", *shlex.split(command)[1:]],
                                    cwd=cwd or self.root, input=payload, text=True, capture_output=True,
                                    timeout=30, env=env or self.env)
            self.assertFalse((self.root / ".claude").exists())
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def test_malformed_and_oversized_claims_stay_quiet(self):
        # Even truncating to the cap would leave valid JSON in the second case.
        for payload in (self.CLAIM + "{", self.CLAIM.ljust(hook.STDIN_CAP_BYTES + 1)):
            with self.subTest(size=len(payload)):
                self.assertEqual(self.launch_stop(payload), "")

    def test_noisy_imports_and_each_failed_task_leave_siblings_running(self):
        scripts = self.body.parent
        trace = self.base / "calls"
        for path, entry in ((self.body, "stop_response"), (scripts / "stop_capture.py", "main"),
                            (scripts / "stop_projection.py", "main")):
            # Wrap real entry points so the trace proves invocation, not just import.
            with path.open("a", encoding="utf-8") as stream:
                stream.write(f"""
import os, subprocess, sys
print("import noise", flush=True)
subprocess.run([sys.executable, "-c", "print('child noise')"], check=True)
original = {entry}
def {entry}(*args, **kwargs):
    with open({str(trace)!r}, "a", encoding="utf-8") as calls:
        print({path.stem!r}, file=calls)
    print("task noise")
    if os.environ["FAIL_TASK"] == {path.stem!r}:
        raise SystemExit(7)
    return original(*args, **kwargs)
""")
        tasks = [self.body.stem, "stop_capture", "stop_projection"]
        for failed in tasks:
            with self.subTest(failed=failed):
                trace.write_text("", encoding="utf-8")
                payload = json.dumps(dict(json.loads(self.CLAIM), session_id=failed))
                out = self.launch_stop(payload, env=dict(self.env, FAIL_TASK=failed))
                calls = trace.read_text(encoding="utf-8").splitlines()
                self.assertCountEqual(calls, tasks)
                self.assertLess(calls.index(self.body.stem), calls.index("stop_capture"))
                if failed == self.body.stem:
                    self.assertEqual(out, "")
                else:
                    assert_host_continuation(self, json.loads(out), self.host, ["read"], True)

    def test_opt_out_still_captures_and_schedules_both_workers_for_owner(self):
        other = make_repo(self.base / "other", use_git=False)
        install_body(other)
        pending = self.root / ".wavefoundry/index/reindex-pending"
        pending.parent.mkdir(exist_ok=True)
        pending.touch()
        worker = """
import os, sys
from pathlib import Path
if __name__ == "__main__":
    assert Path(sys.argv[2]) == Path.cwd() == Path(__file__).resolve().parents[3]
    assert os.name == "nt" or os.getsid(0) != int(os.environ["STOP_SESSION"])
    if Path(__file__).name == "indexer.py":
        assert sys.argv[1:] == ["--root", str(Path.cwd()), "--content", "all"]
    Path(__file__).with_suffix(".ran").touch()
"""
        projection = self.body.with_name("project_context_efficiency.py")
        indexer = self.body.with_name("indexer.py")
        projection.write_text(worker, encoding="utf-8")
        indexer.write_text(worker + """
def _index_build_lock_held(folder):
    return False, None
def record_hook_reindex_spawn(folder):
    (folder / "recorded").touch()
    return None
def consume_reindex_pending(folder):
    (folder / "reindex-pending").unlink()
    return True
""", encoding="utf-8")
        (self.root / "app.txt").write_text("dirty\n", encoding="utf-8")
        env = dict(self.env, WAVEFOUNDRY_HONEST_ACCOUNT="0", CLAUDE_PROJECT_DIR=str(other))
        if os.name != "nt":
            env["STOP_SESSION"] = str(os.getsid(0))
        if self.host == "claude":
            env["CLAUDE_PROJECT_DIR"] = str(self.root)
        payload = json.dumps(dict(json.loads(self.CLAIM), cwd=str(other)))
        self.assertEqual(self.launch_stop(payload, cwd=other if self.host == "claude" else self.root, env=env), "")
        self.assertIn("Uncommitted changes:", self.capture.read_text(encoding="utf-8"))
        self.assertFalse((other / self.capture.relative_to(self.root)).exists())
        deadline = time.monotonic() + 10
        for marker in (projection.with_suffix(".ran"), indexer.with_suffix(".ran"), pending.parent / "recorded"):
            while not marker.exists() and time.monotonic() < deadline:
                time.sleep(0.025)
            self.assertTrue(marker.exists(), marker)
        self.assertFalse(pending.exists())

    def test_assessment_uses_owner_config_and_cache_from_another_project(self):
        other = make_repo(self.base / "other", use_git=False, enabled=False)
        install_body(other)
        payload = json.dumps(dict(json.loads(self.CLAIM), cwd=str(other)))
        cwd = other if self.host == "claude" else self.root
        out = self.launch_stop(payload, cwd=cwd)
        assert_host_continuation(self, json.loads(out), self.host, ["read"], True)
        self.assertEqual(self.launch_stop(payload, cwd=cwd), "")
        self.assertTrue((self.root / hook.CACHE_REL).exists())
        self.assertFalse((other / hook.CACHE_REL).exists())
        (self.root / "docs/workflow-config.json").write_text("{}", encoding="utf-8")
        self.assertEqual(self.launch_stop(json.dumps(dict(json.loads(self.CLAIM), session_id="off"))), "")


class HostProcessTests(_StopProcessCases, unittest.TestCase):
    host = "claude"

    def test_foreign_modules_and_git_overrides_cannot_redirect_capture(self):
        other = make_repo(self.base / "decoy", use_git=True)
        (other / "json.py").write_text("raise RuntimeError('shadowed')", encoding="utf-8")
        for i in range(6):
            (other / str(i)).touch()
        # install_body left exactly AGENTS.md untracked in the owner.
        self.assertTrue((self.root / "AGENTS.md").exists())
        env = dict(self.env, GIT_DIR=str(other / ".git"), GIT_WORK_TREE=str(other))
        self.assertTrue(self.launch_stop(cwd=other, env=env))
        self.assertIn("Uncommitted changes: 1 path", self.capture.read_text(encoding="utf-8"))

    @unittest.skipUnless(os.name == "posix", "executable Git fixture uses /bin/sh")
    def test_git_failure_and_five_second_timeout_preserve_assessment(self):
        fake = self.base / "git"
        fake.write_text('#!/bin/sh\necho "$@" >> "$TRACE"\n'
                        'if [ "$STALL" = yes ]; then exec sleep 15; fi\nexit 1\n', encoding="utf-8")
        fake.chmod(0o755)
        for stall in ("no", "yes"):
            with self.subTest(stall=stall):
                trace = self.base / stall
                env = dict(self.env, PATH=str(self.base) + os.pathsep + self.env["PATH"],
                           TRACE=str(trace), STALL=stall)
                self.capture.unlink(missing_ok=True)
                started = time.monotonic()
                out = self.launch_stop(json.dumps(dict(json.loads(self.CLAIM), session_id=stall)), env=env)
                elapsed = time.monotonic() - started
                self.assertIn("status --porcelain", trace.read_text(encoding="utf-8"))
                self.assertTrue(self.capture.is_file())
                assert_host_continuation(self, json.loads(out), "claude", ["read"], True)
                if stall == "yes":
                    self.assertTrue(4 <= elapsed < 10, elapsed)
                else:
                    self.assertLess(elapsed, 4)

    def test_claude_session_start_leaves_the_body_alone_and_an_unbacked_claim_continues(self):
        start = json.dumps({"session_id": "claude-1", "hook_event_name": "SessionStart", "source": "startup"})
        result = self.run_claude("SessionStart", "wf-session-start.py", start)
        self.assertEqual(result.returncode, 0, result.stderr)
        # Spec 25vw3: the session-start hook does not run the body, so nothing is stored or logged.
        self.assertFalse((self.root / hook.CACHE_REL).exists())
        self.assertFalse((self.root / hook.LOG_REL).exists())
        # The transcripts lie in the host's transcript folder; one outside it is never read.
        folder = self.base / "claude-home" / "projects" / "project"
        folder.mkdir(parents=True)
        # A first-turn edit with no claim in the reply does not continue.
        (self.root / "app.txt").write_text("edited\n", encoding="utf-8")
        stop = json.dumps({"session_id": "claude-1", "stop_hook_active": False,
                           "transcript_path": str(transcript(folder / "t.jsonl", "Here is the summary."))})
        result = self.run_claude("Stop", "wf-stop.py", stop)
        self.assertEqual((result.returncode, result.stdout), (0, ""), result.stderr)
        # A claim the turn record does not back continues.
        # The Stop names its prompt: without a prompt id the hook never asks.
        stop = json.dumps({"session_id": "claude-2", "prompt_id": "p2", "stop_hook_active": False,
                           "transcript_path": str(transcript(folder / "u.jsonl", "I reviewed all 24 pages."))})
        result = self.run_claude("Stop", "wf-stop.py", stop)
        self.assertEqual(result.returncode, 0, result.stderr)
        assert_host_continuation(self, json.loads(result.stdout), "claude", ["read"], True)
        self.assertEqual(self.launch_stop(stop), "")
        # Headless Claude (claude -p sets an sdk- entry point) gets nothing.
        stop = json.dumps({"session_id": "claude-3", "prompt_id": "p3", "stop_hook_active": False,
                           "transcript_path": str(transcript(folder / "v.jsonl", "I reviewed all 24 pages."))})
        headless = dict(self.env, CLAUDE_CODE_ENTRYPOINT="sdk-cli")
        result = self.run_claude("Stop", "wf-stop.py", stop, env=headless)
        self.assertEqual((result.returncode, result.stdout), (0, ""), result.stderr)
        self.assertEqual(list(self.root.rglob("__pycache__")), [])

    def test_claude_coordinator_without_a_body_exits_silently(self):
        (self.root / ".wavefoundry/framework/scripts/honest_account_hook.py").unlink()
        stop = json.dumps({"session_id": "c", "stop_hook_active": False,
                           "transcript_path": str(transcript(self.base / "t.jsonl", "I reviewed all."))})
        result = self.run_claude("Stop", "wf-stop.py", stop)
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))


class CodexProcessTests(_StopProcessCases, unittest.TestCase):
    host = "codex"

    def test_codex_rendered_entries_drive_the_real_body(self):
        def run(turn, message, active=False):
            return self.launch_stop(json.dumps({"session_id": "x", "turn_id": turn,
                                                "stop_hook_active": active, "last_assistant_message": message}))

        self.assertEqual(run("1", "Here you go."), "")
        assert_host_continuation(self, json.loads(run("2", "I checked everything.")), "codex")
        self.assertEqual(run("2", "No gaps.", active=True), "")
        log = (self.root / hook.LOG_REL).read_text(encoding="utf-8").splitlines()
        self.assertEqual((json.loads(log[-1])["outcome"], json.loads(log[-1])["trigger"]), ("no_gaps", "quiet"))
        self.assertEqual([json.loads(line).get("fired") for line in log], [False, True, None])
        self.assertEqual(list(self.root.rglob("__pycache__")), [])


class RenderTests(unittest.TestCase):
    """AC-6: rendering, simulate parity and the entry-owned ``.codex/hooks.json`` merge."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.target = self.root / ".codex" / "hooks.json"

    def render_codex(self) -> str:
        err = io.StringIO()
        with redirect_stderr(err):
            renderer.render_codex_hooks(self.root)
        return err.getvalue()

    def owned(self, config: dict, event: str) -> list[dict]:
        return [command for entry in config["hooks"].get(event, []) for command in entry["hooks"]
                if renderer.STOP_BODY_NAME in command.get("command", "")]

    def test_claude_settings_entry_and_simulate_parity(self):
        with redirect_stdout(io.StringIO()):
            renderer.render_platform_entrypoints(self.root, "claude")
        settings = json.loads((self.root / ".claude/settings.json").read_text(encoding="utf-8"))
        stops = [h for entry in settings["hooks"]["Stop"] for h in entry["hooks"]
                 if ".claude/hooks/wf-stop.py" in h["command"].replace("', '", "/")]
        self.assertEqual(len(stops), 1)
        self.assertIn("CLAUDE_PROJECT_DIR", stops[0]["command"])
        self.assertEqual(stops[0]["timeout"], 30)
        for helper in ("session-capture.py", "context-efficiency-project.py"):
            self.assertFalse((self.root / ".claude/hooks" / helper).exists())
            self.assertNotIn(helper, json.dumps(settings["hooks"]["Stop"]))
        simulate = (self.root / ".claude/hooks/simulate-hooks.py").read_text(encoding="utf-8")
        self.assertIn('"wf-stop": REPO_ROOT / ".claude" / "hooks" / "wf-stop.py"', simulate)
        coordinator = (self.root / ".claude/hooks/wf-stop.py").read_text(encoding="utf-8")
        self.assertIn(renderer.STOP_BODY_NAME, coordinator)
        self.assertNotIn("venv_bootstrap", coordinator)
        self.assertEqual(coordinator, renderer.claude_stop_coordinator_source())
        # Spec 25vw3 AC-4: the rendered session-start hook holds no call of the body.
        start = (self.root / ".claude/hooks/wf-session-start.py").read_text(encoding="utf-8")
        self.assertNotIn("baseline", start)
        self.assertNotIn(renderer.STOP_BODY_NAME, start)
        starts = [entry for entry in settings["hooks"]["SessionStart"]
                  if any("wf-session-start" in h["command"] for h in entry["hooks"])]
        self.assertEqual(len(starts), 1)
        self.assertEqual(set(starts[0]["matcher"].split("|")), {"startup", "resume", "clear"})

    def test_codex_entries_carry_windows_commands(self):
        self.assertIn("/hooks in this repository", self.render_codex())
        self.assertEqual(self.render_codex(), "")
        config = json.loads(self.target.read_text(encoding="utf-8"))
        owned = self.owned(config, "Stop")
        self.assertEqual(len(owned), 1)
        self.assertEqual(owned[0]["command"], renderer.codex_stop_command("stop"))
        self.assertEqual(owned[0]["commandWindows"], owned[0]["command"])
        self.assertEqual(renderer.STOP_TIMEOUT, 30)
        self.assertEqual(owned[0]["timeout"], 30)
        # Spec 25vw3 AC-4: no SessionStart entry is rendered.
        self.assertEqual(list(config["hooks"]), ["Stop"])

    def test_foreign_entries_survive_and_rerender_keeps_one_owned_entry(self):
        self.target.parent.mkdir()
        foreign = {"theme": {"x": [1, 2]}, "hooks": {
            "Stop": [{"hooks": [{"type": "command", "command": "python3 mine.py", "timeout": 9}]}],
            "PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "lint"}]}]}}
        self.target.write_text(json.dumps(foreign), encoding="utf-8")
        self.render_codex()
        first = self.target.read_bytes()
        self.render_codex()
        self.assertEqual(self.target.read_bytes(), first)
        merged = json.loads(first)
        self.assertEqual(merged["theme"], foreign["theme"])
        self.assertEqual(merged["hooks"]["PreToolUse"], foreign["hooks"]["PreToolUse"])
        self.assertEqual(merged["hooks"]["Stop"][0], foreign["hooks"]["Stop"][0])
        self.assertEqual(len(self.owned(merged, "Stop")), 1)
        self.assertNotIn("SessionStart", merged["hooks"])

    def test_an_owned_session_start_entry_is_removed_and_its_emptied_list_dropped(self):
        # Spec 25vw3 AC-4: a file an earlier render wrote holds an owned SessionStart entry.
        # The merge removes it and drops the list it emptied.
        self.target.parent.mkdir()
        command = "python3 .wavefoundry/framework/scripts/honest_account_hook.py codex baseline"
        earlier = {"hooks": {
            "Stop": [{"hooks": [{"type": "command", "command": renderer.codex_stop_command("stop")}]}],
            "SessionStart": [{"matcher": "startup|resume|clear", "hooks": [
                {"type": "command", "command": command, "commandWindows": command, "timeout": 5}]}]}}
        self.target.write_text(json.dumps(earlier), encoding="utf-8")
        self.render_codex()
        first = self.target.read_bytes()
        merged = json.loads(first)
        self.assertEqual(list(merged["hooks"]), ["Stop"])
        self.assertEqual(len(self.owned(merged, "Stop")), 1)
        self.assertNotIn("baseline", first.decode("utf-8"))
        self.render_codex()
        self.assertEqual(self.target.read_bytes(), first)

    def test_operator_session_start_entries_and_lists_are_kept(self):
        # The keep branch: an operator's command beside an owned one, an operator's own entry,
        # an operator's empty list and a non-list value all survive; only owned commands go.
        owned = {"type": "command", "command": "python3 .wavefoundry/framework/scripts/honest_account_hook.py codex baseline"}
        mine = {"type": "command", "command": "python3 mine.py"}
        cases = {
            "shared entry": ([{"matcher": "startup", "hooks": [owned, mine]}],
                             [{"matcher": "startup", "hooks": [mine]}]),
            "own entry beside an owned one": ([{"hooks": [owned]}, {"hooks": [mine]}], [{"hooks": [mine]}]),
            "own empty list": ([], []),
            "entry with no commands": ([{"matcher": "startup", "hooks": []}], [{"matcher": "startup", "hooks": []}]),
            "non-list value": ("operator", "operator"),
        }
        for label, (before, after) in cases.items():
            with self.subTest(case=label):
                merged = renderer.merge_codex_hooks({"hooks": {"SessionStart": before, "Other": []}})["hooks"]
                self.assertEqual(merged["SessionStart"], after)
                self.assertEqual(merged["Other"], [])
                self.assertEqual(len(self.owned({"hooks": {"Stop": merged["Stop"]}}, "Stop")), 1)
        # An emptied Stop list is not dropped: the owned Stop entry is added back to it.
        merged = renderer.merge_codex_hooks({"hooks": {"Stop": [{"hooks": [owned]}]}})["hooks"]
        self.assertEqual(len(merged["Stop"]), 1)

    def test_a_correctly_populated_file_in_other_formatting_keeps_its_bytes(self):
        self.render_codex()
        populated = json.loads(self.target.read_text(encoding="utf-8"))
        text = json.dumps(populated, indent=4)  # no trailing newline, four-space indent
        self.target.write_text(text, encoding="utf-8")
        self.render_codex()
        self.assertEqual(self.target.read_text(encoding="utf-8"), text)

    def test_split_platform_ownership_warns_without_mutation(self):
        self.target.parent.mkdir()
        old = renderer.codex_stop_command("stop").replace(renderer.STOP_BODY_NAME, "honest_account_hook.py")
        for key in ("command", "commandWindows"):
            command = {"type": "command", "command": old, "commandWindows": old}
            command[key] = "echo custom"
            raw = json.dumps({"hooks": {"Stop": [{"hooks": [command]}]}})
            self.target.write_text(raw, encoding="utf-8")
            for _ in range(2):
                self.assertIn("Mixed Wavefoundry", self.render_codex())
                self.assertEqual(self.target.read_text(encoding="utf-8"), raw)

    def test_custom_claude_commands_mentioning_managed_paths_survive(self):
        path = self.root / ".claude/settings.json"
        path.parent.mkdir()
        custom = [{"type": "command", "command": cmd} for cmd in (
            "echo .claude/hooks/pre-edit.py", "python3 tools/audit.py .claude/hooks/post-edit.py",
            "echo .claude/hooks/wf-stop.py", "echo .claude/hooks/wf-session-start.py",
        )]
        path.write_text(json.dumps({"hooks": {"Stop": [{"hooks": custom}]}}), encoding="utf-8")
        for _ in range(2):
            renderer.render_claude_settings(self.root)
            entries = json.loads(path.read_text(encoding="utf-8"))["hooks"]["Stop"]
            self.assertEqual(len(entries), 2)
            self.assertEqual(entries[0]["hooks"], custom)

    def test_same_filename_in_another_folder_is_custom(self):
        mine = {"type": "command", "command": "python3 tools/honest_account_hook.py codex stop"}
        original = {"hooks": {"Stop": [{"hooks": [mine]}]}}
        once = renderer.merge_codex_hooks(original)
        self.assertEqual(once["hooks"]["Stop"][0]["hooks"], [mine])
        self.assertEqual(renderer.merge_codex_hooks(once), once)

    def test_an_owned_entry_is_replaced_not_duplicated(self):
        self.target.parent.mkdir()
        stale = {"hooks": {"Stop": [{"hooks": [{"type": "command",
                                                "command": "python3 .wavefoundry/framework/scripts/honest_account_hook.py codex stop"}]}]}}
        self.target.write_text(json.dumps(stale), encoding="utf-8")
        self.render_codex()
        merged = json.loads(self.target.read_text(encoding="utf-8"))
        self.assertEqual(len(merged["hooks"]["Stop"]), 1)
        self.assertEqual(merged["hooks"]["Stop"][0]["hooks"][0]["command"],
                         renderer.codex_stop_command("stop"))

    def test_dual_host_upgrade_keeps_custom_commands_and_retires_old_helpers(self):
        self.target.parent.mkdir()
        mine = {"type": "command", "command": "python3 mine.py", "timeout": 9}
        old = renderer.codex_stop_command("stop").replace(renderer.STOP_BODY_NAME, "honest_account_hook.py")
        legacy = {"type": "command", "command": old, "commandWindows": old}
        self.target.write_text(json.dumps({"hooks": {"Stop": [{"hooks": [legacy, mine]}]}}), encoding="utf-8")
        hooks = self.root / ".claude/hooks"
        hooks.mkdir(parents=True)
        helpers = [hooks / name for name in ("session-capture.py", "context-efficiency-project.py")]
        for helper in helpers:
            helper.write_text("# retained\n", encoding="utf-8")
        settings = hooks.parent / "settings.json"
        commands = [{"type": "command", "command": f"python3 .claude/hooks/{p.name}"} for p in helpers]
        settings.write_text(json.dumps({"hooks": {"Stop": [{"hooks": [mine, *commands]}]}}), encoding="utf-8")
        for _ in range(2):
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                for host in ("claude", "codex"):
                    renderer.render_platform_entrypoints(self.root, host)
            for path, name in ((settings, "wf-stop.py"), (self.target, renderer.STOP_BODY_NAME)):
                stops = json.loads(path.read_text(encoding="utf-8"))["hooks"]["Stop"]
                entries = [h for group in stops for h in group["hooks"]]
                self.assertEqual(len(entries), 2, entries)
                self.assertIn(mine, entries)
                self.assertEqual(sum(name in h["command"] for h in entries), 1)
            for helper in helpers:
                self.assertEqual(helper.read_text(encoding="utf-8"), "# retained\n")

    def test_invalid_existing_file_is_reported_and_left_unchanged(self):
        self.target.parent.mkdir()
        for text in ("{not json", "[]", '{"hooks": []}'):
            with self.subTest(text=text):
                self.target.write_text(text, encoding="utf-8")
                warning = self.render_codex()
                self.assertIn(".codex/hooks.json", warning)
                self.assertIn("unchanged", warning)
                self.assertEqual(self.target.read_text(encoding="utf-8"), text)

    def test_full_render_continues_past_an_invalid_file(self):
        self.target.parent.mkdir()
        self.target.write_text("{not json", encoding="utf-8")
        err = io.StringIO()
        with redirect_stderr(err), redirect_stdout(io.StringIO()):
            status = renderer.main(["--repo-root", str(self.root), "--platform", "codex", "--fresh-install"])
        self.assertEqual(status, 0, err.getvalue())
        self.assertIn(".codex/hooks.json", err.getvalue())
        self.assertEqual(self.target.read_text(encoding="utf-8"), "{not json")
        self.assertTrue((self.root / ".codex" / "config.toml").exists())

    def test_checked_in_surfaces_carry_the_entries(self):
        # The repository's own rendered surfaces (refreshed by a render after this change).
        repo = SCRIPTS.parents[2]
        codex = json.loads((repo / ".codex/hooks.json").read_text(encoding="utf-8"))
        self.assertEqual(len(self.owned(codex, "Stop")), 1)
        # Spec 25vw3 AC-4: no owned SessionStart command and no empty list left by the renderer.
        self.assertEqual(self.owned(codex, "SessionStart"), [])
        self.assertNotEqual(codex["hooks"].get("SessionStart"), [])
        start = (repo / ".claude/hooks/wf-session-start.py").read_text(encoding="utf-8")
        self.assertEqual(start, renderer.claude_session_start_source())
        self.assertNotIn("baseline", start)
        self.assertEqual((repo / ".claude/hooks/wf-stop.py").read_text(encoding="utf-8"),
                         renderer.claude_stop_coordinator_source())

    def test_codex_entries_carry_a_status_message(self):
        # Wave 2591h: Codex's /hooks review shows a hook without statusMessage as "Unnamed hook".
        repo = SCRIPTS.parents[2]
        for source in (renderer.merge_codex_hooks({}),
                       json.loads((repo / ".codex/hooks.json").read_text(encoding="utf-8"))):
            entries = self.owned(source, "Stop")
            self.assertEqual(len(entries), 1)
            self.assertEqual(entries[0].get("statusMessage"), "Finishing Wavefoundry tasks...")

    def test_codex_only_render_points_at_an_existing_framework_body(self):
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            renderer.render_platform_entrypoints(self.root, "codex")
        self.assertFalse((self.root / ".claude").exists())
        config = json.loads(self.target.read_text(encoding="utf-8"))
        self.assertEqual(len(self.owned(config, "Stop")), 1)
        for command in self.owned(config, "Stop"):
            # The launcher names the framework body, never a Claude hook file.
            self.assertNotIn(".claude", command["command"])
            self.assertIn(", ".join(repr(p) for p in renderer.STOP_BODY_REL.split("/")),
                          command["command"])
        self.assertTrue((SCRIPTS.parents[2] / renderer.STOP_BODY_REL).is_file())


if __name__ == "__main__":
    unittest.main()
