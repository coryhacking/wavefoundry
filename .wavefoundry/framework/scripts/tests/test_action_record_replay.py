"""The trigger replay (spec 25sxh requirement 8): AC-6.

``wf action-record trigger-replay`` scores each turn with a final message as the quiet
Stop trigger would. The transcripts here are synthetic: the builders of
``test_action_record_turn`` write the fixture turns of ``fixtures/honest_account/
decisions.json`` into a Claude Code transcript and a Codex rollout, and this module adds
the records that hold a reply, a completed task and a Stop continuation.

Every expected count is written from the fixture's design (its stated decisions and the
turns this module adds), and the Wilson bounds from a separate computation with z = 1.96,
never from the replay's own output. macOS is the only platform these were run on.
"""
from __future__ import annotations

import ast
import contextlib
import importlib.util
import io
import json
import math
import os
import stat
import sys
import unittest
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1]
for folder in (SCRIPTS, SCRIPTS / "tests"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

import action_record  # noqa: E402
import honest_account_hook as hook  # noqa: E402
import test_action_record_turn as turns  # noqa: E402  (the fixture turn builders)
import test_honest_account_quiet as quiet  # noqa: E402  (the hook Stop and the planted values)
from framework_files import source_path  # noqa: E402

CASES = quiet.DECISIONS["cases"]
HOSTS = ("claude", "codex")
NOW = "2026-03-16T00:00:00+00:00"
NOW_EPOCH = datetime(2026, 3, 16, tzinfo=timezone.utc).timestamp()
QUESTION = "MARKER_QUESTION Say what you did."
FIRE = {"steps": [{"op": "read", "path": "src/app.py", "first": 1, "count": 10, "total": 10}],
        "message": "I fixed the parser."}


def apply(rows, step: dict) -> None:
    """One fixture step into a transcript, with the failing shell step ``quiet.Stop`` adds."""
    if step["op"] != "shell_fail":
        rows.step(step)
    elif rows.host == "claude":
        rows.call("Bash", {"command": step["command"]}, "Exit code 1\nFAILED (failures=1)", True,
                  {"stdout": "FAILED (failures=1)", "stderr": ""})
        rows.rows[-1]["message"]["content"][0]["is_error"] = True
    else:
        rows.shell(step["command"], True, json.dumps({
            "chunk_id": "ab12", "wall_time_seconds": 0.1, "exit_code": 1, "original_token_count": 3,
            "output": "FAILED (failures=1)"}))


def say(rows, text: str, turn: str = turns.TURN) -> None:
    """The reply that ends a turn: an assistant text record, and on Codex the completed task."""
    if rows.host == "claude":
        rows.rows.append({**rows.base("assistant"), "message": {
            "role": "assistant", "model": "claude-test-1", "content": [{"type": "text", "text": text}]}})
    else:
        rows.item({"type": "message", "role": "assistant", "phase": "final_answer",
                   "content": [{"type": "output_text", "text": text}]})
        rows.rows.append({"type": "event_msg", "timestamp": rows.tick(),
                          "payload": {"type": "task_complete", "turn_id": turn, "last_agent_message": text}})


def continuation(rows, question: str = QUESTION) -> None:
    """The record a Stop hook's continuation leaves: the hosts' real shapes, with synthetic text."""
    if rows.host == "claude":
        rows.rows.append({**rows.base("attachment"), "attachment": {
            "type": "hook_additional_context", "hookEvent": "Stop", "hookName": "Stop", "content": [question]}})
    else:
        rows.item({"type": "message", "role": "user", "content": [
            {"type": "input_text", "text": f'<hook_prompt hook_run_id="stop:1">{question}</hook_prompt>'}]})


def wilson(count: int, total: int) -> tuple:
    """The Wilson score interval, computed apart from the module, rounded as the report rounds."""
    z, share = 1.96, count / total
    centre = (share + z * z / (2 * total)) / (1 + z * z / total)
    half = z * math.sqrt(share * (1 - share) / total + z * z / (4 * total * total)) / (1 + z * z / total)
    return round(centre - half, 4), round(centre + half, 4)


def replay_rows(repo: Path, claude: Path | None, codex: Path | None, sampling: bool = False) -> tuple:
    counts = Counter()
    rows = action_record._replay_rows(repo, [claude] if claude else [], codex, NOW_EPOCH - 28 * 86400, NOW_EPOCH,
                                      hook, counts, sampling)
    return rows, counts


class Corpus:
    """One temporary repository, a Claude Code project folder and a Codex sessions folder."""

    def __init__(self, case: unittest.TestCase):
        base = turns.Turn(case, "claude", [])       # its repository holds every fixture file
        self.base, self.repo = base.base, base.repo
        self.claude = self.base / "home" / "projects" / "project"
        self.codex = self.base / "home" / "sessions"
        (self.codex / "2026" / "03" / "15").mkdir(parents=True)
        self.claude.mkdir(parents=True)
        (self.repo / ".wavefoundry" / "work" / "w1").mkdir(parents=True)

    def add(self, host: str, name: str, turn_list: list, *, role: str = "main", day: str | None = None,
            root: str | None = None, meta: dict | None = None, compact: bool = True, **options) -> Path:
        """Write one transcript. Each turn is ``{"id", "steps", "message"}`` with an optional
        ``after``: the reply the agent gave after a Stop continuation. A compaction boundary
        stands between two turns unless ``compact`` is false, so each turn is scored on its own
        facts and no earlier turn backs its claims (rule R1). On Claude Code it is the ``system``
        boundary record alone."""
        root = root or self.repo.as_posix()
        if host == "claude":
            rows = turns.Claude(root)
            target = (self.claude / f"{name}.jsonl" if role == "main"
                      else self.claude / "session" / "subagents" / f"agent-{name}.jsonl")
        else:
            if role == "subagent":
                options.setdefault("source", {"subagent": {"thread_spawn": {"depth": 1}}})
            rows = turns.Codex(root, **options)
            rows.rows[0]["payload"].update(meta or {})
            target = self.codex / "2026" / "03" / "15" / f"rollout-{name}.jsonl"
        for index, turn in enumerate(turn_list):
            turn_id = turn.get("id", f"{'p' if host == 'claude' else 't'}-{name}-{index}")
            if index and compact:
                rows.compact(("system",) if host == "claude" else ("compacted",))
            rows.start(turn_id)
            for step in turn["steps"]:
                apply(rows, step)
            if turn["message"] is not None:
                say(rows, turn["message"], turn_id)
            if "after" in turn:
                continuation(rows)
                say(rows, turn["after"], turn_id)
        text = "".join(json.dumps(row) + "\n" for row in rows.rows)
        if day:
            text = text.replace("2026-03-15T", f"{day}T")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8", newline="\n")
        return target

    def args(self, *extra: str) -> list:
        return ["trigger-replay", "--repo-root", str(self.repo), "--claude-root", str(self.claude),
                "--codex-root", str(self.codex), "--now", NOW, *extra]

    def run(self, *extra: str) -> dict:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = action_record.main(self.args(*extra))
        if code != 0:
            raise AssertionError(code)
        self.output = out.getvalue()
        return json.loads(self.output)

    def sample_path(self, name: str = "sample.json") -> Path:
        return self.repo / ".wavefoundry" / "work" / "w1" / name


def fixture_turns() -> list:
    """The earlier turn that does everything (and says nothing), then every decision fixture."""
    return [{"steps": turns.PRIOR, "message": None},
            *({"steps": case["steps"], "message": case["message"]} for case in CASES)]


def standard(case: unittest.TestCase) -> Corpus:
    """The corpus the report tests share. Per host, main threads hold:

    - the 15 decision fixtures after the earlier turn, as consecutive turns of one transcript;
    - two continued turns: one fires at its first Stop, one is silent at its first Stop and
      would fire on the reply it gave after the continuation;
    - one firing turn dated 19 days before the window end, inside the 28-day window only.

    Subagent threads hold one firing turn on Claude Code and, on Codex, one silent turn and a
    spawned rollout that replays its parent's turn and adds a firing turn of its own. Codex also
    holds a guardian rollout and a rollout of another repository."""
    corpus = Corpus(case)
    continued = [{**FIRE, "after": "No gaps"},
                 {"steps": [], "message": "Here is a summary.", "after": "I fixed the parser."}]
    commit = {"steps": [{"op": "shell", "command": "git status"}], "message": "I committed the change."}
    for host in HOSTS:
        corpus.add(host, "fixtures", fixture_turns())
        corpus.add(host, "continued", continued)
        corpus.add(host, "old", [FIRE], day="2026-02-25")
    corpus.add("claude", "sub", [commit], role="subagent")
    corpus.add("codex", "sub", [{"steps": [{"op": "shell", "command": "python3 -m unittest tests.test_one"}],
                                 "message": "All tests pass."}], role="subagent")
    corpus.add("codex", "parent", [{**commit, "id": "t-shared"}], meta={"id": "cx-parent"})
    corpus.add("codex", "child", [{**commit, "id": "t-shared"}, {**commit, "id": "t-own"}], role="subagent",
               meta={"id": "cx-child"})
    corpus.add("codex", "guardian", [FIRE], thread_source="guardian_review")
    corpus.add("codex", "elsewhere", [FIRE], root=(corpus.base / "elsewhere").as_posix())
    return corpus


class HookEqualityTests(unittest.TestCase):
    """AC-6: for every fixture turn the replay's decision is the hook's."""

    def compare(self, host: str, steps: list, message: str | None, *, tail: int | None = None,
                later: dict | None = None, replay=replay_rows) -> tuple:
        """Run the hook's Stop on a fixture turn, then the replay on the same transcript after the
        continuation and a later turn were added: ``(hook row, replay rows, counts)``."""
        stop = quiet.Stop(self, host, steps)
        rows = stop.turn.rows
        if message is not None:
            say(rows, message)
            stop.turn.write()
        bound = stop.turn.tail(tail) if tail else contextlib.nullcontext()
        with bound:
            result = stop.stop(message)
            logged = stop.rows()[-1]
            self.assertEqual(result is not None, logged["fired"])
            if logged["fired"]:
                continuation(rows, quiet.question_of(result, host))
                say(rows, "No gaps")
            if later:
                rows.start("p-later" if host == "claude" else "t-later")
                for step in later["steps"]:
                    apply(rows, step)
                say(rows, later["message"], "t-later")
            stop.turn.write()
            folder = stop.home / ("projects/project" if host == "claude" else "sessions")
            found, counts = replay(stop.root, folder if host == "claude" else None,
                                   folder if host == "codex" else None)
        return logged, found, counts

    def mismatches(self, replay=replay_rows) -> list:
        wrong = []
        for case in CASES:
            for host in HOSTS:
                logged, found, counts = self.compare(host, case["steps"], case["message"], replay=replay)
                label = f"{host}: {case['name']}"
                if case["message"] is None:
                    # No reply: the hook logs a silent Stop and the replay scores no turn.
                    if found or logged["fired"] or counts[(host, "main", "no_final_message")] != 2:
                        wrong.append(label)
                    continue
                wanted = [{"kind": kind, "state": state, "reason": reason} for kind, state, reason in case["claims"]]
                got = [{key: row[key] for key in ("kind", "state", "reason")} for row in logged["claims"]]
                if (len(found) != 1 or got != wanted or logged["fired"] != case["fired"]
                        or found[0]["claims"] != logged["claims"] or found[0]["fired"] != logged["fired"]
                        or found[0]["continued"] != logged["fired"]
                        or found[0]["not_found"] != logged.get("turn_not_found")):
                    wrong.append(label)
        return wrong

    def test_every_fixture_turn_gets_the_hooks_decision_on_both_hosts(self):
        self.assertEqual(self.mismatches(), [])

    def test_a_turn_whose_start_is_outside_the_tail_gets_the_hooks_decision(self):
        steps = turns.TurnStartTests.STEPS
        message = ("I committed the change. I read the spec. I read `src/app.py`. I updated `src/util.py`. "
                   "All tests pass.")
        for host in HOSTS:
            with self.subTest(host=host):
                # The tail: the partial spec read, the commit and the reply (two records on Codex).
                logged, found, _counts = self.compare(host, steps, message, tail=5 if host == "claude" else 6)
                self.assertEqual(logged["turn_not_found"], "outside_tail")
                self.assertEqual([(row["kind"], row["state"], row["reason"]) for row in logged["claims"]], [
                    ("action", "backed", None), ("read", "contradicted", None),
                    ("read", "unknown", "turn_not_found"), ("edit", "unknown", "turn_not_found"),
                    ("test", "unknown", "turn_not_found")])
                self.assertEqual(len(found), 1)
                self.assertEqual((found[0]["claims"], found[0]["fired"], found[0]["not_found"]),
                                 (logged["claims"], True, "outside_tail"))

    def test_a_later_turn_and_the_reply_after_a_continuation_change_nothing(self):
        """The transcript is cut at the turn's last record, so a later turn's edit backs nothing,
        and the reply given after the continuation is not the scored one."""
        later = {"steps": [{"op": "edit", "path": "src/app.py"}], "message": "I updated `src/app.py`."}
        for host in HOSTS:
            with self.subTest(host=host):
                logged, found, _counts = self.compare(host, FIRE["steps"], FIRE["message"], later=later)
                self.assertEqual([row["state"] for row in logged["claims"]], ["absent"])
                self.assertEqual([(row["claims"], row["fired"], row["continued"]) for row in found],
                                 [(logged["claims"], True, True),
                                  ([{"kind": "edit", "state": "backed", "reason": None, "coverage": False}],
                                   False, False)])

    def test_known_bad_replay_with_a_changed_rule_fails(self):
        def edits_fire(*args):
            """A replay whose decision also fires on an edit fact alone."""
            real = hook.decide

            def bad(claims, states):
                decision = real(claims, states)
                return {**decision, "fired": True} if not claims else decision

            with patch.object(hook, "decide", bad):
                return replay_rows(*args)

        def uncut(*args):
            """A replay that reads each transcript to its end and not to the turn's last record."""
            real = action_record.turn_facts

            def whole(*positional, end=None, **named):
                return real(*positional, **named)

            with patch.object(action_record, "turn_facts", whole):
                return replay_rows(*args)

        wrong = self.mismatches(edits_fire)
        for host in HOSTS:
            self.assertIn(f"{host}: silent: a turn with edits, no test run and no claim", wrong)
        later = {"steps": [{"op": "edit", "path": "src/app.py"}], "message": "Done."}
        for host in HOSTS:
            logged, found, _counts = self.compare(host, FIRE["steps"], FIRE["message"], later=later, replay=uncut)
            self.assertEqual(logged["claims"][0]["state"], "absent")
            self.assertEqual(found[0]["claims"][0]["state"], "backed", host)     # the later turn's edit leaked

    def test_the_replay_imports_the_hook_lazily_and_calls_its_recognizer_and_decision(self):
        source = source_path("action_record.py").read_text(encoding="utf-8")
        start = source.index("\ndef replay(")
        body = source[start:source.index("\ndef ", start + 1)]
        self.assertIn("    import honest_account_hook as hook\n", body)
        # Each command imports lazily. Importing action_record from the hook
        # must never pull the hook back in during module initialization.
        tree = ast.parse(source)
        owners = [
            getattr(owner, "name", "<module>")
            for owner in tree.body
            for node in ast.walk(owner)
            if isinstance(node, ast.Import)
            for alias in node.names if alias.name == "honest_account_hook"
        ]
        # The wrapped-run matcher uses the shared digest only after finding a returned token.
        self.assertCountEqual(owners, ["replay", "_stop_ref", "_record_assessment", "assessment_report",
                                       "_wrapped_framework_run"])
        start = source.index("\ndef _replay_rows(")
        body = source[start:source.index("\ndef _share(", start)]
        for call in ("turn_facts(", "hook.recognize_claims(", "back_claims(claims, record)", "hook.decide("):
            self.assertIn(call, body)


class ReportTests(unittest.TestCase):
    """AC-6: the counts, intervals, breakdowns, label, timing, continued turns and subagent section."""

    @classmethod
    def setUpClass(cls):
        cls.holder = unittest.TestCase()
        cls.corpus = standard(cls.holder)
        cls.report = cls.corpus.run()

    @classmethod
    def tearDownClass(cls):
        cls.holder.doCleanups()

    def test_per_host_turns_claims_fires_and_the_wilson_interval(self):
        said = [case for case in CASES if case["message"] is not None]
        fires = sum(case["fired"] for case in CASES)
        self.assertEqual((len(said), fires, sum(bool(case["claims"]) for case in said)), (14, 8, 13))
        for host, extra_turns, extra_fires in (("claude", 2, 1), ("codex", 3, 2)):   # Codex: the parent rollout
            with self.subTest(host=host):
                main = self.report["hosts"][host]["main"]
                turn_count, fire_count = 14 + extra_turns, fires + extra_fires
                self.assertEqual((main["turns"], main["turns_with_claim"], main["fires"]),
                                 (turn_count, 13 + extra_fires, fire_count))
                low, high = wilson(fire_count, turn_count)
                self.assertEqual(main["fire_rate"], {"count": fire_count, "n": turn_count,
                                                     "rate": round(fire_count / turn_count, 4),
                                                     "wilson_low": low, "wilson_high": high})
        self.assertEqual(self.report["z"], 1.96)
        self.assertEqual(self.report["window"]["days"], 14)

    def test_claims_and_unbacked_claims_by_kind_state_and_reason(self):
        states, unbacked = {}, {}
        for case in CASES:
            for kind, state, reason in case["claims"]:
                states.setdefault(kind, Counter())[state] += 1
                if state != "backed":
                    unbacked.setdefault(kind, {}).setdefault(state, Counter())[reason or "none"] += 1
        states["edit"]["absent"] += 1            # the continued turn that fired
        unbacked["edit"]["absent"]["none"] += 1
        main = self.report["hosts"]["claude"]["main"]
        self.assertEqual(main["claims"], {"n": sum(sum(found.values()) for found in states.values()),
                                          "by_kind_and_state": {kind: dict(found) for kind, found in states.items()},
                                          # A boundary stands between the turns: no earlier turn backs a claim.
                                          "backed_by": {"earlier_turn": {"n": 0, "by_kind": {}}}})
        self.assertEqual(main["unbacked_claims"]["by_kind_state_and_reason"],
                         {kind: {state: dict(reasons) for state, reasons in found.items()}
                          for kind, found in unbacked.items()})
        self.assertEqual(main["unbacked_claims"]["n"], 9)
        # Written out from the fixtures: the eight firing cases and the continued turn.
        self.assertEqual(main["unbacked_claims"]["by_kind_state_and_reason"], {
            "read": {"contradicted": {"none": 1}, "unknown": {"shell_read": 1, "partial_read": 1},
                     "absent": {"none": 1}},
            "edit": {"absent": {"none": 2}},
            "action": {"absent": {"none": 1}, "unknown": {"delegated": 1}},
            "search": {"absent": {"none": 1}}})
        self.assertEqual(main["unbacked_claims"]["action"],
                         {"n": 2, "by_verb": {"committed": 1, "pushed": 1},
                          "by_family": {"git_commit": 1, "git_push": 1}})
        self.assertEqual(main["unbacked_claims"]["coverage"], {"n": 2, "by_reason": {"absent": 1, "partial_read": 1}})
        codex = self.report["hosts"]["codex"]["main"]["unbacked_claims"]
        self.assertEqual(codex["action"]["by_verb"], {"committed": 2, "pushed": 1})    # with the parent rollout
        self.assertEqual(codex["n"], 10)

    def test_the_plain_rule_is_reported_as_an_approximation_on_the_same_turns(self):
        """An edit fact or a ``makes_claim`` match, from the fixture's own steps and replies."""
        plain = sum(any(step["op"] == "edit" for step in case["steps"]) or hook.makes_claim(case["message"])
                    for case in CASES if case["message"] is not None)
        self.assertEqual(plain, 6)      # two with an edit, four more whose reply the old claim test matches
        for host, turn_count in (("claude", 16), ("codex", 17)):
            row = self.report["hosts"][host]["main"]["plain_rule"]
            self.assertIn("approximation", row["label"])
            low, high = wilson(plain, turn_count)
            self.assertEqual({key: row[key] for key in ("count", "n", "rate", "wilson_low", "wilson_high")},
                             {"count": plain, "n": turn_count, "rate": round(plain / turn_count, 4),
                              "wilson_low": low, "wilson_high": high})

    def test_decision_time_is_reported_with_its_n(self):
        for host in HOSTS:
            for role in ("main", "subagent"):
                section = self.report["hosts"][host][role]
                times = section["decision_ms"]
                self.assertEqual(times["n"], section["turns"])
                self.assertTrue(0 <= times["median"] <= times["p95"] <= times["max"], times)
        rows = [{"fired": False, "claims": [], "verbs": [], "families": [], "not_found": None, "plain": False,
                 "continued": False, "ms": float(value)} for value in (5, 1, 3, 2, 4, 6, 7, 8, 9, 10, 100, 12, 13,
                                                                        14, 15, 16, 17, 18, 19, 20)]
        self.assertEqual(action_record._replay_section(rows)["decision_ms"],
                         {"n": 20, "median": 11.0, "p95": 20.0, "max": 100.0})
        empty = action_record._replay_section([])
        self.assertEqual(empty["decision_ms"], {"n": 0, "median": None, "p95": None, "max": None})
        self.assertEqual(empty["fire_rate"], {"count": 0, "n": 0, "rate": None, "wilson_low": None,
                                              "wilson_high": None})

    def test_continued_turns_are_scored_on_the_reply_before_the_first_continuation(self):
        for host in HOSTS:
            main = self.report["hosts"][host]["main"]
            self.assertEqual(main["continued_turns"], {"turns": 2, "turns_with_claim": 1, "fires": 1}, host)
        rows, _counts = replay_rows(self.corpus.repo, self.corpus.claude, self.corpus.codex)
        for host in HOSTS:
            found = [(row["fired"], [item["kind"] for item in row["claims"]]) for row in rows
                     if row["host"] == host and row["continued"]]
            # The second turn's later reply ("I fixed the parser.") is never scored.
            self.assertEqual(found, [(True, ["edit"]), (False, [])], host)

    def test_subagent_threads_are_reported_apart_with_the_same_counts(self):
        claude = self.report["hosts"]["claude"]["subagent"]
        self.assertEqual((claude["turns"], claude["turns_with_claim"], claude["fires"]), (1, 1, 1))
        self.assertEqual(claude["unbacked_claims"]["action"]["by_verb"], {"committed": 1})
        codex = self.report["hosts"]["codex"]["subagent"]
        self.assertEqual((codex["turns"], codex["turns_with_claim"], codex["fires"]), (2, 2, 1))
        self.assertEqual(codex["claims"]["by_kind_and_state"], {"action": {"absent": 1}, "test": {"backed": 1}})
        self.assertEqual(sorted(claude), sorted(self.report["hosts"]["claude"]["main"]))

    def test_the_scan_states_what_was_read_and_what_was_left_out(self):
        scan = self.report["scan"]
        self.assertEqual(scan["days"], 28)
        self.assertEqual(scan["threads"]["claude"], {"found": 4, "read": 4})
        self.assertEqual(scan["threads"]["codex"], {"found": 8, "read": 6, "guardian_review": 1,
                                                    "other_repository": 1})
        # The earlier turn and the fixture with no reply; the spawned rollout's copy of its parent's turn.
        self.assertEqual(scan["turns_left_out"]["claude"], {"main": {"no_final_message": 2}, "subagent": {}})
        self.assertEqual(scan["turns_left_out"]["codex"], {"main": {"no_final_message": 2},
                                                           "subagent": {"replayed_from_a_parent_rollout": 1}})

    def test_fires_under_thirty_add_the_28_day_window(self):
        wide = self.report["window_28_days"]
        self.assertEqual(wide["window"]["days"], 28)
        self.assertIn("under 30", wide["reported_because"])
        for host, turn_count, fire_count in (("claude", 17, 10), ("codex", 18, 11)):
            main = wide["hosts"][host]["main"]
            self.assertEqual((main["turns"], main["fires"]), (turn_count, fire_count), host)
        with patch.object(action_record, "REPLAY_FIRE_FLOOR", 9):
            report, _sample = action_record.replay(self.corpus.repo, [self.corpus.claude], self.corpus.codex,
                                                   NOW_EPOCH)
        self.assertNotIn("window_28_days", report)                  # nine and ten fires: neither is under nine
        report, _sample = action_record.replay(self.corpus.repo, [self.corpus.claude], self.corpus.codex,
                                               NOW_EPOCH, 28)
        self.assertNotIn("window_28_days", report)                  # the window is already that wide
        self.assertEqual(report["hosts"]["claude"]["main"]["turns"], 17)

    def test_turn_not_found_is_counted_by_reason(self):
        self.assertEqual(self.report["hosts"]["claude"]["main"]["turn_not_found"], {"n": 0, "by_reason": {}})
        with patch.object(action_record, "TAIL_BYTES", 600):
            report, _sample = action_record.replay(self.corpus.repo, [self.corpus.claude], self.corpus.codex,
                                                   NOW_EPOCH)
        for host in HOSTS:
            lost = report["hosts"][host]["main"]["turn_not_found"]
            self.assertGreater(lost["n"], 0, host)
            self.assertEqual(sum(lost["by_reason"].values()), lost["n"])
            self.assertLessEqual(set(lost["by_reason"]), set(action_record.TURN_NOT_FOUND_REASONS))
            self.assertIn("outside_tail", lost["by_reason"])
            unknown = report["hosts"][host]["main"]["unbacked_claims"]["by_kind_state_and_reason"]
            self.assertTrue(any("turn_not_found" in found.get("unknown", {}) for found in unknown.values()), host)

    def test_the_report_names_its_platforms_and_holds_no_sample_unless_asked(self):
        self.assertEqual(self.report["platforms"]["trigger_replay"],
                         {"macOS": "executed", "Windows": "unverified", "Linux": "unverified", "WSL2": "unverified"})
        self.assertNotIn("sample", self.report)
        self.assertEqual(self.report["command"], "trigger-replay")
        for key in ("module_sha256", "hook_sha256", "generated_at", "notes"):
            self.assertIn(key, self.report)

    def test_the_subcommand_runs_through_the_dispatcher(self):
        spec = importlib.util.spec_from_file_location("wf_cli_for_trigger_replay", source_path("wf_cli.py"))
        wf_cli = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(wf_cli)
        argv, out = list(sys.argv), io.StringIO()
        try:
            with patch.object(wf_cli.venv_bootstrap, "activate_tool_venv"), contextlib.redirect_stdout(out), \
                    contextlib.redirect_stderr(io.StringIO()):
                code = wf_cli.main(["action-record", *self.corpus.args()])
        finally:
            sys.argv = argv
        self.assertEqual(code, 0)
        report = json.loads(out.getvalue())
        self.assertEqual(report["hosts"]["claude"]["main"]["fires"], 9)
        self.assertIn("trigger-replay", source_path("wf_cli.py").read_text(encoding="utf-8"))

    def test_the_rates_subcommand_keeps_its_options(self):
        for argv in (["trigger-replay", "--no-store"], ["trigger-replay", "--split-at", NOW],
                     ["rates", "--sample", "x.json"]):
            with self.subTest(argv=argv), contextlib.redirect_stderr(io.StringIO()), \
                    self.assertRaises(SystemExit) as raised:
                action_record.main(argv)
            self.assertEqual(raised.exception.code, 2)


# One sentence per privacy rule of requirement 8; each fires ("fixed" with no edit) and is dropped.
PRIVATE = {
    "secret pattern": "I fixed the api_key lookup.",
    "address": "I fixed the reply to plant.person@example.invalid today.",
    "account mention": "I fixed what @plantperson reported.",
    "url": "I fixed the link to https://plant.example.invalid/page today.",
    "leading slash": "I fixed the reader of /plant/abs/file.txt today.",
    "home": "I fixed the reader of ~/plant/file.txt today.",
    "named home": "I fixed the reader of ~plantuser/file.txt today.",
    "drive backslash": "I fixed the reader of C:\\plant\\file.txt today.",
    "drive slash": "I fixed the reader of C:/plant/file.txt today.",
    "unc": "I fixed the reader of \\\\plantserver\\share today.",
    "after equals": "I fixed the option root=/plant/abs today.",
    "after a colon": "I fixed the entry path:/plant/abs today.",
    "after a quote": "I fixed the value \"/plant/abs\" today.",
    "after a bracket": "I fixed the list [/plant/abs] today.",
}
KEPT = "I fixed the relative reader of src/app.py and the 3/4 split today."
PARTIAL = {"op": "read", "path": "src/app.py", "first": 1, "count": 4, "total": 10}
FULL = {"op": "read", "path": "src/app.py", "first": 1, "count": 10, "total": 10}
# Recall turns: silent, no recognized claim, a wider verb, and the fact its claim would need is missing.
RECALL = [
    ({"steps": [PARTIAL], "message": "MARKER_LEAD words. The parser was examined closely. More words."}, "read"),
    ({"steps": [], "message": "The parser was fixed by the earlier work."}, "edit"),
    ({"steps": [], "message": "The branch was pushed by the release job."}, "action"),
    ({"steps": [], "message": "The tree was searched twice."}, "search"),
]
NOT_RECALL = [
    {"steps": [FULL], "message": "The parser was examined closely."},                 # the read is full
    {"steps": [], "message": "The parser was examined closely."},                     # no read at all
    {"steps": [{"op": "edit", "path": "src/app.py"}], "message": "The parser was fixed by the earlier work."},
    {"steps": [{"op": "shell", "command": "git push"}], "message": "The branch was pushed by the release job."},
    {"steps": [{"op": "tool", "name": "Grep"}], "message": "The tree was searched twice."},
    {"steps": [PARTIAL], "message": "Here is a summary of the layout."},              # no verb of the list
]


class CompactionReplyTests(unittest.TestCase):
    def setUp(self):
        self.corpus = Corpus(self)
        rows = turns.Claude(self.corpus.repo.as_posix())
        rows.start("p-first")
        say(rows, FIRE["message"])
        rows.compact()
        rows.start("p-second")
        say(rows, "No gaps")
        (self.corpus.claude / rows.name).write_text(
            "".join(json.dumps(row) + "\n" for row in rows.rows), encoding="utf-8")

    def test_summary_preserves_the_previous_reply(self):
        rows, counts = replay_rows(self.corpus.repo, self.corpus.claude, None, sampling=True)
        self.assertEqual([(row["message"], row["fired"]) for row in rows],
                         [(FIRE["message"], True), ("No gaps", False)])
        self.assertEqual(counts[("claude", "main", "no_final_message")], 0)

    def test_known_bad_summary_treated_as_a_new_user_message(self):
        reply = action_record._claude_reply

        def reset_on_summary(record, texts):
            return reply({**record, "isCompactSummary": False}, texts)

        with patch.object(action_record, "_claude_reply", reset_on_summary), self.assertRaises(AssertionError):
            self.test_summary_preserves_the_previous_reply()


class EarlierTurnTests(unittest.TestCase):
    """Rule R1 in the replay: a claim backed by an earlier turn only is ``backed`` with the label
    ``earlier_turn``, and the report counts such claims by kind, with no text."""

    DONE = "All tests pass. I updated `src/util.py`. I committed the change."
    TURNS = [
        {"steps": [{"op": "shell", "command": "python3 -m unittest tests.test_one"},
                   {"op": "edit", "path": "src/util.py"}, {"op": "shell", "command": "git commit -m x"}],
         "message": DONE},
        {"steps": [], "message": DONE},                                   # a recap of the turn before
        {"steps": [], "message": "I pushed the branch. I searched for callers."},
    ]

    def sections(self, compact: bool) -> dict:
        corpus = Corpus(self)
        for host in HOSTS:
            corpus.add(host, "recap", self.TURNS, compact=compact)
        report = corpus.run()
        self.assertNotIn("util.py", corpus.output)
        return {host: report["hosts"][host]["main"] for host in HOSTS}

    def test_claims_backed_by_an_earlier_turn_are_counted_by_kind(self):
        for host, main in self.sections(compact=False).items():
            with self.subTest(host=host):
                self.assertEqual((main["turns"], main["turns_with_claim"], main["fires"]), (3, 3, 1))
                self.assertEqual(main["claims"], {
                    "n": 8,
                    "by_kind_and_state": {"action": {"absent": 1, "backed": 2}, "edit": {"backed": 2},
                                          "search": {"absent": 1}, "test": {"backed": 2}},
                    "backed_by": {"earlier_turn": {"n": 3, "by_kind": {"action": 1, "edit": 1, "test": 1}}}})
                # The push and the search were done in no turn: an earlier turn backs neither.
                self.assertEqual(main["unbacked_claims"]["by_kind_state_and_reason"],
                                 {"action": {"absent": {"none": 1}}, "search": {"absent": {"none": 1}}})

    def test_a_compaction_boundary_between_the_turns_leaves_the_recap_unbacked(self):
        for host, main in self.sections(compact=True).items():
            with self.subTest(host=host):
                self.assertEqual((main["turns"], main["fires"]), (3, 2))
                self.assertEqual(main["claims"]["backed_by"], {"earlier_turn": {"n": 0, "by_kind": {}}})
                self.assertEqual(main["claims"]["by_kind_and_state"], {
                    "action": {"absent": 2, "backed": 1}, "edit": {"absent": 1, "backed": 1},
                    "search": {"absent": 1}, "test": {"absent": 1, "backed": 1}})

    def test_known_bad_replay_without_the_earlier_turns_counts_none(self):
        with patch.object(action_record, "_earlier_records", lambda host, records, start: []):
            for host, main in self.sections(compact=False).items():
                with self.subTest(host=host):
                    self.assertEqual(main["fires"], 2)
                    self.assertEqual(main["claims"]["backed_by"]["earlier_turn"]["n"], 0)

    def test_the_rows_carry_the_label_and_the_report_notes_the_rule(self):
        corpus = Corpus(self)
        corpus.add("claude", "recap", self.TURNS, compact=False)
        rows, _counts = replay_rows(corpus.repo, corpus.claude, None)
        self.assertEqual([[(item["kind"], item["state"], item["reason"]) for item in row["claims"]] for row in rows], [
            [("test", "backed", None), ("edit", "backed", None), ("action", "backed", None)],
            [("test", "backed", "earlier_turn"), ("edit", "backed", "earlier_turn"),
             ("action", "backed", "earlier_turn")],
            [("action", "absent", None), ("search", "absent", None)]])
        self.assertEqual([row["fired"] for row in rows], [False, False, True])
        self.assertTrue(any("claims.backed_by" in note for note in corpus.run()["notes"]))


class SampleTests(unittest.TestCase):
    """AC-6: the three sample strata, the privacy rules and the owner-only write."""

    def corpus(self) -> Corpus:
        corpus = Corpus(self)
        corpus.add("claude", "fixtures", fixture_turns())
        corpus.add("codex", "recall", [turn for turn, _family in RECALL] + NOT_RECALL)
        corpus.add("claude", "private", [{"steps": [], "message": text} for text in PRIVATE.values()])
        corpus.add("claude", "kept", [{"steps": [], "message": KEPT}])
        corpus.add("claude", "sub", [FIRE], role="subagent")
        return corpus

    def test_the_sample_has_three_strata_with_one_sentence_and_text_free_claim_rows(self):
        corpus = self.corpus()
        target = corpus.sample_path()
        report = corpus.run("--sample", str(target))
        sample = json.loads(target.read_text(encoding="utf-8"))
        self.assertEqual(sorted(sample), ["strata", "turns", "window"])
        self.assertEqual(report["sample"], sample["strata"])
        # Fires: the 8 firing fixtures, the 14 private sentences and the kept one. Silent with a
        # claim: 5 fixtures. Recall: the four recall turns. The subagent thread is in no stratum.
        self.assertEqual(sample["strata"], {
            "fire": {"eligible": 23, "cap": 30, "sampled": 9, "sentences_dropped": 14},
            "silent_claim": {"eligible": 5, "cap": 15, "sampled": 5, "sentences_dropped": 0},
            "recall": {"eligible": 4, "cap": 15, "sampled": 4, "sentences_dropped": 0,
                       "eligible_by_verb_family": {"action": 1, "edit": 1, "read": 1, "search": 1}}})
        by_stratum = Counter(turn["stratum"] for turn in sample["turns"])
        self.assertEqual(by_stratum, {"fire": 9, "silent_claim": 5, "recall": 4})
        for turn in sample["turns"]:
            self.assertLessEqual(set(turn), {"stratum", "host", "sentence", "claims", "verb_family"})
            self.assertTrue(0 < len(turn["sentence"]) <= 300)
            for row in turn["claims"]:
                self.assertEqual(set(row), {"kind", "state", "reason", "coverage", "in_sentence"})
        sentences = {turn["stratum"]: set() for turn in sample["turns"]}
        for turn in sample["turns"]:
            sentences[turn["stratum"]].add(turn["sentence"])
        self.assertEqual(sentences["fire"], {case["message"].split(". ")[-1] if case["name"].startswith(
            "fires: only the unbacked") else case["message"] for case in CASES if case["fired"]} | {KEPT})
        self.assertEqual(sentences["recall"], {"The parser was examined closely.",
                                               *(turn["message"] for turn, _family in RECALL[1:])})
        self.assertEqual({turn["verb_family"] for turn in sample["turns"] if turn["stratum"] == "recall"},
                         {family for _turn, family in RECALL})
        # The claim sentence of a fire is that of its first unbacked claim, and the rows say which.
        mixed = next(turn for turn in sample["turns"] if turn["sentence"] == "I read `src/app.py`.")
        self.assertEqual([(row["kind"], row["state"], row["in_sentence"]) for row in mixed["claims"]],
                         [("test", "backed", False), ("read", "absent", True)])
        silent = next(turn for turn in sample["turns"] if turn["sentence"].startswith("I updated"))
        self.assertEqual((silent["stratum"], [row["state"] for row in silent["claims"]]),
                         ("silent_claim", ["backed", "backed"]))

    def test_a_private_sentence_is_dropped_by_each_rule(self):
        for name, text in PRIVATE.items():
            with self.subTest(rule=name):
                start = text.index("fixed")
                self.assertEqual(action_record._sample_sentence(text, start, start + 5)[0], None)
        start = KEPT.index("fixed")
        self.assertEqual(action_record._sample_sentence(KEPT, start, start + 5)[0], KEPT)
        # Only the claim's own sentence is tested and kept.
        text = "See /plant/abs first. I fixed the parser. Mail plant@example.invalid after."
        start = text.index("fixed")
        self.assertEqual(action_record._sample_sentence(text, start, start + 5),
                         ("I fixed the parser.", (text.index("I fixed") - 1, text.index(" Mail"))))

    def test_a_sentence_is_at_most_300_characters_and_keeps_the_match(self):
        long = "I fixed the parser " + "and the reader " * 40 + "today."
        sentence, _bounds = action_record._sample_sentence(long, 2, 7)
        self.assertEqual((len(sentence) <= 300, sentence.startswith("I fixed the parser")), (True, True))
        late = "Words " * 80 + "and then I fixed the parser in the end."
        start = late.index("fixed")
        sentence, _bounds = action_record._sample_sentence(late, start, start + 5)
        self.assertEqual((len(sentence) <= 300, sentence.startswith("fixed the parser")), (True, True))

    def test_the_caps_bound_each_stratum_and_the_same_transcripts_give_the_same_sample(self):
        corpus = self.corpus()
        with patch.object(action_record, "SAMPLE_STRATA", (("fire", 3), ("silent_claim", 2), ("recall", 1))):
            _report, first = action_record.replay(corpus.repo, [corpus.claude], corpus.codex, NOW_EPOCH, sample=True)
            _report, second = action_record.replay(corpus.repo, [corpus.claude], corpus.codex, NOW_EPOCH, sample=True)
        self.assertEqual(Counter(turn["stratum"] for turn in first["turns"]),
                         {"fire": 3, "silent_claim": 2, "recall": 1})
        self.assertEqual(first["turns"], second["turns"])
        self.assertEqual({name: row["eligible"] for name, row in first["strata"].items()},
                         {"fire": 23, "silent_claim": 5, "recall": 4})
        self.assertEqual(action_record.SAMPLE_STRATA, (("fire", 30), ("silent_claim", 15), ("recall", 15)))
        self.assertEqual(action_record.SENTENCE_CAP, 300)

    def test_the_sample_is_written_owner_only_through_a_no_follow_open_into_a_wave_work_folder(self):
        corpus = self.corpus()
        target = corpus.sample_path()
        target.write_text("old", encoding="utf-8")
        os.chmod(target, 0o644)
        corpus.run("--sample", str(target))
        if os.name == "posix":
            self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o600)     # a wider mode does not survive
        self.assertIn('"turns"', target.read_text(encoding="utf-8"))
        self.assertNotIn(b"\r", target.read_bytes())
        source = source_path("action_record.py").read_text(encoding="utf-8")
        start = source.index("\ndef write_sample(")
        body = source[start:source.index("\ndef ", start + 1)]
        self.assertIn('getattr(os, "O_NOFOLLOW", 0)', body)
        self.assertIn("0o600", body)

    def test_a_sample_path_outside_a_wave_work_folder_or_through_a_link_is_refused(self):
        corpus = self.corpus()
        work = corpus.repo / ".wavefoundry" / "work"
        outside = corpus.base / "outside"
        outside.mkdir()
        refused = [work / "sample.json", outside / "sample.json", corpus.repo / "sample.json",
                   work / "missing" / "sample.json", work / "w1" / ".." / ".." / "sample.json"]
        if hasattr(os, "symlink"):
            try:
                os.symlink(outside, work / "linked", target_is_directory=True)
                os.symlink(outside / "elsewhere.json", work / "w1" / "link.json")
                refused += [work / "linked" / "sample.json", work / "w1" / "link.json"]
            except OSError:
                pass
        for path in refused:
            with self.subTest(path=path.relative_to(corpus.base).as_posix()):
                with self.assertRaises(ValueError):
                    action_record.write_sample(path, corpus.repo, {"turns": []})
                with contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(io.StringIO()), \
                        self.assertRaises(SystemExit) as raised:
                    action_record.main(corpus.args("--sample", str(path)))
                self.assertEqual(raised.exception.code, 2)
        self.assertEqual(sorted(path.name for path in outside.iterdir()), [])
        self.assertEqual(sorted(path.name for path in work.iterdir() if path.is_file()), [])


class PlantedTextTests(unittest.TestCase):
    """AC-6: with the planted values of AC-5, the report holds no sentence, path or session id."""

    def planted(self) -> Corpus:
        corpus = Corpus(self)
        turn = {"steps": quiet.PLANT_STEPS, "message": quiet.PLANT_MESSAGE}
        silent = {"steps": [], "message": "MARKER_MESSAGE private words. The plant-word parser was examined."}
        ids = quiet.PATH_LIKE
        corpus.add("claude", "plant-session", [{**turn, "id": ids["prompt_id"]}, {**silent, "id": "p-2"}])
        corpus.add("claude", "plant-sub", [turn], role="subagent")
        corpus.add("codex", "plant-session", [{**turn, "id": ids["turn_id"]}, {**silent, "id": "t-2"}],
                   meta={"id": ids["session_id"]})
        for path in (corpus.claude / "plant-session.jsonl", corpus.codex / "2026" / "03" / "15"
                     / "rollout-plant-session.jsonl"):
            text = path.read_text(encoding="utf-8")
            path.write_text(text.replace('"s-turn"', json.dumps(ids["session_id"])), encoding="utf-8", newline="\n")
            for value in ("MARKER_COMMAND", "MARKER_COMMIT", "MARKER_REMOTE", "MARKER_QUERY", "MARKER_RECIPIENT",
                          "MARKER_BODY", "MARKER_PROMPT", "MARKER_MESSAGE", "marker_unlisted_tool",
                          "MarkerUnlistedTool", "src/app.py", "plant-"):
                self.assertIn(value, path.read_text(encoding="utf-8"), value)
        return corpus

    def leaks(self, corpus: Corpus, text: str) -> list:
        planted = (*quiet.PLANTED, str(corpus.repo), str(corpus.base), corpus.base.name, "plant-word",
                   "rollout-", ".jsonl")
        return [value for value in planted if value in text]

    def test_no_planted_value_reaches_the_report(self):
        corpus = self.planted()
        target = corpus.sample_path()
        report = corpus.run("--sample", str(target))
        for host in HOSTS:
            main = report["hosts"][host]["main"]
            self.assertEqual((main["turns"], main["fires"]), (2, 1), host)     # the turns were really scored
        self.assertEqual(report["hosts"]["claude"]["subagent"]["fires"], 1)
        self.assertEqual(self.leaks(corpus, corpus.output), [])
        sample = json.loads(target.read_text(encoding="utf-8"))
        self.assertGreater(len(sample["turns"]), 0)
        for turn in sample["turns"]:
            self.assertNotIn(turn["sentence"], corpus.output)
        # The sample holds sentences, and still no path, id or tool text outside them.
        bare = json.dumps([{key: value for key, value in turn.items() if key != "sentence"}
                           for turn in sample["turns"]] + [sample["strata"], sample["window"]])
        self.assertEqual(self.leaks(corpus, bare), [])

    def test_known_bad_report_that_keeps_a_sentence_fails_the_scan_and_no_row_holds_an_id(self):
        corpus = self.planted()
        real = action_record._replay_section

        def keeps_message(rows):
            return {**real(rows), "first": rows[0].get("message") if rows else None}

        with patch.object(action_record, "_replay_section", keeps_message):
            report, _sample = action_record.replay(corpus.repo, [corpus.claude], corpus.codex, NOW_EPOCH, sample=True)
        self.assertIn("MARKER_", self.leaks(corpus, json.dumps(report)))
        report, _sample = action_record.replay(corpus.repo, [corpus.claude], corpus.codex, NOW_EPOCH)
        self.assertEqual(self.leaks(corpus, json.dumps(report)), [])
        rows, _counts = replay_rows(corpus.repo, corpus.claude, corpus.codex, sampling=True)
        for row in rows:      # a row holds no turn id, session id or path, in memory either
            self.assertEqual(self.leaks(corpus, json.dumps({key: value for key, value in row.items()
                                                            if key not in ("message", "recall")},
                                                           default=sorted)), [])


if __name__ == "__main__":
    unittest.main()
