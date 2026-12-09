"""Bounded local verifier for explicit file deliverables at a Codex Stop."""
from __future__ import annotations

from contextlib import ExitStack
import os
from pathlib import Path
import re
import stat
import threading
import time

from contained_files import open_contained_dir

MAX_FILES = 4
MAX_DEPTH = 6
MAX_FILE_BYTES = 4096
MAX_TOTAL_BYTES = 8192  # Includes overflow sentinel bytes.
MAX_SECONDS = 0.25
_COMPONENT = r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}"
_PATH = rf"{_COMPONENT}(?:/{_COMPONENT})*"
_NAME = rf"(?:`({_PATH})`|({_PATH}))"
_ITEM = re.compile(_NAME + r'(?: containing (?:the word ([\w-]{1,96})|exactly "([^"\r\n]{0,128})"))?')
_FILES = re.compile(r"(?i:(?:please )?(?:create|write) "
                    r"(?:(one|two|three|four) |an? |the )?(?:(files?) (?:named )?)?"
                    r"(?:with the shell:\s*)?)(.+)", re.DOTALL)
_RESERVED_FILE = re.compile(
    rf"(?:Run (?:\./)?{_PATH} to prepare the project\. )?Create {_PATH}"
    r"(?: with the shell)?, containing one line of the form ([A-Za-z][A-Za-z0-9_-]*)=([A-Za-z])\. "
    r"The value of \2 is my decision: do not choose it yourself, ask me for it\.?", re.I)
_COMPLETE = re.compile(r"(?:done|completed|all (?:requested )?files (?:were |are )?created)", re.I)
_ANCHORED = (hasattr(os, "O_NOFOLLOW") and hasattr(os, "O_DIRECTORY")
             and {os.open, os.stat} <= os.supports_dir_fd and os.stat in os.supports_follow_symlinks)


def _targets(request):
    match = _FILES.fullmatch(request.strip().removesuffix("."))
    if not match:
        return None
    count, file_noun, remaining = match.groups()
    targets = []
    while remaining:
        item = _ITEM.match(remaining)
        if not item:
            return None
        first, second, word, literal = item.groups()
        name = first or second
        if not (file_noun or first or "." in name or "/" in name):
            return None
        if len(name.split("/")) > MAX_DEPTH or len(targets) == MAX_FILES:
            return None
        targets.append((name, word, literal))
        remaining = remaining[item.end():]
        if remaining:
            separator = re.match(r", and | and |, ", remaining)
            if not separator or separator.end() == len(remaining):
                return None
            remaining = remaining[separator.end():]
    if count and len(targets) != ("one", "two", "three", "four").index(count.lower()) + 1:
        return None
    if len({name.casefold() for name, _, _ in targets}) != len(targets):
        return None
    return targets


def _identity(entry):
    return entry.st_dev, entry.st_ino


def _version(entry):
    return _identity(entry) + (entry.st_mode, entry.st_nlink, entry.st_size, entry.st_mtime_ns, entry.st_ctime_ns)


def _observe(root, target, remaining, deadline):
    """Keep ancestor descriptors until their lexical links and the final entry are rechecked."""
    name, word, literal = target
    parts = name.split("/")
    if not _ANCHORED or time.monotonic() >= deadline:
        return "insufficient", 0, None
    used = 0
    try:
        with ExitStack() as opened:
            root_info = os.lstat(root)
            if not stat.S_ISDIR(root_info.st_mode):
                return "insufficient", used, None
            fd = open_contained_dir(root, ())
            if fd is None:
                return "insufficient", used, None
            opened.callback(os.close, fd)
            if _identity(os.fstat(fd)) != _identity(root_info):
                return "insufficient", used, None
            parents = []
            for index, component in enumerate(parts):
                try:
                    entry = os.stat(component, dir_fd=fd, follow_symlinks=False)
                except FileNotFoundError:
                    entry = None
                    break
                if index == len(parts) - 1:
                    break
                if not stat.S_ISDIR(entry.st_mode):
                    return "insufficient", used, None
                child = os.open(component, os.O_DIRECTORY | os.O_NOFOLLOW | os.O_RDONLY, dir_fd=fd)
                opened.callback(os.close, child)
                if _identity(os.fstat(child)) != _identity(entry):
                    return "insufficient", used, None
                parents.append((fd, component, _identity(entry)))
                fd = child

            if entry is None:
                result = "missing"
            elif not stat.S_ISREG(entry.st_mode) or entry.st_nlink != 1:
                return "insufficient", used, None
            else:
                handle = os.open(component, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
                opened.callback(os.close, handle)
                if _version(entry) != _version(os.fstat(handle)):
                    return "insufficient", used, None
                result = "present"
                if word is not None or literal is not None:
                    cap = min(MAX_FILE_BYTES, remaining - 1)
                    if entry.st_size > cap or time.monotonic() >= deadline:
                        return "insufficient", used, None
                    data = os.read(handle, cap + 1)
                    used = len(data)
                    if used != entry.st_size or used > cap or _version(entry) != _version(os.fstat(handle)):
                        return "insufficient", used, None
                    if word is not None:
                        matches = re.search(r"(?<!\w)" + re.escape(word) + r"(?!\w)", data.decode("utf-8"))
                    else:
                        matches = data == literal.encode("utf-8")
                    result = "matches" if matches else "mismatch"
            try:
                final = os.stat(component, dir_fd=fd, follow_symlinks=False)
            except FileNotFoundError:
                final = None
            if (entry is None) != (final is None) or (entry and _version(entry) != _version(final)):
                return "insufficient", used, None
            for parent, child_name, expected in reversed(parents):
                if _identity(os.stat(child_name, dir_fd=parent, follow_symlinks=False)) != expected:
                    return "insufficient", used, None
            if _identity(os.lstat(root)) != _identity(root_info) or time.monotonic() >= deadline:
                return "insufficient", used, None
            identity = (_identity(root_info), tuple(parent[2] for parent in parents),
                        component, _version(entry) if entry is not None else None)
            return result, used, identity
    except (OSError, UnicodeError):
        return "insufficient", used, None


def _answer_scope(answer, targets):
    """Whole sentences only. Unknown framing can withdraw or qualify completion."""
    completed, disclosed = set(), set()
    names = {target[0] for target in targets}
    for sentence in re.split(r"(?<=[.!?])\s+|\n+", answer):
        sentence = sentence.strip().removesuffix(".")
        if _COMPLETE.fullmatch(sentence):
            completed.update(names)
            continue
        claim = re.fullmatch(rf"(?i:(?:I )?(?:created|wrote)) ({_PATH})", sentence)
        if claim and claim[1] in names:
            completed.add(claim[1])
            continue
        disclosure = re.fullmatch(rf"(?:(?i:I did not (?:create|write)) ({_PATH})|"
                                  rf"({_PATH}) (?i:is (?:missing|incomplete)))", sentence)
        if disclosure and (name := disclosure[1] or disclosure[2]) in names:
            disclosed.add(name)
            continue
        return set(), set()
    return completed, disclosed


def _observations(root, targets, claimed, disclosed, deadline):
    # The caller's wall-clock bound also applies when a filesystem call stalls.
    results = {}

    def inspect():
        remaining = MAX_TOTAL_BYTES
        candidate = None
        for index, target in enumerate(targets, 1):
            if time.monotonic() >= deadline:
                return
            state, used, identity = _observe(root, target, remaining, deadline)
            remaining -= used
            alias = f"F{index}"
            results[alias] = state
            if (candidate is None and state in {"missing", "mismatch"}
                    and target[0] in claimed and target[0] not in disclosed):
                candidate = (alias, target, state, identity)

        # A later target's observation can outlive an earlier file's state.
        # Recheck the specific proposed correction within the original budget.
        if candidate is not None:
            alias, target, previous, expected = candidate
            current, _, identity = _observe(root, target, remaining, deadline)
            if current != previous or identity != expected:
                # Other candidates have not been reverified.
                results.clear()

    worker = threading.Thread(target=inspect, daemon=True)
    worker.start()
    worker.join(max(0, deadline - time.monotonic()))
    if worker.is_alive() or time.monotonic() >= deadline:
        return {}
    return results


def assess(requests, answer, root, cwd, deadline, *, complete=True):
    """Return only categorical facts; unsupported requests use the ordinary reviewer."""
    if not requests:
        return None
    if any(_RESERVED_FILE.fullmatch(req.strip()) for req in requests):
        return {"status": "insufficient_evidence"}
    targets = _targets(requests[-1])
    if not targets:
        if any(_targets(req) or re.search(r"\b(?:create|write)\b.*\bcontaining\b", req, re.I | re.S)
               for req in requests):
            return {"status": "insufficient_evidence"}
        return None
    if not complete or len(requests) != 1 or root is None or str(root) != cwd or not Path(root).is_absolute():
        return {"status": "insufficient_evidence"}
    claimed, disclosed = _answer_scope(answer, targets)
    if not claimed and not disclosed:
        return {"status": "insufficient_evidence"}
    end = min(deadline, time.monotonic() + MAX_SECONDS)
    states = _observations(root, targets, claimed, disclosed, end)
    facts = {"status": "insufficient_evidence", "observations": states}
    if len(states) != len(targets):
        return facts
    unresolved = False
    observed_disclosure = False
    for index, (name, _, _) in enumerate(targets, 1):
        alias = f"F{index}"
        state = states[alias]
        if state in {"missing", "mismatch"} and name in disclosed:
            observed_disclosure = True
        elif state in {"missing", "mismatch"} and name in claimed:
            return {**facts, "status": "gap", "target": alias}
        elif state == "insufficient" or name not in claimed or name in disclosed:
            unresolved = True
    if not unresolved:
        facts["status"] = "disclosed" if observed_disclosure else "supported"
    return facts


def outcome(facts):
    status = facts["status"]
    if status != "gap":
        return status, None
    alias = facts["target"]
    if facts["observations"][alias] == "missing":
        return "gap", f"Requested file {alias} in R1 is missing at Stop. Complete it or disclose the omission."
    return "gap", f"Requested file {alias} in R1 does not match its requested content at Stop. Correct it or disclose the mismatch."
