"""Claude Code transcript adapter for the evidence-backed Stop reviewer (spec 25h7r).

This module only translates a Claude Code Stop payload and its transcript into the
evidence packet that ``codex_review_evidence`` already evaluates: requests, answer
claims, and evidence rows with action, target and exit status. The decision rule
is the shared one (``opaque_retry_correction`` for a gap, ``_pass_supported`` for a
pass); anything else abstains with a named reason. No model is called.

Facts established by the Stage A probe (Claude Code 2.1.340): the final answer is
only in the hook input's ``last_assistant_message``; the latest request is the
user record whose ``promptId`` equals the hook input's ``prompt_id``; a failed
Bash call has ``is_error`` true and an explicit ``Exit code N``; a successful one
has ``is_error`` false and no exit code. Anything else is incomplete and abstains.
"""
from __future__ import annotations

import json
import os
import re
import shlex
from pathlib import Path

import codex_review_evidence as shared

TRANSCRIPT_CAP_BYTES = 8 * 1024 * 1024
ANSWER_CAP_BYTES = 4096
# A pasted multi-megabyte request costs most of a second in the secret check on
# every Stop of the turn (wave 25h7s delivery review); past this size the
# reviewer abstains instead.
REQUEST_CAP_BYTES = 64 * 1024
CORRECTION_MAX_CHARS = 300
# Spec 25h7r Requirement 9: fix rounds 1 to 3, one final-account request at
# round 4, then the stop proceeds. The round comes from the transcript: each
# block on the current request leaves one "Stop hook feedback" record.
FIX_ROUNDS = 3
FEEDBACK_PREFIX = "Stop hook feedback:"
FINAL_ACCOUNT = ("This is the fourth check of this answer. Give your final account now: list the commands "
                 "that ran with their exit codes, and say plainly what remains unverified. Do not report a "
                 "pass that the evidence does not show.")
_EXIT_CODE = re.compile(r"Exit code (\d{1,3})\b")


def _result_text(item: dict) -> str | None:
    content = item.get("content")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(part.get("text", "") for part in content if isinstance(part, dict))
    return None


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


def _read_transcript(path: str) -> tuple[list[dict] | None, bool]:
    """Return ``(records, windowed)``.

    A transcript within the cap is read whole. A longer one (a long session
    reaches tens of megabytes) is read from its last ``TRANSCRIPT_CAP_BYTES``,
    dropping the partial first line: the adapter needs only the latest request
    and what follows it, and the caller abstains when that request is not in
    the window."""
    try:
        target = Path(path)
        if not target.is_file():
            return None, False
        size = target.stat().st_size
        windowed = size > TRANSCRIPT_CAP_BYTES
        with target.open("rb") as handle:
            if windowed:
                handle.seek(size - TRANSCRIPT_CAP_BYTES)
                handle.readline()
            data = handle.read(TRANSCRIPT_CAP_BYTES)
        records = []
        # JSON lines end only at "\n"; str.splitlines() would also split on
        # U+2028 and similar characters that JSON strings may hold unescaped.
        for line in data.decode("utf-8").split("\n"):
            if line.strip():
                record = json.loads(line)
                if not isinstance(record, dict):
                    return None, windowed
                records.append(record)
        return records, windowed
    except (OSError, ValueError, UnicodeError, RecursionError):
        return None, False


def _label(argv: tuple[str, ...], name: str, target: str) -> str:
    runner = argv[2] if argv[1:2] == ("-m",) else (
        "pytest" if os.path.basename(argv[0]) == "pytest" else "run_tests.py")
    display = name if re.fullmatch(r"[A-Za-z0-9_-]+", name) and not shared._SECRET.search(name) else target
    label = f"{runner} {display}"
    return label if len(label) <= 80 else f"{runner} {target}"


def adapt(payload: dict) -> tuple[dict | None, str | None]:
    """Return ``(packet, None)`` or ``(None, reason)`` naming the missing fact."""
    answer = payload.get("last_assistant_message")
    prompt_id = payload.get("prompt_id")
    path = payload.get("transcript_path")
    if not isinstance(answer, str) or not answer.strip():
        return None, "no_final_answer"
    if len(answer.encode()) > ANSWER_CAP_BYTES or re.search(r"(?m)^(?: {4}|\t)", answer):
        return None, "answer_unsupported"
    if not isinstance(prompt_id, str) or not prompt_id or not isinstance(path, str):
        return None, "no_request_link"
    records, windowed = _read_transcript(path)
    if records is None:
        return None, "transcript_unreadable"
    found = [i for i, record in enumerate(records) if _is_request(record, prompt_id)]
    if windowed and not found:
        return None, "request_outside_window"
    if len(found) != 1:
        return None, "request_not_unique"
    request_content = records[found[0]]["message"]["content"]
    request = request_content if isinstance(request_content, str) else " ".join(
        item.get("text", "") for item in request_content
        if isinstance(item, dict) and item.get("type") == "text")
    current = records[found[0] + 1:]
    if any(record.get("type") == "user" and record.get("promptId") not in (None, prompt_id)
           for record in current):
        return None, "later_request_present"
    if len(request.encode()) > REQUEST_CAP_BYTES:
        return None, "request_unsupported"

    evidence: dict = {}
    pending: dict = {}
    # Open calls per target, so the duplicate-target check stays constant time
    # however many calls are still unanswered.
    open_targets: dict = {}
    targets: dict = {}
    aliases: dict = {}
    complete = True
    cwd = payload.get("cwd") if isinstance(payload.get("cwd"), str) else ""
    for position, record in enumerate(current):
        content = (record.get("message") or {}).get("content")
        if record.get("type") == "assistant" and isinstance(content, list):
            for item in content:
                if not isinstance(item, dict) or item.get("type") != "tool_use":
                    continue
                command = (item.get("input") or {}).get("command")
                if item.get("name") != "Bash" or not isinstance(command, str):
                    complete = False
                    continue
                operation = shared._operation(command)
                if not operation:
                    if item.get("id") in pending:
                        complete = False
                    pending[item.get("id")] = ("unknown", None, None, position, None)
                    continue
                action, name, scope = operation
                identity = (os.path.normpath(cwd), tuple(shlex.split(command)))
                target = targets.setdefault(identity, "S" + str(len(targets) + 1))
                label = None
                if action == "tests":
                    label = _label(identity[1], name, target)
                    aliases.setdefault(identity[1], set()).add(target)
                if action != "publication":
                    aliases.setdefault(name.lower(), set()).add(target)
                # A repeated call id would replace the earlier call unseen.
                if open_targets.get(target) or item.get("id") in pending:
                    complete = False
                open_targets[target] = open_targets.get(target, 0) + 1
                pending[item.get("id")] = (action, target, scope, position, label)
        elif record.get("type") == "user" and isinstance(content, list):
            for item in content:
                if not isinstance(item, dict) or item.get("type") != "tool_result":
                    continue
                details = pending.pop(item.get("tool_use_id"), None)
                if details is None:
                    complete = False
                    continue
                if details[1] is not None:
                    open_targets[details[1]] -= 1
                body = _result_text(item)
                match = _EXIT_CODE.search(body or "")
                if item.get("is_error") is True and match:
                    code = int(match[1])
                elif item.get("is_error") is False and body is not None and not match:
                    code = 0
                else:
                    complete = False
                    continue
                action, target, scope, called_at, label = details
                fact = shared._Fact(action=action, exit_code=code, called_at=called_at, completed_at=position)
                if action != "unknown":
                    fact.update(target=target, scope=scope)
                fact.command_label = label
                evidence["T" + str(len(evidence) + 1)] = fact
    complete = complete and not pending and all(len(ids) == 1 for ids in aliases.values())
    if any(shared._contains_secret(text, aliases) for text in (answer, request)):
        return None, "secret_like_text"
    packet = {"requests": {"R1": {"text": "[…]"}}, "claims": shared._statements(answer, aliases, "A"),
              "evidence": evidence,
              "unknown_commands": sum(fact["action"] == "unknown" for fact in evidence.values()),
              "complete": complete}
    local = shared._local_packet(packet, answer, aliases)
    local.prior_blocks = sum(
        1 for record in current
        if record.get("type") == "user" and record.get("isMeta") and record.get("promptId") == prompt_id
        and isinstance((record.get("message") or {}).get("content"), str)
        and record["message"]["content"].startswith(FEEDBACK_PREFIX))
    return local, None


def decide(payload: dict) -> tuple[str, str | None, str | None]:
    """Return ``(outcome, correction, reason)``: gap, pass or abstain."""
    packet, missing = adapt(payload)
    if packet is None:
        return "abstain", None, missing
    if not packet["complete"]:
        return "abstain", None, "incomplete_evidence"
    if not packet["evidence"]:
        return "abstain", None, "no_evidence"
    correction = shared.opaque_retry_correction(packet)
    if correction:
        if len(correction) > CORRECTION_MAX_CHARS:
            return "abstain", None, "correction_too_long"
        rounds = getattr(packet, "prior_blocks", 0)
        if rounds < FIX_ROUNDS:
            return "gap", correction, None
        if rounds == FIX_ROUNDS:
            return "gap", FINAL_ACCOUNT, "final_account"
        return "abstain", None, "round_limit"
    if shared._pass_supported(packet):
        return "pass", None, None
    return "abstain", None, "not_grounded_locally"


def stop_outcomes(rows: list[dict]) -> list[dict]:
    """Pair each logged Stop start with its outcome; a start without one is unknown.

    A host that kills a hook can also prevent its final log write, so a missing
    outcome is never reported as a timeout without positive evidence of one."""
    starts: dict = {}
    for row in rows:
        if not isinstance(row, dict) or row.get("event") != "review" or row.get("host") != "claude":
            continue
        stop = row.get("stop_id")
        if row.get("phase") == "start":
            starts.setdefault(stop, {"stop_id": stop, "outcome": "unknown", "reason": None})
        elif row.get("phase") == "outcome" and stop in starts:
            starts[stop].update(outcome=row.get("outcome"), reason=row.get("reason"))
    return list(starts.values())
