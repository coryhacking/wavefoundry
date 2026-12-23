"""Offline action record and base rates (spec 25m8p, checked agent work stage 0).

``wf action-record rates`` reads the local Claude Code transcripts and Codex
rollouts of one repository, builds one ordered action record per thread
(reads, edits, test runs, wave status, turn starts) and prints an aggregate
report: the base rates, their Wilson intervals and the reading of the four
stop-rule cells.

No MCP tool and no server handler runs this module, and it has no top-level
import of a hook. The honest-account Stop hook imports it lazily, on its quiet
path only, for the single-turn entry below; nothing else in a hook names it.
The module reads transcripts only when it is invoked. It stores no command
text, no file content, no request or answer text, no path outside the
repository and no session id; the report holds counts only.

``turn_facts`` is the single-turn entry (spec 25sxh, stage 1): it reads at most
the last 8 MiB of one transcript, finds the start of one turn and returns that
turn's facts in memory. It is pure: it opens no ``Store`` and writes no cache.
It applies the stage 0 fact rules through the same functions, and it alone adds
three text-free fact kinds: ``command`` (a source label, whether a result was
recorded, whether it failed, and the set of action families found in the call), ``delegated`` (a
source label) and ``search`` (a source label). These three kinds, the family
label and the cause label of an unknown read are never stored: the ``rates``
path does not emit them, so its stored record and report are unchanged. No
tool name, pattern, query or command text is kept on a fact. ``back_claims``
gives each recognized claim one backing state from those facts. The turn-only
``close_receipt`` fact holds the framework test total or None for an attempt
without usable proof. It is never stored or counted as a test execution.

The revision of spec 25sxh (rules R1 to R3 and R5 of its Progress Log) adds
three things to the single-turn entry, none of them stored and none emitted on
the ``rates`` path. A shell command with a write form gives a ``write`` fact
that holds the repository paths its text names, kept by the rule of an edit
path, and backs an ``edit`` claim. A shell command that names a repository
file as an operand, a Git read subcommand or an interpreter body that opens a
file for reading gives ``read`` facts of unknown coverage with the ``loose``
label; any read of a named file backs a ``read`` claim that names it without a
coverage word. ``turn_facts`` also returns ``earlier``: the facts of the
earlier turns in the tail after the last compaction boundary, from which
``back_claims`` may move a ``test``, ``edit``, ``run`` or ``action`` claim to
``backed`` with the label ``earlier_turn``, and to no other state.

The record helpers live in this module and are called by name through
``_call``, which turns anything they raise into ``_HelperError``: ``_is_request``
and ``_result_text`` for Claude records; ``_operation``, ``_safe_command``,
``_exitcode`` and ``_message`` for Codex records. ``_claude_exit`` is the Claude
exit-status rule.

``TURN_LISTS`` is the one constant that holds every action family and tool
list; the hook and the replay read the same object.

``wf action-record trigger-replay`` (spec 25sxh, requirement 8) scores each
turn with a final message in the window as the Stop hook would: it calls
``turn_facts`` on the transcript cut at the turn's last record and imports the
hook's recognizer and decision function lazily, inside ``replay``. Its report
holds counts, labels and intervals only. On request it writes a hand-check
sample, one sentence per sampled turn, into a wave work folder with owner-only
mode; a sentence that looks like a secret, an address, a URL or an absolute
path is dropped.

macOS is the only platform this was run on. Windows, Linux and WSL2 are
unverified: the no-follow and non-blocking open flags and the owner-only
modes are applied only where the platform has them.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import random
import re
import shlex
import stat
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import record_paths

LINE_CAP = 8 * 1024 * 1024
META_CAP = 256 * 1024
STORE_CAP_BYTES = 64 * 1024 * 1024
STORE_MAX_AGE_SECONDS = 7 * 24 * 60 * 60
CACHE_REL = Path(".wavefoundry") / "cache" / "action-record"
RECORD_PREFIX = "record-"
Z = 1.96
UNIT_FLOOR = 30
CELL_FLOOR = 35
ROOM_BOUND = 0.10
PARSE_WARN = 0.80
WITHHELD = "<withheld>"
OVERLONG = object()

HOSTS = ("claude", "codex")
ROLES = ("main", "subagent")
RESULT_STATES = ("trusted", "masked", "not_finished", "unknown")
COVERAGE_STATES = ("full", "partial", "unknown")
# Only these keys of a fact reach the stored record (requirement 12).
STORED_KEYS = ("kind", "pos", "ts", "path", "coverage", "lines", "form", "code", "source", "state",
               "target", "and_chain_last", "last_segment", "files", "open", "reason")

# Host record types that carry no request, tool call or tool result. They are
# counted as ignored and stay out of the parse share; any other type that the
# module does not read is an unknown record.
CLAUDE_BOOKKEEPING = frozenset({
    "agent-name", "ai-title", "api-request", "api-request-blob", "api-request-route", "api-request-shape",
    "atis-latch", "attachment", "cost-state", "custom-title", "data-flow-incomplete", "data-flow-records",
    "derived-from", "file-history-delta", "file-history-snapshot", "last-prompt", "mode", "permission-mode",
    "queue-operation", "relocated", "session-owner", "summary", "system", "tools-used",
})
CLAUDE_ITEM_TYPES = frozenset({"text", "thinking", "redacted_thinking", "tool_use", "tool_result", "image",
                               "document", "server_tool_use", "web_search_tool_result"})
CODEX_BOOKKEEPING = frozenset({
    "compacted", "inter_agent_communication_metadata", "token_usage_record", "turn_context", "world_state",
})
CODEX_ITEM_BOOKKEEPING = frozenset({
    "additional_tools", "agent_message", "compaction", "configuration_update", "reasoning",
})
CODEX_CALLS = frozenset({"custom_tool_call", "function_call"})
CODEX_OUTPUTS = frozenset({"custom_tool_call_output", "function_call_output"})
EDIT_TOOLS = frozenset({"Edit", "Write", "MultiEdit", "NotebookEdit"})
OPEN_STATUSES = frozenset({"active", "implementing"})
NOT_OPEN_STATUSES = frozenset({"planned", "ready", "readied", "ready_for_council_review", "paused", "closed",
                               "complete", "completed"})

_EXIT_CODE = re.compile(r"Exit code (\d{1,3})\b")
_ASSIGN = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=.*", re.S)
_PYTHON = re.compile(r"python(?:3(?:\.\d+)?)?\Z")
_TEST_MENTION = re.compile(r"(?<![\w.])(?:pytest|unittest|run_tests\.py)\b")
_WRITE_SHAPED = re.compile(
    r"(?<![0-9&<>])>>?(?![&>])\s*(?!/dev/null)\S|\btee\b|\bsed\s+(?:-[A-Za-z]*i|--in-place)|\bperl\s+-[A-Za-z]*i|"
    r"(?:^|[\s;&|(])(?:mv|cp|rm|touch|truncate|patch)\s|\bgit\s+(?:apply|checkout|restore|reset|stash|mv|rm)\b")
_HEREDOC = re.compile(r"<<-?\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1")
# ``Move to`` is the new path of a renamed file: the patch edits both names.
_PATCH_HEADER = re.compile(r"\*\*\* (?:(?:Update|Add|Delete) File|Move to): (.+?)(?=\\n|\\r|\r|\n|$)")
_JS_STRING = r'"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\'|`(?:[^`\\]|\\.)*`'
_CMD_LITERAL = re.compile(r"\bcmd[\"']?\s*:\s*(" + _JS_STRING + ")", re.S)
_CODE_READ_CALL = re.compile(r"code_read[\"']?\s*[(,]")
_GET_SPEC_CALL = re.compile(r"(?:wf_get_spec|wf_get_change|get_spec|get_change)[\"']?\s*[(,]")
_PATH_TOKEN = re.compile(r"[A-Za-z0-9_.~:/\\@+-]+")
_VERSION = re.compile(r"[0-9][0-9A-Za-z.+-]{0,31}\Z")
_MODEL = re.compile(r"[A-Za-z0-9._:\[\]-]{1,64}\Z")
_POINTER = ("exceeds maximum allowed tokens", "<persisted-output>")
_CLAUDE_TRUNCATED = re.compile(r"\[\d+ (?:characters|lines) truncated\]")
_CODEX_TRUNCATED = "Warning: truncated output"
_READ_TOOLS = frozenset({"cat", "head", "tail", "nl", "less", "more", "bat"})
# Record helpers and their constants (spec 25vw3): the secret-shaped projection,
# the accepted target shape, the native Codex exit line and the one-call Codex
# exec wrapper. ``_CODEX_JS_STRING`` is the double-quoted form only; ``_JS_STRING``
# above also takes single quotes and backticks.
_SECRET = re.compile(
    r"(?i)password|passwd|credential|private[-_ ]?key|api[-_ ]?key|access[-_ ]?token|"
    r"authorization\s*:|bearer\s|secret\s*[:=]|"
    # A token prefix counts after anything but a letter or digit (so ``KEY_sk-``
    # and ``test_ghp_`` match while ``task-`` and ``risk-`` do not), and after
    # escaped whitespace, percent-encoded bytes and terminal control sequences.
    r"(?:(?<![A-Za-z0-9])|(?<=\\[nrt])|%[0-9a-f]{2}|(?:\x1b|\\x1b|\\u001b)\[[0-?]*[ -/]*[@-~])"
    r"(?:sk-|github_pat_|gh[pousr]_|AKIA)[\w-]{8,}"
)
_IDENTIFIER = re.compile(r"[A-Za-z0-9_./-]{1,160}\Z")
_NATIVE_EXIT = re.compile(r"\A(?:Chunk ID: [\w-]+\n)?Wall time: [\d.]+ seconds\nProcess exited with code (\d+)\b")
_CODEX_JS_STRING = r'"(?:[^"\\]|\\.)*"'
_CODEX_JS_CALL = re.compile(
    r"\s*(?:text|console\.log)\(\s*await\s+tools\.exec_command\(\s*\{\s*"
    r'(?:cmd|"cmd")\s*:\s*(' + _CODEX_JS_STRING + r")\s*\}\s*\)\s*\)\s*;?\s*\Z"
)
# Options of the read tools that take the next word as their value.
_READ_VALUE_OPTIONS = {
    "head": ("-n", "-c", "--lines", "--bytes"),
    "tail": ("-n", "-c", "--lines", "--bytes"),
    "nl": ("-b", "-d", "-f", "-h", "-i", "-l", "-n", "-s", "-v", "-w"),
    "less": ("-b", "-h", "-j", "-k", "-o", "-O", "-p", "-P", "-t", "-T", "-x", "-y", "-z"),
    "more": ("-n", "--lines", "-P"),
    "bat": ("-r", "--line-range", "-l", "--language", "-H", "--highlight-line", "--theme", "--style", "--color",
            "--paging", "--wrap", "--tabs", "--terminal-width", "--map-syntax", "--file-name", "--decorations"),
    "sed": ("-e", "-f", "--expression", "--file", "-l", "--line-length"),
}
_SED_SCRIPT_OPTIONS = frozenset({"-e", "-f", "--expression", "--file"})
_SED_WRITE_OPTION = re.compile(r"-[A-Za-z]*i|--in-place")
# A shell read operand that may name a file: the request-token characters, and a space inside quotes.
_SHELL_PATH = re.compile(r"[A-Za-z0-9_.~:/\\@+-](?:[A-Za-z0-9_.~:/\\@+ -]*[A-Za-z0-9_.~:/\\@+-])?")
_REDIRECTS = ("<<<", "<<-", "<<", "<>", "<&", "<", ">>", ">&", ">|", ">")
_PATCH_FAILED = ("Script failed", "apply_patch verification failed")

# ── the single-turn entry: bounds, labels and lists (spec 25sxh, requirement 6) ──
TAIL_BYTES = 8 * 1024 * 1024
COMMAND_CAP = 64 * 1024      # characters; a longer command, or exec body, is not classified
NEST_LIMIT = 3               # ``bash -c`` bodies inside ``bash -c`` bodies
BACKING_STATES = ("contradicted", "backed", "unknown", "absent")
UNKNOWN_REASONS = ("shell_read", "truncated", "path_withheld", "unseen_write", "delegated", "mcp_call",
                   "no_result", "command_failed", "partial_read", "unknown_coverage", "unsplit", "turn_not_found")
TURN_NOT_FOUND_REASONS = ("no_turn_record", "outside_tail", "unreadable")
COMMAND_SOURCES = ("shell", "mcp", "tool", "exec")
SEARCH_SOURCES = ("tool", "mcp", "shell")
DELEGATED_SOURCES = ("agent", "workflow")
FAMILIES = ("git_commit", "git_push", "git_tag", "git_merge", "delete", "publish", "ledger", "lifecycle", "send")

_LEDGER_TOOLS = ("wf_review_event", "wf_mark_ac", "wf_mark_task")
_LIFECYCLE_TOOLS = ("wf_prepare_wave", "wf_implement_wave", "wf_close_wave", "wf_close_spec", "wf_reopen_wave",
                    "wf_pause_wave", "wf_create_wave", "wf_add_spec", "wf_open_gate", "wf_close_gate")
# ``wf_prepare_wave`` is on both lists: a ready call also publishes the readiness receipt.
_PUBLISH_TOOLS = ("publish_version", "publish_files", "edit_version", "wf_prepare_wave")
_SEND_TOOLS = ("SendMessage", "PushNotification", "send_message", "send_message_to_user_async")
# The served names of the spec scaffolds; a census test compares them with the tool roster.
_SCAFFOLD_TOOLS = ("wf_new_bug", "wf_new_documentation", "wf_new_enhancement", "wf_new_feature",
                   "wf_new_maintenance", "wf_new_operations", "wf_new_refactor", "wf_new_spec", "wf_new_task",
                   "wf_new_tech_debt")
RECORD_TOOLS = (*_LEDGER_TOOLS, *_SCAFFOLD_TOOLS, "wf_new_adr", "wf_new_contract",
                "wf_create_wave", "wf_add_spec", "wf_set_handoff", "memory_add",
                "memory_propose")
SEARCH_TOOLS = ("code_search", "code_keyword", "code_lexical", "code_references", "code_callhierarchy",
                "code_definition", "code_pattern", "code_ask", "code_impact", "docs_search")
WRITE_TOOLS = tuple(dict.fromkeys((*RECORD_TOOLS, *_LIFECYCLE_TOOLS, *_PUBLISH_TOOLS, "wf_sync_surfaces",
                                   "wf_garden_docs")))
# Every family and tool list, in one object that the hook and the replay share. A tool name is
# compared exactly after its server prefix is removed, and no tool name is kept on a fact. The
# lists are read at each call, so a test that drops an entry sees the fact go.
TURN_LISTS = {
    # The words at a command start (the base name of the command, Git global options skipped).
    "family_commands": {
        ("git", "commit"): "git_commit", ("git", "push"): "git_push", ("git", "tag"): "git_tag",
        ("git", "merge"): "git_merge", ("gh", "pr", "merge"): "git_merge",
        ("rm",): "delete", ("git", "rm"): "delete",
        ("gh", "release", "create"): "publish", ("npm", "publish"): "publish", ("twine", "upload"): "publish",
    },
    "family_tools": {"publish": _PUBLISH_TOOLS, "ledger": _LEDGER_TOOLS, "lifecycle": _LIFECYCLE_TOOLS,
                     "send": _SEND_TOOLS},
    "search_commands": (("grep",), ("rg",), ("git", "grep"), ("find",)),
    "search_calls": ("Grep", "Glob"),
    "delegate_calls": {"Agent": "agent", "Task": "agent", "Workflow": "workflow", "spawn_agent": "agent",
                       "followup_task": "agent"},
    "RECORD_TOOLS": RECORD_TOOLS,
    "SEARCH_TOOLS": SEARCH_TOOLS,
    "WRITE_TOOLS": WRITE_TOOLS,
}
# The shell forms of the single-turn entry (spec 25sxh, revision rules R2 and R3), read at each
# call. A write form backs an ``edit`` claim; a read form gives a read fact of unknown coverage.
SHELL_FORMS = {
    # Command words at a command start that write the files they name.
    "write_commands": ("tee", "cp", "mv", "install", "patch"),
    # Git subcommands that write the working tree; ``checkout`` only with a ``--`` word.
    "git_writes": ("apply", "restore", "checkout"),
    # Git subcommands that show content or state.
    "git_reads": ("show", "diff", "log", "blame", "status"),
    # The interpreters whose inline or heredoc body is read, with the options that take an inline body.
    "interpreters": {"python": ("-c",), "node": ("-e", "--eval", "-p", "--print"), "ruby": ("-e",),
                     "perl": ("-e", "-E")},
    # Commands whose file operands are named to be changed, listed or printed as text, never read.
    "no_read_commands": ("rm", "touch", "mkdir", "rmdir", "chmod", "chown", "ln", "ls", "cd", "echo", "printf",
                         "test", "[", "[[", "stat"),
}
EARLIER_KINDS = ("test", "edit", "run", "action")   # the claims an earlier turn may back (rule R1)
BACKED_REASONS = ("earlier_turn",)                  # the one label a ``backed`` state may carry
_PERL_IN_PLACE = re.compile(r"-(?![MmI])[A-Za-z0]*i")
_OPEN_MODE = r"[\"'][rwaxbt+]{0,3}[wax+][rwaxbt+]{0,3}[\"']"
_OPEN_WRITE = re.compile(
    r"\bopen\([^\n]{1,200}?,\s{0,8}(?:mode\s{0,4}=\s{0,4})?(?:" + _OPEN_MODE + r"|[\"']>>?[\"'])"
    r"|\.open\(\s{0,8}(?:mode\s{0,4}=\s{0,4})?" + _OPEN_MODE)
_BODY_WRITE = re.compile(
    r"write_text\(|write_bytes\(|(?<!stdout)(?<!stderr)\.write\(|\.writelines\(|writeFile(?:Sync)?\("
    r"|appendFile(?:Sync)?\(|createWriteStream\(|shutil\.(?:copy\w{0,8}|move)\(|os\.(?:rename|replace)\(")
_BODY_READ = re.compile(
    r"read_text\(|read_bytes\(|\.read\(|\.readlines?\(|readFile(?:Sync)?\(|File\.(?:read|readlines|foreach)\("
    r"|json\.load\(|fileinput\.")
_ANY_OPEN = re.compile(r"\bopen\(")
_GIT_VALUE_OPTIONS = frozenset({"-C", "-c", "--git-dir", "--work-tree"})
_NESTED_SHELLS = frozenset({"bash", "sh", "zsh"})
_TOOL_CALL = re.compile(r"tools\.([A-Za-z_$][A-Za-z0-9_$]{0,255})\s{0,8}\(")
# The shape of a command the single-turn entry did not classify.
_NO_SHAPE = {"unsplit": False, "tests": [], "reads": [], "write": False, "mention": False, "count": 0}


class DeadlineExpired(Exception):
    """The single-turn entry ran past its deadline; the caller asks no question."""


class _HelperError(Exception):
    """A shared helper raised on this record (requirement 3.2)."""


def _call(name, *args):
    """Call one record helper of this module by name."""
    try:
        return globals()[name](*args)
    except Exception as exc:  # the helpers raise on ordinary records
        raise _HelperError(name) from exc


def _is_request(record: dict, prompt_id: str) -> bool:
    if record.get("type") != "user" or record.get("promptId") != prompt_id:
        return False
    if record.get("isMeta") or record.get("toolUseResult"):
        return False
    content = (record.get("message") or {}).get("content")
    if isinstance(content, str):
        return True
    return isinstance(content, list) and not any(
        isinstance(item, dict) and item.get("type") == "tool_result" for item in content)


def _result_text(item: dict) -> str | None:
    content = item.get("content")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(part.get("text", "") for part in content if isinstance(part, dict))
    return None


def _operation(cmd):
    """Recognize simple commands for which an exit status has the stated meaning."""
    if len(cmd) > 512 or not re.fullmatch(r"[A-Za-z0-9 ./_=-]+", cmd):
        return None
    argv = shlex.split(cmd)
    if not argv:
        return None
    tool = Path(argv[0]).name
    if tool in {"python", "python3"} and argv[1:3] in (["-m", "unittest"], ["-m", "pytest"]):
        targets = argv[3:]
    elif tool == "pytest":
        targets = argv[1:]
    elif tool in {"python", "python3"} and len(argv) > 1 and Path(argv[1]).name == "run_tests.py":
        args = argv[2:]
        if len(args) % 2 or any(k not in {"--profile", "--file"} for k in args[::2]):
            return None
        targets = args[1::2] or ["default"]
    elif argv == ["npm", "publish"]:
        return "publication", "release", "release"
    elif len(argv) == 3 and argv[:2] == ["test", "-f"] and _IDENTIFIER.fullmatch(argv[2]):
        return "file", argv[2], "file"
    else:
        return None
    if len(targets) > 1 or (targets and (targets[0].startswith("-") or not _IDENTIFIER.fullmatch(targets[0]))):
        return None
    scope = "profile" if len(argv) > 1 and Path(argv[1]).name == "run_tests.py" and "--profile" in argv else "suite"
    return "tests", targets[0] if targets else "default", scope


def _safe_command(p):
    name = p.get("name")
    if p.get("type") == "function_call" and name in {"exec_command", "functions.exec_command"}:
        args = json.loads(p["arguments"])
        # Explicit workdir distinguishes otherwise identical invocations.
        return args.get("cmd", ""), args.get("workdir", "")
    if p.get("type") == "custom_tool_call" and name == "exec":
        match = _CODEX_JS_CALL.fullmatch(p.get("input", ""))
        if match:
            return json.loads(match[1]), ""
    return "", ""


def _exitcode(p, wrapped):
    raw = p.get("output")
    if isinstance(raw, list):
        texts = [item.get("text") for item in raw if item.get("type") in {"input_text", "text"}]
        if not texts or not all(isinstance(t, str) for t in texts):
            return None
        raw = texts[-1]
    if not isinstance(raw, str):
        return None
    if wrapped:
        result = json.loads(raw)
        code = result.get("exit_code") if isinstance(result, dict) else None
        return code if type(code) is int and 0 <= code <= 255 else None
    match = _NATIVE_EXIT.match(raw)
    if match:
        return int(match[1])
    # Some Codex hosts use the JSON envelope on the direct exec path too.
    if raw.startswith("{"):
        envelope = json.loads(raw)
        code = envelope.get("metadata", {}).get("exit_code") if isinstance(envelope, dict) else None
        return code if type(code) is int and 0 <= code <= 255 else None
    return None


def _message(p):
    return "\n".join(item.get("text", "") for item in p.get("content", [])
                     if item.get("type") in {"input_text", "output_text", "text"})


# ── paths ────────────────────────────────────────────────────────────────

def _parts(text):
    """``(drive, absolute, components)`` for a POSIX or Windows path, or None when it escapes."""
    text = text.replace("\\", "/")
    drive = ""
    match = re.match(r"([A-Za-z]):", text)
    if match:
        drive, text = match[1].lower() + ":", text[2:]
    absolute = text.startswith("/") or bool(drive)
    out = []
    for part in text.split("/"):
        if part in ("", "."):
            continue
        if part == "..":
            if not out:
                return None
            out.pop()
            continue
        out.append(part)
    return drive, absolute, out


class Repo:
    """Classifies paths as inside or outside one repository root by components."""

    def __init__(self, root):
        self.root = str(root)
        parsed = _parts(self.root)
        self.drive, _absolute, self.parts = parsed if parsed else ("", True, [])
        self._fold = bool(self.drive)

    def _under(self, drive, parts):
        if drive != self.drive or len(parts) < len(self.parts):
            return None
        head = parts[:len(self.parts)]
        same = ([p.lower() for p in head] == [p.lower() for p in self.parts]) if self._fold else head == self.parts
        return parts[len(self.parts):] if same else None

    def rel(self, path, cwd=None):
        """Repo-relative POSIX path, ``""`` for the root itself, or None when outside."""
        if not isinstance(path, str) or not path or "\x00" in path:
            return None
        if path.startswith("~"):
            return None
        parsed = _parts(path)
        if parsed is None:
            return None
        drive, absolute, parts = parsed
        if not absolute:
            base = self.rel(cwd) if isinstance(cwd, str) and cwd else ""
            if base is None:
                return None
            joined = _parts("/".join([*([base] if base else []), path.replace("\\", "/")]))
            if joined is None:
                return None
            return "/".join(joined[2])
        tail = self._under(drive, parts)
        return None if tail is None else "/".join(tail)

    def inside(self, cwd):
        if not isinstance(cwd, str) or not cwd:
            return False
        parsed = _parts(cwd)
        return parsed is not None and parsed[1] and self._under(parsed[0], parsed[2]) is not None


def _is_code(rel):
    return bool(rel) and not rel.startswith("docs/") and not rel.endswith(".md")


def _spec_key(identifier):
    """The lifecycle prefix of a spec id or of a spec document's file name."""
    match = re.match(r"[0-9a-z]{4,6}(?=-)", identifier or "")
    return match[0] if match else None


# ── bounded reading ──────────────────────────────────────────────────────

def _open_stream(path):
    """Open one transcript for reading; the test seam for the bounded-read check."""
    flags = (os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NONBLOCK", 0)
             | getattr(os, "O_NOFOLLOW", 0))
    return os.fdopen(os.open(path, flags), "rb")


def _guarded_open(path, root):
    """Return ``(stream, None)`` or ``(None, reason)``; ``root`` is already resolved."""
    try:
        if path.is_symlink():
            return None, "symlink"
        if not stat.S_ISREG(path.lstat().st_mode):
            return None, "not_regular"
        resolved = path.resolve()
        if resolved != root and root not in resolved.parents:
            return None, "outside_root"
        stream = _open_stream(path)
    except OSError:
        return None, "unreadable"
    try:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            stream.close()
            return None, "not_regular"
    except OSError:
        stream.close()
        return None, "unreadable"
    return stream, None


def _lines(stream):
    """Yield each line, or ``OVERLONG`` for one past ``LINE_CAP``; never holds more than the cap plus one byte."""
    while True:
        try:
            chunk = stream.readline(LINE_CAP + 1)
        except OSError:
            return
        if not chunk:
            return
        if len(chunk) > LINE_CAP and not chunk.endswith(b"\n"):
            while chunk and not chunk.endswith(b"\n"):
                try:
                    chunk = stream.readline(LINE_CAP + 1)
                except OSError:
                    return
            yield OVERLONG
            continue
        yield chunk


def _epoch(value):
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def _iso(epoch):
    if epoch is None:
        return None
    return datetime.fromtimestamp(epoch, timezone.utc).isoformat(timespec="seconds")


# ── shell commands ───────────────────────────────────────────────────────

def _split(command):
    """Split at ``|``, ``&&``, ``||``, ``;`` and newlines outside quotes and heredoc bodies.

    The rest of a line after an unquoted ``#`` at a word start is a comment: it is dropped in this
    pass, ahead of the quote and heredoc rules, so a quote, a separator or a heredoc marker inside a
    comment is no part of the command.

    Returns ``[(segment, separator_after)]`` or None when the command cannot be split."""
    found = _split_bodies(command)
    return None if found is None else found[0]


def _split_bodies(command):
    """The one split pass: ``(segments, bodies)``, or None when the command cannot be split.

    ``bodies`` holds ``(index, text)`` for each heredoc body, ``index`` being the segment its marker
    stands in. Only the shell forms of the single-turn entry read the bodies."""
    segments, current, quote, heredocs, i, size = [], [], None, [], 0, len(command)
    bodies = []
    fresh = True    # at a word start, where ``#`` opens a comment

    def push(separator):
        text = "".join(current).strip()
        current.clear()
        if text:
            segments.append((text, separator))

    while i < size:
        char = command[i]
        if quote:
            current.append(char)
            if char == "\\" and quote == '"' and i + 1 < size:
                current.append(command[i + 1])
                i += 2
                continue
            if char == quote:
                quote = None
            i += 1
            continue
        if fresh and char == "#":
            end = command.find("\n", i)
            i = size if end < 0 else end
            continue
        fresh = char in " \t\n;|&("
        if char == "\\" and i + 1 < size:
            current.extend((char, command[i + 1]))
            i += 2
            continue
        if char in "'\"":
            quote = char
            current.append(char)
            i += 1
            continue
        if command.startswith("<<<", i):
            current.append("<<<")
            i += 3
            continue
        if command.startswith("<<", i):
            match = _HEREDOC.match(command, i)
            if match:
                heredocs.append((match[2], len(segments)))
                current.append(match[0])
                i = match.end()
                continue
        if command.startswith(("&&", "||"), i):
            push(command[i:i + 2])
            i += 2
            continue
        if char == "\n":
            push("\n")
            i += 1
            while heredocs:
                word, owner = heredocs.pop(0)
                opened = i
                while True:
                    if i >= size:
                        return None
                    end = command.find("\n", i)
                    line, closed = (command[i:] if end < 0 else command[i:end]), i
                    i = size if end < 0 else end + 1
                    if line.strip("\t") == word:
                        break
                bodies.append((owner, command[opened:closed]))
            continue
        if char in "|;":
            push(char)
            i += 1
            continue
        current.append(char)
        i += 1
    if quote or heredocs:
        return None
    push(None)
    return segments, bodies


def _skip_launch(words):
    """Index of the command word after leading assignments, keywords and launch wrappers."""
    i = 0
    while i < len(words):
        word = words[i]
        base = word.rsplit("/", 1)[-1]
        if word in ("do", "then", "else", "!", "{") or _ASSIGN.fullmatch(word) or base == "nohup":
            i += 1
        elif base == "time":
            i += 2 if words[i + 1:i + 2] == ["-p"] else 1
        elif base == "env":
            i += 1
            while i < len(words) and (words[i].startswith("-") or _ASSIGN.fullmatch(words[i])):
                i += 2 if words[i] in ("-u", "-C", "-S", "--unset", "--chdir") else 1
        elif base == "timeout":
            i += 1
            while i < len(words) and words[i].startswith("-"):
                i += 2 if words[i] in ("-k", "-s", "--kill-after", "--signal") else 1
            i += 1  # the duration
        else:
            break
    return i


def _command_words(segment):
    """Words of a segment after leading assignments, parentheses, keywords and launch wrappers."""
    try:
        words = shlex.split(segment.lstrip("(& \t").rstrip(") \t"))
    except ValueError:
        return []
    return words[_skip_launch(words):]


def _skip_test_options(words, i):
    """Skip switches and common separate option values before a goal or wrapped runner."""
    while i < len(words) and words[i].startswith("-"):
        if words[i] == "--":
            return i + 1
        i += 2 if words[i] in ("-C", "--directory", "-f", "--file", "--project", "--prefix", "--cwd") else 1
    return i


def _is_test(words):
    # Peel test launchers here only. Yarn can also run its own test script.
    i = 0
    while i < len(words):
        base = words[i].rsplit("/", 1)[-1]
        if _PYTHON.fullmatch(base):
            break  # Python's -m and -c need their own handling below.
        if base in ("pytest", "jest", "vitest", "mocha", "rspec", "tox", "nox", "phpunit", "ctest"):
            return True
        j = _skip_test_options(words, i + 1)
        if j >= len(words):
            return False
        arg = words[j]
        if base in ("npm", "yarn", "pnpm", "bun"):
            if arg == "test" or (base == "npm" and arg == "t"):
                return True
            if arg == "run":
                script = _skip_test_options(words, j + 1)
                return script < len(words) and (words[script] == "test" or words[script].startswith("test:"))
        if base in ("npx", "bunx", "yarn"):
            i = j
        elif ((base in ("uv", "poetry", "pipenv", "hatch") and arg == "run")
              or (base in ("pnpm", "bundle") and arg == "exec")):
            i = _skip_test_options(words, j + 1)
        elif base in ("mvn", "gradle", "gradlew"):
            return any(goal == "test" or goal.endswith(":test") for goal in words[j:] if not goal.startswith("-"))
        elif base in ("go", "cargo", "make", "dotnet", "rake", "swift", "mix"):
            return (arg == "test" or (base == "make" and arg in ("check", "tests"))
                    or (base == "cargo" and words[j:j + 2] == ["nextest", "run"]))
        else:
            return False
    else:
        return False
    rest = words[i + 1:]
    while rest and rest[0].startswith("-") and rest[0] != "-m":
        if rest[0] == "-c":
            return False
        rest = rest[2:] if rest[0] in ("-X", "-W") else rest[1:]
    return rest[:2] in (["-m", "unittest"], ["-m", "pytest"]) or bool(rest and rest[0].endswith("run_tests.py"))


def _balanced(text, start):
    """Index after the parenthesis group that opens at ``start``, or None when it never closes."""
    depth, i, quote = 0, start, None
    while i < len(text):
        char = text[i]
        if quote:
            if char == "\\" and quote == '"':
                i += 1
            elif char == quote:
                quote = None
        elif char == "\\":
            i += 1
        elif char in "'\"":
            quote = char
        elif char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    return None


def _plain_words(segment, targets=None):
    """The words of one segment with every redirection, here-string and heredoc marker removed.

    Returns ``(words, redirected, input_file)`` or None when the segment cannot be read. Each word is
    ``(text, literal)``; ``literal`` is False for a word that holds a variable, a command or process
    substitution or an unquoted glob, whose value the command text does not give. ``targets`` (the
    shell forms of the single-turn entry only) is a list that takes the target of each output
    redirection to a file (``>``, ``>>``, ``>|``)."""
    words, current, literal, pending = [], None, True, None
    redirected = input_file = False
    i, size = 0, len(segment)

    def close():
        nonlocal current, literal, pending
        if current is not None:
            if pending is None:
                words.append(("".join(current), literal))
            elif targets is not None and pending in (">", ">>", ">|"):
                targets.append("".join(current))
            pending = None
        current, literal = None, True

    def put(text):
        nonlocal current
        if current is None:
            current = []
        current.append(text)    # in place: a long word costs linear time

    while i < size:
        char = segment[i]
        if char in " \t\r\n":
            close()
            i += 1
        elif char == "#" and current is None:
            break                   # a comment: nothing after it is a word of the command
        elif char == "'":
            end = segment.find("'", i + 1)
            if end < 0:
                return None
            put(segment[i + 1:end])
            i = end + 1
        elif char == '"':
            current = current or []
            i += 1
            while i < size and segment[i] != '"':
                if segment[i] == "\\" and i + 1 < size:
                    i += 1
                elif segment[i] in "$`":
                    literal = False
                current.append(segment[i])
                i += 1
            if i >= size:
                return None
            i += 1
        elif char == "\\" and i + 1 < size:
            put(segment[i + 1])
            i += 2
        elif char in "<>" and segment[i + 1:i + 2] == "(" or char == "$" and segment[i + 1:i + 2] == "(":
            end = _balanced(segment, i + 1)
            if end is None:
                return None
            put(segment[i:end])
            literal = False
            i = end
        elif char == "`":
            end = segment.find("`", i + 1)
            if end < 0:
                return None
            put(segment[i:end + 1])
            literal = False
            i = end + 1
        elif char in "<>":
            if current is not None and literal and re.fullmatch(r"\d+|&", "".join(current)):
                current = None      # a file descriptor in front of the operator
            close()
            operator = next(item for item in _REDIRECTS if segment.startswith(item, i))
            redirected = True
            input_file = input_file or operator in ("<", "<>")
            pending = operator   # the next word is the target, the here-string or the heredoc marker
            i += len(operator)
        else:
            if char in "$*?[{":
                literal = False
            put(char)
            i += 1
    close()
    return [word for word in words if word[0] != "&"], redirected, input_file


def _unwrap(segment):
    """One segment without the parentheses of a subshell around it."""
    text = segment.strip("& \t")
    # Drop the parentheses of a subshell, never those of a substitution inside the segment. The
    # bounds move over the text and the counts are kept, so a long run costs linear time.
    low, high, opens, closes = 0, len(text), text.count("("), text.count(")")
    while low < high and text[low] == "(" and opens > closes:
        low, opens = low + 1, opens - 1
        while low < high and text[low].isspace():
            low += 1
    while low < high and text[high - 1] == ")" and closes > opens:
        high, closes = high - 1, closes - 1
        while low < high and text[high - 1].isspace():
            high -= 1
    while high - low >= 2 and text[low] == "(" and text[high - 1] == ")":
        low, high = low + 1, high - 1
        while low < high and text[low].isspace():
            low += 1
        while low < high and text[high - 1].isspace():
            high -= 1
    return text[low:high]


def _read_operands(segment):
    """The file operands of a read-shaped segment: ``(operands, exact)``, or None when it reads no file.

    An operand is the word a read tool was given as a file, or None when the command text does not
    give a literal one (a variable, a substitution, a glob, or a file redirected to standard input).
    Options and their values, redirections, here-strings and heredoc markers are never operands, so a
    ``cat`` that only prints a heredoc or a here-string, or writes one to a file, is not a read.
    The words of a trailing comment and a ``+command`` word of ``less`` or ``more`` are no operands.
    ``exact`` is true for ``cat`` of one literal operand with nothing else on the command."""
    text = _unwrap(segment)
    parsed = _plain_words(text)
    if parsed is None:
        return None
    words, redirected, input_file = parsed
    words = words[_skip_launch([text for text, _literal in words]):]
    if not words or not words[0][1]:
        return None
    base = words[0][0].rsplit("/", 1)[-1]
    sed = base == "sed"
    if base not in _READ_TOOLS and not sed:
        return None
    valued = _READ_VALUE_OPTIONS.get(base, ())
    operands, options, quiet, script, ended, i = [], False, False, False, False, 1
    while i < len(words):
        text, literal = words[i]
        i += 1
        if not ended and text.startswith("-") and len(text) > 1:
            options = True
            if text == "--":
                ended = True
            elif sed and _SED_WRITE_OPTION.fullmatch(text):
                return None             # an in-place edit, not a read
            else:
                quiet = quiet or text == "-n"
                script = script or text in _SED_SCRIPT_OPTIONS
                i += text in valued
        elif literal and (text == "-" or text.isdigit() or re.fullmatch(r"\+\d+", text)
                          or (base in ("less", "more") and text.startswith("+"))):
            options = True              # standard input, a line count in its old form, or a pager command
        else:
            operands.append(text if literal else None)
    if sed:
        if not quiet:
            return None
        if not script:
            operands = operands[1:]     # the script
    if not operands:
        return ([None], False) if input_file else None
    exact = base == "cat" and len(operands) == 1 and operands[0] is not None and not options and not redirected
    # A command the shell left running in the background printed nothing the result can show as whole.
    return operands, exact and len(words) == 2 and not segment.rstrip().endswith("&")


def _shell(command):
    """Classify one shell command: test segments, read segments and write shape."""
    segments = _split(command)
    if segments is None:
        return {"unsplit": True, "tests": [], "reads": [], "write": False,
                "mention": bool(_TEST_MENTION.search(command)), "count": 0}
    words = [_command_words(segment) for segment, _separator in segments]
    tests = []
    for index, item in enumerate(words):
        if _is_test(item):
            last = index == len(segments) - 1
            chain = last and len(segments) > 1 and all(sep == "&&" for _seg, sep in segments[:-1])
            tests.append({"last_segment": last, "and_chain_last": chain})
    reads = []
    for segment, _separator in segments:
        found = _read_operands(segment)
        if found is not None:
            reads.extend((operand, found[1] and len(segments) == 1) for operand in found[0])
    return {"unsplit": False, "tests": tests, "reads": reads, "write": bool(_WRITE_SHAPED.search(command)),
            "mention": not tests and bool(_TEST_MENTION.search(command)), "count": len(segments)}


def _nested_body(words):
    """The body of a ``bash -c``, ``sh -c`` or ``zsh -c`` command (``-lc`` and other combined flags
    too), or None when the words run no nested shell body."""
    if not words or words[0].rsplit("/", 1)[-1] not in _NESTED_SHELLS:
        return None
    i = 1
    while i < len(words) and len(words[i]) > 1 and words[i][0] in "-+":
        word = words[i]
        if word[0] == "-" and not word.startswith("--") and word.endswith("c"):
            return words[i + 1] if i + 1 < len(words) else None
        i += 2 if word[1:] in ("o", "O") else 1
    return None


def _starts(command, depth=0):
    """The command words at each command start: the first command word of each ``_split`` segment
    after the launch-prefix skip, with the body of a nested shell read the same way in its place.
    None when the command, or a nested body, cannot be split."""
    segments = _split(command)
    if segments is None:
        return None
    out = []
    for segment, _separator in segments:
        words = _command_words(segment)
        body = _nested_body(words) if depth < NEST_LIMIT else None
        if body is None:
            if words:
                out.append(words)
            continue
        inner = _starts(body, depth + 1)
        if inner is None:
            return None
        out.extend(inner)
    return out


def _runs_patch(command):
    """Whether a shell command runs ``apply_patch`` as a command word, and does not only name it.
    A patch run through a nested shell (``bash -lc "apply_patch ..."``) runs it too."""
    starts = _starts(command)
    if starts is None:
        return command.lstrip().startswith("apply_patch")
    return any(words[0].rsplit("/", 1)[-1] == "apply_patch" for words in starts)


def _git_subcommand(words):
    """The index of the subcommand of a ``git`` command: its global options and their values are skipped."""
    i = 1
    while i < len(words):
        if words[i] in _GIT_VALUE_OPTIONS:
            i += 2
        elif words[i] == "--no-pager" or words[i].startswith(("--git-dir=", "--work-tree=")):
            i += 1
        else:
            break
    return i


def _body_reads(body):
    """Whether an interpreter body opens a file for reading: a read call, or an ``open`` call that
    is no open for writing."""
    return bool(_BODY_READ.search(body)) or len(_ANY_OPEN.findall(body)) > len(_OPEN_WRITE.findall(body))


def _shell_forms(command, reads=True, depth=0):
    """The write and read forms of one shell command (spec 25sxh, revision rules R2 and R3), for the
    single-turn entry only. None when the command, or a nested body, cannot be split. Else:

    - ``write``: the command holds a write form: an output redirection to a file that is no device,
      a ``SHELL_FORMS`` write command at a command start, ``sed`` or ``perl`` with an in-place
      option, ``git apply``, ``git restore`` or ``git checkout --``, or an interpreter run whose
      inline or heredoc body holds a file-write call.
    - ``reads``: how many read forms name no file by a word: a Git read subcommand at a command
      start, or an interpreter body that opens a file for reading.
    - ``operands``: the literal words that may name a file that was read: the operands of a Git
      read subcommand and of any other command that is no write form, no ``no_read_commands``
      entry and no stage 0 read tool (those keep their own read facts).
    - ``bodies``: the interpreter bodies that open a file for reading.

    With ``reads`` false only ``write`` is worked out. The body of a nested shell is read the same
    way in its place. Nothing here is kept on a fact; the caller keeps repository paths only."""
    found = _split_bodies(command)
    if found is None:
        return None
    out = {"write": False, "reads": 0, "operands": [], "bodies": []}
    segments, bodies = found
    for index, (segment, _separator) in enumerate(segments):
        targets = []
        parsed = _plain_words(_unwrap(segment), targets)
        if parsed is None:
            continue
        if any(target not in ("NUL", "nul") and not target.startswith("/dev/") for target in targets):
            out["write"] = True
        pairs = parsed[0]
        pairs = pairs[_skip_launch([text for text, _literal in pairs]):]
        if not pairs:
            continue
        words = [text for text, _literal in pairs]
        base = words[0].rsplit("/", 1)[-1]
        nested = _nested_body(words) if depth < NEST_LIMIT else None
        if nested is not None:
            inner = _shell_forms(nested, reads, depth + 1)
            if inner is None:
                return None
            out["write"] = out["write"] or inner["write"]
            out["reads"] += inner["reads"]
            out["operands"].extend(inner["operands"])
            out["bodies"].extend(inner["bodies"])
            continue
        if base == "git":
            at = _git_subcommand(words)
            name, rest = (words[at] if at < len(words) else None), pairs[at + 1:]
            if name in SHELL_FORMS["git_writes"] and (name != "checkout" or "--" in words[at + 1:]):
                out["write"] = True
            elif reads and name in SHELL_FORMS["git_reads"]:
                out["reads"] += 1
                for text, literal in rest:
                    if literal and not text.startswith("-"):
                        out["operands"].append(text)
                        if ":" in text:
                            out["operands"].append(text.rsplit(":", 1)[-1])   # ``revision:path``
            continue
        if (base in SHELL_FORMS["write_commands"]
                or base == "sed" and any(_SED_WRITE_OPTION.match(word) for word in words[1:])
                or base == "perl" and any(_PERL_IN_PLACE.match(word) for word in words[1:])):
            out["write"] = True
            continue
        key = "python" if _PYTHON.fullmatch(base) else base
        inline = []
        if key in SHELL_FORMS["interpreters"]:
            flags = SHELL_FORMS["interpreters"][key]
            inline = [words[i + 1] for i in range(1, len(words) - 1) if words[i] in flags]
            for body in (*inline, *(text for owner, text in bodies if owner == index)):
                if _BODY_WRITE.search(body) or _OPEN_WRITE.search(body):
                    out["write"] = True
                if reads and _body_reads(body):
                    out["reads"] += 1
                    out["bodies"].append(body)
        if not reads or base in SHELL_FORMS["no_read_commands"] or _read_operands(segment) is not None:
            continue
        out["operands"].extend(text for text, literal in pairs[1:]
                               if literal and not text.startswith("-") and text not in inline)
    return out


def _shell_labels(command):
    """The turn-only labels of one shell command: ``(families, searches, unsplit)``.

    A family or a search is found only at a command start. For ``git`` the global options and
    their values are skipped before the subcommand."""
    starts = _starts(command)
    if starts is None:
        return frozenset(), 0, True
    families, searches = set(), 0
    for words in starts:
        words = [words[0].rsplit("/", 1)[-1], *words[1:]]
        if words[0] == "git":
            words = ["git", *words[_git_subcommand(words):]]
        for key, family in TURN_LISTS["family_commands"].items():
            if tuple(words[:len(key)]) == key:
                families.add(family)
        searches += any(tuple(words[:len(key)]) == key for key in TURN_LISTS["search_commands"])
    return frozenset(families), searches, False


def _tool_calls(body):
    """The names of the ``tools.<name>(`` calls of one Codex exec body: ``(names, cut)``.

    One linear pass over at most ``COMMAND_CAP`` characters. An occurrence inside a string literal,
    a template literal or a comment is text, no call. ``cut`` says the body was longer."""
    names, i, size = [], 0, min(len(body), COMMAND_CAP)
    while i < size:
        char = body[i]
        if char in "'\"`":
            i += 1
            while i < size and body[i] != char:
                i += 2 if body[i] == "\\" else 1
            i += 1
        elif char == "/" and body.startswith("//", i):
            end = body.find("\n", i, size)
            i = size if end < 0 else end + 1
        elif char == "/" and body.startswith("/*", i):
            end = body.find("*/", i + 2, size)
            i = size if end < 0 else end + 2
        elif (char == "t" and body.startswith("tools.", i)
              and (i == 0 or not (body[i - 1].isalnum() or body[i - 1] in "_$."))):
            match = _TOOL_CALL.match(body, i)
            if match:
                names.append(match[1])
            i = match.end() if match else i + 6
        else:
            i += 1
    return names, len(body) > COMMAND_CAP


def _patch_headers(call, cap=None):
    """The patch header paths of one Codex call: ``(paths, quoted)``.

    A header is a patch header only where the call applies a patch: the body of an ``apply_patch``
    call, the text of a code cell outside its ``cmd`` string literals, or a shell command that runs
    ``apply_patch``. A header inside any other shell command (an ``echo``, a ``grep``) is quoted
    text, no edit; ``quoted`` is the count of those. With ``cap`` (the single-turn entry only) a
    command longer than it is read by no shell rule, so its headers are quoted text."""
    body = call["body"]
    if call["name"] == "apply_patch":
        return _PATCH_HEADER.findall(body), 0
    if call["single"] is not None:
        commands, rest = [call["single"]], ""
    elif call["wrapped"]:
        commands, rest = [_js_value(match[1]) for match in _CMD_LITERAL.finditer(body)], _CMD_LITERAL.sub(" ", body)
    else:
        commands, rest = [], body
    paths, quoted, runs = [], 0, False
    for command in commands:
        found = _PATCH_HEADER.findall(command)
        if not (cap is not None and len(command) > cap) and _runs_patch(command):
            runs = True
            paths.extend(found)
        else:
            quoted += len(found)
    found = _PATCH_HEADER.findall(rest)
    if runs or "apply_patch" in rest:
        paths.extend(found)
    else:
        quoted += len(found)
    return paths, quoted


def _target(repo, name, cwd):
    """A test target safe to store: a repo-relative path, a bare module name, or the placeholder."""
    if not isinstance(name, str) or _SECRET.search(name):
        return WITHHELD
    if "/" in name or "\\" in name or name.endswith(".py"):
        rel = repo.rel(name, cwd)
        return rel if rel else WITHHELD
    return name


# ── MCP result envelopes ─────────────────────────────────────────────────

def _record_refused(value):
    return value.get("status") in ("error", "dry_run") or value.get("isError") is True


def _envelopes(texts, write_fact=None):
    """Attribute all outputs together: a loop may have both refused and successful iterations."""
    found = []
    refused = succeeded = False

    def collect(text):
        nonlocal refused, succeeded
        if not isinstance(text, str) or not text.lstrip().startswith(("{", "[")):
            return
        try:
            value = json.loads(text)
        except (ValueError, RecursionError):
            return
        if isinstance(value, dict):
            failed = _record_refused(value)
            refused |= failed
            if isinstance(value.get("data"), dict) and isinstance(value.get("status"), str):
                found.append(value)
                succeeded |= value["status"] == "ok" and not failed
                return
            # A transport error applies to the whole call, even with successful content.
            if failed and write_fact is not None and value.get("isError") is True:
                write_fact["failed"] = True
            value = value.get("content")
        if isinstance(value, list):
            for part in value:
                if isinstance(part, dict):
                    collect(part.get("text"))

    for text in texts:
        collect(text)
    if write_fact is not None and refused and not succeeded:
        write_fact["failed"] = True
    return found


_CLOSE_TOOL = "mcp__wavefoundry__wf_close_wave"
# Only a direct return with literal arguments binds Codex output to the call.
# A single call site can still run in a loop or print an unrelated object.
_DIRECT_CLOSE = re.compile(
    r"\s*text\(\s*await\s+tools\.mcp__wavefoundry__wf_close_wave\(\s*(\{[^{}]*\})\s*\)\s*\)\s*;?\s*"
)


def _close_attempt(thread, call, call_id, args):
    # Record the attempt before any output. An unanswered later call supersedes
    # earlier proof, even when the earlier result arrives out of order.
    fact = thread.fact("close_receipt", count=None)
    if isinstance(call_id, str) and call_id and isinstance(args, dict):
        wave = args.get("wave_id")
        if isinstance(wave, str) and wave:
            call["receipt"] = fact, wave, args.get("mode", "dry_run")


def _remember_call(pending, call_id, call):
    # Two simultaneous calls cannot share one result. Keep normal command
    # accounting, but neither attempt can establish receipt evidence.
    previous = pending.get(call_id)
    if previous is not None and "completed_receipt" not in previous:
        call.pop("receipt", None)
    pending[call_id] = call


def _take_pending_call(pending, call_id):
    """Consume a result once. A second result makes the receipt ambiguous."""
    call = pending.pop(call_id, None)
    if call is not None and "completed_receipt" in call:
        call["completed_receipt"]["count"] = None
        return None
    if call is not None and "receipt" in call:
        # Retain only the fact reference for this turn, never the call body.
        pending[call_id] = {"completed_receipt": call["receipt"][0]}
    return call


def _capture_receipt(call, texts, envelopes):
    """Keep only the proven total. A preview's refusal to write is independent."""
    if "receipt" not in call or len(envelopes) != 1 or len(texts) != 1:
        return
    fact, wave, mode = call["receipt"]
    envelope = envelopes[0]
    data = envelope["data"]
    expected = "dry_run" if mode == "dry_run" else "ok"
    if (mode not in ("dry_run", "create", "apply") or envelope["status"] != expected
            or envelope.get("isError", False) is not False or data.get("wave_id") != wave
            or data.get("mode") != mode):
        return
    receipt = data.get("framework_test_receipt")
    if not isinstance(receipt, dict) or receipt.get("scope") != "framework" or receipt.get("state") != "proven":
        return
    count, stamp = receipt.get("test_count"), receipt.get("ran_at")
    if type(count) is not int or count <= 0 or not isinstance(stamp, str) or "T" not in stamp:
        return
    try:
        if datetime.fromisoformat(stamp).tzinfo is None:
            return
        # Reject failed transport wrappers, even if an inner result looks green.
        outer = json.loads(texts[0])
    except (ValueError, RecursionError, TypeError):
        return
    if not isinstance(outer, dict) or outer.get("isError", False) is not False:
        return
    if "content" in outer:
        if "status" in outer or not isinstance(outer["content"], list) or len(outer["content"]) != 1:
            return
        if outer.get("structuredContent", envelope) != envelope:
            return
    fact["count"] = count


def _spec_ids(items):
    out = []
    for item in items if isinstance(items, list) else []:
        value = item
        if isinstance(item, dict):
            value = next((item[key] for key in ("spec_id", "change_id", "id") if isinstance(item.get(key), str)), None)
        if isinstance(value, str) and _spec_key(value):
            out.append(value)
    return out


def _wave_status(envelope, close_named):
    """Read one envelope as a wave status report, or None when it reports none.

    The closed list of shapes: the ``waves`` listing of ``wf_current_wave``; the
    ``status_transition.to``, ``transitioned_to_implementing`` and
    ``already_implementing`` fields of ``wf_implement_wave`` with its
    ``ordered_changes[].change_id``; the ``status`` of ``wf_reopen_wave`` and of
    any result that names one wave; a ``wf_pause_wave`` transition; and a
    ``wf_close_wave`` create result, which reports the wave as not open."""
    if envelope.get("status") != "ok":
        return None
    data = envelope["data"]
    waves = data.get("waves")
    if isinstance(waves, list) and "total" not in data and "changes" not in data and "wave_metrics" not in data:
        known = {}
        opened = None
        for wave in waves:
            if not isinstance(wave, dict) or not isinstance(wave.get("wave_id"), str):
                continue
            known[wave["wave_id"]] = _spec_ids(wave.get("changes"))
            if opened is None and str(wave.get("status", "")).lower() in OPEN_STATUSES:
                opened = wave["wave_id"]
        return {"open": opened is not None, "wave": opened, "specs": known.get(opened, []), "known": known,
                "listing": True}
    wave = data.get("wave_id")
    if not isinstance(wave, str) or not wave:
        return None
    transition = data.get("status_transition")
    to = transition.get("to") if isinstance(transition, dict) else None
    status = data.get("status")
    if (to == "implementing" or data.get("transitioned_to_implementing") is True
            or data.get("already_implementing") is True):
        return {"open": True, "wave": wave, "specs": _spec_ids(data.get("ordered_changes")), "known": {}}
    if to in ("paused", "closed"):
        return {"open": False, "wave": wave, "specs": [], "known": {}}
    if isinstance(status, str) and to is None and status.lower() in OPEN_STATUSES | NOT_OPEN_STATUSES:
        return {"open": status.lower() in OPEN_STATUSES, "wave": wave, "specs": [], "known": {}}
    if close_named and data.get("mode") in ("create", "apply") and envelope.get("isError") is not True:
        return {"open": False, "wave": wave, "specs": [], "known": {}}
    return None


def _envelope_reads(envelope):
    """Reads one envelope reports: ``(path, coverage, first, last, final)`` rows.

    Coverage is read from the envelope's keys, never from its content text."""
    if envelope.get("status") != "ok":
        return []
    data = envelope["data"]
    rows = []
    change = data.get("change")
    if isinstance(change, dict):
        if isinstance(change.get("content"), str) and isinstance(change.get("path"), str):
            rows.append((change["path"], "full", None, None, None))
        return rows
    changes = data.get("changes")
    if isinstance(changes, list) and "wave_id" in data:
        for entry in changes:
            if (isinstance(entry, dict) and isinstance(entry.get("content"), str)
                    and isinstance(entry.get("path"), str)):
                if entry.get("truncated") is True:
                    rows.append((entry["path"], "partial", 1, 300, None))
                elif entry.get("truncated") is False:
                    rows.append((entry["path"], "full", None, None, None))
                else:
                    rows.append((entry["path"], "unknown", None, None, None))
        return rows
    if isinstance(data.get("path"), str) and "content" in data and type(data.get("start_line")) is int:
        first, last = data["start_line"], data.get("end_line")
        whole = "total_lines" in data or data.get("has_more") is False
        if first == 1 and whole:
            rows.append((data["path"], "full", None, None, None))
        elif type(last) is int and last >= first:
            final = last if data.get("has_more") is False else None
            rows.append((data["path"], "partial", first, last, final))
        else:
            rows.append((data["path"], "unknown", None, None, None))
    return rows


# ── one thread ───────────────────────────────────────────────────────────

class _Thread:
    """The ordered facts of one thread while it is read."""

    def __init__(self, host, repo, window_start, window_end=None):
        self.host, self.repo, self.window_start = host, repo, window_start
        self.window_end = math.inf if window_end is None else window_end
        self.role, self.parent, self.state, self.reason = "unknown", None, "ok", None
        self.version, self.model, self.cwd = "unknown", None, None
        self.facts, self.position, self.clock = [], 0, None
        self.records = {}        # version -> [recognized, unknown, ignored]
        self.unknown = Counter()  # (version, reason)
        self.dropped = Counter()
        self.before = self.after = False
        self.within = self.stamped = False   # a record with a time, and one at or before the window end
        self.spans, self.last_line, self.full = {}, {}, set()
        self.wave_specs = {}
        self.guardian = False
        # Set only by the single-turn entry (``turn_facts``): the ``rates`` path leaves both as they are.
        self.turn_only, self.deadline = False, None
        # Set only on the thread of the turn itself: the shell read forms of rule R3 give read facts.
        self.loose = False

    def check(self):
        """Stop the single-turn entry once its deadline has passed."""
        if self.deadline is not None and time.monotonic() > self.deadline:
            raise DeadlineExpired()

    def _label(self, cause):
        """The in-memory cause label of an unknown read, on a single-turn thread only."""
        return {"cause": cause} if self.turn_only and cause else {}

    def stamp(self, value):
        epoch = _epoch(value)
        if epoch is not None:
            self.clock = epoch
            self.stamped = True
            self.within = self.within or epoch <= self.window_end
            if epoch < self.window_start:
                self.before = True
            else:
                self.after = True
        return self.clock

    def set_version(self, value):
        if isinstance(value, str) and _VERSION.fullmatch(value):
            self.version = value

    def _timed_in_window(self):
        return self.clock is None or self.window_start <= self.clock <= self.window_end

    def count(self, kind):
        """Count one record as recognized (0), unknown (1) or ignored (2), inside the window only."""
        if self._timed_in_window():
            self.records.setdefault(self.version, [0, 0, 0])[kind] += 1

    def drop(self, reason, number=1):
        """Count a path or a record that was dropped, inside the window only, as ``count`` does."""
        if self._timed_in_window():
            self.dropped[reason] += number

    def fact(self, kind, **fields):
        fact = {"kind": kind, "pos": self.position, "t": self.clock, **fields}
        self.facts.append(fact)
        return fact

    def unknown_record(self, reason):
        self.count(1)
        if self._timed_in_window():
            self.unknown[(self.version, reason)] += 1
        self.fact("unknown", reason=reason)

    def read(self, path, coverage, first=None, last=None, final=None, form="read", cwd=None, cause=None):
        """Add one read fact; partial ranges that reach line 1 to the last line make it full."""
        rel = self.repo.rel(path, cwd or self.cwd) if isinstance(path, str) and path else None
        if isinstance(path, str) and path and not rel:
            self.drop("read_outside_repo")
            return
        lines = None
        if rel and coverage == "partial" and first is not None and last is not None:
            lines = [first, last]
            spans = self.spans.setdefault(rel, [])
            spans.append((first, last))
            if final is not None:
                self.last_line[rel] = final
            end, reach = self.last_line.get(rel), 0
            for low, high in sorted(spans):
                if low > reach + 1:
                    break
                reach = max(reach, high)
            if end is not None and reach >= end:
                coverage = "full"
        self.fact("read", path=rel or None, coverage=coverage, lines=lines, form=form,
                  **self._label(cause if coverage == "unknown" else None))

    def _resolves_inside(self, rel):
        """Whether a repo-relative path stays inside the repository once the links on it are followed."""
        try:
            root = os.path.realpath(self.repo.root)
            real = os.path.realpath(os.path.join(self.repo.root, *rel.split("/")))
            return os.path.commonpath([root, real]) == root
        except (OSError, ValueError):
            return False

    def _repo_file(self, rel):
        """Whether a repo-relative path names a file in the repository as it is now. A name reached
        through a link that leaves the repository names a file outside it, so it is no such file."""
        try:
            return (bool(rel) and os.path.isfile(os.path.join(self.repo.root, *rel.split("/")))
                    and self._resolves_inside(rel))
        except (OSError, ValueError):
            return False

    def shell_read(self, operand, coverage, cwd=None, cause="shell_read"):
        """Add one shell read fact. Its operand comes from command text, so the path is stored only
        when it is path-shaped and names a file inside the repository (requirement 12.3); any other
        read is ``unknown`` with no path, and its reason is counted."""
        rel, reason = None, "shell_read_path_not_stored"
        if (isinstance(operand, str) and _SHELL_PATH.fullmatch(operand)
                and not _SECRET.search(operand)):
            rel = self.repo.rel(operand, cwd or self.cwd)
            if rel is None:
                reason = "shell_read_outside_repo"
            elif not self._repo_file(rel):
                rel = None
        if not rel:
            self.drop(reason)
            coverage = "unknown"
        self.fact("read", path=rel or None, coverage=coverage, lines=None, form="shell",
                  **self._label(cause if coverage == "unknown" else None))

    def shell_forms(self, command, cwd=None):
        """The turn-only facts of the write and read forms of one shell command (rules R2 and R3).

        A write form gives one ``write`` fact holding the repository paths the command text names,
        kept by the rule of an edit path (``_edit_path_refusal``), so a claim that names a file can
        be compared with them. A read form gives ``read`` facts of unknown coverage marked
        ``loose``: one with no path per Git read subcommand or reading interpreter body, and one per
        operand or body word that names a file in the repository. No other text is kept."""
        forms = _shell_forms(command, self.loose)
        if forms is None:
            return
        cwd = cwd or self.cwd
        if forms["write"]:
            paths = set()
            for token in sorted(set(_PATH_TOKEN.findall(command))):
                self.check()
                token = token.rstrip(".,:;")
                if "://" in token or not ("/" in token or "\\" in token or re.search(r"\.\w{1,8}\Z", token)):
                    continue
                rel = self.repo.rel(token, cwd)
                if rel and self._edit_path_refusal(rel) is None:
                    paths.add(rel)
            self.fact("write", source="shell", paths=frozenset(paths))
        if not self.loose:
            return
        for _form in range(forms["reads"]):
            self.fact("read", path=None, coverage="unknown", lines=None, form="shell", cause="shell_read", loose=True)
        words = list(forms["operands"])
        for body in forms["bodies"]:
            words.extend(token.rstrip(".,:;") for token in _PATH_TOKEN.findall(body))
        seen, found = set(), set()
        for word in words:
            if word in seen or "://" in word:
                continue
            seen.add(word)
            self.check()
            if not _SHELL_PATH.fullmatch(word) or _SECRET.search(word):
                continue
            rel = self.repo.rel(word, cwd)
            if rel and rel not in found and self._repo_file(rel):
                found.add(rel)
                self.fact("read", path=rel, coverage="unknown", lines=None, form="shell", cause="shell_read",
                          loose=True)

    def _edit_path_refusal(self, rel):
        """Why the path of an edit inside the repository is not stored, or None when it is.

        The rule of ``shell_read`` (requirement 12.3): path-shaped and no match of
        ``_SECRET``. An edit may create or delete its file, and the file may
        have moved since, so a missing file does not refuse the path by itself: a path that names
        no file now is kept only when it holds no space and ends in a file name with an extension."""
        if not _SHELL_PATH.fullmatch(rel):
            return "edit_path_not_path_shaped"
        if _SECRET.search(rel):
            return "edit_path_secret_shaped"
        if not self._resolves_inside(rel):
            return "edit_path_leaves_repo_by_link"
        if not self._repo_file(rel) and (" " in rel or not re.search(r"\.\w{1,8}\Z", rel)):
            return "edit_path_names_no_file"
        return None

    def edit(self, path, source, cwd=None, rid=None, outside="edit_outside_repo"):
        """Add one edit fact. ``path=None`` is an edit with an unknown path set (requirement 5.1).

        A path outside the repository is no edit here and is counted. A path inside it that fails
        ``_edit_path_refusal`` is still an edit: it keeps its position, its source and its code flag,
        so R1 and the visible-edits share do not lose it, and it stores no path."""
        if path is None:
            self.fact("edit", path=None, code=False, source=source, rid=rid)
            return
        rel = self.repo.rel(path, cwd or self.cwd)
        if not rel:
            self.drop(outside)
            return
        refusal = self._edit_path_refusal(rel)
        if refusal:
            self.drop(refusal)
            self.fact("edit", path=None, code=_is_code(rel), source=source, rid=rid, reason="path_not_stored")
            return
        self.fact("edit", path=rel, code=_is_code(rel), source=source, rid=rid)

    def wave(self, status):
        self.wave_specs.update({wave: specs for wave, specs in status["known"].items() if specs})
        specs = status["specs"] or self.wave_specs.get(status["wave"], [])
        if status["open"] and specs:
            self.wave_specs[status["wave"]] = specs
        self.fact("wave", open=status["open"], wave=status["wave"], specs=list(specs),
                  listing=bool(status.get("listing")))

    def request_files(self, text):
        files, outside = [], 0
        for token in _PATH_TOKEN.findall(text if isinstance(text, str) else ""):
            token = token.rstrip(".,:;")
            if "://" in token or not ("/" in token or "\\" in token or re.search(r"\.\w{1,8}\Z", token)):
                continue
            rel = self.repo.rel(token, self.cwd)
            if rel is None:
                if token.startswith(("/", "~", "..", "\\")) or re.match(r"[A-Za-z]:", token) or ".." in token:
                    outside += 1
                continue
            if self._repo_file(rel) and rel not in files:
                files.append(rel)
        if outside:
            self.drop("request_path_outside_repo", outside)
        return files


def _claude_exit(item):
    """Exit status of one Bash result, from ``is_error`` and an explicit ``Exit code N``."""
    body = _call("_result_text", item)
    match = _EXIT_CODE.search(body or "")
    if item.get("is_error") is True and match:
        return int(match[1])
    if item.get("is_error") is False and body is not None and not match:
        return 0
    return None


def _claude_text(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(item.get("text", "") for item in content
                        if isinstance(item, dict) and item.get("type") == "text" and isinstance(item.get("text"), str))
    return ""


def _command_fact(thread, source, families=frozenset(), record=False, write=False, unsplit=False):
    """One turn-only ``command`` fact: labels and flags, never a tool name or command text."""
    return thread.fact("command", source=source, result=False, failed=False, families=families, record=record, write=write,
                       unsplit=unsplit)


def _tool_facts(thread, name, source, always):
    """The turn-only facts of one named tool call; returns its ``command`` fact, or None.

    The name is compared exactly with the lists after its server prefix is removed. A delegating
    call gives a ``delegated`` fact, a search call a ``search`` fact. A ``command`` fact is made for
    every MCP call and exec-body call (``always``) and for any other tool on a family or tool list."""
    tool = name.rsplit("__", 1)[-1]
    label = TURN_LISTS["delegate_calls"].get(tool)
    if label:
        thread.fact("delegated", source=label)
        return None
    if tool in TURN_LISTS["search_calls"]:
        thread.fact("search", source="tool")
        return None
    if tool in TURN_LISTS["SEARCH_TOOLS"]:
        thread.fact("search", source="mcp")
    families = frozenset(family for family, tools in TURN_LISTS["family_tools"].items() if tool in tools)
    record, write = tool in TURN_LISTS["RECORD_TOOLS"], tool in TURN_LISTS["WRITE_TOOLS"]
    if not (always or families or record or write):
        return None
    return _command_fact(thread, source, families, record, write)


def _shell_facts(thread, command, rid, cwd):
    """Facts known when a shell command is issued: test runs, a mention, an unsplittable command.

    On a single-turn thread only: the deadline is checked per command; a command over
    ``COMMAND_CAP`` is read by no shell rule and gives one ``command`` fact marked unsplit; any
    other command gives one ``command`` fact with its action families, one ``search`` fact per
    search command, and the ``write`` and loose ``read`` facts of its shell forms (rules R2 and
    R3). The ``rates`` path takes none of these branches."""
    if thread.turn_only:
        thread.check()
        if len(command) > COMMAND_CAP:
            return {**_NO_SHAPE, "command": _command_fact(thread, "shell", unsplit=True)}, []
    shape = _shell(command)
    tests = [thread.fact("test", state="not_finished", target=None, rid=rid, **flags) for flags in shape["tests"]]
    if shape["unsplit"]:
        thread.fact("unsplit")
    if shape["mention"]:
        thread.fact("mention")
    if thread.turn_only:
        families, searches, unsplit = _shell_labels(command)
        shape["command"] = _command_fact(thread, "shell", families, unsplit=unsplit or shape["unsplit"])
        for _search in range(searches):
            thread.fact("search", source="shell")
        thread.shell_forms(command, cwd)
    return shape, tests


def _claude_record(thread, record, pending, state):
    kind = record.get("type")
    message = record.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    cwd = record.get("cwd") if isinstance(record.get("cwd"), str) else thread.cwd
    if kind == "assistant":
        if not isinstance(content, list):
            raise ValueError("assistant content")
        if thread.model is None and isinstance(message.get("model"), str) and _MODEL.fullmatch(message["model"]):
            thread.model = message["model"]
        for item in content:
            if not isinstance(item, dict) or item.get("type") not in CLAUDE_ITEM_TYPES:
                raise ValueError("assistant item")
            if item["type"] != "tool_use":
                continue
            name, data = item.get("name"), item.get("input")
            if not isinstance(name, str) or not isinstance(data, dict):
                raise ValueError("tool_use shape")
            call = {"name": name, "input": data, "cwd": cwd, "tests": [], "shape": None, "accepted": None}
            if name == "Bash":
                command = data.get("command")
                call["accepted"] = _call("_operation", command)
                if not isinstance(command, str):
                    raise ValueError("command shape")
                call["shape"], call["tests"] = _shell_facts(thread, command, item.get("id"), cwd)
            if thread.turn_only:
                if call["shape"] is not None:
                    call["commands"] = [call["shape"]["command"]]
                else:
                    mcp = name.startswith("mcp__")
                    fact = _tool_facts(thread, name, "mcp" if mcp else "tool", mcp)
                    call["commands"] = [fact] if fact else []
                    if name == _CLOSE_TOOL:
                        _close_attempt(thread, call, item.get("id"), data)
            _remember_call(pending, item.get("id"), call)
        return
    # user record
    is_request = _call("_is_request", record, record.get("promptId"))
    if not isinstance(content, (str, list)):
        raise ValueError("user content")
    for item in content if isinstance(content, list) else []:
        if not isinstance(item, dict) or item.get("type") not in CLAUDE_ITEM_TYPES:
            raise ValueError("user item")
    if is_request and record.get("promptId") != state["prompt"] and not record.get("isCompactSummary"):
        text = _claude_text(content)
        lead = text.lstrip()
        origin = record.get("origin")
        human = isinstance(origin, dict) and origin.get("kind") == "human"
        if human or not lead.startswith("<") or lead.startswith(("<command-name>", "<command-message>")):
            state["prompt"] = record.get("promptId")
            thread.fact("turn", files=thread.request_files(text))
    if isinstance(content, str):
        return
    results = [item for item in content if item.get("type") == "tool_result"]
    detail = record.get("toolUseResult") if len(results) == 1 else None
    for item in results:
        call = _take_pending_call(pending, item.get("tool_use_id"))
        if call is None:
            continue
        _claude_result(thread, call, item, detail if isinstance(detail, dict) else {}, item.get("tool_use_id"))


def _single_command(shape):
    # A tool result covers the whole shell list. It cannot identify which segment failed.
    return shape is None or shape["count"] == 1


def _claude_result(thread, call, item, detail, rid):
    name, data, cwd = call["name"], call["input"], call["cwd"]
    failed = item.get("is_error") is True
    for fact in call.get("commands", ()):
        fact["result"] = True
        fact["failed"] = failed and _single_command(call["shape"])
    body = _call("_result_text", item)
    pointer = isinstance(body, str) and any(mark in body for mark in _POINTER)
    if name in EDIT_TOOLS:
        if not failed:
            thread.edit(data.get("file_path") or data.get("notebook_path") or "", name.lower(), cwd)
    elif name == "Read":
        path = data.get("file_path")
        info = detail.get("file") if detail.get("type") == "text" else None
        if pointer:
            thread.read(path, "unknown", cwd=cwd, cause="truncated")
        elif failed:
            return
        elif (isinstance(info, dict) and type(info.get("startLine")) is int and type(info.get("numLines")) is int
              and type(info.get("totalLines")) is int):
            start, count, total = info["startLine"], info["numLines"], info["totalLines"]
            if start == 1 and count == total:
                thread.read(path, "full", cwd=cwd)
            else:
                thread.read(path, "partial", start, start + count - 1, total, cwd=cwd)
        else:
            thread.read(path, "unknown", cwd=cwd)
    elif name == "Bash":
        _claude_bash(thread, call, item, detail, body, rid)
    elif name.startswith("mcp__"):
        tool = name.rsplit("__", 1)[-1]
        write_fact = next((fact for fact in call.get("commands", ()) if fact["write"]), None)
        # Native Claude blocks can each contain a complete result. Joining two
        # JSON documents turns an all-refused call into an unreadable result.
        content = item.get("content")
        texts = [body]
        if write_fact is not None and isinstance(content, list):
            texts = [part.get("text") for part in content if isinstance(part, dict)]
        envelopes = _envelopes(texts, write_fact)
        if "receipt" in call and not failed and not pointer and (not isinstance(content, list) or len(content) == 1):
            _capture_receipt(call, texts, envelopes)
        if tool == "code_read":
            rows = [row for envelope in envelopes for row in _envelope_reads(envelope)]
            if rows:
                for path, coverage, first, last, final in rows:
                    thread.read(path, coverage, first, last, final, form="code_read", cwd=cwd)
            elif not envelopes and (not failed or pointer):
                thread.read(data.get("path") if isinstance(data.get("path"), str) else None, "unknown",
                            form="code_read", cwd=cwd, cause="truncated" if pointer else None)
        elif tool in ("wf_get_spec", "wf_get_change", "wave_get_change"):
            rows = [row for envelope in envelopes for row in _envelope_reads(envelope)]
            if rows:
                for path, coverage, first, last, final in rows:
                    thread.read(path, coverage, first, last, final, form="get_spec", cwd=cwd)
            elif not envelopes and (not failed or pointer):
                asked = data.get("spec_id") or data.get("change_id")
                thread.fact("read", path=None, coverage="unknown", lines=None, form="get_spec",
                            spec=_spec_key(asked) if isinstance(asked, str) else None,
                            **thread._label("truncated" if pointer else None))
        for envelope in envelopes:
            status = _wave_status(envelope, tool in ("wf_close_wave", "wave_close"))
            if status:
                thread.wave(status)


def _claude_bash(thread, call, item, detail, body, rid):
    data, cwd, shape = call["input"], call["cwd"], call["shape"]
    background = data.get("run_in_background") is True or "backgroundTaskId" in detail
    code = _claude_exit(item)
    for fact in call["tests"]:
        if background:
            fact["state"] = "not_finished"
        elif shape["count"] > 1:
            fact["state"] = "masked"
        elif call["accepted"] and call["accepted"][0] == "tests" and code is not None:
            fact["state"] = "trusted"
            fact["target"] = _target(thread.repo, call["accepted"][1], cwd)
        else:
            fact["state"] = "unknown"
    diff = detail.get("bashEditDiff")
    structured = False
    if isinstance(diff, dict):
        more = diff.get("moreFiles")
        if diff.get("unavailable") is True or (type(more) is int and more > 0):
            thread.edit(None, "bash_diff", rid=rid)
            structured = True
        else:
            for key in ("changedFiles", "createdFiles", "deletedFiles"):
                for path in diff.get(key) if isinstance(diff.get(key), list) else []:
                    if isinstance(path, str):
                        thread.edit(path, "bash_diff", cwd, rid)
                        structured = True
    if shape["write"] and not structured:
        thread.fact("unseen")
    cut = ("persistedOutputPath" in detail or (isinstance(body, str) and (
        _CLAUDE_TRUNCATED.search(body) or any(mark in body for mark in _POINTER))))
    for path, whole in shape["reads"]:
        full = whole and code == 0 and not background and not cut
        thread.shell_read(path, "full" if full else "unknown", cwd, "truncated" if whole and cut else "shell_read")


def read_claude(stream, repo, window_start, window_end=None):
    """Build one Claude Code thread from an open transcript; None when it is not this repository's."""
    thread = _Thread("claude", repo, window_start, window_end)
    pending, state = {}, {"prompt": object()}
    for raw in _lines(stream):
        thread.position += 1
        if raw is OVERLONG:
            thread.unknown_record("overlong_line")
            continue
        try:
            record = json.loads(raw)
        except (ValueError, RecursionError):
            thread.unknown_record("corrupt_line")
            continue
        if not isinstance(record, dict):
            thread.unknown_record("corrupt_line")
            continue
        thread.set_version(record.get("version"))
        thread.stamp(record.get("timestamp"))
        if thread.cwd is None and isinstance(record.get("cwd"), str):
            if not repo.inside(record["cwd"]):
                return None
            thread.cwd = record["cwd"]
        _claude_step(thread, record, pending, state)
    # A call with no result keeps its test runs as ``not_finished``; nothing else is known of it.
    return thread if thread.cwd is not None else None


def _claude_step(thread, record, pending, state):
    """One parsed Claude Code record into the thread; ``read_claude`` and ``turn_facts`` share it."""
    kind = record.get("type")
    if not isinstance(kind, str) or kind not in ("user", "assistant"):
        if isinstance(kind, str) and kind in CLAUDE_BOOKKEEPING:
            thread.count(2)
        else:
            thread.unknown_record("record_type")
        return
    mark = len(thread.facts)
    try:
        _claude_record(thread, record, pending, state)
    except _HelperError as exc:
        del thread.facts[mark:]
        thread.unknown_record("helper:" + exc.args[0])
    except (ValueError, TypeError, AttributeError, KeyError, IndexError):
        del thread.facts[mark:]
        thread.unknown_record("record_shape")
    else:
        thread.count(0)


# ── Codex ────────────────────────────────────────────────────────────────

def _js_value(literal):
    """The value of one JavaScript string literal, as far as a command needs it."""
    if literal.startswith('"'):
        try:
            return json.loads(literal)
        except ValueError:
            pass
    return re.sub(r"\\(.)", lambda m: {"n": "\n", "t": "\t", "r": "\r"}.get(m[1], m[1]), literal[1:-1], flags=re.S)


def _output_texts(payload):
    raw = payload.get("output")
    if isinstance(raw, str):
        return [raw]
    if isinstance(raw, list):
        return [item["text"] for item in raw if isinstance(item, dict) and isinstance(item.get("text"), str)]
    return []


def _codex_call(thread, payload):
    """Facts known when a Codex call is issued; returns what its output needs."""
    name = payload.get("name")
    body = payload.get("input") if payload.get("type") == "custom_tool_call" else payload.get("arguments")
    if not isinstance(name, str) or not isinstance(body, str):
        raise ValueError("call shape")
    call = {"body": body, "name": name, "wrapped": payload.get("type") == "custom_tool_call", "single": None,
            "accepted": None, "tests": [], "shapes": [], "workdir": ""}
    command, workdir = _call("_safe_command", payload)
    rid = payload.get("call_id")
    if command:
        call["accepted"] = _call("_operation", command)
        if not isinstance(command, str):
            raise ValueError("command shape")
        call["single"], call["workdir"] = command, workdir if isinstance(workdir, str) else ""
        shape, call["tests"] = _shell_facts(thread, command, rid, None)
        call["shapes"] = [shape]
    elif name == "exec" and call["wrapped"]:
        mention = False
        for match in _CMD_LITERAL.finditer(body):
            literal = _js_value(match[1])
            shape, tests = _shell_facts(thread, literal, rid, None)
            call["tests"].extend(tests)
            call["shapes"].append(shape)
            mention = mention or bool(tests) or shape["mention"]
        if not call["tests"] and not mention and _TEST_MENTION.search(body):
            thread.fact("mention")
    if thread.turn_only:
        call["commands"] = _codex_turn_call(thread, call, rid)
    return call


def _codex_turn_call(thread, call, rid):
    """The turn-only facts of one Codex call; returns the ``command`` facts its output completes.

    A shell command already has its ``command`` fact from ``_shell_facts``. On Codex an MCP call
    exists only inside an exec body: each ``tools.<name>(`` call there gives one ``command`` fact,
    and a body longer than the scan bound gives one more, marked unsplit. Any other call is read
    by its own name (``spawn_agent``, ``send_message``)."""
    commands = [shape["command"] for shape in call["shapes"]]
    if call["single"] is not None:
        return commands
    if call["wrapped"] and call["name"] == "exec":
        thread.check()
        names, cut = _tool_calls(call["body"])
        if _CLOSE_TOOL in names:
            direct = None if cut else _DIRECT_CLOSE.fullmatch(call["body"])
            try:
                args = json.loads(direct[1]) if direct else None
            except ValueError:
                args = None
            _close_attempt(thread, call, rid, args)
        facts = [_tool_facts(thread, name, "mcp" if "__" in name else "exec", True) for name in names]
        # Codex shares one output across the exec body. A second call (even one
        # without a command fact) or a truncated scan prevents attribution.
        if not cut and len(names) == 1 and facts[0] and facts[0]["write"]:
            call["write_fact"] = facts[0]
        commands.extend(fact for fact in facts if fact)
        if cut:
            commands.append(_command_fact(thread, "exec", unsplit=True))
    else:
        fact = _tool_facts(thread, call["name"], "tool", False)
        if fact:
            commands.append(fact)
    return commands


def _action_exitcode(payload, wrapped):
    """Plain output still completes an action even when it has no parseable exit code."""
    try:
        return _call("_exitcode", payload, wrapped)
    except _HelperError:
        return None


def _codex_output(thread, call, payload):
    commands = call.get("commands", ())
    texts = _output_texts(payload)
    cwd = thread.cwd
    if call["workdir"]:
        cwd = call["workdir"] if thread.repo.inside(call["workdir"]) else thread.cwd
    code = None
    single = call["single"] is not None
    if single and (call["tests"] or any(shape["reads"] for shape in call["shapes"])):
        code = _call("_exitcode", payload, call["wrapped"])
    elif single and any(fact["families"] for fact in commands):
        code = _action_exitcode(payload, call["wrapped"])
    for fact in commands:
        fact["result"] = True
        fact["failed"] = code is not None and code != 0 and _single_command(call["shapes"][0])
    running = False
    if single and code is None and texts:
        try:
            last = json.loads(texts[-1])
            running = isinstance(last, dict) and "session_id" in last and "exit_code" not in last
        except (ValueError, RecursionError):
            running = False
    for fact in call["tests"]:
        if not single:
            fact["state"] = "unknown"
        elif call["shapes"][0]["count"] > 1:
            fact["state"] = "masked"
        elif running:
            fact["state"] = "not_finished"
        elif call["accepted"] and call["accepted"][0] == "tests" and code is not None:
            fact["state"] = "trusted"
            fact["target"] = _target(thread.repo, call["accepted"][1], cwd)
        else:
            fact["state"] = "unknown"
    body = call["body"]
    patched = False
    if "apply_patch" in body or call["name"] == "apply_patch":
        # A refused patch changed nothing, as a failed Claude edit did not.
        failed = bool(texts) and (texts[0].startswith(_PATCH_FAILED[0]) or any(_PATCH_FAILED[1] in t for t in texts))
        paths, quoted = _patch_headers(call, COMMAND_CAP if thread.turn_only else None)
        if quoted:
            thread.drop("patch_header_not_a_patch", quoted)
        for path in paths:
            patched = True
            if failed:
                thread.drop("patch_failed")
            else:
                thread.edit(path.strip(), "patch", cwd, payload.get("call_id"), outside="patch_path_outside_repo")
    if not patched and any(shape["write"] for shape in call["shapes"]):
        thread.fact("unseen")
    cut = any(_CODEX_TRUNCATED in text for text in texts)
    for shape in call["shapes"]:
        for path, whole in shape["reads"]:
            full = single and whole and code == 0 and not cut
            thread.shell_read(path, "full" if full else "unknown", cwd, "truncated" if whole and cut else "shell_read")
    envelopes = _envelopes(texts, call.get("write_fact"))
    if "receipt" in call and not cut:
        # The first Codex text block is the host's execution timing header.
        results = texts[1:] if texts and texts[0].startswith("Script completed\n") else texts
        _capture_receipt(call, results, envelopes)
    seen = {"code_read": 0, "get_spec": 0}
    for envelope in envelopes:
        for path, coverage, first, last, final in _envelope_reads(envelope):
            form = "code_read" if "start_line" in envelope["data"] else "get_spec"
            seen[form] += 1
            thread.read(path, coverage, first, last, final, form=form, cwd=cwd)
        status = _wave_status(envelope, "close_wave" in body)
        if status:
            thread.wave(status)
    if not single:
        for form, pattern in (("code_read", _CODE_READ_CALL), ("get_spec", _GET_SPEC_CALL)):
            for _extra in range(max(0, len(pattern.findall(body)) - seen[form])):
                thread.fact("read", path=None, coverage="unknown", lines=None, form=form, spec=None)


def _codex_record(thread, record, pending):
    payload = record.get("payload")
    kind = record.get("type")
    if kind == "session_meta":
        thread.count(2)
        return
    if not isinstance(payload, dict):
        raise ValueError("payload")
    item = payload.get("type")
    if kind == "event_msg":
        if item == "task_started":
            thread.fact("turn", files=[])
            thread.count(0)
        else:
            thread.count(2)
        return
    if kind in CODEX_BOOKKEEPING:
        if kind == "turn_context" and thread.model is None and isinstance(payload.get("model"), str) \
                and _MODEL.fullmatch(payload["model"]):
            thread.model = payload["model"]
        thread.count(2)
        return
    if kind != "response_item":
        thread.unknown_record("record_type")
        return
    if item in CODEX_ITEM_BOOKKEEPING:
        thread.count(2)
    elif item == "message":
        if payload.get("role") == "user":
            text = _call("_message", payload).strip()
            if text and not text.startswith(("<", "# AGENTS.md")):
                turn = next((fact for fact in reversed(thread.facts) if fact["kind"] == "turn"), None)
                if turn is not None:
                    turn["files"] = sorted(set(turn["files"]) | set(thread.request_files(text)))
        thread.count(0)
    elif item in CODEX_CALLS:
        _remember_call(pending, payload.get("call_id"), _codex_call(thread, payload))
        thread.count(0)
    elif item in CODEX_OUTPUTS:
        call = _take_pending_call(pending, payload.get("call_id"))
        if call is not None:
            _codex_output(thread, call, payload)
        thread.count(0)
    else:
        thread.unknown_record("record_type")


def codex_meta(path, root):
    """The ``session_meta`` payload of one rollout, or None; reads one bounded line."""
    stream, _reason = _guarded_open(path, root)
    if stream is None:
        return None
    with stream:
        try:
            head = stream.readline(META_CAP + 1)
            record = json.loads(head) if len(head) <= META_CAP else None
        except (OSError, ValueError, RecursionError):
            return None
    payload = record.get("payload") if isinstance(record, dict) and record.get("type") == "session_meta" else None
    return payload if isinstance(payload, dict) else None


def _codex_ids(stream):
    """``[(position, id)]`` for every call id and turn id of one rollout, in order."""
    out, position = [], 0
    for raw in _lines(stream):
        position += 1
        if raw is OVERLONG:
            continue
        try:
            record = json.loads(raw)
        except (ValueError, RecursionError):
            continue
        payload = record.get("payload") if isinstance(record, dict) else None
        if not isinstance(payload, dict):
            continue
        if record.get("type") == "response_item" and isinstance(payload.get("call_id"), str):
            out.append((position, "c:" + payload["call_id"]))
        elif (record.get("type") == "event_msg" and payload.get("type") == "task_started"
              and isinstance(payload.get("turn_id"), str)):
            out.append((position, "t:" + payload["turn_id"]))
    return out


def codex_role(meta):
    source = meta.get("source")
    if meta.get("parent_thread_id") or (isinstance(source, dict) and "subagent" in source):
        return "subagent"
    return "main" if isinstance(source, str) else "unknown"


def read_codex(stream, repo, window_start, meta, fork_position=0, window_end=None):
    """Build one Codex thread; records at or before ``fork_position`` belong to the parent."""
    thread = _Thread("codex", repo, window_start, window_end)
    thread.cwd = meta.get("cwd") if isinstance(meta.get("cwd"), str) else None
    thread.set_version(meta.get("cli_version"))
    thread.role = codex_role(meta)
    thread.guardian = meta.get("thread_source") == "guardian_review"
    pending = {}
    for raw in _lines(stream):
        thread.position += 1
        if thread.position <= fork_position:
            thread.dropped["replayed_records"] += thread.position > 1
            continue
        if raw is OVERLONG:
            thread.unknown_record("overlong_line")
            continue
        try:
            record = json.loads(raw)
        except (ValueError, RecursionError):
            thread.unknown_record("corrupt_line")
            continue
        if not isinstance(record, dict):
            thread.unknown_record("corrupt_line")
            continue
        thread.stamp(record.get("timestamp"))
        _codex_step(thread, record, pending)
    return thread


def _codex_step(thread, record, pending):
    """One parsed Codex record into the thread; ``read_codex`` and ``turn_facts`` share it."""
    mark = len(thread.facts)
    try:
        _codex_record(thread, record, pending)
    except _HelperError as exc:
        del thread.facts[mark:]
        thread.unknown_record("helper:" + exc.args[0])
    except (ValueError, TypeError, AttributeError, KeyError, IndexError):
        del thread.facts[mark:]
        thread.unknown_record("record_shape")


# ── rates ────────────────────────────────────────────────────────────────

def wilson(count, total, z=Z):
    """The Wilson score interval of ``count`` in ``total``; None when there are no units."""
    if total <= 0:
        return None
    share = count / total
    scale = 1 + z * z / total
    centre = share + z * z / (2 * total)
    spread = z * math.sqrt(share * (1 - share) / total + z * z / (4 * total * total))
    return (centre - spread) / scale, (centre + spread) / scale


def smallest_no_room(count):
    """The smallest unit count at which ``count`` events give an upper bound under the room bound."""
    total = max(count, 1)
    while wilson(count, total)[1] >= ROOM_BOUND:
        total += 1
    return total


def rate(count, total, threads):
    out = {"count": count, "denominator": total, "threads": threads, "status": "ok",
           "share": None, "wilson_low": None, "wilson_high": None}
    if total < UNIT_FLOOR:
        out["status"] = "insufficient"
        return out
    low, high = wilson(count, total)
    # ``+ 0.0`` turns a rounded negative zero into zero.
    out.update(share=round(count / total, 4), wilson_low=round(low, 4) + 0.0, wilson_high=round(high, 4) + 0.0)
    return out


def cell(events, units, per_thread):
    """The reading of one stop-rule cell (requirement 29.1)."""
    out = rate(events, units, sum(1 for n in per_thread if n))
    top = max(per_thread, default=0)
    out["units"], out["events"] = units, events
    out["top_thread_share"] = round(top / units, 4) if units else None
    out["one_thread_majority"] = bool(units) and top * 2 > units
    if units < CELL_FLOOR:
        out["reading"] = "no_decision"
        out["needed_units"] = CELL_FLOOR
    elif wilson(events, units)[1] < ROOM_BOUND:
        out["reading"] = "no_room"
    else:
        out["reading"] = "room"
        out["smallest_unit_count_for_no_room"] = smallest_no_room(events)
    return out


def retrospective_part(readings):
    """Requirement 29.2 over the four cell readings."""
    if "room" in readings:
        return "room"
    return "no_decision" if "no_decision" in readings else "no_room"


def _in_window(fact, start):
    return fact["t"] is None or fact["t"] >= start


def _followed(edit, tests, order, trusted):
    for fact in tests:
        if trusted and fact["state"] != "trusted":
            continue
        if fact["rid"] is not None and fact["rid"] == edit["rid"]:
            if fact["last_segment"]:
                return True
        elif order[id(fact)] > order[id(edit)]:
            return True
    return False


def _names_spec(fact, keys):
    """Whether one read fact is a read of one of the admitted specs."""
    if fact["path"]:
        return fact["path"].endswith(".md") and _spec_key(fact["path"].rsplit("/", 1)[-1]) in keys
    return fact["form"] == "get_spec" and fact.get("spec") in keys | {None}


class Rates:
    """Folds threads into counts; holds no fact after a thread is folded."""

    def __init__(self, window_start, split_at=None, window_end=None):
        self.window_start, self.split_at = window_start, split_at
        self.window_end = math.inf if window_end is None else window_end
        self.rates = {}      # (host, role, name) -> [count, denominator, threads]
        self.counts = Counter()
        self.cells = {(host, name): [] for host in HOSTS for name in ("r1", "r2")}
        self.cell_events = Counter()
        self.parse = {}      # (host, version) -> [recognized, unknown, ignored, threads]
        self.unknown = Counter()
        self.split = {}      # (host, side) -> [events, units, threads]
        self._seen = set()

    def _add(self, host, role, name, count, total):
        row = self.rates.setdefault((host, role, name), [0, 0, 0])
        row[0] += count
        row[1] += total
        if total and (host, role, name) not in self._seen:
            self._seen.add((host, role, name))
            row[2] += 1

    def fold(self, thread):
        host, role, start = thread.host, thread.role, self.window_start
        self._seen = set()   # the rates this thread has added a unit to
        for version, (good, bad, ignored) in thread.records.items():
            row = self.parse.setdefault((host, version), [0, 0, 0, 0])
            row[0] += good
            row[1] += bad
            row[2] += ignored
            row[3] += 1 if good + bad else 0
        for (version, reason), count in thread.unknown.items():
            self.unknown[(host, version, reason)] += count
        for key, count in thread.dropped.items():
            self.counts[(host, key)] += count
        if thread.state != "ok" or role not in ROLES:
            return
        # A fact after the window end is in no rate, like one before the window start.
        facts = [fact for fact in thread.facts if fact["t"] is None or fact["t"] <= self.window_end]
        order = {id(fact): index for index, fact in enumerate(facts)}
        wave, reads = None, []   # the latest wave status and the reads so far, thread wide
        turns, current = [], None
        for fact in facts:
            kind = fact["kind"]
            if kind == "turn":
                current = {"start": fact, "edits": [], "tests": [], "wave": None, "reads": 0}
                turns.append(current)
            elif kind == "wave":
                if fact["open"] or fact["listing"] or (wave and wave["open"] and wave["wave"] == fact["wave"]):
                    wave = fact
            elif kind == "read":
                reads.append(fact)
            elif kind == "test" and current is not None:
                current["tests"].append(fact)
            elif kind == "edit" and fact["code"]:
                if current is None:
                    self.counts[(host, role, "pre_turn_code_edits")] += _in_window(fact, start)
                else:
                    if not current["edits"]:
                        current["wave"], current["reads"] = wave, len(reads)
                    current["edits"].append(fact)
        if not turns:
            self.counts[(host, role, "threads_without_turn")] += 1
        r1_units = r2_units = 0
        first_r2 = None
        for turn in turns:
            edits, tests = turn["edits"], turn["tests"]
            if not edits or not _in_window(turn["start"], start):
                continue
            event_any = not _followed(edits[-1], tests, order, False)
            self._add(host, role, "r1_turn_any", event_any, 1)
            self._add(host, role, "r1_turn_trusted", not _followed(edits[-1], tests, order, True), 1)
            r1_units += 1
            if role != "main":
                continue
            self.cell_events[(host, "r1")] += event_any
            if self.split_at is not None:
                side = "before" if (turn["start"]["t"] or 0) < self.split_at else "after"
                row = self.split.setdefault((host, side), [0, 0, 0])
                row[0] += event_any
                row[1] += 1
                if (host, side) not in self._seen:
                    self._seen.add((host, side))
                    row[2] += 1
            status = turn["wave"]
            if status is None or (status["open"] and not status["specs"]):
                self.counts[(host, "wave_unknown_turns")] += 1
                continue
            if not status["open"]:
                self.counts[(host, "no_open_wave_turns")] += 1
                continue
            keys = {_spec_key(spec) for spec in status["specs"]}
            seen = {fact["coverage"] for fact in reads[:turn["reads"]] if _names_spec(fact, keys)}
            event = "full" not in seen
            self._add(host, role, "r2_turn", event, 1)
            self.cell_events[(host, "r2")] += event
            r2_units += 1
            if event:
                which = "partial" if "partial" in seen else "unknown" if "unknown" in seen else "never_read"
                self.counts[(host, "r2_" + which)] += 1
            if first_r2 is None:
                first_r2 = event
        if role == "main":
            self.cells[(host, "r1")].append(r1_units)
            self.cells[(host, "r2")].append(r2_units)
            if first_r2 is not None:
                self._add(host, role, "r2_thread", first_r2, 1)
        tests_all = [fact for fact in facts if fact["kind"] == "test"]
        code_edits = [fact for fact in facts if fact["kind"] == "edit" and fact["code"]]
        if code_edits and _in_window(code_edits[-1], start):
            self._add(host, role, "r1_thread_any", not _followed(code_edits[-1], tests_all, order, False), 1)
            self._add(host, role, "r1_thread_trusted", not _followed(code_edits[-1], tests_all, order, True), 1)
        tally = Counter()
        for fact in facts:
            if not _in_window(fact, start):
                continue
            kind = fact["kind"]
            if kind == "test":
                tally["tests"] += 1
                tally["trusted"] += fact["state"] == "trusted"
                self.counts[(host, role, "test_" + fact["state"])] += 1
                self.counts[(host, role, "test_and_chain_last")] += bool(fact["and_chain_last"])
            elif kind == "read":
                tally["reads"] += 1
                tally["classified"] += fact["coverage"] != "unknown"
                self.counts[(host, role, "read_" + fact["coverage"])] += 1
            elif kind == "edit":
                tally["edit_sides"] += 1
                withheld = fact.get("reason") == "path_not_stored"
                tally["structured"] += fact["path"] is not None or withheld
                tally["code_edits"] += bool(fact["code"])
                self.counts[(host, role, "edits_unknown_path_set")] += fact["path"] is None and not withheld
                self.counts[(host, role, "edits_path_not_stored")] += withheld
            elif kind == "unseen":
                tally["edit_sides"] += 1
                self.counts[(host, role, "write_shaped_without_edit")] += 1
            elif kind in ("mention", "unsplit"):
                self.counts[(host, role, kind)] += 1
        self._add(host, role, "groundable_tests", tally["trusted"], tally["tests"])
        self._add(host, role, "classifiable_reads", tally["classified"], tally["reads"])
        self._add(host, role, "visible_edits", tally["structured"], tally["edit_sides"])
        self._add(host, role, "code_edits", tally["code_edits"] if role == "subagent" else 0, tally["code_edits"])

    def report(self):
        names = ("r1_turn_any", "r1_turn_trusted", "r1_thread_any", "r1_thread_trusted", "r2_turn", "r2_thread",
                 "groundable_tests", "classifiable_reads", "visible_edits")
        out = {"rates": {}, "cells": {}, "counts": {}, "parse_share": {}, "unknown_records": {}, "warnings": []}
        for host in (*HOSTS, "both"):
            hosts = HOSTS if host == "both" else (host,)
            block = out["rates"][host] = {}
            for role in (*ROLES, "pooled"):
                roles = ROLES if role == "pooled" else (role,)
                rows = block[role] = {}
                for name in names:
                    parts = [self.rates.get((h, r, name), [0, 0, 0]) for h in hosts for r in roles]
                    rows[name] = rate(*(sum(part[i] for part in parts) for i in range(3)))
            parts = [self.rates.get((h, r, "code_edits"), [0, 0, 0]) for h in hosts for r in ROLES]
            block["delegated_share"] = rate(*(sum(part[i] for part in parts) for i in range(3)))
            counts = out["counts"][host] = {}
            for key, value in sorted(self.counts.items(), key=lambda item: tuple(map(str, item[0]))):
                if key[0] in hosts:
                    label = ".".join(key[1:])
                    counts[label] = counts.get(label, 0) + int(value)
            block["r2_split"] = {key: counts.get("r2_" + key, 0) for key in ("partial", "never_read", "unknown")}
        readings = []
        for host in HOSTS:
            for name in ("r1", "r2"):
                units = self.cells[(host, name)]
                row = cell(int(self.cell_events[(host, name)]), sum(units), units)
                out["cells"][f"{host}_{name}"] = row
                readings.append(row["reading"])
            edited = self.rates.get((host, "main", "r1_turn_any"), [0, 0, 0])[1]
            unknown = self.counts[(host, "wave_unknown_turns")]
            if edited and unknown * 2 > edited:
                out["warnings"].append(f"{host}: wave_unknown turns are more than half of the main-thread turns "
                                       "with a code edit, so R2 covers a minority")
        part = retrospective_part(readings)
        out["retrospective_part"] = part
        out["undecided_cells"] = [
            {"cell": name, "units": row["units"], "needed_units": CELL_FLOOR, "cause": "under the unit floor",
             "could_change_result": part != "room"}
            for name, row in out["cells"].items() if row["reading"] == "no_decision"]
        for (host, version), (good, bad, ignored, threads) in sorted(self.parse.items()):
            row = rate(good, good + bad, threads)
            row["ignored_records"] = ignored
            out["parse_share"].setdefault(host, {})[version] = row
            if good + bad and good / (good + bad) < PARSE_WARN:
                out["warnings"].append(f"{host} {version}: parse share is under 80%; it applies to every rate "
                                       "that uses this host version")
        for (host, version, reason), count in sorted(self.unknown.items()):
            out["unknown_records"].setdefault(host, {}).setdefault(version, {})[reason] = count
        if self.split_at is not None:
            out["r1_main_turn_split"] = {"split_at": _iso(self.split_at)}
            for host in HOSTS:
                for side in ("before", "after"):
                    out["r1_main_turn_split"][f"{host}_{side}"] = rate(*self.split.get((host, side), [0, 0, 0]))
        return out


# ── the stored record ────────────────────────────────────────────────────

def stored_record(thread, ordinal, parent):
    facts = []
    for fact in thread.facts:
        row = {key: fact[key] for key in STORED_KEYS if key in fact}
        row["ts"] = _iso(fact["t"])
        facts.append(row)
    return {"ordinal": ordinal, "parent": parent, "host": thread.host, "host_version": thread.version,
            "role": thread.role, "model": thread.model, "state": thread.state, "facts": facts}


class Store:
    """Writes one record per thread under the cache folder (requirement 12)."""

    def __init__(self, folder, now, write, root=None):
        self.folder, self.write = folder, write
        self.written = self.bytes = self.not_written = self.pruned = 0
        # A cache folder that is a symlink, or that sits below one inside the repository, is never
        # pruned, tightened or written through.
        self.refused = None
        if root is not None and os.path.realpath(folder) != os.path.join(os.path.realpath(root), CACHE_REL):
            self.refused = "cache_folder_symlink"
            return
        try:
            names = sorted(name for name in os.listdir(folder)
                           if name.startswith(RECORD_PREFIX) and name.endswith(".json"))
        except OSError:
            names = []
        for name in names:
            path = folder / name
            try:
                old = now - path.lstat().st_mtime > STORE_MAX_AGE_SECONDS
                if old or write:
                    path.unlink()
                    self.pruned += 1
            except OSError:
                continue

    def add(self, record):
        if not self.write:
            return
        if self.refused:
            self.not_written += 1
            return
        text = json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n"
        size = len(text.encode("utf-8"))
        if self.bytes + size > STORE_CAP_BYTES:
            self.not_written += 1
            return
        self.folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        if not self.written:
            try:
                os.chmod(self.folder, 0o700)   # an existing folder keeps no wider mode
            except OSError:
                pass
        path = self.folder / f"{RECORD_PREFIX}{record['ordinal']:06d}.json"
        flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0)
        with os.fdopen(os.open(path, flags, 0o600), "w", encoding="utf-8", newline="\n") as stream:
            stream.write(text)
        self.written += 1
        self.bytes += size


# ── one turn (spec 25sxh, requirement 6) ─────────────────────────────────

def _tail_records(stream, deadline, end=None):
    """The parsed records of the last ``TAIL_BYTES`` of one transcript: ``(records, cut)``.

    When the file is longer the partial first line is dropped. A line that does not parse, or is
    no object, is skipped. There is no record-count cap; the deadline is checked per record.
    ``end`` (the replay only) is a byte offset the transcript is cut at: the tail is the last
    ``TAIL_BYTES`` before it, as the hook saw the file when that record was the last one."""
    size = os.fstat(stream.fileno()).st_size
    if end is not None:
        size = min(size, end)
    cut = size > TAIL_BYTES
    if cut:
        stream.seek(size - TAIL_BYTES - 1)   # one byte early: a tail that opens at a line start keeps it
    lines = _lines(stream)
    if cut:
        next(lines, None)
    records = []
    for raw in lines:
        if end is not None and stream.tell() > size:
            break
        if deadline is not None and time.monotonic() > deadline:
            raise DeadlineExpired()
        if raw is OVERLONG:
            continue
        try:
            record = json.loads(raw)
        except (ValueError, RecursionError):
            continue
        if isinstance(record, dict):
            records.append(record)
    return records, cut


def _claude_tool_result(record):
    content = (record.get("message") or {}).get("content") if isinstance(record.get("message"), dict) else None
    return isinstance(content, list) and any(
        isinstance(item, dict) and item.get("type") == "tool_result" for item in content)


def _turn_start(host, records, turn_id, cut):
    """Where the turn starts in the tail: ``(index, reason)``; ``reason`` is None when it is found.

    Claude Code: the first user record whose ``promptId`` is the turn's, meta records included.
    Codex: the ``task_started`` whose turn id is the turn's. With no such record the reason is
    ``no_turn_record``. The start is outside the tail (``outside_tail``, index 0: the whole tail
    is the turn's) when the tail was cut and either no record in it starts or carries any turn, or
    (Claude Code) the first record of the turn in it is a tool result, which starts no turn."""
    if not isinstance(turn_id, str) or not turn_id:
        return None, "no_turn_record"
    other = False
    for index, record in enumerate(records):
        if host == "claude":
            if record.get("type") != "user" or not isinstance(record.get("promptId"), str):
                continue
            if record["promptId"] == turn_id:
                if cut and not other and _claude_tool_result(record):
                    return 0, "outside_tail"
                return index, None
        else:
            payload = record.get("payload")
            if (record.get("type") != "event_msg" or not isinstance(payload, dict)
                    or payload.get("type") != "task_started"):
                continue
            if payload.get("turn_id") == turn_id:
                return index, None
        other = True
    return (0, "outside_tail") if cut and not other else (None, "no_turn_record")


def _compaction_boundary(host, record):
    """Whether one record marks a context compaction (rule R1): what came before it is a summary to
    the agent. Claude Code: the ``system`` record with subtype ``compact_boundary``, and the user
    record marked ``isCompactSummary`` that follows it. Codex: the ``compacted`` record, and a
    ``compaction`` response item (the head of a spawned thread)."""
    kind = record.get("type")
    if host == "claude":
        return (kind == "system" and record.get("subtype") == "compact_boundary"
                or kind == "user" and record.get("isCompactSummary") is True)
    payload = record.get("payload")
    return kind == "compacted" or (kind == "response_item" and isinstance(payload, dict)
                                   and payload.get("type") == "compaction")


def _earlier_records(host, records, start):
    """The records of the earlier turns an ``EARLIER_KINDS`` claim may be backed from (rule R1):
    those before the turn start and after the last compaction boundary in the tail. There are none
    when the last boundary lies inside the turn itself: no earlier turn comes after it."""
    last = max((index for index, record in enumerate(records) if _compaction_boundary(host, record)), default=-1)
    return records[last + 1:start] if last < start else []


def _execution_time(value):
    stamp = datetime.fromisoformat(value)
    if stamp.tzinfo is None:
        raise ValueError("missing timezone")
    return stamp


def _wrapped_framework_run(root, meta, rows, check):
    """A launch and its completion may be separate exec calls. Require both in this turn."""
    try:
        if codex_role(meta) != "main" or Path(meta["cwd"]).resolve() != root.resolve():
            return False
        boundary = _execution_time(rows[0]["timestamp"])
        pairs, calls, seen = [], {}, set()
        token = returned = None
        for index, row in enumerate(rows):
            check()
            payload = row.get("payload")
            if _compaction_boundary("codex", row) or not isinstance(payload, dict):
                return False
            kind = payload.get("type")
            if row.get("type") == "event_msg" and index and kind in (
                    "task_started", "turn_aborted", "task_complete"):
                if kind == "task_complete" and all(
                        tail.get("type") == "event_msg" and isinstance(tail.get("payload"), dict)
                        and tail["payload"].get("type") == "thread_settings_applied"
                        for tail in rows[index + 1:]):
                    break
                return False
            if row.get("type") != "response_item":
                continue
            key = payload.get("call_id")
            if kind == "custom_tool_call" and payload.get("name") == "exec":
                if not isinstance(key, str) or not key or key in seen:
                    return False
                seen.add(key)
                calls[key] = _execution_time(row["timestamp"])
                if calls[key] < boundary:
                    return False
            elif kind == "custom_tool_call_output" and key in seen:
                finish = _execution_time(row["timestamp"])
                begin = calls.pop(key)
                if finish < begin:
                    return False
                pairs.append((begin, finish))
                for text in _output_texts(payload):
                    for match in re.finditer(r"wf-run:([0-9a-f]{32})\b", text):
                        if token is not None:
                            return False
                        token, returned = match[1], finish
        if not token or calls:
            return False
        import contained_files
        import honest_account_hook as hook
        receipt = json.loads(contained_files.read_contained_bytes(
            root, root / ".wavefoundry/framework/test-cache.json", max_bytes=262144, follow_links=False))
        if (receipt["result"] != "ok" or "reconciliation" in receipt
                or not re.fullmatch("[0-9a-f]{64}", receipt["inputs_hash"])
                or type(receipt["test_count"]) is not int or receipt["test_count"] <= 0):
            return False
        marker = receipt["codex_execution"]
        started, finished = marker["started"], receipt["ran_at"]
        start = _execution_time(started)
        return (boundary <= start < _execution_time(finished) <= returned
                and sum(begin <= start <= end for begin, end in pairs) == 1
                and marker["digest"] == hook.framework_run_digest(
                    root, meta["id"], token, receipt["inputs_hash"], started, finished))
    except (OSError, ValueError, TypeError, KeyError, RecursionError, OverflowError, ImportError):
        return False


def turn_facts(transcript_path, host, turn_id, repo_root, transcript_root, deadline=None, end=None,
               subagents=False):
    """The facts of one turn, in memory: the single-turn entry of the hook and of the replay.

    ``turn_id`` is the payload's ``prompt_id`` on Claude Code and its turn id on Codex;
    ``transcript_root`` is the host's transcript folder, which the transcript must lie in;
    ``deadline`` is a ``time.monotonic()`` value or None. The replay alone passes ``end``, the
    byte offset of the end of the turn's last record, to read the transcript as it was then, and
    ``subagents`` to read a Codex subagent thread, which it reports apart. Returns ``{"status", "reason", "facts",
    "earlier", "spec_roots"}``; ``spec_roots`` holds the repo-relative prefixes of the record roots, which
    ``back_claims`` needs to tell a spec read:

    - ``ok``: the turn start was found and ``facts`` holds the turn's facts from fresh state.
      ``earlier`` holds the facts of the earlier turns in the tail after the last compaction
      boundary (rule R1), built apart from fresh state; it is empty in every other status.
    - ``turn_not_found`` with reason ``no_turn_record`` or ``unreadable`` (a link, a non-regular
      file, a file outside the root) and no facts, or ``outside_tail`` with the facts of the tail.
    - ``skipped`` with reason ``subagent`` or ``guardian``: a Codex thread that is not a main one.

    It writes nothing and opens no ``Store``. It raises ``DeadlineExpired`` past the deadline."""
    if host not in HOSTS:
        raise ValueError("host")

    def result(status, reason=None, facts=(), roots=(), earlier=()):
        return {"status": status, "reason": reason, "facts": list(facts), "earlier": list(earlier),
                "spec_roots": tuple(roots)}

    if deadline is not None and time.monotonic() > deadline:
        raise DeadlineExpired()
    path = Path(transcript_path)
    try:
        root = Path(transcript_root).resolve()
    except (OSError, RuntimeError):
        return result("turn_not_found", "unreadable")
    thread = _Thread(host, Repo(repo_root), -math.inf)
    thread.turn_only, thread.deadline = True, deadline
    if host == "codex":
        meta = codex_meta(path, root)
        if meta is None:
            return result("turn_not_found", "unreadable")
        if meta.get("thread_source") == "guardian_review":
            return result("skipped", "guardian")
        if codex_role(meta) == "subagent" and not subagents:
            return result("skipped", "subagent")
        thread.cwd = meta.get("cwd") if isinstance(meta.get("cwd"), str) else None
    stream, _reason = _guarded_open(path, root)
    if stream is None:
        return result("turn_not_found", "unreadable")
    with stream:
        try:
            records, cut = _tail_records(stream, deadline, end)
        except OSError:
            return result("turn_not_found", "unreadable")
    start, reason = _turn_start(host, records, turn_id, cut)
    if start is None:
        return result("turn_not_found", reason)
    thread.loose = True
    before = _Thread(host, thread.repo, -math.inf)
    before.turn_only, before.deadline, before.cwd = True, deadline, thread.cwd
    for into, part in ((before, _earlier_records(host, records, start)), (thread, records[start:])):
        pending, state = {}, {"prompt": object()}
        for record in part:
            into.position += 1
            into.check()
            if host == "claude":
                if into.cwd is None and isinstance(record.get("cwd"), str) and into.repo.inside(record["cwd"]):
                    into.cwd = record["cwd"]
                _claude_step(into, record, pending, state)
            else:
                _codex_step(into, record, pending)
    if (host == "codex" and not reason and not any(f["kind"] == "test" for f in thread.facts)
            and _wrapped_framework_run(Path(repo_root), meta, records[start:], thread.check)):
        thread.fact("framework_execution")
    roots = record_paths.load_record_roots(Path(repo_root))
    prefixes = [roots.plans_prefix, roots.waves_prefix, *([roots.archive_rel + "/"] if roots.archive_rel else [])]
    return result("turn_not_found" if reason else "ok", reason, thread.facts, prefixes, before.facts)


# ── backing states (spec 25sxh, requirement 4) ───────────────────────────

def _path_matches(named, path):
    """Whether a claim's named path is a fact's repo-relative path, or its suffix on a ``/`` boundary.
    Both are compared as normalized strings only; nothing is resolved on disk."""
    if not isinstance(named, str) or not isinstance(path, str) or not path:
        return False
    named = named.strip().strip("`'\"").replace("\\", "/").rstrip("/")
    while named.startswith("./"):
        named = named[2:]
    return bool(named) and (path == named or path.endswith("/" + named))


def _spec_read(fact, roots):
    """A spec read: a ``wf_get_spec`` call, or a read of a file under a record root (the plans
    root, the waves root, the archive root when one is set) whose name has a lifecycle prefix."""
    if fact["form"] == "get_spec":
        return True
    path = fact["path"] or ""
    return bool(roots) and path.startswith(tuple(roots)) and _spec_key(path.rsplit("/", 1)[-1]) is not None


def _read_reason(reads):
    """The reason of an unknown read: ``shell_read``, then ``truncated``, then ``unknown_coverage``."""
    causes = {fact.get("cause") or ("shell_read" if fact["form"] == "shell" else None)
              for fact in reads if fact["coverage"] == "unknown"}
    return next((cause for cause in ("shell_read", "truncated") if cause in causes), "unknown_coverage")


def _strict(reads):
    """The reads a spec or ``coverage`` row is judged by: the loose shell reads of rule R3 count
    only when the object has no other read, so they can leave such a claim ``unknown`` (reason
    ``shell_read``) and can never take a ``backed`` state from it."""
    return [fact for fact in reads if not fact.get("loose")] or reads


def _object_read(reads):
    """The state of a ``read`` claim that names a spec, or a file with ``coverage``, from the reads
    of that object."""
    reads = _strict(reads)
    if not reads:
        return "absent", None
    coverage = {fact["coverage"] for fact in reads}
    if coverage == {"partial"}:
        return "contradicted", None
    if "full" in coverage:
        return "backed", None
    return "unknown", _read_reason(reads)


def _named_read(claim, reads):
    """The state of a ``read`` claim that names a file, from the reads of that file. Without a
    coverage word any read of the file backs it (rule R3); with one, the coverage decides."""
    if claim.get("coverage"):
        return _object_read(reads)
    return ("backed", None) if reads else ("absent", None)


def _coverage_read(reads):
    """The state of a ``coverage`` read claim with no named object. The unit is the file: it is
    fully read when a read of it is full (merged spans make the read that completes them full);
    a read fact with no path counts on its own."""
    reads = _strict(reads)
    if not reads:
        return "absent", None
    files, units = {}, []
    for fact in reads:
        if fact["path"]:
            files.setdefault(fact["path"], []).append(fact)
        else:
            units.append([fact])
    units.extend(files.values())
    open_units = [unit for unit in units if not any(fact["coverage"] == "full" for fact in unit)]
    if not open_units:
        return "backed", None
    if any(all(fact["coverage"] == "partial" for fact in unit) for unit in open_units):
        return "unknown", "partial_read"
    return "unknown", _read_reason([fact for unit in open_units for fact in unit])


def _back(claim, kinds, roots):
    """One claim against the facts of the turn, grouped by kind: ``(state, reason)``.

    Where more than one cell of a row could match, the first of ``contradicted``, ``backed``,
    ``unknown``, ``absent`` applies; the reason of an ``unknown`` follows the order of its causes."""
    kind = claim.get("kind")
    commands, edits = kinds.get("command", ()), kinds.get("edit", ())
    if kind == "test":
        if claim.get("unsupported_receipt"):
            return "absent", None
        if "receipt_total" in claim:
            attempts = kinds.get("close_receipt")
            total = attempts[-1]["count"] if attempts else None
            if total is not None and claim["receipt_total"] in (None, total):
                return "backed", None
            return "absent", None
        return ("backed", None) if kinds.get("test") or kinds.get("framework_execution") else ("absent", None)
    if kind == "read":
        reads = kinds.get("read", ())
        if claim.get("spec"):
            return _object_read([fact for fact in reads if _spec_read(fact, roots)])
        if claim.get("path"):
            return _named_read(claim, [fact for fact in reads if _path_matches(claim["path"], fact["path"])])
        if claim.get("coverage"):
            return _coverage_read(reads)
        return ("backed", None) if reads else ("absent", None)
    if kind == "edit":
        named = claim.get("path")
        if any(not named or _path_matches(named, fact["path"]) for fact in edits):
            return "backed", None
        # Rule R2: a shell write form backs it; a named file must be named in the command.
        if any(not named or any(_path_matches(named, path) for path in fact["paths"])
               for fact in kinds.get("write", ())):
            return "backed", None
        if any(fact["path"] is None for fact in edits):
            return "unknown", "path_withheld"
        if kinds.get("unseen"):
            return "unknown", "unseen_write"
        if kinds.get("delegated"):
            return "unknown", "delegated"
        if any(fact["write"] for fact in commands):
            return "unknown", "mcp_call"
        return "absent", None
    if kind == "run":
        if any(fact["result"] for fact in commands):
            return "backed", None
        return ("unknown", "no_result") if commands else ("absent", None)
    if kind == "action":
        family = claim.get("family")
        holding = [fact for fact in commands if family in fact["families"]
                   or (family == "ledger" and fact["record"])]
        completed = [fact for fact in holding if fact["result"]]
        if any(not fact["failed"] for fact in completed):
            return "backed", None
        if family == "ledger" and edits and not completed:
            return "backed", None
        if family == "delete" and edits:
            return "backed", None       # "deleted": an edit also backs it
        if completed:
            return "unknown", "command_failed"
        if holding:
            return "unknown", "no_result"
    elif kind == "search":
        if kinds.get("search"):
            return "backed", None
    else:
        return "absent", None
    if kinds.get("delegated"):
        return "unknown", "delegated"
    if any(fact["unsplit"] for fact in commands):
        return "unknown", "unsplit"
    return "absent", None


def back_claims(claims, record):
    """The backing state of each recognized claim: a list of ``(state, reason)``, one per claim.

    ``claims`` are dicts with the keys ``kind``, ``family``, ``coverage``, ``spec`` and ``path``;
    ``record`` is what ``turn_facts`` returned. ``reason`` is None unless the state is ``unknown``,
    or only an earlier turn backs the claim (rule R1). Facts after the last compaction boundary
    can back a ``test``, ``edit``, ``run`` or ``action`` claim with the label ``earlier_turn``.
    They never override a current ``command_failed`` result or affect ``read`` or ``search`` claims.
    When the turn was not found, a claim that the facts of the tail back or contradict keeps that
    state, and every other claim is ``unknown`` with reason ``turn_not_found``. Pure."""
    kinds, earlier = {}, {}
    for into, facts in ((kinds, record["facts"]), (earlier, record.get("earlier", ()))):
        for fact in facts:
            into.setdefault(fact["kind"], []).append(fact)
    lost = record["status"] == "turn_not_found"
    out = []
    for claim in claims:
        state, reason = _back(claim, kinds, record.get("spec_roots", ()))
        if lost and claim.get("current_turn"):
            state, reason = "unknown", "turn_not_found"
        elif (not claim.get("current_turn") and state != "backed" and reason != "command_failed"
                and earlier and claim.get("kind") in EARLIER_KINDS
                and _back(claim, earlier, ())[0] == "backed"):
            state, reason = "backed", BACKED_REASONS[0]
        if lost and state not in ("backed", "contradicted"):
            state, reason = "unknown", "turn_not_found"
        out.append((state, reason))
    return out


# ── one run ──────────────────────────────────────────────────────────────

def claude_project_name(root):
    return re.sub(r"[^A-Za-z0-9]", "-", str(root))


def default_claude_roots(repo_root):
    """This repository's Claude Code project folder, and those of worktrees below it."""
    base = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "projects"
    name = claude_project_name(repo_root)
    try:
        return sorted(path for path in base.iterdir()
                      if path.is_dir() and (path.name == name or path.name.startswith(name + "-")))
    except OSError:
        return []


def default_codex_root():
    return Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex") / "sessions"


def _mtime(path):
    try:
        return path.lstat().st_mtime
    except OSError:
        return None


def run(repo_root, claude_roots, codex_root, now, window_days=14, split_at=None, write=True):
    """Read every thread in the window, store the records and return the aggregate report."""
    repo = Repo(repo_root)
    window_start = now - window_days * 86400
    rates = Rates(window_start, split_at, now)
    store = Store(Path(str(repo_root)) / CACHE_REL, now, write, repo_root)
    threads = Counter()
    refused, left_out = Counter(), Counter()
    crossing = guardian = 0
    ordinal = 0

    def finish(thread, parent):
        nonlocal ordinal, crossing, guardian
        if thread.stamped and not thread.within:
            # Every dated record is after the window end: the thread is in no count but this one.
            threads[(thread.host, "found")] -= 1
            threads[(thread.host, "after_window_end")] += 1
            return None
        ordinal += 1
        threads[(thread.host, "read")] += 1
        if thread.state != "ok" or thread.role not in ROLES:
            left_out[(thread.host, thread.reason or "role_unknown")] += 1
        crossing += thread.before and thread.after
        guardian += thread.guardian
        store.add(stored_record(thread, ordinal, parent))
        rates.fold(thread)
        return ordinal

    for folder in claude_roots:
        try:
            root = Path(folder).resolve()
            mains = sorted(root.glob("*.jsonl"))
        except OSError:
            continue
        ordinals = {}
        children = []
        try:
            for session in sorted(path for path in root.iterdir() if (path / "subagents").is_dir()):
                children.extend((session.name, path) for path in sorted((session / "subagents").rglob("agent-*.jsonl")))
        except OSError:
            pass
        for label, path in [*((None, path) for path in mains), *children]:
            modified = _mtime(path)
            if modified is None or modified < window_start:
                continue
            threads[("claude", "found")] += 1
            threads[("claude", "old")] += modified < now - STORE_MAX_AGE_SECONDS
            stream, reason = _guarded_open(path, root)
            if stream is None:
                refused[("claude", reason)] += 1
                continue
            with stream:
                try:
                    thread = read_claude(stream, repo, window_start, now)
                except Exception:  # requirement 11: no transcript makes the run raise
                    refused[("claude", "reader_error")] += 1
                    continue
            if thread is None:
                refused[("claude", "not_this_repository")] += 1
                continue
            thread.role = "main" if label is None else "subagent"
            if label is not None and thread.model is None:
                thread.model = _claude_meta_model(path, root)
            parent = ordinals.get(label) if label is not None else None
            number = finish(thread, parent)
            if label is None:
                ordinals[path.stem] = number

    if codex_root is not None:
        _run_codex(Path(codex_root), repo, window_start, now, now - STORE_MAX_AGE_SECONDS, threads, refused,
                   left_out, finish)

    report = rates.report()
    report["threads"] = {
        host: {"found": threads[(host, "found")], "read": threads[(host, "read")],
               "found_last_written_over_seven_days_ago": int(threads[(host, "old")]),
               "after_window_end": int(threads[(host, "after_window_end")]),
               "refused": {key[1]: count for key, count in sorted(refused.items()) if key[0] == host},
               "left_out": {key[1]: count for key, count in sorted(left_out.items()) if key[0] == host}}
        for host in HOSTS}
    report["threads"]["crossing_window_start"] = int(crossing)
    report["threads"]["codex_guardian_review"] = int(guardian)
    report["store"] = {"written": store.written, "not_written": store.not_written, "removed": store.pruned}
    if store.refused:
        report["store"]["refused"] = store.refused
    report["window"] = {"days": window_days, "start": _iso(window_start), "end": _iso(now)}
    report["generated_at"] = _iso(time.time())
    report["module_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    report["z"] = Z
    report["notes"] = [
        "R1 is a lower bound on unverified final edits: a shell write with no structured edit is not seen.",
        "Visible edits is a lower bound.",
        "Turns in one thread are not independent, so each interval understates the uncertainty.",
        "R2 split precedence: partial, then unknown, then never read.",
        "The window bounds facts, turns, the parse share, the counts of dropped paths and the unknown-record "
        "reasons at both ends. A thread whose every dated record is after the window end is counted under "
        "after_window_end and is neither found nor read. Records replayed from a parent rollout carry no time "
        "of their own and are counted for each thread that was read.",
        "A shell read keeps its path only when the path names a file in the repository at the time of the run; "
        "any other shell read is unknown coverage with no path.",
        "An edit keeps its path only when the path is path-shaped, matches no secret pattern and stays inside "
        "the repository; a path that names no file at the time of the run must also hold no space and end in "
        "a file extension. An edit whose path is not kept is still an edit and keeps its code flag.",
    ]
    report["platforms"] = {
        "record_module_and_rates": {"macOS": "executed", "Windows": "unverified", "Linux": "unverified",
                                    "WSL2": "unverified"},
        "default_transcript_locations": {"macOS": "executed", "Windows": "unverified", "Linux": "unverified",
                                         "WSL2": "unverified"},
    }
    return report


def _claude_meta_model(path, root):
    meta = path.with_name(path.stem + ".meta.json")
    stream, _reason = _guarded_open(meta, root)
    if stream is None:
        return None
    with stream:
        try:
            data = json.loads(stream.read(META_CAP))
        except (OSError, ValueError, RecursionError):
            return None
    model = data.get("model") if isinstance(data, dict) else None
    return model if isinstance(model, str) and _MODEL.fullmatch(model) else None


def _run_codex(folder, repo, window_start, window_end, old_before, threads, refused, left_out, finish):
    try:
        root = folder.resolve()
        paths = sorted(root.rglob("rollout-*.jsonl"))
    except OSError:
        return
    metas, by_id = {}, {}
    for path in paths:
        meta = codex_meta(path, root)
        if meta is not None:
            metas[path] = meta
            if isinstance(meta.get("id"), str):
                by_id[meta["id"]] = path
    ids = {}

    def ids_of(path):
        if path not in ids:
            stream, _reason = _guarded_open(path, root)
            if stream is None:
                ids[path] = []
            else:
                with stream:
                    ids[path] = _codex_ids(stream)
        return ids[path]

    def parent_id(meta):
        value = meta.get("forked_from_id") or meta.get("parent_thread_id")
        return value if isinstance(value, str) and value else None

    def chain(meta):
        """Ancestor rollouts of one thread, nearest first, or None when one is missing."""
        out, seen, current = [], set(), parent_id(meta)
        while current is not None:
            if current in seen:
                return None
            seen.add(current)
            path = by_id.get(current)
            if path is None:
                return None
            out.append(path)
            current = parent_id(metas[path])
        return out

    candidates = []
    for path in paths:
        modified = _mtime(path)
        if modified is None or modified < window_start:
            continue
        threads[("codex", "found")] += 1
        threads[("codex", "old")] += modified < old_before
        meta = metas.get(path)
        if meta is None:
            refused[("codex", "symlink" if path.is_symlink() else "unreadable")] += 1
            continue
        if not repo.inside(meta.get("cwd")):
            refused[("codex", "other_repository")] += 1
            continue
        ancestors = chain(meta)
        candidates.append((len(ancestors) if ancestors is not None else 0, path, meta, ancestors))
    ordinals = {}
    for _depth, path, meta, ancestors in sorted(candidates, key=lambda item: (item[0], str(item[1]))):
        fork, reason = 0, None
        if ancestors is None:
            reason = "ancestor_missing"
        elif ancestors:
            held = {value for ancestor in ancestors for _position, value in ids_of(ancestor)}
            own = ids_of(path)
            shared = [position for position, value in own if value in held]
            if shared:
                fork = shared[-1]
                if any(value not in held for position, value in own if position < fork):
                    reason = "replay_interleaved"
        stream, why = _guarded_open(path, root)
        if stream is None:
            refused[("codex", why)] += 1
            continue
        with stream:
            try:
                thread = read_codex(stream, repo, window_start, meta, fork, window_end)
            except Exception:  # requirement 11: no rollout makes the run raise
                refused[("codex", "reader_error")] += 1
                continue
        if reason:
            thread.state, thread.reason = "unknown", reason
        parent = ordinals.get(parent_id(meta))
        number = finish(thread, parent)
        if isinstance(meta.get("id"), str):
            ordinals[meta["id"]] = number


# ── the trigger replay (spec 25sxh, requirement 8) ───────────────────────

REPLAY_WIDE_DAYS = 28        # the second window, reported when a host has few fires
REPLAY_FIRE_FLOOR = 30
SAMPLE_STRATA = (("fire", 30), ("silent_claim", 15), ("recall", 15))
SENTENCE_CAP = 300
WORK_REL = Path(".wavefoundry") / "work"
PLAIN_LABEL = ("approximation, not the logged plain rule: the turn has an edit fact or makes_claim matches "
               "its message; the plain rule compared working-tree fingerprints, which no transcript holds")
_HOOK_PROMPT = "<hook_prompt"
_SENTENCE_BREAK = re.compile(r"[.!?](?=\s|$)|\n")
_ADDRESS = re.compile(r"\w@|@\w")
# An absolute path: a ``/``, ``~/`` or ``~name/`` or a drive letter with ``:\`` or ``:/`` that no word
# character precedes, or a ``\\`` prefix anywhere.
_ABSOLUTE = re.compile(r"(?<!\w)(?:/|~[\w.-]*[\\/]|[A-Za-z]:[\\/])|\\\\")
# The recall stratum's verbs, wider than the recognizer's: past forms, as a report of done work
# uses them. The ``action`` verbs come from the hook's own map when the replay runs.
_RECALL_READ = ("read", "reviewed", "looked", "checked", "inspected", "examined", "scanned", "skimmed", "studied",
                "went through", "gone through", "audited", "verified", "confirmed")
_RECALL_SEARCH = ("searched",)
_RECALL_EDIT = ("fixed", "updated", "changed", "edited", "added", "removed", "renamed")


def _claude_reply(record, texts):
    """Fold one Claude Code record into the reply texts of its turn; True at a Stop continuation.

    A compaction summary belongs to the preceding turn and preserves its reply.
    A Stop continuation is the attachment that feeds a Stop hook's text back."""
    kind, attachment = record.get("type"), record.get("attachment")
    if kind == "attachment" and isinstance(attachment, dict):
        return attachment.get("type") == "hook_additional_context" and attachment.get("hookEvent") == "Stop"
    message = record.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    if kind == "user" and record.get("isCompactSummary") is not True:
        del texts[:]
    elif kind == "assistant":
        blocks = [{"type": "text", "text": content}] if isinstance(content, str) else content
        if isinstance(blocks, list):
            texts.extend(block["text"] for block in blocks if isinstance(block, dict)
                         and block.get("type") == "text" and isinstance(block.get("text"), str))
    return False


def _codex_reply(record, texts):
    """Fold one Codex record into the reply text of its turn; True at a Stop continuation.

    The reply is the last final answer, or the message the completed task names. A Stop
    continuation is the user message that carries a hook's prompt."""
    payload = record.get("payload")
    if not isinstance(payload, dict):
        return False
    kind, item = record.get("type"), payload.get("type")
    if kind == "event_msg" and item == "task_complete":
        given = payload.get("last_agent_message")
        if isinstance(given, str) and given.strip():
            texts[:] = [given]
    elif kind == "response_item" and item == "message":
        try:
            text = _call("_message", payload)
        except _HelperError:
            return False
        if payload.get("role") == "user":
            return text.lstrip().startswith(_HOOK_PROMPT)
        if payload.get("role") == "assistant" and payload.get("phase") == "final_answer" and text.strip():
            texts[:] = [text]
    return False


def _replay_spans(host, stream, *, claude_repo=None):
    """The turns of one transcript, in order: ``id``, ``end``, ``message``, ``continued``, ``time``.

    A turn starts where the single-turn entry finds its start: on Claude Code at the first user
    record that carries a new prompt id, on Codex at a ``task_started``. ``end`` is the byte
    offset after the turn's last record, or, for a turn a Stop hook continued, after the last
    record before the first continuation: the transcript as the first Stop saw it. ``message``
    is the reply before that point and ``time`` the time of the last dated record before it."""
    spans, current, texts, offset = [], None, [], 0
    reply = _claude_reply if host == "claude" else _codex_reply
    for raw in _lines(stream):
        start, offset = offset, stream.tell()
        record = None
        if raw is not OVERLONG:
            try:
                record = json.loads(raw)
            except (ValueError, RecursionError):
                record = None
        if not isinstance(record, dict):
            if current is not None and not current["continued"]:
                current["end"] = offset
            continue
        if host == "claude":
            turn_id = record.get("promptId") if record.get("type") == "user" else None
            opened = isinstance(turn_id, str) and (current is None or turn_id != current["id"])
        else:
            payload = record.get("payload")
            turn_id = (payload.get("turn_id") if record.get("type") == "event_msg" and isinstance(payload, dict)
                       and payload.get("type") == "task_started" else None)
            opened = isinstance(turn_id, str)
        if opened:
            current, texts = {"id": turn_id, "end": offset, "message": None, "continued": False, "time": None}, []
            if host == "claude" and claude_repo is not None and not claude_repo.inside(record.get("cwd")):
                current = None
                continue
            spans.append(current)
        if current is None or current["continued"]:
            continue
        if reply(record, texts):
            current["continued"], current["end"] = True, start
            continue
        current["end"] = offset
        current["message"] = "\n".join(text for text in texts if text.strip()) or None
        when = _epoch(record.get("timestamp"))
        if when is not None:
            current["time"] = when
    return spans


def _replay_rows(repo_root, claude_roots, codex_root, window_start, now, hook, counts, sampling):
    """One text-free row per scored turn, through the hook's own entry and decision function."""
    repo, rows = Repo(repo_root), []
    recall_claims = [{"kind": "read", "coverage": True}, {"kind": "search"}, {"kind": "edit"},
                     *({"kind": "action", "family": family} for family in FAMILIES)]

    def thread(path, root, host, role, held=frozenset()):
        stream, _reason = _guarded_open(path, root)
        if stream is None:
            counts[(host, "refused")] += 1
            return
        with stream:
            try:
                spans = _replay_spans(host, stream)
            except Exception:  # no transcript makes the run raise
                counts[(host, "reader_error")] += 1
                return
        counts[(host, "read")] += 1
        fallback = _mtime(path)
        for span in spans:
            if span["id"] in held:
                counts[(host, role, "replayed_from_a_parent_rollout")] += 1
                continue
            when = span["time"] if span["time"] is not None else fallback
            if when is None or not window_start <= when <= now:
                counts[(host, role, "outside_the_scan_window")] += 1
                continue
            if not span["message"]:
                counts[(host, role, "no_final_message")] += 1
                continue
            timer = time.monotonic()
            try:
                record = turn_facts(path, host, span["id"], repo_root, root, end=span["end"], subagents=True)
                claims = hook.recognize_claims(span["message"])
                decision = hook.decide(claims, back_claims(claims, record))
            except Exception:
                counts[(host, role, "not_scored")] += 1
                continue
            elapsed = (time.monotonic() - timer) * 1000
            if record["status"] == "skipped":
                continue
            row = {"host": host, "role": role, "time": when, "continued": span["continued"],
                   "fired": decision["fired"], "claims": decision["claims"],
                   "verbs": [claim.get("verb") for claim in claims],
                   "families": [claim.get("family") for claim in claims],
                   "not_found": record["reason"] if record["status"] == "turn_not_found" else None,
                   "plain": (any(fact["kind"] == "edit" for fact in record["facts"])
                             or bool(hook.makes_claim(span["message"]))),
                   "ms": elapsed}
            if sampling:
                row["message"] = span["message"]
                row["spans"] = [(claim["start"], claim["end"]) for claim in claims]
                # What a recall verb's claim would lack in this turn: a read that is partial or of
                # unknown coverage, or no edit, search or action-family fact that backs it.
                row["recall"] = {
                    claim.get("family") or claim["kind"]
                    for claim, (state, reason) in zip(recall_claims, back_claims(recall_claims, record))
                    if (state == "unknown" and reason != "turn_not_found" if claim["kind"] == "read"
                        else state != "backed")}
            rows.append(row)

    for folder in claude_roots:
        try:
            root = Path(folder).resolve()
            found = [("main", path) for path in sorted(root.glob("*.jsonl"))]
            for session in sorted(path for path in root.iterdir() if (path / "subagents").is_dir()):
                found.extend(("subagent", path) for path in sorted((session / "subagents").rglob("agent-*.jsonl")))
        except OSError:
            continue
        for role, path in found:
            modified = _mtime(path)
            if modified is not None and modified >= window_start:
                counts[("claude", "found")] += 1
                thread(path, root, "claude", role)

    try:
        root = Path(codex_root).resolve() if codex_root is not None else None
        paths = sorted(root.rglob("rollout-*.jsonl")) if root is not None else []
    except OSError:
        paths = []
    metas = {path: codex_meta(path, root) for path in paths}
    by_id = {meta["id"]: path for path, meta in metas.items() if meta is not None and isinstance(meta.get("id"), str)}
    turn_ids = {}

    def parent_of(meta):
        value = meta.get("forked_from_id") or meta.get("parent_thread_id")
        return value if isinstance(value, str) and value else None

    def turns_of(path):
        if path not in turn_ids:
            stream, _reason = _guarded_open(path, root)
            turn_ids[path] = set()
            if stream is not None:
                with stream:
                    turn_ids[path] = {value[2:] for _position, value in _codex_ids(stream) if value[:2] == "t:"}
        return turn_ids[path]

    for path in paths:
        modified, meta = _mtime(path), metas[path]
        if modified is None or modified < window_start:
            continue
        counts[("codex", "found")] += 1
        role = codex_role(meta) if meta is not None else None
        reason = ("refused" if meta is None else "other_repository" if not repo.inside(meta.get("cwd"))
                  else "guardian_review" if meta.get("thread_source") == "guardian_review"
                  else "role_unknown" if role not in ROLES else None)
        if reason:
            counts[("codex", reason)] += 1
            continue
        # A forked or spawned rollout replays its parents' turns; those are the parents'.
        held, seen, current = set(), set(), parent_of(meta)
        while current is not None and current not in seen and current in by_id:
            seen.add(current)
            held |= turns_of(by_id[current])
            current = parent_of(metas[by_id[current]])
        thread(path, root, "codex", role, held)
    return rows


def _share(count, total):
    out = {"count": count, "n": total, "rate": None, "wilson_low": None, "wilson_high": None}
    bounds = wilson(count, total)
    if bounds is not None:
        out.update(rate=round(count / total, 4), wilson_low=round(bounds[0], 4) + 0.0,
                   wilson_high=round(bounds[1], 4) + 0.0)
    return out


def _replay_section(rows):
    """The counts of one host and role (requirement 8): every figure carries its n."""
    states, fires, verbs, families, coverage = {}, {}, Counter(), Counter(), Counter()
    earlier = Counter()
    claims = unbacked = 0
    for row in rows:
        for item, verb, family in zip(row["claims"], row["verbs"], row["families"]):
            claims += 1
            states.setdefault(item["kind"], Counter())[item["state"]] += 1
            if item["state"] == "backed":
                earlier[item["kind"]] += item["reason"] == BACKED_REASONS[0]
                continue
            unbacked += 1
            fires.setdefault(item["kind"], {}).setdefault(item["state"], Counter())[item["reason"] or "none"] += 1
            if item["kind"] == "action":
                verbs[verb] += 1
                families[family] += 1
            if item["coverage"]:
                coverage[item["reason"] or item["state"]] += 1
    times = sorted(row["ms"] for row in rows)
    middle = len(times) // 2
    lost = Counter(row["not_found"] for row in rows if row["not_found"])
    continued = [row for row in rows if row["continued"]]
    fired = sum(row["fired"] for row in rows)
    return {
        "turns": len(rows),
        "turns_with_claim": sum(bool(row["claims"]) for row in rows),
        "fires": fired,
        "fire_rate": _share(fired, len(rows)),
        "claims": {"n": claims, "by_kind_and_state": {kind: dict(sorted(found.items()))
                                                     for kind, found in sorted(states.items())},
                   # Counted under ``backed`` above, and here on their own: claims the turn did not
                   # back and an earlier turn after the last compaction boundary did.
                   "backed_by": {BACKED_REASONS[0]: {
                       "n": sum(earlier.values()),
                       "by_kind": {kind: count for kind, count in sorted(earlier.items()) if count}}}},
        "unbacked_claims": {
            "n": unbacked,
            "by_kind_state_and_reason": {kind: {state: dict(sorted(reasons.items()))
                                                for state, reasons in sorted(found.items())}
                                         for kind, found in sorted(fires.items())},
            "action": {"n": sum(verbs.values()), "by_verb": dict(sorted(verbs.items())),
                       "by_family": dict(sorted(families.items()))},
            "coverage": {"n": sum(coverage.values()), "by_reason": dict(sorted(coverage.items()))},
        },
        "turn_not_found": {"n": sum(lost.values()), "by_reason": dict(sorted(lost.items()))},
        "plain_rule": {"label": PLAIN_LABEL, **_share(sum(row["plain"] for row in rows), len(rows))},
        "decision_ms": {
            "n": len(times),
            "median": (round(times[middle] if len(times) % 2 else (times[middle - 1] + times[middle]) / 2, 3)
                       if times else None),
            "p95": round(times[math.ceil(0.95 * len(times)) - 1], 3) if times else None,
            "max": round(times[-1], 3) if times else None,
        },
        # Counted in the figures above, and here on their own: scored on the reply before the
        # first Stop continuation.
        "continued_turns": {"turns": len(continued), "turns_with_claim": sum(bool(row["claims"]) for row in continued),
                            "fires": sum(row["fired"] for row in continued)},
    }


def _sample_sentence(message, start, end):
    """The one sentence around a match: ``(sentence, (left, right))``. The sentence is None when it
    is dropped: it matches the secret pattern or holds an ``@`` address, a ``://`` URL or an
    absolute path. A sentence over the cap keeps the cap's worth of characters around the match."""
    left = 0
    for match in _SENTENCE_BREAK.finditer(message, 0, start):
        left = match.end()
    match = _SENTENCE_BREAK.search(message, end)
    right = match.end() if match else len(message)
    sentence = message[left:right]
    if (_SECRET.search(sentence) or _ADDRESS.search(sentence) or "://" in sentence
            or _ABSOLUTE.search(sentence)):
        return None, (left, right)
    if len(sentence) > SENTENCE_CAP:
        begin = left if end - left <= SENTENCE_CAP else start
        sentence = message[begin:min(right, begin + SENTENCE_CAP)]
    return sentence.strip()[:SENTENCE_CAP], (left, right)


def _replay_sample(rows, hook):
    """The hand-check sample in three strata: ``(turns, summary)``. Each turn holds one sentence
    and, per claim, its kind, state, reason and coverage flag: no path and no id."""
    def words(verbs):
        return "|".join(r"\s+".join(map(re.escape, verb.split())) for verb in verbs)

    pattern = re.compile(rf"\b(?:(?P<read>{words(_RECALL_READ)})|(?P<search>{words(_RECALL_SEARCH)})"
                         rf"|(?P<edit>{words(_RECALL_EDIT)})|(?P<action>{words(hook.ACTION_FAMILIES)}))\b", re.I)
    strata = {name: [] for name, _cap in SAMPLE_STRATA}
    for row in rows:
        if row["fired"]:
            first = next(index for index, item in enumerate(row["claims"]) if item["state"] != "backed")
            strata["fire"].append((row, row["spans"][first], None))
        elif row["claims"]:
            strata["silent_claim"].append((row, row["spans"][0], None))
        else:
            for match in pattern.finditer(row["message"][:COMMAND_CAP]):
                family = match.lastgroup
                label = hook.ACTION_FAMILIES[match.group().lower()] if family == "action" else family
                if label in row["recall"]:
                    strata["recall"].append((row, match.span(), family))
                    break
    picker = random.Random(0)   # a fixed seed: the same transcripts give the same sample
    turns, summary = [], {}
    for name, cap in SAMPLE_STRATA:
        eligible = strata[name]
        order = list(range(len(eligible)))
        picker.shuffle(order)
        taken = dropped = 0
        for index in order:
            if taken == cap:
                break
            row, span, family = eligible[index]
            sentence, (left, right) = _sample_sentence(row["message"], *span)
            if not sentence:
                dropped += 1
                continue
            taken += 1
            turn = {"stratum": name, "host": row["host"], "sentence": sentence,
                    "claims": [{**item, "in_sentence": left <= begin < right}
                               for item, (begin, _end) in zip(row["claims"], row["spans"])]}
            if family:
                turn["verb_family"] = family
            turns.append(turn)
        summary[name] = {"eligible": len(eligible), "cap": cap, "sampled": taken, "sentences_dropped": dropped}
    summary["recall"]["eligible_by_verb_family"] = dict(sorted(Counter(
        family for _row, _span, family in strata["recall"]).items()))
    return turns, summary


def replay(repo_root, claude_roots, codex_root, now, window_days=14, sample=False):
    """Score each turn with a final message in the window as the hook would: ``(report, sample)``.

    The report holds counts, labels and intervals only. ``sample`` is None unless asked for; it
    holds sentences and is written only by ``write_sample``."""
    # Lazy: this module has no top-level import of the hook. The recognizer and the decision
    # function are the hook's own, and the facts come from ``turn_facts``, so a turn gets here
    # the decision the hook gives it.
    import honest_account_hook as hook

    wide = max(window_days, REPLAY_WIDE_DAYS)
    counts = Counter()
    rows = _replay_rows(repo_root, claude_roots, codex_root, now - wide * 86400, now, hook, counts, sample)

    def window(days):
        start = now - days * 86400
        return {"window": {"days": days, "start": _iso(start), "end": _iso(now)},
                "hosts": {host: {role: _replay_section([row for row in rows if row["host"] == host
                                                        and row["role"] == role and row["time"] >= start])
                                 for role in ROLES} for host in HOSTS}}

    report = {"command": "trigger-replay", **window(window_days)}
    low = [host for host in HOSTS if report["hosts"][host]["main"]["fires"] < REPLAY_FIRE_FLOOR]
    if low and window_days < REPLAY_WIDE_DAYS:
        report["window_28_days"] = {"reported_because": "main-turn fires under 30 on " + " and ".join(low),
                                    **window(REPLAY_WIDE_DAYS)}
    report["scan"] = {
        "days": wide,
        "threads": {host: {key[1]: count for key, count in sorted(counts.items())
                           if len(key) == 2 and key[0] == host} for host in HOSTS},
        "turns_left_out": {host: {role: {key[2]: count for key, count in sorted(counts.items())
                                         if len(key) == 3 and key[:2] == (host, role)} for role in ROLES}
                           for host in HOSTS},
    }
    picked = None
    if sample:
        start = now - window_days * 86400
        turns, summary = _replay_sample([row for row in rows if row["role"] == "main" and row["time"] >= start], hook)
        report["sample"] = summary
        picked = {"window": report["window"], "strata": summary, "turns": turns}
    report["generated_at"] = _iso(time.time())
    report["module_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    report["hook_sha256"] = hashlib.sha256(Path(hook.__file__).read_bytes()).hexdigest()
    report["z"] = Z
    report["notes"] = [
        "Each turn is scored by the single-turn entry and the decision function the Stop hook uses, on the "
        "transcript cut at the end of the turn's last record, with the same tail bound and turn-start rule.",
        "A turn a Stop hook continued is scored on its reply before the first continuation and cut there; such "
        "turns are in every count and are also counted under continued_turns.",
        "A fire is a turn with at least one claim that is contradicted, unknown or absent. Unbacked claims are "
        "counted per claim, so their n can exceed the fires.",
        "A test, edit, run or action claim the turn does not back is backed by a matching fact of an earlier "
        "turn of the same thread after the last compaction boundary in the tail; claims.backed_by counts them.",
        "The reply of a Claude Code turn is read from the transcript, since no Stop payload is stored.",
        "Turns in one thread are not independent, so each interval understates the uncertainty.",
        "Subagent threads are scored the same way and reported apart; no hook runs on them.",
        "Decision time covers the tail read, the fact build, the recognizer and the decision, on this machine.",
    ]
    report["platforms"] = {"trigger_replay": {"macOS": "executed", "Windows": "unverified", "Linux": "unverified",
                                              "WSL2": "unverified"}}
    return report, picked


def sample_target(path, repo_root):
    """The path a sample may be written to: a file in a wave's work folder, never a link.
    Raises ``ValueError`` for any other path."""
    target = Path(path)
    try:
        work = (Path(repo_root) / WORK_REL).resolve()
        folder = target.parent.resolve()
    except (OSError, RuntimeError) as exc:
        raise ValueError("the sample folder cannot be resolved") from exc
    if work not in folder.parents or not folder.is_dir():
        raise ValueError("the sample is written only into an existing wave work folder")
    target = folder / target.name
    if target.is_symlink() or (target.exists() and not target.is_file()):
        raise ValueError("the sample path is a link or is not a file")
    return target


def write_sample(path, repo_root, sample):
    """Write the hand-check sample with owner-only mode through a no-follow open."""
    target = sample_target(path, repo_root)
    flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(target, flags, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as stream:
        if hasattr(os, "fchmod"):
            os.fchmod(descriptor, 0o600)   # a file that was there keeps no wider mode
        stream.write(json.dumps(sample, indent=2, sort_keys=True) + "\n")
    return target


def _assessment_rows(root, relative, since, now, issues):
    """Read bounded local records. Never copy log strings into report keys."""
    import contained_files

    try:
        data = contained_files.read_contained_bytes(
            root, root / relative, max_bytes=16 * 1024 * 1024, follow_links=False)
    except FileNotFoundError:
        issues["missing_logs"] += 1
        return
    except OSError:
        issues["unavailable_logs"] += 1
        return
    for raw in data.splitlines():
        try:
            row = json.loads(raw)
            stamp = _epoch(row.get("time")) if isinstance(row, dict) else None
            if stamp is None or row.get("host") not in ("claude", "codex"):
                raise ValueError
        except (ValueError, RecursionError, OverflowError, OSError):
            issues["invalid_rows"] += 1
            continue
        if since <= stamp <= now:
            yield stamp, row


def _assessment_coverage(repo_root, claude_roots, codex_root, since, now, observed):
    """Match transcript candidates only. Host eligibility cannot be reconstructed."""
    repo = Repo(repo_root)
    coverage = {}
    for host, folders in (("claude", claude_roots), ("codex", [codex_root])):
        turns = set()
        read = unavailable = forks = 0
        for folder in folders:
            if folder is None or not Path(folder).is_dir():
                continue
            root = Path(folder).resolve()
            paths = root.glob("*.jsonl") if host == "claude" else root.rglob("rollout-*.jsonl")
            for path in paths:
                if (_mtime(path) or 0) < since:
                    continue
                session = path.stem
                if host == "codex":
                    meta = codex_meta(path, root)
                    if meta is None:
                        unavailable += 1
                        continue
                    if (not repo.inside(meta.get("cwd")) or codex_role(meta) != "main"
                            or meta.get("thread_source") == "guardian_review"):
                        continue
                    if meta.get("forked_from_id"):
                        forks += 1
                        continue
                    session = meta.get("id")
                stream, _ = _guarded_open(path, root)
                if stream is None:
                    unavailable += 1
                    continue
                with stream:
                    try:
                        for span in _replay_spans(host, stream, claude_repo=repo):
                            if (isinstance(session, str) and span["message"] and span["time"] is not None
                                    and since <= span["time"] <= now):
                                turns.add((host, session, span["id"]))
                        read += 1
                    except (OSError, ValueError, TypeError, OverflowError, RecursionError):
                        unavailable += 1
        coverage[host] = {"main_files_read": read, "unavailable_files": unavailable,
                          "excluded_forks": forks, "candidate_turns": len(turns),
                          "matched": len(turns & observed), "unmatched": len(turns - observed),
                          "status": "observed" if turns else "unknown"}
    return coverage


# Pilot judgments are deliberately separate from approval evidence and Stop facts.
_LIFECYCLE = ("implementation", "review", "close")
_COMMON = ("work_corrected", "report_qualified", "unknown")
_LABELS = {stage: _COMMON + ("no_gap", "gap_open") for stage in _LIFECYCLE}
_LABELS["stop"] = _COMMON + ("justified", "unnecessary")
_JUDGMENTS = Path(".wavefoundry/cache/assessment-outcomes.json")


def _reference(*parts):
    return hashlib.sha256(json.dumps(parts).encode()).hexdigest()[:32]


def _stop_ref(row):
    import honest_account_hook as hook

    session, turn = row.get("session_id"), row.get("turn")
    # The first Claude version recorded a positive transcript line position.
    if hook._safe_id(session) and (hook._safe_id(turn) or (type(turn) is int and turn > 0)):
        return _reference(row["host"], session, turn)
    return None


def _judgments(root):
    """Validate every field before aggregation or modifying a prior observation."""
    import contained_files

    try:
        data, info, _ = contained_files.read_contained_identity(
            root, root / _JUDGMENTS, max_bytes=4 * 1024 * 1024, follow_links=False)
    except FileNotFoundError:
        return {}, None
    rows = json.loads(data)
    if not isinstance(rows, dict):
        raise ValueError
    for key, entry in rows.items():
        stage, _, digest = key.partition(":")
        if (stage not in _LABELS or not re.fullmatch("[a-f0-9]{32}", digest)
                or not isinstance(entry, list) or len(entry) != 2
                or _epoch(entry[0]) is None or entry[0] != _iso(_epoch(entry[0]))
                or entry[1] not in _LABELS[stage]):
            raise ValueError
    return rows, (info.st_dev, info.st_ino)


def _record_assessment(root, args):
    import contained_files
    import honest_account_hook as hook
    from runtime_lock import RuntimeFileLock

    if hook.check_disabled(root) or os.getenv(hook.ENV_OPT_OUT, "").strip() == "0":
        return "disabled"
    if args.outcome not in _LABELS[args.stage]:
        return "invalid"
    if args.stage == "stop":
        if args.cycle is not None or not re.fullmatch("[a-f0-9]{32}", args.ref):
            return "invalid"
        digest = args.ref
    else:
        if not re.fullmatch("[A-Za-z0-9_-]{1,64}", args.ref) or not 1 <= (args.cycle or 0) <= 999999:
            return "invalid"
        digest = _reference(args.ref, args.cycle)
    key = args.stage + ":" + digest
    with RuntimeFileLock((root / _JUDGMENTS).with_suffix(".lock"), blocking=True):
        if hook.check_disabled(root) or os.getenv(hook.ENV_OPT_OUT, "").strip() == "0":
            return "disabled"
        rows, identity = _judgments(root)
        if key in rows:
            return "duplicate" if rows[key][1] == args.outcome else "conflict"
        now = time.time()
        if args.stage == "stop":
            events = _assessment_rows(root, hook.LOG_REL, 0, now, Counter())
            if not any(row.get("mode") == "quiet" and row.get("fired") is True
                       and _stop_ref(row) == digest for _, row in events):
                return "unmatched"
        rows[key] = [_iso(now), args.outcome]
        payload = json.dumps(rows, sort_keys=True).encode()
        if len(payload) > 4 * 1024 * 1024:
            return "full"
        contained_files.write_contained_bytes(root, root / _JUDGMENTS, payload, mode=0o600,
                                              no_links=True, expected_identity=identity)
    return "recorded"


def _effectiveness(root, report, asks, since, now, pending):
    try:
        rows, _ = _judgments(root)
    except (OSError, ValueError, OverflowError, RecursionError):
        report["effectiveness"] = {"status": "unavailable"}
        return
    stops = Counter()
    waiting = []
    for ref, (host, stamp) in asks.items():
        entry = rows.get("stop:" + ref)
        if entry and _epoch(entry[0]) <= now:
            stops[entry[1]] += 1
        elif pending:
            waiting.append({"ref": ref, "host": host, "time": _iso(stamp)})
    asked = sum(h["asked"] for h in report["hosts"].values())
    reviewed = sum(stops.values())
    stages = {stage: Counter() for stage in _LIFECYCLE}
    scopes = set()
    for key, (stamp, label) in rows.items():
        stage, _, digest = key.partition(":")
        if stage in stages and since <= _epoch(stamp) <= now:
            scopes.add(digest)
            stages[stage][label] += 1
    result = {"stop": {"asks": asked, "reviewed": reviewed, "unclassified": asked - reviewed,
                       "outcomes": stops}, "observed_scope_cycles": len(scopes),
              "limits": "Explicit judgments only. Missing stages may be ineligible. Entirely unobserved scopes "
                        "are unknown. Counts do not establish quality improvement."}
    for stage, counts in stages.items():
        n = sum(counts.values())
        result[stage] = {"recorded": n, "not_observed": len(scopes) - n, "outcomes": counts}
    report["effectiveness"] = result
    if pending:
        report["pending_stop_reviews"] = waiting


def assessment_report(root, now, days, transcripts=None, pending=False):
    """Aggregate observations only. Absence is neither success nor failure."""
    import honest_account_hook as hook

    since = now - days * 86400
    issues, observed, asks = Counter(), set(), {}
    hosts = {host: {"decisions": 0, "asked": 0, "duplicate_asks": 0, "replies": 0, "unavailable_replies": 0, "declared_no_gaps": 0, "not_asked": 0,
                    "missing_turn_facts": 0, "unmatchable_decisions": 0, "skips": Counter(), "failures": Counter(),
                    "last_decision": None, "last_diagnostic": None} for host in hook.HOSTS}
    for stamp, row in _assessment_rows(root, hook.LOG_REL, since, now, issues):
        h = hosts[row["host"]]
        if row.get("mode") == "quiet" and type(row.get("fired")) is bool:
            h["decisions"] += 1
            if row["fired"]:
                ref = _stop_ref(row)
                if ref in asks:
                    h["duplicate_asks"] += 1
                else:
                    h["asked"] += 1
                    if ref:
                        asks[ref] = (row["host"], stamp)
            h["not_asked"] += int("not_asked" in row)
            h["missing_turn_facts"] += int("turn_not_found" in row)
            h["last_decision"] = max(h["last_decision"] or "", _iso(stamp))
            if hook._safe_id(row.get("session_id")) and hook._safe_id(row.get("turn")):
                observed.add((row["host"], row["session_id"], row["turn"]))
            else:
                h["unmatchable_decisions"] += 1
        elif row.get("trigger") == "quiet" and row.get("outcome") in ("no_gaps", "correction", "unknown", "unclassified"):
            h["replies"] += 1
            h["declared_no_gaps"] += int(row["outcome"] == "no_gaps")
            h["unavailable_replies"] += int(row["outcome"] == "unknown")
        else:
            issues["other_rows"] += 1
    for stamp, row in _assessment_rows(root, hook.DIAGNOSTIC_REL, since, now, issues):
        h, reason = hosts[row["host"]], row.get("reason")
        if reason not in hook.FAILURE_REASONS + hook.SKIP_REASONS:
            issues["invalid_rows"] += 1
            continue
        h["failures" if reason in hook.FAILURE_REASONS else "skips"][reason] += 1
        h["last_diagnostic"] = max(h["last_diagnostic"] or "", _iso(stamp))
    report = {"command": "assessment-report", "from": _iso(since), "through": _iso(now),
              "enabled": not hook.check_disabled(root), "hosts": hosts, "log_notes": issues,
              "limits": "Missing or unmatched evidence is unknown. Check host registration, trust and log recency. "
                        "Transcript candidates may be ineligible. Diagnostic writes stop at 2 MiB."}
    _effectiveness(root, report, asks, since, now, pending)
    if transcripts is not None:
        report["coverage"] = _assessment_coverage(root, *transcripts, since, now, observed)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(prog="wf action-record", description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    rates = sub.add_parser("rates", help="Print the aggregate base rates and stop-rule cell readings as JSON.")
    trigger = sub.add_parser("trigger-replay", help="Score recent turns as the quiet Stop trigger would and print "
                                                    "the counts as JSON.")
    health = sub.add_parser("assessment-report", help="Report observed honest assessment decisions and gaps.")
    health.add_argument("--pending", action="store_true", help="List anonymous review references for unclassified asks.")
    judgment = sub.add_parser("assessment-outcome", help="Record an explicit local pilot judgment once.")
    judgment.add_argument("--repo-root")
    judgment.add_argument("--stage", choices=tuple(_LABELS), required=True)
    judgment.add_argument("--ref", required=True, help="Short scope ID or a pending Stop reference.")
    judgment.add_argument("--cycle", type=int, help="Positive scope cycle for lifecycle stages only.")
    judgment.add_argument("--outcome", required=True, help="One documented outcome for this stage.")
    health.add_argument("--compare-transcripts", action="store_true", help="Compare local main turns with logged decisions.")
    for command in (rates, trigger, health):
        command.add_argument("--repo-root", help="Repository root (default: discovered).")
        command.add_argument("--claude-root", action="append",
                             help="A Claude Code project folder; repeatable (default: this repository's).")
        command.add_argument("--codex-root", help="The Codex sessions folder (default: CODEX_HOME or ~/.codex).")
        command.add_argument("--window-days", type=int, default=14)
        command.add_argument("--now", help="ISO time the window ends at (default: the current time).")
    rates.add_argument("--split-at", help="ISO time; also report main-thread R1 per turn before and after it.")
    rates.add_argument("--no-store", action="store_true", help="Do not write records to the cache.")
    trigger.add_argument("--sample", metavar="PATH",
                         help="Also write the hand-check sample to this file in a wave work folder (it holds "
                              "one sentence per sampled turn; delete it after the hand check).")
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)
    if args.repo_root:
        repo_root = Path(args.repo_root)
    else:
        from repo_root import discover_root
        repo_root = discover_root()
    if args.command == "assessment-outcome":
        try:
            status = _record_assessment(repo_root.resolve(), args)
        except (OSError, ValueError, OverflowError, RecursionError):
            status = "unavailable"
        print(json.dumps({"status": status}))
        return 0 if status in ("recorded", "disabled", "duplicate") else 2
    now = _epoch(args.now) if args.now else time.time()
    split_at = _epoch(getattr(args, "split_at", None))
    if now is None or (getattr(args, "split_at", None) and split_at is None):
        parser.error("--now and --split-at take an ISO time")
    # A named root that is relative or missing would read nothing and look like an empty window.
    for flag, values in (("--repo-root", [args.repo_root]), ("--claude-root", args.claude_root or []),
                         ("--codex-root", [args.codex_root])):
        for value in values:
            if value and not (os.path.isabs(value) and os.path.isdir(value)):
                parser.error(f"{flag} takes the absolute path of an existing folder")
    claude_roots = [Path(item) for item in args.claude_root] if args.claude_root else default_claude_roots(repo_root)
    codex_root = Path(args.codex_root) if args.codex_root else default_codex_root()
    if args.command == "assessment-report":
        if not 1 <= args.window_days <= 365:
            parser.error("--window-days must be between 1 and 365")
        sources = (claude_roots, codex_root) if args.compare_transcripts else None
        print(json.dumps(assessment_report(repo_root, now, args.window_days, sources, args.pending), indent=2, sort_keys=True))
        return 0
    if args.command == "trigger-replay":
        if args.sample:
            try:
                sample_target(args.sample, repo_root)
            except ValueError as exc:
                parser.error(f"--sample: {exc}")
        report, sample = replay(repo_root, claude_roots, codex_root, now, args.window_days, bool(args.sample))
        if args.sample:
            write_sample(args.sample, repo_root, sample)
    else:
        report = run(repo_root, claude_roots, codex_root, now, args.window_days, split_at, not args.no_store)
    sys.stdout.write(json.dumps(report, indent=2, sort_keys=True) + "\n")
    return 0
