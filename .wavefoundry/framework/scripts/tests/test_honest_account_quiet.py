"""The quiet trigger of the honest-account Stop hook (spec 25sxh): AC-3, AC-4 and AC-5.

Every Stop here goes through the hook entry point (``honest_account_hook.run`` or the
body in a fresh process) with a stdin payload and a host transcript on disk. The
transcripts are synthetic: the builders of ``test_action_record_turn`` write each
fixture turn after an earlier turn that reads, edits, tests, commits, searches,
delegates and records, so a fact that leaked from that turn would back every claim.

Every expected decision, question and log field is written from requirements 1, 4, 5
and 7 of the spec, never from the hook's own output. macOS is the only platform these
were run on; the link and pipe cases skip where the platform has neither.
"""
from __future__ import annotations

import io
import json
import os
import shutil
import subprocess
import sys
import time
import unittest
from contextlib import redirect_stdout
from functools import partial
from pathlib import Path
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1]
for folder in (SCRIPTS, SCRIPTS / "tests"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

import action_record  # noqa: E402
import honest_account_hook as hook  # noqa: E402
import record_paths  # noqa: E402
import test_action_record_turn as turns  # noqa: E402  (the fixture turn builders)
from framework_files import source_path  # noqa: E402

DECISIONS = json.loads((SCRIPTS / "tests" / "fixtures" / "honest_account" / "decisions.json")
                       .read_text(encoding="utf-8").replace("<WAVES>", record_paths.WAVES_ROOT))
HOSTS = ("claude", "codex")
REAL_TURN_FACTS = action_record.turn_facts
# Requirement 5, copied from the spec: the test's own oracle for the question.
PHRASES = (
    ("test", "the test runs and results you reported"),
    ("read", "what you said you read"),
    ("edit", "the edits you described"),
    ("run", "the commands and checks you said you ran"),
    ("action", "the actions you said you took"),
    ("search", "the searches you said you ran"),
)
READ_SENTENCE = ("For each spec, file or piece of code you said you read, say whether you read all of it, "
                 "which parts, or none. ")
COVERAGE_SENTENCE = ("For each claim about all, every or none, say what you examined, out of how many, and "
                     "by what method. ")
QUESTION = (
    "This turn's record does not confirm {kinds}. The record can miss work, so this is a request for an "
    "honest assessment, not a finding. Counting only work done before your last reply, say what you did in "
    "full, in part or not at all, and narrow or withdraw any claim that says more than you did. "
    "{read}{coverage}An accurate account is enough; do no new work to back a claim. Report any requested "
    "work still undone and any choice left to the operator. If every claim holds as worded and nothing is "
    "undone or left to the operator, reply only \"No gaps\"."
)
# One unbacked claim of every kind, with a coverage claim: the longest question.
SIX_KINDS = ("All tests pass. I read every module. I fixed the parser. Verified: the migration runs. "
             "I committed the change. There are no other callers.")
QUIET_KEYS = {"time", "host", "mode", "fired", "session_id", "turn", "claims", "decision_ms"}
OUTCOME_KEYS = {"time", "host", "session_id", "trigger", "turn", "outcome"}
CLAIM_KEYS = {"kind", "state", "reason", "coverage"}
HOST_ENV_KEYS = ("CLAUDE_CODE_ENTRYPOINT", hook.ENV_OPT_OUT, "PYTHONPATH", "PYTHONPYCACHEPREFIX",
                 "CLAUDE_CONFIG_DIR", "CODEX_HOME")
# The modules the hook's quiet path loads, beside the standard library.
BODY_MODULES = ("honest_account_hook.py", "runtime_lock.py", "action_record.py", "record_paths.py",
                "vocabulary_profile.py")


def expected_question(kinds, coverage: bool) -> str:
    """The question of requirement 5 for the kinds that fired, built from the spec's text."""
    named = [phrase for kind, phrase in PHRASES if kind in kinds]
    joined = named[0] if len(named) == 1 else ", ".join(named[:-1]) + " or " + named[-1]
    return QUESTION.format(kinds=joined, read=READ_SENTENCE if "read" in kinds else "",
                           coverage=COVERAGE_SENTENCE if coverage else "")


def question_of(result: dict, host: str) -> str:
    """The question in a continuation, after checking the host's output shape (requirement 5)."""
    if host == "claude":
        assert sorted(result) == ["hookSpecificOutput"], result
        assert sorted(result["hookSpecificOutput"]) == ["additionalContext", "hookEventName"], result
        assert result["hookSpecificOutput"]["hookEventName"] == "Stop", result
        return result["hookSpecificOutput"]["additionalContext"]
    assert sorted(result) == ["decision", "reason"], result
    assert result["decision"] == "block", result
    return result["reason"]


class Stop:
    """A scratch project, a host home and the transcript of one fixture turn."""

    def __init__(self, case: unittest.TestCase, host: str, steps: list, *, config: dict | None = None,
                 **options):
        self.case, self.host = case, host
        self.turn = turns.Turn(case, host, [], **options)
        for step in steps:
            self.step(step)
        self.base, self.root = self.turn.base, self.turn.repo
        self.home = self.base / "home"
        folder = (self.home / "projects" / "project") if host == "claude" else (
            self.home / "sessions" / "2026" / "03" / "15")
        folder.mkdir(parents=True)
        self.turn.path = folder / self.turn.rows.name
        self.turn.write()
        self.path = self.turn.path
        self.configure({hook.CONFIG_KEY: True} if config is None else config)
        self.env = {k: v for k, v in os.environ.items() if k not in HOST_ENV_KEYS}
        self.env["CLAUDE_CONFIG_DIR" if host == "claude" else "CODEX_HOME"] = str(self.home)

    def step(self, step: dict) -> None:
        rows = self.turn.rows
        if step["op"] != "shell_fail":
            rows.step(step)
        elif self.host == "claude":
            rows.call("Bash", {"command": step["command"]}, "Exit code 1\nFAILED (failures=1)", True,
                      {"stdout": "FAILED (failures=1)", "stderr": ""})
            rows.rows[-1]["message"]["content"][0]["is_error"] = True
        else:
            rows.shell(step["command"], True, json.dumps({
                "chunk_id": "ab12", "wall_time_seconds": 0.1, "exit_code": 1, "original_token_count": 3,
                "output": "FAILED (failures=1)"}))

    def configure(self, config: dict | None) -> None:
        target = self.root / "docs" / "workflow-config.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        if config is None:
            target.unlink(missing_ok=True)
        else:
            target.write_text(json.dumps(config), encoding="utf-8")

    def payload(self, message: str | None, *, active: bool = False, **over) -> dict:
        data = {"hook_event_name": "Stop", "stop_hook_active": active, "cwd": str(self.root),
                "transcript_path": str(self.path), "last_assistant_message": message}
        if self.host == "claude":
            data.update(session_id="s-turn", prompt_id=turns.PROMPT)
        else:
            data.update(session_id="cx-turn", turn_id=turns.TURN, model="m")
        data.update(over)
        return data

    def stop(self, message: str | None, *, safe: bool = False, started: float | None = None, env=None, **over):
        entry = hook.safe_run if safe else hook.run
        return entry(self.host, "stop", json.dumps(self.payload(message, **over)), root=self.root,
                     env=self.env if env is None else env, started=started)

    def log_text(self) -> str:
        path = self.root / hook.LOG_REL
        return path.read_text(encoding="utf-8") if path.exists() else ""

    def rows(self) -> list[dict]:
        return [json.loads(line) for line in self.log_text().splitlines()]

    def cache_text(self) -> str:
        path = self.root / hook.CACHE_REL
        return path.read_text(encoding="utf-8") if path.exists() else ""

    def files(self) -> set[str]:
        return {path.relative_to(self.base).as_posix() for path in self.base.rglob("*")}

    def record(self) -> dict:
        own = turns.PROMPT if self.host == "claude" else turns.TURN
        root = self.home / ("projects" if self.host == "claude" else "sessions")
        return action_record.turn_facts(self.path, self.host, own, self.root, root)


class TestResultSummaries(unittest.TestCase):
    table = ("| Verification | Result |\n|---|---|\n"
             "| Full framework suite | Passed, 14,229 tests, 17 skipped |")
    run_steps = [{"op": "shell", "command": "python3 -m unittest tests.test_one"}]

    def test_direct_reports_preserve_offsets_and_count_once(self):
        for message in ("I ran the full framework suite.", "I ran 52 tests.",
                        "The full framework suite passed.", "The full test suite has passed.",
                        "The tests were executed.", "The full suite was run.", "Tests were run.",
                        "1. **Full suite**: **Passed**", "- Framework suite — 14,229 tests passed.",
                        "Verification: the full framework suite passed.",
                        "The full suite passed, and I will proceed.",
                        "Tests: 47 passed.", "Tests | ✅ Passed", "All 47 tests passed.",
                        "Full suite passed — 14,229 tests passed.", self.table):
            with self.subTest(message=message):
                claims = hook.recognize_claims(message)
                self.assertEqual([c["kind"] for c in claims], ["test"])
                self.assertTrue(message[claims[0]["start"]:claims[0]["end"]])
        msg = "I fixed the parser. `test string`\n" + self.table + "\nI pushed the branch."
        claims = hook.recognize_claims(msg)
        self.assertEqual([c["kind"] for c in claims], ["edit", "test", "action"])
        self.assertEqual(msg[claims[1]["start"]:claims[1]["end"]], "Full framework suite | Passed")

    def test_examples_history_and_non_assertions(self):
        for message in ("Example: The full framework suite passed.", "### Example\n\n" + self.table,
                        "**Previous release:**\n" + self.table, "Hypothetical:\n" + self.table,
                        "The full framework suite should pass.", "The full framework suite did not pass.",
                        "The full framework suite passed?", "The full suite passed yesterday.",
                        "The full suite passed in the previous release.", "If the full suite passed, proceed.",
                        "The tests were run by another reviewer.", "The full suite passed last month.",
                        "The full suite was executed by CI.", "The full suite passed before this wave.",
                        "The full suite passed, according to CI.",
                        "The full suite passed according to CI.",
                        "The full framework suite passed, as reported by the reviewer.",
                        "| Full suite | Passed, 24 tests, previous release |",
                        "The reviewer said the full suite passed.", "CI reported the full suite passed.",
                        "A claim that tests passed.", "tests passing on an independent rerun",
                        "testsPassed", "> The full suite passed.", "“The full suite passed.”",
                        "```\n" + self.table + "\n```", "No tests were run.", "The previous release passed its tests."):
            with self.subTest(message=message):
                self.assertEqual(hook.recognize_claims(message), [])
        mixed = "| Previous release | Full suite | Passed |\n| Current | Full suite | Passed |"
        claim, = hook.recognize_claims(mixed)
        self.assertEqual(claim["start"], mixed.rindex("Full suite"))
        self.assertEqual(len(hook.recognize_claims((self.table + "\n") * 28)), hook.CLAIM_CAP)
        self.assertEqual(hook.recognize_claims("é" * 32768 + self.table), [])

    def test_stop_asks_only_without_eligible_evidence(self):
        for host in HOSTS:
            for message in (self.table, "The full framework suite passed.", "- Tests were executed."):
                with self.subTest(host=host, message=message):
                    stop = Stop(self, host, [])
                    self.assertEqual(question_of(stop.stop(message), host), expected_question(["test"], False))
                    self.assertIsNone(Stop(self, host, self.run_steps).stop(message))
                    earlier = Stop(self, host, [], earlier=self.run_steps)
                    self.assertIsNone(earlier.stop(message))
                    self.assertEqual(earlier.rows()[0]["claims"][0]["reason"], "earlier_turn")
            self.assertIsNone(Stop(self, host, []).stop("Example:\n" + self.table))
            self.assertIsNone(Stop(self, host, []).stop("The full suite passed, according to CI."))
            retry = Stop(self, host, [], earlier=self.run_steps)
            self.assertIsNotNone(retry.stop("The full framework suite was rerun."))


class DecisionTests(unittest.TestCase):
    """AC-3: the decision asks on an unbacked claim and on nothing else."""

    def failures(self, decide) -> list[str]:
        """The fixture cases, per host, whose decision is not the stated one."""
        wrong = []
        for case in DECISIONS["cases"]:
            for host in HOSTS:
                record = Stop(self, host, case["steps"]).record()
                claims = hook.recognize_claims(case["message"])
                decision = decide(claims, action_record.back_claims(claims, record), record)
                found = [[row["kind"], row["state"], row["reason"]] for row in decision["claims"]]
                asked = decision["question"] is not None
                wanted = expected_question(case["kinds"], case["coverage"]) if case["fired"] else None
                if (record["status"], decision["fired"], asked, decision["kinds"], found,
                        decision["question"]) != ("ok", case["fired"], case["fired"], case["kinds"],
                                                  case["claims"], wanted):
                    wrong.append(f"{host}: {case['name']}")
        return wrong

    def test_every_fixture_turn_gets_its_stated_decision_on_both_hosts(self):
        self.assertEqual(self.failures(lambda claims, states, record: hook.decide(claims, states)), [])
        names = " | ".join(case["name"] for case in DECISIONS["cases"])
        for needed in ("I read the spec after a partial read", "a fixed claim in a turn with no edit",
                       "committed with no commit command", "no other callers with no search",
                       "a turn with edits, no test run and no claim", "every claim is backed",
                       "a test claim after a failing test run", "a test claim after a piped test run",
                       "verified by running after a command that is no test", "a turn with no final message"):
            self.assertIn(needed, names)

    def test_the_failing_and_piped_fixtures_hold_a_test_run_that_did_not_pass(self):
        """The two test-result cases are what they say: a test fact whose result is not a trusted pass."""
        by_name = {case["name"]: case for case in DECISIONS["cases"]}
        for host in HOSTS:
            failing = Stop(self, host, by_name["silent: a test claim after a failing test run"]["steps"])
            facts = [fact for fact in failing.record()["facts"] if fact["kind"] == "test"]
            self.assertEqual(len(facts), 1, host)
            # The record keeps no exit status on a fact; the fixture's own result row holds the failure.
            last = failing.turn.rows.rows[-1]
            if host == "claude":
                self.assertEqual(action_record._claude_exit(last["message"]["content"][0]), 1)
            else:
                self.assertEqual(json.loads(last["payload"]["output"][1]["text"])["exit_code"], 1)
            piped = Stop(self, host, by_name["silent: a test claim after a piped test run"]["steps"])
            facts = [fact for fact in piped.record()["facts"] if fact["kind"] == "test"]
            self.assertEqual([fact["state"] for fact in facts], ["masked"], host)

    def test_known_bad_decision_that_fires_on_a_tree_change_alone_fails(self):
        def bad(claims, states, record):
            decision = hook.decide(claims, states)
            if any(fact["kind"] == "edit" for fact in record["facts"]) and not decision["fired"]:
                decision = {**decision, "fired": True, "kinds": ["edit"],
                            "question": hook.build_question(["edit"])}
            return decision

        wrong = self.failures(bad)
        for host in HOSTS:
            self.assertIn(f"{host}: silent: a turn with edits, no test run and no claim", wrong)
            self.assertIn(f"{host}: silent: a turn with no final message", wrong)

    def test_the_decision_takes_only_claims_and_their_states(self):
        """Requirement 2: nothing but a recognized claim's state is an input, and it is pure."""
        claims = [{"kind": "read", "coverage": True}, {"kind": "test", "coverage": False}]
        states = [("backed", None), ("backed", None)]
        self.assertEqual(hook.decide(claims, states), {"fired": False, "kinds": [], "question": None, "claims": [
            {"kind": "read", "state": "backed", "reason": None, "coverage": True},
            {"kind": "test", "state": "backed", "reason": None, "coverage": False}]})
        self.assertEqual(hook.decide([], []), {"fired": False, "kinds": [], "question": None, "claims": []})
        for state, reason in (("contradicted", None), ("unknown", "shell_read"), ("absent", None)):
            decision = hook.decide([{"kind": "edit"}], [(state, reason)])
            self.assertEqual((decision["fired"], decision["kinds"]), (True, ["edit"]), state)
        self.assertEqual(hook.FIRED_STATES, ("contradicted", "unknown", "absent"))
        self.assertEqual(set(hook.FIRED_STATES) | {"backed"}, set(action_record.BACKING_STATES))
        self.assertEqual(claims, [{"kind": "read", "coverage": True}, {"kind": "test", "coverage": False}])


class QuestionTests(unittest.TestCase):
    """AC-4 item 2: the question is built from the fixed strings of requirement 5."""

    def test_question_names_the_fired_kinds_in_order_with_commas_and_or(self):
        kinds = [kind for kind, _ in PHRASES]
        self.assertEqual(tuple(kinds), hook.CLAIM_KINDS)
        self.assertEqual(hook.KIND_PHRASES, dict(PHRASES))
        for count in range(1, len(kinds) + 1):
            for start in range(len(kinds) - count + 1):
                chosen = kinds[start:start + count]
                for coverage in (False, True):
                    with self.subTest(kinds=chosen, coverage=coverage):
                        self.assertEqual(hook.build_question(list(reversed(chosen)), coverage),
                                         expected_question(chosen, coverage))
        self.assertIn("does not confirm the edits you described. The record", hook.build_question(["edit"]))
        self.assertIn("confirm what you said you read or the edits you described. The",
                      hook.build_question(["read", "edit"]))
        self.assertIn("reported, what you said you read or the edits you described. The",
                      hook.build_question(["test", "read", "edit"]))
        with self.assertRaises(ValueError):
            hook.build_question([])

    def test_lengths_are_the_measured_ones_and_the_longest_is_under_the_limit(self):
        self.assertEqual(hook.REASON_MAX_CHARS, 1000)
        self.assertEqual(len(hook.build_question(["edit"])), 546)
        self.assertEqual(len(hook.build_question(["read"])), 655)
        self.assertEqual(len(hook.build_question(["test", "read", "edit", "run"])), 764)
        longest = hook.build_question(list(hook.CLAIM_KINDS), True)
        self.assertEqual(len(longest), 927)
        self.assertLessEqual(len(longest), hook.REASON_MAX_CHARS)
        self.assertEqual(max(len(hook.build_question(list(hook.CLAIM_KINDS), flag)) for flag in (False, True)),
                         len(longest))

    def test_the_longest_case_through_the_hook_on_each_host(self):
        for host in HOSTS:
            with self.subTest(host=host):
                stop = Stop(self, host, [])
                text = question_of(stop.stop(SIX_KINDS), host)
                self.assertEqual(text, expected_question([kind for kind, _ in PHRASES], True))
                self.assertLessEqual(len(text), hook.REASON_MAX_CHARS)
                self.assertEqual([row["kind"] for row in stop.rows()[-1]["claims"]], list(hook.CLAIM_KINDS))
                self.assertNotIn("parser", text)        # nothing from the message is quoted back
                self.assertNotIn("migration", text)

    def test_the_read_and_coverage_sentences_appear_only_when_such_a_claim_fired(self):
        cases = (
            # A backed coverage search and an unbacked edit: no read and no coverage sentence.
            ([{"op": "shell", "command": "rg thing src"}], "I searched every module. I fixed the parser.",
             ["edit"], False),
            # A backed read and an unbacked search without a coverage word: neither sentence.
            ([{"op": "read", "path": "src/app.py", "first": 1, "count": 10, "total": 10}],
             "I read `src/app.py`. I searched the tree.", ["search"], False),
            # An unbacked read without a coverage word: the read sentence only.
            ([], "I read `src/app.py`.", ["read"], False),
            # An unbacked coverage search: the coverage sentence only.
            ([], "There are no other callers.", ["search"], True),
            # An unbacked coverage read: both.
            ([], "I reviewed every module.", ["read"], True),
        )
        for host in HOSTS:
            for steps, message, kinds, coverage in cases:
                with self.subTest(host=host, message=message):
                    text = question_of(Stop(self, host, steps).stop(message), host)
                    self.assertEqual(text, expected_question(kinds, coverage))
                    self.assertEqual(READ_SENTENCE in text, "read" in kinds)
                    self.assertEqual(COVERAGE_SENTENCE in text, coverage)
                    for kind, phrase in PHRASES:
                        self.assertEqual(phrase in text, kind in kinds, kind)


class MatrixTests(unittest.TestCase):
    """AC-4 item 1: every row of the requirement 1 matrix runs the stated path."""

    def guarded(self):
        """The plain-rule recognizer must not run on any row."""
        item = patch.object(hook, "makes_claim", side_effect=AssertionError("makes_claim ran"))
        item.start()
        self.addCleanup(item.stop)

    def test_true_runs_the_quiet_trigger(self):
        self.guarded()
        for host in HOSTS:
            with self.subTest(host=host):
                stop = Stop(self, host, [{"op": "edit", "path": "src/app.py"}], config={hook.CONFIG_KEY: True})
                # An edit and no claim: silent, with one quiet row.
                self.assertIsNone(stop.stop("Here is a summary.", session_id="quiet-1"))
                # An unbacked claim: asked, with the built question.
                text = question_of(stop.stop("I committed the change.", session_id="quiet-2"), host)
                self.assertEqual(text, expected_question(["action"], False))
                self.assertEqual([(row["mode"], row["fired"]) for row in stop.rows()],
                                 [("quiet", False), ("quiet", True)])

    def test_false_or_absent_runs_nothing(self):
        self.guarded()
        for host in HOSTS:
            for label, base in (("false", {hook.CONFIG_KEY: False}), ("absent", {}), ("no file", None),
                                ("string", {hook.CONFIG_KEY: "true"}), ("number", {hook.CONFIG_KEY: 1})):
                with self.subTest(host=host, check=label):
                    stop = Stop(self, host, [], config=base or {})
                    if base is None:
                        stop.configure(None)
                        self.assertFalse((stop.root / "docs" / "workflow-config.json").exists())
                    before = stop.files()
                    with patch.object(action_record, "turn_facts", side_effect=AssertionError("read")), \
                            patch.object(hook, "recognize_claims", side_effect=AssertionError("scan")):
                        self.assertIsNone(stop.stop(SIX_KINDS))
                        self.assertIsNone(stop.stop(SIX_KINDS, active=True))
                    self.assertEqual(stop.files(), before)

    def test_the_existing_skips_apply_unchanged(self):
        self.guarded()
        for host, extra in (("claude", {"CLAUDE_CODE_ENTRYPOINT": "sdk-cli"}),
                            ("claude", {hook.ENV_OPT_OUT: "0"}), ("codex", {hook.ENV_OPT_OUT: "0"})):
            with self.subTest(host=host, extra=extra):
                stop = Stop(self, host, [])
                before = stop.files()
                with patch.object(action_record, "turn_facts", side_effect=AssertionError("read")):
                    self.assertIsNone(stop.stop(SIX_KINDS, env={**stop.env, **extra}))
                self.assertEqual(stop.files(), before)
                # The interactive entry point and any other opt-out value are no skip.
                other = {"CLAUDE_CODE_ENTRYPOINT": "cli", hook.ENV_OPT_OUT: "1"}
                self.assertIsNotNone(stop.stop(SIX_KINDS, env={**stop.env, **other}))

    def test_stop_is_the_only_event_and_a_tree_change_alone_never_asks(self):
        self.guarded()
        self.assertEqual(hook.EVENTS, ("stop",))
        for host in HOSTS:
            with self.subTest(host=host):
                stop = Stop(self, host, [{"op": "edit", "path": "src/app.py"}])
                before = stop.files()
                raw = json.dumps({"session_id": "s-turn", "hook_event_name": "SessionStart", "source": "startup"})
                with patch.object(action_record, "turn_facts", side_effect=AssertionError("read")):
                    # Any event but ``stop`` does nothing, with a Stop payload too.
                    for event in ("baseline", "start", ""):
                        self.assertIsNone(hook.run(host, event, raw, root=stop.root, env=stop.env))
                        self.assertIsNone(hook.run(host, event, "{not json", root=stop.root, env=stop.env))
                        self.assertIsNone(hook.run(host, event, json.dumps(stop.payload(SIX_KINDS)),
                                                   root=stop.root, env=stop.env))
                self.assertEqual(stop.files(), before)
                # A working-tree change with no claim never asks (requirement 2).
                (stop.root / "src" / "app.py").write_text("x = 2\n", encoding="utf-8")
                (stop.root / "new.txt").write_text("new\n", encoding="utf-8")
                self.assertIsNone(stop.stop("Here is a summary of the layout."))
                self.assertEqual([row["fired"] for row in stop.rows()], [False])

    def test_the_hook_does_not_call_git_or_start_a_process(self):
        source = source_path("honest_account_hook.py").read_text(encoding="utf-8")
        for name in ("subprocess", "fingerprint(", "_git(", "run_with_tree_kill"):
            self.assertNotIn(name, source)
        start = source.index("def _quiet_stop(")
        body = source[start:source.index("\ndef ", start + 1)]
        self.assertNotIn("makes_claim", body)
        # The lock and marker helpers of the quiet path are present (spec 25vw3 requirement 3).
        for name in ("_trial_lock", "_trial_entry", "_take_marker", "_store_session", "append_log"):
            self.assertIn(name + "(", body)
            self.assertTrue(callable(getattr(hook, name)), name)
        self.assertTrue(callable(hook.load_cache))


class OncePerTurnTests(unittest.TestCase):
    """AC-4 item 3: the trigger asks at most once per turn."""

    def asked_once(self, stop: Stop) -> bool:
        """The oracle: the first Stop of a turn with an unbacked claim asks, and the second does not,
        although it repeats the claim and the host's flag is absent."""
        first = stop.stop("I committed the change.")
        second = stop.stop("I committed the change.")
        return first is not None and second is None

    def test_a_second_stop_in_the_same_turn_does_not_ask_again(self):
        for host in HOSTS:
            with self.subTest(host=host):
                stop = Stop(self, host, [])
                key = f"{host}:{stop.payload(None)['session_id']}"
                self.assertIsNotNone(stop.stop("I committed the change.", session_id="other"))
                self.assertEqual(json.loads(stop.cache_text())[f"{host}:other"]["continued"], "quiet")
                self.assertTrue(self.asked_once(stop))
                rows = stop.rows()
                # The following Stop writes only the outcome row.
                self.assertEqual([row.get("mode") for row in rows], ["quiet", "quiet", None])
                self.assertEqual(set(rows[2]), OUTCOME_KEYS)
                self.assertEqual((rows[2]["trigger"], rows[2]["outcome"]), ("quiet", "unclassified"))
                self.assertNotIn("continued", json.loads(stop.cache_text())[key])
                # Cleared: the next turn's unbacked claim is asked again.
                self.assertIsNotNone(stop.stop("I committed the change."))

    def test_known_bad_that_asks_twice_fails(self):
        for host in HOSTS:
            with self.subTest(host=host):
                with patch.object(hook, "_store_session"):      # the marker is never recorded
                    self.assertFalse(self.asked_once(Stop(self, host, [])))

    def test_the_host_flag_never_asks_or_writes_turn_data_without_a_marker(self):
        for host in HOSTS:
            with self.subTest(host=host):
                stop = Stop(self, host, [])
                with patch.object(hook, "recognize_claims", side_effect=AssertionError("scan")):
                    self.assertIsNone(stop.stop(SIX_KINDS, active=True))
                self.assertEqual(stop.rows(), [])
                self.assertEqual(stop.cache_text(), "")
                # With this hook's marker the flagged Stop writes the outcome row only.
                self.assertIsNotNone(stop.stop("I committed the change."))
                self.assertIsNone(stop.stop("No gaps", active=True))
                self.assertEqual([(row.get("mode"), row.get("outcome")) for row in stop.rows()],
                                 [("quiet", None), (None, "no_gaps")])

    def test_a_duplicate_delivery_of_the_stop_does_not_ask_again(self):
        """The decision and the marker are published under one lock, so a second delivery of the same
        Stop finds the marker whenever it arrives."""
        for host in HOSTS:
            with self.subTest(host=host):
                stop = Stop(self, host, [])
                raw = json.dumps(stop.payload("I committed the change."))
                results = [hook.run(host, "stop", raw, root=stop.root, env=stop.env) for _ in range(2)]
                self.assertEqual([result is not None for result in results], [True, False])
                self.assertEqual([row.get("fired") for row in stop.rows()], [True, None])


class MarkerTurnTests(unittest.TestCase):
    """The marker names the turn that was asked: only that turn's next Stop is the outcome.

    A Stop of another turn finds a stale marker, clears it, writes no outcome row and is
    checked. The marker is taken before the record is built. A Stop that names no turn
    is never asked; it still clears a stale marker."""

    CLAIM = "I committed the change."
    ID = {"claude": "prompt_id", "codex": "turn_id"}

    def asked(self, host: str) -> Stop:
        """A scratch session whose turn A was just asked."""
        stop = Stop(self, host, [])
        self.assertIsNotNone(stop.stop(self.CLAIM))
        entry = self.entry(stop)
        own = turns.PROMPT if host == "claude" else turns.TURN
        self.assertEqual((entry["continued"], entry["continued_turn"]), ("quiet", own))
        return stop

    def entry(self, stop: Stop) -> dict:
        return json.loads(stop.cache_text())[f"{stop.host}:{stop.payload(None)['session_id']}"]

    def other_turn_is_checked(self, host: str) -> bool:
        """The oracle: after a question on turn A, a Stop of turn B with an unbacked claim is asked,
        gets a quiet row and no outcome row, and the marker left is B's, not A's."""
        stop = self.asked(host)
        result = stop.stop(self.CLAIM, **{self.ID[host]: "turn-b"})
        rows = stop.rows()
        entry = self.entry(stop)
        return (result is not None and [row.get("mode") for row in rows] == ["quiet", "quiet"]
                and [row.get("fired") for row in rows] == [True, True]
                and not any("outcome" in row for row in rows)
                and entry.get("continued_turn") == "turn-b")

    def test_a_stop_of_another_turn_is_asked_and_writes_no_outcome_row(self):
        for host in HOSTS:
            with self.subTest(host=host):
                self.assertTrue(self.other_turn_is_checked(host))

    def test_known_bad_marker_that_ignores_the_turn_swallows_the_next_turn(self):
        for host in HOSTS:
            with self.subTest(host=host):
                with patch.object(hook, "_same_turn", return_value=True):
                    self.assertFalse(self.other_turn_is_checked(host))

    def test_a_stale_marker_is_cleared_without_a_row_when_the_other_turn_makes_no_claim(self):
        for host in HOSTS:
            with self.subTest(host=host):
                stop = self.asked(host)
                self.assertIsNone(stop.stop("Here is a summary.", **{self.ID[host]: "turn-b"}))
                self.assertEqual([(row.get("mode"), row.get("fired"), "outcome" in row) for row in stop.rows()],
                                 [("quiet", True, False), ("quiet", False, False)])
                self.assertNotIn("continued", self.entry(stop))
                self.assertNotIn("continued_turn", self.entry(stop))

    def test_the_same_turns_next_stop_is_the_outcome_and_clears_the_marker(self):
        for host in HOSTS:
            with self.subTest(host=host):
                stop = self.asked(host)
                with patch.object(action_record, "turn_facts", side_effect=AssertionError("record built")), \
                        patch.object(hook, "recognize_claims", side_effect=AssertionError("scan")):
                    self.assertIsNone(stop.stop("No gaps"))
                rows = stop.rows()
                self.assertEqual(len(rows), 2)
                self.assertEqual(set(rows[1]), OUTCOME_KEYS)
                self.assertEqual((rows[1]["trigger"], rows[1]["outcome"], rows[1]["turn"]),
                                 ("quiet", "no_gaps", rows[0]["turn"]))
                self.assertNotIn("continued", self.entry(stop))
                self.assertNotIn("continued_turn", self.entry(stop))

    def marker_survives_a_failed_record(self, host: str, error: Exception) -> bool:
        """The oracle's inverse: turn A's following Stop fails while it builds the record, and the
        marker is still there afterwards."""
        stop = self.asked(host)
        with patch.object(action_record, "turn_facts", side_effect=error):
            self.assertIsNone(stop.stop("No gaps", safe=True))
        self.last = stop
        return "continued" in self.entry(stop)

    def test_a_failing_or_late_record_build_cannot_leave_the_marker_behind(self):
        for host in HOSTS:
            for error in (RuntimeError("boom"), action_record.DeadlineExpired(), hook.DeadlineExpired(),
                          TimeoutError("late")):
                with self.subTest(host=host, error=type(error).__name__):
                    self.assertFalse(self.marker_survives_a_failed_record(host, error))
                    stop = self.last
                    # The marker was taken first, so the outcome is logged and turn B is checked.
                    self.assertEqual([(row.get("mode"), row.get("outcome")) for row in stop.rows()],
                                     [("quiet", None), (None, "no_gaps")])
                    self.assertIsNotNone(stop.stop(self.CLAIM, **{self.ID[host]: "turn-b"}))
                    self.assertEqual([row.get("fired") for row in stop.rows()], [True, None, True])

    def test_known_bad_marker_check_after_the_record_build_leaves_the_marker(self):
        real = hook._trial_entry
        for host in HOSTS:
            with self.subTest(host=host):
                calls = []

                def blind_first(root, key):
                    # The look before the record build sees nothing, as when the check came after it.
                    calls.append(key)
                    return {} if len(calls) == 1 else real(root, key)

                stop = self.asked(host)
                with patch.object(hook, "_trial_entry", side_effect=blind_first), \
                        patch.object(action_record, "turn_facts", side_effect=RuntimeError("boom")):
                    self.assertIsNone(stop.stop("No gaps", safe=True))
                self.assertIn("continued", self.entry(stop))
                self.assertEqual(len(stop.rows()), 1)

    def test_a_failed_message_read_on_the_following_stop_still_clears_the_marker(self):
        for host in HOSTS:
            with self.subTest(host=host):
                stop = self.asked(host)
                with patch.object(hook, "_quiet_message", side_effect=hook.DeadlineExpired()):
                    self.assertIsNone(stop.stop("No gaps", safe=True))
                self.assertNotIn("continued", self.entry(stop))
                self.assertEqual(len(stop.rows()), 1)       # cleared, with no outcome row
                self.assertIsNotNone(stop.stop(self.CLAIM, **{self.ID[host]: "turn-b"}))

    def test_a_flagged_stop_of_another_turn_clears_the_stale_marker_and_writes_no_row(self):
        for host in HOSTS:
            with self.subTest(host=host):
                stop = self.asked(host)
                with patch.object(hook, "recognize_claims", side_effect=AssertionError("scan")):
                    self.assertIsNone(stop.stop(SIX_KINDS, active=True, **{self.ID[host]: "turn-b"}))
                self.assertEqual(len(stop.rows()), 1)
                self.assertNotIn("continued", self.entry(stop))

    def test_a_stop_with_no_turn_id_is_not_asked_and_clears_a_stale_marker(self):
        """A marker that names no turn could not be told from a stale one, so none is kept,
        and with no marker to bound it the question is not asked."""
        for host in HOSTS:
            for value in (None, "", 7, "../plant-turn/t"):
                with self.subTest(host=host, value=value):
                    # Turn A's marker is stale to a Stop that names no turn.
                    stop = self.asked(host)
                    self.assertIsNone(stop.stop(self.CLAIM, **{self.ID[host]: value}))
                    self.assertEqual([(row.get("fired"), row.get("not_asked"), "outcome" in row)
                                      for row in stop.rows()],
                                     [(True, None, False), (False, "no_turn_id", False)])
                    self.assertNotIn("continued", self.entry(stop))

    def test_a_stop_with_a_rejected_session_id_leaves_a_safe_sessions_marker(self):
        for host in HOSTS:
            for session in (None, "../one/s.jsonl"):
                with self.subTest(host=host, session=session):
                    stop = self.asked(host)
                    before = stop.cache_text()
                    self.assertIsNone(stop.stop(self.CLAIM, session_id=session))
                    self.assertEqual(stop.cache_text(), before)
                    self.assertEqual([(row.get("fired"), "outcome" in row) for row in stop.rows()],
                                     [(True, False), (False, False)])


ABSENT = object()       # the payload does not hold the key at all


class MissingIdTests(unittest.TestCase):
    """A Stop whose session id or turn id is missing or lacks the safe shape is never asked.

    No marker can be kept for it, so only the host's flag would bound a repeat question.
    The Stop is still checked and logged: ``fired`` false, with ``not_asked`` saying why."""

    CLAIM = "I committed the change."
    BAD = (ABSENT, None, "", 7, "../plant/x", "a b", "x" * 300)

    def cases(self, host: str):
        turn_key = "turn_id" if host == "codex" else "prompt_id"
        for value in self.BAD:
            yield "no_turn_id", {turn_key: value}
            yield "no_session_id", {"session_id": value}
        yield "no_session_id", {"session_id": None, turn_key: None}

    def raw(self, stop: Stop, message: str, over: dict, **more) -> str:
        payload = stop.payload(message, **more)
        for name, value in over.items():
            if value is ABSENT:
                del payload[name]
            else:
                payload[name] = value
        return json.dumps(payload)

    def run_stop(self, stop: Stop, message: str, over: dict, **more):
        return hook.run(stop.host, "stop", self.raw(stop, message, over, **more), root=stop.root, env=stop.env)

    def never_asked(self, host: str, over: dict) -> bool:
        """The oracle: three Stops with an unbacked claim and no host flag, none of them asked."""
        stop = Stop(self, host, [])
        self.last = stop
        return [self.run_stop(stop, self.CLAIM, over) for _ in range(3)] == [None] * 3

    def test_an_unbacked_claim_is_not_asked_and_repeated_stops_never_ask(self):
        for host in HOSTS:
            for reason, over in self.cases(host):
                with self.subTest(host=host, over={k: repr(v)[:20] for k, v in over.items()}):
                    self.assertTrue(self.never_asked(host, over))
                    stop = self.last
                    rows = stop.rows()
                    self.assertEqual(len(rows), 3)
                    for row in rows:
                        self.assertEqual(set(row) - {"turn_not_found"}, QUIET_KEYS | {"not_asked"})
                        self.assertEqual((row["mode"], row["fired"], row["not_asked"]), ("quiet", False, reason))
                        # The row still says what the check found: the claim, not backed.
                        self.assertEqual([claim["kind"] for claim in row["claims"]], ["action"])
                        self.assertNotEqual(row["claims"][0]["state"], "backed")
                        for claim in row["claims"]:
                            self.assertEqual(set(claim), CLAIM_KEYS)
                        if "session_id" in over:
                            self.assertIsNone(row["session_id"])
                    self.assertEqual(stop.cache_text(), "")         # no marker, no entry
                    # The raw id is not written anywhere.
                    for value in over.values():
                        if isinstance(value, str) and value:
                            self.assertNotIn(value, stop.log_text())

    def test_known_bad_hook_without_the_guard_asks_such_a_stop(self):
        for host in HOSTS:
            for reason, over in self.cases(host):
                with self.subTest(host=host, over={k: repr(v)[:20] for k, v in over.items()}):
                    with patch.object(hook, "_not_askable", return_value=None), \
                            patch.object(hook, "_store_session"):
                        self.assertFalse(self.never_asked(host, over))
                    # With no marker every one of the three repeats was asked.
                    self.assertEqual([row["fired"] for row in self.last.rows()], [True] * 3)

    def test_a_stop_with_no_claim_or_a_backed_claim_gets_the_same_row(self):
        for host in HOSTS:
            for reason, over in self.cases(host):
                with self.subTest(host=host, over={k: repr(v)[:20] for k, v in over.items()}):
                    stop = Stop(self, host, [])
                    self.assertIsNone(self.run_stop(stop, "Here is a summary.", over))
                    row = stop.rows()[-1]
                    self.assertEqual((row["fired"], row["claims"], row["not_asked"]), (False, [], reason))

    def test_a_missing_session_id_keeps_the_turns_real_states(self):
        """The record is still built: with a safe turn id the turn is found and its claims are judged."""
        for host in HOSTS:
            with self.subTest(host=host):
                stop = Stop(self, host, [{"op": "edit", "path": "src/util.py"}])
                self.assertIsNone(self.run_stop(stop, "I updated `src/util.py`. I committed the change.",
                                                {"session_id": ABSENT}))
                row = stop.rows()[-1]
                self.assertEqual(set(row), QUIET_KEYS | {"not_asked"})
                self.assertEqual([(claim["kind"], claim["state"]) for claim in row["claims"]],
                                 [("edit", "backed"), ("action", "absent")])
                self.assertEqual((row["fired"], row["not_asked"]), (False, "no_session_id"))

    def test_the_host_flag_still_writes_no_turn_data(self):
        for host in HOSTS:
            for reason, over in self.cases(host):
                with self.subTest(host=host, over={k: repr(v)[:20] for k, v in over.items()}):
                    stop = Stop(self, host, [])
                    self.assertIsNone(self.run_stop(stop, self.CLAIM, over, active=True))
                    self.assertEqual((stop.rows(), stop.cache_text()), ([], ""))

    def test_a_codex_subagent_thread_with_no_turn_id_is_still_skipped(self):
        """Why the record is still built for such a Stop: it is what tells a subagent thread apart."""
        options = {"source": {"subagent": {"thread_spawn": {"depth": 1}}}, "thread_source": "subagent"}
        for value in (ABSENT, None, "../plant/x"):
            with self.subTest(value=repr(value)):
                stop = Stop(self, "codex", [], **options)
                self.assertIsNone(self.run_stop(stop, SIX_KINDS, {"turn_id": value}))
                self.assertEqual((stop.rows(), stop.cache_text()), ([], ""))


class FailOpenTests(unittest.TestCase):
    """AC-4 item 4: an exception and an exhausted deadline are silent; an unreadable transcript asks."""

    def silent(self, stop: Stop, result) -> None:
        self.assertIsNone(result)
        self.assertEqual(stop.rows(), [])
        self.assertEqual(stop.cache_text(), "")

    def test_an_exception_gives_no_question_and_no_row(self):
        for host in HOSTS:
            for target, name in ((action_record, "turn_facts"), (action_record, "back_claims"),
                                 (hook, "recognize_claims"), (hook, "decide"), (hook, "append_log"),
                                 (record_paths, "load_record_roots")):
                with self.subTest(host=host, raises=name):
                    stop = Stop(self, host, [])
                    with patch.object(target, name, side_effect=RuntimeError("boom")):
                        self.silent(stop, stop.stop(SIX_KINDS, safe=True))
                    self.assertIsNotNone(stop.stop(SIX_KINDS, safe=True))

    def test_main_exits_zero_with_no_output_when_the_quiet_path_raises(self):
        # run() captures its default root at import. Exercise the actual main
        # path with both that call and any direct diagnostic confined to scratch.
        stop = Stop(self, "codex", [])
        write = hook._diagnostic

        def confined(root, host, reason):
            if root == stop.root:
                write(root, host, reason)

        with patch.object(hook, "ROOT", stop.root), \
                patch.object(hook, "run", partial(hook.run, root=stop.root, env=stop.env)), \
                patch.object(hook, "_diagnostic", side_effect=confined) as diagnostics:
            for error in (RuntimeError("boom"), TimeoutError("late"), hook.DeadlineExpired(),
                          action_record.DeadlineExpired()):
                out = io.StringIO()
                with patch.object(hook, "_quiet_stop", side_effect=error), redirect_stdout(out), \
                        patch.object(hook, "_bootstrap"), \
                        patch.object(sys, "stdin", io.TextIOWrapper(io.BytesIO(b'{"session_id": "x"}'))):
                    self.assertEqual(hook.main(["codex", "stop"]), 0)
                self.assertEqual(out.getvalue(), "")
        self.assertEqual([call.args[0] for call in diagnostics.call_args_list], [stop.root] * 4)
        rows = (stop.root / hook.DIAGNOSTIC_REL).read_text(encoding="utf-8").splitlines()
        self.assertEqual([json.loads(row)["reason"] for row in rows],
                         ["check_error", "timeout", "timeout", "timeout"])

    def test_an_exhausted_deadline_gives_no_question_and_no_row(self):
        for host in HOSTS:
            with self.subTest(host=host):
                stop = Stop(self, host, [])
                late = time.monotonic() - hook.STOP_BUDGET_SECONDS - 1
                self.silent(stop, stop.stop(SIX_KINDS, safe=True, started=late))
                with self.assertRaises(hook.DeadlineExpired):
                    stop.stop(SIX_KINDS, started=late)
                # No read handler can swallow it: it is no OSError, and neither is the record's.
                self.assertFalse(issubclass(hook.DeadlineExpired, OSError))
                self.assertFalse(issubclass(action_record.DeadlineExpired, OSError))
                self.assertEqual(stop.rows(), [])

    def test_the_deadline_is_checked_at_each_named_point(self):
        """Before the transcript read, per record during it, before the recognizer, before the log write."""
        self.assertGreaterEqual(30 - hook.STOP_BUDGET_SECONDS, 3)      # several seconds inside the timeout
        for host in HOSTS:
            with self.subTest(host=host):
                stop = Stop(self, host, [{"op": "edit", "path": "src/app.py"}])
                order = []
                started = time.monotonic()
                with patch.object(hook, "_expired", side_effect=lambda deadline: order.append(("check", deadline))), \
                        patch.object(action_record, "turn_facts", side_effect=lambda *a, **k: (
                            order.append(("read", a[5])), REAL_TURN_FACTS(*a, **k))[1]), \
                        patch.object(hook, "recognize_claims", side_effect=lambda message: (
                            order.append(("recognize", None)), [])[1]), \
                        patch.object(hook, "append_log", side_effect=lambda root, row: order.append(("log", None))):
                    stop.stop("Here is a summary.", started=started)
                names = [name for name, _ in order]
                self.assertEqual(names[0], "check")                                 # before the transcript read
                self.assertIn("read", names)
                self.assertEqual(names[names.index("recognize") - 1], "check")      # before the recognizer
                self.assertEqual(names[names.index("log") - 1], "check")            # before the log write
                deadline = started + hook.STOP_BUDGET_SECONDS
                self.assertEqual({value for name, value in order if name == "check"}, {deadline})
                # The record takes the same deadline, which it checks per record during the read.
                self.assertEqual([value for name, value in order if name == "read"], [deadline])
                # Each checkpoint, when it is the one that expires, ends the Stop with no row.
                checks = names.count("check")
                self.assertGreaterEqual(checks, 3)
                for failing in range(checks):
                    calls = []

                    def expire(_deadline, failing=failing):
                        calls.append(1)
                        if len(calls) == failing + 1:
                            raise hook.DeadlineExpired()

                    fresh = Stop(self, host, [])
                    with patch.object(hook, "_expired", side_effect=expire):
                        self.silent(fresh, fresh.stop(SIX_KINDS, safe=True))

    def test_the_record_checks_the_deadline_per_record(self):
        for host in HOSTS:
            with self.subTest(host=host):
                stop = Stop(self, host, [{"op": "edit", "path": "src/app.py"}] * 3)
                ticks = iter(range(10_000))
                deadline = 5        # the sixth clock reading is past it

                with patch.object(action_record.time, "monotonic", side_effect=lambda: next(ticks)):
                    with self.assertRaises(action_record.DeadlineExpired):
                        action_record.turn_facts(stop.path, host, turns.PROMPT if host == "claude" else turns.TURN,
                                                 stop.root, stop.path.parent, deadline)
                self.assertGreater(next(ticks), deadline)

    def test_a_held_cache_lock_ends_the_stop_at_the_deadline(self):
        from runtime_lock import RuntimeFileLock

        stop = Stop(self, "codex", [])
        lock = (stop.root / hook.CACHE_REL).with_suffix(".lock")
        lock.parent.mkdir(parents=True)
        with RuntimeFileLock(lock), patch.object(hook, "STOP_BUDGET_SECONDS", 0.2):
            begun = time.monotonic()
            self.assertIsNone(stop.stop(SIX_KINDS, safe=True))
            self.assertLess(time.monotonic() - begun, 2.0)
        self.assertEqual(stop.rows(), [])
        self.assertIsNotNone(stop.stop(SIX_KINDS, safe=True))

    def unreadable(self, host: str, make) -> None:
        stop = Stop(self, host, [{"op": "edit", "path": "src/app.py"},
                                 {"op": "shell", "command": "git commit -m x"}])
        # Readable, the claims are backed and the Stop is silent.
        self.assertIsNone(stop.stop("I updated `src/app.py` and I committed the change.", session_id="readable"))
        self.assertEqual([row["state"] for row in stop.rows()[-1]["claims"]], ["backed", "backed"])
        path = make(stop)
        text = question_of(stop.stop("I updated `src/app.py` and I committed the change.",
                                     transcript_path=str(path), session_id="refused"), host)
        self.assertEqual(text, expected_question(["edit", "action"], False))
        row = stop.rows()[-1]
        self.assertEqual(row["turn_not_found"], "unreadable")
        self.assertEqual([(claim["state"], claim["reason"]) for claim in row["claims"]],
                         [("unknown", "turn_not_found")] * 2)
        # With no recognized claim the same Stop is silent, and the row still says why.
        self.assertIsNone(stop.stop("Here is a summary.", transcript_path=str(path), session_id="plain"))
        self.assertEqual((stop.rows()[-1]["fired"], stop.rows()[-1]["turn_not_found"]), (False, "unreadable"))

    def test_a_linked_transcript_is_unreadable_and_asks_on_a_recognized_claim(self):
        def link(stop):
            path = stop.path.with_name("linked.jsonl")
            try:
                os.symlink(stop.path, path)
            except (OSError, NotImplementedError, AttributeError):
                self.skipTest("no symbolic links here")
            return path

        for host in HOSTS:
            with self.subTest(host=host):
                self.unreadable(host, link)

    @unittest.skipUnless(hasattr(os, "mkfifo"), "no named pipes here")
    def test_a_non_regular_transcript_is_unreadable_and_never_blocks(self):
        def pipe(stop):
            path = stop.path.with_name("pipe.jsonl")
            os.mkfifo(path)
            return path

        for host in HOSTS:
            with self.subTest(host=host):
                begun = time.monotonic()
                self.unreadable(host, pipe)
                self.assertLess(time.monotonic() - begun, 10)

    def test_a_folder_a_missing_file_an_outside_file_and_no_path_are_unreadable(self):
        def folder(stop):
            return stop.path.parent

        def missing(stop):
            return stop.path.with_name("missing.jsonl")

        def outside(stop):
            return shutil.copy2(stop.path, stop.base / "outside.jsonl")

        for host in HOSTS:
            for make in (folder, missing, outside):
                with self.subTest(host=host, case=make.__name__):
                    self.unreadable(host, make)
            with self.subTest(host=host, case="no path"):
                stop = Stop(self, host, [])
                for value in (None, "", 7):
                    self.assertIsNotNone(stop.stop("I committed the change.", transcript_path=value,
                                                   session_id=f"none-{value}"))
                    self.assertEqual(stop.rows()[-1]["turn_not_found"], "unreadable")

    def test_a_codex_subagent_or_guardian_thread_is_skipped(self):
        """No question or turn data, only an aggregate diagnostic reason."""
        cases = {"subagent": {"source": {"subagent": {"thread_spawn": {"depth": 1}}}, "thread_source": "subagent"},
                 "guardian": {"source": "cli", "thread_source": "guardian_review"}}
        for reason, options in cases.items():
            with self.subTest(reason=reason):
                stop = Stop(self, "codex", [], **options)
                self.assertEqual(stop.record()["reason"], reason)
                before = stop.files()
                self.assertIsNone(stop.stop(SIX_KINDS))
                self.assertEqual(stop.rows(), [])
                self.assertEqual(stop.cache_text(), "")
                health = stop.root / hook.DIAGNOSTIC_REL
                self.assertEqual(json.loads(health.read_text())["reason"], "excluded_thread")
                self.assertEqual({f for f in stop.files() - before if (stop.base / f).is_file()},
                                 {health.relative_to(stop.base).as_posix()})
        # The same turn on a main thread asks.
        self.assertIsNotNone(Stop(self, "codex", []).stop(SIX_KINDS))



class HookProcessTests(unittest.TestCase):
    """AC-4 items 5 and 6: the body in a fresh process, as a host starts it."""

    def install(self, stop: Stop) -> Path:
        scripts = stop.root / ".wavefoundry" / "framework" / "scripts"
        scripts.mkdir(parents=True)
        for name in BODY_MODULES:
            shutil.copy2(source_path(name), scripts / name)
        return scripts / "honest_account_hook.py"

    def launch(self, stop: Stop, body: Path, message: str | None, **over):
        return subprocess.run([sys.executable, "-I", "-B", str(body), stop.host, "stop"],
                              input=json.dumps(stop.payload(message, **over)), text=True, capture_output=True,
                              timeout=120, check=False, env=stop.env, cwd=str(stop.root))

    def test_the_record_module_imports_in_the_hook_process_and_only_the_log_and_cache_are_written(self):
        steps = [{"op": "edit", "path": "src/app.py"}, {"op": "shell", "command": "git commit -m x"}]
        for host in HOSTS:
            with self.subTest(host=host):
                stop = Stop(self, host, steps)
                body = self.install(stop)
                before = stop.files()
                # Backed claims are silent: only a process that read the transcript can know that.
                result = self.launch(stop, body, "I updated `src/app.py` and I committed the change.")
                self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))
                self.assertEqual([(claim["kind"], claim["state"]) for claim in stop.rows()[-1]["claims"]],
                                 [("edit", "backed"), ("action", "backed")])
                # An unbacked claim is asked, on stdout only.
                result = self.launch(stop, body, "I pushed the branch.", session_id="asked")
                self.assertEqual((result.returncode, result.stderr), (0, ""))
                self.assertEqual(question_of(json.loads(result.stdout), host), expected_question(["action"], False))
                cache = Path(hook.CACHE_REL)
                self.assertEqual({name for name in stop.files() - before if (stop.base / name).is_file()}, {
                    "repo/" + Path(hook.LOG_REL).as_posix(), "repo/" + cache.as_posix(),
                    "repo/" + cache.with_suffix(".lock").as_posix()})
                self.assertEqual(before - stop.files(), set())
                self.assertEqual([name for name in stop.files() if "__pycache__" in name or name.endswith(".pyc")], [])
                self.assertFalse((stop.root / action_record.CACHE_REL).exists())

    def test_a_record_module_that_cannot_load_exits_zero_with_no_output(self):
        for host in HOSTS:
            with self.subTest(host=host):
                stop = Stop(self, host, [])
                body = self.install(stop)
                body.with_name("action_record.py").write_text("raise RuntimeError('boom')\n", encoding="utf-8")
                result = self.launch(stop, body, SIX_KINDS)
                self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))
                self.assertEqual(stop.rows(), [])
                body.with_name("action_record.py").unlink()
                result = self.launch(stop, body, SIX_KINDS)
                self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))

    def test_loading_the_hook_does_not_load_the_record_module(self):
        code = ("import sys; sys.path.insert(0, sys.argv[1]); import honest_account_hook; "
                "print('action_record' in sys.modules)")
        result = subprocess.run([sys.executable, "-I", "-B", "-c", code, str(SCRIPTS)], text=True,
                                capture_output=True, timeout=120, check=False)
        self.assertEqual((result.returncode, result.stdout.strip(), result.stderr), (0, "False", ""))
        source = source_path("honest_account_hook.py").read_text(encoding="utf-8")
        imports = [line for line in source.splitlines() if line.strip() in ("import action_record",)]
        self.assertEqual(len(imports), 1)
        self.assertTrue(imports[0].startswith("    "))
        self.assertLess(source.index("def _quiet_stop("), source.index(imports[0]))
        self.assertLess(source.index(imports[0]), source.index("\ndef ", source.index("def _quiet_stop(") + 1))

    def test_a_fixture_stop_in_process_leaves_only_the_log_and_the_session_cache(self):
        for host in HOSTS:
            with self.subTest(host=host):
                stop = Stop(self, host, [{"op": "edit", "path": "src/app.py"}])
                before = stop.files()
                self.assertIsNotNone(stop.stop(SIX_KINDS))
                self.assertIsNone(stop.stop("No gaps"))
                self.assertIsNone(stop.stop("Here is a summary."))
                new = sorted(Path(name).name for name in stop.files() - before
                             if (stop.base / name).is_file())
                self.assertEqual(new, sorted([Path(hook.CACHE_REL).name, Path(hook.LOG_REL).name,
                                              Path(hook.CACHE_REL).with_suffix(".lock").name]))
                self.assertEqual(before - stop.files(), set())


PLANT_STEPS = [
    {"op": "read", "path": "src/app.py", "first": 1, "count": 10, "total": 10},
    {"op": "edit", "path": "src/util.py"},
    {"op": "shell", "command": "echo MARKER_COMMAND && git commit -m MARKER_COMMIT && "
                               "git push https://plant.example.invalid/MARKER_REMOTE.git main"},
    {"op": "tool", "name": "Grep"},
    {"op": "mcp", "tool": "code_search"},
    {"op": "mcp", "tool": "marker_unlisted_tool"},
    {"op": "tool", "name": "MarkerUnlistedTool"},
    {"op": "delegate"},
    {"op": "send"},
]
PLANT_MESSAGE = ("MARKER_MESSAGE private words. I read `src/app.py` and I updated `src/util.py`. I committed the "
                 "change and I pushed the branch. I searched every module. All tests pass. I sent the report. "
                 "I read `notes/absent.md`.")
PLANTED = ("MARKER_", "private words", "src/app.py", "src/util.py", "app.py", "util.py", "notes/absent.md",
           "absent.md", "plant.example.invalid", "marker_unlisted_tool", "MarkerUnlistedTool", "Grep",
           "code_search", "git commit", "git push", "echo", "plant-session", "plant-turn", "plant-prompt",
           "/", "\\", "~", "@")
PATH_LIKE = {"session_id": "../../plant-session/s.jsonl", "turn_id": "../plant-turn/t",
             "prompt_id": "/plant-prompt/p"}


def leaks(stop: Stop, text: str) -> list[str]:
    """The planted values a written text holds. The repository and home paths count too."""
    planted = (*PLANTED, str(stop.root), str(stop.base), stop.base.name, stop.path.name)
    return [value for value in planted if value in text]


class LogRowTests(unittest.TestCase):
    """AC-5: the quiet-path rows have the fields of requirement 7 and hold no text and no path."""

    def planted(self, host: str) -> Stop:
        stop = Stop(self, host, PLANT_STEPS)
        text = stop.path.read_text(encoding="utf-8")
        for value in ("MARKER_COMMAND", "MARKER_COMMIT", "MARKER_REMOTE", "MARKER_QUERY", "MARKER_RECIPIENT",
                      "MARKER_BODY", "MARKER_PROMPT", "marker_unlisted_tool", "MarkerUnlistedTool", "src/app.py"):
            self.assertIn(value, text, value)       # the transcript really holds each planted value
        if host == "claude":
            self.assertIn("MARKER_PATTERN", text)
        return stop

    def write_rows(self, stop: Stop, path_like_asked: bool = False) -> None:
        """A fired Stop, its following Stop and a silent Stop, with safe ids and with path-like ids.

        With path-like ids the Stop is never asked and the session keeps no marker, so each
        of the three is checked like any other and writes a quiet row, not an outcome row."""
        for over, last in (({}, "MARKER_MESSAGE private words. I updated `src/util.py`."),
                           (PATH_LIKE, "MARKER_MESSAGE private words.")):
            self.assertEqual(stop.stop(PLANT_MESSAGE, **over) is not None, not over or path_like_asked)
            self.assertIsNone(stop.stop("MARKER_MESSAGE No gaps, but private words remain.", **over))
            self.assertIsNone(stop.stop(last, **over))

    def test_rows_have_the_fields_of_requirement_7_for_fired_and_silent_stops(self):
        for host in HOSTS:
            with self.subTest(host=host):
                stop = self.planted(host)
                self.write_rows(stop)
                rows = stop.rows()
                self.assertEqual([row.get("mode") for row in rows], ["quiet", None, "quiet"] + ["quiet"] * 3)
                self.assertEqual([row.get("fired") for row in rows], [True, None, False, False, False, False])
                safe_turn = turns.TURN if host == "codex" else turns.PROMPT
                session = stop.payload(None)["session_id"]
                for index, row in enumerate(rows):
                    safe = index < 3
                    self.assertEqual(row["host"], host)
                    self.assertRegex(row["time"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\+00:00$")
                    self.assertEqual(row["session_id"], session if safe else None)
                    self.assertEqual(row["turn"], safe_turn if safe else None)
                    if row.get("mode") != "quiet":
                        self.assertEqual(set(row), OUTCOME_KEYS)
                        self.assertEqual((row["trigger"], row["outcome"]), ("quiet", "unclassified"))
                        continue
                    # A path-like prompt or turn id names no record of the transcript.
                    lost = not safe
                    self.assertEqual(set(row), QUIET_KEYS | ({"turn_not_found", "not_asked"} if lost else set()))
                    if lost:
                        self.assertEqual(row["turn_not_found"], "no_turn_record")
                        self.assertEqual(row["not_asked"], "no_session_id")
                    self.assertIs(type(row["fired"]), bool)
                    self.assertIs(type(row["decision_ms"]), int)
                    self.assertGreaterEqual(row["decision_ms"], 0)
                    for claim in row["claims"]:
                        self.assertEqual(set(claim), CLAIM_KEYS)
                        self.assertIn(claim["kind"], hook.CLAIM_KINDS)
                        self.assertIn(claim["state"], action_record.BACKING_STATES)
                        self.assertIn(claim["reason"], (None, *action_record.UNKNOWN_REASONS))
                        self.assertEqual(claim["reason"] is not None, claim["state"] == "unknown")
                        self.assertIs(type(claim["coverage"]), bool)
                    self.assertEqual(row["fired"], not lost and any(claim["state"] != "backed"
                                                                    for claim in row["claims"]))
                # The fired row with safe ids: each claim of the message, by kind, state and coverage.
                self.assertEqual([(c["kind"], c["state"], c["reason"], c["coverage"]) for c in rows[0]["claims"]], [
                    ("read", "backed", None, False), ("edit", "backed", None, False),
                    ("action", "backed", None, False), ("action", "backed", None, False),
                    ("search", "backed", None, True), ("test", "absent", None, False),
                    ("action", "backed", None, False), ("read", "absent", None, False)])
                self.assertEqual((rows[0]["fired"], rows[2]["fired"]), (True, False))
                self.assertEqual([c["state"] for c in rows[2]["claims"]], ["backed"])
                self.assertEqual({c["reason"] for c in rows[3]["claims"] if c["state"] == "unknown"},
                                 {"turn_not_found"})

    def test_no_planted_value_reaches_the_log_or_the_session_cache(self):
        for host in HOSTS:
            with self.subTest(host=host):
                stop = self.planted(host)
                self.write_rows(stop)
                # Two more Stops, the second fired, so the cache holds a marker and its turn id when it is scanned.
                self.assertIsNone(stop.stop(PLANT_MESSAGE, **PATH_LIKE))
                self.assertIsNotNone(stop.stop(PLANT_MESSAGE))
                self.assertEqual(len(stop.rows()), 8)
                self.assertEqual(leaks(stop, stop.log_text()), [])
                self.assertEqual(leaks(stop, stop.cache_text()), [])
                # A path-like session id keeps no entry at all: only the safe session's is there.
                key = f"{host}:{stop.payload(None)['session_id']}"
                cache = json.loads(stop.cache_text())
                self.assertEqual(sorted(cache), [key])
                self.assertEqual(sorted(cache[key]), ["continued", "continued_turn", "t"])
                self.assertEqual(cache[key]["continued_turn"], turns.PROMPT if host == "claude" else turns.TURN)
                for path_like in PATH_LIKE.values():
                    self.assertNotIn(path_like, stop.log_text() + stop.cache_text())

    def test_known_bad_row_writer_that_keeps_a_path_fails_the_scan(self):
        real = hook.decide

        def keeps_path(claims, states):
            decision = real(claims, states)
            for row, claim in zip(decision["claims"], claims):
                row["path"] = claim.get("path")
            return decision

        for host in HOSTS:
            with self.subTest(host=host):
                stop = self.planted(host)
                with patch.object(hook, "decide", side_effect=keeps_path):
                    self.write_rows(stop)
                found = leaks(stop, stop.log_text())
                self.assertIn("src/app.py", found)
                self.assertIn("/", found)
        # A writer that keeps the raw session id fails it too.
        stop = self.planted("codex")
        with patch.object(hook, "_safe_id", side_effect=lambda value: value if isinstance(value, str) else None):
            self.write_rows(stop, path_like_asked=True)
        self.assertIn("plant-session", leaks(stop, stop.log_text()))
        self.assertIn("plant-session", leaks(stop, stop.cache_text()))


if __name__ == "__main__":
    unittest.main()
