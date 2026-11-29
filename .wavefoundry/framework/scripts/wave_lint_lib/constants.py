from __future__ import annotations

import re

from change_doc_checklist import HISTORICAL_CONTAINER_STATUSES

# Wave 1z8mm: record markers are vocabulary, owned by vocabulary_profile.
import vocabulary_profile as _vocab

METADATA_PATTERNS = {
    "Owner": re.compile(r"^Owner:\s+.+$", re.MULTILINE),
    "Status": re.compile(r"^Status:\s+.+$", re.MULTILINE),
    "Last verified": re.compile(r"^Last verified:\s+\d{4}-\d{2}-\d{2}$", re.MULTILINE),
}

# Verification stamp (wave 1ro44 / 1ro43): OPTIONAL, validated only when
# present. Records the commit a doc was deliberately reviewed against —
# written by an agentic verification pass or the operator, never by
# docs_gardener (whose only edit is the `Last verified:` date substitution).
# The value must be 7-40 hex chars; write real hex (e.g. `abc1234`), never an
# angle-bracket placeholder. Drift computation anchors to this stamp's commit.
VERIFICATION_STAMP_LINE = re.compile(r"^Verified against:.*$", re.MULTILINE)
VERIFICATION_STAMP_VALID = re.compile(r"^Verified against:\s*[0-9a-fA-F]{7,40}\s*$")

# Wave 1zyb4 (1zxnw): the lifecycle prompts at the vocabulary profile's names.
PROMPT_SURFACE_FILES = (
    "docs/prompts/index.md",
    _vocab.prompt_doc("plan-change"),
    _vocab.prompt_doc("implement-change"),
    _vocab.prompt_doc("close-change"),
    "docs/prompts/agent-routing-concurrency.prompt.md",
)

PROMPT_SURFACE_ALIASES: tuple[tuple[str, str], ...] = ()

# Wave 1y0gz: entries that live under a fork-editable record root are NOT baked in here. The
# waves-root-relative required docs are listed in WAVES_ROOT_REQUIRED_DOCS and joined to the
# resolved root (`record_paths.load_record_roots`) at check time, so `docs/waves/README.md` stays
# byte-identical for the shipped layout and follows `record_paths.WAVES_ROOT` otherwise.
ADDITIONAL_REQUIRED_DOCS = (
    "docs/README.md",
    "docs/agents/session-handoff.md",
    "docs/workflow-config.json",
    "docs/prompts/prompt-surface-manifest.json",
    "docs/references/project-context-memory.md",
    "docs/references/project-overview.md",
    "docs/agents/personas/README.md",
)

# Required docs relative to the resolved WAVES root (wave 1y0gz).
WAVES_ROOT_REQUIRED_DOCS = ("README.md",)

# Wave 1y0gz: the waves root itself is required too, but it is resolved from the `record_paths` constants by
# `check_wave_roots(root)` rather than baked in as a literal here.
WAVE_REQUIRED_PATHS = (
    "docs/prompts/prompt-surface-manifest.json",
    "docs/agents/personas",
)

# Wave 1p5b4: the canonical-names rename manifest was retired (the config-key renames
# `wave_execution`→`wave_implement` and `wave_council_policy`→`wave_review` converge on
# upgrade via the one-shot migration in `upgrade_extensions`). docs-lint now requires the
# CANONICAL keys only — a project still on a legacy spelling is rewritten to canonical by
# the upgrade migration before the docs gate runs, so no alias acceptance is needed here.
# (History: 1p337/1p3dk introduced alias tuples; 1p3iv derived them from the manifest.)
WORKFLOW_REQUIRED_KEYS = (
    "wave_implement",
    "wave_review",
    "agent_memory",
    "project_persona_generation",
    "prompt_generation",
    "factor_review_policy",
    "persona_review_policy",
)

MANIFEST_REQUIRED_KEYS = (
    "schema_version",
    "seed_framework_source",
    "framework_revision",
)

# Wave 1p9cj: docs-lint file-size guard. A markdown doc larger than this cap has its content validators
# skipped with a loud non-blocking WARNING (docs-lint is a correctness gate — never a silent skip). Matches
# the secrets `MAX_FILE_BYTES` / indexing file cap (5 MB); overridable via docs/workflow-config.json
# `docs_lint.max_file_bytes`. Protects the regex/section passes + the read cache from a pathological doc.
DOCS_LINT_MAX_FILE_BYTES_DEFAULT = 5 * 1024 * 1024

# Wave 1p5b4: the retired-role-slug warning (driven by the canonical-names manifest) was
# removed along with the manifest. Role renames `council-moderator`→`wave-council` and
# `code-insight-agent`→`guru` were courtesy `removed_in: null` warnings only; active docs
# already use the canonical slugs, so docs-lint no longer scans for the legacy ones.

# Wave 1y0gz: the waves-root entry (`<waves_root>/`) is appended at check time
# from the resolved record layout, so a relocated repository's manifest is
# checked against its real root rather than the default literal.
MANIFEST_REQUIRED_GENERATED_ARTIFACTS = (
    "docs/prompts/prompt-surface-manifest.json",
    "docs/agents/session-handoff.md",
    "docs/agents/personas/",
)

INDEX_REQUIRED_REFERENCES = (
    "docs/prompts/prompt-surface-manifest.json",
    "docs/agents/session-handoff.md",
)

WAVE_REQUIRED_SECTIONS = (
    _vocab.SUMMARY_HEADING,
)
# Wave 1t9w9: new scaffolds carry `## Watchpoints`; existing waves keep the
# legacy `## Journal Watchpoints` heading forever. Either satisfies the
# watchpoints requirement.
WAVE_WATCHPOINT_HEADINGS = (
    "## Watchpoints",
    "## Journal Watchpoints",
)

JOURNAL_REQUIRED_SECTIONS = (
    "## Operating Identity",
    "## Salience Triggers",
    "## Active Signals",
    "## Distillation",
    "## Promotion Evidence",
    "## Retirement And Supersession",
    "## Governance",
)

# Wave 1t9w9: `## Associated journal` dropped from the REQUIRED set with the
# journal retirement; persona docs that still carry the section keep working
# (its referenced paths must resolve) until their content migrates.
PERSONA_REQUIRED_SECTIONS = (
    "## Who",
    "## Goals",
    "## Workflows",
    "## Failure modes",
    "## Invocation signals",
    "## Operating identity",
    "## Salience triggers",
)

# Root wrapper names that must not exist at the repository root.
# RETIRED: no replacement — these legacy launcher *executables* have been removed
# entirely. This denylist is a persistent lint guard (a tombstone) whose job is to
# keep the old root-level launcher scripts from creeping back in; it is NOT a
# prompt-surface artifact and must not be "retired" itself.
#
# Do not confuse `package-wave-framework` here (a forbidden root-wrapper file) with
# the documented legacy *phrase alias* "Package wave framework" → "Package
# Wavefoundry" in docs/prompts/index.md / package-wavefoundry.prompt.md / AGENTS.md.
# Same spelling, unrelated concerns: the phrase alias is an intentional backward-compat
# routing entry; this tuple guards against a stale launcher file at the repo root.
FORBIDDEN_ROOT_WRAPPERS_RETIRED = (
    "package-wave-framework",
    "install-wave-framework",
    "upgrade-wave-framework",
)
# RELOCATED: these belong under .wavefoundry/bin/ instead.
FORBIDDEN_ROOT_WRAPPERS_RELOCATED = (
    "docs-lint",
    "docs-gardener",
)
FORBIDDEN_ROOT_WRAPPERS = FORBIDDEN_ROOT_WRAPPERS_RETIRED + FORBIDDEN_ROOT_WRAPPERS_RELOCATED

LEGACY_MARKERS = ("spec-change-lifecycle",)
# All repositories should be Wavefoundry-first. We still flag non-wave legacy markers during
# migration edges, but the framework does not treat the legacy pack path as a supported surface.
HYBRID_LEGACY_MARKERS = ()
FACTOR_REVIEW_MARKERS = ("factor review", "factor-review")
# Wave 24i2t (24fw1): leading text of the consolidated "no factor reviews switched on" docs-lint
# warning. wf_audit_install matches it to carry the warning as pending while the install's
# seed-050 row (which fills `applicable_factors` from the profile) is still to run.
FACTOR_REVIEWS_OFF_WARNING_PREFIX = "docs/workflow-config.json: no factor reviews are switched on"
JOURNAL_SIGNAL_MARKERS = ("watchpoint", "follow-up", "escalat", "review")
JOURNAL_SALIENCE_MARKERS = (
    "critical",
    "high",
    "medium",
    "low",
    "operator",
    "compaction",
    "restart",
    "regression",
    "security",
    "release",
    "trust",
)
JOURNAL_GOVERNANCE_MARKERS = (
    "allowed",
    "disallowed",
    "sensitive",
    "secret",
    "credential",
    "review",
    "retire",
    "delete",
    "supersed",
)
JOURNAL_DISALLOWED_PATTERNS = (
    re.compile(r"\b(password|passwd|api[_-]?key|secret|token)\s*[:=]", re.IGNORECASE),
    re.compile(r"\b(raw|full)\s+(chat\s+)?transcript\b", re.IGNORECASE),
    re.compile(r"\bcopy\s+every\s+(message|command|observation|output)\b", re.IGNORECASE),
    re.compile(r"\broutine\s+(success|progress)\s+(update|log|entry)\b", re.IGNORECASE),
)

# --- Agent memory records (wave 1ro44 / 1p8gy) ---
# Typed, evidence-backed memory records under docs/agents/memory/. The lint
# contract IS the schema contract: records are repo-visible markdown, and a
# record that fails these checks must never surface as an advisory.
MEMORY_RECORD_DIR = "docs/agents/memory"
MEMORY_KINDS = (
    "failed_attempt",
    "successful_pattern",
    "review_finding",
    "operator_preference",
    "environment_gotcha",
    "fragile_file",
    "decision",
    "dependency_gotcha",
)
MEMORY_STATUSES = (
    "candidate", "active", "stale", "superseded", "rejected", "archived",
)
# Mirror memory_records.ARCHIVE_ELIGIBLE_STATUSES. A body with one of these
# statuses under memory/archive is the rename-first transaction's recoverable
# pending state, not an arbitrary schema violation.
MEMORY_ARCHIVE_ELIGIBLE_STATUSES = ("stale", "superseded", "rejected")
# Two-form memory-id union (wave 1t9w7), mirroring memory_records.py: new
# mints carry `<lifecycleId>-mem <slug>`; legacy bare-slug ids stay valid
# because field stores reference them.
_MEMORY_ID_BODY = (
    r"(?:[0-9a-z]{5,6}-mem [a-z0-9][a-z0-9-]{0,63}|[a-z0-9][a-z0-9-]{0,63})"
)
MEMORY_ID_PATTERN = re.compile(
    rf"^Memory ID:\s*`({_MEMORY_ID_BODY})`\s*$", re.MULTILINE
)
MEMORY_KIND_PATTERN = re.compile(r"^Kind:\s*`([a-z_]+)`\s*$", re.MULTILINE)
MEMORY_CONFIDENCE_PATTERN = re.compile(r"^Confidence:\s*(\S+)\s*$", re.MULTILINE)
MEMORY_CREATED_PATTERN = re.compile(r"^Created:\s*(\d{4}-\d{2}-\d{2})\s*$", re.MULTILINE)
MEMORY_UPDATED_PATTERN = re.compile(r"^Updated:\s*(\d{4}-\d{2}-\d{2})\s*$", re.MULTILINE)
MEMORY_SUPERSEDED_BY_PATTERN = re.compile(
    rf"^Superseded by:\s*`({_MEMORY_ID_BODY})`\s*$", re.MULTILINE
)
MEMORY_POINTER_TO_PATTERN = re.compile(
    rf"^Pointer to:\s*`({_MEMORY_ID_BODY})`\s*$", re.MULTILINE
)
MEMORY_REQUIRED_SECTIONS = ("## Summary", "## Evidence", "## Targets")
# Memory records reuse the journal forbidden-content posture (secrets, raw
# transcripts, routine noise) plus personal-fact phrasing — memory is scoped
# to software-delivery behavior, never to people.
MEMORY_PERSONAL_FACT_PATTERNS = (
    re.compile(r"\b(the\s+)?(user|operator)('s)?\s+(personal|private|home|family|health)\b", re.IGNORECASE),
)
# Change 249aq: credential values that carry no keyword. Each shape is a
# prefix plus a length floor, so prose that names the prefix does not match.
MEMORY_CREDENTIAL_PATTERNS = (
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{60,}\b"),
    re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}"),
    re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"),
    re.compile(r"\bsk-ant-[A-Za-z0-9_-]{20,}"),
    re.compile(r"\bsk-proj-[A-Za-z0-9_-]{20,}"),
    re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b"),
    re.compile(r"\bglpat-[A-Za-z0-9_-]{20,}"),
    re.compile(r"\bnpm_[A-Za-z0-9]{36}\b"),
    re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/-]{20,}=*"),
)
# Change 249aq: chat-template and harness control tokens. A record that only
# documents one of these is refused too; such a lesson names the token in words.
MEMORY_CONTROL_TOKEN_PATTERNS = (
    re.compile(r"<\|[A-Za-z0-9_]{1,32}\|>"),
    re.compile(r"\[/?INST\]"),
    re.compile(r"<</?SYS>>"),
    re.compile(r"<(?:start|end)_of_turn>"),
    re.compile(r"</?system-reminder>"),
    re.compile(
        # Change 24885: the namespace prefix and tag names match in any case,
        # in an inline group so the other patterns keep their case rules.
        r"</?(?i:(?:[a-z][a-z0-9_-]*:)?"
        # Only the tag opening is matched, which is linear and catches any
        # attribute length or content.
        r"(?:function_calls|invoke|tool_call|tool_use|tool_result|parameter))\b"
    ),
    re.compile(r"^(?:Human|Assistant|System):\s"),
)
# Reason code -> pattern group. The keyword-assignment pattern is the
# journal's first pattern; the remaining journal and personal-fact patterns
# keep their shared reason.
MEMORY_CONTENT_REASON_PATTERNS = (
    ("secret", (JOURNAL_DISALLOWED_PATTERNS[0],) + MEMORY_CREDENTIAL_PATTERNS),
    ("model_control_token", MEMORY_CONTROL_TOKEN_PATTERNS),
    ("transcript_or_personal", JOURNAL_DISALLOWED_PATTERNS[1:] + MEMORY_PERSONAL_FACT_PATTERNS),
)
MEMORY_DISALLOWED_PATTERNS = tuple(
    pattern for _reason, group in MEMORY_CONTENT_REASON_PATTERNS for pattern in group
)


def memory_line_reasons(line: str, exempt_end: "int | None" = None) -> set[str]:
    """Reason codes whose memory content patterns match ``line``.

    A match whose end offset equals ``exempt_end`` is skipped; the record lint
    passes the end of a recognized decision-log source event, handlers pass
    ``None``. Returns codes only, never the matched text.
    """
    reasons: set[str] = set()
    for reason, group in MEMORY_CONTENT_REASON_PATTERNS:
        if any(
            match.end() != exempt_end
            for pattern in group
            for match in pattern.finditer(line)
        ):
            reasons.add(reason)
    return reasons
WAVE_WATCHPOINT_MARKERS = ("watchpoint", "follow-up", "block", "retry", "defer", "move")

# Container metadata, distinct from member item/change status. `ready` and
# `completed` remain readable legacy states; current readiness keeps `planned`.
CONTAINER_STATUSES = HISTORICAL_CONTAINER_STATUSES | {"planned", "ready", "active", "implementing", "paused"}
OPEN_CONTAINER_STATUSES = frozenset({"active", "implementing"})

TERMINAL_ITEM_STATUSES = ("complete", "completed", "deferred", "moved", "superseded")
PROGRESSABLE_ITEM_STATUSES = ("ready", "active", "review", "complete", "completed")
ALLOWED_ITEM_STATUS_TRANSITIONS = {
    "planned": {"planned", "ready", "active", "blocked", "deferred", "moved", "retry", "superseded", "complete", "completed"},
    "ready": {"ready", "active", "blocked", "review", "complete", "completed", "retry", "moved", "superseded"},
    "active": {"active", "blocked", "review", "complete", "completed", "retry", "moved", "superseded"},
    "blocked": {"blocked", "ready", "active", "retry", "deferred", "moved", "superseded"},
    "review": {"review", "active", "complete", "completed", "retry", "blocked", "moved", "superseded"},
    "complete": {"complete"},
    "completed": {"completed"},
    "deferred": {"deferred", "ready", "active", "superseded"},
    "moved": {"moved"},
    "retry": {"retry", "ready", "active", "blocked", "review", "complete", "completed", "moved", "superseded"},
    "superseded": {"superseded"},
}

TERMINAL_CHANGE_STATUSES = ("complete", "completed", "done", "deferred", "moved", "superseded")
# Wave 1zls7 (1zlu0): the one definition of "done" for a change record.  Wave
# close and the docs-lint dependency rule read it: a change in `implemented`
# does not block wave close and satisfies a dependent, but `implemented` stays
# non-terminal (a change is closed only when it reaches a terminal status).
DONE_CHANGE_STATUSES = frozenset(TERMINAL_CHANGE_STATUSES) | {"implemented"}


def is_done(status: "str | None", anchor_type: str) -> bool:
    """True when a work record is done (wave 1zls7, 1zlu0).

    A ``change`` record is done when its status is in ``DONE_CHANGE_STATUSES``;
    a legacy ``item`` record when its status is in ``TERMINAL_ITEM_STATUSES``.
    A record with no status (or a status the record parser could not read) is
    not done, and neither is any status no framework set defines.
    """
    if not status:
        return False
    if anchor_type == "change":
        return status in DONE_CHANGE_STATUSES
    return status in TERMINAL_ITEM_STATUSES
PROGRESSABLE_CHANGE_STATUSES = ("ready", "active", "review", "complete", "completed")
ALLOWED_CHANGE_STATUS_TRANSITIONS = {
    "planned": {"planned", "ready", "active", "blocked", "deferred", "moved", "retry", "superseded", "complete", "completed"},
    "ready": {"ready", "active", "blocked", "review", "complete", "completed", "retry", "moved", "superseded", "implemented"},
    "active": {"active", "blocked", "review", "complete", "completed", "retry", "moved", "superseded", "implemented"},
    "blocked": {"blocked", "ready", "active", "retry", "deferred", "moved", "superseded"},
    "review": {"review", "active", "complete", "completed", "retry", "blocked", "moved", "superseded", "implemented"},
    "complete": {"complete"},
    "completed": {"completed"},
    "deferred": {"deferred", "ready", "active", "superseded"},
    # Wave 1zlu1 (1zlu2): `implemented` is a recognized change status, reached
    # from `ready`, `active` and `review` (delivery review F5), that
    # `wf_close_spec` closes to `complete`; it stays non-terminal.
    "implemented": {"implemented", "complete", "completed"},
    "moved": {"moved"},
    "retry": {"retry", "ready", "active", "blocked", "review", "complete", "completed", "moved", "superseded"},
    "superseded": {"superseded"},
}

AUDIT_DEFAULT_REPORT = "docs/reports/wave-migration-audit.md"

SCAN_RULES_FRAMEWORK_PATH = ".wavefoundry/framework/scan-rules.toml"
SCAN_RULES_PROJECT_PATH = "docs/scan-rules.toml"
SCAN_FINDINGS_PATH = "docs/scan-findings.json"
SCAN_ALLOWLIST_PATH = ".wavefoundry/framework/scan-allowlist"

# Distribution-owned scanner declaration. Add a fork's dot-prefixed directory
# name here at merge time; this does not relocate the framework or its config.
# Only the fixed runtime subdirectories are excluded, never the whole namespace.
SCAN_RUNTIME_ROOT_NAMES: tuple[str, ...] = (".wavefoundry",)

SLUG_PATTERN = r"[a-z0-9][a-z0-9-]*"
LEGACY_SLUG_PATTERN = r"legacy[a-z0-9-]*"
# 5 chars standard; 6 chars is the graceful post-horizon overflow (scheme v2
# never wraps — values past 36^5 encode naturally to 6 chars ~40 years out).
LIFECYCLE_PREFIX_PATTERN = r"(?:[0-9a-z]{5,6}|00000)"

WAVE_ID_PATTERN = re.compile(rf"^{_vocab.ID_KEY_RE}:\s+`({LIFECYCLE_PREFIX_PATTERN} {SLUG_PATTERN})`$", re.MULTILINE)
# The change-kind alternation comes from the vocabulary profile, the one source
# of kinds (core plus a distribution's EXTRA_CHANGE_KINDS; wave 1zimf).
CHANGE_KIND_PATTERN = _vocab.CHANGE_KIND_RE
CHANGE_ID_PATTERN = re.compile(rf"^{_vocab.MEMBER_ID_LABEL_RE}:\s+`({LIFECYCLE_PREFIX_PATTERN}-{CHANGE_KIND_PATTERN} {SLUG_PATTERN})`$", re.MULTILINE)
# CHANGE_ID_PATTERN validates change plan document headers (docs/plans/**/*.md and archived wave plan files).
# It is not used for wave record headers — wave records carry only `wave-id`.
PLAN_WAVE_OVERVIEW_PATTERN = re.compile(rf"^{_vocab.BACKREF_LABEL_RE}:\s+`({LIFECYCLE_PREFIX_PATTERN} {SLUG_PATTERN})`$", re.MULTILINE)
# PLAN_WAVE_OVERVIEW_PATTERN matches wave-level overview plans that sit under `docs/plans/` and use
# a `Wave:` line (rather than a `Change ID:` line) as their identifier. Such plans use the wave-id
# as the filename (example: `docs/plans/1n3dq github-enterprise-webhooks.md`).
ITEM_ID_PATTERN = re.compile(r"^Item ID:\s+`([a-z0-9][a-z0-9-]*)`$", re.MULTILINE)
ITEM_STATUS_PATTERN = re.compile(r"^Item Status:\s+`([a-z0-9-]+)`$", re.MULTILINE)
PREVIOUS_ITEM_STATUS_PATTERN = re.compile(r"^Previous Item Status:\s+`([a-z0-9-]+)`$", re.MULTILINE)
CHANGE_STATUS_PATTERN = re.compile(rf"^{_vocab.MEMBER_STATUS_LABEL_RE}:\s+`([a-z0-9-]+)`$", re.MULTILINE)
PREVIOUS_CHANGE_STATUS_PATTERN = re.compile(rf"^{_vocab.PREVIOUS_STATUS_LABEL_RE}:\s+`([a-z0-9-]+)`$", re.MULTILINE)
# Wave 1zls7 (1zlu0 repair): any line labelled as a status, whatever its value.
# The record parser attributes such a line to the current record even when the
# strict patterns above cannot read its value, so wave close can read an
# unreadable status as open rather than skip it.
CHANGE_STATUS_LABEL_LINE_PATTERN = re.compile(rf"^{_vocab.MEMBER_STATUS_LABEL_RE}:")
ITEM_STATUS_LABEL_LINE_PATTERN = re.compile(r"^Item Status:")
# A line labelled as a record id with a backticked id, whatever the id's
# shape. A prose line with the id label and no backticked id starts no
# record.
CHANGE_ID_LABEL_LINE_PATTERN = re.compile(rf"^{_vocab.MEMBER_ID_LABEL_RE}:\s*`(?P<id>[^`]+)`")
ITEM_ID_LABEL_LINE_PATTERN = re.compile(r"^Item ID:\s*`(?P<id>[^`]+)`")
DEPENDS_ON_LINE_PATTERN = re.compile(r"^Depends On:\s+(.+)$", re.MULTILINE)
BACKTICK_TOKEN_PATTERN = re.compile(r"`([a-z0-9][a-z0-9-]*)`")
BACKTICK_VALUE_PATTERN = re.compile(r"`([^`]+)`")
JOURNAL_PATH_PATTERN = re.compile(r"docs/agents/journals/[A-Za-z0-9._/-]+\.md")
WAVE_REFERENCE_PATTERN = WAVE_ID_PATTERN  # character-identical; collapsed in wave 1z8mm
ITEM_REFERENCE_PATTERN = re.compile(r"^Item ID:\s+`([a-z0-9][a-z0-9-]*)`$", re.MULTILINE)
CHANGE_REFERENCE_PATTERN = CHANGE_ID_PATTERN
MARKDOWN_HEADING_PATTERN = re.compile(r"^(## .+)$", re.MULTILINE)


def allowed_values_suffix(values, *, origin=None):
    """Render an authoritative value set for appending to a validation failure.

    The caller passes the same collection the validator checked against, so the
    printed set cannot drift from the rule it describes. This is guidance, not a
    gate: appending it never changes whether a document passes.

    ``values`` may be any iterable of strings. Passing a transition mapping is
    intentional and yields its KEYS, which are the full vocabulary; pass a
    specific mapping entry instead when the reachable subset is what the caller
    means, as the transition validator does.

    ``origin`` names the current value when validity is relative rather than
    global, as with a status transition, so the message states what is reachable
    from where the document actually is.
    """
    listed = ", ".join(f"`{value}`" for value in sorted(values))
    if origin is None:
        return f"; allowed: {listed}"
    return f"; allowed from `{origin}`: {listed}"


# Wave 1wuju (1wujs): docs-lint sensor polarity registry. A NEW sensor ships
# `advisory` (its findings travel the existing `WARNING:` channel and never fail
# lint) until a recorded decision: a later change either flips it to `blocking`
# on field data, or keeps it advisory permanently and names that wave in
# `decided_wave` (wave 1yzj9). The release checklist lists every advisory entry
# without a `decided_wave`, so an open decision is made, not forgotten.
# `introduced_wave` is the durable key because the shipping release is unknown
# at authoring. Validators that predate the registry keep their blocking
# polarity and are not registered.
SENSOR_POLARITIES = ("advisory", "blocking")
SENSOR_POLARITY_REGISTRY: dict[str, dict[str, str]] = {
    "ac_asserts_repository_state": {"polarity": "advisory", "introduced_wave": "1wur7",
                                    "decided_wave": "1yzj9"},
    "inert_record_layout_config": {"polarity": "advisory", "introduced_wave": "1yyoj",
                                   "decided_wave": "1yzj9"},
    "record_file_not_found": {"polarity": "advisory", "introduced_wave": "1z8mm",
                              "decided_wave": "1z8mm"},
    "archive_record_unreadable": {"polarity": "advisory", "introduced_wave": "1z8ts",
                                  "decided_wave": "1z8ts"},
    # The 23zl2 Decision Log records the blocking-at-introduction decision.
    "markdown_control_character": {"polarity": "blocking", "introduced_wave": "23z46"},
    # Change 22y1k: a heading with no blank line above it, in live documents only.
    "heading_without_blank_line_before": {"polarity": "advisory", "introduced_wave": "22yox",
                                          "decided_wave": "22yox"},
}
