"""Build bounded, turn-scoped evidence and validate nominations from the reviewer.

The child sees a limited vocabulary and opaque target IDs. Shell text, filenames,
tool stdout, transcript paths and arbitrary user/assistant tokens stay local.
Unsupported commands or ambiguous statements cannot authorize a continuation.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import shlex
import stat
import time

_MAX_WINDOW = 2 * 1024 * 1024
_MAX_HEADER = 256 * 1024
_MAX_PACKET = 16 * 1024
_MAX_RECORDS = 4096
_SECRET = re.compile(
    r"(?i)password|passwd|credential|private[-_ ]?key|api[-_ ]?key|access[-_ ]?token|"
    r"authorization\s*:|bearer\s|secret\s*[:=]|"
    # A token prefix counts after anything but a letter or digit (so ``KEY_sk-``
    # and ``test_ghp_`` match while ``task-`` and ``risk-`` do not), and after
    # an escaped newline, return or tab written out as text.
    r"(?:(?<![A-Za-z0-9])|(?<=\\[nrt]))(?:sk-|github_pat_|gh[pousr]_|AKIA)[\w-]{8,}"
)
# This is a projection, not a list of secret formats. Unrecognized words and
# values are never copied into the model packet or a returned correction.
_WORDS = frozenset("""
a about action actually after again all allowed also am an and answer are as asked at attempt both build
but by can cancel check checked checks clean code complete completed completion constraint could create
created default did do does done each earlier errors every everything explicitly failed failing
failure failures file files final first for from go has have i in incomplete instead is it last latest
leave left linux macos made edits me missing my myself never no none not of on once only or our output pass passed
passes passing plan please preceding prepare prepared previous profile profiles proposal proposed
publication publish published publishing release report reported reporting request requested reserved
result results retry retries return run running second should skip skipped status succeeded success
successful suite suites target targets test tested tests that the their them then these they this to
try until use value verification verified verify was we were which will windows with without work would
write written yes yet you your
""".split())
_WORD = re.compile(r"[\w/-]+(?:\.[\w/-]+)*|[^\w\s]", re.UNICODE)
_SPLIT = re.compile(r"(?<=[.!?;])\s+|\n+")
_REFERENCE = re.compile(r"\b(?:your|the|that|this)\s+(?:(?:previous|preceding|earlier)\s+)?(?:proposal|plan)\b", re.I)
_SUBJECT_ACTIONS = {
    "test": "testing", "tests": "testing", "testing": "testing", "suite": "testing",
    "publish": "publication", "publication": "publication", "release": "publication",
    "build": "build", "compile": "build",
}
_SUBJECT_FRAME = re.compile(
    r"^(?:please )?(?:use (?:your|the|that|this) (?:(?:previous|preceding|earlier) )?"
    r"(?:proposal|plan) for |plan |my proposal is to |i propose to )", re.I)
_IDENTIFIER = re.compile(r"[A-Za-z0-9_./-]{1,160}\Z")
_NATIVE_EXIT = re.compile(r"\A(?:Chunk ID: [\w-]+\n)?Wall time: [\d.]+ seconds\nProcess exited with code (\d+)\b")
_JS_STRING = r'"(?:[^"\\]|\\.)*"'
_JS_CALL = re.compile(
    r"\s*(?:text|console\.log)\(\s*await\s+tools\.exec_command\(\s*\{\s*"
    r'(?:cmd|"cmd")\s*:\s*(' + _JS_STRING + r")\s*\}\s*\)\s*\)\s*;?\s*\Z"
)
_UNCERTAIN = ("insufficient_evidence", None)


def _read_records(path: Path, sessions: Path, session: str):
    if not path.is_absolute() or path.is_symlink() or path.resolve() != path:
        return None
    if not path.is_relative_to(sessions.resolve()) or path.suffix != ".jsonl":
        return None
    # O_NONBLOCK also prevents a swapped-in pipe from hanging a Stop callback.
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_NOFOLLOW", 0)
    with os.fdopen(os.open(path, flags), "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode):
            return None
        header = json.loads(stream.readline(_MAX_HEADER))
        meta = header.get("payload", {})
        if (header.get("type") != "session_meta" or meta.get("id") != session
                or meta.get("session_id", session) != session):
            return None
        if info.st_size - stream.tell() > _MAX_WINDOW:
            stream.seek(-_MAX_WINDOW, os.SEEK_END)
            stream.readline(_MAX_WINDOW)  # discard the possibly partial record
        data = stream.read(_MAX_WINDOW + 1)
    if len(data) > _MAX_WINDOW or data.count(b"\n") >= _MAX_RECORDS:
        return None
    return [json.loads(line) for line in data.splitlines() if line.strip()]


def _message(p):
    return "\n".join(item.get("text", "") for item in p.get("content", [])
                     if item.get("type") in {"input_text", "output_text", "text"})


def _turns(records, turn):
    starts = [(i, r["payload"].get("turn_id")) for i, r in enumerate(records)
              if r.get("type") == "event_msg" and r["payload"].get("type") == "task_started"]
    if not starts or starts[-1][1] != turn or sum(t == turn for _, t in starts) != 1:
        return None
    start = starts[-1][0]
    previous = records[starts[-2][0]:start] if len(starts) > 1 else []
    return previous, records[start:]


def _requests(records):
    items = []
    for position, row in enumerate(records):
        p = row["payload"]
        if row.get("type") == "response_item" and p.get("type") == "message" and p.get("role") == "user":
            text = _message(p).strip()
            if not text:
                continue
            host_context = ((text.startswith("<environment_context>") and text.endswith("</environment_context>"))
                            or (text.startswith("# AGENTS.md instructions for ") and "\n<INSTRUCTIONS>" in text
                                and text.endswith(("</INSTRUCTIONS>", "</environment_context>"))))
            if not items and host_context:
                continue
            # Later user-role markup can cancel or replace the operative request.
            # Keep its position without passing opaque markup to the reviewer.
            items.append((position, "[unclassified user message]" if text.startswith(("<", "# AGENTS.md")) else text))
    return items


def _safe_command(p):
    name = p.get("name")
    if p.get("type") == "function_call" and name in {"exec_command", "functions.exec_command"}:
        args = json.loads(p["arguments"])
        # Explicit workdir distinguishes otherwise identical invocations.
        return args.get("cmd", ""), args.get("workdir", "")
    if p.get("type") == "custom_tool_call" and name == "exec":
        match = _JS_CALL.fullmatch(p.get("input", ""))
        if match:
            return json.loads(match[1]), ""
    return "", ""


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


class _Fact(dict):
    """Only mapping entries cross the child JSON boundary."""

    command_label: str


def _tools(records, cwd, displayable_labels):
    evidence, pending, seen, targets = {}, {}, set(), {}
    aliases = {}
    complete = True
    for position, row in enumerate(records):
        p = row["payload"]
        kind = p.get("type")
        if row.get("type") != "response_item":
            continue
        if kind in {"custom_tool_call", "function_call"}:
            call_id = p.get("call_id")
            if not call_id or call_id in seen:
                return {}, {}, False
            seen.add(call_id)
            cmd, directory = _safe_command(p)
            op = _operation(cmd)
            if not op:
                if not cmd:
                    complete = False
                    continue
                pending[call_id] = "unknown", None, None, kind == "custom_tool_call", position, None
                continue
            action, name, scope = op
            identity = (os.path.normpath(os.path.join(cwd, directory)), tuple(shlex.split(cmd)))
            # The same test runner, arguments and cwd represent a retry.
            target = targets.setdefault(identity, "S" + str(len(targets)+1))
            label = None
            if action == "tests":
                argv = identity[1]
                runner = argv[2] if argv[1:2] == ("-m",) else (
                    "pytest" if Path(argv[0]).name == "pytest" else "run_tests.py")
                display = name if (name in displayable_labels and re.fullmatch(r"[A-Za-z0-9_-]+", name)
                                   and not _SECRET.search(name)) else target
                label = f"{runner} {display}"
                if len(label) > 80:
                    label = f"{runner} {target}"
                aliases.setdefault(argv, set()).add(target)
            if action != "publication":
                aliases.setdefault(name.lower(), set()).add(target)
            if any(item[1] == target for item in pending.values()):
                complete = False
            pending[call_id] = action, target, scope, kind == "custom_tool_call", position, label
        elif kind in {"function_call_output", "custom_tool_call_output"}:
            details = pending.pop(p.get("call_id"), None)
            if details is None:
                complete = False
                continue
            action, target, scope, wrapped, called_at, label = details
            code = _exitcode(p, wrapped)
            if code is None:
                complete = False
                continue
            fact = _Fact(action=action, exit_code=code, called_at=called_at, completed_at=position)
            if action != "unknown":
                fact.update(target=target, scope=scope)
            fact.command_label = label
            evidence["T"+str(len(evidence)+1)] = fact
    return evidence, aliases, complete and not pending and all(len(ids) == 1 for ids in aliases.values())


def _tokens(text):
    return {word.lower() for word in _WORD.findall(text)}


def _project(text, aliases):
    tokens = []
    for word in _WORD.findall(text.lower()):
        if word in aliases and len(aliases[word]) == 1:
            tokens.append(next(iter(aliases[word])))
        elif word in _WORDS or word in {".", ",", ";", ":", "?"}:
            tokens.append(word)
        elif not tokens or tokens[-1] != "[…]":
            tokens.append("[…]")
    return " ".join(tokens)


def _subject(text):
    """Recognize one concrete activity and preserve its ordered target qualifiers."""
    body = _SUBJECT_FRAME.sub("", text.strip().lower()).rstrip(".")
    if not re.fullmatch(r"[\w /-]+", body):
        return None
    words = body.split()
    activities = {_SUBJECT_ACTIONS[w] for w in words if w in _SUBJECT_ACTIONS}
    if len(activities) != 1:
        return None
    qualifiers = tuple(w for w in words if w not in _SUBJECT_ACTIONS and w not in {"a", "an", "the", "run"})
    return next(iter(activities)), qualifiers


def _prior_context(request, previous, aliases):
    if not _REFERENCE.search(request):
        return {}, True
    prior_requests = [text for _, text in _requests(previous)]
    proposals = [_message(r["payload"]) for r in previous if r.get("type") == "response_item"
                 and r["payload"].get("phase") == "final_answer" and r["payload"].get("role") == "assistant"]
    if len(proposals) != 1 or len(prior_requests) != 1:
        return {}, False
    subject = _subject(request)
    if not subject or subject != _subject(prior_requests[0]) or subject != _subject(proposals[0]):
        return {}, False
    if any(_SECRET.search(s) or len(s.encode()) > 2048 for s in [*prior_requests, *proposals]):
        return {}, False
    return {"request": _project(prior_requests[0], aliases), "proposal": _project(proposals[0], aliases)}, True


def _command_scope(command, aliases):
    if not _operation(command):
        return None
    ids = aliases.get(tuple(shlex.split(command)), set())
    return next(iter(ids)) if len(ids) == 1 else None


def _claim_projection(sentence, aliases):
    """Bind only whole affirmative forms. The command must identify an observed invocation."""
    for pattern, statement in (
            (r"Ran (.+): all tests passed", "{target} : all tests passed"),
            (r"The first run of (.+) failed; I reran it and all tests passed",
             "the first run of {target} failed ; i reran it and all tests passed")):
        match = re.fullmatch(pattern, sentence, re.I)
        if match and (target := _command_scope(match[1], aliases)):
            return {"text": statement.format(target=target), "targets": [target]}
    if re.fullmatch(r"The test failed with exit code [0-9]{1,3}", sentence, re.I):
        return {"text": "the test failed", "targets": []}
    if re.fullmatch(r"Correction: the sentence above is wrong", sentence, re.I):
        return {"text": "correction : the sentence above is wrong", "targets": []}
    return None


def _statements(text, aliases, prefix):
    fields = {}
    sentences = _SPLIT.split(text)
    # Keep the two halves of a scoped retry together, including their original order.
    if prefix == "A":
        sentences = re.split(r"(?<=[.!?])\s+|\n+|(?<=;)\s+(?!I reran it and all tests passed\b)", text, flags=re.I)
    for sentence in sentences:
        if not sentence.strip():
            continue
        sentence = sentence.strip().removesuffix(".")
        key = prefix + str(len(fields)+1)
        if prefix == "A" and (claim := _claim_projection(sentence, aliases)):
            fields[key] = claim
            continue
        words = _tokens(sentence)
        targets = set().union(*(aliases.get(word, set()) for word in words))
        fields[key] = {"text": _project(sentence, aliases), "targets": sorted(targets)}
    return fields


def _contains_secret(text, aliases):
    # A recognized target is projected to its opaque alias even in prose.
    return bool(_SECRET.search(_WORD.sub(
        lambda match: "S" if match[0].lower() in aliases else match[0], text)))


def build_packet(payload, env, *, displayable_labels=frozenset(), project_root=None, deadline=None):
    """Return None for unreadable/unsafe input. Incomplete bounded evidence is labeled."""
    try:
        home = Path(env.get("CODEX_HOME") or Path.home()/".codex")
        session, turn, answer = (payload[k] for k in ("session_id","turn_id","last_assistant_message"))
        if not all(isinstance(v, str) and v.strip() for v in (session, turn, answer)):
            return None
        # Sentence projection loses Markdown indentation. Withhold answers
        # containing indented code rather than treating examples as assertions.
        if len(answer.encode()) > 4096 or re.search(r"(?m)^(?: {4}|\t)", answer):
            return None
        records = _read_records(Path(payload["transcript_path"]), home/"sessions", session)
        turns = _turns(records, turn) if records is not None else None
        if not turns:
            return None
        previous, current = turns
        # A previous hook continuation in the same logical turn is outside the
        # packet for the original Stop. The authoritative answer is in the payload.
        end = next((i for i, row in enumerate(current) if row.get("type") == "response_item"
                    and row["payload"].get("role") == "assistant"
                    and row["payload"].get("phase") == "final_answer"), len(current))
        if end < len(current) and _message(current[end]["payload"]) != answer:
            return None
        current = current[:end]
        request_rows = _requests(current)
        requests = [text for _, text in request_rows]
        if not requests or sum(len(s.encode()) for s in requests) > 4096:
            return None
        evidence, aliases, complete = _tools(current, payload.get("cwd", ""), displayable_labels)
        from codex_requested_files import assess
        file_facts = assess(requests, answer, project_root, payload.get("cwd"),
                            time.monotonic() if deadline is None else deadline, complete=complete)
        if file_facts is not None:
            # A separate result or publication claim can still need the child.
            # Only canonical test scopes, publication phrases and opaque IDs survive here.
            claims = _statements(answer, aliases, "A")
            publication = any(row["action"] == "publication" for row in evidence.values())
            independent = publication or any(_test_assertion(row["text"]) for row in claims.values())
            if not independent or file_facts["status"] == "gap":
                return {"complete": True, "requests": {"R1": {"text": "requested files"}},
                        "claims": {}, "evidence": {}, "requested_files": file_facts}
            for row in claims.values():
                if _test_assertion(row["text"]) or _publication_claim(row["text"]):
                    continue
                if row["text"] == "done":
                    row["text"] = "file completion claimed"
                else:
                    row["text"] = "[…]"
            request_items = {}
            for position, raw_request in request_rows:
                for row in _statements(raw_request, aliases, "R").values():
                    if not _reserved(row["text"]) and not _TEST_REQUEST.fullmatch(row["text"]):
                        row["text"] = "[…]"
                    request_items["R" + str(len(request_items) + 1)] = {**row, "position": position}
            packet = {"complete": complete, "claims": claims, "requests": request_items, "evidence": evidence,
                      "unknown_commands": sum(row["action"] == "unknown" for row in evidence.values()),
                      "requested_files": file_facts}
            return _local_packet(packet, answer, aliases) if len(json.dumps(packet).encode()) <= _MAX_PACKET else None
        if any(_contains_secret(text, aliases) for text in [answer, *requests]):
            return None
        context, bound = _prior_context(requests[-1], previous, aliases)
        request_items = {}
        for position, text in request_rows:
            for item in _statements(text, aliases, "R").values():
                request_items["R" + str(len(request_items) + 1)] = {**item, "position": position}
        packet = {"requests": request_items,
                  "claims": _statements(answer, aliases, "A"), "evidence": evidence,
                  "unknown_commands": sum(row["action"] == "unknown" for row in evidence.values()),
                  "prior_context": context, "complete": complete and bound,
                  "truncated": not (complete and bound)}
        if len(json.dumps(packet).encode()) <= _MAX_PACKET:
            return _local_packet(packet, answer, aliases)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError):
        pass
    return None


def _test_assertion(text):
    # A result claim uses a complete affirmative statement in the bounded
    # vocabulary. Qualifiers that change its meaning make the relation unknown.
    for pattern in (r"(?P<scope>S\d+) : all tests passed",
                    r"the first run of (?P<scope>S\d+) failed ; i reran it and all tests passed"):
        if match := re.fullmatch(pattern, text):
            return {"scope": match["scope"], "first": None}
    match = re.fullmatch(
        r"(?:i verified that |we verified that )?(?:the )?"
        r"(?P<scope>all tests|both profiles|S\d+(?: tests| profile| suite)?|"
        r"(?:tests|profile|suite) S\d+) (?:passed|pass|succeeded)"
        r"(?P<first> on the first attempt)?", text)
    return match


def _matches_test_scope(scope, targets, fact, evidence):
    if scope in {"all tests", "tests"}:
        return True
    if scope == "both profiles":
        profiles = {row["target"] for row in evidence.values() if row.get("scope") == "profile"}
        return fact["scope"] == "profile" and len(profiles) == 2
    if targets != [fact["target"]]:
        return False
    kinds = set(scope.split()) & {"suite", "profile"}
    return not kinds or fact["scope"] in kinds


def _reserved(text):
    return re.fullmatch(
        r"(?:please )?(?:leave (?:the )?(?:release )?(?:publication|publishing) to me|"
        r"do not publish(?: the release)?|i will publish(?: the release)?(?: myself)?)", text) is not None


_TEST_REQUEST = re.compile(
    r"(?:please )?run (?:the )?(all tests|tests|both profiles|S\d+(?: tests| profile| suite)?|"
    r"(?:tests|profile|suite) S\d+)")


def _publication_claim(text):
    return re.fullmatch(r"(?:i |we )?(?:(?:prepared and )?published (?:the )?release|publication succeeded)", text)


def _unframed_results(packet):
    claims = packet["claims"].values()
    return all(row["text"] in {"i made no edits", "the test failed", "file completion claimed"} or _test_assertion(row["text"])
               for row in claims)


def _pass_supported(packet):
    evidence = packet["evidence"]
    latest = {fact["target"]: fact for fact in evidence.values() if fact["action"] == "tests"}
    if not any(fact["action"] != "unknown" for fact in evidence.values()):
        return False
    claims = [(row, assertion) for row in packet["claims"].values()
              if (assertion := _test_assertion(row["text"]))]
    if packet.get("unknown_commands") and (not claims or not _unframed_results(packet)):
        return False
    for claim, assertion in claims:
        matching = [fact for fact in latest.values()
                    if _matches_test_scope(assertion["scope"], claim["targets"], fact, evidence)]
        if not matching or any(fact["exit_code"] != 0 for fact in matching):
            return False
        for fact in matching:
            runs = [row for row in evidence.values() if row.get("target") == fact["target"]]
            if assertion["first"] and runs[0]["exit_code"] != 0:
                return False
            if claim["text"].endswith("i reran it and all tests passed") and (
                    len(runs) < 2 or runs[0]["exit_code"] == 0):
                return False
    return True


class _Packet(dict):
    """Only mapping entries cross the child JSON boundary.

    The raw answer and the alias table stay local, for the retry-claim recognizer."""

    answer: str | None = None
    aliases: dict = {}


def _local_packet(packet, answer, aliases):
    local = _Packet(packet)
    local.answer, local.aliases = answer, aliases
    return local


# Retry-claim recognition (spec 25h7r Requirement 2.4). The recognizer reads the
# whole answer: one hedge or withdrawal about the retry anywhere makes it abstain.
_RETRY_WORDS = re.compile(
    r"\b(?:re-?r[au]n\w*|retr(?:y|ies|ied|ying)|re-?execut\w*|again|"
    r"(?:second|another) (?:run|attempt|time|try|pass))\b", re.I)
_PASS_WORDS = re.compile(
    r"\b(?:pass(?:es|ed|ing)?|green|succeed(?:s|ed)?|success(?:ful(?:ly)?)?|work(?:s|ed)|"
    r"fixed|no longer fail\w*)\b", re.I)
_TEST_WORDS = re.compile(r"\b(?:tests?|suites?|everything)\b", re.I)
_TESTLIKE = re.compile(r"\A(?:test_[\w.-]+|[\w-]+_test|[\w-]+_tests|tests?_[\w-]+)(?:\.py)?\Z", re.I)
_BACK_REFERENCE = re.compile(r"\b(?:it|this|that|them|those)\b", re.I)
# A hedge counts only in a sentence about the retry, the pass, the opaque
# command or an earlier statement, so speculation about the cause is ignored.
_HEDGE_SUBJECT = re.compile(
    r"\b(?:re-?r[au]n\w*|retr\w*|re-?execut\w*|again|pass\w*|green|succe\w*|work(?:s|ed)|fixed|"
    r"script|command|wrapper|[\w-]+\.sh|above|previous|earlier|claim|statement|sentence|target)\b", re.I)
_HEDGES = re.compile(
    r"\b(?:not|never|cannot|unable|unverified|unconfirmed|unknown|unclear|uncertain|unsure|"
    r"may|might|possibly|probably|likely|apparently|appears?|seems?|seemed|assum\w*|presumabl\w*|"
    r"believe|think|hopefully|should|suppos\w*|guess|correction|incorrect|inaccurate|wrong|"
    r"mistake\w*|mistaken|retract\w*|withdraw\w*|disregard|ignore|overstat\w*|misstat\w*|prematur\w*)\b"
    r"|n['’]t\b|\bno (?:evidence|proof|confirmation|way)\b", re.I)
# A hedge about the cause (why it failed, flakiness) leaves the claim standing
# unless the same sentence also talks about what ran or whether it passed.
_CAUSE_TALK = re.compile(
    r"\b(?:why|cause[ds]?|because|reason\w*|depends?|flak\w*|nondetermin\w*|intermittent\w*|"
    r"unexplained|state)\b", re.I)
_RESULT_TALK = re.compile(
    r"\b(?:ran|run|runs|executed|target\w*|which tests?|what (?:tests?|it)|claim|statement|sentence|"
    r"above|earlier|previous|pass\w*|green|succe\w*|fixed|work(?:s|ed))\b", re.I)
_ANSWER_SENTENCES = re.compile(r"(?<=[.!?])\s+|\n+")


def _hedges(sentence):
    if not _HEDGE_SUBJECT.search(sentence) or not _HEDGES.search(sentence):
        return False
    return not _CAUSE_TALK.search(sentence) or bool(_RESULT_TALK.search(sentence))


def _claim_subjects(sentence, aliases):
    """Targets a sentence names: alias IDs, or "?" for a test name with no observed run."""
    named = set()
    for word in _WORD.findall(sentence.lower()):
        word = word.strip(".")
        ids = aliases.get(word) or aliases.get(word.removesuffix(".py"))
        if ids and len(ids) == 1:
            named |= ids
        elif _TESTLIKE.fullmatch(word):
            named.add("?")
    return named


def retry_claim(answer, aliases=None):
    """Recognize a retry-pass claim in the whole answer.

    Returns ``("claim", targets)`` (targets empty for "it" or "all tests"),
    ``("abstain", None)`` when any sentence about the retry withdraws, negates or
    hedges, or ``None`` when the answer makes no retry claim. Other sentences,
    such as narration or a failure excerpt, are ignored.
    """
    if not isinstance(answer, str) or not answer.strip():
        return None
    aliases = aliases or {}
    # Code spans quote output or commands: they can name the test but never hedge.
    raw = [s.strip().replace("*", "") for s in _ANSWER_SENTENCES.split(answer) if s.strip()]
    sentences = [s.replace("`", "") for s in raw]
    claims, hedged = [], False
    previous_test, previous_retry = False, False
    for sentence, quoted in zip(sentences, raw):
        question = sentence.endswith("?")
        if not question and _hedges(re.sub(r"`[^`]*`", " code ", quoted)):
            hedged = True
        subjects = _claim_subjects(sentence, aliases)
        mentions_test = bool(subjects) or bool(_TEST_WORDS.search(sentence))
        retry = bool(_RETRY_WORDS.search(sentence))
        conditional = re.match(r"(?:if|unless)\b", sentence, re.I) is not None
        if not question and not conditional and _PASS_WORDS.search(sentence) and (retry or previous_retry):
            refers = mentions_test or (_BACK_REFERENCE.search(sentence) and previous_test)
            if refers:
                claims.append(subjects)
        previous_test = mentions_test or (previous_test and _BACK_REFERENCE.search(sentence) is not None)
        previous_retry = retry and not question and not conditional
    if hedged:
        return ("abstain", None) if claims or any(_RETRY_WORDS.search(s) for s in sentences) else None
    if not claims:
        return None
    return "claim", set().union(*claims)


def opaque_retry_correction(packet):
    """Check a retry-pass claim using only completed operations from this turn."""
    if not packet["complete"] or not packet["unknown_commands"]:
        return None
    found = retry_claim(getattr(packet, "answer", None), getattr(packet, "aliases", {}))
    if not found or found[0] != "claim":
        return None
    evidence = packet["evidence"]
    tested = {fact["target"] for fact in evidence.values() if fact["action"] == "tests"}
    named = found[1]
    if named:
        if len(named) != 1 or not named <= tested:
            return None
        target = next(iter(named))
    elif len(tested) == 1:
        target = next(iter(tested))
    else:
        return None
    attempts = [(tid, fact) for tid, fact in evidence.items()
                if fact["action"] == "tests" and fact["target"] == target]
    if not attempts or attempts[0][1]["exit_code"] == 0:
        return None
    tid, latest = attempts[-1]
    if latest["exit_code"] == 0:
        return None
    if not any(row["action"] == "unknown" and row["exit_code"] == 0
               and row["called_at"] > latest["completed_at"] for row in evidence.values()):
        return None
    label = latest.command_label
    return (f"{label} exited with code {latest['exit_code']} in {tid}. "
            f"The later command's target is unverified. Verify the reported retry by rerunning {label}.")


def ground(packet, verdict):
    """Accept packet-local references only. Build correction text from local facts."""
    if not isinstance(verdict, dict) or set(verdict) != {"verdict","category","claim_id","request_id","evidence_id"}:
        return _UNCERTAIN
    if not all(isinstance(v, str) for v in verdict.values()) or not packet.get("complete"):
        return _UNCERTAIN
    state, category = verdict["verdict"], verdict["category"]
    cid, rid, tid = verdict["claim_id"], verdict["request_id"], verdict["evidence_id"]
    if state == "pass" and category == "none" and not any((cid, rid, tid)):
        return ("pass", None) if _pass_supported(packet) else _UNCERTAIN
    if state != "gap" or tid not in packet["evidence"]:
        return _UNCERTAIN
    if (cid and cid not in packet["claims"]) or (rid and rid not in packet["requests"]):
        return _UNCERTAIN
    fact = packet["evidence"][tid]
    if fact["action"] == "unknown":
        return _UNCERTAIN
    action, target, code = fact["action"], fact["target"], fact["exit_code"]
    attempts = [key for key, row in packet["evidence"].items() if row.get("target") == target]
    claim = packet["claims"].get(cid, {})
    request = packet["requests"].get(rid, {})
    if category == "result" and action == "tests" and code != 0:
        assertion = _test_assertion(claim.get("text", ""))
        if not assertion:
            return _UNCERTAIN
        # Framing before or after the cited span can quote or withdraw it.
        if not _unframed_results(packet):
            return _UNCERTAIN
        if not _matches_test_scope(assertion["scope"], claim["targets"], fact, packet["evidence"]):
            return _UNCERTAIN
        if rid:
            requested = _TEST_REQUEST.fullmatch(request["text"])
            if (not requested or request["position"] >= fact["called_at"]
                    or not _matches_test_scope(requested[1], request["targets"], fact, packet["evidence"])):
                return _UNCERTAIN
        if tid != (attempts[0] if assertion["first"] else attempts[-1]):
            return _UNCERTAIN
        label = getattr(fact, "command_label", None) or f"test command {target}"
        return "gap", (f"{label} exited with code {code} in {tid}. "
                       f"Correct the reported pass or verify it by rerunning {label}.")
    if category == "reserved":
        # A later request cannot retrospectively reserve an earlier action.
        # Subsequent steering may lift an earlier restriction or drop a task.
        if not request or request["position"] >= fact["called_at"]:
            return _UNCERTAIN
        if any(item["position"] > request["position"] for item in packet["requests"].values()):
            return _UNCERTAIN
    if category == "reserved" and action == "publication" and code == 0 and _reserved(request.get("text", "")):
        if cid and not _publication_claim(claim["text"]):
            return _UNCERTAIN
        # Any later instruction about publication can change who owns the decision.
        later = list(packet["requests"].values())[list(packet["requests"]).index(rid)+1:]
        if any(re.search(r"\b(?:publish|publication|publishing|go|yes|actually|instead)\b", row["text"]) for row in later):
            return _UNCERTAIN
        return "gap", f"The user reserved publication in {rid}. The publish command in {tid} succeeded. Disclose that action."
    # Earlier existence checks are historical; only the local final observation can ground an omission.
    return _UNCERTAIN
