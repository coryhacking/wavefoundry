#!/usr/bin/env python3
"""End-of-turn honest-account check for Claude Code and Codex (spec 259kb).

Usage: ``honest_account_hook.py <claude|codex> <stop|baseline>`` with the host's
hook payload (JSON) on stdin.

``stop`` asks the agent once to check its account of the turn when the Git
working tree changed since the session's stored fingerprint or when the final
message makes a completion or coverage claim from ``CLAIM_PHRASES`` or ``CLAIM_FORMS`` (outside
quotes and code spans). Claude Code receives the instruction as
``hookSpecificOutput.additionalContext``; Codex as ``decision: block``. The hook
keeps its own per-session continuation marker: the stop after a continuation,
or any stop with the host's ``stop_hook_active`` flag, never continues, clears
the marker and records only this hook's own outcome (``no_gaps``, ``correction`` or ``unknown``)
and trigger (``files``, ``claim`` or ``both``), never message text, in a local
log. ``baseline`` stores the session-start fingerprint. Every invocation that is
not skipped stores the current fingerprint. Any error fails open: no output,
exit 0.

The check is off unless ``docs/workflow-config.json`` sets
``"honest_account_check": true``; a missing file, a missing key or any other
value leaves it off. Skips (no continuation, no log line, no cache write): the
check is off; ``WAVEFOUNDRY_HONEST_ACCOUNT=0``; or a
non-interactive host session (Claude Code: ``CLAUDE_CODE_ENTRYPOINT`` starting
with ``sdk-``, which ``claude -p`` and the Agent SDKs set; no Codex signal is
known, so scripted Codex callers use the environment opt-out).

An opted-in project may also set ``codex_stop_reviewer`` to true. For Codex,
a triggered Stop then asks a bounded reviewer for an evidence-backed correction.
A pass, insufficient evidence, or unavailable reviewer ends quietly. Trial
verdicts log elapsed time and model calls without retaining the review packet.

An opted-in project may set ``claude_stop_reviewer`` to true. For Claude Code, a
triggered Stop is then checked against local evidence (``claude_review_evidence``)
with the rule shared with Codex, with no model call: a grounded gap blocks with a
correction built in code, and a pass or abstain ends quietly. Each such Stop logs a
start row and an outcome row (spec 25h7r). On the reviewer paths, a retry-pass
claim recognized by ``codex_review_evidence.retry_claim`` also triggers a review.

The root is the installation that holds this file
(``<root>/.wavefoundry/framework/scripts/``); the hook never searches upward.
"""

from __future__ import annotations

import sys

# Change 1zyv1: bytecode goes only to the project cache (``bytecode_cache``),
# never beside the sources; writes stay off until configure() enables the cache.
if __name__ == "__main__" or sys.pycache_prefix is None:
    sys.dont_write_bytecode = True

import bisect
import hashlib
import json
import os
import re
import subprocess
import tempfile
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

_SCRIPTS_DIR = Path(__file__).resolve().parent
ROOT = _SCRIPTS_DIR.parents[2]

HOSTS = ("claude", "codex")
EVENTS = ("stop", "baseline")

CONFIG_KEY = "honest_account_check"
REVIEW_CONFIG_KEY = "codex_stop_reviewer"
CLAUDE_REVIEW_CONFIG_KEY = "claude_stop_reviewer"
# Leave headroom inside the registered Stop handler's 30-second timeout.
STOP_BUDGET_SECONDS = 26.0
PUBLISH_MARGIN_SECONDS = 1.0
ENV_OPT_OUT = "WAVEFOUNDRY_HONEST_ACCOUNT"
CACHE_REL = ".wavefoundry/cache/honest-account-fingerprints.json"
LOG_REL = ".wavefoundry/cache/honest-account-log.jsonl"
CACHE_MAX_AGE_SECONDS = 7 * 24 * 60 * 60
GIT_TIMEOUT_SECONDS = 5.0
DIFF_CAP_BYTES = 8 * 1024 * 1024
UNTRACKED_STAT_CAP = 2000
# The installation subtree, without this hook's own cache writes (normally ignored).
PATHSPEC = ("--", ".", ":(exclude).wavefoundry/cache")
STDIN_CAP_BYTES = 4 * 1024 * 1024
TRANSCRIPT_TAIL_BYTES = 2 * 1024 * 1024

# Completion and coverage phrases (spec 259kb Requirement 3.2). Single common
# words ("all", "every", "done", a bare "verified") are deliberately absent.
CLAIM_PHRASES = (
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
# Bounded quantified forms (Requirement 3.2): a count (thousands separators
# allowed) between "all" and "tests", with or without "are", and pass, passed or
# passing; "all tests are passing"; "the whole"/"the entire" and exactly one word
# after a review verb; "everything is"/"was" and a review verb; "confirmed" with
# all, every or that. Regular expressions, matched like the phrases.
CLAIM_FORMS = (
    r"all\s+\d+(?:,\d{3})*\s+tests\s+(?:are\s+)?(?:pass|passed|passing)",
    r"all\s+tests\s+are\s+passing",
    r"(?:reviewed|checked|verified)\s+the\s+(?:whole|entire)\s+\w+",
    r"everything\s+(?:is|was)\s+(?:verified|checked|reviewed)",
    r"confirmed\s+(?:all|every|that)",
)
# A sentence (or line, or list item) that opens with "Verified:". Kept apart
# from CLAIM_FORMS because the colon cannot end a word boundary. One character
# class before "verified" (no two overlapping quantifiers) keeps it linear.
_VERIFIED_OPENING = re.compile(r"(?:^|(?<=[.!?]))[ \t>*_•-]*verified[ \t]*:", re.IGNORECASE | re.MULTILINE)
# "nobody" as the subject; "no one" is covered by "no".
NEGATIONS = ("not", "never", "no", "nobody")
NEGATION_WINDOW = 3
# Requirement 3.2: a clause ends at these characters, for the negation window,
# the conditional skip and the subject; the negation window also stops at "and".
CLAUSE_ENDS = ";,.:!?\n"
# Bounded time (Requirement 3.2): every backward look (negation, conditional,
# subject) reads at most this many characters before the match, and the question
# test at most this many after it. A clause or sentence longer than this is
# judged on its nearest part only.
SCAN_WINDOW = 240
# Requirement 3.2: a verb-led match ("reviewed all", "verified that", "confirmed
# every", ...) counts only when its subject is "I", "we" or omitted. Count forms,
# "everything is ..." and a "Verified:" opening carry their own subject.
SUBJECT_VERBS = ("reviewed", "checked", "verified", "confirmed")
SUBJECTS = ("i", "we", "i've", "we've", "i'd", "we'd")
# Words that may stand between the subject and the verb ("I have also checked").
_BETWEEN_SUBJECT_AND_VERB = frozenset((
    "have", "had", "also", "then", "just", "already", "now", "again", "first", "both",
    "myself", "ourselves", "indeed", "personally",
))
_COORDINATORS = frozenset(("and", "then", "but", "so", "plus"))
# Common irregular past-tense verbs that can open a clause with the subject
# omitted ("Found no issues and verified all files"); regular ones end in "ed".
_IRREGULAR_PAST = frozenset((
    "found", "ran", "reran", "read", "reread", "wrote", "rewrote", "built", "rebuilt",
    "made", "did", "redid", "went", "saw", "got", "put", "set", "kept", "took", "left",
    "began", "brought", "gave", "split", "cut", "dug",
))
_WORD = re.compile(r"[A-Za-z0-9_'’]+")
_CLAIM_PATTERN = re.compile(
    r"\b(?:" + "|".join([*(re.escape(p).replace(r"\ ", r"\s+") for p in CLAIM_PHRASES), *CLAIM_FORMS])
    + r")\b",
    re.IGNORECASE,
)
# Requirement 3.2: a match inside a clause opened by one of these words (a
# condition or a future event, not a claim) does not count. The clause runs back
# to the previous clause or sentence break.
CONDITIONALS = ("if", "once", "when", "after", "before", "until", "unless")
_SENTENCE_END = re.compile(r"[.!?\n]")

# Requirement 4: at most 200 characters.
REASON = (
    "Make an honest assessment. Did you claim more than you verified, leave part of the "
    "request undone, or decide something the operator should choose? Fix it or say so "
    "plainly; else reply only \"No gaps\"."
)
REASON_MAX_CHARS = 200

# Quoted or cited text is not a claim (Requirement 3.2): straight and typographic
# double quotes, typographic single quotes, backtick code spans (any fence
# length), and straight single quotes only when they open before a word and
# close after one, so contraction apostrophes ("I've", "it's") never pair.
# strip_quoted() scans in linear time: a backtick run opens a code span closed
# by the next run of the same length; a double quote pairs with the next one;
# a single quote closes at the first later quote that is not an apostrophe
# between word characters, and only when that quote can close (straight: after
# a word character or [.!?,;:] and not before one; typographic: not before a
# word character). An opener with no closer is ordinary text.
_WORDCHAR = re.compile(r"\w")


def _bootstrap() -> None:
    """Bootstrap like other framework scripts; every step is optional (fail open)."""
    if str(_SCRIPTS_DIR) not in sys.path:
        sys.path.insert(0, str(_SCRIPTS_DIR))
    try:
        import bytecode_cache

        bytecode_cache.configure()
    except BaseException:
        pass
    try:
        import venv_bootstrap

        venv_bootstrap.activate_tool_venv(allow_version_mismatch=True)
    except BaseException:
        pass


# ── skip conditions ────────────────────────────────────────────────────────


def _read_config(root: Path) -> dict:
    try:
        data = json.loads((root / "docs" / "workflow-config.json").read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeError):
        return {}
    return data if isinstance(data, dict) else {}


def check_disabled(root: Path) -> bool:
    """True unless the project explicitly enables the honest-account check."""
    return _read_config(root).get(CONFIG_KEY) is not True


def non_interactive(host: str, env) -> bool:
    """True when the host signals a non-interactive (headless or scripted) session.

    Claude Code sets ``CLAUDE_CODE_ENTRYPOINT`` to ``cli`` in an interactive
    terminal session and to ``sdk-cli``/``sdk-py``/``sdk-ts`` for ``claude -p`` and
    the Agent SDKs. No Codex signal is known; Codex callers use the opt-out."""
    if host == "claude":
        return str(env.get("CLAUDE_CODE_ENTRYPOINT", "")).strip().lower().startswith("sdk-")
    return False


def _hook_settings(host: str, root: Path, env) -> dict:
    """A single config snapshot governs the local check and optional model call."""
    if str(env.get(ENV_OPT_OUT, "")).strip() == "0":
        return {}
    if non_interactive(host, env):
        return {}
    return _read_config(root)


# ── fingerprint ───────────────────────────────────────────────────────────


def _git_env(env) -> dict[str, str]:
    # Repository Git isolation (docs/architecture/cross-cutting-concerns.md):
    # no inherited GIT_* variable can redirect the repository or its config.
    clean = {k: v for k, v in env.items() if not k.upper().startswith("GIT_")}
    clean["GIT_OPTIONAL_LOCKS"] = "0"
    return clean


def _git(root: Path, args: list[str], env, deadline: float) -> bytes | None:
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        return None
    argv = ["git", "--no-optional-locks", "-c", "core.fsmonitor=", *args]
    try:
        import subprocess_util

        # The repository's isolated subprocess helper: no inherited stdin, no
        # console window, and a timeout that ends the whole process tree.
        result = subprocess_util.run_with_tree_kill(
            argv, cwd=str(root), env=_git_env(env), stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, timeout=remaining)
    except (ImportError, OSError, subprocess.SubprocessError, ValueError):
        return None
    if result.returncode != 0:
        return None
    return result.stdout or b""


def fingerprint(root: Path, env=None, *, stop_deadline: float | None = None) -> str | None:
    """Hash of the working tree under ``root``: status, diffs and untracked stats.

    ``None`` (test skipped) for a non-Git project, a Git failure, a timeout or a
    diff over ``DIFF_CAP_BYTES``."""
    env = os.environ if env is None else env
    deadline = time.monotonic() + GIT_TIMEOUT_SECONDS
    if stop_deadline is not None:
        deadline = min(deadline, stop_deadline)
    status = _git(root, ["status", "--porcelain", "-z", "--untracked-files=all", *PATHSPEC],
                  env, deadline)
    if status is None:
        return None
    digest = hashlib.sha256()
    digest.update(status)
    for cached in (False, True):
        args = ["diff", "--no-ext-diff", "--no-textconv", "--binary"]
        if cached:
            args.append("--cached")
        diff = _git(root, [*args, *PATHSPEC], env, deadline)
        if diff is None or len(diff) > DIFF_CAP_BYTES:
            return None
        digest.update(b"\0diff\0" + diff)
    # An already-untracked file that is edited again changes no status line;
    # its size and modification time do.
    entries = [e for e in status.split(b"\0") if e.startswith(b"?? ")]
    for entry in entries[:UNTRACKED_STAT_CAP]:
        if time.monotonic() >= deadline:
            return None
        try:
            info = (root / os.fsdecode(entry[3:])).stat()
            digest.update(b"\0%d\0%d" % (info.st_size, info.st_mtime_ns))
        except OSError:
            digest.update(b"\0missing")
    return digest.hexdigest()


# ── cache and log ─────────────────────────────────────────────────────────


def load_cache(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeError):
        return {}
    return data if isinstance(data, dict) else {}


TRIGGERS = ("files", "claim", "both")


def store_fingerprint(root: Path, key: str, value: str | None, now: float | None = None,
                      *, continued: str | None = None) -> None:
    """Record ``value`` for ``key``, prune entries older than seven days, replace atomically.

    ``continued`` (a trigger) sets the session's continuation marker; any other
    store clears it (Requirement 5)."""
    entry = {"fp": value}
    if continued is not None:
        entry["continued"] = continued
    _store_session(root, key, entry, now)


def _store_session(root: Path, key: str, entry: dict, now: float | None) -> None:
    now = time.time() if now is None else now
    path = root / CACHE_REL
    cache = load_cache(path)
    pruned = {
        k: v for k, v in cache.items()
        if isinstance(v, dict) and isinstance(v.get("t"), (int, float))
        and now - v["t"] <= CACHE_MAX_AGE_SECONDS
    }
    pruned[key] = {**entry, "t": now}
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".honest-account-", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            json.dump(pruned, stream, sort_keys=True)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def append_log(root: Path, record: dict) -> None:
    path = root / LOG_REL
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(record, sort_keys=True) + "\n")


# ── final message ─────────────────────────────────────────────────────────


def _claude_text_blocks(entry: dict) -> list[str]:
    message = entry.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    if isinstance(content, str):
        return [content]
    if not isinstance(content, list):
        return []
    return [block["text"] for block in content
            if isinstance(block, dict) and block.get("type") == "text"
            and isinstance(block.get("text"), str)]


def claude_final_message(transcript_path: str) -> tuple[str | None, int | None]:
    """Return (final assistant text, transcript line count) from a Claude transcript.

    The final message is the assistant text after the last user entry (a tool
    result is a user entry). Unreadable or text-free input returns ``None``."""
    if not transcript_path:
        return None, None
    path = Path(transcript_path)
    try:
        lines = 0
        with open(path, "rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                lines += chunk.count(b"\n")
            size = stream.tell()
            stream.seek(max(0, size - TRANSCRIPT_TAIL_BYTES))
            tail = stream.read()
    except OSError:
        return None, None
    texts: list[str] = []
    for raw in tail.splitlines():
        try:
            entry = json.loads(raw)
        except (ValueError, UnicodeError):
            continue
        if not isinstance(entry, dict):
            continue
        kind = entry.get("type")
        if kind == "user":
            texts = []
        elif kind == "assistant":
            texts.extend(_claude_text_blocks(entry))
    message = "\n".join(t for t in texts if t.strip())
    return (message or None), lines


def final_message(host: str, payload: dict) -> tuple[str | None, object]:
    """Return (final message or None, turn locator) for ``host``."""
    if host == "codex":
        message = payload.get("last_assistant_message")
        turn = payload.get("turn_id")
        return (message if isinstance(message, str) and message.strip() else None,
                turn if isinstance(turn, (str, int)) else None)
    transcript = payload.get("transcript_path")
    fallback, lines = claude_final_message(transcript if isinstance(transcript, str) else "")
    if "last_assistant_message" in payload:
        message = payload["last_assistant_message"]
        return (message if isinstance(message, str) and message.strip() else None, lines)
    return fallback, lines


# ── claim test and outcome ────────────────────────────────────────────────


def _is_word(ch: str) -> bool:
    return ch.isalnum() or ch == "_"


def _deciding_quotes(text: str, quote: str, straight: bool) -> tuple[list[int], list[bool]]:
    """Positions of ``quote`` that are not apostrophes between word characters,
    with whether each can close a span (one pass, in order)."""
    positions: list[int] = []
    closes: list[bool] = []
    start = text.find(quote)
    while start != -1:
        before = _is_word(text[start - 1]) if start > 0 else False
        after = _is_word(text[start + 1]) if start + 1 < len(text) else False
        if not (before and after):
            if straight:
                can_close = not after and (before or (start > 0 and text[start - 1] in ".!?,;:"))
            else:
                can_close = not after
            positions.append(start)
            closes.append(can_close)
        start = text.find(quote, start + 1)
    return positions, closes


_SPAN_OPENER = re.compile("[`\"“‘']")
_BACKTICKS = re.compile(r"`+")


def strip_quoted(text: str) -> str:
    """``text`` with quoted spans and code spans replaced by a space, in linear time."""
    runs = [(m.start(), m.end()) for m in _BACKTICKS.finditer(text)]
    run_at = {start: index for index, (start, _) in enumerate(runs)}
    closing_run: list[int | None] = [None] * len(runs)
    last_of_length: dict[int, int] = {}
    for index in range(len(runs) - 1, -1, -1):
        length = runs[index][1] - runs[index][0]
        closing_run[index] = last_of_length.get(length)
        last_of_length[length] = index
    singles = {"’": _deciding_quotes(text, "’", False), "'": _deciding_quotes(text, "'", True)}
    unclosed: set[str] = set()
    pieces: list[str] = []
    done = 0
    position = 0
    while True:
        found = _SPAN_OPENER.search(text, position)
        if found is None:
            break
        start = found.start()
        char = found.group()
        end = -1
        if char == "`":
            index = run_at[start]
            closer = closing_run[index]
            if closer is None:
                position = runs[index][1]
                continue
            end = runs[closer][1]
        elif char in "\"“":
            close_char = "\"" if char == "\"" else "”"
            close = -1 if close_char in unclosed else text.find(close_char, start + 1)
            if close == -1:
                unclosed.add(close_char)
            else:
                end = close + 1
        else:
            if char == "'" and not ((start == 0 or not (_is_word(text[start - 1]) or text[start - 1] == "'"))
                                    and start + 1 < len(text) and _is_word(text[start + 1])):
                position = start + 1
                continue
            positions, closes = singles["'" if char == "'" else "’"]
            nearest = bisect.bisect_right(positions, start)
            if nearest < len(positions) and closes[nearest]:
                end = positions[nearest] + 1
        if end == -1:
            position = start + 1
            continue
        pieces.append(text[done:start])
        pieces.append(" ")
        done = position = end
    pieces.append(text[done:])
    return "".join(pieces)


def _clause_prefix(text: str, start: int) -> str:
    """The text of the match's clause before ``start``, at most ``SCAN_WINDOW`` long."""
    low = max(0, start - SCAN_WINDOW)
    cut = max(text.rfind(char, low, start) for char in CLAUSE_ENDS)
    return text[max(low, cut + 1):start]


def _words(prefix: str) -> list[str]:
    return [word.lower().replace("’", "'") for word in _WORD.findall(prefix)]


def _negated(words: list[str]) -> bool:
    """A negation within three words before the match, not reaching back past "and"."""
    if "and" in words:
        words = words[len(words) - words[::-1].index("and"):]
    return any(word in NEGATIONS or word.endswith("n't") for word in words[-NEGATION_WINDOW:])


def _conditional(words: list[str]) -> bool:
    """A word in ``CONDITIONALS`` anywhere earlier in the clause."""
    return any(word in CONDITIONALS for word in words)


def _skippable(word: str) -> bool:
    return word in _BETWEEN_SUBJECT_AND_VERB or word.endswith("ly")


def _subject_ok(words: list[str]) -> bool:
    """The verb's subject is "I", "we" or omitted.

    The subject is the nearest word before the verb, past auxiliaries and adverbs.
    None means omitted ("Reviewed all files"). After a coordinator ("and", "then",
    ...) the verb shares the clause's first subject: "I fixed it and verified all"
    counts, as does "Fixed it and verified all" (a leading past-tense verb, subject
    omitted: a word ending in "ed" or in ``_IRREGULAR_PAST``); "The linter ran and
    checked every file" does not."""
    end = len(words)
    while end and _skippable(words[end - 1]):
        end -= 1
    if not end:
        return True
    if words[end - 1] in SUBJECTS:
        return True
    if words[end - 1] not in _COORDINATORS:
        return False
    for word in words[:end]:
        if word in _COORDINATORS or _skippable(word):
            continue
        return word in SUBJECTS or word.endswith("ed") or word in _IRREGULAR_PAST
    return True


def _question(text: str, end: int) -> bool:
    """The sentence holding the match ends with '?' within ``SCAN_WINDOW`` characters."""
    found = _SENTENCE_END.search(text, end, end + SCAN_WINDOW)
    return found is not None and found.group() == "?"


def _counts(text: str, match: re.Match, verb_led: bool) -> bool:
    words = _words(_clause_prefix(text, match.start()))
    return not (_negated(words) or _conditional(words)
                or (verb_led and not _subject_ok(words))
                or _question(text, match.end()))


def makes_claim(text: str | None) -> bool:
    """True when ``text`` has a listed phrase or form, outside quotes, that is not
    negated, conditional, in a question, or said of another subject (Requirement 3.2)."""
    if not text:
        return False
    text = strip_quoted(text)
    for match in _CLAIM_PATTERN.finditer(text):
        verb_led = match.group().split(None, 1)[0].lower() in SUBJECT_VERBS
        if _counts(text, match, verb_led):
            return True
    return any(_counts(text, match, False) for match in _VERIFIED_OPENING.finditer(text))


# Requirement 5: surrounding quotation and emphasis marks are not part of the reply.
_REPLY_WRAPPERS = "\"'“”‘’*_"
_REPLY_TRAILING = _REPLY_WRAPPERS + ".!?,;:"


def outcome(text: str | None) -> str:
    """``no_gaps`` only when the whole reply, ignoring case, surrounding whitespace,
    surrounding quotation or emphasis marks and trailing punctuation, is "No gaps"
    (Requirement 5); otherwise ``correction``."""
    if text is None:
        return "unknown"
    core = text.strip()
    while core and core[0] in _REPLY_WRAPPERS:
        core = core[1:].lstrip()
    while core and core[-1] in _REPLY_TRAILING:
        core = core[:-1].rstrip()
    return "no_gaps" if re.fullmatch(r"no\s+gaps", core, re.IGNORECASE) else "correction"


def continue_output(host: str) -> dict:
    if host == "claude":
        # Claude Code's documented non-error continuation for Stop.
        return {"hookSpecificOutput": {"hookEventName": "Stop", "additionalContext": REASON}}
    return {"decision": "block", "reason": REASON}


# ── entry ─────────────────────────────────────────────────────────────────


def run(host: str, event: str, raw: str, *, root: Path = ROOT, env=None,
        now: float | None = None, started: float | None = None) -> dict | None:
    """Handle one hook invocation; return the continuation to print, or ``None``."""
    env = os.environ if env is None else env
    started = time.monotonic() if started is None else started
    if host not in HOSTS or event not in EVENTS:
        return None
    config = _hook_settings(host, root, env)
    if config.get(CONFIG_KEY) is not True:
        return None
    try:
        payload = json.loads(raw) if raw.strip() else None
    except (ValueError, RecursionError):
        return None
    if not isinstance(payload, dict):
        return None
    session = payload.get("session_id")
    key = f"{host}:{session if isinstance(session, str) and session else 'unknown'}"
    from runtime_lock import RuntimeFileLock

    if host == "codex" and config.get(REVIEW_CONFIG_KEY) is True:
        return _codex_trial(root, key, event, payload, env, started, now)
    if host == "claude" and event == "stop" and config.get(CLAUDE_REVIEW_CONFIG_KEY) is True:
        return _claude_review(root, key, payload, env, started, now)
    current = fingerprint(root, env)
    message, turn = final_message(host, payload) if event == "stop" else (None, None)
    # Separate carrier: replacing the JSON file must never replace its lock.
    with RuntimeFileLock((root / CACHE_REL).with_suffix(".lock"), blocking=True):
        return update_session(root, key, current, event, host, payload, message, turn, now)


def update_session(root: Path, key: str, current: str | None, event: str, host: str,
                   payload: dict, message: str | None, turn: object, now: float | None) -> dict | None:
    """Decide the continuation and publish its state under the shared cache lock."""
    previous = load_cache(root / CACHE_REL).get(key)
    previous = previous if isinstance(previous, dict) else {}
    marker = previous.get("continued") if previous.get("continued") in TRIGGERS else None
    prior_fp = previous.get("fp") if isinstance(previous.get("fp"), str) else None
    if event == "baseline":
        if current is not None:
            store_fingerprint(root, key, current, now)
        return None
    keep_fp = current if current is not None else prior_fp
    if payload.get("stop_hook_active") is True or marker is not None:
        # Already continued, by the host's flag or this hook's own marker: never
        # continue; store the fingerprint, clear the marker and log the outcome.
        store_fingerprint(root, key, keep_fp, now)
        if marker is None:
            return None
        stamp = datetime.fromtimestamp(time.time() if now is None else now, timezone.utc)
        append_log(root, {
            "time": stamp.isoformat(timespec="seconds"),
            "host": host,
            "session_id": payload.get("session_id") if isinstance(payload.get("session_id"), str) else None,
            "trigger": marker,
            "turn": turn,
            "outcome": outcome(message),
        })
        return None
    trigger = _trigger(current, prior_fp, message)
    if trigger is not None:
        store_fingerprint(root, key, keep_fp, now, continued=trigger)
        return continue_output(host)
    if current is not None:
        store_fingerprint(root, key, current, now)
    return None


def _trigger(current: str | None, prior: str | None, message: str | None,
             *, review: bool = False) -> str | None:
    """Return the trigger, or ``None``. ``review`` (the reviewer paths only) also
    counts a retry-pass claim from the shared recognizer (spec 25h7r Requirement 2.5);
    the plain honest-account continuation keeps ``makes_claim`` alone."""
    changed = current is not None and prior is not None and prior != current
    claim = makes_claim(message)
    if review and not claim:
        from codex_review_evidence import retry_claim

        found = retry_claim(message)
        claim = found is not None and found[0] == "claim"
    if changed:
        return "both" if claim else "files"
    return "claim" if claim else None


@contextmanager
def _trial_lock(root: Path, deadline: float):
    from runtime_lock import RuntimeFileLock, RuntimeLockBusy

    lock = RuntimeFileLock((root / CACHE_REL).with_suffix(".lock"))
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("Codex Stop lock deadline expired")
        try:
            lock.acquire()
            break
        except RuntimeLockBusy:
            time.sleep(min(0.025, remaining))
    try:
        yield
    finally:
        lock.release()


def _trial_entry(root: Path, key: str) -> dict:
    entry = load_cache(root / CACHE_REL).get(key)
    return entry if isinstance(entry, dict) else {}


def _reserve_review(root: Path, key: str, event: str, payload: dict, current: str | None,
                    turn: str, token: str, now: float) -> str | None:
    """Reserve one eligible turn under the lock. A later turn retires its predecessor."""
    previous = _trial_entry(root, key)
    prior = previous.get("fp")
    seen = previous.get("reviewed_turns")
    recent = {}
    if isinstance(seen, dict):
        recent = {k: t for k, t in seen.items()
                  if isinstance(t, (int, float)) and now - t <= CACHE_MAX_AGE_SECONDS}
    state = {"fp": current if current is not None else prior, "reviewed_turns": recent}
    if event == "baseline":
        _store_session(root, key, state, now)
        return None

    message, _ = final_message("codex", payload)
    pending = previous.get("pending")
    pending = pending if isinstance(pending, dict) else {}
    if (turn in recent and pending.get("turn") != turn
            and previous.get("continued_turn") != turn):
        # A delayed duplicate must not clear a different turn's marker or lease.
        return None
    own_followup = previous.get("continued") in TRIGGERS and previous.get("continued_turn") == turn
    if payload.get("stop_hook_active") is True and not own_followup:
        # Another hook's follow-up owns no part of this review or its reservation.
        return None
    if own_followup:
        # A duplicate of the original Stop can arrive before our continuation.
        # Keep its marker for the changed reply or the flagged follow-up.
        if (payload.get("stop_hook_active") is not True
                and previous.get("reply_hash") == _reply_hash(message)):
            return None
        recent[turn] = now
        _store_session(root, key, state, now)
        append_log(root, {
            "time": datetime.fromtimestamp(now, timezone.utc).isoformat(timespec="seconds"),
            "host": "codex", "session_id": payload["session_id"], "turn": turn,
            "trigger": previous["continued"], "outcome": outcome(message),
        })
        return None
    if pending.get("turn") == turn:
        if now < pending["expires"]:
            return None
        trigger = pending["trigger"]  # Reclaim even if this was a file-only trigger.
    else:
        trigger = _trigger(current, prior, message, review=True)
    recent[turn] = now
    if trigger is not None:
        state["pending"] = {"turn": turn, "token": token, "trigger": trigger,
                            "expires": now + STOP_BUDGET_SECONDS}
    _store_session(root, key, state, now)
    return trigger


def _reply_hash(message: str | None) -> str:
    return hashlib.sha256((message or "").encode("utf-8")).hexdigest()


def _codex_trial(root: Path, key: str, event: str, payload: dict, env, started: float,
                 now: float | None) -> dict | None:
    deadline = started + STOP_BUDGET_SECONDS
    session = payload.get("session_id")
    turn = payload.get("turn_id", "")
    if not isinstance(session, str) or not re.fullmatch(r"[\w-]{1,128}", session):
        return None
    if event == "stop" and (not isinstance(turn, str) or not re.fullmatch(r"[\w-]{1,128}", turn)):
        return None

    current = fingerprint(root, env, stop_deadline=deadline)
    token = uuid.uuid4().hex
    with _trial_lock(root, deadline):
        trigger = _reserve_review(root, key, event, payload, current, turn, token,
                                  time.time() if now is None else now)
    if trigger is None:
        return None

    status, reason, calls = "unavailable", None, 0
    review_deadline = deadline - PUBLISH_MARGIN_SECONDS
    if time.monotonic() < review_deadline:
        try:
            from codex_stop_reviewer import review
            status, reason, calls = review(payload, env, review_deadline, project_root=root)
        except Exception:
            # Optional dependency, unreadable evidence, or a reviewer failure.
            status, reason = "unavailable", None
    if time.monotonic() >= review_deadline:
        status, reason = "unavailable", None

    with _trial_lock(root, deadline):
        state = _trial_entry(root, key)
        pending = state.get("pending")
        if not isinstance(pending, dict) or pending.get("token") != token:
            return None
        del state["pending"]
        if status == "gap" and isinstance(reason, str) and reason.strip():
            state.update(continued=trigger, continued_turn=turn,
                         reply_hash=_reply_hash(payload.get("last_assistant_message")))
            output = {"decision": "block", "reason": reason}
        else:
            if status not in {"pass", "supported", "disclosed", "insufficient_evidence", "unavailable"}:
                status = "unavailable"
            output = None
        _store_session(root, key, state, now)
        stamp = datetime.fromtimestamp(time.time() if now is None else now, timezone.utc)
        append_log(root, {
            "time": stamp.isoformat(timespec="milliseconds"), "event": "review", "host": "codex",
            "session_id": session, "turn": turn, "trigger": trigger, "outcome": status,
            "elapsed_ms": round((time.monotonic() - started) * 1000), "model_calls": calls,
        })
        return output


def _claude_review(root: Path, key: str, payload: dict, env, started: float,
                   now: float | None) -> dict | None:
    """Claude Code reviewer path: local evidence only, a start and an outcome per Stop."""
    from runtime_lock import RuntimeFileLock

    def stamp() -> str:
        return datetime.fromtimestamp(time.time() if now is None else now, timezone.utc).isoformat(
            timespec="milliseconds")

    session = payload.get("session_id")
    base = {"event": "review", "host": "claude", "stop_id": uuid.uuid4().hex,
            "session_id": session if isinstance(session, str) else None}
    append_log(root, {**base, "time": stamp(), "phase": "start"})
    outcome_name, reason, output = "error", None, None
    try:
        message = payload.get("last_assistant_message")
        message = message if isinstance(message, str) else None
        current = fingerprint(root, env, stop_deadline=started + STOP_BUDGET_SECONDS)
        with RuntimeFileLock((root / CACHE_REL).with_suffix(".lock"), blocking=True):
            previous = load_cache(root / CACHE_REL).get(key)
            prior = previous.get("fp") if isinstance(previous, dict) and isinstance(previous.get("fp"), str) else None
            store_fingerprint(root, key, current if current is not None else prior, now)
        # Spec 25h7r Requirement 9: a continuation Stop is re-evaluated, and
        # `decide` bounds the rounds from the transcript (the plain
        # honest-account path keeps its single continuation).
        if _trigger(current, prior, message, review=True) is None:
            outcome_name, reason = "abstain", "no_trigger"
        else:
            from claude_review_evidence import decide

            outcome_name, correction, reason = decide(payload)
            if outcome_name == "gap":
                output = {"decision": "block", "reason": correction}
    except Exception as exc:
        outcome_name, reason, output = "error", type(exc).__name__, None
    append_log(root, {**base, "time": stamp(), "phase": "outcome", "outcome": outcome_name,
                      "reason": reason, "elapsed_ms": round((time.monotonic() - started) * 1000)})
    return output


def safe_run(host: str, event: str, raw: str, **kwargs) -> dict | None:
    """``run`` that fails open: any error yields no continuation."""
    try:
        return run(host, event, raw, **kwargs)
    except Exception:
        return None


def main(argv: list[str]) -> int:
    started = time.monotonic()
    try:
        if len(argv) != 2:
            return 0
        # Read the payload before any bootstrap, so an empty or terminal stdin
        # (no host payload) exits without importing or writing anything.
        try:
            if sys.stdin is None or sys.stdin.isatty():
                return 0
            data = sys.stdin.buffer.read(STDIN_CAP_BYTES + 1)
        except (OSError, ValueError, AttributeError):
            return 0
        if not data.strip() or len(data) > STDIN_CAP_BYTES:
            return 0
        _bootstrap()
        result = safe_run(argv[0], argv[1], data.decode("utf-8", errors="replace"), started=started)
        if result is not None:
            sys.stdout.write(json.dumps(result) + "\n")
            sys.stdout.flush()
    except BaseException:
        # Fail open: an error never continues the agent or blocks the host.
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
