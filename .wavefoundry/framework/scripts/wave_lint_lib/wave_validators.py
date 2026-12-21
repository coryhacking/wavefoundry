from __future__ import annotations

import os
import re
import stat
from pathlib import Path
from dataclasses import dataclass, field
from itertools import groupby
from operator import itemgetter
from typing import Iterable

from review_evidence import (
    wave_record_closed,
    wave_record_historical,
    REVIEW_STATUS_MARKER_BEGIN,
    canonicalize_finding_synthesis_markers,
    closed_legacy_inline_record,
    is_id_shaped_wave_dir_name,
    parse_review_evidence_source,
    render_review_evidence_projection,
    render_review_status_projection,
    required_review_status_keys,
    validate_external_review_evidence,
)
from context_efficiency import checkpoint_validation_errors
import change_doc_checklist  # shared checklist parser (wave 1zime, 1zimq)
import markdown_layout  # blank line before headings (change 22y1k)
from history_paths import is_history_path  # shared history components (wave 1zyb2, 1zxnt)

from .constants import (
    CONTAINER_STATUSES,
    FACTOR_REVIEWS_OFF_WARNING_PREFIX,
    HISTORICAL_CONTAINER_STATUSES,
    OPEN_CONTAINER_STATUSES,
    ALLOWED_CHANGE_STATUS_TRANSITIONS,
    ALLOWED_ITEM_STATUS_TRANSITIONS,
    allowed_values_suffix,
    BACKTICK_VALUE_PATTERN,
    CHANGE_ID_PATTERN,
    CHANGE_REFERENCE_PATTERN,
    CHANGE_STATUS_PATTERN,
    CHANGE_STATUS_LABEL_LINE_PATTERN,
    DEPENDS_ON_LINE_PATTERN,
    FACTOR_REVIEW_MARKERS,
    HYBRID_LEGACY_MARKERS,
    INDEX_REQUIRED_REFERENCES,
    ITEM_REFERENCE_PATTERN,
    ITEM_ID_PATTERN,
    ITEM_STATUS_PATTERN,
    ITEM_STATUS_LABEL_LINE_PATTERN,
    JOURNAL_DISALLOWED_PATTERNS,
    JOURNAL_GOVERNANCE_MARKERS,
    MEMORY_CONFIDENCE_PATTERN,
    MEMORY_CREATED_PATTERN,
    MEMORY_DISALLOWED_PATTERNS,
    memory_line_reasons,
    MEMORY_ID_PATTERN,
    MEMORY_ARCHIVE_ELIGIBLE_STATUSES,
    MEMORY_KIND_PATTERN,
    MEMORY_KINDS,
    MEMORY_POINTER_TO_PATTERN,
    MEMORY_RECORD_DIR,
    MEMORY_REQUIRED_SECTIONS,
    MEMORY_STATUSES,
    MEMORY_SUPERSEDED_BY_PATTERN,
    MEMORY_UPDATED_PATTERN,
    JOURNAL_SALIENCE_MARKERS,
    JOURNAL_SIGNAL_MARKERS,
    JOURNAL_PATH_PATTERN,
    JOURNAL_REQUIRED_SECTIONS,
    CHANGE_KIND_PATTERN,
    LEGACY_MARKERS,
    LIFECYCLE_PREFIX_PATTERN,
    MANIFEST_REQUIRED_GENERATED_ARTIFACTS,
    MARKDOWN_HEADING_PATTERN,
    PERSONA_REQUIRED_SECTIONS,
    PLAN_WAVE_OVERVIEW_PATTERN,
    PREVIOUS_ITEM_STATUS_PATTERN,
    PREVIOUS_CHANGE_STATUS_PATTERN,
    SENSOR_POLARITIES,
    SENSOR_POLARITY_REGISTRY,
    PROGRESSABLE_CHANGE_STATUSES,
    PROGRESSABLE_ITEM_STATUSES,
    SLUG_PATTERN,
    TERMINAL_CHANGE_STATUSES,
    TERMINAL_ITEM_STATUSES,
    DONE_CHANGE_STATUSES,
    is_done,
    WAVE_WATCHPOINT_MARKERS,
    WAVE_REFERENCE_PATTERN,
    WAVE_ID_PATTERN,
    WAVE_REQUIRED_PATHS,
    WAVE_REQUIRED_SECTIONS,
    WAVE_WATCHPOINT_HEADINGS,
)
from .helpers import (
    RECORD_CAUSE_LINK,
    _docs_lint_max_file_bytes,
    _oversized_docs,
    iter_markdown_docs,
    suppress_lint_refusals,
    is_under_archive_root,
    is_wave_evidence,
    load_json,
    read_doc_text,
    read_record_text,
    read_text,
    record_entry_is_regular,
    record_refusal,
    relative_to_root,
    resolve_record_roots,
)
import record_paths  # discovery walk and ambiguity diagnostics (wave 1y043)
import vocabulary_profile as _vocab  # record markers are vocabulary (wave 1z8mm)


_H1_TITLE_RE = re.compile(r"^#\s+\S", re.MULTILINE)

# A generated decision-log source event (``memory_supply.draft_candidates``):
# the change stem, then ``:`` and the 16-hex decision hash. A slug ending in a
# keyword such as ``secret`` makes that ``:`` read as a secret assignment
# (wave 1zbrr). The group is the separator; nothing else on the line is exempt.
_DECISION_LOG_SOURCE_EVENT_RE = re.compile(
    rf"^Source event:\s*`decision-log:{LIFECYCLE_PREFIX_PATTERN}-{CHANGE_KIND_PATTERN} "
    rf"{SLUG_PATTERN}(:)[0-9a-f]{{16}}`\s*$"
)


# A member-id line with the change-id shape whose lowercase kind token is not a
# declared change kind (wave 1zimf): linted by name, in place of the generic
# "missing identifier line" and "unstable" messages for that line.
_CHANGE_ID_SHAPE_RE = re.compile(
    rf"^{_vocab.MEMBER_ID_LABEL_RE}:\s+`({LIFECYCLE_PREFIX_PATTERN}-([a-z][a-z0-9]*) {SLUG_PATTERN})`$",
    re.MULTILINE,
)


def _undeclared_change_kinds(text: str) -> list[tuple[str, str]]:
    """``(change id, kind token)`` for each change-id-shaped member-id line in
    ``text`` whose kind is not in ``vocabulary_profile.CHANGE_KINDS``."""
    return [
        (match.group(1), match.group(2))
        for match in _CHANGE_ID_SHAPE_RE.finditer(text)
        if match.group(2) not in _vocab.CHANGE_KINDS
    ]


def _undeclared_change_kind_failure(rel: str, change_id: str, kind: str) -> str:
    return (
        f"{rel}: {_vocab.MEMBER_ID_LABEL} `{change_id}` uses undeclared change kind '{kind}' "
        f"(declared kinds: {', '.join(_vocab.CHANGE_KINDS)}; a distribution declares more in "
        "vocabulary_profile.EXTRA_CHANGE_KINDS)"
    )


def _memory_forbidden_match(raw_line: str) -> set[str]:
    """Reason codes for the memory forbidden-content patterns ``raw_line`` matches.

    Every match of every pattern is checked through the shared
    ``memory_line_reasons`` (change 249aq), so the lint and the write paths
    agree on reason codes. The only match ignored is one that ends exactly at
    the decision-log hash separator of a fully recognized generated source
    event; finding and repeated-repairs events get no exemption. An empty set
    means the line is clean.
    """
    event = _DECISION_LOG_SOURCE_EVENT_RE.match(raw_line)
    exempt_end = event.end(1) if event else None
    return memory_line_reasons(raw_line, exempt_end)

_CHANGE_DOC_REQUIRED_SECTIONS = (
    "## Rationale",
    "## Acceptance Criteria",
    "## AC Priority",
)
_ROLE_RE = re.compile(r"^Role:\s+(.+)$", re.MULTILINE)
_CATEGORY_RE = re.compile(r"^Category:\s+(.+)$", re.MULTILINE)
_AGENT_ROLE_EXEMPT_NAMES = {"README.md", "session-handoff.md", "platform-mapping.md"}
_AGENT_ROLE_REQUIRED_PATHS = frozenset(
    {
        "docs/agents/architecture-reviewer.md",
        "docs/agents/code-reviewer.md",
        # Wave 200ey (change 200ew): the council role doc, at its current
        # path or at the earlier one until the render migrates it.
        "docs/agents/specialists/council-chair.md",
        "docs/agents/specialists/wave-council.md",
        "docs/agents/docs-contract-reviewer.md",
        # NOTE: factor canonical docs (factor-<nn>-<name>.md) are NOT listed here.
        # Their required-existence is derived dynamically from `docs/workflow-config.json`
        # `factor_review_policy.applicable_factors` (the operational active-lane set —
        # each lane requires its canonical source) by `check_factor_surface` below. The
        # static-list approach was wrong because it demanded a fixed `03/05/12/13` set
        # regardless of a repo's actual lanes; keying off `repo-profile.json`
        # `factor_review` (1p79x) was also wrong because that is the broader applicability
        # *assessment*, not the operational lane set, so it false-blocked retired-lane
        # repos and over-required docs for assessment-only factors. Wave 1p7ac.
        "docs/agents/investigator.md",
        "docs/agents/implementer.md",
        "docs/agents/performance-reviewer.md",
        "docs/agents/planner.md",
        "docs/agents/qa-reviewer.md",
        "docs/agents/release-reviewer.md",
        "docs/agents/security-reviewer.md",
        "docs/agents/wave-coordinator.md",
        "docs/agents/specialists/environment-auditor.md",
        "docs/agents/specialists/operating-surface-gardener.md",
        "docs/agents/specialists/senior-engineering-challenger.md",
    }
)
# Wave 200ey (change 200ew): a role doc moved byte-for-byte to its new name
# keeps its earlier ``Role:`` value, which stays accepted.
_LEGACY_ROLE_NAMES = {"council-chair": frozenset({"wave-council"})}
_REVIEW_SUFFIXES = ("-reviewer", "-auditor", "-tester")
_REVIEW_STEMS = frozenset({"reality-checker"})
_COORDINATE_STEMS = frozenset({"planner", "wave-coordinator", "council-chair", "wave-council"})
_COORDINATE_SUFFIXES = ("-coordinator", "-moderator")
_BUILD_SUFFIXES = ("-engineer", "-developer", "-builder", "-automator", "-programmer", "-coder")
_BUILD_STEMS = frozenset({"implementer"})
_CATEGORY_EXEMPT_NAMES = {"README.md", "session-handoff.md", "platform-mapping.md"}

def _extract_backtick_value(raw_line: str) -> str:
    if "`" not in raw_line:
        return raw_line
    return raw_line.split("`", 1)[-1].rsplit("`", 1)[0]


def _extract_sections(text: str) -> dict[str, str]:
    text = "\n".join(change_doc_checklist.comment_visible_lines(text.split("\n")))
    headings = list(MARKDOWN_HEADING_PATTERN.finditer(text))
    sections: dict[str, str] = {}
    for index, match in enumerate(headings):
        start = match.end()
        end = headings[index + 1].start() if index + 1 < len(headings) else len(text)
        sections[match.group(1)] = text[start:end].strip()
    return sections


def _section_has_bullets(section_text: str) -> bool:
    return any(line.lstrip().startswith("- ") for line in section_text.splitlines())


def _contains_any(text: str, markers: Iterable[str]) -> bool:
    lowered = text.casefold()
    return any(marker in lowered for marker in markers)


# Wave 1p9bm (1p9bn): a line that is FORBIDDING content (a disallowed-list / governance rule) legitimately
# names the thing it forbids — e.g. "- Do not include raw transcript content or secrets." A journal's own
# Governance section must be able to say what it disallows without the disallowed-pattern check firing on
# it. These are explicit forbidding phrases (not the bare word "not", which is too broad); a real pasted
# transcript or a real secret value is never phrased this way, so true positives are preserved.
_DISALLOWED_NEGATION_MARKERS = (
    "do not", "don't", "never", "must not", "should not", "no raw", "no full",
    "avoid", "exclude", "forbid", "disallow", "prohibit", "rather than", "instead of",
)


def _line_forbids_content(line: str) -> bool:
    """True when a line is describing content it FORBIDS (so a disallowed-pattern match on it is the rule,
    not a violation)."""
    return _contains_any(line, _DISALLOWED_NEGATION_MARKERS)


_AC_PRIORITY_VALUES = {"required", "important", "nice-to-have", "not-this-scope"}
# Wave 1p31b (1p32k): include `~` as a valid checkbox mark for intentionally-deferred ACs and tasks.
# A `[~]` AC is one that was reconsidered, removed by operator direction during implementation,
# or genuinely narrowed by scope-discovery — it is neither satisfied nor still in-scope-but-unmet.
# See seed `170-plan-spec.prompt.md` for the canonical definition.
_AC_LINE_RE = re.compile(r"^\s*-\s+(?:(?:\[(?P<mark>[ xX~])\])\s+)?(?P<text>.+?)\s*$", re.MULTILINE)
_AC_ID_RE = re.compile(r"(AC-[\w\-]+)")


def _markdown_table_rows(section_text: str) -> list[list[str]]:
    rows: list[list[str]] = []
    for raw in section_text.splitlines():
        line = raw.strip()
        if not line.startswith("|") or line.count("|") < 2:
            continue
        if set(line.replace("|", "").replace("-", "").replace(":", "").strip()) == set():
            continue
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        rows.append(cells)
    return rows


def _normalize_ac_priority(raw_priority: str) -> str:
    normalized = raw_priority.strip().lower().replace(" ", "-")
    return normalized if normalized in _AC_PRIORITY_VALUES else "unknown"


def _lint_ac_items(ac_section: str) -> list[tuple[str | None, str]]:
    """``(mark, text)`` for every AC bullet in ``ac_section`` in order.

    Wave 1zls7 (1zltr): a line the shared parser reads as a checklist item
    (blockquoted, or carrying an unusual mark such as ``[-]``) is read as the
    close gate reads it; any other ``-`` bullet keeps the ``_AC_LINE_RE``
    reading (``mark`` is ``None`` for a plain bullet).  Pass a section read
    through ``change_doc_checklist.section_text`` so fenced lines are blank.
    """
    items: list[tuple[str | None, str]] = []
    for line in ac_section.split("\n"):
        checklist = change_doc_checklist.CHECKLIST_ITEM_RE.match(line)
        if checklist is not None:
            items.append((checklist.group("mark"), checklist.group("text")))
            continue
        plain = _AC_LINE_RE.match(line)
        if plain is not None:
            items.append((plain.group("mark"), plain.group("text")))
    return items


def _parse_ac_items_for_lint(ac_section: str, priority_section: str) -> tuple[list[str], list[str]]:
    """Return AC priorities in bullet order plus the raw priority table rows."""
    priority_rows: list[str] = []
    priority_map: dict[str, str] = {}
    for row in _markdown_table_rows(priority_section)[1:]:
        if len(row) < 2:
            continue
        ac_id = row[0].strip()
        priority = _normalize_ac_priority(row[1])
        priority_rows.append(priority)
        if ac_id:
            priority_map[ac_id] = priority

    ac_priorities: list[str] = []
    for index, (_mark, raw_text) in enumerate(_lint_ac_items(ac_section)):
        text = raw_text.strip()
        # Wave 1zime (1zimq): the id comes only from the start of the item.
        ac_id = change_doc_checklist.leading_ac_id(text) or ""
        priority = priority_map.get(ac_id)
        if priority is None and index < len(priority_rows):
            priority = priority_rows[index]
        if priority is None:
            priority = "unknown"
        ac_priorities.append(priority)
    return ac_priorities, priority_rows


def _check_ac_priority_alignment(text: str, rel: str) -> list[str]:
    failures: list[str] = []
    sections = _extract_sections(text)
    # Wave 1zls7 (1zltr): the AC section is read as the close gate reads it.
    ac_section = change_doc_checklist.section_text(text, "Acceptance Criteria").strip()
    priority_section = sections.get("## AC Priority", "")
    if not ac_section or not priority_section:
        return failures

    ac_priorities, priority_rows = _parse_ac_items_for_lint(ac_section, priority_section)
    if len(ac_priorities) != len(priority_rows):
        failures.append(
            f"{rel}: AC Priority table must have one row per Acceptance Criteria bullet "
            f"(found {len(ac_priorities)} AC bullets and {len(priority_rows)} AC priority rows); "
            "unknown ACs are not allowed"
        )

    unknown_count = sum(1 for priority in ac_priorities if priority == "unknown")
    if unknown_count:
        failures.append(
            f"{rel}: AC Priority table left {unknown_count} Acceptance Criteria bullet(s) uncategorized; "
            "unknown ACs are not allowed"
        )

    return failures


_PLAIN_AC_LINE_RE = re.compile(r"^\s*-\s+AC-[\w\-]+:", re.MULTILINE)
# Wave 1p31b (1p32k): `~` accepted alongside ` ` / `x` to recognize intentionally-deferred items.
_CHECKBOX_AC_LINE_RE = re.compile(r"^\s*-\s+\[[ xX~]\]\s+", re.MULTILINE)
_CHECKBOX_TASK_LINE_RE = re.compile(r"^\s*-\s+\[[ xX~]\]\s+", re.MULTILINE)
_TILDE_AC_LINE_RE = re.compile(r"^\s*-\s+\[~\]\s+(?P<ac_id>AC-[\w\-]+):\s*(?P<rest>.*)$", re.MULTILINE)
# A "non-empty inline rationale" is at least 40 chars of prose after the AC label OR
# a markdown italic segment (`*...*`) anywhere in the line. Both signal a real explanation
# rather than a silent marker.
_INLINE_ITALIC_RE = re.compile(r"\*[^*\n]{4,}\*")
_INLINE_NOTE_MIN_CHARS = 40
# 23042: a deferral note written after a multi-line criterion by wf_mark_ac.
_STATUS_CONTINUATION_RE = re.compile(r"^\s*\*Status:\s*[^*\n]{4,}\*\s*$")


def _check_checkbox_ac_syntax(text: str, rel: str) -> list[str]:
    """Fail when an Acceptance Criteria section exists with items but none use checkbox syntax."""
    # Wave 1zls7 (1zltr): the section is read as the close gate reads it, and
    # any checklist item the shared parser reads (an unusual mark included,
    # which `_check_checklist_list_markers` reports) is checkbox syntax.
    ac_section = change_doc_checklist.section_text(text, "Acceptance Criteria").strip()
    if not ac_section:
        return []
    has_items = bool(_AC_LINE_RE.search(ac_section))
    if not has_items:
        return []
    has_any_checkbox = bool(_CHECKBOX_AC_LINE_RE.search(ac_section)) or any(
        change_doc_checklist.checklist_items(ac_section)
    )
    if has_any_checkbox:
        return []
    has_plain_bullets = bool(_PLAIN_AC_LINE_RE.search(ac_section))
    if not has_plain_bullets:
        return []
    return [
        f"{rel}: `## Acceptance Criteria` uses plain bullet format; "
        "use checkbox syntax (`- [ ] AC-1: ...` / `- [x] AC-1: ...` / `- [~] AC-1: ...` for intentionally-deferred) "
        "so AC completion can be tracked during implementation"
    ]


def _check_checkbox_task_syntax(text: str, rel: str) -> list[str]:
    """Fail when a Tasks section contains bullet items without checkbox syntax."""
    # Wave 1zls7 (1zltr): the section is read as the close gate reads it; a
    # `- [-] step` is a checklist item with an unusual mark, reported by
    # `_check_checklist_list_markers`, not a plain bullet.
    tasks_section = change_doc_checklist.section_text(text, "Tasks").strip()
    if not tasks_section:
        return []
    task_lines = [line for line in tasks_section.splitlines() if line.lstrip().startswith("- ")]
    if not task_lines:
        return []
    if all(_CHECKBOX_TASK_LINE_RE.match(line) or change_doc_checklist.CHECKLIST_ITEM_RE.match(line)
           for line in task_lines):
        return []
    return [
        f"{rel}: `## Tasks` uses plain bullet format; "
        "use checkbox syntax (`- [ ] step` / `- [x] step` / `- [~] step` for intentionally-deferred) "
        "so task completion can be tracked during implementation"
    ]


def _check_checklist_list_markers(text: str, rel: str) -> list[str]:
    """Wave 1zime (1zimq): fail every checklist item in `## Acceptance Criteria` or
    `## Tasks` whose list marker is not `-`.

    The close gate counts an item under any marker, but `wf_mark_ac`,
    `wf_mark_task`, the review-policy digest normaliser and the dashboard read
    `-` items only, so lint keeps documents in the form they read.  Sections are
    read through the shared parser (every exact-heading section; CRLF as LF).
    """
    failures: list[str] = []
    for heading in ("Acceptance Criteria", "Tasks"):
        # Wave 1zime repair: a near-miss heading (`## Tasks (remaining)`) hides
        # its items from the mark tools and the exact-heading rules.
        for near_miss in change_doc_checklist.near_miss_headings(text, heading):
            failures.append(
                f"{rel}: heading `{near_miss}` is not the exact `## {heading}`; "
                f"use `## {heading}` and merge its checklist items into that section"
            )
        for match in change_doc_checklist.section_items(text, heading, include_near_miss=True):
            item = f"{match.group('marker')} [{match.group('mark')}] {match.group('text').strip()}"
            # Wave 1zls7 (1zltr): an unusual mark is open at close; name it so
            # the author writes one of the three canonical marks.
            if not change_doc_checklist.is_canonical_mark(match.group("mark")):
                failures.append(
                    f"{rel}: `## {heading}` checklist item `{match.group('text').strip()}` uses the "
                    f"mark `[{match.group('mark')}]`, which the close gate reads as open; "
                    "use `[ ]`, `[x]` or `[~]`"
                )
            if change_doc_checklist.is_canonical_marker(match.group("marker")):
                continue
            failures.append(
                f"{rel}: `## {heading}` checklist item `{item}` uses the list marker "
                f"`{match.group('marker')}`; write it in the canonical `- [ ] ...` form "
                "so `wf_mark_ac`, `wf_mark_task` and the review-policy digest can read it"
            )
    return failures


# Wave 1wur7 (1wuui): an acceptance criterion asserts an outcome the change
# CONTROLS.  A criterion asserting repository-wide state ("the full framework
# test suite passes") measures the tree at a moment in time, so whether it can be
# marked depends on timing and on work owned by other people -- wave 1wpif had
# three sibling documents carrying one clause reach opposite outcomes, two of them
# unmarkable because a CONCURRENT wave's uncommitted document tripped a
# repository-wide test while the wave's own suites were green.
#
# The rule keys on the ASSERTION SHAPE, not on a phrase list: a repository-scope
# quantifier applied to a test-corpus noun (or the runner command itself),
# followed closely by a health predicate.  It catches the bare suite clause, the
# runner-command form, and a repo-wide clause compounded into an otherwise
# change-scoped AC.
_AC_REPO_SCOPE = r"(?:full|whole|entire|complete|all|every|repo(?:sitory)?[-\s]wide|whole[-\s]repository)"
# Reverification: the quantifier and the noun are rarely adjacent in real prose
# ("All 944 tests pass", "All pre-existing framework tests pass", "the full
# repository test suite passes"). A bounded gap of modifier words recovers 70
# missed criteria in the live corpus without admitting a different noun, because
# the corpus noun still has to be the head.
# Reverification D1: the gap must not swallow a change-local modifier. "All 944
# tests pass" is a repository-wide total; "All new tests pass" and "All three new
# tests pass" are assertions about what the change added, and a blocking rule must
# not reject them.
# Reverification NEW-1/N4: an ALLOWLIST, not a denylist. The first two attempts
# enumerated change-local modifiers (`new`, `added`, then thirteen more) and each
# time a reverification found synonyms the list missed -- `revised`, `reworked`,
# `amended`, `refactored`, and two dozen others -- every one of which produced a
# false finding on a criterion that was already change-local. Enumerating what a
# change might call its own work is open-ended; enumerating what a repository-wide
# quantifier may say is not.
#
# So the gap between the quantifier and the corpus noun may contain only words that
# are themselves repository-scoped or a bare count. Anything else means the author
# narrowed the subject, and the rule stays silent. The trade is deliberate and
# asymmetric: an unlisted repo-wide adjective becomes a MISS, which costs a
# reviewer's attention, while a false positive would be a stop on a compliant
# criterion (a warning today, by the wave 1yzj9 decision). For a heuristic
# sensor, the silent miss is the cheaper failure.
_AC_SCOPE_GAP_WORD = (
    # `framework` is deliberately absent: `_AC_TEST_CORPUS_NOUN` already carries an
    # optional `framework` prefix, so listing it here decides no natural word order
    # (only inversions such as "All framework existing tests", which become silent
    # misses) -- an alternative behind an unfalsifiable pin on real prose.
    r"\d[\d,]*|existing|pre-existing|preexisting|repository|repo|"
    r"project|codebase|remaining|other|current|known|passing|failing"
)
_AC_SCOPE_GAP = rf"(?:(?:{_AC_SCOPE_GAP_WORD})\s+){{0,2}}"
# `test[-\s]+suites?` used to precede `tests?[-\s]+suites?` and was removed: the
# second matches everything the first did, so the first could never decide an
# outcome (round-5 qa reverification).
_AC_TEST_CORPUS_NOUN = r"(?:framework[-\s]+)?(?:tests?[-\s]+suites?|suites?|tests?)"
# A quantifier that governs a NARROWER subject is not a repository-wide
# assertion. Three narrowing shapes, all found by delivery review:
#   - a change-local possessor ...... "every test it adds"
#   - a narrower noun ............... "every test class", "all test files"
#   - a trailing target qualifier ... "all tests in `test_chunker.py` pass",
#                                     "the full test suite for the new module",
#                                     "every test we touch"
# The last one must not swallow a repo-wide referent, so "all tests in the
# repository" still matches.
# Reverification D4: `tests/` and `.wavefoundry/` were followed by \b, which can
# never match after a slash, so both alternatives were dead. They are matched as
# path prefixes instead.
_AC_REPO_REFERENT = (
    r"(?:the\s+)?(?:(?:repository|repo|tree|project|codebase|framework|suite|ci)\b"
    # "all tests in CI pass" and "every test under .wavefoundry/ passes" are
    # repository-wide assertions wearing a trailing qualifier.
    r"|tests/|\.wavefoundry/)"
)
_AC_NARROWER_NOUN = (
    r"class|classes|file|files|module|modules|case|cases|method|methods|"
    r"function|functions|name|names|id|ids|fixture|fixtures|runner|runners|"
    r"data|helper|helpers|path|paths|"
    # `suite`/`suites` blocks the alternation from backtracking to the bare noun:
    # in "full test suite for the new module", rejecting "full test suite" on the
    # trailing qualifier must not leave "full test" standing as a match.
    r"suite|suites"
)
_AC_NOT_REPO_WIDE = (
    r"(?!\s+(?:it|they|this\s+change|the\s+change|the\s+wave|added|introduced|"
    rf"{_AC_NARROWER_NOUN}|we\s+\w+|"
    rf"(?:in|for|under|covering|touching|from)\s+(?!{_AC_REPO_REFERENT})\S+)\b)"
)
_AC_REPO_STATE_RES = (
    re.compile(rf"\b{_AC_REPO_SCOPE}\s+{_AC_SCOPE_GAP}{_AC_TEST_CORPUS_NOUN}\b{_AC_NOT_REPO_WIDE}",
               re.IGNORECASE),
    # The runner names the WHOLE suite only when it is invoked whole. A focused
    # invocation (`--file`, or a named test module) is change-local, and a change
    # whose own subject is the runner must be able to say its name (reverification
    # found `run_tests.py --file test_chunker.py` passes wrongly flagged).
    # The first lookahead covers the positional and path forms; `--file` is the
    # second lookahead's job, and a `--no-cache` alternative that used to sit here
    # could only decide an outcome with a predicate inside the 24-character
    # runner window, which no valid focused invocation leaves room for (round-5
    # qa reverification), so both were removed as undecidable.
    re.compile(r"run_tests\.py(?!\s*[\w./-]*test_[\w.]+\.py)"
               r"(?!\s+--file)", re.IGNORECASE),
)
_AC_RUNNER_PATTERN_INDEX = 1
_AC_HEALTH_PREDICATE_RE = re.compile(
    r"\b(?:pass(?:es|ed|ing)?|green|clean|succeeds?|succeeded|agrees?)\b", re.IGNORECASE)
# The predicate has to be attached to the phrase, not merely present somewhere in a
# long status note: "full test suite at 2200 tests still runs in ~65s" is an aside,
# not an assertion.
_AC_HEALTH_PREDICATE_WINDOW = 120
# The runner-command family needs a tighter window than the prose family: a
# bullet whose subject is the runner itself ("`run_tests.py` gains `--no-cache`,
# and the focused chunker file passes") mentions it far from any health word,
# while the assertion form puts the predicate immediately after.
_AC_RUNNER_PREDICATE_WINDOW = 24
# Negating or specifying the clause -- talking ABOUT the rule rather than
# asserting it -- is not a violation. The marker has to sit IMMEDIATELY before
# the phrase it governs ("rather than the full suite", "must not say all tests
# pass"); a line-wide test exempted any bullet that happened to contain an
# ordinary word like "flag" or a "never" clause about something else, which
# silently disabled the rule on real violations (delivery review CODE-DEL-5,
# REL-DEL-5, QA-DEL-7). Note that "whole-repository" is deliberately NOT a marker:
# it is a scope word this rule must catch, not a way to opt out of it.
_AC_REPO_STATE_CARVE_OUT_RE = re.compile(
    r"\b(?:must\s+not|may\s+not|never|no\s+longer|rather\s+than|instead\s+of|"
    r"outlaws?|forbids?|does\s+not|asserting|asserts)\b[^.;]{0,16}$", re.IGNORECASE)
# The marker governs the phrase only when it is essentially adjacent to it.
# "rather than the full suite" is a specification; "the sensor never fires on
# closed waves, and the full suite passes" is an assertion with an unrelated
# negation 28 characters earlier, and it must still fire.
# Adjacency is expressed ONCE, by the `[^.;]{0,16}$` tail on the carve-out regex.
# A separate `_AC_CARVE_OUT_LOOKBEHIND = 40` slice used to precede it and was
# removed after reverification: with the anchored 16-character tail already
# binding, any window of 27 or more characters (the longest marker, 11, plus the
# 16-character tail) is indistinguishable from no window at all, so the delivered
# 40 could never decide an outcome and no test could have pinned it; smaller
# values bind only by clipping the tail the regex already bounds.
# Two bounds where only one can bind is the same unfalsifiable-mechanism shape
# this wave was convened to remove.
# Quoting the clause is not asserting it -- but only when the PREDICATE is quoted
# with it. A backticked command followed by a bare predicate (`run_tests.py`
# passes) is the assertion itself written in this repository's house style, and
# exempting it silenced the exact family the rule names (CODE-DEL-7, QA-DEL-7,
# ARCH-DEL-10). The straight-apostrophe branch is gone: two ordinary possessives
# formed a span that swallowed everything between them (CODE-DEL-4).
_AC_CODE_SPAN_RE = re.compile(r"`[^`\n]*`|\"[^\"\n]*\"|\u201c[^\u201d\n]*\u201d")


def _ac_bullet_lines(section: str) -> list[str]:
    """Yield each AC bullet as ONE logical line, continuations folded in.

    Delivery review DOCS-DEL-2: the rule inspected only a bullet's first physical
    line, so a wrapped bullet evaded it -- and long compound criteria, which is
    where a repository-wide clause actually hides, are exactly the ones that wrap.
    """
    bullets: list[str] = []
    current: list[str] | None = None
    for line in section.splitlines():
        if _CHECKBOX_AC_LINE_RE.match(line) or _PLAIN_AC_LINE_RE.match(line):
            if current is not None:
                bullets.append(" ".join(current))
            current = [line.strip()]
        elif current is not None:
            if not line.strip():
                # A blank line does not end the bullet: markdown reads "- item", a
                # blank line, then an INDENTED paragraph as one loose list item, and
                # that paragraph is where a compound criterion's second clause lands
                # (round-5 architecture reverification). Only an unindented line or
                # the next bullet ends the fold.
                continue
            if not line.startswith((" ", "\t")):
                bullets.append(" ".join(current))
                current = None
            else:
                current.append(line.strip())
    if current is not None:
        bullets.append(" ".join(current))
    return bullets


def _ac_repo_state_match(line: str) -> str | None:
    """Return the offending phrase when one AC bullet asserts repository-wide state."""
    quoted = [span.span() for span in _AC_CODE_SPAN_RE.finditer(line)]
    # The carve-out is searched on a copy with code spans blanked to spaces (same
    # length, so offsets still line up): a marker such as `must not` inside
    # backticks is being quoted, not applied (round-5 architecture reverification).
    unquoted = line
    for start, end in quoted:
        unquoted = unquoted[:start] + " " * (end - start) + unquoted[end:]
    for index, pattern in enumerate(_AC_REPO_STATE_RES):
        window = (_AC_RUNNER_PREDICATE_WINDOW if index == _AC_RUNNER_PATTERN_INDEX
                  else _AC_HEALTH_PREDICATE_WINDOW)
        for match in pattern.finditer(line):
            # Search the whole tail and bound the predicate's END explicitly: an
            # `endpos` cut would let a prefix such as `pass` match as a whole word
            # at the cut, so `passes` ending one character past the window still
            # fired (round-5 qa reverification, boundary mutants).
            predicate = _AC_HEALTH_PREDICATE_RE.search(line, match.end())
            if predicate is None or predicate.end() > match.end() + window:
                continue
            # Quoted only counts when the whole clause, predicate included, is
            # inside one span.
            if any(start <= match.start() and predicate.end() <= end for start, end in quoted):
                continue
            if _AC_REPO_STATE_CARVE_OUT_RE.search(unquoted, 0, match.start()):
                continue
            return match.group(0).strip()
    return None


def _check_ac_asserts_repository_state(text: str, rel: str) -> list[str]:
    """Wave 1wur7 (1wuui): flag an AC that asserts repository-wide state.

    Polarity is registered ``advisory`` in ``SENSOR_POLARITY_REGISTRY`` (wave
    1wuju): findings travel the ``WARNING:`` channel and never fail lint.  Wave
    1yzj9 recorded the decision to keep it advisory permanently; under the
    warning the pattern's rate in specs fell from about half to about 1%.
    Guidance alone had already failed at scale, so the sensor is the durable
    half.  Scope comes
    from the CALL SITE: these AC validators run only inside the wave-owned
    spec loop, which `_wave_requires_wave_owned_change_docs` gates to
    ready/active/implementing (or explicitly activated) waves.  Closed-wave records
    and parked `docs/plans/*.md` drafts are therefore never reached; a carrier
    enters scope when its wave is readied or activated, and the wave that owns it
    rewrites its own criteria then.
    """
    sections = _extract_sections(text)
    ac_section = sections.get("## Acceptance Criteria", "")
    if not ac_section:
        return []
    failures: list[str] = []
    for line in _ac_bullet_lines(ac_section):
        offender = _ac_repo_state_match(line)
        if offender is None:
            continue
        id_match = _AC_ID_RE.search(line)
        label = id_match.group(1) if id_match else "an acceptance criterion"
        failures.append(
            f"{rel}: {label} asserts repository-wide state ({offender!r}); an acceptance "
            "criterion states an outcome THIS CHANGE controls and that a reviewer can verify "
            "from this change's own evidence. Whole-suite/tree health is a gate concern, not an acceptance criterion. "
            "Write instead: \"the change's own suites and every test it adds pass; the documents "
            "this change authors or edits validate; and no failure elsewhere is attributable to "
            "this change\". See `.wavefoundry/framework/seeds/170-plan-spec.prompt.md` "
            "\"Acceptance criteria assert what the change controls\""
        )
    return failures


def _ac_items_with_status_line(ac_section: str) -> list[bool]:
    """For each item ``_lint_ac_items`` returns, in the same order, whether
    one of its continuation lines is a ``*Status: ...*`` note (23042).  The
    walk matches lines exactly as ``_lint_ac_items`` does; the continuation
    rule is the one marking uses."""
    lines = ac_section.split("\n")
    flags: list[bool] = []
    for index, line in enumerate(lines):
        if not (change_doc_checklist.CHECKLIST_ITEM_RE.match(line) or _AC_LINE_RE.match(line)):
            continue
        end = change_doc_checklist.item_block_end(lines, index)
        flags.append(any(
            _STATUS_CONTINUATION_RE.match(change_doc_checklist.split_blockquote(lines[probe])[1])
            for probe in range(index + 1, end)
        ))
    return flags


def _check_tilde_required_ac_has_inline_note(text: str, rel: str) -> list[str]:
    """Wave 1p31b (1p32k): a `[~]` AC at required priority must carry an inline status note.

    The convention's defense against silent technical debt is mechanical: `[~]` without
    a recorded rationale defeats the discoverability promise. Required-priority ACs
    carry contract weight, so the inline note is enforced; important / nice-to-have ACs
    can use `[~]` more loosely. Tasks never require the inline note (per Req-12).

    A line satisfies the inline-note rule if it contains:
      - a markdown italic segment (`*...*` with at least 4 chars of content), OR
      - at least ``_INLINE_NOTE_MIN_CHARS`` characters of prose after the AC label.
    """
    sections = _extract_sections(text)
    # Wave 1zls7 (1zltr): the AC section is read as the close gate reads it.
    ac_section = change_doc_checklist.section_text(text, "Acceptance Criteria").strip()
    priority_section = sections.get("## AC Priority", "")
    if not ac_section:
        return []

    # Build AC-id -> priority map from the priority table (priority by AC-id; positional fallback).
    priority_map: dict[str, str] = {}
    priority_rows: list[str] = []
    for row in _markdown_table_rows(priority_section)[1:]:
        if len(row) < 2:
            continue
        ac_id_raw = row[0].strip()
        priority = _normalize_ac_priority(row[1])
        priority_rows.append(priority)
        if ac_id_raw:
            id_match = _AC_ID_RE.search(ac_id_raw)
            if id_match:
                priority_map[id_match.group(1)] = priority

    # Walk AC bullets in order; for each `[~]` AC at required priority, check for inline note.
    failures: list[str] = []
    ac_index = 0
    status_noted = _ac_items_with_status_line(ac_section)
    for (mark, raw_text), has_status_line in zip(_lint_ac_items(ac_section), status_noted):
        text_part = raw_text.strip()
        # Wave 1zime (1zimq): the id comes only from the start of the item, so
        # an id cited later never lends its priority.
        ac_id = change_doc_checklist.leading_ac_id(text_part) or ""
        # Resolve priority by id first, then positional fallback.
        priority = priority_map.get(ac_id)
        if priority is None and ac_index < len(priority_rows):
            priority = priority_rows[ac_index]
        if priority is None:
            priority = "unknown"
        ac_index += 1

        # Only enforce on required-priority ACs.
        if priority != "required":
            continue
        # Only check ACs that use the tilde marker.
        if mark != "~":
            continue

        # Has an inline italic segment?
        if _INLINE_ITALIC_RE.search(text_part):
            continue
        # Or a `*Status: ...*` continuation line (23042)?
        if has_status_line:
            continue
        # Or sufficient prose length after the AC label?
        rationale = ""
        ac_label_match = re.match(r"AC-[\w\-]+:\s*(.*)$", text_part)
        if ac_label_match:
            rationale = ac_label_match.group(1).strip()
        if len(rationale) >= _INLINE_NOTE_MIN_CHARS:
            continue

        failures.append(
            f"{rel}: `[~]` required AC `{ac_id or '<unidentified>'}` lacks an inline status note. "
            "Wrap the rationale in italics (e.g. *Operator-directed removal during implementation, "
            "see Decision Log entry on <date>*) or include at least "
            f"{_INLINE_NOTE_MIN_CHARS} characters of prose explaining the deferral. "
            "See seed `170-plan-spec.prompt.md` for the convention."
        )
    return failures


def _metadata_value(text: str, key: str) -> str | None:
    prefix = f"{key}:"
    for raw_line in text.splitlines():
        if raw_line.startswith(prefix):
            return raw_line.split(":", 1)[1].strip()
    return None


def _check_agent_role_metadata(root: Path, only: set[Path] | None = None, skip: set[Path] | None = None) -> list[str]:
    """``only`` (wave 1p9c1): when provided, restrict to those paths for the incremental lint path;
    when None the behavior is unchanged (whole-tree). ``skip`` (wave 1p9cj): exclude these paths
    (oversized docs skipped by the file-size guard)."""
    failures: list[str] = []
    agents_root = root / "docs" / "agents"
    if not agents_root.is_dir():
        return failures
    seen: set[Path] = set()
    for rel in sorted(_AGENT_ROLE_REQUIRED_PATHS):
        path = root / rel
        if not path.is_file():
            continue
        if only is not None and path not in only:
            continue
        if skip is not None and path in skip:
            continue
        rel = relative_to_root(root, path)
        if path.name in _AGENT_ROLE_EXEMPT_NAMES:
            continue
        text = read_doc_text(root, path)
        if text is None:
            continue  # a refused record document (wave 200xy, 200v1)
        role_match = _ROLE_RE.search(text)
        if not role_match:
            failures.append(f"{rel}: missing required `Role:` metadata")
            seen.add(path)
            continue
        role = role_match.group(1).strip()
        if role != path.stem and role not in _LEGACY_ROLE_NAMES.get(path.stem, ()):
            failures.append(f"{rel}: `Role:` must match filename slug `{path.stem}`")
        seen.add(path)
    for path in sorted(agents_root.rglob("*.md")):
        if path in seen:
            continue
        # History and memory are tested on the root-relative path (wave 1zyb2, 1zxnt).
        relative = path.relative_to(root)
        if path.name in _AGENT_ROLE_EXEMPT_NAMES or is_history_path(relative) or "memory" in relative.parts:
            continue
        if only is not None and path not in only:
            continue
        if skip is not None and path in skip:
            continue
        rel = relative_to_root(root, path)
        text = read_doc_text(root, path)
        if text is None:
            continue  # a refused record document (wave 200xy, 200v1)
        role_match = _ROLE_RE.search(text)
        if not role_match:
            failures.append(
                f"{rel}: missing required `Role:` metadata "
                "(the dashboard classifies agents by this field; missing field = invisible agent)"
            )
            continue
        role = role_match.group(1).strip()
        if role != path.stem and role not in _LEGACY_ROLE_NAMES.get(path.stem, ()):
            failures.append(f"{rel}: `Role:` must match filename slug `{path.stem}`")
    return failures


def _expected_agent_category(path: Path) -> str | None:
    """The category a ``docs/agents`` doc must declare, or ``None`` when exempt.

    ``path`` is RELATIVE to the repository root (wave 1zyb2, 1zxnt), so an
    ancestor directory of the checkout never decides a component test.
    """
    if path.name in _CATEGORY_EXEMPT_NAMES or is_history_path(path) or "memory" in path.parts:
        return None
    if path.stem.startswith("factor-") or "factor" in path.parts:
        return "factor"
    if "personas" in path.parts:
        return "persona"
    if "specialists" in path.parts:
        return "specialist"
    if path.stem in _COORDINATE_STEMS or any(path.stem.endswith(s) for s in _COORDINATE_SUFFIXES):
        return "coordinate"
    if path.stem in _REVIEW_STEMS or any(path.stem.endswith(s) for s in _REVIEW_SUFFIXES):
        return "review"
    if path.stem in _BUILD_STEMS or any(path.stem.endswith(s) for s in _BUILD_SUFFIXES):
        return "build"
    return "specialist"


def _check_agent_category_metadata(root: Path, only: set[Path] | None = None, skip: set[Path] | None = None) -> list[str]:
    """``only`` (wave 1p9c1): when provided, restrict to those paths for the incremental lint path;
    when None the behavior is unchanged (whole-tree). ``skip`` (wave 1p9cj): exclude these paths
    (oversized docs skipped by the file-size guard)."""
    failures: list[str] = []
    agents_root = root / "docs" / "agents"
    if not agents_root.is_dir():
        return failures
    for path in sorted(agents_root.rglob("*.md")):
        # History and memory are tested on the root-relative path (wave 1zyb2, 1zxnt).
        relative = path.relative_to(root)
        if path.name in _CATEGORY_EXEMPT_NAMES or is_history_path(relative) or "memory" in relative.parts:
            continue
        if only is not None and path not in only:
            continue
        if skip is not None and path in skip:
            continue
        rel = relative_to_root(root, path)
        text = read_doc_text(root, path)
        if text is None:
            continue  # a refused record document (wave 200xy, 200v1)
        category_match = _CATEGORY_RE.search(text)
        if not category_match:
            failures.append(f"{rel}: missing required `Category:` metadata")
            continue
        category = category_match.group(1).strip()
        expected = _expected_agent_category(relative)
        if expected is not None and category != expected:
            failures.append(f"{rel}: `Category:` must be `{expected}`")
    return failures


_FACTOR_ID_RE = re.compile(r"^\d{2}$")
_FACTOR_CANONICAL_RE = re.compile(r"^factor-(\d{2})-[a-z0-9][a-z0-9\-]*$")
# A YAML frontmatter block is a `---` fence on the very first line, a body, and a
# closing `---` fence. A factor wrapper missing this block cannot load as a
# native subagent (Claude Code requires the frontmatter to register the agent).
_FRONTMATTER_RE = re.compile(r"\A---\s*\n.*?\n---\s*(?:\n|$)", re.DOTALL)
_FACTOR_RECOVERY = (
    "regenerate the canonical+wrapper pair via `seed-050` task 5 "
    "(or an `Upgrade Wavefoundry` reconciliation) — do not hand-relocate or retire the wrapper, "
    "and keep the canonical home flat at `docs/agents/` (never `docs/agents/factors/`)"
)


def _factor_canonical_for(root: Path, factor_id: str) -> Path | None:
    """Return the canonical `docs/agents/factor-<nn>-*.md` for a factor number, if one exists.

    The kebab-case name segment is not 1:1 with the repo-profile `name` field
    (e.g. "Build / release / run" -> `build-release-run`), so the canonical doc
    is located by its zero-padded two-digit number prefix.
    """
    agents_root = root / "docs" / "agents"
    if not agents_root.is_dir():
        return None
    matches = sorted(agents_root.glob(f"factor-{factor_id}-*.md"))
    return matches[0] if matches else None


def check_factor_surface(root: Path) -> tuple[list[str], list[str]]:
    """Wave 1p79x / 1p7ac — the declared-but-missing gate for the factor-review surface.

    Wave 1p7ac re-keys the canonical-doc requirement off the **operational active-lane
    set** — `docs/workflow-config.json` `factor_review_policy.applicable_factors` — NOT
    the broader `docs/repo-profile.json` `factor_review` applicability *assessment* that
    `1p79x` keyed off. The canonical factor docs are the review-LANE artifacts, so they
    must be required for the lanes a repo actually runs, not for every factor merely
    assessed relevant. `repo-profile` answers "is this factor relevant?";
    `workflow-config.applicable_factors` answers "do we run a lane for it?" — only the
    latter implies a canonical doc.

    Returns ``(failures, warnings)``:

      ERRORS (failures, block the gate):
      (a) each factor in `applicable_factors` must have its canonical
          `docs/agents/factor-<nn>-<name>.md` with `Role: factor-<nn>-<name>` +
          `Category: factor` headers — a missing/malformed canonical for an ACTIVE
          lane is the real defect;
      (b) a `.claude/agents/factor-*.md` wrapper with NO matching canonical source
          is an orphan wrapper (wrappers are optional rendered copies, never the
          source of truth), regardless of the lane set;
      (c) a factor wrapper present but missing YAML frontmatter cannot load as a
          native subagent, regardless of the lane set.

      WARNINGS (non-blocking, surfaced for operator reconciliation):
      (d) a factor marked `applicable` in `repo-profile.json` `factor_review` but NOT
          present in `applicable_factors` — assessed-relevant with no active review
          lane. Visible but unblocked (no forced doc over-generation).

    An absent/empty `applicable_factors` (retired lane) requires NO canonical docs even
    when `repo-profile` still marks factors `applicable` (those surface as (d) warnings).
    """
    failures: list[str] = []
    warnings: list[str] = []

    # The operational active-lane set drives the canonical-doc requirement.
    active_factors: set[str] = set()
    config_path = root / "docs" / "workflow-config.json"
    if config_path.is_file():
        config, cfg_err = load_json(config_path)
        if cfg_err is None and isinstance(config, dict):
            policy = config.get("factor_review_policy")
            if isinstance(policy, dict):
                raw_active = policy.get("applicable_factors")
                if isinstance(raw_active, list):
                    active_factors = {
                        str(fid) for fid in raw_active if _FACTOR_ID_RE.match(str(fid))
                    }

    # (a) Each active-lane factor must have a canonical doc with the factor headers.
    for factor_id in sorted(active_factors):
        canonical = _factor_canonical_for(root, factor_id)
        if canonical is None:
            failures.append(
                f"docs/agents/: factor `{factor_id}` is an active review lane in "
                f"docs/workflow-config.json `factor_review_policy.applicable_factors` but "
                f"has no canonical `docs/agents/factor-{factor_id}-<name>.md` — "
                f"{_FACTOR_RECOVERY}"
            )
            continue
        rel = relative_to_root(root, canonical)
        text = read_doc_text(root, canonical)
        if text is None:
            continue  # a refused record document (wave 200xy, 200v1)
        role_match = _ROLE_RE.search(text)
        if not role_match:
            failures.append(
                f"{rel}: active-lane factor `{factor_id}` canonical doc is missing the "
                f"`Role: {canonical.stem}` header — {_FACTOR_RECOVERY}"
            )
        elif role_match.group(1).strip() != canonical.stem:
            failures.append(
                f"{rel}: factor canonical `Role:` must match filename slug `{canonical.stem}`"
            )
        category_match = _CATEGORY_RE.search(text)
        if not category_match:
            failures.append(
                f"{rel}: active-lane factor `{factor_id}` canonical doc is missing the "
                f"`Category: factor` header — {_FACTOR_RECOVERY}"
            )
        elif category_match.group(1).strip() != "factor":
            failures.append(f"{rel}: factor canonical `Category:` must be `factor`")

    # (d) Assessment-vs-lane drift WARNING (non-blocking): a factor assessed
    # `applicable` in repo-profile that has no active review lane. Surfaces the gap
    # for operator reconciliation without forcing doc over-generation or blocking.
    #
    # Wave 1p9bm (1p9bp): when the lane set is ENTIRELY empty (a fresh install that
    # never seeded `applicable_factors`) and several factors are applicable, emit ONE
    # consolidated advisory with a single next step instead of N near-identical per-
    # factor warnings — the field report hit ~10 of these on every audit. When the
    # lane set is non-empty (genuine partial drift on specific factors), keep the
    # precise per-factor warnings so the operator sees exactly which factor drifted.
    profile_path = root / "docs" / "repo-profile.json"
    if profile_path.is_file():
        data, err = load_json(profile_path)
        if err is None and isinstance(data, dict):
            factor_review = data.get("factor_review")
            if isinstance(factor_review, dict):
                inactive_applicable: list[str] = []
                for factor_id, entry in sorted(factor_review.items()):
                    if not _FACTOR_ID_RE.match(str(factor_id)):
                        continue
                    if not isinstance(entry, dict):
                        continue
                    status = str(entry.get("status", "")).strip().casefold()
                    if status != "applicable":
                        continue
                    if str(factor_id) in active_factors:
                        continue
                    inactive_applicable.append(str(factor_id))
                if not active_factors and inactive_applicable:
                    # Wave 24i2t (24fw1): plain wording, and one factor is enough; the
                    # per-factor wording below is kept for projects with some reviews on.
                    count = len(inactive_applicable)
                    factor_list = ", ".join(f"`{fid}`" for fid in inactive_applicable)
                    noun = "factor (review area)" if count == 1 else "factors (review areas)"
                    warnings.append(
                        f"{FACTOR_REVIEWS_OFF_WARNING_PREFIX}, although docs/repo-profile.json "
                        f"marks {count} {noun} as relevant: {factor_list}. "
                        f"That is fine to start with, and it blocks nothing. To switch some on, "
                        f"add their numbers to `factor_review_policy.applicable_factors` in "
                        f"docs/workflow-config.json, mark any you leave off `partial` in "
                        f"docs/repo-profile.json, and ask your agent to generate their reviewer "
                        f"docs (`docs/agents/factor-<nn>-<name>.md`); docs lint reports an error "
                        f"for each one until its doc exists, and each becomes a reviewer agent that "
                        f"wave reviews can call on. To keep none, mark them `partial` in docs/repo-profile.json, "
                        f"which stops this notice."
                    )
                else:
                    for factor_id in inactive_applicable:
                        warnings.append(
                            f"docs/repo-profile.json: factor `{factor_id}` is marked "
                            f"`applicable` (assessment) but is not in docs/workflow-config.json "
                            f"`factor_review_policy.applicable_factors` (no active review lane) — "
                            f"reconcile: add it to `applicable_factors` to run a lane (which "
                            f"requires its canonical doc), or align the assessment to `partial` "
                            f"if it is not an active lane. No canonical doc is required while it "
                            f"is not an active lane."
                        )

    # (b)/(c) Validate any `.claude/agents/factor-*.md` wrappers: orphan + frontmatter.
    # These run regardless of the lane set — a malformed wrapper is always a defect.
    claude_agents = root / ".claude" / "agents"
    if claude_agents.is_dir():
        for wrapper in sorted(claude_agents.glob("factor-*.md")):
            id_match = _FACTOR_CANONICAL_RE.match(wrapper.stem)
            wrapper_rel = relative_to_root(root, wrapper)
            factor_id = id_match.group(1) if id_match else None
            canonical = _factor_canonical_for(root, factor_id) if factor_id else None
            if canonical is None:
                failures.append(
                    f"{wrapper_rel}: factor wrapper has no matching canonical source "
                    f"`docs/agents/{wrapper.stem}.md` (orphan wrapper) — {_FACTOR_RECOVERY}"
                )
            wrapper_text = read_text(wrapper)
            if not _FRONTMATTER_RE.match(wrapper_text):
                failures.append(
                    f"{wrapper_rel}: factor wrapper is missing YAML frontmatter "
                    f"(no leading `---` fenced block) so it cannot load as a native subagent — "
                    f"{_FACTOR_RECOVERY}"
                )
    return failures, warnings


def _is_activated_wave(text: str) -> bool:
    for raw_line in text.splitlines():
        if raw_line.startswith("Activated at:"):
            return raw_line.split(":", 1)[1].strip().casefold() != "not activated"
    return False


def _wave_requires_wave_owned_change_docs(text: str) -> bool:
    """Ready/active/implementing waves and activated waves must keep admitted specs under the wave folder only.

    `implementing` is the status every OPEN wave actually holds (1v0lx: its
    omission let a missing admitted doc pass lint exactly where implementation
    happens). The `_is_activated_wave` fallback stays: no framework script
    writes `Activated at:`, but seeds 170/180/190 instruct implementing agents
    to set it, so the conjunct is workflow-live in seed-following repos.
    """
    match = change_doc_checklist.wave_status_match(text, allow_backticks=True)
    status = match.group(1).lower() if match else ""
    if status in {"active", "implementing", "ready"}:
        return True
    if status in HISTORICAL_CONTAINER_STATUSES:
        return False
    return _is_activated_wave(text)


@dataclass(slots=True)
class WorkRecord:
    record_id: str
    status: str | None = None
    previous_status: str | None = None
    depends_on: list[str] = field(default_factory=list)
    path: str = ""
    wave_id: str | None = None
    anchor_type: str = "change"
    # Wave 1zls7 (1zlu0 repair): every status line attributed to the record,
    # in order; ``None`` for a status-labelled line whose value the strict
    # pattern cannot read.  ``status`` keeps the last readable value.
    status_values: list[str | None] = field(default_factory=list)


@dataclass(slots=True)
class WaveRecord:
    wave_id: str
    path: str
    record_ids: list[str] = field(default_factory=list)


def visible_wave_headings(visible: list[str]) -> list[tuple[int, str]]:
    """Level-two ATX section boundaries in lines with comments and fences masked."""
    return [(index, heading) for index, line in enumerate(visible)
            if (heading := _vocab.normalized_h2(line)) is not None]


def normalized_roster_headings() -> set[str]:
    return {heading for line in _vocab.member_headings()
            if (heading := _vocab.normalized_h2(line)) is not None}


def member_roster_ranges(lines: list[str]) -> list[tuple[int, int]]:
    """Return each visible roster's heading index and exclusive end in document order."""
    headings = normalized_roster_headings()
    visible = change_doc_checklist.comment_visible_lines(
        [line.rstrip("\r\n") for line in lines], mask_literals_to_eof=True,
    )
    sections = []
    start = None
    for index, heading in visible_wave_headings(visible):
        if start is not None:
            sections.append((start, index))
        start = index if heading in headings else None
    if start is not None:
        sections.append((start, len(lines)))
    return sections


def member_roster_bodies(text: str) -> list[str]:
    lines = text.split("\n")
    return ["\n".join(lines[start + 1:end]) for start, end in member_roster_ranges(lines)]


def competing_roster_message(text: str) -> str | None:
    # Each candidate contains its title's first word regardless of ATX spacing
    # and closing hashes. Markdown masking can turn comments into spaces.
    first_words = {heading[3:].partition(" ")[0] for heading in normalized_roster_headings()}
    if sum(text.count(word) for word in first_words) < 2:
        return None
    sections = member_roster_ranges(text.split("\n"))
    if len(sections) > 1:
        numbers = ", ".join(str(start + 1) for start, _ in sections)
        return f"Competing roster headings on lines {numbers}. Consolidate the admitted entries under one roster heading and retry."
    return None


def conflicting_spec_labels(text: str, *, roster: bool = False) -> bool:
    """Detect competing generations of the same field in one logical record."""
    labels = (_vocab.MEMBER_ID_LABEL, _vocab.MEMBER_STATUS_LABEL, _vocab.PREVIOUS_STATUS_LABEL)
    spellings = {alias: key for key in labels for alias in _vocab.record_label_spellings(key)}
    if not any(alias != key and alias + ":" in text and key + ":" in text
               for alias, key in spellings.items()):
        return False
    visible = change_doc_checklist.unfenced_text(text)
    bodies = (member_roster_bodies(visible)
              if roster else [re.split(r"(?m)^## ", visible, maxsplit=1)[0]])
    for body in bodies:
        declarations = {}
        for line in body.splitlines():
            label, sep, value = line.strip().partition(":")
            key = spellings.get(label)
            if not sep or not key:
                continue
            if roster and key == _vocab.MEMBER_ID_LABEL and _vocab.MEMBER_STATUS_LABEL in declarations:
                declarations = {}
            previous = declarations.get(key)
            if previous and previous[0] != label and previous[1] != value.strip():
                return True
            declarations[key] = label, value.strip()
    return False


def _parse_change_records(text: str, rel: str) -> list[WorkRecord]:
    records: list[WorkRecord] = []
    text = change_doc_checklist.comment_visible_text(text)
    lines = text.splitlines()
    current: WorkRecord | None = None
    # Wave 1zoju (1zogm): a `Depends On:` line inside a closed fenced block is
    # an example, not a declaration; every other branch still reads fenced
    # lines (the close-status union stays fail-closed).
    fenced = change_doc_checklist.fenced_line_flags(lines)
    current_wave_id = WAVE_ID_PATTERN.findall(text)
    wave_id = current_wave_id[0] if len(current_wave_id) == 1 else None
    for raw_line, is_fenced in zip(lines, fenced):
        line = raw_line.strip()
        change_match = CHANGE_ID_PATTERN.match(line)
        if change_match:
            if current is not None:
                records.append(current)
            current = WorkRecord(record_id=change_match.group(1), path=rel, wave_id=wave_id, anchor_type="change")
            continue
        if current is None:
            continue
        status_match = CHANGE_STATUS_PATTERN.match(line)
        if status_match:
            current.status = status_match.group(1)
            current.status_values.append(current.status)
            continue
        previous_status_match = PREVIOUS_CHANGE_STATUS_PATTERN.match(line)
        if previous_status_match:
            current.previous_status = previous_status_match.group(1)
            continue
        if CHANGE_STATUS_LABEL_LINE_PATTERN.match(line):
            current.status_values.append(None)
            continue
        depends_match = None if is_fenced else DEPENDS_ON_LINE_PATTERN.match(line)
        if depends_match:
            current.depends_on.extend(BACKTICK_VALUE_PATTERN.findall(depends_match.group(1)))
    if current is not None:
        records.append(current)
    if records and (any(record.status is not None for record in records) or member_roster_ranges(lines)):
        return records
    return []


def fenced_member_dependency_lines(text: str) -> list[tuple[int, str | None, str]]:
    """Each fenced `Depends On:` line inside a wave record's member section
    (wave 1zoju, 1zogm), as ``(line number, owning record id, stripped line)``.

    The section starts at an unfenced member heading and ends at the next
    unfenced ``## `` heading; the owner is the record the parsers attribute the
    line to (the last id line above it, fenced or not)."""
    lines = change_doc_checklist.comment_visible_lines(text.splitlines())
    fenced = change_doc_checklist.fenced_line_flags(lines)
    found: list[tuple[int, str | None, str]] = []
    for start, end in member_roster_ranges(lines):
        owner = None
        for index in range(start + 1, end):
            line = lines[index].strip()
            id_match = CHANGE_ID_PATTERN.match(line) or ITEM_ID_PATTERN.match(line)
            if id_match:
                owner = id_match.group(1)
            elif fenced[index] and DEPENDS_ON_LINE_PATTERN.match(line):
                found.append((index + 1, owner, line))
    return found


def _unmet_dependency_message(rel: str, record: WorkRecord, dependency_record: WorkRecord) -> str:
    """The docs-lint failure for a progressable record whose dependency is not
    done (wave 1zls7, 1zlu0).  The requirement wording follows the
    DEPENDENCY's anchor type, as ``is_done`` does: a change dependency must be
    done (terminal or `implemented`), a legacy item dependency terminal."""
    if dependency_record.anchor_type == "change":
        requirement = (
            "The dependency must reach a done status (terminal, or `implemented`)"
            f"{allowed_values_suffix(DONE_CHANGE_STATUSES)}"
        )
    else:
        requirement = (
            "The dependency must reach a terminal status"
            f"{allowed_values_suffix(TERMINAL_ITEM_STATUSES)}"
        )
    state = f"is still `{dependency_record.status}`" if dependency_record.status else "has no readable status"
    return (
        f"{rel}: {record.anchor_type} `{record.record_id}` is `{record.status}` but dependency "
        f"`{dependency_record.record_id}` {state}. {requirement}"
    )


def _parse_legacy_item_records(text: str, rel: str) -> list[WorkRecord]:
    records: list[WorkRecord] = []
    lines = text.splitlines()
    current: WorkRecord | None = None
    fenced = change_doc_checklist.fenced_line_flags(lines)  # wave 1zoju (1zogm)
    current_wave_id = WAVE_ID_PATTERN.findall(text)
    wave_id = current_wave_id[0] if len(current_wave_id) == 1 else None
    for raw_line, is_fenced in zip(lines, fenced):
        line = raw_line.strip()
        item_match = ITEM_ID_PATTERN.match(line)
        if item_match:
            if current is not None:
                records.append(current)
            current = WorkRecord(record_id=item_match.group(1), path=rel, wave_id=wave_id, anchor_type="item")
            continue
        if current is None:
            continue
        status_match = ITEM_STATUS_PATTERN.match(line)
        if status_match:
            current.status = status_match.group(1)
            current.status_values.append(current.status)
            continue
        previous_status_match = PREVIOUS_ITEM_STATUS_PATTERN.match(line)
        if previous_status_match:
            current.previous_status = previous_status_match.group(1)
            continue
        if ITEM_STATUS_LABEL_LINE_PATTERN.match(line):
            current.status_values.append(None)
            continue
        depends_match = None if is_fenced else DEPENDS_ON_LINE_PATTERN.match(line)
        if depends_match:
            current.depends_on.extend(BACKTICK_VALUE_PATTERN.findall(depends_match.group(1)))
    if current is not None:
        records.append(current)
    return records


def _parse_work_records(text: str, rel: str) -> list[WorkRecord]:
    change_records = _parse_change_records(text, rel)
    if change_records:
        return change_records
    return _parse_legacy_item_records(text, rel)


def status_drift_exempt(wave_text: str) -> bool:
    """Preserve historical member status as it was recorded."""
    match = change_doc_checklist.wave_status_match(wave_text, allow_backticks=True)
    return match is not None and match.group(1).lower() in HISTORICAL_CONTAINER_STATUSES


def _wave_status_failure(text: str, rel: str) -> str | None:
    match = change_doc_checklist.wave_status_match(text, allow_backticks=True)
    if match and match.group(1).lower() in CONTAINER_STATUSES:
        return None
    rows = change_doc_checklist.wave_status_headers(text)
    if not rows:
        detail = "missing Status header"
    elif len(rows) == 1:
        detail = f"unrecognized Status value {rows[0].group(1)!r}"
    else:
        detail = "multiple Status headers: " + ", ".join(repr(row.group(1)) for row in rows)
    return f"{rel}: {detail}{allowed_values_suffix(CONTAINER_STATUSES)}"


def change_doc_header_status(raw: str) -> str | None:
    """A spec's status from its leading metadata (wave 1zoju,
    1zodx): CRLF normalised, the text before the first ``## `` heading, the
    first member-status match; ``None`` when absent. This is the reading
    ``wf_close_spec`` uses."""
    text = change_doc_checklist.comment_visible_text(raw.replace("\r\n", "\n"))
    heading = re.search(r"(?m)^## ", text)
    header = text if heading is None else text[: heading.start()]
    match = CHANGE_STATUS_PATTERN.search(header)
    return match.group(1) if match else None


def member_status_drift(wave_text: str, wave_dir: Path, *,
                        change_id: str | None = None,
                        root: Path | None = None) -> list[tuple[str, str | None, str | None]]:
    """``(change_id, wave_status, doc_status)`` for each wave-record member
    whose spec at ``wave_dir / f"{change_id}.md"`` exists and whose
    header status differs (wave 1zoju, 1zodx). A missing or unreadable
    spec is not drift; a header with no readable status is drift with
    ``doc_status`` ``None``. ``change_id`` limits the comparison to one member
    (one document read). Wave 1zxo0 (1zxns): each document is read under the
    member-doc rule inside ``root`` (without it, the wave folder bounds the
    read); a refused document is unreadable, not drift. The helper is imported
    here, not at module level, to avoid an import cycle."""
    from lifecycle_gate_support import _read_member_doc_bytes, is_change_id

    read_root = root if root is not None else wave_dir
    drift: list[tuple[str, str | None, str | None]] = []
    for record in _parse_change_records(wave_text, ""):
        if change_id is not None and record.record_id != change_id:
            continue
        if not is_change_id(record.record_id):
            continue
        doc_path = wave_dir / f"{record.record_id}.md"
        try:
            raw = _read_member_doc_bytes(wave_dir, doc_path, root=read_root).decode("utf-8")
        except (OSError, UnicodeError):
            continue
        doc_status = change_doc_header_status(raw)
        if doc_status != record.status:
            drift.append((record.record_id, record.status, doc_status))
    return drift


def _status_drift_warning(root: Path, wave_md: Path, entry: tuple[str, str | None, str | None]) -> str:
    change_id, wave_status, doc_status = entry
    doc_rel = relative_to_root(root, wave_md.parent / f"{change_id}.md")
    wave_value = f"`{wave_status}`" if wave_status else "no readable status"
    doc_value = f"`{doc_status}`" if doc_status else "no readable status"
    return (
        f"{relative_to_root(root, wave_md)}: change `{change_id}` status drift: the wave record says "
        f"{wave_value} but `{doc_rel}` says {doc_value}; update whichever is wrong"
    )


def _wave_record_docs(root: Path, roots: record_paths.RecordRoots, *, include_evidence: bool = True) -> list[Path]:
    """Every ``*.md`` inside a discovered wave folder (wave 1y0gz).

    The wave folders come from :func:`record_paths.discover_wave_dirs` (the
    one walk primitive: flat children, or the bounded nested walk that skips
    symlinks, dot-prefixed directories and anything deeper than ``MAX_DEPTH``),
    so lint sees exactly the set the MCP tools see. Within a wave folder the
    walk is recursive. Lifecycle callers exclude evidence after file checks
    so a pasted record cannot supply state. It does NOT descend into a subdirectory that
    itself holds a ``wave.md`` (a nested sub-wave is discovery's business, and
    discovery excludes it), so the docs lint reads belong to exactly the
    discovered wave folders."""
    docs: list[Path] = []
    wave_dirs = set(lint_wave_dirs(root, roots))
    for wave_dir in sorted(wave_dirs):
        for path in _wave_folder_docs(wave_dir, root):
            if include_evidence or not is_wave_evidence(path, wave_dirs):
                docs.append(path)
    return sorted(docs)


def lint_wave_dirs(root: Path, roots: record_paths.RecordRoots) -> list[Path]:
    """The discovered wave folders docs-lint reads (wave 200xy, 200v1).

    ``record_paths.discover_wave_dirs`` follows a linked record file for its
    framework-wide callers and stays unchanged; here a folder whose record file
    is not an ``lstat`` regular file holds a refused record document, which is
    recorded once in the refusal registry, and the folder is skipped by every
    per-wave pass."""
    return [
        wave_dir
        for wave_dir in record_paths.discover_wave_dirs(root, roots)
        if record_entry_is_regular(root, wave_dir / _vocab.RECORD_FILENAME)
    ]


def _wave_folder_docs(wave_dir: Path, root: Path | None = None) -> list[Path]:
    """Every ``*.md`` file under ``wave_dir``, pruning any subdirectory that
    holds its own record file (that subtree is a different, undiscovered wave).
    Wave 200xy (200v1): an entry is kept only when ``lstat`` shows a regular
    file; with ``root`` given, a link or special file is recorded as refused."""
    docs: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(wave_dir):
        current = Path(dirpath)
        dirnames[:] = sorted(
            name for name in dirnames if not (current / name / _vocab.RECORD_FILENAME).is_file()
        )
        for name in filenames:
            if not name.endswith(".md"):
                continue
            entry = current / name
            if root is not None:
                if record_entry_is_regular(root, entry):
                    docs.append(entry)
                continue
            try:
                if stat.S_ISREG(os.lstat(entry).st_mode):
                    docs.append(entry)
            except OSError:
                continue
    return docs


def _wave_record_files(root: Path, roots: record_paths.RecordRoots) -> list[Path]:
    """The record file of every wave folder docs-lint reads, sorted."""
    return sorted(wave_dir / _vocab.RECORD_FILENAME for wave_dir in lint_wave_dirs(root, roots))


def _collect_wave_state(root: Path) -> tuple[dict[str, WaveRecord], dict[str, WorkRecord]]:
    waves: dict[str, WaveRecord] = {}
    records: dict[str, WorkRecord] = {}
    roots = resolve_record_roots(root)
    if roots is None:
        return waves, records  # invalid record layout: fail closed (reported by the callers)
    for path in _wave_record_docs(root, roots, include_evidence=False):
        if path.name == "README.md":
            continue
        rel = relative_to_root(root, path)
        text = read_doc_text(root, path)
        if text is None:
            continue  # a refused record document (wave 200xy, 200v1)
        wave_matches = WAVE_ID_PATTERN.findall(text)
        wave_id = wave_matches[0] if len(wave_matches) == 1 else None
        if wave_id:
            work_records = _parse_work_records(text, rel)
            waves[wave_id] = WaveRecord(wave_id=wave_id, path=rel, record_ids=[record.record_id for record in work_records])
            for record in work_records:
                records[record.record_id] = record
    return waves, records


def _parse_required_reviewer_lanes(readiness_text: str) -> set[str]:
    required: set[str] = set()
    for raw_line in readiness_text.splitlines():
        normalized = raw_line.strip()
        if "required reviewer lanes:" not in normalized.casefold():
            continue
        lower = normalized.casefold()
        for lane in (
            "code-reviewer",
            "qa-reviewer",
            "architecture-reviewer",
            "security-reviewer",
            "performance-reviewer",
            "docs-contract-reviewer",
            "release-reviewer",
            "factor-09-disposability",
        ):
            if lane in lower:
                required.add(lane)
    return required


def _review_lane_markers() -> dict[str, tuple[str, ...]]:
    return {
        "code-reviewer": ("code review", "code-reviewer"),
        "qa-reviewer": ("qa review", "qa-reviewer"),
        "architecture-reviewer": ("architecture review", "architecture-reviewer"),
        "security-reviewer": ("security review", "security-reviewer"),
        "performance-reviewer": ("performance review", "performance-reviewer"),
        "docs-contract-reviewer": ("docs-contract review", "docs contract review", "docs-contract-reviewer"),
        "release-reviewer": ("release review", "release-reviewer"),
        "factor-09-disposability": ("factor-09-disposability", "disposability"),
    }


def check_closed_wave_requirements(root: Path) -> list[str]:
    failures: list[str] = []
    roots = resolve_record_roots(root, failures)
    if roots is None:
        return failures  # invalid record layout: fail closed
    terminal_statuses = {"complete", "completed", "deferred", "moved", "superseded", "closed"}
    handoff_text = read_text(root / "docs/agents/session-handoff.md") if (root / "docs/agents/session-handoff.md").exists() else ""

    for path in _wave_record_docs(root, roots, include_evidence=False):
        if path.name == "README.md":
            continue
        rel = relative_to_root(root, path)
        text = read_doc_text(root, path)
        if text is None:
            continue  # a refused record document (wave 200xy, 200v1)
        if not re.search(rf"(?m)^{_vocab.ID_KEY_RE}:", text) or ("## Items" not in text and not member_roster_ranges(text.splitlines())):
            continue
        status = (_metadata_value(text, "Status") or "").casefold()
        sections = _extract_sections(text)
        # Current state is prose in most waves; use direct text probe.
        is_closed_wave = status in {"completed", "closed"} and "**current state:** completed." in text.casefold()
        if not is_closed_wave:
            continue

        completed_at = _metadata_value(text, "Completed at")
        if not completed_at:
            failures.append(f"{rel}: closed wave must record `Completed at`")

        work_records = _parse_work_records(text, rel)
        if not work_records:
            failures.append(f"{rel}: closed wave must declare at least one change")
        for record in work_records:
            if record.status is None:
                status_label = _vocab.MEMBER_STATUS_LABEL if record.anchor_type == "change" else "Item Status"
                failures.append(f"{rel}: closed wave {record.anchor_type} `{record.record_id}` is missing `{status_label}`")
            elif record.status.casefold() not in terminal_statuses:
                failures.append(
                    f"{rel}: closed wave {record.anchor_type} `{record.record_id}` must be terminal, found `{record.status}`"
                )

        readiness = sections.get("## Readiness checkpoints", "")
        reviews = sections.get("## Review checkpoints", "")
        required_lanes = _parse_required_reviewer_lanes(readiness)
        review_markers = _review_lane_markers()
        lowered_reviews = reviews.casefold()
        for lane in sorted(required_lanes):
            markers = review_markers.get(lane, (lane,))
            if not any(marker in lowered_reviews for marker in markers):
                failures.append(
                    f"{rel}: closed wave is missing review checkpoint evidence for required reviewer lane `{lane}`"
                )

        if re.search(rf"(?m)^{_vocab.ID_KEY_RE}:", text):
            wave_ids = WAVE_REFERENCE_PATTERN.findall(text)
            if wave_ids:
                wave_id = wave_ids[0]
                if f"Active wave ID: `{wave_id}`" in handoff_text or f"Active wave ID: {wave_id}" in handoff_text:
                    failures.append(
                        f"{rel}: closed wave `{wave_id}` still appears as active in `docs/agents/session-handoff.md`"
                    )

    return failures


def check_plan_filenames(root: Path, only: set[Path] | None = None, skip: set[Path] | None = None) -> list[str]:
    """Enforce that every `docs/plans/*.md` basename matches its `Change ID` (or `Wave:` for
    wave-level overview plans). Prevents slug-only plan filenames from slipping in during
    staging before wave readiness would normally fire the staging-vs-wave check.

    ``only`` (wave 1p9c1): when provided, restrict the per-file checks to those paths — used by
    the incremental (post-edit) lint path. When None the behavior is unchanged (whole-tree).
    ``skip`` (wave 1p9cj): exclude these paths (oversized docs skipped by the file-size guard)."""
    failures: list[str] = []
    roots = resolve_record_roots(root, failures)
    if roots is None:
        return failures  # invalid record layout: fail closed
    plans_root = roots.plans
    plans_rel = roots.plans_rel
    if not plans_root.is_dir():
        return failures

    skip_names = {"plan-template.md", "README.md"}

    for path in sorted(plans_root.iterdir()):
        if path.suffix != ".md":
            continue
        # Wave 200xy (200v1): a plans-root document is yielded only when
        # ``lstat`` shows a regular file; a link or special file is refused.
        if not record_entry_is_regular(root, path):
            continue
        if path.name in skip_names:
            continue
        if only is not None and path not in only:
            continue
        if skip is not None and path in skip:
            continue
        rel = relative_to_root(root, path)
        text = read_doc_text(root, path)
        if text is None:
            continue  # a refused record document (wave 200xy, 200v1)
        basename = path.stem
        if conflicting_spec_labels(text):
            failures.append(f"{rel}: conflicting spec header fields")

        change_ids = CHANGE_ID_PATTERN.findall(text)
        if change_ids:
            expected = change_ids[0]
            if basename != expected:
                failures.append(
                    f"{rel}: plan filename must match `{_vocab.MEMBER_ID_LABEL}` — rename to "
                    f"`{plans_rel}/{expected}.md` (see `{plans_rel}/plan-template.md` → "
                    f"**{_vocab.MEMBER_ID_LABEL} / Filename**; generate new IDs with "
                    f"`python3 .wavefoundry/framework/scripts/lifecycle_id.py`)"
                )
            if len(set(change_ids)) > 1:
                failures.append(
                    f"{rel}: plan declares multiple `{_vocab.MEMBER_ID_LABEL}` values "
                    f"({', '.join(f'`{cid}`' for cid in sorted(set(change_ids)))}); split into one plan per change"
                )
            continue

        wave_overview_ids = PLAN_WAVE_OVERVIEW_PATTERN.findall(text)
        if wave_overview_ids:
            expected = wave_overview_ids[0]
            if basename != expected:
                failures.append(
                    f"{rel}: wave-level plan filename must match `{_vocab.BACKREF_LABEL}:` identifier — rename to "
                    f"`{plans_rel}/{expected}.md`"
                )
            continue

        undeclared = _undeclared_change_kinds(text)
        if undeclared:
            failures.extend(_undeclared_change_kind_failure(rel, cid, kind) for cid, kind in undeclared)
            continue

        failures.append(
            f"{rel}: plan is missing a `{_vocab.MEMBER_ID_LABEL}:` or `{_vocab.BACKREF_LABEL}:` identifier line — "
            f"generate a change-id with "
            f"`python3 .wavefoundry/framework/scripts/lifecycle_id.py --kind <kind> --slug <slug>`, "
            f"record it as `{_vocab.MEMBER_ID_LABEL}: \\`<id>\\`` in the file, and ensure the filename matches "
            f"(see `{plans_rel}/plan-template.md` → **{_vocab.MEMBER_ID_LABEL} / Filename**)"
        )

    return failures


def check_wave_roots(root: Path) -> list[str]:
    failures: list[str] = []
    roots = resolve_record_roots(root, failures)
    if roots is None:
        return failures  # invalid record layout: fail closed, never probe a guessed root
    # Wave 1y0gz: the waves root comes from the `record_paths` constants (shipped `docs/waves`); the remaining
    # required paths stay literal in WAVE_REQUIRED_PATHS.
    for relative in (roots.waves_rel, *WAVE_REQUIRED_PATHS):
        path = root / relative
        if not path.exists():
            failures.append(f"{relative}: missing required Wavefoundry generated artifact")
    # Wave 1y043: a wave id at two paths is an error from lint exactly as it is
    # from wf_current_wave, so enabling `nested` on a tree with duplicates is
    # reported before any mutation.
    if record_paths.record_root_is_dir(roots.waves, roots.waves_rel):
        failures.extend(
            record_paths.ambiguous_wave_id_diagnostics(
                root, record_paths.discover_wave_dirs(root, roots)
            )
        )
    return failures


_INLINE_MARKER_LINE_RE = re.compile(r"(?mi)^review-evidence-protocol\s*:")


def check_orphan_wave_ledgers(root: Path) -> list[str]:
    """Wave 1to78 (Requirement 6): content-driven orphan-ledger guard.

    Any direct child DIRECTORY of ``docs/waves/`` holding a NON-EMPTY
    ``events.jsonl`` is an orphan candidate regardless of its name shape
    (delivery repair: enumeration is content-driven, not id-shape-driven, so
    the renamed-directory tamper variant, a wave folder moved to a
    non-id-shaped name while its non-empty ledger survives, is detected
    too). The orphan state is a candidate whose sibling ``wave.md`` is
    missing, unreadable, or carries neither the source declaration nor the
    legacy inline marker; enumeration is a cheap listdir, NOT
    wave.md-file-driven, precisely so the cheaper tamper variants (deleting
    or renaming ``wave.md``, or renaming the folder, while the non-empty
    ledger survives) are detected instead of walked around by the
    ``rglob("*.md")`` walk. Stateless (tree-only; no receipt or hash).
    Skips: absent or empty ledgers (fresh scaffolds), and the root-level
    ``docs/waves/events.jsonl`` file (a file, never a child directory). The
    folder name is consulted only through ``is_id_shaped_wave_dir_name``, a
    message hint that decides nothing; this module deliberately holds no
    role predicate, since it enumerates the wave-folder role directly and a
    second copy could drift from the indexer's retrieval exclusion (which
    is content-driven on this same role). A wave.md that carries a
    declaration (even a downgraded one, which fails elsewhere) or
    declaration errors or the legacy inline marker is routed to full
    review-evidence validation, not flagged here.
    """
    failures: list[str] = []
    roots = resolve_record_roots(root, failures)
    if roots is None:
        return failures  # invalid record layout: fail closed
    waves_root = roots.waves
    if not record_paths.record_root_is_dir(waves_root, roots.waves_rel):
        return failures
    # Wave 1y043: content-driven, so the CANDIDATE walk (every directory under
    # the discovery guards, not only folders holding a wave.md).
    for wave_dir in record_paths.walk_wave_candidates(root, roots):
        ledger = wave_dir / "events.jsonl"
        try:
            if not ledger.is_file() or ledger.stat().st_size == 0:
                continue  # absent or empty ledger: fresh scaffold, not orphan
        except OSError:
            continue
        wave_md = wave_dir / _vocab.RECORD_FILENAME
        declared_or_marked = False
        # Wave 200xy (200v1): the record is probed with ``lstat`` and read
        # through the member-doc rule. A link or special file (or a read-time
        # refusal) is recorded once in the refusal registry and the folder is
        # skipped here, so it is never reported a second time as orphaned.
        try:
            wave_md_st = os.lstat(wave_md)
        except OSError:
            wave_md_st = None
        if wave_md_st is not None and not stat.S_ISREG(wave_md_st.st_mode):
            record_refusal(root, wave_md, RECORD_CAUSE_LINK)
            continue
        if wave_md_st is not None:
            text = read_record_text(root, wave_md)
            if text is None:
                continue
            if text is not None:
                source, source_errors = parse_review_evidence_source(text)
                declared_or_marked = (
                    source is not None
                    or bool(source_errors)
                    or _INLINE_MARKER_LINE_RE.search(text) is not None
                )
        if not declared_or_marked:
            shape_note = (
                ""
                if is_id_shaped_wave_dir_name(wave_dir.name)
                else (
                    "; the folder name is not id-shaped, so this may also be a "
                    "renamed wave directory"
                )
            )
            failures.append(
                f"{roots.waves_prefix}{wave_dir.name}: orphaned review ledger: this "
                f"folder holds a non-empty `events.jsonl` but no readable sibling `{_vocab.RECORD_FILENAME}` "
                "carrying `review-evidence-source: events.jsonl` (or the legacy inline "
                "marker); a non-empty ledger requires a declared wave record, so restore "
                f"`{_vocab.RECORD_FILENAME}` or its declaration line from history (Git or backups)"
                f"{shape_note}"
            )
    return failures


def archive_readability_findings(root: Path) -> list[str]:
    """Wave 1z8ts: the advisory ``archive_record_unreadable`` sensor. Archived
    records are history, so no live-document rule applies to them; the only
    check is that each archived wave's record reads under the archive profile."""
    try:
        roots = record_paths.load_record_roots(root)
    except record_paths.RecordLayoutInvalid:
        return []
    if roots.archive is None:
        return []
    record_name = _vocab.archive_profile().RECORD_FILENAME
    findings: list[str] = []
    for wave_dir in record_paths.discover_archive_dirs(root, roots):
        record = wave_dir / record_name
        try:
            record.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            rel = record.relative_to(root).as_posix()
            findings.append(f"{rel}: archived record cannot be read ({type(exc).__name__})")
    return findings


# Change 22y1k: docs/agents/memory/archive, spelled here because the lint library does
# not import the memory module (``memory_records.MEMORY_ARCHIVE_DIR``; a test pins equality).
HEADING_CHECK_MEMORY_ARCHIVE_DIR = "docs/agents/memory/archive"


def _heading_check_history(root: Path, path: Path, roots, closed_cache: dict[Path, bool | None]) -> bool:
    """True when ``path`` is history the heading check never reports: under the record
    archive root, under the memory archive, or in a record folder whose record is
    closed or completed according to its visible status header."""
    if is_under_archive_root(root, path):
        return True
    try:
        rel = path.relative_to(root).as_posix()
    except ValueError:
        rel = ""
    if rel.startswith(HEADING_CHECK_MEMORY_ARCHIVE_DIR + "/"):
        return True
    if roots is None:
        return False
    waves = roots.waves
    if not path.is_relative_to(waves):
        return False
    # Discovery stops at the first record from the configured root. A copy
    # inside evidence belongs to that record, regardless of the copy's status.
    folder = waves
    depth = roots.max_depth if roots.nested else 1
    for part in path.parent.relative_to(waves).parts[:depth]:
        folder /= part
        if folder not in closed_cache:
            record = folder / _vocab.RECORD_FILENAME
            if record.is_file():
                closed_cache[folder] = wave_record_historical(read_record_text(root, record))
            else:
                closed_cache[folder] = None
        historical = closed_cache[folder]
        if historical is not None:
            return historical
    return False


_CONTROL_CHARACTER = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]")
_CONTROL_NAMES = (
    "NUL SOH STX ETX EOT ENQ ACK BEL BS HT LF VT FF CR SO SI DLE DC1 DC2 DC3 DC4 NAK SYN ETB "
    "CAN EM SUB ESC FS GS RS US"
).split()
_C1_NAMES = (
    "C1 C1 BPH NBH IND NEL SSA ESA HTS HTJ VTS PLD PLU RI SS2 SS3 DCS PU1 PU2 STS CCH MW SPA "
    "EPA SOS C1 SCI CSI ST OSC PM APC"
).split()


def _control_character_records(root, paths, skip):
    roots = resolve_record_roots(root)
    closed_cache: dict[Path, bool | None] = {}
    for path in sorted(set(paths)):
        if path in skip or path.suffix != ".md" or _heading_check_history(root, path, roots, closed_cache):
            continue
        text = read_doc_text(root, path)
        if text is None:
            continue
        relative = relative_to_root(root, path)
        line, line_start, previous = 1, 0, 0
        for match in _CONTROL_CHARACTER.finditer(text):
            offset = match.start()
            newlines = text.count("\n", previous, offset)
            if newlines:
                line += newlines
                line_start = text.rindex("\n", previous, offset) + 1
            previous = offset + 1
            yield {"path": relative, "line": line, "column": offset - line_start + 1,
                   "code_point": ord(match.group())}


def scan_markdown_control_characters(root: Path) -> list[dict]:
    """Return every live Markdown occurrence for the incoming upgrade preflight.

    Paths are raw repository-relative POSIX names. The standalone scan skips
    unreadable entries without publishing refusals to a concurrent lint run.
    """
    # Full lint stops on an invalid layout. The standalone caller needs the
    # same signal: an empty list would claim the scan succeeded.
    failures: list[str] = []
    if resolve_record_roots(root, failures) is None:
        raise record_paths.RecordLayoutInvalid(failures)
    with suppress_lint_refusals():
        paths = [*iter_markdown_docs(root), *root.glob("*.md")]
        oversized, _ = _oversized_docs(root, paths, _docs_lint_max_file_bytes(root))
        return list(_control_character_records(root, paths, oversized))


def markdown_control_character_findings(root: Path, paths: Iterable[Path], *, skip=frozenset()) -> list[str]:
    findings = []
    records = _control_character_records(root, paths, skip)
    for path, group in groupby(records, key=itemgetter("path")):
        # The printable ASCII range excludes all controls and is representable
        # even on strict legacy consoles. Keep raw paths in the public records.
        displayed = "".join(char if " " <= char <= "~" else
                            (f"\\u{ord(char):04x}" if ord(char) <= 0xffff else f"\\U{ord(char):08x}")
                            for char in path)
        for count, record in enumerate(group, 1):
            if count <= 10:
                cp = record["code_point"]
                name = _CONTROL_NAMES[cp] if cp < 32 else ("DEL" if cp == 127 else _C1_NAMES[cp - 128])
                findings.append(f"{displayed}:{record['line']}:{record['column']}: control character "
                                f"U+{cp:04X} ({name}) in markdown; delete it or write it as visible text "
                                f"such as U+{cp:04X}")
        if count > 10:
            findings.append(f"{displayed}: {count} control characters in total; first 10 shown")
    return findings


def heading_blank_line_findings(root: Path, paths: Iterable[Path], *,
                                skip: "set[Path] | frozenset[Path]" = frozenset()) -> list[str]:
    """Change 22y1k: the advisory ``heading_without_blank_line_before`` sensor's findings.

    One finding per heading that follows a non-blank line in ``paths``, blockquoted
    headings included (the prepare-time repair leaves those alone). History is never
    reported (``_heading_check_history``); neither is a heading on the first line,
    inside a closed fence, or straight after a renderer ``begin`` marker.
    """
    roots = resolve_record_roots(root)
    closed_cache: dict[Path, bool | None] = {}
    findings: list[str] = []
    for path in sorted(set(paths)):
        if path in skip or path.suffix != ".md":
            continue
        if _heading_check_history(root, path, roots, closed_cache):
            continue
        # Record documents go through the member-doc rule; a refused or unreadable
        # document is skipped here and reported by the checks that own that refusal.
        text = read_doc_text(root, path)
        if text is None:
            continue
        for index in markdown_layout.headings_without_blank_line(text, include_blockquoted=True):
            findings.append(
                f"{relative_to_root(root, path)}:{index + 1}: heading has no blank line before it"
            )
    return findings


def record_discovery_findings(root: Path) -> list[str]:
    """Wave 1z8mm: the advisory ``record_file_not_found`` sensor's findings."""
    message = record_paths.record_discovery_mismatch(root)
    if not message:
        return []
    return [f"{record_paths.unvalidated_record_roots(root).waves_rel}/: {message}"]


def _route_sensor_findings(sensor_id: str, findings: list[str], failures: list[str],
                           warnings: list[str] | None) -> None:
    """Wave 1wuju (1wujs): deliver a registered sensor's findings by its polarity.

    A sensor registered ``advisory`` reaches the ``WARNING:`` channel (the
    ``warnings`` sink the lint CLI threads through) with the same message text
    plus a suffix naming the sensor, and never fails lint; ``blocking`` (and any
    unregistered sensor) is a failure as before. A caller that passes no sink
    receives blocking findings only; the CLI always passes one. An entry whose
    polarity is outside ``SENSOR_POLARITIES`` raises ``ValueError`` so a misspelled
    registration is fixed rather than silently read as blocking.

    Wave 1yzj9: an advisory entry may carry ``decided_wave``, the wave whose
    recorded decision keeps it advisory; its suffix says so instead of promising
    a flip. A ``decided_wave`` that is not a non-empty string, or that is set on
    a blocking entry, raises ``ValueError``. Both checks run before any branch on
    findings or the sink, so a misregistration raises even with no findings."""
    entry = SENSOR_POLARITY_REGISTRY.get(sensor_id)
    if entry is None:
        failures.extend(findings)
        return
    polarity = entry.get("polarity")
    if polarity not in SENSOR_POLARITIES:
        raise ValueError(
            f"sensor `{sensor_id}` is registered with unknown polarity {polarity!r}; "
            f"expected one of {SENSOR_POLARITIES}"
        )
    decided = entry.get("decided_wave")
    if "decided_wave" in entry:
        if not isinstance(decided, str) or not decided.strip():
            raise ValueError(f"sensor `{sensor_id}` has an invalid decided_wave {decided!r}; "
                             "expected a non-empty wave id")
        if polarity != "advisory":
            raise ValueError(f"sensor `{sensor_id}` is blocking but names decided_wave {decided!r}; "
                             "a recorded decision applies only to an advisory sensor")
    if polarity == "advisory":
        if warnings is not None:
            wave = entry.get("introduced_wave", "unknown")
            tail = (f"advisory by recorded decision in wave `{decided}`" if decided is not None
                    else "a flip to blocking is a recorded change")
            warnings.extend(f"{finding} [advisory sensor `{sensor_id}`, introduced in wave `{wave}`; {tail}]"
                            for finding in findings)
        return
    failures.extend(findings)


def check_wave_docs(root: Path, only: set[Path] | None = None, skip: set[Path] | None = None,
                    warnings: list[str] | None = None) -> list[str]:
    """``only`` (wave 1p9c1): when provided, restrict the per-file section/status checks to those
    paths for the incremental lint path. Note the cross-doc duplicate wave-id/item-id detection is
    inherently corpus-wide and only meaningful in the unscoped (full) run — the incremental path
    relies on the full gate at wf_validate_docs/close for that. When None, behavior is unchanged.
    ``skip`` (wave 1p9cj): exclude these paths (oversized docs skipped by the file-size guard).

    The orphan-ledger guard (wave 1to78) runs corpus-wide even on scoped runs:
    its tamper state has no ``wave.md`` path that could appear in ``only``, and
    the directory enumeration is a cheap listdir."""
    failures: list[str] = []
    roots = resolve_record_roots(root, failures)
    if roots is None:
        return failures  # invalid record layout: fail closed
    failures.extend(check_orphan_wave_ledgers(root))
    seen_wave_ids: dict[str, str] = {}
    seen_item_ids: set[str] = set()
    reported_drift: set[tuple[Path, str]] = set()

    def report_drift(wave_md: Path, wave_text: str, change_id: str | None = None) -> None:
        # Wave 1zoju (1zodx): member status drift is a WARNING for a wave that
        # is not closed or completed; reported once per run.
        if warnings is None or status_drift_exempt(wave_text):
            return
        for entry in member_status_drift(wave_text, wave_md.parent, change_id=change_id, root=root):
            if (wave_md, entry[0]) not in reported_drift:
                reported_drift.add((wave_md, entry[0]))
                warnings.append(_status_drift_warning(root, wave_md, entry))

    for path in _wave_record_docs(root, roots, include_evidence=False):
        rel = relative_to_root(root, path)
        if path.name == "README.md":
            continue
        if only is not None and path not in only:
            continue
        if skip is not None and path in skip:
            continue
        text = read_doc_text(root, path)
        if text is None:
            continue  # a refused record document (wave 200xy, 200v1)
        is_wave_record = path.name == _vocab.RECORD_FILENAME
        if conflicting_spec_labels(text, roster=is_wave_record):
            failures.append(f"{rel}: conflicting spec record fields")
        if is_wave_record:
            if conflict := competing_roster_message(text):
                failures.append(f"{rel}: {conflict}")
            status_failure = _wave_status_failure(text, rel)
            if status_failure:
                failures.append(status_failure)
            report_drift(path, text)
        elif only is not None:
            # The incremental path skips the sibling wave record unless it is
            # in scope, so an in-scope spec compares its own member.
            sibling = path.parent / _vocab.RECORD_FILENAME
            sibling_text = read_record_text(root, sibling) if os.path.lexists(sibling) else None
            if sibling_text is not None:
                report_drift(sibling, sibling_text, change_id=path.stem)
        wave_matches: list[str] = []
        watchpoints = ""

        if is_wave_record:
            failures.extend(
                f"{rel}: Context Efficiency checkpoint: {error}"
                for error in checkpoint_validation_errors(text)
            )
            source, _source_errors = parse_review_evidence_source(text)
            inline_marker = re.search(r"(?mi)^review-evidence-protocol\s*:", text) is not None
            # Change 20wqa: a closed record with only the retired inline
            # marker is history; it is not asked to migrate.
            if (source is not None or _source_errors or inline_marker) and not closed_legacy_inline_record(text, path):
                # Wave 200xy (200v1): the record text already read through the
                # member-doc rule is passed in, so the record is not reopened.
                # Wave 22upa (change 22ubf): a closed record's recorded dispositions
                # are not re-derived; they stay valid as written.
                review_evidence = validate_external_review_evidence(
                    path,
                    wave_text=text,
                    closed=wave_record_closed(text),
                )
                failures.extend(
                    f"{rel}: review evidence: {error}" for error in review_evidence.errors
                )
                if review_evidence.ok:
                    try:
                        expected_projection = render_review_evidence_projection(
                            text, review_evidence.records
                        )
                        if not wave_record_historical(text):
                            expected_projection = render_review_status_projection(
                                expected_projection,
                                review_evidence.records,
                                required_review_status_keys(
                                    root, expected_projection, review_evidence.records
                                ),
                                owned_block_only=True,
                            )
                    except ValueError as exc:
                        failures.append(f"{rel}: review evidence projection: {exc}")
                    else:
                        if expected_projection != canonicalize_finding_synthesis_markers(text):
                            failures.append(
                                f"{rel}: review evidence projection is stale; regenerate it from sibling events.jsonl"
                            )
            # Wave record checks: wave-id, required sections, Title, Objective, Watchpoints, Changes
            wave_matches = WAVE_ID_PATTERN.findall(text)
            if not wave_matches:
                failures.append(f"{rel}: missing stable `{_vocab.ID_KEY}` declaration")
            elif len(wave_matches) > 1:
                failures.append(f"{rel}: multiple `{_vocab.ID_KEY}` declarations found")
            else:
                wave_id = wave_matches[0]
                existing = seen_wave_ids.get(wave_id)
                if existing is not None:
                    failures.append(f"{rel}: duplicate `{_vocab.ID_KEY}` `{wave_id}` across wave artifacts (already declared in {existing})")
                else:
                    seen_wave_ids[wave_id] = rel
            for section in WAVE_REQUIRED_SECTIONS:
                if section not in text:
                    failures.append(f"{rel}: missing required section `{section}`")
            if not any(heading in text for heading in WAVE_WATCHPOINT_HEADINGS):
                failures.append(
                    f"{rel}: missing required section `## Watchpoints` "
                    "(legacy `## Journal Watchpoints` also accepted)"
                )
            if not _metadata_value(text, "Title"):
                failures.append(f"{rel}: wave doc must declare `Title:` metadata (displayed in the dashboard wave card)")
            if "## Objective" not in text:
                failures.append(f"{rel}: wave doc must declare `## Objective` section (displayed in the dashboard wave card)")
            sections = _extract_sections(text)
            watchpoints = next(
                (
                    sections.get(heading, "")
                    for heading in WAVE_WATCHPOINT_HEADINGS
                    if sections.get(heading, "")
                ),
                "",
            )
            if watchpoints and not _section_has_bullets(watchpoints):
                failures.append(
                    f"{rel}: the watchpoints section must include at least one bullet"
                )

        forward_wave = _wave_requires_wave_owned_change_docs(text) if is_wave_record else False
        change_records = _parse_change_records(text, rel)
        legacy_item_records = _parse_legacy_item_records(text, rel)
        work_records = change_records or legacy_item_records

        if is_wave_record:
            if forward_wave and legacy_item_records:
                failures.append(f"{rel}: ready or active wave records must use `{_vocab.MEMBER_ID_LABEL}` / `{_vocab.MEMBER_STATUS_LABEL}`, not `Item ID` / `Item Status`")
            has_roster = bool(member_roster_ranges(text.splitlines()))
            if forward_wave and not has_roster:
                failures.append(f"{rel}: ready or active wave records must include `{_vocab.MEMBER_HEADING}`")
            # Wave 1p3dk / 1p3do: a freshly-created `planned` wave has no
            # admitted changes yet. Defer the Change-ID requirement when both
            # (a) Status: planned AND (b) ## Changes section exists but is
            # empty of records. The deferral disables the moment status moves
            # past planned OR the first change is admitted — full enforcement
            # resumes.
            wave_status = (_metadata_value(text, "Status") or "").casefold().strip()
            empty_changes_planned_wave = (
                wave_status == "planned"
                and has_roster
                and not change_records
                and not legacy_item_records
            )
            if not forward_wave and not change_records and not legacy_item_records:
                if not empty_changes_planned_wave:
                    failures.append(f"{rel}: missing stable `{_vocab.MEMBER_ID_LABEL}` declaration")
            if forward_wave and not change_records:
                if not empty_changes_planned_wave:
                    failures.append(f"{rel}: missing stable `{_vocab.MEMBER_ID_LABEL}` declaration")

        if is_wave_record:
            for record in work_records:
                if record.record_id in seen_item_ids:
                    label = _vocab.MEMBER_ID_LABEL if record.anchor_type == "change" else "Item ID"
                    failures.append(f"{rel}: duplicate {label} `{record.record_id}` across wave artifacts")
                seen_item_ids.add(record.record_id)
        # Wave 1zxo0 (1zxns): an unstable id is reported by line number and
        # reason class, never by value (it may carry control characters or
        # text aimed at an agent's context).
        from lifecycle_gate_support import _change_id_reason_class

        for line_number, raw_line in enumerate(text.splitlines(), start=1):
            if not raw_line.startswith("Item ID:") or ITEM_ID_PATTERN.match(raw_line):
                continue
            reason = _change_id_reason_class(_extract_backtick_value(raw_line) if "`" in raw_line else "")
            failures.append(f"{rel}: wave artifact has unstable Item ID on line {line_number} ({reason})")
        for line_number, raw_line in [(n, line) for n, line in enumerate(text.splitlines(), start=1) if re.match(rf"^{_vocab.MEMBER_ID_LABEL_RE}:", line)]:
            if CHANGE_ID_PATTERN.match(raw_line):
                continue
            undeclared = _undeclared_change_kinds(raw_line)
            if undeclared:
                failures.extend(_undeclared_change_kind_failure(rel, cid, kind) for cid, kind in undeclared)
                continue
            reason = _change_id_reason_class(_extract_backtick_value(raw_line) if "`" in raw_line else "")
            failures.append(
                f"{rel}: wave artifact has unstable {_vocab.MEMBER_ID_LABEL} on line {line_number} ({reason})"
            )

        if work_records and all(record.status is None for record in work_records):
            status_label = _vocab.MEMBER_STATUS_LABEL if change_records else "Item Status"
            failures.append(f"{rel}: missing `{status_label}` for declared wave changes")
        change_status_suffix = allowed_values_suffix(ALLOWED_CHANGE_STATUS_TRANSITIONS)
        item_status_suffix = allowed_values_suffix(ALLOWED_ITEM_STATUS_TRANSITIONS)
        for raw_line in [line for line in text.splitlines() if re.match(rf"^{_vocab.MEMBER_STATUS_LABEL_RE}:", line)]:
            if not CHANGE_STATUS_PATTERN.match(raw_line):
                failures.append(f"{rel}: invalid `{_vocab.MEMBER_STATUS_LABEL}` declaration `{raw_line}`{change_status_suffix}")
        for raw_line in [line for line in text.splitlines() if re.match(rf"^{_vocab.PREVIOUS_STATUS_LABEL_RE}:", line)]:
            if not PREVIOUS_CHANGE_STATUS_PATTERN.match(raw_line):
                failures.append(f"{rel}: invalid `{_vocab.PREVIOUS_STATUS_LABEL}` declaration `{raw_line}`{change_status_suffix}")
        for raw_line in [line for line in text.splitlines() if line.startswith("Item Status:")]:
            if not ITEM_STATUS_PATTERN.match(raw_line):
                failures.append(f"{rel}: invalid `Item Status` declaration `{raw_line}`{item_status_suffix}")
        for raw_line in [line for line in text.splitlines() if line.startswith("Previous Item Status:")]:
            if not PREVIOUS_ITEM_STATUS_PATTERN.match(raw_line):
                failures.append(f"{rel}: invalid `Previous Item Status` declaration `{raw_line}`{item_status_suffix}")
        text_lines = text.splitlines()
        for raw_line, is_fenced in zip(text_lines, change_doc_checklist.fenced_line_flags(text_lines)):
            if is_fenced or not raw_line.startswith("Depends On:"):
                continue  # a fenced example is not a declaration (wave 1zoju, 1zogm)
            if "`" not in raw_line:
                failures.append(f"{rel}: `Depends On` must reference stable {_vocab.MEMBER_ID_LABEL}s in backticks")

        if is_wave_record and warnings is not None:
            for number, owner, line in fenced_member_dependency_lines(text):
                under = f" under `{owner}`" if owner else ""
                warnings.append(
                    f"{rel}:{number}: `Depends On:` line{under} is inside a fenced block and is not "
                    f"read as a dependency: `{line}`"
                )

        work_records_by_id = {record.record_id: record for record in work_records}
        for record in work_records:
            if record.status is None:
                status_label = _vocab.MEMBER_STATUS_LABEL if record.anchor_type == "change" else "Item Status"
                failures.append(f"{rel}: {record.anchor_type} `{record.record_id}` is missing `{status_label}`")
                continue
            if record.previous_status is not None:
                allowed_previous = (
                    ALLOWED_CHANGE_STATUS_TRANSITIONS if record.anchor_type == "change" else ALLOWED_ITEM_STATUS_TRANSITIONS
                ).get(record.previous_status, set())
                if record.status not in allowed_previous:
                    failures.append(
                        f"{rel}: {record.anchor_type} `{record.record_id}` has invalid status progression "
                        f"`{record.previous_status}` -> `{record.status}`"
                        f"{allowed_values_suffix(allowed_previous, origin=record.previous_status)}"
                    )
            for dependency in record.depends_on:
                if dependency == record.record_id:
                    failures.append(f"{rel}: {record.anchor_type} `{record.record_id}` cannot depend on itself")
                    continue
                dependency_record = work_records_by_id.get(dependency)
                if dependency_record is None:
                    dependency_label = _vocab.MEMBER_ID_LABEL if record.anchor_type == "change" else "Item ID"
                    failures.append(f"{rel}: {record.anchor_type} `{record.record_id}` depends on unknown {dependency_label} `{dependency}`")
                    continue
                progressable_statuses = PROGRESSABLE_CHANGE_STATUSES if record.anchor_type == "change" else PROGRESSABLE_ITEM_STATUSES
                # Wave 1zls7 (1zlu0): a dependency is satisfied when it is done
                # by the one predicate wave close reads; `implemented` counts
                # for change records, legacy items keep their terminal set.
                if record.status in progressable_statuses and not is_done(dependency_record.status, dependency_record.anchor_type):
                    failures.append(_unmet_dependency_message(rel, record, dependency_record))

        non_terminal_states = {
            record.status
            for record in work_records
            if record.status
            and record.status
            not in (TERMINAL_CHANGE_STATUSES if record.anchor_type == "change" else TERMINAL_ITEM_STATUSES)
        }
        if non_terminal_states and watchpoints and not _contains_any(watchpoints, WAVE_WATCHPOINT_MARKERS):
            failures.append(
                f"{rel}: the watchpoints section should capture follow-up, watchpoint, or blocking language for non-terminal changes"
                f"{allowed_values_suffix(WAVE_WATCHPOINT_MARKERS)}"
            )
        if wave_matches and _wave_requires_wave_owned_change_docs(text):
            for change_id in sorted(set(CHANGE_ID_PATTERN.findall(text))):
                expected = path.parent / f"{change_id}.md"
                # Wave 1zxo0 (1zxns): lstat before the read, so a member doc
                # that is a link or a non-regular file (a FIFO would block the
                # read) is never followed or opened. Wave 200xy (200v1): the
                # refusal is recorded in the per-run registry (one report per
                # entry, by its own path) instead of a message of its own.
                try:
                    expected_mode = os.lstat(expected).st_mode
                except OSError:
                    expected_mode = None
                change_text = None
                if expected_mode is None:
                    failures.append(
                        f"{rel}: wave-owned change `{change_id}` must exist at "
                        f"`{relative_to_root(root, expected)}` (relocate during {_vocab.shortcut('prepare-wave')} before implementation)"
                    )
                elif not stat.S_ISREG(expected_mode):
                    record_refusal(root, expected, RECORD_CAUSE_LINK)
                else:
                    change_text = read_record_text(root, expected)
                if change_text is not None:
                    change_rel = relative_to_root(root, expected)
                    failures.extend(_check_ac_priority_alignment(change_text, change_rel))
                    failures.extend(_check_checkbox_ac_syntax(change_text, change_rel))
                    failures.extend(_check_checkbox_task_syntax(change_text, change_rel))
                    failures.extend(_check_checklist_list_markers(change_text, change_rel))
                    failures.extend(_check_tilde_required_ac_has_inline_note(change_text, change_rel))
                    _route_sensor_findings("ac_asserts_repository_state",
                                           _check_ac_asserts_repository_state(change_text, change_rel),
                                           failures, warnings)
                    if not _H1_TITLE_RE.search(change_text):
                        failures.append(f"{change_rel}: {_vocab.planning_noun()} must have an H1 title (`# Title text`) — used by the dashboard")
                    for section in _CHANGE_DOC_REQUIRED_SECTIONS:
                        if section not in change_text:
                            failures.append(f"{change_rel}: {_vocab.planning_noun()} is missing required section `{section}` — used by the dashboard")
                staging = roots.plans / f"{change_id}.md"
                if staging.is_file():
                    failures.append(
                        f"{rel}: admitted change `{change_id}` must not remain under `{roots.plans_prefix}` once the wave is "
                        f"ready or active; keep the canonical copy in the wave folder only"
                    )
    return failures


def _build_wave_inventory(root: Path) -> tuple[dict[str, str], dict[str, str]]:
    wave_state, item_state = _collect_wave_state(root)
    return (
        {wave_id: record.path for wave_id, record in wave_state.items()},
        {item_id: record.path for item_id, record in item_state.items()},
    )


def check_memory_docs(root: Path, only: set[Path] | None = None, skip: set[Path] | None = None) -> list[str]:
    """Agent memory records (wave 1ro44 / 1p8gy AC-1): schema + forbidden content.

    The lint contract is the schema contract — a record failing these checks
    must never surface as an advisory. Same ``only``/``skip`` semantics as
    ``check_journal_docs`` (incremental path + oversized-file guard).
    """
    failures: list[str] = []
    memory_root = root / MEMORY_RECORD_DIR
    status_line = re.compile(r"^Status:\s+(\S+)\s*$", re.MULTILINE)
    source_event_line = re.compile(r"^Source event:\s*`([^`\r\n]+)`\s*$", re.MULTILINE)
    validation_line = re.compile(
        r"^Validation:\s*(pending|promote|retain|reject|rewrite)\s*$", re.MULTILINE
    )
    archived_line = re.compile(r"^Archived:\s*(\d{4}-\d{2}-\d{2})\s*$", re.MULTILINE)
    archive_reason_line = re.compile(r"^Archive reason:\s*(\S[^\r\n]*)$", re.MULTILINE)
    archive_path_line = re.compile(r"^Archive path:\s*`([^`\r\n]+)`\s*$", re.MULTILINE)
    legacy_pointer_root = memory_root / "pointers"
    # Wave 1zrak (1zu4y): presence under the errno rule (``os.lstat``, which
    # covers ``exists() or is_symlink()``); an uninspectable path is a blocking
    # ``docs_lint_input_unreadable`` failure, not absence.
    from .docs_constants_validators import input_lstat

    legacy_pointer_residue = (
        input_lstat(legacy_pointer_root, f"{MEMORY_RECORD_DIR}/pointers", failures) is not None
    )
    if legacy_pointer_residue:
        failures.append(
            "docs/agents/memory/pointers: legacy memory pointer residue is retired; "
            "run setup/upgrade or `Review memories` to rebuild "
            "`docs/agents/memory-archive.md` and remove the generated directory"
        )
    for path in sorted(memory_root.rglob("*.md")):
        rel = relative_to_root(root, path)
        if path.name == "README.md":
            continue
        if only is not None and path not in only:
            continue
        if skip is not None and path in skip:
            continue
        text = read_doc_text(root, path)
        if text is None:
            continue  # a refused record document (wave 200xy, 200v1)
        memory_rel = path.relative_to(memory_root)
        is_archive_body = bool(memory_rel.parts and memory_rel.parts[0] == "archive")
        is_pointer = bool(memory_rel.parts and memory_rel.parts[0] == "pointers")
        if is_pointer:
            continue
        mem_id = MEMORY_ID_PATTERN.search(text)
        if not mem_id:
            failures.append(f"{rel}: missing backticked `Memory ID:` line")
        elif mem_id.group(1) != path.stem:
            failures.append(
                f"{rel}: `Memory ID` {mem_id.group(1)!r} must match the filename stem {path.stem!r}"
            )
        kind = MEMORY_KIND_PATTERN.search(text)
        if not kind:
            failures.append(f"{rel}: missing backticked `Kind:` line")
        elif kind.group(1) not in MEMORY_KINDS:
            failures.append(
                f"{rel}: unknown memory kind {kind.group(1)!r}"
                f"{allowed_values_suffix(MEMORY_KINDS)}"
            )
        status = status_line.search(text)
        if not status:
            # Delivery-review finding: a missing Status must FAIL lint — the
            # runtime parser no longer defaults it, and a status-less record
            # must never pass the schema gate and surface as an advisory.
            failures.append(
                f"{rel}: missing `Status:` line"
                f"{allowed_values_suffix(MEMORY_STATUSES)}"
            )
        elif status.group(1) not in MEMORY_STATUSES:
            failures.append(
                f"{rel}: memory `Status` is invalid (got {status.group(1)!r})"
                f"{allowed_values_suffix(MEMORY_STATUSES)}"
            )
        elif status.group(1) == "archived":
            if not is_archive_body:
                failures.append(
                    f"{rel}: archived records must live under memory/archive"
                )
        elif (
            is_archive_body
            and status.group(1) in MEMORY_ARCHIVE_ELIGIBLE_STATUSES
        ):
            failures.append(
                f"{rel}: pending memory archive detected after the body rename; "
                "retry "
                f"`memory_reconcile(memory_id='{path.stem}', status='archived', "
                "archive_reason='<reason>')` to finish metadata and archive-register publication"
            )
        elif is_archive_body:
            failures.append(
                f"{rel}: memory/archive records require `Status: archived`"
            )
        source_event = source_event_line.search(text)
        validation = validation_line.search(text)
        if source_event and not validation:
            failures.append(
                f"{rel}: evidence-derived records with `Source event:` require "
                "`Validation: pending|promote|retain|reject|rewrite`"
            )
        if validation and not source_event:
            failures.append(f"{rel}: `Validation:` requires a backticked `Source event:`")
        if validation:
            verdict = validation.group(1)
            expected_status = {
                "pending": "candidate",
                "promote": "active",
                "retain": "candidate",
                "reject": "rejected",
                "rewrite": "superseded",
            }[verdict]
            allowed_statuses = {expected_status}
            # A promoted record can later be explicitly superseded by the
            # ordinary memory lifecycle. ``Validation: promote`` is historical
            # judgment provenance; supersession must not rewrite it into the
            # evidence-derived ``rewrite`` verdict. The required successor link
            # keeps this exception unambiguous.
            promoted_then_superseded = (
                verdict == "promote"
                and status
                and status.group(1) == "superseded"
                and MEMORY_SUPERSEDED_BY_PATTERN.search(text)
            )
            if promoted_then_superseded:
                allowed_statuses.add("superseded")
            if (
                status
                and status.group(1) != "archived"
                and status.group(1) not in allowed_statuses
            ):
                expected_label = (
                    "active` or lifecycle-superseded with `Superseded by:"
                    if verdict == "promote"
                    else expected_status
                )
                failures.append(
                    f"{rel}: `Validation: {verdict}` requires `Status: {expected_label}`"
                )
            if verdict != "pending":
                required_validation_lines = (
                    "Validated by:",
                    "Action delta:",
                    "Validation rationale:",
                    "Evidence verified:",
                    "Current target verified:",
                    "Canonical overlap:",
                )
                for required in required_validation_lines:
                    if not re.search(rf"^{re.escape(required)}\s*\S+", text, re.MULTILINE):
                        failures.append(
                            f"{rel}: finalized validation requires `{required} ...`"
                        )
        confidence = MEMORY_CONFIDENCE_PATTERN.search(text)
        if not confidence:
            failures.append(f"{rel}: missing `Confidence: <0.0-1.0>` line")
        else:
            try:
                value = float(confidence.group(1))
                if not 0.0 <= value <= 1.0:
                    raise ValueError
            except ValueError:
                failures.append(f"{rel}: `Confidence` must be a number in [0.0, 1.0]")
        # Created/Updated must be present AND a real calendar date — the
        # runtime reader validates the calendar (strptime), so lint must too
        # (delivery-review parity finding: `2020-13-40` must fail both, not
        # pass lint while the record silently never surfaces).
        import datetime as _dt
        for label, pat in (("Created", MEMORY_CREATED_PATTERN), ("Updated", MEMORY_UPDATED_PATTERN)):
            m = pat.search(text)
            if not m:
                failures.append(f"{rel}: missing `{label}: YYYY-MM-DD` line")
                continue
            try:
                _dt.date.fromisoformat(m.group(1))
            except ValueError:
                failures.append(f"{rel}: `{label}` is not a valid calendar date ({m.group(1)})")
        if status and status.group(1) == "superseded" and not MEMORY_SUPERSEDED_BY_PATTERN.search(text):
            failures.append(
                f"{rel}: a superseded record must carry a backticked `Superseded by:` memory-id "
                "(history is preserved through supersession, never deletion)"
            )
        if status and status.group(1) == "archived":
            archived = archived_line.search(text)
            reason = archive_reason_line.search(text)
            archive_path = archive_path_line.search(text)
            if not archived:
                failures.append(f"{rel}: archived records require `Archived: YYYY-MM-DD`")
            else:
                try:
                    _dt.date.fromisoformat(archived.group(1))
                except ValueError:
                    failures.append(f"{rel}: `Archived` is not a valid calendar date")
            if not reason:
                failures.append(f"{rel}: archived records require a non-empty `Archive reason:`")
            expected_archive_path = (
                f"docs/agents/memory/archive/{path.stem}.md"
            )
            if not archive_path or archive_path.group(1) != expected_archive_path:
                failures.append(
                    f"{rel}: `Archive path` must be `{expected_archive_path}`"
                )
            pointer_to = MEMORY_POINTER_TO_PATTERN.search(text)
            if pointer_to:
                failures.append(
                    f"{rel}: archived bodies must not carry `Pointer to:`; ordinary "
                    "discovery uses `docs/agents/memory-archive.md`"
                )
        sections = _extract_sections(text)
        for section in MEMORY_REQUIRED_SECTIONS:
            if section not in text:
                failures.append(f"{rel}: missing required section `{section}`")
        summary_body = sections.get("## Summary")
        if summary_body is not None and not summary_body.strip():
            failures.append(f"{rel}: `## Summary` must not be empty")
        for section in ("## Evidence", "## Targets"):
            body = sections.get(section)
            if body is not None:
                if not _section_has_bullets(body):
                    failures.append(f"{rel}: `{section}` must include at least one bullet")
                elif "`" not in body:
                    failures.append(
                        f"{rel}: `{section}` bullets must carry backticked refs "
                        "(paths, symbols, wave/change ids, or commit SHAs)"
                    )
        # Forbidden content: secrets, raw transcripts, personal facts — same
        # prohibition-line exemption as journals (a line FORBIDDING content
        # may name it).
        for raw_line in text.splitlines():
            if _line_forbids_content(raw_line):
                continue
            reasons = _memory_forbidden_match(raw_line)
            if reasons:
                # Change 249aq: name the reason, never the line, so a credential
                # is not printed into terminal or CI output.
                failures.append(
                    f"{rel}: memory record appears to capture secrets, raw transcript content, "
                    f"or personal facts (forbidden by schema; reason: {', '.join(sorted(reasons))}); "
                    "the matched line is not shown"
                )
                break
    return failures


def check_journal_docs(root: Path, only: set[Path] | None = None, skip: set[Path] | None = None) -> list[str]:
    """``only`` (wave 1p9c1): when provided, restrict to those paths for the incremental lint path;
    when None the behavior is unchanged (whole-tree). ``skip`` (wave 1p9cj): exclude these paths
    (oversized docs skipped by the file-size guard)."""
    failures: list[str] = []
    journal_root = root / "docs/agents/journals"
    for path in sorted(journal_root.rglob("*.md")):
        rel = relative_to_root(root, path)
        if path.name == "README.md":
            continue
        if only is not None and path not in only:
            continue
        if skip is not None and path in skip:
            continue
        text = read_doc_text(root, path)
        if text is None:
            continue  # a refused record document (wave 200xy, 200v1)
        sections = _extract_sections(text)
        for section in JOURNAL_REQUIRED_SECTIONS:
            if section not in text:
                failures.append(f"{rel}: missing required section `{section}`")
        # Wave 1p9bn: scan per line and EXEMPT a line that is forbidding the content — a journal's own
        # Governance/disallowed list must be able to name what it forbids ("do not include raw transcript
        # content") without tripping the disallowed-pattern check. A real pasted transcript/secret line is
        # never phrased as a prohibition, so true positives are preserved.
        for raw_line in text.splitlines():
            if _line_forbids_content(raw_line):
                continue
            if any(pattern.search(raw_line) for pattern in JOURNAL_DISALLOWED_PATTERNS):
                failures.append(
                    f"{rel}: journal appears to capture sensitive data, raw transcript content, or low-salience "
                    f"routine noise (a line that is *forbidding* such content is exempt; this line is not): {raw_line.strip()[:80]!r}"
                )
                break
        identity = sections.get("## Operating Identity")
        if identity:
            if not _section_has_bullets(identity):
                failures.append(f"{rel}: `## Operating Identity` must include at least one bullet")
            elif not _contains_any(identity, ("role", "persona", "agent", "responsib", "perspective", "job")):
                failures.append(f"{rel}: `## Operating Identity` must describe role, persona, responsibility, or perspective")
        salience = sections.get("## Salience Triggers")
        if salience:
            if not _section_has_bullets(salience):
                failures.append(f"{rel}: `## Salience Triggers` must include at least one bullet")
            elif not _contains_any(salience, JOURNAL_SALIENCE_MARKERS):
                failures.append(
                    f"{rel}: `## Salience Triggers` — every bullet must contain a salience marker word; "
                    f"accepted markers: {', '.join(JOURNAL_SALIENCE_MARKERS)}"
                )
        recent = sections.get("## Active Signals")
        if recent and not _section_has_bullets(recent):
            failures.append(f"{rel}: `## Active Signals` must include at least one bullet or an explicit none/deferred note")
        distillation = sections.get("## Distillation")
        if distillation and not _section_has_bullets(distillation):
            failures.append(f"{rel}: `## Distillation` must include at least one bullet")
        promotion = sections.get("## Promotion Evidence")
        if promotion:
            if not _section_has_bullets(promotion):
                failures.append(f"{rel}: `## Promotion Evidence` must include at least one bullet")
            elif "`" not in promotion:
                failures.append(f"{rel}: `## Promotion Evidence` should reference a stable artifact or identifier in backticks")
        retirement = sections.get("## Retirement And Supersession")
        if retirement:
            if not _section_has_bullets(retirement):
                failures.append(f"{rel}: `## Retirement And Supersession` must include at least one bullet")
            elif not _contains_any(retirement, ("retire", "supersed", "stale", "replace", "invalid", "none")):
                failures.append(
                    f"{rel}: `## Retirement And Supersession` must describe retirement, supersession, invalidation, or explicit none"
                )
        governance = sections.get("## Governance")
        if governance:
            if not _section_has_bullets(governance):
                failures.append(f"{rel}: `## Governance` must include at least one bullet")
            elif not _contains_any(governance, JOURNAL_GOVERNANCE_MARKERS):
                failures.append(
                    f"{rel}: `## Governance` must define allowed/disallowed memory, review, deletion, retirement, or sensitivity rules"
                )
        follow_up = sections.get("## Follow-up Signals")
        if follow_up:
            if not _section_has_bullets(follow_up):
                failures.append(f"{rel}: `## Follow-up Signals` must include at least one bullet")
            elif not _contains_any(follow_up, JOURNAL_SIGNAL_MARKERS):
                failures.append(f"{rel}: `## Follow-up Signals` must mention a watchpoint, review, escalation, or follow-up signal")
        wave_refs = WAVE_REFERENCE_PATTERN.findall(text)
    return failures


def check_persona_docs(root: Path, only: set[Path] | None = None, skip: set[Path] | None = None) -> list[str]:
    """``only`` (wave 1p9c1): when provided, restrict to those paths for the incremental lint path;
    when None the behavior is unchanged (whole-tree). ``skip`` (wave 1p9cj): exclude these paths
    (oversized docs skipped by the file-size guard)."""
    failures: list[str] = []
    persona_root = root / "docs/agents/personas"
    for path in sorted(persona_root.rglob("*.md")):
        rel = relative_to_root(root, path)
        if path.name == "README.md":
            continue
        if only is not None and path not in only:
            continue
        if skip is not None and path in skip:
            continue
        text = read_doc_text(root, path)
        if text is None:
            continue  # a refused record document (wave 200xy, 200v1)
        sections = _extract_sections(text)
        for section in PERSONA_REQUIRED_SECTIONS:
            if section not in text:
                failures.append(f"{rel}: missing required section `{section}`")
        if "## Scope" in text:
            failures.append(f"{rel}: persona docs must not contain `## Scope` (plan/{_vocab.planning_noun()} concept — use `## Who` and `## Goals` for evidence)")
        for section in (
            "## Who",
            "## Goals",
            "## Workflows",
            "## Failure modes",
            "## Invocation signals",
            "## Operating identity",
            "## Salience triggers",
            "## Associated journal",
        ):
            section_text = sections.get(section)
            if section_text and not _section_has_bullets(section_text):
                failures.append(f"{rel}: `{section}` must include at least one bullet")
        identity_text = sections.get("## Operating identity", "")
        if identity_text and not _contains_any(identity_text, ("persona", "perspective", "role", "evaluate", "protect")):
            failures.append(f"{rel}: `## Operating identity` must describe the persona perspective or role")
        salience_text = sections.get("## Salience triggers", "")
        if salience_text and not _contains_any(salience_text, JOURNAL_SALIENCE_MARKERS):
            failures.append(
                f"{rel}: `## Salience triggers` — every bullet must contain a salience marker word; "
                f"accepted markers: {', '.join(JOURNAL_SALIENCE_MARKERS)}"
            )
        # Wave 1t9w9: journals are retired in favor of the memory system, so a
        # persona doc no longer REQUIRES a journal reference. Any reference it
        # still carries must resolve (link integrity for not-yet-migrated docs).
        journal_paths = JOURNAL_PATH_PATTERN.findall(text)
        for journal_path in journal_paths:
            if not (root / journal_path).exists():
                failures.append(f"{rel}: persona doc references missing journal `{journal_path}`")
        if _contains_any(text, FACTOR_REVIEW_MARKERS):
            invocation_text = sections.get("## Invocation signals", "")
            workflows_text = sections.get("## Workflows", "")
            if not _contains_any(invocation_text + "\n" + workflows_text, FACTOR_REVIEW_MARKERS):
                failures.append(f"{rel}: factor-review expectations must be captured in `## Invocation signals` or `## Workflows`")
    return failures


def _check_doc_references(
    *,
    root: Path,
    doc_root: Path,
    missing_wave_message: str,
    missing_item_message: str,
    missing_change_message: str,
) -> list[str]:
    failures: list[str] = []
    wave_inventory, record_inventory = _build_wave_inventory(root)
    for path in sorted(doc_root.rglob("*.md")):
        if path.name == "README.md":
            continue
        rel = relative_to_root(root, path)
        text = read_doc_text(root, path)
        if text is None:
            continue  # a refused record document (wave 200xy, 200v1)
        for wave_id in WAVE_REFERENCE_PATTERN.findall(text):
            if wave_id not in wave_inventory:
                failures.append(missing_wave_message.format(rel=rel, wave_id=wave_id))
        for item_id in ITEM_REFERENCE_PATTERN.findall(text):
            if item_id not in record_inventory:
                failures.append(missing_item_message.format(rel=rel, item_id=item_id))
        for change_id in CHANGE_REFERENCE_PATTERN.findall(text):
            if change_id not in record_inventory:
                failures.append(missing_change_message.format(rel=rel, change_id=change_id))
    return failures


def check_cross_artifact_consistency(root: Path) -> list[str]:
    failures: list[str] = []

    workflow_path = root / "docs/workflow-config.json"
    manifest_path = root / "docs/prompts/prompt-surface-manifest.json"
    workflow_data, workflow_error = load_json(workflow_path) if workflow_path.exists() else (None, None)
    manifest_data, manifest_error = load_json(manifest_path) if manifest_path.exists() else (None, None)
    if workflow_error is None and manifest_error is None and workflow_data and manifest_data:
        prompt_generation = workflow_data.get("prompt_generation")
        workflow_source = prompt_generation.get("seed_framework_source") if isinstance(prompt_generation, dict) else None
        manifest_source = manifest_data.get("seed_framework_source")
        if workflow_source and manifest_source and workflow_source != manifest_source:
            failures.append(
                "docs/workflow-config.json: `prompt_generation.seed_framework_source` does not match "
                "docs/prompts/prompt-surface-manifest.json `seed_framework_source`"
            )
        generated_artifacts = manifest_data.get("generated_artifacts")
        roots = resolve_record_roots(root)
        if isinstance(generated_artifacts, list) and roots is not None:
            # Wave 1y0gz: the waves-root entry is checked against the RESOLVED
            # root (`<waves_root>/`), never the default literal.
            for required in (*MANIFEST_REQUIRED_GENERATED_ARTIFACTS, roots.waves_prefix):
                if required not in generated_artifacts:
                    failures.append(
                        f"docs/prompts/prompt-surface-manifest.json: `generated_artifacts` is missing `{required}`"
                    )
        public_prompt_surface = manifest_data.get("public_prompt_surface")
        if isinstance(public_prompt_surface, list):
            seen_shortcuts: set[str] = set()
            for entry in public_prompt_surface:
                if not isinstance(entry, dict):
                    failures.append(
                        "docs/prompts/prompt-surface-manifest.json: `public_prompt_surface` entries must be objects"
                    )
                    continue
                doc = entry.get("doc")
                shortcut = entry.get("shortcut")
                if not doc or not isinstance(doc, str):
                    failures.append(
                        "docs/prompts/prompt-surface-manifest.json: `public_prompt_surface` entries must include `doc`"
                    )
                elif not (root / doc).exists():
                    failures.append(
                        f"docs/prompts/prompt-surface-manifest.json: registered prompt doc `{doc}` does not exist"
                    )
                if not shortcut or not isinstance(shortcut, str):
                    failures.append(
                        "docs/prompts/prompt-surface-manifest.json: `public_prompt_surface` entries must include `shortcut`"
                    )
                elif shortcut in seen_shortcuts:
                    failures.append(
                        f"docs/prompts/prompt-surface-manifest.json: duplicate public shortcut `{shortcut}`"
                    )
                else:
                    seen_shortcuts.add(shortcut)

    # Wave 1t9w9: the "active wave must be referenced by a journal" requirement
    # is retired with the journal system — in-flight capture lives in Progress
    # Logs and memory candidates. Remaining journal files (historical) keep
    # their reference-integrity checks below.
    failures.extend(
        _check_doc_references(
            root=root,
            doc_root=root / "docs/agents/journals",
            missing_wave_message="{rel}: journal doc references unknown `" + _vocab.ID_KEY + "` `{wave_id}`",
            missing_item_message="{rel}: journal doc references unknown Item ID `{item_id}`",
            missing_change_message="{rel}: journal doc references unknown " + _vocab.MEMBER_ID_LABEL + " `{change_id}`",
        )
    )
    failures.extend(
        _check_doc_references(
            root=root,
            doc_root=root / "docs/agents/personas",
            missing_wave_message="{rel}: persona doc references unknown `" + _vocab.ID_KEY + "` `{wave_id}`",
            missing_item_message="{rel}: persona doc references unknown Item ID `{item_id}`",
            missing_change_message="{rel}: persona doc references unknown " + _vocab.MEMBER_ID_LABEL + " `{change_id}`",
        )
    )
    return failures


def check_migration_edges(root: Path, *, skip=frozenset()) -> list[str]:
    warnings: list[str] = []
    roots = resolve_record_roots(root)
    if roots is None:
        return warnings  # invalid record layout: reported as an error by check_workflow_config
    audit_roots = [
        root / "docs/prompts",
        roots.waves,
        root / "docs/agents/journals",
        root / "docs/agents/personas",
    ]
    for doc_root in audit_roots:
        if not doc_root.exists():
            continue
        for path in sorted(doc_root.rglob("*.md")):
            if path in skip or _is_archived_legacy_wave_doc(root, path):
                continue
            text = read_doc_text(root, path)
            if text is None:
                continue  # a refused record document (wave 200xy, 200v1)
            rel = relative_to_root(root, path)
            for marker in (*LEGACY_MARKERS, *HYBRID_LEGACY_MARKERS):
                if marker in text:
                    warnings.append(
                        f"migration-edge drift detected; stale legacy marker remains in {rel}: {marker}"
                    )

    for wrapper_name in ("docs-lint", "docs-gardener"):
        wrapper_path = root / wrapper_name
        if not wrapper_path.exists() or not wrapper_path.is_file():
            continue
        wrapper_text = read_text(wrapper_path)
        if "agent-workflows/legacy-framework/scripts/" in wrapper_text:
            warnings.append(
                f"migration-edge drift detected; stale wrapper target remains in {wrapper_name}: agent-workflows/legacy-framework/scripts/"
            )

    return warnings


def check_prepare_council_verdict(root: Path) -> tuple[list[str], list[str]]:
    """Check that active/implementing waves have a prepare-council verdict in ## Review Checkpoints.

    Backwards-compatibility rule:
    - ``implementing`` waves: hard error (wf_implement_wave sets this status after this feature landed).
    - ``active`` waves: warning only (may predate this feature).
    """
    errors: list[str] = []
    warnings: list[str] = []
    roots = resolve_record_roots(root, errors)
    if roots is None:
        return errors, warnings  # invalid record layout: fail closed
    wave_root = roots.waves
    if not wave_root.exists():
        return errors, warnings

    for path in _wave_record_files(root, roots):
        text = read_doc_text(root, path)
        if text is None:
            continue  # a refused record document (wave 200xy, 200v1)
        if not re.search(rf"(?m)^{_vocab.ID_KEY_RE}:", text):
            continue
        status = (_metadata_value(text, "Status") or "").casefold().strip()
        if status not in OPEN_CONTAINER_STATUSES:
            continue
        # Declared waves use their typed events.jsonl readiness approval as
        # authority. Resolve that declaration through the canonical parser so
        # a narrative mention (or malformed declaration) cannot exempt a
        # legacy wave from its prose gate.
        source, source_errors = parse_review_evidence_source(text)
        if source == "events.jsonl" and not source_errors:
            continue
        sections = _extract_sections(text)
        checkpoints = sections.get("## Review Checkpoints", "")
        if "prepare-council" in checkpoints.casefold():
            continue
        rel = relative_to_root(root, path)
        msg = f"{rel}: wave status is `{status}` but no `prepare-council` verdict found in `## Review Checkpoints`; run the prepare-phase {_vocab.COUNCIL_DISPLAY_NAME} review before implementation"
        if status == "implementing":
            errors.append(msg)
        else:
            warnings.append(msg)
    return errors, warnings


# Structured prepare-council verdict line, mirroring the wf_prepare_wave parser in server_impl.py.
# Only PASS / PASS WITH NOTES / BLOCKED verdict lines carry a machine-checkable roster; freeform
# corrective or narrative checkpoint bullets that merely mention "prepare-council" are not rosters.
_PREPARE_COUNCIL_VERDICT_LINE_RE = re.compile(
    r"^\s*-\s*\*\*Prepare-phase Wave Council \[prepare-council\] — (?P<date>[^:]+): "
    r"(?P<verdict>PASS(?: WITH NOTES)?|BLOCKED)\*\*(?:\s*\((?P<meta>.*)\))?\s*$",
    re.IGNORECASE,
)

# Seats that legitimately appear in a roster without a dedicated evidence bullet:
# the council chair is the moderator (synthesis is the verdict line itself; ``council-chair``
# and its earlier name ``wave-council``, wave 200ey) and red-team is the adversarial primer,
# whose output is conventionally folded into `strongest-challenge`.
PREPARE_COUNCIL_ROSTER_TOLERANCE = frozenset({"red-team", "council-chair", "wave-council"})

# A roster claim is a hyphenated role token (architecture-reviewer, qa-reviewer, reality-checker,
# docs-contract-reviewer, ...). Requiring the hyphen is the fail-safe filter: prose fragments,
# stray annotation words, and placeholder text never look like role tokens.
_PREPARE_COUNCIL_ROLE_TOKEN_RE = re.compile(r"^[a-z][a-z0-9]*(?:-[a-z0-9]+)+$")


def _prepare_council_roster_tokens(meta_text: str) -> list[str]:
    """Extract claimed non-tolerance seat tokens from a verdict line's meta fields.

    Reads the ``seats:`` and ``rotating-seat:`` fields, splits on commas, and keeps only
    plausible role tokens. Parts containing ``<`` / ``>`` are template placeholder text,
    not seat claims; non-hyphenated parts (``none``, annotation fragments) are skipped.
    """
    meta: dict[str, str] = {}
    for raw_part in re.split(r";\s*", meta_text or ""):
        key, sep, value = raw_part.partition(":")
        if sep:
            meta[key.strip().casefold()] = value.strip()
    tokens: list[str] = []
    for field_name in ("seats", "rotating-seat"):
        for part in (meta.get(field_name) or "").split(","):
            candidate = part.strip().casefold()
            if "<" in candidate or ">" in candidate:
                continue
            if not _PREPARE_COUNCIL_ROLE_TOKEN_RE.match(candidate):
                continue
            if candidate in PREPARE_COUNCIL_ROSTER_TOLERANCE:
                continue
            if candidate not in tokens:
                tokens.append(candidate)
    return tokens


def _prepare_council_seat_evidenced(seat: str, corpus: str) -> bool:
    """True when the seat has a literal corroboration in the (casefolded) evidence corpus.

    Matches the literal role token (``architecture-reviewer``) or the seat's lane stem followed
    by the word ``seat`` (``architecture seat``) — the two surface forms wave records actually
    use when a seat records findings in checkpoint prose. Anything looser (e.g. the bare stem)
    would re-open the vacuity this check exists to close.
    """
    if seat in corpus:
        return True
    stem = seat.rsplit("-", 1)[0]
    return bool(stem) and f"{stem} seat" in corpus


def check_prepare_council_roster_evidence(root: Path) -> tuple[list[str], list[str]]:
    """Check that every seat named in a prepare-council verdict roster has recorded evidence.

    The failure mode this closes: a structurally valid ``prepare-council: PASS`` line whose
    ``seats:`` roster was pasted from the verdict template while the recorded evidence names
    different (or no) reviewers — a thin readiness review that sails through the existence-only
    check above.

    Matching rule (pinned; deliberately non-vacuous):

    - Roster = tokens parsed from the verdict line's ``seats:`` and ``rotating-seat:`` fields,
      excluding the tolerance set ``{red-team, council-chair, wave-council}`` (moderator synthesis and the
      adversarial primer legitimately have no dedicated evidence bullet).
    - Evidence corpus = ``## Prepare Review Evidence`` + ``## Review Evidence`` +
      ``## Review Checkpoints``, with EVERY structured verdict line removed — not just the
      matched line's own text. A seat named only inside a verdict-line roster does not
      self-certify, and two pasted thin PASS lines must not mutually certify each other's
      rosters (the review-fix hardening: excluding only the matched line let a second,
      near-identical verdict line corroborate the first). The ``## Participants`` table and
      ``## Changes`` region are outside the corpus by construction — a Participants Role entry
      is a responsibility assignment, not review evidence.
    - A seat is corroborated by its literal role token or its ``<stem> seat`` prose form
      appearing anywhere in the corpus (see ``_prepare_council_seat_evidenced``).

    Scope and severity (fail-safe by design):

    - Only ``active`` / ``implementing`` waves are checked — the roster claim becomes
      load-bearing when the wave opens for implementation, while readied-``planned`` records
      are still being amended by prepare passes; closed records are preserved history.
    - Findings are warnings, not errors: this is a consistency backstop through the standard
      lint channel, not a hard structural gate. It can only catch unnamed/unevidenced seats;
      it cannot judge whether a recorded review was actually code-grounded.

    Recorded limitation (bounded by design, per the introducing change's Decision Log): any
    prose mention of a seat token in a non-verdict evidence/checkpoint line corroborates —
    including negative or planning sentences ("security-reviewer will review later",
    "architecture-reviewer was not run"). The check closes the unnamed/unevidenced-seat
    hole; it does not (and cannot) judge whether the mention constitutes real evidence.
    """
    errors: list[str] = []
    warnings: list[str] = []
    roots = resolve_record_roots(root, errors)
    if roots is None:
        return errors, warnings  # invalid record layout: fail closed
    wave_root = roots.waves
    if not wave_root.exists():
        return errors, warnings

    for path in _wave_record_files(root, roots):
        text = read_doc_text(root, path)
        if text is None:
            continue  # a refused record document (wave 200xy, 200v1)
        if not re.search(rf"(?m)^{_vocab.ID_KEY_RE}:", text):
            continue
        status = (_metadata_value(text, "Status") or "").casefold().strip()
        if status not in OPEN_CONTAINER_STATUSES:
            continue
        sections = _extract_sections(text)
        corpus_sections = (
            sections.get("## Prepare Review Evidence", ""),
            sections.get("## Review Evidence", ""),
            sections.get("## Review Checkpoints", ""),
        )
        # Review-fix hardening: exclude ALL structured verdict lines from the
        # corpus, not just the matched line's own text — otherwise two pasted
        # near-identical thin PASS lines mutually certify each other's rosters
        # (each line's seat tokens "corroborate" the other's claim).
        corpus = "\n".join(
            "\n".join(
                line
                for line in section.splitlines()
                if not _PREPARE_COUNCIL_VERDICT_LINE_RE.match(line.strip())
            )
            for section in corpus_sections
        ).casefold()
        checkpoints = sections.get("## Review Checkpoints", "")
        for raw_line in checkpoints.splitlines():
            match = _PREPARE_COUNCIL_VERDICT_LINE_RE.match(raw_line.strip())
            if not match:
                continue
            roster = _prepare_council_roster_tokens(match.group("meta") or "")
            if not roster:
                continue
            missing = [seat for seat in roster if not _prepare_council_seat_evidenced(seat, corpus)]
            if missing:
                rel = relative_to_root(root, path)
                warnings.append(
                    f"{rel}: prepare-council verdict roster names seat(s) with no recorded evidence "
                    f"in the wave record: {', '.join(missing)}. Each seat listed in `seats:` / "
                    "`rotating-seat:` must record findings (or an explicit no-findings note) in "
                    "`## Prepare Review Evidence`, `## Review Evidence`, or a `## Review Checkpoints` "
                    "entry other than the verdict line itself; record the seats actually run, not the "
                    "template roster"
                )
    return errors, warnings


def _is_archived_legacy_wave_doc(root: Path, path: Path) -> bool:
    roots = resolve_record_roots(root)
    if roots is None:
        return False
    try:
        relative_parts = path.relative_to(roots.waves).parts
    except ValueError:
        return False
    if len(relative_parts) < 2:
        return False
    wave_folder = relative_parts[0]
    if not wave_folder.startswith("00000 "):
        return False
    return path.name != _vocab.RECORD_FILENAME
