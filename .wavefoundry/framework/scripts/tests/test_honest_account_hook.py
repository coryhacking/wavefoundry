"""End-of-turn honest-account check for Claude Code and Codex (spec 259kb).

The body (``honest_account_hook.py``) is driven in-process against temporary Git
and non-Git roots, and through the rendered Claude shim, the Claude session-start
hook and the rendered Codex launcher in fresh processes.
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
from threading import Barrier, Event
from types import SimpleNamespace
from unittest.mock import Mock, patch

SCRIPTS = Path(__file__).resolve().parents[1]
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import honest_account_hook as hook  # noqa: E402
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
HOST_ENV_KEYS = ("CLAUDE_CODE_ENTRYPOINT", hook.ENV_OPT_OUT, "PYTHONPATH")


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
    for name in (hook.__file__, SCRIPTS / "subprocess_util.py", SCRIPTS / "runtime_lock.py"):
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
        self.env = clean_env()

    def payload(self, host: str, message: str | None, *, active: bool = False,
                session: str = "s1", turn: str = "t1") -> str:
        data: dict[str, object] = {"session_id": session, "hook_event_name": "Stop",
                                   "stop_hook_active": active, "cwd": str(self.root)}
        if host == "codex":
            data.update(turn_id=turn, last_assistant_message=message, model="m")
        else:
            data["transcript_path"] = str(transcript(self.base / f"{session}-{turn}.jsonl", message))
        return json.dumps(data)

    def baseline(self, host: str, session: str = "s1", source: str = "startup") -> None:
        raw = json.dumps({"session_id": session, "hook_event_name": "SessionStart", "source": source})
        self.assertIsNone(hook.safe_run(host, "baseline", raw, root=self.root, env=self.env))

    def stop(self, host: str, message: str | None, **kwargs) -> dict | None:
        env = kwargs.pop("env", self.env)
        return hook.safe_run(host, "stop", self.payload(host, message, **kwargs), root=self.root, env=env)

    def log_lines(self) -> list[dict]:
        path = self.root / hook.LOG_REL
        if not path.exists():
            return []
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]

    def assert_continues(self, result, host: str):
        assert_host_continuation(self, result, host)


def assert_host_continuation(case: unittest.TestCase, result, host: str) -> None:
    """Requirement 4: Claude gets additionalContext, Codex decision block; at most 200 characters."""
    case.assertIsNotNone(result)
    if host == "claude":
        case.assertEqual(sorted(result), ["hookSpecificOutput"])
        output = result["hookSpecificOutput"]
        case.assertEqual(output["hookEventName"], "Stop")
        text = output["additionalContext"]
    else:
        case.assertEqual(result["decision"], "block")
        text = result["reason"]
    case.assertLessEqual(len(text), 200)
    # Operator wording (delivery repairs): the exact instruction.
    case.assertEqual(text, "Make an honest assessment. Did you claim more than you verified, leave part of "
                           "the request undone, or decide something the operator should choose? Fix it or "
                           "say so plainly; else reply only \"No gaps\".")
    case.assertIn("No gaps", text)
    case.assertNotIn("(WF)", text)
    # The three questions of Requirement 4.
    case.assertIn("claim more than you verified", text)
    case.assertIn("leave part of the request undone", text)
    case.assertIn("decide something the operator should choose", text)


class TriggerTests(_RootCase):
    """AC-1: per host, a changed fingerprint or a claim continues; nothing else does."""

    def test_changed_fingerprint_continues_for_each_host(self):
        for host in hook.HOSTS:
            with self.subTest(host=host):
                self.baseline(host)
                (self.root / "app.txt").write_text(f"edited for {host}\n", encoding="utf-8")
                self.assert_continues(self.stop(host, "Updated the file."), host)

    def test_unchanged_fingerprint_with_a_claim_continues_for_each_host(self):
        for host in hook.HOSTS:
            with self.subTest(host=host):
                self.baseline(host)
                self.assert_continues(self.stop(host, "I reviewed all 24 pages and they look fine."), host)

    def test_unchanged_fingerprint_without_a_claim_does_not_continue(self):
        for host in hook.HOSTS:
            with self.subTest(host=host):
                self.baseline(host)
                self.assertIsNone(self.stop(host, "Here is the summary you asked for."))

    def test_unreadable_input_and_raised_errors_do_not_continue(self):
        for host in hook.HOSTS:
            with self.subTest(host=host):
                for raw in ("", "{not json", "[]", "null"):
                    self.assertIsNone(hook.safe_run(host, "stop", raw, root=self.root, env=self.env))
                claim = self.payload(host, "I reviewed all 24 pages.")
                with patch.object(hook, "fingerprint", side_effect=RuntimeError("boom")):
                    self.assertIsNone(hook.safe_run(host, "stop", claim, root=self.root, env=self.env))
        # An unreadable Claude transcript skips the claim test (and no fingerprint changed).
        self.baseline("claude")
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
                                       env=self.env), "claude")
        data["last_assistant_message"] = "No gaps"
        self.assertIsNone(hook.run("claude", "stop", json.dumps(data), root=self.root, env=self.env))
        self.assertEqual(self.log_lines()[-1]["outcome"], "no_gaps")

    def test_claude_final_message_is_the_text_after_the_last_tool_result(self):
        path = transcript(self.base / "t.jsonl", "Final words.")
        message, lines = hook.claude_final_message(str(path))
        self.assertEqual(message, "Final words.")
        self.assertEqual(lines, 4)
        path = transcript(self.base / "u.jsonl", None)
        self.assertEqual(hook.claude_final_message(str(path)), (None, 3))


class NonGitTriggerTests(TriggerTests):
    """The same per-host behaviour in a non-Git project: only the claim test applies."""

    use_git = False

    def test_changed_fingerprint_continues_for_each_host(self):
        for host in hook.HOSTS:
            with self.subTest(host=host):
                self.baseline(host)
                self.assertIsNone(hook.fingerprint(self.root, self.env))
                (self.root / "app.txt").write_text("edited\n", encoding="utf-8")
                self.assertIsNone(self.stop(host, "Updated the file."))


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
        raw = json.dumps({"session_id": "s1", "hook_event_name": "SessionStart"})
        self.assertIsNone(hook.safe_run(host, "baseline", raw, root=self.root, env=env))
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


class CodexReviewerStopTests(_RootCase):
    """Drive Stop with a controlled reviewer; observe public output and durable state."""

    use_git = False

    def setUp(self):
        super().setUp()
        self.config = self.root / "docs" / "workflow-config.json"
        self.configure(True)
        self.review = Mock(return_value=("pass", None, 1))
        self.enterContext(patch.dict(sys.modules, {
            "codex_stop_reviewer": SimpleNamespace(review=self.review),
        }))
        self.enterContext(patch.object(hook, "fingerprint", return_value="current"))

    def configure(self, selection, *, enabled=True):
        self.config.write_text(json.dumps({
            hook.CONFIG_KEY: enabled, "codex_stop_reviewer": selection,
        }), encoding="utf-8")

    def test_both_explicit_flags_codex_and_a_trigger_are_required(self):
        self.configure(True, enabled=False)
        self.assertIsNone(self.stop("codex", "All tests passed."))
        for value in (False, 1, "true"):
            self.configure(value)
            self.assert_continues(self.stop("codex", "All tests passed.", session=str(value)), "codex")
        self.configure(True)
        self.assertIsNone(self.stop("codex", "Hello."))
        self.assertIsNone(self.stop("codex", "All tests passed.", env={hook.ENV_OPT_OUT: "0"}))
        self.assert_continues(self.stop("claude", "All tests passed."), "claude")
        self.review.assert_not_called()
        self.assertIsNone(self.stop("codex", "All tests passed.", turn="eligible"))
        self.review.assert_called_once()

    def test_quiet_outcomes_are_distinct_and_no_evidence_is_logged(self):
        for status in ("pass", "insufficient_evidence", "unavailable"):
            self.review.return_value = status, None, 0
            self.assertIsNone(self.stop("codex", "All tests passed. Private evidence.", turn=status))
            row = self.log_lines()[-1]
            self.assertEqual((row["event"], row["outcome"], row["trigger"], row["model_calls"]),
                             ("review", status, "claim", 0))
            self.assertGreaterEqual(row["elapsed_ms"], 0)
        self.assertNotIn("Private evidence", (self.root / hook.LOG_REL).read_text())
        self.assertNotIn("Private evidence", (self.root / hook.CACHE_REL).read_text())
        self.assertIsNone(self.stop("codex", "All tests passed.", active=True, turn="foreign"))
        self.assertEqual(len(self.log_lines()), 3)

    def test_gap_is_published_once_and_duplicate_does_not_consume_guard(self):
        self.review.return_value = ("gap", "Correct the failed test claim.", 1)
        text = "All tests passed."
        expected = {"decision": "block", "reason": self.review.return_value[1]}
        self.assertEqual(self.stop("codex", text), expected)
        self.assertIsNone(self.stop("codex", text))
        self.assertEqual([r["outcome"] for r in self.log_lines()], ["gap"])
        self.assertIsNone(self.stop("codex", "Corrected the claim."))
        self.assertEqual([r["outcome"] for r in self.log_lines()], ["gap", "correction"])
        self.assertIsNone(self.stop("codex", text))
        self.assertEqual([r["outcome"] for r in self.log_lines()], ["gap", "correction"])
        self.review.assert_called_once()
        self.assertEqual(self.stop("codex", text, turn="next"), expected)
        # A delayed replay cannot consume the new turn's guard.
        self.assertIsNone(self.stop("codex", text, active=True))
        self.assertIsNone(self.stop("codex", "Fixed.", turn="next", active=True))
        self.assertEqual([r["turn"] for r in self.log_lines()], ["t1", "t1", "next", "next"])

    def test_interrupted_correction_does_not_consume_next_turn(self):
        self.review.side_effect = [("gap", "Correct the claim.", 1), ("pass", None, 1)]
        self.assertEqual(self.stop("codex", "All tests passed.", turn="first"),
                         {"decision": "block", "reason": "Correct the claim."})
        self.assertIsNone(self.stop("codex", "All tests passed.", turn="next"))
        self.assertIsNone(self.stop("codex", "Fixed.", turn="first", active=True))
        self.assertEqual(self.review.call_count, 2)
        self.assertEqual([(r["turn"], r["outcome"]) for r in self.log_lines()],
                         [("first", "gap"), ("next", "pass")])

    def test_foreign_flagged_turn_does_not_log_an_interrupted_correction(self):
        self.review.return_value = ("gap", "Correct the claim.", 1)
        self.assertEqual(self.stop("codex", "All tests passed.", turn="first"),
                         {"decision": "block", "reason": "Correct the claim."})
        self.assertIsNone(self.stop("codex", "Fixed.", turn="foreign", active=True))
        self.assertEqual([(r["turn"], r["outcome"]) for r in self.log_lines()], [("first", "gap")])
        self.assertIsNone(self.stop("codex", "Fixed.", turn="first", active=True))
        self.assertEqual([(r["turn"], r["outcome"]) for r in self.log_lines()],
                         [("first", "gap"), ("first", "correction")])
        self.review.assert_called_once()

    def test_foreign_flagged_stops_preserve_pending_reservation(self):
        from runtime_lock import RuntimeFileLock

        cache = self.root / hook.CACHE_REL
        with RuntimeFileLock(cache.with_suffix(".lock")), patch.object(hook, "STOP_BUDGET_SECONDS", 0.1):
            self.assertIsNone(self.stop("codex", "Earlier message.", turn="older"))
        started, release = Event(), Event()

        def review(payload, env, deadline, *, project_root):
            started.set()
            self.assertTrue(release.wait(5))
            return "gap", "Correct the claim.", 1

        self.review.side_effect = review
        with ThreadPoolExecutor(max_workers=1) as pool:
            current = pool.submit(self.stop, "codex", "All tests passed.", turn="current")
            try:
                self.assertTrue(started.wait(2))
                reservation = cache.read_bytes()
                for turn in ("older", "current", "newer", "older"):
                    self.assertIsNone(self.stop("codex", "Foreign follow-up.", turn=turn, active=True))
                    self.assertEqual(cache.read_bytes(), reservation)
            finally:
                release.set()
            self.assertEqual(current.result(timeout=2), {"decision": "block", "reason": "Correct the claim."})
        self.assertIsNone(self.stop("codex", "All tests passed.", turn="current"))
        self.assertIsNone(self.stop("codex", "Corrected.", turn="current", active=True))
        self.assertEqual([(r["turn"], r["outcome"]) for r in self.log_lines()],
                         [("current", "gap"), ("current", "correction")])
        self.review.assert_called_once()

    def test_parallel_reviews_do_not_hold_cache_lock_and_one_owner_publishes(self):
        arrived, release = Event(), Event()

        def review(payload, env, deadline, *, project_root):
            if payload["turn_id"] == "old":
                arrived.set()
                self.assertTrue(release.wait(4))
                return "gap", "Old correction.", 1
            return "pass", None, 1

        self.review.side_effect = review
        with ThreadPoolExecutor(max_workers=1) as pool:
            old = pool.submit(self.stop, "codex", "All tests passed.", turn="old")
            try:
                self.assertTrue(arrived.wait(2))
                self.assertIsNone(self.stop("codex", "All tests passed.", turn="old"))
                self.assertIsNone(self.stop("codex", "All tests passed.", session="other", turn="parallel"))
                self.assertIsNone(self.stop("codex", "All tests passed.", turn="successor"))
            finally:
                release.set()
            self.assertIsNone(old.result(timeout=3))
        self.assertIsNone(self.stop("codex", "All tests passed.", turn="old"))
        self.assertEqual(self.review.call_count, 3)
        self.assertEqual([r["turn"] for r in self.log_lines()], ["parallel", "successor"])

    def test_expired_file_only_reservation_can_be_reclaimed(self):
        self.baseline("codex")
        self.review.side_effect = KeyboardInterrupt
        with patch.object(hook, "fingerprint", return_value="changed"):
            with self.assertRaises(KeyboardInterrupt):
                hook.run("codex", "stop", self.payload("codex", "Edited."), root=self.root,
                         env=self.env, now=1000.0)
            self.review.side_effect = None
            self.review.return_value = "gap", "Fix the reported result.", 1
            raw = self.payload("codex", "Edited.")
            self.assertIsNone(hook.run("codex", "stop", raw, root=self.root, env=self.env, now=1001.0))
            self.assertEqual(hook.run("codex", "stop", raw, root=self.root, env=self.env,
                                      now=1001.0 + hook.STOP_BUDGET_SECONDS),
                             {"decision": "block", "reason": self.review.return_value[1]})
        self.assertEqual(self.review.call_count, 2)
        self.assertEqual(self.log_lines()[0]["trigger"], "files")

    def test_held_lock_aborts_quietly_and_next_turn_recovers(self):
        from runtime_lock import RuntimeFileLock

        path = (self.root / hook.CACHE_REL).with_suffix(".lock")
        with RuntimeFileLock(path), patch.object(hook, "STOP_BUDGET_SECONDS", 0.1):
            start = time.monotonic()
            self.assertIsNone(self.stop("codex", "All tests passed."))
            self.assertLess(time.monotonic() - start, 1.0)
        self.review.assert_not_called()
        self.assertEqual(self.log_lines(), [])
        self.assertIsNone(self.stop("codex", "All tests passed.", turn="successor"))
        self.assertEqual(self.log_lines()[0]["outcome"], "pass")

    def test_expired_owner_cannot_publish_over_reclaimed_same_turn(self):
        old_started, new_started = Event(), Event()
        release_old, release_new = Event(), Event()
        raw = self.payload("codex", "I verified that the tests passed.")

        def review(payload, env, deadline, *, project_root):
            if not old_started.is_set():
                old_started.set()
                self.assertTrue(release_old.wait(5))
                return "gap", "Stale correction.", 1
            new_started.set()
            self.assertTrue(release_new.wait(5))
            return "pass", None, 1

        self.review.side_effect = review
        with ThreadPoolExecutor(max_workers=2) as pool:
            old = pool.submit(hook.run, "codex", "stop", raw, root=self.root,
                              env=self.env, now=1000.0)
            try:
                self.assertTrue(old_started.wait(2))
                new = pool.submit(hook.run, "codex", "stop", raw, root=self.root, env=self.env,
                                  now=1001.0 + hook.STOP_BUDGET_SECONDS)
                self.assertTrue(new_started.wait(2))
                release_old.set()
                self.assertIsNone(old.result(timeout=2))
                self.assertEqual(self.log_lines(), [])
            finally:
                release_old.set()
                release_new.set()
            self.assertIsNone(new.result(timeout=3))
        self.assertEqual(self.review.call_count, 2)
        self.assertEqual([r["outcome"] for r in self.log_lines()], ["pass"])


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

    BODY = Path(*renderer.HONEST_ACCOUNT_BODY_REL.split("/"))

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()

    def launch(self, cwd: Path, event: str = "stop", payload: str = '{"session_id": "s"}'):
        argv = shlex.split(renderer.codex_honest_account_command(event))
        self.assertEqual(argv[0], "python3")
        return subprocess.run([sys.executable, "-B", *argv[1:]], cwd=str(cwd), input=payload, text=True,
                              capture_output=True, timeout=60, check=False, env=clean_env())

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
                result = self.launch(sub, "baseline")
                self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))
                for place in (ancestor, root, root / "src", nested):
                    self.assertIsNone(self.ran(place), place)
                # (3) A directory holding its own installation is its own root (the residual).
                result = self.launch(nested, "baseline")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(self.ran(nested)["argv"], ["codex", "baseline"])
                for place in (ancestor, root, root / "src"):
                    self.assertIsNone(self.ran(place), place)

    def test_launcher_fails_open_when_the_body_raises(self):
        # Requirement 6.3 / AC-6: like the Claude shim, any error exits 0 with no output.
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
        argv = shlex.split(renderer.codex_honest_account_command("stop"))
        self.assertEqual(argv[:3], ["python3", "-I", "-c"])
        unisolated = subprocess.run([sys.executable, "-B", "-c", argv[3]], cwd=str(root), input=payload,
                                    text=True, capture_output=True, timeout=60, check=False, env=clean_env())
        self.assertEqual((unisolated.returncode, unisolated.stdout, unisolated.stderr), (0, "", ""))

    @unittest.skipIf(os.name == "nt", "Windows cannot remove a process's working directory")
    def test_launcher_fails_open_when_the_working_directory_was_deleted(self):
        # D3-launcher-preamble: os.getcwd() raises FileNotFoundError when the session
        # directory is gone; it runs inside the guard, so the launcher exits 0 silently.
        gone = self.base / "gone"
        for event in hook.EVENTS:
            with self.subTest(event=event):
                gone.mkdir()
                argv = shlex.split(renderer.codex_honest_account_command(event))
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
        command = renderer.codex_honest_account_command("stop")
        preamble, guarded = command.split("exec(", 1)
        for name in ("getcwd", "isfile", "runpy", "import os"):
            self.assertNotIn(name, preamble)
            self.assertIn(name, guarded)

    def test_launcher_text_avoids_shell_expansion_characters(self):
        for event in hook.EVENTS:
            command = renderer.codex_honest_account_command(event)
            self.assertNotIn("$", command)
            self.assertNotIn("%", command)
            self.assertEqual(command.count('"'), 2)
            self.assertIn(renderer.HONEST_ACCOUNT_BODY_NAME, command)
