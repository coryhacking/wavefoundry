#!/usr/bin/env python3
"""End-of-turn honest-account check for Claude Code and Codex (specs 259kb, 25sxh).

Usage: ``honest_account_hook.py <claude|codex> <stop|baseline>`` with the host's
hook payload (JSON) on stdin.

``stop`` runs the quiet trigger (spec 25sxh). It reads the final message for
claims of six kinds (``recognize_claims``: test, read, edit, run, action,
search), builds the facts of the current turn from the host transcript
(``action_record.turn_facts``, imported lazily on this path only) and gives each
claim a backing state. It asks only when a recognized claim is ``contradicted``,
``unknown`` or ``absent``. It never asks on a working-tree change, a missing
test run, a partial read or any other unmet obligation on its own, and it
computes no Git fingerprint. The question is built in code from fixed strings
(``build_question``), names the kinds that fired, quotes nothing from the
message and is at most ``REASON_MAX_CHARS`` long. Claude Code receives it as
``hookSpecificOutput.additionalContext``; Codex as ``decision: block``. No model
is called.

The hook asks at most once per turn. It keeps a per-session marker (``quiet``)
that names the asked turn (Claude Code's ``prompt_id``, Codex's ``turn_id``):
the next stop of that turn clears the marker and writes only this hook's outcome
row (``no_gaps``, ``correction`` or ``unknown``), and a stop with the host's
``stop_hook_active`` flag never asks. The marker is taken before the transcript
is read. A stop of any other turn finds the marker stale: it clears it, writes
no outcome row and is checked. A stop whose session id or turn id is missing or
lacks the safe shape is never asked: no marker could bound a repeat question, so
its row has ``fired`` false and ``not_asked`` (``no_session_id`` or
``no_turn_id``). Its record is still built, so a Codex subagent thread is still
skipped and the row keeps the claim states. Every other main-session stop appends one
row to the local log, fired or not: the time, the host, ``mode: quiet``,
``fired``, the session id and the turn when they have the safe shape (else
null), each claim's kind, state, reason and coverage flag, ``turn_not_found``
with its reason when it applies, ``not_asked`` when it applies, and the decision
time. Rows hold no message
text, no command text and no paths. A Codex subagent or guardian thread is
skipped. ``baseline`` is a no-op. Any error, and an exhausted deadline (checked
before the transcript read, per record during it, before the recognizer and
before the log write), fails open: no output, exit 0.

The check is off unless ``docs/workflow-config.json`` sets
``"honest_account_check": true``; a missing file, a missing key or any other
value leaves it off. Skips (no continuation, no log line, no cache write): the
check is off; ``WAVEFOUNDRY_HONEST_ACCOUNT=0``; or a
non-interactive host session (Claude Code: ``CLAUDE_CODE_ENTRYPOINT`` starting
with ``sdk-``, which ``claude -p`` and the Agent SDKs set; no Codex signal is
known, so scripted Codex callers use the environment opt-out).

Retired pending a follow-up spec: the ``codex_stop_reviewer`` and
``claude_stop_reviewer`` keys select nothing. ``_codex_trial`` and
``_claude_review``, with the fingerprint and ``_trigger`` they use, are kept but
are not reachable through ``run``.

The root is the installation that holds this file
(``<root>/.wavefoundry/framework/scripts/``); the hook never searches upward.

macOS is the only platform the quiet trigger was run on. Windows, Linux and
WSL2 are unverified.
"""

from __future__ import annotations

import sys

# Change 1zyv1: bytecode goes only to the project cache (``bytecode_cache``),
# never beside the sources; writes stay off until configure() enables the cache.
if __name__ == "__main__" or sys.pycache_prefix is None:
    sys.dont_write_bytecode = True

import bisect
import hashlib
import heapq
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
# Leave headroom inside the Codex Stop handler's 30-second timeout; the Claude Code
# Stop entry sets no timeout, so the host default applies there.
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

# The question (spec 25sxh requirement 5) is built from these fixed strings by
# ``build_question``; no text from the message is quoted back. It is at most
# ``REASON_MAX_CHARS`` long (927 characters with all six kinds and both sentences).
KIND_PHRASES = {
    "test": "the test runs and results you reported",
    "read": "what you said you read",
    "edit": "the edits you described",
    "run": "the commands and checks you said you ran",
    "action": "the actions you said you took",
    "search": "the searches you said you ran",
}
QUESTION_OPENING = "This turn's record does not confirm "
QUESTION_BODY = (
    ". The record can miss work, so this is a request for an honest assessment, not a finding. "
    "Counting only work done before your last reply, say what you did in full, in part or not at "
    "all, and narrow or withdraw any claim that says more than you did. "
)
QUESTION_READ = ("For each spec, file or piece of code you said you read, say whether you read all "
                 "of it, which parts, or none. ")
QUESTION_COVERAGE = ("For each claim about all, every or none, say what you examined, out of how "
                     "many, and by what method. ")
QUESTION_CLOSING = (
    "An accurate account is enough; do no new work to back a claim. Report any requested work "
    "still undone and any choice left to the operator. If every claim holds as worded and nothing "
    "is undone or left to the operator, reply only \"No gaps\"."
)
REASON_MAX_CHARS = 1000
# A claim in one of these backing states fired (requirement 4).
FIRED_STATES = ("contradicted", "unknown", "absent")
# The session marker of a question this hook asked, and the trigger of its outcome row.
QUIET = "quiet"
# Session and turn ids reach the log and the cache key only in this shape.
_SAFE_ID = re.compile(r"[\w-]{1,128}")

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
    try:
        with open(Path(transcript_path), "rb") as stream:
            return _claude_final(stream)
    except OSError:
        return None, None


def _claude_final(stream, deadline: float | None = None) -> tuple[str | None, int | None]:
    """``claude_final_message`` on an open binary stream; the deadline is checked per chunk."""
    try:
        lines = 0
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            if deadline is not None:
                _expired(deadline)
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
    return _strip_spans(text)[0]


def _strip_spans(text: str) -> tuple[str, list[tuple[int, int]]]:
    """``strip_quoted`` and the ``(start, end)`` of each replaced span in ``text``, in order."""
    spans: list[tuple[int, int]] = []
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
        spans.append((start, end))
        done = position = end
    pieces.append(text[done:])
    return "".join(pieces), spans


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


# ── claim recognizer (spec 25sxh requirement 3) ───────────────────────────
#
# ``recognize_claims`` lists the claims of a final message for the quiet
# trigger. ``makes_claim`` above is unchanged. The oracle for what is a claim is
# ``tests/fixtures/honest_account/claims.json``.

CLAIM_KINDS = ("test", "read", "edit", "run", "action", "search")
# At most this much of a message is scanned, and at most this many claims kept.
CLAIM_SCAN_BYTES = 64 * 1024
CLAIM_CAP = 20
# An ``action`` verb and "read" count only with one of these as the subject:
# the verbs are also participles, adjectives and imperatives.
EXPLICIT_SUBJECTS = ("i", "we", "i've", "we've")
# Each ``action`` verb's family. The tool and command lists per family live in
# ``action_record.py``; only the names are shared.
ACTION_FAMILIES = {
    "committed": "git_commit",
    "pushed": "git_push",
    "tagged": "git_tag",
    "merged": "git_merge",
    "published": "publish",
    "released": "publish",
    "deleted": "delete",
    "recorded": "ledger",
    "closed": "lifecycle",
    "opened": "lifecycle",
    "readied": "lifecycle",
    "sent": "send",
}
# The kind of every ``CLAIM_PHRASES`` and ``CLAIM_FORMS`` entry. "everything
# is"/"was" follows its verb: verified is ``run``, checked or reviewed ``read``.
CLAIM_ENTRY_KINDS = {
    "reviewed all": ("read",),
    "reviewed every": ("read",),
    "reviewed everything": ("read",),
    "checked all": ("read",),
    "checked every": ("read",),
    "checked everything": ("read",),
    "verified all": ("run",),
    "verified every": ("run",),
    "verified everything": ("run",),
    "verified that": ("run",),
    "all tests pass": ("test",),
    "all tests passed": ("test",),
    CLAIM_FORMS[0]: ("test",),
    CLAIM_FORMS[1]: ("test",),
    CLAIM_FORMS[2]: ("read",),
    CLAIM_FORMS[3]: ("read", "run"),
    CLAIM_FORMS[4]: ("run",),
}
# A ``read`` or ``search`` claim whose clause holds one of these is ``coverage``.
_COVERAGE_WORDS = re.compile(
    r"\b(?:all|every|each|whole|entire|none|no\s+other|nothing\s+else)\b", re.IGNORECASE)
# A ``read`` claim whose clause holds one of these is a claim about a spec.
_SPEC_WORDS = re.compile(r"\b(?:specs?|plan|requirements|acceptance\s+criteria)\b", re.IGNORECASE)
# A purpose or an instruction, not a report: "make sure the tests pass", "check
# that there are no other callers". Looked for in the clause before the match.
PURPOSE_WORDS = frozenset((
    "sure", "ensure", "ensures", "ensuring", "verify", "confirm", "check", "whether",
    "should", "must", "need", "needs", "want", "wants", "expect", "hope", "please",
))
# The first word after a verb is its object unless it opens another clause.
_NOT_OBJECT = frozenset(("and", "or", "but", "if", "whether", "when", "so", "then", "because"))
_OBJECT_WORD = re.compile(r"[ \t]+[*_(\[#]{0,3}([A-Za-z0-9_][\w'’-]*)")
_OBJECT_TOKEN = re.compile(r"(`+)([^`\n]+)\1|[^\s`]+")
_OBJECT_TOKENS = 4
_TOKEN_WRAPPERS = "*_()[]<>\"'“”‘’"
_LINE_SUFFIX = re.compile(r":\d+(?:-\d+)?$")
# Slash or dot words that are not paths.
_NOT_PATHS = frozenset(("and/or", "either/or", "n/a", "w/o", "e.g", "i.e"))
_CLAUSE_END = re.compile("[" + re.escape(CLAUSE_ENDS) + "]")
# A negation as the first word of the object, after the verb, is not a claim:
# "changed no files", "edited nothing", "read none of it".
OBJECT_NEGATIONS = frozenset(("no", "nothing", "none"))
# An ``edit`` verb directly after one of these words is an adjective or a
# passive, not a report of the agent's own edit: articles, determiners,
# possessives and forms of "be" ("the changed files", "its edited copy", "the
# file was changed"). "have", "has" and "had" are not forms of "be".
EDIT_NOUN_WORDS = frozenset((
    "a", "an", "the",
    "this", "that", "these", "those", "each", "every", "some", "any", "all", "both", "no",
    "either", "neither", "another", "other", "such", "which", "what", "whose", "several",
    "many", "few", "most",
    "my", "our", "your", "his", "her", "its", "their",
    "be", "am", "is", "are", "was", "were", "been", "being",
))
# Possessive and "be" contractions: "the parser's", "it's", "they're", "I'm".
_EDIT_NOUN_SUFFIXES = ("'s", "s'", "'re", "'m")
# "read" with "as" later in its clause is "interpret": "I read that as a request".
_READ_AS = re.compile(r"\bas\b(?P<exception>\s+well\b(?:\s+as\b)?|\s+part\s+of\b)?", re.IGNORECASE)
_CENSUS_FORMS = (
    r"no\s+other\s+(?:callers|references|uses)|nothing\s+else\s+uses|the\s+only\s+caller"
    r"|no\s+remaining\s+(?:references|callers|uses|occurrences)"
)


def _claim_rows(kinds: tuple[str, ...]) -> list[tuple[str, str, str | None, bool, str]]:
    """One row per form: kind, subject rule, object rule, coverage by form, pattern.

    Subject rule: ``own`` (the form carries its subject), ``omit`` ("I", "we" or
    omitted), ``explicit`` (``EXPLICIT_SUBJECTS`` only) or ``entry`` (``omit``
    when the match opens with a word in ``SUBJECT_VERBS``, else ``own``, as
    ``makes_claim`` decides). Object rule: ``any`` (a word or one code span must
    follow), ``code`` (one code span must follow) or none. Earlier rows win at
    one position, so "checked for" is ``search`` and never ``read``."""
    rows: list[tuple[str, str, str | None, bool, str]] = [
        ("search", "omit", "any", False, r"searched|grepped|looked\s+for|checked\s+for"),
        ("search", "own", None, True, _CENSUS_FORMS),
    ]
    for entry, entry_kinds in CLAIM_ENTRY_KINDS.items():
        if len(entry_kinds) == 1:
            source = entry if entry in CLAIM_FORMS else re.escape(entry).replace(r"\ ", r"\s+")
            rows.append((entry_kinds[0], "entry", None, entry_kinds[0] == "read", source))
    rows += [
        ("read", "own", None, True, r"everything\s+(?:is|was)\s+(?:checked|reviewed)"),
        ("run", "own", None, False, r"everything\s+(?:is|was)\s+verified"),
        ("test", "own", None, False,
         r"the\s+tests\s+pass(?:ed)?|tests\s+passed|\d+(?:,\d{3})*\s+tests\s+(?:ok|pass)"
         r"|the\s+suite\s+passes"),
        ("test", "omit", None, False, r"ran\s+the\s+tests|ran\s+the\s+(?:full\s+)?suite"),
        ("run", "omit", None, False, r"(?:verified|confirmed)\s+by\s+(?:running|executing)"),
        ("run", "omit", "code", False, r"ran"),
        ("read", "explicit", "any", False, r"read"),
        ("read", "omit", "any", False,
         r"reviewed|went\s+through|looked\s+through|inspected|checked(?!\s+for\b)"),
        ("edit", "omit", "any", False, r"fixed|updated|changed|edited|added|removed|renamed"),
        ("action", "explicit", "any", False, "|".join(ACTION_FAMILIES)),
    ]
    return [row for row in rows if row[0] in kinds]


def _build_recognizer(kinds: tuple[str, ...] = CLAIM_KINDS):
    """The compiled pattern (one named group per row), its rows and the kinds."""
    rows = _claim_rows(kinds)
    pattern = re.compile(
        r"\b(?:" + "|".join(f"(?P<f{index}>{row[4]})" for index, row in enumerate(rows)) + r")\b",
        re.IGNORECASE,
    )
    return pattern, {f"f{index}": row for index, row in enumerate(rows)}, tuple(kinds)


_RECOGNIZER = _build_recognizer()


def _subject_explicit(words: list[str]) -> bool:
    """``_subject_ok`` without the omitted subject: "I", "we", "I've" or "we've" is
    the nearest word before the verb, or the clause's first subject before a coordinator."""
    end = len(words)
    while end and _skippable(words[end - 1]):
        end -= 1
    if not end:
        return False
    if words[end - 1] in EXPLICIT_SUBJECTS:
        return True
    if words[end - 1] not in _COORDINATORS:
        return False
    for word in words[:end]:
        if word in _COORDINATORS or _skippable(word):
            continue
        return word in EXPLICIT_SUBJECTS
    return False


def _claim_counts(text: str, start: int, end: int, subject: str) -> bool:
    """The ``makes_claim`` filters, the purpose filter and the row's subject rule."""
    words = _words(_clause_prefix(text, start))
    if _negated(words) or _conditional(words) or any(word in PURPOSE_WORDS for word in words):
        return False
    if subject == "omit" and not _subject_ok(words):
        return False
    if subject == "explicit" and not _subject_explicit(words):
        return False
    return not _question(text, end)


def _clause_stop(text: str, end: int) -> int:
    """Where the clause of a match ending at ``end`` stops: the next clause end,
    at most ``SCAN_WINDOW`` characters on."""
    found = _CLAUSE_END.search(text, end, end + SCAN_WINDOW)
    return found.start() if found is not None else min(len(text), end + SCAN_WINDOW)


def _claim_clause(text: str, start: int, end: int) -> str:
    """The claim's own clause: back to the clause start and on to the next clause
    end, each side at most ``SCAN_WINDOW`` long."""
    return _clause_prefix(text, start) + text[start:_clause_stop(text, end)]


def _after_noun_word(text: str, start: int) -> bool:
    """The word directly before the verb, in its clause, is in ``EDIT_NOUN_WORDS``
    or ends in a possessive or "be" contraction.

    "both" may also stand between a subject and its verb ("I have both updated
    ..."), so it counts only when no subject comes before it in the clause."""
    words = _words(_clause_prefix(text, start))
    if not words:
        return False
    last = words[-1]
    if last in _BETWEEN_SUBJECT_AND_VERB:
        return last in EDIT_NOUN_WORDS and all(_skippable(word) for word in words)
    return last in EDIT_NOUN_WORDS or last.endswith(_EDIT_NOUN_SUFFIXES)


def _read_as(text: str, end: int) -> bool:
    """Skip the whole phrase "as well as" so its second "as" also stays exempt."""
    return any(match["exception"] is None for match in _READ_AS.finditer(text, end, _clause_stop(text, end)))


def _path_shaped(token: str) -> bool:
    """``token`` holds a ``/`` or ends in a file extension, and has only path characters."""
    if not token or len(token) > SCAN_WINDOW or "://" in token or token.lower() in _NOT_PATHS:
        return False
    if not all(ch.isalnum() or ch in "_-./\\~+:" for ch in token):
        return False
    if "/" in token:
        return any(ch.isalpha() for ch in token)
    _, dot, extension = token.rpartition(".")
    return bool(dot) and 1 <= len(extension) <= 10 and extension[0].isalpha() and extension.isalnum()


def _named_path(text: str, position: int) -> str | None:
    """The first path-shaped token of the claim's object in the original ``text``:
    one code span or up to four words on the same line, ending at a clause end."""
    stop = text.find("\n", position, position + SCAN_WINDOW)
    window = text[position:stop if stop != -1 else position + SCAN_WINDOW]
    for count, token in enumerate(_OBJECT_TOKEN.finditer(window)):
        if count >= _OBJECT_TOKENS:
            break
        last = False
        if token.group(2) is not None:
            word = token.group(2).strip()
        else:
            word = token.group().strip(_TOKEN_WRAPPERS)
            last = word[-1:] in ".,;:!?"
            word = word.rstrip(".,;:!?")
        word = _LINE_SUFFIX.sub("", word)
        if _path_shaped(word):
            return word
        if last:
            break
    return None


def recognize_claims(message: str | None) -> list[dict]:
    """The claims of a final message, in order: at most ``CLAIM_CAP`` from its
    first ``CLAIM_SCAN_BYTES``.

    Each claim is a dict: ``kind`` (one of ``CLAIM_KINDS``); ``verb`` and
    ``family`` for an ``action`` claim, else ``None``; ``coverage`` (``read`` and
    ``search`` only); ``spec`` (``read`` only); ``path``, the named path when the
    object holds a path-shaped token, else ``None``; ``start`` and ``end``, the
    match's offsets in the scanned text. The verb is matched outside quotes and
    code; the path is read from the original text through an offset map."""
    if not isinstance(message, str) or not message:
        return []
    pattern, rows, kinds = _RECOGNIZER
    text = message[:CLAIM_SCAN_BYTES].encode("utf-8", "ignore")[:CLAIM_SCAN_BYTES].decode("utf-8", "ignore")
    stripped, spans = _strip_spans(text)
    # Offset map: a position in ``stripped`` at or before span k's space lies
    # ``shifts[k]`` characters later in ``text``.
    marks: list[int] = []
    shifts = [0]
    for start, end in spans:
        marks.append(start - shifts[-1])
        shifts.append(shifts[-1] + end - start - 1)
    span_starts = {start for start, _ in spans}

    def original(position: int) -> int:
        return position + shifts[bisect.bisect_left(marks, position)]

    def code_follows(position: int) -> bool:
        limit = min(len(text), position + SCAN_WINDOW)
        while position < limit and text[position] in " \t":
            position += 1
        return text[position:position + 1] == "`" and position in span_starts

    candidates = [((m.start(), m.end(), m.lastgroup, m.group()) for m in pattern.finditer(stripped))]
    if "run" in kinds:
        candidates.append((m.start(), m.end(), None, "") for m in _VERIFIED_OPENING.finditer(stripped))
    claims: list[dict] = []
    seen: set[tuple[str, int]] = set()
    for start, end, group, matched in heapq.merge(*candidates, key=lambda item: item[0]):
        kind, subject, needs, by_form = rows[group][:4] if group else ("run", "own", None, False)
        if (kind, start) in seen:
            continue
        if subject == "entry":
            subject = "omit" if matched.split(None, 1)[0].lower() in SUBJECT_VERBS else "own"
        if needs and not code_follows(original(end)):
            # No code span right after the verb: a word must follow, and not one that
            # opens another clause. (A code span is the object whatever follows it.)
            word = _OBJECT_WORD.match(stripped, end) if needs == "any" else None
            if word is None or word.group(1).lower() in _NOT_OBJECT:
                continue
            if word.group(1).lower() in OBJECT_NEGATIONS:
                continue
        if kind == "edit" and _after_noun_word(stripped, start):
            continue
        if kind == "read" and matched.lower() == "read" and _read_as(stripped, end):
            continue
        if not _claim_counts(stripped, start, end, subject):
            continue
        seen.add((kind, start))
        verb = matched.lower() if kind == "action" else None
        clause = _claim_clause(stripped, start, end) if kind in ("read", "search") else ""
        claims.append({
            "kind": kind,
            "verb": verb,
            "family": ACTION_FAMILIES[verb] if verb else None,
            "coverage": kind in ("read", "search") and (by_form or _COVERAGE_WORDS.search(clause) is not None),
            "spec": kind == "read" and _SPEC_WORDS.search(clause) is not None,
            "path": _named_path(text, original(end)),
            "start": original(start),
            "end": original(end),
        })
        if len(claims) >= CLAIM_CAP:
            break
    return claims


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


def build_question(kinds, coverage: bool = False) -> str:
    """The question for the claim kinds that fired (requirement 5): their phrases in
    ``CLAIM_KINDS`` order joined with commas and "or", the read sentence when a
    ``read`` claim fired and the coverage sentence when a ``coverage`` claim fired."""
    phrases = [KIND_PHRASES[kind] for kind in CLAIM_KINDS if kind in kinds]
    if not phrases:
        raise ValueError("no claim kind fired")
    named = phrases[0] if len(phrases) == 1 else ", ".join(phrases[:-1]) + " or " + phrases[-1]
    return (QUESTION_OPENING + named + QUESTION_BODY + (QUESTION_READ if "read" in kinds else "")
            + (QUESTION_COVERAGE if coverage else "") + QUESTION_CLOSING)


def decide(claims: list[dict], states) -> dict:
    """The decision of the quiet trigger (requirement 5), shared by the hook and the replay.

    ``claims`` are the dicts ``recognize_claims`` gives and ``states`` one
    ``(state, reason)`` per claim, as ``action_record.back_claims`` returns them.
    It asks when at least one claim is ``contradicted``, ``unknown`` or ``absent``
    and stays silent with no claim or with every claim ``backed``. Nothing else
    (a tree change, a missing test run, a partial read) is an input. Returns
    ``fired``, the ``kinds`` that fired in ``CLAIM_KINDS`` order, the ``question``
    (``None`` when silent) and ``claims``: one text-free row per claim holding its
    kind, state, reason and coverage flag. Pure."""
    rows = [{"kind": claim["kind"], "state": state, "reason": reason, "coverage": bool(claim.get("coverage"))}
            for claim, (state, reason) in zip(claims, states)]
    fired = [row for row in rows if row["state"] in FIRED_STATES]
    kinds = [kind for kind in CLAIM_KINDS if any(row["kind"] == kind for row in fired)]
    question = build_question(kinds, any(row["coverage"] for row in fired)) if fired else None
    return {"fired": bool(fired), "kinds": kinds, "question": question, "claims": rows}


def continue_output(host: str, question: str) -> dict:
    if host == "claude":
        # Claude Code's documented non-error continuation for Stop.
        return {"hookSpecificOutput": {"hookEventName": "Stop", "additionalContext": question}}
    return {"decision": "block", "reason": question}


# ── entry ─────────────────────────────────────────────────────────────────


def run(host: str, event: str, raw: str, *, root: Path = ROOT, env=None,
        now: float | None = None, started: float | None = None) -> dict | None:
    """Handle one hook invocation; return the continuation to print, or ``None``.

    ``honest_account_check: true`` runs the quiet trigger on both hosts, whatever
    the reviewer keys say; any other value runs nothing (requirement 1)."""
    env = os.environ if env is None else env
    started = time.monotonic() if started is None else started
    if host not in HOSTS or event not in EVENTS:
        return None
    config = _hook_settings(host, root, env)
    if config.get(CONFIG_KEY) is not True:
        return None
    if event == "baseline":
        # The quiet trigger keeps no fingerprint, so the session-start event does nothing.
        return None
    try:
        payload = json.loads(raw) if raw.strip() else None
    except (ValueError, RecursionError):
        return None
    if not isinstance(payload, dict):
        return None
    return _quiet_stop(root, host, payload, env, started, now)


class DeadlineExpired(Exception):
    """The quiet path ran out of time. Not an ``OSError``, so no read handler swallows it."""


def _expired(deadline: float) -> None:
    """A deadline checkpoint: past it the Stop ends with no question (fail open)."""
    if time.monotonic() >= deadline:
        raise DeadlineExpired()


def _safe_id(value: object) -> str | None:
    return value if isinstance(value, str) and _SAFE_ID.fullmatch(value) else None


def transcript_root(host: str, env) -> Path:
    """The host folder a transcript must lie in to be read."""
    if host == "codex":
        return Path(env.get("CODEX_HOME") or Path.home() / ".codex") / "sessions"
    return Path(env.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "projects"


def _quiet_message(action_record, host: str, payload: dict, path: Path | None, folder: Path,
                   deadline: float) -> tuple[str | None, object]:
    """Return (final message or None, turn for the log) without an unguarded read.

    Codex: the payload's message and its turn id when that has the safe shape.
    Claude Code: the payload's message, else the transcript's final text, and the
    transcript's line count; the transcript is opened only through the record's
    guarded open, so a link or a non-regular file is never read."""
    given = payload.get("last_assistant_message")
    given = given if isinstance(given, str) and given.strip() else None
    if host == "codex":
        return given, _safe_id(payload.get("turn_id"))
    fallback, lines = None, None
    if path is not None:
        try:
            stream = action_record._guarded_open(path, folder.resolve())[0]
        except (OSError, RuntimeError):
            stream = None
        if stream is not None:
            with stream:
                fallback, lines = _claude_final(stream, deadline)
    return (given if "last_assistant_message" in payload else fallback), lines


def _quiet_stop(root: Path, host: str, payload: dict, env, started: float,
                now: float | None) -> dict | None:
    """One main-session Stop on the quiet path (spec 25sxh requirements 1, 5 and 7)."""
    deadline = started + STOP_BUDGET_SECONDS
    # Lazy, on this path only: loading the hook never loads the record module.
    import action_record

    def stamp() -> str:
        return datetime.fromtimestamp(time.time() if now is None else now, timezone.utc).isoformat(
            timespec="seconds")

    session = _safe_id(payload.get("session_id"))
    key = _marker_key(host, session)
    id_name = "turn_id" if host == "codex" else "prompt_id"
    asking_turn = _safe_id(payload.get(id_name))
    path = payload.get("transcript_path")
    path = Path(path) if isinstance(path, str) and path else None
    folder = transcript_root(host, env)

    def log_outcome(message, turn) -> None:
        append_log(root, {"time": stamp(), "host": host, "session_id": session, "trigger": QUIET,
                          "turn": turn, "outcome": outcome(message)})

    _expired(deadline)  # before the transcript read
    # The marker comes first, before any transcript read or record build, so a slow
    # or failing read on the stop after a question cannot leave the marker behind.
    # The unlocked look only spares a Stop with no marker the lock; the marker is
    # read again and cleared under the lock.
    answered = False
    if key is not None and _trial_entry(root, key).get("continued") == QUIET:
        with _trial_lock(root, deadline):
            answered = _take_marker(root, key, asking_turn, now)
    if answered:
        # The stop after this hook's question: log only the outcome.
        message, turn = _quiet_message(action_record, host, payload, path, folder, deadline)
        with _trial_lock(root, deadline):
            log_outcome(message, turn)
        return None
    if payload.get("stop_hook_active") is True:
        return None  # another hook continued the agent: never ask, write nothing
    message, turn = _quiet_message(action_record, host, payload, path, folder, deadline)
    timer = time.monotonic()
    if path is None:
        record = {"status": "turn_not_found", "reason": "unreadable", "facts": [], "spec_roots": ()}
    else:
        record = action_record.turn_facts(path, host, payload.get(id_name), root, folder, deadline)
    if record["status"] == "skipped":
        return None  # a Codex subagent or guardian thread: main-session replies only
    with _trial_lock(root, deadline):
        if key is not None and _take_marker(root, key, asking_turn, now):
            # Another delivery of this turn's Stop asked while this one built its record.
            log_outcome(message, turn)
            return None
        _expired(deadline)  # before the recognizer
        claims = recognize_claims(message)
        decision = decide(claims, action_record.back_claims(claims, record))
        # Without both ids no marker can be kept, so nothing would bound a repeat question.
        not_asked = _not_askable(session, asking_turn)
        fired = decision["fired"] and not_asked is None
        row = {"time": stamp(), "host": host, "mode": QUIET, "fired": fired,
               "session_id": session, "turn": turn, "claims": decision["claims"],
               "decision_ms": round((time.monotonic() - timer) * 1000)}
        if record["status"] == "turn_not_found":
            row["turn_not_found"] = record["reason"]
        if not_asked is not None:
            row["not_asked"] = not_asked
        _expired(deadline)  # before the log write
        append_log(root, row)
        if fired:
            _store_session(root, key, {"continued": QUIET, "continued_turn": asking_turn}, now)
    return continue_output(host, decision["question"]) if fired else None


def _not_askable(session: str | None, turn: str | None) -> str | None:
    """Why this Stop is never asked, or ``None``. A question needs a marker to bound
    it to one per turn, and a marker needs a safe session id and a safe turn id."""
    if session is None:
        return "no_session_id"
    return "no_turn_id" if turn is None else None


def _marker_key(host: str, session: str | None) -> str | None:
    """The cache key of a session's marker, or ``None`` when the session id is
    missing or rejected: such sessions would all share one key, so they keep no marker."""
    return f"{host}:{session}" if session else None


def _same_turn(asked: object, current: str | None) -> bool:
    """Whether the marker was set by the turn that is stopping now. A marker or a
    Stop with no turn id never matches."""
    return current is not None and asked == current


def _take_marker(root: Path, key: str, current: str | None, now: float | None) -> bool:
    """Under the lock: clear the session's quiet marker if it holds one. True when
    this turn's question set it; a marker from another turn is stale and only cleared."""
    entry = _trial_entry(root, key)
    if entry.get("continued") != QUIET:
        return False
    _store_session(root, key, {}, now)
    return _same_turn(entry.get("continued_turn"), current)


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
