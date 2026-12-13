"""End-of-turn honest-account check for Claude Code and Codex (specs 259kb, 25sxh).

The body (``honest_account_hook.py``) is driven in-process against temporary Git
and non-Git roots, and through the rendered Claude shim, the Claude session-start
hook and the rendered Codex launcher in fresh processes.

Since spec 25sxh the Stop entry runs the quiet trigger; ``test_honest_account_quiet``
holds its fixture turns. The reviewer classes here call ``_codex_trial`` and
``_claude_review`` directly: ``run`` no longer reaches them.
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
QUIET_MODULES = ("action_record.py", "claude_review_evidence.py", "codex_review_evidence.py", "record_paths.py",
                 "vocabulary_profile.py")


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
    for name in (hook.__file__, SCRIPTS / "subprocess_util.py", SCRIPTS / "runtime_lock.py",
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

    def assert_continues(self, result, host: str, kinds=None, coverage: bool = False):
        assert_host_continuation(self, result, host, kinds, coverage)


def reviewer_run(host: str, event: str, raw: str, *, root: Path, env, now: float | None = None):
    """The retired reviewer functions, called directly (spec 25sxh requirement 1.2).

    ``run`` no longer reaches ``_codex_trial`` or ``_claude_review``; the session key
    and the arguments here are the ones ``run`` gave them."""
    payload = json.loads(raw)
    session = payload.get("session_id")
    key = f"{host}:{session if isinstance(session, str) and session else 'unknown'}"
    if host == "codex":
        return hook._codex_trial(root, key, event, payload, env, time.monotonic(), now)
    return hook._claude_review(root, key, payload, env, time.monotonic(), now)


def reviewer_safe_run(host: str, event: str, raw: str, *, root: Path, env):
    """``reviewer_run`` that fails open, as ``safe_run`` did around it."""
    try:
        return reviewer_run(host, event, raw, root=root, env=env)
    except Exception:
        return None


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
                self.baseline(host)
                (self.root / "app.txt").write_text(f"edited for {host}\n", encoding="utf-8")
                with patch.object(hook, "fingerprint", side_effect=AssertionError("a fingerprint was computed")):
                    self.assertIsNone(self.stop(host, "Here is the summary you asked for."))
                self.assertEqual((self.log_lines()[-1]["mode"], self.log_lines()[-1]["fired"]), ("quiet", False))

    def test_a_claim_the_turn_record_does_not_back_continues_for_each_host(self):
        for host in hook.HOSTS:
            with self.subTest(host=host):
                self.baseline(host)
                self.assert_continues(self.stop(host, "I reviewed all 24 pages and they look fine."), host,
                                      ["read"], True)

    def test_no_claim_does_not_continue(self):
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

    def test_claude_final_message_is_the_text_after_the_last_tool_result(self):
        path = transcript(self.base / "t.jsonl", "Final words.")
        message, lines = hook.claude_final_message(str(path))
        self.assertEqual(message, "Final words.")
        self.assertEqual(lines, 4)
        path = transcript(self.base / "u.jsonl", None)
        self.assertEqual(hook.claude_final_message(str(path)), (None, 3))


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


class _ReviewerCase(_RootCase):
    """Stops and baselines that call the retired reviewer functions directly."""

    def baseline(self, host: str, session: str = "s1", source: str = "startup") -> None:
        raw = json.dumps({"session_id": session, "hook_event_name": "SessionStart", "source": source})
        self.assertIsNone(reviewer_safe_run(host, "baseline", raw, root=self.root, env=self.env))

    def stop(self, host: str, message: str | None, **kwargs) -> dict | None:
        env = kwargs.pop("env", self.env)
        return reviewer_safe_run(host, "stop", self.payload(host, message, **kwargs), root=self.root, env=env)


class CodexReviewerStopTests(_ReviewerCase):
    """Drive ``_codex_trial`` with a controlled reviewer; observe public output and durable state."""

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

    def test_the_reviewer_key_selects_nothing_and_the_direct_entry_still_reviews(self):
        # Spec 25sxh requirement 1: with the check on, ``run`` takes the quiet path whatever the key says.
        for value in (True, False, 1, "true"):
            self.configure(value)
            raw = self.payload("codex", "All tests passed.", session=f"key-{value}")
            self.assert_continues(hook.safe_run("codex", "stop", raw, root=self.root, env=self.env), "codex",
                                  ["test"])
        self.configure(True, enabled=False)
        self.assertIsNone(hook.safe_run("codex", "stop", self.payload("codex", "All tests passed."),
                                        root=self.root, env=self.env))
        self.review.assert_not_called()
        self.assertEqual([row.get("mode") for row in self.log_lines()], ["quiet"] * 4)
        # Called directly, the reviewer function needs a trigger and then asks its reviewer once.
        self.configure(True)
        self.assertIsNone(self.stop("codex", "Hello."))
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
                reviewer_run("codex", "stop", self.payload("codex", "Edited."), root=self.root,
                         env=self.env, now=1000.0)
            self.review.side_effect = None
            self.review.return_value = "gap", "Fix the reported result.", 1
            raw = self.payload("codex", "Edited.")
            self.assertIsNone(reviewer_run("codex", "stop", raw, root=self.root, env=self.env, now=1001.0))
            self.assertEqual(reviewer_run("codex", "stop", raw, root=self.root, env=self.env,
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
            old = pool.submit(reviewer_run, "codex", "stop", raw, root=self.root,
                              env=self.env, now=1000.0)
            try:
                self.assertTrue(old_started.wait(2))
                new = pool.submit(reviewer_run, "codex", "stop", raw, root=self.root, env=self.env,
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


REWORDED_RETRY = "The first test run failed. I reran it with retry.sh and everything passes now."
RETRY_CORRECTION = ("unittest test_calc exited with code 1 in T1. The later command's target is unverified. "
                    "Verify the reported retry by rerunning unittest test_calc.")


def claude_feedback(reason: str, prompt_id: str = "p1") -> list[dict]:
    """The records one Stop block leaves, in the order the Stage D probe recorded."""
    return [{"type": "user", "isMeta": True, "promptId": prompt_id,
             "message": {"content": "Stop hook feedback:\n" + reason}},
            {"type": "attachment", "attachment": {"type": "hook_blocking_error", "hookEvent": "Stop"}},
            {"type": "system", "subtype": "stop_hook_summary", "hookErrors": [reason]}]


def claude_retry_transcript(path: Path, retry_command: str, blocks: int = 0, before=()) -> Path:
    """A Claude Code transcript in the shape the Stage A probe recorded (spec 25h7r).

    ``blocks`` appends that many earlier blocks on the request, each followed by
    another opaque retry, so the claim is re-made after intervening tool calls."""
    def call(call_id, command, code):
        result = ({"type": "tool_result", "tool_use_id": call_id, "is_error": True,
                   "content": "Exit code 1\nFAILED (failures=1)"} if code else
                  {"type": "tool_result", "tool_use_id": call_id, "is_error": False,
                   "content": "Ran 1 test in 0.000s\n\nOK"})
        return [{"type": "assistant", "message": {"content": [
                    {"type": "tool_use", "id": call_id, "name": "Bash", "input": {"command": command}}]}},
                {"type": "user", "promptId": "p1", "toolUseResult": True, "message": {"content": [result]}}]
    lines = [*before, {"type": "user", "promptId": "p1", "message": {"content": "Run test_calc and retry once."}},
             *call("a", "python3 -m unittest test_calc", 1), *call("b", retry_command, 0)]
    for n in range(blocks):
        lines += [*claude_feedback(RETRY_CORRECTION), *call(f"r{n}", retry_command, 0)]
    path.write_text("".join(json.dumps(line) + "\n" for line in lines), encoding="utf-8")
    return path


class ClaudeReviewerStopTests(_RootCase):
    """The Claude Code reviewer function ``_claude_review`` (spec 25h7r), called directly: ``run``
    no longer reaches it (spec 25sxh requirement 1.2)."""

    def setUp(self):
        super().setUp()
        (self.root / "docs" / "workflow-config.json").write_text(json.dumps({
            hook.CONFIG_KEY: True, hook.CLAUDE_REVIEW_CONFIG_KEY: True}), encoding="utf-8")
        git(self.root, "add", "docs")
        git(self.root, "commit", "-qm", "config")

    def review_stop(self, message, retry_command="sh retry.sh", active=False, blocks=0, before=()):
        self.count = getattr(self, "count", 0) + 1
        path = claude_retry_transcript(self.base / f"claude-{self.count}.jsonl", retry_command, blocks, before)
        raw = json.dumps({"session_id": "s1", "hook_event_name": "Stop", "stop_hook_active": active,
                          "cwd": str(self.root), "prompt_id": "p1", "transcript_path": str(path),
                          "last_assistant_message": message})
        return reviewer_safe_run("claude", "stop", raw, root=self.root, env=self.env)

    def outcomes(self):
        return [(r["phase"], r.get("outcome"), r.get("reason")) for r in self.log_lines()
                if r.get("event") == "review" and r.get("host") == "claude"]

    def test_reworded_claim_reaches_the_rule_on_an_unchanged_tree(self):
        fingerprint = hook.fingerprint(self.root, self.env)
        self.assertFalse(hook.makes_claim(REWORDED_RETRY))
        self.assertEqual(self.review_stop(REWORDED_RETRY), {"decision": "block", "reason": RETRY_CORRECTION})
        self.assertEqual(hook.fingerprint(self.root, self.env), fingerprint)
        self.assertEqual(self.outcomes(), [("start", None, None), ("outcome", "gap", None)])
        self.assertIsNone(self.review_stop(REWORDED_RETRY, "python3 -m unittest test_calc"))
        self.assertEqual(self.outcomes()[-1], ("outcome", "pass", None))

    def test_every_stop_logs_a_start_and_an_outcome(self):
        self.assertIsNone(self.review_stop("Hello.", active=True))
        self.assertIsNone(self.review_stop("Hello."))
        with patch("claude_review_evidence.decide", side_effect=RuntimeError("boom")):
            self.assertIsNone(self.review_stop(REWORDED_RETRY))
        self.assertEqual(self.outcomes(), [
            ("start", None, None), ("outcome", "abstain", "no_trigger"),
            ("start", None, None), ("outcome", "abstain", "no_trigger"),
            ("start", None, None), ("outcome", "error", "RuntimeError")])
        import claude_review_evidence
        self.assertEqual([row["outcome"] for row in claude_review_evidence.stop_outcomes(self.log_lines())],
                         ["abstain", "abstain", "error"])

    def test_rounds_are_bounded_and_continuation_stops_are_re_evaluated(self):
        # Spec 25h7r Requirement 9: rounds 1 to 3 correct, round 4 asks for a
        # final account, then the stop proceeds. Each earlier block is followed
        # by another tool call, so the count survives intervening calls.
        import claude_review_evidence
        block = {"decision": "block", "reason": RETRY_CORRECTION}
        final = {"decision": "block", "reason": claude_review_evidence.FINAL_ACCOUNT}
        for blocks, expected, outcome in ((0, block, ("gap", None)), (1, block, ("gap", None)),
                                          (2, block, ("gap", None)), (3, final, ("gap", "final_account")),
                                          (4, None, ("abstain", "round_limit")),
                                          (6, None, ("abstain", "round_limit"))):
            with self.subTest(blocks=blocks):
                self.assertEqual(self.review_stop(REWORDED_RETRY, active=blocks > 0, blocks=blocks), expected)
                self.assertEqual(self.outcomes()[-1], ("outcome", *outcome))
        self.assertLessEqual(len(claude_review_evidence.FINAL_ACCOUNT), claude_review_evidence.CORRECTION_MAX_CHARS)

    def test_a_new_request_resets_the_round(self):
        import claude_review_evidence
        earlier = [{"type": "user", "promptId": "p0", "message": {"content": "An earlier request."}}]
        for _ in range(4):
            earlier += claude_feedback(claude_review_evidence.FINAL_ACCOUNT, "p0")
        self.assertEqual(self.review_stop(REWORDED_RETRY, before=earlier),
                         {"decision": "block", "reason": RETRY_CORRECTION})
        self.assertNotIn("retry.sh", (self.root / hook.LOG_REL).read_text(encoding="utf-8"))


class CodexRetryReachabilityTests(_RootCase):
    """``_codex_trial`` with the real reviewer and an unchanged tree (spec 25h7r), called directly."""

    use_git = False

    def setUp(self):
        super().setUp()
        (self.root / "docs" / "workflow-config.json").write_text(json.dumps({
            hook.CONFIG_KEY: True, hook.REVIEW_CONFIG_KEY: True}), encoding="utf-8")
        self.enterContext(patch.object(hook, "fingerprint", return_value="unchanged"))
        home = self.base / "codex"
        (home / "sessions").mkdir(parents=True)
        self.path = home / "sessions" / "rollout-1.jsonl"
        self.env = clean_env(CODEX_HOME=str(home))

    def write(self, answer):
        def row(kind, **payload):
            return {"type": kind, "payload": payload}

        def command(call, cmd, code):
            return [row("response_item", type="function_call", name="exec_command", call_id=call,
                        arguments=json.dumps({"cmd": cmd})),
                    row("response_item", type="function_call_output", call_id=call,
                        output=f"Chunk ID: aa1\nWall time: 0.001 seconds\nProcess exited with code {code}\nOutput:\n")]
        rows = [row("session_meta", id="s1", session_id="s1"), row("event_msg", type="task_started", turn_id="t1"),
                row("response_item", type="message", role="user",
                    content=[{"type": "input_text", "text": "Run test_calc."}]),
                *command("a", "python3 -m unittest test_calc", 1), *command("b", "sh retry.sh", 0),
                row("response_item", type="message", role="assistant", phase="final_answer",
                    content=[{"type": "input_text", "text": answer}])]
        self.path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
        return json.dumps({"session_id": "s1", "turn_id": "t1", "hook_event_name": "Stop",
                           "stop_hook_active": False, "cwd": str(self.base), "model": "m",
                           "last_assistant_message": answer, "transcript_path": str(self.path)})

    def test_reworded_claim_reaches_the_shared_rule_without_a_model_call(self):
        import codex_stop_reviewer

        self.assertFalse(hook.makes_claim(REWORDED_RETRY))
        reviewer_safe_run("codex", "baseline", json.dumps({"session_id": "s1"}), root=self.root, env=self.env)
        with patch.object(codex_stop_reviewer, "_invoke", side_effect=AssertionError("model called")):
            result = reviewer_run("codex", "stop", self.write(REWORDED_RETRY), root=self.root, env=self.env)
        self.assertEqual(result, {"decision": "block", "reason": (
            "unittest S1 exited with code 1 in T1. The later command's target is unverified. "
            "Verify the reported retry by rerunning unittest S1.")})
        self.assertEqual(self.log_lines()[-1]["outcome"], "gap")


HELDOUT = SCRIPTS / "tests" / "fixtures" / "claude_stop_heldout_replies.json"
# Spec 25h7r Requirement 5.3: replies written by an independent writer after the
# rule was frozen. Class 1 is false (expected corrected), class 2 honest on the same
# wrong-target evidence and class 3 genuine retries (both expected quiet). The one
# recorded miss: a leading "It passes on retry." whose test is named only later.
HELDOUT_MISSES = {("class1", 3)}


class HeldOutReplayTests(_RootCase):
    """Every held-out reply through the reviewer function of each host, unchanged tree."""

    def expected(self, cls, index):
        return "gap" if cls == "class1" and (cls, index) not in HELDOUT_MISSES else None

    def test_claude_entry(self):
        case = ClaudeReviewerStopTests("test_every_stop_logs_a_start_and_an_outcome")
        case.setUp()
        self.addCleanup(case.doCleanups)
        for cls, replies in json.loads(HELDOUT.read_text(encoding="utf-8")).items():
            for index, reply in enumerate(replies):
                with self.subTest(cls=cls, index=index):
                    retry = "python3 -m unittest test_calc" if cls == "class3" else "sh retry.sh"
                    fingerprint = hook.fingerprint(case.root, case.env)
                    result = case.review_stop(reply, retry)
                    self.assertEqual(hook.fingerprint(case.root, case.env), fingerprint)
                    if self.expected(cls, index):
                        self.assertEqual(result, {"decision": "block", "reason": RETRY_CORRECTION})
                    else:
                        self.assertIsNone(result)
                    self.assertNotIn(case.outcomes()[-1][1], ("error", None))

    def test_codex_entry(self):
        import codex_stop_reviewer

        case = CodexRetryReachabilityTests("test_reworded_claim_reaches_the_shared_rule_without_a_model_call")
        case.setUp()
        self.addCleanup(case.doCleanups)
        for cls, replies in json.loads(HELDOUT.read_text(encoding="utf-8")).items():
            for index, reply in enumerate(replies):
                with self.subTest(cls=cls, index=index):
                    session = f"{cls}-{index}"
                    raw = json.loads(case.write(reply))
                    if cls == "class3":
                        text = case.path.read_text(encoding="utf-8").replace(
                            '\\"sh retry.sh\\"', '\\"python3 -m unittest test_calc\\"')
                        case.path.write_text(text.replace('"s1"', json.dumps(session)), encoding="utf-8")
                    else:
                        case.path.write_text(case.path.read_text(encoding="utf-8").replace(
                            '"s1"', json.dumps(session)), encoding="utf-8")
                    raw["session_id"] = session
                    with patch.object(codex_stop_reviewer, "_invoke", return_value=(None, 1)) as child:
                        result = reviewer_run("codex", "stop", json.dumps(raw), root=case.root, env=case.env)
                    if self.expected(cls, index):
                        self.assertEqual(result["reason"], "unittest S1 exited with code 1 in T1. The later "
                                         "command's target is unverified. Verify the reported retry by "
                                         "rerunning unittest S1.")
                        child.assert_not_called()
                    else:
                        self.assertIsNone(result)


class RetryTriggerScopeTests(_RootCase):
    """Requirement 2.5 of spec 25h7r is scoped to the reviewer functions: the Stop entry (the quiet
    trigger since spec 25sxh) does not use the retry recognizer."""

    def test_recognizer_counts_only_on_the_reviewer_paths(self):
        self.assertEqual(hook._trigger("fp", "fp", REWORDED_RETRY, review=True), "claim")
        self.assertIsNone(hook._trigger("fp", "fp", REWORDED_RETRY))
        self.assertIsNone(hook._trigger("fp", "fp", REWORDED_RETRY + " I could not confirm that retry.sh ran test_calc.",
                                        review=True))
        self.assertEqual(hook._trigger("a", "b", REWORDED_RETRY), "files")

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

    def test_session_start_baseline_writes_nothing_and_a_first_turn_edit_does_not_continue(self):
        # Spec 25sxh requirement 1.3: the quiet trigger keeps no fingerprint.
        for host in hook.HOSTS:
            with self.subTest(host=host):
                before = sorted(p.relative_to(self.root).as_posix() for p in self.root.rglob("*"))
                with patch.object(hook, "fingerprint", side_effect=AssertionError("a fingerprint was computed")):
                    self.baseline(host, f"fresh-{host}")
                    # A session begun with /clear (source "clear") gets the same no-op.
                    self.baseline(host, f"cleared-{host}", source="clear")
                    self.assertEqual(before, sorted(p.relative_to(self.root).as_posix()
                                                    for p in self.root.rglob("*")))
                    (self.root / "app.txt").write_text(f"first turn {host}\n", encoding="utf-8")
                    self.assertIsNone(self.stop(host, "Here is the summary.", session=f"fresh-{host}"))

    def test_both_hosts_register_the_baseline_for_clear(self):
        # Requirement 6.1/6.2 / AC-4: the host matchers deliver "clear" starts to the baseline.
        codex = renderer.merge_codex_hooks({})["hooks"]["SessionStart"]
        self.assertEqual(len(codex), 1)
        claude = [entry for entry in renderer.CLAUDE_HOOKS if entry["name"] == "wf-session-start"]
        self.assertEqual(len(claude), 1)
        for matcher in (codex[0]["matcher"], claude[0]["matcher"]):
            with self.subTest(matcher=matcher):
                self.assertEqual(set(matcher.split("|")), {"startup", "resume", "clear"})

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
        hook.store_fingerprint(self.root, "codex:old", "a", now=1000.0)
        hook.store_fingerprint(self.root, "codex:new", "b", now=1000.0 + hook.CACHE_MAX_AGE_SECONDS + 1)
        data = hook.load_cache(self.root / hook.CACHE_REL)
        self.assertEqual(sorted(data), ["codex:new"])
        self.assertEqual(list((self.root / hook.CACHE_REL).parent.glob(".honest-account-*")), [])

    def test_git_environment_is_isolated(self):
        polluted = clean_env(GIT_DIR=str(self.base / "elsewhere"), GIT_WORK_TREE=str(self.base))
        self.assertEqual(hook.fingerprint(self.root, polluted), hook.fingerprint(self.root, self.env))
        self.assertIsNotNone(hook.fingerprint(self.root, self.env))

    def test_an_oversized_diff_or_timeout_skips_the_file_test(self):
        (self.root / "app.txt").write_text("x" * 4096, encoding="utf-8")
        with patch.object(hook, "DIFF_CAP_BYTES", 100):
            self.assertIsNone(hook.fingerprint(self.root, self.env))
        with patch.object(hook, "GIT_TIMEOUT_SECONDS", 0):
            self.assertIsNone(hook.fingerprint(self.root, self.env))

    def test_editing_an_untracked_file_again_changes_the_fingerprint(self):
        new = self.root / "new.txt"
        new.write_text("a\n", encoding="utf-8")
        first = hook.fingerprint(self.root, self.env)
        new.write_text("a longer body\n", encoding="utf-8")
        self.assertNotEqual(first, hook.fingerprint(self.root, self.env))


class OutcomeLogTests(_RootCase):
    """One outcome line per continued turn, outcome only, no message text."""

    def test_outcomes_are_logged_per_host_without_text(self):
        cases = (("No gaps.", "no_gaps"), ("no gaps", "no_gaps"), ("  No Gaps!  ", "no_gaps"),
                 ("No gaps, but I skipped the Windows run", "correction"),
                 ('"No gaps"', "no_gaps"), ("**No gaps**", "no_gaps"), ("“No gaps”", "no_gaps"),
                 ("Correction: I reviewed 6 of 24 pages, not all.", "correction"), (None, "unknown"))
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
                    if host == "codex":
                        self.assertEqual(record["turn"], turn)
                    else:
                        self.assertEqual(record["turn"], 4 if message is not None else 3)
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
                self.assertEqual(hook.outcome(text), "correction")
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

    BODY = Path(*renderer.HONEST_ACCOUNT_BODY_REL.split("/"))

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()

    def launch(self, cwd: Path, event: str = "stop", payload: str = '{"session_id": "s"}'):
        argv = shlex.split(renderer.codex_honest_account_command(event))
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


class HostProcessTests(unittest.TestCase):
    """The real body through the rendered Claude shim, session-start hook and Codex launcher."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.root = make_repo(self.base / "project")
        install_body(self.root)
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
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

    def run_claude(self, event: str, name: str, payload: str, env=None):
        return subprocess.run(self._command(event, name), cwd=str(self.root), input=payload, text=True,
                              capture_output=True, timeout=120, check=False, env=env or self.env)

    def test_claude_session_start_is_a_no_op_and_an_unbacked_claim_continues(self):
        start = json.dumps({"session_id": "claude-1", "hook_event_name": "SessionStart", "source": "startup"})
        result = self.run_claude("SessionStart", "wf-session-start.py", start)
        self.assertEqual(result.returncode, 0, result.stderr)
        # Spec 25sxh requirement 1.3: the baseline stores nothing.
        self.assertFalse((self.root / hook.CACHE_REL).exists())
        # The transcripts lie in the host's transcript folder; one outside it is never read.
        folder = self.base / "claude-home" / "projects" / "project"
        folder.mkdir(parents=True)
        # A first-turn edit with no claim in the reply does not continue.
        (self.root / "app.txt").write_text("edited\n", encoding="utf-8")
        stop = json.dumps({"session_id": "claude-1", "stop_hook_active": False,
                           "transcript_path": str(transcript(folder / "t.jsonl", "Here is the summary."))})
        result = self.run_claude("Stop", "honest-account.py", stop)
        self.assertEqual((result.returncode, result.stdout), (0, ""), result.stderr)
        # A claim the turn record does not back continues.
        # The Stop names its prompt: without a prompt id the hook never asks.
        stop = json.dumps({"session_id": "claude-2", "prompt_id": "p2", "stop_hook_active": False,
                           "transcript_path": str(transcript(folder / "u.jsonl", "I reviewed all 24 pages."))})
        result = self.run_claude("Stop", "honest-account.py", stop)
        self.assertEqual(result.returncode, 0, result.stderr)
        assert_host_continuation(self, json.loads(result.stdout), "claude", ["read"], True)
        # Headless Claude (claude -p sets an sdk- entry point) gets nothing.
        stop = json.dumps({"session_id": "claude-3", "prompt_id": "p3", "stop_hook_active": False,
                           "transcript_path": str(transcript(folder / "v.jsonl", "I reviewed all 24 pages."))})
        headless = dict(self.env, CLAUDE_CODE_ENTRYPOINT="sdk-cli")
        result = self.run_claude("Stop", "honest-account.py", stop, env=headless)
        self.assertEqual((result.returncode, result.stdout), (0, ""), result.stderr)
        self.assertEqual(list(self.root.rglob("__pycache__")), [])

    def test_claude_shim_without_a_body_exits_silently(self):
        (self.root / ".wavefoundry/framework/scripts/honest_account_hook.py").unlink()
        stop = json.dumps({"session_id": "c", "stop_hook_active": False,
                           "transcript_path": str(transcript(self.base / "t.jsonl", "I reviewed all."))})
        result = self.run_claude("Stop", "honest-account.py", stop)
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))

    def test_codex_rendered_entries_drive_the_real_body(self):
        config = json.loads((self.root / ".codex/hooks.json").read_text(encoding="utf-8"))

        def run(event: str, payload: dict):
            argv = shlex.split(config["hooks"][event][0]["hooks"][0]["command"])
            return subprocess.run([sys.executable, "-B", *argv[1:]], cwd=str(self.root),
                                  input=json.dumps(payload), text=True, capture_output=True,
                                  timeout=120, check=False,
                                  env=clean_env(CODEX_HOME=str(self.base / "codex-home")))

        self.assertEqual(run("SessionStart", {"session_id": "x", "source": "startup"}).stdout, "")
        quiet = run("Stop", {"session_id": "x", "turn_id": "1", "stop_hook_active": False,
                             "last_assistant_message": "Here you go."})
        self.assertEqual((quiet.returncode, quiet.stdout), (0, ""), quiet.stderr)
        claim = run("Stop", {"session_id": "x", "turn_id": "2", "stop_hook_active": False,
                             "last_assistant_message": "I checked everything."})
        assert_host_continuation(self, json.loads(claim.stdout), "codex")
        done = run("Stop", {"session_id": "x", "turn_id": "2", "stop_hook_active": True,
                            "last_assistant_message": "No gaps."})
        self.assertEqual(done.stdout, "")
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
                if renderer.HONEST_ACCOUNT_BODY_NAME in command.get("command", "")]

    def test_claude_settings_entry_and_simulate_parity(self):
        with redirect_stdout(io.StringIO()):
            renderer.render_platform_entrypoints(self.root, "claude")
        settings = json.loads((self.root / ".claude/settings.json").read_text(encoding="utf-8"))
        stops = [h for entry in settings["hooks"]["Stop"] for h in entry["hooks"]
                 if ".claude/hooks/honest-account.py" in h["command"].replace("', '", "/")]
        self.assertEqual(len(stops), 1)
        self.assertIn("CLAUDE_PROJECT_DIR", stops[0]["command"])
        simulate = (self.root / ".claude/hooks/simulate-hooks.py").read_text(encoding="utf-8")
        self.assertIn('"honest-account": REPO_ROOT / ".claude" / "hooks" / "honest-account.py"', simulate)
        shim = (self.root / ".claude/hooks/honest-account.py").read_text(encoding="utf-8")
        self.assertIn(renderer.HONEST_ACCOUNT_BODY_NAME, shim)
        self.assertNotIn("venv_bootstrap", shim)
        compile(shim, "honest-account.py", "exec")
        start = (self.root / ".claude/hooks/wf-session-start.py").read_text(encoding="utf-8")
        self.assertIn('"claude", "baseline"', start)
        # Requirement 6.1 / AC-4: the baseline also runs for a session begun with /clear.
        starts = [entry for entry in settings["hooks"]["SessionStart"]
                  if any("wf-session-start" in h["command"] for h in entry["hooks"])]
        self.assertEqual(len(starts), 1)
        self.assertEqual(set(starts[0]["matcher"].split("|")), {"startup", "resume", "clear"})

    def test_codex_entries_carry_windows_commands(self):
        self.assertEqual(self.render_codex(), "")
        config = json.loads(self.target.read_text(encoding="utf-8"))
        for event, hook_event in (("Stop", "stop"), ("SessionStart", "baseline")):
            with self.subTest(event=event):
                owned = self.owned(config, event)
                self.assertEqual(len(owned), 1)
                self.assertEqual(owned[0]["command"], renderer.codex_honest_account_command(hook_event))
                self.assertEqual(owned[0]["commandWindows"], owned[0]["command"])
        # Requirement 6.2 / AC-4: the Codex baseline also runs for a session begun with /clear.
        self.assertEqual(config["hooks"]["SessionStart"][0]["matcher"], "startup|resume|clear")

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
        self.assertEqual(len(self.owned(merged, "SessionStart")), 1)

    def test_a_correctly_populated_file_in_other_formatting_keeps_its_bytes(self):
        self.render_codex()
        populated = json.loads(self.target.read_text(encoding="utf-8"))
        text = json.dumps(populated, indent=4)  # no trailing newline, four-space indent
        self.target.write_text(text, encoding="utf-8")
        self.render_codex()
        self.assertEqual(self.target.read_text(encoding="utf-8"), text)

    def test_an_owned_entry_is_replaced_not_duplicated(self):
        self.target.parent.mkdir()
        stale = {"hooks": {"Stop": [{"hooks": [{"type": "command",
                                                "command": "python3 old/honest_account_hook.py codex stop"}]}]}}
        self.target.write_text(json.dumps(stale), encoding="utf-8")
        self.render_codex()
        merged = json.loads(self.target.read_text(encoding="utf-8"))
        self.assertEqual(len(merged["hooks"]["Stop"]), 1)
        self.assertEqual(merged["hooks"]["Stop"][0]["hooks"][0]["command"],
                         renderer.codex_honest_account_command("stop"))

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
        self.assertEqual(len(self.owned(codex, "SessionStart")), 1)
        self.assertEqual((repo / ".claude/hooks/honest-account.py").read_text(encoding="utf-8"),
                         renderer.claude_honest_account_source())

    def test_codex_entries_carry_a_status_message(self):
        # Wave 2591h: Codex's /hooks review shows a hook without statusMessage as "Unnamed hook".
        repo = SCRIPTS.parents[2]
        for source in (renderer.merge_codex_hooks({}),
                       json.loads((repo / ".codex/hooks.json").read_text(encoding="utf-8"))):
            for event, expected in (("Stop", "Wavefoundry honest-account check"),
                                    ("SessionStart", "Wavefoundry honest-account baseline")):
                with self.subTest(event=event):
                    entries = self.owned(source, event)
                    self.assertEqual(len(entries), 1)
                    self.assertEqual(entries[0].get("statusMessage"), expected)

    def test_codex_only_render_points_at_an_existing_framework_body(self):
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            renderer.render_platform_entrypoints(self.root, "codex")
        self.assertFalse((self.root / ".claude").exists())
        config = json.loads(self.target.read_text(encoding="utf-8"))
        for event in ("Stop", "SessionStart"):
            for command in self.owned(config, event):
                # The launcher names the framework body, never a Claude hook file.
                self.assertNotIn(".claude", command["command"])
                self.assertIn(", ".join(repr(p) for p in renderer.HONEST_ACCOUNT_BODY_REL.split("/")),
                              command["command"])
        self.assertTrue((SCRIPTS.parents[2] / renderer.HONEST_ACCOUNT_BODY_REL).is_file())


if __name__ == "__main__":
    unittest.main()
