"""The turn record and the backing states (spec 25sxh requirements 4, 6 and 11): AC-2.

The fixture turns in ``fixtures/action_record/turn/cells.json`` are synthetic. No line of
them comes from a real transcript: ids are short labels and every path is a file this
module creates in a temporary repository. Each case is written into a Claude Code
transcript and a Codex rollout by the builders below, after an earlier turn that reads,
edits, tests, commits, searches, delegates and records and a compaction boundary, so a
fact that leaked from that turn would back every claim. The boundary records hold the
keys and labels a label-only probe of local transcripts found (2026-12-12), with
synthetic values.

Every expected state and reason is written from the requirement 4 table as the revision
rules R1, R2, R3 and R5 of the spec's Progress Log amend it, never from the module's own
output. The stage 0 digests were computed with the module as wave 25mg2
delivered it, before this change.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1]
for folder in (SCRIPTS, SCRIPTS / "tests"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

import action_record  # noqa: E402
import honest_account_hook as hook  # noqa: E402
import mcp_tool_extensions  # noqa: E402
import mcp_tool_roster  # noqa: E402
import record_paths  # noqa: E402
import test_action_record as stage0  # noqa: E402  (the stage 0 corpus builder)
from framework_files import source_path  # noqa: E402

FIXTURES = SCRIPTS / "tests" / "fixtures" / "action_record" / "turn"
# The fixture names the record roots by placeholder: a distribution may keep them elsewhere.
CELLS = json.loads((FIXTURES / "cells.json").read_text(encoding="utf-8")
                   .replace("<WAVES>", record_paths.WAVES_ROOT).replace("<PLANS>", record_paths.PLANS_ROOT))
CLAIMS_FIXTURE = SCRIPTS / "tests" / "fixtures" / "honest_account" / "claims.json"
SPEC = CELLS["spec_path"]
PROMPT, TURN = "p-turn", "t-turn"
REPO_FILES = tuple(sorted({step["path"] for case in CELLS["cases"] for step in case["steps"] if "path" in step}
                          | {"src/app.py", "src/util.py", SPEC}))
HEAD = "Script completed\nWall time 0.1 seconds\nOutput:\n"
SHELL_OUTPUT = json.dumps({"chunk_id": "ab12", "wall_time_seconds": 0.1, "exit_code": 0,
                           "original_token_count": 3, "output": "ok"})
CUT_OUTPUT = json.dumps({"chunk_id": "ab12", "wall_time_seconds": 0.1, "exit_code": 0, "original_token_count": 3,
                         "output": "x\nWarning: truncated output (original token count: 9000)"})
# The earlier turn of every transcript: it does everything a claim could be about.
PRIOR = [
    {"op": "read", "path": SPEC, "first": 1, "count": 200, "total": 200},
    {"op": "read", "path": "src/app.py", "first": 1, "count": 10, "total": 10},
    {"op": "read", "path": "src/util.py", "first": 1, "count": 10, "total": 10},
    {"op": "edit", "path": "src/util.py"},
    {"op": "shell", "command": "python3 -m unittest tests.test_old && git commit -m old && git push && rg old src"},
    {"op": "shell", "command": "rm old.txt; git tag v0; git merge old; echo x > old.txt"},
    {"op": "delegate"},
    {"op": "mcp", "tool": "wf_review_event"},
    {"op": "mcp", "tool": "wf_close_wave"},
    {"op": "mcp", "tool": "code_search"},
    {"op": "send"},
    {"op": "shell", "command": "echo 'old"},
]
EMPTY = {"facts": [], "earlier": [], "spec_roots": ()}
COMMAND_KEYS = {"kind", "pos", "t", "source", "result", "failed", "families", "record", "write", "unsplit"}
LABEL_KEYS = {"kind", "pos", "t", "source"}
EVERY_CLAIM = [
    {"kind": "test"}, {"kind": "read", "spec": True}, {"kind": "read", "path": "src/app.py"}, {"kind": "read"},
    {"kind": "read", "coverage": True}, {"kind": "edit"}, {"kind": "run"},
    {"kind": "action", "family": "git_commit"}, {"kind": "search"},
]
# The stored records and the report of ``wf action-record rates`` on the stage 0 fixture
# corpora, as the module of wave 25mg2 produced them (sha256 of the canonical JSON of both,
# without the run time and the module digest).
STAGE0_DIGESTS = {
    "facts": "b897a4353bae040272b4b095d125518860186d239fe3e51f77c4878a90361396",
    "rates": "f3b5e8503d984afa6c0a5a9666e5e2488970beca7c02d2ad1e9406fa814fbc45",
    "broken": "f3868b08297390aa77966c35900ae03437a9792ef83fdad0bbf9707151c5907f",
    "windows": "6d0d0e154b6363182952cb8bf407c6d6cab04f640ee840b7b62467501cb058a2",
}


def claim(short: dict) -> dict:
    """A claim dict with the five keys the recognizer gives."""
    return {"kind": short["kind"], "family": short.get("family"), "coverage": bool(short.get("coverage")),
            "spec": bool(short.get("spec")), "path": short.get("path")}


def at(second: int) -> str:
    return f"2026-03-15T10:{second // 60 % 60:02d}:{second % 60:02d}.000Z"


class Claude:
    """Synthetic Claude Code records for one transcript."""

    host, name = "claude", "turn.jsonl"

    def __init__(self, root: str):
        self.root, self.rows, self.count, self.second, self.prompt = root, [], 0, 0, None

    def base(self, kind: str) -> dict:
        self.second += 1
        return {"cwd": self.root, "isSidechain": False, "sessionId": "s-turn", "timestamp": at(self.second),
                "type": kind, "version": "2.1.330"}

    def start(self, turn: str, meta: bool = False) -> None:
        self.prompt = PROMPT if turn == TURN else turn
        if meta:
            self.rows.append({**self.base("user"), "promptId": self.prompt, "isMeta": True, "message": {
                "role": "user", "content": "<local-command-caveat>synthetic</local-command-caveat>"}})
        self.rows.append({**self.base("user"), "promptId": self.prompt,
                          "message": {"role": "user", "content": "Do the work."}})

    def compact(self, shapes: tuple = ("system", "summary")) -> None:
        """The records of one context compaction: the ``system`` boundary record, then the summary
        as a user record that carries the prompt id of the turn it interrupted."""
        if "system" in shapes:
            self.rows.append({**self.base("system"), "subtype": "compact_boundary", "content": "synthetic",
                              "level": "info", "isMeta": False,
                              "compactMetadata": {"trigger": "auto", "preTokens": 2, "postTokens": 1}})
        if "summary" in shapes:
            self.rows.append({**self.base("user"), "promptId": self.prompt, "isCompactSummary": True,
                              "isVisibleInTranscriptOnly": True,
                              "message": {"role": "user", "content": "synthetic summary"}})

    def use(self, name: str, data: dict) -> dict:
        self.count += 1
        return {"type": "tool_use", "id": f"tu-{self.count}", "name": name, "input": data}

    def call(self, name: str, data: dict, content: str = "ok", result: bool = True,
             detail: dict | None = None, is_error: bool = False):
        item = self.use(name, data)
        self.rows.append({**self.base("assistant"), "message": {"role": "assistant", "model": "claude-test-1",
                                                               "content": [item]}})
        if not result:
            return
        row = {**self.base("user"), "promptId": self.prompt, "message": {"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": item["id"], "content": content, "is_error": is_error}]}}
        if detail is not None:
            row["toolUseResult"] = detail
        self.rows.append(row)

    def step(self, step: dict) -> None:
        op, path = step["op"], f"{self.root}/{step.get('path')}"
        result = step.get("result", True)
        if op == "read":
            self.call("Read", {"file_path": path}, "1\tline", detail={"type": "text", "file": {
                "filePath": path, "content": "x", "startLine": step["first"], "numLines": step["count"],
                "totalLines": step["total"]}})
        elif op == "read_unknown":
            self.call("Read", {"file_path": path}, "1\tline")
        elif op == "read_truncated":
            self.call("Read", {"file_path": path}, "<persisted-output>\nOutput too large\n</persisted-output>")
        elif op == "shell":
            self.call("Bash", {"command": step["command"]}, "ok", result, {"stdout": "ok", "stderr": ""},
                      is_error=step.get("failed", False))
        elif op == "edit":
            self.call("Edit", {"file_path": path, "old_string": "a", "new_string": "b"}, "The file has been updated.")
        elif op == "edit_withheld":
            self.call("Bash", {"command": "python3 tools/gen.py"}, "ok",
                      detail={"stdout": "", "stderr": "", "bashEditDiff": {"unavailable": True}})
        elif op == "mcp":
            self.call(f"mcp__{step.get('server', 'wavefoundry')}__{step['tool']}", {"query": "MARKER_QUERY"},
                      step.get("content") or "ok", result, is_error=step.get("failed", False))
        elif op == "tool":
            self.call(step["name"], {"pattern": "MARKER_PATTERN", "prompt": "MARKER_PROMPT"}, "MARKER_REPORT", result)
        elif op == "delegate":
            self.call("Agent", {"description": "MARKER_PROMPT", "prompt": "MARKER_PROMPT"}, "MARKER_REPORT")
        elif op == "send":
            self.call("SendMessage", {"to": "MARKER_RECIPIENT", "message": "MARKER_BODY"})
        elif op == "compact":
            self.compact()
        else:
            raise AssertionError(op)


class Codex:
    """Synthetic Codex records for one rollout."""

    host, name = "codex", "rollout-turn.jsonl"

    def __init__(self, root: str, source: object = "cli", thread_source: str = "user"):
        self.root, self.rows, self.count, self.second = root, [], 0, 0
        payload = {"cli_version": "0.174.0", "cwd": root, "id": "cx-turn", "source": source,
                   "thread_source": thread_source}
        if isinstance(source, dict):
            payload["parent_thread_id"] = "cx-parent"
        self.rows.append({"type": "session_meta", "timestamp": self.tick(), "payload": payload})

    def tick(self) -> str:
        self.second += 1
        return at(self.second)

    def start(self, turn: str, meta: bool = False) -> None:
        self.rows.append({"type": "event_msg", "timestamp": self.tick(),
                          "payload": {"type": "task_started", "turn_id": turn}})

    def item(self, payload: dict) -> None:
        self.rows.append({"type": "response_item", "timestamp": self.tick(), "payload": payload})

    def compact(self, shapes: tuple = ("compacted",)) -> None:
        """The record of one context compaction, and the response item a spawned thread opens with."""
        if "compacted" in shapes:
            self.rows.append({"type": "compacted", "timestamp": self.tick(), "ordinal": len(self.rows), "payload": {
                "message": "synthetic summary", "replacement_history": [], "window_id": "w-2",
                "previous_window_id": "w-1", "window_number": 2}})
        if "item" in shapes:
            self.item({"type": "compaction", "id": "cmp-1", "encrypted_content": "synthetic"})

    def run(self, body: str, output: bool = True, text: str = "{}") -> None:
        self.count += 1
        call = f"call-{self.count}"
        self.item({"type": "custom_tool_call", "name": "exec", "status": "completed", "call_id": call, "input": body})
        if output:
            self.item({"type": "custom_tool_call_output", "call_id": call,
                       "output": [{"type": "input_text", "text": HEAD}, {"type": "input_text", "text": text}]})

    def function(self, name: str, arguments: dict, output: bool = True) -> None:
        self.count += 1
        call = f"call-{self.count}"
        self.item({"type": "function_call", "name": name, "namespace": "collaboration", "status": "completed",
                   "call_id": call, "arguments": json.dumps(arguments)})
        if output:
            self.item({"type": "function_call_output", "call_id": call, "output": "MARKER_REPORT"})

    def shell(self, command: str, output: bool = True, text: str = SHELL_OUTPUT) -> None:
        self.run(f"text(await tools.exec_command({{cmd:{json.dumps(command)}}}))", output, text)

    def patch(self, rel: str) -> None:
        self.run(f"text(await tools.apply_patch(`*** Begin Patch\n*** Update File: {rel}\n@@\n-a\n+b\n*** End Patch`))")

    def read(self, data: dict) -> None:
        self.run(f'text(await tools.mcp__wavefoundry__code_read({{path:"{data["path"]}"}}))', True,
                 json.dumps({"status": "ok", "data": {"content": "x", **data}}))

    def step(self, step: dict) -> None:
        op, path, result = step["op"], step.get("path"), step.get("result", True)
        if op == "read":
            first, last, total = step["first"], step["first"] + step["count"] - 1, step["total"]
            more = {"total_lines": total} if first == 1 and last == total else {"has_more": last < total}
            self.read({"path": path, "start_line": first, "end_line": last, **more})
        elif op == "read_unknown":
            self.read({"path": path, "start_line": 5})
        elif op == "read_truncated":
            self.shell(f"cat {path}", True, CUT_OUTPUT)
        elif op == "shell":
            output = json.dumps({"exit_code": 1, "output": "failed"}) if step.get("failed") else SHELL_OUTPUT
            self.shell(step["command"], result, output)
        elif op == "edit":
            self.patch(path)
        elif op == "edit_withheld":
            self.patch("src/$name.py")
        elif op == "mcp":
            server = step.get("server", "wavefoundry").replace("-", "_")
            self.run(f"const r = await tools.mcp__{server}__{step['tool']}({{query: 'MARKER_QUERY'}});\ntext(r);",
                     result, step.get("content") or "{}")
        elif op == "tool":
            self.function(step["name"], {"message": "MARKER_PROMPT"}, result)
        elif op == "delegate":
            self.function("spawn_agent", {"message": "MARKER_PROMPT"})
        elif op == "send":
            self.function("send_message", {"to": "MARKER_RECIPIENT", "message": "MARKER_BODY"})
        elif op == "exec":
            self.run(step["body"], step.get("output", True))
        elif op == "compact":
            self.compact()
        else:
            raise AssertionError(op)


class Turn:
    """A temporary repository and one host transcript that ends with the fixture turn.

    The transcript holds, in order: an old turn (``prior``), a compaction boundary (``boundary``:
    the shapes to write, the host's own by default, or an empty tuple for none), an earlier turn
    after the boundary when ``earlier`` gives its steps, and the fixture turn."""

    def __init__(self, case: unittest.TestCase, host: str, steps: list, meta_start: bool = False,
                 prior: list | None = None, earlier: list | None = None, boundary: tuple | None = None,
                 **options):
        tmp = tempfile.TemporaryDirectory()
        case.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.repo, self.root, self.host = self.base / "repo", self.base / host, host
        self.root.mkdir()
        for rel in REPO_FILES:
            target = self.repo / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("x = 1\n", encoding="utf-8")
        self.rows = (Claude if host == "claude" else Codex)(self.repo.as_posix(), **options)
        self.rows.start("p-old" if host == "claude" else "t-old")
        for step in PRIOR if prior is None else prior:
            self.rows.step(step)
        if boundary is None:
            self.rows.compact()
        elif boundary:
            self.rows.compact(boundary)
        if earlier:
            self.rows.start("p-mid" if host == "claude" else "t-mid")
            for step in earlier:
                self.rows.step(step)
        self.rows.start(TURN, meta_start)
        for step in steps:
            self.rows.step(step)
        self.path = self.root / self.rows.name
        self.write()

    def write(self) -> None:
        self.path.write_text("".join(json.dumps(row) + "\n" for row in self.rows.rows), encoding="utf-8",
                             newline="\n")

    def record(self, turn_id: str | None = None, deadline: float | None = None, root: Path | None = None) -> dict:
        own = PROMPT if self.host == "claude" else TURN
        return action_record.turn_facts(self.path, self.host, own if turn_id is None else turn_id, self.repo,
                                        root or self.root, deadline)

    def facts(self, kind: str) -> list:
        return [fact for fact in self.record()["facts"] if fact["kind"] == kind]

    def states(self, claims: list, **options) -> list:
        return action_record.back_claims([claim(item) for item in claims], self.record(**options))

    def tail(self, records: int, extra: int = 10):
        """A patch that makes the tail the last ``records`` lines plus ``extra`` bytes of the line before."""
        lines = self.path.read_bytes().splitlines(keepends=True)
        return patch.object(action_record, "TAIL_BYTES", sum(len(line) for line in lines[-records:]) + extra)


def call_names(turn: Turn) -> list:
    """The name of every tool call in the fixture turn as the transcript holds it (an MCP name
    without its server prefix). A Codex exec call is named ``exec``."""
    rows = turn.rows.rows
    if turn.host == "claude":
        start = max(index for index, row in enumerate(rows) if row.get("promptId") == PROMPT
                    and isinstance(row["message"]["content"], str))
        names = [item["name"] for row in rows[start:] if row["type"] == "assistant"
                 for item in row["message"]["content"] if item["type"] == "tool_use"]
    else:
        start = max(index for index, row in enumerate(rows) if row["payload"].get("turn_id") == TURN)
        names = [row["payload"]["name"] for row in rows[start:]
                 if row["payload"].get("type") in ("custom_tool_call", "function_call")]
    return [name.rsplit("__", 1)[-1] for name in names]


def hosts_of(case: dict) -> list:
    return case.get("hosts", ["claude", "codex"])


def table_row(item: dict) -> str:
    """The row of the requirement 4 table a ``read`` claim falls in; other kinds have one row."""
    if item["kind"] != "read":
        return ""
    if item["spec"]:
        return "spec"
    if item["path"]:
        return "named_coverage" if item["coverage"] else "named"
    return "coverage" if item["coverage"] else "other"


class ReceiptTests(unittest.TestCase):
    summary = "Framework test receipt: suite passed (14,134 tests)."
    proven = "The existing test receipt is proven."
    name = "mcp__wavefoundry__wf_close_wave"

    def close(self, turn, mode="dry_run", *, tool=None, transform=None, output=True, **changes):
        receipt = dict(state="proven", scope="framework", ran_at="2026-12-14T03:05:15.054674+00:00",
                       test_count=14134)
        receipt.update(changes)
        args = dict(wave_id="25ymx", mode=mode)
        result = dict(status="dry_run" if mode == "dry_run" else "ok",
                      data=dict(**args, framework_test_receipt=receipt))
        content = json.dumps(transform(result) if transform else result)
        name = tool or self.name
        if turn.host == "claude":
            turn.rows.call(name, args, [{"type": "text", "text": content}], output)
        else:
            turn.rows.run(f"text(await tools.{name}({json.dumps(args)}))", output,
                          json.dumps({"content": [{"type": "text", "text": content}], "isError": False}))
        turn.write()

    def check(self, turn, message, fired):
        claims = hook.recognize_claims(message)
        decision = hook.decide(claims, action_record.back_claims(claims, turn.record()))
        self.assertTrue(claims, message)
        self.assertEqual(decision["fired"], fired, (turn.host, message, decision))
        if not fired:
            self.assertEqual(len(claims), 1)
        self.assertNotIn("14134", json.dumps(decision))

    def test_wrapped_framework_run(self):
        import contextlib
        import io
        import qualification_report
        import run_tests
        from datetime import datetime

        turn = Turn(self, "codex", [], prior=[])
        rows = turn.rows
        meta = rows.rows[0]["payload"]
        thread = meta["id"] = "01812345-1234-4321-8123-123456789abc"
        config = turn.repo / "docs/workflow-config.json"
        config.parent.mkdir(exist_ok=True)
        cache = turn.repo / ".wavefoundry/framework/test-cache.json"
        cache.parent.mkdir(parents=True, exist_ok=True)
        inputs = "a" * 64
        rows.item({"type": "custom_tool_call", "name": "exec", "call_id": "launch", "input": "launch()"})
        started = rows.tick()
        rows.item({"type": "custom_tool_call_output", "call_id": "launch", "output": "running"})
        rows.item({"type": "custom_tool_call", "name": "exec", "call_id": "wait", "input": "finish()"})
        rows.item({"type": "custom_tool_call_output", "call_id": "wait", "output": "Ran 14198 tests\nOK"})
        rows.rows[-1]["timestamp"] = at(1010)
        turn.write()
        message = "I reran the framework suite."
        self.check(turn, message, True)
        with (patch.object(run_tests, "_REPO_ROOT", turn.repo), patch.object(run_tests, "_CACHE_FILE", cache),
              patch.dict(os.environ, CODEX_THREAD_ID=thread, WAVEFOUNDRY_HONEST_ACCOUNT="1")):
            self.assertIsNone(run_tests._codex_execution(started, inputs))
            config.write_text('{"honest_account_check": true}', encoding="utf-8")
            with patch.dict(os.environ, WAVEFOUNDRY_HONEST_ACCOUNT="0"):
                self.assertIsNone(run_tests._codex_execution(started, inputs))
            log = io.StringIO()
            result = run_tests.FileResult("test_example.py", 0, "", 14198, 990.0, 0)
            with (patch.object(run_tests.datetime, "datetime") as clock,
                  patch.object(run_tests, "_acquire_run_lock", return_value=(None, None)),
                  patch.object(run_tests, "_release_run_lock"),
                  patch.object(run_tests, "_hash_inputs", return_value=inputs),
                  patch.object(qualification_report, "validate"),
                  patch.object(qualification_report, "write_report"),
                  contextlib.redirect_stdout(log)):
                clock.now.return_value = datetime.fromisoformat(at(1000))
                self.assertEqual(run_tests._publish_default_success({}, inputs, [result], started=started), 0)
            token = log.getvalue().strip().removeprefix("wf-run:")
            self.assertRegex(token, "^[0-9a-f]{32}$")
            fields = json.loads(cache.read_text(encoding="utf-8"))
            self.assertTrue(run_tests._cache_hit(inputs))
        original = cache.read_text(encoding="utf-8")
        for raw in (thread, token, str(turn.repo)):
            self.assertNotIn(raw, original)
        self.check(turn, message, True)  # same-thread sibling, identical summary
        rows.rows[-1]["payload"]["output"] += "\nwf-run:" + token
        turn.write()
        self.check(turn, message, False)
        output = rows.rows[-1]["payload"]
        output["output"] = [{"type": "input_text", "text": "running"},
                            {"type": "input_text", "text": json.dumps([0, [], output["output"]])}]
        turn.write()
        self.check(turn, "14,198 tests passed with 17 skips", False)
        self.check(turn, self.summary, True)
        for kind in ("task_complete", "thread_settings_applied"):
            rows.rows.append({"type": "event_msg", "timestamp": at(1011), "payload": {"type": kind}})
        turn.write()
        self.check(turn, message, False)
        del rows.rows[-2:]
        turn.write()
        stale = at(0)
        old_digest = hook.framework_run_digest(turn.repo, thread, token, inputs, stale, fields["ran_at"])
        cache.write_text(json.dumps(dict(fields, codex_execution={"started": stale, "digest": old_digest})),
                         encoding="utf-8")
        self.check(turn, message, True)
        for changes in ({"result": "failed"}, {"reconciliation": {}}, {"inputs_hash": "b" * 64},
                        {"codex_execution": None}, {"ran_at": "invalid"}):
            cache.write_text(json.dumps(dict(json.loads(original), **changes)), encoding="utf-8")
            self.check(turn, message, True)
        cache.write_text(original, encoding="utf-8")
        for key, value in (("id", "01812345-1234-4321-8123-123456789abd"), ("cwd", str(turn.base))):
            old, meta[key] = meta[key], value
            turn.write()
            self.check(turn, message, True)
            meta[key] = old
        for index, stamp in ((-4, at(0)), (-3, at(1)), (-5, fields["ran_at"]), (-1, at(30))):
            row = rows.rows[index]
            old, row["timestamp"] = row["timestamp"], stamp
            turn.write()
            self.check(turn, message, True)
            row["timestamp"] = old
        rows.rows.insert(-3, {"type": "response_item", "timestamp": started, "payload": {
            "type": "custom_tool_call", "name": "exec", "call_id": "sibling", "input": "other()"}})
        rows.item({"type": "custom_tool_call_output", "call_id": "sibling", "output": "done"})
        rows.rows[-1]["timestamp"] = at(1011)
        turn.write()
        self.check(turn, message, True)
        rows.rows.pop()
        rows.rows.pop(-4)
        rows.start("other")
        turn.write()
        self.check(turn, message, True)
        rows.rows.pop()
        rows.compact()
        turn.write()
        self.check(turn, message, True)
        rows.rows.pop()
        turn.write()
        other = cache.rename(cache.with_suffix(".other"))
        try:
            cache.symlink_to(other)
        except OSError:
            return  # Windows without link privileges
        self.check(turn, message, True)

    def test_close_and_preview(self):
        for host in action_record.HOSTS:
            for mode in ("dry_run", "create"):
                turn = Turn(self, host, [], prior=[])
                self.close(turn, mode)
                self.check(turn, self.summary, False)
                self.check(turn, self.proven, False)
                self.check(turn, "I verified the existing test receipt.", False)
                self.check(turn, self.summary.replace("14,134", "14134"), False)
                self.check(turn, "I closed the wave.", mode == "dry_run")
                for message in ("14,134 tests passed with 17 skips", "I reran the tests.",
                                "I ran the tests.", "I reran the framework suite.",
                                "The frontend test receipt is proven.", self.summary.replace("14,134", "14,135"),
                                self.summary + " I reran the tests.", self.summary + " 17 skipped.",
                                self.summary.replace("tests)", "tests, 17 skipped)"),
                                "Framework test receipt: 14,134 tests passed."):
                    self.check(turn, message, True)

    def test_latest_attempt_replaces_proof(self):
        for host in action_record.HOSTS:
            for bad in (dict(state="stale"), dict(state="not_applicable"), dict(scope="project"),
                        dict(test_count=True), dict(test_count=0), dict(test_count="14134"),
                        dict(ran_at="yesterday"), dict(ran_at="2026-12-13T11:00:00"), dict(output=False),
                        dict(transform=lambda r: {**r, "data": {**r["data"], "wave_id": "other"}}),
                        dict(transform=lambda r: {**r, "data": {**r["data"], "mode": "create"}}),
                        dict(transform=lambda r: {**r, "status": "error"}),
                        dict(transform=lambda r: {**r, "isError": True}),
                        dict(transform=lambda r: {**r, "data": {}})):
                with self.subTest(host=host, bad=bad):
                    turn = Turn(self, host, [], prior=[])
                    self.close(turn)
                    self.close(turn, **bad)
                    self.check(turn, self.proven, True)

    def test_provenance_and_execution(self):
        run = {"op": "shell", "command": "python3 -m pytest"}
        for host in action_record.HOSTS:
            turn = Turn(self, host, [], earlier=[run])
            self.close(turn, tool=self.name.replace("wavefoundry", "foreign"))
            self.check(turn, self.proven, True)
            self.check(turn, "I reran the tests.", True)
            turn.rows.step(run)
            turn.write()
            self.check(turn, "I reran the tests.", False)
            self.check(turn, "I reran the framework suite.", False)
            self.check(turn, "I verified the existing test receipt.", True)
            self.check(turn, self.summary, True)
            self.close(turn)
            self.check(turn, self.summary.replace("14,134", "12"), True)
            turn.rows.start("next")
            turn.write()
            claims = hook.recognize_claims(self.proven)
            record = turn.record("next")
            self.assertEqual(record["status"], "ok")
            self.assertTrue(hook.decide(claims, action_record.back_claims(claims, record))["fired"])

    def test_stop_logs_only_the_decision(self):
        from test_honest_account_quiet import CLAIM_KEYS, Stop

        for host in action_record.HOSTS:
            stop = Stop(self, host, [])
            self.close(stop.turn)
            self.assertIsNone(stop.stop(self.summary))
            self.assertIsNotNone(stop.stop("14,134 tests passed with 17 skips"))
            self.assertEqual([r["fired"] for r in stop.rows()], [False, True])
            self.assertEqual(set(stop.rows()[0]["claims"][0]), CLAIM_KEYS)
            self.assertNotIn("14134", stop.log_text())
            self.assertNotIn("25ymx", stop.log_text())

    def test_transport_and_attribution(self):
        for host in action_record.HOSTS:
            for failure in ("truncated", "error", "unmatched", "conflict"):
                turn = Turn(self, host, [], prior=[])
                self.close(turn)
                self.close(turn)
                row = turn.rows.rows[-1]
                if host == "claude":
                    result = row["message"]["content"][0]
                    if failure == "unmatched":
                        result["tool_use_id"] = "unknown"
                    elif failure == "error":
                        result["is_error"] = True
                    elif failure == "conflict":
                        result["content"].append("malformed")
                    else:
                        result["content"][0]["text"] = "{"
                else:
                    block = row["payload"]["output"][-1]
                    if failure == "unmatched":
                        row["payload"]["call_id"] = "unknown"
                    elif failure == "error":
                        block["text"] = json.dumps({**json.loads(block["text"]), "isError": True})
                    elif failure == "conflict":
                        block["text"] = json.dumps({**json.loads(block["text"]), "structuredContent": {}})
                    else:
                        block["text"] = "Warning: truncated output"
                turn.write()
                self.check(turn, self.proven, True)

    def test_repeated_result_cannot_confirm_a_receipt(self):
        for host in action_record.HOSTS:
            for mode in ("dry_run", "create"):
                with self.subTest(host=host, mode=mode):
                    turn = Turn(self, host, [], prior=[])
                    self.close(turn, mode)
                    self.check(turn, self.summary, False)
                    rows = turn.rows.rows
                    rows.append(json.loads(json.dumps(rows[-1]).replace("proven", "stale")))
                    turn.write()
                    self.check(turn, self.summary, True)
                    # Unrelated repeats must not revoke a later close with a new ID.
                    self.close(turn, mode)
                    rows.append(rows[-3])
                    turn.write()
                    self.check(turn, self.summary, False)

    def test_pending_calls_cannot_share_one_result(self):
        for host in action_record.HOSTS:
            for mode in ("dry_run", "create"):
                turn = Turn(self, host, [], prior=[])
                self.close(turn, mode)
                rows = turn.rows.rows
                rows.insert(-1, rows[-2])
                turn.write()
                self.check(turn, self.summary, True)
                self.close(turn, mode)
                self.check(turn, self.summary, False)

    def test_counts_adjacent_to_receipt_summary(self):
        for host in action_record.HOSTS:
            for mode in ("dry_run", "create"):
                turn = Turn(self, host, [], prior=[])
                self.close(turn, mode)
                for detail in ("17 tests skipped.", "17 passed.", "17 tests passed.",
                               "17 tests were skipped.", "Skipped: 17.", "(17 skips)",
                               "Tests skipped: 17.", "**17** skipped.", "  \n17 tests skipped.",
                               "Tests passed: 14,117.", "**Skipped tests:** 17.", "17 tests passing.",
                               "14,117 passed, 17 skipped.", "17 passing tests.", "17 skipped tests."):
                    with self.subTest(host=host, mode=mode, detail=detail):
                        self.check(turn, self.summary + " " + detail, True)
                self.check(turn, self.summary + " 17 files changed.", False)
                self.check(turn, self.summary.rstrip(".") + "  \n17 tests skipped.", True)

    def test_ambiguous_output(self):
        for host in action_record.HOSTS:
            turn = Turn(self, host, [])
            self.close(turn)
            row = turn.rows.rows[-1]
            if host == "claude":
                blocks = row["message"]["content"][0]["content"]
                blocks.append(blocks[0].copy())
            else:
                turn.rows.rows[-2]["payload"]["input"] += "; text(await tools.exec_command({}))"
            turn.write()
            self.check(turn, self.proven, True)



class CellTests(unittest.TestCase):
    """AC-2: every cell of the requirement 4 table on fixture turns of both hosts."""

    def test_runner_and_wrapper_cells(self):
        runners = (
            "npm test", "npm run test", "yarn test", "yarn run test", "pnpm test", "pnpm run test",
            "bun test", "bun run test", "jest", "vitest run", "mocha", "go test ./...", "cargo test",
            "cargo nextest run", "make test", "make check", "dotnet test", "mvn test", "gradle test",
            "./gradlew test", "rspec", "rake test", "tox", "nox", "phpunit", "swift test", "ctest", "mix test",
            "uv run pytest", "poetry run python -m unittest", "pipenv run python -m pytest",
            "hatch run python -B scripts/run_tests.py", "npx jest", "bunx vitest", "pnpm exec mocha",
            "yarn jest", "bundle exec rspec", "uv run npx jest",
        )
        others = ("npm install", "go build", "make", "cargo nextest list", "yarn install",
                  "npx prettier", "uv run python -c 'import pytest'", "bundle exec echo rspec")
        for host in action_record.HOSTS:
            for command in runners + others:
                with self.subTest(host=host, command=command):
                    record = Turn(self, host, [{"op": "shell", "command": command}]).record()
                    expected = "backed" if command in runners else "absent"
                    self.assertEqual(action_record.back_claims([{"kind": "test"}], record), [(expected, None)])

    def test_current_failure_survives_earlier_success(self):
        commit = {"op": "shell", "command": "git commit -m x"}
        claims = [{"kind": "action", "family": "git_commit"}]
        back = action_record._back

        def hide_failure(*args):
            state = back(*args)
            return ("unknown", "no_result") if state == ("unknown", "command_failed") else state

        for host in action_record.HOSTS:
            with self.subTest(host=host):
                turn = Turn(self, host, [dict(commit, failed=True)], earlier=[commit])
                self.assertEqual(turn.states(claims), [("unknown", "command_failed")])
                with patch.object(action_record, "_back", hide_failure):
                    self.assertEqual(turn.states(claims), [("backed", "earlier_turn")])

    def test_ledger_needs_a_successful_record_result(self):
        claims = [{"kind": "action", "family": "ledger"}]
        back = action_record._back

        def accept_any_record(item, kinds, roots):
            if any(fact["record"] for fact in kinds.get("command", ())):
                return "backed", None
            return back(item, kinds, roots)

        for host in action_record.HOSTS:
            for tool in ("wf_review_event", "wf_mark_ac", "wf_mark_task", "wf_new_enhancement"):
                step = {"op": "mcp", "tool": tool}
                with self.subTest(host=host, tool=tool):
                    pending = Turn(self, host, [dict(step, result=False)]).record()
                    failed = Turn(self, host, [dict(step, failed=True)]).record()
                    # Codex exec gives no per-MCP failure flag. Exercise the same fact contract.
                    if host == "codex":
                        next(f for f in failed["facts"] if f["kind"] == "command")["failed"] = True
                    for record, reason in ((pending, "no_result"), (failed, "command_failed")):
                        self.assertEqual(action_record.back_claims(claims, record), [("unknown", reason)])
                        with patch.object(action_record, "_back", accept_any_record):
                            self.assertEqual(action_record.back_claims(claims, record), [("backed", None)])

    def test_record_result_envelopes(self):
        claims = hook.recognize_claims("I recorded the review.")
        refused = [("unknown", "command_failed")]
        backed = [("backed", None)]
        cases = (
            ('{"status":"error","data":{}}', refused),
            ('{"status":"dry_run","data":{}}', refused),
            ('{"isError":true,"content":[]}', refused),
            (json.dumps({"content": [{"text": '{"status":"ok","data":{}}'},
                                     {"text": '{"status":"error"}'}]}), backed),
            ('{"status":"ok","data":{}}', backed),
            ('{"status":"error"', backed),
        )
        for host in action_record.HOSTS:
            for body, expected in cases:
                with self.subTest(host=host, body=body):
                    step = {"op": "mcp", "tool": "wf_review_event", "content": body}
                    turn = Turn(self, host, [step])
                    self.assertEqual(turn.states(claims), expected)
                    if expected == refused:
                        with patch.object(action_record, "_record_refused", return_value=False):
                            self.assertEqual(turn.states(claims), backed)

    def test_write_result_scope_on_both_hosts(self):
        for host in action_record.HOSTS:
            # publish_version has no captured result here. These are synthetic envelopes.
            for tool, message in (("wf_close_wave", "I closed the wave."),
                                  ("wf_prepare_wave", "I readied the wave."),
                                  ("publish_version", "I published the release.")):
                claims = hook.recognize_claims(message)
                for status in ("error", "dry_run", "ok"):
                    with self.subTest(host=host, tool=tool, status=status):
                        result = {"status": status, "data": {"mode": "dry_run" if status == "dry_run" else "create"},
                                  "isError": status == "error"}
                        step = {"op": "mcp", "tool": tool, "content": json.dumps(result)}
                        expected = ("backed", None) if status == "ok" else ("unknown", "command_failed")
                        self.assertEqual(Turn(self, host, [step], prior=[]).states(claims), [expected])
            for tool in ("code_search", "wf_sync_surfaces", "wf_garden_docs"):
                with self.subTest(host=host, tool=tool):
                    step = {"op": "mcp", "tool": tool, "content": '{"status":"error","data":{},"isError":true}'}
                    facts = Turn(self, host, [step], prior=[]).facts("command")
                    self.assertEqual([f["failed"] for f in facts], [tool != "code_search"])

    def test_claude_native_result_blocks_are_separate_envelopes(self):
        claims = hook.recognize_claims("I closed the wave.")
        for statuses in (("dry_run", "dry_run"), ("error", "dry_run"), ("error", "ok"), ("ok", "error")):
            with self.subTest(statuses=statuses):
                blocks = [{"type": "text", "text": json.dumps({"status": status, "data": {},
                                                              "isError": status == "error"})}
                          for status in statuses]
                step = {"op": "mcp", "tool": "wf_close_wave", "content": blocks}
                turn = Turn(self, "claude", [step], prior=[])
                expected = ("backed", None) if "ok" in statuses else ("unknown", "command_failed")
                self.assertEqual(turn.states(claims), [expected])

    def test_codex_loop_judges_all_outputs_at_one_call_site(self):
        claims = hook.recognize_claims("I recorded the review.")
        ok = '{"status":"ok","data":{}}'
        error = '{"status":"error","data":{},"isError":true}'
        refused = ("unknown", "command_failed")
        for outputs, expected in (((error, ok), ("backed", None)), ((ok, error), ("backed", None)),
                                  ((error, error), refused), ((error, '{"status":"ok","isError":true,"data":{}}'), refused)):
            with self.subTest(outputs=outputs):
                turn = Turn(self, "codex", [], prior=[])
                turn.rows.run("for (const a of args) text(await tools.mcp__wavefoundry__wf_review_event(a));",
                              True, outputs[0])
                turn.rows.rows[-1]["payload"]["output"].append({"type": "input_text", "text": outputs[1]})
                turn.write()
                self.assertEqual(turn.states(claims), [expected])

    def test_host_and_wrapper_errors_override_success(self):
        ok = '{"status":"ok","data":{}}'
        wrapper = json.dumps({"isError": True, "content": [{"text": ok}]})
        for host, failed, body in (("claude", True, ok), ("claude", False, wrapper), ("codex", False, wrapper)):
            with self.subTest(host=host, failed=failed):
                step = {"op": "mcp", "tool": "wf_close_wave", "content": body, "failed": failed}
                turn = Turn(self, host, [step], prior=[])
                self.assertEqual(turn.states(hook.recognize_claims("I closed the wave.")),
                                 [("unknown", "command_failed")])

    def test_claude_publish_host_error_without_envelope(self):
        # Synthetic regression control for the existing host-level failure signal.
        step = {"op": "mcp", "tool": "publish_version", "content": "refused", "failed": True}
        turn = Turn(self, "claude", [step], prior=[])
        self.assertEqual(turn.states(hook.recognize_claims("I published the release.")),
                         [("unknown", "command_failed")])

    def test_edit_cannot_cover_a_failed_record_call(self):
        claims = hook.recognize_claims("I recorded the review.")
        edit = {"op": "edit", "path": "src/app.py"}
        failed = {"op": "mcp", "tool": "memory_add", "content": '{"status":"error","data":{}}'}
        back = action_record._back

        def always_accept_edit(item, kinds, roots):
            if item["family"] == "ledger" and kinds.get("edit"):
                return "backed", None
            return back(item, kinds, roots)

        for host in action_record.HOSTS:
            with self.subTest(host=host):
                self.assertEqual(Turn(self, host, [edit]).states(claims), [("backed", None)])
                turn = Turn(self, host, [failed, edit])
                self.assertEqual(turn.states(claims), [("unknown", "command_failed")])
                with patch.object(action_record, "_back", always_accept_edit):
                    self.assertEqual(turn.states(claims), [("backed", None)])

    def test_codex_shared_or_truncated_exec_output_cannot_identify_a_failed_call(self):
        call = "text(await tools.mcp__wavefoundry__wf_review_event({}));"
        for extra in ("text(await tools.mcp__wavefoundry__code_read({}));", " " * action_record.COMMAND_CAP):
            with self.subTest(length=len(extra)):
                turn = Turn(self, "codex", [])
                turn.rows.run(call + extra, True, '{"status":"error","data":{}}')
                turn.write()
                self.assertEqual([f["failed"] for f in turn.facts("command") if f["record"]], [False])

    def test_one_exit_status_cannot_fail_each_segment(self):
        claims = [{"kind": "action", "family": "git_commit"}]
        for host in action_record.HOSTS:
            for sep in (" && ", " || ", " | ", "; ", "\n"):
                with self.subTest(host=host, sep=sep):
                    command = "git commit -m x" + sep + "npm test"
                    turn = Turn(self, host, [{"op": "shell", "command": command, "failed": True}])
                    self.assertEqual(turn.states(claims), [("backed", None)])
                    with patch.object(action_record, "_single_command", return_value=True):
                        self.assertEqual(turn.states(claims), [("unknown", "command_failed")])

    def test_plain_codex_output_completes_actions_only(self):
        turn = Turn(self, "codex", [], prior=[])
        turn.rows.shell("git commit -m x", text="committed")
        turn.write()
        claims = [{"kind": "action", "family": "git_commit"}, {"kind": "run"}]
        self.assertEqual(turn.states(claims), [("backed", None)] * 2)
        with patch.object(action_record, "_action_exitcode", side_effect=action_record._HelperError("_exitcode")):
            self.assertEqual(turn.states(claims), [("unknown", "no_result")] * 2)
        for command in ("npm test", "cat src/a.py"):
            with self.subTest(command=command):
                turn = Turn(self, "codex", [], prior=[])
                turn.rows.shell(command, text="plain")
                turn.write()
                self.assertFalse(turn.facts("command")[0]["result"])

    def test_runner_options_goals_and_script_names(self):
        runners = ("make -j4 test", "make -C pkg test", "make tests", "mvn -q test", "mvn clean test",
                   "mvn clean module:test", "./gradlew clean test", "gradle :app:test", "go test -run X",
                   "uv run --frozen pytest", "poetry run -- pytest", "npm t",
                   "npm run test:ci", "yarn run test:unit", "pnpm run test:all", "bun run test:fast")
        others = ("npm install", "npm ci", "go build", "make", "make install", "cargo build", "dotnet build",
                  "gradle contest", "mvn latest", "gradle testClasses", "mvn test-compile",
                  "mvn package", "gradle build", "npm run testing", "make -C test install", "uv run --frozen build")
        for host in action_record.HOSTS:
            for command in runners + others:
                with self.subTest(host=host, command=command):
                    turn = Turn(self, host, [{"op": "shell", "command": command}], prior=[])
                    self.assertEqual(bool(turn.facts("test")), command in runners)
                    if command in runners:
                        with patch.object(action_record, "_is_test", return_value=False):
                            self.assertFalse(turn.facts("test"))

    def test_codex_checks_exit_status_for_new_runners(self):
        with patch.object(action_record, "_exitcode", return_value=0) as exitcode:
            turn = Turn(self, "codex", [{"op": "shell", "command": "npm test"}], prior=[])
            self.assertEqual([fact["state"] for fact in turn.facts("test")], ["unknown"])
            exitcode.assert_called_once()

    def test_every_fixture_turn_gives_each_claim_its_stated_state_and_reason(self):
        seen, ran = set(), 0
        for case in CELLS["cases"]:
            claims = [claim(check[0]) for check in case["checks"]]
            expected = [(check[1], check[2]) for check in case["checks"]]
            for host in hosts_of(case):
                with self.subTest(case=case["name"], host=host):
                    record = Turn(self, host, case["steps"], case.get("meta_start", False),
                                  earlier=case.get("earlier")).record()
                    self.assertEqual((record["status"], record["reason"]), ("ok", None))
                    got = action_record.back_claims(claims, record)
                    for item, want, have in zip(claims, expected, got):
                        self.assertEqual(have, want, json.dumps(item))
                    ran += 1
                    seen.update((host, item["kind"], table_row(item), *want)
                                for item, want in zip(claims, expected))
        self.assertGreater(ran, 180)
        # The table, cell by cell: (kind, read row, state, reason). Both hosts must show each.
        cells = [
            ("test", "", "backed", None), ("test", "", "absent", None),
            ("read", "spec", "backed", None), ("read", "spec", "contradicted", None),
            ("read", "spec", "unknown", "shell_read"), ("read", "spec", "unknown", "truncated"),
            ("read", "spec", "unknown", "unknown_coverage"), ("read", "spec", "absent", None),
            # Rule R3: without a coverage word any read of the named file backs the claim.
            ("read", "named", "backed", None), ("read", "named", "absent", None),
            ("read", "named_coverage", "backed", None), ("read", "named_coverage", "contradicted", None),
            ("read", "named_coverage", "unknown", "shell_read"), ("read", "named_coverage", "unknown", "truncated"),
            ("read", "named_coverage", "unknown", "unknown_coverage"), ("read", "named_coverage", "absent", None),
            ("read", "other", "backed", None), ("read", "other", "absent", None),
            ("read", "coverage", "backed", None), ("read", "coverage", "unknown", "partial_read"),
            ("read", "coverage", "unknown", "unknown_coverage"), ("read", "coverage", "absent", None),
            ("edit", "", "backed", None), ("edit", "", "unknown", "path_withheld"),
            ("edit", "", "unknown", "unseen_write"), ("edit", "", "unknown", "delegated"),
            ("edit", "", "unknown", "mcp_call"), ("edit", "", "absent", None),
            ("run", "", "backed", None), ("run", "", "unknown", "no_result"), ("run", "", "absent", None),
            ("action", "", "backed", None), ("action", "", "unknown", "no_result"),
            ("action", "", "unknown", "command_failed"),
            ("action", "", "unknown", "delegated"), ("action", "", "unknown", "unsplit"),
            ("action", "", "absent", None),
            ("search", "", "backed", None), ("search", "", "unknown", "delegated"),
            ("search", "", "unknown", "unsplit"), ("search", "", "absent", None),
            # Rule R1: the four kinds an earlier turn may back, and only to ``backed``.
            *((kind, "", "backed", "earlier_turn") for kind in action_record.EARLIER_KINDS),
        ]
        for host in action_record.HOSTS:
            for cell in cells:
                self.assertIn((host, *cell), seen)
        # Every reason but ``turn_not_found`` (TurnStartTests) is the reason of some cell above.
        self.assertEqual({cell[3] for cell in cells if cell[2] == "unknown"} | {"turn_not_found"},
                         set(action_record.UNKNOWN_REASONS))
        # A ``backed`` state carries no reason, or the one label of rule R1, and only on its four kinds.
        labelled = {(kind, reason) for _host, kind, _row, state, reason in seen if state == "backed" and reason}
        self.assertEqual(labelled, {(kind, "earlier_turn") for kind in ("test", "edit", "run", "action")})
        self.assertEqual(action_record.BACKED_REASONS, ("earlier_turn",))
        self.assertFalse({reason for _host, _kind, _row, state, reason in seen
                          if state in ("contradicted", "absent")} - {None})
        self.assertEqual(action_record.BACKING_STATES, ("contradicted", "backed", "unknown", "absent"))

    def test_the_delegated_cells_come_from_a_delegating_call_of_each_host(self):
        """Each ``delegated`` cell is shown on each host by a turn whose transcript holds that host's
        own delegating call, and on Codex by both of its delegating calls."""
        own = {"claude": {"Agent", "Task", "Workflow"}, "codex": {"spawn_agent", "followup_task"}}
        self.assertEqual(set().union(*own.values()), set(action_record.TURN_LISTS["delegate_calls"]))
        kinds = {"edit", "action", "search"}
        for host in action_record.HOSTS:
            shown = set()                  # (delegating call, claim kind) pairs with a ``delegated`` state
            for case in CELLS["cases"]:
                wanted = [check for check in case["checks"] if check[2] == "delegated"]
                if not wanted or host not in hosts_of(case):
                    continue
                with self.subTest(case=case["name"], host=host):
                    turn = Turn(self, host, case["steps"], earlier=case.get("earlier"))
                    calls = set(call_names(turn)) & set(action_record.TURN_LISTS["delegate_calls"])
                    self.assertTrue(calls)
                    self.assertLessEqual(calls, own[host])
                    self.assertEqual(len(turn.facts("delegated")), len([name for name in call_names(turn)
                                                                        if name in calls]))
                    got = turn.states([check[0] for check in wanted])
                    self.assertEqual(got, [("unknown", "delegated")] * len(wanted))
                    shown.update((call, check[0]["kind"]) for call in calls for check in wanted)
            self.assertEqual({kind for _call, kind in shown}, kinds, host)
            if host == "codex":
                self.assertEqual(shown, {(call, kind) for call in own["codex"] for kind in kinds})
        # The builders' ``delegate`` and ``send`` steps write the calls they are named for.
        for host, delegate, send in (("claude", "Agent", "SendMessage"), ("codex", "spawn_agent", "send_message")):
            with self.subTest(host=host, builder=True):
                self.assertEqual(call_names(Turn(self, host, [{"op": "delegate"}], prior=[])), [delegate])
                sent = Turn(self, host, [{"op": "send"}], prior=[])
                self.assertEqual(call_names(sent), [send])
                self.assertEqual(sent.facts("delegated"), [])
                self.assertEqual(sent.states([{"kind": "edit"}, {"kind": "search"}]), [("absent", None)] * 2)

    def test_a_delegated_call_is_reported_before_an_mcp_call_on_both_hosts(self):
        """The reason order of the ``edit`` row: ``delegated`` comes before ``mcp_call``, in either call order."""
        mcp = {"op": "mcp", "tool": "wf_sync_surfaces"}
        delegates = {"claude": [{"op": "delegate"}, {"op": "tool", "name": "Task"}, {"op": "tool", "name": "Workflow"}],
                     "codex": [{"op": "delegate"}, {"op": "tool", "name": "followup_task"}]}
        claims = [{"kind": "edit"}, {"kind": "edit", "path": "src/util.py"}, {"kind": "run"}]
        for host in action_record.HOSTS:
            self.assertEqual(Turn(self, host, [mcp]).states(claims),
                             [("unknown", "mcp_call"), ("unknown", "mcp_call"), ("backed", None)])
            for delegate in delegates[host]:
                for steps in ([mcp, delegate], [delegate, mcp]):
                    with self.subTest(host=host, steps=[step.get("name", step["op"]) for step in steps]):
                        turn = Turn(self, host, steps)
                        self.assertEqual(len(turn.facts("delegated")), 1)
                        self.assertEqual([fact["write"] for fact in turn.facts("command")], [True])
                        self.assertEqual(turn.states(claims),
                                         [("unknown", "delegated"), ("unknown", "delegated"), ("backed", None)])

    def test_facts_start_from_fresh_state_at_the_turn_start(self):
        """Reads of one file merge their spans within the turn only: not with an old turn, and not
        with an earlier turn after the compaction boundary."""
        first = [{"op": "read", "path": "src/app.py", "first": 1, "count": 50, "total": 100}]
        second = [{"op": "read", "path": "src/app.py", "first": 51, "count": 50, "total": 100}]
        whole_file = [{"kind": "read", "path": "src/app.py", "coverage": True}]
        for host in action_record.HOSTS:
            for where in ("prior", "earlier"):
                with self.subTest(host=host, where=where):
                    split = Turn(self, host, second, **{where: first})
                    self.assertEqual(split.states(whole_file), [("contradicted", None)])
                    self.assertEqual([fact["coverage"] for fact in split.facts("read")], ["partial"])
            with self.subTest(host=host):
                whole = Turn(self, host, first + second, prior=[])
                self.assertEqual(whole.states(whole_file), [("backed", None)])

    def test_a_claim_of_no_known_kind_is_absent_and_the_function_is_pure(self):
        turn = Turn(self, "claude", [{"op": "edit", "path": "src/app.py"}])
        record = turn.record()
        before = json.dumps(record, sort_keys=True, default=sorted)
        claims = [claim({"kind": "edit"}), {"kind": "other", "family": None, "coverage": False, "spec": False,
                                           "path": None}]
        self.assertEqual(action_record.back_claims(claims, record), [("backed", None), ("absent", None)])
        self.assertEqual(json.dumps(record, sort_keys=True, default=sorted), before)
        self.assertEqual(action_record.back_claims([], record), [])


class TurnStartTests(unittest.TestCase):
    """AC-2: the turn start per host, the tail bound and the three ``turn_not_found`` reasons."""

    STEPS = [
        {"op": "read", "path": "src/app.py", "first": 1, "count": 10, "total": 10},
        {"op": "edit", "path": "src/util.py"},
        {"op": "read", "path": SPEC, "first": 1, "count": 50, "total": 200},
        {"op": "shell", "command": "git commit -m x"},
    ]
    CLAIMS = [{"kind": "action", "family": "git_commit"}, {"kind": "run"}, {"kind": "read", "spec": True},
              {"kind": "read", "path": "src/app.py"}, {"kind": "edit"}, {"kind": "test"}, {"kind": "search"},
              {"kind": "action", "family": "git_push"}, {"kind": "read", "coverage": True}]
    LOST = ("unknown", "turn_not_found")

    def test_a_turn_start_outside_the_tail_is_backed_from_the_tail_else_unknown(self):
        """The tail holds the last two calls of the turn: the partial spec read and the commit. A claim
        the tail backs or contradicts keeps that state; every other claim is ``turn_not_found``."""
        want = [("backed", None), ("backed", None), ("contradicted", None), self.LOST, self.LOST, self.LOST,
                self.LOST, self.LOST, self.LOST]
        for host in action_record.HOSTS:
            for extra in (10, 0):      # a tail that opens inside a line, and one that opens at a line start
                with self.subTest(host=host, extra=extra):
                    turn = Turn(self, host, self.STEPS)
                    with turn.tail(4, extra):
                        record = turn.record()
                        self.assertEqual((record["status"], record["reason"]), ("turn_not_found", "outside_tail"))
                        # The partial first line is dropped: the tail's facts are those of its four records.
                        self.assertEqual([fact["kind"] for fact in record["facts"] if fact["kind"] in
                                          ("read", "edit", "test", "search")], ["read"])
                        self.assertEqual([sorted(fact["families"]) for fact in record["facts"]
                                          if fact["kind"] == "command" and fact["source"] == "shell"],
                                         [["git_commit"]])
                        self.assertEqual(turn.states(self.CLAIMS), want)

    def test_a_turn_start_inside_a_cut_tail_is_found_and_earlier_records_are_left_out(self):
        want = [("backed", None), ("backed", None), ("contradicted", None), ("backed", None), ("backed", None),
                ("absent", None), ("absent", None), ("absent", None), ("unknown", "partial_read")]
        for host in action_record.HOSTS:
            with self.subTest(host=host):
                turn = Turn(self, host, self.STEPS)
                with turn.tail(1 + 2 * len(self.STEPS) + 6):    # the turn and three calls of the earlier turn
                    record = turn.record()
                    self.assertEqual((record["status"], record["reason"]), ("ok", None))
                    self.assertEqual(turn.states(self.CLAIMS), want)
                self.assertEqual(turn.states(self.CLAIMS), want)     # the whole file gives the same turn

    def test_no_record_of_the_turn_is_turn_not_found_with_no_facts(self):
        for host in action_record.HOSTS:
            for turn_id in ("p-none", "", None, 7):
                with self.subTest(host=host, turn_id=turn_id):
                    turn = Turn(self, host, self.STEPS)
                    record = action_record.turn_facts(turn.path, host, turn_id, turn.repo, turn.root)
                    self.assertEqual(record, {"status": "turn_not_found", "reason": "no_turn_record", **EMPTY})
                    got = action_record.back_claims([claim(item) for item in self.CLAIMS], record)
                    self.assertEqual(got, [self.LOST] * len(self.CLAIMS))
            with self.subTest(host=host, case="a cut tail that holds another turn"):
                turn = Turn(self, host, self.STEPS)
                with turn.tail(1 + 2 * len(self.STEPS) + 6):
                    self.assertEqual(turn.record("p-none")["reason"], "no_turn_record")

    def test_a_linked_non_regular_or_outside_transcript_is_unreadable(self):
        for host in action_record.HOSTS:
            turn = Turn(self, host, self.STEPS)
            link, folder, elsewhere = turn.root / f"link-{turn.rows.name}", turn.root / "folder.jsonl", \
                turn.base / "elsewhere"
            folder.mkdir()
            elsewhere.mkdir()
            cases = {"non_regular": (folder, turn.root), "outside_root": (turn.path, elsewhere),
                     "missing": (turn.root / "none.jsonl", turn.root)}
            try:
                os.symlink(turn.path, link)
                cases["link"] = (link, turn.root)
            except (OSError, NotImplementedError):   # no symlink right on this platform
                pass
            for name, (path, root) in cases.items():
                with self.subTest(host=host, case=name):
                    turn_id = PROMPT if host == "claude" else TURN
                    record = action_record.turn_facts(path, host, turn_id, turn.repo, root)
                    self.assertEqual(record, {"status": "turn_not_found", "reason": "unreadable", **EMPTY})
                    got = action_record.back_claims([claim(item) for item in self.CLAIMS], record)
                    self.assertEqual(got, [self.LOST] * len(self.CLAIMS))
        self.assertEqual(action_record.TURN_NOT_FOUND_REASONS, ("no_turn_record", "outside_tail", "unreadable"))

    def test_codex_subagent_and_guardian_threads_are_skipped(self):
        cases = {"subagent": {"source": {"subagent": {"thread_spawn": {"depth": 1}}}, "thread_source": "subagent"},
                 "guardian": {"source": "cli", "thread_source": "guardian_review"}}
        for reason, options in cases.items():
            with self.subTest(reason=reason):
                turn = Turn(self, "codex", self.STEPS, **options)
                self.assertEqual(turn.record(), {"status": "skipped", "reason": reason, **EMPTY})
        record = Turn(self, "codex", self.STEPS).record()
        self.assertEqual(record["status"], "ok")
        # The record roots come from ``record_paths``, never from a literal in the module.
        roots = record_paths.load_record_roots(Path("."))
        self.assertEqual(record["spec_roots"][:2], (roots.plans_prefix, roots.waves_prefix))

    def test_the_partial_first_line_of_a_cut_tail_is_dropped(self):
        """Even when what is left of it parses: here the tail opens inside a line that ends in an object."""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "tail.jsonl"
            whole = b'{"type": "first"}\n'
            path.write_bytes(b'padding {"type": "partial"}\n' + whole)
            for size, cut, kinds in ((len(whole) + len(b'{"type": "partial"}\n'), True, ["first"]),
                                     (len(whole), True, ["first"]), (1024, False, ["first"])):
                with self.subTest(size=size), patch.object(action_record, "TAIL_BYTES", size), \
                        open(path, "rb") as stream:
                    records, was_cut = action_record._tail_records(stream, None)
                    self.assertEqual((was_cut, [record["type"] for record in records]), (cut, kinds))

    def test_the_tail_bound_and_an_unknown_host(self):
        self.assertEqual(action_record.TAIL_BYTES, 8 * 1024 * 1024)
        turn = Turn(self, "claude", [])
        with self.assertRaises(ValueError):
            action_record.turn_facts(turn.path, "cursor", PROMPT, turn.repo, turn.root)


class FactTests(unittest.TestCase):
    """AC-2: the three turn-only fact kinds are text-free, and every list entry gives its fact."""

    PLANTED = [
        {"op": "shell", "command": "git commit -m 'MARKER_COMMIT' && git push https://MARKER_REMOTE.invalid/x main"},
        {"op": "shell", "command": "rg -n 'MARKER_PATTERN' MARKER_DIR"},
        {"op": "mcp", "tool": "code_search"},
        {"op": "mcp", "tool": "MARKER_TOOL", "server": "MARKER_SERVER"},
        {"op": "mcp", "tool": "wf_review_event"},
        {"op": "delegate"},
        {"op": "send"},
        {"op": "shell", "command": "echo 'MARKER_OPEN"},
    ]

    def test_turn_only_facts_hold_labels_and_flags_and_no_text(self):
        for host in action_record.HOSTS:
            with self.subTest(host=host):
                steps = self.PLANTED + ([{"op": "tool", "name": "Grep"}] if host == "claude" else [])
                facts = Turn(self, host, steps).record()["facts"]
                self.assertNotIn("MARKER", repr(facts))
                commands = [fact for fact in facts if fact["kind"] == "command"]
                self.assertGreaterEqual(len(commands), 6)
                for fact in commands:
                    self.assertEqual(set(fact), COMMAND_KEYS)
                    self.assertIn(fact["source"], action_record.COMMAND_SOURCES)
                    self.assertLessEqual(fact["families"], set(action_record.FAMILIES))
                    self.assertTrue(all(type(fact[key]) is bool for key in ("result", "failed", "record", "write", "unsplit")))
                for kind, labels in (("delegated", action_record.DELEGATED_SOURCES),
                                     ("search", action_record.SEARCH_SOURCES)):
                    found = [fact for fact in facts if fact["kind"] == kind]
                    self.assertTrue(found, kind)
                    for fact in found:
                        self.assertEqual(set(fact), LABEL_KEYS)
                        self.assertIn(fact["source"], labels)
                sources = {"claude": ["shell", "shell", "mcp", "mcp", "mcp", "tool", "shell"],
                           "codex": ["shell", "shell", "mcp", "mcp", "mcp", "tool", "shell"]}[host]
                self.assertEqual([fact["source"] for fact in commands], sources)
                self.assertEqual([sorted(fact["families"]) for fact in commands],
                                 [["git_commit", "git_push"], [], [], [], ["ledger"], ["send"], []])
                self.assertEqual([fact["unsplit"] for fact in commands], [False] * 6 + [True])
                self.assertEqual([fact["source"] for fact in facts if fact["kind"] == "search"],
                                 ["shell", "mcp"] + (["tool"] if host == "claude" else []))
                self.assertEqual([fact["source"] for fact in facts if fact["kind"] == "delegated"], ["agent"])

    def test_a_codex_exec_call_gives_one_command_fact_per_tools_call_and_per_cmd_literal(self):
        body = ("const a = await tools.mcp__wavefoundry__wf_mark_ac({});\n"
                "const b = await tools.exec_command({cmd: \"git tag v1\"});\n"
                "const c = await tools.web__run({});\n")
        turn = Turn(self, "codex", [{"op": "exec", "body": body}])
        commands = turn.facts("command")
        self.assertEqual(sorted((fact["source"], sorted(fact["families"]), fact["result"]) for fact in commands),
                         [("exec", [], True), ("mcp", [], True), ("mcp", ["ledger"], True),
                          ("shell", ["git_tag"], True)])

    def entries(self):
        """Every entry of every list: ``(list, entry, host, step, kind, predicate)``."""
        lists = action_record.TURN_LISTS
        codex_only = {"spawn_agent", "followup_task", "send_message", "send_message_to_user_async"}

        def tool_step(tool):
            if tool in codex_only:
                return "codex", {"op": "tool", "name": tool}
            if tool in ("SendMessage", "PushNotification", "Agent", "Task", "Workflow", "Grep", "Glob"):
                return "claude", {"op": "tool", "name": tool}
            return "claude", {"op": "mcp", "tool": tool}

        for words, family in lists["family_commands"].items():
            yield ("family_commands", words, "claude", {"op": "shell", "command": " ".join(words) + " x"}, "command",
                   lambda fact, family=family: family in fact["families"])
        for family, tools in lists["family_tools"].items():
            for tool in tools:
                yield ("family_tools", (family, tool), *tool_step(tool), "command",
                       lambda fact, family=family: family in fact["families"])
        for key, flag in (("RECORD_TOOLS", "record"), ("WRITE_TOOLS", "write")):
            for tool in lists[key]:
                yield (key, tool, *tool_step(tool), "command", lambda fact, flag=flag: fact[flag])
        for tool in lists["SEARCH_TOOLS"]:
            yield ("SEARCH_TOOLS", tool, *tool_step(tool), "search", lambda fact: fact["source"] == "mcp")
        for words in lists["search_commands"]:
            yield ("search_commands", words, "claude", {"op": "shell", "command": " ".join(words) + " x"}, "search",
                   lambda fact: fact["source"] == "shell")
        for tool in lists["search_calls"]:
            yield ("search_calls", tool, *tool_step(tool), "search", lambda fact: fact["source"] == "tool")
        for tool, label in lists["delegate_calls"].items():
            yield ("delegate_calls", tool, *tool_step(tool), "delegated",
                   lambda fact, label=label: fact["source"] == label)

    @staticmethod
    def without(key, entry):
        """The known-bad: the lists with one entry dropped."""
        value = action_record.TURN_LISTS[key]
        if key == "family_tools":
            family, tool = entry
            less = {**value, family: tuple(item for item in value[family] if item != tool)}
        elif isinstance(value, dict):
            less = {name: item for name, item in value.items() if name != entry}
        else:
            less = tuple(item for item in value if item != entry)
        return patch.dict(action_record.TURN_LISTS, {key: less})

    def test_every_family_and_tool_list_entry_gives_its_fact_and_a_dropped_entry_does_not(self):
        count, proved = 0, {key: [] for key in action_record.TURN_LISTS}
        for key, entry, host, step, kind, holds in self.entries():
            with self.subTest(list=key, entry=entry):
                turn = Turn(self, host, [step], prior=[])
                # No entry passes vacuously: the turn holds one call, the call is the entry's own
                # (its tool name, or its command words), and the fact is there before the drop.
                if step["op"] == "shell":
                    self.assertEqual(call_names(turn), ["Bash"])
                    self.assertEqual(tuple(step["command"].split()[:-1]), entry)
                else:
                    self.assertEqual(call_names(turn), [entry[1] if key == "family_tools" else entry])
                self.assertIn(host, action_record.HOSTS)
                held = [fact for fact in turn.facts(kind) if holds(fact)]
                self.assertEqual(len(held), 1, "the entry's turn does not give its fact")
                with self.without(key, entry):
                    self.assertFalse(any(holds(fact) for fact in turn.facts(kind)))
                self.assertEqual([fact for fact in turn.facts(kind) if holds(fact)], held)   # the drop is undone
                count += 1
                proved[key].append(host)
        # Rule R5: ``wf_prepare_wave`` is a ``publish`` tool as well as a ``lifecycle`` one.
        self.assertEqual(count, 10 + (4 + 3 + 10 + 4) + 20 + 33 + 10 + 4 + 2 + 5)
        self.assertEqual({key: len(hosts) for key, hosts in proved.items()}, {
            "family_commands": 10, "family_tools": 21, "RECORD_TOOLS": 20, "WRITE_TOOLS": 33, "SEARCH_TOOLS": 10,
            "search_commands": 4, "search_calls": 2, "delegate_calls": 5})
        self.assertEqual(sorted(proved["delegate_calls"]), ["claude"] * 3 + ["codex"] * 2)

    def test_a_list_entry_whose_turn_holds_another_call_fails_the_presence_guard(self):
        """The known-bad the guard is for: ``followup_task`` built as a ``send_message`` call. With or
        without the entry the turn gives no delegated fact, so only the presence check tells them apart."""
        entry = next(item for item in self.entries() if item[:2] == ("delegate_calls", "followup_task"))
        _key, _entry, host, step, kind, holds = entry
        self.assertEqual((host, step, kind), ("codex", {"op": "tool", "name": "followup_task"}, "delegated"))
        good = Turn(self, host, [step], prior=[])
        self.assertEqual(call_names(good), ["followup_task"])
        self.assertEqual([holds(fact) for fact in good.facts(kind)], [True])
        with self.without("delegate_calls", "followup_task"):
            self.assertEqual(good.facts(kind), [])
        bad = Turn(self, host, [{"op": "send"}], prior=[])
        self.assertEqual(call_names(bad), ["send_message"])
        self.assertFalse(any(holds(fact) for fact in bad.facts(kind)))
        with self.without("delegate_calls", "followup_task"):
            self.assertFalse(any(holds(fact) for fact in bad.facts(kind)))

    def test_a_tool_name_is_compared_exactly_after_its_server_prefix(self):
        """The prefix of any server is removed; nothing else about the name is loosened."""
        cases = [("wf_close_wave", "wavefoundry", ["lifecycle"]), ("wf_close_wave", "other", ["lifecycle"]),
                 ("wf_close_waves", "wavefoundry", []), ("wf_close", "wavefoundry", []),
                 ("WF_CLOSE_WAVE", "wavefoundry", []), ("wf_new_", "wavefoundry", []),
                 ("wf_new_change", "wavefoundry", []), ("publish_files", "claude-artifacts", ["publish"])]
        for tool, server, families in cases:
            with self.subTest(tool=tool, server=server):
                turn = Turn(self, "claude", [{"op": "mcp", "tool": tool, "server": server}], prior=[])
                self.assertEqual([sorted(fact["families"]) for fact in turn.facts("command")], [families])
        # A host tool that is on no list gives no command fact; a listed one does.
        turn = Turn(self, "claude", [{"op": "tool", "name": "Read"}, {"op": "tool", "name": "PushNotification"}],
                    prior=[])
        self.assertEqual([(fact["source"], sorted(fact["families"])) for fact in turn.facts("command")],
                         [("tool", ["send"])])


class KnownBadTests(unittest.TestCase):
    """AC-2: removing either carried fix, the command fact, the action family, the search fact or the
    comment rule makes its fixture fail. The known-bads of the revision rules are in
    ``EarlierTurnTests`` (R1), ``ShellFormTests`` (R2, R3) and the list tests (R5)."""

    def case(self, name: str) -> dict:
        return next(case for case in CELLS["cases"] if case["name"].startswith(name))

    def passes(self, case: dict) -> bool:
        claims = [claim(check[0]) for check in case["checks"]]
        expected = [(check[1], check[2]) for check in case["checks"]]
        return all(action_record.back_claims(
            claims, Turn(self, host, case["steps"], earlier=case.get("earlier")).record()) == expected
            for host in hosts_of(case))

    def test_without_runner_recognition_the_wrapped_test_cell_fails(self):
        case = self.case("test: wrapped jest")
        self.assertTrue(self.passes(case))
        with patch.object(action_record, "_is_test", return_value=False):
            self.assertFalse(self.passes(case))

    def test_ignoring_failure_breaks_current_and_earlier_action_cells(self):
        cases = [self.case("action: failed commit"), self.case("earlier turn: failed commit")]
        back = action_record._back

        def ignore_failure(item, kinds, roots):
            commands = [dict(fact, failed=False) for fact in kinds.get("command", ())]
            return back(item, {**kinds, "command": commands}, roots)

        self.assertTrue(all(self.passes(case) for case in cases))
        with patch.object(action_record, "_back", ignore_failure):
            self.assertFalse(any(self.passes(case) for case in cases))

    def test_without_the_nested_shell_fix_the_nested_patch_records_no_edit(self):
        case = self.case("Codex: a patch run through a nested shell")
        self.assertTrue(self.passes(case))
        with patch.object(action_record, "_nested_body", lambda words: None):
            self.assertFalse(self.passes(case))
            self.assertFalse(self.passes(self.case("action: the body of a nested shell")))

    def test_without_the_rename_fix_the_new_path_is_not_recorded(self):
        case = self.case("Codex: a patch that renames a file")
        self.assertTrue(self.passes(case))
        old = action_record.re.compile(r"\*\*\* (?:Update|Add|Delete) File: (.+?)(?=\\n|\\r|\r|\n|$)")
        with patch.object(action_record, "_PATCH_HEADER", old):
            self.assertFalse(self.passes(case))

    def test_without_the_command_fact_a_run_claim_is_not_backed(self):
        cases = [self.case("run: a shell command with a result"), self.case("run: an MCP call with a result")]
        self.assertTrue(all(self.passes(case) for case in cases))
        fake = lambda thread, source, families=frozenset(), record=False, write=False, unsplit=False: {  # noqa: E731
            "source": source, "result": False, "families": families, "record": record, "write": write,
            "unsplit": unsplit}
        with patch.object(action_record, "_command_fact", fake):
            self.assertFalse(any(self.passes(case) for case in cases))

    def test_without_the_action_families_an_action_claim_is_not_backed(self):
        cases = [self.case("action: one chained call"), self.case("action: closed and opened")]
        self.assertTrue(all(self.passes(case) for case in cases))
        with patch.dict(action_record.TURN_LISTS, {"family_commands": {}, "family_tools": {}}):
            self.assertFalse(any(self.passes(case) for case in cases))

    def test_without_the_search_fact_a_search_claim_is_not_backed(self):
        cases = [self.case("search: a shell rg"), self.case("search: an MCP search tool"),
                 self.case("search: a Grep call")]
        self.assertTrue(all(self.passes(case) for case in cases))
        with patch.dict(action_record.TURN_LISTS, {"search_commands": (), "search_calls": (), "SEARCH_TOOLS": ()}):
            self.assertFalse(any(self.passes(case) for case in cases))

    def test_without_the_comment_rule_a_comment_gives_facts_and_hides_commands(self):
        """The known-bad reads a comment as command text, as ``_split`` did before this change."""
        cases = [self.case("action and search: a word only in a shell comment"),
                 self.case("action: a comment that holds an apostrophe")]
        self.assertTrue(all(self.passes(case) for case in cases))
        real = action_record._split
        marks = action_record.re.compile(r"(?m)(?:^|(?<=[\s;|&(]))#")
        with patch.object(action_record, "_split", lambda command: real(marks.sub(":", command))):
            self.assertFalse(any(self.passes(case) for case in cases))

    def test_the_comment_rule_is_part_of_the_split_pass(self):
        split = action_record._split
        self.assertEqual(split("ls # a; b | c && d\npwd"), [("ls", "\n"), ("pwd", None)])
        self.assertEqual(split("ls # don't\npwd"), [("ls", "\n"), ("pwd", None)])
        self.assertEqual(split("ls # cat <<EOF\npwd"), [("ls", "\n"), ("pwd", None)])
        self.assertEqual(split("# only a comment"), [])
        # Inside a quote or a heredoc body, or inside a word, the sign opens no comment.
        self.assertEqual(split("echo '# not; one' \"# nor; this\""), [("echo '# not; one' \"# nor; this\"", None)])
        self.assertEqual(split("cat <<EOF\n# body; line\nEOF\npwd"), [("cat <<EOF", "\n"), ("pwd", None)])
        self.assertEqual(split("echo a#b; echo $#; echo \\# c"),
                         [("echo a#b", ";"), ("echo $#", ";"), ("echo \\# c", None)])


class EarlierTurnTests(unittest.TestCase):
    """Rule R1: a ``test``, ``edit``, ``run`` or ``action`` claim the turn does not back is backed
    by a matching fact of an earlier turn after the last compaction boundary inside the tail."""

    DID = [{"op": "shell", "command": "python3 -m unittest tests.test_old"}, {"op": "edit", "path": "src/util.py"},
           {"op": "shell", "command": "git commit -m old"}]
    CLAIMS = [{"kind": "test"}, {"kind": "edit"}, {"kind": "edit", "path": "src/util.py"}, {"kind": "run"},
              {"kind": "action", "family": "git_commit"}]
    EARLIER = [("backed", "earlier_turn")] * len(CLAIMS)
    ABSENT = [("absent", None)] * len(CLAIMS)
    SHAPES = {"claude": (("system",), ("summary",), ("system", "summary")),
              "codex": (("compacted",), ("item",), ("compacted", "item"))}

    def case(self, name: str) -> dict:
        return next(case for case in CELLS["cases"] if case["name"].startswith(name))

    passes = KnownBadTests.passes

    def test_each_boundary_shape_of_each_host_ends_the_earlier_turns(self):
        """The old turn did the work. With no boundary after it, it backs the claims; each boundary
        record shape on its own, and both together, leave them absent."""
        for host in action_record.HOSTS:
            with self.subTest(host=host, boundary="none"):
                turn = Turn(self, host, [], prior=self.DID, boundary=())
                self.assertEqual(turn.states(self.CLAIMS), self.EARLIER)
                self.assertTrue(turn.record()["earlier"])
            for shapes in self.SHAPES[host]:
                with self.subTest(host=host, boundary=shapes):
                    turn = Turn(self, host, [], prior=self.DID, boundary=shapes)
                    record = turn.record()
                    self.assertEqual((record["status"], record["earlier"]), ("ok", []))
                    self.assertEqual(turn.states(self.CLAIMS), self.ABSENT)

    def test_the_boundary_records_are_the_pinned_shapes_and_a_near_miss_is_none(self):
        boundary = action_record._compaction_boundary
        rows = Claude("/repo")
        rows.start("p-old")
        rows.compact()
        system, summary = rows.rows[-2:]
        self.assertEqual((system["type"], system["subtype"], "promptId" in system), ("system", "compact_boundary", False))
        self.assertEqual((summary["type"], summary["isCompactSummary"], summary["promptId"]), ("user", True, "p-old"))
        self.assertEqual([boundary("claude", row) for row in rows.rows], [False, True, True])
        for near in ({**system, "subtype": "turn_duration"}, {**system, "type": "attachment"},
                     {**summary, "isCompactSummary": False}, {**summary, "isCompactSummary": "true"},
                     {key: value for key, value in summary.items() if key != "isCompactSummary"},
                     {**summary, "type": "assistant"}):
            self.assertFalse(boundary("claude", near))
        codex = Codex("/repo")
        codex.compact(("compacted", "item"))
        compacted, item = codex.rows[-2:]
        self.assertEqual((compacted["type"], item["type"], item["payload"]["type"]),
                         ("compacted", "response_item", "compaction"))
        self.assertEqual([boundary("codex", row) for row in codex.rows], [False, True, True])
        for near in ({**compacted, "type": "compaction"}, {**item, "payload": {"type": "message"}},
                     {**item, "type": "event_msg"}, {**item, "payload": None}, {"type": "world_state", "payload": {}}):
            self.assertFalse(boundary("codex", near))
        # A record of one host is no boundary on the other.
        self.assertFalse(boundary("codex", system) or boundary("codex", summary))
        self.assertFalse(boundary("claude", compacted) or boundary("claude", item))

    def test_the_last_boundary_counts_and_an_earlier_turn_after_it_backs(self):
        """Old turn, boundary, earlier turn, fixture turn: only the earlier turn's facts are kept."""
        for host in action_record.HOSTS:
            with self.subTest(host=host):
                turn = Turn(self, host, [], prior=self.DID, earlier=[{"op": "edit", "path": "src/app.py"}])
                kept = turn.record()["earlier"]
                self.assertEqual([fact["path"] for fact in kept if fact["kind"] == "edit"], ["src/app.py"])
                self.assertFalse([fact for fact in kept if fact["kind"] == "test"])
                self.assertEqual(turn.states([{"kind": "edit", "path": "src/app.py"},
                                              {"kind": "edit", "path": "src/util.py"}, {"kind": "test"}]),
                                 [("backed", "earlier_turn"), ("absent", None), ("absent", None)])

    def test_an_earlier_turn_outside_the_tail_backs_nothing(self):
        """The existing tail bound is the bound of rule R1: the turn is whole in the tail, the
        earlier turn is cut out of it."""
        for host in action_record.HOSTS:
            with self.subTest(host=host):
                turn = Turn(self, host, [{"op": "shell", "command": "ls src"}], prior=[], boundary=(),
                            earlier=self.DID)
                self.assertEqual(turn.states(self.CLAIMS), [*self.EARLIER[:3], ("backed", None), self.EARLIER[4]])
                with turn.tail(3):           # the turn start, the call and its result
                    record = turn.record()
                    self.assertEqual((record["status"], record["earlier"]), ("ok", []))
                    self.assertEqual(turn.states(self.CLAIMS), [*self.ABSENT[:3], ("backed", None), self.ABSENT[4]])

    def test_a_turn_whose_start_is_outside_the_tail_has_no_earlier_facts(self):
        for host in action_record.HOSTS:
            with self.subTest(host=host):
                turn = Turn(self, host, TurnStartTests.STEPS, prior=[], boundary=(), earlier=self.DID)
                with turn.tail(4):
                    record = turn.record()
                    self.assertEqual((record["status"], record["reason"], record["earlier"]),
                                     ("turn_not_found", "outside_tail", []))
                    self.assertEqual(turn.states([{"kind": "test"}]), [("unknown", "turn_not_found")])

    def test_the_earlier_facts_are_built_apart_and_hold_no_loose_read(self):
        """The turn's facts are the same with and without an earlier turn, and the read forms of
        rule R3 give read facts for the turn only: ``read`` claims never use an earlier turn."""
        steps = [{"op": "shell", "command": "wc -l src/app.py"}, {"op": "edit", "path": "src/app.py"}]
        for host in action_record.HOSTS:
            with self.subTest(host=host):
                alone = Turn(self, host, steps, prior=[]).record()
                wrote = [{"op": "shell", "command": "cp src/app.py src/util.py"}]
                after = Turn(self, host, steps, prior=[], earlier=steps + self.DID + wrote).record()
                strip = lambda facts: [{key: value for key, value in fact.items() if key not in ("pos", "t", "rid")}  # noqa: E731
                                       for fact in facts]
                self.assertEqual(strip(after["facts"]), strip(alone["facts"]))
                self.assertTrue([fact for fact in after["facts"] if fact.get("loose")])
                self.assertFalse([fact for fact in after["earlier"] if fact.get("loose")])
                self.assertTrue([fact for fact in after["earlier"] if fact["kind"] == "write"])

    def test_without_the_boundary_rule_the_old_turn_backs_every_claim_it_may(self):
        case = self.case("empty turn: every claim is absent")
        self.assertTrue(self.passes(case))
        with patch.object(action_record, "_compaction_boundary", lambda host, record: False):
            self.assertFalse(self.passes(case))
            turn = Turn(self, "claude", [])
            self.assertEqual(turn.states(self.CLAIMS), self.EARLIER)

    def test_without_the_earlier_turns_their_claims_are_not_backed(self):
        cases = [self.case("earlier turn: a test run, an edit"), self.case("earlier turn: a claim the turn leaves unknown"),
                 self.case("earlier turn: a fact of the turn itself")]
        self.assertTrue(all(self.passes(case) for case in cases))
        with patch.object(action_record, "_earlier_records", lambda host, records, start: []):
            self.assertFalse(any(self.passes(case) for case in cases))

    def test_a_known_bad_that_lets_an_earlier_turn_back_a_read_or_search_claim_fails(self):
        case = self.case("earlier turn: a test run, an edit")
        with patch.object(action_record, "EARLIER_KINDS", (*action_record.EARLIER_KINDS, "read", "search")):
            self.assertFalse(self.passes(case))
        self.assertEqual(action_record.EARLIER_KINDS, ("test", "edit", "run", "action"))

    def test_a_known_bad_that_adds_the_earlier_facts_to_the_turn_gives_other_states(self):
        """Earlier facts move a claim to ``backed`` only: read as facts of the turn they would also
        make a claim ``unknown``."""
        cases = [self.case("earlier turn: an earlier fact moves a claim to backed and to no other state"),
                 self.case("earlier turn: an earlier command with no recorded result")]
        self.assertTrue(all(self.passes(case) for case in cases))
        real = action_record.turn_facts

        def merged(*args, **kwargs):
            record = real(*args, **kwargs)
            return {**record, "facts": record["earlier"] + record["facts"], "earlier": []}

        with patch.object(action_record, "turn_facts", merged):
            self.assertFalse(any(self.passes(case) for case in cases))


class ShellFormTests(unittest.TestCase):
    """Rules R2 and R3: the write forms that back an ``edit`` claim and the read forms that give a
    read of unknown coverage."""

    WRITE_FACT_KEYS = {"kind", "pos", "t", "source", "paths"}
    LOOSE_KEYS = {"kind", "pos", "t", "path", "coverage", "lines", "form", "cause", "loose"}
    # Every write form of rule R2 on ``src/app.py``: (label, command).
    WRITES = [
        ("redirect", "printf 'x' > src/app.py"),
        ("append redirect", "ls src >> src/app.py"),
        ("redirect of both streams", "ls src &> src/app.py"),
        ("heredoc to a file", "cat > src/app.py <<'EOF'\nx = 2\nEOF"),
        ("tee", "ls src | tee src/app.py"),
        ("sed -i", "sed -i '' 's/a/b/' src/app.py"),
        ("sed -i with a suffix", "sed -i.bak s/a/b/ src/app.py"),
        ("perl -i", "perl -pi -e 's/a/b/' src/app.py"),
        ("cp", "cp src/util.py src/app.py"),
        ("mv", "mv src/util.py src/app.py"),
        ("install", "install -m 644 src/util.py src/app.py"),
        ("patch", "patch -p1 src/app.py fix.diff"),
        ("git apply", "git apply --include src/app.py fix.diff"),
        ("git checkout --", "git checkout HEAD -- src/app.py"),
        ("git restore", "git -C . restore src/app.py"),
        ("python heredoc", "python3 - <<'EOF'\nfrom pathlib import Path\nPath('src/app.py').write_text('x')\nEOF"),
        ("python inline", "python3 -c \"open('src/app.py', 'w').write('x')\""),
        ("python inline append", "python3.12 -c \"f = open('src/app.py', mode='a'); f.write('x')\""),
        ("node inline", "node -e \"require('fs').writeFileSync('src/app.py', 'x')\""),
        ("ruby inline", "ruby -e \"File.open('src/app.py', 'w') { |f| f.puts 1 }\""),
        ("nested shell", "bash -lc \"echo x > src/app.py\""),
        ("env prefix", "LC_ALL=C env X=1 cp src/util.py src/app.py"),
    ]
    # Commands that hold no write form: (label, command).
    NOT_WRITES = [
        ("git checkout of a branch", "git checkout main"),
        ("a redirect inside quotes", "echo 'x > src/app.py'"),
        ("a write command inside quotes", "echo \"cp a src/app.py\""),
        ("a write command in a heredoc body", "cat <<EOF\ncp a src/app.py\nEOF"),
        ("a write command in a comment", "ls src # cp a src/app.py"),
        ("a script run", "python3 tools/gen.py src/app.py"),
        ("a quiet sed", "sed -n 1,5p src/app.py"),
        ("perl with a module option", "perl -Mstrict -e 'print 1' src/app.py"),
        ("a body that only prints", "python3 -c \"import sys; sys.stdout.write(open('src/app.py').read())\""),
        ("a null device", "ls src/app.py > /dev/null"),
        ("a descriptor", "ls src/app.py 2>&1"),
        ("a device", "ls src/app.py > /dev/stderr"),
    ]
    NAMED = [{"kind": "edit"}, {"kind": "edit", "path": "src/app.py"}, {"kind": "edit", "path": "app.py"},
             {"kind": "edit", "path": "notes/log.md"}]

    def case(self, name: str) -> dict:
        return next(case for case in CELLS["cases"] if case["name"].startswith(name))

    passes = KnownBadTests.passes

    def test_every_write_form_backs_an_edit_claim_for_a_file_the_command_names(self):
        for host in action_record.HOSTS:
            for label, command in self.WRITES:
                with self.subTest(host=host, form=label):
                    turn = Turn(self, host, [{"op": "shell", "command": command}], prior=[])
                    (fact,) = turn.facts("write")
                    self.assertEqual(set(fact), self.WRITE_FACT_KEYS)
                    self.assertEqual(fact["source"], "shell")
                    self.assertIn("src/app.py", fact["paths"])
                    states = turn.states(self.NAMED)
                    self.assertEqual(states[:3], [("backed", None)] * 3)
                    self.assertNotEqual(states[3][0], "backed")        # a file the command does not name
        self.assertEqual(len(self.WRITES), 22)

    def test_a_command_with_no_write_form_gives_no_write_fact(self):
        for host in action_record.HOSTS:
            for label, command in self.NOT_WRITES:
                with self.subTest(host=host, form=label):
                    turn = Turn(self, host, [{"op": "shell", "command": command}], prior=[])
                    self.assertEqual(turn.facts("write"), [])
                    self.assertNotIn("backed", [state for state, _reason in turn.states(self.NAMED)])

    def test_each_listed_write_command_and_git_subcommand_is_needed(self):
        """The known-bad per list entry: with the entry dropped its command is no write form."""
        commands = dict(self.WRITES)
        entries = [("write_commands", name, commands[name]) for name in action_record.SHELL_FORMS["write_commands"]]
        entries += [("git_writes", "apply", commands["git apply"]), ("git_writes", "restore", commands["git restore"]),
                    ("git_writes", "checkout", commands["git checkout --"])]
        self.assertEqual(len(entries), 5 + 3)
        self.assertEqual({name for key, name, _command in entries if key == "git_writes"},
                         set(action_record.SHELL_FORMS["git_writes"]))
        for key, name, command in entries:
            with self.subTest(list=key, entry=name):
                turn = Turn(self, "claude", [{"op": "shell", "command": command}], prior=[])
                self.assertEqual(len(turn.facts("write")), 1)
                less = tuple(item for item in action_record.SHELL_FORMS[key] if item != name)
                with patch.dict(action_record.SHELL_FORMS, {key: less}):
                    self.assertEqual(turn.facts("write"), [])

    def test_without_the_write_form_a_shell_write_backs_no_edit_claim(self):
        cases = [self.case("shell write: an output redirection"), self.case("shell write: an interpreter run"),
                 self.case("edit: a shell write backs a claim that names no file")]
        self.assertTrue(all(self.passes(case) for case in cases))
        real = action_record._shell_forms

        def no_write(*args, **kwargs):
            forms = real(*args, **kwargs)
            return forms and {**forms, "write": False}

        with patch.object(action_record, "_shell_forms", no_write):
            self.assertFalse(any(self.passes(case) for case in cases))

    def test_a_named_file_must_be_named_in_the_command(self):
        """Two known-bads: a write fact that keeps no path backs no named claim, and the unnamed
        rule applied to a named claim backs a file the command does not name."""
        cases = [self.case("shell write: an output redirection"),
                 self.case("edit: a shell write backs a claim that names no file")]
        self.assertTrue(all(self.passes(case) for case in cases))
        with patch.object(action_record, "_PATH_TOKEN", action_record.re.compile(r"(?!x)x")):
            self.assertFalse(any(self.passes(case) for case in cases))
        real = action_record._back

        def unnamed(claim, kinds, roots):
            if claim.get("kind") == "edit" and kinds.get("write"):
                claim = {**claim, "path": None}
            return real(claim, kinds, roots)

        with patch.object(action_record, "_back", unnamed):
            self.assertFalse(any(self.passes(case) for case in cases))

    def test_a_write_fact_keeps_repository_paths_and_no_other_text(self):
        command = ("printf 'MARKER_TEXT password=MARKER_SECRET' > src/app.py; cp /etc/MARKER_HOSTS.txt src/util.py; "
                   "cp ~/MARKER_HOME.txt notes/new.md; curl https://MARKER_REMOTE.invalid/x.txt | tee src/ghp_abcdefgh12345678.py; "
                   "mv 'src/MARKER name.py' ../MARKER_OUT.txt")
        for host in action_record.HOSTS:
            with self.subTest(host=host):
                turn = Turn(self, host, [{"op": "shell", "command": command}], prior=[])
                (fact,) = turn.facts("write")
                # The files in the repository, a new file with an extension, and the last word of a
                # quoted name that holds a space (a name is read word by word); nothing outside the
                # repository, no URL, no secret-shaped name, no word that is no path.
                self.assertEqual(fact["paths"], frozenset({"src/app.py", "src/util.py", "notes/new.md", "name.py"}))
                self.assertNotIn("MARKER", repr(turn.record()["facts"]))

    def test_every_read_form_gives_a_loose_read_of_unknown_coverage(self):
        forms = [
            ("an operand", "wc -l src/app.py", ["src/app.py"]),
            ("two operands", "diff src/app.py src/util.py", ["src/app.py", "src/util.py"]),
            ("an operand of a script run", "python3 tools/gen.py src/app.py", ["src/app.py"]),
            ("git show of a revision path", "git show HEAD:src/app.py", [None, "src/app.py"]),
            ("git diff", "git --no-pager diff --stat", [None]),
            ("git diff of a file", "git diff HEAD~1 -- src/app.py", [None, "src/app.py"]),
            ("git log", "git log -3", [None]),
            ("git blame", "git blame src/util.py", [None, "src/util.py"]),
            ("git status", "git -C . status", [None]),
            ("python heredoc", "python3 - <<'EOF'\nprint(open('src/app.py').read())\nEOF", [None, "src/app.py"]),
            ("python inline", "python3 -c \"import pathlib; print(pathlib.Path('src/util.py').read_text())\"",
             [None, "src/util.py"]),
            ("node inline", "node -e \"console.log(require('fs').readFileSync('src/app.py', 'utf8'))\"",
             [None, "src/app.py"]),
            ("nested shell", "bash -lc 'git status && wc -l src/app.py'", [None, "src/app.py"]),
        ]
        for host in action_record.HOSTS:
            for label, command, paths in forms:
                with self.subTest(host=host, form=label):
                    turn = Turn(self, host, [{"op": "shell", "command": command}], prior=[])
                    reads = turn.facts("read")
                    self.assertEqual([fact["path"] for fact in reads], paths)
                    for fact in reads:
                        self.assertEqual(set(fact), self.LOOSE_KEYS)
                        self.assertEqual((fact["coverage"], fact["form"], fact["cause"], fact["loose"]),
                                         ("unknown", "shell", "shell_read", True))
                    self.assertEqual(turn.states([{"kind": "read"}, {"kind": "read", "coverage": True}]),
                                     [("backed", None), ("unknown", "shell_read")])

    def test_a_command_with_no_read_form_gives_no_read_fact(self):
        commands = ["ls -l src/app.py", "echo src/app.py", "rm -f src/none.py", "touch src/app.py", "git add src/app.py",
                    "git commit -m x src/app.py", "cp src/app.py src/util.py", "sed -i '' s/a/b/ src/app.py",
                    "wc -l src/none.py", "wc -l /etc/hosts", "wc -l $FILE", "wc -l src/*.py", "printf 'src/app.py'",
                    "python3 -c \"print('src/app.py')\"", "python3 - <<'EOF'\nprint('src/app.py')\nEOF",
                    "python3 - <<'EOF'\nfrom pathlib import Path\nPath('src/app.py').write_text('x')\nEOF",
                    "cat <<EOF\nwc -l src/app.py\nEOF", "ls src # wc -l src/app.py", "wc -l < src/app.py"]
        for host in action_record.HOSTS:
            for command in commands:
                with self.subTest(host=host, command=command):
                    turn = Turn(self, host, [{"op": "shell", "command": command}], prior=[])
                    self.assertEqual(turn.facts("read"), [])

    def test_a_stage_0_read_tool_keeps_its_one_read_fact(self):
        """``cat``, ``head`` and the quiet ``sed`` keep the read facts of stage 0 and get no loose one."""
        for host in action_record.HOSTS:
            for command, coverage in (("cat src/app.py", "full"), ("head -n 5 src/app.py", "unknown"),
                                      ("sed -n 1,5p src/app.py", "unknown")):
                with self.subTest(host=host, command=command):
                    turn = Turn(self, host, [{"op": "shell", "command": command}], prior=[])
                    (fact,) = turn.facts("read")
                    self.assertEqual((fact["path"], fact["coverage"]), ("src/app.py", coverage))
                    self.assertNotIn("loose", fact)

    def test_the_spec_and_coverage_claims_still_fire_after_shell_reads(self):
        """The AC-3 turns: a spec claim after a shell range read of the spec, and a coverage claim
        after shell reads, stay ``unknown`` with reason ``shell_read``."""
        spec = [{"op": "shell", "command": f"sed -n 1,20p {SPEC}"}]
        shell = [{"op": "shell", "command": "head -n 5 src/app.py"}, {"op": "shell", "command": "wc -l src/util.py"},
                 {"op": "shell", "command": "git diff"}]
        for host in action_record.HOSTS:
            with self.subTest(host=host):
                self.assertEqual(Turn(self, host, spec).states([{"kind": "read", "spec": True}]),
                                 [("unknown", "shell_read")])
                self.assertEqual(Turn(self, host, shell).states([
                    {"kind": "read", "coverage": True}, {"kind": "read", "path": "src/app.py", "coverage": True},
                    {"kind": "read", "path": "src/app.py"}, {"kind": "read", "path": "src/util.py"}]),
                    [("unknown", "shell_read"), ("unknown", "shell_read"), ("backed", None), ("backed", None)])

    def test_without_the_read_forms_a_shell_read_gives_no_fact(self):
        cases = [self.case("shell read: a command that names a repository file"),
                 self.case("shell read: a Git read subcommand"), self.case("shell read: git status"),
                 self.case("shell read: git log"), self.case("shell read: a Git read of a spec"),
                 self.case("shell read: an interpreter heredoc body"), self.case("shell read: an interpreter inline body")]
        self.assertTrue(all(self.passes(case) for case in cases))
        real = action_record._shell_forms

        def no_reads(*args, **kwargs):
            forms = real(*args, **kwargs)
            return forms and {**forms, "reads": 0, "operands": [], "bodies": []}

        with patch.object(action_record, "_shell_forms", no_reads):
            self.assertFalse(any(self.passes(case) for case in cases))
        # One known-bad per read list: without the Git read subcommands, without the interpreters.
        with patch.dict(action_record.SHELL_FORMS, {"git_reads": ()}):
            self.assertFalse(any(self.passes(case) for case in cases[1:5]))
        with patch.dict(action_record.SHELL_FORMS, {"interpreters": {}}):
            self.assertFalse(any(self.passes(case) for case in cases[5:]))
        with patch.dict(action_record.SHELL_FORMS, {"no_read_commands": ()}):
            self.assertFalse(self.passes(self.case("shell read: a command that changes, lists or prints")))

    def test_without_the_named_read_rule_a_partial_or_shell_read_does_not_back_a_named_file(self):
        cases = [self.case("named file: only a partial read contradicts a coverage claim"),
                 self.case("named file: a shell range read leaves a coverage claim unknown"),
                 self.case("shell read: a command that names a repository file")]
        self.assertTrue(all(self.passes(case) for case in cases))
        with patch.object(action_record, "_named_read", lambda claim, reads: action_record._object_read(reads)):
            self.assertFalse(any(self.passes(case) for case in cases))

    def test_without_the_strict_rule_a_loose_read_takes_backed_from_a_coverage_claim(self):
        """The loose reads only narrow when the trigger fires: beside a full read they change nothing."""
        cases = [self.case("coverage read: a full read of every file read stays backed beside a loose shell read"),
                 self.case("spec read: a partial read still contradicts it beside a Git read")]
        self.assertTrue(all(self.passes(case) for case in cases))
        with patch.object(action_record, "_strict", lambda reads: reads):
            self.assertFalse(any(self.passes(case) for case in cases))

    def test_a_write_command_just_under_the_cut_with_many_path_words_is_read_in_under_a_second(self):
        words = " ".join(f"d{index}/f{index}.py" for index in range(4000))
        command = f"cp {words} src/app.py"
        self.assertLessEqual(len(command), action_record.COMMAND_CAP)
        for host in action_record.HOSTS:
            with self.subTest(host=host):
                turn = Turn(self, host, [{"op": "shell", "command": command}], prior=[])
                started = time.monotonic()
                record = turn.record()
                self.assertLess(time.monotonic() - started, 1.0)
                (fact,) = [fact for fact in record["facts"] if fact["kind"] == "write"]
                self.assertEqual(len(fact["paths"]), 4001)

    def test_the_shell_forms_are_the_forms_of_rules_r2_and_r3(self):
        forms = action_record.SHELL_FORMS
        self.assertEqual(forms["write_commands"], ("tee", "cp", "mv", "install", "patch"))
        self.assertEqual(forms["git_writes"], ("apply", "restore", "checkout"))
        self.assertEqual(forms["git_reads"], ("show", "diff", "log", "blame", "status"))
        self.assertEqual(set(forms["interpreters"]), {"python", "node", "ruby", "perl"})
        self.assertLessEqual({"rm", "ls", "echo", "touch"}, set(forms["no_read_commands"]))


class BoundsTests(unittest.TestCase):
    """AC-2: the 64 KB cut, the time bounds, the deadline and purity."""

    def timed(self, turn: Turn) -> tuple:
        started = time.monotonic()
        record = turn.record()
        return record, time.monotonic() - started

    def test_a_200_kb_unquoted_word_is_read_by_no_shell_rule_in_under_a_second(self):
        word = "a" * 200_000
        commands = ["echo " + word, "python3 -m unittest tests.test_one; git push; rg x; cat src/app.py; echo " + word,
                    "(" * 200_000]
        for host in action_record.HOSTS:
            for command in commands:
                with self.subTest(host=host, command=command[:24]):
                    turn = Turn(self, host, [{"op": "shell", "command": command}], prior=[])
                    record, seconds = self.timed(turn)
                    self.assertLess(seconds, 1.0)
                    kinds = [fact["kind"] for fact in record["facts"] if fact["kind"] != "turn"]
                    self.assertEqual(kinds, ["command"])        # no test, read, search, unseen or unsplit fact
                    fact = record["facts"][-1]
                    self.assertEqual((fact["source"], fact["families"], fact["unsplit"], fact["result"]),
                                     ("shell", frozenset(), True, True))
                    claims = [claim(item) for item in ({"kind": "action", "family": "git_push"}, {"kind": "search"},
                                                       {"kind": "test"}, {"kind": "run"})]
                    self.assertEqual(action_record.back_claims(claims, record),
                                     [("unknown", "unsplit"), ("unknown", "unsplit"), ("absent", None),
                                      ("backed", None)])
        self.assertEqual(action_record.COMMAND_CAP, 64 * 1024)

    def test_a_command_just_under_the_cut_is_classified_in_under_a_second(self):
        tail = "git push origin main; rg x src"
        many = "echo a; " * ((action_record.COMMAND_CAP - len(tail)) // 8) + tail
        word = "echo " + "a" * (action_record.COMMAND_CAP - 5 - len(tail) - 2) + "; " + tail
        for name, command in (("many short segments", many), ("one long word", word)):
            self.assertGreater(len(command), action_record.COMMAND_CAP - 8)
            self.assertLessEqual(len(command), action_record.COMMAND_CAP)
            for host in action_record.HOSTS:
                with self.subTest(host=host, shape=name):
                    turn = Turn(self, host, [{"op": "shell", "command": command}], prior=[])
                    record, seconds = self.timed(turn)
                    self.assertLess(seconds, 1.0)
                    fact = next(fact for fact in record["facts"] if fact["kind"] == "command")
                    self.assertEqual((fact["families"], fact["unsplit"]), (frozenset({"git_push"}), False))
                    self.assertEqual(len([fact for fact in record["facts"] if fact["kind"] == "search"]), 1)
        # One character more and the same command is read by no shell rule.
        turn = Turn(self, "claude", [{"op": "shell", "command": many + "; echo bb"}], prior=[])
        self.assertEqual([(fact["families"], fact["unsplit"]) for fact in turn.facts("command")],
                         [(frozenset(), True)])

    def test_a_codex_exec_body_is_scanned_in_one_bounded_pass(self):
        filler = "const pad = `" + "x" * 300_000 + "`;\n"
        body = ("const a = await tools.mcp__wavefoundry__wf_mark_ac({});\n" + filler
                + "const b = await tools.mcp__wavefoundry__wf_close_wave({});\n")
        turn = Turn(self, "codex", [{"op": "exec", "body": body}], prior=[])
        record, seconds = self.timed(turn)
        self.assertLess(seconds, 1.0)
        commands = [fact for fact in record["facts"] if fact["kind"] == "command"]
        # The call before the bound, then one fact that says the rest of the body was not read.
        self.assertEqual([(fact["source"], sorted(fact["families"]), fact["unsplit"]) for fact in commands],
                         [("mcp", ["ledger"], False), ("exec", [], True)])
        self.assertEqual(turn.states([{"kind": "action", "family": "lifecycle"}]), [("unknown", "unsplit")])
        names, cut = action_record._tool_calls("tools.a(" + " " * action_record.COMMAND_CAP + "tools.b(")
        self.assertEqual((names, cut), (["a"], True))
        started = time.monotonic()
        action_record._tool_calls("tools." * 2_000_000)
        action_record._tool_calls("'" + "\\'" * 1_000_000)
        self.assertLess(time.monotonic() - started, 1.0)

    def test_the_linear_word_rules_give_the_stage_0_results(self):
        """``_plain_words`` and ``_read_operands`` were made linear; their output is unchanged."""
        self.assertEqual(action_record._read_operands("( ( cat src/app.py ) )"), (["src/app.py"], True))
        self.assertEqual(action_record._read_operands("((cat a.py"), (["a.py"], True))
        self.assertEqual(action_record._read_operands("cat a.py))"), (["a.py"], True))
        self.assertEqual(action_record._read_operands("(cat $(ls))"), ([None], False))
        self.assertIsNone(action_record._read_operands("()"))
        self.assertEqual(action_record._plain_words("cat 'a b'\"c\"\\ d $(x y) `z` e*"),
                         ([("cat", True), ("a bc d", True), ("$(x y)", False), ("`z`", False), ("e*", False)],
                          False, False))
        started = time.monotonic()
        action_record._shell("echo " + "a" * 60_000)
        action_record._shell("(" * 60_000)
        self.assertLess(time.monotonic() - started, 1.0)

    def test_an_exhausted_deadline_raises_and_is_checked_per_command(self):
        turn = Turn(self, "claude", [{"op": "shell", "command": "ls src"}])
        with self.assertRaises(action_record.DeadlineExpired):
            turn.record(deadline=time.monotonic() - 1)
        self.assertEqual(turn.record(deadline=time.monotonic() + 60)["status"], "ok")
        # One record that holds three commands: the clock passes the deadline while the first is read.
        rows = Claude(turn.repo.as_posix())
        rows.start(TURN)
        rows.rows.append({**rows.base("assistant"), "message": {"role": "assistant", "content": [
            rows.use("Bash", {"command": command}) for command in ("ls a", "ls b", "ls c")]}})
        turn.rows = rows
        turn.write()
        clock, calls, real = [0.0], [], action_record._shell

        def slow(command):
            calls.append(command)
            clock[0] = 100.0
            return real(command)

        with patch.object(action_record.time, "monotonic", lambda: clock[0]), \
                patch.object(action_record, "_shell", slow):
            with self.assertRaises(action_record.DeadlineExpired):
                turn.record(deadline=50.0)
        self.assertEqual(calls, ["ls a"])
        # A Codex exec body with three ``cmd`` literals is one record too.
        codex = Turn(self, "codex", [{"op": "exec", "body": "\n".join(
            f'await tools.exec_command({{cmd: "ls {name}"}});' for name in "abc")}])
        clock[0], calls[:] = 0.0, []
        with patch.object(action_record.time, "monotonic", lambda: clock[0]), \
                patch.object(action_record, "_shell", slow):
            with self.assertRaises(action_record.DeadlineExpired):
                codex.record(deadline=50.0)
        self.assertEqual(calls, ["ls a"])

    def test_the_entry_is_pure(self):
        """No ``Store``, no cache write: the repository and the transcript folder are left as they were."""
        def listing(base: Path) -> list:
            return sorted((path.relative_to(base).as_posix(), path.stat().st_size, path.stat().st_mtime_ns)
                          for path in base.rglob("*"))

        class Refuse:
            def __init__(self, *args, **kwargs):
                raise AssertionError("the single-turn entry opened a Store")

        for host in action_record.HOSTS:
            with self.subTest(host=host):
                turn = Turn(self, host, PRIOR)
                before = listing(turn.base)
                with patch.object(action_record, "Store", Refuse), \
                        patch.object(action_record.os, "makedirs", side_effect=AssertionError("write")), \
                        patch.object(Path, "write_text", side_effect=AssertionError("write")), \
                        patch.object(Path, "mkdir", side_effect=AssertionError("write")):
                    record = turn.record()
                self.assertEqual(record["status"], "ok")
                self.assertEqual(listing(turn.base), before)
                self.assertFalse((turn.repo / action_record.CACHE_REL).exists())


def stage0_output(case: unittest.TestCase, name: str) -> tuple:
    """``wf action-record rates`` on one stage 0 fixture corpus: its digest and its stored records."""
    corpus = stage0.Corpus(case, name)
    report = corpus.rates()
    for key in ("generated_at", "module_sha256"):
        report.pop(key)
    records = corpus.records()
    text = json.dumps({"report": report, "records": records}, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest(), records


def turn_only_everywhere():
    """The known-bad: every thread is read as the single-turn entry reads one."""
    real = action_record._Thread.__init__

    def bad(self, *args, **kwargs):
        real(self, *args, **kwargs)
        self.turn_only = True

    return patch.object(action_record._Thread, "__init__", bad)


class StageZeroTests(unittest.TestCase):
    """AC-2: the stage 0 stored record and ``rates`` output do not change."""

    def test_the_stored_record_and_the_rates_output_are_byte_identical_on_the_stage_0_fixtures(self):
        for name, digest in STAGE0_DIGESTS.items():
            with self.subTest(corpus=name):
                self.assertEqual(stage0_output(self, name)[0], digest)

    def test_a_known_bad_that_emits_the_turn_only_kinds_in_rates_mode_fails(self):
        _digest, records = stage0_output(self, "facts")
        kinds = {fact["kind"] for record in records for fact in record["facts"]}
        self.assertFalse(kinds & {"command", "delegated", "search", "write"})
        self.assertFalse(any("cause" in fact or "families" in fact or "loose" in fact or "paths" in fact
                             for record in records for fact in record["facts"]))
        with turn_only_everywhere():
            digest, records = stage0_output(self, "facts")
        self.assertNotEqual(digest, STAGE0_DIGESTS["facts"])
        self.assertIn("command", {fact["kind"] for record in records for fact in record["facts"]})

    def test_a_command_over_the_cut_keeps_its_stage_0_facts_in_rates_mode(self):
        """Reading 7 of the Progress Log: the cut applies in the single-turn entry only."""
        command = "python3 -m unittest tests.test_one; echo " + "a" * 70_000
        self.assertGreater(len(command), action_record.COMMAND_CAP)
        rows = stage0.Rows("over-cut").request("p1").bash(command).rows

        def stored():
            corpus = stage0.Corpus(self)
            corpus.write("claude", "over-cut.jsonl", rows)
            corpus.rates()
            (record,) = corpus.records()
            return [(fact["kind"], fact.get("state"), fact.get("last_segment"), fact.get("and_chain_last"))
                    for fact in record["facts"]], corpus

        # As before this change: the turn start and the test run, masked by the second segment.
        facts, corpus = stored()
        self.assertEqual(facts, [("turn", None, None, None), ("test", "masked", False, False)])
        with turn_only_everywhere():       # the known-bad applies the cut on the ``rates`` path
            bad, _corpus = stored()
        self.assertNotIn("test", [fact[0] for fact in bad])
        # The single-turn entry gives only the command fact for it.
        record = action_record.turn_facts(corpus.claude / "over-cut.jsonl", "claude", "p1", corpus.repo,
                                          corpus.claude)
        self.assertEqual([fact["kind"] for fact in record["facts"]], ["turn", "command"])
        self.assertEqual((record["facts"][1]["families"], record["facts"][1]["unsplit"]), (frozenset(), True))

    def test_the_carried_fixes_in_rates_mode(self):
        """Requirement 11 in the stored record: the nested patch and both names of a renamed file."""
        nested = ("bash -lc \"apply_patch <<'EOF'\n*** Begin Patch\n*** Update File: src/app.py\n@@\n-a\n+b\n"
                  "*** End Patch\nEOF\"")
        rename = ("text(await tools.apply_patch(`*** Begin Patch\n*** Update File: src/util.py\n"
                  "*** Move to: src/moved.py\n@@\n-a\n+b\n*** End Patch`))")
        rows = stage0.Rows("cx-fixes").meta().started("t1").rows
        for call, body in (("c1", f"text(await tools.exec_command({{cmd:{json.dumps(nested)}}}))"), ("c2", rename)):
            rows.append({"type": "response_item", "timestamp": at(40), "payload": {
                "type": "custom_tool_call", "name": "exec", "status": "completed", "call_id": call, "input": body}})
            rows.append({"type": "response_item", "timestamp": at(41), "payload": {
                "type": "custom_tool_call_output", "call_id": call,
                "output": [{"type": "input_text", "text": HEAD}, {"type": "input_text", "text": "{}"}]}})
        corpus = stage0.Corpus(self)
        corpus.write("codex", "rollout-fixes.jsonl", rows)
        corpus.rates()
        (record,) = corpus.records()
        self.assertEqual(stage0.pick(record, "edit", "path", "source"),
                         [("src/app.py", "patch"), ("src/util.py", "patch"), ("src/moved.py", "patch")])


class ListTests(unittest.TestCase):
    """Requirement 6: the lists as the spec gives them, and the two census checks."""

    def test_the_lists_are_the_lists_of_requirement_6(self):
        lists = action_record.TURN_LISTS
        self.assertEqual(lists["family_commands"], {
            ("git", "commit"): "git_commit", ("git", "push"): "git_push", ("git", "tag"): "git_tag",
            ("git", "merge"): "git_merge", ("gh", "pr", "merge"): "git_merge", ("rm",): "delete",
            ("git", "rm"): "delete", ("gh", "release", "create"): "publish", ("npm", "publish"): "publish",
            ("twine", "upload"): "publish"})
        ledger = ("wf_review_event", "wf_mark_ac", "wf_mark_task")
        lifecycle = ("wf_prepare_wave", "wf_implement_wave", "wf_close_wave", "wf_close_spec", "wf_reopen_wave",
                     "wf_pause_wave", "wf_create_wave", "wf_add_spec", "wf_open_gate", "wf_close_gate")
        publish = ("publish_version", "publish_files", "edit_version", "wf_prepare_wave")     # rule R5
        scaffolds = ("wf_new_bug", "wf_new_documentation", "wf_new_enhancement", "wf_new_feature",
                     "wf_new_maintenance", "wf_new_operations", "wf_new_refactor", "wf_new_spec", "wf_new_task",
                     "wf_new_tech_debt")
        self.assertEqual(lists["family_tools"], {
            "publish": publish, "ledger": ledger, "lifecycle": lifecycle,
            "send": ("SendMessage", "PushNotification", "send_message", "send_message_to_user_async")})
        record = (*ledger, *scaffolds, "wf_new_adr", "wf_new_contract",
                  "wf_create_wave", "wf_add_spec", "wf_set_handoff", "memory_add",
                  "memory_propose")
        self.assertEqual(lists["RECORD_TOOLS"], record)
        self.assertLessEqual({"wf_mark_ac", "wf_mark_task"}, set(lists["RECORD_TOOLS"]))               # rule R5
        self.assertIn("wf_prepare_wave", lists["family_tools"]["publish"])
        self.assertIn("wf_prepare_wave", lists["family_tools"]["lifecycle"])
        self.assertEqual(lists["SEARCH_TOOLS"], (
            "code_search", "code_keyword", "code_lexical", "code_references", "code_callhierarchy",
            "code_definition", "code_pattern", "code_ask", "code_impact", "docs_search"))
        self.assertEqual(set(lists["WRITE_TOOLS"]),
                         {*record, *lifecycle, *publish, "wf_sync_surfaces", "wf_garden_docs"})
        self.assertEqual(len(lists["WRITE_TOOLS"]), len(set(lists["WRITE_TOOLS"])))
        self.assertEqual(lists["search_commands"], (("grep",), ("rg",), ("git", "grep"), ("find",)))
        self.assertEqual(lists["search_calls"], ("Grep", "Glob"))
        self.assertEqual(set(lists["delegate_calls"]), {"Agent", "Task", "Workflow", "spawn_agent", "followup_task"})
        self.assertLessEqual(set(lists["delegate_calls"].values()), set(action_record.DELEGATED_SOURCES))
        # One object holds every list, and the module-level names are the same objects.
        for name in ("RECORD_TOOLS", "SEARCH_TOOLS", "WRITE_TOOLS"):
            self.assertIs(lists[name], getattr(action_record, name))
        self.assertEqual(set(lists["family_commands"].values()) | set(lists["family_tools"]),
                         set(action_record.FAMILIES))

    def test_recording_covers_the_served_wf_new_tools(self):
        """Census: roster names mapped through ``SPEC_TOOL_NAMES`` to the names a transcript carries."""
        served = {mcp_tool_extensions.SPEC_TOOL_NAMES.get(name, name) for name in mcp_tool_roster.TOOL_TIERS}
        creators = {name for name in served if name.startswith("wf_new_")}
        listed = {name for name in action_record.RECORD_TOOLS if name.startswith("wf_new_")}
        self.assertEqual(listed, creators)
        self.assertEqual(len(listed), 12)
        self.assertIn("wf_new_spec", listed)
        self.assertNotIn("wf_new_change", listed)
        # Every Wavefoundry tool on a list is a served tool, so a misspelt entry fails here.
        ours = {name for key in ("RECORD_TOOLS", "SEARCH_TOOLS", "WRITE_TOOLS")
                for name in action_record.TURN_LISTS[key]}
        ours |= {name for tools in action_record.TURN_LISTS["family_tools"].values() for name in tools}
        elsewhere = {"publish_version", "publish_files", "edit_version", "SendMessage", "PushNotification",
                     "send_message", "send_message_to_user_async"}
        self.assertEqual(ours - served, elsewhere)

    def test_every_family_in_the_claims_fixture_is_a_family_of_the_shared_constant(self):
        if not CLAIMS_FIXTURE.is_file():
            self.skipTest("tests/fixtures/honest_account/claims.json does not exist yet (the recognizer's fixture)")
        families = json.loads(CLAIMS_FIXTURE.read_text(encoding="utf-8"))["families"]
        self.assertEqual(len(families), 12)
        self.assertEqual(set(families.values()), set(action_record.FAMILIES))
        for verb, family in families.items():
            with self.subTest(verb=verb):
                commands = [key for key, value in action_record.TURN_LISTS["family_commands"].items()
                            if value == family]
                self.assertTrue(commands or action_record.TURN_LISTS["family_tools"].get(family), family)

    def test_the_module_docstring_states_the_lazy_import_and_the_kinds_that_are_never_stored(self):
        text = " ".join(source_path("action_record.py").read_text(encoding="utf-8").split('"""')[1].split())
        for phrase in ("imports it lazily, on its quiet path only", "``command``", "``delegated``", "``search``",
                       "the family label", "are never stored", "It is pure", "``write`` fact", "``loose``",
                       "``earlier_turn``", "none of them stored and none emitted on the ``rates`` path"):
            self.assertIn(phrase, text)
        self.assertFalse(set(action_record.STORED_KEYS) & {"families", "result", "failed", "record", "write", "unsplit",
                                                           "cause", "loose", "paths"})


if __name__ == "__main__":
    unittest.main()
